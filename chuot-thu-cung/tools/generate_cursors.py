"""Sinh bộ 10 con trỏ chuột động vật dễ thương (.cur, .png, app_icon.png, app_icon.ico).

Chỉ chạy lúc tạo tài nguyên (dùng Pillow có sẵn trên máy phát triển).
Ứng dụng chính khi chạy trên Windows chỉ dùng thư viện chuẩn Python.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.animals import (  # noqa: E402
    ANIMALS,
    MASTER_CANVAS_SIZE,
    MASTER_HOTSPOT,
    PREVIEW_SIZES,
    SUPPORTED_SIZES,
    AnimalCursor,
    hotspot_for_size,
)
from core.cur_format import encode_cur, encode_ico  # noqa: E402

INK = (66, 42, 34, 255)            # Nâu espresso đậm mềm mại
INK_SOFT = (102, 68, 56, 255)
BLUSH_PINK = (255, 130, 165, 155)
BLUSH_CORAL = (255, 145, 130, 150)
WHITE = (255, 255, 255, 255)
CREAM = (255, 249, 240, 255)
PINK_INNER = (255, 178, 198, 255)
NOSE_PINK = (255, 128, 160, 255)
TONGUE_PINK = (255, 118, 146, 255)


def _hex_rgba(hex_color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    h = hex_color.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)


def _ellipse_box(cx: float, cy: float, rx: float, ry: float) -> tuple[float, float, float, float]:
    return (cx - rx, cy - ry, cx + rx, cy + ry)


def _draw_rotated_ellipse(
    canvas: Image.Image,
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    angle_deg: float,
    fill: tuple[int, int, int, int],
    outline: tuple[int, int, int, int] | None = None,
    width: int = 0,
) -> None:
    pad = int(max(rx, ry) + width + 12)
    size = pad * 2
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse((pad - rx, pad - ry, pad + rx, pad + ry), fill=fill, outline=outline, width=width)
    rotated = layer.rotate(angle_deg, resample=Image.Resampling.BICUBIC)
    canvas.alpha_composite(rotated, (int(round(cx - pad)), int(round(cy - pad))))


def _draw_rotated_rounded_rect(
    canvas: Image.Image,
    cx: float,
    cy: float,
    w: float,
    h: float,
    radius: float,
    angle_deg: float,
    fill: tuple[int, int, int, int],
    outline: tuple[int, int, int, int] | None = None,
    width: int = 0,
) -> None:
    pad = int(math.hypot(w, h) / 2 + width + 16)
    size = pad * 2
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle(
        (pad - w / 2, pad - h / 2, pad + w / 2, pad + h / 2),
        radius=radius,
        fill=fill,
        outline=outline,
        width=width,
    )
    rotated = layer.rotate(angle_deg, resample=Image.Resampling.BICUBIC)
    canvas.alpha_composite(rotated, (int(round(cx - pad)), int(round(cy - pad))))


def _draw_kawaii_eye(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    rx: float = 20,
    ry: float = 22,
    iris_color: tuple[int, int, int, int] = INK,
    warm_glow: tuple[int, int, int, int] | None = (150, 95, 72, 165),
) -> None:
    draw.ellipse(_ellipse_box(cx, cy, rx, ry), fill=iris_color)
    if warm_glow is not None:
        draw.ellipse(
            _ellipse_box(cx, cy + ry * 0.38, rx * 0.52, ry * 0.28),
            fill=warm_glow,
        )
    # Điểm sáng chính góc trên trái + điểm sáng phụ góc dưới phải
    draw.ellipse(
        _ellipse_box(cx - rx * 0.30, cy - ry * 0.32, rx * 0.34, ry * 0.30),
        fill=WHITE,
    )
    draw.ellipse(
        _ellipse_box(cx + rx * 0.34, cy + ry * 0.28, rx * 0.16, ry * 0.15),
        fill=(255, 255, 255, 235),
    )


def _draw_blush(
    canvas: Image.Image,
    cx: float,
    cy: float,
    rx: float = 28,
    ry: float = 16,
    color: tuple[int, int, int, int] = BLUSH_PINK,
) -> None:
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse(_ellipse_box(cx, cy, rx, ry), fill=color)
    layer = layer.filter(ImageFilter.GaussianBlur(radius=3.5))
    canvas.alpha_composite(layer)


def _draw_w_smile(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    span: float = 22,
    drop: float = 14,
    width: int = 8,
    color: tuple[int, int, int, int] = INK,
) -> None:
    # Miệng :3 hai vòng cung mềm mại
    draw.arc((cx - span * 1.15, cy - drop * 0.7, cx + span * 0.05, cy + drop * 1.1), 10, 172, fill=color, width=width)
    draw.arc((cx - span * 0.05, cy - drop * 0.7, cx + span * 1.15, cy + drop * 1.1), 8, 170, fill=color, width=width)


def _draw_heart_nose(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    scale: float = 1.0,
    fill: tuple[int, int, int, int] = NOSE_PINK,
    outline: tuple[int, int, int, int] | None = INK,
    width: int = 5,
) -> None:
    r = 10 * scale
    if outline:
        draw.ellipse(_ellipse_box(cx - r * 0.72, cy - r * 0.35, r + width * 0.5, r * 0.92 + width * 0.5), fill=outline)
        draw.ellipse(_ellipse_box(cx + r * 0.72, cy - r * 0.35, r + width * 0.5, r * 0.92 + width * 0.5), fill=outline)
        draw.polygon(
            [
                (cx - r * 1.62 - width * 0.35, cy - r * 0.02),
                (cx + r * 1.62 + width * 0.35, cy - r * 0.02),
                (cx, cy + r * 1.55 + width * 0.45),
            ],
            fill=outline,
        )
    draw.ellipse(_ellipse_box(cx - r * 0.72, cy - r * 0.35, r, r * 0.92), fill=fill)
    draw.ellipse(_ellipse_box(cx + r * 0.72, cy - r * 0.35, r, r * 0.92), fill=fill)
    draw.polygon([(cx - r * 1.6, cy - r * 0.02), (cx + r * 1.6, cy - r * 0.02), (cx, cy + r * 1.48)], fill=fill)
    draw.ellipse(_ellipse_box(cx - r * 0.65, cy - r * 0.58, r * 0.42, r * 0.25), fill=(255, 225, 235, 215))


def _draw_rounded_triangle_poly(
    draw: ImageDraw.ImageDraw,
    points: list[tuple[float, float]],
    fill: tuple[int, int, int, int],
    outline: tuple[int, int, int, int],
    stroke: int = 16,
) -> None:
    """Vẽ đa giác góc bo tròn đẹp mắt bằng cách nối các cạnh dày và vòng tròn ở đỉnh."""
    draw.polygon(points, fill=outline)
    draw.line(points + [points[0]], fill=outline, width=stroke, joint="curve")
    r = stroke / 2.0
    for px, py in points:
        draw.ellipse(_ellipse_box(px, py, r, r), fill=outline)
    draw.polygon(points, fill=fill)


def _draw_inner_rounded_poly(
    draw: ImageDraw.ImageDraw,
    points: list[tuple[float, float]],
    fill: tuple[int, int, int, int],
    stroke: int = 10,
) -> None:
    draw.polygon(points, fill=fill)
    draw.line(points + [points[0]], fill=fill, width=stroke, joint="curve")
    r = stroke / 2.0
    for px, py in points:
        draw.ellipse(_ellipse_box(px, py, r, r), fill=fill)


def _draw_pointer_tip(canvas: Image.Image, pointer_hex: str) -> None:
    """Vẽ mũi tên chỉ điểm mini gắn liền góc trên-trái (đỉnh đúng MASTER_HOTSPOT = (28, 28))."""
    d = ImageDraw.Draw(canvas)
    hx, hy = MASTER_HOTSPOT
    fill_main = _hex_rgba(pointer_hex)
    # Thân mũi tên kéo dài nhẹ về phía đầu thú để viền sticker trắng ôm thành 1 khối thống nhất
    pts = [
        (hx + 2, hy + 2),
        (hx + 168, hy + 72),
        (hx + 114, hy + 114),
        (hx + 72, hy + 168),
    ]
    stroke = 22
    d.polygon(pts, fill=INK)
    d.line(pts + [pts[0]], fill=INK, width=stroke, joint="curve")
    # Đỉnh nhọn gọn gàng để nhắm click chính xác tại (28, 28)
    d.ellipse(_ellipse_box(hx + 2, hy + 2, 9, 9), fill=INK)
    for px, py in pts[1:]:
        d.ellipse(_ellipse_box(px, py, stroke / 2, stroke / 2), fill=INK)

    d.polygon(pts, fill=fill_main)
    d.line(pts + [pts[0]], fill=fill_main, width=8, joint="curve")
    d.ellipse(_ellipse_box(hx + 2, hy + 2, 4, 4), fill=WHITE)

    # Vệt sáng trắng bóng ở cạnh trên mũi tên
    highlight = [
        (hx + 22, hy + 24),
        (hx + 104, hy + 58),
        (hx + 66, hy + 70),
    ]
    d.polygon(highlight, fill=(255, 255, 255, 175))


def _apply_sticker_outline_and_shadow(
    artwork: Image.Image,
    outline_px: int = 16,
    shadow_offset: tuple[int, int] = (5, 9),
    shadow_blur: float = 8.0,
    shadow_alpha: int = 70,
) -> Image.Image:
    """Tạo viền trắng sticker die-cut mượt và bóng đổ nhẹ quanh hình."""
    w, h = artwork.size
    alpha = artwork.split()[3]

    halo = alpha
    steps = max(1, outline_px // 2)
    for _ in range(steps):
        halo = halo.filter(ImageFilter.MaxFilter(5))
    halo = halo.filter(ImageFilter.GaussianBlur(radius=1.1))
    halo = halo.point(lambda p: 255 if p > 110 else int(p * 2.3))

    white_layer = Image.new("RGBA", (w, h), (255, 255, 255, 255))
    white_layer.putalpha(halo)

    shadow_mask = halo.filter(ImageFilter.GaussianBlur(radius=shadow_blur))
    shadow_mask = shadow_mask.point(lambda p: int(p * (shadow_alpha / 255.0)))
    shadow_layer = Image.new("RGBA", (w, h), (15, 23, 42, 255))
    shadow_layer.putalpha(shadow_mask)

    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.alpha_composite(shadow_layer, shadow_offset)
    out.alpha_composite(white_layer)
    out.alpha_composite(artwork)
    return out


# ---------------------------------------------------------------------------
# 10 hàm vẽ chibi cho 10 con vật dễ thương (tâm mặt khoảng (300, 304))
# ---------------------------------------------------------------------------


def _draw_meo_cam(canvas: Image.Image) -> None:
    d = ImageDraw.Draw(canvas)
    fur = (255, 166, 77, 255)
    fur_deep = (232, 119, 46, 255)
    cx, cy = 300, 314

    # Hai tai tam giác bo tròn (vẽ trước đầu để viền trán liền mạch)
    left_ear = [(202, 248), (204, 140), (276, 206)]
    right_ear = [(324, 206), (396, 140), (398, 248)]
    _draw_rounded_triangle_poly(d, left_ear, fur, INK, stroke=22)
    _draw_rounded_triangle_poly(d, right_ear, fur, INK, stroke=22)
    _draw_inner_rounded_poly(d, [(218, 232), (218, 170), (262, 206)], PINK_INNER, stroke=10)
    _draw_inner_rounded_poly(d, [(338, 206), (382, 170), (382, 232)], PINK_INNER, stroke=10)

    # Đầu tròn bầu bĩnh
    d.ellipse(_ellipse_box(cx, cy, 138, 118), fill=fur, outline=INK, width=12)

    # Vùng bóng ấm nhẹ trên đầu
    d.arc(_ellipse_box(cx, cy + 2, 122, 102), 205, 335, fill=(255, 206, 138, 170), width=14)

    # Vằn cam đặc trưng trên trán và hai bên má
    for sx in (-34, 0, 34):
        top_y = cy - 104 if sx == 0 else cy - 95
        bot_y = cy - 58 if sx == 0 else cy - 63
        d.line([(cx + sx, top_y), (cx + sx, bot_y)], fill=fur_deep, width=15)
        d.ellipse(_ellipse_box(cx + sx, bot_y, 7.5, 7.5), fill=fur_deep)
    for sign in (-1, 1):
        d.line([(cx + sign * 124, cy - 22), (cx + sign * 98, cy - 14)], fill=fur_deep, width=12)
        d.line([(cx + sign * 128, cy + 6), (cx + sign * 102, cy + 8)], fill=fur_deep, width=12)

    # Mõm trắng kem
    d.ellipse(_ellipse_box(cx - 28, cy + 34, 38, 30), fill=CREAM)
    d.ellipse(_ellipse_box(cx + 28, cy + 34, 38, 30), fill=CREAM)
    d.ellipse(_ellipse_box(cx, cy + 20, 34, 22), fill=CREAM)

    # Má hồng
    _draw_blush(canvas, cx - 78, cy + 24, 27, 16, BLUSH_PINK)
    _draw_blush(canvas, cx + 78, cy + 24, 27, 16, BLUSH_PINK)
    d = ImageDraw.Draw(canvas)

    # Mắt kawaii long lanh
    _draw_kawaii_eye(d, cx - 50, cy - 6, 21, 23)
    _draw_kawaii_eye(d, cx + 50, cy - 6, 21, 23)

    # Mũi hồng + miệng :3
    _draw_heart_nose(d, cx, cy + 20, scale=0.84, fill=NOSE_PINK, outline=INK, width=4)
    _draw_w_smile(d, cx, cy + 39, span=20, drop=13, width=7)

    # Ria mép cong nhỏ xinh (nét dày rõ ở 32px/48px)
    for sign in (-1, 1):
        d.line([(cx + sign * 90, cy + 22), (cx + sign * 146, cy + 10)], fill=INK, width=8)
        d.line([(cx + sign * 90, cy + 40), (cx + sign * 146, cy + 48)], fill=INK, width=8)


def _draw_cun_corgi(canvas: Image.Image) -> None:
    d = ImageDraw.Draw(canvas)
    caramel = (242, 162, 74, 255)
    ear_dark = (214, 124, 48, 255)
    cx, cy = 300, 320

    # Hai tai corgi to vểnh hai bên
    left_ear = [(204, 268), (156, 146), (264, 212)]
    right_ear = [(336, 212), (444, 146), (396, 268)]
    _draw_rounded_triangle_poly(d, left_ear, ear_dark, INK, stroke=24)
    _draw_rounded_triangle_poly(d, right_ear, ear_dark, INK, stroke=24)
    _draw_inner_rounded_poly(d, [(212, 250), (181, 173), (251, 216)], PINK_INNER, stroke=12)
    _draw_inner_rounded_poly(d, [(349, 216), (419, 173), (388, 250)], PINK_INNER, stroke=12)

    # Đầu bầu bĩnh (má phệ mềm mại)
    d.ellipse(_ellipse_box(cx, cy - 8, 132, 110), fill=caramel, outline=INK, width=12)
    d.ellipse(_ellipse_box(cx - 64, cy + 32, 76, 62), fill=caramel, outline=INK, width=12)
    d.ellipse(_ellipse_box(cx + 64, cy + 32, 76, 62), fill=caramel, outline=INK, width=12)
    d.ellipse(_ellipse_box(cx, cy - 8, 122, 100), fill=caramel)
    d.ellipse(_ellipse_box(cx - 62, cy + 32, 66, 52), fill=caramel)
    d.ellipse(_ellipse_box(cx + 62, cy + 32, 66, 52), fill=caramel)

    # Dải lông trắng chữ T đặc trưng trên trán & má
    d.ellipse(_ellipse_box(cx, cy - 30, 32, 68), fill=CREAM)
    d.ellipse(_ellipse_box(cx, cy + 36, 102, 62), fill=CREAM)
    d.ellipse(_ellipse_box(cx - 56, cy + 30, 62, 50), fill=CREAM)
    d.ellipse(_ellipse_box(cx + 56, cy + 30, 62, 50), fill=CREAM)

    # Chấm lông mày caramel dễ thương
    _draw_rotated_ellipse(canvas, cx - 44, cy - 52, 17, 10, -18, (255, 224, 176, 255))
    _draw_rotated_ellipse(canvas, cx + 44, cy - 52, 17, 10, 18, (255, 224, 176, 255))

    _draw_blush(canvas, cx - 80, cy + 28, 26, 16, BLUSH_PINK)
    _draw_blush(canvas, cx + 80, cy + 28, 26, 16, BLUSH_PINK)
    d = ImageDraw.Draw(canvas)

    # Mắt tròn vui vẻ
    _draw_kawaii_eye(d, cx - 48, cy - 6, 20, 22)
    _draw_kawaii_eye(d, cx + 48, cy - 6, 20, 22)

    # Mũi đen bóng + miệng cười lè lưỡi hồng
    d.ellipse(_ellipse_box(cx, cy + 16, 19, 14), fill=INK)
    d.ellipse(_ellipse_box(cx - 5, cy + 12, 6, 4), fill=(255, 255, 255, 200))

    d.rounded_rectangle((cx - 19, cy + 40, cx + 19, cy + 80), radius=19, fill=TONGUE_PINK, outline=INK, width=6)
    d.line([(cx, cy + 46), (cx, cy + 70)], fill=(224, 72, 110, 210), width=4)

    _draw_w_smile(d, cx, cy + 32, span=22, drop=15, width=7)


def _draw_tho_hong(canvas: Image.Image) -> None:
    d = ImageDraw.Draw(canvas)
    body = (255, 244, 248, 255)
    ear_tint = (255, 228, 238, 255)
    bow_pink = (244, 114, 182, 255)
    bow_dark = (219, 39, 119, 255)
    cx, cy = 300, 326

    # Tai trái dựng thẳng cao
    _draw_rotated_ellipse(canvas, 244, 174, 40, 92, 10, body, outline=INK, width=12)
    _draw_rotated_ellipse(canvas, 244, 176, 20, 60, 10, PINK_INNER)

    # Tai phải nghiêng nhẹ và đầu tai gập xuống liền mạch
    _draw_rotated_ellipse(canvas, 348, 178, 38, 82, -16, body, outline=INK, width=12)
    _draw_rotated_ellipse(canvas, 348, 182, 19, 52, -16, PINK_INNER)
    _draw_rotated_ellipse(canvas, 386, 170, 30, 48, -68, ear_tint, outline=INK, width=12)
    _draw_rotated_ellipse(canvas, 388, 174, 14, 28, -68, PINK_INNER)

    # Đầu tròn xốp mềm
    d = ImageDraw.Draw(canvas)
    d.ellipse(_ellipse_box(cx, cy, 134, 112), fill=body, outline=INK, width=12)

    # Chiếc nơ hồng xinh đặt gọn trên trán gần gốc tai phải
    bx, by = 342, 238
    _draw_rotated_ellipse(canvas, bx - 24, by - 2, 25, 16, 16, bow_pink, outline=INK, width=7)
    _draw_rotated_ellipse(canvas, bx + 24, by + 4, 25, 16, -22, bow_pink, outline=INK, width=7)
    d = ImageDraw.Draw(canvas)
    d.ellipse(_ellipse_box(bx, by + 1, 13, 13), fill=bow_dark, outline=INK, width=6)
    d.ellipse(_ellipse_box(bx - 3, by - 2, 4, 4), fill=(255, 224, 238, 220))

    _draw_blush(canvas, cx - 74, cy + 22, 29, 16, (255, 136, 178, 168))
    _draw_blush(canvas, cx + 74, cy + 22, 29, 16, (255, 136, 178, 168))
    d = ImageDraw.Draw(canvas)

    _draw_kawaii_eye(d, cx - 46, cy - 6, 20, 23)
    _draw_kawaii_eye(d, cx + 46, cy - 6, 20, 23)

    _draw_heart_nose(d, cx, cy + 18, scale=0.88, fill=NOSE_PINK, outline=INK, width=4)
    _draw_w_smile(d, cx, cy + 38, span=19, drop=12, width=7)


def _draw_gau_truc(canvas: Image.Image) -> None:
    d = ImageDraw.Draw(canvas)
    charcoal = (55, 58, 68, 255)
    panda_white = (252, 251, 247, 255)
    leaf_green = (74, 222, 128, 255)
    leaf_dark = (22, 163, 74, 255)
    cx, cy = 300, 314

    # Tai tròn đen hai bên
    d.ellipse(_ellipse_box(204, 204, 50, 50), fill=charcoal, outline=INK, width=12)
    d.ellipse(_ellipse_box(396, 204, 50, 50), fill=charcoal, outline=INK, width=12)

    # Đầu tròn trắng mũm mĩm
    d.ellipse(_ellipse_box(cx, cy, 140, 120), fill=panda_white, outline=INK, width=12)

    # Quầng mắt đen nghiêng dễ thương
    _draw_rotated_ellipse(canvas, cx - 54, cy - 2, 37, 29, 24, charcoal)
    _draw_rotated_ellipse(canvas, cx + 54, cy - 2, 37, 29, -24, charcoal)

    _draw_blush(canvas, cx - 80, cy + 36, 27, 15, BLUSH_PINK)
    _draw_blush(canvas, cx + 80, cy + 36, 27, 15, BLUSH_PINK)
    d = ImageDraw.Draw(canvas)

    # Mắt long lanh sáng nổi bật trong quầng đen
    _draw_kawaii_eye(d, cx - 50, cy - 4, 17, 19, iris_color=(24, 24, 28, 255), warm_glow=None)
    _draw_kawaii_eye(d, cx + 50, cy - 4, 17, 19, iris_color=(24, 24, 28, 255), warm_glow=None)

    # Mũi bầu dục đen + miệng :3
    d.ellipse(_ellipse_box(cx, cy + 20, 18, 12), fill=charcoal)
    d.ellipse(_ellipse_box(cx - 4, cy + 17, 5, 3), fill=(255, 255, 255, 190))
    _draw_w_smile(d, cx, cy + 36, span=19, drop=12, width=7, color=INK)

    # Lá trúc xanh nhỏ xinh bên tai phải
    _draw_rotated_ellipse(canvas, 358, 192, 35, 16, 30, leaf_green, outline=INK, width=8)
    _draw_rotated_ellipse(canvas, 384, 222, 29, 13, -18, leaf_green, outline=INK, width=8)
    d = ImageDraw.Draw(canvas)
    d.line([(336, 206), (374, 184)], fill=leaf_dark, width=4)
    d.line([(360, 226), (398, 218)], fill=leaf_dark, width=4)


def _draw_cao_nho(canvas: Image.Image) -> None:
    d = ImageDraw.Draw(canvas)
    fox = (251, 120, 56, 255)
    fox_tip = (74, 46, 40, 255)
    cx, cy = 300, 316

    # Hai tai cáo lớn nhọn vểnh
    left_ear = [(204, 256), (174, 126), (272, 198)]
    right_ear = [(328, 198), (426, 126), (396, 256)]
    _draw_rounded_triangle_poly(d, left_ear, fox, INK, stroke=22)
    _draw_rounded_triangle_poly(d, right_ear, fox, INK, stroke=22)
    _draw_inner_rounded_poly(d, [(184, 168), (174, 126), (216, 158)], fox_tip, stroke=12)
    _draw_inner_rounded_poly(d, [(416, 168), (426, 126), (384, 158)], fox_tip, stroke=12)
    _draw_inner_rounded_poly(d, [(216, 240), (204, 180), (254, 210)], CREAM, stroke=10)
    _draw_inner_rounded_poly(d, [(346, 210), (396, 180), (384, 240)], CREAM, stroke=10)

    # Đầu cáo và má lông xốp liền khối (vẽ viền ngoài trước rồi phủ màu mềm mại bên trong)
    left_tuft = [(178, 276), (150, 326), (212, 384), (272, 360)]
    right_tuft = [(422, 276), (450, 326), (388, 384), (328, 360)]
    d.ellipse(_ellipse_box(cx, cy, 134, 110), fill=INK)
    _draw_rounded_triangle_poly(d, left_tuft, INK, INK, stroke=22)
    _draw_rounded_triangle_poly(d, right_tuft, INK, INK, stroke=22)

    # Phủ thân cam & má trắng kem không tạo khe gãy
    _draw_inner_rounded_poly(d, left_tuft, CREAM, stroke=4)
    _draw_inner_rounded_poly(d, right_tuft, CREAM, stroke=4)
    d.ellipse(_ellipse_box(cx, cy, 122, 99), fill=fox)
    d.ellipse(_ellipse_box(cx - 56, cy + 44, 72, 46), fill=CREAM)
    d.ellipse(_ellipse_box(cx + 56, cy + 44, 72, 46), fill=CREAM)
    d.ellipse(_ellipse_box(cx, cy + 56, 62, 46), fill=CREAM)
    # Đường vòm lông cam nhẹ trên mặt tạo hình trái tim đặc trưng của cáo
    d.ellipse(_ellipse_box(cx - 52, cy + 8, 52, 44), fill=fox)
    d.ellipse(_ellipse_box(cx + 52, cy + 8, 52, 44), fill=fox)
    d.polygon([(cx - 18, cy + 12), (cx + 18, cy + 12), (cx, cy + 36)], fill=fox)

    _draw_blush(canvas, cx - 78, cy + 28, 24, 14, BLUSH_CORAL)
    _draw_blush(canvas, cx + 78, cy + 28, 24, 14, BLUSH_CORAL)
    d = ImageDraw.Draw(canvas)

    _draw_kawaii_eye(d, cx - 48, cy - 2, 20, 22)
    _draw_kawaii_eye(d, cx + 48, cy - 2, 20, 22)

    d.ellipse(_ellipse_box(cx, cy + 28, 16, 12), fill=fox_tip)
    d.ellipse(_ellipse_box(cx - 4, cy + 24, 5, 3), fill=(255, 255, 255, 200))
    _draw_w_smile(d, cx, cy + 44, span=17, drop=11, width=6, color=INK)


def _draw_ech_xanh(canvas: Image.Image) -> None:
    d = ImageDraw.Draw(canvas)
    green = (108, 214, 128, 255)
    green_light = (160, 236, 168, 255)
    belly = (242, 252, 224, 255)
    cx, cy = 300, 326

    # Hai bầu mắt nhô cao đặc trưng của ếch cốm
    d.ellipse(_ellipse_box(cx - 66, cy - 92, 52, 52), fill=green, outline=INK, width=12)
    d.ellipse(_ellipse_box(cx + 66, cy - 92, 52, 52), fill=green, outline=INK, width=12)

    d.ellipse(_ellipse_box(cx, cy, 144, 108), fill=green, outline=INK, width=12)
    d.ellipse(_ellipse_box(cx - 66, cy - 90, 41, 41), fill=green)
    d.ellipse(_ellipse_box(cx + 66, cy - 90, 41, 41), fill=green)
    d.ellipse(_ellipse_box(cx, cy, 132, 96), fill=green)

    d.arc(_ellipse_box(cx, cy - 4, 114, 80), 228, 312, fill=green_light, width=10)
    d.ellipse(_ellipse_box(cx, cy + 48, 86, 40), fill=belly)

    _draw_blush(canvas, cx - 86, cy + 16, 30, 17, BLUSH_PINK)
    _draw_blush(canvas, cx + 86, cy + 16, 30, 17, BLUSH_PINK)
    d = ImageDraw.Draw(canvas)

    for sign in (-1, 1):
        ex, ey = cx + sign * 66, cy - 92
        d.ellipse(_ellipse_box(ex, ey, 33, 33), fill=WHITE, outline=INK, width=6)
        _draw_kawaii_eye(d, ex, ey + 2, 19, 20)

    d.ellipse(_ellipse_box(cx - 12, cy - 12, 5, 4), fill=INK_SOFT)
    d.ellipse(_ellipse_box(cx + 12, cy - 12, 5, 4), fill=INK_SOFT)
    d.arc(_ellipse_box(cx, cy - 4, 64, 46), 16, 164, fill=INK, width=8)


def _draw_vit_vang(canvas: Image.Image) -> None:
    d = ImageDraw.Draw(canvas)
    yellow = (255, 224, 92, 255)
    yellow_hi = (255, 244, 168, 220)
    orange = (255, 146, 56, 255)
    orange_dark = (232, 108, 30, 255)
    cx, cy = 298, 318

    _draw_rotated_ellipse(canvas, cx - 10, cy - 128, 17, 36, 24, yellow, outline=INK, width=10)
    _draw_rotated_ellipse(canvas, cx + 18, cy - 122, 15, 30, -22, yellow, outline=INK, width=10)
    _draw_rotated_ellipse(canvas, cx + 132, cy + 44, 36, 24, -26, yellow, outline=INK, width=10)

    d = ImageDraw.Draw(canvas)
    d.ellipse(_ellipse_box(cx, cy, 138, 118), fill=yellow, outline=INK, width=12)
    d.arc(_ellipse_box(cx, cy - 6, 118, 96), 215, 325, fill=yellow_hi, width=12)

    _draw_blush(canvas, cx - 78, cy + 20, 28, 16, BLUSH_CORAL)
    _draw_blush(canvas, cx + 78, cy + 20, 28, 16, BLUSH_CORAL)
    d = ImageDraw.Draw(canvas)

    _draw_kawaii_eye(d, cx - 48, cy - 12, 20, 22)
    _draw_kawaii_eye(d, cx + 48, cy - 12, 20, 22)

    d.ellipse(_ellipse_box(cx, cy + 32, 42, 25), fill=orange_dark, outline=INK, width=9)
    d.ellipse(_ellipse_box(cx, cy + 16, 46, 23), fill=orange, outline=INK, width=9)
    d.ellipse(_ellipse_box(cx - 12, cy + 8, 16, 6), fill=(255, 212, 158, 210))


def _draw_heo_hong(canvas: Image.Image) -> None:
    d = ImageDraw.Draw(canvas)
    pink = (255, 186, 206, 255)
    pink_hi = (255, 222, 232, 200)
    snout = (255, 146, 178, 255)
    nostril = (178, 72, 106, 255)
    cx, cy = 300, 316

    left_ear = [(200, 252), (174, 168), (264, 202)]
    right_ear = [(336, 202), (426, 168), (400, 252)]
    _draw_rounded_triangle_poly(d, left_ear, pink, INK, stroke=22)
    _draw_rounded_triangle_poly(d, right_ear, pink, INK, stroke=22)
    _draw_inner_rounded_poly(d, [(210, 234), (194, 190), (246, 210)], snout, stroke=8)
    _draw_inner_rounded_poly(d, [(354, 210), (406, 190), (390, 234)], snout, stroke=8)

    d.ellipse(_ellipse_box(cx, cy, 142, 122), fill=pink, outline=INK, width=12)
    d.arc(_ellipse_box(cx, cy - 6, 122, 100), 215, 325, fill=pink_hi, width=12)

    _draw_blush(canvas, cx - 86, cy + 20, 29, 16, (255, 118, 158, 172))
    _draw_blush(canvas, cx + 86, cy + 20, 29, 16, (255, 118, 158, 172))
    d = ImageDraw.Draw(canvas)

    _draw_kawaii_eye(d, cx - 56, cy - 12, 19, 21)
    _draw_kawaii_eye(d, cx + 56, cy - 12, 19, 21)

    d.ellipse(_ellipse_box(cx, cy + 28, 50, 35), fill=snout, outline=INK, width=10)
    d.ellipse(_ellipse_box(cx - 17, cy + 28, 9, 14), fill=nostril)
    d.ellipse(_ellipse_box(cx + 17, cy + 28, 9, 14), fill=nostril)
    d.ellipse(_ellipse_box(cx - 14, cy + 6, 14, 6), fill=(255, 224, 234, 190))

    d.arc(_ellipse_box(cx, cy + 65, 22, 14), 18, 162, fill=INK, width=6)


def _draw_chim_canh_cut(canvas: Image.Image) -> None:
    d = ImageDraw.Draw(canvas)
    navy = (56, 78, 114, 255)
    navy_hi = (98, 126, 168, 190)
    beak = (255, 164, 56, 255)
    scarf_sky = (56, 189, 248, 255)
    scarf_light = (224, 242, 254, 255)
    cx, cy = 300, 306

    d.ellipse(_ellipse_box(cx, cy, 138, 126), fill=navy, outline=INK, width=12)
    d.arc(_ellipse_box(cx, cy - 6, 118, 106), 215, 325, fill=navy_hi, width=10)

    d.ellipse(_ellipse_box(cx - 44, cy - 6, 63, 67), fill=CREAM)
    d.ellipse(_ellipse_box(cx + 44, cy - 6, 63, 67), fill=CREAM)
    d.ellipse(_ellipse_box(cx, cy + 34, 98, 65), fill=CREAM)

    _draw_blush(canvas, cx - 72, cy + 22, 25, 14, BLUSH_PINK)
    _draw_blush(canvas, cx + 72, cy + 22, 25, 14, BLUSH_PINK)
    d = ImageDraw.Draw(canvas)

    _draw_kawaii_eye(d, cx - 46, cy - 6, 19, 21)
    _draw_kawaii_eye(d, cx + 46, cy - 6, 19, 21)

    beak_pts = [(cx - 22, cy + 12), (cx + 22, cy + 12), (cx, cy + 40)]
    _draw_rounded_triangle_poly(d, beak_pts, beak, INK, stroke=12)
    d.ellipse(_ellipse_box(cx - 6, cy + 16, 6, 4), fill=(255, 226, 178, 210))

    _draw_rotated_rounded_rect(canvas, cx + 78, cy + 114, 52, 74, 18, -22, scarf_sky, outline=INK, width=10)
    _draw_rotated_rounded_rect(canvas, cx + 84, cy + 124, 40, 14, 6, -22, scarf_light)

    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle((cx - 108, cy + 72, cx + 108, cy + 120), radius=24, fill=scarf_sky, outline=INK, width=10)
    for sx in (-60, -14, 32, 78):
        d.rounded_rectangle((cx + sx - 10, cy + 78, cx + sx + 10, cy + 114), radius=5, fill=scarf_light)


def _draw_capybara(canvas: Image.Image) -> None:
    d = ImageDraw.Draw(canvas)
    brown = (196, 146, 102, 255)
    brown_hi = (224, 178, 134, 200)
    snout = (146, 98, 66, 255)
    orange = (255, 152, 40, 255)
    orange_hi = (255, 206, 114, 220)
    leaf = (74, 202, 92, 255)
    cx, cy = 300, 330

    _draw_rotated_ellipse(canvas, cx - 104, cy - 82, 29, 23, 28, snout, outline=INK, width=11)
    _draw_rotated_ellipse(canvas, cx + 104, cy - 82, 29, 23, -28, snout, outline=INK, width=11)

    d = ImageDraw.Draw(canvas)
    d.ellipse(_ellipse_box(cx, cy, 142, 112), fill=brown, outline=INK, width=12)
    d.arc(_ellipse_box(cx, cy - 6, 120, 92), 215, 325, fill=brown_hi, width=12)

    # Quả quýt vàng mọng có lá xanh đặt trên đỉnh đầu
    ox, oy = cx, cy - 120
    d.ellipse(_ellipse_box(ox, oy, 42, 35), fill=orange, outline=INK, width=10)
    d.ellipse(_ellipse_box(ox - 12, oy - 12, 13, 8), fill=orange_hi)
    d.line([(ox, oy - 30), (ox + 3, oy - 44)], fill=INK, width=6)
    _draw_rotated_ellipse(canvas, ox + 22, oy - 42, 22, 10, 20, leaf, outline=INK, width=7)

    # Mảng mõm capybara nâu đậm
    d = ImageDraw.Draw(canvas)
    d.ellipse(_ellipse_box(cx, cy + 32, 68, 49), fill=snout, outline=INK, width=8)

    _draw_blush(canvas, cx - 86, cy + 16, 27, 15, BLUSH_CORAL)
    _draw_blush(canvas, cx + 86, cy + 16, 27, 15, BLUSH_CORAL)
    d = ImageDraw.Draw(canvas)

    # Đôi mắt tròn hiền dịu + mí mắt thư giãn sạch sẽ (không bị lộ viền sau)
    for sign in (-1, 1):
        ex, ey = cx + sign * 62, cy - 22
        d.chord(_ellipse_box(ex, ey - 2, 16, 16), start=0, end=180, fill=INK)
        d.line([(ex - 19, ey - 2), (ex + 19, ey - 2)], fill=INK, width=7)
        d.ellipse(_ellipse_box(ex - 4, ey + 3, 4.5, 3.5), fill=WHITE)

    d.ellipse(_ellipse_box(cx - 22, cy + 16, 7, 5), fill=INK)
    d.ellipse(_ellipse_box(cx + 22, cy + 16, 7, 5), fill=INK)
    d.line([(cx, cy + 28), (cx, cy + 44)], fill=INK, width=6)
    _draw_w_smile(d, cx, cy + 42, span=20, drop=11, width=6, color=INK)


# ---------------------------------------------------------------------------
# 5 hàm vẽ chibi cho 5 linh thú huyền thoại dễ thương
# ---------------------------------------------------------------------------


def _draw_rong_con(canvas: Image.Image) -> None:
    d = ImageDraw.Draw(canvas)
    jade = (52, 211, 153, 255)
    jade_deep = (16, 163, 127, 255)
    jade_hi = (167, 243, 208, 210)
    belly = (232, 255, 242, 255)
    gold = (250, 204, 21, 255)
    gold_deep = (217, 149, 10, 255)
    gold_hi = (254, 249, 195, 220)
    cx, cy = 300, 324

    # Hai sừng vàng cong uy nghiêm trên đỉnh đầu
    left_horn = [(242, 222), (218, 162), (188, 142), (236, 152), (268, 204)]
    right_horn = [(358, 222), (382, 162), (412, 142), (364, 152), (332, 204)]
    _draw_rounded_triangle_poly(d, left_horn, gold, INK, stroke=20)
    _draw_rounded_triangle_poly(d, right_horn, gold, INK, stroke=20)
    d.line([(218, 168), (242, 184)], fill=gold_deep, width=7)
    d.line([(382, 168), (358, 184)], fill=gold_deep, width=7)
    d.line([(229, 190), (252, 202)], fill=gold_deep, width=6)
    d.line([(371, 190), (348, 202)], fill=gold_deep, width=6)

    # Hai tai rồng nhọn kiểu vây mềm hai bên
    left_ear = [(202, 266), (138, 232), (168, 306)]
    right_ear = [(398, 266), (462, 232), (432, 306)]
    _draw_rounded_triangle_poly(d, left_ear, jade_deep, INK, stroke=20)
    _draw_rounded_triangle_poly(d, right_ear, jade_deep, INK, stroke=20)
    _draw_inner_rounded_poly(d, [(194, 272), (156, 250), (174, 294)], gold, stroke=8)
    _draw_inner_rounded_poly(d, [(406, 272), (444, 250), (426, 294)], gold, stroke=8)

    # Đầu rồng xanh ngọc tròn bầu bĩnh
    d.ellipse(_ellipse_box(cx, cy, 138, 114), fill=jade, outline=INK, width=12)
    d.arc(_ellipse_box(cx, cy - 6, 120, 96), 218, 322, fill=jade_hi, width=12)

    # Bờm vảy nhỏ xinh trên đỉnh đầu
    d.ellipse(_ellipse_box(cx - 14, cy - 110, 14, 18), fill=gold, outline=INK, width=8)
    d.ellipse(_ellipse_box(cx + 14, cy - 108, 13, 16), fill=gold, outline=INK, width=8)

    # Mõm/cằm xanh bạc hà sáng dịu
    d.ellipse(_ellipse_box(cx, cy + 48, 92, 50), fill=belly)

    # Viên ngọc vàng hình thoi giữa trán
    gem = [(cx, cy - 78), (cx + 16, cy - 54), (cx, cy - 30), (cx - 16, cy - 54)]
    _draw_rounded_triangle_poly(d, gem, gold, INK, stroke=10)
    d.ellipse(_ellipse_box(cx - 4, cy - 60, 5, 6), fill=gold_hi)

    # Má hồng
    _draw_blush(canvas, cx - 82, cy + 20, 27, 15, BLUSH_CORAL)
    _draw_blush(canvas, cx + 82, cy + 20, 27, 15, BLUSH_CORAL)
    d = ImageDraw.Draw(canvas)

    # Mắt kawaii long lanh
    _draw_kawaii_eye(d, cx - 52, cy - 4, 21, 23, iris_color=(28, 42, 38, 255), warm_glow=(52, 211, 153, 175))
    _draw_kawaii_eye(d, cx + 52, cy - 4, 21, 23, iris_color=(28, 42, 38, 255), warm_glow=(52, 211, 153, 175))

    # Hai lỗ mũi rồng nhỏ xíu + miệng cười kèm 2 răng nanh chibi
    d.ellipse(_ellipse_box(cx - 14, cy + 22, 6, 5), fill=jade_deep)
    d.ellipse(_ellipse_box(cx + 14, cy + 22, 6, 5), fill=jade_deep)
    d.arc(_ellipse_box(cx, cy + 16, 48, 34), 16, 164, fill=INK, width=7)
    d.polygon([(cx - 24, cy + 44), (cx - 15, cy + 60), (cx - 6, cy + 48)], fill=WHITE, outline=INK, width=4)
    d.polygon([(cx + 24, cy + 44), (cx + 15, cy + 60), (cx + 6, cy + 48)], fill=WHITE, outline=INK, width=4)


def _draw_ky_lan(canvas: Image.Image) -> None:
    d = ImageDraw.Draw(canvas)
    pearl = (255, 250, 255, 255)
    muzzle = (255, 228, 244, 255)
    mane_pink = (244, 114, 182, 255)
    mane_sky = (56, 189, 248, 255)
    mane_purple = (192, 132, 252, 255)
    gold = (253, 224, 71, 255)
    gold_stripe = (245, 158, 11, 255)
    cx, cy = 300, 332

    # Bờm tóc cầu vồng xòe nhẹ hai bên sau đầu
    _draw_rotated_ellipse(canvas, cx - 122, cy + 10, 44, 62, 24, mane_sky, outline=INK, width=11)
    _draw_rotated_ellipse(canvas, cx + 122, cy + 10, 44, 62, -24, mane_purple, outline=INK, width=11)

    # Hai tai trắng viền hồng nhọn xinh
    d = ImageDraw.Draw(canvas)
    left_ear = [(202, 266), (178, 168), (264, 214)]
    right_ear = [(336, 214), (422, 168), (398, 266)]
    _draw_rounded_triangle_poly(d, left_ear, pearl, INK, stroke=22)
    _draw_rounded_triangle_poly(d, right_ear, pearl, INK, stroke=22)
    _draw_inner_rounded_poly(d, [(212, 250), (196, 192), (248, 220)], PINK_INNER, stroke=9)
    _draw_inner_rounded_poly(d, [(352, 220), (404, 192), (388, 250)], PINK_INNER, stroke=9)

    # Chiếc sừng xoắn vàng rực rỡ ngay chính giữa trán
    horn = [(cx - 28, cy - 92), (cx, cy - 208), (cx + 28, cy - 92)]
    _draw_rounded_triangle_poly(d, horn, gold, INK, stroke=20)
    # Vạch xoắn sừng
    d.line([(cx - 18, cy - 118), (cx + 22, cy - 104)], fill=gold_stripe, width=9)
    d.line([(cx - 12, cy - 148), (cx + 16, cy - 134)], fill=gold_stripe, width=8)
    d.line([(cx - 6, cy - 176), (cx + 10, cy - 166)], fill=gold_stripe, width=7)

    # Đầu tròn trắng ngọc mộng mơ
    d.ellipse(_ellipse_box(cx, cy, 134, 114), fill=pearl, outline=INK, width=12)

    # Mõm hồng phấn pastel nhẹ nhàng
    d.ellipse(_ellipse_box(cx, cy + 48, 86, 48), fill=muzzle)

    # Mái tóc cầu vồng 3 lớp bồng bềnh trước trán
    _draw_rotated_ellipse(canvas, cx - 50, cy - 72, 46, 28, 24, mane_pink, outline=INK, width=10)
    _draw_rotated_ellipse(canvas, cx + 48, cy - 72, 46, 28, -24, mane_sky, outline=INK, width=10)
    _draw_rotated_ellipse(canvas, cx, cy - 82, 44, 28, 4, mane_purple, outline=INK, width=10)

    # Má hồng dịu ngọt
    _draw_blush(canvas, cx - 78, cy + 20, 27, 15, (255, 128, 176, 170))
    _draw_blush(canvas, cx + 78, cy + 20, 27, 15, (255, 128, 176, 170))
    d = ImageDraw.Draw(canvas)

    # Đôi mắt long lanh sắc tím mộng mơ
    _draw_kawaii_eye(d, cx - 50, cy - 4, 21, 23, iris_color=(59, 32, 82, 255), warm_glow=(232, 121, 249, 175))
    _draw_kawaii_eye(d, cx + 50, cy - 4, 21, 23, iris_color=(59, 32, 82, 255), warm_glow=(232, 121, 249, 175))

    # Hai lỗ mũi tí hon + nụ cười ngọt ngào
    d.ellipse(_ellipse_box(cx - 12, cy + 26, 4.5, 4), fill=INK_SOFT)
    d.ellipse(_ellipse_box(cx + 12, cy + 26, 4.5, 4), fill=INK_SOFT)
    d.arc(_ellipse_box(cx, cy + 22, 34, 26), 18, 162, fill=INK, width=7)

    # Ngôi sao 4 cánh lấp lánh gần sừng (giữ khung gọn để đầu kỳ lân to rõ hơn ở 48px)
    sx, sy = cx + 76, cy - 150
    star = [(sx, sy - 16), (sx + 5, sy - 5), (sx + 16, sy), (sx + 5, sy + 5), (sx, sy + 16), (sx - 5, sy + 5), (sx - 16, sy), (sx - 5, sy - 5)]
    d.polygon(star, fill=gold, outline=INK, width=4)


def _draw_phuong_hoang(canvas: Image.Image) -> None:
    d = ImageDraw.Draw(canvas)
    crimson = (239, 68, 92, 255)
    orange = (251, 146, 60, 255)
    gold = (253, 224, 71, 255)
    gold_beak = (245, 158, 11, 255)
    cream_gold = (255, 242, 206, 255)
    cx, cy = 300, 326

    # Lông vũ má xòe ôm gọn hai bên mặt để khuôn mặt to rõ ở kích thước nhỏ
    left_plume1 = [(194, 290), (144, 270), (168, 328)]
    left_plume2 = [(198, 330), (150, 350), (192, 378)]
    right_plume1 = [(406, 290), (456, 270), (432, 328)]
    right_plume2 = [(402, 330), (450, 350), (408, 378)]
    _draw_rounded_triangle_poly(d, left_plume1, orange, INK, stroke=18)
    _draw_rounded_triangle_poly(d, left_plume2, gold, INK, stroke=18)
    _draw_rounded_triangle_poly(d, right_plume1, orange, INK, stroke=18)
    _draw_rounded_triangle_poly(d, right_plume2, gold, INK, stroke=18)

    # Mào lửa 3 chỏm hoàng kim kiêu sa trên đỉnh đầu
    _draw_rotated_ellipse(canvas, cx - 42, cy - 116, 19, 44, 28, orange, outline=INK, width=11)
    _draw_rotated_ellipse(canvas, cx + 42, cy - 116, 19, 44, -28, orange, outline=INK, width=11)
    _draw_rotated_ellipse(canvas, cx, cy - 130, 23, 52, 0, crimson, outline=INK, width=12)
    _draw_rotated_ellipse(canvas, cx, cy - 134, 11, 30, 0, gold)

    # Đầu tròn đỏ san hô rực rỡ
    d = ImageDraw.Draw(canvas)
    d.ellipse(_ellipse_box(cx, cy, 138, 116), fill=crimson, outline=INK, width=12)

    # Vùng lông mặt vàng kem sáng rực làm nổi mắt & mỏ
    d.ellipse(_ellipse_box(cx - 45, cy + 8, 68, 63), fill=cream_gold)
    d.ellipse(_ellipse_box(cx + 45, cy + 8, 68, 63), fill=cream_gold)
    d.ellipse(_ellipse_box(cx, cy + 44, 94, 55), fill=cream_gold)

    # Ấn giọt lửa vàng óng trên trán
    gem = [(cx, cy - 82), (cx + 18, cy - 52), (cx, cy - 34), (cx - 18, cy - 52)]
    _draw_rounded_triangle_poly(d, gem, gold, INK, stroke=10)
    d.ellipse(_ellipse_box(cx - 4, cy - 56, 5, 5), fill=WHITE)

    # Má hồng cam ấm
    _draw_blush(canvas, cx - 78, cy + 28, 27, 15, BLUSH_CORAL)
    _draw_blush(canvas, cx + 78, cy + 28, 27, 15, BLUSH_CORAL)
    d = ImageDraw.Draw(canvas)

    # Đôi mắt phượng long lanh ánh vàng cam
    _draw_kawaii_eye(d, cx - 50, cy + 2, 21, 23, iris_color=(72, 28, 30, 255), warm_glow=(251, 146, 60, 180))
    _draw_kawaii_eye(d, cx + 50, cy + 2, 21, 23, iris_color=(72, 28, 30, 255), warm_glow=(251, 146, 60, 180))

    # Chiếc mỏ vàng bo tròn kiêu hãnh
    beak_pts = [(cx - 25, cy + 22), (cx + 25, cy + 22), (cx, cy + 56)]
    _draw_rounded_triangle_poly(d, beak_pts, gold_beak, INK, stroke=12)
    d.ellipse(_ellipse_box(cx - 7, cy + 27, 7, 4), fill=(254, 240, 138, 225))


def _draw_cuu_vi_ho(canvas: Image.Image) -> None:
    d = ImageDraw.Draw(canvas)
    snow = (255, 252, 252, 255)
    vermilion = (239, 68, 68, 255)
    crimson_soft = (252, 165, 165, 255)
    berry = (88, 34, 44, 255)
    cx, cy = 282, 326

    # Chùm 3 đuôi bông trắng chóp đỏ son xòe rõ phía bên phải thấp hơn tai
    for ang, ox, oy in ((-66, 136, 72), (-40, 152, 28), (-16, 140, -18)):
        _draw_rotated_ellipse(canvas, cx + ox, cy + oy, 30, 58, ang, snow, outline=INK, width=11)
        tip_rad = math.radians(-ang)
        tx = cx + ox + math.sin(tip_rad) * 30
        ty = cy + oy - math.cos(tip_rad) * 30
        _draw_rotated_ellipse(canvas, tx, ty, 20, 26, ang, vermilion)

    # Hai tai hồ ly dài nhọn chóp đỏ son
    d = ImageDraw.Draw(canvas)
    left_ear = [(188, 256), (156, 128), (254, 202)]
    right_ear = [(310, 202), (408, 128), (376, 256)]
    _draw_rounded_triangle_poly(d, left_ear, snow, INK, stroke=22)
    _draw_rounded_triangle_poly(d, right_ear, snow, INK, stroke=22)
    _draw_inner_rounded_poly(d, [(168, 170), (156, 128), (198, 162)], vermilion, stroke=12)
    _draw_inner_rounded_poly(d, [(396, 170), (408, 128), (366, 162)], vermilion, stroke=12)
    _draw_inner_rounded_poly(d, [(200, 244), (188, 186), (238, 214)], crimson_soft, stroke=9)
    _draw_inner_rounded_poly(d, [(326, 214), (376, 186), (364, 244)], crimson_soft, stroke=9)

    # Khuôn mặt hồ ly trắng xốp với chùm má lông liền khối
    left_tuft = [(160, 282), (134, 334), (194, 392), (254, 368)]
    right_tuft = [(404, 282), (430, 334), (370, 392), (310, 368)]
    d.ellipse(_ellipse_box(cx, cy, 134, 110), fill=INK)
    _draw_rounded_triangle_poly(d, left_tuft, INK, INK, stroke=22)
    _draw_rounded_triangle_poly(d, right_tuft, INK, INK, stroke=22)
    _draw_inner_rounded_poly(d, left_tuft, snow, stroke=4)
    _draw_inner_rounded_poly(d, right_tuft, snow, stroke=4)
    d.ellipse(_ellipse_box(cx, cy, 122, 99), fill=snow)

    # Ấn đỏ thần thoại 3 cánh (ngọn lửa hồ ly) nâng cao thoáng đãng giữa trán
    _draw_rotated_ellipse(canvas, cx - 18, cy - 60, 9, 17, 26, vermilion)
    _draw_rotated_ellipse(canvas, cx + 18, cy - 60, 9, 17, -26, vermilion)
    _draw_rotated_ellipse(canvas, cx, cy - 66, 10, 23, 0, vermilion)

    # Nét kẻ mắt đỏ son mảnh ở khóe mắt ngoài (cực chất hồ ly!)
    d = ImageDraw.Draw(canvas)
    d.polygon([(cx - 66, cy - 10), (cx - 94, cy - 22), (cx - 70, cy + 4)], fill=vermilion)
    d.polygon([(cx + 66, cy - 10), (cx + 94, cy - 22), (cx + 70, cy + 4)], fill=vermilion)

    _draw_blush(canvas, cx - 72, cy + 28, 24, 14, (255, 130, 152, 165))
    _draw_blush(canvas, cx + 72, cy + 28, 24, 14, (255, 130, 152, 165))
    d = ImageDraw.Draw(canvas)

    _draw_kawaii_eye(d, cx - 48, cy - 2, 19, 21, iris_color=berry, warm_glow=(248, 113, 113, 175))
    _draw_kawaii_eye(d, cx + 48, cy - 2, 19, 21, iris_color=berry, warm_glow=(248, 113, 113, 175))

    d.ellipse(_ellipse_box(cx, cy + 28, 15, 11), fill=berry)
    d.ellipse(_ellipse_box(cx - 4, cy + 24, 5, 3), fill=WHITE)
    _draw_w_smile(d, cx, cy + 44, span=17, drop=11, width=6, color=INK)


def _draw_bach_ho(canvas: Image.Image) -> None:
    d = ImageDraw.Draw(canvas)
    ice_white = (244, 249, 255, 255)
    sapphire = (30, 58, 95, 255)
    ice_blue = (125, 211, 252, 255)
    cyan_glow = (56, 189, 248, 190)
    cx, cy = 300, 318

    # Hai tai hổ tròn viền xanh navy đậm
    d.ellipse(_ellipse_box(198, 206, 50, 48), fill=sapphire, outline=INK, width=12)
    d.ellipse(_ellipse_box(402, 206, 50, 48), fill=sapphire, outline=INK, width=12)
    d.ellipse(_ellipse_box(200, 210, 26, 24), fill=ice_blue)
    d.ellipse(_ellipse_box(400, 210, 26, 24), fill=ice_blue)

    # Đầu hổ trắng xanh băng kèm chùm lông má xốp hai bên
    left_cheek = [(174, 290), (144, 336), (192, 376), (242, 356)]
    right_cheek = [(426, 290), (456, 336), (408, 376), (358, 356)]
    d.ellipse(_ellipse_box(cx, cy, 138, 116), fill=INK)
    _draw_rounded_triangle_poly(d, left_cheek, INK, INK, stroke=20)
    _draw_rounded_triangle_poly(d, right_cheek, INK, INK, stroke=20)
    _draw_inner_rounded_poly(d, left_cheek, ice_white, stroke=4)
    _draw_inner_rounded_poly(d, right_cheek, ice_white, stroke=4)
    d.ellipse(_ellipse_box(cx, cy, 126, 104), fill=ice_white)

    # Vằn hổ xanh sapphire đặc trưng hai bên má
    for sign in (-1, 1):
        d.line([(cx + sign * 124, cy - 28), (cx + sign * 92, cy - 18)], fill=sapphire, width=13)
        d.line([(cx + sign * 130, cy + 4), (cx + sign * 96, cy + 6)], fill=sapphire, width=13)
        d.line([(cx + sign * 116, cy + 34), (cx + sign * 90, cy + 28)], fill=sapphire, width=11)

    # Ấn chữ "Vương" (王) uy nghi giữa trán Bạch Hổ
    d.line([(cx - 26, cy - 82), (cx + 26, cy - 82)], fill=sapphire, width=11)
    d.line([(cx - 20, cy - 62), (cx + 20, cy - 62)], fill=sapphire, width=10)
    d.line([(cx - 28, cy - 42), (cx + 28, cy - 42)], fill=sapphire, width=11)
    d.line([(cx, cy - 82), (cx, cy - 42)], fill=sapphire, width=10)

    # Vùng mõm trắng tinh nổi bật
    d.ellipse(_ellipse_box(cx - 28, cy + 38, 38, 30), fill=WHITE)
    d.ellipse(_ellipse_box(cx + 28, cy + 38, 38, 30), fill=WHITE)
    d.ellipse(_ellipse_box(cx, cy + 22, 34, 22), fill=WHITE)

    _draw_blush(canvas, cx - 78, cy + 28, 25, 14, (147, 197, 253, 175))
    _draw_blush(canvas, cx + 78, cy + 28, 25, 14, (147, 197, 253, 175))
    d = ImageDraw.Draw(canvas)

    # Đôi mắt xanh băng sắc sảo nhưng siêu đáng yêu
    _draw_kawaii_eye(d, cx - 50, cy - 4, 20, 22, iris_color=(20, 38, 68, 255), warm_glow=cyan_glow)
    _draw_kawaii_eye(d, cx + 50, cy - 4, 20, 22, iris_color=(20, 38, 68, 255), warm_glow=cyan_glow)

    _draw_heart_nose(d, cx, cy + 22, scale=0.84, fill=NOSE_PINK, outline=INK, width=4)
    _draw_w_smile(d, cx, cy + 42, span=20, drop=13, width=7)


DRAWERS = {
    "meo_cam": _draw_meo_cam,
    "cun_corgi": _draw_cun_corgi,
    "tho_hong": _draw_tho_hong,
    "gau_truc": _draw_gau_truc,
    "cao_nho": _draw_cao_nho,
    "ech_xanh": _draw_ech_xanh,
    "vit_vang": _draw_vit_vang,
    "heo_hong": _draw_heo_hong,
    "chim_canh_cut": _draw_chim_canh_cut,
    "capybara": _draw_capybara,
    "rong_con": _draw_rong_con,
    "ky_lan": _draw_ky_lan,
    "phuong_hoang": _draw_phuong_hoang,
    "cuu_vi_ho": _draw_cuu_vi_ho,
    "bach_ho": _draw_bach_ho,
}


def render_cursor_master(animal: AnimalCursor, include_pointer: bool = True) -> Image.Image:
    """Vẽ bản gốc 512×512 RGBA thống nhất gồm đầu thú lớn + mũi tên mini + viền trắng sticker."""
    artwork = Image.new("RGBA", (MASTER_CANVAS_SIZE, MASTER_CANVAS_SIZE), (0, 0, 0, 0))
    head_layer = Image.new("RGBA", (MASTER_CANVAS_SIZE, MASTER_CANVAS_SIZE), (0, 0, 0, 0))
    DRAWERS[animal.id](head_layer)

    if include_pointer:
        # Phóng nhẹ đầu thú và dịch sát về phía mũi tên để tạo thành 1 sticker gắn kết rõ nét
        bbox = head_layer.getbbox()
        if bbox:
            cropped = head_layer.crop(bbox)
            scale = min(358 / cropped.width, 358 / cropped.height)
            new_w = int(round(cropped.width * scale))
            new_h = int(round(cropped.height * scale))
            scaled = cropped.resize((new_w, new_h), Image.Resampling.LANCZOS)
            paste_x = min(MASTER_CANVAS_SIZE - 26 - new_w, max(108, 286 - new_w // 2))
            paste_y = min(MASTER_CANVAS_SIZE - 26 - new_h, max(102, 294 - new_h // 2))
            _draw_pointer_tip(artwork, animal.pointer_color)
            artwork.alpha_composite(scaled, (paste_x, paste_y))
        else:
            _draw_pointer_tip(artwork, animal.pointer_color)
            artwork.alpha_composite(head_layer)
    else:
        artwork.alpha_composite(head_layer)

    return _apply_sticker_outline_and_shadow(artwork)


def render_app_icon_master() -> Image.Image:
    """Tạo icon ứng dụng từ mẫu Mèo Cam căn giữa nền tròn pastel."""
    size = MASTER_CANVAS_SIZE
    cat_art = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    _draw_meo_cam(cat_art)

    # Cắt khung quanh khuôn mặt mèo và phóng lớn cho rõ khi ở 16×16 / 32×32
    bbox = cat_art.getbbox()
    if bbox:
        cropped = cat_art.crop(bbox)
        scale = min(370 / cropped.width, 370 / cropped.height)
        resized = cropped.resize(
            (int(cropped.width * scale), int(cropped.height * scale)),
            Image.Resampling.LANCZOS,
        )
    else:
        resized = cat_art

    icon = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(icon)
    # Nền tròn bo góc mềm màu gradient hồng-cam nhẹ (giả lập 2 lớp)
    d.rounded_rectangle((28, 28, size - 28, size - 28), radius=128, fill=(255, 224, 198, 255), outline=(251, 146, 60, 255), width=14)
    d.rounded_rectangle((46, 46, size - 46, size - 46), radius=112, fill=(255, 241, 224, 255))

    paste_x = (size - resized.width) // 2
    paste_y = (size - resized.height) // 2 + 12
    icon.alpha_composite(resized, (paste_x, paste_y))
    return icon


def _load_preview_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for path in candidates:
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def build_contact_sheet(
    masters: dict[str, Image.Image],
    output_path: Path,
) -> None:
    """Xuất ảnh tổng hợp toàn bộ mẫu trên nền sáng/tối + khung 1:1 48px có đánh dấu hotspot."""
    cols = 5
    cell_w, cell_h = 200, 190
    margin = 24
    header_h = 56
    section_gap = 34

    rows_per_grid = (len(ANIMALS) + cols - 1) // cols
    grid_h = rows_per_grid * cell_h
    actual_cols = 10
    actual_rows = (len(ANIMALS) + actual_cols - 1) // actual_cols
    actual_row_h = 108
    actual_box_h = actual_rows * actual_row_h + 10

    width = margin * 2 + cols * cell_w
    height = (
        margin
        + header_h
        + grid_h
        + section_gap
        + header_h
        + grid_h
        + section_gap
        + header_h
        + actual_box_h
        + margin
    )

    sheet = Image.new("RGBA", (width, height), (226, 232, 240, 255))
    d = ImageDraw.Draw(sheet)
    title_font = _load_preview_font(22)
    label_font = _load_preview_font(14)

    def draw_grid(top_y: int, title: str, bg_color: tuple[int, int, int, int], text_color: tuple[int, int, int, int]) -> None:
        d.text((margin, top_y + 12), title, fill=(15, 23, 42, 255), font=title_font)
        box_top = top_y + header_h
        d.rounded_rectangle(
            (margin - 6, box_top - 6, width - margin + 6, box_top + grid_h + 6),
            radius=16,
            fill=bg_color,
        )
        for idx, animal in enumerate(ANIMALS):
            r = idx // cols
            c = idx % cols
            x0 = margin + c * cell_w
            y0 = box_top + r * cell_h
            thumb = masters[animal.id].resize((132, 132), Image.Resampling.LANCZOS)
            tx = x0 + (cell_w - 132) // 2
            ty = y0 + 12
            sheet.alpha_composite(thumb, (tx, ty))
            label = f"✦ {animal.name}" if animal.category == "mythical" else animal.name
            bbox = d.textbbox((0, 0), label, font=label_font)
            tw = bbox[2] - bbox[0]
            lbl_color = _hex_rgba(animal.accent) if (animal.category == "mythical" and bg_color[0] < 100) else text_color
            d.text((x0 + (cell_w - tw) // 2, y0 + 154), label, fill=lbl_color, font=label_font)

    count = len(ANIMALS)
    y_light = margin
    draw_grid(y_light, f"{count} mẫu con trỏ (10 thú cưng + 5 huyền thoại) — Nền sáng (#F8FAFC)", (248, 250, 252, 255), (30, 41, 59, 255))

    y_dark = y_light + header_h + grid_h + section_gap
    draw_grid(y_dark, f"{count} mẫu con trỏ (10 thú cưng + 5 huyền thoại) — Nền tối (#0F172A)", (15, 23, 42, 255), (241, 245, 249, 255))

    y_actual = y_dark + header_h + grid_h + section_gap
    d.text((margin, y_actual + 12), "Kích thước thực 48×48px (dấu chữ thập đỏ = hotspot click)", fill=(15, 23, 42, 255), font=title_font)
    box_top = y_actual + header_h
    d.rounded_rectangle(
        (margin - 6, box_top - 6, width - margin + 6, box_top + actual_box_h + 6),
        radius=16,
        fill=(30, 41, 59, 255),
    )
    slot_w = (width - margin * 2) // actual_cols
    hx, hy = hotspot_for_size(48)
    for idx, animal in enumerate(ANIMALS):
        ar = idx // actual_cols
        ac = idx % actual_cols
        x0 = margin + ac * slot_w
        y0 = box_top + 6 + ar * actual_row_h
        img48 = masters[animal.id].resize((48, 48), Image.Resampling.LANCZOS)
        px = x0 + (slot_w - 48) // 2
        py = y0 + 16
        sheet.alpha_composite(img48, (px, py))
        d.line([(px + hx - 6, py + hy), (px + hx + 6, py + hy)], fill=(239, 68, 68, 255), width=2)
        d.line([(px + hx, py + hy - 6), (px + hx, py + hy + 6)], fill=(239, 68, 68, 255), width=2)
        short = animal.name
        bbox = d.textbbox((0, 0), short, font=label_font)
        tw = bbox[2] - bbox[0]
        txt_col = _hex_rgba(animal.accent) if animal.category == "mythical" else (226, 232, 240, 255)
        d.text((x0 + (slot_w - tw) // 2, y0 + 74), short, fill=txt_col, font=label_font)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.convert("RGB").save(output_path, format="PNG")


def generate_all(sheet_path: Path | None = None) -> None:
    """Sinh toàn bộ assets PNG, .cur và icon ứng dụng."""
    assets_dir = PROJECT_ROOT / "assets"
    previews_dir = assets_dir / "previews"
    cursors_dir = assets_dir / "cursors"
    previews_dir.mkdir(parents=True, exist_ok=True)
    cursors_dir.mkdir(parents=True, exist_ok=True)

    masters: dict[str, Image.Image] = {}
    for animal in ANIMALS:
        master = render_cursor_master(animal, include_pointer=True)
        masters[animal.id] = master

        for size in PREVIEW_SIZES:
            resized = master.resize((size, size), Image.Resampling.LANCZOS)
            resized.save(previews_dir / f"{animal.id}_{size}.png", format="PNG")

        for size in SUPPORTED_SIZES:
            resized = master.resize((size, size), Image.Resampling.LANCZOS)
            hx, hy = hotspot_for_size(size)
            cur_bytes = encode_cur(size, size, resized.tobytes(), hotspot_x=hx, hotspot_y=hy)
            (cursors_dir / f"{animal.id}_{size}.cur").write_bytes(cur_bytes)

    icon_master = render_app_icon_master()
    icon_master.resize((128, 128), Image.Resampling.LANCZOS).save(assets_dir / "app_icon.png", format="PNG")
    ico_frames = []
    for icon_size in (16, 32, 48, 64):
        frame = icon_master.resize((icon_size, icon_size), Image.Resampling.LANCZOS)
        ico_frames.append((icon_size, icon_size, frame.tobytes()))
    (assets_dir / "app_icon.ico").write_bytes(encode_ico(ico_frames))

    if sheet_path is not None:
        build_contact_sheet(masters, sheet_path)

    print(
        f"Đã sinh thành công {len(ANIMALS)} mẫu con trỏ: "
        f"{len(ANIMALS) * len(PREVIEW_SIZES)} PNG, "
        f"{len(ANIMALS) * len(SUPPORTED_SIZES)} CUR, app_icon.png & app_icon.ico."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Sinh tài nguyên con trỏ động vật dễ thương.")
    parser.add_argument("--sheet", type=Path, default=None, help="Đường dẫn xuất ảnh contact sheet để duyệt.")
    args = parser.parse_args()
    generate_all(sheet_path=args.sheet)


if __name__ == "__main__":
    main()
