"""zoom.py — ZoomManager Ctrl+scroll (adaptasi Waste/ui/zoom.py v2.19.4).

3 lapis yang berjalan bersama: (1) filter event wheel app-wide,
(2) font aplikasi + QSS diskalakan, (3) cache fit DataTable dibuang.
Batas 70–200%, langkah 10%. Shortcut: Ctrl+= / Ctrl+- / Ctrl+0.
Default startup 80% (parity UI_ZOOM lama 0.8).
"""
from __future__ import annotations

import weakref

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QStatusBar, QTableView

from .theme import (
    UI_FONT_FAMILY,
    UI_FONT_PX,
    build_qss,
    set_current_font_px,
)

MIN_PCT = 70
MAX_PCT = 200
STEP_PCT = 10

_PX_MIN = 8
_PX_MAX = 28


def px_for_pct(pct: int) -> int:
    return max(_PX_MIN, min(_PX_MAX, round(UI_FONT_PX * pct / 100.0)))


class ZoomManager(QObject):
    """Kendali zoom level + filter event Ctrl+scroll app-wide."""

    def __init__(self, app: QApplication, window) -> None:
        super().__init__(window)
        self._app = app
        self._win_ref = weakref.ref(window)
        self._pct = 100
        app.installEventFilter(self)

    def pct(self) -> int:
        return self._pct

    def zoom(self, steps: int) -> None:
        new = max(MIN_PCT, min(MAX_PCT, self._pct + STEP_PCT * steps))
        if new == self._pct:
            return
        self._pct = new
        self._apply()

    def reset(self) -> None:
        if self._pct == 100:
            return
        self._pct = 100
        self._apply()

    def set_level(self, pct: int) -> None:
        new = max(MIN_PCT, min(MAX_PCT, int(pct)))
        if new == self._pct:
            return
        self._pct = new
        self._apply()

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 (Qt API)
        try:
            if event.type() == QEvent.Type.Wheel:
                if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                    delta = event.angleDelta().y()
                    if delta == 0:
                        pd_ = event.pixelDelta()
                        delta = pd_.y() if pd_ is not None else 0
                    if delta:
                        self.zoom(1 if delta > 0 else -1)
                        return True
        except Exception:
            # Event aneh (bukan wheel penuh) — jangan ganggu, jangan
            # crash app (eventFilter exception = rekursi error Qt).
            return False
        return super().eventFilter(obj, event)

    def _apply(self) -> None:
        window = self._win_ref()
        if window is None:
            return
        px = px_for_pct(self._pct)
        set_current_font_px(px)
        # (a) font aplikasi — dasar fontMetrics pengukuran tinggi baris
        f = QFont()
        f.setFamilies([p.strip().strip('"')
                       for p in UI_FONT_FAMILY.split(",")])
        f.setPointSizeF(px * 72.0 / 96.0)
        self._app.setFont(f)
        # (b) QSS — rendering seluruh widget
        self._app.setStyleSheet(build_qss(px))
        # (c) buang cache fit semua tabel anak jendela + ukur ulang
        for t in window.findChildren(QTableView):
            refresh = getattr(t, "zoom_refresh", None)
            if callable(refresh):
                refresh()
        sb = window.findChild(QStatusBar)
        if sb is not None:
            sb.showMessage(f"Zoom tampilan: {self._pct}%", 2500)
