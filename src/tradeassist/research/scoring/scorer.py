"""Tier 2 scorer: backends in order, quota guard, one guardrail retry, then NEUTRAL.

Per symbol:
* skip a backend whose daily calls/tokens are above ``quota_headroom`` of its free limit;
* on transport failure / 429 / 5xx -> next backend;
* on a guardrail failure -> **one** retry on the same backend quoting the error, then the
  next backend;
* nothing left -> ``DEGRADED_NEUTRAL`` with confidence 0; Tier 0 vetoes are unaffected.

Every call (success or failure) is logged with a prompt hash, token counts and latency.
``est_cost_usd`` is always 0: paid backends are not configured (zero budget).
"""

from __future__ import annotations

import hashlib
import tomllib
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from tradeassist.core.clock import Clock
from tradeassist.research.scoring.backends import BackendUnavailableError, ScoringBackend
from tradeassist.research.scoring.contract import (
    OUTPUT_SCHEMA,
    SYSTEM_PROMPT,
    CatalystScore,
    FilingInput,
    GuardrailError,
    build_user_prompt,
    validate_reply,
)
from tradeassist.research.storage import LlmCallLog


class BackendLimits(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    provider: str
    model: str
    requests_per_day: int = Field(gt=0)
    tokens_per_day: int = Field(gt=0)
    timeout_s: float = 30


class LlmConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    daily_usd_cap: float = Field(0.0, le=0.0)  # zero budget is enforced by validation
    quota_headroom: float = Field(0.8, gt=0, le=1)
    backends: tuple[BackendLimits, ...]


def load_llm_config(path: Path) -> LlmConfig:
    return LlmConfig.model_validate(tomllib.loads(path.read_text(encoding="utf-8")))


@dataclass(slots=True)
class QuotaGuard:
    limits: dict[str, BackendLimits]
    headroom: float
    used_calls: dict[str, int] = field(default_factory=dict)
    used_tokens: dict[str, int] = field(default_factory=dict)

    def allows(self, provider: str) -> bool:
        limit = self.limits.get(provider)
        if limit is None:
            return True
        return (
            self.used_calls.get(provider, 0) < limit.requests_per_day * self.headroom
            and self.used_tokens.get(provider, 0) < limit.tokens_per_day * self.headroom
        )

    def record(self, provider: str, tokens: int) -> None:
        self.used_calls[provider] = self.used_calls.get(provider, 0) + 1
        self.used_tokens[provider] = self.used_tokens.get(provider, 0) + tokens


@dataclass(frozen=True, slots=True)
class ScoreOutcome:
    score: CatalystScore | None  # None -> DEGRADED_NEUTRAL
    provider: str | None
    attempts: int
    errors: tuple[str, ...]

    @property
    def degraded(self) -> bool:
        return self.score is None


LogSink = Callable[[LlmCallLog], Awaitable[None]]


class CatalystScorer:
    def __init__(
        self,
        clock: Clock,
        backends: Sequence[ScoringBackend],
        quota: QuotaGuard,
        log_sink: LogSink,
        run_id: str,
        trade_date: date,
    ) -> None:
        self._clock = clock
        self._backends = tuple(backends)
        self._quota = quota
        self._log = log_sink
        self._run_id = run_id
        self._trade_date = trade_date

    async def _call(
        self, backend: ScoringBackend, symbol: str, user: str, fallback: bool
    ) -> tuple[str | None, str | None]:
        start = self._clock.monotonic_ns()
        error: str | None = None
        text: str | None = None
        tokens_in = tokens_out = 0
        try:
            reply = await backend.complete(SYSTEM_PROMPT, user, OUTPUT_SCHEMA)
            text, tokens_in, tokens_out = reply.text, reply.input_tokens, reply.output_tokens
        except BackendUnavailableError as exc:
            error = str(exc)
        self._quota.record(backend.provider, tokens_in + tokens_out)
        await self._log(
            LlmCallLog(
                run_id=self._run_id,
                trade_date=self._trade_date,
                symbol=symbol,
                provider=backend.provider,
                model=backend.model,
                prompt_sha256=hashlib.sha256(user.encode()).hexdigest(),
                input_tokens=tokens_in,
                output_tokens=tokens_out,
                latency_ms=(self._clock.monotonic_ns() - start) // 1_000_000,
                used_fallback=fallback,
                error_code=error[:200] if error else None,
                created_at=self._clock.now_utc(),
            )
        )
        return text, error

    async def score(self, symbol: str, filings: Sequence[FilingInput]) -> ScoreOutcome:
        user = build_user_prompt(symbol, filings)
        errors: list[str] = []
        attempts = 0
        for position, backend in enumerate(self._backends):
            if not self._quota.allows(backend.provider):
                errors.append(f"{backend.provider}: quota guard")
                continue
            prompt = user
            for retry in range(2):
                attempts += 1
                text, error = await self._call(backend, symbol, prompt, position > 0)
                if error is not None:
                    errors.append(error)
                    break  # transport problem: next backend
                try:
                    score = validate_reply(text or "", filings)
                except GuardrailError as exc:
                    errors.append(f"{backend.provider}: {exc}")
                    if retry == 0:
                        prompt = f"{user}\n\nYour previous answer was rejected: {exc}. Fix it."
                        continue
                    break
                return ScoreOutcome(score, backend.provider, attempts, tuple(errors))
        return ScoreOutcome(None, None, attempts, tuple(errors))
