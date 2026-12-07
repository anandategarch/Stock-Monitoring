#!/usr/bin/env python3
"""
fingerprint.py — FINGERPRINT OUTPUT pipeline+engine (perf/v3.23.15).

Jalankan pada worktree BASELINE (728008f) dan branch PERF — hash hasil
HARUS identik (Zero Output Regression end-to-end):

  stage pipeline (benchmark_pipeline.run_stages — kode produksi):
    append1_df (semua sel, urutan baris) · in_detail · rincian_po ·
    audit df bulan-lalu + bulan-ini · KPI · desc · saldo_sistem ·
    harga · konversi · sa/bk maps (_extract_append1_maps)
  engine di atas append1_df:
    anomali_shift._pair_frames · radar_engine._pair_series_maps ×h ·
    _pair_kategori_map · detect_shift_anomalies (3 mode/map) ·
    com_analisa.com_gap_map (2 arah + min_pct) ·
    com_tinggi_map/com_rendah_map
  helper berubah (Stage 2):
    doc_codes.duplicated_doc_numbers(in_detail)

Dataset: synth_data.generate_tree (Excel sintetis deterministik —
sama seed → file byte-sama di kedua worktree).
Output: benchmarks/results/fingerprint_<tag>.json
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))


def hobj(obj) -> str:
    h = hashlib.sha1()

    def walk(o, depth=0):
        if depth > 6 or o is None or isinstance(o, (str, int, float, bool)):
            h.update(f"{type(o).__name__}:{o!r}".encode())
            return
        if isinstance(o, dict):
            h.update(b"D")
            for k in sorted(o.keys(), key=repr):
                h.update(repr(k).encode())
                walk(o[k], depth + 1)
        elif isinstance(o, (list, tuple)):
            h.update(b"L")
            for v in o:
                walk(v, depth + 1)
        elif hasattr(o, "shape"):  # numpy / DataFrame
            import pandas as pd
            if isinstance(o, pd.DataFrame):
                h.update(f"DF:{list(o.columns)}:{len(o)}".encode())
                for row in o.itertuples(index=False, name=None):
                    for cell in row:
                        walk(cell, depth + 1)
            else:
                h.update(f"ARR:{o.shape}:{o.dtype}".encode())
                walk(o.tolist(), depth + 1)
        else:
            h.update(repr(o).encode())

    try:
        walk(obj)
        return h.hexdigest()[:16]
    except Exception as e:
        return f"ERR:{type(e).__name__}"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--config", required=True)
    ap.add_argument("--tag", default="custom")
    a = ap.parse_args()

    import pandas as pd
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import benchmark_pipeline as bp
    from src.business import anomali_shift, com_analisa, radar_engine
    from src.business import doc_codes as dc
    from src.main import _extract_append1_maps

    rec: dict = {}
    recs: list = []
    (append1_df, rincian_po_df, in_detail_df, audit_result) = bp.run_stages(
        a.config, rec, recs)

    fp: dict = {"tag": a.tag, "rows": {}}
    fp["rows"]["append1"] = len(append1_df)
    fp["append1_df"] = hobj(append1_df)
    fp["in_detail_df"] = hobj(in_detail_df)
    fp["rincian_po_df"] = hobj(rincian_po_df)
    fp["audit_df"] = hobj(audit_result.get("df"))
    fp["audit_df_bulan_ini"] = hobj(audit_result.get("df_bulan_ini"))
    fp["audit_kpi"] = hobj(audit_result.get("kpi"))
    fp["audit_desc"] = hobj(audit_result.get("desc"))
    fp["audit_desc_bulan_ini"] = hobj(audit_result.get("desc_bulan_ini"))
    fp["saldo_sistem_map"] = hobj(audit_result.get("saldo_sistem_map"))
    fp["harga_map"] = hobj(audit_result.get("harga_map"))
    fp["konversi_map"] = hobj(audit_result.get("konversi_map"))
    sa, bk = _extract_append1_maps(append1_df)
    fp["sa_map"] = hobj(sa)
    fp["bk_map"] = hobj(bk)

    # engine maps di atas append1_df (jalur produksi radar/deviasi)
    anomali_shift._MEMO.clear()
    fp["pair_frames"] = hobj(anomali_shift._pair_frames(append1_df))
    for h in (25, 31, 12):
        so_m, sa_m, dv_m = radar_engine._pair_series_maps(append1_df, h)
        fp[f"pair_series_maps_h{h}"] = hobj((so_m, sa_m, dv_m))
    fp["pair_kategori_map"] = hobj(radar_engine._pair_kategori_map(append1_df))
    anomali_shift._MEMO.clear()
    fp["detect_h25"] = hobj(anomali_shift.detect_shift_anomalies(append1_df, 25))
    anomali_shift._MEMO.clear()
    fp["detect_h25_ss"] = hobj(anomali_shift.detect_shift_anomalies(
        append1_df, 25,
        audit_result.get("saldo_sistem_map") or None, "4217"))
    anomali_shift._MEMO.clear()
    fp["detect_h25_pivot"] = hobj(anomali_shift.detect_shift_anomalies(
        append1_df, 25, {}, "pivot"))
    anomali_shift._MEMO.clear()
    fp["com_gap_h12"] = hobj(com_analisa.com_gap_map(append1_df, 12, 0.0))
    fp["com_gap_h12_p50"] = hobj(com_analisa.com_gap_map(append1_df, 12, 50.0))
    fp["com_tinggi"] = hobj(com_analisa.com_tinggi_map(append1_df, 12))
    fp["com_rendah"] = hobj(com_analisa.com_rendah_map(append1_df, 12))
    fp["dup_doc_numbers"] = hobj(dc.duplicated_doc_numbers(in_detail_df))

    gc.collect()
    res_dir = PROJECT_ROOT / "benchmarks" / "results"
    res_dir.mkdir(parents=True, exist_ok=True)
    path = res_dir / f"fingerprint_{a.tag}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(fp, f, indent=2, ensure_ascii=False, sort_keys=True)
    print(f"[fingerprint] {a.tag}: {len(fp)} kunci → {path}")
    for k in sorted(fp):
        if k != "rows":
            print(f"  {k:26s} {fp[k]}")


if __name__ == "__main__":
    main()
