"""profile_mem_engines.py — Kontribusi MEMORI per ENGINE pada data 900k
(master task v3.23.4 Tahap 3A).

Memanggil TiAP engine compute SECARA TERPISAH pada dataset identik dgn
peak-RSS sampler (thread 20ms) — memisahkan kontributor nyata:
_compute_pivot · hitung_saldo_minus_pairs · _prepare_rows ·
in_selisih _compute_base · nominal _compute_resto.

Pemakaian:
  QT_QPA_PLATFORM=offscreen python tools/profile_mem_engines.py \
      [--target-rows 900000]
"""
import argparse
import gc
import os
import sys
import threading
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pandas as pd
import psutil

PROC = psutil.Process()


def rss() -> float:
    return PROC.memory_info().rss / (1024 * 1024)


class Peak:
    def __init__(self):
        self.peak = rss()
        self._stop = threading.Event()
        self._t = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        while not self._stop.is_set():
            self.peak = max(self.peak, rss())
            time.sleep(0.02)

    def __enter__(self):
        self._t.start()
        return self

    def __exit__(self, *a):
        self._stop.set()
        self._t.join(timeout=1.0)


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
    df, n_pairs = sd.make_big_append1(restos, barang)
    print(f"dataset {len(df)} baris ({n_pairs} pasangan) · "
          f"RSS awal {rss():.1f} MB")

    results = []

    def run(name, fn):
        gc.collect()
        base = rss()
        t0 = time.perf_counter()
        with Peak() as pk:
            try:
                out = fn()
                ok = "OK"
            except Exception as e:
                out, ok = None, f"ERR {type(e).__name__}: {e}"
        gc.collect()
        after = rss()
        dur = time.perf_counter() - t0
        results.append((name, base, pk.peak, after, dur, ok))
        print(f"  {name:34s} base {base:7.1f} → peak {pk.peak:7.1f} "
              f"(+{pk.peak - base:6.1f}) → after {after:7.1f} "
              f"({dur:5.1f}s) {ok}")
        return out

    # ---- engine deviasi (mixin langsung — tanpa Qt) -----------------
    from src.business.deviasi_engine import DeviasiEngineMixin

    class Eng(DeviasiEngineMixin):
        pass

    eng = Eng()
    eng.data = df
    eng.tanggal_h = 25
    eng.in_detail = pd.DataFrame()
    eng.saldo_sistem_map = {}
    eng.harga_map = {}
    eng.konversi_map = None
    eng.satuan_mode = "GR"
    eng._tnum = None
    eng._tnum_data = None
    eng._ri_bal_cache = None
    eng._ri_bal_pairs = frozenset()
    eng._harga_pair_cache = None
    eng._aktif_lookup = {}
    eng._kategori_lookup = {}
    eng._so_source_lookup = {}
    eng._cached_pivot = None
    eng._cached_h = None

    pivot = run("_compute_pivot", lambda: eng._compute_pivot(
        df, 25, None, None))
    eng._cached_pivot = pivot
    eng._cached_h = 25

    st = {"col_sel": {}, "tanggal_h": 25, "kategori": None,
          "aktif": None, "cek": None}
    run("_prepare_rows (filter)", lambda: eng._prepare_rows(dict(st)))

    from src.business.nominal_common import hitung_saldo_minus_pairs
    stats: dict = {}
    run("hitung_saldo_minus_pairs", lambda: hitung_saldo_minus_pairs(
        df, 25, {}, mode_4217=True, stats_out=stats))

    # ---- in_selisih + nominal (butuh ctx-ish attrs) -----------------
    from src.business.in_selisih_engine import InSelisihEngineMixin

    class Eng2(InSelisihEngineMixin):
        pass

    eng2 = Eng2()
    eng2.data = df
    eng2.tanggal_h = 25
    for attr in ("_cached_base", "_cached_base_h", "_cached_base_mode"):
        if hasattr(eng2, attr):
            setattr(eng2, attr, None)
    run("in_selisih _compute_base", lambda: eng2._compute_base(
        {"tanggal_h": 25}))

    print("\n=== RINGKASAN (kontributor peak per engine) ===")
    for n, b, p, af, d, ok in results:
        print(f"  {n:34s} peak-delta {p - b:+8.1f} MB · "
              f"retained {af - b:+8.1f} MB · {d:5.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
