"""Конечный автомат таймера Pomodoro (25/50 мин) и правила 20-20-20."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

MIN_WORK_MINUTES = 25
MAX_WORK_MINUTES = 50
DEFAULT_MICRO_BREAK_SECONDS = 20
DEFAULT_SNOOZE_MINUTES = 5
DEFAULT_LONG_BREAK_MINUTES = 15
DEFAULT_EYE_RULE_SECONDS = 20 * 60


class TimerState(str, Enum):
    """Состояния таймера, согласованные с ТЗ (раздел 2.1)."""

    IDLE = "Ожидание"
    WORK = "Работа"
    MICRO_BREAK = "Микропауза"
    LONG_BREAK = "Длинный отдых"
    SNOOZED = "Отложено"


@dataclass(frozen=True)
class TimerSnapshot:
    """Неизменяемый снимок состояния таймера для UI и журналирования."""

    state: TimerState
    remaining_seconds: int
    total_seconds: int
    completed_sessions: int
    eye_break_due: bool
    snooze_count: int

    @property
    def progress(self) -> float:
        if self.total_seconds <= 0:
            return 0.0
        elapsed = self.total_seconds - self.remaining_seconds
        return max(0.0, min(1.0, elapsed / self.total_seconds))

    @property
    def formatted_time(self) -> str:
        minutes, seconds = divmod(max(0, self.remaining_seconds), 60)
        return f"{minutes:02d}:{seconds:02d}"


class PomodoroTimer:
    """Планировщик рабочих сессий Pomodoro и микропауз по правилу 20-20-20."""

    def __init__(
        self,
        work_minutes: int = MIN_WORK_MINUTES,
        micro_break_seconds: int = DEFAULT_MICRO_BREAK_SECONDS,
        long_break_minutes: int = DEFAULT_LONG_BREAK_MINUTES,
        snooze_minutes: int = DEFAULT_SNOOZE_MINUTES,
        sessions_before_long_break: int = 4,
    ) -> None:
        self.work_minutes = self._validate_work_minutes(work_minutes)
        self.micro_break_seconds = max(10, micro_break_seconds)
        self.long_break_minutes = max(5, long_break_minutes)
        self.snooze_minutes = max(1, snooze_minutes)
        self.sessions_before_long_break = max(1, sessions_before_long_break)

        self.state: TimerState = TimerState.IDLE
        self.total_seconds: int = self.work_minutes * 60
        self.remaining_seconds: int = self.total_seconds
        self.completed_sessions: int = 0
        self.snooze_count: int = 0
        self._work_elapsed_since_eye_break: int = 0
        self._eye_break_due: bool = False

    @staticmethod
    def _validate_work_minutes(minutes: int) -> int:
        if minutes < MIN_WORK_MINUTES or minutes > MAX_WORK_MINUTES:
            raise ValueError(
                f"Интервал работы должен быть в пределах {MIN_WORK_MINUTES}–{MAX_WORK_MINUTES} минут, "
                f"получено: {minutes}"
            )
        return minutes

    def set_work_minutes(self, minutes: int) -> None:
        self.work_minutes = self._validate_work_minutes(minutes)
        if self.state == TimerState.IDLE:
            self.total_seconds = self.work_minutes * 60
            self.remaining_seconds = self.total_seconds

    def start_work(self) -> TimerSnapshot:
        """Запуск новой рабочей сессии."""
        self.state = TimerState.WORK
        self.total_seconds = self.work_minutes * 60
        self.remaining_seconds = self.total_seconds
        self._eye_break_due = False
        return self.snapshot()

    def start_micro_break(self) -> TimerSnapshot:
        """Запуск 20-секундной гимнастики для глаз (правило 20-20-20)."""
        self.state = TimerState.MICRO_BREAK
        self.total_seconds = self.micro_break_seconds
        self.remaining_seconds = self.micro_break_seconds
        self._work_elapsed_since_eye_break = 0
        self._eye_break_due = False
        return self.snapshot()

    def start_long_break(self) -> TimerSnapshot:
        """Запуск длинного отдыха после серии сессий."""
        self.state = TimerState.LONG_BREAK
        self.total_seconds = self.long_break_minutes * 60
        self.remaining_seconds = self.total_seconds
        self._work_elapsed_since_eye_break = 0
        self._eye_break_due = False
        return self.snapshot()

    def snooze(self) -> TimerSnapshot:
        """Быстрая отсрочка перерыва на 5 минут (кнопка «Отложить 5 мин» / Space)."""
        if self.state not in (TimerState.WORK, TimerState.MICRO_BREAK, TimerState.LONG_BREAK):
            raise RuntimeError("Отложить перерыв можно только из активного состояния")
        self.state = TimerState.SNOOZED
        self.total_seconds = self.snooze_minutes * 60
        self.remaining_seconds = self.total_seconds
        self.snooze_count += 1
        self._eye_break_due = False
        return self.snapshot()

    def stop(self) -> TimerSnapshot:
        """Остановка таймера и возврат в состояние ожидания."""
        self.state = TimerState.IDLE
        self.total_seconds = self.work_minutes * 60
        self.remaining_seconds = self.total_seconds
        self._eye_break_due = False
        return self.snapshot()

    def tick(self, seconds: int = 1) -> list[str]:
        """Продвинуть таймер на `seconds` секунд. Возвращает список наступивших событий."""
        if seconds <= 0 or self.state == TimerState.IDLE:
            return []

        events: list[str] = []
        self.remaining_seconds = max(0, self.remaining_seconds - seconds)

        if self.state == TimerState.WORK:
            self._work_elapsed_since_eye_break += seconds
            if self._work_elapsed_since_eye_break >= DEFAULT_EYE_RULE_SECONDS:
                self._eye_break_due = True
                events.append("eye_rule_20_20_20")

        if self.remaining_seconds == 0:
            if self.state == TimerState.WORK:
                self.completed_sessions += 1
                events.append("work_completed")
                if self.completed_sessions % self.sessions_before_long_break == 0:
                    self.start_long_break()
                    events.append("long_break_started")
                else:
                    self.start_micro_break()
                    events.append("micro_break_started")
            elif self.state == TimerState.MICRO_BREAK:
                events.append("micro_break_completed")
                self.start_work()
            elif self.state == TimerState.LONG_BREAK:
                events.append("long_break_completed")
                self.stop()
            elif self.state == TimerState.SNOOZED:
                events.append("snooze_expired")
                self.start_micro_break()

        return events

    def snapshot(self) -> TimerSnapshot:
        return TimerSnapshot(
            state=self.state,
            remaining_seconds=self.remaining_seconds,
            total_seconds=self.total_seconds,
            completed_sessions=self.completed_sessions,
            eye_break_due=self._eye_break_due,
            snooze_count=self.snooze_count,
        )
