# Đồng Hồ PC (Xem giờ · Bấm giờ · Đếm ngược)

Phần mềm desktop nhẹ viết bằng **Python Tkinter** (chỉ dùng thư viện chuẩn, **không cần cài thêm package ngoài**), giao diện tối hiện đại, tiếng Việt rõ ràng và có thể đóng gói thành file `.exe` chạy độc lập trên Windows.

## Tính năng chính

1. **Xem giờ**
   - Đồng hồ kim (Analog) cập nhật mượt theo thời gian thực.
   - Đồng hồ số cỡ lớn, chuyển nhanh giữa **24 giờ** và **12 giờ (AM/PM)**.
   - Hiển thị đầy đủ ngày/tháng/năm bằng tiếng Việt và múi giờ hệ thống.

2. **Bấm giờ (Stopwatch)**
   - Độ chính xác đến phần trăm giây (`HH:MM:SS.cc`), dùng đồng hồ đơn điệu `time.perf_counter()` nên không bị trôi giờ.
   - Nút **Bắt đầu / Tạm dừng / Tiếp tục**, **Ghi vòng (Lap)**, **Đặt lại**.
   - Bảng lịch sử mốc vòng (mới nhất ở trên đầu), tự động tô màu **xanh lá** cho vòng nhanh nhất và **đỏ** cho vòng chậm nhất khi có từ 2 vòng trở lên.

3. **Đếm ngược (Countdown)**
   - Vòng tròn tiến độ trực quan (đổi sang màu cam khi còn ≤ 10 giây, đỏ khi hết giờ).
   - Nhập **Giờ : Phút : Giây** trực tiếp hoặc tăng/giảm bằng nút `−` / `+`.
   - Chọn nhanh (preset): **1, 3, 5, 10, 15, 25 phút**.
   - Nút **+1 phút** khi đang chạy hoặc tạm dừng.
   - Khi hết giờ: **chuông báo 3 nốt** tổng hợp bằng thư viện chuẩn lặp lại kèm **banner cảnh báo nhấp nháy**, tự chuyển về tab Đếm ngược, nâng cửa sổ lên trên và có nút **Tắt chuông** ngay lập tức.
   - Tùy chọn bật/tắt chuông báo ngay trên giao diện.

> Khi Bấm giờ hoặc Đếm ngược đang chạy ở nền, tab tương ứng sẽ hiện chấm tròn `●` để bạn dễ theo dõi.

## Phím tắt nhanh

| Phím | Chức năng |
| :--- | :--- |
| `1` / `2` / `3` | Chuyển nhanh giữa tab Xem giờ / Bấm giờ / Đếm ngược |
| `Space` | Bắt đầu / Tạm dừng (hoặc **Tắt chuông** khi hết giờ) |
| `L` | Ghi mốc vòng (khi đang ở tab Bấm giờ và đồng hồ đang chạy) |
| `R` | Đặt lại đồng hồ Bấm giờ hoặc Đếm ngược |

*(Phím tắt tự động tạm bỏ qua khi bạn đang gõ trong ô nhập Giờ / Phút / Giây.)*

## Cách chạy từ mã nguồn

Yêu cầu: **Python 3.10+** (có sẵn `tkinter`).

```bash
cd dong-ho-pc
python main.py
```

Trên Linux, dùng `python3 main.py` (nếu thiếu Tkinter thì cài `python3-tk`).

## Đóng gói thành file `.exe` trên Windows

1. Mở thư mục `dong-ho-pc` trên Windows.
2. Nhấp đúp chạy file **`build_exe.bat`**.
3. Script sẽ tự kiểm tra/cài `pyinstaller` (nếu chưa có) và xuất file chạy độc lập tại:
   ```
   dist\DongHoPC.exe
   ```

Hoặc chạy tay bằng lệnh:

```cmd
pip install pyinstaller
python -m PyInstaller --noconfirm --onefile --windowed --name DongHoPC --clean main.py
```

## Chạy kiểm thử tự động

```bash
cd dong-ho-pc
python3 -B -m unittest discover -s tests -v
```

## Cấu trúc thư mục

```text
dong-ho-pc/
├── main.py              # Điểm khởi chạy ứng dụng
├── build_exe.bat        # Script đóng gói DongHoPC.exe trên Windows
├── README.md            # Hướng dẫn sử dụng
├── .gitignore
├── core/                # Tầng logic lõi (không phụ thuộc GUI)
│   ├── formatting.py    # Định dạng ngày giờ, bấm giờ, đếm ngược, kiểm tra dữ liệu nhập
│   ├── stopwatch.py     # Bộ máy bấm giờ và ghi mốc vòng
│   ├── countdown.py     # Bộ máy đếm ngược và trạng thái
│   └── sound.py         # Tổng hợp âm chuông WAV và phát lặp đa nền tảng
├── ui/                  # Giao diện Tkinter
│   ├── theme.py         # Bảng màu, font, ttk style và nút bo góc RoundedButton
│   ├── clock_tab.py     # Tab Xem giờ
│   ├── stopwatch_tab.py # Tab Bấm giờ
│   ├── countdown_tab.py # Tab Đếm ngược
│   └── app.py           # Cửa sổ chính, thanh tab và phím tắt
└── tests/
    └── test_core.py     # Bộ test đơn vị và kiểm thử giao diện (smoke test)
```
