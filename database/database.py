"""SQLite access layer for analysis history.

Each browser gets a private owner token stored in a signed session cookie.
Every query can be filtered by that token so visitors on a shared deployment
only see their own analyses.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("RESUME_ANALYZER_DB") or (BASE_DIR / "database" / "resume_analyzer.db"))

_SELECT_COLUMNS = (
    "id, original_filename, stored_filename, file_type, resume_score, job_match, created_at, analysis_json, owner_token"
)


def _resolve_path(db_path: str | Path | None = None) -> Path:
    return Path(db_path) if db_path else DB_PATH


@contextmanager
def _connection(db_path: str | Path | None = None) -> Iterator[sqlite3.Connection]:
    path = _resolve_path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db(db_path: str | Path | None = None) -> None:
    """Create the analyses table and index if they do not exist."""
    with _connection(db_path) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS analyses (
                id TEXT PRIMARY KEY,
                original_filename TEXT NOT NULL,
                stored_filename TEXT NOT NULL,
                file_type TEXT NOT NULL,
                resume_score INTEGER NOT NULL,
                job_match INTEGER,
                created_at TEXT NOT NULL,
                analysis_json TEXT NOT NULL,
                owner_token TEXT NOT NULL DEFAULT ''
            )
            """
        )
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(analyses)").fetchall()}
        if "owner_token" not in columns:
            connection.execute("ALTER TABLE analyses ADD COLUMN owner_token TEXT NOT NULL DEFAULT ''")
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_analyses_created_at ON analyses (created_at DESC)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_analyses_owner ON analyses (owner_token, created_at DESC)"
        )


def insert_analysis(record: dict, db_path: str | Path | None = None) -> None:
    with _connection(db_path) as connection:
        connection.execute(
            """
            INSERT INTO analyses (
                id, original_filename, stored_filename, file_type,
                resume_score, job_match, created_at, analysis_json, owner_token
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record["id"],
                record["original_filename"],
                record["stored_filename"],
                record["file_type"],
                int(record["resume_score"]),
                record.get("job_match"),
                record["created_at"],
                record["analysis_json"],
                record.get("owner_token") or "",
            ),
        )


def get_analysis(
    analysis_id: str,
    owner_token: str | None = None,
    db_path: str | Path | None = None,
) -> dict | None:
    query = f"SELECT {_SELECT_COLUMNS} FROM analyses WHERE id = ?"
    params: list = [analysis_id]
    if owner_token is not None:
        query += " AND owner_token = ?"
        params.append(owner_token)
    with _connection(db_path) as connection:
        row = connection.execute(query, params).fetchone()
    return dict(row) if row else None


def update_analysis_result(
    analysis_id: str,
    analysis_json: str,
    resume_score: int,
    job_match: int | None,
    owner_token: str | None = None,
    db_path: str | Path | None = None,
) -> bool:
    query = """
        UPDATE analyses
        SET analysis_json = ?, resume_score = ?, job_match = ?
        WHERE id = ?
    """
    params: list = [analysis_json, int(resume_score), job_match, analysis_id]
    if owner_token is not None:
        query += " AND owner_token = ?"
        params.append(owner_token)
    with _connection(db_path) as connection:
        cursor = connection.execute(query, params)
        return cursor.rowcount > 0


def list_analyses(
    limit: int = 50,
    owner_token: str | None = None,
    db_path: str | Path | None = None,
) -> list[dict]:
    limit = max(1, min(int(limit), 100))
    query = f"SELECT {_SELECT_COLUMNS} FROM analyses"
    params: list = []
    if owner_token is not None:
        query += " WHERE owner_token = ?"
        params.append(owner_token)
    query += " ORDER BY created_at DESC, rowid DESC LIMIT ?"
    params.append(limit)
    with _connection(db_path) as connection:
        rows = connection.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def delete_analysis(
    analysis_id: str,
    owner_token: str | None = None,
    db_path: str | Path | None = None,
) -> dict | None:
    row = get_analysis(analysis_id, owner_token=owner_token, db_path=db_path)
    if not row:
        return None
    with _connection(db_path) as connection:
        connection.execute("DELETE FROM analyses WHERE id = ?", (analysis_id,))
    return row


def delete_all_analyses(
    owner_token: str | None = None,
    db_path: str | Path | None = None,
) -> list[dict]:
    query = f"SELECT {_SELECT_COLUMNS} FROM analyses"
    params: list = []
    if owner_token is not None:
        query += " WHERE owner_token = ?"
        params.append(owner_token)
    with _connection(db_path) as connection:
        rows = connection.execute(query, params).fetchall()
        if owner_token is None:
            connection.execute("DELETE FROM analyses")
        else:
            connection.execute("DELETE FROM analyses WHERE owner_token = ?", (owner_token,))
    return [dict(row) for row in rows]


def claim_legacy_analyses(owner_token: str, db_path: str | Path | None = None) -> int:
    """Give analyses saved before owner tokens existed to the first browser that asks."""
    if not owner_token:
        return 0
    with _connection(db_path) as connection:
        cursor = connection.execute(
            "UPDATE analyses SET owner_token = ? WHERE owner_token = ''", (owner_token,)
        )
        return cursor.rowcount


def count_analyses(db_path: str | Path | None = None) -> int:
    with _connection(db_path) as connection:
        row = connection.execute("SELECT COUNT(*) AS total FROM analyses").fetchone()
    return int(row["total"]) if row else 0


def summarize_history(rows: list[dict]) -> dict:
    """Return small dashboard statistics for saved analyses using Pandas."""
    if not rows:
        return {"count": 0, "average_score": 0, "best_score": 0, "average_match": None, "matched_count": 0}

    import pandas as pd

    frame = pd.DataFrame(
        {
            "resume_score": [row.get("resume_score") for row in rows],
            "job_match": [row.get("job_match") for row in rows],
        }
    )
    scores = pd.to_numeric(frame["resume_score"], errors="coerce")
    matches = pd.to_numeric(frame["job_match"], errors="coerce").dropna()
    return {
        "count": int(scores.count()),
        "average_score": int(round(float(scores.mean()))) if scores.count() else 0,
        "best_score": int(scores.max()) if scores.count() else 0,
        "average_match": int(round(float(matches.mean()))) if len(matches) else None,
        "matched_count": int(len(matches)),
    }
