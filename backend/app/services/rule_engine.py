"""One-shot reductions against the local simulated budget ledger only."""

from datetime import datetime, timezone, timedelta
from fastapi import HTTPException
from sqlalchemy import select, func
from ..models import Campaign, Rule, Audit, Advertiser
from ..schemas import Entry


def rules(db, a):
    return db.scalars(
        select(Rule)
        .join(Campaign)
        .where(Campaign.account == a.id, Rule.status != "RETIRED")
        .order_by(Rule.id.desc())
    ).all()


PREVIEW_LIFETIME = timedelta(minutes=15)


def history(db, a, executions_only=False):
    query = select(Audit, Campaign.name).join(Campaign).where(Campaign.account == a.id)
    if executions_only:
        query = query.where(Audit.action == "LIVE")
    rows = db.execute(query.order_by(Audit.id.desc()).limit(50))
    return [Entry(**item.__dict__, name=name) for item, name in rows]


def pending_query(account_id):
    # Only the newest preview of each current draft is actionable.
    latest = (
        select(func.max(Audit.id))
        .join(Rule, Rule.id == Audit.rule_id)
        .join(Campaign, Campaign.id == Rule.campaign)
        .join(Advertiser, Advertiser.id == Campaign.account)
        .where(
            Advertiser.id == account_id,
            Rule.status == "DRY_RUN",
            Audit.action == "DRY_RUN",
            Audit.campaign == Campaign.id,
            Audit.version == Rule.version,
            Audit.original == Campaign.budget,
            Audit.revision == Advertiser.revision,
            Audit.created > datetime.now(timezone.utc) - PREVIEW_LIFETIME,
        )
        .group_by(Rule.id)
        .correlate(None)
    )
    return select(Audit).where(Audit.id.in_(latest))


def pending(db, a):
    rows = db.execute(
        pending_query(a.id)
        .add_columns(Campaign.name)
        .join(Campaign)
        .order_by(Audit.id.desc())
    )
    return [Entry(**item.__dict__, name=name) for item, name in rows]


def campaign(db, a, cid):
    c = db.scalar(select(Campaign).filter_by(account=a.id, id=cid).with_for_update())
    if not c:
        raise HTTPException(404, "Unknown campaign")
    return c


def lookup(db, a, rid):
    r = db.scalar(
        select(Rule)
        .join(Campaign)
        .where(Campaign.account == a.id, Rule.id == rid, Rule.status != "RETIRED")
        .with_for_update(of=Rule)
    )
    if not r:
        raise HTTPException(404, "Unknown rule")
    return r


def draft(db, a, rid):
    r = lookup(db, a, rid)
    if r.status != "DRY_RUN":
        raise HTTPException(409, "This rule has already run")
    return r


def record(db, a, c, user, action, proposed, r=None):
    item = Audit(
        actor=user.email,
        action=action,
        campaign=c.id,
        original=c.budget,
        proposed=proposed,
        rule_id=r.id if r else None,
        version=r.version if r else None,
        revision=a.revision,
    )
    db.add(item)
    db.flush()
    return Entry(**item.__dict__, name=c.name)


def create(db, a, user, body):
    c = campaign(db, a, body.campaign)
    r = Rule(**body.model_dump())
    db.add(r)
    db.flush()
    record(db, a, c, user, "CREATED", c.budget, r)
    db.commit()
    return r


def change(db, a, user, rid, percent=None):
    r = draft(db, a, rid)
    c = campaign(db, a, r.campaign)
    r.version += 1
    if percent is None:
        r.status = "RETIRED"
    else:
        r.percent = percent
    record(db, a, c, user, "UPDATED" if percent else "RETIRED", c.budget, r)
    db.commit()
    return r


def check_condition(db, a, r):
    if not r or r.metric == "Always":
        return
    from .intelligence import analyze
    from .pacing import DAY

    data = analyze(db, a, DAY, DAY)
    c = next(c for c in data["campaigns"] if c["id"] == r.campaign)
    actual = c[r.metric.lower()]
    if actual is None or not (
        actual > r.threshold if r.operator == ">" else actual < r.threshold
    ):
        raise HTTPException(
            409,
            f"Condition not met on {DAY}. Observed {r.metric} {round(actual,2) if actual is not None else 'unavailable'}",
        )


def preview(db, a, user, cid, percent, r=None):
    c = campaign(db, a, cid)
    check_condition(db, a, r)
    result = record(db, a, c, user, "DRY_RUN", c.budget * (100 - percent) // 100, r)
    db.commit()
    return result


def apply(db, a, user, rid, preview_id):
    # Serialize approvals and ingestion against the same account revision.
    db.refresh(a, with_for_update=True)
    r = draft(db, a, rid)
    c = campaign(db, a, r.campaign)
    p = db.scalar(
        pending_query(a.id).where(Audit.id == preview_id, Audit.rule_id == r.id)
    )
    if p is None:
        raise HTTPException(409, "Run a fresh preview for this rule")
    check_condition(db, a, r)
    result = record(db, a, c, user, "LIVE", p.proposed, r)
    c.budget = p.proposed
    r.status = "LIVE"
    a.revision += 1
    db.commit()
    return result
