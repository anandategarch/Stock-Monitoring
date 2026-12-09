"""test_sort_find_v32325.py — REGRESSION SUITE v3.23.25.

Permintaan user:
  "ketika aku klik header jangan aksi sort dong, sediakan tombol sort
   khusus aja dan bisa gak tombol cari diterapkan di semua tab biar
   konsisten"

Gate permanen supaya kontrak baru tidak terulang mundur:

§N  KLIK HEADER NETRAL — mouse press+release AREA TEKS header tabel
    deviasi (ber-funnel penuh) TIDAK mengurutkan: urutan baris,
    indikator sort, dan model.sort tak tersentuh (paralel K4
    test_header_ux_perf yang menguji tabel standalone).
§S  MENU ⇅ URUTKAN (open_sort_menu — pengganti sort-klik-header):
    kolom BARU = ▼ Turun dulu; kolom SAMA = balik arah; '✕ Tanpa
    Urutan' = pulih urutan asli + indikator −1 (MATI sebelum pernah
    sort); tabel kosong = '(belum ada data)'.
§T  TOMBOL ⇅ URTUKAN di semua tab yang mengizinkan sort: Deviasi GR/
    PCS · Radar · Follow Up · Rekap Selisih IN · Nominal ×3 sub-tab ·
    Config (daftar kategori). Sengaja TANPA: Pivot (freeze-pane —
    sort satu pane memutus korespondensi nama↔nilai) · Rincian PO
    (hierarki parent/anak) · Proses (tanpa tabel data).
§F  TOMBOL 🔍 CARI di SEMUA tab ber-tabel (dulu hanya Deviasi GR/PCS
    + Radar): + Follow Up · Rekap Selisih IN · Nominal ×3 · Rincian
    PO · Pivot (gabungan dua pane) · Config.
§P  POPUP CARI — menemukan & menavigasi tabel tunggal; MULTI-TABEL
    (pivot: pane nama + pane matriks — match lintas pane, navigasi
    mendarat di tabel benar); popup di-REUSE; kolom tersembunyi
    di-skip; klik tombol membuka popup non-modal.
§Z  Analisa ▲▼ deviasi (sort_once) tak tersentuh (tombol tetap ada).

Isolasi: MainWindow offscreen + dataset mock pipeline (pola
test_uiux_audit_v32311 — satu sumber generator test_mock).
"""
from __future__ import annotations

import os
import sys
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

import pandas as pd
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication, QMainWindow, QPushButton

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


def send_mouse(widget, event_type: QEvent.Type, local: QPoint,
               button: Qt.MouseButton = Qt.MouseButton.LeftButton) -> None:
    """QMouseEvent LANGSUNG via sendEvent — deterministik offscreen
    (pola test_header_ux_perf.send_mouse)."""
    ev = QMouseEvent(
        event_type, QPointF(local),
        QPointF(widget.mapToGlobal(local)),
        button, button, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(widget, ev)


def _menu_col_actions(menu) -> list:
    return [a for a in menu.actions()
            if a.text().startswith(("▼", "▲"))]


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv[:1])

    print("=" * 64)
    print("  TEST SORT TOMBOL KHUSUS + CARI SEMUA TAB (v3.23.25)")
    print("=" * 64)

    from src.main import run_pipeline
    from src.ui_qt.app import MainWindow
    from src.ui_qt.theme import QSS
    from src.ui_qt.widgets import (
        DataTable,
        make_find_button,
        make_sort_menu_button,
        open_table_find,
    )
    from test_ui_qt import _build_mock_dataset

    app.setStyleSheet(QSS)
    win = MainWindow()
    win.show()
    win.resize(1600, 900)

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
        return _summary()
    win.ctx.set_dataset(app1, po, ind, aud)
    pump(120)
    check("A1: dataset mock terisi (append1)", True, f"{len(app1)} baris")

    def go(key: str) -> None:
        win._go_tab(key)
        pump(40, 25)

    def btn_texts(view) -> list[str]:
        return [b.text() for b in view.findChildren(QPushButton)]

    # ============================================================
    print("\n[§N] Klik header NETRAL (mouse area teks — tabel deviasi)")
    # ============================================================
    go("dev_gr")
    tbl = win._views["dev_gr"]._table
    m = tbl.model_()
    df = m.dataframe
    col_resto = list(df.columns).index("Resto")
    hdr = tbl.horizontalHeader()
    # spy model.sort (hitung panggilan — TIDAK boleh terpanggil)
    sort_calls = {"n": 0}
    _orig_sort = m.sort

    def _spy_sort(col, order=None):
        sort_calls["n"] += 1
        return _orig_sort(col, order)

    m.sort = _spy_sort
    try:
        before_resto = list(df["Resto"])
        before_sec = hdr.sortIndicatorSection()
        pt = QPoint(hdr.sectionViewportPosition(col_resto) + 4,
                    hdr.height() // 2)
        send_mouse(hdr.viewport(), QEvent.Type.MouseButtonPress, pt)
        send_mouse(hdr.viewport(), QEvent.Type.MouseButtonRelease, pt)
        pump(20)
        check("N1: klik (press+release) AREA TEKS header TIDAK sort — "
              "urutan & indikator & model.sort tak tersentuh",
              sort_calls["n"] == 0
              and list(m.dataframe["Resto"]) == before_resto
              and hdr.sortIndicatorSection() == before_sec,
              f"sort_calls={sort_calls['n']} "
              f"sec={hdr.sortIndicatorSection()}/{before_sec}")
        # klik kedua (dulu = toggle arah) — kini tetap netral
        send_mouse(hdr.viewport(), QEvent.Type.MouseButtonPress, pt)
        send_mouse(hdr.viewport(), QEvent.Type.MouseButtonRelease, pt)
        pump(20)
        check("N2: klik header ULANG (dulu toggle ▲▼) tetap NETRAL",
              sort_calls["n"] == 0
              and list(m.dataframe["Resto"]) == before_resto,
              f"sort_calls={sort_calls['n']}")
    finally:
        m.sort = _orig_sort

    # ============================================================
    print("\n[§S] Menu ⇅ Urutkan — kontrak arah & pulih urutan")
    # ============================================================
    # QMenu.exec tak bisa di-patch di PySide6 (method builtin
    # Shiboken — bukti probe v3.23.25) → menu dibangun via
    # build_sort_menu (builder dipisah utk test — pola
    # _build_export_metrics_dialog v3.23.22) dan action dipicu
    # PROGRAMATIK (closure triggered — tanpa exec modal).
    orig_resto = list(df["Resto"])          # urutan asli (pra-sort)
    menu1 = tbl.build_sort_menu()
    check("S1: menu ⇅ Urutkan terbuka + '✕ Tanpa Urutan' MATI "
          "sebelum pernah sort",
          any("Tanpa Urutan" in a.text() and not a.isEnabled()
              for a in menu1.actions()),
          f"actions={[a.text() for a in menu1.actions()][:4]}…")
    acts = _menu_col_actions(menu1)
    act_resto = next((a for a in acts if "Resto" in a.text()), None)
    check("S1b: action kolom tersedia + panah ▼ (kolom baru = Turun)",
          act_resto is not None and act_resto.text().startswith("▼"),
          f"act={act_resto.text() if act_resto else None}")
    if act_resto is not None:
        act_resto.trigger()
    pump(20)
    vals = [str(m.text_at(r, col_resto)).lower()
            for r in range(m.rowCount())]
    check("S2: trigger kolom BARU (Resto) = DESCENDING "
          "(▼ Turun dulu — parity klik-header lama)",
          hdr.sortIndicatorSection() == col_resto
          and hdr.sortIndicatorOrder() == Qt.SortOrder.DescendingOrder
          and vals == sorted(vals, reverse=True)
          and m.can_restore_order(),
          f"sec={hdr.sortIndicatorSection()} "
          f"ord={hdr.sortIndicatorOrder()}")
    menu2 = tbl.build_sort_menu()
    acts = _menu_col_actions(menu2)
    act_same = next((a for a in acts if "Resto" in a.text()), None)
    check("S3a: menu dibuka ulang — kolom AKTIF tampilkan panah ▲ "
          "berikutnya (klik = balik arah)",
          act_same is not None and act_same.text().startswith("▲"),
          f"act={act_same.text() if act_same else None}")
    if act_same is not None:
        act_same.trigger()
    pump(20)
    vals2 = [str(m.text_at(r, col_resto)).lower()
             for r in range(m.rowCount())]
    check("S3b: trigger kolom SAMA = toggle ke ASCENDING",
          hdr.sortIndicatorOrder() == Qt.SortOrder.AscendingOrder
          and vals2 == sorted(vals2),
          f"ord={hdr.sortIndicatorOrder()}")
    menu3 = tbl.build_sort_menu()
    rst = next((a for a in menu3.actions()
                if "Tanpa Urutan" in a.text()), None)
    check("S4a: '✕ Tanpa Urutan' AKTIF setelah sort",
          rst is not None and rst.isEnabled())
    if rst is not None:
        rst.trigger()
    pump(20)
    check("S4b: ✕ Tanpa Urutan — urutan ASLI pulih + indikator −1 "
          "+ can_restore False",
          list(m.dataframe["Resto"]) == orig_resto
          and hdr.sortIndicatorSection() == -1
          and not m.can_restore_order(),
          f"sec={hdr.sortIndicatorSection()} "
          f"sama={list(m.dataframe['Resto']) == orig_resto}")
    # tabel kosong
    empty_tbl = DataTable()
    menu4 = empty_tbl.build_sort_menu()
    check("S5: tabel kosong → '(belum ada data)' (menu tak crash)",
          any(a.text() == "(belum ada data)" and not a.isEnabled()
              for a in menu4.actions()),
          f"actions={[a.text() for a in menu4.actions()]}")

    # ============================================================
    print("\n[§T] Tombol ⇅ Urutkan per tab (tab yang mengizinkan sort)")
    # ============================================================
    expect_sort = {
        "dev_gr": True, "dev_pcs": True, "radar": True,
        "followup": True, "in_selisih": True, "nominal": True,
        "config": True,
        "pivot": False,   # freeze-pane: sort memutus nama↔nilai
        "rincian": False,  # hierarki parent/anak
        "proses": False,   # tanpa tabel data
    }
    for key, want in expect_sort.items():
        n = btn_texts(win._views[key]).count("⇅ Urutkan")
        if key == "nominal":
            ok = n >= 3          # 3 sub-tab (Per Resto/Tanpa Harga/Minus)
            detail = f"n={n} (butuh >=3)"
        else:
            ok = (n >= 1) == want and (n == 0 if not want else True)
            detail = f"n={n} want={'>=1' if want else '0'}"
        check(f"T-{key}: tombol ⇅ Urutkan "
              f"{'ADA' if want else 'TIDAK ADA (by design)'}",
              ok, detail)

    # ============================================================
    print("\n[§F] Tombol 🔍 Cari di SEMUA tab ber-tabel")
    # ============================================================
    expect_find = {
        "pivot": True, "dev_gr": True, "dev_pcs": True, "radar": True,
        "in_selisih": True, "nominal": True, "followup": True,
        "rincian": True, "config": True,
        "proses": False,   # tanpa tabel data
    }
    for key, want in expect_find.items():
        n = btn_texts(win._views[key]).count("🔍 Cari")
        if key == "nominal":
            ok = n >= 3
            detail = f"n={n} (butuh >=3)"
        else:
            ok = (n >= 1) == want
            detail = f"n={n}"
        check(f"F-{key}: tombol 🔍 Cari "
              f"{'ADA' if want else 'TIDAK ADA (by design)'}",
              ok, detail)

    # ============================================================
    print("\n[§P] Popup cari — tunggal, multi-pane pivot, reuse, hidden")
    # ============================================================
    go("dev_gr")
    # P1 — tabel tunggal: cari nama resto pertama
    first_resto = str(df["Resto"].iloc[0])
    popup = open_table_find(tbl)
    popup._edit.setText(first_resto.lower())
    pump(20)
    ok_p1 = (len(popup._matches) >= 1
             and all(t is tbl for t, _ in popup._matches)
             and popup._table is tbl)
    if ok_p1:
        cur = tbl.currentIndex()
        ok_p1 = (cur.isValid()
                 and first_resto.lower()
                 in str(m.text_at(cur.row(), cur.column())).lower())
    check("P1: cari tunggal — match ditemukan + kursor mendarat di sel "
          "cocok (anchor tabel tetap kompat)",
          ok_p1,
          f"q={first_resto!r} n={len(popup._matches)} "
          f"pos={popup._lbl.text()}")
    # P2 — multi-pane pivot: match lintas dua pane
    go("pivot")
    pv = win._views["pivot"]
    p_name, p_main = pv._tbl_name, pv._tbl_main
    ndf = p_name.model_().dataframe
    first_item = ""
    for c in ndf.columns:
        for v in ndf[c].tolist():
            if str(v).strip():
                first_item = str(v).strip()
                break
        if first_item:
            break
    popup2 = open_table_find([p_name, p_main])
    check("P2a: popup pivot menargetkan DUA pane (nama + matriks)",
          popup2._tables == [p_name, p_main],
          f"n={len(popup2._tables)}")
    popup2._edit.setText(first_item.lower())
    pump(20)
    match_tables = {id(t) for t, _ in popup2._matches}
    ok_p2 = (len(popup2._matches) >= 1
             and id(p_name) in match_tables
             and popup2._tables[0].currentIndex().isValid())
    check("P2b: cari di pivot — teks dari pane NAMA ditemukan "
          "(match lintas pane)",
          ok_p2,
          f"q={first_item!r} n={len(popup2._matches)} "
          f"panes={len(match_tables)}")
    # nilai dari pane MATRIKS juga ketemu — ambil dari kolom
    # TERLIHAT (kolom __iid internal tersembunyi memang di-skip);
    # pakai text_at (teks TAMPILAN — persis yang discan pencarian)
    main_txt = ""
    mm = p_main.model_()
    mdf = mm.dataframe
    for c in range(len(mdf.columns)):
        if p_main.isColumnHidden(c):
            continue
        for r in range(len(mdf)):
            s = str(mm.text_at(r, c)).strip()
            if s and s.lower() not in ("nan", "-"):
                main_txt = s
                break
        if main_txt:
            break
    ok_p3 = True
    if main_txt:
        popup2._edit.setText("")          # reset dulu (textChanged)
        popup2._edit.setText(main_txt.lower())
        pump(20)
        match_tables2 = {id(t) for t, _ in popup2._matches}
        ok_p3 = (len(popup2._matches) >= 1
                 and id(p_main) in match_tables2)
    check("P3: cari di pivot — nilai dari pane MATRIKS ditemukan",
          ok_p3, f"q={main_txt!r} n={len(popup2._matches)}")
    # P4 — reuse popup (objek sama di-anchor di tabel pertama)
    again = open_table_find([p_name, p_main])
    check("P4: popup di-REUSE (objek sama, tak menumpuk per klik)",
          again is popup2 and again._tables == [p_name, p_main])
    # P5 — kolom tersembunyi di-skip (unit: tabel standalone)
    unit = QMainWindow()
    ut = DataTable()
    ut.set_dataframe(pd.DataFrame({
        "Buah": ["MANGGA", "JERUK"], "Harga": ["100", "200"]}))
    unit.setCentralWidget(ut)
    unit.show()
    pump(10)
    up = open_table_find(ut)
    up._edit.setText("")      # reset — pastikan textChanged terpicu
    up._edit.setText("100")
    pump(10)
    n_visible = len(up._matches)
    ut.setColumnHidden(1, True)      # sembunyikan kolom Harga
    up._edit.setText("")      # reset — setText sama tak memicu signal
    up._edit.setText("100")
    pump(10)
    n_hidden = len(up._matches)
    check("P5: kolom tersembunyi TIDAK ikut pencarian "
          "(Harga disembunyikan → '100' tak ketemu)",
          n_visible >= 1 and n_hidden == 0,
          f"visible={n_visible} hidden={n_hidden}")
    unit.close()
    # P6 — klik tombol 🔍 Cari membuka popup (non-modal)
    go("followup")
    fu = win._views["followup"]
    btn = next((b for b in fu.findChildren(QPushButton)
                if b.text() == "🔍 Cari"), None)
    ok_p6 = btn is not None
    if ok_p6:
        send_mouse(btn, QEvent.Type.MouseButtonPress,
                   QPoint(btn.width() // 2, btn.height() // 2))
        send_mouse(btn, QEvent.Type.MouseButtonRelease,
                   QPoint(btn.width() // 2, btn.height() // 2))
        pump(20)
        fp = getattr(fu._table, "_find_popup", None)
        ok_p6 = (fp is not None and fp.isVisible()
                 and not fp.isModal()
                 and fp._table is fu._table)
    check("P6: klik tombol 🔍 Cari → popup non-modal terbuka "
          "(anchor tabel followup)",
          ok_p6,
          f"btn={'ada' if btn else 'TIDAK ADA'} "
          f"popup={getattr(getattr(fu, '_table', None), '_find_popup', None) is not None}")

    # ============================================================
    print("\n[§Z] Analisa ▲▼ deviasi tak tersentuh (sort_once)")
    # ============================================================
    go("dev_gr")
    dv = win._views["dev_gr"]
    b_naik = next((b for b in dv.findChildren(QPushButton)
                   if b.text() == "▲ Kenaikan Qty"), None)
    b_turun = next((b for b in dv.findChildren(QPushButton)
                    if b.text() == "▼ Penurunan Qty"), None)
    ok_z = b_naik is not None and b_turun is not None
    if ok_z:
        try:
            b_naik.click()
            pump(20)
            b_turun.click()
            pump(20)
        except Exception as exc:      # pragma: no cover — bukti crash
            ok_z = False
            check("Z1: klik ▲▼ analisa tanpa exception", False,
                  f"exc={exc!r}")
    check("Z1: tombol analisa ▲ Kenaikan/▼ Penurunan Qty tetap ada "
          "+ klik jalan tanpa error",
          ok_z,
          f"naik={b_naik is not None} turun={b_turun is not None}")

    # ============================================================
    print("\n[§B] Factory make_sort_menu_button / make_find_button")
    # ============================================================
    sb = make_sort_menu_button(lambda: tbl)
    check("B1: make_sort_menu_button — teks default + tooltip arah",
          sb.text() == "⇅ Urutkan"
          and "Turun" in sb.toolTip() and "Tanpa Urutan" in sb.toolTip(),
          f"text={sb.text()!r}")
    fb1 = make_find_button(lambda: [p_name, p_main])
    fb2 = make_find_button(tbl)
    fb3 = make_find_button([p_name, p_main])
    ok_b2 = (fb1.text() == "🔍 Cari" and fb2.text() == "🔍 Cari"
             and fb3.text() == "🔍 Cari")
    check("B2: make_find_button — bentuk callable/list/objek semua "
          "valid (teks default 🔍 Cari)",
          ok_b2,
          f"texts={[fb1.text(), fb2.text(), fb3.text()]}")

    return _summary()


def _summary() -> int:
    print("=" * 64)
    print(f"  HASIL: {_PASS} PASS, {_FAIL} FAIL"
          + (f" — GAGAL: {_FAILS}" if _FAILS else ""))
    print("=" * 64)
    return 1 if _FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
