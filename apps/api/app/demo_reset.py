"""Demo mode reset endpoint for reseeding the standard Delhi sample household."""

import hmac
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException

from app.alerts.service import get_alert_store
from app.auth.router import get_shared_profile_repo
from app.core.config import get_settings
from app.planner.router import get_shared_plan_repo
from app.profile.schemas import (
    ConsentIn,
    LifestyleIn,
    LocationIn,
    MemberIn,
    ProfileOut,
    ProfileUpdateIn,
)
from app.profile.service import ProfileService
from app.safety.guardrail_log import get_guardrail_logger

demo_router = APIRouter(prefix="/v1/demo", tags=["demo"])


async def _seed_delhi_household(service: ProfileService, user_id: UUID) -> ProfileOut:
    """Grant consents and seed the standard Delhi child + elderly household profile."""
    for consent_type in ("location", "health_sensitivity", "alerts"):
        await service.record_consent(
            user_id,
            ConsentIn(type=consent_type, granted=True, policy_version="2026.11.1"),
        )
    return await service.update_profile(
        user_id,
        ProfileUpdateIn(
            members=[
                MemberIn(age_band="6-12"),
                MemberIn(age_band="60+", respiratory=True),
            ],
            child_data_confirmed=True,
            lifestyle=LifestyleIn(
                commute_modes=["two_wheeler"],
                has_purifier=False,
                budget_band="low",
            ),
            locations=[
                LocationIn(label="Home", city="Delhi", pincode="110001"),
            ],
        ),
    )


async def reset_and_seed_demo() -> dict[str, object]:
    """Clear in-memory stores and reseed a sample Delhi household (child + elderly)."""
    get_shared_profile_repo.cache_clear()
    get_shared_plan_repo.cache_clear()
    get_alert_store().reset()
    get_guardrail_logger().reset()

    repo = get_shared_profile_repo()
    service = ProfileService(repo)
    user, _ = await service.create_anonymous_user()
    profile = await _seed_delhi_household(service, user.id)

    get_alert_store().subscribe(
        user_id=str(user.id),
        endpoint="https://push.demo.local/delhi-sample",
        p256dh="demo-p256dh",
        auth="demo-auth",
        city="Delhi",
        sensitivity_level=profile.sensitivity_level,
    )

    return {
        "reset": True,
        "user_id": str(user.id),
        "city": "Delhi",
        "sensitivity_level": profile.sensitivity_level,
        "alert_threshold_aqi": profile.alert_threshold_aqi,
        "members_count": len(profile.members),
    }


@demo_router.post("/reset")
async def demo_reset_endpoint(
    x_demo_reset_secret: str | None = Header(default=None, alias="X-Demo-Reset-Secret"),
) -> dict[str, object]:
    """Clear in-memory data and reseed the standard Delhi demo household."""
    settings = get_settings()
    if settings.app_env == "production" or settings.llm_api_key.strip():
        raise HTTPException(status_code=403, detail="Demo reset is disabled outside demo mode.")
    expected = settings.demo_reset_secret.strip()
    if (
        not expected
        or not x_demo_reset_secret
        or not hmac.compare_digest(x_demo_reset_secret, expected)
    ):
        raise HTTPException(status_code=403, detail="Invalid or missing demo reset secret.")
    return await reset_and_seed_demo()
