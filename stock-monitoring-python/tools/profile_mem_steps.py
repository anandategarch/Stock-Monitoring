"""profile_mem_steps.py — Biaya MEMORI per operasi pandas di jalur
compute pivot (master task v3.23.4 Tahap 3A — bukti granular).

Mereplikasi operasi-operasi pembuat salinan yang dipakai
``_compute_pivot`` (astype/concat/isin/boolean-index/assign/
drop_duplicates/pivot_table) pada dataset sintetis IDENTIK, mengukur
delta RSS + deep-size tiap langkah — menunjukkan KONTRIBUTOR nyata
tanpa menyentuh kode produksi.

Pemakaian:
  QT_QPA_PLATFORM=offscreen python tools/profile_mem_steps.py \
      [--target-rows 900000]
"""
import argparse
import gc
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pandas as pd
import psutil

PROC = psutil.Process()


def rss() -> float:
    return PROC.memory_info().rss / (1024 * 1024)


def df_mb(df) -> float:
    return round(float(df.memory_usage(deep=True).sum()) / (1024 * 1024), 1)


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

    df, _ = sd.make_big_append1(restos, barang)
    print(f"dataset {len(df)} baris · df deep={df_mb(df)} MB · "
          f"RSS awal {rss():.1f} MB")

    results: list[tuple[str, float, float]] = []

    def step(name, fn):
        gc.collect()
        r0 = rss()
        out = fn()
        gc.collect()
        d = rss() - r0
        results.append((name, d, rss()))
        print(f"  {name:44s} ΔRSS {d:+8.1f} MB  (total {rss():8.1f})")
        return out

    h = 25
    tanggal_range = [h - 2, h - 1, h, h + 1, h + 2]
    relevant_jenis = ["1.SO", "2.SALDO AKHIR", "4.IN", "9.ACR",
                      "8.BARANG KELUAR"]

    tnum = step("to_numeric(Tanggal) 900k", lambda: pd.to_numeric(
        df["Tanggal"], errors="coerce"))
    mask = step("mask JENIS.isin & tnum.isin", lambda: (
        df["JENIS"].isin(relevant_jenis)) & (tnum.isin(tanggal_range)))

    nb_str = step("astype(str) Nama Barang 900k",
                  lambda: df["Nama Barang"].astype(str))
    nr_str = step("astype(str) NAMA RESTO 900k",
                  lambda: df["NAMA RESTO"].astype(str))
    pair_full = step("pair_key concat 900k (PRODUKSI)",
                     lambda: nb_str + "\x1f" + nr_str)
    window_pairs = step("unique() pair window", lambda: pd.Index(
        pair_full[mask].unique()))
    saldo_t1 = step("mask saldo t=1", lambda: (
        df["JENIS"] == "2.SALDO AKHIR") & (tnum == 1))
    isin_full = step("pair_full.isin(window) 900k (PRODUKSI)",
                     lambda: pair_full.isin(window_pairs))
    print(f"    (isin_full match {int(isin_full.sum())} baris)")
    # VARIAN OPTIMASI: concat hanya subset
    def _pair_subset():
        pk_w = df["Nama Barang"].astype(str)[mask.to_numpy()] \
            + "\x1f" + df["NAMA RESTO"].astype(str)[mask.to_numpy()]
        return pk_w
    pk_w = step("VARIAN: pair concat subset window (~250k)", _pair_subset)
    wp2 = step("VARIAN: unique subset", lambda: pd.Index(pk_w.unique()))
    pk_s = step("VARIAN: pair concat saldo-t1 (~3k)", lambda:
                df["Nama Barang"].astype(str)[saldo_t1.to_numpy()]
                + "\x1f" + df["NAMA RESTO"].astype(str)[saldo_t1.to_numpy()])
    isin_s = step("VARIAN: isin saldo-only (~3k)", lambda:
                  pk_s.isin(wp2))
    print(f"    (isin saldo-only match {int(isin_s.sum())} baris)")

    df_filtered = step("df[mask] subset + assign Tanggal_num",
                       lambda: df[mask].assign(
                           Tanggal_num=tnum[mask].to_numpy()))
    step("assign SATUAN fillna", lambda: df_filtered.assign(
        SATUAN=df_filtered["SATUAN"].fillna("")))

    step("aktif_df drop_duplicates 900k", lambda: (
        df[["Nama Barang", "AKTIF/NON"]]
        .dropna(subset=["AKTIF/NON"])
        .drop_duplicates(subset=["Nama Barang"], keep="first")))

    piv = step("pivot_table dari df_filtered", lambda: pd.pivot_table(
        df_filtered,
        index=["Nama Barang", "NAMA RESTO", "SATUAN"],
        columns="Tanggal_num",
        values="NILAI",
        aggfunc="sum"))
    print(f"  pivot shape={piv.shape} deep={df_mb(piv)} MB")

    print("\n=== RINGKASAN ===")
    for n, d, t in results:
        print(f"  {n:44s} {d:+8.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
