"""probe_v32317_render.py — probe visual v3.23.17+v3.23.18 (offscreen,
non-TI).

Verifikasi render tab Deviasi GR pasca FIX-1/2/3 (+v3.23.18 minus-merah):
1. Heat map kolom Rank (bg gradien; rank 1 merah pekat, '-' tanpa warna).
2. Warna font: DEKORATIF hanya kolom CEK; MINUS-MERAH tetap hidup di
   kolom lain (v3.23.18 — kontrak dua lapis).
3. Resto MLGPAR TIDAK lagi ber-bg amber (FIX-1).
4. Follow-up: klik-tunggal ✓ (add) TIDAK memunculkan dialog konfirmasi;
   uncek ✓ baris terpantau MEMUNCULKAN dialog (kontrak v3.12.3 utuh).
5. Follow-up: DOBEL-klik ✓ (klik 2× cepat) → toggle KEDUA dibatalkan
   (tidak men-trigger konfirmasi unfollow — FIX-4 double-click).
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.ui_qt._qtbootstrap import ensure_qt_system_libs

ensure_qt_system_libs()

import pandas as pd
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication

_QAPP = QApplication.instance() or QApplication(sys.argv[:1])
RESULTS: list[tuple[str, bool, str]] = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), str(detail)))
    print(("  PASS " if ok else "  FAIL ") + name +
          (f" [{detail}]" if detail else ""))


def spin(ms=40):
    _QAPP.processEvents()
    QTimer.singleShot(ms, _QAPP.quit)
    _QAPP.exec()


def wait_until(fn, timeout=120.0):
    import time as _t
    t0 = _t.monotonic()
    while _t.monotonic() - t0 < timeout:
        _QAPP.processEvents()
        try:
            if fn():
                return True
        except Exception:  # noqa: BLE001, S110 — harness probe
            pass
        _t.sleep(0.02)
    return False


def main() -> int:
    import tempfile
    from pathlib import Path
    tmpdir = Path(tempfile.mkdtemp(prefix="sm_probe_"))

    import src.business.followup as _bfu
    import src.ui.followup as _fu
    _fu._BASE = tmpdir
    _bfu._BASE = tmpdir

    from test_ui_qt import _build_mock_dataset
    mock_cfg = _build_mock_dataset(tmpdir)
    import src.ui_qt.views.config_view as _cvmod
    _cvmod.config_path = lambda: mock_cfg

    from src.ui_qt.app import MainWindow
    win = MainWindow()
    win.show()
    spin(50)

    # --- pipeline mock END-TO-END -----------------------------------
    from src.ui_qt.workers import PipelineWorker
    proses = win._views["proses"]
    done_res: dict = {}

    def _on_done(result):
        done_res["result"] = result
        proses._on_done(result)

    w = PipelineWorker(parent=proses, config_path=str(mock_cfg))
    w.done.connect(_on_done)
    w.finished.connect(w.deleteLater)
    w.start()
    wait_until(lambda: bool(done_res), timeout=180.0)
    spin(120)
    check("P0: pipeline mock selesai + data terisi",
          win.ctx.has_data(), f"rows={len(win.ctx.append1_df)}")

    # --- buka tab deviasi GR + tunggu render -------------------------
    tabs = win.centralWidget()
    idx_gr = next(i for i in range(tabs.count())
                  if "Deviasi GR" in tabs.tabText(i))
    tabs.setCurrentIndex(idx_gr)
    dev = win._views["dev_gr"]
    dev.on_shown()
    spin(200)
    model = dev._table.model_()
    df = model.dataframe
    check("P1: deviasi GR ter-render (baris > 0)", len(df) > 0,
          f"rows={len(df)}")

    cols = list(df.columns)

    def _bg(r, c_name):
        return model.data(
            model.index(r, cols.index(c_name)),
            Qt.ItemDataRole.BackgroundRole)

    def _fg(r, c_name):
        return model.data(
            model.index(r, cols.index(c_name)),
            Qt.ItemDataRole.ForegroundRole)

    # --- (1) HEAT MAP RANK -------------------------------------------
    from src.ui_qt.views.deviasi_view import _rank_heat_bg
    check("H1: fn heat unit rank 1 → red-700",
          _rank_heat_bg("1", "Rank") == "#b91c1c")
    heat_found = 0
    rank_none = 0
    for r in range(model.rowCount()):
        if model.is_separator(r):
            continue
        src = model.source_row(r)
        v = str(df.iat[src, cols.index("Rank")])
        bg = _bg(r, "Rank")
        heat = _rank_heat_bg(v, "Rank")
        if heat is None:
            rank_none += 1
            if bg is not None:
                check(f"H2: rank {v!r} tanpa-heat tak berwarna "
                      f"(row {r})", False, f"bg={bg}")
        else:
            heat_found += 1
            if bg is None or bg.name().lower() != heat:
                check(f"H3: rank {v!r} bg={heat} diterapkan (row {r})",
                      False, f"got {bg}")
    check("H4: sel Rank ber-heat ditemukan (gradien aktif)",
          heat_found > 0, f"heat={heat_found} plain={rank_none}")

    # --- (2) WARNA FONT: dekoratif hanya CEK · minus-merah hidup -----
    # v3.23.18 — kontrak DUA LAPIS (user: "di tab deviasi gr dan deviasi
    # pcs kok nilai minus tidak berwarna merah?" pasca v3.23.17):
    # (i) warna DEKORATIF (zero-abu/warna-label-baris/COM) tetap
    # digerbangi whitelist CEK; (ii) warna SEMANTIK minus-merah tetap
    # hidup di kolom non-CEK. Pelanggaran = sel non-CEK ber-warna
    # NON-merah, ATAU sel merah yang BUKAN nilai minus.
    from src.ui_qt.models import _is_neg_display as _neg_disp
    bad_fg = []
    red_neg = 0
    for r in range(model.rowCount()):
        if model.is_separator(r):
            continue
        for c in ("Deviasi", "Nominal", "Sistem", "Resto",
                  "Nama Barang", "Satuan"):
            if c not in cols:
                continue
            fg = _fg(r, c)
            if fg is None:
                continue
            src = model.source_row(r)
            v = df.iat[src, cols.index(c)]
            if fg.name().lower() == "#dc2626" and _neg_disp(str(v)):
                red_neg += 1          # minus-merah sah (kontrak baru)
                continue
            bad_fg.append((r, c, str(fg), str(v)))
    check("F1: kolom NON-CEK hanya minus-merah (0 warna dekoratif)",
          not bad_fg, f"violations={bad_fg[:3]}")
    check("F1b: ada sel minus ber-merah di kolom non-CEK (aktif)",
          red_neg > 0, f"red_minus_cells={red_neg}")

    # sel CEK ber-label → fg label utama HIDUP (warna kolom cek).
    # Model sintetis: 1 baris ber-label 'RI Balancing' (fg #92400e
    # dari CEK_LABEL_COLORS) — whitelist {"CEK"} aktif + sel positif
    # (Sistem 3.000 → default) sbg kontrol non-minus.
    from src.ui_qt.models import StockDataFrameModel
    from src.ui_qt.views.deviasi_view import _cek_row_color
    m2 = StockDataFrameModel(pd.DataFrame({
        "CEK": ["RI Balancing"], "Deviasi": ["(1.234,5)", ],
        "Rank": [1], "Resto": ["MLGPAR"], "Sistem": ["3.000"]}))
    m2.set_row_key_column("__iid")
    df2m = m2.dataframe
    df2m["__iid"] = ["r0"]
    m2.set_dataframe(df2m)
    m2.set_row_colors(lambda rec: _cek_row_color(str(rec.get("CEK", ""))))
    m2.set_font_color_columns(("CEK",))
    i2 = m2.index(0, 0)
    fg_cek = m2.data(i2, Qt.ItemDataRole.ForegroundRole)
    fg_dev = m2.data(m2.index(0, 1), Qt.ItemDataRole.ForegroundRole)
    fg_pos = m2.data(m2.index(0, 4), Qt.ItemDataRole.ForegroundRole)
    check("F2: kolom CEK tetap ber-warna font (label utama)",
          fg_cek is not None and fg_cek.name().lower() == "#92400e",
          f"fg={fg_cek}")
    check("F3: minus-kurung di kolom NON-CEK → MERAH (v3.23.18)",
          fg_dev is not None and fg_dev.name().lower() == "#dc2626",
          f"fg={fg_dev}")
    check("F3b: sel positif di kolom NON-CEK → teks default",
          fg_pos is None, f"fg={fg_pos}")
    # tanpa whitelist → minus merah universal tetap hidup (tab lain)
    m3 = StockDataFrameModel(pd.DataFrame(
        {"Deviasi": ["(1.234,5)"]}))
    fg3 = m3.data(m3.index(0, 0), Qt.ItemDataRole.ForegroundRole)
    check("F4: tanpa whitelist (tab lain) minus-merah tetap hidup",
          fg3 is not None and fg3.name().lower() == "#dc2626",
          f"fg={fg3}")

    # --- (3) RESTO tanpa amber ---------------------------------------
    amber = []
    for r in range(model.rowCount()):
        if model.is_separator(r):
            continue
        bg = _bg(r, "Resto")
        if bg is not None and bg.name().lower() in ("#fef3c7", "#fffbeb"):
            amber.append((r, bg.name()))
    check("R1: sel Resto MLGPAR/BDGSEK TANPA amber (FIX-1)",
          not amber, f"amber={amber[:3]}")

    # --- (4/5) FOLLOW-UP klik ✓ -------------------------------------
    # patch dialog ask_yes_no → rekam
    import src.ui_qt.widgets as _W
    calls: list = []
    _orig_ask = _W.ask_yes_no

    def _spy_ask(parent, title, text, *a, **k):
        calls.append((title, text))
        return True

    _W.ask_yes_no = _spy_ask
    import src.ui_qt.views.deviasi_view as _DV
    _DV.ask_yes_no = _spy_ask

    store = win.ctx.followup_store
    n0 = len(store)
    col_check = cols.index("✓")
    # baris data pertama (bukan separator)
    row0 = next(r for r in range(model.rowCount())
                if not model.is_separator(r))

    # klik tunggal = setData (jalur user mouseRelease)
    model.setData(model.index(row0, col_check),
                  Qt.CheckState.Checked, Qt.ItemDataRole.CheckStateRole)
    spin(80)
    check("U1: centang ✓ → entri masuk store TANPA dialog",
          len(store) == n0 + 1 and not calls,
          f"store={len(store)} dialogs={len(calls)}")

    # uncek → dialog konfirmasi muncul (kontrak v3.12.3)
    model.setData(model.index(row0, col_check),
                  Qt.CheckState.Unchecked, Qt.ItemDataRole.CheckStateRole)
    spin(80)
    check("U2: uncek ✓ terpantau → KONFIRMASI muncul (kontrak utuh)",
          any("Follow Up" in t for t, _ in calls) and len(store) == n0,
          f"dialogs={len(calls)} store={len(store)}")

    # FIX-4: dobel-klik (2× toggle cepat) → toggle kedua DIBATALKAN
    calls.clear()
    n_after_u2 = len(store)  # baris row0 saat ini ☐ (entri keluar di U2)
    tbl = dev._table
    tbl._last_check_toggle = None  # reset state gerbang
    # dobel-klik baris ☐: klik-1 centang (add), klik-2 (interval
    # dobel-klik Qt) HARUS no-op — dulu: uncek → dialog konfirmasi
    # unfollow meledak tepat setelah menambah (keluhan user).
    idx_c = model.index(row0, col_check)
    tbl._toggle_check_cell(idx_c)      # klik pertama: centang (add)
    tbl._toggle_check_cell(idx_c)      # klik kedua dobel: HARUS no-op
    spin(80)
    check("U3: FIX-4 dobel-klik ✓ → toggle kedua no-op (tak ada dialog)",
          len(store) == n_after_u2 + 1 and not calls,
          f"store={len(store)} (={n_after_u2}+1) dialogs={len(calls)}")
    # klik ✓ baris BERBEDA tetap bekerja (gerbang hanya sel sama)
    row1 = next((r for r in range(model.rowCount())
                 if not model.is_separator(r) and r != row0), None)
    if row1 is not None:
        tbl._toggle_check_cell(model.index(row1, col_check))
        spin(80)
        check("U4: klik ✓ baris lain tetap toggle (gerbang per-sel)",
              len(store) == n_after_u2 + 2,
              f"store={len(store)}")
        model.setData(model.index(row1, col_check),
                     Qt.CheckState.Unchecked,
                     Qt.ItemDataRole.CheckStateRole)
        calls.clear()
        spin(80)  # uncek → dialog → spy True → entri keluar
    _W.ask_yes_no = _orig_ask
    _DV.ask_yes_no = _orig_ask

    # --- (6) CEK ▾ dinamis dari data (FIX-7) --------------------------
    labs = dev._cek_filter_labels()
    present = set()
    model_df = model.dataframe
    if "__cek_label" in model_df.columns:
        present = {str(v) for v in model_df["__cek_label"].tolist()
                    if str(v)}
    check("K1: CEK ▾ menawarkan hanya label yang ADA di data",
          all(l in present or l == "(tanpa CEK)" for l in labs)
          and len(labs) <= len(present) + 1,
          f"labels={labs} present={present}")
    # label TIDAK ADA di data tak ditawarkan (mis. 'Tanpa Sistem');
    # '(tanpa CEK)' SAH bila ada baris tanpa label
    check("K2: label tanpa baris (mis. 'Tanpa Sistem') disembunyikan",
          all(l in present or l == "(tanpa CEK)" for l in labs),
          f"labels={labs}")
    # statis lama menawarkan 21 label — dinamis jauh lebih ringkas
    check("K3: daftar dinamis ⊂ statis (bukan daftar penuh 22)",
          len(labs) < 22, f"n={len(labs)}")

    # --- bersihkan ---------------------------------------------------
    store.rows.clear()
    try:
        win.close()
    finally:
        spin(20)
    n_pass = sum(1 for _n, ok, _d in RESULTS if ok)
    print(f"\nPROBE: {n_pass} PASS · {len(RESULTS) - n_pass} FAIL")
    return 0 if n_pass == len(RESULTS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
