"""Adopt existing installations and initialize blank PostgreSQL databases."""

from pathlib import Path
from alembic import op

revision = "0001_baseline"
down_revision = None


def upgrade():
    # Frozen, idempotent baseline preserves existing rows and identifiers.
    baseline = Path(__file__).resolve().parents[2] / "schema.sql"
    op.get_bind().exec_driver_sql(baseline.read_text())


def downgrade():
    raise RuntimeError(
        "Baseline predates version tracking. Restore a database backup instead."
    )
