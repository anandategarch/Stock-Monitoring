"""tools/screenshot_filter_column.py — BUKTI VISUAL v3.23.9.

Screenshot bukti master task v3.23.9 (filter ⧩ Deviasi GR/PCS +
visibilitas kolom). Skenario wajib task Phase 5:
1.  Deviasi GR SEBELUM filter (termuat penuh).
2.  Deviasi GR SESUDAH filter Resto (tabel tersaring + funnel aktif).
3.  Deviasi GR saat filter DIBUKA KEMBALI (popup menawarkan SEMUA
    nilai — bukti fix P0: nilai lain tidak lenyap).
4-6. Deviasi PCS tiga skenario yang sama (multi-satuan).
7.  Filter multi-kolom (Resto + Satuan di PCS) — popup Satuan dibuka
    ulang mengikuti Resto tetapi tidak filter Satuan sendiri.
8.  Popup kondisi 0 baris (empty-state: nilai terpilih dipertahankan
    dgn count 0 'tersembunyi', populasi kosong — bukan reset diam-diam).
9.  Semua kolom aktif ('Tampilkan semua kolom' via menu ◱ Kolom
    generik) — __iid/__fp tetap tersembunyi.
10. Rank TERLIHAT + Dev to BOM% TERLIHAT (close-up @1024 — kolom
    analisis tak pernah auto-hidden).
11. Menu ◱ Kolom TERBUKA setelah resize sempit + zoom (status centang
    == visibilitas aktual).
12. Footer indikator 'N kolom disembunyikan otomatis'.

Pemakaian:
    QT_QPA_PLATFORM=offscreen python tools/screenshot_filter_column.py \
        --out /tmp/ui-filter-column-v3.23.9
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
    ap.add_argument("--out", default="/tmp/ui-filter-column-v3.23.9")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    tmpdir = Path(tempfile.mkdtemp(prefix="shot_filter_col_"))
    import src.business.followup as _bfu
    _bfu._BASE = tmpdir
    import src.ui_qt.views.config_view as _cvmod
    _orig_cfg = _cvmod.config_path

    # v3.23.9 — dataset SINTETIS multi-resto (12 resto × 20 barang ×
    # 5 satuan) — bukti visual "popup menawarkan SEMUA nilai" butuh
    # populasi multi-nilai (mock pipeline hanya 1 resto GR → tak
    # diskriminatif). Jalur set_dataset = jalur produksi.
    from benchmarks import synth_data as sd
    a1, _npairs = sd.make_big_append1(12, 20)
    restos_syn = sorted(a1["NAMA RESTO"].unique())
    a1.loc[a1["NAMA RESTO"] == restos_syn[0], "NAMA RESTO"] = "R-ALPHA"
    a1.loc[a1["NAMA RESTO"] == restos_syn[1], "NAMA RESTO"] = "R-BETA"
    a1.loc[a1["NAMA RESTO"] == restos_syn[2], "NAMA RESTO"] = "R-GAMMA"
    a1.loc[a1["NAMA RESTO"] == "R-ALPHA", "SATUAN"] = "PCS"
    a1.loc[a1["NAMA RESTO"] == "R-BETA", "SATUAN"] = "BOTOL"
    a1.loc[a1["NAMA RESTO"] == "R-GAMMA", "SATUAN"] = "GR "

    from src.ui_qt.app import MainWindow
    from src.ui_qt.theme import QSS
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setStyleSheet(QSS)

    win = MainWindow()
    win.resize(1366, 768)
    win._zoom.set_level(100)
    win.show()
    spin(app, 60)
    import pandas as _pd
    win.ctx.set_dataset(a1, _pd.DataFrame(), _pd.DataFrame(), None)
    wait_until(app, lambda: (
        not bool(getattr(win.ctx, "_deferred", None))
        and not any(getattr(v, "_busy", False)
                    for v in win._views.values())))

    from src.ui_qt.widgets import _HeaderFilterMenu
    n = 0

    def shot(widget, name: str) -> None:
        nonlocal n
        p = out / name
        widget.grab().save(str(p))
        n += 1
        print(f"[shot] {p}")

    def settled(dev, timeout: float = 60.0) -> None:
        wait_until(app, lambda: (
            not dev._busy and not getattr(dev, "_pending", False)
            and not bool(getattr(win.ctx, "_deferred", None))),
            timeout=timeout)

    def popup_shot(dev, col_name: str, name: str) -> None:
        tbl = dev._table
        dfc = list(tbl.model_().dataframe.columns)
        if col_name not in dfc:
            print(f"[skip] {name}: kolom {col_name} absen")
            return
        menu = _HeaderFilterMenu(tbl, dfc.index(col_name))
        menu.adjustSize()
        menu.show()
        spin(app, 20)
        shot(menu, name)
        menu.close()
        spin(app, 10)

    # ==============================================================
    # 1-3: Deviasi GR — sebelum / sesudah filter / popup dibuka ulang
    # ==============================================================
    win._go_tab("dev_gr")
    spin(app, 60)
    dev = win._views["dev_gr"]
    settled(dev)
    shot(dev, "01-deviasi-gr-sebelum-filter.png")

    restos = sorted(dev._table.model_().dataframe["Resto"].astype(str)
                    .unique())
    if restos:
        pick = restos[0]
        dev._on_header_filter("Resto", [pick])
        settled(dev)
        shot(dev, "02-deviasi-gr-sesudah-filter-resto.png")
        popup_shot(dev, "Resto", "03-deviasi-gr-popup-reopen-lengkap.png")

    # 4-6: Deviasi PCS — skenario sama
    win._go_tab("dev_pcs")
    spin(app, 60)
    pcs = win._views["dev_pcs"]
    settled(pcs)
    shot(pcs, "04-deviasi-pcs-sebelum-filter.png")
    p_restos = sorted(pcs._table.model_().dataframe["Resto"].astype(str)
                      .unique())
    if p_restos:
        pcs._on_header_filter("Resto", [p_restos[0]])
        settled(pcs)
        shot(pcs, "05-deviasi-pcs-sesudah-filter-resto.png")
        popup_shot(pcs, "Resto", "06-deviasi-pcs-popup-reopen-lengkap.png")

    # 7: multi-kolom — popup Satuan dibuka ulang (ikuti Resto,
    #    bukan filter Satuan sendiri)
    if p_restos:
        sats = sorted(pcs._table.model_().dataframe["Satuan"].astype(str)
                      .unique())
        if len(sats) > 1:
            pcs._on_header_filter("Satuan", [sats[0]])
            settled(pcs)
            popup_shot(pcs, "Satuan",
                       "07-pcs-multikolom-popup-satuan-reopen.png")

    # 8: popup kondisi 0 baris (empty-state + nilai terpilih 0-count)
    win._go_tab("dev_gr")
    spin(app, 40)
    settled(dev)
    if restos:
        dev._on_header_filter("Resto", [])
        settled(dev)
        shot(dev, "08-deviasi-gr-nol-baris-footer.png")
        popup_shot(dev, "Resto", "08b-popup-nol-baris-tak-reset.png")

    # ==============================================================
    # 9-12: kolom — semua aktif, Rank/DevBOM close-up, menu kolom,
    #       footer indikator
    # ==============================================================
    dev._reset_filter()
    settled(dev)
    tbl = dev._table
    model = tbl.model_()
    dfc = list(model.dataframe.columns)
    # Tampilkan semua kolom (jalur menu generik — tanpa popup blocking:
    # pakai _apply_column_menu_choice langsung, persis pilihan menu)
    from PySide6.QtWidgets import QMenu
    m = QMenu()
    acts = tbl._column_menu_actions(m)
    act_all = m.addAction("Tampilkan semua kolom")
    tbl._apply_column_menu_choice(act_all, act_all, None, {})
    spin(app, 40)
    shot(dev, "09-deviasi-gr-semua-kolom-aktif.png")

    # resize sempit + zoom — menu kolom TERBUKA (status = aktual)
    win.resize(1024, 700)
    spin(app, 120)
    settled(dev)
    tbl._user_cols = None
    tbl._auto_columns()
    spin(app, 40)
    shot(dev, "10-deviasi-gr-1024-footer-indikator.png")
    # close-up area Rank & Dev to BOM% (crop kanan-tengah tabel)
    pix = dev.grab()
    crop = pix.copy(0, 0, pix.width(), 240).scaledToWidth(pix.width() * 2)
    crop.save(str(out / "11-deviasi-gr-rank-devbom-closeup-x2.png"))
    n += 1
    print(f"[shot] {out / '11-deviasi-gr-rank-devbom-closeup-x2.png'}")
    # menu kolom generik terbuka (dirender via grab — offscreen)
    menu = QMenu(win)
    tbl._column_menu_actions(menu)
    menu.addSeparator()
    menu.addAction("↺ Otomatis (responsive layar sempit)")
    menu.adjustSize()
    menu.show()
    spin(app, 20)
    shot(menu, "12-menu-kolom-setelah-resize-zoom.png")
    menu.close()

    # kembali ke geometry normal
    win.resize(1366, 768)
    spin(app, 60)

    print(f"\nSELESAI: {n} screenshot → {out}")
    print("[bukti-teks] Rank visible:",
          "Rank" in tbl.visible_column_names(),
          "· Dev to BOM% visible:",
          "Dev to BOM%" in tbl.visible_column_names(),
          "· __iid hidden:",
          tbl.isColumnHidden(dfc.index("__iid")) if "__iid" in dfc
          else "n/a")
    _cvmod.config_path = _orig_cfg
    return 0


if __name__ == "__main__":
    sys.exit(main())
