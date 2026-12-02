"""workers.py — infrastruktur background task QThread (adaptasi Waste).

Kontrak (pola Waste workers.py):
1. Worker TIDAK PERNAH menyentuh/mengubah widget — semua pembaruan UI
   lewat signal/slot di main thread.
2. Progress dikirim berkala via signal ``log_line``/``progress``.
3. Kancellation kooperatif: flag ``_cancel`` dicek di gerbang antar
   tahap (parity threading.Event pipeline lama).
4. Exception diteruskan dengan traceback utuh: ``failed(str, str)``.
5. Lifecycle aman: ``finished → deleteLater`` (pola Waste); MainWindow
   menyapu worker hidup saat closeEvent (cancel + wait).
6. Tidak ada thread bocor; tidak menjalankan komputasi berat di GUI
   thread.
"""
from __future__ import annotations

import io
import sys
import threading
import traceback
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QThread, Signal


class _LogTap(io.TextIOBase):
    """Tap stdout worker → signal log_line (baris-utuh, buffered)."""

    def __init__(self, emit) -> None:
        super().__init__()
        self._emit = emit
        self._buf = ""

    def write(self, s) -> int:
        try:
            self._buf += str(s)
            while "\n" in self._buf:
                line, self._buf = self._buf.split("\n", 1)
                if line.strip():
                    self._emit(line)
        except Exception:
            pass
        return len(s) if isinstance(s, str) else 0

    def flush(self) -> None:
        if self._buf.strip():
            try:
                self._emit(self._buf)
            except Exception:
                pass
            self._buf = ""


class PipelineWorker(QThread):
    """Jalankan run_pipeline (src.main) di QThread.

    Parity semantik worker Tk lama (_run_pipeline_worker):
    - stdout/stderr pipeline ditangkap → signal ``log_line`` (main
      thread menulis ke konsol log; TIDAK ada pengalihan sys.stdout
      permanen — tap dipasang hanya selama run()).
    - Kancellation: ``threading.Event`` — pipeline lama memang berhenti
      di checkpoint via stop_event (semantik dipertahankan utuh).
    - Hasil: dict {append1_df, rincian_po_df, in_detail_df,
      audit_result} di signal ``done``.
    - PipelineStopped → ``stopped()`` (DIHENTIKAN — bukan error).
    - ``config_path`` (v3.22.0) opsional — diteruskan ke run_pipeline
      (default None = config.json app_base_dir, perilaku lama utuh;
      dipakai test_ui_qt.py utk mock pipeline tanpa menyentuh config
      produksi).
    """

    log_line = Signal(str)
    done = Signal(dict)
    failed = Signal(str, str)   # (pesan, traceback)
    stopped = Signal()

    def __init__(self, refresh_files: Any = False, parent=None,
                 config_path: Any = None) -> None:
        super().__init__(parent)
        self._refresh_files = refresh_files
        self._stop_event = threading.Event()
        self._config_path = config_path

    def cancel(self) -> None:
        self._stop_event.set()

    def run(self) -> None:
        # Import pipeline LAZY di kepala worker (pola _ensure_pipeline_
        # symbols — kegagalan import → jalur failed, bukan crash senyap)
        try:
            from src.main import PipelineStopped, run_pipeline
        except Exception as e:
            self.failed.emit(f"Gagal memuat modul pipeline: {e}",
                             traceback.format_exc())
            return
        tap_out = _LogTap(self.log_line.emit)
        old_out, old_err = sys.stdout, sys.stderr
        sys.stdout = tap_out  # type: ignore[assignment]
        sys.stderr = tap_out  # type: ignore[assignment]
        try:
            append1_df, rincian_po_df, in_detail_df, audit_result = \
                run_pipeline(config_path=self._config_path, verbose=True,
                             stop_event=self._stop_event)
            self.done.emit({
                "append1_df": append1_df,
                "rincian_po_df": rincian_po_df,
                "in_detail_df": in_detail_df,
                "audit_result": audit_result,
                "refresh_files": self._refresh_files,
            })
        except PipelineStopped:
            self.stopped.emit()
        except Exception as exc:
            self.failed.emit(str(exc), traceback.format_exc())
        finally:
            sys.stdout, sys.stderr = old_out, old_err
            try:
                tap_out.flush()
            except Exception:
                pass


class FunctionWorker(QThread):
    """Worker generik: jalankan callable di background.

    ``fn`` WAJIB murni (tanpa widget). Hasil via ``done``; error via
    ``failed(pesan, traceback)``. Progress teks via ``fn`` menerima
    reporter opsional ``report(str)`` bila fn menerima argumen
    ``report`` (kwargs ``with_report=True``).
    """

    log_line = Signal(str)
    done = Signal(object)
    failed = Signal(str, str)

    def __init__(self, fn: Callable, *args, parent=None, **kwargs) -> None:
        super().__init__(parent)
        self._fn = fn
        self._args = args
        self._kwargs = kwargs

    def run(self) -> None:
        try:
            result = self._fn(*self._args, **self._kwargs)
            self.done.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc), traceback.format_exc())


def run_in_background(parent, fn: Callable, on_done: Callable,
                      on_fail: Callable[[str, str], None] | None = None,
                      on_log: Callable[[str], None] | None = None) -> FunctionWorker:
    """Peluncur serbaguna (pola Waste: finished → deleteLater)."""
    w = FunctionWorker(fn, parent=parent)
    if on_log is not None:
        w.log_line.connect(on_log)
    w.done.connect(on_done)
    if on_fail is not None:
        w.failed.connect(on_fail)
    w.finished.connect(w.deleteLater)
    w.start()
    return w


# ------------------------------------------------------------
# Worker spesifik (dibungkus FunctionWorker di view — definisi kelas
# eksplisit utk kontrak closeEvent MainWindow)
# ------------------------------------------------------------

def parse_deviasi_file_job(path: str) -> dict:
    """Baca file deviasi bulan lalu (pure — deviasi_file.parse_deviasi_file)."""
    from src.business.deviasi_file import parse_deviasi_file
    return parse_deviasi_file(path)


def scan_refresh_sources_job(cfg) -> list:
    """Scan file sumber utk dialog Refresh (parity RefreshSourcesDialog
    _scan_sources — murni data, tanpa Tk)."""
    from pathlib import Path
    root = Path(cfg.get("RootPath", ""))
    rows: list[dict] = []
    if not root or not root.exists():
        return rows
    for key, sub in (cfg.get("Folders") or {}).items():
        folder = root / sub
        if not folder.exists():
            rows.append({"key": key, "folder": sub, "path": str(folder),
                         "exists": False})
            continue
        for f in sorted(folder.glob("*.xls*")):
            try:
                st = f.stat()
            except OSError:
                continue
            rows.append({"key": key, "folder": sub, "path": str(f),
                         "name": f.name, "mtime": st.st_mtime,
                         "size": st.st_size, "exists": True})
    return rows
