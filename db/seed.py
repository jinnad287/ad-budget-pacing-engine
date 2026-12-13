"""Apply additive schema changes, preserving prior budgets and history."""

import sys
import os
from alembic import command
from alembic.config import Config
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root / "mock-ads-api")]
from backend.app.database import engine, password_hash
from generator import accounts, names, generate, M


def seed():
    command.upgrade(Config(str(root / "db/alembic.ini")), "head")
    with engine.begin() as conn:
        cur = conn.connection.cursor()
        cur.execute("SELECT pg_advisory_xact_lock(73194402)")
        for i, (name, currency, zone, plan, scale) in enumerate(accounts, 1):
            org = 1 if i <= 4 else 2 if i <= 6 else 3
            cur.execute(
                "INSERT INTO advertisers(id,name,currency,zone,plan,floor_micros,org,order_value) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                (i, name, currency, zone, plan * M, 50 * scale * M, org, 100 * scale),
            )
            for j, (title, channel, budget) in enumerate(names):
                cur.execute(
                    "INSERT INTO campaigns VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                    (10 * i + j, i, title, channel, budget * scale * M),
                )
            cur.executemany(
                "INSERT INTO metrics VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                generate(i),
            )
        if os.getenv("DEMO_MODE") != "1":
            email = os.environ["ADMIN_EMAIL"].strip().lower()
            password = os.environ["ADMIN_PASSWORD"]
            if "@" not in email or len(email) > 254 or not 16 <= len(password) <= 256:
                raise ValueError(
                    "Configure an admin email and a 16–256 character password."
                )
            existing = cur.execute(
                "SELECT demo, role FROM users WHERE email=%s", (email,)
            ).fetchone()
            if existing and (existing[0] or existing[1] != "admin"):
                raise ValueError("Choose a dedicated non-demo administrator email.")
            if not existing:
                cur.execute(
                    "INSERT INTO users(org,email,role,password_hash) VALUES(1,%s,'admin',%s)",
                    (email, password_hash(password)),
                )
            return
        for org, domain in enumerate(["agency-demo.io", "west.demo", "east.demo"], 1):
            for role, username in [
                ("admin", "admin"),
                ("editor", "manager"),
                ("viewer", "analyst"),
            ]:
                email = username + "@" + domain
                if not cur.execute(
                    "SELECT 1 FROM users WHERE email=%s", (email,)
                ).fetchone():
                    cur.execute(
                        "INSERT INTO users(org,email,role,password_hash,demo) VALUES (%s,%s,%s,%s,true)",
                        (org, email, role, password_hash(role.title() + "Pass123!")),
                    )


if __name__ == "__main__":
    seed()
