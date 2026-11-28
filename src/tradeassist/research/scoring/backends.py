"""Tier 2 backends over plain HTTP (no vendor SDKs): Groq, Gemini, Ollama.

All calls go through ``PoliteHttpClient`` (allow-list, breaker, pacing) with a single
attempt: on 429/5xx/timeout the scorer fails over to the next backend.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

import orjson

from tradeassist.infrastructure.http.client import FetchError, PoliteHttpClient


@dataclass(frozen=True, slots=True)
class BackendReply:
    text: str
    input_tokens: int
    output_tokens: int


class BackendUnavailableError(RuntimeError):
    """Transport failure, rate limit, quota or provider error: try the next backend."""


class ScoringBackend(Protocol):
    provider: str
    model: str

    async def complete(self, system: str, user: str, schema: dict[str, Any]) -> BackendReply: ...


def _json(result: Any, provider: str) -> dict[str, Any]:
    if not result.ok:
        raise BackendUnavailableError(f"{provider}: HTTP {result.status}")
    try:
        data: dict[str, Any] = orjson.loads(result.content)
    except orjson.JSONDecodeError as exc:
        raise BackendUnavailableError(f"{provider}: non-JSON response") from exc
    return data


class _HttpBackend:
    provider = "base"

    def __init__(self, http: PoliteHttpClient, model: str, timeout_s: float) -> None:
        self._http = http
        self.model = model
        self._timeout = timeout_s

    async def _post(self, url: str, body: object, headers: dict[str, str]) -> dict[str, Any]:
        try:
            result = await self._http.post_json(
                url, body, headers=headers, max_attempts=1, timeout_s=self._timeout
            )
        except FetchError as exc:
            raise BackendUnavailableError(f"{self.provider}: {exc.reason}") from exc
        return _json(result, self.provider)


class GroqBackend(_HttpBackend):
    provider = "groq"
    URL = "https://api.groq.com/openai/v1/chat/completions"

    def __init__(
        self, http: PoliteHttpClient, api_key: str, model: str, timeout_s: float = 30
    ) -> None:
        super().__init__(http, model, timeout_s)
        self._key = api_key

    async def complete(self, system: str, user: str, schema: dict[str, Any]) -> BackendReply:
        body = {
            "model": self.model,
            "temperature": 0,
            "max_completion_tokens": 400,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "catalyst_score", "schema": schema, "strict": True},
            },
        }
        data = await self._post(self.URL, body, {"Authorization": f"Bearer {self._key}"})
        try:
            usage = data.get("usage", {})
            return BackendReply(
                data["choices"][0]["message"]["content"],
                int(usage.get("prompt_tokens", 0)),
                int(usage.get("completion_tokens", 0)),
            )
        except (KeyError, IndexError, TypeError) as exc:
            raise BackendUnavailableError("groq: unexpected response shape") from exc


class GeminiBackend(_HttpBackend):
    provider = "gemini"
    URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    def __init__(
        self, http: PoliteHttpClient, api_key: str, model: str, timeout_s: float = 30
    ) -> None:
        super().__init__(http, model, timeout_s)
        self._key = api_key

    async def complete(self, system: str, user: str, schema: dict[str, Any]) -> BackendReply:
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {
                "temperature": 0,
                "maxOutputTokens": 400,
                "responseMimeType": "application/json",
                "responseJsonSchema": schema,
            },
        }
        url = self.URL.format(model=self.model)
        data = await self._post(url, body, {"x-goog-api-key": self._key})  # key never in the URL
        try:
            usage = data.get("usageMetadata", {})
            return BackendReply(
                data["candidates"][0]["content"]["parts"][0]["text"],
                int(usage.get("promptTokenCount", 0)),
                int(usage.get("candidatesTokenCount", 0)),
            )
        except (KeyError, IndexError, TypeError) as exc:
            raise BackendUnavailableError("gemini: unexpected response shape") from exc


class OllamaBackend(_HttpBackend):
    provider = "ollama"

    def __init__(
        self,
        http: PoliteHttpClient,
        model: str,
        base_url: str = "http://127.0.0.1:11434",
        timeout_s: float = 90,
    ) -> None:
        super().__init__(http, model, timeout_s)
        self._url = f"{base_url}/api/chat"

    async def complete(self, system: str, user: str, schema: dict[str, Any]) -> BackendReply:
        body = {
            "model": self.model,
            "stream": False,
            "think": False,
            "format": schema,
            "options": {"temperature": 0, "num_predict": 400},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        data = await self._post(self._url, body, {})
        try:
            return BackendReply(
                data["message"]["content"],
                int(data.get("prompt_eval_count", 0)),
                int(data.get("eval_count", 0)),
            )
        except (KeyError, TypeError) as exc:
            raise BackendUnavailableError("ollama: unexpected response shape") from exc
