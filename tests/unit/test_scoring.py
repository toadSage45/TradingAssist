from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any

import httpx
import orjson
import pytest

from tradeassist.core.clock import IST, SimClock
from tradeassist.infrastructure.http.client import PoliteHttpClient
from tradeassist.infrastructure.http.hosts import make_async_client
from tradeassist.research.scoring.backends import (
    BackendReply,
    BackendUnavailableError,
    GeminiBackend,
    GroqBackend,
    OllamaBackend,
)
from tradeassist.research.scoring.cassette import CassetteBackend, RecordingBackend
from tradeassist.research.scoring.contract import (
    CatalystDirection,
    FilingInput,
    GuardrailError,
    build_user_prompt,
    validate_reply,
)
from tradeassist.research.scoring.scorer import (
    BackendLimits,
    CatalystScorer,
    QuotaGuard,
    load_llm_config,
)
from tradeassist.research.storage import LlmCallLog

ROOT = Path(__file__).resolve().parents[2]
NOW = datetime(2026, 12, 7, 8, 40, tzinfo=IST)
FILINGS = [
    FilingInput("F1", "Award of Rs 1,850 crore transmission order from PGCIL, 24 months."),
    FilingInput("F2", "Intimation of analyst meet on Dec 2."),
]


def _reply(**over: Any) -> str:
    base = {
        "catalyst_direction": "STRONG_BULLISH",
        "catalyst_confidence": 0.8,
        "event_risk_veto": False,
        "cited_filing_ids": ["F1"],
        "summary_rationale": "Large Rs 1,850 crore PGCIL order.",
    }
    return json.dumps(base | over)


def test_valid_reply() -> None:
    score = validate_reply(_reply(), FILINGS)
    assert score.catalyst_direction is CatalystDirection.STRONG_BULLISH


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ("not json", "schema"),
        (_reply(catalyst_confidence=1.5), "schema"),
        (_reply(extra_field=1), "schema"),
        (_reply(cited_filing_ids=["F9"]), "unknown filing"),
        (_reply(cited_filing_ids=[]), "must cite"),
        (_reply(summary_rationale="Order worth Rs 2,000 crore."), "not in the filings"),
        (_reply(summary_rationale="Margins up 12%."), "not in the filings"),
    ],
)
def test_guardrails_reject(raw: str, message: str) -> None:
    with pytest.raises(GuardrailError, match=message):
        validate_reply(raw, FILINGS)


def test_toxic_forces_veto_and_neutral_may_cite_nothing() -> None:
    toxic = validate_reply(
        _reply(catalyst_direction="TOXIC_NO_TRADE", event_risk_veto=False, summary_rationale="x"),
        FILINGS,
    )
    assert toxic.event_risk_veto
    neutral = validate_reply(
        _reply(catalyst_direction="NEUTRAL", cited_filing_ids=[], summary_rationale="Routine."),
        FILINGS,
    )
    assert neutral.cited_filing_ids == []


def test_prompt_wraps_filings_and_truncates() -> None:
    prompt = build_user_prompt("ABC", [FilingInput("F1", "x " * 5000)])
    assert prompt.startswith('Symbol: ABC\n<filing id="F1">')
    assert len(prompt) < 2_600


class Scripted:
    def __init__(self, provider: str, replies: list[str | Exception]) -> None:
        self.provider = provider
        self.model = f"{provider}-model"
        self.replies = replies
        self.prompts: list[str] = []

    async def complete(self, system: str, user: str, schema: dict[str, Any]) -> BackendReply:
        self.prompts.append(user)
        item = self.replies.pop(0)
        if isinstance(item, Exception):
            raise item
        return BackendReply(item, 100, 20)


def _scorer(
    *backends: Scripted, limits: dict[str, BackendLimits] | None = None
) -> tuple[CatalystScorer, list[LlmCallLog]]:
    logs: list[LlmCallLog] = []

    async def sink(log: LlmCallLog) -> None:
        logs.append(log)

    quota = QuotaGuard(limits or {}, 0.8)
    return CatalystScorer(SimClock(NOW), backends, quota, sink, "0" * 32, date(2026, 12, 7)), logs


async def test_failover_on_unavailable_backend() -> None:
    groq = Scripted("groq", [BackendUnavailableError("groq: HTTP 429")])
    gemini = Scripted("gemini", [_reply()])
    scorer, logs = _scorer(groq, gemini)
    outcome = await scorer.score("ABC", FILINGS)
    assert outcome.provider == "gemini"
    assert not outcome.degraded
    assert [(log.provider, log.error_code, log.used_fallback) for log in logs] == [
        ("groq", "groq: HTTP 429", False),
        ("gemini", None, True),
    ]


async def test_one_guardrail_retry_then_next_backend() -> None:
    groq = Scripted("groq", [_reply(cited_filing_ids=["F9"]), _reply(cited_filing_ids=["F9"])])
    ollama = Scripted("ollama", [_reply()])
    scorer, _ = _scorer(groq, ollama)
    outcome = await scorer.score("ABC", FILINGS)
    assert outcome.provider == "ollama"
    assert "previous answer was rejected" in groq.prompts[1]
    assert outcome.attempts == 3


async def test_all_fail_is_degraded_neutral() -> None:
    scorer, _ = _scorer(Scripted("groq", [BackendUnavailableError("down")]))
    outcome = await scorer.score("ABC", FILINGS)
    assert outcome.degraded
    assert outcome.score is None


async def test_quota_guard_skips_backend() -> None:
    limits = {
        "groq": BackendLimits(provider="groq", model="m", requests_per_day=1, tokens_per_day=10**6)
    }
    groq = Scripted("groq", [_reply(), _reply()])
    gemini = Scripted("gemini", [_reply()])
    scorer, _ = _scorer(groq, gemini, limits=limits)
    first = await scorer.score("ABC", FILINGS)
    second = await scorer.score("ABC", FILINGS)
    assert (first.provider, second.provider) == ("groq", "gemini")  # 80% of 1 call used up


def test_llm_config_is_zero_budget() -> None:
    cfg = load_llm_config(ROOT / "config" / "llm.toml")
    assert [b.provider for b in cfg.backends] == ["groq", "gemini", "ollama"]
    assert cfg.daily_usd_cap == 0.0


async def test_cassette_roundtrip(tmp_path: Path) -> None:
    path = tmp_path / "c.jsonl"
    recorder = RecordingBackend(Scripted("groq", [_reply()]), path)
    await recorder.complete("sys", "user prompt", {})
    replay = CassetteBackend(path, "groq", "groq-model")
    assert (await replay.complete("sys", "user prompt", {})).text == _reply()
    with pytest.raises(BackendUnavailableError):
        await replay.complete("sys", "other prompt", {})


async def _call(
    handler: Callable[[httpx.Request], httpx.Response], backend_factory: Any
) -> tuple[BackendReply, httpx.Request]:
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    clock = SimClock(NOW)
    http = PoliteHttpClient(clock, make_async_client(httpx.MockTransport(record)))
    backend = backend_factory(http)
    task = asyncio.ensure_future(backend.complete("sys", "usr", {"type": "object"}))
    await clock.advance(5)
    return await task, seen[0]


async def test_groq_request_and_parse() -> None:
    body = {
        "choices": [{"message": {"content": _reply()}}],
        "usage": {"prompt_tokens": 9, "completion_tokens": 3},
    }
    reply, req = await _call(
        lambda _r: httpx.Response(200, json=body), lambda h: GroqBackend(h, "k", "m")
    )
    sent = orjson.loads(req.content)
    assert req.headers["Authorization"] == "Bearer k"
    assert sent["response_format"]["json_schema"]["strict"] is True
    assert (reply.input_tokens, reply.output_tokens) == (9, 3)


async def test_gemini_key_in_header_not_url() -> None:
    body = {
        "candidates": [{"content": {"parts": [{"text": _reply()}]}}],
        "usageMetadata": {"promptTokenCount": 5},
    }
    reply, req = await _call(
        lambda _r: httpx.Response(200, json=body), lambda h: GeminiBackend(h, "secret", "gm")
    )
    assert "secret" not in str(req.url)
    assert req.headers["x-goog-api-key"] == "secret"
    assert orjson.loads(req.content)["generationConfig"]["responseMimeType"] == "application/json"
    assert reply.input_tokens == 5


async def test_ollama_and_error_mapping() -> None:
    body = {"message": {"content": _reply()}, "prompt_eval_count": 7, "eval_count": 2}
    reply, req = await _call(
        lambda _r: httpx.Response(200, json=body), lambda h: OllamaBackend(h, "qwen3:4b")
    )
    assert str(req.url) == "http://127.0.0.1:11434/api/chat"
    assert orjson.loads(req.content)["format"] == {"type": "object"}
    assert reply.output_tokens == 2
    with pytest.raises(BackendUnavailableError, match="HTTP 429"):
        await _call(lambda _r: httpx.Response(429), lambda h: GroqBackend(h, "k", "m"))
    with pytest.raises(BackendUnavailableError, match="unexpected"):
        await _call(
            lambda _r: httpx.Response(200, json={"x": 1}), lambda h: GeminiBackend(h, "k", "m")
        )
