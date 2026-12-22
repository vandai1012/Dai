"""Các hàm định dạng ngày giờ, bấm giờ, đếm ngược và phân tích dữ liệu nhập."""

from datetime import datetime
import math

VI_WEEKDAYS: tuple[str, ...] = (
    "Thứ Hai",
    "Thứ Ba",
    "Thứ Tư",
    "Thứ Năm",
    "Thứ Sáu",
    "Thứ Bảy",
    "Chủ Nhật",
)


def format_vietnamese_date(dt: datetime) -> str:
    """Định dạng ngày theo tiếng Việt, ví dụ: 'Thứ Ba, 22 tháng 12, 2026'."""
    weekday = VI_WEEKDAYS[dt.weekday()]
    return f"{weekday}, {dt.day} tháng {dt.month}, {dt.year}"


def format_clock_time(dt: datetime, use_24h: bool = True) -> tuple[str, str]:
    """Trả về (chuỗi_giờ, ký_hiệu_buổi).

    Với chế độ 24h: ("HH:MM:SS", "").
    Với chế độ 12h: ("hh:MM:SS", "AM" hoặc "PM").
    """
    if use_24h:
        return (f"{dt.hour:02d}:{dt.minute:02d}:{dt.second:02d}", "")
    period = "AM" if dt.hour < 12 else "PM"
    hour_12 = dt.hour % 12
    if hour_12 == 0:
        hour_12 = 12
    return (f"{hour_12:02d}:{dt.minute:02d}:{dt.second:02d}", period)


def format_timezone_label(dt: datetime) -> str:
    """Định dạng nhãn múi giờ, ví dụ 'UTC+07:00' hoặc 'UTC+07:00 (ICT)'."""
    aware = dt if dt.tzinfo is not None else dt.astimezone()
    offset = aware.utcoffset()
    if offset is None:
        return "UTC"
    total_seconds = int(offset.total_seconds())
    sign = "+" if total_seconds >= 0 else "-"
    abs_seconds = abs(total_seconds)
    hours, rem = divmod(abs_seconds, 3600)
    minutes = rem // 60
    offset_str = f"UTC{sign}{hours:02d}:{minutes:02d}"

    tz_name = (aware.tzname() or "").strip()
    compact_offset = f"{sign}{hours:02d}{minutes:02d}"
    if tz_name and tz_name not in (
        offset_str,
        f"GMT{sign}{hours:02d}:{minutes:02d}",
        compact_offset,
        f"UTC{sign}{hours}",
        f"{sign}{hours:02d}",
    ):
        return f"{offset_str} ({tz_name})"
    return offset_str


def format_stopwatch(seconds: float) -> str:
    """Định dạng thời gian bấm giờ dạng 'HH:MM:SS.cc' (kẹp >= 0)."""
    clamped = max(0.0, float(seconds))
    total_centiseconds = int(clamped * 100)
    total_seconds, centiseconds = divmod(total_centiseconds, 100)
    hours, rem = divmod(total_seconds, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{centiseconds:02d}"


def format_countdown(seconds: float) -> str:
    """Định dạng thời gian đếm ngược dạng 'HH:MM:SS', làm tròn lên khi > 0."""
    if seconds <= 0:
        return "00:00:00"
    total_seconds = int(math.ceil(seconds))
    hours, rem = divmod(total_seconds, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def _parse_part(text: str, label: str, max_value: int) -> int:
    cleaned = text.strip()
    if cleaned == "":
        return 0
    if not cleaned.isdigit():
        raise ValueError(f"{label} phải là số nguyên từ 0 đến {max_value}.")
    value = int(cleaned)
    if value < 0 or value > max_value:
        raise ValueError(f"{label} phải nằm trong khoảng từ 0 đến {max_value}.")
    return value


def parse_hms(
    hours_text: str,
    minutes_text: str,
    seconds_text: str,
) -> tuple[int, int, int]:
    """Phân tích và kiểm tra hợp lệ ba ô nhập Giờ, Phút, Giây."""
    hours = _parse_part(hours_text, "Giờ", 99)
    minutes = _parse_part(minutes_text, "Phút", 59)
    seconds = _parse_part(seconds_text, "Giây", 59)
    return (hours, minutes, seconds)
