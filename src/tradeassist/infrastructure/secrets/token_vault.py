"""Daily broker access-token vault (Phase 0.12).

Tokens are encrypted at rest with AES-256-GCM. The associated data binds each ciphertext
to ``env:broker:trading_date``, so a paper token, another broker's token or yesterday's
token cannot be decrypted into today's prod session. Files are wiped at end of day.
"""

from __future__ import annotations

import base64
import os
from datetime import date
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_NONCE_BYTES = 12
_MAGIC = b"TAV1"


class TokenVaultError(RuntimeError):
    pass


def load_key(encoded: str) -> bytes:
    """Decode a base64 256-bit key (e.g. from the TRADEASSIST_TOKEN_VAULT_KEY secret file)."""
    key = base64.b64decode(encoded.strip(), validate=True)
    if len(key) != 32:
        raise TokenVaultError("token vault key must be 32 bytes (base64-encoded)")
    return key


def generate_key() -> str:
    return base64.b64encode(AESGCM.generate_key(bit_length=256)).decode("ascii")


class TokenVault:
    def __init__(self, key: bytes, directory: Path, env: str) -> None:
        if len(key) != 32:
            raise TokenVaultError("AES-256-GCM needs a 32-byte key")
        self._aead = AESGCM(key)
        self._dir = directory
        self._env = env

    def _aad(self, broker: str, trading_date: date) -> bytes:
        return f"{self._env}:{broker}:{trading_date.isoformat()}".encode()

    def _path(self, broker: str, trading_date: date) -> Path:
        return self._dir / f"{self._env}-{broker}-{trading_date.isoformat()}.tok"

    def store(self, broker: str, trading_date: date, token: str) -> Path:
        nonce = os.urandom(_NONCE_BYTES)
        sealed = self._aead.encrypt(nonce, token.encode("utf-8"), self._aad(broker, trading_date))
        self._dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        path = self._path(broker, trading_date)
        tmp = path.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as fh:
            fh.write(_MAGIC + nonce + sealed)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
        return path

    def load(self, broker: str, trading_date: date) -> str | None:
        path = self._path(broker, trading_date)
        if not path.exists():
            return None
        blob = path.read_bytes()
        if not blob.startswith(_MAGIC):
            raise TokenVaultError(f"{path.name}: not a token-vault file")
        nonce = blob[len(_MAGIC) : len(_MAGIC) + _NONCE_BYTES]
        sealed = blob[len(_MAGIC) + _NONCE_BYTES :]
        try:
            return self._aead.decrypt(nonce, sealed, self._aad(broker, trading_date)).decode()
        except InvalidTag as exc:
            raise TokenVaultError(f"{path.name}: authentication failed") from exc

    def wipe_except(self, trading_date: date) -> int:
        """Delete every stored token not belonging to ``trading_date``. Returns count."""
        if not self._dir.exists():
            return 0
        removed = 0
        suffix = f"-{trading_date.isoformat()}.tok"
        for path in self._dir.glob("*.tok"):
            if not path.name.endswith(suffix):
                path.unlink()
                removed += 1
        return removed
