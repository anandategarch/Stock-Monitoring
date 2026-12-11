#!/usr/bin/env python3
"""
engine_bench.py — Benchmark ENGINE maps pra/sesudah optimasi
(perf/v3.23.15-zero-logic) pada 4 skala baris (100k/300k/600k/900k).

Fungsi PRODUKSI yang diukur (nama fungsi sama di kedua sisi — before =
worktree baseline 728008f, after = branch perf; script identik):
  1. anomali_shift._pair_frames        (900k kelas — loop per-baris)
  2. radar_engine._pair_series_maps    (3 jenis × baris)
  3. radar_engine._pair_kategori_map   (baris)
  4. anomali_shift.detect_shift_anomalies (radar flow PENUH — memo dibersihkan)
  5. com_analisa.com_gap_map           (cold — data segar per repetisi)
  6. series.map(_fmt_num) vs helpers.map_unique (bila tersedia)
  7. widgets_base.filter_disp_mask     (900k string terformat)
  8. .map(norm) vs norm_*_key_series  (twin kunci — bila tersedia)

Metode: 3 repetisi × min (noise-resistant) + sampler RSS 50ms (peak OS,
level proses — mirror benchmark_pipeline). Checksum output diri fungsi
dihitung (fingerprint before==after WAJIB identik).

Output: benchmarks/results/engine_bench_<tag>_<timestamp>.json
psutil = tooling benchmark, BUKAN dependency runtime app.
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
import os
import sys
import threading
import time
from datetime import UTC, datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import psutil

PROC = psutil.Process()


def rss_mb() -> float:
    return PROC.memory_info().rss / (1024 * 1024)


class PeakSampler:
    def __init__(self):
        self.peak = rss_mb()
        self._stop = threading.Event()
        self._t = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        while not self._stop.is_set():
            self.peak = max(self.peak, rss_mb())
            time.sleep(0.05)

    def __enter__(self):
        self._t.start()
        return self

    def __exit__(self, *a):
        self._stop.set()
        self._t.join(timeout=1.0)


def _digest(obj) -> str:
    """Fingerprint ringan hasil fungsi (dict/DataFrame/tuple)."""
    h = hashlib.sha1()
    def walk(o):
        if o is None:
            h.update(b"N")
        elif isinstance(o, dict):
            h.update(b"D")
            for k, v in o.items():
                walk(k); walk(v)
        elif isinstance(o, (list, tuple)):
            h.update(b"L")
            for v in o:
                walk(v)
        elif isinstance(o, float):
            h.update(repr(o).encode())
        else:
            h.update(str(o).encode())
    try:
        walk(obj)
        return h.hexdigest()[:12]
    except Exception:
        return "?"


def bench(fn, reps: int = 3):
    """3 repetisi — return (best_s, peak_mb, digest hasil terakhir)."""
    best, peak, digest = None, 0.0, None
    for _ in range(reps):
        gc.collect()
        base = rss_mb()
        with PeakSampler() as ps:
            t0 = time.perf_counter()
            out = fn()
            dt = time.perf_counter() - t0
        peak = max(peak, ps.peak - base)
        best = dt if best is None else min(best, dt)
        digest = _digest(out)
        del out
    return round(best, 4), round(peak, 1), digest


def make_com_data(n_pairs: int, days: int = 8, seed: int = 20260901):
    import numpy as np
    import pandas as pd
    rng = np.random.default_rng(seed)
    rows = []
    for p in range(n_pairs):
        b = f"BRG SYN {p % 4000:04d} (V.20)"
        r = f"RS{p % 300:02d}"
        for t in (-26, -25):
            if rng.random() < 0.8:
                rows.append((b, r, float(t), "1.SO",
                             float(rng.integers(0, 80)), "KAT", "GR"))
        for t in range(1, days + 1):
            for j, hi, lo in (("1.SO", 80, 0), ("4.IN", 40, 0),
                              ("8.BARANG KELUAR", 60, 0),
                              ("9.ACR", 60, 0)):
                if rng.random() < 0.85:
                    rows.append((b, r, float(t), j,
                                 float(rng.integers(lo, hi)), "KAT", "GR"))
        if rng.random() < 0.6:
            rows.append((b, r, 1.0, "SALDO AWAL",
                         float(rng.integers(0, 50)), "KAT", "GR"))
    df = pd.DataFrame(rows, columns=["Nama Barang", "NAMA RESTO", "Tanggal",
                                     "JENIS", "NILAI", "KATEGORI", "SATUAN"])
    return df


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tag", default="custom")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--scales", default="100k,300k,600k,900k")
    a = ap.parse_args()
    # v-audit: reps 0/negatif → best=None di bench() → round(None) TypeError
    a.reps = max(1, a.reps)

    import numpy as np
    import pandas as pd

    import synth_data
    from src.business import anomali_shift, com_analisa, radar_engine
    from src.business.deviasi_engine import DeviasiEngineMixin
    from src.business.widgets_base import filter_disp_mask
    from src.pipeline.helpers import (
        norm_nama_barang_key,
        norm_nama_resto_key,
    )
    try:
        from src.pipeline.helpers import map_unique
    except ImportError:
        map_unique = None
    try:
        from src.pipeline.helpers import norm_nama_barang_key_series
    except ImportError:
        norm_nama_barang_key_series = None

    # pasangan (restos, barang) per skala → baris = pairs × 9 × 31
    SCALE_SHAPES = {
        "100k": (26, 14), "300k": (36, 30),
        "600k": (48, 45), "900k": (60, 54),
    }
    out = {
        "kind": "engine_bench",
        "tag": a.tag,
        "started_utc": datetime.now(UTC).isoformat(),
        "machine": {"cpu": os.cpu_count(),
                    "ram_total_mb": round(
                        psutil.virtual_memory().total / (1024 * 1024), 1),
                    "python": sys.version.split()[0]},
        "env": {"pandas": pd.__version__, "numpy": np.__version__,
                "map_unique": map_unique is not None,
                "twin_series": norm_nama_barang_key_series is not None},
        "reps": a.reps,
        "scales": {},
    }

    # v-audit: toleransi spasi/typo pada --scales ("100k, 300k") — tanpa
    # strip + validasi ini pemakaian salah menabrak KeyError mentah.
    # Validasi SEBELUM loop agar salah ketik tak menjalankan benchmark
    # sia-sia terlebih dahulu.
    scales = [s.strip() for s in a.scales.split(",") if s.strip()]
    for s in scales:
        if s not in SCALE_SHAPES:
            print(f"[engine_bench] skala tak dikenal: '{s}' — "
                  f"pilihan valid: {', '.join(SCALE_SHAPES)}")
            raise SystemExit(2)

    for scale in scales:
        n_restos, n_barangs = SCALE_SHAPES[scale]
        df, n_pairs = synth_data.make_big_append1(n_restos, n_barangs)
        nrows = len(df)
        print(f"\n=== skala {scale}: {nrows} baris, {n_pairs} pasangan ===")
        rec: dict = {"rows": int(nrows), "pairs": int(n_pairs)}

        # 1. _pair_frames
        # v-audit: bind loop var sebagai default arg agar closure tak
        # rusak oleh `del` di akhir iterasi (F821/B023).
        t, pk, dg = bench(lambda df=df: anomali_shift._pair_frames(df),
                          a.reps)
        rec["pair_frames_s"] = t
        rec["pair_frames_peak_mb"] = pk
        rec["pair_frames_digest"] = dg
        print(f"  _pair_frames        {t:8.3f}s  peak+{pk:7.1f}MB  dg={dg}")

        # 2. _pair_series_maps
        t, pk, dg = bench(
            lambda df=df: radar_engine._pair_series_maps(df, 25), a.reps)
        rec["pair_series_maps_s"] = t
        rec["pair_series_maps_peak_mb"] = pk
        rec["pair_series_maps_digest"] = dg
        print(f"  _pair_series_maps  {t:8.3f}s  peak+{pk:7.1f}MB  dg={dg}")

        # 3. _pair_kategori_map
        t, pk, dg = bench(
            lambda df=df: radar_engine._pair_kategori_map(df), a.reps)
        rec["pair_kategori_map_s"] = t
        rec["pair_kategori_map_peak_mb"] = pk
        rec["pair_kategori_map_digest"] = dg
        print(f"  _pair_kategori_map {t:8.3f}s  peak+{pk:7.1f}MB  dg={dg}")

        # 4. radar flow penuh (memo dibersihkan tiap panggil)
        def radar_flow(df=df):
            anomali_shift._MEMO.clear()
            return anomali_shift.detect_shift_anomalies(df, 25)
        t, pk, dg = bench(radar_flow, a.reps)
        rec["radar_flow_s"] = t
        rec["radar_flow_peak_mb"] = pk
        rec["radar_flow_rows"] = dg
        print(f"  detect_shift_full  {t:8.3f}s  peak+{pk:7.1f}MB  dg={dg}")

        # 5. com_gap_map (cold — data segar per repetisi)
        n_com_pairs = max(1, int(nrows / 48))
        comdfs = [make_com_data(n_com_pairs) for _ in range(a.reps)]
        it = iter(comdfs)
        # v-audit: bind iterator/counter loop (it, n_com_pairs) sebagai
        # default arg — nilai tercaptur saat def, bukan saat del/iterasi baru.
        def com_call(it=it, n_com_pairs=n_com_pairs):
            try:
                d = next(it)
            except StopIteration:
                d = make_com_data(n_com_pairs)
            return com_analisa.com_gap_map(d, 8, 0.0)
        t, pk, dg = bench(com_call, a.reps)
        rec["com_gap_map_s"] = t
        rec["com_gap_map_pairs"] = n_com_pairs
        rec["com_gap_map_digest"] = dg
        print(f"  com_gap_map({n_com_pairs}p) {t:6.3f}s  peak+{pk:7.1f}MB  dg={dg}")
        del comdfs

        # 6. format kolom: .map vs map_unique
        num = pd.Series(
            np.random.default_rng(7).normal(0, 500, nrows).round(2),
            name="v")
        t, pk, dg = bench(
            lambda num=num: num.map(DeviasiEngineMixin._fmt_num), a.reps)
        rec["fmt_map_s"] = t
        print(f"  .map(_fmt_num)     {t:8.3f}s  peak+{pk:7.1f}MB")
        if map_unique is not None:
            t, pk, dg = bench(
                lambda num=num: map_unique(num, DeviasiEngineMixin._fmt_num),
                a.reps)
            rec["fmt_map_unique_s"] = t
            print(f"  map_unique(fmt)   {t:8.3f}s  peak+{pk:7.1f}MB")

        # 7. filter_disp_mask pada string terformat 900k
        rngs = np.random.default_rng(11)
        fmt_s = pd.Series(rngs.choice(
            [f"BRG SYN {i:04d} (V.20)" for i in range(2000)]
            + ["RS01A", "GR", "PCS", "-", "(Kosong)"], nrows),
            dtype=object, name="c")
        sel = {"BRG SYN 0007 (V.20)", "GR", "RS01A"}
        t, pk, dg = bench(
            lambda fmt_s=fmt_s, sel=sel: filter_disp_mask(fmt_s, sel),
            a.reps)
        rec["filter_disp_mask_s"] = t
        rec["filter_disp_mask_pass"] = int(
            filter_disp_mask(fmt_s, sel).sum())
        print(f"  filter_disp_mask  {t:8.3f}s  peak+{pk:7.1f}MB")

        # 8. kunci pasangan: .map vs twin series
        names = pd.Series(
            rngs.choice([f"BRG SYN {i:04d} (V.20)" for i in range(3000)]
                        + ["100383.0", "A  B", "C.D.E"], nrows),
            dtype=object, name="n")
        t, pk, dg = bench(
            lambda names=names: names.map(norm_nama_barang_key), a.reps)
        rec["norm_map_s"] = t
        print(f"  .map(norm_barang) {t:8.3f}s  peak+{pk:7.1f}MB")
        if norm_nama_barang_key_series is not None:
            t, pk, dg = bench(
                lambda names=names: norm_nama_barang_key_series(names),
                a.reps)
            rec["norm_series_s"] = t
            print(f"  norm_series twin  {t:8.3f}s  peak+{pk:7.1f}MB")
        t, pk, dg = bench(
            lambda names=names: names.map(norm_nama_resto_key), a.reps)
        rec["norm_resto_map_s"] = t
        print(f"  .map(norm_resto)  {t:8.3f}s  peak+{pk:7.1f}MB")

        out["scales"][scale] = rec
        del df, num, fmt_s, names
        gc.collect()

    out["finished_utc"] = datetime.now(UTC).isoformat()
    res_dir = PROJECT_ROOT / "benchmarks" / "results"
    res_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = res_dir / f"engine_bench_{a.tag}_{ts}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"\n[engine_bench] tersimpan: {path}")


if __name__ == "__main__":
    main()
