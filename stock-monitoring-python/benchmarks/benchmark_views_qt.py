#!/usr/bin/env python3
"""
benchmark_views_qt.py — Benchmark lapisan VIEW/UI PySide6 (P1, v3.22.1).

UI PRODUKSI yang diukur: MainWindow + view Qt asli (src/ui_qt — BUKAN
benchmark Tk lama; benchmark_views.py tetap utuh sebagai pembanding).

Platform: QT_QPA_PLATFORM=offscreen (dipasang sebelum import PySide6 —
tanpa Xvfb; identik jalur CI test_ui_qt.py).

Dataset: append1-like IN-MEMORY (synth_data.make_big_append1 — tanpa
Excel; skala baris parametrik 100k/300k/600k/900k via --target-rows).

Yang diukur (fungsi/widget PRODUKSI, tanpa modifikasi kode app — hanya
wrapper timing di luar):
  1.  startup            — QApplication + MainWindow build + show
  2.  first_render       — set_dataset → tabel TAB AKTIF hasil
                           auto-switch pipeline (pivot) terisi
                           (async; v3.23.38 lazy: hanya tab aktif)
  2c. settle            — jam SAMA: set_dataset → antrean defer
                           KOSONG + tak ada view busy (dulu = seluruh
                           7 view compute sekuensial walau tak dibuka;
                           kini = tab aktif saja — metrik utama LAZY)
  2b. open_dev_tab       — buka tab deviasi GR PERTAMA kali: harga
                           pertama-buka user di bawah lazy (dulu ~0
                           krn eager); compute/render terpisah
  3.  compute_vs_render  — _compute_pivot+_prepare_rows (compute)
                           vs _render_rows (render) — DIPISAH
                           (terukur pada fase 2b di atas)
  4.  rerender_cache     — _refresh ulang (shared pivot cache HIT)
  5.  filter_render      — ganti filter kategori → render ulang
                           (cache HIT + filter frame)
  6.  sort               — sort header kolom deviasi (asc/desc)
  7.  scroll_resp        — scroll vertikal 30 langkah + max gap step
  8.  event_loop_gap     — max gap antar pump event selama render
                           async pertama (UI tak boleh membeku)
  9.  pivot_render       — tab 🧮 Pivot load_data + refresh (freeze
                           pane ganda)
  9b. all_10_tabs       — aktivasi EKSKLISIT seluruh 10 tab (urutan
                           _TABS app) + busy-clear + rows per tab —
                           perilaku seluruh tab DIUKUR (bukan diklaim)
  10. peak_memory        — psutil RSS sampler 50ms (SELURUH proses
                           aplikasi startup→close termasuk tekanan 10
                           tab — whole-app peak RAM, bukan per-fungsi)

Output JSON: benchmarks/results/views_qt_<tag>_<timestamp>.json
(psutil = tooling benchmark, BUKAN dependency runtime app).
"""
import argparse
import json
import os
import sys
import tempfile
import threading
import time
from datetime import UTC, datetime
from itertools import pairwise as _pairwise
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import psutil

PROC = psutil.Process()

RESULTS_DIR = Path(__file__).resolve().parent / "results"


def rss_mb() -> float:
    return PROC.memory_info().rss / (1024 * 1024)


class PeakSampler:
    """Sampler RSS 50ms → peak (paritas benchmark_views.py Tk)."""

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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target-rows", type=int, default=100000,
                    help="orientasi baris append1 (100000/300000/"
                         "600000/900000)")
    ap.add_argument("--restos", type=int, default=None,
                    help="override jumlah resto (prioritas di atas "
                         "target)")
    ap.add_argument("--barang", type=int, default=None)
    ap.add_argument("--tag", default="qt")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    # Skala: pasangan × 9 JENIS × 31 tanggal = baris → cari (restos,
    # barang) terdekat target (paritas perhitungan synth_data).
    from benchmarks import synth_data as sd
    jenis_n = len(sd.APPEND1_JENIS)
    dates_n = 31
    if a.restos and a.barang:
        restos, barang = a.restos, a.barang
    else:
        target = a.target_rows
        # cari faktor mendekati rasio realistis (barangs >> restos)
        best = None
        for r in (6, 8, 10, 12, 16, 20, 24, 30, 40, 60, 80):
            b = max(1, round(target / (jenis_n * dates_n * r)))
            rows = r * b * jenis_n * dates_n
            if best is None or abs(rows - target) < abs(best[2] - target):
                best = (r, b, rows)
        restos, barang = best[0], best[1]

    out = {
        "meta": {
            "tool": "benchmark_views_qt.py",
            "ui": "PySide6 (src/ui_qt — UI PRODUKSI v3.22)",
            "platform": os.environ.get("QT_QPA_PLATFORM", "?"),
            "pyside6": None,
            "python": sys.version.split()[0],
            "timestamp": datetime.now(UTC).isoformat(),
        },
        "params": {"target_rows": a.target_rows, "restos": restos,
                   "barang": barang},
        "measures": {},
    }
    import PySide6
    out["meta"]["pyside6"] = PySide6.__version__
    rec = out["measures"]

    # ------------------------------------------------------------------
    # Dataset sintetis
    # ------------------------------------------------------------------
    t0 = time.perf_counter()
    df, n_pairs = sd.make_big_append1(restos, barang)
    out["data"] = {
        "rows": len(df), "pairs": n_pairs,
        "gen_s": round(time.perf_counter() - t0, 3),
        "mem_mb": round(float(df.memory_usage(deep=True).sum())
                        / (1024 * 1024), 1),
    }
    print(f"dataset: {len(df)} rows ({n_pairs} pairs), "
          f"{out['data']['mem_mb']}MB, gen {out['data']['gen_s']}s")
    assert len(df) > 0

    # v3.22.0-a — glvnd vendor bila sistem minimal tak punya (lihat
    # src/ui_qt/_qtbootstrap.py) — SEBELUM import PySide6 pertama.
    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()

    # ------------------------------------------------------------------
    # 1. STARTUP — QApplication + MainWindow + show (offscreen)
    # ------------------------------------------------------------------
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtWidgets import QApplication

    def pump(ms: int = 20) -> None:
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def wait_until(cond, timeout=300.0, gap_recorder=None):
        t0 = time.perf_counter()
        last = t0
        max_gap = 0.0
        while not cond():
            if time.perf_counter() - t0 > timeout:
                return False, max_gap
            pump(15)
            now = time.perf_counter()
            gap = now - last
            if gap_recorder is not None:
                gap_recorder.append(gap)
            max_gap = max(max_gap, gap)
            last = now
        return True, max_gap

    with PeakSampler() as samp:
        t0 = time.perf_counter()
        QApplication.instance() or QApplication(sys.argv[:1])
        import src.business.followup as _fu_biz
        import src.ui.followup as _fu
        from src.ui_qt.app import MainWindow
        # v-audit: store Qt (ui_qt/state.py) memakai src.business.followup
        # LANGSUNG — followup_path()/resolved_path() membaca _BASE modul
        # business, BUKAN atribut shim src.ui.followup. Patch business
        # (target efektif) + shim (fallback jalur-lama) agar tulisan
        # followup selama benchmark 10-tab terisolasi ke tmp.
        _bench_fu_dir = Path(tempfile.gettempdir()) / "bench_qt_followup"
        _bench_fu_dir.mkdir(parents=True, exist_ok=True)
        _fu_biz._BASE = _bench_fu_dir
        _fu._BASE = _bench_fu_dir
        _fu.followup_path = lambda: _bench_fu_dir / "followup.json"
        _fu.resolved_path = lambda: _bench_fu_dir / "followup_resolved.json"
        win = MainWindow()
        win.show()
        pump(50)
        rec["startup_s"] = round(time.perf_counter() - t0, 3)
        rec["startup_rss_mb"] = round(rss_mb(), 1)
        print(f"startup: {rec['startup_s']}s (rss "
              f"{rec['startup_rss_mb']}MB)")

        dev = win._views["dev_gr"]
        pivot = win._views["pivot"]

        # Wrapper timing compute vs render (monkeypatch ringan DI LUAR
        # kode produksi — method asli tetap dipanggil).
        times = {"compute": 0.0, "render": 0.0}
        _orig_compute = dev.engine._compute_pivot
        _orig_prepare = dev.engine._prepare_rows
        _orig_render = dev._render_rows

        def _t_compute(*args, **kw):
            t = time.perf_counter()
            r = _orig_compute(*args, **kw)
            times["compute"] += time.perf_counter() - t
            return r

        def _t_prepare(*args, **kw):
            t = time.perf_counter()
            r = _orig_prepare(*args, **kw)
            times["compute"] += time.perf_counter() - t
            return r

        def _t_render(payload):
            t = time.perf_counter()
            r = _orig_render(payload)
            times["render"] += time.perf_counter() - t
            return r

        dev.engine._compute_pivot = _t_compute
        dev.engine._prepare_rows = _t_prepare
        dev._render_rows = _t_render

        # --------------------------------------------------------------
        # 2. FIRST RENDER — set_dataset → tabel tab AKTIF hasil
        #    auto-switch pipeline (pivot) terisi (async worker)
        #    + 8. event-loop gap selama render async.
        #    v3.23.38 — LAZY TABS: instrumen mengikuti kontrak baru.
        #    Dulu instrumen menunggu view DEVISI (urutan antrean ke-2
        #    = menunggu hampir seluruh antrean termuat); hasil pertama
        #    yang dilihat user — kini maupun dulu — adalah TABEL YANG
        #    TAMPIL DI DEPAN USER seketika pasca pipeline: tab hasil
        #    auto-switch (pivot). Kedua sisi A/B memakai instrumen
        #    identik ini (before dijalankan di worktree HEAD).
        # --------------------------------------------------------------
        import pandas as pd
        gaps: list = []
        t0 = time.perf_counter()
        win.ctx.set_dataset(df, pd.DataFrame(), pd.DataFrame(), None)
        ok, max_gap = wait_until(
            lambda: pivot._tbl_main.model_().rowCount() > 0
            or (pivot._payload is not None and not pivot._busy),
            timeout=600.0, gap_recorder=gaps)
        assert ok, "first render timeout"
        rec["first_render_s"] = round(time.perf_counter() - t0, 3)
        rec["first_render_tab"] = "pivot (auto-switch pasca pipeline)"
        rec["first_render_rows"] = pivot._tbl_main.model_().rowCount()
        rec["first_render_event_loop_max_gap_s"] = round(max_gap, 3)
        print(f"first render (tab aktif=pivot): "
              f"{rec['first_render_s']}s rows="
              f"{rec['first_render_rows']} maxgap="
              f"{rec['first_render_event_loop_max_gap_s']}s")

        # --------------------------------------------------------------
        # 2c. SETTLE PASCA-PIPELINE — jam SAMA t0 (set_dataset):
        #     antrean defer KOSONG + tak ada view busy.
        #     v3.23.38 — LAZY TABS: ini metrik utama perubahan ini.
        #     Dulu: seluruh 7 view ber-compute berat SEKUENSIAL
        #     (busy-gate) walau tab tak pernah dibuka user. Kini:
        #     hanya tab aktif (+operasi murah followup-mark & kartu
        #     config); view lain NYATA tak dihitung sampai dibuka —
        #     dibuktikan terpisah oleh fase 2b (pertama-buka) & 9b
        #     pass-1 (per-tab) lalu pass-2 (pindah tab murni).
        # --------------------------------------------------------------
        def _no_busy() -> bool:
            return not any(getattr(v, "_busy", False)
                           for v in win._views.values())

        def _queue_idle() -> bool:
            return not bool(getattr(win.ctx, "_deferred", None))

        ok_settle, _g_settle = wait_until(
            lambda: _no_busy() and _queue_idle(), timeout=600.0)
        rec["set_dataset_settle_s"] = round(time.perf_counter() - t0, 3)
        rec["settle_ready"] = ok_settle
        print(f"settle pasca-pipeline (set_dataset→idle): "
              f"{rec['set_dataset_settle_s']}s ready={ok_settle}")

        # --------------------------------------------------------------
        # 2b. BUKA TAB DEV GR PERTAMA KALI — harga pertama-buka di
        #     bawah lazy (dulu ≈0 krn eager). Biaya yang DIPINDAHKAN,
        #     bukan dihilangkan — diukur jujur terpisah dari settle;
        #     compute/render split via wrapper dev-engine (fase 3).
        # --------------------------------------------------------------
        times.update(compute=0.0, render=0.0)
        t0b = time.perf_counter()
        win._go_tab("dev_gr")
        ok_dev, max_gap_dev = wait_until(
            lambda: dev._table.model_().rowCount() > 0,
            timeout=600.0)
        assert ok_dev, "open dev tab timeout"
        rec["open_dev_tab_s"] = round(time.perf_counter() - t0b, 3)
        rec["open_dev_tab_rows"] = dev._table.model_().rowCount()
        rec["open_dev_compute_s"] = round(times["compute"], 3)
        rec["open_dev_render_only_s"] = round(times["render"], 3)
        rec["open_dev_event_loop_max_gap_s"] = round(max_gap_dev, 3)
        print(f"buka tab dev_gr (pertama): {rec['open_dev_tab_s']}s "
              f"(compute {rec['open_dev_compute_s']}s / render "
              f"{rec['open_dev_render_only_s']}s) rows="
              f"{rec['open_dev_tab_rows']} maxgap="
              f"{rec['open_dev_event_loop_max_gap_s']}s")

        # --------------------------------------------------------------
        # 4. RE-RENDER (cache HIT — shared pivot cache)
        # --------------------------------------------------------------
        times.update(compute=0.0, render=0.0)
        t0 = time.perf_counter()
        dev._refresh(sync=True)
        rec["rerender_cache_s"] = round(time.perf_counter() - t0, 3)
        rec["rerender_compute_s"] = round(times["compute"], 3)
        rec["rerender_render_s"] = round(times["render"], 3)
        print(f"rerender (cache hit): {rec['rerender_cache_s']}s "
              f"(compute {rec['rerender_compute_s']}s / render "
              f"{rec['rerender_render_s']}s)")

        # --------------------------------------------------------------
        # 5. FILTER RENDER — kategori → Semua (cache HIT + filter)
        # --------------------------------------------------------------
        times.update(compute=0.0, render=0.0)
        cb = dev._cb_kategori
        idx_semua = next((i for i in range(cb.count())
                          if cb.itemText(i) == "Semua"), -1)
        t0 = time.perf_counter()
        if idx_semua >= 0:
            cb.setCurrentIndex(idx_semua)
            wait_until(lambda: not dev._busy, timeout=300.0)
        dev._refresh(sync=True)
        rec["filter_render_s"] = round(time.perf_counter() - t0, 3)
        rec["filter_render_rows"] = dev._table.model_().rowCount()
        rec["filter_compute_s"] = round(times["compute"], 3)
        rec["filter_render_only_s"] = round(times["render"], 3)
        print(f"filter render: {rec['filter_render_s']}s rows="
              f"{rec['filter_render_rows']}")

        # --------------------------------------------------------------
        # 6. SORT — header kolom deviasi (desc lalu asc)
        # --------------------------------------------------------------
        from PySide6.QtCore import Qt
        hdr = dev._table.horizontalHeader()
        col_dev = next((i for i in range(dev._table.model_().columnCount())
                        if str(dev._table.model_().headerData(
                            i, Qt.Orientation.Horizontal))
                        .lower().startswith("deviasi")), 0)
        t0 = time.perf_counter()
        hdr.setSortIndicator(col_dev, Qt.SortOrder.DescendingOrder)
        pump(40)
        hdr.setSortIndicator(col_dev, Qt.SortOrder.AscendingOrder)
        pump(40)
        rec["sort_two_pass_s"] = round(time.perf_counter() - t0, 3)
        print(f"sort (desc+asc): {rec['sort_two_pass_s']}s")

        # --------------------------------------------------------------
        # 7. SCROLL RESPONSIVENESS — 30 langkah scroll + gap event loop
        # --------------------------------------------------------------
        sb = dev._table.verticalScrollBar()
        gaps2: list = []
        t0 = time.perf_counter()
        steps = 30
        if sb.maximum() > 0:
            for i in range(1, steps + 1):
                sb.setValue(int(sb.maximum() * i / steps))
                pump(10)
                gaps2.append(time.perf_counter() - t0)
        scroll_wall = time.perf_counter() - t0
        step_gaps = ([gaps2[0]]
                     + [b - a for a, b in _pairwise(gaps2)]
                     if gaps2 else [])
        rec["scroll_30_steps_s"] = round(scroll_wall, 3)
        rec["scroll_max_step_gap_s"] = round(max(step_gaps or [0.0]), 3)
        print(f"scroll {steps} steps: {rec['scroll_30_steps_s']}s "
              f"(max step gap {rec['scroll_max_step_gap_s']}s)")

        # --------------------------------------------------------------
        # 9. PIVOT RENDER — freeze-pane tab (load_data + refresh)
        # --------------------------------------------------------------
        times.update(compute=0.0, render=0.0)
        t0 = time.perf_counter()
        pivot.load_data(win.ctx.append1_df)
        ok3, _g3 = wait_until(
            lambda: pivot._tbl_main.model_().rowCount() > 0
            or (pivot._payload is None and not pivot._dirty),
            timeout=600.0)
        pump(80)
        rec["pivot_render_s"] = round(time.perf_counter() - t0, 3)
        rec["pivot_rows"] = pivot._tbl_main.model_().rowCount()
        print(f"pivot render: {rec['pivot_render_s']}s rows="
              f"{rec['pivot_rows']} (ok={ok3})")

        # --------------------------------------------------------------
        # 9b. ALL 10 TABS — aktivasi per-tab sesuai urutan _TABS
        #     (setCurrentIndex → tunggu busy-clear → rows model).
        #     Perilaku seluruh 10 tab diukur eksplisit (bukti tak ada
        #     tab yang mati/patah pasca-optimasi render/filter §4–§6);
        #     tekanan ini juga masuk cakupan PeakSampler → peak RSS
        #     whole-app jujur (seluruh proses aplikasi, startup→close).
        # --------------------------------------------------------------
        tab_specs = [  # (key, tabel yang dihitung rows-nya)
            ("config", ()),
            ("proses", ()),
            ("pivot", ("_tbl_main",)),
            ("dev_gr", ("_table",)),
            ("dev_pcs", ("_table",)),
            ("radar", ("_table",)),
            ("in_selisih", ("_table",)),
            ("nominal", ("_tbl1", "_tbl2")),
            ("followup", ("_table",)),
            ("rincian", ("_table",)),
        ]
        tabs_rec: dict = {}
        for key, tbl_attrs in tab_specs:
            view = win._views[key]
            idx = win._tabs.indexOf(view)
            t0 = time.perf_counter()
            win._tabs.setCurrentIndex(idx)
            pump(20)
            ok_tab, _ = wait_until(
                lambda v=view: not getattr(v, "_busy", False),
                timeout=120.0)
            rows = -1
            for attr in tbl_attrs:
                tbl = getattr(view, attr, None)
                if tbl is None:
                    continue
                try:
                    rows = max(rows, tbl.model_().rowCount())
                except RuntimeError:
                    pass   # C++ wrapper sudah di-destroy
            wall = time.perf_counter() - t0
            tabs_rec[key] = {"activate_s": round(wall, 3),
                             "rows": rows, "ready": ok_tab}
            print(f"tab {key}: {round(wall, 3)}s rows={rows} "
                  f"ready={ok_tab}")
        rec["all_tabs"] = tabs_rec
        rec["all_tabs_n"] = len(tabs_rec)
        rec["all_tabs_all_ready"] = all(v["ready"] for v in tabs_rec.values())

        # v3.23.38 — LAZY TABS pass-2: SETELAH semua tab pernah dibuka
        # (pass-1 = harga pertama-buka di bawah lazy), pass-2 mengukur
        # harga PERPINDAHAN TAB MURNI (semua view sudah berdata → tak
        # ada muat tertunda). Janji 'perpindahan tab cepat': pass-2
        # kini ≈ dulu (bukti lazy tak memperlambat pindah tab).
        tabs_rec2: dict = {}
        for key, _tbl_attrs in tab_specs:
            view = win._views[key]
            idx = win._tabs.indexOf(view)
            t0 = time.perf_counter()
            win._tabs.setCurrentIndex(idx)
            pump(20)
            ok_tab, _ = wait_until(
                lambda v=view: not getattr(v, "_busy", False),
                timeout=120.0)
            tabs_rec2[key] = {"activate_s": round(
                time.perf_counter() - t0, 3), "ready": ok_tab}
        rec["all_tabs_pass2"] = tabs_rec2
        rec["all_tabs_pass2_all_ready"] = all(
            v["ready"] for v in tabs_rec2.values())
        print("pass2 pindah-tab murni: " + ", ".join(
            f"{k}={v['activate_s']}s" for k, v in tabs_rec2.items()))

        rec["peak_rss_mb"] = round(samp.peak, 1)
        rec["final_rss_mb"] = round(rss_mb(), 1)
        print(f"peak RSS: {rec['peak_rss_mb']}MB · final "
              f"{rec['final_rss_mb']}MB")

        # cleanup — DRAIN worker dulu (set_dataset memicu refresh async
        # di SEMUA view; menutup window saat QThread hidup = Qt fatal
        # "QThread: Destroyed while thread is still running" — terlihat
        # di skala 600k sebelum drain ini).
        from PySide6.QtCore import QThread

        def _safe_running(qt) -> bool:
            try:
                return qt.isRunning()
            except RuntimeError:
                return False   # wrapper Python sudah ke-deleteLater

        def _busy_threads() -> list:
            try:
                return [qt for qt in win.findChildren(QThread)
                        if _safe_running(qt)]
            except RuntimeError:
                return []

        ok_drain, _ = wait_until(lambda: not _busy_threads(),
                                 timeout=600.0)
        rec["cleanup_workers_drained"] = ok_drain
        if not ok_drain:
            # last resort: cancel kooperatif + wait per-thread
            for qt in _busy_threads():
                cancel = getattr(qt, "cancel", None)
                if callable(cancel):
                    cancel()
                try:
                    qt.wait(10000)
                except RuntimeError:
                    pass
        pump(50)
        win.close()
        pump(50)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = Path(a.out) if a.out else RESULTS_DIR / (
        f"views_qt_{a.tag}_{datetime.now().strftime('%Y%m%d_%H%M')}.json")
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False),
                        encoding="utf-8")
    print(f"→ {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
