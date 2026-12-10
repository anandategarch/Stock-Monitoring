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

v3.23.28 — MASTER FILE 'DBS_KATEGORI' (user: "Kategori nama barang
sekarang ambil dari folder C:\\KERJA\\1. RESTO\\9.NEW QUERY\\21. DBS
Kategori dengan nama file DBS_KATEGORI dan nama sheet 'Sheet1'"):
folder master kini dibaca SELEKSI — hanya file ber-stem
'DBS_KATEGORI' (exact → varian ber-sufiks) — BUKAN semua file Excel
(di folder sama bisa ada salinan/backup/export lama; dulu semua
digabung → master terjumlah 2× / prioritas 'first' dedup bergantung
urutan file). Sheet tetap 'Sheet1' (config Sheets['DBSKategori']).
Kolom master baru: NAMA BARANG · KATEGORI · JENIS · SOURCE KIRIMAN ·
STATUS (isi 'AKTIF' — terdeteksi header AKTIF/STATUS → kolom output
'AKTIF/NON' persis kontrak lama, filter tab Deviasi tetap hidup).
Folder tanpa file 'DBS_KATEGORI*' → fallback perilaku lama (semua
Excel — zero-regression utk setup lama); file master terpilih tak
menghasilkan baris (rusak/terkunci/sheet kosong) → fallback sekali
ke semua file (self-heal, kategori tidak pernah kosong gara-gara satu
file)."""
import os

import pandas as pd

from .helpers import _list_excel_files, fn_combine_folder, safe_to_str

# Nama sheet standar master DBS Kategori — v3.9.33 default param
SHEET_DBS_KATEGORI = "Sheet1"

# v3.23.28 — nama file master (TANPA ekstensi; pencocokan stem
# case-insensitive + strip): 'DBS_KATEGORI.xlsx' → master dipilih.
FILE_DBS_KATEGORI = "DBS_KATEGORI"

# Prioritas ekstensi bila >1 file exact-stem (FS case-sensitive bisa
# punya 'DBS_KATEGORI.xlsx' + 'dbs_kategori.xls' sekaligus; Windows
# tidak — tapi salah satu varian ekstensi lama bisa tertinggal):
# format modern dulu (.xlsx), gabungan dua file = duplikat master.
_EXT_PRIO = {".xlsx": 0, ".xlsm": 1, ".xls": 2, ".xlsb": 3}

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


def _stem_upper(path: str) -> str:
    """Stem nama file (tanpa ekstensi) — strip + UPPER (kunci pencocokan
    master; 'dbs_kategori.xlsx'/'DBS_KATEGORI .XLSX' sama-sama kena)."""
    return os.path.splitext(os.path.basename(path))[0].strip().upper()


def _pilih_file_master(folder_path: str):
    """v3.23.28 — pilih file master DBS Kategori dari folder.

    Return (files, mode):
    - mode 'exact'  — stem persis 'DBS_KATEGORI' (case-insensitive):
      SATU file (prioritas ekstensi .xlsx > .xlsm > .xls > .xlsb bila
      beberapa varian hidup berdampingan — gabung dua-duanya = master
      dobel).
    - mode 'prefix' — tanpa exact, stem MULAI 'DBS_KATEGORI'
      ('DBS_KATEGORI 2026.xlsx' dsb.): semua varian digabung (urutan
      natural _list_excel_files — dedup keep-first tetap deterministik).
    - mode 'all'    — folder tanpa file 'DBS_KATEGORI*' ATAU folder
      hilang/kosong: SEMUA file Excel (PERILAKU LAMA — zero-regression
      setup lama; log INFO supaya transparan)."""
    semua = _list_excel_files(folder_path)
    if not semua:
        return [], "all"
    exact = [f for f in semua if _stem_upper(f) == FILE_DBS_KATEGORI]
    if exact:
        if len(exact) > 1:
            exact = sorted(exact, key=lambda f: (
                _EXT_PRIO.get(os.path.splitext(f)[1].lower(), 9), f))
            print(f"  [fn_dbs_kategori] {len(exact)} file "
                  f"'{FILE_DBS_KATEGORI}' (beda ekstensi) — pakai "
                  f"{os.path.basename(exact[0])!r} (prioritas ekstensi; "
                  f"gabung dua-duanya = master dobel)")
        return exact[:1], "exact"
    prefix = [f for f in semua
              if _stem_upper(f).startswith(FILE_DBS_KATEGORI)]
    if prefix:
        print(f"  [fn_dbs_kategori] master 'DBS_KATEGORI*' — "
              f"{len(prefix)} file: "
              + ", ".join(os.path.basename(f) for f in prefix))
        return prefix, "prefix"
    print(f"  [fn_dbs_kategori] folder tanpa file '{FILE_DBS_KATEGORI}' — "
          f"fallback baca SEMUA file Excel di folder (perilaku lama)")
    return semua, "all"


def fn_dbs_kategori(folder_path: str,
                    sheet_name: str = SHEET_DBS_KATEGORI,
                    stop_event=None) -> pd.DataFrame:
    """
    Mirror M: fnDBSKategori(folderPath).

    sheet_name: v3.9.33 — AUDIT FIX (48-a): default 'Sheet1'; query
    me-resolve config Sheets['DBSKategori'].

    stop_event: v3.9.72 — diteruskan ke fn_combine_folder (checkpoint ⏹
    antar file — audit 1-d). Default None = perilaku lama.

    v3.23.28 — baca SELEKSI file master 'DBS_KATEGORI' (_pilih_file_master:
    exact → prefix → fallback semua file); pilihan kosong hasil (file
    rusak/terkunci/sheet beda nama) → fallback SEKALI ke semua file Excel
    (self-heal — master kategori tidak pernah lenyap gara-gara satu file).

    Output columns: NAMA BARANG, KATEGORI, JENIS, SOURCE KIRIMAN, AKTIF/NON (all text)
    """
    # v3.23.28 — pilih file master dulu (v3.23.28), lalu combine file
    # terpilih SAJA (fn_combine_folder files= — tanpa listing ulang).
    pilihan, mode = _pilih_file_master(folder_path)
    src = fn_combine_folder(folder_path, sheet_name, header_row=0,
                            stop_event=stop_event,
                            files=pilihan if pilihan else None)
    if (src is None or src.empty) and mode != "all" and pilihan:
        print(f"  [fn_dbs_kategori] file master terpilih tak menghasilkan "
              f"baris ({os.path.basename(pilihan[0])!r}) — fallback baca "
              f"SEMUA file Excel di folder (self-heal)")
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
