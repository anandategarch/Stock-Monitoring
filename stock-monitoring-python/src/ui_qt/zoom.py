"""zoom.py — ZoomManager Ctrl+scroll (adaptasi Waste/ui/zoom.py v2.19.4).

3 lapis yang berjalan bersama: (1) filter event wheel app-wide,
(2) font aplikasi + QSS diskalakan (v3.23.7: padding/ikon/tinggi baris
ikut diskalakan proporsional — bukan font saja), (3) cache fit DataTable
dibuang. Batas 70–200%, langkah 10%. Shortcut: Ctrl+= / Ctrl+- / Ctrl+0.

v3.23.7 — task ZOOM CONTROL & DEFAULT 70%:
- ``DEFAULT_PCT = 70`` — cold startup SELALU 70% (tidak dipengaruhi
  sesi sebelumnya; tidak ada persistensi zoom). ``reset()`` juga kembali
  ke 70% (bukan 100%).
- Signal ``changed(int)`` — dipancarkan setiap level berubah; toolbar
  MainWindow memakainya utk sinkronisasi label persentase + status
  enable tombol − / + (minus disabled @70%, plus disabled @200%).
- ``_apply()`` kini juga menyegarkan: ikon vektor (``Icon.apply_zoom``),
  ``QToolBar.setIconSize``, dan tinggi baris default tabel — supaya
  zoom tidak hanya mengubah font.
"""
from __future__ import annotations

import weakref

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QStatusBar, QTableView, QToolBar

from .theme import (
    UI_FONT_FAMILY,
    UI_FONT_PX,
    build_qss,
    set_current_font_px,
)

MIN_PCT = 70
MAX_PCT = 200
STEP_PCT = 10
# v3.23.7 — default startup & reset (task §2): 70%.
DEFAULT_PCT = 70

_PX_MIN = 8
_PX_MAX = 28


def px_for_pct(pct: int) -> int:
    return max(_PX_MIN, min(_PX_MAX, round(UI_FONT_PX * pct / 100.0)))


class ZoomManager(QObject):
    """Kendali zoom level + filter event Ctrl+scroll app-wide."""

    changed = Signal(int)          # v3.23.7 — sinkron label tombol toolbar

    def __init__(self, app: QApplication, window) -> None:
        super().__init__(window)
        self._app = app
        self._win_ref = weakref.ref(window)
        # v3.23.7 — mulai dari DEFAULT_PCT (70%) dan TERAPKAN langsung:
        # konstruksi MainWindow selesai lebih dulu (toolbar/tabs/status
        # bar sudah dibangun) sehingga _apply() aman; main() tidak perlu
        # lagi set_level eksplisit. Tidak ada persist — cold startup
        # selalu 70% berapa pun zoom sesi sebelumnya.
        self._pct = DEFAULT_PCT
        app.installEventFilter(self)
        self._apply()

    def pct(self) -> int:
        return self._pct

    def zoom(self, steps: int) -> None:
        new = max(MIN_PCT, min(MAX_PCT, self._pct + STEP_PCT * steps))
        if new == self._pct:
            return
        self._pct = new
        self._apply()

    def reset(self) -> None:
        """v3.23.7 — reset ke DEFAULT_PCT (70%), bukan 100%."""
        if self._pct == DEFAULT_PCT:
            return
        self._pct = DEFAULT_PCT
        self._apply()

    def set_level(self, pct: int) -> None:
        new = max(MIN_PCT, min(MAX_PCT, int(pct)))
        if new == self._pct:
            return
        self._pct = new
        self._apply()

    def eventFilter(self, obj, event) -> bool:
        try:
            if event.type() == QEvent.Type.Wheel and \
                    event.modifiers() & Qt.KeyboardModifier.ControlModifier:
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
        # (b) QSS — v3.23.7: padding/radius/min-height ikut diskalakan
        # proporsional (k = px/UI_FONT_PX), bukan hanya font-size.
        self._app.setStyleSheet(build_qss(px))
        # (c) buang cache fit semua tabel anak jendela + ukur ulang
        # (zoom_refresh juga men-skala tinggi baris default — lihat
        # widgets.DataTable.zoom_refresh)
        for t in window.findChildren(QTableView):
            refresh = getattr(t, "zoom_refresh", None)
            if callable(refresh):
                refresh()
        # (d) v3.23.7 — ikon vektor + ukuran ikon toolbar ikut zoom:
        # Icon.apply_zoom mengubah fixed-size & repaint; QToolBar
        # di-set iconSize terukur. Tanpa ini zoom hanya mengubah font
        # sementara ikon/padding tombol tetap (task §6).
        from .icons import Icon
        k = px / UI_FONT_PX
        for ic in window.findChildren(Icon):
            try:
                ic.apply_zoom(k)
            except Exception:
                pass
        isz = max(10, round(16 * k))
        from PySide6.QtCore import QSize
        for bar in window.findChildren(QToolBar):
            bar.setIconSize(QSize(isz, isz))
        sb = window.findChild(QStatusBar)
        if sb is not None:
            sb.showMessage(f"Zoom tampilan: {self._pct}%", 2500)
        # (e) v3.23.7 — umpan balik ke kontrol zoom toolbar (label
        # persentase + status enable − / +).
        self.changed.emit(self._pct)
