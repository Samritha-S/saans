from pathlib import Path

from app.calculator.formulas import CalcResultStore, get_calc_store
from app.safety.output_validator import substitute_calc_placeholders

PROMPT_VERSION = "2026.11.1"
_PROMPTS_DIR = Path(__file__).resolve().parents[4] / "prompts" / "v1"


def load_prompt(name: str, *, language: str = "en") -> str:
    """Load a versioned prompt template from /prompts/v1."""
    path = _PROMPTS_DIR / f"{name}.txt"
    if not path.exists():
        raise FileNotFoundError(f"Prompt asset not found: {path}")
    return path.read_text(encoding="utf-8").replace("{language}", language)


def render_answer_with_calcs(
    answer_markdown: str,
    *,
    store: CalcResultStore | None = None,
) -> str:
    """Substitute {{calc:ID}} placeholders from CalcResultStore (server-side)."""
    calc_store = store or get_calc_store()
    # Build mapping for all known calc_ids in store
    mapping: dict[str, str] = {}
    for cid, res in calc_store._items.items():  # noqa: SLF001
        if res.value is None:
            mapping[cid] = res.label
        else:
            mapping[cid] = f"{res.value} {res.unit}"
    return substitute_calc_placeholders(answer_markdown, mapping)
