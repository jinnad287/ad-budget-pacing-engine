from datetime import date
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Header
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from ..access import DEMO_MODE
from ..database import session, current, admin, account, editor
from ..models import Advertiser, User
from ..worker.scheduler import generate
from ..services import google
from ..services.intelligence import analyze, portfolio, DEFAULT, DAY

router = APIRouter(tags=["Workspace"])
base = "/accounts/{account_id}"


@router.get("/portfolio")
def overview(user=Depends(current), db=Depends(session)):
    return portfolio(db, db.scalars(select(Advertiser).filter_by(org=user.org)).all())


@router.get(base + "/insights")
def insights(
    start: date = DEFAULT,
    end: date = DAY,
    limit: int = Query(10, ge=1, le=30),
    a=Depends(account),
    user=Depends(current),
    db=Depends(session),
):
    data = analyze(db, a, start, end, limit)

    def read(sql, **params):
        return [
            dict(r) for r in db.execute(text(sql), dict(a=a.id, **params)).mappings()
        ]

    data.update(
        schedules=read("SELECT kind,minutes,due FROM schedules WHERE account=:a"),
        jobs=read(
            "SELECT id,kind,status,started,finished,detail FROM jobs WHERE account=:a ORDER BY id DESC LIMIT 100"
        ),
        members=(
            read(
                "SELECT id,email,role FROM users WHERE org=:org AND (:demo OR NOT demo) ORDER BY id",
                org=user.org,
                demo=DEMO_MODE,
            )
            if user.role == "admin"
            else []
        ),
        seen=[
            r["notice"]
            for r in read(
                "SELECT notice FROM read_notices WHERE account=:a AND member=:uid",
                uid=user.id,
            )
        ],
        ads=google.available(a.id, "ads"),
        sheets=google.available(a.id, "sheets"),
    )
    return data


class Settings(BaseModel):
    value: float = Field(gt=0, le=1e7)
    floor: float = Field(ge=0, le=1e7)
    plan: float = Field(gt=0, le=1e9)


@router.put(base + "/settings")
def configure(
    body: Settings, a=Depends(account), user=Depends(admin), db=Depends(session)
):
    db.execute(
        text(
            "UPDATE advertisers SET plan=:plan,order_value=:v,floor_micros=:floor,revision=revision+1,configured=true WHERE id=:id"
        ),
        dict(
            plan=max(1, round(body.plan * 1e6)),
            v=body.value,
            floor=round(body.floor * 1e6),
            id=a.id,
        ),
    )
    db.commit()
    return dict(saved=True)


@router.put("/users/{uid}/{role}")
def role(
    uid: int,
    role: Literal["viewer", "editor", "admin"],
    user=Depends(admin),
    db=Depends(session),
):
    other = db.scalar(select(User).filter_by(org=user.org, id=uid))
    if not other or user.id == uid or (other.demo and not DEMO_MODE):
        raise HTTPException(409, "Choose another member of your organization.")
    if other.role != role:
        db.execute(text("DELETE FROM auth_sessions WHERE user_id=:uid"), {"uid": uid})
    other.role = role
    db.commit()
    return dict(saved=True)


@router.put(base + "/notices/{key}")
def seen(key: str, a=Depends(account), user=Depends(current), db=Depends(session)):
    if len(key) > 100:
        raise HTTPException(422, "Invalid notice")
    db.execute(
        text("INSERT INTO read_notices VALUES(:uid,:a,:k) ON CONFLICT DO NOTHING"),
        dict(uid=user.id, a=a.id, k=key),
    )
    db.commit()
    return dict(saved=True)


@router.put(base + "/schedules/{kind}/{minutes}")
def schedule(
    kind: Literal["sync", "report"],
    minutes: Literal["0", "1", "60", "1440", "10080"],
    a=Depends(account),
    user=Depends(admin),
    db=Depends(session),
):
    if minutes == "0":
        db.execute(
            text("DELETE FROM schedules WHERE account=:a AND kind=:k"),
            dict(a=a.id, k=kind),
        )
    else:
        db.execute(
            text(
                """INSERT INTO schedules VALUES(:a,:k,:m,now()+:m*interval '1 minute')
        ON CONFLICT(account,kind) DO UPDATE SET minutes=excluded.minutes,due=excluded.due"""
            ),
            dict(a=a.id, k=kind, m=int(minutes)),
        )
    db.commit()
    return dict(saved=True)


@router.post(base + "/reports")
def create(
    start: date = DEFAULT,
    end: date = DAY,
    a=Depends(account),
    user=Depends(editor),
    db=Depends(session),
):
    db.close()
    return generate(a.id, start, end)


@router.get(base + "/reports/{jid}")
def retrieve(jid: int, a=Depends(account), db=Depends(session)):
    doc = db.scalar(
        text("SELECT document FROM jobs WHERE account=:a AND id=:j AND kind='report'"),
        dict(a=a.id, j=jid),
    )
    if not doc:
        raise HTTPException(404, "Report unavailable")
    return dict(document=doc)


@router.post(base + "/google/{kind}")
def integrate(
    kind: Literal["ads", "sheets"],
    start: date = DEFAULT,
    end: date = DAY,
    x_operator_key: str = Header(),
    a=Depends(account),
    user=Depends(admin),
    db=Depends(session),
):
    rows = None
    if kind == "sheets":
        data = analyze(db, a, start, end)
        rows = [
            [
                a.name,
                str(start),
                str(end),
                a.currency,
                c["name"],
                c["spend"],
                c["conversions"],
                c["revenue"],
            ]
            for c in data["campaigns"]
        ]
    db.close()
    return google.call(a.id, kind, x_operator_key, rows)


@router.post(base + "/google/{kind}/verify")
def verify_connection(
    kind: Literal["ads", "sheets"],
    x_operator_key: str = Header(),
    a=Depends(account),
    user=Depends(admin),
    db=Depends(session),
):
    db.close()
    return google.call(a.id, kind, x_operator_key, verify_only=True)
