"""Локальная БД SQLite 3 (WAL): sessions, breaks, daily_metrics, rewards, settings."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    planned_minutes INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'active'
);

CREATE TABLE IF NOT EXISTS breaks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER,
    break_type TEXT NOT NULL,
    started_at TEXT NOT NULL,
    duration_seconds INTEGER NOT NULL,
    completed INTEGER NOT NULL DEFAULT 1,
    snoozed INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (session_id) REFERENCES sessions(id)
);

CREATE TABLE IF NOT EXISTS daily_metrics (
    metric_date TEXT PRIMARY KEY,
    screen_minutes INTEGER NOT NULL DEFAULT 0,
    sessions_completed INTEGER NOT NULL DEFAULT 0,
    breaks_completed INTEGER NOT NULL DEFAULT 0,
    attention_index REAL NOT NULL DEFAULT 80.0,
    posture_alerts INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS rewards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    event_type TEXT NOT NULL,
    stars_delta INTEGER NOT NULL,
    energy_after INTEGER NOT NULL,
    item_id TEXT
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


class Database:
    """Потокобезопасный локальный слой доступа к SQLite 3 в режиме WAL."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        if str(db_path) != ":memory:":
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._configure_pragmas()
        self._init_schema()

    def _configure_pragmas(self) -> None:
        self._conn.execute("PRAGMA foreign_keys = ON;")
        self._conn.execute("PRAGMA synchronous = NORMAL;")
        if str(self.db_path) != ":memory:":
            self._conn.execute("PRAGMA journal_mode = WAL;")

    def _init_schema(self) -> None:
        with self._conn:
            self._conn.executescript(SCHEMA_SQL)

    @property
    def journal_mode(self) -> str:
        row = self._conn.execute("PRAGMA journal_mode;").fetchone()
        return str(row[0]).lower() if row else ""

    def list_tables(self) -> set[str]:
        rows = self._conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';"
        ).fetchall()
        return {str(r["name"]) for r in rows}

    # --- sessions ---
    def start_session(self, planned_minutes: int) -> int:
        now = datetime.now().isoformat(timespec="seconds")
        with self._conn:
            cur = self._conn.execute(
                "INSERT INTO sessions (started_at, planned_minutes, status) VALUES (?, ?, 'active')",
                (now, planned_minutes),
            )
            return int(cur.lastrowid)

    def finish_session(self, session_id: int, status: str = "completed") -> None:
        now = datetime.now().isoformat(timespec="seconds")
        with self._conn:
            self._conn.execute(
                "UPDATE sessions SET ended_at = ?, status = ? WHERE id = ?",
                (now, status, session_id),
            )

    def recover_unfinished_sessions(self) -> list[dict[str, Any]]:
        """Восстановление незавершённых сессий после аварийного закрытия."""
        rows = self._conn.execute(
            "SELECT id, started_at, planned_minutes, status FROM sessions WHERE status = 'active'"
        ).fetchall()
        recovered = [dict(r) for r in rows]
        if recovered:
            now = datetime.now().isoformat(timespec="seconds")
            with self._conn:
                self._conn.execute(
                    "UPDATE sessions SET ended_at = ?, status = 'recovered' WHERE status = 'active'",
                    (now,),
                )
        return recovered

    # --- breaks ---
    def record_break(
        self,
        break_type: str,
        duration_seconds: int,
        completed: bool = True,
        snoozed: bool = False,
        session_id: int | None = None,
    ) -> int:
        now = datetime.now().isoformat(timespec="seconds")
        with self._conn:
            cur = self._conn.execute(
                """
                INSERT INTO breaks (session_id, break_type, started_at, duration_seconds, completed, snoozed)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (session_id, break_type, now, duration_seconds, int(completed), int(snoozed)),
            )
            return int(cur.lastrowid)

    # --- daily_metrics ---
    def upsert_daily_metrics(
        self,
        metric_date: str,
        screen_minutes: int,
        sessions_completed: int,
        breaks_completed: int,
        attention_index: float,
        posture_alerts: int = 0,
    ) -> None:
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO daily_metrics (
                    metric_date, screen_minutes, sessions_completed,
                    breaks_completed, attention_index, posture_alerts
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(metric_date) DO UPDATE SET
                    screen_minutes = excluded.screen_minutes,
                    sessions_completed = excluded.sessions_completed,
                    breaks_completed = excluded.breaks_completed,
                    attention_index = excluded.attention_index,
                    posture_alerts = excluded.posture_alerts
                """,
                (
                    metric_date,
                    screen_minutes,
                    sessions_completed,
                    breaks_completed,
                    attention_index,
                    posture_alerts,
                ),
            )

    def fetch_daily_metrics(self, limit: int = 7) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            """
            SELECT metric_date, screen_minutes, sessions_completed,
                   breaks_completed, attention_index, posture_alerts
            FROM daily_metrics
            ORDER BY metric_date DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in reversed(rows)]

    def seed_demo_week_if_empty(self) -> None:
        """Наполнение демонстрационной недельной статистикой при первом запуске."""
        count = self._conn.execute("SELECT COUNT(*) FROM daily_metrics").fetchone()[0]
        if count > 0:
            return
        today = date.today()
        demo = [
            (390, 6, 8, 84.5, 2),
            (420, 7, 9, 87.0, 1),
            (360, 5, 6, 81.0, 3),
            (450, 8, 10, 90.2, 1),
            (410, 7, 8, 88.5, 2),
            (300, 5, 7, 86.0, 1),
            (240, 4, 6, 91.0, 0),
        ]
        for offset, (screen, sess, brk, att, alerts) in enumerate(demo):
            d = (today - timedelta(days=len(demo) - 1 - offset)).isoformat()
            self.upsert_daily_metrics(d, screen, sess, brk, att, alerts)

    # --- rewards ---
    def record_reward(
        self,
        event_type: str,
        stars_delta: int,
        energy_after: int,
        item_id: str | None = None,
    ) -> int:
        now = datetime.now().isoformat(timespec="seconds")
        with self._conn:
            cur = self._conn.execute(
                """
                INSERT INTO rewards (created_at, event_type, stars_delta, energy_after, item_id)
                VALUES (?, ?, ?, ?, ?)
                """,
                (now, event_type, stars_delta, energy_after, item_id),
            )
            return int(cur.lastrowid)

    def get_total_stars(self) -> int:
        row = self._conn.execute("SELECT COALESCE(SUM(stars_delta), 0) FROM rewards").fetchone()
        return int(row[0]) if row else 0

    # --- settings ---
    def set_setting(self, key: str, value: str) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (key, value, now),
            )

    def get_setting(self, key: str, default: str | None = None) -> str | None:
        row = self._conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return str(row["value"]) if row else default

    def get_all_settings(self) -> dict[str, str]:
        rows = self._conn.execute("SELECT key, value FROM settings").fetchall()
        return {str(r["key"]): str(r["value"]) for r in rows}

    def close(self) -> None:
        self._conn.close()
