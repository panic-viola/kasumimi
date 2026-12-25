"""Сервис аналитики: расчёт индекса внимания, недельная сводка и экспорт CSV."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from kasumimi.data.database import Database


@dataclass(frozen=True)
class WeeklySummary:
    days_count: int
    total_screen_minutes: int
    total_sessions: int
    total_breaks: int
    avg_attention_index: float


class AnalyticsService:
    """Агрегация дневных метрик и экспорт отчётов в CSV (сценарий юзабилити №3)."""

    def __init__(self, db: Database) -> None:
        self._db = db

    @staticmethod
    def calculate_attention_index(
        completed_sessions: int,
        completed_breaks: int,
        snooze_count: int,
        posture_alerts: int = 0,
    ) -> float:
        """Расчёт индекса внимания в диапазоне 0..100."""
        base = 70.0 + min(20.0, completed_sessions * 4.0) + min(10.0, completed_breaks * 2.5)
        penalty = snooze_count * 4.5 + posture_alerts * 2.0
        return round(max(0.0, min(100.0, base - penalty)), 1)

    def get_weekly_summary(self, limit_days: int = 7) -> WeeklySummary:
        rows = self._db.fetch_daily_metrics(limit=limit_days)
        if not rows:
            return WeeklySummary(0, 0, 0, 0, 0.0)
        total_screen = sum(int(r["screen_minutes"]) for r in rows)
        total_sessions = sum(int(r["sessions_completed"]) for r in rows)
        total_breaks = sum(int(r["breaks_completed"]) for r in rows)
        avg_att = round(sum(float(r["attention_index"]) for r in rows) / len(rows), 1)
        return WeeklySummary(
            days_count=len(rows),
            total_screen_minutes=total_screen,
            total_sessions=total_sessions,
            total_breaks=total_breaks,
            avg_attention_index=avg_att,
        )

    def export_csv(self, output_path: Path, limit_days: int = 30) -> Path:
        """Экспорт статистики за период в CSV с UTF-8 BOM (корректное открытие в Excel)."""
        rows = self._db.fetch_daily_metrics(limit=limit_days)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        fieldnames = [
            "metric_date",
            "screen_minutes",
            "sessions_completed",
            "breaks_completed",
            "attention_index",
            "posture_alerts",
        ]
        with output_path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
            writer.writeheader()
            for row in rows:
                writer.writerow({k: row[k] for k in fieldnames})
        return output_path
