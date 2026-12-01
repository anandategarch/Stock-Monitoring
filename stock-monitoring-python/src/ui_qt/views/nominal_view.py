"""views/nominal_view.py — tab 💰 Nominal Deviasi (3 sub-tab, PySide6).

Sub-tab: Per Resto (engine Tk-shared) · Tanpa Harga · Saldo Sistem Minus.
"""
from __future__ import annotations

import logging

import pandas as pd
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QTabWidget, QVBoxLayout,
    QWidget,
)

from src.ui.nominal_resto_view import (
    NOHARGA_COLUMNS, NominalRestoView as TkNominal,
)
from src.ui.saldo_minus_view import SaldoMinusView as TkSaldoMinus

from ..widgets import Card, DataTable, icon_header
from .common import payload_to_df

_LOG = logging.getLogger("stock_monitoring.ui_qt.nominal")


class _NominalEngine:
    """Duck-typed self utk TkNominal._compute_resto/_prepare_rows."""

    _compute_resto = TkNominal._compute_resto
    _prepare_rows = TkNominal._prepare_rows
    _format_col_series = TkNominal._format_col_series

    def __init__(self) -> None:
        self.data: pd.DataFrame | None = None
        self.harga_map: dict = {}
        self.konversi_map: dict | None = None
        self.saldo_sistem_map: dict = {}
        self.tanggal_h = 26
        self._lalu_df = None
        self._lalu_extra: dict = {}
        self._lalu_frames: list = []
        self._lalu_loaded = None
        self._noharga_df = None
        self._pairs_df = None
        self._result_df = None
        self._kategori_sel: str | None = None
        self._n_dev_h_unfiltered = 0
        self._col_to_df: dict = {}


class _SaldoMinusEngine:
    """Duck-typed self utk TkSaldoMinus._compute."""

    _compute = TkSaldoMinus._compute

    def __init__(self) -> None:
        self.data: pd.DataFrame | None = None
        self.saldo_sistem_map: dict = {}
        self.rincian_po_df: pd.DataFrame | None = None
        self._minus_df = None
        self._minus_data_id = None
        self._minus_h = None
        self._minus_mode = None
        self._minus_stats = None


class NominalViewQt(QWidget):
    """Tab 💰 dengan QTabWidget 3 sub-tab (parity _sub_nb Tk)."""

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.data: pd.DataFrame | None = None
        self.harga_map: dict = {}
        self.konversi_map: dict | None = None
        self.saldo_sistem_map: dict = {}
        self.rincian_po_df: pd.DataFrame | None = None
        self._dirty = False
        self._busy = False

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)
        self._tabs = QTabWidget()
        root.addWidget(self._tabs, 1)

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
        r1 = QHBoxLayout()
        self._lbl_h = QLabel("TANGGAL H · atur di 📦 Deviasi GR")
        self._lbl_h.setObjectName("muted")
        r1.addWidget(self._lbl_h)
        r1.addStretch(1)
        btn1 = QPushButton("↔ Auto-Fit")
        btn1.clicked.connect(lambda: self._autofit(self._tbl1))
        r1.addWidget(btn1)
        cl1.addLayout(r1)
        self._tbl1 = DataTable()
        self._tbl1.double_clicked.connect(self._on_double_resto)
        cl1.addWidget(self._tbl1, 1)
        self._foot1 = QLabel("Belum ada data.")
        self._foot1.setObjectName("hint")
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
                    "ikut nominal"))
        self._tbl2 = DataTable()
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
        self._tbl3 = DataTable()
        self._tbl3.double_clicked.connect(self._on_double_minus)
        cl3.addWidget(self._tbl3, 1)
        self._foot3 = QLabel("Belum ada data.")
        self._foot3.setObjectName("hint")
        cl3.addWidget(self._foot3)
        l3.addWidget(c3, 1)
        self._tabs.addTab(self._t3, "Saldo Sistem Minus")

        ctx.data_ready.connect(self._on_data_ready)
        ctx.shared_changed.connect(self._on_shared_changed)

    # ------------------------------------------------------------
    def on_shown(self) -> None:
        if self._dirty:
            self._dirty = False
            self._refresh()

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
        self._refresh()

    def _on_data_ready(self) -> None:
        if self.ctx.append1_df is not None:
            self.load_data(self.ctx.append1_df,
                           self.ctx.harga_map,
                           self.ctx.konversi_map,
                           self.ctx.saldo_sistem_map,
                           self.ctx.rincian_po_df)

    def _on_shared_changed(self, name: str, _v) -> None:
        if name in ("tanggal_h", "saldo_mode"):
            if self.isVisible():
                self._refresh()
            else:
                self._dirty = True

    # ------------------------------------------------------------
    def _refresh(self) -> None:
        if self._busy or self.data is None or self.data.empty:
            return
        self._busy = True
        h = self.ctx.shared_h.h
        data = self.data
        self._eng = getattr(self, "_eng", None) or _NominalEngine()
        self._eng.data = data
        self._eng.harga_map = self.harga_map
        self._eng.konversi_map = self.konversi_map
        self._eng.saldo_sistem_map = self.saldo_sistem_map
        self._eng.tanggal_h = h
        self._eng._lalu_df = self.ctx.lalu_file_df
        self._seng = getattr(self, "_seng", None) or _SaldoMinusEngine()
        self._seng.data = data
        self._seng.saldo_sistem_map = self.saldo_sistem_map
        self._seng.rincian_po_df = self.rincian_po_df
        eng = self._eng
        seng = self._seng
        ss_mode = self.ctx.shared_saldo_mode.mode

        def work():
            result = eng._compute_resto(data, h)
            payload = eng._prepare_rows(result, {"col_sel": {}}, h)
            payload["noharga_df"] = eng._noharga_df
            payload["minus"] = seng._compute(
                {"col_sel": {}, "tanggal_h": h,
                 "saldo_sistem_mode": ss_mode})
            return payload

        def done(payload):
            self._busy = False
            self._render_resto(payload)
            self._render_noharga(payload.get("noharga_df"))
            self._render_minus(payload.get("minus"))

        def on_fail(msg, _tb):
            self._busy = False
            self._foot1.setText(f"⚠ Gagal menghitung nominal: {msg}")

        from ..workers import FunctionWorker
        self._worker = FunctionWorker(work, parent=self)
        self._worker.done.connect(done)
        self._worker.failed.connect(on_fail)
        self._worker.finished.connect(self._worker.deleteLater)
        self._worker.start()

    # --- render per sub-tab --------------------------------------
    _RESTO_COLS = ["Resto", "COM Deviasi", "Biaya Packaging",
                   "Nominal Deviasi", "Nominal Deviasi Bulan Lalu",
                   "Persen Kenaikan/Penurunan (Nominal)"]

    def _render_resto(self, payload) -> None:
        model = self._tbl1.model_()
        items = (payload or {}).get("items", [])
        if not items:
            model.set_dataframe(pd.DataFrame(columns=self._RESTO_COLS))
            self._foot1.setText((payload or {}).get(
                "status", "Belum ada data."))
            return
        col_ids = [c[0] for c in TkNominal.COLUMNS] \
            if hasattr(TkNominal, "COLUMNS") else self._RESTO_COLS
        df, _iids = payload_to_df(items, col_ids, check_col=None)
        model.set_numeric_columns(
            [c for c in df.columns if c not in ("Resto",)])
        self._tbl1.set_dataframe(df, narrow_hide=["Biaya Packaging"])
        self._foot1.setText(payload.get("status", ""))

    def _render_noharga(self, nh_df) -> None:
        model = self._tbl2.model_()
        cols = [c[0] if isinstance(c, tuple) else c
                for c in NOHARGA_COLUMNS]
        if nh_df is None or getattr(nh_df, "empty", True):
            model.set_dataframe(pd.DataFrame(columns=cols))
            self._foot2.setText("Belum ada data.")
            return
        df = nh_df
        model.set_numeric_columns(["Kuantiti Deviasi"])
        self._tbl2.set_dataframe(
            df[[c for c in cols if c in df.columns]])
        self._foot2.setText(f"{len(df)} pasangan tanpa harga")

    def _render_minus(self, payload) -> None:
        model = self._tbl3.model_()
        items = (payload or {}).get("items", [])
        cols = ["Resto", "Nama Barang", "Satuan", "Qty Mulai Minus",
                "Mulai Minus", "Durasi", "Min Qty", "Max Qty", "Tipe",
                "Nomor PO", "Status PO", "Keterangan"]
        if not items:
            model.set_dataframe(pd.DataFrame(columns=cols))
            self._foot3.setText((payload or {}).get(
                "status", "Belum ada data."))
            return
        # items pakai COLUMNS saldo minus — ambil id kolom dari class Tk
        col_ids = [c[0] for c in TkSaldoMinus.COLUMNS] \
            if hasattr(TkSaldoMinus, "COLUMNS") else cols
        df, _iids = payload_to_df(items, col_ids, check_col=None)
        model.set_numeric_columns(
            [c for c in df.columns if c in
             ("Qty Mulai Minus", "Mulai Minus", "Durasi", "Min Qty",
              "Max Qty")])
        self._tbl3.set_dataframe(
            df, narrow_hide=["Keterangan"])
        self._foot3.setText(payload.get("status", ""))

    def _on_double_resto(self, rec: dict) -> None:
        """Popup detail resto — filter payload per resto (parity Tk)."""
        resto = str(rec.get("Resto", ""))
        data = self.data
        if data is None:
            return
        from PySide6.QtWidgets import QDialog
        h = self.ctx.shared_h.h
        eng = self._eng
        result = eng._compute_resto(data, h)
        payload = eng._prepare_rows(result, {"col_sel": {}}, h)
        items = [it for it in payload.get("items", [])
                 if resto and str(it[2]["values"][1] if len(it[2]["values"]) > 1 else "") == resto]
        dlg = QDialog(self.window())
        dlg.setWindowTitle(f"Nominal Deviasi — {resto}")
        dlg.resize(980, 600)
        lay = QVBoxLayout(dlg)
        t = QLabel(resto)
        t.setStyleSheet("font-weight: 700; font-size: 14px; border: none;")
        lay.addWidget(t)
        tbl = DataTable()
        model = tbl.model_()
        col_ids = [c[0] for c in TkNominal.COLUMNS] \
            if hasattr(TkNominal, "COLUMNS") else self._RESTO_COLS
        df, _i = payload_to_df(items, col_ids, check_col=None)
        model.set_numeric_columns(
            [c for c in df.columns if c not in ("Resto", "Nama Barang")])
        tbl.set_dataframe(df)
        lay.addWidget(tbl, 1)
        b = QPushButton("Tutup")
        b.clicked.connect(dlg.close)
        lay.addWidget(b)
        dlg.show()

    def _on_double_minus(self, rec: dict) -> None:
        data = self.data
        if data is None:
            return
        from .deviasi_view import show_deviasi_popup_qt
        show_deviasi_popup_qt(
            self.window(), data, str(rec.get("Nama Barang", "")),
            str(rec.get("Resto", "")),
            satuan=str(rec.get("Satuan", "")) or None,
            h=self.ctx.shared_h.h,
            saldo_sistem_map=self.saldo_sistem_map,
            saldo_sistem_mode=self.ctx.shared_saldo_mode.mode)

    def _autofit(self, tbl: DataTable) -> None:
        tbl._fit_cache.clear()
        tbl._auto_columns()
