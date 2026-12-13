import calendar
from datetime import date
from fastapi import HTTPException
from sqlalchemy import select, func
from ..models import Campaign, Metric
from .anomalies import scores, flagged

M = 1_000_000
DAY = date(2026, 4, 15)


def status(ratio):
    if ratio < 0.85:
        return "Under pace"
    if ratio < 0.9:
        return "Watch low"
    if ratio <= 1.1:
        return "On pace"
    if ratio <= 1.15:
        return "Watch high"
    return "Over pace"


def pace(plan, daily, day):
    days = calendar.monthrange(day.year, day.month)[1]
    if plan <= 0 or len(daily) != day.day:
        raise ValueError("Incomplete plan or month")
    spend = sum(daily)
    ratio = spend / (plan * day.day / days)
    remaining = days - day.day
    velocity = sum(daily[-7:]) / min(7, len(daily))
    return dict(
        plan=plan,
        spend=spend,
        ratio=ratio,
        status=status(ratio),
        days=days,
        asOf=day,
        forecast=spend + velocity * remaining,
        allowance=max(0, plan - spend) / remaining if remaining else None,
    )


def report(db, a):
    rows = db.execute(
        select(Metric.campaign, Metric.day, Metric.cost)
        .join(Campaign, Campaign.id == Metric.campaign)
        .where(Campaign.account == a.id, Metric.day.between(DAY.replace(day=1), DAY))
        .order_by(Metric.campaign, Metric.day)
    ).all()
    count = db.scalar(
        select(func.count()).select_from(Campaign).filter_by(account=a.id)
    )
    if not count or len(rows) != count * DAY.day:
        raise HTTPException(409, "Incomplete reporting period")
    daily = [0] * DAY.day
    series = {}
    for cid, day, cost in rows:
        daily[day.day - 1] += cost / M
        series.setdefault(cid, []).append(cost / M)
    alerts, campaigns = [], {}
    for row in scores(db, a, DAY):
        cid = row["id"]
        if cid not in campaigns:
            campaigns[cid] = {
                k: row[k] for k in ["name", "id", "channel", "clicks", "conversions"]
            }
            campaigns[cid].update(
                spend=sum(series[cid]), daily=series[cid], budget=row["budget"] / M
            )
        campaigns[cid][row["metric"]] = row["value"]
        if flagged(row, a.floor_micros):
            alerts.append(
                {k: row[k] for k in ["id", "name", "metric", "value", "baseline", "z"]}
            )
    return dict(
        name=a.name,
        currency=a.currency,
        zone=a.zone,
        daily=daily,
        alerts=alerts,
        campaigns=list(campaigns.values()),
        **pace(a.plan / M, daily, DAY),
    )
