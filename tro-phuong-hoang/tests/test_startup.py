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

    def test_build_startup_exec_parts(self) -> None:
        exe_cmd, exe_args, exe_dir = win_cursor.build_startup_exec_parts(self.exe_path)
        self.assertEqual(exe_cmd, str(self.exe_path.resolve()))
        self.assertEqual(exe_args, win_cursor.AUTOSTART_ARG)
        self.assertEqual(exe_dir, str(self.exe_path.resolve().parent))

        with mock.patch.object(
            win_cursor, "_resolve_wscript_path", return_value=str(self.fake_wscript)
        ):
            vbs_cmd, vbs_args, vbs_dir = win_cursor.build_startup_exec_parts(self.vbs_path)
            self.assertEqual(vbs_cmd, str(self.fake_wscript))
            self.assertEqual(vbs_args, f'"{self.vbs_path.resolve()}" {win_cursor.AUTOSTART_ARG}')
            self.assertEqual(vbs_dir, str(self.vbs_path.resolve().parent))

        py_file = self.tmp_dir / "main.py"
        py_file.write_text("pass\n", encoding="utf-8")
        fake_pyw = str(self.tmp_dir / "pythonw.exe")
        with mock.patch.object(win_cursor, "_resolve_pythonw_path", return_value=fake_pyw):
            py_cmd, py_args, py_dir = win_cursor.build_startup_exec_parts(py_file)
            self.assertEqual(py_cmd, fake_pyw)
            self.assertEqual(py_args, f'"{py_file.resolve()}" {win_cursor.AUTOSTART_ARG}')
            self.assertEqual(py_dir, str(py_file.resolve().parent))

    def test_build_startup_task_xml_escapes_and_uses_non_admin_logon_trigger(self) -> None:
        import xml.etree.ElementTree as ET

        special_dir = self.tmp_dir / "A & B Folder"
        special_dir.mkdir(parents=True, exist_ok=True)
        special_exe = special_dir / "TroPhuongHoang.exe"
        special_exe.write_bytes(b"MZ")
        user_id = r"PC&HOME\Dai"

        xml_text = win_cursor.build_startup_task_xml(special_exe, user_id)
        self.assertTrue(xml_text.startswith('<?xml version="1.0" encoding="UTF-16"?>'))
        root = ET.fromstring(xml_text)

        tags = {elem.tag.split("}")[-1]: (elem.text or "").strip() for elem in root.iter()}
        self.assertEqual(tags.get("UserId"), user_id)
        self.assertEqual(tags.get("LogonType"), "InteractiveToken")
        self.assertEqual(tags.get("RunLevel"), "LeastPrivilege")
        self.assertEqual(tags.get("DisallowStartIfOnBatteries"), "false")
        self.assertEqual(tags.get("StopIfGoingOnBatteries"), "false")
        self.assertEqual(tags.get("ExecutionTimeLimit"), "PT0S")
        self.assertEqual(tags.get("Priority"), "5")
        self.assertEqual(tags.get("Command"), str(special_exe.resolve()))
        self.assertEqual(tags.get("Arguments"), win_cursor.AUTOSTART_ARG)
        self.assertEqual(tags.get("WorkingDirectory"), str(special_dir.resolve()))

    def test_task_scheduler_create_query_delete_and_validation(self) -> None:
        recorded_xml: list[str] = []
        recorded_calls: list[list[str]] = []
        xml_state: dict[str, str] = {"xml": ""}

        def _fake_schtasks(args: list[str]) -> tuple[bool, str]:
            recorded_calls.append(list(args))
            if args[0] == "/Create":
                xml_path = Path(args[args.index("/XML") + 1])
                raw = xml_path.read_bytes()
                self.assertTrue(raw.startswith(b"\xff\xfe"), "Task XML must be written as UTF-16 LE BOM")
                text = raw.decode("utf-16")
                recorded_xml.append(text)
                xml_state["xml"] = text
                return True, "SUCCESS"
            if args[0] == "/Query":
                return (bool(xml_state["xml"]), xml_state["xml"])
            if args[0] == "/Delete":
                xml_state["xml"] = ""
                return True, "SUCCESS"
            return False, "UNKNOWN"

        with mock.patch.multiple(
            win_cursor,
            _IS_WINDOWS=True,
            _get_user_data_dir=lambda: self.tmp_dir,
            _get_current_windows_user_id=lambda: r"MYPC\User",
            _run_schtasks=_fake_schtasks,
        ):
            self.assertTrue(win_cursor.set_startup_task_enabled(True, self.exe_path))
            self.assertEqual(len(recorded_xml), 1)
            # Temp XML must be cleaned up
            self.assertEqual(list(self.tmp_dir.glob("*.xml")), [])
            self.assertTrue(win_cursor.is_startup_task_enabled(self.exe_path))
            # Wrong target rejected
            self.assertFalse(win_cursor.is_startup_task_enabled(self.other_exe))
            # Missing --autostart rejected
            xml_state["xml"] = recorded_xml[0].replace(
                f"<Arguments>{win_cursor.AUTOSTART_ARG}</Arguments>", ""
            )
            self.assertFalse(win_cursor.is_startup_task_enabled(self.exe_path))
            # Disabled task rejected
            xml_state["xml"] = recorded_xml[0].replace("<Enabled>true</Enabled>", "<Enabled>false</Enabled>", 1)
            self.assertFalse(win_cursor.is_startup_task_enabled(self.exe_path))
            # Delete clears task
            self.assertTrue(win_cursor.set_startup_task_enabled(False))
            self.assertFalse(win_cursor.is_startup_task_enabled(self.exe_path))

        self.assertEqual(recorded_calls[0][0], "/Create")
        self.assertEqual(recorded_calls[-2][0], "/Delete")
        self.assertEqual(recorded_calls[-1][0], "/Query")

    def test_set_startup_enabled_calls_task_and_falls_back_to_registry(self) -> None:
        fake_reg = _FakeWinreg()
        task_mock = mock.Mock(return_value=False)
        with (
            self._patch_win(fake_reg),
            mock.patch.object(win_cursor, "set_startup_task_enabled", task_mock),
        ):
            ok, _msg = win_cursor.set_startup_enabled(True, self.exe_path)
            self.assertTrue(ok)
            task_mock.assert_called_once_with(True, self.exe_path.resolve())
            self.assertTrue(win_cursor.is_startup_enabled(self.exe_path))

            task_mock.reset_mock()
            ok, _msg = win_cursor.set_startup_enabled(False, self.exe_path)
            self.assertTrue(ok)
            task_mock.assert_called_once_with(False)
            self.assertFalse(win_cursor.is_startup_enabled(self.exe_path))

    def test_is_startup_approved_reflects_registry(self) -> None:
        enabled = bytes([0x02] + [0x00] * 11)
        disabled = bytes([0x03] + [0x00] * 11)
        with self._patch_win(
            _FakeWinreg(
                {
                    win_cursor.STARTUP_APPROVED_RUN_PATH: {
                        win_cursor.RUN_VALUE_NAME: (enabled, _FakeWinreg.REG_BINARY)
                    }
                }
            )
        ):
            self.assertTrue(win_cursor.is_startup_approved())
        with self._patch_win(
            _FakeWinreg(
                {
                    win_cursor.STARTUP_APPROVED_RUN_PATH: {
                        win_cursor.RUN_VALUE_NAME: (disabled, _FakeWinreg.REG_BINARY)
                    }
                }
            )
        ):
            self.assertFalse(win_cursor.is_startup_approved())

    def test_installer_iss_has_bom_crlf_v1_1_3_and_task_cleanup(self) -> None:
        iss_path = PROJECT_ROOT / "installer" / "installer.iss"
        raw = iss_path.read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), "installer.iss must keep UTF-8 BOM")
        self.assertIn(b"\r\n", raw)
        self.assertEqual(raw.replace(b"\r\n", b"").count(b"\n"), 0)
        text = raw.decode("utf-8-sig")
        self.assertIn("AppVersion=1.1.3", text)
        self.assertIn("DeleteTroPhuongHoangTask", text)
        self.assertIn('/Delete /TN ""TroPhuongHoang"" /F', text)

    def test_async_single_pass_webp_loader_static_checks(self) -> None:
        mw_text = (PROJECT_ROOT / "app" / "main_window.py").read_text(encoding="utf-8")
        ov_text = (PROJECT_ROOT / "app" / "overlay.py").read_text(encoding="utf-8")
        self.assertIn("class WebpLoaderThread", ov_text)
        self.assertIn("def set_frames(", ov_text)
        self.assertIn("WebpLoaderThread(", mw_text)
        self.assertIn("self.overlay.set_frames(", mw_text)
        self.assertNotIn("self.overlay.load_pack(GIRL_WEBP_PATH)", mw_text)


if __name__ == "__main__":
    unittest.main()
