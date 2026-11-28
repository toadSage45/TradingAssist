"""Check each free API key and list the models it can use. Never prints a key.

    just check-keys     (= with_secrets.py -- python scripts/check_keys.py)

* Upstox: one FII/DII call with the Analytics Token (read-only).
* Groq / Gemini: list models and say whether the model in config/llm.toml exists.
* Ollama: list local models and say whether the configured one is pulled.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from typing import Any

import orjson

from tradeassist.config.settings import load_settings
from tradeassist.core.clock import RealClock
from tradeassist.infrastructure.http.client import FetchError, PoliteHttpClient
from tradeassist.infrastructure.http.hosts import make_async_client
from tradeassist.research.scoring.scorer import load_llm_config

ROOT = Path(__file__).resolve().parents[1]


async def _get(http: PoliteHttpClient, url: str, headers: dict[str, str]) -> tuple[int, Any]:
    try:
        result = await http.get(url, headers=headers)
    except FetchError as exc:
        return 0, exc.reason
    try:
        return result.status, orjson.loads(result.content) if result.content else None
    except orjson.JSONDecodeError:
        return result.status, None


def _line(name: str, ok: bool, detail: str) -> bool:
    print(f"{'OK  ' if ok else 'FAIL'}  {name:<8} {detail}")
    return ok


def _model_line(name: str, status: int, wanted: str | None, ids: list[str]) -> bool:
    found = wanted in ids
    detail = f"HTTP {status}; model {wanted!r} {'available' if found else 'NOT listed'}"
    ok = _line(name, status == 200 and found, detail)
    if status == 200 and not found:
        print("        available:", ", ".join(i for i in ids if "embed" not in i)[:600])
    return ok


async def _upstox(http: PoliteHttpClient, token: str) -> bool:
    url = "https://api.upstox.com/v2/market/fii?data_type=NSE_EQ%7CCASH&interval=1D"
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    status, body = await _get(http, url, headers)
    ok = status == 200 and isinstance(body, dict) and body.get("status") == "success"
    hint = "" if ok else " (is it the Analytics Token? has it expired?)"
    return _line("upstox", ok, f"HTTP {status} on FII/DII{hint}")


async def _groq(http: PoliteHttpClient, key: str, wanted: str | None) -> bool:
    url = "https://api.groq.com/openai/v1/models"
    status, body = await _get(http, url, {"Authorization": f"Bearer {key}"})
    ids = sorted(m["id"] for m in (body or {}).get("data", [])) if status == 200 else []
    return _model_line("groq", status, wanted, ids)


async def _gemini(http: PoliteHttpClient, key: str, wanted: str | None) -> bool:
    """Listing is not enough: Google lists models that new keys can no longer call, so send
    one tiny request to the configured model (1 free-tier request)."""
    base = "https://generativelanguage.googleapis.com/v1beta/models"
    status, body = await _get(http, f"{base}?pageSize=200", {"x-goog-api-key": key})
    models = (body or {}).get("models", []) if status == 200 else []
    ids = sorted(m["name"].removeprefix("models/") for m in models)
    if status != 200 or wanted not in ids:
        return _model_line("gemini", status, wanted, ids)
    probe = {"contents": [{"role": "user", "parts": [{"text": "Reply OK"}]}]}
    try:
        result = await http.post_json(
            f"{base}/{wanted}:generateContent", probe, headers={"x-goog-api-key": key}
        )
    except FetchError as exc:
        return _line("gemini", False, f"model {wanted!r} call failed: {exc.reason}")
    detail = f"HTTP {result.status} calling {wanted!r}"
    if result.status == 404:
        detail += " (listed but not callable with this key: pick a newer model)"
    return _line("gemini", result.ok, detail)


async def _ollama(http: PoliteHttpClient, wanted: str) -> bool:
    status, body = await _get(http, "http://127.0.0.1:11434/api/tags", {})
    local = sorted(m["name"] for m in (body or {}).get("models", [])) if status == 200 else []
    pulled = any(n == wanted or n.split(":")[0] == wanted for n in local)
    state = "running" if status == 200 else "not running"
    detail = f"{state}; model {wanted!r} {'pulled' if pulled else 'NOT pulled'}"
    return _line("ollama", status == 200 and pulled, f"{detail}; local: {', '.join(local) or '-'}")


async def main() -> int:
    settings = load_settings(None)
    models = {b.provider: b.model for b in load_llm_config(ROOT / "config" / "llm.toml").backends}
    http = PoliteHttpClient(RealClock(), make_async_client(timeout_s=20), max_attempts=1)
    results = []
    if settings.upstox_analytics_token is None:
        results.append(_line("upstox", False, "no upstox_analytics_token in secrets"))
    else:
        results.append(await _upstox(http, settings.upstox_analytics_token.get_secret_value()))
    if settings.groq_api_key is None:
        results.append(_line("groq", False, "no groq_api_key in secrets"))
    else:
        key = settings.groq_api_key.get_secret_value()
        results.append(await _groq(http, key, models.get("groq")))
    if settings.gemini_api_key is None:
        results.append(_line("gemini", False, "no gemini_api_key in secrets"))
    else:
        key = settings.gemini_api_key.get_secret_value()
        results.append(await _gemini(http, key, models.get("gemini")))
    results.append(await _ollama(http, models.get("ollama", "")))
    ready = sum(results)
    print(f"\n{ready}/{len(results)} ready. Missing backends are skipped (Ollama is the last one).")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
