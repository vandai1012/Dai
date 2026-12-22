"""Tổng hợp và phát âm chuông báo hết giờ đa nền tảng bằng thư viện chuẩn."""

import io
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
from typing import Callable, Optional
import wave

SAMPLE_RATE = 22050
CHIME_FILENAME = "dong_ho_pc_chime.wav"


def synthesize_chime_wav_bytes() -> bytes:
    """Tổng hợp chuỗi chuông 3 nốt tăng dần ấm áp (C6 - E6 - G6) dạng WAV PCM 16-bit."""
    notes = (
        (1046.50, 0.24),  # C6
        (1318.51, 0.24),  # E6
        (1567.98, 0.42),  # G6
    )
    pause_samples = int(SAMPLE_RATE * 0.035)
    fade_in_samples = int(SAMPLE_RATE * 0.012)
    samples: list[int] = []

    for freq, duration in notes:
        count = int(SAMPLE_RATE * duration)
        decay = 4.2 / duration
        for i in range(count):
            t = i / SAMPLE_RATE
            envelope = math.exp(-decay * t)
            if i < fade_in_samples:
                envelope *= i / max(1, fade_in_samples)
            # Fade out cuối nốt để tránh tiếng tách
            tail = count - i
            if tail < fade_in_samples:
                envelope *= tail / max(1, fade_in_samples)
            wave_val = (
                0.68 * math.sin(2.0 * math.pi * freq * t)
                + 0.22 * math.sin(2.0 * math.pi * (freq * 2.0) * t)
                + 0.10 * math.sin(2.0 * math.pi * (freq * 3.0) * t)
            )
            pcm = int(max(-1.0, min(1.0, wave_val * envelope * 0.85)) * 32767)
            samples.append(pcm)
        samples.extend([0] * pause_samples)

    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(SAMPLE_RATE)
        wav_file.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return buffer.getvalue()


def ensure_chime_wav_file() -> str:
    """Đảm bảo file WAV chuông báo tồn tại trong thư mục tạm và trả về đường dẫn."""
    wav_path = os.path.join(tempfile.gettempdir(), CHIME_FILENAME)
    if not os.path.exists(wav_path) or os.path.getsize(wav_path) == 0:
        data = synthesize_chime_wav_bytes()
        with open(wav_path, "wb") as f:
            f.write(data)
    return wav_path


class AlarmPlayer:
    """Phát chuông lặp lại trong luồng nền daemon, có thể dừng tức thì."""

    def __init__(self, bell_callback: Optional[Callable[[], None]] = None) -> None:
        self._bell_callback = bell_callback
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._active_proc: Optional[subprocess.Popen[bytes]] = None

    @property
    def is_playing(self) -> bool:
        with self._lock:
            return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        """Bắt đầu phát chuông báo lặp lại (bỏ qua nếu đang phát)."""
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run_loop,
                name="AlarmPlayerThread",
                daemon=True,
            )
            self._thread.start()

    def stop(self) -> None:
        """Dừng chuông báo an toàn và chờ luồng nền kết thúc ngắn hạn."""
        self._stop_event.set()
        with self._lock:
            proc = self._active_proc
            thread = self._thread
        if proc is not None:
            try:
                proc.terminate()
            except OSError:
                pass
        if sys.platform == "win32":
            try:
                import winsound  # type: ignore

                winsound.PlaySound(None, 0)
            except Exception:
                pass
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=1.0)
        with self._lock:
            if self._thread is thread and (thread is None or not thread.is_alive()):
                self._thread = None

    def _run_loop(self) -> None:
        wav_path: Optional[str] = None
        try:
            wav_path = ensure_chime_wav_file()
        except OSError:
            wav_path = None

        while not self._stop_event.is_set():
            played = self._play_once(wav_path)
            if not played and self._bell_callback is not None:
                try:
                    self._bell_callback()
                except Exception:
                    pass
            if self._stop_event.wait(0.6):
                break

    def _play_once(self, wav_path: Optional[str]) -> bool:
        if sys.platform == "win32":
            return self._play_windows(wav_path)
        if sys.platform == "darwin":
            return self._play_subprocess(["afplay", wav_path]) if wav_path else False
        return self._play_linux(wav_path)

    def _play_windows(self, wav_path: Optional[str]) -> bool:
        try:
            import winsound  # type: ignore

            if wav_path:
                winsound.PlaySound(
                    wav_path,
                    winsound.SND_FILENAME | winsound.SND_NODEFAULT,
                )
                return True
        except Exception:
            pass
        try:
            import winsound  # type: ignore

            for freq, dur in ((1046, 180), (1318, 180), (1568, 280)):
                if self._stop_event.is_set():
                    return True
                winsound.Beep(freq, dur)
            return True
        except Exception:
            pass
        try:
            import winsound  # type: ignore

            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
            return True
        except Exception:
            return False

    def _play_linux(self, wav_path: Optional[str]) -> bool:
        if not wav_path:
            return False
        for player in ("paplay", "pw-play", "aplay"):
            if shutil.which(player):
                if self._play_subprocess([player, wav_path]):
                    return True
        return False

    def _play_subprocess(self, cmd: list[str]) -> bool:
        proc: Optional[subprocess.Popen[bytes]] = None
        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            with self._lock:
                self._active_proc = proc
            while proc.poll() is None:
                if self._stop_event.wait(0.05):
                    proc.terminate()
                    try:
                        proc.wait(timeout=0.3)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                    return True
            return proc.returncode == 0
        except OSError:
            return False
        finally:
            with self._lock:
                if self._active_proc is proc:
                    self._active_proc = None
