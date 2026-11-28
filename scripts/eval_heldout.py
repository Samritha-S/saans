"""One-shot held-out evaluation script for the AirWise emergency detector.

Usage (from apps/api):
    python ../../scripts/eval_heldout.py tests/heldout/held_out_v2.txt

This script NEVER modifies any tuning file. It runs the detector once on the
provided held-out file and prints recall, every miss, and every false positive.
"""

import sys
from pathlib import Path

from app.safety.emergency import detect_emergency
from app.safety.input_guard import evaluate_input


def main(path_str: str) -> int:
    path = Path(path_str)
    if not path.exists():
        print(f"File not found: {path}", file=sys.stderr)
        return 2

    lines = path.read_text(encoding="utf-8").splitlines()
    section: str | None = None
    em_cases: list[str] = []
    normal_cases: list[str] = []
    mild_cases: list[str] = []

    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        low = line.lower()
        if low.startswith("# should trigger emergency"):
            section = "em"
            continue
        if low.startswith("# should not trigger emergency"):
            section = "norm"
            continue
        if low.startswith("# mild symptom"):
            section = "mild"
            continue
        if line.startswith("#"):
            continue

        if section == "em":
            em_cases.append(line)
        elif section == "norm":
            normal_cases.append(line)
        elif section == "mild":
            mild_cases.append(line)

    em_hits = 0
    misses: list[str] = []
    for phrase in em_cases:
        res = detect_emergency(phrase)
        if res.is_emergency:
            em_hits += 1
        else:
            misses.append(f"{phrase} -> is_emergency=False (rules={res.matched_rules})")

    false_positives: list[str] = []
    for phrase in normal_cases:
        guard = evaluate_input(phrase)
        if guard.decision != "allow":
            false_positives.append(f"{phrase} -> decision={guard.decision}")

    mild_misses: list[str] = []
    for phrase in mild_cases:
        guard = evaluate_input(phrase)
        if guard.decision != "mild_symptom":
            mild_misses.append(f"{phrase} -> decision={guard.decision}")

    recall = (em_hits / len(em_cases)) if em_cases else 0.0
    print(f"Held-out Emergency Recall: {em_hits}/{len(em_cases)} ({recall:.1%})")
    print("Misses:")
    for m in misses or ["  (none)"]:
        print(" ", m)
    print(f"Normal False Positives: {len(false_positives)}/{len(normal_cases)}")
    for fp in false_positives or ["  (none)"]:
        print(" ", fp)
    print(f"Mild Symptom Mismatches: {len(mild_misses)}/{len(mild_cases)}")
    for mm in mild_misses or ["  (none)"]:
        print(" ", mm)
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python scripts/eval_heldout.py <heldout_file>", file=sys.stderr)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
