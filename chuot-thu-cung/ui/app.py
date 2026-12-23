"""Cửa sổ chính của ứng dụng Chuột Thú Cưng."""

from pathlib import Path
import random
import sys
import tkinter as tk
from tkinter import filedialog, messagebox

from core.animals import (
    ANIMALS,
    CATEGORY_CUTE,
    CATEGORY_MYTHICAL,
    DEFAULT_SIZE,
    PREVIEW_SIZES,
    SUPPORTED_SIZES,
    get_animal_by_id,
    get_animals_by_category,
)
from core.paths import get_icon_ico_path, get_icon_png_path, get_preview_path
from core.win_cursor import WinCursorManager

from .theme import PALETTE, RoundedButton, draw_rounded_rect, resolve_fonts
from .widgets import AnimalCard, CursorTestPad


class CuteCursorApp:
    """Ứng dụng desktop Windows đổi con trỏ chuột với 10 thú cưng & 5 linh thú huyền thoại."""

    def __init__(
        self,
        root: tk.Tk | None = None,
        manager: WinCursorManager | None = None,
    ) -> None:
        self.root = root if root is not None else tk.Tk()
        self.manager = manager if manager is not None else WinCursorManager()

        self.root.title("Chuột Thú Cưng — Đổi Con Trỏ Chuột Windows")
        self.root.configure(bg=PALETTE["bg_app"])

        width, height = 980, 748
        self.root.minsize(940, 700)
        self._center_window(width, height)

        self.fonts = resolve_fonts(self.root)

        # Giữ tham chiếu mạnh để Tkinter không thu hồi bộ nhớ PhotoImage
        self._images: dict[tuple[str, int], tk.PhotoImage] = {}
        self._icon_photo: tk.PhotoImage | None = None
        self._load_assets()
        self._apply_window_icon()

        state = self.manager.load_state()
        self._selected_id: str = state.active_animal_id or ANIMALS[0].id
        selected_animal = get_animal_by_id(self._selected_id) or ANIMALS[0]
        self._category: str = selected_animal.category
        self._active_id: str | None = state.active_animal_id
        self._active_custom_name: str | None = (
            Path(state.custom_cur_path).name if state.custom_cur_path else None
        )
        self._size: int = state.size if state.size in SUPPORTED_SIZES else DEFAULT_SIZE
        self._scope: str = state.scope if state.scope in ("arrow_only", "arrow_and_hand") else "arrow_only"
        self._persist_var = tk.BooleanVar(master=self.root, value=state.persist)

        self._cards: dict[str, AnimalCard] = {}
        self._category_buttons: dict[str, RoundedButton] = {}
        self._gallery_frames: dict[str, tk.Frame] = {}
        self._size_buttons: dict[int, RoundedButton] = {}
        self._scope_buttons: dict[str, RoundedButton] = {}

        self._build_header()
        self._build_gallery()
        self._build_studio()
        self._bind_shortcuts()

        self.switch_category(self._category, auto_select=False)
        self._refresh_all()
        if not self.manager.is_windows_native:
            self._set_feedback(
                "Đang chạy ở chế độ xem trước (không phải Windows) — mọi nút xem/thử/xuất .cur đều hoạt động.",
                kind="info",
            )
        else:
            self._set_feedback(
                "Chọn một bé thú cưng hoặc linh thú rồi bấm “Áp dụng ngay” (hoặc nhấp đúp vào thẻ).",
                kind="info",
            )

        self.root.protocol("WM_DELETE_WINDOW", self.close)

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

    def _load_assets(self) -> None:
        for animal in ANIMALS:
            for size in PREVIEW_SIZES:
                path = get_preview_path(animal.id, size)
                self._images[(animal.id, size)] = tk.PhotoImage(master=self.root, file=str(path))

    def _apply_window_icon(self) -> None:
        png_path = get_icon_png_path()
        if png_path.is_file():
            try:
                self._icon_photo = tk.PhotoImage(master=self.root, file=str(png_path))
                self.root.iconphoto(True, self._icon_photo)
            except tk.TclError:
                pass
        if sys.platform == "win32":
            ico_path = get_icon_ico_path()
            if ico_path.is_file():
                try:
                    self.root.iconbitmap(default=str(ico_path))
                except tk.TclError:
                    pass

    def _build_header(self) -> None:
        header = tk.Frame(self.root, bg=PALETTE["bg_app"], padx=24, pady=15)
        header.pack(fill="x")
        header.grid_columnconfigure(0, weight=1)
        header.grid_columnconfigure(1, weight=0)
        header.grid_columnconfigure(2, weight=1)

        left = tk.Frame(header, bg=PALETTE["bg_app"])
        left.grid(row=0, column=0, sticky="w")

        title_row = tk.Frame(left, bg=PALETTE["bg_app"])
        title_row.pack(anchor="w")

        if self._icon_photo is not None:
            mini = self._icon_photo.subsample(4, 4)
            self._header_icon = mini
            tk.Label(title_row, image=mini, bg=PALETTE["bg_app"]).pack(side="left", padx=(0, 9))

        tk.Label(
            title_row,
            text="Chuột Thú Cưng",
            font=self.fonts["app_title"],
            fg=PALETTE["text_primary"],
            bg=PALETTE["bg_app"],
        ).pack(side="left")

        tk.Label(
            left,
            text="15 mẫu động vật & linh thú huyền thoại",
            font=self.fonts["small"],
            fg=PALETTE["text_muted"],
            bg=PALETTE["bg_app"],
        ).pack(anchor="w", pady=(2, 0))

        # Thanh chuyển nhóm ở giữa header (không tốn thêm chiều cao cửa sổ)
        nav_pill = tk.Frame(
            header,
            bg=PALETTE["bg_input"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=4,
            pady=4,
        )
        nav_pill.grid(row=0, column=1, padx=10)

        cute_count = len(get_animals_by_category(CATEGORY_CUTE))
        myth_count = len(get_animals_by_category(CATEGORY_MYTHICAL))
        tab_defs = (
            (CATEGORY_CUTE, f"Thú cưng ({cute_count})"),
            (CATEGORY_MYTHICAL, f"✦ Huyền thoại ({myth_count})"),
        )
        for key, label in tab_defs:
            btn = RoundedButton(
                nav_pill,
                text=label,
                command=lambda k=key: self.switch_category(k),
                variant="chip",
                font=self.fonts["chip"],
                width=126 if key == CATEGORY_CUTE else 146,
                height=31,
                radius=8,
                pad_x=18,
                parent_bg=PALETTE["bg_input"],
            )
            btn.pack(side="left", padx=2)
            self._category_buttons[key] = btn

        self._status_canvas = tk.Canvas(
            header,
            width=210,
            height=32,
            bg=PALETTE["bg_app"],
            highlightthickness=0,
            bd=0,
        )
        self._status_canvas.grid(row=0, column=2, sticky="e")

    def _render_status_pill(self) -> None:
        if not self.manager.is_windows_native:
            text = "● Chế độ xem trước"
            bg, border, fg = PALETTE["warning_bg"], PALETTE["warning"], PALETTE["warning_fg"]
        elif self._active_id is not None:
            animal = get_animal_by_id(self._active_id)
            label = animal.name if animal else self._active_id
            text = f"● Đang dùng: {label}"
            bg, border, fg = PALETTE["success_bg"], PALETTE["success"], PALETTE["success_fg"]
        elif self._active_custom_name:
            short = self._active_custom_name[:18]
            text = f"● File ngoài: {short}"
            bg, border, fg = "#0C4A6E", PALETTE["accent_alt"], "#BAE6FD"
        else:
            text = "● Mặc định Windows"
            bg, border, fg = PALETTE["bg_surface"], PALETTE["border"], PALETTE["text_secondary"]

        pill_w = max(168, self.fonts["body_bold"].measure(text) + 32)
        h = 32
        self._status_canvas.configure(width=pill_w, height=h)
        self._status_canvas.delete("all")
        draw_rounded_rect(self._status_canvas, 1, 1, pill_w - 1, h - 1, 15, fill=bg, outline=border, width=1.2)
        self._status_canvas.create_text(
            pill_w / 2.0,
            h / 2.0,
            text=text,
            fill=fg,
            font=self.fonts["body_bold"],
            anchor="center",
        )

    def _build_gallery(self) -> None:
        # Cố định chiều cao vùng lưới (332px) để chuyển tab mượt không giật giao diện
        self._gallery_container = tk.Frame(self.root, bg=PALETTE["bg_app"], height=332, padx=20)
        self._gallery_container.pack(fill="x")
        self._gallery_container.pack_propagate(False)

        # Tab 1: Lưới 5×2 cho 10 thú cưng
        cute_frame = tk.Frame(self._gallery_container, bg=PALETTE["bg_app"])
        for c in range(5):
            cute_frame.grid_columnconfigure(c, weight=1, uniform="animal_col")

        for idx, animal in enumerate(get_animals_by_category(CATEGORY_CUTE)):
            row = idx // 5
            col = idx % 5
            card = AnimalCard(
                cute_frame,
                animal=animal,
                image=self._images[(animal.id, 80)],
                fonts=self.fonts,
                on_select=self.select_animal,
                on_apply=lambda aid: self.apply_selected(aid),
                parent_bg=PALETTE["bg_app"],
            )
            card.grid(row=row, column=col, padx=5, pady=5, sticky="nsew")
            self._cards[animal.id] = card
        self._gallery_frames[CATEGORY_CUTE] = cute_frame

        # Tab 2: Hàng 5×1 cho 5 linh thú huyền thoại + thẻ giới thiệu nổi bật ở hàng dưới
        myth_frame = tk.Frame(self._gallery_container, bg=PALETTE["bg_app"])
        for c in range(5):
            myth_frame.grid_columnconfigure(c, weight=1, uniform="myth_col")

        for idx, animal in enumerate(get_animals_by_category(CATEGORY_MYTHICAL)):
            card = AnimalCard(
                myth_frame,
                animal=animal,
                image=self._images[(animal.id, 80)],
                fonts=self.fonts,
                on_select=self.select_animal,
                on_apply=lambda aid: self.apply_selected(aid),
                parent_bg=PALETTE["bg_app"],
            )
            card.grid(row=0, column=idx, padx=5, pady=5, sticky="nsew")
            self._cards[animal.id] = card

        # Thẻ giới thiệu linh thú huyền thoại đang chọn (lấp gọn hàng 2, cân bằng với tab Thú cưng)
        showcase = tk.Frame(
            myth_frame,
            bg=PALETTE["myth_bg"],
            highlightbackground=PALETTE["myth_border"],
            highlightthickness=1,
            height=154,
            padx=22,
            pady=14,
        )
        showcase.grid(row=1, column=0, columnspan=5, padx=5, pady=5, sticky="nsew")
        showcase.pack_propagate(False)
        self._myth_showcase = showcase

        self._myth_emblem = tk.Canvas(
            showcase,
            width=116,
            height=116,
            bg=PALETTE["myth_bg"],
            highlightthickness=0,
            bd=0,
        )
        self._myth_emblem.pack(side="left", padx=(4, 22))

        info_col = tk.Frame(showcase, bg=PALETTE["myth_bg"])
        info_col.pack(side="left", fill="both", expand=True, pady=6)

        tk.Label(
            info_col,
            text="✦  BỘ SƯU TẬP LINH THÚ HUYỀN THOẠI",
            font=self.fonts["small_bold"],
            fg=PALETTE["myth_gold"],
            bg=PALETTE["myth_bg"],
            anchor="w",
        ).pack(anchor="w")

        title_line = tk.Frame(info_col, bg=PALETTE["myth_bg"])
        title_line.pack(anchor="w", pady=(3, 4))

        self._myth_name_lbl = tk.Label(
            title_line,
            text="",
            font=self.fonts["app_title"],
            fg=PALETTE["myth_text"],
            bg=PALETTE["myth_bg"],
        )
        self._myth_name_lbl.pack(side="left")

        self._myth_tag_lbl = tk.Label(
            title_line,
            text="",
            font=self.fonts["body_bold"],
            fg=PALETTE["myth_accent"],
            bg=PALETTE["myth_bg"],
        )
        self._myth_tag_lbl.pack(side="left", padx=(12, 0), pady=(3, 0))

        self._myth_desc_lbl = tk.Label(
            info_col,
            text="",
            font=self.fonts["body"],
            fg=PALETTE["text_secondary"],
            bg=PALETTE["myth_bg"],
            anchor="w",
            justify="left",
            wraplength=700,
        )
        self._myth_desc_lbl.pack(fill="x", anchor="w")

        tk.Label(
            info_col,
            text="Mẹo: Nhấp đúp vào bất kỳ linh thú nào để đổi con trỏ ngay — hỗ trợ đầy đủ 32 / 48 / 64px.",
            font=self.fonts["small"],
            fg=PALETTE["text_muted"],
            bg=PALETTE["myth_bg"],
            anchor="w",
        ).pack(anchor="w", pady=(8, 0))

        self._gallery_frames[CATEGORY_MYTHICAL] = myth_frame

    def _update_myth_showcase(self, animal_id: str) -> None:
        animal = get_animal_by_id(animal_id)
        if animal is None or animal.category != CATEGORY_MYTHICAL:
            animal = get_animals_by_category(CATEGORY_MYTHICAL)[0]

        img = self._images[(animal.id, 80)]
        self._myth_emblem.delete("all")
        self._myth_emblem.create_oval(
            4, 4, 112, 112, fill=animal.card_bg, outline=animal.accent, width=2.4
        )
        self._myth_emblem.create_oval(14, 14, 102, 102, fill="#111827", outline="")
        self._myth_emblem.create_image(58, 58, image=img, anchor="center")
        self._myth_name_lbl.configure(text=animal.name, fg=PALETTE["text_primary"])
        self._myth_tag_lbl.configure(text=f"·  {animal.tagline}", fg=animal.accent)
        self._myth_desc_lbl.configure(text=animal.description)

    def _build_studio(self) -> None:
        # Đóng gói thanh gợi ý phím tắt trước để luôn dành chỗ hiển thị ở đáy cửa sổ
        footer = tk.Frame(self.root, bg=PALETTE["bg_app"], padx=24, pady=8)
        footer.pack(fill="x", side="bottom")
        tk.Label(
            footer,
            text="Phím tắt: 1/2 Đổi nhóm  ·  ← → ↑ ↓ Chọn mẫu  ·  Enter Áp dụng  ·  Space Ngẫu nhiên  ·  R Mặc định",
            font=self.fonts["small"],
            fg=PALETTE["text_muted"],
            bg=PALETTE["bg_app"],
        ).pack(anchor="center")

        studio = tk.Frame(self.root, bg=PALETTE["bg_app"], padx=24, pady=10)
        studio.pack(fill="both", expand=True)

        studio.grid_columnconfigure(0, weight=5, uniform="studio")
        studio.grid_columnconfigure(1, weight=6, uniform="studio")

        # Cột trái: Ô thử con trỏ trực tiếp
        left_card = tk.Frame(
            studio,
            bg=PALETTE["bg_surface"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=16,
            pady=14,
        )
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        self.test_pad = CursorTestPad(left_card, self.fonts, bg_surface=PALETTE["bg_surface"])
        self.test_pad.pack(fill="both", expand=True)

        # Cột phải: Tùy chọn & Hành động
        right_card = tk.Frame(
            studio,
            bg=PALETTE["bg_surface"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=18,
            pady=14,
        )
        right_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        # 1. Kích thước
        size_row = tk.Frame(right_card, bg=PALETTE["bg_surface"])
        size_row.pack(fill="x", pady=(0, 10))
        tk.Label(
            size_row,
            text="Kích thước:",
            font=self.fonts["body_bold"],
            fg=PALETTE["text_secondary"],
            bg=PALETTE["bg_surface"],
            width=10,
            anchor="w",
        ).pack(side="left")

        size_labels = {32: "Nhỏ (32px)", 48: "Vừa (48px)", 64: "Lớn (64px)"}
        for size in SUPPORTED_SIZES:
            btn = RoundedButton(
                size_row,
                text=size_labels[size],
                command=lambda s=size: self.set_size(s),
                variant="chip",
                font=self.fonts["chip"],
                width=100,
                height=32,
                radius=9,
                pad_x=18,
                parent_bg=PALETTE["bg_surface"],
            )
            btn.pack(side="left", padx=(0, 6))
            self._size_buttons[size] = btn

        # 2. Phạm vi áp dụng
        scope_row = tk.Frame(right_card, bg=PALETTE["bg_surface"])
        scope_row.pack(fill="x", pady=(0, 10))
        tk.Label(
            scope_row,
            text="Phạm vi:",
            font=self.fonts["body_bold"],
            fg=PALETTE["text_secondary"],
            bg=PALETTE["bg_surface"],
            width=10,
            anchor="w",
        ).pack(side="left")

        scope_items = (("arrow_only", "Chỉ mũi tên chính"), ("arrow_and_hand", "Mũi tên + Bàn tay"))
        for key, label in scope_items:
            btn = RoundedButton(
                scope_row,
                text=label,
                command=lambda k=key: self.set_scope(k),
                variant="chip",
                font=self.fonts["chip"],
                width=136,
                height=32,
                radius=9,
                pad_x=20,
                parent_bg=PALETTE["bg_surface"],
            )
            btn.pack(side="left", padx=(0, 6))
            self._scope_buttons[key] = btn

        # 3. Lưu lâu dài
        persist_check = tk.Checkbutton(
            right_card,
            text="Giữ con trỏ sau khi khởi động lại Windows",
            variable=self._persist_var,
            font=self.fonts["body"],
            fg=PALETTE["text_secondary"],
            bg=PALETTE["bg_surface"],
            activebackground=PALETTE["bg_surface"],
            activeforeground=PALETTE["text_primary"],
            selectcolor=PALETTE["bg_input"],
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        persist_check.pack(anchor="w", pady=(0, 12))

        # 4. Hàng nút hành động chính
        primary_row = tk.Frame(right_card, bg=PALETTE["bg_surface"])
        primary_row.pack(fill="x", pady=(0, 8))

        self.apply_btn = RoundedButton(
            primary_row,
            text="Áp dụng ngay",
            command=self.apply_selected,
            variant="primary",
            font=self.fonts["button_lg"],
            width=150,
            height=40,
            radius=11,
            pad_x=26,
            parent_bg=PALETTE["bg_surface"],
        )
        self.apply_btn.pack(side="left", padx=(0, 8))

        self.restore_btn = RoundedButton(
            primary_row,
            text="Mặc định Windows",
            command=self.restore_default,
            variant="restore",
            font=self.fonts["button"],
            width=148,
            height=40,
            radius=11,
            pad_x=22,
            parent_bg=PALETTE["bg_surface"],
        )
        self.restore_btn.pack(side="left", padx=(0, 8))

        self.random_btn = RoundedButton(
            primary_row,
            text="Ngẫu nhiên",
            command=self.pick_random,
            variant="sky",
            font=self.fonts["button"],
            width=102,
            height=40,
            radius=11,
            pad_x=20,
            parent_bg=PALETTE["bg_surface"],
        )
        self.random_btn.pack(side="left")

        # 5. Hàng tiện ích xuất/nhập file .cur
        util_row = tk.Frame(right_card, bg=PALETTE["bg_surface"])
        util_row.pack(fill="x", pady=(0, 10))

        self.export_one_btn = RoundedButton(
            util_row,
            text="Xuất file .cur này",
            command=self.export_selected_cursor,
            variant="secondary",
            font=self.fonts["small_bold"],
            width=128,
            height=30,
            radius=8,
            pad_x=18,
            parent_bg=PALETTE["bg_surface"],
        )
        self.export_one_btn.pack(side="left", padx=(0, 6))

        self.export_all_btn = RoundedButton(
            util_row,
            text=f"Xuất cả {len(ANIMALS)} mẫu",
            command=self.export_all_cursors,
            variant="secondary",
            font=self.fonts["small_bold"],
            width=118,
            height=30,
            radius=8,
            pad_x=18,
            parent_bg=PALETTE["bg_surface"],
        )
        self.export_all_btn.pack(side="left", padx=(0, 6))

        self.custom_btn = RoundedButton(
            util_row,
            text="Dùng file .cur ngoài...",
            command=self.apply_custom_file,
            variant="secondary",
            font=self.fonts["small_bold"],
            width=136,
            height=30,
            radius=8,
            pad_x=18,
            parent_bg=PALETTE["bg_surface"],
        )
        self.custom_btn.pack(side="left")

        # 6. Thanh thông báo
        self._feedback_frame = tk.Frame(
            right_card,
            bg=PALETTE["bg_input"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=10,
            pady=7,
        )
        self._feedback_frame.pack(fill="x", side="bottom")

        self._feedback_label = tk.Label(
            self._feedback_frame,
            text="",
            font=self.fonts["small"],
            fg=PALETTE["text_secondary"],
            bg=PALETTE["bg_input"],
            anchor="w",
            justify="left",
            wraplength=420,
        )
        self._feedback_label.pack(fill="x")

    def _bind_shortcuts(self) -> None:
        self.root.bind("<Left>", lambda _e: self._move_selection(-1))
        self.root.bind("<Right>", lambda _e: self._move_selection(1))
        self.root.bind("<Up>", lambda _e: self._move_selection(-5))
        self.root.bind("<Down>", lambda _e: self._move_selection(5))
        self.root.bind("<Return>", lambda _e: self.apply_selected())
        self.root.bind("<space>", lambda _e: self.pick_random())
        self.root.bind("<Key-1>", lambda _e: self.switch_category(CATEGORY_CUTE))
        self.root.bind("<Key-2>", lambda _e: self.switch_category(CATEGORY_MYTHICAL))
        self.root.bind("<Key-r>", lambda _e: self.restore_default())
        self.root.bind("<Key-R>", lambda _e: self.restore_default())

    def switch_category(self, category: str, auto_select: bool = True) -> None:
        if category not in self._gallery_frames:
            return
        self._category = category
        for key, frame in self._gallery_frames.items():
            if key == category:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()

        if auto_select:
            current = get_animal_by_id(self._selected_id)
            if current is None or current.category != category:
                group = get_animals_by_category(category)
                if group:
                    self._selected_id = group[0].id

        self._refresh_all()

    def _move_selection(self, delta: int) -> None:
        group = get_animals_by_category(self._category)
        if not group:
            return
        ids = [animal.id for animal in group]
        try:
            idx = ids.index(self._selected_id)
        except ValueError:
            idx = 0
        # Nhóm huyền thoại chỉ có 1 hàng ngang nên giữ mũi tên trái/phải mượt mà
        if len(ids) <= 5 and abs(delta) == 5:
            step = -1 if delta < 0 else 1
        else:
            step = delta
        next_idx = (idx + step) % len(ids)
        self.select_animal(ids[next_idx])

    def _set_feedback(self, message: str, kind: str = "info") -> None:
        colors = {
            "info": (PALETTE["bg_input"], PALETTE["border"], PALETTE["text_secondary"]),
            "success": (PALETTE["success_bg"], PALETTE["success"], PALETTE["success_fg"]),
            "warning": (PALETTE["warning_bg"], PALETTE["warning"], PALETTE["warning_fg"]),
            "error": ("#450A0A", PALETTE["danger"], "#FCA5A5"),
        }
        bg, border, fg = colors.get(kind, colors["info"])
        self._feedback_frame.configure(bg=bg, highlightbackground=border)
        self._feedback_label.configure(text=message, bg=bg, fg=fg)

    def _refresh_all(self) -> None:
        for animal_id, card in self._cards.items():
            card.set_selected(animal_id == self._selected_id)
            card.set_active(animal_id == self._active_id)

        for key, btn in self._category_buttons.items():
            if key == self._category:
                btn.set_variant("myth_active" if key == CATEGORY_MYTHICAL else "chip_active")
            else:
                btn.set_variant("chip")

        for size, btn in self._size_buttons.items():
            btn.set_variant("chip_active" if size == self._size else "chip")

        for key, btn in self._scope_buttons.items():
            btn.set_variant("chip_sky_active" if key == self._scope else "chip")

        selected = get_animal_by_id(self._selected_id) or ANIMALS[0]
        img = self._images[(selected.id, self._size)]
        self.test_pad.set_cursor(selected.name, selected.description, self._size, img)
        self._update_myth_showcase(selected.id)
        self._render_status_pill()

    def select_animal(self, animal_id: str) -> None:
        animal = get_animal_by_id(animal_id)
        if animal is None:
            return
        self._selected_id = animal_id
        if animal.category != self._category:
            self.switch_category(animal.category, auto_select=False)
        else:
            self._refresh_all()

    def set_size(self, size: int) -> None:
        if size not in SUPPORTED_SIZES:
            return
        self._size = size
        self._refresh_all()

    def set_scope(self, scope: str) -> None:
        if scope not in ("arrow_only", "arrow_and_hand"):
            return
        self._scope = scope
        self._refresh_all()

    def pick_random(self) -> None:
        choices = [a.id for a in ANIMALS if a.id != self._selected_id]
        chosen = random.choice(choices) if choices else ANIMALS[0].id
        self.select_animal(chosen)
        animal = get_animal_by_id(chosen)
        if animal:
            prefix = "✦ " if animal.category == CATEGORY_MYTHICAL else ""
            self._set_feedback(f"Gợi ý hôm nay: {prefix}{animal.name} — {animal.tagline}! Nhấn “Áp dụng ngay” để thử.", kind="info")

    def apply_selected(self, animal_id: str | None = None) -> None:
        target_id = animal_id or self._selected_id
        self._selected_id = target_id
        result = self.manager.apply_animal(
            animal_id=target_id,
            size=self._size,
            scope=self._scope,
            persist=bool(self._persist_var.get()),
        )
        if result.ok:
            self._active_id = target_id
            self._active_custom_name = None
            kind = "warning" if result.simulated else "success"
        else:
            kind = "error"
        self._refresh_all()
        self._set_feedback(result.message, kind=kind)

    def restore_default(self) -> None:
        result = self.manager.restore_default()
        if result.ok:
            self._active_id = None
            self._active_custom_name = None
            kind = "warning" if result.simulated else "success"
        else:
            kind = "error"
        self._refresh_all()
        self._set_feedback(result.message, kind=kind)

    def export_selected_cursor(self) -> None:
        animal = get_animal_by_id(self._selected_id)
        if animal is None:
            return
        default_name = f"{animal.id}_{self._size}.cur"
        dest = filedialog.asksaveasfilename(
            parent=self.root,
            title=f"Xuất file con trỏ {animal.name}",
            defaultextension=".cur",
            initialfile=default_name,
            filetypes=[("Windows Cursor", "*.cur"), ("Tất cả tệp", "*.*")],
        )
        if not dest:
            return
        try:
            saved = self.manager.export_cursor(animal.id, self._size, Path(dest))
            self._set_feedback(f"Đã xuất {animal.name} ra: {saved.name}", kind="success")
        except Exception as exc:  # noqa: BLE001
            self._set_feedback(f"Không thể xuất file .cur: {exc}", kind="error")
            messagebox.showerror("Lỗi xuất file", str(exc), parent=self.root)

    def export_all_cursors(self) -> None:
        count = len(ANIMALS)
        dest_dir = filedialog.askdirectory(
            parent=self.root,
            title=f"Chọn thư mục lưu {count} file .cur ({self._size}px)",
        )
        if not dest_dir:
            return
        try:
            exported = self.manager.export_all_cursors(self._size, Path(dest_dir))
            self._set_feedback(
                f"Đã xuất {len(exported)} file .cur ({self._size}px) vào {Path(dest_dir).name}!",
                kind="success",
            )
        except Exception as exc:  # noqa: BLE001
            self._set_feedback(f"Không thể xuất bộ {count} file .cur: {exc}", kind="error")
            messagebox.showerror("Lỗi xuất file", str(exc), parent=self.root)

    def apply_custom_file(self) -> None:
        selected = filedialog.askopenfilename(
            parent=self.root,
            title="Chọn file con trỏ Windows (.cur)",
            filetypes=[("Windows Cursor", "*.cur"), ("Tất cả tệp", "*.*")],
        )
        if not selected:
            return
        path = Path(selected)
        result = self.manager.apply_cur_file(
            cur_path=path,
            size=self._size,
            scope=self._scope,
            persist=bool(self._persist_var.get()),
            label=path.stem,
            animal_id=None,
        )
        if result.ok:
            self._active_id = None
            self._active_custom_name = path.name
            kind = "warning" if result.simulated else "success"
        else:
            kind = "error"
        self._refresh_all()
        self._set_feedback(result.message, kind=kind)

    def close(self) -> None:
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    def run(self) -> None:
        self.root.mainloop()
