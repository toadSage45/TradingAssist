#!/usr/bin/env bash
# One-time: create your dev age key (if missing) and write .sops.yaml with its PUBLIC key.
# The private key stays in ~/.config/sops/age/keys.txt and must never be committed or shared.
set -euo pipefail
KEY_FILE="${SOPS_AGE_KEY_FILE:-$HOME/.config/sops/age/keys.txt}"
command -v age-keygen >/dev/null || { echo "install age first: brew install sops age"; exit 1; }
command -v sops >/dev/null || { echo "install sops first: brew install sops age"; exit 1; }
if [ ! -f "$KEY_FILE" ]; then
  mkdir -p "$(dirname "$KEY_FILE")"
  umask 077
  age-keygen -o "$KEY_FILE" 2>/dev/null
  echo "created $KEY_FILE  (back it up offline: without it the secrets cannot be decrypted)"
fi
chmod 600 "$KEY_FILE"
PUBLIC_KEY="$(age-keygen -y "$KEY_FILE")"
cat > .sops.yaml <<YAML
# sops rules: which age PUBLIC keys can decrypt which file. Safe to commit.
# prod/paper get their own keys on the OCI node in Phase 9 (a dev key never decrypts prod).
creation_rules:
  - path_regex: secrets/dev\.enc\.yaml\$
    age: ${PUBLIC_KEY}
YAML
echo "wrote .sops.yaml for public key ${PUBLIC_KEY}"
