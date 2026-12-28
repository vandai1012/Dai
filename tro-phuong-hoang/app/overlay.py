"""High-DPI transparent click-through animated girl overlay window."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PIL import Image, ImageSequence
from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QCursor, QImage, QPainter, QPixmap
from PyQt6.QtWidgets import QWidget

from .config import GIRL_MAX_SIZE, GIRL_MIN_SIZE
from .win_cursor import apply_window_click_through


def load_webp_frames(
    webp_path: Path,
    should_abort: Callable[[], bool] | None = None,
) -> tuple[list[QImage], list[int]]:
    """Decode an animated WebP/GIF file into owned QImage frames and durations (ms)."""
    frames: list[QImage] = []
    durations: list[int] = []
    with Image.open(webp_path) as img:
        default_dur = int(img.info.get("duration") or 65)
        for frame in ImageSequence.Iterator(img):
            if should_abort is not None and should_abort():
                return [], []
            rgba = frame.convert("RGBA")
            w, h = rgba.size
            raw = rgba.tobytes("raw", "RGBA")
            qimg = QImage(raw, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
            frames.append(qimg)
            d = int(frame.info.get("duration") or default_dur or 65)
            durations.append(max(20, d))
    return frames, durations


class WebpLoaderThread(QThread):
    """Decode and pre-scale animated WebP frames once off the GUI thread."""

    loaded = pyqtSignal(object, object, object, int)

    def __init__(self, webp_path: Path, overlay_phys_h: int, parent=None) -> None:
        super().__init__(parent)
        self._webp_path = webp_path
        self._overlay_phys_h = max(1, int(overlay_phys_h))

    def run(self) -> None:
        images, durations = load_webp_frames(
            self._webp_path, should_abort=self.isInterruptionRequested
        )
        if self.isInterruptionRequested() or not images:
            return
        scaled: list[QImage] = []
        for img in images:
            if self.isInterruptionRequested():
                return
            scaled.append(
                img.scaledToHeight(
                    self._overlay_phys_h,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        if self.isInterruptionRequested():
            return
        self.loaded.emit(images, durations or [62], scaled, self._overlay_phys_h)


class CursorOverlay(QWidget):
    """Frameless, topmost, click-through animated character dancing beside the cursor."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self._qimages: list[QImage] = []
        self._durations: list[int] = [62]
        self._pixmaps: list[QPixmap] = []
        self._frame_idx: int = 0
        self._active: bool = False

        self._height_px: int = 180
        self._offset_x: int = 62
        self._offset_y: int = 6
        self._last_pos: tuple[int, int] | None = None

        self._follow_timer = QTimer(self)
        self._follow_timer.setInterval(16)
        self._follow_timer.timeout.connect(self._update_position)

        self._anim_timer = QTimer(self)
        self._anim_timer.setSingleShot(True)
        self._anim_timer.timeout.connect(self._advance_frame)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        apply_window_click_through(int(self.winId()))

    def set_frames(
        self,
        images: list[QImage],
        durations: list[int],
        pre_scaled: list[QImage] | None = None,
        pre_scaled_phys_h: int | None = None,
    ) -> None:
        """Install decoded animation frames, reusing pre-scaled QImages when size matches."""
        self._qimages = images
        self._durations = durations or [62]
        self._frame_idx = 0
        dpr = max(1.0, float(self.devicePixelRatioF()))
        phys_h = max(1, int(round(self._height_px * dpr)))
        if (
            pre_scaled is not None
            and len(pre_scaled) == len(images)
            and pre_scaled_phys_h == phys_h
            and images
        ):
            pixmaps: list[QPixmap] = []
            for simg in pre_scaled:
                pix = QPixmap.fromImage(simg)
                pix.setDevicePixelRatio(dpr)
                pixmaps.append(pix)
            self._pixmaps = pixmaps
            w = max(1, int(round(pixmaps[0].width() / dpr)))
            h = max(1, int(round(pixmaps[0].height() / dpr)))
            self.setFixedSize(w, h)
            self._last_pos = None
            if self._active:
                self._update_position()
        else:
            self._rebuild_pixmaps()
        self.update()
        if self._active:
            self._schedule_next_frame()

    def load_pack(self, webp_path: Path) -> None:
        """Load animated WebP frames and rebuild scaled pixmap cache."""
        images, durations = load_webp_frames(webp_path)
        self.set_frames(images, durations)

    def _rebuild_pixmaps(self) -> None:
        if not self._qimages:
            self._pixmaps = []
            return
        dpr = max(1.0, float(self.devicePixelRatioF()))
        phys_h = max(1, int(round(self._height_px * dpr)))
        pixmaps: list[QPixmap] = []
        for img in self._qimages:
            scaled = img.scaledToHeight(
                phys_h,
                Qt.TransformationMode.SmoothTransformation,
            )
            pix = QPixmap.fromImage(scaled)
            pix.setDevicePixelRatio(dpr)
            pixmaps.append(pix)
        self._pixmaps = pixmaps

        w = max(1, int(round(pixmaps[0].width() / dpr)))
        h = max(1, int(round(pixmaps[0].height() / dpr)))
        self.setFixedSize(w, h)
        self._last_pos = None
        if self._active:
            self._update_position()

    def set_height_px(self, height_px: int) -> None:
        h = int(max(GIRL_MIN_SIZE, min(GIRL_MAX_SIZE, int(height_px))))
        if h != self._height_px:
            self._height_px = h
            self._rebuild_pixmaps()
            self.update()

    def set_phoenix_offset(self, phoenix_enabled: bool, phoenix_size: int) -> None:
        """Keep Tuyết dancing right beside Phoenix 2 without covering the diamond tip."""
        if phoenix_enabled:
            self._offset_x = int(round(phoenix_size * 0.72)) + 10
            self._offset_y = max(4, int(round(phoenix_size * 0.10)))
        else:
            self._offset_x = 22
            self._offset_y = 6
        self._last_pos = None
        if self._active:
            self._update_position()

    def start(self) -> None:
        if not self._pixmaps:
            return
        self._active = True
        self._update_position()
        self.show()
        apply_window_click_through(int(self.winId()))
        self._follow_timer.start()
        self._schedule_next_frame()

    def stop(self) -> None:
        self._active = False
        self._follow_timer.stop()
        self._anim_timer.stop()
        self.hide()

    def _schedule_next_frame(self) -> None:
        if not self._active or len(self._pixmaps) <= 1:
            return
        interval = max(16, int(self._durations[self._frame_idx % len(self._durations)]))
        self._anim_timer.start(interval)

    def _advance_frame(self) -> None:
        if not self._active or not self._pixmaps:
            return
        self._frame_idx = (self._frame_idx + 1) % len(self._pixmaps)
        self.update()
        self._schedule_next_frame()

    def _update_position(self) -> None:
        pos = QCursor.pos()
        tx = pos.x() + self._offset_x
        ty = pos.y() + self._offset_y
        if (tx, ty) != self._last_pos:
            self._last_pos = (tx, ty)
            self.move(tx, ty)

    def paintEvent(self, event) -> None:  # noqa: N802
        if not self._pixmaps:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        pix = self._pixmaps[self._frame_idx % len(self._pixmaps)]
        painter.drawPixmap(0, 0, pix)
        painter.end()
