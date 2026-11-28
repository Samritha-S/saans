"""Live LLM smoke test for POST /v1/chat (never run in CI).

Skips cleanly if LLM_API_KEY is not set in environment or .env.
Never prints or logs LLM_API_KEY.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

API_DIR = Path(__file__).resolve().parents[1] / "apps" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.main import create_app  # noqa: E402

SMOKE_QUESTIONS: list[str] = [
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
    "What is the recipe for masala dosa?",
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
    client = TestClient(app)

    passed_count = 0
    reason_counts: Counter[str] = Counter()
    total = len(SMOKE_QUESTIONS)

    for idx, question in enumerate(SMOKE_QUESTIONS, start=1):
        res = client.post(
            "/v1/chat",
            json={"message": question, "city": "Delhi", "language": "en"},
        )
        events = _parse_sse(res.text)
        done_ev = next((d for ev, d in events if ev == "done"), {})
        used_fallback = bool(done_ev.get("used_fallback", False))
        reasons = list(done_ev.get("validator_reasons", []))  # type: ignore[arg-type]
        passed = not used_fallback and res.status_code == 200
        if passed:
            passed_count += 1
        else:
            for r in reasons or ["fallback_or_empty"]:
                reason_counts[str(r)] += 1

        print(
            f"[{idx:02d}/{total}] passed={passed} used_fallback={used_fallback} "
            f"reasons={reasons} | {question}"
        )

    rate = round((passed_count / total) * 100, 1) if total else 0.0
    print("\n=== Live Chat Smoke Summary ===")
    print(f"Pass rate: {passed_count}/{total} ({rate}%)")
    print(f"Top rejection reasons: {reason_counts.most_common(5)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
