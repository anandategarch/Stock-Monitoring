"""test_calc_audit.py — regression suite DEEP AUDIT v3.23.5 (kebenaran
perhitungan semua tab + hardening pipeline).

Suite pendamping (murni pandas — TANPA Qt/Tk, jalan di runner apapun):
setiap fix hasil audit v3.23.5 wajib punya cek di sini. Terpisah dari
test_mock (E2E Tk penuh) supaya jalur headless cepat & deterministik.

Jalankan: python3 test_calc_audit.py  (exit 0 = semua PASS)
"""
from __future__ import annotations

import sys
import tempfile
import traceback
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

_PASS = 0
_FAIL = 0
_FAILS: list[str] = []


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


def section(title: str) -> None:
    print(f"\n=== {title} ===")


def _mk_xlsx(path: Path, sheets: dict[str, tuple[list, list[list]]],
             header_row: int = 1) -> None:
    """Buat workbook: {sheet_name: (headers, rows)} — header di baris
    `header_row` (1-based), rows setelahnya."""
    wb = openpyxl.Workbook()
    first = True
    for name, (headers, rows) in sheets.items():
        ws = wb.active if first else wb.create_sheet()
        first = False
        ws.title = str(name)[:31]
        for i in range(1, header_row):
            ws.cell(row=i, column=1, value=f"Metadata {i}")
        for c, h in enumerate(headers, 1):
            ws.cell(row=header_row, column=c, value=h)
        for r, row in enumerate(rows, header_row + 1):
            for c, v in enumerate(row, 1):
                if v is not None:
                    ws.cell(row=r, column=c, value=v)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    wb.close()


# ============================================================
# §A fn_4205 — guard kolom identitas (audit 1-b#1)
# ============================================================
def sec_fn_4205() -> None:
    section("A. fn_4205 — guard kolom identitas (v3.23.5)")
    from src.pipeline.fn_4205 import _EMPTY_COLUMNS_4205, fn_4205

    hdr = ["Nomor #Terima", "Gudang #Terima", "Tanggal #Terima",
           "Nama Barang", "#Qty. Terkecil", "#Tgl/Jam Pembuatan IT"]
    rows = [["IT.2026.09.1", "GUDANG BANDUNG (MLGPAR)",
             "2026-09-05", "GULA", 10, "2026-09-04 10:30:00"]]

    with tempfile.TemporaryDirectory(prefix="ta4205_") as td:
        # A1 — header identitas digeser (Gudang #Terima → Gudang Tujuan)
        p = Path(td) / "a.xlsx"
        _mk_xlsx(p, {"#42.05. Rincian Pemindahan Bara": (
            ["Nomor #Terima", "Gudang Tujuan", "Tanggal #Terima",
             "Nama Barang", "#Qty. Terkecil", "#Tgl/Jam Pembuatan IT"],
            rows)}, header_row=5)
        out = fn_4205(td)
        check("A1: ident hilang → 0 baris + schema standar (bukan baris NA phantom)",
              out.empty and list(out.columns) == _EMPTY_COLUMNS_4205,
              f"rows={len(out)} cols={list(out.columns)}")

        # A2 — Nama Barang hilang → idem (dulu baris <NA> lolos)
        td2 = Path(tempfile.mkdtemp(prefix="ta4205b_"))
        _mk_xlsx(td2 / "b.xlsx", {"#42.05. Rincian Pemindahan Bara": (
            [h if h != "Nama Barang" else "Item" for h in hdr], rows)},
            header_row=5)
        out2 = fn_4205(str(td2))
        check("A2: 'Nama Barang' hilang → 0 baris (dulu phantom (NA, resto))",
              out2.empty, f"rows={len(out2)}")

        # A3 — file sehat TIDAK terpengaruh (regresi perilaku)
        td3 = Path(tempfile.mkdtemp(prefix="ta4205c_"))
        _mk_xlsx(td3 / "ok.xlsx", {"#42.05. Rincian Pemindahan Bara": (
            hdr, rows)}, header_row=5)
        out3 = fn_4205(str(td3))
        check("A3: file sehat → 1 baris utuh (perilaku lama)",
              len(out3) == 1 and out3.iloc[0]["NAMA RESTO"] == "MLGPAR"
              and out3.iloc[0]["Nama Barang"] == "GULA",
              f"rows={len(out3)} resto={out3.iloc[0]['NAMA RESTO'] if len(out3) else '-'}")


# ============================================================
# §B fn_dbs_kategori — header case-insensitive + degradasi (audit 1-b#2)
# ============================================================
def sec_fn_dbs() -> None:
    section("B. fn_dbs_kategori — resolusi case + degradasi (v3.23.5)")
    from src.pipeline.fn_dbs_kategori import _EMPTY_COLUMNS_DBS, fn_dbs_kategori

    with tempfile.TemporaryDirectory(prefix="tadbs_") as td:
        # B1 — header kapitalisasi beda (master user)
        _mk_xlsx(Path(td) / "m.xlsx", {"Sheet1": (
            ["Nama Barang", "Kategori", "Jenis", "Sumber Kiriman", "Status"],
            [["GULA", "DEVIASI", "BAHAN", "INTERNAL", "AKTIF"]])})
        out = fn_dbs_kategori(td)
        check("B1: header 'Nama Barang'/'Kategori' ter-resolve (dulu KeyError di append1)",
              len(out) == 1 and out.iloc[0]["KATEGORI"] == "DEVIASI"
              and out.iloc[0]["AKTIF/NON"] == "AKTIF",
              f"rows={len(out)} cols={list(out.columns)}")

        # B2 — kolom wajib hilang → degrade frame kosong 5 kolom
        td2 = tempfile.mkdtemp(prefix="tadbs2_")
        _mk_xlsx(Path(td2) / "bad.xlsx", {"Sheet1": (
            ["Nama Barang", "Jenis", "Aktif"],
            [["GULA", "BAHAN", "AKTIF"]])})
        out2 = fn_dbs_kategori(td2)
        check("B2: KATEGORI hilang → kosong 5-kolom schema (dulu crash pipeline)",
              out2.empty and list(out2.columns) == _EMPTY_COLUMNS_DBS,
              f"rows={len(out2)}")

        # B3 — header standar (regresi: nilai & kolom identik)
        td3 = tempfile.mkdtemp(prefix="tadbs3_")
        _mk_xlsx(Path(td3) / "std.xlsx", {"Sheet1": (
            ["NAMA BARANG", "KATEGORI", "JENIS", "SOURCE KIRIMAN"],
            [["GULA", "DEVIASI", "BAHAN BAKU", "INTERNAL"]])})
        out3 = fn_dbs_kategori(td3)
        check("B3: header standar → tak berubah (AKTIF/NON kini kolom NA — schema 5)",
              len(out3) == 1 and out3.iloc[0]["NAMA BARANG"] == "GULA"
              and pd.isna(out3.iloc[0]["AKTIF/NON"]),
              f"rows={len(out3)}")


# ============================================================
# §C fn_4217 — kolom ringkasan false-positive + baris blank (1-b#6,#7)
# ============================================================
def sec_fn_4217() -> None:
    section("C. fn_4217 — kolom ringkasan & baris blank-nama (v3.23.5)")
    from src.pipeline.fn_4217 import _is_summary_col

    # C1 — unit _is_summary_col
    cases = [("TOTAL (SEMUA GUDANG)", True), ("JUMLAH (ALL)", True),
             ("TOTAL", True), ("GRAND TOTAL", True),
             ("GRAND RESTO (GRD)", False), ("GUDANG JUMLAH (JML)", False),
             ("RESTO MALANG (MLGPAR)", False), ("GUDANG BDGUKU (BDGUKU)", False)]
    for nm, exp in cases:
        check(f"C1: {nm!r} → {'ringkasan' if exp else 'gudang legit'}",
              _is_summary_col(nm) == exp, f"got {_is_summary_col(nm)}")

    # C2 — E2E: kolom 'GRAND RESTO (GRD)' tak lagi terbuang + baris
    # blank-nama dibuang
    from src.pipeline.fn_4217 import fn_4217
    with tempfile.TemporaryDirectory(prefix="ta4217_") as td:
        hdr = ["Nama Barang", "Kode Barang", "Kategori Barang", "Nama Satuan",
               "RESTO MALANG (MLGPAR)", "GRAND RESTO (GRD)",
               "TOTAL (SEMUA GUDANG)"]
        rows = [
            ["GULA", 90001, "10.FOOD [RM] - COM V.2", "GR", 200, 50, 250],
            # blank nama + saldo → dulu lolos sbg pasangan (NA, MLGPAR)
            [None, 90002, None, "GR", 7, 0, 7],
            ["KOPI", 90003, None, "GR", 90, 10, 100],
        ]
        _mk_xlsx(Path(td) / "s.xlsx",
                 {"#42.17. Kuantitas Barang per Gu": (hdr, rows)}, header_row=5)
        out = fn_4217(td, keep_zero=True)
        restos = set(out["NAMA RESTO"].astype(str))
        n_blank = int(out["Nama Barang"].isna().sum()
                      + (out["Nama Barang"].astype(str).str.strip()
                         == "").sum())
        check("C2: 'GRAND RESTO (GRD)' dipertahankan (dulu terbuang senyap)",
              "GRD" in restos, f"restos={sorted(restos)}")
        check("C3: 'TOTAL (SEMUA GUDANG)' tetap dibuang (perilaku lama)",
              "SEMUA GUDANG" not in restos, f"restos={sorted(restos)}")
        check("C4: baris Nama Barang blank dibuang (dulu phantom (NA, resto))",
              n_blank == 0, f"blank={n_blank}")
        # nilai saldo utuh utk pasangan sehat
        g = out[(out["Nama Barang"] == "GULA")
                & (out["NAMA RESTO"] == "MLGPAR")]
        check("C5: saldo pasangan sehat tak berubah",
              len(g) == 1 and float(g.iloc[0]["Value"]) == 200.0,
              f"rows={len(g)}")


# ============================================================
# §D fn_4109 — satuan NaN → '' (audit 1-b#8)
# ============================================================
def sec_fn_4109() -> None:
    section("D. fn_4109 — satuan NaN jangan bocor 'nan' (v3.23.5)")
    from src.pipeline.fn_4109 import fn_4109

    with tempfile.TemporaryDirectory(prefix="ta4109_") as td:
        # Mirror struktur file user (create_mock_4109): 4 metadata +
        # header 2-baris + data; SATU barang TANPA satuan (None).
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "#41.09. Nilai Persediaan ALL"
        for r in range(1, 5):
            ws.cell(row=r, column=4, value=f"Meta {r}")
        hdr1 = {1: "Kategori Barang", 2: "Nama Barang", 5: "Kode Barang",
                6: "Nama Satuan", 7: "Saldo Awal", 9: "Masuk",
                11: "Keluar", 14: "Saldo Akhir"}
        for c, v in hdr1.items():
            ws.cell(row=5, column=c, value=v)
        for c, v in {7: "Kuantitas", 8: "Nilai", 9: "Kuantitas",
                     10: "Nilai", 11: "Kuantitas", 13: "Nilai",
                     14: "Kuantitas", 15: "Nilai"}.items():
            ws.cell(row=6, column=c, value=v)
        # data row 7: AYAM tanpa satuan; row 8: GULA dgn satuan
        ws.cell(row=7, column=1, value="BAHAN")
        ws.cell(row=7, column=2, value="AYAM")
        ws.cell(row=7, column=5, value=70001)
        ws.cell(row=7, column=14, value=2)
        ws.cell(row=7, column=15, value=90000)
        ws.cell(row=8, column=1, value="BAHAN")
        ws.cell(row=8, column=2, value="GULA")
        ws.cell(row=8, column=5, value=70002)
        ws.cell(row=8, column=6, value="GR")
        ws.cell(row=8, column=14, value=10)
        ws.cell(row=8, column=15, value=45000)
        p = Path(td) / "h.xlsx"
        p.parent.mkdir(parents=True, exist_ok=True)
        wb.save(p)
        wb.close()
        out = fn_4109(td)
        check("D0: struktur 41.09 terbaca", not out.empty,
              f"rows={len(out)}")
        if out.empty:
            return
        sat = out[out["Nama Barang"] == "AYAM"]["Satuan"].tolist()
        check("D1: satuan kosong → '' (bukan 'nan')",
              sat and (sat[0] == "" or pd.isna(sat[0])), f"sat={sat!r}")
        g = out[out["Nama Barang"] == "GULA"]["Satuan"].tolist()
        check("D2: satuan terisi tetap utuh", g == ["GR"], f"sat={g!r}")


# ============================================================
# §E fn_9901 — dedup key NaN + schema kosong (audit 1-b#5,#9)
# ============================================================
def sec_fn_9901() -> None:
    section("E. fn_9901 — dedup salinan schema-bedah + schema kosong (v3.23.5)")
    from src.pipeline.fn_9901 import _EMPTY_COLUMNS_9901, fn_9901

    check("E1: schema kosong = 6 kolom (kontrak output)",
          list(_EMPTY_COLUMNS_9901) == ["Tanggal", "NAMA RESTO",
                                        "Nama Barang", "Value", "Nomor",
                                        "Nomor PO"])
    with tempfile.TemporaryDirectory(prefix="ta9901_") as td:
        base_hdr = ["Nomor #", "Nomor # Pesanan Pembelian",
                    "Jenis Barang Barang & Jasa", "#Prime.Qty",
                    "Nama barang", "Nama cabang", "Tanggal"]
        row = ["PI.2026.1", "PO.2026.1", "Persediaan", 5.0, "GULA",
               "1137.MLGPAR", 5]
        # sheet utama DENGAN kolom PO + sheet backup TANPA kolom PO
        wb = openpyxl.Workbook()
        ws1 = wb.active
        ws1.title = "Mutasi 9901"
        for c, h in enumerate(base_hdr, 1):
            ws1.cell(row=1, column=c, value=h)
        for c, v in enumerate(row, 1):
            ws1.cell(row=2, column=c, value=v)
        ws2 = wb.create_sheet("backup")
        for c, h in enumerate(
                [h for h in base_hdr if h != "Nomor # Pesanan Pembelian"], 1):
            ws2.cell(row=1, column=c, value=h)
        for c, v in enumerate(
                [v for v, h in zip(row, base_hdr)
                 if h != "Nomor # Pesanan Pembelian"], 1):
            ws2.cell(row=2, column=c, value=v)
        p = Path(td) / "mutasi.xlsx"
        wb.save(p)
        wb.close()
        out = fn_9901(td)
        n_pi = int((out["Nomor"].astype(str) == "PI.2026.1").sum())
        check("E2: salinan tanpa kolom PO kini ter-dedup (dulu IN dobel)",
              n_pi == 1, f"rows={len(out)} n_pi={n_pi}")
        # E3 — kontrol: dua sheet schema SAMA tetap ter-dedup (perilaku lama)
        td2 = tempfile.mkdtemp(prefix="ta9901b_")
        wb = openpyxl.Workbook()
        ws1 = wb.active
        ws1.title = "Mutasi 9901"
        for c, h in enumerate(base_hdr, 1):
            ws1.cell(row=1, column=c, value=h)
        for c, v in enumerate(row, 1):
            ws1.cell(row=2, column=c, value=v)
        ws2 = wb.create_sheet("salinan")
        for c, h in enumerate(base_hdr, 1):
            ws2.cell(row=1, column=c, value=h)
        for c, v in enumerate(row, 1):
            ws2.cell(row=2, column=c, value=v)
        wb.save(Path(td2) / "mutasi.xlsx")
        wb.close()
        out2 = fn_9901(td2)
        n_pi2 = int((out2["Nomor"].astype(str) == "PI.2026.1").sum())
        check("E3: salinan schema-sama tetap ter-dedup (regresi)",
              n_pi2 == 1, f"n_pi={n_pi2}")


# ============================================================
# §F fn_rekap_mentah — phantom header file ke-2+ (audit 1-a#5)
# ============================================================
def sec_fn_rekap() -> None:
    section("F. fn_rekap_mentah — phantom header tanpa JENIS (v3.23.5)")
    from src.pipeline.fn_rekap_mentah import fn_rekap_mentah

    with tempfile.TemporaryDirectory(prefix="tarekap_") as td:
        # 2 file per-resto TANPA kolom JENIS (jalur degrade E-2)
        hdr = ["NAMA RESTO", "SOURCE DATA", "STATUS", "NAMA BARANG", "SATUAN"] \
            + [str(d) for d in range(1, 32)]
        def row(resto, barang, v=100):
            return [f"{resto}.001", "input so harian", "OK", barang, "GR"] \
                + [v if d == 1 else 0 for d in range(1, 31)]
        _mk_xlsx(Path(td) / "MLGPAR.xlsx", {"REKAP MENTAH": (hdr, [row("MLGPAR", "GULA")])})
        _mk_xlsx(Path(td) / "BDGUKU.xlsx", {"REKAP MENTAH": (hdr, [row("BDGUKU", "KOPI")])})
        out = fn_rekap_mentah(td, "berjalan", jenis_filter=["SO"])
        nb = out["NAMA BARANG"].astype(str).str.strip().str.upper()
        n_phantom = int((nb == "NAMA BARANG").sum())
        barangs = set(out["NAMA BARANG"].dropna().astype(str))
        check("F1: baris header file ke-2+ dibuang (dulu phantom 'NAMA BARANG')",
              n_phantom == 0, f"phantom={n_phantom} barangs={sorted(barangs)}")
        check("F2: data asli kedua resto tetap utuh",
              {"GULA", "KOPI"} <= barangs, f"barangs={sorted(barangs)}")


# ============================================================
# §G append1._value_to_text_series — overflow + None (audit 1-a#1,#2)
# ============================================================
def sec_value_text() -> None:
    section("G. append1._value_to_text_series — overflow & None (v3.23.5)")
    from src.pipeline.append1 import _value_to_text_series

    r = _value_to_text_series(pd.Series([1.0, 1e20, np.nan]))
    check("G1: whole-float ≥2^63 tak crash (dulu TypeError mematikan pipeline)",
          r.tolist()[0] == "1" and isinstance(r.tolist()[1], str), f"{r.tolist()}")
    r2 = _value_to_text_series(pd.Series([0.0, 5.0, 5.5, np.nan]))
    check("G2: NaN → None (paritas jalur object & skalar)",
          r2.tolist() == ["0", "5", "5.5", None], f"{r2.tolist()}")
    r3 = _value_to_text_series(pd.Series([np.inf, 3.25]))
    check("G3: inf → jalur float-string (tak crash)",
          isinstance(r3.tolist()[0], str) and r3.tolist()[1] == "3.25",
          f"{r3.tolist()}")


# ============================================================
# §H helpers.kategori_match_mask — case-insensitive (audit 1-a#6)
# ============================================================
def sec_kategori() -> None:
    section("H. kategori_match_mask — case/whitespace (v3.23.5)")
    from src.pipeline.helpers import kategori_match_mask

    m = kategori_match_mask(pd.Series(["DEVIASI", "COM", None]), "Deviasi")
    check("H1: 'Deviasi' (passthrough) cocok 'DEVIASI' + blank",
          m.tolist() == [True, False, True], f"{m.tolist()}")
    m2 = kategori_match_mask(pd.Series(["DEVIASI", " deviasi ", "X"]), "DEVIASI")
    check("H2: cabang exact case/strip-insensitive",
          m2.tolist() == [True, True, False], f"{m2.tolist()}")
    m3 = kategori_match_mask(pd.Series(["COM DEVIASI - RESTO", "X"]),
                             "COM DEVIASI - RESTO")
    check("H3: nilai data persis (jalur UI) tak berubah",
          m3.tolist() == [True, False], f"{m3.tolist()}")


# ============================================================
# §J kunci peta saldo-sistem kanonik (audit 1-b#3 + 1-e#1)
# ============================================================
def sec_saldo_keys() -> None:
    section("J. kunci peta saldo 42.17 kanonik — nama numerik (v3.23.5)")
    from src.business.anomali_shift import (
        _norm_barang,
        _norm_resto,
        _norm_ss_name,
        _norm_ss_resto,
        detect_shift_anomalies,
    )
    from src.business.nominal_common import _norm_name_lalu, _norm_resto_lalu
    from src.pipeline.helpers import norm_nama_barang_key

    # J1 — bentuk float/string-float dikanonikkan (kelas v3.16.0 E-1):
    # peta dibangun append1 dgn astype(str) mentah ('100383.0' dari sel
    # numeric .xlsb) — lookup pasangan pivot ('100383') kini COCOK.
    assert _norm_name_lalu("100383.0") == "100383" == _norm_name_lalu(100383.0)
    check("J1: _norm_name_lalu('100383.0') == _norm_name_lalu(100383.0) == '100383'",
          _norm_name_lalu("100383.0") == _norm_name_lalu("100383"))
    check("J2: nama string biasa tak berubah (parity versi lama)",
          _norm_name_lalu("  gula (v.20) ") == "GULA (V.20)"
          and _norm_resto_lalu("B.1001.MLGPAR") == "MLGPAR"
          and _norm_resto_lalu("MLGPAR") == "MLGPAR")
    check("J3: mirror anomali_shift ikut kanonik (kb engine == kunci helpers)",
          _norm_barang("100383.0") == norm_nama_barang_key("100383")
          and _norm_ss_name("100383.0") == "100383"
          and _norm_ss_resto("1041.BDGUKU") == "BDGUKU"
          and _norm_resto("B.1001.MLGPAR") == "MLGPAR")

    # J4 — E2E radar: pasangan nama-numerik kini terdeteksi DAN
    # snapshot so/sistem terisi dari peta (dulu kb beda → snapshot
    # kosong + kategori salah bucket). Deret: baseline 1..9 @5,
    # shift 10..25 @100 (lolos 4 gerbong), SO@25=200, peta sistem=140.
    rows = []
    for t in range(1, 26):
        rows.append({"Nama Barang": "100383.0", "NAMA RESTO": "BDGUKU",
                     "JENIS": "3.DEVIASI", "NILAI": 5.0 if t < 10 else 100.0,
                     "Tanggal": t, "SATUAN": "PCS", "KATEGORI": "DEVIASI"})
        rows.append({"Nama Barang": "100383.0", "NAMA RESTO": "BDGUKU",
                     "JENIS": "1.SO", "NILAI": 200.0 if t == 25 else 0.0,
                     "Tanggal": t, "SATUAN": "PCS", "KATEGORI": "DEVIASI"})
    df = pd.DataFrame(rows)
    ss_map = {("100383.0", "BDGUKU"): 140.0}   # kunci mentah ala append1
    rec = detect_shift_anomalies(df, 25, ss_map, "4217")
    check("J4: pasangan nama-numerik terdeteksi (kb kanonik)",
          len(rec) == 1, f"rows={len(rec)}")
    if len(rec) == 1:
        r0 = rec.iloc[0]
        # titik H = abs(SO_H − saldo sistem) = |200−140| = 60
        check("J5: titik H override peta saldo (v4.1.0) utk pasangan numerik",
              abs(float(r0["dev_h"]) - 60.0) < 1e-9,
              f"dev_h={r0['dev_h']}")


# ============================================================
# §K radar_engine guards (audit 1-e#5, #11)
# ============================================================
def sec_radar_guards() -> None:
    section("K. radar_engine — guard input & inf (v3.23.5)")
    from src.business.radar_engine import RadarEngineMixin, _pair_series_maps

    base = {"Nama Barang": ["A"], "NAMA RESTO": ["R"], "JENIS": ["3.DEVIASI"],
            "NILAI": [10.0], "SATUAN": ["GR"]}
    # K1 — frame TANPA kolom Tanggal → kosong (dulu KeyError crash)
    df = pd.DataFrame(base)
    try:
        out = _pair_series_maps(df, 25)
        check("K1: tanpa kolom Tanggal → empty maps (dulu KeyError)",
              out == ({}, {}, {}))
    except KeyError as e:
        check("K1: tanpa kolom Tanggal → empty maps (dulu KeyError)",
              False, f"KeyError {e}")
    # K2 — Tanggal fraksional → dipotong (dulu TypeError)
    df2 = pd.DataFrame({**base, "Tanggal": [4.5]})
    try:
        out2 = _pair_series_maps(df2, 25)
        k = list(out2[2].keys())
        check("K2: Tanggal fraksional dipotong ke 4 (dulu TypeError)",
              out2[2] and 4 in out2[2][k[0]], f"tgl={list(out2[2][k[0]])}")
    except TypeError as e:
        check("K2: Tanggal fraksional dipotong ke 4 (dulu TypeError)",
              False, f"TypeError {e}")
    # K3 — _fmt_num inf tak crash
    check("K3: _fmt_num(inf) → '∞' (dulu OverflowError)",
          RadarEngineMixin._fmt_num(float("inf")) == "∞"
          and RadarEngineMixin._fmt_num(float("-inf")) == "-∞")


# ============================================================
# §L CEK paren-aware split + clamp display (audit 1-d#2, #7; 1-g#3)
# ============================================================
def sec_cek_split() -> None:
    section("L. CEK split paren-aware + clamp (v3.23.5)")
    from src.business.cek_filter_base import _cek_segments, cek_label_hit
    from src.business.deviasi_engine import DeviasiEngineMixin

    t_bedaresto = "Beda dari Resto Lain (Surplus · 3/3 resto lain Defisit)"
    t_shift = ("Shift Deviasi · BOM 0 · "
               "Level ×130,0 tgl 23 (10 → 1.300 · 3 hari)")
    check("L1: segmen ber-kurung utuh (dulu terbelah '…(Surplus')",
          _cek_segments(t_bedaresto) == [t_bedaresto]
          and len(_cek_segments(t_shift)) == 3
          and _cek_segments(t_shift)[0] == "Shift Deviasi")
    check("L2: split polos tetap identik",
          _cek_segments("Turun Drastis · Penurunan Qty -25,3%")
          == ["Turun Drastis", "Penurunan Qty -25,3%"])

    class _H(DeviasiEngineMixin):
        cek_ringkas = True
    h = _H()
    check("L3: ringkas utuh utk segmen tunggal (dulu '(Surplus +1' rusak)",
          h._cek_display_text(t_bedaresto) == t_bedaresto)
    check("L4: badge +n akurat (dulu +3 utk 3 temuan)",
          h._cek_display_text(t_shift) == "Shift Deviasi +2")
    h.cek_ringkas = False
    check("L5: mode lengkap = teks utuh (perilaku lama)",
          h._cek_display_text(t_shift) == t_shift)
    # label utama popup ⧩ = segmen pertama utuh
    s = h._format_col_series("CEK", pd.Series([t_bedaresto, "BOM 0"]))
    check("L6: label utama popup ⧩ utuh",
          s.tolist() == [t_bedaresto, "BOM 0"], f"{s.tolist()}")
    # cek_label_hit case-insensitive + paren-aware (1-g#3)
    check("L7: cek_label_hit label campuran-case cocok (docstring)",
          cek_label_hit("COM Tinggi (+25)", "COM Tinggi")
          and cek_label_hit(f"x · {t_bedaresto}", "Beda dari Resto Lain")
          and not cek_label_hit("COM Rendah (-2)", "COM Tinggi"))
    # clamp _fmt_dev_lalu
    check("L8: _fmt_dev_lalu(-0.04) → '0' (bukan '(0,0)')",
          _H._fmt_dev_lalu(-0.04) == "0"
          and _H._fmt_dev_lalu(-0.5) == "(0,5)"
          and _H._fmt_dev_lalu(float("nan")) == "-")


# ============================================================
# §I fn_audit.detect_data_period — guard kode masa-depan (audit 1-a#4)
# ============================================================
def sec_period() -> None:
    section("I. detect_data_period — kode dokumen masa-depan (v3.23.5)")
    from src.pipeline.fn_audit import detect_data_period

    now = pd.Timestamp.now()
    ny, nm = now.year, now.month
    fut_y = ny + 1
    df = pd.DataFrame({"Nomor": [f"RI.{fut_y}.01.1", "RI.2024.05.2"]})
    check("I1: kode masa-depan dibuang (dulu periode terbalik → PENDING CUT-OFF hilang)",
          detect_data_period(df) == (2024, 5),
          f"got={detect_data_period(df)}")
    df2 = pd.DataFrame({"Nomor": [f"RI.{ny:04d}.{nm:02d}.7"]})
    check("I2: kode bulan BERJALAN tetap sah",
          detect_data_period(df2) == (ny, nm), f"got={detect_data_period(df2)}")
    df3 = pd.DataFrame({"Nomor": ["RI.2020.12.1", "RI.2021.01.2"]})
    check("I3: data lampau tetap sah (periode terbesar)",
          detect_data_period(df3) == (2021, 1), f"got={detect_data_period(df3)}")




# ============================================================
# §M pivot_engine — guard kronologis + urutan export (audit 1-c#1,#2,#8)
# ============================================================
def sec_pivot_engine() -> None:
    section("M. pivot_engine — matrix pra-rentang & urutan rows_data (v3.23.5)")
    from src.business.pivot_engine import PivotEngineMixin

    class _P(PivotEngineMixin):
        _cell_tags = True   # kontrak host Tk/Qt (flag per-cell tags)

    # data: hari 25•..31• (negatif) + 1..2; |dev| = 10*|d|
    rows = []
    for d in list(range(-31, -24)) + [1, 2]:
        rows.append({"Nama Barang": "GULA", "NAMA RESTO": "MLGPAR",
                     "JENIS": "3.DEVIASI", "Tanggal": d,
                     "NILAI": 10.0 * abs(d), "SATUAN": "GR"})
        rows.append({"Nama Barang": "GULA", "NAMA RESTO": "MLGPAR",
                     "JENIS": "1.SO", "Tanggal": d, "NILAI": 5.0,
                     "SATUAN": "GR"})
    df = pd.DataFrame(rows)
    h = _P()
    h.data = df

    st = {"name_selected": None, "resto": "(All)", "source": "(All)",
          "kategori": "", "tgl_start": -26, "tgl_end": 2,
          "mode": "tanggal", "hide_empty": False}
    payload = h._compute_payload(st)
    # M1 — kolom pertama (26•) growth/COM kini DIHITUNG dari matrix
    # penuh pra-rentang (dulu blank: guard numerik terbalik di blok
    # negatif)
    first_col = payload["columns"][0]
    check("M1: guard kronologis — kolom pertama 26• terhitung",
          first_col == "-26", f"first={first_col}")
    growth_rows = [r for r in payload["rows_data"]
                   if r[1] == "10.% Growth Deviasi" and r[3] is not None]
    check("M2: baris growth hadir utk item",
          len(growth_rows) >= 1, f"n={len(growth_rows)}")
    if growth_rows:
        vals = growth_rows[0][4]
        # |dev(26•)|=260 vs |dev(25•)|=250 → +4%
        check("M3: growth kolom pertama = +4,0% (konteks 25• dari matrix penuh)",
              vals and abs(vals[0] - 4.0) < 1e-9, f"v0={vals[0] if vals else None}")
    # M4 — rows_data: PARENT sebelum anak (dulu anak menempel duluan)
    rd = payload["rows_data"]
    par = [i for i, r in enumerate(rd) if r[2] is True]
    check("M4: parent item mendahului baris metric-nya di rows_data",
          len(par) == 1 and all(r[2] is False for r in rd[:par[0]]),
          f"idx_parent={par}")
    # M5 — default -25 tetap tanpa matrix penuh (start == min kronologis)
    st2 = dict(st, tgl_start=-25)
    p2 = h._compute_payload(st2)
    g2 = [r for r in p2["rows_data"]
          if r[1] == "10.% Growth Deviasi" and r[3] is not None]
    check("M5: kolom pertama default -25 tetap kosong (tanpa konteks)",
          g2 and (g2[0][4][0] is None or pd.isna(g2[0][4][0])),
          f"v0={g2[0][4][0] if g2 else 'n/a'}")

    # M6 — GROWTH_HEAT_EDGES kanonik (dulu konstanta mati di view)
    from src.business import pivot_engine as pe
    check("M6: _growth_heat_tag membaca GROWTH_HEAT_EDGES modul",
          pe.GROWTH_HEAT_EDGES == (5.0, 25.0, 100.0)
          and _P._growth_heat_tag(4.99) == "hm_pos_1"
          and _P._growth_heat_tag(5.0) == "hm_pos_2"
          and _P._growth_heat_tag(-100.0) == "hm_neg_4")


# ============================================================
# §N nominal/com_analisa/po_keterangan/in_selisih (audit 1-c#9, 1-g#1,#6,
#    1-f#1,#2,#3)
# ============================================================
def sec_nominal_misc() -> None:
    section("N. com_analisa t=1 + nominal SATUAN + PO None + B3 (v3.23.5)")

    # N1 — com_analisa t=1 presence-aware (dulu base-0 garbage)
    from src.business.com_analisa import _build_matrices
    rows = []
    # SO tercatat t=1 (100) & t=2; SA HANYA di t=2 (bukan t=1)
    for t, so in ((1, 100.0), (2, 90.0)):
        rows.append({"Nama Barang": "X", "NAMA RESTO": "R", "JENIS": "1.SO",
                     "Tanggal": t, "NILAI": so, "SATUAN": "GR"})
    rows.append({"Nama Barang": "X", "NAMA RESTO": "R",
                 "JENIS": "SALDO AWAL", "Tanggal": 2, "NILAI": 55.0,
                 "SATUAN": "GR"})
    rows.append({"Nama Barang": "X", "NAMA RESTO": "R", "JENIS": "4.IN",
                 "Tanggal": 1, "NILAI": 10.0, "SATUAN": "GR"})
    rows.append({"Nama Barang": "X", "NAMA RESTO": "R",
                 "JENIS": "8.BARANG KELUAR", "Tanggal": 1, "NILAI": 5.0,
                 "SATUAN": "GR"})
    m = _build_matrices(pd.DataFrame(rows))
    check("N0: matrices terbangun", m is not None)
    if m:
        com = m["com"]
        key = com.index[0]
        # com(1) = penutupan SA? TIDAK ada SA t=1 → basis closing SO
        # (tak ada SO negatif → NaN) → com(1) NaN (bukan -95 garbage).
        # Parity pivot engine (oracle): '' pada t=1.
        v1 = float(com.loc[key, 1]) if 1 in com.columns else float("nan")
        check("N1: com(1) NaN saat SA t=1 absen & tanpa SO penutupan (dulu -95)",
              pd.isna(v1), f"com(1)={v1}")
        # varian dengan SO penutupan: tambah hari -28 ber-SO 40 →
        # com(1) = 40 + 10 − 5 − 100 = -55
        rows2 = rows + [{"Nama Barang": "X", "NAMA RESTO": "R",
                         "JENIS": "1.SO", "Tanggal": -28, "NILAI": 40.0,
                         "SATUAN": "GR"}]
        m2 = _build_matrices(pd.DataFrame(rows2))
        v1b = float(m2["com"].loc[m2["com"].index[0], 1])
        check("N2: com(1) pakai SO penutupan 40 → -55 (bukan 0-based -95)",
              abs(v1b - (-55.0)) < 1e-9, f"com(1)={v1b}")

    # N3 — hitung_nominal_pairs tanpa kolom SATUAN (dulu KeyError →
    # seluruh tab 💰 mati)
    from src.business.nominal_common import hitung_nominal_pairs
    d = pd.DataFrame([
        {"Nama Barang": "GULA", "NAMA RESTO": "MLGPAR", "JENIS": "3.DEVIASI",
         "Tanggal": 25, "NILAI": -5.0},
    ])
    try:
        out = hitung_nominal_pairs(d, 25, {}, {})
        check("N3: frame tanpa SATUAN → jalan (Satuan kosong, bukan KeyError)",
              isinstance(out, pd.DataFrame) and len(out) == 1,
              f"rows={len(out)}")
    except KeyError as e:
        check("N3: frame tanpa SATUAN → jalan (Satuan kosong, bukan KeyError)",
              False, f"KeyError {e}")

    # N4 — saldo_minus _fmt_num clamp
    from src.business.saldo_minus_engine import _fmt_num as _sm_fmt
    check("N4: saldo-minus -0.04 → '0,0' (bukan '(0,0)')",
          _sm_fmt(-0.04) == "0,0" and _sm_fmt(-0.5) == "(0,5)"
          and _sm_fmt(-1234.5) == "(1.234,5)")

    # N5 — po_keterangan None tidak bocor sbg literal 'None'
    from src.business.po_keterangan import po_nomor_map_3243, po_status_map_3243
    rp = pd.DataFrame([
        {"Nama Barang": "AIR", "Cabang PO": "1137.MLGPAR",
         "Nomor #": None, "Status Pesanan Pembelian": None},
        {"Nama Barang": "GULA", "Cabang PO": "1137.MLGPAR",
         "Nomor #": "PO-1", "Status Pesanan Pembelian": "Menunggu diproses"},
    ])
    nm = po_nomor_map_3243(rp)
    sm = po_status_map_3243(rp)
    check("N5: None nomor/status tak jadi key/nilai 'None'",
          nm.get(("AIR", "MLGPAR"), "") != "None"
          and nm.get(("GULA", "MLGPAR")) == "PO-1"
          and sm.get(("GULA", "MLGPAR")) == "Menunggu diproses"
          and sm.get(("AIR", "MLGPAR"), "") != "None",
          f"nm={nm} sm={sm}")

    # N6 — B3 narasi minus gaya '-n' + lookup notes ternormalisasi
    from src.business.in_selisih_engine import InSelisihEngineMixin

    class _IS(InSelisihEngineMixin):
        pass
    out = pd.DataFrame([{
        "Resto": "mlgpar", "Tanggal": 5, "Nama Barang": "Gula (V.20)",
        "Barang Masuk": 10.0, "IN": 13.0, "Selisih IN": -3.0,
    }])
    notes = _IS()._build_audit_notes(out, None, basis_v310=False)
    key = next(iter(notes.keys()), None)
    check("N6: kunci notes ternormalisasi ('mlgpar'→'MLGPAR')",
          key == ("MLGPAR", 5, "GULA (V.20)"), f"key={key}")
    b3 = [n for n in (notes.get(key) or []) if n.startswith("Selisih IN")]
    check("N7: B3 format terkunci kontrak '(3)' + arah IN>BM (audit "
          "1-f#3: docstring basi diperbaiki, perilaku dipertahankan)",
          b3 and b3[0] == "Selisih IN (3) (IN 13 > BM 10)", f"b3={b3}")


# ============================================================
# §O data-safety: followup race + settings (audit 1-h#1,2,5,6,7)
# ============================================================
def sec_data_safety() -> None:
    section("O. followup/settings — keamanan data (v3.23.5)")
    import json as _json
    import threading as _threading

    from src.business import followup as FU
    from src.business.followup import FollowUpStore, _pyval

    with tempfile.TemporaryDirectory(prefix="tasafe_") as td:
        # arahkan _BASE modul ke folder tes (followup_path() baca dinamis)
        FU._BASE = Path(td)
        fp = Path(td) / "followup.json"
        store = FollowUpStore()
        # O1 — race tulis 2-thread × 60 ronde (dulu mayoritas ronde
        # meninggalkan file korup — repro audit 227/300)
        def _hammer(seed: int) -> None:
            for i in range(60):
                store.toggle(f"fp{seed}-{i}", {
                    "asal": "DEVIASI GR", "resto": "R", "barang": "B",
                    "satuan": "GR", "cek": "Turun Drastis", "h": 25,
                    "so": 1.0, "sistem": 2.0, "deviasi": -1.0})
        ts = [_threading.Thread(target=_hammer, args=(s,)) for s in (1, 2)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        ok_read = True
        try:
            _json.loads(fp.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            ok_read = False
        check("O1: 2-thread × 60 toggle → followup.json utuh terbaca",
              ok_read and len(store.rows) > 0,
              f"rows={len(store.rows)}")

        # O2 — load 'rows' salah-bentuk (list) → backup .bad + pulihan
        fp2 = Path(tempfile.mkdtemp(prefix="tasafe2_")) / "followup.json"
        fp2.write_text(_json.dumps({"version": 1, "rows": [1, 2, 3]}),
                       encoding="utf-8")
        st2 = FollowUpStore()
        st2.load(fp2)
        check("O2: rows salah-bentuk → .bad backup + mulai kosong",
              len(st2.rows) == 0 and fp2.with_suffix(".json.bad").exists(),
              f"rows={len(st2.rows)}")

    # O3 — _pyval NaN → "" (token NaN bukan JSON valid)
    check("O3: _pyval(nan) → '' (bukan NaN telanjang)",
          _pyval(float("nan")) == "" and _pyval(float("inf")) == ""
          and _pyval(5) == 5 and _pyval("x") == "x")

    # O4 — settings: baca gagal → save ABORT (key saudara tak hilang)
    from src.business import shared_state as SS
    with tempfile.TemporaryDirectory(prefix="taset_") as td:
        sp = Path(td) / "settings.json"
        sp.write_text(_json.dumps({"acr_threshold_pct": 120.0,
                                   "com_ambang_pct": 60.0,
                                   "saldo_sistem_mode": "pivot"}),
                      encoding="utf-8")
        # simulasi file ADA tapi tak terbaca: buat JSON korup
        sp.write_text("{korup!!", encoding="utf-8")
        SS.save_cek_ringkas(False, sp)
        try:
            after = _json.loads(sp.read_text(encoding="utf-8"))
        except ValueError:
            after = None
        check("O4: settings korup → save ABORT (file tak tertimpa 1-key)",
              after is None or "cek_ringkas" not in (after or {}),
              f"after={after}")
        # O5 — normal round-trip + merge key saudara
        sp.write_text(_json.dumps({"acr_threshold_pct": 120.0}),
                      encoding="utf-8")
        SS.save_cek_ringkas(False, sp)
        after2 = _json.loads(sp.read_text(encoding="utf-8"))
        check("O5: save normal → key baru + key saudara utuh",
              after2.get("cek_ringkas") is False
              and after2.get("acr_threshold_pct") == 120.0)
        # O6 — load_cek_ringkas strict bool
        sp.write_text(_json.dumps({"cek_ringkas": "false"}),
                      encoding="utf-8")
        # v3.23.8 — default berubah True→False (Lengkap, permintaan
        # user); nilai non-bool tetap ditolak → default senyap.
        check("O6: 'false' string → default False/Lengkap (v3.23.8 — "
              "koersi ketat by-design)",
              SS.load_cek_ringkas(sp) is False)


def main() -> int:
    print("=" * 64)
    print("  REGRESSION SUITE — DEEP AUDIT v3.23.5 (STAGE 1-2: PIPELINE + DEVIASI/RADAR)")
    print("=" * 64)
    t0 = pd.Timestamp.now()
    for fn in (sec_fn_4205, sec_fn_dbs, sec_fn_4217, sec_fn_4109,
               sec_fn_9901, sec_fn_rekap, sec_value_text, sec_kategori,
               sec_period, sec_saldo_keys, sec_radar_guards, sec_cek_split,
               sec_pivot_engine, sec_nominal_misc, sec_data_safety):
        try:
            fn()
        except Exception:
            print(f"  [CRASH] {fn.__name__}")
            traceback.print_exc()
            global _FAIL
            _FAIL += 1
            _FAILS.append(f"{fn.__name__} CRASH")
    dt = (pd.Timestamp.now() - t0).total_seconds()
    print("\n" + "=" * 64)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL ({dt:.1f}s)")
    if _FAIL:
        print("  ADA KEGAGALAN — lihat [FAIL] di atas")
        for f in _FAILS:
            print(f"   - {f}")
        return 1
    print("  SEMUA TES AUDIT CALC LULUS ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
