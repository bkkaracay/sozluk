"""Microsoft SQL Server (pyodbc) connection management and query helpers."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterable

import pyodbc
from flask import Flask, current_app, g


class DatabaseConnectionError(RuntimeError):
    """Raised when MSSQL connection cannot be established."""


def get_db() -> Any:
    """Return the active request-scoped database connection."""
    if "db_conn" not in g:
        factory = current_app.extensions.get("db_connection_factory")
        if factory is not None:
            g.db_conn = factory()
        else:
            conn_str = current_app.config["RESOLVED_MSSQL_CONNECTION_STRING"]
            try:
                g.db_conn = pyodbc.connect(conn_str, autocommit=False, timeout=8)
            except pyodbc.Error as exc:
                raise DatabaseConnectionError(
                    f"MSSQL veritabanına bağlanılamadı. Lütfen .env dosyasındaki "
                    f"MSSQL bağlantı ayarlarını ve SQL Server servisini kontrol edin. ({exc})"
                ) from exc
    return g.db_conn


def close_db(_exc: BaseException | None = None) -> None:
    """Close request-scoped database connection at teardown."""
    conn = g.pop("db_conn", None)
    if conn is not None:
        try:
            conn.close()
        except Exception:
            pass


def init_db_app(app: Flask) -> None:
    """Register teardown handler on the Flask app."""
    app.teardown_appcontext(close_db)


def _rows_to_dicts(cursor: Any, rows: Iterable[Any]) -> list[dict[str, Any]]:
    columns = [col[0] for col in (cursor.description or [])]
    return [dict(zip(columns, row)) for row in rows]


def query_all(sql: str, params: Iterable[Any] = ()) -> list[dict[str, Any]]:
    """Execute a SELECT query and return all rows as dictionaries."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute(sql, tuple(params))
    rows = cur.fetchall()
    result = _rows_to_dicts(cur, rows)
    cur.close()
    return result


def query_one(sql: str, params: Iterable[Any] = ()) -> dict[str, Any] | None:
    """Execute a SELECT query and return the first row as a dictionary or None."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute(sql, tuple(params))
    row = cur.fetchone()
    if row is None:
        cur.close()
        return None
    columns = [col[0] for col in (cur.description or [])]
    result = dict(zip(columns, row))
    cur.close()
    return result


def query_scalar(sql: str, params: Iterable[Any] = ()) -> Any:
    """Execute a query and return the first column of the first row."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute(sql, tuple(params))
    row = cur.fetchone()
    cur.close()
    return row[0] if row is not None else None


def execute(sql: str, params: Iterable[Any] = (), *, commit: bool = True) -> int:
    """Execute an INSERT/UPDATE/DELETE statement and return affected row count."""
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute(sql, tuple(params))
        affected = cur.rowcount
        if commit:
            conn.commit()
        return affected
    except Exception:
        if commit:
            conn.rollback()
        raise
    finally:
        cur.close()


def insert_returning_id(
    sql: str, params: Iterable[Any] = (), *, commit: bool = True
) -> int:
    """Execute an INSERT ... OUTPUT INSERTED.<pk> VALUES (...) statement and return the new ID."""
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute(sql, tuple(params))
        row = cur.fetchone()
        if row is None or row[0] is None:
            raise RuntimeError("INSERT işlemi yeni kimlik değeri döndürmedi.")
        new_id = int(row[0])
        if commit:
            conn.commit()
        return new_id
    except Exception:
        if commit:
            conn.rollback()
        raise
    finally:
        cur.close()


@contextmanager
def transaction():
    """Group multiple repository statements (`commit=False`) in a single atomic transaction."""
    conn = get_db()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
