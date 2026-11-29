"""Pydantic schemas for household profiles, members, locations, and DPDP consents."""

from datetime import datetime, time
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

AgeBand = Literal["0-5", "6-12", "13-17", "18-59", "60+"]
ConsentType = Literal["location", "health_sensitivity", "alerts", "analytics"]
BudgetBand = Literal["free", "low", "medium"]
SensitivityLevel = Literal["general", "elevated"]


class MemberIn(BaseModel):
    """Household member input. Age bands only; names and DOBs are forbidden."""

    model_config = ConfigDict(extra="forbid")

    age_band: AgeBand
    pregnant: bool | None = None
    respiratory: bool | None = None
    cardiac: bool | None = None


class MemberOut(BaseModel):
    """Household member output."""

    id: UUID
    age_band: AgeBand
    pregnant: bool | None = None
    respiratory: bool | None = None
    cardiac: bool | None = None


class LifestyleIn(BaseModel):
    """Household lifestyle and equipment input."""

    model_config = ConfigDict(extra="forbid")

    commute_modes: list[str] = Field(default_factory=list)
    wfh_days: int = Field(default=0, ge=0, le=7)
    cooking_fuel: str | None = None
    home_type: str | None = None
    has_purifier: bool = False
    purifier_cadr: float | None = Field(default=None, ge=0)
    room_volume_m3: float | None = Field(default=None, gt=0)
    has_ac: bool = False
    has_exhaust: bool = False
    budget_band: BudgetBand = "low"


class LocationIn(BaseModel):
    """Saved location input (coarse cell centroid by default)."""

    model_config = ConfigDict(extra="forbid")

    label: str = Field(min_length=1, max_length=64)
    city: str | None = Field(default=None, max_length=128)
    pincode: str | None = Field(default=None, max_length=16)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    precise: bool = False


class LocationOut(BaseModel):
    """Saved location output."""

    id: UUID
    label: str
    city: str | None = None
    pincode: str | None = None
    cell_id: str | None = None
    lat: float | None = None
    lon: float | None = None
    precise: bool = False
    created_at: datetime


class ConsentIn(BaseModel):
    """Explicit consent record input."""

    model_config = ConfigDict(extra="forbid")

    type: ConsentType
    granted: bool
    policy_version: str = "2026.11"


class ConsentOut(BaseModel):
    """Consent record output."""

    id: UUID
    type: ConsentType
    granted: bool
    policy_version: str
    ts: datetime


class ProfileUpdateIn(BaseModel):
    """Partial or full profile update payload."""

    model_config = ConfigDict(extra="forbid")

    language: str = "en"
    quiet_start: time | None = None
    quiet_end: time | None = None
    household_size: int = Field(default=1, ge=1, le=20)
    members: list[MemberIn] = Field(default_factory=list)
    child_data_confirmed: bool = False
    lifestyle: LifestyleIn | None = None
    locations: list[LocationIn] | None = Field(default=None, max_length=5)


class ProfileOut(BaseModel):
    """Full household profile response."""

    user_id: UUID
    anonymous: bool
    language: str
    quiet_start: time | None = None
    quiet_end: time | None = None
    household_size: int
    members: list[MemberOut]
    device_only_members: bool = False
    lifestyle: LifestyleIn | None = None
    locations: list[LocationOut]
    sensitivity_level: SensitivityLevel
    alert_threshold_aqi: int
    consents: list[ConsentOut]


class ProfileExportOut(BaseModel):
    """Full GDPR/DPDP user data export."""

    exported_at: datetime
    profile: ProfileOut


class DeleteProfileOut(BaseModel):
    """Response for cascading hard delete."""

    deleted: bool
    user_id: UUID
    backup_purge_within_days: int = 30
