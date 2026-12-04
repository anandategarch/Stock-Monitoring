"""tools/screenshot_v32310.py — BUKTI VISUAL v3.23.10 (jalur klik NYATA).

Screenshot bukti task v3.23.10 — SEMUA popup dibuka lewat JALUR KLIK
NYATA (sendEvent press+release ke viewport header pada zona funnel —
BUKAN membangun popup secara manual), centang item lewat klik INDIKATOR
checkbox, "Selesai ✓" lewat klik tombol nyata:

1.  Deviasi GR — funnel Resto popup TERBUKA via klik nyata (daftar
    nilai + jumlah + tombol) & BERTAHAN (bukti fix GC P0).
2.  Deviasi GR — pasca Selesai nyata (1 resto dipilih): tabel
    tersaring + funnel aktif (merah).
3.  Deviasi GR — popup DIBUKA KEMBALI via klik nyata: alternatif
    nilai TETAP tersedia (bukti provider AutoFilter Excel).
4.  Radar — funnel Resto popup via klik nyata (provider view non-
    deviasi).
5.  Rekap Selisih IN — funnel Resto popup via klik nyata.
6.  Deviasi GR — separator grup BERWARNA (close-up; bandingkan zebra).
7.  Deviasi GR — baris aktif TERSIRAM setelah klik sel nyata + sel
    terpilih (teal seleksi) — caption menjelaskan Ctrl+C = 1 sel.
8.  Deviasi GR — header kolom IN amber (In_24/25/26 saat H=25)
    berdampingan kolom SO default (close-up).
9.  Deviasi GR — menu ◱ Kolom terbuka: 'Dev. Bulan Lalu' TIDAK
    tercentang (default), lainnya tercentang.
10. Deviasi GR — footer: catatan default-hidden + auto-hidden.

Pemakaian:
    QT_QPA_PLATFORM=offscreen python tools/screenshot_v32310.py \
        --out /tmp/ui-v3.23.10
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


def _shots(outdir: Path) -> int:
    import time

    import pandas as pd
    from PySide6.QtCore import QEvent, QEventLoop, QPointF, Qt, QTimer
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import (
        QApplication,
        QPushButton,
        QStyle,
        QStyleOptionViewItem,
    )

    QApplication.instance() or QApplication(sys.argv[:1])

    import shutil

    import src.business.followup as _bfu
    import src.ui.followup as _fu
    _fu._BASE = Path(tempfile.gettempdir()) / "ss_v32310"
    if _fu._BASE.exists():
        shutil.rmtree(_fu._BASE, ignore_errors=True)
    _fu._BASE.mkdir(parents=True, exist_ok=True)
    _bfu._BASE = _fu._BASE

    from benchmarks import synth_data as sd
    from src.ui_qt.app import MainWindow
    from src.ui_qt.widgets import _HeaderFilterMenu

    outdir.mkdir(parents=True, exist_ok=True)
    n = 0

    def save(widget, name: str, caption: str = "") -> None:
        nonlocal n
        n += 1
        widget.grab().save(str(outdir / f"{n:02d}_{name}.png"))
        print(f"  [{n:02d}] {name}.png — {caption}")

    df, _ = sd.make_big_append1(12, 20)
    restos = sorted(df["NAMA RESTO"].unique())
    df.loc[df["NAMA RESTO"] == restos[0], "NAMA RESTO"] = "R-ALPHA"
    df.loc[df["NAMA RESTO"] == restos[1], "NAMA RESTO"] = "R-BETA"
    df.loc[df["NAMA RESTO"] == "R-ALPHA", "SATUAN"] = "PCS"
    df.loc[df["NAMA RESTO"] == "R-BETA", "SATUAN"] = "BOTOL"
    if "SOURCE KIRIMAN" in df.columns:
        df.loc[df["NAMA RESTO"].isin(
            ["R-ALPHA", "R-BETA", restos[2]]), "SOURCE KIRIMAN"] = \
            "Eksternal"
    _pairs = df[["Nama Barang", "NAMA RESTO"]].drop_duplicates()
    _rs = [r for r in _pairs["NAMA RESTO"].unique() if r != "R-ALPHA"][:2]
    _p = pd.concat([_pairs[_pairs["NAMA RESTO"] == r].head(2)
                    for r in (["R-ALPHA"] + _rs)]).reset_index(drop=True)
    aud = pd.DataFrame({
        "Resto": _p["NAMA RESTO"].tolist(),
        "Tanggal": [24, 25, 25, 26, 24, 26],
        "Nama Item": _p["Nama Barang"].tolist(),
        "Hasil SO": [8.0, 6.5, 4.0, 7.0, 3.0, 5.5],
        "Qty BM Rekap": [10.0, 6.5, 4.0, 7.0, 3.0, 5.5],
        "Penerimaan Sistem": [9.5, 6.0, 4.0, 7.0, 3.0, 5.0],
        "Selisih Harian": [0.5, 0.5, 0.5, 0.0, 0.5, 0.5],
        "Saldo Kumulatif": [0.5, 1.0, 1.0, 1.0, 1.0, 1.5],
        "Status Analisis Audit": ["SELISIH", "SELISIH", "SISTEM",
                                  "SISTEM", "SISTEM", "SELISIH"],
        "Detail & Catatan Audit": ["c-a", "c-b", "", "", "", "c-c"],
    })
    audit_result = {"df": aud, "df_bulan_ini": aud, "harga_map": {},
                    "konversi_map": {}, "saldo_sistem_map": {}}

    win = MainWindow()
    win.show()
    win.resize(1366, 800)

    def pump(ms: int = 15) -> None:
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def wait_view(v, timeout: float = 60.0) -> bool:
        t0 = time.perf_counter()
        while (getattr(v, "_busy", False)
               or getattr(v, "_pending", False)
               or bool(getattr(win.ctx, "_deferred", None))):
            pump(15)
            if time.perf_counter() - t0 > timeout:
                return False
        pump(40)
        return True

    win.ctx.set_dataset(df, pd.DataFrame(), pd.DataFrame(), audit_result)
    dev = win._views["dev_gr"]
    wait_view(dev)
    win._go_tab("dev_gr")
    pump(150)
    wait_view(dev)

    tbl = dev._table
    m = tbl.model_()
    cols = list(m.dataframe.columns)
    logical_resto = cols.index("Resto")

    def click_funnel(table, logical):
        hdr = table.horizontalHeader()
        vp = hdr.viewport()
        size = hdr.sectionSize(logical)
        zone = max(16, 20)
        zx = hdr.sectionViewportPosition(logical) + size - zone
        pt = QPointF(int(zx + zone * 0.5), int(hdr.height() * 0.55))
        g = QPointF(hdr.mapToGlobal(pt.toPoint()))
        btn = Qt.MouseButton.LeftButton
        for typ, ob in ((QEvent.Type.MouseButtonPress, btn),
                        (QEvent.Type.MouseButtonRelease,
                         Qt.MouseButton.NoButton)):
            QApplication.sendEvent(
                vp, QMouseEvent(typ, pt, g, btn, ob,
                                Qt.KeyboardModifier.NoModifier))
        pump(50)
        return next((w for w in QApplication.topLevelWidgets()
                     if isinstance(w, _HeaderFilterMenu) and w.isVisible()),
                    None)

    def click_list_item(pop, i: int) -> None:
        lst = pop._list
        it = lst.item(i)
        opt = QStyleOptionViewItem()
        opt.rect = lst.visualItemRect(it)
        opt.index = lst.model().index(i, 0)
        opt.widget = lst
        ind = lst.style().subElementRect(
            QStyle.SubElement.SE_ItemViewItemCheckIndicator, opt, lst)
        if not ind.isValid() or ind.width() < 2:
            r = opt.rect
            ind = r.adjusted(2, 2, 2 - r.width() + 16, 2 - r.height() + 16)
        pt = QPointF(ind.center())
        g = QPointF(lst.mapToGlobal(ind.center()))
        for typ, ob in ((QEvent.Type.MouseButtonPress,
                         Qt.MouseButton.LeftButton),
                        (QEvent.Type.MouseButtonRelease,
                         Qt.MouseButton.NoButton)):
            QApplication.sendEvent(
                lst.viewport(),
                QMouseEvent(typ, pt, g, Qt.MouseButton.LeftButton, ob,
                            Qt.KeyboardModifier.NoModifier))
            pump(6)

    def click_btn(pop, prefix: str) -> None:
        b = next((w for w in pop.findChildren(QPushButton)
                  if w.text().startswith(prefix)), None)
        if b is None:
            return
        pt = QPointF(b.rect().center())
        g = QPointF(b.mapToGlobal(b.rect().center()))
        for typ, ob in ((QEvent.Type.MouseButtonPress,
                         Qt.MouseButton.LeftButton),
                        (QEvent.Type.MouseButtonRelease,
                         Qt.MouseButton.NoButton)):
            QApplication.sendEvent(
                b, QMouseEvent(typ, pt, g, Qt.MouseButton.LeftButton, ob,
                               Qt.KeyboardModifier.NoModifier))
        pump(25)

    # --- 1: popup terbuka via klik nyata -----------------------------
    pop = click_funnel(tbl, logical_resto)
    assert pop is not None, "popup funnel harus terbuka via klik nyata"
    pump(250)   # bukti BERTAHAN (bug GC dulu lenyap <1 frame)
    save(pop, "dev_gr_popup_klik_nyata",
         "popup Resto terbuka via klik funnel nyata & bertahan "
         f"({pop._list.count()} nilai + jumlah)")
    # --- 2: kunci 1 resto → Selesai nyata ----------------------------
    for i in range(1, pop._list.count()):
        if pop._list.item(i).checkState() == Qt.CheckState.Checked:
            click_list_item(pop, i)
    click_btn(pop, "Selesai")
    wait_view(dev)
    save(win, "dev_gr_tersaring_selesai_nyata",
         "tabel tersaring pasca klik indikator + Selesai nyata "
         f"({len(m.dataframe)} baris; funnel aktif merah)")
    # --- 3: buka ulang — alternatif tetap tersedia -------------------
    pop2 = click_funnel(tbl, logical_resto)
    assert pop2 is not None
    pump(200)
    n_chk = sum(1 for i in range(pop2._list.count())
                if pop2._list.item(i).checkState()
                == Qt.CheckState.Checked)
    save(pop2, "dev_gr_popup_reopen_alternatif",
         f"popup dibuka ulang via klik: {pop2._list.count()} nilai TETAP "
         f"tersedia ({n_chk} tercentang) — nilai tak lenyap")
    from PySide6.QtGui import QKeyEvent
    QApplication.sendEvent(
        pop2, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape,
                        Qt.KeyboardModifier.NoModifier))
    pump(30)
    dev._reset_filter()
    wait_view(dev)

    # --- 4: radar popup via klik nyata -------------------------------
    win._go_tab("radar")
    pump(300)
    radar = win._views["radar"]
    r_cols = list(radar._table.model_().dataframe.columns)
    pop3 = click_funnel(radar._table, r_cols.index("Resto"))
    if pop3 is not None:
        pump(200)
        save(pop3, "radar_popup_klik_nyata",
             f"popup Radar (provider view non-deviasi) — "
             f"{pop3._list.count()} nilai")
        QApplication.sendEvent(
            pop3, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape,
                            Qt.KeyboardModifier.NoModifier))
        pump(30)

    # --- 5: Rekap Selisih IN popup via klik nyata --------------------
    win._go_tab("in_selisih")
    pump(300)
    isv = win._views["in_selisih"]
    wait_view(isv)
    i_cols = list(isv._table.model_().dataframe.columns)
    pop4 = click_funnel(isv._table, i_cols.index("Resto"))
    if pop4 is not None:
        pump(200)
        save(pop4, "in_selisih_popup_klik_nyata",
             f"popup Rekap Selisih IN — {pop4._list.count()} nilai "
             "(provider replay rentang tanggal + ⧩ lain)")
        QApplication.sendEvent(
            pop4, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape,
                            Qt.KeyboardModifier.NoModifier))
        pump(30)

    # --- 6: separator grup berwarna (close-up) -----------------------
    win._go_tab("dev_gr")
    wait_view(dev)
    pump(150)
    sep_rows = [r for r in range(m.rowCount()) if m.is_separator(r)]
    if sep_rows:
        tbl.scrollTo(m.index(max(0, sep_rows[0] - 1), 0))
        pump(80)
        save(tbl, "separator_grup_berwarna",
             f"baris separator antar grup 'Nama Barang' berwarna "
             f"({len(sep_rows)} separator) — beda dari latar putih/zebra")

    # --- 7: baris aktif + copy per-sel --------------------------------
    c_dev = cols.index("Deviasi")
    rect = tbl.visualRect(m.index(3, c_dev))
    pt = QPointF(rect.center())
    g = QPointF(tbl.mapToGlobal(rect.center()))
    for typ, ob in ((QEvent.Type.MouseButtonPress,
                     Qt.MouseButton.LeftButton),
                    (QEvent.Type.MouseButtonRelease,
                     Qt.MouseButton.NoButton)):
        QApplication.sendEvent(
            tbl.viewport(),
            QMouseEvent(typ, pt, g, Qt.MouseButton.LeftButton, ob,
                        Qt.KeyboardModifier.NoModifier))
    pump(100)
    save(tbl, "baris_aktif_dan_sel_terpilih",
         "klik sel → seluruh baris aktif tersiram teal muda; sel "
         "terpilih tetap seleksi — Ctrl+C menyalin NILAI SEL saja "
         f"({m.text_at(3, c_dev)!r})")

    # --- 8: header kolom IN amber (close-up) --------------------------
    hdr = tbl.horizontalHeader()
    first = hdr.sectionViewportPosition(cols.index("SO_H-1"))
    tbl.horizontalScrollBar().setValue(max(0, first - 40))
    pump(80)
    save(hdr, "header_in_amber",
         "kolom In_24/In_25/In_26 (In_H-1/H/H+1, Tanggal H=25) amber — "
         "penanda kolom IN; kolom SO tetap default")

    # --- 9+10: menu Kolom via KLIK TOMBOL NYATA ------------------------
    # open_column_menu memakai menu.exec (modal loop BLOCKING) — foto
    # diambil dari QTimer yang jalan DI DALAM loop modal exec (timer
    # diproses oleh event loop exec), lalu menu ditutup via Esc nyata.
    # Jalur tetap 100% klik nyata: tombol ◱ Kolom diklik sungguhan.
    from PySide6.QtGui import QKeyEvent as _QKE
    from PySide6.QtWidgets import QMenu as _QMenu
    col_btn = None
    for b in dev.findChildren(QPushButton):
        if "Kolom" in b.text():
            col_btn = b
            break
    if col_btn is not None:

        def _shot_menu_inside_exec() -> None:
            for w in QApplication.topLevelWidgets():
                if isinstance(w, _QMenu) and w.isVisible():
                    try:
                        n_chk = sum(
                            1 for a in w.actions()
                            if a.isCheckable() and a.isChecked())
                        dev_bul = next(
                            (a for a in w.actions()
                             if a.text() == "Dev. Bulan Lalu"), None)
                        dev_bul_on = (dev_bul.isChecked()
                                      if dev_bul is not None else None)
                    except Exception:
                        n_chk = dev_bul_on = None
                    save(w, "menu_kolom_default",
                         f"menu ◱ Kolom terbuka via KLIK TOMBOL nyata — "
                         f"'Dev. Bulan Lalu' tercentang={dev_bul_on} "
                         f"(default mati), {n_chk} kolom aktif")
                    QApplication.sendEvent(
                        w, _QKE(QEvent.Type.KeyPress,
                                Qt.Key.Key_Escape,
                                Qt.KeyboardModifier.NoModifier))
                    return

        QTimer.singleShot(400, _shot_menu_inside_exec)
        click_pt = QPointF(col_btn.rect().center())
        click_g = QPointF(col_btn.mapToGlobal(col_btn.rect().center()))
        for typ, ob in ((QEvent.Type.MouseButtonPress,
                         Qt.MouseButton.LeftButton),
                        (QEvent.Type.MouseButtonRelease,
                         Qt.MouseButton.NoButton)):
            QApplication.sendEvent(
                col_btn,
                QMouseEvent(typ, click_pt, click_g,
                            Qt.MouseButton.LeftButton, ob,
                            Qt.KeyboardModifier.NoModifier))
        pump(200)

    # --- 10: footer catatan --------------------------------------------
    save(dev, "footer_catatan_kolom",
         "footer: 'Dev. Bulan Lalu disembunyikan default (◱ Kolom)' + "
         "indikator auto-hidden responsif")

    win.close()
    pump(50)
    return n


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default="/tmp/ui-v3.23.10",
                    help="direktori output PNG")
    args = ap.parse_args()
    outdir = Path(args.out)
    print(f"[screenshot v3.23.10] output: {outdir}")
    n = _shots(outdir)
    print(f"[screenshot v3.23.10] {n} bukti visual tersimpan")
    return 0 if n >= 9 else 1


if __name__ == "__main__":
    sys.exit(main())
