"""profile_memory_qt.py — Profiling MEMORI per-fase (master task v3.23.4 Tahap 3A).

Membuktikan KONSUMEN memori nyata (bukan menebak) pada dataset besar:
mengukur RSS (psutil) + ``DataFrame.memory_usage(deep=True)`` untuk objek
besar di tiap fase:

  1. startup          — QApplication + MainWindow
  2. dataset          — generator df in-memory (belum dipakai view)
  3. set_dataset      — ctx menampung df + semua view load_data
  4. first render GR  — compute pivot + render tabel deviasi GR
  5. tab lain on_shown — pivot · dev_pcs · radar · in_selisih · nominal ·
                         followup · rincian (cache masing-masing)
  6. filter refresh   — jalur filter (cache combo HIT)
  7. dataset BARU     — pergantian dataset (deteksi objek lama tertahan)
  8. teardown         — setelah close window

Juga menghitung identitas objek (id) untuk mendeteksi DataFrame yang sama
disimpan di beberapa tempat vs salinan independen.

Pemakaian:
  QT_QPA_PLATFORM=offscreen python tools/profile_memory_qt.py \
      [--target-rows 900000]
"""
import argparse
import gc
import os
import sys
import tempfile
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pandas as pd
import psutil

PROC = psutil.Process()


def rss_mb() -> float:
    return PROC.memory_info().rss / (1024 * 1024)


def df_mb(df) -> float:
    try:
        return round(float(df.memory_usage(deep=True).sum())
                     / (1024 * 1024), 1)
    except Exception:
        return -1.0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target-rows", type=int, default=900000)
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

    marks: list[tuple[str, float]] = []

    def mark(label: str) -> float:
        gc.collect()
        v = rss_mb()
        marks.append((label, v))
        print(f"  [{label:28s}] RSS {v:8.1f} MB")
        return v

    print("=" * 66)
    print(f"  PROFILING MEMORI — target {a.target_rows} baris "
          f"(restos={restos} barang={barang})")
    print("=" * 66)

    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication(sys.argv[:1])

    import src.ui.followup as _fu
    _fu._BASE = Path(tempfile.gettempdir()) / "profile_mem_qt"
    _fu._BASE.mkdir(parents=True, exist_ok=True)

    from src.ui_qt.app import MainWindow
    mark("1 startup")

    def pump(ms: int = 15) -> None:
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def wait_dev(dev, timeout: float = 600.0) -> None:
        t0 = time.perf_counter()
        while dev._busy or getattr(dev, "_pending", False):
            pump(15)
            if time.perf_counter() - t0 > timeout:
                print("    !! timeout wait render")
                return
        pump(30)

    df, n_pairs = sd.make_big_append1(restos, barang)
    print(f"  dataset: {len(df)} baris ({n_pairs} pasangan) "
          f"df_mem={df_mb(df)} MB")
    mark("2 dataset in-memory")

    win = MainWindow()
    win.show()
    pump(50)
    mark("3 window build")

    win.ctx.set_dataset(df, pd.DataFrame(), pd.DataFrame(), None)
    dev = win._views["dev_gr"]
    t0 = time.perf_counter()
    while dev._table.model_().rowCount() == 0:
        pump(15)
        if time.perf_counter() - t0 > 600:
            break
    wait_dev(dev)
    print(f"    first render GR selesai ({time.perf_counter() - t0:.1f}s)")
    mark("4 first render GR")

    # --- objek besar pasca first render ----------------------------
    def dump_objects(stage: str, _win) -> None:
        print(f"  --- objek besar ({stage}) ---")
        ctx = _win.ctx
        dev_gr = _win._views["dev_gr"]
        dev_pcs = _win._views["dev_pcs"]
        rows = []
        rows.append(("ctx.append1_df", df_mb(ctx.append1_df),
                     id(ctx.append1_df)))
        for nm, d in (("eng.data GR", dev_gr.engine.data),
                      ("eng.data PCS", dev_pcs.engine.data)):
            rows.append((nm, df_mb(d), id(d)))
        piv = getattr(dev_gr.engine, "_cached_pivot", None)
        rows.append(("pivot GR (cached)", df_mb(piv), id(piv)))
        sc = getattr(dev_gr, "_shared_cache", None)
        if sc is not None:
            with sc.lock:
                n_ent = len(getattr(sc, "_store", {})
                            ) if hasattr(sc, "_store") else -1
            rows.append(("SharedPivotCache entries", float(n_ent), 0))
        m = dev_gr._table.model_()
        rows.append(("model df GR", df_mb(m.dataframe), id(m.dataframe)))
        rows.append(("model _arr GR (obj)",
                     round((m._arr.nbytes / 1048576), 1)
                     if m._arr is not None else 0.0, id(m._arr)))
        rows.append(("model _texts GR",
                     float(len(m._texts)), 0))
        in_sel = _win._views["in_selisih"]
        base = getattr(in_sel, "_cached_base", None)
        if base is not None:
            rows.append(("in_selisih _cached_base", df_mb(base),
                         id(base)))
        nom = _win._views["nominal"]
        for attr in ("_result_df", "_cached_base"):
            v = getattr(nom, attr, None)
            if v is not None:
                rows.append((f"nominal {attr}", df_mb(v), id(v)))
        for nm, mb, oid in rows:
            print(f"    {nm:28s} {mb:>9} {'MB' if mb >= 1 else ''}"
                  f"  id={oid}")

    dump_objects("first render GR", win)

    # --- buka semua tab (cache tiap view) ---------------------------
    for key in ("pivot", "dev_pcs", "radar", "in_selisih", "nominal",
                "followup", "rincian"):
        v = win._views[key]
        try:
            v.on_shown()
            v.ensure_refreshed() if hasattr(v, "ensure_refreshed") \
                else None
        except Exception as e:
            print(f"    on_shown {key}: {e}")
        pump(50)
        d = getattr(v, "_busy", False)
        if d:
            wait_dev(v)
    mark("5 semua tab on_shown")
    dump_objects("semua tab", win)

    # --- filter refresh (cache combo HIT) ---------------------------
    dev._on_header_filter("Satuan", ["GR"])
    wait_dev(dev)
    mark("6 filter refresh")

    # --- dataset BARU (deteksi objek tertahan) ----------------------
    df2, _ = sd.make_big_append1(8, 40)  # ukuran beda supaya kelihatan
    print(f"  dataset BARU: {len(df2)} baris df_mem={df_mb(df2)} MB")
    win.ctx.set_dataset(df2, pd.DataFrame(), pd.DataFrame(), None)
    t0 = time.perf_counter()
    while (dev._table.model_().rowCount() == 0
           or dev._busy) and time.perf_counter() - t0 < 600:
        pump(15)
    wait_dev(dev)
    mark("7 dataset baru render")
    dump_objects("dataset baru", win)
    print(f"    df LAMA masih hidup? "
          f"refs-append1={'YA' if any(
              id(x) == id(df) for x in [win.ctx.append1_df,
                                        dev.engine.data]) else 'TIDAK'}")

    win.close()
    del win
    gc.collect()
    mark("8 teardown (window close)")

    print("\n  === RINGKASAN RSS ===")
    prev = None
    for label, v in marks:
        delta = f" (+{v - prev:.1f})" if prev is not None else ""
        print(f"    {label:28s} {v:8.1f} MB{delta}")
        prev = v
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
