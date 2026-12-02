"""details_helpers.py — module KOMPUTASI murni (v3.23.0 — DECOUPLING P1).

Ekstraksi VERBATIM dari module (src/ui/details_popup.py) —
formula TIDAK ditulis ulang: potongan source dipindah apa adanya.
pemanggil lama (src.ui.*) memakai re-export shim — satu sumber kebenaran.
"""
from __future__ import annotations

import pandas as pd

# ==================== helper module-level (verbatim) ====================

# Column definitions: (column_id, width, anchor)
# v3.11 — kolom KATEGORI & SOURCE KIRIMAN DIHAPUS, diganti KETERANGAN
# v3.19.2 — kolom tampilan "KETERANGAN PO" DIHAPUS (user: "pop up di
# tab pivot kolom keterangan PO hapus aja ... hapus juga dead code nya")
# — bersama peta pengisinya & param in_detail/rincian_po_df.
# Filter KATEGORI pivot (kategori_match_mask) TETAP berfungsi — ia
# memfilter kolom DATA df['KATEGORI'], bukan kolom tampilan popup.
COLUMNS = [
    ("Nama Barang", 140, "w"),
    ("NAMA RESTO", 80, "w"),
    ("Tanggal", 60, "e"),
    ("JENIS", 100, "w"),
    ("NILAI", 90, "e"),
    ("Nomor", 130, "w"),
    ("Nomor PO", 130, "w"),
    ("#Tgl/Jam Pembuatan IT", 140, "w"),
]

# v3.13.2 — KOLOM "BARANG MASUK" jalur PIVOT (user: "cek bagian tab pivot
# waktu pop up bisa gak tampilan juga kolom barang masuk?"). Definisi kolom
# + peta nilai {(barang, resto, tgl) → Σ NILAI JENIS '5.BARANG MASUK'}
# (qty SO harian yang diinput resto di rekap — sumber kolom pivot
# "5.BARANG MASUK" & pengurang formula "7.Selisih IN" = BM − IN).
# Diletakkan tepat di KANAN NILAI supaya nilai baris (mis. 4.IN) bisa
# dibanding langsung dgn BM pasangan × tanggal yang sama.
_BM_COL = ("BARANG MASUK", 85, "e")

def _columns_with_bm() -> list:
    """v3.13.2 — COLUMNS + kolom BARANG MASUK disisip setelah NILAI
    (posisi visual: nilai baris vs qty rekap resto bersebelahan)."""
    out: list = []
    for c in COLUMNS:
        out.append(c)
        if c[0] == "NILAI":
            out.append(_BM_COL)
    return out

# Cache peta BM per identitas frame (pola po_keterangan._CACHE) —
# double-click berulang di popup pivot tidak menghitung ulang groupby
# atas frame 200k baris.
_BM_CACHE: dict = {"data": None, "map": {}}

def _barang_masuk_map(data: pd.DataFrame) -> dict:
    """v3.13.2 — peta {(barang, resto, tgl): Σ NILAI} baris JENIS
    '5.BARANG MASUK' dari FRAME PENUH append1.

    Kunci KANONIK norm_nama_barang_key × norm_nama_resto_key (konvensi
    v3.11.59 po_keterangan — drift ejaan pasangan tetap cocok; norm
    idempoten utk data yang sudah kanonik). Frame tanpa kolom wajib →
    {} (pemanggil lama / data mock tak terdampak). Hasil di-cache per
    identitas objek ``data``."""
    if data is None or getattr(data, "empty", True):
        return {}
    cols = set(getattr(data, "columns", []))
    if not {"Nama Barang", "NAMA RESTO", "Tanggal", "JENIS", "NILAI"} <= cols:
        return {}
    if _BM_CACHE["data"] is data:
        return _BM_CACHE["map"]
    from ..pipeline.helpers import (
        norm_nama_barang_key_series,
        norm_nama_resto_key_series,
    )
    core = pd.DataFrame({
        "_b": norm_nama_barang_key_series(data["Nama Barang"]),
        "_r": norm_nama_resto_key_series(data["NAMA RESTO"]),
        "_t": pd.to_numeric(data["Tanggal"], errors="coerce"),
        "_j": data["JENIS"].astype(str),
        "_v": pd.to_numeric(data["NILAI"], errors="coerce").fillna(0.0),
    })
    bm = core[(core["_j"] == "5.BARANG MASUK") & core["_t"].notna()]
    out: dict = {}
    if not bm.empty:
        bm = bm.assign(_t=lambda d: d["_t"].astype("int64"))
        for (b, r, t), v in bm.groupby(["_b", "_r", "_t"])["_v"].sum().items():
            out[(b, r, int(t))] = float(v)
    _BM_CACHE["data"] = data
    _BM_CACHE["map"] = out
    return out


