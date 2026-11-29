"""FastAPI routes for Web Push alert subscriptions, threshold checks, and morning briefings."""

from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.alerts.service import AlertScheduler, InMemoryAlertStore, get_alert_store
from app.auth.jwt import get_current_user_id

router = APIRouter(prefix="/v1/alerts", tags=["alerts"])


class PushSubscribeRequest(BaseModel):
    """Web Push subscription payload (in-memory)."""

    user_id: str = Field(default="anonymous", min_length=1, max_length=120)
    endpoint: str = Field(min_length=1, max_length=1000)
    p256dh: str = Field(default="test-p256dh", min_length=1, max_length=500)
    auth: str = Field(default="test-auth", min_length=1, max_length=500)
    city: str = Field(default="Delhi", min_length=1, max_length=100)
    sensitivity_level: str = Field(default="general", pattern="^(general|elevated|sensitive)$")
    custom_threshold_aqi: int | None = Field(default=None, ge=50, le=500)
    quiet_start_hour: int = Field(default=22, ge=0, le=23)
    quiet_end_hour: int = Field(default=6, ge=0, le=23)


class PushUnsubscribeRequest(BaseModel):
    """Instant unsubscribe payload."""

    user_id: str = Field(default="anonymous", min_length=1, max_length=120)
    endpoint: str = Field(min_length=1, max_length=1000)


class EvaluateAlertRequest(BaseModel):
    """Trigger threshold evaluation for a user and city."""

    user_id: str = Field(default="anonymous", min_length=1, max_length=120)
    city: str = "Delhi"
    aqi: int = Field(ge=0, le=999)
    category: str = "Poor"
    now: datetime | None = None


class MorningBriefingRequest(BaseModel):
    """Trigger deterministic morning briefing template."""

    user_id: str = Field(default="anonymous", min_length=1, max_length=120)
    city: str = "Delhi"
    aqi: int = Field(ge=0, le=999)
    category: str = "Very Poor"
    top_action: str = "Ventilate briefly during the cleanest 2-hour afternoon window."
    now: datetime | None = None


def _resolve_alert_owner(requested_user_id: str, current_user_id: UUID) -> str:
    """Enforce per-user JWT ownership on alert endpoints."""
    uid = str(current_user_id)
    if requested_user_id not in ("anonymous", uid):
        raise HTTPException(status_code=403, detail="Cannot access another user's alerts.")
    return uid


@router.post("/push/subscribe")
async def subscribe_push(
    payload: PushSubscribeRequest,
    current_user_id: Annotated[UUID, Depends(get_current_user_id)],
    store: Annotated[InMemoryAlertStore, Depends(get_alert_store)],
) -> dict[str, Any]:
    """Register an in-memory Web Push subscription."""
    owner = _resolve_alert_owner(payload.user_id, current_user_id)
    sub = store.subscribe(
        user_id=owner,
        endpoint=payload.endpoint,
        p256dh=payload.p256dh,
        auth=payload.auth,
        city=payload.city,
        sensitivity_level=payload.sensitivity_level,
        custom_threshold_aqi=payload.custom_threshold_aqi,
        quiet_start_hour=payload.quiet_start_hour,
        quiet_end_hour=payload.quiet_end_hour,
    )
    return {"subscribed": True, "subscription_id": sub.subscription_id}


@router.post("/push/unsubscribe")
@router.delete("/push/unsubscribe")
async def unsubscribe_push(
    payload: PushUnsubscribeRequest,
    current_user_id: Annotated[UUID, Depends(get_current_user_id)],
    store: Annotated[InMemoryAlertStore, Depends(get_alert_store)],
) -> dict[str, bool]:
    """Instantly unsubscribe an endpoint from further push alerts."""
    owner = _resolve_alert_owner(payload.user_id, current_user_id)
    removed = store.unsubscribe(user_id=owner, endpoint=payload.endpoint)
    return {"unsubscribed": removed}


@router.post("/evaluate")
async def evaluate_alerts(
    payload: EvaluateAlertRequest,
    current_user_id: Annotated[UUID, Depends(get_current_user_id)],
    store: Annotated[InMemoryAlertStore, Depends(get_alert_store)],
) -> dict[str, Any]:
    """Run deterministic alert scheduler for threshold notifications."""
    owner = _resolve_alert_owner(payload.user_id, current_user_id)
    scheduler = AlertScheduler(store)
    sent = scheduler.evaluate_threshold_alert(
        user_id=owner,
        city=payload.city,
        aqi=payload.aqi,
        category=payload.category,
        now=payload.now,
    )
    return {
        "sent_count": len(sent),
        "alerts": [{"id": m.id, "kind": m.kind, "title": m.title, "body": m.body} for m in sent],
    }


@router.post("/briefing")
async def trigger_morning_briefing(
    payload: MorningBriefingRequest,
    current_user_id: Annotated[UUID, Depends(get_current_user_id)],
    store: Annotated[InMemoryAlertStore, Depends(get_alert_store)],
) -> dict[str, Any]:
    """Send deterministic template morning briefing."""
    owner = _resolve_alert_owner(payload.user_id, current_user_id)
    scheduler = AlertScheduler(store)
    sent = scheduler.send_morning_briefing(
        user_id=owner,
        city=payload.city,
        aqi=payload.aqi,
        category=payload.category,
        top_action=payload.top_action,
        now=payload.now,
    )
    return {
        "sent_count": len(sent),
        "alerts": [{"id": m.id, "kind": m.kind, "title": m.title, "body": m.body} for m in sent],
    }


@router.get("/history")
async def get_alert_history(
    current_user_id: Annotated[UUID, Depends(get_current_user_id)],
    store: Annotated[InMemoryAlertStore, Depends(get_alert_store)],
    user_id: str = Query(default="anonymous"),
) -> dict[str, Any]:
    """Return sent template alerts for a user."""
    owner = _resolve_alert_owner(user_id, current_user_id)
    items = [m for m in store.history if m.user_id == owner]
    return {
        "alerts": [
            {
                "id": m.id,
                "city": m.city,
                "kind": m.kind,
                "aqi": m.aqi,
                "title": m.title,
                "body": m.body,
                "sent_at": m.sent_at.isoformat(),
            }
            for m in items
        ]
    }
