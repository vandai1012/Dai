"""Win32 helpers for click-through overlay, temporary hero cursor scaling,
persistent Registry extended cursors (48px), safe backup/restore, and Windows Startup.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path, PureWindowsPath
from typing import Any
from xml.sax.saxutils import escape as _xml_escape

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
LEGACY_BACKUP_CURSOR_BASE_KEY = "CursorBaseSize"
LEGACY_BACKUP_ACCESSIBILITY_KEY = "_accessibility_cursor_size"
LEGACY_CLEANUP_MARKER = ".legacy_cursor_base_cleaned"
BACKUP_REG_NAMES: tuple[str, ...] = ("Arrow", "Hand", "AppStarting", "", "Scheme Source")

RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE_NAME = "TroPhuongHoang"
OLD_RUN_VALUE_NAME = "ChuotDongDeThuong"
STARTUP_TASK_NAME = "TroPhuongHoang"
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


def _apply_live_cursor(cur_path: Path, size_px: int) -> tuple[bool, str]:
    """Apply a .cur temporarily to OCR_NORMAL and OCR_HAND directly via LoadImageW (no CopyImage)."""
    req = max(0, int(size_px))
    for ocr_id in (OCR_NORMAL, OCR_HAND):
        h_cur = _user32.LoadImageW(None, str(cur_path), IMAGE_CURSOR, req, req, LR_LOADFROMFILE)
        if not h_cur:
            err = ctypes.get_last_error() if hasattr(ctypes, "get_last_error") else 0
            return False, f"Windows không nạp được file trỏ chuột (mã lỗi {err})."
        if not _user32.SetSystemCursor(h_cur, ocr_id):
            _user32.DestroyCursor(h_cur)
            err = ctypes.get_last_error() if hasattr(ctypes, "get_last_error") else 0
            return False, f"Không đặt được chuột hệ thống (mã lỗi {err})."
    return True, ""


def apply_phoenix_cursor(cur_path: str | Path, size_px: int = 90) -> tuple[bool, str]:
    """Temporarily apply a hero pointer .cur scaled to size_px (48..240) without touching Registry."""
    if not _IS_WINDOWS:
        return False, "Tính năng này chỉ hỗ trợ Windows."
    p = Path(cur_path).resolve()
    if not p.is_file():
        return False, f"Không tìm thấy file trỏ chuột: {p}"

    sz = int(max(48, min(240, int(size_px))))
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


def _copy_file_atomic(src: Path, dst: Path) -> None:
    """Atomically copy src to dst via a sibling .tmp file, falling back to shutil.copy2."""
    tmp = dst.with_suffix(".tmp")
    try:
        shutil.copy2(src, tmp)
        os.replace(tmp, dst)
    except OSError:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
        shutil.copy2(src, dst)


def _write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    """Atomically write UTF-8 JSON to path via a sibling temp file."""
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    tmp = path.with_suffix(f"{path.suffix}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
        path.write_text(text, encoding="utf-8")


def _is_path_inside_dir(candidate: str, directory: Path) -> bool:
    """Return True if candidate path resolves strictly inside directory."""
    raw = candidate.strip()
    if not raw:
        return False
    norm_candidate = _norm_win_path(raw)
    norm_dir = _norm_win_path(directory)
    prefix = norm_dir if norm_dir.endswith(os.sep) else f"{norm_dir}{os.sep}"
    return norm_candidate.startswith(prefix)


def cleanup_legacy_cursor_base_size_if_needed(*, reload_cursors: bool = True) -> bool:
    """One-time cleanup of leftover v1.1.1/v1.1.2 CursorBaseSize, Accessibility, and cache artifacts."""
    if not _IS_WINDOWS:
        return False
    try:
        data_dir = _get_user_data_dir()
        backup_path = data_dir / "backup_cursors.json"
        cache_dir = data_dir / "cache"
        active_dir = data_dir / "active"
        marker_path = data_dir / LEGACY_CLEANUP_MARKER

        had_legacy_cache = cache_dir.is_dir()
        if had_legacy_cache:
            shutil.rmtree(cache_dir, ignore_errors=True)

        backup: dict[str, Any] | None = None
        if backup_path.is_file():
            try:
                loaded = json.loads(backup_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    backup = loaded
            except (OSError, json.JSONDecodeError):
                backup = None

        has_backup_legacy_keys = backup is not None and (
            LEGACY_BACKUP_CURSOR_BASE_KEY in backup
            or LEGACY_BACKUP_ACCESSIBILITY_KEY in backup
        )
        is_legacy_48_state = False
        if not has_backup_legacy_keys and not marker_path.exists():
            base_val: object = None
            arrow_val: object = None
            acc_val: object = None
            try:
                with winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER, CURSORS_REG_PATH, 0, winreg.KEY_READ
                ) as key:
                    try:
                        base_val, _ = winreg.QueryValueEx(key, "CursorBaseSize")
                    except FileNotFoundError:
                        pass
                    try:
                        arrow_val, _ = winreg.QueryValueEx(key, "Arrow")
                    except FileNotFoundError:
                        pass
            except (FileNotFoundError, OSError):
                pass
            try:
                with winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER, ACCESSIBILITY_REG_PATH, 0, winreg.KEY_READ
                ) as acc_key:
                    try:
                        acc_val, _ = winreg.QueryValueEx(
                            acc_key, ACCESSIBILITY_CURSOR_SIZE_VALUE
                        )
                    except FileNotFoundError:
                        pass
            except (FileNotFoundError, OSError):
                pass

            try:
                base_is_48 = (
                    base_val is not None
                    and not isinstance(base_val, bool)
                    and int(base_val) == 48
                )
                acc_is_2 = (
                    acc_val is not None
                    and not isinstance(acc_val, bool)
                    and int(acc_val) == 2
                )
            except (ValueError, TypeError):
                base_is_48 = False
                acc_is_2 = False

            arrow_in_active = isinstance(arrow_val, str) and _is_path_inside_dir(
                arrow_val, active_dir
            )
            is_legacy_48_state = base_is_48 and acc_is_2 and (
                arrow_in_active or had_legacy_cache
            )

        if not has_backup_legacy_keys and not is_legacy_48_state:
            return False

        base_entry = backup.get(LEGACY_BACKUP_CURSOR_BASE_KEY) if backup else None
        acc_entry = backup.get(LEGACY_BACKUP_ACCESSIBILITY_KEY) if backup else None

        restore_base_px = DEFAULT_CURSOR_BASE_SIZE
        if (
            isinstance(base_entry, dict)
            and base_entry.get("exists")
            and not isinstance(base_entry.get("value"), bool)
        ):
            try:
                restore_base_px = int(max(16, min(256, int(base_entry["value"]))))
            except (ValueError, TypeError):
                restore_base_px = DEFAULT_CURSOR_BASE_SIZE

        base_should_exist = not (
            isinstance(base_entry, dict) and not base_entry.get("exists")
        )

        # Reset in-memory cursor base size before updating/deleting the Registry value.
        _set_windows_cursor_base_size(restore_base_px, persist=base_should_exist)

        if base_should_exist:
            reg_type = (
                int(base_entry.get("reg_type", winreg.REG_DWORD))
                if isinstance(base_entry, dict)
                else winreg.REG_DWORD
            )
            with winreg.CreateKeyEx(
                winreg.HKEY_CURRENT_USER, CURSORS_REG_PATH, 0, winreg.KEY_SET_VALUE
            ) as key:
                winreg.SetValueEx(key, "CursorBaseSize", 0, reg_type, restore_base_px)
        else:
            try:
                with winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER, CURSORS_REG_PATH, 0, winreg.KEY_SET_VALUE
                ) as key:
                    winreg.DeleteValue(key, "CursorBaseSize")
            except (FileNotFoundError, OSError):
                pass

        if isinstance(acc_entry, dict):
            if acc_entry.get("exists"):
                with winreg.CreateKeyEx(
                    winreg.HKEY_CURRENT_USER,
                    ACCESSIBILITY_REG_PATH,
                    0,
                    winreg.KEY_SET_VALUE,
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
                        winreg.HKEY_CURRENT_USER,
                        ACCESSIBILITY_REG_PATH,
                        0,
                        winreg.KEY_SET_VALUE,
                    ) as acc_key:
                        winreg.DeleteValue(acc_key, ACCESSIBILITY_CURSOR_SIZE_VALUE)
                except (FileNotFoundError, OSError):
                    pass
        else:
            try:
                with winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER,
                    ACCESSIBILITY_REG_PATH,
                    0,
                    winreg.KEY_SET_VALUE,
                ) as acc_key:
                    winreg.SetValueEx(
                        acc_key,
                        ACCESSIBILITY_CURSOR_SIZE_VALUE,
                        0,
                        winreg.REG_DWORD,
                        _cursor_px_to_accessibility_level(restore_base_px),
                    )
            except (FileNotFoundError, OSError):
                pass

        if has_backup_legacy_keys and backup is not None:
            backup.pop(LEGACY_BACKUP_CURSOR_BASE_KEY, None)
            backup.pop(LEGACY_BACKUP_ACCESSIBILITY_KEY, None)
            _write_json_atomic(backup_path, backup)
        if is_legacy_48_state:
            try:
                marker_path.write_text("1\n", encoding="utf-8")
            except OSError:
                pass

        if reload_cursors:
            _reload_cursors_from_registry()
        return True
    except Exception:
        return False


def refresh_staged_extended_cursor_if_stale(
    cur_path: str | Path,
    size_px: int = 48,
    *,
    reload_registry: bool = False,
) -> bool:
    """Replace stale staged active\\extended_<size>.cur if it differs from the bundled .cur."""
    if not _IS_WINDOWS:
        return False
    try:
        src = Path(cur_path).resolve()
        if not src.is_file():
            return False
        staged = _get_user_data_dir() / "active" / f"extended_{int(size_px)}.cur"
        if not staged.is_file() or _files_identical(src, staged):
            return False
        _copy_file_atomic(src, staged)
        if reload_registry:
            _reload_cursors_from_registry()
        return True
    except OSError:
        return False


def _backup_registry_once() -> Path:
    """Snapshot original HKCU\\Control Panel\\Cursors values once before first persistent edit."""
    backup_path = _get_user_data_dir() / "backup_cursors.json"
    if backup_path.is_file():
        return backup_path

    data: dict[str, dict[str, Any]] = {}
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CURSORS_REG_PATH, 0, winreg.KEY_READ) as key:
        for name in BACKUP_REG_NAMES:
            try:
                val, reg_type = winreg.QueryValueEx(key, name)
                data[name] = {"exists": True, "value": val, "reg_type": int(reg_type)}
            except FileNotFoundError:
                data[name] = {"exists": False, "value": None, "reg_type": winreg.REG_SZ}

    backup_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return backup_path


def apply_extended_persistent_cursor(cur_path: str | Path, size_px: int = 48) -> tuple[bool, str]:
    """Persist an extended 48px cursor in Windows Registry so it stays even after app exits."""
    if not _IS_WINDOWS:
        return False, "Tính năng này chỉ hỗ trợ Windows."
    src = Path(cur_path).resolve()
    if not src.is_file():
        return False, f"Không tìm thấy file trỏ mở rộng: {src}"

    try:
        _backup_registry_once()
        active_dir = _get_user_data_dir() / "active"
        active_dir.mkdir(parents=True, exist_ok=True)
        staged = active_dir / f"extended_{size_px}.cur"
        _copy_file_atomic(src, staged)

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CURSORS_REG_PATH, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, "Arrow", 0, winreg.REG_SZ, str(staged))
            winreg.SetValueEx(key, "Hand", 0, winreg.REG_SZ, str(staged))
            winreg.SetValueEx(key, "Scheme Source", 0, winreg.REG_DWORD, 1)

        _reload_cursors_from_registry()
        ok, err_msg = _apply_live_cursor(staged, int(size_px))
        if not ok:
            return False, err_msg
        return True, f"Đã lưu trỏ mở rộng ({size_px} px) vĩnh viễn!"
    except Exception as exc:
        return False, f"Không thể lưu trỏ mở rộng: {exc}"


def restore_extended_cursor_default() -> tuple[bool, str]:
    """Restore original Windows Registry cursor entries from backup_cursors.json."""
    if not _IS_WINDOWS:
        return False, "Tính năng này chỉ hỗ trợ Windows."
    try:
        cleanup_legacy_cursor_base_size_if_needed(reload_cursors=False)
        backup_path = _get_user_data_dir() / "backup_cursors.json"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CURSORS_REG_PATH, 0, winreg.KEY_SET_VALUE) as key:
            if backup_path.is_file():
                backup = json.loads(backup_path.read_text(encoding="utf-8"))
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
            else:
                winreg.SetValueEx(key, "Arrow", 0, winreg.REG_SZ, "")
                winreg.SetValueEx(key, "Hand", 0, winreg.REG_SZ, "")
                winreg.SetValueEx(key, "AppStarting", 0, winreg.REG_SZ, "")
                winreg.SetValueEx(key, "Scheme Source", 0, winreg.REG_DWORD, 0)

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


def is_startup_approved() -> bool:
    """Return False if the user disabled TroPhuongHoang in Windows Task Manager Startup."""
    if not _IS_WINDOWS:
        return True
    return _is_startup_approved(RUN_VALUE_NAME)


def build_startup_exec_parts(
    target_path: str | Path,
    *,
    autostart_arg: str = AUTOSTART_ARG,
) -> tuple[str, str, str]:
    """Return (executable, arguments, working_dir) for Task Scheduler Exec action."""
    p = Path(target_path).resolve()
    suffix = p.suffix.lower()
    arg = autostart_arg.strip()
    workdir = str(p.parent)
    if suffix == ".vbs":
        return _resolve_wscript_path(), f'"{p}" {arg}'.strip(), workdir
    if suffix == ".py":
        return _resolve_pythonw_path(), f'"{p}" {arg}'.strip(), workdir
    return str(p), arg, workdir


def _get_current_windows_user_id() -> str:
    """Return current Windows user in DOMAIN\\username format (NameSamCompatible)."""
    if _IS_WINDOWS:
        try:
            secur32 = ctypes.WinDLL("secur32", use_last_error=True)
            name_sam_compatible = 2
            size = wt.ULONG(256)
            buf = ctypes.create_unicode_buffer(size.value)
            ok = secur32.GetUserNameExW(name_sam_compatible, buf, ctypes.byref(size))
            if not ok and size.value > 256:
                buf = ctypes.create_unicode_buffer(size.value)
                ok = secur32.GetUserNameExW(name_sam_compatible, buf, ctypes.byref(size))
            if ok and buf.value:
                return buf.value
        except Exception:
            pass
    domain = os.environ.get("USERDOMAIN", "").strip()
    user = os.environ.get("USERNAME", "").strip()
    if domain and user:
        return f"{domain}\\{user}"
    return user


def build_startup_task_xml(
    target_path: str | Path,
    user_id: str,
    *,
    autostart_arg: str = AUTOSTART_ARG,
) -> str:
    """Build a Task Scheduler 1.2 XML for non-admin instant launch at user logon."""
    cmd, args, workdir = build_startup_exec_parts(target_path, autostart_arg=autostart_arg)
    uid_esc = _xml_escape(user_id)
    cmd_esc = _xml_escape(cmd)
    workdir_esc = _xml_escape(workdir)
    args_xml = f"\n      <Arguments>{_xml_escape(args)}</Arguments>" if args else ""
    return (
        '<?xml version="1.0" encoding="UTF-16"?>\r\n'
        '<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">\r\n'
        "  <Triggers>\r\n"
        "    <LogonTrigger>\r\n"
        "      <Enabled>true</Enabled>\r\n"
        f"      <UserId>{uid_esc}</UserId>\r\n"
        "    </LogonTrigger>\r\n"
        "  </Triggers>\r\n"
        "  <Principals>\r\n"
        '    <Principal id="Author">\r\n'
        f"      <UserId>{uid_esc}</UserId>\r\n"
        "      <LogonType>InteractiveToken</LogonType>\r\n"
        "      <RunLevel>LeastPrivilege</RunLevel>\r\n"
        "    </Principal>\r\n"
        "  </Principals>\r\n"
        "  <Settings>\r\n"
        "    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>\r\n"
        "    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>\r\n"
        "    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>\r\n"
        "    <AllowHardTerminate>true</AllowHardTerminate>\r\n"
        "    <StartWhenAvailable>false</StartWhenAvailable>\r\n"
        "    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>\r\n"
        "    <AllowStartOnDemand>true</AllowStartOnDemand>\r\n"
        "    <Enabled>true</Enabled>\r\n"
        "    <Hidden>false</Hidden>\r\n"
        "    <RunOnlyIfIdle>false</RunOnlyIfIdle>\r\n"
        "    <WakeToRun>false</WakeToRun>\r\n"
        "    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>\r\n"
        "    <Priority>5</Priority>\r\n"
        "  </Settings>\r\n"
        '  <Actions Context="Author">\r\n'
        "    <Exec>\r\n"
        f"      <Command>{cmd_esc}</Command>{args_xml}\r\n"
        f"      <WorkingDirectory>{workdir_esc}</WorkingDirectory>\r\n"
        "    </Exec>\r\n"
        "  </Actions>\r\n"
        "</Task>\r\n"
    )


def _resolve_schtasks_path() -> str:
    sys_root = Path(os.environ.get("SystemRoot") or r"C:\Windows")
    candidate = sys_root / "System32" / "schtasks.exe"
    if candidate.is_file():
        return str(candidate)
    return shutil.which("schtasks.exe") or "schtasks.exe"


def _decode_windows_output(data: bytes) -> str:
    if not data:
        return ""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")) or b"\x00" in data[:64]:
        return data.decode("utf-16", errors="replace")
    return data.decode("utf-8", errors="replace")


def _run_schtasks(args: list[str]) -> tuple[bool, str]:
    exe = _resolve_schtasks_path()
    try:
        proc = subprocess.run(
            [exe, *args],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            timeout=10,
            check=False,
        )
    except (FileNotFoundError, OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)
    out = _decode_windows_output(proc.stdout)
    err = _decode_windows_output(proc.stderr)
    return proc.returncode == 0, out if proc.returncode == 0 else (err or out)


def _parse_task_xml_exec(xml_text: str) -> tuple[bool, str, str]:
    """Parse Task Scheduler XML and return (enabled, command, arguments)."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return False, "", ""

    enabled = True
    command = ""
    arguments = ""
    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        if tag == "Settings":
            for child in elem:
                if child.tag.split("}")[-1] == "Enabled" and (child.text or "").strip().lower() == "false":
                    enabled = False
        elif tag == "LogonTrigger":
            for child in elem:
                if child.tag.split("}")[-1] == "Enabled" and (child.text or "").strip().lower() == "false":
                    enabled = False
        elif tag == "Exec":
            for child in elem:
                ctag = child.tag.split("}")[-1]
                if ctag == "Command" and child.text:
                    command = child.text.strip()
                elif ctag == "Arguments" and child.text:
                    arguments = child.text.strip()
    return enabled, command, arguments


def is_startup_task_enabled(
    expected_target: str | Path | None = None,
    task_name: str = STARTUP_TASK_NAME,
) -> bool:
    """Return True if the Task Scheduler LogonTrigger task exists, is enabled, and matches target."""
    if not _IS_WINDOWS:
        return False
    ok, xml_out = _run_schtasks(["/Query", "/TN", task_name, "/XML"])
    if not ok or not xml_out.strip():
        return False
    enabled, cmd, args_str = _parse_task_xml_exec(xml_out)
    if not enabled or not cmd:
        return False
    full_cmd = f'"{cmd}" {args_str}'.strip()
    registered_target, parsed_args = _extract_startup_target(full_cmd)
    if registered_target is None or not registered_target.is_file():
        return False
    if expected_target is not None:
        if _norm_win_path(registered_target) != _norm_win_path(Path(expected_target)):
            return False
        if AUTOSTART_ARG not in parsed_args:
            return False
    return True


def set_startup_task_enabled(
    enabled: bool,
    target_path: str | Path | None = None,
    task_name: str = STARTUP_TASK_NAME,
) -> bool:
    """Create or delete the per-user Task Scheduler LogonTrigger task for instant startup."""
    if not _IS_WINDOWS:
        return False
    if not enabled:
        _run_schtasks(["/Delete", "/TN", task_name, "/F"])
        return True
    if target_path is None:
        return False
    resolved_target = Path(target_path).resolve()
    if not resolved_target.is_file():
        return False
    user_id = _get_current_windows_user_id()
    if not user_id:
        return False
    xml_text = build_startup_task_xml(resolved_target, user_id)
    tmp_xml = _get_user_data_dir() / f".{task_name}_{os.getpid()}.xml"
    try:
        tmp_xml.write_text(xml_text, encoding="utf-16")
        ok, _out = _run_schtasks(["/Create", "/TN", task_name, "/XML", str(tmp_xml), "/F"])
        return ok
    except OSError:
        return False
    finally:
        if tmp_xml.exists():
            try:
                tmp_xml.unlink()
            except OSError:
                pass


def set_startup_enabled(enabled: bool, target_path: str | Path) -> tuple[bool, str]:
    """Enable or disable automatic launch on Windows login via HKCU Run + optional instant Task."""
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
                # Best-effort instant logon task to bypass Explorer's ~10s Run delay
                set_startup_task_enabled(True, resolved_target)
                return True, "Đã bật tự chạy khi mở máy."
            try:
                winreg.DeleteValue(key, RUN_VALUE_NAME)
            except FileNotFoundError:
                pass
            _cleanup_startup_approved()
            set_startup_task_enabled(False)
            return True, "Đã tắt tự chạy khi mở máy."
    except OSError as exc:
        return False, f"Không cập nhật được Registry: {exc}"
