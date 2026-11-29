"""Shared httpx.AsyncClient lifecycle management for outbound HTTP adapters."""

import contextlib

import httpx

_client_state: dict[str, httpx.AsyncClient | None] = {"client": None}


def create_shared_http_client() -> httpx.AsyncClient:
    """Create a pooled httpx.AsyncClient with bounded timeouts and connections."""
    return httpx.AsyncClient(
        timeout=httpx.Timeout(10.0, connect=3.0),
        limits=httpx.Limits(max_connections=40, max_keepalive_connections=15),
    )


def get_shared_http_client() -> httpx.AsyncClient:
    """Return the shared httpx.AsyncClient, creating one if not yet initialized."""
    current = _client_state["client"]
    if current is None or current.is_closed:
        current = create_shared_http_client()
        _client_state["client"] = current
    return current


async def init_shared_http_client() -> httpx.AsyncClient:
    """Initialize the shared httpx.AsyncClient at application startup."""
    return get_shared_http_client()


async def close_shared_http_client() -> None:
    """Close the shared httpx.AsyncClient cleanly on application shutdown."""
    client = _client_state["client"]
    _client_state["client"] = None
    if client is not None and not client.is_closed:
        with contextlib.suppress(RuntimeError):
            await client.aclose()
