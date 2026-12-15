#!/usr/bin/env python3
"""Idempotent Microsoft SQL Server (MSSQL) database initializer.

Creates the target database if it does not exist, then executes db/schema.sql
and db/seed.sql batch-by-batch (splitting on T-SQL `GO` directives) via pyodbc.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import pyodbc  # noqa: E402
from dotenv import load_dotenv  # noqa: E402

from app.config import Config  # noqa: E402

GO_SPLIT_RE = re.compile(r"^\s*GO\s*(?:--.*)?$", re.IGNORECASE | re.MULTILINE)


def split_tsql_batches(sql_text: str) -> list[str]:
    """Split a T-SQL script on standalone `GO` lines."""
    batches = []
    for raw_batch in GO_SPLIT_RE.split(sql_text):
        cleaned = raw_batch.strip()
        if cleaned:
            batches.append(cleaned)
    return batches


def ensure_database_exists(cfg: Config) -> None:
    """Connect to `master` and create the configured MSSQL database if missing."""
    db_name = cfg.MSSQL_DATABASE
    if not re.match(r"^[A-Za-z0-9_]+$", db_name):
        raise ValueError(f"Invalid MSSQL_DATABASE identifier: {db_name!r}")

    master_conn_str = cfg.build_connection_string(database_override="master")
    print(f"[1/3] Checking database '{db_name}' on {cfg.MSSQL_SERVER}...")
    conn = pyodbc.connect(master_conn_str, autocommit=True)
    try:
        cur = conn.cursor()
        cur.execute("SELECT DB_ID(?)", (db_name,))
        row = cur.fetchone()
        if row is None or row[0] is None:
            print(f"      Creating database [{db_name}] with Turkish/Unicode-friendly collation...")
            cur.execute(f"CREATE DATABASE [{db_name}] COLLATE Turkish_CI_AS;")
        else:
            print(f"      Database [{db_name}] already exists.")
    finally:
        conn.close()


def execute_sql_file(conn: pyodbc.Connection, sql_path: Path, step_label: str) -> None:
    """Execute all GO-delimited T-SQL batches in a file."""
    sql_text = sql_path.read_text(encoding="utf-8")
    batches = split_tsql_batches(sql_text)
    print(f"{step_label} Executing {sql_path.name} ({len(batches)} T-SQL batches)...")
    cur = conn.cursor()
    for idx, batch in enumerate(batches, start=1):
        try:
            cur.execute(batch)
            while cur.nextset():
                pass
        except pyodbc.Error as exc:
            print(f"ERROR in {sql_path.name} batch #{idx}:\n{batch[:400]}", file=sys.stderr)
            raise exc
    conn.commit()


def main() -> int:
    parser = argparse.ArgumentParser(description="Initialize MSSQL schema and seed data.")
    parser.add_argument("--schema-only", action="store_true", help="Run schema.sql without seed.sql")
    parser.add_argument("--skip-create-db", action="store_true", help="Skip CREATE DATABASE check on master")
    args = parser.parse_args()

    load_dotenv(ROOT_DIR / ".env")
    cfg = Config.from_env()

    if not args.skip_create_db:
        ensure_database_exists(cfg)

    conn_str = cfg.build_connection_string()
    conn = pyodbc.connect(conn_str, autocommit=False)
    try:
        execute_sql_file(conn, ROOT_DIR / "db" / "schema.sql", "[2/3]")
        if not args.schema_only:
            execute_sql_file(conn, ROOT_DIR / "db" / "seed.sql", "[3/3]")
        print("Database initialization completed successfully.")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
