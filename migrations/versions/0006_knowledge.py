"""Cache approved product passage embeddings separately from customer vectors."""
from alembic import op

revision = "0006_knowledge"
down_revision = "0005_reviews"


def upgrade():
    op.execute("""
        CREATE TABLE knowledge_vectors (
            model_key TEXT NOT NULL,
            passage_hash BYTEA NOT NULL CHECK (octet_length(passage_hash) = 32),
            embedding vector(384) NOT NULL CHECK (vector_norm(embedding) > 0),
            PRIMARY KEY (model_key, passage_hash)
        )
    """)


def downgrade():
    op.execute("DROP TABLE knowledge_vectors")
