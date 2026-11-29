"""JWT session minting, verification, and FastAPI Bearer authentication dependencies."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import get_settings

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class TokenPayload:
    """Decoded JWT session claims."""

    user_id: UUID
    anonymous: bool
    exp: datetime


def create_access_token(
    user_id: UUID,
    *,
    anonymous: bool = True,
    ttl_minutes: int = 60,
) -> str:
    """Mint a short-lived signed JWT for an anonymous or authenticated session."""
    settings = get_settings()
    now = datetime.now(UTC)
    exp = now + timedelta(minutes=ttl_minutes)
    payload = {
        "sub": str(user_id),
        "anon": anonymous,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_access_token(token: str) -> TokenPayload:
    """Verify and decode a JWT session token."""
    settings = get_settings()
    try:
        data = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
        return TokenPayload(
            user_id=UUID(str(data["sub"])),
            anonymous=bool(data.get("anon", True)),
            exp=datetime.fromtimestamp(int(data["exp"]), tz=UTC),
        )
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired session token.") from exc


async def get_current_session(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> TokenPayload:
    """FastAPI dependency requiring a valid Bearer JWT."""
    if creds is None:
        raise HTTPException(status_code=401, detail="Missing authentication token.")
    return decode_access_token(creds.credentials)


async def get_current_user_id(
    session: Annotated[TokenPayload, Depends(get_current_session)],
) -> UUID:
    """Return the authenticated or anonymous user UUID from the JWT."""
    return session.user_id
