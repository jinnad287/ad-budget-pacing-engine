"""Reporting for selectable date windows. Monetary inputs are in account units."""

from datetime import timedelta
import calendar
from sqlalchemy import text
from fastapi import HTTPException
from .pacing import DAY, report
from .anomalies import scores, flagged

FIRST = DAY - timedelta(days=89)
DEFAULT = DAY.replace(day=1)
ONE = timedelta(days=1)


def divide(a, b):
    return a / b if b else None


def summary(rows, value):
    spend, clicks, impressions, conversions = [
        sum(row[k] for row in rows)
        for k in ("spend", "clicks", "impressions", "conversions")
    ]
    revenue = conversions * value
    return dict(
        spend=spend,
        clicks=clicks,
        impressions=impressions,
        conversions=conversions,
        revenue=revenue,
        roas=divide(revenue, spend),
        cpa=divide(spend, conversions),
        cpc=divide(spend, clicks),
        cvr=divide(100 * conversions, clicks),
        ctr=divide(100 * clicks, impressions),
    )


def optimize(campaigns, limit):
    """Maximize linear conversions per budget unit with box constraints and a fixed sum."""
    allocations = []
    for c in campaigns:
        base = round(c["budget"] * 100)
        efficiency = divide(c["conversions"], c["spend"])
        room = (
            base * limit // 100 if efficiency is not None and c["clicks"] >= 30 else 0
        )
        allocations.append(
            dict(
                name=c["name"], before=base, after=base, room=room, rate=efficiency or 0
            )
        )
    ordered = sorted(allocations, key=lambda c: c["rate"])
    i, j = 0, len(ordered) - 1
    while i < j and ordered[i]["rate"] < ordered[j]["rate"]:
        low, high = ordered[i], ordered[j]
        move = min(low["room"], high["room"])
        low["after"] -= move
        high["after"] += move
        for item in (low, high):
            item["room"] -= move
        if low["room"] == 0:
            i += 1
        if high["room"] == 0:
            j -= 1
    return [
        dict(
            name=c["name"],
            before=c["before"] / 100,
            after=c["after"] / 100,
            gain=(c["after"] - c["before"]) * c["rate"] / 100,
        )
        for c in allocations
    ]


def backtest(rows):
    totals = {}
    for r in rows:
        totals[r["day"]] = totals.get(r["day"], 0) + r["spend"]
    days = sorted(totals)
    results = []
    for i in range(7, len(days) - 6):
        training = [totals[d] for d in days[i - 7 : i]]
        actual = sum(totals[d] for d in days[i : i + 7])
        results.append(
            dict(
                start=days[i],
                end=days[i + 6],
                predicted=sum(training),
                actual=actual,
                error=abs(sum(training) - actual),
                naive=abs(training[-1] * 7 - actual),
            )
        )
    return results


def diagnosis(metric, now, prior):
    pairs = {
        "CPA": ("cpc", "cvr"),
        "CPC": ("spend", "clicks"),
        "CTR": ("clicks", "impressions"),
    }
    x, y = pairs[metric]
    factors = []
    for key in (x, y):
        v, b = now[key], prior[key]
        factors.append(
            dict(
                metric=key.upper(),
                prior=b,
                current=v,
                delta=(v / b - 1) * 100 if b and v is not None else None,
            )
        )
    return factors


def advice(metric, positive):
    return {
        (
            "CPA",
            True,
        ): "Check conversion lag and landing-page changes before reducing bids.",
        (
            "CPA",
            False,
        ): "Validate attribution and lead quality before increasing allocation.",
        (
            "CPC",
            True,
        ): "Inspect expensive search terms and auction pressure. Test a lower bid cap.",
        ("CPC", False): "Check whether lower-cost traffic is still converting.",
        (
            "CTR",
            False,
        ): "Compare creative fatigue and audience expansion. Test a new creative on a limited audience.",
        ("CTR", True): "Check whether the extra clicks also increased conversions.",
    }[metric, positive]


def analyze(db, a, start=DEFAULT, end=DAY, limit=10):
    if not FIRST <= start <= end <= DAY:
        raise HTTPException(
            422, "Choose January 16 through April 15, 2026 in date order."
        )
    settings = (
        db.execute(
            text(
                "select order_value::float as value,floor_micros/1000000.0 as floor from advertisers where id=:a"
            ),
            dict(a=a.id),
        )
        .mappings()
        .one()
    )
    value = settings["value"]
    rows = (
        db.execute(
            text(
                """SELECT c.id,c.name,c.channel,c.budget/1000000.0::float budget,m.day,
        m.cost/1000000.0::float spend,m.clicks,m.impressions,m.conversions::float conversions
        FROM campaigns c JOIN metrics m ON m.campaign=c.id
        WHERE c.account=:a AND m.day BETWEEN :first AND :end ORDER BY m.day,c.id"""
            ),
            dict(a=a.id, first=FIRST, end=end),
        )
        .mappings()
        .all()
    )
    n = (end - start).days + 1
    prev = start - n * ONE

    def window(data):
        now = [r for r in data if start <= r["day"] <= end]
        prior = [r for r in data if prev <= r["day"] < start]
        return dict(
            **summary(now, value),
            previous=summary(prior, value) if prev >= FIRST else None,
        )

    campaigns = []
    alerts = []
    recommendations = []
    points = scores(db, a, end)
    for cid in sorted({r["id"] for r in rows}):
        data = [r for r in rows if r["id"] == cid]
        if len(data) != (end - FIRST).days + 1:
            raise HTTPException(409, "Incomplete history")
        c = {k: data[0][k] for k in ("id", "name", "channel", "budget")}
        c.update(window(data))
        c["days"] = [
            dict(day=r["day"], **summary([r], value)) for r in data if r["day"] >= start
        ]
        campaigns.append(c)
        for row in points:
            if row["id"] != cid or not flagged(row, a.floor_micros):
                continue
            metric = row["metric"]
            reason = advice(metric, row["z"] > 0)
            alerts.append(
                dict(
                    name=c["name"],
                    id=cid,
                    metric=metric,
                    z=float(row["z"]),
                    baseline=float(row["baseline"]),
                    value=float(row["value"]),
                    factors=diagnosis(
                        metric, summary(data[-1:], value), summary(data[-8:-1], value)
                    ),
                    advice=reason,
                )
            )
            recommendations.append(
                dict(
                    title=c["name"] + " · " + metric,
                    detail=f"{row['value']:.2f} versus {row['baseline']:.2f} in the prior week. "
                    + reason,
                )
            )
    total = window(rows)
    if start.day == 1 and start.month == end.month:
        remaining = calendar.monthrange(end.year, end.month)[1] - end.day
        plan = a.plan / 1000000
        week = sum(r["spend"] for r in rows if r["day"] > end - 7 * ONE)
        projected = total["spend"] + week * remaining / 7
        gap = projected - plan
        if remaining and abs(gap) > plan * 0.05:
            target = max(0, (plan - total["spend"]) / remaining)
            direction = "above" if gap > 0 else "below"
            step = (
                "Review high-CPA campaigns first."
                if gap > 0
                else "Check demand before raising efficient campaign budgets."
            )
            recommendations.insert(
                0,
                dict(
                    title="Monthly plan review",
                    detail=f"At the trailing seven-day rate, spend projects {abs(gap):,.2f} {a.currency} {direction} the monthly plan. The remaining allowance averages {target:,.2f} per day. {step}",
                ),
            )
    if total["cpa"]:
        for c in campaigns:
            if c["spend"] and (not c["conversions"] or c["cpa"] > 1.15 * total["cpa"]):
                recommendations.append(
                    dict(
                        title=c["name"] + " · Efficiency review",
                        detail=f"Spent {c['spend']:,.2f} {a.currency} for {c['conversions']:.1f} conversions. Compare traffic quality with the account CPA of {total['cpa']:.2f} before shifting budget.",
                    )
                )
    if not recommendations:
        recommendations.append(
            dict(
                title="Maintain current allocations",
                detail="No threshold breaches. Review the next seven complete days before changing budgets.",
            )
        )
    return dict(
        start=start,
        end=end,
        previousStart=prev if prev >= FIRST else None,
        previousEnd=start - ONE,
        summary=total,
        campaigns=campaigns,
        allocations=optimize(campaigns, limit),
        alerts=alerts,
        recommendations=recommendations,
        tests=backtest([r for r in rows if r["day"] >= start - 7 * ONE]),
        settings=dict(settings),
    )


def portfolio(db, accounts):
    result = []
    for a in accounts:
        d = report(db, a)
        result.append(
            dict(
                id=a.id,
                name=a.name,
                currency=a.currency,
                spend=d["spend"],
                plan=d["plan"],
                ratio=d["ratio"],
                forecast=d["forecast"],
                status=d["status"],
                alerts=len(d["alerts"]),
            )
        )
    return sorted(result, key=lambda p: (-p["alerts"], -abs(1 - p["ratio"])))


def document(a, data):
    t = data["summary"]
    lines = [
        a.name + " | Advertising review",
        f"{data['start']} to {data['end']} · {a.currency}",
        "",
        f"Spend {t['spend']:,.2f}  |  Conversions {t['conversions']:,.2f}",
        f"Estimated revenue {t['revenue']:,.2f}  |  ROAS {t['roas'] or 0:.2f}x",
        f"Revenue assumes {data['settings']['value']:,.2f} per conversion.",
        "",
    ]
    if t["previous"]:
        lines.append(
            f"Spend change vs previous period: {t['spend']-t['previous']['spend']:+,.2f}"
        )
    lines += ["", "Campaigns"] + [
        f"{c['name']} · {c['spend']:,.2f} spend · {c['conversions']:.2f} conversions"
        for c in data["campaigns"]
    ]
    lines += ["", "Recommended next steps"] + [
        r["title"] + " — " + r["detail"] for r in data["recommendations"]
    ]
    return "\n".join(
        lines + ["", "Synthetic demo data. No budget changes applied by this report."]
    )
