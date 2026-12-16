"""state.py — AppContext(QObject): state bersama + signal lintas tab.

Pola Waste AppContext, disesuaikan Stock Monitoring:
- Dataset hasil pipeline (append1_df, rincian_po_df, in_detail_df,
  audit_result + turunannya) — setter tunggal ``set_dataset`` lalu
  broadcast ``data_ready``.
- Shared singletons Tk lama (SharedTanggalH, SharedACRThreshold, ...)
  TETAP dipakai sebagai sumber kebenaran lintas-tab (murni Python,
  pub-sub) — Qt view subscribe via listener dan menerima signal Qt
  ``shared_changed(name, value)``.
- FollowUpStore Tk lama dipakai utuh (persist followup.json) —
  perubahan di-broadcast ``followup_changed``.
- Log ring buffer ``log_lines`` + signal ``log_line``.
- File deviasi bulan lalu (_lalu_file_df) + ``lalu_file_changed``.

Signal kinds status: "running" | "done" | "error" | "info".
"""
from __future__ import annotations

import logging
import time
from collections import deque
from datetime import datetime

import pandas as pd
from PySide6.QtCore import QObject, QTimer, Signal

_LOG = logging.getLogger("stock_monitoring.ui_qt")

LOG_RUN_LINES = 2000

# Shared singletons murni — DIKONGSI dgn view Tk (satu sumber kebenaran;
# tanpa duplikasi logika; aman tanpa display).
from src.business.followup import FollowUpStore
from src.business.shared_state import (
    SharedACRThreshold,
    SharedCekRingkas,
    SharedDrastisAmbang,
    SharedKategori,
    SharedManualAmbang,
    SharedPivotCache,
    SharedRestoHighlight,
    SharedSaldoSistemMode,
    SharedTanggalH,
    load_acr_threshold,  # noqa: F401 — re-export utk view
    load_cek_ringkas,  # v3.23.8 — kini DIPAKAI state (AppContext init)
    load_drastis_ambang,  # noqa: F401 — re-export utk view
    load_h_preset,
    load_manual_ambang,  # noqa: F401 — re-export utk view
    load_saldo_sistem_mode,  # noqa: F401 — re-export utk view
    save_acr_threshold,  # noqa: F401 — re-export utk view
    save_cek_ringkas,  # noqa: F401 — re-export utk view
    save_drastis_ambang,  # noqa: F401 — re-export utk view
    save_h_preset,  # noqa: F401 — re-export utk view
    save_manual_ambang,  # noqa: F401 — re-export utk view
    save_saldo_sistem_mode,  # noqa: F401 — re-export utk view
)

# v3.23.47 — SharedComAmbang + load/save_com_ambang DIHAPUS dari re-export
# bersama analisa COM (permintaan user); pustaka shared_state tetap
# menyediakannya (key settings lama diabaikan).


class AppContext(QObject):
    """State bersama seluruh tab (satu instance per aplikasi)."""

    # ------------------------------------------------------------
    # Signals
    # ------------------------------------------------------------
    data_ready = Signal()
    status = Signal(str, str)          # (text, kind)
    log_line = Signal(str)
    followup_changed = Signal()
    shared_changed = Signal(str, object)   # (nama singleton, nilai baru)
    lalu_file_changed = Signal()
    config_saved = Signal()

    def __init__(self, config, parent=None) -> None:
        super().__init__(parent)
        self.config = config

        # --- dataset pipeline ------------------------------------
        self.append1_df: pd.DataFrame | None = None
        self.rincian_po_df: pd.DataFrame | None = None
        self.in_detail_df: pd.DataFrame | None = None
        self.audit_result: dict | None = None
        self.harga_map: dict = {}
        self.konversi_map: dict = {}
        self.saldo_sistem_map: dict = {}
        # v3.23.52 — peta {(resto, barang): [nomor PO, ...]} PO ber-Status
        # 'Menunggu diproses' (Rincian PO 32.43 — pipeline
        # po_menunggu_nomor_map, SATU mekanisme dgn tab Rekap Selisih IN)
        # utk baris 'Status Saat Ini' popup Detail Deviasi GR/PCS.
        # Dibangun SEKALI di pipeline → TANPA baca ulang file 32.43 saat
        # popup dibuka; identitas frame dataset (set_dataset) menjamin
        # popup selalu memakai peta run TERBARU (bukan run sebelumnya).
        self.po_menunggu_map: dict = {}
        self.kategori_4217_df: pd.DataFrame | None = None
        self.rekap_barangs: set = set()
        self._lalu_file_df: pd.DataFrame | None = None
        self.last_run_time: datetime | None = None
        # v3.23.17 — waktu pipeline TERAKHIR MULAI (time.time(), basis
        # flag "● berubah" dialog ↻ Refresh File Sumber — v3.14.1 FIX
        # S-18: basis MULAI bukan selesai; file berubah DI TENGAH run
        # terbaca versi lamanya, mtime < waktu selesai → tetap tertandai).
        # None = belum pernah run (belum ada yang tercentang default).
        self.last_run_started_at: float | None = None
        self.data_version = 0

        # --- follow up store (persist followup.json) ---------------
        self.followup_store = FollowUpStore()
        self.followup_store.add_listener(self._on_followup_store_changed)

        # --- shared singletons + jembatan signal Qt ----------------
        # v3.11.56 parity Tk startup: h_preset settings.json → nilai
        # awal DIKUNCI (lock_preset) supaya render pertama pipeline
        # memakai H pilihan user; None (checkbox "Auto") = deteksi
        # hari-standar {7,14,25} (pola app Tk __init__).
        try:
            _h_preset = load_h_preset()
        except Exception:
            _LOG.debug("load_h_preset gagal — fallback deteksi standar",
                       exc_info=True)
            _h_preset = None
        self.shared_h = SharedTanggalH(
            _h_preset if _h_preset is not None
            else SharedTanggalH.detect_standard_h())
        if _h_preset is not None:
            self.shared_h.lock_preset(_h_preset)
        self.shared_acr = SharedACRThreshold()
        # v3.23.47 — self.shared_com DIHAPUS (analisa COM dihapus —
        # tak ada lagi konsumen shared_com di view Qt).
        self.shared_saldo_mode = SharedSaldoSistemMode()
        self.shared_drastis = SharedDrastisAmbang()
        self.shared_manual = SharedManualAmbang()
        # v3.23.8 — mode CEK dimuat dari settings.json (parity Tk app
        # __init__: SharedCekRingkas(load_cek_ringkas()); dulu Qt SELALU
        # mulai Ringkas tiap launch — preferensi user terabaikan) +
        # default cold-start kini LENGKAP (permintaan user).
        self.shared_cek_ringkas = SharedCekRingkas(load_cek_ringkas())
        self.shared_kategori = SharedKategori()
        self.shared_pivot_cache = SharedPivotCache()
        # v3.23.19 — highlight resto konfigurabel (config.json key
        # 'RestoHighlight' — dipilih user di tab ⚙️ Config kartu Highlight
        # Resto): set awal dari config; None (config invalid) → kosong.
        self.shared_resto_highlight = SharedRestoHighlight(
            getattr(config, "RestoHighlight", ()) if config is not None
            else ())
        for name, singleton in (
                ("tanggal_h", self.shared_h),
                ("acr", self.shared_acr),
                ("saldo_mode", self.shared_saldo_mode),
                ("drastis", self.shared_drastis),
                ("manual", self.shared_manual),
                ("cek_ringkas", self.shared_cek_ringkas),
                ("kategori", self.shared_kategori),
                ("resto_highlight", self.shared_resto_highlight)):
            singleton.subscribe(
                self._make_bridge(name))

        # --- log --------------------------------------------------
        self.log_lines: list[str] = []

        # --- status pipeline --------------------------------------
        self.is_running = False

        # --- v3.23.6 antrean beban data_ready (AUDIT RESPONSIVENESS) --
        # Slot data_ready yang berat dijadwalkan SATU per pass event
        # loop (timer 1ms single-shot) supaya GUI bisa memproses
        # input/paint ANTAR beban — profil 120k: rantai sinkron lama =
        # SATU blok 2,6s beku. FIFO; handler membaca ulang state ctx
        # saat dieksekusi → dataset terbaru selalu menang.
        self._deferred: deque = deque()
        self._defer_timer = QTimer(self)
        self._defer_timer.setSingleShot(True)
        self._defer_timer.setInterval(1)
        self._defer_timer.timeout.connect(self._defer_drain)
        # v3.23.6 — probe "ada view yang sedang compute?" (dipasang
        # MainWindow): antrean menunggu worker compute selesai dulu
        # sebelum memuat view BERIKUTNYA — mencegah beberapa worker
        # pandas berebut GIL bersamaan sementara GUI berusaha render
        # (profil 120k: gap 0,5-1s). Guard kelaparan 15s tetap jalan.
        self.defer_busy_probe = None
        self._defer_wait_since = 0.0

    # ------------------------------------------------------------
    # Bridge shared singleton → signal Qt
    # ------------------------------------------------------------
    def _make_bridge(self, name: str):
        def _bridge(*_args, _name=name) -> None:
            self.shared_changed.emit(_name, None)
        return _bridge

    # ------------------------------------------------------------
    # Log & status
    # ------------------------------------------------------------
    def log(self, msg: str) -> None:
        line = str(msg)
        self.log_lines.append(line)
        if len(self.log_lines) > LOG_RUN_LINES:
            del self.log_lines[:len(self.log_lines) - LOG_RUN_LINES]
        self.log_line.emit(line)

    def set_status(self, text: str, kind: str = "running") -> None:
        self.status.emit(str(text), kind)

    # ------------------------------------------------------------
    # v3.23.6 — antrean beban data_ready (AUDIT RESPONSIVENESS §4)
    # ------------------------------------------------------------
    def defer_heavy(self, fn) -> None:
        """Antre ``fn`` dieksekusi SATU per pass event loop (1 ms).

        Dipakai slot ``data_ready`` view (load_data pandas berat):
        QTimer.singleShot(0, ...) berantai dieksekusi DALAM SATU batch
        sendPostedEvents (tetap satu blok beku) — antrean ini menjalankan
        satu handler lalu RE-ARM timer → loop kembali idle (input/paint
        diproses) sebelum handler berikutnya."""
        self._deferred.append(fn)
        if not self._defer_timer.isActive():
            self._defer_timer.start(1)

    def _defer_drain(self) -> None:
        if not self._deferred:
            return
        # Busy-gate: bila ada view yang sedang compute (worker hidup),
        # tunda handler berikutnya 30ms — worker selesai dulu → GIL tak
        # direbut 3 pihak (worker lama + worker baru + GUI). Kelaparan-
        # guard 15s: worker macet tak boleh memblokir antrean selamanya.
        probe = self.defer_busy_probe
        if probe is not None:
            try:
                busy = bool(probe())
            except Exception:
                busy = False
            now = time.monotonic()
            if busy and now - self._defer_wait_since < 15.0:
                self._defer_timer.start(30)
                return
            self._defer_wait_since = now
        fn = self._deferred.popleft()
        try:
            fn()
        except Exception:
            _LOG.exception("defer_heavy: handler gagal")
        if self._deferred:
            self._defer_timer.start(1)

    # ------------------------------------------------------------
    # Dataset
    # ------------------------------------------------------------
    def set_dataset(self, append1_df, rincian_po_df, in_detail_df,
                    audit_result: dict | None) -> None:
        self.append1_df = append1_df
        self.rincian_po_df = rincian_po_df
        self.in_detail_df = in_detail_df
        self.audit_result = audit_result
        if audit_result:
            self.harga_map = audit_result.get("harga_map") or {}
            self.konversi_map = audit_result.get("konversi_map") or {}
            self.saldo_sistem_map = audit_result.get("saldo_sistem_map") or {}
            # v3.23.52 — peta nomor PO Menunggu (lihat __init__; jalur
            # audit_result lama tanpa key → {} = popup lama tak berubah)
            self.po_menunggu_map = (
                audit_result.get("po_menunggu_map") or {})
            self.kategori_4217_df = audit_result.get("kategori_4217_df")
            self.rekap_barangs = audit_result.get("rekap_barangs") or set()
        self.last_run_time = datetime.now()
        self.data_version += 1
        self.shared_pivot_cache.clear()
        # v3.23.38 — LAZY TABS: snap TANGGAL H dari data di TITIK
        # DATA-ARRIVAL (dulu terjadi di deviasi_view.load_data — jalur
        # eager yang kini menunda sampai tab pertama dibuka). Tanpa ini
        # view H-dependent (radar/nominal) yang dibuka SEBELUM tab
        # deviasi akan compute dengan H basi (deteksi startup) — hasil
        # antara bisa beda dari jalur lama. Snap di sini menjamin SEMUA
        # view memakai H dari data run ini kapan pun tab dibuka.
        # Nilai & broadcast PERSIS jalur lama: fungsi murni sama
        # (DeviasiEngineMixin._default_h_from_data — tanpa self), guard
        # preset_locked sama, set() guard same-value (no-op bila H tak
        # berubah — tak ada broadcast ekstra). Gagal snap ≠ gagal run
        # (pola _load_view — view punya fallback state/fallback H).
        try:
            if (append1_df is not None and not append1_df.empty
                    and not self.shared_h.preset_locked):
                from src.business.deviasi_engine import (
                    DeviasiEngineMixin,
                )
                _new_h = DeviasiEngineMixin._default_h_from_data(
                    None, append1_df)
                if _new_h is not None:
                    self.shared_h.set(_new_h)
        except Exception:
            _LOG.debug("snap H dari data (set_dataset) gagal",
                       exc_info=True)
        self.data_ready.emit()

    def has_data(self) -> bool:
        return self.append1_df is not None and not self.append1_df.empty

    # ------------------------------------------------------------
    # Follow-up
    # ------------------------------------------------------------
    def _on_followup_store_changed(self, _store=None) -> None:
        self.followup_changed.emit()

    def followup_count(self) -> int:
        return len(self.followup_store)

    # ------------------------------------------------------------
    # File deviasi bulan lalu
    # ------------------------------------------------------------
    @property
    def lalu_file_df(self) -> pd.DataFrame | None:
        return self._lalu_file_df

    def set_lalu_file(self, df: pd.DataFrame | None) -> None:
        self._lalu_file_df = df
        self.lalu_file_changed.emit()

    # ------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------
    def shutdown(self) -> None:
        try:
            self._defer_timer.stop()
            self._deferred.clear()
        except Exception:
            pass
        try:
            self.followup_store.flush_saves()
        except Exception:
            _LOG.debug("flush followup saat shutdown gagal", exc_info=True)


def load_config_or_none():
    """Config loader toleran — None bila config.json invalid (view
    menampilkan pesan ramah)."""
    from src.config import Config
    try:
        return Config()
    except Exception as e:
        _LOG.error("config.json gagal dimuat: %s", e)
        return None
