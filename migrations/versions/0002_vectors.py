"""Derived, versioned MiniLM vectors. Source snapshots remain immutable."""
from alembic import op

revision = "0002_vectors"
down_revision = "0001_weekly"


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("""
        CREATE TABLE request_vectors (
            account_id TEXT NOT NULL REFERENCES accounts(account_id),
            model_key TEXT NOT NULL,
            body_hash BYTEA NOT NULL CHECK (octet_length(body_hash) = 32),
            embedding vector(384) NOT NULL CHECK (vector_norm(embedding) > 0),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (account_id, model_key, body_hash)
        )
    """)
    op.execute("""
        CREATE TABLE query_vectors (
            model_key TEXT NOT NULL,
            query_hash BYTEA NOT NULL CHECK (octet_length(query_hash) = 32),
            embedding vector(384) NOT NULL CHECK (vector_norm(embedding) > 0),
            PRIMARY KEY (model_key, query_hash)
        )
    """)


def downgrade():
    op.execute("DROP TABLE query_vectors")
    op.execute("DROP TABLE request_vectors")
    # Leave the shared extension and all source data in place.
