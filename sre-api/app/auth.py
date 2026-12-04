"""Shared-secret bearer auth for endpoints that trigger paid LLM calls."""

import hmac

from fastapi import Header, HTTPException

from app.config import get_settings


def require_webhook_token(authorization: str | None = Header(default=None)) -> None:
    """Reject requests without ``Authorization: Bearer <WEBHOOK_TOKEN>``.

    Fails closed: if no token is configured, the endpoint is disabled rather
    than left open.
    """
    expected = get_settings().webhook_token
    if not expected:
        raise HTTPException(status_code=503, detail="Webhook authentication is not configured")

    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not hmac.compare_digest(token.encode(), expected.encode()):
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )


def auth_header() -> dict[str, str]:
    """Header for the agent's own calls to protected endpoints."""
    return {"Authorization": f"Bearer {get_settings().webhook_token}"}
