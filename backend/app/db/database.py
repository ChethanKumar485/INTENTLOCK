"""Dual-dialect ACID database abstraction supporting SQLite (dev/test) and PostgreSQL (Vercel/cloud)."""

from __future__ import annotations

import os
import sqlite3
import ssl
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Sequence
from urllib.parse import unquote, urlparse

from app.config import resolve_database_config, settings


class DuplicateRecordError(Exception):
    """Raised when a UNIQUE constraint rejects a duplicate write."""


def _translate_sql(sql: str, dialect: str) -> str:
    """Translate `?` positional placeholders to `%s` for PostgreSQL (pg8000) safely."""
    if dialect != "postgres":
        return sql
    # Avoid replacing `?` inside single-quoted SQL literals
    out: List[str] = []
    in_quote = False
    i = 0
    while i < len(sql):
        ch = sql[i]
        if ch == "'":
            in_quote = not in_quote
            out.append(ch)
        elif ch == "?" and not in_quote:
            out.append("%s")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


class TransactionHandle:
    """Database transaction cursor helper ensuring identical dict-row semantics across dialects."""

    def __init__(self, conn: Any, dialect: str) -> None:
        self.conn = conn
        self.dialect = dialect

    def execute(self, sql: str, params: Sequence[Any] = ()) -> int:
        query = _translate_sql(sql, self.dialect)
        cur = self.conn.cursor()
        try:
            cur.execute(query, tuple(params))
            return cur.rowcount if cur.rowcount is not None else 0
        except Exception as exc:
            msg = str(exc).lower()
            if "unique constraint" in msg or "duplicate key" in msg or "23505" in msg:
                raise DuplicateRecordError(str(exc)) from exc
            raise
        finally:
            cur.close()

    def fetchone(self, sql: str, params: Sequence[Any] = ()) -> Optional[Dict[str, Any]]:
        query = _translate_sql(sql, self.dialect)
        cur = self.conn.cursor()
        try:
            cur.execute(query, tuple(params))
            row = cur.fetchone()
            if row is None:
                return None
            if self.dialect == "sqlite":
                return dict(row)
            cols = [desc[0] for desc in (cur.description or [])]
            return dict(zip(cols, row))
        finally:
            cur.close()

    def fetchall(self, sql: str, params: Sequence[Any] = ()) -> List[Dict[str, Any]]:
        query = _translate_sql(sql, self.dialect)
        cur = self.conn.cursor()
        try:
            cur.execute(query, tuple(params))
            rows = cur.fetchall()
            if not rows:
                return []
            if self.dialect == "sqlite":
                return [dict(r) for r in rows]
            cols = [desc[0] for desc in (cur.description or [])]
            return [dict(zip(cols, r)) for r in rows]
        finally:
            cur.close()


class DatabaseManager:
    """Thread-safe ACID database manager supporting SQLite and PostgreSQL (`pg8000`)."""

    def __init__(
        self,
        database_url: Optional[str] = None,
        sqlite_path: Optional[str] = None,
        source_env_var: str = "",
    ) -> None:
        if database_url is not None:
            raw_url = database_url.strip()
            env_name = source_env_var or ("custom_arg" if raw_url else "")
        else:
            raw_url, env_name = resolve_database_config()
            if not raw_url and settings.database_url:
                raw_url = settings.database_url.strip()
        self.database_url = raw_url
        self.source_env_var = env_name
        self.sqlite_path = sqlite_path if sqlite_path is not None else settings.sqlite_path
        self.dialect = (
            "postgres"
            if raw_url.startswith(("postgres://", "postgresql://", "postgresql+"))
            else "sqlite"
        )
        self.is_ephemeral = self.dialect == "sqlite" and (
            self.sqlite_path.startswith("/tmp") or settings.is_production
        )
        self._lock = threading.RLock()
        self._initialized = False

    def _connect_sqlite(self) -> sqlite3.Connection:
        db_file = Path(self.sqlite_path)
        db_file.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db_file), timeout=30.0, isolation_level=None, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA busy_timeout = 30000;")
        try:
            conn.execute("PRAGMA journal_mode = WAL;")
        except sqlite3.OperationalError:
            pass
        return conn

    def _connect_postgres(self) -> Any:
        import pg8000.dbapi  # type: ignore

        norm_url = self.database_url
        if norm_url.startswith("postgresql+"):
            norm_url = "postgresql://" + norm_url.split("://", 1)[1]
        parsed = urlparse(norm_url)
        ssl_ctx = None
        if "sslmode=disable" not in norm_url.lower():
            ssl_ctx = ssl.create_default_context()
        port = parsed.port or 5432
        conn = pg8000.dbapi.connect(
            user=unquote(parsed.username or "postgres"),
            password=unquote(parsed.password or ""),
            host=parsed.hostname or "localhost",
            port=port,
            database=unquote((parsed.path or "/postgres").lstrip("/")) or "postgres",
            ssl_context=ssl_ctx,
            timeout=10,
        )
        conn.autocommit = False
        return conn

    def status_report(self) -> Dict[str, Any]:
        """Verify live DB connectivity without raising exceptions or exposing secrets."""
        try:
            with self.read() as tx:
                tx.fetchone("SELECT 1 AS ok")
            return {
                "dialect": "postgresql" if self.dialect == "postgres" else "sqlite",
                "connected": True,
                "persistent": not self.is_ephemeral,
                "ephemeral": self.is_ephemeral,
                "source_env_var": self.source_env_var or ("sqlite_path" if self.dialect == "sqlite" else None),
                "error": None if not self.is_ephemeral else "DATABASE_URL is missing; Vercel serverless uses ephemeral /tmp/intentlock.db.",
            }
        except Exception as exc:
            return {
                "dialect": "postgresql" if self.dialect == "postgres" else "sqlite",
                "connected": False,
                "persistent": False,
                "ephemeral": self.is_ephemeral,
                "source_env_var": self.source_env_var or None,
                "error": f"{type(exc).__name__}: {exc}",
            }

    def _connect(self) -> Any:
        if self.dialect == "postgres":
            return self._connect_postgres()
        return self._connect_sqlite()

    @contextmanager
    def transaction(self) -> Iterator[TransactionHandle]:
        """Execute statements inside an atomic ACID transaction with full rollback on error."""
        with self._lock:
            conn = self._connect()
            tx = TransactionHandle(conn, self.dialect)
            try:
                if self.dialect == "sqlite":
                    conn.execute("BEGIN IMMEDIATE")
                yield tx
                conn.commit()
            except Exception:
                try:
                    conn.rollback()
                except Exception:
                    pass
                raise
            finally:
                conn.close()

    @contextmanager
    def read(self) -> Iterator[TransactionHandle]:
        """Lightweight read-only connection context."""
        conn = self._connect()
        try:
            yield TransactionHandle(conn, self.dialect)
        finally:
            conn.close()

    def ensure_initialized(self) -> None:
        if self._initialized:
            return
        with self._lock:
            if self._initialized:
                return
            from app.db.schema import apply_schema

            with self.transaction() as tx:
                apply_schema(tx, self.dialect)
            self._initialized = True


_singleton_lock = threading.Lock()
_db_instance: Optional[DatabaseManager] = None


def get_db(force_reinit: bool = False) -> DatabaseManager:
    """Return process-wide DatabaseManager singleton, initializing schema idempotently."""
    global _db_instance
    with _singleton_lock:
        env_url, env_var = resolve_database_config()
        env_sqlite = os.getenv("INTENTLOCK_DB_PATH", "").strip()
        if (
            _db_instance is None
            or force_reinit
            or (env_url != _db_instance.database_url and (env_url or not force_reinit))
            or (env_sqlite and env_sqlite != _db_instance.sqlite_path)
        ):
            _db_instance = DatabaseManager(
                database_url=env_url if env_url else "",
                sqlite_path=env_sqlite or settings.sqlite_path,
                source_env_var=env_var,
            )
        _db_instance.ensure_initialized()
        return _db_instance
