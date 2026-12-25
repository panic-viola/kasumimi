"""Тесты слоя данных SQLite 3: режим WAL, 5 таблиц, восстановление сессий, экспорт CSV."""

from pathlib import Path

from kasumimi.core.analytics import AnalyticsService
from kasumimi.data.database import Database


def test_wal_mode_and_schema_tables(tmp_path: Path) -> None:
    db_file = tmp_path / "kasumimi_test.db"
    db = Database(db_file)
    try:
        assert db.journal_mode == "wal"
        assert db.list_tables() == {"sessions", "breaks", "daily_metrics", "rewards", "settings"}
    finally:
        db.close()


def test_crash_recovery_of_unfinished_sessions(tmp_path: Path) -> None:
    db_file = tmp_path / "recovery.db"
    db = Database(db_file)
    sid = db.start_session(planned_minutes=25)
    assert sid > 0
    db.close()

    # Имитация повторного запуска после аварийного завершения
    db_reopened = Database(db_file)
    try:
        recovered = db_reopened.recover_unfinished_sessions()
        assert len(recovered) == 1
        assert recovered[0]["id"] == sid
        assert db_reopened.recover_unfinished_sessions() == []
    finally:
        db_reopened.close()


def test_settings_rewards_and_csv_export(tmp_path: Path) -> None:
    db = Database(tmp_path / "analytics.db")
    try:
        db.set_setting("palette", "kasumi_light")
        assert db.get_setting("palette") == "kasumi_light"

        db.record_reward("break_completed", 15, 95)
        db.record_reward("break_completed", 15, 100)
        assert db.get_total_stars() == 30

        db.upsert_daily_metrics("2026-12-20", 360, 6, 8, 89.5, 1)
        svc = AnalyticsService(db)
        summary = svc.get_weekly_summary(7)
        assert summary.days_count == 1
        assert summary.total_sessions == 6
        assert summary.avg_attention_index == 89.5

        csv_path = svc.export_csv(tmp_path / "report.csv")
        assert csv_path.exists()
        content = csv_path.read_text(encoding="utf-8-sig")
        assert "metric_date;screen_minutes;sessions_completed" in content
        assert "2026-12-20;360;6;8;89.5;1" in content
    finally:
        db.close()
