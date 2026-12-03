"""views/process_view.py — tab 🚀 Proses (PySide6).

Kontrol pipeline (MULAI/⏹ Stop), kartu pra-pipeline (H, ambang —
shared state + persist settings.json), KPI, ringkasan, log konsol.
Pipeline via PipelineWorker (QThread — tanpa blokir GUI thread).

v3.23.7 — LOADING UX INFORMATIF (task §5): progres pipeline menampilkan
TAHAP AKTIF (parser marker ``[1/3]/[2/3]/[3/3]`` dari output pipeline)
+ waktu berjalan di baris kontrol & statusbar saat tahap berganti —
TANPA persentase palsu (reader pandas satu file besar tak bisa
dihitung persen; indeterminate bar tetap jujur).
"""
from __future__ import annotations

import logging
import re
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

# v3.23.7 — parser tahap pipeline dari baris log run_pipeline
# (src/main.py): "  [1/3] Building Append1 (main pipeline)..." dst.
_STAGE_RE = re.compile(r"\[(\d)\s*/\s*3\]\s*(.+?)\s*(?:\.\.\.|$)")
_STAGE_PREPARE = "Tahap 0/3: persiapan"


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
        # v3.23.6 — AUDIT LOADING (task §5): indikator indeterminate saat
        # pipeline berjalan — progres file-per-file TAK dapat dihitung
        # persen (reader pandas satu file besar) → indeterminate jujur,
        # TIDAK ada persentase palsu; berhenti (hidden) saat selesai/gagal
        # sehingga tak ada "spinner yang tak pernah selesai".
        # v3.23.7 — bar diperlebar 120→180px & teks ON ("NN s") supaya
        # area progres sendiri sudah menyampaikan durasi.
        self._prog = QProgressBar()
        self._prog.setRange(0, 0)
        self._prog.setTextVisible(False)
        self._prog.setFixedWidth(180)
        self._prog.hide()
        row.addWidget(self._prog)
        self._lbl_status = QLabel("Siap.")
        self._lbl_status.setObjectName("muted")
        row.addWidget(self._lbl_status, 1)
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
        self._spin_h.setValue(load_h_preset() or 26)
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
    def _on_auto_h(self, on: bool) -> None:
        if on:
            self.ctx.shared_h.clear_preset()
            save_h_preset(None)
            self._spin_h.setEnabled(False)
        else:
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
        if not self._chk_auto.isChecked():
            self.ctx.shared_h.lock_preset(int(self._spin_h.value()))
            save_h_preset(int(self._spin_h.value()))
        self._flush_thresholds()
        self._start()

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
        # v3.23.7 — LOADING UX: reset tahap + langsung tampil durasi 0 s
        # (_t0 HARUS lebih dulu — _set_stage_text menghitung durasi).
        self._stage = _STAGE_PREPARE
        self._set_stage_text()
        self._timer.start()
        self.ctx.is_running = True
        self._worker = PipelineWorker(parent=self)
        self._worker.log_line.connect(self.ctx.log)
        # v3.23.7 — parser tahap: baris log pipeline ber-marker [k/3]
        # mengubah "Tahap k/3: …" di baris kontrol + statusbar.
        self._worker.log_line.connect(self._on_pipe_log)
        self._worker.done.connect(self._on_done)
        self._worker.failed.connect(self._on_failed)
        self._worker.stopped.connect(self._on_stopped)
        self._worker.finished.connect(self._worker.deleteLater)
        self._worker.start()

    def _stop(self) -> None:
        if self._worker is not None:
            self._worker.cancel()
            self._lbl_status.setText("Menghentikan (di checkpoint "
                                     "berikutnya)…")

    def _finish(self) -> None:
        self._worker = None
        self._btn_run.setEnabled(True)
        self._btn_stop.setEnabled(False)
        self._prog.hide()          # v3.23.6 — loading indeterminate OFF
        self._timer.stop()
        self.ctx.is_running = False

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
            elapsed = time.monotonic() - self._t0
            self._kpi_waktu.set_value(f"{elapsed:.0f} s")
            # v3.23.7 — baris progres: tahap aktif + durasi (bukan hanya
            # KPI card di sebelah — area progres sendiri informatif).
            if self._worker is not None:
                self._set_stage_text()

    def _on_pipe_log(self, line: str) -> None:
        """v3.23.7 — update TAHAP dari baris log pipeline (marker
        ``[k/3]`` dari src/main.py). Hanya berjalan saat worker aktif
        (signal terputus otomatis saat objek worker di-delete)."""
        if self._worker is None:
            return
        m = _STAGE_RE.search(line)
        if not m:
            return
        stage = f"Tahap {m.group(1)}/3: {m.group(2).strip()}"
        if stage == self._stage:
            return
        self._stage = stage
        # Statusbar ikut tahap berganti (3× per run — bukan spam per
        # detik) supaya user di tab LAIN tetap tahu progres maju.
        self.ctx.set_status(f"Menjalankan pipeline — {stage}…", "running")
        self._set_stage_text()

    def _set_stage_text(self) -> None:
        """Tulis 'Menjalankan pipeline · <tahap> · NN s' ke label
        status baris kontrol (warna muted — bukan error/done)."""
        if self._t0 is None:
            return
        elapsed = time.monotonic() - self._t0
        self._lbl_status.setStyleSheet(
            "color: #64748b; border: none;")
        self._lbl_status.setText(
            f"Menjalankan pipeline · {self._stage} · {elapsed:.0f} s")

    def _on_status(self, text: str, kind: str) -> None:
        colors = {"done": "#16a34a", "error": "#dc2626"}
        self._lbl_status.setStyleSheet(
            f"color: {colors.get(kind, '#64748b')}; border: none;")
        self._lbl_status.setText(text)
