"""Roadmap PostgreSQL/PostGIS repository adapter (not wired into runtime)."""

from datetime import time
from typing import cast
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Consent, Household, Lifestyle, Location, Member, User
from app.profile.repository import StoredMember, StoredUser
from app.profile.schemas import (
    AgeBand,
    BudgetBand,
    ConsentIn,
    ConsentOut,
    ConsentType,
    LifestyleIn,
    LocationIn,
    LocationOut,
)


def _row_to_stored_member(m: Member) -> StoredMember:
    """Convert a SQLAlchemy Member row to a StoredMember dataclass."""
    return StoredMember(
        id=m.id,
        age_band=cast(AgeBand, m.age_band),
        pregnant_enc=m.pregnant_enc,
        respiratory_enc=m.respiratory_enc,
        cardiac_enc=m.cardiac_enc,
    )


def _row_to_lifestyle_in(ls_row: Lifestyle) -> LifestyleIn:
    """Convert a SQLAlchemy Lifestyle row to LifestyleIn."""
    return LifestyleIn(
        commute_modes=list(ls_row.commute_modes),
        wfh_days=ls_row.wfh_days,
        cooking_fuel=ls_row.cooking_fuel,
        home_type=ls_row.home_type,
        has_purifier=ls_row.has_purifier,
        purifier_cadr=float(ls_row.purifier_cadr) if ls_row.purifier_cadr else None,
        room_volume_m3=float(ls_row.room_volume_m3) if ls_row.room_volume_m3 else None,
        has_ac=ls_row.has_ac,
        has_exhaust=ls_row.has_exhaust,
        budget_band=cast(BudgetBand, ls_row.budget_band),
    )


def _row_to_location_out(loc: Location) -> LocationOut:
    """Convert a SQLAlchemy Location row to LocationOut."""
    return LocationOut(
        id=loc.id,
        label=loc.label,
        city=loc.city,
        pincode=loc.pincode,
        precise=loc.precise,
        created_at=loc.created_at,
    )


def _row_to_consent_out(row: Consent) -> ConsentOut:
    """Convert a SQLAlchemy Consent row to ConsentOut."""
    return ConsentOut(
        id=row.id,
        type=cast(ConsentType, row.type),
        granted=row.granted,
        policy_version=row.policy_version,
        ts=row.ts,
    )


class SqlAlchemyProfileRepository:
    """PostgreSQL/PostGIS repository with real cascading hard delete."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize repository bound to an AsyncSession."""
        self.session = session

    async def create_user(
        self, *, anonymous: bool = True, device_secret_hash: str | None = None
    ) -> StoredUser:
        """Insert a new user record into PostgreSQL."""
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

    async def _load_members(self, household_id: UUID) -> list[StoredMember]:
        """Fetch all household member rows for household_id."""
        m_res = await self.session.execute(
            select(Member).where(Member.household_id == household_id)
        )
        return [_row_to_stored_member(m) for m in m_res.scalars().all()]

    async def get_user(self, user_id: UUID) -> StoredUser | None:
        """Load StoredUser with household members, lifestyle, locations, and consents."""
        res = await self.session.execute(select(User).where(User.id == user_id))
        user = res.scalar_one_or_none()
        if user is None:
            return None

        hh_res = await self.session.execute(select(Household).where(Household.user_id == user_id))
        hh = hh_res.scalar_one_or_none()
        members = await self._load_members(hh.id) if hh is not None else []

        ls_res = await self.session.execute(select(Lifestyle).where(Lifestyle.user_id == user_id))
        ls_row = ls_res.scalar_one_or_none()
        lifestyle = _row_to_lifestyle_in(ls_row) if ls_row is not None else None

        loc_res = await self.session.execute(select(Location).where(Location.user_id == user_id))
        locations = [_row_to_location_out(loc) for loc in loc_res.scalars().all()]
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
        """Insert a consent record for user_id."""
        row = Consent(
            user_id=user_id,
            type=consent.type,
            granted=consent.granted,
            policy_version=consent.policy_version,
        )
        self.session.add(row)
        await self.session.commit()
        await self.session.refresh(row)
        return _row_to_consent_out(row)

    async def get_consents(self, user_id: UUID) -> list[ConsentOut]:
        """List all consent records for user_id ordered by timestamp."""
        res = await self.session.execute(
            select(Consent).where(Consent.user_id == user_id).order_by(Consent.ts.asc())
        )
        return [_row_to_consent_out(row) for row in res.scalars().all()]

    async def clear_locations(self, user_id: UUID) -> None:
        """Delete all saved locations for user_id."""
        await self.session.execute(delete(Location).where(Location.user_id == user_id))
        await self.session.commit()

    async def clear_member_sensitivity(self, user_id: UUID) -> None:
        """Clear encrypted sensitivity columns for all members of user_id's household."""
        hh_res = await self.session.execute(select(Household).where(Household.user_id == user_id))
        hh = hh_res.scalar_one_or_none()
        if hh is not None:
            m_res = await self.session.execute(select(Member).where(Member.household_id == hh.id))
            for m in m_res.scalars().all():
                m.pregnant_enc = None
                m.respiratory_enc = None
                m.cardiac_enc = None
            await self.session.commit()

    async def _replace_household_members(
        self, user_id: UUID, household_size: int, members: list[StoredMember]
    ) -> None:
        """Upsert household row and replace its member records."""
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

    async def _replace_lifestyle(self, user_id: UUID, lifestyle: LifestyleIn) -> None:
        """Replace the user's lifestyle row."""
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

    async def _replace_locations(self, user_id: UUID, locations: list[LocationIn]) -> None:
        """Replace all saved locations for user_id."""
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
        """Update user profile, household members, lifestyle, and locations in PostgreSQL."""
        res = await self.session.execute(select(User).where(User.id == user_id))
        user = res.scalar_one()
        user.language = language
        user.quiet_start = quiet_start
        user.quiet_end = quiet_end

        effective_members = [] if device_only_members else members
        await self._replace_household_members(user_id, household_size, effective_members)
        if lifestyle is not None:
            await self._replace_lifestyle(user_id, lifestyle)
        if locations is not None:
            await self._replace_locations(user_id, locations)

        await self.session.commit()
        updated = await self.get_user(user_id)
        if updated is None:
            raise RuntimeError(f"User {user_id} missing after profile upsert.")
        return updated

    async def delete_user_cascade(self, user_id: UUID) -> bool:
        """Delete user row and cascade across all dependent tables."""
        res = await self.session.execute(delete(User).where(User.id == user_id))
        await self.session.commit()
        rowcount = getattr(res, "rowcount", 0)
        return bool(rowcount)
