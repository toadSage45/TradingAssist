# Free API keys and local secrets (sops + age)

Total cost: **₹0**. Time: about 30 minutes. You type every key only into the encrypted
secrets file on your own Mac. Never paste keys into chat, code, commits or screenshots.

## 0. Install the tools (once)

```bash
brew install sops age just
```

`sops` encrypts the file, `age` holds your key and `just` runs the project's shortcuts.
Every `just` command below also has a plain-command equivalent in the `justfile`.

## 1. Create your encryption key and `.sops.yaml` (once)

```bash
just secrets-init
```

This creates your **private** key at `~/.config/sops/age/keys.txt` and writes `.sops.yaml`
with the matching **public** key. Back up `keys.txt` offline (a password manager or a USB
stick): without it the secrets file cannot be decrypted. Never commit or share it.

**macOS note:** sops itself looks for keys in `~/Library/Application Support/sops/age/`.
The `just` recipes and `scripts/with_secrets.py` set `SOPS_AGE_KEY_FILE` to the key above, so
always use them. To run `sops` by hand, first `export SOPS_AGE_KEY_FILE=~/.config/sops/age/keys.txt`.

## 2. Get the keys

### Upstox Analytics Token (market data, FII/DII, pre-open; read-only)
1. You need an Upstox trading account (opening one is free).
2. Sign in to the Upstox Developer portal (`https://account.upstox.com/developer/apps`).
3. Find **Analytics Token** (read-only, valid for 1 year) and generate it. Labels on the
   portal may differ slightly; pick the read-only analytics option, **not** an order-placing
   app token.
4. Add a calendar reminder for 11 months from today to renew it.

### Groq API key (primary LLM, free tier, no card)
1. Sign up at `https://console.groq.com`.
2. **API Keys → Create API Key**. The key is shown only once, so copy it straight into step 3.

### Gemini API key (secondary LLM, free tier)
1. Go to `https://aistudio.google.com` and sign in with a Google account.
2. **Get API key → Create API key**, in a new project.
3. Do **not** enable billing on that project; this keeps it on the free tier and means a
   leaked key cannot cost money.
4. Free-tier prompts may be used by Google for training. TradeAssist only sends public
   exchange filings (never positions, P&L or account data), so this is acceptable.

### Ollama (local LLM, last fallback, fully private)
Ollama is already installed. Make sure it is running (the Ollama app, or `ollama serve`),
then pull the configured model:

```bash
ollama pull qwen3:4b
```

It's about 2.5 GB. On an 8 GB Mac you can instead keep the already-installed `llama3.2`
by editing `config/llm.toml` (`model = "llama3.2"` under the `ollama` backend). That model
already passed the live scoring test.

## 3. Put the keys into the encrypted file

```bash
EDITOR=nano just secrets-edit
```

This opens `secrets/dev.enc.yaml`. Type the keys in this exact form, then save and close
(in nano: Ctrl+O, Enter, Ctrl+X):

```yaml
upstox_analytics_token: "paste-here"
groq_api_key: "paste-here"
gemini_api_key: "paste-here"
```

When you close the editor, sops encrypts the file. Check that it is encrypted:

```bash
grep -c "ENC\[" secrets/dev.enc.yaml
```

The count should be 3 or more, and no readable key should appear in the file.

## 4. Check everything

```bash
just check-keys
```

The expected result is `4/4 ready`. The checker never prints a key. For Groq and Gemini
it also says whether the model named in `config/llm.toml` exists; if not, it lists the
available ones, so you can fix the model name there.

## 5. Commit the encrypted file (safe) and nothing else

```bash
git add .sops.yaml secrets/dev.enc.yaml
```

Both files are safe to commit: `.sops.yaml` holds only the public key, and the secrets
file is encrypted. `~/.config/sops/age/keys.txt` is outside the repository and must stay
there.

## Day-to-day

* Run anything with the keys: `just with-secrets uv run python scripts/capture_upstox_fixtures.py`
  (D03, between 09:08 and 09:12 IST on a trading day).
* Change or rotate a key: `just secrets-edit`, then `just check-keys`.
* **If a key ever leaks:** revoke it on the provider's site first, create a new one, then
  `just secrets-edit`.
* Production (OCI, Phase 9) gets its **own** age key and `secrets/prod.enc.yaml`; the dev
  key will never decrypt production secrets.
