"""Điểm khởi chạy ứng dụng Chuột Thú Cưng — Đổi Con Trỏ Chuột Windows."""

import os
import sys

# Đảm bảo import được core/ và ui/ từ bất kỳ thư mục làm việc nào
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if _BASE_DIR not in sys.path:
    sys.path.insert(0, _BASE_DIR)


def _enable_windows_dpi_awareness() -> None:
    """Bật DPI awareness trên Windows để giao diện và ảnh xem trước luôn sắc nét."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:  # noqa: BLE001
        try:
            import ctypes

            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:  # noqa: BLE001
            pass


def main() -> None:
    _enable_windows_dpi_awareness()
    from ui.app import CuteCursorApp

    app = CuteCursorApp()
    app.run()


if __name__ == "__main__":
    main()
