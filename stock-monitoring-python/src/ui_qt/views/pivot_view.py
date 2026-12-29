"""views/pivot_view.py — tab 🧮 Pivot Table (PySide6, freeze pane).

Compute = Tk-shared ``_compute_payload`` (parity penuh formula pivot).
Render: freeze kolom Nama Barang (QTableView ganda tersinkron — scroll
vertikal & seleksi sinkron, baris seragam 26px di kedua pane) + heatmap
growth (heat_cells engine) + minus merah per sel (red_cells engine) +
warna metrik pastel + mode Per Resto / Per Tanggal.

v3.21.1 AUDIT FIX (deep audit migrasi):
- Engine _PivotEngine LENGKAP: METRICS/_compute_row_tags/_metric_tag/
  _growth_heat_tag/_cell_tags + _compute_com/_compute_growth dibungkus
  staticmethod (dulu AttributeError + self bocor ke argumen pertama).
- State keys tgl_start/tgl_end (dulu tgl_from/tgl_to → KeyError).
- Render dari payload['items'] 3-tuple Tk + rows_data export.
- Kolom __iid disembunyikan; sort per-pane DIMATIKAN (duality desync);
  header '25•' via tgl_label; kategori virtual + default Deviasi
  (COM + Packaging); _pending queue; EmptyState + CTA; validasi &
  swap kronologis rentang tanggal + Enter; export async.
"""
from __future__ import annotations

import logging

import pandas as pd
from PySide6.QtCore import QItemSelectionModel
from PySide6.QtCore import Qt as _Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from src.business.export_sheets import tgl_label
from src.business.pivot_engine import (
    PivotEngineMixin as TkPivot,  # v3.23.0 — engine murni (DECOUPLING P1)
)
from src.pipeline.helpers import (
    KATEGORI_BLANK_LABEL,
    KATEGORI_DEFAULT_LABEL,
    kategori_match_mask,
)

from ..theme import NEG_FG
from ..widgets import (
    Card,
    DataTable,
    EmptyState,
    FlowLayout,
    TableFullscreenHost,
    icon_header,
    info_box,
    make_column_menu_button,
    make_find_button,
    make_fullscreen_button,
    warn_box,
)

_LOG = logging.getLogger("stock_monitoring.ui_qt.pivot")

# Warna label metrik (fg utk baris metric; parent barang = bold+abu).
_METRIC_FG = {"3.DEVIASI": "#b45309", "7.Selisih IN": "#b45309",
              "10.% Growth Deviasi": "#7c3aed", "5.BARANG MASUK": "#059669",
              "4.IN": "#0f766e", "6.PEMAKAIAN (COM)": "#92400e"}


def _tgl_chrono_key(v):
    """Kunci urut kronologis — negatif = bulan lalu (parity _chrono Tk)."""
    try:
        iv = int(float(str(v).replace(",", ".")))
        return (0, -iv) if iv < 0 else (1, iv)
    except (TypeError, ValueError):
        return (2, str(v))


def _parse_tgl(text, fallback):
    try:
        v = int(str(text).strip())
    except (TypeError, ValueError):
        return None
    if not (-31 <= v <= 31):
        return None
    return v


class _PivotEngine:
    """Duck-typed self utk TkPivot._compute_payload — atribut LENGKAP.

    Semua method/atribut yang dibaca body _compute_payload WAJIB ada:
    data, METRICS, _compute_row_tags (butuh _cell_tags), _metric_tag,
    _growth_heat_tag, _cell_tags, _compute_com, _compute_growth,
    _format_num, _format_pct (audit: 6 atribut hilang → tab mati).
    """

    _compute_payload = TkPivot._compute_payload
    _compute_row_tags = TkPivot._compute_row_tags
    # staticmethod WAJIB dibungkus ulang — tanpa ini fungsi plain
    # ter-bind sbg method (self bocor ke argumen pertama → TypeError).
    _metric_tag = staticmethod(TkPivot._metric_tag)
    _growth_heat_tag = staticmethod(TkPivot._growth_heat_tag)
    _compute_growth = staticmethod(TkPivot._compute_growth)
    # v3.23.21 — basis statistik (mean/median |Dev|)
    _compute_growth_vs_baseline = staticmethod(
        TkPivot._compute_growth_vs_baseline)
    _compute_com = staticmethod(TkPivot._compute_com)
    _format_num = staticmethod(TkPivot._format_num)
    _format_pct = staticmethod(TkPivot._format_pct)

    METRICS = TkPivot.METRICS
    GROWTH_HEAT_BG = TkPivot.GROWTH_HEAT_BG
    METRIC_BG = TkPivot.METRIC_BG

    def __init__(self) -> None:
        self.data: pd.DataFrame | None = None
        # Qt selalu mendukung warna per sel (Role) — jalur tag Tk 8 off.
        self._cell_tags = True


class PivotViewQt(QWidget):

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.engine = _PivotEngine()
        self._mode = "resto"
        self._hide_empty = True
        self._dirty = False
        # v3.23.38 — LAZY TABS: dataset baru MENUNDA sampai tab pertama
        # kali dibuka (on_shown) bila view tersembunyi (master-prompt
        # audit §3 — tab belum dibuka tak melakukan komputasi berat).
        self._pending_load = False
        self._busy = False
        self._pending = False
        self._payload: dict | None = None
        self._worker = None

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        # --- filter card -------------------------------------------
        fc = Card()
        fl = fc._lay
        fl.addWidget(icon_header("Filter Pivot", "funnel"))
        # v3.23.6 — AUDIT UI: baris filter me-wrap saat sempit (dulu
        # 1-line → combo menimpa field tanggal di layar laptop).
        row = FlowLayout(spacing=6)
        row.addWidget(QLabel("MODE"))
        self._cb_mode = QComboBox()
        self._cb_mode.addItem("Resto", "resto")
        self._cb_mode.addItem("Tanggal", "tanggal")
        self._cb_mode.currentIndexChanged.connect(self._on_mode)
        row.addWidget(self._cb_mode)
        self._lbl_resto = QLabel("RESTO")
        row.addWidget(self._lbl_resto)
        self._cb_resto = QComboBox()
        self._cb_resto.setMinimumWidth(120)
        self._cb_resto.currentIndexChanged.connect(self._refresh)
        row.addWidget(self._cb_resto)
        row.addWidget(QLabel("SOURCE KIRIMAN"))
        self._cb_source = QComboBox()
        self._cb_source.setMinimumWidth(110)
        self._cb_source.currentIndexChanged.connect(self._refresh)
        row.addWidget(self._cb_source)
        row.addWidget(QLabel("KATEGORI"))
        self._cb_kategori = QComboBox()
        self._cb_kategori.setMinimumWidth(170)
        self._cb_kategori.currentIndexChanged.connect(self._refresh)
        row.addWidget(self._cb_kategori)
        # v3.23.21 — BASIS GROWTH baris 10.% Growth Deviasi (user:
        # "saat ini growth deviasi hanya membandingkan hari kemarin
        # sekarang bisa gak dibandingkan dengan rata rata atau median
        # absolute dari data deviasi nya? supaya aku bisa tau growth
        # harian nya punya trend naik atau turun"): vs Hari Kemarin
        # / vs Rata-rata |Dev| / vs Median |Dev|
        # v3.23.23 — + "vs Tgl 1" (user: "grwot deviasi hitun dari tgl
        # 1") & jadi DEFAULT UI: tiap tanggal dibandingkan |Dev| tgl 1
        # bulannya (kolom pertama = 0,0% — tak lagi kosong).
        self._lbl_growth = QLabel("GROWTH")
        row.addWidget(self._lbl_growth)
        self._cb_growth = QComboBox()
        self._cb_growth.addItem("vs Hari Kemarin", "kemarin")
        self._cb_growth.addItem("vs Tgl 1 (Bulan)", "tgl1")
        self._cb_growth.addItem("vs Rata-rata |Dev|", "mean")
        self._cb_growth.addItem("vs Median |Dev|", "median")
        # v3.23.23 — default combo = 'tgl1' (permintaan user); index 1.
        self._cb_growth.setCurrentIndex(1)
        self._cb_growth.setToolTip(
            "Pembanding baris 10.% Growth Deviasi (mode Tanggal):\n"
            "• vs Hari Kemarin — rumus lama: (|Dev(t)|−|Dev(t−1)|) ÷ "
            "|Dev(t−1)|\n"
            "• vs Tgl 1 (Bulan) — (|Dev(t)|−|Dev(tgl 1)|) ÷ "
            "|Dev(tgl 1)|; tanda + = deviasi MEMBESAR sejak awal "
            "bulan (kolom tgl 1 = 0%)\n"
            "• vs Rata-rata |Dev| — (|Dev(t)|−MEAN|Dev|) ÷ MEAN|Dev|; "
            "tanda + = hari itu di atas tipikal → rentang positif "
            "berurutan = trend naik\n"
            "• vs Median |Dev| — sama dgn pembanding MEDIAN (tahan "
            "outlier)\n"
            "Baseline tgl 1 / mean / median dihitung dari matrix penuh "
            "(kolom pertama tetap terhitung).")
        self._cb_growth.currentIndexChanged.connect(self._refresh)
        row.addWidget(self._cb_growth)
        row.addWidget(QLabel("TANGGAL"))
        self._ed_from = QLineEdit("-25")
        self._ed_from.setFixedWidth(48)
        self._ed_from.returnPressed.connect(self._refresh)
        row.addWidget(self._ed_from)
        row.addWidget(QLabel("…"))
        self._ed_to = QLineEdit("31")
        self._ed_to.setFixedWidth(48)
        self._ed_to.returnPressed.connect(self._refresh)
        row.addWidget(self._ed_to)
        btn_apply = QPushButton("Terapkan")
        btn_apply.clicked.connect(self._refresh)
        row.addWidget(btn_apply)
        self._chk_empty = QCheckBox("Sembunyikan baris kosong")
        self._chk_empty.setChecked(True)
        self._chk_empty.stateChanged.connect(self._refresh)
        row.addWidget(self._chk_empty)
        row.addStretch(1)
        btn_reset = QPushButton("✕ Reset Filter")
        btn_reset.clicked.connect(self._reset)
        row.addWidget(btn_reset)
        fl.addLayout(row)
        self._legend = QLabel(
            "• = tanggal bulan lalu (input rentang: −25…−31) · "
            "dobel-klik baris = detail source data · GROWTH: pembanding "
            "baris 10.% Growth Deviasi — tgl 1 (default) / hari kemarin / "
            "rata-rata |Dev| / median |Dev|")
        self._legend.setObjectName("hint")
        fl.addWidget(self._legend)
        root.addWidget(fc)

        # --- tabel (freeze pane) ------------------------------------
        # v3.23.7 — tabel dibuat DULU (tombol ◱ Kolom/Auto-Fit di
        # toolbar bawah meng-referensi objek tabel).
        self._tbl_name = DataTable()
        self._tbl_main = DataTable()
        tc = Card()
        tl = tc._lay
        tb = QHBoxLayout()
        self._lbl = QLabel("Pivot Table")
        self._lbl.setObjectName("cardTitle")
        tb.addWidget(self._lbl)
        tb.addStretch(1)
        # v3.23.7 — task §3: menu kolom utk matriks pivot (mode Tanggal
        # dgn banyak kolom tanggal — user dapat menyembunyikan kolom
        # sekunder; default TETAP semua tampil, tanpa kolom bisnis
        # dibuang). Indikator lokal task §5 saat compute pivot jalan.
        self._btn_cols = make_column_menu_button(self._tbl_main)
        self._btn_fit = QPushButton("↔ Auto-Fit")
        self._btn_fit.setToolTip(
            "Hitung ulang lebar kolom kedua pane agar pas viewport")
        self._btn_fit.clicked.connect(self._auto_fit)
        self._prog = QProgressBar()
        self._prog.setRange(0, 0)
        self._prog.setTextVisible(False)
        self._prog.setFixedWidth(90)
        self._prog.hide()
        self._lbl_busy = QLabel("Menghitung pivot…")
        self._lbl_busy.setObjectName("muted")
        self._lbl_busy.hide()
        self._btn_export = QPushButton("💾 Export Excel")
        self._btn_export.clicked.connect(self._on_export)
        tb.addWidget(self._btn_cols)
        tb.addWidget(self._btn_fit)
        # v3.23.25 — tombol cari (konsistensi SEMUA tab): pencarian
        # GABUNGAN dua pane freeze (nama barang/metrik + matriks nilai)
        # lewat open_table_find(list). Pivot sengaja TANPA tombol urut:
        # sorting satu pane memutus korespondensi baris nama↔nilai
        # (kontrak lama utuh — dan klik header kini NETRAL juga di sini).
        tb.addWidget(make_find_button(
            lambda: [self._tbl_name, self._tbl_main]))
        # v3.23.45 — AUDIT UX DEEP FIX P5: layar penuh PIVOT memasang
        # SPLITTER (kedua pane freeze BERSAMA dalam SATU jendela —
        # master-prompt §6B: JANGAN pisah dua panel; hubungan freeze-
        # pane, sinkronisasi scroll vertikal, & sinkronisasi seleksi
        # (P2) berjalan utuh karena objek pane tak pernah dibuat ulang;
        # handle splitter tetap bisa digeser di dalam jendela).
        self._fs_host = TableFullscreenHost(
            self, lambda: self._split, lambda: "Pivot Table")
        tb.addWidget(make_fullscreen_button(self._fs_host))
        tb.addWidget(self._prog)
        tb.addWidget(self._lbl_busy)
        tb.addWidget(self._btn_export)
        tl.addLayout(tb)
        # Freeze: view kiri (Nama Barang + metric) + view kanan (matriks)
        self._split = QSplitter(_Qt.Orientation.Horizontal)
        # Sort per-pane DIMATIKAN — sorting satu pane memutus korespondensi
        # baris nama↔nilai (audit FIX; Tk pivot memang tanpa sort kolom).
        for t in (self._tbl_name, self._tbl_main):
            t.setSortingEnabled(False)
        self._tbl_name.setMinimumWidth(240)
        self._tbl_name.setMaximumWidth(480)
        self._split.addWidget(self._tbl_name)
        self._split.addWidget(self._tbl_main)
        self._split.setStretchFactor(1, 1)
        self._split.setSizes([360, 900])
        tl.addWidget(self._split, 1)
        self._footer = QLabel("Belum ada data.")
        self._footer.setObjectName("hint")
        self._footer.setWordWrap(True)
        tl.addWidget(self._footer)
        root.addWidget(tc, 1)
        self._table_card = tc
        # sinkron scroll vertikal + seleksi kedua view (freeze pane)
        self._sync_lock = False
        self._tbl_name.verticalScrollBar().valueChanged.connect(
            lambda v: self._sync_v(self._tbl_main, v))
        self._tbl_main.verticalScrollBar().valueChanged.connect(
            lambda v: self._sync_v(self._tbl_name, v))
        # v3.23.45 — AUDIT UX DEEP FIX P2: SINKRONISASI BARIS AKTIF
        # DUA ARAH (klik/keyboard satu pane → pane pasangan ikut
        # disorot; dua panel terasa SATU tabel). Identitas = __iid
        # (row_key — STABEL lintas re-render, bukan nomor indeks);
        # guard reentrancy mencegah loop sinyal balik; current index
        # pasangan dipasang dgn NoUpdate → seleksi SALIN per-sel &
        # semantik copy TIDAK tersentuh, tanpa scroll otomatis.
        # (Sinkronisasi scroll vertikal di atas TIDAK berubah.)
        self._sel_lock = False
        self._rows_by_iid: dict[str, int] = {}
        self._tbl_name.selectionModel().currentChanged.connect(
            self._on_pane_current)
        self._tbl_main.selectionModel().currentChanged.connect(
            self._on_pane_current)
        self._tbl_name.double_clicked.connect(self._on_double)
        self._tbl_main.double_clicked.connect(self._on_double)
        self._empty = EmptyState(
            "Belum ada data Pivot",
            "Jalankan pipeline di tab 🚀 Proses. Pivot akan menghitung "
            "matriks barang × resto/tanggal untuk 11 metrik.",
            cta_text="🚀 Jalankan Pipeline",
            cta_cb=lambda: self._go_proses())
        self._empty.hide()
        root.addWidget(self._empty, 1)
        ctx.data_ready.connect(self._on_data_ready)

    # ------------------------------------------------------------
    def _go_proses(self) -> None:
        cb = getattr(self.ctx, "go_to_tab", None)
        if callable(cb):
            cb("proses")

    def _sync_v(self, target: DataTable, value: int) -> None:
        if self._sync_lock:
            return
        self._sync_lock = True
        try:
            target.verticalScrollBar().setValue(value)
        finally:
            self._sync_lock = False

    # ------------------------------------------------------------
    # v3.23.45 — AUDIT UX DEEP FIX P2: sinkronisasi baris aktif
    # ------------------------------------------------------------
    def _on_pane_current(self, cur, _prev) -> None:
        """currentChanged SALAH SATU pane → tandai baris pasangan di
        pane SATU-NYA (guard reentrancy: setelan programatik kita di
        bawah ikut memicu currentChanged pane pasangan — diblokir
        _sel_lock, TANPA ping-pong / scroll berulang / fokus melompat).

        Jalur pemicu: klik mouse (mousePressEvent → Qt set current),
        navigasi keyboard (panah/PageUp-Down), fokus pencarian popup
        (setCurrentIndex), dan selectRow programatik. """
        if self._sel_lock:
            return
        src = self._tbl_name if self.sender() is \
            self._tbl_name.selectionModel() else self._tbl_main
        dst = self._tbl_main if src is self._tbl_name else self._tbl_name
        row = cur.row() if cur.isValid() else -1
        if row < 0:
            return
        partner = self._pane_partner_row(src, dst, row)
        if partner is None or partner < 0:
            return
        self._sel_lock = True
        try:
            sm = dst.selectionModel()
            if sm is None:
                return
            # Tint baris aktif di pane pasangan: setelan currentIndex
            # memicu _on_current_row_changed → set_active_row → warna
            # ACTIVE_ROW_BG — tapi DataTable MENGGATE tint pada
            # _active_touched (interaksi user); interaksi user di pane
            # SEBELAH adalah interaksi user yang sah (proxy).
            dst._active_touched = True
            col = dst.currentIndex().column()
            n_cols = dst.model_().columnCount()
            if not (0 <= col < n_cols):
                col = 0
            # NoUpdate: HANYA memindah current (baris aktif) —
            # seleksi per-sel & semantik copy pane pasangan dijaga.
            sm.setCurrentIndex(dst.model_().index(partner, col),
                                QItemSelectionModel.SelectionFlag.NoUpdate)
        finally:
            self._sel_lock = False

    def _pane_partner_row(self, src: DataTable, dst: DataTable,
                          row: int) -> int | None:
        """Display row PASANGAN di ``dst`` utk baris ``row`` di ``src``.

        Identitas STABEL = __iid (row_key kedua model — dipasang di
        _render), BUKAN nomor indeks (master-prompt §3B: jangan hanya
        andalkan indeks bila urutan bisa berubah; sort per-pane
        memang dimatikan di pivot, map ini tetap jalur KOREKTNES):
        peta iid→row dibangun di _render dan DIVALIDASI ulang thd
        row_key model tujuan (data basi → None, TIDAK menebak indeks).
        Panel pivot selalu 1:1 (render satu payload, tanpa separator)
        sehingga fallback indeks-identik aman hanya bila iid tak ada
        (kolom row_key belum dipasang)."""
        try:
            m_src = src.model_()
            m_dst = dst.model_()
        except RuntimeError:
            return None
        if row >= m_dst.rowCount() and row >= m_src.rowCount():
            return None
        try:
            iid = m_src.row_key(row)
        except Exception:
            iid = None
        if iid is not None:
            pr = self._rows_by_iid.get(str(iid))
            if pr is not None and 0 <= pr < m_dst.rowCount() \
                    and m_dst.row_key(pr) == iid:
                return pr
            return None          # identitas tak ditemukan — JANGAN tebak
        # tanpa identitas row_key (render belum jalan): urutan 1:1
        return row if 0 <= row < m_dst.rowCount() else None

    def _busy_on(self) -> None:
        """v3.23.7 — indikator lokal compute pivot (task §5)."""
        self._prog.show()
        self._lbl_busy.show()

    def _busy_off(self) -> None:
        """v3.23.7 — matikan indikator lokal di semua jalur akhir."""
        self._prog.hide()
        self._lbl_busy.hide()

    def _auto_fit(self) -> None:
        """v3.23.7 — refit kedua pane (tombol ↔ Auto-Fit)."""
        for t in (self._tbl_name, self._tbl_main):
            t._pending_fit = True
            t._auto_columns()

    def on_shown(self) -> None:
        # v3.23.38 — LAZY TABS: tuntaskan muat tertunda DULU (dataset
        # baru datang saat tab tersembunyi). Body membaca ulang ctx →
        # selalu dataset TERBARU (bukan snapshot saat ditandai).
        # v3.23.38b — on_shown = klaim "tab dibuka": pending dimuat LANGSUNG (force), tanpa re-check should_load_now (re-check membuat defer tak berujung bila dipanggil programatik — parity test memanggil on_shown langsung).
        if getattr(self, "_pending_load", False):
            self._pending_load = False
            self._on_data_ready_now(force=True)
            return
        if self._dirty:
            self._dirty = False
            self._refresh()

    def load_data(self, data: pd.DataFrame) -> None:
        self.engine.data = data
        # invalidasi job in-flight (gen naik → done() hasil lama dibuang)
        self._gen = getattr(self, "_gen", 0) + 1
        if data is None or data.empty:
            # data kosong → tabel KOSONG + empty state jujur (audit:
            # dulu matriks dataset LAMA tertinggal di layar).
            self._payload = None
            self._tbl_name.model_().set_dataframe(pd.DataFrame())
            self._tbl_main.model_().set_dataframe(pd.DataFrame())
            self._populate_filters()
            self._table_card_visible(False)
            self._footer.setText(
                "0 baris terbaca dari pipeline (cek folder data / RootPath "
                "di tab Config).")
            return
        self._table_card_visible(True)
        self._populate_filters()
        self._refresh()

    def _table_card_visible(self, on: bool) -> None:
        # kartu tabel & empty state swap (pola deviasi _show_empty)
        self._table_card.setVisible(on)
        self._empty.setVisible(not on)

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
        # dataset yang SUDAH dimuat view ini (objek identik) TIDAK dimuat
        # ulang — menutup race double-compute closure kembar antrean
        # defer (data_ready run berikutnya saat antrean belum kosong:
        # closure lama + baru sama-sama memuat dataset TERBARU → compute
        # 2× + reset ⧩ user). Run baru selalu membuat DataFrame baru →
        # identitas objek = penanda dataset baru yang andal.
        if self.ctx.append1_df is not None and (
                self.engine.data is None
                or self.engine.data is not self.ctx.append1_df):
            # v3.23.38 — LAZY TABS: view tersembunyi (tab belum dibuka)
            # TIDAK compute sekarang — tandai _pending_load; on_shown
            # (tab pertama dibuka) memuat dgn dataset TERBARU. Tab yang
            # terlihat/tab-aktif tetap eager (auto-switch pivot pasca
            # pipeline memuatkannya seketika — waktu-first-result sama).
            from .common import should_load_now
            if force or should_load_now(self):
                self.load_data(self.ctx.append1_df)
            else:
                self._pending_load = True
                self._dirty = False   # superseded oleh muat penuh

    def on_kategori_manual_changed(self) -> None:
        """Kategori manual berubah (tab ⚙️ Config instant-apply) —
        parity Tk pivot_view: segarkan dropdown kategori (nilai baru
        bisa masuk) + re-render (kolom KATEGORI ter-filter ⧩ basi).

        v3.23.46 — AUDIT DEEP FIX: worker compute in-flight dibatalkan
        saat kategori manual berubah (parity deviasi_view.py:997-1035) —
        hasil pra-mutasi tak boleh dirender; _pending di-flush done()/
        on_fail() → refresh penuh dgn data termutakhir."""
        if self.engine.data is None or self.engine.data.empty:
            return
        self._populate_filters()
        if self._busy:
            # v3.23.46 — AUDIT DEEP FIX (parity deviasi/nominal/radar):
            # worker compute in-flight dibatalkan saat kategori manual
            # berubah — compute-nya berbasis data PRA-mutasi (dan engine
            # membaca KATEGORI di thread worker saat apply_live
            # menulisnya in-place → hasil campur); hasilnya TIDAK boleh
            # dirender. _pending di-flush done()/on_fail() → refresh
            # penuh dgn data termutakhir.
            self._gen = getattr(self, "_gen", 0) + 1   # buang worker basi
            self._pending = True
            return
        if self.isVisible():
            self._refresh()
        else:
            self._dirty = True

    def _populate_filters(self) -> None:
        df = self.engine.data
        # v3.23.37 — PERF (zero-logic): nilai combo dari UNIQUE-FIRST —
        # profil Qt 300k: set-comprehension {str(x) for x in df[col]
        # .dropna()} men-stringify SELURUH baris (273k × 2 kolom × 2
        # str() per baris); hasil himpunan hanya bergantung nilai UNIK
        # → pd.unique (satu pass hash C-level) lalu stringify ±puluhan
        # nilai. Hasil set IDENTIK.
        for cb, col in ((self._cb_resto, "NAMA RESTO"),
                        (self._cb_source, "SOURCE KIRIMAN")):
            cb.blockSignals(True)
            # v3.23.46 — AUDIT DEEP FIX (parity Tk 48-d: "seleksi valid
            # TIDAK dilepas saat reload"): repopulate (re-run pipeline /
            # kategori manual berubah / load ulang) dulu me-reset combo
            # ke "(All)" walau nilai terpilih MASIH ada di data — filter
            # user dibuang senyap + re-render kehilangan filter. Simpan
            # seleksi & pulangkan bila masih valid; nilai hilang → jatuh
            # ke "(All)" index 0.
            cur = cb.currentData()
            cb.clear()
            cb.addItem("(All)", None)
            if df is not None and col in df.columns:
                for v in sorted({str(x) for x in df[col].dropna().unique()
                                 if str(x).strip()}):
                    cb.addItem(v, v)
            if cur is not None:
                i = cb.findData(cur)
                if i >= 0:
                    cb.setCurrentIndex(i)
            cb.blockSignals(False)
        # KATEGORI — entri virtual gabungan HANYA bila data memuat nilai
        # rekap (kategori_has_default_values — tanpa gating, entry
        # default memfilter 0 baris di data tanpa kategori rekap);
        # default = gabungan → fallback 'Deviasi' → Semua (Tk v3.9.36/49).
        from src.pipeline.helpers import kategori_has_default_values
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
            # v3.23.37 — PERF (zero-logic): unique-first (pola loop
            # RESTO/SOURCE di atas) — hasil set IDENTIK.
            for v in sorted({str(x) for x in df["KATEGORI"].dropna()
                             .unique()
                             if str(x).strip()
                             and str(x) != KATEGORI_DEFAULT_LABEL}):
                cbv = self._cb_kategori.findData(v)
                if cbv < 0:
                    self._cb_kategori.addItem(v, v)
        self._cb_kategori.addItem(KATEGORI_BLANK_LABEL, KATEGORI_BLANK_LABEL)
        i_def = self._cb_kategori.findData(KATEGORI_DEFAULT_LABEL)
        i_dev = -1
        for i in range(self._cb_kategori.count()):
            if str(self._cb_kategori.itemText(i)).strip().lower() \
                    == "deviasi":
                i_dev = i
                break
        sel = i_def if i_def >= 0 else (max(i_dev, 0))
        self._cb_kategori.setCurrentIndex(sel)
        self._cb_kategori.blockSignals(False)

    def _on_mode(self, *_a) -> None:
        self._mode = self._cb_mode.currentData()
        # parity _apply_mode_ui Tk: filter RESTO hanya relevan di mode
        # Tanggal (engine mengabaikannya di mode resto).
        is_tanggal = self._mode == "tanggal"
        self._lbl_resto.setVisible(is_tanggal)
        self._cb_resto.setVisible(is_tanggal)
        # v3.23.21 — filter GROWTH hanya relevan di mode Tanggal (baris
        # 10.% Growth Deviasi hanya ada di mode itu — METRICS resto
        # membuangnya; pola visibility RESTO).
        self._lbl_growth.setVisible(is_tanggal)
        self._cb_growth.setVisible(is_tanggal)
        self._refresh()

    def _reset(self) -> None:
        self._ed_from.setText("-25")
        self._ed_to.setText("31")
        # v3.23.62 — FIX B.3 (refresh ganda): checkbox 'Sembunyikan
        # baris kosong' terhubung LANGSUNG ke _refresh (stateChanged).
        # Dulu setChecked(True) TANPA blockSignals saat sebelumnya OFF
        # memicu refresh PERTAMA dgn state setengah-reset (worker mulai
        # compute), lalu _refresh() di akhir reset jalan LAGI (busy →
        # antre _pending → flush pasca done → komputasi + render
        # duplikat + flicker). Pola blockSignals-nya sama dgn deviasi
        # _reset_filter tombol ★ Resto Highlight (v3.23.26): SATU
        # _refresh() di akhir menjalankan semuanya sekali.
        self._chk_empty.blockSignals(True)
        self._chk_empty.setChecked(True)
        self._chk_empty.blockSignals(False)
        # v3.23.21 — basis growth kembali ke default (tanpa memicu
        # refresh ganda — _refresh() di bawah yang berjalan);
        # v3.23.23 — default combo kini 'tgl1' (index 1 — user).
        self._cb_growth.blockSignals(True)
        self._cb_growth.setCurrentIndex(1)
        self._cb_growth.blockSignals(False)
        self._populate_filters()
        # v3.23.62 — FIX B.2: _populate_filters sengaja MEMPERTAHANKAN
        # seleksi Resto/Source yang masih valid (kontrak reload
        # v3.23.46 "seleksi valid TIDAK dilepas saat reload" — itu
        # perilaku YANG BENAR utk re-run pipeline / kategori manual,
        # BUKAN utk tombol ✕ Reset Filter). Reset kini melepas keduanya
        # EKSPLISIT kembali ke '(All)' (index 0). blockSignals wajib:
        # kedua combo terhubung langsung ke _refresh
        # (currentIndexChanged) — tanpa blok, perubahan index memicu
        # refresh tambahan di tengah proses reset.
        # (KATEGORI sudah dikembalikan ke default kontrak aplikasi oleh
        # _populate_filters — gabungan → 'Deviasi' → Semua; MODE tampilan
        # Resto/Tanggal sengaja TIDAK disentuh: preferensi tampilan,
        # bukan filter data.)
        for _cb in (self._cb_resto, self._cb_source):
            _cb.blockSignals(True)
            _cb.setCurrentIndex(0)
            _cb.blockSignals(False)
        self._refresh()

    # ------------------------------------------------------------
    def _validated_range(self) -> tuple[int, int] | None:
        """Parse + validasi + swap kronologis (parity _filter_state Tk)."""
        t1 = _parse_tgl(self._ed_from.text(), None)
        t2 = _parse_tgl(self._ed_to.text(), None)
        if t1 is None or t2 is None:
            warn_box(self, "Tanggal",
                     "Rentang tanggal harus angka bulat −31…31 "
                     "(bulan lalu ditulis negatif, mis. −25).")
            return None
        if _tgl_chrono_key(t1) > _tgl_chrono_key(t2):
            t1, t2 = t2, t1      # swap kronologis (parity FIX M-7)
            self._ed_from.setText(str(t1))
            self._ed_to.setText(str(t2))
        return t1, t2

    def _refresh(self) -> None:
        eng = self.engine
        if eng.data is None or eng.data.empty:
            self._footer.setText("Belum ada data.")
            return
        rng = self._validated_range()
        if rng is None:
            return
        if self._busy:
            self._pending = True   # antre — jangan drop (audit FIX)
            return
        self._busy = True
        self._busy_on()
        self._gen = getattr(self, "_gen", 0) + 1
        gen = self._gen
        t1, t2 = rng
        st = {
            "mode": self._mode,
            "resto": self._cb_resto.currentData() or "(All)",
            "source": self._cb_source.currentData() or "(All)",
            "kategori": (self._cb_kategori.currentData()
                         or "(All)"),
            "tgl_start": t1,
            "tgl_end": t2,
            "hide_empty": self._chk_empty.isChecked(),
            "name_selected": None,
            # v3.23.21 — basis pembanding growth (combo GROWTH mode
            # Tanggal; v3.23.23 — default combo 'tgl1', default engine
            # key-absen tetap 'kemarin' — jalur Tk lama tak tersentuh).
            "growth_basis": (self._cb_growth.currentData()
                             or "kemarin"),
        }

        def work():
            return eng._compute_payload(st)

        def done(payload):
            # AUDIT FIX (race): job ini superseded (data baru / load
            # kosong) → buang hasil basi, jangan render ulang dataset lama
            if gen != getattr(self, "_gen", 0):
                # v3.23.5 — AUDIT FIX 2-a#3 (P1): hasil basi dibuang
                # TAPI antrean pending di-FLUSH (worker baru utk data/
                # state TERBARU — dulu antrean ikut dibuang → tabel
                # menampilkan dataset LAMA/kosong sampai trigger
                # berikutnya).
                self._busy = False
                self._busy_off()
                if self._pending:
                    self._pending = False
                    self._refresh()
                return
            self._busy = False
            self._busy_off()
            self._payload = payload
            self._render(payload)
            if self._pending:
                self._pending = False
                self._refresh()

        def on_fail(msg, _tb):
            # v3.23.5 — AUDIT FIX 2-a#3: kegagalan worker TIDAK membatalkan
            # antrean request terbaru (dulu _pending dibuang — request
            # data baru tak pernah jalan setelah error worker lama).
            self._busy = False
            self._busy_off()
            _LOG.error("compute pivot gagal: %s", msg, exc_info=True)
            self._footer.setText(f"⚠ Gagal menghitung pivot: {msg}")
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
    def _render(self, payload: dict) -> None:
        items = payload.get("items", [])
        columns = [str(c) for c in payload.get("columns", [])]
        if not items:
            # v3.23.11 — AUDIT UI (P2): jalur tabel penuh (fit header utk
            # tabel kosong; parity argumen render normal — freeze-pane
            # force_no_wrap tetap konsisten utk sync scroll 26px)
            self._rows_by_iid = {}   # v3.23.45 — identitas baris basi
            self._tbl_name.set_dataframe(
                pd.DataFrame(columns=["Nama Barang"]),
                visible_cols=["Nama Barang"], force_no_wrap=True,
                width_caps={"Nama Barang": 420})
            self._tbl_main.set_dataframe(
                pd.DataFrame(columns=columns), visible_cols=columns,
                force_no_wrap=True)
            self._footer.setText(payload.get("status", "Tidak ada data."))
            return
        # items Tk = [(parent_iid, iid, {text, values, tags, open})]:
        # parent = baris barang; child = baris metric (text = nama metrik,
        # values = sel terformat per kolom) — AUDIT FIX (dulu salah baca
        # sbg 5-tuple rows_data → IndexError).
        names: list[str] = []
        iids: list[str] = []
        metric_of: dict[str, str] = {}      # iid → metric ("" utk parent)
        barang_of: dict[str, str] = {}      # iid → nama barang parent
        main_rows: list[dict] = []
        cur_barang = ""
        for parent_iid, iid, info in items:
            text = str(info.get("text", ""))
            values = info.get("values", [])
            is_parent = not bool(parent_iid)
            if is_parent:
                cur_barang = text
                metric = ""
            else:
                metric = text
            names.append(text)
            iids.append(str(iid))
            metric_of[str(iid)] = metric
            barang_of[str(iid)] = cur_barang
            row = {"__iid": str(iid)}
            for j, col in enumerate(columns):
                v = values[j] if j < len(values) else ""
                row[col] = v
            main_rows.append(row)

        df_name = pd.DataFrame({"Nama Barang": names})
        df_name["__iid"] = iids
        df_main = pd.DataFrame(main_rows, columns=["__iid"] + columns)
        # v3.23.45 — AUDIT UX DEEP FIX P2: peta identitas STABEL
        # iid → display row utk sinkronisasi baris aktif dua pane
        # (di-refresh TIAP render — filter/re-render tak menyisakan
        # peta basi; kedua pane 1:1 baris, tanpa separator di pivot).
        self._rows_by_iid = {str(iid): r for r, iid in enumerate(iids)}
        # peta utk double-click (resolve parent/jenis) — audit FIX
        self._barang_of = barang_of
        self._metric_of = metric_of

        mn = self._tbl_name.model_()
        mm = self._tbl_main.model_()
        mn.set_row_key_column("__iid")
        mm.set_row_key_column("__iid")

        # --- highlight per sel: minus merah + heatmap growth ----------
        hl_map: dict[tuple[str, str], tuple] = {}

        def _merge(iid, col, bg=None, fg=None, bold=None):
            old = hl_map.get((iid, col)) or (None, None, False)
            hl_map[(iid, col)] = (bg or old[0], fg or old[1],
                                  bool(bold or old[2]))

        for iid, col in payload.get("red_cells", []) or []:
            _merge(str(iid), str(col), fg=NEG_FG)
        heat_bg = self.engine.GROWTH_HEAT_BG
        for tag, cells in (payload.get("heat_cells") or {}).items():
            bg = heat_bg.get(tag)
            if not bg:
                continue
            for iid, col in cells or []:
                _merge(str(iid), str(col), bg=bg)
        mm.set_highlight_cells(hl_map)

        # --- warna baris: parent barang bold+abu; metric pastel -------
        metric_bg = self.engine.METRIC_BG

        def _name_colors(rec: dict):
            iid = str(rec.get("__iid", ""))
            metric = metric_of.get(iid, "")
            if not metric:      # parent = header grup barang
                return ("#0f172a", "#e2e8f0", True)
            return (_METRIC_FG.get(metric), None, False)

        mn.set_row_colors(_name_colors)

        def _main_colors(rec: dict):
            iid = str(rec.get("__iid", ""))
            metric = metric_of.get(iid, "")
            if not metric:
                return ("#0f172a", "#e2e8f0", True)
            return (None, metric_bg.get(metric), False)

        mm.set_row_colors(_main_colors)

        # header tanggal bulan-lalu '25•' (parity tgl_label)
        mm.set_header_map({c: str(tgl_label(int(c)))
                           if str(c).lstrip("-").isdigit() else c
                           for c in columns})

        self._tbl_name.set_dataframe(
            df_name, visible_cols=["Nama Barang"], force_no_wrap=True,
            width_caps={"Nama Barang": 420})
        self._tbl_main.set_dataframe(
            df_main, visible_cols=columns, force_no_wrap=True)
        self._footer.setText(payload.get("status", ""))

    # ------------------------------------------------------------
    def _on_double(self, rec: dict) -> None:
        """Detail source data (parity _on_double_click Tk): resolve
        parent barang + jenis metric (growth → 3.DEVIASI redirect)."""
        iid = str(rec.get("__iid", ""))
        metric = getattr(self, "_metric_of", {}).get(iid, "")
        barang = getattr(self, "_barang_of", {}).get(iid, "")
        if not barang:
            # fallback: teks baris (parent) — baris child membawa nama
            # metrik, bukan barang (audit FIX: jangan kirim metrik sbg
            # nama barang ke popup).
            text = str(rec.get("Nama Barang", ""))
            if text in set(getattr(self, "_barang_of", {}).values()):
                barang = text
        jenis = None
        if metric and metric != "10.% Growth Deviasi":
            jenis = metric
        elif metric == "10.% Growth Deviasi":
            jenis = "3.DEVIASI"    # redirect parity Tk
        if not barang:
            return
        self._open_details(barang, jenis=jenis)

    def _open_details(self, nama_barang: str, jenis: str | None = None) -> None:
        data = self.engine.data
        if data is None or not nama_barang:
            return
        from src.business.details_helpers import _barang_masuk_map, _columns_with_bm
        from src.business.export_sheets import tgl_range_mask
        f = data[data["Nama Barang"].astype(str) == nama_barang] \
            if "Nama Barang" in data.columns else None
        if f is None or f.empty:
            warn_box(self, "Detail",
                     f"Tidak ada baris data untuk barang:\n{nama_barang}")
            return
        # filter kartu aktif (parity Tk — kategori_match_mask virtual)
        kat = self._cb_kategori.currentData()
        if kat and "KATEGORI" in f.columns:
            m = kategori_match_mask(f["KATEGORI"], kat)
            if m is not None:
                f = f[m]
        src = self._cb_source.currentData()
        if src and "SOURCE KIRIMAN" in f.columns:
            f = f[f["SOURCE KIRIMAN"].astype(str) == src]
        if self._mode == "tanggal":
            resto = self._cb_resto.currentData()
            if resto and "NAMA RESTO" in f.columns:
                f = f[f["NAMA RESTO"].astype(str) == resto]
        t1 = _parse_tgl(self._ed_from.text(), None)
        t2 = _parse_tgl(self._ed_to.text(), None)
        if t1 is not None and t2 is not None and "Tanggal" in f.columns:
            if _tgl_chrono_key(t1) > _tgl_chrono_key(t2):
                t1, t2 = t2, t1
            f = f[tgl_range_mask(f["Tanggal"], t1, t2)]
        if jenis and "JENIS" in f.columns:
            f = f[f["JENIS"].astype(str) == jenis]
        if f.empty:
            warn_box(self, "Detail",
                     "Tidak ada baris untuk kombinasi filter + barang ini.")
            return
        f = f.copy()
        # kolom BARANG MASUK rekap resto (parity v3.13.2 — disisip tepat
        # di kanan NILAI)
        bm_map = {}
        try:
            bm_map = _barang_masuk_map(data) or {}
        except Exception:
            bm_map = {}
        from src.pipeline.helpers import norm_nama_barang_key, norm_nama_resto_key

        def _bm(r):
            try:
                return bm_map.get((
                    norm_nama_barang_key(str(r.get("Nama Barang", ""))),
                    norm_nama_resto_key(str(r.get("NAMA RESTO", ""))),
                    int(float(r.get("Tanggal", 0)))), None)
            except (TypeError, ValueError):
                return None

        f["BARANG MASUK"] = [_bm(r) for r in f.to_dict("records")]
        cols = [c for c in _columns_with_bm() if c[0] in f.columns]
        col_ids = [c[0] for c in cols]
        f = f[col_ids]
        f = f.assign(_k=f["Tanggal"].map(_tgl_chrono_key)) \
            .sort_values("_k", kind="mergesort").drop(columns="_k") \
            .reset_index(drop=True)

        dlg = QDialog(self.window())
        dlg.setWindowTitle(f"Detail Source Data — {nama_barang}")
        dlg.resize(1060, 640)
        lay = QVBoxLayout(dlg)
        t = QLabel(f"{nama_barang}"
                   + (f"  ·  {jenis}" if jenis else "  ·  semua JENIS"))
        t.setStyleSheet("font-weight: 700; font-size: 14px; border: none;")
        lay.addWidget(t)
        tbl = DataTable()
        tbl.model_().set_numeric_columns(["NILAI", "Tanggal"])
        tbl.model_().set_sort_parser("Tanggal", _tgl_chrono_key)
        tbl.set_dataframe(f)
        lay.addWidget(tbl, 1)
        b = QPushButton("Tutup")
        b.clicked.connect(dlg.close)
        lay.addWidget(b)
        dlg.show()

    # ------------------------------------------------------------
    # v3.23.22 — EXPORT PIVOT PILIHAN MULTI-METRIK (user: "di export
    # pivot nya bisa pilih jenis baris mana yang di export misalnya gak
    # mau ada baris 8.BARANG KELUAR dan 9.ACR"): dialog centang jenis
    # baris metric sebelum export — baris metric tanpa centang dibuang;
    # header barang ditulis hanya bila masih punya anak yang lolos
    # (filter_pivot_rows_for_export); urutan baris dipertahankan.
    @staticmethod
    def _export_metric_choices(rows_data) -> list:
        """Metrik unik payload urut canonical engine.METRICS (metrik
        tak dikenal menyusul di akhir urut kemunculan — defensif)."""
        seen: list = []
        for row in rows_data or []:
            if row[2]:            # header item — bukan baris metric
                continue
            m = row[3]
            if m and m not in seen:
                seen.append(m)
        canon = list(_PivotEngine.METRICS)
        ordered = [m for m in canon if m in seen]
        ordered += [m for m in seen if m not in canon]
        return ordered

    def _build_export_metrics_dialog(self, ordered: list):
        """Bangun dialog centang metrik TANPA exec (terpisah supaya
        bisa diuji headless). Return (dlg, list_widget, btn_ok)."""
        from PySide6.QtWidgets import QDialogButtonBox, QListWidget, QListWidgetItem
        dlg = QDialog(self)
        dlg.setWindowTitle("Pilih Jenis Baris Export")
        dlg.resize(340, 420)
        lay = QVBoxLayout(dlg)
        intro = QLabel("Centang jenis baris yang ikut EXPORT — jenis "
                       "tanpa centang dibuang (header barang tetap "
                       "ditulis bila masih punya baris):")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        lw = QListWidget()
        for m in ordered:
            it = QListWidgetItem(m)
            it.setFlags(it.flags()
                        | _Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(_Qt.CheckState.Checked)  # default semua
            lw.addItem(it)
        lay.addWidget(lw, 1)

        def _sync_ok() -> None:
            n = sum(1 for i in range(lw.count())
                    if lw.item(i).checkState()
                    == _Qt.CheckState.Checked)
            btn_ok.setEnabled(n >= 1)   # OK mati saat kosong semua

        row_btn = QHBoxLayout()
        b_all = QPushButton("✓ Semua")
        b_none = QPushButton("✕ Kosongkan")

        def _set_all(state: _Qt.CheckState) -> None:
            for i in range(lw.count()):
                lw.item(i).setCheckState(state)

        b_all.clicked.connect(
            lambda: _set_all(_Qt.CheckState.Checked))
        b_none.clicked.connect(
            lambda: _set_all(_Qt.CheckState.Unchecked))
        row_btn.addWidget(b_all)
        row_btn.addWidget(b_none)
        row_btn.addStretch(1)
        lay.addLayout(row_btn)
        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel)
        btn_ok = btns.button(QDialogButtonBox.StandardButton.Ok)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        lay.addWidget(btns)
        lw.itemChanged.connect(lambda _i: _sync_ok())
        _sync_ok()
        return dlg, lw, btn_ok

    def _pick_export_metrics(self, rows_data=None) -> list | None:
        """Dialog centang jenis baris metric utk export. Return list
        metrik terpilih; None bila dibatalkan / payload tanpa baris
        metric (→ export TANPA filter — semua baris, identik perilaku
        lama — zero-regression).

        v3.23.24 — AUDIT (deep) FIX: daftar metrik dibaca dari SNAPSHOT
        rows yang DIPASS caller (_on_export — payload copy), bukan
        self._payload live — dlg.exec() memutar event loop, refresh
        background bisa menimpa payload live di antara snapshot export
        dan dialog (race modal — kini tertutup)."""
        if rows_data is None:
            rows_data = (self._payload or {}).get("rows_data") or []
        ordered = self._export_metric_choices(rows_data)
        if not ordered:
            return None
        dlg, lw, _btn_ok = self._build_export_metrics_dialog(ordered)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return None
        return [lw.item(i).text() for i in range(lw.count())
                if lw.item(i).checkState() == _Qt.CheckState.Checked]

    def _on_export(self) -> None:
        # audit — cegah trigger ganda: export pivot sebelumnya masih
        # hidup di thread → info + batal (pola config_view _worker; cek
        # liveness — attr tak pernah dikosongkan setelah selesai,
        # RuntimeError shiboken = "selesai").
        _w = getattr(self, "_export_worker", None)
        if _w is not None:
            try:
                _busy = bool(_w.isRunning())
            except RuntimeError:
                _busy = False
            if _busy:
                info_box(self, "Export Pivot",
                         "Pekerjaan export sebelumnya masih berjalan — "
                         "tunggu selesai dulu.")
                return
        if not self._payload:
            info_box(self, "Export Pivot",
                     "Belum ada payload pivot — jalankan pipeline dulu.")
            return
        from datetime import datetime

        from PySide6.QtWidgets import QFileDialog
        stamp = datetime.now().strftime("%Y%m%d_%H%M")
        path, _f = QFileDialog.getSaveFileName(
            self, "Export Pivot", f"pivot_{self._mode}_{stamp}.xlsx",
            "Excel Workbook (*.xlsx)")
        if not path:
            return
        payload = dict(self._payload)

        # v3.23.22 — PILIHAN MULTI-METRIK: dialog centang jenis baris
        # yang ikut export (batal → None = SEMUA baris — identik
        # perilaku lama, zero-regression). Filter dijalankan atas COPY
        # payload (payload asli tidak dimutasi) sebelum masuk worker.
        # v3.23.24 — AUDIT (deep) FIX: picker membaca rows SNAPSHOT
        # (payload copy — bukan self._payload live; menutup race modal
        # dlg.exec vs refresh background) + pilihan dicatat di COPY
        # filters key 'export_metrics' (provenance export —
        # write_pivot_display_sheet menulis meta "INCLUDE METRIK"
        # & menyesuaikan note growth; state LIVE tak tersentuh).
        include = self._pick_export_metrics(
            payload.get("rows_data") or [])
        if include is not None:
            from src.business.export_sheets import filter_pivot_rows_for_export
            rows_f = filter_pivot_rows_for_export(
                payload.get("rows_data") or [], include)
            if not rows_f:
                info_box(self, "Export Pivot",
                         "Tidak ada baris untuk jenis metrik terpilih — "
                         "centang minimal satu jenis lain lalu ulangi "
                         "export.")
                return
            payload["rows_data"] = rows_f
            _st = dict(payload.get("filters") or {})
            _st["export_metrics"] = sorted({str(m) for m in include})
            payload["filters"] = _st

        def work():
            from src.business.export_sheets import write_pivot_display_sheet
            return {"n": write_pivot_display_sheet(path, payload),
                    "path": path}

        def done(res):
            self.ctx.log(f"🧮 Export pivot → {res['path']} "
                         f"({res['n']} baris data)")
            self.ctx.set_status(
                f"✓ Export pivot: {res['n']} baris → {res['path']}", "done")

        def on_fail(msg, _tb):
            locked = "Permission denied" in msg or "being used" in msg
            if locked:
                warn_box(self, "Export",
                         "File sedang dibuka di Excel — tutup dulu lalu "
                         f"ulangi export.\n\n{msg}")
            else:
                warn_box(self, "Export", f"Export pivot gagal:\n{msg}")
            self.ctx.set_status(f"⚠ Export pivot gagal: {msg}", "error")

        from ..workers import FunctionWorker
        self._export_worker = FunctionWorker(work, parent=self)
        self._export_worker.done.connect(done)
        self._export_worker.failed.connect(on_fail)
        self._export_worker.finished.connect(self._export_worker.deleteLater)
        self._export_worker.start()
