"""Server-side OAuth. Only a configured operator can use real integrations."""

import os, hmac, re
from urllib.parse import quote
import httpx
from fastapi import HTTPException


def available(aid, kind):
    common = [
        "GOOGLE_CLIENT_ID",
        "GOOGLE_CLIENT_SECRET",
        "GOOGLE_REFRESH_TOKEN",
        "GOOGLE_OPERATOR_KEY",
    ]
    needed = (
        ["GOOGLE_ADS_DEVELOPER_TOKEN", "GOOGLE_ADS_CUSTOMER_ID"]
        if kind == "ads"
        else ["GOOGLE_SHEET_ID"]
    )
    return str(aid) == os.getenv("GOOGLE_ACCOUNT_ID") and all(
        os.getenv(k) for k in common + needed
    )


def call(aid, kind, key, data=None, client=None, *, verify_only=False):
    if not available(aid, kind):
        raise HTTPException(409, "Configure server credentials for this account first.")
    if not hmac.compare_digest(
        key.encode(), os.environ["GOOGLE_OPERATOR_KEY"].encode()
    ):
        raise HTTPException(403, "Invalid integration key")
    with client or httpx.Client(timeout=25) as http:
        try:
            res = http.post(
                "https://oauth2.googleapis.com/token",
                data=dict(
                    grant_type="refresh_token",
                    client_id=os.environ["GOOGLE_CLIENT_ID"],
                    client_secret=os.environ["GOOGLE_CLIENT_SECRET"],
                    refresh_token=os.environ["GOOGLE_REFRESH_TOKEN"],
                ),
            )
            res.raise_for_status()
            headers = {"Authorization": "Bearer " + res.json()["access_token"]}
            if kind == "sheets":
                sheet = quote(os.environ["GOOGLE_SHEET_ID"], safe="")
                if verify_only:
                    res = http.get(
                        f"https://sheets.googleapis.com/v4/spreadsheets/{sheet}",
                        headers=headers,
                        params={"fields": "spreadsheetId"},
                    )
                    res.raise_for_status()
                    if res.json()["spreadsheetId"] != os.environ["GOOGLE_SHEET_ID"]:
                        raise ValueError("Unexpected spreadsheet")
                    return {
                        "message": "Google Sheets read access verified. Write access requires an export."
                    }
                res = http.post(
                    f"https://sheets.googleapis.com/v4/spreadsheets/{sheet}/values/A:H:append",
                    headers=headers,
                    params={
                        "valueInputOption": "RAW",
                        "insertDataOption": "INSERT_ROWS",
                    },
                    json={"values": data},
                )
                res.raise_for_status()
                return dict(rows=res.json()["updates"]["updatedRows"])
            customer = os.environ["GOOGLE_ADS_CUSTOMER_ID"].replace("-", "")
            if not re.fullmatch(r"\d{10}", customer):
                raise ValueError()
            headers["developer-token"] = os.environ["GOOGLE_ADS_DEVELOPER_TOKEN"]
            if os.getenv("GOOGLE_MANAGER_ID"):
                headers["login-customer-id"] = os.environ["GOOGLE_MANAGER_ID"].replace(
                    "-", ""
                )
            version = os.getenv("GOOGLE_ADS_VERSION") or "v26"
            if not re.fullmatch(r"v[0-9]+", version):
                raise ValueError()
            query = "SELECT campaign.id, campaign.name, customer.currency_code, metrics.cost_micros, metrics.clicks, metrics.conversions, metrics.conversions_value FROM campaign WHERE segments.date DURING LAST_30_DAYS ORDER BY metrics.cost_micros DESC LIMIT 100"
            if verify_only:
                query = "SELECT customer.id FROM customer LIMIT 1"
            res = http.post(
                f"https://googleads.googleapis.com/{version}/customers/{customer}/googleAds:search",
                headers=headers,
                json={"query": query},
            )
            res.raise_for_status()
            if verify_only:
                rows = res.json()["results"]
                if not rows or str(rows[0]["customer"]["id"]) != customer:
                    raise ValueError("Unexpected customer")
                return {"message": "Google Ads customer read access verified."}
            return dict(
                rows=[
                    dict(
                        name=r["campaign"]["name"],
                        currency=r["customer"]["currencyCode"],
                        spend=int(r.get("metrics", {}).get("costMicros", 0)) / 1e6,
                        clicks=int(r.get("metrics", {}).get("clicks", 0)),
                        conversions=float(r.get("metrics", {}).get("conversions", 0)),
                        value=float(r.get("metrics", {}).get("conversionsValue", 0)),
                    )
                    for r in res.json().get("results", [])
                ]
            )
        except (httpx.HTTPError, KeyError, ValueError, TypeError):
            raise HTTPException(
                502, "Google request failed. Check access, scopes, API version and IDs."
            ) from None
