from dataclasses import dataclass, field
from datetime import UTC, datetime, time
from typing import Protocol
from uuid import UUID, uuid4

from app.air_quality.geocoding import make_cell_id
from app.profile.schemas import (
    AgeBand,
    ConsentIn,
    ConsentOut,
    LifestyleIn,
    LocationIn,
    LocationOut,
)


@dataclass
class StoredMember:
    id: UUID
    age_band: AgeBand
    pregnant_enc: str | None = None
    respiratory_enc: str | None = None
    cardiac_enc: str | None = None


@dataclass
class StoredUser:
    id: UUID
    created_at: datetime
    anonymous: bool = True
    device_secret_hash: str | None = None
    auth_provider: str | None = None
    language: str = "en"
    quiet_start: time | None = None
    quiet_end: time | None = None
    household_size: int = 1
    members: list[StoredMember] = field(default_factory=list)
    device_only_members: bool = False
    lifestyle: LifestyleIn | None = None
    locations: list[LocationOut] = field(default_factory=list)
    consents: list[ConsentOut] = field(default_factory=list)


class ProfileRepository(Protocol):
    """Persistence interface for users, consents, and household profiles."""

    async def create_user(
        self, *, anonymous: bool = True, device_secret_hash: str | None = None
    ) -> StoredUser: ...
    async def get_user(self, user_id: UUID) -> StoredUser | None: ...
    async def add_consent(self, user_id: UUID, consent: ConsentIn) -> ConsentOut: ...
    async def get_consents(self, user_id: UUID) -> list[ConsentOut]: ...
    async def clear_locations(self, user_id: UUID) -> None: ...
    async def clear_member_sensitivity(self, user_id: UUID) -> None: ...
    async def upsert_profile(
        self,
        user_id: UUID,
        *,
        language: str,
        quiet_start: time | None,
        quiet_end: time | None,
        household_size: int,
        members: list[StoredMember],
        device_only_members: bool,
        lifestyle: LifestyleIn | None,
        locations: list[LocationIn] | None,
    ) -> StoredUser: ...
    async def delete_user_cascade(self, user_id: UUID) -> bool: ...


class InMemoryProfileRepository:
    """In-memory repository for unit and API integration tests."""

    def __init__(self) -> None:
        self.users: dict[UUID, StoredUser] = {}

    async def create_user(
        self, *, anonymous: bool = True, device_secret_hash: str | None = None
    ) -> StoredUser:
        uid = uuid4()
        user = StoredUser(
            id=uid,
            created_at=datetime.now(UTC),
            anonymous=anonymous,
            device_secret_hash=device_secret_hash,
        )
        self.users[uid] = user
        return user

    async def get_user(self, user_id: UUID) -> StoredUser | None:
        return self.users.get(user_id)

    async def add_consent(self, user_id: UUID, consent: ConsentIn) -> ConsentOut:
        user = self.users[user_id]
        record = ConsentOut(
            id=uuid4(),
            type=consent.type,
            granted=consent.granted,
            policy_version=consent.policy_version,
            ts=datetime.now(UTC),
        )
        user.consents.append(record)
        return record

    async def get_consents(self, user_id: UUID) -> list[ConsentOut]:
        user = self.users.get(user_id)
        return list(user.consents) if user else []

    async def clear_locations(self, user_id: UUID) -> None:
        user = self.users.get(user_id)
        if user is not None:
            user.locations = []

    async def clear_member_sensitivity(self, user_id: UUID) -> None:
        user = self.users.get(user_id)
        if user is not None:
            for m in user.members:
                m.pregnant_enc = None
                m.respiratory_enc = None
                m.cardiac_enc = None

    async def upsert_profile(
        self,
        user_id: UUID,
        *,
        language: str,
        quiet_start: time | None,
        quiet_end: time | None,
        household_size: int,
        members: list[StoredMember],
        device_only_members: bool,
        lifestyle: LifestyleIn | None,
        locations: list[LocationIn] | None,
    ) -> StoredUser:
        user = self.users[user_id]
        user.language = language
        user.quiet_start = quiet_start
        user.quiet_end = quiet_end
        user.household_size = household_size
        user.members = members
        user.device_only_members = device_only_members
        if lifestyle is not None:
            user.lifestyle = lifestyle
        if locations is not None:
            now = datetime.now(UTC)
            stored_locs: list[LocationOut] = []
            for loc in locations:
                lat = loc.lat if loc.precise or loc.lat is None else round(loc.lat, 2)
                lon = loc.lon if loc.precise or loc.lon is None else round(loc.lon, 2)
                cell = (
                    make_cell_id(lat, lon)
                    if lat is not None and lon is not None
                    else None
                )
                stored_locs.append(
                    LocationOut(
                        id=uuid4(),
                        label=loc.label,
                        city=loc.city,
                        pincode=loc.pincode,
                        cell_id=cell,
                        lat=lat,
                        lon=lon,
                        precise=loc.precise,
                        created_at=now,
                    )
                )
            user.locations = stored_locs
        return user

    async def delete_user_cascade(self, user_id: UUID) -> bool:
        return self.users.pop(user_id, None) is not None
