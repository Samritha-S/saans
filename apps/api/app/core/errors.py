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


def register_exception_handlers(app: FastAPI) -> None:
    """Register RFC 7807 exception handlers on the FastAPI application."""

    @app.exception_handler(HTTPException)
    async def http_exception_handler(
        request: Request, exc: HTTPException
    ) -> JSONResponse:
        return _problem_response(
            status_code=exc.status_code,
            title="HTTP Error",
            detail=str(exc.detail),
            request=request,
            error_type=f"https://saans.local/errors/{exc.status_code}",
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        sanitized_errors = [
            {
                "loc": list(err.get("loc", ())),
                "msg": err.get("msg", "Invalid input"),
                "type": err.get("type", "value_error"),
            }
            for err in exc.errors()
        ]
        return _problem_response(
            status_code=422,
            title="Validation Error",
            detail="Request validation failed.",
            request=request,
            error_type="https://saans.local/errors/validation",
            errors=sanitized_errors,
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception("unhandled_exception", error=str(exc))
        return _problem_response(
            status_code=500,
            title="Internal Server Error",
            detail="An unexpected error occurred.",
            request=request,
            error_type="https://saans.local/errors/internal",
        )
