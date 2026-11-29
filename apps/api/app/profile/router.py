"""FastAPI routes for user consents, household profiles, data export, and cascading delete."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.alerts.service import get_alert_store
from app.auth.jwt import get_current_user_id
from app.auth.router import get_profile_service, get_rate_limiter
from app.community.router import get_community_store
from app.core.rate_limit import RateLimiter
from app.profile.schemas import (
    ConsentIn,
    ConsentOut,
    DeleteProfileOut,
    ProfileExportOut,
    ProfileOut,
    ProfileUpdateIn,
)
from app.profile.service import ProfileService

consents_router = APIRouter(prefix="/v1/consents", tags=["consents"])
profile_router = APIRouter(prefix="/v1/profile", tags=["profile"])


@consents_router.post("", response_model=ConsentOut, status_code=201)
async def record_consent(
    payload: ConsentIn,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[ProfileService, Depends(get_profile_service)],
) -> ConsentOut:
    """Record explicit user consent."""
    return await service.record_consent(user_id, payload)


@consents_router.get("", response_model=list[ConsentOut])
async def list_consents(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[ProfileService, Depends(get_profile_service)],
) -> list[ConsentOut]:
    """List user consent records."""
    return await service.get_consents(user_id)


@profile_router.get("", response_model=ProfileOut)
async def read_profile(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[ProfileService, Depends(get_profile_service)],
) -> ProfileOut:
    """Read current household profile."""
    return await service.get_profile(user_id)


@profile_router.put("", response_model=ProfileOut)
async def update_profile(
    payload: ProfileUpdateIn,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[ProfileService, Depends(get_profile_service)],
) -> ProfileOut:
    """Create or update household profile (enforces consent at write time)."""
    return await service.update_profile(user_id, payload)


@profile_router.get("/export", response_model=ProfileExportOut)
async def export_profile(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[ProfileService, Depends(get_profile_service)],
    limiter: Annotated[RateLimiter, Depends(get_rate_limiter)],
) -> ProfileExportOut:
    """Export all user data."""
    await limiter.check(f"profile_export:{user_id}", limit=5, window_seconds=60)
    return await service.export_profile(user_id)


@profile_router.delete("", response_model=DeleteProfileOut)
async def delete_profile(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    service: Annotated[ProfileService, Depends(get_profile_service)],
    limiter: Annotated[RateLimiter, Depends(get_rate_limiter)],
) -> DeleteProfileOut:
    """Permanently delete user and all cascading profile/consent/location rows."""
    await limiter.check(f"profile_delete:{user_id}", limit=5, window_seconds=60)
    get_alert_store().delete_user_data(str(user_id))
    get_community_store().remove_user(str(user_id))
    return await service.delete_profile(user_id)
