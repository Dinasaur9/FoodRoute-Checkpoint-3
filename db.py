"""
db.py - Database connection and transaction layer for FoodRoute.

Every SQL statement in the application goes through the three functions in
this module, so these rules apply everywhere:

* Foreign keys are enforced (SQLite turns them off by default).
* User input is NEVER pasted into SQL text. Each statement uses "?"
  placeholders and the values are passed separately in `params`, which
  sqlite3 binds safely. This prevents SQL injection.
* Changes are atomic: a group of statements inside `transaction()` is either
  committed together or rolled back together if any one of them fails.
"""

import sqlite3
from contextlib import contextmanager
from pathlib import Path

# The database file sits next to this source file.
DB_PATH = Path(__file__).with_name("Checkpoint3-dbase.sqlite3")


def connect(path=DB_PATH):
    """Open the FoodRoute database with foreign keys enforced.

    Rows come back as sqlite3.Row, so columns can be read by name
    (row["name"]) as well as by position.
    """
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def query(conn, sql, params=()):
    """Run a SELECT and return (column_names, rows).

    sql    -- the statement, with a "?" wherever a user value goes
    params -- a tuple with one value per "?", in order
    """
    cur = conn.execute(sql, params)
    columns = [d[0] for d in cur.description] if cur.description else []
    return columns, cur.fetchall()


@contextmanager
def transaction(conn):
    """Group INSERT/UPDATE/DELETE statements into one atomic change.

    Usage:
        with transaction(conn):
            conn.execute("INSERT ...", (a, b))
            conn.execute("UPDATE ...", (c,))

    If every statement succeeds, the change is committed. If any statement
    raises (a CHECK, a foreign key, or a trigger's RAISE), everything inside
    the block is rolled back and the error is passed on to the caller.
    """
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def execute(conn, sql, params=()):
    """Run a single INSERT/UPDATE/DELETE in its own transaction.

    Returns the cursor, so callers can read .rowcount (rows changed) or
    .lastrowid (id of a new row).
    """
    with transaction(conn):
        return conn.execute(sql, params)
