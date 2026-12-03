"""profile_filter_qt.py — Profiling bottleneck FILTER (master task v3.23.4 Tahap 2A).

Membuktikan bagian mana dari alur filter yang paling mahal:
  1. _prepare_rows (engine — filter vectorized + loop formatting per baris)
  2. _render_rows  (view — loop bangun DataFrame + set_dataframe/snapshot)

Metode: cProfile pada _refresh(sync=True) dengan kategori 'Semua' SETELAH
first render (shared pivot cache HIT — isolasi jalur filter murni),
dataset sintetis 300k (skala benchmark produksi).

Pemakaian:
  QT_QPA_PLATFORM=offscreen python tools/profile_filter_qt.py \
      [--target-rows 300000] [--phase all]
"""
import argparse
import cProfile
import io
import os
import pstats
import sys
import tempfile
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target-rows", type=int, default=300000)
    ap.add_argument("--phase", default="all",
                    choices=["all", "prepare", "render"])
    a = ap.parse_args()

    from benchmarks import synth_data as sd
    jenis_n = len(sd.APPEND1_JENIS)
    dates_n = 31
    target = a.target_rows
    best = None
    for r in (6, 8, 10, 12, 16, 20, 24, 30, 40, 60, 80):
        b = max(1, round(target / (jenis_n * dates_n * r)))
        rows = r * b * jenis_n * dates_n
        if best is None or abs(rows - target) < abs(best[2] - target):
            best = (r, b, rows)
    restos, barang = best[0], best[1]

    t0 = time.perf_counter()
    df, n_pairs = sd.make_big_append1(restos, barang)
    print(f"dataset: {len(df)} rows ({n_pairs} pairs) "
          f"gen {time.perf_counter() - t0:.2f}s")

    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()

    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication(sys.argv[:1])

    import src.ui.followup as _fu
    from src.ui_qt.app import MainWindow
    _fu._BASE = Path(tempfile.gettempdir()) / "profile_qt_followup"
    _fu._BASE.mkdir(parents=True, exist_ok=True)
    win = MainWindow()
    win.show()

    def pump(ms: int = 20) -> None:
        from PySide6.QtCore import QEventLoop
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    dev = win._views["dev_gr"]

    t0 = time.perf_counter()
    win.ctx.set_dataset(df, None, None, None)
    while dev._table.model_().rowCount() == 0 or dev._busy:
        pump(15)
        if time.perf_counter() - t0 > 600:
            print("TIMEOUT first render")
            return 1
    print(f"first render done ({time.perf_counter() - t0:.2f}s), "
          f"rows={dev._table.model_().rowCount()}")

    # Kategori 'Semua' — jalur filter (cache pivot HIT)
    cb = dev._cb_kategori
    idx_semua = next((i for i in range(cb.count())
                      if cb.itemText(i) == "Semua"), -1)
    if idx_semua >= 0:
        cb.setCurrentIndex(idx_semua)
    while dev._busy:
        pump(15)

    # --- warm-up + pengukuran wall-clock (tanpa profiler) ----------
    dev._refresh(sync=True)
    t0 = time.perf_counter()
    dev._refresh(sync=True)
    wall = time.perf_counter() - t0
    n_rows = dev._table.model_().rowCount()
    print(f"\n=== WALL CLOCK filter refresh (sync, cache hit): "
          f"{wall:.3f}s · {n_rows} baris ===\n")

    def dump(prof: cProfile.Profile, title: str, top: int = 28) -> None:
        s = io.StringIO()
        st = pstats.Stats(prof, stream=s)
        st.sort_stats("cumulative")
        st.print_stats(top)
        print(f"\n########## {title} ##########")
        print(s.getvalue())
        s2 = io.StringIO()
        st2 = pstats.Stats(prof, stream=s2)
        st2.sort_stats("tottime")
        st2.print_stats(top)
        print(f"\n########## {title} — SORT TOTTIME ##########")
        print(s2.getvalue())

    if a.phase in ("all", "prepare"):
        prof = cProfile.Profile()
        prof.enable()
        dev._refresh(sync=True)
        prof.disable()
        dump(prof, "PHASE FULL _refresh(sync) — compute+render")

    if a.phase in ("all", "render"):
        # Isolasi render: jalankan compute sekali, ambil payload, profil
        # _render_rows saja.
        st_copy = {
            "col_sel": {c: s for c, s in dev._col_sel.items()
                        if s is not None},
            "tanggal_h": dev.engine.tanggal_h,
            "kategori": dev._kategori_sel,
            "aktif": dev._aktif_sel,
            "cek": dev._cek_sel,
        }
        payload = dev.engine._prepare_rows(st_copy)
        prof = cProfile.Profile()
        prof.enable()
        dev._render_rows(payload)
        prof.disable()
        dump(prof, "PHASE _render_rows ONLY (main thread)")

    win.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
