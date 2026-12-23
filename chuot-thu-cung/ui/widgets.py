"""Các widget tùy chỉnh: thẻ động vật AnimalCard và ô thử con trỏ trực tiếp CursorTestPad."""

import tkinter as tk
import tkinter.font as tkfont
from typing import Callable

from core.animals import AnimalCursor, hotspot_for_size
from .theme import PALETTE, RoundedButton, draw_rounded_rect


class AnimalCard(tk.Canvas):
    """Thẻ hiển thị một mẫu con trỏ động vật có trạng thái hover, chọn và đang dùng."""

    CARD_WIDTH = 172
    CARD_HEIGHT = 156

    def __init__(
        self,
        parent: tk.Misc,
        animal: AnimalCursor,
        image: tk.PhotoImage,
        fonts: dict[str, tkfont.Font],
        on_select: Callable[[str], None],
        on_apply: Callable[[str], None],
        parent_bg: str = PALETTE["bg_app"],
    ) -> None:
        self.animal = animal
        self._image = image
        self._fonts = fonts
        self._on_select = on_select
        self._on_apply = on_apply

        self._selected = False
        self._active = False
        self._hovered = False
        self._actual_width = self.CARD_WIDTH

        super().__init__(
            parent,
            width=self.CARD_WIDTH,
            height=self.CARD_HEIGHT,
            bg=parent_bg,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
            takefocus=0,
        )

        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)
        self.bind("<Double-Button-1>", self._on_double_click)
        self.bind("<Configure>", self._on_configure)
        self._render()

    def _on_configure(self, event: tk.Event) -> None:
        if event.width > 10 and event.width != self._actual_width:
            self._actual_width = event.width
            self._render()

    def set_selected(self, selected: bool) -> None:
        if selected != self._selected:
            self._selected = selected
            self._render()

    def set_active(self, active: bool) -> None:
        if active != self._active:
            self._active = active
            self._render()

    def _on_enter(self, _event: tk.Event) -> None:
        self._hovered = True
        self._render()

    def _on_leave(self, _event: tk.Event) -> None:
        self._hovered = False
        self._render()

    def _on_click(self, _event: tk.Event) -> None:
        self._on_select(self.animal.id)

    def _on_double_click(self, _event: tk.Event) -> None:
        self._on_select(self.animal.id)
        self._on_apply(self.animal.id)

    def _render(self) -> None:
        self.delete("all")
        w = max(120, self._actual_width)
        h = self.CARD_HEIGHT
        cx = w / 2.0

        if self._selected:
            bg = self.animal.card_bg
            outline = self.animal.accent
            border_w = 2.6
        elif self._hovered:
            bg = PALETTE["bg_surface_alt"]
            outline = self.animal.accent
            border_w = 1.6
        else:
            bg = PALETTE["bg_surface"]
            outline = PALETTE["border"]
            border_w = 1.2

        if self._selected:
            draw_rounded_rect(self, 2, 2, w - 2, h - 2, 16, fill=bg, outline=outline, width=border_w)
        else:
            draw_rounded_rect(self, 3, 3, w - 3, h - 3, 15, fill=bg, outline=outline, width=border_w)

        # Nền tròn pastel nhẹ sau hình con vật (đẩy xuống nhẹ để chừa chỗ cho badge)
        halo_r = 40
        halo_cy = 67
        self.create_oval(
            cx - halo_r,
            halo_cy - halo_r,
            cx + halo_r,
            halo_cy + halo_r,
            fill=self.animal.card_bg if not self._selected else "#111827",
            outline="",
        )

        self.create_image(cx, halo_cy, image=self._image, anchor="center")

        if self.animal.category == "mythical":
            self.create_text(
                16,
                17,
                text="✦",
                fill=PALETTE["myth_gold"],
                font=self._fonts["card_title"],
                anchor="center",
            )

        if self._active:
            badge_text = "Đang dùng"
            badge_w = max(72, self._fonts["badge"].measure(badge_text) + 16)
            badge_h = 19
            bx2 = w - 9
            bx1 = bx2 - badge_w
            by1 = 8
            by2 = by1 + badge_h
            draw_rounded_rect(
                self,
                bx1,
                by1,
                bx2,
                by2,
                9,
                fill=PALETTE["success_bg"],
                outline=PALETTE["success"],
                width=1.0,
            )
            self.create_text(
                (bx1 + bx2) / 2.0,
                (by1 + by2) / 2.0,
                text=badge_text,
                fill=PALETTE["success_fg"],
                font=self._fonts["badge"],
                anchor="center",
            )

        self.create_text(
            cx,
            122,
            text=self.animal.name,
            fill=PALETTE["text_primary"],
            font=self._fonts["card_title"],
            anchor="center",
        )
        self.create_text(
            cx,
            141,
            text=self.animal.tagline,
            fill=PALETTE["text_muted"] if not self._selected else self.animal.accent,
            font=self._fonts["card_sub"],
            anchor="center",
        )


class CursorTestPad(tk.Frame):
    """Vùng thử con trỏ trực tiếp với nút bấm mục tiêu và tùy chọn nền sáng/tối."""

    def __init__(
        self,
        parent: tk.Misc,
        fonts: dict[str, tkfont.Font],
        bg_surface: str = PALETTE["bg_surface"],
    ) -> None:
        super().__init__(parent, bg=bg_surface)
        self._fonts = fonts
        self._bg_surface = bg_surface
        self._light_mode = False
        self._cursor_img: tk.PhotoImage | None = None
        self._cursor_size = 48
        self._cursor_name = "Mèo Cam"
        self._hit_count = 0
        self._hover_pos: tuple[int, int] | None = None
        self._btn_hovered = False
        self._btn_pressed = False
        self._canvas_w = 390
        self._canvas_h = 166
        self._target_box = (0.0, 0.0, 0.0, 0.0)
        self._dots: list[tuple[float, float, float, str]] = []

        self._build_ui()

    def _build_ui(self) -> None:
        top = tk.Frame(self, bg=self._bg_surface)
        top.pack(fill="x", pady=(0, 8))

        tk.Label(
            top,
            text="Thử con trỏ trực tiếp",
            font=self._fonts["section"],
            fg=PALETTE["text_primary"],
            bg=self._bg_surface,
        ).pack(side="left")

        self._size_label = tk.Label(
            top,
            text="48×48 px",
            font=self._fonts["small_bold"],
            fg=PALETTE["accent_alt"],
            bg=PALETTE["bg_input"],
            padx=8,
            pady=3,
        )
        self._size_label.pack(side="right", padx=(6, 0))

        self._theme_btn = RoundedButton(
            top,
            text="Nền sáng",
            command=self.toggle_background,
            variant="secondary",
            font=self._fonts["small_bold"],
            width=78,
            height=26,
            radius=8,
            pad_x=16,
            parent_bg=self._bg_surface,
        )
        self._theme_btn.pack(side="right")

        self.canvas = tk.Canvas(
            self,
            width=self._canvas_w,
            height=self._canvas_h,
            bg=PALETTE["bg_pad_dark"],
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
            bd=0,
            cursor="arrow",
        )
        self.canvas.pack(fill="x")

        self.canvas.bind("<Configure>", self._on_configure)
        self.canvas.bind("<Enter>", self._on_enter)
        self.canvas.bind("<Leave>", self._on_leave)
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)

        self._desc_label = tk.Label(
            self,
            text="",
            font=self._fonts["small"],
            fg=PALETTE["text_muted"],
            bg=self._bg_surface,
            anchor="w",
            justify="left",
            wraplength=390,
        )
        self._desc_label.pack(fill="x", pady=(8, 0))

        self._redraw()

    def set_cursor(self, name: str, description: str, size: int, image: tk.PhotoImage) -> None:
        self._cursor_name = name
        self._cursor_size = size
        self._cursor_img = image
        self._size_label.configure(text=f"{size}×{size} px")
        self._desc_label.configure(text=f"{name}: {description}")
        self._redraw()

    def toggle_background(self) -> None:
        self._light_mode = not self._light_mode
        self._theme_btn.set_text("Nền tối" if self._light_mode else "Nền sáng")
        self.canvas.configure(
            bg=PALETTE["bg_pad_light"] if self._light_mode else PALETTE["bg_pad_dark"]
        )
        self._redraw()

    @property
    def hit_count(self) -> int:
        return self._hit_count

    @property
    def is_light_mode(self) -> bool:
        return self._light_mode

    def _on_configure(self, event: tk.Event) -> None:
        if event.width > 40 and event.height > 40:
            self._canvas_w = event.width
            self._canvas_h = event.height
            self._desc_label.configure(wraplength=max(220, event.width - 6))
            self._redraw()

    def _on_enter(self, event: tk.Event) -> None:
        try:
            self.canvas.configure(cursor="none")
        except tk.TclError:
            pass
        self._hover_pos = (event.x, event.y)
        self._update_hit_hover(event.x, event.y)
        self._redraw()

    def _on_leave(self, _event: tk.Event) -> None:
        try:
            self.canvas.configure(cursor="arrow")
        except tk.TclError:
            pass
        self._hover_pos = None
        self._btn_hovered = False
        self._btn_pressed = False
        self._redraw()

    def _on_motion(self, event: tk.Event) -> None:
        self._hover_pos = (event.x, event.y)
        self._update_hit_hover(event.x, event.y)
        self._redraw()

    def _on_press(self, event: tk.Event) -> None:
        self._hover_pos = (event.x, event.y)
        if self._point_in_target(event.x, event.y):
            self._btn_pressed = True
            self._redraw()

    def _on_release(self, event: tk.Event) -> None:
        self._hover_pos = (event.x, event.y)
        was_pressed = self._btn_pressed
        self._btn_pressed = False
        if was_pressed and self._point_in_target(event.x, event.y):
            self._hit_count += 1
        elif self._point_in_dot(event.x, event.y):
            self._hit_count += 1
        self._update_hit_hover(event.x, event.y)
        self._redraw()

    def _point_in_target(self, x: float, y: float) -> bool:
        x1, y1, x2, y2 = self._target_box
        return x1 <= x <= x2 and y1 <= y <= y2

    def _point_in_dot(self, x: float, y: float) -> bool:
        for dx, dy, r, _color in self._dots:
            if (x - dx) ** 2 + (y - dy) ** 2 <= (r + 4) ** 2:
                return True
        return False

    def _update_hit_hover(self, x: float, y: float) -> None:
        self._btn_hovered = self._point_in_target(x, y)

    def _redraw(self) -> None:
        c = self.canvas
        c.delete("all")
        w, h = self._canvas_w, self._canvas_h

        # Lưới chấm mảnh để thấy rõ viền trắng sticker trên cả nền tối lẫn nền sáng
        dot_color = "#CBD5E1" if self._light_mode else "#1E293B"
        for gx in range(20, w, 28):
            for gy in range(20, h, 28):
                c.create_oval(gx - 1, gy - 1, gx + 1, gy + 1, fill=dot_color, outline="")

        sub_color = "#475569" if self._light_mode else "#94A3B8"
        title_color = "#0F172A" if self._light_mode else "#F1F5F9"

        c.create_text(
            14,
            16,
            text=f"Di chuột vào đây để thử {self._cursor_name}",
            fill=sub_color,
            font=self._fonts["small"],
            anchor="w",
        )
        c.create_text(
            w - 14,
            16,
            text=f"Trúng đích ×{self._hit_count}" if self._hit_count > 0 else "Nhấp thử mục tiêu",
            fill="#16A34A" if (self._hit_count > 0 and self._light_mode) else (
                PALETTE["success_fg"] if self._hit_count > 0 else sub_color
            ),
            font=self._fonts["small_bold"],
            anchor="e",
        )

        # Nút mục tiêu ở giữa
        bw, bh = 178, 42
        bx1 = (w - bw) / 2.0
        by1 = (h - bh) / 2.0 + 4
        bx2 = bx1 + bw
        by2 = by1 + bh
        self._target_box = (bx1, by1, bx2, by2)

        if self._btn_pressed:
            btn_fill = PALETTE["accent_active"]
        elif self._btn_hovered:
            btn_fill = PALETTE["accent_hover"]
        else:
            btn_fill = PALETTE["accent"]
        draw_rounded_rect(c, bx1, by1, bx2, by2, 12, fill=btn_fill, outline="#FFFFFF", width=1.4)
        c.create_text(
            (bx1 + bx2) / 2.0,
            (by1 + by2) / 2.0,
            text="Nhấn thử vào đây!",
            fill="#1F0916",
            font=self._fonts["button"],
            anchor="center",
        )

        # 2 chấm tròn nhỏ để kiểm tra độ chính xác của đầu mũi tên (hotspot)
        self._dots = [
            (bx1 - 44, by1 + bh / 2.0, 11, "#38BDF8"),
            (bx2 + 44, by1 + bh / 2.0, 11, "#4ADE80"),
        ]
        for dx, dy, r, color in self._dots:
            c.create_oval(dx - r, dy - r, dx + r, dy + r, fill=color, outline=title_color, width=1.5)
            c.create_oval(dx - 3, dy - 3, dx + 3, dy + 3, fill="#FFFFFF", outline="")

        # Hiển thị ảnh xem trước tĩnh ở góc dưới khi chuột chưa ở trong ô
        if self._cursor_img is not None:
            if self._hover_pos is not None:
                hx, hy = hotspot_for_size(self._cursor_size)
                mx, my = self._hover_pos
                c.create_image(mx - hx, my - hy, image=self._cursor_img, anchor="nw")
            else:
                c.create_text(
                    w / 2.0,
                    h - 20,
                    text="Rê chuột vào khung này để ngắm con trỏ đúng kích thước thật",
                    fill=sub_color,
                    font=self._fonts["small"],
                    anchor="center",
                )
