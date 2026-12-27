"""Cross-channel source identities and immutable feedback revisions."""
from alembic import op
from productsignal.fixtures import SQL

revision = "0004_feedback"
down_revision = "0003_discovery"


def upgrade():
    op.get_bind().exec_driver_sql((SQL / "feedback_schema.sql").read_text())


def downgrade():
    op.execute("DROP VIEW visible_feedback")
    op.execute("DROP TABLE feedback_versions")
    op.execute("DROP TABLE feedback_items")
