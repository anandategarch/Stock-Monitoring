"""views/followup_view.py — tab ☑ Follow Up (PySide6).

Sumber data = FollowUpStore (followup.json — persist antar sesi).
Nilai baris via method Tk-shared ``_fu_row_values`` (engine pattern —
format identik file sample user). Ekspor/impor = store.export_xlsx /
import_xlsx (murni).
"""
from __future__ import annotations

import logging

from PySide6.QtWidgets import (
    QFileDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from src.ui.followup_view import COLUMNS
from src.ui.followup_view import FollowUpView as TkFollowUp

from ..widgets import (
    Card, DataTable, EmptyState, ask_yes_no, busy_feedback, icon_header,
)
from .common import payload_to_df

_LOG = logging.getLogger("stock_monitoring.ui_qt.followup")


class _FuEngine:
    """Method/format Tk-shared (murni pandas — tanpa widget)."""

    _fu_row_values = TkFollowUp._fu_row_values
    _fu_num = staticmethod(TkFollowUp._fu_num)
    _fu_pct = staticmethod(TkFollowUp._fu_pct)
    _fu_isblank = staticmethod(TkFollowUp._fu_isblank)
    COLUMNS = COLUMNS

    def __init__(self, store) -> None:
        self.store = store


class FollowUpViewQt(QWidget):

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.engine = _FuEngine(ctx.followup_store)
        self._col_sel: dict[str, list | None] = {}
        self._dirty = False

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)
        card = Card()
        cl = card._lay
        cl.addWidget(icon_header(
            "Daftar Follow Up", "check_circle",
            tooltip="Baris tercentang ✓ dari tab Deviasi/Radar — "
                    "tersimpan di followup.json antar sesi"))
        row = QHBoxLayout()
        self._lbl = QLabel("0 baris.")
        self._lbl.setObjectName("hint")
        row.addWidget(self._lbl, 1)
        self._btn_export = QPushButton("💾 Export Excel")
        self._btn_export.clicked.connect(self._on_export)
        row.addWidget(self._btn_export)
        self._btn_import = QPushButton("📥 Impor Excel")
        self._btn_import.clicked.connect(self._on_import)
        row.addWidget(self._btn_import)
        self._btn_clear = QPushButton("Kosongkan")
        self._btn_clear.setObjectName("danger")
        self._btn_clear.clicked.connect(self._on_clear)
        row.addWidget(self._btn_clear)
        cl.addLayout(row)
        self._table = DataTable()
        model = self._table.model_()
        model.set_check_column("✓")
        model.set_row_key_column("__iid")
        model.check_toggled.connect(self._on_check_toggled)
        self._table.double_clicked.connect(self._on_double)
        self._table.setup_header_filters(
            [c[0] for c in self.engine.COLUMNS if c[0] != "✓"],
            self._on_header_filter, lambda c: self._col_sel.get(c))
        cl.addWidget(self._table, 1)
        root.addWidget(card, 1)
        self._empty = EmptyState(
            "Belum ada baris Follow Up",
            "Centang kolom ✓ di tab 📦 Deviasi GR / 🧩 PCS / 🚨 Radar "
            "untuk memantau pasangan barang-resto.",
            cta_text="📥 Impor Excel Follow Up",
            cta_cb=self._on_import)
        root.addWidget(self._empty, 1)
        ctx.followup_changed.connect(self._on_store_changed)
        ctx.data_ready.connect(lambda: self._mark())

    # ------------------------------------------------------------
    def on_shown(self) -> None:
        if self._dirty:
            self._dirty = False
            self._refresh()

    def _mark(self) -> None:
        if self.isVisible():
            self._refresh()
        else:
            self._dirty = True

    def _on_store_changed(self) -> None:
        self._mark()

    # ------------------------------------------------------------
    def _refresh(self) -> None:
        store = self.engine.store
        rows = list(store.rows.values())
        if not rows:
            self._empty.show()
            return
        self._empty.hide()
        col_ids = [c[0] for c in self.engine.COLUMNS]
        items = []
        fp_iid = {}
        for i, snap in enumerate(rows):
            info = store.resolved.get(snap.get("fp", ""), {})
            values = self.engine._fu_row_values(snap, bool(info), info)
            items.append(("", f"row_{i}", {"values": values, "tags": ()}))
            fp_iid[f"row_{i}"] = snap.get("fp", "")
        df, _iids = payload_to_df(items, col_ids)
        df["__fp"] = [fp_iid.get(i, "") for i in df["__iid"]]
        model = self._table.model_()
        model.set_row_key_column("__iid")
        # filter ⧩ lokal
        for col, sel in self._col_sel.items():
            if col in df.columns and sel is not None:
                df = df[df[col].astype(str).isin([str(x) for x in sel])]
        model.set_numeric_columns(
            [c for c in col_ids if c not in
             ("✓", "Resto", "Nama Barang", "Keterangan", "Asal",
              "Status TL", "PIC", "Ditambahkan", "Cek FU")])
        self._table.set_dataframe(df, narrow_hide=["SO", "DEVIASI"])
        self._lbl.setText(f"{len(df)} baris.")
        self._btn_export.setEnabled(bool(len(df)))

    def _on_check_toggled(self, row: int, checked: bool, _k) -> None:
        """Lepas ✓ di sini = keluarkan dari daftar (parity Tk)."""
        model = self._table.model_()
        df = model.dataframe
        if df.empty or "__fp" not in df.columns:
            return
        fp = str(df.iat[row, list(df.columns).index("__fp")])
        store = self.engine.store
        if not fp:
            return
        snap = store.rows.get(fp)
        if snap is None:
            return
        if not checked:
            ok = ask_yes_no(
                self, "Keluarkan dari daftar Follow Up?",
                "Keluarkan baris ini dari daftar ☑ Follow Up?\n\n"
                f"Resto : {snap.get('resto', '')}\n"
                f"Barang : {snap.get('barang', '')}\n\n"
                "Daftar yang terhapus masih bisa dipulihkan lewat "
                "📥 Impor Excel (bila ada file export).")
            if not ok:
                model.set_check_state(row, True)
                return
        store.toggle(fp, snap)

    def _on_double(self, rec: dict) -> None:
        """Double-click baris → popup detail deviasi (parity Tk)."""
        fp = str(rec.get("__fp", ""))
        snap = self.engine.store.rows.get(fp)
        if snap is None:
            return
        data = self.ctx.append1_df
        if data is None:
            return
        from .deviasi_view import show_deviasi_popup_qt
        show_deviasi_popup_qt(
            self.window(), data,
            str(snap.get("barang", "")), str(snap.get("resto", "")),
            satuan=str(snap.get("satuan", "")) or None,
            h=snap.get("h"), cek_text=str(snap.get("cek", "")) or None)

    def _on_header_filter(self, col: str, values) -> None:
        self._col_sel[col] = values
        self._refresh()

    # ------------------------------------------------------------
    def _on_export(self) -> None:
        store = self.engine.store
        if not store.rows:
            return
        path, _f = QFileDialog.getSaveFileName(
            self, "Export Follow Up", "follow_up.xlsx",
            "Excel Workbook (*.xlsx)")
        if not path:
            return
        with busy_feedback(self.ctx.set_status, "Export Follow Up"):
            try:
                msg = store.export_xlsx(path)
                self.ctx.log(f"☑ Follow Up export: {msg}")
                self.ctx.set_status(f"✓ Export Follow Up: {msg}", "done")
            except Exception as e:
                self.ctx.log(f"⚠ Export Follow Up gagal: {e}")
                self.ctx.set_status(f"⚠ Export gagal: {e}", "error")

    def _on_import(self) -> None:
        path, _f = QFileDialog.getOpenFileName(
            self, "Impor File Export Follow Up", "",
            "Excel Workbook (*.xlsx)")
        if not path:
            return
        with busy_feedback(self.ctx.set_status, "Impor Follow Up"):
            try:
                result = self.engine.store.import_xlsx(path)
                n = result.get("n", 0) if isinstance(result, dict) else 0
                self.ctx.log(f"☑ Follow Up impor: {n} baris")
                self.ctx.set_status(f"✓ Impor {n} baris follow up",
                                    "done")
            except Exception as e:
                self.ctx.log(f"⚠ Impor Follow Up gagal: {e}")
                self.ctx.set_status(f"⚠ Impor gagal: {e}", "error")

    def _on_clear(self) -> None:
        store = self.engine.store
        if not store.rows:
            return
        if not ask_yes_no(
                self, "Kosongkan daftar?",
                f"Kosongkan SELURUH {len(store.rows)} baris follow up?\n"
                "Tindakan ini tidak bisa dibatalkan (pulihkan via "
                "impor bila ada file export)."):
            return
        store.clear()
        self.ctx.set_status("Daftar Follow Up dikosongkan", "info")
