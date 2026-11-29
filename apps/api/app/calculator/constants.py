"""Loader and typed registry for versioned Impact Calculator constants."""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import yaml

CONSTANTS_PATH = Path(__file__).with_name("constants.yaml")

ConstantType = Literal["measured_literature", "product_choice", "definitional"]
VerifiedBy = Literal["agent", "human"]


@dataclass(frozen=True)
class ConstantEntry:
    """Single versioned constant with type, source citation, URL, and verification metadata."""

    key: str
    value: float
    unit: str
    type: ConstantType
    source: str
    source_url: str
    verified: bool
    verified_on: str | None
    verified_by: VerifiedBy | None = None


@dataclass(frozen=True)
class ConstantsRegistry:
    """Versioned registry of Impact Calculator constants."""

    version: str
    entries: dict[str, ConstantEntry]

    def get(self, key: str) -> ConstantEntry:
        """Return a constant entry by key or raise KeyError if unknown."""
        if key not in self.entries:
            raise KeyError(f"Unknown calculator constant: {key}")
        return self.entries[key]

    def unverified_factual_keys(self) -> list[str]:
        """Return keys of factual/definitional constants with verified=False."""
        return [k for k, e in self.entries.items() if e.type != "product_choice" and not e.verified]


@lru_cache
def load_constants() -> ConstantsRegistry:
    """Load and cache constants.yaml."""
    raw: dict[str, Any] = yaml.safe_load(CONSTANTS_PATH.read_text(encoding="utf-8"))
    version = str(raw["version"])
    entries: dict[str, ConstantEntry] = {}
    for key, item in raw["constants"].items():
        c_type: ConstantType = item["type"]
        v_by: VerifiedBy | None = item.get("verified_by")
        entries[str(key)] = ConstantEntry(
            key=str(key),
            value=float(item["value"]),
            unit=str(item["unit"]),
            type=c_type,
            source=str(item["source"]),
            source_url=str(item.get("source_url") or ""),
            verified=bool(item["verified"]),
            verified_on=str(item["verified_on"]) if item.get("verified_on") else None,
            verified_by=v_by,
        )
    return ConstantsRegistry(version=version, entries=entries)
