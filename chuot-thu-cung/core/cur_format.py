"""Đóng gói và kiểm tra định dạng nhị phân Windows .cur và .ico (32-bit BGRA DIB)."""

from dataclasses import dataclass
from pathlib import Path
import struct

ICONDIR_STRUCT = struct.Struct("<HHH")
ICONDIRENTRY_STRUCT = struct.Struct("<BBBBHHII")
BITMAPINFOHEADER_STRUCT = struct.Struct("<IIIHHIIIIII")

TYPE_ICON = 1
TYPE_CURSOR = 2
DIB_HEADER_SIZE = 40
ALPHA_TRANSPARENT_THRESHOLD = 16


@dataclass(frozen=True)
class CurInfo:
    """Thông tin header đọc được từ một file con trỏ .cur."""

    width: int
    height: int
    hotspot_x: int
    hotspot_y: int
    bit_count: int
    frame_count: int


def _encode_dib_bgra_with_mask(width: int, height: int, rgba_bytes: bytes) -> bytes:
    """Mã hóa ảnh RGBA top-down thành DIB 32-bit BGRA bottom-up kèm 1-bit AND mask."""
    if not (1 <= width <= 256 and 1 <= height <= 256):
        raise ValueError(f"Kích thước ảnh phải trong khoảng 1..256, nhận được: {width}x{height}")

    expected_len = width * height * 4
    if len(rgba_bytes) != expected_len:
        raise ValueError(
            f"Dữ liệu RGBA không khớp kích thước: cần {expected_len} byte, nhận được {len(rgba_bytes)}"
        )

    # Mỗi dòng AND mask là 1 bit/pixel, đệm lên bội số của 4 byte (DWORD).
    mask_stride = ((width + 31) // 32) * 4
    xor_buf = bytearray(width * height * 4)
    and_buf = bytearray(mask_stride * height)

    row_len = width * 4
    for y in range(height):
        src_row_start = (height - 1 - y) * row_len  # đảo ngược sang bottom-up
        dst_xor_row_start = y * row_len
        dst_and_row_start = y * mask_stride

        for x in range(width):
            si = src_row_start + x * 4
            r = rgba_bytes[si]
            g = rgba_bytes[si + 1]
            b = rgba_bytes[si + 2]
            a = rgba_bytes[si + 3]

            di = dst_xor_row_start + x * 4
            if a == 0:
                xor_buf[di] = 0
                xor_buf[di + 1] = 0
                xor_buf[di + 2] = 0
                xor_buf[di + 3] = 0
            else:
                xor_buf[di] = b
                xor_buf[di + 1] = g
                xor_buf[di + 2] = r
                xor_buf[di + 3] = a

            if a < ALPHA_TRANSPARENT_THRESHOLD:
                byte_index = dst_and_row_start + (x >> 3)
                bit_mask = 0x80 >> (x & 7)
                and_buf[byte_index] |= bit_mask

    bi_size_image = len(xor_buf) + len(and_buf)
    header = BITMAPINFOHEADER_STRUCT.pack(
        DIB_HEADER_SIZE,  # biSize
        width,            # biWidth
        height * 2,       # biHeight (XOR + AND)
        1,                # biPlanes
        32,               # biBitCount
        0,                # biCompression (BI_RGB)
        bi_size_image,    # biSizeImage
        0,                # biXPelsPerMeter
        0,                # biYPelsPerMeter
        0,                # biClrUsed
        0,                # biClrImportant
    )
    return header + bytes(xor_buf) + bytes(and_buf)


def encode_cur(
    width: int,
    height: int,
    rgba_bytes: bytes,
    hotspot_x: int = 0,
    hotspot_y: int = 0,
) -> bytes:
    """Tạo file Windows .cur một frame từ dữ liệu pixel RGBA."""
    if not (0 <= hotspot_x < width and 0 <= hotspot_y < height):
        raise ValueError(
            f"Hotspot ({hotspot_x}, {hotspot_y}) nằm ngoài kích thước {width}x{height}"
        )

    dib = _encode_dib_bgra_with_mask(width, height, rgba_bytes)
    entry_w = 0 if width == 256 else width
    entry_h = 0 if height == 256 else height
    image_offset = ICONDIR_STRUCT.size + ICONDIRENTRY_STRUCT.size

    icondir = ICONDIR_STRUCT.pack(0, TYPE_CURSOR, 1)
    entry = ICONDIRENTRY_STRUCT.pack(
        entry_w,
        entry_h,
        0,          # bColorCount
        0,          # bReserved
        hotspot_x,  # wHotspotX
        hotspot_y,  # wHotspotY
        len(dib),   # dwBytesInRes
        image_offset,
    )
    return icondir + entry + dib


def encode_ico(frames: list[tuple[int, int, bytes]]) -> bytes:
    """Tạo file Windows .ico đa kích thước từ danh sách (width, height, rgba_bytes)."""
    if not frames:
        raise ValueError("Cần ít nhất một frame để tạo file .ico")

    dibs: list[bytes] = []
    for width, height, rgba_bytes in frames:
        dibs.append(_encode_dib_bgra_with_mask(width, height, rgba_bytes))

    icondir = ICONDIR_STRUCT.pack(0, TYPE_ICON, len(frames))
    offset = ICONDIR_STRUCT.size + ICONDIRENTRY_STRUCT.size * len(frames)
    entries = bytearray()
    payload = bytearray()

    for (width, height, _rgba), dib in zip(frames, dibs):
        entry_w = 0 if width == 256 else width
        entry_h = 0 if height == 256 else height
        entries.extend(
            ICONDIRENTRY_STRUCT.pack(
                entry_w,
                entry_h,
                0,
                0,
                1,          # wPlanes
                32,         # wBitCount
                len(dib),
                offset,
            )
        )
        payload.extend(dib)
        offset += len(dib)

    return icondir + bytes(entries) + bytes(payload)


def parse_cur_bytes(data: bytes) -> CurInfo:
    """Kiểm tra cấu trúc nhị phân và trả về thông tin của file .cur."""
    if len(data) < ICONDIR_STRUCT.size + ICONDIRENTRY_STRUCT.size:
        raise ValueError("Dữ liệu .cur quá ngắn")

    reserved, img_type, count = ICONDIR_STRUCT.unpack_from(data, 0)
    if reserved != 0 or img_type != TYPE_CURSOR or count < 1:
        raise ValueError(
            f"Header .cur không hợp lệ (reserved={reserved}, type={img_type}, count={count})"
        )

    entry_w, entry_h, _colors, _res, hx, hy, size_in_res, offset = ICONDIRENTRY_STRUCT.unpack_from(
        data, ICONDIR_STRUCT.size
    )
    width = 256 if entry_w == 0 else entry_w
    height = 256 if entry_h == 0 else entry_h

    if offset < ICONDIR_STRUCT.size + count * ICONDIRENTRY_STRUCT.size:
        raise ValueError("Offset dữ liệu ảnh trong .cur không hợp lệ")
    if offset + size_in_res > len(data):
        raise ValueError("Dữ liệu ảnh trong .cur bị cắt cụt")
    if size_in_res < BITMAPINFOHEADER_STRUCT.size:
        raise ValueError("Header DIB trong .cur quá ngắn")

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
    ) = BITMAPINFOHEADER_STRUCT.unpack_from(data, offset)

    if bi_size != DIB_HEADER_SIZE:
        raise ValueError(f"biSize không hợp lệ: {bi_size}")
    if bi_width != width or bi_height != height * 2:
        raise ValueError(
            f"Kích thước DIB không khớp entry ({bi_width}x{bi_height} vs {width}x{height * 2})"
        )
    if bi_planes != 1 or bi_bit_count not in (1, 4, 8, 24, 32):
        raise ValueError(f"Định dạng bit DIB không hợp lệ: planes={bi_planes}, bits={bi_bit_count}")
    if bi_compression != 0:
        raise ValueError(f"Kiểu nén DIB chưa được hỗ trợ: {bi_compression}")

    if not (0 <= hx < width and 0 <= hy < height):
        raise ValueError(f"Hotspot ({hx}, {hy}) nằm ngoài ảnh {width}x{height}")

    if bi_bit_count == 32:
        mask_stride = ((width + 31) // 32) * 4
        expected_min_size = DIB_HEADER_SIZE + width * height * 4 + mask_stride * height
        if size_in_res < expected_min_size:
            raise ValueError(
                f"Kích thước payload 32-bit quá nhỏ: {size_in_res} < {expected_min_size}"
            )

    return CurInfo(
        width=width,
        height=height,
        hotspot_x=hx,
        hotspot_y=hy,
        bit_count=bi_bit_count,
        frame_count=count,
    )


def validate_cur_file(path: Path) -> CurInfo:
    """Đọc và xác thực một file .cur trên ổ đĩa."""
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(f"Không tìm thấy file con trỏ: {file_path}")
    return parse_cur_bytes(file_path.read_bytes())
