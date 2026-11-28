from collections import defaultdict
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol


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
        timeout_seconds: float = 20.0,
    ) -> LLMResponse: ...

    async def stream(
        self,
        messages: Sequence[LLMMessage],
        *,
        tools: Sequence[dict[str, Any]] | None = None,
        timeout_seconds: float = 20.0,
    ) -> AsyncIterator[str]: ...


class TokenBudgetTracker:
    """Tracks per-user daily token spend (NFR8)."""

    def __init__(self, daily_limit: int = 20_000) -> None:
        self.daily_limit = daily_limit
        self._usage: dict[tuple[str, str], int] = defaultdict(int)

    def check_and_consume(self, user_key: str, tokens: int) -> None:
        today = datetime.now(UTC).strftime("%Y-%m-%d")
        key = (user_key, today)
        if self._usage[key] + tokens > self.daily_limit:
            raise TokenBudgetExceededError("Daily assistant token budget exceeded.")
        self._usage[key] += tokens

    def remaining(self, user_key: str) -> int:
        today = datetime.now(UTC).strftime("%Y-%m-%d")
        return max(0, self.daily_limit - self._usage[(user_key, today)])


class FakeLLMAdapter:
    """Deterministic fake LLM provider for unit and integration tests."""

    def __init__(
        self,
        responses: Sequence[LLMResponse] | None = None,
        *,
        model_name: str = "fake-llm-v1",
        raise_timeout: bool = False,
    ) -> None:
        self.model_name = model_name
        self._responses = list(responses or [])
        self._raise_timeout = raise_timeout
        self.calls: list[list[LLMMessage]] = []

    async def generate(
        self,
        messages: Sequence[LLMMessage],
        *,
        tools: Sequence[dict[str, Any]] | None = None,
        timeout_seconds: float = 20.0,
    ) -> LLMResponse:
        self.calls.append(list(messages))
        if self._raise_timeout:
            raise TimeoutError(f"LLM request timed out after {timeout_seconds}s")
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
        resp = await self.generate(messages, tools=tools, timeout_seconds=timeout_seconds)
        for token in resp.content.split(" "):
            yield token + " "
