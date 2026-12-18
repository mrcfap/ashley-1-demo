"""Persistent, server-only backend. Schema must be migrated separately.

No DDL, fallback to ephemeral data, or credentials in application logs.
The transaction lock serializes bounded state transitions across workers.
"""
from contextlib import contextmanager
import psycopg
from psycopg.rows import dict_row
from app.operations.continuous import ContinuousStore
from app.humanization.engines import AnamnesisV71

LOCK = 71843412026018
TABLES = ('episodes', 'jobs', 'watches', 'alerts', 'decisions', 'milestones')


class DatabaseUnavailable(RuntimeError):
    pass


class Connection:
    def __init__(self, url):
        try:
            self.conn = psycopg.connect(url, connect_timeout=5, prepare_threshold=None, row_factory=dict_row)
            self.conn.execute('SET LOCAL search_path TO ashley_continuous, pg_catalog')
            self.conn.execute("SET LOCAL statement_timeout = '8s'")
            self.conn.execute("SET LOCAL lock_timeout = '5s'")
        except psycopg.Error:
            if hasattr(self, 'conn'):
                self.conn.close()
            raise DatabaseUnavailable('Armazenamento persistente indisponível') from None

    def execute(self, sql, params=()):
        try:
            if sql == 'BEGIN IMMEDIATE':
                return self.conn.execute('SELECT pg_catalog.pg_advisory_xact_lock(%s)', (LOCK,))
            return self.conn.execute(sql.replace('?', '%s'), params)
        except psycopg.Error:
            raise DatabaseUnavailable('Armazenamento persistente indisponível') from None

    def close(self):
        self.conn.close()

    def __enter__(self):
        return self

    def __exit__(self, kind, val, tb):
        try:
            return self.conn.__exit__(kind, val, tb)
        except psycopg.Error:
            raise DatabaseUnavailable('Armazenamento persistente indisponível') from None


class PostgresContinuousStore(ContinuousStore):
    def __init__(self, url):
        self._url = url

    def connect(self):
        return Connection(self._url)

    def ping(self):
        with self.connect() as db:
            for table in TABLES:
                # Static, server-selected identifier, never from a request.
                db.execute(f'SELECT 1 FROM ashley_continuous.{table} LIMIT 0')
        return True


class PostgresAnamnesis(AnamnesisV71):
    def __init__(self, url):
        self._url = url

    @contextmanager
    def _connect(self):
        with Connection(self._url) as db:
            yield db
