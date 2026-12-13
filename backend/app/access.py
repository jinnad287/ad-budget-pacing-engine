"""Shared PostgreSQL quotas and revocable, signed login sessions."""

import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import HTTPException
from sqlalchemy import text

SECRET = os.environ["JWT_SECRET"]
if len(SECRET.encode()) < 32:
    raise RuntimeError("Set a unique JWT_SECRET of at least 32 bytes")
DEMO_MODE = os.getenv("DEMO_MODE") == "1"
COOKIE = "adpulse_session"
LIFETIME = timedelta(minutes=30)
LOGIN_LIMIT = 30
ISSUER = "adpulse"
AUDIENCE = "adpulse-api"


def quota(db, scope, identity, limit):
    """Atomically count a one-minute window, even across multiple instances."""
    digest = hmac.new(
        SECRET.encode(), str(identity).encode(), hashlib.sha256
    ).hexdigest()
    hits, delay = db.execute(
        text(
            """
        INSERT INTO rate_limits AS r(scope, resets, hits)
        VALUES (:key, now() + interval '1 minute', 1)
        ON CONFLICT (scope) DO UPDATE SET
            hits = CASE WHEN r.resets <= now() THEN 1 ELSE r.hits + 1 END,
            resets = CASE WHEN r.resets <= now() THEN now() + interval '1 minute'
                          ELSE r.resets END
        RETURNING hits, ceil(extract(epoch FROM resets - now()))::int
        """
        ),
        {"key": f"{scope}:{digest}"},
    ).one()
    # Persist consumption even if the downstream request fails.
    db.commit()
    if hits > limit:
        raise HTTPException(
            429,
            "Too many requests. Try again shortly.",
            headers={"Retry-After": str(max(1, delay))},
        )


def issue(db, user):
    now = datetime.now(timezone.utc)
    expires = now + LIFETIME
    session_id = secrets.token_hex(32)
    db.execute(text("DELETE FROM auth_sessions WHERE expires <= now()"))
    db.execute(
        text("DELETE FROM rate_limits WHERE resets < now() - interval '10 minutes'")
    )
    db.execute(
        text(
            "INSERT INTO auth_sessions(id, user_id, expires) VALUES (:sid, :uid, :expiry)"
        ),
        {"sid": session_id, "uid": user.id, "expiry": expires},
    )
    token = jwt.encode(
        dict(
            sub=str(user.id),
            jti=session_id,
            iat=now,
            exp=expires,
            aud=AUDIENCE,
            iss=ISSUER,
        ),
        SECRET,
        algorithm="HS256",
    )
    db.commit()
    return token


def decode(token):
    try:
        return jwt.decode(
            token,
            SECRET,
            algorithms=["HS256"],
            issuer=ISSUER,
            audience=AUDIENCE,
            options={"require": ["exp", "iat", "sub", "jti", "iss", "aud"]},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Sign in again") from None


def require_browser_header(request):
    if request.headers.get("X-AdPulse-Request") != "1":
        raise HTTPException(403, "Missing browser request header")
