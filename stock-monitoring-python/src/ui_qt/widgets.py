"""widgets.py — katalog widget reusable UI Qt (adaptasi Waste/ui/widgets.py).

Inti:
- ``DataTable(QTableView)`` — tabel virtualized di atas StockDataFrameModel:
  auto-fit kolom (floor header + konten), refit tinggi baris (wrap),
  LRU fit-cache per objek DataFrame, funnel ⧩ di header (FilterHeader),
  sort klik header (descending-first — parity Tk), Ctrl+C TSV,
  double-click/Enter → record, checkbox ✓ seluruh-sel toggle.
- ``FlowLayout`` — baris kontrol yang MELENJUT otomatis ke baris
  berikutnya saat lebar sempit (v3.23.6 — audit UI: baris filter
  1-line dengan minimum-width kumulatif > lebar window membuat widget
  SALING MENIMPA di layar laptop; adaptasi Qt Flow Layout Example).
- ``FilterHeader(QHeaderView)`` + ``_HeaderFilterMenu`` — filter nilai
  per kolom (parity ⧩ popup Tk: daftar nilai + jumlah, cari, pilih
  semua/hanya ini; multi-pilih match-exact nilai TERFORMAT).
- ``Card``, ``KpiCard``, ``WLabel``, ``icon_header``, ``StatusChip``,
  ``EmptyState``, ``busy_feedback``.
"""
from __future__ import annotations

import contextlib
import math
import time
from collections.abc import Callable
from typing import Any

import pandas as pd
from PySide6.QtCore import QEvent, QModelIndex, QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QGuiApplication, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLayout,
    QLayoutItem,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSpacerItem,
    QTableView,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from .icons import Icon
from .models import StockDataFrameModel
from .shared import fmt_id
from .theme import (
    C_BORDER,
    C_HEADER,
    UI_FONT_FAMILY,
    current_font_px,
)

# ============================================================
# Card / label / header
# ============================================================


class Card(QFrame):
    """Kartu putih ber-border (QSS QFrame#card)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)
        self._lay = lay

    def add(self, w: QWidget, stretch: int = 0) -> None:
        self._lay.addWidget(w, stretch)

    def add_layout(self, l) -> None:
        self._lay.addLayout(l)


class WLabel(QLabel):
    """Label word-wrap + selectable (pola Waste WLabel)."""

    def __init__(self, text: str = "", parent=None) -> None:
        super().__init__(text, parent)
        self.setWordWrap(True)
        self.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse)
        sp = self.sizePolicy()
        sp.setHeightForWidth(True)
        self.setSizePolicy(sp)


def icon_header(text: str, icon_name: str = "info", parent=None,
                size: int = 16, object_name: str = "cardTitle",
                tooltip: str | None = None) -> QWidget:
    """Baris ikon + judul seksi (pola Waste icon_header).

    v3.23.7 — konsistensi visual zoom: Icon kini menskala dirinya
    dari ukuran dasar (``size`` = 100%) mengikuti level zoom aktif
    (lihat icons.Icon.zoom_refresh)."""
    row = QWidget(parent)
    h = QHBoxLayout(row)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(8)
    ic = Icon(icon_name, size)
    h.addWidget(ic)
    lbl = WLabel(text)
    lbl.setObjectName(object_name)
    h.addWidget(lbl, 1)
    if tooltip:
        lbl.setToolTip(tooltip)
    return row


class StatusChip(QFrame):
    """Chip kecil berwarna (fg/bg inline QSS)."""

    def __init__(self, text: str, fg: str, bg: str, parent=None) -> None:
        super().__init__(parent)
        self.setFixedHeight(22)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 0, 10, 0)
        lbl = QLabel(text)
        lbl.setStyleSheet(
            f"color: {fg}; background: transparent; font-weight: 600;")
        lay.addWidget(lbl)
        self.setStyleSheet(
            f"background: {bg}; border-radius: 11px; border: none;")


class EmptyState(QWidget):
    """State kosong (judul + subjudul + aksi opsional)."""

    def __init__(self, title: str, subtitle: str = "",
                 cta_text: str | None = None,
                 cta_cb: Callable[[], None] | None = None,
                 cta2_text: str | None = None,
                 cta2_cb: Callable[[], None] | None = None,
                 parent=None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 32, 24, 32)
        lay.setSpacing(6)
        t = QLabel(title)
        t.setObjectName("emptyTitle")
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(t)
        if subtitle:
            s = QLabel(subtitle)
            s.setObjectName("emptySub")
            s.setWordWrap(True)
            s.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lay.addWidget(s)
        btns = []
        for txt, cb in ((cta_text, cta_cb), (cta2_text, cta2_cb)):
            if txt and cb:
                btn = QPushButton(txt)
                if not btns:
                    btn.setObjectName("accent")
                btns.append((btn, cb))
        if btns:
            lay.addSpacing(10)
            wrap = QHBoxLayout()
            wrap.addStretch(1)
            for btn, cb in btns:
                btn.clicked.connect(cb)
                wrap.addWidget(btn)
            wrap.addStretch(1)
            lay.addLayout(wrap)
        lay.addStretch(1)


@contextlib.contextmanager
def busy_feedback(status_cb: Callable[[str, str], None] | None = None,
                  label: str = "Memproses"):
    """Kursor sibuk + status selama kerja sinkron berat (pola Waste)."""
    t0 = time.perf_counter()
    QGuiApplication.setOverrideCursor(Qt.CursorShape.BusyCursor)
    if status_cb:
        status_cb(f"⏳ {label} …", "running")
    try:
        QApplication.processEvents()
        yield
    finally:
        QGuiApplication.restoreOverrideCursor()
        if status_cb:
            status_cb(f"✓ {label} ({(time.perf_counter() - t0) * 1000:.0f} ms)",
                      "done")


# ============================================================
# FlowLayout — baris kontrol wrap otomatis (v3.23.6)
# ============================================================
class FlowLayout(QLayout):
    """Layout horizontal yang MEMBELIT ke baris berikutnya saat lebar
    sempit (adaptasi Qt 'Flow Layout Example').

    v3.23.6 — AUDIT UI TEMUAN: baris filter beberapa tab (pivot/deviasi/
    radar/rekap/nominal/rincian) memakai QHBoxLayout 1-line dengan total
    minimum-width melebihi lebar window laptop — widget digencet di bawah
    minimum-nya dan SALING MENIMPA (combo kategori 170px menimpa field
    tanggal; audit before: 60 temuan overlap). FlowLayout menjaga SEMUA
    kontrol terlihat & bisa dipakai: lebar cukup → 1 baris; sempit →
    lenjur ke bawah. addSpacing → spacer fixed; addStretch → no-op
    (flow tak butuh stretch — selalu rata kiri)."""

    def __init__(self, parent=None, spacing: int = 6) -> None:
        super().__init__(parent)
        self.setContentsMargins(0, 0, 0, 0)
        self._spacing = int(spacing)
        self._items: list[QLayoutItem] = []

    # ---- API QLayout -------------------------------------------------
    def addItem(self, item: QLayoutItem) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, i: int):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i: int):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientations(Qt.Orientation.Horizontal)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._do_layout(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._do_layout(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        # Max tiap dimensi antar item (BUKAN jumlah) — supaya boleh belit.
        size = QSize(0, 0)
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        size += QSize(m.left() + m.right(), m.top() + m.bottom())
        return size

    # ---- helper kompatibilitas pola QHBoxLayout lama ----------------
    def addSpacing(self, size: int) -> None:
        self.addItem(QSpacerItem(max(0, int(size)), 0,
                                 QSizePolicy.Policy.Fixed,
                                 QSizePolicy.Policy.Fixed))

    def addStretch(self, _stretch: int = 0) -> None:
        """No-op — flow selalu rata kiri (parity visual tak butuh)."""

    # ---- inti ---------------------------------------------------------
    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        m = self.contentsMargins()
        eff = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y = eff.x(), eff.y()
        line_h = 0
        for item in self._items:
            hint = item.sizeHint()
            next_x = x + hint.width() + self._spacing
            if next_x - self._spacing > eff.right() + 1 and line_h > 0:
                x = eff.x()
                y = y + line_h + self._spacing
                next_x = x + hint.width() + self._spacing
                line_h = 0
            if not test_only:
                item.setGeometry(QRect(QPoint(x, y),
                                       QSize(hint.width(), hint.height())))
            x = next_x
            line_h = max(line_h, hint.height())
        return y + line_h - rect.y() + m.bottom()


# ============================================================
# Funnel header (⧩) — filter nilai per kolom
# ============================================================
_HF_ACTIVE = "#dc2626"
_HF_IDLE = "#94a3b8"
_HF_STRIP = 22          # px zona funnel di kanan judul header
_HF_HIDE_GUARD_S = 0.6  # telan klik hantu pasca menu tertutup


def _header_metrics() -> QFontMetrics:
    """QFontMetrics header SEBAGAIMANA dilukis QSS (basis pengukur
    lebar — font widget tidak mewarisi font QSS, pola Waste v2.12.5)."""
    return QFontMetrics(_header_font())


def _header_font() -> QFont:
    """Font header SEBAGAIMANA dilukis QSS (basis pengukur)."""
    f = QFont()
    f.setFamilies([p.strip().strip('"')
                   for p in UI_FONT_FAMILY.split(",")])
    f.setPixelSize(current_font_px())
    f.setWeight(QFont.Weight.DemiBold)
    return f


class _HeaderFilterMenu(QWidget):
    """Popup filter nilai kolom (parity ⧩ Tk: daftar + jumlah + cari)."""

    def __init__(self, view: DataTable, col: int, parent=None) -> None:
        super().__init__(parent, Qt.WindowType.Popup)
        self._view = view
        self._col = col
        self._model = view.model()
        self.setWindowTitle("Filter kolom")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(6)

        name = self._model.column_name(col)
        lbl = QLabel(f"Filter kolom: {view._hf_title(name)}")
        lbl.setStyleSheet(f"color: {C_HEADER}; font-weight: 600;")
        lay.addWidget(lbl)

        self._search = QLineEdit()
        self._search.setPlaceholderText("Cari nilai…")
        self._search.textChanged.connect(self._populate)
        lay.addWidget(self._search)

        self._list = QListWidget()
        self._list.setMaximumHeight(320)
        lay.addWidget(self._list)

        row = QHBoxLayout()
        b_all = QPushButton("☑ Pilih Semua")
        b_all.clicked.connect(self._select_all)
        row.addWidget(b_all)
        self._b_only = QPushButton("◉ Hanya Ini")
        self._b_only.setEnabled(False)
        self._b_only.clicked.connect(self._only_search)
        row.addWidget(self._b_only)
        b_ok = QPushButton("Selesai ✓")
        b_ok.setObjectName("accent")
        b_ok.clicked.connect(self.close)
        row.addWidget(b_ok)
        lay.addLayout(row)

        self._counts: list[tuple[Any, int]] = []
        self._shown: dict[str, str] = {}
        self._build_counts()
        self._populate()

    def _build_counts(self) -> None:
        model = self._model
        name = model.column_name(self._col)
        df = model.dataframe
        if name not in df.columns or df.empty:
            return
        # v3.23.5 — AUDIT FIX 1-d#1 (P0): kolom ber-OVERRIDE nilai ⧩
        # (CEK: df menyimpan teks DISPLAY, engine mencocokkan LABEL
        # UTAMA — tanpa override, memfilter 'Turun Drastis +1'
        # menghasilkan 0 baris) memakai Series override sbg nilai
        # daftar. Parity Tk _filter_values (via _format_col_series).
        ov = model.filter_value_override(name)
        if ov is not None:
            vals = ov
        else:
            vals = df[name]
        vc = vals.value_counts(dropna=False)
        # State filter aktif utk kolom ini (nilai terpilih dgn 0 baris
        # tetap tampil — parity '(tersembunyi)').
        state = self._view._hf_state(name) or []
        state_vals = {("" if v is None else str(v)) for v in state}
        # v3.23.5 — AUDIT FIX 2-a#11: LABEL TAMPILAN nilai via model
        # (text_at — format Indonesia '12,50' vs str mentah '12.5');
        # nilai SELEKSI tetap mentah (engine mencocokkan mentah-atau-
        # label — filter_disp_mask).
        shown: dict[str, str] = {}
        if ov is None and model.rowCount() > 0:
            try:
                for r in range(model.rowCount()):
                    raw = vals.iat[r] if r < len(vals) else None
                    disp = "" if raw is None or (
                        isinstance(raw, float) and math.isnan(raw)) \
                        else str(raw)
                    txt = model.text_at(r, self._col)
                    if disp and txt and disp not in shown:
                        shown[disp] = txt
            except Exception:
                shown = {}
        counts: dict[str, int] = {}
        for val, n in vc.items():
            disp = "" if val is None or (isinstance(val, float)
                                         and math.isnan(val)) \
                else str(val)
            counts[disp] = counts.get(disp, 0) + int(n)
        for v in state_vals:
            if v not in counts:
                counts[v] = 0
        self._shown = shown
        self._counts = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))

    def _populate(self) -> None:
        self._list.blockSignals(True)
        self._list.clear()
        q = self._search.text().strip().lower()
        name = self._model.column_name(self._col)
        state = self._view._hf_state(name) or []
        state_vals = {("" if v is None else str(v)) for v in state}
        all_on = not state_vals
        for disp, n in self._counts:
            label = "(kosong)" if disp == "" \
                else self._shown.get(disp, disp)
            if q and q not in label.lower():
                continue
            it = QListWidgetItem(f"{label}   ({fmt_id(n)})")
            it.setData(Qt.ItemDataRole.UserRole, disp)
            it.setFlags(Qt.ItemFlag.ItemIsEnabled
                        | Qt.ItemFlag.ItemIsUserCheckable)
            checked = all_on or disp in state_vals
            it.setCheckState(Qt.CheckState.Checked if checked
                             else Qt.CheckState.Unchecked)
            if n == 0 and disp in state_vals:
                it.setText(f"{label}   (tersembunyi — lepas filter lain)")
            self._list.addItem(it)
        self._list.blockSignals(False)
        self._b_only.setEnabled(bool(q))

    def _select_all(self) -> None:
        for i in range(self._list.count()):
            self._list.item(i).setCheckState(Qt.CheckState.Checked)
        self._apply()

    def _only_search(self) -> None:
        for i in range(self._list.count()):
            it = self._list.item(i)
            it.setCheckState(Qt.CheckState.Checked
                             if it.text().lower().find(
                                 self._search.text().strip().lower()) >= 0
                             else Qt.CheckState.Unchecked)
        self._apply()

    def mousePressEvent(self, event) -> None:
        # Klik di luar list jangan tutup popup (perilaku Popup default
        # menutup saat klik area kosong — ditekan supaya kontrol hidup).
        if self.rect().contains(event.position().toPoint()):
            super().mousePressEvent(event)

    def hideEvent(self, event) -> None:
        self._apply()
        super().hideEvent(event)

    def _apply(self) -> None:
        sel: list[str] = []
        n_on = 0
        for i in range(self._list.count()):
            it = self._list.item(i)
            if it.checkState() == Qt.CheckState.Checked:
                n_on += 1
                sel.append(str(it.data(Qt.ItemDataRole.UserRole) or ""))
        name = self._model.column_name(self._col)
        # Semua tercentang = filter dilepas (parity Tk). Seleksi KOSONG
        # = filter AKTIF → 0 baris (semantik Excel — parity Tk v3.9.13:
        # uncheck semua jangan dilepas diam-diam).
        if n_on == self._list.count():
            self._view._hf_apply(name, None)
        else:
            self._view._hf_apply(name, sel)


class FilterHeader(QHeaderView):
    """Header dengan zona funnel ⧩ per kolom terdaftar."""

    def __init__(self, table: DataTable) -> None:
        super().__init__(Qt.Orientation.Horizontal, table)
        self._table = table
        self.setSectionsMovable(False)
        self.setSectionsClickable(True)

    # ------------------------------------------------------------
    def _funnel_cols(self) -> set[str]:
        return self._table._funnel_cols()

    def _is_funnel(self, logical: int) -> bool:
        name = self._table.model().column_name(logical) \
            if self._table.model() else ""
        return name in self._funnel_cols()

    def paintSection(self, painter, rect, logical):
        if not self._is_funnel(logical):
            super().paintSection(painter, rect, logical)
            return
        # Lukis seksi normal dgn rect menyempit (teks tak tertimpa funnel)
        from PySide6.QtGui import QBrush, QPen, QPolygon
        name = self._table.model().column_name(logical)
        active = self._table._hf_state(name) is not None
        narrowed = QRect(rect)
        narrowed.setWidth(max(30, rect.width() - _HF_STRIP))
        super().paintSection(painter, narrowed, logical)
        # Zona funnel
        fx = rect.right() - _HF_STRIP + 2
        fr = QRect(fx, rect.top(), _HF_STRIP - 2, rect.height())
        painter.save()
        painter.fillRect(fr, QColor("#f8fafc"))
        painter.setPen(QPen(QColor(C_BORDER)))
        painter.drawLine(fr.topLeft(), fr.bottomLeft())
        cx = fr.center().x()
        cy = fr.center().y()
        w = fr.width() * 0.62
        h = fr.height() * 0.42
        pts = QPolygon([
            QPoint(int(cx - w / 2), int(cy - h / 2)),
            QPoint(int(cx + w / 2), int(cy - h / 2)),
            QPoint(int(cx + w * 0.14), int(cy + h * 0.10)),
            QPoint(int(cx + w * 0.14), int(cy + h / 2)),
            QPoint(int(cx - w * 0.14), int(cy + h / 2)),
            QPoint(int(cx - w * 0.14), int(cy + h * 0.10)),
        ])
        color = QColor(_HF_ACTIVE if active else _HF_IDLE)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(color))
        painter.drawPolygon(pts)
        painter.restore()

    def _hit_funnel(self, pos) -> int:
        logical = self.logicalIndexAt(pos)
        if logical < 0 or not self._is_funnel(logical):
            return -1
        pos_sec = self.sectionViewportPosition(logical)
        if pos.x() >= pos_sec + self.sectionSize(logical) - _HF_STRIP - 2 \
                and self.sectionSize(logical) >= 60:
            return logical
        return -1

    def mousePressEvent(self, event) -> None:
        logical = self._hit_funnel(event.position().toPoint())
        if logical >= 0 and event.button() == Qt.MouseButton.LeftButton:
            self._table._open_hf_menu(logical)
            self._table._hf_hide_until = time.monotonic() + _HF_HIDE_GUARD_S
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._hit_funnel(event.position().toPoint()) >= 0:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.unsetCursor()
        super().mouseMoveEvent(event)


# ============================================================
# DataTable
# ============================================================
class DataTable(QTableView):
    """Tabel utama — model/view di atas StockDataFrameModel.

    Signals:
        double_clicked(object) — record dict (double-click / Enter)
        row_clicked(object)    — record dict (klik baris)
        copied(int, int)       — (n_baris, n_kolom) salin TSV
    """

    double_clicked = Signal(object)
    row_clicked = Signal(object)
    copied = Signal(int, int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._model = StockDataFrameModel(parent=self)
        self.setModel(self._model)
        self._fheader = FilterHeader(self)
        self.setHorizontalHeader(self._fheader)

        self._hf_cols: set[str] = set()
        self._hf_apply: Callable[[str, list | None], None] | None = None
        self._hf_state_fn: Callable[[str], list | None] | None = None
        self._hf_hide_until = 0.0

        # v3.23.5 — AUDIT FIX 2-a#6/#7: auto-sort internal Qt DIMATIKAN
        # (dulu ter-wire BERSAMA handler sortIndicatorChanged → model
        # di-sort DUA KALI per klik) — sort TUNGGAL via _on_sort_changed;
        # klik pertama kolom baru = DESCENDING (parity Tk reverse=True;
        # dulu Qt default Ascending + komentar menyesatkan).
        self.setSortingEnabled(False)
        self.setAlternatingRowColors(True)
        self.setWordWrap(True)
        self.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers)
        # v3.23.6 — AUDIT UI (keluhan user: "kenapa waktu aku copy 1
        # baris ikut semua"): seleksi SEL ala Excel (parity fitur Tk
        # v3.9.35 "select di cell mana aja bebas") — dulu SelectRows:
        # klik 1 sel = seluruh baris terpilih → Ctrl+C menyalin BARIS
        # PENUH (semua kolom + header). Kini klik = SEL; drag/Shift+klik
        # = persegi region; Ctrl+klik = tambah sel; Ctrl+A = semua.
        # Salin baris penuh tetap tersedia via menu konteks.
        self.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectItems)
        self.setSelectionMode(
            QAbstractItemView.SelectionMode.ExtendedSelection)
        # v3.23.6 — AUDIT UI: jamin viewport tabel tak pernah digencet
        # layout sampai "hanya menyisakan beberapa piksel" (temuan tab
        # ⚙️ Config: viewport 0-29px). 180px ≈ header + 4-6 baris (aman
        # hingga zoom 120%).
        self.setMinimumHeight(180)
        self.horizontalHeader().setStretchLastSection(True)
        self.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Interactive)
        self.verticalHeader().setVisible(False)
        self.horizontalHeader().setSortIndicator(-1,
                                                 Qt.SortOrder.AscendingOrder)
        self.verticalHeader().setDefaultSectionSize(26)

        self._pending_fit = False
        self._last_fit_w = -1
        self._last_sort_section = -1
        self._narrow_hide: list[str] = []
        self._visible_cols: list[str] | None = None
        self._width_caps: dict[str, int] = {}
        self._no_wrap = False
        self._force_no_wrap = False
        self._in_fit = False
        # v3.23.5 — AUDIT FIX 2-a#13: field _fit_cache (docstring
        # 'LRU fit-cache') mati dihapus — tak pernah diisi/dibaca
        # (hanya .clear()); _fit_ts utk debounce resize tetap.
        self._fit_ts = 0.0
        self._press_check = False
        self._press_check_row = -1

        self.doubleClicked.connect(self._on_double)
        self.clicked.connect(self._on_clicked)
        self.horizontalHeader().sortIndicatorChanged.connect(
            self._on_sort_changed)
        self.horizontalHeader().sectionClicked.connect(
            self._on_header_clicked)
        self.horizontalHeader().sectionResized.connect(
            self._on_section_resized)
        self.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._on_context_menu)
        # v3.23.7 — tooltip sel TERPOTONG (task §4 elision+tooltip):
        # filter event viewport — saat teks sel lebih lebar dari kolom
        # (elide kanan / kolom sempit), hover menampilkan teks PENUH.
        # Dipasang paling AWAL: filter tooltip per-BARIS (install_iid_
        # tooltip, dipasang view SETELAH ini) dieksekusi lebih dulu —
        # tooltip baris menang, elide jadi fallback.
        self.viewport().installEventFilter(self)

    # ------------------------------------------------------------
    # API funnel
    # ------------------------------------------------------------
    def setup_header_filters(
            self, cols: list[str] | set[str] | None,
            apply_fn: Callable[[str, list | None], None] | None = None,
            state_fn: Callable[[str], list | None] | None = None) -> None:
        self._hf_cols = set(cols or ())
        self._hf_apply = apply_fn
        self._hf_state_fn = state_fn

    def _funnel_cols(self) -> set[str]:
        return self._hf_cols

    def _hf_state(self, name: str) -> list | None:
        if self._hf_state_fn is not None:
            try:
                return self._hf_state_fn(name)
            except Exception:
                return None
        return None

    def _hf_title(self, name: str) -> str:
        m = self._model
        return m._header_map.get(name, name)

    def _hf_apply(self, name: str, values: list | None) -> None:
        if self._hf_apply is not None:
            self._hf_apply(name, values)

    def _open_hf_menu(self, logical: int) -> None:
        menu = _HeaderFilterMenu(self, logical)
        menu.adjustSize()
        pos = self.horizontalHeader().sectionViewportPosition(logical)
        glob = self.horizontalHeader().mapToGlobal(
            QPoint(int(pos), self.horizontalHeader().height()))
        menu.move(glob)
        menu.show()

    # ------------------------------------------------------------
    # Load DataFrame
    # ------------------------------------------------------------
    def model_(self) -> StockDataFrameModel:
        return self._model

    def set_dataframe(self, df: pd.DataFrame | None,
                      sort_desc: str | None = None,
                      narrow_hide: list[str] | None = None,
                      visible_cols: list[str] | None = None,
                      width_caps: dict[str, int] | None = None,
                      force_no_wrap: bool = False) -> None:
        self._narrow_hide = list(narrow_hide or [])
        self._visible_cols = list(visible_cols) if visible_cols else None
        self._width_caps = dict(width_caps or {})
        self._force_no_wrap = bool(force_no_wrap)
        self._model.set_dataframe(df)
        # Terapkan visibilitas kolom — kolom helper '__*' SELALU
        # disembunyikan (internal row-key/fingerprint — bukan data
        # pengguna; FIX audit: view yang lupa visible_cols menampilkan
        # kolom sampah `__iid`/`__fp`).
        if df is not None and not df.empty:
            for i, c in enumerate(df.columns):
                hidden = str(c).startswith("__")
                if not hidden and self._visible_cols is not None:
                    hidden = str(c) not in set(self._visible_cols)
                self.setColumnHidden(i, hidden)
            # big-table mode (pola Waste): wrap mati + elide kanan.
            # force_no_wrap (freeze-pane pivot): baris SERAGAM 26px di
            # kedua pane supaya sync scroll pixel-perfect tak desync.
            big = (len(df) > 3000 or len(df.columns) > 24
                   or self._force_no_wrap)
            self._no_wrap = big
            self.setWordWrap(not big)
            self.setTextElideMode(
                Qt.TextElideMode.ElideRight if big
                else Qt.TextElideMode.ElideNone)
        # sort default (descending — parity klik header Tk)
        if sort_desc and sort_desc in list(df.columns if df is not None else []):
            idx = list(df.columns).index(sort_desc)
            self.horizontalHeader().setSortIndicator(
                idx, Qt.SortOrder.DescendingOrder)
        elif df is not None:
            self.horizontalHeader().setSortIndicator(-1,
                                                     Qt.SortOrder.AscendingOrder)
        self._pending_fit = True
        self._auto_columns()

    def apply_default_order(self) -> None:
        """Kembali ke urutan default + lepas indikator sort."""
        self.horizontalHeader().setSortIndicator(-1,
                                                 Qt.SortOrder.AscendingOrder)
        self._model.apply_default_order()

    def visible_column_names(self) -> list[str]:
        df = self._model.dataframe
        return [str(c) for i, c in enumerate(df.columns)
                if not self.isColumnHidden(i)]

    # ------------------------------------------------------------
    # Interaksi
    # ------------------------------------------------------------
    def _on_double(self, index: QModelIndex) -> None:
        if self._model._is_check_cell(index.column()):
            return
        rec = self._model.record(index.row())
        if rec is not None:
            self.double_clicked.emit(rec)

    def _on_clicked(self, index: QModelIndex) -> None:
        if self._model._is_check_cell(index.column()):
            return
        rec = self._model.record(index.row())
        if rec is not None:
            self.row_clicked.emit(rec)

    def keyPressEvent(self, event) -> None:
        if event.matches(QKeySequence.StandardKey.Copy):
            self._copy_selection_to_clipboard()
            return
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            idx = self.currentIndex()
            if idx.isValid() and not self._model._is_check_cell(idx.column()):
                rec = self._model.record(idx.row())
                if rec is not None:
                    self.double_clicked.emit(rec)
                return
        super().keyPressEvent(event)

    def mousePressEvent(self, event) -> None:
        # Telan klik hantu pasca menu funnel tertutup
        if time.monotonic() < self._hf_hide_until:
            event.accept()
            return
        idx = self.indexAt(event.position().toPoint())
        self._press_check = (idx.isValid()
                             and self._model._is_check_cell(idx.column()))
        self._press_check_row = idx.row() if idx.isValid() else -1
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        super().mouseReleaseEvent(event)
        # Seluruh-sel ✓ = area toggle (parity Waste — delegate hanya
        # toggle saat klik glyph indikator)
        if self._press_check:
            idx = self.indexAt(event.position().toPoint())
            if idx.isValid() and idx.row() == self._press_check_row \
                    and self._model._is_check_cell(idx.column()):
                cur = idx.data(Qt.ItemDataRole.CheckStateRole)
                new = (Qt.CheckState.Unchecked
                       if cur == Qt.CheckState.Checked
                       else Qt.CheckState.Checked)
                self._model.setData(idx, new, Qt.ItemDataRole.CheckStateRole)
        self._press_check = False

    # ------------------------------------------------------------
    # Seleksi & salin (v3.23.6 — seleksi SEL ala Excel, parity Tk v3.9.35)
    # ------------------------------------------------------------
    def _visible_selected_indexes(self) -> list[QModelIndex]:
        """Index sel terpilih yang kolomnya VISIBLE & bukan '__*'"""
        sm = self.selectionModel()
        if sm is None:
            return []
        df = self._model.dataframe
        cols = list(df.columns) if df is not None else []
        out = []
        for i in sm.selectedIndexes():
            c = i.column()
            if 0 <= c < len(cols) and not self.isColumnHidden(c) \
                    and not str(cols[c]).startswith("__"):
                out.append(i)
        return out

    def selected_data_rows(self) -> list[int]:
        """Baris data terpilih (distinct, terurut) dari seleksi SEL —
        fallback currentIndex. Pengganti ``selectedRows()`` era
        SelectRows (dipakai view dgn aksi per-baris: config identifikasi/
        edit/hapus)."""
        rows = {i.row() for i in self._visible_selected_indexes()}
        if not rows:
            cur = self.currentIndex()
            if cur.isValid():
                rows.add(cur.row())
        return sorted(rows)

    def _copy_rows_tsv(self, rows: list[int] | None = None) -> None:
        """Salin BARIS PENUH (semua kolom visible non-__) + baris HEADER
        — perilaku salin-baris lama (Ctrl+C era SelectRows & menu
        'Salin Semua Baris Tampil')."""
        model = self._model
        df = model.dataframe
        if df is None or df.empty:
            return
        if rows is None:
            rows = list(range(len(df)))
        cols = [i for i in range(len(df.columns))
                if not self.isColumnHidden(i)
                and not str(df.columns[i]).startswith("__")]
        header = [model.headerData(c, Qt.Orientation.Horizontal,
                                   Qt.ItemDataRole.DisplayRole)
                  for c in cols]
        lines = ["\t".join(str(h) for h in header)]
        for r in rows[:20000]:
            lines.append("\t".join(model.text_at(r, c) for c in cols))
        QGuiApplication.clipboard().setText("\n".join(lines))
        self.copied.emit(len(rows), len(cols))

    def _copy_selection_to_clipboard(self) -> None:
        """Ctrl+C — semantik EXCEL / parity Tk v3.9.35 cell-region:

        - 1 sel terpilih → NILAI sel itu saja (tanpa tab/header);
        - region multi-sel → TSV persegi (baris×kolom terpilih) TANPA
          header — hanya sel yang di-highlight;
        - tanpa seleksi → currentIndex; benar-benar kosong → SEMUA
          baris tampil + header (warisan lama).
        Salin BARIS PENUH + header tetap ada via menu konteks."""
        model = self._model
        df = model.dataframe
        if df is None or df.empty:
            return
        cells = self._visible_selected_indexes()
        if not cells:
            cur = self.currentIndex()
            if cur.isValid() and not self.isColumnHidden(cur.column()):
                cells = [cur]
        if not cells:
            self._copy_rows_tsv(None)
            return
        rows = sorted({i.row() for i in cells})
        cols = sorted({i.column() for i in cells})
        if len(rows) == 1 and len(cols) == 1:
            QGuiApplication.clipboard().setText(model.text_at(rows[0],
                                                              cols[0]))
            self.copied.emit(1, 1)
            return
        lines = ["\t".join(model.text_at(r, c) for c in cols)
                 for r in rows[:20000]]
        QGuiApplication.clipboard().setText("\n".join(lines))
        self.copied.emit(len(rows), len(cols))

    def _on_context_menu(self, pos) -> None:
        if self.state() != QAbstractItemView.State.NoState:
            return
        menu = QMenu(self)
        cells = self._visible_selected_indexes()
        cur = self.currentIndex()
        rows = {i.row() for i in cells}
        if not rows and cur.isValid() and not self.isColumnHidden(
                cur.column()):
            rows.add(cur.row())
            cells = [cur]
        n_cols = len({i.column() for i in cells}) if cells else 0
        act_cell = menu.addAction(
            f"Salin Sel Terpilih ({len(rows)}×{max(1, n_cols)})")
        act_cell.setEnabled(bool(cells))
        act_row = menu.addAction(f"Salin Baris Penuh ({len(rows)})")
        act_row.setEnabled(bool(rows))
        act2 = menu.addAction("Salin Semua Baris Tampil")
        act = menu.exec(self.viewport().mapToGlobal(pos))
        if act == act_cell:
            self._copy_selection_to_clipboard()
        elif act == act_row:
            self._copy_rows_tsv(sorted(rows))
        elif act == act2:
            sel = self.selectionModel()
            self.selectAll()
            self._copy_rows_tsv(None)
            sel.clearSelection()

    def _on_header_clicked(self, logical: int) -> None:
        # Klik user: kolom BARU → DESC dulu (parity Tk); kolom sama →
        # toggle arah. setSortIndicator memicu _on_sort_changed (sort
        # TUNGGAL — auto-sort Qt dimatikan).
        hdr = self.horizontalHeader()
        if logical == self._last_sort_section:
            order = (Qt.SortOrder.AscendingOrder
                     if hdr.sortIndicatorOrder()
                     == Qt.SortOrder.DescendingOrder
                     else Qt.SortOrder.DescendingOrder)
        else:
            order = Qt.SortOrder.DescendingOrder
        hdr.setSortIndicator(logical, order)

    def _on_sort_changed(self, logical: int, order) -> None:
        # Sort TUNGGAL (auto-sort internal Qt dimatikan — audit 2-a#6)
        if logical < 0:
            return
        self._last_sort_section = logical
        self._model.sort(logical, order)

    def sort_once(self, logical: int, order) -> None:
        """Sort programatik TUNGGAL (set indikator tanpa memicu handler
        + sort model langsung) — dipakai tombol analisa ▲▼ deviasi."""
        hdr = self.horizontalHeader()
        hdr.blockSignals(True)
        try:
            hdr.setSortIndicator(logical, order)
        finally:
            hdr.blockSignals(False)
        self._last_sort_section = logical
        self._model.sort(logical, order)

    def _on_section_resized(self, logical: int, _old: int, new: int) -> None:
        if self._in_fit or time.monotonic() - self._fit_ts < 0.3:
            return
        # Kolom ditarik user — refit berikutnya menghormati lebar
        # manual (kecuali kolom terakhir stretch); lebar disimpan
        # per-kolom oleh QHeaderView sendiri.

    # ------------------------------------------------------------
    # Auto-fit kolom + refit baris (pola Waste _auto_columns/_refit_rows)
    # ------------------------------------------------------------
    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        w = self.viewport().width()
        if abs(w - self._last_fit_w) > 24:
            self._pending_fit = True
            self._auto_columns()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._pending_fit:
            self._auto_columns()

    # ------------------------------------------------------------
    # v3.23.7 — tooltip sel terpotong (task §4: elision + tooltip)
    # ------------------------------------------------------------
    def eventFilter(self, obj, event) -> bool:
        if obj is self.viewport() and event.type() == QEvent.Type.ToolTip:
            try:
                idx = self.indexAt(event.pos())
                if idx.isValid() and not self.isColumnHidden(idx.column()):
                    text = self._model.text_at(idx.row(), idx.column())
                    if text:
                        w = self.columnWidth(idx.column()) - 18
                        if w >= 24 and self.fontMetrics().horizontalAdvance(
                                text) > w:
                            QToolTip.showText(event.globalPos(), text,
                                              self)
                            return True
            except Exception:
                pass  # best-effort — tooltip tak boleh menjatuhkan view
        return super().eventFilter(obj, event)

    def _auto_columns(self, sample: int = 250, cap: int = 420,
                      min_w: int | None = None) -> None:
        # v3.23.7 — FIT-TO-WIDTH (task §3/§4): (a) floor keterbacaan
        # min_w adaptif zoom (84px @100% diskalakan font aktif — di
        # 200% kolom tak digencet ke 84px dgn font 24px; di 70%
        # boleh lebih sempit), (b) pass-3: bila total lebar MASIH
        # melebihi viewport setelah skala proporsional (floor menang
        # atas proporsi), kolom narrow_hide LANJUT disembunyikan satu
        # per satu + skala ulang — tabel sedapat mungkin FIT lebar
        # viewport tanpa mengorbankan keterbacaan/kolom prioritas.
        from .theme import UI_FONT_PX, current_font_px
        if min_w is None:
            min_w = max(64, round(84 * current_font_px() / UI_FONT_PX))
        self._pending_fit = False
        model = self._model
        df = model.dataframe
        if df is None or df.empty:
            return
        self._last_fit_w = self.viewport().width()
        avail = self.viewport().width()
        # v3.23.7 — CADANGAN SCROLLBAR VERTIKAL (task §4): tinggi baris
        # dihitung _refit_rows SETELAH lebar kolom dipasang — scrollbar
        # vertikal yang muncul PASCA fit menyempitkan viewport ±14px →
        # total lebar yang 'pas' tadi kini ±15px lebih besar → scrollbar
        # horizontal tipis yang mengganggu (temuan nyata: rekap selisih
        # IN @1366 z70 meluber 15px). Prediksi munculnya vscroll SULIT
        # (baris wrap lebih tinggi dari 26px default) → cadangkan LEBAR
        # SCROLLBAR SELALU saat ada baris: bila vscroll akhirnya TIDAK
        # muncul, stretchLastSection menyerap sisanya (kolom terakhir
        # melebar) — cadangan ini JADI GRATIS, tanpa kolom yang bocor.
        try:
            from PySide6.QtWidgets import QStyle
            sb_w = self.style().pixelMetric(
                QStyle.PixelMetric.PM_ScrollBarExtent, None, self)
        except Exception:
            sb_w = 14
        if model.rowCount() > 0 and sb_w > 0:
            avail = max(100, avail - sb_w)
        n_cols = len(df.columns)
        visible = [i for i in range(n_cols) if not self.isColumnHidden(i)]

        hfm = _header_metrics().horizontalAdvance
        floors: dict[int, int] = {}
        widths: dict[int, int] = {}
        n_rows = min(sample, len(df))
        for c in visible:
            name = model.headerData(c, Qt.Orientation.Horizontal,
                                    Qt.ItemDataRole.DisplayRole) or ""
            hw = hfm(str(name)) + 26
            if str(df.columns[c]) in self._hf_cols:
                hw += _HF_STRIP
            w = hw
            for r in range(n_rows):
                text = model.text_at(r, c)
                if text:
                    if len(text) > 60:
                        text = text[:60]
                    tw = hfm(text) + 26
                    w = max(w, tw)
            cap_c = self._width_caps.get(str(df.columns[c]), cap)
            floors[c] = min(max(min_w, hw), cap_c)
            widths[c] = min(w, cap_c)
        # Responsive hide utk layar sempit (urutan narrow_hide)
        total = sum(floors[c] for c in visible)
        hidden_now = set()
        if total > avail and self._narrow_hide:
            for nh in self._narrow_hide:
                if total <= avail or not visible:
                    break
                match = [c for c in visible
                         if str(df.columns[c]) == nh and c not in hidden_now]
                if match:
                    c = match[0]
                    total -= floors[c]
                    hidden_now.add(c)
        vis2 = [c for c in visible if c not in hidden_now]

        def _rescale() -> int:
            """Skala proporsional ke avail dgn floor keterbacaan;
            return total lebar akhir."""
            total_w = sum(widths[c] for c in vis2)
            if total_w > avail and vis2:
                scale = avail / total_w
                final = {c: max(int(widths[c] * scale), floors[c])
                         for c in vis2}
                # pass-2: buang kelebihan proporsional dari kolom > floor
                over = sum(final.values()) - avail
                if over > 0:
                    slack = {c: final[c] - floors[c] for c in vis2}
                    slack_total = sum(slack.values())
                    if slack_total > 0:
                        for c in vis2:
                            final[c] -= int(over * slack[c] / slack_total)
                for c in vis2:
                    widths[c] = max(min_w, final[c])
            return sum(widths[c] for c in vis2)

        _rescale()
        # v3.23.7 — pass-3 FIT-TO-WIDTH: floor keterbacaan bisa membuat
        # total tetap > avail setelah skala proporsional → sembunyikan
        # narrow_hide TERSISA satu per satu (prioritas rendah dulu)
        # sampai muat; kolom prioritas + floor tetap dijaga. Tabel tanpa
        # narrow_hide (mis. pivot matrix tanggal — semua kolom = data
        # bisnis) mempertahankan scrollbar horizontal internal.
        if sum(widths[c] for c in vis2) > avail + 2 and self._narrow_hide:
            for nh in self._narrow_hide:
                if sum(widths[c] for c in vis2) <= avail + 2 or not vis2:
                    break
                match = [c for c in vis2
                         if str(df.columns[c]) == nh
                         and c not in hidden_now]
                if match:
                    c = match[0]
                    hidden_now.add(c)
                    vis2 = [c2 for c2 in vis2 if c2 != c]
                    _rescale()
        # Pasang
        self.setUpdatesEnabled(False)
        self._in_fit = True
        try:
            for c in visible:
                self.setColumnHidden(c, c in hidden_now)
            for c in vis2:
                self.setColumnWidth(c, widths[c])
        finally:
            self._in_fit = False
            self.setUpdatesEnabled(True)
        self._fit_ts = time.monotonic()
        self._refit_rows()

    def _refit_rows(self) -> None:
        n = self._model.rowCount()
        if not (0 < n <= 3000) or self._no_wrap:
            return
        fm = self.fontMetrics()
        default_h = self.verticalHeader().defaultSectionSize()
        self._in_fit = True
        try:
            for r in range(n):
                need = default_h
                for c in range(self._model.columnCount()):
                    if self.isColumnHidden(c):
                        continue
                    text = self._model.text_at(r, c)
                    if not text:
                        continue
                    w = self.columnWidth(c) - 18
                    if w < 24:
                        continue
                    if fm.horizontalAdvance(text) > w:
                        rect = fm.boundingRect(
                            0, 0, w, 10_000,
                            Qt.TextFlag.TextWordWrap, text)
                        need = max(need, rect.height() + 12)
                if abs(self.rowHeight(r) - need) > 1:
                    self.setRowHeight(r, need)
        finally:
            self._in_fit = False

    def zoom_refresh(self) -> None:
        """Buang cache + ukur ulang saat zoom berubah (pola Waste)."""
        self._pending_fit = True
        self._auto_columns()


# ============================================================
# KPI + kontrol
# ============================================================
class KpiCard(QFrame):
    """Kartu KPI (judul kecil + nilai besar + konteks)."""

    def __init__(self, title: str, color: str = C_HEADER,
                 parent=None, tooltip: str = "") -> None:
        super().__init__(parent)
        self.setObjectName("kpiframe")
        self.setToolTip(tooltip)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(2)
        t = QLabel(title)
        t.setObjectName("hint")
        lay.addWidget(t)
        self._value = QLabel("—")
        # v3.23.7 — konsistensi visual zoom: nilai KPI 18px @100%
        # diskalakan proporsional (1,5× font aktif) — dulu tetap 18px
        # di SEMUA level (angka besar "nyasar" saat UI 70%/200%).
        # zoom_refresh() dipanggil ZoomManager tiap level berubah.
        self._value_color = color
        self._apply_zoom_style()
        lay.addWidget(self._value)
        self._ctx = QLabel("")
        self._ctx.setObjectName("hint")
        lay.addWidget(self._ctx)

    def _apply_zoom_style(self) -> None:
        from .theme import UI_FONT_PX
        big_px = max(11, round(current_font_px() * 18 / UI_FONT_PX))
        self._value.setStyleSheet(
            f"color: {self._value_color}; font-size: {big_px}px; "
            "font-weight: 700; background: transparent; border: none;")

    def zoom_refresh(self) -> None:
        """Diskalakan ulang saat level zoom berubah (ZoomManager)."""
        self._apply_zoom_style()

    def set_value(self, text: str) -> None:
        self._value.setText(text)



class LogConsole(QPlainTextEdit):
    """Konsol log gelap (QSS QPlainTextEdit#log)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("log")
        self.setReadOnly(True)
        self.setMaximumBlockCount(2000)

    def append_line(self, line: str) -> None:
        self.appendPlainText(str(line))


def make_log_console(parent=None) -> LogConsole:
    return LogConsole(parent)


class TableFindPopup(QWidget):
    """Cari dalam tabel (Ctrl+F) — non-modal, anchored (parity Tk
    TreeFindPopup: highlight + Enter/Shift+Enter navigasi)."""

    def __init__(self, table: DataTable, parent=None) -> None:
        super().__init__(parent, Qt.WindowType.Tool
                         | Qt.WindowType.FramelessWindowHint)
        self._table = table
        self.setFixedWidth(320)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(4)
        self._edit = QLineEdit()
        self._edit.setPlaceholderText("Cari di tabel… (Enter = berikutnya)")
        lay.addWidget(self._edit)
        self._lbl = QLabel("")
        self._lbl.setObjectName("hint")
        lay.addWidget(self._lbl)
        self._edit.textChanged.connect(self._search)
        self._edit.returnPressed.connect(self._next)
        self._matches: list[QModelIndex] = []
        self._pos = -1

    def start(self) -> None:
        self.show()
        self.raise_()
        self._edit.setFocus()
        self._edit.selectAll()

    def _search(self) -> None:
        q = self._edit.text().strip().lower()
        self._matches = []
        self._pos = -1
        if not q:
            self._lbl.setText("")
            return
        model = self._table.model_()
        df = model.dataframe
        for r in range(len(df)):
            for c in range(len(df.columns)):
                if self._table.isColumnHidden(c):
                    continue
                if q in model.text_at(r, c).lower():
                    self._matches.append(model.index(r, c))
                    if len(self._matches) >= 5000:
                        break
            if len(self._matches) >= 5000:
                break
        self._lbl.setText(f"{len(self._matches)} cocok")
        if self._matches:
            self._next()

    def _next(self) -> None:
        if not self._matches:
            return
        self._pos = (self._pos + 1) % len(self._matches)
        idx = self._matches[self._pos]
        self._table.setCurrentIndex(idx)
        self._table.scrollTo(idx)
        self._lbl.setText(f"{self._pos + 1}/{len(self._matches)}")


def open_table_find(table: DataTable) -> TableFindPopup:
    """Buka popup cari utk tabel (buat bila belum ada)."""
    popup = getattr(table, "_find_popup", None)
    if popup is None:
        popup = TableFindPopup(table)
        table._find_popup = popup
    popup.start()
    return popup


def install_iid_tooltip(table: DataTable, fn: Callable[[str], str]) -> None:
    """Tooltip per-BARIS berbasis __iid (parity CellTooltip Tk).

    fn(iid) → teks tooltip (string kosong = tanpa tooltip). Dipasang
    ulang aman tiap render (filter lama dibongkar dulu). Pola ini =
    generalisasi _install_cek_tooltip deviasi (radar: tooltip bukti
    lengkap per baris — baseline/level/Δ/IN/PO/BM)."""
    from PySide6.QtCore import QEvent, QObject
    from PySide6.QtWidgets import QToolTip

    class _IidTipFilter(QObject):
        def eventFilter(self, obj, event) -> bool:
            # v3.23.5 — AUDIT FIX 2-a#2 (P1): obj = VIEWPORT (QWidget
            # polos — TIDAK punya indexAt; dulu AttributeError per
            # hover, tooltip tak pernah muncul) → pakai `table`
            # tertutup; QHelpEvent TIDAK punya setToolTip →
            # QToolTip.showText(globalPos).
            if event.type() == QEvent.Type.ToolTip:
                idx = table.indexAt(event.pos())
                if idx.isValid():
                    model = table.model_()
                    df = model.dataframe
                    if "__iid" in list(df.columns) and idx.row() < len(df):
                        iid = str(df.iat[idx.row(),
                                         list(df.columns).index("__iid")])
                        text = ""
                        try:
                            text = str(fn(iid) or "")
                        except Exception:
                            text = ""
                        if text:
                            QToolTip.showText(event.globalPos(), text)
                            return True
            return False

    old = getattr(table, "_iid_tip_filter", None)
    viewport = table.viewport()
    if old is not None:
        viewport.removeEventFilter(old)
    filt = _IidTipFilter(viewport)
    viewport.installEventFilter(filt)
    table._iid_tip_filter = filt


# ============================================================
# Dialog utilitas umum
# ============================================================
def info_box(parent, title: str, text: str) -> None:
    from PySide6.QtWidgets import QMessageBox
    QMessageBox.information(parent, title, text)


def warn_box(parent, title: str, text: str) -> None:
    from PySide6.QtWidgets import QMessageBox
    QMessageBox.warning(parent, title, text)


def error_box(parent, title: str, text: str) -> None:
    from PySide6.QtWidgets import QMessageBox
    QMessageBox.critical(parent, title, text)


def ask_yes_no(parent, title: str, text: str,
               default_no: bool = True) -> bool:
    from PySide6.QtWidgets import QMessageBox
    btns = QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(text)
    box.setStandardButtons(btns)
    box.setDefaultButton(QMessageBox.StandardButton.No if default_no
                         else QMessageBox.StandardButton.Yes)
    return box.exec() == QMessageBox.StandardButton.Yes
