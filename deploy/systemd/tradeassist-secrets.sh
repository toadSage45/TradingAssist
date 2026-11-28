#!/usr/bin/env bash
# ExecStartPre for tradeassist services: decrypt sops/age secrets into tmpfs.
# Each key in secrets/<env>.enc.yaml becomes a file /run/tradeassist-secrets/TRADEASSIST_<KEY>
# (read by pydantic-settings' secrets_dir). Plaintext never touches persistent disk.
set -euo pipefail
ENV_NAME="${TRADEASSIST_ENV:?set TRADEASSIST_ENV (dev|paper|prod)}"
SRC="${TRADEASSIST_SECRETS_FILE:-/opt/tradeassist/secrets/${ENV_NAME}.enc.yaml}"
DEST=/run/tradeassist-secrets
export SOPS_AGE_KEY_FILE="${SOPS_AGE_KEY_FILE:-/etc/tradeassist/age.key}"

mountpoint -q "$DEST" || { mkdir -p "$DEST"; mount -t tmpfs -o size=1m,mode=0700 tmpfs "$DEST"; }
sops --decrypt --output-type json "$SRC" | python3 -c '
import json, os, sys
dest = sys.argv[1]
for key, value in json.load(sys.stdin).items():
    path = os.path.join(dest, "TRADEASSIST_" + key.upper())
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o400)
    with os.fdopen(fd, "w") as fh:
        fh.write(str(value))
' "$DEST"
