# Chuột Thú Cưng — Đổi Con Trỏ Chuột Windows

Ứng dụng desktop Windows nhẹ nhàng viết bằng **Python Tkinter** (chỉ dùng thư viện chuẩn khi chạy, **không cần cài package ngoài**), giúp bạn thay đổi mũi tên chuột thành **15 mẫu động vật dễ thương & linh thú huyền thoại** có viền trắng sticker nổi bật trên cả nền sáng lẫn nền tối.

## Tính năng nổi bật

- **15 mẫu con trỏ chia thành 2 nhóm rõ ràng**:
  - **Thú cưng (10 mẫu)**: Mèo Cam, Cún Corgi, Thỏ Hồng, Gấu Trúc, Cáo Nhỏ, Ếch Cốm, Vịt Vàng, Heo Hồng, Cánh Cụt, Capybara.
  - **✦ Huyền thoại (5 mẫu)**: Rồng Con, Kỳ Lân, Phượng Hoàng, Cửu Vĩ Hồ, Bạch Hổ — kèm thẻ giới thiệu chi tiết ngay bên dưới.
- **3 kích thước sắc nét**: **32×32 px**, **48×48 px** (mặc định), **64×64 px**.
- **Viền trắng die-cut + bóng đổ nhẹ** giúp con trỏ rõ ràng trên cả giao diện Light Mode và Dark Mode của Windows.
- **Đầu mũi tên chuẩn xác (hotspot)** gắn ở góc trên-trái, dễ bấm trúng nút nhỏ và đường link.
- **Ô thử con trỏ trực tiếp** ngay trong ứng dụng: chuyển nhanh **Nền tối / Nền sáng**, rê chuột thử đúng kích thước thật và nhấp vào mục tiêu để kiểm tra độ chính xác.
- **Phạm vi linh hoạt**: chỉ đổi **Mũi tên chính (`Arrow`)**, hoặc đổi cả **Mũi tên + Bàn tay (`Hand`) + Đang tải (`AppStarting`)**.
- **An toàn tuyệt đối cho Windows**:
  - Tự động **sao lưu cấu hình Registry gốc một lần duy nhất** tại `%LOCALAPPDATA%\ChuotThuCung\backup_cursors.json`.
  - Sao chép file `.cur` đang dùng sang `%LOCALAPPDATA%\ChuotThuCung\active\` trước khi ghi Registry (không bao giờ trỏ vào thư mục tạm `_MEIPASS` của PyInstaller).
  - Nút **Mặc định Windows** khôi phục nguyên trạng chỉ với 1 lần nhấn.
  - Hỗ trợ tùy chọn **tạm thời trong phiên làm việc** (không sửa Registry).
- **Xuất / nhập file `.cur`**: xuất riêng từng mẫu, xuất trọn bộ 15 file `.cur`, hoặc áp dụng file `.cur` ngoài từ máy của bạn.
- Trên **Linux / macOS**, ứng dụng tự động mở ở **Chế độ xem trước** an toàn để bạn xem, thử và xuất file `.cur` mà không lỗi.

## Bộ sưu tập 10 bé thú cưng

| STT | Tên | Mã mẫu | Phong cách |
| :-: | :--- | :--- | :--- |
| 1 | **Mèo Cam** | `meo_cam` | Mập ú · Tinh tế |
| 2 | **Cún Corgi** | `cun_corgi` | Vui vẻ · Lè lưỡi |
| 3 | **Thỏ Hồng** | `tho_hong` | Bánh bèo · Nơ xinh |
| 4 | **Gấu Trúc** | `gau_truc` | Mũm mĩm · Lá trúc |
| 5 | **Cáo Nhỏ** | `cao_nho` | Tinh nghịch · Tai nhọn |
| 6 | **Ếch Cốm** | `ech_xanh` | Đáng yêu · Mắt to |
| 7 | **Vịt Vàng** | `vit_vang` | Mỏ cam · Rạng rỡ |
| 8 | **Heo Hồng** | `heo_hong` | Ú nu · Mũi tròn |
| 9 | **Cánh Cụt** | `chim_canh_cut` | Mùa đông · Khăn ấm |
| 10 | **Capybara** | `capybara` | Thư giãn · Quả quýt |

## ✦ Bộ sưu tập 5 linh thú huyền thoại

| STT | Tên | Mã mẫu | Phong cách |
| :-: | :--- | :--- | :--- |
| 1 | **Rồng Con** | `rong_con` | Uy nghiêm · Sừng vàng |
| 2 | **Kỳ Lân** | `ky_lan` | Cầu vồng · Sừng xoắn |
| 3 | **Phượng Hoàng** | `phuong_hoang` | Lửa thiêng · Lông vũ |
| 4 | **Cửu Vĩ Hồ** | `cuu_vi_ho` | Hồ ly · Ấn đỏ |
| 5 | **Bạch Hổ** | `bach_ho` | Thần thú · Ấn Vương |

## Phím tắt nhanh

| Phím | Chức năng |
| :--- | :--- |
| `1` / `2` | Chuyển nhanh giữa nhóm **Thú cưng (10)** và **✦ Huyền thoại (5)** |
| `←` `→` `↑` `↓` | Di chuyển chọn mẫu trong nhóm hiện tại |
| `Enter` | Áp dụng mẫu đang chọn |
| `Space` | Chọn ngẫu nhiên một mẫu khác (trên cả 15 mẫu) |
| `R` | Khôi phục con trỏ mặc định Windows |
| Nhấp đúp thẻ | Chọn và áp dụng ngay lập tức |

## Cách chạy từ mã nguồn

Yêu cầu: **Python 3.10+** (có sẵn `tkinter`).

```bash
cd chuot-thu-cung
python main.py
```

Trên Linux:

```bash
cd chuot-thu-cung
python3 main.py
```

## Đóng gói thành file `.exe` trên Windows

1. Mở thư mục `chuot-thu-cung` trên Windows.
2. Nhấp đúp chạy **`build_exe.bat`**.
3. Script sẽ tự kiểm tra/cài PyInstaller nếu chưa có và xuất file chạy độc lập tại:
   ```text
   dist\ChuotThuCung.exe
   ```

Hoặc đóng gói thủ công:

```cmd
pip install pyinstaller
python -m PyInstaller --noconfirm --onefile --windowed --name ChuotThuCung --icon assets\app_icon.ico --add-data "assets;assets" --clean main.py
```

Repository cũng đi kèm GitHub Actions workflow `.github/workflows/build-chuot-thu-cung-exe.yml` để tự động chạy test, đóng gói `ChuotThuCung.exe` trên Windows (`ChuotThuCung-Windows-exe` artifact) và phát hành GitHub Release.

## Chạy kiểm thử tự động

```bash
cd chuot-thu-cung
python3 -B -m unittest discover -s tests -v
```

Trên Linux không có màn hình (để chạy cả GUI smoke test):

```bash
xvfb-run -a python3 -B -m unittest discover -s tests -v
```

## Vẽ lại tài nguyên con trỏ (tùy chọn)

Ứng dụng chính không cần Pillow, nhưng nếu bạn muốn chỉnh sửa nét vẽ 15 mẫu và xuất lại toàn bộ `.cur` / `.png` / `.ico`:

```bash
pip install pillow
python3 tools/generate_cursors.py --sheet preview_sheet.png
```

## Cấu trúc thư mục

```text
chuot-thu-cung/
├── main.py                      # Điểm khởi chạy (bật DPI awareness trên Windows)
├── build_exe.bat                # Script đóng gói ChuotThuCung.exe
├── README.md                    # Hướng dẫn sử dụng
├── .gitignore
├── assets/
│   ├── app_icon.png             # Biểu tượng cửa sổ (PNG 128×128)
│   ├── app_icon.ico             # Biểu tượng ứng dụng Windows (16/32/48/64)
│   ├── cursors/                 # 45 file con trỏ Windows .cur (15 × 32/48/64px)
│   └── previews/                # 60 ảnh xem trước PNG RGBA (15 × 32/48/64/80px)
├── core/
│   ├── animals.py               # Danh mục 10 thú cưng + 5 linh thú và quy đổi hotspot
│   ├── paths.py                 # Quản lý đường dẫn assets & %LOCALAPPDATA%
│   ├── cur_format.py            # Bộ mã hóa và kiểm tra nhị phân .cur / .ico
│   └── win_cursor.py            # Áp dụng, sao lưu, khôi phục Registry & Win32
├── ui/
│   ├── theme.py                 # Bảng màu, font chữ và nút RoundedButton
│   ├── widgets.py               # Thẻ AnimalCard và ô thử CursorTestPad
│   └── app.py                   # Cửa sổ chính CuteCursorApp (2 nhóm tab + showcase)
├── tools/
│   └── generate_cursors.py      # Công cụ sinh 15 mẫu con trỏ dễ thương & huyền thoại
└── tests/
    └── test_app.py              # Bộ test đơn vị, tài nguyên và smoke test GUI
```
