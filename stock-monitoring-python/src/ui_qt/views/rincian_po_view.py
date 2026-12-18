"""views/rincian_po_view.py — tab 🛒 Rincian PO (PySide6).

v3.21.1 AUDIT FIX (deep audit migrasi):
- Compute = Tk-shared ``_prepare_rows`` (engine-adapter — SATU sumber
  kebenaran; dulu di-reimplement: import rusak resto_from_cabang_po
  [ImportError — tab mati], baris (Tanpa Nomor) HILANG (groupby
  dropna), tanggal mentah ISO '2024-10-01 00:00:00', Pemasok '—',
  tanpa grand total).
- Render flat: parent PO (teal bold) + anak item (anotasi ↳ status /
  keterangan / tgl-jam) + GRAND TOTAL pinned; sort dimatikan (hierarki).
"""
from __future__ import annotations

import logging
import math

import pandas as pd
from PySide6.QtWidgets import (
    QComboBox,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.business.rincian_po_engine import (
    COL_SRC,
    PO_COLUMNS,
)
from src.business.rincian_po_engine import (
    RincianPoEngineMixin as TkRincian,  # v3.23.0 — engine murni (DECOUPLING P1)
)

# v3.23.10 — helper provider popup ⧩ (parity rantai filter
# _prepare_rows: combo cabang/status + ⧩ + pemetaan COL_SRC)
from src.business.widgets_base import filter_disp_mask as _filter_disp_mask

from ..widgets import (
    Card,
    DataTable,
    EmptyState,
    FlowLayout,
    TableFullscreenHost,
    icon_header,
    make_busy_indicator,
    make_column_menu_button,
    make_find_button,
    make_fullscreen_button,
)

_LOG = logging.getLogger("stock_monitoring.ui_qt.rincian_po")


class _RincianEngine:
    """Duck-typed self utk TkRincian._prepare_rows — murni pandas."""

    _prepare_rows = TkRincian._prepare_rows
    _format_col_series = TkRincian._format_col_series
    _fmt_num = staticmethod(TkRincian._fmt_num)
    _fmt_date = staticmethod(TkRincian._fmt_date)
    _fmt_datetime = staticmethod(TkRincian._fmt_datetime)

    def __init__(self) -> None:
        self.data: pd.DataFrame | None = None


class RincianPoViewQt(QWidget):
    """Tabel PO: baris grup per Nomor # + baris item + GRAND TOTAL."""

    _COLS = ["Nomor #"] + PO_COLUMNS

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.engine = _RincianEngine()
        self._col_sel: dict[str, list | None] = {}
        self._cabang: str | None = None
        self._status: str | None = None
        self._dirty = False
        # v3.23.38 — LAZY TABS: dataset baru MENUNDA sampai tab rincian
        # pertama dibuka (master-prompt audit §3).
        self._pending_load = False
        self._worker = None
        # v3.23.5 — AUDIT FIX 2-a#14: debounce busy/pending (parity
        # pola view lain — dulu tiap perubahan filter/combo mem-spawn
        # QThread PARALEL; worker lama tertimpa self._worker dan lolos
        # dari sweep closeEvent)
        self._busy = False
        self._pending = False

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        self._card = Card()
        cl = self._card._lay
        cl.addWidget(icon_header(
            "Rincian PO", "cart",
            tooltip="Hierarki pesanan pembelian → item (32.43); "
                    "filter cabang/status + ⧩ per kolom"))
        # v3.23.6 — AUDIT UI: baris filter me-wrap saat sempit.
        row = FlowLayout(spacing=8)
        row.addWidget(QLabel("CABANG PO"))
        self._cb_cabang = QComboBox()
        self._cb_cabang.setMinimumWidth(150)
        self._cb_cabang.currentIndexChanged.connect(self._on_filter)
        row.addWidget(self._cb_cabang)
        row.addWidget(QLabel("STATUS PESANAN"))
        self._cb_status = QComboBox()
        self._cb_status.setMinimumWidth(150)
        self._cb_status.currentIndexChanged.connect(self._on_filter)
        row.addWidget(self._cb_status)
        row.addStretch(1)
        btn_reset = QPushButton("✕ Reset Filter")
        btn_reset.clicked.connect(self._reset_filter)
        row.addWidget(btn_reset)
        self._btn_fit = QPushButton("↔ Auto-Fit")
        self._btn_fit.clicked.connect(self._auto_fit)
        row.addWidget(self._btn_fit)
        row.addWidget(make_column_menu_button(lambda: self._table))
        # v3.23.25 — tombol cari (konsistensi SEMUA tab). Tabel Rincian
        # PO sengaja TANPA tombol urut: baris parent/anak ber-kolom-kunci
        # kosong — sorting flat memecah hierarki (kontrak lama utuh);
        # klik header JUGA tak lagi mengurutkan (permintaan user).
        row.addWidget(make_find_button(lambda: self._table))
        # v3.23.45 — AUDIT UX DEEP FIX P5: layar penuh Rincian PO via
        # helper reusable TableFullscreenHost (master-prompt §6A —
        # parity ⛶ Deviasi GR/PCS; hierarki parent/anak, filter &
        # state tabel utuh, tanpa duplikat objek).
        self._fs_host = TableFullscreenHost(
            self, lambda: self._table, lambda: "Rincian PO")
        row.addWidget(make_fullscreen_button(self._fs_host))
        # v3.23.20 — indikator lokal saat compute rincian PO berjalan
        # (deep audit loading SEMUA tab compute — pola v3.23.7 §5).
        self._prog, self._lbl_busy = make_busy_indicator(
            "Menghitung rincian PO…")
        row.addWidget(self._prog)
        row.addWidget(self._lbl_busy)
        cl.addLayout(row)
        self._table = DataTable()
        # sort dimatikan — sorting flat memecah hierarki parent/anak
        # (anak ber-kolom-kunci kosong terpencar dari PO-nya)
        self._table.setSortingEnabled(False)
        # v3.23.56 — popup ⧩ Rincian PO TANPA tombol urut (sort flat
        # memecah hierarki parent/anak — parity kontrak v3.23.25 tanpa
        # tombol ⇅; klik header pun netral).
        self._table.set_header_sort_allowed(False)
        self._table.setup_header_filters(
            self._COLS, self._on_header_filter,
            lambda c: self._col_sel.get(c), self._hf_values)
        cl.addWidget(self._table, 1)
        self._footer = QLabel("Belum ada data.")
        self._footer.setObjectName("hint")
        self._footer.setWordWrap(True)
        cl.addWidget(self._footer)
        root.addWidget(self._card, 1)

        self._empty = EmptyState(
            "Belum ada data Rincian PO",
            "Jalankan pipeline di tab 🚀 Proses.",
            cta_text="🚀 Jalankan Pipeline",
            cta_cb=self._go_proses)
        self._empty.hide()
        root.addWidget(self._empty, 1)

        ctx.data_ready.connect(self._on_data_ready)

    # ------------------------------------------------------------
    def _go_proses(self) -> None:
        cb = getattr(self.ctx, "go_to_tab", None)
        if callable(cb):
            cb("proses")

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
    # pivot/deviasi — sekarang tab Rincian PO juga).
    # ------------------------------------------------------------
    def _busy_on(self) -> None:
        self._prog.show()
        self._lbl_busy.show()

    def _busy_off(self) -> None:
        """Matikan indikator lokal (dipanggil di SEMUA jalur akhir:
        sukses / gagal / hasil-basi-dibuang) — tak ada spinner abadi."""
        self._prog.hide()
        self._lbl_busy.hide()

    def load_data(self, data: pd.DataFrame) -> None:
        self.engine.data = data
        self._gen = getattr(self, "_gen", 0) + 1   # invalidasi in-flight
        if data is None or data.empty:
            self._table.model_().set_dataframe(
                pd.DataFrame(columns=self._COLS))
            self._card.hide()
            self._empty.show()
            self._footer.setText(
                "0 baris terbaca dari pipeline (cek folder data / "
                "RootPath di tab Config).")
            return
        self._empty.hide()
        self._card.show()
        self._populate_combos()
        self._refresh()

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
        # dataset yang SUDAH dimuat TIDAK dimuat ulang (menutup race
        # double-compute closure kembar antrean defer).
        if self.ctx.rincian_po_df is not None and (
                self.engine.data is None
                or self.engine.data is not self.ctx.rincian_po_df):
            # v3.23.38 — LAZY TABS: view tersembunyi TIDAK compute —
            # tandai _pending_load; on_shown (tab dibuka) memuat dgn
            # dataset TERBARU.
            from .common import should_load_now
            if force or should_load_now(self):
                self.load_data(self.ctx.rincian_po_df)
            else:
                self._pending_load = True
                self._dirty = False   # superseded oleh muat penuh

    def _populate_combos(self) -> None:
        df = self.engine.data
        for cb, col, cur in ((self._cb_cabang, "Cabang PO", self._cabang),
                             (self._cb_status,
                              "Status Pesanan Pembelian", self._status)):
            cb.blockSignals(True)
            cb.clear()
            cb.addItem("Semua", None)
            if df is not None and col in df.columns:
                # v3.23.38 — PERF (zero-logic) unique-first (pola
                # v3.23.37): hasil himpunan hanya bergantung nilai UNIK
                # → .unique() dulu (set IDENTIK).
                for v in sorted({str(x) for x in df[col].dropna()
                                 .unique()
                                 if str(x).strip()}):
                    cb.addItem(v, v)
            if cur:
                i = cb.findData(cur)
                if i >= 0:
                    cb.setCurrentIndex(i)
            cb.blockSignals(False)

    def _on_filter(self, *_a) -> None:
        self._cabang = self._cb_cabang.currentData()
        self._status = self._cb_status.currentData()
        self._refresh()

    def _on_header_filter(self, col: str, values) -> None:
        self._col_sel[col] = values
        self._refresh()

    def _hf_values(self, col: str) -> list | None:
        """v3.23.10 — provider nilai popup ⧩ (AutoFilter Excel; parity
        deviasi _hf_values v3.23.9).

        Daftar nilai = nilai TERFORMAT dari baris yang lolos filter LAIN
        (combo Cabang PO / Status + ⧩ kolom lain dengan pemetaan COL_SRC;
        kolom ``col`` sendiri DIKECUALIKAN) — replay PERSIS urutan &
        semantik engine._prepare_rows. Tanpa provider, popup membaca df
        model = hasil filter AKTIF termasuk filter kolom sendiri →
        nilai lain lenyap dari popup (bug P0 v3.23.9). Return None =
        fallback (belum ada data PO).
        """
        eng = self.engine
        df = eng.data
        if df is None or df.empty:
            return None
        try:
            for c, val in (("Cabang PO", self._cabang),
                           ("Status Pesanan Pembelian", self._status)):
                if val and val != "(All)" and c in df.columns:
                    df = df[df[c].astype(str) == val]
            for c, sel in self._col_sel.items():
                if c == col or sel is None:
                    continue
                src = "Nomor #" if c == "#0" else COL_SRC.get(c, c)
                if src in df.columns:
                    fmt = eng._format_col_series(c, df[src])
                    df = df[_filter_disp_mask(fmt, sel)]
            src = "Nomor #" if col == "#0" else COL_SRC.get(col, col)
            if src not in df.columns:
                return []
            fmt = eng._format_col_series(col, df[src])
        except (KeyError, TypeError, ValueError):
            return None
        if df is None or df.empty:
            return []   # empty-state popup (bukan 'semua terpilih')
        vc = fmt.value_counts(dropna=False)
        out: list[tuple[str, int]] = []
        for val, n in vc.items():
            disp = "" if val is None or (
                isinstance(val, float) and math.isnan(val)) else str(val)
            out.append((disp, int(n)))
        return out

    def _reset_filter(self) -> None:
        self._col_sel = {}
        self._cabang = None
        self._status = None
        self._populate_combos()
        self._refresh()

    # ------------------------------------------------------------
    def _refresh(self) -> None:
        eng = self.engine
        if eng.data is None or eng.data.empty:
            return
        if self._busy:
            self._pending = True      # antre — worker tunggal (debounce)
            return
        self._busy = True
        # v3.23.20 — indikator lokal ON (hilang di SEMUA jalur akhir:
        # done normal / done hasil-basi / on_fail).
        self._busy_on()
        self._gen = getattr(self, "_gen", 0) + 1
        gen = self._gen
        st = {
            "cabang": self._cabang,
            "status_pesanan": self._status,
            "col_sel": {c: s for c, s in self._col_sel.items()
                        if s is not None},
        }

        def work():
            return eng._prepare_rows(st)

        def done(payload):
            self._busy = False
            self._busy_off()
            if gen != getattr(self, "_gen", 0):
                # superseded — buang hasil basi + flush antrean
                if self._pending:
                    self._pending = False
                    self._refresh()
                return
            self._render(payload)
            if self._pending:
                self._pending = False
                self._refresh()

        def on_fail(msg, _tb):
            self._busy = False
            self._busy_off()
            _LOG.error("compute rincian PO gagal: %s", msg,
                       exc_info=True)
            self._footer.setText(f"⚠ Gagal menghitung: {msg}")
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
        model = self._table.model_()
        model.set_row_key_column("__iid")
        if not items:
            # v3.23.11 — AUDIT UI (P2): jalur tabel penuh (fit header utk
            # tabel kosong; parity argumen render normal)
            self._table.set_dataframe(
                pd.DataFrame(columns=self._COLS),
                visible_cols=self._COLS,
                narrow_hide=["Pemasok", "Satuan"],
                priority_cols=["Nomor #", "Tanggal", "Nama Resto",
                               "Nama Barang", "Kuantitas"])
            self._footer.setText(payload.get("status",
                                             "Tidak ada data."))
            return
        rows = []
        kinds = {}
        for parent_iid, iid, info in items:
            text = str(info.get("text", ""))
            values = info.get("values", [])
            if iid == "grand_total":
                kind = "total"
            elif not parent_iid:
                kind = "po"
            else:
                kind = "item"
            kinds[str(iid)] = kind
            rec = {"Nomor #": text}
            for j, col in enumerate(PO_COLUMNS):
                rec[col] = values[j] if j < len(values) else ""
            rec["__iid"] = str(iid)
            rows.append(rec)
        df = pd.DataFrame(rows, columns=self._COLS + ["__iid"])

        def _row_colors(rec: dict):
            kind = kinds.get(str(rec.get("__iid", "")), "item")
            if kind == "po":
                return ("#134e4a", "#ccfbf1", True)   # teal — parity Tk
            if kind == "total":
                return ("#0f172a", "#e2e8f0", True)   # slate grand total
            return (None, None, False)

        model.set_row_colors(_row_colors)
        model.set_numeric_columns(["Kuantitas"])
        # Kuantitas anak = angka terformat ('Total: 1.234' di parent) —
        # parser ID menangani keduanya.
        self._table.set_dataframe(
            df, visible_cols=self._COLS,
            narrow_hide=["Pemasok", "Satuan"],
            priority_cols=["Nomor #", "Tanggal", "Nama Resto",
                           "Nama Barang", "Kuantitas"])
        self._footer.setText(payload.get("status", ""))

    def _on_double(self, rec: dict) -> None:
        # parity: double-click PO → tidak ada popup khusus di Tk (hanya
        # filter); biarkan no-op seleksi grup.
        pass

    def _auto_fit(self) -> None:
        # v3.23.7 — FIX BUG LATEN: _fit_cache dihapus audit v3.23.5
        # tapi .clear() tersisa → '↔ Auto-Fit' AttributeError.
        self._table._pending_fit = True
        self._table._auto_columns()
