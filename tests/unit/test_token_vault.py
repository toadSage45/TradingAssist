from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from tradeassist.infrastructure.secrets.token_vault import (
    TokenVault,
    TokenVaultError,
    generate_key,
    load_key,
)

TODAY = date(2026, 12, 7)


def _vault(tmp_path: Path, env: str = "prod", key: str | None = None) -> TokenVault:
    return TokenVault(load_key(key or KEY), tmp_path, env)


KEY = generate_key()


def test_roundtrip_and_file_is_ciphertext(tmp_path: Path) -> None:
    vault = _vault(tmp_path)
    path = vault.store("upstox", TODAY, "access-token-123")
    assert b"access-token-123" not in path.read_bytes()
    assert oct(path.stat().st_mode & 0o777) == "0o600"
    assert vault.load("upstox", TODAY) == "access-token-123"


def test_missing_token_returns_none(tmp_path: Path) -> None:
    assert _vault(tmp_path).load("upstox", TODAY) is None


def test_token_bound_to_env_broker_and_date(tmp_path: Path) -> None:
    prod = _vault(tmp_path, "prod")
    path = prod.store("upstox", TODAY, "t")
    # A paper-env vault pointing at the prod file name must fail authentication.
    forged = tmp_path / "paper-upstox-2026-12-07.tok"
    forged.write_bytes(path.read_bytes())
    with pytest.raises(TokenVaultError, match="authentication"):
        _vault(tmp_path, "paper").load("upstox", TODAY)
    renamed = tmp_path / "prod-upstox-2026-12-08.tok"
    renamed.write_bytes(path.read_bytes())
    with pytest.raises(TokenVaultError, match="authentication"):
        prod.load("upstox", date(2026, 12, 8))


def test_wrong_key_fails(tmp_path: Path) -> None:
    _vault(tmp_path).store("upstox", TODAY, "t")
    with pytest.raises(TokenVaultError, match="authentication"):
        _vault(tmp_path, key=generate_key()).load("upstox", TODAY)


def test_wipe_keeps_only_today(tmp_path: Path) -> None:
    vault = _vault(tmp_path)
    vault.store("upstox", date(2026, 12, 4), "old")
    vault.store("upstox", TODAY, "new")
    assert vault.wipe_except(TODAY) == 1
    assert vault.load("upstox", TODAY) == "new"


def test_bad_key_rejected() -> None:
    with pytest.raises(TokenVaultError):
        load_key("c2hvcnQ=")
