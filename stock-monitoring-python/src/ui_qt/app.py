"""app.py — MainWindow PySide6 Stock Monitoring (adaptasi Waste app.py).

10 tab (urutan + label persis Tk lama): ⚙️ Config · 🚀 Proses · 🧮 Pivot
Table · 📦 Deviasi GR · 🧩 Deviasi PCS · 🚨 Radar Anomali · 📤 Rekap
Selisih IN · 💰 Nominal Deviasi · ☑ Follow Up · 🛒 Rincian PO.
Toolbar: ↻ Refresh Sumber · 💾 Export Excel. Status bar + zoom badge.
"""
from __future__ import annotations

import logging
import sys
import traceback

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QMainWindow,
    QMessageBox,
    QStatusBar,
    QTabWidget,
    QWidget,
)

from .icons import make_qicon
from .shared import APP_TITLE, APP_VERSION
from .state import AppContext, load_config_or_none
from .theme import QSS
from .views.anomali_radar_view import AnomaliRadarViewQt
from .views.config_view import ConfigViewQt
from .views.deviasi_view import DeviasiViewQt
from .views.followup_view import FollowUpViewQt
from .views.in_selisih_view import InSelisihViewQt
from .views.nominal_view import NominalViewQt
from .views.pivot_view import PivotViewQt
from .views.process_view import ProcessViewQt
from .views.rincian_po_view import RincianPoViewQt
from .zoom import ZoomManager

_LOG = logging.getLogger("stock_monitoring.ui_qt")

_TABS = [
    ("⚙️ Config", "config"),
    ("🚀 Proses", "proses"),
    ("🧮 Pivot Table", "pivot"),
    ("📦 Deviasi GR", "dev_gr"),
    ("🧩 Deviasi PCS", "dev_pcs"),
    ("🚨 Radar Anomali", "radar"),
    ("📤 Rekap Selisih IN", "in_selisih"),
    ("💰 Nominal Deviasi", "nominal"),
    ("☑ Follow Up", "followup"),
    ("🛒 Rincian PO", "rincian"),
]


class MainWindow(QMainWindow):

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(
            f"{APP_TITLE} v{APP_VERSION} — Python/Qt Edition")
        self.resize(1280, 760)
        self.setMinimumSize(1020, 700)

        cfg = load_config_or_none()
        self.ctx = AppContext(cfg, self)
        if cfg is None:
            QMessageBox.warning(
                self, "Config",
                "config.json tidak valid/belum diisi. Isi RootPath di "
                "tab ⚙️ Config lalu simpan.")

        self._build_toolbar()
        self._build_tabs()
        self._build_statusbar()
        self._wire_ctx()

        self._zoom = ZoomManager(QApplication.instance(), self)
        from PySide6.QtGui import QShortcut
        for seq, fn in (("Ctrl++", self._zoom_in),
                        ("Ctrl+=", self._zoom_in),
                        ("Ctrl+-", self._zoom_out),
                        ("Ctrl+0", self._zoom_reset)):
            sc = QShortcut(QKeySequence(seq), self)
            sc.activated.connect(fn)

    # ------------------------------------------------------------
    def _build_toolbar(self) -> None:
        bar = self.addToolBar("Utama")
        bar.setMovable(False)
        bar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        title = QLabel(f"📊 Stock Monitoring  v{APP_VERSION}")
        title.setStyleSheet(
            "color: #f1f5f9; font-weight: 700; background: transparent;"
            " border: none; padding: 0 8px;")
        bar.addWidget(title)
        sp = QWidget()
        sp.setSizePolicy(sp.sizePolicy().Policy.Expanding,
                         sp.sizePolicy().Policy.Preferred)
        bar.addWidget(sp)
        self._act_refresh = QAction(
            make_qicon("refresh", 16, "#f1f5f9"), "↻ Refresh Sumber", self)
        self._act_refresh.triggered.connect(self._on_refresh_sources)
        bar.addAction(self._act_refresh)
        self._act_export = QAction(
            make_qicon("save", 16, "#f1f5f9"), "💾 Export Excel", self)
        self._act_export.setEnabled(False)
        self._act_export.setShortcut(QKeySequence("Ctrl+E"))
        self._act_export.triggered.connect(self._on_export)
        bar.addAction(self._act_export)

    def _build_tabs(self) -> None:
        self._tabs = QTabWidget(self)
        self._tabs.setElideMode(Qt.TextElideMode.ElideRight)
        self._tabs.setUsesScrollButtons(True)
        ctx = self.ctx
        self._views: dict[str, QWidget] = {
            "config": ConfigViewQt(ctx),
            "proses": ProcessViewQt(ctx),
            "pivot": PivotViewQt(ctx),
            "dev_gr": DeviasiViewQt(ctx, satuan_mode="GR"),
            "dev_pcs": DeviasiViewQt(ctx, satuan_mode="PCS",
                                     h_editable=False),
            "radar": AnomaliRadarViewQt(
                ctx, on_count_changed=self._update_radar_badge),
            "in_selisih": InSelisihViewQt(ctx),
            "nominal": NominalViewQt(ctx),
            "followup": FollowUpViewQt(ctx),
            "rincian": RincianPoViewQt(ctx),
        }
        for label, key in _TABS:
            self._tabs.addTab(self._views[key], label)
        self._tabs.currentChanged.connect(self._on_tab_changed)
        self.setCentralWidget(self._tabs)
        # callback lintas-view (EmptyState CTA 'Jalankan Pipeline')
        self.ctx.go_to_tab = self._go_tab
        # shortcut Ctrl+1..9/0
        for i, (label, _k) in enumerate(_TABS):
            act = QAction(f"Pindah ke {label}", self)
            seq = f"Ctrl+{i + 1}" if i < 8 else ("Ctrl+9" if i == 8
                                                 else "Ctrl+0")
            act.setShortcut(QKeySequence(seq))
            act.setProperty("tab_index", i)
            act.triggered.connect(self._on_tab_shortcut)
            self.addAction(act)
        self._update_followup_badge()

    def _build_statusbar(self) -> None:
        sb = QStatusBar()
        self._lbl_status = QLabel("Siap.")
        sb.addWidget(self._lbl_status, 1)
        self._lbl_perm = QLabel(f"v{APP_VERSION} · Qt Edition")
        sb.addPermanentWidget(self._lbl_perm)
        self.setStatusBar(sb)

    def _wire_ctx(self) -> None:
        self.ctx.status.connect(self._on_status)
        self.ctx.data_ready.connect(self._on_data_ready)
        self.ctx.followup_changed.connect(self._update_followup_badge)

    # ------------------------------------------------------------
    def _on_tab_changed(self, _idx: int) -> None:
        w = self._tabs.currentWidget()
        fn = getattr(w, "on_shown", None)
        if callable(fn):
            try:
                fn()
            except Exception:
                _LOG.exception("Render tab gagal")
                self.ctx.set_status("⚠ Render tab gagal (lihat log)",
                                    "error")

    def _go_tab(self, key: str) -> None:
        """Pindah tab by-key (dipakai CTA EmptyState 'Jalankan Pipeline'
        + auto-switch pasca pipeline — parity Tk notebook.select)."""
        for i, (_label, k) in enumerate(_TABS):
            if k == key:
                self._tabs.setCurrentIndex(i)
                return

    def _on_tab_shortcut(self, _checked: bool = False) -> None:
        idx = self.sender().property("tab_index")
        if isinstance(idx, int):
            self._tabs.setCurrentIndex(idx)

    def _on_status(self, text: str, kind: str) -> None:
        colors = {"done": "#16a34a", "error": "#dc2626"}
        self._lbl_status.setStyleSheet(
            f"color: {colors.get(kind, '#64748b')}; border: none;")
        self._lbl_status.setText(text)

    def _on_data_ready(self) -> None:
        df = self.ctx.append1_df
        self._act_export.setEnabled(self._any_export_data())
        # auto-resolve follow up pasca pipeline (parity Tk)
        try:
            resolved = self.ctx.followup_store.auto_resolve_pending(df)
            if resolved:
                self.ctx.log(f"☑ Auto-resolve {len(resolved)} follow up "
                             "yang deviasinya sudah normal")
        except Exception:
            _LOG.debug("auto_resolve gagal", exc_info=True)
        # AUDIT FIX (parity Tk): pindah ke tab 🧮 Pivot setelah pipeline
        # selesai (notebook.select(tab_pivot) Tk).
        self._go_tab("pivot")

    def _any_export_data(self) -> bool:
        """Parity Tk _export_excel guard: salah satu dari 4 dataset."""
        for dfk in (self.ctx.append1_df, self.ctx.rincian_po_df,
                    self.ctx.in_detail_df,
                    (self.ctx.audit_result or {}).get("df")):
            if dfk is not None and not dfk.empty:
                return True
        return False

    def _update_followup_badge(self) -> None:
        n = self.ctx.followup_count()
        idx = next(i for i, (_l, k) in enumerate(_TABS)
                   if k == "followup")
        self._tabs.setTabText(idx, f"☑ Follow Up ({n})")

    def _update_radar_badge(self, n: int) -> None:
        idx = next(i for i, (_l, k) in enumerate(_TABS) if k == "radar")
        # badge disembunyikan saat 0 (parity Tk _set_tab_label)
        self._tabs.setTabText(
            idx, "🚨 Radar Anomali" if not n
            else f"🚨 Radar Anomali ({n})")

    # ------------------------------------------------------------
    def _on_refresh_sources(self) -> None:
        """Refresh sumber: invalidasi read-cache pipeline lalu re-run."""
        from PySide6.QtWidgets import QMessageBox
        if self.ctx.is_running:
            QMessageBox.information(
                self, "Refresh Sumber",
                "Pipeline sedang berjalan — tunggu selesai dulu.")
            return
        try:
            from src.pipeline import helpers
            for fn_name in ("clear_read_cache", "invalidate_read_cache"):
                fn = getattr(helpers, fn_name, None)
                if callable(fn):
                    fn()
                    break
        except Exception:
            _LOG.debug("clear read-cache gagal", exc_info=True)
        reply = QMessageBox.question(
            self, "Refresh Sumber",
            "Cache baca file sumber dibersihkan. Jalankan pipeline "
            "ulang sekarang?")
        if reply == QMessageBox.StandardButton.Yes:
            self._views["proses"]._start()

    def _on_export(self) -> None:
        """Export app-level — PARITY PENUH Tk _export_excel (dulu hanya
        2 sheet): PIVOT (pertama) · Append1 · Rincian PO (+Nama Resto) ·
        Rincian IN · Laporan Deviasi (Audit) ('25\u2022' + legend) —
        tulis tmp + os.replace atomik, di worker thread."""
        if not self._any_export_data():
            QMessageBox.information(
                self, "Export", "Belum ada data — jalankan pipeline dulu.")
            return
        from datetime import datetime

        from PySide6.QtWidgets import QFileDialog
        stamp = datetime.now().strftime("%Y%m%d_%H%M")
        path, _f = QFileDialog.getSaveFileName(
            self, "Export Excel",
            f"stock_monitoring_{stamp}.xlsx",
            "Excel Workbook (*.xlsx)")
        if not path:
            return
        self._run_export_to(path)

    def _run_export_to(self, path: str) -> None:
        """Jalankan export ke ``path`` (dipisah dari _on_export supaya
        test_ui_qt bisa memverifikasi export TANPA modal QFileDialog —
        perilaku identik)."""
        import os

        from .workers import FunctionWorker
        ctx = self.ctx
        append1_df = ctx.append1_df
        rincian_po_df = ctx.rincian_po_df
        in_detail_df = ctx.in_detail_df
        audit_df = ((ctx.audit_result or {}).get("df")
                    if ctx.audit_result else None)
        tmp_path = path + ".tmp.xlsx"

        def work():
            import contextlib

            import pandas as pd

            from src.ui.export_sheets import (
                add_pivot_sheet,
                tgl_label,
            )
            from src.ui.rincian_po_view import _resto_name
            _ok = False
            try:
                with pd.ExcelWriter(tmp_path, engine="openpyxl") as wr:
                    # sheet PIVOT ditulis DULU → tab pertama (parity Tk)
                    add_pivot_sheet(wr, append1_df)
                    if append1_df is not None and not append1_df.empty:
                        append1_df.to_excel(wr, sheet_name="Append1",
                                            index=False)
                    if rincian_po_df is not None \
                            and not rincian_po_df.empty:
                        po_export = rincian_po_df.copy()
                        nama_resto = (po_export["Cabang PO"].map(_resto_name)
                                      if "Cabang PO" in po_export.columns
                                      else "")
                        po_cols = list(po_export.columns)
                        pos = (po_cols.index("Tanggal") + 1
                               if "Tanggal" in po_cols else 0)
                        po_export.insert(pos, "Nama Resto", nama_resto)
                        po_export.to_excel(wr, sheet_name="Rincian PO",
                                           index=False)
                    if in_detail_df is not None \
                            and not in_detail_df.empty:
                        in_detail_df.to_excel(wr, sheet_name="Rincian IN",
                                              index=False)
                    if audit_df is not None and not audit_df.empty:
                        _aud = audit_df.copy()
                        _aud_lalu = False
                        if "Tanggal" in _aud.columns:
                            _aud["Tanggal"] = _aud["Tanggal"].map(tgl_label)
                            _aud_lalu = any(
                                str(v).endswith("\u2022")
                                for v in _aud["Tanggal"])
                        _aud.to_excel(
                            wr, sheet_name="Laporan Deviasi (Audit)",
                            index=False)
                        if _aud_lalu:
                            with contextlib.suppress(Exception):
                                from openpyxl.styles import Font as _OF
                                _ws = wr.sheets[
                                    "Laporan Deviasi (Audit)"]
                                _c = _ws.cell(
                                    row=len(_aud) + 3, column=1,
                                    value="• = tanggal bulan lalu")
                                _c.font = _OF(italic=True,
                                              color="FF64748B")
                os.replace(tmp_path, path)
                _ok = True
                return {"path": path, "n": (
                    0 if append1_df is None else len(append1_df))}
            finally:
                if not _ok:
                    with contextlib.suppress(OSError):
                        os.unlink(tmp_path)

        def done(res):
            self.ctx.set_status(
                f"✓ Export selesai → {res['path']}", "done")
            self.ctx.log(f"💾 Export Excel → {res['path']}")

        def on_fail(msg, _tb):
            locked = "Permission denied" in msg or "being used" in msg
            if locked:
                QMessageBox.warning(
                    self, "Export",
                    "File sedang dibuka di Excel — tutup dulu lalu "
                    f"ulangi.\n\n{msg}")
            else:
                QMessageBox.warning(self, "Export",
                                    f"Export gagal:\n{msg}")
            self.ctx.set_status(f"⚠ Export gagal: {msg}", "error")

        self._export_worker = FunctionWorker(work, parent=self)
        self._export_worker.done.connect(done)
        self._export_worker.failed.connect(on_fail)
        self._export_worker.finished.connect(
            self._export_worker.deleteLater)
        self._export_worker.start()

    # ------------------------------------------------------------
    def _zoom_in(self) -> None:
        self._zoom.zoom(1)

    def _zoom_out(self) -> None:
        self._zoom.zoom(-1)

    def _zoom_reset(self) -> None:
        self._zoom.reset()

    def closeEvent(self, event) -> None:
        # Sapu worker hidup (kontrak no-thread-leak — pola Waste)
        busy = []
        for key, view in self._views.items():
            for attr in ("_worker", "_export_worker"):
                w = getattr(view, attr, None)
                if w is not None and w.isRunning():
                    busy.append((key, w))
        for attr in ("_export_worker",):
            w = getattr(self, attr, None)
            if w is not None and w.isRunning():
                busy.append(("app", w))
        if busy:
            reply = QMessageBox.question(
                self, "Keluar",
                f"{len(busy)} pekerjaan background masih berjalan. "
                "Hentikan dan keluar?")
            if reply != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            for _k, w in busy:
                cancel = getattr(w, "cancel", None)
                if callable(cancel):
                    cancel()
                w.wait(5000)
        self.ctx.shutdown()
        super().closeEvent(event)


def _qt_excepthook(exc_type, exc_value, exc_tb) -> None:
    text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    _LOG.error("Unhandled exception:\n%s", text)
    sys.__excepthook__(exc_type, exc_value, exc_tb)


def main() -> int:
    logging.basicConfig(level=logging.INFO)
    sys.excepthook = _qt_excepthook
    app = QApplication(sys.argv)
    app.setStyleSheet(QSS)
    app.setApplicationName(APP_TITLE)
    win = MainWindow()
    win._zoom.set_level(80)   # default 80% (parity UI_ZOOM lama)
    win.show()
    return app.exec()
