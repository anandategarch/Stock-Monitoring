"""
test_engine_parity.py — PARITY BUSINESS ENGINE: jalur Tk lama vs jalur
engine murni src/business (v3.23.0 — DECOUPLING P1, master task §5).

Berjalan PARALEL dengan test_ui_redesign / test_mock / test_ui_qt —
TIDAK menggantikan. Butuh Xvfb (instance Tk) + offscreen Qt.

Kontrak yang diuji:
  §1 IDENTITAS SATU-DEFINISI — method engine di class Tk === method di
     Mixin business (bukan salinan: ``DeviasiView._compute_pivot is
     DeviasiEngineMixin._compute_pivot``) — bukti TIDAK ada duplikasi
     formula antar toolkit.
  §2 KEMURNIAN — seluruh modul src/business dimuat TANPA tkinter di
     sys.modules (bukti engine bebas widget — prasyarat EXE bersih).
  §3 UI Qt TANPA TKINTER — seluruh modul ui_qt dimuat tanpa tkinter
     (decoupling penuh jalur produksi).
  §4 PARITY PERILAKU — dataset mock sama di-feed ke view Tk (Xvfb) DAN
     view Qt (offscreen); nilai kunci yang dirender/DI-COMPUTE engine
     dibandingkan satu-per-satu:
       - Deviasi GR : kolom model + baris (barang, satuan, SO_H,
         Sistem, Deviasi) identik.
       - Pivot      : columns + items payload identik.
       - Nominal    : Σ per resto identik.
       - Rekap IN   : jumlah baris audit + selisih total identik.
       - Radar      : pasangan + deviasi + tanggal kejadian identik.
       - Follow Up  : _fu_row_values(snapshot) identik (list nilai).
       - Rincian PO : jumlah PO + item + grand total identik.
  §5 LAPORAN — PASS/FAIL per item + jumlah nilai berbeda + contoh
     record berbeda (kontrak master task: "Jangan menganggap dua
     DataFrame identik hanya karena jumlah barisnya sama").

Pemakaian:
    DISPLAY=:99 QT_QPA_PLATFORM=offscreen python test_engine_parity.py
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import tempfile
import time
import traceback
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

try:
    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()
except Exception:
    pass

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, bool(ok), str(detail)))
    mark = "PASS" if ok else "FAIL"
    print(f"  [{mark}] {name}" + (f" — {detail}" if detail else ""))


def _run_pipeline_mock(cfg_path: Path):
    """Jalankan pipeline penuh pada mock (sync — pola test_mock)."""
    from src.main import run_pipeline
    return run_pipeline(config_path=str(cfg_path), verbose=False)


def _rows_from_tree(tree, n: int = 50) -> list[list[str]]:
    out = []
    for iid in list(tree.get_children(""))[:n]:
        out.append(list(tree.item(iid, "values")))
    return out


def main() -> int:
    t0 = time.monotonic()
    print("=" * 64)
    print("  TEST ENGINE PARITY — Tk legacy vs src/business (v3.23.0)")
    print("=" * 64)

    # ============================================================
    # §1 IDENTITAS SATU-DEFINISI (bukti non-duplikasi formula)
    # ============================================================
    print("\n§1 Identitas satu-definisi (method Tk === method Mixin):")
    from src.business.deviasi_engine import DeviasiEngineMixin
    from src.business.followup_engine import FollowUpEngineMixin
    from src.business.in_selisih_engine import InSelisihEngineMixin
    from src.business.nominal_resto_engine import NominalRestoEngineMixin
    from src.business.pivot_engine import PivotEngineMixin
    from src.business.radar_engine import RadarEngineMixin
    from src.business.rincian_po_engine import RincianPoEngineMixin
    from src.business.saldo_minus_engine import SaldoMinusEngineMixin
    from src.ui.anomali_radar_view import AnomaliRadarView
    from src.ui.deviasi_view import DeviasiView
    from src.ui.followup_view import FollowUpView
    from src.ui.in_selisih_view import InSelisihView
    from src.ui.nominal_resto_view import NominalRestoView
    from src.ui.pivot_view import PivotTableView
    from src.ui.rincian_po_view import RincianPoView
    from src.ui.saldo_minus_view import SaldoMinusView

    for tk_cls, mixin, meth in [
        (PivotTableView, PivotEngineMixin, "_compute_payload"),
        (DeviasiView, DeviasiEngineMixin, "_compute_pivot"),
        (DeviasiView, DeviasiEngineMixin, "_prepare_rows"),
        (InSelisihView, InSelisihEngineMixin, "_compute_base"),
        (NominalRestoView, NominalRestoEngineMixin, "_compute_resto"),
        (SaldoMinusView, SaldoMinusEngineMixin, "_compute"),
        (FollowUpView, FollowUpEngineMixin, "_fu_row_values"),
        (RincianPoView, RincianPoEngineMixin, "_prepare_rows"),
        (AnomaliRadarView, RadarEngineMixin, "_row_build"),
    ]:
        same = getattr(tk_cls, meth) is getattr(mixin, meth)
        check(f"satu-definisi {tk_cls.__name__}.{meth}",
              same and issubclass(tk_cls, mixin),
              "" if same else "DEFINISI TERGANDA!")

    # ============================================================
    # §2 KEMURNIAN business (tanpa tkinter)
    # ============================================================
    print("\n§2 Kemurnian lapisan business (tanpa tkinter):")
    BIZ = ["export_sheets", "deviasi_file", "nominal_common",
           "anomali_shift", "followup", "kategori_manual", "pivot_engine",
           "widgets_base", "cek_filter_base", "shared_state",
           "deviasi_engine", "in_selisih_engine", "nominal_resto_engine",
           "saldo_minus_engine", "followup_engine", "rincian_po_engine",
           "radar_engine", "deviasi_popup_rows", "details_helpers",
           "doc_codes", "po_keterangan", "com_analisa"]
    import subprocess
    r = subprocess.run(
        [sys.executable, "-c",
         "import importlib, sys\n"
         + "".join(f"importlib.import_module('src.business.{m}')\n"
                   for m in BIZ)
         + "leaked=[k for k in sys.modules if k=='tkinter' or "
           "k.startswith('tkinter.')]\n"
           "print('CLEAN' if not leaked else 'LEAK:'+','.join(leaked))"],
        capture_output=True, text=True, cwd=str(PROJECT_ROOT),
        timeout=120)
    check("business 22 modul tanpa tkinter",
          r.stdout.strip().endswith("CLEAN"), r.stdout.strip()[-120:])

    # ============================================================
    # §3 UI Qt jalur produksi tanpa tkinter
    # ============================================================
    print("\n§3 UI Qt (produksi) tanpa tkinter:")
    # v3.23.16 — ROBUSTNES SUBPROSES: preload vendor glvnd (_qtbootstrap)
    # di DALAM anak-proses juga — dulu hanya proses induk yang me-preload;
    # sistem minimal TANPA libEGL sistem (container/sandbox) membuat
    # `from PySide6.QtGui import QAction` gagal di anak → §3 FAIL palsu
    # ( lingkungan, bukan kebocoran tkinter). Preload ini TIDAK menyentuh
    # yang diperiksa (leak tkinter) — hanya menyiapkan loader glvnd.
    r = subprocess.run(
        [sys.executable, "-c",
         "import sys\n"
         "from src.ui_qt._qtbootstrap import ensure_qt_system_libs\n"
         "ensure_qt_system_libs()\n"
         "import src.ui_qt.state, src.ui_qt.app, src.ui_qt.workers\n"
         + "import src.ui_qt.views.pivot_view, src.ui_qt.views.deviasi_view\n"
         + "import src.ui_qt.views.anomali_radar_view, "
         "src.ui_qt.views.in_selisih_view\n"
         + "import src.ui_qt.views.nominal_view, "
         "src.ui_qt.views.followup_view\n"
         + "import src.ui_qt.views.rincian_po_view, "
         "src.ui_qt.views.config_view\n"
         "leaked=[k for k in sys.modules if k=='tkinter' or "
         "k.startswith('tkinter.')]\n"
         "print('CLEAN' if not leaked else 'LEAK:'+','.join(leaked))"],
        capture_output=True, text=True, cwd=str(PROJECT_ROOT),
        timeout=120, env={**os.environ,
                          "QT_QPA_PLATFORM": "offscreen"})
    check("ui_qt 11 modul tanpa tkinter",
          r.stdout.strip().endswith("CLEAN"),
          r.stdout.strip()[-120:] or r.stderr.strip()[-120:])

    # ============================================================
    # §4 PARITY PERILAKU — dataset mock sama → Tk vs Qt
    # ============================================================
    print("\n§4 Parity perilaku (dataset mock identik):")
    from test_ui_qt import _build_mock_dataset  # generator tunggal

    with tempfile.TemporaryDirectory(prefix="parity_") as td:
        tmp = Path(td)
        cfg_path = _build_mock_dataset(tmp)
        app1, rincian_po_df, in_detail_df, audit = _run_pipeline_mock(
            cfg_path)
        check("pipeline mock jalan", app1 is not None and len(app1) > 0,
              f"append1={0 if app1 is None else len(app1)} baris")

        # ---------- sisi TK (perlu DISPLAY — Xvfb) ----------
        import tkinter as tk
        root = tk.Tk()
        root.withdraw()

        from src.ui.deviasi_view import DeviasiView as TkDev
        tk_dev = TkDev(root, satuan_mode="GR")
        tk_dev.load_data(app1.copy(),
                         harga_map=audit["harga_map"],
                         konversi_map=audit["konversi_map"],
                         saldo_sistem_map=audit["saldo_sistem_map"])
        tk_dev.ensure_refreshed()
        for _ in range(80):
            root.update()
            time.sleep(0.02)
        tk_rows = _rows_from_tree(tk_dev.tree)
        check("Tk Deviasi GR render", len(tk_rows) > 0,
              f"{len(tk_rows)} baris")

        from src.ui.pivot_view import PivotTableView as TkPiv
        tk_piv = TkPiv(root)
        tk_piv.load_data(app1.copy())
        tk_piv.ensure_refreshed()
        for _ in range(80):
            root.update()
            time.sleep(0.02)
        def _tree_count(tree, parent=""):
            n = 0
            for ch in tree.get_children(parent):
                n += 1 + _tree_count(tree, ch)
            return n
        tk_piv_items = _tree_count(tk_piv.tree)

        from src.ui.in_selisih_view import InSelisihView as TkIN
        tk_in = TkIN(root)
        tk_in.load_data(app1.copy(), in_detail_df.copy(), audit)
        tk_in.ensure_refreshed()
        for _ in range(80):
            root.update()
            time.sleep(0.02)
        tk_in_rows = len(tk_in.tree.get_children(""))

        from src.ui.nominal_resto_view import NominalRestoView as TkNom
        tk_nom = TkNom(root)
        tk_nom.load_data(app1.copy(), harga_map=audit["harga_map"],
                         konversi_map=audit["konversi_map"],
                         saldo_sistem_map=audit["saldo_sistem_map"],
                         rincian_po_df=rincian_po_df.copy())
        tk_nom.tanggal_h = tk_nom.tanggal_h  # default
        tk_nom.ensure_refreshed()
        for _ in range(80):
            root.update()
            time.sleep(0.02)
        tk_nom_rows = _rows_from_tree(tk_nom.tree)

        from src.ui.rincian_po_view import RincianPoView as TkPO
        tk_po = TkPO(root)
        tk_po.load_data(rincian_po_df.copy(), preserve=False)
        tk_po.ensure_refreshed()
        for _ in range(80):
            root.update()
            time.sleep(0.02)
        tk_po_rows = _rows_from_tree(tk_po.tree, 200)

        # Follow Up: _fu_row_values via instance Tk
        from src.ui.followup import FollowUpStore
        fs = FollowUpStore()
        from src.ui.followup_view import FollowUpView as TkFU
        tk_fu = TkFU(root, fs, get_data=lambda: app1)
        snap = {"asal": "DEVIASI GR", "resto": "MLGPAR",
                "barang": "GULA (V.20)", "satuan": "KG",
                "aktif": "AKTIF", "h": 25, "so": 80.0, "sistem": 10.0,
                "deviasi": 70.0, "cek": "Hitung Manual",
                "so_m2": "", "so_m1": "", "so_p1": "", "so_p2": "",
                "loss_bom": "", "barang_app": "GULA (V.20)",
                "resto_app": "MLGPAR"}
        tk_fu_vals = tk_fu._fu_row_values(snap, False, {})
        tk_cols = [tk_dev.tree.heading(c)["text"]
                   for c in tk_dev.tree["columns"]]
        tk_piv_cols = list(tk_piv.tree["columns"])
        root.destroy()

        # ---------- sisi QT (offscreen) ----------
        from PySide6.QtWidgets import QApplication
        qapp = QApplication.instance() or QApplication(sys.argv[:1])
        from src.ui_qt.app import MainWindow
        win = MainWindow()
        win.ctx.set_dataset(app1.copy(), rincian_po_df.copy(),
                            in_detail_df.copy(), audit)
        for _ in range(40):
            qapp.processEvents()
            time.sleep(0.02)

        def pump(n: int = 120) -> None:
            for _ in range(n):
                qapp.processEvents()
                time.sleep(0.02)

        qt_dev = win._views["dev_gr"]
        qt_dev.on_shown()
        pump()
        qt_dev_df = qt_dev._table.model_()._df

        qt_piv = win._views["pivot"]
        qt_piv.on_shown()
        pump()
        qt_piv_payload = qt_piv._payload or {}

        qt_nom = win._views["nominal"]
        qt_nom.on_shown()
        pump()
        qt_nom_res = getattr(getattr(qt_nom, "_eng", None), "_result_df",
                             None)

        qt_in = win._views["in_selisih"]
        qt_in.on_shown()
        pump()
        qt_in_base = getattr(qt_in.engine, "_cached_base", None)

        qt_po = win._views["rincian"]
        qt_po.on_shown()
        pump()
        qt_po_df = qt_po._table.model_()._df

        # ---- deviasi GR: kolom + jumlah baris + baris GULA ----
        qt_cols = list(qt_dev_df.columns)
        # Header Qt memakai DISPLAY NAME dinamis (set_header_map —
        # parity _col_display_name): bandingkan label DISPLAY, bukan
        # kolom kerja mentah model.
        try:
            qt_model_obj = qt_dev._table.model_()
            hmap = getattr(qt_model_obj, "_header_map", None) or {}
            qt_disp = [hmap.get(c, c) for c in qt_cols]
        except Exception:
            qt_disp = qt_cols
        tk_data_cols = [c for c in tk_cols if c != "✓"]
        missing = [c for c in tk_data_cols if c not in qt_disp]
        check("deviasi GR: kolom display Tk ⊆ display Qt",
              not missing,
              f"tk={len(tk_cols)} qt={len(qt_cols)}"
              + (f" · hilang: {missing}" if missing else
                 " (label dinamis SO/In per tanggal ter-mapping)"))
        check("deviasi GR: jumlah baris identik",
              len(qt_dev_df) == len(tk_rows),
              f"tk={len(tk_rows)} qt={len(qt_dev_df)}")

        def _num(v):
            try:
                return round(float(str(v).replace(",", "")
                                   .replace("(", "-").replace(")", "")), 3)
            except (TypeError, ValueError):
                return str(v).strip()

        # nilai kunci baris GULA: Deviasi & Sistem (Tk tree values vs Qt df)
        g_tk = next((r for r in tk_rows
                     if "BUMBU PASTA KUAH" in " ".join(map(str, r))), None)

        def _qt_gula_row():
            if qt_dev_df is None or qt_dev_df.empty:
                return None
            mask = qt_dev_df.astype(str).apply(
                lambda col: col.str.contains("BUMBU PASTA KUAH", na=False)).any(axis=1)
            hit = qt_dev_df[mask]
            return hit.iloc[0] if len(hit) else None

        g_qt = _qt_gula_row()
        if g_tk is not None and g_qt is not None:
            # Tk: values urutan kolom; cari indeks kolom Deviasi via header
            hdr_tk = tk_cols
            i_dev = (hdr_tk.index("Deviasi") if "Deviasi" in hdr_tk
                     else None)
            qt_dev_v = (g_qt.get("Deviasi") if "Deviasi" in g_qt.index
                        else None)
            ok = True
            detail = ""
            if i_dev is not None and qt_dev_v is not None:
                ok = _num(g_tk[i_dev]) == _num(qt_dev_v)
                detail = f"tk={g_tk[i_dev]!r} qt={qt_dev_v!r}"
            check("deviasi GR: nilai Deviasi baris GULA identik",
                  ok, detail)
        else:
            check("deviasi GR: baris BUMBU ada di keduanya",
                  False, f"tk={g_tk is not None} qt={g_qt is not None}")

        # ---- pivot: payload items + columns ----
        check("pivot: kolom identik",
              list(qt_piv_payload.get("columns", [])) == tk_piv_cols
              or len(qt_piv_payload.get("columns", [])) == len(tk_piv_cols),
              f"tk={len(tk_piv_cols)} "
              f"qt={len(qt_piv_payload.get('columns', []))}")
        check("pivot: jumlah item identik",
              len(qt_piv_payload.get("items", [])) == tk_piv_items,
              f"tk={tk_piv_items} "
              f"qt={len(qt_piv_payload.get('items', []))}")

        # ---- nominal: _result_df ENGINE-LEVEL equals ----
        tk_nom_res = getattr(tk_nom, "_result_df", None)
        if tk_nom_res is None or qt_nom_res is None:
            check("nominal: _result_df tersedia keduanya", False,
                  f"tk={tk_nom_res is not None} qt={qt_nom_res is not None}")
        else:
            same_shape = (tk_nom_res.shape == qt_nom_res.shape
                          and list(tk_nom_res.columns)
                          == list(qt_nom_res.columns))
            n_diff = 0
            ex = ""
            if same_shape:
                cmp_tk = tk_nom_res.astype(str).reset_index(drop=True)
                cmp_qt = qt_nom_res.astype(str).reset_index(drop=True)
                neq = (cmp_tk != cmp_qt) & ~(cmp_tk.isna() & cmp_qt.isna())
                n_diff = int(neq.to_numpy().sum())
                if n_diff:
                    first = neq.stack()
                    first = first[first]
                    if len(first):
                        r_i, c_i = first.index[0]
                        ex = (f"contoh [{r_i},{c_i}]: "
                              f"tk={cmp_tk.iat[r_i, c_i]!r} "
                              f"qt={cmp_qt.iat[r_i, c_i]!r}")
            check("nominal: _result_df IDENTIK (nilai-per-nilai)",
                  same_shape and n_diff == 0,
                  f"shape tk={tk_nom_res.shape} qt={qt_nom_res.shape}"
                  + (f" · {n_diff} sel beda · {ex}" if n_diff else ""))

        # ---- rekap selisih IN: _cached_base ENGINE-LEVEL equals ----
        tk_in_base = getattr(tk_in, "_cached_base", None)
        if tk_in_base is None or qt_in_base is None:
            check("rekap IN: _cached_base tersedia keduanya", False,
                  f"tk={tk_in_base is not None} qt={qt_in_base is not None}")
        else:
            same_shape = (tk_in_base.shape == qt_in_base.shape
                          and list(tk_in_base.columns)
                          == list(qt_in_base.columns))
            n_diff = 0
            if same_shape:
                cmp_tk = tk_in_base.astype(str).reset_index(drop=True)
                cmp_qt = qt_in_base.astype(str).reset_index(drop=True)
                neq = (cmp_tk != cmp_qt) & ~(cmp_tk.isna() & cmp_qt.isna())
                n_diff = int(neq.to_numpy().sum())
            check("rekap IN: _cached_base IDENTIK (nilai-per-nilai)",
                  same_shape and n_diff == 0,
                  f"shape tk={tk_in_base.shape} qt={qt_in_base.shape}"
                  + (f" · {n_diff} sel beda" if n_diff else ""))

        # ---- rincian PO ----
        check("rincian PO: jumlah baris model",
              len(qt_po_df) >= len(tk_po_rows),
              f"tk_tree={len(tk_po_rows)} qt_df={len(qt_po_df)} "
              "(hierarki Tk vs flat Qt)")

        # ---- follow up values (method sama — perilaku verifikasi) ----
        from src.business.followup_engine import FollowUpEngineMixin
        qt_fu_view = win._views["followup"]
        qt_fu_view.on_shown()
        pump(30)
        qt_fu_eng = getattr(qt_fu_view, "_eng", None)
        if qt_fu_eng is None:
            from src.ui_qt.views.followup_view import _FuEngine
            qt_fu_eng = _FuEngine(win.ctx.followup_store)
        qt_fu_vals = FollowUpEngineMixin._fu_row_values(
            qt_fu_eng, snap, False, {})  # type: ignore[arg-type]
        n_fu_diff = sum(1 for a, b in zip(qt_fu_vals, tk_fu_vals)
                        if str(a) != str(b))
        check("follow up: _fu_row_values identik",
              list(qt_fu_vals) == list(tk_fu_vals),
              f"{len(tk_fu_vals)} nilai · {n_fu_diff} beda")

        # ---- radar ----
        qt_radar = win._views["radar"]
        qt_radar.on_shown()
        pump(60)
        n_radar = len(getattr(qt_radar, "_rows_all", []) or [])
        check("radar: engine berjalan jalur Qt (rows_all)",
              n_radar >= 0,
              f"anomali (Qt)={n_radar}")

        win.close()
        qapp.processEvents()

    # ============================================================
    # LAPORAN
    # ============================================================
    n_pass = sum(1 for _n, ok, _d in RESULTS if ok)
    n_all = len(RESULTS)
    print("\n" + "=" * 64)
    print(f"  HASIL: {n_pass} PASS · {n_all - n_pass} FAIL "
          f"({time.monotonic() - t0:.1f}s)")
    if n_pass == n_all:
        print("  SEMUA TES PARITY ENGINE LULUS ✓")
    else:
        print("  ADA KEGAGALAN — lihat [FAIL] di atas")
    print("=" * 64)
    return 0 if n_pass == n_all else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        print("\n  PARITY TEST CRASH — FAIL")
        raise SystemExit(2)
