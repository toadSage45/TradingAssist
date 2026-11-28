# Encrypted secrets (sops + age)

Step-by-step setup for the free API keys: [`docs/setup/KEYS_AND_SECRETS.md`](../docs/setup/KEYS_AND_SECRETS.md).

Only `*.enc.yaml` files (encrypted with sops/age) belong here. Never commit plaintext.

```bash
brew install sops age                     # or apt on the VM
age-keygen -o ~/.config/sops/age/keys.txt # keep an OFFLINE backup of this key
# put the public key (age1...) into .sops.yaml at the repo root, then:
sops secrets/prod.enc.yaml                # opens an editor; saves encrypted
```

Keys are flat: `postgres_dsn`, `valkey_dsn`, `telegram_bot_token`, `token_vault_key`, ...
On the VM, `deploy/systemd/tradeassist-secrets.sh` decrypts them into
`/run/tradeassist-secrets/TRADEASSIST_<KEY>` (tmpfs) before the services start.
Use separate age keys per environment so a dev key can never decrypt prod.
