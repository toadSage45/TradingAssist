"""Run a command with sops-decrypted secrets in its environment (dev only).

    uv run python scripts/with_secrets.py -- uv run python scripts/check_keys.py

Keys in ``secrets/dev.enc.yaml`` are lowercase settings names (``groq_api_key``); each one
is exported to the child process as ``TRADEASSIST_<NAME>``. Plaintext lives only in the
child's memory: nothing is written to disk and nothing is printed.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

SECRETS = Path(os.environ.get("TRADEASSIST_SECRETS_FILE", "secrets/dev.enc.yaml"))
# sops on macOS defaults to ~/Library/Application Support/sops/age/keys.txt; secrets_init.sh
# writes the key to ~/.config/sops/age/keys.txt, so point sops there unless told otherwise.
DEFAULT_AGE_KEY = Path.home() / ".config" / "sops" / "age" / "keys.txt"


def to_env(secrets: dict[str, object]) -> dict[str, str]:
    """``groq_api_key`` -> ``TRADEASSIST_GROQ_API_KEY``; empty values and sops metadata dropped."""
    return {
        f"TRADEASSIST_{key.upper()}": str(value)
        for key, value in secrets.items()
        if key != "sops" and value not in (None, "")
    }


def main(argv: list[str]) -> int:
    command = argv[argv.index("--") + 1 :] if "--" in argv else argv[1:]
    if not command:
        print("usage: with_secrets.py -- <command> [args...]", file=sys.stderr)
        return 2
    sops = shutil.which("sops")
    if sops is None:
        print("sops is not installed (brew install sops age)", file=sys.stderr)
        return 2
    if not SECRETS.exists():
        print(f"{SECRETS} does not exist yet: run `just secrets-edit`", file=sys.stderr)
        return 2
    sops_env = dict(os.environ)
    if "SOPS_AGE_KEY_FILE" not in sops_env and DEFAULT_AGE_KEY.exists():
        sops_env["SOPS_AGE_KEY_FILE"] = str(DEFAULT_AGE_KEY)
    decrypted = subprocess.run(  # noqa: S603 - fixed binary, fixed arguments
        [sops, "--decrypt", "--output-type", "json", str(SECRETS)],
        capture_output=True,
        check=False,
        env=sops_env,
    )
    if decrypted.returncode != 0:
        print("sops could not decrypt the file (is your age key in place?)", file=sys.stderr)
        return decrypted.returncode
    env = {**os.environ, **to_env(json.loads(decrypted.stdout))}
    return subprocess.run(command, env=env, check=False).returncode  # noqa: S603


if __name__ == "__main__":
    sys.exit(main(sys.argv))
