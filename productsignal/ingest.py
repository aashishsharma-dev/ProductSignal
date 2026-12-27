"""Load full, dated snapshots. Every successful import has one durable receipt."""
from hashlib import sha256
import json
from pathlib import Path

from alembic import command
from alembic.config import Config
import psycopg
from psycopg.rows import dict_row
from sqlalchemy import URL, create_engine

from .fixtures import DATA, ROOT, insert, load_catalog, load_week, read


def connect_local(socket, user="productsignal"):
    """Migrate the project database, then open the normal row-based connection."""
    if not Path(socket).is_absolute() or not Path(socket).is_dir():
        raise ValueError("Expected a local PostgreSQL socket directory")
    url = URL.create("postgresql+psycopg", username=user, database="postgres",
                     query={"host": str(socket)})
    engine = create_engine(url)
    try:
        with engine.begin() as conn:
            config = Config()
            config.set_main_option("script_location", str(ROOT / "migrations"))
            config.attributes["connection"] = conn
            command.upgrade(config, "head")
    finally:
        engine.dispose()
    return psycopg.connect(host=str(socket), dbname="postgres", user=user,
                           row_factory=dict_row, autocommit=True)


def claim(db, key, payload):
    """Called inside the same transaction that writes the batch."""
    content = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    digest = sha256(content.encode()).hexdigest()
    receipt = db.execute("""
        INSERT INTO import_log(batch_key, content_hash) VALUES (%s, %s)
        ON CONFLICT (batch_key) DO NOTHING RETURNING batch_key
    """, (key, digest)).fetchone()
    if receipt:
        return True
    prior = db.execute("SELECT content_hash FROM import_log WHERE batch_key = %s",
                       (key,)).fetchone()
    if prior["content_hash"] != digest:
        raise ValueError(f"Changed batch {key}. Stored history preserved. Review the correction.")
    return False


def import_friday(db, week, reviews):
    """Any invalid record rolls back the entire Friday, including its receipt."""
    day = week["as_of"]
    with db.transaction():
        if not claim(db, day, [week, reviews]):
            return False
        load_week(db, week)
        for review in reviews:
            if review["as_of"] != day:
                raise ValueError("Review and snapshot dates must match")
            insert(db, "prior_reviews", review)
    return True


def sync(db, root=DATA):
    catalog = read(root / "catalog.json")
    with db.transaction():
        if claim(db, "catalog", catalog):
            load_catalog(db, catalog)

    reviews = read(root / "prior_reviews.json")
    paths = sorted((root / "snapshots").glob("*.json"))
    dates = {p.stem for p in paths}
    if any(r["as_of"] not in dates for r in reviews):
        raise ValueError("Review without a matching Friday")
    status = {}
    for path in paths:
        week = read(path)
        if path.stem != week["as_of"]:
            raise ValueError("Snapshot name and reporting date disagree")
        history = [r for r in reviews if r["as_of"] == path.stem]
        status[path.stem] = import_friday(db, week, history)
    return status
