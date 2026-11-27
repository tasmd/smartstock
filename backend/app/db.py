"""Short PostgreSQL transactions; connections are lazy so authoring needs no services."""

from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg.rows import dict_row


class Database:
    def __init__(self, url: str | None):
        self.url = url

    @contextmanager
    def transaction(self, *, snapshot=False):
        if not self.url:
            raise psycopg.OperationalError("Database is not configured")
        with psycopg.connect(self.url, connect_timeout=3, row_factory=dict_row) as connection:
            if snapshot:
                connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            connection.execute("SET LOCAL statement_timeout = '5s'")
            connection.execute("SET LOCAL lock_timeout = '3s'")
            yield connection

    def migrate(self):
        """Forward-only, checksum-verified migrations under a transaction-scoped lock."""
        import hashlib

        with self.transaction() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(1937007475)")
            conn.execute("""CREATE TABLE IF NOT EXISTS schema_migrations (
                version text PRIMARY KEY, checksum text NOT NULL, applied_at timestamptz
                NOT NULL DEFAULT now())""")
            for path in sorted((Path(__file__).parents[1] / "migrations").glob("*.sql")):
                source = path.read_text(encoding="utf-8")
                checksum = hashlib.sha256(source.encode()).hexdigest()
                old = conn.execute(
                    "SELECT checksum FROM schema_migrations WHERE version=%s", (path.name,)
                ).fetchone()
                if old:
                    if old["checksum"] != checksum:
                        raise ValueError("An applied migration has changed")
                    continue
                conn.execute(source, prepare=False)
                conn.execute(
                    "INSERT INTO schema_migrations(version,checksum) VALUES (%s,%s)",
                    (path.name, checksum),
                )
