#!/usr/bin/env python3
"""
verify_benchmarks_v32315.py — VERIFIKATOR BUKTI BENCHMARK TER-COMMIT
(v3.23.15 · PR #11 perf/v3.23.15-zero-logic).

Memeriksa (tanpa menjalankan ulang benchmark — murni validasi bukti
JSON yang ter-commit di benchmarks/results/):

  A. KELENGKAPAN PASANGAN before/after:
     engine_bench · fingerprint · pipeline · views_qt · summary
  B. METADATA LINGKUNGAN jujur di tiap file: CPU, RAM total, Python,
     pandas, NumPy, jumlah repetisi (engine), ukuran dataset (rows/
     pairs), + timestamp.
  C. PARITAS OUTPUT dari digest yang tersimpan:
     - engine_bench: digest per fungsi per skala before == after
       (beban kerja identik — bukti fungsi menghitung hasil sama)
     - fingerprint: seluruh kunci hash (26) before == after
     - pipeline: fingerprint dingin (rows per JENIS + audit + KPI)
       before == after
  D. PERILAKU 10 TAB: views_qt before & after memuat all_tabs
     n == 10, semua ready, rows tabel tercatat.
  E. SUMBAR: benchmark_summary_v32315.json — rasio ringkas
     (first_render, filter, pipeline end-to-end, peak RAM whole-app)
     KONSISTEN dgn file mentah (dihitung ulang dari angka asli,
     toleransi pembulatan).

Exit code 1 bila SATU saja pemeriksaan gagal (CI gate).
Pemakaian: python3 tools/verify_benchmarks_v32315.py [--dir benchmarks/results]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

RESULTS = Path(__file__).resolve().parent.parent / "benchmarks" / "results"

_fail: list[str] = []
_n = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global _n
    _n += 1
    tag = "PASS" if ok else "FAIL"
    print(f"  [{tag}] {name}" + (f" — {detail}" if detail else ""))
    if not ok:
        _fail.append(name)


def latest(results: Path, pat: str) -> Path | None:
    xs = sorted(results.glob(pat))
    return xs[-1] if xs else None


def load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def require_machine_env(d: dict, label: str) -> None:
    m = d.get("machine") or {}
    e = d.get("env") or {}
    check(f"{label}: metadata mesin (cpu/ram/python) jujur tercatat",
          all(k in m for k in ("cpu", "ram_total_mb", "python"))
          and bool(m.get("cpu")) and bool(m.get("ram_total_mb")),
          f"machine={m}")
    check(f"{label}: metadata versi (pandas/numpy) jujur tercatat",
          "pandas" in e and "numpy" in e, f"env={e}")
    check(f"{label}: timestamp pengukuran tercatat",
          bool(d.get("started_utc")), d.get("started_utc", "?")[:19])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(RESULTS))
    results = Path(ap.parse_args().dir)
    print("== A. kelengkapan pasangan bukti before/after ==")
    pairs = [
        ("engine_bench", "engine_bench_before_*.json",
         "engine_bench_after_*.json"),
        ("fingerprint", "fingerprint_before.json", "fingerprint_after.json"),
        ("pipeline", "pipeline_before-big*.json", "pipeline_after-big*.json"),
        ("views_qt", "views_qt_before*.json", "views_qt_after*.json"),
        ("peak_probe", "peak_probe_before_*.json", "peak_probe_after_*.json"),
        ("summary", "benchmark_summary_v32315.json",
         "benchmark_summary_v32315.json"),
    ]
    paths: dict[str, tuple] = {}
    for label, pb, pa in pairs:
        fb, fa = latest(results, pb), latest(results, pa)
        check(f"file bukti {label}: before & after ADA",
              fb is not None and fa is not None,
              f"before={fb.name if fb else '-'} · after={fa.name if fa else '-'}")
        if fb and fa:
            paths[label] = (fb, fa)

    print("\n== B. metadata lingkungan tiap file ==")
    for label in ("engine_bench", "pipeline"):
        if label in paths:
            for p in paths[label]:
                require_machine_env(load(p), f"{label}[{p.name.split('_')[0]}]")
    if "views_qt" in paths:
        for p in paths["views_qt"]:
            d = load(p)
            meta = d.get("meta") or {}
            check(f"views_qt[{p.stem}]: metadata (python/pyside6/platform/"
                  "timestamp) jujur tercatat",
                  all(k in meta for k in ("python", "pyside6", "platform",
                                          "timestamp")),
                  f"python={meta.get('python')} pyside6="
                  f"{meta.get('pyside6')}")
            check(f"views_qt[{p.stem}]: dataset (rows/pairs/mem_mb) tercatat",
                  all(k in (d.get("data") or {}) for k in ("rows", "pairs",
                                                            "mem_mb")),
                  str(d.get("data")))
    if "fingerprint" in paths:
        for p in paths["fingerprint"]:
            d = load(p)
            check(f"fingerprint[{p.stem}]: rows dataset tercatat",
                  "rows" in d, str(d.get("rows")))

    print("\n== C. paritas output (digest before == after) ==")
    if "engine_bench" in paths:
        db, da = (load(p) for p in paths["engine_bench"])
        check("engine_bench: reps tercatat (>=2, best-of)",
              db.get("reps", 0) >= 2 and da.get("reps", 0) >= 2,
              f"before reps={db.get('reps')} after reps={da.get('reps')}")
        for scale in ("100k", "300k", "600k", "900k"):
            rb, ra = (db["scales"].get(scale) or {}), (da["scales"].get(scale)
                                                       or {})
            check(f"engine_bench[{scale}]: rows dataset identik",
                  rb.get("rows") == ra.get("rows"),
                  f"{rb.get('rows')} vs {ra.get('rows')}")
            for f in ("pair_frames", "pair_series_maps",
                      "pair_kategori_map", "com_gap_map"):
                kb = f"{f}_digest" if f != "com_gap_map" else \
                    "com_gap_map_digest"
                kb = f"{f}_digest"
                check(f"engine_bench[{scale}].{f}: digest identik "
                      "(beban kerja & hasil sama before==after)",
                      rb.get(kb) == ra.get(kb) and rb.get(kb) not in
                      (None, "?", ""),
                      f"{rb.get(kb)} vs {ra.get(kb)}")
            check(f"engine_bench[{scale}].radar_flow: rows hasil identik",
                  rb.get("radar_flow_rows") == ra.get("radar_flow_rows")
                  and rb.get("radar_flow_rows") not in (None, "?", ""),
                  f"{rb.get('radar_flow_rows')} vs "
                  f"{ra.get('radar_flow_rows')}")
    if "fingerprint" in paths:
        db, da = (load(p) for p in paths["fingerprint"])
        kb = sorted(k for k in db if k not in ("tag",))
        ka = sorted(k for k in da if k not in ("tag",))
        check("fingerprint: struktur kunci sama (26 kunci)",
              kb == ka and len(kb) >= 26, f"n={len(kb)}")
        diff = [k for k in kb if db.get(k) != da.get(k)]
        check("fingerprint: SELURUH nilai hash identik (zero output "
              "regression end-to-end)", not diff, f"diff={diff}")
    if "pipeline" in paths:
        db, da = (load(p) for p in paths["pipeline"])
        fb_ = (db["scenarios"].get("cold") or {}).get("fingerprint") or {}
        fa_ = (da["scenarios"].get("cold") or {}).get("fingerprint") or {}
        check("pipeline: fingerprint dingin identik (append1 per JENIS + "
              "audit rows + KPI)", fb_ == fa_ and bool(fb_),
              "identik" if fb_ == fa_ else f"diff keys="
              f"{[k for k in set(fb_) | set(fa_) if fb_.get(k) != fa_.get(k)]}")

    print("\n== D. perilaku 10 tab (views_qt before & after) ==")
    if "views_qt" in paths:
        for p in paths["views_qt"]:
            d = load(p)
            m = (d.get("measures") or {})
            tabs = m.get("all_tabs") or {}
            check(f"views_qt[{p.stem}]: seluruh 10 tab DIUKUR",
                  len(tabs) == 10 and m.get("all_tabs_n") == 10,
                  f"n={len(tabs)} ({', '.join(sorted(tabs))})")
            notready = [k for k, v in tabs.items() if not v.get("ready")]
            check(f"views_qt[{p.stem}]: semua tab ready (busy-clear)",
                  not notready, f"not-ready={notready}")
            withrows = [k for k in ("dev_gr", "dev_pcs", "pivot", "radar",
                                    "in_selisih", "nominal", "followup",
                                    "rincian") if tabs.get(k, {}).get(
                                        "rows", -1) < 0]
            check(f"views_qt[{p.stem}]: tabel per tab punya rows >= 0 "
                  "tercatat", not withrows, f"tanpa-rows={withrows}")
            check(f"views_qt[{p.stem}]: first render terukur",
                  "first_render_s" in m, f"{m.get('first_render_s')}s")
            check(f"views_qt[{p.stem}]: filter render terukur",
                  "filter_render_s" in m, f"{m.get('filter_render_s')}s")
            check(f"views_qt[{p.stem}]: peak RAM whole-app terukur",
                  "peak_rss_mb" in m, f"{m.get('peak_rss_mb')}MB")

    if "peak_probe" in paths:
        for p in paths["peak_probe"]:
            d = load(p)
            require_machine_env(d, f"peak_probe[{p.stem.split('_')[2]}]")
        db, da = (load(p) for p in paths["peak_probe"])
        fns_b, fns_a = db.get("fns") or {}, da.get("fns") or {}
        need = ("pair_frames", "pair_series_maps", "pair_kategori_map",
                "radar_flow")
        check("peak_probe: keempat fungsi terukur kedua sisi",
              all(f in fns_b for f in need) and all(f in fns_a for f in need),
              f"before={sorted(fns_b)} after={sorted(fns_a)}")
        check("peak_probe: dataset identik (rows/pairs)",
              db.get("data") == da.get("data") and bool(db.get("data")),
              f"{db.get('data')} vs {da.get('data')}")
        for fn in need:
            check(f"peak_probe.{fn}: output len identik",
                  fns_b.get(fn, {}).get("out_len")
                  == fns_a.get(fn, {}).get("out_len")
                  and fns_a.get(fn, {}).get("out_len") is not None,
                  f"{fns_b.get(fn, {}).get('out_len')} vs "
                  f"{fns_a.get(fn, {}).get('out_len')}")

    print("\n== E. summary konsisten dgn file mentah ==")
    if "summary" in paths:
        s = load(paths["summary"][0])
        check("summary: memisahkan mikro (engine) vs aplikasi "
              "(pipeline+views_qt)", all(k in s for k in ("micro_engine",
                  "micro_peak_probe_isolated", "app_pipeline",
                  "app_views_qt", "method")),
              f"top-keys={sorted(s)}")
        check("summary: metode pengukuran didokumentasikan",
              bool(s.get("method")), str(s.get("method"))[:120])
        if "views_qt" in paths and "app_views_qt" in s:
            mb = load(paths["views_qt"][0])["measures"]
            ma = load(paths["views_qt"][1])["measures"]
            sa = (s["app_views_qt"] or {}).get("first_render") or {}
            ok = (sa.get("before") == mb.get("first_render_s")
                  and sa.get("after") == ma.get("first_render_s"))
            check("summary.views_qt.first_render: angka = file mentah",
                  ok, f"{sa} vs before={mb.get('first_render_s')} "
                  f"after={ma.get('first_render_s')}")
            sp = (s["app_views_qt"] or {}).get("peak_rss_mb_whole_app") or {}
            ok = (sp.get("before") == mb.get("peak_rss_mb")
                  and sp.get("after") == ma.get("peak_rss_mb"))
            check("summary.views_qt.peak_rss_mb_whole_app: angka = file "
                  "mentah",
                  ok, f"{sp} vs {mb.get('peak_rss_mb')}/"
                  f"{ma.get('peak_rss_mb')}")
            st = (s["app_views_qt"] or {}).get("filter_render") or {}
            ok = (st.get("before") == mb.get("filter_render_s")
                  and st.get("after") == ma.get("filter_render_s"))
            check("summary.views_qt.filter_render: angka = file mentah",
                  ok, f"{st} vs {mb.get('filter_render_s')}/"
                  f"{ma.get('filter_render_s')}")
            tb = (s["app_views_qt"] or {}).get("all_10_tabs") or {}
            check("summary.views_qt.all_10_tabs: kedua sisi tercatat + "
                  "seluruh 10 tab ready",
                  len(tb.get("before") or {}) == 10
                  and len(tb.get("after") or {}) == 10
                  and tb.get("before_all_ready") is True
                  and tb.get("after_all_ready") is True,
                  f"before n={len(tb.get('before') or {})} · after "
                  f"n={len(tb.get('after') or {})}")
        if "pipeline" in paths and "app_pipeline" in s:
            pb_ = (load(paths["pipeline"][0])["scenarios"].get("cold") or {})
            pa_ = (load(paths["pipeline"][1])["scenarios"].get("cold") or {})
            sc = (s["app_pipeline"] or {}).get("cold") or {}
            ok = (sc.get("before_total_s") == pb_.get("total_s")
                  and sc.get("after_total_s") == pa_.get("total_s"))
            check("summary.pipeline.cold (total_s): angka = file mentah",
                  ok, f"{sc} vs {pb_.get('total_s')}/{pa_.get('total_s')}")
            check("summary.pipeline: fingerprint dingin identik TRUE",
                  (s["app_pipeline"] or {}).get(
                      "cold_fingerprint_identical") is True,
                  str((s["app_pipeline"] or {}).get(
                      "cold_fingerprint_identical")))

    print("\n" + "=" * 60)
    print(f"HASIL VERIFIKASI BUKTI: {_n - len(_fail)} PASS · "
          f"{len(_fail)} FAIL")
    if _fail:
        for f in _fail:
            print(f"  FAIL: {f}")
        return 1
    print("BUKTI BENCHMARK LENGKAP & KONSISTEN ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
