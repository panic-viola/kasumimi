"""Плавающий безрамочный оверлей маскота 120×120 px (не перехватывает фокус активных окон)."""

from __future__ import annotations

from PyQt6.QtCore import QPoint, Qt, pyqtSignal
from PyQt6.QtGui import QKeySequence, QMouseEvent, QPixmap, QShortcut
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from kasumimi.config import ASSETS_DIR, AppConfig


class MascotOverlay(QWidget):
    """Неинвазивный оверлей маскота Kasumimi в правом нижнем углу экрана."""

    start_break_requested = pyqtSignal()
    snooze_requested = pyqtSignal()
    open_hub_requested = pyqtSignal()

    def __init__(self, config: AppConfig, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._config = config
        self._drag_offset: QPoint | None = None

        self.setWindowTitle("Kasumimi Overlay")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setWindowOpacity(config.overlay_opacity)

        self._build_ui()
        self.apply_theme()

        # Клавиша Space для быстрой отсрочки перерыва (ТЗ)
        self._snooze_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Space), self)
        self._snooze_shortcut.activated.connect(self.snooze_requested.emit)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        self.bubble = QFrame(self)
        self.bubble.setObjectName("OverlayBubble")
        bubble_layout = QVBoxLayout(self.bubble)
        bubble_layout.setContentsMargins(10, 8, 10, 8)
        bubble_layout.setSpacing(6)

        self.status_label = QLabel("Готова к фокусу · 25:00", self.bubble)
        self.status_label.setWordWrap(True)
        bubble_layout.addWidget(self.status_label)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)

        self.break_btn = QPushButton("Отдых 20с", self.bubble)
        self.break_btn.clicked.connect(self.start_break_requested.emit)
        btn_row.addWidget(self.break_btn)

        self.snooze_btn = QPushButton("Отложить 5м", self.bubble)
        self.snooze_btn.clicked.connect(self.snooze_requested.emit)
        btn_row.addWidget(self.snooze_btn)

        bubble_layout.addLayout(btn_row)
        root.addWidget(self.bubble)

        self.mascot_label = QLabel(self)
        self.mascot_label.setFixedSize(self._config.overlay_size, self._config.overlay_size)
        self.mascot_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mascot_path = ASSETS_DIR / "kasumimi_mascot.png"
        if mascot_path.exists():
            pix = QPixmap(str(mascot_path)).scaled(
                self._config.overlay_size,
                self._config.overlay_size,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self.mascot_label.setPixmap(pix)
        else:
            self.mascot_label.setText("Kasumimi")

        mascot_row = QHBoxLayout()
        mascot_row.addStretch(1)
        mascot_row.addWidget(self.mascot_label)
        root.addLayout(mascot_row)

        self.adjustSize()

    def apply_theme(self) -> None:
        pal = self._config.current_palette()
        self.setStyleSheet(
            f"""
            QFrame#OverlayBubble {{
                background-color: {pal["surface"]};
                border: 1px solid {pal["border"]};
                border-radius: 12px;
            }}
            QLabel {{
                color: {pal["text"]};
                font-size: 12px;
                font-weight: 500;
            }}
            QPushButton {{
                background-color: {pal["indigo"]};
                color: #FFFFFF;
                border: none;
                border-radius: 8px;
                padding: 5px 8px;
                font-size: 11px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background-color: {pal["accent"]};
                color: #0F172A;
            }}
            """
        )
        self.setWindowOpacity(self._config.overlay_opacity)

    def update_message(self, text: str) -> None:
        self.status_label.setText(text)

    def position_bottom_right(self) -> None:
        screen = self.screen()
        if screen is None:
            return
        geom = screen.availableGeometry()
        x = geom.right() - self.width() - 24
        y = geom.bottom() - self.height() - 24
        self.move(x, y)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        self.open_hub_requested.emit()
        event.accept()
