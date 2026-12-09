"""test_header_ux_perf.py — REGRESSION SUITE v3.23.8.

MASTER TASK "FILTER HEADER ALA EXCEL + DEFAULT MODE LENGKAP + SEPARATOR
GRUP + PERFORMA INTERAKSI" (keluhan user + audit v3.23.8): gate permanen
supaya perilaku baru tidak terulang mundur:

§K  KLIK FUNNEL — kontrak klik = press+release pada zona ikon funnel:
    press TIDAK membuka menu (fix popup tertutup instan oleh event
    release di luar popup — akar masalah "tombol filter tidak bisa
    diklik"), release membuka menu, sort TIDAK terpicu dari zona funnel,
    klik area teks NETRAL (v3.23.25 — klik header JANGAN sort; urut
    lewat tombol khusus '⇅ Urutkan' open_sort_menu), drag keluar zona
    = tidak apa-apa.
§H  HEADER SATU SEL ALA EXCEL — zona ikon funnel ikut zoom, hit-test
    hidup di resize-manual sempit (gerbang 44px), kolom non-funnel tak
    punya zona, hover/leave tanpa error.
§M  MODE CEK DEFAULT LENGKAP + persist settings (parity Tk)   [stage B]
§S  SEPARATOR BARIS KOSONG ANTAR GRUP NAMA BARANG (deviasi GR/PCS)
    + zebra per-grup                                              [stage C]
§P  PERFORMA INTERAKSI — pindah tab warm, sort, refit, menu funnel,
    paint row_colors (cache)                                     [stage D]

Isolasi: DataTable standalone + df sintetis (tanpa pipeline); murni
offscreen.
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

import numpy as np
import pandas as pd
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication, QMainWindow

from test_ui_layout import spin

_PASS = 0
_FAIL = 0
_FAILS: list[str] = []


def send_mouse(widget, event_type: QEvent.Type, local: QPoint,
               button: Qt.MouseButton = Qt.MouseButton.LeftButton) -> None:
    """Kirim QMouseEvent LANGSUNG ke widget (sendEvent) — deterministik
    di platform offscreen (QTest.mouse* bergantung windowing; press
    offscreen kadang tak terkirim ke child widget)."""
    ev = QMouseEvent(
        event_type, QPointF(local),
        QPointF(widget.mapToGlobal(local)),
        button, button, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(widget, ev)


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


def make_dev_df(n_rows: int = 60) -> pd.DataFrame:
    """DataFrame meniru struktur deviasi (kolom bisnis + __iid)."""
    rng = np.random.default_rng(42)
    n_groups = max(1, n_rows // 5)
    barangs = [f"BARANG {i:04d}" for i in range(n_groups)]
    g = np.arange(n_rows) // 5
    df = pd.DataFrame({
        "✓": [False] * n_rows,
        "Resto": [["MLGPAR", "BDGSEK", "SBYKOTA"][i % 3]
                  for i in range(n_rows)],
        "Nama Barang": [barangs[i] for i in g],
        "Satuan": ["GR"] * n_rows,
        "SO_H": rng.integers(0, 300, n_rows).astype(float),
        "In_H": rng.integers(0, 300, n_rows).astype(float),
        "Deviasi": rng.integers(-500, 500, n_rows).astype(float),
        "Nominal": rng.integers(0, 99999, n_rows).astype(float),
        "CEK": ["Turun Drastis (+120)" if i % 3 == 0 else "Stabil"
                for i in range(n_rows)],
        "__iid": [f"row_{i}" for i in range(n_rows)],
    })
    return df.assign(_abs=df["Deviasi"].abs()) \
        .sort_values(["Nama Barang", "_abs"],
                     ascending=[True, False]) \
        .drop(columns="_abs").reset_index(drop=True)


def make_table(win: QMainWindow, df: pd.DataFrame):
    from src.ui_qt.widgets import DataTable
    tbl = DataTable()
    funnels = {"Resto", "Nama Barang", "CEK", "Deviasi"}
    tbl.setup_header_filters(funnels, lambda n, v: None, lambda n: None)
    win.setCentralWidget(tbl)
    tbl.set_dataframe(
        df, visible_cols=[c for c in df.columns
                          if not c.startswith("__")])
    return tbl


def main() -> int:
    t_start = time.monotonic()
    print("=" * 64)
    print("  TEST HEADER UX + PERFORMA — v3.23.8")
    print("=" * 64)

    tmpdir = Path(tempfile.mkdtemp(prefix="header_ux_test_"))
    import src.business.followup as _bfu
    _bfu._BASE = tmpdir

    app = QApplication.instance() or QApplication(sys.argv[:1])
    from src.ui_qt.theme import QSS
    app.setStyleSheet(QSS)

    win = QMainWindow()
    win.resize(1366, 768)
    df = make_dev_df(60)
    tbl = make_table(win, df)
    win.show()
    spin(app, 40)

    # ============================================================
    print("\n[§K] Klik funnel — kontrak press-then-release")
    # ============================================================
    from src.ui_qt.widgets import _hf_zone_px

    hdr = tbl.horizontalHeader()
    col_resto = list(df.columns).index("Resto")

    def zone_point(logical: int, dx: int = -8) -> QPoint:
        pos = hdr.sectionViewportPosition(logical)
        w = hdr.sectionSize(logical)
        return QPoint(pos + w + dx, hdr.height() // 2)

    # pasang spy pada _open_hf_menu (hitung panggilan, JANGAN buka popup
    # sungguhan — offscreen tak bisa menampilkan popup)
    calls = {"n": 0}
    def spy_open(logical: int) -> None:
        calls["n"] += 1
    tbl._open_hf_menu = spy_open  # type: ignore[method-assign]

    sort_before = hdr.sortIndicatorSection()
    send_mouse(hdr.viewport(), QEvent.Type.MouseButtonPress, zone_point(col_resto))
    spin(app, 10)
    check("K1: PRESS pada zona funnel TIDAK membuka menu "
          "(fix popup-tertutup-instan)",
          calls["n"] == 0, f"calls={calls['n']}")
    send_mouse(hdr.viewport(), QEvent.Type.MouseButtonRelease, zone_point(col_resto))
    spin(app, 10)
    check("K2: RELEASE pada zona funnel membuka menu",
          calls["n"] == 1, f"calls={calls['n']}")
    check("K3: klik zona funnel TIDAK memicu sort "
          "(indikator tak berubah)",
          hdr.sortIndicatorSection() == sort_before,
          f"sec={hdr.sortIndicatorSection()}")

    # klik penuh (press+release) di AREA TEKS header → NETRAL
    # (v3.23.25 — permintaan user "ketika aku klik header jangan aksi
    # sort": koneksi sectionClicked→sort dihapus; urut lewat tombol
    # khusus '⇅ Urutkan' — kontrak baru K4).
    _order_before = list(tbl.model_().dataframe["Deviasi"])
    send_mouse(hdr.viewport(), QEvent.Type.MouseButtonPress,
               QPoint(hdr.sectionViewportPosition(col_resto) + 4,
                      hdr.height() // 2))
    send_mouse(hdr.viewport(), QEvent.Type.MouseButtonRelease,
               QPoint(hdr.sectionViewportPosition(col_resto) + 4,
                      hdr.height() // 2))
    spin(app, 10)
    check("K4: klik AREA TEKS header NETRAL — TIDAK sort "
          "(v3.23.25: urut lewat tombol ⇅ Urutkan)",
          hdr.sortIndicatorSection() == sort_before
          and list(tbl.model_().dataframe["Deviasi"]) == _order_before,
          f"sec={hdr.sortIndicatorSection()} "
          f"(sebelum={sort_before})")

    # press zona funnel → drag keluar → release di kolom lain:
    # tidak buka menu, tidak sort
    calls["n"] = 0
    sec_before = hdr.sortIndicatorSection()
    send_mouse(hdr.viewport(), QEvent.Type.MouseButtonPress, zone_point(col_resto))
    send_mouse(hdr.viewport(), QEvent.Type.MouseButtonRelease,
               QPoint(hdr.sectionViewportPosition(col_resto) + 4,
                      hdr.height() // 2))
    spin(app, 10)
    check("K5: press di zona funnel + release di luar zona → "
          "tidak buka menu & tidak sort",
          calls["n"] == 0
          and hdr.sortIndicatorSection() == sec_before,
          f"calls={calls['n']} sec={hdr.sortIndicatorSection()}")

    # klik kanan zona funnel → tidak buka menu (hanya kiri)
    calls["n"] = 0
    send_mouse(hdr.viewport(), QEvent.Type.MouseButtonPress, zone_point(col_resto),
               Qt.MouseButton.RightButton)
    send_mouse(hdr.viewport(), QEvent.Type.MouseButtonRelease, zone_point(col_resto),
               Qt.MouseButton.RightButton)
    spin(app, 10)
    check("K6: klik KANAN zona funnel tidak membuka menu",
          calls["n"] == 0, f"calls={calls['n']}")

    # ============================================================
    print("\n[§H] Header satu-sel ala Excel — zona ikon")
    # ============================================================
    z70 = _hf_zone_px()
    from src.ui_qt.theme import (
        UI_FONT_PX,
    )
    from src.ui_qt.theme import (
        current_font_px as _cur_px,
    )
    from src.ui_qt.theme import (
        set_current_font_px as _set_px,
    )
    # simulasi zoom 120% via font px theme (ZoomManager memakai mekanisme
    # yang sama — set_current_font_px)
    _orig_px = _cur_px()
    _set_px(round(UI_FONT_PX * 1.2))
    z120 = _hf_zone_px()
    _set_px(_orig_px)
    check("H1: zona ikon funnel skala zoom (100%→120% lebih lebar)",
          z120 > z70 >= 16, f"z100={z70} z120={z120}")

    # hit-test hidup pada seksi sempit hasil resize manual (≥44px)
    hdr.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
    tbl.setColumnWidth(col_resto, 50)
    p50 = QPoint(hdr.sectionViewportPosition(col_resto) + 50 - 5,
                 hdr.height() // 2)
    check("H2: hit-test funnel HIDUP di seksi 50px "
          "(gerbang 44px — resize manual)",
          hdr._hit_funnel(p50) == col_resto,
          f"hit={hdr._hit_funnel(p50)}")
    tbl.setColumnWidth(col_resto, 30)
    p30 = QPoint(hdr.sectionViewportPosition(col_resto) + 25,
                 hdr.height() // 2)
    check("H3: hit-test funnel MATI di seksi 30px (< gerbang)",
          hdr._hit_funnel(p30) == -1,
          f"hit={hdr._hit_funnel(p30)}")

    # kolom non-funnel tidak punya zona
    col_sat = list(df.columns).index("Satuan")
    tbl.setColumnWidth(col_sat, 200)
    psat = QPoint(hdr.sectionViewportPosition(col_sat) + 195,
                  hdr.height() // 2)
    check("H4: kolom NON-funnel tidak punya zona klik",
          hdr._hit_funnel(psat) == -1)

    # hover + leave tanpa error
    send_mouse(hdr.viewport(), QEvent.Type.MouseMove, zone_point(col_resto),
               Qt.MouseButton.NoButton)
    spin(app, 5)
    send_mouse(hdr.viewport(), QEvent.Type.MouseMove, QPoint(5, 5),
               Qt.MouseButton.NoButton)
    spin(app, 5)
    check("H5: hover/leave zona funnel tanpa error (repaint seksi)",
          True)

    # ============================================================
    print("\n[§M] Mode CEK default LENGKAP + persist (parity Tk)")
    # ============================================================
    from src.business import shared_state as SS
    from src.ui_qt.views.deviasi_view import DeviasiEngine

    # isolasi settings.json ke tmpdir (AppContext/toggle membaca path ini)
    _orig_acr_path = SS.acr_settings_path
    settings_file = tmpdir / "settings.json"
    SS.acr_settings_path = lambda: settings_file

    check("M1: load_cek_ringkas tanpa file → False (Lengkap, default baru)",
          SS.load_cek_ringkas() is False)
    check("M2: SharedCekRingkas() cold → False (Lengkap)",
          SS.SharedCekRingkas().on is False)

    # wiring AppContext: state Qt memuat settings persist
    from src.ui_qt.state import AppContext
    ctx = AppContext(None)
    check("M3: AppContext.shared_cek_ringkas.on = False "
          "(Lengkap, wiring load_cek_ringkas)",
          ctx.shared_cek_ringkas.on is False,
          f"on={ctx.shared_cek_ringkas.on}")

    # toggle → persist → context baru menghormati
    SS.save_cek_ringkas(True)
    ctx2 = AppContext(None)
    check("M4: setelah save(True) → AppContext baru mulai Ringkas "
          "(preferensi dipertahankan lintas launch)",
          ctx2.shared_cek_ringkas.on is True)
    SS.save_cek_ringkas(False)
    ctx3 = AppContext(None)
    check("M5: setelah save(False) → AppContext baru kembali Lengkap",
          ctx3.shared_cek_ringkas.on is False)

    # engine display: mode Lengkap = teks utuh
    eng = DeviasiEngine("GR", None)
    eng.cek_ringkas = False
    full = "Turun Drastis · COM Tinggi · Beda Level"
    check("M6: engine.cek_ringkas=False → _cek_display_text = teks UTUH",
          eng._cek_display_text(full) == full,
          repr(eng._cek_display_text(full)))
    eng.cek_ringkas = True
    check("M7: engine.cek_ringkas=True → ringkas 'label +n' tetap "
          "tersedia via toggle",
          eng._cek_display_text(full) == "Turun Drastis +2",
          repr(eng._cek_display_text(full)))

    SS.acr_settings_path = _orig_acr_path
    ctx.shutdown()
    ctx2.shutdown()
    ctx3.shutdown()

    # ============================================================
    print("\n[§S] Separator baris kosong antar grup + zebra per-grup")
    # ============================================================
    m = tbl.model_()
    m.set_group_separators("Nama Barang")
    m.set_group_zebra(True)
    tbl._h_cache = {}
    m.set_dataframe(df)
    spin(app, 20)

    nb = df["Nama Barang"].astype(str).tolist()
    n_groups = sum(1 for i, v in enumerate(nb) if i == 0 or v != nb[i - 1])
    n_sep_expected = n_groups - 1
    check("S1: rowCount = baris data + separator (tiap ganti grup +1)",
          m.rowCount() == len(df) + n_sep_expected,
          f"display={m.rowCount()} data={len(df)} grup={n_groups}")
    sep_rows = [r for r in range(m.rowCount()) if m.is_separator(r)]
    check("S2: baris separator tepat di batas grup "
          "(display row kosong di antara grup)",
          len(sep_rows) == n_sep_expected
          and all(m.text_at(r, c) == ""
                  for r in sep_rows
                  for c in range(m.columnCount())),
          f"sep={len(sep_rows)}")
    # v3.23.10 — separator KINI BERWARNA (permintaan user: "blank row
    # separator grup diberi warna biar tidak sama dengan background";
    # dulu #ffffff = identik latar tabel → celah tak terlihat sadar).
    # Spec baru: SEPARATOR_BG (#e2e8f0) — TETAP bukan zebra baris-view.
    from PySide6.QtGui import QColor as _QColor

    from src.ui_qt.theme import SEPARATOR_BG as _SEP_BG
    from src.ui_qt.theme import ZEBRA_EVEN as _ZEB
    ok_blank = True
    for r in sep_rows[:3]:
        v = m.data(m.index(r, 2), Qt.ItemDataRole.BackgroundRole)
        _n = (v or _QColor()).name()
        if _n != _SEP_BG or _n == _ZEB or _n == "#ffffff":
            ok_blank = False
            break
    check("S3: sel separator BERWARNA (bukan zebra/latar — v3.23.10)",
          ok_blank, f"warna={_SEP_BG}")
    check("S4: dataframe TETAP BERSIH — separator hanya lapisan tampilan "
          "(len df tak berubah, tak ada baris kosong di data)",
          len(m.dataframe) == len(df)
          and all(str(v) for v in m.dataframe["Nama Barang"]),
          f"len={len(m.dataframe)}")

    # separator inert: tak bisa diseleksi/di-centang/record None
    sep0 = sep_rows[0]
    check("S5: separator inert (flags NoItemFlags, record None, "
          "setData ditolak)",
          m.flags(m.index(sep0, 0)) == Qt.ItemFlag.NoItemFlags
          and m.record(sep0) is None
          and not m.setData(m.index(sep0, 0), Qt.CheckState.Checked,
                            Qt.ItemDataRole.CheckStateRole))

    # zebra per-grup: seluruh grup satu warna, grup berbeda bergantian
    def bg_of(src_row: int) -> str:
        d = m.display_row(src_row)
        v = m.data(m.index(d, 2), Qt.ItemDataRole.BackgroundRole)
        return (v or _QColor()).name()

    g0 = [r for r in range(len(df)) if m.group_index(r) == 0]
    g1 = [r for r in range(len(df)) if m.group_index(r) == 1]
    ok_zebra = (len({bg_of(r) for r in g0}) == 1
                and len({bg_of(r) for r in g1}) == 1
                and bg_of(g0[0]) != bg_of(g1[0]))
    check("S6: zebra PER-GRUP (parity Tk) — satu grup satu warna, "
          "grup berikut bergantian",
          ok_zebra,
          f"g0={bg_of(g0[0])} g1={bg_of(g1[0])}")

    # sort kolom lain → separator REGENERASI di batas grup baru
    tbl.sort_once(list(df.columns).index("Deviasi"),
                  Qt.SortOrder.DescendingOrder)
    spin(app, 20)
    nb2 = m.dataframe["Nama Barang"].astype(str).tolist()
    groups2 = sum(1 for i, v in enumerate(nb2)
                  if i == 0 or v != nb2[i - 1])
    sep2 = [r for r in range(m.rowCount()) if m.is_separator(r)]
    ok_regen = len(sep2) == groups2 - 1
    # tiap separator tepat setelah perubahan nilai grup (urutan display)
    ok_pos = True
    prev = None
    for r in range(m.rowCount()):
        if m.is_separator(r):
            if prev is None or r == m.rowCount() - 1 \
                    or m.is_separator(r + 1):
                ok_pos = False
            continue
        src = m.source_row(r)
        v = str(m.dataframe.iat[src, list(df.columns)
                                .index("Nama Barang")])
        if prev is not None and v != prev and not m.is_separator(r - 1):
            ok_pos = False
        prev = v
    check("S7: sort kolom lain → separator ikut batas grup BARU "
          "(regenerasi, bukan indeks beku)",
          ok_regen and ok_pos,
          f"sep={len(sep2)} grup={groups2}")

    # funnel counts TIDAK terpolusi nilai kosong separator
    from src.ui_qt.widgets import _HeaderFilterMenu
    menu = _HeaderFilterMenu(tbl, list(df.columns).index("Nama Barang"))
    ok_counts = all(d != "" for d, _n in menu._counts) \
        and len(menu._counts) == n_groups
    menu.deleteLater()
    check("S8: funnel ⧩ menawarkan nilai grup saja (separator tak "
          "muncul sbg '(kosong)')", ok_counts,
          f"unik={len(menu._counts)}")

    # tinggi separator ringkas (posisi separator SAAT INI — pasca sort)
    sep_h = tbl._sep_row_height()
    cur_seps = [r for r in range(m.rowCount()) if m.is_separator(r)]
    check("S9: tinggi baris separator ringkas (jeda visual)",
          bool(cur_seps) and all(tbl.rowHeight(r) == sep_h
                                 for r in cur_seps[:3]),
          f"h={sep_h} n={len(cur_seps)}")

    # matikan separator → kembali identitas
    m.set_group_separators(None)
    m.set_group_zebra(False)
    check("S10: set_group_separators(None) → mapping identitas",
          m.rowCount() == len(df) and not m.is_separator(0))

    # ============================================================
    print("\n[§P] Performa interaksi — kontrak optimasi v3.23.8")
    # ============================================================
    # P1 — showEvent skip: pindah tab warm TIDAK refit ulang
    m.set_group_separators("Nama Barang")
    m.set_group_zebra(True)
    tbl._h_cache = {}
    m.set_dataframe(df)
    spin(app, 20)
    tbl._auto_columns()
    spin(app, 20)
    fit_ts = tbl._fit_ts
    last_w = tbl._last_fit_w
    tbl.hide()
    tbl.show()
    spin(app, 20)
    check("P1: pindah tab warm (hide+show tanpa perubahan) → TIDAK "
          "refit ulang (dulu selalu: 140ms/2000 baris)",
          tbl._fit_ts == fit_ts and tbl._last_fit_w == last_w)
    # perubahan lebar viewport → refit jalan
    win.resize(1000, 700)
    spin(app, 30)
    tbl.hide()
    tbl.show()
    spin(app, 20)
    check("P2: lebar viewport berubah → refit dijalankan (geometri "
          "basi diperbaiki saat tampil)",
          tbl._fit_ts != fit_ts)
    win.resize(1366, 768)
    spin(app, 30)

    # P3 — cache paint row_colors: fn warna dipanggil SEKALI per baris
    # (bukan per sel per role — dulu 900 panggilan utk 30×10×3)
    calls3 = {"n": 0}

    def counting_colors(rec):
        calls3["n"] += 1
        return (None, None)
    m.set_row_colors(counting_colors)
    n_rows_p = min(30, m.rowCount())
    n_cols_p = min(8, m.columnCount())
    for _pass in range(2):
        for r in range(n_rows_p):
            for c in range(n_cols_p):
                m.data(m.index(r, c), Qt.ItemDataRole.BackgroundRole)
                m.data(m.index(r, c), Qt.ItemDataRole.ForegroundRole)
                m.data(m.index(r, c), Qt.ItemDataRole.FontRole)
    n_business = sum(1 for r in range(n_rows_p)
                     if not m.is_separator(r))
    check("P3: cache row_colors — fn warna ≤ 1× per baris per pass "
          "(bukan per sel×role)",
          calls3["n"] <= n_business * 2,
          f"calls={calls3['n']} baris-bisnis={n_business} "
          f"(dulu: {n_rows_p * n_cols_p * 3})")

    # P4 — cache wrap: refit kedua tak mengukur ulang (cache terisi)
    tbl._wrap_cache = {}
    tbl._auto_columns()
    spin(app, 10)
    n_cached = len(tbl._wrap_cache)
    check("P4: cache pengukuran wrap terisi (teks berulang tak diukur "
          "ulang)",
          n_cached > 0, f"entri={n_cached}")

    # P5 — tabel tersembunyi menunda fit (defer ke showEvent)
    from src.ui_qt.widgets import DataTable as _DT
    tbl_hidden = _DT()
    tbl_hidden.setup_header_filters(set(), None, None)
    dfh = make_dev_df(20)
    tbl_hidden.set_dataframe(
        dfh, visible_cols=[c for c in dfh.columns
                           if not c.startswith("__")])
    check("P5: tabel TERSEMBUNYI → fit ditunda (_pending_fit), lebar "
          "belum dipasang (showEvent yang memfit dgn geometri final)",
          tbl_hidden._pending_fit and tbl_hidden._last_fit_w == -1
          and tbl_hidden.columnWidth(0)
          == tbl_hidden.horizontalHeader().defaultSectionSize(),
          f"pending={tbl_hidden._pending_fit} "
          f"last_fit_w={tbl_hidden._last_fit_w} "
          f"w0={tbl_hidden.columnWidth(0)} (default)")

    # P6 — menu funnel unique-first: label tampilan per nilai unik
    from src.ui_qt.widgets import _HeaderFilterMenu as _HFM
    menu = _HFM(tbl, list(df.columns).index("Resto"))
    unik = {str(v) for v in df["Resto"]}
    ok_unique = (set(menu._shown.keys()) == unik
                 and all(menu._shown.values()))
    menu.deleteLater()
    check("P6: menu funnel membangun label per NILAI UNIK "
          "(bukan per baris — 10k baris 4 nilai: 45ms→~4ms)",
          ok_unique, f"unik={len(unik)}")

    m.set_row_colors(None)

    print()
    print("=" * 64)
    print(f"  HASIL: {_PASS} PASS, {_FAIL} FAIL "
          f"({(time.monotonic() - t_start):.1f}s)")
    if _FAILS:
        print("  GAGAL:")
        for f in _FAILS:
            print(f"    - {f}")
    print("=" * 64)
    return 1 if _FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
