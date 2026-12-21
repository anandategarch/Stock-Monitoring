"""
test_rasio_presisi_v32344.py — Regression gate fix presisi tampilan
Rasio Satuan (v3.23.44): rasio pecahan MULTI-DESIMAL ditampilkan TANPA
pembulatan ('500.000,004', bukan '500.000,0').

Latar (temuan user pasca-merge PR #31 / v3.23.43): _fmt_qty()
membulatkan pecahan ke 1 desimal; sampel 32.24 real memuat rasio
500000.004 → kolom "Rasio Satuan" berpotensi menampilkan '500.000,0',
bukan nilai presisinya. Perhitungan tetap memakai rasio ASLI (float
peta tak tersentuh) — yang hilang presisi HANYA teks. Test v3.23.43
menguji pecahan 25,5 (1 desimal) tapi belum pecahan > 1 desimal.

Mengunci kontrak fix v3.23.44:

  §A UNIT _fmt_rasio — presisi penuh gaya Indonesia: bulat → ribuan
      titik ('5.400'); pecahan → SEMUA digit sumber, koma desimal
      ('500.000,004'/'12,05'/'0,125'); honest repr (1/3 utuh, jangan
      menebak); nilai 1-desimal paritas lama ('25,5'); BATASAN
      perubahan — _fmt_qty utk qty TETAP 1 desimal ('123,5').
  §B KOLOM — build_satuan_besar_columns: kmap rasio 500000.004 →
      kolom '1 KARUNG = 500.000,004 GR'; perhitungan dekomposisi tetap
      pakai rasio ASLI (selisih==rasio → '1 KARUNG' tanpa sisa;
      2×rasio → '2 KARUNG'; sisa kecil → 1 desimal paritas qty);
      multi-tingkat → kemasan terbesar valid; konflik rasio pecahan
      dibuang (jangan menebak); paritas v3.23.43 utuh (5.200/25,5).
  §C END-TO-END sumber→peta→kolom — header ASLI kedua format (42.05
      '#Sat. Kirim'/'Rasio Satuan'/'#Sat. Terkecil'; 32.24 'Satuan'/
      'Rasio Satuan'/'Satuan (Unit#1)') → build_konversi_map nilai
      float PERSIS (round-trip) → kolom presisi penuh — bukti TANPA
      hardcode/rounding di sepanjang rantai; lookup_rasio (PO
      Menunggu) pecahan multi-desimal utuh.
  §D INTEGRASI — _compute_base kolom rasio presisi; payload
      _prepare_rows nilai terformat; analisa rows_rasio; export
      build_selisih_export_df string IDENTIK base (UI == Analisa ==
      Excel); kolom numerik lama tak berubah.
  §E RENDER Qt offscreen (RINGAN) — jalur worker penuh: sel tabel
      '1 KARUNG = 500.000,004 GR' benar + kolom TAMPAK (priority) +
      mode 📈 Analisa nilai presisi + kontrak _ANALISA_COLS utuh.

Pemakaian:
    QT_QPA_PLATFORM=offscreen python test_rasio_presisi_v32344.py
    exit 0 = semua PASS.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import time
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


# Fixture kmap rasio pecahan MULTI-DESIMAL — struktur PERSIS
# build_konversi_map (konversi_satuan.py); 500000.004 = sampel real
# file 32.24 (temuan user v3.23.44).
KMAP_FRAC = {
    "rasio": {
        ("BERAS PREMIUM", "KARUNG"): 500000.004,
        ("BERAS PREMIUM", "LUSIN"): 12.0,
        ("BERAS PREMIUM", "GR"): 1.0,
    },
    "terkecil": {"BERAS PREMIUM": "GR"},
    "konflik": set(),
    "n_rasio": 3, "n_barang": 1, "n_conflict": 0,
}
# KARUNG rasio pecahan KONFLIK antar baris sumber → meragukan; LUSIN
# valid (guard v3.23.43 tetap jalan utk rasio presisi).
KMAP_FRAC_KONFLIK = {
    "rasio": {
        ("BERAS PREMIUM", "KARUNG"): 500000.004,  # first-win (lookup lama)
        ("BERAS PREMIUM", "LUSIN"): 12.0,
        ("BERAS PREMIUM", "GR"): 1.0,
    },
    "terkecil": {"BERAS PREMIUM": "GR"},
    "konflik": {("BERAS PREMIUM", "KARUNG")},
    "n_rasio": 3, "n_barang": 1, "n_conflict": 1,
}
# Paritas v3.23.43 (fixture suite itu — jangan berubah oleh fix ini).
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


# ============================================================
# §A UNIT _fmt_rasio — presisi penuh gaya Indonesia
# ============================================================
def sec_a_unit() -> None:
    section("A. UNIT _fmt_rasio — presisi penuh (fix v3.23.44)")
    from src.business.satuan_besar import _fmt_qty, _fmt_rasio

    # (a) bulat → ribuan titik (paritas fmt_int_id)
    check("A1 bulat → ribuan titik: 5400→'5.400' · 5200→'5.200' · "
          "1→'1'",
          _fmt_rasio(5400.0) == "5.400"
          and _fmt_rasio(5200.0) == "5.200"
          and _fmt_rasio(1.0) == "1")
    # (b) pecahan 1-desimal → paritas LAMA (tidak berubah)
    check("A2 pecahan 1-desimal paritas lama: 25,5 · 200,5 · 0,5",
          _fmt_rasio(25.5) == "25,5"
          and _fmt_rasio(200.5) == "200,5"
          and _fmt_rasio(0.5) == "0,5")
    # (c) FIX presisi — pecahan MULTI-DESIMAL tanpa pembulatan
    #     (temuan user: sampel 32.24 real memuat rasio 500000.004)
    check("A3 FIX: pecahan multi-desimal TANPA pembulatan — "
          "500000.004→'500.000,004' · 12.05→'12,05' · 0.125→'0,125' · "
          "123.456→'123,456'",
          _fmt_rasio(500000.004) == "500.000,004"
          and _fmt_rasio(12.05) == "12,05"
          and _fmt_rasio(0.125) == "0,125"
          and _fmt_rasio(123.456) == "123,456")
    # (d) bukti fix: output LAMA ('500.000,0') TIDAK lagi dihasilkan
    check("A4 bukti fix: 500000.004 TIDAK tampil '500.000,0' "
          "(output _fmt_qty lama)",
          _fmt_rasio(500000.004) != _fmt_qty(500000.004)
          and _fmt_rasio(500000.004) == "500.000,004")
    # (e) honest repr — jangan menebak: 1/3 tampil utuh
    check("A5 honest repr (jangan menebak): 1/3 → '0,3333333333333333'",
          _fmt_rasio(1 / 3) == "0,3333333333333333")
    # (f) negatif defensif (jalur tampilan selalu rasio > 1 — jaga tanda)
    check("A6 negatif defensif: -25,5 · -500.000,004",
          _fmt_rasio(-25.5) == "-25,5"
          and _fmt_rasio(-500000.004) == "-500.000,004")
    # (g) BATASAN perubahan: _fmt_qty utk QTY tetap 1 desimal —
    #     paritas _fmt_num engine + penahan residu float (a−n·rasio
    #     0.099999… → '0,1', bukan '0,0999999999998')
    check("A7 BATASAN: _fmt_qty (qty/sisa — hasil hitung) TETAP "
          "1-desimal: 123.456→'123,5' · 0.125→'0,1' · 500000.004→"
          "'500.000,0' (perubahan HANYA di rasio)",
          _fmt_qty(123.456) == "123,5"
          and _fmt_qty(0.125) == "0,1"
          and _fmt_qty(500000.004) == "500.000,0")


# ============================================================
# §B KOLOM — presisi rasio + perhitungan tetap rasio ASLI
# ============================================================
def sec_b_kolom() -> None:
    section("B. KOLOM 'Rasio Satuan' presisi penuh + dekomposisi utuh")
    from src.business.satuan_besar import (
        build_satuan_besar_column,
        build_satuan_besar_columns,
        uraikan_ke_satuan_besar,
    )

    # (a) rasio pecahan multi-desimal → kolom presisi penuh (fix inti)
    _b, r = build_satuan_besar_columns(
        [500000.004], ["BERAS PREMIUM"], ["GR"], KMAP_FRAC)
    check("B1 FIX: kolom rasio '1 KARUNG = 500.000,004 GR' (bukan "
          "'500.000,0')",
          r == ["1 KARUNG = 500.000,004 GR"], f"got {r}")

    # (b) dekomposisi tetap pakai rasio ASLI (float peta utuh):
    #     selisih == rasio → '1 KARUNG' persis (sisa 0, bukan sisa
    #     sampah); 2×rasio → '2 KARUNG'; sisa kecil → qty 1-desimal
    b2, r2 = build_satuan_besar_columns(
        [500000.004, 1000000.008, 500000.005, -500000.004],
        ["BERAS PREMIUM"] * 4, ["GR"] * 4, KMAP_FRAC)
    check("B2 dekomposisi pakai rasio ASLI: '1 KARUNG'/'2 KARUNG'/"
          "'1 KARUNG 0,0 GR'/'-1 KARUNG' (perhitungan tak berubah)",
          b2 == ["1 KARUNG", "2 KARUNG", "1 KARUNG 0,0 GR",
                 "-1 KARUNG"], f"got {b2}")
    check("B3 rasio TERPILIH utk 4 baris ini semuanya KARUNG (semua "
          "kuantitas ≥ rasio — v3.23.57 per-baris; validasi tetap "
          "di-cache per (barang, satuan))",
          r2 == ["1 KARUNG = 500.000,004 GR"] * 4, f"got {r2}")

    # (c) v3.23.57 — multi-tingkat: kemasan TERPILIH per baris: 25 <
    #     KARUNG 500000.004 (tak terpenuhi) → LUSIN 12 (2 LUSIN 1 GR);
    #     rasio mengikuti kemasan yang BENAR-BENAR dipakai baris itu
    #     (presisi penuh tetap dipegang jalur KARUNG — B1/B2)
    b3c, r3 = build_satuan_besar_columns(
        [25.0, 500000.004], ["BERAS PREMIUM"] * 2, ["GR"] * 2, KMAP_FRAC)
    check("B4 multi-tingkat → rasio kemasan TERPILIH per baris "
          "(v3.23.57): 25 → '1 LUSIN = 12 GR' (2 LUSIN 1 GR); "
          "500.000,004 → KARUNG presisi penuh",
          b3c == ["2 LUSIN 1 GR", "1 KARUNG"]
          and r3 == ["1 LUSIN = 12 GR",
                     "1 KARUNG = 500.000,004 GR"],
          f"got {b3c}, {r3}")

    # (d) guard konflik v3.23.43 tetap jalan utk rasio pecahan:
    #     KARUNG meragukan dibuang → LUSIN valid dipakai
    b4, r4 = build_satuan_besar_columns(
        [24.0], ["BERAS PREMIUM"], ["GR"], KMAP_FRAC_KONFLIK)
    check("B5 konflik rasio pecahan dibuang (jangan menebak) → LUSIN "
          "'2 LUSIN' + '1 LUSIN = 12 GR'",
          b4 == ["2 LUSIN"] and r4 == ["1 LUSIN = 12 GR"],
          f"got {b4}, {r4}")

    # (e) PARITAS v3.23.43 — nilai lama TIDAK berubah oleh fix
    #     (v3.23.57: 200 → LUSIN — pemilihan kemasan per-baris)
    sel = [15600.0, 5400.0, 200.0, -5400.0, 0.0]
    b5, r5 = build_satuan_besar_columns(
        sel, ["GULA PASIR"] * 5, ["GR"] * 5, KMAP_OK)
    check("B6 paritas v3.23.43 D1 (v3.23.57 per-baris): rasio "
          "terpilih KARTON×2 · LUSIN · KARTON · '-'",
          r5 == ["1 KARTON = 5.200 GR", "1 KARTON = 5.200 GR",
                 "1 LUSIN = 12 GR", "1 KARTON = 5.200 GR", "-"],
          f"got {r5}")
    check("B7 paritas v3.23.43 D2: uraian besar utuh (v3.23.57: "
          "200 → '16 LUSIN 8 GR')",
          b5 == ["3 KARTON", "1 KARTON 200 GR", "16 LUSIN 8 GR",
                 "-1 KARTON 200 GR", "0 GR"], f"got {b5}")
    check("B8 paritas v3.23.43 D3: pecahan 1-desimal "
          "'1 KARTON = 25,5 PCS'",
          build_satuan_besar_columns(
              [51.0], ["TEH BOTOL"], ["PCS"], KMAP_OK)[1]
          == ["1 KARTON = 25,5 PCS"])
    check("B9 wrapper lama build_satuan_besar_column IDENTIK kolom "
          "besar (API v3.23.42 dipertahankan)",
          build_satuan_besar_column(
              [500000.004], ["BERAS PREMIUM"], ["GR"], KMAP_FRAC)
          == ["1 KARUNG"])
    check("B10 API tunggal uraikan_ke_satuan_besar ikut presisi "
          "konteks (nilai rasio ASLI)",
          uraikan_ke_satuan_besar(500000.004, "BERAS PREMIUM", "GR",
                                  KMAP_FRAC) == "1 KARUNG")


# ============================================================
# §C END-TO-END sumber → peta → kolom (header ASLI kedua format)
# ============================================================
def sec_c_end_to_end() -> None:
    section("C. END-TO-END header ASLI 42.05 & 32.24 → peta → kolom")
    from src.business.satuan_besar import build_satuan_besar_columns
    from src.pipeline.konversi_satuan import (
        KOL_RASIO,
        KOL_SATUAN_DOK,
        KOL_TERKECIL,
        build_konversi_map,
        lookup_rasio,
        resolve_konversi_kolom,
    )

    RASIO_SRC = 500000.004  # sampel 32.24 real (temuan user)

    def _mk_df(headers, sumber):
        """Frame kolom BAKU dari header ASLI via resolve (rantai
        pipeline nyata: fn_4205/fn_3224 → rename → concat)."""
        m = resolve_konversi_kolom(headers, sumber)
        assert KOL_RASIO in m and KOL_TERKECIL in m, \
            f"mapping {sumber} tidak lengkap: {m}"
        return pd.DataFrame({
            "Nama Barang": ["BERAS PREMIUM"],
            KOL_SATUAN_DOK: ["KARUNG"],
            KOL_RASIO: [RASIO_SRC],
            KOL_TERKECIL: ["GR"],
        })

    # (a) 42.05 — header ASLI (mapping tak berubah, task §2 v3.23.43)
    h4205 = ["#Sat. Kirim", "Rasio Satuan", "#Sat. Terkecil",
             "Nama Barang"]
    km5 = build_konversi_map(_mk_df(h4205, "4205"))
    got5 = km5["rasio"].get(("BERAS PREMIUM", "KARUNG"))
    _, r5 = build_satuan_besar_columns(
        [500000.004], ["BERAS PREMIUM"], ["GR"], km5)
    check("C1 42.05 header asli → peta float PERSIS (round-trip "
          "500000.004) → kolom presisi penuh",
          got5 == RASIO_SRC
          and r5 == ["1 KARUNG = 500.000,004 GR"],
          f"peta={got5!r} kolom={r5}")

    # (b) 32.24 — header ASLI dgn 'Satuan (Unit#1)' (fix mapping
    #     v3.23.43 tetap; rasio pecahan multi-desimal lolos utuh)
    h3224 = ["Satuan", "Rasio Satuan", "Satuan (Unit#1)",
             "Nama Barang"]
    km4 = build_konversi_map(_mk_df(h3224, "3224"))
    got4 = km4["rasio"].get(("BERAS PREMIUM", "KARUNG"))
    terk4 = km4["terkecil"].get("BERAS PREMIUM")
    _, r4 = build_satuan_besar_columns(
        [500000.004], ["BERAS PREMIUM"], ["GR"], km4)
    check("C2 32.24 header asli 'Satuan (Unit#1)' → terkecil 'GR' "
          "EKSPLISIT + peta presisi → kolom presisi penuh",
          terk4 == "GR" and got4 == RASIO_SRC
          and r4 == ["1 KARUNG = 500.000,004 GR"],
          f"terkecil={terk4!r} peta={got4!r} kolom={r4}")

    # (c) lookup_rasio (PO Menunggu — perhitungan LAMA) pecahan
    #     multi-desinal utuh: rasio ASLI tanpa pembulatan
    check("C3 lookup_rasio (PO Menunggu) pecahan multi-desimal utuh "
          "— perhitungan lama tak tersentuh",
          lookup_rasio(km5, "BERAS PREMIUM", "KARUNG")
          == (RASIO_SRC, "GR"))

    # (d) parse numerik konsisten: rasio string dari Excel
    #     ('500000.004') → float peta identik
    df_str = pd.DataFrame({
        "Nama Barang": ["BERAS PREMIUM"],
        KOL_SATUAN_DOK: ["KARUNG"],
        KOL_RASIO: ["500000.004"],
        KOL_TERKECIL: ["GR"],
    })
    km_s = build_konversi_map(df_str)
    check("C4 rasio STRING sumber ('500000.004') → float peta "
          "identik (to_numeric tak membulatkan)",
          km_s["rasio"].get(("BERAS PREMIUM", "KARUNG")) == RASIO_SRC)


# ============================================================
# §D INTEGRASI — engine + payload + analisa + export
# ============================================================
def _eng() -> "object":
    """Instance engine murni dgn atribut kontrak Mixin (pola suite
    v3.23.42/v3.23.43)."""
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
        "Nama Item": ["BERAS PREMIUM"] * rows,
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


def sec_d_integrasi() -> None:
    section("D. INTEGRASI engine + payload + analisa + export")
    from src.business.export_sheets import build_selisih_export_df
    from src.business.in_selisih_engine import COLUMNS
    from src.business.satuan_besar import (
        KOLOM_RASIO_SATUAN,
        KOLOM_SATUAN_BESAR,
    )

    e = _eng()
    data = pd.DataFrame({
        "Nama Barang": ["BERAS PREMIUM"],
        "NAMA RESTO": ["MLGPAR"],
        "SATUAN": ["GR"],
        "KATEGORI": ["DEVIASI"],
    })
    adf = _audit_df(3)
    adf["Qty BM Rekap"] = [500000.004, 1000000.008, 25.0]
    adf["Selisih Harian"] = [500000.004, 1000000.008, 25.0]
    e.data = data
    e.audit_df = adf
    e.audit_result = {"df": adf, "konversi_map": KMAP_FRAC}
    e._ensure_maps(data)
    base = e._compute_base(data, adf, None)
    # v3.23.57 — rasio per baris: 2 baris KARUNG presisi penuh +
    # baris 25 → LUSIN (kemasan berikutnya yang terpenuhi)
    expect_r = ["1 KARUNG = 500.000,004 GR",
                 "1 KARUNG = 500.000,004 GR", "1 LUSIN = 12 GR"]
    check("D1 _compute_base: kolom rasio presisi penuh utk baris "
          "KARUNG + LUSIN utk baris 25 (v3.23.57 per-baris)",
          list(base[KOLOM_RASIO_SATUAN]) == expect_r,
          f"got {list(base[KOLOM_RASIO_SATUAN])}")
    check("D2 _compute_base: uraian besar pakai rasio asli "
          "('1 KARUNG'/'2 KARUNG'/'2 LUSIN 1 GR' — v3.23.57)",
          list(base[KOLOM_SATUAN_BESAR])
          == ["1 KARUNG", "2 KARUNG", "2 LUSIN 1 GR"],
          f"got {list(base[KOLOM_SATUAN_BESAR])}")
    check("D3 REGRESI: kolom numerik lama tak berubah "
          "(BM/IN/Selisih/SO/COM — angka asli)",
          list(base["Barang Masuk"])
          == [500000.004, 1000000.008, 25.0]
          and list(base["IN"]) == [0.0] * 3
          and list(base["Selisih IN"])
          == [500000.004, 1000000.008, 25.0]
          and list(base["Hasil SO"]) == [100.0] * 3
          and list(base["COM"]) == [0.0] * 3)

    # --- payload: nilai terformat + filter ⧩ ------------------------
    e._cached_base = base
    st = {"col_sel": {}, "tgl_start": 1, "tgl_end": 31,
          "only_selisih": False}
    payload = e._prepare_rows(st)
    col_ids = [c[0] for c in COLUMNS]
    idx_r = col_ids.index(KOLOM_RASIO_SATUAN)
    check("D4 payload: values kolom rasio presisi penuh (indeks 11 — "
          "tepat setelah Satuan Besar)",
          idx_r == 11
          and [it[2]["values"][idx_r] for it in payload["items"]]
          == expect_r,
          f"idx={idx_r}")
    st2 = {"col_sel": {KOLOM_RASIO_SATUAN: expect_r[:1]},
           "tgl_start": 1, "tgl_end": 31, "only_selisih": False}
    payload2 = e._prepare_rows(st2)
    check("D5 filter ⧩ nilai terformat presisi jalan (v3.23.57: 2 "
          "baris KARUNG; baris LUSIN tersaring)",
          len(payload2["items"]) == 2
          and all(it[2]["values"][idx_r] == expect_r[0]
                  for it in payload2["items"]),
          f"n={len(payload2['items'])}")

    # --- analisa: rows_rasio sejajar + kontrak 5-tuple utuh ---------
    an = e._compute_analisa_rows(base)
    check("D6 analisa: rows_rasio presisi SEJAJAR rows_besar/rows; "
          "kontrak rows 5-tuple utuh (per-baris v3.23.57)",
          len(an["rows_rasio"]) == len(an["rows_besar"])
          == len(an["rows"]) == 3
          and all(len(r) == 5 for r in an["rows"])
          and an["rows_rasio"] == expect_r,
          f"rasio={an['rows_rasio']}")

    # --- export: string IDENTIK base (UI == Analisa == Excel) -------
    ex = build_selisih_export_df(base, 1, 31)
    check("D7 export Excel: 'Rasio Satuan' IDENTIK base (string "
          "presisi di-COPY — satu sumber kebenaran)",
          list(ex["Rasio Satuan"]) == list(base[KOLOM_RASIO_SATUAN])
          == expect_r
          and list(ex["Selisih IN (Satuan Besar)"])
          == list(base[KOLOM_SATUAN_BESAR]),
          f"got {list(ex['Rasio Satuan'])}")
    check("D8 export: 'Selisih' numerik tetap (tak tergantikan teks)",
          list(ex["Selisih"]) == [500000.004, 1000000.008, 25.0])


# ============================================================
# §E RENDER Qt offscreen — jalur worker penuh
# ============================================================
def sec_e_render() -> None:
    section("E. RENDER Qt offscreen — tabel + analisa presisi")
    try:
        from test_ui_qt import spin, wait_until
    except Exception as exc:  # harness Qt tak tersedia → gagal jujur
        check("E0 harness Qt tersedia", False, f"import gagal: {exc}")
        return

    from PySide6.QtWidgets import QApplication
    if QApplication.instance() is None:  # pragma: no cover
        QApplication([])

    from src.business.satuan_besar import (
        KOLOM_RASIO_SATUAN,
        KOLOM_SATUAN_BESAR,
    )
    from src.ui_qt.views.in_selisih_view import InSelisihViewQt

    # kontrak _ANALISA_COLS utuh (paritas v3.23.43 G0; v3.23.58 —
    # 'Keterangan' kini tepat setelah 'Rasio Satuan', sebelum KATEGORI)
    cols_c = list(InSelisihViewQt._ANALISA_COLS)
    check("E0 Qt _ANALISA_COLS: 'Rasio Satuan' tepat setelah "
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
    adf["Nama Item"] = ["BERAS PREMIUM"] * 3
    adf["Qty BM Rekap"] = [500000.004, 1000000.008, 500000.004]
    adf["Selisih Harian"] = [500000.004, 1000000.008, -500000.004]
    adf["Tanggal"] = [5, 5, 8]
    data2 = pd.DataFrame({
        "Nama Barang": ["BERAS PREMIUM"],
        "NAMA RESTO": ["MLGPAR"],
        "SATUAN": ["GR"],
        "KATEGORI": ["DEVIASI"],
    })
    view = InSelisihViewQt(_Ctx())
    view.resize(1920, 900)
    view.show()
    view.load_data(data2, None, {"df": adf, "konversi_map": KMAP_FRAC})
    spin(50)
    ok = wait_until(lambda: view._table.model().rowCount() > 0,
                    timeout=15.0)
    cols_t = [view._table.model().column_name(i)
              for i in range(view._table.model().columnCount())]
    expect = "1 KARUNG = 500.000,004 GR"
    check("E1 tabel Qt memuat 'Rasio Satuan' (jalur worker penuh) "
          "tepat setelah Satuan Besar",
          ok and KOLOM_RASIO_SATUAN in cols_t
          and cols_t.index(KOLOM_RASIO_SATUAN)
          == cols_t.index(KOLOM_SATUAN_BESAR) + 1,
          str(cols_t))
    model = view._table.model()
    idx_r = cols_t.index(KOLOM_RASIO_SATUAN) \
        if KOLOM_RASIO_SATUAN in cols_t else -1
    r_vals = [model.text_at(r, idx_r) for r in range(model.rowCount())] \
        if idx_r >= 0 else []
    check("E2 sel tabel presisi penuh ('500.000,004' di seluruh "
          "baris — bukan '500.000,0')",
          r_vals and set(r_vals) == {expect}, str(r_vals))
    hidden = (view._table.isColumnHidden(idx_r) if idx_r >= 0 else True)
    check("E3 kolom 'Rasio Satuan' TAMPAK (priority — tanpa "
          "aktivasi manual)",
          not hidden, f"idx={idx_r} hidden={hidden}")

    # mode 📈 Analisa — nilai presisi identik
    view._cb_mode.setCurrentIndex(1)
    spin(50)

    def _vis_cols():
        m = view._table.model_()
        return [m.column_name(i) for i in range(m.columnCount())
                if not str(m.column_name(i)).startswith("__")]

    ok2 = wait_until(
        lambda: len(_vis_cols()) == len(InSelisihViewQt._ANALISA_COLS)
        and view._table.model().rowCount() > 0, timeout=15.0)
    m2 = view._table.model_()
    cols_a = _vis_cols()
    rs_idx = (cols_a.index(KOLOM_RASIO_SATUAN)
              if KOLOM_RASIO_SATUAN in cols_a else -1)
    rs_vals = [m2.text_at(r, rs_idx) for r in range(m2.rowCount())] \
        if rs_idx >= 0 else []
    check("E4 mode Analisa: urutan _ANALISA_COLS + nilai rasio "
          "presisi IDENTIK tabel",
          ok2 and rs_vals and set(rs_vals) == {expect},
          f"ok={ok2} vals={rs_vals}")
    view.hide()
    view.deleteLater()
    spin(30)


def main() -> int:
    t0 = time.time()
    print("=" * 64)
    print("  TEST RASIO PRESISI v3.23.44 — rasio multi-desimal tanpa "
          "pembulatan")
    print("=" * 64)
    for fn in (sec_a_unit, sec_b_kolom, sec_c_end_to_end,
               sec_d_integrasi, sec_e_render):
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
    print("  SEMUA TES RASIO PRESISI (v3.23.44) LULUS ✓")
    print("=" * 64)
    return 0


if __name__ == "__main__":
    sys.exit(main())
