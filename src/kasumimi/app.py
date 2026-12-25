"""Точка сборки приложения Kasumimi: QThread зрения, системный трей, таймер и UI."""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import date
from pathlib import Path

from PyQt6.QtCore import QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QIcon
from PyQt6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from kasumimi import __version__
from kasumimi.config import ASSETS_DIR, DEFAULT_DB_PATH, AppConfig
from kasumimi.core.analytics import AnalyticsService
from kasumimi.core.gamification import GamificationEngine
from kasumimi.core.timer import PomodoroTimer
from kasumimi.data.database import Database
from kasumimi.ui.hub import KasumimiHub
from kasumimi.ui.overlay import MascotOverlay
from kasumimi.vision.monitor import VisionMonitor, VisionStatus

logger = logging.getLogger("kasumimi")


class VisionWorker(QThread):
    """Фоновый поток компьютерного зрения (не блокирует интерфейс и таймер)."""

    status_ready = pyqtSignal(object)

    def __init__(self, camera_index: int = 0) -> None:
        super().__init__()
        self._monitor = VisionMonitor(camera_index=camera_index)
        self._running = True

    def run(self) -> None:
        status = self._monitor.initialize()
        self.status_ready.emit(status)
        while self._running:
            self.msleep(1000)
            if not self._running:
                break
            status = self._monitor.poll_camera_once()
            self.status_ready.emit(status)
        self._monitor.release()

    def stop(self) -> None:
        self._running = False
        self.wait(2000)


class KasumimiController:
    """Координатор всех трёх слоёв архитектуры Kasumimi."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH) -> None:
        self.db = Database(db_path)
        self.db.recover_unfinished_sessions()
        self.db.seed_demo_week_if_empty()

        self.config = self._load_config()
        self.timer = PomodoroTimer(work_minutes=self.config.work_minutes)
        self.gamification = GamificationEngine(
            stars=max(30, self.db.get_total_stars()),
            equipped_item=self.db.get_setting("equipped_item"),
        )
        self.analytics = AnalyticsService(self.db)
        self._active_session_id: int | None = None

        self.overlay = MascotOverlay(self.config)
        self.hub = KasumimiHub(
            self.config, self.timer, self.gamification, self.analytics, self.db
        )

        self._qt_timer = QTimer()
        self._qt_timer.setInterval(1000)
        self._qt_timer.timeout.connect(self._on_second_tick)

        self._vision_worker: VisionWorker | None = None
        self._tray: QSystemTrayIcon | None = None

        self._wire_signals()
        self._setup_tray()

    def _load_config(self) -> AppConfig:
        cfg = AppConfig()
        saved = self.db.get_all_settings()
        if "palette" in saved:
            cfg.palette = saved["palette"]
        if "overlay_opacity" in saved:
            cfg.overlay_opacity = float(saved["overlay_opacity"])
        if "dnd_enabled" in saved:
            cfg.dnd_enabled = saved["dnd_enabled"] == "1"
        if "camera_enabled" in saved:
            cfg.camera_enabled = saved["camera_enabled"] == "1"
        if "license_key" in saved:
            cfg.license_key = saved["license_key"]
        return cfg

    def _wire_signals(self) -> None:
        self.hub.start_work_clicked.connect(self.start_work)
        self.hub.start_break_clicked.connect(self.start_micro_break)
        self.hub.snooze_clicked.connect(self.snooze_break)
        self.hub.stop_timer_clicked.connect(self.stop_timer)
        self.hub.work_interval_changed.connect(self.set_work_interval)
        self.hub.toggle_overlay_clicked.connect(self.overlay.setVisible)
        self.hub.config_updated.connect(self.overlay.apply_theme)

        self.overlay.start_break_requested.connect(self.start_micro_break)
        self.overlay.snooze_requested.connect(self.snooze_break)
        self.overlay.open_hub_requested.connect(self.show_hub)

    def _setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        icon_path = ASSETS_DIR / "kasumimi_mascot.png"
        icon = QIcon(str(icon_path)) if icon_path.exists() else QIcon()
        tray = QSystemTrayIcon(icon)
        tray.setToolTip(f"Kasumimi v{__version__}")

        menu = QMenu()
        act_hub = QAction("Открыть Kasumimi Hub", menu)
        act_hub.triggered.connect(self.show_hub)
        act_work = QAction("Начать сессию Pomodoro", menu)
        act_work.triggered.connect(self.start_work)
        act_quit = QAction("Выход", menu)
        act_quit.triggered.connect(self.shutdown)
        menu.addAction(act_hub)
        menu.addAction(act_work)
        menu.addSeparator()
        menu.addAction(act_quit)

        tray.setContextMenu(menu)
        tray.show()
        self._tray = tray

    def show_hub(self) -> None:
        self.hub.show()
        self.hub.raise_()
        self.hub.activateWindow()

    def start(self, enable_vision: bool = True) -> None:
        self.overlay.position_bottom_right()
        self.overlay.show()
        self.hub.show()
        self._qt_timer.start()
        if enable_vision and self.config.camera_enabled:
            self._vision_worker = VisionWorker(self.config.camera_index)
            self._vision_worker.status_ready.connect(self._on_vision_status)
            self._vision_worker.start()

    def start_work(self) -> None:
        snap = self.timer.start_work()
        self._active_session_id = self.db.start_session(self.timer.work_minutes)
        self._sync_ui(snap)

    def start_micro_break(self) -> None:
        snap = self.timer.start_micro_break()
        self._sync_ui(snap)

    def snooze_break(self) -> None:
        try:
            snap = self.timer.snooze()
        except RuntimeError:
            return
        self.gamification.penalize_snooze()
        self.db.record_break("snooze", self.timer.snooze_minutes * 60, completed=False, snoozed=True)
        self._sync_ui(snap)

    def stop_timer(self) -> None:
        if self._active_session_id is not None:
            self.db.finish_session(self._active_session_id, status="stopped")
            self._active_session_id = None
        snap = self.timer.stop()
        self._sync_ui(snap)

    def set_work_interval(self, minutes: int) -> None:
        self.timer.set_work_minutes(minutes)
        self.config.work_minutes = minutes
        self._sync_ui(self.timer.snapshot())

    def _on_second_tick(self) -> None:
        events = self.timer.tick(1)
        snap = self.timer.snapshot()
        if "work_completed" in events and self._active_session_id is not None:
            self.db.finish_session(self._active_session_id, status="completed")
            self._active_session_id = None
            self._update_today_metrics(session_inc=1)
        if "micro_break_completed" in events or "long_break_completed" in events:
            _, energy = self.gamification.reward_break_completed()
            self.db.record_break("eye_20_20_20", self.timer.micro_break_seconds, completed=True)
            self.db.record_reward("break_completed", 15, energy)
            self._update_today_metrics(break_inc=1)
        self._sync_ui(snap)

    def _update_today_metrics(self, session_inc: int = 0, break_inc: int = 0) -> None:
        today_str = date.today().isoformat()
        rows = self.db.fetch_daily_metrics(limit=1)
        if rows and rows[-1]["metric_date"] == today_str:
            cur = rows[-1]
            screen = int(cur["screen_minutes"]) + (self.timer.work_minutes if session_inc else 0)
            sess = int(cur["sessions_completed"]) + session_inc
            brk = int(cur["breaks_completed"]) + break_inc
            alerts = int(cur["posture_alerts"])
        else:
            screen = self.timer.work_minutes if session_inc else 0
            sess = session_inc
            brk = break_inc
            alerts = 0
        att = self.analytics.calculate_attention_index(sess, brk, self.timer.snooze_count, alerts)
        self.db.upsert_daily_metrics(today_str, screen, sess, brk, att, alerts)

    def _on_vision_status(self, status: VisionStatus) -> None:
        self.hub.update_vision_status(status)

    def _sync_ui(self, snap) -> None:
        self.hub.refresh_all(snap)
        self.overlay.update_message(f"{snap.state.value} · {snap.formatted_time}")

    def shutdown(self) -> None:
        self._qt_timer.stop()
        if self._vision_worker is not None:
            self._vision_worker.stop()
        self.db.close()
        app = QApplication.instance()
        if app is not None:
            app.quit()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Kasumimi — десктопный ассистент эргономики")
    parser.add_argument(
        "--headless-check",
        action="store_true",
        help="Проверка инициализации без открытия окна",
    )
    parser.add_argument("--no-camera", action="store_true", help="Запуск в таймерном режиме без камеры")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    if args.headless_check:
        db = Database(":memory:")
        db.seed_demo_week_if_empty()
        summary = AnalyticsService(db).get_weekly_summary()
        db.close()
        print(
            f"Kasumimi v{__version__} OK "
            f"(days={summary.days_count}, avg_attention={summary.avg_attention_index})"
        )
        return 0

    app = QApplication(sys.argv)
    app.setApplicationName("Kasumimi")
    app.setApplicationVersion(__version__)
    controller = KasumimiController()
    controller.start(enable_vision=not args.no_camera)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
