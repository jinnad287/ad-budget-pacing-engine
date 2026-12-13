"""Track revocable sessions, demo identities and shared rate limits."""

from alembic import op

revision = "0002_access"
down_revision = "0001_baseline"


def upgrade():
    op.execute("ALTER TABLE users ADD COLUMN demo boolean NOT NULL DEFAULT false")
    op.execute(
        """UPDATE users SET demo=true
        WHERE split_part(email, '@', 1) IN ('admin','manager','analyst')
        AND split_part(email, '@', 2) IN ('agency-demo.io','west.demo','east.demo')"""
    )
    op.execute(
        """CREATE TABLE auth_sessions (
        id text PRIMARY KEY,
        user_id int NOT NULL REFERENCES users ON DELETE CASCADE,
        expires timestamptz NOT NULL
    )"""
    )
    op.execute("CREATE INDEX sessions_by_user ON auth_sessions(user_id)")
    op.execute("CREATE INDEX sessions_by_expiry ON auth_sessions(expires)")
    op.execute(
        """CREATE TABLE rate_limits (
        scope text PRIMARY KEY,
        resets timestamptz NOT NULL,
        hits int NOT NULL
    )"""
    )
    op.execute("CREATE INDEX limits_by_reset ON rate_limits(resets)")


def downgrade():
    op.drop_table("rate_limits")
    op.drop_table("auth_sessions")
    op.drop_column("users", "demo")
