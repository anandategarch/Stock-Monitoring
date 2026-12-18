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
- ``Card``, ``KpiCard``, ``WLabel``, ``icon_header``,
  ``EmptyState``.
"""
from __future__ import annotations

import math
import re
import time
from collections.abc import Callable
from typing import Any

import pandas as pd
from PySide6.QtCore import (
    QEvent,
    QModelIndex,
    QObject,
    QPoint,
    QRect,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QKeySequence,
    QPen,
    QShortcut,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialog,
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
    QVBoxLayout,
    QWidget,
)

from .icons import Icon
from .models import StockDataFrameModel
from .shared import fmt_id
from .theme import (
    C_HEADER,
    UI_FONT_FAMILY,
    UI_FONT_PX,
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
    """Baris ikon + judul seksi (pola Waste icon_header)."""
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


def make_busy_indicator(text: str = "Menghitung…") -> tuple:
    """v3.23.20 — pasangan indikator lokal compute (progress bar
    indeterminate + label pekerjaan) — pola v3.23.7 task §5 (pivot/
    deviasi) kini dipakai SEMUA tab yang compute di worker: jujur
    indeterminate (persentase tak terdefinisi), non-modal (tab lain
    tetap bisa dipakai), hilang di SEMUA jalur akhir (sukses/gagal/
    hasil-basi-dibuang — kontrak tak-ada-spinner-abadi).

    Return (QProgressBar, QLabel) — keduanya SUDAH tersembunyi; view
    memasangnya ke layout baris tombol lalu memakai pola yang sama
    dgn pivot/deviasi: ``_busy_on()`` → show + set text,
    ``_busy_off()`` → hide (dipanggil di setiap jalur akhir worker).
    """
    from PySide6.QtWidgets import QProgressBar
    prog = QProgressBar()
    prog.setRange(0, 0)
    prog.setTextVisible(False)
    prog.setFixedWidth(90)
    prog.hide()
    lbl = QLabel(text)
    lbl.setObjectName("muted")
    lbl.hide()
    return prog, lbl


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


# v3.23.17 — DEAD CODE DIHAPUS (user: "pastikan dead code terhapus
# juga") — StatusChip (chip fg/bg, 0 pemanggil) + busy_feedback
# (contextmanager kursor-sibuk, 0 pemanggil; jalur beban sinkron kini
# pakai _busy_on/_busy_off lokal view + indikator indeterminate proses
# v3.23.6). Hanya definisi + sebutan docstring modul — tak pernah
# diimpor/dipanggil di seluruh repo (bukti grep ekakta).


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
_HF_HIDE_GUARD_S = 0.6  # telan klik hantu pasca menu tertutup
# v3.23.8 — zona funnel IKUT ZOOM (parity metrik fit lain); gerbang
# klik: seksi harus ≥ 44px supaya zona ikon + teks minimal keduanya
# hidup (fit _auto_columns menjamin ≥60px utk kolom funnel; gerbang
# 44 hanya utk resize-manual user yang menyempitkan kolom).
_HF_MIN_SECTION = 44

# v3.23.9 — role privat utk teks pencarian item popup ⧩ (label tanpa
# suffix jumlah — supaya query tak cocok dgn angka jumlah baris).
_HF_SEARCH_ROLE = Qt.ItemDataRole(Qt.ItemDataRole.UserRole + 1)


def _hf_zone_px() -> int:
    """Lebar zona ikon funnel dalam sel header (px, skala zoom)."""
    k = current_font_px() / UI_FONT_PX
    return max(16, round(20 * k))


# v3.23.14 — deteksi sel ANGKA TERFORMAT utk hard-floor lebar (anti
# angka terpotong): digit + pemisah Indonesia ('.' ribuan / ',' desimal
# / spasi-nbsp), minus kurung, prefiks 'Rp '/'×'/'+', suffix '%'.
# Konservatif: string ber-huruf ('PO.2026…', '3 hari', 'SELIMET') TIDAK
# cocok — teks tetap boleh ter-elide (tooltip utuh), angka tidak.
_NUMCELL_RE = re.compile(
    r"^\(?\s*(?:Rp\s+|\u00d7)?[+\-]?\d[\d.,\s\u00a0]*\)?\s*%?$")


# v3.23.10 — warna header kolom IN (permintaan user: "Header IN 24 dan
# IN 26 diberi warna untuk menandadakan ini kolom IN — misal H = 25").
# Semua kolom ber-raw-name 'In_*' (In_H-1 'IN 24', In_H 'IN 25',
# In_H+1 'IN 26' saat Tanggal H = 25) dilukis bg amber-200 — kontras
# jelas vs header default #f8fafc, teks slate-900 tetap terbaca.
IN_HEADER_BG = "#fde68a"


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
    """Popup filter nilai kolom (parity ⧩ Tk: daftar + jumlah + cari).

    v3.23.9 — KONTRAK BARU hasil audit deep (keluhan user "filter
    tidak bisa diganti tanpa reset" + spesifikasi master task):

    1. SUMBER NILAI — ``DataTable.setup_header_filters(values_fn=)``:
       view menyuplai daftar nilai dari dataset yang masih lolos filter
       LAIN (kolom ini sendiri dikecualikan — AutoFilter Excel). Tanpa
       provider → fallback lama (df model). Dulu popup SELALU membaca
       ``model.dataframe`` = hasil filter AKTIF termasuk filter kolom
       sendiri → nilai lain lenyap dari popup (bug P0).
    2. SEMANTIK APPLY — dibandingkan terhadap himpunan nilai POPULASI
       (``_counts``), bukan jumlah item yang TERLIHAT (search):
       - semua nilai populasi tercentang → filter kolom DILEPAS (None);
       - sebagian → filter aktif berisi nilai tercentang;
       - tidak ada → filter aktif hasil 0 baris (disengaja);
       - populasi kosong → EMPTY-STATE: tidak ada yang bisa di-apply
         (dulu 0 item dianggap "semua terpilih" → filter hilang
         diam-diam saat popup dibuka-tutup pada hasil 0 baris).
    3. SATU APPLY PER INTERAKSI — ``_apply`` idempoten (state sama →
       callback TIDAK dipanggil) + ``hideEvent`` hanya apply bila ada
       perubahan belum-terapkan (dulu "Pilih Semua" lalu "Selesai"
       memicu refresh 2×).
    4. Esc = BATAL (perubahan dibuang); "Selesai ✓" & klik-di-luar =
       TERAPKAN lalu tutup (dulu SEMUA jalur tutup menerapkan).

    v3.23.12 — KONTRAK "PILIH HANYA INI / KOSONGKAN" (keluhan user:
    "kenapa tidak ada opsi pilih hanya ini atau clear semua pilihan"):

    5. "◉ Hanya Ini" hidup dari SOROTAN ITEM — dulu tombol hanya aktif
       bila query search TIDAK kosong (probe P0-A: item di-highlight,
       tombol tetap abu-abu). Kini: aktif bila (a) search aktif —
       perilaku lama dipertahankan: centang hanya hasil search — atau
       (b) ada item ter-sorot (currentRow) — centang HANYA nilai itu.
       Double-click item = "hanya ini" + terapkan + tutup (jalur cepat).
    6. "☐ Kosongkan" BARU — kebalikan "Pilih Semua": lepas centang
       semua item TERLIHAT (search-aware, parity perilaku Pilih Semua
       yang hanya mencentang yang terlihat; item tersembunyi search
       mempertahankan centangnya). Tanpa ini, menyaring 1 nilai dari
       N nilai = uncheck manual N-1 kali (probe P0-B: 10 nilai = 9
       klik; popup bisa ratusan nilai).
    7. STATE KOSONG TIDAK BOHONG — dulu ``state or []`` menyatukan
       None (tanpa filter) dan [] (filter aktif 0 nilai → tabel 0
       baris): setelah "kosongkan semua + Selesai", popup dibuka
       ulang menampilkan SEMUA TERCENTANG padahal tabel 0 baris
       (probe P1-C: 10/10 tercentang). Kini None vs [] dibedakan di
       ``_build_counts`` + ``_populate`` — popup menggambarkan state
       filter ASLI.
    8. KEYBOARD — Space pada item ter-sorot toggle centangnya
       (dulu QListWidget default TIDAK men-toggle: pengguna keyboard
       total terkunci dari filter); tombol aksi dinonaktifkan pada
       empty-state (dulu "Pilih Semua" klik-able tapi no-op senyap).
    9. URUTAN DAFTAR — v3.23.30 (temuan user "daftar opsi filter tidak
       alfabetis"): opsi diurut ALFABETIS A–Z case-insensitive
       (casefold), kemunculan TIDAK memengaruhi posisi. Dulu
       ``(-jumlah, nama)`` = nilai terbanyak duluan (JAKARTA 200 di
       atas BALI 150 — tampak "acak" padahal deterministik). Kontrak
       sama utk jalur provider & fallback; nilai asli dipertahankan;
       tie casefold ("BALI" vs "Bali") → string mentah ascending
       (deterministik); nilai kosong "" (label "(kosong)") sort paling
       awal. Regresi: test_filter_order_v32330.py.
    10. URUTKAN PADA POPUP (v3.23.56, permintaan user "opsi Urutkan
       A–Z / Terkecil–Terbesar & Z–A / Terbesar–Terkecil langsung di
       menu dropdown filter setiap header kolom"): dua tombol urut
       utk KOLOM INI memakai jalur sort TUNGGAL DataTable.sort_once
       (primitif yang sama dgn tombol ⇅ & analisa ▲▼ — tanpa
       duplikasi logika). Tanpa dirty → urut instan + tutup; bila
       ada centang belum-terapkan → seleksi diterapkan dulu (parity
       Excel) + antrean pending-header-sort konsumsi set_dataframe
       supaya data render-pengganti tetap TERURUT pilihan user.
       Tabel pengharam sort (set_header_sort_allowed(False) — Rincian
       PO hierarki) menyembunyikan tombol + guard method no-op.
       Regresi: test_filter_sort_v32356.py.
    """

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

        # v3.23.56 — URUTKAN LANGSUNG DI POPUP FILTER ⧩ (permintaan
        # user: opsi 'Urutkan A–Z / Terkecil–Terbesar' & 'Urutkan Z–A /
        # Terbesar–Terkecil' pada menu dropdown filter SETIAP header
        # kolom — parity Excel 'Sort A to Z / Z to A' di dalam
        # AutoFilter). Dua tombol memakai jalur sort TUNGGAL aplikasi
        # (DataTable.sort_once → model.sort numeric-aware — primitif
        # yang sama dgn tombol ⇅ Urutkan & tombol analisa ▲▼) — TANPA
        # duplikasi logika sort: angka/string-terformat-ID diurut
        # BERDASARKAN NILAI (bukan teks tampilan), teks casefold,
        # Tanggal kronologis via parser terdaftar, kolom khusus ✓/CEK
        # via registry model; nilai kosong SELALU di akhir (dua arah).
        # Tabel yang mengharamkan sort (set_header_sort_allowed(False)
        # — Rincian PO: hierarki parent/anak) menyembunyikan seksi ini.
        self._sort_name = name
        self._b_sort_az = QPushButton("▲ Urutkan A–Z / Terkecil–Terbesar")
        self._b_sort_az.setToolTip(
            "Urutkan tabel NAIK berdasarkan kolom ini — angka: terkecil "
            "→ terbesar (berdasarkan NILAI, bukan teks tampilannya); "
            "teks: A → Z; tanggal: kronologis; nilai kosong selalu "
            "di akhir")
        self._b_sort_az.clicked.connect(
            lambda: self._sort_from_menu(Qt.SortOrder.AscendingOrder))
        lay.addWidget(self._b_sort_az)
        self._b_sort_za = QPushButton("▼ Urutkan Z–A / Terbesar–Terkecil")
        self._b_sort_za.setToolTip(
            "Urutkan tabel TURUN berdasarkan kolom ini — angka: terbesar "
            "→ terkecil (berdasarkan NILAI, bukan teks tampilannya); "
            "teks: Z → A; tanggal: kronologis terbalik; nilai kosong "
            "selalu di akhir")
        self._b_sort_za.clicked.connect(
            lambda: self._sort_from_menu(Qt.SortOrder.DescendingOrder))
        lay.addWidget(self._b_sort_za)
        if not getattr(view, "_header_sort_allowed", True):
            self._b_sort_az.setVisible(False)
            self._b_sort_za.setVisible(False)

        self._search = QLineEdit()
        self._search.setPlaceholderText("Cari nilai…")
        self._search.textChanged.connect(self._apply_search)
        lay.addWidget(self._search)

        self._list = QListWidget()
        self._list.setMaximumHeight(320)
        # v3.23.9 — pelacakan perubahan centang (dirty) utk kontrak
        # apply-once / Esc-batal (lihat docstring kelas).
        self._list.itemChanged.connect(self._on_item_changed)
        # v3.23.12 — "Hanya Ini" mengikuti item ter-sorot (currentRow)
        # + double-click = hanya-ini + tutup + Space toggle (keyboard).
        self._list.currentItemChanged.connect(self._on_current_changed)
        self._list.itemDoubleClicked.connect(self._on_item_double)
        self._list.installEventFilter(self)
        lay.addWidget(self._list)
        # v3.23.9 — EMPTY-STATE eksplisit (populasi 0 nilai karena
        # filter lain menyaring semuanya): daftar kosong + penjelasan —
        # BUKAN "semua terpilih" (apply = no-op).
        self._empty_lbl = QLabel(
            "Tidak ada nilai — semua baris tersaring filter lain.\n"
            "Lepas salah satu filter lain untuk mendapatkan pilihan.")
        self._empty_lbl.setObjectName("muted")
        self._empty_lbl.setWordWrap(True)
        self._empty_lbl.hide()
        lay.addWidget(self._empty_lbl)

        # v3.23.12 — baris aksi DUA BARIS (keluhan user "tidak ada opsi
        # pilih hanya ini atau clear semua pilihan"): baris-1 = tiga
        # aksi seleksi massal (Pilih Semua · Kosongkan · Hanya Ini),
        # baris-2 = Selesai full-width (target besar). Dulu satu baris
        # 3-tombol TANPA "Kosongkan" dan "Hanya Ini" mati tanpa search.
        row = QHBoxLayout()
        self._b_all = QPushButton("☑ Pilih Semua")
        self._b_all.setToolTip("Centang semua nilai yang tampil "
                               "(hasil search bila aktif)")
        self._b_all.clicked.connect(self._select_all)
        row.addWidget(self._b_all)
        self._b_clear = QPushButton("☐ Kosongkan")
        self._b_clear.setToolTip("Lepas centang semua nilai yang tampil "
                                 "— kebalikan Pilih Semua; lalu centang "
                                 "hanya nilai yang diinginkan")
        self._b_clear.clicked.connect(self._clear_all)
        row.addWidget(self._b_clear)
        self._b_only = QPushButton("◉ Hanya Ini")
        self._b_only.setEnabled(False)
        self._b_only.setToolTip("Centang HANYA nilai yang disorot "
                                "(klik item dulu) atau hasil search — "
                                "centang lain dilepas")
        self._b_only.clicked.connect(self._only_this)
        row.addWidget(self._b_only)
        lay.addLayout(row)
        b_ok = QPushButton("Selesai ✓")
        b_ok.setObjectName("accent")
        b_ok.clicked.connect(self._finish)
        lay.addWidget(b_ok)

        self._counts: list[tuple[Any, int]] = []
        self._shown: dict[str, str] = {}
        # v3.23.9 — state interaksi: dirty = ada perubahan centang
        # belum diterapkan; cancel = Esc (buang perubahan).
        self._dirty = False
        self._cancel = False
        self._build_counts()
        self._populate()

    def _build_counts(self) -> None:
        model = self._model
        name = model.column_name(self._col)
        # State filter aktif utk kolom ini (nilai terpilih dgn 0 baris
        # tetap tampil — parity '(tersembunyi)').
        # v3.23.12 — None vs [] DIBEDAKAN (probe P1-C): None = tanpa
        # filter; [] = filter aktif 0 nilai (tabel 0 baris). Dulu
        # ``state or []`` menyatukan keduanya → popup dibuka ulang
        # menampilkan SEMUA tercentang padahal filter aktif = kosong.
        state = self._view._hf_state(name)
        state_vals = (None if state is None
                      else {("" if v is None else str(v)) for v in state})
        counts: dict[str, int] = {}
        # ------------------------------------------------------------
        # v3.23.9 — JALUR PROVIDER: view memasok daftar nilai dari
        # dataset yang lolos filter LAIN (kolom ini dikecualikan —
        # AutoFilter Excel; lihat DeviasiViewQt._hf_values →
        # engine._filtered_pivot_st). Nilai TERFORMAT engine = nilai
        # yang dicocokkan filter_disp_mask (WYSIWYG + konsisten apply).
        # ------------------------------------------------------------
        provided = self._view._hf_values(name)
        if provided is not None:
            for disp, n in provided:
                d = "" if disp is None else str(disp)
                counts[d] = counts.get(d, 0) + int(n)
            if state_vals is not None:
                for v in state_vals:
                    if v not in counts:
                        counts[v] = 0
            self._shown = {}
            # v3.23.30 — URUTAN ALFABETIS A–Z (temuan user): dulu
            # (-jumlah, nama) = kemunculan terbanyak duluan — JAKARTA
            # (200) tampil di atas BALI (150) sehingga daftar tampak
            # "acak" padahal deterministik. Kini casefold A–Z;
            # kemunculan TIDAK lagi memengaruhi posisi; nilai asli
            # tetap; tie casefold → string mentah ascending.
            self._counts = sorted(
                counts.items(), key=lambda kv: (kv[0].casefold(), kv[0]))
            return
        # ------------------------------------------------------------
        # FALLBACK lama (view tanpa provider): nilai dari df model.
        # ------------------------------------------------------------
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
        # v3.23.5 — AUDIT FIX 2-a#11: LABEL TAMPILAN nilai via model
        # (text_at — format Indonesia '12,50' vs str mentah '12.5');
        # nilai SELEKSI tetap mentah (engine mencocokkan mentah-atau-
        # label — filter_disp_mask).
        # v3.23.8 — AUDIT PERFORMA (probe: menu 'Resto' 4 nilai unik =
        # 45ms di 10k baris — text_at per BARIS): UNIQUE-FIRST — label
        # tampilan dicari per NILAI UNIK (kemunculan pertama), bukan
        # per baris; baris sumber → display via mapping separator.
        shown: dict[str, str] = {}
        if ov is None and len(vals) > 0:
            try:
                first: dict[str, int] = {}
                for src in range(len(vals)):
                    raw = vals.iat[src]
                    disp = "" if raw is None or (
                        isinstance(raw, float) and math.isnan(raw)) \
                        else str(raw)
                    if disp and disp not in first:
                        first[disp] = src
                        if len(first) >= 5000:
                            break
                for disp, src in first.items():
                    d = model.display_row(src)
                    if d < 0:
                        continue
                    txt = model.text_at(d, self._col)
                    if txt:
                        shown[disp] = txt
            except Exception:
                shown = {}
        for val, n in vc.items():
            disp = "" if val is None or (isinstance(val, float)
                                         and math.isnan(val)) \
                else str(val)
            counts[disp] = counts.get(disp, 0) + int(n)
        if state_vals is not None:
            for v in state_vals:
                if v not in counts:
                    counts[v] = 0
        self._shown = shown
        # v3.23.30 — URUTAN ALFABETIS A–Z jalur FALLBACK — kontrak SAMA
        # persis dgn jalur provider di atas (casefold; jumlah diabaikan).
        self._counts = sorted(
            counts.items(), key=lambda kv: (kv[0].casefold(), kv[0]))

    def _populate(self) -> None:
        """Bangun daftar item SEKALI (populasi penuh "_counts").

        v3.23.9 — SEARCH menyembunyikan item (``setHidden``), TIDAK
        membangun ulang daftar: item tak-cocok-query tetap hidup dgn
        centangnya masing-masing (parity Excel — dulu repopulate per
        ketikan membuang perubahan centang user yang belum diterapkan;
        apply saat search aktif juga dulu menjatuhkan centang item
        yang tak terlihat).
        """
        self._list.blockSignals(True)
        self._list.clear()
        name = self._model.column_name(self._col)
        # v3.23.12 — None vs [] dibedakan (parity _build_counts; probe
        # P1-C — lihat docstring kelas poin 7): None = tanpa filter
        # (semua tercentang); [] = filter 0 nilai (semua KOSONG).
        state = self._view._hf_state(name)
        state_vals = (None if state is None
                      else {("" if v is None else str(v)) for v in state})
        all_on = state_vals is None
        empty = not self._counts
        self._list.setVisible(not empty)
        self._empty_lbl.setVisible(empty)
        for disp, n in self._counts:
            label = "(kosong)" if disp == "" \
                else self._shown.get(disp, disp)
            it = QListWidgetItem(f"{label}   ({fmt_id(n)})")
            it.setData(Qt.ItemDataRole.UserRole, disp)
            it.setData(_HF_SEARCH_ROLE, label)   # teks pencarian (tanpa jumlah)
            it.setFlags(Qt.ItemFlag.ItemIsEnabled
                        | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked
                             if (all_on or disp in state_vals)
                             else Qt.CheckState.Unchecked)
            if state_vals is not None and n == 0 and disp in state_vals:
                it.setText(f"{label}   (tersembunyi — lepas filter lain)")
            self._list.addItem(it)
        self._list.blockSignals(False)
        self._apply_search()

    def _apply_search(self) -> None:
        """Sembunyikan item yang tak cocok query (centang tak tersentuh)."""
        q = self._search.text().strip().lower()
        for i in range(self._list.count()):
            it = self._list.item(i)
            hay = str(it.data(_HF_SEARCH_ROLE) or it.text())
            it.setHidden(bool(q) and q not in hay.lower())
        # v3.23.12 — status tombol via satu jalur (search + sorotan +
        # empty-state; dulu hanya search utk _b_only).
        self._update_action_buttons()

    def _update_action_buttons(self) -> None:
        """v3.23.12 — aktif/matikan tombol aksi dari state popup.

        - Pilih Semua / Kosongkan: hidup selama ada item (empty-state
          = no-op senyap dulu — kini mati eksplisit).
        - Hanya Ini: hidup bila search aktif (perilaku lama) ATAU ada
          item ter-sorot (keluhan user — probe P0-A: dulu tombol
          abu-abu walau item sudah di-highlight).
        """
        has_items = self._list.count() > 0
        q = bool(self._search.text().strip())
        cur = self._list.currentItem() is not None
        self._b_all.setEnabled(has_items)
        self._b_clear.setEnabled(has_items)
        self._b_only.setEnabled(has_items and (q or cur))
        # v3.23.56 — tombol urut popup ⧩: hidup selama tabel punya
        # baris (parity gerbang build_sort_menu '(belum ada data)').
        # Empty-state nilai (0 baris) → mati; render sync pasca _apply
        # bisa mengubah jumlah baris → enablement ikut diperbarui.
        _df = self._model.dataframe
        _has_rows = _df is not None and not _df.empty
        self._b_sort_az.setEnabled(_has_rows)
        self._b_sort_za.setEnabled(_has_rows)

    def _on_current_changed(self, _cur, _prev) -> None:
        # v3.23.12 — sorotan item berubah → hidupkan "Hanya Ini".
        self._update_action_buttons()

    def _on_item_changed(self, _item) -> None:
        self._dirty = True

    def _select_all(self) -> None:
        # v3.23.9 — hanya item TERLIHAT (hasil search) yang dicentang —
        # parity Excel "(Select All Search Results)": item tersembunyi
        # oleh search MEMPERTAHANKAN centangnya.
        for i in range(self._list.count()):
            it = self._list.item(i)
            if not it.isHidden():
                it.setCheckState(Qt.CheckState.Checked)
        self._apply()

    def _clear_all(self) -> None:
        """v3.23.12 — "☐ Kosongkan": kebalikan "Pilih Semua".

        Lepas centang semua item TERLIHAT (search-aware — parity
        _select_all yang hanya mencentang yang terlihat; item yang
        disembunyikan search mempertahankan centangnya). Lanjut alur
        standar: user mencentang nilai yang diinginkan, Selesai.
        Semua item terlihat kosong + Selesai = filter 0 nilai → tabel
        0 baris (semantik v3.23.9 — tidak dilepas diam-diam).
        """
        for i in range(self._list.count()):
            it = self._list.item(i)
            if not it.isHidden():
                it.setCheckState(Qt.CheckState.Unchecked)
        self._apply()

    def _only_this(self) -> None:
        """v3.23.12 — "◉ Hanya Ini" dari SOROTAN item atau hasil search.

        - search aktif → centang HANYA nilai yang cocok query (perilaku
          lama _only_search dipertahankan);
        - tanpa search → centang HANYA item yang ter-sorot (currentRow)
          — semua lain dilepas (keluhan user: dulu tombol mati total).
        """
        q = self._search.text().strip().lower()
        if q:
            for i in range(self._list.count()):
                it = self._list.item(i)
                hay = str(it.data(_HF_SEARCH_ROLE) or it.text())
                it.setCheckState(Qt.CheckState.Checked
                                 if q in hay.lower()
                                 else Qt.CheckState.Unchecked)
        else:
            cur = self._list.currentItem()
            if cur is None:
                return
            keep = str(cur.data(Qt.ItemDataRole.UserRole) or "")
            for i in range(self._list.count()):
                it = self._list.item(i)
                it.setCheckState(
                    Qt.CheckState.Checked
                    if str(it.data(Qt.ItemDataRole.UserRole) or "") == keep
                    else Qt.CheckState.Unchecked)
        self._apply()

    def _on_item_double(self, item) -> None:
        """v3.23.12 — double-click item = "hanya ini" + terapkan + tutup.

        Jalur cepat 1 interaksi utk kasus terumum (saring SATU nilai):
        dulu harus uncheck N-1 item manual / ketik search + Hanya Ini
        + Selesai (3 langkah). _apply() me-reset dirty → close() tidak
        dobel-apply (kontrak satu-apply-per-interaksi tetap).
        """
        if not self._counts:
            return
        keep = str(item.data(Qt.ItemDataRole.UserRole) or "")
        for i in range(self._list.count()):
            it = self._list.item(i)
            it.setCheckState(
                Qt.CheckState.Checked
                if str(it.data(Qt.ItemDataRole.UserRole) or "") == keep
                else Qt.CheckState.Unchecked)
        self._apply()
        self.close()

    def _sort_from_menu(self, order) -> None:
        """v3.23.56 — aksi tombol ▲/▼ urut pada popup ⧩ (sort TUNGGAL).

        Jalur: ``DataTable.sort_once`` (indikator tanpa sinyal + model
        langsung) — primitif PERSIS yang dipakai tombol ⇅ Urutkan &
        tombol analisa ▲▼; kebenaran angka/teks/tanggal/kosong/kolom
        khusus = registry model.sort (tanpa logika sort baru).

        Bila ada centang belum-terapkan (dirty): parity Excel — sort
        dari dropdown MEMBAWA seleksi: terapkan dulu. Antrean
        ``set_pending_header_sort`` dipasang SEBELUM ``_apply`` supaya
        render PENGGANTI mengonsumsinya di ujung ``set_dataframe``
        (render async worker Deviasi/IN/Nominal-t1 me-reset indikator
        saat data baru tiba; render sync mengonsumsinya langsung) —
        urutan pilihan user TETAP berlaku pada data baru. Apply no-op
        (seleksi tak berubah → tak ada render) → antrean DILEPAS.
        Lalu urut model kini juga — feedback instan; idempoten pada
        jalur sync (pending sudah konsumsi → sort kedua hasil sama).
        """
        # v3.23.56 — defense-in-depth: tabel yang mengharamkan sort
        # (set_header_sort_allowed(False) — Rincian PO) TIDAK boleh
        # terurut lewat jalur mana pun (tombol memang tersembunyi, tapi
        # method tetap terpanggil-able — guard kontrak hierarki).
        if not getattr(self._view, "_header_sort_allowed", True):
            return
        name = self._sort_name
        df = self._model.dataframe
        if df is None or df.empty or name not in list(df.columns):
            return
        if self._dirty:
            self._view.set_pending_header_sort(name, order)
            fired = self._apply()
            if not fired:
                self._view.clear_pending_header_sort()
            df2 = self._model.dataframe
            if df2 is not None and not df2.empty \
                    and name in list(df2.columns):
                self._view.sort_once(
                    list(df2.columns).index(name), order)
        else:
            self._view.sort_once(list(df.columns).index(name), order)
        self.close()

    def eventFilter(self, obj, ev) -> bool:
        # v3.23.12 — AKSESIBILITAS KEYBOARD: QListWidget default TIDAK
        # men-toggle centang item checkable via Space (hanya mouse) —
        # pengguna keyboard terkunci total dari filter. Space pada item
        # ter-sorot = toggle centangnya (parity QTreeWidget).
        if obj is self._list and ev.type() == QEvent.Type.KeyPress \
                and ev.key() == Qt.Key.Key_Space:
            it = self._list.currentItem()
            if it is not None \
                    and bool(it.flags() & Qt.ItemFlag.ItemIsEnabled):
                it.setCheckState(
                    Qt.CheckState.Unchecked
                    if it.checkState() == Qt.CheckState.Checked
                    else Qt.CheckState.Checked)
                return True
        return super().eventFilter(obj, ev)

    def mousePressEvent(self, event) -> None:
        # v3.23.9 — klik DI LUAR rect popup = TERAPKAN lalu tutup
        # (Excel-like; dulu event ditelan → popup tidak pernah bisa
        # ditutup dengan klik luar). Klik area kosong DI DALAM popup
        # tetap tidak menutup (kontrol tetap hidup — perilaku lama).
        if not self.rect().contains(event.position().toPoint()):
            self._finish()
            event.accept()
            return
        super().mousePressEvent(event)

    def keyPressEvent(self, event) -> None:
        # v3.23.9 — Esc = BATAL: perubahan centang belum-terapkan
        # DIBUANG (dulu SEMUA jalur tutup — termasuk Esc — menerapkan).
        if event.key() == Qt.Key.Key_Escape:
            self._cancel = True
            self.close()
            event.accept()
            return
        super().keyPressEvent(event)

    def hideEvent(self, event) -> None:
        # v3.23.9 — apply HANYA bila ada perubahan belum-terapkan DAN
        # penutupan bukan via Esc. "Selesai"/klik-luar memanggil
        # _finish() dulu (dirty ter-reset di _apply) → tidak dobel.
        if not self._cancel and self._dirty:
            self._apply()
        super().hideEvent(event)

    def _finish(self) -> None:
        """'Selesai ✓' / klik-di-luar: terapkan bila berubah, lalu tutup."""
        if self._dirty:
            self._apply()
        self.close()

    @staticmethod
    def _same_sel(old, new) -> bool:
        """Seleksi setara (None=None; list vs list = himpunan sama)."""
        if old is None or new is None:
            return old is None and new is None
        try:
            return set(map(str, old)) == set(map(str, new))
        except (TypeError, ValueError):
            return False

    def _apply(self) -> bool:
        # v3.23.9 — populasi kosong: TIDAK ada yang bisa diterapkan
        # (dulu 0 item == "semua terpilih" → filter hilang diam-diam
        # saat popup dibuka-tutup pada kondisi 0 baris).
        if not self._counts:
            self._dirty = False
            return False
        # Centang dihitung atas SEMUA item (termasuk yang disembunyikan
        # search — centangnya dipertahankan, parity Excel).
        checked: set[str] = set()
        for i in range(self._list.count()):
            it = self._list.item(i)
            if it.checkState() == Qt.CheckState.Checked:
                checked.add(str(it.data(Qt.ItemDataRole.UserRole) or ""))
        name = self._model.column_name(self._col)
        # Semua nilai POPULASI tercentang = filter dilepas (parity Tk).
        # Seleksi KOSONG = filter AKTIF → 0 baris (semantik Excel —
        # parity Tk v3.9.13: uncheck semua jangan dilepas diam-diam).
        # v3.23.9 — "semua" diukur terhadap _counts (populasi PENUH),
        # bukan item yang terlihat (search): "Pilih Semua" saat search
        # aktif kini = filter SUBSET terlihat, bukan pelepasan filter.
        all_vals = {disp for disp, _n in self._counts}
        if all_vals and checked >= all_vals:
            new_sel: list | None = None
        elif not checked:
            new_sel = []
        else:
            new_sel = sorted(checked)
        self._dirty = False
        if self._same_sel(self._view._hf_state(name), new_sel):
            return False   # v3.23.9 — nilai tak berubah → jangan refresh ulang
        self._view._hf_apply(name, new_sel)
        # v3.23.56 — render SYNC (radar/followup/nominal-t2,t3) mengganti
        # df di dalam _hf_apply → perbarui enablement tombol (mis. hasil
        # 0 baris). Return True = _hf_apply BENAR terpanggil (dipakai
        # _sort_from_menu utk melepas antrean sort saat apply no-op).
        self._update_action_buttons()
        return True


class FilterHeader(QHeaderView):
    """Header dengan tombol funnel ⧩ ala EXCEL di dalam sel (v3.23.8).

    v3.23.8 — DUA perbaikan besar (keluhan user):
    1. SATU SEL UTUH ("kayak Excel"): dulu zona funnel dilukis sebagai
       STRIP TERPISAH di kanan (latar #f8fafc + garis pemisah vertikal
       → tampak seperti 2 sub-kolom "Nama barang | filter" yang makan
       tempat). Kini seksi dilukis UTUH satu sel; ikon funnel melayang
       di kanan-dalam sel (tanpa garis/latar pemisah), hover menyorot
       tombol halus, aktif = merah.
    2. FIX "tombol filter tidak bisa diklik": menu dulu dibuka di
       mousePressEvent → popup (Qt::Popup) meng-grab mouse → event
       RELEASE berikutnya jatuh di luar rect popup → Qt MENUTUP popup
       seketika (menu tak pernah terlihat/usable). Kini menu dibuka di
       mouseReleaseEvent — press hanya dicatat (sort tidak terpicu dari
       zona funnel; klik = press+release pada zona yang sama).
    """

    def __init__(self, table: DataTable) -> None:
        super().__init__(Qt.Orientation.Horizontal, table)
        self._table = table
        self.setSectionsMovable(False)
        # v3.23.25 — PERMINTAAN USER "ketika aku klik header jangan aksi
        # sort": seksi header NON-KLIKABLE. BUKAN sekadar memutus
        # sinyal sectionClicked — QHeaderView sendiri mem-FLIP indikator
        # sort saat seksi diklik (terjadi WALAUI tabel
        # setSortingEnabled(False) — bukti probe v3.23.25: klik kolom
        # tetap mengubah indikator + men-sort via sortIndicatorChanged).
        # clickable=False mematikan MESIN klik seksi Qt (indikator +
        # highlight) SEPENUHNYA: klik area teks = netral total. Dua hal
        # yang TETAP hidup: (1) zona funnel ⧩ — FilterHeader menangani
        # press/release SEBELUM super() (tak tergantung klikable-seksi);
        # (2) RESIZE kolom manual dgn drag tepi — mesin ResizeSection
        # terpisah dari klikable-seksi (kontrak resize v3.23.7 utuh).
        # Urut kini lewat tombol khusus ⇅ Urutkan (open_sort_menu).
        self.setSectionsClickable(False)
        self.setMouseTracking(True)   # hover ikon funnel (tanpa drag)
        self._press_funnel = -1       # seksi funnel saat press aktif
        self._hover_funnel = -1       # seksi funnel yang di-hover

    # ------------------------------------------------------------
    def _funnel_cols(self) -> set[str]:
        return self._table._funnel_cols()

    def _is_funnel(self, logical: int) -> bool:
        name = self._table.model().column_name(logical) \
            if self._table.model() else ""
        return name in self._funnel_cols()

    def _is_in_col(self, logical: int) -> bool:
        """v3.23.10 — kolom IN (In_H-1 / In_H / In_H+1 — raw name
        'In_*'; display dinamis 'IN 24'/'IN 25'/'IN 26' per Tanggal H)?
        Header seksi ini dilukis amber (tanda kolom IN)."""
        m = self._table.model()
        if m is None:
            return False
        try:
            return str(m.column_name(logical)).startswith("In_")
        except Exception:
            return False

    def _draw_funnel_icon(self, painter, rect, logical) -> None:
        """Ikon funnel ⧩ + hover (dipakai jalur funnel BIASA dan jalur
        kolom-IN — v3.23.10 ekstraksi supaya keduanya identik)."""
        from PySide6.QtGui import QBrush, QPolygon
        zone = _hf_zone_px()
        name = self._table.model().column_name(logical)
        active = self._table._hf_state(name) is not None
        hovered = logical == self._hover_funnel
        fr = QRect(rect.right() - zone + 3, rect.top() + 2,
                   zone - 5, rect.height() - 4)
        painter.save()
        if hovered and self.isEnabled() and fr.width() >= 12:
            # sorotan tombol halus ala Excel saat hover
            painter.setRenderHint(painter.RenderHint.Antialiasing,
                                  True)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#e2e8f0"))
            painter.drawRoundedRect(fr, 3, 3)
        cx = fr.center().x()
        cy = fr.center().y()
        w = fr.width() * 0.66
        h = fr.height() * 0.46
        pts = QPolygon([
            QPoint(int(cx - w / 2), int(cy - h / 2)),
            QPoint(int(cx + w / 2), int(cy - h / 2)),
            QPoint(int(cx + w * 0.14), int(cy + h * 0.10)),
            QPoint(int(cx + w * 0.14), int(cy + h / 2)),
            QPoint(int(cx - w * 0.14), int(cy + h / 2)),
            QPoint(int(cx - w * 0.14), int(cy + h * 0.10)),
        ])
        color = QColor(_HF_ACTIVE if active else _HF_IDLE)
        if not active and not hovered:
            color.setAlpha(190)   # idle: halus, tak bersaing dgn judul
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(color))
        painter.drawPolygon(pts)
        painter.restore()

    def _paint_in_section(self, painter, rect, logical) -> None:
        """v3.23.10 — lukis seksi header kolom IN penuh (custom).

        Kenapa custom penuh: QSS 'QHeaderView::section { background:
        #f8fafc }' dilukis STYLE di super().paintSection — overlay
        apapun sebelum super() akan TERTUTUP, overlay setelahnya justru
        menutup teks. Karena itu seksi IN dilukis sendiri: bg amber,
        border kanan/bawah (parity seksi lain), teks (display name
        dinamis 'IN 24' dst.), panah sort bila aktif, ikon funnel ⧩
        bila zona valid — supaya perilaku funnel kolom IN IDENTIK dgn
        kolom lain (v3.23.10: funnel tetap hidup di kolom IN).
        """
        from PySide6.QtGui import QBrush, QPolygon
        m = self._table.model()
        painter.save()
        painter.fillRect(rect, QColor(IN_HEADER_BG))
        # border parity seksi lain (QSS: right+bottom 1px C_BORDER)
        pen = QPen(QColor("#e2e8f0"))
        pen.setWidth(1)
        painter.setPen(pen)
        painter.drawLine(rect.topRight(), rect.bottomRight())
        painter.drawLine(rect.bottomLeft(), rect.bottomRight())
        # area teks: menyempit bila zona funnel aktif (parity Excel)
        zone = _hf_zone_px()
        has_icon = (self._is_funnel(logical)
                    and rect.width() >= _HF_MIN_SECTION)
        text_r = QRect(rect)
        if has_icon:
            text_r.setWidth(max(30, rect.width() - zone + 5))
        name = m.headerData(logical, Qt.Orientation.Horizontal,
                            Qt.ItemDataRole.DisplayRole) or ""
        f = _header_font()
        painter.setFont(f)
        painter.setPen(QColor("#0f172a"))
        pad_h = max(4, round(8 * current_font_px() / UI_FONT_PX))
        tr = text_r.adjusted(pad_h, 0, -2, 0)
        painter.drawText(tr, int(Qt.AlignmentFlag.AlignLeft
                                 | Qt.AlignmentFlag.AlignVCenter),
                         str(name))
        # panah sort bila seksi ini indikator sort aktif
        if self.isSortIndicatorShown() \
                and logical == self.sortIndicatorSection():
            asc = (self.sortIndicatorOrder()
                   == Qt.SortOrder.AscendingOrder)
            ar = QRect(text_r.right() - 12, text_r.top() + 3,
                       8, 8)
            cx, cy = ar.center().x(), ar.center().y()
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor("#0f172a")))
            pts = QPolygon([
                QPoint(cx - 4, cy - 2), QPoint(cx + 4, cy - 2),
                QPoint(cx, cy + (3 if asc else -3))])
            if not asc:
                pts = QPolygon([
                    QPoint(cx - 4, cy + 2), QPoint(cx + 4, cy + 2),
                    QPoint(cx, cy - 3)])
            painter.drawPolygon(pts)
        painter.restore()
        if has_icon:
            self._draw_funnel_icon(painter, rect, logical)

    def paintSection(self, painter, rect, logical):
        if rect.width() < 8:
            super().paintSection(painter, rect, logical)
            return
        # v3.23.10 — kolom IN: seksi amber penuh (custom; funnel ⧩ dan
        # sort tetap hidup — lihat _paint_in_section).
        if self._is_in_col(logical):
            self._paint_in_section(painter, rect, logical)
            return
        if not self._is_funnel(logical):
            super().paintSection(painter, rect, logical)
            return
        # Lukis seksi utuh dgn teks menyempit di kanan (ruang ikon)
        # — TANPA garis pemisah/latar strip (satu sel, ala Excel).
        zone = _hf_zone_px()
        narrowed = QRect(rect)
        narrowed.setWidth(max(30, rect.width() - zone + 5))
        super().paintSection(painter, narrowed, logical)
        # Ikon funnel overlay di kanan-dalam sel
        self._draw_funnel_icon(painter, rect, logical)

    def _hit_funnel(self, pos) -> int:
        logical = self.logicalIndexAt(pos)
        if logical < 0 or not self._is_funnel(logical):
            return -1
        if self.sectionSize(logical) < _HF_MIN_SECTION:
            return -1
        zx = (self.sectionViewportPosition(logical)
              + self.sectionSize(logical) - _hf_zone_px())
        return logical if pos.x() >= zx else -1

    def mousePressEvent(self, event) -> None:
        # v3.23.8 — press pada zona funnel HANYA dicatat (menu dibuka di
        # release — lihat docstring kelas; buka di press = popup tertutup
        # instan oleh event release di luar popup).
        logical = self._hit_funnel(event.position().toPoint())
        if logical >= 0 and event.button() == Qt.MouseButton.LeftButton:
            self._press_funnel = logical
            event.accept()
            return
        self._press_funnel = -1
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        logical = self._hit_funnel(event.position().toPoint())
        if (self._press_funnel >= 0 and logical == self._press_funnel
                and event.button() == Qt.MouseButton.LeftButton):
            self._press_funnel = -1
            self._table._open_hf_menu(logical)
            self._table._hf_hide_until = time.monotonic() + _HF_HIDE_GUARD_S
            event.accept()
            return
        self._press_funnel = -1
        super().mouseReleaseEvent(event)

    def mouseMoveEvent(self, event) -> None:
        logical = self._hit_funnel(event.position().toPoint())
        if logical != self._hover_funnel:
            old = self._hover_funnel
            self._hover_funnel = logical
            if old >= 0:
                self.updateSection(old)
            if logical >= 0:
                self.updateSection(logical)
        if logical >= 0:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.unsetCursor()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        if self._hover_funnel >= 0:
            old = self._hover_funnel
            self._hover_funnel = -1
            self.updateSection(old)
        self.unsetCursor()
        super().leaveEvent(event)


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
    # v3.23.9 — himpunan kolom auto-hidden berubah (fit responsif):
    # dipakai view utk memperbarui indikator transparansi footer.
    auto_hide_changed = Signal()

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
        # v3.23.56 — URUTKAN pada popup ⧩: (a) antrean sort render-
        # berikutnya (dipasang _sort_from_menu saat sort dilakukan
        # BERSAMA perubahan filter yang memicu render — urutan user tak
        # hilang saat set_dataframe me-reset indikator); (b) gerbang
        # boleh-sort per-tabel (default True; Rincian PO mengharamkan
        # — hierarki parent/anak, kontrak v3.23.25 tanpa tombol ⇅).
        self._pending_header_sort: tuple[str, object] | None = None
        self._header_sort_allowed = True

        # v3.23.5 — AUDIT FIX 2-a#6/#7: auto-sort internal Qt DIMATIKAN
        # (dulu ter-wire BERSAMA handler sortIndicatorChanged → model
        # di-sort DUA KALI per klik) — sort TUNGGAL via _on_sort_changed;
        # klik pertama kolom baru = DESCENDING (parity Tk reverse=True;
        # dulu Qt default Ascending + komentar menyesatkan).
        # v3.23.25 — PERMINTAAN USER "ketika aku klik header jangan aksi
        # sort": KLIK HEADER KINI NETRAL — koneksi sectionClicked →
        # _on_header_clicked DIHAPUS TOTAL (method-nya pun dibongkar).
        # Sort kini HANYA lewat tombol khusus '⇅ Urutkan'
        # (open_sort_menu — konsisten di semua tab) + tombol analisa ▲▼
        # deviasi (sort_once). _on_sort_changed TETAP ter-wire: bila
        # kode programatik men-set indikator TANPA blockSignals, sort
        # tunggal tetap jalan (kontrak lama R5 test_ui_qt).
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
        # v3.23.8 — izinkan baris separator grup LEBIH RENDAH dari
        # minimum default 18px (jeda visual ~15px×zoom; baris data
        # tetap >= defaultSectionSize 26 — tidak terdampak)
        self.verticalHeader().setMinimumSectionSize(4)

        self._pending_fit = False
        self._last_fit_w = -1
        self._last_sort_section = -1
        self._narrow_hide: list[str] = []
        self._visible_cols: list[str] | None = None
        self._default_hidden: list[str] = []   # v3.23.10
        self._width_caps: dict[str, int] = {}
        self._priority_cols: list[str] = []
        # v3.23.8 — cache TINGGI BARIS per-konten (kunci kolom __iid):
        # pasca sort, tinggi wrap baris di-re-apply per-kunci (bukan per-
        # indeks — dulu sort menukar konten baris tapi tinggi lama nempel
        # di indeks → baris wrap terpotong/salah-pasang; probe audit §D).
        self._h_cache: dict[str, int] = {}
        # v3.23.8 — cache pengukuran WRAP (teks, lebar) → tinggi: teks
        # berulang (Resto/Satuan/label CEK/nama barang per grup) tak
        # diukur ulang tiap refit — boundingRect TextWordWrap adalah
        # operasi termahal _refit_rows (audit: 100ms utk 2000 baris).
        self._wrap_cache: dict[tuple[str, int], int] = {}
        # v3.23.7 — override visibilitas kolom oleh USER (menu '◱ Kolom'):
        # None = perilaku responsif otomatis (narrow_hide saat sempit);
        # dict = pilihan eksplisit user (dihormati lintas resize/zoom —
        # task §3: "resize manual oleh pengguna" + zoom tak mereset).
        self._user_cols: dict[str, bool] | None = None
        self._no_wrap = False
        self._force_no_wrap = False
        self._in_fit = False
        # v3.23.5 — AUDIT FIX 2-a#13: field _fit_cache (docstring
        # 'LRU fit-cache') mati dihapus — tak pernah diisi/dibaca
        # (hanya .clear()); _fit_ts utk debounce resize tetap.
        self._fit_ts = 0.0
        self._press_check = False
        self._press_check_row = -1
        # v3.23.17 — GERBANG ANTI-DOBEL toggle ✓: (row, waktu) toggle
        # ✓ terakhir — klik kedua pada sel ✓ BARIS SAMA dalam interval
        # dobel-klik Qt diabaikan (lihat _toggle_check_cell).
        self._last_check_toggle: tuple[int, float] | None = None
        # v3.23.9 — himpunan auto-hidden terakhir (utk sinyal perubahan
        # auto_hide_changed — indikator footer view).
        self._last_auto_hidden: frozenset[str] = frozenset()
        # v3.23.14 — lantai konten numerik FIT TERAKHIR (diagnostika/
        # kontrak test: kolom dgn width < lantai = angka terpotong —
        # HARUS kosong; dipakai test_zoom_fit membedakan overflow
        # "terlindungi" (Σ konten > viewport — scrollbar jujur) vs bug
        # fit).
        self._num_hard_last: dict[int, int] = {}

        self.doubleClicked.connect(self._on_double)
        self.clicked.connect(self._on_clicked)
        # v3.23.10 — baris aktif diberi warna saat klik/gerak kursor
        # (permintaan user); seleksi SALIN tetap per-sel. GATE
        # interaksi: QTableView OTOMATIS men-set currentIndex (0,0)
        # saat data pertama termuat — tanpa gate, baris 0 tersiram
        # sejak startup TANPA klik user (bukti probe offscreen).
        # _active_touched hanya menjadi True lewat mouse/keyboard user
        # dan direset saat dataset baru (set_dataframe).
        self._active_touched = False
        self.selectionModel().currentChanged.connect(
            self._on_current_row_changed)
        # v3.23.8 — sort/reset model: re-apply tinggi baris dari cache
        # per-kunci + tinggi separator grup (korektness pasca-sort)
        self._model.modelReset.connect(self._on_model_reset)
        self.horizontalHeader().sortIndicatorChanged.connect(
            self._on_sort_changed)
        # v3.23.25 — sectionClicked TIDAK lagi di-wire ke sort (klik
        # header = NETRAL; urut lewat tombol '⇅ Urutkan' — lihat
        # open_sort_menu). sectionResized/vrange tetap ter-wire.
        self.horizontalHeader().sectionResized.connect(
            self._on_section_resized)
        # v3.23.7 — muncul/hilangnya scrollbar VERTIKAL mengubah lebar
        # viewport ±14px TANPA resizeEvent tabel (frame tak berubah) →
        # fit yang dihitung sebelum vbar muncul bisa meluap tipis
        # (probe: 1320 vs 1306 = scrollbar 14px). rangeChanged = saat
        # rentang vbar berubah (data termuat / tinggi baris berubah).
        self.verticalScrollBar().rangeChanged.connect(
            self._on_vrange_changed)
        self.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._on_context_menu)

    # ------------------------------------------------------------
    # API funnel
    # ------------------------------------------------------------
    def setup_header_filters(
            self, cols: list[str] | set[str] | None,
            apply_fn: Callable[[str, list | None], None] | None = None,
            state_fn: Callable[[str], list | None] | None = None,
            values_fn: Callable[[str], list | None] | None = None) -> None:
        """v3.23.9 — ``values_fn``: provider daftar nilai popup ⧩.

        ``values_fn(col)`` → ``list[(nilai_terformat, jumlah)]`` dari
        dataset yang masih lolos filter LAIN (kolom ``col`` sendiri
        dikecualikan — AutoFilter Excel) atau ``None`` = fallback ke
        nilai df model (perilaku lama). View deviasi memasok provider
        dari ``engine._filtered_pivot_st`` supaya popup TIDAK kehilangan
        nilai yang difilter kolomnya sendiri (bug P0 v3.23.9).
        """
        self._hf_cols = set(cols or ())
        self._hf_apply = apply_fn
        self._hf_state_fn = state_fn
        self._hf_values_fn = values_fn

    def _funnel_cols(self) -> set[str]:
        return self._hf_cols

    def _hf_values(self, name: str) -> list | None:
        """Daftar nilai popup via provider view (None = fallback df)."""
        fn = getattr(self, "_hf_values_fn", None)
        if fn is None:
            return None
        try:
            return fn(name)
        except Exception:
            return None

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

    # ------------------------------------------------------------
    # v3.23.56 — API URUTKAN pada popup ⧩ (filter header)
    # ------------------------------------------------------------
    def set_header_sort_allowed(self, allowed: bool) -> None:
        """v3.23.56 — gerbang sort popup ⧩ per-tabel (default True).

        False = popup ⧩ kolom tabel ini MENYEMBUNYIKAN tombol
        '▲ Urutkan A–Z / Terkecil–Terbesar' & '▼ Urutkan Z–A /
        Terbesar–Terkecil'. Dipakai tabel yang SENGAJA mengharamkan
        sorting flat: Rincian PO (sort memecah hierarki parent/anak —
        anak ber-kolom-kunci kosong terpencar dari PO-nya; kontrak
        v3.23.25: tanpa tombol ⇅, klik header netral).
        """
        self._header_sort_allowed = bool(allowed)

    def set_pending_header_sort(self, name: str, order) -> None:
        """v3.23.56 — antre urutan kolom utk render pengganti BERIKUTNYA.

        Dipasang popup ⧩ `_sort_from_menu` SEBELUM `_apply()` supaya:
        render SYNC (radar/followup/nominal-t2,t3) mengonsumsinya di
        ujung ``set_dataframe``; render ASYNC (worker Deviasi/Rekap
        IN/Nominal-t1) mengonsumsinya saat data baru tiba. Konsumsi =
        SEKALI (set_dataframe me-reset indikator sort — tanpa antrean,
        urutan pilihan user hilang saat data diganti). Jalur sort LAIN
        (⇅ toolbar / ▲▼ analisa) TIDAK pernah mengisi antrean →
        perilaku mereka tak berubah sama sekali.
        """
        self._pending_header_sort = (str(name), order)

    def clear_pending_header_sort(self) -> None:
        """v3.23.56 — lepas antrean (apply filter no-op: tak ada render
        pengganti yang akan mengonsumsinya — _sort_from_menu)."""
        self._pending_header_sort = None

    def _open_hf_menu(self, logical: int) -> None:
        # v3.23.10 — FIX P0 "filter header tidak bisa diklik":
        # _HeaderFilterMenu dulu dibuat PARENTLESS dan hanya dipegang
        # variabel LOKAL metode ini → begitu return, tidak ada lagi
        # referensi Python dan tak ada parent C++ → PySide6 GC
        # menghancurkan widget C++ SEKETIKA (popup muncul <1 frame,
        # tak pernah terlihat user — di semua tab; probe reproduksi
        # v3.23.10: klik nyata → _open_hf_menu terpanggil → 150ms
        # kemudian popup LENYAP dari topLevelWidgets).
        # FIX: (a) parent = tabel (ownership pindah ke C++ — bebas GC),
        # (b) referensi aktif self._hf_active_menu, (c) menu lama
        # ditutup+deleteLater sebelum buka baru (tak menumpuk).
        # Catatan: menutup menu lama memicu hideEvent → kontrak tetap
        # konsisten (klik-di-luar = terapkan bila dirty — membuka
        # popup lain adalah klik di luar popup lama).
        old = getattr(self, "_hf_active_menu", None)
        if old is not None:
            try:
                if old.isVisible():
                    old.close()
                old.deleteLater()
            except RuntimeError:
                pass   # wrapper C++ sudah mati (deleteLater sebelumnya)
        menu = _HeaderFilterMenu(self, logical, parent=self)
        self._hf_active_menu = menu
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
                      force_no_wrap: bool = False,
                      priority_cols: list[str] | None = None,
                      default_hidden: list[str] | None = None) -> None:
        """v3.23.7 — ``priority_cols``: kolom bisnis UTAMA (Nama Barang,
        Deviasi, dst.) yang (a) tidak pernah disembunyikan otomatis oleh
        narrow_hide responsif, dan (b) saat lebar menyempit menyusut lebih
        sedikit daripada kolom sekunder (task §3 fit-to-width).

        v3.23.10 — ``default_hidden``: kolom anggota visible_cols yang
        disembunyikan DEFAULT (tawarkan di menu ◱ Kolom — dicentang
        mati sejak awal; user bisa mengaktifkan; override user menang
        permanen). Beda dgn mengeluarkannya dari visible_cols: itu
        berarti kolom TIDAK DITAWARKAN menu sama sekali (kontrak kolom
        view) — default_hidden berarti DITAWARKAN tapi nonaktif default.
        """
        self._narrow_hide = list(narrow_hide or [])
        self._visible_cols = list(visible_cols) if visible_cols else None
        self._default_hidden = list(default_hidden or [])
        self._width_caps = dict(width_caps or {})
        self._force_no_wrap = bool(force_no_wrap)
        self._priority_cols = list(priority_cols or [])
        self._h_cache = {}   # v3.23.8 — data baru = konten baru
        # v3.23.40 — AUDIT PERF: retensi _wrap_cache lintas set_dataframe
        # DICOBA & DIGUGURKAN (bukti benchmark 900k sama-hari: re-render
        # filter TIDAK membaik (+13% render-only) sementara RAM peak naik
        # +89 MB & final RSS +115 MB — tekanan memori memperlambat paint/
        # scroll di tempat lain). Keputusan: RAM terkendali menang; cache
        # wrap tetap per-render (ukur ulang murah setelah zoom saja via
        # zoom_refresh). Laporan: docs/PERF_AUDIT_v3.23.40.md.
        self._wrap_cache = {}
        self._model.set_dataframe(df)
        # v3.23.10 — dataset/refresh: baris aktif & gate interaksi
        # direset (identitas baris lama tak bermakna di data baru;
        # current index otomatis (0,0) pasca load tak menyalakan tint).
        self._active_touched = False
        try:
            self._model.set_active_row(-1)
        except RuntimeError:
            pass
        # Terapkan visibilitas kolom — kolom helper '__*' SELALU
        # disembunyikan (internal row-key/fingerprint — bukan data
        # pengguna; FIX audit: view yang lupa visible_cols menampilkan
        # kolom sampah `__iid`/`__fp`).
        # v3.23.11 — AUDIT UI (P1): guard `not df.empty` dihapus —
        # df KOSONG (0 baris, kolom terdefinisi) kini juga menyembunyikan
        # '__*'; dulu jalur 0-baris melewati loop ini sepenuhnya sehingga
        # kolom internal bocor ke header saat tabel difilter kosong
        # (bukti probe: Radar 0 anomali menampilkan kolom `__iid`).
        if df is not None:
            _vis = set(self._visible_cols) \
                if self._visible_cols is not None else None
            for i, c in enumerate(df.columns):
                hidden = str(c).startswith("__")
                if not hidden and _vis is not None:
                    hidden = str(c) not in _vis
                if not hidden and str(c) in self._default_hidden:
                    hidden = True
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
        # v3.23.56 — URUTKAN pada popup ⧩: konsumsi antrean sort SEKALI
        # di ujung pemuatan data. Render pengganti (filter apply dari
        # popup, kategori ganti, dsb.) me-reset indikator & mengganti
        # urutan — antrean membuat urutan yang user pilih via popup ⧩
        # tetap berlaku pada data baru (setelah sort_desc default di-
        # atas — urut eksplisit user MENANG, mis. Radar sort_desc
        # 'Rasio'). Hanya diisi _sort_from_menu (sort + perubahan
        # filter sekaligus); jalur sort lain tak tersentuh.
        if self._pending_header_sort is not None:
            _sname, _sorder = self._pending_header_sort
            self._pending_header_sort = None
            if (df is not None and not df.empty
                    and _sname in list(df.columns)):
                self.sort_once(list(df.columns).index(_sname), _sorder)

    def apply_default_order(self) -> None:
        """Kembali ke urutan default + lepas indikator sort."""
        self.horizontalHeader().setSortIndicator(-1,
                                                 Qt.SortOrder.AscendingOrder)
        self._model.apply_default_order()

    def visible_column_names(self) -> list[str]:
        df = self._model.dataframe
        return [str(c) for i, c in enumerate(df.columns)
                if not self.isColumnHidden(i)]

    def auto_hidden_columns(self) -> list[str]:
        """v3.23.9 — kolom yang disembunyikan OTOMATIS oleh fit responsif
        (mode otomatis saja; override user = tak ada auto-hide).

        Dipakai view utk INDIKATOR transparan (footer "N kolom
        disembunyikan otomatis — ◱ Kolom") — kolom tak lagi hilang
        diam-diam tanpa jejak (task §B: jangan menyembunyikan kolom
        secara diam-diam tanpa indikator).

        v3.23.10 — kolom DEFAULT-TERSEMBUNYI view (``default_hidden``,
        mis. 'Dev. Bulan Lalu' di Deviasi GR/PCS) TIDAK dihitung
        auto-hidden: itu keputusan default view (bisa dimunculkan
        user), bukan hasil fit responsif.
        """
        if self._user_cols is not None:
            return []
        dh = set(self._default_hidden)
        out: list[str] = []
        for name in self._menu_column_names():
            if name in dh:
                continue   # default-hidden view — bukan auto-hide
            try:
                idx = list(self._model.dataframe.columns).index(name)
            except ValueError:
                continue
            if self.isColumnHidden(idx):
                out.append(name)
        return out

    def default_hidden_columns(self) -> list[str]:
        """v3.23.10 — kolom bisnis yang disembunyikan DEFAULT oleh view
        (``default_hidden``; mode otomatis saja — override user
        menghapus konsep default). Dipakai view utk catatan footer
        ("Dev. Bulan Lalu disembunyikan default — ◱ Kolom") supaya
        keputusan default tidak hilang diam-diam tanpa jejak.
        """
        if self._user_cols is not None:
            return []
        out: list[str] = []
        for name in self._default_hidden:
            try:
                idx = list(self._model.dataframe.columns).index(name)
            except ValueError:
                continue
            if self.isColumnHidden(idx):
                out.append(name)
        return out

    # ------------------------------------------------------------
    # Interaksi
    # ------------------------------------------------------------
    def _on_current_row_changed(self, cur: QModelIndex,
                                _prev: QModelIndex) -> None:
        """v3.23.10 — baris aktif (klik/kursornya) diberi latar —
        pembaruan via model.set_active_row (repaint 2 baris saja).

        Hanya bila user sudah berinteraksi (_active_touched) — current
        index OTOMATIS (0,0) pasca load tidak menyalakan tint."""
        if not self._active_touched:
            return
        try:
            self._model.set_active_row(cur.row() if cur.isValid() else -1)
        except RuntimeError:
            pass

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
        # v3.23.10 — navigasi keyboard user → izinkan tint baris aktif
        self._active_touched = True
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
        # v3.23.10 — interaksi user nyata → izinkan tint baris aktif
        self._active_touched = True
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
                self._toggle_check_cell(idx)
        self._press_check = False

    def _toggle_check_cell(self, idx) -> None:
        """v3.23.17 — toggle ✓ SATU sel (dipakai mouseRelease; jalur
        langsung utk test) + GERBANG ANTI-DOBEL.

        AKAR BUG (user: "sepertinya ada bug ketika aku klik follow up
        pada tab deviasi gr dan deviasi pcs ... ketika klik muncul pop
        up yang mana itu harusnya pop up konfirmasi sepertinya
        ketrigger"): dobel-klik di area sel ✓ = DUA toggle beruntun —
        klik-1 menambahkan baris ke daftar ☑ (silent, by design),
        klik-2 LANGSUNG melepasnya → dialog konfirmasi "Keluarkan dari
        daftar Follow Up?" meledak tepat setelah user BARU menambah
        (atau saat user men-dobel-klik dengan refleks membuka detail).
        Konfirmasi unfollow (kontrak v3.12.3) hanya utk UNCEK disengaja
        — klik tunggal.

        Gerbang: klik ✓ kedua pada BARIS SAMA dalam interval
        doubleClickInterval() Qt diabaikan (no-op). Klik ✓ baris lain
        / klik tunggal lambat / keyboard (setData langsung) tak
        tersentuh. Parity Tk: handler _on_tree_click hanya Button-1
        (dobel-klik Tk = 2× Button-1 — kelas bug sama; Tk = UI
        regresi legacy, jalur produksi Qt yang diperbaiki)."""
        now = time.monotonic()
        prev = self._last_check_toggle
        if (prev is not None and prev[0] == idx.row()
                and (now - prev[1]) * 1000.0
                < QApplication.doubleClickInterval()
                and self._model._is_check_cell(idx.column())):
            return
        cur = idx.data(Qt.ItemDataRole.CheckStateRole)
        new = (Qt.CheckState.Unchecked
               if cur == Qt.CheckState.Checked
               else Qt.CheckState.Checked)
        self._model.setData(idx, new, Qt.ItemDataRole.CheckStateRole)
        self._last_check_toggle = (idx.row(), now)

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
            # v3.23.46 — AUDIT DEEP FIX (P1): "Salin Semua Baris Tampil"
            # / Ctrl+C-tanpa-seleksi kini iterasi BARIS TAMPILAN
            # (display) — dulu range(len(df)) memakai jumlah baris SUMBER
            # sbg rentang display: pada tabel ber-separator grup
            # (rowCount = len(df) + jumlah_separator) baris AKHIR
            # terpotong & text_at salah-petakan (baris kosong di posisi
            # separator, isi bergeser, data ekor hilang senyap).
            rows = [r for r in range(model.rowCount())
                    if not model.is_separator(r)]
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
        # v3.23.46 — cap 20000 dilaporkan jujur (dulu emit len(rows)
        # walau hanya 20000 yang benar-benar tersalin).
        self.copied.emit(min(len(rows), 20000), len(cols))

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
        # v3.23.46 — cap 20000 dilaporkan jujur (parity _copy_rows_tsv).
        self.copied.emit(min(len(rows), 20000), len(cols))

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
        # v3.23.7 — task §3: akses universal menu kolom (submenu) —
        # kolom sekunder yg disembunyikan default compact dapat
        # diaktifkan kembali dari klik-kanan tabel mana pun.
        df = self._model.dataframe
        if df is not None and not df.empty:
            menu.addSeparator()
            sub = menu.addMenu("◱ Kolom…")
            self._last_col_acts = self._column_menu_actions(sub)
            act_col_all = sub.addAction("Tampilkan semua kolom")
            act_col_auto = sub.addAction("↺ Otomatis (responsive)")
        else:
            act_col_all = act_col_auto = None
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
        elif act_col_all is not None and act in (act_col_all, act_col_auto):
            self._apply_column_menu_choice(act, act_col_all, act_col_auto,
                                           {})
        elif act is not None and act_col_all is not None \
                and act.isCheckable():
            # toggle kolom dari submenu konteks
            self._toggle_column_from_action(act)
        # v3.23.46 — AUDIT DEEP FIX: menu dihapus usai exec (dulu
        # QMenu menumpuk sebagai anak tabel sepanjang sesi — pola
        # _HeaderFilterMenu._open_hf_menu deleteLater sudah benar).
        menu.deleteLater()

    # ------------------------------------------------------------
    # v3.23.7 — menu kolom generik (task §3: compact default + kolom
    # sekunder tetap dapat diaktifkan lewat menu Kolom)
    # ------------------------------------------------------------
    def _menu_column_names(self) -> list[str]:
        """Nama kolom yang BOLEH diatur user: bukan '__*' internal,
        bukan '✓', dan (bila view membatasi visible_cols) hanya anggota
        set tsb — kontrak kolom view tidak dilanggar."""
        df = self._model.dataframe
        if df is None or df.empty:
            return []
        allowed = (set(self._visible_cols)
                   if self._visible_cols is not None else None)
        out = []
        for c in df.columns:
            name = str(c)
            if name.startswith("__") or name == "✓":
                continue
            if allowed is not None and name not in allowed:
                continue
            out.append(name)
        return out

    def _column_menu_actions(self, menu: QMenu) -> dict[str, object]:
        """Isi ``menu`` dgn action kolom checkable; return name→action."""
        acts: dict[str, object] = {}
        df = self._model.dataframe
        for name in self._menu_column_names():
            i = list(df.columns).index(name)
            disp = self._model.headerData(
                i, Qt.Orientation.Horizontal,
                Qt.ItemDataRole.DisplayRole) or name
            act = menu.addAction(str(disp))
            act.setCheckable(True)
            act.setChecked(not self.isColumnHidden(i))
            acts[name] = act
        return acts

    def _seed_user_cols(self) -> None:
        """Bekukan visibilitas kolom saat ini sbg override user."""
        if self._user_cols is not None:
            return
        df = self._model.dataframe
        self._user_cols = {
            name: not self.isColumnHidden(list(df.columns).index(name))
            for name in self._menu_column_names()}

    def _toggle_column_from_action(self, act) -> None:
        df = self._model.dataframe
        for name, a in getattr(self, "_last_col_acts", {}).items():
            if a is act:
                self._seed_user_cols()
                self._user_cols[name] = not self._user_cols.get(name, True)
                idx = list(df.columns).index(name)
                self.setColumnHidden(idx, not self._user_cols[name])
                self._auto_columns()
                return

    def open_column_menu(self, btn=None) -> None:
        """Popup menu pemilihan kolom (dipakai tombol '◱ Kolom' toolbar
        tabel + submenu klik-kanan). Kolom TIDAK dihapus dari data/
        export — hanya visibilitas tampilan (task §3)."""
        menu = QMenu(self)
        act_all = menu.addAction("Tampilkan semua kolom")
        menu.addSeparator()
        self._last_col_acts = self._column_menu_actions(menu)
        menu.addSeparator()
        act_auto = menu.addAction("↺ Otomatis (responsive layar sempit)")
        if btn is not None:
            target = btn.mapToGlobal(btn.rect().bottomLeft())
        else:
            from PySide6.QtGui import QCursor
            target = QCursor.pos()
        result = menu.exec(target)
        # v3.23.46 — AUDIT DEEP FIX: menu dihapus usai exec (SEBELUM
        # early-return — jalur batal pun tak bocor).
        menu.deleteLater()
        if result is None:
            return
        self._apply_column_menu_choice(result, act_all, act_auto,
                                       self._last_col_acts)

    def _apply_column_menu_choice(self, act, act_all, act_auto,
                                  col_acts: dict) -> None:
        df = self._model.dataframe
        if df is None or df.empty:
            return
        if act == act_all:
            # eksplisit semua tampil (override user; bukan mode auto)
            self._seed_user_cols()
            for name in self._menu_column_names():
                self._user_cols[name] = True
                self.setColumnHidden(
                    list(df.columns).index(name), False)
            self._auto_columns()
            return
        if act == act_auto:
            # kembali ke perilaku responsif otomatis (narrow_hide)
            self._user_cols = None
            self._auto_columns()
            return
        # toggle satu kolom (dari dict name→action)
        for name, a in col_acts.items():
            if a is act:
                self._seed_user_cols()
                self._user_cols[name] = not self._user_cols.get(name, True)
                self.setColumnHidden(
                    list(df.columns).index(name),
                    not self._user_cols[name])
                self._auto_columns()
                return

    def _on_sort_changed(self, logical: int, order) -> None:
        # Sort TUNGGAL (auto-sort internal Qt dimatikan — audit 2-a#6).
        # v3.23.25 — satu-satunya produsen programatik adalah kode yang
        # men-set indikator tanpa blockSignals; klik header sudah NETRAL
        # (penghapusan _on_header_clicked — permintaan user).
        if logical < 0:
            return
        self._last_sort_section = logical
        self._model.sort(logical, order)

    def _clear_sort(self) -> None:
        """v3.23.25 — pulihkan urutan asli + hapus indikator sort
        (action '✕ Tanpa Urutan' menu ⇅ Urutkan)."""
        self._model.apply_default_order()
        hdr = self.horizontalHeader()
        hdr.blockSignals(True)
        try:
            hdr.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        finally:
            hdr.blockSignals(False)
        self._last_sort_section = -1

    def build_sort_menu(self):
        """v3.23.25 — BANGUN menu urut TANPA exec (dipisah dari
        open_sort_menu supaya headless-testable — pola
        _build_export_metrics_dialog v3.23.22: QMenu.exec tak bisa
        di-patch dari Python di PySide6 — method builtin Shiboken).

        Kontrak arah (parity perilaku klik-header lama — dipelajari
        user: klik pertama kolom BARU = TURUN dulu):
          • kolom BARU → DESC (▼ Turun: angka terbesar / Z-A)
          • kolom SAMA (klik ulang) → toggle arah (▼↔▲)
          • '✕ Tanpa Urutan' → apply_default_order + indikator −1
            (aktif hanya bila pernah di-sort — model.can_restore_order)
        Panah pada label action = arah yang DITERAPKAN saat diklik
        (kolom aktif menampilkan panah BERIKUTNYA = kebalik arah kini).
        v3.23.26 — kolom ✓ (centang follow-up) kini ikut ditawarkan
        (label '✓ Follow Up', posisi pertama) bila tabel punya kolom
        cek yang terlihat — ▼ Turun = ☑ lebih dulu.
        """
        from PySide6.QtWidgets import QMenu
        menu = QMenu(self)
        df = self._model.dataframe
        if df is None or df.empty:
            act = menu.addAction("(belum ada data)")
            act.setEnabled(False)
            return menu
        hdr = self.horizontalHeader()
        cur = hdr.sortIndicatorSection()
        cur_order = hdr.sortIndicatorOrder()
        title = menu.addAction("URUTKAN KOLOM")
        title.setEnabled(False)
        menu.addSeparator()
        # v3.23.26 — kolom ✓ (centang follow-up) ikut menu urut (user:
        # "atau bisa sort juga pada bagian itu") bila model punya kolom
        # cek yang TERLIHAT: posisi PERTAMA (parity posisi kolom ✓ di
        # tabel), label deskriptif '✓ Follow Up' (header kolom ✓ hanya
        # karakter '✓' — terlalu ringkas utk menu).
        names = self._menu_column_names()
        _chk = getattr(self._model, "_check_col", None)
        if _chk and _chk in list(df.columns) and _chk not in names:
            _ci = list(df.columns).index(_chk)
            if not self.isColumnHidden(_ci):
                names.insert(0, _chk)
        for name in names:
            i = list(df.columns).index(name)
            disp = str(self._model.headerData(
                i, Qt.Orientation.Horizontal,
                Qt.ItemDataRole.DisplayRole) or name)
            if name == _chk:
                disp = "✓ Follow Up"
            if i == cur and cur >= 0:
                # kolom sama → TOGGLE (panah = kebalik arah kini)
                nxt = (Qt.SortOrder.AscendingOrder
                       if cur_order == Qt.SortOrder.DescendingOrder
                       else Qt.SortOrder.DescendingOrder)
            else:
                # kolom baru → TURUN dulu (parity klik-header lama)
                nxt = Qt.SortOrder.DescendingOrder
            arrow = ("▲" if nxt == Qt.SortOrder.AscendingOrder
                     else "▼")
            act = menu.addAction(f"{arrow}  {disp}")
            act.setToolTip(
                "Urut " + ("naik" if nxt == Qt.SortOrder.AscendingOrder
                           else "turun")
                + " berdasar kolom ini; klik kolom sama lagi = "
                  "balik arah")
            # closure per-action (bukan menu.exec return) — aman
            # terhadap menu dibuka ulang & headless test.
            act.triggered.connect(
                lambda _=False, i=i, nxt=nxt: self.sort_once(i, nxt))
        menu.addSeparator()
        act_reset = menu.addAction("✕ Tanpa Urutan (urutan asli)")
        act_reset.setEnabled(self._model.can_restore_order())
        act_reset.triggered.connect(lambda: self._clear_sort())
        return menu

    def open_sort_menu(self, btn=None) -> None:
        """v3.23.25 — menu urut EKSPLISIT (pengganti klik-header-sort
        yang dihapus per permintaan user: "sediakan tombol sort khusus
        aja"). Menu dibangun oleh build_sort_menu (dipisah utk test)."""
        menu = self.build_sort_menu()
        if btn is not None:
            target = btn.mapToGlobal(btn.rect().bottomLeft())
        else:
            from PySide6.QtGui import QCursor
            target = QCursor.pos()
        menu.exec(target)
        # v3.23.46 — AUDIT DEEP FIX: menu dihapus usai exec (parity
        # _on_context_menu/open_column_menu).
        menu.deleteLater()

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
        # v3.23.7 — ambang 24→6px: perubahan viewport kecil (munculnya
        # vbar, settle layout) dulu diabaikan → lebar kolom basi meluap
        # tipis (probe: Σ1320 vs vp1306). Refit murah — aman dipicu sering.
        # v3.23.40 — audit perf: fit per-event TETAP sinkron (BUKAN
        # debounce — dicoba & digugurkan: settle-fit pasca show/layout
        # wajib selesai <30 ms, kontrak W2 test zoom Σ kolom ≤ viewport;
        # biaya fit sendiri sudah turun drastis lewat retensi _wrap_cache
        # — pengukuran boundingRect, komponen termahal _refit_rows, tak
        # lagi diulang per re-render).
        if abs(w - self._last_fit_w) > 6:
            self._pending_fit = True
            self._auto_columns()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        # v3.23.8 — AUDIT PERFORMA: pindah tab warm dulu SELALU refit
        # (140ms utk 2000 baris) padahal tak ada perubahan. Refit kini
        # hanya bila (a) ada fit tertunda (data/zoom baru) ATAU (b) lebar
        # viewport berubah sejak fit terakhir (geometri basi — tabel di
        # tab tersembunyi). Tak berubah = lebar fit terakhir MASIH lebar
        # viewport saat ini → skip aman.
        if (not self._pending_fit
                and abs(self.viewport().width() - self._last_fit_w) <= 2):
            return
        self._pending_fit = True
        self._auto_columns()

    def _on_vrange_changed(self, _mn, _mx) -> None:
        """v3.23.7 — viewport menyusut ±14px saat scrollbar vertikal
        MUNCUL setelah fit (tanpa resizeEvent). Cek murah: bila lebar
        terpasang meluap viewport DAN fit terakhir di lebar berbeda →
        jadwalkan refit (debounce via _fit_ts; konvergen — refit tak
        mengubah range bila sudah muat)."""
        if self._in_fit:
            return
        try:
            vp = self.viewport().width()
            if vp <= 0 or abs(vp - self._last_fit_w) <= 2:
                return
            model = self._model
            df = model.dataframe
            if df is None or df.empty:
                return
            over = sum(self.columnWidth(c) for c in range(model.columnCount())
                       if not self.isColumnHidden(c)) - vp
            if over > 2:
                self._pending_fit = True
                self._auto_columns()
        except Exception:
            pass

    def _auto_columns(self, sample: int = 250, cap: int = 420,
                      min_w: int | None = None) -> None:
        # v3.23.8 — AUDIT PERFORMA: tabel TERSEMBUNYI menunda fit ke saat
        # tampil (viewport stale = hasil fit salah + boros: pipeline load
        # memicu fit di 9 tab tak terlihat). showEvent memfit dgn geometri
        # final; _pending_fit menjaga tak ada fit yang hilang.
        if not self.isVisible():
            self._pending_fit = True
            return
        self._pending_fit = False
        model = self._model
        df = model.dataframe
        # v3.23.11 — AUDIT UI (P2): dulu `df.empty` (0 baris) langsung
        # return — header tabel kosong TIDAK pernah difit → seksi jadi
        # default 100px & teks header panjang TERPOTONG (bukti probe:
        # 'Tanggal Kejadian' Radar 100px < 108px yang dibutuhkan).
        # Kini df 0-baris TAPI berkolom tetap difit berdasar LEBAR
        # HEADER (tanpa sampel baris — n_rows=0). Hanya df TANPA kolom
        # (pd.DataFrame()) yang dilewati.
        if df is None or len(df.columns) == 0:
            return
        self._last_fit_w = self.viewport().width()
        avail = self.viewport().width()
        n_cols = len(df.columns)
        # v3.23.8 — BASIS VISIBILITAS REVERSIBEL (fix bug laten v3.23.7):
        # fit SELALU mulai dari SET PENUH kolom view (non-__* ∩
        # visible_cols), lalu narrow_hide menyembunyikan yang DIPERLUKAN
        # SAAT INI. Dulu basis = state tersembunyi saat ini → kolom yang
        # disembunyikan di zoom besar TIDAK PERNAH kembali saat zoom
        # kecil (tertutupi fit geometri-stale tabel tersembunyi saat
        # load — kolom tersembunyi sejak awal). Siklus zoom kini
        # simetris: sempit → sembunyi, lega → TAMPIL kembali.
        _vis_set = (set(self._visible_cols)
                    if self._visible_cols is not None else None)
        visible = [i for i in range(n_cols)
                   if not str(df.columns[i]).startswith("__")
                   and (_vis_set is None
                        or str(df.columns[i]) in _vis_set)]

        # v3.23.7 — metrik fit IKUT ZOOM (task §3/§6): padding sel &
        # lebar minimum kolom diskalakan dgn font aktif — di 70% kolom
        # boleh lebih sempit (font 8px), di 120% lebih lebar (14px).
        # Tanpa ini 16 kolom deviasi dgn floor 84px tetap = scrollbar
        # di 1366@80% (probe: Σ1396 > vp1320).
        k = current_font_px() / UI_FONT_PX
        pad = max(16, round(26 * k))
        min_w_eff = (int(min_w) if min_w is not None
                     else max(52, round(84 * k)))

        hfm = _header_metrics().horizontalAdvance
        floors: dict[int, int] = {}
        widths: dict[int, int] = {}
        hws: dict[int, int] = {}
        n_rows = min(sample, len(df))
        for c in visible:
            name = model.headerData(c, Qt.Orientation.Horizontal,
                                    Qt.ItemDataRole.DisplayRole) or ""
            hw = hfm(str(name)) + pad
            if str(df.columns[c]) in self._hf_cols:
                # v3.23.8 — ruang ikon funnel dalam-sel (skala zoom;
                # dulu strip terpisah 22px)
                hw += _hf_zone_px()
            hws[c] = hw
            w = hw
            for r in range(n_rows):
                text = model.text_at(r, c)
                if text:
                    if len(text) > 60:
                        text = text[:60]
                    tw = hfm(text) + pad
                    w = max(w, tw)
            cap_c = self._width_caps.get(str(df.columns[c]), cap)
            floors[c] = min(max(min_w_eff, hw), cap_c)
            # v3.23.7 — kolom funnel ⧩ floor minimal 60px (gerbang
            # hit-test klik funnel kini 44px — v3.23.8 — namun 60px
            # menjaga zona ikon + judul layak terbaca; fit menjamin
            # ini, gerbang 44 hanya utk resize-manual user)
            if str(df.columns[c]) in self._hf_cols:
                floors[c] = max(floors[c], 60)
            widths[c] = min(w, cap_c)

        # v3.23.14 — ANGKA TAK BOLEH TERPOTONG (user: "pada tab pivot
        # angka nya tidak kelihatan atau terpotong, pastikan semua
        # terlihat dan tidak terpotong"): kolom NUMERIK diberi
        # HARD-FLOOR = lebar konten TERLEBAR kolom — dihitung dari SCAN
        # PENUH ber-stride (≤800 sampel merata, bukan hanya 250 baris
        # pertama yang bisa melewatkan nilai terlebar di tabel besar)
        # — lalu DIKECUALIKAN dari semua pass penyusutan fit (pass-2
        # slack & pass-3 cukur lihat _fit_widths). Kolom teks tetap
        # boleh ter-elide (tooltip menampilkan utuh), angka TIDAK —
        # digit terpotong tidak terbaca. Deteksi: kolom dinyatakan
        # numeric oleh view (set_numeric_columns) ATAU heuristik ≥60%
        # sel sampel cocok pola angka-terformat. Bila Σ hard-floor
        # melebihi viewport, sisa kelebihan dibawa scrollbar horizontal
        # (data tetap utuh terlihat — lebih jujur daripada memotong
        # digit tengah; narrow_hide responsif tetap menyembunyikan
        # kolom sekunder dulu seperti biasa).
        num_hard: dict[int, int] = {}
        n_df = len(df)
        _mnum = getattr(self._model, "_numeric_cols", None) or set()
        # audit — scan angka di RUANG DISPLAY (rowCount() = baris data
        # + baris separator virtual): dulu range(len(df)) memakai baris
        # SUMBER sebagai display → ekor tabel tak tersampel begitu
        # separator aktif; sampel yang jatuh di separator = teks kosong
        # (murah — tetap scan ber-stride ≤800 sampel).
        n_scan = model.rowCount()
        _scan_step = max(1, n_scan // 800)
        for c in visible:
            nm = str(df.columns[c])
            is_num = nm in _mnum
            if not is_num and n_df:
                hits = tot = 0
                for r in range(min(24, n_df)):
                    t = model.text_at(r, c)
                    s = str(t).strip() if t is not None else ""
                    if not s or s in ("-", "—", "×∞"):
                        continue
                    tot += 1
                    if _NUMCELL_RE.match(s):
                        hits += 1
                is_num = tot > 0 and hits >= max(1, int(tot * 0.6))
            if not is_num:
                continue
            longest = ""
            for r in range(0, n_scan, _scan_step):
                t = model.text_at(r, c)
                if t is None:
                    continue
                s = str(t)
                if len(s) > len(longest):
                    longest = s
            if not longest:
                continue
            # v3.23.14 — margin numerik PRESISI: teks + 2×padding sel
            # aktual (QSS itm_ph = 8px × zoom, lihat theme) + slack 6px;
            # pengukuran font header DemiBold utk teks sel sudah
            # over-estimasi (~+5%) — total ini menjaga digit utuh tanpa
            # lebar sia-sia (margin +pad umum 26-31px membuat Σ meluber
            # viewport di zoom tinggi).
            _pad_n = max(12, round(18 * k))
            nw = hfm(longest[:60]) + _pad_n + 6
            hard_c = max(60, nw)
            num_hard[c] = hard_c
            # LANTAI kolom numerik = max(header, konten angka) — BUKAN
            # max(dengan min_w_eff): angka boleh lebih sempit dari floor
            # umum (Σ muat viewport di zoom tinggi — tanpa scrollbar)
            # ASALKAN DIGIT UTUH; header hanya elide bila konten lebih
            # pendek dari judul (tooltip utuh — kontrak task §3).
            floors[c] = max(hws.get(c, 0), hard_c)
            if str(df.columns[c]) in self._hf_cols:
                floors[c] = max(floors[c], 60)
            widths[c] = max(widths[c], hard_c)
        # Basis visibilitas responsive:
        # - override USER (menu Kolom) dihormati penuh (tak ada auto-hide)
        # - mode otomatis: narrow_hide menyembunyikan kolom sekunder
        #   (urutan list = urutan disembunyikan); kolom PRIORITAS tidak
        #   pernah disembunyikan otomatis (task §3). Pemilihan kandidat
        #   disembunyikan ada di LOOP di bawah (dipicu hasil fit FINAL,
        #   bukan Σfloor dini — lihat komentar loop).
        prio = set(self._priority_cols)
        hidden_now = set()
        if self._user_cols is not None:
            for c in visible:
                if not self._user_cols.get(str(df.columns[c]), True):
                    hidden_now.add(c)
        elif self._default_hidden:
            # v3.23.10 — mode OTOMATIS: kolom default-hidden view
            # (mis. 'Dev. Bulan Lalu' di Deviasi GR/PCS) tetap
            # tersembunyi di semua lebar (bukan kandidat auto-hide
            # responsif; override user menghapus konsep default).
            _dh = set(self._default_hidden)
            for c in visible:
                if str(df.columns[c]) in _dh:
                    hidden_now.add(c)
        vis2 = [c for c in visible if c not in hidden_now]
        # v3.23.7 — LOOP sembunyikan-sekunder → fit → ulang: sembunyikan
        # kolom narrow_hide SATU-SATU (urutan list) HINGGA (a) hasil fit
        # final muat viewport DAN (b) TIDAK ada header ter-elide (lebih
        # baik menyembunyikan kolom sekunder lagi daripada memotong
        # judul kolom — task §3 "kolom sekunder lebar compact tetap
        # terbaca"). Bila kandidat sekunder habis (semua kolom tinggal
        # inti) elision diterima sebagai jalan terakhir (matrix ekstrem).
        # Override user (menu Kolom) mem-break loop — pilihan user final.
        while self._user_cols is None:
            widths_f = self._fit_widths(vis2, widths, floors, avail,
                                        prio, min_w_eff, num_hard)
            elided = [c for c in vis2 if widths_f[c] < floors[c]]
            if (sum(widths_f.values()) <= avail and not elided) \
                    or not self._narrow_hide:
                break
            cand = None
            for nh in self._narrow_hide:
                match = [c for c in vis2
                         if str(df.columns[c]) == nh]
                if match and nh not in prio:
                    cand = match[0]
                    break
            if cand is None:
                break
            vis2 = [c for c in vis2 if c != cand]
            hidden_now.add(cand)
        widths = self._fit_widths(vis2, widths, floors, avail, prio,
                                  min_w_eff, num_hard)
        # v3.23.11 — AUDIT UI (P3): DISTRIBUSI SURPLUS LEBAR. Dulu
        # stretchLastSection menumpuk SELURUH ruang sisa viewport pada
        # kolom TERAKHIR (bukti probe Deviasi GR @1920: kolom CEK
        # 583px vs kolom terlebar lain 137px — kolom kosong raksasa di
        # ujung tabel; Skor Resto 1 nilai '8' tersebar 1700px). Surplus
        # kini dibagi PROPORSIONAL atas lebar konten tiap kolom — Σ
        # tetap PERSIS = viewport (stretchLastSection tak menambah
        # apa pun; tidak ada scrollbar baru; elide tetap tidak terjadi
        # karena lebar hanya BERTAMBAH).
        total_w = sum(widths[c] for c in vis2)
        if vis2 and total_w > 0 and avail > total_w:
            surplus = avail - total_w
            for c in vis2:
                widths[c] += int(surplus * widths[c] / total_w)
            rem = avail - sum(widths[c] for c in vis2)
            if rem > 0:
                widths[vis2[0]] += rem   # sisa pembulatan int
        # Pasang
        self.setUpdatesEnabled(False)
        self._in_fit = True
        try:
            # v3.23.14 — publikasikan lantai konten numerik fit ini
            # (kontrak test: kolom numerik TIDAK boleh di bawah lantainya
            # — angka utuh; lihat _num_hard_last di __init__).
            self._num_hard_last = dict(num_hard)
            # v3.23.9 — kolom internal '__*' SELALU dipaksa tersembunyi
            # saat fit (defensif: jalur menu kolom lama view deviasi
            # pernah men-set visible __iid/__fp — sampah md5 tampil di
            # ujung tabel; set_dataframe menyembunyikan saat load tapi
            # fit kini juga menjamin invariant ini).
            for c in range(n_cols):
                if str(df.columns[c]).startswith("__"):
                    self.setColumnHidden(c, True)
            for c in visible:
                # v3.23.7 — kolom internal '__*' TIDAK pernah di-unhide
                # oleh Pasang (jalur data-kosong→berisi bisa meninggalkan
                # __iid ikut ter-restore visible dari state basi).
                if str(df.columns[c]).startswith("__"):
                    continue
                self.setColumnHidden(c, c in hidden_now)
            for c in vis2:
                if str(df.columns[c]).startswith("__"):
                    continue
                self.setColumnWidth(c, widths[c])
        finally:
            self._in_fit = False
            self.setUpdatesEnabled(True)
        self._fit_ts = time.monotonic()
        # v3.23.9 — umumkan perubahan himpunan kolom auto-hidden (view
        # memasang indikator footer — task §B transparansi).
        cur_hidden = frozenset(
            str(df.columns[c]) for c in hidden_now)
        if cur_hidden != self._last_auto_hidden:
            self._last_auto_hidden = cur_hidden
            try:
                self.auto_hide_changed.emit()
            except RuntimeError:
                pass   # C++ object sudah hancur (shutdown)
        self._refit_rows()

    def _fit_widths(self, vis2: list[int], widths: dict[int, int],
                    floors: dict[int, int], avail: int,
                    prio: set[str], min_w_eff: int,
                    hard: dict[int, int] | None = None) -> dict[int, int]:
        """Skala proporsional bila total lebar melebihi viewport.

        v3.23.7 — bobot PRIORITAS: kolom prioritas menyusut dgn akar
        pangkat 0.6 dari skala global (penyusutan lebih kecil); kolom
        sekunder mengompensasi supaya Σ tetap = avail — kolom utama
        (Nama Barang/Deviasi/CEK) tetap terbaca (task §3). pass-3:
        bila SEMUA kolom sudah di floor namun Σ masih > avail
        (header tak bisa lebih sempit), cukur 1px berantai dari kolom
        terlebar non-prioritas supaya scrollbar 1-15px hilang.

        v3.23.14 — ``hard``: HARD-FLOOR kolom numerik (lebar konten
        angka terlebar — lihat _auto_columns): kolom ini TIDAK
        menyumbang slack dan TIDAK boleh dicukur pass-2/3 — digit
        angka harus terlihat penuh (keluhan user angka pivot
        terpotong). Bila setelah semua kolom teks di lantai Σ tetap
        melebihi avail, kelebihan dibiarkan (scrollbar horizontal)
        — semua angka tetap terbaca utuh.
        """
        hard = hard or {}
        if not vis2 or avail <= 0:
            return {c: max(widths[c], floors[c], hard.get(c, 0))
                    for c in vis2}
        # v3.23.7 FIX: floor diterapkan SEBELUM cek muat — dulu jalur
        # tanpa-scale mengembalikan lebar konten mentah (kolom 'IN'
        # rekap 49px → funnel ⧩ di bawah ambang hit-test 60px). Bila
        # Σfloor-an MASIH > avail, jatuh ke jalur scale (pass-2/3 cukur).
        floored = {c: max(widths[c], floors[c], hard.get(c, 0))
                   for c in vis2}
        if sum(floored.values()) <= avail:
            return floored
        widths = floored
        total_w = sum(widths[c] for c in vis2)
        scale = avail / total_w
        raw: dict[int, float] = {}
        for c in vis2:
            nm = str(self._model.dataframe.columns[c])
            raw[c] = (widths[c] * (scale ** 0.6)
                      if nm in prio else widths[c] * scale)
        sraw = sum(raw.values())
        if sraw > 0:
            final = {c: max(int(raw[c] * avail / sraw), floors[c],
                            hard.get(c, 0))
                     for c in vis2}
        else:
            final = {c: max(int(widths[c] * scale), floors[c],
                            hard.get(c, 0))
                     for c in vis2}
        # pass-2: buang kelebihan proporsional dari kolom > floor
        # (kolom prioritas menyumbang kelebihan lebih sedikit).
        # v3.23.7 FIX BUG KRITIS: bagian tiap kolom DIBATASI slack-nya
        # (tidak boleh turun di bawah floor) — rumus proporsional lama
        # menumpukkan SELURUH kelebihan pada kolom pemilik slack tunggal
        # (probe deviasi: Nama Barang 152−137 = 15px tak terbaca).
        # Distribusi berulang maks 4 ronde (konvergen: tiap ronde
        # mengurangi over atau berhenti).
        for _round in range(4):
            over = sum(final.values()) - avail
            if over <= 0:
                break
            # v3.23.14 — slack dihitung dari lantai EFEKTIF (floor ATAU
            # hard-floor numerik) — kolom angka tidak menyumbang
            # penyusutan di bawah lebar kontennya.
            slack = {c: final[c] - max(floors[c], hard.get(c, 0))
                     for c in vis2}
            pw = {c: (0.4 if str(self._model.dataframe.columns[c]) in prio
                      else 1.0) for c in vis2}
            sweight = sum(slack[c] * pw[c] for c in vis2)
            if sweight <= 0:
                break
            moved = False
            for c in vis2:
                share = int(over * slack[c] * pw[c] / sweight)
                share = min(share, slack[c])
                if share > 0:
                    final[c] -= share
                    moved = True
            if not moved:
                break
        # pass-3: sisa kelebihan (semua di floor) → cukur dari kolom
        # terlebar NON-PRIORITAS dulu (kolom prioritas dijaga terbaca),
        # preferensi kolom TANPA funnel ⧩ (zona funnel + judul layak
        # dibaca penuh; kolom funnel dicukur terakhir), lantai elision
        # ~72% floor (header boleh ter-elide — tooltip menampilkan teks
        # utuh; task §3: "elision dan tooltip"). Terjadi hanya bila
        # kandidat sekunder sudah habis (matrix/kombinasi ekstrem).
        over = sum(final.values()) - avail
        guard = 0
        floor3 = max(48, round(min_w_eff * 0.72))
        funnel_cols = self._hf_cols
        # v3.23.14 — LANTAI FUNNEL tetap 60px (pin W3 test_zoom_fit —
        # zona ikon + judul layak baca; gerbang hit-test 44px,
        # v3.23.8): TIDAK direlaksasi demi menghilangkan scrollbar —
        # bila Σ lantai konten numerik + lantai funnel melebihi viewport
        # (kombinasi ekstrem zoom × resolusi), kelebihan dibawa scrollbar
        # horizontal yang jujur; angka tetap UTUH (tak elide).
        funnel_floor = 60
        while over > 0 and guard < 4096:
            guard += 1
            nm = {c: str(self._model.dataframe.columns[c]) for c in vis2}
            # lantai per-kolom: kolom funnel ⧩ TIDAK boleh turun di bawah
            # funnel_floor (menjaga zona ikon + judul terbaca; gerbang
            # hit-test kini 44px — v3.23.8).
            f3 = {c: (funnel_floor if nm[c] in funnel_cols else floor3)
                  for c in vis2}
            # v3.23.14 — lantai EFEKTIF per-kolom: kolom numerik boleh
            # menyusut sampai LEBAR KONTENnya (hard) — digit angka tetap
            # UTUH (tak elide) — hanya judul header yang boleh ter-elide
            # di kombinasi ekstrem (tooltip menampilkan utuh; kontrak
            # task §3). Kolom teks: lantai f3 seperti biasa.
            eff = {c: max(f3[c], hard.get(c, 0)) for c in vis2}
            cands = [c for c in vis2
                     if final[c] > eff[c]
                     and nm[c] not in prio and nm[c] not in funnel_cols]
            if not cands:
                cands = [c for c in vis2
                         if final[c] > eff[c] and nm[c] not in prio]
            if not cands:
                cands = [c for c in vis2 if final[c] > eff[c]]
            if not cands:
                break   # Σ tetap > avail → scrollbar horizontal (jujur)
            c = max(cands, key=lambda x: final[x])
            final[c] -= 1
            over -= 1
        return {c: max(40, final[c]) for c in vis2}

    def _sep_row_height(self) -> int:
        """Tinggi baris separator grup — jeda visual ringkas (~55%
        tinggi default; v3.23.8 task §separator)."""
        k = current_font_px() / UI_FONT_PX
        return max(6, round(15 * k))

    def _on_model_reset(self) -> None:
        """v3.23.8 — pasca sort/reset: tinggi baris wrap di-re-apply dari
        cache PER-KUNCI konten (bukan per-indeks) + tinggi separator.
        Murah (O(n) dict-lookup) — tanpa pengukuran ulang."""
        model = self._model
        n = model.rowCount()
        if n <= 0:
            return
        sep_h = self._sep_row_height()
        for r in range(n):
            if model.is_separator(r):
                if abs(self.rowHeight(r) - sep_h) > 1:
                    self.setRowHeight(r, sep_h)
                continue
            key = model.row_key(r)
            h = self._h_cache.get(key)
            if h is not None and abs(self.rowHeight(r) - h) > 1:
                self.setRowHeight(r, h)

    def _refit_rows(self) -> None:
        n = self._model.rowCount()
        if not (0 < n <= 3000) or self._no_wrap:
            return
        fm = self.fontMetrics()
        default_h = self.verticalHeader().defaultSectionSize()
        sep_h = self._sep_row_height()
        self._in_fit = True
        try:
            for r in range(n):
                if self._model.is_separator(r):
                    if abs(self.rowHeight(r) - sep_h) > 1:
                        self.setRowHeight(r, sep_h)
                    continue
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
                    # v3.23.8 — cache per (teks, lebar): 0 = muat tanpa
                    # wrap; >0 = tinggi wrap. horizontalAdvance +
                    # boundingRect hanya saat MISS — teks berulang
                    # (Resto/Satuan/CEK/nama grup) tak diukur ulang.
                    key_w = (text, w)
                    hh = self._wrap_cache.get(key_w)
                    if hh is None:
                        if fm.horizontalAdvance(text) > w:
                            rect = fm.boundingRect(
                                0, 0, w, 10_000,
                                Qt.TextFlag.TextWordWrap, text)
                            hh = rect.height() + 12
                        else:
                            hh = 0
                        if len(self._wrap_cache) < 200_000:
                            self._wrap_cache[key_w] = hh
                    need = max(need, hh)
                if abs(self.rowHeight(r) - need) > 1:
                    self.setRowHeight(r, need)
                key = self._model.row_key(r)
                if key is not None:
                    self._h_cache[key] = need
        finally:
            self._in_fit = False

    def zoom_refresh(self) -> None:
        """Buang cache + ukur ulang saat zoom berubah (pola Waste).
        v3.23.7 — tinggi baris default ikut diskalakan (26px @100% →
        proporsional); state filter/sort/data TIDAK tersentuh.
        v3.23.8 — cache tinggi per-kunci + cache wrap ikut dibuang
        (metrik font berubah → tinggi wrap lama basi)."""
        k = current_font_px() / UI_FONT_PX
        self.verticalHeader().setDefaultSectionSize(
            max(20, round(26 * k)))
        self._h_cache = {}
        self._wrap_cache = {}
        self._pending_fit = True
        self._auto_columns()


def make_column_menu_button(table: DataTable | Callable[[], DataTable],
                            text: str = "◱ Kolom",
                            parent=None) -> QPushButton:
    """Tombol '◱ Kolom' utk toolbar tabel — membuka menu pemilihan
    kolom generik DataTable (v3.23.7 task §3: kolom sekunder default
    compact tetap dapat diaktifkan pengguna).

    ``table`` boleh objek DataTable ATAU callable zero-arg yang
    mengembalikannya (nyaman bila tombol dibuat sebelum tabel —
    pola nominal/pivot: atribut baru di-assign setelahnya)."""
    btn = QPushButton(text, parent)
    btn.setToolTip(
        "Pilih kolom yang ditampilkan — kolom yang disembunyikan tetap "
        "ada di data, filter & export")
    getter = table if callable(table) else (lambda: table)
    btn.clicked.connect(lambda: getter().open_column_menu(btn))
    return btn


def make_sort_menu_button(table: DataTable | Callable[[], DataTable],
                          text: str = "⇅ Urutkan",
                          parent=None) -> QPushButton:
    """v3.23.25 — tombol urut EKSPLISIT utk toolbar tabel (permintaan
    user: klik header JANGAN sort — sediakan tombol sort khusus).

    Membuka DataTable.open_sort_menu: pilih kolom (klik kolom baru =
    Turun dulu; kolom sama = balik arah) + '✕ Tanpa Urutan' (urutan
    asli). ``table`` boleh objek ATAU callable zero-arg (pola
    make_column_menu_button — tombol dibuat sebelum tabel)."""
    btn = QPushButton(text, parent)
    btn.setToolTip(
        "Urutkan tabel per kolom — klik kolom baru = Turun (▼ angka "
        "terbesar / Z-A) dulu; klik kolom sama lagi = balik arah; "
        "✕ Tanpa Urutan = urutan asli. Klik header tabel TIDAK lagi "
        "mengurutkan (v3.23.25)")
    getter = table if callable(table) else (lambda: table)
    btn.clicked.connect(lambda: getter().open_sort_menu(btn))
    return btn


def make_find_button(
        table: DataTable | list[DataTable] | Callable[[], object],
        text: str = "🔍 Cari", parent=None) -> QPushButton:
    """v3.23.25 — tombol cari generik utk toolbar tabel (konsistensi
    SEMUA tab — dulu hanya Deviasi GR/PCS + Radar yang punya).

    ``table`` boleh objek DataTable, LIST tabel (pencarian gabungan —
    mis. pivot: pane nama + pane matriks), ATAU callable zero-arg
    yang mengembalikan salah satu bentuk itu."""
    btn = QPushButton(text, parent)
    btn.setToolTip(
        "Cari teks di tabel (Ctrl+F) — Enter = loncat ke cocok "
        "berikutnya, Shift+Enter = sebelumnya, Esc = tutup. Semua "
        "hasil disorot; pencarian mengabaikan kolom yang disembunyikan")
    getter = table if callable(table) else (lambda: table)

    def _open():
        open_table_find(getter())

    btn.clicked.connect(lambda: _open())
    return btn


def make_fullscreen_button(host: TableFullscreenHost,
                           parent=None) -> QPushButton:
    """v3.23.45 — AUDIT UX DEEP FIX P5: tombol ⛶ Layar Penuh generik.

    Satu factory utk SEMUA tab analisis (master-prompt §6A: helper
    reusable — JANGAN tulis kode fullscreen terpisah per tab).
    ``host`` = TableFullscreenHost milik view; klik = toggle buka/tutup.
    Tooltip menjelak kontrak: Escape & ✕ mengembalikan tabel ke
    halaman asal, semua state tabel (filter/kolom/sort/scroll/seleksi)
    tetap — tabel TIDAK pernah diduplikasi, hanya dipindahkan."""
    btn = QPushButton("⛶ Layar Penuh", parent)
    btn.setToolTip(
        "Perbesar tabel ke jendela layar penuh — Escape / tombol ✕ "
        "jendela / tombol Kembali mengembalikan tabel ke halaman "
        "asal. Filter, kolom, sort, posisi scroll, seleksi & "
        "highlight tetap utuh (tabel yang sama, hanya dipindah).")
    btn.clicked.connect(host.toggle)
    return btn


class TableFullscreenHost(QObject):
    """v3.23.45 — AUDIT UX DEEP FIX P5: mode LAYAR PENUH REUSABLE.

    Generalisasi _toggle_fullscreen DeviasiViewQt (v3.23.7 era reparent)
    jadi helper lintas-tab — master-prompt §6A: hindari kode fullscreen
    terpisah per view; §6B/§6C: PIVOT memasang KONTAINER (QSplitter
    kedua pane — freeze-pane + sync scroll + sync seleksi tetap
    berjalan di dalam jendela), NOMINAL memasang tabel SUB-TAB AKTIF
    (bukan sub-tab lain).

    Kontrak perilaku (master-prompt §6D/§6E):
    - Widget TETAP OBJEK ASLI — reparent dialog ⇄ layout asal; tidak
      pernah dibuat duplikat; state (filter, kolom tersembunyi, lebar
      kolom, urutan kolom, sort, scroll, seleksi, highlight, popup
      Find aktif) utuh karena objek sama.
    - Jendela: non-modal + showMaximized; tombol "⤢ Kembali" + ✕ +
      Escape menutup DAN mengembalikan widget ke posisi layout asal
      (indeks + stretch yang dicatat saat dibuka).
    - Popup Ctrl+F aktif DITUTUP saat masuk (Tool window tertinggal
      DI BAWAH dialog maksimal — anchor & target basi) dan saat keluar
      (popup yang menempel dialog jangan yatim saat dialog hancur);
      Ctrl+F berikutnya menyangga jendela fullscreen — tabel tetap
      bisa dicari.
    - Idempoten: toggle saat terbuka = tutup; tutup saat tertutup =
      no-op; buka berulang TIDAK menumpuk dialog.
    """

    # v3.23.46 — dialog layar penuh selesai (tutup via Escape/✕/⤢
    # Kembali/toggle/host.close()) — dipancar SETELAH widget dipulangkan;
    # view pemilik (mis. DeviasiViewQt) menyinkronkan state paritas
    # _fullscreen_dlg-nya di SEMUA jalur tutup.
    finished = Signal()

    def __init__(self, owner, widget_fn: Callable[[], QWidget],
                 title_fn: Callable[[], str]) -> None:
        super().__init__()   # v3.23.46 — QObject (Signal finished)
        self._owner = owner            # view pemilik (parent + fallback)
        self._widget_fn = widget_fn    # zero-arg → tabel/kontainer target
        self._title_fn = title_fn      # zero-arg → judul jendela
        self._dlg: QDialog | None = None
        self._w: QWidget | None = None   # widget yang SEDANG di dialog
        self._prev_parent: QWidget | None = None
        self._prev_lay = None         # QLayout asal (bila dalam layout)
        self._prev_idx = -1
        self._prev_stretch = 0

    # -- API -------------------------------------------------------
    def dialog(self) -> QDialog | None:
        """Dialog aktif (None = mode normal)."""
        return self._dlg

    def is_open(self) -> bool:
        return self._dlg is not None

    def toggle(self, *_a) -> None:
        if self._dlg is not None:
            self.close()
            return
        self.open()

    def open(self) -> None:
        w = None
        try:
            w = self._widget_fn()
        except RuntimeError:
            w = None
        if w is None or self._dlg is not None:
            return
        self._w = w   # SIMPAN widget yg dibuka — _restore memulangkan
        #               OBJEK INI, bukan hasil widget_fn() ulang (widget_fn
        #               Nominal = sub-tab AKTIF — bisa BERBEDA bila sub-tab
        #               berganti saat dialog terbuka; memulangkan tabel
        #               lain = korupsi layout dua tabel).
        # popup Find aktif menyangga tab/halaman asal — dialog
        # maksimal akan menutupnya; tutup BERSIH dulu (highlight &
        # timer dibebaskan) — Ctrl+F di dalam layar penuh membuka
        # popup baru yang menyangga dialog (lihat _find_host_window).
        close_active_find_popup()
        try:
            title = str(self._title_fn())
        except Exception:
            title = "Layar Penuh"
        dlg = QDialog(self._owner.window())
        dlg.setWindowTitle(f"{title} — Layar Penuh")
        dlg.setModal(False)
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(4)
        # bilah tipis: judul + tombol Kembali (tanpa toolbar berlebih)
        bar = QHBoxLayout()
        lbl = QLabel(f"<b>{title}</b>")
        lbl.setObjectName("hint")
        bar.addWidget(lbl, 1)
        btn_back = QPushButton("⤢ Kembali")
        btn_back.setToolTip(
            "Kembalikan tabel ke halaman asal (Escape / ✕ jendela "
            "sama)")
        btn_back.clicked.connect(dlg.close)
        bar.addWidget(btn_back)
        lay.addLayout(bar)
        # catat posisi layout asal (parent, indeks, stretch) SEBELUM
        # reparent — dipakai _restore utk menaruh widget persis di
        # posisi semula.
        prev_parent = w.parentWidget()
        prev_lay = prev_parent.layout() if prev_parent is not None else None
        prev_idx = -1
        prev_stretch = 0
        if prev_lay is not None:
            try:
                prev_idx = prev_lay.indexOf(w)
                if prev_idx >= 0 and hasattr(prev_lay, "stretch"):
                    prev_stretch = int(prev_lay.stretch(prev_idx))
            except RuntimeError:
                prev_idx = -1
        self._prev_parent = prev_parent
        self._prev_lay = prev_lay
        self._prev_idx = prev_idx
        self._prev_stretch = prev_stretch
        w.setParent(dlg)
        lay.addWidget(w, 1)
        dlg.resize(1400, 860)
        dlg.show()
        dlg.showMaximized()
        dlg.finished.connect(
            lambda *a, _d=dlg: self._restore(_d, *a))
        # v3.23.45 — Ctrl+F DI DALAM jendela layar penuh: shortcut global
        # MainWindow tidak menjangkau dialog (jendela terpisah) → pasang
        # shortcut lokal utk tabel yang sedang di-host (DataTable tunggal;
        # pivot = KEDUA pane via findChildren — urutan pane-nama dulu,
        # parity _find_tables_active_tab).
        self._fs_find_sc = QShortcut(QKeySequence("Ctrl+F"), dlg)
        self._fs_find_sc.activated.connect(self._find_in_fullscreen)
        self._dlg = dlg

    def close(self) -> None:
        dlg = self._dlg
        if dlg is None:
            return
        self._dlg = None
        sc = getattr(self, "_fs_find_sc", None)
        if sc is not None:
            try:
                sc.setParent(None)
                sc.deleteLater()
            except RuntimeError:
                pass
            self._fs_find_sc = None
        try:
            dlg.close()       # finished → _restore (widget kembali)
        except RuntimeError:
            pass

    # -- internal --------------------------------------------------
    def _find_in_fullscreen(self) -> None:
        """Ctrl+F di dalam jendela layar penuh → popup Find utk tabel
        yang di-host (DataTable tunggal / KEDUA pane pivot — urutan
        deklarasi: pane-nama dulu, parity _find_tables_active_tab).
        Popup ber-parent ke DIALOG (jendela pemilik tabel saat ini —
        lihat _find_host_window) sehingga tetap di atas."""
        w = self._w
        if w is None:
            return
        tables = ([w] if isinstance(w, DataTable)
                  else list(w.findChildren(DataTable)))
        if tables:
            open_table_find(tables)

    def _restore(self, dlg=None, *_a) -> None:
        """finished(dialog) → kembalikan widget ke layout asal.

        Urutan aman: popup Find ditutup DULU (masih hidup — menempel
        dialog ini) supaya highlight dibersihkan & referensi _ACTIVE
        dilepas SEBELUM dialog hancur; baru widget dipulangkan.

        v3.23.46 — AUDIT DEEP FIX: dialog yang sudah finished DIHAPUS
        (deleteLater). Dulu setiap siklus layar penuh membocorkan satu
        QDialog tersembunyi (+layout/label/tombol Kembali) sebagai anak
        jendela utama sampai aplikasi ditutup (5 siklus = 5 dialog
        bocor). deleteLater ditangguhkan sampai kontrol kembali ke
        event-loop — reparent widget di bawah selesai lebih dulu.
        """
        self._dlg = None
        if dlg is not None:
            try:
                dlg.deleteLater()
            except RuntimeError:
                pass
        close_active_find_popup()
        w = self._w
        self._w = None
        if w is None:
            # v3.23.46 — pulangkan focus/aktivasi JUGA di jalur tanpa-
            # widget (open() gagal pra-reparent); _fs_find_sc mati
            # bersama dialog (anak dlg).
            try:
                self._owner.window().activateWindow()
            except RuntimeError:
                pass
            self.finished.emit()
            return
        try:
            w.isVisible()   # probe wrapper C++ (view dihancurkan?)
        except RuntimeError:
            self.finished.emit()
            return
        try:
            w.setParent(self._prev_parent)
        except RuntimeError:
            # parent asal sudah hancur — sematkan ke view pemilik
            try:
                w.setParent(self._owner)
            except RuntimeError:
                pass
            self.finished.emit()
            return
        lay = self._prev_lay
        if lay is not None:
            try:
                idx = self._prev_idx if self._prev_idx >= 0 else lay.count()
                idx = min(idx, lay.count())
                lay.insertWidget(idx, w, self._prev_stretch)
            except RuntimeError:
                pass
        # fokus + AKTIVASI window kembali ke pemilik — shortcut
        # MainWindow (Ctrl+F dst.) tetap hidup setelah keluar layar
        # penuh (parity closeEvent popup Find; dialog non-modal yang
        # ditutup tidak otomatis memulangkan aktivasi).
        try:
            w.setFocus()
        except RuntimeError:
            pass
        try:
            self._owner.window().activateWindow()
        except RuntimeError:
            pass
        self.finished.emit()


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
        self._value.setStyleSheet(
            f"color: {color}; font-size: 18px; font-weight: 700;"
            " background: transparent; border: none;")
        lay.addWidget(self._value)
        self._ctx = QLabel("")
        self._ctx.setObjectName("hint")
        lay.addWidget(self._ctx)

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


# ============================================================
# v3.23.45 — AUDIT UX DEEP FIX P1: himpunan peran PURE-VISUAL.
# dataChanged yang SELURUH roles-nya ada di himpunan ini tidak
# pernah mengubah teks sel (sumber pencarian text_at) — contoh
# emitter: StockDataFrameModel.set_active_row / set_group_zebra /
# set_find_highlight (pewarnaan). TableFindPopup memakai himpunan
# ini utk MEMISAHKAN perubahan presentasi dari perubahan isi data
# (klik baris tak boleh memicu pencarian ulang → scrollTo balik
# ke hasil lama — akar bug "tabel melompat kembali").
# ============================================================
_FIND_VISUAL_ROLES: frozenset[int] = frozenset({
    int(Qt.ItemDataRole.BackgroundRole),     # latar baris aktif/zebra/find
    int(Qt.ItemDataRole.ForegroundRole),     # warna font status (minus dsb.)
    int(Qt.ItemDataRole.DecorationRole),     # ikon sel
    int(Qt.ItemDataRole.FontRole),           # bold grup dsb.
    # v3.23.46 — AUDIT DEEP FIX (P2): toggle ✓ (setData/set_check_state
    # kini emit roles=[CheckStateRole, BackgroundRole]). Kolom ✓ tak
    # pernah punya teks bisa-dicari (text_at sel check selalu ""),
    # DisplayRole-nya selalu "" → hasil pencarian MUSTAHIL berubah oleh
    # toggle ✓ → rescan hanya memicu lompat-balik ke anchor lama tanpa
    # manfaat. Ini bukan peran "warna", tapi anggota himpunan ini =
    # "peran yang TIDAK pernah mengubah text_at".
    int(Qt.ItemDataRole.CheckStateRole),     # state ✓ checkbox follow up
})


class TableFindPopup(QWidget):
    """Cari dalam tabel (Ctrl+F / tombol 🔍 Cari) — non-modal, anchored
    (parity Tk TreeFindPopup: highlight + Enter/Shift+Enter navigasi).

    v3.23.25 — mendukung BANYAK tabel sekaligus (list): match
    dikumpulkan dari semua tabel terlihat (pivot: pane nama + pane
    matriks); navigasi berpindah antar tabel otomatis.

    v3.23.31 — REWRITE AUDIT FIND (bug kritis + navigasi + stale):
    - **BUG KRITIS FIXED**: scan kini iterasi DISPLAY ROWS
      ``model.rowCount()`` (bukan ``len(df)`` baris sumber) — tabel
      ber-separator virtual (Deviasi GR/PCS) dulu MEMOTONG pencarian:
      ``len(df)`` < jumlah baris tampilan → data SETELAH separator
      paling akhir (bagian AKHIR tabel) tak pernah diperiksa. Index
      hasil = ``model.index(display_row, col)`` → sel yang BENAR.
    - **Navigasi**: Enter = berikutnya · Shift+Enter = sebelumnya
      (eventFilter — returnPressed tak membedakan Shift) · wrap-around
      dua arah · status "i/N cocok" · tombol ‹ ›.
    - **Popup**: tombol ✕ + Escape menutup (highlight dibersihkan,
      fokus kembali ke tabel); SATU popup aktif di seluruh app
      (``_ACTIVE`` — parity Tk v3.9.64 F-07: pindah tabel/tab menutup
      popup lama); non-modal — tabel tetap bisa di-scroll/klik.
    - **Stale matches**: terhubung ke modelReset/dataChanged SEMUA
      tabel target → hasil dibangun ulang (debounce 250 ms) dgn
      ANCHOR stabil (id tabel + row_key + kolom) supaya posisi user
      bertahan lintas sort/reset/filter; indeks model lama TIDAK
      PERNAH dipakai pasca perubahan (rebuild penuh, bukan sekadar
      QPersistentModelIndex — reset membuatnya invalid).
    - **Batas hasil**: maks ``_MAX_PER_TABLE`` per tabel/pane demi
      stabilitas — TAPI transparan ("N+ cocok — dibatasi") dan bisa
      DILANJUTKAN (Enter di akhir = muat batch berikutnya dari
      checkpoint per tabel); tabel ke-2 TETAP discan (batas per-tabel,
      bukan global).
    - **Performa**: debounce 160 ms (parity Tk — bukan tiap ketukan)
      + scan CHUNKED (``_SCAN_BUDGET_ROWS`` baris per tick event
      loop → GUI tetap responsif pada tabel besar) + generation
      counter (hasil scan LAMA tak pernah menimpa query baru) + skip
      separator & kolom tersembunyi + snapshot kolom terlihat sekali
      per scan. Semua di MAIN THREAD — tanpa menyentuh Qt model dari
      thread lain (aman: text_at berbasis cache model sendiri).
    - **Highlight**: SEMUA sel cocok = FIND_HIT_BG (orange lembut),
      sel AKTIF = FIND_CUR_BG (lebih kuat) — overlay TRANSIEN via
      ``model.set_find_highlight`` (BackgroundRole paling atas,
      ForegroundRole status tak tersentuh); dibersihkan saat query
      kosong / popup ditutup / model reset (di DALAM reset model).
    """

    _DEBOUNCE_MS = 160          # parity Tk TreeFindPopup._DEBOUNCE_MS
    _RESCAN_MS = 250            # debounce rebuild pasca model berubah
    _MAX_PER_TABLE = 5000       # batas stabilitas PER tabel/pane
    _SCAN_BUDGET_ROWS = 2000    # display rows per tick event loop
    # v3.23.31 — single-active global (parity Tk v3.9.64 F-07): hanya
    # SATU popup Find aktif di seluruh app — buka utk tabel/tab lain
    # menutup popup lama (dulu popup per-tabel bisa KOEKSISTEN).
    _ACTIVE: TableFindPopup | None = None

    def __init__(self, tables, parent=None) -> None:
        # tables: DataTable ATAU list[DataTable] (backward-compat).
        super().__init__(parent, Qt.WindowType.Tool
                         | Qt.WindowType.FramelessWindowHint)
        self._tables = (list(tables) if isinstance(tables, (list, tuple))
                        else [tables])
        self._table = self._tables[0]   # attr lama (anchor popup)
        self.setFixedWidth(380)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(4)
        row = QHBoxLayout()
        row.setSpacing(2)
        self._edit = QLineEdit()
        self._edit.setPlaceholderText(
            "Cari di tabel… (Enter = berikutnya · Shift+Enter = "
            "sebelumnya)")
        # Shift+Enter HARUS ditangkap di eventFilter — returnPressed
        # Qt TIDAK membedakan modifier (audit: navigasi mundur tak
        # pernah jalan). Enter biasa tetap lewat returnPressed → _next.
        self._edit.installEventFilter(self)
        row.addWidget(self._edit, 1)
        self._btn_prev = QPushButton("‹")
        self._btn_prev.setFixedWidth(30)
        self._btn_prev.setToolTip("Hasil sebelumnya (Shift+Enter)")
        self._btn_prev.clicked.connect(self._prev)
        row.addWidget(self._btn_prev)
        self._btn_next = QPushButton("›")
        self._btn_next.setFixedWidth(30)
        self._btn_next.setToolTip("Hasil berikutnya (Enter)")
        self._btn_next.clicked.connect(self._next)
        row.addWidget(self._btn_next)
        self._btn_close = QPushButton("✕")
        self._btn_close.setFixedWidth(30)
        self._btn_close.setToolTip("Tutup pencarian (Esc) — bersihkan "
                                   "highlight")
        self._btn_close.clicked.connect(self.close)
        row.addWidget(self._btn_close)
        lay.addLayout(row)
        self._lbl = QLabel("Ketik untuk mencari — Enter = berikutnya · "
                           "Shift+Enter = sebelumnya · Esc = tutup")
        self._lbl.setObjectName("hint")
        self._lbl.setWordWrap(True)
        lay.addWidget(self._lbl)

        # --- state pencarian -------------------------------------
        self._matches: list[tuple[DataTable, QModelIndex]] = []
        self._anchors: list[tuple] = []       # anchor stabil per match
        self._pos = -1
        self._query = ""
        self._anchor: tuple | None = None     # anchor match aktif
        self._gen = 0                # generation query (naik tiap ketik)
        self._scan_gen = -1          # generation scan yang berjalan
        self._scan_ti = 0            # indeks tabel scan berjalan
        self._scan_r = 0             # display row scan berjalan
        # v3.23.46 — baseline match TABEL INI saat scan masuk tabel
        # (fix cap lintas-tick — lihat komentar _scan_chunk). _start_scan
        # me-reset; tak pernah dipakai pra-scan.
        self._scan_base = 0
        self._preserve = False       # rescan: pertahankan posisi anchor
        # v3.23.31 — checkpoint resume per tabel (batas 5000): ti →
        # (display_row berikutnya, 0). Kosong = semua tabel selesai.
        self._checkpoints: dict[int, tuple[int, int]] = {}
        self._truncated_any = False
        self._internal = False   # guard: navigasi/apply-highlight sendiri
        self._wired: set[int] = set()   # id(model) yang sudah ter-wire

        # --- timer (semua single-shot; aman re-start) -------------
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(self._DEBOUNCE_MS)
        self._debounce.timeout.connect(
            lambda: self._start_scan(preserve=False))
        self._chunk = QTimer(self)
        self._chunk.setSingleShot(True)
        self._chunk.setInterval(0)
        self._chunk.timeout.connect(self._scan_chunk)
        self._rescan = QTimer(self)
        self._rescan.setSingleShot(True)
        self._rescan.setInterval(self._RESCAN_MS)
        self._rescan.timeout.connect(self._rescan_now)

        self._edit.textChanged.connect(self._on_text_changed)
        # Enter biasa → hasil berikutnya (returnPressed Qt tidak membawa
        # modifier — Shift+Enter di-intercept eventFilter di atas).
        self._edit.returnPressed.connect(self._next)
        self._update_nav_enabled()
        self._wire_models()

    # ------------------------------------------------------------
    # Wiring model target (deteksi stale — reset/sort/data change)
    # ------------------------------------------------------------
    def _wire_models(self) -> None:
        """Pasang listener SEMUA model tabel target (sekali per model —
        idempoten; popup reuse lintas open_table_find tak menumpuk
        koneksi ganda)."""
        for t in self._tables:
            try:
                m = t.model_()
            except RuntimeError:
                continue
            if id(m) in self._wired:
                continue
            m.modelReset.connect(self._on_model_reset)
            m.layoutChanged.connect(self._on_model_reset)
            m.dataChanged.connect(self._on_data_changed)
            self._wired.add(id(m))

    def _is_target_model(self, m) -> bool:
        for t in self._tables:
            try:
                if t.model_() is m:
                    return True
            except RuntimeError:
                continue
        return False

    def _on_model_reset(self) -> None:
        m = self.sender()
        if m is None or not self._is_target_model(m):
            return
        if self._internal or not self.isVisible():
            return
        # model reset = SEMUA indeks hasil lama invalid — jangan pakai;
        # debounce rebuild dari data terbaru (anchor dipertahankan).
        # v3.23.46 — AUDIT DEEP FIX: scan chunked YANG SEDANG BERJALAN
        # (timer _chunk aktif, "mencari…") harus DIBATALKAN dulu —
        # QModelIndex pra-reset TIDAK di-invalidasi Qt oleh reset
        # (isValid() tetap true) tapi menunjuk konten LAIN pasca-reset
        # → _scan_done bisa commit daftar match campur basi/segar +
        # _show_current setCurrentIndex/scroll ke sel SALAH (transien
        # sampai rescan 250 ms — highlight salah tetap sempat tampil).
        self._gen += 1
        self._chunk.stop()
        self._rescan.start()

    def _on_data_changed(self, *_args) -> None:
        """v3.23.45 — AUDIT UX DEEP FIX P1: hanya rescan bila ISI DATA
        berubah — EMISI VISUAL (roles subset peran-presentasi) diabaikan.

        AKAR BUG (gejala: Ctrl+F → klik baris lain → tabel melompat
        KEMBALI ke hasil pencarian lama): klik baris → currentChanged →
        set_active_row → dataChanged TANPA roles ("semua role berubah")
        → handler ini menyalakan _rescan 250 ms → _rescan_now →
        _start_scan(preserve=True) → _scan_done: anchor match terakhir
        ditemukan → _show_current() → setCurrentIndex+scrollTo — tabel
        DIREBUT kembali ke hasil lama, menimpa klik user.

        Kontrak pemisahan (master-prompt §2A):
        - ``dataChanged(top, bot, roles)`` dgn roles NON-KOSONG dan
          SELURUHNYA peran visual (Background/Foreground/Decoration/
          Font — set_active_row, set_group_zebra, set_find_highlight)
          → TIDAK rescan: text_at (sumber pencarian) tidak tersentuh.
        - roles KOSONG / tidak dikirim → konvensi Qt "semua role
          mungkin berubah" → rescan (kompatibilitas penuh dgn emitter
          lama: edit H, ✓, notify_column_changed, refresh).
        - roles berisi peran konten (DisplayRole/EditRole/CheckState…)
          → rescan (perubahan sel relevan pencarian tetap diproses).
        - modelReset/layoutChanged TETAP di-wire terpisah (reset data
          di-handle jalurnya sendiri, dgn anchor stabil).
        """
        m = self.sender()
        if m is None or not self._is_target_model(m):
            return
        if self._internal or not self.isVisible():
            return
        if len(_args) >= 3 and _args[2]:
            # roles eksplisit non-kosong — deteksi perubahan murni visual
            try:
                roles = {int(r) for r in _args[2]}
            except (TypeError, ValueError):
                roles = None
            if roles is not None and roles <= _FIND_VISUAL_ROLES:
                return          # presentasi saja — teks sel tak berubah
        # data berubah (edit H / ✓ / notify_column_changed / refresh):
        # validasi ulang hasil — murah (cache teks model hangat).
        self._rescan.start()

    def _rescan_now(self) -> None:
        if not self.isVisible() or not self._query:
            return
        if self._internal:
            self._rescan.start()
            return
        self._start_scan(preserve=True)

    # ------------------------------------------------------------
    # Input handling
    # ------------------------------------------------------------
    def _on_text_changed(self, text: str) -> None:
        q = text.strip().lower()
        self._gen += 1                    # scan berjalan dgn gen lama → abort
        self._chunk.stop()
        # v3.23.46 — AUDIT DEEP FIX: rescan 250 ms TERJADWAL (data change
        # pra-ketik) tak boleh menyala di sela ketikan — _rescan_now →
        # _start_scan(preserve=True) utk query BARU memakai anchor LAMA
        # = kilas lompat-balik ke hasil sebelumnya (kelas bug P1);
        # debounce 160 ms di bawah yang memimpin scan bersih.
        self._rescan.stop()
        if not q:
            # query dikosongkan → SEMUA status & penanda dibersihkan
            self._query = ""
            self._matches = []
            self._anchors = []
            self._pos = -1
            self._anchor = None
            self._checkpoints = {}
            self._truncated_any = False
            self._apply_highlight()
            self._lbl.setText("")
            self._update_nav_enabled()
            return
        self._query = q
        self._debounce.start()            # restart (paritas Tk 160 ms)

    def eventFilter(self, obj, event) -> bool:
        # Shift+Enter = SEBELUMNYA — ditangkap di sini karena
        # returnPressed TIDAK membawa modifier.
        if obj is self._edit and \
                event.type() == QEvent.Type.KeyPress and \
                event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) \
                and event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self._prev()
            return True
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event) -> None:
        # Escape di mana pun dalam popup → tutup (audit: belum ada
        # penanganan Escape). Ctrl+F saat popup fokus → fokus ke input.
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            return
        if event.matches(QKeySequence.StandardKey.Find):
            self._edit.setFocus()
            self._edit.selectAll()
            return
        super().keyPressEvent(event)

    # ------------------------------------------------------------
    # Mesin scan (chunked, display-row correct, per-table cap)
    # ------------------------------------------------------------
    def _start_scan(self, preserve: bool = False) -> None:
        if not self._query:
            return
        self._preserve = bool(preserve)
        self._scan_gen = self._gen
        self._matches = []
        self._anchors = []
        self._pos = -1 if not preserve else self._pos
        self._checkpoints = {}
        self._truncated_any = False
        self._scan_ti = 0
        self._scan_r = 0
        self._scan_base = 0          # _matches baru dikosongkan → base 0
        if not preserve:
            self._anchor = None
            self._apply_highlight()
            self._lbl.setText("mencari…")
        self._scan_chunk()

    def _scan_chunk(self) -> None:
        # generation guard: query sudah berubah / dibatalkan → buang
        # hasil scan LAMA (tak pernah menimpa hasil termutakhir).
        if self._scan_gen != self._gen or not self._query:
            return
        budget = self._SCAN_BUDGET_ROWS
        q = self._query
        while self._scan_ti < len(self._tables) and budget > 0:
            table = self._tables[self._scan_ti]
            try:
                model = table.model_()
                # FIX KRITIS v3.23.31: jumlah baris TAMPILAN (display)
                # — separator virtual menambah baris; len(df) MEMOTONG
                # data akhir. rowCount() = kontrak model.
                n_rows = model.rowCount()
                n_cols = model.columnCount()
            except RuntimeError:
                self._scan_ti += 1
                self._scan_r = 0
                self._scan_base = len(self._matches)  # tabel baru = base baru
                continue
            # snapshot kolom TERLIHAT sekali per tabel (kolom tersembunyi
            # memang tak boleh ikut dicari — audit §7)
            try:
                vis_cols = [c for c in range(n_cols)
                            if not table.isColumnHidden(c)]
            except RuntimeError:
                vis_cols = list(range(n_cols))
            # v3.23.46 — AUDIT DEEP FIX (cap lintas-tick tak pernah
            # aktif, bug v3.23.31): dulu ``base = len(self._matches)``
            # dihitung ULANG SETIAP TICK — scan chunked memproses
            # maks ``_SCAN_BUDGET_ROWS`` (2000) baris per tick, jadi
            # ``len(self._matches) - base`` per tick <= 2000 < 5000
            # pada tabel 1-kolom-cocok → batas _MAX_PER_TABLE TIDAK
            # PERNAH terpicu lintas tick (probe: tabel 60.000 baris
            # all-match 1 kolom → 60000 match, checkpoint kosong,
            # "1/60000 cocok" — kontrak v3.23.31: berhenti di 5000 +
            # checkpoint "muat-lanjut"). FIX: baseline dicatat SEKALI
            # PER TABEL PER SCAN (``_scan_base``, di-set _start_scan /
            # saat masuk tabel berikutnya) — cap menghitung match tabel
            # INI secara kumulatif lintas tick; tick tunggal yang sendiri
            # menambah >5000 match tetap terpotong SAMA (cek per baris
            # di dalam loop tak berubah).
            base = self._scan_base
            capped = False
            while self._scan_r < n_rows and budget > 0:
                r = self._scan_r
                self._scan_r += 1
                budget -= 1
                # separator virtual = sel kosong (is_separator jauh
                # lebih murah daripada format teks per kolom)
                if not model.is_separator(r):
                    for c in vis_cols:
                        if q in model.text_at(r, c).lower():
                            idx = model.index(r, c)
                            self._matches.append((table, idx))
                            self._anchors.append(
                                self._anchor_of(table, idx))
                # batas PER TABEL (tabel berikutnya TETAP discan —
                # audit: hasil tabel-1 tak boleh mematikan tabel-2)
                if len(self._matches) - base >= self._MAX_PER_TABLE:
                    self._checkpoints[self._scan_ti] = (self._scan_r, 0)
                    capped = True
                    break
            if capped or self._scan_r >= n_rows:
                # tabel selesai (habis / kena batas) → tabel berikutnya;
                # baseline tabel BARU = total match saat ini (cap
                # PER-TABEL, bukan global — tabel ke-2 mulai segar).
                self._scan_ti += 1
                self._scan_r = 0
                self._scan_base = len(self._matches)
            else:
                break   # budget tick habis di tengah tabel — lanjut tick
        if self._scan_ti < len(self._tables):
            self._chunk.start(0)   # tick berikutnya (GUI tetap responsif)
        else:
            self._scan_done()

    def _scan_done(self) -> None:
        self._truncated_any = bool(self._checkpoints)
        self._update_nav_enabled()
        if not self._matches:
            self._pos = -1
            self._anchor = None
            self._apply_highlight()
            # status informatif: bedakan "tidak ketemu" vs "tabel kosong"
            empty = True
            for t in self._tables:
                try:
                    if t.model_().rowCount() > 0:
                        empty = False
                        break
                except RuntimeError:
                    pass
            self._lbl.setText(
                "tabel kosong — tidak ada data" if empty
                else "0 cocok — tidak ditemukan")
            return
        if self._preserve:
            # pasca reset/sort/data-change: pertahankan posisi user via
            # anchor stabil (id tabel + row_key + kolom) — bukan indeks
            # model lama (invalid pasca reset).
            self._pos = -1
            if self._anchor is not None:
                try:
                    self._pos = self._anchors.index(self._anchor)
                except ValueError:
                    self._pos = -1
            if self._pos >= 0:
                self._show_current()
                return
        if self._pos < 0:
            # pencarian baru (atau anchor hilang) → mendarat di hasil
            # pertama; user yang SUDAH menavigasi hasil parsial tak
            # dilompetkan kembali ke awal.
            self._apply_highlight()
            self._next()
        else:
            self._pos = min(self._pos, len(self._matches) - 1)
            self._apply_highlight()
            self._update_label()

    def _anchor_of(self, table, idx) -> tuple:
        """Anchor STABEL match: (id tabel, row_key, nama kolom) —
        bertahan lintas sort/reset (indeks model tidak)."""
        try:
            m = table.model_()
            key = m.row_key(idx.row())
            col = m.column_name(idx.column())
        except RuntimeError:
            key, col = None, idx.column()
        if key is None:
            key = ("pos", idx.row())
        return (id(table), key, col)

    def _extend(self) -> bool:
        """Muat LANJUTAN hasil utk tabel yang terpotong batas (Enter di
        hasil terakhir). Resume dari checkpoint +_MAX_PER_TABLE per
        tabel. Return True bila match baru termuat."""
        if not self._checkpoints or not self._query:
            return False
        q = self._query
        got = 0
        for ti in list(self._checkpoints):
            table = self._tables[ti]
            try:
                model = table.model_()
                n_rows = model.rowCount()
                n_cols = model.columnCount()
                vis_cols = [c for c in range(n_cols)
                            if not table.isColumnHidden(c)]
            except RuntimeError:
                self._checkpoints.pop(ti, None)
                continue
            r = self._checkpoints[ti][0]
            base = len(self._matches)
            while r < n_rows and len(self._matches) - base \
                    < self._MAX_PER_TABLE:
                if not model.is_separator(r):
                    for c in vis_cols:
                        if q in model.text_at(r, c).lower():
                            idx = model.index(r, c)
                            self._matches.append((table, idx))
                            self._anchors.append(
                                self._anchor_of(table, idx))
                r += 1
            got += len(self._matches) - base
            if r >= n_rows:
                self._checkpoints.pop(ti, None)
            else:
                self._checkpoints[ti] = (r, 0)
        self._truncated_any = bool(self._checkpoints)
        self._update_nav_enabled()
        return got > 0

    # ------------------------------------------------------------
    # Navigasi
    # ------------------------------------------------------------
    def _next(self) -> None:
        if not self._matches:
            return
        if self._pos >= len(self._matches) - 1:
            # di hasil TERAKHIR: bila hasil dibatasi → MUAT LANJUTAN
            # dulu (bukan wrap diam-diam); bila tak ada lagi → wrap.
            if self._truncated_any and self._extend():
                pass   # match baru termuat — posisi berlanjut natural
            else:
                self._pos = -1   # wrap ke hasil pertama
        self._pos += 1
        self._show_current()

    def _prev(self) -> None:
        if not self._matches:
            return
        cur = max(self._pos, 0)
        self._pos = (cur - 1) % len(self._matches)   # wrap dua arah
        self._show_current()

    def _show_current(self) -> None:
        if not (0 <= self._pos < len(self._matches)):
            return
        table, idx = self._matches[self._pos]
        self._anchor = self._anchors[self._pos]
        # guard: navigasi kita sendiri memicu currentChanged →
        # set_active_row → dataChanged (loop tanpa guard).
        self._internal = True
        try:
            if idx.isValid():
                table.setCurrentIndex(idx)
                table.scrollTo(
                    idx, QAbstractItemView.ScrollHint.PositionAtCenter)
        except RuntimeError:
            pass
        finally:
            self._internal = False
        self._apply_highlight()
        self._update_label()

    # ------------------------------------------------------------
    # Highlight (overlay transien di semua tabel target)
    # ------------------------------------------------------------
    def _apply_highlight(self) -> None:
        cur_cell = None
        per_table: dict[int, tuple[DataTable, set[tuple[int, int]]]] = {}
        for i, (table, idx) in enumerate(self._matches):
            tid = id(table)
            ent = per_table.get(tid)
            if ent is None:
                ent = (table, set())
                per_table[tid] = ent
            ent[1].add((idx.row(), idx.column()))
            if i == self._pos:
                cur_cell = (table, idx)
        self._internal = True
        try:
            for table in self._tables:
                try:
                    model = table.model_()
                except RuntimeError:
                    continue
                ent = per_table.get(id(table))
                cur = None
                if cur_cell is not None and cur_cell[0] is table:
                    cur = (cur_cell[1].row(), cur_cell[1].column())
                if ent is not None:
                    model.set_find_highlight(ent[1], cur)
                else:
                    # tabel tanpa match → pastikan highlight lama bersih
                    model.set_find_highlight(None, None)
        finally:
            self._internal = False

    # ------------------------------------------------------------
    # Status UI
    # ------------------------------------------------------------
    def _update_label(self) -> None:
        n = len(self._matches)
        if not self._query or n == 0:
            return
        pos = self._pos + 1 if self._pos >= 0 else 0
        if self._truncated_any:
            # TRANSPARAN: hasil terpotong diberi tahu eksplisit +
            # cara melanjutkan (audit: dulu "5000 cocok" tampak utuh).
            self._lbl.setText(
                f"{pos}/{n}+ cocok — hasil dibatasi "
                f"(Enter di akhir: muat lagi)")
        else:
            self._lbl.setText(f"{pos}/{n} cocok")

    def _update_nav_enabled(self) -> None:
        on = bool(self._matches)
        self._btn_prev.setEnabled(on)
        self._btn_next.setEnabled(on)

    # ------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------
    def set_tables(self, tables) -> None:
        """Refresh target (mis. view di-recreate / pindah pane) —
        rewire model listener + rebuild hasil bila sedang aktif."""
        tables = [t for t in (tables or []) if t is not None]
        if not tables:
            return
        self._tables = tables
        self._table = tables[0]
        self._wire_models()
        if self.isVisible() and self._query:
            self._start_scan(preserve=False)

    def start(self) -> None:
        self._place()
        self.show()
        self.raise_()
        self.activateWindow()
        self._edit.setFocus()
        self._edit.selectAll()

    def _place(self) -> None:
        """Anchor kanan-atas jendela pemilik (parity Tk _place — tak
        menutupi area kiri tabel; jangan menutupi header tabel)."""
        try:
            host = self._table.window()
            geo = host.frameGeometry() if host.isVisible() \
                else host.geometry()
            x = geo.right() - self.width() - 24
            y = geo.top() + 56
            self.move(max(x, geo.left() + 8), max(y, geo.top() + 8))
        except RuntimeError:
            pass

    def _clear_all(self) -> None:
        """Bersihkan SELURUH state + highlight di semua tabel target
        (query dihapus, status dikosongkan — audit §3/§9)."""
        self._gen += 1
        self._debounce.stop()
        self._chunk.stop()
        self._rescan.stop()
        self._query = ""
        self._matches = []
        self._anchors = []
        self._pos = -1
        self._anchor = None
        self._checkpoints = {}
        self._truncated_any = False
        self._apply_highlight()
        self._lbl.setText("")
        self._update_nav_enabled()
        # query dihapus via kode TANPA memicu textChanged ganda
        if self._edit.text():
            self._edit.blockSignals(True)
            self._edit.clear()
            self._edit.blockSignals(False)

    def closeEvent(self, event) -> None:
        # tutup (✕ / Esc / close()) → highlight & status dibersihkan;
        # popup tetap HIDUP (cache reuse — objek sama di tabel anchor),
        # hanya disembunyikan; fokus + AKTIVASI window kembali ke owner
        # (popup Tool window tanpa parent tidak otomatis memulangkan
        # aktivasi — tanpa ini shortcut MainWindow (Ctrl+F dst.)
        # tetap mati setelah popup ditutup).
        self._clear_all()
        if TableFindPopup._ACTIVE is self:
            TableFindPopup._ACTIVE = None
        super().closeEvent(event)
        try:
            host = self._table.window()
            host.activateWindow()
            self._table.setFocus()
        except RuntimeError:
            pass


def open_table_find(table) -> TableFindPopup | None:
    """Buka popup cari utk tabel (buat bila belum ada).

    v3.23.25 — ``table`` boleh DataTable ATAU list[DataTable]
    (pencarian gabungan multi-pane, mis. pivot). Popup di-anchor &
    di-reuse di tabel PERTAMA list.

    v3.23.31 — SINGLE-ACTIVE GLOBAL: hanya SATU popup Find aktif di
    seluruh app — buka utk tabel/tab lain menutup popup lama (parity
    Tk v3.9.64 F-07; dulu popup per-tabel bisa koeksisten & menempel
    pada tabel tak terlihat).

    v3.23.45 — AUDIT UX DEEP FIX P1/§C: popup kini BER-PARENT ke
    jendela pemilik tabel (Tool window ber-parent SELALU dijaga di
    atas pemiliknya): klik/aktifasi tabel tidak lagi "menelan" popup
    ke belakang jendela utama (gejala user: "Popup Ctrl+F menghilang
    dari tampilan"). Guard RuntimeError menutup popup LAMA yang
    wrapper C++-nya sudah mati (parent dihancurkan, mis. dialog
    fullscreen ditutup) — referensi _ACTIVE dibersihkan aman."""
    tables = (list(table) if isinstance(table, (list, tuple))
              else [table])
    tables = [t for t in tables if t is not None]
    if not tables:
        return None
    popup = getattr(tables[0], "_find_popup", None)
    if popup is not None:
        try:                      # wrapper C++ popup lama bisa sudah mati
            popup.isVisible()
        except RuntimeError:
            tables[0]._find_popup = None
            popup = None
    if popup is None:
        popup = TableFindPopup(tables, parent=_find_host_window(tables[0]))
        tables[0]._find_popup = popup
    else:
        # refresh target (mis. view di-recreate); anchor tetap tabel 0
        popup.set_tables(tables)
        # v3.23.45 — RE-ATTACH popup ke jendela pemilik tabel TERKINI:
        # popup bisa masih menempel jendela LAMA (mis. dialog layar
        # penuh yang sudah ditutup → child dialog TERSEMBUNYI tidak
        # pernah tampil lagi walau show() dipanggil). Tanpa ini,
        # Ctrl+F setelah keluar layar penuh = popup "hilang".
        try:
            want_parent = _find_host_window(tables[0])
            cur_parent = popup.parentWidget()
            if cur_parent is not want_parent:
                # v3.23.46 — AUDIT DEEP FIX (P2): setParent SATU-ARGUMEN
                # ME-RESET window flags (perilaku Qt) → popup Tool|
                # Frameless (kontrak __init__) menjadi widget CHILD
                # polos: tertanam & terpotong di dalam jendela utama,
                # tak bisa mengapung, _place mencampur koordinat global
                # frame → posisi salah — PERMANEN utk tabel itu (reuse
                # berikutnya skip setParent). Kembalikan flag Tool+
                # Frameless eksplisit di setiap re-attach.
                popup.setParent(
                    want_parent,
                    Qt.WindowType.Tool
                    | Qt.WindowType.FramelessWindowHint)
        except RuntimeError:
            tables[0]._find_popup = None
            popup = TableFindPopup(
                tables, parent=_find_host_window(tables[0]))
            tables[0]._find_popup = popup
    prev = TableFindPopup._ACTIVE
    if prev is not None and prev is not popup:
        try:
            prev.close()      # closeEvent popup → _ACTIVE dibersihkan
        except RuntimeError:
            # wrapper C++ mati (parent dihancurkan) — lepas referensi
            if TableFindPopup._ACTIVE is prev:
                TableFindPopup._ACTIVE = None
    TableFindPopup._ACTIVE = popup
    popup.start()
    return popup


def _popup_alive(popup) -> object | None:
    """v3.23.45 — probe aman: kembalikan popup bila wrapper C++ masih
    hidup, None bila sudah dihancurkan (akses atribut Qt → RuntimeError)."""
    try:
        popup.isVisible()
        return popup
    except RuntimeError:
        return None


def _find_host_window(table):
    """v3.23.45 — jendela PEMILIK tabel sbg parent popup Find.

    Tool window ber-parent dijaga Qt selalu DI ATAS pemiliknya →
    klik tabel (mengaktifkan jendela utama) tidak menyembunyikan
    popup ke belakang. Bila tabel sendirian (tanpa window — unit
    test offscreen), kembalikan None: popup tetap top-level mandiri
    (perilaku lama), TIDAK dijadikan child tabel (child widget akan
    terpotong di dalam viewport tabel)."""
    try:
        w = table.window()
        return w if (w is not None and w is not table) else None
    except RuntimeError:
        return None


def close_active_find_popup() -> None:
    """v3.23.45 — tutup popup Find AKTIF global bila ada (aman dipanggil
    kapan pun: popup mati / None → no-op; hidup → close() bersih: state,
    timer, highlight semua dilen-yapkan lewat closeEvent popup).

    Dipakai handler pergantian TAB utama (lifecycle popup — master-prompt
    §4: popup dari tab lama TIDAK boleh menempel di tab baru) dan
    helper fullscreen sebelum reparent tabel."""
    popup = TableFindPopup._ACTIVE
    if popup is None:
        return
    if _popup_alive(popup) is None:
        TableFindPopup._ACTIVE = None
        return
    try:
        popup.close()
    except RuntimeError:
        TableFindPopup._ACTIVE = None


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
                    if "__iid" in list(df.columns):
                        # audit — display row → baris sumber lewat
                        # source_row (parity _install_cek_tooltip
                        # deviasi): dulu idx.row() dipakai langsung →
                        # tooltip salah baris begitu tabel pengguna
                        # helper ini memakai baris separator virtual;
                        # model tanpa source_row → fallback identitas.
                        _src = (model.source_row(idx.row())
                                if hasattr(model, "source_row")
                                else idx.row())
                        if 0 <= _src < len(df):
                            iid = str(df.iat[_src, list(
                                df.columns).index("__iid")])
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
        # v3.23.46 — AUDIT DEEP FIX: filter LAMA dihapus benar — dulu
        # hanya dilepas dari rantai event tapi tetap hidup sebagai
        # anak viewport (bocoran satu _IidTipFilter per render
        # radar/config).
        try:
            old.deleteLater()
        except RuntimeError:
            pass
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
