"""test_dbs_kategori_file_v32328.py — REGRESI v3.23.28.

Gate permanen MASTER FILE 'DBS_KATEGORI' (user: "Kategori nama barang
sekarang ambil dari folder C:\\KERJA\\1. RESTO\\9.NEW QUERY\\21. DBS
Kategori dengna nama file DBS_KATEGORI dan nama sheet 'Sheet1'. Sampel
data ada di foto"):

§0  Kontrak _pilih_file_master — (a) exact 'DBS_KATEGORI.xlsx' terpilih
    di antara decoy (file lain diabaikan; temp/hidden tetap eksklusi);
    (b) multi-ekstensi exact (.xlsx + .xls) → SATU file, prioritas
    .xlsx; (c) mode prefix (varian 'DBS_KATEGORI 2026' dsb.) digabung;
    (d) folder tanpa 'DBS_KATEGORI*' → mode 'all' (perilaku lama);
    (e) folder hilang → ([], 'all'); (f) stem case-insensitive
    ('dbs_kategori.xlsx' kena); (g) file non-Excel 'DBS_KATEGORI.csv'
    diabaikan.
§1  fn_dbs_kategori mode exact — folder berisi DBS_KATEGORI.xlsx
    (10 baris SAMPEL SCREENSHOT user: NAMA BARANG/KATEGORI/JENIS/
    SOURCE KIRIMAN/STATUS) + MASTER LAMA.xlsx (decoy) → hasil HANYA
    baris master; schema 5 kolom kontrak (AKTIF/NON ← kolom STATUS);
    nilai DEVIASI/FROZEN/INTERNAL/EKSTERNAL/AKTIF lolos utuh.
§2  Dedup NAMA BARANG keep-first DI DALAM master terpilih (duplikat
    nama → 1 baris; nilai first yang menang).
§3  Mode prefix — DBS_KATEGORI_A.xlsx + DBS_KATEGORI_B.xlsx (tanpa
    exact) → gabungan barang kedua file.
§4  Zero-regression — folder HANYA master lama (nama lain) → terbaca
    utuh (mode 'all' = perilaku lama v3.23.27).
§5  Self-heal — DBS_KATEGORI.xlsx ADA tapi tanpa sheet 'Sheet1' (hanya
    'Data') → fallback SEKALI ke semua file → MASTER LAMA.xlsx terbaca
    (kategori tidak pernah kosong gara-gara satu file).
§6  query_dbs_kategori parity — mock config RootPath/Folders/Sheets →
    master 'DBS_KATEGORI.xlsx' terbaca dari folder '21. DBS Kategori'
    yang benar (sheet 'Sheet1' via config).
§7  Resolusi header case-variant — 'Nama Barang'/'Kategori' (v3.23.5)
    tetap ter-resolve pada file master baru.
§8  fn_combine_folder(files=…) — list eksplisit dipakai (bukan listing
    folder); files=[] → frame kosong; None → perilaku lama.

Pemakaian:
    python test_dbs_kategori_file_v32328.py
    # exit 0 = PASS (murni pandas + openpyxl — tanpa display, tanpa Qt/Tk)
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd

from src.pipeline.fn_dbs_kategori import (
    FILE_DBS_KATEGORI,
    SHEET_DBS_KATEGORI,
    _pilih_file_master,
    fn_dbs_kategori,
)
from src.pipeline.helpers import fn_combine_folder
from src.pipeline.queries import query_dbs_kategori

_PASS = 0
_FAIL = 0


def check(name: str, ok: bool, detail: str = "") -> bool:
    global _PASS, _FAIL
    mark = "PASS" if ok else "FAIL"
    print(f"  [{mark}] {name}" + (f" — {detail}" if detail else ""))
    if ok:
        _PASS += 1
    else:
        _FAIL += 1
    return ok


# ---------------------------------------------------------------------------
# Fixture — file Excel nyata (openpyxl) di folder temp per seksi.
# ---------------------------------------------------------------------------
def write_xlsx(path: Path, df: pd.DataFrame, sheet: str = SHEET_DBS_KATEGORI) -> None:
    with pd.ExcelWriter(path, engine="openpyxl") as w:
        df.to_excel(w, sheet_name=sheet, index=False)


def master_df(rows: list) -> pd.DataFrame:
    """rows: (nama, kategori, jenis, source, status) → frame 5 kolom
    SAMPEL SCREENSHOT user (header persis file DBS_KATEGORI baru)."""
    return pd.DataFrame(rows, columns=[
        "NAMA BARANG", "KATEGORI", "JENIS", "SOURCE KIRIMAN", "STATUS"])


# 10 baris persis screenshot user (v3.23.28 — sampel data foto).
SAMPLE_ROWS = [
    ("ADONAN PANGSIT (V.20)", "DEVIASI", "FROZEN", "INTERNAL", "AKTIF"),
    ("AIR MINERAL BOTOL (V.20)", "DEVIASI", "DRY", "EKSTERNAL", "AKTIF"),
    ("AYAM CINCANG (V.20)", "DEVIASI", "FROZEN", "INTERNAL", "AKTIF"),
    ("BASIC MIE (V.20)", "DEVIASI", "DRY", "INTERNAL", "AKTIF"),
    ("BAWANG GORENG (V.20)", "DEVIASI", "DRY", "INTERNAL", "AKTIF"),
    ("BLACK THAI TEA (V.20)", "DEVIASI", "DRY", "INTERNAL", "AKTIF"),
    ("BUAH APEL (V.20)", "DEVIASI", "DRY", "EKSTERNAL", "AKTIF"),
    ("BUAH BELIMBING (V.20)", "DEVIASI", "DRY", "EKSTERNAL", "AKTIF"),
    ("BUAH PEER (V.20)", "DEVIASI", "DRY", "EKSTERNAL", "AKTIF"),
    ("BUAH STRAWBERRY (V.20)", "DEVIASI", "DRY", "EKSTERNAL", "AKTIF"),
]

_SCHEMA5 = ["NAMA BARANG", "KATEGORI", "JENIS", "SOURCE KIRIMAN",
            "AKTIF/NON"]


class _Cfg:
    """Mock config minimal untuk query_dbs_kategori (parity _sheet_cfg)."""

    def __init__(self, root: str):
        self.RootPath = root
        self.Folders = {"DBSKategori": "21. DBS Kategori"}
        self.Sheets = {"DBSKategori": SHEET_DBS_KATEGORI}

    def folder(self, key: str) -> str:
        return os.path.join(self.RootPath, self.Folders[key])


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="dbs_kategori_v32328_"))
    try:
        # ===============================================================
        print("§0 Kontrak _pilih_file_master (exact/prefix/all + tepi)")
        # ===============================================================
        d0 = tmp / "s0"
        d0.mkdir()
        write_xlsx(d0 / "DBS_KATEGORI.xlsx", master_df(SAMPLE_ROWS))
        write_xlsx(d0 / "MASTER LAMA.xlsx",
                   master_df([("DECOY (V.1)", "LAMA", "DRY", "INTERNAL",
                               "AKTIF")]))
        (d0 / "~$DBS_KATEGORI.xlsx").write_bytes(b"")      # temp lock
        (d0 / ".hidden.xlsx").write_bytes(b"")             # hidden
        (d0 / "DBS_KATEGORI.csv").write_text("x,y")        # non-Excel
        files0, mode0 = _pilih_file_master(str(d0))
        check("§0a exact — DBS_KATEGORI.xlsx satu-satunya terpilih",
              mode0 == "exact" and len(files0) == 1
              and os.path.basename(files0[0]) == "DBS_KATEGORI.xlsx",
              f"mode={mode0} files={[os.path.basename(f) for f in files0]}")
        check("§0a2 decoy/temp/hidden/non-Excel tidak ikut",
              all(os.path.basename(f) == "DBS_KATEGORI.xlsx"
                  for f in files0))

        d0b = tmp / "s0b"
        d0b.mkdir()
        write_xlsx(d0b / "DBS_KATEGORI.xlsx", master_df(SAMPLE_ROWS))
        (d0b / "dbs_kategori.xls").write_bytes(b"")   # FS case-sensitive
        files0b, mode0b = _pilih_file_master(str(d0b))
        check("§0b multi-ekstensi exact → SATU file prioritas .xlsx",
              mode0b == "exact" and len(files0b) == 1
              and files0b[0].lower().endswith(".xlsx"),
              f"mode={mode0b} files={[os.path.basename(f) for f in files0b]}")

        d0c = tmp / "s0c"
        d0c.mkdir()
        (d0c / "DBS_KATEGORI 2026.xlsx").write_bytes(b"")
        (d0c / "DBS_KATEGORI_OLD.xls").write_bytes(b"")
        files0c, mode0c = _pilih_file_master(str(d0c))
        check("§0c prefix — varian ber-sufiks digabung (tanpa exact)",
              mode0c == "prefix" and len(files0c) == 2
              and all(os.path.basename(f).upper().startswith(FILE_DBS_KATEGORI)
                      for f in files0c),
              f"mode={mode0c} files={[os.path.basename(f) for f in files0c]}")

        d0d = tmp / "s0d"
        d0d.mkdir()
        write_xlsx(d0d / "KATEGORI MASTER.xlsx", master_df(SAMPLE_ROWS))
        write_xlsx(d0d / "MASTER LAMA.xlsx", master_df(SAMPLE_ROWS))
        files0d, mode0d = _pilih_file_master(str(d0d))
        check("§0d tanpa DBS_KATEGORI* → mode 'all' (perilaku lama)",
              mode0d == "all" and len(files0d) == 2,
              f"mode={mode0d} n={len(files0d)}")

        files0e, mode0e = _pilih_file_master(str(tmp / "folder_hilang"))
        check("§0e folder hilang → ([], 'all')",
              mode0e == "all" and files0e == [],
              f"mode={mode0e} files={files0e}")

        d0f = tmp / "s0f"
        d0f.mkdir()
        write_xlsx(d0f / "dbs_kategori.xlsx", master_df(SAMPLE_ROWS))
        files0f, mode0f = _pilih_file_master(str(d0f))
        check("§0f stem case-insensitive ('dbs_kategori.xlsx' kena)",
              mode0f == "exact" and len(files0f) == 1,
              f"mode={mode0f} files={[os.path.basename(f) for f in files0f]}")

        # ===============================================================
        print("§1 fn_dbs_kategori mode exact — sampel screenshot utuh, "
              "decoy diabaikan")
        # ===============================================================
        d1 = tmp / "21. DBS Kategori"
        d1.mkdir()
        write_xlsx(d1 / "DBS_KATEGORI.xlsx", master_df(SAMPLE_ROWS))
        write_xlsx(d1 / "MASTER LAMA.xlsx",
                   master_df([("DECOY NASI GORENG (V.1)", "LAMA", "DRY",
                               "INTERNAL", "AKTIF")]))
        out1 = fn_dbs_kategori(str(d1))
        check("§1a schema 5 kolom kontrak",
              list(out1.columns) == _SCHEMA5, f"{list(out1.columns)}")
        check("§1b 10 baris master terpilih (decoy MASTER LAMA diabaikan)",
              len(out1) == len(SAMPLE_ROWS), f"n={len(out1)}")
        check("§1c barang decoy ABSEN",
              "DECOY NASI GORENG (V.1)" not in set(out1["NAMA BARANG"]))
        check("§1d sampel baris-1 persis screenshot",
              out1.iloc[0]["NAMA BARANG"] == "ADONAN PANGSIT (V.20)"
              and out1.iloc[0]["KATEGORI"] == "DEVIASI"
              and out1.iloc[0]["JENIS"] == "FROZEN"
              and out1.iloc[0]["SOURCE KIRIMAN"] == "INTERNAL",
              str(out1.iloc[0].to_dict()))
        check("§1e kolom AKTIF/NON ← kolom STATUS (nilai AKTIF)",
              set(out1["AKTIF/NON"]) == {"AKTIF"},
              f"vals={set(out1['AKTIF/NON'])}")
        check("§1f baris EKSTERNAL lolos utuh (BUAH APEL)",
              out1.loc[out1["NAMA BARANG"] == "BUAH APEL (V.20)",
                       "SOURCE KIRIMAN"].iloc[0] == "EKSTERNAL")
        check("§1g KATEGORI terisi (bukan NaN — merge konsumen aman)",
              set(out1["KATEGORI"]) == {"DEVIASI"})

        # ===============================================================
        print("§2 Dedup NAMA BARANG keep-first di dalam master terpilih")
        # ===============================================================
        d2 = tmp / "s2"
        d2.mkdir()
        rows2 = [("AYAM CINCANG (V.20)", "DEVIASI", "FROZEN", "INTERNAL",
                  "AKTIF"),
                 ("AYAM CINCANG (V.20)", "LAMA", "DRY", "EKSTERNAL",
                  "AKTIF"),
                 ("BASIC MIE (V.20)", "DEVIASI", "DRY", "INTERNAL",
                  "AKTIF")]
        write_xlsx(d2 / "DBS_KATEGORI.xlsx", master_df(rows2))
        out2 = fn_dbs_kategori(str(d2))
        check("§2a duplikat nama → 1 baris",
              len(out2) == 2 and (out2["NAMA BARANG"]
                                  == "AYAM CINCANG (V.20)").sum() == 1,
              f"n={len(out2)}")
        check("§2b nilai FIRST yang menang (KATEGORI=DEVIASI)",
              out2.loc[out2["NAMA BARANG"] == "AYAM CINCANG (V.20)",
                       "KATEGORI"].iloc[0] == "DEVIASI")

        # ===============================================================
        print("§3 Mode prefix — beberapa varian DBS_KATEGORI_* digabung")
        # ===============================================================
        d3 = tmp / "s3"
        d3.mkdir()
        write_xlsx(d3 / "DBS_KATEGORI_A.xlsx",
                   master_df([("AYAM CINCANG (V.20)", "DEVIASI", "FROZEN",
                               "INTERNAL", "AKTIF")]))
        write_xlsx(d3 / "DBS_KATEGORI_B.xlsx",
                   master_df([("BASIC MIE (V.20)", "DEVIASI", "DRY",
                               "INTERNAL", "AKTIF")]))
        out3 = fn_dbs_kategori(str(d3))
        check("§3 gabungan barang kedua varian",
              len(out3) == 2
              and {"AYAM CINCANG (V.20)", "BASIC MIE (V.20)"}
              == set(out3["NAMA BARANG"]), f"n={len(out3)}")

        # ===============================================================
        print("§4 Zero-regression — folder hanya master lama (mode 'all')")
        # ===============================================================
        d4 = tmp / "s4"
        d4.mkdir()
        write_xlsx(d4 / "MASTER KATEGORI LAMA.xlsx",
                   master_df([("GULA PASIR (V.20)", "DEVIASI", "DRY",
                               "INTERNAL", "AKTIF")]))
        out4 = fn_dbs_kategori(str(d4))
        check("§4 master lama terbaca utuh (perilaku lama hidup)",
              len(out4) == 1
              and out4.iloc[0]["NAMA BARANG"] == "GULA PASIR (V.20)",
              f"n={len(out4)}")

        # ===============================================================
        print("§5 Self-heal — master tanpa sheet 'Sheet1' → fallback "
              "semua file")
        # ===============================================================
        d5 = tmp / "s5"
        d5.mkdir()
        write_xlsx(d5 / "DBS_KATEGORI.xlsx", master_df(SAMPLE_ROWS),
                   sheet="Data")     # sheet BEDA — 'Sheet1' absen
        write_xlsx(d5 / "MASTER LAMA.xlsx",
                   master_df([("KECAP MANIS (V.20)", "DEVIASI", "DRY",
                               "INTERNAL", "AKTIF")]))
        out5 = fn_dbs_kategori(str(d5))
        check("§5 fallback self-heal → MASTER LAMA terbaca",
              len(out5) == 1
              and out5.iloc[0]["NAMA BARANG"] == "KECAP MANIS (V.20)",
              f"n={len(out5)} vals={list(out5['NAMA BARANG'])}")

        # ===============================================================
        print("§6 query_dbs_kategori parity (mock config)")
        # ===============================================================
        d6root = tmp / "s6root"
        (d6root / "21. DBS Kategori").mkdir(parents=True)
        write_xlsx(d6root / "21. DBS Kategori" / "DBS_KATEGORI.xlsx",
                   master_df(SAMPLE_ROWS))
        out6 = query_dbs_kategori(_Cfg(str(d6root)))
        check("§6 query → 10 baris master dari folder '21. DBS Kategori'",
              len(out6) == len(SAMPLE_ROWS), f"n={len(out6)}")
        check("§6b sheet dari config Sheets['DBSKategori'] dipakai",
              out6.iloc[0]["NAMA BARANG"] == "ADONAN PANGSIT (V.20)")

        # ===============================================================
        print("§7 Resolusi header case-variant (v3.23.5 tetap hidup)")
        # ===============================================================
        d7 = tmp / "s7"
        d7.mkdir()
        df7 = pd.DataFrame(SAMPLE_ROWS, columns=[
            "Nama Barang", "Kategori", "Jenis", "Source Kiriman", "Status"])
        write_xlsx(d7 / "DBS_KATEGORI.xlsx", df7)
        out7 = fn_dbs_kategori(str(d7))
        check("§7 header ejaan beda tetap ter-resolve + schema standar",
              list(out7.columns) == _SCHEMA5 and len(out7) == len(SAMPLE_ROWS)
              and out7.iloc[0]["KATEGORI"] == "DEVIASI",
              f"cols={list(out7.columns)} n={len(out7)}")

        # ===============================================================
        print("§8 fn_combine_folder(files=…) — param eksplisit")
        # ===============================================================
        d8 = tmp / "s8"
        d8.mkdir()
        write_xlsx(d8 / "A.xlsx", master_df(SAMPLE_ROWS[:2]))
        write_xlsx(d8 / "B.xlsx", master_df(SAMPLE_ROWS[2:4]))
        c8a = fn_combine_folder(str(d8), SHEET_DBS_KATEGORI,
                                files=[str(d8 / "B.xlsx")])
        check("§8a files eksplisit → hanya file itu",
              len(c8a) == 2
              and set(c8a["NAMA BARANG"]) == {"AYAM CINCANG (V.20)",
                                              "BASIC MIE (V.20)"},
              f"n={len(c8a)}")
        c8b = fn_combine_folder(str(d8), SHEET_DBS_KATEGORI, files=[])
        check("§8b files=[] → frame kosong", c8b.empty)
        c8c = fn_combine_folder(str(d8), SHEET_DBS_KATEGORI)
        check("§8c files=None → perilaku lama (listing folder)",
              len(c8c) == 4, f"n={len(c8c)}")

    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)

    print()
    print(f"=== test_dbs_kategori_file_v32328: PASS={_PASS} FAIL={_FAIL} ===")
    return 0 if _FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
