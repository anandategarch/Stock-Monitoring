#!/usr/bin/env python3
"""
summarize_benchmarks_v32315.py — RINGKASAN BUKTI BENCHMARK v3.23.15.

Membaca hasil mentah ter-commit (benchmarks/results/) dan menulis
`benchmark_summary_v32315.json` — SATU file ringkas yang:

  1. MEMISAHKAN jelas hasil benchmark FUNGSI MIKRO (engine_bench —
     per-fungsi, per-skala) dari hasil PERFORMA APLIKASI KESELURUHAN
     (pipeline end-to-end + views_qt first-render/filter/10-tab/peak
     RAM whole-app) — dua kelas angka TIDAK dicampur.
  2. Merekam LINGKUNGAN pengukuran jujur (CPU, RAM total, Python,
     pandas, NumPy, PySide6, ukuran dataset, repetisi, metode) —
     disalin dari file mentah (bukan diketik ulang).
  3. Menghitung rasio before/after DARI file mentah (angka ringkas
     selalu bisa direproduksi dari JSON mentah yang ikut ter-commit).

Metode pengukuran (dipakai kedua sisi — before di worktree baseline
728008f dgn script identik): best-of-3 (engine) · sekuensial satu
mesin · PeakSampler RSS 50 ms level proses · digest output before ==
after WAJIB identik (lihat tools/verify_benchmarks_v32315.py).
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
RESULTS = HERE / "benchmarks" / "results"


def latest(pat: str) -> Path:
    xs = sorted(RESULTS.glob(pat))
    if not xs:
        raise SystemExit(f"tidak ada file: {pat}")
    return xs[-1]


def load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def ratio(b, a):
    return round(b / a, 2) if isinstance(a, (int, float)) and a else None


def main() -> int:
    eb_b, eb_a = load(latest("engine_bench_before_*.json")), load(
        latest("engine_bench_after_*.json"))
    fp_b, fp_a = load(latest("fingerprint_before.json")), load(
        latest("fingerprint_after.json"))
    pl_b, pl_a = load(latest("pipeline_before-big*.json")), load(
        latest("pipeline_after-big*.json"))
    vw_b, vw_a = load(latest("views_qt_before*.json")), load(
        latest("views_qt_after*.json"))
    pk_b, pk_a = load(latest("peak_probe_before_*.json")), load(
        latest("peak_probe_after_*.json"))
    vw_b_runs = [load(p) for p in sorted(RESULTS.glob("views_qt_before*.json"))]
    vw_a_runs = [load(p) for p in sorted(RESULTS.glob("views_qt_after*.json"))]

    # --- mikro vs aplikasi DIPISAHKAN ---------------------------------
    micro: dict = {}
    for scale in ("100k", "300k", "600k", "900k"):
        rb, ra = eb_b["scales"][scale], eb_a["scales"][scale]
        row = {"rows": rb["rows"], "pairs": rb["pairs"]}
        for f in ("pair_frames", "pair_series_maps", "pair_kategori_map",
                  "radar_flow", "com_gap_map", "fmt_map"):
            kb = f"{f}_s"
            if kb in rb and kb in ra:
                row[f] = {"before_s": rb[kb], "after_s": ra[kb],
                          "x": ratio(rb[kb], ra[kb])}
        for f in ("pair_frames", "pair_series_maps", "pair_kategori_map"):
            kb = f"{f}_peak_mb"
            if kb in rb and kb in ra:
                row[f]["peak_mb"] = {"before": rb[kb], "after": ra[kb],
                                     "delta_pct": round(
                                         (ra[kb] - rb[kb]) / rb[kb] * 100, 1)
                                     if rb[kb] else None}
        # map_unique twin (fmt) bila kedua sisi tercatat
        if "fmt_map_unique_s" in ra:
            row["fmt_map_unique_s_after"] = ra["fmt_map_unique_s"]
        row["digests_identical"] = all(
            rb.get(f"{f}_digest") == ra.get(f"{f}_digest")
            for f in ("pair_frames", "pair_series_maps",
                      "pair_kategori_map", "com_gap_map"))
        micro[scale] = row

    app_pipe: dict = {}
    for sc in ("cold", "warm", "refresh_one", "refresh_all"):
        sb, sa = (pl_b["scenarios"].get(sc) or {}), (
            pl_a["scenarios"].get(sc) or {})
        if not sb or not sa:
            continue
        app_pipe[sc] = {
            "before_total_s": sb.get("total_s"),
            "after_total_s": sa.get("total_s"),
            "x": ratio(sb.get("total_s"), sa.get("total_s")),
            "before_peak_rss_mb": sb.get("peak_rss_mb"),
            "after_peak_rss_mb": sa.get("peak_rss_mb"),
            "rows": sb.get("append1_rows"),
        }
    app_pipe["cold_fingerprint_identical"] = (
        (pl_b["scenarios"]["cold"].get("fingerprint") or {})
        == (pl_a["scenarios"]["cold"].get("fingerprint") or {}))

    def _vw(m_b, m_a, key):
        return {"before": m_b.get(key), "after": m_a.get(key),
                "x": ratio(m_b.get(key), m_a.get(key))}

    mb, ma = vw_b["measures"], vw_a["measures"]

    def _runs(runs, key):
        return [r["measures"].get(key) for r in runs]

    def _runs_mean(runs, key):
        xs = [x for x in _runs(runs, key) if isinstance(x, (int, float))]
        return round(sum(xs) / len(xs), 1) if xs else None

    app_views = {
        "dataset_rows": vw_b["data"]["rows"],
        "n_runs": {"before": len(vw_b_runs), "after": len(vw_a_runs)},
        "first_render": _vw(mb, ma, "first_render_s"),
        "first_render_runs": {"before": _runs(vw_b_runs, "first_render_s"),
                              "after": _runs(vw_a_runs, "first_render_s")},
        # v3.23.38 — LAZY TABS: metrik baru instrumen (fase 2c/2b);
        # first_compute/first_render_only (instrumen lama, menunggu
        # view deviasi) diganti pasangan metrik kontrak-lazy ini.
        "set_dataset_settle": _vw(mb, ma, "set_dataset_settle_s"),
        "open_dev_tab_first": _vw(mb, ma, "open_dev_tab_s"),
        "open_dev_compute": _vw(mb, ma, "open_dev_compute_s"),
        "open_dev_render_only": _vw(mb, ma, "open_dev_render_only_s"),
        "rerender_cache": _vw(mb, ma, "rerender_cache_s"),
        "filter_render": _vw(mb, ma, "filter_render_s"),
        "filter_render_runs": {"before": _runs(vw_b_runs, "filter_render_s"),
                               "after": _runs(vw_a_runs, "filter_render_s")},
        "sort_two_pass": _vw(mb, ma, "sort_two_pass_s"),
        "pivot_render": _vw(mb, ma, "pivot_render_s"),
        "peak_rss_mb_whole_app": _vw(mb, ma, "peak_rss_mb"),
        "peak_rss_mb_whole_app_runs": {
            "before": _runs(vw_b_runs, "peak_rss_mb"),
            "after": _runs(vw_a_runs, "peak_rss_mb"),
            "mean_before": _runs_mean(vw_b_runs, "peak_rss_mb"),
            "mean_after": _runs_mean(vw_a_runs, "peak_rss_mb"),
            "note": ("peak transient = watermark RSS sampler 50ms — "
                     "after CONSISTENTLY lebih tinggi di 2 run (render "
                     "lebih cepat → alokasi tab lebih banyak hidup "
                     "bersamaan); final RSS steady-state JUSTRU lebih "
                     "rendah — lihat final_rss_mb"),
        },
        "final_rss_mb": _vw(mb, ma, "final_rss_mb"),
        "final_rss_mb_runs": {"before": _runs(vw_b_runs, "final_rss_mb"),
                               "after": _runs(vw_a_runs, "final_rss_mb")},
        "all_10_tabs": {
            "before": {k: v["activate_s"] for k, v in
                       (mb.get("all_tabs") or {}).items()},
            "after": {k: v["activate_s"] for k, v in
                      (ma.get("all_tabs") or {}).items()},
            "before_all_ready": mb.get("all_tabs_all_ready"),
            "after_all_ready": ma.get("all_tabs_all_ready"),
            # v3.23.38 — pass-2: pindah tab MURNI setelah semua pernah
            # dibuka (bukti lazy tak memperlambat perpindahan tab).
            "pass2_before": {k: v["activate_s"] for k, v in
                             (mb.get("all_tabs_pass2") or {}).items()},
            "pass2_after": {k: v["activate_s"] for k, v in
                            (ma.get("all_tabs_pass2") or {}).items()},
            "pass2_after_all_ready": ma.get("all_tabs_pass2_all_ready"),
        },
    }

    peak_probe = {
        "note": ("peak TERISOLASI per fungsi — proses segar per fungsi "
                  "(attribution bersih, tanpa artefak reuse-arena "
                  "pengukuran sekuensial); best-of-3 waktu, peak=max"),
        "rows": pk_a.get("data", {}).get("rows"),
        "fns": {},
    }
    for fn in ("pair_frames", "pair_series_maps", "pair_kategori_map",
                "radar_flow"):
        rb, ra = pk_b["fns"].get(fn, {}), pk_a["fns"].get(fn, {})
        peak_probe["fns"][fn] = {
            "before_s": rb.get("s"), "after_s": ra.get("s"),
            "x": ratio(rb.get("s"), ra.get("s")),
            "before_peak_mb": rb.get("peak_delta_mb"),
            "after_peak_mb": ra.get("peak_delta_mb"),
            "peak_delta_pct": round(
                (ra.get("peak_delta_mb") - rb.get("peak_delta_mb"))
                / rb.get("peak_delta_mb") * 100, 1)
            if rb.get("peak_delta_mb") else None,
        }

    out = {
        "kind": "benchmark_summary_v32315",
        "contract": ("Zero Logic Change · Zero Output Regression · "
                     "Lower RAM · Faster Processing — angka direproduksi "
                     "dari file mentah ter-commit di benchmarks/results/"),
        "environment": {
            "engine": {**eb_a["machine"], **eb_a["env"],
                       "reps": eb_a.get("reps")},
            "pipeline": {**pl_a["machine"], **pl_a["env"]},
            "views_qt": {**vw_a["meta"]},
            "datasets": {
                "engine_scales_rows": {k: v["rows"]
                                       for k, v in eb_a["scales"].items()},
                "pipeline_big_rows": (pl_a["scenarios"]["cold"].get(
                    "append1_rows")),
                "views_qt_rows": vw_a["data"]["rows"],
                "fingerprint_rows": fp_a.get("rows"),
            },
        },
        "method": (
            "before = git worktree 728008f (v3.23.14) untuk pasangan "
            "engine/pipeline/fingerprint/peak_probe (v3.23.15) · "
            "pasangan views_qt TERBARU (v3.23.38 lazy-tabs): before = "
            "worktree HEAD v3.23.37, after = pohon kerja v3.23.38, "
            "instrumen benchmark_views_qt.py IDENTIK kedua sisi (fase "
            "first-render=pivot auto-switch · settle · open-dev-tab · "
            "10-tab pass1/pass2) · satu mesin sekuensial · best-of-3 "
            "(engine) · PeakSampler RSS 50ms whole-app · digest output "
            "before==after wajib identik (verifikasi: "
            "tools/verify_benchmarks_v32315.py) · mikro-fungsi "
            "(engine_bench) DAN performa aplikasi keseluruhan "
            "(pipeline+views_qt) dilaporkan TERPISAH"),
        "micro_engine": micro,
        "micro_peak_probe_isolated": peak_probe,
        "app_pipeline": app_pipe,
        "app_views_qt": app_views,
        "fingerprint_parity": {
            "keys_identical_before_after": {
                k: (fp_b.get(k) == fp_a.get(k))
                for k in sorted(set(fp_b) - {"tag"})},
        },
    }
    out_path = RESULTS / "benchmark_summary_v32315.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False),
                        encoding="utf-8")
    print(f"→ {out_path}")

    # ringkas ke stdout untuk inspeksi cepat
    print("\n=== MIKRO (engine_bench, best-of-3) ===")
    for s, r in micro.items():
        print(f"  {s} ({r['rows']} rows): " + " · ".join(
            f"{f} {v['before_s']}→{v['after_s']}s "
            f"({v['x']}x)" for f, v in r.items()
            if isinstance(v, dict) and "before_s" in v))
    print("\n=== APLIKASI (pipeline end-to-end + views_qt) ===")
    print(f"  pipeline cold: {app_pipe['cold']['before_total_s']}→"
          f"{app_pipe['cold']['after_total_s']}s "
          f"({app_pipe['cold']['x']}x)")
    print(f"  first render: {app_views['first_render']['before']}→"
          f"{app_views['first_render']['after']}s "
          f"({app_views['first_render']['x']}x) "
          f"runs={app_views['first_render_runs']}")
    print(f"  filter render: {app_views['filter_render']['before']}→"
          f"{app_views['filter_render']['after']}s "
          f"({app_views['filter_render']['x']}x) "
          f"runs={app_views['filter_render_runs']}")
    print(f"  peak RAM whole-app: "
          f"{app_views['peak_rss_mb_whole_app']['before']}→"
          f"{app_views['peak_rss_mb_whole_app']['after']}MB "
          f"(runs {app_views['peak_rss_mb_whole_app_runs']['before']} → "
          f"{app_views['peak_rss_mb_whole_app_runs']['after']})")
    print(f"  final RAM steady-state: {app_views['final_rss_mb']['before']}→"
          f"{app_views['final_rss_mb']['after']}MB")
    print("\n=== MIKRO PEAK PROBE (isolasi per-fungsi, RAM) ===")
    for fn, r in peak_probe["fns"].items():
        print(f"  {fn}: {r['before_s']}→{r['after_s']}s ({r['x']}x) · "
              f"peak {r['before_peak_mb']}→{r['after_peak_mb']}MB "
              f"({r['peak_delta_pct']}%)")
    fp = out["fingerprint_parity"]["keys_identical_before_after"]
    print(f"  fingerprint parity: {sum(fp.values())}/{len(fp)} identik")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
