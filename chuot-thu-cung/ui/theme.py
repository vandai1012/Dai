"""Bảng màu, font chữ, hàm vẽ bo góc và nút RoundedButton dùng chung."""

import tkinter as tk
import tkinter.font as tkfont
from typing import Callable, Optional

PALETTE: dict[str, str] = {
    "bg_app": "#0F172A",
    "bg_surface": "#1E293B",
    "bg_surface_alt": "#263348",
    "bg_input": "#0B1220",
    "bg_pad_dark": "#0F172A",
    "bg_pad_light": "#F8FAFC",
    "border": "#334155",
    "border_hover": "#64748B",
    "text_primary": "#F8FAFC",
    "text_secondary": "#CBD5E1",
    "text_muted": "#94A3B8",
    "accent": "#F472B6",
    "accent_hover": "#EC4899",
    "accent_active": "#DB2777",
    "accent_alt": "#38BDF8",
    "accent_alt_hover": "#0EA5E9",
    "success": "#22C55E",
    "success_bg": "#14532D",
    "success_fg": "#86EFAC",
    "warning": "#F59E0B",
    "warning_bg": "#451A03",
    "warning_fg": "#FCD34D",
    "danger": "#EF4444",
    "danger_hover": "#DC2626",
    "secondary": "#334155",
    "secondary_hover": "#475569",
    "disabled_bg": "#1E293B",
    "disabled_fg": "#475569",
    "disabled_border": "#293548",
    "myth_bg": "#1B1633",
    "myth_border": "#5B21B6",
    "myth_accent": "#C084FC",
    "myth_text": "#F3E8FF",
    "myth_gold": "#FCD34D",
}

BUTTON_VARIANTS: dict[str, dict[str, str]] = {
    "primary": {
        "bg": PALETTE["accent"],
        "hover": PALETTE["accent_hover"],
        "active": PALETTE["accent_active"],
        "fg": "#1F0916",
        "border": PALETTE["accent"],
    },
    "sky": {
        "bg": PALETTE["accent_alt"],
        "hover": PALETTE["accent_alt_hover"],
        "active": "#0284C7",
        "fg": "#082F49",
        "border": PALETTE["accent_alt"],
    },
    "success": {
        "bg": PALETTE["success"],
        "hover": "#16A34A",
        "active": "#15803D",
        "fg": "#052E16",
        "border": PALETTE["success"],
    },
    "restore": {
        "bg": "#3F1D2B",
        "hover": "#5B2338",
        "active": "#702843",
        "fg": "#FECDD3",
        "border": "#881337",
    },
    "secondary": {
        "bg": PALETTE["secondary"],
        "hover": PALETTE["secondary_hover"],
        "active": "#1E293B",
        "fg": PALETTE["text_primary"],
        "border": "#475569",
    },
    "chip": {
        "bg": PALETTE["bg_input"],
        "hover": PALETTE["bg_surface_alt"],
        "active": PALETTE["secondary"],
        "fg": PALETTE["text_muted"],
        "border": PALETTE["border"],
    },
    "chip_active": {
        "bg": "#4A1D3D",
        "hover": "#5E234D",
        "active": "#702A5C",
        "fg": "#FCE7F3",
        "border": PALETTE["accent"],
    },
    "chip_sky_active": {
        "bg": "#0C4A6E",
        "hover": "#075985",
        "active": "#0369A1",
        "fg": "#E0F2FE",
        "border": PALETTE["accent_alt"],
    },
    "myth_active": {
        "bg": "#3B1D5E",
        "hover": "#4C2478",
        "active": "#5B21B6",
        "fg": "#F3E8FF",
        "border": "#C084FC",
    },
}


def _pick_font(available: set[str], candidates: tuple[str, ...], fallback: str) -> str:
    lower_map = {name.lower(): name for name in available}
    for name in candidates:
        matched = lower_map.get(name.lower())
        if matched:
            return matched
    return fallback


def resolve_fonts(root: tk.Misc) -> dict[str, tkfont.Font]:
    """Chọn font tiếng Việt rõ nét nhất sẵn có trên hệ điều hành."""
    available = set(tkfont.families(root))
    ui_family = _pick_font(
        available,
        (
            "Segoe UI",
            "SF Pro Display",
            "Inter",
            "Ubuntu",
            "Liberation Sans",
            "DejaVu Sans",
        ),
        "TkDefaultFont",
    )

    return {
        "app_title": tkfont.Font(root=root, family=ui_family, size=15, weight="bold"),
        "section": tkfont.Font(root=root, family=ui_family, size=11, weight="bold"),
        "card_title": tkfont.Font(root=root, family=ui_family, size=10, weight="bold"),
        "card_sub": tkfont.Font(root=root, family=ui_family, size=8),
        "badge": tkfont.Font(root=root, family=ui_family, size=8, weight="bold"),
        "body": tkfont.Font(root=root, family=ui_family, size=9),
        "body_bold": tkfont.Font(root=root, family=ui_family, size=9, weight="bold"),
        "small": tkfont.Font(root=root, family=ui_family, size=8),
        "small_bold": tkfont.Font(root=root, family=ui_family, size=8, weight="bold"),
        "button": tkfont.Font(root=root, family=ui_family, size=9, weight="bold"),
        "button_lg": tkfont.Font(root=root, family=ui_family, size=10, weight="bold"),
        "chip": tkfont.Font(root=root, family=ui_family, size=9, weight="bold"),
    }


def draw_rounded_rect(
    canvas: tk.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    radius: float,
    fill: str,
    outline: str,
    width: float = 1.0,
) -> int:
    """Vẽ hình chữ nhật bo góc mịn trên Tkinter Canvas."""
    r = max(0.0, min(radius, (x2 - x1) / 2.0, (y2 - y1) / 2.0))
    points = [
        x1 + r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1,
    ]
    return canvas.create_polygon(
        points,
        smooth=True,
        fill=fill,
        outline=outline,
        width=width,
    )


class RoundedButton(tk.Canvas):
    """Nút bo góc tự vẽ, tự giãn theo bề rộng chữ tiếng Việt để không bao giờ cắt chữ."""

    def __init__(
        self,
        parent: tk.Misc,
        text: str,
        command: Optional[Callable[[], None]] = None,
        variant: str = "secondary",
        font: Optional[tkfont.Font] = None,
        width: int = 0,
        height: int = 36,
        radius: int = 10,
        pad_x: int = 24,
        parent_bg: Optional[str] = None,
    ) -> None:
        bg_color = parent_bg or self._safe_bg(parent)
        self._text = text
        self._command = command
        self._variant = variant if variant in BUTTON_VARIANTS else "secondary"
        self._font = font or tkfont.nametofont("TkDefaultFont")
        self._min_width = width
        self._btn_height = height
        self._radius = radius
        self._pad_x = pad_x
        self._enabled = True
        self._hovered = False
        self._pressed = False

        computed_width = self._compute_width()
        super().__init__(
            parent,
            width=computed_width,
            height=height,
            bg=bg_color,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
            takefocus=0,
        )

        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Configure>", self._on_configure)
        self._actual_width = computed_width
        self._render()

    @staticmethod
    def _safe_bg(parent: tk.Misc) -> str:
        try:
            return str(parent.cget("bg"))
        except tk.TclError:
            return PALETTE["bg_surface"]

    def _on_configure(self, event: tk.Event) -> None:
        if event.width > 2 and event.width != self._actual_width:
            self._actual_width = event.width
            self._render()

    def _compute_width(self) -> int:
        return max(self._min_width, self._font.measure(self._text) + self._pad_x)

    def _sync_width(self) -> None:
        new_w = self._compute_width()
        if int(float(self.cget("width"))) != new_w:
            self.configure(width=new_w)
            self._actual_width = max(self._actual_width, new_w)

    def _render(self) -> None:
        self.delete("all")
        w = max(2, self._actual_width if self._actual_width > 2 else int(float(self.cget("width"))))
        h = max(2, self._btn_height)

        if not self._enabled:
            fill = PALETTE["disabled_bg"]
            outline = PALETTE["disabled_border"]
            fg = PALETTE["disabled_fg"]
        else:
            colors = BUTTON_VARIANTS[self._variant]
            if self._pressed:
                fill = colors["active"]
            elif self._hovered:
                fill = colors["hover"]
            else:
                fill = colors["bg"]
            outline = colors["border"]
            fg = colors["fg"]

        draw_rounded_rect(self, 1, 1, w - 1, h - 1, self._radius, fill=fill, outline=outline, width=1.2)
        self.create_text(w / 2.0, h / 2.0, text=self._text, fill=fg, font=self._font, anchor="center")

    def set_text(self, text: str) -> None:
        if text != self._text:
            self._text = text
            self._sync_width()
            self._render()

    def get_text(self) -> str:
        return self._text

    def set_variant(self, variant: str) -> None:
        if variant in BUTTON_VARIANTS and variant != self._variant:
            self._variant = variant
            self._render()

    def set_enabled(self, enabled: bool) -> None:
        if enabled != self._enabled:
            self._enabled = enabled
            if not enabled:
                self._hovered = False
                self._pressed = False
            self.configure(cursor="hand2" if enabled else "arrow")
            self._render()

    def invoke(self) -> None:
        if self._enabled and self._command is not None:
            self._command()

    def _on_enter(self, _event: tk.Event) -> None:
        if self._enabled:
            self._hovered = True
            self._render()

    def _on_leave(self, _event: tk.Event) -> None:
        self._hovered = False
        self._pressed = False
        self._render()

    def _on_press(self, _event: tk.Event) -> None:
        if self._enabled:
            self._pressed = True
            self._render()

    def _on_release(self, event: tk.Event) -> None:
        if not self._enabled:
            return
        was_pressed = self._pressed
        self._pressed = False
        w = self._actual_width if self._actual_width > 2 else int(float(self.cget("width")))
        inside = 0 <= event.x <= w and 0 <= event.y <= self._btn_height
        self._hovered = inside
        self._render()
        if was_pressed and inside and self._command is not None:
            self._command()
