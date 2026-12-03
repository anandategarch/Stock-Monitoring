"""
fn_dbs_kategori.py — Mirror persis fnDBSKategori di M code.
Master kategori barang (Sheet1) → dipakai untuk merge KATEGORI & SOURCE KIRIMAN.
+ Column E: AKTIF/NON status (added for CEK anomaly detection).

v3.9.33 — AUDIT FIX (48-a): sheet_name param — queries.query_dbs_kategori
me-resolve key config Sheets['DBSKategori'] (config lama tanpa key
tetap dapat default 'Sheet1').

v3.23.5 — AUDIT FIX 1-b#2 (deep audit perhitungan): resolusi kolom
core kini CASE/WHITESPACE-INSENSITIVE (pola _find_col fn_4217) — dulu
exact-case: master user dgn header 'Nama Barang'/'Kategori' menghasilkan
frame TANPA kedua kolom itu SENYAP, lalu konsumen keras
(append1.py / rincian_po.py select ["NAMA BARANG","KATEGORI"]) KeyError
→ SELURUH pipeline mati. Kini: header cocok dgn cara apa pun punja
kapitalisasi; bila NAMA BARANG / KATEGORI tetap tak ditemukan →
WARNING keras + degradasi ke frame kosong 5-kolom schema standar
(pipeline lanjut tanpa master kategori; merge dilewati guard
len(dbs_kategori) > 0). Kolom core lain (JENIS/SOURCE KIRIMAN) yang
tak ditemukan diisi NA supaya schema output selalu 5 kolom.
"""
import pandas as pd

from .helpers import fn_combine_folder, safe_to_str

# Nama sheet standar master DBS Kategori — v3.9.33 default param
SHEET_DBS_KATEGORI = "Sheet1"

# v3.23.5 — schema output standar (kontrak konsumen append1/rincian_po)
_EMPTY_COLUMNS_DBS = ["NAMA BARANG", "KATEGORI", "JENIS",
                      "SOURCE KIRIMAN", "AKTIF/NON"]

# Kandidat nama kolom core (exact case-insensitive — TANPA prefix-match
# spekulatif: 'KATEGORI BARANG' ≠ 'KATEGORI'; hanya varian ejaan standar)
_CORE_KANDIDAT = {
    "NAMA BARANG": ["NAMA BARANG"],
    "KATEGORI": ["KATEGORI"],
    "JENIS": ["JENIS"],
    "SOURCE KIRIMAN": ["SOURCE KIRIMAN"],
}


def _resolve_core(prom_columns):
    """v3.23.5 — map nama standar → kolom aktual (case/strip-insensitive)."""
    lookup = {str(c).strip().upper(): c for c in prom_columns}
    resolved = {}
    for std, kandidat in _CORE_KANDIDAT.items():
        for k in kandidat:
            c = lookup.get(k.strip().upper())
            if c is not None:
                resolved[std] = c
                break
    return resolved


def fn_dbs_kategori(folder_path: str,
                    sheet_name: str = SHEET_DBS_KATEGORI,
                    stop_event=None) -> pd.DataFrame:
    """
    Mirror M: fnDBSKategori(folderPath).

    sheet_name: v3.9.33 — AUDIT FIX (48-a): default 'Sheet1'; query
    me-resolve config Sheets['DBSKategori'].

    stop_event: v3.9.72 — diteruskan ke fn_combine_folder (checkpoint ⏹
    antar file — audit 1-d). Default None = perilaku lama.

    Output columns: NAMA BARANG, KATEGORI, JENIS, SOURCE KIRIMAN, AKTIF/NON (all text)
    """
    # src = fnCombineFolder(folderPath, "Sheet1", false) + PromoteHeaders
    # = pandas header=0
    src = fn_combine_folder(folder_path, sheet_name, header_row=0,
                            stop_event=stop_event)
    if src.empty:
        return pd.DataFrame(columns=_EMPTY_COLUMNS_DBS)

    prom = src.copy()

    # v3.23.5 — resolusi core case-insensitive (dulu exact-case)
    core_map = _resolve_core(prom.columns)

    # Kolom identitas wajib hilang → degradasi per-sumber (bukan KeyError
    # di konsumen yang mematikan seluruh pipeline)
    wajib_hilang = [c for c in ("NAMA BARANG", "KATEGORI") if c not in core_map]
    if wajib_hilang:
        print(f"  [fn_dbs_kategori] WARNING: kolom wajib {wajib_hilang} "
              f"tidak ditemukan (header master: {list(prom.columns)[:8]}) "
              f"— {len(prom)} baris dibuang; pipeline lanjut TANPA master "
              f"kategori (kategori fallback jalur lain / kosong)")
        return pd.DataFrame(columns=_EMPTY_COLUMNS_DBS)

    # Also find AKTIF/NON column (column E, might have different header names)
    aktif_col = None
    for col in prom.columns:
        col_upper = str(col).upper()
        if "AKTIF" in col_upper or "STATUS" in col_upper:
            aktif_col = col
            break
    # Fallback: 5th column (index 4) if no header match — JANGAN ambil
    # bila kolom itu sudah terpakai sbg kolom core lain (v3.23.5)
    if aktif_col is None and len(prom.columns) >= 5:
        cand = prom.columns[4]
        if cand not in core_map.values():
            aktif_col = cand

    # Renamed ke nama standar + kolom core yang tak ada diisi NA
    # (schema output SELALU 5 kolom — concat-safe)
    keep = pd.DataFrame(index=prom.index)
    for std in ("NAMA BARANG", "KATEGORI", "JENIS", "SOURCE KIRIMAN"):
        if std in core_map:
            keep[std] = prom[core_map[std]]
        else:
            keep[std] = pd.NA
    if aktif_col is not None:
        keep["AKTIF/NON"] = prom[aktif_col]
    else:
        keep["AKTIF/NON"] = pd.NA

    # typed: all to text
    for col in keep.columns:
        keep[col] = safe_to_str(keep[col])

    # FIX: drop duplicates on NAMA BARANG (was missing → duplicates caused
    # doubled values in pivot when merged via LeftOuter join).
    # Keep first occurrence per NAMA BARANG.
    if "NAMA BARANG" in keep.columns:
        before = len(keep)
        keep = keep.drop_duplicates(subset=["NAMA BARANG"], keep="first").reset_index(drop=True)
        if before != len(keep):
            print(f"  [fn_dbs_kategori] Dropped {before - len(keep)} duplicate rows")

    return keep.reset_index(drop=True)
