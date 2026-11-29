"""Grounded chat assistant HTTP and SSE router endpoints."""

from collections.abc import AsyncIterator
from functools import lru_cache
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from app.air_quality.ingestion import AirQualityService
from app.air_quality.router import get_air_quality_service
from app.assistant.llm_adapter import (
    FakeLLMAdapter,
    GeminiLLMAdapter,
    TokenBudgetTracker,
)
from app.assistant.pipeline import (
    KB_VERSION,
    ChatRequest,
    _clean_kb_snippet,
    _compute_city_exposure,
    _format_sse_events,
    _generate_draft_answer,
    _parse_draft_answer,
    _run_safety_triage,
    _validate_and_render_answer,
    build_chat_events,
    sse_event,
)
from app.auth.router import get_rate_limiter
from app.calculator.constants import load_constants
from app.calculator.formulas import CalcResultStore, get_calc_store
from app.core.config import get_settings
from app.core.http_client import get_shared_http_client
from app.core.rate_limit import RateLimiter
from app.kb.ingest import load_approved_kb_from_disk
from app.kb.retrieval import HybridRetriever
from app.kb.stores import FakeEmbedder, InMemoryDocumentStore, InMemoryVectorStore
from app.safety.guardrail_log import get_guardrail_logger

__all__ = [
    "KB_VERSION",
    "ChatRequest",
    "_clean_kb_snippet",
    "_compute_city_exposure",
    "_format_sse_events",
    "_generate_draft_answer",
    "_parse_draft_answer",
    "_run_safety_triage",
    "_validate_and_render_answer",
    "build_chat_events",
    "chat_guardrails_summary",
    "chat_status",
    "chat_stream",
    "clear_chat_session",
    "get_chat_llm_adapter",
    "get_kb_retriever",
    "get_token_budget_tracker",
    "router",
    "sse_event",
]

router = APIRouter(prefix="/v1/chat", tags=["chat"])
CHAT_RATE_LIMIT_PER_MINUTE = 30


@lru_cache
def get_kb_retriever() -> HybridRetriever:
    """Return singleton HybridRetriever loaded with approved KB documents."""
    doc_store = InMemoryDocumentStore()
    vec_store = InMemoryVectorStore()
    embedder = FakeEmbedder()
    load_approved_kb_from_disk(doc_store, vec_store, embedder)
    return HybridRetriever(doc_store, vec_store, embedder)


def get_chat_llm_adapter() -> FakeLLMAdapter | GeminiLLMAdapter:
    """Return GeminiLLMAdapter when LLM_API_KEY is set, else FakeLLMAdapter (demo mode)."""
    settings = get_settings()
    if settings.llm_api_key.strip():
        return GeminiLLMAdapter(
            api_key=settings.llm_api_key.strip(),
            model_name=settings.llm_model,
            client=get_shared_http_client(),
        )
    return FakeLLMAdapter()


@lru_cache
def get_token_budget_tracker() -> TokenBudgetTracker:
    """Return singleton TokenBudgetTracker configured from .env limits."""
    settings = get_settings()
    return TokenBudgetTracker(
        daily_limit=settings.llm_user_daily_token_limit,
        global_daily_limit=settings.llm_global_daily_token_limit,
    )


@router.get("/status")
async def chat_status(
    llm: Annotated[FakeLLMAdapter | GeminiLLMAdapter, Depends(get_chat_llm_adapter)],
) -> dict[str, Any]:
    """Report whether the assistant is running in demo mode or with a live LLM key."""
    return {
        "demo_mode": isinstance(llm, FakeLLMAdapter),
        "model": llm.model_name,
    }


@router.get("/guardrails")
async def chat_guardrails_summary() -> dict[str, Any]:
    """Return anonymized guardrail summary including live output-validator rejection rate."""
    return get_guardrail_logger().summary()


@router.post("")
async def chat_stream(
    request: Request,
    payload: ChatRequest,
    retriever: Annotated[HybridRetriever, Depends(get_kb_retriever)],
    llm: Annotated[FakeLLMAdapter | GeminiLLMAdapter, Depends(get_chat_llm_adapter)],
    calc_store: Annotated[CalcResultStore, Depends(get_calc_store)],
    budget_tracker: Annotated[TokenBudgetTracker, Depends(get_token_budget_tracker)],
    air_service: Annotated[AirQualityService, Depends(get_air_quality_service)],
    limiter: Annotated[RateLimiter, Depends(get_rate_limiter)],
) -> StreamingResponse:
    """Grounded chat pipeline (SSE): safety -> retrieval -> LLM -> validator -> citations/impact."""
    constants_version = load_constants().version
    is_demo = isinstance(llm, FakeLLMAdapter)
    user_key = payload.session_id or "anonymous"
    client_ip = request.client.host if request.client else "unknown"
    await limiter.check(
        f"chat:{client_ip}:{user_key}",
        limit=CHAT_RATE_LIMIT_PER_MINUTE,
        window_seconds=60,
    )

    async def event_stream() -> AsyncIterator[str]:
        """Yield SSE frames for the current chat turn."""
        events = await build_chat_events(
            payload=payload,
            retriever=retriever,
            llm=llm,
            calc_store=calc_store,
            budget_tracker=budget_tracker,
            air_service=air_service,
            constants_version=constants_version,
            is_demo=is_demo,
            user_key=user_key,
        )
        for ev in events:
            yield ev

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.delete("/session")
async def clear_chat_session() -> dict[str, bool]:
    """Clear ephemeral chat session state."""
    return {"cleared": True}
