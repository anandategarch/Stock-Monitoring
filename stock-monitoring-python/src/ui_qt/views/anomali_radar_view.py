"""views/anomali_radar_view.py — tab 🚨 Radar Anomali (PySide6).

Engine = detect_shift_anomalies (murni, v4.1.0 — basis saldo sistem
42.17 parity). Render tabel + warna baris per penyebab + heat rasio +
✓ follow-up + popup detail (mark_tgl = tanggal shift).
"""
from __future__ import annotations

import logging

import pandas as pd
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from src.ui.anomali_radar_view import (
    COLUMNS, _pair_kategori_map, _pair_series_maps,
)
from src.ui.anomali_radar_view import AnomaliRadarView as TkRadar
from src.ui.anomali_shift import detect_shift_anomalies

from ..widgets import (
    Card, DataTable, EmptyState, WLabel, icon_header, open_table_find,
)
from .common import payload_to_df

_LOG = logging.getLogger("stock_monitoring.ui_qt.radar")

# Warna baris per keadaan penyebab (parity tag Tk: cocok_in hijau /
# in_sebagian amber / tanpa_kiriman merah).
_CAUSE_FG = {"cocok_in": "#059669", "in_sebagian": "#b45309",
             "tanpa_kiriman": "#dc2626"}


def _rasio_heat(v: float) -> str | None:
    """Heat sel Rasio 3 bucket (parity Tk ×2/×4/×8)."""
    try:
        r = float(v)
    except (TypeError, ValueError):
        return None
    if r >= 8:
        return "#EF9A9A"
    if r >= 4:
        return "#FFCDD2"
    if r >= 2:
        return "#FFEBEE"
    return None


class AnomaliRadarViewQt(QWidget):
    # Format Tk-shared utk _row_build (duck-typed self)
    _fmt_num = staticmethod(TkRadar._fmt_num)
    _fmt_ratio = staticmethod(TkRadar._fmt_ratio)

    def __init__(self, ctx, parent=None,
                 on_count_changed=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.data: pd.DataFrame | None = None
        self.harga_map: dict = {}
        self.konversi_map: dict | None = None
        self.saldo_sistem_map: dict = {}
        self.saldo_sistem_mode = "4217"
        self.tanggal_h = 26
        self._rows_all: list[dict] = []
        self._kategori_sel: str | None = None
        self._col_sel: dict[str, list | None] = {}
        self._dirty = False
        self._busy = False
        self._on_count_cb = on_count_changed

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)
        card = Card()
        cl = card._lay
        cl.addWidget(icon_header(
            "Radar Anomali — Shift Deviasi", "radar",
            tooltip="Deteksi pergeseran level deviasi (≥2 hari di level "
                    "baru, lompatan mendadak ≥50%, masih aktif di H, "
                    "aman ≥×2 baseline & Δ≥5; ramp Theil-Sen ditolak)"))
        desc = WLabel(
            "Baris = pasangan (barang × resto) yang deviasinya bergeser "
            "ke level baru dan masih aktif di tanggal H. Rasio = level "
            "baru ÷ baseline. Deret dibaca dari baris 3.DEVIASI; titik H "
            "mengikuti saldo sistem 42.17 (parity tabel 📦/🧩).")
        desc.setObjectName("hint")
        cl.addWidget(desc)
        row = QHBoxLayout()
        row.addWidget(QLabel("KATEGORI"))
        self._cb_kategori = QComboBox()
        self._cb_kategori.setMinimumWidth(170)
        self._cb_kategori.currentIndexChanged.connect(self._on_kategori)
        row.addWidget(self._cb_kategori)
        row.addSpacing(10)
        btn_reset = QPushButton("✕ Reset Filter")
        btn_reset.clicked.connect(self._reset_filter)
        row.addWidget(btn_reset)
        self._btn_find = QPushButton("🔍 Cari")
        self._btn_find.clicked.connect(lambda: open_table_find(self._table))
        row.addWidget(self._btn_find)
        row.addStretch(1)
        cl.addLayout(row)
        self._table = DataTable()
        model = self._table.model_()
        model.set_check_column("✓")
        model.set_row_key_column("__iid")
        model.check_toggled.connect(self._on_check_toggled)
        self._table.double_clicked.connect(self._on_double)
        self._table.setup_header_filters(
            [c[0] for c in COLUMNS if c[0] != "✓"],
            self._on_header_filter, lambda c: self._col_sel.get(c))
        cl.addWidget(self._table, 1)
        self._footer = QLabel("Belum ada data.")
        self._footer.setObjectName("hint")
        self._footer.setWordWrap(True)
        cl.addWidget(self._footer)
        root.addWidget(card, 1)
        self._empty = EmptyState(
            "Belum ada anomali terdeteksi",
            "Jalankan pipeline, atau tidak ada pasangan yang lolos 4 "
            "gerbang validasi shift deviasi.")
        self._empty.hide()
        root.addWidget(self._empty, 1)

        ctx.data_ready.connect(self._on_data_ready)
        ctx.shared_changed.connect(self._on_shared_changed)
        ctx.followup_changed.connect(self._on_followup_changed)

    # ------------------------------------------------------------
    def on_shown(self) -> None:
        if self._dirty:
            self._dirty = False
            self._refresh()

    def load_data(self, data: pd.DataFrame,
                  harga_map: dict | None = None,
                  konversi_map: dict | None = None,
                  saldo_sistem_map: dict | None = None) -> None:
        self.data = data
        self.harga_map = harga_map or {}
        self.konversi_map = konversi_map
        self.saldo_sistem_map = saldo_sistem_map or {}
        self.saldo_sistem_mode = self.ctx.shared_saldo_mode.mode
        self.tanggal_h = self.ctx.shared_h.h
        self._populate_kategori()
        self._refresh()

    def _on_data_ready(self) -> None:
        if self.ctx.append1_df is not None:
            self.load_data(
                self.ctx.append1_df,
                harga_map=self.ctx.harga_map,
                konversi_map=self.ctx.konversi_map,
                saldo_sistem_map=self.ctx.saldo_sistem_map)

    def _on_shared_changed(self, name: str, _v) -> None:
        if name == "tanggal_h":
            self.tanggal_h = self.ctx.shared_h.h
            self._mark_or_refresh()
        elif name == "saldo_mode":
            self.saldo_sistem_mode = self.ctx.shared_saldo_mode.mode
            self._mark_or_refresh()
        elif name == "kategori":
            val = self.ctx.shared_kategori.value()
            if val != self._kategori_sel:
                self._kategori_sel = val
                i = self._cb_kategori.findData(val)
                if i >= 0:
                    self._cb_kategori.blockSignals(True)
                    self._cb_kategori.setCurrentIndex(i)
                    self._cb_kategori.blockSignals(False)
                self._mark_or_refresh()

    def _mark_or_refresh(self) -> None:
        if self.isVisible():
            self._refresh()
        else:
            self._dirty = True

    def _populate_kategori(self) -> None:
        self._cb_kategori.blockSignals(True)
        self._cb_kategori.clear()
        self._cb_kategori.addItem("Semua", None)
        if self.data is not None and "KATEGORI" in self.data.columns:
            for v in sorted({str(x) for x in
                             self.data["KATEGORI"].dropna()
                             if str(x).strip()}):
                self._cb_kategori.addItem(v, v)
        self._cb_kategori.blockSignals(False)

    def _on_kategori(self, *_a) -> None:
        self._kategori_sel = self._cb_kategori.currentData()
        if self._kategori_sel:
            self.ctx.shared_kategori.set(self._kategori_sel)
        else:
            self._mark_or_refresh()

    def _on_header_filter(self, col: str, values) -> None:
        self._col_sel[col] = values
        self._apply_filters()

    def _reset_filter(self) -> None:
        self._col_sel = {}
        self._kategori_sel = None
        self._populate_kategori()
        self._apply_filters()

    # ------------------------------------------------------------
    def _refresh(self) -> None:
        if self._busy or self.data is None or self.data.empty:
            return
        self._busy = True
        data, h = self.data, self.tanggal_h
        ss_map, ss_mode = self.saldo_sistem_map, self.saldo_sistem_mode
        harga_map, konversi_map = self.harga_map, self.konversi_map
        _row_build = TkRadar._row_build
        from src.ui.nominal_common import lookup_harga_pair

        def work():
            anoms = detect_shift_anomalies(
                data, h, saldo_sistem_map=ss_map,
                saldo_sistem_mode=ss_mode)
            so_map, sa_map, dv_map = _pair_series_maps(data, h)
            kat_map = _pair_kategori_map(data)
            rows = []
            for rec in anoms.to_dict("records"):
                harga = None
                if harga_map:
                    harga = lookup_harga_pair(
                        harga_map, konversi_map,
                        str(rec.get("barang")), str(rec.get("satuan")))[0]
                rows.append(_row_build(self, rec, harga, h,
                                       so_map, sa_map, dv_map, kat_map))
            return {"rows": rows}

        def done(payload):
            self._busy = False
            self._rows_all = payload["rows"]
            self._apply_filters()
            if self._on_count_cb is not None:
                try:
                    self._on_count_cb(len(self._rows_all))
                except Exception:
                    pass

        def on_fail(msg, _tb):
            self._busy = False
            self._footer.setText(f"⚠ Gagal menghitung radar: {msg}")

        from ..workers import FunctionWorker
        self._worker = FunctionWorker(work, parent=self)
        self._worker.done.connect(done)
        self._worker.failed.connect(on_fail)
        self._worker.finished.connect(self._worker.deleteLater)
        self._worker.start()

    def _apply_filters(self) -> None:
        rows = self._rows_all
        if self._kategori_sel:
            rows = [r for r in rows
                    if str(r.get("kategori", "")) == self._kategori_sel]
        for col, sel in self._col_sel.items():
            if sel is not None:
                rows = [r for r in rows
                        if str(r.get("disp", {}).get(col, "")) in
                        {str(x) for x in sel}]
        col_ids = [c[0] for c in COLUMNS]
        store = self.ctx.followup_store
        if not rows:
            self._table.model_().set_dataframe(
                pd.DataFrame(columns=col_ids + ["__iid"]))
            self._footer.setText(
                "0 anomali" + (" (terfilter)" if
                               (self._kategori_sel or self._col_sel)
                               else " terdeteksi"))
            return
        items = []
        for i, r in enumerate(rows):
            disp = r.get("disp", {})
            values = [disp.get(c, "") for c in col_ids]
            values[0] = "☑" if store.has(r.get("fp", "")) else "☐"
            items.append(("", f"row_{i}",
                          {"values": values, "tags": ()}))
        df, _iids = payload_to_df(items, col_ids)
        model = self._table.model_()
        model.set_row_key_column("__iid")

        def _row_colors(rec: dict):
            iid = str(rec.get("__iid", ""))
            try:
                idx = int(iid.split("_")[1])
            except (ValueError, IndexError):
                return (None, None)
            if 0 <= idx < len(rows):
                return (_CAUSE_FG.get(rows[idx].get("cause_tag")), None)
            return (None, None)

        model.set_row_colors(_row_colors)

        def _heat(value, colname):
            if colname == "Rasio":
                return _rasio_heat(value)
            return None

        model.set_heat_map(_heat)
        model.set_numeric_columns(["Tanggal Kejadian", "Durasi",
                                   "Rasio", "Deviasi"])
        self._table.set_dataframe(
            df, sort_desc="Rasio", narrow_hide=["Penyebab"])
        self._footer.setText(
            f"{len(rows)} anomali · dobel-klik baris = detail pasangan "
            "(⚑ tanggal kejadian ditandai)")
        self._rows_shown = rows

    # ------------------------------------------------------------
    def _on_check_toggled(self, row: int, checked: bool, _k) -> None:
        model = self._table.model_()
        df = model.dataframe
        rows = getattr(self, "_rows_shown", self._rows_all)
        if df.empty or not (0 <= row < len(rows)):
            return
        r = rows[row]
        store = self.ctx.followup_store
        snap = r.get("snap")
        fp = r.get("fp")
        if snap is None or not fp:
            return
        if checked:
            store.toggle(fp, snap)
        else:
            from ..widgets import ask_yes_no as _ask
            if not _ask(self, "Keluarkan dari daftar Follow Up?",
                        "Keluarkan baris ini dari daftar ☑ Follow Up?\n\n"
                        f"Resto : {snap.get('resto', '')}\n"
                        f"Barang : {snap.get('barang', '')}"):
                model.set_check_state(row, True)
                return
            store.toggle(fp, snap)

    def _on_followup_changed(self) -> None:
        # ✓ lintas-tab: cukup re-apply filter (nilai ☑ dibaca store saat
        # build baris — parity _refresh_check_cells Tk)
        if self._rows_all:
            self._apply_filters()

    def _on_double(self, rec: dict) -> None:
        rows = getattr(self, "_rows_shown", self._rows_all)
        iid = str(rec.get("__iid", ""))
        try:
            idx = int(iid.split("_")[1])
        except (ValueError, IndexError):
            return
        if not (0 <= idx < len(rows)):
            return
        r = rows[idx]
        data = self.data
        if data is None:
            return
        from .deviasi_view import show_deviasi_popup_qt
        show_deviasi_popup_qt(
            self.window(), data, str(r["rec"].get("barang", "")),
            str(r["rec"].get("resto", "")),
            satuan=str(r["rec"].get("satuan", "")) or None,
            h=self.tanggal_h,
            saldo_sistem_map=self.saldo_sistem_map,
            saldo_sistem_mode=self.saldo_sistem_mode,
            mark_tgl=r["rec"].get("tgl_shift"),
            cek_text=None)
