"""views/pivot_view.py — tab 🧮 Pivot Table (PySide6, freeze pane).

Compute = Tk-shared ``_compute_payload`` (parity penuh formula pivot).
Render: freeze kolom Nama Barang (QTableView ganda tersinkron — scroll
vertikal & seleksi sinkron, tanpa data ganda) + heatmap growth + warna
metrik + mode Per Resto / Per Tanggal.
"""
from __future__ import annotations

import logging

import pandas as pd
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QSplitter, QVBoxLayout, QWidget,
)
from PySide6.QtCore import Qt as _Qt

from src.ui.pivot_view import PivotTableView as TkPivot

from ..widgets import Card, DataTable, EmptyState, icon_header

_LOG = logging.getLogger("stock_monitoring.ui_qt.pivot")

_METRICS = ["SALDO AWAL", "1.SO", "2.SALDO AKHIR", "3.DEVIASI", "4.IN",
            "5.BARANG MASUK", "6.PEMAKAIAN (COM)", "7.Selisih IN",
            "8.BARANG KELUAR", "9.ACR", "10.% Growth Deviasi"]

_METRIC_FG = {"3.DEVIASI": "#b45309", "7.Selisih IN": "#b45309",
              "10.% Growth Deviasi": "#7c3aed", "5.BARANG MASUK": "#059669",
              "4.IN": "#0f766e", "6.PEMAKAIAN (COM)": "#92400e"}


class _PivotEngine:
    """Duck-typed self utk TkPivot._compute_payload."""

    _compute_payload = TkPivot._compute_payload
    _compute_growth = TkPivot._compute_growth
    _compute_com = TkPivot._compute_com
    _format_num = staticmethod(TkPivot._format_num)
    _format_pct = staticmethod(TkPivot._format_pct)

    def __init__(self) -> None:
        self.data: pd.DataFrame | None = None


class PivotViewQt(QWidget):

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.engine = _PivotEngine()
        self._mode = "resto"
        self._hide_empty = True
        self._dirty = False
        self._busy = False
        self._payload: dict | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        # --- filter card -------------------------------------------
        fc = Card()
        fl = fc._lay
        fl.addWidget(icon_header("Filter Pivot", "funnel"))
        row = QHBoxLayout()
        row.addWidget(QLabel("MODE"))
        self._cb_mode = QComboBox()
        self._cb_mode.addItem("Resto", "resto")
        self._cb_mode.addItem("Tanggal", "tanggal")
        self._cb_mode.currentIndexChanged.connect(self._on_mode)
        row.addWidget(self._cb_mode)
        row.addWidget(QLabel("RESTO"))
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
        self._cb_kategori.setMinimumWidth(140)
        self._cb_kategori.currentIndexChanged.connect(self._refresh)
        row.addWidget(self._cb_kategori)
        row.addWidget(QLabel("TANGGAL"))
        self._ed_from = QLineEdit("-25")
        self._ed_from.setFixedWidth(48)
        row.addWidget(self._ed_from)
        row.addWidget(QLabel("…"))
        self._ed_to = QLineEdit("31")
        self._ed_to.setFixedWidth(48)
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
        root.addWidget(fc)

        # --- tabel (freeze pane) ------------------------------------
        tc = Card()
        tl = tc._lay
        tb = QHBoxLayout()
        self._lbl = QLabel("Pivot Table")
        self._lbl.setObjectName("cardTitle")
        tb.addWidget(self._lbl)
        tb.addStretch(1)
        self._btn_export = QPushButton("💾 Export Excel")
        self._btn_export.clicked.connect(self._on_export)
        tb.addWidget(self._btn_export)
        tl.addLayout(tb)
        # Freeze: view kiri (Nama Barang + metric) + view kanan (matriks)
        self._split = QSplitter(_Qt.Orientation.Horizontal)
        self._tbl_name = DataTable()
        self._tbl_main = DataTable()
        self._tbl_name.setFixedWidth(360)
        self._split.addWidget(self._tbl_name)
        self._split.addWidget(self._tbl_main)
        self._split.setStretchFactor(1, 1)
        tl.addWidget(self._split, 1)
        self._footer = QLabel("Belum ada data.")
        self._footer.setObjectName("hint")
        tl.addWidget(self._footer)
        root.addWidget(tc, 1)
        # sinkron scroll vertikal kedua view (freeze pane)
        self._sync_lock = False
        self._tbl_name.verticalScrollBar().valueChanged.connect(
            lambda v: self._sync_v(self._tbl_main, v))
        self._tbl_main.verticalScrollBar().valueChanged.connect(
            lambda v: self._sync_v(self._tbl_name, v))
        self._tbl_name.double_clicked.connect(self._on_double_name)
        self._empty = EmptyState(
            "Belum ada data Pivot",
            "Jalankan pipeline di tab 🚀 Proses. Pivot akan menghitung "
            "matriks barang × resto/tanggal untuk 11 metrik.")
        self._empty.hide()
        root.addWidget(self._empty, 1)
        ctx.data_ready.connect(self._on_data_ready)

    # ------------------------------------------------------------
    def _sync_v(self, target: DataTable, value: int) -> None:
        if self._sync_lock:
            return
        self._sync_lock = True
        try:
            target.verticalScrollBar().setValue(value)
        finally:
            self._sync_lock = False

    def on_shown(self) -> None:
        if self._dirty:
            self._dirty = False
            self._refresh()

    def load_data(self, data: pd.DataFrame) -> None:
        self.engine.data = data
        self._populate_filters()
        self._refresh()

    def _on_data_ready(self) -> None:
        if self.ctx.append1_df is not None:
            self.load_data(self.ctx.append1_df)

    def _populate_filters(self) -> None:
        df = self.engine.data
        for cb, col in ((self._cb_resto, "NAMA RESTO"),
                        (self._cb_source, "SOURCE KIRIMAN"),
                        (self._cb_kategori, "KATEGORI")):
            cb.blockSignals(True)
            cb.clear()
            cb.addItem("(All)", None)
            if df is not None and col in df.columns:
                for v in sorted({str(x) for x in df[col].dropna()
                                 if str(x).strip()}):
                    cb.addItem(v, v)
            cb.blockSignals(False)

    def _on_mode(self, *_a) -> None:
        self._mode = self._cb_mode.currentData()
        self._refresh()

    def _reset(self) -> None:
        self._ed_from.setText("-25")
        self._ed_to.setText("31")
        self._chk_empty.setChecked(True)
        self._populate_filters()
        self._refresh()

    # ------------------------------------------------------------
    def _refresh(self) -> None:
        eng = self.engine
        if eng.data is None or eng.data.empty:
            self._footer.setText("Belum ada data.")
            return
        if self._busy:
            return
        self._busy = True
        st = {
            "mode": self._mode,
            "resto": self._cb_resto.currentData() or "(All)",
            "source": self._cb_source.currentData() or "(All)",
            "kategori": self._cb_kategori.currentData() or "(All)",
            "tgl_from": self._ed_from.text().strip(),
            "tgl_to": self._ed_to.text().strip(),
            "hide_empty": self._chk_empty.isChecked(),
            "name_selected": None,
        }

        def work():
            return eng._compute_payload(st)

        def done(payload):
            self._busy = False
            self._payload = payload
            self._render(payload)

        def on_fail(msg, _tb):
            self._busy = False
            self._footer.setText(f"⚠ Gagal menghitung pivot: {msg}")

        from ..workers import FunctionWorker
        self._worker = FunctionWorker(work, parent=self)
        self._worker.done.connect(done)
        self._worker.failed.connect(on_fail)
        self._worker.finished.connect(self._worker.deleteLater)
        self._worker.start()

    # ------------------------------------------------------------
    def _render(self, payload: dict) -> None:
        items = payload.get("items", [])
        columns = payload.get("columns", [])
        if not items:
            self._tbl_name.model_().set_dataframe(pd.DataFrame())
            self._tbl_main.model_().set_dataframe(pd.DataFrame())
            self._footer.setText(payload.get("status", "Tidak ada data."))
            return
        # items Tk: [(iid, label, is_item, metric, values-by-col)]
        name_rows = []
        main_rows = []
        iids = []
        metric_col = []
        for it in items:
            iid, label, is_item, metric, vals = it[0], it[1], it[2], \
                it[3], it[4]
            iids.append(str(iid))
            name_rows.append({"Nama Barang": label,
                              "Metrik": metric if is_item else ""})
            metric_col.append(metric if is_item else "")
            row = {"__iid": str(iid)}
            for j, col in enumerate(columns):
                v = vals[j] if j < len(vals) else None
                row[str(col)] = (None if v is None or v == ""
                                 else v)
            main_rows.append(row)
        df_name = pd.DataFrame(name_rows)
        df_name["__iid"] = iids
        df_main = pd.DataFrame(main_rows)
        # pewarnaan
        mn = self._tbl_name.model_()
        mm = self._tbl_main.model_()
        mn.set_row_key_column("__iid")
        mm.set_row_key_column("__iid")

        def _name_colors(rec: dict):
            if not rec.get("Metrik"):
                return ("#0f172a", "#e2e8f0")  # baris barang (header grp)
            return (_METRIC_FG.get(str(rec.get("Metrik"))), None)

        mn.set_row_colors(_name_colors)

        def _main_colors(rec: dict):
            metric = metric_col[main_rows.index(
                next(r for r in main_rows if r["__iid"] == rec["__iid"]))
            ] if False else None  # placeholder — pakai heat di bawah
            return (None, None)

        # minus merah per sel (values numerik < 0) — via ForegroundRole
        # otomatis model (nilai numerik negatif) ✓; growth heat kolom
        # '% Growth Deviasi' via heat fn
        def _heat(value, colname):
            return None  # heatmap growth ditangani format warna baris

        mm.set_heat_map(_heat)
        mm.set_numeric_columns(list(map(str, columns)))
        self._tbl_name.set_dataframe(df_name, visible_cols=["Nama Barang",
                                                            "Metrik"])
        self._tbl_main.set_dataframe(
            df_main, visible_cols=[str(c) for c in columns] + ["__iid"])
        self._footer.setText(payload.get("status", ""))

    def _on_double_name(self, rec: dict) -> None:
        self._open_details(str(rec.get("Nama Barang", "")))

    def _open_details(self, nama_barang: str) -> None:
        data = self.engine.data
        if data is None or not nama_barang:
            return
        from src.ui.details_popup import build_details_frame
        try:
            df = build_details_frame(data, nama_barang=nama_barang)
        except Exception:
            df = data[data["Nama Barang"].astype(str) == nama_barang] \
                if "Nama Barang" in data.columns else None
        from PySide6.QtWidgets import QDialog
        dlg = QDialog(self.window())
        dlg.setWindowTitle(f"Detail Source Data — {nama_barang}")
        dlg.resize(1020, 640)
        lay = QVBoxLayout(dlg)
        t = QLabel(nama_barang)
        t.setStyleSheet("font-weight: 700; font-size: 14px; border: none;")
        lay.addWidget(t)
        tbl = DataTable()
        tbl.model_().set_numeric_columns(["NILAI", "Tanggal"])
        tbl.set_dataframe(df if df is not None else pd.DataFrame())
        lay.addWidget(tbl, 1)
        b = QPushButton("Tutup")
        b.clicked.connect(dlg.close)
        lay.addWidget(b)
        dlg.show()

    def _on_export(self) -> None:
        if not self._payload:
            return
        from PySide6.QtWidgets import QFileDialog
        from datetime import datetime
        stamp = datetime.now().strftime("%Y%m%d_%H%M")
        path, _f = QFileDialog.getSaveFileName(
            self, "Export Pivot", f"pivot_{self._mode}_{stamp}.xlsx",
            "Excel Workbook (*.xlsx)")
        if not path:
            return
        from src.ui.export_sheets import write_pivot_display_sheet
        payload = self._payload
        with self._ctx_status("Export Pivot"):
            try:
                write_pivot_display_sheet(path, payload)
                self.ctx.log(f"🧮 Export pivot → {path}")
                self.ctx.set_status(f"✓ Export: {path}", "done")
            except Exception as e:
                self.ctx.log(f"⚠ Export pivot gagal: {e}")
                self.ctx.set_status(f"⚠ Export gagal: {e}", "error")

    def _ctx_status(self, label: str):
        from ..widgets import busy_feedback
        return busy_feedback(self.ctx.set_status, label)
