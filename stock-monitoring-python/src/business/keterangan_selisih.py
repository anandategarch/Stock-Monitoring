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

v3.23.60 — REKAP SELISIH IN: RETUR 42.15 + RI/IT (task §1–§4).
Prioritas diagnosis baru (user: "ABS(Selisih IN) = ABS(Qty BK)" →
Retur; "Belum Terima GIS hanya berlaku jika terdapat bukti konteks
dokumen RI."; "Dokumen IT jangan diberi Belum Terima GIS otomatis"):

P1. RETUR — ABS(Selisih IN) == ABS(Qty BK) (keduanya ≠ 0, toleransi
    _EPS = 0.0001 paritas fn_audit) → ``Retur`` — selisih dijelaskan
    barang keluar 42.15 Kirim (pemindahan/pengembalian) → status
    Clear / Terselesaikan; TIDAK dianggap saldo deviasi yang belum
    terselesaikan lagi (baris berlabel Retur = terselesaikan di
    diagnosis; angka sumber BM/IN/Selisih/BK TETAP utuh).
    Nilai nol TIDAK dianggap retur (0 = cocok → sel kosong).
P2. ``Belum input Barang Masuk`` (aturan 1 di atas — fitur existing
    v3.23.58 utuh).
P3. BM > 0 & ketiga sumber IN == 0 (kondisi penerimaan belum
    diterima) — kini BUTUH BUKTI konteks dokumen:
    a. bukti dokumen RI. pada pasangan (resto, barang) →
       ``Belum Terima Gis`` (label existing);
    b. bukti penerimaan pemindahan 42.15 Gudang Tujuan (GIS dari
       resto lain, qty ≠ 0, tanggal sama) → ``Kemungkinan GIS dari
       Resto Lain``;
    c. konteks dokumen IT. pada pasangan ATAU Qty BK ≠ 0 di baris
       (aktivitas kiriman 42.15) → ``Selisih Kiriman``;
    d. tanpa bukti apapun → ``Selisih`` (kondisi belum dapat
       dipastikan — perlu pemeriksaan manual; jangan menuduh
       "belum terima" tanpa bukti).
P4. Selisih IN ≠ 0 lainnya → ``Selisih``.
P5. tidak ada selisih → sel KOSONG.

Bukti per baris (param opsional — default None = tanpa bukti, untuk
kompatibilitas pemanggil lama; 42.15 Gudang Tujuan dibaca pipeline
sebagai audit_result['gis_terima_map']):
- ``qty_bk``: Qty BK 42.15 Kirim per baris (NaN → 0);
- ``ri_ctx`` / ``it_ctx``: bool per baris — pasangan punya ≥1
  dokumen Nomor ber-awalan "RI." / "IT." di detail IN;
- ``gis_ctx``: qty penerimaan pemindahan 42.15 (Gudang Tujuan =
  resto baris) per baris — 0/NaN = tanpa bukti.
"""
from __future__ import annotations

import pandas as pd

__all__ = [
    "KETERANGAN_BELUM_INPUT_BM",
    "KETERANGAN_BELUM_TERIMA_GIS",
    "KETERANGAN_GIS_RESTO_LAIN",
    "KETERANGAN_RETUR",
    "KETERANGAN_SELISIH",
    "KETERANGAN_SELISIH_KIRIMAN",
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
# v3.23.60 — label diagnosis Retur / IT (task §1/§3/§4)
KETERANGAN_RETUR = "Retur"
KETERANGAN_SELISIH_KIRIMAN = "Selisih Kiriman"
KETERANGAN_GIS_RESTO_LAIN = "Kemungkinan GIS dari Resto Lain"

# Toleransi numerik pencocokan ABS(Selisih IN) == ABS(Qty BK) —
# paritas _EPS fn_audit (0.0001) supaya perbandingan desimal aman
# (float 2.5 vs 2.4999999999 tidak salah dianggap cocok/beda).
_EPS = 0.0001


def _to_num(arr) -> pd.Series:
    """List-like → Series numerik koersif (None/pd.NA/teks → NaN)."""
    return pd.to_numeric(pd.Series(list(arr), dtype="object"),
                         errors="coerce")


def _ctx_flags(arr, n: int) -> list:
    """List-like bukti konteks (bool/0/1/None) → list[bool] sejajar n
    (None/kosong → semua False — tanpa bukti)."""
    if arr is None:
        return [False] * n
    flags = list(arr)
    if len(flags) < n:   # defensif — pemanggil lama bisa pendek
        flags = flags + [False] * (n - len(flags))
    return [bool(v) for v in flags[:n]]


def _ctx_qty(arr, n: int) -> list:
    """List-like qty bukti (GIS 42.15 Terima) → list[float] sejajar n
    (None/kosong → semua 0.0)."""
    if arr is None:
        return [0.0] * n
    vals = list(arr)
    if len(vals) < n:
        vals = vals + [0.0] * (n - len(vals))
    out = []
    for v in vals[:n]:
        try:
            f = float(v)
            out.append(0.0 if pd.isna(f) else f)
        except (TypeError, ValueError):
            out.append(0.0)
    return out


def build_keterangan_column(barang_masuk, kirim_ho, kirim_supplier,
                            pembelian_resto, selisih,
                            qty_bk=None, ri_ctx=None, it_ctx=None,
                            gis_ctx=None) -> list:
    """Bangun SELURUH kolom "Keterangan" (list[str]) — aturan P1–P5 di
    docstring modul; input = list-like sejajar (kolom base engine).
    Kolom "Barang Masuk" ALL-NaN → guard BM-tak-diketahui (aturan
    P2 nonaktif — parity B4/S-20); baris per-baris NaN tetap terdiagnosis
    bila kolom punya ≥1 nilai tercatat.

    v3.23.60 — param bukti opsional (default None = perilaku tanpa
    bukti): ``qty_bk`` (Qty BK 42.15 Kirim per baris, NaN → 0),
    ``ri_ctx``/``it_ctx`` (bool per baris — bukti dokumen RI./IT.
    pasangan), ``gis_ctx`` (qty penerimaan pemindahan 42.15 Gudang
    Tujuan per baris). Tanpa bukti, kondisi BM > 0 & IN == 0 TIDAK
    otomatis "Belum Terima Gis" (task §2 — jangan menuduh tanpa bukti
    konteks RI yang relevan)."""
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
    # v3.23.60 — bukti per baris: Qty BK (NaN → 0 — tanpa 42.15 =
    # tidak ada barang keluar), flag dokumen, qty GIS 42.15 Terima.
    bk = (_to_num(qty_bk).fillna(0.0).to_numpy(dtype="float64")
          if qty_bk is not None else [0.0] * n)
    ri = _ctx_flags(ri_ctx, n)
    it = _ctx_flags(it_ctx, n)
    gis = _ctx_qty(gis_ctx, n)
    out: list[str] = []
    for i in range(n):
        total_in = ho[i] + sup[i] + pb[i]
        bki = float(bk[i])
        # P1 — RETUR: ABS(Selisih IN) == ABS(Qty BK), keduanya ≠ 0
        # (nol bukan retur; toleransi _EPS utk desimal).
        if (abs(sel[i]) >= _EPS and abs(bki) >= _EPS
                and abs(abs(sel[i]) - abs(bki)) < _EPS):
            out.append(KETERANGAN_RETUR)
        elif bm_ada and bm[i] == 0.0 and total_in > 0.0:
            # P2 — fitur existing v3.23.58 (utuh)
            out.append(KETERANGAN_BELUM_INPUT_BM)
        elif bm[i] > 0.0 and total_in == 0.0:
            # P3 — kondisi penerimaan belum diterima: BUTUH BUKTI
            if ri[i]:
                out.append(KETERANGAN_BELUM_TERIMA_GIS)
            elif abs(gis[i]) >= _EPS:
                out.append(KETERANGAN_GIS_RESTO_LAIN)
            elif it[i] or abs(bki) >= _EPS:
                out.append(KETERANGAN_SELISIH_KIRIMAN)
            else:
                # tanpa bukti apapun — belum dapat dipastikan; perlu
                # pemeriksaan manual (jangan tuduh "belum terima")
                out.append(KETERANGAN_SELISIH)
        elif sel[i] != 0.0:
            # P4 — selisih lain yang tidak terjelaskan
            out.append(KETERANGAN_SELISIH)
        else:
            # P5 — cocok → sel kosong
            out.append("")
    return out
