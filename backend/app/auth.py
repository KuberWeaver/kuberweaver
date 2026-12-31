from __future__ import annotations

import os
from typing import Annotated

from fastapi import Depends, HTTPException, Request, Response, status

from .identity import IdentityProvider, Principal
from .policy import Action, authorize


SESSION_COOKIE_NAME = "kwi_session"
CSRF_HEADER_NAME = "X-CSRF-Token"
SESSION_COOKIE_SAMESITE = "lax"


def _cookie_secure() -> bool:
    value = os.getenv("COOKIE_SECURE", "true").strip().lower()
    if value == "true":
        return True
    if value == "false":
        return False
    raise RuntimeError("COOKIE_SECURE must be either 'true' or 'false'")


def set_session_cookie(response: Response, session_id: str, max_age_seconds: int) -> None:
    if max_age_seconds <= 0:
        raise ValueError("Session cookie lifetime must be positive")
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_id,
        max_age=max_age_seconds,
        path="/",
        secure=_cookie_secure(),
        httponly=True,
        samesite=SESSION_COOKIE_SAMESITE,
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        secure=_cookie_secure(),
        httponly=True,
        samesite=SESSION_COOKIE_SAMESITE,
    )


def logout_session(request: Request, response: Response) -> None:
    if request.method.upper() not in {"POST", "DELETE"}:
        raise HTTPException(
            status_code=status.HTTP_405_METHOD_NOT_ALLOWED,
            detail="Logout requires a state-changing method",
        )

    session_id = request.cookies.get(SESSION_COOKIE_NAME)
    if session_id:
        provider: IdentityProvider | None = getattr(request.app.state, "identity_provider", None)
        if provider is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Identity provider is not configured",
            )
        if provider.from_session(session_id, request.method, request.headers.get(CSRF_HEADER_NAME)) is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
        provider.revoke_session(session_id)

    clear_session_cookie(response)


def authenticate_request(request: Request) -> Principal:
    provider: IdentityProvider | None = getattr(request.app.state, "identity_provider", None)
    if provider is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Identity provider is not configured",
        )

    authorization = request.headers.get("Authorization")
    if authorization is not None:
        scheme, separator, token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not separator or not token.strip():
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
        principal = provider.from_agent_token(token.strip())
    else:
        session_id = request.cookies.get(SESSION_COOKIE_NAME)
        if not session_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
        principal = provider.from_session(
            session_id,
            request.method,
            request.headers.get(CSRF_HEADER_NAME),
        )

    if principal is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    return principal


def require_action(action: Action):
    def dependency(
        pool_id: str,
        principal: Annotated[Principal, Depends(authenticate_request)],
    ) -> Principal:
        if not authorize(principal, action, pool_id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Operation not permitted")
        return principal

    return dependency
