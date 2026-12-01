"""views/in_selisih_view.py — tab 📤 Rekap Selisih IN (PySide6).

Compute via engine Tk-shared (``_compute_base`` + ``_prepare_rows`` —
parity penuh rumus rekonsiliasi audit). Mode Tabel/Analisa + SKOR RESTO
leaderboard + popup rincian IN.
"""
from __future__ import annotations

import logging

import pandas as pd
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QVBoxLayout, QWidget,
)

from src.ui.in_selisih_view import COLUMNS, InSelisihView as TkInSelisih

from ..widgets import (
    Card, DataTable, EmptyState, WLabel, busy_feedback, icon_header,
)
from .common import payload_to_df

_LOG = logging.getLogger("stock_monitoring.ui_qt.inselisih")


class _InSelisihEngine:
    """Method compute murni Tk-shared (duck-typed self)."""

    _compute_base = TkInSelisih._compute_base
    _prepare_rows = TkInSelisih._prepare_rows
    _compute_analisa_rows = TkInSelisih._compute_analisa_rows
    COLUMNS = COLUMNS

    def __init__(self) -> None:
        self.data: pd.DataFrame | None = None
        self.in_detail: pd.DataFrame | None = None
        self.audit_result: dict | None = None
        self._cached_base: pd.DataFrame | None = None
        self._scols_cache: dict = {}
        self._scols_cache_detail = None


class InSelisihViewQt(QWidget):

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.engine = _InSelisihEngine()
        self._col_sel: dict[str, list | None] = {}
        self._tgl_from = "-25"
        self._tgl_to = "31"
        self._only_selisih = True
        self._mode = "tabel"   # tabel | analisa
        self._dirty = False
        self._busy = False

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)
        card = Card()
        cl = card._lay
        cl.addWidget(icon_header(
            "Rekap Selisih IN", "export",
            tooltip="Rekonsiliasi barang masuk resto vs penerimaan "
                    "sistem (42.05+32.24+99.01) — hasil audit per "
                    "tanggal"))
        row = QHBoxLayout()
        self._cb_mode = QComboBox()
        self._cb_mode.addItem("📋 Tabel", "tabel")
        self._cb_mode.addItem("📈 Analisa", "analisa")
        self._cb_mode.currentIndexChanged.connect(self._on_mode)
        row.addWidget(self._cb_mode)
        row.addWidget(QLabel("TANGGAL"))
        self._ed_from = QLineEdit(self._tgl_from)
        self._ed_from.setFixedWidth(52)
        row.addWidget(self._ed_from)
        row.addWidget(QLabel("…"))
        self._ed_to = QLineEdit(self._tgl_to)
        self._ed_to.setFixedWidth(52)
        row.addWidget(self._ed_to)
        btn_apply = QPushButton("Apply")
        btn_apply.clicked.connect(self._refresh)
        row.addWidget(btn_apply)
        self._chk = QCheckBox("Hanya Selisih ≠ 0")
        self._chk.setChecked(True)
        self._chk.stateChanged.connect(self._refresh)
        row.addWidget(self._chk)
        row.addStretch(1)
        btn_reset = QPushButton("✕ Reset Filter")
        btn_reset.clicked.connect(self._reset)
        row.addWidget(btn_reset)
        self._btn_export = QPushButton("💾 Export Excel")
        self._btn_export.clicked.connect(self._on_export)
        row.addWidget(self._btn_export)
        cl.addLayout(row)
        self._table = DataTable()
        self._table.double_clicked.connect(self._on_double)
        self._table.setup_header_filters(
            [c[0] for c in COLUMNS], self._on_header_filter,
            lambda c: self._col_sel.get(c))
        cl.addWidget(self._table, 1)
        self._footer = QLabel("Belum ada data.")
        self._footer.setObjectName("hint")
        self._footer.setWordWrap(True)
        cl.addWidget(self._footer)
        root.addWidget(card, 1)
        self._empty = EmptyState(
            "Belum ada data Rekap Selisih IN",
            "Jalankan pipeline di tab 🚀 Proses.")
        self._empty.hide()
        root.addWidget(self._empty, 1)
        ctx.data_ready.connect(self._on_data_ready)

    # ------------------------------------------------------------
    def on_shown(self) -> None:
        if self._dirty:
            self._dirty = False
            self._refresh()

    def load_data(self, data: pd.DataFrame,
                  in_detail: pd.DataFrame | None = None,
                  audit_result: dict | None = None) -> None:
        self.engine.data = data
        self.engine.in_detail = in_detail
        self.engine.audit_result = audit_result
        self.engine._cached_base = None
        self.engine._scols_cache = {}
        self._refresh()

    def _on_data_ready(self) -> None:
        if self.ctx.append1_df is not None:
            self.load_data(self.ctx.append1_df,
                           self.ctx.in_detail_df,
                           self.ctx.audit_result)

    def _on_mode(self, *_a) -> None:
        self._mode = self._cb_mode.currentData()
        self._refresh()

    def _on_header_filter(self, col: str, values) -> None:
        self._col_sel[col] = values
        self._refresh()

    def _reset(self) -> None:
        self._col_sel = {}
        self._ed_from.setText("-25")
        self._ed_to.setText("31")
        self._chk.setChecked(True)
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
            "col_sel": {c: s for c, s in self._col_sel.items()
                        if s is not None},
            "tgl_start": self._ed_from.text().strip(),
            "tgl_end": self._ed_to.text().strip(),
            "only_selisih": self._chk.isChecked(),
            "mode_lalu_ini": "bulan_ini",
        }

        def work():
            base = eng._cached_base
            if base is None:
                base = eng._compute_base(eng.data)
                eng._cached_base = base
            return eng._prepare_rows(st)

        def done(payload):
            self._busy = False
            self._render(payload)

        def on_fail(msg, _tb):
            self._busy = False
            self._footer.setText(f"⚠ Gagal menghitung: {msg}")

        from ..workers import FunctionWorker
        self._worker = FunctionWorker(work, parent=self)
        self._worker.done.connect(done)
        self._worker.failed.connect(on_fail)
        self._worker.finished.connect(self._worker.deleteLater)
        self._worker.start()

    def _render(self, payload: dict) -> None:
        items = payload.get("items", [])
        if not items:
            self._table.model_().set_dataframe(
                pd.DataFrame(columns=[c[0] for c in COLUMNS]))
            self._footer.setText(payload.get("status", "Tidak ada data."))
            return
        col_ids = [c[0] for c in COLUMNS]
        df, _iids = payload_to_df(items, col_ids, check_col=None)
        model = self._table.model_()
        model.set_row_key_column("__iid")
        # Warna status (parity _STATUS_TAG_CFG Tk)
        _ST_FG = {"OK (Matching)": "#15803d", "OK (Dalam Cut-off)": "#b45309",
                  "VALID (Sistem Masuk)": "#2563eb",
                  "CUT-OFF RESOLVED": "#b45309",
                  "DEVIASI MURNI": "#dc2626", "PENDING CUT-OFF": "#ea580c",
                  "NO MOVEMENT - OPEN BALANCE": "#b45309"}

        def _row_colors(rec: dict):
            return (_ST_FG.get(str(rec.get("Hasil Audit", ""))), None)

        model.set_row_colors(_row_colors)
        model.set_numeric_columns(
            ["Tanggal", "Hasil SO", "COM", "Barang Masuk", "IN",
             "Selisih IN", "Saldo", "PO Menunggu"])
        self._table.set_dataframe(
            df, narrow_hide=["Kode IT/RI", "Catatan Audit"])
        self._footer.setText(payload.get("status", ""))

    def _on_double(self, rec: dict) -> None:
        """Popup rincian IN (dokumen per SOURCE IN — parity InDetailPopup)."""
        eng = self.engine
        det = eng.in_detail
        if det is None or det.empty:
            return
        resto = str(rec.get("Resto", ""))
        barang = str(rec.get("Nama Barang", ""))
        tgl = rec.get("Tanggal", "")
        try:
            tgl_n = int(float(str(tgl).replace(",", ".")))
        except (TypeError, ValueError):
            tgl_n = None
        f = det[(det["NAMA RESTO"].astype(str) == resto)
                & (det["Nama Barang"].astype(str) == barang)]
        if tgl_n is not None and "Tanggal" in f.columns:
            f = f[pd.to_numeric(f["Tanggal"], errors="coerce") == tgl_n]
        dlg = QDialog(self.window())
        dlg.setWindowTitle(f"Rincian IN — {barang} · {resto}")
        dlg.resize(860, 520)
        lay = QVBoxLayout(dlg)
        t = WLabel(f"{barang} — {resto} · Tanggal {tgl}")
        t.setStyleSheet("font-weight: 700;")
        lay.addWidget(t)
        tbl = DataTable()
        cols = ["SOURCE IN", "Nomor", "Nomor PO", "Qty",
                "#Tgl/Jam Pembuatan IT"]
        have = [c for c in cols if c in f.columns]
        model = tbl.model_()
        model.set_numeric_columns(["Qty"])
        tbl.set_dataframe(f[have].reset_index(drop=True)
                          if not f.empty else
                          pd.DataFrame(columns=have))
        lay.addWidget(tbl, 1)
        btn = QPushButton("Tutup")
        btn.clicked.connect(dlg.close)
        lay.addWidget(btn)
        dlg.show()

    def _on_export(self) -> None:
        from PySide6.QtWidgets import QFileDialog
        path, _f = QFileDialog.getSaveFileName(
            self, "Export Rekap Selisih IN", "selisih_in_per_resto.xlsx",
            "Excel Workbook (*.xlsx)")
        if not path:
            return
        from src.ui.export_sheets import write_selisih_sheet
        model = self._table.model_()
        df = model.dataframe
        cols = [c for c in df.columns if not str(c).startswith("__")]
        with busy_feedback(self.ctx.set_status, "Export Selisih IN"):
            try:
                import pandas as _pd
                with _pd.ExcelWriter(path, engine="openpyxl") as wr:
                    write_selisih_sheet(wr, df[cols])
                self.ctx.log(f"📤 Export Rekap Selisih IN → {path}")
                self.ctx.set_status(f"✓ Export: {path}", "done")
            except Exception as e:
                self.ctx.log(f"⚠ Export gagal: {e}")
                self.ctx.set_status(f"⚠ Export gagal: {e}", "error")
