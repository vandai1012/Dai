"""Bộ máy đếm ngược (Countdown) tách biệt khỏi giao diện."""

from enum import Enum
import time
from typing import Callable, Optional

MAX_COUNTDOWN_SECONDS = 99 * 3600 + 59 * 60 + 59


class CountdownState(Enum):
    """Các trạng thái của bộ đếm ngược."""

    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    FINISHED = "finished"


class CountdownEngine:
    """Bộ đếm ngược chính xác sử dụng đồng hồ đơn điệu."""

    def __init__(self, clock_fn: Callable[[], float] = time.perf_counter) -> None:
        self._clock = clock_fn
        self._state: CountdownState = CountdownState.IDLE
        self._total_seconds: float = 0.0
        self._remaining_at_pause: float = 0.0
        self._end_time: Optional[float] = None

    @property
    def state(self) -> CountdownState:
        return self._state

    @property
    def total_seconds(self) -> float:
        return self._total_seconds

    def configure(self, hours: int, minutes: int, seconds: int) -> float:
        """Đặt thời lượng mới và đưa trạng thái về IDLE."""
        if not (0 <= hours <= 99):
            raise ValueError("Giờ phải nằm trong khoảng từ 0 đến 99.")
        if not (0 <= minutes <= 59):
            raise ValueError("Phút phải nằm trong khoảng từ 0 đến 59.")
        if not (0 <= seconds <= 59):
            raise ValueError("Giây phải nằm trong khoảng từ 0 đến 59.")

        total = float(hours * 3600 + minutes * 60 + seconds)
        self._total_seconds = total
        self._remaining_at_pause = total
        self._end_time = None
        self._state = CountdownState.IDLE
        return total

    def start(self) -> bool:
        """Bắt đầu, tiếp tục hoặc chạy lại bộ đếm ngược."""
        if self._state == CountdownState.RUNNING:
            return True

        if self._state == CountdownState.FINISHED:
            if self._total_seconds <= 0:
                return False
            self._remaining_at_pause = self._total_seconds

        if self._remaining_at_pause <= 0:
            return False

        self._end_time = self._clock() + self._remaining_at_pause
        self._state = CountdownState.RUNNING
        return True

    def pause(self) -> None:
        if self._state != CountdownState.RUNNING or self._end_time is None:
            return
        remaining = self._end_time - self._clock()
        self._end_time = None
        if remaining <= 0:
            self._remaining_at_pause = 0.0
            self._state = CountdownState.FINISHED
        else:
            self._remaining_at_pause = remaining
            self._state = CountdownState.PAUSED

    def reset(self) -> None:
        self._end_time = None
        self._remaining_at_pause = self._total_seconds
        self._state = CountdownState.IDLE

    def stop_alarm(self) -> None:
        if self._state == CountdownState.FINISHED:
            self._end_time = None
            self._remaining_at_pause = self._total_seconds
            self._state = CountdownState.IDLE

    def add_seconds(self, delta: int) -> None:
        """Cộng (hoặc trừ) số giây vào thời gian còn lại."""
        if self._state == CountdownState.RUNNING and self._end_time is not None:
            current = max(0.0, self._end_time - self._clock())
            new_remaining = max(0.0, min(float(MAX_COUNTDOWN_SECONDS), current + delta))
            self._end_time = self._clock() + new_remaining
            self._total_seconds = max(self._total_seconds, new_remaining)
        else:
            new_remaining = max(
                0.0, min(float(MAX_COUNTDOWN_SECONDS), self._remaining_at_pause + delta)
            )
            self._remaining_at_pause = new_remaining
            self._total_seconds = max(self._total_seconds, new_remaining)

    def remaining_seconds(self) -> float:
        if self._state == CountdownState.RUNNING and self._end_time is not None:
            return max(0.0, self._end_time - self._clock())
        if self._state == CountdownState.FINISHED:
            return 0.0
        return max(0.0, self._remaining_at_pause)

    def progress(self) -> float:
        """Tỷ lệ thời gian còn lại trong khoảng [0.0, 1.0]."""
        if self._total_seconds <= 0:
            return 0.0
        ratio = self.remaining_seconds() / self._total_seconds
        return max(0.0, min(1.0, ratio))

    def tick(self) -> bool:
        """Kiểm tra hoàn tất. Trả về True đúng 1 lần khi chuyển sang FINISHED."""
        if self._state != CountdownState.RUNNING or self._end_time is None:
            return False
        if self._clock() >= self._end_time:
            self._end_time = None
            self._remaining_at_pause = 0.0
            self._state = CountdownState.FINISHED
            return True
        return False
