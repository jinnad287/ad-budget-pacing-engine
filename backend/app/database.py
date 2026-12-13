import hashlib, hmac, os, secrets
from datetime import datetime, timezone, timedelta
import jwt
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from .models import User, Advertiser

engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)
SECRET = os.environ["JWT_SECRET"]
if len(SECRET) < 32:
    raise RuntimeError("Set a unique JWT_SECRET of at least 32 characters")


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


def issue(user):
    return jwt.encode(
        dict(sub=str(user.id), exp=datetime.now(timezone.utc) + timedelta(hours=2)),
        SECRET,
        algorithm="HS256",
    )


def current(
    db: Session = Depends(session),
    auth: HTTPAuthorizationCredentials = Depends(HTTPBearer(auto_error=False)),
):
    try:
        claims = jwt.decode(
            auth.credentials if auth else "",
            SECRET,
            algorithms=["HS256"],
            options={"require": ["exp", "sub"]},
        )
        user = db.get(User, int(claims["sub"]))
        if user:
            return user
    except (jwt.InvalidTokenError, ValueError):
        pass
    raise HTTPException(401, "Sign in again")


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
