import os, unittest, httpx, json
from unittest.mock import patch
from backend.app.services.intelligence import optimize, backtest, diagnosis
from backend.app.services.google import call
from datetime import date, timedelta


class Logic(unittest.TestCase):
    def test_optimize(self):
        data = [
            dict(name=str(i), budget=100, clicks=50, conversions=i, spend=100)
            for i in [1, 2, 3]
        ]
        self.assertEqual([r["after"] for r in optimize(data, 10)], [90, 100, 110])
        self.assertEqual(sum(r["after"] for r in optimize(data, 30)), 300)

    def test_holdout(self):
        data = [
            dict(day=date(2026, 1, 1) + timedelta(days=i), spend=10 if i < 7 else 20)
            for i in range(14)
        ]
        t = backtest(data)[0]
        self.assertEqual((t["predicted"], t["actual"]), (70, 140))

    def test_google(self):
        def provider(r):
            if r.url.host == "oauth2.googleapis.com":
                return httpx.Response(200, json={"access_token": "test"})
            self.assertEqual(r.headers["Authorization"], "Bearer test")
            if r.url.host == "sheets.googleapis.com":
                if r.method == "GET":
                    self.assertEqual(r.url.params["fields"], "spreadsheetId")
                    return httpx.Response(200, json={"spreadsheetId": "test"})
                self.assertIn("RAW", str(r.url))
                return httpx.Response(200, json={"updates": {"updatedRows": 1}})
            self.assertIn("googleAds:search", r.url.path)
            if (
                json.loads(r.content)["query"]
                == "SELECT customer.id FROM customer LIMIT 1"
            ):
                return httpx.Response(
                    200, json={"results": [{"customer": {"id": "1234567890"}}]}
                )
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "campaign": {"name": "A"},
                            "customer": {"currencyCode": "USD"},
                            "metrics": {"costMicros": "1000000"},
                        }
                    ]
                },
            )

        env = {
            k: "test"
            for k in [
                "GOOGLE_CLIENT_ID",
                "GOOGLE_CLIENT_SECRET",
                "GOOGLE_REFRESH_TOKEN",
                "GOOGLE_OPERATOR_KEY",
                "GOOGLE_ADS_DEVELOPER_TOKEN",
                "GOOGLE_SHEET_ID",
            ]
        }
        with patch.dict(
            os.environ,
            dict(env, GOOGLE_ACCOUNT_ID="1", GOOGLE_ADS_CUSTOMER_ID="1234567890"),
        ):

            def client():
                return httpx.Client(transport=httpx.MockTransport(provider))

            for service in ("ads", "sheets"):
                result = call(1, service, "test", client=client(), verify_only=True)
                self.assertIn("verified", result["message"])
            self.assertEqual(
                call(1, "ads", "test", client=client())["rows"][0]["spend"], 1
            )
            self.assertEqual(
                call(1, "sheets", "test", [["value"]], client())["rows"], 1
            )


@unittest.skipUnless(os.getenv("RUN_DB_TESTS") == "1", "Integration only")
class Features(unittest.TestCase):
    def setUp(self):
        from backend.app.main import app
        from backend.app.database import engine
        from fastapi.testclient import TestClient

        assert engine.url.database.endswith("_test")
        self.api = TestClient(app)
        token = self.api.post(
            "/api/login",
            json=dict(email="admin@agency-demo.io", password="AdminPass123!"),
        ).json()["access_token"]
        self.api.headers["Authorization"] = "Bearer " + token
        self.url = "/api/accounts/1"

    def test_analysis(self):
        self.assertEqual(len(self.api.get("/api/portfolio").json()), 4)
        data = self.api.get(self.url + "/insights").json()
        self.assertEqual(data["summary"]["spend"], 18000)
        self.assertEqual(len(data["alerts"]), 3)
        self.assertTrue(data["tests"])
        self.assertEqual(
            data["summary"]["revenue"], data["summary"]["conversions"] * 100
        )
        self.assertEqual(
            self.api.get(self.url + "/insights?start=2026-04-16").status_code, 422
        )

    def test_condition(self):
        url = self.url + "/rules"
        for value, code in [(60, 200), (80, 409)]:
            r = self.api.post(
                url, json=dict(campaign=10, percent=5, metric="CPA", threshold=value)
            ).json()
            self.assertEqual(
                self.api.post(url + "/" + str(r["id"]) + "/dry-run").status_code, code
            )

    def test_report(self):
        result = self.api.post(self.url + "/reports").json()
        self.assertIn("Northstar", result["document"])
        self.assertEqual(
            self.api.get("/api/accounts/2/reports/" + str(result["id"])).status_code,
            404,
        )
        for n in [60, 0]:
            self.assertEqual(
                self.api.put(self.url + "/schedules/report/" + str(n)).status_code, 200
            )
