"""keterangan_selisih.py — kolom presentasi "Keterangan" (v3.23.58).

Diagnosis per baris tab 📤 Rekap Selisih IN + export "Selisih IN per
Resto" (user: "jika Sheet Barang Masuk 0 tapi Kiriman HO / Kiriman
Supplier / Pembelian by Resto lebih dari 0 maka kasih keterangan
'Belum input Barang Masuk'. Sebaliknya 'Belum Terima Gis'. Selain itu
jika selisih kuantiti maka 'Selisih'. tambah kolom baru di sebelah
kanan kolom Rasio Satuan ... semua kolom format pemisah ribuan"):

1. BM == 0 & (Kiriman HO + Kiriman Supplier + Pembelian by Resto) > 0
   → ``Belum input Barang Masuk`` — penerimaan sudah masuk sistem
   (42.05 / 32.24 / 99.01) tapi rekap BM resto masih 0/kosong
   (input rekap belum diisi);
2. BM > 0 & ketiga sumber IN == 0 → ``Belum Terima Gis`` — rekap
   resto mencatat BM tapi penerimaan sistem belum diterima;
3. selain itu, Selisih IN ≠ 0 → ``Selisih`` (kuantitas tidak cocok);
4. cocok (Selisih IN == 0) → sel KOSONG.

Sumber nilai = kolom base engine: "Barang Masuk" (BM rekap) · "42.05"
(Kiriman HO) · "32.24" (Kiriman Supplier) · "99.01" (Pembelian by
Resto) · "Selisih IN" (kolom numerik ASLI BM − IN — angka TIDAK
dihitung ulang; kolom numerik/saldo/audit tidak tersentuh).

Guard "BM TIDAK DIKETAHUI" (parity FIX S-20 v3.14.1 / catatan audit
B4): kolom "Barang Masuk" ALL-NaN (sumber rekap BM tidak ada/tak
terbaca) → BM bukan 0 — aturan 1 TIDAK aktif (jangan menuduh "belum
input" tanpa data — false positive); baris jatuh ke aturan 3
("Selisih" bila selisih ≠ 0) atau sel kosong. Baris per-baris NaN
TETAP didiagnosis aturan 1 bila kolom punya ≥1 nilai tercatat (rekap
BM ada untuk baris lain — baris ini memang belum diisi) — persis
semantik B4.

NaN komponen IN / Selisih dibaca 0 (parity export fillna(0) — sel
kosong Excel ditulis 0). Keterangan = TEKS murni (bukan kolom numerik
— filter ⧩/sort bekerja atas string). Posisi: TEPAT KANAN "Rasio
Satuan" (UI COLUMNS · SELISIH_EXPORT_COLUMNS · _ANALISA_COLS Qt).
"""
from __future__ import annotations

import pandas as pd

__all__ = [
    "KETERANGAN_BELUM_INPUT_BM",
    "KETERANGAN_BELUM_TERIMA_GIS",
    "KETERANGAN_SELISIH",
    "KOLOM_KETERANGAN",
    "build_keterangan_column",
]

# Nama kolom tunggal — UI (COLUMNS engine) dan export
# (SELISIH_EXPORT_COLUMNS) memakai konstanta INI supaya judul kolom UI
# dan header Excel SELALU identik (pola KOLOM_SATUAN_BESAR v3.23.42).
KOLOM_KETERANGAN = "Keterangan"
KETERANGAN_BELUM_INPUT_BM = "Belum input Barang Masuk"
KETERANGAN_BELUM_TERIMA_GIS = "Belum Terima Gis"
KETERANGAN_SELISIH = "Selisih"


def _to_num(arr) -> pd.Series:
    """List-like → Series numerik koersif (None/pd.NA/teks → NaN)."""
    return pd.to_numeric(pd.Series(list(arr), dtype="object"),
                         errors="coerce")


def build_keterangan_column(barang_masuk, kirim_ho, kirim_supplier,
                            pembelian_resto, selisih) -> list:
    """Bangun SELURUH kolom "Keterangan" (list[str]) — aturan 1-4 di
    docstring modul; input = list-like sejajar (kolom base engine).
    Kolom "Barang Masuk" ALL-NaN → guard BM-tak-diketahui (aturan 1
    nonaktif — parity B4/S-20); baris per-baris NaN tetap terdiagnosis
    bila kolom punya ≥1 nilai tercatat."""
    selisih = list(selisih)
    n = len(selisih)
    if n == 0:
        return []
    bm_raw = _to_num(barang_masuk)
    # guard: kolom BM punya ≥1 nilai tercatat? (ALL-NaN = sumber rekap
    # BM tidak ada — BM TIDAK DIKETAHUI, bukan 0 — parity FIX S-20)
    bm_ada = bool(bm_raw.notna().any())
    # NaN → 0 (parity export fillna(0): sel kosong dibaca nihil)
    bm = bm_raw.fillna(0.0).to_numpy(dtype="float64")
    ho = _to_num(kirim_ho).fillna(0.0).to_numpy(dtype="float64")
    sup = _to_num(kirim_supplier).fillna(0.0).to_numpy(dtype="float64")
    pb = _to_num(pembelian_resto).fillna(0.0).to_numpy(dtype="float64")
    sel = _to_num(selisih).fillna(0.0).to_numpy(dtype="float64")
    out: list[str] = []
    for i in range(n):
        total_in = ho[i] + sup[i] + pb[i]
        if bm_ada and bm[i] == 0.0 and total_in > 0.0:
            out.append(KETERANGAN_BELUM_INPUT_BM)
        elif bm[i] > 0.0 and total_in == 0.0:
            out.append(KETERANGAN_BELUM_TERIMA_GIS)
        elif sel[i] != 0.0:
            out.append(KETERANGAN_SELISIH)
        else:
            out.append("")
    return out
