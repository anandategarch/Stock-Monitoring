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
    import src.business.followup as _bfu
    _fu._BASE = Path(tempfile.gettempdir()) / "probe_fu_v32310"
    if _fu._BASE.exists():
        shutil.rmtree(_fu._BASE, ignore_errors=True)
    _fu._BASE.mkdir(parents=True, exist_ok=True)
    # v3.23.10 — ISOLASI SEBENARNYA (pola test_ui_qt v3.23.7-g):
    # AppContext memakai FollowUpStore BUSINESS — patch _fu._BASE saja
    # TIDAK menyentuhnya → centang ✓ probe menulis followup.json ke
    # REPO (terbukti: file stray pecah test_mock lokal — 'Follow Up
    # tree should render snapshot').
    _bfu._BASE = _fu._BASE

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
    # v3.23.10 — multi-satuan (parity deep test): R-ALPHA=PCS, R-BETA=
    # BOTOL utk tab PCS berdata; resto lain tetap GR.
    df.loc[df["NAMA RESTO"] == "R-ALPHA", "SATUAN"] = "PCS"
    df.loc[df["NAMA RESTO"] == "R-BETA", "SATUAN"] = "BOTOL"
    # v3.23.10 — engine Saldo Sistem Minus membuang pasangan ber-SOURCE
    # KIRIMAN 'Internal' (hanya Eksternal/Campuran/kosong tampil);
    # tandai 2 resto Eksternal supaya tab t3 berdata utk E2E provider.
    if "SOURCE KIRIMAN" in df.columns:
        df.loc[df["NAMA RESTO"].isin(
            ["R-ALPHA", "R-BETA", restos[2]]), "SOURCE KIRIMAN"] = "Eksternal"
    # v3.23.10 — Rincian PO sintetis (2 cabang × 3 PO × 2 item)
    po_df = pd.DataFrame({
        "Nomor #": [f"PO-{i:03d}" for i in range(1, 7)],
        "Tanggal": pd.to_datetime(
            ["2026-01-05", "2026-01-06", "2026-01-07",
             "2026-01-08", "2026-01-09", "2026-01-10"]),
        "Cabang PO": ["1370.R-ALPHA", "1370.R-ALPHA", "1370.R-ALPHA",
                      "9999.R-BETA", "9999.R-BETA", "7777.GAMMA"],
        "Status Pesanan Pembelian": ["Menunggu diproses", "Selesai",
                                     "Menunggu diproses", "Selesai",
                                     "Dibatalkan", "Selesai"],
        "Pemasok": ["PT Sumber", "PT Sumber", "CV Maju",
                    "PT Sumber", "CV Maju", "PT Sumber"],
        "Nama Barang": ["Gula", "Gula", "Teh", "Kopi", "Teh", "Gula"],
        "Satuan": ["GR", "GR", "PCS", "GR", "PCS", "GR"],
        "Kuantitas": [10.0, 5.5, 120.0, 8.0, 60.0, 12.5],
        "Keterangan PO": ["reguler", "reguler", "khusus",
                          "reguler", "khusus", "reguler"],
        "Tgl/Jam Pembuatan IT": pd.to_datetime(
            ["2026-01-04 09:00"] * 6),
    })
    # v3.23.10 — audit df sintetis utk tab Rekap Selisih IN (schema
    # fn_audit: lihat in_selisih_engine._compute_base). PASANGAN diambil
    # dari append1 NYATA supaya merge KATEGORI (_ensure_maps) mengenali
    # dan filter default KATEGORI tidak membuang semua baris; Selisih
    # Harian variasi (0 & ≠0 utk only_selisih).
    _pairs = df[["Nama Barang", "NAMA RESTO"]].drop_duplicates()
    _rs = [r for r in _pairs["NAMA RESTO"].unique() if r != "R-ALPHA"][:2]
    _p = pd.concat(
        [_pairs[_pairs["NAMA RESTO"] == r].head(2)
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
    audit_result = {
        "df": aud, "df_bulan_ini": aud,
        "harga_map": {}, "konversi_map": {}, "saldo_sistem_map": {},
    }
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

    # PO dimuat LANGSUNG ke view rincian saat E2E (bukan via ctx —
    # ctx.rincian_po_df terisi justru MENGUBAH hasil engine Saldo
    # Sistem Minus t3: pasangan ber-sumber PO diklasifikasi ulang dan
    # "dibuang sumber (Internal)" → t3 kosong; dgn ctx kosong t3 utuh).
    win.ctx.set_dataset(df, pd.DataFrame(), pd.DataFrame(), audit_result)
    dev = win._views["dev_gr"]
    pcs = win._views["dev_pcs"]
    check("render awal GR+PCS selesai",
          wait_settled(dev) and wait_settled(pcs))

    # Seed Follow Up via jalur user (centang ✓ 6 baris GR — supaya
    # tab Follow Up berdata multi-resto utk E2E provider)
    win._go_tab("dev_gr")
    pump(60)
    model = dev._table.model_()
    df_dev = model.dataframe
    col_check = list(df_dev.columns).index("✓")
    for _r in range(6):
        model.setData(model.index(_r, col_check), Qt.CheckState.Checked,
                      Qt.ItemDataRole.CheckStateRole)
    pump(200)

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
    # Skenario E2E PER TAB (klik nyata penuh): buka popup → kunci 1
    # nilai → Selesai nyata → tabel BERUBAH → buka ulang: alternatif
    # tetap tersedia → GANTI seleksi TANPA reset → tabel berubah lagi.
    # ----------------------------------------------------------------
    print("\n  --- Skenario E2E per tab (klik nyata penuh) ---")

    def wait_view(v, timeout: float = 40.0) -> bool:
        t0 = time.perf_counter()
        while getattr(v, "_busy", False) or getattr(v, "_pending", False):
            pump(15)
            if time.perf_counter() - t0 > timeout:
                return False
        pump(40)
        return True

    def click_btn(pop, prefix: str) -> None:
        ok_btn = None
        for w in pop.findChildren(QPushButton):
            if w.text().startswith(prefix):
                ok_btn = w
                break
        if ok_btn is None:
            return
        bpt = QPointF(ok_btn.rect().center())
        bg = QPointF(ok_btn.mapToGlobal(ok_btn.rect().center()))
        btn = Qt.MouseButton.LeftButton
        mod = Qt.KeyboardModifier.NoModifier
        for typ, ob in ((QEvent.Type.MouseButtonPress, btn),
                        (QEvent.Type.MouseButtonRelease,
                         Qt.MouseButton.NoButton)):
            QApplication.sendEvent(
                ok_btn, QMouseEvent(typ, bpt, bg, btn, ob, mod))
        pump(20)

    def n_checked(pop) -> int:
        return sum(1 for i in range(pop._list.count())
                   if pop._list.item(i).checkState()
                   == Qt.CheckState.Checked)

    def e2e(label: str, table, col: str, view, reset_fn) -> None:
        cols_t = [table.model().column_name(i)
                  for i in range(table.model().columnCount())]
        if col not in cols_t:
            check(f"{label}: E2E {col} — SKIP (kolom tak ada)", True,
                  f"kolom={col}")
            return
        logical = cols_t.index(col)
        if table.isColumnHidden(logical):
            check(f"{label}: E2E {col} — SKIP (kolom tersembunyi)", True)
            return
        n_before = len(table.model_().dataframe)
        opened, pop, stayed, n_items, detail = click_funnel(table, logical)
        if not check(f"{label}: popup {col} terbuka & bertahan",
                     opened and stayed, detail):
            return
        if n_items < 2:
            check(f"{label}: E2E {col} SKIP jujur (<2 nilai: {n_items}) "
                  "— tak bisa buktikan pergantian seleksi", True)
            esc_close(pop)
            try:
                pop.deleteLater()
            except RuntimeError:
                pass
            return
        # --- kunci nilai PERTAMA (uncheck lainnya via klik indikator) ---
        for i in range(1, pop._list.count()):
            if pop._list.item(i).checkState() == Qt.CheckState.Checked:
                click_list_item(pop, i)
        check(f"{label}: seleksi dikunci 1 nilai",
              n_checked(pop) == 1
              and pop._list.item(0).checkState()
              == Qt.CheckState.Checked)
        click_btn(pop, "Selesai")
        wait_view(view)
        n_mid = len(table.model_().dataframe)
        check(f"{label}: tabel BERUBAH oleh seleksi",
              0 < n_mid < n_before, f"{n_before} → {n_mid} baris")
        # --- buka ulang: alternatif TETAP tersedia (bug P0 lama) ---
        opened2, pop2, stayed2, n2, _d2 = click_funnel(table, logical)
        check(f"{label}: popup dibuka ulang & alternatif TETAP tersedia",
              opened2 and stayed2 and n2 >= n_items
              and n_checked(pop2) == 1,
              f"items={n2} tercentang={n_checked(pop2)}")
        if not opened2:
            return
        _vals_mid = None
        _mdf = table.model_().dataframe
        if col in _mdf.columns:
            _vals_mid = sorted({str(v) for v in _mdf[col].tolist()})

        # --- GANTI seleksi TANPA reset seluruh tabel ---
        click_list_item(pop2, 0)    # lepas nilai pertama
        if pop2._list.item(1).checkState() != Qt.CheckState.Checked:
            click_list_item(pop2, 1)
        check(f"{label}: seleksi DIGANTI (nilai lain, tanpa reset)",
              n_checked(pop2) == 1
              and pop2._list.item(1).checkState()
              == Qt.CheckState.Checked)
        click_btn(pop2, "Selesai")
        wait_view(view)
        n_after = len(table.model_().dataframe)

        def _col_vals():
            mdf = table.model_().dataframe
            if col in mdf.columns:
                return sorted({str(v) for v in mdf[col].tolist()})
            return None
        # bukti perubahan berbasis KONTEN (dua nilai bisa punya jumlah
        # baris sama — 200/10 resto = 20 baris tiap resto — jumlah saja
        # tak bisa membedakan; nilai kolom pasti berbeda).
        check(f"{label}: tabel berubah LAGI tanpa reset seluruh tabel",
              n_after > 0
              and (n_after != n_mid or _col_vals() != _vals_mid),
              f"{n_mid} → {n_after} baris · vals={_col_vals()}")
        esc_close(pop2)
        for _p in (pop2, pop):
            try:
                _p.deleteLater()
            except RuntimeError:
                pass
        reset_fn()
        wait_view(view)
        check(f"{label}: filter dilepas (reset_fn) — tabel pulih",
              len(table.model_().dataframe) >= n_after,
              f"{len(table.model_().dataframe)} baris")

    e2e("dev_gr", dev._table, "Resto", dev, dev._reset_filter)
    e2e("dev_pcs", pcs._table, "Resto", pcs, pcs._reset_filter)
    radar_v = win._views["radar"]
    e2e("radar", radar_v._table, "Resto", radar_v, radar_v._reset_filter)
    isv = win._views["in_selisih"]
    e2e("in_selisih", isv._table, "Resto", isv, isv._reset)
    nom = win._views["nominal"]
    e2e("nominal/t1", nom._tbl1, "Resto", nom,
        lambda: nom._on_hf1("Resto", None))
    nom._tabs.setCurrentIndex(1)
    pump(120)
    e2e("nominal/t2", nom._tbl2, "Resto", nom,
        lambda: nom._on_hf2("Resto", None))
    nom._tabs.setCurrentIndex(2)
    pump(120)
    e2e("nominal/t3", nom._tbl3, "Resto", nom,
        lambda: nom._on_hf3("Resto", None))
    fu = win._views["followup"]
    e2e("followup", fu._table, "Resto", fu,
        lambda: fu._on_header_filter("Resto", None))
    rin = win._views["rincian"]
    # muat PO sintetis LANGSUNG ke view rincian (API pipeline — jalur
    # load_data yang sama dgn data_ready; ctx sengaja kosong, lihat
    # catatan di persiapan dataset).
    rin.load_data(po_df)
    wait_view(rin)
    pump(200)
    e2e("rincian", rin._table, "Nama Resto", rin,
        lambda: rin._on_header_filter("Nama Resto", None))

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
