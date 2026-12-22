"""Cửa sổ chính của phần mềm Đồng Hồ PC."""

import tkinter as tk

from .clock_tab import ClockTab
from .countdown_tab import CountdownTab
from .stopwatch_tab import StopwatchTab
from .theme import PALETTE, RoundedButton, configure_ttk_styles, resolve_fonts

TAB_LABELS: dict[str, str] = {
    "clock": "Xem giờ",
    "stopwatch": "Bấm giờ",
    "countdown": "Đếm ngược",
}


class ClockApp:
    """Ứng dụng desktop tích hợp Xem giờ, Bấm giờ và Đếm ngược."""

    def __init__(self, root: tk.Tk | None = None) -> None:
        self.root = root if root is not None else tk.Tk()
        self.root.title("Đồng Hồ PC — Xem giờ · Bấm giờ · Đếm ngược")
        self.root.configure(bg=PALETTE["bg_app"])

        width, height = 560, 680
        self.root.minsize(520, 640)
        self._center_window(width, height)

        self.fonts = resolve_fonts(self.root)
        configure_ttk_styles(self.root, self.fonts)

        self._active_tab: str = "clock"
        self._tab_buttons: dict[str, RoundedButton] = {}
        self._tabs: dict[str, tk.Frame] = {}

        self._build_header()
        self._build_tabs()
        self._bind_shortcuts()

        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.switch_tab("clock")

    def _center_window(self, width: int, height: int) -> None:
        try:
            self.root.update_idletasks()
            screen_w = self.root.winfo_screenwidth()
            screen_h = self.root.winfo_screenheight()
            x = max(0, (screen_w - width) // 2)
            y = max(0, (screen_h - height) // 2)
            self.root.geometry(f"{width}x{height}+{x}+{y}")
        except tk.TclError:
            self.root.geometry(f"{width}x{height}")

    def _build_header(self) -> None:
        header = tk.Frame(self.root, bg=PALETTE["bg_app"], padx=18, pady=14)
        header.pack(fill="x")

        title_row = tk.Frame(header, bg=PALETTE["bg_app"])
        title_row.pack(fill="x", pady=(0, 12))

        tk.Label(
            title_row,
            text="Đồng Hồ PC",
            font=self.fonts["app_title"],
            fg=PALETTE["text_primary"],
            bg=PALETTE["bg_app"],
        ).pack(side="left")

        tk.Label(
            title_row,
            text="Xem giờ  ·  Bấm giờ  ·  Đếm ngược",
            font=self.fonts["small"],
            fg=PALETTE["text_muted"],
            bg=PALETTE["bg_app"],
        ).pack(side="right", pady=(4, 0))

        # Thanh chuyển tab dạng segmented pill
        nav_frame = tk.Frame(
            header,
            bg=PALETTE["bg_input"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=5,
            pady=5,
        )
        nav_frame.pack(fill="x")

        for key in ("clock", "stopwatch", "countdown"):
            btn = RoundedButton(
                nav_frame,
                text=TAB_LABELS[key],
                command=lambda k=key: self.switch_tab(k),
                variant="tab_inactive",
                font=self.fonts["tab"],
                width=142,
                height=36,
                radius=9,
                parent_bg=PALETTE["bg_input"],
            )
            btn.pack(side="left", expand=True, fill="x", padx=2)
            self._tab_buttons[key] = btn

    def _build_tabs(self) -> None:
        self._container = tk.Frame(self.root, bg=PALETTE["bg_app"])
        self._container.pack(fill="both", expand=True)

        self.clock_tab = ClockTab(self._container, self.fonts)
        self.stopwatch_tab = StopwatchTab(
            self._container,
            self.fonts,
            on_state_change=self._update_tab_indicators,
        )
        self.countdown_tab = CountdownTab(
            self._container,
            self.fonts,
            on_state_change=self._update_tab_indicators,
            on_alarm_trigger=self._on_countdown_alarm,
        )

        self._tabs = {
            "clock": self.clock_tab,
            "stopwatch": self.stopwatch_tab,
            "countdown": self.countdown_tab,
        }

    def _bind_shortcuts(self) -> None:
        self.root.bind("<space>", self._on_space)
        self.root.bind("<Key-l>", self._on_lap_key)
        self.root.bind("<Key-L>", self._on_lap_key)
        self.root.bind("<Key-r>", self._on_reset_key)
        self.root.bind("<Key-R>", self._on_reset_key)
        self.root.bind("<Key-1>", lambda e: self._on_tab_key(e, "clock"))
        self.root.bind("<Key-2>", lambda e: self._on_tab_key(e, "stopwatch"))
        self.root.bind("<Key-3>", lambda e: self._on_tab_key(e, "countdown"))

    def _focus_is_entry(self) -> bool:
        try:
            widget = self.root.focus_get()
        except (KeyError, tk.TclError):
            return False
        return isinstance(widget, tk.Entry)

    def _on_space(self, _event: tk.Event) -> str | None:
        if self._focus_is_entry():
            return None
        if self._active_tab == "stopwatch":
            self.stopwatch_tab.toggle_start_pause()
            return "break"
        if self._active_tab == "countdown":
            self.countdown_tab.toggle_start_pause()
            return "break"
        return None

    def _on_lap_key(self, _event: tk.Event) -> str | None:
        if self._focus_is_entry():
            return None
        if self._active_tab == "stopwatch":
            self.stopwatch_tab.record_lap()
            return "break"
        return None

    def _on_reset_key(self, _event: tk.Event) -> str | None:
        if self._focus_is_entry():
            return None
        if self._active_tab == "stopwatch":
            self.stopwatch_tab.reset()
            return "break"
        if self._active_tab == "countdown":
            self.countdown_tab.reset()
            return "break"
        return None

    def _on_tab_key(self, _event: tk.Event, tab_key: str) -> str | None:
        if self._focus_is_entry():
            return None
        self.switch_tab(tab_key)
        return "break"

    def _on_countdown_alarm(self) -> None:
        self.switch_tab("countdown")
        try:
            self.root.deiconify()
            self.root.lift()
            self.root.attributes("-topmost", True)
            self.root.after(250, lambda: self._clear_topmost())
        except tk.TclError:
            pass

    def _clear_topmost(self) -> None:
        try:
            self.root.attributes("-topmost", False)
        except tk.TclError:
            pass

    def _update_tab_indicators(self) -> None:
        sw_active = self.stopwatch_tab.is_running
        cd_active = self.countdown_tab.is_running or self.countdown_tab.is_ringing

        for key, btn in self._tab_buttons.items():
            label = TAB_LABELS[key]
            if key == "stopwatch" and sw_active:
                label = f"{label} ●"
            elif key == "countdown" and cd_active:
                label = f"{label} ●"
            btn.set_text(label)
            btn.set_variant("tab_active" if key == self._active_tab else "tab_inactive")

    def switch_tab(self, tab_key: str) -> None:
        if tab_key not in self._tabs:
            return
        self._active_tab = tab_key
        for key, frame in self._tabs.items():
            if key == tab_key:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()
        self._update_tab_indicators()

    def close(self) -> None:
        for tab in (self.clock_tab, self.stopwatch_tab, self.countdown_tab):
            tab.cleanup()
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    def run(self) -> None:
        self.root.mainloop()
