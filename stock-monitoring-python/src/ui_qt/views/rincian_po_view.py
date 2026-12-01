"""views/rincian_po_view.py — tab 🛒 Rincian PO (PySide6).

Hierarki PO→item dirender tabel datar: baris induk PO (teal, anotasi
tgl/jam) + baris item. Data = rincian_po_df pipeline (kolom PO_COLUMNS).
"""
from __future__ import annotations

import logging

import pandas as pd
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from ..widgets import Card, DataTable, EmptyState, icon_header

_LOG = logging.getLogger("stock_monitoring.ui_qt.rincian_po")

_BULAN_ID = ["", "Januari", "Februari", "Maret", "April", "Mei", "Juni",
             "Juli", "Agustus", "September", "Oktober", "November",
             "Desember"]


def _fmt_tanggal_panjang(v) -> str:
    """'01 Oktober 2026' (parity _BULAN_ID Tk)."""
    try:
        s = str(v)
        for i, b in enumerate(_BULAN_ID):
            if b and b in s:
                return s
        return s
    except Exception:
        return str(v)


class RincianPoViewQt(QWidget):
    """Tabel PO: baris grup per Nomor # + baris item."""

    _COLS = ["Nomor #", "Tanggal", "Nama Resto", "Pemasok",
             "Nama Barang", "Satuan", "Kuantitas"]

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.data: pd.DataFrame | None = None
        self._dirty = False
        self._col_sel: dict[str, list | None] = {}
        self._cabang: str | None = None
        self._status: str | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        card = Card()
        cl = card._lay
        cl.addWidget(icon_header(
            "Rincian PO", "cart",
            tooltip="Hierarki pesanan pembelian → item; dobel-klik grup "
                    "= lihat PO terkait"))
        row = QHBoxLayout()
        row.setSpacing(8)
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
        cl.addLayout(row)
        self._table = DataTable()
        self._table.setup_header_filters(
            [c for c in self._COLS], self._on_header_filter,
            lambda c: self._col_sel.get(c))
        self._table.double_clicked.connect(self._on_double)
        cl.addWidget(self._table, 1)
        self._footer = QLabel("Belum ada data.")
        self._footer.setObjectName("hint")
        cl.addWidget(self._footer)
        root.addWidget(card, 1)

        self._empty = EmptyState(
            "Belum ada data Rincian PO",
            "Jalankan pipeline di tab 🚀 Proses.")
        self._empty.hide()
        root.addWidget(self._empty, 1)

        ctx.data_ready.connect(self._on_data_ready)

    # ------------------------------------------------------------
    def on_shown(self) -> None:
        if self._dirty:
            self._dirty = False
            self._refresh()

    def load_data(self, data: pd.DataFrame) -> None:
        self.data = data
        self._col_sel = {}
        self._populate_combos()
        self._refresh()

    def _on_data_ready(self) -> None:
        if self.ctx.rincian_po_df is not None:
            self.load_data(self.ctx.rincian_po_df)

    def _populate_combos(self) -> None:
        df = self.data
        for cb, col, cur in ((self._cb_cabang, "Cabang PO", self._cabang),
                             (self._cb_status,
                              "Status Pesanan Pembelian", self._status)):
            cb.blockSignals(True)
            cb.clear()
            cb.addItem("Semua", None)
            if df is not None and col in df.columns:
                for v in sorted({str(x) for x in df[col].dropna()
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

    def _reset_filter(self) -> None:
        self._col_sel = {}
        self._cabang = None
        self._status = None
        self._populate_combos()
        self._refresh()

    def _refresh(self) -> None:
        df = self.data
        if df is None or df.empty:
            self._empty.show()
            self._empty.parentWidget().layout().setStretchFactor(
                self._empty, 1)
            return
        self._empty.hide()
        f = df
        if self._cabang and "Cabang PO" in f.columns:
            f = f[f["Cabang PO"].astype(str) == self._cabang]
        if self._status and "Status Pesanan Pembelian" in f.columns:
            f = f[f["Status Pesanan Pembelian"].astype(str)
                  == self._status]
        for col, sel in self._col_sel.items():
            if col in f.columns and sel is not None:
                f = f[f[col].astype(str).isin([str(x) for x in sel])]
        # Bangun baris grup PO + item (parity tree #0 = Nomor #)
        from src.ui.rincian_po_view import resto_from_cabang_po
        rows: list[dict] = []
        n_po = 0
        n_item = 0
        for nomor, grp in f.groupby("Nomor #", sort=False):
            head = grp.iloc[0]
            tgl_jam = str(head.get("Tgl/Jam Pembuatan", "") or "")
            rows.append({
                "Nomor #": f"{nomor}  ↳ {tgl_jam}".strip(),
                "Tanggal": _fmt_tanggal_panjang(head.get("Tanggal", "")),
                "Nama Resto": resto_from_cabang_po(
                    str(head.get("Cabang PO", ""))),
                "Pemasok": "—",
                "Nama Barang": f"↳ {head.get('Status Pesanan Pembelian',
                                                '')}",
                "Satuan": "",
                "Kuantitas": None,
                "__po_head": True,
                "__iid": f"po_{n_po}",
            })
            n_po += 1
            for _, it in grp.iterrows():
                rows.append({
                    "Nomor #": "",
                    "Tanggal": str(it.get("Tanggal", "")),
                    "Nama Resto": resto_from_cabang_po(
                        str(it.get("Cabang PO", ""))),
                    "Pemasok": str(it.get("Pemasok", "")),
                    "Nama Barang": str(it.get("Nama Barang", "")),
                    "Satuan": str(it.get("Satuan", "")),
                    "Kuantitas": it.get("Kuantitas", None),
                    "__po_head": False,
                    "__iid": f"it_{n_item}",
                })
                n_item += 1
        out = pd.DataFrame(rows)
        model = self._table.model_()
        model.set_row_key_column("__iid")

        def _row_colors(rec: dict):
            if rec.get("__po_head"):
                return ("#ffffff", "#e6f7f5")  # teal lembut — parity po_head
            return (None, None)

        model.set_row_colors(_row_colors)
        model.set_numeric_columns(["Kuantitas"])
        self._table.set_dataframe(
            out, visible_cols=self._COLS, narrow_hide=["Pemasok"])
        tot = 0.0
        try:
            tot = float(pd.to_numeric(f["Kuantitas"],
                                      errors="coerce").fillna(0).sum())
        except Exception:
            pass
        self._footer.setText(f"{n_po} PO · {n_item} item · "
                             f"Σ kuantitas {tot:,.0f}".replace(",", "."))

    def _on_double(self, rec: dict) -> None:
        # parity: double-click PO → tidak ada popup khusus di Tk (hanya
        # filter); biarkan no-op seleksi grup.
        pass

    def _auto_fit(self) -> None:
        self._table._fit_cache.clear()
        self._table._auto_columns()
