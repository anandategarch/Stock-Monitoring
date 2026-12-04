"""tools/screenshot_header_ux.py — BUKTI VISUAL v3.23.8.

Screenshot bukti task v3.23.8 (header UX + separator grup + mode CEK):
1. Deviasi GR & PCS state TERMUAT (mock pipeline) @1366×768 z70 —
   bukti: tombol funnel ⧩ DI DALAM sel header (satu sel ala Excel,
   bukan strip terpisah), baris kosong pemisah antar grup Nama Barang,
   zebra per-grup, kolom CEK mode Lengkap (teks utuh).
2. Close-up strip header deviasi GR (crop atas tabel ×2 scale).
3. Menu filter ⧩ TERBUKA (popup daftar nilai + jumlah) — bukti klik
   funnel hidup (dibuka via _open_hf_menu langsung — offscreen tak
   bisa menampilkan popup sungguhan, jadi popup dirender via
   .grab() widget).
4. Kondisi kontrol: toggle CEK Ringkas vs Lengkap (label tombol).

Pemakaian:
    QT_QPA_PLATFORM=offscreen python tools/screenshot_header_ux.py \
        --out /tmp/ui-header-ux-v3.23.8
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

try:
    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()
except Exception:
    pass

from PySide6.QtWidgets import QApplication

from test_ui_layout import spin, wait_until


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/ui-header-ux-v3.23.8")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    tmpdir = Path(tempfile.mkdtemp(prefix="shot_header_ux_"))
    import src.business.followup as _bfu
    _bfu._BASE = tmpdir
    import src.ui_qt.views.config_view as _cvmod
    _orig_cfg = _cvmod.config_path

    from test_ui_qt import _build_mock_dataset
    mock_cfg = _build_mock_dataset(tmpdir)
    _cvmod.config_path = lambda: mock_cfg

    from src.main import run_pipeline
    a1, po, ind, aud = run_pipeline(
        config_path=str(mock_cfg), verbose=False)

    from src.ui_qt.app import MainWindow
    from src.ui_qt.theme import QSS
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setStyleSheet(QSS)

    win = MainWindow()
    win.resize(1366, 768)
    win._zoom.set_level(70)
    win.show()
    spin(app, 60)
    win.ctx.set_dataset(a1, po, ind, aud)
    wait_until(app, lambda: (
        not bool(getattr(win.ctx, "_deferred", None))
        and not any(getattr(v, "_busy", False)
                    for v in win._views.values())))

    n = 0
    for key, label in (("dev_gr", "deviasi-gr"),
                       ("dev_pcs", "deviasi-pcs")):
        win._go_tab(key)
        spin(app, 60)
        v = win._views[key]
        pix = v.grab()
        p = out / f"01-{label}-loaded-1366-z70.png"
        pix.save(str(p))
        n += 1
        print(f"[shot] {p} ({pix.width()}x{pix.height()})")

        # close-up header (crop 60px atas × skala 2)
        hdr_h = 64
        crop = pix.copy(0, 0, pix.width(), hdr_h).scaledToWidth(
            pix.width() * 2)
        p2 = out / f"02-{label}-header-closeup-x2.png"
        crop.save(str(p2))
        n += 1
        print(f"[shot] {p2}")

    # menu funnel terbuka (popup dirender langsung)
    from src.ui_qt.widgets import _HeaderFilterMenu
    win._go_tab("dev_gr")
    spin(app, 40)
    dev = win._views["dev_gr"]
    tbl = dev._table
    m = tbl.model_()
    dfc = list(m.dataframe.columns)
    for col_name in ("Resto", "Nama Barang"):
        if col_name in dfc:
            menu = _HeaderFilterMenu(tbl, dfc.index(col_name))
            menu.adjustSize()
            menu.show()
            spin(app, 20)
            pm = menu.grab()
            p3 = out / f"03-funnel-menu-{col_name.replace(' ', '_')}.png"
            pm.save(str(p3))
            menu.close()
            n += 1
            print(f"[shot] {p3} ({pm.width()}x{pm.height()})")

    # bukti tombol mode CEK (default Lengkap + toggle)
    btn = dev._btn_cek_mode
    print(f"[bukti] tombol CEK default: '{btn.text()}' "
          f"(harus 'CEK: Lengkap')")
    # close-up toolbar area filter deviasi (berisi tombol CEK)
    win._go_tab("dev_gr")
    spin(app, 30)
    pix = dev.grab()
    crop = pix.copy(0, 0, pix.width(), 120).scaledToWidth(pix.width() * 2)
    p4 = out / "04-deviasi-gr-toolbar-cek-lengkap.png"
    crop.save(str(p4))
    n += 1
    print(f"[shot] {p4}")

    print(f"\nSELESAI: {n} screenshot → {out}")
    _cvmod.config_path = _orig_cfg
    return 0


if __name__ == "__main__":
    sys.exit(main())
