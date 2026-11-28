from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class GuardrailLogEntry:
    """Anonymized guardrail trigger record (R12.7)."""

    trigger_type: str
    reason: str
    anonymized_context: str
    ts: datetime = field(default_factory=lambda: datetime.now(UTC))


class GuardrailLogger:
    """Logs guardrail trigger types and anonymized context for review and metrics."""

    def __init__(self) -> None:
        self._entries: list[GuardrailLogEntry] = []
        self._counts: Counter[str] = Counter()

    def record(
        self,
        *,
        trigger_type: str,
        reason: str,
        anonymized_context: str,
    ) -> GuardrailLogEntry:
        entry = GuardrailLogEntry(
            trigger_type=trigger_type,
            reason=reason,
            anonymized_context=anonymized_context[:200],
        )
        self._entries.append(entry)
        self._counts[trigger_type] += 1
        logger.info(
            "guardrail_trigger",
            trigger_type=trigger_type,
            reason=reason,
            anonymized_context=entry.anonymized_context,
        )
        return entry

    def entries(self) -> list[GuardrailLogEntry]:
        return list(self._entries)

    def metrics(self) -> dict[str, int]:
        return dict(self._counts)

    def reset(self) -> None:
        self._entries.clear()
        self._counts.clear()


_DEFAULT_GUARDRAIL_LOGGER = GuardrailLogger()


def get_guardrail_logger() -> GuardrailLogger:
    """Return shared GuardrailLogger instance."""
    return _DEFAULT_GUARDRAIL_LOGGER
