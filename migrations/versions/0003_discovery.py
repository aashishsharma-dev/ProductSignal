"""Isolate extra discovery exercises from weekly evidence."""
from alembic import op
from productsignal.fixtures import SQL

revision = "0003_discovery"
down_revision = "0002_vectors"


def upgrade():
    op.get_bind().exec_driver_sql((SQL / "discovery_schema.sql").read_text())


def downgrade():
    op.execute("DROP VIEW visible_discovery")
    op.execute("DROP TABLE discovery_samples")
