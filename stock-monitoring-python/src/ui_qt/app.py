"""app.py — MainWindow PySide6 Stock Monitoring (adaptasi Waste app.py).

10 tab (urutan + label persis Tk lama): ⚙️ Config · 🚀 Proses · 🧮 Pivot
Table · 📦 Deviasi GR · 🧩 Deviasi PCS · 🚨 Radar Anomali · 📤 Rekap
Selisih IN · 💰 Nominal Deviasi · ☑ Follow Up · 🛒 Rincian PO.
Toolbar: ↻ Refresh Sumber · 💾 Export Excel. Status bar + zoom badge.

SMOKE TEST MODE (v3.23.0): env ``SM_SMOKE_TEST=1`` → ``main()`` menjalankan
startup-validate-shutdown otomatis (lihat ``_smoke_test_mode``) — dipakai
untuk menguji BINARY hasil PyInstaller (build_exe.py / CI Windows): 10 tab
di-init + on_shown, seluruh dependensi pipeline di-import, config/settings/
followup terbaca, runtime dir writable, crash.log kosong, close bersih.
Perilaku normal (tanpa env) TIDAK tersentuh.
"""
from __future__ import annotations

import logging
import os
import sys
import time
import traceback

from PySide6.QtCore import QCoreApplication, QRect, Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QMainWindow,
    QMessageBox,
    QStatusBar,
    QTabWidget,
    QToolButton,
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
from .widgets import (
    DataTable,
    close_active_find_popup,
    open_table_find,
)
from .zoom import DEFAULT_PCT, MAX_PCT, MIN_PCT, ZoomManager

_LOG = logging.getLogger("stock_monitoring.ui_qt")

# v3.23.0 — SMOKE TEST MODE (env SM_SMOKE_TEST=1): startup-validate-
# shutdown otomatis TANPA display/interaksi (dipakai packaged binary
# smoke test build_exe.py + CI Windows — quality gate P0 "EXE harus
# diuji, bukan sekadar ter-build"). Detail: _smoke_test_mode().
_SMOKE = bool(os.environ.get("SM_SMOKE_TEST"))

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
        # v3.23.6 — AUDIT DPI: minimum lama 1020×700 TIDAK muat di area
        # kerja laptop 1366×768 @125% (±1092×583 setelah taskbar) →
        # window terpaksa lebih tinggi dari layar → statusbar & dasar
        # tabel TERPOTONG. Diturunkan ke 760×520 (semua baris filter kini
        # me-wrap via FlowLayout + tab ⚙️ Config discroll → aman sempit);
        # ukuran awal di-clamp ke QScreen.availableGeometry saat show.
        self.setMinimumSize(760, 520)

        cfg = load_config_or_none()
        self.ctx = AppContext(cfg, self)
        if cfg is None and not _SMOKE:
            # Smoke mode: dialog modal akan menggantung proses headless —
            # kegagalan config tetap TERCATAT sebagai check FAIL di laporan
            # smoke (config_read), bukan dialog.
            QMessageBox.warning(
                self, "Config",
                "config.json tidak valid/belum diisi. Isi RootPath di "
                "tab ⚙️ Config lalu simpan.")

        self._build_toolbar()
        self._build_tabs()
        self._build_statusbar()
        self._wire_ctx()

        self._zoom = ZoomManager(QApplication.instance(), self)
        # v3.23.7 — task §2: kontrol zoom TOOLBAR [−][70%][+][Reset];
        # label & status enable disinkronkan dari signal ``changed``
        # (dipancarkan setiap level berubah, termasuk apply startup 70%).
        self._zoom.changed.connect(self._on_zoom_changed)
        self._on_zoom_changed(self._zoom.pct())
        from PySide6.QtGui import QShortcut
        for seq, fn in (("Ctrl++", self._zoom_in),
                        ("Ctrl+=", self._zoom_in),
                        ("Ctrl+-", self._zoom_out),
                        ("Ctrl+0", self._zoom_reset)):
            sc = QShortcut(QKeySequence(seq), self)
            sc.activated.connect(fn)
        # v3.23.31 — SHORTCUT GLOBAL Ctrl+F: buka popup Cari utk tabel
        # tab AKTIF (pivot dua-pane = kedua pane; nominal = sub-tab
        # aktif). Dibuat SEKALI di sini (bukan per-view/per-tombol) —
        # tak ada koneksi ganda; tak bentrok Ctrl+E/Ctrl±/Ctrl+0/
        # Ctrl+1..9/0 yang sudah ada. Dokumentasi fitur sudah lama
        # menyebut Ctrl+F (parity Tk TreeFindPopup) — kini benar-benar
        # terpasang di UI produksi Qt.
        sc_find = QShortcut(QKeySequence("Ctrl+F"), self)
        sc_find.activated.connect(self._open_find_active_tab)

    # ------------------------------------------------------------
    # v3.23.6 — AUDIT DPI/window: area kerja layar aktual
    # ------------------------------------------------------------
    def _clamp_to_screen(self) -> None:
        """Jaga window di DALAM QScreen.availableGeometry() (taskbar/
        dock dikurangkan) — dijalankan saat show pertama & saat window
        pindah layar (per-monitor DPI berbeda ukuran kerja)."""
        handle = self.windowHandle()
        screen = handle.screen() if handle is not None else None
        if screen is None:
            screen = QApplication.primaryScreen()
        if screen is None:
            return
        avail = screen.availableGeometry()
        geo = self.geometry()
        w = min(geo.width(), avail.width())
        h = min(geo.height(), avail.height())
        x = min(max(geo.x(), avail.left()),
                avail.right() - w + 1)
        y = min(max(geo.y(), avail.top()),
                avail.bottom() - h + 1)
        if (x, y, w, h) != (geo.x(), geo.y(), geo.width(), geo.height()):
            self.setGeometry(QRect(x, y, w, h))

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._clamp_to_screen()
        # Pasang clamp ulang saat pindah layar (multi-monitor per-DPI).
        handle = self.windowHandle()
        if handle is not None and not getattr(self, "_scr_conn", False):
            handle.screenChanged.connect(lambda *_: self._clamp_to_screen())
            self._scr_conn = True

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
        # v3.23.7 — task §2: kontrol zoom ringkas [−][70%][+][Reset]
        # (Ctrl+wheel / Ctrl± / Ctrl+0 tetap berlaku). Desain ringkas:
        # tombol −/+ fixed sempit, label persen chip gelap tetap 52px
        # supaya angka tidak melompat; − disabled @70%, + disabled @200%.
        bar.addSeparator()
        self._btn_zoom_out = QToolButton(bar)
        self._btn_zoom_out.setText("−")
        self._btn_zoom_out.setFixedWidth(30)
        self._btn_zoom_out.setToolTip(
            "Perkecil tampilan 10% (Ctrl+− / Ctrl+scroll). "
            f"Batas bawah {MIN_PCT}%.")
        self._btn_zoom_out.clicked.connect(lambda: self._zoom.zoom(-1))
        bar.addWidget(self._btn_zoom_out)
        self._lbl_zoom = QLabel(f"{DEFAULT_PCT}%")
        self._lbl_zoom.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_zoom.setFixedWidth(52)
        self._lbl_zoom.setToolTip(
            "Tingkat zoom tampilan saat ini (70%–200%)")
        self._lbl_zoom.setStyleSheet(
            "color: #f1f5f9; background: #1e293b; border-radius: 6px;"
            " padding: 2px 4px; font-weight: 700; border: none;")
        bar.addWidget(self._lbl_zoom)
        self._btn_zoom_in = QToolButton(bar)
        self._btn_zoom_in.setText("+")
        self._btn_zoom_in.setFixedWidth(30)
        self._btn_zoom_in.setToolTip(
            "Perbesar tampilan 10% (Ctrl++ / Ctrl+scroll). "
            f"Batas atas {MAX_PCT}%.")
        self._btn_zoom_in.clicked.connect(lambda: self._zoom.zoom(1))
        bar.addWidget(self._btn_zoom_in)
        self._btn_zoom_reset = QToolButton(bar)
        self._btn_zoom_reset.setText("Reset")
        self._btn_zoom_reset.setToolTip(
            "Kembali ke zoom default 70% (Ctrl+0)")
        self._btn_zoom_reset.clicked.connect(lambda: self._zoom.reset())
        bar.addWidget(self._btn_zoom_reset)

    def _on_zoom_changed(self, pct: int) -> None:
        """Sinkron kontrol zoom toolbar dgn ZoomManager (label persen
        + status enable − / + sesuai batas MIN_PCT/MAX_PCT)."""
        self._lbl_zoom.setText(f"{pct}%")
        self._btn_zoom_out.setEnabled(pct > MIN_PCT)
        self._btn_zoom_in.setEnabled(pct < MAX_PCT)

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
        # v3.23.6 — busy-gate antrean defer_heavy: view yang sedang
        # compute (worker _busy) menahan pemuatan view berikutnya supaya
        # worker pandas tidak berebut GIL beramai-ramai (lihat state.py).
        self.ctx.defer_busy_probe = lambda: any(
            getattr(v, "_busy", False) for v in self._views.values())

    # ------------------------------------------------------------
    def _on_tab_changed(self, _idx: int) -> None:
        # v3.23.45 — AUDIT UX DEEP FIX P3: LIFECYCLE POPUP FIND saat
        # pindah TAB UTAMA (master-prompt §4). Dulu handler hanya
        # memanggil on_shown() — popup Ctrl+F dari tab LAMA tetap
        # terbuka & MENEMPEL di atas tab baru, masih menyasar tabel
        # tab lama (highlight + timer + target basi). Kini popup
        # aktif global DITUTUP SEBELUM tab baru dirender:
        #   • close() → closeEvent popup → _clear_all(): query,
        #     highlight (SEMUA tabel target lama — termasuk KEDUA
        #     pane pivot), state navigasi dibersihkan;
        #   • timer debounce/scan/rescan di-stop + generation guard
        #     dinaikkan (scan in-flight dibatalkan);
        #   • referensi _ACTIVE dilepas (tanpa popup yatim);
        #   • proteksi RuntimeError bila wrapper C++ popup sudah mati.
        # Tab baru bersih: Ctrl+F berikutnya membuka popup BARU utk
        # tabel tab AKTIF (pivot = kedua pane, nominal = sub-tab
        # aktif — _find_tables_active_tab tak berubah).
        close_active_find_popup()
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

    # ------------------------------------------------------------
    # v3.23.31 — Ctrl+F: popup Cari tabel tab aktif
    # ------------------------------------------------------------
    def _find_tables_active_tab(self) -> list:
        """Tabel target Find utk TAB AKTIF (Ctrl+F).

        Pivot dua-pane → KEDUA pane (nama + matriks — pencarian
        gabungan, mekanisme sama dgn tombol 🔍 Cari pivot). Nominal →
        tabel sub-tab AKTIF. Tab lain → tabel utama view. Tab tanpa
        tabel data (🚀 Proses) → []."""
        w = (self._tabs.currentWidget()
             if getattr(self, "_tabs", None) is not None else None)
        if w is None:
            return []
        # pivot dua-pane: kedua pane relevan
        tn = getattr(w, "_tbl_name", None)
        tm = getattr(w, "_tbl_main", None)
        if tn is not None and tm is not None:
            return [tn, tm]
        # nominal: sub-tab aktif (tiap halaman memuat satu tabel)
        sub = getattr(w, "_tabs", None)
        if sub is not None:
            page = sub.currentWidget()
            if page is not None:
                tbls = page.findChildren(DataTable)
                if tbls:
                    return tbls[:1]
        for attr in ("_table", "_kat_tbl", "_tbl1", "_tbl2", "_tbl3"):
            t = getattr(w, attr, None)
            if t is not None:
                return [t]
        return []

    def _open_find_active_tab(self) -> None:
        """Slot shortcut Ctrl+F — buka popup Find (mekanisme sama
        dgn tombol 🔍 Cari: open_table_find; single-active global)."""
        tables = self._find_tables_active_tab()
        if not tables:
            self.ctx.set_status(
                "Tab ini tidak memiliki tabel untuk dicari", "error")
            return
        open_table_find(tables)

    def _on_status(self, text: str, kind: str) -> None:
        colors = {"done": "#16a34a", "error": "#dc2626"}
        self._lbl_status.setStyleSheet(
            f"color: {colors.get(kind, '#64748b')}; border: none;")
        self._lbl_status.setText(text)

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

    def _on_data_ready_now(self) -> None:
        df = self.ctx.append1_df
        self._act_export.setEnabled(self._any_export_data())
        # auto-resolve follow up pasca pipeline (parity Tk)
        try:
            resolved = self.ctx.followup_store.auto_resolve_pending(df)
            if resolved:
                # v3.23.27 — log per-baris (parity Tk _auto_resolve_
                # followup): alasan kini bervariasi (deviasi hilang/0 /
                # SALDO SO berbeda) — sebut jujur per baris.
                self.ctx.log(
                    f"☑ Auto-resolve {len(resolved)} follow up — "
                    "kondisi selesai terpenuhi di data run ini "
                    "(deviasi hilang/0 atau saldo SO berbeda):")
                for fp, reason in resolved[:10]:
                    snap = self.ctx.followup_store.rows.get(fp, {})
                    self.ctx.log(
                        f"  · {snap.get('resto', '?')} · "
                        f"{snap.get('barang', '?')} — {reason}")
                if len(resolved) > 10:
                    self.ctx.log(
                        f"  … dan {len(resolved) - 10} baris lainnya")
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
        """v3.23.17 — Refresh sumber PER-FILE (user: "refresh sumber
        juga tidak bisa per file seperti dulu ya? atau cek barangkali
        ada bug karna ketika aku refresh tidak terjadi apa apa").

        AKAR BUG lama (Qt): (1) dialog per-file Tk v3.9.37 TIDAK pernah
        di-port — tombol ini hanya menebak nama fungsi cache
        ("clear_read_cache"/"invalidate_read_cache") yang TIDAK ADA di
        helpers (API asli: read_cache_invalidate) → getattr None →
        invalidasi TIDAK pernah terjadi senyap → re-run menyajikan
        CACHE LAMA → "tidak terjadi apa apa"; (2) kemampuan pilih file
        lenyap. Kini: dialog ↻ Refresh File Sumber port penuh (parity
        Tk) — centang file berubah sejak run terakhir, Refresh Terpilih
        (invalidasi selektif) / Refresh Semua, lalu re-run pipeline."""
        from PySide6.QtWidgets import QMessageBox
        if self.ctx.is_running:
            QMessageBox.information(
                self, "Refresh Sumber",
                "Pipeline sedang berjalan — tunggu selesai dulu.")
            return
        # gate config (parity Tk _refresh_dialog: config wajib ada &
        # terbaca — tanpa itu tak ada sumber utk discan)
        from src.config import Config

        from .shared import config_path as _cfg_path
        if not _cfg_path().exists():
            QMessageBox.critical(
                self, "Config Tidak Ada",
                f"config.json tidak ditemukan:\n{_cfg_path()}")
            return
        try:
            cfg = Config(str(_cfg_path()))
        except (OSError, ValueError, RuntimeError, KeyError) as exc:
            QMessageBox.critical(
                self, "Config Error",
                f"Tidak bisa membaca config.json:\n{exc}")
            return
        try:
            from .refresh_sources import RefreshSourcesDialog
            RefreshSourcesDialog(
                self, cfg,
                # basis flag "● berubah" = waktu MULAI run terakhir
                # (v3.14.1 FIX S-18 — bukan waktu selesai); None bila
                # belum pernah run.
                last_run_at=getattr(self.ctx, "last_run_started_at",
                                    None),
                on_refresh=self._refresh_sources,
                can_refresh=self._can_refresh_now).exec()
        except Exception as exc:  # defensive — dialog jangan matikan app
            QMessageBox.critical(
                self, "Refresh Sumber",
                f"Gagal membuka dialog:\n{exc}")

    def _can_refresh_now(self) -> bool:
        """Gate utk dialog ↻ Refresh (dicek SEBELUM cache diinvalidasi —
        audit 66 #4): pipeline hidup / masih menghentikan → False."""
        if self.ctx.is_running:
            return False
        proses = self._views.get("proses")
        return not (proses is not None and proses._worker is not None)

    def _refresh_sources(self, paths):
        """Invalidasi read-cache pipeline (None = SEMUA; list = TERPILIH)
        lalu jalankan ulang (parity Tk _refresh_sources v3.9.37 +
        guard audit 66 #4: cache TIDAK dibuang bila pipeline hidup)."""
        from PySide6.QtWidgets import QMessageBox

        from src.business.widgets_base import fmt_int_id
        from src.pipeline.helpers import read_cache_invalidate
        if self.ctx.is_running or not self._can_refresh_now():
            QMessageBox.information(
                self, "Sedang Berjalan",
                "Pipeline sedang berjalan — cache bacaan TIDAK dibuang "
                "dan refresh DIBATALKAN.\n\nTunggu hingga selesai atau "
                "klik Stop, lalu buka Refresh Sumber lagi.")
            return
        n = read_cache_invalidate(paths)
        if paths is None:
            self.ctx.log(
                f"\n[REFRESH] Cache baca dibuang SEMUA "
                f"({fmt_int_id(n)} entry) — semua file sumber dibaca "
                "ulang dari disk.")
        elif n:
            self.ctx.log(
                f"\n[REFRESH] {fmt_int_id(n)} bacaan file terpilih "
                "dibuang — file itu akan dibaca ulang dari disk.")
        else:
            self.ctx.log(
                "\n[REFRESH] File terpilih belum punya bacaan cache — "
                "akan dibaca saat pipeline berjalan.")
        self.ctx.set_status(
            "↻ Refresh sumber — membaca ulang file yang dipilih…",
            "running")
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
        # audit — cegah trigger GANDA: export sebelumnya masih hidup di
        # thread → hasilnya bisa saling menimpa / worker bocor. Cek
        # liveness (attr tak pernah dikosongkan setelah selesai — pola
        # config_view _worker dgn RuntimeError shiboken = "selesai").
        _w = getattr(self, "_export_worker", None)
        if _w is not None:
            try:
                _busy = bool(_w.isRunning())
            except RuntimeError:
                _busy = False
            if _busy:
                QMessageBox.information(
                    self, "Export",
                    "Pekerjaan export sebelumnya masih berjalan — "
                    "tunggu selesai dulu.")
                return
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

            from src.business.export_sheets import (
                add_pivot_sheet,
                tgl_label,
            )
            from src.business.rincian_po_engine import _resto_name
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
            # v3.23.46 — AUDIT DEEP FIX: Windows PermissionError dari
            # os.replace saat file dibuka Excel berteks "[WinError 5]
            # Access is denied: '...'" — TIDAK memuat "Permission
            # denied" (teks errno POSIX) / "being used" → pesan ramah
            # "tutup dulu Excel" tak pernah muncul di Windows (jalur
            # paling umum); user hanya dapat "Export gagal" generik.
            locked = ("Permission denied" in msg
                      or "being used" in msg
                      or "access is denied" in msg.lower())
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
        # Sapu worker hidup (kontrak no-thread-leak — pola Waste).
        # v3.23.0: worker yang sudah finished+deleteLater bisa SUDAH
        # terhapus C++ (shiboken) sementara referensi attr masih ada →
        # isRunning() raise RuntimeError — perlakukan sebagai "selesai".
        # audit — drain memakai processEvents (GUI hidup) → klik X LAGI
        # saat drain = closeEvent rekursif: abaikan (drain yang aktif
        # yang menuntaskan keluar).
        if getattr(self, "_closing_drain", False):
            event.ignore()
            return

        # v3.23.46 — AUDIT DEEP FIX: jendela NON-MODAL aktif (dialog
        # layar penuh TableFullscreenHost + popup Find Tool-window)
        # TIDAK ikut tertutup saat MainWindow ditutup → dialog layar
        # penuh tetap tampak & app.exec() tak pernah pulang (proses
        # zombie; ctx.shutdown() sudah jalan = app limbo hidup tanpa
        # pipeline). Tutup SEMUA host layar penuh + popup Find DI AWAL
        # closeEvent — _restore memulangkan tabel & layout SEBELUM
        # teardown; highlight/timer popup dibersihkan (kontrak lifecycle
        # v3.23.45 §C penuh di jalur keluar aplikasi).
        for view in self._views.values():
            host = getattr(view, "_fs_host", None)
            if host is not None:
                try:
                    if host.is_open():
                        host.close()
                except RuntimeError:
                    pass
        try:
            close_active_find_popup()
        except Exception:
            pass

        def _alive(w) -> bool:
            try:
                return bool(w.isRunning())
            except RuntimeError:
                return False

        busy = []
        for key, view in self._views.items():
            # v3.23.6 — _kat_worker: rows_4217 background (config card)
            for attr in ("_worker", "_export_worker", "_kat_worker"):
                w = getattr(view, attr, None)
                if w is not None and _alive(w):
                    busy.append((key, w))
            # v3.23.54 — pekerjaan snapshot Follow Up dari popup Nominal
            # adalah kumpulan worker, bukan worker compute view utama.
            for w in list(getattr(view, "_followup_workers", ()) or ()):
                if w is not None and _alive(w):
                    busy.append((key, w))
        for attr in ("_export_worker",):
            w = getattr(self, attr, None)
            if w is not None and _alive(w):
                busy.append(("app", w))
        if busy:
            reply = QMessageBox.question(
                self, "Keluar",
                f"{len(busy)} pekerjaan background masih berjalan. "
                "Hentikan dan keluar?")
            if reply != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self._closing_drain = True
            try:
                for _k, w in busy:
                    cancel = getattr(w, "cancel", None)
                    if callable(cancel):
                        cancel()
                # audit: drain worker dgn potongan wait+processEvents —
                # dulu w.wait(5000) mengabaikan return value: worker read
                # file besar (checkpoint hanya ANTAR bacaan file) bisa
                # masih hidup saat window dihancurkan → SIGABRT 'QThread:
                # Destroyed while thread is still running'. Potongan 200ms
                # + pump event menjaga GUI tetap hidup; batas total ±15s.
                deadline = time.monotonic() + 15.0
                for _k, w in busy:
                    while _alive(w):
                        if w.wait(200):
                            break
                        QCoreApplication.processEvents()
                        if time.monotonic() >= deadline:
                            break
                still = [_k for _k, w in busy if _alive(w)]
                if still:
                    _LOG.warning(
                        "closeEvent: worker %s masih hidup setelah drain "
                        "±15s — keluar DITOLAK (window tetap; coba tutup "
                        "lagi).", ", ".join(still))
                    QMessageBox.information(
                        self, "Keluar",
                        "Pekerjaan background masih berusaha berhenti.\n\n"
                        "Tunggu beberapa saat lalu tutup jendela lagi.")
                    event.ignore()
                    return
            finally:
                self._closing_drain = False
        self.ctx.shutdown()
        super().closeEvent(event)


def _qt_excepthook(exc_type, exc_value, exc_tb) -> None:
    text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    _LOG.error("Unhandled exception:\n%s", text)
    sys.__excepthook__(exc_type, exc_value, exc_tb)


# ============================================================
# v3.23.0 — SMOKE TEST MODE (packaged binary quality gate P0)
# ============================================================
def _crash_sig(p) -> tuple:
    """Signature crash.log ``(size, mtime_ns)`` — ``(0, 0)`` bila tak ada.

    v3.23.2: dipakai smoke untuk uji DELTA — crash.log basi dari run
    sebelumnya tidak lagi memicu false-positive "BARU tertulis".
    """
    try:
        st = p.stat()
        return (st.st_size, st.st_mtime_ns)
    except OSError:
        return (0, 0)


def _smoke_test_mode(app: QApplication, win: MainWindow) -> int:
    """Startup-validate-shutdown otomatis (env ``SM_SMOKE_TEST=1``).

    Quality gate P0 "build sukses ≠ aplikasi jalan": mode ini menjalankan
    ENTRY PRODUKSI (run_app.py → src.ui_qt.app.main) lalu memverifikasi
    TANPA interaksi user:

    1.  QApplication ter-inisialisasi (platform plugin hidup — offscreen
        di headless CI / windows di desktop).
    2.  MainWindow terbuat.
    3.  Seluruh 10 tab ter-inisialisasi (view sama persis dgn ``_views``).
    4.  Semua tab bisa ``on_shown()`` (jalur lazy-render + EmptyState)
        tanpa exception.
    5.  Seluruh dependensi pipeline Excel ter-import di konteks binary
        frozen (pandas · openpyxl · python-calamine · pyxlsb — membuktikan
        hiddenimports spec hidup, bukan cuma lolos analisis statis).
    6.  config.json terbaca valid (JSON) di app_base_dir().
    7.  settings.json / followup.json terbaca (bila ada — fresh install
        boleh belum ada).
    8.  followup.json roundtrip tulis non-destruktif (isi identik,
        jalur atomic os.replace — bila file belum ada: tulis tmp + hapus).
    9.  Direktori runtime (samping .exe) writable.
    10. Window tertutup bersih (close() → closeEvent → ctx.shutdown())
        TANPA dialog terkunci dan TANPA crash.log baru.

    Hasil ditulis ke file log (env ``SMOKE_LOG_PATH`` atau
    ``smoke_test.log`` di app_base_dir()) + ringkasan stdout; exit code
    0 = semua PASS, 1 = ada FAIL (CI gate). Perilaku normal (tanpa env)
    tidak tersentuh sama sekali.
    """
    import json
    from pathlib import Path

    from src.config import app_base_dir

    checks: list[tuple[str, bool, str]] = []

    def check(name: str, ok, detail: str = "") -> None:
        checks.append((name, bool(ok), str(detail)))

    base = Path(app_base_dir())

    # -- 1-2. QApplication + MainWindow --------------------------------
    check("qapp_init", app is not None,
          f"platform={app.platformName()} pid={os.getpid()}")
    check("mainwindow", isinstance(win, MainWindow),
          f"title={win.windowTitle()[:40]!r}")

    # -- 3. 10 tab ter-inisialisasi ------------------------------------
    n_tabs = win._tabs.count()
    check("tabs_count_10", n_tabs == len(_TABS), f"count={n_tabs}")
    for i, (_label, key) in enumerate(_TABS):
        w = win._views.get(key)
        check(f"tab_{key}", w is not None and win._tabs.widget(i) is w)

    # -- 4. on_shown semua tab (lazy render + EmptyState) ---------------
    err_shown: list[str] = []
    for _label, key in _TABS:
        w = win._views.get(key)
        fn = getattr(w, "on_shown", None)
        if not callable(fn):
            continue
        try:
            fn()
        except Exception as exc:
            err_shown.append(f"{key}: {exc}")
    check("views_on_shown_all", not err_shown,
          "; ".join(err_shown)[:300])

    # -- 5. dependensi pipeline ter-import di konteks frozen ------------
    err_imp: list[str] = []
    for mod in ("pandas", "openpyxl", "python_calamine", "pyxlsb"):
        try:
            __import__(mod)
        except Exception as exc:
            err_imp.append(f"{mod}: {exc}")
    check("imports_pipeline", not err_imp, "; ".join(err_imp)[:300])

    # -- 6. config.json --------------------------------------------------
    cfg_path = base / "config.json"
    cfg_ok, cfg_detail = False, str(cfg_path)
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        cfg_ok = isinstance(data, dict) and "RootPath" in data
        cfg_detail += f" RootPath={str(data.get('RootPath'))[:40]!r}"
    except Exception as exc:
        cfg_detail += f" error={exc}"
    check("config_read", cfg_ok, cfg_detail)

    # -- 7. settings.json / followup.json terbaca (opsional) -------------
    for name in ("settings.json", "followup.json"):
        p = base / name
        if not p.exists():
            check(f"{name.split('.')[0]}_read", True, "belum ada (fresh)")
            continue
        try:
            json.loads(p.read_text(encoding="utf-8"))
            check(f"{name.split('.')[0]}_read", True, str(p))
        except Exception as exc:
            check(f"{name.split('.')[0]}_read", False, f"{exc}")

    # -- 8. followup.json roundtrip NON-DESTRUKTIF ----------------------
    fu_path = base / "followup.json"
    fu_ok, fu_detail = False, ""
    try:
        if fu_path.exists():
            raw = fu_path.read_text(encoding="utf-8")
            tmp = fu_path.with_suffix(".json.smoketmp")
            tmp.write_text(raw, encoding="utf-8")
            os.replace(tmp, fu_path)  # jalur atomic yg dipakai app asli
            fu_ok = fu_path.read_text(encoding="utf-8") == raw
            fu_detail = "rewrite-identik via os.replace"
        else:
            tmp = base / "followup.smoketmp"
            tmp.write_text("{}", encoding="utf-8")
            tmp.unlink()
            fu_ok = True
            fu_detail = "tmp write+delete (fresh install)"
    except Exception as exc:
        fu_detail = f"{exc}"
    check("followup_rw", fu_ok, fu_detail)

    # -- 9. direktori runtime writable ----------------------------------
    wr_ok, wr_detail = False, str(base)
    try:
        tmp = base / ".smoke_write_test"
        tmp.write_text("ok", encoding="utf-8")
        tmp.unlink()
        wr_ok = True
    except Exception as exc:
        wr_detail += f" error={exc}"
    check("runtime_dir_writable", wr_ok, wr_detail)

    # -- 10. crash.log pra-close (startup sehat) -------------------------
    # v3.23.2 — uji DELTA (size+mtime_ns): crash.log BASI dari run sebelumnya
    # tetap di-flag di no_crash_log_startup, tapi TIDAK memicu false-positive
    # di no_crash_log_after_close (hanya file BARU/bertumbuh selama run ini).
    crash_path = base / "crash.log"
    crash_before = crash_path.exists()
    crash_sig_before = _crash_sig(crash_path)
    check("no_crash_log_startup", not crash_before,
          "ada crash.log dari run sebelumnya" if crash_before else "")

    # -- clean close ------------------------------------------------------
    close_ok = False
    try:
        win.close()          # → closeEvent → ctx.shutdown() flush followup
        app.processEvents()
        close_ok = not win.isVisible()
    except Exception as exc:
        _LOG.error("smoke: close gagal: %s", exc, exc_info=True)
    check("clean_close", close_ok)

    crash_sig_after = _crash_sig(crash_path)
    crash_new = (crash_sig_after != crash_sig_before)
    check("no_crash_log_after_close", not crash_new,
          "" if not crash_new else "crash.log BARU tertulis saat close!")

    # -- laporan ----------------------------------------------------------
    n_pass = sum(1 for _n, ok, _d in checks if ok)
    n_all = len(checks)
    lines = [
        f"SMOKE TEST {APP_TITLE} v{APP_VERSION}",
        f"frozen={bool(getattr(sys, 'frozen', False))} "
        f"platform={app.platformName()} python={sys.version.split()[0]}",
        "-" * 64,
    ]
    lines += [f"[{'OK' if ok else 'FAIL':4}] {name}"
              + (f" — {d}" if d else "")
              for name, ok, d in checks]
    lines += ["-" * 64, f"RESULT: {n_pass}/{n_all} "
              + ("PASS" if n_pass == n_all else "FAIL")]
    text = "\n".join(lines) + "\n"

    log_path = (Path(os.environ["SMOKE_LOG_PATH"])
                if os.environ.get("SMOKE_LOG_PATH") else base
                / "smoke_test.log")
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(text, encoding="utf-8")
    except OSError:
        print(text, end="")   # fallback: stdout saja
    print(text, end="")
    return 0 if n_pass == n_all else 1


def main() -> int:
    logging.basicConfig(level=logging.INFO)
    sys.excepthook = _qt_excepthook
    app = QApplication(sys.argv)
    app.setStyleSheet(QSS)
    app.setApplicationName(APP_TITLE)
    win = MainWindow()
    # v3.23.7 — default startup zoom 70% kini diterapkan DI KONSTRUKTOR
    # ZoomManager (DEFAULT_PCT; tanpa persist — cold startup selalu 70%,
    # tidak dipengaruhi zoom sesi sebelumnya). Dulu: set_level(80).
    if _SMOKE:
        return _smoke_test_mode(app, win)
    win.show()
    return app.exec()
