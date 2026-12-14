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
    """Tap stdout worker → signal log_line (baris-utuh, buffered).

    v3.23.46 — AUDIT DEEP FIX: sys.stdout/stderr adalah PROSES-GLOBAL —
    print dari thread lain (FunctionWorker saldo-minus/followup/
    config) ikut tertangkap tap pipeline SAAT pipeline berjalan, dan
    ``self._buf += str(s)`` non-atomik → baris antar-thread bisa
    tercampur/rusak. Lock per-operasi menjaga buffer utuh (routing
    lintas thread tetap apa adanya — tap hanya menjamin TAK RUSAK).
    """

    def __init__(self, emit) -> None:
        super().__init__()
        self._emit = emit
        self._buf = ""
        self._lock = threading.Lock()

    def write(self, s) -> int:
        try:
            with self._lock:
                self._buf += str(s)
                while "\n" in self._buf:
                    line, self._buf = self._buf.split("\n", 1)
                    if line.strip():
                        self._emit(line)
        except Exception:
            pass
        return len(s) if isinstance(s, str) else 0

    def flush(self) -> None:
        with self._lock:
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
            # v3.23.6 — AUDIT RESPONSIVENESS: precompute cache combo
            # kategori deviasi (string ops SATUAN+KATEGORI seluruh data —
            # profil 120k: ±0,5-0,9s; 900k: ±2-3s) DI THREAD WORKER,
            # sebelum done → slot data_ready view GR/PCS menemukan cache
            # _KATVAL_CACHE HIT (kunci id+len objek sama) → combo terisi
            # instan tanpa membekukan GUI. Gagal precompute ≠ gagal
            # pipeline: view menghitung sendiri di jalur lama (miss).
            try:
                from .views.deviasi_view import _katval_shared
                if append1_df is not None and len(append1_df):
                    _katval_shared(append1_df)
            except Exception:
                pass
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

    v3.23.7 — task §5: signal ``progress(str)`` + injeksi reporter
    OTOMATIS: bila tanda-tangan ``fn`` punya parameter ``report`` dan
    pemanggil TIDAK mengirimnya, worker menyuntikkan ``self.progress.emit``
    — view tinggal deklarasi ``def work(report): ... report('Memuat
    file 1/N')`` tanpa boilerplate (kompatibel penuh: fn lama tanpa
    parameter report tak tersentuh).
    """

    log_line = Signal(str)
    done = Signal(object)
    failed = Signal(str, str)
    progress = Signal(str)        # v3.23.7 — teks progres pekerjaan

    def __init__(self, fn: Callable, *args, parent=None, **kwargs) -> None:
        super().__init__(parent)
        self._fn = fn
        self._args = args
        self._kwargs = kwargs

    def run(self) -> None:
        import inspect
        try:
            kwargs = dict(self._kwargs)
            if "report" not in kwargs and self._args == ():
                try:
                    sig = inspect.signature(self._fn)
                    if "report" in sig.parameters:
                        kwargs["report"] = self.progress.emit
                except (TypeError, ValueError):
                    pass
            result = self._fn(*self._args, **kwargs)
            self.done.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc), traceback.format_exc())


# ------------------------------------------------------------
# Worker spesifik (dibungkus FunctionWorker di view — definisi kelas
# eksplisit utk kontrak closeEvent MainWindow)
# ------------------------------------------------------------

def parse_deviasi_file_job(path: str) -> dict:
    """Baca file deviasi bulan lalu (pure — deviasi_file.parse_deviasi_file)."""
    from src.business.deviasi_file import parse_deviasi_file
    return parse_deviasi_file(path)
