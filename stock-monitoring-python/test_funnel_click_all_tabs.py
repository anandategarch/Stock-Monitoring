"""test_funnel_click_all_tabs.py — REGRESI KLIK NYATA FUNNEL SEMUA TAB
(v3.23.10 — "filter header tidak bisa diklik" + visual polish).

Menguji lewat JALUR KLIK NYATA (bukan spy yang menelan buka popup —
pola test §K v3.23.8 yang TIDAK PERNAH memverifikasi popup nyata dan
membiarkan bug GC lewat): QApplication.sendEvent ke VIEWPORT header
(diteruskan ke handler FilterHeader — QHeaderView =
QAbstractScrollArea; event ke widget header-nya sendiri DITELAN) +
centang item via INDIKATOR checkbox (SE_ItemViewItemCheckIndicator —
klik area TEKS tidak men-toggle centang di item view Qt) + tombol
"Selesai ✓" via klik widget nyata.

§A  Fixture kaya — multi-satuan (PCS/BOTOL utk tab PCS) · PO sintetis
    (view rincian) · audit df dari pasangan NYATA append1 (tab
    Rekap Selisih IN) · followup 6 baris · SOURCE KIRIMAN Eksternal
    (engine saldo minus membuang sumber Internal).
§B  POPUP GC (bug P0 v3.23.10) — klik funnel membuka popup NYATA yang
    BERTAHAN (bukan <1 frame lalu lenyap oleh GC parentless); buka
    ulang (menu lama diganti); Esc menutup.
§C  SEMUA TAB — klik funnel per tab (dev_gr/dev_pcs/radar/in_selisih/
    nominal t1-t2-t3/followup/rincian) → popup terbuka & bertahan.
§D  E2E PER TAB — kunci 1 nilai → Selesai nyata → tabel BERUBAH →
    buka ulang: alternatif TETAP tersedia → GANTI seleksi TANPA reset
    → tabel berubah lagi (bukti konten kolom, bukan jumlah baris saja).
§E  DEFAULT KOLOM deviasi — semua kolom TAMPIL kecuali 'Dev. Bulan
    Lalu' (tetap ditawarkan menu ◱ Kolom); centang user → tampil &
    bertahan pasca refresh; ↺ Otomatis → default lagi; footer
    menyebut keduanya.
§F  SEPARATOR GRUP BERWARNA — bg == SEPARATOR_BG (#e2e8f0 — bukan
    putih polos = latar).
§G  BARIS AKTIF — startup TANPA tint; klik → seluruh baris
    ACTIVE_ROW_BG; Ctrl+C menyalin NILAI SEL PERSIS (bukan baris).
§H  HEADER KOLOM IN — seksi In_* amber (IN_HEADER_BG), kolom lain
    default; funnel kolom IN tetap hidup.

Pemakaian:
    QT_QPA_PLATFORM=offscreen python test_funnel_click_all_tabs.py
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import shutil
import tempfile
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

try:
    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()
except Exception:
    pass

import pandas as pd

_PASS = 0
_FAIL = 0
_SKIP = 0


def check(name: str, ok: bool, detail: str = "") -> bool:
    global _PASS, _FAIL
    mark = "PASS" if ok else "FAIL"
    print(f"  [{mark}] {name}" + (f" — {detail}" if detail else ""))
    if ok:
        _PASS += 1
    else:
        _FAIL += 1
    return ok


def skip(name: str, why: str) -> None:
    global _SKIP
    print(f"  [SKIP] {name} — {why}")
    _SKIP += 1


def main() -> int:
    from PySide6.QtCore import QEvent, QEventLoop, QPointF, Qt, QTimer
    from PySide6.QtGui import QColor, QKeyEvent, QMouseEvent
    from PySide6.QtWidgets import (
        QApplication,
        QPushButton,
        QStyle,
        QStyleOptionViewItem,
    )

    QApplication.instance() or QApplication(sys.argv[:1])

    # --- isolasi followup (BOTH ui + business — pola test_ui_qt) ----
    import src.business.followup as _bfu
    import src.ui.followup as _fu
    _fu._BASE = Path(tempfile.gettempdir()) / "test_funnel_click_v32310"
    if _fu._BASE.exists():
        shutil.rmtree(_fu._BASE, ignore_errors=True)
    _fu._BASE.mkdir(parents=True, exist_ok=True)
    _bfu._BASE = _fu._BASE

    print("=" * 64)
    print("  TEST KLIK NYATA FUNNEL SEMUA TAB + VISUAL (v3.23.10)")
    print("=" * 64)

    # ==============================================================
    # §A SETUP — fixture kaya
    # ==============================================================
    print("\n§A Setup dataset kaya:")
    from benchmarks import synth_data as sd
    from src.ui_qt.app import MainWindow
    from src.ui_qt.theme import ACTIVE_ROW_BG, SEPARATOR_BG, ZEBRA_EVEN
    from src.ui_qt.widgets import IN_HEADER_BG, _HeaderFilterMenu

    df, _np = sd.make_big_append1(12, 20)
    restos = sorted(df["NAMA RESTO"].unique())
    df.loc[df["NAMA RESTO"] == restos[0], "NAMA RESTO"] = "R-ALPHA"
    df.loc[df["NAMA RESTO"] == restos[1], "NAMA RESTO"] = "R-BETA"
    df.loc[df["NAMA RESTO"] == "R-ALPHA", "SATUAN"] = "PCS"
    df.loc[df["NAMA RESTO"] == "R-BETA", "SATUAN"] = "BOTOL"
    if "SOURCE KIRIMAN" in df.columns:
        df.loc[df["NAMA RESTO"].isin(
            ["R-ALPHA", "R-BETA", restos[2]]), "SOURCE KIRIMAN"] = \
            "Eksternal"
    po_df = pd.DataFrame({
        "Nomor #": [f"PO-{i:03d}" for i in range(1, 7)],
        "Tanggal": pd.to_datetime(["2026-01-05"] * 6),
        "Cabang PO": ["1370.R-ALPHA"] * 3 + ["9999.R-BETA"] * 2
                     + ["7777.GAMMA"],
        "Status Pesanan Pembelian": ["Menunggu diproses", "Selesai",
                                     "Menunggu diproses", "Selesai",
                                     "Dibatalkan", "Selesai"],
        "Pemasok": ["PT Sumber"] * 6,
        "Nama Barang": ["Gula", "Gula", "Teh", "Kopi", "Teh", "Gula"],
        "Satuan": ["GR"] * 6,
        "Kuantitas": [10.0] * 6,
        "Keterangan PO": ["reguler"] * 6,
        "Tgl/Jam Pembuatan IT": pd.to_datetime(["2026-01-04 09:00"] * 6),
    })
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

    # PO dimuat LANGSUNG ke view rincian (via ctx justru mengubah hasil
    # engine saldo-minus t3 — terdokumentasi di probe v3.23.10).
    win.ctx.set_dataset(df, pd.DataFrame(), pd.DataFrame(), audit_result)
    dev = win._views["dev_gr"]
    pcs = win._views["dev_pcs"]
    # v3.23.38 — LAZY TABS: buka tab dulu — data termuat SAAT TAB
    # DIBUKA (dulu eager: wait_view pasca set_dataset cukup; kini
    # vacuous → tabel kosong → kolom '✓' tak ada (crash line 199).
    win._go_tab("dev_gr")
    ok_dev = wait_view(dev)
    win._go_tab("dev_pcs")
    ok_pcs = wait_view(pcs)
    win._go_tab("dev_gr")
    check("render awal GR+PCS selesai",
          ok_dev and ok_pcs
          and len(dev._table.model_().dataframe) > 0,
          f"GR={len(dev._table.model_().dataframe)} baris")

    def go(key: str) -> None:
        win._go_tab(key)
        pump(120)

    # Seed Follow Up via jalur user (centang ✓ 6 baris GR)
    go("dev_gr")
    model = dev._table.model_()
    df_dev = model.dataframe
    col_check = list(df_dev.columns).index("✓")
    for _r in range(6):
        model.setData(model.index(_r, col_check), Qt.CheckState.Checked,
                      Qt.ItemDataRole.CheckStateRole)
    pump(200)

    # ==============================================================
    # Helper klik nyata
    # ==============================================================
    def click_funnel(table, logical):
        """Press+release nyata di zona funnel → (opened, pop, stayed,
        n_items, detail)."""
        hdr = table.horizontalHeader()
        vp = hdr.viewport()
        size = hdr.sectionSize(logical)
        zone = max(16, 20)
        zx = hdr.sectionViewportPosition(logical) + size - zone
        cx, cy = int(zx + zone * 0.5), int(hdr.height() * 0.55)
        pt = QPointF(cx, cy)
        gpt = QPointF(hdr.mapToGlobal(pt.toPoint()))
        btn = Qt.MouseButton.LeftButton
        mod = Qt.KeyboardModifier.NoModifier
        QApplication.sendEvent(
            vp, QMouseEvent(QEvent.Type.MouseButtonPress, pt, gpt,
                            btn, btn, mod))
        QApplication.sendEvent(
            vp, QMouseEvent(QEvent.Type.MouseButtonRelease, pt, gpt,
                            btn, Qt.MouseButton.NoButton, mod))
        pump(30)
        pop = next((w for w in QApplication.topLevelWidgets()
                    if isinstance(w, _HeaderFilterMenu) and w.isVisible()),
                   None)
        opened = pop is not None
        stayed = False
        n_items = -1
        if opened:
            pump(200)      # GC bug P0: lenyap <1 frame — 200ms menangkap
            stayed = pop.isVisible()
            n_items = pop._list.count()
        return opened, pop, stayed, n_items, \
            f"size={size} click@({cx},{cy})"

    def click_list_item(pop, i: int) -> None:
        """Klik nyata pada INDIKATOR checkbox item ke-i."""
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
        for typ, ob in ((QEvent.Type.MouseButtonPress, btn),
                        (QEvent.Type.MouseButtonRelease,
                         Qt.MouseButton.NoButton)):
            QApplication.sendEvent(
                lst.viewport(),
                QMouseEvent(typ, pt, gpt, btn, ob,
                            Qt.KeyboardModifier.NoModifier))
            pump(6)

    def click_btn(pop, prefix: str) -> None:
        b = next((w for w in pop.findChildren(QPushButton)
                  if w.text().startswith(prefix)), None)
        if b is None:
            return
        pt = QPointF(b.rect().center())
        g = QPointF(b.mapToGlobal(b.rect().center()))
        btn = Qt.MouseButton.LeftButton
        for typ, ob in ((QEvent.Type.MouseButtonPress, btn),
                        (QEvent.Type.MouseButtonRelease,
                         Qt.MouseButton.NoButton)):
            QApplication.sendEvent(
                b, QMouseEvent(typ, pt, g, btn, ob,
                               Qt.KeyboardModifier.NoModifier))
        pump(20)

    def esc_close(pop) -> bool:
        QApplication.sendEvent(
            pop, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape,
                           Qt.KeyboardModifier.NoModifier))
        pump(30)
        return not pop.isVisible()

    def n_checked(pop) -> int:
        return sum(1 for i in range(pop._list.count())
                   if pop._list.item(i).checkState()
                   == Qt.CheckState.Checked)

    def e2e(label, table, col, view, reset_fn) -> None:
        cols_t = [table.model().column_name(i)
                  for i in range(table.model().columnCount())]
        if col not in cols_t or table.isColumnHidden(cols_t.index(col)):
            skip(f"{label}: E2E {col}", "kolom tak ada/tersembunyi")
            return
        logical = cols_t.index(col)
        n_before = len(table.model_().dataframe)
        opened, pop, stayed, n_items, detail = click_funnel(table, logical)
        if not check(f"{label}: popup {col} terbuka & BERTAHAN via klik",
                     opened and stayed, detail):
            return
        if n_items < 2:
            skip(f"{label}: E2E {col}",
                 f"SKIP jujur (<2 nilai: {n_items})")
            esc_close(pop)
            return
        for i in range(1, pop._list.count()):
            if pop._list.item(i).checkState() == Qt.CheckState.Checked:
                click_list_item(pop, i)
        check(f"{label}: seleksi dikunci 1 nilai", n_checked(pop) == 1)
        click_btn(pop, "Selesai")
        wait_view(view)
        n_mid = len(table.model_().dataframe)
        check(f"{label}: tabel BERUBAH oleh seleksi",
              0 < n_mid < n_before, f"{n_before} → {n_mid}")
        opened2, pop2, stayed2, n2, _d = click_funnel(table, logical)
        check(f"{label}: dibuka ulang — alternatif TETAP tersedia",
              opened2 and stayed2 and n2 >= n_items and n_checked(pop2) == 1,
              f"items={n2}")
        if not opened2:
            return
        _mdf = table.model_().dataframe
        _vals_mid = (sorted({str(v) for v in _mdf[col].tolist()})
                     if col in _mdf.columns else None)
        click_list_item(pop2, 0)
        if pop2._list.item(1).checkState() != Qt.CheckState.Checked:
            click_list_item(pop2, 1)
        check(f"{label}: seleksi DIGANTI tanpa reset", n_checked(pop2) == 1)
        click_btn(pop2, "Selesai")
        wait_view(view)
        n_after = len(table.model_().dataframe)
        _mdf2 = table.model_().dataframe
        _vals_after = (sorted({str(v) for v in _mdf2[col].tolist()})
                       if col in _mdf2.columns else None)
        check(f"{label}: tabel berubah LAGI tanpa reset seluruh tabel",
              n_after > 0 and (n_after != n_mid
                               or _vals_after != _vals_mid),
              f"{n_mid} → {n_after}")
        esc_close(pop2)
        reset_fn()
        wait_view(view)

    # ==============================================================
    # §B POPUP GC (bug P0 — "tidak bisa diklik")
    # ==============================================================
    print("\n§B Popup GC — popup nyata terbuka & BERTAHAN (klik nyata):")
    go("dev_gr")
    wait_view(dev)
    tbl = dev._table
    cols = [tbl.model().column_name(i)
            for i in range(tbl.model().columnCount())]
    logical = cols.index("Resto")
    opened, pop, stayed, n_items, detail = click_funnel(tbl, logical)
    check("B1: popup terbuka via klik nyata & BERTAHAN 200ms",
          opened and stayed, f"items={n_items} · {detail}")
    if pop is not None:
        pump(400)
    check("B2: popup masih HIDUP setelah 600ms (bukan <1 frame GC)",
          pop is not None and pop.isVisible())
    # buka ulang: menu lama ditutup & DIGANTI (tak menumpuk)
    opened2, pop2, stayed2, n2, _d = click_funnel(tbl, logical)
    check("B3: buka ulang mengganti menu lama (satu popup aktif)",
          opened2 and stayed2
          and sum(1 for w in QApplication.topLevelWidgets()
                  if isinstance(w, _HeaderFilterMenu) and w.isVisible()) == 1,
          f"items={n2}")
    check("B4: Esc menutup popup", esc_close(pop2))
    try:
        pop2.deleteLater()
    except RuntimeError:
        pass

    # ==============================================================
    # §C SEMUA TAB — klik funnel → popup terbuka & bertahan
    # ==============================================================
    print("\n§C Semua tab — funnel klik nyata (sampel kolom per tabel):")

    def sweep(label, table, samples=3):
        cols_t = [table.model().column_name(i)
                  for i in range(table.model().columnCount())]
        funnels = [c for c in cols_t
                   if c in getattr(table, "_hf_cols", set())
                   and not table.isColumnHidden(cols_t.index(c))]
        if not funnels:
            skip(f"{label}: sweep", "tak ada kolom funnel tampak")
            return
        ok_all = True
        det = []
        for name in funnels[:samples]:
            _o, _p, _s, _n, _d = click_funnel(table, cols_t.index(name))
            ok_all = ok_all and _o and _s
            det.append(f"{name}={'OK' if (_o and _s) else 'GAGAL'}({_n})")
            if _o:
                esc_close(_p)
                try:
                    _p.deleteLater()
                except RuntimeError:
                    pass
        check(f"{label}: funnel terbuka & bertahan ({len(det)} sampel)",
              ok_all, " · ".join(det))

    go("dev_gr"); wait_view(dev)
    sweep("dev_gr", dev._table)
    go("dev_pcs"); wait_view(pcs)
    sweep("dev_pcs", pcs._table)
    go("radar"); pump(250)
    radar_v = win._views["radar"]
    sweep("radar", radar_v._table)
    go("in_selisih"); pump(250)
    isv = win._views["in_selisih"]
    wait_view(isv)
    sweep("in_selisih", isv._table)
    go("nominal"); pump(250)
    nom = win._views["nominal"]
    wait_view(nom)
    sweep("nominal/t1", nom._tbl1)
    nom._tabs.setCurrentIndex(1); pump(120)
    sweep("nominal/t2", nom._tbl2)
    nom._tabs.setCurrentIndex(2); pump(120)
    sweep("nominal/t3", nom._tbl3)
    go("followup"); pump(250)
    fu = win._views["followup"]
    sweep("followup", fu._table)
    go("rincian"); pump(250)
    rin = win._views["rincian"]
    rin.load_data(po_df)
    wait_view(rin)
    sweep("rincian", rin._table)

    # ==============================================================
    # §D E2E per tab — seleksi mengubah tabel + alternatif tetap
    # ==============================================================
    print("\n§D E2E per tab (klik indikator + Selesai nyata):")
    e2e("dev_gr", dev._table, "Resto", dev, dev._reset_filter)
    go("dev_pcs"); wait_view(pcs)
    e2e("dev_pcs", pcs._table, "Resto", pcs, pcs._reset_filter)
    go("radar"); pump(200)
    e2e("radar", radar_v._table, "Resto", radar_v, radar_v._reset_filter)
    go("in_selisih"); wait_view(isv)
    e2e("in_selisih", isv._table, "Resto", isv, isv._reset)
    go("nominal"); wait_view(nom)
    e2e("nominal/t1", nom._tbl1, "Resto", nom,
        lambda: nom._on_hf1("Resto", None))
    nom._tabs.setCurrentIndex(1); pump(120)
    e2e("nominal/t2", nom._tbl2, "Resto", nom,
        lambda: nom._on_hf2("Resto", None))
    nom._tabs.setCurrentIndex(2); pump(120)
    e2e("nominal/t3", nom._tbl3, "Resto", nom,
        lambda: nom._on_hf3("Resto", None))
    go("followup"); pump(200)
    e2e("followup", fu._table, "Resto", fu,
        lambda: fu._on_header_filter("Resto", None))
    go("rincian"); wait_view(rin)
    e2e("rincian", rin._table, "Nama Resto", rin,
        lambda: rin._on_header_filter("Nama Resto", None))

    # ==============================================================
    # §E DEFAULT KOLOM deviasi (semua kecuali Dev. Bulan Lalu)
    # ==============================================================
    print("\n§E Default kolom Deviasi GR/PCS:")
    go("dev_gr"); wait_view(dev)
    tbl = dev._table
    m = tbl.model_()
    cols = list(m.dataframe.columns)

    def hidden(name):
        return tbl.isColumnHidden(cols.index(name))

    biz = [c for c in cols if not c.startswith("__") and c != "✓"]
    check("E1: default — 'Dev. Bulan Lalu' TERSEMBUNYI, lainnya TAMPIL "
          "(di lebar lega; auto-hide responsif terpisah)",
          hidden("Dev. Bulan Lalu")
          and not hidden("Rank") and not hidden("Dev to BOM%"),
          f"hidden={[c for c in biz if hidden(c)]}")
    check("E2: 'Dev. Bulan Lalu' TETAP ditawarkan menu ◱ Kolom",
          "Dev. Bulan Lalu" in tbl._menu_column_names())
    check("E3: default_hidden_columns() = ['Dev. Bulan Lalu']",
          tbl.default_hidden_columns() == ["Dev. Bulan Lalu"],
          f"got={tbl.default_hidden_columns()}")
    check("E4: auto_hidden_columns() TIDAK menghitung kolom default",
          "Dev. Bulan Lalu" not in tbl.auto_hidden_columns(),
          f"auto={tbl.auto_hidden_columns()}")
    foot = dev._footer.text()
    check("E5: footer menyebut default-hidden + jalur memunculkan",
          "Dev. Bulan Lalu disembunyikan default" in foot, foot[-90:])
    # jalur menu: centang user → tampil → bertahan pasca refresh
    tbl._seed_user_cols()
    tbl._user_cols["Dev. Bulan Lalu"] = True
    tbl._auto_columns()
    pump(50)
    check("E6: user centang 'Dev. Bulan Lalu' → TAMPIL",
          not hidden("Dev. Bulan Lalu"))
    dev._on_header_filter("Resto", None)
    wait_view(dev)
    check("E7: bertahan pasca refresh (filter apply)",
          not hidden("Dev. Bulan Lalu"))
    tbl._user_cols = None
    tbl._auto_columns()
    pump(50)
    check("E8: ↺ Otomatis → default-hidden LAGI",
          hidden("Dev. Bulan Lalu"))
    dev._reset_filter()
    wait_view(dev)

    # ==============================================================
    # §F SEPARATOR GRUP BERWARNA
    # ==============================================================
    print("\n§F Separator grup berwarna:")
    sep_rows = [r for r in range(m.rowCount()) if m.is_separator(r)]
    if not sep_rows:
        skip("F1: separator", "fixture tanpa grup ganda")
    else:
        bgs = {(m.data(m.index(r, 2), Qt.ItemDataRole.BackgroundRole)
                or QColor()).name() for r in sep_rows[:5]}
        check("F1: sel separator BERWARNA (SEPARATOR_BG — bukan latar)",
              bgs == {SEPARATOR_BG}, f"warna={sorted(bgs)}")
        check("F2: beda dari zebra & putih",
              SEPARATOR_BG not in (ZEBRA_EVEN, "#ffffff"))

    # ==============================================================
    # §G BARIS AKTIF + COPY PER-SEL
    # ==============================================================
    print("\n§G Baris aktif berwarna + copy 1 sel:")
    go("dev_gr"); wait_view(dev)
    tbl = dev._table
    m = tbl.model_()
    cols = list(m.dataframe.columns)
    c_resto = cols.index("Resto")
    c_dev = cols.index("Deviasi")
    check("G1: startup TANPA tint (current index otomatis (0,0) "
          "tidak menyalakan tint)",
          (m.data(m.index(0, c_resto),
                  Qt.ItemDataRole.BackgroundRole) or QColor()).name()
          != ACTIVE_ROW_BG)
    vp = tbl.viewport()

    def klik_cell(row, col):
        rect = tbl.visualRect(m.index(row, col))
        pt = QPointF(rect.center())
        g = QPointF(tbl.mapToGlobal(rect.center()))
        for typ, ob in ((QEvent.Type.MouseButtonPress,
                         Qt.MouseButton.LeftButton),
                        (QEvent.Type.MouseButtonRelease,
                         Qt.MouseButton.NoButton)):
            QApplication.sendEvent(
                vp, QMouseEvent(typ, pt, g, Qt.MouseButton.LeftButton,
                                ob, Qt.KeyboardModifier.NoModifier))
        pump(60)

    klik_cell(3, c_dev)
    bg_r = (m.data(m.index(3, c_resto),
                   Qt.ItemDataRole.BackgroundRole) or QColor()).name()
    bg_n = (m.data(m.index(3, cols.index("Nama Barang")),
                   Qt.ItemDataRole.BackgroundRole) or QColor()).name()
    bg_o = (m.data(m.index(5, c_resto),
                   Qt.ItemDataRole.BackgroundRole) or QColor()).name()
    check("G2: klik → seluruh baris aktif tersiram ACTIVE_ROW_BG",
          bg_r == ACTIVE_ROW_BG and bg_n == ACTIVE_ROW_BG,
          f"{bg_r}/{bg_n}")
    check("G3: baris lain tak tersiram", bg_o != ACTIVE_ROW_BG)
    sel = tbl.selectionModel().selectedIndexes()
    check("G4: seleksi TETAP per-SEL (1 sel)", len(sel) == 1,
          f"{[(i.row(), i.column()) for i in sel]}")
    QApplication.sendEvent(
        tbl, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_C,
                       Qt.KeyboardModifier.ControlModifier, "c"))
    pump(30)
    expected = m.text_at(3, c_dev)
    got = QApplication.clipboard().text()
    check("G5: Ctrl+C menyalin NILAI SEL PERSIS (bukan seluruh baris)",
          got == expected, f"{got!r} == {expected!r}")

    # ==============================================================
    # §H HEADER KOLOM IN AMBER
    # ==============================================================
    print("\n§H Header kolom IN amber:")
    hdr = tbl.horizontalHeader()
    check("H1: _is_in_col mengenali In_* (In_H-1/In_H/In_H+1)",
          hdr._is_in_col(cols.index("In_H-1"))
          and hdr._is_in_col(cols.index("In_H"))
          and hdr._is_in_col(cols.index("In_H+1"))
          and not hdr._is_in_col(cols.index("SO_H"))
          and not hdr._is_in_col(cols.index("Deviasi")))
    img = hdr.grab().toImage()

    def bg_px(name, dy=2, dx=10):
        i = cols.index(name)
        return img.pixelColor(
            hdr.sectionViewportPosition(i) + dx, dy).name()

    ins = ("In_H-1", "In_H", "In_H+1")
    others = ("SO_H", "SO_H-1", "SO_H+1", "SO_H-2", "Nama Barang",
              "Deviasi", "CEK", "Resto")
    c_in = {n: bg_px(n) for n in ins}
    c_ot = {n: bg_px(n) for n in others}
    check("H2: 3 kolom IN amber (pixel-probe header)",
          all(v == IN_HEADER_BG for v in c_in.values()),
          f"{c_in}")
    check("H3: kolom non-IN tetap default",
          all(v != IN_HEADER_BG for v in c_ot.values()),
          f"uniq={sorted(set(c_ot.values()))}")
    # funnel kolom IN tetap hidup (jalur klik nyata)
    _o, _p, _s, _n, _d = click_funnel(tbl, cols.index("In_H-1"))
    check("H4: funnel kolom IN tetap hidup pasca pewarnaan",
          _o and _s, f"items={_n}")
    if _o:
        esc_close(_p)

    # ==============================================================
    print("\n" + "=" * 64)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL · {_SKIP} SKIP")
    print("  SEMUA TES KLIK NYATA FUNNEL + VISUAL LULUS ✓"
          if not _FAIL else "  ADA KEGAGALAN — lihat [FAIL] di atas")
    print("=" * 64)
    win.close()
    pump(50)
    return 1 if _FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
