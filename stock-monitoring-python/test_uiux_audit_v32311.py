"""test_uiux_audit_v32311.py — REGRESI DEEP AUDIT UI/UX KESELURUHAN
(v3.23.11).

Menguji 4 perbaikan audit UI/UX menyeluruh (bukti probe +
tools/probe_audit_v32311.py — semua bug direproduksi dulu sebelum fix):

§A  Setup — MainWindow + dataset mock (0 anomali — JALUR PERSIS yang
    membocorkan bug P1) + window 1920×1080 (lebar viewport = kondisi
    surplus lebar P3).
§B  P1 — kolom internal '__iid' TIDAK PERNAH terlihat:
    (B1) Radar jalur 0-anomali (dulu bocor — model_().set_dataframe
    bypass penyembunyi '__*');
    (B2) invariant SEMUA DataTable di window (10 tab, 13+ tabel) —
    tidak ada '__*' di visible_column_names().
§C  P2 — header tabel KOSONG tetap difit (dulu seksi default 100px →
    'Tanggal Kejadian' Radar terpotong 'nggal Kejadian'):
    (C1) Radar: seksi 'Tanggal Kejadian' >= lebar teks header + pad;
    (C2) jalur 0-item view lain (in_selisih/rincian/pivot/nominal
    t1-t2-t3) — SEMUA seksi tampil tidak terpotong.
§D  P3 — DISTRIBUSI SURPLUS LEBAR: stretchLastSection dulu menumpuk
    seluruh ruang sisa pada kolom TERAKHIR (CEK Deviasi GR 583px vs
    137px kolom terlebar lain — kolom kosong raksasa):
    (D1) Deviasi GR @1920: kolom terakhir <= max(220, 2.2×terlebar
    lainnya);
    (D2) Σ lebar kolom == viewport (tidak ada scrollbar horizontal
    baru — invariant fit lama tetap);
    (D3) tabel Skor Resto (5 kolom) seimbang.
§E  P4 — Info Config: nilai JSON panjang:
    (E1) '__iid' ada di df (kunci tooltip) TAPI tersembunyi;
    (E2) hover baris (eventFilter _iid_tip_filter + QHelpEvent — pola
    R11 test_ui_qt) menampilkan tooltip nilai JSON pretty-print;
    (E3) display tetap terpotong 200 char (tidak meledak tinggi).
§F  Elide tidak muncul baru — kolom yang tampil tetap >= floor-nya
    (surplus hanya MENAMBAH lebar; tidak ada regresi no-elide).

Pemakaian:
    QT_QPA_PLATFORM=offscreen python test_uiux_audit_v32311.py
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

# v3.23.16 — ROBUSTNES: preload vendor glvnd (pola test_ui_qt.py) utk
# sistem minimal tanpa libEGL sistem (container/sandbox) — tanpa ini
# `from PySide6.QtWidgets import QApplication` gagal ImportError palsu.
# Gaya noqa inline sama dgn handler lain file ini (baris § di bawah).
try:
    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()
except Exception:  # noqa: BLE001, S110 — guard best-effort senyap
    pass

PASS: list[str] = []
FAILED: list[str] = []
SKIPPED: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    mark = "OK" if ok else "FAIL"
    print(f"  {mark:>4}  {name}" + (f" — {detail}" if detail else ""))
    (PASS if ok else FAILED).append(name)
    return ok


def skip(name: str, why: str) -> None:
    print(f"  SKIP  {name} — {why}")
    SKIPPED.append(name)


def main() -> int:
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication(sys.argv[:1])

    print("=" * 64)
    print("  TEST DEEP AUDIT UI/UX KESELURUHAN (v3.23.11)")
    print("=" * 64)

    # ==============================================================
    # §A Setup
    # ==============================================================
    print("\n[§A] Setup — dataset mock (0 anomali) @1920×1080")
    from src.main import run_pipeline
    from src.ui_qt.app import MainWindow
    from src.ui_qt.theme import QSS
    from src.ui_qt.widgets import DataTable, _header_metrics
    from test_ui_qt import _build_mock_dataset

    app = QApplication.instance()
    app.setStyleSheet(QSS)
    win = MainWindow()
    win.show()
    win.resize(1920, 1080)

    def pump(n: int = 40, ms: float = 20.0) -> None:
        for _ in range(n):
            app.processEvents()
            time.sleep(ms / 1000.0)

    pump(30)

    import tempfile
    with tempfile.TemporaryDirectory() as td:
        cfg = _build_mock_dataset(Path(td))
        app1, po, ind, aud = run_pipeline(config_path=str(cfg),
                                          verbose=False)
    if app1 is None or not len(app1):
        check("A1: dataset mock terisi (append1)", False, "pipeline None")
        print(f"\n==== HASIL: {len(PASS)} PASS · {len(FAILED)} FAIL "
              f"· {len(SKIPPED)} SKIP ====")
        return 1
    win.ctx.set_dataset(app1, po, ind, aud)
    pump(100)
    check("A1: dataset mock terisi (append1)", True,
          f"{len(app1)} baris")

    hfm = _header_metrics().horizontalAdvance

    def go(key: str) -> None:
        win._go_tab(key)
        pump(40, 25)

    def visible_widths(tbl: DataTable) -> dict[str, int]:
        hdr = tbl.horizontalHeader()
        df = tbl.model_().dataframe
        out: dict[str, int] = {}
        for i in range(len(df.columns)):
            if not hdr.isSectionHidden(i):
                out[str(df.columns[i])] = hdr.sectionSize(i)
        return out

    def clipped_headers(tbl: DataTable) -> list[str]:
        """Nama kolom tampil yang sempit dari teks header (+10px pad)."""
        hdr = tbl.horizontalHeader()
        df = tbl.model_().dataframe
        bad: list[str] = []
        for i in range(len(df.columns)):
            if hdr.isSectionHidden(i):
                continue
            name = tbl.model_().headerData(
                i, __import__("PySide6.QtCore", fromlist=["Qt"]).Qt
                .Orientation.Horizontal,
                __import__("PySide6.QtCore", fromlist=["Qt"]).Qt
                .ItemDataRole.DisplayRole) or str(df.columns[i])
            if hdr.sectionSize(i) < hfm(str(name)) + 10:
                bad.append(f"{name}({hdr.sectionSize(i)}<"
                           f"{hfm(str(name)) + 10})")
        return bad

    # ==============================================================
    # §B P1 — '__iid' tidak pernah terlihat
    # ==============================================================
    print("\n[§B] P1 — kolom internal '__*' tak terlihat (10 tab)")
    go("radar")
    from src.ui_qt.views.anomali_radar_view import AnomaliRadarViewQt
    radar = win._views.get("radar")
    if not isinstance(radar, AnomaliRadarViewQt):
        radar = win.findChildren(AnomaliRadarViewQt)[0]
    vis = radar._table.visible_column_names()
    check("B1: Radar 0-anomali — '__iid' TIDAK tampil "
          "(dulu bocor via model_().set_dataframe)",
          "__iid" not in vis, f"visible={vis}")

    # B2 — invariant SEMUA DataTable di seluruh window
    go("pivot"); go("dev_gr"); go("dev_pcs"); go("in_selisih")
    go("nominal"); go("followup"); go("rincian"); go("config")
    leaks: list[str] = []
    n_tables = 0
    for tbl in win.findChildren(DataTable):
        n_tables += 1
        for name in tbl.visible_column_names():
            if name.startswith("__"):
                leaks.append(name)
    check(f"B2: invariant {n_tables} DataTable — tidak ada kolom '__*' "
          "tampil di tab mana pun", not leaks, f"bocor={leaks}")

    # ==============================================================
    # §C P2 — header tabel kosong tetap difit
    # ==============================================================
    print("\n[§C] P2 — header tabel kosong tidak terpotong")
    go("radar")
    df_r = radar._table.model_().dataframe
    cols_r = list(df_r.columns)
    if "Tanggal Kejadian" in cols_r:
        idx = cols_r.index("Tanggal Kejadian")
        hdr = radar._table.horizontalHeader()
        w = hdr.sectionSize(idx)
        need = hfm("Tanggal Kejadian") + 12
        check("C1: Radar — seksi 'Tanggal Kejadian' cukup (dulu 100px "
              "terpotong 'nggal Kejadian')", w >= need,
              f"{w}px >= {need}px")
    else:
        skip("C1: Radar — 'Tanggal Kejadian'", "kolom absen di df")

    # C2 — jalur 0-item view lain: render ulang dgn payload kosong
    print("  (C2) render 0-item per view:")
    from src.ui_qt.views.in_selisih_view import InSelisihViewQt
    from src.ui_qt.views.rincian_po_view import RincianPoViewQt

    go("in_selisih")
    isv = win._views.get("in_selisih")
    if not isinstance(isv, InSelisihViewQt):
        isv = win.findChildren(InSelisihViewQt)[0]
    isv._render({"items": [], "columns": [], "status": "uji 0-item",
                 "resto_scores": []})
    pump(30)
    bad = clipped_headers(isv._table)
    check("C2a: in_selisih 0-item — header tetap difit (tidak terpotong)",
          not bad, f"terpotong={bad}")

    isv._render_scores([])
    pump(20)
    bad = clipped_headers(isv._tbl_score)
    check("C2b: in_selisih Skor 0 — header tetap difit", not bad,
          f"terpotong={bad}")

    go("rincian")
    rsv = win._views.get("rincian")
    if not isinstance(rsv, RincianPoViewQt):
        rsv = win.findChildren(RincianPoViewQt)[0]
    rsv._render({"items": [], "status": "uji 0-item"})
    pump(30)
    bad = clipped_headers(rsv._table)
    check("C2c: rincian 0-item — header tetap difit", not bad,
          f"terpotong={bad}")

    go("nominal")
    nmv = win._views.get("nominal")
    nmv._render_resto({"items": [], "status": "uji 0-item"})
    nmv._render_noharga(None)
    nmv._render_minus({"items": [], "status": "uji 0-item"})
    pump(30)
    bad = clipped_headers(nmv._tbl1)
    check("C2d: nominal t1 0-item — header tetap difit", not bad,
          f"terpotong={bad}")
    bad = clipped_headers(nmv._tbl2)
    check("C2e: nominal t2 0-item — header tetap difit", not bad,
          f"terpotong={bad}")
    bad = clipped_headers(nmv._tbl3)
    check("C2f: nominal t3 0-item — header tetap difit", not bad,
          f"terpotong={bad}")

    go("pivot")
    pvv = win._views.get("pivot")
    pvv._render({"items": [], "columns": ["-25", "-24", "25", "26"],
                 "status": "uji 0-item"})
    pump(30)
    bad = clipped_headers(pvv._tbl_name) + clipped_headers(pvv._tbl_main)
    check("C2g: pivot 0-item — kedua pane header tetap difit", not bad,
          f"terpotong={bad}")

    # ==============================================================
    # §D P3 — distribusi surplus lebar
    # ==============================================================
    print("\n[§D] P3 — surplus lebar terdistribusi (bukan kolom terakhir)")
    go("dev_gr")
    from src.ui_qt.views.deviasi_view import DeviasiViewQt
    dv = win._views.get("dev_gr")
    if not isinstance(dv, DeviasiViewQt):
        dv = next(w for w in win.findChildren(DeviasiViewQt)
                  if hasattr(w, "_table"))
    ws = visible_widths(dv._table)
    if ws:
        last = list(ws)[-1]
        others = sorted(ws.values())[:-1]
        max_other = others[-1] if others else 0
        check(f"D1: Deviasi GR — kolom terakhir '{last}' tidak ekstrem "
              f"(dulu CEK 583px vs 137px)",
              ws[last] <= max(220, int(2.2 * max_other)),
              f"{last}={ws[last]}px vs max lain={max_other}px")

        vp = dv._table.viewport().width()
        total = sum(ws.values())
        check("D2: Deviasi GR — Σ kolom == viewport (tanpa scrollbar "
              "horizontal)", abs(total - vp) <= 2,
              f"Σ={total}px vs viewport={vp}px")
        check("D2b: Deviasi GR — tidak ada scrollbar horizontal",
              not dv._table.horizontalScrollBar().isVisible(),
              f"Σ={total} vp={vp}")
    else:
        skip("D1/D2: Deviasi GR", "tabel kosong")

    # D3 — Skor Resto seimbang
    go("in_selisih")
    isv._render_scores([
        {"resto": "R-A", "n_items": 3, "n_dates": 2, "sum_abs": 12.5,
         "skor": 8},
        {"resto": "R-B", "n_items": 2, "n_dates": 1, "sum_abs": 4.0,
         "skor": 3},
    ])
    pump(30)
    ws2 = visible_widths(isv._tbl_score)
    if ws2:
        last = list(ws2)[-1]
        others = sorted(ws2.values())[:-1]
        max_other = others[-1] if others else 0
        check(f"D3: Skor Resto — kolom terakhir '{last}' seimbang "
              f"(dulu menyerap seluruh 1700px)",
              ws2[last] <= max(300, int(3.0 * max_other)),
              f"{last}={ws2[last]}px vs max lain={max_other}px")
    else:
        skip("D3: Skor Resto", "tabel kosong")

    # ==============================================================
    # §E P4 — Info Config tooltip JSON penuh
    # ==============================================================
    print("\n[§E] P4 — Info Config: tooltip nilai JSON")
    go("config")
    from src.ui_qt.views.config_view import ConfigViewQt
    cfgv = win.findChildren(ConfigViewQt)[0]
    info = cfgv._info
    idf = info.model_().dataframe
    check("E1: '__iid' ada di df Info TAPI tersembunyi",
          "__iid" in list(idf.columns)
          and "__iid" not in info.visible_column_names(),
          f"kolom={list(idf.columns)}")
    if "Nilai" in list(idf.columns) and len(idf) > 0:
        maxlen = max(len(str(v)) for v in idf["Nilai"].tolist())
        check("E3: display Nilai tetap <= 200 char", maxlen <= 200,
              f"max={maxlen}")
        filt = getattr(info, "_iid_tip_filter", None)
        if filt is not None:
            from PySide6.QtCore import QEvent, QPoint
            from PySide6.QtGui import QHelpEvent
            rect = info.visualRect(info.model_().index(0, 1))
            ev = QHelpEvent(QEvent.Type.ToolTip, QPoint(rect.center()),
                            QPoint(10, 10))
            try:
                filt.eventFilter(info.viewport(), ev)
                from PySide6.QtWidgets import QToolTip
                txt = QToolTip.text()
                check("E2: hover baris Info → tooltip JSON muncul",
                      len(txt) > 10, f"tooltip={txt[:60]!r}…")
            except AttributeError as e:
                check("E2: hover baris Info → tooltip JSON muncul",
                      False, str(e))
        else:
            check("E2: filter tooltip terpasang", False,
                  "_iid_tip_filter absen")
    else:
        skip("E2/E3: Info Config", "tabel kosong/tanpa kolom Nilai")

    # ==============================================================
    # §F — tidak ada elide baru (kolom tampil >= kebutuhan header)
    # ==============================================================
    print("\n[§F] Regresi no-elide — header tab data utama")
    go("dev_gr")
    bad = clipped_headers(dv._table)
    check("F1: Deviasi GR — header tampil tidak terpotong", not bad,
          f"terpotong={bad}")
    go("in_selisih")
    isv._render({"items": [
        ("", f"row_{i}", {"values": [
            "R-X", str(20 + i), "5", "100", "OK", "8", "0", "1",
            "pcs", "KAT", "0", "-", "cat", "IT-1"], "tags": ()})
        for i in range(3)], "columns": [], "status": "", "resto_scores": []})
    pump(30)
    bad = clipped_headers(isv._table)
    check("F2: in_selisih (3 baris) — header tampil tidak terpotong",
          not bad, f"terpotong={bad}")

    # ==============================================================
    # Finalisasi
    # ==============================================================
    print("\n[§G] Close window")
    err: list[str] = []
    try:
        win.close()
        pump(10)
    except Exception as e:  # noqa: BLE001 — harness melaporkan crash
        err.append(repr(e))
    check("G1: window ditutup tanpa error", not err, "; ".join(err))

    print()
    print("=" * 64)
    print(f"  HASIL: {len(PASS)} PASS · {len(FAILED)} FAIL "
          f"· {len(SKIPPED)} SKIP")
    if FAILED:
        print("  GAGAL:")
        for n in FAILED:
            print(f"    - {n}")
    else:
        print("  SEMUA TES AUDIT UI/UX v3.23.11 LULUS ✓")
    print("=" * 64)
    return 0 if not FAILED else 1


if __name__ == "__main__":
    raise SystemExit(main())
