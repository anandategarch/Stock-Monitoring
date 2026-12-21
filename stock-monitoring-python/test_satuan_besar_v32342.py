"""
test_satuan_besar_v32342.py — Regression gate kolom presentasi
"Selisih IN (Satuan Besar)" (v3.23.42) — tab 📤 Rekap Selisih IN.

Mengunci kontrak task "Tambahkan Kolom Selisih IN dalam Satuan
Kemasan Terbesar":

  §A UNIT uraikan_ke_satuan_besar (satuan_besar.py) — 18 skenario
      wajib task §7: tepat kemasan · beberapa kemasan · kemasan+sisa ·
      di bawah kemasan · negatif · negatif+sisa · nol · tanpa peta ·
      dasar tak diketahui · rasio kosong/invalid · rasio nol/negatif ·
      multi-tingkat/konflik · rasio pecahan · nama mirip lintas
      barang · NaN/non-numerik + residu floating-point · satuan
      baris ≠ dasar (rekap KG vs dasar GR → DILARANG konversi).
  §B ENGINE _compute_base — kolom hadir, nilai benar, dan SEMUA
      kolom numerik lama TIDAK berubah (regresi rumus §6); jalur
      tanpa konversi_map → fallback; data kosong; satuan '-'.
  §C PAYLOAD TABEL _prepare_rows — values memuat kolom baru (indeks
      COLUMNS), filter ⧩ pada nilai terformat, base-tanpa-kolom →
      '-' defensif (bukan KeyError).
  §D ANALISA — rows_besar SEJAJAR rows; kontrak lama rows 5-tuple
      TIDAK berubah (Tk legacy); _ANALISA_COLS Qt memuat kolom baru.
  §E EXPORT build_selisih_export_df — kolom hadir (judul PERSIS UI),
      nilai string IDENTIK dgn base (UI == export), "Selisih"
      numerik tetap, base kosong/None, base tanpa kolom → '-',
      audit_cols opsional tanpa duplikasi.
  §F RENDER Qt offscreen (RINGAN) — InSelisihViewQt.load_data dgn
      audit_result konversi_map → tabel memuat kolom baru + nilai
      sel benar; mode 📈 Analisa menampilkan kolom; kolom PRIORITAS
      tidak disembunyikan otomatis.

Sumber rasio HANYA conversion map build_konversi_map (tidak ada
rasio contoh dari task yang di-hardcode — nilai fixture di sini
untuk MEMVERIFIKASI algoritma, bukan menentukan rasio produksi).

Pemakaian:
    QT_QPA_PLATFORM=offscreen python test_satuan_besar_v32342.py
    exit 0 = semua PASS.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import math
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


# Fixture conversion map — struktur PERSIS build_konversi_map
# (konversi_satuan.py): {"rasio": {(barang_norm, satuan): float},
# "terkecil": {barang_norm: satuan}}. Barang norm = UPPER rapat-spasi.
KMAP = {
    "rasio": {
        ("GULA PASIR", "KARTON"): 5200.0,
        ("GULA PASIR", "LUSIN"): 12.0,
        ("GULA PASIR", "GR"): 1.0,          # rasio 1 = satuan dasar — BUKAN kemasan
        ("TEH BOTOL", "KARTON"): 25.5,       # rasio pecahan valid
        ("GULA COKELAT", "KARTON"): 5000.0,  # nama mirip — harus TERPISAH
    },
    "terkecil": {"GULA PASIR": "GR", "TEH BOTOL": "PCS"},
    "n_rasio": 5, "n_barang": 3, "n_conflict": 0,
}


def _eng() -> "object":
    """Instance engine murni dgn atribut kontrak Mixin."""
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


def _audit_df(rows: int = 4) -> pd.DataFrame:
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


# ============================================================
# §A UNIT — uraikan_ke_satuan_besar
# ============================================================
def sec_a_unit() -> None:
    from src.business.satuan_besar import KOLOM_SATUAN_BESAR, uraikan_ke_satuan_besar

    section("A. Unit uraikan_ke_satuan_besar (task §7 skenario 1-15)")

    g = ("GULA PASIR", "GR", KMAP)   # barang, satuan baris, peta

    check("A1 label kolom tunggal UI/export",
          KOLOM_SATUAN_BESAR == "Selisih IN (Satuan Besar)",
          KOLOM_SATUAN_BESAR)
    # 1 — positif tepat satu kemasan
    check("A2 s1: 5200 GR + rasio 5200 → '1 KARTON'",
          uraikan_ke_satuan_besar(5200.0, *g) == "1 KARTON",
          uraikan_ke_satuan_besar(5200.0, *g))
    # 2 — positif beberapa kemasan
    check("A3 s2: 15600 GR → '3 KARTON'",
          uraikan_ke_satuan_besar(15600.0, *g) == "3 KARTON",
          uraikan_ke_satuan_besar(15600.0, *g))
    # 3 — positif kemasan + sisa
    check("A4 s3: 5400 GR → '1 KARTON 200 GR'",
          uraikan_ke_satuan_besar(5400.0, *g) == "1 KARTON 200 GR",
          uraikan_ke_satuan_besar(5400.0, *g))
    # 4 — lebih kecil dari kemasan TERBESAR → kemasan berikutnya
    #     (v3.23.57 pemilihan per-baris: KARTON 5200 tak terpenuhi
    #     oleh 800 → LUSIN 12 valid berikutnya; 800 = 66×12 + 8)
    check("A5 s4: 800 GR < KARTON → kemasan berikut LUSIN → "
          "'66 LUSIN 8 GR' (v3.23.57 per-baris)",
          uraikan_ke_satuan_besar(800.0, *g) == "66 LUSIN 8 GR",
          uraikan_ke_satuan_besar(800.0, *g))
    # 5 — negatif tepat satu kemasan (tanda di hasil keseluruhan)
    check("A6 s5: -5200 GR → '-1 KARTON'",
          uraikan_ke_satuan_besar(-5200.0, *g) == "-1 KARTON",
          uraikan_ke_satuan_besar(-5200.0, *g))
    # 6 — negatif dengan sisa
    check("A7 s6: -5400 GR → '-1 KARTON 200 GR'",
          uraikan_ke_satuan_besar(-5400.0, *g) == "-1 KARTON 200 GR",
          uraikan_ke_satuan_besar(-5400.0, *g))
    # 7 — nol
    check("A8 s7: 0 → '0 GR'",
          uraikan_ke_satuan_besar(0.0, *g) == "0 GR",
          uraikan_ke_satuan_besar(0.0, *g))
    # 8 — barang tanpa conversion map (peta None / kosong)
    check("A9 s8: kmap None → nilai asli + satuan ('5.400 GR')",
          uraikan_ke_satuan_besar(5400.0, "GULA PASIR", "GR", None)
          == "5.400 GR",
          uraikan_ke_satuan_besar(5400.0, "GULA PASIR", "GR", None))
    check("A10 s8: kmap dict kosong → nilai asli",
          uraikan_ke_satuan_besar(5400.0, "GULA PASIR", "GR", {})
          == "5.400 GR")
    # 9 — satuan dasar tidak diketahui
    _k9 = {"rasio": {("GULA PASIR", "KARTON"): 5200.0}, "terkecil": {}}
    check("A11 s9: terkecil tak diketahui → nilai asli (tanpa konversi)",
          uraikan_ke_satuan_besar(5400.0, "GULA PASIR", "GR", _k9)
          == "5.400 GR",
          uraikan_ke_satuan_besar(5400.0, "GULA PASIR", "GR", _k9))
    # 10 — rasio kosong / tidak valid
    _k10 = {"rasio": {}, "terkecil": {"GULA PASIR": "GR"}}
    check("A12 s10: peta rasio kosong → nilai asli",
          uraikan_ke_satuan_besar(5400.0, "GULA PASIR", "GR", _k10)
          == "5.400 GR")
    _k10b = {"rasio": {("GULA PASIR", "KARTON"): None},
             "terkecil": {"GULA PASIR": "GR"}}
    check("A13 s10: rasio None → dibuang → nilai asli",
          uraikan_ke_satuan_besar(5400.0, "GULA PASIR", "GR", _k10b)
          == "5.400 GR")
    # 11 — rasio nol / negatif / NaN / inf
    _k11 = {"rasio": {("GULA PASIR", "NOL"): 0.0,
                      ("GULA PASIR", "NEG"): -5.0,
                      ("GULA PASIR", "NAN"): float("nan"),
                      ("GULA PASIR", "INF"): float("inf")},
            "terkecil": {"GULA PASIR": "GR"}}
    check("A14 s11: rasio nol/neg/NaN/inf dibuang → nilai asli",
          uraikan_ke_satuan_besar(5400.0, "GULA PASIR", "GR", _k11)
          == "5.400 GR",
          uraikan_ke_satuan_besar(5400.0, "GULA PASIR", "GR", _k11))
    # 12 — beberapa tingkat kemasan → TERBESAR menang (KARTON 5200
    #      vs LUSIN 12); rasio 1 (satuan sama dgn dasar) BUKAN kemasan
    check("A15 s12: multi-tingkat → kemasan terbesar (KARTON bukan LUSIN/GR)",
          uraikan_ke_satuan_besar(10400.0, *g) == "2 KARTON",
          uraikan_ke_satuan_besar(10400.0, *g))
    # 13 — rasio pecahan valid
    check("A16 s13: rasio pecahan 25,5 PCS/KARTON — 51 PCS → '2 KARTON'",
          uraikan_ke_satuan_besar(51.0, "TEH BOTOL", "PCS", KMAP)
          == "2 KARTON",
          uraikan_ke_satuan_besar(51.0, "TEH BOTOL", "PCS", KMAP))
    check("A17 s13: sisa pecahan 12,75 → 1 desimal paritas _fmt_num "
          "('1 KARTON 12,8 PCS')",
          uraikan_ke_satuan_besar(38.25, "TEH BOTOL", "PCS", KMAP)
          == "1 KARTON 12,8 PCS",
          uraikan_ke_satuan_besar(38.25, "TEH BOTOL", "PCS", KMAP))
    # 14 — nama mirip: rasio TIDAK bocor lintas barang
    check("A18 s14: 'GULA COKELAT' tak punya terkecil → nilai asli "
          "(rasio GULA PASIR tak bocor)",
          uraikan_ke_satuan_besar(10400.0, "GULA COKELAT", "GR", KMAP)
          == "10.400 GR",
          uraikan_ke_satuan_besar(10400.0, "GULA COKELAT", "GR", KMAP))
    _k14 = {"rasio": {("GULA PASIR", "KARTON"): 5200.0,
                      ("GULA COKELAT", "KARTON"): 100.0},
            "terkecil": {"GULA PASIR": "GR", "GULA COKELAT": "GR"}}
    check("A19 s14: rasio per-barang — COKELAT 100 ≠ PASIR 5200",
          uraikan_ke_satuan_besar(200.0, "GULA COKELAT", "GR", _k14)
          == "2 KARTON"
          and uraikan_ke_satuan_besar(200.0, "GULA PASIR", "GR", _k14)
          == "200 GR")
    # 15 — data kosong & nilai non-numerik; residu floating-point
    check("A20 s15a: NaN → '-'",
          uraikan_ke_satuan_besar(float("nan"), *g) == "-")
    check("A21 s15a: None → '-'",
          uraikan_ke_satuan_besar(None, *g) == "-")
    check("A22 s15a: string non-numerik → '-'",
          uraikan_ke_satuan_besar("N/A", *g) == "-")
    check("A23 s15a: inf → '-'",
          uraikan_ke_satuan_besar(float("inf"), *g) == "-")
    check("A24 s15b: residu float 5200.0000000001 → '1 KARTON' "
          "(bukan '1 KARTON 0 GR')",
          uraikan_ke_satuan_besar(5200.0000000001, *g) == "1 KARTON",
          uraikan_ke_satuan_besar(5200.0000000001, *g))
    check("A25 s15b: residu float 5199.9999999999 → '1 KARTON'",
          uraikan_ke_satuan_besar(5199.9999999999, *g) == "1 KARTON",
          uraikan_ke_satuan_besar(5199.9999999999, *g))
    check("A26 s15b: string numerik '5400' → '1 KARTON 200 GR'",
          uraikan_ke_satuan_besar("5400", *g) == "1 KARTON 200 GR")
    # — audit satuan: satuan baris ≠ satuan dasar → DILARANG konversi
    check("A27 audit: rekap 'KG' vs dasar 'GR' → nilai asli + 'KG'",
          uraikan_ke_satuan_besar(5400.0, "GULA PASIR", "KG", KMAP)
          == "5.400 KG",
          uraikan_ke_satuan_besar(5400.0, "GULA PASIR", "KG", KMAP))
    check("A28 audit: satuan baris '-' → nilai asli tanpa satuan",
          uraikan_ke_satuan_besar(5400.0, "GULA PASIR", "-", KMAP)
          == "5.400",
          uraikan_ke_satuan_besar(5400.0, "GULA PASIR", "-", KMAP))
    check("A29 audit: satuan baris None → nilai asli",
          uraikan_ke_satuan_besar(-5400.0, "GULA PASIR", None, KMAP)
          == "-5.400",
          uraikan_ke_satuan_besar(-5400.0, "GULA PASIR", None, KMAP))
    check("A30 audit: kemasan 0 dgn satuan baris beda dasar → nilai asli",
          uraikan_ke_satuan_besar(0.0, "GULA PASIR", "KG", KMAP) == "0 KG")
    # barang None/kosong
    check("A31: barang None → nilai asli + satuan",
          uraikan_ke_satuan_besar(5400.0, None, "GR", KMAP) == "5.400 GR")
    # ejaan non-kanonik → norm kunci peta (parity build_konversi_map)
    check("A32: ejaan raw 'gula  pasir' → norm peta → terkonversi",
          uraikan_ke_satuan_besar(10400.0, "gula  pasir", "gr", KMAP)
          == "2 KARTON",
          uraikan_ke_satuan_besar(10400.0, "gula  pasir", "gr", KMAP))
    # build_konversi_map ASLI (pipeline) — kontrak bentuk peta
    from src.pipeline.konversi_satuan import build_konversi_map, lookup_rasio
    in_df = pd.DataFrame({
        "Nama Barang": ["GULA PASIR", "GULA PASIR"],
        "SATUAN DOK": ["KARTON", "GR"],
        "RASIO SATUAN": [5200.0, 1.0],
        "SATUAN TERKECIL": ["GR", "GR"],
    })
    km = build_konversi_map(in_df)
    r, t = lookup_rasio(km, "GULA PASIR", "KARTON")
    check("A33: peta ASLI build_konversi_map cocok dgn uraikan "
          "(rasio 5200, terkecil GR)",
          r == 5200.0 and t == "GR"
          and uraikan_ke_satuan_besar(10400.0, "GULA PASIR", "GR", km)
          == "2 KARTON",
          f"r={r} t={t}")


# ============================================================
# §B ENGINE _compute_base — integrasi + regresi numerik
# ============================================================
def sec_b_engine() -> None:
    from src.business.in_selisih_engine import COLUMNS
    from src.business.satuan_besar import KOLOM_SATUAN_BESAR

    section("B. Engine _compute_base — kolom baru + regresi rumus lama")

    e = _eng()
    data = _data()
    adf = _audit_df(4)
    adf["Selisih Harian"] = [5200.0, 800.0, -5400.0, 0.0]
    adf["Penerimaan Sistem"] = [10400.0, 0.0, 0.0, 0.0]
    adf["Qty BM Rekap"] = [15600.0, 800.0, 0.0, 0.0]
    adf["Saldo Kumulatif"] = [5200.0, 6000.0, 600.0, 600.0]
    e.data = data
    e.audit_df = adf
    e.audit_result = {"df": adf, "konversi_map": KMAP}
    e._ensure_maps(data)
    base = e._compute_base(data, adf, None)

    check("B1: kolom baru hadir di base",
          KOLOM_SATUAN_BESAR in base.columns, str(list(base.columns)))
    idx = [c[0] for c in COLUMNS].index(KOLOM_SATUAN_BESAR)
    check("B2: posisi COLUMNS tepat SETELAH 'Selisih IN' (indeks 10)",
          idx == 10 and [c[0] for c in COLUMNS][9] == "Selisih IN",
          f"idx={idx}")
    got = base[KOLOM_SATUAN_BESAR].tolist()
    # v3.23.57 — 800 < KARTON 5200 → LUSIN 12 (66 LUSIN 8 GR)
    check("B3: nilai kolom = uraian kemasan",
          got == ["1 KARTON", "66 LUSIN 8 GR", "-1 KARTON 200 GR", "0 GR"],
          str(got))
    # — REGRESI: nilai numerik lama TIDAK berubah (task §6/§18) ————
    check("B4: 'Selisih IN' numerik persis input (tidak diganti teks)",
          base["Selisih IN"].tolist() == [5200.0, 800.0, -5400.0, 0.0],
          str(base["Selisih IN"].tolist()))
    check("B5: dtype 'Selisih IN' tetap float (sort/analisa numerik)",
          str(base["Selisih IN"].dtype).startswith(("float", "Float")),
          str(base["Selisih IN"].dtype))
    check("B6: 'Barang Masuk' tak berubah",
          base["Barang Masuk"].tolist() == [15600.0, 800.0, 0.0, 0.0])
    check("B7: 'IN' tak berubah",
          base["IN"].tolist() == [10400.0, 0.0, 0.0, 0.0])
    check("B8: 'Saldo' tak berubah",
          base["Saldo"].tolist() == [5200.0, 6000.0, 600.0, 600.0])
    check("B9: 'Hasil SO'/'COM' tak berubah",
          base["Hasil SO"].tolist() == [100.0] * 4
          and base["COM"].tolist() == [0.0] * 4)
    check("B10: kolom baru TIDAK masuk _NUM_COLS (bukan kolom numerik)",
          KOLOM_SATUAN_BESAR not in
          {"Hasil SO", "COM", "Barang Masuk", "IN", "Selisih IN",
           "Saldo", "PO Menunggu"})
    # tanpa konversi_map → fallback nilai asli (bukan crash)
    e2 = _eng()
    e2.data = data
    e2.audit_df = adf
    e2.audit_result = None            # legacy: tanpa peta
    e2._ensure_maps(data)
    base2 = e2._compute_base(data, adf, None)
    check("B11: audit_result None → fallback '5.200 GR' (nilai asli)",
          base2[KOLOM_SATUAN_BESAR].tolist()
          == ["5.200 GR", "800 GR", "-5.400 GR", "0 GR"],
          str(base2[KOLOM_SATUAN_BESAR].tolist()))
    # audit_result TANPA kunci konversi_map
    e2b = _eng()
    e2b.data = data
    e2b.audit_df = adf
    e2b.audit_result = {"df": adf}
    e2b._ensure_maps(data)
    check("B12: audit_result tanpa 'konversi_map' → fallback aman",
          e2b._compute_base(data, adf, None)[KOLOM_SATUAN_BESAR]
          .tolist()[0] == "5.200 GR")
    # satuan baris ≠ dasar → fallback dgn satuan baris
    data_kg = _data()
    data_kg["SATUAN"] = ["KG"]
    e3 = _eng()
    e3.data = data_kg
    e3.audit_df = adf
    e3.audit_result = {"df": adf, "konversi_map": KMAP}
    e3._ensure_maps(data_kg)
    base3 = e3._compute_base(data_kg, adf, None)
    check("B13: satuan rekap KG ≠ dasar GR → fallback '5.200 KG'",
          base3[KOLOM_SATUAN_BESAR].tolist()[0] == "5.200 KG",
          str(base3[KOLOM_SATUAN_BESAR].tolist()))
    # data kosong
    e4 = _eng()
    e4.data = _data()
    e4.audit_df = _audit_df(0)
    e4.audit_result = {"df": e4.audit_df, "konversi_map": KMAP}
    base4 = e4._compute_base(e4.data, e4.audit_df, None)
    check("B14: audit_df kosong → base kosong tanpa crash",
          base4 is not None and len(base4) == 0, str(len(base4)))
    # satuan '-' di rekap
    data_st = _data()
    data_st["SATUAN"] = [None]
    e5 = _eng()
    e5.data = data_st
    e5.audit_df = adf
    e5.audit_result = {"df": adf, "konversi_map": KMAP}
    e5._ensure_maps(data_st)
    base5 = e5._compute_base(data_st, adf, None)
    check("B15: satuan rekap NA → '-' → nilai asli tanpa satuan",
          base5[KOLOM_SATUAN_BESAR].tolist()[0] == "5.200",
          str(base5[KOLOM_SATUAN_BESAR].tolist()))


# ============================================================
# §C PAYLOAD TABEL _prepare_rows
# ============================================================
def sec_c_payload() -> None:
    from src.business.in_selisih_engine import COLUMNS
    from src.business.satuan_besar import KOLOM_SATUAN_BESAR

    section("C. Payload tabel _prepare_rows — filter/⧩/defensif")

    e = _eng()
    data = _data()
    adf = _audit_df(3)
    adf["Selisih Harian"] = [5200.0, 5400.0, 0.0]
    e.data = data
    e.audit_df = adf
    e.audit_result = {"df": adf, "konversi_map": KMAP}
    e._ensure_maps(data)
    base = e._compute_base(data, adf, None)
    e._cached_base = base

    st = {"col_sel": {}, "tgl_start": 1, "tgl_end": 31,
          "only_selisih": False}
    payload = e._prepare_rows(st)
    col_ids = [c[0] for c in COLUMNS]
    idx = col_ids.index(KOLOM_SATUAN_BESAR)
    check("C1: setiap item values memuat kolom baru (indeks 10)",
          all(it[2]["values"][idx] is not None
              for it in payload["items"]) and idx == 10,
          f"idx={idx}")
    check("C2: nilai terformat kolom benar",
          [it[2]["values"][idx] for it in payload["items"]]
          == ["1 KARTON", "1 KARTON 200 GR", "0 GR"],
          str([it[2]["values"][idx] for it in payload["items"]]))
    # filter ⧩ pada nilai TERFORMAT kolom baru — '1 KARTON' saja
    st2 = {"col_sel": {KOLOM_SATUAN_BESAR: ["1 KARTON"]},
           "tgl_start": 1, "tgl_end": 31, "only_selisih": False}
    payload2 = e._prepare_rows(st2)
    vals2 = [it[2]["values"][idx] for it in payload2["items"]]
    check("C3: filter ⧩ '1 KARTON' → hanya baris persis itu",
          vals2 == ["1 KARTON"], str(vals2))
    # only_selisih: baris 0 GR dibuang — kolom ikut (per-baris utuh)
    st3 = {"col_sel": {}, "tgl_start": 1, "tgl_end": 31,
           "only_selisih": True}
    payload3 = e._prepare_rows(st3)
    vals3 = [it[2]["values"][idx] for it in payload3["items"]]
    check("C4: checkbox 'Hanya Selisih ≠ 0' → baris 0 dibuang",
          vals3 == ["1 KARTON", "1 KARTON 200 GR"], str(vals3))
    # base lama TANPA kolom → '-' defensif (bukan KeyError)
    base_old = base.drop(columns=[KOLOM_SATUAN_BESAR])
    e._cached_base = base_old
    payload4 = e._prepare_rows(st)
    check("C5: base tanpa kolom baru → '-' defensif (bukan crash)",
          [it[2]["values"][idx] for it in payload4["items"]]
          == ["-", "-", "-"],
          str([it[2]["values"][idx] for it in payload4["items"]]))
    e._cached_base = base


# ============================================================
# §D ANALISA — rows_besar + kontrak lama
# ============================================================
def sec_d_analisa() -> None:
    from src.business.satuan_besar import KOLOM_SATUAN_BESAR

    section("D. Analisa — rows_besar sejajar + kontrak 5-tuple lama")

    e = _eng()
    data = _data()
    adf = _audit_df(4)
    adf["Selisih Harian"] = [5400.0, 800.0, -15600.0, 0.0]
    e.data = data
    e.audit_df = adf
    e.audit_result = {"df": adf, "konversi_map": KMAP}
    e._ensure_maps(data)
    base = e._compute_base(data, adf, None)
    an = e._compute_analisa_rows(base)
    rows, besar = an["rows"], an["rows_besar"]
    check("D1: rows_besar sejajar rows (len sama)",
          len(rows) == len(besar) == 3, f"{len(rows)}/{len(besar)}")
    # v3.23.57 — 800 < KARTON 5200 → LUSIN 12 ('66 LUSIN 8 GR')
    check("D2: urutan rows_besar ikut |selisih| ↓ (-3 KARTON dulu)",
          besar == ["-3 KARTON", "1 KARTON 200 GR", "66 LUSIN 8 GR"],
          str(besar))
    check("D3: kontrak lama — rows TETAP 5-tuple (Tk unpack aman)",
          all(len(r) == 5 for r in rows), str(rows[:1]))
    # nol baris → rows_besar kosong
    adf0 = _audit_df(2)
    adf0["Selisih Harian"] = [0.0, 0.0]
    e2 = _eng()
    e2.data = data
    e2.audit_df = adf0
    e2.audit_result = {"df": adf0, "konversi_map": KMAP}
    e2._ensure_maps(data)
    an0 = e2._compute_analisa_rows(e2._compute_base(data, adf0, None))
    check("D4: tanpa baris selisih → rows_besar [] (mode 📈 kosong)",
          an0["rows_besar"] == [] and an0["rows"] == [])
    # frame tanpa kolom baru (defensif) → '' per baris
    base_wo = e._compute_base(data, adf, None).drop(
        columns=[KOLOM_SATUAN_BESAR])
    an2 = e._compute_analisa_rows(base_wo)
    check("D5: frame tanpa kolom → rows_besar '' per baris",
          an2["rows_besar"] == [""] * 3, str(an2["rows_besar"]))


# ============================================================
# §E EXPORT — UI == export
# ============================================================
def sec_e_export() -> None:
    from src.business.export_sheets import (
        AUDIT_EXPORT_COLUMNS,
        SELISIH_EXPORT_COLUMNS,
        build_selisih_export_df,
    )
    from src.business.satuan_besar import KOLOM_SATUAN_BESAR

    section("E. Export — kolom hadir, nilai == UI, numerik utuh")

    e = _eng()
    data = _data()
    adf = _audit_df(4)
    adf["Selisih Harian"] = [5200.0, 800.0, -5400.0, 0.0]
    e.data = data
    e.audit_df = adf
    e.audit_result = {"df": adf, "konversi_map": KMAP}
    e._ensure_maps(data)
    base = e._compute_base(data, adf, None)

    ex = build_selisih_export_df(base, 1, 31)
    check("E1: kolom export hadir dgn judul PERSIS UI",
          KOLOM_SATUAN_BESAR in ex.columns
          and list(ex.columns) == SELISIH_EXPORT_COLUMNS,
          str(list(ex.columns)))
    check("E2: posisi export tepat setelah 'Selisih'",
          list(ex.columns).index(KOLOM_SATUAN_BESAR)
          == list(ex.columns).index("Selisih") + 1)
    # v3.23.57 — 800 < KARTON 5200 → LUSIN 12 ('66 LUSIN 8 GR')
    check("E3: nilai string export IDENTIK dgn base (UI == export)",
          ex[KOLOM_SATUAN_BESAR].tolist()
          == base[KOLOM_SATUAN_BESAR].tolist()
          == ["1 KARTON", "66 LUSIN 8 GR", "-1 KARTON 200 GR", "0 GR"],
          str(ex[KOLOM_SATUAN_BESAR].tolist()))
    check("E4: 'Selisih' numerik TETAP numerik & tak berubah",
          ex["Selisih"].tolist() == [5200.0, 800.0, -5400.0, 0.0]
          and str(ex["Selisih"].dtype).startswith(("float", "Float")))
    # base None / kosong
    check("E5: base None → 0 baris dgn schema lengkap",
          len(build_selisih_export_df(None)) == 0
          and list(build_selisih_export_df(None).columns)
          == SELISIH_EXPORT_COLUMNS)
    check("E6: base empty → 0 baris",
          len(build_selisih_export_df(pd.DataFrame())) == 0)
    # base lama tanpa kolom → '-' (defensif; TIDAK mengarang konversi)
    ex_old = build_selisih_export_df(
        base.drop(columns=[KOLOM_SATUAN_BESAR]), 1, 31)
    check("E7: base tanpa kolom → '-' (defensif)",
          ex_old[KOLOM_SATUAN_BESAR].tolist() == ["-"] * 4,
          str(ex_old[KOLOM_SATUAN_BESAR].tolist()))
    # audit_cols opsional — tanpa duplikasi kolom
    ex_a = build_selisih_export_df(base, 1, 31,
                                   audit_cols=list(AUDIT_EXPORT_COLUMNS))
    check("E8: audit_cols opsional bekerja — tanpa duplikasi kolom",
          list(ex_a.columns) == SELISIH_EXPORT_COLUMNS
          + list(AUDIT_EXPORT_COLUMNS)
          and len(set(ex_a.columns)) == len(ex_a.columns),
          str(list(ex_a.columns)))
    # rentang tanggal memotong baris — kolom ikut terpotong barisnya
    ex_f = build_selisih_export_df(base, 6, 31)
    check("E9: filter rentang tanggal → 0 baris, schema utuh",
          len(ex_f) == 0
          and list(ex_f.columns) == SELISIH_EXPORT_COLUMNS)


# ============================================================
# §F RENDER Qt offscreen — view nyata
# ============================================================
def sec_f_qt() -> None:
    section("F. Render Qt offscreen — tabel + mode Analisa")

    try:
        from test_ui_qt import spin, wait_until
    except Exception as exc:  # harness Qt tak tersedia → skip jujur
        check("F0: harness Qt tersedia", False, f"import gagal: {exc}")
        return

    from PySide6.QtWidgets import QApplication
    if QApplication.instance() is None:  # pragma: no cover
        QApplication([])

    from src.business.satuan_besar import KOLOM_SATUAN_BESAR
    from src.ui_qt.views.in_selisih_view import InSelisihViewQt

    # kontrak view Qt: _ANALISA_COLS memuat kolom baru (task §4)
    cols_c = list(InSelisihViewQt._ANALISA_COLS)
    check("F0: Qt _ANALISA_COLS memuat kolom baru setelah 'Selisih IN'",
          KOLOM_SATUAN_BESAR in cols_c
          and cols_c.index(KOLOM_SATUAN_BESAR)
          == cols_c.index("Selisih IN") + 1,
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

    adf = _audit_df(4)
    adf["Nama Item"] = ["GULA PASIR"] * 4
    adf["Selisih Harian"] = [5200.0, 5400.0, -15600.0, 0.0]
    adf["Tanggal"] = [5, 5, 8, 8]
    # data append1 SATUAN utk map baris — GR semua utk pasangan uji
    data2 = pd.DataFrame({
        "Nama Barang": ["GULA PASIR"],
        "NAMA RESTO": ["MLGPAR"],
        "SATUAN": ["GR"],
        "KATEGORI": ["DEVIASI"],
    })
    view = InSelisihViewQt(_Ctx())
    view.resize(1920, 900)
    view.show()
    view.load_data(data2, None, {"df": adf, "konversi_map": KMAP})
    spin(50)
    ok = wait_until(lambda: view._table.model().rowCount() > 0,
                    timeout=15.0)
    cols_t = [view._table.model().column_name(i)
              for i in range(view._table.model().columnCount())]
    check("F1: tabel Qt memuat kolom baru (jalur worker penuh)",
          ok and KOLOM_SATUAN_BESAR in cols_t, str(cols_t))
    # nilai sel: cari baris dgn 'Selisih IN' -15600 → '-3 KARTON'
    model = view._table.model_()
    found = []
    for r in range(model.rowCount()):
        rec = model.record_row(r) if hasattr(model, "record_row") \
            else None
        vals = (rec if rec is not None else
                {cols_t[c]: model.text_at(r, c)
                 for c in range(len(cols_t))})
        if str(vals.get("Selisih IN", "")) in ("(15.600)", "−15.600",
                                               "-15.600", "15.600"):
            found.append(vals.get(KOLOM_SATUAN_BESAR))
    check("F2: sel kolom baru = '-3 KARTON' utk selisih -15.600",
          "-3 KARTON" in found, str(found))
    idx_f = cols_t.index(KOLOM_SATUAN_BESAR) \
        if KOLOM_SATUAN_BESAR in cols_t else -1
    hidden = (view._table.isColumnHidden(idx_f) if idx_f >= 0 else True)
    check("F3: kolom baru TAMPAK (priority — tanpa aktivasi manual)",
          not hidden, f"idx={idx_f} hidden={hidden}")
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
    check("F4: mode Analisa menampilkan kolom baru",
          ok2 and cols_a == list(InSelisihViewQt._ANALISA_COLS),
          str(cols_a))
    m2 = view._table.model_()
    _all_cols = [m2.column_name(i) for i in range(m2.columnCount())]
    sb_idx = (_all_cols.index(KOLOM_SATUAN_BESAR)
              if KOLOM_SATUAN_BESAR in _all_cols else -1)
    sb_vals = [m2.text_at(r, sb_idx) for r in range(m2.rowCount())] \
        if sb_idx >= 0 else []
    # urutan render tabel = perilaku sort existing (sort_desc
    # 'Selisih IN'); kunci = SET nilai uraian utk 3 baris selisih
    check("F5: nilai analisa = uraian benar utk seluruh baris",
          set(sb_vals) == {"-3 KARTON", "1 KARTON 200 GR", "1 KARTON"},
          str(sb_vals))
    view.hide()
    view.deleteLater()
    spin(30)


def main() -> int:
    t_start = time.monotonic()
    print("=" * 64)
    print("  TEST SATUAN BESAR v3.23.42 — kolom 'Selisih IN (Satuan Besar)'")
    print("=" * 64)
    try:
        sec_a_unit()
    except Exception as exc:
        import traceback
        traceback.print_exc()
        check("§A unit — CRASH", False, str(exc))
    try:
        sec_b_engine()
    except Exception as exc:
        import traceback
        traceback.print_exc()
        check("§B engine — CRASH", False, str(exc))
    try:
        sec_c_payload()
    except Exception as exc:
        import traceback
        traceback.print_exc()
        check("§C payload — CRASH", False, str(exc))
    try:
        sec_d_analisa()
    except Exception as exc:
        import traceback
        traceback.print_exc()
        check("§D analisa — CRASH", False, str(exc))
    try:
        sec_e_export()
    except Exception as exc:
        import traceback
        traceback.print_exc()
        check("§E export — CRASH", False, str(exc))
    try:
        sec_f_qt()
    except Exception as exc:
        import traceback
        traceback.print_exc()
        check("§F Qt — CRASH", False, str(exc))

    print("\n" + "=" * 64)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL "
          f"({time.monotonic() - t_start:.1f}s)")
    if _FAILS:
        for f in _FAILS:
            print(f"   FAIL: {f}")
        print("=" * 64)
        return 1
    print("  SEMUA TES SATUAN BESAR LULUS ✓")
    print("=" * 64)
    return 0


if __name__ == "__main__":
    # math dipakai di fixture rasio pecahan (anti unused import
    # apabila seksi dilompati)
    assert math is not None
    raise SystemExit(main())
