"""Kiểm thử đơn vị cho tầng core và smoke test giao diện Tkinter."""

from datetime import datetime, timedelta, timezone
import io
import os
import sys
import time
import tkinter as tk
import unittest
import wave

_APP_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _APP_ROOT not in sys.path:
    sys.path.insert(0, _APP_ROOT)

from core.countdown import CountdownEngine, CountdownState  # noqa: E402
from core.formatting import (  # noqa: E402
    VI_WEEKDAYS,
    format_clock_time,
    format_countdown,
    format_stopwatch,
    format_timezone_label,
    format_vietnamese_date,
    parse_hms,
)
from core.sound import AlarmPlayer, synthesize_chime_wav_bytes  # noqa: E402
from core.stopwatch import StopwatchEngine  # noqa: E402


class FakeClock:
    """Đồng hồ giả lập để kiểm thử logic thời gian ổn định tuyệt đối."""

    def __init__(self, initial: float = 100.0) -> None:
        self.now = initial

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class TestFormatting(unittest.TestCase):
    def test_vietnamese_weekdays_and_date(self) -> None:
        self.assertEqual(len(VI_WEEKDAYS), 7)
        # 2026-12-21 là Thứ Hai -> 2026-12-27 là Chủ Nhật
        expected = [
            "Thứ Hai, 21 tháng 12, 2026",
            "Thứ Ba, 22 tháng 12, 2026",
            "Thứ Tư, 23 tháng 12, 2026",
            "Thứ Năm, 24 tháng 12, 2026",
            "Thứ Sáu, 25 tháng 12, 2026",
            "Thứ Bảy, 26 tháng 12, 2026",
            "Chủ Nhật, 27 tháng 12, 2026",
        ]
        for offset, text in enumerate(expected):
            dt = datetime(2026, 12, 21 + offset, 9, 30, 0)
            self.assertEqual(format_vietnamese_date(dt), text)

    def test_clock_time_24h_and_12h(self) -> None:
        midnight = datetime(2026, 12, 22, 0, 5, 9)
        noon = datetime(2026, 12, 22, 12, 0, 0)
        afternoon = datetime(2026, 12, 22, 15, 45, 59)

        self.assertEqual(format_clock_time(midnight, use_24h=True), ("00:05:09", ""))
        self.assertEqual(format_clock_time(midnight, use_24h=False), ("12:05:09", "AM"))

        self.assertEqual(format_clock_time(noon, use_24h=True), ("12:00:00", ""))
        self.assertEqual(format_clock_time(noon, use_24h=False), ("12:00:00", "PM"))

        self.assertEqual(format_clock_time(afternoon, use_24h=True), ("15:45:59", ""))
        self.assertEqual(format_clock_time(afternoon, use_24h=False), ("03:45:59", "PM"))

    def test_timezone_label(self) -> None:
        vn_tz = timezone(timedelta(hours=7))
        dt_vn = datetime(2026, 12, 22, 10, 0, 0, tzinfo=vn_tz)
        self.assertEqual(format_timezone_label(dt_vn), "UTC+07:00")

        named_tz = timezone(timedelta(hours=-8), name="PST")
        dt_pst = datetime(2026, 12, 22, 10, 0, 0, tzinfo=named_tz)
        self.assertEqual(format_timezone_label(dt_pst), "UTC-08:00 (PST)")

        # Đảm bảo chấp nhận datetime naive
        naive_label = format_timezone_label(datetime(2026, 12, 22, 10, 0, 0))
        self.assertTrue(naive_label.startswith("UTC"))

    def test_format_stopwatch(self) -> None:
        self.assertEqual(format_stopwatch(-1.5), "00:00:00.00")
        self.assertEqual(format_stopwatch(0.0), "00:00:00.00")
        self.assertEqual(format_stopwatch(59.999), "00:00:59.99")
        self.assertEqual(format_stopwatch(3661.25), "01:01:01.25")

    def test_format_countdown(self) -> None:
        self.assertEqual(format_countdown(-2.0), "00:00:00")
        self.assertEqual(format_countdown(0.0), "00:00:00")
        self.assertEqual(format_countdown(0.01), "00:00:01")
        self.assertEqual(format_countdown(1.0), "00:00:01")
        self.assertEqual(format_countdown(1.01), "00:00:02")
        self.assertEqual(format_countdown(3600.0), "01:00:00")

    def test_parse_hms(self) -> None:
        self.assertEqual(parse_hms("", " 5 ", "00"), (0, 5, 0))
        self.assertEqual(parse_hms("99", "59", "59"), (99, 59, 59))
        self.assertEqual(parse_hms("0", "0", "0"), (0, 0, 0))

        for bad in (("-1", "0", "0"), ("100", "0", "0"), ("0", "60", "0"), ("0", "0", "60"), ("abc", "0", "0")):
            with self.assertRaises(ValueError):
                parse_hms(*bad)


class TestStopwatchEngine(unittest.TestCase):
    def test_start_pause_resume_reset(self) -> None:
        clock = FakeClock()
        engine = StopwatchEngine(clock_fn=clock)

        self.assertFalse(engine.is_running)
        self.assertEqual(engine.elapsed_seconds(), 0.0)
        self.assertIsNone(engine.record_lap())

        engine.start()
        self.assertTrue(engine.is_running)
        clock.advance(2.5)
        self.assertAlmostEqual(engine.elapsed_seconds(), 2.5)

        engine.pause()
        self.assertFalse(engine.is_running)
        clock.advance(10.0)
        self.assertAlmostEqual(engine.elapsed_seconds(), 2.5)

        self.assertTrue(engine.toggle())
        clock.advance(1.25)
        self.assertAlmostEqual(engine.elapsed_seconds(), 3.75)

        engine.reset()
        self.assertFalse(engine.is_running)
        self.assertEqual(engine.elapsed_seconds(), 0.0)
        self.assertEqual(engine.laps, ())

    def test_laps_and_fastest_slowest(self) -> None:
        clock = FakeClock()
        engine = StopwatchEngine(clock_fn=clock)
        self.assertEqual(engine.fastest_and_slowest_lap_indices(), (None, None))

        engine.start()
        clock.advance(4.0)
        lap1 = engine.record_lap()
        self.assertIsNotNone(lap1)
        self.assertEqual(engine.fastest_and_slowest_lap_indices(), (None, None))

        clock.advance(1.5)
        lap2 = engine.record_lap()
        clock.advance(6.2)
        lap3 = engine.record_lap()

        assert lap1 is not None and lap2 is not None and lap3 is not None
        self.assertEqual((lap1.index, lap2.index, lap3.index), (1, 2, 3))
        self.assertAlmostEqual(lap1.lap_seconds, 4.0)
        self.assertAlmostEqual(lap2.lap_seconds, 1.5)
        self.assertAlmostEqual(lap2.total_seconds, 5.5)
        self.assertAlmostEqual(lap3.lap_seconds, 6.2)
        self.assertAlmostEqual(lap3.total_seconds, 11.7)
        self.assertEqual(engine.fastest_and_slowest_lap_indices(), (2, 3))


class TestCountdownEngine(unittest.TestCase):
    def test_lifecycle_and_single_finish_tick(self) -> None:
        clock = FakeClock()
        engine = CountdownEngine(clock_fn=clock)

        self.assertFalse(engine.start())
        self.assertEqual(engine.configure(0, 0, 10), 10.0)
        self.assertEqual(engine.state, CountdownState.IDLE)
        self.assertAlmostEqual(engine.progress(), 1.0)

        self.assertTrue(engine.start())
        self.assertEqual(engine.state, CountdownState.RUNNING)
        clock.advance(4.0)
        self.assertAlmostEqual(engine.remaining_seconds(), 6.0)
        self.assertAlmostEqual(engine.progress(), 0.6)
        self.assertFalse(engine.tick())

        engine.pause()
        self.assertEqual(engine.state, CountdownState.PAUSED)
        clock.advance(20.0)
        self.assertAlmostEqual(engine.remaining_seconds(), 6.0)

        # Cộng thêm 14 giây khi tạm dừng -> 20s, total cũng nâng lên >= 20s
        engine.add_seconds(14)
        self.assertAlmostEqual(engine.remaining_seconds(), 20.0)
        self.assertAlmostEqual(engine.total_seconds, 20.0)
        self.assertAlmostEqual(engine.progress(), 1.0)

        self.assertTrue(engine.start())
        clock.advance(19.5)
        self.assertFalse(engine.tick())
        clock.advance(0.6)
        self.assertTrue(engine.tick())
        self.assertEqual(engine.state, CountdownState.FINISHED)
        self.assertEqual(engine.remaining_seconds(), 0.0)
        # Các lần tick tiếp theo trả về False
        self.assertFalse(engine.tick())

        engine.stop_alarm()
        self.assertEqual(engine.state, CountdownState.IDLE)
        self.assertAlmostEqual(engine.remaining_seconds(), 20.0)

    def test_restart_directly_from_finished_and_add_while_running(self) -> None:
        clock = FakeClock()
        engine = CountdownEngine(clock_fn=clock)
        engine.configure(0, 0, 5)
        engine.start()
        engine.add_seconds(10)
        self.assertAlmostEqual(engine.remaining_seconds(), 15.0)
        self.assertLessEqual(engine.progress(), 1.0)

        clock.advance(16.0)
        self.assertTrue(engine.tick())
        self.assertEqual(engine.state, CountdownState.FINISHED)

        # Bắt đầu lại trực tiếp từ FINISHED
        self.assertTrue(engine.start())
        self.assertEqual(engine.state, CountdownState.RUNNING)
        self.assertAlmostEqual(engine.remaining_seconds(), 15.0)


class TestSound(unittest.TestCase):
    def test_wav_bytes_valid(self) -> None:
        data = synthesize_chime_wav_bytes()
        self.assertTrue(data.startswith(b"RIFF"))
        with wave.open(io.BytesIO(data), "rb") as wf:
            self.assertEqual(wf.getnchannels(), 1)
            self.assertEqual(wf.getsampwidth(), 2)
            self.assertEqual(wf.getframerate(), 22050)
            self.assertGreater(wf.getnframes(), 10000)

    def test_alarm_player_start_stop_clean(self) -> None:
        called = []
        player = AlarmPlayer(bell_callback=lambda: called.append(1))
        player._play_once = lambda _path: False  # type: ignore[method-assign]
        player.start()
        time.sleep(0.08)
        self.assertTrue(player.is_playing)
        player.stop()
        self.assertFalse(player.is_playing)
        self.assertGreaterEqual(len(called), 1)


@unittest.skipUnless(os.environ.get("DISPLAY"), "Cần DISPLAY để chạy smoke test GUI")
class TestGuiSmoke(unittest.TestCase):
    def test_app_flow(self) -> None:
        from ui.app import ClockApp

        root = tk.Tk()
        app = ClockApp(root=root)
        try:
            root.update_idletasks()
            root.update()

            # Chuyển qua lại 3 tab và chế độ 12h/24h
            app.clock_tab.set_24h_mode(False)
            app.clock_tab.set_24h_mode(True)

            app.switch_tab("stopwatch")
            root.update()
            app.stopwatch_tab.toggle_start_pause()
            time.sleep(0.06)
            app.stopwatch_tab.record_lap()
            time.sleep(0.06)
            app.stopwatch_tab.record_lap()
            self.assertEqual(len(app.stopwatch_tab.engine.laps), 2)
            app.stopwatch_tab.reset()
            self.assertEqual(len(app.stopwatch_tab.engine.laps), 0)

            # Đếm ngược 1 giây (tắt âm để test nhanh không phát tiếng)
            app.switch_tab("countdown")
            app.countdown_tab._sound_enabled_var.set(False)
            app.countdown_tab._hours_var.set("00")
            app.countdown_tab._minutes_var.set("00")
            app.countdown_tab._seconds_var.set("01")
            app.countdown_tab.toggle_start_pause()
            self.assertTrue(app.countdown_tab.is_running)

            deadline = time.monotonic() + 2.0
            while not app.countdown_tab.is_ringing and time.monotonic() < deadline:
                root.update()
                time.sleep(0.03)

            self.assertTrue(app.countdown_tab.is_ringing)
            self.assertTrue(app.countdown_tab._banner.winfo_ismapped())

            app.countdown_tab.stop_alarm()
            root.update()
            self.assertFalse(app.countdown_tab.is_ringing)
            self.assertFalse(app.countdown_tab._banner.winfo_ismapped())
        finally:
            app.close()


if __name__ == "__main__":
    unittest.main()
