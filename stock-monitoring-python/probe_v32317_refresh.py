"""probe_v32317_refresh.py — probe E2E ↻ Refresh File Sumber (Qt).

Verifikasi FIX-5 (v3.23.17):
A. Dialog terbuka + scan sumber benar (file mock ditemukan, urut).
B. File BERUBAH sejak run terakhir → tercentang default + badge
   '● berubah'; toggle per-baris bekerja; selected_paths benar.
C. AKAR BUG dulu (invalidasi tak pernah jalan — nama fungsi tebakan
   tidak ada): win._refresh_sources(paths) kini benar-benar
   MENGHAPUS entry read-cache file terpilih (read_cache_invalidate asli)
   + pipeline re-run selesai.
D. Refresh SEMUA (None) → seluruh cache terbuang + re-run.
E. last_run_started_at tercatat saat pipeline MULAI (basis ● berubah).
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.ui_qt._qtbootstrap import ensure_qt_system_libs
ensure_qt_system_libs()

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

_QAPP = QApplication.instance() or QApplication(sys.argv[:1])
RESULTS: list = []


def check(name, ok, detail=""):
    RESULTS.append(bool(ok))
    print(("  PASS " if ok else "  FAIL ") + name +
          (f" [{detail}]" if detail else ""))


def spin(ms=40):
    _QAPP.processEvents()
    QTimer.singleShot(ms, _QAPP.quit)
    _QAPP.exec()


def wait_until(fn, timeout=180.0):
    import time as _t
    t0 = _t.monotonic()
    while _t.monotonic() - t0 < timeout:
        _QAPP.processEvents()
        try:
            if fn():
                return True
        except Exception:
            pass
        _t.sleep(0.02)
    return False


def main() -> int:
    import tempfile
    import time
    from pathlib import Path
    tmpdir = Path(tempfile.mkdtemp(prefix="sm_refresh_"))

    import src.business.followup as _bfu
    import src.ui.followup as _fu
    _fu._BASE = tmpdir
    _bfu._BASE = tmpdir

    from test_ui_qt import _build_mock_dataset
    mock_cfg = _build_mock_dataset(tmpdir)
    import src.ui_qt.views.config_view as _cvmod
    _cvmod.config_path = lambda: mock_cfg

    from src.ui_qt.app import MainWindow
    win = MainWindow()
    win.show()
    spin(50)

    # --- run pipeline #1 (isi read-cache) -----------------------------
    from src.ui_qt.workers import PipelineWorker
    proses = win._views["proses"]
    done_res: dict = {}

    def _on_done(result):
        done_res["result"] = result
        proses._on_done(result)

    w = PipelineWorker(parent=proses, config_path=str(mock_cfg))
    w.done.connect(_on_done)
    w.finished.connect(w.deleteLater)
    t_start = time.time()
    # probe memanggil worker langsung (bukan proses._start — butuh
    # config_path mock) — catat waktu mulai manual (pola yang dilakukan
    # proses._start; E1 memverifikasi sumbernya lewat inspect).
    win.ctx.last_run_started_at = t_start
    w.start()
    wait_until(lambda: bool(done_res), timeout=180.0)
    spin(120)
    import inspect as _insp
    check("E1: proses._start mencatat waktu MULAI (sumber — basis "
          "flag ● berubah)",
          "last_run_started_at" in _insp.getsource(type(proses)._start)
          and win.ctx.last_run_started_at is not None,
          f"start={win.ctx.last_run_started_at}")

    from src.pipeline import helpers as _H
    n_ent, n_files, _hit, _miss = _H.read_cache_stats()
    check("A0: read-cache terisi pasca run #1",
          n_files > 0, f"entries={n_ent} files={n_files}")

    # --- (A/B) dialog scan + file berubah ------------------------------
    from src.config import Config
    cfg = Config(str(mock_cfg))
    # sentuh satu file sumber SEKARANG (setelah run #1 mulai) → 'berubah'
    rekap_x = tmpdir / "9.NEW QUERY" / "1. DEVIASI WEEKLY" / "MLGPAR.xlsx"
    os.utime(rekap_x, (time.time() + 2, time.time() + 2))
    from src.ui_qt.refresh_sources import RefreshSourcesDialog
    dlg = RefreshSourcesDialog(
        win, cfg, last_run_at=win.ctx.last_run_started_at,
        on_refresh=lambda p: None, can_refresh=lambda: True)
    spin(30)
    check("A1: dialog scan file sumber (baris > 0)",
          dlg._table.rowCount() > 0, f"rows={dlg._table.rowCount()}")
    chg = [i for i, e in enumerate(dlg._entries if hasattr(dlg, '_entries') else []  # noqa: E501
             ) if e["changed"]]
    check("B1: file yang DISENTUH ditandai berubah + tercentang",
          len(chg) == 1 and chg[0] in dlg._checked,
          f"changed={chg} checked={sorted(dlg._checked)}")
    it_d = dlg._table.item(chg[0], 3) if chg else None
    check("B2: sel Diubah berbadge '● berubah'",
          it_d is not None and "berubah" in it_d.text(),
          f"text={it_d.text() if it_d else None}")
    # toggle baris lain: klik baris ke-0 data
    other = next((i for i in range(len(dlg._entries))
                  if i not in chg and not dlg._entries[i].get("missing")),
                 None)
    if other is not None:
        dlg._toggle_row(other, 0)
        check("B3: toggle per-baris menambah seleksi",
              other in dlg._checked and len(dlg._checked) == 2,
              f"checked={sorted(dlg._checked)}")
        dlg._toggle_row(other, 0)
    paths_sel = dlg.selected_paths()
    check("B4: selected_paths = file yang berubah",
          len(paths_sel) == 1 and os.path.abspath(paths_sel[0]) ==
          os.path.abspath(str(rekap_x)), f"paths={paths_sel}")
    dlg.close()
    spin(20)

    # --- (C) invalidasi selektif + re-run ------------------------------
    n_before = _H.read_cache_invalidate(None)  # bersihkan semua dulu
    # isi ulang via run #2 TANPA refresh → cache terisi lagi
    done_res.clear()
    # run #2 juga perlu timestamp (pola _start)
    win.ctx.last_run_started_at = time.time()
    w2 = PipelineWorker(parent=proses, config_path=str(mock_cfg))
    w2.done.connect(_on_done)
    w2.finished.connect(w2.deleteLater)
    w2.start()
    wait_until(lambda: bool(done_res), timeout=180.0)
    spin(120)
    _e2, _f2, _h2, _m2 = _H.read_cache_stats()
    check("C0: cache terisi ulang pasca run #2",
          _f2 > 0, f"files={_f2}")

    class _Stop(Exception):
        pass

    # jalur refresh: invalidasi SELEKTIF file berubah → re-run
    started: dict = {}

    def _fake_start():
        started["called"] = True
        raise _Stop  # jangan benar-benar menjalankan worker di probe

    orig_start = proses._start
    proses._start = _fake_start
    try:
        win._refresh_sources([str(rekap_x)])
    except _Stop:
        pass
    proses._start = orig_start
    _e3, _f3, _h3, _m3 = _H.read_cache_stats()
    check("C1: invalidasi selektif MENGGUGURKAN entry file itu "
          "(read_cache_invalidate asli — akar bug 'tidak terjadi apa "
          "apa')",
          _f3 == _f2 - 1 and started.get("called") is True,
          f"files={_f2} → {_f3}")
    # log [REFRESH] muncul di ctx
    check("C2: log [REFRESH] tercatat",
          any("[REFRESH]" in ln for ln in win.ctx.log_lines),
          "log_lines")

    # --- (D) refresh SEMUA --------------------------------------------
    started.clear()

    def _fake_start2():
        started["called"] = True

    proses._start = _fake_start2
    win._refresh_sources(None)
    proses._start = orig_start
    _e4, _f4, _h4, _m4 = _H.read_cache_stats()
    check("D1: refresh SEMUA mengosongkan seluruh cache + re-run",
          _f4 == 0 and _e4 == 0 and started.get("called") is True,
          f"files={_f4} entries={_e4}")

    # --- gate: pipeline hidup → tolak (cache tak dibuang) ---------------
    win.ctx.is_running = True
    _e5, _f5, _h5, _m5 = _H.read_cache_stats()
    from PySide6.QtWidgets import QMessageBox  # noqa: E402
    _orig_info = QMessageBox.information
    called_info: list = []
    QMessageBox.information = staticmethod(
        lambda *a, **k: called_info.append(a) or None)
    win._refresh_sources(None)
    QMessageBox.information = _orig_info
    win.ctx.is_running = False
    _e6, _f6, _h6, _m6 = _H.read_cache_stats()
    check("E2: gate pipeline-hidup menolak refresh (cache utuh)",
          bool(called_info) and _f6 == _f5,
          f"info={len(called_info)} files={_f5}→{_f6}")

    try:
        win.close()
    finally:
        spin(20)
    n_pass = sum(RESULTS)
    print(f"\nPROBE: {n_pass} PASS · {len(RESULTS) - n_pass} FAIL")
    return 0 if n_pass == len(RESULTS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
