import os
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from .database import session, verify, issue
from .models import User
from .schemas import Login, Token
from .routers import accounts, analytics, rules

from .routers import workspace
from .worker.scheduler import lifespan

app = FastAPI(title="AdPulse demo", lifespan=lifespan)
app.include_router(workspace.router, prefix="/api")
origin = os.getenv("FRONTEND_ORIGIN", "http://localhost:4200")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin, "http://127.0.0.1:4200"],
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/", include_in_schema=False)
def index():
    return RedirectResponse(origin)


@app.post("/api/login", response_model=Token)
def login(body: Login, db=Depends(session)):
    user = db.scalar(select(User).filter_by(email=body.email.strip().lower()))
    if not user or not verify(body.password, user.password_hash):
        raise HTTPException(401, "Invalid credentials")
    return Token(access_token=issue(user), role=user.role, email=user.email)


for routes in [accounts.router, analytics.router, rules.router]:
    app.include_router(routes, prefix="/api")
