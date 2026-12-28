"""Multi-resolution Windows .cur encoder, validator, and decoder (32-bit BGRA DIB & PNG)."""

from __future__ import annotations

import io
import struct
from dataclasses import dataclass

from PIL import Image

ICONDIR_STRUCT = struct.Struct("<HHH")
ICONDIRENTRY_STRUCT = struct.Struct("<BBBBHHII")
BITMAPINFOHEADER_STRUCT = struct.Struct("<IIIHHIIIIII")

TYPE_CURSOR = 2
DIB_HEADER_SIZE = 40
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
ALPHA_TRANSPARENT_THRESHOLD = 16

EXTENDED_HIDPI_SIZES: tuple[int, ...] = (
    32,
    48,
    60,
    64,
    72,
    84,
    96,
    120,
    128,
    144,
    192,
    256,
)
DIB_MAX_SIZE = 96


@dataclass(frozen=True)
class CurEntry:
    """Metadata and raw payload for one layer inside a Windows .cur file."""

    width: int
    height: int
    hotspot_x: int
    hotspot_y: int
    is_png: bool
    payload: bytes


def encode_dib_bgra_with_mask_image(img: Image.Image) -> bytes:
    """Encode a Pillow image as a 32-bit BGRA bottom-up DIB with a 1-bit AND mask."""
    rgba = img.convert("RGBA")
    w, h = rgba.size
    if not (1 <= w <= 256 and 1 <= h <= 256):
        raise ValueError(f"Kích thước ảnh phải trong khoảng 1..256, nhận được: {w}x{h}")

    a = rgba.getchannel("A")
    nonzero_mask = a.point(lambda p: 255 if p > 0 else 0)
    clean = Image.composite(rgba, Image.new("RGBA", (w, h), (0, 0, 0, 0)), nonzero_mask)
    xor_bytes = clean.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes("raw", "BGRA")

    and_1bit = a.transpose(Image.Transpose.FLIP_TOP_BOTTOM).point(
        lambda p: 255 if p < ALPHA_TRANSPARENT_THRESHOLD else 0, mode="1"
    )
    raw_row_len = (w + 7) // 8
    mask_stride = ((w + 31) // 32) * 4
    raw_and = and_1bit.tobytes()
    if raw_row_len == mask_stride:
        and_bytes = raw_and
    else:
        pad = b"\x00" * (mask_stride - raw_row_len)
        and_bytes = b"".join(
            raw_and[y * raw_row_len : (y + 1) * raw_row_len] + pad for y in range(h)
        )

    header = BITMAPINFOHEADER_STRUCT.pack(
        DIB_HEADER_SIZE,
        w,
        h * 2,
        1,
        32,
        0,
        len(xor_bytes) + len(and_bytes),
        0,
        0,
        0,
        0,
    )
    return header + xor_bytes + and_bytes


def encode_png_image(img: Image.Image) -> bytes:
    """Encode a Pillow image as an RGBA PNG payload suitable for Vista+ .cur entries."""
    rgba = img.convert("RGBA")
    buf = io.BytesIO()
    rgba.save(buf, format="PNG", compress_level=6)
    return buf.getvalue()


def encode_multi_cur(frames: list[tuple[Image.Image, int, int, bool]]) -> bytes:
    """Build a Windows .cur file containing one or more (image, hotspot_x, hotspot_y, use_png) frames."""
    if not frames:
        raise ValueError("Cần ít nhất một frame để tạo file .cur")

    prepared: list[tuple[int, int, int, int, bytes]] = []
    for img, hx, hy, use_png in frames:
        w, h = img.size
        if not (1 <= w <= 256 and 1 <= h <= 256):
            raise ValueError(f"Kích thước ảnh phải trong khoảng 1..256, nhận được: {w}x{h}")
        if not (0 <= hx < w and 0 <= hy < h):
            raise ValueError(f"Hotspot ({hx}, {hy}) nằm ngoài kích thước {w}x{h}")
        payload = encode_png_image(img) if use_png else encode_dib_bgra_with_mask_image(img)
        prepared.append((w, h, int(hx), int(hy), payload))

    icondir = ICONDIR_STRUCT.pack(0, TYPE_CURSOR, len(prepared))
    offset = ICONDIR_STRUCT.size + ICONDIRENTRY_STRUCT.size * len(prepared)
    entries = bytearray()
    payloads = bytearray()

    for w, h, hx, hy, payload in prepared:
        entry_w = 0 if w == 256 else w
        entry_h = 0 if h == 256 else h
        entries.extend(
            ICONDIRENTRY_STRUCT.pack(
                entry_w,
                entry_h,
                0,
                0,
                hx,
                hy,
                len(payload),
                offset,
            )
        )
        payloads.extend(payload)
        offset += len(payload)

    return icondir + bytes(entries) + bytes(payloads)


def encode_single_cur_dib(img: Image.Image, hotspot_x: int, hotspot_y: int) -> bytes:
    """Build a single-frame 32-bit BGRA DIB .cur file."""
    return encode_multi_cur([(img, hotspot_x, hotspot_y, False)])


def parse_cur_entries(data: bytes) -> list[CurEntry]:
    """Validate binary structure of a Windows .cur file and return all embedded entries."""
    if len(data) < ICONDIR_STRUCT.size:
        raise ValueError("Dữ liệu .cur quá ngắn")

    reserved, img_type, count = ICONDIR_STRUCT.unpack_from(data, 0)
    if reserved != 0 or img_type != TYPE_CURSOR or count < 1:
        raise ValueError(
            f"Header .cur không hợp lệ (reserved={reserved}, type={img_type}, count={count})"
        )

    min_header_end = ICONDIR_STRUCT.size + count * ICONDIRENTRY_STRUCT.size
    if len(data) < min_header_end:
        raise ValueError("Bảng ICONDIRENTRY trong .cur bị cắt cụt")

    result: list[CurEntry] = []
    for idx in range(count):
        entry_off = ICONDIR_STRUCT.size + idx * ICONDIRENTRY_STRUCT.size
        entry_w, entry_h, _colors, _res, hx, hy, size_in_res, offset = (
            ICONDIRENTRY_STRUCT.unpack_from(data, entry_off)
        )
        w = 256 if entry_w == 0 else entry_w
        h = 256 if entry_h == 0 else entry_h

        if offset < min_header_end:
            raise ValueError(f"Offset dữ liệu ảnh #{idx} không hợp lệ: {offset}")
        if offset + size_in_res > len(data):
            raise ValueError(f"Dữ liệu ảnh #{idx} trong .cur bị cắt cụt")
        if not (0 <= hx < w and 0 <= hy < h):
            raise ValueError(f"Hotspot #{idx} ({hx}, {hy}) nằm ngoài kích thước {w}x{h}")

        payload = data[offset : offset + size_in_res]
        if payload.startswith(PNG_SIGNATURE):
            if len(payload) < 24 or payload[12:16] != b"IHDR":
                raise ValueError(f"Header PNG #{idx} không hợp lệ")
            png_w, png_h = struct.unpack_from(">II", payload, 16)
            if png_w != w or png_h != h:
                raise ValueError(
                    f"Kích thước PNG #{idx} không khớp entry ({png_w}x{png_h} vs {w}x{h})"
                )
            result.append(
                CurEntry(
                    width=w,
                    height=h,
                    hotspot_x=hx,
                    hotspot_y=hy,
                    is_png=True,
                    payload=payload,
                )
            )
            continue

        if len(payload) < BITMAPINFOHEADER_STRUCT.size:
            raise ValueError(f"Header DIB #{idx} quá ngắn")

        (
            bi_size,
            bi_width,
            bi_height,
            bi_planes,
            bi_bit_count,
            bi_compression,
            _bi_size_image,
            _bi_x_ppm,
            _bi_y_ppm,
            _bi_clr_used,
            _bi_clr_important,
        ) = BITMAPINFOHEADER_STRUCT.unpack_from(payload, 0)

        if bi_size != DIB_HEADER_SIZE:
            raise ValueError(f"biSize #{idx} không hợp lệ: {bi_size}")
        if bi_width != w or bi_height != h * 2:
            raise ValueError(
                f"Kích thước DIB #{idx} không khớp entry ({bi_width}x{bi_height} vs {w}x{h * 2})"
            )
        if bi_planes != 1 or bi_bit_count not in (1, 4, 8, 24, 32):
            raise ValueError(
                f"Định dạng bit DIB #{idx} không hợp lệ: planes={bi_planes}, bits={bi_bit_count}"
            )
        if bi_compression != 0:
            raise ValueError(f"Kiểu nén DIB #{idx} chưa được hỗ trợ: {bi_compression}")
        if bi_bit_count == 32:
            mask_stride = ((w + 31) // 32) * 4
            expected_min = DIB_HEADER_SIZE + w * h * 4 + mask_stride * h
            if len(payload) < expected_min:
                raise ValueError(
                    f"Payload DIB 32-bit #{idx} quá nhỏ: {len(payload)} < {expected_min}"
                )

        result.append(
            CurEntry(
                width=w,
                height=h,
                hotspot_x=hx,
                hotspot_y=hy,
                is_png=False,
                payload=payload,
            )
        )

    return result


def decode_cur_entry_to_rgba(entry: CurEntry) -> Image.Image:
    """Decode a CurEntry payload (PNG or 32-bit BGRA DIB) into an RGBA Pillow image."""
    if entry.is_png:
        with Image.open(io.BytesIO(entry.payload)) as im:
            return im.convert("RGBA")

    w, h = entry.width, entry.height
    if len(entry.payload) < BITMAPINFOHEADER_STRUCT.size:
        raise ValueError("Payload DIB quá ngắn")
    bi_size, bi_width, bi_height, _planes, bi_bit_count, bi_comp = struct.unpack_from(
        "<IIIHHI", entry.payload, 0
    )
    if bi_size != DIB_HEADER_SIZE or bi_width != w or bi_height != h * 2 or bi_comp != 0:
        raise ValueError("Header DIB không khớp với CurEntry")
    if bi_bit_count != 32:
        raise ValueError(f"Chỉ hỗ trợ giải mã DIB 32-bit, nhận được {bi_bit_count}-bit")

    xor_end = DIB_HEADER_SIZE + w * h * 4
    if len(entry.payload) < xor_end:
        raise ValueError("Dữ liệu pixel BGRA trong DIB bị cắt cụt")
    xor_data = entry.payload[DIB_HEADER_SIZE:xor_end]
    return Image.frombytes("RGBA", (w, h), xor_data, "raw", "BGRA").transpose(
        Image.Transpose.FLIP_TOP_BOTTOM
    )
