"""Unit tests for Windows auto-startup registration, validation, and dev launcher."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app import config as app_config  # noqa: E402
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

    def SetValueEx(self, key: _FakeKey, name: str, reserved: int, reg_type: int, value: object) -> None:
        self.store.setdefault(key.path, {})[name] = (value, reg_type)

    def DeleteValue(self, key: _FakeKey, name: str) -> None:
        bucket = self.store.get(key.path, {})
        if name not in bucket:
            raise FileNotFoundError(name)
        del bucket[name]


class StartupLogicTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_dir = Path(self._tmp.name)
        self.exe_path = self.tmp_dir / "TroPhuongHoang.exe"
        self.exe_path.write_bytes(b"MZ")
        self.other_exe = self.tmp_dir / "old_dir" / "TroPhuongHoang.exe"
        self.other_exe.parent.mkdir(parents=True, exist_ok=True)
        self.other_exe.write_bytes(b"MZ")
        self.vbs_path = self.tmp_dir / "Chay_Chuot_Dong.vbs"
        self.vbs_path.write_text("' launcher\n", encoding="utf-8")
        self.fake_wscript = self.tmp_dir / "System32" / "wscript.exe"
        self.fake_wscript.parent.mkdir(parents=True, exist_ok=True)
        self.fake_wscript.write_bytes(b"MZ")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _patch_win(self, fake_reg: _FakeWinreg):
        return mock.patch.multiple(
            win_cursor,
            winreg=fake_reg,
            _IS_WINDOWS=True,
        )

    def test_split_windows_cmdline_preserves_backslashes_and_spaces(self) -> None:
        cmd = r'"C:\Users\Dai\chuot mt\Chay_Chuot_Dong.vbs" --autostart'
        self.assertEqual(
            win_cursor._split_windows_cmdline(cmd),
            [r"C:\Users\Dai\chuot mt\Chay_Chuot_Dong.vbs", "--autostart"],
        )
        cmd2 = r'wscript.exe "C:\Users\Dai\chuot mt\Chay_Chuot_Dong.vbs" --autostart'
        self.assertEqual(
            win_cursor._split_windows_cmdline(cmd2),
            ["wscript.exe", r"C:\Users\Dai\chuot mt\Chay_Chuot_Dong.vbs", "--autostart"],
        )

    def test_set_startup_creates_missing_run_key_and_cleans_legacy(self) -> None:
        fake_reg = _FakeWinreg()
        with self._patch_win(fake_reg):
            ok, _msg = win_cursor.set_startup_enabled(True, self.exe_path)
            self.assertTrue(ok)
            run_vals = fake_reg.store[win_cursor.RUN_KEY_PATH]
            self.assertIn(win_cursor.RUN_VALUE_NAME, run_vals)
            self.assertNotIn(win_cursor.OLD_RUN_VALUE_NAME, run_vals)
            self.assertEqual(
                run_vals[win_cursor.RUN_VALUE_NAME][0],
                f'"{self.exe_path.resolve()}" --autostart',
            )
            self.assertTrue(win_cursor.is_startup_enabled(self.exe_path))

    def test_legacy_only_entry_is_rejected_and_cleaned(self) -> None:
        fake_reg = _FakeWinreg(
            {
                win_cursor.RUN_KEY_PATH: {
                    win_cursor.OLD_RUN_VALUE_NAME: (f'"{self.exe_path.resolve()}" --autostart', _FakeWinreg.REG_SZ)
                }
            }
        )
        with self._patch_win(fake_reg):
            self.assertFalse(win_cursor.is_startup_enabled())
            self.assertFalse(win_cursor.is_startup_enabled(self.exe_path))
            ok, _ = win_cursor.set_startup_enabled(True, self.exe_path)
            self.assertTrue(ok)
            self.assertNotIn(win_cursor.OLD_RUN_VALUE_NAME, fake_reg.store[win_cursor.RUN_KEY_PATH])
            self.assertTrue(win_cursor.is_startup_enabled(self.exe_path))

    def test_is_startup_enabled_rejects_missing_wrong_path_or_missing_flag(self) -> None:
        missing_exe = self.tmp_dir / "deleted.exe"
        cases = [
            f'"{missing_exe}" --autostart',
            f'"{self.other_exe.resolve()}" --autostart',
            f'"{self.exe_path.resolve()}"',
        ]
        for cmd in cases:
            with self.subTest(cmd=cmd):
                fake_reg = _FakeWinreg(
                    {win_cursor.RUN_KEY_PATH: {win_cursor.RUN_VALUE_NAME: (cmd, _FakeWinreg.REG_SZ)}}
                )
                with self._patch_win(fake_reg):
                    self.assertFalse(win_cursor.is_startup_enabled(self.exe_path))

    def test_vbs_requires_absolute_wscript_path(self) -> None:
        rel_cmd = f'wscript.exe "{self.vbs_path.resolve()}" --autostart'
        fake_reg = _FakeWinreg(
            {win_cursor.RUN_KEY_PATH: {win_cursor.RUN_VALUE_NAME: (rel_cmd, _FakeWinreg.REG_SZ)}}
        )
        with self._patch_win(fake_reg):
            self.assertFalse(win_cursor.is_startup_enabled(self.vbs_path))

        with (
            self._patch_win(fake_reg),
            mock.patch.object(win_cursor, "_resolve_wscript_path", return_value=str(self.fake_wscript)),
        ):
            ok, _ = win_cursor.set_startup_enabled(True, self.vbs_path)
            self.assertTrue(ok)
            stored_cmd = fake_reg.store[win_cursor.RUN_KEY_PATH][win_cursor.RUN_VALUE_NAME][0]
            self.assertEqual(
                stored_cmd,
                f'"{self.fake_wscript}" "{self.vbs_path.resolve()}" --autostart',
            )
            self.assertTrue(win_cursor.is_startup_enabled(self.vbs_path))

    def test_startup_approved_disabled_is_detected_and_reenabled(self) -> None:
        disabled = bytes([0x03] + [0x00] * 11)
        fake_reg = _FakeWinreg(
            {
                win_cursor.RUN_KEY_PATH: {
                    win_cursor.RUN_VALUE_NAME: (
                        f'"{self.exe_path.resolve()}" --autostart',
                        _FakeWinreg.REG_SZ,
                    )
                },
                win_cursor.STARTUP_APPROVED_RUN_PATH: {
                    win_cursor.RUN_VALUE_NAME: (disabled, _FakeWinreg.REG_BINARY),
                    win_cursor.OLD_RUN_VALUE_NAME: (disabled, _FakeWinreg.REG_BINARY),
                },
            }
        )
        with self._patch_win(fake_reg):
            self.assertFalse(win_cursor.is_startup_enabled(self.exe_path))
            ok, _ = win_cursor.set_startup_enabled(True, self.exe_path)
            self.assertTrue(ok)
            approved = fake_reg.store[win_cursor.STARTUP_APPROVED_RUN_PATH]
            self.assertNotIn(win_cursor.OLD_RUN_VALUE_NAME, approved)
            self.assertEqual(approved[win_cursor.RUN_VALUE_NAME][0][0], 0x02)
            self.assertTrue(win_cursor.is_startup_enabled(self.exe_path))

    def test_set_startup_rejects_nonexistent_target_without_writing(self) -> None:
        fake_reg = _FakeWinreg()
        missing = self.tmp_dir / "does_not_exist.exe"
        with self._patch_win(fake_reg):
            ok, msg = win_cursor.set_startup_enabled(True, missing)
            self.assertFalse(ok)
            self.assertIn("Không tìm thấy", msg)
            self.assertEqual(fake_reg.store, {})

    def test_disable_startup_removes_current_and_legacy_entries(self) -> None:
        enabled_bytes = bytes([0x02] + [0x00] * 11)
        fake_reg = _FakeWinreg(
            {
                win_cursor.RUN_KEY_PATH: {
                    win_cursor.RUN_VALUE_NAME: (f'"{self.exe_path.resolve()}" --autostart', _FakeWinreg.REG_SZ),
                    win_cursor.OLD_RUN_VALUE_NAME: (f'"{self.exe_path.resolve()}"', _FakeWinreg.REG_SZ),
                },
                win_cursor.STARTUP_APPROVED_RUN_PATH: {
                    win_cursor.RUN_VALUE_NAME: (enabled_bytes, _FakeWinreg.REG_BINARY),
                    win_cursor.OLD_RUN_VALUE_NAME: (enabled_bytes, _FakeWinreg.REG_BINARY),
                },
            }
        )
        with self._patch_win(fake_reg):
            ok, _ = win_cursor.set_startup_enabled(False, self.exe_path)
            self.assertTrue(ok)
            self.assertEqual(fake_reg.store[win_cursor.RUN_KEY_PATH], {})
            self.assertEqual(fake_reg.store[win_cursor.STARTUP_APPROVED_RUN_PATH], {})

    def test_vbs_launcher_static_checks(self) -> None:
        vbs_file = PROJECT_ROOT / "Chay_Chuot_Dong.vbs"
        text = vbs_file.read_text(encoding="utf-8")
        self.assertIn("FindPythonW", text)
        self.assertIn(r"\WindowsApps", text)
        self.assertIn("WScript.Arguments", text)
        self.assertNotIn(".Exec(", text)

    def test_get_startup_target_dev_fallback(self) -> None:
        fake_vbs = self.tmp_dir / "missing_launcher.vbs"
        with (
            mock.patch.object(app_config, "IS_FROZEN", False),
            mock.patch.object(app_config, "PROJECT_ROOT", self.tmp_dir),
            mock.patch.object(app_config, "VBS_LAUNCHER_PATH", fake_vbs),
        ):
            self.assertEqual(
                app_config.get_startup_target(),
                (self.tmp_dir / "app" / "main.py").resolve(),
            )
            fake_vbs.write_text("' ok\n", encoding="utf-8")
            self.assertEqual(app_config.get_startup_target(), fake_vbs.resolve())


if __name__ == "__main__":
    unittest.main()
