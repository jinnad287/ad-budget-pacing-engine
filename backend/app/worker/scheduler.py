import asyncio, os, logging
from contextlib import asynccontextmanager
from sqlalchemy import text
from sqlalchemy.orm import Session
from ..models import Advertiser
from ..database import engine
from ..services.intelligence import document, analyze, DEFAULT, DAY
from .sync import sync


def start_job(a, kind):
    with engine.begin() as con:
        return con.scalar(
            text(
                "INSERT INTO jobs(account,kind,status) VALUES(:a,:kind,'running') RETURNING id"
            ),
            dict(a=a, kind=kind),
        )


def finish(job, status, detail, doc=None):
    with engine.begin() as con:
        con.execute(
            text(
                "UPDATE jobs SET finished=now(),status=:status,detail=:detail,document=:doc WHERE id=:id"
            ),
            dict(id=job, status=status, detail=detail, doc=doc),
        )


def generate(aid, start=DEFAULT, end=DAY):
    job = start_job(aid, "report")
    try:
        with Session(engine) as db:
            a = db.get(Advertiser, aid)
            doc = document(a, analyze(db, a, start, end))
        finish(job, "complete", f"{start} – {end}", doc)
        return dict(id=job, document=doc)
    except Exception:
        finish(job, "failed", "Could not generate report")
        raise


async def monitored_sync(ids, throttle=0):
    limit = asyncio.Semaphore(3)

    async def process(aid):
        async with limit:
            job = await asyncio.to_thread(start_job, aid, "sync")
            try:
                row = (await sync([aid], throttle))[0]
                await asyncio.to_thread(
                    finish, job, "complete", f"{row['rows']} rows synchronized"
                )
                return row
            except Exception as exc:
                await asyncio.to_thread(finish, job, "failed", type(exc).__name__)
                raise

    results = await asyncio.gather(*(process(i) for i in ids), return_exceptions=True)
    for r in results:
        if isinstance(r, Exception):
            raise r
    return results


def claim():
    with engine.begin() as con:
        con.execute(
            text(
                "UPDATE jobs SET status='failed',detail='Interrupted',finished=now() WHERE status='running' AND started<now()-interval '30 minutes'"
            )
        )
        return con.execute(
            text(
                """UPDATE schedules SET due=now()+minutes*interval '1 minute'
            WHERE due<=now() RETURNING account,kind"""
            )
        ).all()


async def loop():
    while True:
        try:
            pending = await asyncio.to_thread(claim)
            for aid, kind in pending:
                try:
                    if kind == "sync":
                        await monitored_sync([aid])
                    else:
                        await asyncio.to_thread(generate, aid)
                except Exception:
                    logging.exception("Scheduled job failed")
        except Exception:
            logging.exception("Scheduler database unavailable")
        await asyncio.sleep(20)


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(loop()) if os.getenv("SCHEDULER", "1") == "1" else None
    try:
        yield
    finally:
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
