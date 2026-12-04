"""test_header_ux_perf.py — REGRESSION SUITE v3.23.8.

MASTER TASK "FILTER HEADER ALA EXCEL + DEFAULT MODE LENGKAP + SEPARATOR
GRUP + PERFORMA INTERAKSI" (keluhan user + audit v3.23.8): gate permanen
supaya perilaku baru tidak terulang mundur:

§K  KLIK FUNNEL — kontrak klik = press+release pada zona ikon funnel:
    press TIDAK membuka menu (fix popup tertutup instan oleh event
    release di luar popup — akar masalah "tombol filter tidak bisa
    diklik"), release membuka menu, sort TIDAK terpicu dari zona funnel,
    klik area teks tetap sort normal, drag keluar zona = tidak apa-apa.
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

    # klik penuh (press+release) di AREA TEKS header → sort normal
    send_mouse(hdr.viewport(), QEvent.Type.MouseButtonPress,
               QPoint(hdr.sectionViewportPosition(col_resto) + 4,
                      hdr.height() // 2))
    send_mouse(hdr.viewport(), QEvent.Type.MouseButtonRelease,
               QPoint(hdr.sectionViewportPosition(col_resto) + 4,
                      hdr.height() // 2))
    spin(app, 10)
    check("K4: klik AREA TEKS header → sort tetap jalan normal",
          hdr.sortIndicatorSection() == col_resto,
          f"sec={hdr.sortIndicatorSection()}")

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
