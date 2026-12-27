"""Run identical tests on in-memory SQLite or an isolated PostgreSQL cluster."""
from contextlib import closing
import os
import sqlite3
import pytest
from productsignal.fixtures import seed


@pytest.fixture
def db():
    socket = os.getenv("PS_TEST_SOCKET")
    if socket:
        import psycopg
        from psycopg.rows import dict_row

        with closing(psycopg.connect(host=socket, user="fixture", dbname="fixture_lab",
                                     row_factory=dict_row)) as conn:
            seed(conn)
            yield conn  # Closing without commit rolls back DDL and fixtures.
    else:
        with closing(sqlite3.connect(":memory:")) as conn:
            seed(conn)
            yield conn


@pytest.fixture
def integrity_error(db):
    if isinstance(db, sqlite3.Connection):
        return sqlite3.IntegrityError
    import psycopg
    return psycopg.IntegrityError
