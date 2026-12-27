"""Keep human decisions separate from source records and pretrained outputs."""
from alembic import op
from productsignal.fixtures import SQL

revision = "0005_reviews"
down_revision = "0004_feedback"


def upgrade():
    op.get_bind().exec_driver_sql((SQL / "review_schema.sql").read_text())


def downgrade():
    op.execute("DROP TABLE signal_review_events")
