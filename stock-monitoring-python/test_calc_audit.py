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


def main() -> int:
    print("=" * 64)
    print("  REGRESSION SUITE — DEEP AUDIT v3.23.5 (STAGE 1: PIPELINE)")
    print("=" * 64)
    t0 = pd.Timestamp.now()
    for fn in (sec_fn_4205, sec_fn_dbs, sec_fn_4217, sec_fn_4109,
               sec_fn_9901, sec_fn_rekap, sec_value_text, sec_kategori,
               sec_period):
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
    print("  SEMUA TES AUDIT CALC STAGE-1 LULUS ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
