"""
database.py
-----------
SQLite session storage using Python's built-in sqlite3 module.
No external ORM dependencies — works on any Python 3.x version.
"""

import sqlite3
import json
import time
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "visionfocus.db")


def _get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create sessions table if it doesn't exist."""
    with _get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id                INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id        TEXT    UNIQUE NOT NULL,
                start_time        REAL    NOT NULL,
                end_time          REAL    NOT NULL,
                duration_seconds  REAL    DEFAULT 0,
                focus_score       REAL    DEFAULT 0,
                blink_count       INTEGER DEFAULT 0,
                distraction_count INTEGER DEFAULT 0,
                alert_count       INTEGER DEFAULT 0,
                focused_frames    INTEGER DEFAULT 0,
                away_frames       INTEGER DEFAULT 0,
                no_face_frames    INTEGER DEFAULT 0,
                multi_face_frames INTEGER DEFAULT 0,
                total_frames      INTEGER DEFAULT 0,
                focus_timeline    TEXT    DEFAULT '[]',
                alerts_json       TEXT    DEFAULT '[]'
            )
        """)
        conn.commit()


def save_session(stats_dict: dict, alerts: list):
    """Persist a completed session to the database."""
    with _get_conn() as conn:
        conn.execute("""
            INSERT OR REPLACE INTO sessions (
                session_id, start_time, end_time, duration_seconds,
                focus_score, blink_count, distraction_count, alert_count,
                focused_frames, away_frames, no_face_frames, multi_face_frames,
                total_frames, focus_timeline, alerts_json
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            stats_dict["session_id"],
            stats_dict["start_time"],
            time.time(),
            stats_dict["duration_seconds"],
            stats_dict["focus_score"],
            stats_dict["blink_count"],
            stats_dict["distraction_count"],
            stats_dict["alert_count"],
            stats_dict["focused_frames"],
            stats_dict["away_frames"],
            stats_dict["no_face_frames"],
            stats_dict["multi_face_frames"],
            stats_dict["total_frames"],
            json.dumps(stats_dict["focus_timeline"]),
            json.dumps(alerts),
        ))
        conn.commit()


def get_all_sessions() -> list:
    """Return all sessions ordered by most recent first."""
    with _get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM sessions ORDER BY start_time DESC"
        ).fetchall()
    return [_row_to_dict(r) for r in rows]


def get_session(session_id: str) -> dict | None:
    """Return a single session by session_id."""
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM sessions WHERE session_id = ?", (session_id,)
        ).fetchone()
    return _row_to_dict(row) if row else None


def _row_to_dict(row) -> dict:
    d = dict(row)
    d["focus_timeline"] = json.loads(d.get("focus_timeline") or "[]")
    d["alerts"]         = json.loads(d.get("alerts_json")    or "[]")
    d.pop("alerts_json", None)
    return d
