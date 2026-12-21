"""
test_rasio_satuan_v32343.py — Regression gate perbaikan fitur Satuan
Besar (v3.23.43): mapping 32.24 'Satuan (Unit#1)' + kolom "Rasio
Satuan" + guard rasio konflik (task PR fix).

Mengunci kontrak task "Kerjakan perbaikan fitur Satuan Besar":

  §A HEADER ASLI KEDUA FORMAT (task §1/§2) — resolve_konversi_kolom:
      32.24: 'Satuan (Unit#1)' = kandidat UTAMA KOL_TERKECIL; alias
      lama ('#Sat. Terkecil'/'Sat. Terkecil') tetap fallback;
      42.05: mapping TIDAK berubah ('#Sat. Kirim'/'Rasio Satuan'/
      '#Sat. Terkecil'); kolom konversi tak ada → dict kosong.
  §B PIPELINE fn_3224/fn_4205 — file mock dgn header ASLI kedua
      format: kolom baku SATUAN TERKECIL terisi dari 'Satuan (Unit#1)'
      (32.24) & '#Sat. Terkecil' (42.05); file 32.24 versi LAMA (tanpa
      kolom terkecil) tetap jalan (kolom NA); schema output konsisten.
  §C KONVERSI + SET KONFLIK build_konversi_map — pasangan (barang,
      satuan) rasio BEDA antar baris → masuk set "konflik" (dihitung
      n_conflict); kebijakan first-win lookup_rasio PO Menunggu TIDAK
      berubah; peta tanpa konflik → set kosong; data kosong defensif.
  §D KOLOM "Rasio Satuan" — build_satuan_besar_columns: rasio kemasan
      yang BENAR-BENAR dipakai ("1 KARTON = 5.200 GR" — gaya Indonesia,
      tanpa hardcode); multi-tingkat → rasio kemasan terbesar valid;
      data kosong; satuan rekap ≠ dasar → '-'; peta kosong/tanpa
      kemasan → '-' (task §4 — jangan menebak).
  §E GUARD KONFLIK — pasangan konflik DIBUANG dari pemilihan kemasan:
      konversi memakai kemasan valid lain bila ada (rasio kolom ==
      kemasan yang dipakai); SEMUA kemasan konflik → fallback nilai
      asli + rasio '-'; peta lama (tanpa kunci 'konflik') backward-
      compat; lookup_rasio (PO Menunggu) TETAP first-win (task §5).
  §F INTEGRASI — COLUMNS engine urutan "Selisih IN" → Satuan Besar →
      Rasio Satuan; _compute_base memuat KEDUA kolom + numerik lama
      tak berubah; _prepare_rows payload + filter ⧩ + defensif '-';
      analisa rows_rasio sejajar rows + kontrak 5-tuple utuh; export
      SELISIH_EXPORT_COLUMNS urutan + nilai string IDENTIK base;
      base kosong/None.
  §G RENDER Qt offscreen (RINGAN) — jalur worker penuh: tabel memuat
      kolom baru + sel "1 KARTON = 5.200 GR" benar; kolom PRIORITAS
      tampak tanpa aktivasi manual; mode 📈 Analisa menampilkan
      kolom dgn nilai benar; _ANALISA_COLS urutan.

Pemakaian:
    QT_QPA_PLATFORM=offscreen python test_rasio_satuan_v32343.py
    exit 0 = semua PASS.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import tempfile
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

_PASS = 0
_FAIL = 0
_FAILS: list[str] = []


def check(label: str, ok, detail: str = "") -> None:
    global _PASS, _FAIL
    mark = "✓" if ok else "✗"
    print(f"  {mark} {label}" + ("" if ok else f"  → {detail}"))
    if ok:
        _PASS += 1
    else:
        _FAIL += 1
        _FAILS.append(label)


def section(title: str) -> None:
    print(f"\n== {title} ==")


# Fixture conversion map — struktur PERSIS build_konversi_map
# (konversi_satuan.py) + set "konflik" v3.23.43.
KMAP_OK = {
    "rasio": {
        ("GULA PASIR", "KARTON"): 5200.0,
        ("GULA PASIR", "LUSIN"): 12.0,
        ("GULA PASIR", "GR"): 1.0,
        ("TEH BOTOL", "KARTON"): 25.5,
    },
    "terkecil": {"GULA PASIR": "GR", "TEH BOTOL": "PCS"},
    "konflik": set(),
    "n_rasio": 4, "n_barang": 2, "n_conflict": 0,
}
# KARTON rasionya konflik antar baris sumber → meragukan; LUSIN valid.
KMAP_KONFLIK = {
    "rasio": {
        ("GULA PASIR", "KARTON"): 5200.0,   # first-win (lookup lama)
        ("GULA PASIR", "LUSIN"): 12.0,
        ("GULA PASIR", "GR"): 1.0,
    },
    "terkecil": {"GULA PASIR": "GR"},
    "konflik": {("GULA PASIR", "KARTON")},
    "n_rasio": 3, "n_barang": 1, "n_conflict": 1,
}
# SEMUA kemasan > 1 konflik → tak ada kemasan valid.
KMAP_KONFLIK_TOTAL = {
    "rasio": {("GULA PASIR", "KARTON"): 5200.0,
              ("GULA PASIR", "LUSIN"): 12.0},
    "terkecil": {"GULA PASIR": "GR"},
    "konflik": {("GULA PASIR", "KARTON"), ("GULA PASIR", "LUSIN")},
    "n_rasio": 2, "n_barang": 1, "n_conflict": 2,
}


# ============================================================
# §A HEADER ASLI KEDUA FORMAT — resolve_konversi_kolom
# ============================================================
def sec_a_resolve() -> None:
    section("A. HEADER ASLI 32.24 & 42.05 — resolve_konversi_kolom (task §1/§2)")
    from src.pipeline.konversi_satuan import (
        KOL_RASIO,
        KOL_SATUAN_DOK,
        KOL_TERKECIL,
        resolve_konversi_kolom,
    )

    # 32.24 real: header ASLI memuat 'Satuan (Unit#1)' → kandidat UTAMA
    check("A1 3224: 'Satuan (Unit#1)' → KOL_TERKECIL (mapping utama — task §1)",
          resolve_konversi_kolom(
              ["Tanggal", "Kts (Unit#1)", "Nama Barang", "Nama Gudang",
               "Satuan", "Rasio Satuan", "Satuan (Unit#1)"], "3224") ==
          {KOL_SATUAN_DOK: "Satuan", KOL_RASIO: "Rasio Satuan",
           KOL_TERKECIL: "Satuan (Unit#1)"})
    # alias lama tetap fallback first-match (file versi lain tak putus)
    check("A2 3224: fallback alias '#Sat. Terkecil' (kolom baru absen)",
          resolve_konversi_kolom(
              ["Satuan", "Rasio Satuan", "#Sat. Terkecil"], "3224") ==
          {KOL_SATUAN_DOK: "Satuan", KOL_RASIO: "Rasio Satuan",
           KOL_TERKECIL: "#Sat. Terkecil"})
    check("A3 3224: fallback alias 'Sat. Terkecil'",
          resolve_konversi_kolom(
              ["Satuan", "Rasio Satuan", "Sat. Terkecil"], "3224") ==
          {KOL_SATUAN_DOK: "Satuan", KOL_RASIO: "Rasio Satuan",
           KOL_TERKECIL: "Sat. Terkecil"})
    check("A4 3224: tanpa kolom terkecil → dict 2 kunci (kolom NA "
          "dibuat fn_3224 — perilaku lama)",
          resolve_konversi_kolom(
              ["Tanggal", "Satuan", "Rasio Satuan"], "3224") ==
          {KOL_SATUAN_DOK: "Satuan", KOL_RASIO: "Rasio Satuan"})
    # 42.05 — mapping TIDAK berubah (task §2)
    check("A5 4205: mapping utuh '#Sat. Kirim'/'Rasio Satuan'/"
          "'#Sat. Terkecil' (task §2 — jangan ubah)",
          resolve_konversi_kolom(
              ["#Sat. Kirim", "Rasio Satuan", "#Sat. Terkecil"], "4205") ==
          {KOL_SATUAN_DOK: "#Sat. Kirim", KOL_RASIO: "Rasio Satuan",
           KOL_TERKECIL: "#Sat. Terkecil"})
    check("A6 4205: fallback 'Satuan'/'Sat. Terkecil' tetap jalan",
          resolve_konversi_kolom(
              ["Satuan", "Rasio Satuan", "Sat. Terkecil"], "4205") ==
          {KOL_SATUAN_DOK: "Satuan", KOL_RASIO: "Rasio Satuan",
           KOL_TERKECIL: "Sat. Terkecil"})
    check("A7 kolom konversi tak ada → dict kosong (file lama)",
          resolve_konversi_kolom(["Tanggal", "Kts (Unit#1)"], "3224") == {}
          and resolve_konversi_kolom(None, "4205") == {})


# ============================================================
# §B PIPELINE fn_3224 / fn_4205 — file mock header ASLI
# ============================================================
def sec_b_pipeline() -> None:
    section("B. PIPELINE fn_3224/fn_4205 — header ASLI kedua format file")
    import openpyxl

    from src.pipeline.fn_3224 import fn_3224
    from src.pipeline.fn_4205 import fn_4205
    from src.pipeline.konversi_satuan import (
        KOL_RASIO,
        KOL_SATUAN_DOK,
        KOL_TERKECIL,
        build_konversi_map,
    )

    def _write_xlsx(path, sheet, headers, rows):
        # pola create_mock_file test_mock: 4 baris metadata + header di
        # Excel row 5 (pandas header=4 — fn_combine_folder Skip(3))
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = sheet[:31]
        for i in range(4):
            ws.cell(row=i + 1, column=1,
                    value=f"Metadata {i + 1} - {sheet}")
        for c, h in enumerate(headers, 1):
            ws.cell(row=5, column=c, value=h)
        for r, vals in enumerate(rows, 6):
            for c, v in enumerate(vals, 1):
                ws.cell(row=r, column=c, value=v)
        wb.save(path)

    d = tempfile.mkdtemp(prefix="rs43_")

    def _folder(nm):
        """Subfolder terisolasi per kasus (fn_combine_folder membaca
        SEMUA Excel di folder — file kasus lain tak boleh ikut concat)."""
        fd = os.path.join(d, nm)
        os.makedirs(fd, exist_ok=True)
        return fd

    # (a) 32.24 header ASLI real + 'Satuan (Unit#1)'
    p32 = os.path.join(_folder("a32"), "a32.xlsx")
    _write_xlsx(p32, "#32.24. Rincian Penerimaan Bara",
                ["Tanggal", "Kts (Unit#1)", "Nama Barang", "Nama Gudang",
                 "Nomor # RI", "Nomor # PO", "Tgl/Jam Pembuatan",
                 "Satuan", "Rasio Satuan", "Satuan (Unit#1)"],
                [[datetime(2026, 9, 5), 2, "GULA PASIR",
                  "GUDANG (MLGPAR)", "RI.2026.09.1", "PO.2026.09.1",
                  datetime(2026, 9, 3, 10, 0), "KARTON", 5200, "GR"]])
    f32 = fn_3224(os.path.dirname(p32), "berjalan",
                  sheet_name="#32.24. Rincian Penerimaan Bara")
    check("B1 fn_3224 real: SATUAN TERKECIL terisi dari 'Satuan (Unit#1)'",
          len(f32) == 1 and str(f32[KOL_TERKECIL].iloc[0]) == "GR"
          and str(f32[KOL_SATUAN_DOK].iloc[0]) == "KARTON"
          and float(f32[KOL_RASIO].iloc[0]) == 5200.0,
          f"got {f32.to_dict('records') if len(f32) else 'kosong'}")

    # (b) 32.24 versi LAMA tanpa kolom terkecil — schema tetap konsisten
    p32b = os.path.join(_folder("b32"), "b32.xlsx")
    _write_xlsx(p32b, "#32.24. Rincian Penerimaan Bara",
                ["Tanggal", "Kts (Unit#1)", "Nama Barang", "Nama Gudang",
                 "Nomor # RI", "Nomor # PO", "Tgl/Jam Pembuatan",
                 "Satuan", "Rasio Satuan"],
                [[datetime(2026, 9, 5), 2, "GULA PASIR",
                  "GUDANG (MLGPAR)", "RI.2026.09.1", "PO.2026.09.1",
                  datetime(2026, 9, 3, 10, 0), "KARTON", 5200]])
    f32b = fn_3224(os.path.dirname(p32b), "berjalan",
                   sheet_name="#32.24. Rincian Penerimaan Bara")
    check("B2 fn_3224 lama: kolom terkecil NA (schema tetap ada — "
          "perilaku lama utuh)",
          len(f32b) == 1 and KOL_TERKECIL in f32b.columns
          and f32b[KOL_TERKECIL].isna().all(),
          f"cols={list(f32b.columns)}")

    # (c) 42.05 header ASLI — mapping tak berubah
    p42 = os.path.join(_folder("c42"), "c42.xlsx")
    _write_xlsx(p42, "#42.05. Rincian Pemindahan Bara",
                ["Nomor #Terima", "Gudang #Terima", "Tanggal #Terima",
                 "Nama Barang", "#Qty. Terkecil", "#Tgl/Jam Pembuatan IT",
                 "#Sat. Kirim", "Rasio Satuan", "#Sat. Terkecil"],
                [["IT.2026.09.1", "GUDANG (MLGPAR)", datetime(2026, 9, 5),
                  "GULA PASIR", 200, datetime(2026, 9, 3, 10, 0),
                  "KARTON", 5200, "GR"]])
    f42 = fn_4205(os.path.dirname(p42), mode="berjalan",
                  sheet_name="#42.05. Rincian Pemindahan Bara")
    check("B3 fn_4205: kolom baku dari '#Sat. Kirim'/'#Sat. Terkecil' "
          "(mapping lama utuh)",
          len(f42) == 1 and str(f42[KOL_SATUAN_DOK].iloc[0]) == "KARTON"
          and str(f42[KOL_TERKECIL].iloc[0]) == "GR"
          and float(f42[KOL_RASIO].iloc[0]) == 5200.0,
          f"got {f42.to_dict('records') if len(f42) else 'kosong'}")

    # (d) concat 42.05 + 32.24 → build_konversi_map: terkecil dari
    # 'Satuan (Unit#1)' 32.24 utk barang TANPA nilai eksplisit 42.05
    in_concat = pd.concat([f32, f32b, f42], ignore_index=True, sort=False)
    km = build_konversi_map(in_concat)
    check("B4 peta: rasio (GULA PASIR, KARTON) == 5200 dari kedua sumber; "
          "terkecil GR (eksplisit menang); tanpa konflik",
          km["rasio"].get(("GULA PASIR", "KARTON")) == 5200.0
          and km["terkecil"].get("GULA PASIR") == "GR"
          and km["konflik"] == set() and km["n_conflict"] == 0,
          f"got {km}")

    # (e) barang HANYA ada di 32.24 (tanpa 42.05): terkecil dari kolom
    # 'Satuan (Unit#1)' — bukan cuma inferensi rasio==1
    p32c = os.path.join(_folder("e32"), "e32.xlsx")
    _write_xlsx(p32c, "#32.24. Rincian Penerimaan Bara",
                ["Tanggal", "Kts (Unit#1)", "Nama Barang", "Nama Gudang",
                 "Nomor # RI", "Nomor # PO", "Tgl/Jam Pembuatan",
                 "Satuan", "Rasio Satuan", "Satuan (Unit#1)"],
                [[datetime(2026, 9, 5), 1, "SUSU COKELAT",
                  "GUDANG (MLGPAR)", "RI.2026.09.9", "PO.2026.09.9",
                  datetime(2026, 9, 3, 10, 0), "KARTON", 24.0, "PCS"]])
    f32c = fn_3224(os.path.dirname(p32c), "berjalan",
                   sheet_name="#32.24. Rincian Penerimaan Bara")
    km2 = build_konversi_map(f32c)
    check("B5 barang murni-32.24: terkecil EKSPLISIT 'PCS' dari kolom "
          "'Satuan (Unit#1)' (rasio 24 ≠ 1 — tak mungkin inferensi lama)",
          km2["terkecil"].get("SUSU COKELAT") == "PCS"
          and km2["rasio"].get(("SUSU COKELAT", "KARTON")) == 24.0,
          f"got {km2}")


# ============================================================
# §C SET KONFLIK build_konversi_map
# ============================================================
def sec_c_konflik() -> None:
    section("C. SET KONFLIK build_konversi_map (task §4)")
    from src.pipeline.konversi_satuan import (
        KOL_RASIO,
        KOL_SATUAN_DOK,
        KOL_TERKECIL,
        build_konversi_map,
        lookup_rasio,
    )

    def _mk(rows):
        return pd.DataFrame({
            "Nama Barang": [r[0] for r in rows],
            KOL_SATUAN_DOK: [r[1] for r in rows],
            KOL_RASIO: [r[2] for r in rows],
            KOL_TERKECIL: [r[3] for r in rows],
        })

    # (a) konflik tercatat di set — pasangan + n_conflict
    km = build_konversi_map(_mk([
        ("GULA PASIR", "KARTON", 5200.0, "GR"),
        ("GULA PASIR", "KARTON", 5400.0, "GR"),   # BEDA → konflik
        ("GULA PASIR", "LUSIN", 12.0, "GR"),
    ]))
    check("C1 pasangan rasio beda → set konflik {(GULA PASIR, KARTON)} "
          "+ n_conflict == 1",
          km["konflik"] == {("GULA PASIR", "KARTON")}
          and km["n_conflict"] == 1)
    check("C2 first-win tetap: rasio peta == 5200 (kebijakan lookup "
          "PO Menunggu TAK berubah — task §5)",
          km["rasio"][("GULA PASIR", "KARTON")] == 5200.0
          and lookup_rasio(km, "GULA PASIR", "KARTON")[0] == 5200.0)
    check("C3 pasangan tak konflik tetap dipakai (LUSIN 12)",
          ("GULA PASIR", "LUSIN") not in km["konflik"]
          and lookup_rasio(km, "GULA PASIR", "LUSIN")[0] == 12.0)
    # (b) duplikat rasio SAMA (bukan konflik — toleransi 1e-9)
    km2 = build_konversi_map(_mk([
        ("GULA PASIR", "KARTON", 5200.0, "GR"),
        ("GULA PASIR", "KARTON", 5200.0, "GR"),
        ("GULA PASIR", "KARTON", 5200.0 + 1e-12, "GR"),
    ]))
    check("C4 rasio identik (±1e-12) BUKAN konflik",
          km2["konflik"] == set() and km2["n_conflict"] == 0)
    # (c) tanpa konflik → set kosong; peta kosong/None → set kosong
    km3 = build_konversi_map(_mk([("TEH BOTOL", "KARTON", 24.0, "PCS")]))
    check("C5 peta bersih → set konflik kosong; input None/kosong → "
          "set kosong (defensif data kosong)",
          km3["konflik"] == set()
          and build_konversi_map(None)["konflik"] == set()
          and build_konversi_map(pd.DataFrame())["konflik"] == set())


# ============================================================
# §D KOLOM "Rasio Satuan" — build_satuan_besar_columns
# ============================================================
def sec_d_rasio_column() -> None:
    section("D. KOLOM 'Rasio Satuan' — build_satuan_besar_columns (task §3)")
    from src.business.satuan_besar import (
        KOLOM_RASIO_SATUAN,
        KOLOM_SATUAN_BESAR,
        build_satuan_besar_column,
        build_satuan_besar_columns,
    )

    check("D0 nama kolom tepat: 'Rasio Satuan' + 'Selisih IN (Satuan Besar)'",
          KOLOM_RASIO_SATUAN == "Rasio Satuan"
          and KOLOM_SATUAN_BESAR == "Selisih IN (Satuan Besar)")

    sel = [15600.0, 5400.0, 200.0, -5400.0, 0.0]
    brg = ["GULA PASIR"] * 5
    sat = ["GR"] * 5
    besar, rasio = build_satuan_besar_columns(sel, brg, sat, KMAP_OK)
    # v3.23.57 — rasio PER BARIS mengikuti kuantitas: 15.600/5.400/-5.400
    # → KARTON; 200 (< KARTON, ≥ LUSIN) → LUSIN; 0 → tak ada kemasan '-'
    check("D1 format rasio '1 KARTON = 5.200 GR' (gaya Indonesia) — "
          "kemasan TERPILIH per baris (v3.23.57: 200 → LUSIN, 0 → '-')",
          rasio == ["1 KARTON = 5.200 GR", "1 KARTON = 5.200 GR",
                    "1 LUSIN = 12 GR", "1 KARTON = 5.200 GR", "-"],
          f"got {rasio}")
    check("D2 kolom besar paritas v3.23.42 (uraian; v3.23.57: 200 → "
          "'16 LUSIN 8 GR' — kemasan berikutnya yang terpenuhi)",
          besar == ["3 KARTON", "1 KARTON 200 GR", "16 LUSIN 8 GR",
                    "-1 KARTON 200 GR", "0 GR"], f"got {besar}")
    check("D3 rasio pecahan: '1 KARTON = 25,5 PCS' (1 desimal koma)",
          build_satuan_besar_columns(
              [51.0], ["TEH BOTOL"], ["PCS"], KMAP_OK)[1]
          == ["1 KARTON = 25,5 PCS"])
    check("D4 wrapper lama build_satuan_besar_column IDENTIK kolom besar",
          build_satuan_besar_column(sel, brg, sat, KMAP_OK) == besar)

    # data kosong
    check("D5 data kosong → dua list kosong",
          build_satuan_besar_columns([], [], [], KMAP_OK) == ([], []))

    # satuan rekap ≠ dasar → rasio '-' (data belum terbukti konsisten)
    _, r_kg = build_satuan_besar_columns([5400.0], ["GULA PASIR"], ["KG"],
                                         KMAP_OK)
    check("D6 satuan rekap ≠ dasar (KG vs GR) → rasio '-' + besar "
          "fallback nilai asli",
          r_kg == ["-"], f"got {r_kg}")

    # peta None / tanpa kemasan / barang tak ada
    check("D7 peta None → rasio '-'; barang tanpa kemasan > 1 → '-'",
          build_satuan_besar_columns([100.0], ["X"], ["GR"], None)[1]
          == ["-"]
          and build_satuan_besar_columns(
              [100.0], ["GULA PASIR"], ["GR"],
              {"rasio": {("GULA PASIR", "GR"): 1.0},
               "terkecil": {"GULA PASIR": "GR"}, "konflik": set()})[1]
          == ["-"])
    # NaN: besar '-' + rasio '-' — v3.23.57: tak ada kemasan yang
    # DIPILIH baris NaN (kolom rasio kini per-baris, bukan konteks
    # pasangan — baris tanpa kuantitas tak punya kemasan terpenuhi)
    b_nan, r_nan = build_satuan_besar_columns(
        [float("nan")], ["GULA PASIR"], ["GR"], KMAP_OK)
    check("D8 selisih NaN → besar '-' + rasio '-' (tak ada kemasan "
          "dipilih baris itu — v3.23.57 per-baris)",
          b_nan == ["-"] and r_nan == ["-"],
          f"got {b_nan}, {r_nan}")

    # v3.23.57 — multi-tingkat: kemasan yang DIPILIH mengikuti
    # kuantitas baris (bukan selalu kemasan terbesar): 24 < KARTON
    # 5200 → LUSIN 12 (2×); 15.600 ≥ KARTON → KARTON ("benar-benar
    # dipakai" task §3 + revisi pemilihan rasio satuan)
    b_multi, r_multi = build_satuan_besar_columns(
        [24.0, 15600.0], ["GULA PASIR"] * 2, ["GR"] * 2, KMAP_OK)
    check("D9 multi-tingkat → rasio kemasan TERPILIH per baris: "
          "24 → '1 LUSIN = 12 GR' (2 LUSIN); 15.600 → "
          "'1 KARTON = 5.200 GR' (3 KARTON)",
          b_multi == ["2 LUSIN", "3 KARTON"]
          and r_multi == ["1 LUSIN = 12 GR", "1 KARTON = 5.200 GR"],
          f"got {b_multi}, {r_multi}")


# ============================================================
# §E GUARD KONFLIK — kemasan meragukan dibuang
# ============================================================
def sec_e_guard_konflik() -> None:
    section("E. GUARD KONFLIK — kemasan rasio ragu dibuang (task §4)")
    from src.business.satuan_besar import (
        build_satuan_besar_columns,
        uraikan_ke_satuan_besar,
    )
    from src.pipeline.konversi_satuan import lookup_rasio

    # (a) kemasan terbesar KONFLIK → kemasan valid berikut (LUSIN)
    # dipakai; rasio mengikuti kemasan yang BENAR-BENAR dipakai
    sel = [24.0, 5200.0]
    besar, rasio = build_satuan_besar_columns(
        sel, ["GULA PASIR"] * 2, ["GR"] * 2, KMAP_KONFLIK)
    # 5200 = 433×12 + 4 → "433 LUSIN 4 GR"
    check("E1 kemasan KARTON konflik → konversi LUSIN valid: "
          "'2 LUSIN'/'433 LUSIN 4 GR' + rasio '1 LUSIN = 12 GR'",
          besar == ["2 LUSIN", "433 LUSIN 4 GR"]
          and rasio == ["1 LUSIN = 12 GR"] * 2,
          f"got {besar}, {rasio}")
    # (b) SEMUA kemasan konflik → TIDAK dikonversi (fallback nilai asli)
    besar2, rasio2 = build_satuan_besar_columns(
        [5200.0], ["GULA PASIR"], ["GR"], KMAP_KONFLIK_TOTAL)
    check("E2 semua kemasan konflik → besar fallback nilai asli "
          "'5.200 GR' + rasio '-' (jangan menebak)",
          besar2 == ["5.200 GR"] and rasio2 == ["-"],
          f"got {besar2}, {rasio2}")
    # (c) uraikan_ke_satuan_besar (API tunggal) ikut guard konflik
    check("E3 uraikan_ke_satuan_besar: kemasan konflik dibuang → LUSIN; "
          "konflik total → nilai asli",
          uraikan_ke_satuan_besar(24.0, "GULA PASIR", "GR", KMAP_KONFLIK)
          == "2 LUSIN"
          and uraikan_ke_satuan_besar(24.0, "GULA PASIR", "GR",
                                      KMAP_KONFLIK_TOTAL) == "24 GR")
    # (d) peta tanpa kunci "konflik" (fixture lama / peta v3.23.42) →
    #     perilaku lama utuh (kemasan terbesar dipakai)
    kmap_lama = {k: v for k, v in KMAP_KONFLIK.items() if k != "konflik"}
    check("E4 peta tanpa kunci 'konflik' (peta lama) → perilaku lama "
          "utuh: KARTON tetap dipakai (backward-compat)",
          uraikan_ke_satuan_besar(10400.0, "GULA PASIR", "GR", kmap_lama)
          == "2 KARTON")
    # (e) perhitungan LAMA tak tersentuh: lookup_rasio first-win utk
    #     PO Menunggu tetap membaca rasio meski pasangan konflik
    check("E5 lookup_rasio (PO Menunggu) TIDAK berubah: konflik tetap "
          "first-win 5200 (perhitungan lama utuh)",
          lookup_rasio(KMAP_KONFLIK, "GULA PASIR", "KARTON")
          == (5200.0, "GR"))


# ============================================================
# §F INTEGRASI — engine + payload + analisa + export
# ============================================================
def _eng() -> "object":
    """Instance engine murni dgn atribut kontrak Mixin (pola suite
    v3.23.42)."""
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


def _audit_df(rows: int = 3) -> pd.DataFrame:
    """Frame audit format v3.10 (kolom kanonik build_audit_input)."""
    return pd.DataFrame({
        "Resto": ["MLGPAR"] * rows,
        "Tanggal": [5] * rows,
        "Nama Item": ["GULA PASIR"] * rows,
        "Hasil SO": [100.0] * rows,
        "Qty BM Rekap": [0.0] * rows,
        "Qty SO Kemarin": [90.0] * rows,
        "Qty COM": [0.0] * rows,
        "Penerimaan Sistem": [0.0] * rows,
        "Selisih Harian": [0.0] * rows,
        "Saldo Kumulatif": [0.0] * rows,
        "Qty Delta SO": [0.0] * rows,
        "Qty BK": [0.0] * rows,
        "Status Analisis Audit": ["DEVIASI MURNI"] * rows,
        "Detail & Catatan Audit": ["-"] * rows,
        "Kode IT/RI": [""] * rows,
    })


def _data() -> pd.DataFrame:
    """Frame data app (append1-like) utk _ensure_maps."""
    return pd.DataFrame({
        "Nama Barang": ["GULA PASIR"],
        "NAMA RESTO": ["MLGPAR"],
        "SATUAN": ["GR"],
        "KATEGORI": ["DEVIASI"],
    })


def sec_f_integrasi() -> None:
    section("F. INTEGRASI engine COLUMNS + payload + analisa + export (task §5)")
    from src.business.export_sheets import (
        SELISIH_EXPORT_COLUMNS,
        build_selisih_export_df,
    )
    from src.business.in_selisih_engine import COLUMNS
    from src.business.satuan_besar import (
        KOLOM_RASIO_SATUAN,
        KOLOM_SATUAN_BESAR,
    )

    col_ids = [c[0] for c in COLUMNS]
    check("F1 COLUMNS: urutan 'Selisih IN' → Satuan Besar → Rasio Satuan",
          col_ids[col_ids.index("Selisih IN") + 1] == KOLOM_SATUAN_BESAR
          and col_ids[col_ids.index(KOLOM_SATUAN_BESAR) + 1]
          == KOLOM_RASIO_SATUAN,
          f"got {col_ids}")

    # --- _compute_base: kedua kolom + numerik lama tak berubah ------
    e = _eng()
    data = _data()
    adf = _audit_df(3)
    adf["Qty BM Rekap"] = [15600.0, 5400.0, 200.0]
    adf["Penerimaan Sistem"] = [0.0, 0.0, 0.0]
    # "Selisih IN" base = kolom audit 'Selisih Harian' (kanonik v3.10)
    adf["Selisih Harian"] = [15600.0, 5400.0, 200.0]
    e.data = data
    e.audit_df = adf
    e.audit_result = {"df": adf, "konversi_map": KMAP_OK}
    e._ensure_maps(data)
    base = e._compute_base(data, adf, None)
    check("F2 _compute_base memuat KEDUA kolom presentasi",
          KOLOM_SATUAN_BESAR in base.columns
          and KOLOM_RASIO_SATUAN in base.columns)
    check("F3 nilai kolom baru benar ('3 KARTON'/'1 KARTON 200 GR'/"
          "'16 LUSIN 8 GR' + rasio terpilih per-barang — v3.23.57)",
          list(base[KOLOM_SATUAN_BESAR])
          == ["3 KARTON", "1 KARTON 200 GR", "16 LUSIN 8 GR"]
          and list(base[KOLOM_RASIO_SATUAN])
          == ["1 KARTON = 5.200 GR", "1 KARTON = 5.200 GR",
              "1 LUSIN = 12 GR"],
          f"got {list(base[KOLOM_RASIO_SATUAN])}")
    check("F4 REGRESI: kolom numerik lama tak berubah (BM/IN/Selisih/SO/COM)",
          list(base["Barang Masuk"]) == [15600.0, 5400.0, 200.0]
          and list(base["IN"]) == [0.0, 0.0, 0.0]
          and list(base["Selisih IN"]) == [15600.0, 5400.0, 200.0]
          and list(base["Hasil SO"]) == [100.0] * 3
          and list(base["COM"]) == [0.0] * 3)

    # --- _prepare_rows: payload values + filter ⧩ + defensif ---------
    e._cached_base = base
    st = {"col_sel": {}, "tgl_start": 1, "tgl_end": 31,
          "only_selisih": False}
    payload = e._prepare_rows(st)
    idx_r = col_ids.index(KOLOM_RASIO_SATUAN)
    check("F5 payload: setiap item values memuat kolom Rasio Satuan "
          "(indeks 11 — tepat setelah Satuan Besar)",
          all(it[2]["values"][idx_r] is not None
              for it in payload["items"]) and idx_r == 11,
          f"idx={idx_r}")
    check("F6 payload: nilai terformat kolom benar (per-baris — "
          "v3.23.57: baris 200 → '1 LUSIN = 12 GR')",
          [it[2]["values"][idx_r] for it in payload["items"]]
          == ["1 KARTON = 5.200 GR", "1 KARTON = 5.200 GR",
              "1 LUSIN = 12 GR"],
          str([it[2]["values"][idx_r] for it in payload["items"]]))
    st2 = {"col_sel": {KOLOM_RASIO_SATUAN: ["1 KARTON = 5.200 GR"]},
           "tgl_start": 1, "tgl_end": 31, "only_selisih": False}
    payload2 = e._prepare_rows(st2)
    check("F7 filter ⧩ kolom Rasio Satuan jalan (nilai terformat — "
          "v3.23.57: hanya 2 baris ber-kemasan KARTON)",
          len(payload2["items"]) == 2
          and all(it[2]["values"][idx_r] == "1 KARTON = 5.200 GR"
                  for it in payload2["items"]),
          f"n={len(payload2['items'])}")

    # base lama TANPA kolom → '-' defensif (bukan KeyError)
    base_old = base.drop(columns=[KOLOM_SATUAN_BESAR, KOLOM_RASIO_SATUAN])
    e._cached_base = base_old
    payload_old = e._prepare_rows(st)
    idx_b = col_ids.index(KOLOM_SATUAN_BESAR)
    check("F8 defensif: base lama tanpa kolom → '-' di payload "
          "(bukan KeyError)",
          payload_old["items"]
          and all(it[2]["values"][idx_b] == "-"
                  and it[2]["values"][idx_r] == "-"
                  for it in payload_old["items"]))

    # --- analisa: rows_rasio sejajar + kontrak 5-tuple utuh ------------
    e._cached_base = base
    an = e._compute_analisa_rows(base)
    check("F9 analisa: rows_rasio SEJAJAR rows_besar/rows (per-baris "
          "v3.23.57); kontrak rows 5-tuple utuh (Tk legacy)",
          len(an["rows_rasio"]) == len(an["rows_besar"]) == len(an["rows"])
          and all(len(r) == 5 for r in an["rows"])
          and an["rows_rasio"] == ["1 KARTON = 5.200 GR",
                                   "1 KARTON = 5.200 GR",
                                   "1 LUSIN = 12 GR"],
          f"n={len(an['rows'])}/{len(an['rows_besar'])}/"
          f"{len(an['rows_rasio'])}")

    # --- export: urutan + nilai IDENTIK base ---------------------------
    ex = build_selisih_export_df(base, 1, 31)
    check("F10 SELISIH_EXPORT_COLUMNS: 'Rasio Satuan' tepat setelah "
          "'Selisih IN (Satuan Besar)'",
          SELISIH_EXPORT_COLUMNS[SELISIH_EXPORT_COLUMNS.index(
              KOLOM_SATUAN_BESAR) + 1] == "Rasio Satuan"
          and list(ex.columns) == SELISIH_EXPORT_COLUMNS)
    check("F11 export: nilai string IDENTIK base (UI == export)",
          list(ex["Rasio Satuan"]) == list(base[KOLOM_RASIO_SATUAN])
          and list(ex["Selisih IN (Satuan Besar)"])
          == list(base[KOLOM_SATUAN_BESAR]))
    check("F12 export: 'Selisih' numerik tetap (tak tergantikan teks)",
          list(ex["Selisih"]) == [15600.0, 5400.0, 200.0])

    # base lama tanpa kolom → '-' defensif di export
    ex_lama = build_selisih_export_df(base_old, 1, 31)
    check("F13 defensif: base lama tanpa kolom → '-' di export "
          "(bukan KeyError)",
          list(ex_lama["Rasio Satuan"]) == ["-"] * 3
          and list(ex_lama["Selisih IN (Satuan Besar)"]) == ["-"] * 3)

    # base kosong / None
    check("F14 base None/kosong → export kolom tetap lengkap (data kosong)",
          list(build_selisih_export_df(None, 1, 31).columns)
          == SELISIH_EXPORT_COLUMNS
          and len(build_selisih_export_df(pd.DataFrame(), 1, 31)) == 0)


# ============================================================
# §G RENDER Qt offscreen — jalur worker penuh
# ============================================================
def sec_g_render() -> None:
    section("G. RENDER Qt offscreen — tabel + analisa + priority")
    try:
        from test_ui_qt import spin, wait_until
    except Exception as exc:  # harness Qt tak tersedia → gagal jujur
        check("G0 harness Qt tersedia", False, f"import gagal: {exc}")
        return

    from PySide6.QtWidgets import QApplication
    if QApplication.instance() is None:  # pragma: no cover
        QApplication([])

    from src.business.satuan_besar import (
        KOLOM_RASIO_SATUAN,
        KOLOM_SATUAN_BESAR,
    )
    from src.ui_qt.views.in_selisih_view import InSelisihViewQt

    # kontrak _ANALISA_COLS: Rasio Satuan tepat setelah Satuan Besar
    # (v3.23.58 — 'Keterangan' kini tepat setelah Rasio Satuan,
    # sebelum KATEGORI — task kolom keterangan BM vs IN)
    cols_c = list(InSelisihViewQt._ANALISA_COLS)
    check("G0 Qt _ANALISA_COLS: 'Rasio Satuan' tepat setelah "
          "'Selisih IN (Satuan Besar)', sebelum KATEGORI "
          "(v3.23.58: 'Keterangan' sisip di antaranya)",
          KOLOM_RASIO_SATUAN in cols_c
          and cols_c.index(KOLOM_RASIO_SATUAN)
          == cols_c.index(KOLOM_SATUAN_BESAR) + 1
          and cols_c[cols_c.index(KOLOM_RASIO_SATUAN) + 1] == "Keterangan"
          and cols_c[cols_c.index(KOLOM_RASIO_SATUAN) + 2] == "KATEGORI",
          str(cols_c))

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

    adf = _audit_df(3)
    adf["Nama Item"] = ["GULA PASIR"] * 3
    adf["Qty BM Rekap"] = [15600.0, 5400.0, 5200.0]
    adf["Penerimaan Sistem"] = [0.0, 0.0, 0.0]
    # "Selisih IN" base = 'Selisih Harian' — SEMUA ≠ 0 supaya baris
    # tampil apa pun default checkbox 'Hanya Selisih ≠ 0'
    adf["Selisih Harian"] = [15600.0, 5400.0, -5200.0]
    adf["Tanggal"] = [5, 5, 8]
    data2 = pd.DataFrame({
        "Nama Barang": ["GULA PASIR"],
        "NAMA RESTO": ["MLGPAR"],
        "SATUAN": ["GR"],
        "KATEGORI": ["DEVIASI"],
    })
    view = InSelisihViewQt(_Ctx())
    view.resize(1920, 900)
    view.show()
    view.load_data(data2, None, {"df": adf, "konversi_map": KMAP_OK})
    spin(50)
    ok = wait_until(lambda: view._table.model().rowCount() > 0,
                    timeout=15.0)
    cols_t = [view._table.model().column_name(i)
              for i in range(view._table.model().columnCount())]
    check("G1 tabel Qt memuat 'Rasio Satuan' tepat setelah Satuan Besar "
          "(jalur worker penuh)",
          ok and KOLOM_RASIO_SATUAN in cols_t
          and cols_t.index(KOLOM_RASIO_SATUAN)
          == cols_t.index(KOLOM_SATUAN_BESAR) + 1,
          str(cols_t))
    # nilai sel rasio: seluruh baris konstan '1 KARTON = 5.200 GR'
    model = view._table.model()
    idx_r = cols_t.index(KOLOM_RASIO_SATUAN) \
        if KOLOM_RASIO_SATUAN in cols_t else -1
    r_vals = [model.text_at(r, idx_r) for r in range(model.rowCount())] \
        if idx_r >= 0 else []
    check("G2 sel rasio benar ('1 KARTON = 5.200 GR' di seluruh baris)",
          r_vals and set(r_vals) == {"1 KARTON = 5.200 GR"}, str(r_vals))
    hidden = (view._table.isColumnHidden(idx_r) if idx_r >= 0 else True)
    check("G3 kolom 'Rasio Satuan' TAMPAK (priority — tanpa aktivasi "
          "manual)",
          not hidden, f"idx={idx_r} hidden={hidden}")

    # mode 📈 Analisa
    view._cb_mode.setCurrentIndex(1)
    spin(50)

    def _vis_cols():
        m = view._table.model_()
        return [m.column_name(i) for i in range(m.columnCount())
                if not str(m.column_name(i)).startswith("__")]

    ok2 = wait_until(
        lambda: len(_vis_cols()) == len(InSelisihViewQt._ANALISA_COLS)
        and view._table.model().rowCount() > 0, timeout=15.0)
    cols_a = _vis_cols()
    check("G4 mode Analisa menampilkan kedua kolom presentasi "
          "(urutan _ANALISA_COLS)",
          ok2 and cols_a == list(InSelisihViewQt._ANALISA_COLS),
          str(cols_a))
    m2 = view._table.model_()
    rs_idx = (cols_a.index(KOLOM_RASIO_SATUAN)
              if KOLOM_RASIO_SATUAN in cols_a else -1)
    rs_vals = [m2.text_at(r, rs_idx) for r in range(m2.rowCount())] \
        if rs_idx >= 0 else []
    check("G5 nilai analisa rasio benar utk seluruh baris",
          rs_vals and set(rs_vals) == {"1 KARTON = 5.200 GR"},
          str(rs_vals))
    view.hide()
    view.deleteLater()
    spin(30)


def main() -> int:
    t0 = time.time()
    print("=" * 64)
    print("  TEST RASIO SATUAN v3.23.43 — fix mapping 32.24 + kolom "
          "'Rasio Satuan' + guard konflik")
    print("=" * 64)
    for fn in (sec_a_resolve, sec_b_pipeline, sec_c_konflik,
               sec_d_rasio_column, sec_e_guard_konflik,
               sec_f_integrasi, sec_g_render):
        try:
            fn()
        except Exception as exc:
            import traceback
            traceback.print_exc()
            check(f"{fn.__name__} — CRASH", False, str(exc))
    dt = time.time() - t0
    print("\n" + "=" * 64)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL ({dt:.1f}s)")
    if _FAILS:
        print("  GAGAL:")
        for f in _FAILS:
            print(f"    - {f}")
        print("=" * 64)
        return 1
    print("  SEMUA TES RASIO SATUAN (v3.23.43) LULUS ✓")
    print("=" * 64)
    return 0


if __name__ == "__main__":
    sys.exit(main())
