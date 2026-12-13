"""Local reporting simulator. The stream endpoint returns batches without page tokens."""

from fastapi import FastAPI, HTTPException, Query
from generator import generate

app = FastAPI(title="AdPulse mock reporting")
fields = ("campaign", "day", "cost", "clicks", "impressions", "conversions")


def metrics(account):
    if not 1 <= account <= 8:
        raise HTTPException(404, "Unknown account")
    return [dict(zip(fields, row)) for row in generate(account)]


@app.post("/customers/{account}/googleAds:search")
def search(
    account: int,
    pageToken: int = Query(0, ge=0),
    attempt: int = Query(0, ge=0),
    throttle: int = Query(0, ge=0, le=5),
):
    if attempt < throttle:
        raise HTTPException(429, "Simulated quota", headers={"Retry-After": "1"})
    rows = metrics(account)
    end = pageToken + 100
    return dict(
        results=rows[pageToken:end], nextPageToken=str(end) if end < len(rows) else None
    )


@app.post("/customers/{account}/googleAds:searchStream")
def stream(account: int):
    rows = metrics(account)
    return [dict(results=rows[i : i + 100]) for i in range(0, len(rows), 100)]
