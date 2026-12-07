#!/usr/bin/env python3
"""
peak_probe.py — PROBE RAM TERISOLASI per-fungsi engine (v3.23.15).

Ukuran `peak_delta_mb` pada engine_bench (fungsi berurutan dalam SATU
proses) terdistorsi reuse-arena pymalloc: fungsi kedua memakai memori
yang SUDAH dialokasikan fungsi pertama (delta kecil palsu). Probe ini
menjalankan SATU fungsi dalam PROSES SEGAR (dataset dibangun dulu,
gc.collect, baru ukur) → atribusi peak per-fungsi bersih.

Fungsi @ skala 900k (synth_data.make_big_append1(60, 54) — deterministik
sama dengan engine_bench): _pair_frames · _pair_series_maps(h=25) ·
_pair_kategori_map · detect_shift_anomalies (radar flow penuh, memo
dibersihkan).

Metode: RSS sampler 20 ms level proses; delta = peak − base (base = RSS
setelah dataset + import, sebelum panggilan). Reps default 1 (proses
segar per panggilan adalah bentuk isolasi utamanya).

Pemakaian:
    python3 benchmarks/peak_probe.py --fn pair_frames --tag before
    python3 benchmarks/peak_probe.py --fn all --tag after --reps 3
"""
from __future__ import annotations

import argparse
import gc
import json
import threading
import time
from datetime import UTC, datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
import sys

sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

RESULTS_DIR = Path(__file__).resolve().parent / "results"
FNS = ("pair_frames", "pair_series_maps", "pair_kategori_map",
       "radar_flow")
SCALE_900K = (60, 54)   # identik engine_bench.py


def rss_mb() -> float:
    import psutil
    return psutil.Process().memory_info().rss / (1024 * 1024)


class PeakSampler:
    def __init__(self, period: float = 0.02):
        self.peak = rss_mb()
        self._stop = threading.Event()
        self._t = threading.Thread(target=self._run, daemon=True)
        self._period = period

    def _run(self):
        while not self._stop.is_set():
            self.peak = max(self.peak, rss_mb())
            time.sleep(self._period)

    def __enter__(self):
        self._t.start()
        return self

    def __exit__(self, *a):
        self._stop.set()
        self._t.join(timeout=1.0)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fn", default="all",
                    choices=list(FNS) + ["all"])
    ap.add_argument("--tag", default="custom")
    ap.add_argument("--reps", type=int, default=1)
    a = ap.parse_args()

    import numpy as np
    import pandas as pd
    import psutil

    from benchmarks import synth_data as sd
    from src.business import anomali_shift, radar_engine

    out = {
        "kind": "peak_probe",
        "tag": a.tag,
        "started_utc": datetime.now(UTC).isoformat(),
        "machine": {"cpu": __import__("os").cpu_count(),
                    "ram_total_mb": round(psutil.virtual_memory().total
                                          / (1024 * 1024), 1),
                    "python": sys.version.split()[0]},
        "env": {"pandas": pd.__version__, "numpy": np.__version__},
        "scale": {"restos": SCALE_900K[0], "barang": SCALE_900K[1]},
        "reps": a.reps,
        "fns": {},
    }
    df, n_pairs = sd.make_big_append1(*SCALE_900K)
    out["data"] = {"rows": len(df), "pairs": n_pairs}

    fns = FNS if a.fn == "all" else (a.fn,)
    for fn in fns:
        best, peak_best, out_len = None, None, None
        for _ in range(a.reps):
            gc.collect()
            base = rss_mb()
            call = {
                "pair_frames": lambda: anomali_shift._pair_frames(df),
                "pair_series_maps":
                    lambda: radar_engine._pair_series_maps(df, 25),
                "pair_kategori_map":
                    lambda: radar_engine._pair_kategori_map(df),
                "radar_flow": lambda: (anomali_shift._MEMO.clear(),
                                        anomali_shift.detect_shift_anomalies(
                                            df, 25))[-1],
            }[fn]
            with PeakSampler() as ps:
                t0 = time.perf_counter()
                r = call()
                dt = time.perf_counter() - t0
            best = dt if best is None else min(best, dt)
            peak_best = (ps.peak - base) if peak_best is None else max(
                peak_best, ps.peak - base)
            out_len = len(r) if hasattr(r, "__len__") else None
            del r
            gc.collect()
        rec = {"s": round(best, 3), "peak_delta_mb": round(peak_best, 1),
               "base_mb": round(base, 1)}
        if out_len is not None:
            rec["out_len"] = out_len
        out["fns"][fn] = rec
        print(f"  {fn:20s} {rec['s']:8.3f}s  peak+{rec['peak_delta_mb']:7.1f}MB")

    out["finished_utc"] = datetime.now(UTC).isoformat()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = RESULTS_DIR / (
        f"peak_probe_{a.tag}_{datetime.now().strftime('%Y%m%d_%H%M')}.json")
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False),
                    encoding="utf-8")
    print(f"→ {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
