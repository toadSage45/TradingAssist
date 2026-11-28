# Task runner (install `just`: brew install just). Every recipe also works as the raw command.
default: check

lint:
    uv run ruff check .
    uv run ruff format --check .

fmt:
    uv run ruff format .
    uv run ruff check --fix .

type:
    uv run mypy

arch:
    uv run lint-imports
    uv run python scripts/ast_guardrails.py src

test:
    uv run pytest -m "not integration and not benchmark"

cov:
    uv run pytest -m "not integration and not benchmark" --cov --cov-report=term-missing

check: lint type arch test

# --- local services (Colima: `colima start --cpu 2 --memory 3`) ---
up:
    docker compose -f compose.dev.yml up -d --wait

down:
    docker compose -f compose.dev.yml down

migrate-dev:
    TRADEASSIST_MIGRATION_DSN=postgresql+asyncpg://tradeassist_admin:devpass@127.0.0.1:5432/tradeassist_exec uv run alembic upgrade head

test-int:
    uv run pytest -m integration

cov-gate:
    uv run pytest -m "not benchmark" --cov --cov-branch --cov-report=json
    uv run python scripts/check_pkg_coverage.py coverage.json

image:
    docker build --target execution -t tradeassist-exec:dev .
    docker run -i --rm --entrypoint python tradeassist-exec:dev -I - < scripts/check_execution_purity.py

freeze-check:
    uv run python scripts/is_market_window.py

# --- secrets (sops + age), see docs/setup/KEYS_AND_SECRETS.md ---
# sops on macOS looks in ~/Library/Application Support by default; pin the key we create.
export SOPS_AGE_KEY_FILE := env_var_or_default("SOPS_AGE_KEY_FILE", home_directory() / ".config/sops/age/keys.txt")

secrets-init:
    ./scripts/secrets_init.sh

secrets-edit:
    sops secrets/dev.enc.yaml

with-secrets *ARGS:
    uv run python scripts/with_secrets.py -- {{ARGS}}

check-keys:
    uv run python scripts/with_secrets.py -- uv run python scripts/check_keys.py
