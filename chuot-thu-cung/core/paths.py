"""Quản lý đường dẫn tài nguyên (tương thích PyInstaller) và thư mục dữ liệu người dùng."""

import os
import sys
from pathlib import Path

APP_DIR_NAME = "ChuotThuCung"


def get_resource_dir() -> Path:
    """Trả về thư mục gốc chứa tài nguyên (assets/), hỗ trợ cả bản đóng gói PyInstaller."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass)
    return Path(__file__).resolve().parent.parent


def get_assets_dir() -> Path:
    """Trả về đường dẫn thư mục assets/."""
    return get_resource_dir() / "assets"


def get_cursor_path(animal_id: str, size: int) -> Path:
    """Đường dẫn file con trỏ .cur của động vật theo kích thước."""
    return get_assets_dir() / "cursors" / f"{animal_id}_{size}.cur"


def get_preview_path(animal_id: str, size: int) -> Path:
    """Đường dẫn ảnh xem trước PNG RGBA của động vật theo kích thước."""
    return get_assets_dir() / "previews" / f"{animal_id}_{size}.png"


def get_icon_png_path() -> Path:
    """Đường dẫn biểu tượng cửa sổ PNG."""
    return get_assets_dir() / "app_icon.png"


def get_icon_ico_path() -> Path:
    """Đường dẫn biểu tượng ứng dụng ICO (Windows)."""
    return get_assets_dir() / "app_icon.ico"


def get_user_data_dir(override: Path | None = None) -> Path:
    """Trả về thư mục lưu cấu hình, bản sao lưu registry và file .cur đang áp dụng.

    Trên Windows luôn đặt ở %LOCALAPPDATA%\\ChuotThuCung để tránh trỏ registry
    vào thư mục tạm _MEIPASS của PyInstaller bị xóa sau khi đóng app.
    """
    if override is not None:
        override.mkdir(parents=True, exist_ok=True)
        return override

    if sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA")
        base = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
    else:
        xdg = os.environ.get("XDG_DATA_HOME")
        base = Path(xdg) if xdg else Path.home() / ".local" / "share"

    data_dir = base / APP_DIR_NAME
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir
