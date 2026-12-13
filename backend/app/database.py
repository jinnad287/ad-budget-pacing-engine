import hashlib, hmac, os, secrets
from . import access
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from .models import User, Advertiser

engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)


def session():
    with Session(engine, expire_on_commit=False) as db:
        yield db


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    return (
        salt
        + ":"
        + hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 600000).hex()
    )


def verify(password, hashed):
    return hmac.compare_digest(hashed, password_hash(password, hashed.split(":")[0]))


def current(
    request: Request,
    db: Session = Depends(session),
    auth: HTTPAuthorizationCredentials = Depends(HTTPBearer(auto_error=False)),
):
    # An identity proxy may attach its own bearer header to browser requests.
    cookie = request.cookies.get(access.COOKIE)
    if cookie and request.headers.get("X-AdPulse-Request") == "1":
        auth = None
    token = auth.credentials if auth else cookie
    if not token:
        raise HTTPException(401, "Sign in again")
    if not auth and request.method not in ("GET", "HEAD"):
        access.require_browser_header(request)
    claims = access.decode(token)
    uid = int(claims["sub"])
    access.quota(db, "user", uid, 240)
    if "/google/" in request.url.path or request.url.path.endswith("/sync"):
        access.quota(db, "external", uid, 15)
    active = db.scalar(
        text(
            """
        SELECT 1 FROM auth_sessions
        WHERE id=:sid AND user_id=:uid AND expires>now()
    """
        ),
        {"sid": claims["jti"], "uid": uid},
    )
    user = db.get(User, uid) if active else None
    if not user or (user.demo and not access.DEMO_MODE):
        raise HTTPException(401, "Sign in again")
    request.state.session_id = claims["jti"]
    return user


def editor(user=Depends(current)):
    if user.role == "viewer":
        raise HTTPException(403, "Editor required")
    return user


def admin(user=Depends(current)):
    if user.role != "admin":
        raise HTTPException(403, "Admin required")
    return user


def account(account_id: int, user=Depends(current), db: Session = Depends(session)):
    obj = db.scalar(select(Advertiser).filter_by(org=user.org, id=account_id))
    if not obj:
        raise HTTPException(404, "Unknown account")
    return obj
