"""zoom.py — ZoomManager Ctrl+scroll (adaptasi Waste/ui/zoom.py v2.19.4).

3 lapis yang berjalan bersama: (1) filter event wheel app-wide,
(2) font aplikasi + QSS diskalakan, (3) cache fit DataTable dibuang.
Batas 70–200%, langkah 10%. Shortcut: Ctrl+= / Ctrl+- / Ctrl+0.

v3.23.7 — ZOOM CONTROL (task §2): default startup & reset = 70%
(DEFAULT_PCT, bukan lagi 80/100) — dipilih supaya seluruh 10 tab +
toolbar muat di layar laptop 1366×768 tanpa scroll; label zoom di
toolbar utama selalu menampilkan nilai AKTUAL, tombol −/＋ dinonaktifkan
saat menyentuh batas. Signal ``changed(int)`` dipancarkan tiap level
berubah (dipakai MainWindow utk sinkron label/tombol).
"""
from __future__ import annotations

import weakref

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QStatusBar, QWidget

from .theme import (
    UI_FONT_FAMILY,
    UI_FONT_PX,
    build_qss,
    set_current_font_px,
)

MIN_PCT = 70
MAX_PCT = 200
STEP_PCT = 10
# v3.23.7 — level default COLD START & reset (task §2: 70%, bukan 80).
DEFAULT_PCT = 70

_PX_MIN = 8
_PX_MAX = 28


def px_for_pct(pct: int) -> int:
    return max(_PX_MIN, min(_PX_MAX, round(UI_FONT_PX * pct / 100.0)))


class ZoomManager(QObject):
    """Kendali zoom level + filter event Ctrl+scroll app-wide.

    Signal ``changed(int)`` dipancarkan SETIAP kali level aktif berubah
    (v3.23.7) — MainWindow memakainya utk sinkron label toolbar
    ``NN%`` + status enable tombol −/＋."""

    changed = Signal(int)

    def __init__(self, app: QApplication, window) -> None:
        super().__init__(window)
        self._app = app
        self._win_ref = weakref.ref(window)
        self._pct = 100
        app.installEventFilter(self)

    def pct(self) -> int:
        return self._pct

    def can_zoom_in(self) -> bool:
        """Masih bisa diperbesar? (v3.23.7 — tombol ＋ toolbar)."""
        return self._pct < MAX_PCT

    def can_zoom_out(self) -> bool:
        """Masih bisa diperkecil? (v3.23.7 — tombol − toolbar)."""
        return self._pct > MIN_PCT

    def zoom(self, steps: int) -> None:
        new = max(MIN_PCT, min(MAX_PCT, self._pct + STEP_PCT * steps))
        if new == self._pct:
            return
        self._pct = new
        self._apply()

    def reset(self) -> None:
        """Kembali ke DEFAULT_PCT (v3.23.7: 70% — dulu 100%)."""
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
        # (b) QSS — rendering seluruh widget
        self._app.setStyleSheet(build_qss(px))
        # (c) buang cache fit semua tabel anak jendela + ukur ulang
        # v3.23.7 — refresh GENIK (findChildren QWidget, bukan hanya
        # QTableView): DataTable.zoom_refresh (fit kolom ulang),
        # Icon.zoom_refresh (ikon ikut zoom), KpiCard.zoom_refresh
        # (nilai KPI ikut zoom) — semua via kontrak nama sama.
        for t in window.findChildren(QWidget):
            refresh = getattr(t, "zoom_refresh", None)
            if callable(refresh):
                try:
                    refresh()
                except Exception:
                    # Refresh best-effort: satu widget rusak tak boleh
                    # menjatuhkan seluruh perubahan zoom.
                    pass
        # v3.23.7 — umumkan level baru (label toolbar + tombol −/＋)
        self.changed.emit(self._pct)
        # Pesan statusbar HANYA saat window sudah tampil — penerapan
        # default 70% saat cold-start tidak boleh menimpa "Siap."
        # dengan "Zoom tampilan: 70%" yang menyesatkan (belum ada aksi
        # user apa pun).
        sb = window.findChild(QStatusBar)
        if sb is not None and window.isVisible():
            sb.showMessage(f"Zoom tampilan: {self._pct}%", 2500)
