"""
Optional token-based authentication (Day 4).

Design:
  * Authentication is **disabled by default** so the reviewer can run the
    app with zero configuration. When disabled, every endpoint is public.
  * When enabled (AUTH_REQUIRED=true), a valid bearer token is required on
    protected endpoints. The token is supplied via the AUTH_TOKEN env var
    (or returned by POST /api/login using AUTH_USERNAME / AUTH_PASSWORD).
  * Credentials live ONLY in the environment (.env), never in source code.
  * Token comparison uses `secrets.compare_digest` to avoid timing attacks.

This keeps the deployment simple while providing a real, testable
login/auth mechanism that can be turned on for protected deployments.
"""

from __future__ import annotations

import secrets

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.app.config import settings

# `auto_error=False` lets us return a consistent 401 instead of FastAPI's
# default when the header is missing or malformed.
bearer_scheme = HTTPBearer(auto_error=False)


def auth_enabled() -> bool:
    """Whether authentication is currently required."""
    return bool(settings.AUTH_REQUIRED)


def verify_token(token: str) -> bool:
    """Return True if the token matches the configured AUTH_TOKEN."""
    if not settings.AUTH_TOKEN:
        return False
    return secrets.compare_digest(token, settings.AUTH_TOKEN)


def login(db: Session, username: str, password: str) -> str | None:
    """Validate credentials and return a bearer token, or None if invalid.

    Credentials are compared in constant time. If auth is disabled, login
    is still allowed for completeness (returns the configured token if any).
    """
    username_ok = secrets.compare_digest(username or "", settings.AUTH_USERNAME)
    password_ok = secrets.compare_digest(password or "", settings.AUTH_PASSWORD)
    if username_ok and password_ok:
        return settings.AUTH_TOKEN or "local-dev-token"
    return None


async def require_auth(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> str:
    """FastAPI dependency that enforces a valid bearer token.

    When auth is disabled, this dependency passes immediately. When enabled,
    a missing/invalid token yields a 401 with a generic (non-leaking) message.
    """
    if not auth_enabled():
        return "anonymous"

    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not verify_token(credentials.credentials):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return credentials.credentials
