"""Regenerate all 15 extended cursors as HiDPI multi-resolution Windows .cur files."""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TRO_ROOT = REPO_ROOT / "tro-phuong-hoang"
CHUOT_ROOT = REPO_ROOT / "chuot-thu-cung"

if str(TRO_ROOT) not in sys.path:
    sys.path.insert(0, str(TRO_ROOT))
if str(CHUOT_ROOT) not in sys.path:
    sys.path.insert(0, str(CHUOT_ROOT))

from app.cur_codec import (  # noqa: E402
    DIB_MAX_SIZE,
    EXTENDED_HIDPI_SIZES,
    encode_multi_cur,
    parse_cur_entries,
)
from core.animals import ANIMALS, hotspot_for_size  # noqa: E402
from tools.generate_cursors import render_cursor_master  # noqa: E402


def rebuild_all() -> None:
    out_dir = TRO_ROOT / "assets" / "extended_cursors" / "cursors"
    out_dir.mkdir(parents=True, exist_ok=True)

    total_bytes = 0
    for animal in ANIMALS:
        master = render_cursor_master(animal, include_pointer=True)
        frames: list[tuple[Image.Image, int, int, bool]] = []
        expected_meta: list[tuple[int, int, int, int, bool]] = []
        for sz in EXTENDED_HIDPI_SIZES:
            resized = master.resize((sz, sz), Image.Resampling.LANCZOS)
            hx, hy = hotspot_for_size(sz)
            use_png = sz > DIB_MAX_SIZE
            frames.append((resized, hx, hy, use_png))
            expected_meta.append((sz, sz, hx, hy, use_png))

        cur_bytes = encode_multi_cur(frames)
        entries = parse_cur_entries(cur_bytes)
        actual_meta = [
            (e.width, e.height, e.hotspot_x, e.hotspot_y, e.is_png) for e in entries
        ]
        if actual_meta != expected_meta:
            raise RuntimeError(
                f"Xác thực thất bại cho {animal.id}: {actual_meta} != {expected_meta}"
            )

        out_path = out_dir / f"{animal.id}_48.cur"
        out_path.write_bytes(cur_bytes)
        total_bytes += len(cur_bytes)
        print(
            f"OK {out_path.name}: {len(entries)} layers, {len(cur_bytes) / 1024:.1f} KB"
        )

    print(
        f"Hoàn tất {len(ANIMALS)} file .cur đa độ phân giải, "
        f"tổng dung lượng: {total_bytes / (1024 * 1024):.2f} MB"
    )


if __name__ == "__main__":
    rebuild_all()
