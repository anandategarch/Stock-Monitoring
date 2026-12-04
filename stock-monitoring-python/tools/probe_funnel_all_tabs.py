#!/usr/bin/env python3
"""tools/probe_funnel_all_tabs.py — PROBE REPRODUKSI v3.23.10.

Keluhan user: "filter header pada semua tab tidak bisa diklik".

Probe menguji JALUR KLIK NYATA (bukan membangun popup manual):
  QApplication.sendEvent(header.viewport(), QMouseEvent(press/release))
  — pola terverifikasi v3.23.8: QTest.mouse* offscreen tak terkirim ke
  child widget; event ke viewport header DITERUSKAN ke handler
  FilterHeader (QHeaderView = QAbstractScrollArea).

Per tab (dev_gr, dev_pcs, radar, in_selisih, nominal×3, followup,
rincian, pivot×2) × per kolom funnel:
  1. ukuran seksi (gerbang _HF_MIN_SECTION=44)
  2. press+release di TENGAH ZONA FUNNEL (kanan-dalam sel)
  3. popup nyata terbuka? (bukan dibangun manual)
  4. popup MASIH terbuka setelah 200ms? (tidak menghilang instan)
  5. jumlah item popup + provider (values_fn vs fallback df)
  6. Esc menutup popup.

Skenario lanjutan (dev_gr): centang nilai via klik item nyata → klik
"Selesai ✓" nyata → hasil tabel berubah → buka ulang popup → nilai
alternatif tetap tersedia.

Jalankan (Xvfb):  DISPLAY=:61 python tools/probe_funnel_all_tabs.py
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "xcb")

import shutil
import tempfile

import pandas as pd

_PASS = 0
_FAIL = 0
_INFO: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    global _PASS, _FAIL
    mark = "PASS" if ok else "FAIL"
    print(f"  [{mark}] {name}" + (f" — {detail}" if detail else ""))
    if ok:
        _PASS += 1
    else:
        _FAIL += 1
    return ok


def info(msg: str) -> None:
    _INFO.append(msg)
    print(f"  [ .. ] {msg}")


def main() -> int:
    from PySide6.QtCore import QEvent, QEventLoop, QPointF, Qt, QTimer
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication, QPushButton

    QApplication.instance() or QApplication(sys.argv[:1])

    import src.ui.followup as _fu
    _fu._BASE = Path(tempfile.gettempdir()) / "probe_fu_v32310"
    if _fu._BASE.exists():
        shutil.rmtree(_fu._BASE, ignore_errors=True)
    _fu._BASE.mkdir(parents=True, exist_ok=True)

    from benchmarks import synth_data as sd
    from src.ui_qt.app import MainWindow
    from src.ui_qt.widgets import _HeaderFilterMenu

    print("=" * 64)
    print("  PROBE FUNNEL SEMUA TAB — jalur klik nyata (v3.23.10)")
    print("=" * 64)

    df, _n_pairs = sd.make_big_append1(12, 20)
    restos = sorted(df["NAMA RESTO"].unique())
    df.loc[df["NAMA RESTO"] == restos[0], "NAMA RESTO"] = "R-ALPHA"
    df.loc[df["NAMA RESTO"] == restos[1], "NAMA RESTO"] = "R-BETA"
    win = MainWindow()
    win.show()
    win.resize(1366, 800)

    def pump(ms: int = 15) -> None:
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def wait_settled(dev, timeout: float = 60.0, data=None) -> bool:
        t0 = time.perf_counter()
        while (dev._busy or getattr(dev, "_pending", False)
               or (data is not None and dev.engine.data is not data)
               or bool(getattr(win.ctx, "_deferred", None))):
            pump(15)
            if time.perf_counter() - t0 > timeout:
                return False
        pump(30)
        return not dev._busy and not getattr(dev, "_pending", False)

    win.ctx.set_dataset(df, pd.DataFrame(), pd.DataFrame(), None)
    dev = win._views["dev_gr"]
    pcs = win._views["dev_pcs"]
    check("render awal GR+PCS selesai",
          wait_settled(dev) and wait_settled(pcs))

    # Seed Follow Up via jalur user (centang ✓ baris pertama GR)
    win._go_tab("dev_gr")
    pump(60)
    model = dev._table.model_()
    df_dev = model.dataframe
    col_check = list(df_dev.columns).index("✓")
    model.setData(model.index(0, col_check), Qt.CheckState.Checked,
                  Qt.ItemDataRole.CheckStateRole)
    pump(120)

    # ----------------------------------------------------------------
    # Helper klik nyata pada funnel di header tabel
    # ----------------------------------------------------------------
    def click_funnel(table, logical, delay_ms: int = 0):
        """Press+release nyata di tengah zona funnel header.

        Return (opened, popup, stayed_open, detail)."""
        hdr = table.horizontalHeader()
        vp = hdr.viewport()
        size = hdr.sectionSize(logical)
        zone_px = max(16, round(20 * 1.0))
        zx = hdr.sectionViewportPosition(logical) + size - zone_px
        cx = int(zx + zone_px * 0.5)
        cy = int(hdr.height() * 0.55)
        pt = QPointF(cx, cy)
        gpt = QPointF(hdr.mapToGlobal(pt.toPoint()))
        btn = Qt.MouseButton.LeftButton
        mod = Qt.KeyboardModifier.NoModifier
        press = QMouseEvent(QEvent.Type.MouseButtonPress, pt, gpt,
                            btn, btn, mod)
        QApplication.sendEvent(vp, press)
        if delay_ms:
            pump(delay_ms)
        rel = QMouseEvent(QEvent.Type.MouseButtonRelease, pt, gpt,
                          btn, Qt.MouseButton.NoButton, mod)
        QApplication.sendEvent(vp, rel)
        pump(30)
        pop = None
        for w in QApplication.topLevelWidgets():
            if isinstance(w, _HeaderFilterMenu) and w.isVisible():
                pop = w
                break
        opened = pop is not None
        stayed = False
        n_items = -1
        if opened:
            pump(200)
            stayed = pop.isVisible()
            n_items = pop._list.count()
        detail = (f"size={size} zone@x{int(zx)}..{int(zx + zone_px)} "
                  f"click@({cx},{cy})")
        return opened, pop, stayed, n_items, detail

    def click_list_item(pop, i: int) -> None:
        """Klik NYATA pada indikator checkbox item ke-i (rect dari
        style SE_ItemViewItemCheckIndicator — klik area TEKS tidak
        men-toggle centang di item view Qt)."""
        from PySide6.QtWidgets import QStyle, QStyleOptionViewItem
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
        gpt = QPointF(lst.mapToGlobal(ind.center()))
        btn = Qt.MouseButton.LeftButton
        mod = Qt.KeyboardModifier.NoModifier
        for typ, ob in ((QEvent.Type.MouseButtonPress, btn),
                        (QEvent.Type.MouseButtonRelease,
                         Qt.MouseButton.NoButton)):
            QApplication.sendEvent(
                lst.viewport(),
                QMouseEvent(typ, pt, gpt, btn, ob, mod))
            pump(8)

    def esc_close(pop) -> bool:
        from PySide6.QtGui import QKeyEvent
        ev = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape,
                       Qt.KeyboardModifier.NoModifier)
        QApplication.sendEvent(pop, ev)
        pump(30)
        return not pop.isVisible()

    def probe_table(label: str, table) -> list[str]:
        """Probe semua kolom funnel pada satu tabel. Return list gagal."""
        fails: list[str] = []
        if table is None:
            info(f"{label}: tabel None — LEWATI")
            return fails
        cols = [table.model().column_name(i)
                for i in range(table.model().columnCount())]
        funnels = [c for c in cols if c in getattr(table, "_hf_cols", set())]
        if not funnels:
            info(f"{label}: TIDAK ADA kolom funnel "
                 f"(setup={bool(getattr(table, '_hf_cols', None))})")
            return fails
        has_provider = getattr(table, "_hf_values_fn", None) is not None
        info(f"{label}: {len(funnels)} kolom funnel, "
             f"provider={'YA' if has_provider else 'TIDAK (fallback df)'}")
        for name in funnels:
            logical = cols.index(name)
            if table.isColumnHidden(logical):
                info(f"{label}/{name}: kolom tersembunyi — lewati")
                continue
            opened, pop, stayed, n_items, detail = click_funnel(
                table, logical)
            ok = opened and stayed
            check(f"{label} ⧩ {name}: popup terbuka & bertahan", ok,
                  f"open={opened} stayed={stayed} items={n_items} · {detail}")
            if not ok:
                fails.append(f"{label}/{name}")
            if opened:
                esc_close(pop)
                pop.deleteLater()
        return fails

    # ----------------------------------------------------------------
    # Per-tab probes (aktivasi tab dulu supaya fit jalan)
    # ----------------------------------------------------------------
    all_fails: dict[str, list[str]] = {}

    def go(key: str) -> None:
        win._go_tab(key)
        pump(120)

    go("dev_gr");  wait_settled(dev)
    all_fails["dev_gr"] = probe_table("dev_gr", dev._table)
    go("dev_pcs");  wait_settled(pcs)
    all_fails["dev_pcs"] = probe_table("dev_pcs", pcs._table)
    go("radar")
    radar = win._views["radar"]
    pump(200)
    all_fails["radar"] = probe_table("radar", radar._table)
    go("in_selisih")
    pump(200)
    all_fails["in_selisih"] = probe_table(
        "in_selisih", win._views["in_selisih"]._table)
    go("nominal")
    nom = win._views["nominal"]
    pump(200)
    f: list[str] = []
    f += probe_table("nominal/t1", nom._tbl1)
    nom._tabs.setCurrentIndex(1); pump(120)
    f += probe_table("nominal/t2", nom._tbl2)
    nom._tabs.setCurrentIndex(2); pump(120)
    f += probe_table("nominal/t3", nom._tbl3)
    all_fails["nominal"] = f
    go("followup")
    pump(200)
    all_fails["followup"] = probe_table(
        "followup", win._views["followup"]._table)
    go("rincian")
    pump(200)
    all_fails["rincian"] = probe_table(
        "rincian", win._views["rincian"]._table)
    go("pivot")
    pv = win._views["pivot"]
    pump(300)
    all_fails["pivot"] = (probe_table("pivot/name", pv._tbl_name)
                          + probe_table("pivot/main", pv._tbl_main))

    # ----------------------------------------------------------------
    # Skenario E2E dev_gr: klik nyata → centang → Selesai → hasil
    # ----------------------------------------------------------------
    print("\n  --- Skenario E2E dev_gr (klik nyata penuh) ---")
    go("dev_gr")
    wait_settled(dev)
    tbl = dev._table
    cols = [tbl.model().column_name(i)
            for i in range(tbl.model().columnCount())]
    logical = cols.index("Resto")
    opened, pop, _stayed, _n_items, detail = click_funnel(tbl, logical)
    check("E2E: popup Resto terbuka via klik", opened, detail)
    if opened:
        # centang HANYA satu resto (uncheck sisanya) via klik indikator nyata
        target = None
        for i in range(pop._list.count()):
            it = pop._list.item(i)
            if it.text().startswith("R-ALPHA"):
                target = i
                break
        if target is None:
            # pilih item ke-2 apa adanya
            target = 1 if pop._list.count() > 1 else 0
        n_before = len(tbl.model_().dataframe)
        # uncheck semua dulu (kecuali target) via klik centang nyata
        for i in range(pop._list.count()):
            if i == target:
                continue
            it = pop._list.item(i)
            if it.checkState() == Qt.CheckState.Checked:
                click_list_item(pop, i)
        check("E2E: seleksi dikunci 1 resto",
              pop._list.item(target).checkState() == Qt.CheckState.Checked
              and sum(1 for i in range(pop._list.count())
                      if pop._list.item(i).checkState()
                      == Qt.CheckState.Checked) == 1)
        # klik Selesai nyata
        ok_btn: QPushButton | None = None
        for w in pop.findChildren(QPushButton):
            if w.text().startswith("Selesai"):
                ok_btn = w
                break
        if ok_btn:
            bpt = QPointF(ok_btn.rect().center())
            bg = QPointF(ok_btn.mapToGlobal(ok_btn.rect().center()))
            ev = QMouseEvent(QEvent.Type.MouseButtonPress, bpt, bg,
                             Qt.MouseButton.LeftButton,
                             Qt.MouseButton.LeftButton,
                             Qt.KeyboardModifier.NoModifier)
            QApplication.sendEvent(ok_btn, ev)
            ev = QMouseEvent(QEvent.Type.MouseButtonRelease, bpt, bg,
                             Qt.MouseButton.LeftButton,
                             Qt.MouseButton.NoButton,
                             Qt.KeyboardModifier.NoModifier)
            QApplication.sendEvent(ok_btn, ev)
            pump(30)
        wait_settled(dev)
        n_after = len(tbl.model_().dataframe)
        check("E2E: hasil tabel BERUBAH oleh seleksi",
              n_after < n_before and n_after > 0,
              f"{n_before} → {n_after} baris")
        # buka ulang popup: nilai alternatif tetap tersedia?
        opened2, pop2, stayed2, n2, _ = click_funnel(tbl, logical)
        check("E2E: popup bisa dibuka ulang", opened2 and stayed2,
              f"items={n2}")
        if opened2:
            n_checked = sum(1 for i in range(pop2._list.count())
                             if pop2._list.item(i).checkState()
                             == Qt.CheckState.Checked)
            check("E2E: nilai alternatif TETAP tersedia (tidak lenyap)",
                  n2 > 1 and n_checked == 1,
                  f"total={n2} tercentang={n_checked}")
            esc_close(pop2)
            try:
                pop2.deleteLater()
            except RuntimeError:
                pass
        try:
            pop.deleteLater()
        except RuntimeError:
            pass

    # ----------------------------------------------------------------
    print("\n" + "=" * 64)
    total = sum(len(v) for v in all_fails.values())
    print(f"  RINGKASAN: {_PASS} PASS · {_FAIL} FAIL · tab-gagal={total}")
    for k, v in all_fails.items():
        if v:
            print(f"    ✗ {k}: {', '.join(v)}")
    print("=" * 64)
    win.close()
    pump(50)
    return 1 if (_FAIL or total) else 0


if __name__ == "__main__":
    sys.exit(main())
