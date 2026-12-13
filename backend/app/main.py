import os, secrets
from fastapi import FastAPI, Depends, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from sqlalchemy import select, text
from . import access
from .database import current, session, verify, password_hash
from .models import User
from .schemas import Login, Token, Profile
from .routers import accounts, analytics, rules

from .routers import workspace
from .worker.scheduler import lifespan

app = FastAPI(title="AdPulse demo", lifespan=lifespan)
app.include_router(workspace.router, prefix="/api")
origin = os.getenv("FRONTEND_ORIGIN", "http://localhost:4200")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin, "http://127.0.0.1:4200"] if access.DEMO_MODE else [],
    allow_methods=["*"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "X-AdPulse-Request",
        "X-Operator-Key",
    ],
)


@app.get("/", include_in_schema=False)
def index():
    return RedirectResponse(origin)


DUMMY_HASH = password_hash(secrets.token_hex(32))


@app.middleware("http")
async def protect_responses(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["X-Frame-Options"] = "DENY"
    return response


def authenticate(request, body, db):
    email = body.email.strip().lower()
    address = request.client.host if request.client else "unknown"
    access.quota(db, "login-source", address, 60)
    access.quota(db, "login-email", email, access.LOGIN_LIMIT)
    user = db.scalar(select(User).filter_by(email=email))
    valid = verify(body.password, user.password_hash if user else DUMMY_HASH)
    if not user or not valid or (user.demo and not access.DEMO_MODE):
        raise HTTPException(401, "Invalid credentials")
    return user


@app.get("/api/ready")
def ready(db=Depends(session)):
    db.execute(text("SELECT id FROM auth_sessions LIMIT 0"))
    return {"ready": True}


@app.get("/api/config")
def config():
    return {"demo": access.DEMO_MODE}


@app.post("/api/login", response_model=Token)
def login(request: Request, body: Login, db=Depends(session)):
    user = authenticate(request, body, db)
    return Token(access_token=access.issue(db, user), role=user.role, email=user.email)


@app.post("/api/session", response_model=Profile)
def sign_in(request: Request, response: Response, body: Login, db=Depends(session)):
    access.require_browser_header(request)
    user = authenticate(request, body, db)
    response.set_cookie(
        access.COOKIE,
        access.issue(db, user),
        httponly=True,
        secure=not access.DEMO_MODE or request.url.scheme == "https",
        samesite="strict",
        path="/api",
        max_age=int(access.LIFETIME.total_seconds()),
    )
    return user


@app.get("/api/session", response_model=Profile)
def profile(user=Depends(current)):
    return user


@app.delete("/api/session", status_code=204)
def sign_out(
    request: Request, response: Response, user=Depends(current), db=Depends(session)
):
    db.execute(
        text("DELETE FROM auth_sessions WHERE id=:sid"),
        {"sid": request.state.session_id},
    )
    db.commit()
    response.delete_cookie(
        access.COOKIE,
        path="/api",
        httponly=True,
        samesite="strict",
        secure=not access.DEMO_MODE,
    )


for routes in [accounts.router, analytics.router, rules.router]:
    app.include_router(routes, prefix="/api")
