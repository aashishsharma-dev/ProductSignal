"""Initial schema and one durable receipt per accepted batch."""
from alembic import op

from productsignal.fixtures import SQL

revision = "0001_weekly"
down_revision = None


def upgrade():
    # Keep schema.sql frozen as the shared Week 1 baseline.
    op.get_bind().exec_driver_sql((SQL / "schema.sql").read_text())
    op.execute("""
        CREATE TABLE import_log (
            batch_key TEXT PRIMARY KEY,
            content_hash TEXT NOT NULL,
            imported_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)


def downgrade():
    raise RuntimeError("Downgrading the initial schema would delete review history.")
