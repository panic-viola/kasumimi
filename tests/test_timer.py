"""Тесты граничных значений и переходов состояний таймера Pomodoro и правила 20-20-20."""

import pytest

from kasumimi.core.timer import PomodoroTimer, TimerState


def test_boundary_work_intervals() -> None:
    t25 = PomodoroTimer(work_minutes=25)
    assert t25.total_seconds == 25 * 60

    t50 = PomodoroTimer(work_minutes=50)
    assert t50.total_seconds == 50 * 60

    with pytest.raises(ValueError):
        PomodoroTimer(work_minutes=24)

    with pytest.raises(ValueError):
        PomodoroTimer(work_minutes=51)


def test_work_triggers_eye_rule_and_micro_break() -> None:
    timer = PomodoroTimer(work_minutes=25, micro_break_seconds=20)
    timer.start_work()
    assert timer.state == TimerState.WORK

    events_20m = timer.tick(20 * 60)
    assert "eye_rule_20_20_20" in events_20m
    assert timer.snapshot().eye_break_due is True

    events_end = timer.tick(5 * 60)
    assert "work_completed" in events_end
    assert "micro_break_started" in events_end
    assert timer.state == TimerState.MICRO_BREAK
    assert timer.completed_sessions == 1


def test_snooze_transition_and_expiration() -> None:
    timer = PomodoroTimer(work_minutes=25, snooze_minutes=5)
    timer.start_work()
    snap = timer.snooze()
    assert snap.state == TimerState.SNOOZED
    assert snap.remaining_seconds == 5 * 60
    assert snap.snooze_count == 1

    events = timer.tick(5 * 60)
    assert "snooze_expired" in events
    assert timer.state == TimerState.MICRO_BREAK


def test_long_break_after_four_sessions() -> None:
    timer = PomodoroTimer(work_minutes=25, micro_break_seconds=20, sessions_before_long_break=4)
    timer.start_work()
    for _ in range(3):
        timer.tick(25 * 60)
        assert timer.state == TimerState.MICRO_BREAK
        timer.tick(20)
        assert timer.state == TimerState.WORK

    events = timer.tick(25 * 60)
    assert "long_break_started" in events
    assert timer.state == TimerState.LONG_BREAK
    assert timer.completed_sessions == 4
