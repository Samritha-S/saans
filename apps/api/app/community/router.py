"""Privacy-first neighbourhood group endpoints (in-memory, aggregate-only)."""

import secrets
import string
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Annotated
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.air_quality.geocoding import lookup_location
from app.air_quality.ingestion import AirQualityService
from app.air_quality.router import get_air_quality_service
from app.auth.jwt import get_current_user_id
from app.auth.router import get_rate_limiter
from app.core.rate_limit import RateLimiter

router = APIRouter(prefix="/v1/community", tags=["community"])

_CODE_ALPHABET = string.ascii_uppercase + string.digits
INVITE_CODE_LENGTH = 8
MAX_CODE_ALLOCATION_ATTEMPTS = 20
MIN_AGGREGATE_MEMBERS = 5
SALEM_DEFAULT_AQI = 75
DEFAULT_CITY_AQI = 220
CHALLENGE_TITLE = "No-burn week (zero leaf or waste burning)"


@dataclass
class CommunityGroup:
    """In-memory neighbourhood group storing only anonymous member/opt-in sets."""

    invite_code: str
    label: str
    city: str
    members: set[str] = field(default_factory=set)
    following_plan: set[str] = field(default_factory=set)
    challenge_joined: set[str] = field(default_factory=set)


class InMemoryCommunityStore:
    """In-memory store for neighbourhood groups (no names, photos, or PII)."""

    def __init__(self) -> None:
        """Initialize empty invite_code -> CommunityGroup mapping."""
        self._groups: dict[str, CommunityGroup] = {}

    def _new_code(self) -> str:
        for _ in range(MAX_CODE_ALLOCATION_ATTEMPTS):
            code = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(INVITE_CODE_LENGTH))
            if code not in self._groups:
                return code
        raise RuntimeError("Could not allocate invite code.")

    def create_group(self, *, owner_id: str, label: str, city: str) -> CommunityGroup:
        """Create a new neighbourhood group and add owner_id as its first member."""
        code = self._new_code()
        group = CommunityGroup(
            invite_code=code,
            label=label,
            city=city,
            members={owner_id},
        )
        self._groups[code] = group
        return group

    def join_group(self, *, user_id: str, invite_code: str) -> CommunityGroup | None:
        """Add user_id to the group matching invite_code if found."""
        group = self._groups.get(invite_code.strip().upper())
        if group is None:
            return None
        group.members.add(user_id)
        return group

    def get_group(self, invite_code: str) -> CommunityGroup | None:
        """Look up a group by its invite_code (case-insensitive)."""
        return self._groups.get(invite_code.strip().upper())

    def remove_user(self, user_id: str) -> None:
        """Remove user_id from all groups and opt-in counters."""
        for group in self._groups.values():
            group.members.discard(user_id)
            group.following_plan.discard(user_id)
            group.challenge_joined.discard(user_id)

    def reset(self) -> None:
        """Clear all groups from memory."""
        self._groups.clear()


@lru_cache
def get_community_store() -> InMemoryCommunityStore:
    """Return singleton InMemoryCommunityStore."""
    return InMemoryCommunityStore()


class CreateGroupIn(BaseModel):
    """Request to create an anonymous neighbourhood group."""

    label: str = Field(min_length=2, max_length=60)
    city: str = Field(default="Delhi", min_length=2, max_length=60)


class JoinGroupIn(BaseModel):
    """Request to join a group using an invite code."""

    invite_code: str = Field(min_length=4, max_length=12)


class GroupToggleIn(BaseModel):
    """Anonymous opt-in toggle for plan following or shared challenge."""

    opted_in: bool = True


class CommunityGroupAggregateOut(BaseModel):
    """Aggregate-only group view (no names, photos, or individual records)."""

    invite_code: str
    label: str
    city: str
    member_count: int
    aggregates_hidden: bool = False
    avg_aqi: int | None = None
    following_plan_count: int | None = None
    challenge_title: str
    challenge_participants: int | None = None
    user_following_plan: bool
    user_joined_challenge: bool


async def _resolve_group_city_aqi(city: str, air_service: AirQualityService) -> int:
    """Fetch current city AQI or return city default fallback."""
    default_aqi = SALEM_DEFAULT_AQI if city.lower() == "salem" else DEFAULT_CITY_AQI
    geo = lookup_location(city)
    if geo is None:
        return default_aqi
    try:
        current = await air_service.get_current_air(geo.lat, geo.lon, geo.cell_id)
        if current.reading.aqi is not None:
            return current.reading.aqi
    except (RuntimeError, TimeoutError, httpx.HTTPError, ValueError):
        pass
    return default_aqi


async def _to_aggregate(
    group: CommunityGroup,
    *,
    user_id: str,
    air_service: AirQualityService,
) -> CommunityGroupAggregateOut:
    """Build k-anonymous aggregate response (suppresses counts below 5 members)."""
    member_count = len(group.members)
    hidden = member_count < MIN_AGGREGATE_MEMBERS
    avg_aqi = None if hidden else await _resolve_group_city_aqi(group.city, air_service)
    return CommunityGroupAggregateOut(
        invite_code=group.invite_code,
        label=group.label,
        city=group.city,
        member_count=member_count,
        aggregates_hidden=hidden,
        avg_aqi=avg_aqi,
        following_plan_count=None if hidden else len(group.following_plan),
        challenge_title=CHALLENGE_TITLE,
        challenge_participants=None if hidden else len(group.challenge_joined),
        user_following_plan=user_id in group.following_plan,
        user_joined_challenge=user_id in group.challenge_joined,
    )


def _require_member_group(
    store: InMemoryCommunityStore, invite_code: str, user_id: str
) -> CommunityGroup:
    """Return group if it exists and user_id is a member, else raise 404/403."""
    group = store.get_group(invite_code)
    if group is None:
        raise HTTPException(status_code=404, detail="Group invite code not found.")
    if user_id not in group.members:
        raise HTTPException(status_code=403, detail="Join this group with its invite code first.")
    return group


@router.post("/groups", response_model=CommunityGroupAggregateOut, status_code=201)
async def create_group(
    payload: CreateGroupIn,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    store: Annotated[InMemoryCommunityStore, Depends(get_community_store)],
    air_service: Annotated[AirQualityService, Depends(get_air_quality_service)],
    limiter: Annotated[RateLimiter, Depends(get_rate_limiter)],
) -> CommunityGroupAggregateOut:
    """Create a neighbourhood group with an invite code (rate-limited)."""
    await limiter.check(f"community_create:{user_id}", limit=5, window_seconds=60)
    geo = lookup_location(payload.city)
    city_name = geo.city if geo else payload.city.strip()
    group = store.create_group(owner_id=str(user_id), label=payload.label.strip(), city=city_name)
    return await _to_aggregate(group, user_id=str(user_id), air_service=air_service)


@router.post("/groups/join", response_model=CommunityGroupAggregateOut)
async def join_group(
    payload: JoinGroupIn,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    store: Annotated[InMemoryCommunityStore, Depends(get_community_store)],
    air_service: Annotated[AirQualityService, Depends(get_air_quality_service)],
    limiter: Annotated[RateLimiter, Depends(get_rate_limiter)],
) -> CommunityGroupAggregateOut:
    """Join a neighbourhood group with an invite code (rate-limited)."""
    await limiter.check(f"community_join:{user_id}", limit=10, window_seconds=60)
    group = store.join_group(user_id=str(user_id), invite_code=payload.invite_code)
    if group is None:
        raise HTTPException(status_code=404, detail="Group invite code not found.")
    return await _to_aggregate(group, user_id=str(user_id), air_service=air_service)


@router.get("/groups/{invite_code}", response_model=CommunityGroupAggregateOut)
async def get_group(
    invite_code: str,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    store: Annotated[InMemoryCommunityStore, Depends(get_community_store)],
    air_service: Annotated[AirQualityService, Depends(get_air_quality_service)],
) -> CommunityGroupAggregateOut:
    """Return aggregate-only stats for a group the caller belongs to."""
    uid = str(user_id)
    group = _require_member_group(store, invite_code, uid)
    return await _to_aggregate(group, user_id=uid, air_service=air_service)


@router.post("/groups/{invite_code}/plan", response_model=CommunityGroupAggregateOut)
async def toggle_plan_follow(
    invite_code: str,
    payload: GroupToggleIn,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    store: Annotated[InMemoryCommunityStore, Depends(get_community_store)],
    air_service: Annotated[AirQualityService, Depends(get_air_quality_service)],
) -> CommunityGroupAggregateOut:
    """Anonymously opt in/out of the group's 'following today's plan' counter."""
    uid = str(user_id)
    group = _require_member_group(store, invite_code, uid)
    if payload.opted_in:
        group.following_plan.add(uid)
    else:
        group.following_plan.discard(uid)
    return await _to_aggregate(group, user_id=uid, air_service=air_service)


@router.post("/groups/{invite_code}/challenge", response_model=CommunityGroupAggregateOut)
async def toggle_challenge(
    invite_code: str,
    payload: GroupToggleIn,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    store: Annotated[InMemoryCommunityStore, Depends(get_community_store)],
    air_service: Annotated[AirQualityService, Depends(get_air_quality_service)],
) -> CommunityGroupAggregateOut:
    """Anonymously opt in/out of the shared No-burn week challenge."""
    uid = str(user_id)
    group = _require_member_group(store, invite_code, uid)
    if payload.opted_in:
        group.challenge_joined.add(uid)
    else:
        group.challenge_joined.discard(uid)
    return await _to_aggregate(group, user_id=uid, air_service=air_service)
