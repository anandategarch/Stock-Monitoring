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
from datetime import datetime

import pandas as pd
from PySide6.QtCore import QObject, Signal

_LOG = logging.getLogger("stock_monitoring.ui_qt")

LOG_RUN_LINES = 2000

# Shared singletons murni — DIKONGSI dgn view Tk (satu sumber kebenaran;
# tanpa duplikasi logika; aman tanpa display).
from src.business.followup import FollowUpStore, followup_path
from src.business.shared_state import (
    SharedACRThreshold,
    SharedCekRingkas,
    SharedComAmbang,
    SharedDrastisAmbang,
    SharedKategori,
    SharedManualAmbang,
    SharedPivotCache,
    SharedSaldoSistemMode,
    SharedTanggalH,
    load_acr_threshold,  # noqa: F401 — re-export utk view
    load_cek_ringkas,  # noqa: F401 — re-export utk view
    load_com_ambang,  # noqa: F401 — re-export utk view
    load_drastis_ambang,  # noqa: F401 — re-export utk view
    load_h_preset,
    load_manual_ambang,  # noqa: F401 — re-export utk view
    load_saldo_sistem_mode,  # noqa: F401 — re-export utk view
    save_acr_threshold,  # noqa: F401 — re-export utk view
    save_cek_ringkas,  # noqa: F401 — re-export utk view
    save_com_ambang,  # noqa: F401 — re-export utk view
    save_drastis_ambang,  # noqa: F401 — re-export utk view
    save_h_preset,  # noqa: F401 — re-export utk view
    save_manual_ambang,  # noqa: F401 — re-export utk view
    save_saldo_sistem_mode,  # noqa: F401 — re-export utk view
)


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
        self.kategori_4217_df: pd.DataFrame | None = None
        self.rekap_barangs: set = set()
        self._lalu_file_df: pd.DataFrame | None = None
        self.last_run_time: datetime | None = None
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
        self.shared_com = SharedComAmbang()
        self.shared_saldo_mode = SharedSaldoSistemMode()
        self.shared_drastis = SharedDrastisAmbang()
        self.shared_manual = SharedManualAmbang()
        self.shared_cek_ringkas = SharedCekRingkas()
        self.shared_kategori = SharedKategori()
        self.shared_pivot_cache = SharedPivotCache()
        for name, singleton in (
                ("tanggal_h", self.shared_h),
                ("acr", self.shared_acr),
                ("com", self.shared_com),
                ("saldo_mode", self.shared_saldo_mode),
                ("drastis", self.shared_drastis),
                ("manual", self.shared_manual),
                ("cek_ringkas", self.shared_cek_ringkas),
                ("kategori", self.shared_kategori)):
            singleton.subscribe(
                self._make_bridge(name))

        # --- log --------------------------------------------------
        self.log_lines: list[str] = []

        # --- status pipeline --------------------------------------
        self.is_running = False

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
            self.kategori_4217_df = audit_result.get("kategori_4217_df")
            self.rekap_barangs = audit_result.get("rekap_barangs") or set()
        self.last_run_time = datetime.now()
        self.data_version += 1
        self.shared_pivot_cache.clear()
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
