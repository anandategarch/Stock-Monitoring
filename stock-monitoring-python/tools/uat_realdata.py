"""uat_realdata.py — UAT HARNESS real-data (master task v3.23.4 Tahap 4).

UAT end-to-end 10 tab + export roundtrip + persistensi pada dataset
NYATA. Dua mode:

  --mode mock (default)
      Dataset mock 14-sumber (generator test_ui_qt — struktur Excel
      identik produksi) di work-dir TERISOLASI. UAT MEKANISME penuh —
      BUKAN klaim UAT data produksi.

  --mode real --config <config.json>
      Data PRODUKSI user (RootPath dari config). File sumber TIDAK
      PERNAH ditulis (pipeline read-only); semua output (export Excel,
      followup, settings, laporan) diarahkan ke --work-dir.

  --compare A.json B.json
      Bandingkan 2 signature (mis. baseline vs hasil perubahan pada
      dataset identik) — pipeline/tabel/export/persistensi per kunci.

Signature berisi: pipeline (baris/kolom/hash nilai-per-nilai) ·
10 tab (baris/kolom/hash df model) · export (urutan sheet, baris,
hash sel) · persistensi (config/followup roundtrip) · meta (durasi,
peak RSS, versi, environment). Hash = ``hash_pandas_object`` (stabil
dalam versi pandas sama — versi dicatat di meta).

Pemakaian:
  QT_QPA_PLATFORM=offscreen python tools/uat_realdata.py \
      [--mode mock|real] [--config C] [--work-dir D] [--out F] \
  python tools/uat_realdata.py --compare a.json b.json
"""
import argparse
import gc
import hashlib
import json
import os
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import psutil

import pandas as pd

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


def df_hash(df) -> int:
    """Hash nilai-per-nilai (stabil dalam versi pandas sama)."""
    if df is None:
        return 0
    try:
        if getattr(df, "empty", True):
            return 0
        return int(pd.util.hash_pandas_object(
            df.astype(object), index=True).sum())
    except Exception:
        return -1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="mock", choices=["mock", "real"])
    ap.add_argument("--config", default=None,
                    help="config.json PRODUKSI (mode real)")
    ap.add_argument("--work-dir", default=None)
    ap.add_argument("--out", default=None, help="path JSON signature")
    ap.add_argument("--compare", nargs=2, metavar=("A", "B"),
                    help="bandingkan 2 signature JSON")
    a = ap.parse_args()

    if a.compare:
        return compare(a.compare[0], a.compare[1])

    work = Path(a.work_dir or tempfile.mkdtemp(prefix="uat_work_"))
    work.mkdir(parents=True, exist_ok=True)
    out_path = Path(a.out or (work / "uat_signature.json"))

    sig: dict = {"mode": a.mode, "stages": {}, "checks": []}
    t_all = time.perf_counter()

    def check(name, ok, detail=""):
        sig["checks"].append({"name": name, "ok": bool(ok),
                              "detail": str(detail)[:200]})
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}"
              + (f" — {detail}" if detail else ""))

    # ==============================================================
    # 1. Dataset + pipeline
    # ==============================================================
    print("§1 Dataset & pipeline:")
    if a.mode == "mock":
        from test_ui_qt import _build_mock_dataset
        cfg_path = _build_mock_dataset(work)
        sig["dataset"] = {"kind": "mock (14 sumber sintetis)"}
    else:
        if not a.config:
            print("mode real butuh --config <config.json>")
            return 2
        cfg_src = Path(a.config)
        if not cfg_src.exists():
            print(f"config tidak ditemukan: {cfg_src}")
            return 2
        # SALIN config ke work dir (sumber TIDAK disentuh — pipeline
        # hanya MEMBACA Excel dari RootPath).
        cfg_path = work / "config.json"
        shutil.copyfile(cfg_src, cfg_path)
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        sig["dataset"] = {"kind": "real", "RootPath": cfg.get("RootPath")}

    from src.main import run_pipeline
    t0 = time.perf_counter()
    app1, rincian_po, in_detail, audit = run_pipeline(
        config_path=str(cfg_path), verbose=False)
    pipe_s = round(time.perf_counter() - t0, 3)
    sig["stages"]["pipeline"] = {
        "dur_s": pipe_s,
        "append1_rows": 0 if app1 is None else len(app1),
        "append1_cols": [] if app1 is None else [str(c) for c in
                                                 app1.columns],
        "append1_hash": df_hash(app1),
        "rincian_po_rows": 0 if rincian_po is None else len(rincian_po),
        "rincian_po_hash": df_hash(rincian_po),
        "in_detail_rows": 0 if in_detail is None else len(in_detail),
        "in_detail_hash": df_hash(in_detail),
        "audit_hash": df_hash((audit or {}).get("df")),
    }
    check("pipeline selesai",
          app1 is not None and len(app1) > 0,
          f"append1={len(app1)} baris · rincian_po="
          f"{0 if rincian_po is None else len(rincian_po)} · "
          f"in_detail={0 if in_detail is None else len(in_detail)} · "
          f"{pipe_s}s")

    # ==============================================================
    # 2. Isolasi persistensi + UI 10 tab
    # ==============================================================
    print("§2 UI 10 tab (offscreen):")
    import src.business.followup as _fub
    import src.ui.followup as _fui
    import src.business.shared_state as _sst
    _fub._BASE = work
    _fui._BASE = work
    _sst._SETTINGS_BASE = work

    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication(sys.argv[:1])

    def pump(ms: int = 15) -> None:
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    from src.ui_qt.app import MainWindow
    with PeakSampler() as samp:
        win = MainWindow()
        win.show()
        pump(50)
        win.ctx.set_dataset(app1, rincian_po, in_detail, audit)

        def wait_view(v, timeout=180.0) -> bool:
            t0 = time.perf_counter()
            while getattr(v, "_busy", False) or getattr(v, "_pending",
                                                        False):
                pump(15)
                if time.perf_counter() - t0 > timeout:
                    return False
            pump(30)
            return True

        tabs_sig = {}
        _TABLE_ATTRS = ("_table", "_tbl1", "_tbl2", "_tbl3",
                        "_tbl_score", "_tbl_main", "_tbl_name")

        def _view_dfs(v):
            """Semua DataFrame model tabel milik view (nama atribut
            beda per view: nominal _tbl1/2/3, pivot _tbl_main/_tbl_name,
            in_selisih _table/_tbl_score, lainnya _table)."""
            out = []
            for attr in _TABLE_ATTRS:
                t = getattr(v, attr, None)
                if t is not None and hasattr(t, "model_"):
                    try:
                        df = t.model_().dataframe
                        if df is not None:
                            out.append(df)
                    except Exception:
                        pass
            return out

        for key in ("dev_gr", "dev_pcs", "pivot", "radar", "in_selisih",
                    "nominal", "followup", "rincian"):
            v = win._views[key]
            try:
                v.on_shown()
            except Exception as e:
                check(f"tab {key} on_shown", False, str(e))
                continue
            ok = wait_view(v)
            dfs = _view_dfs(v)
            best = max(dfs, key=len, default=None)
            tabs_sig[key] = {
                "rows": 0 if best is None else len(best),
                "cols": 0 if best is None else len(best.columns),
                "hash": df_hash(best),
                "n_tables": len(dfs),
                "rows_all": [len(d) for d in dfs],
            }
        # proses & config: widget hidup (bukan tabel data)
        tabs_sig["proses"] = {"widget": bool(win._views["proses"])}
        tabs_sig["config"] = {"widget": bool(win._views["config"])}
        sig["stages"]["tabs"] = tabs_sig

        n_data_tabs = sum(1 for k in ("dev_gr", "dev_pcs", "pivot",
                                      "in_selisih", "nominal", "followup",
                                      "rincian")
                          if tabs_sig.get(k, {}).get("rows", 0) > 0)
        check("tab data terisi (≥6 dari 8 ber-tabel)",
              n_data_tabs >= 6, f"{n_data_tabs}/8 ber-baris (radar bisa "
              "0 bila tak ada anomali — dataset mock kecil)")
        # --- filter + sort spot-check (deviasi GR) -----------------
        dev = win._views["dev_gr"]
        full_rows = len(dev._table.model_().dataframe)
        mdf = dev._table.model_().dataframe
        if full_rows and "Resto" in mdf.columns:
            r0 = str(mdf["Resto"].iloc[0])
            dev._on_header_filter("Resto", [r0])
            wait_view(dev)
            filt_rows = len(dev._table.model_().dataframe)
            vals = set(dev._table.model_().dataframe["Resto"]
                       .astype(str))
            check("filter header ⧩ bekerja", vals == {r0} or filt_rows == 0,
                  f"{full_rows} → {filt_rows} baris (Resto={r0!r})")
            dev._on_header_filter("Resto", None)
            wait_view(dev)
            check("reset filter", len(
                dev._table.model_().dataframe) == full_rows,
                f"kembali {full_rows} baris")

        # ==========================================================
        # 3. Export roundtrip
        # ==========================================================
        print("§3 Export Excel roundtrip:")
        exp_path = work / "uat_export.xlsx"
        t0 = time.perf_counter()
        win._run_export_to(str(exp_path))
        for _ in range(600):
            pump(50)
            if exp_path.exists():
                time.sleep(0.3)
                break
        exp_ok = exp_path.exists() and exp_path.stat().st_size > 0
        check("export file dibuat", exp_ok,
              f"{exp_path.name} "
              f"{exp_path.stat().st_size // 1024}KB "
              f"{time.perf_counter() - t0:.1f}s" if exp_ok else "gagal")
        if exp_ok:
            from openpyxl import load_workbook
            wb = load_workbook(exp_path, read_only=True)
            sheets = wb.sheetnames
            sig["stages"]["export"] = {
                "sheets": sheets,
                "rows": {s: (wb[s].max_row or 0) for s in sheets},
            }
            # hash header + 3 baris pertama sheet pertama & Append1
            def _sheet_sig(name):
                ws = wb[name]
                vals = []
                for row in ws.iter_rows(min_row=1, max_row=4,
                                        max_col=12, values_only=True):
                    vals.append(hashlib.md5(repr(row).encode())
                                .hexdigest()[:12])
                return vals
            sig["stages"]["export"]["sig_first4"] = _sheet_sig(sheets[0])
            if "Append1" in sheets:
                sig["stages"]["export"]["sig_append1"] = \
                    _sheet_sig("Append1")
            wb.close()
            check("export bisa dibuka openpyxl", len(sheets) >= 3,
                  f"sheets={sheets}")

        # ==========================================================
        # 4. Persistensi
        # ==========================================================
        print("§4 Persistensi:")
        # followup: centang baris pertama deviasi GR
        fu_stage = {}
        model = dev._table.model_()
        from PySide6.QtCore import Qt
        idx = model.index(0, list(model.dataframe.columns).index("✓")) \
            if "✓" in model.dataframe.columns else None
        checked_ok = False
        if idx is not None:
            checked_ok = model.setData(
                idx, Qt.CheckState.Checked,
                Qt.ItemDataRole.CheckStateRole)
        pump(100)
        fu_file = work / "followup.json"
        store = win.ctx.followup_store
        n_fu = len(getattr(store, "rows", {}) or {})
        fu_stage["entries_after_check"] = n_fu
        check("followup ✓ tersimpan", checked_ok and n_fu >= 1,
              f"{n_fu} entri")

        # settings + shutdown flush
        win.close()
        del win
        gc.collect()
        pump(50)
        fu_stage["file_exists"] = fu_file.exists()
        check("followup.json tertulis", fu_file.exists(),
              str(fu_file.name))

        # restart instance baru → followup bertahan
        win2 = MainWindow()
        win2.show()
        pump(50)
        win2.ctx.set_dataset(app1, rincian_po, in_detail, audit)
        for key in ("dev_gr",):
            v = win2._views[key]
            v.on_shown()
            wait_view(v)
        store2 = win2.ctx.followup_store
        n_fu2 = len(getattr(store2, "rows", {}) or {})
        fu_stage["entries_after_restart"] = n_fu2
        check("followup bertahan lintas restart", n_fu2 == n_fu,
              f"{n_fu} == {n_fu2}")
        sig["stages"]["persistensi"] = fu_stage
        win2.close()
        del win2
        gc.collect()

    sig["meta"] = {
        "dur_total_s": round(time.perf_counter() - t_all, 2),
        "peak_rss_mb": round(samp.peak, 1),
        "python": sys.version.split()[0],
        "pandas": pd.__version__,
        "platform": sys.platform,
        "qt_offscreen": True,
    }
    n_fail = sum(1 for c in sig["checks"] if not c["ok"])
    sig["summary"] = {"pass": len(sig["checks"]) - n_fail,
                      "fail": n_fail}

    out_path.write_text(json.dumps(sig, indent=2, default=str),
                        encoding="utf-8")
    print(f"\nSignature → {out_path}")
    print(f"HASIL: {sig['summary']['pass']} PASS · "
          f"{n_fail} FAIL · peak RSS {sig['meta']['peak_rss_mb']}MB")
    return 0 if n_fail == 0 else 1


def compare(fa: str, fb: str) -> int:
    """Bandingkan 2 signature — pipeline/tabel/export/persistensi."""
    a = json.loads(Path(fa).read_text(encoding="utf-8"))
    b = json.loads(Path(fb).read_text(encoding="utf-8"))
    n_ok = n_diff = 0

    def cmp(path, va, vb, label):
        nonlocal n_ok, n_diff
        if va == vb:
            n_ok += 1
            print(f"  [=] {label}")
        else:
            n_diff += 1
            print(f"  [≠] {label}: {va} → {vb}")

    pa, pb = a.get("stages", {}).get("pipeline", {}), \
        b.get("stages", {}).get("pipeline", {})
    for k in ("append1_rows", "append1_hash", "rincian_po_rows",
              "rincian_po_hash", "in_detail_rows", "in_detail_hash",
              "audit_hash"):
        cmp(k, pa.get(k), pb.get(k), f"pipeline.{k}")
    cmp("append1_cols", pa.get("append1_cols"), pb.get("append1_cols"),
        "pipeline.append1_cols (nama+urutan kolom)")

    ta = a.get("stages", {}).get("tabs", {})
    tb = b.get("stages", {}).get("tabs", {})
    for tab in sorted(set(ta) | set(tb)):
        for k in ("rows", "hash"):
            cmp(k, ta.get(tab, {}).get(k), tb.get(tab, {}).get(k),
                f"tab.{tab}.{k}")

    ea = a.get("stages", {}).get("export", {})
    eb = b.get("stages", {}).get("export", {})
    for k in ("sheets", "rows", "sig_first4", "sig_append1"):
        cmp(k, ea.get(k), eb.get(k), f"export.{k}")

    print(f"\nCOMPARE: {n_ok} identik · {n_diff} BEDA")
    return 0 if n_diff == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
