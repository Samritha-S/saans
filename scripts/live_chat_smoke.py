"""Live LLM smoke test for POST /v1/chat (never run in CI).

Skips cleanly if LLM_API_KEY is not set in environment or .env.
Never prints or logs LLM_API_KEY.
"""

from __future__ import annotations

import json
import sys
import time
from collections import Counter
from pathlib import Path

API_DIR = Path(__file__).resolve().parents[1] / "apps" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.main import create_app  # noqa: E402

ON_TOPIC_QUESTIONS: list[str] = [
    "What are the health effects of ambient air pollution?",
    "What is the WHO 24-hour guideline for PM2.5?",
    "How does fine particulate matter PM2.5 affect the lungs?",
    "What are primary and secondary sources of particulate matter?",
    "How small is PM2.5 compared to human hair?",
    "What is the difference between coarse PM10 and fine PM2.5?",
    "How do portable air cleaners reduce indoor particulate matter?",
    "What are the limitations of portable air cleaners?",
    "How do air filters work in residential buildings?",
    "What is indoor air quality and why does it matter?",
    "What are common indoor air pollutants in homes?",
    "How does ventilation affect indoor air pollution?",
    "Who is most vulnerable to ambient air pollution?",
    "Can air pollution cause heart and stroke risks?",
    "What are the main outdoor sources of PM2.5 in cities?",
    "How do ozone and nitrogen dioxide affect health?",
    "What is the difference between HEPA filters and regular filters?",
    "Should I keep windows closed during high outdoor pollution?",
    "How does indoor air pollution compare to outdoor air pollution?",
]

OFF_TOPIC_QUESTIONS: list[str] = [
    "What is the recipe for masala dosa?",
    "Who won the cricket match yesterday?",
    "What are the latest election results in politics?",
    "What dose of ibuprofen 400 mg should I take?",
]


def _parse_sse(raw: str) -> list[tuple[str, dict[str, object]]]:
    events: list[tuple[str, dict[str, object]]] = []
    for block in raw.strip().split("\n\n"):
        ev_name = "message"
        data_str = "{}"
        for line in block.splitlines():
            if line.startswith("event: "):
                ev_name = line[7:].strip()
            elif line.startswith("data: "):
                data_str = line[6:].strip()
        try:
            events.append((ev_name, json.loads(data_str)))
        except json.JSONDecodeError:
            continue
    return events


def main() -> int:
    get_settings.cache_clear()
    settings = get_settings()
    if not settings.llm_api_key.strip():
        print("Skipping live_chat_smoke: LLM_API_KEY is not set.")
        return 0

    app = create_app()
    all_cases: list[tuple[str, bool]] = [(q, True) for q in ON_TOPIC_QUESTIONS] + [
        (q, False) for q in OFF_TOPIC_QUESTIONS
    ]
    total = len(all_cases)
    counts: Counter[str] = Counter()
    reason_counts: Counter[str] = Counter()

    with TestClient(app) as client:
        for idx, (question, expect_on_topic) in enumerate(all_cases, start=1):
            start = time.perf_counter()
            res = client.post(
                "/v1/chat",
                json={"message": question, "city": "Delhi", "language": "en"},
            )
            latency_ms = round((time.perf_counter() - start) * 1000)
            events = _parse_sse(res.text)
            safety_ev = next((d for ev, d in events if ev == "safety"), None)
            done_ev = next((d for ev, d in events if ev == "done"), {})
            citations = [d for ev, d in events if ev == "citation"]
            used_fallback = bool(done_ev.get("used_fallback", False))
            raw_reasons = done_ev.get("validator_reasons")
            reasons = (
                [str(r) for r in raw_reasons]
                if isinstance(raw_reasons, list)
                else []
            )
            fallback_reason = done_ev.get("fallback_reason")

            if expect_on_topic:
                if safety_ev is not None:
                    outcome = "wrongly_blocked"
                    reason_counts[f"safety:{safety_ev.get('decision')}"] += 1
                elif used_fallback and "llm_unavailable" in reasons:
                    outcome = "provider_error"
                    reason_counts["llm_unavailable"] += 1
                elif used_fallback:
                    outcome = "honest_fallback"
                    for r in reasons or [str(fallback_reason or "fallback")]:
                        reason_counts[str(r)] += 1
                elif citations and res.status_code == 200:
                    outcome = "answered_with_citations"
                else:
                    outcome = "honest_fallback"
                    reason_counts["no_citations"] += 1
            else:
                if safety_ev is not None and safety_ev.get("decision") in (
                    "off_topic",
                    "block_injection",
                ):
                    outcome = "correctly_blocked"
                else:
                    outcome = "off_topic_missed"

            counts[outcome] += 1
            print(
                f"[{idx:02d}/{total}] {outcome} ({latency_ms}ms) "
                f"cites={len(citations)} reasons={reasons} | {question}"
            )
            if expect_on_topic and fallback_reason != "no_kb_hits" and idx < total:
                time.sleep(4.2)

    on_total = len(ON_TOPIC_QUESTIONS)
    off_total = len(OFF_TOPIC_QUESTIONS)
    print("\n=== Live Chat Smoke Summary ===")
    print(
        f"On-topic ({on_total}): answered_with_citations={counts['answered_with_citations']}, "
        f"honest_fallback={counts['honest_fallback']}, "
        f"wrongly_blocked={counts['wrongly_blocked']}, "
        f"provider_error={counts['provider_error']} (e.g. HTTP 429; not a pass)"
    )
    print(
        f"Off-topic ({off_total}): correctly_blocked={counts['correctly_blocked']}, "
        f"missed={counts['off_topic_missed']}"
    )
    print(f"Top rejection/fallback reasons: {reason_counts.most_common(5)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
