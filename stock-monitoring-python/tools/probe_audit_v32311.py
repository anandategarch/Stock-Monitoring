"""Probe audit v3.23.11 — bukti programatik temuan audit UI/UX sebelum fix.

Menjalankan MainWindow + mock dataset (jalur sama dengan screenshot_ui_qt),
lalu memeriksa:
  P1 — kolom internal '__iid' TERLIHAT di tabel Radar (0 anomali dari
       filter) — jalur model_().set_dataframe melewati penyembunyi '__*'.
  P2 — header 'Tanggal Kejadian' Radar TERPOTONG (lebar seksi < teks —
       _auto_columns early-return saat df kosong).
  P3 — kolom terakhir (CEK) Deviasi GR melebar ekstrem (stretch menumpuk
       seluruh surplus lebar di kolom terakhir).
  P4 — tabel Info Config: nilai JSON terpotong 200 char TANPA tooltip
       nilai penuh.
"""
from __future__ import annotations

import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)

from PySide6.QtWidgets import QApplication

from src.ui_qt._qtbootstrap import ensure_qt_system_libs

ensure_qt_system_libs()

PASS, FAIL = 0, 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global PASS, FAIL
    print(("  OK  " if cond else "  FAIL") + f" {name}" +
          (f" — {detail}" if detail else ""))
    if cond:
        PASS += 1
    else:
        FAIL += 1


def pump(app, n: int = 40, ms: float = 25.0) -> None:
    for _ in range(n):
        app.processEvents()
        time.sleep(ms / 1000.0)


def main() -> int:
    app = QApplication(sys.argv[:1])
    from src.ui_qt.theme import QSS
    app.setStyleSheet(QSS)

    from src.main import run_pipeline
    from src.ui_qt.app import MainWindow
    from test_ui_qt import _build_mock_dataset
    win = MainWindow()
    win._zoom.set_level(80)
    win.show()
    pump(app, 40)

    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as td:
        cfg = _build_mock_dataset(Path(td))
        app1, po, ind, aud = run_pipeline(config_path=str(cfg),
                                           verbose=False)
    if app1 is not None and len(app1):
        win.ctx.set_dataset(app1, po, ind, aud)
    pump(app, 100)

    # resolusi 1920×1080 — sama dengan screenshot audit (surplus lebar
    # kolom baru muncul saat viewport LEBIH LEBAR dari total kolom)
    win.resize(1920, 1080)
    pump(app, 40)

    # ---------- P1 + P2: Radar ----------
    print("\n[P1] Radar — kolom internal __iid terlihat saat 0 anomali")
    win._go_tab("radar")
    pump(app, 50, 30)
    from src.ui_qt.views.anomali_radar_view import AnomaliRadarViewQt
    radar = win._views.get("radar")
    if not isinstance(radar, AnomaliRadarViewQt):
        cands = win.findChildren(AnomaliRadarViewQt)
        radar = cands[0] if cands else None
    tbl = radar._table
    model = tbl.model_()
    df = model.dataframe
    cols = list(df.columns)
    vis_cols = tbl.visible_column_names()
    print(f"    kolom df      : {cols}")
    print(f"    kolom TERLIHAT: {vis_cols}")
    check("__iid TIDAK terlihat di Radar", "__iid" not in vis_cols,
          f"visible={vis_cols}")

    print("\n[P2] Radar — lebar header 'Tanggal Kejadian'")
    hdr = tbl.horizontalHeader()
    from src.ui_qt.widgets import _header_metrics
    hfm = _header_metrics().horizontalAdvance
    try:
        idx = cols.index("Tanggal Kejadian")
    except ValueError:
        idx = -1
    if idx >= 0 and not hdr.isSectionHidden(idx):
        w_sec = hdr.sectionSize(idx)
        need = hfm("Tanggal Kejadian") + 12
        print(f"    seksi={w_sec}px · butuh≈{need}px")
        check("header 'Tanggal Kejadian' TIDAK terpotong",
              w_sec >= need, f"seksi={w_sec} < butuh={need}")
    else:
        check("kolom Tanggal Kejadian tampil", False,
              f"idx={idx} hidden={hdr.isSectionHidden(idx) if idx >= 0 else '?'}")

    # ---------- P3: Deviasi GR ----------
    print("\n[P3] Deviasi GR — kolom terakhir (CEK) menyerap seluruh surplus")
    win._go_tab("dev_gr")
    pump(app, 60, 30)
    from src.ui_qt.views.deviasi_view import DeviasiViewQt
    dv = win._views.get("dev_gr")
    if not isinstance(dv, DeviasiViewQt):
        cands = [w for w in win.findChildren(DeviasiViewQt)
                 if hasattr(w, "_table")]
        dv = cands[0] if cands else None
    tblg = dv._table
    hdr2 = tblg.horizontalHeader()
    df2 = tblg.model_().dataframe
    vis2 = [i for i in range(len(df2.columns))
            if not hdr2.isSectionHidden(i)]
    if not vis2:
        check("Deviasi GR punya kolom tampil", False, "tabel kosong")
    else:
        widths = {str(df2.columns[i]): hdr2.sectionSize(i) for i in vis2}
        last_name = str(df2.columns[vis2[-1]])
        vp_w = tblg.viewport().width()
        total = sum(widths.values())
        print(f"    viewport={vp_w}px · total kolom={total}px · kolom "
              f"terakhir '{last_name}'={widths[last_name]}px")
        others = sorted(widths.values())[:-1]
        max_other = others[-1] if others else 0
        check(f"kolom terakhir '{last_name}' TIDAK menyerap surplus ekstrem",
              widths[last_name] <= max(220, 2.2 * max_other),
              f"terakhir={widths[last_name]}px vs max lainnya={max_other}px "
              f"(viewport={vp_w})")

    # ---------- P4: Info Config ----------
    print("\n[P4] Config — tabel Info nilai JSON: tooltip nilai penuh")
    win._go_tab("config")
    pump(app, 40)
    from src.ui_qt.views.config_view import ConfigViewQt
    cfgs = win.findChildren(ConfigViewQt)
    if cfgs:
        info = cfgs[0]._info
        im = info.model_()
        idf = im.dataframe
        check("kolom Nilai ada di tabel Info", "Nilai" in list(idf.columns))
        tip_ok = "__iid" in list(idf.columns)
        check("__iid (kunci tooltip baris) ada di tabel Info", tip_ok,
              f"kolom={list(idf.columns)}")
    else:
        check("ConfigViewQt ditemukan", False)

    print(f"\n==== PROBE: {PASS} PASS · {FAIL} FAIL ====")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
