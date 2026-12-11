"""views/process_view.py — tab 🚀 Proses (PySide6).

Kontrol pipeline (MULAI/⏹ Stop), kartu pra-pipeline (H, ambang —
shared state + persist settings.json), KPI, ringkasan, log konsol.
Pipeline via PipelineWorker (QThread — tanpa blokir GUI thread).
"""
from __future__ import annotations

import logging
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..state import (
    load_acr_threshold,
    load_com_ambang,
    load_drastis_ambang,
    load_h_preset,
    load_manual_ambang,
    load_saldo_sistem_mode,
    save_acr_threshold,
    save_com_ambang,
    save_drastis_ambang,
    save_h_preset,
    save_manual_ambang,
    save_saldo_sistem_mode,
)
from ..widgets import (
    Card,
    KpiCard,
    icon_header,
    make_log_console,
)
from ..workers import PipelineWorker

_LOG = logging.getLogger("stock_monitoring.ui_qt.proses")


class ProcessViewQt(QWidget):

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._worker: PipelineWorker | None = None
        self._t0 = None
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)
        # v3.23.6 — AUDIT UI (B2): halaman dibungkus QScrollArea — pada
        # layar pendek (1092×583) total minimum kartu (kontrol + form
        # pra-pipeline 6 field + KPI + log ≥140px) melebihi tinggi tab →
        # layout menekan baris form saling menimpa. Dengan scroll,
        # seluruh kontrol terjangkau; di layar normal halaman memenuhi
        # area (log tetap melebar — widgetResizable).
        from PySide6.QtWidgets import QScrollArea
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        page = QWidget()
        root_v = QVBoxLayout(page)
        root_v.setContentsMargins(0, 0, 0, 0)
        root_v.setSpacing(8)
        scroll.setWidget(page)
        root.addWidget(scroll, 1)

        # --- kontrol -----------------------------------------------
        c1 = Card()
        l1 = c1._lay
        l1.addWidget(icon_header("Kontrol Pipeline", "play"))
        row = QHBoxLayout()
        self._btn_run = QPushButton("🚀 MULAI PROSES")
        self._btn_run.setObjectName("accent")
        self._btn_run.setShortcut("Ctrl+R")
        self._btn_run.clicked.connect(self._toggle_run)
        row.addWidget(self._btn_run)
        self._btn_stop = QPushButton("⏹ Stop")
        self._btn_stop.setObjectName("danger")
        self._btn_stop.setEnabled(False)
        self._btn_stop.clicked.connect(self._stop)
        row.addWidget(self._btn_stop)
        # v3.23.17 — tombol ↻ Refresh File Sumber… di kartu kontrol
        # (parity Tk tab Proses '🔄 Refresh File Sumber…' — dua pintu utk
        # aksi yang sama: toolbar + tab proses; user: "refresh sumber
        # juga tidak bisa per file seperti dulu ya?"). Delegate ke
        # MainWindow._on_refresh_sources (dialog per-file + invalidasi
        # selektif + re-run).
        self._btn_refresh = QPushButton("↻ Refresh File Sumber…")
        self._btn_refresh.clicked.connect(self._on_refresh_sources)
        row.addWidget(self._btn_refresh)
        # v3.23.6 — AUDIT LOADING (task §5): indikator indeterminate saat
        # pipeline berjalan — progres file-per-file TAK dapat dihitung
        # persen (reader pandas satu file besar) → indeterminate jujur,
        # TIDAK ada persentase palsu; berhenti (hidden) saat selesai/gagal
        # sehingga tak ada "spinner yang tak pernah selesai".
        self._prog = QProgressBar()
        self._prog.setRange(0, 0)
        self._prog.setTextVisible(False)
        self._prog.setFixedWidth(120)
        self._prog.hide()
        row.addWidget(self._prog)
        self._lbl_status = QLabel("Siap.")
        self._lbl_status.setObjectName("muted")
        row.addWidget(self._lbl_status, 1)
        # v3.23.7 — task §5: TAHAP pipeline saat ini — baris log
        # TERAKHIR saat worker berjalan (nama tahap aktual: 'Loading
        # master data…', 'Pivot + running stock…', dll). Persentase
        # TIDAK dipalsukan — pembacaan file besar tak terdefinisi
        # bobotnya; yang jujur: nama tahap + waktu berjalan (KPI).
        self._lbl_stage = QLabel("")
        self._lbl_stage.setObjectName("hint")
        self._lbl_stage.hide()
        row.addWidget(self._lbl_stage, 2)
        c1.add_layout(row)
        root_v.addWidget(c1)

        # --- pra-pipeline -------------------------------------------
        c2 = Card()
        l2 = c2._lay
        l2.addWidget(icon_header(
            "Pra-Pipeline", "gear",
            tooltip="Nilai dibagi dgn tab 📦/🧩 Deviasi (shared state) "
                    "dan dipersist ke settings.json"))
        form = QFormLayout()
        # v3.23.6 — AUDIT UI: field jangan melebarkan diri selebar kartu
        # (dulu spin 1122px di bawah label — jelek & memicu hitung ulang
        # layout); FieldsStayAtSizeHint menjaga kolom field ringkas.
        form.setFieldGrowthPolicy(
            QFormLayout.FieldGrowthPolicy.FieldsStayAtSizeHint)
        form.setLabelAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._spin_h = QSpinBox()
        self._spin_h.setRange(1, 31)
        # v3.23.16 — FIX "kolom H ... tidak ngelink" (parity Tk kartu
        # pra-pipeline: StringVar(value=str(self._shared_h.h))): nilai
        # awal spin = H yang DIPAKAI sekarang (preset terkunci bila ada,
        # deteksi hari-standar {7,14,25} bila Auto) — dulu hardcoded
        # `load_h_preset() or 26` → mode Auto menampilkan 26 padahal
        # shared_h 25 → saat user uncheck Auto, preset yang DIKUNCI
        # adalah 26 (salah) bukan 25 yang sedang dipakai.
        self._spin_h.setValue(int(ctx.shared_h.h))
        form.addRow("TANGGAL H", self._spin_h)
        self._chk_auto = QCheckBox("Auto (deteksi dari data)")
        self._chk_auto.setChecked(load_h_preset() is None)
        self._chk_auto.toggled.connect(self._on_auto_h)
        form.addRow("", self._chk_auto)
        self._spin_acr = QDoubleSpinBox()
        self._spin_acr.setRange(1, 200)
        self._spin_acr.setValue(load_acr_threshold())
        self._spin_acr.editingFinished.connect(
            lambda: (ctx.shared_acr.set(float(self._spin_acr.value())),
                     save_acr_threshold(float(self._spin_acr.value()))))
        form.addRow("AMBANG ACR to BOM (%)", self._spin_acr)
        self._spin_com = QDoubleSpinBox()
        self._spin_com.setRange(0, 500)
        self._spin_com.setValue(load_com_ambang())
        self._spin_com.editingFinished.connect(
            lambda: (ctx.shared_com.set(float(self._spin_com.value())),
                     save_com_ambang(float(self._spin_com.value()))))
        form.addRow("AMBANG COM ± (%)", self._spin_com)
        self._spin_drastis = QDoubleSpinBox()
        self._spin_drastis.setRange(5, 95)
        self._spin_drastis.setValue(load_drastis_ambang())
        self._spin_drastis.editingFinished.connect(
            lambda: (ctx.shared_drastis.set(
                float(self._spin_drastis.value())),
                save_drastis_ambang(float(self._spin_drastis.value()))))
        form.addRow("AMBANG DRASTIS ±", self._spin_drastis)
        self._spin_manual = QDoubleSpinBox()
        self._spin_manual.setRange(1.05, 5.0)
        self._spin_manual.setSingleStep(0.05)
        self._spin_manual.setDecimals(2)
        self._spin_manual.setValue(load_manual_ambang())
        self._spin_manual.editingFinished.connect(
            lambda: (ctx.shared_manual.set(
                float(self._spin_manual.value())),
                save_manual_ambang(float(self._spin_manual.value()))))
        form.addRow("AMBANG MANUAL (× rasio)", self._spin_manual)
        self._cb_saldo = QComboBox()
        self._cb_saldo.addItems(["42.17", "Pivot"])
        self._cb_saldo.setCurrentIndex(
            0 if load_saldo_sistem_mode() == "4217" else 1)
        self._cb_saldo.currentIndexChanged.connect(
            lambda _i: (ctx.shared_saldo.set(
                "4217" if self._cb_saldo.currentIndex() == 0 else "pivot"),
                save_saldo_sistem_mode(
                    "4217" if self._cb_saldo.currentIndex() == 0
                    else "pivot")))
        form.addRow("SALDO SISTEM", self._cb_saldo)
        # v3.23.6 — AUDIT UI (B2): guard tinggi minimum field — layout
        # sempit (1092×583) menekan spin/combo di bawah sizeHint hingga
        # 7px (internal qt_spinbox_lineedit matra-nol); QSS min-height
        # TIDAK dibaca perhitungan layout, minimumSize widget IYA.
        for fld in (self._spin_h, self._spin_acr, self._spin_com,
                    self._spin_drastis, self._spin_manual,
                    self._cb_saldo):
            fld.setMinimumHeight(28)
        l2.addLayout(form)
        root_v.addWidget(c2)

        # v3.23.16 — FIX "kolom H ... tidak ngelink" (AKAR — parity Tk
        # _on_pre_h_change: spin command/Enter/FocusOut; Qt: valueChanged
        # QSpinBox emit saat nilai ter-COMMIT — ketik+Enter, ketik+fokus
        # pergi, panah ▲▼ — semua jalan): ketik H di kartu Pra-Pipeline
        # kini LANGSUNG lock_preset + persist settings.json + notify
        # listener view Deviasi GR/PCS/Radar (recompute). Dulu nilai
        # terketik HANYA ter-commit saat klik 🚀 MULAI PROSES → keluhan
        # user "aku ketik manual kolom H utk tab deviasi gr dan pcs kok
        # seperti tidak ngelink".
        self._spin_h.valueChanged.connect(self._on_pre_h_change)

        # v3.23.16 — SINKRON 2 ARAH (parity Tk _on_pre_h_sync / _set_pre_var
        # — "Nilai sinkron 2 arah dengan kartu Filter tab 📦/🧩"): H/ambang
        # diubah dari kartu Filter tab 📦/🧩 (Apply H / spin ambang) →
        # kontrol pra-pipeline ikut menampilkan nilai yang dipakai sekarang
        # (dulu beku menampilkan nilai startup — stale).
        ctx.shared_h.subscribe(self._on_pre_h_sync)
        ctx.shared_acr.subscribe(self._on_pre_acr_sync)
        ctx.shared_com.subscribe(self._on_pre_com_sync)
        ctx.shared_saldo_mode.subscribe(self._on_pre_saldo_sync)
        ctx.shared_drastis.subscribe(self._on_pre_drastis_sync)
        ctx.shared_manual.subscribe(self._on_pre_manual_sync)

        # --- KPI -----------------------------------------------------
        kpi = QHBoxLayout()
        self._kpi_status = KpiCard("STATUS PIPELINE", "#0f766e")
        self._kpi_waktu = KpiCard("WAKTU BERJALAN", "#0f172a")
        self._kpi_a1 = KpiCard("BARIS APPEND1", "#0f172a")
        self._kpi_po = KpiCard("BARIS RINCIAN PO", "#0f172a")
        for k in (self._kpi_status, self._kpi_waktu, self._kpi_a1,
                  self._kpi_po):
            kpi.addWidget(k, 1)
        root_v.addLayout(kpi)

        # --- log -----------------------------------------------------
        c3 = Card()
        l3 = c3._lay
        l3.addWidget(icon_header("Log Proses", "info"))
        self._log = make_log_console()
        # v3.23.6 — AUDIT UI: log dijamin tak tergencet di bawah 140px.
        self._log.setMinimumHeight(140)
        l3.addWidget(self._log, 1)
        rowl = QHBoxLayout()
        bl = QPushButton("🧹 Bersihkan Log")
        bl.clicked.connect(self._log.clear)
        rowl.addWidget(bl)
        rowl.addStretch(1)
        l3.addLayout(rowl)
        root_v.addWidget(c3, 1)

        ctx.log_line.connect(self._log.append_line)
        ctx.status.connect(self._on_status)

    # ------------------------------------------------------------
    # v3.23.16 — Pra-Pipeline live-link + sinkron 2 arah (parity Tk)
    # ------------------------------------------------------------
    def _on_pre_h_change(self, *_a) -> None:
        """H terketik/terpanah di kartu Pra-Pipeline → commit LIVE.

        Parity Tk ``_on_pre_h_change`` (spin command / Return / FocusOut):
        ``lock_preset`` → ``SharedTanggalH.set`` → SEMUA listener view
        (Deviasi GR/PCS + Radar — recompute) + persist settings.json.
        QSpinBox ``valueChanged`` menembak saat nilai ter-COMMIT (Enter,
        fokus pergi, panah) — ketik lalu klik tab lain pun tetap masuk.
        Guard Auto: mode Auto = spin non-aktif → tak ada nilai manual
        utk dikunci (parity Tk guard _pre_auto_var).
        """
        if self._chk_auto.isChecked():
            return
        try:
            v = int(self._spin_h.value())
        except (TypeError, ValueError):
            return
        self.ctx.shared_h.lock_preset(v)
        save_h_preset(v)

    def _on_pre_h_sync(self, new_h) -> None:
        """H berubah dari luar (Apply H tab 📦 / ✕ Reset / pipeline
        snap data) → tampilan spin ikut (parity Tk _on_pre_h_sync;
        blockSignals supaya update display tak memicu valueChanged →
        tidak mengunci preset saat shared_h hanya di-set biasa)."""
        try:
            v = int(new_h)
        except (TypeError, ValueError):
            return
        if self._spin_h.value() == v:
            return
        self._spin_h.blockSignals(True)
        self._spin_h.setValue(v)
        self._spin_h.blockSignals(False)

    def _on_pre_acr_sync(self, _val) -> None:
        self._sync_spin_value(self._spin_acr, self.ctx.shared_acr.pct)

    def _on_pre_com_sync(self, _val) -> None:
        self._sync_spin_value(self._spin_com, self.ctx.shared_com.pct)

    def _on_pre_drastis_sync(self, _val) -> None:
        self._sync_spin_value(self._spin_drastis,
                               self.ctx.shared_drastis.pct)

    def _on_pre_manual_sync(self, _val) -> None:
        self._sync_spin_value(self._spin_manual, self.ctx.shared_manual.val)

    def _on_pre_saldo_sync(self, _mode) -> None:
        idx = 0 if str(self.ctx.shared_saldo_mode.mode) == "4217" else 1
        cb = self._cb_saldo
        if cb.currentIndex() == idx:
            return
        cb.blockSignals(True)
        cb.setCurrentIndex(idx)
        cb.blockSignals(False)

    def _sync_spin_value(self, spin: QDoubleSpinBox, val) -> None:
        """Tampilkan nilai shared pada spin tanpa memicu editingFinished
        (sinkron 2 arah — parity Tk _set_pre_var)."""
        try:
            f = float(val)
        except (TypeError, ValueError):
            return
        if abs(spin.value() - f) < 1e-9:
            return
        spin.blockSignals(True)
        spin.setValue(f)
        spin.blockSignals(False)

    def _on_auto_h(self, on: bool) -> None:
        if on:
            self.ctx.shared_h.clear_preset()
            save_h_preset(None)
            self._spin_h.setEnabled(False)
            # v3.23.16 — parity Tk _on_pre_auto_toggle(True): kembali ke
            # Auto → snap H dari DATA sekarang (bukan membiarkan H lama
            # tergantung) supaya spin menampilkan nilai yang dipakai run
            # berikutnya + view ikut recompute.
            new_h = None
            try:
                win = self.window()
                views = getattr(win, "_views", None)
                dev_gr = views.get("dev_gr") if isinstance(views, dict) \
                    else None
                df = self.ctx.append1_df
                if (dev_gr is not None and df is not None
                        and not getattr(df, "empty", True)):
                    new_h = dev_gr.engine._default_h_from_data(df)
            except Exception:
                _LOG.debug("snap H pra-pipeline (Auto) gagal", exc_info=True)
            if new_h is None:
                from src.business.shared_state import SharedTanggalH
                new_h = SharedTanggalH.detect_standard_h()
            if new_h != self.ctx.shared_h.h:
                self.ctx.shared_h.set(int(new_h))
        else:
            # v3.23.16 — spin kini menampilkan shared_h aktual (init),
            # jadi preset yang dikunci = nilai yang DIPAKAI sekarang
            # (dulu bisa mengunci 26 padahal yang dipakai 25).
            self.ctx.shared_h.lock_preset(int(self._spin_h.value()))
            save_h_preset(int(self._spin_h.value()))
            self._spin_h.setEnabled(True)

    def _toggle_run(self) -> None:
        if self._worker is not None:
            return
        # AUDIT FIX (parity _flush_prepipeline_card Tk v3.11.57): nilai
        # yang DIKETIK bisa belum ter-commit bila user langsung klik
        # MULAI / Ctrl+R (editingFinished tak sempat menyala) — flush
        # programatik semua ambang SEBELUM pipeline berjalan.
        # v3.23.16 — flush H kini memakai jalur _on_pre_h_change (guard
        # Auto sama persis; valueChanged biasanya sudah menembak lebih
        # dulu — flush ini jaring pengaman kedua, parity Tk).
        self._on_pre_h_change()
        self._flush_thresholds()
        self._start()

    def _on_refresh_sources(self) -> None:
        """v3.23.17 — pintu tab Proses utk dialog ↻ Refresh File Sumber
        (delegate ke MainWindow — pemilik gate is_running/config dan
        jalur re-run; parity Tk tombol ganda toolbar + tab proses)."""
        win = self.window()
        handler = getattr(win, "_on_refresh_sources", None)
        if callable(handler):
            handler()

    def _flush_thresholds(self) -> None:
        """Push nilai spin pra-pipeline ke shared-state + persist
        (parity Tk: nilai terketik tak boleh hilang senyap)."""
        try:
            self.ctx.shared_acr.set(float(self._spin_acr.value()))
            save_acr_threshold(float(self._spin_acr.value()))
            self.ctx.shared_com.set(float(self._spin_com.value()))
            save_com_ambang(float(self._spin_com.value()))
            self.ctx.shared_drastis.set(float(self._spin_drastis.value()))
            save_drastis_ambang(float(self._spin_drastis.value()))
            self.ctx.shared_manual.set(float(self._spin_manual.value()))
            save_manual_ambang(float(self._spin_manual.value()))
            mode = ("4217" if self._cb_saldo.currentIndex() == 0
                    else "pivot")
            self.ctx.shared_saldo.set(mode)
            save_saldo_sistem_mode(mode)
        except Exception:
            _LOG.debug("flush ambang pra-pipeline gagal", exc_info=True)

    def _start(self) -> None:
        self._btn_run.setEnabled(False)
        self._btn_stop.setEnabled(True)
        self._kpi_status.set_value("BERJALAN")
        self._prog.show()          # v3.23.6 — loading indeterminate ON
        self._t0 = time.monotonic()
        self._timer.start()
        self.ctx.is_running = True
        # v3.23.17 — waktu MULAI run (basis flag "● berubah" dialog ↻
        # Refresh File Sumber — v3.14.1 FIX S-18; parity Tk
        # _last_run_started_at).
        self.ctx.last_run_started_at = time.time()
        self._worker = PipelineWorker(parent=self)
        self._worker.log_line.connect(self.ctx.log)
        self._worker.log_line.connect(self._on_stage_log)
        self._worker.done.connect(self._on_done)
        self._worker.failed.connect(self._on_failed)
        self._worker.stopped.connect(self._on_stopped)
        # audit — _worker dikosongkan lewat sinyal finished THREAD,
        # BUKAN di _finish: slot done/failed/stopped jalan SEBELUM
        # thread benar2 selesai → sempat ada jendela mikro saat sapuan
        # closeEvent tidak menemukan worker padahal QThread masih hidup.
        # Rantai finished→deleteLater lama TETAP utuh di bawahnya.
        self._worker.finished.connect(self._on_worker_finished)
        self._worker.finished.connect(self._worker.deleteLater)
        self._worker.start()

    def _stop(self) -> None:
        if self._worker is not None:
            self._worker.cancel()
            self._lbl_status.setText("Menghentikan (di checkpoint "
                                     "berikutnya)…")

    def _on_worker_finished(self) -> None:
        """audit — kosongkan _worker saat thread QThread benar2 selesai
        (pemetaan identitas: hanya bila attr masih menunjuk worker itu —
        _start baru boleh menimpa dgn worker berikutnya)."""
        w = self.sender()
        if w is self._worker:
            self._worker = None

    def _finish(self) -> None:
        self._btn_run.setEnabled(True)
        self._btn_stop.setEnabled(False)
        self._prog.hide()          # v3.23.6 — loading indeterminate OFF
        self._lbl_stage.hide()     # v3.23.7 — tahap terakhir tak relevan
        self._timer.stop()
        self.ctx.is_running = False

    def _on_stage_log(self, line: str) -> None:
        """v3.23.7 — task §5: baris log terbaru = nama tahap aktual
        (tampil HANYA saat pipeline berjalan; dibersihkan di _finish
        supaya tak ada 'tahap' nyangkut saat idle)."""
        # audit — guard is_running DITAMBAH: _worker kini baru kosong di
        # sinyal finished (fix jendela mikro closeEvent) → baris tap
        # stdout terakhir (flush finally) bisa tiba SETELAH done/stop
        # dgn _worker masih terisi; is_running False di situ.
        if self._worker is None or not self.ctx.is_running:
            return
        text = str(line).strip()
        if not text:
            return
        # elide manual: potong baris log panjang (stack/path) supaya
        # kartu kontrol tak melar
        if len(text) > 96:
            text = text[:93] + "…"
        self._lbl_stage.setText(f"⚙ {text}")
        self._lbl_stage.show()

    def _on_done(self, result: dict) -> None:
        self._finish()
        elapsed = time.monotonic() - (self._t0 or time.monotonic())
        self._kpi_status.set_value("SELESAI")
        self._kpi_waktu.set_value(f"{elapsed:.1f} s")
        a1 = result.get("append1_df")
        po = result.get("rincian_po_df")
        self._kpi_a1.set_value(
            f"{len(a1):,}".replace(",", ".") if a1 is not None else "-")
        self._kpi_po.set_value(
            f"{len(po):,}".replace(",", ".") if po is not None else "-")
        # set_dataset → semua tab lain via signal data_ready
        self.ctx.set_dataset(a1, po, result.get("in_detail_df"),
                             result.get("audit_result"))
        self.ctx.set_status(
            f"✓ Pipeline selesai ({elapsed:.1f} s) — "
            f"{len(a1) if a1 is not None else 0} baris append1", "done")

    def _on_failed(self, msg: str, tb: str) -> None:
        self._finish()
        self._kpi_status.set_value("ERROR")
        self.ctx.log(f"⚠ Pipeline ERROR: {msg}")
        if tb:
            self.ctx.log(tb)
        self.ctx.set_status(f"⚠ Pipeline gagal: {msg}", "error")
        # AUDIT FIX (parity Tk): dialog error — dulu hanya statusbar + log
        from ..widgets import error_box
        error_box(self, "Pipeline Gagal",
                  f"Pipeline berhenti karena error:\n\n{msg}\n\n"
                  "Detail traceback ada di log di bawah.")

    def _on_stopped(self) -> None:
        self._finish()
        self._kpi_status.set_value("DIHENTIKAN")
        self.ctx.set_status("Pipeline dihentikan pengguna", "info")

    def _tick(self) -> None:
        if self._t0 is not None:
            self._kpi_waktu.set_value(
                f"{time.monotonic() - self._t0:.0f} s")

    def _on_status(self, text: str, kind: str) -> None:
        colors = {"done": "#16a34a", "error": "#dc2626"}
        self._lbl_status.setStyleSheet(
            f"color: {colors.get(kind, '#64748b')}; border: none;")
        self._lbl_status.setText(text)
