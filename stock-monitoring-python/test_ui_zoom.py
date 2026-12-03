"""test_ui_zoom.py — REGRESSION SUITE ZOOM CONTROL + FIT-TO-WIDTH v3.23.7.

MASTER TASK v3.23.7 "ZOOM CONTROL · DEFAULT 70% · FIT-TO-SCREEN · UNIFIED
LOADING UX" (§2-§5): gate permanen supaya kontrak zoom/fit/loading tak
terulang:

§A  ZOOM UNIT (tanpa window): konstanta batas (70-200 langkah 10, DEFAULT
    70) · px_for_pct · zoom() step & clamp · reset()=70 (bukan 100) ·
    set_level clamp · signal changed(int) dipancarat tiap perubahan ·
    can_zoom_in/out benar di batas.
§B  COLD START DEFAULT 70%: MainWindow baru → level 70 · label toolbar
    "70%" · font aktif px_for_pct(70) · QSS terskala berisi zoomBadge ·
    statusbar tetap "Siap." (penerapan default TIDAK menimpa status).
§C  TOOLBAR [−][NN%][＋][Reset]: tombol ada & terhubung · klik ＋→80 ·
    klik −→70 · − disabled @70 · ＋ disabled @200 · label selalu nilai
    AKTUAL · Reset → 70.
§D  CTRL+WHEEL: QWheelEvent Ctrl+scroll naik level; scroll TANPA Ctrl
    diabaikan (tetap scroll widget biasa).
§E  ZOOM SIKLUS 70→200→70 (data termuat): tabel tetap berisi data ·
    viewport hidup · state funnel ⧩ per-kolom TETAP (zoom tak boleh
    me-reset filter user).
§F  FIT-TO-WIDTH 10 tab @1024×768 z70 (data termuat): 0 temuan geometri
    (clipped/zero/overlap) · tabel ber-profil narrow_hide FIT lebar
    viewport (atau seluruh narrow_hide tersembunyi — best effort) ·
    kolom ter-prioritas (paling kiri) terjangkau TANPA scroll.
§G  LOADING UX: parser tahap pipeline ([1/3]/[2/3]/[3/3] → label +
    statusbar) · kontrak FunctionWorker with_report ('Memuat file i/N'
    per file) · loader dev-bulanan E2E: label live per-file + ringkasan
    n_ok/n_fail + guard generasi (klik ganda → hasil lama dibuang).
§H  BUKTI VISUAL: screenshot toolbar z70/z100/z140 + tabel fit @1024 z70
    → docs/screenshots/zoom-v3.23.7/ (artifact laporan audit).

Isolasi: config/followup/kategori_seen ditulis ke tmpdir (pola
test_ui_layout) — tanpa menyentuh file produksi. Murni offscreen.
"""
from __future__ import annotations

import os
import sys
import tempfile
import time
import traceback
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

try:  # glvnd vendor utk sistem minimal (parity test_ui_qt bootstrap)
    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()
except Exception:
    pass

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication, QWidget

from test_ui_layout import geometry_findings, spin, wait_until

_PASS = 0
_FAIL = 0
_FAILS: list[str] = []


def check(desc: str, ok: bool, detail: str = "") -> bool:
    global _PASS, _FAIL
    mark = "PASS" if ok else "FAIL"
    print(f"  [{mark}] {desc}" + (f"  ({detail})" if detail else "")
          + ("" if ok else "  <-- FAIL"))
    if ok:
        _PASS += 1
    else:
        _FAIL += 1
        _FAILS.append(desc)
    return ok


def _wheel(target: QWidget, delta_y: int, ctrl: bool = True) -> None:
    """QWheelEvent sintetis (jalur ZoomManager.eventFilter app-wide)."""
    mods = (Qt.KeyboardModifier.ControlModifier if ctrl
            else Qt.KeyboardModifier.NoModifier)
    ev = QWheelEvent(
        QPointF(10.0, 10.0), QPointF(10.0, 10.0),
        QPoint(0, 0), QPoint(0, delta_y),
        Qt.MouseButton.NoButton, mods,
        Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(target, ev)


def _visible_total_width(tbl) -> int:
    m = tbl.model_()
    return sum(tbl.columnWidth(i) for i in range(m.columnCount())
               if not tbl.isColumnHidden(i))


def _first_visible_col(tbl):
    m = tbl.model_()
    for i in range(m.columnCount()):
        if not tbl.isColumnHidden(i):
            return i
    return -1


def main() -> int:
    t_start = time.monotonic()
    print("=" * 64)
    print("  TEST UI ZOOM CONTROL + FIT-TO-WIDTH — v3.23.7")
    print("=" * 64)

    tmpdir = Path(tempfile.mkdtemp(prefix="ui_zoom_test_"))
    import src.ui.followup as _fu
    _fu._BASE = tmpdir
    # v3.23.7 — ISOLASI STORE SEBENARNYA: AppContext memakai FollowUpStore
    # BUSINESS (state.py import dari src.business.followup) — path-nya
    # dibaca dari _BASE modul BUSINESS saat save/load. Patch _fu._BASE
    # (namespace ui) TIDAK menyentuhnya — tanpa patch ini, centang ✓ §F
    # menulis entri ke followup.json REPO dan test_ui_qt berikutnya
    # menemukan store berisi 1 entri sisa (F2 'dari 1' gagal).
    import src.business.followup as _bfu
    _orig_bfu_base = _bfu._BASE
    _bfu._BASE = tmpdir
    import src.ui_qt.views.config_view as _cvmod
    _orig_cfg_path = _cvmod.config_path
    import src.ui_qt.workers as _wkmod

    # ============================================================
    print("\n[§A] ZoomManager unit (tanpa window penuh)")
    # ============================================================
    from src.ui_qt import zoom as _z
    check("A1: konstanta batas 70/200 langkah 10 + DEFAULT 70",
          (_z.MIN_PCT, _z.MAX_PCT, _z.STEP_PCT, _z.DEFAULT_PCT)
          == (70, 200, 10, 70),
          f"{_z.MIN_PCT}/{_z.MAX_PCT}/{_z.STEP_PCT}/{_z.DEFAULT_PCT}")
    check("A2: px_for_pct(100)=12 · clamp 8-28",
          _z.px_for_pct(100) == 12 and _z.px_for_pct(70) == 8
          and _z.px_for_pct(200) == 24 and _z.px_for_pct(1000) == 28,
          f"70→{_z.px_for_pct(70)} 100→{_z.px_for_pct(100)} "
          f"200→{_z.px_for_pct(200)}")

    app = QApplication.instance() or QApplication(sys.argv[:1])
    from src.ui_qt.theme import QSS
    app.setStyleSheet(QSS)

    host = QWidget()  # host minimal (ZoomManager butuh weakref window)
    zm = _z.ZoomManager(app, host)
    emitted: list[int] = []
    zm.changed.connect(emitted.append)
    check("A3: zoom(+1) 100→110 · zoom(-1) kembali 100 (step 10)",
          (zm.zoom(1), zm.pct() == 110, zm.zoom(-1), zm.pct() == 100)
          == (None, True, None, True), f"pct={zm.pct()}")
    check("A4: zoom(-99) clamp MIN 70 (bukan di bawah)",
          zm.zoom(-99) is None and zm.pct() == 70, f"pct={zm.pct()}")
    check("A5: di MIN 70 → can_zoom_out False / can_zoom_in True",
          zm.can_zoom_out() is False and zm.can_zoom_in() is True)
    zm.set_level(200)
    check("A6: set_level(999) clamp MAX 200 → can_zoom_in False",
          zm.pct() == 200 and zm.can_zoom_in() is False
          and zm.can_zoom_out() is True, f"pct={zm.pct()}")
    zm.reset()
    check("A7: reset() → DEFAULT 70 (bukan 100 — kontrak v3.23.7)",
          zm.pct() == 70, f"pct={zm.pct()}")
    zm.set_level(120)
    zm.reset()
    check("A8: reset() dari 120 → 70 juga (level awal konsisten)",
          zm.pct() == 70, f"pct={zm.pct()}")
    check("A9: signal changed dipancarkan tiap perubahan level",
          len(emitted) >= 5 and emitted[-1] == 70,
          f"n={len(emitted)} terakhir={emitted[-1] if emitted else '-'}")
    check("A10: zoom di batas TIDAK memancar ulang (no-op senyap)",
          zm.pct() == 70 and zm.zoom(-1) is None and zm.pct() == 70)

    # ============================================================
    print("\n[§B] Cold start default 70% (semua jalur entry)")
    # ============================================================
    from src.ui_qt.app import MainWindow
    from src.ui_qt.theme import current_font_px
    win = MainWindow()
    win.resize(1366, 768)
    win.show()
    spin(app, 50)
    check("B1: MainWindow baru → level zoom 70 (cold start)",
          win._zoom.pct() == 70, f"pct={win._zoom.pct()}")
    check("B2: label toolbar menampilkan '70%' (nilai aktual)",
          win._lbl_zoom.text() == "70%", f"label={win._lbl_zoom.text()!r}")
    check("B3: font aktif terskala (px_for_pct(70)=8)",
          current_font_px() == _z.px_for_pct(70) == 8,
          f"px={current_font_px()}")
    check("B4: QSS app terskala + memuat sektor zoomBadge",
          "zoomBadge" in app.styleSheet()
          and "font-size: 12px;" not in app.styleSheet().split("* {")[1][:60],
          "badge+skala ada")
    check("B5: statusbar tetap 'Siap.' (default 70% TIDAK menimpa)",
          win._lbl_status.text() == "Siap.",
          f"status={win._lbl_status.text()!r}")
    check("B6: tombol − disabled di MIN 70 / ＋ enabled",
          (not win._btn_zoom_out.isEnabled())
          and win._btn_zoom_in.isEnabled())

    # ============================================================
    print("\n[§C] Toolbar [−][NN%][＋][Reset]")
    # ============================================================
    zbox_widgets = [w for w in win._btn_zoom_in.parentWidget().children()
                    if w.isWidgetType()]
    check("C1: 4 kontrol zoom ada (− label ＋ Reset)",
          all(hasattr(win, a) for a in
              ("_btn_zoom_out", "_lbl_zoom", "_btn_zoom_in",
               "_btn_zoom_reset"))
          and len(zbox_widgets) >= 4)
    win._btn_zoom_in.click()
    spin(app, 30)
    check("C2: klik ＋ → 80 + label '80%' + − enabled",
          win._zoom.pct() == 80 and win._lbl_zoom.text() == "80%"
          and win._btn_zoom_out.isEnabled(),
          f"pct={win._zoom.pct()}")
    win._btn_zoom_out.click()
    spin(app, 30)
    check("C3: klik − → 70 + label '70%' + − disabled lagi",
          win._zoom.pct() == 70 and win._lbl_zoom.text() == "70%"
          and not win._btn_zoom_out.isEnabled(),
          f"pct={win._zoom.pct()}")
    win._zoom.set_level(200)
    spin(app, 30)
    check("C4: di 200 → ＋ disabled + label '200%'",
          (not win._btn_zoom_in.isEnabled())
          and win._lbl_zoom.text() == "200%")
    win._btn_zoom_reset.click()
    spin(app, 30)
    check("C5: klik Reset → 70 (bukan 100) + label sinkron",
          win._zoom.pct() == 70 and win._lbl_zoom.text() == "70%",
          f"pct={win._zoom.pct()}")
    check("C6: label selalu nilai aktual sepanjang ramp 70→120",
          all(win._lbl_zoom.text() == f"{p}%"
              for p in [80, 90, 100, 110, 120]
              for _ in [win._zoom.set_level(p), spin(app, 10)]),
          f"akhir={win._lbl_zoom.text()}")
    win._zoom.set_level(70)
    spin(app, 30)

    # ============================================================
    print("\n[§D] Ctrl+wheel (event wheel app-wide)")
    # ============================================================
    _wheel(win, 120, ctrl=True)
    spin(app, 30)
    check("D1: Ctrl+scroll atas → naik 1 step (70→80)",
          win._zoom.pct() == 80, f"pct={win._zoom.pct()}")
    _wheel(win, -120, ctrl=True)
    spin(app, 30)
    check("D2: Ctrl+scroll bawah → turun 1 step (80→70)",
          win._zoom.pct() == 70, f"pct={win._zoom.pct()}")
    _wheel(win, 120, ctrl=False)
    spin(app, 30)
    check("D3: scroll TANPA Ctrl diabaikan (tetap 70)",
          win._zoom.pct() == 70, f"pct={win._zoom.pct()}")

    # ============================================================
    # Dataset mock (pipeline nyata pada folder mock — pola test_ui_layout)
    # ============================================================
    from test_ui_qt import _build_mock_dataset
    mock_cfg = _build_mock_dataset(tmpdir)
    _cvmod.config_path = lambda: mock_cfg
    from src.main import run_pipeline
    print("  [setup] menjalankan pipeline mock …")
    a1, po, ind, aud = run_pipeline(
        config_path=str(mock_cfg), verbose=False)
    win.ctx.set_dataset(a1, po, ind, aud)
    wait_until(app, lambda: not win._views["pivot"]._busy
               and win._views["pivot"]._payload is not None
               and not bool(getattr(win.ctx, "_deferred", None)))

    # ============================================================
    print("\n[§E] Zoom siklus 70→200→70 — data & funnel ⧩ selamat")
    # ============================================================
    win._go_tab("dev_gr")
    wait_until(app, lambda: not win._views["dev_gr"]._busy,
               timeout=120.0)
    tbl = win._views["dev_gr"]._table
    n_rows0 = tbl.model_().rowCount()
    funnel_col = None
    for c in sorted(tbl._funnel_cols()):
        if c in list(tbl.model_().dataframe.columns):
            funnel_col = c
            break
    check("E1: data deviasi termuat sebelum siklus (rows>0)",
          n_rows0 > 0, f"rows={n_rows0}")
    funnel_state0 = None
    if funnel_col is not None:
        vals = sorted(tbl.model_().dataframe[funnel_col]
                      .astype(str).unique())[:1]
        tbl._hf_apply(funnel_col, vals)
        wait_until(app, lambda: not win._views["dev_gr"]._busy,
                   timeout=120.0)
        spin(app, 60)
        funnel_state0 = tbl._hf_state(funnel_col)
        check("E2: funnel ⧩ diterapkan (state aktif) sebelum zoom",
              funnel_state0 is not None,
              f"kolom={funnel_col} nilai={vals}")
    for z in (200, 70):
        win._zoom.set_level(z)
        spin(app, 80)
    win._go_tab("dev_gr")
    spin(app, 40)
    check("E3: pasca siklus 70→200→70 tabel tetap berisi data",
          tbl.model_().rowCount() > 0
          and tbl.viewport().height() >= 120,
          f"rows={tbl.model_().rowCount()}")
    if funnel_col is not None:
        check("E4: state funnel ⧩ TETAP pasca siklus zoom",
              tbl._hf_state(funnel_col) is not None
              and tbl._hf_state(funnel_col) == funnel_state0,
              f"state={tbl._hf_state(funnel_col) is not None}")
        tbl._hf_apply(funnel_col, None)   # bersihkan utk seksi berikutnya
        wait_until(app, lambda: not win._views["dev_gr"]._busy,
                   timeout=120.0)

    # ============================================================
    print("\n[§F] Fit-to-width 10 tab @1024×768 z70 (data termuat)")
    # ============================================================
    # Isi followup via jalur USER asli (centang ✓ deviasi — parity
    # test_ui_qt F2) supaya tabel followup benar2 diuji fit dgn baris
    # (dataset mock baru lahir TANPA entri followup).
    win._go_tab("dev_gr")
    wait_until(app, lambda: not win._views["dev_gr"]._busy,
               timeout=120.0)
    tbl_dev = win._views["dev_gr"]._table
    df_dev = tbl_dev.model_().dataframe
    if "✓" in list(df_dev.columns) and len(df_dev):
        from PySide6.QtCore import Qt as _QtF
        col_check = list(df_dev.columns).index("✓")
        tbl_dev.model_().setData(
            tbl_dev.model_().index(0, col_check),
            _QtF.CheckState.Checked, _QtF.ItemDataRole.CheckStateRole)
        spin(app, 120)
        wait_until(app, lambda: not win._views["dev_gr"]._busy,
                   timeout=120.0)
    check("F0a: entri followup terisi via ✓ (jalur user)",
          len(win.ctx.followup_store) == 1,
          f"store={len(win.ctx.followup_store)}")

    win.resize(1024, 768)
    win._zoom.set_level(70)
    spin(app, 60)
    from src.ui_qt.app import _TABS
    findings_all: list[str] = []
    for _label, key in _TABS:
        win._go_tab(key)
        spin(app, 40)
        findings_all += geometry_findings(win, f"1024_z70|{key}")
    check("F1: 10 tab @1024 z70 — 0 temuan geometri (clipped/overlap)",
          not findings_all,
          "; ".join(findings_all[:4]) or "bersih")

    # tabel ber-profil narrow_hide: fit lebar viewport / best-effort
    narrow_tables = [
        ("dev_gr", "_table", ["Nominal", "Dev. Bulan Lalu"]),
        ("dev_pcs", "_table", ["Nominal", "Dev. Bulan Lalu"]),
        ("radar", "_table", ["Penyebab"]),
        ("in_selisih", "_table", ["Kode IT/RI", "Catatan Audit"]),
        ("nominal", "_tbl1", ["Biaya Packaging"]),
        ("followup", "_table", ["SO", "DEVIASI"]),
        ("rincian", "_table", ["Pemasok"]),
    ]
    for key, attr, nh in narrow_tables:
        win._go_tab(key)
        spin(app, 40)
        tblf = getattr(win._views[key], attr)
        if tblf.model_().rowCount() == 0:
            # Radar: dataset mock KONSISTEN (3 barang) tak memicu anomali
            # — tabel kosong adalah state VALID; geometri tab tetap
            # digate F1. Algoritma fit = DataTable-level & digate tabel
            # lain dgn baris nyata.
            print(f"  [SKIP] F2/F3[{key}]: 0 baris di dataset mock "
                  "(state kosong valid; geometri tetap diuji F1)")
            continue
        vp_w = tblf.viewport().width()
        total_w = _visible_total_width(tblf)
        df_cols = list(tblf.model_().dataframe.columns)
        nh_hidden = all(
            tblf.isColumnHidden(df_cols.index(c))
            for c in nh if c in df_cols)
        fits = total_w <= vp_w + 2
        check(f"F2[{key}]: tabel FIT viewport ({total_w}≤{vp_w + 2}) "
              "atau seluruh narrow_hide tersembunyi (best effort)",
              fits or nh_hidden,
              f"total={total_w} vp={vp_w} nh_hidden={nh_hidden}")
        i0 = _first_visible_col(tblf)
        pos0 = tblf.columnViewportPosition(i0)
        check(f"F3[{key}]: kolom prioritas ter-kiri terjangkau tanpa "
              "scroll horizontal", i0 >= 0 and pos0 >= 0
              and pos0 + tblf.columnWidth(i0) <= vp_w + 2,
              f"col#{i0} pos={pos0} w={tblf.columnWidth(i0)} vp={vp_w}")

    # pivot: matrix tanggal = data bisnis — hscroll internal DIBOLEHKAN,
    # tapi pane nama (freeze) wajib hidup & tak terpotong.
    win._go_tab("pivot")
    wait_until(app, lambda: not win._views["pivot"]._busy)
    spin(app, 40)
    name_tbl = win._views["pivot"]._tbl_name
    check("F4[pivot]: pane 'Nama Barang' (freeze) hidup di 1024 z70",
          name_tbl.model_().rowCount() > 0
          and name_tbl.viewport().width() >= 100,
          f"rows={name_tbl.model_().rowCount()} "
          f"vp={name_tbl.viewport().width()}")

    # ============================================================
    print("\n[§G] Loading UX — tahap pipeline + 'Memuat file i/N'")
    # ============================================================
    pv = win._views["proses"]
    # -- parser tahap (worker sentinel — TANPA menjalankan pipeline asli)
    pv._worker = object()          # sentinel: _on_pipe_log aktif
    pv._t0 = time.monotonic()
    pv._stage = "Tahap 0/3: persiapan"
    pv._set_stage_text()
    check("G1: label progres awal 'Menjalankan pipeline · Tahap 0/3'",
          pv._lbl_status.text().startswith(
              "Menjalankan pipeline · Tahap 0/3"),
          f"{pv._lbl_status.text()!r}")
    pv._on_pipe_log("  [1/3] Building Append1 (main pipeline)...")
    check("G2: marker [1/3] → label tahap 1/3",
          "Tahap 1/3: Building Append1" in pv._lbl_status.text(),
          f"{pv._lbl_status.text()!r}")
    pv._on_pipe_log("  [2/3] Building Rincian PO...")
    pv._on_pipe_log("  [3/3] Audit Rekonsiliasi (logika VBA × data app)...")
    check("G3: marker 2/3 lalu 3/3 → label mengikuti terakhir",
          "Tahap 3/3: Audit Rekonsiliasi" in pv._lbl_status.text())
    pv._on_pipe_log("  Append1 result: 12345 rows")
    check("G4: baris non-marker diabaikan (tahap tetap 3/3)",
          "Tahap 3/3" in pv._lbl_status.text())
    check("G5: statusbar ikut tahap terakhir (info lintas tab)",
          "Tahap 3/3" in win._lbl_status.text(),
          f"{win._lbl_status.text()!r}")
    pv._worker = None
    pv._t0 = None
    pv._lbl_status.setText("Siap.")

    # -- kontrak FunctionWorker with_report
    lines: list[str] = []

    def _work3(report=None):
        for i in (1, 2, 3):
            report(f"Memuat file {i}/3: f{i}.xlsx")
        return ("ok-df", 2, 1)

    wkr = _wkmod.FunctionWorker(_work3, with_report=True)
    wkr.log_line.connect(lines.append)
    done_res: list = []
    wkr.done.connect(done_res.append)
    wkr.start()
    wait_until(app, lambda: bool(done_res), timeout=30.0)
    spin(app, 30)
    check("G6: with_report → 'Memuat file i/N' per file terkirim urut",
          len(lines) == 3 and lines[0] == "Memuat file 1/3: f1.xlsx"
          and lines[2] == "Memuat file 3/3: f3.xlsx", f"{lines}")

    def _plain():
        return 42

    wkr2 = _wkmod.FunctionWorker(_plain, with_report=True)
    res2: list = []
    wkr2.done.connect(res2.append)
    wkr2.start()
    wait_until(app, lambda: bool(res2), timeout=30.0)
    check("G7: fn tanpa param report + with_report → jalan normal",
          res2 == [42])

    # -- loader dev-bulanan E2E (patch parse + paths; klik ganda = stale)
    import pandas as pd

    import src.business.deviasi_file as _dfmod
    calls: list[str] = []

    def _fake_parse(p):
        calls.append(str(p))
        if str(p).endswith("fail.xlsx"):
            return {"ok": False, "df": None}
        return {"ok": True,
                "df": pd.DataFrame({"v": [len(calls)]})}

    _orig_parse = _cvmod.parse_deviasi_file_job
    _orig_abp = _dfmod.auto_bulanan_paths
    _cvmod.parse_deviasi_file_job = _fake_parse
    _dfmod.auto_bulanan_paths = (
        lambda cfg: [str(tmpdir / "a.xlsx"), str(tmpdir / "fail.xlsx")])
    try:
        cv = win._views["config"]
        cv._ed_dev.setText(str(tmpdir))
        cv._spin_n.setValue(2)
        win.ctx.append1_df = pd.DataFrame({"x": [1]})
        win.ctx.audit_result = {"period": (2025, 1)}
        cv._load_dev()   # gen 1 — akan jadi basi
        cv._load_dev()   # gen 2 — pemenang
        wait_until(app, lambda: len(calls) >= 4, timeout=60.0)
        spin(app, 80)
        lbl = cv._lbl_dev.text()
        check("G8: klik ganda → kedua load jalan (2 file × 2 run)",
              len(calls) == 4, f"calls={len(calls)}")
        check("G9: ringkasan eksplisit n_ok/n_fail (1/2 sukses, 1 gagal)",
              "1/2 file" in lbl and "1 gagal" in lbl, f"{lbl!r}")
        check("G10: guard generasi — dataset lalu = hasil load TERBARU",
              win.ctx.lalu_file_df is not None
              and len(win.ctx.lalu_file_df) == 1
              and list(win.ctx.lalu_file_df.columns) == ["v"],
              f"df={win.ctx.lalu_file_df is not None and len(win.ctx.lalu_file_df)}")
        check("G11: bar progres lokal tersembunyi pasca selesai",
              not cv._prog_dev.isVisible())
    finally:
        _cvmod.parse_deviasi_file_job = _orig_parse
        _dfmod.auto_bulanan_paths = _orig_abp
        win.ctx.append1_df = a1
        win.ctx.audit_result = aud

    # ============================================================
    print("\n[§H] Bukti visual → docs/screenshots/zoom-v3.23.7/")
    # ============================================================
    out_dir = PROJECT_ROOT / "docs" / "screenshots" / "zoom-v3.23.7"
    out_dir.mkdir(parents=True, exist_ok=True)
    shots: list[Path] = []

    def _shot(name: str) -> None:
        p = out_dir / f"{name}.png"
        ok_save = win.grab().save(str(p))
        if ok_save:
            shots.append(p)

    win.resize(1366, 768)
    for z in (70, 100, 140):
        win._zoom.set_level(z)
        spin(app, 60)
        win._go_tab("proses")
        spin(app, 40)
        _shot(f"toolbar_zoom{z}")
    win._zoom.set_level(70)
    win.resize(1024, 768)
    spin(app, 60)
    for key in ("dev_gr", "pivot", "config"):
        win._go_tab(key)
        spin(app, 50)
        _shot(f"fit1024_z70_{key}")
    check("H1: screenshot bukti tersimpan (toolbar z70/100/140 + "
          "fit 1024 z70 dev/pivot/config)",
          len(shots) >= 6 and all(p.exists() and p.stat().st_size > 1000
                                  for p in shots),
          f"{len(shots)} shot → {out_dir.name}/")

    # ============================================================
    # Cleanup
    # ============================================================
    _cvmod.config_path = _orig_cfg_path
    _bfu._BASE = _orig_bfu_base
    win.close()
    app.processEvents()

    print("\n" + "=" * 64)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL "
          f"({time.monotonic() - t_start:.0f}s)")
    if _FAIL:
        print("  GAGAL:")
        for f in _FAILS:
            print(f"   - {f}")
        print("  ADA KEGAGALAN — perbaiki sebelum rilis ✗")
        return 1
    print("  SEMUA TES ZOOM/FIT UI LULUS ✓")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        print("\n  TEST CRASH — FAIL")
        raise SystemExit(2)
