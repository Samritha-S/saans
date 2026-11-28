from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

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
        self._live_total: int = 0
        self._live_rejected: int = 0
        self._live_reasons: Counter[str] = Counter()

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

    def record_live_answer_outcome(
        self,
        *,
        passed: bool,
        reasons: Sequence[str] = (),
    ) -> None:
        """Track how often the output validator rejects a live LLM answer."""
        self._live_total += 1
        if not passed:
            self._live_rejected += 1
            for reason in reasons:
                self._live_reasons[reason] += 1
        logger.info(
            "guardrail_live_summary",
            live_answers_total=self._live_total,
            live_answers_rejected=self._live_rejected,
            live_rejection_rate=self.live_rejection_rate(),
            reasons=list(reasons),
        )

    def live_rejection_rate(self) -> float:
        """Return fraction of live answers rejected by the output validator."""
        if self._live_total == 0:
            return 0.0
        return round(self._live_rejected / self._live_total, 4)

    def summary(self) -> dict[str, Any]:
        """Return guardrail trigger counts and live output-validator rejection metrics."""
        return {
            "counts": dict(self._counts),
            "live_answers_total": self._live_total,
            "live_answers_rejected": self._live_rejected,
            "live_rejection_rate": self.live_rejection_rate(),
            "live_rejection_reasons": dict(self._live_reasons),
        }

    def entries(self) -> list[GuardrailLogEntry]:
        return list(self._entries)

    def metrics(self) -> dict[str, int]:
        return dict(self._counts)

    def reset(self) -> None:
        self._entries.clear()
        self._counts.clear()
        self._live_total = 0
        self._live_rejected = 0
        self._live_reasons.clear()


_DEFAULT_GUARDRAIL_LOGGER = GuardrailLogger()


def get_guardrail_logger() -> GuardrailLogger:
    """Return shared GuardrailLogger instance."""
    return _DEFAULT_GUARDRAIL_LOGGER
