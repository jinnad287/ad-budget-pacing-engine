import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from ..database import session, current, admin, account
from ..models import Advertiser
from ..schemas import Account, Campaign, SyncResult
from ..services.pacing import report
from ..worker.scheduler import monitored_sync as sync

router = APIRouter(tags=["Accounts"])


@router.get("/accounts", response_model=list[Account])
def accounts(user=Depends(current), db=Depends(session)):
    return db.scalars(
        select(Advertiser).filter_by(org=user.org).order_by(Advertiser.id)
    ).all()


@router.get("/accounts/{account_id}/campaigns", response_model=list[Campaign])
def campaigns(a=Depends(account), db=Depends(session)):
    return report(db, a)["campaigns"]


async def run(ids, throttle):
    try:
        return await sync(ids, throttle)
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        raise HTTPException(
            502, "Reporting sync failed. Retry the affected account."
        ) from exc


@router.post("/sync", response_model=list[SyncResult])
async def all_accounts(user=Depends(admin), db=Depends(session)):
    ids = [a.id for a in accounts(user, db)]
    db.close()
    return await run(ids, 0)


@router.post("/accounts/{account_id}/sync", response_model=list[SyncResult])
async def one(
    a=Depends(account),
    user=Depends(admin),
    throttle: int = Query(0, ge=0, le=2),
    db=Depends(session),
):
    db.close()
    return await run([a.id], throttle)
