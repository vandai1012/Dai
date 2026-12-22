"""Tab Bấm giờ (Stopwatch) với độ chính xác centisecond và bảng mốc vòng (Lap)."""

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk
from typing import Callable, Optional

from core.formatting import format_stopwatch
from core.stopwatch import StopwatchEngine
from .theme import PALETTE, RoundedButton


class StopwatchTab(tk.Frame):
    """Màn hình bấm giờ thể thao có ghi và đánh dấu mốc vòng."""

    def __init__(
        self,
        parent: tk.Misc,
        fonts: dict[str, tkfont.Font],
        on_state_change: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent, bg=PALETTE["bg_app"])
        self._fonts = fonts
        self._on_state_change = on_state_change
        self.engine = StopwatchEngine()
        self._after_id: Optional[str] = None
        self._build_ui()
        self._sync_ui()

    @property
    def is_running(self) -> bool:
        return self.engine.is_running

    def _build_ui(self) -> None:
        # Thẻ hiển thị đồng hồ bấm giờ
        top_card = tk.Frame(
            self,
            bg=PALETTE["bg_surface"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=24,
            pady=22,
        )
        top_card.pack(fill="x", padx=18, pady=(6, 12))

        self._status_label = tk.Label(
            top_card,
            text="Sẵn sàng",
            font=self._fonts["small_bold"],
            fg=PALETTE["text_secondary"],
            bg=PALETTE["bg_surface"],
        )
        self._status_label.pack(pady=(0, 8))

        digits_frame = tk.Frame(top_card, bg=PALETTE["bg_surface"])
        digits_frame.pack(pady=(0, 18))

        self._main_time_label = tk.Label(
            digits_frame,
            text="00:00:00",
            font=self._fonts["sw_main"],
            fg=PALETTE["text_primary"],
            bg=PALETTE["bg_surface"],
        )
        self._main_time_label.pack(side="left")

        self._cs_time_label = tk.Label(
            digits_frame,
            text=".00",
            font=self._fonts["sw_cs"],
            fg=PALETTE["accent"],
            bg=PALETTE["bg_surface"],
        )
        self._cs_time_label.pack(side="left", anchor="s", pady=(0, 4))

        btn_row = tk.Frame(top_card, bg=PALETTE["bg_surface"])
        btn_row.pack(pady=(2, 0))

        self._btn_toggle = RoundedButton(
            btn_row,
            text="Bắt đầu",
            command=self.toggle_start_pause,
            variant="success",
            font=self._fonts["button"],
            width=126,
            height=42,
            radius=11,
            parent_bg=PALETTE["bg_surface"],
        )
        self._btn_toggle.pack(side="left", padx=6)

        self._btn_lap = RoundedButton(
            btn_row,
            text="Ghi vòng",
            command=self.record_lap,
            variant="primary",
            font=self._fonts["button"],
            width=116,
            height=42,
            radius=11,
            parent_bg=PALETTE["bg_surface"],
        )
        self._btn_lap.pack(side="left", padx=6)

        self._btn_reset = RoundedButton(
            btn_row,
            text="Đặt lại",
            command=self.reset,
            variant="secondary",
            font=self._fonts["button"],
            width=112,
            height=42,
            radius=11,
            parent_bg=PALETTE["bg_surface"],
        )
        self._btn_reset.pack(side="left", padx=6)

        # Thẻ danh sách vòng (Lap)
        lap_card = tk.Frame(
            self,
            bg=PALETTE["bg_surface"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=18,
            pady=14,
        )
        lap_card.pack(fill="both", expand=True, padx=18, pady=(0, 18))

        header_row = tk.Frame(lap_card, bg=PALETTE["bg_surface"])
        header_row.pack(fill="x", pady=(0, 8))

        self._lap_title = tk.Label(
            header_row,
            text="Danh sách vòng (0)",
            font=self._fonts["heading"],
            fg=PALETTE["text_primary"],
            bg=PALETTE["bg_surface"],
        )
        self._lap_title.pack(side="left")

        self._legend_frame = tk.Frame(header_row, bg=PALETTE["bg_surface"])
        tk.Label(
            self._legend_frame,
            text="● Nhanh nhất",
            font=self._fonts["small"],
            fg=PALETTE["fastest"],
            bg=PALETTE["bg_surface"],
        ).pack(side="left", padx=(0, 10))
        tk.Label(
            self._legend_frame,
            text="● Chậm nhất",
            font=self._fonts["small"],
            fg=PALETTE["slowest"],
            bg=PALETTE["bg_surface"],
        ).pack(side="left")

        table_container = tk.Frame(
            lap_card,
            bg=PALETTE["bg_input"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
        )
        table_container.pack(fill="both", expand=True)

        self._tree = ttk.Treeview(
            table_container,
            columns=("lap", "split", "total"),
            show="headings",
            style="Lap.Treeview",
            selectmode="browse",
        )
        self._tree.heading("lap", text="Vòng")
        self._tree.heading("split", text="Thời gian vòng")
        self._tree.heading("total", text="Tổng thời gian")

        self._tree.column("lap", width=90, minwidth=70, anchor="center")
        self._tree.column("split", width=165, minwidth=130, anchor="center")
        self._tree.column("total", width=165, minwidth=130, anchor="center")

        self._tree.tag_configure("fastest", foreground=PALETTE["fastest"])
        self._tree.tag_configure("slowest", foreground=PALETTE["slowest"])
        self._tree.tag_configure("normal", foreground=PALETTE["text_primary"])

        scrollbar = ttk.Scrollbar(
            table_container,
            orient="vertical",
            command=self._tree.yview,
            style="Dark.Vertical.TScrollbar",
        )
        self._tree.configure(yscrollcommand=scrollbar.set)

        self._tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self._empty_label = tk.Label(
            table_container,
            text="Nhấn 'Ghi vòng' khi đồng hồ đang chạy\nđể lưu mốc thời gian.",
            font=self._fonts["body"],
            fg=PALETTE["text_muted"],
            bg=PALETTE["bg_input"],
            justify="center",
        )
        self._empty_label.place(relx=0.5, rely=0.55, anchor="center")

        hint = tk.Label(
            lap_card,
            text="Phím tắt: Space Bắt đầu/Tạm dừng  ·  L Ghi vòng  ·  R Đặt lại",
            font=self._fonts["small"],
            fg=PALETTE["text_muted"],
            bg=PALETTE["bg_surface"],
        )
        hint.pack(pady=(8, 0))

    def _notify_state(self) -> None:
        if self._on_state_change is not None:
            self._on_state_change()

    def _schedule_tick(self) -> None:
        self._cancel_tick()
        if self.engine.is_running:
            try:
                self._after_id = self.after(25, self._on_tick)
            except tk.TclError:
                self._after_id = None

    def _cancel_tick(self) -> None:
        if self._after_id is not None:
            try:
                self.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None

    def _on_tick(self) -> None:
        self._after_id = None
        self._update_time_display()
        if self.engine.is_running:
            self._schedule_tick()

    def _update_time_display(self) -> None:
        formatted = format_stopwatch(self.engine.elapsed_seconds())
        main_part, cs_part = formatted.split(".")
        self._main_time_label.configure(text=main_part)
        self._cs_time_label.configure(text=f".{cs_part}")

    def _refresh_laps(self) -> None:
        for item_id in self._tree.get_children():
            self._tree.delete(item_id)

        laps = self.engine.laps
        count = len(laps)
        self._lap_title.configure(text=f"Danh sách vòng ({count})")

        if count == 0:
            self._empty_label.place(relx=0.5, rely=0.55, anchor="center")
        else:
            self._empty_label.place_forget()

        if count >= 2:
            if not self._legend_frame.winfo_ismapped():
                self._legend_frame.pack(side="right")
        else:
            if self._legend_frame.winfo_ismapped():
                self._legend_frame.pack_forget()

        fastest_idx, slowest_idx = self.engine.fastest_and_slowest_lap_indices()

        for record in reversed(laps):
            tag = "normal"
            if record.index == fastest_idx:
                tag = "fastest"
            elif record.index == slowest_idx:
                tag = "slowest"
            self._tree.insert(
                "",
                "end",
                values=(
                    f"#{record.index:02d}",
                    format_stopwatch(record.lap_seconds),
                    format_stopwatch(record.total_seconds),
                ),
                tags=(tag,),
            )

    def _sync_ui(self) -> None:
        self._update_time_display()
        elapsed = self.engine.elapsed_seconds()
        has_laps = len(self.engine.laps) > 0

        if self.engine.is_running:
            self._status_label.configure(text="Đang bấm giờ...", fg=PALETTE["success"])
            self._btn_toggle.set_text("Tạm dừng")
            self._btn_toggle.set_variant("warning")
            self._btn_lap.set_enabled(True)
            self._btn_reset.set_enabled(True)
        elif elapsed > 0.0 or has_laps:
            self._status_label.configure(text="Đã tạm dừng", fg=PALETTE["warning"])
            self._btn_toggle.set_text("Tiếp tục")
            self._btn_toggle.set_variant("success")
            self._btn_lap.set_enabled(False)
            self._btn_reset.set_enabled(True)
        else:
            self._status_label.configure(text="Sẵn sàng", fg=PALETTE["text_secondary"])
            self._btn_toggle.set_text("Bắt đầu")
            self._btn_toggle.set_variant("success")
            self._btn_lap.set_enabled(False)
            self._btn_reset.set_enabled(False)

        self._refresh_laps()

    def toggle_start_pause(self) -> None:
        running = self.engine.toggle()
        if running:
            self._schedule_tick()
        else:
            self._cancel_tick()
        self._sync_ui()
        self._notify_state()

    def record_lap(self) -> None:
        if not self.engine.is_running:
            return
        if self.engine.record_lap() is not None:
            self._sync_ui()

    def reset(self) -> None:
        self._cancel_tick()
        self.engine.reset()
        self._sync_ui()
        self._notify_state()

    def cleanup(self) -> None:
        self._cancel_tick()
