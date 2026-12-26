"""test_keterangan_selisih_v32358.py — KOLOM KETERANGAN BM vs IN (v3.23.58)
+ EXPORT PEMISAH RIBUAN — regresi penuh (pola test_pilih_kemasan_v32357).

v3.23.60 — DIPERBARUI utk aturan bukti Retur 42.15 / RI / IT (task
§2: "Belum Terima GIS" hanya bila ada bukti konteks dokumen RI.):
fixture _base() kini membawa detail IN ber-dokumen RI. utk pasangan
(MLGPAR, GULA PASIR) — ekspektasi lama "Belum Terima Gis" (r1/r8)
TETAP sah, hanya kini lewat JALUR BUKTI; §A unit di-update: tanpa
bukti RI kondisi BM>0 & IN==0 jatuh ke "Selisih" (jangan menuduh
tanpa bukti) + kasus baru Retur/Selisih Kiriman/GIS Resto Lain
diuji lengkap di test_selisih_retur_it_ri_v32360.py.

§A  UNIT build_keterangan_column — aturan 1-4 + prioritas + guard
    BM-tak-diketahui (parity S-20) + NaN komponen dibaca 0 +
    v3.23.60 bukti RI/IT/GIS/Qty BK (retur & diagnosis baru)
§B  ENGINE _compute_base — kolom hadir, posisi COLUMNS (kanan Rasio
    Satuan), nilai per 10 skenario, kolom numerik tak tersentuh
§C  PAYLOAD _prepare_rows — values indeks-12 == base; defensif base
    lama tanpa kolom → '-'
§D  ANALISA _compute_analisa_rows — rows_keterangan SEJAJAR
    (kontrak rows 5-tuple utuh) + urut |selisih| ↓
§E  EXPORT build_selisih_export_df + write_selisih_sheet — posisi,
    nilai == UI, defensif base-lama, format PEMISAH RIBUAN semua
    kolom numerik (openpyxl round-trip: '#,##0;(#,##0)' bulat /
    '#,##0.0;(#,##0.0)' pecahan)
§F  QT — _ANALISA_COLS posisi 'Keterangan' + render offscreen tabel

Jalankan: QT_QPA_PLATFORM=offscreen .venv/bin/python test_keterangan_selisih_v32358.py
"""
import contextlib
import os
import sys
import tempfile

import pandas as pd

from src.business.export_sheets import (
    SELISIH_EXPORT_COLUMNS,
    build_selisih_export_df,
    write_selisih_sheet,
)
from src.business.in_selisih_engine import COLUMNS
from src.business.keterangan_selisih import (
    KETERANGAN_BELUM_INPUT_BM,
    KETERANGAN_BELUM_TERIMA_GIS,
    KETERANGAN_SELISIH,
    KOLOM_KETERANGAN,
    build_keterangan_column,
)
from src.business.satuan_besar import KOLOM_RASIO_SATUAN

# OFFSCREEN WAJIB di-set SEBELUM import PySide6 pertama — QApplication
# dibuat tanpa display (CI headless / dev tanpa X) — pola §E v32357.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# v3.22.0-a — glvnd vendor (libEGL dsb.) utk sistem minimal TANPA
# mesa/glvnd (GitHub runner) — SEBELUM import PySide6 pertama
# (parity test_ui_qt.py §A).
try:
    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()
except Exception:
    pass

_PASS = 0
_FAIL = 0


def section(title: str) -> None:
    print(f"\n== {title} ==")


def check(desc: str, cond, detail: str = "") -> bool:
    global _PASS, _FAIL
    if bool(cond):
        _PASS += 1
        print(f"  PASS  {desc}")
    else:
        _FAIL += 1
        print(f"  FAIL  {desc}" + (f"  [{detail}]" if detail else ""))
    return bool(cond)


# ---------------- fixture & skenario (10 baris) ----------------
EXPECT = [
    KETERANGAN_BELUM_INPUT_BM,     # r0: BM 0, HO 10 → belum input BM
    KETERANGAN_BELUM_TERIMA_GIS,   # r1: BM 12000, semua sumber 0
    KETERANGAN_SELISIH,            # r2: BM 10 vs IN 3
    "",                            # r3: BM 9 == 4+3+2 (cocok)
    "",                            # r4: semua 0
    KETERANGAN_SELISIH,            # r5: BM −5, sumber 0 (BM<0 → 'Selisih')
    KETERANGAN_BELUM_INPUT_BM,     # r6: BM NaN (belum diisi), HO 7
    KETERANGAN_SELISIH,            # r7: sumber −4 (retur) → 'Selisih'
    KETERANGAN_BELUM_TERIMA_GIS,   # r8: BM 2.5 (desimal), sumber 0
    KETERANGAN_BELUM_INPUT_BM,     # r9: BM 0, HO 12500.5
]
# analisa urut |selisih| ↓ (mergesort stabil): r9 r1 r0 r2 r6 r5 r7 r8
EXPECT_ANALISA = [EXPECT[9], EXPECT[1], EXPECT[0], EXPECT[2],
                  EXPECT[6], EXPECT[5], EXPECT[7], EXPECT[8]]


def _eng() -> "object":
    """Instance engine murni dgn atribut kontrak Mixin (pola v32342)."""
    from src.business.in_selisih_engine import InSelisihEngineMixin

    class _E(InSelisihEngineMixin):
        pass

    e = _E()
    e._satuan_map = {}
    e._kategori_map = {}
    e._cell_tags = True
    e._cached_base = None
    e._cached_base_data = None
    e._cached_base_detail = None
    e._cached_base_audit = None
    e.audit_result = None
    e.in_detail = None
    return e


def _ket_audit_df() -> pd.DataFrame:
    """Frame audit v3.10 + komponen IN (Qty SJ/RI/Pembelian) utk 10
    skenario keterangan (lihat EXPECT)."""
    rows = 10
    return pd.DataFrame({
        "Resto": ["MLGPAR"] * rows,
        "Tanggal": [5] * rows,
        "Nama Item": ["GULA PASIR"] * rows,
        "Hasil SO": [100.0] * rows,
        "Qty SO Kemarin": [90.0] * rows,
        "Qty COM": [0.0] * rows,
        "Saldo Kumulatif": [0.0] * rows,
        "Qty Delta SO": [0.0] * rows,
        "Qty BK": [0.0] * rows,
        "Status Analisis Audit": ["DEVIASI MURNI"] * rows,
        "Detail & Catatan Audit": ["-"] * rows,
        "Kode IT/RI": [""] * rows,
        "Qty BM Rekap": [0.0, 12000.0, 10.0, 9.0, 0.0, -5.0, None,
                         0.0, 2.5, 0.0],
        "Qty SJ": [10.0, 0.0, 3.0, 4.0, 0.0, 0.0, 7.0, -4.0, 0.0,
                   12500.5],
        "Qty RI": [0.0, 0.0, 0.0, 3.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        "Qty Pembelian": [0.0, 0.0, 0.0, 2.0, 0.0, 0.0, 0.0, 0.0, 0.0,
                          0.0],
        "Penerimaan Sistem": [10.0, 0.0, 3.0, 9.0, 0.0, 0.0, 7.0,
                             -4.0, 0.0, 12500.5],
        "Selisih Harian": [-10.0, 12000.0, 7.0, 0.0, 0.0, -5.0, -7.0,
                           4.0, 2.5, -12500.5],
    })


def _data() -> pd.DataFrame:
    return pd.DataFrame({
        "Nama Barang": ["GULA PASIR"],
        "NAMA RESTO": ["MLGPAR"],
        "SATUAN": ["GR"],
        "KATEGORI": ["DEVIASI"],
    })


def _ri_detail() -> pd.DataFrame:
    """v3.23.60 — detail IN ber-dokumen RI. (bukti konteks task §2) utk
    pasangan (GULA PASIR, MLGPAR) — kolom minimal doc_prefix_pairs
    (tanpa 'Nomor PO' → catatan RI Balancing/B1 tidak terpicu —
    kolom Catatan Audit fixture tak berubah)."""
    return pd.DataFrame({
        "NAMA RESTO": ["MLGPAR"],
        "Nama Barang": ["GULA PASIR"],
        "Tanggal": [3],
        "Value": [10.0],
        "Nomor": ["RI.2026.12.100"],
        "SOURCE IN": ["32.24"],
        "JENIS": ["IN"],
    })


def _base():
    e = _eng()
    data = _data()
    adf = _ket_audit_df()
    det = _ri_detail()
    e.data = data
    e.audit_df = adf
    e.in_detail = det
    e.audit_result = {"df": adf, "konversi_map": None}
    e._ensure_maps(data)
    return e, e._compute_base(data, adf, det)


def sec_a_unit() -> None:
    section("A. UNIT build_keterangan_column — aturan & guard")
    check("A1 BM 0 + Kiriman HO 10 → 'Belum input Barang Masuk'",
          build_keterangan_column([0.0], [10.0], [0.0], [0.0], [-10.0])
          == [KETERANGAN_BELUM_INPUT_BM])
    check("A2 BM 0 + jumlah 3 sumber (3+4+5) → 'Belum input BM'",
          build_keterangan_column([0.0], [3.0], [4.0], [5.0], [-12.0])
          == [KETERANGAN_BELUM_INPUT_BM])
    # v3.23.60 — task §2: "Belum Terima GIS" BUTUH bukti konteks
    # dokumen RI. (param ri_ctx); tanpa bukti → 'Selisih'.
    check("A3 BM 10 + sumber 0 TANPA bukti RI → 'Selisih' (task §2)",
          build_keterangan_column([10.0], [0.0], [0.0], [0.0], [10.0])
          == [KETERANGAN_SELISIH])
    check("A3b BM 10 + sumber 0 + bukti RI (ri_ctx) → 'Belum Terima Gis'",
          build_keterangan_column([10.0], [0.0], [0.0], [0.0], [10.0],
                                  ri_ctx=[True])
          == [KETERANGAN_BELUM_TERIMA_GIS])
    check("A4 BM 10 vs IN 3 → 'Selisih'",
          build_keterangan_column([10.0], [3.0], [0.0], [0.0], [7.0])
          == [KETERANGAN_SELISIH])
    check("A5 BM 10 == 4+3+3 (cocok) → sel kosong",
          build_keterangan_column([10.0], [4.0], [3.0], [3.0], [0.0])
          == [""])
    check("A6 semua 0 → sel kosong",
          build_keterangan_column([0.0], [0.0], [0.0], [0.0], [0.0])
          == [""])
    check("A7 prioritas P2 > P4: BM 0 + IN 10 (sel −10 ≠ 0) → belum input",
          build_keterangan_column([0.0], [10.0], [0.0], [0.0], [-10.0])
          == [KETERANGAN_BELUM_INPUT_BM])
    check("A8 prioritas P3a: BM 10 + IN 0 + bukti RI → belum terima",
          build_keterangan_column([10.0], [0.0], [0.0], [0.0], [10.0],
                                  ri_ctx=[True])
          == [KETERANGAN_BELUM_TERIMA_GIS])
    check("A9 BM 0 + sumber −4 (retur, jumlah ≤ 0) → 'Selisih'",
          build_keterangan_column([0.0], [-4.0], [0.0], [0.0], [4.0])
          == [KETERANGAN_SELISIH])
    check("A10 BM −5 + sumber 0 → 'Selisih' (bukan 'Belum Terima Gis')",
          build_keterangan_column([-5.0], [0.0], [0.0], [0.0], [-5.0])
          == [KETERANGAN_SELISIH])
    check("A11 BM 2.5 (desimal) + sumber 0 + bukti RI → 'Belum Terima Gis'",
          build_keterangan_column([2.5], [0.0], [0.0], [0.0], [2.5],
                                 ri_ctx=[True])
          == [KETERANGAN_BELUM_TERIMA_GIS])
    check("A12 guard S-20: BM kolom ALL-NaN + IN 6 → 'Selisih' "
          "(bukan tuduhan 'belum input')",
          build_keterangan_column([None, None], [6.0, 0.0], [0.0, 0.0],
                                 [0.0, 0.0], [-6.0, 0.0])
          == [KETERANGAN_SELISIH, ""])
    check("A13 BM NaN per-baris (kolom punya ≥1 nilai) + IN 2 → "
          "belum input; baris BM 5 + bukti RI → belum terima",
          build_keterangan_column([0.0, None, 5.0], [1.0, 2.0, 0.0],
                                 [0.0, 0.0, 0.0], [0.0, 0.0, 0.0],
                                 [-1.0, -2.0, 5.0],
                                 ri_ctx=[False, False, True])
          == [KETERANGAN_BELUM_INPUT_BM, KETERANGAN_BELUM_INPUT_BM,
              KETERANGAN_BELUM_TERIMA_GIS])
    check("A14 input kosong → []",
          build_keterangan_column([], [], [], [], []) == [])
    check("A15 sumber teks/None dibaca 0 (defensif): BM 10 + bukti RI → "
          "'Belum Terima Gis'",
          build_keterangan_column([10.0], ["x"], [None], [0.0], [10.0],
                                 ri_ctx=[True])
          == [KETERANGAN_BELUM_TERIMA_GIS])
    # --- v3.23.60 — RETUR 42.15 / IT / GIS (task §1/§3/§4) ----------
    from src.business.keterangan_selisih import (
        KETERANGAN_GIS_RESTO_LAIN,
        KETERANGAN_RETUR,
        KETERANGAN_SELISIH_KIRIMAN,
    )
    check("A16 RETUR: Selisih +20 & Qty BK −20 → 'Retur' (ABS cocok)",
          build_keterangan_column([0.0], [0.0], [0.0], [0.0], [20.0],
                                 qty_bk=[-20.0]) == [KETERANGAN_RETUR])
    check("A17 RETUR: Selisih −20 & Qty BK +20 → 'Retur'",
          build_keterangan_column([0.0], [20.0], [0.0], [0.0], [-20.0],
                                 qty_bk=[20.0]) == [KETERANGAN_RETUR])
    check("A18 ABS tak sama (sel 7 vs BK 3) → BUKAN Retur → "
          "'Belum input BM' (P2)",
          build_keterangan_column([0.0], [3.0], [0.0], [0.0], [-7.0],
                                 qty_bk=[3.0])
          == [KETERANGAN_BELUM_INPUT_BM])
    check("A19 nol bukan retur: sel 0 & BK 0 → sel kosong; "
          "sel 0 & BK 5 (cocok BM) → sel kosong",
          build_keterangan_column([0.0, 5.0], [0.0, 5.0], [0.0, 0.0],
                                 [0.0, 0.0], [0.0, 0.0], qty_bk=[0.0, 5.0])
          == ["", ""])
    check("A20 P1 > P2: BM 0 + IN 10 + BK 10 → 'Retur' (prioritas §4.1)",
          build_keterangan_column([0.0], [10.0], [0.0], [0.0], [-10.0],
                                 qty_bk=[10.0]) == [KETERANGAN_RETUR])
    check("A21 IT ctx (tanpa RI): BM 10 + IN 0 → 'Selisih Kiriman' "
          "(bukan tuduhan 'Belum Terima Gis' — task §3)",
          build_keterangan_column([10.0], [0.0], [0.0], [0.0], [10.0],
                                 it_ctx=[True])
          == [KETERANGAN_SELISIH_KIRIMAN])
    check("A22 GIS 42.15 Terima (qty ≠ 0): BM 10 + IN 0 → 'Kemungkinan "
          "GIS dari Resto Lain'",
          build_keterangan_column([10.0], [0.0], [0.0], [0.0], [10.0],
                                 gis_ctx=[10.0])
          == [KETERANGAN_GIS_RESTO_LAIN])
    check("A23 BK ≠ 0 (bukan retur) di baris BM>0 & IN==0 → 'Selisih "
          "Kiriman' (aktivitas kiriman 42.15)",
          build_keterangan_column([10.0], [0.0], [0.0], [0.0], [10.0],
                                 qty_bk=[3.0])
          == [KETERANGAN_SELISIH_KIRIMAN])
    check("A24 prioritas RI > GIS > IT: bukti RI dominan atas GIS/IT",
          build_keterangan_column([10.0], [0.0], [0.0], [0.0], [10.0],
                                 ri_ctx=[True], it_ctx=[True],
                                 gis_ctx=[10.0])
          == [KETERANGAN_BELUM_TERIMA_GIS])
    check("A25 prioritas GIS > IT: tanpa RI, GIS dominan atas IT",
          build_keterangan_column([10.0], [0.0], [0.0], [0.0], [10.0],
                                 it_ctx=[True], gis_ctx=[10.0])
          == [KETERANGAN_GIS_RESTO_LAIN])


def sec_b_engine() -> None:
    section("B. ENGINE _compute_base — kolom + posisi + nilai")
    _e, base = _base()
    col_ids = [c[0] for c in COLUMNS]
    check("B1 KOLOM_KETERANGAN judul PERSIS 'Keterangan'",
          KOLOM_KETERANGAN == "Keterangan")
    check("B2 posisi COLUMNS: TEPAT KANAN 'Rasio Satuan' (indeks 12), "
          "'Saldo' geser ke 13",
          col_ids.index(KOLOM_KETERANGAN)
          == col_ids.index(KOLOM_RASIO_SATUAN) + 1 == 12
          and col_ids[13] == "Saldo",
          f"col_ids={col_ids}")
    check("B3 base membawa kolom keterangan dgn nilai per 10 skenario",
          KOLOM_KETERANGAN in base.columns
          and base[KOLOM_KETERANGAN].tolist() == EXPECT,
          str(base[KOLOM_KETERANGAN].tolist()
              if KOLOM_KETERANGAN in base.columns else "kolom hilang"))
    check("B4 kolom numerik TAK tersentuh (Selisih IN asli; BM NaN "
          "tetap NaN)",
          base["Selisih IN"].tolist()
          == _ket_audit_df()["Selisih Harian"].tolist()
          and bool(pd.isna(base["Barang Masuk"].tolist()[6])),
          str(base["Selisih IN"].tolist()))
    e2 = _eng()
    adf2 = _ket_audit_df()
    adf2["Qty BM Rekap"] = [None] * len(adf2)
    e2.data = _data()
    e2.audit_df = adf2
    e2.audit_result = {"df": adf2, "konversi_map": None}
    e2._ensure_maps(e2.data)
    base2 = e2._compute_base(e2.data, adf2, None)
    check("B5 guard engine: kolom BM ALL-NaN → aturan 1 mati "
          "('Selisih' utk baris ber-IN — bukan 'Belum input')",
          base2[KOLOM_KETERANGAN].tolist()[0] == KETERANGAN_SELISIH
          and KETERANGAN_BELUM_INPUT_BM
          not in base2[KOLOM_KETERANGAN].tolist(),
          str(base2[KOLOM_KETERANGAN].tolist()[:3]))
    check("B6 teks keterangan PERSIS kata user",
          KETERANGAN_BELUM_INPUT_BM == "Belum input Barang Masuk"
          and KETERANGAN_BELUM_TERIMA_GIS == "Belum Terima Gis"
          and KETERANGAN_SELISIH == "Selisih")


def sec_c_payload() -> None:
    section("C. PAYLOAD _prepare_rows — values + defensif base lama")
    e, base = _base()
    e._cached_base = base
    st = {"tgl_start": 1, "tgl_end": 31, "col_sel": {},
          "only_selisih": False}
    payload = e._prepare_rows(st)
    col_ids = [c[0] for c in COLUMNS]
    idx = col_ids.index(KOLOM_KETERANGAN)
    check("C1 values payload memuat keterangan indeks-12 == EXPECT",
          idx == 12 and all(
              it[2]["values"][idx] == EXPECT[i]
              for i, it in enumerate(payload["items"])),
          f"idx={idx}")
    check("C2 baris cocok tampil KOSONG ('' — bukan '-')",
          payload["items"][3][2]["values"][idx] == "")
    e3 = _eng()
    e3._cached_base = base.drop(columns=[KOLOM_KETERANGAN])
    payload3 = e3._prepare_rows(st)
    check("C3 defensif: base tanpa kolom keterangan → '-' semua baris "
          "(tanpa exception)",
          all(it[2]["values"][idx] == "-" for it in payload3["items"]),
          str(payload3["items"][0][2]["values"][idx]
              if payload3["items"] else "no items"))


def sec_d_analisa() -> None:
    section("D. ANALISA — rows_keterangan SEJAJAR (5-tuple utuh)")
    e, base = _base()
    an = e._compute_analisa_rows(base)
    check("D1 rows_keterangan hadir & SEJAJAR rows/rows_besar/"
          "rows_rasio (8 baris selisih ≠ 0)",
          len(an.get("rows_keterangan", [])) == len(an["rows"])
          == len(an["rows_besar"]) == len(an["rows_rasio"]) == 8,
          str(len(an.get("rows_keterangan", []))))
    check("D2 kontrak rows 5-tuple TETAP (Tk legacy)",
          all(len(r) == 5 for r in an["rows"]))
    check("D3 nilai analisa urut |selisih| ↓ == EXPECT_ANALISA",
          an["rows_keterangan"] == EXPECT_ANALISA,
          str(an["rows_keterangan"]))


def sec_e_export() -> None:
    section("E. EXPORT — posisi, nilai == UI, defensif, RIBUAN")
    _e, base = _base()
    ex = build_selisih_export_df(
        base, 1, 31, audit_cols=["Saldo", "PO Menunggu"])
    check("E1 'Keterangan' tepat setelah 'Rasio Satuan' di export",
          SELISIH_EXPORT_COLUMNS.index(KOLOM_KETERANGAN)
          == SELISIH_EXPORT_COLUMNS.index("Rasio Satuan") + 1
          and list(ex.columns) == SELISIH_EXPORT_COLUMNS
          + ["Saldo", "PO Menunggu"],
          str(list(ex.columns)))
    check("E2 nilai export IDENTIK dgn base (UI == export)",
          ex[KOLOM_KETERANGAN].tolist() == EXPECT,
          str(ex[KOLOM_KETERANGAN].tolist()))
    ex_old = build_selisih_export_df(
        base.drop(columns=[KOLOM_KETERANGAN]), 1, 31)
    check("E3 defensif: base lama tanpa kolom → '-' semua baris",
          ex_old[KOLOM_KETERANGAN].tolist() == ["-"] * 10,
          str(ex_old[KOLOM_KETERANGAN].tolist()))
    # --- PEMISAH RIBUAN (openpyxl round-trip) ------------------------
    fd, tmp = tempfile.mkstemp(suffix=".xlsx")
    os.close(fd)
    try:
        with pd.ExcelWriter(tmp, engine="openpyxl") as wr:
            write_selisih_sheet(wr, ex)
        from openpyxl import load_workbook
        wb = load_workbook(tmp)
        ws = wb["Selisih IN per Resto"]
        hdr = {c.value: c.column for c in ws[1]}

        def _fmt(col: str, r: int) -> str:
            return ws.cell(row=r + 2, column=hdr[col]).number_format

        def _val(col: str, r: int):
            return ws.cell(row=r + 2, column=hdr[col]).value

        check("E4 ribuan: Kiriman HO 10 → '#,##0;(#,##0)'",
              _fmt("Kiriman HO", 0) == "#,##0;(#,##0)"
              and _val("Kiriman HO", 0) == 10.0)
        check("E5 ribuan: Kiriman HO 12500.5 → '#,##0.0;(#,##0.0)'",
              _fmt("Kiriman HO", 9) == "#,##0.0;(#,##0.0)"
              and _val("Kiriman HO", 9) == 12500.5)
        check("E6 ribuan: Sheet Barang Masuk 12000 → '#,##0;(#,##0)'",
              _fmt("Sheet Barang Masuk", 1) == "#,##0;(#,##0)")
        check("E7 ribuan: Selisih −12500.5 → format pecahan "
              "(minus kurung akuntan)",
              _fmt("Selisih", 9) == "#,##0.0;(#,##0.0)"
              and _val("Selisih", 9) == -12500.5)
        check("E8 ribuan: Hasil SO 100 → '#,##0;(#,##0)'",
              _fmt("Hasil SO", 0) == "#,##0;(#,##0)")
        check("E9 ribuan: kolom audit opsional Saldo & PO Menunggu ikut "
              "ribuan",
              _fmt("Saldo", 0) == "#,##0;(#,##0)"
              and _fmt("PO Menunggu", 0) == "#,##0;(#,##0)")
        check("E10 teks tak disentuh: 'Rasio Satuan' & 'Keterangan' "
             "tetap General + nilai benar",
              _fmt("Rasio Satuan", 0) == "General"
              and _fmt("Keterangan", 0) == "General"
              and _val("Keterangan", 0) == KETERANGAN_BELUM_INPUT_BM)
        check("E11 'Tanggal' tak diformat ribuan",
              _fmt("Tanggal", 0) == "General")
    finally:
        with contextlib.suppress(OSError):
            os.unlink(tmp)


def sec_f_qt() -> None:
    section("F. QT — _ANALISA_COLS posisi + render offscreen")
    from src.ui_qt.views.in_selisih_view import InSelisihViewQt
    cols_c = list(InSelisihViewQt._ANALISA_COLS)
    check("F1 Qt _ANALISA_COLS: 'Keterangan' tepat setelah "
          "'Rasio Satuan', sebelum 'KATEGORI'",
          cols_c[cols_c.index("Rasio Satuan") + 1] == "Keterangan"
          and cols_c[cols_c.index("Rasio Satuan") + 2] == "KATEGORI",
          str(cols_c))
    # F2 — render offscreen tabel UTAMA (harness pola
    # test_pilih_kemasan_v32357 §E: QApplication offscreen + _Ctx +
    # view + model read-back): _render(payload §C) → kolom 'Keterangan'
    # ber-nilai EXPECT per baris (bukti UI menampilkan kolom, bukan
    # hanya hadir di engine).
    try:
        from test_ui_qt import spin, wait_until
    except Exception as exc:  # harness Qt tak tersedia → gagal jujur
        check("F2 harness Qt tersedia", False, f"import gagal: {exc}")
        return

    from PySide6.QtWidgets import QApplication
    if QApplication.instance() is None:  # pragma: no cover
        QApplication([])

    class _Signal:
        def connect(self, *_a, **_k):
            pass

    class _Ctx:
        data_ready = _Signal()
        append1_df = None
        in_detail_df = None
        audit_result = None
        defer_heavy = staticmethod(lambda f: f())

        def log(self, *_a):
            pass

        def set_status(self, *_a):
            pass

    # payload §C (10 baris penuh — checkbox 'Hanya Selisih ≠ 0' off)
    e, base = _base()
    e._cached_base = base
    st = {"tgl_start": 1, "tgl_end": 31, "col_sel": {},
          "only_selisih": False}
    payload = e._prepare_rows(st)

    view = InSelisihViewQt(_Ctx())
    view.resize(1920, 900)
    view.show()
    # REAL invokasi render produksi (jalur tabel utama — bukan analisa)
    view._render(payload)
    ok = wait_until(lambda: view._table.model().rowCount() == 10,
                    timeout=15.0)
    model = view._table.model()
    cols_t = [model.column_name(i) for i in range(model.columnCount())]
    idx_ket = (cols_t.index(KOLOM_KETERANGAN)
               if KOLOM_KETERANGAN in cols_t else -1)
    ket_vals = ([model.text_at(r, idx_ket)
                 for r in range(model.rowCount())]
                if idx_ket >= 0 else [])
    check("F2 render tabel utama: kolom 'Keterangan' TEPAT KANAN "
          "'Rasio Satuan' + nilai per baris == EXPECT (10 skenario)",
          ok and model.rowCount() == 10 and idx_ket >= 0
          and idx_ket == cols_t.index(KOLOM_RASIO_SATUAN) + 1
          and ket_vals == EXPECT,
          f"cols={cols_t} vals={ket_vals}")
    # F3 — mode 📈 ANALISA: _render_analisa membawa baris keterangan
    # via rows_keterangan SEJAJAR; urutan TAMPIL tabel analisa = sort
    # default kolom 'Selisih IN' desc NILAI BERTANDA (perilaku tabel
    # analisa pra-v3.23.58): 12000, 7, 4, 2.5, −5, −7, −10, −12500.5
    # → r1 r2 r7 r8 r5 r6 r0 r9 (multiset == EXPECT_ANALISA engine).
    view._mode = "analisa"
    view._render(payload)
    ok2 = wait_until(lambda: view._table.model().rowCount() == 8,
                     timeout=15.0)
    model2 = view._table.model()
    cols_a = [model2.column_name(i) for i in range(model2.columnCount())]
    idx_ka = (cols_a.index(KOLOM_KETERANGAN)
              if KOLOM_KETERANGAN in cols_a else -1)
    ket_a = ([model2.text_at(r, idx_ka)
              for r in range(model2.rowCount())]
             if idx_ka >= 0 else [])
    _EXPECT_ANALISA_TAMPIL = [EXPECT[1], EXPECT[2], EXPECT[7],
                              EXPECT[8], EXPECT[5], EXPECT[6],
                              EXPECT[0], EXPECT[9]]
    check("F3 render ANALISA: baris 'Keterangan' == EXPECT_ANALISA "
          "(multiset) + urut tampil 'Selisih IN' desc (8 baris)",
          ok2 and idx_ka >= 0 and ket_a == _EXPECT_ANALISA_TAMPIL
          and sorted(ket_a) == sorted(EXPECT_ANALISA),
          f"cols={cols_a} vals={ket_a}")
    view.hide()
    view.deleteLater()
    spin(30)


def main() -> None:
    print("test_keterangan_selisih_v32358 — KOLOM KETERANGAN BM vs IN "
          "+ export pemisah ribuan (v3.23.58)")
    sec_a_unit()
    sec_b_engine()
    sec_c_payload()
    sec_d_analisa()
    sec_e_export()
    sec_f_qt()
    print(f"\nTOTAL: PASS={_PASS} FAIL={_FAIL}")
    if _FAIL:
        sys.exit(1)


if __name__ == "__main__":
    main()
