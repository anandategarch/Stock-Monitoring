"""test_filter_column_deep.py — REGRESI DEEP FILTER ⧩ + VISIBILITAS KOLOM
(master task v3.23.9 — Deviasi GR/PCS filter & column visibility).

Menguji lewat POPUP NYATA (_HeaderFilterMenu — bukan hanya memanggil
_on_header_filter langsung) sesuai permintaan: "Uji menggunakan popup
nyata". Kontrak baru v3.23.9:

§A  Fixture edge — multi resto · multi satuan (PCS/BOTOL/'GR ') · CEK
    variasi · NaN · unicode · whitespace · leading zero · negatif/nol.
§B  FILTER POPUP — nilai tetap tersedia saat dibuka ulang (bug P0),
    ganti pilihan tanpa reset, multi-kolom, counts populasi benar,
    provider menghormati KATEGORI/AKTIF/CEK + isolasi GR/PCS, format
    Indonesia, kosong/NaN, Esc=batal, Selesai=apply-sekali, klik-luar,
    search mempertahankan centang, empty-state 0-nilai tak me-reset.
§C  VISIBILITAS KOLOM — Rank/Dev to BOM%/Sistem/Satuan/Nominal/Dev.
    Bulan Lalu tersedia & bisa dimunculkan; menu Kolom sinkron dgn
    visibilitas aktual; klik-pertama kolom auto-hidden menampilkan;
    __iid/__fp tak pernah tampil; preferensi bertahan lintas
    auto-fit/resize/zoom/pindah-tab/refresh; indikator footer.
§D  RACE + INTERAKSI — filter cepat saat worker jalan, reset saat
    worker jalan, popup saat worker jalan, buka-tutup berulang, tanpa
    refresh ganda.
§E  SEPARATOR + FILTER — funnel tak terpolusi baris separator;
    mapping display↔source pasca filter.

Pemakaian:
    QT_QPA_PLATFORM=offscreen python test_filter_column_deep.py
"""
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

import pandas as pd  # noqa: F401 — paritas harness suite lain

_PASS = 0
_FAIL = 0
_SKIP = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global _PASS, _FAIL
    mark = "PASS" if ok else "FAIL"
    print(f"  [{mark}] {name}" + (f" — {detail}" if detail else ""))
    if ok:
        _PASS += 1
    else:
        _FAIL += 1


def skip(name: str, why: str) -> None:
    global _SKIP
    print(f"  [SKIP] {name} — {why}")
    _SKIP += 1


def main() -> int:
    from PySide6.QtCore import QEvent, QEventLoop, QPointF, QTimer, Qt
    from PySide6.QtGui import QKeyEvent, QMouseEvent
    from PySide6.QtWidgets import QApplication, QMenu
    QApplication.instance() or QApplication(sys.argv[:1])

    import src.ui.followup as _fu
    _fu._BASE = Path(tempfile.gettempdir()) / "test_filter_col_deep_fu"
    if _fu._BASE.exists():
        shutil.rmtree(_fu._BASE, ignore_errors=True)
    _fu._BASE.mkdir(parents=True, exist_ok=True)

    print("=" * 64)
    print("  TEST FILTER DEEP + KOLOM — Deviasi GR/PCS (v3.23.9)")
    print("=" * 64)

    # ==============================================================
    # §A SETUP — dataset edge multi-resto multi-satuan
    # ==============================================================
    print("\n§A Setup dataset edge:")
    from benchmarks import synth_data as sd
    df, n_pairs = sd.make_big_append1(12, 20)
    restos = sorted(df["NAMA RESTO"].unique())
    # 4 resto bermakna + edge unicode/whitespace/leading-zero/case.
    # PENTING: R-ALPHA(PCS)/R-BETA(BOTOL) = resto TAB PCS;
    # R-GAMMA('GR ') = resto TAB GR — pengujian per tab memakai resto
    # yang MEMANG ada di tab tsb (provider mengisolasi satuan).
    df.loc[df["NAMA RESTO"] == restos[0], "NAMA RESTO"] = "R-ALPHA"
    df.loc[df["NAMA RESTO"] == restos[1], "NAMA RESTO"] = "R-BETA"
    df.loc[df["NAMA RESTO"] == restos[2], "NAMA RESTO"] = "R-GAMMA"
    df.loc[df["NAMA RESTO"] == restos[3], "NAMA RESTO"] = "R-DELTA"
    df.loc[df["NAMA RESTO"] == restos[4], "NAMA RESTO"] = "CAFÉ Ünïcödé 東京"
    df.loc[df["NAMA RESTO"] == restos[5], "NAMA RESTO"] = "  PADDED  "
    df.loc[df["NAMA RESTO"] == restos[6], "NAMA RESTO"] = "007"
    df.loc[df["NAMA RESTO"] == restos[7], "NAMA RESTO"] = "restoLower"
    rs_restos = [r for r in restos[8:]][:2]   # resto sintetis (satuan GR)
    # multi-satuan: PCS tab harus menawarkan variasi satuan
    df.loc[df["NAMA RESTO"] == "R-ALPHA", "SATUAN"] = "PCS"
    df.loc[df["NAMA RESTO"] == "R-BETA", "SATUAN"] = "BOTOL"
    df.loc[df["NAMA RESTO"] == "R-GAMMA", "SATUAN"] = "GR "   # trailing spasi → GR
    df.loc[df["NAMA RESTO"] == "R-DELTA", "SATUAN"] = "pcs"   # lower → non-GR
    df.loc[df["NAMA RESTO"] == "CAFÉ Ünïcödé 東京", "AKTIF/NON"] = "NON AKTIF"
    df.loc[df["NAMA RESTO"] == "  PADDED  ", "AKTIF/NON"] = None
    df.loc[df["NAMA RESTO"] == "007", "KATEGORI"] = None
    # AKTIF/NON adalah lookup PER-BARANG (bukan per-resto): mutasi satu
    # barang penuh supaya filter AKTIF punya baris NON AKTIF deterministik
    _barang_na = min(df["Nama Barang"].unique())
    df.loc[df["Nama Barang"] == _barang_na, "AKTIF/NON"] = "NON AKTIF"
    check("dataset edge siap", len(df) > 0 and n_pairs > 0,
          f"{len(df)} baris · {n_pairs} pasangan · "
          f"satuan={sorted(df['SATUAN'].unique())}")

    from src.ui_qt.app import MainWindow
    win = MainWindow()
    win.show()
    win.resize(1366, 800)

    def pump(ms: int = 15) -> None:
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def wait_settled(dev, timeout: float = 120.0, data=None) -> bool:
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
    # v3.23.38 — LAZY TABS: buka tab SATU-SATU — data termuat SAAT
    # TAB DIBUKA (dulu eager: settle pasca set_dataset cukup; kini
    # view tersembunyi menunda → wait_settled vacuous, pcs tak pernah
    # termuat → counts_map(pcs,"Satuan") crash kolom tak ada).
    win._go_tab("dev_gr")
    ok_dev = wait_settled(dev)
    win._go_tab("dev_pcs")
    ok_pcs = wait_settled(pcs)
    win._go_tab("dev_gr")   # §B+ beroperasi di tab GR (geometri final)
    pump(100)
    wait_settled(dev)
    ok0 = ok_dev and ok_pcs
    check("render awal GR+PCS selesai", ok0,
          f"GR={len(dev._table.model_().dataframe)} baris")

    from src.ui_qt.widgets import _HeaderFilterMenu

    def col_idx(dv, name: str) -> int:
        return list(dv._table.model_().dataframe.columns).index(name)

    def menu_of(dv, name: str, show: bool = False):
        m = _HeaderFilterMenu(dv._table, col_idx(dv, name))
        if show:
            m.show()
            pump(20)
        return m

    def counts_map(dv, name: str) -> dict:
        m = menu_of(dv, name)
        out = dict(m._counts)
        m.deleteLater()
        return out

    def reset_all(dv) -> None:
        dv._reset_filter()
        wait_settled(dv)

    def n_rows(dv) -> int:
        return len(dv._table.model_().dataframe)

    # ==============================================================
    # §B FILTER POPUP (popup nyata)
    # ==============================================================
    print("\n§B Filter popup ⧩ (popup nyata, kontrak v3.23.9):")

    # B1 — nilai lain tetap tersedia saat popup dibuka ulang (bug P0)
    # (R-GAMMA = resto TAB GR — satuan 'GR ' trailing-space)
    before = set(counts_map(dev, "Resto"))
    dev._on_header_filter("Resto", ["R-GAMMA"])
    wait_settled(dev)
    after = set(counts_map(dev, "Resto"))
    check("B1 nilai resto TETAP tersedia pasca filter (bug P0)",
          before <= after and "R-GAMMA" in after,
          f"{len(before)} → {len(after)} nilai "
          f"(hilang: {sorted(before - after)[:3]})")

    # B2 — ganti pilihan tanpa reset (resto GR: R-GAMMA → resto sintetis)
    m = menu_of(dev, "Resto")
    has_alt = rs_restos[0] in dict(m._counts)
    m.deleteLater()
    check("B2 pilihan lain tersedia utk diganti", has_alt,
          f"alternatif={rs_restos[:1]}")
    dev._on_header_filter("Resto", [rs_restos[0]])
    wait_settled(dev)
    vals = set(dev._table.model_().dataframe["Resto"].astype(str))
    check("B2b hasil mengikuti pilihan TERBARU", vals == {rs_restos[0]},
          f"tampil={sorted(vals)[:3]}")

    # B3 — popup Resto mengikuti filter Satuan TAPI tidak filter Resto
    # sendiri (PCS: satuan multi-nilai)
    reset_all(pcs)
    sat_pcs = counts_map(pcs, "Satuan")
    check("B3 PCS menawarkan multi satuan",
          set(sat_pcs) >= {"PCS", "BOTOL", "pcs"},
          f"satuan PCS-tab={sorted(sat_pcs)}")
    pcs._on_header_filter("Satuan", ["BOTOL"])
    wait_settled(pcs)
    resto_after_sat = counts_map(pcs, "Resto")
    check("B3b daftar Resto mengikuti Satuan (bukan filter Resto)",
          set(resto_after_sat) == {"R-BETA"},
          f"resto={sorted(resto_after_sat)}")
    pcs._on_header_filter("Resto", ["R-BETA"])
    wait_settled(pcs)
    resto_after_own = counts_map(pcs, "Resto")
    check("B3c filter Resto sendiri TIDAK memangkas daftarnya",
          set(resto_after_own) == {"R-BETA"},
          f"resto={sorted(resto_after_own)}")
    reset_all(pcs)

    # B4 — CEK funnel + kolom lain konsisten
    reset_all(dev)   # populasi dasar: tanpa filter aktif
    cek_vals = counts_map(dev, "CEK")
    if cek_vals:
        first_cek = min(cek_vals)
        # (a) filter CEK AKTIF (sendiri) → daftar TIDAK terpangkas
        dev._on_header_filter("CEK", [first_cek])
        wait_settled(dev)
        cek_own = counts_map(dev, "CEK")
        check("B4a filter CEK sendiri tidak memangkas daftarnya",
              set(cek_vals) <= set(cek_own),
              f"{len(cek_vals)} → {len(cek_own)}")
        # (b) + filter Resto → daftar MENGIKUTI resto lain (AutoFilter),
        # nilai terpilih tetap dipertahankan bila tak ada di resto itu
        dev._on_header_filter("Resto", ["R-GAMMA"])
        wait_settled(dev)
        cek_reopen = counts_map(dev, "CEK")
        check("B4b CEK + Resto: daftar mengikuti Resto, nilai terpilih "
              "dipertahankan",
              first_cek in cek_reopen and len(cek_reopen) <= len(cek_own),
              f"{len(cek_own)} → {len(cek_reopen)}")
        reset_all(dev)
    else:
        skip("B4 CEK funnel", "tidak ada label CEK")

    # B5 — Pilih Semua (tanpa search) melepas filter
    dev._on_header_filter("Resto", ["R-GAMMA"])
    wait_settled(dev)
    m = menu_of(dev, "Resto", show=True)
    m._select_all()
    pump(30)
    sel_now = dev._col_sel.get("Resto")
    m.close()
    pump(30)
    wait_settled(dev)
    check("B5 Pilih Semua melepas filter (None) + baris penuh",
          sel_now is None and n_rows(dev) > 20,
          f"sel={sel_now} rows={n_rows(dev)}")

    # B6 — uncheck semua = 0 baris (disengaja, tidak dilepas diam-diam)
    m = menu_of(dev, "Resto", show=True)
    m._list.blockSignals(True)
    for i in range(m._list.count()):
        m._list.item(i).setCheckState(Qt.CheckState.Unchecked)
    m._list.blockSignals(False)
    m._dirty = True
    m._finish()
    pump(30)
    wait_settled(dev)
    check("B6 uncheck semua → filter [] aktif, 0 baris",
          dev._col_sel.get("Resto") == [] and n_rows(dev) == 0,
          f"sel={dev._col_sel.get('Resto')} rows={n_rows(dev)}")

    # B7 — popup saat 0 baris: nilai tetap ada; buka-tutup TIDAK reset
    m = menu_of(dev, "Resto")
    n_items = len(m._counts)
    m.deleteLater()
    check("B7 popup 0-baris tetap menawarkan nilai (pivot, bukan tabel)",
          n_items >= 5, f"items={n_items}")
    m = menu_of(dev, "Resto", show=True)
    m._finish()      # tutup TANPA perubahan centang
    pump(30)
    wait_settled(dev)
    check("B7b buka-tutup popup 0-baris TIDAK me-reset filter",
          dev._col_sel.get("Resto") == [] and n_rows(dev) == 0,
          f"sel={dev._col_sel.get('Resto')} rows={n_rows(dev)}")

    # B8 — nilai terformat Indonesia (Deviasi negatif kurung / desimal ,)
    reset_all(dev)
    dev_vals = counts_map(dev, "Deviasi")
    fmt_like = [v for v in dev_vals if v.startswith("(") or "," in v]
    check("B8 format Indonesia di daftar nilai (kurung/koma)",
          bool(fmt_like), f"contoh={fmt_like[:3]}")

    # B9 — counts = populasi pasca filter-lain (exclude kolom sendiri)
    dev._on_header_filter("Resto", ["R-GAMMA", rs_restos[0]])
    wait_settled(dev)
    got = counts_map(dev, "Deviasi")
    mdf = dev._table.model_().dataframe
    exp = mdf["Deviasi"].astype(str).value_counts().to_dict()
    check("B9 counts = populasi kolom (bukan hasil AND dgn filter sendiri)",
          got == exp, f"popup={len(got)} nilai vs tabel={len(exp)}")
    reset_all(dev)

    # B10 — provider menghormati KATEGORI
    kat_items = [(dev._cb_kategori.itemText(i), dev._cb_kategori.itemData(i))
                 for i in range(dev._cb_kategori.count())]
    real_kats = [d for _t, d in kat_items
                 if d not in (None, "(Tanpa Kategori)")]
    if real_kats:
        dev._on_kategori(real_kats[0])
        wait_settled(dev)
        resto_kat = set(counts_map(dev, "Resto"))
        dev._on_kategori(None)
        wait_settled(dev)
        resto_all = set(counts_map(dev, "Resto"))
        check("B10 KATEGORI menghalangi resto di luar kategorinya",
              resto_kat <= resto_all and len(resto_kat) > 0,
              f"kat={resto_kat & resto_all} (n={len(resto_kat)})")
    else:
        skip("B10 KATEGORI", "tidak ada kategori real")

    # B11 — provider menghormati AKTIF/NON (lookup PER-BARANG — fixture
    # memutasi satu barang penuh ke NON AKTIF)
    cb_a = dev._cb_aktif
    idx_non = [i for i in range(cb_a.count())
               if cb_a.itemText(i) == "NON AKTIF"]
    if idx_non:
        cb_a.setCurrentIndex(idx_non[0])
        wait_settled(dev)
        mdf_na = dev._table.model_().dataframe
        resto_non = set(counts_map(dev, "Resto"))
        # barang NON-AKTIF ada di SEMUA resto → popup menawarkan semua
        # resto GR; tabel hanya berisi barang itu
        only_na = (len(mdf_na) > 0 and set(
            mdf_na["Nama Barang"].astype(str)) == {_barang_na})
        check("B11 AKTIF/NON: tabel = barang NON-AKTIF saja",
              only_na, f"rows={len(mdf_na)} resto-popup={len(resto_non)}")
        cb_a.setCurrentIndex(0)   # kembali Semua
        wait_settled(dev)
    else:
        skip("B11 AKTIF/NON", "entri NON AKTIF tak ada")

    # B12 — isolasi GR/PCS: resto 'GR ' masuk GR; PCS tak menawarkan
    # nilai yang hanya ada di baris GR
    gr_resto = set(counts_map(dev, "Resto"))
    pcs_resto = set(counts_map(pcs, "Resto"))
    check("B12 isolasi GR/PCS (satuan strip+upper)",
          "R-GAMMA" in gr_resto and "R-GAMMA" not in pcs_resto
          and "R-ALPHA" in pcs_resto and "R-ALPHA" not in gr_resto,
          f"GR∩PCS={sorted(gr_resto & pcs_resto)}")

    # B13 — unicode / whitespace / leading zero / mixed case ditawarkan
    disps = set(counts_map(dev, "Resto"))
    check("B13 nilai edge ditawarkan utuh",
          {"CAFÉ Ünïcödé 東京", "  PADDED  ", "restoLower"} <= disps,
          f"ada={sorted(disps)[:6]}")

    # B14 — NaN/kosong: kolom tanpa data (Nominal tanpa harga → '-')
    # & Dev to BOM% NaN → '—' — nilai tsb ditawarkan & difilter benar
    nom_vals = counts_map(dev, "Nominal")
    if "-" in nom_vals:
        dev._on_header_filter("Nominal", ["-"])
        wait_settled(dev)
        mdf = dev._table.model_().dataframe
        blank_rows = (mdf["Nominal"].astype(str)
                      .isin(["-", ""]).sum())
        check("B14 NaN→'-' terfilter benar (Nominal tanpa harga)",
              len(mdf) > 0 and blank_rows == len(mdf),
              f"rows={len(mdf)} tanpa-harga={blank_rows}")
        reset_all(dev)
    else:
        skip("B14 Nominal '-'", f"nilai={sorted(nom_vals)[:4]}")
    bom_vals = counts_map(dev, "Dev to BOM%")
    if "—" in bom_vals:
        dev._on_header_filter("Dev to BOM%", ["—"])
        wait_settled(dev)
        mdf = dev._table.model_().dataframe
        em = (mdf["Dev to BOM%"].astype(str) == "—").sum()
        check("B14b NaN→'—' (Dev to BOM% BOM-0) terfilter benar",
              len(mdf) > 0 and em == len(mdf),
              f"rows={len(mdf)} em-dash={em}")
        reset_all(dev)
    else:
        skip("B14b Dev to BOM% '—'", f"nilai={sorted(bom_vals)[:4]}")

    # B15 — Esc = BATAL (perubahan dibuang) — resto GR
    dev._on_header_filter("Resto", ["R-GAMMA"])
    wait_settled(dev)
    m = menu_of(dev, "Resto", show=True)
    m._list.blockSignals(True)
    for i in range(m._list.count()):
        it = m._list.item(i)
        it.setCheckState(Qt.CheckState.Checked
                         if str(it.data(Qt.ItemDataRole.UserRole))
                         == rs_restos[0] else Qt.CheckState.Unchecked)
    m._list.blockSignals(False)
    m._dirty = True
    ev = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape,
                   Qt.KeyboardModifiers.NoModifier)
    m.keyPressEvent(ev)
    pump(30)
    wait_settled(dev)
    check("B15 Esc Membatalkan perubahan (state tetap R-GAMMA)",
          dev._col_sel.get("Resto") == ["R-GAMMA"],
          f"sel={dev._col_sel.get('Resto')}")

    # B16 — Selesai = apply SEKALI per interaksi (tanpa dobel)
    calls = []
    tbl = dev._table
    orig_apply = tbl._hf_apply
    def spy_apply(name, values):
        calls.append((name, values))
        return orig_apply(name, values)
    tbl._hf_apply = spy_apply
    m = menu_of(dev, "Resto", show=True)
    m._list.blockSignals(True)
    for i in range(m._list.count()):
        it = m._list.item(i)
        it.setCheckState(Qt.CheckState.Checked
                         if str(it.data(Qt.ItemDataRole.UserRole))
                         in ("R-GAMMA", rs_restos[0])
                         else Qt.CheckState.Unchecked)
    m._list.blockSignals(False)
    m._dirty = True
    m._finish()          # Selesai → apply + close
    pump(30)
    tbl._hf_apply = orig_apply
    wait_settled(dev)
    check("B16 Selesai = SATU callback apply (bukan 2×)",
          len(calls) == 1 and set(calls[0][1] or [])
          == {"R-GAMMA", rs_restos[0]},
          f"calls={calls}")

    # B17 — tutup TANPA perubahan = TIDAK refresh (no-op callback)
    calls.clear()
    tbl._hf_apply = spy_apply
    m = menu_of(dev, "Resto", show=True)   # state aktif R-ALPHA+R-BETA
    m._finish()          # tutup tanpa mengubah centang
    pump(30)
    tbl._hf_apply = orig_apply
    check("B17 tutup tanpa perubahan → TIDAK ada callback",
          len(calls) == 0, f"calls={calls}")

    # B18 — klik di luar popup: menutup + menerapkan bila berubah
    m = menu_of(dev, "Resto", show=True)
    m._list.blockSignals(True)
    for i in range(m._list.count()):
        it = m._list.item(i)
        it.setCheckState(Qt.CheckState.Checked
                         if str(it.data(Qt.ItemDataRole.UserRole))
                         == rs_restos[1] else Qt.CheckState.Unchecked)
    m._list.blockSignals(False)
    m._dirty = True
    ev = QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(-40, -40),
                     QPointF(-40, -40), Qt.MouseButton.LeftButton,
                     Qt.MouseButtons(), Qt.KeyboardModifiers())
    QApplication.sendEvent(m, ev)
    pump(30)
    closed = not m.isVisible()
    wait_settled(dev)
    check("B18 klik-di-luar menutup popup + menerapkan",
          closed and dev._col_sel.get("Resto") == [rs_restos[1]],
          f"closed={closed} sel={dev._col_sel.get('Resto')}")
    reset_all(dev)

    # B19 — search mempertahankan centang item tersembunyi
    dev._on_header_filter("Resto", ["R-GAMMA", rs_restos[0]])
    wait_settled(dev)
    m = menu_of(dev, "Resto", show=True)
    m._search.setText(rs_restos[1])        # hanya resto sintetis-2 terlihat
    pump(20)
    hidden_kept = all(
        m._list.item(i).checkState() == Qt.CheckState.Checked
        for i in range(m._list.count())
        if str(m._list.item(i).data(Qt.ItemDataRole.UserRole))
        in ("R-GAMMA", rs_restos[0]))
    m._search.setText("")                  # kembali tampil semua
    pump(20)
    check("B19 search tidak membuang centang item tersembunyi", hidden_kept)
    m.close()
    pump(20)
    reset_all(dev)

    # B20 — 'Pilih Semua' saat search = SUBSET (bukan pelepasan filter)
    dev._on_header_filter("Resto", ["R-GAMMA"])
    wait_settled(dev)
    m = menu_of(dev, "Resto", show=True)
    m._search.setText(rs_restos[1])
    pump(20)
    m._select_all()                        # centang resto terlihat
    pump(30)
    sel_now = dev._col_sel.get("Resto")
    m.close()
    pump(20)
    check("B20 Pilih-Semua(search) = filter SUBSET terlihat",
          sel_now is not None and set(sel_now)
          == {"R-GAMMA", rs_restos[1]},
          f"sel={sel_now}")
    reset_all(dev)

    # B21 — empty-state: semua baris tersaring filter lain → popup jelas
    # (R-DELTA satuan 'pcs' → tak pernah ada di GR; Satuan=[PCS] di GR
    #  = populasi kosong)
    dev._on_header_filter("Resto", ["R-DELTA"])
    wait_settled(dev)
    dev._on_header_filter("Satuan", ["PCS"])   # GR tak punya PCS
    wait_settled(dev)
    if n_rows(dev) == 0:
        m = menu_of(dev, "Resto")
        cnts = dict(m._counts)
        m.deleteLater()
        # nilai terpilih dipertahankan (count 0, 'tersembunyi') — BUKAN
        # dianggap 'semua terpilih'; populasi nyata = 0
        ok21 = (set(cnts) <= {"R-DELTA"}
                and all(n == 0 for n in cnts.values()))
        check("B21 empty-state popup (nilai terpilih dipertahankan, "
              "populasi 0 — bukan 'semua terpilih')", ok21,
              f"counts={cnts}")
    else:
        skip("B21 empty-state", "R-DELTA masih ada baris GR")
    reset_all(dev)

    # B22 — provider MURNI: parity jumlah baris dgn _prepare_rows
    ok_parity = True
    for st_over in (
        {"kategori": None, "aktif": None, "cek": None, "col_sel": {}},
        {"kategori": None, "aktif": "NON AKTIF", "cek": None, "col_sel": {}},
        {"kategori": None, "aktif": None, "cek": None,
         "col_sel": {"Resto": ["R-ALPHA"]}},
    ):
        st = dict(st_over)
        st["tanggal_h"] = dev.engine.tanggal_h
        fp = dev.engine._filtered_pivot_st(dict(st))
        payload = dev.engine._prepare_rows(dict(st))
        n_fp = 0 if fp is None else len(fp)
        n_pr = len(payload.get("items", []))
        if n_fp != n_pr:
            ok_parity = False
            break
    check("B22 _filtered_pivot_st parity dgn _prepare_rows (mask sama)",
          ok_parity, f"n={n_fp}")

    # ==============================================================
    # §C VISIBILITAS KOLOM
    # ==============================================================
    print("\n§C Visibilitas kolom (satu sumber kebenaran):")
    tbl = dev._table
    model = tbl.model_()
    biz_cols = [c[0] for c in dev.engine.COLUMNS if c[0] != "✓"]

    # C1 — semua kolom bisnis ada di DataFrame + menu
    df_cols = set(map(str, model.dataframe.columns))
    menu_names = set(tbl._menu_column_names())
    check("C1 semua kolom bisnis di DataFrame & menu",
          all(c in df_cols for c in biz_cols)
          and all(c in menu_names for c in biz_cols),
          f"df={len(df_cols)} menu={len(menu_names)}")

    # C2 — menu check state == visibilitas AKTUAL (setelah auto-hide)
    win.resize(1024, 700)
    pump(150)
    wait_settled(dev)
    menu2 = QMenu()
    acts = tbl._column_menu_actions(menu2)
    sync_ok = all(
        acts[n].isChecked() == (not tbl.isColumnHidden(
            list(model.dataframe.columns).index(n)))
        for n in acts)
    check("C2 status menu == visibilitas aktual (auto-hide disinkron)",
          sync_ok, f"kolom={len(acts)}")

    # C3 — klik PERTAMA kolom auto-hidden menampilkannya
    # (jalur menu generik: _last_col_acts dipasang persis open_column_menu)
    auto_hidden = tbl.auto_hidden_columns()
    if auto_hidden:
        target = auto_hidden[0]
        tbl._last_col_acts = acts          # mirror wiring open_column_menu
        tbl._toggle_column_from_action(acts[target])
        pump(30)
        idx_t = list(model.dataframe.columns).index(target)
        check("C3 klik pertama kolom auto-hidden → TAMPIL",
              not tbl.isColumnHidden(idx_t) and target in
              tbl.visible_column_names(), f"kolom={target}")
    else:
        skip("C3 klik pertama", "tidak ada kolom auto-hidden @1024")

    # C4 — 'Tampilkan semua kolom' → semua bisnis tampil, __* tetap sembunyi
    act_all = menu2.addAction("Tampilkan semua kolom")
    tbl._apply_column_menu_choice(act_all, act_all, None, {})
    pump(30)
    vis = set(tbl.visible_column_names())
    iid_idx = list(model.dataframe.columns).index("__iid")
    check("C4 Tampilkan semua: bisnis tampil, __iid/__fp TETAP sembunyi",
          all(c in vis for c in biz_cols)
          and tbl.isColumnHidden(iid_idx),
          f"vis={len(vis)} __iid-hidden={tbl.isColumnHidden(iid_idx)}")

    # C5 — tidak dibatalkan oleh auto-fit berikutnya
    dev._auto_fit()
    pump(30)
    vis5 = set(tbl.visible_column_names())
    check("C5 'Tampilkan semua' bertahan setelah Auto-Fit",
          all(c in vis5 for c in biz_cols), f"vis={len(vis5)}")

    # C6 — mode Otomatis kembali responsif TANPA state basi
    tbl._user_cols = None
    tbl._auto_columns()
    pump(30)
    auto_after = tbl.auto_hidden_columns()
    check("C6 kembali Otomatis → responsive jalan lagi",
          tbl._user_cols is None
          and (not auto_after or win.width() <= 1100),
          f"auto-hidden={auto_after}")

    # C7 — Rank & Dev to BOM% TIDAK PERNAH auto-hidden (keluar kandidat)
    rank_idx = list(model.dataframe.columns).index("Rank")
    bom_idx = list(model.dataframe.columns).index("Dev to BOM%")
    ok_c7 = (not tbl.isColumnHidden(rank_idx)
             and not tbl.isColumnHidden(bom_idx))
    # semakin sempit pun (800) keduanya tetap tampil (analisis penting)
    win.resize(800, 600)
    pump(150)
    tbl._auto_columns()
    pump(30)
    ok_c7 = ok_c7 and not tbl.isColumnHidden(rank_idx) \
        and not tbl.isColumnHidden(bom_idx)
    check("C7 Rank & Dev to BOM% TAK PERNAH auto-hidden (1024 & 800)",
          ok_c7, f"auto-hidden={tbl.auto_hidden_columns()}")
    win.resize(1024, 700)
    pump(120)

    # C8 — preferensi user bertahan lintas zoom + resize + pindah tab
    tbl._seed_user_cols()
    tbl._user_cols["Rank"] = True
    tbl.setColumnHidden(rank_idx, False)
    for z in (70, 120, 100):
        win._zoom.set_level(z)
        pump(40)
    win.resize(1366, 800)
    pump(80)
    win._go_tab("pivot")
    pump(40)
    win._go_tab("dev_gr")
    pump(60)
    wait_settled(dev)
    check("C8 kolom user bertahan lintas zoom+resize+pindah tab",
          not tbl.isColumnHidden(
              list(model.dataframe.columns).index("Rank")),
          "Rank tetap tampil")
    tbl._user_cols = None
    tbl._auto_columns()
    pump(30)

    # C9 — refresh data tidak merusak preferensi user
    tbl._seed_user_cols()
    tbl._user_cols["Sistem"] = True
    tbl.setColumnHidden(
        list(model.dataframe.columns).index("Sistem"), False)
    dev._on_header_filter("Resto", ["R-ALPHA"])   # refresh render
    wait_settled(dev)
    sys_idx = list(model.dataframe.columns).index("Sistem")
    check("C9 refresh render tidak menyembunyikan pilihan user",
          not tbl.isColumnHidden(sys_idx), "Sistem tetap tampil")
    reset_all(dev)

    # C10 — indikator footer kolom auto-hidden
    win.resize(900, 640)
    pump(150)
    wait_settled(dev)
    tbl._user_cols = None
    tbl._auto_columns()
    pump(50)
    ah = tbl.auto_hidden_columns()
    foot = dev._footer.text()
    if ah:
        check("C10 footer menyatakan kolom disembunyikan otomatis",
              "kolom disembunyikan otomatis" in foot,
              f"n={len(ah)} footer-frag={foot[-60:]!r}")
    else:
        skip("C10 indikator", f"tidak ada auto-hidden @900 (ah={ah})")
    win.resize(1366, 800)
    pump(120)

    # ==============================================================
    # §D RACE + INTERAKSI
    # ==============================================================
    print("\n§D Race + interaksi:")
    # D1 — filter cepat beruntun saat worker jalan → hasil akhir benar
    dev._on_header_filter("Resto", ["R-GAMMA"])   # mulai worker
    busy_seen = dev._busy
    for v in [rs_restos[0], rs_restos[1], rs_restos[0], rs_restos[1]]:
        dev._on_header_filter("Resto", [v])
    okw = wait_settled(dev)
    vals = set(dev._table.model_().dataframe["Resto"].astype(str))
    check("D1 filter cepat saat worker jalan → hasil = TERAKHIR",
          okw and vals == {rs_restos[1]},
          f"busy={busy_seen} tampil={sorted(vals)[:2]}")

    # D2 — reset saat worker jalan
    dev._on_header_filter("Resto", ["R-GAMMA"])
    dev._reset_filter()
    okw = wait_settled(dev)
    check("D2 reset saat worker jalan → bersih",
          okw and dev._col_sel == {} and n_rows(dev) > 20,
          f"rows={n_rows(dev)}")

    # D3 — popup dibuka saat worker jalan → nilai dari pivot valid
    dev._on_header_filter("Resto", ["R-GAMMA"])
    m = menu_of(dev, "Resto")
    n_it = len(m._counts)
    m.deleteLater()
    okw = wait_settled(dev)
    check("D3 popup saat worker jalan tetap valid",
          n_it >= 5 and okw, f"items={n_it}")
    reset_all(dev)

    # D4 — buka-tutup popup berulang → state stabil
    stable = True
    for _ in range(3):
        m = menu_of(dev, "Resto", show=True)
        m._finish()
        pump(15)
        if dev._col_sel.get("Resto") is not None:
            stable = False
    wait_settled(dev)
    check("D4 buka-tutup berulang tanpa aksi → state stabil",
          stable and dev._col_sel.get("Resto") is None)

    # ==============================================================
    # §E SEPARATOR + FILTER
    # ==============================================================
    print("\n§E Separator grup × filter:")
    m_model = dev._table.model_()
    # funnel tidak menawarkan '' dari baris separator
    nb_vals = counts_map(dev, "Nama Barang")
    check("E1 funnel tak terpolusi nilai separator '(kosong)'",
          "" not in nb_vals, f"nilai={len(nb_vals)}")
    # setelah filter, separator tetap hanya di batas grup
    dev._on_header_filter("Resto", ["R-GAMMA", rs_restos[0], rs_restos[1]])
    wait_settled(dev)
    mm = dev._table.model_()
    ok_sep = True
    prev = None
    for r in range(mm.rowCount()):
        if mm.is_separator(r):
            continue
        src = mm.source_row(r)
        v = str(mm.dataframe.iat[src, list(mm.dataframe.columns)
                                  .index("Nama Barang")])
        if prev is not None and v != prev and not mm.is_separator(r - 1):
            ok_sep = False
            break
        prev = v
    check("E2 pasca filter separator tetap hanya di batas grup", ok_sep)
    reset_all(dev)

    # ==============================================================
    # §G INTERAKSI LANJUTAN (bug hunt v3.23.9 — H/kategori-link/
    #     deep-link/fullscreen/copy/dataset-swap/CEK-menu/sort-teks)
    # ==============================================================
    print("\n§G Interaksi lanjutan (bug hunt):")
    # G1 — Tanggal H di GR: refresh + heading dinamis + PCS ikut
    h0 = dev.engine.tanggal_h
    new_h = 20 if h0 != 20 else 21
    dev._h_edit.setText(str(new_h))
    dev._apply_h()
    okg = wait_settled(dev) and wait_settled(pcs)
    hdr_so = dev._table.model_().headerData(
        list(dev._table.model_().dataframe.columns).index("SO_H"),
        Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole)
    check("G1 Tanggal H GR → heading dinamis + PCS sinkron",
          okg and dev.engine.tanggal_h == new_h
          and pcs.engine.tanggal_h == new_h
          and str(new_h) in str(hdr_so),
          f"H={dev.engine.tanggal_h}/{pcs.engine.tanggal_h} "
          f"SO_H={hdr_so!r}")

    # G2 — deep-link focus_pair: select + scroll baris pasangan
    dev._reset_filter()
    wait_settled(dev)
    mdf = dev._table.model_().dataframe
    tgt = mdf.iloc[len(mdf) // 2]
    dev.focus_pair(str(tgt["Resto"]), str(tgt["Nama Barang"]))
    wait_settled(dev)
    cur = dev._table.currentIndex()
    cur_src = dev._table.model_().source_row(cur.row()) if cur.isValid() else -1
    hit = (cur.isValid() and cur_src >= 0
           and str(mdf.iat[cur_src,
                           list(mdf.columns).index("Nama Barang")])
           == str(tgt["Nama Barang"]))
    check("G2 deep-link focus_pair men-select baris (mapping separator)",
          hit, f"row={cur.row()} src={cur_src}")

    # G3 — fullscreen ⇄ normal (reparent tabel + kembali)
    err3 = None
    try:
        dev._toggle_fullscreen()
        pump(80)
        fs_open = dev._fullscreen_dlg is not None
        dev._toggle_fullscreen()
        pump(80)
        fs_closed = dev._fullscreen_dlg is None
    except Exception as e:  # pragma: no cover — harness defensif
        err3 = e
        fs_open = fs_closed = False
    check("G3 fullscreen ⇄ normal jalan", err3 is None and fs_open
          and fs_closed, f"err={err3}")

    # G4 — copy sel terpilih ke clipboard (nilai persis)
    r0 = dev._table.model_().display_row(0)
    idx_r = dev._table.model_().index(
        r0, list(mdf.columns).index("Resto"))
    dev._table.setCurrentIndex(idx_r)
    dev._table._copy_selection_to_clipboard()
    from PySide6.QtWidgets import QApplication as _QA
    clip_txt = _QA.clipboard().text()
    expect = str(mdf.iat[0, list(mdf.columns).index("Resto")])
    check("G4 copy sel → clipboard nilai persis",
          clip_txt == expect, f"{clip_txt!r} == {expect!r}")

    # G5 — ganti dataset dengan filter aktif → (v3.23.29 deep audit
    #      fix 2-c#5) filter user BERTAHAN lintas re-run pipeline
    #      (parity Tk app.py capture/restore): kolom 'Resto' masih ada
    #      di pivot baru → seleksi dipertahankan; nilai R-BETA stale
    #      (dataset df2 resto segar) = 0 baris JUJUR (parity Tk
    #      col_sel_from_json — nilai stale diterima, bukan dibuang
    #      senyap); ✕ Reset Filter memulihkan data penuh.
    dev._on_header_filter("Resto", ["R-BETA"])
    wait_settled(dev)
    df2, _n2 = sd.make_big_append1(6, 10)
    win.ctx.set_dataset(df2, pd.DataFrame(), pd.DataFrame(), None)
    okg5 = wait_settled(dev, data=df2)
    check("G5 dataset baru + filter aktif → filter BERTAHAN (v3.23.29) "
          "+ nilai stale = 0 baris jujur",
          okg5 and dev._col_sel == {"Resto": ["R-BETA"]}
          and n_rows(dev) == 0,
          f"col_sel={dev._col_sel} rows={n_rows(dev)}")
    dev._reset_filter()
    wait_settled(dev, data=df2)
    check("G5b ✕ Reset Filter pasca dataset baru → data penuh",
          dev._col_sel == {} and n_rows(dev) > 0,
          f"col_sel={dev._col_sel} rows={n_rows(dev)}")
    # pulihkan dataset utama utk seksi berikut
    win.ctx.set_dataset(df, pd.DataFrame(), pd.DataFrame(), None)
    wait_settled(dev, data=df)
    wait_settled(pcs, data=df)

    # G6 — CEK ▾ menu: Selesai = 1 refresh dgn seleksi; Reset =
    #      apply(None) + MENUTUP (dulu tetap terbuka → Selesai berikut
    #      menerapkan ulang = refresh ganda — audit interaksi)
    from src.ui_qt.views.deviasi_view import CekFilterMenu
    g6calls = []
    orig_oc = dev._cek_btn._on_change
    def spy_oc(sel):
        g6calls.append(sel)
        return orig_oc(sel)
    dev._cek_btn._on_change = spy_oc
    menu6 = CekFilterMenu(dev._cek_btn._commit, dev._cek_btn)
    menu6.show()
    pump(20)
    for i in range(2):   # centang 2 label pertama
        menu6._list.item(i).setCheckState(Qt.CheckState.Checked)
    menu6._apply_and_close()
    pump(30)
    wait_settled(dev)
    n_after_apply = len(g6calls)
    menu6b = CekFilterMenu(dev._cek_btn._commit, dev._cek_btn)
    menu6b.show()
    pump(20)
    menu6b._reset()
    pump(30)
    closed_after_reset = not menu6b.isVisible()
    wait_settled(dev)
    dev._cek_btn._on_change = orig_oc
    check("G6 CEK ▾ Selesai=1 refresh; Reset apply+TUTUP (bukan dobel)",
          n_after_apply == 1 and closed_after_reset
          and len(g6calls) == 2,
          f"apply={n_after_apply} reset-close={closed_after_reset} "
          f"total={len(g6calls)}")

    # G7 — sort teks (Nama Barang) dgn separator aktif: asc + desc benar
    dev._reset_filter()
    wait_settled(dev)
    idx_nb = list(dev._table.model_().dataframe.columns).index(
        "Nama Barang")
    dev._table.sort_once(idx_nb, Qt.SortOrder.AscendingOrder)
    pump(30)
    mm = dev._table.model_()
    asc = [str(mm.dataframe.iat[mm.source_row(r), idx_nb])
           for r in range(min(8, mm.rowCount()))
           if not mm.is_separator(r)]
    dev._table.sort_once(idx_nb, Qt.SortOrder.DescendingOrder)
    pump(30)
    mm = dev._table.model_()
    desc = [str(mm.dataframe.iat[mm.source_row(r), idx_nb])
            for r in range(min(8, mm.rowCount()))
            if not mm.is_separator(r)]
    check("G7 sort teks asc/desc benar (separator tak mengganggu)",
          asc == sorted(asc) and desc == sorted(desc, reverse=True),
          f"asc={asc[:3]} desc={desc[:3]}")

    # ==============================================================
    # §F CLEANUP
    # ==============================================================
    print("\n§F Cleanup:")
    okw = wait_settled(dev) and wait_settled(pcs)
    check("F1 semua worker selesai", okw)
    try:
        win.close()
        check("F2 close bersih", True)
    except Exception as e:
        check("F2 close bersih", False, str(e))

    print("\n" + "=" * 64)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL · {_SKIP} SKIP")
    if _FAIL == 0:
        print("  SEMUA TES FILTER+KOLOM DEEP LULUS ✓")
    print("=" * 64)
    return 0 if _FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
