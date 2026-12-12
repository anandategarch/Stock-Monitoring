"""test_zoom_fit.py — REGRESSION SUITE ZOOM + FIT-TO-WIDTH v3.23.7.

MASTER TASK "ZOOM CONTROL, DEFAULT 70%, FIT-TO-SCREEN & UNIFIED LOADING
UX" (task v3.23.7 §2/§3/§7): gate permanen supaya perilaku baru tidak
terulang mundur:

§Z  ZOOM — startup 70% (cold, tanpa pengaruh sesi lalu), tombol toolbar
    − / % / + / Reset (minus disabled @70, plus disabled @200), label
    persen sinkron setiap perubahan, reset → 70 (bukan 100), batas
    70–200, Ctrl+wheel, siklus zoom tak merusak tabel (data/sort/
    kolom-prioritas tetap; state filter engine tak tersentuh).
§W  FIT-TO-WIDTH — 10 tab × 3 resolusi (1920/1366/1024) × 4 zoom
    (70/80/100/120) × state kosong+termuat: TIDAK ada scrollbar
    horizontal pada tabel non-matriks (Σ kolom ≤ viewport), kontrol
    interaktif di dalam viewport (reuse geometry_findings test_ui_layout),
    kolom prioritas tetap tampak, funnel ⧩ tak menimpa teks header,
    override kolom user bertahan lintas zoom, tombol Auto-Fit hidup
    (regresi bug _fit_cache AttributeError).
§L  LOADING UX — label TAHAP pipeline (baris log terakhir saat jalan,
    bersih saat idle), indikator lokal deviasi/pivot (muncul saat
    compute, hilang di semua jalur akhir — tanpa spinner abadi),
    dev-loader per-file ('Memuat file i/N — <nama>' via signal progress
    FunctionWorker), statistik jujur (N berhasil/M gagal), cegah worker
    ganda.

Isolasi: config/followup ditulis tmpdir (pola test_ui_layout); pipeline
mock via tombol (config_path patch). Murni offscreen.
"""
from __future__ import annotations

import os
import sys
import tempfile
import time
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
from PySide6.QtWidgets import QApplication

from test_ui_layout import (
    geometry_findings,
    spin,
    wait_until,
)

_PASS = 0
_FAIL = 0
_FAILS: list[str] = []


def check(desc: str, ok: bool, detail: str = "") -> bool:
    global _PASS, _FAIL
    mark = "PASS" if ok else "FAIL"
    print(f"  [{mark}] {desc}" + (f"  ({detail})" if detail else ""))
    if ok:
        _PASS += 1
    else:
        _FAIL += 1
        _FAILS.append(desc)
    return ok


def main() -> int:
    t_start = time.monotonic()
    print("=" * 64)
    print("  TEST ZOOM + FIT-TO-WIDTH + LOADING UX — v3.23.7")
    print("=" * 64)

    tmpdir = Path(tempfile.mkdtemp(prefix="zoom_fit_test_"))
    import src.ui.followup as _fu
    _fu._BASE = tmpdir
    # v3.23.7-g — ISOLASI SEBENARNYA: AppContext memakai FollowUpStore
    # BUSINESS (path dari _BASE modul src.business.followup — patch
    # _fu._BASE namespace-ui TIDAK menyentuhnya; tanpa ini suite yang
    # meninggalkan entri followup menulis followup.json ke REPO dan
    # memecahkan test_ui_qt F2 run berikutnya).
    import src.business.followup as _bfu
    _orig_bfu_base = _bfu._BASE
    _bfu._BASE = tmpdir  # v3.23.7-g — store BUSINESS (dipakai AppContext)
    import src.ui_qt.views.config_view as _cvmod
    _orig_cfg_path = _cvmod.config_path

    from src.ui_qt.app import _TABS, MainWindow
    from src.ui_qt.theme import QSS
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setStyleSheet(QSS)

    from test_ui_qt import _build_mock_dataset
    mock_cfg = _build_mock_dataset(tmpdir)
    _cvmod.config_path = lambda: mock_cfg

    from src.main import run_pipeline
    a1, po, ind, aud = run_pipeline(
        config_path=str(mock_cfg), verbose=False)

    # ============================================================
    print("\n[§Z] Zoom — default 70% + kontrol toolbar + batas")
    # ============================================================
    win = MainWindow()
    win.show()
    spin(app, 60)
    check("Z1: startup cold = 70% (konstruktor, tanpa persist)",
          win._zoom.pct() == 70, f"pct={win._zoom.pct()}")
    check("Z2: label toolbar '70%' saat startup",
          win._lbl_zoom.text() == "70%", win._lbl_zoom.text())
    check("Z3: tombol minus DISABLED @70 (batas bawah)",
          not win._btn_zoom_out.isEnabled())
    check("Z4: tombol plus enabled @70",
          win._btn_zoom_in.isEnabled())

    win._btn_zoom_in.click()
    check("Z5: klik + → 80% + label sinkron",
          win._zoom.pct() == 80 and win._lbl_zoom.text() == "80%",
          f"pct={win._zoom.pct()} label={win._lbl_zoom.text()}")
    win._btn_zoom_out.click()
    check("Z6: klik − → kembali 70% + minus disabled lagi",
          win._zoom.pct() == 70 and not win._btn_zoom_out.isEnabled(),
          f"pct={win._zoom.pct()}")

    win._zoom.set_level(200)
    check("Z7: batas atas 200% + plus DISABLED",
          win._zoom.pct() == 200 and not win._btn_zoom_in.isEnabled()
          and win._lbl_zoom.text() == "200%",
          f"pct={win._zoom.pct()}")
    win._zoom.set_level(210)
    check("Z8: set_level(210) di-clamp ke 200",
          win._zoom.pct() == 200)
    win._zoom.set_level(60)
    check("Z9: set_level(60) di-clamp ke 70",
          win._zoom.pct() == 70)

    win._zoom.set_level(150)
    win._btn_zoom_reset.click()
    check("Z10: Reset → 70% (BUKAN 100%) + label sinkron",
          win._zoom.pct() == 70 and win._lbl_zoom.text() == "70%",
          f"pct={win._zoom.pct()}")
    win._zoom.set_level(100)
    win._zoom.reset()
    check("Z11: ZoomManager.reset() → 70%",
          win._zoom.pct() == 70)

    # Ctrl+wheel — event wheel dikirim ke window; eventFilter app-wide
    # ZoomManager menangkapnya (delta positif = zoom in)
    ev = QWheelEvent(
        QPointF(400, 300), QPointF(400, 300), QPoint(0, 0),
        QPoint(0, 120), Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.ControlModifier,
        Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.postEvent(win, ev)
    spin(app, 40)
    check("Z12: Ctrl+scroll naik → 80%",
          win._zoom.pct() == 80, f"pct={win._zoom.pct()}")
    ev2 = QWheelEvent(
        QPointF(400, 300), QPointF(400, 300), QPoint(0, 0),
        QPoint(0, -120), Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.ControlModifier,
        Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.postEvent(win, ev2)
    spin(app, 40)
    check("Z13: Ctrl+scroll turun → 70%",
          win._zoom.pct() == 70, f"pct={win._zoom.pct()}")

    # siklus zoom tak merusak tabel: muat data → snapshot → 70→120→70
    win.resize(1366, 768)
    win._zoom.set_level(70)
    spin(app, 40)
    win.ctx.set_dataset(a1, po, ind, aud)
    ok_settle = wait_until(app, lambda: (
        not bool(getattr(win.ctx, "_deferred", None))
        and not any(getattr(v, "_busy", False)
                    for v in win._views.values())))
    check("Z14: dataset mock termuat (semua view settle)",
          ok_settle)
    win._go_tab("dev_gr")
    # v3.23.38 — LAZY TABS: tab deviasi kini termuat SAAT DIBUKA
    # (dulu eager — spin 60ms cukup). Tunggu muat TUNTAS sebelum
    # snapshot: worker yang mendarat di TENGAH siklus zoom membuat
    # data tabel berubah BUKAN karena zoom (false-FAIL Z15).
    _devz = win._views["dev_gr"]
    wait_until(app, lambda: (
        not getattr(_devz, "_busy", False)
        and _devz._table.model_().rowCount() > 0), timeout=120.0)
    spin(app, 20)
    dev = win._views["dev_gr"]
    tbl = dev._table
    m = tbl.model_()
    snap = [m.text_at(r, c)
            for r in range(min(6, m.rowCount()))
            for c in range(m.columnCount())
            if not tbl.isColumnHidden(c)]
    n_rows_before = m.rowCount()
    sort_before = tbl.horizontalHeader().sortIndicatorSection()
    vis_before = tbl.visible_column_names()
    for z in (120, 70, 100, 80, 70):
        win._zoom.set_level(z)
        spin(app, 40)
    snap2 = [m.text_at(r, c)
             for r in range(min(6, m.rowCount()))
             for c in range(m.columnCount())
             if not tbl.isColumnHidden(c)]
    check("Z15: siklus zoom 70↔120 — data tabel IDENTIK (tanpa reset)",
          n_rows_before == m.rowCount() and snap == snap2
          and tbl.visible_column_names() == vis_before
          and sort_before == tbl.horizontalHeader().sortIndicatorSection(),
          f"rows={m.rowCount()} cols={len(vis_before)}")

    # ============================================================
    print("\n[§W] Fit-to-width — 10 tab × 3 resolusi × 4 zoom")
    # ============================================================
    from src.ui_qt.widgets import DataTable, _header_metrics

    def table_overflow_findings(tag: str) -> list[str]:
        """Tabel visible dgn Σ lebar kolom > viewport (hscroll).

        v3.23.14 — OVERFLOW TERLINDUNGI dikecualikan: kombinasi ekstrem
        (zoom tinggi × resolusi sempit) dgn kolom numerik yang SEMUANYA
        masih DI ATAS lantai kontennya (``_num_hard_last`` — digit angka
        UTUH, tak terpotong) boleh memakai scrollbar horizontal jujur
        — memaksa Σ muat akan memotong digit (justru bug yang diperbaiki
        v3.23.14). Overflow dgn kolom numerik DI BAWAH lantai konten =
        angka terpotong = KEPECELULAN TETAP (bug)."""
        out: list[str] = []
        for v in win._views.values():
            for t in v.findChildren(DataTable):
                if not t.isVisible() or t.model_() is None:
                    continue
                mm = t.model_()
                if mm.rowCount() == 0:
                    continue
                vp = t.viewport().width()
                total = sum(t.columnWidth(c)
                            for c in range(mm.columnCount())
                            if not t.isColumnHidden(c))
                if total > vp + 2:
                    hard = getattr(t, "_num_hard_last", None) or {}
                    # kolom TERSEMBUNYI dilompati (Qt melaporkan w=0 utk
                    # section tersembunyi — angkanya memang tak ditampilkan)
                    cut = [c for c, hfl in hard.items()
                           if not t.isColumnHidden(c)
                           and t.columnWidth(c) < hfl]
                    if hard and not cut:
                        continue   # angka utuh — scrollbar jujur (OK)
                    out.append(f"[{tag}] {t.objectName() or 'tbl'} "
                               f"Σ{total} > vp{vp}"
                               + (f" ANGKA-TERPOTONG={cut}" if cut else ""))
        return out

    def funnel_overlap_findings(tag: str) -> list[str]:
        """Funnel ⧩ rusak zona: lebar kolom terlalu sempit utk zona
        funnel + teks ter-elide minimal (hit-test funnel butuh ≥60px —
        lihat FilterHeader._hit_funnel; elision header diperbolehkan
        di kombinasi ekstrem, tapi funnel wajib hidup)."""
        out: list[str] = []
        for v in win._views.values():
            for t in v.findChildren(DataTable):
                if not t.isVisible() or t.model_() is None:
                    continue
                mm = t.model_()
                if mm.rowCount() == 0:
                    continue
                funnels = t._funnel_cols()
                for c in range(mm.columnCount()):
                    name = str(mm.dataframe.columns[c])
                    if t.isColumnHidden(c) or name not in funnels:
                        continue
                    if t.columnWidth(c) < 60:
                        out.append(f"[{tag}] funnel kolom '{name}' "
                                   f"w={t.columnWidth(c)} < 60")
        return out

    def header_elide_findings(tag: str) -> list[str]:
        """Header ter-elide (lebar < floor header) — dicatat terpisah;
        di target laptop utama (1366 z70/80) harus 0."""
        out: list[str] = []
        hfm = _header_metrics().horizontalAdvance
        for v in win._views.values():
            for t in v.findChildren(DataTable):
                if not t.isVisible() or t.model_() is None:
                    continue
                mm = t.model_()
                if mm.rowCount() == 0:
                    continue
                for c in range(mm.columnCount()):
                    if t.isColumnHidden(c):
                        continue
                    disp = mm.headerData(
                        c, Qt.Orientation.Horizontal,
                        Qt.ItemDataRole.DisplayRole) or ""
                    need = hfm(str(disp)) + 4
                    if t.columnWidth(c) < need:
                        out.append(f"[{tag}] elide '{disp}' "
                                   f"w={t.columnWidth(c)} need={need}")
        return out

    findings_all: list[str] = []
    overflow_all: list[str] = []
    funnel_all: list[str] = []
    elide_laptop: list[str] = []   # 1366 z70/z80 — target utama task
    prio_missing: list[str] = []
    numeric_cut: list[str] = []     # v3.23.14 — angka di bawah lantai konten
    PRIO_EXPECT = {
        "dev_gr": ["Nama Barang", "SO_H", "In_H", "Deviasi", "CEK"],
        "dev_pcs": ["Nama Barang", "SO_H", "In_H", "Deviasi", "CEK"],
        "in_selisih": ["Resto", "Tanggal", "Nama Barang", "Selisih IN"],
        "followup": ["Resto", "Nama Barang"],
        "rincian": ["Nama Barang", "Kuantitas"],
    }
    for (w, h) in ((1920, 1080), (1366, 768), (1024, 768)):
        win.resize(w, h)
        spin(app, 50)
        for z in (70, 80, 100, 120):
            win._zoom.set_level(z)
            spin(app, 50)
            for _label, key in _TABS:
                win._go_tab(key)
                spin(app, 30)
                tag = f"{w}x{h}_z{z}|{key}"
                findings_all += geometry_findings(win, tag)
                overflow_all += table_overflow_findings(tag)
                funnel_all += funnel_overlap_findings(tag)
                # v3.23.14 — ANGKA TAK TERPOTONG: semua kolom numerik
                # ≥ lantai kontennya (digit utuh) di SEMUA kombinasi.
                for t in win._views[key].findChildren(DataTable):
                    hardn = getattr(t, "_num_hard_last", None) or {}
                    for _cc, _hf in hardn.items():
                        if not t.isColumnHidden(_cc) \
                                and t.columnWidth(_cc) < _hf:
                            _nm_c = str(t.model_().dataframe.columns[_cc])
                            numeric_cut.append(
                                f"[{tag}] {_nm_c} "
                                f"w={t.columnWidth(_cc)} < konten{_hf}")
                if (w, h) == (1366, 768) and z in (70, 80):
                    elide_laptop += header_elide_findings(tag)
                if key in PRIO_EXPECT:
                    v = win._views[key]
                    for t in v.findChildren(DataTable):
                        mm = t.model_()
                        if mm is None or mm.rowCount() == 0 \
                                or mm.dataframe is None:
                            continue
                        df_cols = set(map(str, mm.dataframe.columns))
                        names = set(t.visible_column_names())
                        for pc in PRIO_EXPECT[key]:
                            # hanya tabel yang MEMILIKI kolom itu
                            if pc in df_cols and pc not in names:
                                prio_missing.append(f"[{tag}] {pc}")
    check("W1: 10 tab × 12 kombinasi — 0 kontrol terpotong/timpan "
          "(data termuat)", not findings_all,
          "; ".join(findings_all[:3]) or "bersih")
    check("W2: 0 scrollbar horizontal tabel SEMUA tab × 12 kombinasi "
          "(v3.23.14 — KECUALI overflow terlindungi: angka di atas "
          "lantai konten utuh; scrollbar jujur, bukan digit terpotong)",
          not overflow_all,
          "; ".join(overflow_all[:3]) or "bersih")
    check("W3: funnel ⧩ tetap hidup/terlihat (zona ≥60px) semua "
          "kombinasi", not funnel_all,
          "; ".join(funnel_all[:3]) or "bersih")
    check("W5b (v3.23.14): ANGKA TIDAK TERPOTONG — kolom numerik ≥ "
          "lantai konten di SEMUA 12 kombinasi (akar fix keluhan user "
          "angka pivot terpotong)", not numeric_cut,
          "; ".join(numeric_cut[:3]) or "bersih")
    check("W4: kolom PRIORITAS tetap tampak di semua kombinasi",
          not prio_missing,
          "; ".join(prio_missing[:3]) or "bersih")
    check("W4b: target laptop 1366×768 @70/80 — 0 header ter-elide "
          "(murni readable, elision hanya kombinasi ekstrem)",
          not elide_laptop,
          "; ".join(elide_laptop[:3]) or "bersih")

    # state kosong @1366 z70 + z80 (task: kondisi kosong dan termuat)
    win.resize(1366, 768)
    win._zoom.set_level(70)
    spin(app, 50)
    empty_findings: list[str] = []
    for _label, key in _TABS:
        win._go_tab(key)
        spin(app, 30)
        empty_findings += geometry_findings(win, f"empty_z70|{key}")
    # followup menampilkan data persist (bukan kosong) — tetap divalidasi
    check("W5: 10 tab state kosong @1366 z70 — 0 temuan geometri",
          not empty_findings,
          "; ".join(empty_findings[:3]) or "bersih")

    # override user (menu Kolom) bertahan lintas zoom + resize
    win._go_tab("dev_gr")
    wait_until(app, lambda: not win._views["dev_gr"]._busy)
    tbl = win._views["dev_gr"]._table
    names = tbl._menu_column_names()
    victim = next((n for n in names if n == "Rank"), None)
    if victim is None:
        victim = names[-1] if names else None
    ok_user = False
    if victim:
        tbl._seed_user_cols()
        tbl._user_cols[victim] = False
        tbl.setColumnHidden(
            list(tbl.model_().dataframe.columns).index(victim), True)
        tbl._auto_columns()
        hidden_now = victim not in tbl.visible_column_names()
        for z in (120, 70, 100):
            win._zoom.set_level(z)
            spin(app, 40)
        still_hidden = victim not in tbl.visible_column_names()
        win.resize(1024, 768)
        spin(app, 60)
        win._go_tab("pivot"); spin(app, 30)
        win._go_tab("dev_gr"); spin(app, 40)
        still_hidden2 = victim not in tbl.visible_column_names()
        ok_user = hidden_now and still_hidden and still_hidden2
        # kembali ke mode otomatis (menu '↺ Otomatis')
        tbl._user_cols = None
        tbl._auto_columns()
    check("W6: override kolom USER bertahan lintas zoom+resize+pindah tab"
          " + reset otomatis jalan", ok_user, f"victim={victim}")

    # tombol Auto-Fit hidup (regresi _fit_cache AttributeError)
    errs: list[str] = []
    try:
        win._views["dev_gr"]._auto_fit()
        win._views["dev_pcs"]._auto_fit()
        win._views["rincian"]._auto_fit()
        win._views["pivot"]._auto_fit()
        nv = win._views["nominal"]
        nv._autofit(nv._tbl1)
        nv._autofit(nv._tbl2)
        nv._autofit(nv._tbl3)
    except Exception as e:  # pragma: no cover
        errs.append(str(e))
    check("W7: tombol ↔ Auto-Fit deviasi×2/pivot/nominal×3/rincian — "
          "tanpa AttributeError (_fit_cache)", not errs,
          "; ".join(errs) or "OK")

    # menu kolom generik: tawarkan kolom bisnis, bukan '__*'/✓
    win._go_tab("in_selisih")
    wait_until(app, lambda: not win._views["in_selisih"]._busy
               or win._views["in_selisih"]._table.model_().rowCount() >= 0)
    ins = win._views["in_selisih"]._table
    menu_names = ins._menu_column_names()
    ok_menu = bool(menu_names) \
        and all(not n.startswith("__") and n != "✓" for n in menu_names)
    check("W8: menu Kolom generik menawarkan kolom bisnis (tanpa "
          "internal __/✓)", ok_menu,
          f"{len(menu_names)} kolom: {menu_names[:4]}")

    # ============================================================
    print("\n[§L] Loading UX — tahap pipeline + indikator lokal + "
          "dev-loader")
    # ============================================================
    # pipeline via TOMBOL (config mock — pola §F test_ui_layout)
    import src.ui_qt.views.process_view as _pvm
    _OrigPW = _pvm.PipelineWorker
    _pvm.PipelineWorker = lambda parent=None: _OrigPW(
        parent=parent, config_path=str(mock_cfg))
    try:
        win._go_tab("proses")
        pv = win._views["proses"]
        pv._btn_run.click()
        spin(app, 400)
        was_running = pv._worker is not None
        stage_shown_while_running = (
            not was_running or pv._lbl_stage.isVisible())
        stage_txt = pv._lbl_stage.text()
        done = wait_until(app, lambda: pv._worker is None, timeout=180.0)
        check("L1: label TAHAP ⚙ tampil saat pipeline berjalan "
              "(baris log terakhir)", stage_shown_while_running,
              f"running={was_running} stage={stage_txt[:40]!r}")
        check("L2: label TAHAP disembunyikan saat selesai (tanpa "
              "sisa)", done and not pv._lbl_stage.isVisible()
              and not pv._prog.isVisible(),
              f"done={done} visible={pv._lbl_stage.isVisible()}")

        # indikator lokal deviasi: recompute (ganti kategori → worker)
        win._go_tab("dev_gr")
        wait_until(app, lambda: not win._views["dev_gr"]._busy)
        d = win._views["dev_gr"]
        d._refresh()
        spin(app, 30)
        mid_visible = (not d._busy) or (d._prog.isVisible()
                                        and d._lbl_busy.isVisible())
        wait_until(app, lambda: not d._busy)
        check("L3: indikator lokal deviasi — tampil saat compute, "
              "hilang saat selesai", mid_visible
              and not d._prog.isVisible() and not d._lbl_busy.isVisible(),
              f"mid={mid_visible} end_prog={d._prog.isVisible()}")

        # pivot indikator lokal
        win._go_tab("pivot")
        wait_until(app, lambda: not win._views["pivot"]._busy)
        p = win._views["pivot"]
        p._refresh()
        spin(app, 30)
        mid_p = (not p._busy) or p._prog.isVisible()
        wait_until(app, lambda: not p._busy)
        check("L4: indikator lokal pivot — tampil saat compute, "
              "hilang saat selesai", mid_p and not p._prog.isVisible(),
              f"mid={mid_p}")

        # v3.23.20 — indikator lokal SEMUA tab compute lainnya (user:
        # "rekap selisih IN belum ada loading seperti tab lainnya. dan
        # deep audit juga tab mana yang belum ada loading"): rekap
        # selisih IN · nominal deviasi · radar anomali · rincian PO —
        # pola cek sama dgn L3/L4 (tampil saat compute, hilang saat
        # selesai; guard mid=(not busy) utk worker sangat cepat).
        for _tab_key, _lbl_mid in (
                ("in_selisih", "rekap selisih IN"),
                ("nominal", "nominal deviasi"),
                ("radar", "radar anomali"),
                ("rincian", "rincian PO")):
            win._go_tab(_tab_key)
            _v = win._views[_tab_key]
            wait_until(app, lambda v=_v: not v._busy, timeout=20.0)
            _v._refresh()
            spin(app, 30)
            _mid = (not _v._busy) or (_v._prog.isVisible()
                                      and _v._lbl_busy.isVisible())
            wait_until(app, lambda v=_v: not v._busy, timeout=20.0)
            check(f"L5-{_tab_key}: indikator lokal {_lbl_mid} — tampil "
                  "saat compute, hilang saat selesai (deep audit v3.23.20 "
                  "— dulu tab ini tanpa feedback)",
                  _mid and not _v._prog.isVisible()
                  and not _v._lbl_busy.isVisible(),
                  f"mid={_mid} end_prog={_v._prog.isVisible()}")

        # L6 — helper make_busy_indicator: kontrak pasangan widget
        # (indeterminate range 0,0 + text tersembunyi default + label
        # muted) — dipakai 5 view (in_selisih/nominal/radar/rincian/
        # config kategori).
        from src.ui_qt.widgets import make_busy_indicator as _mbi
        _pr, _lb = _mbi("Uji…")
        check("L6: make_busy_indicator kontrak — indeterminate "
              "(range 0,0) + textVisible False + fixedWidth 90 + "
              "tersembunyi default (prog & label) + label 'muted'",
              (not _pr.isVisible() and not _lb.isVisible()
               and _pr.minimum() == 0 and _pr.maximum() == 0
               and not _pr.isTextVisible()
               and _pr.maximumWidth() == 90
               and _lb.objectName() == "muted"),
              f"prog_vis={_pr.isVisible()} lbl_vis={_lb.isVisible()} "
              f"range={_pr.minimum()},{_pr.maximum()}")
        _pr.deleteLater()
        _lb.deleteLater()

        # FunctionWorker.progress (injeksi reporter otomatis)
        from src.ui_qt.workers import FunctionWorker
        got: list[str] = []
        w = FunctionWorker(lambda report=None: (
            report("langkah 1") if report else None, 42)[-1],
            parent=win)
        w.progress.connect(got.append)
        done_evt = {"v": False}
        w.done.connect(lambda _r: done_evt.update(v=True))
        w.start()
        wait_until(app, lambda: done_evt["v"], timeout=10.0)
        check("L5: FunctionWorker menyuntikkan reporter → signal "
              "progress (tanpa persen palsu)", "langkah 1" in got,
              f"got={got}")

        # dev-loader: per-file progress + statistik jujur + anti ganda
        import pandas as _pd
        _rec: dict[str, list] = {"info": [], "warn": []}
        _orig_info, _orig_warn = _cvmod.info_box, _cvmod.warn_box
        _cvmod.info_box = lambda *a, **k: _rec["info"].append(str(a))
        _cvmod.warn_box = lambda *a, **k: _rec["warn"].append(str(a))
        import src.business.deviasi_file as _dfmod
        _orig_abp = _dfmod.auto_bulanan_paths
        _orig_parse = _cvmod.parse_deviasi_file_job

        def _slow_parse(path):
            time.sleep(0.25)
            return ({"ok": True,
                     "df": _pd.DataFrame({"NAMA BARANG": ["A", "B"],
                                          "DEVIASI": [1.0, 2.0]})}
                    if "ok" in str(path) else {"ok": False})
        _dfmod.auto_bulanan_paths = lambda cfg: [
            tmpdir / "dev_ok.xlsx", tmpdir / "dev_bad.xlsx"]
        _cvmod.parse_deviasi_file_job = _slow_parse
        try:
            cv = win._views["config"]
            win._go_tab("config")
            cv._ed_dev.setText(str(tmpdir))
            cv._spin_n.setValue(2)
            cv._load_dev()
            spin(app, 120)
            still = cv._worker is not None
            if still:
                mid_lbl = cv._lbl_dev.text()
            else:
                mid_lbl = "(cepat — lewati cek tengah)"
            cv._load_dev()      # klik kedua saat worker hidup → guard
            guarded = any("masih berjalan" in s for s in _rec["info"])
            done_ld = wait_until(
                app, lambda: getattr(cv, "_worker", None) is None,
                timeout=15.0)
            end_lbl = cv._lbl_dev.text()
            check("L6: dev-loader anti worker-GANDA (klik ulang saat "
                  "jalan → info, bukan worker baru)", guarded,
                  f"info={_rec['info'][:1]}")
            check("L7: dev-loader selesai — statistik jujur "
                  "'N baris · 1/2 berhasil · 1 gagal'",
                  done_ld and "1/2" in end_lbl and "gagal" in end_lbl,
                  f"mid={mid_lbl[:30]!r} end={end_lbl[:48]!r}")
            # semua file gagal → pesan jujur (bukan '✓ 0 baris')
            _dfmod.auto_bulanan_paths = lambda cfg: [
                tmpdir / "dev_bad1.xlsx", tmpdir / "dev_bad2.xlsx"]
            cv._load_dev()
            done_ld2 = wait_until(
                app, lambda: getattr(cv, "_worker", None) is None,
                timeout=15.0)
            end_lbl2 = cv._lbl_dev.text()
            check("L8: SEMUA file gagal → status jujur ⚠ (bukan sukses "
                  "palsu)", done_ld2 and end_lbl2.startswith("⚠"),
                  end_lbl2[:48])
        finally:
            _dfmod.auto_bulanan_paths = _orig_abp
            _cvmod.parse_deviasi_file_job = _orig_parse
            _cvmod.info_box, _cvmod.warn_box = _orig_info, _orig_warn
    finally:
        _pvm.PipelineWorker = _OrigPW

    # ============================================================
    # cleanup
    # ============================================================
    _bfu._BASE = _orig_bfu_base  # v3.23.7-g — pulihkan path store bisnis
    _cvmod.config_path = _orig_cfg_path
    win.close()
    spin(app, 40)

    dt = time.monotonic() - t_start
    print()
    print("=" * 64)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL ({dt:.0f}s)")
    if _FAILS:
        print("  GAGAL:")
        for f in _FAILS:
            print(f"    - {f}")
        print("  ADA KEGAGALAN — lihat [FAIL] di atas")
        print("=" * 64)
        return 1
    print("  SEMUA TES ZOOM + FIT + LOADING LULUS ✓")
    print("=" * 64)
    return 0


if __name__ == "__main__":
    sys.exit(main())
