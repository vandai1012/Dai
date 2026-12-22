"""Tab Đếm ngược (Countdown) với vòng tròn tiến độ, preset, chuông báo và banner cảnh báo."""

import tkinter as tk
import tkinter.font as tkfont
from typing import Callable, Optional

from core.countdown import CountdownEngine, CountdownState
from core.formatting import format_countdown, parse_hms
from core.sound import AlarmPlayer
from .theme import PALETTE, RoundedButton


class CountdownTab(tk.Frame):
    """Màn hình hẹn giờ đếm ngược có cảnh báo chuông và banner nhấp nháy."""

    def __init__(
        self,
        parent: tk.Misc,
        fonts: dict[str, tkfont.Font],
        on_state_change: Optional[Callable[[], None]] = None,
        on_alarm_trigger: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent, bg=PALETTE["bg_app"])
        self._fonts = fonts
        self._on_state_change = on_state_change
        self._on_alarm_trigger = on_alarm_trigger

        self.engine = CountdownEngine()
        self.engine.configure(0, 5, 0)
        self._alarm_player = AlarmPlayer(bell_callback=self._safe_bell)

        self._tick_after_id: Optional[str] = None
        self._blink_after_id: Optional[str] = None
        self._blink_bright: bool = True

        self._hours_var = tk.StringVar(value="00")
        self._minutes_var = tk.StringVar(value="05")
        self._seconds_var = tk.StringVar(value="00")
        self._sound_enabled_var = tk.BooleanVar(value=True)

        self._entries: list[tk.Entry] = []
        self._step_buttons: list[tk.Button] = []
        self._preset_buttons: dict[int, RoundedButton] = {}

        self._build_ui()
        self._sync_ui()

    @property
    def is_running(self) -> bool:
        return self.engine.state == CountdownState.RUNNING

    @property
    def is_ringing(self) -> bool:
        return self.engine.state == CountdownState.FINISHED

    def _safe_bell(self) -> None:
        def _ring() -> None:
            try:
                self.winfo_toplevel().bell()
            except tk.TclError:
                pass

        try:
            self.after(0, _ring)
        except tk.TclError:
            pass

    def _build_ui(self) -> None:
        # Banner cảnh báo hết giờ (ẩn khi bình thường)
        self._banner = tk.Frame(
            self,
            bg=PALETTE["banner_bright"],
            padx=16,
            pady=7,
        )
        self._banner_label = tk.Label(
            self._banner,
            text="HẾT GIỜ ĐẾM NGƯỢC!",
            font=self._fonts["banner"],
            fg="#FFFFFF",
            bg=PALETTE["banner_bright"],
        )
        self._banner_label.pack(side="left", padx=(4, 12))

        self._banner_stop_btn = RoundedButton(
            self._banner,
            text="Tắt chuông",
            command=self.stop_alarm,
            variant="secondary",
            font=self._fonts["button"],
            width=116,
            height=32,
            radius=9,
            parent_bg=PALETTE["banner_bright"],
        )
        self._banner_stop_btn.pack(side="right")

        # Card chính
        self._card = tk.Frame(
            self,
            bg=PALETTE["bg_surface"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=22,
            pady=12,
        )
        self._card.pack(fill="both", expand=True, padx=18, pady=(6, 14))

        # Vòng tròn tiến độ
        self._ring_size = 204
        self._canvas = tk.Canvas(
            self._card,
            width=self._ring_size,
            height=self._ring_size,
            bg=PALETTE["bg_surface"],
            highlightthickness=0,
            bd=0,
        )
        self._canvas.pack(pady=(0, 6))
        self._draw_progress_ring()

        # Khu vực nhập Giờ : Phút : Giây
        input_row = tk.Frame(self._card, bg=PALETTE["bg_surface"])
        input_row.pack(pady=(0, 2))

        self._build_hms_field(input_row, "Giờ", self._hours_var, 99, 0)
        tk.Label(
            input_row,
            text=":",
            font=self._fonts["entry"],
            fg=PALETTE["text_muted"],
            bg=PALETTE["bg_surface"],
        ).pack(side="left", padx=4, pady=(14, 0))
        self._build_hms_field(input_row, "Phút", self._minutes_var, 59, 1)
        tk.Label(
            input_row,
            text=":",
            font=self._fonts["entry"],
            fg=PALETTE["text_muted"],
            bg=PALETTE["bg_surface"],
        ).pack(side="left", padx=4, pady=(14, 0))
        self._build_hms_field(input_row, "Giây", self._seconds_var, 59, 2)

        # Thông báo lỗi inline
        self._error_label = tk.Label(
            self._card,
            text="",
            font=self._fonts["small"],
            fg=PALETTE["slowest"],
            bg=PALETTE["bg_surface"],
            height=1,
        )
        self._error_label.pack(pady=(0, 4))

        # Hàng chọn nhanh (Preset chips)
        preset_row = tk.Frame(self._card, bg=PALETTE["bg_surface"])
        preset_row.pack(pady=(0, 10))

        for minutes in (1, 3, 5, 10, 15, 25):
            btn = RoundedButton(
                preset_row,
                text=f"{minutes} phút",
                command=lambda m=minutes: self.apply_preset(m),
                variant="chip_active" if minutes == 5 else "chip",
                font=self._fonts["chip"],
                width=68,
                height=30,
                radius=8,
                pad_x=16,
                parent_bg=PALETTE["bg_surface"],
            )
            btn.pack(side="left", padx=3)
            self._preset_buttons[minutes] = btn

        # Hàng nút điều khiển chính
        btn_row = tk.Frame(self._card, bg=PALETTE["bg_surface"])
        btn_row.pack(pady=(0, 8))

        self._btn_primary = RoundedButton(
            btn_row,
            text="Bắt đầu",
            command=self.toggle_start_pause,
            variant="success",
            font=self._fonts["button"],
            width=128,
            height=40,
            radius=11,
            parent_bg=PALETTE["bg_surface"],
        )
        self._btn_primary.pack(side="left", padx=6)

        self._btn_plus_min = RoundedButton(
            btn_row,
            text="+1 phút",
            command=lambda: self.add_seconds(60),
            variant="primary",
            font=self._fonts["button"],
            width=106,
            height=40,
            radius=11,
            parent_bg=PALETTE["bg_surface"],
        )
        self._btn_plus_min.pack(side="left", padx=6)

        self._btn_reset = RoundedButton(
            btn_row,
            text="Đặt lại",
            command=self.reset,
            variant="secondary",
            font=self._fonts["button"],
            width=108,
            height=40,
            radius=11,
            parent_bg=PALETTE["bg_surface"],
        )
        self._btn_reset.pack(side="left", padx=6)

        # Tùy chọn chuông báo
        sound_check = tk.Checkbutton(
            self._card,
            text="Bật chuông báo khi hết giờ",
            variable=self._sound_enabled_var,
            font=self._fonts["body"],
            fg=PALETTE["text_secondary"],
            bg=PALETTE["bg_surface"],
            activebackground=PALETTE["bg_surface"],
            activeforeground=PALETTE["text_primary"],
            selectcolor=PALETTE["bg_input"],
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        sound_check.pack(pady=(0, 4))

        hint = tk.Label(
            self._card,
            text="Phím tắt: Space Bắt đầu/Tạm dừng/Tắt chuông  ·  R Đặt lại",
            font=self._fonts["small"],
            fg=PALETTE["text_muted"],
            bg=PALETTE["bg_surface"],
        )
        hint.pack(side="bottom", pady=(2, 0))

    def _build_hms_field(
        self,
        parent: tk.Misc,
        label: str,
        var: tk.StringVar,
        max_value: int,
        field_index: int,
    ) -> None:
        col = tk.Frame(parent, bg=PALETTE["bg_surface"])
        col.pack(side="left", padx=4)

        tk.Label(
            col,
            text=label,
            font=self._fonts["small"],
            fg=PALETTE["text_secondary"],
            bg=PALETTE["bg_surface"],
        ).pack(pady=(0, 3))

        box = tk.Frame(
            col,
            bg=PALETTE["bg_input"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
        )
        box.pack()

        minus_btn = tk.Button(
            box,
            text="−",
            width=2,
            font=self._fonts["body_bold"],
            fg=PALETTE["text_secondary"],
            bg=PALETTE["bg_input"],
            activebackground=PALETTE["bg_surface_alt"],
            activeforeground=PALETTE["text_primary"],
            disabledforeground=PALETTE["disabled_fg"],
            relief="flat",
            bd=0,
            highlightthickness=0,
            cursor="hand2",
            command=lambda: self._step_field(var, max_value, -1),
        )
        minus_btn.pack(side="left", padx=(2, 0))

        entry = tk.Entry(
            box,
            textvariable=var,
            width=3,
            justify="center",
            font=self._fonts["entry"],
            fg=PALETTE["text_primary"],
            bg=PALETTE["bg_input"],
            insertbackground=PALETTE["accent"],
            disabledbackground=PALETTE["bg_input"],
            disabledforeground=PALETTE["text_muted"],
            relief="flat",
            bd=0,
            highlightthickness=0,
        )
        entry.pack(side="left", ipady=4)
        entry.bind("<Return>", lambda _e: self.toggle_start_pause())
        entry.bind("<FocusOut>", lambda _e: self._preview_from_inputs())

        plus_btn = tk.Button(
            box,
            text="+",
            width=2,
            font=self._fonts["body_bold"],
            fg=PALETTE["text_secondary"],
            bg=PALETTE["bg_input"],
            activebackground=PALETTE["bg_surface_alt"],
            activeforeground=PALETTE["text_primary"],
            disabledforeground=PALETTE["disabled_fg"],
            relief="flat",
            bd=0,
            highlightthickness=0,
            cursor="hand2",
            command=lambda: self._step_field(var, max_value, 1),
        )
        plus_btn.pack(side="left", padx=(0, 2))

        self._entries.append(entry)
        self._step_buttons.extend([minus_btn, plus_btn])
        _ = field_index

    def _step_field(self, var: tk.StringVar, max_value: int, delta: int) -> None:
        if self.engine.state != CountdownState.IDLE:
            return
        raw = var.get().strip()
        current = int(raw) if raw.isdigit() else 0
        new_val = (current + delta) % (max_value + 1)
        var.set(f"{new_val:02d}")
        self._preview_from_inputs()

    def _preview_from_inputs(self) -> None:
        if self.engine.state != CountdownState.IDLE:
            return
        try:
            h, m, s = parse_hms(
                self._hours_var.get(),
                self._minutes_var.get(),
                self._seconds_var.get(),
            )
        except ValueError as exc:
            self._error_label.configure(text=str(exc))
            return

        self._error_label.configure(text="")
        self._hours_var.set(f"{h:02d}")
        self._minutes_var.set(f"{m:02d}")
        self._seconds_var.set(f"{s:02d}")
        self.engine.configure(h, m, s)
        self._update_preset_highlight(h, m, s)
        self._draw_progress_ring()

    def _update_preset_highlight(self, h: int, m: int, s: int) -> None:
        total = h * 3600 + m * 60 + s
        for minutes, btn in self._preset_buttons.items():
            btn.set_variant("chip_active" if total == minutes * 60 else "chip")

    def _draw_progress_ring(self) -> None:
        self._canvas.delete("all")
        s = self._ring_size
        cx = s / 2.0
        cy = s / 2.0
        pad = 10
        x1, y1, x2, y2 = pad, pad, s - pad, s - pad

        # Vòng nền tối và đường rãnh tiến độ
        self._canvas.create_oval(
            x1,
            y1,
            x2,
            y2,
            fill=PALETTE["bg_input"],
            outline=PALETTE["border"],
            width=9,
        )

        remaining = self.engine.remaining_seconds()
        progress = self.engine.progress()
        state = self.engine.state

        if state == CountdownState.FINISHED:
            arc_color = PALETTE["danger"]
            status_text = "Đã hết giờ!"
            status_color = PALETTE["slowest"]
            # Viền đỏ đầy vòng khi hết giờ (dùng oval để tránh bug extent=360)
            self._canvas.create_oval(
                x1,
                y1,
                x2,
                y2,
                fill=PALETTE["bg_input"],
                outline=arc_color,
                width=9,
            )
        else:
            if state == CountdownState.RUNNING and remaining <= 10.0:
                arc_color = PALETTE["warning"]
            elif state == CountdownState.PAUSED:
                arc_color = PALETTE["warning"]
            else:
                arc_color = PALETTE["accent"]

            if progress > 0.0001:
                # Tk create_arc(extent=360) vẽ cung 0 độ -> kẹp tối đa 359.9
                extent = min(359.9, 360.0 * progress)
                self._canvas.create_arc(
                    x1,
                    y1,
                    x2,
                    y2,
                    start=90,
                    extent=extent,
                    style="arc",
                    outline=arc_color,
                    width=9,
                )

            if state == CountdownState.RUNNING:
                status_text = "Sắp hết giờ!" if remaining <= 10.0 else "Đang đếm ngược..."
                status_color = PALETTE["warning"] if remaining <= 10.0 else PALETTE["accent"]
            elif state == CountdownState.PAUSED:
                status_text = "Đã tạm dừng"
                status_color = PALETTE["warning"]
            else:
                status_text = "Sẵn sàng"
                status_color = PALETTE["text_secondary"]

        self._canvas.create_text(
            cx,
            cy - 8,
            text=format_countdown(remaining),
            fill=PALETTE["slowest"] if state == CountdownState.FINISHED else PALETTE["text_primary"],
            font=self._fonts["cd_digits"],
        )
        self._canvas.create_text(
            cx,
            cy + 28,
            text=status_text,
            fill=status_color,
            font=self._fonts["small_bold"],
        )

    def _set_inputs_enabled(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        for entry in self._entries:
            entry.configure(state=state)
        for btn in self._step_buttons:
            btn.configure(state=state, cursor="hand2" if enabled else "arrow")
        for preset_btn in self._preset_buttons.values():
            preset_btn.set_enabled(enabled)

    def _show_banner(self) -> None:
        if not self._banner.winfo_ismapped():
            self._banner.pack(fill="x", padx=18, pady=(6, 4), before=self._card)
        self._blink_bright = True
        self._blink_banner()

    def _hide_banner(self) -> None:
        if self._blink_after_id is not None:
            try:
                self.after_cancel(self._blink_after_id)
            except tk.TclError:
                pass
            self._blink_after_id = None
        if self._banner.winfo_ismapped():
            self._banner.pack_forget()

    def _blink_banner(self) -> None:
        if self.engine.state != CountdownState.FINISHED:
            self._hide_banner()
            return
        color = PALETTE["banner_bright"] if self._blink_bright else PALETTE["banner_dark"]
        self._banner.configure(bg=color)
        self._banner_label.configure(bg=color)
        self._banner_stop_btn.configure(bg=color)
        self._blink_bright = not self._blink_bright
        try:
            self._blink_after_id = self.after(400, self._blink_banner)
        except tk.TclError:
            self._blink_after_id = None

    def _schedule_tick(self) -> None:
        self._cancel_tick()
        if self.engine.state == CountdownState.RUNNING:
            try:
                self._tick_after_id = self.after(50, self._on_tick)
            except tk.TclError:
                self._tick_after_id = None

    def _cancel_tick(self) -> None:
        if self._tick_after_id is not None:
            try:
                self.after_cancel(self._tick_after_id)
            except tk.TclError:
                pass
            self._tick_after_id = None

    def _on_tick(self) -> None:
        self._tick_after_id = None
        finished_now = self.engine.tick()
        if finished_now:
            self._handle_finished()
            return
        self._draw_progress_ring()
        if self.engine.state == CountdownState.RUNNING:
            self._schedule_tick()

    def _handle_finished(self) -> None:
        self._cancel_tick()
        self._sync_ui()
        self._show_banner()
        if self._sound_enabled_var.get():
            self._alarm_player.start()
        if self._on_state_change is not None:
            self._on_state_change()
        if self._on_alarm_trigger is not None:
            self._on_alarm_trigger()

    def _notify_state(self) -> None:
        if self._on_state_change is not None:
            self._on_state_change()

    def _sync_ui(self) -> None:
        state = self.engine.state
        self._draw_progress_ring()

        if state == CountdownState.IDLE:
            self._set_inputs_enabled(True)
            self._btn_primary.set_text("Bắt đầu")
            self._btn_primary.set_variant("success")
            self._btn_plus_min.set_enabled(False)
            self._btn_reset.set_enabled(self.engine.total_seconds > 0)
            self._hide_banner()
        elif state == CountdownState.RUNNING:
            self._set_inputs_enabled(False)
            self._btn_primary.set_text("Tạm dừng")
            self._btn_primary.set_variant("warning")
            self._btn_plus_min.set_enabled(True)
            self._btn_reset.set_enabled(True)
            self._hide_banner()
        elif state == CountdownState.PAUSED:
            self._set_inputs_enabled(False)
            self._btn_primary.set_text("Tiếp tục")
            self._btn_primary.set_variant("success")
            self._btn_plus_min.set_enabled(True)
            self._btn_reset.set_enabled(True)
            self._hide_banner()
        elif state == CountdownState.FINISHED:
            self._set_inputs_enabled(False)
            self._btn_primary.set_text("Tắt chuông")
            self._btn_primary.set_variant("danger")
            self._btn_plus_min.set_enabled(False)
            self._btn_reset.set_enabled(True)

    def apply_preset(self, minutes: int) -> None:
        if self.engine.state != CountdownState.IDLE:
            return
        self._error_label.configure(text="")
        self._hours_var.set("00")
        self._minutes_var.set(f"{minutes:02d}")
        self._seconds_var.set("00")
        self.engine.configure(0, minutes, 0)
        self._update_preset_highlight(0, minutes, 0)
        self._sync_ui()

    def toggle_start_pause(self) -> None:
        state = self.engine.state
        if state == CountdownState.FINISHED:
            self.stop_alarm()
            return
        if state == CountdownState.RUNNING:
            self._cancel_tick()
            self.engine.pause()
            if self.engine.state == CountdownState.FINISHED:
                self._handle_finished()
                return
            self._sync_ui()
            self._notify_state()
            return
        if state == CountdownState.IDLE:
            try:
                h, m, s = parse_hms(
                    self._hours_var.get(),
                    self._minutes_var.get(),
                    self._seconds_var.get(),
                )
            except ValueError as exc:
                self._error_label.configure(text=str(exc))
                return
            total = self.engine.configure(h, m, s)
            if total <= 0:
                self._error_label.configure(
                    text="Vui lòng nhập thời gian lớn hơn 0 giây."
                )
                return
            self._error_label.configure(text="")
            self._hours_var.set(f"{h:02d}")
            self._minutes_var.set(f"{m:02d}")
            self._seconds_var.set(f"{s:02d}")
            self._update_preset_highlight(h, m, s)

        if self.engine.start():
            # Đưa focus ra khỏi Entry để phím Space hoạt động ngay lập tức
            self._canvas.focus_set()
            self._sync_ui()
            self._schedule_tick()
            self._notify_state()

    def add_seconds(self, delta: int) -> None:
        if self.engine.state not in (CountdownState.RUNNING, CountdownState.PAUSED):
            return
        self.engine.add_seconds(delta)
        self._draw_progress_ring()

    def stop_alarm(self) -> None:
        self._alarm_player.stop()
        self._hide_banner()
        self.engine.stop_alarm()
        self._sync_ui()
        self._notify_state()

    def reset(self) -> None:
        self._cancel_tick()
        self._alarm_player.stop()
        self._hide_banner()
        self._error_label.configure(text="")
        self.engine.reset()
        self._sync_ui()
        self._notify_state()

    def cleanup(self) -> None:
        self._cancel_tick()
        self._hide_banner()
        self._alarm_player.stop()
