"""Bộ máy bấm giờ (Stopwatch) tách biệt khỏi giao diện, hỗ trợ ghi mốc vòng (Lap)."""

from dataclasses import dataclass
import time
from typing import Callable, Optional


@dataclass(frozen=True)
class LapRecord:
    """Thông tin một mốc vòng (Lap)."""

    index: int
    lap_seconds: float
    total_seconds: float


class StopwatchEngine:
    """Bộ đếm thời gian tăng dần chính xác dùng đồng hồ đơn điệu."""

    def __init__(self, clock_fn: Callable[[], float] = time.perf_counter) -> None:
        self._clock = clock_fn
        self._is_running: bool = False
        self._start_time: Optional[float] = None
        self._accumulated: float = 0.0
        self._laps: list[LapRecord] = []

    @property
    def is_running(self) -> bool:
        return self._is_running

    @property
    def laps(self) -> tuple[LapRecord, ...]:
        return tuple(self._laps)

    def start(self) -> None:
        if not self._is_running:
            self._start_time = self._clock()
            self._is_running = True

    def pause(self) -> None:
        if self._is_running and self._start_time is not None:
            self._accumulated += max(0.0, self._clock() - self._start_time)
            self._start_time = None
            self._is_running = False

    def toggle(self) -> bool:
        """Bật/tạm dừng bấm giờ và trả về trạng thái chạy mới."""
        if self._is_running:
            self.pause()
        else:
            self.start()
        return self._is_running

    def reset(self) -> None:
        self._is_running = False
        self._start_time = None
        self._accumulated = 0.0
        self._laps.clear()

    def elapsed_seconds(self) -> float:
        if self._is_running and self._start_time is not None:
            return self._accumulated + max(0.0, self._clock() - self._start_time)
        return self._accumulated

    def record_lap(self) -> Optional[LapRecord]:
        """Ghi lại mốc vòng hiện tại. Trả về None nếu chưa bắt đầu (0.00s)."""
        total = self.elapsed_seconds()
        if not self._is_running and total <= 0.0:
            return None
        prev_total = self._laps[-1].total_seconds if self._laps else 0.0
        lap_seconds = max(0.0, total - prev_total)
        record = LapRecord(
            index=len(self._laps) + 1,
            lap_seconds=lap_seconds,
            total_seconds=total,
        )
        self._laps.append(record)
        return record

    def fastest_and_slowest_lap_indices(
        self,
    ) -> tuple[Optional[int], Optional[int]]:
        """Trả về (chỉ_số_nhanh_nhất, chỉ_số_chậm_nhất) dạng 1-based.

        Trả về (None, None) nếu có ít hơn 2 vòng.
        """
        if len(self._laps) < 2:
            return (None, None)
        fastest = min(self._laps, key=lambda rec: (rec.lap_seconds, rec.index))
        slowest = max(self._laps, key=lambda rec: (rec.lap_seconds, -rec.index))
        return (fastest.index, slowest.index)
