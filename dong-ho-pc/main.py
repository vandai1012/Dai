"""Điểm khởi chạy phần mềm Đồng Hồ PC."""

import os
import sys

# Đảm bảo import được gói core/ và ui/ dù chạy từ bất kỳ thư mục làm việc nào
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if _BASE_DIR not in sys.path:
    sys.path.insert(0, _BASE_DIR)

from ui.app import ClockApp  # noqa: E402


def main() -> None:
    app = ClockApp()
    app.run()


if __name__ == "__main__":
    main()
