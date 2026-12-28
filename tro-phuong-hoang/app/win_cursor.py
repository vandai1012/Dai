"""Win32 helpers for click-through overlay, temporary hero cursor scaling,
persistent Registry extended cursors (48px), safe backup/restore, and Windows Startup.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import os
import shutil
import sys
import winreg
from pathlib import Path
from typing import Any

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
SPIF_UPDATEINIFILE = 0x01
SPIF_SENDCHANGE = 0x02
SPIF_PERSIST_FLAGS = SPIF_UPDATEINIFILE | SPIF_SENDCHANGE

CURSORS_REG_PATH = r"Control Panel\Cursors"
BACKUP_REG_NAMES: tuple[str, ...] = ("Arrow", "Hand", "AppStarting", "", "Scheme Source")

RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE_NAME = "TroPhuongHoang"
OLD_RUN_VALUE_NAME = "ChuotDongDeThuong"

_IS_WINDOWS = sys.platform == "win32"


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

    _user32.CopyImage.argtypes = [wt.HANDLE, wt.UINT, ctypes.c_int, ctypes.c_int, wt.UINT]
    _user32.CopyImage.restype = wt.HANDLE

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
    """Apply a .cur temporarily to OCR_NORMAL and OCR_HAND via SetSystemCursor."""
    h_src = _user32.LoadImageW(None, str(cur_path), IMAGE_CURSOR, size_px, size_px, LR_LOADFROMFILE)
    if not h_src:
        err = ctypes.get_last_error()
        return False, f"Windows không nạp được file trỏ chuột (mã lỗi {err})."
    try:
        for ocr_id in (OCR_NORMAL, OCR_HAND):
            h_copy = _user32.CopyImage(h_src, IMAGE_CURSOR, 0, 0, 0)
            if not h_copy:
                return False, "Không thể sao chép con trỏ chuột."
            if not _user32.SetSystemCursor(h_copy, ocr_id):
                _user32.DestroyCursor(h_copy)
                err = ctypes.get_last_error()
                return False, f"Không đặt được chuột hệ thống (mã lỗi {err})."
        return True, ""
    finally:
        _user32.DestroyCursor(h_src)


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
        shutil.copy2(src, staged)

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


def is_startup_enabled() -> bool:
    """Return True if the app launcher is registered under HKCU Run."""
    if not _IS_WINDOWS:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_READ) as key:
            for name in (RUN_VALUE_NAME, OLD_RUN_VALUE_NAME):
                try:
                    val, _ = winreg.QueryValueEx(key, name)
                    if val:
                        return True
                except FileNotFoundError:
                    continue
            return False
    except OSError:
        return False


def set_startup_enabled(enabled: bool, target_path: str | Path) -> tuple[bool, str]:
    """Enable or disable automatic launch on Windows login via HKCU Run."""
    if not _IS_WINDOWS:
        return False, "Chỉ hỗ trợ trên Windows."
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
            # Always clean up the legacy key name so the app never launches twice
            try:
                winreg.DeleteValue(key, OLD_RUN_VALUE_NAME)
            except FileNotFoundError:
                pass
            if enabled:
                p = Path(target_path).resolve()
                if p.suffix.lower() == ".vbs":
                    cmd = f'wscript.exe "{p}"'
                else:
                    cmd = f'"{p}"'
                winreg.SetValueEx(key, RUN_VALUE_NAME, 0, winreg.REG_SZ, cmd)
                return True, "Đã bật tự chạy khi mở máy."
            try:
                winreg.DeleteValue(key, RUN_VALUE_NAME)
            except FileNotFoundError:
                pass
            return True, "Đã tắt tự chạy khi mở máy."
    except OSError as exc:
        return False, f"Không cập nhật được Registry: {exc}"
