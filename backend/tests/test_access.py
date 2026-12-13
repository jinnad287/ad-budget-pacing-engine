import os
import secrets
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


@unittest.skipUnless(
    os.getenv("RUN_DB_TESTS") == "1", "Requires isolated test database"
)
class AccessTests(unittest.TestCase):
    def setUp(self):
        from backend.app.database import engine
        from backend.app.main import app

        self.assertTrue(engine.url.database.endswith("_test"))
        self.engine = engine
        self.client = TestClient(app, base_url="https://testserver")
        self.credentials = dict(
            email="analyst@agency-demo.io", password="ViewerPass123!"
        )
        self.header = {"X-AdPulse-Request": "1"}

    def test_browser_session_and_logout(self):
        url = "/api/session"
        self.assertEqual(self.client.post(url, json=self.credentials).status_code, 403)
        result = self.client.post(url, json=self.credentials, headers=self.header)
        self.assertEqual(result.status_code, 200)
        self.assertNotIn("access_token", result.json())
        self.assertEqual(result.headers["cache-control"], "no-store")
        for flag in ["HttpOnly", "Secure", "SameSite=strict", "Path=/api"]:
            self.assertIn(flag, result.headers["set-cookie"])
        old = result.cookies["adpulse_session"]
        self.assertEqual(self.client.get(url).status_code, 200)
        proxied = {**self.header, "Authorization": "Bearer proxy-identity"}
        self.assertEqual(self.client.get(url, headers=proxied).status_code, 200)
        self.assertEqual(self.client.delete(url).status_code, 403)
        self.assertEqual(self.client.delete(url, headers=self.header).status_code, 204)
        self.client.cookies.set("adpulse_session", old)
        self.assertEqual(self.client.get(url).status_code, 401)

    def test_demo_accounts_blocked_in_managed_mode(self):
        with patch("backend.app.access.DEMO_MODE", False):
            self.assertFalse(self.client.get("/api/config").json()["demo"])
            res = self.client.post("/api/login", json=self.credentials)
            self.assertEqual(res.status_code, 401)

    def test_role_change_revokes_bearer_session(self):
        def login(email, password):
            result = self.client.post(
                "/api/login", json={"email": email, "password": password}
            )
            return {"Authorization": "Bearer " + result.json()["access_token"]}

        admin = login("admin@west.demo", "AdminPass123!")
        viewer = login("analyst@west.demo", "ViewerPass123!")
        data = self.client.get("/api/accounts/5/insights", headers=admin).json()
        uid = next(
            u["id"] for u in data["members"] if u["email"] == "analyst@west.demo"
        )
        try:
            self.client.put(
                f"/api/users/{uid}/editor", headers=admin
            ).raise_for_status()
            self.assertEqual(
                self.client.get("/api/session", headers=viewer).status_code, 401
            )
        finally:
            self.client.put(
                f"/api/users/{uid}/viewer", headers=admin
            ).raise_for_status()

    def test_shared_rate_limit(self):
        from backend.app.access import quota

        identity = secrets.token_hex(8)
        with Session(self.engine) as first:
            quota(first, "test", identity, 1)
        with Session(self.engine) as second:
            with self.assertRaises(HTTPException) as denied:
                quota(second, "test", identity, 1)
            self.assertEqual(denied.exception.status_code, 429)
            self.assertGreater(int(denied.exception.headers["Retry-After"]), 0)
            quota(second, "other", identity, 1)

    def test_signin_throttling_returns_retry_header(self):
        body = dict(email=secrets.token_hex(10) + "@example.test", password="invalid")
        with patch("backend.app.access.LOGIN_LIMIT", 1):
            self.assertEqual(self.client.post("/api/login", json=body).status_code, 401)
            denied = self.client.post("/api/login", json=body)
            self.assertEqual(denied.status_code, 429)
            self.assertGreater(int(denied.headers["retry-after"]), 0)
