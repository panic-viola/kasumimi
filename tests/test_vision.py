"""Тесты модуля зрения: обработка каждого 3-го кадра и деградация при низкой освещённости."""

from kasumimi.vision.monitor import VisionMode, VisionMonitor


def test_every_third_frame_sampling() -> None:
    monitor = VisionMonitor(frame_stride=3, min_lux=50.0)
    results = [monitor.should_process_next_frame() for _ in range(6)]
    assert results == [False, False, True, False, False, True]


def test_low_light_triggers_graceful_degradation() -> None:
    monitor = VisionMonitor(frame_stride=1, min_lux=50.0)
    # Яркость ~15/255 (~29 люкс) ниже порога 50 люкс
    status = monitor.analyze_luma_sample(mean_luma_0_255=15.0)
    assert status.mode == VisionMode.TIMER_ONLY
    assert "50 люкс" in status.warning_message


def test_poll_without_camera_returns_timer_only() -> None:
    monitor = VisionMonitor()
    status = monitor.poll_camera_once()
    assert status.mode == VisionMode.TIMER_ONLY
    assert status.warning_message
