"""Tầng áp dụng, sao lưu và khôi phục con trỏ chuột trên Windows (an toàn cho Linux preview)."""

from dataclasses import asdict, dataclass
import json
from pathlib import Path
import shutil
import sys
from typing import Any, Protocol

from .animals import DEFAULT_SIZE, SUPPORTED_SIZES, get_animal_by_id
from .cur_format import validate_cur_file
from .paths import get_cursor_path, get_user_data_dir

CURSORS_REG_PATH = r"Control Panel\Cursors"

REG_SZ = 1
REG_EXPAND_SZ = 2
REG_DWORD = 4

IMAGE_CURSOR = 2
LR_LOADFROMFILE = 0x0010
SPI_SETCURSORS = 0x0057
SPIF_UPDATEINIFILE = 0x01
SPIF_SENDCHANGE = 0x02
SPIF_PERSIST_FLAGS = SPIF_UPDATEINIFILE | SPIF_SENDCHANGE

# Slot key -> (tên giá trị Registry, mã OCR_* cho SetSystemCursor)
CURSOR_SLOTS: dict[str, tuple[str, int]] = {
    "arrow": ("Arrow", 32512),          # OCR_NORMAL
    "hand": ("Hand", 32649),            # OCR_HAND
    "appstarting": ("AppStarting", 32650),  # OCR_APPSTARTING
}

SCOPE_SLOTS: dict[str, tuple[str, ...]] = {
    "arrow_only": ("arrow",),
    "arrow_and_hand": ("arrow", "hand", "appstarting"),
}

BACKUP_REG_NAMES: tuple[str, ...] = ("Arrow", "Hand", "AppStarting", "", "Scheme Source")


@dataclass
class AppState:
    """Trạng thái cấu hình được lưu tại state.json."""

    active_animal_id: str | None = None
    size: int = DEFAULT_SIZE
    scope: str = "arrow_only"
    persist: bool = True
    custom_cur_path: str | None = None


@dataclass(frozen=True)
class ApplyResult:
    """Kết quả trả về của mỗi thao tác áp dụng / khôi phục con trỏ."""

    ok: bool
    message: str
    simulated: bool = False
    applied_path: Path | None = None


class CursorPlatformAdapter(Protocol):
    """Giao diện trừu tượng cho Registry và Win32 API (giúp mock khi kiểm thử)."""

    is_supported: bool

    def read_cursor_value(self, name: str) -> dict[str, Any]:
        """Đọc giá trị trong HKCU\\Control Panel\\Cursors."""

    def write_cursor_value(self, name: str, value: Any, reg_type: int) -> None:
        """Ghi giá trị vào HKCU\\Control Panel\\Cursors."""

    def delete_cursor_value(self, name: str) -> None:
        """Xóa giá trị trong HKCU\\Control Panel\\Cursors nếu tồn tại."""

    def reload_system_cursors(self, flags: int) -> bool:
        """Gọi SystemParametersInfoW(SPI_SETCURSORS, ...)."""

    def load_cursor_from_file(self, path: str, width: int, height: int) -> int | None:
        """Nạp HCURSOR từ file .cur theo kích thước pixel mong muốn."""

    def set_system_cursor(self, hcursor: int, ocr_id: int) -> bool:
        """Gọi SetSystemCursor(hcursor, ocr_id)."""

    def destroy_cursor(self, hcursor: int) -> bool:
        """Giải phóng HCURSOR khi SetSystemCursor thất bại."""


class NullCursorAdapter:
    """Adapter mô phỏng an toàn trên Linux/macOS khi không có Win32 API."""

    is_supported = False

    def read_cursor_value(self, name: str) -> dict[str, Any]:
        return {"exists": False, "value": None, "reg_type": REG_SZ}

    def write_cursor_value(self, name: str, value: Any, reg_type: int) -> None:
        return None

    def delete_cursor_value(self, name: str) -> None:
        return None

    def reload_system_cursors(self, flags: int) -> bool:
        return True

    def load_cursor_from_file(self, path: str, width: int, height: int) -> int | None:
        return None

    def set_system_cursor(self, hcursor: int, ocr_id: int) -> bool:
        return False

    def destroy_cursor(self, hcursor: int) -> bool:
        return True


class Win32CursorAdapter:
    """Triển khai thật bằng winreg và ctypes user32 trên Windows 64-bit / 32-bit."""

    is_supported = True

    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes
        import winreg

        self._winreg = winreg
        user32 = ctypes.WinDLL("user32", use_last_error=True)

        # Khai báo đầy đủ argtypes/restype để tránh cắt con trỏ 64-bit.
        user32.LoadImageW.argtypes = [
            wintypes.HINSTANCE,
            wintypes.LPCWSTR,
            wintypes.UINT,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.UINT,
        ]
        user32.LoadImageW.restype = ctypes.c_void_p

        user32.SetSystemCursor.argtypes = [ctypes.c_void_p, wintypes.DWORD]
        user32.SetSystemCursor.restype = wintypes.BOOL

        user32.DestroyCursor.argtypes = [ctypes.c_void_p]
        user32.DestroyCursor.restype = wintypes.BOOL

        user32.SystemParametersInfoW.argtypes = [
            wintypes.UINT,
            wintypes.UINT,
            ctypes.c_void_p,
            wintypes.UINT,
        ]
        user32.SystemParametersInfoW.restype = wintypes.BOOL

        self._ctypes = ctypes
        self._user32 = user32

    def read_cursor_value(self, name: str) -> dict[str, Any]:
        winreg = self._winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CURSORS_REG_PATH, 0, winreg.KEY_READ) as key:
                value, reg_type = winreg.QueryValueEx(key, name)
                return {"exists": True, "value": value, "reg_type": int(reg_type)}
        except FileNotFoundError:
            return {"exists": False, "value": None, "reg_type": REG_DWORD if name == "Scheme Source" else REG_SZ}

    def write_cursor_value(self, name: str, value: Any, reg_type: int) -> None:
        winreg = self._winreg
        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER, CURSORS_REG_PATH, 0, winreg.KEY_SET_VALUE
        ) as key:
            winreg.SetValueEx(key, name, 0, int(reg_type), value)

    def delete_cursor_value(self, name: str) -> None:
        winreg = self._winreg
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, CURSORS_REG_PATH, 0, winreg.KEY_SET_VALUE
            ) as key:
                winreg.DeleteValue(key, name)
        except FileNotFoundError:
            return

    def reload_system_cursors(self, flags: int) -> bool:
        return bool(self._user32.SystemParametersInfoW(SPI_SETCURSORS, 0, None, flags))

    def load_cursor_from_file(self, path: str, width: int, height: int) -> int | None:
        handle = self._user32.LoadImageW(
            None, str(path), IMAGE_CURSOR, int(width), int(height), LR_LOADFROMFILE
        )
        return int(handle) if handle else None

    def set_system_cursor(self, hcursor: int, ocr_id: int) -> bool:
        return bool(
            self._user32.SetSystemCursor(self._ctypes.c_void_p(hcursor), int(ocr_id))
        )

    def destroy_cursor(self, hcursor: int) -> bool:
        return bool(self._user32.DestroyCursor(self._ctypes.c_void_p(hcursor)))


def create_default_adapter() -> CursorPlatformAdapter:
    """Chọn adapter phù hợp với hệ điều hành hiện tại."""
    if sys.platform == "win32":
        return Win32CursorAdapter()
    return NullCursorAdapter()


class WinCursorManager:
    """Quản lý vòng đời cấu hình, sao lưu registry, áp dụng và khôi phục con trỏ."""

    def __init__(
        self,
        user_data_dir: Path | None = None,
        adapter: CursorPlatformAdapter | None = None,
    ) -> None:
        self.user_data_dir = get_user_data_dir(user_data_dir)
        self.active_dir = self.user_data_dir / "active"
        self.state_path = self.user_data_dir / "state.json"
        self.backup_path = self.user_data_dir / "backup_cursors.json"
        self.adapter: CursorPlatformAdapter = adapter if adapter is not None else create_default_adapter()

    @property
    def is_windows_native(self) -> bool:
        return bool(self.adapter.is_supported)

    def load_state(self) -> AppState:
        """Đọc trạng thái ứng dụng đã lưu (an toàn khi file thiếu hoặc hỏng)."""
        if not self.state_path.is_file():
            return AppState()
        try:
            raw = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return AppState()

        size = int(raw.get("size", DEFAULT_SIZE))
        if size not in SUPPORTED_SIZES:
            size = DEFAULT_SIZE

        scope = str(raw.get("scope", "arrow_only"))
        if scope not in SCOPE_SLOTS:
            scope = "arrow_only"

        active_id = raw.get("active_animal_id")
        if active_id is not None and get_animal_by_id(str(active_id)) is None:
            active_id = None

        custom_path = raw.get("custom_cur_path")
        return AppState(
            active_animal_id=str(active_id) if active_id else None,
            size=size,
            scope=scope,
            persist=bool(raw.get("persist", True)),
            custom_cur_path=str(custom_path) if custom_path else None,
        )

    def save_state(self, state: AppState) -> None:
        """Ghi trạng thái ứng dụng ra state.json."""
        self.user_data_dir.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(
            json.dumps(asdict(state), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _read_backup(self) -> dict[str, dict[str, Any]] | None:
        if not self.backup_path.is_file():
            return None
        try:
            raw = json.loads(self.backup_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                return raw
        except (OSError, json.JSONDecodeError):
            return None
        return None

    def ensure_backup(self) -> Path:
        """Tạo bản sao lưu registry gốc một lần duy nhất (không bao giờ ghi đè)."""
        if self.backup_path.is_file():
            return self.backup_path

        snapshot: dict[str, dict[str, Any]] = {}
        for name in BACKUP_REG_NAMES:
            snapshot[name] = self.adapter.read_cursor_value(name)

        self.user_data_dir.mkdir(parents=True, exist_ok=True)
        self.backup_path.write_text(
            json.dumps(snapshot, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return self.backup_path

    def _restore_registry_entry(self, name: str, entry: dict[str, Any]) -> None:
        if entry.get("exists"):
            reg_type = int(entry.get("reg_type", REG_DWORD if name == "Scheme Source" else REG_SZ))
            self.adapter.write_cursor_value(name, entry.get("value"), reg_type)
        else:
            self.adapter.delete_cursor_value(name)

    def _stage_cursor_file(self, src: Path, label: str, size: int) -> Path:
        self.active_dir.mkdir(parents=True, exist_ok=True)
        safe_name = "".join(ch if ch.isalnum() or ch in ("_", "-") else "_" for ch in label)
        dest = self.active_dir / f"{safe_name}_{size}.cur"
        shutil.copy2(src, dest)
        return dest

    def apply_animal(
        self,
        animal_id: str,
        size: int = DEFAULT_SIZE,
        scope: str = "arrow_only",
        persist: bool = True,
    ) -> ApplyResult:
        """Áp dụng một trong 10 mẫu động vật tích hợp sẵn."""
        animal = get_animal_by_id(animal_id)
        if animal is None:
            return ApplyResult(ok=False, message=f"Không tìm thấy mẫu con trỏ '{animal_id}'.")
        if size not in SUPPORTED_SIZES:
            return ApplyResult(
                ok=False,
                message=f"Kích thước {size}px không được hỗ trợ (chỉ hỗ trợ 32, 48, 64px).",
            )
        cur_path = get_cursor_path(animal.id, size)
        return self.apply_cur_file(
            cur_path=cur_path,
            size=size,
            scope=scope,
            persist=persist,
            label=animal.name,
            animal_id=animal.id,
        )

    def apply_cur_file(
        self,
        cur_path: Path,
        size: int = DEFAULT_SIZE,
        scope: str = "arrow_only",
        persist: bool = True,
        label: str | None = None,
        animal_id: str | None = None,
    ) -> ApplyResult:
        """Xác thực, chép sang thư mục cố định và áp dụng file .cur."""
        if scope not in SCOPE_SLOTS:
            return ApplyResult(ok=False, message=f"Phạm vi áp dụng không hợp lệ: {scope}")
        if size <= 0 or size > 256:
            return ApplyResult(ok=False, message=f"Kích thước con trỏ không hợp lệ: {size}px")

        src = Path(cur_path)
        try:
            validate_cur_file(src)
        except (OSError, ValueError) as exc:
            return ApplyResult(ok=False, message=f"File .cur không hợp lệ: {exc}")

        display_label = label or src.stem
        stage_stem = animal_id or f"custom_{src.stem}"
        staged = self._stage_cursor_file(src, stage_stem, size)

        state = AppState(
            active_animal_id=animal_id,
            size=size,
            scope=scope,
            persist=persist,
            custom_cur_path=None if animal_id else str(staged),
        )

        selected_slots = SCOPE_SLOTS[scope]
        unselected_slots = tuple(slot for slot in CURSOR_SLOTS if slot not in selected_slots)

        if not self.adapter.is_supported:
            self.save_state(state)
            return ApplyResult(
                ok=True,
                simulated=True,
                applied_path=staged,
                message=(
                    f"Chế độ xem trước: đã chọn {display_label} ({size}px). "
                    "Mở trên Windows để thay đổi con trỏ hệ thống."
                ),
            )

        try:
            if persist:
                self.ensure_backup()
                backup = self._read_backup() or {}

                for slot in selected_slots:
                    reg_name, _ocr_id = CURSOR_SLOTS[slot]
                    self.adapter.write_cursor_value(reg_name, str(staged), REG_SZ)

                # Khi chuyển từ "Mũi tên + Bàn tay" về "Chỉ mũi tên chính", khôi phục các slot dư.
                for slot in unselected_slots:
                    reg_name, _ocr_id = CURSOR_SLOTS[slot]
                    if reg_name in backup:
                        self._restore_registry_entry(reg_name, backup[reg_name])
                    else:
                        self.adapter.write_cursor_value(reg_name, "", REG_SZ)

                self.adapter.write_cursor_value("Scheme Source", 1, REG_DWORD)
                self.adapter.reload_system_cursors(SPIF_PERSIST_FLAGS)
            else:
                # Làm mới trước để xóa slot tạm cũ (ví dụ Hand) khi đổi về arrow_only.
                self.adapter.reload_system_cursors(0)

            applied_count = 0
            for slot in selected_slots:
                _reg_name, ocr_id = CURSOR_SLOTS[slot]
                hcursor = self.adapter.load_cursor_from_file(str(staged), size, size)
                if not hcursor:
                    raise OSError(f"LoadImageW thất bại khi nạp {staged.name} ({size}px)")
                if not self.adapter.set_system_cursor(hcursor, ocr_id):
                    # Chỉ DestroyCursor khi SetSystemCursor thất bại (thành công thì Windows tự quản lý).
                    self.adapter.destroy_cursor(hcursor)
                    raise OSError(f"SetSystemCursor thất bại cho slot '{slot}'")
                applied_count += 1
        except Exception as exc:  # noqa: BLE001
            return ApplyResult(
                ok=False,
                applied_path=staged,
                message=f"Không thể áp dụng con trỏ '{display_label}': {exc}",
            )

        self.save_state(state)
        scope_label = "mũi tên + bàn tay" if scope == "arrow_and_hand" else "mũi tên chính"
        mode_note = "đã lưu lâu dài" if persist else "tạm thời trong phiên này"
        return ApplyResult(
            ok=True,
            simulated=False,
            applied_path=staged,
            message=f"Đã đổi thành {display_label} ({size}px · {scope_label}, {mode_note})!",
        )

    def restore_default(self) -> ApplyResult:
        """Khôi phục con trỏ chuột mặc định của Windows từ bản sao lưu ban đầu."""
        prev = self.load_state()
        new_state = AppState(
            active_animal_id=None,
            size=prev.size,
            scope=prev.scope,
            persist=prev.persist,
            custom_cur_path=None,
        )

        if not self.adapter.is_supported:
            self.save_state(new_state)
            return ApplyResult(
                ok=True,
                simulated=True,
                message="Chế độ xem trước: đã đặt lại trạng thái về mặc định Windows.",
            )

        try:
            backup = self._read_backup()
            if backup:
                for name in BACKUP_REG_NAMES:
                    if name in backup:
                        self._restore_registry_entry(name, backup[name])
            else:
                for reg_name, _ocr_id in CURSOR_SLOTS.values():
                    self.adapter.write_cursor_value(reg_name, "", REG_SZ)
                self.adapter.write_cursor_value("Scheme Source", 0, REG_DWORD)

            ok = self.adapter.reload_system_cursors(SPIF_PERSIST_FLAGS)
            if not ok:
                return ApplyResult(
                    ok=False,
                    message="Windows không phản hồi khi nạp lại con trỏ mặc định.",
                )
        except Exception as exc:  # noqa: BLE001
            return ApplyResult(ok=False, message=f"Lỗi khi khôi phục con trỏ mặc định: {exc}")

        self.save_state(new_state)
        return ApplyResult(ok=True, message="Đã khôi phục con trỏ chuột mặc định của Windows.")

    def export_cursor(self, animal_id: str, size: int, dest_path: Path) -> Path:
        """Xuất một file .cur ra đường dẫn người dùng chọn."""
        animal = get_animal_by_id(animal_id)
        if animal is None:
            raise ValueError(f"Không tìm thấy mẫu '{animal_id}'")
        src = get_cursor_path(animal.id, size)
        validate_cur_file(src)
        dest = Path(dest_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        return dest

    def export_all_cursors(self, size: int, dest_dir: Path) -> list[Path]:
        """Xuất toàn bộ 10 file .cur theo kích thước đã chọn vào một thư mục."""
        from .animals import ANIMALS

        out_dir = Path(dest_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        exported: list[Path] = []
        for animal in ANIMALS:
            src = get_cursor_path(animal.id, size)
            validate_cur_file(src)
            dest = out_dir / f"{animal.id}_{size}.cur"
            shutil.copy2(src, dest)
            exported.append(dest)
        return exported
