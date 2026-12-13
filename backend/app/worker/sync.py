import asyncio, os
from datetime import timedelta
import httpx
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from ..database import engine
from ..models import Advertiser, Campaign, Metric
from ..services.pacing import DAY
from .ads_client import fetch


def save(account, rows):
    with Session(engine) as db, db.begin():
        a = db.get(Advertiser, account, with_for_update=True)
        ids = db.scalars(select(Campaign.id).filter_by(account=account)).all()
        expected = {(cid, DAY - timedelta(days=i)) for cid in ids for i in range(90)}
        unique = {(r["campaign"], r["day"]): r for r in rows}
        if not expected or unique.keys() != expected:
            raise ValueError("Unexpected or incomplete account data")
        stmt = insert(Metric).values(list(unique.values()))
        db.execute(
            stmt.on_conflict_do_update(
                index_elements=["campaign", "day"],
                set_={
                    k: stmt.excluded[k]
                    for k in ["cost", "clicks", "impressions", "conversions"]
                },
            )
        )
        a.revision += 1
        return dict(account=account, rows=len(unique))


async def sync(ids, throttle=0):
    limit = asyncio.Semaphore(3)
    async with httpx.AsyncClient(
        base_url=os.getenv("MOCK_URL", "http://127.0.0.1:8001"), timeout=10
    ) as client:

        async def run(account):
            async with limit:
                rows = await fetch(client, account, throttle)
                return await asyncio.to_thread(save, account, rows)

        results = await asyncio.gather(*(run(i) for i in ids), return_exceptions=True)
        for item in results:
            if isinstance(item, Exception):
                raise item
        return results
