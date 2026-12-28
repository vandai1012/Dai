# Trỏ phượng hoàng

Phần mềm nhỏ xinh đổi con trỏ chuột Windows thành **Phượng hoàng / Rồng** kèm cô gái **Ms Yuki** nhảy múa bên cạnh, cùng **Khu vực mở rộng** gồm **15 mẫu trỏ thú cưng & linh thú (48 px)** giữ nguyên ngay cả khi tắt phần mềm.

## 1. Cài đặt gửi sang máy khác (không cần cài Python)
- Gửi duy nhất file bộ cài: **`release/Cai_Dat_Tro_Phuong_Hoang.exe`**.
- Chạy bộ cài → **tự cài một mạch vào ổ C** (`%LOCALAPPDATA%\Programs\TroPhuongHoang`, không cần bấm Next/Install/Finish, không cần quyền Admin), **tự tạo biểu tượng `Trỏ phượng hoàng` (icon Phượng hoàng 1) ngay trên Desktop**, tự chạy cùng Windows và tự mở phần mềm ngay khi cài xong.
- Đóng gói lại bất cứ lúc nào bằng lệnh:
  ```powershell
  powershell -ExecutionPolicy Bypass -File installer\build_all.ps1
  ```

## 2. Chạy từ mã nguồn (dành cho nhà phát triển)
- **Bấm đúp** [Chay_Chuot_Dong.vbs](Chay_Chuot_Dong.vbs) để chạy mượt mà, không hiện cửa sổ đen.
- Khi mở, phần mềm **mặc định bật Phượng hoàng 1 (`90 px`) + Ms Yuki (`180 px`)** và **tự thu gọn xuống góc dưới phải màn hình** (`^`).
- Nhấp biểu tượng ở góc dưới phải (hoặc bấm đúp lại [Chay_Chuot_Dong.vbs](Chay_Chuot_Dong.vbs)) để mở bảng điều chỉnh.

## 2. Hai khu vực chọn trỏ chuột
- **Khu vực chính (bên trái):** 3 thẻ ảnh chọn trực tiếp gồm **Phượng hoàng 1** *(mặc định)*, **Phượng hoàng 2**, **Rồng** (`48 – 240 px`, mặc định `90 px`) cùng cô gái **Ms Yuki** (`60 – 300 px`, mặc định `180 px`, nguồn AI Real-ESRGAN `345×600 px`). Các mẫu này chạy cùng phần mềm; tắt hẳn phần mềm sẽ trở về chuột đã lưu trên Windows.
- **Khu vực mở rộng (bên phải):** 15 mẫu từ *vandai1012/Dai/chuot-thu-cung* (**10 thú cưng + 5 linh thú huyền thoại**, kích thước **`48 px`**) được lưu vào Windows Registry nên **giữ nguyên kể cả khi thoát phần mềm** (có sao lưu tự động cấu hình gốc). Nhấn nút **`Tắt trỏ mở rộng`** để khôi phục về mặc định.

## 3. Chế độ thu gọn & thoát giống UniKey
- Bấm nút **X** ở góc trên phải **hoặc** nút **`Thu gọn xuống góc phải màn hình`** (`^`): chỉ ẩn cửa sổ xuống khay hệ thống để phần mềm tiếp tục chạy.
- Bấm nút **`Thoát`** (góc dưới phải) hoặc chuột phải biểu tượng khay hệ thống → **Thoát**: tắt hẳn phần mềm.
- **Tự chạy khi mở máy tính:** mặc định đã tích sẵn.
