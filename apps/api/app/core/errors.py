"""RFC 7807 Problem Details exception handlers for FastAPI."""

from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.core.logging import get_logger, request_id_ctx

logger = get_logger(__name__)


class ProblemDetail(BaseModel):
    """RFC 7807 Problem Details response schema."""

    type: str = "about:blank"
    title: str
    status: int
    detail: str
    instance: str | None = None
    request_id: str | None = None
    errors: list[dict[str, Any]] | None = None


def _problem_response(
    *,
    status_code: int,
    title: str,
    detail: str,
    request: Request,
    error_type: str = "about:blank",
    errors: list[dict[str, Any]] | None = None,
) -> JSONResponse:
    """Build an application/problem+json response with request_id."""
    problem = ProblemDetail(
        type=error_type,
        title=title,
        status=status_code,
        detail=detail,
        instance=str(request.url.path),
        request_id=request_id_ctx.get(),
        errors=errors,
    )
    return JSONResponse(
        status_code=status_code,
        content=problem.model_dump(exclude_none=True),
        media_type="application/problem+json",
    )


async def _handle_http_exception(request: Request, exc: Exception) -> JSONResponse:
    """Format FastAPI HTTPException as RFC 7807 Problem Details."""
    status_code = exc.status_code if isinstance(exc, HTTPException) else 500
    detail = str(exc.detail) if isinstance(exc, HTTPException) else str(exc)
    return _problem_response(
        status_code=status_code,
        title="HTTP Error",
        detail=detail,
        request=request,
        error_type=f"https://saans.local/errors/{status_code}",
    )


async def _handle_validation_exception(request: Request, exc: Exception) -> JSONResponse:
    """Format Pydantic RequestValidationError as RFC 7807 Problem Details."""
    raw_errors = exc.errors() if isinstance(exc, RequestValidationError) else ()
    sanitized_errors = [
        {
            "loc": list(err.get("loc", ())),
            "msg": err.get("msg", "Invalid input"),
            "type": err.get("type", "value_error"),
        }
        for err in raw_errors
    ]
    return _problem_response(
        status_code=422,
        title="Validation Error",
        detail="Request validation failed.",
        request=request,
        error_type="https://saans.local/errors/validation",
        errors=sanitized_errors,
    )


async def _handle_unhandled_exception(request: Request, exc: Exception) -> JSONResponse:
    """Log and format unhandled exceptions as HTTP 500 Problem Details."""
    logger.exception("unhandled_exception", error=str(exc))
    return _problem_response(
        status_code=500,
        title="Internal Server Error",
        detail="An unexpected error occurred.",
        request=request,
        error_type="https://saans.local/errors/internal",
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register RFC 7807 exception handlers on the FastAPI application."""
    app.add_exception_handler(HTTPException, _handle_http_exception)
    app.add_exception_handler(RequestValidationError, _handle_validation_exception)
    app.add_exception_handler(Exception, _handle_unhandled_exception)
