"""views/deviasi_view.py — tab 📦 Deviasi GR / 🧩 Deviasi PCS (PySide6).

MIGRASI TANPA PERUBAHAN LOGIKA BISNIS (kontrak §9):
Pivot + baris + CEK + snapshot follow-up dihitung oleh METHOD YANG SAMA
dgn view Tk lama — ``DeviasiEngine`` mengikat fungsi
``DeviasiView._compute_pivot`` / ``_prepare_rows`` (src/ui/deviasi_view.py)
sebagai method headless (pola engine-adapter): satu sumber kebenaran,
tanpa duplikasi formula. View Qt hanya mengganti lapisan RENDER:
QTableView + StockDataFrameModel (virtualized, tanpa cap baris, tanpa
overlay label per sel).

Fitur yang dipertahankan (parity audit):
- Kolom & heading dinamis per H (_col_display_name).
- Filter: KATEGORI, AKTIF/NON, CEK ▾ multi-pilih, ⧩ per kolom, ambang
  ACR/COM/DRASTIS/MANUAL + mode SALDO SISTEM (shared lintas tab GR/PCS).
- TANGGAL H editable di GR; chip read-only di PCS.
- ✓ follow-up + konfirmasi uncheck + sinkronisasi lintas tab.
- Double-click → popup detail (build_popup_rows murni + kartu TEMUAN CEK).
- Sort header (numeric-aware parser Indonesia), ▲▼ analisa lalu-kini,
  CEK: Ringkas/Lengkap, heatmap minus/zero/highlight per sel, warna
  label CEK per baris, resto khusus, zebra.
- Footer status baris · Σ|Deviasi| · CEK n · H.
- ensure_refreshed (lazy) + capture/restore filter state + focus_pair.
"""
from __future__ import annotations

import logging
import math
from collections.abc import Callable
from typing import ClassVar

import pandas as pd
from PySide6.QtCore import QObject, QRect, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.business.cek_filter_base import TANPA_CEK, _cek_segments
from src.business.deviasi_engine import (  # v3.23.26 — label ⧩ ✓
    CHECK_FILTER_OFF,
    CHECK_FILTER_ON,
)
from src.business.deviasi_engine import (
    DeviasiEngineMixin as TkDeviasi,  # v3.23.0 — engine murni (DECOUPLING P1)
)
from src.business.deviasi_popup_rows import build_popup_rows
from src.business.nominal_common import dev_lalu_qty_map

from ..models import StockDataFrameModel
from ..shared import fmt_id
from ..theme import (
    C_BORDER,
    C_HEADER,
    HIGHLIGHT_BG,
    NEG_FG,
    UI_FONT_PX,
    ZERO_FG,
    current_font_px,
)
from ..widgets import (
    Card,
    DataTable,
    EmptyState,
    FlowLayout,
    TableFullscreenHost,
    WLabel,
    _header_font,
    icon_header,
    make_find_button,
    make_sort_menu_button,
)

_LOG = logging.getLogger("stock_monitoring.ui_qt.deviasi")

CHECK_ON, CHECK_OFF = "☑", "☐"

# Warna label CEK — single-source cek_filter (jangan duplikasi).
from src.business.cek_filter_base import CEK_LABEL_COLORS

# Domain label filter CEK ▾ (21 label — parity DeviasiView Tk).
CEK_FILTER_LABELS = tuple(TkDeviasi._CEK_FILTER_LABELS) + (TANPA_CEK,)


# v3.23.17 — HEAT MAP KOLOM RANK (user: "buat heat map pada rank di
# tab deviasi gr dan deviasi pcs"): Rank = peringkat |Deviasi| per grup
# Nama Barang (1 = terbesar). Rank 1 = merah pekat (red-700), memudar
# LINEAR ke tanpa-warna pada rank ≥ 12 (interpolasi RGB red-700 →
# putih; putih murni = None → zebra normal). Nilai '-' (deviasi 0 →
# tanpa peringkat) TIDAK diwarnai. Teks sel tetap warna default.
_RANK_HEAT_START = (0xB9, 0x1C, 0x1C)   # red-700 — rank 1
_RANK_HEAT_SPAN = 11                   # rank 1..12 → t 0..1


def _rank_heat_bg(value, col_name: str):
    """fn(value, colname) → bg hex — heatmap sel kolom Rank (model
    StockDataFrameModel.set_heat_map; None = sel lain / rank tinggi /
    nilai tak-numerik)."""
    if col_name != "Rank":
        return None
    try:
        r = int(float(str(value).strip()))
    except (TypeError, ValueError):
        return None
    if r < 1:
        return None
    t = (r - 1) / _RANK_HEAT_SPAN
    if t >= 1.0:
        return None
    r0, g0, b0 = _RANK_HEAT_START
    return f"#{round(r0 + (255 - r0) * t):02x}" \
           f"{round(g0 + (255 - g0) * t):02x}" \
           f"{round(b0 + (255 - b0) * t):02x}"


def _cek_row_color(cek_raw: str):
    """(fg, bg) baris dari LABEL UTAMA teks CEK mentah — parity tag
    cek_* Tk (fg saja; zebra bg via alternatingRowColors)."""
    first = _cek_segments(cek_raw)[0].strip()
    col = CEK_LABEL_COLORS.get(first)
    return (col, None) if col else (None, None)


class DeviasiEngine:
    """Headless compute engine — method bisnis DIKONGSI dgn Tk view.

    Method di-bind dari class Tk (bukan disalin): _compute_pivot /
    _prepare_rows dkk murni pandas; atribut ``self.*`` yang mereka baca
    (data, tanggal_h, ambang, store, cache) di-set oleh view Qt.
    """

    # --- fungsi compute murni dari class Tk (SATU SUMBER KEBENARAN) ---
    _compute_pivot = TkDeviasi._compute_pivot
    _prepare_rows = TkDeviasi._prepare_rows
    _filtered_pivot = TkDeviasi._filtered_pivot
    # v3.23.9 — varian MURNI (state eksplisit via dict) utk popup ⧩ Qt:
    # engine headless tidak punya _col_sel/_kategori_sel milik view Tk.
    _filtered_pivot_st = TkDeviasi._filtered_pivot_st
    # v3.23.26 — filter kolom ✓ (status centang follow-up) + mask ☑:
    # engine-adapter WAJIB me-bind kedua method mixin ini, jika tidak
    # _prepare_rows/_filtered_pivot_st (ter-bind ke instance adapter)
    # memanggil self._apply_check_state_filter / _followup_check_mask
    # → AttributeError (ditemukan smoke E2E: popup ⧩ kolom ✓ crash).
    _followup_check_mask = TkDeviasi._followup_check_mask
    _apply_check_state_filter = TkDeviasi._apply_check_state_filter
    _default_h_from_data = TkDeviasi._default_h_from_data
    _col_display_name = TkDeviasi._col_display_name
    _legacy_fp_index = TkDeviasi._legacy_fp_index
    _pair_key_index = TkDeviasi._pair_key_index
    _pair_matched_keys = TkDeviasi._pair_matched_keys
    _followup_keys_for = TkDeviasi._followup_keys_for
    # staticmethod WAJIB dibungkus ulang — tanpa ini fungsi plain
    # ter-bind sbg method (self ikut terkirim → TypeError).
    _fp_stable = staticmethod(TkDeviasi._fp_stable)
    _cek_display_text = TkDeviasi._cek_display_text
    _format_col_series = TkDeviasi._format_col_series
    _diag_nominal_kosong = TkDeviasi._diag_nominal_kosong
    _fmt_num = staticmethod(TkDeviasi._fmt_num)
    _fmt_pct = staticmethod(TkDeviasi._fmt_pct)
    _fmt_int = staticmethod(TkDeviasi._fmt_int)
    _fmt_dev_lalu = staticmethod(TkDeviasi._fmt_dev_lalu)
    _parse_num_id = staticmethod(TkDeviasi._parse_num_id)
    _pair_key_parts = staticmethod(TkDeviasi._pair_key_parts)
    _analisa_parse = TkDeviasi._analisa_parse
    _sort_analisa = TkDeviasi._sort_analisa

    # --- konstanta class Tk ---
    COLUMNS = TkDeviasi.COLUMNS
    HIGHLIGHT_COLS = TkDeviasi.HIGHLIGHT_COLS
    HIGHLIGHT_BG = TkDeviasi.HIGHLIGHT_BG
    _CEK_CHECK_LABELS = TkDeviasi._CEK_CHECK_LABELS
    ANALISA_NAIK_TXT = TkDeviasi.ANALISA_NAIK_TXT
    ANALISA_TURUN_TXT = TkDeviasi.ANALISA_TURUN_TXT
    ANALISA_ARAH_TXT = TkDeviasi.ANALISA_ARAH_TXT
    _ANALISA_PCT_RE = TkDeviasi._ANALISA_PCT_RE
    _LALU_TOL_ABS = TkDeviasi._LALU_TOL_ABS
    _LALU_TOL_REL = TkDeviasi._LALU_TOL_REL

    def __init__(self, satuan_mode: str, store) -> None:
        self.satuan_mode = satuan_mode
        self.store = store
        # v3.23.19 — highlight resto konfigurabel (kontrak mixin
        # DeviasiEngineMixin.resto_highlight — default kosong = polos
        # v3.23.17–18); view men-set dari SharedRestoHighlight/config.
        self.resto_highlight: frozenset = frozenset()
        # Atribut yang dibaca method compute (parity __init__ Tk):
        self.data: pd.DataFrame | None = None
        self.in_detail: pd.DataFrame | None = None
        self.tanggal_h = 26
        self.acr_threshold = 80.0
        # v3.23.47 — self.com_ambang DIHAPUS (analisa COM dihapus —
        # engine tak lagi membaca ambang COM).
        self.saldo_sistem_mode = "4217"
        self.saldo_sistem_map: dict = {}
        # v3.23.52 — peta {(resto, barang): [nomor PO, ...]} PO ber-Status
        # 'Menunggu diproses' (dari ctx.po_menunggu_map via load_data) utk
        # baris info 'Status Saat Ini' popup Detail Deviasi. Default kosong
        # = popup tanpa info (perilaku lama — pra-load/pemanggil lama).
        self.po_menunggu_map: dict = {}
        self.manual_ratio = 1.3
        self.drastis_pct = 50.0
        self.cek_ringkas = True
        self.harga_map: dict = {}
        self.konversi_map: dict | None = None
        self._tnum = None
        self._tnum_data = None
        self._ri_bal_cache = None
        self._ri_bal_pairs: frozenset = frozenset()
        self._harga_pair_cache: dict | None = None
        self._aktif_lookup: dict = {}
        self._kategori_lookup: dict = {}
        self._so_source_lookup: dict = {}
        self._cached_pivot = None
        self._cached_h = None
        # Kontainer hasil render (dibaca view Qt):
        self._row_snaps: dict[str, dict] = {}
        self._cek_map: dict[str, str] = {}
        self._cek_disp_map: dict[str, str] = {}
        # Qt selalu mendukung warna per sel (Role) — jangan jalur
        # fallback tag-baris Tk 8.
        self._cell_tags = True
        # Dipakai _pair_key_index dkk via self.store — sudah di atas.


# ============================================================
# Popup detail deviasi (Qt) — data dari build_popup_rows (murni)
# ============================================================
class _PopupGroupedHeader(QHeaderView):
    """v3.23.63 — header DUA TINGKAT khusus popup Detail Deviasi
    (GR & PCS — dialog SHARED `win._dev_popup`, berlaku otomatis utk
    SEMUA entry point: Deviasi GR/PCS · Nominal · Follow Up · Radar).

    Permintaan user: kelompokkan Avg COM di bawah COM dan Avg ACR di
    bawah ACR via grouped/multi-level header TANPA menambah kolom
    data dan TANPA menggabungkan nilai (harian & rata-rata tetap sel
    terpisah):

        |      COM       |      |      ACR       |      |
        | COM  | Avg COM | ACR  | Avg ACR        |  ← tingkat ATAS (induk)

    - Tingkat atas: label induk 'COM' membentang seksi [COM, Avg
      COM]; 'ACR' membentang [ACR, Avg ACR].
    - Tingkat bawah: label anak per kolom (label lama utuh).
    - Kolom di luar grup: label satu-tingkat vertikal-center (paritas
      seksi QSS lama).

    Pendekatan: QHeaderView custom YANG MELUKIS SENDIRI seluruh
    seksi (paintEvent penuh) — komponen KHUSUS popup, dipasang di
    DeviasiDetailDialog saja; DataTable global, FilterHeader ⧩,
      indikator sort, dan header tabel lain TIDAK tersentuh (popup
      memang tanpa funnel/sort — klik netral).

    Sinkron otomatis (by design QHeaderView = bagian dari QTableView):
    - Horizontal scroll: koordinat seksi = sectionViewportPosition
      (koordinat VIEWPORT) → span grup ikut bergeser saat scroll.
    - Resize kolom (drag tepi / auto-fit / dialog resize): geometri
      dibaca ulang tiap paint.
    - Zoom/DPI: tinggi tiap tingkat + padding font diskalakan
      current_font_px (re-eval tiap paint — setFixedHeight sama-nilai
      = no-op, tak ada loop repaint).
    - Kolom anak disembunyikan auto-fit (narrow_hide popup hanya
      'Nomor'/'Nomor PO'): span menyesuaikan anak yang TAMPAK; kedua
      anak hidden → grup tidak dilukis.
    """

    # (label induk, (kolom anak…)) — urutan kolom data TIDAK berubah.
    _GROUPS: ClassVar[tuple[tuple[str, tuple[str, ...]], ...]] = (
        ("COM", ("COM", "Avg COM")),
        ("ACR", ("ACR", "Avg ACR")),
    )

    def __init__(self, table) -> None:
        super().__init__(Qt.Orientation.Horizontal, table)
        self._table = table
        self.setSectionsMovable(False)
        # popup tanpa sort/funnel — klik header netral total
        self.setSectionsClickable(False)
        self.setSortIndicatorShown(False)
        self.setStretchLastSection(True)
        self.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)

    # ------------------------------------------------------------
    # Geometri (dipakai paint + regression test v3.23.63)
    # ------------------------------------------------------------
    def _band_px(self) -> int:
        """Tinggi SATU tingkat header (px, skala zoom font)."""
        fm = QFontMetrics(_header_font())
        k = current_font_px() / UI_FONT_PX
        return max(22, round(fm.height() + 10 * k))

    def _col_names(self) -> list[str]:
        m = self.model()
        if m is None:
            return []
        return [str(m.headerData(i, Qt.Orientation.Horizontal,
                                 Qt.ItemDataRole.DisplayRole) or "")
                for i in range(self.count())]

    def group_span(self, name: str) -> tuple[int, int, int] | None:
        """(x1, x2, tinggi_band) span induk ``name`` di koordinat VIEWPORT.

        None bila grup tidak ada / seluruh anak tersembunyi. Koordinat
        viewport → otomatis ikut scroll horizontal."""
        kids = next((k for _p, k in self._GROUPS if _p == name), None)
        if kids is None:
            return None
        first = last = -1
        for i, cname in enumerate(self._col_names()):
            if cname in kids and not self.isSectionHidden(i):
                if first < 0:
                    first = i
                last = i
        if first < 0:
            return None
        x1 = self.sectionViewportPosition(first)
        x2 = (self.sectionViewportPosition(last)
              + self.sectionSize(last))
        return (x1, x2, self._band_px())

    # ------------------------------------------------------------
    # Painting
    # ------------------------------------------------------------
    def paintEvent(self, _event) -> None:
        band = self._band_px()
        # v3.23.63 — tinggi header mengikuti zoom font; set nilai sama
        # = no-op (stabil, tanpa loop repaint).
        if self.height() != band * 2:
            self.setFixedHeight(band * 2)
        painter = QPainter(self.viewport())
        painter.setClipRect(self.viewport().rect())
        f = _header_font()
        painter.setFont(f)
        fm = QFontMetrics(f)
        k = current_font_px() / UI_FONT_PX
        pad = max(4, round(8 * k))
        h = self.height()
        border = QPen(QColor(C_BORDER))
        border.setWidth(1)
        names = self._col_names()

        def _draw(text: str, rect: QRect, align) -> None:
            if rect.width() <= 2 * pad:
                return
            avail = rect.width() - 2 * pad
            txt = fm.elidedText(
                text, Qt.TextElideMode.ElideRight, max(8, avail))
            painter.drawText(rect.adjusted(pad, 0, -pad, 0),
                              int(align), txt)

        # 1) tiap seksi: bg + border + label (anak grup → band bawah)
        for i, name in enumerate(names):
            if self.isSectionHidden(i):
                continue
            x = self.sectionViewportPosition(i)
            w = self.sectionSize(i)
            rect = QRect(x, 0, w, h)
            painter.fillRect(rect, QColor("#f8fafc"))
            painter.setPen(border)
            painter.drawLine(rect.topRight(), rect.bottomRight())
            painter.drawLine(rect.bottomLeft(), rect.bottomRight())
            painter.setPen(QColor(C_HEADER))
            in_group = any(name in kids for _p, kids in self._GROUPS)
            if in_group:
                child = QRect(x, band, w, h - band)
                _draw(name, child,
                      Qt.AlignmentFlag.AlignLeft
                      | Qt.AlignmentFlag.AlignVCenter)
            else:
                _draw(name, rect,
                      Qt.AlignmentFlag.AlignLeft
                      | Qt.AlignmentFlag.AlignVCenter)

        # 2) tingkat ATAS: label induk + garis pemisah tingkat + border
        #    bawah span (dilukis SETELAH seksi supaya span menimpa bg
        #    anak dengan rapi; teks induk center).
        for parent, kids in self._GROUPS:
            first = last = -1
            for i, cname in enumerate(names):
                if cname in kids and not self.isSectionHidden(i):
                    if first < 0:
                        first = i
                    last = i
            if first < 0:
                continue
            x1 = self.sectionViewportPosition(first)
            x2 = (self.sectionViewportPosition(last)
                  + self.sectionSize(last))
            span = QRect(x1, 0, x2 - x1, band)
            painter.setPen(QColor(C_HEADER))
            _draw(parent, span,
                  Qt.AlignmentFlag.AlignHCenter
                  | Qt.AlignmentFlag.AlignVCenter)
            # garis pemisah tingkat atas↔bawah + penutup span
            painter.setPen(border)
            painter.drawLine(span.bottomLeft(), span.bottomRight())


class DeviasiDetailDialog(QDialog):
    """Popup detail pasangan per Tanggal (parity DeviasiPopup Tk).

    - Kartu TEMUAN CEK: satu baris per segmen, warna palet label.
    - Tabel per tanggal: SO/Saldo Akhir/Deviasi/COM/ACR/IN/BM/Nomor/PO.
    - Baris H amber; ⚑ tanggal shift (mark_tgl) amber kuat.
    """

    # v3.23.63 — URUTAN GRUP KONTIGU (grouped header): anak COM &
    # Avg COM bersebelahan, lalu ACR & Avg ACR — sesuai mockup user
    # (| COM | | ACR | | / | COM | Avg COM | ACR | Avg ACR |).
    # Jumlah kolom TETAP 12; kolom lain posisinya tetap (Tanggal · SO ·
    # Saldo Akhir · Deviasi di depan; IN · Barang Masuk · Nomor · Nomor
    # PO di belakang) — hanya intra-grup ACR↔Avg COM yang bertukar
    # tempat agar tiap induk membentang dua anak YANG BERSEBELAHAN.
    # Engine build_popup_rows TIDAK disentuh (reorder hanya lapisan
    # display df[_POPUP_COLS]).
    _POPUP_COLS: ClassVar[list[str]] = [
        "Tanggal", "SO", "Saldo Akhir", "Deviasi", "COM", "Avg COM",
        "ACR", "Avg ACR", "IN", "Barang Masuk", "Nomor", "Nomor PO"]

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Detail Deviasi")
        self.resize(1000, 620)
        self.setModal(False)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)
        self._title = WLabel("")
        self._title.setStyleSheet(
            "font-weight: 700; font-size: 14px; border: none;")
        lay.addWidget(self._title)
        self._cek_card = Card()
        lay.addWidget(self._cek_card)
        self._cek_card.hide()
        from ..widgets import DataTable as _DT
        self._table = _DT()
        # v3.23.63 — GROUPED HEADER COM/ACR (permintaan user: kelompokkan
        # Avg COM di bawah COM, Avg ACR di bawah ACR — tanpa menambah
        # kolom data & tanpa menggabungkan nilai): header khusus popup
        # dipasang menggantikan FilterHeader bawaan DataTable (popup
        # memang TANPA funnel ⧩ & sort — FilterHeader idle; tabel lain
        # di seluruh aplikasi tidak tersentuh). QTableView.setHorizontal-
        # Header mengambil ownership header baru + membuang header lama
        # (Qt) — tanpa deleteLater manual (double-free RuntimeError).
        self._gheader = _PopupGroupedHeader(self._table)
        self._table.setHorizontalHeader(self._gheader)
        lay.addWidget(self._table, 1)
        foot = QHBoxLayout()
        self._foot = QLabel("")
        self._foot.setObjectName("hint")
        self._foot.setWordWrap(True)
        foot.addWidget(self._foot, 1)
        self._btn_followup = QPushButton("＋ Tambah ke Follow Up")
        self._btn_followup.clicked.connect(self._on_followup_clicked)
        self._btn_followup.hide()
        foot.addWidget(self._btn_followup)
        btn_close = QPushButton("Tutup (Esc)")
        btn_close.clicked.connect(self.close)
        foot.addWidget(btn_close)
        lay.addLayout(foot)
        self._followup_action = None
        self._followup_generation = 0

    def set_followup_state(self, label: str | None,
                           action: Callable | None = None,
                           enabled: bool = False,
                           tooltip: str = "") -> None:
        """Atur tombol Follow Up; None menyembunyikan tombol."""
        self._followup_action = action
        if label is None:
            self._btn_followup.hide()
            self._btn_followup.setEnabled(False)
            self._btn_followup.setToolTip("")
            return
        self._btn_followup.setText(str(label))
        self._btn_followup.setToolTip(str(tooltip or ""))
        self._btn_followup.setEnabled(bool(enabled and callable(action)))
        self._btn_followup.show()

    def _on_followup_clicked(self) -> None:
        action = self._followup_action
        if not callable(action):
            return
        self._btn_followup.setEnabled(False)
        try:
            added = bool(action())
        except Exception as exc:
            _LOG.exception("Nominal Deviasi: gagal menambahkan Follow Up")
            self.set_followup_state(
                "⚠ Gagal menambahkan", tooltip=str(exc))
            return
        self.set_followup_state(
            "✓ Ditambahkan ke Follow Up" if added
            else "✓ Sudah di Follow Up")

    def show_detail(self, title: str, rows: pd.DataFrame, h_label: str,
                    cek_text: str | None, mark_tgl=None,
                    followup_label: str | None = None,
                    followup_action: Callable | None = None,
                    followup_enabled: bool = False,
                    followup_tooltip: str = "") -> None:
        self._followup_generation += 1
        self.set_followup_state(
            followup_label, followup_action,
            followup_enabled, followup_tooltip)
        self.setWindowTitle(title)
        self._title.setText(title)
        # --- kartu TEMUAN CEK (parity v3.20.0) ----------------------
        while self._cek_card._lay.count():
            item = self._cek_card._lay.takeAt(0)
            w = item.widget() if item.widget() else None
            if w is not None:
                w.deleteLater()
        # v3.23.5 — split paren-aware (parity engine _cek_segments):
        # label 'Beda dari Resto Lain (… · …)' satu chip UTUH, badge
        # count akurat (dulu terbelah 2 chip palsu).
        segs = [s.strip() for s in _cek_segments(cek_text)
                if s.strip()] if cek_text else []
        if segs:
            head = QLabel("TEMUAN CEK")
            head.setObjectName("cardTitle")
            self._cek_card.add(head)
            from src.business.cek_filter_base import _cek_segment_color
            for seg in segs:
                col = _cek_segment_color(seg) or "#475569"
                chip = QLabel(seg)
                chip.setStyleSheet(
                    f"color: {col}; font-weight: 600; background: "
                    f"#f8fafc; border-radius:"
                    " 4px; padding: 2px 8px; border: none;")
                chip.setWordWrap(True)
                self._cek_card.add(chip)
            self._cek_card.show()
        else:
            self._cek_card.hide()
        # --- tabel per tanggal -------------------------------------
        model: StockDataFrameModel = self._table.model_()
        model.set_highlights([])  # reset
        if rows is None or rows.empty:
            model.set_dataframe(pd.DataFrame(columns=self._POPUP_COLS))
            self._foot.setText("Tidak ada baris data pasangan ini.")
        else:
            df = rows.copy()
            df["__iid"] = [f"r{i}" for i in range(len(df))]
            # Highlight baris H + mark_tgl (parity popup Tk):
            # baris H → amber lembut; baris tgl shift → amber kuat ⚑.
            # AUDIT FIX: buang dead-code hl_h; bandingkan SETELAH
            # prefiks ⚑ dibuang (dulu 'FLAG 23' != '23' → latar
            # amber kuat tanggal-kejadian tak pernah muncul).
            def _row_bg(rec: dict) -> tuple:
                tgl = str(rec.get("Tanggal", ""))
                if tgl.startswith("⚑"):
                    tgl = tgl.lstrip("⚑ ").strip()
                if mark_tgl is not None and tgl == str(mark_tgl):
                    return (None, "#FDE68A")
                if bool(h_label) and tgl == h_label:
                    return (None, HIGHLIGHT_BG)
                return (None, None)
            model.set_row_colors(_row_bg)
            # Nomor tgl shift diberi prefiks ⚑ (parity v3.18.5)
            if mark_tgl is not None:
                df["Tanggal"] = [
                    f"⚑ {t}" if str(t) == str(mark_tgl) else str(t)
                    for t in df["Tanggal"]]
            df = df[[c for c in self._POPUP_COLS + ["__iid"]
                     if c in df.columns]]
            model.set_row_key_column("__iid")
            model.set_numeric_columns(
                ["SO", "Saldo Akhir", "Deviasi", "COM", "ACR",
                 "Avg COM", "Avg ACR", "IN", "Barang Masuk"])
            self._table.set_dataframe(
                df, visible_cols=self._POPUP_COLS,
                narrow_hide=["Nomor", "Nomor PO"])
            foot_bits = []
            if h_label:
                foot_bits.append(f"Baris Tanggal H = {h_label} (latar amber)")
            if mark_tgl is not None:
                foot_bits.append("⚑ tanggal kejadian shift (latar amber "
                                 "kuat)")
            # v3.23.5 — AUDIT FIX 1-d#4: footer median d & gap + hari
            # valid (parity popup Tk v3.13.0(6)/v3.11.9 — bukti label
            # CEK 'COM Tinggi/Rendah' terbaca dari popup PRODUKSI;
            # build_popup_rows sudah menghitung & mengekspos
            # attrs['med_d']/['d_h']/['avg_h']/['avg_days']).
            _attrs = getattr(rows, "attrs", None) or {}

            def _n(v):
                try:
                    v = float(v)
                except (TypeError, ValueError):
                    return str(v)
                return fmt_id(v, 1) if v != int(v) else fmt_id(v, 0)

            _avg_h = _attrs.get("avg_h")
            _avg_days = _attrs.get("avg_days")
            if _avg_h is not None and _avg_days is not None:
                try:
                    foot_bits.append(
                        f"rata-rata tgl 1–{int(_avg_h) - 1}: "
                        f"{int(_avg_days)} hari valid")
                except (TypeError, ValueError):
                    pass
            # v3.23.47 — footer median d(H) vs median DIHAPUS (bukti
            # label CEK 'COM Tinggi/Rendah' — analisa COM dihapus total
            # atas permintaan user; attrs med_d/d_h tak lagi diekspos).
            self._foot.setText(" · ".join(foot_bits))
        self.show()
        self.raise_()


def show_deviasi_popup_qt(parent, data: pd.DataFrame, nama_barang: str,
                           nama_resto: str, satuan: str | None = None,
                           h: int | None = None,
                           saldo_sistem_map: dict | None = None,
                           saldo_sistem_mode: str = "4217",
                           mark_tgl=None, cek_text=None,
                           po_menunggu_map: dict | None = None,
                           followup_label: str | None = None,
                           followup_action: Callable | None = None,
                           followup_enabled: bool = False,
                           followup_tooltip: str = "") -> DeviasiDetailDialog:
    """Buka popup detail (parity show_deviasi_popup Tk — data murni
    build_popup_rows, TANPA widget Tk).

    v3.23.52 — param ``po_menunggu_map`` (peta nomor PO 'Menunggu
    diproses' dari ctx — SATU mekanisme Rekap Selisih IN): diteruskan
    ke build_popup_rows → baris info 'Status Saat Ini ⏳ Menunggu:
    PO.xxx' paling bawah popup. None → popup TANPA baris info (default
    fungsi tetap — jalur pemanggil lama/test).

    v3.23.55 — DEEP AUDIT FIX F1 (KONSISTENSI POPUP SHARED): popup ini
    adalah SATU dialog yang DI-CACHE di window utama (win._dev_popup)
    dan dipakai ulang lintas tab (Deviasi GR/PCS · Nominal per-resto
    drill-down + Saldo Minus · Follow Up · Radar). SEMUA view produksi
    kini meneruskan ``po_menunggu_map`` dari ctx supaya konten pasangan
    IDENTIK dari entry point mana pun dibuka (dulu hanya tab Deviasi
    GR/PCS yang meneruskan — gap integrasi PR #42: drill-down Nominal
    v3.23.53 membuka popup INI tanpa peta → baris info muncul-hilang
    tergantung jalur buka). Pasangan tanpa PO menunggu / peta kosong →
    tampilan PERSIS seperti sebelumnya (rule v3.23.52 tak berubah)."""
    title = f"{nama_barang} — {nama_resto}"
    if satuan:
        title += f"  ({satuan})"
    rows = build_popup_rows(data, nama_barang, nama_resto, satuan=satuan,
                            h=h, saldo_sistem_map=saldo_sistem_map,
                            saldo_sistem_mode=saldo_sistem_mode,
                            po_menunggu_map=po_menunggu_map)
    from src.business.deviasi_popup_rows import _fmt_tanggal
    h_label = _fmt_tanggal(h) if h is not None else ""
    dlg = getattr(parent, "_dev_popup", None)
    if dlg is None:
        dlg = DeviasiDetailDialog(parent)
        parent._dev_popup = dlg
    dlg.show_detail(
        title, rows, h_label, cek_text, mark_tgl=mark_tgl,
        followup_label=followup_label,
        followup_action=followup_action,
        followup_enabled=followup_enabled,
        followup_tooltip=followup_tooltip)
    return dlg


def build_nominal_followup_snapshot(
        data: pd.DataFrame, nama_barang: str, nama_resto: str,
        satuan: str | None, *, h: int, in_detail: pd.DataFrame | None,
        harga_map: dict, konversi_map: dict | None,
        saldo_sistem_map: dict, saldo_sistem_mode: str,
        lalu_df: pd.DataFrame | None, shared_pivot_cache,
        acr_threshold: float, manual_ratio: float, drastis_pct: float,
        cek_ringkas: bool, resto_highlight) -> dict | None:
    """Build a canonical Follow Up snapshot using the Deviasi engine.

    Called in a worker; it does not mutate a UI view or widget.
    """
    if data is None or data.empty or h is None:
        return None

    h = int(h)
    satuan_key = str(satuan or "").strip()
    satuan_mode = "GR" if satuan_key.upper() == "GR" else "PCS"
    engine = DeviasiEngine(satuan_mode, None)
    engine.data = data
    engine.in_detail = in_detail
    engine.tanggal_h = h
    engine.acr_threshold = float(acr_threshold)
    engine.saldo_sistem_mode = str(saldo_sistem_mode or "4217")
    engine.saldo_sistem_map = saldo_sistem_map or {}
    engine.harga_map = harga_map or {}
    engine.konversi_map = konversi_map
    engine.manual_ratio = float(manual_ratio)
    engine.drastis_pct = float(drastis_pct)
    engine.cek_ringkas = bool(cek_ringkas)
    engine.resto_highlight = resto_highlight or frozenset()

    if lalu_df is not None and not lalu_df.empty:
        lalu_map, lalu_label = dev_lalu_qty_map(lalu_df, h=h)
    else:
        lalu_map, lalu_label = {}, None

    cache = shared_pivot_cache
    if cache is None:
        pivot = engine._compute_pivot(data, h, lalu_map, lalu_label)
    else:
        with cache.lock:
            pivot = cache.get(data, h, lalu_df)
            if pivot is None:
                epoch = cache.epoch
                pivot = engine._compute_pivot(data, h, lalu_map, lalu_label)
                if pivot is not None and not cache.put(
                        data, h, pivot, lalu_df, epoch=epoch):
                    return None

    if pivot is None or pivot.empty:
        return None
    engine._cached_pivot = pivot
    engine._cached_h = h
    payload = engine._prepare_rows({
        "col_sel": {},
        "tanggal_h": h,
        "kategori": None,
        "aktif": None,
        "cek": None,
        "resto_hl": False,
    })
    snapshots = payload.get("row_snaps") or {}
    target = engine._pair_key_parts({
        "resto": nama_resto,
        "barang": nama_barang,
        "satuan": satuan_key,
    })
    matches = [
        snap for snap in snapshots.values()
        if engine._pair_key_parts(snap) == target
    ]
    if len(matches) != 1:
        return None
    return dict(matches[0])


# ============================================================
# CEK ▾ multi-select (parity CekFilterBar Tk)
# ============================================================
class CekFilterMenu(QWidget):

    def __init__(self, on_change: Callable[[set[str] | None], None],
                 parent=None, labels: list[str] | None = None) -> None:
        super().__init__(parent, Qt.WindowType.Popup)
        self._on_change = on_change
        self.setWindowTitle("Filter CEK")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(6)
        lbl = QLabel("Filter CEK (match salah-satu segmen)")
        lbl.setStyleSheet("font-weight: 600;")
        lay.addWidget(lbl)
        self._list = QListWidget()
        self._list.setMaximumHeight(360)
        # v3.23.17 — daftar label DINAMIS dari data (user: "jika misal
        # filter pada kolom CEK 'Tanpa Sistem' aku klik tidak ada muncul
        # data maka filter 'Tanpa Sistem' tidak perlu ditampilkan. ini
        # juga berlaku global") — dulu STATIS CEK_FILTER_LABELS (21
        # label + tanpa CEK): label tanpa baris tetap ditawarkan → klik
        # = tabel kosong. labels=None → statis lama (kompatibilitas).
        for lab in (labels if labels is not None
                    else CEK_FILTER_LABELS):
            it = QListWidgetItem(lab)
            it.setFlags(Qt.ItemFlag.ItemIsEnabled
                        | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Unchecked)
            col = CEK_LABEL_COLORS.get(lab)
            if col:
                it.setForeground(Qt.GlobalColor.white)
                it.setBackground(Qt.GlobalColor.transparent)
                # warna teks via data — list widget memakai foreground
                from PySide6.QtGui import QColor
                it.setForeground(QColor(col))
            self._list.addItem(it)
        lay.addWidget(self._list)
        row = QHBoxLayout()
        b_reset = QPushButton("Reset")
        b_reset.clicked.connect(self._reset)
        row.addWidget(b_reset)
        b_ok = QPushButton("Selesai ✓")
        b_ok.setObjectName("accent")
        b_ok.clicked.connect(self._apply_and_close)
        row.addWidget(b_ok)
        lay.addLayout(row)

    def _reset(self) -> None:
        for i in range(self._list.count()):
            self._list.item(i).setCheckState(Qt.CheckState.Unchecked)
        self._on_change(None)
        # v3.23.9 — parity Tk `_reset` (withdraw): Reset MENUTUP popup.
        # Dulu tetap terbuka → 'Selesai ✓' berikutnya menerapkan ulang
        # nilai sama = refresh ganda (audit interaksi CEK ▾).
        self.close()

    def _apply_and_close(self) -> None:
        sel = set()
        for i in range(self._list.count()):
            it = self._list.item(i)
            if it.checkState() == Qt.CheckState.Checked:
                sel.add(it.text())
        self._on_change(sel if sel else None)
        self.close()


class CekFilterButton(QPushButton):
    """Tombol 'CEK ▾' + popup multi-pilih.

    v3.23.17 — labels_provider () -> list[str] | None: daftar label
    ditawarkan dari DATA aktif (label yang TIDAK ada barisnya
    disembunyikan — user: "jika misal filter pada kolom CEK 'Tanpa
    Sistem' aku klik tidak ada muncul data maka filter 'Tanpa Sistem'
    tidak perlu ditampilkan"); None/tanpa provider = daftar statis
    lama."""

    def __init__(self, on_change, parent=None,
                 labels_provider: Callable[[], list[str] | None] | None
                 = None) -> None:
        super().__init__("CEK ▾", parent)
        self.setToolTip("Filter baris ber-label CEK (multi-pilih, "
                        "match SALAH SATU segmen — hanya label yang "
                        "ada di data)")
        self._on_change = on_change
        self._labels_provider = labels_provider
        self._sel: set[str] | None = None
        self.clicked.connect(self._open)

    def _open(self) -> None:
        try:
            labels = (self._labels_provider()
                      if self._labels_provider is not None else None)
        except Exception:
            labels = None
        menu = CekFilterMenu(self._commit, self,
                             labels=labels)
        # v3.23.46 — AUDIT DEEP FIX: popup dihapus saat tertutup (dulu
        # tiap klik CEK ▾ membocorkan satu widget popup tersembunyi
        # ber-anak tombol — pola _HeaderFilterMenu._open_hf_menu).
        # _reset/_apply_and_close hanya close() → WA_DeleteOnClose yang
        # menuntaskan; klik-luar (Qt.Popup auto-close) juga terhapus.
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        # pra-centang seleksi aktif
        if self._sel:
            for i in range(menu._list.count()):
                it = menu._list.item(i)
                if it.text() in self._sel:
                    it.setCheckState(Qt.CheckState.Checked)
        menu.adjustSize()
        glob = self.mapToGlobal(self.rect().bottomLeft())
        menu.move(glob)
        menu.show()

    def _commit(self, sel) -> None:
        # v3.23.9 — idempoten (parity ⧩ popup kontrak apply-sekali):
        # seleksi tak berubah → TIDAK memicu refresh ulang (dulu buka
        # popup lalu 'Selesai' tanpa mengubah apa pun = refresh sia-sia;
        # Reset lalu Selesai = refresh 2×).
        new = set(sel) if sel else None
        old = set(self._sel) if self._sel else None
        self._sel = new
        n = len(new) if new else 0
        self.setText(f"CEK ▾ ({n})" if n else "CEK ▾")
        if new == old:
            return
        self._on_change(new)


# ============================================================
# VIEW UTAMA
# ============================================================
# v3.23.6 — AUDIT RESPONSIVENESS: cache combo DIBAGI antar view GR & PCS
# (keduanya menghitung dari append1 yang SAMA — string ops SATUAN+
# KATEGORI 120k-900k baris dulu dihitung 2× terpisah, profil 120k:
# GR 139ms + PCS 377ms). Simpan 2 dataset terakhir (id+len sebagai
# kunci — guard objek baru tak sengaja reuse id).
_KATVAL_CACHE: dict = {}   # (id(data), len(data)) -> (sat_norm, kat_norm, kat_raw)
_KATVAL_KEEP = 2


def _katval_shared(data):
    """SATUAN ternormalisasi + KATEGORI (ternormalisasi & mentah) dari
    ``data`` — dihitung SEKALI per dataset, dipakai bersama GR & PCS
    (hasil identik dengan perhitungan per-view lama: dropna/strip
    sebelum/sesudah mask satuan menghasilkan himpunan nilai sama)."""
    if data is None:
        return None, None, None
    key = (id(data), len(data))
    hit = _KATVAL_CACHE.get(key)
    if hit is not None:
        return hit
    sat = (data["SATUAN"].astype(str).str.strip().str.upper()
           if "SATUAN" in data.columns else None)
    kat_raw = data["KATEGORI"] if "KATEGORI" in data.columns else None
    kat_norm = (kat_raw.dropna().astype(str).str.strip()
                if kat_raw is not None else None)
    _KATVAL_CACHE[key] = (sat, kat_norm, kat_raw)
    if len(_KATVAL_CACHE) > _KATVAL_KEEP:
        _KATVAL_CACHE.pop(next(iter(_KATVAL_CACHE)))
    return sat, kat_norm, kat_raw


class DeviasiViewQt(QWidget):
    """Tab 📦 Deviasi GR / 🧩 Deviasi PCS — render Qt, compute Tk-shared."""

    def __init__(self, ctx, satuan_mode: str = "GR",
                 h_editable: bool = True, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.satuan_mode = satuan_mode
        self.h_editable = h_editable and satuan_mode == "GR"
        self._dirty = False
        # v3.23.38 — LAZY TABS: dataset baru MENUNDA sampai tab pertama
        # kali dibuka (on_shown) bila view tersembunyi (master-prompt
        # audit §3). Dulu GR+PCS keduanya compute penuh pasca pipeline
        # meski tab tak pernah dibuka (profil 300k: bagian terbesar
        # rantai 4,3s set_dataset).
        self._pending_load = False
        self._busy = False
        self._pending = False
        self._worker = None
        self._running = False
        self._col_sel: dict[str, list | None] = {}
        # v3.23.26 — filter ★ Resto Highlight (tombol kartu Filter):
        # True = hanya baris ber-resto highlight (st["resto_hl"]).
        self._hl_only: bool = False
        # v3.23.4 — cache nilai combo kategori (profil 900k: 86% waktu
        # filter refresh = string ops pandas 5,4jt elemen utk membangun
        # ulang nilai combo yang TIDAK berubah antar refresh).
        # Key: identitas objek DataFrame + satuan_mode. Invalidasi:
        # load_data (objek baru), kategori manual (mutasi in-place —
        # on_kategori_manual_changed), ganti satuan mode (key beda).
        self._kat_cache_df: pd.DataFrame | None = None
        self._kat_cache_mode: str | None = None
        self._kat_cache_vals: tuple[list[str], bool] = ([], False)
        self._kategori_sel: str | None = None
        self._aktif_sel: str | None = None
        self._cek_sel: set[str] | None = None
        self._pending_focus: tuple | None = None
        self._fullscreen_dlg = None
        # v3.23.45 — helper layar penuh reusable (master-prompt §6A);
        # tabel dibuat DI BAWAH → widget_fn lazy-resolve self._table.
        self._fs_host = TableFullscreenHost(
            self,
            lambda: getattr(self, "_table", None),
            lambda: f"Deviasi {self.satuan_mode}")
        # v3.23.46 — AUDIT DEEP FIX: sinkron _fullscreen_dlg di SEMUA
        # jalur tutup layar penuh. Dulu hanya _toggle_fullscreen/
        # _close_fullscreen yang men-sync — tutup via Escape/✕ jendela/
        # tombol ⤢ Kembali (finished → _restore) membiarkan atribut
        # basi non-None (kontrak "dialog aktif/None" dilanggar; test
        # lama G3 & pemanggil membaca nilai basi).
        self._fs_host.finished.connect(self._on_fs_finished)
        self._lalu_provider: Callable[[], pd.DataFrame | None] | None = None

        # Engine compute (method Tk terikat; store = follow-up bersama)
        self.engine = DeviasiEngine(satuan_mode, ctx.followup_store)
        # Shared state (lintas GR/PCS/Radar — sumber kebenaran sama dgn Tk)
        self._shared_h = ctx.shared_h
        self._shared_acr = ctx.shared_acr
        self._shared_saldo = ctx.shared_saldo_mode
        self._shared_drastis = ctx.shared_drastis
        self._shared_manual = ctx.shared_manual
        self._shared_cek = ctx.shared_cek_ringkas
        self._shared_kategori = ctx.shared_kategori
        self._shared_cache = ctx.shared_pivot_cache
        # v3.23.19 — highlight resto konfigurabel (config.json
        # 'RestoHighlight' — dipilih user tab ⚙️ Config): singleton bersama
        # GR/PCS — perubahan (Terapkan di Config) → engine.resto_highlight
        # + re-render kedua tab (engine dibuat di atas → aman di-set).
        self._shared_resto_hl = ctx.shared_resto_highlight
        self.engine.resto_highlight = self._shared_resto_hl.value
        self.engine.tanggal_h = self._shared_h.h
        self.engine.acr_threshold = self._shared_acr.pct
        self.engine.saldo_sistem_mode = self._shared_saldo.mode
        self.engine.drastis_pct = self._shared_drastis.pct
        self.engine.manual_ratio = self._shared_manual.val
        self.engine.cek_ringkas = self._shared_cek.on
        self._load_depth = 0
        for singleton, cb in (
                (self._shared_h, self._on_shared_h_changed),
                (self._shared_acr, self._on_shared_acr_changed),
                (self._shared_saldo, self._on_shared_saldo_changed),
                (self._shared_drastis, self._on_shared_drastis_changed),
                (self._shared_manual, self._on_shared_manual_changed),
                (self._shared_cek, self._on_shared_cek_mode_changed),
                (self._shared_kategori, self._on_shared_kategori_changed),
                (self._shared_resto_hl,
                 self._on_shared_resto_hl_changed)):
            singleton.subscribe(cb)

        self._build_ui()
        self._show_empty()
        ctx.data_ready.connect(self._on_data_ready)
        ctx.followup_changed.connect(self._on_followup_changed)
        ctx.lalu_file_changed.connect(self.on_lalu_file_changed)

    # ============================================================
    # UI
    # ============================================================
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        # --- kartu FILTER -----------------------------------------
        self._filter_card = Card()
        fl = self._filter_card._lay
        fl.setSpacing(8)
        head = icon_header(
            "Filter", "funnel",
            tooltip="Filter tampilan tabel (ambang memicu hitung ulang "
                    "pivot — dibagi dgn tab satuan-saudara)")
        fl.addWidget(head)
        # v3.23.6 — AUDIT UI: baris filter me-wrap saat sempit (dulu
        # total minimum-width > lebar window → widget saling menimpa;
        # audit before: overlap 'Apply H'/'CEK ▾' di 1024-1366px).
        grid = FlowLayout(spacing=8)

        # TANGGAL H (editable di GR; chip di PCS)
        if self.h_editable:
            grid.addWidget(QLabel("TANGGAL H"))
            self._h_edit = QLineEdit(str(self.engine.tanggal_h))
            self._h_edit.setFixedWidth(56)
            self._h_edit.setToolTip(
                "Tanggal analisa H (1-31). Enter/Apply → recompute.")
            self._h_edit.returnPressed.connect(self._apply_h)
            grid.addWidget(self._h_edit)
            self._h_apply = QPushButton("Apply H")
            self._h_apply.clicked.connect(self._apply_h)
            grid.addWidget(self._h_apply)
        else:
            grid.addWidget(QLabel("TANGGAL H"))
            self._h_chip = QLabel(f"· {self.engine.tanggal_h} (atur di 📦 "
                                  "Deviasi GR)")
            self._h_chip.setObjectName("muted")
            grid.addWidget(self._h_chip)
        grid.addSpacing(10)

        grid.addWidget(QLabel("KATEGORI"))
        self._cb_kategori = QComboBox()
        self._cb_kategori.setMinimumWidth(180)
        self._cb_kategori.currentIndexChanged.connect(self._on_kategori)
        grid.addWidget(self._cb_kategori)
        grid.addWidget(QLabel("AKTIF/NON"))
        self._cb_aktif = QComboBox()
        self._cb_aktif.addItems(["Semua", "AKTIF", "NON AKTIF", "(Kosong)"])
        self._cb_aktif.currentIndexChanged.connect(self._on_aktif)
        grid.addWidget(self._cb_aktif)
        self._cek_btn = CekFilterButton(
            self._on_cek_filter, labels_provider=self._cek_filter_labels)
        grid.addWidget(self._cek_btn)
        # v3.23.26 — FILTER RESTO HIGHLIGHT (user: "pada fitur highlight
        # resto itu kan hanya mewarnai resto nya nah sekarang buat jadi
        # bisa difilter juga dong pada tab devaisi pcs dan tab deviasi
        # gr. Filter resto Highligth"): toggle ★ = tampilkan HANYA
        # baris ber-resto highlight (set kartu Highlight Resto tab ⚙️
        # Config); pewarnaan sel Resto amber TETAP hidup (tak tersentuh).
        self._btn_hl = QPushButton("★ Resto Highlight")
        self._btn_hl.setCheckable(True)
        self._btn_hl.setToolTip(
            "Filter: tampilkan HANYA baris resto yang di-highlight "
            "(set resto kartu 'Highlight Resto' tab ⚙️ Config — sel "
            "Resto berlatar amber). Nonaktif = semua baris tampil, "
            "highlight warna tetap hidup.")
        self._btn_hl.toggled.connect(self._on_hl_toggle)
        grid.addWidget(self._btn_hl)
        grid.addSpacing(10)

        grid.addWidget(QLabel("AMBANG ACR"))
        self._spin_acr = QDoubleSpinBox()
        self._spin_acr.setRange(1, 200)
        self._spin_acr.setDecimals(0)
        self._spin_acr.setValue(self.engine.acr_threshold)
        self._spin_acr.setToolTip("Ambang ACR to BOM (% ×BOM)")
        self._spin_acr.editingFinished.connect(self._on_acr_change)
        grid.addWidget(self._spin_acr)
        # v3.23.47 — spinbox AMBANG COM DIHAPUS bersama analisa COM
        # (permintaan user).
        grid.addWidget(QLabel("SALDO SISTEM"))
        self._cb_saldo = QComboBox()
        self._cb_saldo.addItems(["42.17", "Pivot"])
        self._cb_saldo.setCurrentIndex(
            0 if self.engine.saldo_sistem_mode == "4217" else 1)
        self._cb_saldo.currentIndexChanged.connect(self._on_saldo_change)
        grid.addWidget(self._cb_saldo)
        grid.addWidget(QLabel("AMBANG DRASTIS ±"))
        self._spin_drastis = QDoubleSpinBox()
        self._spin_drastis.setRange(5, 95)
        self._spin_drastis.setValue(self.engine.drastis_pct)
        self._spin_drastis.editingFinished.connect(self._on_drastis_change)
        grid.addWidget(self._spin_drastis)
        grid.addWidget(QLabel("AMBANG MANUAL"))
        self._spin_manual = QDoubleSpinBox()
        self._spin_manual.setRange(1.05, 5.0)
        self._spin_manual.setSingleStep(0.05)
        self._spin_manual.setDecimals(2)
        self._spin_manual.setValue(self.engine.manual_ratio)
        self._spin_manual.editingFinished.connect(self._on_manual_change)
        grid.addWidget(self._spin_manual)
        grid.addStretch(1)
        self._btn_reset = QPushButton("✕ Reset Filter")
        self._btn_reset.clicked.connect(self._reset_filter)
        grid.addWidget(self._btn_reset)
        fl.addLayout(grid)
        self._legend = QLabel("")
        self._legend.setObjectName("hint")
        self._legend.setWordWrap(True)
        fl.addWidget(self._legend)
        root.addWidget(self._filter_card)

        # --- toolbar + tabel ----------------------------------------
        self._table_card = Card()
        tl = self._table_card._lay
        tl.setSpacing(6)
        # v3.23.6 — AUDIT UI: toolbar tabel me-wrap saat sempit.
        tb = FlowLayout(spacing=6)
        self._btn_naik = QPushButton("▲ Kenaikan Qty")
        self._btn_naik.setToolTip(
            "Urutkan berdasar segmen analisa Peningkatan Qty (vs bulan "
            "lalu) — persen terbesar dulu")
        self._btn_naik.clicked.connect(lambda: self._sort_analisa("naik"))
        tb.addWidget(self._btn_naik)
        self._btn_turun = QPushButton("▼ Penurunan Qty")
        self._btn_turun.setToolTip(
            "Urutkan berdasar segmen analisa Penurunan Qty (vs bulan "
            "lalu) — penurunan terdalam dulu")
        self._btn_turun.clicked.connect(lambda: self._sort_analisa("turun"))
        tb.addWidget(self._btn_turun)
        self._btn_cek_mode = QPushButton("CEK: Ringkas")
        self._btn_cek_mode.setToolTip(
            "Mode tampilan kolom CEK — Ringkas (label utama + badge +n) "
            "atau Lengkap (teks utuh)")
        self._btn_cek_mode.clicked.connect(self._toggle_cek_mode)
        tb.addWidget(self._btn_cek_mode)
        tb.addStretch(1)
        # v3.23.25 — tombol urut EKSPLISIT (permintaan user: klik header
        # JANGAN sort — sediakan tombol khusus). Klik header kini NETRAL
        # (funnel ⧩ tetap hidup di zona ikonnya).
        self._btn_sort = make_sort_menu_button(lambda: self._table)
        tb.addWidget(self._btn_sort)
        self._btn_cols = QPushButton("◱ Kolom")
        # v3.23.9 — SATU mekanisme menu kolom (task §A: "jangan membuat
        # dua mekanisme menu kolom yang berjalan dengan logika berbeda"):
        # tombol toolbar kini membuka menu generik DataTable (basis
        # visibilitas AKTUAL + override user + mode otomatis). Menu
        # privat _open_column_menu (basis _hidden_cols yang tidak pernah
        # diperbarui auto-hide responsif) DIHAPUS — klik pertama kolom
        # auto-hidden kini benar-benar menampilkannya.
        self._btn_cols.clicked.connect(
            lambda: self._table.open_column_menu(self._btn_cols))
        tb.addWidget(self._btn_cols)
        self._btn_fit = QPushButton("↔ Auto-Fit")
        self._btn_fit.clicked.connect(self._auto_fit)
        tb.addWidget(self._btn_fit)
        # v3.23.25 — 🔍 Cari kini via factory bersama make_find_button
        # (satu sumber utk SEMUA tab — dulu tombol inline di sini).
        self._btn_find = make_find_button(lambda: self._table)
        tb.addWidget(self._btn_find)
        self._btn_full = QPushButton("⛶ Layar Penuh")
        self._btn_full.clicked.connect(self._toggle_fullscreen)
        tb.addWidget(self._btn_full)
        # v3.23.7 — task §5 loading UX: indikator LOKAL saat compute
        # deviasi berjalan (recompute pivot/filter) — indeterminate
        # jujur (persentase tak terdefinisi), hilang saat selesai/gagal,
        # TIDAK modal (tab lain tetap bisa dipakai).
        self._prog = QProgressBar()
        self._prog.setRange(0, 0)
        self._prog.setTextVisible(False)
        self._prog.setFixedWidth(90)
        self._prog.hide()
        tb.addWidget(self._prog)
        self._lbl_busy = QLabel("Menghitung…")
        self._lbl_busy.setObjectName("muted")
        self._lbl_busy.hide()
        tb.addWidget(self._lbl_busy)
        tl.addLayout(tb)

        self._table = DataTable()
        model = self._table.model_()
        model.set_check_column("✓")
        model.set_row_key_column("__iid")
        model.check_toggled.connect(self._on_check_toggled)
        self._table.double_clicked.connect(self._on_double_click)
        self._table.setup_header_filters(
            self._funnel_cols(), self._on_header_filter,
            self._hf_state, self._hf_values)
        # v3.23.9 — indikator footer kolom auto-hidden mengikuti refit
        # responsif (resize/zoom/auto-fit) secara LANGSUNG.
        self._table.auto_hide_changed.connect(
            self._refresh_footer_hidden_note)
        tl.addWidget(self._table, 1)
        self._footer = QLabel("Belum ada data.")
        self._footer.setObjectName("hint")
        self._footer.setWordWrap(True)
        tl.addWidget(self._footer)
        root.addWidget(self._table_card, 1)

        self._empty = EmptyState(
            "Belum ada data",
            "Jalankan pipeline di tab 🚀 Proses untuk menghitung "
            f"deviasi {'GR' if self.satuan_mode == 'GR' else 'PCS'}.")
        self._empty.hide()
        root.addWidget(self._empty, 1)

        self._refresh_legend()

    def _funnel_cols(self) -> set[str]:
        # v3.23.26 — kolom ✓ (status centang follow-up) IKUT funnel ⧩
        # (user: "bisa difilter mana yang udah aku centang dan mana
        # yang aku belum centang"); auto-fit menjamin lebar kolom
        # funnel ≥60px (dulu ✓ 34px — ikon funnel takkan muat).
        return {c[0] for c in self.engine.COLUMNS}

    def _busy_on(self, text: str = "Menghitung…") -> None:
        """v3.23.7 — nyalakan indikator lokal (progress indeterminate
        + teks pekerjaan) selama compute deviasi berjalan."""
        self._lbl_busy.setText(text)
        self._prog.show()
        self._lbl_busy.show()

    def _busy_off(self) -> None:
        """v3.23.7 — matikan indikator lokal (dipanggil di SEMUA jalur
        akhir: sukses / gagal / hasil-basi-dibuang) — tak ada spinner
        abadi."""
        self._prog.hide()
        self._lbl_busy.hide()

    def _refresh_legend(self) -> None:
        self._legend.setText(
            "Tanpa Sistem · gap dua arah: (SO rekap H ≠0 & 42.17 "
            "TIDAK/NOL) ATAU (42.17 ≠0 & kolom H kosong)  |  ⧩ = filter "
            "kolom · dobel-klik baris = detail "
            "· ✓ = follow up · Rank = heat (merah pekat = deviasi "
            "terbesar per grup barang)")

    # ============================================================
    # Lazy refresh (kontrak on_shown/_dirty — pola Waste)
    # ============================================================
    def on_shown(self) -> None:
        # v3.23.38 — LAZY TABS: tuntaskan muat tertunda DULU (dataset
        # baru datang saat tab tersembunyi). Body membaca ulang ctx →
        # selalu dataset TERBARU; guard identitas engine.data mencegah
        # muat ganda saat on_shown dipicu beruntun.
        # v3.23.38b — on_shown = klaim "tab dibuka": pending dimuat LANGSUNG (force), tanpa re-check should_load_now (re-check membuat defer tak berujung bila dipanggil programatik — parity test memanggil on_shown langsung).
        if getattr(self, "_pending_load", False):
            self._pending_load = False
            self._on_data_ready_now(force=True)
            return
        if self._dirty:
            self._dirty = False
            self._refresh()

    def ensure_refreshed(self) -> None:
        self.on_shown()

    def _mark_dirty_or_refresh(self) -> None:
        if self.isVisible():
            self._refresh()
        else:
            self._dirty = True

    # ============================================================
    # Data loading (parity load_data Tk)
    # ============================================================
    def load_data(self, data: pd.DataFrame,
                  in_detail: pd.DataFrame | None = None,
                  harga_map: dict | None = None,
                  konversi_map: dict | None = None,
                  saldo_sistem_map: dict | None = None,
                  lalu_provider: Callable | None = None,
                  po_menunggu_map: dict | None = None) -> None:
        eng = self.engine
        eng.data = data
        eng.in_detail = in_detail
        eng.harga_map = harga_map or {}
        eng.konversi_map = konversi_map
        eng.saldo_sistem_map = saldo_sistem_map or {}
        # v3.23.52 — peta PO Menunggu run TERBARU (di-set tiap
        # data_ready — popup tak pernah memakai peta run sebelumnya;
        # default None = pemanggil lama → kosong = perilaku lama)
        eng.po_menunggu_map = po_menunggu_map or {}
        eng._harga_pair_cache = None
        eng._ri_bal_cache = None
        eng._cached_pivot = None
        eng._cached_h = None
        eng._aktif_lookup = {}
        eng._kategori_lookup = {}
        eng._so_source_lookup = {}
        eng._tnum = None
        eng._tnum_data = None
        self._gen = getattr(self, "_gen", 0) + 1   # invalidasi in-flight
        self._pending_focus = None
        if lalu_provider is not None:
            self._lalu_provider = lalu_provider
        if self._shared_cache is not None:
            self._shared_cache.clear()
        self._load_depth += 1
        try:
            preset_locked = bool(getattr(self._shared_h, "preset_locked",
                                         False))
            new_h = eng._default_h_from_data(data)
            if new_h is not None and not preset_locked:
                self._shared_h.set(new_h)
                eng.tanggal_h = self._shared_h.h
            elif eng.tanggal_h != self._shared_h.h:
                eng.tanggal_h = self._shared_h.h
        finally:
            self._load_depth -= 1
        # v3.23.29 — DEEP AUDIT FIX 2-c#5: PERTAHANKAN filter user lintas
        # load data (parity Tk app.py capture/restore sekitar run
        # pipeline). Dulu baris 4 reset keras di bawah memusnahkan ⧩ /
        # KATEGORI / AKTIF / CEK di TIAP data_ready (re-run pipeline /
        # ↻ refresh) — sementara ★ Resto Highlight justru BERTAHAN
        # (tidak direset) = reset setengah yang tak match perilaku Tk
        # maupun reset bersih; capture/restore_filter_state (diperluas
        # v3.23.26 resto_hl) tak pernah dipanggil jalur produksi.
        # Restore TERVALIDASI domain data baru (parity Tk: nilai hilang
        # → default, bukan filter 0-baris senyap) + user bisa ✕ Reset.
        _prev_filters = self.capture_filter_state()
        # Reset filter seleksi (kategori default = Deviasi gabungan)
        self._kategori_sel = None
        self._aktif_sel = None
        self._cek_sel = None
        self._col_sel = {}
        # v3.23.64 — force_default: muat data baru menyelesaikan kategori
        # None ke DEFAULT kontrak (B.1b) — bukan mempertahankan 'Semua'
        # eksplisit pra-re-run (restore_filter_state di bawah tetap bisa
        # memasang kategori tersimpan; snapshot kategori None = ambigu
        # dgn belum-diselokan → default — parity Tk restore).
        self._repopulate_kategori_combo(force_default=True)
        self._sync_controls()
        # v3.23.29 — pulihkan filter pra-load (no-op saat load pertama:
        # state default semua-None; ★ kini konsisten ikut snapshot)
        if self.engine.data is not None and not self.engine.data.empty:
            self.restore_filter_state(_prev_filters)
        self._show_content()
        self._refresh()

    def on_lalu_file_changed(self) -> None:
        """File deviasi bulan lalu berganti → clear cache + refresh."""
        if self._shared_cache is not None:
            self._shared_cache.clear()
        self.engine._cached_pivot = None
        self._mark_dirty_or_refresh()

    def on_kategori_manual_changed(self) -> None:
        """Kategori manual berubah (tab Config) → refresh combo.

        v3.23.4 — cache combo WAJIB di-invalidasi dulu: apply_live
        memutasi kolom KATEGORI ctx.append1_df IN-PLACE (objek sama),
        sehingga cache identitas-objek tidak otomatis miss.
        v3.23.6 — cache DIBAGI _KATVAL_CACHE (GR↔PCS) ikut
        di-invalidasi (mutasi in-place menembus kunci id+len).
        v3.23.41 — FIX BUG 2 (P1): handler dulu BERHENTI di
        clear-cache + repopulate combo — tabel TIDAK pernah dihitung
        ulang: _prepare_rows membaca KATEGORI dari pivot basi
        (kategori pra-manual) sementara combo sudah menampilkan
        kategori baru → tampilan ≠ isi. Invalidasi JUGA pivot bersama
        (parity on_lalu_file_changed) lalu refresh (dirty saat tak
        visible; worker in-flight dibatalkan via _gen — compute-nya
        berbasis data pra-mutasi, hasilnya tak boleh dirender)."""
        self._kat_cache_df = None
        self._kat_cache_mode = None
        _KATVAL_CACHE.clear()
        # audit — invalidasi JUGA cache pivot BERSAMA (parity Tk
        # on_kategori_manual_changed: _shared_cache.clear()): apply_live
        # memutasi KATEGORI append1_df IN-PLACE → kunci identitas objek
        # tidak miss, pivot GR↔PCS basi mempertahankan kategori lama +
        # filter KATEGORI basi sampai re-run pipeline.
        if self._shared_cache is not None:
            self._shared_cache.clear()
        self.engine._cached_pivot = None
        self._repopulate_kategori_combo()
        # seleksi kategori yang LENYAP dari data (kategorinya diubah
        # manual) → ikuti default combo (parity radar audit FIX
        # 1-e#9: reset, bukan filter 0-baris senyap sementara combo
        # menampilkan default).
        if (self._kategori_sel is not None
                and self._cb_kategori.findData(self._kategori_sel) < 0):
            self._kategori_sel = self._cb_kategori.currentData()
        if self._busy:
            self._gen = getattr(self, "_gen", 0) + 1   # buang worker basi
            self._pending = True   # flush di done()/on_error() → refresh
            return
        self._mark_dirty_or_refresh()

    def _on_data_ready(self) -> None:
        # v3.23.6 — AUDIT RESPONSIVENESS (task §4): jangan kerjakan
        # load berat di rantai emisi SINKRON data_ready (semua slot
        # view berantai = SATU blok event-loop → GUI beku; profil
        # 120k: Σ load 7 view + config card ≈ 1,8s SATU blok).
        # Antre ke event loop (FIFO, satu view per iterasi → loop
        # bisa memproses input/paint ANTAR view) — body membaca ulang
        # ctx saat dieksekusi sehingga selalu dataset TERBARU (bukan
        # snapshot saat dijadwalkan; antrean FIFO = hasil lama tak
        # pernah menimpa dataset baru).
        self.ctx.defer_heavy(self._on_data_ready_now)

    def _on_data_ready_now(self, force: bool = False) -> None:
        # Dataset via context (jalur alternatif load_data eksplisit)
        if self.ctx.append1_df is not None and (
                self.engine.data is None
                or self.engine.data is not self.ctx.append1_df):
            # v3.23.38 — LAZY TABS: view tersembunyi TIDAK compute —
            # tandai _pending_load; on_shown (tab dibuka) memuat dgn
            # dataset TERBARU. Snap H dari data kini terjadi di
            # AppContext.set_dataset (titik data-arrival) sehingga H
            # tetap konsisten lintas urutan buka tab.
            from .common import should_load_now
            if force or should_load_now(self):
                self.load_data(
                    self.ctx.append1_df,
                    in_detail=self.ctx.in_detail_df,
                    harga_map=self.ctx.harga_map,
                    konversi_map=self.ctx.konversi_map,
                    saldo_sistem_map=self.ctx.saldo_sistem_map,
                    lalu_provider=lambda: self.ctx.lalu_file_df,
                    po_menunggu_map=self.ctx.po_menunggu_map)
            else:
                self._pending_load = True
                self._dirty = False   # superseded oleh muat penuh
        else:
            self._mark_dirty_or_refresh()

    # ============================================================
    # Refresh — compute di worker (parity _refresh Tk: capture dulu)
    # ============================================================
    def _refresh(self, sync: bool = False) -> None:
        eng = self.engine
        if eng.data is None or eng.data.empty:
            # AUDIT FIX: data kosong → tabel dibersihkan + empty state
            # (dulu baris dataset LAMA tertinggal di layar)
            self._table.model_().set_dataframe(pd.DataFrame())
            self._footer.setText(
                "0 baris terbaca dari pipeline (cek folder data / "
                "RootPath di tab Config).")
            self._show_empty()
            return
        if self._busy:
            self._pending = True
            return
        self._busy = True
        self._busy_on()
        self._gen = getattr(self, "_gen", 0) + 1
        gen = self._gen
        st = self._filter_state()

        def work():
            # Capture identitas SEKALI di awal job (FIX D-01 Tk parity)
            data = eng.data
            h = eng.tanggal_h
            lalu_df = (self._lalu_provider()
                       if self._lalu_provider else None)
            if lalu_df is not None:
                lalu_map, lalu_label = dev_lalu_qty_map(lalu_df, h=h)
            else:
                lalu_map, lalu_label = {}, None
            pivot = None
            # v3.23.41 CI-2 — FIX (audit E): epoch ditangkap SEBELUM
            # compute & dibawa ke put() — invalidasi (clear: kategori
            # manual / lalu / data baru / set_dataset) di TENGAH compute
            # membuat put DITOLAK → pivot kategori LAMA tak bisa masuk
            # kembali ke cache bersama (dulu worker in-flight menimpa
            # entry yang baru dibersihkan, lalu refresh berikutnya
            # cache-HIT pivot basi). `eng._cached_pivot` pun hanya
            # ditulis bila hasil DITERIMA (dipakai _prepare_rows jalur
            # export/berikutnya — pivot pra-mutasi tak boleh menetap).
            _pivot_ok = True
            cache = self._shared_cache
            if cache is not None:
                with cache.lock:
                    pivot = cache.get(data, h, lalu_df)
                    if pivot is None:
                        _ep = cache.epoch   # tanda generasi compute ini
                        pivot = eng._compute_pivot(data, h, lalu_map,
                                                   lalu_label)
                        if pivot is not None:
                            _pivot_ok = cache.put(data, h, pivot, lalu_df,
                                                  epoch=_ep)
            else:
                pivot = eng._compute_pivot(data, h, lalu_map, lalu_label)
            if _pivot_ok:
                eng._cached_pivot = pivot
                eng._cached_h = h
            out = eng._prepare_rows(st)
            out["_focus_guard"] = {"col_sel": st["col_sel"],
                                   "kategori": st["kategori"],
                                   "aktif": st["aktif"]}
            return out

        def done(payload):
            if gen != getattr(self, "_gen", 0):
                # v3.23.5 — AUDIT FIX 2-a#3 (P1): antrean pending
                # di-FLUSH utk data/state TERBARU (dulu _pending ikut
                # dibuang → render dataset baru tak pernah jalan).
                self._busy = False
                self._busy_off()
                if self._pending:
                    self._pending = False
                    self._refresh()
                return
            self._render_rows(payload)

        def on_error(err):
            # v3.23.5 — AUDIT FIX 2-a#3: antrean request terbaru tetap
            # dijalankan pasca-error worker lama (dulu dibuang).
            self._busy = False
            self._busy_off()
            self._footer.setText(f"⚠ Gagal menghitung deviasi: {err}")
            if self._pending:
                self._pending = False
                self._refresh()

        if sync:
            try:
                done(work())
            except Exception as e:  # pragma: no cover
                on_error(e)
            return
        from ..workers import FunctionWorker
        self._worker = FunctionWorker(work, parent=self)
        self._worker.done.connect(done)
        self._worker.failed.connect(
            lambda msg, tb: on_error(msg))
        self._worker.finished.connect(self._worker.deleteLater)
        self._running = True
        self._worker.start()

    # ============================================================
    # Render (parity _render_rows Tk → DataFrame + model)
    # ============================================================
    def _render_rows(self, payload: dict) -> None:
        self._busy = False
        self._busy_off()
        eng = self.engine
        items = payload.get("items", [])
        col_ids = [c[0] for c in eng.COLUMNS]
        fp_map = payload.get("fp_map", {})
        row_snaps = payload.get("row_snaps", {})
        cek_map = payload.get("cek_map", {})
        cek_disp_map = payload.get("cek_disp_map", {})
        eng._row_snaps = row_snaps
        eng._cek_map = cek_map
        eng._cek_disp_map = cek_disp_map
        self._fp_map = fp_map

        model: StockDataFrameModel = self._table.model_()
        if not items:
            model.set_dataframe(
                pd.DataFrame(columns=col_ids + ["__iid"]))
            self._footer.setText(payload.get("status", "Tidak ada data."))
            if self._pending:
                self._pending = False
                self._refresh()
            return

        data = {cid: [] for cid in col_ids}
        iids = []
        for _parent, iid, info in items:
            values = info["values"]
            iids.append(iid)
            for j, cid in enumerate(col_ids):
                v = values[j] if j < len(values) else ""
                if cid == "✓":
                    data[cid].append(v == CHECK_ON)
                else:
                    data[cid].append(v)
        df = pd.DataFrame(data)
        df["__iid"] = iids
        df["__fp"] = [fp_map.get(i, "") for i in iids]
        # v3.23.5 — AUDIT FIX 1-d#1 (P0) + 1-d#3: kolom bantu CEK —
        # (a) __cek_label = LABEL UTAMA (nilai yg dicocokkan engine
        # filter ⧩ — funnel memakainya via model.set_filter_value_
        # overrides; df menyimpan teks DISPLAY → dulu memfilter
        # 'Turun Drastis +1' = 0 baris); (b) __cek_raw = teks MENTAH
        # (kunci sort kolom CEK — parity Tk value_get=_cek_map; dulu
        # sort memakai teks display).
        df["__cek_label"] = [
            _cek_segments(cek_map.get(i, ""))[0].strip() for i in iids]
        df["__cek_raw"] = [cek_map.get(i, "") for i in iids]

        # --- pewarnaan (parity tag/cell Tk — atribut MERGE, bukan
        # timpa: sel negatif di kolom Deviasi = teks merah DI ATAS
        # latar amber, keduanya hidup bersama seperti tag Tk) --------
        hl_map: dict[tuple[str, str], tuple] = {}

        def _merge_hl(iid: str, col: str, bg=None, fg=None,
                      bold=None) -> None:
            old = hl_map.get((iid, col)) or (None, None, False)
            hl_map[(iid, col)] = (bg or old[0], fg or old[1],
                                  bool(bold or old[2]))

        for iid, col in payload.get("hl_cells", []):
            _merge_hl(iid, col, bg=HIGHLIGHT_BG)
        for iid, col in payload.get("neg_cells", []):
            _merge_hl(iid, col, fg=NEG_FG)
        for iid, col in payload.get("zero_cells", []):
            _merge_hl(iid, col, fg=ZERO_FG)
        # v3.23.19 — RESTORE highlight resto terpilih-config (payload
        # resto_khusus_cells — bg amber #fef3c7 kontrak v3.11.40) di
        # kolom Resto; default set kosong → list [] → TIDAK ADA sel
        # (identik polos v3.23.17–18).
        for iid, col in payload.get("resto_khusus_cells", []):
            _merge_hl(iid, col, bg="#fef3c7")
        model.set_highlight_cells(hl_map)
        # v3.23.17 — HEAT MAP kolom Rank (user: "buat heat map pada
        # rank") — gradien merah red-700 (rank 1) memudar ke tanpa-
        # warna (rank ≥ 12); lihat _rank_heat_bg. Urutan bg model:
        # highlight sel → baris aktif → HEAT → warna baris → zebra
        # (sel Rank yang ber-highlight/aktif tetap menang — konsisten
        # kontrak v3.23.10 'ke mana aku melihat menang').
        model.set_heat_map(_rank_heat_bg)
        # v3.23.17 — WARNA FONT KHUSUS KOLOM CEK (user: "bisa gak pada
        # tab deviasi gr dan deviasi pcs jangan terlalu banyak warna font
        # kecuali untuk kolom cek"): whitelist ForegroundRole = {"CEK"}
        # — sel di luar CEK menampilkan teks default (minus-merah/
        # zero-abu/warna-label-baris dimatikan di kolom lain; v3.23.16
        # minus-merah universal tetap hidup di tabel TAB LAIN). Kolom CEK
        # tetap berwarna: warna label utama. Latar (highlight amber/
        # zebra/heat Rank) TIDAK tersentuh.
        model.set_font_color_columns(("CEK",))
        # bg/fg per pasangan (dict multi) — model membaca via lookup:

        def _row_colors(rec: dict):
            iid = str(rec.get("__iid", ""))
            raw = eng._cek_map.get(iid, "")
            return _cek_row_color(raw)

        model.set_row_colors(_row_colors)
        model.set_row_key_column("__iid")
        model.set_check_column("✓")
        # v3.23.8 — SEPARATOR BARIS KOSONG ANTAR GRUP "Nama Barang"
        # (permintaan user; hanya deviasi GR/PCS — tabel lain murni
        # identitas) + zebra PER-GRUP (parity Tk _apply_group_zebra).
        # DIPASANG SEBELUM set_dataframe supaya mapping dibangun saat
        # muat; dataframe TETAP bersih (separator = lapisan tampilan:
        # filter/sort/export/parity test tak tersentuh).
        model.set_group_separators("Nama Barang")
        model.set_group_zebra(True)
        model.set_numeric_columns(
            [c for c in col_ids if c not in
             ("✓", "Resto", "Nama Barang", "Satuan", "CEK")])
        model.set_value_formatter(self._cek_formatter())
        # v3.23.5 — funnel ⧩ CEK menawarkan LABEL UTAMA (bukan teks
        # display) + sort CEK memakai teks mentah (__cek_raw)
        model.set_filter_value_overrides(
            {"CEK": df["__cek_label"] if len(df) else None})
        model.set_sort_key_column("CEK", "__cek_raw")

        # Header dinamis per H (parity _col_display_name)
        hmap = {c: eng._col_display_name(c) for c in col_ids}
        model.set_header_map(hmap)
        # Tooltip CEK = teks mentah utuh (parity CellTooltip)
        model.set_tooltip_map({"CEK": "Temuan CEK lengkap (mentah)"})

        # v3.23.9 — SATU SUMBER KEBENARAN visibilitas: SELURUH kolom
        # bisnis engine (termasuk ✓) ditawarkan tabel; yang menyembunyikan
        # hanyalah (a) responsif narrow_hide otomatis atau (b) override
        # user via menu ◱ Kolom generik — keduanya hidup di DataTable.
        # Dulu: _hidden_cols milik view (menu toolbar lama) TIDAK pernah
        # diperbarui auto-hide → desync klik-pertama & kolom hilang dari
        # menu setelah refresh (audit C1/C2/C6).
        col_ids = [c[0] for c in eng.COLUMNS]
        # v3.23.10 — DEFAULT KOLOM (permintaan user): semua kolom bisnis
        # dicentang/TAMPIL kecuali 'Dev. Bulan Lalu' (disembunyikan
        # DEFAULT — TETAP ditawarkan di menu ◱ Kolom sbg centang mati;
        # pengguna bisa mengaktifkannya; dulu SEMUA kolom termasuk Dev.
        # Bulan Lalu tampil). Kolom ini juga DIKELUARKAN dari
        # narrow_hide: ia kolom default-hidden (bukan kandidat auto-hide
        # responsif) supaya indikator footer 'auto-hidden' tak
        # menghitungnya — footer menyebutnya lepasan catatan khusus.
        _default_off = {"Dev. Bulan Lalu"}
        # v3.23.9 — URUTAN narrow_hide BARU (task §B: "kolom analisis
        # penting seperti Rank dan Dev to BOM% dapat terlihat dan tidak
        # dianggap hilang"): Rank & Dev to BOM% DIKELUARKAN dari kandidat
        # auto-hide SEPENUHNYA (dulu di tengah urutan → loop anti-elide
        # bisa mengorbankan keduanya di 1024 → lenyap duluan). Bila 12
        # kolom sisanya tetap tak muat, fit menerima penyusutan/elisi
        # + scroll horizontal (perilaku jelas) — BUKAN menyembunyikan
        # kolom analisis.
        # v3.23.13 — KOLOM Nominal TAMPIL DEFAULT (permintaan user:
        # "pada tab deviasi gr dan deviasi pcs kolom nominal secara
        # default muncul juga"): Nominal DIKELUARKAN dari kandidat
        # narrow_hide — dulu kandidat PERTAMA = kolom PERTAMA yang
        # hilang saat sempit (probe: GR/PCS @1366 & @900 Nominal
        # tersembunyi otomatis, auto_hidden=['Nominal', ...]). Kini
        # kandidat sekunder tinggal Sistem/Satuan; bila tetap sempit
        # fit menerima elisi + scroll horizontal (pola Rank/Dev to
        # BOM% v3.23.9 — kolom bernilai tidak "hilang diam-diam").
        # Override user via ◱ Kolom tetap berlaku dua arah.
        self._table.set_dataframe(
            df, visible_cols=col_ids,
            narrow_hide=["Sistem", "Satuan"],
            priority_cols=["Nama Barang", "Resto", "SO_H", "In_H",
                           "Deviasi", "CEK"],
            default_hidden=list(_default_off))
        # CEK tooltip per sel = raw text (via data override sederhana:
        # kolom CEK berisi DISPLAY; tooltip mentah disuntik lewat
        # model tooltip fn khusus di bawah)
        self._install_cek_tooltip(cek_map)
        # v3.23.9 — TRANSPARANSI kolom tersembunyi (task §B: "jangan
        # menyembunyikan kolom secara diam-diam tanpa indikator"):
        # footer menyatakan N kolom auto-hidden + jalan keluarnya.
        # SATU jalur pemasangan catatan (_refresh_footer_hidden_note) —
        # dulu _render_rows & signal handler sama-sama menempel catatan
        # (pola potong salah → bisa menumpuk ganda).
        self._footer.setText(payload.get("status", ""))
        self._refresh_footer_hidden_note()
        # AUDIT FIX: kategori combo di-repopulate SETELAH compute —
        # _kategori_lookup baru terisi di dalam _compute_pivot (dulu
        # combo hanya menawarkan 'Semua' + '(Tanpa Kategori)').
        self._repopulate_kategori_combo()
        # AUDIT FIX: deep-link focus_pair kini dieksekusi (dulu
        # _consume_pending_focus TIDAK PERNAH dipanggil — dead code).
        self._consume_pending_focus()
        # v3.23.4 — duplikasi panggilan (merge artifact) dihapus:
        # pasangan combo-repopulate + consume-focus di atas pernah
        # terulang 2× berturut-turut (keduanya idempotent — hasil
        # identik; profil 900k: biaya dobel = 4,1s dari 4,8s refresh).
        # pending chain (parity render_done Tk)
        if self._pending:
            self._pending = False
            self._refresh()
        elif getattr(self, "_pending_sort", None):
            col, rev, pse = self._pending_sort
            self._pending_sort = None
            self._sort_by(col, reverse=rev, parse=pse)

    def _cek_formatter(self):
        """Formatter kolom CEK: df menyimpan teks MENTAH (sort parity
        _cek_map); display = ringkas/lengkap sesuai mode (parity).

        v3.23.29 — DEEP AUDIT FIX 2-c#7: kolom NON-CEK kini return None
        = format DEFAULT model (None/NaN → '', numerik → fmt_id) —
        dulu str(value) mentah: None/NaN bocor sbg teks 'None'/'nan' &
        float tanpa format Indonesia (kontrak _cell_text models.py
        diubah: None = default, bukan str(None))."""
        eng = self.engine

        def fmt(value, colname):
            if colname != "CEK":
                return None
            return eng._cek_display_text(value)
        return fmt

    def _install_cek_tooltip(self, cek_map: dict) -> None:
        """Tooltip sel CEK = teks mentah utuh (parity hover CellTooltip)."""
        model = self._table.model_()
        idx_cek = (list(model.dataframe.columns).index("CEK")
                   if "CEK" in model.dataframe.columns else None)
        if idx_cek is None:
            return
        from PySide6.QtCore import QEvent
        from PySide6.QtWidgets import QToolTip

        tbl = self._table   # closure (self di class bersarang = filter)

        # Sederhana: event filter viewport — hover sel CEK → tooltip raw.
        class _TipFilter(QObject):
            def eventFilter(self, obj, event) -> bool:
                # v3.23.5 — AUDIT FIX 2-a#2 (P1): obj = VIEWPORT (QWidget
                # polos — TIDAK punya indexAt; dulu AttributeError per
                # hover, tooltip tak pernah muncul) → pakai self._table
                # tertutup; QHelpEvent TIDAK punya setToolTip →
                # QToolTip.showText(globalPos). __iid dicari per-NAMA
                # (dulu posisi -2 dikode-keraskan).
                if event.type() == QEvent.Type.ToolTip:
                    idx = tbl.indexAt(event.pos())
                    if idx.isValid() and idx.column() == idx_cek:
                        _df = model.dataframe
                        _ci = (list(_df.columns).index("__iid")
                               if "__iid" in _df.columns else None)
                        # v3.23.8 — baris DISPLAY → baris sumber (separator
                        # grup menyisipkan baris kosong di antara baris data)
                        _src = model.source_row(idx.row())
                        iid = (str(_df.iat[_src, _ci])
                               if _ci is not None and _src >= 0
                               and _src < len(_df) else "")
                        raw = cek_map.get(iid, "")
                        if raw:
                            QToolTip.showText(event.globalPos(), raw)
                            return True
                return False
        old = getattr(self._table, "_cek_tip_filter", None)
        viewport = self._table.viewport()
        if old is not None:
            viewport.removeEventFilter(old)
        filt = _TipFilter(viewport)
        filt._idx_cek = idx_cek
        filt._cek_map = cek_map
        filt._model = model
        viewport.installEventFilter(filt)
        self._table._cek_tip_filter = filt

    # ============================================================
    # Filter handlers
    # ============================================================
    def _filter_state(self) -> dict:
        """v3.23.9 — snapshot state filter AKTIF (kontrak ``st``
        ``_prepare_rows``). SATU sumber utk _refresh, provider nilai
        popup ⧩ (_hf_values), capture/restore, dan test — dulu tiap
        pemanggil membangun dict sendiri (risiko drift).
        """
        return {
            "col_sel": {c: s for c, s in self._col_sel.items()
                        if s is not None},
            "tanggal_h": self.engine.tanggal_h,
            "kategori": self._kategori_sel,
            "aktif": self._aktif_sel,
            "cek": self._cek_sel,
            # v3.23.26 — filter ★ Resto Highlight (tombol kartu Filter);
            # engine membaca st.get("resto_hl") — absen/False = tanpa
            # filter (jalur Tk/test lama tak tersentuh).
            "resto_hl": bool(self._hl_only),
        }

    def _hf_values(self, col: str) -> list | None:
        """v3.23.9 — PROVIDER nilai popup ⧩ (AutoFilter Excel).

        Daftar nilai = nilai TERFORMAT (``_format_col_series`` — sama
        dgn yang dicocokkan ``filter_disp_mask`` saat apply → WYSIWYG
        + konsisten) dari pivot yang masih lolos filter LAIN (mode
        satuan + KATEGORI + AKTIF/NON + CEK + ⧩ kolom lain; kolom
        ``col`` sendiri DIKECUALIKAN — ``_filtered_pivot_st``).

        Fix bug P0 (probe P1/P2): dulu popup membaca ``model.dataframe``
        = hasil filter AKTIF termasuk filter kolom sendiri → setelah
        memfilter satu Resto, nilai resto lain LENYAP dari popup.

        Return None = fallback widget (df model) bila pivot belum
        tersedia (data kosong / belum pernah render).
        """
        eng = self.engine
        if eng.data is None or eng.data.empty:
            return None
        if col == "✓":
            # v3.23.26 — popup ⧩ kolom ✓: DUA label status centang
            # (bukan nilai kolom pivot — status ☑ dihitung saat render).
            # exclude_col="✓" → kedua label dihitung TANPA filter ✓
            # sendiri (AutoFilter Excel); filter LAIN tetap berlaku.
            try:
                fp = eng._filtered_pivot_st(self._filter_state(),
                                            exclude_col="✓")
            except Exception:
                return None
            if fp is None or fp.empty:
                return []
            _mask = eng._followup_check_mask(fp, self._filter_state())
            n_on = int(_mask.sum())
            n_all = len(_mask)          # ruff: len() sudah int
            return [(CHECK_FILTER_ON, n_on),
                    (CHECK_FILTER_OFF, n_all - n_on)]
        try:
            fp = eng._filtered_pivot_st(self._filter_state(),
                                        exclude_col=col)
        except Exception:
            return None
        if fp is None or fp.empty or col not in fp.columns:
            return []   # empty-state popup (bukan "semua terpilih")
        fmt = eng._format_col_series(col, fp[col])
        vc = fmt.value_counts(dropna=False)
        out: list[tuple[str, int]] = []
        for val, n in vc.items():
            disp = "" if val is None or (
                isinstance(val, float) and math.isnan(val)) else str(val)
            out.append((disp, int(n)))
        return out

    def _apply_h(self) -> None:
        try:
            h = int(str(self._h_edit.text()).strip())
        except ValueError:
            self._h_edit.setText(str(self.engine.tanggal_h))
            return
        if not (1 <= h <= 31):
            self._h_edit.setText(str(self.engine.tanggal_h))
            return
        if self._shared_h.set(h):
            pass  # listener _on_shared_h_changed yang me-refresh
        else:
            self.engine.tanggal_h = self._shared_h.h
            self._refresh()

    def _repopulate_kategori_combo(self, force_default: bool = False) -> None:
        """AUDIT FIX: values dibangun dari DATA (difilter satuan mode —
        parity Tk _repopulate_kategori_combo), BUKAN dari
        engine._kategori_lookup (lookup hanya terisi di jalur compute —
        pasca cache-HIT saudara (GR↔PCS berbagi SharedPivotCache)
        lookup TETAP kosong → combo PCS dulu hanya 'Semua').

        v3.23.64 — DEEP AUDIT FIX (bug-B focus_pair): kontrak resolusi
        kategori kini DUA moda:
        * ``force_default=True`` (✕ Reset Filter · load_data ·
          broadcast 'Semua' antar-tab) — perilaku v3.23.62 B.1b utuh:
          ``_kategori_sel`` None diselesaikan ke DEFAULT kontrak
          (gabungan → 'Deviasi' → Semua).
        * ``force_default=False`` (default) — bila ``_kategori_sel``
          None DAN combo LAGI menunjuk item 'Semua' (idx-0, data None)
          = pilihan EKSPLISIT user / deep-link focus_pair (parity Tk:
          "pasangan TERLIHAT, apapun kategorinya") → 'Semua'
          DIPERTAHANKAN (combo + state None + compute tanpa filter
          kategori = TIGA-nya konsisten; tanpa flip senyap ke
          gabungan yang membuat tabel ≠ combo/state — probe v32364:
          tabel 30 baris vs filter engine 20). Pemanggil pasca-render
          (_render_rows) memakai moda ini — deep-link tetap stabil
          lintas refresh berikutnya."""
        from src.pipeline.helpers import (
            KATEGORI_BLANK_LABEL,
            KATEGORI_DEFAULT_LABEL,
            kategori_has_default_values,
        )
        eng = self.engine
        _kdf = eng.data
        kategori_vals: list[str] = []
        has_default = False
        # v3.23.4 — CACHE nilai combo: perhitungan mahal (astype/strip/
        # upper pada SELURUH kolom data — profil 900k: 5,4jt string ops,
        # 86% waktu refresh filter) hanya jalan bila (identitas objek
        # data, satuan_mode) berubah. Refresh filter berulang → cache
        # HIT. Bagian pemasangan combo di bawah TETAP jalan tiap kali
        # (murah — menghormati _kategori_sel user). Invalidasi eksplisit
        # di on_kategori_manual_changed (apply_live memutasi KATEGORI
        # in-place pada objek yang sama).
        if (_kdf is not None
                and _kdf is self._kat_cache_df
                and self._kat_cache_mode == self.satuan_mode):
            kategori_vals, has_default = self._kat_cache_vals
        else:
            # v3.23.6 — string ops mahal via cache DIBAGI GR↔PCS (lihat
            # _katval_shared); mask satuan + unique di atas hasil shared.
            _sat, _kat_norm, _kat_raw = _katval_shared(eng.data)
            _mask = None
            if _sat is not None:
                _mask = (_sat == "GR" if self.satuan_mode == "GR"
                         else _sat != "GR")
            if _kat_norm is not None and _mask is not None:
                kategori_vals = sorted(
                    v for v in _kat_norm[_mask].dropna().unique() if v)
            elif _kat_norm is not None:
                kategori_vals = sorted(
                    v for v in _kat_norm.dropna().unique() if v)
            has_default = kategori_has_default_values(
                _kat_raw[_mask] if (_kat_raw is not None
                                    and _mask is not None) else _kat_raw)
            # Key cache = identitas DATA SUMBER (eng.data), BUKAN _kdf
            # hasil filter (objek baru tiap hitung — tidak pernah match).
            self._kat_cache_df = eng.data
            self._kat_cache_mode = self.satuan_mode
            self._kat_cache_vals = (kategori_vals, has_default)
        self._cb_kategori.blockSignals(True)
        # v3.23.64 — baca pilihan 'Semua' eksplisit SEBELUM clear()
        # (setelah clear() currentData tidak valid): state None + combo
        # menunjuk item idx-0 'Semua' (data None) = pilihan SAH user /
        # deep-link — JANGAN di-flip ke default (lihat docstring).
        _keep_semua = (not force_default
                       and self._kategori_sel is None
                       and self._cb_kategori.count() > 0
                       and self._cb_kategori.currentIndex() == 0
                       and self._cb_kategori.itemData(0) is None)
        self._cb_kategori.clear()
        self._cb_kategori.addItem("Semua", None)
        if has_default:
            self._cb_kategori.addItem(KATEGORI_DEFAULT_LABEL,
                                      KATEGORI_DEFAULT_LABEL)
        self._cb_kategori.addItem(KATEGORI_BLANK_LABEL, KATEGORI_BLANK_LABEL)
        for k in kategori_vals:
            if k not in (KATEGORI_DEFAULT_LABEL, KATEGORI_BLANK_LABEL) \
                    and self._cb_kategori.findData(k) < 0:
                self._cb_kategori.addItem(k, k)
        # default = gabungan → 'Deviasi' → Semua (parity _reset_kategori)
        i_def = self._cb_kategori.findData(KATEGORI_DEFAULT_LABEL)
        i_dev = -1
        for i in range(self._cb_kategori.count()):
            if str(self._cb_kategori.itemText(i)).strip().lower() == \
                    "deviasi":
                i_dev = i
                break
        sel = i_def if i_def >= 0 else (max(i_dev, 0))
        if _keep_semua:
            sel = 0          # pertahankan 'Semua' eksplisit (data None)
        elif self._kategori_sel is not None:
            i = self._cb_kategori.findData(self._kategori_sel)
            if i >= 0:
                sel = i
        self._cb_kategori.setCurrentIndex(sel)
        self._cb_kategori.blockSignals(False)
        # parity Tk _reset_kategori: seleksi AKTIF mengikuti default
        # combo (bukan cuma tampilan — filter engine membaca _kategori_sel).
        # 'Semua' eksplisit: currentData() None → _kategori_sel tetap None
        # (compute tanpa filter kategori = konsisten dgn combo).
        if self._kategori_sel is None:
            self._kategori_sel = self._cb_kategori.currentData()

    def _on_kategori(self, *_a) -> None:
        val = self._cb_kategori.currentData()
        self._kategori_sel = val
        # v3.23.5 — AUDIT FIX 2-a#8: 'Semua' IKUT di-broadcast (link
        # DUA arah — dulu hanya nilai non-None: memilih 'Semua' di
        # Deviasi GR membiarkan PCS + Radar tetap terfilter = desync).
        if self._shared_kategori is not None:
            self._shared_kategori.set(val or "Semua")
        self._refresh()

    def _on_aktif(self, *_a) -> None:
        txt = self._cb_aktif.currentText()
        self._aktif_sel = None if txt == "Semua" else txt
        self._refresh()

    def _cek_filter_labels(self) -> list[str]:
        """v3.23.17 — daftar label CEK ▾ dari DATA (user: "pada semua tab
        filter ... jika misal filter pada kolom CEK 'Tanpa Sistem' aku
        klik tidak ada muncul data maka filter 'Tanpa Sistem' tidak
        perlu ditampilkan. ini juga berlaku global"):

        Label utama (__cek_label model) yang ADA di tabel saat ini
        (urut kanonik CEK_FILTER_LABELS) + label TERPILIH aktif (0
        baris tetap tampil supaya bisa di-uncheck — parity perilaku
        funnel '(n=0)'). Funnel ⧩ tiap kolom SEMUA tab sudah data-
        driven (provider _hf_values / df model) — CEK ▾ ini pelengkap
        terakhir yang masih statis. Kosong bila belum render."""
        model = self._table.model_()
        df = model.dataframe
        if df is None or df.empty or "__cek_label" not in df.columns:
            return []
        try:
            vals = [str(v) for v in df["__cek_label"].tolist()]
        except Exception:
            return []
        present = {v for v in vals if v}
        sel = set(self._cek_btn._sel) if self._cek_btn._sel else set()
        out = [lab for lab in CEK_FILTER_LABELS
               if lab in present or lab in sel]
        # baris tanpa label utama → entry '(tanpa CEK)' hanya bila ADA
        # barisnya (atau sedang dipilih — parity funnel '(kosong)')
        blank = sum(1 for v in vals if not v)
        if blank or TANPA_CEK in sel:
            out.append(TANPA_CEK)
        return out

    def _on_cek_filter(self, sel) -> None:
        self._cek_sel = sel
        self._refresh()

    def _on_header_filter(self, col: str, values: list | None) -> None:
        self._col_sel[col] = values
        self._refresh()

    def _on_hl_toggle(self, on: bool) -> None:
        """v3.23.26 — toggle filter ★ Resto Highlight → st['resto_hl']."""
        self._hl_only = bool(on)
        self._refresh()

    def _hf_state(self, col: str):
        return self._col_sel.get(col)

    def _reset_filter(self) -> None:
        self._col_sel = {}
        # v3.23.26 — reset juga filter ★ Resto Highlight (blockSignals:
        # setChecked memicu toggled → _refresh ganda; _refresh di akhir
        # _reset_filter yang menjalankan semuanya sekali).
        self._hl_only = False
        self._btn_hl.blockSignals(True)
        self._btn_hl.setChecked(False)
        self._btn_hl.blockSignals(False)
        self._kategori_sel = None
        self._aktif_sel = None
        self._cek_sel = None
        self._cek_btn._sel = None
        self._cek_btn.setText("CEK ▾")
        self._sync_controls()
        self._table.model_().apply_default_order()
        # v3.23.5 — AUDIT FIX 2-a#8: reset juga men-broadcast kategori
        # 'Semua' (mirror Tk _reset_kategori — dulu reset lokal
        # meninggalkan Radar & tab satuan tetap terfilter).
        if self._shared_kategori is not None:
            self._shared_kategori.set("Semua")
        # v3.23.62 — FIX KONSISTENSI STATE↔TABEL (deep reset audit):
        # selesaikan kategori ke DEFAULT kontrak (gabungan →
        # 'Deviasi' → Semua) SEBELUM refresh — parity urutan load_data
        # (repopulate dulu → compute kemudian). Dulu _refresh
        # menghitung dgn kategori None = SEMUA baris (termasuk
        # non-gabungan), lalu _repopulate_kategori_combo pasca render
        # memasang gabungan → TABEL ≠ combo/state sampai refresh
        # berikutnya (desync senyap; probe v32362: tabel 12 baris vs
        # filter engine default 6 baris). Urutan PENTING: broadcast
        # DULU (listener sendiri no-op karena _kategori_sel sudah
        # None), repopulate KEMUDIAN — dibalik akan men-trigger
        # refresh ganda lewat listener.
        # v3.23.64 — force_default=True: ✕ Reset Filter WAJIB kembali
        # DEFAULT KONTRAK (gabungan) meski combo sedang menunjuk
        # 'Semua' eksplisit (pilihan user bukan hasil reset).
        self._repopulate_kategori_combo(force_default=True)
        self._refresh()

    def _sync_controls(self) -> None:
        self._cb_aktif.blockSignals(True)
        idx = {"Semua": 0, "AKTIF": 1, "NON AKTIF": 2, "(Kosong)": 3}.get(
            self._aktif_sel or "Semua", 0)
        self._cb_aktif.setCurrentIndex(idx)
        self._cb_aktif.blockSignals(False)
        if self.h_editable:
            self._h_edit.setText(str(self.engine.tanggal_h))
        else:
            self._h_chip.setText(f"· {self.engine.tanggal_h} (atur di 📦 "
                                 "Deviasi GR)")
        self._btn_cek_mode.setText(
            "CEK: Ringkas" if self.engine.cek_ringkas else "CEK: Lengkap")

    # ============================================================
    # Shared-state listeners (parity Tk)
    # ============================================================
    def _on_shared_h_changed(self, new_h: int) -> None:
        if self._load_depth:
            self.engine.tanggal_h = self._shared_h.h
            return
        self.engine.tanggal_h = new_h
        self._sync_controls()
        self._mark_dirty_or_refresh()

    def _on_shared_acr_changed(self, new_pct) -> None:
        self.engine.acr_threshold = self._shared_acr.pct
        self._spin_acr.blockSignals(True)
        self._spin_acr.setValue(self.engine.acr_threshold)
        self._spin_acr.blockSignals(False)
        self._invalidate_and_refresh()

    def _on_shared_saldo_changed(self, new_mode) -> None:
        self.engine.saldo_sistem_mode = self._shared_saldo.mode
        self._cb_saldo.blockSignals(True)
        self._cb_saldo.setCurrentIndex(
            0 if self.engine.saldo_sistem_mode == "4217" else 1)
        self._cb_saldo.blockSignals(False)
        self._invalidate_and_refresh()

    def _on_shared_drastis_changed(self, new_pct) -> None:
        self.engine.drastis_pct = self._shared_drastis.pct
        self._spin_drastis.blockSignals(True)
        self._spin_drastis.setValue(self.engine.drastis_pct)
        self._spin_drastis.blockSignals(False)
        self._invalidate_and_refresh()

    def _on_shared_manual_changed(self, new_val) -> None:
        self.engine.manual_ratio = self._shared_manual.val
        self._spin_manual.blockSignals(True)
        self._spin_manual.setValue(self.engine.manual_ratio)
        self._spin_manual.blockSignals(False)
        self._invalidate_and_refresh()

    def _on_shared_cek_mode_changed(self, new_on) -> None:
        self.engine.cek_ringkas = self._shared_cek.on
        self._sync_controls()
        # Mode tampilan — TANPA invalidasi cache (display-only)
        self._mark_dirty_or_refresh()

    def _on_shared_kategori_changed(self, new_val) -> None:
        # v3.23.5 — AUDIT FIX 2-a#1 (P0): 'Semua' dari broadcast Radar
        # (link 2-arah v3.23.4-e: set(sel or 'Semua')) dinormalisasi ke
        # None (mirror Tk: exact-match 'Semua' dulu membuat tabel
        # KOSONG + combo tak sinkron — combo tak punya item ber-data
        # 'Semua'; item pertama ber-data None).
        norm = None if (not new_val or new_val == "Semua") else new_val
        if self._kategori_sel == norm:
            return
        self._kategori_sel = norm
        if norm is None:
            # v3.23.62 — FIX KONSISTENSI STATE↔TABEL (deep reset audit):
            # 'Semua' dari tab lain (✕ Reset Filter Radar / pilih
            # 'Semua' di Radar) semantiknya "lepas seleksi kategori" →
            # selesaikan ke DEFAULT kontrak aplikasi (gabungan →
            # 'Deviasi' → Semua) SEBELUM refresh — parity urutan
            # load_data/_reset_filter (repopulate dulu → compute dgn
            # kategori default). Dulu: combo diset 'Semua' + compute
            # kategori None = SEMUA baris, lalu repopulate pasca render
            # memasang gabungan → TABEL ≠ combo/state (desync senyap
            # sampai refresh berikutnya).
            # v3.23.64 — force_default=True: broadcast antar-tab tetap
            # resolve DEFAULT KONTRAK (B.1b utuh) — berbeda dgn pilihan
            # 'Semua' EKSPLISIT user di combo deviasi/focus_pair.
            self._repopulate_kategori_combo(force_default=True)
            self._mark_dirty_or_refresh()
            return
        i = self._cb_kategori.findData(norm)
        if i < 0 and norm is None:
            i = 0          # item 'Semua' (data None) — findData(None) -1
        if i >= 0:
            self._cb_kategori.blockSignals(True)
            self._cb_kategori.setCurrentIndex(i)
            self._cb_kategori.blockSignals(False)
        self._mark_dirty_or_refresh()

    def _invalidate_and_refresh(self) -> None:
        """Ambang / mode berubah → pivot cache basi → recompute."""
        if self._shared_cache is not None:
            self._shared_cache.clear()
        self.engine._cached_pivot = None
        self._mark_dirty_or_refresh()

    def _on_shared_resto_hl_changed(self, _new) -> None:
        """v3.23.19 — set highlight resto berubah (kartu Highlight Resto
        tab ⚙️ Config / ↻ Reload Config live-apply) → engine + re-render.

        Highlight = lapisan RENDER payload (resto_khusus_cells — tidak
        menyentuh pivot/logika baris): pivot cache TETAP VALID
        (tak perlu _invalidate_and_refresh — hanya _prepare_rows yang
        menagih self.resto_highlight); re-render langsung cukup."""
        self.engine.resto_highlight = self._shared_resto_hl.value
        self._mark_dirty_or_refresh()

    # Spin handlers (push ke shared + persist — parity Tk)
    def _on_acr_change(self) -> None:
        self._shared_acr.set(float(self._spin_acr.value()))

    def _on_saldo_change(self, *_a) -> None:
        self._shared_saldo.set(
            "4217" if self._cb_saldo.currentIndex() == 0 else "pivot")

    def _on_drastis_change(self) -> None:
        self._shared_drastis.set(float(self._spin_drastis.value()))

    def _on_manual_change(self) -> None:
        self._shared_manual.set(float(self._spin_manual.value()))

    def _toggle_cek_mode(self) -> None:
        # v3.23.8 — persist mode CEK ke settings.json (parity Tk toggle:
        # save_cek_ringkas(new_val)) — dulu Qt tak pernah menyimpan:
        # preferensi user hilang tiap launch.
        from ..state import save_cek_ringkas
        new_on = not self.engine.cek_ringkas
        if self._shared_cek.set(new_on):
            save_cek_ringkas(new_on)

    # ============================================================
    # Follow-up ✓ (parity _on_tree_click Tk)
    # ============================================================
    def _on_check_toggled(self, row: int, checked: bool, _key) -> None:
        eng = self.engine
        model = self._table.model_()
        # v3.23.8 — row = DISPLAY row (signal Qt) → baris sumber
        _src = model.source_row(row)
        iid = str(model.dataframe.iat[_src, list(
            model.dataframe.columns).index("__iid")]
            if "__iid" in model.dataframe.columns and _src >= 0 else row)
        snap = eng._row_snaps.get(iid)
        if snap is None:
            return
        store = eng.store
        if store is None:
            return
        fp = eng._fp_stable(snap)
        if checked:
            # AUDIT FIX: centang pada entri yang SUDAH ada ≠ hapus —
            # pulihkan sel jujur (dulu toggle() justru MENGHAPUS).
            if store.has(fp):
                model.set_check_state(row, True)
            else:
                store.toggle(fp, snap)
            return
        else:
            # v3.23.23 — user: "Centang follow up masih memunculkan pop
            # up itu. Harusnya untuk hapus follow up" — popup konfirmasi
            # uncek (v3.12.3) DIHAPUS: lepas ✓ LANGSUNG mengeluarkan
            # (pulihan tetap tersedia via 📥 Impor Excel; sapuan kunci
            # pair v3.12.3 tetap utuh).
            for k in (eng._followup_keys_for(fp, snap) or [fp]):
                store.toggle(k, snap)

    def _on_followup_changed(self) -> None:
        """Sinkronisasi ✓ lintas tab TANPA re-render penuh (parity
        _refresh_check_cells)."""
        model = self._table.model_()
        df = model.dataframe
        if df.empty or "__iid" not in df.columns:
            return
        eng = self.engine
        store = eng.store
        if store is None:
            return
        legacy = eng._legacy_fp_index()
        pair_idx = eng._pair_key_index()
        col = list(df.columns).index("✓")
        changed = False
        for r in range(len(df)):
            iid = str(df.iat[r, list(df.columns).index("__iid")])
            snap = eng._row_snaps.get(iid)
            if snap is None:
                continue
            fp = eng._fp_stable(snap)
            checked = (store.has(fp) or fp in legacy
                       or bool(eng._pair_matched_keys(snap, pair_idx)))
            if bool(df.iat[r, col]) != checked:
                # v3.23.8 — r = baris SUMBER → display (set_check_state
                # menerima display row; separator = lapisan tampilan)
                model.set_check_state(model.display_row(r), checked)
                changed = True
        if changed:
            model.notify_column_changed("✓")

    # ============================================================
    # Double-click popup (parity _on_double_click Tk)
    # ============================================================
    def _on_double_click(self, rec: dict) -> None:
        eng = self.engine
        data = eng.data
        if data is None:
            return
        iid = str(rec.get("__iid", ""))
        snap = eng._row_snaps.get(iid) or {}
        barang = str(snap.get("barang") or rec.get("Nama Barang", ""))
        resto = str(snap.get("resto") or rec.get("Resto", ""))
        satuan = str(snap.get("satuan") or rec.get("Satuan", "") or "")
        cek_raw = eng._cek_map.get(iid, "")
        show_deviasi_popup_qt(
            self.window(), data, barang, resto,
            satuan=satuan or None, h=eng.tanggal_h,
            saldo_sistem_map=eng.saldo_sistem_map,
            saldo_sistem_mode=eng.saldo_sistem_mode,
            # v3.23.52 — peta PO Menunggu pasangan ini → baris info
            # 'Status Saat Ini ⏳ Menunggu' di kolom Nomor PO popup
            # (kedua tab GR & PCS — satu view, satuan_mode beda).
            po_menunggu_map=eng.po_menunggu_map,
            cek_text=cek_raw or None)

    # ============================================================
    # Sort (parity _sort_by / _sort_analisa Tk)
    # ============================================================
    def _sort_by(self, col: str, reverse: bool = True, parse=None):
        # v3.23.5 — AUDIT FIX 2-a#9: port Tk FIX B-08 — sort saat worker
        # refresh sedang berjalan di-ANTRE (dulu sort tabel lama lalu
        # tertimpa render berikut; _pending_sort sudah dikonsumsi di
        # _render_rows tapi tak pernah DI-PRODUKSI).
        if self._busy:
            self._pending_sort = (col, reverse, parse)
            return
        df = self._table.model_().dataframe
        if col not in list(df.columns) or df.empty:
            return
        if parse is not None:
            key_map = {}
            iid_col = list(df.columns).index("__iid") \
                if "__iid" in df.columns else None
            for r in range(len(df)):
                raw = (str(self.engine._cek_map.get(
                    str(df.iat[r, iid_col]), ""))
                    if iid_col is not None else str(df.iat[r][col]))
                key_map[r] = parse(raw)
            order = sorted(range(len(df)),
                           key=lambda r: key_map[r], reverse=reverse)
            df2 = df.iloc[order].reset_index(drop=True)
            self._table.model_().set_dataframe(df2)
        else:
            idx = list(df.columns).index(col)
            order = (Qt.SortOrder.DescendingOrder if reverse
                     else Qt.SortOrder.AscendingOrder)
            # v3.23.5 — sort TUNGGAL via sort_once (sortByColumn
            # memicu handler sortIndicatorChanged = sort dobel)
            self._table.sort_once(idx, order)

    def _sort_analisa(self, mode: str) -> None:
        parse = self.engine._analisa_parse(mode)
        self._sort_by("CEK", reverse=False, parse=parse)

    def _auto_fit(self) -> None:
        # v3.23.7 — FIX BUG LATEN: _fit_cache dihapus audit v3.23.5
        # (field mati) tapi pemanggilan .clear() tersisa → tombol
        # '↔ Auto-Fit' melempar AttributeError setiap kali diklik.
        self._table._pending_fit = True
        self._table._auto_columns()
        # v3.23.9 — indikator kolom auto-hidden ikut diperbarui (footer
        # adalah satu-satunya tempat user melihat kolom hilang otomatis).
        self._refresh_footer_hidden_note()

    def _refresh_footer_hidden_note(self) -> None:
        """v3.23.9 — pasang/lepas catatan kolom-auto-hidden di footer
        (idempoten — dipanggil pasca render & pasca Auto-Fit/resize).

        FIX (audit bukti visual): pemotongan lama ``split(" · " +
        marker)`` TIDAK PERNAH cocok — angka jumlah berada DI ANTARA
        pemisah dan marker (' · 2 kolom disembunyikan…') → catatan lama
        tak pernah terpotong → menumpuk ganda tiap refit. Catatan SELALU
        di akhir teks: potong dari pemisah '·' terakhir sebelum marker.

        v3.23.10 — + catatan kolom DEFAULT-TERSEMBUNYI (Dev. Bulan Lalu
        — permintaan user: default semua dicentang KECUALI kolom itu;
        supaya tidak hilang diam-diam tanpa jejak, footer menyebut
        jalur memunculkannya).
        """
        auto_hidden = self._table.auto_hidden_columns()
        default_hidden = self._table.default_hidden_columns()
        txt = self._footer.text()
        marker = "kolom disembunyikan otomatis"
        marker2 = "disembunyikan default"
        base = txt
        for m in (marker, marker2):
            k = base.find(m)
            if k >= 0:
                j2 = base.rfind("·", 0, k)
                base = base[:j2].rstrip() if j2 >= 0 else ""
        notes = []
        if auto_hidden:
            notes.append(f"{len(auto_hidden)} {marker} "
                         f"(◱ Kolom → Tampilkan semua)")
        if default_hidden:
            notes.append(", ".join(default_hidden)
                         + f" {marker2} (◱ Kolom)")
        if notes:
            self._footer.setText(base + " · " + " · ".join(notes))
        else:
            self._footer.setText(base)

    # ============================================================
    # Fullscreen (parity ⛶ clone Tk — reparent tabel asli)
    # v3.23.45 — kini via helper REUSABLE TableFullscreenHost
    # (master-prompt §6A: satu implementasi utk semua tab; kontrak
    # lokal DIJAGA: _toggle_fullscreen tetap toggle, _fullscreen_dlg
    # tetap dialog aktif/None — test G3 test_filter_column_deep &
    # pemanggil lama tak berubah).
    # ============================================================
    def _toggle_fullscreen(self) -> None:
        self._fs_host.toggle()
        self._fullscreen_dlg = self._fs_host.dialog()

    def _on_fs_finished(self) -> None:
        """v3.23.46 — layar penuh ditutup (semua jalur) → null-kan
        _fullscreen_dlg (kontrak: dialog aktif/None — parity
        _toggle_fullscreen/_close_fullscreen)."""
        self._fullscreen_dlg = None

    def _close_fullscreen(self) -> None:
        self._fs_host.close()
        self._fullscreen_dlg = self._fs_host.dialog()

    # ============================================================
    # State helpers (parity capture/restore + focus_pair)
    # ============================================================
    def capture_filter_state(self) -> dict:
        return {
            "col_sel": {k: list(v) for k, v in self._col_sel.items()
                        if v is not None},
            "kategori": self._kategori_sel,
            "aktif": self._aktif_sel,
            "cek": sorted(self._cek_sel) if self._cek_sel else None,
            # v3.23.26 — filter ★ Resto Highlight ikut snapshot
            # (parity kolom lain); snapshot lama tanpa key → restore
            # tak menyentuh toggle.
            "resto_hl": bool(self._hl_only),
        }

    def restore_filter_state(self, state: dict) -> None:
        """v3.23.29 — DEEP AUDIT FIX 2-c#5 (lanjutan): VALIDASI nilai
        terhadap domain data BARU (parity Tk restore_filter_state:
        "nilai hilang → seleksi default tetap, tidak memasang filter
        0-baris senyap"). Tanpa ini kategori stale (master berganti
        pasca re-run pipeline) jatuh ke exact-match engine → tabel
        kosong padahal combo menampilkan default = mismatch UI vs
        filter aktif. col_sel: hanya kolom yang MASIH ada di MODEL/
        pivot (mirror col_sel_from_json 'allowed' — kunci col_sel =
        kolom display pivot 'Resto' dst, BUKAN kolom mentah
        engine.data 'NAMA RESTO'); seleksi kosong [] tetap
        dipulihkan (tri-state "0 baris disengaja" — v3.9.68)."""
        if not state:
            return
        try:
            _mdf = self._table.model_().dataframe
        except Exception:
            _mdf = None
        _cols = ({str(c) for c in _mdf.columns}
                 if _mdf is not None else set())
        cs: dict = {}
        for k, v in (state.get("col_sel") or {}).items():
            k = str(k)
            if k not in _cols or not isinstance(
                    v, (list, tuple, set, frozenset)):
                continue          # kolom hilang / korupsi — senyap
            cs[k] = [x for x in v if isinstance(x, str)]
        self._col_sel = cs
        # kategori: pasang HANYA bila masih ada di combo data baru
        # (findData; 'Semua' tersimpan None → lewati, default tetap)
        _kat = state.get("kategori")
        if isinstance(_kat, str) and self._cb_kategori.findData(_kat) >= 0:
            self._kategori_sel = _kat
        # aktif: domain statis — validasi murah utk korupsi snapshot
        _akt = state.get("aktif")
        if isinstance(_akt, str) and _akt in ("AKTIF", "NON AKTIF",
                                              "(Kosong)"):
            self._aktif_sel = _akt
        # cek: validasi label terhadap domain statis (parity Tk —
        # format LAMA string tunggal tetap dibaca)
        cek = state.get("cek")
        if isinstance(cek, str):
            cek = [cek]
        if cek:
            _ok = {str(l).strip() for l in cek
                   if str(l).strip() in CEK_FILTER_LABELS}
            self._cek_sel = _ok or None
        else:
            self._cek_sel = None
        if self._cek_sel:
            self._cek_btn._sel = set(self._cek_sel)
            self._cek_btn.setText(f"CEK ▾ ({len(self._cek_sel)})")
        # v3.23.26 — pulihkan juga toggle ★ Resto Highlight (blockSignals:
        # setChecked memicu toggled → _refresh ganda; pemanggil restore
        # yang me-refresh). Snapshot lama tanpa key 'resto_hl' → toggle
        # dibiarkan apa adanya.
        _hl = state.get("resto_hl")
        if _hl is not None:
            self._hl_only = bool(_hl)
            self._btn_hl.blockSignals(True)
            self._btn_hl.setChecked(bool(_hl))
            self._btn_hl.blockSignals(False)
        self._sync_controls()
        self._repopulate_kategori_combo()

    def focus_pair(self, resto: str | None = None,
                   barang: str | None = None) -> None:
        """Deep-link dari tab lain (context menu 'Buka di Deviasi GR').

        v3.23.64 — DEEP AUDIT FIX 3-in-1 (probe v32364 — dua bug
        TERBUKTI dinamis + 1 temuan statis pada jalur yang sama):
        (A) ★ Resto Highlight ikut DILEPAS — dulu ★ ON utk resto LAIN
            membuat pasangan target TERSEMBUNYI oleh filter highlight
            → _consume_pending_focus no-op SENYAP (deep-link "tidak
            bekerja": tab pindah, baris tak terpilih, pasangan tak
            terlihat).
        (B) KATEGORI 'Semua' EKSPLISIT — parity Tk focus_pair
            ("KATEGORI → 'Semua' … tujuan deep-link = pasangan
            TERLIHAT, apapun kategorinya") + konsistensi B.1b: dulu
            `_kategori_sel=None` → compute SEMUA baris → repopulate
            pasca render memasang default gabungan → TABEL ≠
            combo/state (desync senyap — baris menyusut DIAM-DIAM di
            refresh berikutnya; probe: 30 → 20). Kini combo idx-0
            'Semua' + state None + broadcast 'Semua' (tab lain ikut;
            listener sendiri no-op — _kategori_sel sudah None) dan
            repopulate moda keep-Semua menjaga konsistensi lintas
            refresh.
        (C) tombol CEK ▾ ikut dibersihkan — dulu `_cek_sel=None` tapi
            `_cek_btn._sel` + label 'CEK ▾ (n)' basi tertinggal
            (state engine bersih, tombol mengklaim filter aktif).
        H BERSAMA tetap TIDAK disentuh (jendela analisa tak bergeser
        demi deep-link — kontrak lama utuh)."""
        self._pending_focus = (resto, barang)
        # lepas filter yang bisa menyembunyikan pasangan
        self._col_sel = {}
        self._kategori_sel = None
        self._aktif_sel = None
        self._cek_sel = None
        # (C) tombol CEK ▾ — state + label bersih bersamaan
        self._cek_btn._sel = None
        self._cek_btn.setText("CEK ▾")
        # (A) ★ Resto Highlight — blockSignals supaya toggled tidak
        # memicu _refresh ganda (satu _refresh di akhir; pola
        # _reset_filter v3.23.26).
        self._hl_only = False
        self._btn_hl.blockSignals(True)
        self._btn_hl.setChecked(False)
        self._btn_hl.blockSignals(False)
        # (B) combo → 'Semua' (idx-0) TANPA _on_kategori (blockSignals —
        # broadcast + _refresh di bawah yang berjalan sekali)
        if self._cb_kategori.count() > 0:
            self._cb_kategori.blockSignals(True)
            self._cb_kategori.setCurrentIndex(0)
            self._cb_kategori.blockSignals(False)
        if self._shared_kategori is not None:
            self._shared_kategori.set("Semua")
        self._sync_controls()
        self._refresh()
        # scroll ke baris setelah render
        if self._pending_focus is not None:
            QApplication.processEvents()

    def _consume_pending_focus(self) -> None:
        if self._pending_focus is None:
            return
        resto, barang = self._pending_focus
        self._pending_focus = None
        model = self._table.model_()
        df = model.dataframe
        if df.empty:
            return
        try:
            col_barang = list(df.columns).index("Nama Barang")
            col_resto = list(df.columns).index("Resto")
        except ValueError:
            return
        for r in range(len(df)):
            if (str(df.iat[r, col_barang]) == str(barang)
                    and (resto is None
                         or str(df.iat[r, col_resto]) == str(resto))):
                # v3.23.8 — r = baris SUMBER → display (separator grup
                # menyisipkan baris kosong; index() = display row)
                d = model.display_row(r)
                if d < 0:
                    return
                idx = model.index(d, col_barang)
                self._table.setCurrentIndex(idx)
                self._table.scrollTo(idx)
                self._table.setFocus()
                return

    # ============================================================
    # Empty/content switching
    # ============================================================
    def _show_empty(self) -> None:
        self._table_card.hide()
        self._filter_card.hide()
        self._empty.show()

    def _show_content(self) -> None:
        self._empty.hide()
        self._filter_card.show()
        self._table_card.show()
