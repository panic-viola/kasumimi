"""Главный хаб «Kasumimi Hub» (8 разделов дизайн-системы «Kasumi Indigo & Peach Fuzz»)."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSlider,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from kasumimi.config import ASSETS_DIR, PALETTES, AppConfig
from kasumimi.core.analytics import AnalyticsService
from kasumimi.core.gamification import DEFAULT_CATALOG, GamificationEngine
from kasumimi.core.timer import PomodoroTimer, TimerSnapshot
from kasumimi.data.database import Database
from kasumimi.vision.monitor import VisionStatus

SECTIONS = (
    "1. Главный хаб",
    "2. Оверлей",
    "3. Таймер Pomodoro",
    "4. Комната маскота",
    "5. Гардероб",
    "6. Магазин",
    "7. Аналитика",
    "8. Настройки",
)


class KasumimiHub(QMainWindow):
    """Полноразмерный центр управления ассистентом «Kasumimi Hub»."""

    start_work_clicked = pyqtSignal()
    start_break_clicked = pyqtSignal()
    snooze_clicked = pyqtSignal()
    stop_timer_clicked = pyqtSignal()
    work_interval_changed = pyqtSignal(int)
    toggle_overlay_clicked = pyqtSignal(bool)
    config_updated = pyqtSignal()

    def __init__(
        self,
        config: AppConfig,
        timer: PomodoroTimer,
        gamification: GamificationEngine,
        analytics: AnalyticsService,
        db: Database,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._config = config
        self._timer = timer
        self._gamification = gamification
        self._analytics = analytics
        self._db = db

        self._breathing_step = 0
        self._breathing_timer = QTimer(self)
        self._breathing_timer.setInterval(4000)
        self._breathing_timer.timeout.connect(self._advance_breathing)

        self.setWindowTitle("Kasumimi Hub — Ассистент эргономики и продуктивности")
        self.resize(1040, 680)
        self._build_ui()
        self.apply_theme()
        self.refresh_all(self._timer.snapshot())

    def _build_ui(self) -> None:
        central = QWidget(self)
        self.setCentralWidget(central)
        outer = QHBoxLayout(central)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(16)

        self.nav = QListWidget(central)
        self.nav.setFixedWidth(210)
        self.nav.addItems(SECTIONS)
        self.nav.setCurrentRow(0)
        self.nav.currentRowChanged.connect(self._on_section_changed)
        outer.addWidget(self.nav)

        self.stack = QStackedWidget(central)
        outer.addWidget(self.stack, stretch=1)

        self.stack.addWidget(self._build_dashboard_page())
        self.stack.addWidget(self._build_overlay_page())
        self.stack.addWidget(self._build_pomodoro_page())
        self.stack.addWidget(self._build_room_page())
        self.stack.addWidget(self._build_wardrobe_page())
        self.stack.addWidget(self._build_shop_page())
        self.stack.addWidget(self._build_analytics_page())
        self.stack.addWidget(self._build_settings_page())

    def _card(self, title: str, value: str) -> tuple[QFrame, QLabel]:
        frame = QFrame()
        frame.setObjectName("BentoCard")
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(14, 12, 14, 12)
        t_lbl = QLabel(title)
        t_lbl.setObjectName("CardTitle")
        v_lbl = QLabel(value)
        v_lbl.setObjectName("CardValue")
        lay.addWidget(t_lbl)
        lay.addWidget(v_lbl)
        return frame, v_lbl

    def _build_dashboard_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(14)

        header = QLabel("Главный хаб Kasumimi")
        header.setObjectName("PageHeader")
        lay.addWidget(header)

        grid = QGridLayout()
        grid.setSpacing(12)

        c1, self.dash_state_val = self._card("Текущее состояние", "Ожидание")
        c2, self.dash_stars_val = self._card("Фокус-звёзды", "30 ★")
        c3, self.dash_energy_val = self._card("Энергия маскота", "88 %")
        c4, self.dash_attention_val = self._card("Индекс внимания (7 дн.)", "87.0 / 100")
        grid.addWidget(c1, 0, 0)
        grid.addWidget(c2, 0, 1)
        grid.addWidget(c3, 1, 0)
        grid.addWidget(c4, 1, 1)
        lay.addLayout(grid)

        self.dash_vision_banner = QLabel("Модуль зрения: ожидание инициализации")
        self.dash_vision_banner.setObjectName("StatusBanner")
        self.dash_vision_banner.setWordWrap(True)
        lay.addWidget(self.dash_vision_banner)

        quick = QHBoxLayout()
        btn_focus = QPushButton("Запустить фокус 25 мин")
        btn_focus.clicked.connect(self.start_work_clicked.emit)
        btn_eye = QPushButton("Гимнастика 20-20-20")
        btn_eye.clicked.connect(self.start_break_clicked.emit)
        btn_snooze = QPushButton("Отложить 5 мин")
        btn_snooze.clicked.connect(self.snooze_clicked.emit)
        quick.addWidget(btn_focus)
        quick.addWidget(btn_eye)
        quick.addWidget(btn_snooze)
        lay.addLayout(quick)
        lay.addStretch(1)
        return page

    def _build_overlay_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        header = QLabel("Плавающий оверлей на рабочем столе")
        header.setObjectName("PageHeader")
        lay.addWidget(header)

        info = QLabel(
            "Безрамочный оверлей 120×120 px располагается в правом нижнем углу, "
            "не перехватывает фокус клавиатуры и мыши и поддерживает быструю отсрочку клавишей Space."
        )
        info.setWordWrap(True)
        lay.addWidget(info)

        self.overlay_visible_chk = QCheckBox("Показывать плавающий оверлей поверх окон")
        self.overlay_visible_chk.setChecked(True)
        self.overlay_visible_chk.toggled.connect(self.toggle_overlay_clicked.emit)
        lay.addWidget(self.overlay_visible_chk)

        lay.addStretch(1)
        return page

    def _build_pomodoro_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(14)

        header = QLabel("Таймер глубокого фокуса Pomodoro")
        header.setObjectName("PageHeader")
        lay.addWidget(header)

        self.pomo_time_label = QLabel("25:00")
        self.pomo_time_label.setObjectName("BigTimer")
        self.pomo_time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.pomo_time_label)

        self.pomo_progress = QProgressBar()
        self.pomo_progress.setRange(0, 100)
        lay.addWidget(self.pomo_progress)

        presets = QHBoxLayout()
        b25 = QPushButton("Режим 25 мин (Классика)")
        b25.clicked.connect(lambda: self.work_interval_changed.emit(25))
        b50 = QPushButton("Режим 50 мин (Глубокий фокус)")
        b50.clicked.connect(lambda: self.work_interval_changed.emit(50))
        presets.addWidget(b25)
        presets.addWidget(b50)
        lay.addLayout(presets)

        controls = QHBoxLayout()
        b_start = QPushButton("Старт")
        b_start.clicked.connect(self.start_work_clicked.emit)
        b_break = QPushButton("Микропауза 20с")
        b_break.clicked.connect(self.start_break_clicked.emit)
        b_snooze = QPushButton("Отложить 5 мин")
        b_snooze.clicked.connect(self.snooze_clicked.emit)
        b_stop = QPushButton("Стоп")
        b_stop.clicked.connect(self.stop_timer_clicked.emit)
        for btn in (b_start, b_break, b_snooze, b_stop):
            controls.addWidget(btn)
        lay.addLayout(controls)

        self.lofi_chk = QCheckBox("Включить мягкий Lo-Fi-эмбиент во время сессии")
        lay.addWidget(self.lofi_chk)
        lay.addStretch(1)
        return page

    def _build_room_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(12)

        header = QLabel("Комната маскота и дыхательный тренажёр 4-4-4-4")
        header.setObjectName("PageHeader")
        lay.addWidget(header)

        mascot_preview = QLabel()
        mascot_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        p = ASSETS_DIR / "kasumimi_mascot.png"
        if p.exists():
            mascot_preview.setPixmap(
                QPixmap(str(p)).scaled(
                    180, 180, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
                )
            )
        lay.addWidget(mascot_preview)

        self.breath_label = QLabel(
            "Нажмите «Начать цикл 4-4-4-4», чтобы снять зрительное и нервное напряжение."
        )
        self.breath_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.breath_label.setObjectName("CardValue")
        lay.addWidget(self.breath_label)

        btn = QPushButton("Начать / остановить дыхательный тренажёр 4-4-4-4")
        btn.clicked.connect(self._toggle_breathing)
        lay.addWidget(btn)
        lay.addStretch(1)
        return page

    def _build_wardrobe_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        header = QLabel("Гардероб маскота")
        header.setObjectName("PageHeader")
        lay.addWidget(header)

        self.wardrobe_list = QListWidget()
        lay.addWidget(self.wardrobe_list)

        equip_btn = QPushButton("Надеть выбранный предмет")
        equip_btn.clicked.connect(self._equip_selected)
        lay.addWidget(equip_btn)
        return page

    def _build_shop_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        header = QLabel("Магазин аксессуаров за фокус-звёзды")
        header.setObjectName("PageHeader")
        lay.addWidget(header)

        self.shop_balance_label = QLabel("Баланс: 30 ★")
        lay.addWidget(self.shop_balance_label)

        self.shop_list = QListWidget()
        lay.addWidget(self.shop_list)

        buy_btn = QPushButton("Купить выбранный аксессуар")
        buy_btn.clicked.connect(self._buy_selected)
        lay.addWidget(buy_btn)
        return page

    def _build_analytics_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(10)

        header = QLabel("Недельная аналитика и экспорт CSV")
        header.setObjectName("PageHeader")
        lay.addWidget(header)

        self.analytics_summary_lbl = QLabel("")
        lay.addWidget(self.analytics_summary_lbl)

        self.analytics_table = QTableWidget(0, 6)
        self.analytics_table.setHorizontalHeaderLabels(
            ["Дата", "Экран (мин)", "Сессий", "Перерывов", "Индекс внимания", "Осанка"]
        )
        lay.addWidget(self.analytics_table)

        export_btn = QPushButton("Экспортировать отчёт в CSV")
        export_btn.clicked.connect(self._export_csv_dialog)
        lay.addWidget(export_btn)
        return page

    def _build_settings_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        header = QLabel("Настройки системы и лицензия B2B")
        header.setObjectName("PageHeader")
        lay.addWidget(header)

        form = QFormLayout()

        self.palette_combo = QComboBox()
        for key, pal in PALETTES.items():
            self.palette_combo.addItem(pal["name"], userData=key)
        idx = self.palette_combo.findData(self._config.palette)
        if idx >= 0:
            self.palette_combo.setCurrentIndex(idx)
        form.addRow("Цветовая палитра:", self.palette_combo)

        self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.opacity_slider.setRange(40, 100)
        self.opacity_slider.setValue(int(self._config.overlay_opacity * 100))
        form.addRow("Прозрачность оверлея (%):", self.opacity_slider)

        self.dnd_chk = QCheckBox("Режим «Не беспокоить» (отключать всплывающие подсказки)")
        self.dnd_chk.setChecked(self._config.dnd_enabled)
        form.addRow(self.dnd_chk)

        self.camera_chk = QCheckBox("Локальный контроль осанки и моргания (MediaPipe)")
        self.camera_chk.setChecked(self._config.camera_enabled)
        form.addRow(self.camera_chk)

        self.hotkey_edit = QLineEdit(self._config.hotkey_hub)
        self.hotkey_edit.setReadOnly(True)
        form.addRow("Глобальная горячая клавиша:", self.hotkey_edit)

        self.license_edit = QLineEdit(self._config.license_key)
        self.license_edit.setPlaceholderText("KASUMIMI-B2B-XXXX-XXXX (офлайн/кафедра)")
        form.addRow("Ключ B2B-лицензии:", self.license_edit)

        lay.addLayout(form)

        save_btn = QPushButton("Сохранить настройки")
        save_btn.clicked.connect(self._save_settings)
        lay.addWidget(save_btn)
        lay.addStretch(1)
        return page

    def _on_section_changed(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        if index == 6:
            self._refresh_analytics()

    def _toggle_breathing(self) -> None:
        if self._breathing_timer.isActive():
            self._breathing_timer.stop()
            self.breath_label.setText("Тренажёр остановлен.")
        else:
            self._breathing_step = 0
            self._advance_breathing()
            self._breathing_timer.start()

    def _advance_breathing(self) -> None:
        phases = ("Вдох (4 сек)", "Задержка (4 сек)", "Выдох (4 сек)", "Пауза (4 сек)")
        self.breath_label.setText(f"Дыхание 4-4-4-4 · {phases[self._breathing_step % 4]}")
        self._breathing_step += 1

    def _buy_selected(self) -> None:
        row = self.shop_list.currentRow()
        if row < 0 or row >= len(DEFAULT_CATALOG):
            return
        item = DEFAULT_CATALOG[row]
        try:
            purchased = self._gamification.purchase_item(item.item_id)
            self._db.record_reward(
                "shop_purchase",
                -purchased.price_stars,
                self._gamification.energy,
                purchased.item_id,
            )
            self._refresh_gamification_views()
            QMessageBox.information(
                self,
                "Покупка выполнена",
                f"Предмет «{purchased.title}» добавлен в гардероб.",
            )
        except ValueError as exc:
            QMessageBox.warning(self, "Магазин", str(exc))

    def _equip_selected(self) -> None:
        item = self.wardrobe_list.currentItem()
        if item is None:
            return
        item_id = item.data(Qt.ItemDataRole.UserRole)
        if item_id:
            self._gamification.equip_item(str(item_id))
            self._db.set_setting("equipped_item", str(item_id))
            self._refresh_gamification_views()

    def _export_csv_dialog(self) -> None:
        path_str, _ = QFileDialog.getSaveFileName(
            self,
            "Сохранить отчёт Kasumimi",
            str(Path.home() / "kasumimi_weekly_report.csv"),
            "CSV Files (*.csv)",
        )
        if path_str:
            out = self._analytics.export_csv(Path(path_str))
            QMessageBox.information(self, "Экспорт завершён", f"Отчёт сохранён: {out}")

    def _save_settings(self) -> None:
        self._config.palette = str(self.palette_combo.currentData())
        self._config.overlay_opacity = round(self.opacity_slider.value() / 100.0, 2)
        self._config.dnd_enabled = self.dnd_chk.isChecked()
        self._config.camera_enabled = self.camera_chk.isChecked()
        self._config.license_key = self.license_edit.text().strip()

        self._db.set_setting("palette", self._config.palette)
        self._db.set_setting("overlay_opacity", str(self._config.overlay_opacity))
        self._db.set_setting("dnd_enabled", "1" if self._config.dnd_enabled else "0")
        self._db.set_setting("camera_enabled", "1" if self._config.camera_enabled else "0")
        self._db.set_setting("license_key", self._config.license_key)

        self.apply_theme()
        self.config_updated.emit()

    def apply_theme(self) -> None:
        pal = self._config.current_palette()
        self.setStyleSheet(
            f"""
            QMainWindow, QWidget {{
                background-color: {pal["bg"]};
                color: {pal["text"]};
                font-family: "Inter", "Segoe UI", sans-serif;
                font-size: 13px;
            }}
            QListWidget {{
                background-color: {pal["surface"]};
                border: 1px solid {pal["border"]};
                border-radius: 12px;
                padding: 6px;
            }}
            QListWidget::item {{
                padding: 10px 12px;
                border-radius: 8px;
            }}
            QListWidget::item:selected {{
                background-color: {pal["indigo"]};
                color: #FFFFFF;
                font-weight: 600;
            }}
            QFrame#BentoCard {{
                background-color: {pal["surface"]};
                border: 1px solid {pal["border"]};
                border-radius: 14px;
            }}
            QLabel#PageHeader {{
                font-size: 20px;
                font-weight: 700;
            }}
            QLabel#CardTitle {{
                color: {pal["text_muted"]};
                font-size: 12px;
            }}
            QLabel#CardValue {{
                color: {pal["accent"]};
                font-size: 22px;
                font-weight: 700;
            }}
            QLabel#BigTimer {{
                font-size: 56px;
                font-weight: 700;
                color: {pal["accent"]};
            }}
            QLabel#StatusBanner {{
                background-color: {pal["surface_alt"]};
                border-left: 4px solid {pal["health"]};
                border-radius: 8px;
                padding: 10px 12px;
            }}
            QPushButton {{
                background-color: {pal["indigo"]};
                color: #FFFFFF;
                border: none;
                border-radius: 10px;
                padding: 9px 14px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background-color: {pal["accent"]};
                color: #0F172A;
            }}
            QTableWidget {{
                background-color: {pal["surface"]};
                border: 1px solid {pal["border"]};
                gridline-color: {pal["border"]};
            }}
            """
        )

    def refresh_all(self, snap: TimerSnapshot) -> None:
        self.dash_state_val.setText(f"{snap.state.value} · {snap.formatted_time}")
        self.pomo_time_label.setText(snap.formatted_time)
        self.pomo_progress.setValue(int(snap.progress * 100))
        self._refresh_gamification_views()
        self._refresh_analytics()

    def update_vision_status(self, status: VisionStatus) -> None:
        msg = f"Модуль зрения: {status.mode.value}"
        if status.warning_message:
            msg += f" — {status.warning_message}"
        self.dash_vision_banner.setText(msg)

    def _refresh_gamification_views(self) -> None:
        self.dash_stars_val.setText(f"{self._gamification.stars} ★")
        self.dash_energy_val.setText(f"{self._gamification.energy} %")
        self.shop_balance_label.setText(f"Баланс: {self._gamification.stars} ★")

        self.shop_list.clear()
        for item in DEFAULT_CATALOG:
            owned = " [Куплено]" if item.item_id in self._gamification.owned_items else ""
            self.shop_list.addItem(f"{item.title} ({item.price_stars} ★) — {item.description}{owned}")

        self.wardrobe_list.clear()
        for item in DEFAULT_CATALOG:
            if item.item_id in self._gamification.owned_items:
                mark = " (надето)" if self._gamification.equipped_item == item.item_id else ""
                row = self.wardrobe_list.count()
                self.wardrobe_list.addItem(f"{item.title}{mark}")
                self.wardrobe_list.item(row).setData(Qt.ItemDataRole.UserRole, item.item_id)

    def _refresh_analytics(self) -> None:
        summary = self._analytics.get_weekly_summary(7)
        self.dash_attention_val.setText(f"{summary.avg_attention_index:.1f} / 100")
        self.analytics_summary_lbl.setText(
            f"За {summary.days_count} дн.: экран {summary.total_screen_minutes} мин · "
            f"сессий {summary.total_sessions} · перерывов {summary.total_breaks} · "
            f"средний индекс внимания {summary.avg_attention_index:.1f}"
        )
        rows = self._db.fetch_daily_metrics(limit=7)
        self.analytics_table.setRowCount(len(rows))
        for r_idx, row in enumerate(rows):
            values = [
                str(row["metric_date"]),
                str(row["screen_minutes"]),
                str(row["sessions_completed"]),
                str(row["breaks_completed"]),
                f"{float(row['attention_index']):.1f}",
                str(row["posture_alerts"]),
            ]
            for c_idx, val in enumerate(values):
                self.analytics_table.setItem(r_idx, c_idx, QTableWidgetItem(val))
