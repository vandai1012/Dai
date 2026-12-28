"""Configuration management, frozen PyInstaller resource paths, and pointer presets."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

APP_DISPLAY_NAME = "Trỏ phượng hoàng"

IS_FROZEN = bool(getattr(sys, "frozen", False))
PROJECT_ROOT = Path(__file__).resolve().parent.parent
RESOURCE_ROOT = Path(getattr(sys, "_MEIPASS", PROJECT_ROOT))

CURSORS_DIR = RESOURCE_ROOT / "assets" / "cursors"
POINTERS_DIR = RESOURCE_ROOT / "assets" / "pointers"
EXTENDED_DIR = RESOURCE_ROOT / "assets" / "extended_cursors"
APP_ICON_PATH = RESOURCE_ROOT / "assets" / "app_icon.ico"

VBS_LAUNCHER_PATH = PROJECT_ROOT / "Chay_Chuot_Dong.vbs"


def _resolve_config_path() -> Path:
    if IS_FROZEN:
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        return base / "TroPhuongHoang" / "config.json"
    return PROJECT_ROOT / "config.json"


CONFIG_PATH = _resolve_config_path()
GIRL_WEBP_PATH = CURSORS_DIR / "co_gai_dam_vang" / "animation.webp"


def get_startup_target() -> Path:
    """Return the executable (.exe when frozen) or launcher (.vbs / main.py in dev) for Startup."""
    if IS_FROZEN:
        return Path(sys.executable).resolve()
    if VBS_LAUNCHER_PATH.is_file():
        return VBS_LAUNCHER_PATH.resolve()
    return (PROJECT_ROOT / "app" / "main.py").resolve()


POINTER_PRESETS: list[dict[str, str]] = [
    {"slug": "phuong_hoang_3", "name": "Phượng hoàng 1", "slider_label": "Phượng hoàng"},
    {"slug": "phuong_hoang_2", "name": "Phượng hoàng 2", "slider_label": "Phượng hoàng"},
    {"slug": "rong_1", "name": "Rồng", "slider_label": "Rồng"},
]
_VALID_POINTER_SLUGS = {p["slug"] for p in POINTER_PRESETS}
DEFAULT_POINTER_SLUG = "phuong_hoang_3"

EXTENDED_CURSORS: list[dict[str, str]] = [
    # 10 thú cưng
    {"id": "meo_cam", "name": "Mèo Cam", "category": "cute"},
    {"id": "cun_corgi", "name": "Cún Corgi", "category": "cute"},
    {"id": "tho_hong", "name": "Thỏ Hồng", "category": "cute"},
    {"id": "gau_truc", "name": "Gấu Trúc", "category": "cute"},
    {"id": "cao_nho", "name": "Cáo Nhỏ", "category": "cute"},
    {"id": "ech_xanh", "name": "Ếch Cốm", "category": "cute"},
    {"id": "vit_vang", "name": "Vịt Vàng", "category": "cute"},
    {"id": "heo_hong", "name": "Heo Hồng", "category": "cute"},
    {"id": "chim_canh_cut", "name": "Cánh Cụt", "category": "cute"},
    {"id": "capybara", "name": "Capybara", "category": "cute"},
    # 5 linh thú huyền thoại
    {"id": "rong_con", "name": "Rồng Con", "category": "mythical"},
    {"id": "ky_lan", "name": "Kỳ Lân", "category": "mythical"},
    {"id": "phuong_hoang", "name": "Phượng Hoàng", "category": "mythical"},
    {"id": "cuu_vi_ho", "name": "Cửu Vĩ Hồ", "category": "mythical"},
    {"id": "bach_ho", "name": "Bạch Hổ", "category": "mythical"},
]
_EXTENDED_MAP = {item["id"]: item for item in EXTENDED_CURSORS}

PHOENIX_MIN_SIZE = 48
PHOENIX_MAX_SIZE = 240
GIRL_MIN_SIZE = 60
GIRL_MAX_SIZE = 300
EXTENDED_DEFAULT_SIZE = 48

DEFAULT_CONFIG: dict[str, Any] = {
    "selected_pointer": DEFAULT_POINTER_SLUG,
    "phoenix_enabled": True,
    "girl_enabled": True,
    "phoenix_size": 90,
    "girl_size": 180,
    "auto_startup": True,
    "extended_active_id": None,
}


def get_pointer_paths(slug: str) -> dict[str, Path]:
    """Return cur/master/icon paths for a hero pointer preset."""
    safe_slug = slug if slug in _VALID_POINTER_SLUGS else DEFAULT_POINTER_SLUG
    folder = POINTERS_DIR / safe_slug
    return {
        "cur": folder / "cursor_256.cur",
        "master": folder / "master.png",
        "icon": folder / "icon.png",
    }


def get_pointer_preset(slug: str) -> dict[str, str]:
    """Return metadata dict for a hero pointer preset."""
    for p in POINTER_PRESETS:
        if p["slug"] == slug:
            return p
    return POINTER_PRESETS[0]


def get_extended_paths(cursor_id: str) -> dict[str, Path]:
    """Return 48px .cur and 80px preview .png paths for an extended cursor."""
    return {
        "cur": EXTENDED_DIR / "cursors" / f"{cursor_id}_48.cur",
        "preview": EXTENDED_DIR / "previews" / f"{cursor_id}_80.png",
    }


def get_extended_cursor(cursor_id: str | None) -> dict[str, str] | None:
    """Look up extended cursor metadata by id."""
    if not cursor_id:
        return None
    return _EXTENDED_MAP.get(cursor_id)


def load_config() -> dict[str, Any]:
    """Load config.json merged with DEFAULT_CONFIG and clamp all values."""
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_PATH.is_file():
        try:
            raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                for key in DEFAULT_CONFIG:
                    if key in raw:
                        cfg[key] = raw[key]
        except (OSError, json.JSONDecodeError):
            pass

    if cfg.get("selected_pointer") not in _VALID_POINTER_SLUGS:
        cfg["selected_pointer"] = DEFAULT_POINTER_SLUG
    ext_id = cfg.get("extended_active_id")
    if ext_id not in _EXTENDED_MAP:
        cfg["extended_active_id"] = None
    cfg["phoenix_enabled"] = bool(cfg.get("phoenix_enabled", True))
    cfg["girl_enabled"] = bool(cfg.get("girl_enabled", True))
    cfg["auto_startup"] = bool(cfg.get("auto_startup", True))
    cfg["phoenix_size"] = int(max(PHOENIX_MIN_SIZE, min(PHOENIX_MAX_SIZE, int(cfg.get("phoenix_size", 90)))))
    cfg["girl_size"] = int(max(GIRL_MIN_SIZE, min(GIRL_MAX_SIZE, int(cfg.get("girl_size", 180)))))
    return cfg


def save_config(cfg: dict[str, Any]) -> None:
    """Persist user settings to config.json."""
    selected = str(cfg.get("selected_pointer", DEFAULT_POINTER_SLUG))
    if selected not in _VALID_POINTER_SLUGS:
        selected = DEFAULT_POINTER_SLUG
    ext_id = cfg.get("extended_active_id")
    if ext_id not in _EXTENDED_MAP:
        ext_id = None
    clean = {
        "selected_pointer": selected,
        "phoenix_enabled": bool(cfg.get("phoenix_enabled", True)),
        "girl_enabled": bool(cfg.get("girl_enabled", True)),
        "phoenix_size": int(max(PHOENIX_MIN_SIZE, min(PHOENIX_MAX_SIZE, int(cfg.get("phoenix_size", 90))))),
        "girl_size": int(max(GIRL_MIN_SIZE, min(GIRL_MAX_SIZE, int(cfg.get("girl_size", 180))))),
        "auto_startup": bool(cfg.get("auto_startup", True)),
        "extended_active_id": ext_id,
    }
    try:
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(
            json.dumps(clean, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except OSError:
        pass
