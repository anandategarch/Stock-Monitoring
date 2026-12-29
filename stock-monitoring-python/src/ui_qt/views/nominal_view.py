"""views/nominal_view.py — tab 💰 Nominal Deviasi (3 sub-tab, PySide6).

Sub-tab: Per Resto (engine Tk-shared) · Tanpa Harga · Saldo Sistem Minus.

v3.21.1 AUDIT FIX (deep audit migrasi):
- _NominalEngine LENGKAP: saldo_sistem_mode + _lalu_provider (wired ke
  ctx.lalu_file_df) + _assign_lalu_column/_result_cols/COLUMNS/
  _safe_float/_cell_tags (dulu AttributeError — 3 sub-tab mati total).
- _SaldoMinusEngine: + _col_to_df/_format_col_series/_cell_tags.
- Mode saldo sistem diteruskan ke engine per-resto (parity v3.11.59
  bug-1: nominal ≡ tab 📦/🧩); lalu_file_changed → refresh.
- Popup resto: kolom Resto BENAR (values[0] — dulu values[1]) + dari
  cache _pairs_df (tanpa recompute GUI-thread) + TOTAL + minus merah.
- Tanpa Harga: peta NOHARGA_COL_TO_DF + alasan _noharga_ket (dulu 3
  dari 6 kolom hilang senyap).
- __iid disembunyikan; neg/total/konsisten/fluktuatif cells; empty
  data membersihkan tabel; error path jujur.
"""
from __future__ import annotations

import logging
from typing import ClassVar

import pandas as pd
from PySide6.QtWidgets import (
    QComboBox,
    QLabel,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.business.nominal_resto_engine import (
    NOHARGA_COL_TO_DF,
    NOHARGA_COLUMNS,
)
from src.business.nominal_resto_engine import (
    NominalRestoEngineMixin as TkNominal,  # v3.23.0 — engine murni (DECOUPLING P1)
)
from src.business.saldo_minus_engine import (
    SaldoMinusEngineMixin as TkSaldoMinus,  # v3.23.0 — engine murni (DECOUPLING P1)
)

from ..theme import NEG_FG
from ..widgets import (
    Card,
    DataTable,
    EmptyState,
    FlowLayout,
    TableFullscreenHost,
    close_active_find_popup,
    icon_header,
    make_busy_indicator,
    make_column_menu_button,
    make_find_button,
    make_fullscreen_button,
    make_sort_menu_button,
)
from .common import payload_to_df

_LOG = logging.getLogger("stock_monitoring.ui_qt.nominal")


class _NominalEngine:
    """Duck-typed self utk TkNominal._compute_resto/_prepare_rows —
    atribut & method LENGKAP (audit: 6 anggota hilang → crash)."""

    _compute_resto = TkNominal._compute_resto
    _prepare_rows = TkNominal._prepare_rows
    _format_col_series = TkNominal._format_col_series
    # v3.23.10 — FIX BUG PRA-ADA (probe E2E): _is_lalu_extra hilang dari
    # duck type → _format_col_series kolom non-Rp (mis. Resto) AttributeError
    # → worker 'compute nominal gagal' → filter ⧩ t1 kolom non-Rp TIDAK
    # PERNAH mengubah tabel (sudah sejak duck type dibuat).
    _is_lalu_extra = TkNominal._is_lalu_extra
    _assign_lalu_column = TkNominal._assign_lalu_column
    _result_cols = TkNominal._result_cols
    _noharga_ket = staticmethod(TkNominal._noharga_ket)
    _safe_float = staticmethod(TkNominal._safe_float)
    COLUMNS = TkNominal.COLUMNS

    def __init__(self) -> None:
        self.data: pd.DataFrame | None = None
        self.harga_map: dict = {}
        self.konversi_map: dict | None = None
        self.saldo_sistem_map: dict = {}
        self.saldo_sistem_mode = "4217"
        self.tanggal_h = 26
        self._lalu_df = None
        self._lalu_provider = None          # wired oleh view → ctx
        self._lalu_extra: list = []         # v3.23.10 — dibaca
        # _is_lalu_extra SEBELUM compute pertama (guard _format_col_series
        # dipanggil provider popup pra-render)
        self._lalu_extra: list = []          # [(col_id, label, week)]
        self._lalu_frames: list = []
        self._lalu_loaded = None
        self._noharga_df = None
        self._pairs_df = None
        self._result_df = None
        self._kategori_sel: str | None = None
        self._n_dev_h_unfiltered = 0
        self._col_to_df: dict = {}
        self._cell_tags = True


class _SaldoMinusEngine:
    """Duck-typed self utk TkSaldoMinus._compute — lengkap."""

    _compute = TkSaldoMinus._compute
    _col_to_df = staticmethod(TkSaldoMinus._col_to_df)
    _format_col_series = TkSaldoMinus._format_col_series

    def __init__(self) -> None:
        self.data: pd.DataFrame | None = None
        self.saldo_sistem_map: dict = {}
        self.rincian_po_df: pd.DataFrame | None = None
        self._minus_df = None
        self._minus_data_id = None
        self._minus_h = None
        self._minus_mode = None
        self._minus_stats = None
        self._cell_tags = True


class NominalViewQt(QWidget):
    """Tab 💰 dengan QTabWidget 3 sub-tab (parity _sub_nb Tk)."""

    _MINUS_COLS: ClassVar[list[str]] = ["Resto", "Nama Barang", "Satuan", "Qty Mulai Minus",
                   "Mulai Minus", "Durasi", "Min Qty", "Max Qty", "Tipe",
                   "Nomor PO", "Status PO", "Keterangan"]

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.data: pd.DataFrame | None = None
        self.harga_map: dict = {}
        self.konversi_map: dict | None = None
        self.saldo_sistem_map: dict = {}
        self.rincian_po_df: pd.DataFrame | None = None
        self._dirty = False
        # v3.23.38 — LAZY TABS: dataset baru MENUNDA sampai tab nominal
        # pertama dibuka (master-prompt audit §3 — dulu 3 sub-tab
        # compute sekaligus pasca pipeline meski tak dibuka).
        self._pending_load = False
        self._busy = False
        self._pending = False
        self._worker = None
        # Follow Up snapshot jobs for the Nominal detail popup. Tracked
        # separately from the regular nominal-compute worker for clean shutdown.
        self._followup_workers: list = []
        self._col_sel1: dict[str, list | None] = {}
        self._col_sel2: dict[str, list | None] = {}
        self._col_sel3: dict[str, list | None] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)
        self._tabs = QTabWidget()
        root.addWidget(self._tabs, 1)
        # v3.23.45 — AUDIT UX DEEP FIX P5: layar penuh Nominal Deviasi
        # memasang tabel SUB-TAB AKTIF (master-prompt §6C — BUKAN
        # sub-tab lain): satu host, widget_fn lazy-resolve sub-tab
        # aktif saat tombol ditekan; objek tabel asli dipindah
        # (reparent) — state utuh, tanpa duplikat. Sub-tab berpindah
        # selama dialog terbuka tak mengacaukan pemulangan: host
        # menyimpan widget yg dibuka (bukan re-resolve) — lihat
        # TableFullscreenHost._w.
        self._fs_host = TableFullscreenHost(
            self, self._active_sub_table, self._active_sub_title)
        # v3.23.45 — AUDIT UX DEEP FIX P3: pindah SUB-TAB menutup
        # popup Find aktif (parity handler tab utama app.py — popup
        # lama menyasar tabel sub-tab LAMA; highlight/timer/target
        # basi dibersihkan; Ctrl+F berikutnya membuka popup utk
        # tabel sub-tab yang kini aktif).
        self._tabs.currentChanged.connect(self._on_subtab_changed)

        # --- sub-tab 1: Per Resto ----------------------------------
        self._t1 = QWidget()
        l1 = QVBoxLayout(self._t1)
        l1.setContentsMargins(8, 8, 8, 8)
        c1 = Card()
        cl1 = c1._lay
        cl1.addWidget(icon_header(
            "Nominal Deviasi per Resto", "coins",
            tooltip="Rp deviasi (harga 41.09 × deviasi kuantitas) per "
                    "resto — COM Deviasi + Biaya Packaging"))
        # v3.23.6 — AUDIT UI: baris filter me-wrap saat sempit.
        r1 = FlowLayout()
        self._lbl_h = QLabel("TANGGAL H · atur di 📦 Deviasi GR")
        self._lbl_h.setObjectName("muted")
        r1.addWidget(self._lbl_h)
        r1.addWidget(QLabel("KATEGORI"))
        self._cb_kategori = QComboBox()
        self._cb_kategori.setMinimumWidth(200)
        self._cb_kategori.currentIndexChanged.connect(self._on_kategori)
        r1.addWidget(self._cb_kategori)
        btn_kat_reset = QPushButton("✕ Reset Kategori")
        btn_kat_reset.clicked.connect(self._reset_kategori)
        r1.addWidget(btn_kat_reset)
        # v3.23.62 — PEMERATAAN FITUR RESET (task C): tombol ✕ Reset
        # Filter PER SUB-TAB. Per Resto: membersihkan HANYA filter
        # header ⧩ tabel Per Resto (_col_sel1) — kategori (combo +
        # tombol Reset Kategori) adalah filter TERPISAH yang tetap
        # berfungsi. _refresh() memakai FAST-PATH v3.23.40 (sig input
        # engine tak berubah → hanya _prepare_rows di-render ulang,
        # engine TIDAK dihitung ulang).
        self._btn_reset1 = QPushButton("✕ Reset Filter")
        self._btn_reset1.setToolTip(
            "Bersihkan seluruh filter header ⧩ tabel Per Resto "
            "(kategori tidak disentuh — pakai ✕ Reset Kategori).")
        self._btn_reset1.clicked.connect(self._reset_filter1)
        r1.addWidget(self._btn_reset1)
        r1.addStretch(1)
        r1.addWidget(make_column_menu_button(lambda: self._tbl1))
        btn1 = QPushButton("↔ Auto-Fit")
        btn1.clicked.connect(lambda: self._autofit(self._tbl1))
        r1.addWidget(btn1)
        # v3.23.25 — tombol urut EKSPLISIT (klik header JANGAN sort —
        # permintaan user) + tombol cari (konsistensi SEMUA tab) —
        # dipasang per sub-tab (Per Resto / Tanpa Harga / Saldo Minus).
        r1.addWidget(make_sort_menu_button(lambda: self._tbl1))
        r1.addWidget(make_find_button(lambda: self._tbl1))
        # v3.23.45 — P5: layar penuh sub-tab AKTIF (helper tunggal;
        # tombol tiap sub-tab → tabel sub-tab itu sendiri).
        r1.addWidget(make_fullscreen_button(self._fs_host))
        # v3.23.20 — indikator lokal saat compute nominal berjalan
        # (deep audit loading SEMUA tab compute — pola v3.23.7 §5).
        # SATU worker menghitung TIGA sub-tab (resto/no-harga/minus) →
        # satu indikator di sub-tab aktif pertama cukup jujur.
        self._prog, self._lbl_busy = make_busy_indicator(
            "Menghitung nominal…")
        r1.addWidget(self._prog)
        r1.addWidget(self._lbl_busy)
        cl1.addLayout(r1)
        self._tbl1 = DataTable()
        self._tbl1.double_clicked.connect(self._on_double_resto)
        self._tbl1.setup_header_filters(
            [c[0] for c in TkNominal.COLUMNS], self._on_hf1,
            lambda c: self._col_sel1.get(c), self._hf_values1)
        cl1.addWidget(self._tbl1, 1)
        self._foot1 = QLabel("Belum ada data.")
        self._foot1.setObjectName("hint")
        self._foot1.setWordWrap(True)
        cl1.addWidget(self._foot1)
        l1.addWidget(c1, 1)
        self._tabs.addTab(self._t1, "Per Resto")

        # --- sub-tab 2: Tanpa Harga --------------------------------
        self._t2 = QWidget()
        l2 = QVBoxLayout(self._t2)
        l2.setContentsMargins(8, 8, 8, 8)
        c2 = Card()
        cl2 = c2._lay
        cl2.addWidget(icon_header(
            "Pasangan Tanpa Harga", "warning",
            tooltip="Pasangan ber-deviasi tanpa harga di 41.09 — tidak "
                    "ikut nominal (GLOBAL — tak terikat filter kategori "
                    "tab Per Resto)"))
        # v3.23.7 — task §3: toolbar kecil utk tabel tanpa-harga
        # (menu Kolom + Auto-Fit — konsisten dgn kartu Per Resto).
        r2 = FlowLayout()
        # v3.23.62 — ✕ Reset Filter sub-tab Tanpa Harga: bersihkan
        # HANYA _col_sel2 lalu re-render LOKAL dari snapshot _noharga_df
        # (parity jalur _on_hf2 — TANPA worker / TANPA menghitung ulang
        # engine; sub-tab lain tidak dirender ulang).
        self._btn_reset2 = QPushButton("✕ Reset Filter")
        self._btn_reset2.setToolTip(
            "Bersihkan seluruh filter header ⧩ tabel Tanpa Harga.")
        self._btn_reset2.clicked.connect(self._reset_filter2)
        r2.addWidget(self._btn_reset2)
        r2.addStretch(1)
        r2.addWidget(make_column_menu_button(lambda: self._tbl2))
        btn2 = QPushButton("↔ Auto-Fit")
        btn2.clicked.connect(lambda: self._autofit(self._tbl2))
        r2.addWidget(btn2)
        # v3.23.25 — urut + cari per sub-tab (konsistensi v3.23.25).
        r2.addWidget(make_sort_menu_button(lambda: self._tbl2))
        r2.addWidget(make_find_button(lambda: self._tbl2))
        # v3.23.45 — P5: layar penuh sub-tab AKTIF.
        r2.addWidget(make_fullscreen_button(self._fs_host))
        cl2.addLayout(r2)
        self._tbl2 = DataTable()
        self._tbl2.setup_header_filters(
            [c[0] if isinstance(c, tuple) else c for c in NOHARGA_COLUMNS],
            self._on_hf2, lambda c: self._col_sel2.get(c),
            self._hf_values2)
        cl2.addWidget(self._tbl2, 1)
        self._foot2 = QLabel("Belum ada data.")
        self._foot2.setObjectName("hint")
        cl2.addWidget(self._foot2)
        l2.addWidget(c2, 1)
        self._tabs.addTab(self._t2, "Tanpa Harga")

        # --- sub-tab 3: Saldo Sistem Minus -------------------------
        self._t3 = QWidget()
        l3 = QVBoxLayout(self._t3)
        l3.setContentsMargins(8, 8, 8, 8)
        c3 = Card()
        cl3 = c3._lay
        cl3.addWidget(icon_header(
            "Saldo Sistem Minus", "warning",
            tooltip="Pasangan yang saldo sistemnya minus (durasi, tipe, "
                    "nomor PO)"))
        self._kpi_minus = QLabel("")
        self._kpi_minus.setObjectName("hint")
        self._kpi_minus.setWordWrap(True)
        cl3.addWidget(self._kpi_minus)
        r3 = FlowLayout()
        # v3.23.62 — ✕ Reset Filter sub-tab Saldo Sistem Minus:
        # bersihkan HANYA _col_sel3 lalu re-render LOKAL dari payload
        # minus tersimpan (parity jalur _on_hf3 — TANPA worker).
        self._btn_reset3 = QPushButton("✕ Reset Filter")
        self._btn_reset3.setToolTip(
            "Bersihkan seluruh filter header ⧩ tabel Saldo Sistem "
            "Minus.")
        self._btn_reset3.clicked.connect(self._reset_filter3)
        r3.addWidget(self._btn_reset3)
        r3.addStretch(1)
        r3.addWidget(make_column_menu_button(lambda: self._tbl3))
        btn3 = QPushButton("↔ Auto-Fit")
        btn3.clicked.connect(lambda: self._autofit(self._tbl3))
        r3.addWidget(btn3)
        # v3.23.25 — urut + cari per sub-tab (konsistensi v3.23.25).
        r3.addWidget(make_sort_menu_button(lambda: self._tbl3))
        r3.addWidget(make_find_button(lambda: self._tbl3))
        # v3.23.45 — P5: layar penuh sub-tab AKTIF.
        r3.addWidget(make_fullscreen_button(self._fs_host))
        cl3.addLayout(r3)
        self._tbl3 = DataTable()
        self._tbl3.double_clicked.connect(self._on_double_minus)
        self._tbl3.setup_header_filters(
            self._MINUS_COLS, self._on_hf3,
            lambda c: self._col_sel3.get(c), self._hf_values3)
        cl3.addWidget(self._tbl3, 1)
        self._foot3 = QLabel("Belum ada data.")
        self._foot3.setObjectName("hint")
        cl3.addWidget(self._foot3)
        l3.addWidget(c3, 1)
        self._tabs.addTab(self._t3, "Saldo Sistem Minus")

        self._empty = EmptyState(
            "Belum ada data Nominal Deviasi",
            "Jalankan pipeline di tab 🚀 Proses.",
            cta_text="🚀 Jalankan Pipeline",
            cta_cb=self._go_proses)
        self._empty.hide()
        root.addWidget(self._empty, 1)

        ctx.data_ready.connect(self._on_data_ready)
        ctx.shared_changed.connect(self._on_shared_changed)
        ctx.lalu_file_changed.connect(self._on_lalu_file_changed)

    # ------------------------------------------------------------
    def _go_proses(self) -> None:
        cb = getattr(self.ctx, "go_to_tab", None)
        if callable(cb):
            cb("proses")

    # ------------------------------------------------------------
    # v3.23.45 — AUDIT UX DEEP FIX P3/P5: sub-tab aktif
    # ------------------------------------------------------------
    def _active_sub_table(self):
        """Tabel SUB-TAB AKTIF (P5 widget_fn; parity resolusi Ctrl+F
        app.py _find_tables_active_tab — dgn fallback atribut utk
        situasi page belum terpasang penuh saat dipanggil awal)."""
        try:
            page = self._tabs.currentWidget()
        except RuntimeError:
            return None
        if page is not None:
            tbls = page.findChildren(DataTable)
            if tbls:
                return tbls[0]
        for attr in ("_tbl1", "_tbl2", "_tbl3"):
            t = getattr(self, attr, None)
            if t is not None:
                return t
        return None

    def _active_sub_title(self) -> str:
        """Judul sub-tab aktif utk jendela layar penuh (P5 title_fn)."""
        try:
            i = self._tabs.currentIndex()
            if 0 <= i < self._tabs.count():
                return (f"Nominal Deviasi — {self._tabs.tabText(i)}")
        except RuntimeError:
            pass
        return "Nominal Deviasi"

    def _on_subtab_changed(self, _idx: int) -> None:
        """P3 — pindah SUB-TAB nominal: popup Find aktif global ditutup
        BERSIH (closeEvent popup → _clear_all: highlight tabel sub-tab
        LAMA dihapus, timer debounce/scan/rescan di-stop, generation
        guard dinaikkan, referensi _ACTIVE dilepas). Popup menarget
        tabel sub-tab lama tak boleh menempel di sub-tab baru."""
        close_active_find_popup()

    def on_shown(self) -> None:
        # v3.23.38 — LAZY TABS: tuntaskan muat tertunda DULU.
        # v3.23.38b — on_shown = klaim "tab dibuka": pending dimuat LANGSUNG (force), tanpa re-check should_load_now (re-check membuat defer tak berujung bila dipanggil programatik — parity test memanggil on_shown langsung).
        if getattr(self, "_pending_load", False):
            self._pending_load = False
            self._on_data_ready_now(force=True)
            return
        if self._dirty:
            self._dirty = False
            self._refresh()

    # ------------------------------------------------------------
    # v3.23.20 — indikator lokal compute (pola v3.23.7 task §5:
    # pivot/deviasi — sekarang tab Nominal Deviasi juga).
    # ------------------------------------------------------------
    def _busy_on(self) -> None:
        self._prog.show()
        self._lbl_busy.show()

    def _busy_off(self) -> None:
        """Matikan indikator lokal (dipanggil di SEMUA jalur akhir:
        sukses / gagal / hasil-basi-dibuang) — tak ada spinner abadi."""
        self._prog.hide()
        self._lbl_busy.hide()

    def load_data(self, data: pd.DataFrame,
                  harga_map: dict | None = None,
                  konversi_map: dict | None = None,
                  saldo_sistem_map: dict | None = None,
                  rincian_po_df: pd.DataFrame | None = None) -> None:
        self.data = data
        self.harga_map = harga_map or {}
        self.konversi_map = konversi_map
        self.saldo_sistem_map = saldo_sistem_map or {}
        self.rincian_po_df = rincian_po_df
        self._gen = getattr(self, "_gen", 0) + 1   # invalidasi in-flight
        # v3.23.40 — invalidasi cache fast-path ⧩ (data/peta baru —
        # id berubah, tapi cabut eksplisit supaya tak pernah dipakai
        # lintas dataset).
        self._last_payload = None
        self._last_sig = None
        # v3.23.5 — AUDIT FIX 1-g#4: invalidasi cache saldo-minus saat
        # data baru (parity Tk saldo_minus_view.load_data — dulu cache
        # id(data) bertahan: 2+ run pipeline saat tab tersembunyi bisa
        # menyajikan hasil compute data LAMA bila alamat objek terpakai
        # ulang). _seng dibuat LAZY di _refresh — guard getattr.
        _seng = getattr(self, "_seng", None)
        if _seng is not None:
            _seng._minus_df = None
            _seng._minus_data_id = None
        # filter state di-reset saat data baru (parity Tk)
        self._col_sel1 = {}
        self._col_sel2 = {}
        self._col_sel3 = {}
        if data is None or data.empty:
            self._clear_tables()
            self._tabs.hide()
            self._empty.show()
            return
        self._empty.hide()
        self._tabs.show()
        self._populate_kategori()
        self._refresh()

    def _clear_tables(self) -> None:
        # v3.23.11 — AUDIT UI (P2): jalur tabel penuh (bukan model-level
        # bypass) supaya header tabel kosong tetap difit + '__*' tersembunyi
        self._tbl1.set_dataframe(
            pd.DataFrame(columns=[c[0] for c in TkNominal.COLUMNS]),
            narrow_hide=["Biaya Packaging"],
            priority_cols=["Resto", "Nominal Deviasi", "COM Deviasi"])
        self._tbl2.set_dataframe(pd.DataFrame())
        self._tbl3.set_dataframe(
            pd.DataFrame(columns=self._MINUS_COLS),
            narrow_hide=["Keterangan"],
            priority_cols=["Resto", "Nama Barang", "Mulai Minus"])
        for f in (self._foot1, self._foot2, self._foot3):
            f.setText("Belum ada data.")
        self._kpi_minus.setText("")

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
        # v3.23.40 — GUARD IDENTITAS DATASET (pola deviasi v3.23.38):
        # dataset yang SUDAH dimuat view ini TIDAK dimuat ulang —
        # menutup race double-compute closure kembar antrean defer
        # (compute 2× dataset sama + reset ⧩ user). Run baru selalu
        # membuat objek DataFrame baru.
        if self.ctx.append1_df is not None and (
                self.data is None
                or self.data is not self.ctx.append1_df):
            # v3.23.38 — LAZY TABS: view tersembunyi TIDAK compute —
            # tandai _pending_load; on_shown (tab dibuka) memuat dgn
            # dataset TERBARU.
            from .common import should_load_now
            if force or should_load_now(self):
                self.load_data(self.ctx.append1_df,
                               self.ctx.harga_map,
                               self.ctx.konversi_map,
                               self.ctx.saldo_sistem_map,
                               self.ctx.rincian_po_df)
            else:
                self._pending_load = True
                self._dirty = False   # superseded oleh muat penuh

    def on_kategori_manual_changed(self) -> None:
        """Kategori manual berubah (tab ⚙️ Config instant-apply) —
        parity Tk nominal_resto_view: segarkan nilai kategori + render
        ulang (pasien saat busy: antre _pending).

        v3.23.41 — FIX BUG 1 (P1): apply_live/revert_live memutasi
        kolom KATEGORI append1_df IN-PLACE (objek sama → id() tetap)
        sehingga sig fast-path ⧩ (_compute_sig memakai id(self.data))
        IDENTIK dgn compute terakhir — fast-path hanya menjalankan
        _prepare_rows atas result_raw LAMA (kategori pra-manual) dan
        engine TIDAK pernah dihitung ulang. Batalkan cache fast-path
        eksplisit + invalidasi worker in-flight (bump _gen — hasilnya
        berbasis data pra-mutasi/tengah-mutasi, tak boleh jadi cache
        maupun render final) supaya refresh berikutnya SELALU jalur
        penuh."""
        if self.data is None or self.data.empty:
            return
        self._last_payload = None
        self._last_sig = None
        self._populate_kategori()
        if self._busy:
            self._gen = getattr(self, "_gen", 0) + 1   # buang worker basi
            self._pending = True   # flush di done()/on_fail() → refresh penuh
            return
        if self.isVisible():
            self._refresh()
        else:
            self._dirty = True

    def _on_lalu_file_changed(self) -> None:
        """File deviasi bulan lalu berganti → recompute (kolom lalu)."""
        if self.isVisible():
            self._refresh()
        else:
            self._dirty = True

    def _on_shared_changed(self, name: str, _v) -> None:
        if name in ("tanggal_h", "saldo_mode"):
            if self.isVisible():
                self._refresh()
            else:
                self._dirty = True

    # ------------------------------------------------------------
    def _populate_kategori(self) -> None:
        """KATEGORI combo tab Per Resto — entri virtual gabungan HANYA
        bila relevan dgn data + default Deviasi-fallback (parity Tk
        v3.9.49 — audit FIX: entry gabungan di data tanpa kategori
        rekap memfilter 0 baris)."""
        from src.pipeline.helpers import (
            KATEGORI_BLANK_LABEL,
            KATEGORI_DEFAULT_LABEL,
            kategori_has_default_values,
        )
        df = self.data
        self._cb_kategori.blockSignals(True)
        self._cb_kategori.clear()
        self._cb_kategori.addItem("Semua", None)
        has_default = False
        if df is not None and "KATEGORI" in df.columns:
            has_default = kategori_has_default_values(df["KATEGORI"])
        if has_default:
            self._cb_kategori.addItem(KATEGORI_DEFAULT_LABEL,
                                      KATEGORI_DEFAULT_LABEL)
        if df is not None and "KATEGORI" in df.columns:
            # v3.23.6 — AUDIT RESPONSIVENESS: iterasi UNIQUE dulu (vektor)
            # — dulu set-comprehension Python atas SELURUH baris data
            # (profil 120k: ±100-200ms per load). Hasil identik: set dari
            # nilai unik = set dari semua nilai (duplikat tak menambah).
            for v in sorted({str(x) for x in df["KATEGORI"].dropna()
                             .unique()
                             if str(x).strip()
                             and str(x) != KATEGORI_DEFAULT_LABEL}):
                if self._cb_kategori.findData(v) < 0:
                    self._cb_kategori.addItem(v, v)
        self._cb_kategori.addItem(KATEGORI_BLANK_LABEL, KATEGORI_BLANK_LABEL)
        i_def = self._cb_kategori.findData(KATEGORI_DEFAULT_LABEL)
        i_dev = -1
        for i in range(self._cb_kategori.count()):
            if str(self._cb_kategori.itemText(i)).strip().lower() == \
                    "deviasi":
                i_dev = i
                break
        sel = i_def if i_def >= 0 else (max(i_dev, 0))
        self._cb_kategori.setCurrentIndex(sel)
        self._cb_kategori.blockSignals(False)

    def _on_kategori(self, *_a) -> None:
        val = self._cb_kategori.currentData()
        eng = getattr(self, "_eng", None)
        if eng is not None:
            eng._kategori_sel = val
        self._refresh()

    def _reset_kategori(self) -> None:
        self._cb_kategori.blockSignals(True)
        self._cb_kategori.setCurrentIndex(0)
        self._cb_kategori.blockSignals(False)
        eng = getattr(self, "_eng", None)
        if eng is not None:
            eng._kategori_sel = None
        self._refresh()

    # ------------------------------------------------------------
    # v3.23.40 — AUDIT PERF P1: fast-path ⧩ Per Resto (t1)
    # ------------------------------------------------------------
    def _compute_sig(self, h, kategori, ss_mode):
        """Sidik jari SEMUA input yang menentukan hasil _compute_resto
        + noharga + minus + pairs (identitas objek data/peta + nilai
        kontrol). Bila sig sama dgn compute sukses terakhir, klik ⧩ t1
        cukup menjalankan ulang _prepare_rows (filter) — engine TIDAK
        dihitung ulang."""
        return (id(self.data), id(self.harga_map),
                id(self.konversi_map), id(self.saldo_sistem_map),
                id(self.rincian_po_df), h, kategori, ss_mode,
                id(self.ctx.lalu_file_df))

    def _refresh_fast(self, sig) -> None:
        """Fast-path ⧩ t1: input engine identik (sig sama) → hasil
        _compute_resto/_noharga_df/minus/pairs_df TIDAK berubah. Jalankan
        ulang HANYA _prepare_rows (filter ⧩ + items + status t1) di
        worker; t2/t3 TIDAK dirender ulang (input & filter ⧩ mereka
        tak berubah — state tabel sudah benar). Semua guard parity
        jalur penuh: gen-check + pending-flush + busy-gate."""
        self._busy = True
        self._busy_on()
        self._gen = getattr(self, "_gen", 0) + 1
        gen = self._gen
        eng = self._eng
        h = self.ctx.shared_h.h
        last = self._last_payload
        col_sel1 = {c: s for c, s in self._col_sel1.items()
                    if s is not None}
        self._lbl_h.setText(f"TANGGAL H = {h} (atur di 📦 Deviasi GR)")

        def work():
            payload = eng._prepare_rows(
                last["result_raw"], {"col_sel": col_sel1}, h)
            payload["result_raw"] = last["result_raw"]
            payload["noharga_df"] = last.get("noharga_df")
            payload["minus"] = last.get("minus")
            payload["pairs_df"] = last.get("pairs_df")
            return payload

        def done(payload):
            if gen != getattr(self, "_gen", 0):
                self._busy = False
                self._busy_off()
                if self._pending:
                    self._pending = False
                    self._refresh()
                return
            self._busy = False
            self._busy_off()
            self._last_payload = payload
            self._last_sig = sig
            self._render_resto(payload)
            if self._pending:
                self._pending = False
                self._refresh()

        def on_fail(msg, _tb):
            self._busy = False
            self._busy_off()
            _LOG.error("fast-path nominal gagal: %s", msg,
                       exc_info=True)
            self._foot1.setText(f"⚠ Gagal menghitung nominal: {msg}")
            if self._pending:
                self._pending = False
                self._refresh()

        from ..workers import FunctionWorker
        self._worker = FunctionWorker(work, parent=self)
        self._worker.done.connect(done)
        self._worker.failed.connect(on_fail)
        self._worker.finished.connect(self._worker.deleteLater)
        self._worker.start()

    # ------------------------------------------------------------
    def _refresh(self) -> None:
        if self._busy:
            self._pending = True
            return
        if self.data is None or self.data.empty:
            return
        # v3.23.40 — AUDIT PERF P1: FAST-PATH ⧩ Per Resto. Klik ⧩ t1
        # dulu menjalankan ULANG seluruh engine (agregasi 300-900k
        # baris + noharga global + merge lalu + compute minus ≈ 1,5-4 s
        # spinner + busy-gate menahan tab lain) padahal result mentah
        # sudah tersimpan di _t1_result & col_sel hanya dipakai
        # _prepare_rows. Bila sig input engine identik dgn compute
        # sukses terakhir → jalankan fast-path (hanya _prepare_rows).
        _h0 = self.ctx.shared_h.h
        _kat0 = self._cb_kategori.currentData()
        _ss0 = self.ctx.shared_saldo_mode.mode
        _sig0 = self._compute_sig(_h0, _kat0, _ss0)
        if (getattr(self, "_last_payload", None) is not None
                and getattr(self, "_last_sig", None) == _sig0
                and getattr(self, "_eng", None) is not None
                and self._last_payload.get("result_raw") is not None):
            self._refresh_fast(_sig0)
            return
        self._busy = True
        # v3.23.20 — indikator lokal ON (hilang di SEMUA jalur akhir:
        # done normal / done hasil-basi / on_fail).
        self._busy_on()
        self._gen = getattr(self, "_gen", 0) + 1
        gen = self._gen
        h = self.ctx.shared_h.h
        data = self.data
        self._eng = getattr(self, "_eng", None) or _NominalEngine()
        eng = self._eng
        eng.data = data
        eng.harga_map = self.harga_map
        eng.konversi_map = self.konversi_map
        eng.saldo_sistem_map = self.saldo_sistem_map
        eng.tanggal_h = h
        # AUDIT FIX: mode saldo sistem + provider lalu diteruskan
        # (parity v3.11.59 bug-1 + jalur lalu hidup).
        eng.saldo_sistem_mode = self.ctx.shared_saldo_mode.mode
        eng._lalu_provider = lambda: self.ctx.lalu_file_df
        eng._kategori_sel = self._cb_kategori.currentData()
        self._seng = getattr(self, "_seng", None) or _SaldoMinusEngine()
        seng = self._seng
        seng.data = data
        seng.saldo_sistem_map = self.saldo_sistem_map
        seng.rincian_po_df = self.rincian_po_df
        ss_mode = self.ctx.shared_saldo_mode.mode
        col_sel1 = {c: s for c, s in self._col_sel1.items()
                    if s is not None}
        self._lbl_h.setText(f"TANGGAL H = {h} (atur di 📦 Deviasi GR)")

        def work():
            result = eng._compute_resto(data, h)
            payload = eng._prepare_rows(result, {"col_sel": col_sel1}, h)
            # v3.23.10 — result MENTAH (pra-⧩) utk provider popup t1
            payload["result_raw"] = result
            payload["noharga_df"] = eng._noharga_df
            payload["minus"] = seng._compute(
                {"col_sel": {}, "tanggal_h": h,
                 "saldo_sistem_mode": ss_mode})
            payload["pairs_df"] = eng._pairs_df
            return payload

        def done(payload):
            if gen != getattr(self, "_gen", 0):
                # v3.23.5 — AUDIT FIX 2-a#3 (P1): flush antrean pending
                # (dulu dibuang → render data baru tak pernah jalan).
                self._busy = False
                self._busy_off()
                if self._pending:
                    self._pending = False
                    self._refresh()
                return
            self._busy = False
            self._busy_off()
            # v3.23.40 — simpan payload+sig utk fast-path ⧩ t1 (sig
            # diambil saat compute MULAI — perubahan state selama run
            # (H/kategori/mode/lalu) membuat sig berikutnya ≠ → jalur
            # penuh, cache tak pernah dipakai basi).
            self._last_payload = payload
            self._last_sig = _sig0
            self._render_resto(payload)
            self._render_noharga(payload.get("noharga_df"))
            self._render_minus(payload.get("minus"))
            if self._pending:
                self._pending = False
                self._refresh()

        def on_fail(msg, _tb):
            # v3.23.5 — AUDIT FIX 2-a#3: antrean request terbaru tetap
            # dijalankan pasca-error worker lama (dulu dibuang).
            self._busy = False
            self._busy_off()
            _LOG.error("compute nominal gagal: %s", msg, exc_info=True)
            # audit FIX: jalur error jujur di SEMUA sub-tab
            for f in (self._foot1, self._foot2, self._foot3):
                f.setText(f"⚠ Gagal menghitung nominal: {msg}")
            if self._pending:
                self._pending = False
                self._refresh()

        from ..workers import FunctionWorker
        self._worker = FunctionWorker(work, parent=self)
        self._worker.done.connect(done)
        self._worker.failed.connect(on_fail)
        self._worker.finished.connect(self._worker.deleteLater)
        self._worker.start()

    # --- header filters (⧩) --------------------------------------
    def _on_hf1(self, col: str, values) -> None:
        self._col_sel1[col] = values
        self._refresh()

    def _reset_filter1(self) -> None:
        """v3.23.62 — RESET FILTER ⧩ sub-tab Per Resto (pemerataan C).

        Membersihkan HANYA ``_col_sel1`` (filter header tabel Per
        Resto); ``_col_sel2``/``_col_sel3`` sub-tab lain TIDAK
        tersentuh. Satu ``_refresh()`` — fast-path v3.23.40 membuat
        sig input engine identik (H/kategori/mode/identitas dataset
        tak berubah) → worker menjalankan ulang HANYA _prepare_rows
        dari ``result_raw`` cache: TIDAK ada penghitungan engine
        ulang (agregasi 300k-900k baris) demi sekadar melepas
        filter. Guard _busy/_pending/_gen jalur penuh tetap berlaku
        (reset saat worker jalan → antre _pending, flush di done())."""
        self._col_sel1 = {}
        self._refresh()

    def _reset_filter2(self) -> None:
        """v3.23.62 — RESET FILTER ⧩ sub-tab Tanpa Harga (pemerataan C).

        Membersihkan HANYA ``_col_sel2`` lalu re-render LOKAL dari
        snapshot ``_eng._noharga_df`` — jalur PERSIS ``_on_hf2``:
        TANPA worker, TANPA menghitung ulang engine, sub-tab lain
        tak dirender ulang. Data sumber & hasil perhitungan engine
        tak tersentuh."""
        self._col_sel2 = {}
        eng = getattr(self, "_eng", None)
        self._render_noharga(
            getattr(eng, "_noharga_df", None) if eng is not None
            else None)

    def _reset_filter3(self) -> None:
        """v3.23.62 — RESET FILTER ⧩ sub-tab Saldo Sistem Minus.

        Membersihkan HANYA ``_col_sel3`` lalu re-render LOKAL dari
        payload minus terakhir (``_last_minus``) — jalur PERSIS
        ``_on_hf3``: TANPA worker, TANPA menghitung ulang engine."""
        self._col_sel3 = {}
        self._render_minus(getattr(self, "_last_minus", {"items": []}))

    def _on_hf2(self, col: str, values) -> None:
        self._col_sel2[col] = values
        self._render_noharga(getattr(self._eng, "_noharga_df", None))

    def _on_hf3(self, col: str, values) -> None:
        self._col_sel3[col] = values
        self._render_minus(getattr(self, "_last_minus", {"items": []}))

    # --- render per sub-tab --------------------------------------
    # ------------------------------------------------------------
    # v3.23.10 — PROVIDER NILAI POPUP ⧩ (AutoFilter Excel; parity
    # deviasi _hf_values v3.23.9): nilai dari dataset yang lolos
    # filter LAIN (kolom sendiri dikecualikan). Tanpa provider, popup
    # membaca df model = hasil filter AKTIF termasuk filter kolom
    # sendiri → nilai lain lenyap dari popup (bug P0 v3.23.9).
    # ------------------------------------------------------------
    def _hf_values1(self, col: str) -> list | None:
        """Tabel Per Resto: replay ⧩ col_sel1 atas result MENTAH
        (pra-⧩, cache dari worker) — matching label-ATAU-mentah
        PERSIS engine._prepare_rows (filter_disp_mask +
        _format_col_series)."""
        df = getattr(self, "_t1_result", None)
        eng = getattr(self, "_eng", None)
        if df is None or df.empty or eng is None:
            return None
        if col not in df.columns:
            return None
        f = df
        for c, sel in self._col_sel1.items():
            if c == col or sel is None or c not in f.columns:
                continue
            fmt = eng._format_col_series(c, f[c])
            from src.business.widgets_base import filter_disp_mask
            f = f[filter_disp_mask(fmt, sel)]
        if f is None or f.empty:
            return []
        fmt = eng._format_col_series(col, f[col])
        import math
        vc = fmt.value_counts(dropna=False)
        out: list[tuple[str, int]] = []
        for val, n in vc.items():
            disp = "" if val is None or (
                isinstance(val, float) and math.isnan(val)) else str(val)
            out.append((disp, int(n)))
        return out

    def _apply_noharga_sel(self, out, exclude_col):
        """Terapkan ⧩ col_sel2 pada frame display Tanpa Harga.

        Dipakai BERSAMA oleh _render_noharga (exclude=None — semua
        filter) dan provider _hf_values2 (exclude=kolom sendiri) —
        SATU implementasi, tak bisa saling beda (semantik: nilai
        display 'Qty Deviasi' diformat ribuan-titik + label ATAU
        mentah — parity blok asli v3.12.1)."""
        for disp, dfcol in NOHARGA_COL_TO_DF.items():
            sel = self._col_sel2.get(disp)
            if sel is None or dfcol not in out.columns:
                continue
            if exclude_col is not None and disp == exclude_col:
                continue
            raw = out[dfcol].astype(str)
            if dfcol == "Qty Deviasi":
                disp_vals = raw.map(
                    lambda v: f"{float(v):,.0f}".replace(",", ".")
                    if _is_num(v) else str(v))
            else:
                disp_vals = raw
            mask = raw.isin({str(x) for x in sel}) | \
                disp_vals.isin({str(x) for x in sel})
            out = out[mask]
        return out

    def _hf_values2(self, col: str) -> list | None:
        """Tabel Tanpa Harga: replay ⧩ col_sel2 atas snapshot PRA-
        filter _t2_out_all (dibangun _render_noharga sebelum filter)."""
        out = getattr(self, "_t2_out_all", None)
        if out is None or out.empty:
            return None
        dfcol = NOHARGA_COL_TO_DF.get(col)
        if dfcol is None or dfcol not in out.columns:
            return None
        f = self._apply_noharga_sel(out, col)
        if f is None or f.empty:
            return []
        raw = f[dfcol].astype(str)
        if dfcol == "Qty Deviasi":
            disp_vals = raw.map(
                lambda v: f"{float(v):,.0f}".replace(",", ".")
                if _is_num(v) else str(v))
        else:
            disp_vals = raw
        vc = disp_vals.value_counts(dropna=False)
        out2: list[tuple[str, int]] = []
        for val, n in vc.items():
            out2.append(("" if val is None else str(val), int(n)))
        return out2

    def _hf_values3(self, col: str) -> list | None:
        """Tabel Saldo Sistem Minus: replay ⧩ col_sel3 atas snapshot
        PRA-filter _t3_df_all — matching astype(str).isin PERSIS
        blok filter _render_minus (parity saldo_minus Tk)."""
        df = getattr(self, "_t3_df_all", None)
        if df is None or df.empty or col not in df.columns:
            return None
        f = df
        for c, sel in self._col_sel3.items():
            if c == col or sel is None or c not in f.columns:
                continue
            f = f[f[c].astype(str).isin({str(x) for x in sel})]
        if f is None or f.empty:
            return []
        vc = f[col].astype(str).value_counts(dropna=False)
        out: list[tuple[str, int]] = []
        for val, n in vc.items():
            out.append(("" if val is None else str(val), int(n)))
        return out

    def _render_resto(self, payload) -> None:
        # v3.23.10 — result mentah (pra-⧩) utk provider popup t1
        self._t1_result = (payload or {}).get("result_raw")
        model = self._tbl1.model_()
        items = (payload or {}).get("items", [])
        col_ids = self._eng._result_cols()
        if not items:
            # v3.23.11 — AUDIT UI (P2): jalur tabel penuh (fit header utk
            # tabel kosong; parity argumen render normal)
            self._tbl1.set_dataframe(
                pd.DataFrame(columns=col_ids),
                narrow_hide=["Biaya Packaging"],
                priority_cols=["Resto", "Nominal Deviasi", "COM Deviasi"])
            self._foot1.setText((payload or {}).get(
                "status", "Belum ada data."))
            return
        df, _iids = payload_to_df(items, col_ids, check_col=None)
        model.set_row_key_column("__iid")
        hl = {}
        for iid, col in (payload or {}).get("neg_cells", []) or []:
            hl[(str(iid), str(col))] = (None, NEG_FG, False)
        for iid, col in (payload or {}).get("total_cells", []) or []:
            hl[(str(iid), str(col))] = (None, None, True)
        model.set_highlight_cells(hl)

        def _row_colors(rec: dict):
            iid = str(rec.get("__iid", ""))
            if iid == "row_total":
                return ("#0f172a", "#e2e8f0", True)   # TOTAL pinned style
            return (None, None, False)

        model.set_row_colors(_row_colors)
        model.set_numeric_columns(
            [c for c in col_ids if c not in ("Resto",)])
        self._tbl1.set_dataframe(
            df, narrow_hide=["Biaya Packaging"],
            priority_cols=["Resto", "Nominal Deviasi", "COM Deviasi"])
        self._foot1.setText(payload.get("status", ""))

    def _render_noharga(self, nh_df) -> None:
        model = self._tbl2.model_()
        disp_cols = [c[0] if isinstance(c, tuple) else c
                     for c in NOHARGA_COLUMNS]
        if nh_df is None or getattr(nh_df, "empty", True):
            # v3.23.11 — AUDIT UI (P2): jalur tabel penuh (fit header)
            self._tbl2.set_dataframe(pd.DataFrame(columns=disp_cols))
            self._foot2.setText("Belum ada data.")
            return
        df = nh_df.copy()
        # AUDIT FIX: peta display→df + alasan keterangan (dulu 3 dari 6
        # kolom hilang senyap — NOHARGA_COL_TO_DF diabaikan).
        if "Harga Tampil" in df.columns:
            df["Keterangan"] = df["Harga Tampil"].map(
                self._eng._noharga_ket)
        out = pd.DataFrame({
            disp: df[dfcol] if dfcol in df.columns else ""
            for disp, dfcol in NOHARGA_COL_TO_DF.items()})
        # kolom Keterangan display = alasan (bukan harga mentah)
        if "Harga Tampil" in df.columns:
            out["Keterangan"] = df["Harga Tampil"].map(
                self._eng._noharga_ket)
        # v3.23.10 — snapshot PRA-filter utk provider popup t2
        self._t2_out_all = out
        # filter ⧩ lokal — nilai display (label) ATAU mentah
        out = self._apply_noharga_sel(out, None)
        out = out.reset_index(drop=True)
        model.set_numeric_columns(["Kuantiti Deviasi"])
        self._tbl2.set_dataframe(out)
        self._foot2.setText(
            f"{len(out)} pasangan tanpa harga (global — pra-filter "
            "kategori tab Per Resto)")

    def _render_minus(self, payload) -> None:
        self._last_minus = payload or {}
        model = self._tbl3.model_()
        items = (payload or {}).get("items", [])
        if not items:
            # v3.23.11 — AUDIT UI (P2): jalur tabel penuh (fit header;
            # parity argumen render normal)
            self._tbl3.set_dataframe(
                pd.DataFrame(columns=self._MINUS_COLS),
                narrow_hide=["Keterangan"],
                priority_cols=["Resto", "Nama Barang", "Mulai Minus"])
            self._foot3.setText((payload or {}).get(
                "status", "Belum ada data."))
            self._kpi_minus.setText("")
            return
        col_ids = [c[0] for c in TkSaldoMinus.COLUMNS] \
            if hasattr(TkSaldoMinus, "COLUMNS") else self._MINUS_COLS
        df, _iids = payload_to_df(items, col_ids, check_col=None)
        # v3.23.10 — snapshot PRA-filter utk provider popup t3
        self._t3_df_all = df
        # filter ⧩ lokal (client-side — parity saldo_minus Tk)
        # filter ⧩ lokal (client-side — parity saldo_minus Tk)
        for col, sel in self._col_sel3.items():
            if sel is None or col not in df.columns:
                continue
            df = df[df[col].astype(str).isin({str(x) for x in sel})]
        df = df.reset_index(drop=True)
        model.set_row_key_column("__iid")
        hl = {}
        for iid, col in (payload or {}).get("neg_cells", []) or []:
            hl[(str(iid), str(col))] = (None, NEG_FG, False)
        for iid, col in (payload or {}).get(
                "resto_khusus_cells", []) or []:
            hl[(str(iid), str(col))] = ("#92400e", "#fef3c7", False)
        model.set_highlight_cells(hl)

        # v3.23.40 — AUDIT PERF P0: set konsisten/fluktuatif dibangun
        # SEKALI di luar closure (dulu di DALAM _row_colors → dibangun
        # ulang per baris via _row_colors_cached = O(n×m) hash-set ≈
        # 3-10 s freeze paint pertama tab Saldo Sistem Minus @ ribuan
        # baris — penyumbang utama nominal activate ±4 s di bench 900k).
        # Nilai & urutan hasil PERSIS: keanggotaan set identik.
        #
        # v3.23.41 CI-2 — FIX TRACEBACK AKTUAL CI (run 49080860514,
        # nominal_view.py:942 "ValueError: too many values to unpack
        # (expected 2)"): engine saldo_minus mengirim konsisten_cells /
        # fluktuatif_cells sbg LIST STRING row-id ("row_{i}" — lihat
        # saldo_minus_engine "konsisten_cells.append(f\"row_{i}\")"),
        # BUKAN pasangan (iid, kolom) seperti neg_cells. Konsumsi lama
        # ``{str(i) for i, _c in cells}`` meng-unpack tiap elemen sbg
        # pasangan → exception di TIAP render minus dgn baris
        # Konsisten/Fluktuatif, MEMUTUS _render_minus SEBELUM
        # set_dataframe/set_row_colors → tabel Saldo Sistem Minus basi
        # (warna merah/amber per baris Tipe tidak pernah terpasang).
        # Normalisasi tahan-bentuk: string → apa adanya; tuple/list →
        # elemen pertama (kontrak neg_cells/resto_khusus_cells bila
        # struktur konsisten/fluktuatif kelak diselaraskan ke sana).
        def _cells_row_ids(cells) -> set:
            ids: set = set()
            for x in cells or []:
                if isinstance(x, (tuple, list)):
                    if x:
                        ids.add(str(x[0]))
                else:
                    ids.add(str(x))
            return ids

        _kons_ids = _cells_row_ids(
            (payload or {}).get("konsisten_cells"))
        _fluk_ids = _cells_row_ids(
            (payload or {}).get("fluktuatif_cells"))

        def _row_colors(rec: dict):
            iid = str(rec.get("__iid", ""))
            if iid in _kons_ids:
                return ("#991b1b", None, False)
            if iid in _fluk_ids:
                return ("#b45309", None, False)
            return (None, None, False)

        model.set_row_colors(_row_colors)
        model.set_numeric_columns(
            ["Qty Mulai Minus", "Mulai Minus", "Durasi", "Min Qty",
             "Max Qty"])
        self._tbl3.set_dataframe(
            df, narrow_hide=["Keterangan"],
            priority_cols=["Resto", "Nama Barang", "Mulai Minus"])
        self._foot3.setText((payload or {}).get("status", ""))
        self._kpi_minus.setText((payload or {}).get("kpi", ""))

    # ------------------------------------------------------------
    def _on_double_resto(self, rec: dict) -> None:
        """Popup rincian per-barang utk resto — AUDIT FIX: kolom Resto
        = values[0] (dulu values[1] = COM Deviasi → popup SELALU kosong)
        + data dari cache _pairs_df (tanpa recompute GUI thread)."""
        resto = str(rec.get("Resto", ""))
        pairs = getattr(self._eng, "_pairs_df", None)
        if not resto or pairs is None or pairs.empty:
            return
        sub = pairs[pairs["Resto"].astype(str) == resto].copy()
        if sub.empty:
            return
        sub = sub.assign(
            _abs=pd.to_numeric(sub.get("Nominal"), errors="coerce")
            .abs().fillna(0)).sort_values("_abs", ascending=False)\
            .drop(columns="_abs").reset_index(drop=True)
        h = self.ctx.shared_h.h
        # kolom display: Nama Barang (Satuan) · Kuantiti Deviasi ·
        # Nominal Sekarang · (+ Nominal Bulan Lalu bila tersedia)
        show = pd.DataFrame({
            "Nama Barang": sub["Nama Barang"].astype(str) + " (" +
            sub["Satuan"].astype(str) + ")",
            "Kuantiti Deviasi": pd.to_numeric(
                sub.get("Qty Deviasi"), errors="coerce"),
            "Nominal Deviasi Sekarang": pd.to_numeric(
                sub.get("Nominal"), errors="coerce"),
        })
        lalu = getattr(self._eng, "_lalu_df", None)
        if lalu is not None and not lalu.empty and \
                "Nominal Lalu" in lalu.columns:
            from src.business.nominal_resto_engine import (
                _norm_name_lalu,
                _norm_resto_lalu,
                _norm_sat_lalu,
            )
            key_now = {
                (r, b, s) for r, b, s in zip(
                    sub["Resto"].astype(str).map(_norm_resto_lalu),
                    sub["Nama Barang"].astype(str).map(_norm_name_lalu),
                    sub["Satuan"].astype(str).map(_norm_sat_lalu))}
            # v3.23.5 — AUDIT FIX 1-g#5: FALLBACK satuan-drift (parity
            # engine _assign_lalu_column + popup Tk): rekaman lalu yang
            # MISS kunci eksak satuan tetap menempel bila pasangan
            # SEKARANG satu-satuan & file lalu satu-satuan utk pasangan
            # itu (drift rename KG↔GR antar bulan — dulu popup Qt
            # menampilkan None/TOTAL 0 padahal kolom tabel terisi:
            # popup ≠ tabel utk resto yang sama).
            from src.business.nominal_common import lalu_fallback_keys
            _rb_n = {}
            for r, b in ((r, b) for r, b, _s in key_now):
                _rb_n[(r, b)] = _rb_n.get((r, b), 0) + 1
            key_now_rb = {rb for rb, n in _rb_n.items() if n == 1}
            _fb_ok = lalu_fallback_keys(zip(
                lalu["_resto_norm"].astype(str),
                lalu["_bahan_norm"].astype(str),
                lalu["Satuan"].astype(str).map(_norm_sat_lalu)))
            lmap = {}
            fb_map = {}
            for r, b, s, v in zip(
                    lalu["_resto_norm"].astype(str),
                    lalu["_bahan_norm"].astype(str),
                    lalu["Satuan"].astype(str).map(_norm_sat_lalu),
                    pd.to_numeric(lalu["Nominal Lalu"], errors="coerce")):
                _v = 0.0 if pd.isna(v) else float(v)
                if (r, b, s) in key_now:
                    lmap[(r, b, s)] = lmap.get((r, b, s), 0.0) + _v
                elif (r, b) in key_now_rb and (r, b) in _fb_ok:
                    fb_map.setdefault((r, b), []).append(_v)

            def _lalu_of(r, b, s):
                v = lmap.get((r, b, s))
                if v is not None:
                    return v
                vals = fb_map.get((r, b))
                return sum(vals) if vals else None

            show["Nominal Deviasi Bulan Lalu"] = [
                _lalu_of(r, b, s) for r, b, s in zip(
                    sub["Resto"].astype(str).map(_norm_resto_lalu),
                    sub["Nama Barang"].astype(str).map(_norm_name_lalu),
                    sub["Satuan"].astype(str).map(_norm_sat_lalu))]
        # baris TOTAL (parity popup Tk)
        tot = {"Nama Barang": "TOTAL"}
        for c in show.columns[1:]:
            tot[c] = pd.to_numeric(show[c], errors="coerce").sum()
        show = pd.concat(
            [show, pd.DataFrame([tot])], ignore_index=True)
        # Metadata asli disimpan tersembunyi agar drill-down tidak perlu
        # mem-parse teks tampilan "Nama Barang (Satuan)".
        show["__barang"] = (
            sub["Nama Barang"].astype(str).tolist() + [""])
        show["__satuan"] = sub["Satuan"].astype(str).tolist() + [""]
        show["__resto"] = [resto] * (len(show) - 1) + [""]
        show["__iid"] = [f"p{i}" for i in range(len(show))]

        from PySide6.QtWidgets import QDialog
        dlg = QDialog(self.window())
        dlg.setWindowTitle(f"Nominal Deviasi — {resto} (H={h})")
        dlg.resize(980, 600)
        lay = QVBoxLayout(dlg)
        t = QLabel(f"{resto} — per barang (H={h})")
        t.setStyleSheet("font-weight: 700; font-size: 14px; border: none;")
        lay.addWidget(t)
        tbl = DataTable()
        model = tbl.model_()
        model.set_row_key_column("__iid")

        def _total_row(rec: dict):
            if str(rec.get("__iid", "")) == f"p{len(show) - 1}":
                return ("#0f172a", "#e2e8f0", True)
            return (None, None, False)

        model.set_row_colors(_total_row)
        model.set_numeric_columns(
            [c for c in show.columns
             if c != "Nama Barang" and not str(c).startswith("__")])
        tbl.double_clicked.connect(self._on_double_nominal_pair)
        tbl.set_dataframe(show)
        lay.addWidget(tbl, 1)
        b = QPushButton("Tutup")
        b.clicked.connect(dlg.close)
        lay.addWidget(b)
        dlg.show()

    def _on_double_nominal_pair(self, rec: dict) -> None:
        """Buka mutasi per tanggal dan siapkan aksi Follow Up kanonis.

        Metadata __barang/__satuan/__resto berasal langsung dari pasangan
        engine, bukan hasil parsing label tampilan. Baris TOTAL tidak
        memiliki metadata sehingga tidak dapat membuka detail atau
        membuat Follow Up.

        v3.23.55 — DEEP AUDIT FIX F1 (integrasi v3.23.52↔v3.23.53):
        peta PO Menunggu ctx diteruskan — popup Detail Deviasi adalah
        SATU dialog shared di window utama (win._dev_popup), jadi
        konten pasangan harus IDENTIK dari entry point mana pun dibuka
        (drill-down Nominal vs tab Deviasi GR/PCS); tanpa ini baris info
        'Status Saat Ini ⏳ Menunggu' muncul-hilang tergantung jalur
        buka (gap integrasi PR #42 — fitur drill-down dibuat SETELAH
        peta PO Menunggu v3.23.52 tapi tak pernah meneruskannya).
        """
        data = self.data
        if data is None or data.empty or not isinstance(rec, dict):
            return
        barang = str(rec.get("__barang", "") or "").strip()
        resto = str(rec.get("__resto", "") or "").strip()
        if not barang or not resto:
            return
        satuan_raw = str(rec.get("__satuan", "") or "").strip()
        satuan_followup = (
            "" if satuan_raw.lower() in ("", "nan", "none", "<na>")
            else satuan_raw)
        satuan = (
            None if satuan_raw.lower() in ("", "-", "nan", "none", "<na>")
            else satuan_raw)

        from .deviasi_view import show_deviasi_popup_qt
        ctx = self.ctx
        h = int(ctx.shared_h.h)
        saldo_mode = str(ctx.shared_saldo_mode.mode)
        data_version = ctx.data_version
        satuan_mode = "GR" if satuan_followup.upper() == "GR" else "PCS"
        dlg = show_deviasi_popup_qt(
            self.window(), data, barang, resto,
            satuan=satuan, h=h,
            saldo_sistem_map=self.saldo_sistem_map,
            saldo_sistem_mode=saldo_mode,
            followup_label="Menyiapkan Follow Up…",
            followup_tooltip=(
                "Snapshot dihitung dengan engine Deviasi yang sama "
                "seperti tab Deviasi GR/PCS."),
            # v3.23.55 — DEEP AUDIT FIX F1: paritas konsistensi popup —
            # peta PO Menunggu diteruskan (popup shared win._dev_popup
            # harus identik dari semua entry point).
            po_menunggu_map=getattr(ctx, "po_menunggu_map", None))

        generation = dlg._followup_generation
        from .deviasi_view import (
            DeviasiEngine, build_nominal_followup_snapshot)
        from ..workers import FunctionWorker

        def build_snapshot():
            return build_nominal_followup_snapshot(
                data, barang, resto, satuan_followup,
                h=h,
                in_detail=ctx.in_detail_df,
                harga_map=ctx.harga_map,
                konversi_map=ctx.konversi_map,
                saldo_sistem_map=self.saldo_sistem_map,
                saldo_sistem_mode=saldo_mode,
                lalu_df=ctx.lalu_file_df,
                shared_pivot_cache=ctx.shared_pivot_cache,
                acr_threshold=ctx.shared_acr.pct,
                manual_ratio=ctx.shared_manual.val,
                drastis_pct=ctx.shared_drastis.pct,
                cek_ringkas=ctx.shared_cek_ringkas.on,
                resto_highlight=ctx.shared_resto_highlight.value)

        def dialog_is_current() -> bool:
            try:
                return (dlg.isVisible()
                        and dlg._followup_generation == generation)
            except RuntimeError:
                return False

        def on_snapshot(snapshot) -> None:
            if not dialog_is_current():
                return
            if (ctx.data_version != data_version
                    or ctx.append1_df is not data
                    or ctx.shared_h.h != h
                    or str(ctx.shared_saldo_mode.mode) != saldo_mode):
                dlg.set_followup_state(
                    "Data berubah — buka ulang detail",
                    tooltip="Data, Tanggal H, atau mode saldo berubah "
                            "saat snapshot dihitung.")
                return
            if not isinstance(snapshot, dict):
                dlg.set_followup_state(
                    "⚠ Pasangan tidak ditemukan",
                    tooltip="Pasangan ini tidak ditemukan pada pivot "
                            "Deviasi untuk satuan yang dipilih.")
                return

            store = ctx.followup_store
            checker = DeviasiEngine(satuan_mode, store)
            fp = checker._fp_stable(snapshot)

            def already_saved() -> bool:
                current = DeviasiEngine(satuan_mode, store)
                return (
                    store.has(fp)
                    or fp in current._legacy_fp_index()
                    or bool(current._pair_matched_keys(
                        snapshot, current._pair_key_index())))

            if already_saved():
                dlg.set_followup_state("✓ Sudah di Follow Up")
                return

            def add_to_followup() -> bool:
                # Re-check saat klik: item mungkin sudah ditambahkan dari
                # tab lain sejak snapshot popup selesai disiapkan.
                if already_saved():
                    return False
                added = bool(store.toggle(fp, snapshot))
                if added and store.last_save_error:
                    raise OSError(store.last_save_error)
                return added

            dlg.set_followup_state(
                "＋ Tambah ke Follow Up", add_to_followup, enabled=True,
                tooltip="Simpan pasangan barang–resto–satuan ke daftar "
                        "Follow Up dengan snapshot Deviasi GR/PCS.")

        def on_snapshot_error(message: str, _traceback: str) -> None:
            if dialog_is_current():
                dlg.set_followup_state(
                    "⚠ Gagal menyiapkan Follow Up",
                    tooltip=str(message))

        worker = FunctionWorker(build_snapshot, parent=self)
        self._followup_workers.append(worker)

        def cleanup_worker() -> None:
            try:
                self._followup_workers.remove(worker)
            except ValueError:
                pass

        worker.done.connect(on_snapshot)
        worker.failed.connect(on_snapshot_error)
        worker.finished.connect(cleanup_worker)
        worker.finished.connect(worker.deleteLater)
        worker.start()

    def _on_double_minus(self, rec: dict) -> None:
        data = self.data
        if data is None:
            return
        from .deviasi_view import show_deviasi_popup_qt
        s = str(rec.get("Satuan", "") or "")
        show_deviasi_popup_qt(
            self.window(), data, str(rec.get("Nama Barang", "")),
            str(rec.get("Resto", "")),
            satuan=None if s in ("", "-", "nan", "None") else s,
            h=self.ctx.shared_h.h,
            saldo_sistem_map=self.saldo_sistem_map,
            saldo_sistem_mode=self.ctx.shared_saldo_mode.mode,
            # v3.23.55 — DEEP AUDIT FIX F1: paritas konsistensi popup —
            # peta PO Menunggu diteruskan (popup shared win._dev_popup
            # harus identik dari semua entry point; lihat
            # _on_double_nominal_pair).
            po_menunggu_map=getattr(self.ctx, "po_menunggu_map", None))

    def _autofit(self, tbl: DataTable) -> None:
        # v3.23.7 — FIX BUG LATEN: _fit_cache dihapus audit v3.23.5
        # tapi .clear() tersisa → '↔ Auto-Fit' AttributeError.
        tbl._pending_fit = True
        tbl._auto_columns()


def _is_num(v) -> bool:
    try:
        float(v)
        return True
    except (TypeError, ValueError):
        return False
