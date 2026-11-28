from dataclasses import dataclass, field
from datetime import UTC, datetime, time
from typing import Protocol
from uuid import UUID, uuid4

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.air_quality.geocoding import make_cell_id
from app.db.models import Consent, Household, Lifestyle, Location, Member, User
from app.profile.schemas import (
    AgeBand,
    ConsentIn,
    ConsentOut,
    ConsentType,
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
                cell = make_cell_id(lat, lon) if lat is not None and lon is not None else None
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


class SqlAlchemyProfileRepository:
    """PostgreSQL/PostGIS repository with real cascading hard delete."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_user(
        self, *, anonymous: bool = True, device_secret_hash: str | None = None
    ) -> StoredUser:
        user = User(anonymous=anonymous)
        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        return StoredUser(
            id=user.id,
            created_at=user.created_at,
            anonymous=user.anonymous,
            device_secret_hash=device_secret_hash,
        )

    async def get_user(self, user_id: UUID) -> StoredUser | None:
        res = await self.session.execute(select(User).where(User.id == user_id))
        user = res.scalar_one_or_none()
        if user is None:
            return None

        hh_res = await self.session.execute(select(Household).where(Household.user_id == user_id))
        hh = hh_res.scalar_one_or_none()
        members: list[StoredMember] = []
        if hh is not None:
            m_res = await self.session.execute(select(Member).where(Member.household_id == hh.id))
            for m in m_res.scalars().all():
                members.append(
                    StoredMember(
                        id=m.id,
                        age_band=m.age_band,  # type: ignore[arg-type]
                        pregnant_enc=m.pregnant_enc,
                        respiratory_enc=m.respiratory_enc,
                        cardiac_enc=m.cardiac_enc,
                    )
                )

        ls_res = await self.session.execute(select(Lifestyle).where(Lifestyle.user_id == user_id))
        ls_row = ls_res.scalar_one_or_none()
        lifestyle = (
            LifestyleIn(
                commute_modes=list(ls_row.commute_modes),
                wfh_days=ls_row.wfh_days,
                cooking_fuel=ls_row.cooking_fuel,
                home_type=ls_row.home_type,
                has_purifier=ls_row.has_purifier,
                purifier_cadr=(float(ls_row.purifier_cadr) if ls_row.purifier_cadr else None),
                room_volume_m3=(float(ls_row.room_volume_m3) if ls_row.room_volume_m3 else None),
                has_ac=ls_row.has_ac,
                has_exhaust=ls_row.has_exhaust,
                budget_band=ls_row.budget_band,  # type: ignore[arg-type]
            )
            if ls_row is not None
            else None
        )

        loc_res = await self.session.execute(select(Location).where(Location.user_id == user_id))
        locations = [
            LocationOut(
                id=loc.id,
                label=loc.label,
                city=loc.city,
                pincode=loc.pincode,
                precise=loc.precise,
                created_at=loc.created_at,
            )
            for loc in loc_res.scalars().all()
        ]

        consents = await self.get_consents(user_id)
        return StoredUser(
            id=user.id,
            created_at=user.created_at,
            anonymous=user.anonymous,
            auth_provider=user.auth_provider,
            language=user.language,
            quiet_start=user.quiet_start,
            quiet_end=user.quiet_end,
            household_size=hh.size if hh is not None else 1,
            members=members,
            lifestyle=lifestyle,
            locations=locations,
            consents=consents,
        )

    async def add_consent(self, user_id: UUID, consent: ConsentIn) -> ConsentOut:
        row = Consent(
            user_id=user_id,
            type=consent.type,
            granted=consent.granted,
            policy_version=consent.policy_version,
        )
        self.session.add(row)
        await self.session.commit()
        await self.session.refresh(row)
        consent_type: ConsentType = row.type  # type: ignore[assignment]
        return ConsentOut(
            id=row.id,
            type=consent_type,
            granted=row.granted,
            policy_version=row.policy_version,
            ts=row.ts,
        )

    async def get_consents(self, user_id: UUID) -> list[ConsentOut]:
        res = await self.session.execute(
            select(Consent).where(Consent.user_id == user_id).order_by(Consent.ts.asc())
        )
        out: list[ConsentOut] = []
        for row in res.scalars().all():
            consent_type: ConsentType = row.type  # type: ignore[assignment]
            out.append(
                ConsentOut(
                    id=row.id,
                    type=consent_type,
                    granted=row.granted,
                    policy_version=row.policy_version,
                    ts=row.ts,
                )
            )
        return out

    async def clear_locations(self, user_id: UUID) -> None:
        await self.session.execute(delete(Location).where(Location.user_id == user_id))
        await self.session.commit()

    async def clear_member_sensitivity(self, user_id: UUID) -> None:
        hh_res = await self.session.execute(select(Household).where(Household.user_id == user_id))
        hh = hh_res.scalar_one_or_none()
        if hh is not None:
            m_res = await self.session.execute(select(Member).where(Member.household_id == hh.id))
            for m in m_res.scalars().all():
                m.pregnant_enc = None
                m.respiratory_enc = None
                m.cardiac_enc = None
            await self.session.commit()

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
        res = await self.session.execute(select(User).where(User.id == user_id))
        user = res.scalar_one()
        user.language = language
        user.quiet_start = quiet_start
        user.quiet_end = quiet_end

        hh_res = await self.session.execute(select(Household).where(Household.user_id == user_id))
        hh = hh_res.scalar_one_or_none()
        if hh is None:
            hh = Household(user_id=user_id, size=household_size)
            self.session.add(hh)
            await self.session.flush()
        else:
            hh.size = household_size
            await self.session.execute(delete(Member).where(Member.household_id == hh.id))

        for m in members:
            self.session.add(
                Member(
                    id=m.id,
                    household_id=hh.id,
                    age_band=m.age_band,
                    pregnant_enc=m.pregnant_enc,
                    respiratory_enc=m.respiratory_enc,
                    cardiac_enc=m.cardiac_enc,
                )
            )

        if lifestyle is not None:
            await self.session.execute(delete(Lifestyle).where(Lifestyle.user_id == user_id))
            self.session.add(
                Lifestyle(
                    user_id=user_id,
                    commute_modes=lifestyle.commute_modes,
                    wfh_days=lifestyle.wfh_days,
                    cooking_fuel=lifestyle.cooking_fuel,
                    home_type=lifestyle.home_type,
                    has_purifier=lifestyle.has_purifier,
                    purifier_cadr=lifestyle.purifier_cadr,
                    room_volume_m3=lifestyle.room_volume_m3,
                    has_ac=lifestyle.has_ac,
                    has_exhaust=lifestyle.has_exhaust,
                    budget_band=lifestyle.budget_band,
                )
            )

        if locations is not None:
            await self.session.execute(delete(Location).where(Location.user_id == user_id))
            for loc in locations:
                self.session.add(
                    Location(
                        user_id=user_id,
                        label=loc.label,
                        city=loc.city,
                        pincode=loc.pincode,
                        precise=loc.precise,
                    )
                )

        await self.session.commit()
        updated = await self.get_user(user_id)
        assert updated is not None
        return updated

    async def delete_user_cascade(self, user_id: UUID) -> bool:
        res = await self.session.execute(delete(User).where(User.id == user_id))
        await self.session.commit()
        return bool(res.rowcount)  # type: ignore[attr-defined]
