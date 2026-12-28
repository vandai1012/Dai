"""Unit tests for HiDPI multi-resolution extended cursors, Lanczos hero pointers, and direct LoadImageW."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app import config, cur_codec, win_cursor  # noqa: E402


class _FakeDirectUser32:
    def __init__(self, fail_set_on_ocr: int | None = None) -> None:
        self.load_calls: list[tuple[str, int, int, int, int]] = []
        self.set_calls: list[tuple[int, int]] = []
        self.destroyed: list[int] = []
        self._next_handle = 100
        self._fail_set_on_ocr = fail_set_on_ocr

    def LoadImageW(self, _hinst, path: str, img_type: int, cx: int, cy: int, flags: int) -> int:
        self._next_handle += 1
        self.load_calls.append((path, img_type, cx, cy, flags))
        return self._next_handle

    def SetSystemCursor(self, h_cur: int, ocr_id: int) -> bool:
        self.set_calls.append((h_cur, ocr_id))
        return ocr_id != self._fail_set_on_ocr

    def DestroyCursor(self, h_cur: int) -> bool:
        self.destroyed.append(h_cur)
        return True

    def CopyImage(self, *_args, **_kwargs):
        raise AssertionError("CopyImage must never be called by _apply_live_cursor")


class CursorQualityTests(unittest.TestCase):
    def test_all_15_extended_cursors_are_multires_hidpi(self) -> None:
        cur_dir = PROJECT_ROOT / "assets" / "extended_cursors" / "cursors"
        cur_files = sorted(cur_dir.glob("*.cur"))
        self.assertEqual(len(cur_files), 15)

        expected_sizes = list(cur_codec.EXTENDED_HIDPI_SIZES)
        for cur_file in cur_files:
            entries = cur_codec.parse_cur_entries(cur_file.read_bytes())
            self.assertEqual([e.width for e in entries], expected_sizes, cur_file.name)
            self.assertEqual([e.height for e in entries], expected_sizes, cur_file.name)
            for entry in entries:
                sz = entry.width
                self.assertEqual(entry.is_png, sz > cur_codec.DIB_MAX_SIZE, f"{cur_file.name}@{sz}")
                expected_hot = max(0, min(sz - 1, round(28 * sz / 512)))
                self.assertEqual(
                    (entry.hotspot_x, entry.hotspot_y),
                    (expected_hot, expected_hot),
                    f"{cur_file.name}@{sz}",
                )

    def test_render_hero_cursors_lanczos_dib_and_cache(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cache_dir = Path(td)
            for preset in config.POINTER_PRESETS:
                slug = preset["slug"]
                src_cur = PROJECT_ROOT / "assets" / "pointers" / slug / "cursor_256.cur"
                ref = cur_codec.parse_cur_entries(src_cur.read_bytes())[0]

                first_path: Path | None = None
                for sz in (48, 90, 180, 240):
                    rendered = win_cursor.render_hero_cursor_for_size(
                        src_cur, sz, cache_dir=cache_dir
                    )
                    self.assertTrue(rendered.is_file())
                    entries = cur_codec.parse_cur_entries(rendered.read_bytes())
                    self.assertEqual(len(entries), 1)
                    entry = entries[0]
                    self.assertFalse(entry.is_png)
                    self.assertEqual((entry.width, entry.height), (sz, sz))
                    expected_hx = max(0, min(sz - 1, round(ref.hotspot_x * sz / ref.width)))
                    expected_hy = max(0, min(sz - 1, round(ref.hotspot_y * sz / ref.height)))
                    self.assertEqual((entry.hotspot_x, entry.hotspot_y), (expected_hx, expected_hy))

                    decoded = cur_codec.decode_cur_entry_to_rgba(entry)
                    self.assertEqual(decoded.size, (sz, sz))
                    self.assertIsNotNone(decoded.getbbox())

                    if sz == 90:
                        first_path = rendered

                assert first_path is not None
                mtime_before = first_path.stat().st_mtime_ns
                second = win_cursor.render_hero_cursor_for_size(
                    src_cur, 90, cache_dir=cache_dir
                )
                self.assertEqual(second, first_path)
                self.assertEqual(second.stat().st_mtime_ns, mtime_before)

    def test_apply_live_cursor_uses_direct_loadimage_without_copyimage(self) -> None:
        fake = _FakeDirectUser32()
        dummy_path = Path(__file__)
        with mock.patch.multiple(win_cursor, create=True, _IS_WINDOWS=True, _user32=fake):
            ok, msg = win_cursor._apply_live_cursor(dummy_path, 0)
            self.assertTrue(ok, msg)
            self.assertEqual(len(fake.load_calls), 2)
            self.assertEqual(
                [c[1:] for c in fake.load_calls],
                [
                    (win_cursor.IMAGE_CURSOR, 0, 0, win_cursor.LR_LOADFROMFILE),
                    (win_cursor.IMAGE_CURSOR, 0, 0, win_cursor.LR_LOADFROMFILE),
                ],
            )
            self.assertEqual(
                [c[1] for c in fake.set_calls],
                [win_cursor.OCR_NORMAL, win_cursor.OCR_HAND],
            )
            self.assertEqual(fake.destroyed, [])

        # Failed SetSystemCursor must destroy the loaded handle
        fake_fail = _FakeDirectUser32(fail_set_on_ocr=win_cursor.OCR_HAND)
        with (
            mock.patch.multiple(win_cursor, create=True, _IS_WINDOWS=True, _user32=fake_fail),
            mock.patch.object(win_cursor.ctypes, "get_last_error", create=True, return_value=87),
        ):
            ok, _msg = win_cursor._apply_live_cursor(dummy_path, 0)
            self.assertFalse(ok)
            self.assertEqual(len(fake_fail.destroyed), 1)
            self.assertEqual(fake_fail.destroyed[0], fake_fail.set_calls[-1][0])

    def test_apply_phoenix_cursor_loads_rendered_dib_at_zero_size(self) -> None:
        fake = _FakeDirectUser32()
        src_cur = PROJECT_ROOT / "assets" / "pointers" / "phuong_hoang_3" / "cursor_256.cur"
        with tempfile.TemporaryDirectory() as td:
            data_dir = Path(td)
            with mock.patch.multiple(
                win_cursor,
                create=True,
                _IS_WINDOWS=True,
                _user32=fake,
                _get_user_data_dir=lambda: data_dir,
            ):
                ok, msg = win_cursor.apply_phoenix_cursor(src_cur, 90)
                self.assertTrue(ok, msg)
                self.assertEqual(len(fake.load_calls), 2)
                loaded_path = Path(fake.load_calls[0][0])
                self.assertNotEqual(loaded_path.resolve(), src_cur.resolve())
                self.assertTrue(loaded_path.is_file())
                self.assertEqual(fake.load_calls[0][2], 0)
                self.assertEqual(fake.load_calls[0][3], 0)
                entries = cur_codec.parse_cur_entries(loaded_path.read_bytes())
                self.assertEqual((entries[0].width, entries[0].height), (90, 90))
                self.assertFalse(entries[0].is_png)

    def test_installer_iss_has_utf8_bom_and_v1_1_2(self) -> None:
        iss_path = PROJECT_ROOT / "installer" / "installer.iss"
        raw = iss_path.read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), "installer.iss must keep UTF-8 BOM")
        text = raw.decode("utf-8-sig")
        self.assertIn("AppVersion=1.1.2", text)


if __name__ == "__main__":
    unittest.main()
