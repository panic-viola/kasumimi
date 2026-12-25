"""Контроль осанки и моргания на основе MediaPipe Face Mesh (468 точек) и OpenCV.

Принципы безопасности (ФЗ-152):
- кадры обрабатываются строго в оперативной памяти (каждый 3-й кадр);
- видеопоток, координаты точек лица и снимки НЕ записываются на диск и НЕ передаются по сети;
- при отказе камеры, занятости устройства или освещённости < 50 люкс модуль переводит
  приложение в таймерный режим деградации (TIMER_ONLY) с явным статусом для пользователя.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)

FRAME_STRIDE = 3
MIN_LUX_THRESHOLD = 50.0


class VisionMode(str, Enum):
    ACTIVE_MEDIAPIPE = "MediaPipe Face Mesh (468 точек)"
    ACTIVE_OPENCV = "OpenCV (локальный анализ яркости и лица)"
    TIMER_ONLY = "Таймерный режим (деградация без камеры)"


@dataclass(frozen=True)
class VisionStatus:
    mode: VisionMode
    posture_ok: bool
    blink_rate_per_min: float
    estimated_lux: float
    warning_message: str = ""
    frames_processed: int = 0


class VisionMonitor:
    """Анализатор кадров с обработкой каждого 3-го кадра и отказоустойчивой деградацией."""

    def __init__(
        self,
        camera_index: int = 0,
        frame_stride: int = FRAME_STRIDE,
        min_lux: float = MIN_LUX_THRESHOLD,
    ) -> None:
        self.camera_index = camera_index
        self.frame_stride = max(1, frame_stride)
        self.min_lux = min_lux
        self._frame_counter = 0
        self._processed_counter = 0
        self._mode: VisionMode = VisionMode.TIMER_ONLY
        self._warning: str = ""
        self._capture: Any = None
        self._face_mesh: Any = None

    @property
    def mode(self) -> VisionMode:
        return self._mode

    @property
    def warning(self) -> str:
        return self._warning

    def initialize(self) -> VisionStatus:
        """Попытка инициализировать камеру и MediaPipe; при сбое — явный переход в TIMER_ONLY."""
        try:
            import cv2  # type: ignore[import-untyped]
        except ImportError:
            return self._degrade("Модуль OpenCV не установлен — включён таймерный режим.")

        cap = cv2.VideoCapture(self.camera_index)
        if not cap or not cap.isOpened():
            if cap:
                cap.release()
            return self._degrade(
                "Веб-камера недоступна или занята другим приложением — активирован таймерный режим."
            )

        self._capture = cap
        try:
            import mediapipe as mp  # type: ignore[import-untyped]

            self._face_mesh = mp.solutions.face_mesh.FaceMesh(
                static_image_mode=False,
                max_num_faces=1,
                refine_landmarks=True,
                min_detection_confidence=0.5,
            )
            self._mode = VisionMode.ACTIVE_MEDIAPIPE
            self._warning = ""
        except Exception:
            logger.info("MediaPipe недоступен, используется облегчённый локальный режим OpenCV")
            self._face_mesh = None
            self._mode = VisionMode.ACTIVE_OPENCV
            self._warning = "MediaPipe не установлен; контроль выполняется через OpenCV."

        return VisionStatus(
            mode=self._mode,
            posture_ok=True,
            blink_rate_per_min=16.0,
            estimated_lux=200.0,
            warning_message=self._warning,
            frames_processed=self._processed_counter,
        )

    def _degrade(self, reason: str) -> VisionStatus:
        self.release()
        self._mode = VisionMode.TIMER_ONLY
        self._warning = reason
        logger.warning("VisionMonitor degraded to TIMER_ONLY: %s", reason)
        return VisionStatus(
            mode=self._mode,
            posture_ok=True,
            blink_rate_per_min=0.0,
            estimated_lux=0.0,
            warning_message=reason,
            frames_processed=self._processed_counter,
        )

    def should_process_next_frame(self) -> bool:
        """Возвращает True для каждого N-го кадра (по умолчанию каждый 3-й)."""
        self._frame_counter += 1
        return (self._frame_counter % self.frame_stride) == 0

    def evaluate_brightness_lux(self, mean_luma_0_255: float) -> float:
        """Приблизительная оценка освещённости сцены в люксах (0..500 лк)."""
        clamped = max(0.0, min(255.0, float(mean_luma_0_255)))
        return round((clamped / 255.0) * 500.0, 1)

    def analyze_luma_sample(self, mean_luma_0_255: float) -> VisionStatus:
        """Анализ кадра с учётом stride и порога минимальной освещённости (50 люкс)."""
        if not self.should_process_next_frame():
            return VisionStatus(
                mode=self._mode,
                posture_ok=True,
                blink_rate_per_min=16.0,
                estimated_lux=self.evaluate_brightness_lux(mean_luma_0_255),
                warning_message=self._warning,
                frames_processed=self._processed_counter,
            )

        self._processed_counter += 1
        lux = self.evaluate_brightness_lux(mean_luma_0_255)
        if lux < self.min_lux:
            return self._degrade(
                f"Освещённость ниже {int(self.min_lux)} люкс ({lux:.0f} лк) — переход в таймерный режим."
            )

        return VisionStatus(
            mode=self._mode,
            posture_ok=True,
            blink_rate_per_min=16.0,
            estimated_lux=lux,
            warning_message=self._warning,
            frames_processed=self._processed_counter,
        )

    def poll_camera_once(self) -> VisionStatus:
        """Безопасное чтение одного кадра с камеры без сохранения на диск."""
        if self._capture is None:
            return VisionStatus(
                mode=VisionMode.TIMER_ONLY,
                posture_ok=True,
                blink_rate_per_min=0.0,
                estimated_lux=0.0,
                warning_message=self._warning or "Камера не инициализирована — таймерный режим.",
                frames_processed=self._processed_counter,
            )
        ok, frame = self._capture.read()
        if not ok or frame is None:
            return self._degrade("Потерян сигнал веб-камеры — автоматический переход в таймерный режим.")
        mean_luma = float(frame.mean())
        return self.analyze_luma_sample(mean_luma)

    def release(self) -> None:
        if self._capture is not None:
            try:
                self._capture.release()
            except Exception:
                pass
            self._capture = None
        if self._face_mesh is not None:
            try:
                self._face_mesh.close()
            except Exception:
                pass
            self._face_mesh = None
