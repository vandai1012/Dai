"""Win32 helpers for click-through overlay, temporary hero cursor scaling,
persistent Registry extended cursors (48px), safe backup/restore, and Windows Startup.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path, PureWindowsPath
from typing import Any

from PIL import Image

from .cur_codec import (
    decode_cur_entry_to_rgba,
    encode_single_cur_dib,
    parse_cur_entries,
)

try:
    import winreg
except ImportError:  # pragma: no cover - non-Windows
    winreg = None  # type: ignore[assignment]

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000

IMAGE_CURSOR = 2
LR_LOADFROMFILE = 0x0010

OCR_NORMAL = 32512
OCR_HAND = 32649

SPI_SETCURSORS = 0x0057
SPI_SETCURSORBASE = 0x2029
SPIF_UPDATEINIFILE = 0x01
SPIF_SENDCHANGE = 0x02
SPIF_PERSIST_FLAGS = SPIF_UPDATEINIFILE | SPIF_SENDCHANGE

CURSORS_REG_PATH = r"Control Panel\Cursors"
DEFAULT_CURSOR_BASE_SIZE = 32
ACCESSIBILITY_REG_PATH = r"Software\Microsoft\Accessibility"
ACCESSIBILITY_CURSOR_SIZE_VALUE = "CursorSize"
BACKUP_ACCESSIBILITY_KEY = "_accessibility_cursor_size"
BACKUP_REG_NAMES: tuple[str, ...] = (
    "Arrow",
    "Hand",
    "AppStarting",
    "",
    "Scheme Source",
    "CursorBaseSize",
)

RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE_NAME = "TroPhuongHoang"
OLD_RUN_VALUE_NAME = "ChuotDongDeThuong"
STARTUP_APPROVED_RUN_PATH = (
    r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
)
AUTOSTART_ARG = "--autostart"
_STARTUP_APPROVED_ENABLED_BYTES = bytes([0x02] + [0x00] * 11)

_IS_WINDOWS = sys.platform == "win32" and winreg is not None


def _get_user_data_dir() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    d = base / "TroChuotPhuongHoang"
    d.mkdir(parents=True, exist_ok=True)
    return d


class _ICONINFO(ctypes.Structure):
    _fields_ = [
        ("fIcon", wt.BOOL),
        ("xHotspot", wt.DWORD),
        ("yHotspot", wt.DWORD),
        ("hbmMask", wt.HBITMAP),
        ("hbmColor", wt.HBITMAP),
    ]


class _BITMAP(ctypes.Structure):
    _fields_ = [
        ("bmType", wt.LONG),
        ("bmWidth", wt.LONG),
        ("bmHeight", wt.LONG),
        ("bmWidthBytes", wt.LONG),
        ("bmPlanes", wt.WORD),
        ("bmBitsPixel", wt.WORD),
        ("bmBits", ctypes.c_void_p),
    ]


if _IS_WINDOWS:
    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

    if ctypes.sizeof(ctypes.c_void_p) == 8:
        _GetWindowLongPtr = _user32.GetWindowLongPtrW
        _SetWindowLongPtr = _user32.SetWindowLongPtrW
        _GetWindowLongPtr.argtypes = [wt.HWND, ctypes.c_int]
        _GetWindowLongPtr.restype = ctypes.c_ssize_t
        _SetWindowLongPtr.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_ssize_t]
        _SetWindowLongPtr.restype = ctypes.c_ssize_t
    else:
        _GetWindowLongPtr = _user32.GetWindowLongW
        _SetWindowLongPtr = _user32.SetWindowLongW
        _GetWindowLongPtr.argtypes = [wt.HWND, ctypes.c_int]
        _GetWindowLongPtr.restype = wt.LONG
        _SetWindowLongPtr.argtypes = [wt.HWND, ctypes.c_int, wt.LONG]
        _SetWindowLongPtr.restype = wt.LONG

    _user32.LoadImageW.argtypes = [wt.HINSTANCE, wt.LPCWSTR, wt.UINT, ctypes.c_int, ctypes.c_int, wt.UINT]
    _user32.LoadImageW.restype = wt.HANDLE

    _user32.SetSystemCursor.argtypes = [wt.HANDLE, wt.DWORD]
    _user32.SetSystemCursor.restype = wt.BOOL

    _user32.DestroyCursor.argtypes = [wt.HANDLE]
    _user32.DestroyCursor.restype = wt.BOOL

    _user32.GetIconInfo.argtypes = [wt.HANDLE, ctypes.POINTER(_ICONINFO)]
    _user32.GetIconInfo.restype = wt.BOOL

    _user32.SystemParametersInfoW.argtypes = [wt.UINT, wt.UINT, ctypes.c_void_p, wt.UINT]
    _user32.SystemParametersInfoW.restype = wt.BOOL

    _gdi32.GetObjectW.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p]
    _gdi32.GetObjectW.restype = ctypes.c_int

    _gdi32.DeleteObject.argtypes = [wt.HANDLE]
    _gdi32.DeleteObject.restype = ctypes.c_bool


def apply_window_click_through(hwnd: int) -> bool:
    """Make a window completely click-through, non-activating, and hidden from Alt+Tab."""
    if not _IS_WINDOWS or not hwnd:
        return False
    try:
        style = _GetWindowLongPtr(wt.HWND(hwnd), GWL_EXSTYLE)
        new_style = style | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
        _SetWindowLongPtr(wt.HWND(hwnd), GWL_EXSTYLE, new_style)
        return True
    except Exception:
        return False


def verify_cur_loadable_at_size(cur_path: str | Path, size_px: int) -> tuple[bool, int, int]:
    """Check whether Windows LoadImageW loads a .cur/.ani at requested pixel size."""
    if not _IS_WINDOWS:
        return False, 0, 0
    p = Path(cur_path).resolve()
    if not p.is_file():
        return False, 0, 0
    handle = _user32.LoadImageW(None, str(p), IMAGE_CURSOR, size_px, size_px, LR_LOADFROMFILE)
    if not handle:
        return False, 0, 0
    try:
        info = _ICONINFO()
        if not _user32.GetIconInfo(handle, ctypes.byref(info)):
            return True, 0, 0
        bm = _BITMAP()
        _gdi32.GetObjectW(info.hbmColor, ctypes.sizeof(bm), ctypes.byref(bm))
        if info.hbmColor:
            _gdi32.DeleteObject(info.hbmColor)
        if info.hbmMask:
            _gdi32.DeleteObject(info.hbmMask)
        return True, int(bm.bmWidth), int(bm.bmHeight)
    finally:
        _user32.DestroyCursor(handle)


def _apply_live_cursor(cur_path: Path, size_px: int = 0) -> tuple[bool, str]:
    """Apply a .cur temporarily to OCR_NORMAL and OCR_HAND directly via LoadImageW (no CopyImage)."""
    req = max(0, int(size_px))
    for ocr_id in (OCR_NORMAL, OCR_HAND):
        h_cur = _user32.LoadImageW(None, str(cur_path), IMAGE_CURSOR, req, req, LR_LOADFROMFILE)
        if not h_cur:
            err = ctypes.get_last_error()
            return False, f"Windows không nạp được file trỏ chuột (mã lỗi {err})."
        if not _user32.SetSystemCursor(h_cur, ocr_id):
            _user32.DestroyCursor(h_cur)
            err = ctypes.get_last_error()
            return False, f"Không đặt được chuột hệ thống (mã lỗi {err})."
    return True, ""


def render_hero_cursor_for_size(
    cur_path: str | Path,
    size_px: int,
    cache_dir: Path | None = None,
) -> Path:
    """Render a hero pointer .cur at exact size_px via Pillow Lanczos into a cached 32-bit BGRA DIB .cur."""
    src_cur = Path(cur_path).resolve()
    sz = int(max(48, min(240, int(size_px))))

    src_bytes = src_cur.read_bytes()
    entries = parse_cur_entries(src_bytes)
    ref = max(entries, key=lambda e: e.width * e.height)

    src_stat = src_cur.stat()
    master_path = src_cur.with_name("master.png")
    use_master = master_path.is_file() and ref.width == 256 and ref.height == 256
    if use_master:
        master_stat = master_path.stat()
        master_sig = f"{master_stat.st_size}:{master_stat.st_mtime_ns}"
    else:
        master_sig = ""

    raw_key = f"{src_cur}|{src_stat.st_size}|{src_stat.st_mtime_ns}|{master_sig}|{sz}|lanczos-v1"
    digest = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:16]

    target_dir = cache_dir if cache_dir is not None else (_get_user_data_dir() / "cache")
    target_dir.mkdir(parents=True, exist_ok=True)
    cached_path = target_dir / f"hero_{src_cur.parent.name}_{sz}_{digest}.cur"
    if cached_path.is_file() and cached_path.stat().st_size > 62:
        return cached_path

    if use_master:
        with Image.open(master_path) as raw_master:
            master = raw_master.convert("RGBA")
        mw, mh = master.size
        pad = max(1, round(mw * 3 / 250))
        canvas_dim = max(mw + 2 * pad, mh + 2 * pad)
        canvas = Image.new("RGBA", (canvas_dim, canvas_dim), (0, 0, 0, 0))
        canvas.paste(master, (pad, pad))
        resized = canvas.resize((sz, sz), Image.Resampling.LANCZOS)
    else:
        img = decode_cur_entry_to_rgba(ref)
        resized = img if img.size == (sz, sz) else img.resize((sz, sz), Image.Resampling.LANCZOS)

    hx = max(0, min(sz - 1, round(ref.hotspot_x * sz / ref.width)))
    hy = max(0, min(sz - 1, round(ref.hotspot_y * sz / ref.height)))
    cur_data = encode_single_cur_dib(resized, hotspot_x=hx, hotspot_y=hy)

    tmp_path = target_dir / f".{cached_path.stem}.{os.getpid()}.tmp"
    try:
        tmp_path.write_bytes(cur_data)
        tmp_path.replace(cached_path)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass

    cur_files = [p for p in target_dir.glob("*.cur") if p != cached_path]
    if len(cur_files) + 1 > 48:
        cur_files.sort(key=lambda p: p.stat().st_mtime)
        for old in cur_files[: len(cur_files) + 1 - 48]:
            try:
                old.unlink()
            except OSError:
                pass

    return cached_path


def apply_phoenix_cursor(cur_path: str | Path, size_px: int = 90) -> tuple[bool, str]:
    """Temporarily apply a hero pointer .cur scaled to size_px (48..240) without touching Registry."""
    if not _IS_WINDOWS:
        return False, "Tính năng này chỉ hỗ trợ Windows."
    p = Path(cur_path).resolve()
    if not p.is_file():
        return False, f"Không tìm thấy file trỏ chuột: {p}"

    sz = int(max(48, min(240, int(size_px))))
    try:
        rendered = render_hero_cursor_for_size(p, sz)
        ok, err_msg = _apply_live_cursor(rendered, 0)
    except Exception:
        ok, err_msg = _apply_live_cursor(p, sz)
    if not ok:
        return False, err_msg
    return True, f"Đã bật trỏ chuột ({sz} px)!"


def _reload_cursors_from_registry() -> bool:
    """Reload cursors from Registry using SPIF_SENDCHANGE (Windows rejects SPIF_UPDATEINIFILE on SPI_SETCURSORS)."""
    if bool(_user32.SystemParametersInfoW(SPI_SETCURSORS, 0, None, SPIF_SENDCHANGE)):
        return True
    return bool(_user32.SystemParametersInfoW(SPI_SETCURSORS, 0, None, 0))


def apply_extended_live_size(cur_path: str | Path, size_px: int = 48) -> bool:
    """Re-apply an extended cursor at its exact pixel size after SPI_SETCURSORS resets it to 32px."""
    if not _IS_WINDOWS:
        return False
    p = Path(cur_path).resolve()
    if not p.is_file():
        return False
    ok, _ = _apply_live_cursor(p, int(size_px))
    return ok


def restore_system_cursors() -> bool:
    """Reload system cursors from current Registry (keeps persistent extended cursor if set)."""
    if not _IS_WINDOWS:
        return False
    try:
        return _reload_cursors_from_registry()
    except Exception:
        return False


def _cursor_px_to_accessibility_level(size_px: int) -> int:
    """Map Windows cursor pixel base size to Settings Accessibility slider level (1..15)."""
    return max(1, min(15, int(round((int(size_px) - 16) / 16))))


def _set_windows_cursor_base_size(size_px: int, *, persist: bool = True) -> bool:
    """Apply Windows cursor base size via SPI_SETCURSORBASE (0x2029)."""
    if not _IS_WINDOWS:
        return False
    flags = SPIF_PERSIST_FLAGS if persist else SPIF_SENDCHANGE
    try:
        return bool(
            _user32.SystemParametersInfoW(
                SPI_SETCURSORBASE, 0, ctypes.c_void_p(int(size_px)), flags
            )
        )
    except Exception:
        return False


def _backup_registry_once() -> Path:
    """Snapshot original cursor & accessibility size settings once, merging new keys into legacy backups."""
    backup_path = _get_user_data_dir() / "backup_cursors.json"
    data: dict[str, dict[str, Any]] = {}
    changed = not backup_path.is_file()

    if backup_path.is_file():
        try:
            loaded = json.loads(backup_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
            else:
                changed = True
        except (OSError, json.JSONDecodeError):
            changed = True

    missing_cursor_names = [name for name in BACKUP_REG_NAMES if name not in data]
    if missing_cursor_names:
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, CURSORS_REG_PATH, 0, winreg.KEY_READ
            ) as key:
                for name in missing_cursor_names:
                    default_type = (
                        winreg.REG_DWORD if name in ("Scheme Source", "CursorBaseSize") else winreg.REG_SZ
                    )
                    try:
                        val, reg_type = winreg.QueryValueEx(key, name)
                        data[name] = {"exists": True, "value": val, "reg_type": int(reg_type)}
                    except FileNotFoundError:
                        data[name] = {"exists": False, "value": None, "reg_type": default_type}
        except (FileNotFoundError, OSError):
            for name in missing_cursor_names:
                default_type = (
                    winreg.REG_DWORD if name in ("Scheme Source", "CursorBaseSize") else winreg.REG_SZ
                )
                data[name] = {"exists": False, "value": None, "reg_type": default_type}
        changed = True

    if BACKUP_ACCESSIBILITY_KEY not in data:
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, ACCESSIBILITY_REG_PATH, 0, winreg.KEY_READ
            ) as key:
                val, reg_type = winreg.QueryValueEx(key, ACCESSIBILITY_CURSOR_SIZE_VALUE)
                data[BACKUP_ACCESSIBILITY_KEY] = {
                    "exists": True,
                    "value": val,
                    "reg_type": int(reg_type),
                }
        except (FileNotFoundError, OSError):
            data[BACKUP_ACCESSIBILITY_KEY] = {
                "exists": False,
                "value": None,
                "reg_type": winreg.REG_DWORD,
            }
        changed = True

    if changed:
        backup_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return backup_path


def _files_identical(path_a: Path, path_b: Path) -> bool:
    """Return True if both files exist and contain identical bytes."""
    try:
        if not path_a.is_file() or not path_b.is_file():
            return False
        if path_a.stat().st_size != path_b.stat().st_size:
            return False
        return path_a.read_bytes() == path_b.read_bytes()
    except OSError:
        return False


def is_extended_cursor_size_persisted(
    size_px: int = 48,
    expected_src: str | Path | None = None,
) -> bool:
    """Return True if CursorBaseSize, Arrow path (and optional bytes), and Accessibility CursorSize match size_px."""
    if not _IS_WINDOWS:
        return False
    sz = int(size_px)
    expected_level = _cursor_px_to_accessibility_level(sz)
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CURSORS_REG_PATH, 0, winreg.KEY_READ) as key:
            base_val, _ = winreg.QueryValueEx(key, "CursorBaseSize")
            arrow_val, _ = winreg.QueryValueEx(key, "Arrow")
        if isinstance(base_val, bool) or int(base_val) != sz:
            return False
        if not isinstance(arrow_val, str) or not arrow_val.strip():
            return False
        arrow_path = Path(arrow_val)
        if not arrow_path.is_file():
            return False
        if expected_src is not None:
            src_path = Path(expected_src).resolve()
            if not src_path.is_file() or not _files_identical(arrow_path, src_path):
                return False

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, ACCESSIBILITY_REG_PATH, 0, winreg.KEY_READ
        ) as acc_key:
            acc_val, _ = winreg.QueryValueEx(acc_key, ACCESSIBILITY_CURSOR_SIZE_VALUE)
        if isinstance(acc_val, bool) or int(acc_val) != expected_level:
            return False
        return True
    except (FileNotFoundError, OSError, ValueError, TypeError):
        return False


def apply_extended_persistent_cursor(cur_path: str | Path, size_px: int = 48) -> tuple[bool, str]:
    """Persist an extended cursor and its base size in Windows Registry across reboots."""
    if not _IS_WINDOWS:
        return False, "Tính năng này chỉ hỗ trợ Windows."
    src = Path(cur_path).resolve()
    if not src.is_file():
        return False, f"Không tìm thấy file trỏ mở rộng: {src}"

    sz = int(max(32, min(256, int(size_px))))
    acc_level = _cursor_px_to_accessibility_level(sz)
    try:
        _backup_registry_once()
        active_dir = _get_user_data_dir() / "active"
        active_dir.mkdir(parents=True, exist_ok=True)
        staged = active_dir / f"extended_{sz}.cur"
        tmp_staged = staged.with_suffix(".tmp")
        try:
            shutil.copy2(src, tmp_staged)
            os.replace(tmp_staged, staged)
        except OSError:
            if tmp_staged.exists():
                try:
                    tmp_staged.unlink()
                except OSError:
                    pass
            shutil.copy2(src, staged)

        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER, CURSORS_REG_PATH, 0, winreg.KEY_SET_VALUE
        ) as key:
            winreg.SetValueEx(key, "Arrow", 0, winreg.REG_SZ, str(staged))
            winreg.SetValueEx(key, "Hand", 0, winreg.REG_SZ, str(staged))
            winreg.SetValueEx(key, "Scheme Source", 0, winreg.REG_DWORD, 1)
            winreg.SetValueEx(key, "CursorBaseSize", 0, winreg.REG_DWORD, sz)

        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER, ACCESSIBILITY_REG_PATH, 0, winreg.KEY_SET_VALUE
        ) as acc_key:
            winreg.SetValueEx(acc_key, ACCESSIBILITY_CURSOR_SIZE_VALUE, 0, winreg.REG_DWORD, acc_level)

        base_ok = _set_windows_cursor_base_size(sz, persist=True)
        reload_ok = _reload_cursors_from_registry()
        if not (base_ok and reload_ok):
            ok, err_msg = _apply_live_cursor(staged, sz)
            if not ok:
                return False, err_msg
        return True, f"Đã lưu trỏ mở rộng ({sz} px) vĩnh viễn!"
    except Exception as exc:
        return False, f"Không thể lưu trỏ mở rộng: {exc}"


def restore_extended_cursor_default() -> tuple[bool, str]:
    """Restore original Windows Registry cursor and base size entries from backup_cursors.json."""
    if not _IS_WINDOWS:
        return False, "Tính năng này chỉ hỗ trợ Windows."
    try:
        backup_path = _get_user_data_dir() / "backup_cursors.json"
        backup: dict[str, dict[str, Any]] | None = None
        if backup_path.is_file():
            try:
                loaded = json.loads(backup_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    backup = loaded
            except (OSError, json.JSONDecodeError):
                backup = None

        restore_base_px = DEFAULT_CURSOR_BASE_SIZE
        if backup and "CursorBaseSize" in backup:
            base_entry = backup["CursorBaseSize"]
            if base_entry.get("exists") and not isinstance(base_entry.get("value"), bool):
                try:
                    restore_base_px = int(max(16, min(256, int(base_entry["value"]))))
                except (ValueError, TypeError):
                    restore_base_px = DEFAULT_CURSOR_BASE_SIZE

        # Reset in-memory cursor base size before potentially deleting an originally absent Registry value.
        _set_windows_cursor_base_size(restore_base_px, persist=False)

        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER, CURSORS_REG_PATH, 0, winreg.KEY_SET_VALUE
        ) as key:
            if backup:
                for name in BACKUP_REG_NAMES:
                    if name not in backup:
                        continue
                    entry = backup[name]
                    if entry.get("exists"):
                        winreg.SetValueEx(key, name, 0, int(entry["reg_type"]), entry["value"])
                    else:
                        try:
                            winreg.DeleteValue(key, name)
                        except FileNotFoundError:
                            pass
                if "CursorBaseSize" not in backup:
                    winreg.SetValueEx(
                        key, "CursorBaseSize", 0, winreg.REG_DWORD, DEFAULT_CURSOR_BASE_SIZE
                    )
            else:
                winreg.SetValueEx(key, "Arrow", 0, winreg.REG_SZ, "")
                winreg.SetValueEx(key, "Hand", 0, winreg.REG_SZ, "")
                winreg.SetValueEx(key, "AppStarting", 0, winreg.REG_SZ, "")
                winreg.SetValueEx(key, "Scheme Source", 0, winreg.REG_DWORD, 0)
                winreg.SetValueEx(
                    key, "CursorBaseSize", 0, winreg.REG_DWORD, DEFAULT_CURSOR_BASE_SIZE
                )

        if backup and BACKUP_ACCESSIBILITY_KEY in backup:
            acc_entry = backup[BACKUP_ACCESSIBILITY_KEY]
            if acc_entry.get("exists"):
                with winreg.CreateKeyEx(
                    winreg.HKEY_CURRENT_USER, ACCESSIBILITY_REG_PATH, 0, winreg.KEY_SET_VALUE
                ) as acc_key:
                    winreg.SetValueEx(
                        acc_key,
                        ACCESSIBILITY_CURSOR_SIZE_VALUE,
                        0,
                        int(acc_entry.get("reg_type", winreg.REG_DWORD)),
                        acc_entry["value"],
                    )
            else:
                try:
                    with winreg.OpenKey(
                        winreg.HKEY_CURRENT_USER, ACCESSIBILITY_REG_PATH, 0, winreg.KEY_SET_VALUE
                    ) as acc_key:
                        winreg.DeleteValue(acc_key, ACCESSIBILITY_CURSOR_SIZE_VALUE)
                except (FileNotFoundError, OSError):
                    pass
        else:
            try:
                with winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER, ACCESSIBILITY_REG_PATH, 0, winreg.KEY_SET_VALUE
                ) as acc_key:
                    winreg.SetValueEx(acc_key, ACCESSIBILITY_CURSOR_SIZE_VALUE, 0, winreg.REG_DWORD, 1)
            except (FileNotFoundError, OSError):
                pass

        ok = _reload_cursors_from_registry()
        if not ok:
            return False, "Windows không phản hồi khi khôi phục chuột mặc định."
        return True, "Đã tắt trỏ mở rộng và khôi phục chuột mặc định."
    except Exception as exc:
        return False, f"Lỗi khi khôi phục chuột mặc định: {exc}"


def _split_windows_cmdline(cmd: str) -> list[str]:
    """Split a Windows command line on whitespace outside quotes without treating '\\' as an escape."""
    tokens: list[str] = []
    current: list[str] = []
    in_quotes = False
    token_started = False

    for ch in cmd:
        if ch == '"':
            in_quotes = not in_quotes
            token_started = True
        elif ch.isspace() and not in_quotes:
            if token_started:
                tokens.append("".join(current))
                current.clear()
                token_started = False
        else:
            current.append(ch)
            token_started = True

    if token_started:
        tokens.append("".join(current))
    return tokens


def _norm_win_path(path: str | Path) -> str:
    """Normalize a file path for case-insensitive comparison."""
    try:
        resolved = Path(path).resolve()
    except OSError:
        resolved = Path(path)
    return os.path.normcase(os.path.normpath(str(resolved)))


def _resolve_wscript_path() -> str:
    sys_root = Path(os.environ.get("SystemRoot") or r"C:\Windows")
    candidate = sys_root / "System32" / "wscript.exe"
    if candidate.is_file():
        return str(candidate)
    found = shutil.which("wscript.exe")
    if found:
        return found
    return str(candidate)


def _resolve_pythonw_path() -> str:
    sibling = Path(sys.executable).with_name("pythonw.exe")
    if sibling.is_file():
        return str(sibling)
    found = shutil.which("pythonw.exe")
    if found and "\\windowsapps\\" not in found.lower():
        return found
    return str(Path(sys.executable).resolve())


def build_startup_command(
    target_path: str | Path,
    *,
    autostart_arg: str = AUTOSTART_ARG,
) -> str:
    """Build the full Registry Run command line using absolute executable paths."""
    p = Path(target_path).resolve()
    suffix = p.suffix.lower()
    arg_part = f" {autostart_arg}" if autostart_arg else ""
    if suffix == ".vbs":
        return f'"{_resolve_wscript_path()}" "{p}"{arg_part}'
    if suffix == ".py":
        return f'"{_resolve_pythonw_path()}" "{p}"{arg_part}'
    return f'"{p}"{arg_part}'


def _extract_startup_target(cmd: str) -> tuple[Path | None, list[str]]:
    tokens = _split_windows_cmdline(cmd)
    if not tokens:
        return None, []
    first_name = PureWindowsPath(tokens[0]).name.lower()
    if first_name in ("wscript.exe", "cscript.exe", "pythonw.exe", "python.exe") and len(tokens) >= 2:
        return Path(tokens[1]), tokens[2:]
    return Path(tokens[0]), tokens[1:]


def _is_startup_approved(value_name: str = RUN_VALUE_NAME) -> bool:
    """Return False if Windows Task Manager disabled the entry under StartupApproved\\Run."""
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, STARTUP_APPROVED_RUN_PATH, 0, winreg.KEY_READ
        ) as key:
            val, _ = winreg.QueryValueEx(key, value_name)
            if isinstance(val, (bytes, bytearray)) and len(val) >= 1:
                return (val[0] & 1) == 0
            return True
    except (FileNotFoundError, OSError):
        return True


def _ensure_startup_approved(value_name: str = RUN_VALUE_NAME) -> None:
    """Clear legacy approved entry and re-enable value_name if disabled by Task Manager."""
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            STARTUP_APPROVED_RUN_PATH,
            0,
            winreg.KEY_READ | winreg.KEY_SET_VALUE,
        ) as key:
            try:
                winreg.DeleteValue(key, OLD_RUN_VALUE_NAME)
            except FileNotFoundError:
                pass
            try:
                val, _ = winreg.QueryValueEx(key, value_name)
                if isinstance(val, (bytes, bytearray)) and len(val) >= 1 and (val[0] & 1) == 1:
                    winreg.SetValueEx(
                        key, value_name, 0, winreg.REG_BINARY, _STARTUP_APPROVED_ENABLED_BYTES
                    )
            except FileNotFoundError:
                pass
    except (FileNotFoundError, OSError):
        pass


def _cleanup_startup_approved() -> None:
    """Remove current and legacy entries under StartupApproved\\Run."""
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, STARTUP_APPROVED_RUN_PATH, 0, winreg.KEY_SET_VALUE
        ) as key:
            for name in (RUN_VALUE_NAME, OLD_RUN_VALUE_NAME):
                try:
                    winreg.DeleteValue(key, name)
                except FileNotFoundError:
                    pass
    except (FileNotFoundError, OSError):
        pass


def is_startup_enabled(expected_target: str | Path | None = None) -> bool:
    """Return True if the exact startup target is registered, exists, and is approved by Windows."""
    if not _IS_WINDOWS:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_READ) as key:
            val, _ = winreg.QueryValueEx(key, RUN_VALUE_NAME)
    except (FileNotFoundError, OSError):
        return False

    if not isinstance(val, str) or not val.strip():
        return False
    if not _is_startup_approved(RUN_VALUE_NAME):
        return False

    registered_target, args = _extract_startup_target(val)
    if registered_target is None or not registered_target.is_file():
        return False

    if expected_target is not None:
        exp_path = Path(expected_target)
        if _norm_win_path(registered_target) != _norm_win_path(exp_path):
            return False
        if AUTOSTART_ARG not in args:
            return False
        if exp_path.suffix.lower() == ".vbs":
            tokens = _split_windows_cmdline(val)
            if not tokens or not (
                Path(tokens[0]).is_absolute() or PureWindowsPath(tokens[0]).is_absolute()
            ):
                return False

    return True


def set_startup_enabled(enabled: bool, target_path: str | Path) -> tuple[bool, str]:
    """Enable or disable automatic launch on Windows login via HKCU Run."""
    if not _IS_WINDOWS:
        return False, "Chỉ hỗ trợ trên Windows."

    resolved_target: Path | None = None
    if enabled:
        resolved_target = Path(target_path).resolve()
        if not resolved_target.is_file():
            return False, f"Không tìm thấy tệp khởi chạy: {resolved_target}"

    try:
        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE
        ) as key:
            # Always clean up the legacy key name so the app never launches twice
            try:
                winreg.DeleteValue(key, OLD_RUN_VALUE_NAME)
            except FileNotFoundError:
                pass
            if enabled and resolved_target is not None:
                cmd = build_startup_command(resolved_target)
                winreg.SetValueEx(key, RUN_VALUE_NAME, 0, winreg.REG_SZ, cmd)
                _ensure_startup_approved(RUN_VALUE_NAME)
                return True, "Đã bật tự chạy khi mở máy."
            try:
                winreg.DeleteValue(key, RUN_VALUE_NAME)
            except FileNotFoundError:
                pass
            _cleanup_startup_approved()
            return True, "Đã tắt tự chạy khi mở máy."
    except OSError as exc:
        return False, f"Không cập nhật được Registry: {exc}"
