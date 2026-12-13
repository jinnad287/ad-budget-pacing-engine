import unittest, os
from datetime import date
from unittest.mock import AsyncMock
import httpx
from fastapi.testclient import TestClient
from backend.app.services.pacing import status, pace
from backend.app.worker.ads_client import fetch


class Core(unittest.IsolatedAsyncioTestCase):
    def test_pacing(self):
        result = pace(30000, [1000] * 7 + [1900] + [1300] * 7, date(2026, 4, 15))
        self.assertEqual(
            (result["ratio"], result["forecast"], result["allowance"]),
            (1.2, 37500, 800),
        )
        self.assertIsNone(pace(2900, [100] * 29, date(2024, 2, 29))["allowance"])
        self.assertEqual(
            [status(v) for v in (0.84, 0.85, 0.9, 1.1, 1.15, 1.16)],
            [
                "Under pace",
                "Watch low",
                "On pace",
                "On pace",
                "Watch high",
                "Over pace",
            ],
        )

    async def test_retry(self):
        sleep = AsyncMock()

        def provider(req):
            if req.url.params["attempt"] == "0":
                return httpx.Response(429, headers={"Retry-After": "3"})
            return httpx.Response(
                200,
                json={
                    "results": [],
                    "nextPageToken": (
                        "2" if req.url.params["pageToken"] == "0" else None
                    ),
                },
            )

        async with httpx.AsyncClient(
            base_url="http://mock", transport=httpx.MockTransport(provider)
        ) as client:
            self.assertEqual(await fetch(client, 1, sleep=sleep), [])
        self.assertEqual(sleep.await_count, 2)
        sleep.assert_awaited_with(3)


@unittest.skipUnless(
    os.getenv("RUN_DB_TESTS") == "1", "Requires a disposable seeded database"
)
class Integration(unittest.TestCase):
    def setUp(self):
        from backend.app.main import app
        from backend.app.database import engine

        if not engine.url.database.endswith("_test"):
            self.fail("Use a dedicated database ending in _test")
        self.api = TestClient(app)
        self.base = "/api/accounts/1"

    def login(self, name, role):
        res = self.api.post(
            "/api/login",
            json=dict(email=name + "@agency-demo.io", password=role + "Pass123!"),
        )
        self.api.headers["Authorization"] = "Bearer " + res.json()["access_token"]

    def test_access(self):
        self.assertEqual(self.api.get(self.base).status_code, 401)
        self.login("analyst", "Viewer")
        self.assertEqual(self.api.get("/api/accounts/5").status_code, 404)
        self.assertEqual(
            self.api.post(
                self.base + "/rules", json=dict(campaign=10, percent=5)
            ).status_code,
            403,
        )
        data = self.api.get(self.base).json()
        self.assertEqual([a["metric"] for a in data["alerts"]], ["CPA", "CPC", "CTR"])
        self.assertEqual(data["alerts"][0]["baseline"], 40)
        self.assertEqual(data["forecast"], 37500)

    def test_dry_run(self):
        self.login("manager", "Editor")
        api = self.api

        def budget():
            return api.get(self.base).json()["campaigns"][0]["budget"]

        old = budget()
        url = self.base + "/rules"
        self.assertEqual(
            api.post(url, json=dict(campaign=50, percent=5)).status_code, 404
        )
        self.assertEqual(
            api.post(url, json=dict(campaign=10, percent=11)).status_code, 422
        )
        rule = api.post(url, json=dict(campaign=10, percent=10)).json()
        url += "/" + str(rule["id"])
        preview = api.post(url + "/dry-run").json()
        self.assertEqual(budget(), old)

        def apply():
            return api.patch(
                url + "/status", json=dict(status="LIVE", preview_id=preview["id"])
            )

        self.assertEqual(apply().status_code, 403)
        api.put(url, json=dict(percent=5))
        self.login("admin", "Admin")
        self.assertEqual(apply().status_code, 409)
        preview = api.post(url + "/dry-run").json()
        self.assertEqual(apply().status_code, 200)
        self.assertEqual(budget(), preview["proposed"] / 1e6)
        self.assertEqual(apply().status_code, 409)

    def test_sync(self):
        self.login("admin", "Admin")
        for _ in range(2):
            response = self.api.post("/api/sync")
            self.assertEqual([row["rows"] for row in response.json()], [450] * 4)
        self.assertEqual(self.api.get(self.base).json()["spend"], 18000)

    def test_retirement(self):
        self.login("manager", "Editor")
        url = self.base + "/rules"
        rid = self.api.post(url, json={"campaign": 11, "percent": 4}).json()["id"]
        url += "/" + str(rid)
        self.assertEqual(self.api.get(url).json()["status"], "DRY_RUN")
        self.assertEqual(self.api.delete(url).json()["status"], "RETIRED")
        self.assertEqual(self.api.post(url + "/dry-run").status_code, 404)
        self.assertEqual(
            self.api.get(self.base + "/audit-logs").json()[0]["action"], "RETIRED"
        )

    def test_sync_invalidates_preview(self):
        self.login("admin", "Admin")
        url = self.base + "/rules"
        rid = self.api.post(url, json={"campaign": 12, "percent": 6}).json()["id"]
        url += "/" + str(rid)
        preview = self.api.post(url + "/dry-run").json()
        self.assertEqual(self.api.post(self.base + "/sync").status_code, 200)
        response = self.api.patch(
            url + "/status", json={"status": "LIVE", "preview_id": preview["id"]}
        )
        self.assertEqual(response.status_code, 409)

    def test_queue_is_independent_of_recent_audit_entries(self):
        from unittest.mock import patch
        from datetime import timedelta
        from backend.app.services import rule_engine

        self.login("admin", "Admin")
        rules = self.base + "/rules"
        rule = self.api.post(rules, json={"campaign": 10, "percent": 5}).json()
        url = f"{rules}/{rule['id']}"
        old = self.api.post(url + "/dry-run").json()
        latest = self.api.post(url + "/dry-run").json()

        def pending_ids():
            return [row["id"] for row in self.api.get(self.base + "/approvals").json()]

        with patch.object(rule_engine, "PREVIEW_LIFETIME", timedelta(0)):
            self.assertNotIn(latest["id"], pending_ids())
        self.assertNotIn(old["id"], pending_ids())
        response = self.api.patch(
            url + "/status", json={"status": "LIVE", "preview_id": old["id"]}
        )
        self.assertEqual(response.status_code, 409)
        for _ in range(50):
            self.api.post(
                self.base + "/campaigns/11/preview", json={"percent": 1}
            ).raise_for_status()
        self.assertIn(latest["id"], pending_ids())
        self.assertEqual(self.api.get("/api/accounts/5/approvals").status_code, 404)
        self.api.delete(url).raise_for_status()
        self.assertNotIn(latest["id"], pending_ids())
