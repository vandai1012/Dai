"""Kiểm thử đơn vị, nhị phân .cur/.ico, WinCursorManager giả lập, tài nguyên và GUI smoke test."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import struct
import tempfile
import tkinter as tk
from typing import Any
import unittest
import zlib

from core.animals import (
    ANIMALS,
    CATEGORY_CUTE,
    CATEGORY_MYTHICAL,
    DEFAULT_SIZE,
    PREVIEW_SIZES,
    SUPPORTED_SIZES,
    get_animal_by_id,
    get_animals_by_category,
    hotspot_for_size,
)
from core.cur_format import (
    BITMAPINFOHEADER_STRUCT,
    ICONDIRENTRY_STRUCT,
    ICONDIR_STRUCT,
    encode_cur,
    encode_ico,
    parse_cur_bytes,
    validate_cur_file,
)
from core.paths import get_cursor_path, get_icon_ico_path, get_icon_png_path, get_preview_path
from core.win_cursor import (
    REG_DWORD,
    REG_SZ,
    SPIF_PERSIST_FLAGS,
    WinCursorManager,
)

HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


class FakeWin32Adapter:
    """Adapter giả lập Registry và Win32 API để kiểm thử đầy đủ logic trên Linux."""

    is_supported = True

    def __init__(self, initial_registry: dict[str, tuple[Any, int]] | None = None) -> None:
        self.registry: dict[str, tuple[Any, int]] = dict(initial_registry or {})
        self.reload_calls: list[int] = []
        self.loaded_cursors: list[tuple[str, int, int, int]] = []
        self.set_cursor_calls: list[tuple[int, int]] = []
        self.destroyed_cursors: list[int] = []
        self._next_handle = 1001
        self.fail_set_cursor_ocr: set[int] = set()
        self.fail_reload = False

    def read_cursor_value(self, name: str) -> dict[str, Any]:
        if name in self.registry:
            val, reg_type = self.registry[name]
            return {"exists": True, "value": val, "reg_type": reg_type}
        return {"exists": False, "value": None, "reg_type": REG_DWORD if name == "Scheme Source" else REG_SZ}

    def write_cursor_value(self, name: str, value: Any, reg_type: int) -> None:
        self.registry[name] = (value, int(reg_type))

    def delete_cursor_value(self, name: str) -> None:
        self.registry.pop(name, None)

    def reload_system_cursors(self, flags: int) -> bool:
        self.reload_calls.append(flags)
        return not self.fail_reload

    def load_cursor_from_file(self, path: str, width: int, height: int) -> int | None:
        handle = self._next_handle
        self._next_handle += 1
        self.loaded_cursors.append((path, width, height, handle))
        return handle

    def set_system_cursor(self, hcursor: int, ocr_id: int) -> bool:
        self.set_cursor_calls.append((hcursor, ocr_id))
        return ocr_id not in self.fail_set_cursor_ocr

    def destroy_cursor(self, hcursor: int) -> bool:
        self.destroyed_cursors.append(hcursor)
        return True


class TestAnimalsCatalog(unittest.TestCase):
    def test_fifteen_unique_animals_and_categories(self) -> None:
        self.assertEqual(len(ANIMALS), 15)
        self.assertEqual(len(get_animals_by_category(CATEGORY_CUTE)), 10)
        self.assertEqual(len(get_animals_by_category(CATEGORY_MYTHICAL)), 5)
        ids = [a.id for a in ANIMALS]
        self.assertEqual(len(ids), len(set(ids)))

        for animal in ANIMALS:
            self.assertTrue(animal.name.strip())
            self.assertTrue(animal.tagline.strip())
            self.assertTrue(animal.description.strip())
            self.assertIn(animal.category, (CATEGORY_CUTE, CATEGORY_MYTHICAL))
            self.assertRegex(animal.accent, HEX_COLOR_RE)
            self.assertRegex(animal.card_bg, HEX_COLOR_RE)
            self.assertRegex(animal.pointer_color, HEX_COLOR_RE)
            self.assertEqual(get_animal_by_id(animal.id), animal)

        self.assertIsNone(get_animal_by_id("khong_ton_tai"))

    def test_hotspots_within_bounds(self) -> None:
        for size in SUPPORTED_SIZES:
            hx, hy = hotspot_for_size(size)
            self.assertGreaterEqual(hx, 0)
            self.assertLess(hx, size)
            self.assertGreaterEqual(hy, 0)
            self.assertLess(hy, size)
        self.assertEqual(hotspot_for_size(32), (2, 2))
        self.assertEqual(hotspot_for_size(48), (3, 3))
        self.assertEqual(hotspot_for_size(64), (4, 4))


class TestCurFormat(unittest.TestCase):
    def test_encode_and_parse_cur_bgra_bottom_up_and_and_mask(self) -> None:
        width, height = 33, 2  # chiều rộng lẻ để kiểm tra padding 4-byte của AND mask
        rgba = bytearray(width * height * 4)
        # Pixel top-left (x=0, y=0): đỏ đậm (R=255, G=10, B=20, A=255)
        rgba[0:4] = bytes((255, 10, 20, 255))
        # Pixel top-right (x=32, y=0): trong suốt với RGB nhiễu (phải bị xóa về 0)
        ti = 32 * 4
        rgba[ti : ti + 4] = bytes((99, 88, 77, 0))
        # Pixel bottom-left (x=0, y=1): bán trong suốt alpha=10 (<16 => AND bit = 1)
        bi = width * 4
        rgba[bi : bi + 4] = bytes((12, 34, 56, 10))

        raw = encode_cur(width, height, bytes(rgba), hotspot_x=3, hotspot_y=1)
        info = parse_cur_bytes(raw)
        self.assertEqual(info.width, width)
        self.assertEqual(info.height, height)
        self.assertEqual(info.hotspot_x, 3)
        self.assertEqual(info.hotspot_y, 1)
        self.assertEqual(info.bit_count, 32)
        self.assertEqual(info.frame_count, 1)

        dib_offset = ICONDIR_STRUCT.size + ICONDIRENTRY_STRUCT.size
        hdr = BITMAPINFOHEADER_STRUCT.unpack_from(raw, dib_offset)
        self.assertEqual(hdr[2], height * 2)  # biHeight = 2 * height
        self.assertEqual(hdr[4], 32)

        xor_start = dib_offset + BITMAPINFOHEADER_STRUCT.size
        # Bottom-up: row 0 trong DIB là y=1 gốc; row 1 là y=0 gốc
        row1_top = xor_start + width * 4
        self.assertEqual(tuple(raw[row1_top : row1_top + 4]), (20, 10, 255, 255))  # BGRA
        tr = row1_top + 32 * 4
        self.assertEqual(tuple(raw[tr : tr + 4]), (0, 0, 0, 0))  # RGB zeroed khi alpha == 0

        mask_stride = ((width + 31) // 32) * 4
        self.assertEqual(mask_stride, 8)  # 33 bit -> 2 DWORD = 8 byte
        and_start = xor_start + width * height * 4
        # y=1 gốc ở row 0 của AND mask, x=0 có alpha=10 -> bit 0x80 bật
        self.assertEqual(raw[and_start] & 0x80, 0x80)
        # y=0 gốc ở row 1 của AND mask: x=0 opaque (bit=0), x=32 transparent (bit=1)
        top_mask = and_start + mask_stride
        self.assertEqual(raw[top_mask] & 0x80, 0)
        self.assertEqual(raw[top_mask + 4] & 0x80, 0x80)

    def test_encode_ico_multi_frame(self) -> None:
        frames = [
            (16, 16, bytes((255, 0, 0, 255)) * (16 * 16)),
            (32, 32, bytes((0, 255, 0, 255)) * (32 * 32)),
        ]
        data = encode_ico(frames)
        reserved, img_type, count = ICONDIR_STRUCT.unpack_from(data, 0)
        self.assertEqual((reserved, img_type, count), (0, 1, 2))
        e1 = ICONDIRENTRY_STRUCT.unpack_from(data, ICONDIR_STRUCT.size)
        e2 = ICONDIRENTRY_STRUCT.unpack_from(data, ICONDIR_STRUCT.size + ICONDIRENTRY_STRUCT.size)
        self.assertEqual((e1[0], e1[1]), (16, 16))
        self.assertEqual((e2[0], e2[1]), (32, 32))
        self.assertLessEqual(e2[7] + e2[6], len(data))

    def test_parse_cur_rejects_invalid(self) -> None:
        with self.assertRaises(ValueError):
            parse_cur_bytes(b"short")
        bad_type = struct.pack("<HHH", 0, 1, 1) + bytes(48)
        with self.assertRaises(ValueError):
            parse_cur_bytes(bad_type)


def _parse_png_rgba(path: Path) -> tuple[int, int, int, int]:
    """Đọc và xác thực ảnh PNG 8-bit RGBA chỉ bằng thư viện chuẩn Python."""
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Chữ ký PNG không hợp lệ: {path}")

    pos = 8
    ihdr: tuple[int, int, int, int] | None = None
    idat_parts: list[bytes] = []
    while pos + 8 <= len(data):
        chunk_len = struct.unpack_from(">I", data, pos)[0]
        chunk_type = data[pos + 4 : pos + 8]
        chunk_data = data[pos + 8 : pos + 8 + chunk_len]
        pos += 12 + chunk_len
        if chunk_type == b"IHDR":
            width, height, bit_depth, color_type = struct.unpack_from(">IIBB", chunk_data, 0)
            ihdr = (width, height, bit_depth, color_type)
        elif chunk_type == b"IDAT":
            idat_parts.append(chunk_data)
        elif chunk_type == b"IEND":
            break

    if ihdr is None:
        raise ValueError(f"Thiếu chunk IHDR trong PNG: {path}")
    width, height, bit_depth, color_type = ihdr
    if bit_depth != 8 or color_type != 6:
        raise ValueError(f"PNG phải là 8-bit RGBA, nhận được bit={bit_depth}, color_type={color_type}")
    raw = zlib.decompress(b"".join(idat_parts))
    expected_len = height * (1 + width * 4)
    if len(raw) != expected_len:
        raise ValueError(f"Dữ liệu ảnh PNG giải nén không khớp: {len(raw)} != {expected_len}")
    return ihdr


class TestGeneratedAssets(unittest.TestCase):
    def test_all_cur_png_and_icons_valid(self) -> None:
        dib_xor_offset = ICONDIR_STRUCT.size + ICONDIRENTRY_STRUCT.size + BITMAPINFOHEADER_STRUCT.size
        for animal in ANIMALS:
            for size in SUPPORTED_SIZES:
                cur_path = get_cursor_path(animal.id, size)
                info = validate_cur_file(cur_path)
                hx, hy = hotspot_for_size(size)
                self.assertEqual((info.width, info.height), (size, size))
                self.assertEqual((info.hotspot_x, info.hotspot_y), (hx, hy))
                self.assertEqual(info.bit_count, 32)

                # Kiểm tra trực tiếp dữ liệu BGRA bottom-up: góc dưới-trái trong suốt, có đủ pixel đậm
                cur_bytes = cur_path.read_bytes()
                xor_end = dib_xor_offset + size * size * 4
                xor_data = cur_bytes[dib_xor_offset:xor_end]
                self.assertEqual(xor_data[3], 0, f"Góc dưới-trái của {cur_path.name} phải trong suốt")
                opaque_pixels = sum(1 for i in range(3, len(xor_data), 4) if xor_data[i] > 200)
                self.assertGreaterEqual(
                    opaque_pixels,
                    int(size * size * 0.10),
                    f"Con trỏ {cur_path.name} có quá ít pixel hiển thị",
                )

            for size in PREVIEW_SIZES:
                png_path = get_preview_path(animal.id, size)
                self.assertTrue(png_path.is_file(), f"Thiếu {png_path}")
                width, height, bit_depth, color_type = _parse_png_rgba(png_path)
                self.assertEqual((width, height, bit_depth, color_type), (size, size, 8, 6))

        icon_png = get_icon_png_path()
        icon_ico = get_icon_ico_path()
        self.assertTrue(icon_png.is_file())
        self.assertTrue(icon_ico.is_file())
        self.assertEqual(_parse_png_rgba(icon_png), (128, 128, 8, 6))
        ico_data = icon_ico.read_bytes()
        self.assertEqual(ICONDIR_STRUCT.unpack_from(ico_data, 0), (0, 1, 4))


class TestWinCursorManager(unittest.TestCase):
    def test_persistent_backup_once_scope_switch_and_restore(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            adapter = FakeWin32Adapter(
                initial_registry={
                    "Arrow": (r"%SystemRoot%\cursors\aero_arrow.cur", REG_SZ),
                    "": ("Windows Default", REG_SZ),
                    "Scheme Source": (2, REG_DWORD),
                }
            )
            mgr = WinCursorManager(user_data_dir=Path(tmp), adapter=adapter)

            # Lần 1: áp dụng mũi tên + bàn tay
            res1 = mgr.apply_animal("meo_cam", size=48, scope="arrow_and_hand", persist=True)
            self.assertTrue(res1.ok)
            self.assertFalse(res1.simulated)
            self.assertTrue(mgr.backup_path.is_file())
            backup_snapshot = json.loads(mgr.backup_path.read_text(encoding="utf-8"))
            self.assertEqual(backup_snapshot["Arrow"]["value"], r"%SystemRoot%\cursors\aero_arrow.cur")
            self.assertFalse(backup_snapshot["Hand"]["exists"])
            self.assertEqual(len(adapter.set_cursor_calls), 3)
            self.assertIn("Hand", adapter.registry)
            self.assertIn("AppStarting", adapter.registry)
            self.assertEqual(adapter.registry["Scheme Source"], (1, REG_DWORD))
            self.assertTrue(res1.applied_path and res1.applied_path.is_file())

            # Lần 2: đổi sang Cáo Nhỏ chỉ mũi tên chính -> backup KHÔNG bị ghi đè, Hand/AppStarting bị xóa
            res2 = mgr.apply_animal("cao_nho", size=64, scope="arrow_only", persist=True)
            self.assertTrue(res2.ok)
            backup_after = json.loads(mgr.backup_path.read_text(encoding="utf-8"))
            self.assertEqual(backup_after, backup_snapshot)
            self.assertNotIn("Hand", adapter.registry)
            self.assertNotIn("AppStarting", adapter.registry)
            self.assertEqual(len(adapter.set_cursor_calls), 4)
            self.assertEqual(adapter.loaded_cursors[-1][1:3], (64, 64))

            # Khôi phục mặc định Windows -> hoàn trả đúng giá trị gốc và xóa Hand/AppStarting
            restored = mgr.restore_default()
            self.assertTrue(restored.ok)
            self.assertEqual(adapter.registry["Arrow"], (r"%SystemRoot%\cursors\aero_arrow.cur", REG_SZ))
            self.assertEqual(adapter.registry[""], ("Windows Default", REG_SZ))
            self.assertEqual(adapter.registry["Scheme Source"], (2, REG_DWORD))
            self.assertEqual(adapter.reload_calls[-1], SPIF_PERSIST_FLAGS)
            self.assertIsNone(mgr.load_state().active_animal_id)

    def test_temporary_mode_skips_registry_and_clears_old_slots(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            adapter = FakeWin32Adapter(
                initial_registry={"Arrow": ("orig.cur", REG_SZ), "Scheme Source": (2, REG_DWORD)}
            )
            mgr = WinCursorManager(user_data_dir=Path(tmp), adapter=adapter)

            res = mgr.apply_animal("capybara", size=32, scope="arrow_only", persist=False)
            self.assertTrue(res.ok)
            # Không ghi đè registry, không tạo backup
            self.assertEqual(adapter.registry["Arrow"], ("orig.cur", REG_SZ))
            self.assertFalse(mgr.backup_path.exists())
            # Phải gọi reload(0) trước khi SetSystemCursor để xóa slot tạm cũ
            self.assertEqual(adapter.reload_calls, [0])
            self.assertEqual(adapter.loaded_cursors[-1][1:3], (32, 32))

    def test_destroys_handle_when_set_system_cursor_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            adapter = FakeWin32Adapter()
            adapter.fail_set_cursor_ocr.add(32512)  # OCR_NORMAL
            mgr = WinCursorManager(user_data_dir=Path(tmp), adapter=adapter)

            res = mgr.apply_animal("ech_xanh", size=48, scope="arrow_only", persist=False)
            self.assertFalse(res.ok)
            self.assertEqual(len(adapter.destroyed_cursors), 1)
            self.assertEqual(adapter.destroyed_cursors[0], adapter.loaded_cursors[0][3])

    def test_linux_simulation_and_exports(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            from core.win_cursor import NullCursorAdapter

            mgr = WinCursorManager(user_data_dir=tmp_path / "data", adapter=NullCursorAdapter())
            res = mgr.apply_animal("rong_con", size=DEFAULT_SIZE)
            self.assertTrue(res.ok)
            self.assertTrue(res.simulated)
            self.assertEqual(mgr.load_state().active_animal_id, "rong_con")

            single_out = mgr.export_cursor("tho_hong", 48, tmp_path / "out" / "bunny.cur")
            self.assertEqual(validate_cur_file(single_out).width, 48)

            all_out = mgr.export_all_cursors(64, tmp_path / "pack64")
            self.assertEqual(len(all_out), 15)
            for p in all_out:
                self.assertEqual(validate_cur_file(p).width, 64)

            restored = mgr.restore_default()
            self.assertTrue(restored.ok)
            self.assertTrue(restored.simulated)
            self.assertIsNone(mgr.load_state().active_animal_id)


@unittest.skipUnless(os.environ.get("DISPLAY"), "Cần DISPLAY để chạy smoke test GUI")
class TestGuiSmoke(unittest.TestCase):
    def _assert_cards_layout(self, cards: list[Any], win_w: int) -> None:
        boxes: list[tuple[str, int, int, int, int]] = []
        for card in cards:
            self.assertTrue(card.winfo_ismapped(), f"Thẻ {card.animal.id} chưa được hiển thị")
            x1 = card.winfo_x()
            y1 = card.winfo_y()
            w = card.winfo_width()
            h = card.winfo_height()
            self.assertGreater(w, 100)
            self.assertGreater(h, 100)
            self.assertGreaterEqual(x1, 0)
            self.assertLessEqual(x1 + w, win_w)
            boxes.append((card.animal.id, x1, y1, x1 + w, y1 + h))

        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                _, ax1, ay1, ax2, ay2 = boxes[i]
                _, bx1, by1, bx2, by2 = boxes[j]
                overlap = ax1 < bx2 and ax2 > bx1 and ay1 < by2 and ay2 > by1
                self.assertFalse(overlap, f"Thẻ {boxes[i][0]} và {boxes[j][0]} bị chồng lấn")

    def test_full_gui_interactions(self) -> None:
        from ui.app import CuteCursorApp

        with tempfile.TemporaryDirectory() as tmp:
            mgr = WinCursorManager(user_data_dir=Path(tmp))
            root = tk.Tk()
            app = CuteCursorApp(root=root, manager=mgr)
            try:
                root.update_idletasks()
                root.update()

                win_w = root.winfo_width()
                self.assertEqual(len(app._cards), 15)

                # Tab 1: Thú cưng (10)
                cute_cards = [app._cards[a.id] for a in get_animals_by_category(CATEGORY_CUTE)]
                self._assert_cards_layout(cute_cards, win_w)

                # Tab 2: Huyền thoại (5) + thẻ giới thiệu
                app.switch_category(CATEGORY_MYTHICAL)
                root.update_idletasks()
                root.update()
                myth_cards = [app._cards[a.id] for a in get_animals_by_category(CATEGORY_MYTHICAL)]
                self._assert_cards_layout(myth_cards, win_w)
                self.assertTrue(app._myth_showcase.winfo_ismapped())

                app.select_animal("ky_lan")
                self.assertEqual(app._myth_name_lbl.cget("text"), "Kỳ Lân")
                app.select_animal("bach_ho")
                self.assertEqual(app._myth_name_lbl.cget("text"), "Bạch Hổ")
                app.apply_selected("rong_con")
                self.assertEqual(app._active_id, "rong_con")

                # Quay lại tab Thú cưng và kiểm tra chọn + phím mũi tên + ngẫu nhiên
                app.switch_category(CATEGORY_CUTE)
                root.update()
                app.select_animal("capybara")
                app.set_size(64)
                app.set_scope("arrow_and_hand")
                app._move_selection(-1)
                self.assertEqual(app._selected_id, "chim_canh_cut")
                app.pick_random()
                self.assertNotEqual(app._selected_id, "chim_canh_cut")

                # Thử nền sáng/tối và click trúng nút mục tiêu trong CursorTestPad
                self.assertFalse(app.test_pad.is_light_mode)
                app.test_pad.toggle_background()
                self.assertTrue(app.test_pad.is_light_mode)
                root.update()

                tx1, ty1, tx2, ty2 = app.test_pad._target_box
                cx, cy = int((tx1 + tx2) / 2), int((ty1 + ty2) / 2)
                app.test_pad._on_press(type("E", (), {"x": cx, "y": cy})())
                app.test_pad._on_release(type("E", (), {"x": cx, "y": cy})())
                self.assertEqual(app.test_pad.hit_count, 1)

                app.restore_default()
                self.assertIsNone(app._active_id)
                root.update()
            finally:
                app.close()


if __name__ == "__main__":
    unittest.main()
