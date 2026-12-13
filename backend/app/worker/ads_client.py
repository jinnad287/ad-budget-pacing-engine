import asyncio, random
import httpx
from ..schemas import MetricRow


async def fetch(client, account, throttle=0, sleep=asyncio.sleep):
    rows = []
    token = "0"
    seen = set()
    while token is not None:
        if token in seen or len(seen) >= 100:
            raise ValueError("Invalid page sequence")
        seen.add(token)
        for attempt in range(4):
            delay = 2**attempt + random.random()
            try:
                response = await client.post(
                    f"/customers/{account}/googleAds:search",
                    params=dict(pageToken=token, attempt=attempt, throttle=throttle),
                )
                if response.status_code == 429 or response.status_code >= 500:
                    if attempt == 3:
                        response.raise_for_status()
                    delay = max(delay, float(response.headers.get("Retry-After", 0)))
                else:
                    response.raise_for_status()
                    break
            except httpx.TransportError:
                if attempt == 3:
                    raise
            await sleep(delay)
        payload = response.json()
        rows.extend(
            MetricRow.model_validate(row).model_dump() for row in payload["results"]
        )
        token = payload.get("nextPageToken")
    return rows
