"""Unit tests for legacy v1.1.1/v1.1.2 cursor scaling cleanup and direct LoadImageW loading."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app import win_cursor  # noqa: E402


class _FakeKey:
    def __init__(self, reg: _FakeWinreg, path: str, access: int) -> None:
        self._reg = reg
        self.path = path
        self.access = access

    def __enter__(self) -> _FakeKey:
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None


class _FakeWinreg:
    HKEY_CURRENT_USER = 0x80000001
    KEY_READ = 0x20019
    KEY_SET_VALUE = 0x0002
    REG_SZ = 1
    REG_BINARY = 3
    REG_DWORD = 4

    def __init__(self, initial: dict[str, dict[str, tuple[object, int]]] | None = None) -> None:
        self.store: dict[str, dict[str, tuple[object, int]]] = {
            k: dict(v) for k, v in (initial or {}).items()
        }

    def OpenKey(self, root: int, path: str, reserved: int = 0, access: int = 0) -> _FakeKey:
        if path not in self.store:
            raise FileNotFoundError(path)
        return _FakeKey(self, path, access)

    def CreateKeyEx(self, root: int, path: str, reserved: int = 0, access: int = 0) -> _FakeKey:
        self.store.setdefault(path, {})
        return _FakeKey(self, path, access)

    def QueryValueEx(self, key: _FakeKey, name: str) -> tuple[object, int]:
        bucket = self.store.get(key.path, {})
        if name not in bucket:
            raise FileNotFoundError(name)
        return bucket[name]

    def SetValueEx(
        self, key: _FakeKey, name: str, reserved: int, reg_type: int, value: object
    ) -> None:
        self.store.setdefault(key.path, {})[name] = (value, reg_type)

    def DeleteValue(self, key: _FakeKey, name: str) -> None:
        bucket = self.store.get(key.path, {})
        if name not in bucket:
            raise FileNotFoundError(name)
        del bucket[name]


class _FakeUser32:
    def __init__(self, fail_set_on_call: int | None = None) -> None:
        self.spi_calls: list[tuple[int, int, int | None, int]] = []
        self.load_calls: list[tuple[object, str, int, int, int, int]] = []
        self.set_calls: list[tuple[int, int]] = []
        self.destroy_calls: list[int] = []
        self._next_handle = 100
        self._fail_set_on_call = fail_set_on_call

    def SystemParametersInfoW(
        self, ui_action: int, ui_param: int, pv_param: object, f_win_ini: int
    ) -> int:
        val = None if pv_param is None else getattr(pv_param, "value", pv_param)
        self.spi_calls.append((ui_action, ui_param, val, f_win_ini))
        return 1

    def LoadImageW(
        self, hinst: object, name: str, img_type: int, cx: int, cy: int, fu_load: int
    ) -> int:
        self.load_calls.append((hinst, name, img_type, cx, cy, fu_load))
        self._next_handle += 1
        return self._next_handle

    def SetSystemCursor(self, hcur: int, cursor_id: int) -> int:
        self.set_calls.append((hcur, cursor_id))
        if self._fail_set_on_call is not None and len(self.set_calls) == self._fail_set_on_call:
            return 0
        return 1

    def DestroyCursor(self, hcur: int) -> int:
        self.destroy_calls.append(hcur)
        return 1


def _standard_backup_entries() -> dict[str, dict[str, object]]:
    return {
        "Arrow": {"exists": True, "value": r"C:\Windows\Cursors\aero_arrow.cur", "reg_type": 1},
        "Hand": {"exists": True, "value": r"C:\Windows\Cursors\aero_link.cur", "reg_type": 1},
        "AppStarting": {"exists": False, "value": None, "reg_type": 1},
        "": {"exists": True, "value": "Windows Default", "reg_type": 1},
        "Scheme Source": {"exists": True, "value": 2, "reg_type": 4},
    }


class LegacyCleanupTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self._tmp.name)
        self.backup_path = self.data_dir / "backup_cursors.json"
        self.cache_dir = self.data_dir / "cache"
        self.active_dir = self.data_dir / "active"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _patch_env(self, fake_reg: _FakeWinreg, fake_user32: _FakeUser32):
        return (
            mock.patch.multiple(
                win_cursor,
                _IS_WINDOWS=True,
                winreg=fake_reg,
                _get_user_data_dir=lambda: self.data_dir,
            ),
            mock.patch.object(win_cursor, "_user32", fake_user32, create=True),
        )

    def test_cleanup_restores_existing_backup_values_and_strips_keys_once(self) -> None:
        self.cache_dir.mkdir(parents=True)
        (self.cache_dir / "hero_phuong_hoang_3_90_abc.cur").write_bytes(b"old")

        backup = _standard_backup_entries()
        backup[win_cursor.LEGACY_BACKUP_CURSOR_BASE_KEY] = {
            "exists": True,
            "value": 32,
            "reg_type": _FakeWinreg.REG_DWORD,
        }
        backup[win_cursor.LEGACY_BACKUP_ACCESSIBILITY_KEY] = {
            "exists": True,
            "value": 1,
            "reg_type": _FakeWinreg.REG_DWORD,
        }
        self.backup_path.write_text(json.dumps(backup, indent=2), encoding="utf-8")

        fake_reg = _FakeWinreg(
            {
                win_cursor.CURSORS_REG_PATH: {
                    "Arrow": (str(self.active_dir / "extended_48.cur"), _FakeWinreg.REG_SZ),
                    "CursorBaseSize": (48, _FakeWinreg.REG_DWORD),
                },
                win_cursor.ACCESSIBILITY_REG_PATH: {
                    "CursorSize": (2, _FakeWinreg.REG_DWORD),
                },
            }
        )
        fake_user32 = _FakeUser32()
        p_env, p_u32 = self._patch_env(fake_reg, fake_user32)
        with p_env, p_u32:
            self.assertTrue(win_cursor.cleanup_legacy_cursor_base_size_if_needed())

            self.assertFalse(self.cache_dir.exists())
            self.assertEqual(
                fake_reg.store[win_cursor.CURSORS_REG_PATH]["CursorBaseSize"],
                (32, _FakeWinreg.REG_DWORD),
            )
            self.assertEqual(
                fake_reg.store[win_cursor.ACCESSIBILITY_REG_PATH]["CursorSize"],
                (1, _FakeWinreg.REG_DWORD),
            )
            self.assertEqual(
                fake_user32.spi_calls[0],
                (win_cursor.SPI_SETCURSORBASE, 0, 32, win_cursor.SPIF_PERSIST_FLAGS),
            )
            self.assertEqual(
                fake_user32.spi_calls[1],
                (win_cursor.SPI_SETCURSORS, 0, None, win_cursor.SPIF_SENDCHANGE),
            )

            saved = json.loads(self.backup_path.read_text(encoding="utf-8"))
            self.assertNotIn(win_cursor.LEGACY_BACKUP_CURSOR_BASE_KEY, saved)
            self.assertNotIn(win_cursor.LEGACY_BACKUP_ACCESSIBILITY_KEY, saved)
            for name in win_cursor.BACKUP_REG_NAMES:
                self.assertIn(name, saved)

            # Simulate user later changing Accessibility size manually; second run must be a no-op
            fake_reg.store[win_cursor.CURSORS_REG_PATH]["CursorBaseSize"] = (
                64,
                _FakeWinreg.REG_DWORD,
            )
            fake_reg.store[win_cursor.ACCESSIBILITY_REG_PATH]["CursorSize"] = (
                3,
                _FakeWinreg.REG_DWORD,
            )
            fake_user32.spi_calls.clear()
            self.assertFalse(win_cursor.cleanup_legacy_cursor_base_size_if_needed())
            self.assertEqual(
                fake_reg.store[win_cursor.CURSORS_REG_PATH]["CursorBaseSize"],
                (64, _FakeWinreg.REG_DWORD),
            )
            self.assertEqual(
                fake_reg.store[win_cursor.ACCESSIBILITY_REG_PATH]["CursorSize"],
                (3, _FakeWinreg.REG_DWORD),
            )
            self.assertEqual(fake_user32.spi_calls, [])

    def test_cleanup_deletes_originally_absent_registry_values(self) -> None:
        backup = _standard_backup_entries()
        backup[win_cursor.LEGACY_BACKUP_CURSOR_BASE_KEY] = {
            "exists": False,
            "value": None,
            "reg_type": _FakeWinreg.REG_DWORD,
        }
        backup[win_cursor.LEGACY_BACKUP_ACCESSIBILITY_KEY] = {
            "exists": False,
            "value": None,
            "reg_type": _FakeWinreg.REG_DWORD,
        }
        self.backup_path.write_text(json.dumps(backup, indent=2), encoding="utf-8")

        fake_reg = _FakeWinreg(
            {
                win_cursor.CURSORS_REG_PATH: {"CursorBaseSize": (48, _FakeWinreg.REG_DWORD)},
                win_cursor.ACCESSIBILITY_REG_PATH: {"CursorSize": (2, _FakeWinreg.REG_DWORD)},
            }
        )
        fake_user32 = _FakeUser32()
        p_env, p_u32 = self._patch_env(fake_reg, fake_user32)
        with p_env, p_u32:
            self.assertTrue(win_cursor.cleanup_legacy_cursor_base_size_if_needed())

        self.assertNotIn("CursorBaseSize", fake_reg.store[win_cursor.CURSORS_REG_PATH])
        self.assertNotIn("CursorSize", fake_reg.store[win_cursor.ACCESSIBILITY_REG_PATH])
        self.assertEqual(
            fake_user32.spi_calls[0],
            (win_cursor.SPI_SETCURSORBASE, 0, 32, win_cursor.SPIF_SENDCHANGE),
        )
        self.assertEqual(
            fake_user32.spi_calls[1],
            (win_cursor.SPI_SETCURSORS, 0, None, win_cursor.SPIF_SENDCHANGE),
        )
        saved = json.loads(self.backup_path.read_text(encoding="utf-8"))
        self.assertNotIn(win_cursor.LEGACY_BACKUP_CURSOR_BASE_KEY, saved)
        self.assertNotIn(win_cursor.LEGACY_BACKUP_ACCESSIBILITY_KEY, saved)

    def test_cleanup_fallback_without_backup_keys_when_arrow_in_active_dir(self) -> None:
        self.active_dir.mkdir(parents=True)
        staged = self.active_dir / "extended_48.cur"
        staged.write_bytes(b"cur")
        fake_reg = _FakeWinreg(
            {
                win_cursor.CURSORS_REG_PATH: {
                    "Arrow": (str(staged), _FakeWinreg.REG_SZ),
                    "CursorBaseSize": (48, _FakeWinreg.REG_DWORD),
                },
                win_cursor.ACCESSIBILITY_REG_PATH: {
                    "CursorSize": (2, _FakeWinreg.REG_DWORD),
                },
            }
        )
        fake_user32 = _FakeUser32()
        p_env, p_u32 = self._patch_env(fake_reg, fake_user32)
        with p_env, p_u32:
            self.assertTrue(win_cursor.cleanup_legacy_cursor_base_size_if_needed())
            self.assertTrue((self.data_dir / win_cursor.LEGACY_CLEANUP_MARKER).is_file())
            self.assertEqual(
                fake_reg.store[win_cursor.CURSORS_REG_PATH]["CursorBaseSize"],
                (32, _FakeWinreg.REG_DWORD),
            )
            self.assertEqual(
                fake_reg.store[win_cursor.ACCESSIBILITY_REG_PATH]["CursorSize"],
                (1, _FakeWinreg.REG_DWORD),
            )

            # Second run must not override manual 48/2 once marker exists
            fake_reg.store[win_cursor.CURSORS_REG_PATH]["CursorBaseSize"] = (
                48,
                _FakeWinreg.REG_DWORD,
            )
            fake_reg.store[win_cursor.ACCESSIBILITY_REG_PATH]["CursorSize"] = (
                2,
                _FakeWinreg.REG_DWORD,
            )
            self.assertFalse(win_cursor.cleanup_legacy_cursor_base_size_if_needed())
            self.assertEqual(
                fake_reg.store[win_cursor.CURSORS_REG_PATH]["CursorBaseSize"],
                (48, _FakeWinreg.REG_DWORD),
            )
            self.assertEqual(
                fake_reg.store[win_cursor.ACCESSIBILITY_REG_PATH]["CursorSize"],
                (2, _FakeWinreg.REG_DWORD),
            )

    def test_cleanup_skips_unrelated_user_accessibility_setting(self) -> None:
        fake_reg = _FakeWinreg(
            {
                win_cursor.CURSORS_REG_PATH: {
                    "Arrow": ("", _FakeWinreg.REG_SZ),
                    "CursorBaseSize": (48, _FakeWinreg.REG_DWORD),
                },
                win_cursor.ACCESSIBILITY_REG_PATH: {
                    "CursorSize": (2, _FakeWinreg.REG_DWORD),
                },
            }
        )
        fake_user32 = _FakeUser32()
        p_env, p_u32 = self._patch_env(fake_reg, fake_user32)
        with p_env, p_u32:
            self.assertFalse(win_cursor.cleanup_legacy_cursor_base_size_if_needed())

        self.assertEqual(
            fake_reg.store[win_cursor.CURSORS_REG_PATH]["CursorBaseSize"],
            (48, _FakeWinreg.REG_DWORD),
        )
        self.assertEqual(
            fake_reg.store[win_cursor.ACCESSIBILITY_REG_PATH]["CursorSize"],
            (2, _FakeWinreg.REG_DWORD),
        )
        self.assertEqual(fake_user32.spi_calls, [])
        self.assertFalse((self.data_dir / win_cursor.LEGACY_CLEANUP_MARKER).exists())

    def test_restore_extended_cursor_default_also_cleans_legacy_keys(self) -> None:
        backup = _standard_backup_entries()
        backup[win_cursor.LEGACY_BACKUP_CURSOR_BASE_KEY] = {
            "exists": True,
            "value": 32,
            "reg_type": _FakeWinreg.REG_DWORD,
        }
        backup[win_cursor.LEGACY_BACKUP_ACCESSIBILITY_KEY] = {
            "exists": True,
            "value": 1,
            "reg_type": _FakeWinreg.REG_DWORD,
        }
        self.backup_path.write_text(json.dumps(backup, indent=2), encoding="utf-8")

        fake_reg = _FakeWinreg(
            {
                win_cursor.CURSORS_REG_PATH: {
                    "Arrow": (str(self.active_dir / "extended_48.cur"), _FakeWinreg.REG_SZ),
                    "Hand": (str(self.active_dir / "extended_48.cur"), _FakeWinreg.REG_SZ),
                    "CursorBaseSize": (48, _FakeWinreg.REG_DWORD),
                },
                win_cursor.ACCESSIBILITY_REG_PATH: {
                    "CursorSize": (2, _FakeWinreg.REG_DWORD),
                },
            }
        )
        fake_user32 = _FakeUser32()
        p_env, p_u32 = self._patch_env(fake_reg, fake_user32)
        with p_env, p_u32:
            ok, _msg = win_cursor.restore_extended_cursor_default()

        self.assertTrue(ok)
        self.assertEqual(
            fake_reg.store[win_cursor.CURSORS_REG_PATH]["CursorBaseSize"],
            (32, _FakeWinreg.REG_DWORD),
        )
        self.assertEqual(
            fake_reg.store[win_cursor.ACCESSIBILITY_REG_PATH]["CursorSize"],
            (1, _FakeWinreg.REG_DWORD),
        )
        self.assertEqual(
            fake_reg.store[win_cursor.CURSORS_REG_PATH]["Arrow"],
            (r"C:\Windows\Cursors\aero_arrow.cur", _FakeWinreg.REG_SZ),
        )
        saved = json.loads(self.backup_path.read_text(encoding="utf-8"))
        self.assertNotIn(win_cursor.LEGACY_BACKUP_CURSOR_BASE_KEY, saved)
        self.assertNotIn(win_cursor.LEGACY_BACKUP_ACCESSIBILITY_KEY, saved)
        self.assertEqual(
            [c[0] for c in fake_user32.spi_calls],
            [win_cursor.SPI_SETCURSORBASE, win_cursor.SPI_SETCURSORS],
        )

    def test_refresh_staged_extended_cursor_if_stale(self) -> None:
        src = self.data_dir / "bundled_48.cur"
        src.write_bytes(b"v110-cur-bytes")
        self.active_dir.mkdir(parents=True)
        staged = self.active_dir / "extended_48.cur"
        staged.write_bytes(b"v112-huge-multi-res-cur-bytes")

        fake_reg = _FakeWinreg()
        fake_user32 = _FakeUser32()
        p_env, p_u32 = self._patch_env(fake_reg, fake_user32)
        with p_env, p_u32:
            self.assertTrue(
                win_cursor.refresh_staged_extended_cursor_if_stale(
                    src, 48, reload_registry=False
                )
            )
            self.assertEqual(staged.read_bytes(), b"v110-cur-bytes")
            self.assertEqual(fake_user32.spi_calls, [])

            # Identical bytes -> no-op
            self.assertFalse(
                win_cursor.refresh_staged_extended_cursor_if_stale(
                    src, 48, reload_registry=True
                )
            )
            self.assertEqual(fake_user32.spi_calls, [])

            # Stale bytes with reload_registry=True -> replaces and reloads Registry
            staged.write_bytes(b"stale-again")
            self.assertTrue(
                win_cursor.refresh_staged_extended_cursor_if_stale(
                    src, 48, reload_registry=True
                )
            )
            self.assertEqual(staged.read_bytes(), b"v110-cur-bytes")
            self.assertEqual(
                fake_user32.spi_calls,
                [(win_cursor.SPI_SETCURSORS, 0, None, win_cursor.SPIF_SENDCHANGE)],
            )

    def test_apply_live_cursor_uses_direct_loadimage_without_copyimage(self) -> None:
        cur_file = self.data_dir / "sample.cur"
        cur_file.write_bytes(b"cur")
        fake_reg = _FakeWinreg()
        fake_user32 = _FakeUser32()
        p_env, p_u32 = self._patch_env(fake_reg, fake_user32)
        with p_env, p_u32:
            ok, err = win_cursor._apply_live_cursor(cur_file, 90)
        self.assertTrue(ok)
        self.assertEqual(err, "")
        self.assertEqual(len(fake_user32.load_calls), 2)
        self.assertEqual(len(fake_user32.set_calls), 2)
        self.assertEqual(fake_user32.destroy_calls, [])
        self.assertEqual(
            [c[1] for c in fake_user32.set_calls],
            [win_cursor.OCR_NORMAL, win_cursor.OCR_HAND],
        )
        self.assertEqual(
            [c[3:6] for c in fake_user32.load_calls],
            [
                (90, 90, win_cursor.LR_LOADFROMFILE),
                (90, 90, win_cursor.LR_LOADFROMFILE),
            ],
        )

        # Failed SetSystemCursor destroys the handle
        fail_user32 = _FakeUser32(fail_set_on_call=2)
        p_env2, p_u32_2 = self._patch_env(fake_reg, fail_user32)
        with p_env2, p_u32_2:
            ok, err = win_cursor._apply_live_cursor(cur_file, 48)
        self.assertFalse(ok)
        self.assertIn("Không đặt được", err)
        self.assertEqual(fail_user32.destroy_calls, [fail_user32.set_calls[1][0]])

        win_cursor_src = (PROJECT_ROOT / "app" / "win_cursor.py").read_text(encoding="utf-8")
        self.assertNotIn("CopyImage(", win_cursor_src)
        self.assertNotIn(".CopyImage", win_cursor_src)

    def test_main_window_wires_legacy_cleanup_before_applying_cursor(self) -> None:
        mw_src = (PROJECT_ROOT / "app" / "main_window.py").read_text(encoding="utf-8")
        idx_cleanup = mw_src.index("cleanup_legacy_cursor_base_size_if_needed()")
        idx_refresh = mw_src.index("refresh_staged_extended_cursor_if_stale(")
        idx_phoenix = mw_src.index("self._enable_phoenix_cursor(silent=True)")
        idx_ext = mw_src.index("apply_extended_live_size(")
        self.assertLess(idx_cleanup, idx_refresh)
        self.assertLess(idx_refresh, idx_phoenix)
        self.assertLess(idx_phoenix, idx_ext)


if __name__ == "__main__":
    unittest.main()
