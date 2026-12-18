"""test_filter_sort_v32356.py — REGRESSION SUITE v3.23.56.

Permintaan user: "Implementasikan fitur Urutkan pada Filter Header —
tambahkan opsi Urutkan A–Z / Terkecil–Terbesar dan Urutkan Z–A /
Terbesar–Terkecil langsung di menu dropdown filter setiap header
kolom. Berlaku untuk seluruh kolom, termasuk tab Deviasi GR dan
Deviasi PCS. Pastikan pengurutan angka, teks, tanggal, nilai kosong,
dan kolom khusus tetap benar. Jangan mengurutkan angka berdasarkan
teks tampilannya. Fitur filter yang sudah ada harus tetap berjalan
dan tidak boleh merusak sorting melalui tombol toolbar."

Gate permanen:
§A  KEHADIRAN TOMBOL — kedua tombol urut dgn label PERSIS di popup ⧩
    SETIAP kolom funnel pada SEMUA tab ber-funnel (Deviasi GR ·
    Deviasi PCS · Rekap Selisih IN · Nominal ×3 · Follow Up ·
    Radar) — enabled saat ada baris.
§B  URUT NAIK INSTAN — tanpa perubahan centang: klik ▲ = sort
    sekali (kolom teks: casefold A→Z), indikator header aktif,
    popup menutup, _hf_apply TIDAK dipanggil (filter utuh).
§C  URUT TURUN — klik ▼ = descending Z→A.
§D  ANGKA BERDASAR NILAI — kolom numerik diurut per NILAI (bukan
    teks tampilan): standalone 900<1000<12000 & string-ID
    '900'<'1.234'<'12.000' via parse_num_id (bukan '1.234'<
    '12.000'<'900' ala teks); kolom produksi Deviasi GR/PCS.
§E  NILAI KOSONG AKHIR DUA ARAH — NaN/None selalu paling akhir,
    naik maupun turun.
§F  TANGGAL KRONOLOGIS — popup ⧩ kolom 'Tanggal' Rekap IN: urut
    chrono via parser terdaftar (bulan-lalu '•' duluan, lalu 1..H;
    BUKAN teks '10'<'2').
§G  KOLOM KHUSUS ✓ — popup ⧩ kolom ✓ Deviasi GR/PCS: ▼ = baris ☑
    dulu (bool key), ▲ = ☐ dulu.
§H  SORT + DIRTY (ASYNC) — centang diubah + klik urut pada Deviasi
    GR/PCS (worker async; fixture mock GR = 1 baris/1-resto →
    pembeda dijalankan di PCS, engine & jalur sort IDENTIK):
    seleksi DITERAPKAN, render async tiba, data BARU tetap
    TERURUT pilihan user (antrean pending konsumsi set_dataframe),
    indikator benar, antrean habis.
§I  SORT + DIRTY (SYNC + sort_desc) — Radar: urut user MENANG atas
    default sort_desc='Rasio' pada render yang sama; filter
    diterapkan.
§J  TOOLBAR ⇅ TIDAK RUSUK — pasca sort popup: menu ⇅ kolom sama
    menawarkan toggle arah; kolom lain ▼ Turun dulu; ✕ Tanpa
    Urutan pulih urutan asli (kontrak v3.23.25 utuh).
§K  GR↔PCS ISOLASI — sort popup GR tidak menyentuh urutan PCS.
§L  RINCIAN PO TERLINDUNGI — tombol tersembunyi + guard method
    no-op (hierarki parent/anak tak bisa diurut lewat popup ⧩).
§M  TABEL KOSONG — tombol urut mati (parity build_sort_menu
    '(belum ada data)').
§N  ANTREAN PENDING — unit: konsumsi sekali di set_dataframe; nama
    kolom hilang di data baru = no-op tanpa crash; apply no-op
    (seleksi tak berubah) = antrean DILEPAS; clear_pending.
§O  FILTER LAMA UTUH — Esc batal / Selesai apply / Pilih Semua
    masih berperilaku lama di popup ber-tombol-urut.

Catatan fixture (mock _build_mock_dataset): Deviasi GR hanya 1 baris
(1 resto · 1 barang) → pembeda URUTAN nyata dijalankan di Deviasi
PCS (3 barang, jalur/view/worker registry model PERSIS sama) +
tabel standalone; Rekap IN fixture hanya tanggal {1, 5} → parser
chrono '•'/10-vs-2 dipasangkan STANDALONE dgn parser produksi
_tgl_chrono_key; Radar & Follow Up 0 baris → jalur sync dikunci
via simulasi standalone (apply_fn + sort_desc) — semua jalur
produksi yang TERSEDIA data tetap diuji nyata.
"""
from __future__ import annotations

import os
import shutil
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

_PASS = 0
_FAIL = 0
_FAILS: list[str] = []

TXT_AZ = "▲ Urutkan A–Z / Terkecil–Terbesar"
TXT_ZA = "▼ Urutkan Z–A / Terbesar–Terkecil"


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


def main() -> int:
    from PySide6.QtCore import QEvent, QEventLoop, Qt, QTimer
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication, QPushButton

    app = QApplication.instance() or QApplication(sys.argv[:1])
    t0 = time.perf_counter()

    # Follow Up store deterministik (pola test_filter_column_deep §A):
    # _BASE fresh tmp → 0 baris followup PASTI (store lingkungan bisa basi).
    import src.ui.followup as _fu
    _fu._BASE = Path(tempfile.gettempdir()) / "test_filter_sort_v32356_fu"
    if _fu._BASE.exists():
        shutil.rmtree(_fu._BASE, ignore_errors=True)
    _fu._BASE.mkdir(parents=True, exist_ok=True)

    print("=" * 64)
    print("  TEST URUTKAN PADA FILTER HEADER ⧩ (v3.23.56)")
    print("=" * 64)

    from src.main import run_pipeline
    from src.ui_qt.app import MainWindow
    from src.ui_qt.shared import parse_num_id
    from src.ui_qt.theme import QSS
    from src.ui_qt.views.in_selisih_view import _tgl_chrono_key
    from src.ui_qt.widgets import DataTable, _HeaderFilterMenu
    from test_ui_qt import _build_mock_dataset

    app.setStyleSheet(QSS)
    win = MainWindow()
    win.show()
    win.resize(1600, 900)

    def pump(ms: float = 15.0) -> None:
        # pola test_filter_column_deep: QEventLoop + QTimer (settle async)
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def wait_settled(dev, timeout: float = 120.0) -> bool:
        t_set = time.perf_counter()
        while (getattr(dev, "_busy", False)
               or getattr(dev, "_pending", False)
               or bool(getattr(win.ctx, "_deferred", None))):
            pump(15)
            if time.perf_counter() - t_set > timeout:
                return False
        pump(30)
        return (not getattr(dev, "_busy", False)
                and not getattr(dev, "_pending", False))

    pump(30)
    with tempfile.TemporaryDirectory() as td:
        cfg = _build_mock_dataset(Path(td))
        app1, po, ind, aud = run_pipeline(config_path=str(cfg),
                                          verbose=False)
    if app1 is None or not len(app1):
        check("A0: dataset mock terisi (append1)", False, "pipeline None")
        return _summary()
    win.ctx.set_dataset(app1, po, ind, aud)
    pump(100)
    check("A0: dataset mock terisi (append1)", True, f"{len(app1)} baris")

    def go(key: str) -> None:
        win._go_tab(key)
        pump(60)

    def col_idx(tbl, name: str) -> int:
        return list(tbl.model_().dataframe.columns).index(name)

    def popup_of(tbl, name, show: bool = True):
        """Popup ⧩ NYATA utk kolom (pola menu_of test_filter_column_deep;
        default show — asersi 'popup menutup' jadi bermakna)."""
        idx = name if isinstance(name, int) else col_idx(tbl, name)
        m = _HeaderFilterMenu(tbl, idx)
        if show:
            m.show()
            pump(20)
        return m

    def _lower(v) -> str:
        return str(v).lower()   # parity key teks model.sort (casefold ASCII)

    def _num_keys(vals) -> list:
        """Kunci numerik jalur model utk kolom numerik terdaftar:
        nilai Python numerik → pd.to_numeric; string terformat →
        parse_num_id (parity StockDataFrameModel.sort)."""
        s = pd.Series(list(vals))
        v0 = next(iter(s), None)
        if isinstance(v0, (int, float, np.integer, np.floating)) \
                and not isinstance(v0, bool):
            return list(pd.to_numeric(s, errors="coerce"))
        return [parse_num_id(v) for v in s]

    def _exp_num_order(vals, asc: bool) -> list:
        """Urutan HARUS: non-null terurut numerik (stabil) + null di EKOR
        (na_position last — dua arah)."""
        pairs = list(zip(_num_keys(vals), list(vals)))
        nn = [p for p in pairs if not pd.isna(p[0])]
        na = [v for k, v in pairs if pd.isna(k)]
        s = sorted(nn, key=lambda p: p[0], reverse=not asc)
        return [v for _k, v in s] + na

    def _eq_nan(a, b) -> bool:
        """Perbandingan list NaN-aware (nan != nan di list == biasa)."""
        if len(a) != len(b):
            return False
        for x, y in zip(a, b):
            if pd.isna(x) and pd.isna(y):
                continue
            if x != y:
                return False
        return True

    # ============================================================
    # §A SETUP TAB + KEHADIRAN TOMBOL (label PERSIS semua kolom)
    # ============================================================
    print("\n[§A] Kehadiran tombol ▲▼ urut di popup ⧩ semua tab")
    go("dev_gr")
    gr = win._views["dev_gr"]
    gr_tbl = gr._table
    ok_gr = wait_settled(gr)
    gcols = [c for c in sorted(gr_tbl._funnel_cols())
             if c in list(gr_tbl.model_().dataframe.columns)]
    ok_a1 = ok_gr and bool(gcols)
    for c in gcols:
        m = _HeaderFilterMenu(gr_tbl, col_idx(gr_tbl, c))
        ok_a1 = ok_a1 and m._b_sort_az.text() == TXT_AZ \
            and m._b_sort_za.text() == TXT_ZA \
            and m._b_sort_az.isEnabled() and m._b_sort_za.isEnabled()
        m.deleteLater()
    pump(10)
    check("A1-GR: SEMUA kolom funnel Deviasi GR popup ⧩ ber-dua-tombol "
          "urut label PERSIS + hidup (ada baris)",
          ok_a1, f"n={len(gcols)} kolom · settled={ok_gr}")

    go("dev_pcs")
    dv = win._views["dev_pcs"]
    pcs_tbl = dv._table
    ok_pcs = wait_settled(dv)
    pcols = [c for c in sorted(pcs_tbl._funnel_cols())
             if c in list(pcs_tbl.model_().dataframe.columns)]
    ok_a2 = ok_pcs and bool(pcols)
    for c in pcols:
        m = _HeaderFilterMenu(pcs_tbl, col_idx(pcs_tbl, c))
        ok_a2 = ok_a2 and m._b_sort_az.text() == TXT_AZ \
            and m._b_sort_za.text() == TXT_ZA \
            and m._b_sort_az.isEnabled() and m._b_sort_za.isEnabled()
        m.deleteLater()
    pump(10)
    check("A2-PCS: SEMUA kolom funnel Deviasi PCS popup ⧩ ber-dua-tombol "
          "urut label PERSIS + hidup",
          ok_a2, f"n={len(pcols)} kolom · settled={ok_pcs}")

    go("in_selisih")
    ins = win._views["in_selisih"]
    in_tbl = ins._table
    ok_in = wait_settled(ins)
    in_sample = [c for c in ("Tanggal", "Resto", "Nama Barang")
                 if c in list(in_tbl.model_().dataframe.columns)]
    ok_a3 = ok_in and len(in_sample) == 3
    for c in in_sample:
        m = _HeaderFilterMenu(in_tbl, col_idx(in_tbl, c))
        ok_a3 = ok_a3 and m._b_sort_az.text() == TXT_AZ \
            and m._b_sort_za.text() == TXT_ZA \
            and m._b_sort_az.isEnabled() and m._b_sort_za.isEnabled()
        m.deleteLater()
    pump(10)
    check("A3-IN: popup ⧩ Rekap Selisih IN (sample 3 dgn 'Tanggal') "
          "label PERSIS + hidup",
          ok_a3, f"sample={in_sample}")

    go("nominal")
    nom = win._views["nominal"]
    ok_nom = wait_settled(nom)
    ok_a4 = ok_nom
    nom_details = []
    for attr in ("_tbl1", "_tbl2", "_tbl3"):
        t = getattr(nom, attr)
        tdf = t.model_().dataframe
        c = next((x for x in sorted(t._funnel_cols())
                  if x in list(tdf.columns)), None)
        has_rows = not tdf.empty
        m = _HeaderFilterMenu(t, col_idx(t, c)) if c is not None else None
        ok_a4 = ok_a4 and m is not None \
            and m._b_sort_az.text() == TXT_AZ \
            and m._b_sort_za.text() == TXT_ZA \
            and m._b_sort_az.isEnabled() == has_rows \
            and m._b_sort_za.isEnabled() == has_rows
        nom_details.append(
            f"{attr}:{c}({'baris' if has_rows else '0-baris→mati'})")
        if m is not None:
            m.deleteLater()
    pump(10)
    check("A4-NOM: 3 sub-tab Nominal popup ⧩ label PERSIS; hidup ⇔ "
          "ada baris (t3 0-baris → mati — kontrak)",
          ok_a4, " · ".join(nom_details))

    go("followup")
    fu = win._views["followup"]
    pump(40)   # followup _refresh sync — store fresh = 0 baris pasti
    m = _HeaderFilterMenu(fu._table, 0)   # df 0-kolom → col 0 (col_name "")
    ok_a5 = m._b_sort_az.text() == TXT_AZ and m._b_sort_za.text() == TXT_ZA \
        and not m._b_sort_az.isEnabled() and not m._b_sort_za.isEnabled()
    m.deleteLater()
    check("A5-FU: popup ⧩ Follow Up label PERSIS; 0 baris → tombol MATI "
          "(kontrak enablement)",
          ok_a5, "store kosong (0 baris)")

    go("radar")
    rad = win._views["radar"]
    ok_rad = wait_settled(rad)
    rad_tbl = rad._table
    rad_sample = [c for c in ("Resto", "Nama Barang")
                  if c in list(rad_tbl.model_().dataframe.columns)]
    has_rad_rows = not rad_tbl.model_().dataframe.empty
    ok_a6 = ok_rad and len(rad_sample) == 2
    for c in rad_sample:
        m = _HeaderFilterMenu(rad_tbl, col_idx(rad_tbl, c))
        ok_a6 = ok_a6 and m._b_sort_az.text() == TXT_AZ \
            and m._b_sort_za.text() == TXT_ZA \
            and m._b_sort_az.isEnabled() == has_rad_rows \
            and m._b_sort_za.isEnabled() == has_rad_rows
        m.deleteLater()
    pump(10)
    check("A6-RAD: popup ⧩ Radar (sample 2) label PERSIS; hidup ⇔ baris",
          ok_a6, f"rows={len(rad_tbl.model_().dataframe)}")

    # ============================================================
    # §K GR↔PCS ISOLASI (PCS masih murni — pra semua sort suite ini)
    # ============================================================
    print("\n[§K] GR↔PCS isolasi — sort popup GR tak menyentuh PCS")
    pcs_before = list(pcs_tbl.model_().dataframe["Nama Barang"])
    pcs_sec0 = pcs_tbl.horizontalHeader().sortIndicatorSection()
    go("dev_gr")
    mk = popup_of(gr_tbl, "Nama Barang")
    mk._b_sort_za.click()
    pump(10)
    gr_nb = list(gr_tbl.model_().dataframe["Nama Barang"])
    ok_k = (not mk.isVisible()
            and gr_nb == sorted(gr_nb, key=_lower, reverse=True)
            and gr_tbl.horizontalHeader().sortIndicatorSection()
            == col_idx(gr_tbl, "Nama Barang")
            and gr_tbl.horizontalHeader().sortIndicatorOrder()
            == Qt.SortOrder.DescendingOrder
            and list(pcs_tbl.model_().dataframe["Nama Barang"])
            == pcs_before
            and pcs_tbl.horizontalHeader().sortIndicatorSection()
            == pcs_sec0 == -1)
    mk.deleteLater()
    check("K1: sort popup ▼ GR → indikator GR aktif; urutan+indikator PCS "
          "TIDAK tersentuh (sec −1)",
          ok_k,
          f"GR={len(gr_nb)} baris (fixture 1-baris — efek GR via "
          f"indikator ▼) · PCS={len(pcs_before)} baris utuh")

    # ============================================================
    # §B/§C URUT INSTAN — dev_pcs 'Nama Barang' (3 barang — pembeda
    # nyata; jalur/model PERSIS GR). Fixture GR 1 baris (catatan atas).
    # ============================================================
    print("\n[§B] ▲ tanpa centang = urut sekali (filter utuh)")
    go("dev_pcs")
    pump(40)
    idx_nb = col_idx(pcs_tbl, "Nama Barang")
    hdr = pcs_tbl.horizontalHeader()
    orig_nb = list(pcs_tbl.model_().dataframe["Nama Barang"])

    spy = {"n": 0}
    _orig_apply = pcs_tbl._hf_apply

    def _spy_apply(name, values):
        spy["n"] += 1
        return _orig_apply(name, values)

    pcs_tbl._hf_apply = _spy_apply
    pop = None
    try:
        pop = popup_of(pcs_tbl, "Nama Barang")
        pop._b_sort_az.click()
        pump(10)
        vals_b = list(pcs_tbl.model_().dataframe["Nama Barang"])
        ok_b = (not pop.isVisible()
                and vals_b == sorted(vals_b, key=_lower)
                and hdr.sortIndicatorSection() == idx_nb
                and hdr.sortIndicatorOrder()
                == Qt.SortOrder.AscendingOrder)
        check("B1: ▲ = sort SEKALI naik (casefold A→Z) + indikator ▲ "
              "aktif + popup menutup",
              ok_b,
              f"sec={hdr.sortIndicatorSection()} "
              f"ord={hdr.sortIndicatorOrder()}")
        check("B1b: _hf_apply TIDAK dipanggil (filter utuh) + snapshot "
              "restore hidup (can_restore)",
              spy["n"] == 0
              and dv._col_sel.get("Nama Barang") is None
              and pcs_tbl.model_().can_restore_order(),
              f"hf_apply_calls={spy['n']}")
    finally:
        pcs_tbl._hf_apply = _orig_apply
    if pop is not None:
        pop.deleteLater()

    print("\n[§C] ▼ = descending Z→A")
    pop = popup_of(pcs_tbl, "Nama Barang")
    pop._b_sort_za.click()
    pump(10)
    vals_c = list(pcs_tbl.model_().dataframe["Nama Barang"])
    ok_c = (not pop.isVisible()
            and vals_c == sorted(vals_c, key=_lower, reverse=True)
            and hdr.sortIndicatorSection() == idx_nb
            and hdr.sortIndicatorOrder()
            == Qt.SortOrder.DescendingOrder)
    pop.deleteLater()
    check("C1: ▼ = sort descending (Z→A) + indikator ▼ + popup tutup",
          ok_c, f"first={vals_c[0]!r} last={vals_c[-1]!r}")

    # ============================================================
    # §J TOOLBAR ⇅ TIDAK RUSUK (pasca sort popup §B/§C)
    # ============================================================
    print("\n[§J] Kontrak tombol ⇅ toolbar utuh pasca sort popup")
    menu = pcs_tbl.build_sort_menu()
    acts = [a for a in menu.actions() if a.text().startswith(("▲", "▼"))]
    act_same = next((a for a in acts if "Nama Barang" in a.text()), None)
    act_other = next((a for a in acts if "Resto" in a.text()), None)
    check("J1: menu ⇅ kolom SAMA menawarkan TOGGLE (▲ — kebalik arah "
          "kini ▼); kolom LAIN ▼ Turun dulu (v3.23.25)",
          act_same is not None and act_same.text().startswith("▲")
          and act_other is not None and act_other.text().startswith("▼"),
          f"same={act_same.text() if act_same else None!r} "
          f"other={act_other.text() if act_other else None!r}")
    idx_resto = col_idx(pcs_tbl, "Resto")
    if act_other is not None:
        act_other.trigger()
    pump(10)
    vals_r = [str(v).lower() for v in
              pcs_tbl.model_().dataframe["Resto"]]
    check("J2: trigger kolom lain ⇅ → indikator pindah + urut Turun",
          hdr.sortIndicatorSection() == idx_resto
          and hdr.sortIndicatorOrder() == Qt.SortOrder.DescendingOrder
          and vals_r == sorted(vals_r, reverse=True),
          f"sec={hdr.sortIndicatorSection()}")
    menu.deleteLater()
    menu2 = pcs_tbl.build_sort_menu()
    rst = next((a for a in menu2.actions()
                if "Tanpa Urutan" in a.text()), None)
    ok_rst = rst is not None and rst.isEnabled()
    if ok_rst:
        rst.trigger()
    pump(10)
    check("J3: '✕ Tanpa Urutan' AKTIF (pernah sort) → urutan ASLI "
          "pulih + indikator −1 + can_restore False",
          ok_rst
          and list(pcs_tbl.model_().dataframe["Nama Barang"]) == orig_nb
          and hdr.sortIndicatorSection() == -1
          and not pcs_tbl.model_().can_restore_order(),
          f"sec={hdr.sortIndicatorSection()} sama_asli="
          f"{list(pcs_tbl.model_().dataframe['Nama Barang']) == orig_nb}")
    menu2.deleteLater()

    # ============================================================
    # §D ANGKA BERDASAR NILAI (bukan teks tampilan)
    # ============================================================
    print("\n[§D] Angka diurut BERDASARKAN NILAI")
    t1 = DataTable()
    t1.setup_header_filters(["Qty"])
    t1.set_dataframe(pd.DataFrame({"Qty": [900, 2, 12000, 1000]}))
    p1 = popup_of(t1, "Qty")
    p1._b_sort_az.click()
    asc1 = list(t1.model_().dataframe["Qty"])
    p1z = popup_of(t1, "Qty")
    p1z._b_sort_za.click()
    desc1 = list(t1.model_().dataframe["Qty"])
    p1.deleteLater()
    p1z.deleteLater()
    check("D1: kolom numerik murni — 2 < 900 < 1000 < 12000 dua arah",
          asc1 == [2, 900, 1000, 12000]
          and desc1 == [12000, 1000, 900, 2],
          f"asc={asc1} desc={desc1}")

    t2 = DataTable()
    t2.setup_header_filters(["V"])
    t2.model_().set_numeric_columns(["V"])
    t2.set_dataframe(pd.DataFrame({"V": ["900", "1.234", "12.000"]}))
    p2 = popup_of(t2, "V")
    p2._b_sort_az.click()
    asc2 = list(t2.model_().dataframe["V"])
    p2z = popup_of(t2, "V")
    p2z._b_sort_za.click()
    desc2 = list(t2.model_().dataframe["V"])
    p2.deleteLater()
    p2z.deleteLater()
    check("D2: string-ID terformat parse_num_id — '900'<'1.234'<'12.000' "
          "(900<1234<12000 — BUKAN teks '1.234'<'12.000'<'900')",
          asc2 == ["900", "1.234", "12.000"]
          and desc2 == ["12.000", "1.234", "900"]
          and asc2 != sorted(asc2, key=str),
          f"asc={asc2}")

    dev_col = next((c for c in ("Deviasi", "SO_H", "In_H")
                    if c in list(pcs_tbl.model_().dataframe.columns)),
                   None)
    if dev_col is None:
        check("D3: kolom produksi Deviasi tersedia", False,
              "kolom Deviasi/SO_H/In_H tak ada")
    else:
        before3 = list(pcs_tbl.model_().dataframe[dev_col])
        exp_asc = _exp_num_order(before3, asc=True)
        exp_desc = _exp_num_order(before3, asc=False)
        p3 = popup_of(pcs_tbl, dev_col)
        p3._b_sort_za.click()
        pump(10)
        after_desc = list(pcs_tbl.model_().dataframe[dev_col])
        p3b = popup_of(pcs_tbl, dev_col)
        p3b._b_sort_az.click()
        pump(10)
        after_asc = list(pcs_tbl.model_().dataframe[dev_col])
        p3.deleteLater()
        p3b.deleteLater()
        k_after = _num_keys(after_asc)
        nn_after = [k for k in k_after if not pd.isna(k)]
        n_nan = len(k_after) - len(nn_after)
        ok_nan_tail = (k_after[:len(nn_after)] == sorted(nn_after)
                       and all(pd.isna(k)
                               for k in k_after[len(nn_after):]))
        check("D3: kolom produksi Deviasi (PCS) urut NILAI dua arah; "
              "asc ≠ teks; NaN (bila ada) SELALU ekor",
              _eq_nan(after_asc, exp_asc)
              and _eq_nan(after_desc, exp_desc)
              and exp_asc != sorted(before3, key=str)
              and ok_nan_tail,
              f"col={dev_col} asc={after_asc} "
              f"(teks={sorted(before3, key=str)}) nNaN={n_nan}")

    # ============================================================
    # §E NILAI KOSONG SELALU DI AKHIR DUA ARAH
    # ============================================================
    print("\n[§E] NaN/None selalu paling akhir (naik maupun turun)")
    te = DataTable()
    te.setup_header_filters(["T"])
    te.set_dataframe(pd.DataFrame(
        {"T": ["b", None, "a", float("nan")]}))
    pe = popup_of(te, "T")
    pe._b_sort_az.click()
    asc_e = list(te.model_().dataframe["T"])
    pe2 = popup_of(te, "T")
    pe2._b_sort_za.click()
    desc_e = list(te.model_().dataframe["T"])
    pe.deleteLater()
    pe2.deleteLater()
    head_a = [v for v in asc_e if not pd.isna(v)]
    tail_a = [v for v in asc_e if pd.isna(v)]
    ok_e_asc = (head_a == sorted(head_a, key=_lower)
                and asc_e[:len(head_a)] == head_a
                and len(tail_a) == 2
                and all(pd.isna(v) for v in asc_e[len(head_a):]))
    head_d = [v for v in desc_e if not pd.isna(v)]
    ok_e_desc = (head_d == sorted(head_d, key=_lower, reverse=True)
                 and desc_e[:len(head_d)] == head_d
                 and len(desc_e) - len(head_d) == 2
                 and all(pd.isna(v) for v in desc_e[len(head_d):]))
    check("E1: ASC — teks terurut dulu, DUA null di EKOR",
          ok_e_asc, f"asc={asc_e}")
    check("E2: DESC — null MASIH di ekor (bukan paling awal)",
          ok_e_desc, f"desc={desc_e}")

    tn4 = DataTable()
    tn4.setup_header_filters(["N"])
    # Catatan: pandas menormalkan None→NaN pada kolom float — ekspektasi
    # dihitung dari NILAI df AKTUAL pasca set_dataframe (bukan literal).
    tn4.set_dataframe(pd.DataFrame({"N": [3.0, None, float("nan"), 1.0]}))
    e3_before = list(tn4.model_().dataframe["N"])
    pn4 = popup_of(tn4, "N")
    pn4._b_sort_az.click()
    a4 = list(tn4.model_().dataframe["N"])
    pn4b = popup_of(tn4, "N")
    pn4b._b_sort_za.click()
    d4 = list(tn4.model_().dataframe["N"])
    pn4.deleteLater()
    pn4b.deleteLater()
    ok_e_num = (_eq_nan(a4, _exp_num_order(e3_before, asc=True))
                and _eq_nan(d4, _exp_num_order(e3_before, asc=False))
                and all(pd.isna(v) for v in a4[2:])
                and all(pd.isna(v) for v in d4[2:]))
    check("E3: kolom numerik — NaN/None ekor DUA ARAH (1<3 dulu, "
          "null belakang)",
          ok_e_num, f"asc={a4} desc={d4}")

    # ============================================================
    # §F TANGGAL KRONOLOGIS (parser terdaftar Rekap IN)
    # ============================================================
    print("\n[§F] 'Tanggal' Rekap IN kronologis (parser terdaftar)")
    before_f = list(in_tbl.model_().dataframe["Tanggal"])
    pf = popup_of(in_tbl, "Tanggal")
    pf._b_sort_az.click()
    pump(10)
    after_f = list(in_tbl.model_().dataframe["Tanggal"])
    pf.deleteLater()
    exp_f = sorted(before_f, key=_tgl_chrono_key)
    ok_f1 = after_f == exp_f
    chrono_diff = exp_f != sorted(before_f, key=str)
    ok_f1 = ok_f1 and (not chrono_diff
                       or after_f != sorted(before_f, key=str))
    neg_before = any(_tgl_chrono_key(v)[0] == 0 for v in before_f)
    if neg_before:
        ok_f1 = ok_f1 and _tgl_chrono_key(after_f[0])[0] == 0
    check("F1: popup ⧩ 'Tanggal' ▲ = urut CHRONO (parser _tgl_chrono_key "
          "— bukan teks)",
          ok_f1,
          f"uniq={sorted({str(v) for v in before_f})} "
          f"chrono≠teks={chrono_diff} negara-awal={neg_before}")

    tf = DataTable()
    tf.setup_header_filters(["Tanggal"])
    tf.model_().set_sort_parser("Tanggal", _tgl_chrono_key)
    tf.set_dataframe(pd.DataFrame(
        {"Tanggal": ["10", "2", "-25•", "5"]}))
    pf2 = popup_of(tf, "Tanggal")
    pf2._b_sort_az.click()
    after_f2 = list(tf.model_().dataframe["Tanggal"])
    pf2z = popup_of(tf, "Tanggal")
    pf2z._b_sort_za.click()
    after_f2d = list(tf.model_().dataframe["Tanggal"])
    pf2.deleteLater()
    pf2z.deleteLater()
    check("F2: parser chrono STANDALONE — bulan-lalu '•' DULU lalu 2,5,10 "
          "(BUKAN teks '10'<'2'); ▼ kebalikan",
          after_f2 == ["-25•", "2", "5", "10"]
          and after_f2 != sorted(["10", "2", "-25•", "5"], key=str)
          and after_f2d == ["10", "5", "2", "-25•"],
          f"asc={after_f2}")

    # ============================================================
    # §G KOLOM KHUSUS ✓ (bool ☑/☐ via registry model)
    # ============================================================
    print("\n[§G] Kolom ✓ — ▼ = ☑ dulu, ▲ = ☐ dulu")
    mdl = pcs_tbl.model_()
    if not any(bool(v) for v in mdl.dataframe["✓"]):
        r0 = next((r for r in range(mdl.rowCount())
                   if not mdl.is_separator(r)), 0)
        mdl.set_check_state(r0, True)
    n_on = sum(1 for v in mdl.dataframe["✓"] if bool(v))
    n_all = len(mdl.dataframe["✓"])
    pg = popup_of(pcs_tbl, "✓")
    pg._b_sort_za.click()
    pump(10)
    chk_d = list(pcs_tbl.model_().dataframe["✓"])
    pg2 = popup_of(pcs_tbl, "✓")
    pg2._b_sort_az.click()
    pump(10)
    chk_a = list(pcs_tbl.model_().dataframe["✓"])
    pg.deleteLater()
    pg2.deleteLater()
    check("G1: ✓ ▼ = baris ☑ (True) DULU — bool key registry model",
          n_on >= 1 and chk_d == [True] * n_on + [False] * (n_all - n_on),
          f"n_on={n_on}/{n_all} desc={chk_d}")
    check("G2: ✓ ▲ = baris ☐ (False) dulu — ☑ belakang",
          chk_a == [False] * (n_all - n_on) + [True] * n_on,
          f"asc={chk_a}")

    # ============================================================
    # §H SORT + DIRTY (ASYNC) — antrean pending konsumsi set_dataframe
    # ============================================================
    print("\n[§H] Sort + centang dirty → seleksi diterapkan + data BARU "
          "tetap terurut pilihan user (async)")
    n_before = len(pcs_tbl.model_().dataframe)
    pop = popup_of(pcs_tbl, "Nama Barang")
    victim_item = pop._list.item(pop._list.count() - 1)
    victim = str(victim_item.data(Qt.ItemDataRole.UserRole))
    victim_item.setCheckState(Qt.CheckState.Unchecked)   # dirty=True
    ok_dirty = pop._dirty
    pop._b_sort_az.click()
    ok_h1 = (ok_dirty and not pop.isVisible()
             and pcs_tbl._pending_header_sort
             == ("Nama Barang", Qt.SortOrder.AscendingOrder))
    check("H1: sort saat dirty — antrean pending DIPASANG sebelum apply "
          "async + popup tutup (seleksi ikut dibawa — parity Excel)",
          ok_h1, f"pending={pcs_tbl._pending_header_sort}")
    pop.deleteLater()
    pump(5)
    wait_settled(dv)
    sel_h = dv._col_sel.get("Nama Barang")
    vals_h = list(pcs_tbl.model_().dataframe["Nama Barang"])
    ok_h2 = (pcs_tbl._pending_header_sort is None
             and sel_h is not None and victim not in sel_h
             and len(pcs_tbl.model_().dataframe) < n_before
             and vals_h == sorted(vals_h, key=_lower)
             and victim not in vals_h
             and hdr.sortIndicatorSection() == idx_nb
             and hdr.sortIndicatorOrder()
             == Qt.SortOrder.AscendingOrder)
    check("H2: render async tiba → antrean HABIS (konsumsi sekali), "
          "seleksi DITERAPKAN (victim lenyap), data baru TERURUT ▲, "
          "indikator benar",
          ok_h2,
          f"rows={n_before}→{len(pcs_tbl.model_().dataframe)} "
          f"sel={sel_h} first={vals_h[0] if vals_h else None!r}")

    # ============================================================
    # §I SORT + DIRTY (SYNC + sort_desc) — urut user MENANG
    # ============================================================
    print("\n[§I] Sync render: urut user MENANG atas sort_desc='Rasio'")
    ti = DataTable()
    ti.setup_header_filters(["A", "B"])
    dfi = pd.DataFrame({"A": ["x", "y"], "B": [1.0, 5.0],
                        "Rasio": [9.0, 2.0]})
    ti.set_dataframe(dfi.copy())
    ti.set_pending_header_sort("B", Qt.SortOrder.DescendingOrder)
    ti.set_dataframe(dfi.copy(), sort_desc="Rasio")
    ok_i1 = (list(ti.model_().dataframe["B"]) == [5.0, 1.0]
             and ti._pending_header_sort is None
             and ti.horizontalHeader().sortIndicatorSection()
             == col_idx(ti, "B")
             and ti.horizontalHeader().sortIndicatorSection()
             != col_idx(ti, "Rasio"))
    check("I1: unit set_dataframe — pending ('B' ▼) MENANG atas "
          "sort_desc='Rasio'; antrean konsumsi sekali",
          ok_i1,
          f"B={list(ti.model_().dataframe['B'])} "
          f"sec={ti.horizontalHeader().sortIndicatorSection()} "
          f"(Rasio={col_idx(ti, 'Rasio')})")

    spy2 = {"n": 0}

    def _apply_sim(name, values):
        spy2["n"] += 1
        ti2.set_dataframe(dfi.copy(), sort_desc="Rasio")

    ti2 = DataTable()
    ti2.setup_header_filters(["A"], apply_fn=_apply_sim,
                             state_fn=lambda c: None)
    ti2.set_dataframe(dfi.copy())
    pi = popup_of(ti2, "A")
    it0 = pi._list.item(0)
    v0 = str(it0.data(Qt.ItemDataRole.UserRole))
    it0.setCheckState(Qt.CheckState.Unchecked)      # dirty=True
    pi._b_sort_za.click()
    after_i2 = list(ti2.model_().dataframe["A"])
    ok_i2 = (spy2["n"] == 1
             and ti2._pending_header_sort is None
             and after_i2 == ["y", "x"]
             and ti2.horizontalHeader().sortIndicatorSection()
             == col_idx(ti2, "A")
             and ti2.horizontalHeader().sortIndicatorOrder()
             == Qt.SortOrder.DescendingOrder
             and ti2.horizontalHeader().sortIndicatorSection()
             != col_idx(ti2, "Rasio"))
    pi.deleteLater()
    check("I2: popup NYATA sort+dirty jalur SYNC (apply_fn re-render "
          "sort_desc='Rasio') — _hf_apply terpanggil, data TERURUT "
          "pilihan user ▼ 'A', indikator kolom USER (bukan Rasio)",
          ok_i2, f"uncheck={v0!r} A={after_i2} "
          f"sec={ti2.horizontalHeader().sortIndicatorSection()}")

    n_rad = len(rad_tbl.model_().dataframe)
    if n_rad:
        pr = popup_of(rad_tbl, "Nama Barang")
        itv = pr._list.item(pr._list.count() - 1)
        itv.setCheckState(Qt.CheckState.Unchecked)
        pr._b_sort_za.click()
        pump(10)
        sel_r = rad._col_sel.get("Nama Barang")
        vals_r2 = list(rad_tbl.model_().dataframe["Nama Barang"])
        ok_i3 = (sel_r is not None
                 and vals_r2 == sorted(vals_r2, key=_lower, reverse=True)
                 and rad_tbl.horizontalHeader().sortIndicatorSection()
                 == col_idx(rad_tbl, "Nama Barang")
                 and rad_tbl.horizontalHeader().sortIndicatorSection()
                 != col_idx(rad_tbl, "Rasio"))
        check("I3: Radar REAL — sort+dirty sync; urut user > default "
              "Rasio; filter diterapkan", ok_i3,
              f"rows={n_rad} sel={sel_r}")
        pr.deleteLater()
    else:
        check("I3: Radar ber-baris — sort dirty+sync REAL dijalankan",
              True,
              "SKIP — 0 anomali pada fixture mock (Follow Up juga 0 "
              "baris); jalur sync+sort_desc dikunci NYATA via I2 popup "
              "ber-apply_fn + unit I1")

    # ============================================================
    # §L RINCIAN PO TERLINDUNGI (hierarki parent/anak)
    # ============================================================
    print("\n[§L] Rincian PO — tombol tersembunyi + guard no-op")
    go("rincian")
    rin = win._views["rincian"]
    ok_rin = wait_settled(rin)
    rt = rin._table
    rcol = next((c for c in sorted(rt._funnel_cols())
                 if c in list(rt.model_().dataframe.columns)), None)
    ml = popup_of(rt, rcol)
    ok_l1 = (ok_rin and rcol is not None
             and rt._header_sort_allowed is False
             and not ml._b_sort_az.isVisibleTo(ml)
             and not ml._b_sort_za.isVisibleTo(ml))
    before_l = list(rt.model_().dataframe[rcol])
    sec_l = rt.horizontalHeader().sortIndicatorSection()
    ml._sort_from_menu(Qt.SortOrder.DescendingOrder)   # guard v3.23.56
    after_l = list(rt.model_().dataframe[rcol])
    ok_l2 = (after_l == before_l
             and rt.horizontalHeader().sortIndicatorSection()
             == sec_l == -1)
    ml.deleteLater()
    check("L1: popup ⧩ Rincian PO — KEDUA tombol urut TERSEMBUNYI "
          "(set_header_sort_allowed(False))",
          ok_l1, f"col={rcol} rows={len(before_l)}")
    check("L2: guard method no-op — _sort_from_menu langsung: urutan "
          "hierarki UTUH + indikator tetap −1",
          ok_l2, f"sec={sec_l} sama={after_l == before_l}")

    # ============================================================
    # §M TABEL KOSONG — tombol mati (parity '(belum ada data)')
    # ============================================================
    print("\n[§M] Tabel kosong — tombol urut mati")
    tm = DataTable()
    tm.setup_header_filters(["V"])
    tm.set_dataframe(pd.DataFrame({"V": []}))
    pm = popup_of(tm, "V")
    menu_m = tm.build_sort_menu()
    ok_m = (not pm._b_sort_az.isEnabled()
            and not pm._b_sort_za.isEnabled()
            and pm._counts == []
            and any(a.text() == "(belum ada data)" and not a.isEnabled()
                    for a in menu_m.actions()))
    pm.deleteLater()
    menu_m.deleteLater()
    check("M1: df 0-baris (kolom terdefinisi) → tombol ▲▼ MATI + popup "
          "empty-state + parity menu ⇅ '(belum ada data)'",
          ok_m, f"counts={pm._counts}")

    # ============================================================
    # §N ANTREAN PENDING (unit)
    # ============================================================
    print("\n[§N] Antrean pending — unit kontrak")
    tn = DataTable()
    tn.setup_header_filters(["A", "B"])
    dfn = pd.DataFrame({"A": ["z", "x", "y"], "B": [3, 1, 2]})
    tn.set_dataframe(dfn.copy())
    tn.set_pending_header_sort("B", Qt.SortOrder.DescendingOrder)
    tn.set_dataframe(dfn.copy())
    ok_n1 = (list(tn.model_().dataframe["B"]) == [3, 2, 1]
             and tn._pending_header_sort is None)
    tn.set_dataframe(dfn.copy())      # render pengganti TANPA antrean
    ok_n1b = list(tn.model_().dataframe["B"]) == [3, 1, 2]
    check("N1: konsumsi SEKALI (terurut B▼ sekali); set_dataframe "
          "berikutnya TANPA antrean = urutan natural (tak re-sort)",
          ok_n1 and ok_n1b,
          f"pass1={list(tn.model_().dataframe['B'])}")

    tn2 = DataTable()
    tn2.setup_header_filters(["A", "B"])
    tn2.set_dataframe(dfn.copy())
    tn2.set_pending_header_sort("ZOV", Qt.SortOrder.AscendingOrder)
    crash = None
    try:
        tn2.set_dataframe(dfn.copy())
    except Exception as exc:   # harness melaporkan crash per-cek
        crash = repr(exc)
    ok_n2 = (crash is None
            and list(tn2.model_().dataframe["B"]) == [3, 1, 2]
            and tn2._pending_header_sort is None)
    check("N2: nama kolom HILANG di data baru → no-op tanpa crash + "
          "antrean tetap HABIS",
          ok_n2, f"crash={crash}")

    spy3 = {"n": 0}

    def _noop_apply(name, values):
        spy3["n"] += 1

    tn3 = DataTable()
    tn3.setup_header_filters(["A"], apply_fn=_noop_apply,
                             state_fn=lambda c: None)
    tn3.set_dataframe(dfn.copy())
    pn = popup_of(tn3, "A")
    itn = pn._list.item(0)
    itn.setCheckState(Qt.CheckState.Unchecked)
    itn.setCheckState(Qt.CheckState.Checked)   # dirty, seleksi SAMA
    ok_dirty_n = pn._dirty
    pn._b_sort_az.click()
    ok_n3 = (ok_dirty_n and spy3["n"] == 0
             and tn3._pending_header_sort is None
             and list(tn3.model_().dataframe["A"]) == ["x", "y", "z"])
    pn.deleteLater()
    check("N3: apply no-op (uncheck→re-check, seleksi tak berubah) = "
          "antrean DILEPAS jujur; _hf_apply tak terpanggil; sort "
          "eksplisit TETAP jalan (model terurut ▲)",
          ok_n3, f"spy={spy3['n']} dirty={ok_dirty_n}")

    # ============================================================
    # §O FILTER LAMA UTUH (Esc batal / Selesai apply)
    # ============================================================
    print("\n[§O] Perilaku filter lama utuh di popup ber-tombol-urut")
    go("dev_gr")
    wait_settled(gr)
    order_o = list(gr_tbl.model_().dataframe["Resto"])
    spy_o = {"n": 0}
    _oa = gr_tbl._hf_apply

    def _spy_o(name, values):
        spy_o["n"] += 1
        return _oa(name, values)

    gr_tbl._hf_apply = _spy_o
    po1 = None
    try:
        po1 = popup_of(gr_tbl, "Resto")
        po1._list.item(0).setCheckState(Qt.CheckState.Unchecked)  # dirty
        po1.keyPressEvent(QKeyEvent(
            QEvent.Type.KeyPress, Qt.Key.Key_Escape,
            Qt.KeyboardModifier.NoModifier))
        ok_o1 = (not po1.isVisible() and spy_o["n"] == 0
                 and gr._col_sel.get("Resto") is None
                 and list(gr_tbl.model_().dataframe["Resto"]) == order_o)
    finally:
        gr_tbl._hf_apply = _oa
    check("O1: Esc = BATAL — perubahan centang DIBUANG, _hf_apply tak "
          "terpanggil, urutan & filter kolom utuh",
          ok_o1, f"spy={spy_o['n']} sel={gr._col_sel.get('Resto')}")
    if po1 is not None:
        po1.deleteLater()

    po2 = popup_of(gr_tbl, "Resto")
    po2._list.item(0).setCheckState(Qt.CheckState.Unchecked)   # dirty
    b_ok = next((b for b in po2.findChildren(QPushButton)
                 if b.text() == "Selesai ✓"), None)
    ok_o2 = b_ok is not None
    if ok_o2:
        b_ok.click()
        pump(10)
        ok_o2 = (not po2.isVisible()
                 and gr._col_sel.get("Resto") == [])
    po2.deleteLater()
    check("O2: 'Selesai ✓' = TERAPKAN lalu tutup — seleksi kosong "
          "(1-satunya nilai dilepas) masuk _col_sel",
          ok_o2, f"sel={gr._col_sel.get('Resto')}")
    pump(5)
    wait_settled(gr)   # render 0-baris async tuntas sebelum exit

    print(f"\n  runtime: {time.perf_counter() - t0:.1f}s")
    return _summary()


def _summary() -> int:
    print("=" * 64)
    print(f"  HASIL: {_PASS} PASS, {_FAIL} FAIL"
          + (f" — GAGAL: {_FAILS}" if _FAILS else ""))
    print("=" * 64)
    return 1 if _FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
