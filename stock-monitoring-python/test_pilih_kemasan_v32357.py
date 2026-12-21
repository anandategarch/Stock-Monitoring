"""
test_pilih_kemasan_v32357.py — Regression gate revisi "PEMILIHAN RASIO
SATUAN" (v3.23.57): kemasan dipilih PER BARIS berdasarkan kuantitas
aktual — bukan sekali memilih rasio terbesar untuk seluruh barang.

Permintaan user (revisi satuan_besar.py, target `_pilih_kemasan()` +
`build_satuan_besar_columns()`):
  1. Urutkan rasio kemasan valid dari TERBESAR ke TERKECIL.
  2. Pilih kemasan TERBESAR yang rasionya masih dapat dipenuhi MINIMAL
     1 KALI oleh nilai absolut kuantitas baris.
  3. Jika tidak cukup → coba rasio kemasan berikutnya yang lebih kecil.
  4. Jika TIDAK ADA kemasan yang dapat dipenuhi → tampilkan kuantitas
     dalam satuan terkecil.
  5. Rasio KONFLIK / tidak valid / nol / negatif / non-finite WAJIB
     dilewati.
  6. Kuantitas NEGATIF memakai nilai absolut untuk pemilihan, tanda
     minus tetap dipertahankan pada hasil.
  7. Sisa kuantitas tetap ditampilkan dalam satuan terkecil.
  8. Kolom "Rasio Satuan" WAJIB menampilkan rasio kemasan yang
     BENAR-BENAR DIPILIH per baris; tak ada kemasan yang memenuhi → '-'.

Contoh user (KARTON = 1.000 PCS · PACK = 100 PCS · PCS = 1):
  1.250 PCS → 1 KARTON 250 PCS · 550 → 5 PACK 50 PCS · 75 → 75 PCS ·
  -550 → -5 PACK 50 PCS.

Kontrak yang dikunci:

  §A UNIT _pilih_kemasan — daftar kemasan valid TERURUT rasio desc:
      multi-tingkat terurut · pasangan konflik dibuang · rasio ≤ 1 /
      nol / negatif / NaN / inf / None dibuang · peta kosong/None → []
      · barang lain tak tercampur · urutan stabil rasio sama.
  §B UNIT uraikan_ke_satuan_besar — pemilihan per-baris: SEMUA contoh
      user · tepat kelipatan · batas bawah kemasan (≥ rasio → kemasan;
      < rasio terkecil → satuan dasar) · negatif (abs utk pemilihan,
      tanda di hasil) · nol/NaN · residu floating-point (kualifikasi
      == dekomposisi — a dalam pita toleransi rasio TETAP kemasan,
      bukan jatuh ke kemasan lebih kecil) · konflik kemasan terbesar
      → kemasan valid berikutnya · konflik total → nilai asli.
  §C KOLOM build_satuan_besar_columns — dua kolom per baris: besar +
      rasio TERPILIH mengikuti kuantitas baris ('-' bila tak ada) ·
      cache (barang, satuan) TIDAK membekukan pilihan (barang sama
      kemasan beda antar baris) · wrapper lama identik · data kosong ·
      NaN/nol → '-' · satuan ≠ dasar fallback jujur · presisi rasio
      pecahan penuh (500000.004) tetap · guard konflik terintegrasi ·
      export string IDENTIK base.
  §D INTEGRASI ENGINE _compute_base — nilai dua kolom per baris +
      REGRESI kolom numerik lama TIDAK berubah + analisa sejajar +
      export IDENTIK.
  §E RENDER Qt offscreen (RINGAN) — jalur worker penuh: sel tabel
      "Rasio Satuan" BERBEDA per baris sesuai kuantitas (bukti UI
      menampilkan pemilihan per-baris, bukan konstan per-barang).

Pemakaian:
    QT_QPA_PLATFORM=offscreen python test_pilih_kemasan_v32357.py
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


# Fixture konversi — struktur PERSIS build_konversi_map
# (konversi_satuan.py) + set "konflik" (v3.23.43).
# KMAP_USER = contoh user: KARTON 1.000 · PACK 100 · dasar PCS.
KMAP_USER = {
    "rasio": {
        ("TEH BOTOL", "KARTON"): 1000.0,
        ("TEH BOTOL", "PACK"): 100.0,
        ("TEH BOTOL", "PCS"): 1.0,     # rasio 1 = dasar — BUKAN kemasan
    },
    "terkecil": {"TEH BOTOL": "PCS"},
    "konflik": set(),
    "n_rasio": 3, "n_barang": 1, "n_conflict": 0,
}
# KARTON konflik (rasio beda antar baris sumber) → dibuang; PACK valid.
KMAP_USER_KONFLIK = {
    "rasio": {
        ("TEH BOTOL", "KARTON"): 1000.0,   # first-win (lookup lama)
        ("TEH BOTOL", "PACK"): 100.0,
    },
    "terkecil": {"TEH BOTOL": "PCS"},
    "konflik": {("TEH BOTOL", "KARTON")},
    "n_rasio": 2, "n_barang": 1, "n_conflict": 1,
}
# SEMUA kemasan > 1 konflik → tak ada kemasan valid.
KMAP_USER_KONFLIK_TOTAL = {
    "rasio": {
        ("TEH BOTOL", "KARTON"): 1000.0,
        ("TEH BOTOL", "PACK"): 100.0,
    },
    "terkecil": {"TEH BOTOL": "PCS"},
    "konflik": {("TEH BOTOL", "KARTON"), ("TEH BOTOL", "PACK")},
    "n_rasio": 2, "n_barang": 1, "n_conflict": 2,
}
# Rasio kotor: nol/negatif/NaN/inf/None/teks — semua wajib dilewati;
# hanya KARTON 1000 valid.
KMAP_USER_KOTOR = {
    "rasio": {
        ("TEH BOTOL", "KARTON"): 1000.0,
        ("TEH BOTOL", "NOL"): 0.0,
        ("TEH BOTOL", "NEG"): -100.0,
        ("TEH BOTOL", "NAN"): float("nan"),
        ("TEH BOTOL", "INF"): float("inf"),
        ("TEH BOTOL", "NONE"): None,
        ("TEH BOTOL", "TEKS"): "aneh",
    },
    "terkecil": {"TEH BOTOL": "PCS"},
    "konflik": set(),
    "n_rasio": 7, "n_barang": 1, "n_conflict": 0,
}
# Rasio pecahan presisi v3.23.44 (sampel real 32.24) + LUSIN kecil.
KMAP_FRAC = {
    "rasio": {
        ("BERAS PREMIUM", "KARUNG"): 500000.004,
        ("BERAS PREMIUM", "LUSIN"): 12.0,
    },
    "terkecil": {"BERAS PREMIUM": "GR"},
    "konflik": set(),
    "n_rasio": 2, "n_barang": 1, "n_conflict": 0,
}


# ============================================================
# §A UNIT — _pilih_kemasan: daftar kemasan TERURUT desc
# ============================================================
def sec_a_pilih() -> None:
    section("A. UNIT _pilih_kemasan — daftar kemasan valid terurut desc")
    from src.business.satuan_besar import _pilih_kemasan

    packs = _pilih_kemasan(KMAP_USER, "TEH BOTOL")
    check("A1 multi-tingkat TERURUT terbesar→terkecil; rasio 1 (dasar) "
          "BUKAN kemasan",
          packs == [("KARTON", 1000.0), ("PACK", 100.0)],
          f"got {packs}")
    check("A2 pasangan KONFLIK dibuang — hanya PACK tersisa",
          _pilih_kemasan(KMAP_USER_KONFLIK, "TEH BOTOL")
          == [("PACK", 100.0)],
          str(_pilih_kemasan(KMAP_USER_KONFLIK, "TEH BOTOL")))
    check("A3 SEMUA kemasan konflik → [] (tak ada kemasan valid)",
          _pilih_kemasan(KMAP_USER_KONFLIK_TOTAL, "TEH BOTOL") == [])
    check("A4 rasio nol/negatif/NaN/inf/None/teks DILEWATI — hanya "
          "KARTON valid",
          _pilih_kemasan(KMAP_USER_KOTOR, "TEH BOTOL")
          == [("KARTON", 1000.0)],
          str(_pilih_kemasan(KMAP_USER_KOTOR, "TEH BOTOL")))
    check("A5 peta None/kosong/rasio kosong → []",
          _pilih_kemasan(None, "TEH BOTOL") == []
          and _pilih_kemasan({}, "TEH BOTOL") == []
          and _pilih_kemasan({"rasio": {}, "terkecil": {}},
                             "TEH BOTOL") == [])
    check("A6 barang tak ada di peta → [] (rasio barang lain tak "
          "bocor)",
          _pilih_kemasan(KMAP_USER, "KOPI ABC") == []
          and _pilih_kemasan(KMAP_USER, "") == [])
    # urutan stabil: dua kemasan rasio SAMA → urutan sisipan peta
    km_tie = {"rasio": {("TEH BOTOL", "DUS"): 24.0,
                        ("TEH BOTOL", "RENTENG"): 24.0,
                        ("TEH BOTOL", "PCS"): 1.0},
              "terkecil": {"TEH BOTOL": "PCS"}, "konflik": set()}
    check("A7 rasio SAMA (DUS/RENTENG 24) → keduanya masuk, urutan "
          "stabil",
          _pilih_kemasan(km_tie, "TEH BOTOL")
          == [("DUS", 24.0), ("RENTENG", 24.0)],
          str(_pilih_kemasan(km_tie, "TEH BOTOL")))


# ============================================================
# §B UNIT — uraikan_ke_satuan_besar: pemilihan per-baris
# ============================================================
def sec_b_uraikan() -> None:
    section("B. UNIT uraikan_ke_satuan_besar — kemasan per kuantitas")
    from src.business.satuan_besar import uraikan_ke_satuan_besar

    g = ("TEH BOTOL", "PCS", KMAP_USER)

    # — SEMUA contoh user (task §Contoh) ————————————————
    check("B1 contoh user: 1.250 PCS → '1 KARTON 250 PCS'",
          uraikan_ke_satuan_besar(1250.0, *g) == "1 KARTON 250 PCS",
          uraikan_ke_satuan_besar(1250.0, *g))
    check("B2 contoh user: 550 PCS → '5 PACK 50 PCS' (KARTON tak "
          "cukup → kemasan berikutnya)",
          uraikan_ke_satuan_besar(550.0, *g) == "5 PACK 50 PCS",
          uraikan_ke_satuan_besar(550.0, *g))
    check("B3 contoh user: 75 PCS → '75 PCS' (tak ada kemasan "
          "terpenuhi → satuan terkecil)",
          uraikan_ke_satuan_besar(75.0, *g) == "75 PCS",
          uraikan_ke_satuan_besar(75.0, *g))
    check("B4 contoh user: -550 PCS → '-5 PACK 50 PCS' (ABS utk "
          "pemilihan, tanda dipertahankan)",
          uraikan_ke_satuan_besar(-550.0, *g) == "-5 PACK 50 PCS",
          uraikan_ke_satuan_besar(-550.0, *g))

    # — kelipatan tepat & batas tingkat ————————————————
    check("B5 tepat kelipatan terbesar: 2.000 → '2 KARTON'",
          uraikan_ke_satuan_besar(2000.0, *g) == "2 KARTON")
    check("B6 tepat 1 kemasan kecil: 100 → '1 PACK'",
          uraikan_ke_satuan_besar(100.0, *g) == "1 PACK")
    check("B7 tepat kelipatan kecil: 900 → '9 PACK'",
          uraikan_ke_satuan_besar(900.0, *g) == "9 PACK")
    check("B8 di bawah rasio terkecil (99 < PACK) → '99 PCS'",
          uraikan_ke_satuan_besar(99.0, *g) == "99 PCS",
          uraikan_ke_satuan_besar(99.0, *g))
    check("B9 negatif di bawah rasio terkecil: -99 → '-99 PCS'",
          uraikan_ke_satuan_besar(-99.0, *g) == "-99 PCS")
    check("B10 nol → '0 PCS'",
          uraikan_ke_satuan_besar(0.0, *g) == "0 PCS")
    check("B11 NaN/None → '-'",
          uraikan_ke_satuan_besar(float("nan"), *g) == "-"
          and uraikan_ke_satuan_besar(None, *g) == "-")
    check("B12 negatif kemasan terbesar: -1.250 → "
          "'-1 KARTON 250 PCS'",
          uraikan_ke_satuan_besar(-1250.0, *g) == "-1 KARTON 250 PCS",
          uraikan_ke_satuan_besar(-1250.0, *g))

    # — residu floating-point: kualifikasi == dekomposisi —————
    # a = 1000 − 5e-7 berada DALAM pita toleransi rasio KARTON
    # (tol = ε·1000 = 1e-6): dekomposisi menaikkan jadi 1 KARTON
    # penuh — pemilihan per-baris WAJIB memilih KARTON juga (bukan
    # jatuh ke PACK 9×: bukti kualifikasi memakai INTI yang sama).
    check("B13 residu float 999,9999995 (pita toleransi KARTON) → "
          "'1 KARTON' — BUKAN '9 PACK ...' (kualifikasi konsisten)",
          uraikan_ke_satuan_besar(999.9999995, *g) == "1 KARTON",
          uraikan_ke_satuan_besar(999.9999995, *g))
    check("B14 residu float 1000,0000000001 → '1 KARTON' (sisa ~0)",
          uraikan_ke_satuan_besar(1000.0000000001, *g) == "1 KARTON",
          uraikan_ke_satuan_besar(1000.0000000001, *g))
    # di LUAR pita toleransi (1000 − 0.5): KARTON sah tak terpenuhi
    # → PACK yang dipakai (perilaku per-baris berlaku jujur); sisa
    # 99,5 tampil 1 desimal (paritas _fmt_num engine — sisa adalah
    # hasil hitung, bukan rasio sumber)
    check("B15 999,5 di luar toleransi KARTON → '9 PACK 99,5 PCS' "
          "(sisa 1-desimal paritas engine)",
          uraikan_ke_satuan_besar(999.5, *g) == "9 PACK 99,5 PCS",
          uraikan_ke_satuan_besar(999.5, *g))

    # — guard konflik terintegrasi dgn pemilihan per-baris —————
    check("B16 KARTON konflik dibuang: 1.250 → '12 PACK 50 PCS' "
          "(kemasan valid berikutnya)",
          uraikan_ke_satuan_besar(1250.0, "TEH BOTOL", "PCS",
                                  KMAP_USER_KONFLIK)
          == "12 PACK 50 PCS",
          uraikan_ke_satuan_besar(1250.0, "TEH BOTOL", "PCS",
                                  KMAP_USER_KONFLIK))
    check("B17 SEMUA kemasan konflik → nilai asli + satuan "
          "('1.250 PCS' — jangan menebak)",
          uraikan_ke_satuan_besar(1250.0, "TEH BOTOL", "PCS",
                                  KMAP_USER_KONFLIK_TOTAL)
          == "1.250 PCS")
    check("B18 rasio kotor (nol/neg/NaN/inf/None/teks) tak mengganggu: "
          "550 → '550 PCS' (hanya KARTON valid; 550 < 1000)",
          uraikan_ke_satuan_besar(550.0, "TEH BOTOL", "PCS",
                                  KMAP_USER_KOTOR) == "550 PCS",
          uraikan_ke_satuan_besar(550.0, "TEH BOTOL", "PCS",
                                  KMAP_USER_KOTOR))
    # rasio pecahan presisi: kemasan dipilih utk kuantitas kecil
    check("B19 presisi v3.23.44 tetap: 500000,004 → '1 KARUNG'; "
          "25 (< KARUNG) → '2 LUSIN 1 GR' (kemasan berikutnya)",
          uraikan_ke_satuan_besar(500000.004, "BERAS PREMIUM", "GR",
                                  KMAP_FRAC) == "1 KARUNG"
          and uraikan_ke_satuan_besar(25.0, "BERAS PREMIUM", "GR",
                                      KMAP_FRAC) == "2 LUSIN 1 GR",
          f"{uraikan_ke_satuan_besar(500000.004, 'BERAS PREMIUM', 'GR', KMAP_FRAC)!r} / "
          f"{uraikan_ke_satuan_besar(25.0, 'BERAS PREMIUM', 'GR', KMAP_FRAC)!r}")
    # audit satuan lama tetap: satuan baris ≠ dasar → fallback jujur
    check("B20 satuan baris ≠ dasar ('GR' vs dasar 'PCS') → nilai "
          "asli (kontrak audit satuan v3.23.42 tak berubah)",
          uraikan_ke_satuan_besar(1250.0, "TEH BOTOL", "GR", KMAP_USER)
          == "1.250 GR")


# ============================================================
# §C KOLOM — build_satuan_besar_columns per baris
# ============================================================
def sec_c_kolom() -> None:
    section("C. KOLOM build_satuan_besar_columns — per baris + cache")
    from src.business.satuan_besar import (
        KOLOM_RASIO_SATUAN,
        KOLOM_SATUAN_BESAR,
        build_satuan_besar_column,
        build_satuan_besar_columns,
    )

    check("C0 nama kolom tak berubah",
          KOLOM_SATUAN_BESAR == "Selisih IN (Satuan Besar)"
          and KOLOM_RASIO_SATUAN == "Rasio Satuan")

    # — contoh user end-to-end DUA KOLOM —————————————————
    sel = [1250.0, 550.0, 75.0, -550.0]
    brg = ["TEH BOTOL"] * 4
    sat = ["PCS"] * 4
    besar, rasio = build_satuan_besar_columns(sel, brg, sat, KMAP_USER)
    check("C1 kolom besar = contoh user persis",
          besar == ["1 KARTON 250 PCS", "5 PACK 50 PCS", "75 PCS",
                    "-5 PACK 50 PCS"], f"got {besar}")
    check("C2 kolom RASIO = kemasan TERPILIH per baris (KARTON/PACK/"
          "'-'/PACK — task §8)",
          rasio == ["1 KARTON = 1.000 PCS", "1 PACK = 100 PCS", "-",
                    "1 PACK = 100 PCS"], f"got {rasio}")

    # — cache (barang, satuan) TIDAK membekukan pilihan ———————
    # barang sama, baris berulang dgn kuantitas BERBEDA: kemasan
    # terpilih per baris tetap benar (validasi di-cache, pilihan tak)
    sel_mix = [1250.0, 550.0, 75.0, 1250.0, 550.0]
    b2, r2 = build_satuan_besar_columns(
        sel_mix, ["TEH BOTOL"] * 5, ["PCS"] * 5, KMAP_USER)
    check("C3 baris berulang (pasangan sama, kuantitas beda) → "
          "kemasan per baris TETAP benar (cache tak membekukan)",
          b2 == ["1 KARTON 250 PCS", "5 PACK 50 PCS", "75 PCS",
                 "1 KARTON 250 PCS", "5 PACK 50 PCS"]
          and r2 == ["1 KARTON = 1.000 PCS", "1 PACK = 100 PCS", "-",
                     "1 KARTON = 1.000 PCS", "1 PACK = 100 PCS"],
          f"got {b2}, {r2}")

    # — nol/NaN/fallback → '-' pada kolom rasio ————————————
    b3, r3 = build_satuan_besar_columns(
        [0.0, float("nan"), None], ["TEH BOTOL"] * 3, ["PCS"] * 3,
        KMAP_USER)
    check("C4 nol → '0 PCS' + rasio '-'; NaN/None → '-' + '-'",
          b3 == ["0 PCS", "-", "-"] and r3 == ["-", "-", "-"],
          f"got {b3}, {r3}")
    b4, r4 = build_satuan_besar_columns(
        [1250.0, 550.0], ["TEH BOTOL"] * 2, ["GR"] * 2, KMAP_USER)
    check("C5 satuan baris ≠ dasar → fallback nilai asli + rasio '-' "
          "(kontrak lama)",
          b4 == ["1.250 GR", "550 GR"] and r4 == ["-", "-"],
          f"got {b4}, {r4}")

    # — guard konflik + kotor pada jalur kolom —————————————
    b5, r5 = build_satuan_besar_columns(
        [1250.0, 50.0], ["TEH BOTOL"] * 2, ["PCS"] * 2,
        KMAP_USER_KONFLIK)
    check("C6 KARTON konflik → 1.250 '12 PACK 50 PCS' + rasio "
          "'1 PACK = 100 PCS'; 50 → '50 PCS' + '-'",
          b5 == ["12 PACK 50 PCS", "50 PCS"]
          and r5 == ["1 PACK = 100 PCS", "-"],
          f"got {b5}, {r5}")
    b6, r6 = build_satuan_besar_columns(
        [1250.0], ["TEH BOTOL"], ["PCS"], KMAP_USER_KONFLIK_TOTAL)
    check("C7 semua kemasan konflik → fallback '1.250 PCS' + '-'",
          b6 == ["1.250 PCS"] and r6 == ["-"], f"got {b6}, {r6}")

    # — presisi rasio pecahan utk baris KARUNG tetap ——————————
    _, r7 = build_satuan_besar_columns(
        [500000.004], ["BERAS PREMIUM"], ["GR"], KMAP_FRAC)
    check("C8 presisi penuh v3.23.44 tetap utk kemasan terpilih: "
          "'1 KARUNG = 500.000,004 GR'",
          r7 == ["1 KARUNG = 500.000,004 GR"], f"got {r7}")

    # — wrapper lama + data kosong ——————————————————
    check("C9 wrapper build_satuan_besar_column IDENTIK kolom besar",
          build_satuan_besar_column(sel, brg, sat, KMAP_USER) == besar)
    check("C10 data kosong → dua list kosong",
          build_satuan_besar_columns([], [], [], KMAP_USER) == ([], []))
    check("C11 peta None → fallback polos + '-'",
          build_satuan_besar_columns(
              [550.0], ["TEH BOTOL"], ["PCS"], None)
          == (["550 PCS"], ["-"]))


# ============================================================
# §D INTEGRASI ENGINE — _compute_base + analisa + export
# ============================================================
def _eng() -> "object":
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


def sec_d_engine() -> None:
    section("D. INTEGRASI engine _compute_base + analisa + export")
    from src.business.export_sheets import build_selisih_export_df
    from src.business.in_selisih_engine import COLUMNS
    from src.business.satuan_besar import (
        KOLOM_RASIO_SATUAN,
        KOLOM_SATUAN_BESAR,
    )

    e = _eng()
    data = pd.DataFrame({
        "Nama Barang": ["TEH BOTOL"],
        "NAMA RESTO": ["MLGPAR"],
        "SATUAN": ["PCS"],
        "KATEGORI": ["DEVIASI"],
    })
    adf = pd.DataFrame({
        "Resto": ["MLGPAR"] * 4,
        "Tanggal": [5, 5, 5, 5],
        "Nama Item": ["TEH BOTOL"] * 4,
        "Hasil SO": [100.0] * 4,
        "Qty BM Rekap": [1250.0, 550.0, 75.0, 550.0],
        "Qty SO Kemarin": [90.0] * 4,
        "Qty COM": [0.0] * 4,
        "Penerimaan Sistem": [0.0] * 4,
        "Selisih Harian": [1250.0, 550.0, 75.0, -550.0],
        "Saldo Kumulatif": [0.0] * 4,
        "Qty Delta SO": [0.0] * 4,
        "Qty BK": [0.0] * 4,
        "Status Analisis Audit": ["DEVIASI MURNI"] * 4,
        "Detail & Catatan Audit": ["-"] * 4,
        "Kode IT/RI": [""] * 4,
    })
    e.data = data
    e.audit_df = adf
    e.audit_result = {"df": adf, "konversi_map": KMAP_USER}
    e._ensure_maps(data)
    base = e._compute_base(data, adf, None)
    exp_besar = ["1 KARTON 250 PCS", "5 PACK 50 PCS", "75 PCS",
                 "-5 PACK 50 PCS"]
    exp_rasio = ["1 KARTON = 1.000 PCS", "1 PACK = 100 PCS", "-",
                 "1 PACK = 100 PCS"]
    check("D1 _compute_base: kolom besar PER BARIS sesuai contoh user",
          list(base[KOLOM_SATUAN_BESAR]) == exp_besar,
          f"got {list(base[KOLOM_SATUAN_BESAR])}")
    check("D2 _compute_base: kolom Rasio Satuan = kemasan TERPILIH "
          "per baris",
          list(base[KOLOM_RASIO_SATUAN]) == exp_rasio,
          f"got {list(base[KOLOM_RASIO_SATUAN])}")
    check("D3 REGRESI: kolom numerik lama TAK berubah (Selisih IN "
          "tetap angka asli)",
          list(base["Selisih IN"]) == [1250.0, 550.0, 75.0, -550.0]
          and str(base["Selisih IN"].dtype).startswith(
              ("float", "Float"))
          and list(base["Barang Masuk"]) == [1250.0, 550.0, 75.0, 550.0]
          and list(base["Hasil SO"]) == [100.0] * 4)

    # analisa sejajar (kontrak 5-tuple utuh — Tk legacy)
    e._cached_base = base
    an = e._compute_analisa_rows(base)
    check("D4 analisa: rows_besar/rows_rasio SEJAJAR rows; kontrak "
          "rows 5-tuple utuh",
          len(an["rows_besar"]) == len(an["rows_rasio"])
          == len(an["rows"])
          and all(len(r) == 5 for r in an["rows"]),
          f"{len(an['rows'])}/{len(an['rows_besar'])}/"
          f"{len(an['rows_rasio'])}")

    # export: string IDENTIK base (UI == Analisa == Excel)
    ex = build_selisih_export_df(base, 1, 31)
    check("D5 export: dua kolom string IDENTIK base (satu sumber "
          "kebenaran)",
          list(ex["Selisih IN (Satuan Besar)"])
          == list(base[KOLOM_SATUAN_BESAR])
          and list(ex["Rasio Satuan"]) == list(base[KOLOM_RASIO_SATUAN])
          and list(ex["Selisih"]) == [1250.0, 550.0, 75.0, -550.0],
          f"got {list(ex['Rasio Satuan'])}")

    # payload filter ⧩ pada nilai terformat per-baris tetap jalan
    st = {"col_sel": {KOLOM_RASIO_SATUAN: ["1 PACK = 100 PCS"]},
          "tgl_start": 1, "tgl_end": 31, "only_selisih": False}
    payload = e._prepare_rows(st)
    idx_r = [c[0] for c in COLUMNS].index(KOLOM_RASIO_SATUAN)
    check("D6 filter ⧩ 'Rasio Satuan' per nilai baris: '1 PACK = 100 "
          "PCS' → hanya 2 baris",
          len(payload["items"]) == 2
          and all(it[2]["values"][idx_r] == "1 PACK = 100 PCS"
                  for it in payload["items"]),
          f"n={len(payload['items'])}")


# ============================================================
# §E RENDER Qt offscreen — sel rasio per baris di tabel nyata
# ============================================================
def sec_e_render() -> None:
    section("E. RENDER Qt offscreen — sel Rasio Satuan per baris")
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

    adf = pd.DataFrame({
        "Resto": ["MLGPAR"] * 4,
        "Tanggal": [5, 5, 5, 8],
        "Nama Item": ["TEH BOTOL"] * 4,
        "Hasil SO": [100.0] * 4,
        "Qty BM Rekap": [1250.0, 550.0, 75.0, 550.0],
        "Qty SO Kemarin": [90.0] * 4,
        "Qty COM": [0.0] * 4,
        "Penerimaan Sistem": [0.0] * 4,
        "Selisih Harian": [1250.0, 550.0, 75.0, -550.0],
        "Saldo Kumulatif": [0.0] * 4,
        "Qty Delta SO": [0.0] * 4,
        "Qty BK": [0.0] * 4,
        "Status Analisis Audit": ["DEVIASI MURNI"] * 4,
        "Detail & Catatan Audit": ["-"] * 4,
        "Kode IT/RI": [""] * 4,
    })
    data2 = pd.DataFrame({
        "Nama Barang": ["TEH BOTOL"],
        "NAMA RESTO": ["MLGPAR"],
        "SATUAN": ["PCS"],
        "KATEGORI": ["DEVIASI"],
    })
    view = InSelisihViewQt(_Ctx())
    view.resize(1920, 900)
    view.show()
    view.load_data(data2, None, {"df": adf, "konversi_map": KMAP_USER})
    spin(50)
    ok = wait_until(lambda: view._table.model().rowCount() > 0,
                    timeout=15.0)
    cols_t = [view._table.model().column_name(i)
              for i in range(view._table.model().columnCount())]
    check("E1 tabel Qt memuat kedua kolom (jalur worker penuh)",
          ok and KOLOM_SATUAN_BESAR in cols_t
          and KOLOM_RASIO_SATUAN in cols_t
          and cols_t.index(KOLOM_RASIO_SATUAN)
          == cols_t.index(KOLOM_SATUAN_BESAR) + 1,
          str(cols_t))
    model = view._table.model()
    idx_r = (cols_t.index(KOLOM_RASIO_SATUAN)
             if KOLOM_RASIO_SATUAN in cols_t else -1)
    r_vals = [model.text_at(r, idx_r) for r in range(model.rowCount())] \
        if idx_r >= 0 else []
    idx_b = (cols_t.index(KOLOM_SATUAN_BESAR)
             if KOLOM_SATUAN_BESAR in cols_t else -1)
    b_vals = [model.text_at(r, idx_b) for r in range(model.rowCount())] \
        if idx_b >= 0 else []
    # urutan render mengikuti sort default 'Selisih IN' desc:
    # -550/1250/550/75 → rasio PACK/PACK... pastikan SET nilai
    # per-baris benar (bukan konstan satu kemasan)
    check("E2 sel Rasio Satuan PER BARIS sesuai kuantitas (kemasan "
          "campuran KARTON/PACK/'-' — bukan konstan)",
          ok and set(r_vals) == {"1 KARTON = 1.000 PCS",
                                 "1 PACK = 100 PCS", "-"}
          and len(r_vals) == 4, str(r_vals))
    check("E3 sel Satuan Besar per baris (contoh user utuh)",
          ok and set(b_vals) == {"1 KARTON 250 PCS", "5 PACK 50 PCS",
                                 "75 PCS", "-5 PACK 50 PCS"},
          str(b_vals))
    view.hide()
    view.deleteLater()
    spin(30)


def main() -> int:
    t0 = time.time()
    print("=" * 64)
    print("  TEST PEMILIHAN KEMASAN v3.23.57 — rasio satuan per-baris")
    print("=" * 64)
    for fn in (sec_a_pilih, sec_b_uraikan, sec_c_kolom,
               sec_d_engine, sec_e_render):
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
    print("  SEMUA TES PEMILIHAN KEMASAN (v3.23.57) LULUS ✓")
    print("=" * 64)
    return 0


if __name__ == "__main__":
    sys.exit(main())
