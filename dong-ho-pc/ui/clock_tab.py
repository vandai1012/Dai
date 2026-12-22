"""Tab Xem giờ: đồng hồ kim Analog, đồng hồ số 12h/24h, ngày tiếng Việt và múi giờ."""

from datetime import datetime
import math
import tkinter as tk
import tkinter.font as tkfont
from typing import Optional

from core.formatting import (
    format_clock_time,
    format_timezone_label,
    format_vietnamese_date,
)
from .theme import PALETTE, RoundedButton


class ClockTab(tk.Frame):
    """Màn hình hiển thị giờ hiện tại."""

    def __init__(self, parent: tk.Misc, fonts: dict[str, tkfont.Font]) -> None:
        super().__init__(parent, bg=PALETTE["bg_app"])
        self._fonts = fonts
        self._use_24h: bool = True
        self._after_id: Optional[str] = None
        self._build_ui()
        self._refresh()

    def _build_ui(self) -> None:
        card = tk.Frame(
            self,
            bg=PALETTE["bg_surface"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=28,
            pady=24,
        )
        card.pack(fill="both", expand=True, padx=18, pady=(6, 18))

        # Mặt đồng hồ kim Analog
        self._clock_size = 228
        self._canvas = tk.Canvas(
            card,
            width=self._clock_size,
            height=self._clock_size,
            bg=PALETTE["bg_surface"],
            highlightthickness=0,
            bd=0,
        )
        self._canvas.pack(pady=(6, 16))
        self._draw_clock_face()

        # Đồng hồ số lớn
        digits_row = tk.Frame(card, bg=PALETTE["bg_surface"])
        digits_row.pack(pady=(0, 8))

        self._time_label = tk.Label(
            digits_row,
            text="00:00:00",
            font=self._fonts["clock_digits"],
            fg=PALETTE["text_primary"],
            bg=PALETTE["bg_surface"],
        )
        self._time_label.pack(side="left")

        self._period_label = tk.Label(
            digits_row,
            text="",
            font=self._fonts["clock_period"],
            fg=PALETTE["accent"],
            bg=PALETTE["bg_surface"],
            padx=8,
        )
        self._period_label.pack(side="left", anchor="s", pady=(0, 10))

        # Thẻ ngày và múi giờ
        info_card = tk.Frame(
            card,
            bg=PALETTE["bg_input"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=20,
            pady=12,
        )
        info_card.pack(fill="x", padx=20, pady=(4, 18))

        self._date_label = tk.Label(
            info_card,
            text="",
            font=self._fonts["date"],
            fg=PALETTE["text_primary"],
            bg=PALETTE["bg_input"],
        )
        self._date_label.pack()

        self._tz_label = tk.Label(
            info_card,
            text="",
            font=self._fonts["small"],
            fg=PALETTE["text_secondary"],
            bg=PALETTE["bg_input"],
            pady=4,
        )
        self._tz_label.pack()

        # Bộ chuyển chế độ 24 giờ / 12 giờ
        mode_row = tk.Frame(card, bg=PALETTE["bg_surface"])
        mode_row.pack(pady=(2, 4))

        self._btn_24h = RoundedButton(
            mode_row,
            text="24 giờ",
            command=lambda: self.set_24h_mode(True),
            variant="chip_active",
            font=self._fonts["chip"],
            width=96,
            height=34,
            radius=9,
            parent_bg=PALETTE["bg_surface"],
        )
        self._btn_24h.pack(side="left", padx=6)

        self._btn_12h = RoundedButton(
            mode_row,
            text="12 giờ (AM/PM)",
            command=lambda: self.set_24h_mode(False),
            variant="chip",
            font=self._fonts["chip"],
            width=136,
            height=34,
            radius=9,
            parent_bg=PALETTE["bg_surface"],
        )
        self._btn_12h.pack(side="left", padx=6)

        # Gợi ý phím tắt nhỏ
        hint = tk.Label(
            card,
            text="Phím tắt: 1 / 2 / 3 để chuyển tab nhanh",
            font=self._fonts["small"],
            fg=PALETTE["text_muted"],
            bg=PALETTE["bg_surface"],
        )
        hint.pack(side="bottom", pady=(10, 0))

    def _draw_clock_face(self) -> None:
        s = self._clock_size
        cx = s / 2.0
        cy = s / 2.0
        outer_r = s / 2.0 - 6

        # Vòng viền ngoài và mặt nền
        self._canvas.create_oval(
            cx - outer_r,
            cy - outer_r,
            cx + outer_r,
            cy + outer_r,
            fill=PALETTE["bg_input"],
            outline=PALETTE["border"],
            width=3,
        )
        inner_r = outer_r - 8
        self._canvas.create_oval(
            cx - inner_r,
            cy - inner_r,
            cx + inner_r,
            cy + inner_r,
            fill="",
            outline="#1E293B",
            width=1,
        )

        # 60 vạch phút và 12 vạch giờ
        for i in range(60):
            angle = math.radians(i * 6 - 90)
            is_hour = i % 5 == 0
            r_end = outer_r - 12
            r_start = r_end - (12 if is_hour else 5)
            x1 = cx + math.cos(angle) * r_start
            y1 = cy + math.sin(angle) * r_start
            x2 = cx + math.cos(angle) * r_end
            y2 = cy + math.sin(angle) * r_end
            self._canvas.create_line(
                x1,
                y1,
                x2,
                y2,
                fill=PALETTE["text_primary"] if is_hour else PALETTE["text_muted"],
                width=2.6 if is_hour else 1.2,
                capstyle="round",
            )

        # Các số 12, 3, 6, 9
        num_r = outer_r - 36
        for label, deg in (("12", -90), ("3", 0), ("6", 90), ("9", 180)):
            angle = math.radians(deg)
            tx = cx + math.cos(angle) * num_r
            ty = cy + math.sin(angle) * num_r
            self._canvas.create_text(
                tx,
                ty,
                text=label,
                fill=PALETTE["text_secondary"],
                font=self._fonts["small_bold"],
            )

    def _update_hands(self, dt: datetime) -> None:
        self._canvas.delete("hand")
        cx = self._clock_size / 2.0
        cy = self._clock_size / 2.0
        outer_r = self._clock_size / 2.0 - 6

        sec = dt.second + dt.microsecond / 1_000_000.0
        minute = dt.minute + sec / 60.0
        hour = (dt.hour % 12) + minute / 60.0

        hour_angle = math.radians(hour * 30.0 - 90.0)
        min_angle = math.radians(minute * 6.0 - 90.0)
        sec_angle = math.radians(sec * 6.0 - 90.0)

        # Kim giờ
        self._canvas.create_line(
            cx,
            cy,
            cx + math.cos(hour_angle) * (outer_r * 0.48),
            cy + math.sin(hour_angle) * (outer_r * 0.48),
            fill=PALETTE["text_primary"],
            width=5,
            capstyle="round",
            tags="hand",
        )
        # Kim phút
        self._canvas.create_line(
            cx,
            cy,
            cx + math.cos(min_angle) * (outer_r * 0.68),
            cy + math.sin(min_angle) * (outer_r * 0.68),
            fill="#CBD5E1",
            width=3.2,
            capstyle="round",
            tags="hand",
        )
        # Kim giây + đuôi đối trọng
        self._canvas.create_line(
            cx - math.cos(sec_angle) * 16,
            cy - math.sin(sec_angle) * 16,
            cx + math.cos(sec_angle) * (outer_r * 0.78),
            cy + math.sin(sec_angle) * (outer_r * 0.78),
            fill=PALETTE["accent"],
            width=1.8,
            capstyle="round",
            tags="hand",
        )
        # Tâm đồng hồ
        self._canvas.create_oval(
            cx - 6,
            cy - 6,
            cx + 6,
            cy + 6,
            fill=PALETTE["accent"],
            outline=PALETTE["bg_input"],
            width=2,
            tags="hand",
        )

    def set_24h_mode(self, use_24h: bool) -> None:
        self._use_24h = use_24h
        self._btn_24h.set_variant("chip_active" if use_24h else "chip")
        self._btn_12h.set_variant("chip" if use_24h else "chip_active")
        self.update_now()

    def update_now(self) -> None:
        now = datetime.now().astimezone()
        time_str, period = format_clock_time(now, use_24h=self._use_24h)
        self._time_label.configure(text=time_str)
        if period:
            self._period_label.configure(text=period)
            if not self._period_label.winfo_ismapped():
                self._period_label.pack(side="left", anchor="s", pady=(0, 10))
        else:
            self._period_label.configure(text="")
            if self._period_label.winfo_ismapped():
                self._period_label.pack_forget()
        self._date_label.configure(text=format_vietnamese_date(now))
        self._tz_label.configure(text=f"Múi giờ: {format_timezone_label(now)}")
        self._update_hands(now)

    def _refresh(self) -> None:
        self.update_now()
        try:
            self._after_id = self.after(200, self._refresh)
        except tk.TclError:
            self._after_id = None

    def cleanup(self) -> None:
        if self._after_id is not None:
            try:
                self.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None
