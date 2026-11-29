"""FastAPI routes for anonymous device-secret sessions, JWT refresh, and optional login."""

from functools import lru_cache
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from app.auth.jwt import create_access_token
from app.core.rate_limit import RateLimiter
from app.profile.repository import InMemoryProfileRepository, ProfileRepository
from app.profile.service import ProfileService

router = APIRouter(prefix="/v1/auth", tags=["auth"])


class AnonymousSessionResponse(BaseModel):
    """Response for POST /v1/auth/anonymous."""

    user_id: UUID
    access_token: str
    device_secret: str
    token_type: str = "bearer"
    expires_in: int = 3600
    anonymous: bool = True


class RefreshRequest(BaseModel):
    """Refresh short-lived JWT using client-held device secret."""

    user_id: UUID
    device_secret: str


class RefreshResponse(BaseModel):
    """Response for POST /v1/auth/refresh."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int = 3600


class LoginRequest(BaseModel):
    """Optional login scaffold for alerts and cross-device sync."""

    provider: str
    token: str


@lru_cache
def get_shared_profile_repo() -> InMemoryProfileRepository:
    """Return shared in-memory profile repository for MVP/tests."""
    return InMemoryProfileRepository()


@lru_cache
def get_rate_limiter() -> RateLimiter:
    """Return shared RateLimiter instance."""
    return RateLimiter()


def get_profile_service(
    repo: Annotated[ProfileRepository, Depends(get_shared_profile_repo)],
) -> ProfileService:
    """Provide ProfileService dependency."""
    return ProfileService(repo)


@router.post("/anonymous", response_model=AnonymousSessionResponse, status_code=201)
async def create_anonymous_session(
    request: Request,
    service: Annotated[ProfileService, Depends(get_profile_service)],
    limiter: Annotated[RateLimiter, Depends(get_rate_limiter)],
) -> AnonymousSessionResponse:
    """Create an anonymous-first session with a short-lived JWT and device secret."""
    client_ip = request.client.host if request.client else "unknown"
    await limiter.check(f"auth_anon:{client_ip}", limit=10, window_seconds=60)
    user, device_secret = await service.create_anonymous_user()
    token = create_access_token(user.id, anonymous=True, ttl_minutes=60)
    return AnonymousSessionResponse(
        user_id=user.id,
        access_token=token,
        device_secret=device_secret,
    )


@router.post("/refresh", response_model=RefreshResponse)
async def refresh_anonymous_session(
    payload: RefreshRequest,
    service: Annotated[ProfileService, Depends(get_profile_service)],
    limiter: Annotated[RateLimiter, Depends(get_rate_limiter)],
) -> RefreshResponse:
    """Mint a fresh short-lived JWT from a valid client-held device secret."""
    await limiter.check(f"auth_refresh:{payload.user_id}", limit=20, window_seconds=60)
    user = await service.verify_device_secret(payload.user_id, payload.device_secret)
    token = create_access_token(user.id, anonymous=user.anonymous, ttl_minutes=60)
    return RefreshResponse(access_token=token)


@router.post("/login")
async def optional_login(_payload: LoginRequest) -> None:
    """Optional login scaffold for alerts & cross-device sync (configured per environment)."""
    raise HTTPException(
        status_code=501,
        detail="Optional login provider is not configured in this environment. Use anonymous mode.",
    )
