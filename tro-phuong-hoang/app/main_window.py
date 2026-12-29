"""Two-column pastel pink UI for Trỏ chuột phượng hoàng:
- Left column: Title, 2 toggles, 3 clickable image cards (Phượng hoàng 1, Phượng hoàng 2, Rồng),
  pink live preview, Kích thước sliders (default 90px / 180px).
- Right column (Khu vực mở rộng): 15 persistent 48px cursors from vandai1012/Dai with dedicated off button.
- UniKey-style exit: 'X' minimizes to tray; bright 'Thu gọn' button vs muted 'Thoát' button.
"""

from __future__ import annotations

from typing import Any

from PyQt6.QtCore import QPointF, QSize, Qt, QTimer
from PyQt6.QtGui import (
    QAction,
    QActionGroup,
    QCloseEvent,
    QColor,
    QHideEvent,
    QIcon,
    QImage,
    QPainter,
    QPen,
    QPixmap,
    QPolygonF,
    QShowEvent,
)
from PyQt6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSystemTrayIcon,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .config import (
    APP_DISPLAY_NAME,
    APP_ICON_PATH,
    EXTENDED_CURSORS,
    EXTENDED_DEFAULT_SIZE,
    GIRL_MAX_SIZE,
    GIRL_MIN_SIZE,
    GIRL_WEBP_PATH,
    PHOENIX_MAX_SIZE,
    PHOENIX_MIN_SIZE,
    POINTER_PRESETS,
    get_extended_cursor,
    get_extended_paths,
    get_pointer_paths,
    get_pointer_preset,
    get_startup_target,
    load_config,
    save_config,
)
from .overlay import CursorOverlay, WebpLoaderThread
from .win_cursor import (
    apply_extended_live_size,
    apply_extended_persistent_cursor,
    apply_phoenix_cursor,
    cleanup_legacy_cursor_base_size_if_needed,
    is_startup_enabled,
    is_startup_task_enabled,
    refresh_staged_extended_cursor_if_stale,
    restore_extended_cursor_default,
    restore_system_cursors,
    set_startup_enabled,
)

APP_QSS = """
QMainWindow, QWidget#centralWidget {
    background-color: #FFF7FA;
    font-family: "Segoe UI", system-ui, sans-serif;
    color: #3D2337;
}
QFrame#card {
    background-color: #FFFFFF;
    border: 1px solid #F3D9E5;
    border-radius: 16px;
}
QLabel#appTitle {
    font-size: 21px;
    font-weight: 700;
    color: #9D174D;
}
QLabel#sectionTitle {
    font-size: 15px;
    font-weight: 700;
    color: #5B2342;
}
QLabel#subNote {
    font-size: 11px;
    color: #8A6278;
}
QLabel#groupHeader {
    font-size: 12px;
    font-weight: 700;
    color: #9D174D;
    padding-top: 4px;
    padding-bottom: 2px;
}
QLabel#extStatus {
    font-size: 11px;
    font-weight: 600;
    padding: 3px 9px;
    border-radius: 9px;
    background-color: #F3E8EE;
    color: #7D556B;
}
QLabel#extStatus[active="true"] {
    background-color: #DCFCE7;
    color: #166534;
}
QLabel#sliderName {
    font-size: 13px;
    font-weight: 600;
    color: #4B2239;
}
QLabel#sliderVal {
    font-size: 13px;
    font-weight: 700;
    color: #9D174D;
}
QPushButton#toggleBtn {
    background-color: #FFFFFF;
    color: #6B475C;
    border: 1.5px solid #F3C6DA;
    border-radius: 13px;
    padding: 9px 14px;
    font-size: 12.5px;
    font-weight: 700;
}
QPushButton#toggleBtn:hover {
    background-color: #FDF2F8;
    border-color: #EC4899;
}
QPushButton#toggleBtn:checked {
    background-color: #EC4899;
    color: #FFFFFF;
    border-color: #EC4899;
}
QPushButton#toggleBtn:checked:hover {
    background-color: #DB2777;
    border-color: #DB2777;
}
QToolButton#heroCard {
    background-color: #FFFBFD;
    color: #4B2239;
    border: 1.5px solid #F3D2E2;
    border-radius: 13px;
    padding: 8px 6px 10px 6px;
    font-size: 12px;
    font-weight: 700;
}
QToolButton#heroCard:hover {
    background-color: #FDF2F8;
    border-color: #F472B6;
}
QToolButton#heroCard:checked {
    background-color: #FCE7F3;
    border: 2px solid #EC4899;
    color: #831843;
}
QToolButton#extCard {
    background-color: #FFFBFD;
    color: #4B2239;
    border: 1.5px solid #F2DCE6;
    border-radius: 11px;
    padding: 6px 4px 8px 4px;
    font-size: 11px;
    font-weight: 600;
}
QToolButton#extCard:hover {
    background-color: #FDF2F8;
    border-color: #F472B6;
}
QToolButton#extCard:checked {
    background-color: #FCE7F3;
    border: 2px solid #EC4899;
    color: #831843;
    font-weight: 700;
}
QPushButton#extOffBtn {
    background-color: #FDF2F8;
    color: #9D174D;
    border: 1px solid #F472B6;
    border-radius: 10px;
    padding: 5px 12px;
    font-size: 11.5px;
    font-weight: 700;
}
QPushButton#extOffBtn:hover {
    background-color: #FCE7F3;
    border-color: #EC4899;
}
QPushButton#extOffBtn:disabled {
    background-color: #F7F2F4;
    color: #A996A0;
    border-color: #E8DCE2;
}
QScrollArea#extScroll {
    border: none;
    background: transparent;
}
QScrollArea#extScroll > QWidget > QWidget {
    background: transparent;
}
QScrollBar:vertical {
    background: #FDF2F8;
    width: 7px;
    border-radius: 3px;
}
QScrollBar::handle:vertical {
    background: #F472B6;
    border-radius: 3px;
    min-height: 24px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QPushButton#trayPrimaryBtn {
    background-color: #EC4899;
    color: #FFFFFF;
    border: none;
    border-radius: 13px;
    padding: 9px 18px;
    font-size: 13px;
    font-weight: 700;
}
QPushButton#trayPrimaryBtn:hover {
    background-color: #DB2777;
}
QPushButton#quitMutedBtn {
    background-color: #F4EDF0;
    color: #7B606E;
    border: 1px solid #E6D5DD;
    border-radius: 12px;
    padding: 8px 14px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#quitMutedBtn:hover {
    background-color: #EBDCE3;
    color: #5B2342;
}
QFrame#previewStage {
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 1,
        stop: 0 #FFE4EC,
        stop: 1 #FCE7F3
    );
    border: 1px solid #F9A8D4;
    border-radius: 16px;
}
QCheckBox {
    font-size: 13px;
    font-weight: 600;
    color: #4B2239;
    spacing: 8px;
}
QSlider::groove:horizontal {
    height: 7px;
    background: #F3D9E5;
    border-radius: 3px;
}
QSlider::sub-page:horizontal {
    background: #EC4899;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #FFFFFF;
    border: 2px solid #EC4899;
    width: 16px;
    height: 16px;
    margin: -6px 0;
    border-radius: 9px;
}
"""


def _build_chevron_up_icon(size: int = 24) -> QIcon:
    """Draw a crisp white inverted-V ('^') chevron on a transparent background."""
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    pen = QPen(QColor("#FFFFFF"))
    pen.setWidthF(max(2.4, size * 0.13))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)

    cx = size * 0.5
    top_y = size * 0.34
    bot_y = size * 0.66
    half_w = size * 0.28
    poly = QPolygonF([
        QPointF(cx - half_w, bot_y),
        QPointF(cx, top_y),
        QPointF(cx + half_w, bot_y),
    ])
    p.drawPolyline(poly)
    p.end()
    return QIcon(pix)


def _keep_color_icon(pix: QPixmap) -> QIcon:
    """Create a QIcon that keeps true vibrant colors when checked/selected."""
    icon = QIcon()
    for mode in (QIcon.Mode.Normal, QIcon.Mode.Active, QIcon.Mode.Selected):
        icon.addPixmap(pix, mode, QIcon.State.Off)
        icon.addPixmap(pix, mode, QIcon.State.On)
    return icon


class MainWindow(QMainWindow):
    def __init__(
        self,
        allow_system_cursor: bool = True,
        is_autostart: bool = False,
        start_hidden: bool = True,
    ) -> None:
        super().__init__()
        self.setWindowTitle(APP_DISPLAY_NAME)
        self.setFixedWidth(1020)
        self.setMinimumHeight(700)

        self._allow_system_cursor = allow_system_cursor
        self._is_autostart = bool(is_autostart)
        self._phoenix_applied = False
        self._quitting = False
        self._tray_hint_shown = False
        self._pending_tray_tip = False
        self._tray_retry_count = 0

        self._ui_assets_loaded = False
        self._girl_assets_loaded = False
        self._girl_preview_dirty = False
        self._webp_loader: WebpLoaderThread | None = None

        self.cfg: dict[str, Any] = load_config()

        # Clean up any leftover v1.1.1/v1.1.2 CursorBaseSize/Accessibility/cache state,
        # then apply active system cursor immediately before UI build or image decoding
        if self._allow_system_cursor:
            cleanup_legacy_cursor_base_size_if_needed()
            ext_id = self.cfg.get("extended_active_id")
            if ext_id:
                refresh_staged_extended_cursor_if_stale(
                    get_extended_paths(ext_id)["cur"],
                    EXTENDED_DEFAULT_SIZE,
                    reload_registry=not self.cfg["phoenix_enabled"],
                )
            if self.cfg["phoenix_enabled"]:
                self._enable_phoenix_cursor(silent=True)
            elif ext_id:
                apply_extended_live_size(
                    get_extended_paths(ext_id)["cur"], EXTENDED_DEFAULT_SIZE
                )

        self._tray_retry_timer = QTimer(self)
        self._tray_retry_timer.setInterval(1500)
        self._tray_retry_timer.timeout.connect(self._ensure_tray_visible)

        self._startup_sync_timer = QTimer(self)
        self._startup_sync_timer.setSingleShot(True)
        self._startup_sync_timer.setInterval(2000)
        self._startup_sync_timer.timeout.connect(self._sync_startup_registration)

        self._boot_reapply_timers: list[QTimer] = []

        # Lazy pointer/extended preview caches (loaded on first window show)
        self._pointer_masters: dict[str, QPixmap] = {}
        self._extended_previews: dict[str, QPixmap] = {}

        # Girl preview animation state
        self._girl_qimages: list[QImage] = []
        self._girl_durations: list[int] = [62]
        self._girl_preview_pixmaps: list[QPixmap] = []
        self._preview_idx = 0
        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.timeout.connect(self._advance_preview)

        # Debounce sliders for silky dragging
        self._phoenix_debounce = QTimer(self)
        self._phoenix_debounce.setSingleShot(True)
        self._phoenix_debounce.setInterval(80)
        self._phoenix_debounce.timeout.connect(self._apply_phoenix_size_live)

        self._girl_debounce = QTimer(self)
        self._girl_debounce.setSingleShot(True)
        self._girl_debounce.setInterval(80)
        self._girl_debounce.timeout.connect(self._apply_girl_size_live)

        # Girl overlay window
        self.overlay = CursorOverlay()
        self.overlay.set_height_px(self.cfg["girl_size"])
        self._update_overlay_offset()

        self._build_ui()
        self.setStyleSheet(APP_QSS)
        self._refresh_active_icon()
        self._setup_tray()
        self._sync_ui_from_config()

        if not start_hidden:
            self._ensure_ui_assets_loaded()
        if self.cfg["girl_enabled"] or not start_hidden:
            self._start_girl_loader()

        # Defer startup registration sync so schtasks.exe never slows boot
        if self._allow_system_cursor:
            self._startup_sync_timer.start()

        if self._is_autostart and self._allow_system_cursor:
            self._schedule_autostart_reapply()

    def _build_ui(self) -> None:
        central = QWidget()
        central.setObjectName("centralWidget")
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(12)

        # Main 2-column area: Left = hero controls | Right = Khu vực mở rộng (15 cursors)
        columns = QHBoxLayout()
        columns.setSpacing(14)

        # === LEFT COLUMN ===
        left_col = QVBoxLayout()
        left_col.setSpacing(12)

        # Header card: title + 2 toggle buttons + 3 clickable hero image cards
        header = QFrame()
        header.setObjectName("card")
        hl = QVBoxLayout(header)
        hl.setContentsMargins(18, 14, 18, 14)
        hl.setSpacing(10)

        title = QLabel(APP_DISPLAY_NAME)
        title.setObjectName("appTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hl.addWidget(title)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        self.phoenix_btn = QPushButton("Tắt trỏ chuột phượng hoàng")
        self.phoenix_btn.setObjectName("toggleBtn")
        self.phoenix_btn.setCheckable(True)
        self.phoenix_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.phoenix_btn.clicked.connect(self._on_phoenix_toggled)
        btn_row.addWidget(self.phoenix_btn, 1)

        self.girl_btn = QPushButton("Tắt cô gái dễ thương")
        self.girl_btn.setObjectName("toggleBtn")
        self.girl_btn.setCheckable(True)
        self.girl_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.girl_btn.clicked.connect(self._on_girl_toggled)
        btn_row.addWidget(self.girl_btn, 1)

        hl.addLayout(btn_row)

        # 3 clickable image cards: Phượng hoàng 1 | Phượng hoàng 2 | Rồng
        pick_row = QHBoxLayout()
        pick_row.setSpacing(10)
        self.pointer_group = QButtonGroup(self)
        self.pointer_group.setExclusive(True)
        self.pointer_cards: dict[str, QToolButton] = {}
        for preset in POINTER_PRESETS:
            slug = preset["slug"]
            card = QToolButton()
            card.setObjectName("heroCard")
            card.setText(preset["name"])
            card.setCheckable(True)
            card.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            card.setIconSize(QSize(74, 48))
            card.setFixedHeight(98)
            card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            card.setCursor(Qt.CursorShape.PointingHandCursor)
            card.clicked.connect(lambda checked, s=slug: self.select_pointer(s))
            self.pointer_group.addButton(card)
            self.pointer_cards[slug] = card
            pick_row.addWidget(card, 1)

        hl.addLayout(pick_row)
        left_col.addWidget(header)

        # Pink pastel live preview stage
        self.preview_stage = QFrame()
        self.preview_stage.setObjectName("previewStage")
        self.preview_stage.setFixedHeight(225)
        pl = QHBoxLayout(self.preview_stage)
        pl.setContentsMargins(20, 12, 20, 12)
        pl.setSpacing(24)
        pl.addStretch(1)

        self.phoenix_preview_lbl = QLabel()
        self.phoenix_preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pl.addWidget(self.phoenix_preview_lbl, 0, Qt.AlignmentFlag.AlignCenter)

        self.girl_preview_lbl = QLabel()
        self.girl_preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pl.addWidget(self.girl_preview_lbl, 0, Qt.AlignmentFlag.AlignCenter)

        pl.addStretch(1)
        left_col.addWidget(self.preview_stage)

        # Size card titled "Kích thước"
        size_card = QFrame()
        size_card.setObjectName("card")
        sl = QVBoxLayout(size_card)
        sl.setContentsMargins(18, 12, 18, 14)
        sl.setSpacing(10)

        size_title = QLabel("Kích thước")
        size_title.setObjectName("sectionTitle")
        sl.addWidget(size_title)

        p_row = QHBoxLayout()
        p_row.setSpacing(10)
        self.phoenix_name_lbl = QLabel("Phượng hoàng")
        self.phoenix_name_lbl.setObjectName("sliderName")
        self.phoenix_name_lbl.setFixedWidth(102)
        p_row.addWidget(self.phoenix_name_lbl)

        self.phoenix_slider = QSlider(Qt.Orientation.Horizontal)
        self.phoenix_slider.setRange(PHOENIX_MIN_SIZE, PHOENIX_MAX_SIZE)
        self.phoenix_slider.setSingleStep(4)
        self.phoenix_slider.valueChanged.connect(self._on_phoenix_size_changed)
        p_row.addWidget(self.phoenix_slider, 1)

        self.phoenix_val = QLabel("90 px")
        self.phoenix_val.setObjectName("sliderVal")
        self.phoenix_val.setFixedWidth(56)
        self.phoenix_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        p_row.addWidget(self.phoenix_val)
        sl.addLayout(p_row)

        g_row = QHBoxLayout()
        g_row.setSpacing(10)
        g_name = QLabel("Ms Yuki")
        g_name.setObjectName("sliderName")
        g_name.setFixedWidth(102)
        g_row.addWidget(g_name)

        self.girl_slider = QSlider(Qt.Orientation.Horizontal)
        self.girl_slider.setRange(GIRL_MIN_SIZE, GIRL_MAX_SIZE)
        self.girl_slider.setSingleStep(4)
        self.girl_slider.valueChanged.connect(self._on_girl_size_changed)
        g_row.addWidget(self.girl_slider, 1)

        self.girl_val = QLabel("180 px")
        self.girl_val.setObjectName("sliderVal")
        self.girl_val.setFixedWidth(56)
        self.girl_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        g_row.addWidget(self.girl_val)
        sl.addLayout(g_row)

        left_col.addWidget(size_card)
        columns.addLayout(left_col, 11)

        # === RIGHT COLUMN: Khu vực mở rộng (15 persistent 48px cursors) ===
        ext_card = QFrame()
        ext_card.setObjectName("card")
        ext_card.setFixedWidth(410)
        el = QVBoxLayout(ext_card)
        el.setContentsMargins(14, 14, 14, 12)
        el.setSpacing(8)

        ext_hdr = QHBoxLayout()
        ext_title = QLabel("Khu vực mở rộng")
        ext_title.setObjectName("sectionTitle")
        ext_hdr.addWidget(ext_title, 1)

        self.ext_off_btn = QPushButton("Tắt trỏ mở rộng")
        self.ext_off_btn.setObjectName("extOffBtn")
        self.ext_off_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ext_off_btn.clicked.connect(self.disable_extended_cursor)
        ext_hdr.addWidget(self.ext_off_btn)
        el.addLayout(ext_hdr)

        sub_row = QHBoxLayout()
        ext_note = QLabel("15 mẫu · 48 px · Giữ nguyên kể cả khi tắt phần mềm")
        ext_note.setObjectName("subNote")
        sub_row.addWidget(ext_note, 1)
        el.addLayout(sub_row)

        self.ext_status_lbl = QLabel("Đang tắt")
        self.ext_status_lbl.setObjectName("extStatus")
        self.ext_status_lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        el.addWidget(self.ext_status_lbl)

        # Scrollable 3-column grid for 15 extended cursors
        scroll = QScrollArea()
        scroll.setObjectName("extScroll")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        grid_host = QWidget()
        gv = QVBoxLayout(grid_host)
        gv.setContentsMargins(2, 2, 6, 4)
        gv.setSpacing(6)

        self.ext_cards: dict[str, QToolButton] = {}
        self.ext_group = QButtonGroup(self)
        self.ext_group.setExclusive(False)

        for cat_key, cat_title in (("cute", "Thú cưng (10)"), ("mythical", "✦ Huyền thoại (5)")):
            hdr = QLabel(cat_title)
            hdr.setObjectName("groupHeader")
            gv.addWidget(hdr)

            grid = QGridLayout()
            grid.setSpacing(7)
            items = [x for x in EXTENDED_CURSORS if x["category"] == cat_key]
            for idx, item in enumerate(items):
                cid = item["id"]
                btn = QToolButton()
                btn.setObjectName("extCard")
                btn.setText(item["name"])
                btn.setCheckable(True)
                btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
                btn.setIconSize(QSize(42, 42))
                btn.setFixedHeight(80)
                btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.clicked.connect(lambda checked, c=cid: self.select_extended_cursor(c))
                self.ext_group.addButton(btn)
                self.ext_cards[cid] = btn
                grid.addWidget(btn, idx // 3, idx % 3)
            gv.addLayout(grid)

        gv.addStretch(1)
        scroll.setWidget(grid_host)
        el.addWidget(scroll, 1)

        columns.addWidget(ext_card)
        root.addLayout(columns, 1)

        # === BOTTOM BAR (UniKey-style: bright 'Thu gọn' vs muted 'Thoát') ===
        bottom = QHBoxLayout()
        bottom.setContentsMargins(4, 2, 4, 0)
        bottom.setSpacing(10)

        self.startup_chk = QCheckBox("Tự chạy khi mở máy tính")
        self.startup_chk.toggled.connect(self._on_startup_toggled)
        bottom.addWidget(self.startup_chk)

        bottom.addStretch(1)

        self.tray_btn = QPushButton("  Thu gọn xuống góc phải màn hình")
        self.tray_btn.setObjectName("trayPrimaryBtn")
        self.tray_btn.setIcon(_build_chevron_up_icon(22))
        self.tray_btn.setIconSize(QSize(20, 20))
        self.tray_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.tray_btn.clicked.connect(lambda: self.hide_to_tray(show_tip=True))
        bottom.addWidget(self.tray_btn)

        self.quit_btn = QPushButton("Thoát")
        self.quit_btn.setObjectName("quitMutedBtn")
        self.quit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.quit_btn.clicked.connect(self.quit_app)
        bottom.addWidget(self.quit_btn)

        root.addLayout(bottom)

    def _ensure_ui_assets_loaded(self) -> None:
        if self._ui_assets_loaded:
            return
        self._ui_assets_loaded = True
        for preset in POINTER_PRESETS:
            slug = preset["slug"]
            paths = get_pointer_paths(slug)
            if paths["master"].is_file():
                master = QPixmap(str(paths["master"]))
                self._pointer_masters[slug] = master
                card = self.pointer_cards.get(slug)
                if card is not None and not master.isNull():
                    card.setIcon(
                        _keep_color_icon(
                            master.scaled(
                                74,
                                48,
                                Qt.AspectRatioMode.KeepAspectRatio,
                                Qt.TransformationMode.SmoothTransformation,
                            )
                        )
                    )

        for item in EXTENDED_CURSORS:
            cid = item["id"]
            paths = get_extended_paths(cid)
            if paths["preview"].is_file():
                prev = QPixmap(str(paths["preview"]))
                self._extended_previews[cid] = prev
                btn = self.ext_cards.get(cid)
                if btn is not None and not prev.isNull():
                    btn.setIcon(
                        _keep_color_icon(
                            prev.scaled(
                                44,
                                44,
                                Qt.AspectRatioMode.KeepAspectRatio,
                                Qt.TransformationMode.SmoothTransformation,
                            )
                        )
                    )

        self._update_pointer_preview()

    def _start_girl_loader(self) -> None:
        if self._girl_assets_loaded or self._webp_loader is not None or not GIRL_WEBP_PATH.is_file():
            return
        dpr = max(1.0, float(self.overlay.devicePixelRatioF()))
        phys_h = max(1, int(round(int(self.cfg["girl_size"]) * dpr)))
        loader = WebpLoaderThread(GIRL_WEBP_PATH, phys_h, self)
        loader.loaded.connect(self._on_girl_loaded)
        loader.finished.connect(self._on_girl_loader_finished)
        self._webp_loader = loader
        loader.start()

    def _on_girl_loaded(
        self,
        qimages: list[QImage],
        durations: list[int],
        scaled_qimages: list[QImage],
        scaled_phys_h: int,
    ) -> None:
        if self._quitting:
            return
        self._girl_qimages = qimages
        self._girl_durations = durations or [62]
        self._girl_assets_loaded = True
        self._girl_preview_dirty = True
        self.overlay.set_frames(
            qimages,
            self._girl_durations,
            pre_scaled=scaled_qimages,
            pre_scaled_phys_h=scaled_phys_h,
        )
        if self.cfg["girl_enabled"]:
            self.overlay.start()
        if self.isVisible():
            self._ensure_girl_preview_ready()

    def _on_girl_loader_finished(self) -> None:
        self._webp_loader = None

    def _ensure_girl_preview_ready(self) -> None:
        if not self.isVisible():
            return
        if self._girl_preview_dirty and self._girl_qimages:
            self._rebuild_girl_preview()
            self._girl_preview_dirty = False
        if (
            self.cfg["girl_enabled"]
            and self._girl_preview_pixmaps
            and not self._preview_timer.isActive()
        ):
            self._advance_preview(initial=True)

    def _refresh_active_icon(self) -> None:
        paths = get_pointer_paths(self.cfg["selected_pointer"])
        icon_path = paths["icon"] if paths["icon"].is_file() else APP_ICON_PATH
        if icon_path.is_file():
            icon = QIcon(str(icon_path))
            self.setWindowIcon(icon)
            if hasattr(self, "tray_icon"):
                self.tray_icon.setIcon(icon)

    def _setup_tray(self) -> None:
        self.tray_icon = QSystemTrayIcon(self)
        self._refresh_active_icon()
        self.tray_icon.setToolTip(APP_DISPLAY_NAME)

        menu = QMenu()
        open_act = QAction("Mở bảng điều khiển", self)
        open_act.triggered.connect(self._restore_window)
        menu.addAction(open_act)

        menu.addSeparator()

        self.tray_phoenix_act = QAction("Bật trỏ chuột phượng hoàng", self)
        self.tray_phoenix_act.setCheckable(True)
        self.tray_phoenix_act.triggered.connect(self._on_tray_phoenix_clicked)
        menu.addAction(self.tray_phoenix_act)

        self.tray_girl_act = QAction("Bật cô gái dễ thương", self)
        self.tray_girl_act.setCheckable(True)
        self.tray_girl_act.triggered.connect(self._on_tray_girl_clicked)
        menu.addAction(self.tray_girl_act)

        menu.addSeparator()

        ptr_group = QActionGroup(self)
        ptr_group.setExclusive(True)
        self.tray_pointer_actions: dict[str, QAction] = {}
        for preset in POINTER_PRESETS:
            slug = preset["slug"]
            act = QAction(preset["name"], self)
            act.setCheckable(True)
            act.triggered.connect(lambda checked, s=slug: self.select_pointer(s))
            ptr_group.addAction(act)
            menu.addAction(act)
            self.tray_pointer_actions[slug] = act

        menu.addSeparator()

        ext_off_act = QAction("Tắt trỏ mở rộng", self)
        ext_off_act.triggered.connect(self.disable_extended_cursor)
        menu.addAction(ext_off_act)

        menu.addSeparator()

        quit_act = QAction("Thoát", self)
        quit_act.triggered.connect(self.quit_app)
        menu.addAction(quit_act)

        self.tray_icon.setContextMenu(menu)
        self.tray_icon.activated.connect(self._on_tray_activated)
        self._ensure_tray_visible()

    def _show_tray_tip(self) -> None:
        if self._tray_hint_shown:
            return
        self._tray_hint_shown = True
        self.tray_icon.showMessage(
            APP_DISPLAY_NAME,
            "Đang chạy ở góc dưới phải (^) — nhấp biểu tượng để mở bảng điều chỉnh nhé!",
            QSystemTrayIcon.MessageIcon.Information,
            2600,
        )

    def _ensure_tray_visible(self) -> None:
        if self._quitting:
            self._tray_retry_timer.stop()
            return
        if QSystemTrayIcon.isSystemTrayAvailable():
            if not self.tray_icon.isVisible():
                self.tray_icon.show()
            if self.tray_icon.isVisible():
                self._tray_retry_timer.stop()
                self._tray_retry_count = 0
                if self._pending_tray_tip:
                    self._pending_tray_tip = False
                    self._show_tray_tip()
                return

        self._tray_retry_count += 1
        if self._tray_retry_count <= 40:
            if not self._tray_retry_timer.isActive():
                self._tray_retry_timer.start()
        else:
            self._tray_retry_timer.stop()
            if not self.isVisible():
                self._restore_window()

    def _update_overlay_offset(self) -> None:
        if self.cfg["phoenix_enabled"]:
            self.overlay.set_phoenix_offset(True, int(self.cfg["phoenix_size"]))
        else:
            self.overlay.set_phoenix_offset(False, EXTENDED_DEFAULT_SIZE)

    def _update_phoenix_btn_text(self, enabled: bool) -> None:
        text = "Tắt trỏ chuột phượng hoàng" if enabled else "Bật trỏ chuột phượng hoàng"
        self.phoenix_btn.setText(text)
        if hasattr(self, "tray_phoenix_act"):
            self.tray_phoenix_act.setText(text)
            self.tray_phoenix_act.setChecked(bool(enabled))

    def _update_girl_btn_text(self, enabled: bool) -> None:
        text = "Tắt cô gái dễ thương" if enabled else "Bật cô gái dễ thương"
        self.girl_btn.setText(text)
        if hasattr(self, "tray_girl_act"):
            self.tray_girl_act.setText(text)
            self.tray_girl_act.setChecked(bool(enabled))

    def _sync_ui_from_config(self) -> None:
        p_on = bool(self.cfg["phoenix_enabled"])
        g_on = bool(self.cfg["girl_enabled"])
        sel = str(self.cfg["selected_pointer"])
        ext_id = self.cfg.get("extended_active_id")

        self.phoenix_btn.blockSignals(True)
        self.phoenix_btn.setChecked(p_on)
        self.phoenix_btn.blockSignals(False)
        self._update_phoenix_btn_text(p_on)

        self.girl_btn.blockSignals(True)
        self.girl_btn.setChecked(g_on)
        self.girl_btn.blockSignals(False)
        self._update_girl_btn_text(g_on)

        for slug, card in self.pointer_cards.items():
            card.blockSignals(True)
            card.setChecked(slug == sel)
            card.blockSignals(False)
        for slug, act in self.tray_pointer_actions.items():
            act.setChecked(slug == sel)

        for cid, card in self.ext_cards.items():
            card.blockSignals(True)
            card.setChecked(cid == ext_id)
            card.blockSignals(False)

        self._refresh_ext_status()

        preset = get_pointer_preset(sel)
        self.phoenix_name_lbl.setText(preset["slider_label"])

        self.phoenix_slider.blockSignals(True)
        self.phoenix_slider.setValue(int(self.cfg["phoenix_size"]))
        self.phoenix_slider.blockSignals(False)
        self.phoenix_val.setText(f"{self.cfg['phoenix_size']} px")

        self.girl_slider.blockSignals(True)
        self.girl_slider.setValue(int(self.cfg["girl_size"]))
        self.girl_slider.blockSignals(False)
        self.girl_val.setText(f"{self.cfg['girl_size']} px")

        self.startup_chk.blockSignals(True)
        self.startup_chk.setChecked(bool(self.cfg["auto_startup"]))
        self.startup_chk.blockSignals(False)

        self._update_pointer_preview()
        self._rebuild_girl_preview()

    def _refresh_ext_status(self) -> None:
        ext_info = get_extended_cursor(self.cfg.get("extended_active_id"))
        if ext_info is not None:
            self.ext_status_lbl.setText(f"Đang dùng: {ext_info['name']} ({EXTENDED_DEFAULT_SIZE} px)")
            self.ext_status_lbl.setProperty("active", True)
            self.ext_off_btn.setEnabled(True)
        else:
            self.ext_status_lbl.setText("Đang tắt")
            self.ext_status_lbl.setProperty("active", False)
            self.ext_off_btn.setEnabled(False)
        self.ext_status_lbl.style().unpolish(self.ext_status_lbl)
        self.ext_status_lbl.style().polish(self.ext_status_lbl)

    def select_pointer(self, slug: str) -> None:
        """Select one of the 3 hero pointers (Phượng hoàng 1, Phượng hoàng 2, Rồng)."""
        preset = get_pointer_preset(slug)
        sel = preset["slug"]
        self.cfg["selected_pointer"] = sel
        self.cfg["phoenix_enabled"] = True
        save_config(self.cfg)

        self.phoenix_btn.blockSignals(True)
        self.phoenix_btn.setChecked(True)
        self.phoenix_btn.blockSignals(False)
        self._update_phoenix_btn_text(True)

        for s, card in self.pointer_cards.items():
            card.blockSignals(True)
            card.setChecked(s == sel)
            card.blockSignals(False)
        for s, act in self.tray_pointer_actions.items():
            act.setChecked(s == sel)

        self.phoenix_name_lbl.setText(preset["slider_label"])
        self._refresh_active_icon()
        self._update_overlay_offset()
        self._update_pointer_preview()
        self._enable_phoenix_cursor(silent=False)

    def select_extended_cursor(self, cursor_id: str) -> None:
        """Apply one of the 15 extended 48px cursors persistently into Windows Registry."""
        info = get_extended_cursor(cursor_id)
        if info is None:
            return
        cur_path = get_extended_paths(cursor_id)["cur"]
        if self._allow_system_cursor:
            ok, msg = apply_extended_persistent_cursor(cur_path, EXTENDED_DEFAULT_SIZE)
            if not ok:
                QMessageBox.warning(self, "Chưa áp dụng được", msg)
                self._sync_ui_from_config()
                return

        self.cfg["extended_active_id"] = cursor_id
        # Turn off temporary hero overlay cursor so the extended 48px cursor shows cleanly
        self.cfg["phoenix_enabled"] = False
        self._phoenix_applied = False
        save_config(self.cfg)

        self.phoenix_btn.blockSignals(True)
        self.phoenix_btn.setChecked(False)
        self.phoenix_btn.blockSignals(False)
        self._update_phoenix_btn_text(False)

        for cid, card in self.ext_cards.items():
            card.blockSignals(True)
            card.setChecked(cid == cursor_id)
            card.blockSignals(False)

        self._refresh_ext_status()
        self._update_overlay_offset()
        self._update_pointer_preview()

    def disable_extended_cursor(self) -> None:
        """Dedicated button turning off the persistent 48px extended cursor and restoring default."""
        if self._allow_system_cursor:
            ok, msg = restore_extended_cursor_default()
            if not ok:
                QMessageBox.warning(self, "Lỗi", msg)
                return

        self.cfg["extended_active_id"] = None
        save_config(self.cfg)

        for card in self.ext_cards.values():
            card.blockSignals(True)
            card.setChecked(False)
            card.blockSignals(False)

        self._refresh_ext_status()
        self._update_overlay_offset()
        self._update_pointer_preview()

        # Re-apply hero cursor immediately if its toggle happens to still be ON
        if self.cfg["phoenix_enabled"]:
            self._enable_phoenix_cursor(silent=True)

    def _update_pointer_preview(self) -> None:
        if not self._ui_assets_loaded:
            return
        dpr = max(1.0, float(self.devicePixelRatioF()))
        if self.cfg["phoenix_enabled"]:
            master = self._pointer_masters.get(self.cfg["selected_pointer"])
            if master is None or master.isNull():
                self.phoenix_preview_lbl.setVisible(False)
                return
            self.phoenix_preview_lbl.setVisible(True)
            p_sz = int(self.cfg["phoenix_size"])
            target_w = int(round(54 + (p_sz - PHOENIX_MIN_SIZE) * (185 - 54) / (PHOENIX_MAX_SIZE - PHOENIX_MIN_SIZE)))
            scaled = master.scaledToWidth(int(round(target_w * dpr)), Qt.TransformationMode.SmoothTransformation)
            scaled.setDevicePixelRatio(dpr)
            self.phoenix_preview_lbl.setPixmap(scaled)
        elif self.cfg.get("extended_active_id"):
            prev = self._extended_previews.get(self.cfg["extended_active_id"])
            if prev is None or prev.isNull():
                self.phoenix_preview_lbl.setVisible(False)
                return
            self.phoenix_preview_lbl.setVisible(True)
            scaled = prev.scaledToHeight(int(round(92 * dpr)), Qt.TransformationMode.SmoothTransformation)
            scaled.setDevicePixelRatio(dpr)
            self.phoenix_preview_lbl.setPixmap(scaled)
        else:
            self.phoenix_preview_lbl.setVisible(False)

    def _rebuild_girl_preview(self) -> None:
        self.girl_preview_lbl.setVisible(bool(self.cfg["girl_enabled"]))
        if not self._girl_qimages:
            self._girl_preview_pixmaps = []
            return
        if not self.isVisible():
            self._girl_preview_dirty = True
            return
        g_sz = int(self.cfg["girl_size"])
        dpr = max(1.0, float(self.devicePixelRatioF()))
        target_h = int(round(58 + (g_sz - GIRL_MIN_SIZE) * (192 - 58) / (GIRL_MAX_SIZE - GIRL_MIN_SIZE)))
        phys_h = max(1, int(round(target_h * dpr)))
        pixmaps: list[QPixmap] = []
        for img in self._girl_qimages:
            pix = QPixmap.fromImage(img.scaledToHeight(phys_h, Qt.TransformationMode.SmoothTransformation))
            pix.setDevicePixelRatio(dpr)
            pixmaps.append(pix)
        self._girl_preview_pixmaps = pixmaps
        self._girl_preview_dirty = False
        if self._girl_preview_pixmaps:
            self.girl_preview_lbl.setPixmap(
                self._girl_preview_pixmaps[self._preview_idx % len(self._girl_preview_pixmaps)]
            )

    def _advance_preview(self, initial: bool = False) -> None:
        if not self.isVisible() or not self._girl_preview_pixmaps or not self.cfg["girl_enabled"]:
            self._preview_timer.stop()
            return
        if not initial:
            self._preview_idx = (self._preview_idx + 1) % len(self._girl_preview_pixmaps)
        self.girl_preview_lbl.setPixmap(self._girl_preview_pixmaps[self._preview_idx])
        if len(self._girl_preview_pixmaps) > 1:
            base_ms = self._girl_durations[self._preview_idx % len(self._girl_durations)]
            self._preview_timer.start(max(16, int(base_ms)))

    def _enable_phoenix_cursor(self, silent: bool = False) -> None:
        if not self._allow_system_cursor:
            self._phoenix_applied = True
            return
        cur_path = get_pointer_paths(self.cfg["selected_pointer"])["cur"]
        ok, msg = apply_phoenix_cursor(cur_path, int(self.cfg["phoenix_size"]))
        self._phoenix_applied = ok
        if not ok and not silent:
            QMessageBox.warning(self, "Chưa áp dụng được", msg)

    def _on_phoenix_toggled(self, checked: bool) -> None:
        self.cfg["phoenix_enabled"] = bool(checked)
        save_config(self.cfg)
        self._update_phoenix_btn_text(bool(checked))
        self._update_overlay_offset()
        self._update_pointer_preview()

        if checked:
            self._enable_phoenix_cursor(silent=False)
        else:
            if self._allow_system_cursor:
                # Reloads from Registry, then re-enforces exact 48px if an extended cursor is active
                restore_system_cursors()
                ext_id = self.cfg.get("extended_active_id")
                if ext_id:
                    apply_extended_live_size(get_extended_paths(ext_id)["cur"], EXTENDED_DEFAULT_SIZE)
            self._phoenix_applied = False

    def _on_girl_toggled(self, checked: bool) -> None:
        self.cfg["girl_enabled"] = bool(checked)
        save_config(self.cfg)
        self._update_girl_btn_text(bool(checked))
        self.girl_preview_lbl.setVisible(bool(checked))
        if checked:
            self._start_girl_loader()
            self._update_overlay_offset()
            self.overlay.start()
            if self.isVisible():
                self._ensure_girl_preview_ready()
        else:
            self.overlay.stop()
            self._preview_timer.stop()

    def _on_tray_phoenix_clicked(self, checked: bool) -> None:
        self.phoenix_btn.setChecked(checked)
        self._on_phoenix_toggled(checked)

    def _on_tray_girl_clicked(self, checked: bool) -> None:
        self.girl_btn.setChecked(checked)
        self._on_girl_toggled(checked)

    def _on_phoenix_size_changed(self, value: int) -> None:
        self.cfg["phoenix_size"] = int(value)
        self.phoenix_val.setText(f"{value} px")
        self._update_pointer_preview()
        self._update_overlay_offset()
        self._phoenix_debounce.start()
        save_config(self.cfg)

    def _apply_phoenix_size_live(self) -> None:
        if self.cfg["phoenix_enabled"]:
            self._enable_phoenix_cursor(silent=True)

    def _on_girl_size_changed(self, value: int) -> None:
        self.cfg["girl_size"] = int(value)
        self.girl_val.setText(f"{value} px")
        self._girl_debounce.start()
        save_config(self.cfg)

    def _apply_girl_size_live(self) -> None:
        self.overlay.set_height_px(int(self.cfg["girl_size"]))
        self._girl_preview_dirty = True
        if self.isVisible():
            self._ensure_girl_preview_ready()

    def _set_startup_checkbox(self, checked: bool) -> None:
        self.startup_chk.blockSignals(True)
        self.startup_chk.setChecked(bool(checked))
        self.startup_chk.blockSignals(False)

    def _sync_startup_registration(self) -> None:
        if self._quitting:
            return
        target = get_startup_target()
        if self.cfg["auto_startup"]:
            if not is_startup_enabled(target) or not is_startup_task_enabled(target):
                ok, _msg = set_startup_enabled(True, target)
                if not ok and not is_startup_enabled(target):
                    actual = is_startup_enabled(target)
                    self.cfg["auto_startup"] = actual
                    save_config(self.cfg)
                    self._set_startup_checkbox(actual)
        elif is_startup_enabled() or is_startup_task_enabled():
            ok, _msg = set_startup_enabled(False, target)
            if not ok:
                actual = is_startup_enabled()
                self.cfg["auto_startup"] = actual
                save_config(self.cfg)
                self._set_startup_checkbox(actual)

    def _schedule_autostart_reapply(self) -> None:
        for delay_ms in (2500, 7000):
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.setInterval(delay_ms)
            timer.timeout.connect(self._reapply_after_boot)
            self._boot_reapply_timers.append(timer)
            timer.start()

    def _reapply_after_boot(self) -> None:
        if self._quitting or not self._allow_system_cursor:
            return
        if self.cfg["phoenix_enabled"]:
            self._enable_phoenix_cursor(silent=True)
        else:
            ext_id = self.cfg.get("extended_active_id")
            if ext_id:
                apply_extended_live_size(get_extended_paths(ext_id)["cur"], EXTENDED_DEFAULT_SIZE)
        if self.cfg["girl_enabled"]:
            self.overlay.start()
        self._ensure_tray_visible()

    def _on_startup_toggled(self, checked: bool) -> None:
        desired = bool(checked)
        if not self._allow_system_cursor:
            self.cfg["auto_startup"] = desired
            save_config(self.cfg)
            return
        target = get_startup_target()
        ok, msg = set_startup_enabled(desired, target)
        if ok:
            self.cfg["auto_startup"] = desired
            save_config(self.cfg)
        else:
            QMessageBox.warning(self, "Cảnh báo", msg)
            actual = is_startup_enabled(target)
            self.cfg["auto_startup"] = actual
            save_config(self.cfg)
            self._set_startup_checkbox(actual)

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.DoubleClick,
            QSystemTrayIcon.ActivationReason.Trigger,
        ):
            self._restore_window()

    def _restore_window(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802
        super().showEvent(event)
        self._ensure_ui_assets_loaded()
        self._start_girl_loader()
        self._ensure_girl_preview_ready()

    def hideEvent(self, event: QHideEvent) -> None:  # noqa: N802
        self._preview_timer.stop()
        super().hideEvent(event)

    def hide_to_tray(self, show_tip: bool = True) -> None:
        self.hide()
        if show_tip and not self._tray_hint_shown:
            if QSystemTrayIcon.isSystemTrayAvailable() and self.tray_icon.isVisible():
                self._show_tray_tip()
            else:
                self._pending_tray_tip = True
                self._ensure_tray_visible()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        """UniKey-style close: clicking 'X' hides to bottom-right tray instead of quitting."""
        if self._quitting:
            event.accept()
            return
        event.ignore()
        self.hide_to_tray(show_tip=True)

    def quit_app(self) -> None:
        """Fully exit the app. Temporary hero cursor reverts; persistent extended cursor stays."""
        if self._quitting:
            return
        self._quitting = True
        self._tray_retry_timer.stop()
        self._startup_sync_timer.stop()
        for timer in self._boot_reapply_timers:
            timer.stop()
        self._preview_timer.stop()
        self._phoenix_debounce.stop()
        self._girl_debounce.stop()
        if self._webp_loader is not None and self._webp_loader.isRunning():
            self._webp_loader.requestInterruption()
            self._webp_loader.wait(3000)
        self.overlay.stop()
        self.overlay.close()
        self.overlay.deleteLater()
        if self._allow_system_cursor and (self._phoenix_applied or self.cfg["phoenix_enabled"]):
            # Reloads from Registry, then re-enforces exact 48px if an extended cursor is active
            restore_system_cursors()
            ext_id = self.cfg.get("extended_active_id")
            if ext_id:
                apply_extended_live_size(get_extended_paths(ext_id)["cur"], EXTENDED_DEFAULT_SIZE)
            self._phoenix_applied = False
        save_config(self.cfg)
        self.tray_icon.hide()
        self.close()
        app = QApplication.instance()
        if app is not None:
            app.quit()
