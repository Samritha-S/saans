from collections import defaultdict
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol

import httpx


class TokenBudgetExceededError(RuntimeError):
    """Raised when a user exceeds their daily LLM token budget (NFR8)."""


@dataclass(frozen=True)
class ToolCall:
    """Structured tool call requested by the LLM."""

    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class LLMMessage:
    """Provider-agnostic chat message."""

    role: str  # "system" | "user" | "assistant" | "tool"
    content: str
    tool_call_id: str | None = None


@dataclass(frozen=True)
class LLMResponse:
    """Normalized LLM completion response."""

    content: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    model: str = "unknown"


class LLMAdapter(Protocol):
    """Provider-agnostic LLM interface supporting generation and streaming."""

    model_name: str

    async def generate(
        self,
        messages: Sequence[LLMMessage],
        *,
        tools: Sequence[dict[str, Any]] | None = None,
        response_schema: dict[str, Any] | None = None,
        timeout_seconds: float = 20.0,
    ) -> LLMResponse: ...

    def stream(
        self,
        messages: Sequence[LLMMessage],
        *,
        tools: Sequence[dict[str, Any]] | None = None,
        timeout_seconds: float = 20.0,
    ) -> AsyncIterator[str]: ...


class TokenBudgetTracker:
    """Tracks per-user and global daily token spend (NFR8)."""

    def __init__(
        self,
        daily_limit: int = 20_000,
        global_daily_limit: int = 200_000,
    ) -> None:
        self.daily_limit = daily_limit
        self.global_daily_limit = global_daily_limit
        self._usage: dict[tuple[str, str], int] = defaultdict(int)
        self._global_usage: dict[str, int] = defaultdict(int)

    def ensure_available(self, user_key: str, estimated_tokens: int = 1) -> None:
        """Raise TokenBudgetExceededError if per-user or global daily limit is reached."""
        today = datetime.now(UTC).strftime("%Y-%m-%d")
        if self._global_usage[today] + estimated_tokens > self.global_daily_limit:
            raise TokenBudgetExceededError(
                "The assistant has reached its global daily usage limit for today. "
                "Please try again tomorrow, or check Today's Plan and the dashboard for guidance."
            )
        if self._usage[(user_key, today)] + estimated_tokens > self.daily_limit:
            raise TokenBudgetExceededError(
                "You have reached your daily assistant usage limit for today. "
                "Please try again tomorrow, or check Today's Plan and the dashboard for guidance."
            )

    def check_and_consume(self, user_key: str, tokens: int) -> None:
        today = datetime.now(UTC).strftime("%Y-%m-%d")
        self.ensure_available(user_key, tokens)
        self._usage[(user_key, today)] += tokens
        self._global_usage[today] += tokens

    def record_usage(self, user_key: str, tokens: int) -> None:
        """Record actual tokens consumed after a completed LLM call."""
        if tokens <= 0:
            return
        today = datetime.now(UTC).strftime("%Y-%m-%d")
        self._usage[(user_key, today)] += tokens
        self._global_usage[today] += tokens

    def remaining(self, user_key: str) -> int:
        today = datetime.now(UTC).strftime("%Y-%m-%d")
        user_rem = max(0, self.daily_limit - self._usage[(user_key, today)])
        global_rem = max(0, self.global_daily_limit - self._global_usage[today])
        return min(user_rem, global_rem)


class FakeLLMAdapter:
    """Deterministic fake LLM provider for unit and integration tests."""

    def __init__(
        self,
        responses: Sequence[LLMResponse] | None = None,
        *,
        model_name: str = "fake-llm-v1",
        raise_timeout: bool = False,
        raise_error: bool = False,
    ) -> None:
        self.model_name = model_name
        self._responses = list(responses or [])
        self._raise_timeout = raise_timeout
        self._raise_error = raise_error
        self.calls: list[list[LLMMessage]] = []

    async def generate(
        self,
        messages: Sequence[LLMMessage],
        *,
        tools: Sequence[dict[str, Any]] | None = None,
        response_schema: dict[str, Any] | None = None,
        timeout_seconds: float = 20.0,
    ) -> LLMResponse:
        self.calls.append(list(messages))
        if self._raise_timeout:
            raise TimeoutError(f"LLM request timed out after {timeout_seconds}s")
        if self._raise_error:
            raise RuntimeError("Simulated LLM provider error")
        if self._responses:
            return self._responses.pop(0)
        return LLMResponse(
            content=(
                '{"answer_markdown": "No verified guidance.", '
                '"citations": [], "impact_refs": []}'
            ),
            input_tokens=50,
            output_tokens=20,
            model=self.model_name,
        )

    async def stream(
        self,
        messages: Sequence[LLMMessage],
        *,
        tools: Sequence[dict[str, Any]] | None = None,
        timeout_seconds: float = 20.0,
    ) -> AsyncIterator[str]:
        resp = await self.generate(
            messages, tools=tools, timeout_seconds=timeout_seconds
        )
        for token in resp.content.split(" "):
            yield token + " "


class GeminiLLMAdapter:
    """Google Gemini REST API adapter reading LLM_API_KEY via header (never logged)."""

    _BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

    def __init__(
        self,
        api_key: str,
        *,
        model_name: str = "gemini-2.5-flash",
        client: httpx.AsyncClient | None = None,
    ) -> None:
        if not api_key.strip():
            raise ValueError("Gemini API key must be non-empty.")
        self._api_key = api_key.strip()
        self.model_name = model_name
        self._client = client

    def __repr__(self) -> str:
        return f"GeminiLLMAdapter(model_name={self.model_name!r}, api_key='***')"

    async def generate(
        self,
        messages: Sequence[LLMMessage],
        *,
        tools: Sequence[dict[str, Any]] | None = None,
        response_schema: dict[str, Any] | None = None,
        timeout_seconds: float = 20.0,
    ) -> LLMResponse:
        system_parts: list[dict[str, str]] = []
        contents: list[dict[str, Any]] = []
        for msg in messages:
            if msg.role == "system":
                system_parts.append({"text": msg.content})
            else:
                role = "model" if msg.role == "assistant" else "user"
                contents.append({"role": role, "parts": [{"text": msg.content}]})

        generation_config: dict[str, Any] = {
            "temperature": 0.2,
            "responseMimeType": "application/json",
        }
        if response_schema is not None:
            generation_config["responseSchema"] = response_schema

        body: dict[str, Any] = {
            "contents": contents,
            "generationConfig": generation_config,
        }
        if system_parts:
            body["systemInstruction"] = {"parts": system_parts}

        url = f"{self._BASE_URL}/{self.model_name}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self._api_key,
        }
        try:
            if self._client is not None:
                resp = await self._client.post(
                    url, headers=headers, json=body, timeout=timeout_seconds
                )
                resp.raise_for_status()
                data = resp.json()
            else:
                async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                    resp = await client.post(url, headers=headers, json=body)
                    resp.raise_for_status()
                    data = resp.json()
        except httpx.HTTPStatusError as exc:
            raise RuntimeError(
                f"Gemini API error (HTTP {exc.response.status_code})"
            ) from None
        except httpx.TimeoutException:
            raise TimeoutError(
                f"Gemini API request timed out after {timeout_seconds}s"
            ) from None
        except Exception as exc:
            raise RuntimeError(
                f"Gemini API request failed ({type(exc).__name__})"
            ) from None

        candidates = data.get("candidates") or []
        text = ""
        if candidates:
            parts = (candidates[0].get("content") or {}).get("parts") or []
            text = "".join(str(p.get("text", "")) for p in parts)
        usage = data.get("usageMetadata") or {}
        return LLMResponse(
            content=text,
            input_tokens=int(usage.get("promptTokenCount", 0)),
            output_tokens=int(usage.get("candidatesTokenCount", 0)),
            model=self.model_name,
        )

    async def stream(
        self,
        messages: Sequence[LLMMessage],
        *,
        tools: Sequence[dict[str, Any]] | None = None,
        timeout_seconds: float = 20.0,
    ) -> AsyncIterator[str]:
        resp = await self.generate(
            messages, tools=tools, timeout_seconds=timeout_seconds
        )
        for token in resp.content.split(" "):
            yield token + " "
