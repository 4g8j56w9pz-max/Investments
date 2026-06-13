from __future__ import annotations

import os
import secrets
from typing import Any

from fastapi import HTTPException, Request, status
from starlette.responses import Response

AUTH_COOKIE_NAME = "hil_auth_token"


def configured_token() -> str | None:
    token = os.environ.get("APP_AUTH_TOKEN")
    return token if token else None


def is_local_request(request: Request) -> bool:
    client_host = request.client.host if request.client else ""
    return client_host in {"127.0.0.1", "::1", "localhost"}


def _candidate_tokens(request: Request) -> list[str]:
    candidates: list[str] = []
    query_token = request.query_params.get("token")
    if query_token:
        candidates.append(query_token)
    cookie_token = request.cookies.get(AUTH_COOKIE_NAME)
    if cookie_token:
        candidates.append(cookie_token)
    authorization = request.headers.get("authorization", "")
    if authorization.lower().startswith("bearer "):
        candidates.append(authorization[7:].strip())
    return candidates


def _has_valid_token(request: Request) -> bool:
    token = configured_token()
    if token is None:
        return is_local_request(request)
    return any(secrets.compare_digest(candidate, token) for candidate in _candidate_tokens(request))


def require_browser_auth(request: Request) -> None:
    if _has_valid_token(request):
        return
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required. Open /login or provide ?token=<APP_AUTH_TOKEN>.",
    )


def require_api_auth(request: Request) -> None:
    token = configured_token()
    authorization = request.headers.get("authorization", "")
    if (
        token
        and authorization.lower().startswith("bearer ")
        and secrets.compare_digest(authorization[7:].strip(), token)
    ):
        return
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="API authentication requires Authorization: Bearer <APP_AUTH_TOKEN>.",
    )


def set_cookie_if_query_token_valid(request: Request, response: Response) -> None:
    token = configured_token()
    query_token = request.query_params.get("token")
    if token and query_token and secrets.compare_digest(query_token, token):
        response.set_cookie(
            AUTH_COOKIE_NAME,
            query_token,
            httponly=True,
            samesite="lax",
            max_age=60 * 60 * 24 * 30,
        )


def auth_status(request: Request) -> dict[str, Any]:
    token = configured_token()
    return {
        "token_configured": token is not None,
        "local_request": is_local_request(request),
        "authenticated": _has_valid_token(request),
    }
