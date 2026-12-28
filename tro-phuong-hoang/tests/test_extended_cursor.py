"""Unit tests for persistent extended cursor 48px sizing (CursorBaseSize & Accessibility CursorSize)."""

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

    def SetValueEx(self, key: _FakeKey, name: str, reserved: int, reg_type: int, value: object) -> None:
        self.store.setdefault(key.path, {})[name] = (value, reg_type)

    def DeleteValue(self, key: _FakeKey, name: str) -> None:
        bucket = self.store.get(key.path, {})
        if name not in bucket:
            raise FileNotFoundError(name)
        del bucket[name]


class _FakeUser32:
    def __init__(self) -> None:
        self.spi_calls: list[tuple[int, int, int | None, int]] = []

    def SystemParametersInfoW(self, action: int, ui_param: int, pv_param, f_win_ini: int) -> bool:
        val = None
        if pv_param is not None:
            val = pv_param.value if hasattr(pv_param, "value") else int(pv_param)
        self.spi_calls.append((action, ui_param, val, f_win_ini))
        return True


class ExtendedCursorPersistenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_dir = Path(self._tmp.name)
        self.data_dir = self.tmp_dir / "appdata"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.src_cur = self.tmp_dir / "meo_cam_48.cur"
        self.src_cur.write_bytes(b"\x00\x00\x02\x00\x01\x00")
        self.fake_user32 = _FakeUser32()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _patch_env(self, fake_reg: _FakeWinreg):
        return mock.patch.multiple(
            win_cursor,
            create=True,
            winreg=fake_reg,
            _IS_WINDOWS=True,
            _user32=self.fake_user32,
            _get_user_data_dir=lambda: self.data_dir,
            _apply_live_cursor=mock.Mock(return_value=(True, "")),
        )

    def test_cursor_px_to_accessibility_level(self) -> None:
        self.assertEqual(win_cursor._cursor_px_to_accessibility_level(32), 1)
        self.assertEqual(win_cursor._cursor_px_to_accessibility_level(48), 2)
        self.assertEqual(win_cursor._cursor_px_to_accessibility_level(64), 3)
        self.assertEqual(win_cursor._cursor_px_to_accessibility_level(1), 1)
        self.assertEqual(win_cursor._cursor_px_to_accessibility_level(500), 15)

    def test_apply_persists_cursor_base_size_and_accessibility_level(self) -> None:
        fake_reg = _FakeWinreg(
            {
                win_cursor.CURSORS_REG_PATH: {
                    "Arrow": (r"C:\Windows\cursors\aero_arrow.cur", _FakeWinreg.REG_SZ),
                    "Hand": (r"C:\Windows\cursors\aero_link.cur", _FakeWinreg.REG_SZ),
                    "Scheme Source": (2, _FakeWinreg.REG_DWORD),
                    "CursorBaseSize": (32, _FakeWinreg.REG_DWORD),
                },
                win_cursor.ACCESSIBILITY_REG_PATH: {
                    win_cursor.ACCESSIBILITY_CURSOR_SIZE_VALUE: (1, _FakeWinreg.REG_DWORD),
                },
            }
        )
        with self._patch_env(fake_reg):
            ok, _msg = win_cursor.apply_extended_persistent_cursor(self.src_cur, 48)
            self.assertTrue(ok)

            staged = self.data_dir / "active" / "extended_48.cur"
            self.assertTrue(staged.is_file())

            cur_reg = fake_reg.store[win_cursor.CURSORS_REG_PATH]
            self.assertEqual(cur_reg["Arrow"], (str(staged), _FakeWinreg.REG_SZ))
            self.assertEqual(cur_reg["Hand"], (str(staged), _FakeWinreg.REG_SZ))
            self.assertEqual(cur_reg["Scheme Source"], (1, _FakeWinreg.REG_DWORD))
            self.assertEqual(cur_reg["CursorBaseSize"], (48, _FakeWinreg.REG_DWORD))

            acc_reg = fake_reg.store[win_cursor.ACCESSIBILITY_REG_PATH]
            self.assertEqual(
                acc_reg[win_cursor.ACCESSIBILITY_CURSOR_SIZE_VALUE],
                (2, _FakeWinreg.REG_DWORD),
            )

            self.assertIn(
                (win_cursor.SPI_SETCURSORBASE, 0, 48, win_cursor.SPIF_PERSIST_FLAGS),
                self.fake_user32.spi_calls,
            )
            self.assertIn(
                (win_cursor.SPI_SETCURSORS, 0, None, win_cursor.SPIF_SENDCHANGE),
                self.fake_user32.spi_calls,
            )
            win_cursor._apply_live_cursor.assert_not_called()

            backup = json.loads((self.data_dir / "backup_cursors.json").read_text(encoding="utf-8"))
            self.assertEqual(backup["CursorBaseSize"]["value"], 32)
            self.assertEqual(backup[win_cursor.BACKUP_ACCESSIBILITY_KEY]["value"], 1)
            self.assertTrue(win_cursor.is_extended_cursor_size_persisted(48, self.src_cur))

    def test_apply_falls_back_to_live_cursor_when_spi_fails(self) -> None:
        fake_reg = _FakeWinreg({win_cursor.CURSORS_REG_PATH: {}})

        class _FailingBaseUser32(_FakeUser32):
            def SystemParametersInfoW(self, action: int, ui_param: int, pv_param, f_win_ini: int) -> bool:
                super().SystemParametersInfoW(action, ui_param, pv_param, f_win_ini)
                return action != win_cursor.SPI_SETCURSORBASE

        failing_user32 = _FailingBaseUser32()
        with mock.patch.multiple(
            win_cursor,
            create=True,
            winreg=fake_reg,
            _IS_WINDOWS=True,
            _user32=failing_user32,
            _get_user_data_dir=lambda: self.data_dir,
            _apply_live_cursor=mock.Mock(return_value=(True, "")),
        ):
            ok, _msg = win_cursor.apply_extended_persistent_cursor(self.src_cur, 48)
            self.assertTrue(ok)
            staged = self.data_dir / "active" / "extended_48.cur"
            win_cursor._apply_live_cursor.assert_called_once_with(staged, 48)

    def test_is_extended_cursor_size_persisted_detects_stale_staged_cur(self) -> None:
        staged = self.data_dir / "active" / "extended_48.cur"
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(b"\x00\x00\x02\x00\x01\x00OLD")
        fake_reg = _FakeWinreg(
            {
                win_cursor.CURSORS_REG_PATH: {
                    "Arrow": (str(staged), _FakeWinreg.REG_SZ),
                    "CursorBaseSize": (48, _FakeWinreg.REG_DWORD),
                },
                win_cursor.ACCESSIBILITY_REG_PATH: {
                    win_cursor.ACCESSIBILITY_CURSOR_SIZE_VALUE: (2, _FakeWinreg.REG_DWORD)
                },
            }
        )
        with self._patch_env(fake_reg):
            self.assertFalse(win_cursor.is_extended_cursor_size_persisted(48, self.src_cur))
            ok, _msg = win_cursor.apply_extended_persistent_cursor(self.src_cur, 48)
            self.assertTrue(ok)
            self.assertTrue(win_cursor.is_extended_cursor_size_persisted(48, self.src_cur))

    def test_backup_merges_missing_size_keys_into_legacy_backup(self) -> None:
        backup_path = self.data_dir / "backup_cursors.json"
        legacy_backup = {
            "Arrow": {"exists": True, "value": r"C:\orig_arrow.cur", "reg_type": 1},
            "Hand": {"exists": True, "value": r"C:\orig_hand.cur", "reg_type": 1},
            "Scheme Source": {"exists": True, "value": 2, "reg_type": 4},
        }
        backup_path.write_text(json.dumps(legacy_backup), encoding="utf-8")

        fake_reg = _FakeWinreg(
            {
                win_cursor.CURSORS_REG_PATH: {
                    "Arrow": (r"C:\overwritten_extended.cur", _FakeWinreg.REG_SZ),
                    "Hand": (r"C:\overwritten_extended.cur", _FakeWinreg.REG_SZ),
                    "Scheme Source": (1, _FakeWinreg.REG_DWORD),
                    "CursorBaseSize": (32, _FakeWinreg.REG_DWORD),
                },
                win_cursor.ACCESSIBILITY_REG_PATH: {
                    win_cursor.ACCESSIBILITY_CURSOR_SIZE_VALUE: (1, _FakeWinreg.REG_DWORD),
                },
            }
        )
        with self._patch_env(fake_reg):
            win_cursor._backup_registry_once()

        merged = json.loads(backup_path.read_text(encoding="utf-8"))
        # Existing original entries must never be overwritten
        self.assertEqual(merged["Arrow"]["value"], r"C:\orig_arrow.cur")
        self.assertEqual(merged["Hand"]["value"], r"C:\orig_hand.cur")
        self.assertEqual(merged["Scheme Source"]["value"], 2)
        # Newly added size keys must be snapshotted
        self.assertEqual(merged["CursorBaseSize"], {"exists": True, "value": 32, "reg_type": 4})
        self.assertEqual(
            merged[win_cursor.BACKUP_ACCESSIBILITY_KEY],
            {"exists": True, "value": 1, "reg_type": 4},
        )

    def test_restore_restores_original_or_absent_cursor_base_size(self) -> None:
        # Case 1: CursorBaseSize originally existed (32) and Accessibility CursorSize existed (1)
        fake_reg = _FakeWinreg(
            {
                win_cursor.CURSORS_REG_PATH: {
                    "Arrow": (r"C:\orig_arrow.cur", _FakeWinreg.REG_SZ),
                    "CursorBaseSize": (32, _FakeWinreg.REG_DWORD),
                },
                win_cursor.ACCESSIBILITY_REG_PATH: {
                    win_cursor.ACCESSIBILITY_CURSOR_SIZE_VALUE: (1, _FakeWinreg.REG_DWORD),
                },
            }
        )
        with self._patch_env(fake_reg):
            ok, _ = win_cursor.apply_extended_persistent_cursor(self.src_cur, 48)
            self.assertTrue(ok)
            self.fake_user32.spi_calls.clear()

            ok, _ = win_cursor.restore_extended_cursor_default()
            self.assertTrue(ok)
            self.assertEqual(
                fake_reg.store[win_cursor.CURSORS_REG_PATH]["Arrow"],
                (r"C:\orig_arrow.cur", _FakeWinreg.REG_SZ),
            )
            self.assertEqual(
                fake_reg.store[win_cursor.CURSORS_REG_PATH]["CursorBaseSize"],
                (32, _FakeWinreg.REG_DWORD),
            )
            self.assertEqual(
                fake_reg.store[win_cursor.ACCESSIBILITY_REG_PATH][
                    win_cursor.ACCESSIBILITY_CURSOR_SIZE_VALUE
                ],
                (1, _FakeWinreg.REG_DWORD),
            )
            self.assertEqual(
                self.fake_user32.spi_calls[0],
                (win_cursor.SPI_SETCURSORBASE, 0, 32, win_cursor.SPIF_SENDCHANGE),
            )

        # Case 2: CursorBaseSize and Accessibility CursorSize originally absent
        (self.data_dir / "backup_cursors.json").unlink()
        self.fake_user32.spi_calls.clear()
        fake_reg2 = _FakeWinreg({win_cursor.CURSORS_REG_PATH: {}})
        with self._patch_env(fake_reg2):
            ok, _ = win_cursor.apply_extended_persistent_cursor(self.src_cur, 48)
            self.assertTrue(ok)
            self.fake_user32.spi_calls.clear()

            ok, _ = win_cursor.restore_extended_cursor_default()
            self.assertTrue(ok)
            self.assertNotIn("CursorBaseSize", fake_reg2.store[win_cursor.CURSORS_REG_PATH])
            self.assertNotIn(
                win_cursor.ACCESSIBILITY_CURSOR_SIZE_VALUE,
                fake_reg2.store.get(win_cursor.ACCESSIBILITY_REG_PATH, {}),
            )
            self.assertEqual(
                self.fake_user32.spi_calls[0],
                (win_cursor.SPI_SETCURSORBASE, 0, 32, win_cursor.SPIF_SENDCHANGE),
            )

    def test_is_extended_cursor_size_persisted_checks_all_fields(self) -> None:
        staged = self.data_dir / "active" / "extended_48.cur"
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(b"\x00\x00\x02\x00\x01\x00")

        # Missing CursorBaseSize -> False
        reg_missing_base = _FakeWinreg(
            {
                win_cursor.CURSORS_REG_PATH: {"Arrow": (str(staged), _FakeWinreg.REG_SZ)},
                win_cursor.ACCESSIBILITY_REG_PATH: {
                    win_cursor.ACCESSIBILITY_CURSOR_SIZE_VALUE: (2, _FakeWinreg.REG_DWORD)
                },
            }
        )
        with self._patch_env(reg_missing_base):
            self.assertFalse(win_cursor.is_extended_cursor_size_persisted(48))

        # CursorBaseSize == 32 -> False
        reg_32 = _FakeWinreg(
            {
                win_cursor.CURSORS_REG_PATH: {
                    "Arrow": (str(staged), _FakeWinreg.REG_SZ),
                    "CursorBaseSize": (32, _FakeWinreg.REG_DWORD),
                },
                win_cursor.ACCESSIBILITY_REG_PATH: {
                    win_cursor.ACCESSIBILITY_CURSOR_SIZE_VALUE: (2, _FakeWinreg.REG_DWORD)
                },
            }
        )
        with self._patch_env(reg_32):
            self.assertFalse(win_cursor.is_extended_cursor_size_persisted(48))

        # Accessibility CursorSize == 1 -> False
        reg_acc_1 = _FakeWinreg(
            {
                win_cursor.CURSORS_REG_PATH: {
                    "Arrow": (str(staged), _FakeWinreg.REG_SZ),
                    "CursorBaseSize": (48, _FakeWinreg.REG_DWORD),
                },
                win_cursor.ACCESSIBILITY_REG_PATH: {
                    win_cursor.ACCESSIBILITY_CURSOR_SIZE_VALUE: (1, _FakeWinreg.REG_DWORD)
                },
            }
        )
        with self._patch_env(reg_acc_1):
            self.assertFalse(win_cursor.is_extended_cursor_size_persisted(48))

        # Valid 48px persistence -> True
        reg_ok = _FakeWinreg(
            {
                win_cursor.CURSORS_REG_PATH: {
                    "Arrow": (str(staged), _FakeWinreg.REG_SZ),
                    "CursorBaseSize": (48, _FakeWinreg.REG_DWORD),
                },
                win_cursor.ACCESSIBILITY_REG_PATH: {
                    win_cursor.ACCESSIBILITY_CURSOR_SIZE_VALUE: (2, _FakeWinreg.REG_DWORD)
                },
            }
        )
        with self._patch_env(reg_ok):
            self.assertTrue(win_cursor.is_extended_cursor_size_persisted(48))


if __name__ == "__main__":
    unittest.main()
