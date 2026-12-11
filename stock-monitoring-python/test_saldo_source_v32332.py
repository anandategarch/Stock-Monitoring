"""test_saldo_source_v32332.py — REGRESSION SUITE SUMBER SALDO SO
(v3.23.32 — mode Folder XOR File Rekap Mentah; v3.23.33 — deep-audit
filter sheet 'LALU' + memori; v3.23.35 — label NAMA RESTO kanonis).

MASTER TASK "FITUR SUMBER PENGAMBILAN SALDO SO": user dapat memilih
sumber rekap BERJALAN (bagian 'a' query Full Rekap Mentah SO) antara:

- Folder Deviasi Weekly (DEFAULT — perilaku lama 100%: seluruh folder
  RootPath\\'1. DEVIASI WEEKLY' diproses fn_rekap_mentah), atau
- SATU file Rekap Mentah pilihan (mis. 'REKAP MENTAH_01-07 DESEMBER
  2026_TEGAR.xlsx' — sheet 'REKAP MENTAH', 41 kolom, NAMA RESTO dari
  KOLOM di ujung setelah kolom hari 1..31, PIC terakhir).

Kedua sumber EKSKLUSIF (XOR — tidak pernah digabung/dijumlahkan).
RekapLalu ('1.12 Rekap Mentah Bulan Lalu') SELALU folder.

Fixture = WORKBOOK SINTETIS (struktur 41 kolom meniru workbook user —
TANPA data asli user; sheet 'REKAP MENTAH' + sheet decoy; multi-resto;
JENIS SO / BARANG MASUK / SO RIIL STORE — yang terakhir WAJIB tetap
tereksklusi oleh filter ["BARANG MASUK", "SO"]).

Seksi (20 skenario task + parity):
§A Config keys SaldoSOSourceMode/SaldoSORekapFile — default tanpa key,
   kedua mode, validasi tipe defensif.
§B fn_rekap_mentah_file — baca workbook terpilih: sheet prioritas
   'REKAP MENTAH', NAMA RESTO dari kolom (bukan nama file/sheet),
   multi-resto, hari 1..31, SO + BARANG MASUK dibaca, SO RIIL STORE
   dieksklusi, KATEGORI + SATUAN dibawa, error jelas (path kosong /
   file hilang / schema tak cocok / ekstensi), prioritas sheet,
   stop_event. v3.23.33: filter sheet 'LALU' parity jalur folder
   (berjalan SKIP LALU · lalu HANYA LALU · sheet prio tak terfilter),
   memori raw=None pasca _promote_at.
§C query_full_rekap_mentah_so dispatch — mode folder (perilaku lama),
   mode file (XOR — folder TIDAK ikut), RekapLalu tetap folder,
   TIDAK PERNAH dua sumber sekaligus, sumber aktif tercatat di log,
   tanpa fallback senyap.
§D refresh_sources — file terpilih muncul sebagai sumber (mode file
   saja), dedup vs folder/RootPath, baris missing, Refresh Terpilih
   meng-invalidasi cache-nya, mode folder = perilaku lama (tanpa
   baris Saldo SO).
§E UI kartu Sumber Pengambilan Saldo SO (offscreen) — default folder,
   radio + Browse + path + label validasi ✓/✗, Reload Config
   memulihkan, Simpan Config persist (restart), path TIDAK dihapus
   saat kembali ke mode Folder, simpan ditolak (mode file + path
   kosong), konfirmasi file hilang.
§F PARITY FOLDER — data logis identik ditulis (a) sebagai file
   per-resto di folder (jalur lama) dan (b) sebagai satu workbook
   gabungan 41 kolom (jalur file): output fn_rekap_mentah vs
   fn_rekap_mentah_file identik semua dimensi + output query penuh
   identik.
§G Kanonisasi label resto lintas sumber — kode setelah titik terakhir,
   termasuk prefiks bertingkat; null tetap null; label Nama Barang tetap
   memakai ejaan mentah prioritas pertama.

Isolasi: semua file/config ditulis ke tmpdir; config_path UI
dipatch (pola test_ui_layout); store followup dipatch ke tmpdir.
Murni offscreen.
"""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import threading
import time
import traceback
from contextlib import redirect_stdout
from pathlib import Path
from typing import ClassVar

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

try:  # glvnd vendor utk sistem minimal (parity test_ui_qt bootstrap)
    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()
except Exception:
    pass

import openpyxl
import pandas as pd

_PASS = 0
_FAIL = 0
_FAILS: list[str] = []


def check(desc: str, ok: bool, detail: str = "") -> bool:
    global _PASS, _FAIL
    mark = "PASS" if ok else "FAIL"
    print(f"  [{mark}] {desc}" + (f"  ({detail})" if detail else ""))
    if ok:
        _PASS += 1
    else:
        _FAIL += 1
        _FAILS.append(desc)
    return ok


# =============================================================================
# FIXTURE SINTETIS — struktur workbook user (41 kolom, TANPA data asli)
# =============================================================================

# 3 resto sintetis (bukan 22 asli — cukup utk membuktikan multi-resto;
# nama file tetap meniru pola user supaya bukti "NAMA RESTO dari kolom
# bukan nama file" eksplisit).
_RESTOS = ["MLGPAR", "BDGSEK", "SMGKUD"]
_BARANGS = [("GULA PASIR (V.20)", "KG"), ("ES BATU (V.20)", "PCS")]
_JENIS_ALL = ["SO", "BARANG MASUK", "SO RIIL STORE"]
# hari ber-nilai (sisanya kosong — baris hari kosong wajib tak ikut
# hasil unpivot, parity dropna M)
_DAYS_WITH_VALUES = [1, 3, 5, 15, 31]

# 41 kolom meniru workbook user: KATEGORI, SOURCE DATA, JENIS, STATUS,
# NAMA BARANG, KETERANGAN, PENYEBAB TERJADINYA WASTE, SATUAN, 1..31,
# NAMA RESTO (SETELAH kolom hari — dekat ujung), PIC.
HDR_41 = (["KATEGORI", "SOURCE DATA", "JENIS", "STATUS", "NAMA BARANG",
           "KETERANGAN", "PENYEBAB TERJADINYA WASTE", "SATUAN"]
          + [str(d) for d in range(1, 32)]
          + ["NAMA RESTO", "PIC"])


def _day_qty(jenis: str, day: int) -> int | None:
    """Nilai kolom hari — deterministik per (jenis, hari); None = kosong."""
    if day not in _DAYS_WITH_VALUES:
        return None
    base = {"SO": 10, "BARANG MASUK": 5, "SO RIIL STORE": 7}[jenis]
    return base + day


def _rekap_rows(restos=None, jenis_all=None, day_fn=None):
    """Baris data schema 41 kolom (list-of-list sesuai HDR_41)."""
    restos = restos or _RESTOS
    jenis_all = jenis_all or _JENIS_ALL
    day_fn = day_fn or _day_qty
    rows = []
    for resto in restos:
        for barang, satuan in _BARANGS:
            for jenis in jenis_all:
                qty = {d: day_fn(jenis, d) for d in range(1, 32)}
                rows.append(
                    [f"KAT-{resto[:3]}", "input so harian", jenis, "OK",
                     barang, "ket sintetis", "penyebab sintetis", satuan]
                    + [qty[d] for d in range(1, 32)]
                    + [resto, "TEGAR"])
    return rows


def write_rekap_workbook(path: str, sheet_name: str = "REKAP MENTAH",
                         rows=None, extra_sheets: dict | None = None) -> str:
    """Workbook Rekap Mentah sintetis ala user (41 kolom)."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_name
    ws.append(HDR_41)
    for r in (rows if rows is not None else _rekap_rows()):
        ws.append(r)
    # sheet decoy TANPA schema rekap (harus di-skip deteksi)
    for name, hdr in (extra_sheets or {}).items():
        wsx = wb.create_sheet(name)
        wsx.append(hdr)
        wsx.append(hdr)  # baris data apa saja
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb.save(path)
    wb.close()
    return path


def write_per_resto_file(path: str, resto: str, jenis_all=None,
                         day_fn=None):
    """File per-resto ala jalur lama (sheet 'REKAP MENTAH'; NAMA RESTO
    efektif = nama FILE sebelum titik — kontrak fn_combine_folder)."""
    jenis_all = jenis_all or _JENIS_ALL
    day_fn = day_fn or _day_qty
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "REKAP MENTAH"
    ws.append(["NAMA RESTO", "SOURCE DATA", "JENIS", "STATUS",
               "NAMA BARANG", "SATUAN", "KATEGORI"]
              + [str(d) for d in range(1, 32)])
    for barang, satuan in _BARANGS:
        for jenis in jenis_all:
            qty = {d: day_fn(jenis, d) for d in range(1, 32)}
            ws.append(
                [f"{resto}.001", "input so harian", jenis, "OK",
                 barang, satuan, f"KAT-{resto[:3]}"]
                + [qty[d] for d in range(1, 32)])
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb.save(path)
    wb.close()
    return path


def write_lalu_file(path: str, resto: str):
    """File per-resto folder RekapLalu (hari 25..31 di-negasi mode lalu)."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "REKAP MENTAH"
    ws.append(["NAMA RESTO", "SOURCE DATA", "JENIS", "STATUS",
               "NAMA BARANG", "SATUAN"]
              + [str(d) for d in range(1, 32)])
    for barang, satuan in _BARANGS:
        ws.append([f"{resto}.001", "input so harian", "SO", "OK",
                   barang, satuan]
                  + [(42 if d >= 25 else None) for d in range(1, 32)])
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb.save(path)
    wb.close()
    return path


def write_config_json(path: str, root: str, mode=None, sfile=None,
                      lalu_sub="1.12 Rekap Mentah Bulan Lalu") -> str:
    """config.json minimal utk query Saldo SO (RootPath + 2 folder)."""
    cfg = {"RootPath": root,
           "Folders": {"RekapBerjalan": "1. DEVIASI WEEKLY",
                       "RekapLalu": lalu_sub},
           "Sheets": {}}
    if mode is not None:
        cfg["SaldoSOSourceMode"] = mode
    if sfile is not None:
        cfg["SaldoSORekapFile"] = sfile
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    return path


def _expected_long_rows(mode_jenis=("SO", "BARANG MASUK")) -> int:
    """Jumlah baris long ekspektasi dari workbook sintetis: resto ×
    barang × jenis-terfilter × hari-bernilai."""
    n_j = sum(1 for j in _JENIS_ALL if j in mode_jenis)
    return len(_RESTOS) * len(_BARANGS) * n_j * len(_DAYS_WITH_VALUES)


# =============================================================================
# MAIN
# =============================================================================

def main() -> int:
    t_start = time.monotonic()
    print("=" * 64)
    print("  TEST SUMBER SALDO SO — FOLDER XOR FILE (v3.23.35)")
    print("=" * 64)

    tmpdir = Path(tempfile.mkdtemp(prefix="saldo_src_v32332_"))
    root = tmpdir / "9.NEW QUERY"
    (root / "1. DEVIASI WEEKLY").mkdir(parents=True)
    (root / "1.12 Rekap Mentah Bulan Lalu").mkdir(parents=True)

    # --- fixture inti ------------------------------------------------
    nama_file_user = "REKAP MENTAH_01-07 DESEMBER 2026_TEGAR.xlsx"
    fpath = str(root / nama_file_user)
    write_rekap_workbook(fpath)   # 41 kolom · 3 resto · 3 JENIS

    # folder berjalan berisi data LAMA (beda resto — bukti XOR)
    write_per_resto_file(str(root / "1. DEVIASI WEEKLY" / "FOLDERX.xlsx"),
                         "FOLDERX")
    # folder lalu (bagian 'b' — selalu folder)
    write_lalu_file(str(root / "1.12 Rekap Mentah Bulan Lalu"
                        / "MLGPAR.xlsx"), "MLGPAR")

    from src.config import Config
    from src.pipeline.append1 import _pair_key_reps
    from src.pipeline.fn_rekap_mentah import fn_rekap_mentah_file
    from src.pipeline.helpers import (
        norm_nama_barang_key_series,
        norm_nama_resto_key_series,
    )
    from src.pipeline.queries import query_full_rekap_mentah_so

    # ================================================================
    print("\n[§A] Config keys SaldoSOSourceMode / SaldoSORekapFile")
    # ================================================================
    # Skenario ① — tanpa key → default folder (config lama tetap jalan)
    p1 = write_config_json(str(tmpdir / "cfg_a1.json"), str(root))
    c1 = Config(p1)
    check("A1/①: config TANPA key baru → SaldoSOSourceMode == 'folder' "
          "(perilaku lama) + SaldoSORekapFile == ''",
          c1.SaldoSOSourceMode == "folder" and c1.SaldoSORekapFile == "",
          f"mode={c1.SaldoSOSourceMode!r} file={c1.SaldoSORekapFile!r}")
    # Skenario ② — mode folder eksplisit
    p2 = write_config_json(str(tmpdir / "cfg_a2.json"), str(root),
                           mode="folder", sfile=fpath)
    c2 = Config(p2)
    check("A2/②: mode 'folder' eksplisit terbaca (path file tetap "
          "tersimpan — tidak dihapus)",
          c2.SaldoSOSourceMode == "folder" and c2.SaldoSORekapFile == fpath)
    # Skenario ③ — mode file terbaca
    p3 = write_config_json(str(tmpdir / "cfg_a3.json"), str(root),
                           mode="file", sfile=fpath)
    c3 = Config(p3)
    check("A3/③: mode 'file' + path file terbaca",
          c3.SaldoSOSourceMode == "file" and c3.SaldoSORekapFile == fpath)
    # validasi defensif — tipe salah → default + peringatan (bukan crash)
    import src.config as _cfgmod
    _warn: list[str] = []
    _orig_print = print

    def _cap(*a, **k):
        _warn.append(" ".join(str(x) for x in a))
    _cfgmod.print = _cap
    try:
        p4 = write_config_json(str(tmpdir / "cfg_a4.json"), str(root))
        _d4 = json.loads(Path(p4).read_text(encoding="utf-8"))
        _d4["SaldoSOSourceMode"] = 123
        _d4["SaldoSORekapFile"] = ["bukan", "string"]
        Path(p4).write_text(json.dumps(_d4), encoding="utf-8")
        c4 = Config(p4)
        p5 = write_config_json(str(tmpdir / "cfg_a5.json"), str(root))
        _d5 = json.loads(Path(p5).read_text(encoding="utf-8"))
        _d5["SaldoSOSourceMode"] = "FILE"   # case-insensitive diterima
        Path(p5).write_text(json.dumps(_d5), encoding="utf-8")
        c5 = Config(p5)
    finally:
        _cfgmod.print = _orig_print
    check("A4: tipe salah (mode=123, file=list) → default folder + '' "
          "dengan PERINGATAN (defensif, tanpa crash)",
          c4.SaldoSOSourceMode == "folder" and c4.SaldoSORekapFile == ""
          and any("SaldoSOSourceMode" in w for w in _warn)
          and any("SaldoSORekapFile" in w for w in _warn),
          f"mode={c4.SaldoSOSourceMode!r} file={c4.SaldoSORekapFile!r}")
    check("A5: mode 'FILE' huruf besar → dinormalisasi 'file' "
          "(case-insensitive)",
          c5.SaldoSOSourceMode == "file")

    # ================================================================
    print("\n[§B] fn_rekap_mentah_file — workbook terpilih")
    # ================================================================
    jf = ["BARANG MASUK", "SO"]
    out = fn_rekap_mentah_file(
        fpath, "berjalan", jenis_filter=jf, expected_period=(2026, 12)
    )
    # Skenario ⑥ — sheet 'REKAP MENTAH' terbaca
    check("B1/⑥: sheet 'REKAP MENTAH' workbook terpilih terbaca "
          f"({len(out)} baris long)",
          len(out) == _expected_long_rows(),
          f"rows={len(out)} expect={_expected_long_rows()}")
    # kontrak kolom output
    check("B2: kolom output = kontrak lama (NAMA RESTO, SOURCE DATA, "
          "JENIS, STATUS, NAMA BARANG, SATUAN, KATEGORI, Attribute, "
          "Value)",
          list(out.columns) == ["NAMA RESTO", "SOURCE DATA", "JENIS",
                                "STATUS", "NAMA BARANG", "SATUAN",
                                "KATEGORI", "Attribute", "Value"],
          str(list(out.columns)))
    # Skenario ⑦ — NAMA RESTO dari KOLOM (file bernama ...TEGAR.xlsx,
    # sheet 'REKAP MENTAH' — nilai resto TIDAK dari keduanya)
    resto_unik = sorted(out["NAMA RESTO"].dropna().unique())
    check("B3/⑦: NAMA RESTO dari KOLOM workbook (bukan nama file "
          "'...TEGAR.xlsx' / nama sheet)",
          resto_unik == sorted(_RESTOS) and "TEGAR" not in resto_unik,
          f"resto={resto_unik}")
    # Skenario ⑧ — multi-resto semua terbaca
    check("B4/⑧: SEMUA resto di kolom terbaca (3/3)",
          len(resto_unik) == len(_RESTOS),
          f"{len(resto_unik)}/{len(_RESTOS)}")
    # Skenario ⑨ — struktur hari 1..31
    days = sorted(int(x) for x in out["Attribute"].dropna().unique())
    check("B5/⑨: kolom hari 1..31 di-unpivot ke Attribute (nilai di "
          "hari 1,3,5,15,31; hari kosong tidak jadi baris)",
          days == sorted(_DAYS_WITH_VALUES)
          and all(1 <= d <= 31 for d in days),
          f"days={days}")
    # mode lalu — hanya hari 25..31 yang diambil & dinegasikan
    # (fixture ber-nilai di hari 1,3,5,15,31 → yang masuk rentang lalu
    # hanya hari 31; hari 1/3/5/15 TIDAK boleh ikut)
    out_lalu = fn_rekap_mentah_file(fpath, "lalu", jenis_filter=jf)
    days_l = sorted(int(x) for x in out_lalu["Attribute"].dropna().unique())
    check("B6: mode 'lalu' → hanya hari 25..31 diambil & dinegasikan "
          "(hari di luar rentang TIDAK ikut; kontrak mode utuh di "
          "jalur file)",
          days_l == [-31],
          f"days={days_l}")
    # Skenario ⑩+⑪+⑫ — SO & BARANG MASUK dibaca; SO RIIL STORE
    # TEREKSKLUSI
    jenis_unik = sorted(out["JENIS"].dropna().unique())
    check("B7/⑩⑪⑫: JENIS SO + BARANG MASUK dibaca · SO RIIL STORE "
          "DIEKSKLUSI (filter kontrak lama)",
          jenis_unik == ["BARANG MASUK", "SO"],
          f"jenis={jenis_unik}")
    check("B8/⑫(bukti-baris): baris SO RIIL STORE (ber-nilai) tidak "
          "pernah muncul di output",
          not (out["JENIS"].str.strip().str.upper()
               == "SO RIIL STORE").any()
          and _expected_long_rows()
          == len(_RESTOS) * len(_BARANGS) * 2 * len(_DAYS_WITH_VALUES))
    # Skenario ⑬ — KATEGORI dibawa
    kat_unik = sorted(out["KATEGORI"].dropna().unique())
    check("B9/⑬: kolom KATEGORI rekap ikut dibawa",
          len(kat_unik) == len(_RESTOS)
          and all(k.startswith("KAT-") for k in kat_unik),
          f"kat={kat_unik}")
    # Skenario ⑭ — SATUAN GR/PCS dibawa
    sat_unik = sorted(out["SATUAN"].dropna().unique())
    check("B10/⑭: kolom SATUAN (KG/PCS) ikut dibawa",
          sat_unik == ["KG", "PCS"], f"satuan={sat_unik}")
    # nilai Value numerik benar
    v_ok = all(
        float(r["Value"]) == float(_day_qty(r["JENIS"], int(r["Attribute"])))
        for _, r in out.iterrows())
    check("B11: nilai Value per (JENIS, hari) == nilai kolom hari "
          "workbook (konversi numerik utuh)",
          v_ok)
    # Skenario ④ — path kosong → RuntimeError jelas (bukan frame kosong)
    try:
        fn_rekap_mentah_file("", "berjalan", jenis_filter=jf)
        check("B12/④: path KOSONG → RuntimeError", False, "tidak raise")
    except RuntimeError as e:
        check("B12/④: path KOSONG → RuntimeError pesan jelas (tanpa "
              "fallback)",
              "belum diisi" in str(e) or "kosong" in str(e))
    # Skenario ⑤ — file hilang → RuntimeError (TIDAK fallback folder)
    try:
        fn_rekap_mentah_file(str(tmpdir / "hilang.xlsx"), "berjalan",
                             jenis_filter=jf)
        check("B13/⑤: file HILANG → RuntimeError", False, "tidak raise")
    except RuntimeError as e:
        check("B13/⑤: file HILANG → RuntimeError pesan jelas TANPA "
              "fallback folder",
              "tidak ditemukan" in str(e))
    # ekstensi bukan Excel
    p_txt = tmpdir / "bukan.txt"
    p_txt.write_text("x", encoding="utf-8")
    try:
        fn_rekap_mentah_file(str(p_txt), "berjalan", jenis_filter=jf)
        check("B14: ekstensi non-Excel → RuntimeError", False,
              "tidak raise")
    except RuntimeError as e:
        check("B14: ekstensi non-Excel → RuntimeError jelas",
              "bukan workbook Excel" in str(e))
    # schema tak cocok → error menyebut sheet yang dicoba
    p_noschema = tmpdir / "tanpa_schema.xlsx"
    wb = openpyxl.Workbook()
    wsx = wb.active
    wsx.title = "DATA LAIN"
    wsx.append(["A", "B", "C"])
    wsx.append([1, 2, 3])
    wb.save(str(p_noschema))
    wb.close()
    try:
        fn_rekap_mentah_file(str(p_noschema), "berjalan",
                             jenis_filter=jf)
        check("B15: workbook tanpa schema rekap → RuntimeError",
              False, "tidak raise")
    except RuntimeError as e:
        check("B15: workbook tanpa schema rekap → RuntimeError jelas "
              "(menyebut sheet dicoba + schema yang dicari)",
              "Tidak ada sheet ber-schema" in str(e)
              and "DATA LAIN" in str(e))
    # prioritas sheet 'REKAP MENTAH' atas sheet schema lain (decoy
    # schema DULUAN di workbook, 'REKAP MENTAH' belakangan)
    fpath_prio = str(tmpdir / "prio" / "PRIO.xlsx")
    wb = openpyxl.Workbook()
    ws_d = wb.active
    ws_d.title = "ZDATA DEPAN"       # schema cocok, resto DECOY
    ws_d.append(["NAMA RESTO", "JENIS", "NAMA BARANG", "SATUAN"]
                + [str(d) for d in range(1, 32)])
    ws_d.append(["DECOY", "SO", "BRG DECOY", "KG"] + [1] * 31)
    ws_r = wb.create_sheet("REKAP MENTAH")   # prioritas, resto ASLI
    for i, h in enumerate(HDR_41, 1):
        ws_r.cell(row=1, column=i, value=h)
    for r_i, row in enumerate(_rekap_rows(), 2):
        for c_i, v in enumerate(row, 1):
            ws_r.cell(row=r_i, column=c_i, value=v)
    os.makedirs(os.path.dirname(fpath_prio), exist_ok=True)
    wb.save(fpath_prio)
    wb.close()
    out_prio = fn_rekap_mentah_file(fpath_prio, "berjalan",
                                    jenis_filter=jf)
    check("B16: PRIORITAS sheet 'REKAP MENTAH' — sheet schema lain "
          "yang lebih dulu di workbook diabaikan (resto DECOY tidak "
          "muncul)",
          "DECOY" not in out_prio["NAMA RESTO"].unique().tolist()
          and sorted(out_prio["NAMA RESTO"].unique()) == sorted(_RESTOS))
    # fallback schema: workbook TANPA sheet 'REKAP MENTAH' tapi ada
    # sheet schema → tetap terbaca (deteksi header jalur combined)
    fpath_fb = str(tmpdir / "fb" / "TANPA_NAMA.xlsx")
    write_rekap_workbook(fpath_fb, sheet_name="REKAP MENTAH DES")
    out_fb = fn_rekap_mentah_file(fpath_fb, "berjalan", jenis_filter=jf)
    check("B17: sheet non-'REKAP MENTAH' ber-schema tetap terbaca "
          "(deteksi header fallback)",
          len(out_fb) == _expected_long_rows(),
          f"rows={len(out_fb)}")
    # stop_event diteruskan → PipelineStopped sebelum baca sheet
    from src.main import PipelineStopped
    ev = threading.Event()
    ev.set()
    try:
        fn_rekap_mentah_file(fpath, "berjalan", jenis_filter=jf,
                             stop_event=ev)
        check("B18: stop_event ter-set → PipelineStopped (checkpoint "
              "antar sheet)", False, "tidak raise")
    except PipelineStopped:
        check("B18: stop_event ter-set → PipelineStopped (checkpoint "
              "antar sheet dijalur file)", True)
    # bacaan lewat cache fn_buka_sheet (2× baca = cache hit, hasil
    # identik — Refresh Terpilih bekerja atas file terpilih)
    out_2 = fn_rekap_mentah_file(fpath, "berjalan", jenis_filter=jf)
    check("B19: baca ulang file sama → hasil identik",
          out.shape == out_2.shape
          and out.reset_index(drop=True).equals(
              out_2.reset_index(drop=True)))

    # B24: periode nama file dikenali dan cocok dengan periode IN.
    from src.pipeline.fn_rekap_mentah import _rekap_period_from_filename
    check("B24: periode '01-07 DESEMBER 2026' dikenali sebagai 2026-12",
          _rekap_period_from_filename(fpath) == (2026, 12))
    try:
        fn_rekap_mentah_file(
            fpath, "berjalan", jenis_filter=jf,
            expected_period=(2026, 11),
        )
        check("B25: periode file berbeda dari periode IN → RuntimeError",
              False, "tidak raise")
    except RuntimeError as e:
        check("B25: periode file berbeda dari periode IN → ditolak jelas",
              "2026-12" in str(e) and "2026-11" in str(e))
    # B26: nama file tanpa metadata bulan/tahun tetap didukung, tetapi
    # log memberi peringatan bahwa periode tidak dapat dicocokkan.
    fpath_no_period = str(tmpdir / "no_period" / "REKAP_MENTAH.xlsx")
    write_rekap_workbook(fpath_no_period)
    buf_np = io.StringIO()
    with redirect_stdout(buf_np):
        out_np = fn_rekap_mentah_file(
            fpath_no_period, "berjalan", jenis_filter=jf,
            expected_period=(2026, 12),
        )
    check("B26: nama file tanpa periode → tetap terbaca + WARNING jujur",
          len(out_np) == _expected_long_rows()
          and "tidak memuat bulan/tahun" in buf_np.getvalue())
    # B27: workbook schema valid tetapi seluruh baris hanya SO RIIL STORE
    # (dieksklusi) tidak boleh menghasilkan frame kosong yang diteruskan.
    fpath_empty = str(tmpdir / "empty" / "REKAP_MENTAH_2026-12.xlsx")
    write_rekap_workbook(
        fpath_empty, rows=_rekap_rows(jenis_all=["SO RIIL STORE"])
    )
    try:
        fn_rekap_mentah_file(fpath_empty, "berjalan", jenis_filter=jf)
        check("B27: hasil kosong setelah filter JENIS → RuntimeError",
              False, "tidak raise")
    except RuntimeError as e:
        check("B27: hasil kosong setelah filter JENIS → dihentikan jelas",
              "tidak menghasilkan baris" in str(e))
    # B28: sheet prioritas REKAP MENTAH valid tetapi kosong setelah filter;
    # sheet backup yang ada data TIDAK boleh diambil otomatis.
    fpath_priority_empty = str(
        tmpdir / "priority_empty" / "PRIORITY_EMPTY.xlsx"
    )
    os.makedirs(os.path.dirname(fpath_priority_empty), exist_ok=True)
    _wb_pe = openpyxl.Workbook()
    _ws_pe = _wb_pe.active
    _ws_pe.title = "REKAP MENTAH"
    for i, h in enumerate(HDR_41, 1):
        _ws_pe.cell(row=1, column=i, value=h)
    for r_i, row in enumerate(
        _rekap_rows(jenis_all=["SO RIIL STORE"]), 2
    ):
        for c_i, value in enumerate(row, 1):
            _ws_pe.cell(row=r_i, column=c_i, value=value)
    _ws_backup = _wb_pe.create_sheet("BACKUP BERJALAN")
    for i, h in enumerate(HDR_41, 1):
        _ws_backup.cell(row=1, column=i, value=h)
    for r_i, row in enumerate(_rekap_rows(), 2):
        for c_i, value in enumerate(row, 1):
            _ws_backup.cell(row=r_i, column=c_i, value=value)
    _wb_pe.save(fpath_priority_empty)
    _wb_pe.close()
    try:
        fn_rekap_mentah_file(
            fpath_priority_empty, "berjalan", jenis_filter=jf
        )
        check("B28: sheet prioritas kosong + backup berisi → RuntimeError "
              "(tidak fallback ke backup ambigu)", False, "tidak raise")
    except RuntimeError as e:
        check("B28: sheet prioritas kosong + backup berisi → dihentikan "
              "tanpa fallback diam-diam",
              "Sheet 'REKAP MENTAH'" in str(e)
              and "tidak menghasilkan baris" in str(e))

    # ------------------------------------------------------------
    # v3.23.33 — AUDIT FIX: filter nama sheet 'LALU' (parity jalur
    # folder v3.9.42). Dulu mode file membaca SEMUA sheet ber-schema —
    # sheet 'SO BULAN LALU' (data bulan lalu) bisa masuk Saldo SO
    # BERJALAN senyap, hal yang di jalur folder di-skip.
    # ------------------------------------------------------------
    # B20: mode berjalan + workbook HANYA ber-sheet 'LALU' ber-schema
    # → RuntimeError JUJUR (bukan data bulan lalu bocor senyap)
    fpath_lalu_only = str(tmpdir / "lalu_only" / "HANYA LALU.xlsx")
    write_rekap_workbook(fpath_lalu_only, sheet_name="SO BULAN LALU")
    buf_l = io.StringIO()
    try:
        with redirect_stdout(buf_l):
            fn_rekap_mentah_file(fpath_lalu_only, "berjalan",
                                 jenis_filter=jf)
        check("B20/fix: mode berjalan + workbook hanya sheet 'LALU' "
              "ber-schema → RuntimeError (data bulan lalu TIDAK bocor "
              "senyap)",
              False, "tidak raise")
    except RuntimeError as e:
        check("B20/fix: mode berjalan + workbook hanya sheet 'LALU' "
              "ber-schema → RuntimeError (data bulan lalu TIDAK bocor "
              "senyap; pesan menyebut sheet di-skip)",
              "Tidak ada sheet ber-schema" in str(e)
              and "SO BULAN LALU" in str(e)
              and "filter bulan" in str(e))
    # B21: prio 'REKAP MENTAH' + sheet 'LALU' ber-schema → prio tetap
    # menang (sheet LALU tidak ikut; sheet prio tidak terfilter nama)
    fpath_mix = str(tmpdir / "mix" / "MIX.xlsx")
    write_rekap_workbook(fpath_mix, sheet_name="SO BULAN LALU")
    # tambah sheet 'REKAP MENTAH' ber-schema ke workbook yang sama
    _wb_mix = openpyxl.load_workbook(fpath_mix)
    _ws_prio = _wb_mix.create_sheet("REKAP MENTAH")
    for i, h in enumerate(HDR_41, 1):
        _ws_prio.cell(row=1, column=i, value=h)
    for r_i, row in enumerate(_rekap_rows(), 2):
        for c_i, v in enumerate(row, 1):
            _ws_prio.cell(row=r_i, column=c_i, value=v)
    _wb_mix.save(fpath_mix)
    _wb_mix.close()
    buf_m = io.StringIO()
    with redirect_stdout(buf_m):
        out_mix = fn_rekap_mentah_file(fpath_mix, "berjalan",
                                       jenis_filter=jf)
    check("B21/fix: sheet prio 'REKAP MENTAH' + 'SO BULAN LALU' → data "
          "dari sheet PRIO (jumlah eksak; LALU tidak dijumlah)",
          len(out_mix) == _expected_long_rows()
          and sorted(out_mix["NAMA RESTO"].unique()) == sorted(_RESTOS),
          f"rows={len(out_mix)}")
    # B22: mode lalu (panggilan langsung) → hanya sheet ber-nama 'LALU'
    # yang dibaca (parity _read_combined_rekap: fallback lalu = HANYA
    # 'LALU'); Attribute negatif 25..31
    fpath_lalu = str(tmpdir / "lalu_mode" / "MODE LALU.xlsx")
    write_rekap_workbook(fpath_lalu, sheet_name="REKAP BERJALAN X")
    _wb_l2 = openpyxl.load_workbook(fpath_lalu)
    _ws_l2 = _wb_l2.create_sheet("REKAP LALU")
    for i, h in enumerate(HDR_41, 1):
        _ws_l2.cell(row=1, column=i, value=h)
    for r_i, row in enumerate(_rekap_rows(), 2):
        for c_i, v in enumerate(row, 1):
            _ws_l2.cell(row=r_i, column=c_i, value=v)
    _wb_l2.save(fpath_lalu)
    _wb_l2.close()
    buf_l2 = io.StringIO()
    with redirect_stdout(buf_l2):
        out_lalu = fn_rekap_mentah_file(fpath_lalu, "lalu",
                                        jenis_filter=jf)
    _attrs = set(out_lalu["Attribute"].dropna().astype(int).tolist())
    check("B22/fix: mode lalu → HANYA sheet 'LALU' dibaca (sheet "
          "non-LALU di-skip; Attribute negatif 25..31)",
          len(out_lalu) > 0
          and _attrs and all(-31 <= a <= -25 for a in _attrs)
          and "non-'LALU' di-skip" in buf_l2.getvalue(),
          f"rows={len(out_lalu)} attrs={sorted(_attrs)[:3]}…")
    # B23: raw=None pasca _promote_at (calamine) — tanpa exception +
    # hasil identik jalur openpyxl (regresi memori v3.23.33)
    out_3 = fn_rekap_mentah_file(fpath, "berjalan", jenis_filter=jf)
    check("B23/fix: baca ulang pasca-fix memori (raw=None) → hasil "
          "identik",
          out.reset_index(drop=True).equals(
              out_3.reset_index(drop=True)))

    # ================================================================
    print("\n[§C] query_full_rekap_mentah_so — dispatch folder XOR file")
    # ================================================================
    # Skenario ② — mode folder: perilaku lama (folder dibaca)
    pc_f = write_config_json(str(tmpdir / "cfg_c_folder.json"), str(root),
                             mode="folder")
    buf = io.StringIO()
    with redirect_stdout(buf):
        q_folder = query_full_rekap_mentah_so(Config(pc_f))
    log_f = buf.getvalue()
    resto_f = sorted(q_folder["NAMA RESTO"].unique())
    # folder berjalan = FOLDERX.xlsx (2 barang × 2 jenis × 5 hari = 20
    # baris) + lalu MLGPAR.xlsx (2 barang × SO × 7 hari = 14 baris)
    check("C1/②: mode FOLDER → data dari folder Deviasi Weekly (resto "
          "FOLDERX dari nama file) + lalu",
          "FOLDERX" in resto_f and len(q_folder) == 20 + 14,
          f"resto={resto_f} rows={len(q_folder)}")
    check("C2: mode FOLDER tercatat di log proses (SUMBER = FOLDER)",
          "SUMBER = FOLDER" in log_f and "1. DEVIASI WEEKLY" in log_f)
    # Skenario ③ — mode file: data dari file terpilih
    pc_file = write_config_json(str(tmpdir / "cfg_c_file.json"),
                                str(root), mode="file", sfile=fpath)
    buf = io.StringIO()
    with redirect_stdout(buf):
        q_file = query_full_rekap_mentah_so(Config(pc_file))
    log_i = buf.getvalue()
    resto_i = sorted(q_file["NAMA RESTO"].unique())
    # file terpilih = 3 resto kolom; lalu file bernama MLGPAR.xlsx →
    # baris lalu ber-resto MLGPAR (dibuktikan lewat Tanggal negatif C7)
    n_lalu = 2 * 7   # lalu: 2 barang × 1 JENIS SO × 7 hari (25..31)
    check("C3/③: mode FILE → data dari workbook terpilih (3 resto "
          "kolom) + baris lalu",
          resto_i == sorted(_RESTOS)
          and len(q_file) == _expected_long_rows() + n_lalu,
          f"resto={resto_i} rows={len(q_file)}")
    check("C4: mode FILE tercatat di log proses (SUMBER = FILE + nama "
          "file)",
          "SUMBER = FILE" in log_i and nama_file_user in log_i)
    # Skenario ⑯ — TIDAK PERNAH dua sumber (folder berisi data FOLDERX
    # tapi mode file → FOLDERX lenyap)
    check("C5/⑯: XOR — mode file: folder berjalan TIDAK ikut dibaca "
          "(FOLDERX lenyap)",
          "FOLDERX" not in resto_i,
          f"resto={resto_i}")
    # bukti jumlah eksak: file + lalu saja, TANPA tambahan folder
    check("C6/⑯(bukti-jumlah): jumlah baris persis = file-terpilih "
          f"({_expected_long_rows()}) + lalu ({n_lalu}) — TANPA "
          "tambahan folder",
          len(q_file) == _expected_long_rows() + n_lalu,
          f"{len(q_file)} == {_expected_long_rows()} + {n_lalu}")
    # Skenario ⑮ — RekapLalu SELALU folder (kedua mode baca folder lalu)
    tgl_neg = sorted(int(t) for t in q_file["Tanggal"].unique() if t < 0)
    check("C7/⑮: RekapLalu tetap FOLDER di kedua mode (hari 25..31 "
          "dinegasikan hadir di mode file)",
          tgl_neg == list(range(-31, -24)), f"neg={tgl_neg}")
    tgl_neg_f = sorted(int(t) for t in q_folder["Tanggal"].unique() if t < 0)
    check("C8/⑮: RekapLalu tetap FOLDER di mode folder (paritas)",
          tgl_neg_f == list(range(-31, -24)))
    # Skenario ④ di level query — path kosong → RuntimeError (no fallback)
    pc_kosong = write_config_json(str(tmpdir / "cfg_c_kosong.json"),
                                  str(root), mode="file", sfile="")
    try:
        with redirect_stdout(io.StringIO()):
            query_full_rekap_mentah_so(Config(pc_kosong))
        check("C9/④: query mode file + path kosong → RuntimeError "
              "(TANPA fallback senyap ke folder)", False, "tidak raise")
    except RuntimeError as e:
        check("C9/④: query mode file + path kosong → RuntimeError "
              "(TANPA fallback senyap ke folder)",
              "belum diisi" in str(e))
    # Skenario ⑤ di level query — file hilang → RuntimeError
    pc_hilang = write_config_json(str(tmpdir / "cfg_c_hilang.json"),
                                  str(root), mode="file",
                                  sfile=str(tmpdir / "hilang.xlsx"))
    try:
        with redirect_stdout(io.StringIO()):
            query_full_rekap_mentah_so(Config(pc_hilang))
        check("C10/⑤: query mode file + file hilang → RuntimeError "
              "(TANPA fallback)", False, "tidak raise")
    except RuntimeError:
        check("C10/⑤: query mode file + file hilang → RuntimeError "
              "(TANPA fallback)", True)
    # tanpa key → query = mode folder (default; paritas output)
    pc_def = write_config_json(str(tmpdir / "cfg_c_default.json"),
                               str(root))
    with redirect_stdout(io.StringIO()):
        q_def = query_full_rekap_mentah_so(Config(pc_def))
    check("C11/①: query TANPA key → identik mode folder eksplisit "
          "(paritas penuh)",
          q_def.reset_index(drop=True).equals(
              q_folder.reset_index(drop=True)))
    # output kolom akhir kontrak lama
    check("C12: kolom output query == kontrak lama (NAMA RESTO, Nama "
          "Barang, JENIS, Tanggal, Value, SATUAN, SOURCE DATA, "
          "KATEGORI)",
          list(q_file.columns) == ["NAMA RESTO", "Nama Barang", "JENIS",
                                   "Tanggal", "Value", "SATUAN",
                                   "SOURCE DATA", "KATEGORI"],
          str(list(q_file.columns)))

    # ================================================================
    print("\n[§D] refresh_sources — sumber file terpilih")
    # ================================================================
    from src.ui_qt.refresh_sources import scan_source_entries

    class _CfgRS:
        def __init__(self, mode, sfile):
            self.RootPath = str(root)
            self.Folders = {"RekapBerjalan": "1. DEVIASI WEEKLY",
                            "RekapLalu": "1.12 Rekap Mentah Bulan Lalu"}
            self.SaldoSOSourceMode = mode
            self.SaldoSORekapFile = sfile

    # Skenario ⑳ — mode folder: TIDAK ada baris Saldo SO (perilaku lama)
    e_folder = scan_source_entries(_CfgRS("folder", fpath), None)
    check("D1/⑳: mode folder → TIDAK ada baris 'Saldo SO · File Rekap "
          "Mentah' (perilaku lama utuh)",
          not any(e["label"].startswith("Saldo SO") for e in e_folder),
          f"{len(e_folder)} baris folder")
    # file terpilih DI DALAM RootPath → dedup (tidak dobel)
    e_inroot = scan_source_entries(_CfgRS("file", fpath), None)
    n_fpath = sum(1 for e in e_inroot if e.get("path") == fpath)
    check("D2: file terpilih DI DALAM RootPath → TIDAK diduplikasi "
          "(sudah terdaftar lewat baris RootPath; 1 baris saja)",
          n_fpath == 1 and not any(
              e["label"].startswith("Saldo SO") and e.get("path") == fpath
              for e in e_inroot),
          f"n={n_fpath}")
    # file terpilih DI LUAR folder manapun → baris khusus muncul
    f_luar = str(tmpdir / "luar" / "REKAP LAIN.xlsx")
    write_rekap_workbook(f_luar)
    e_luar = scan_source_entries(_CfgRS("file", f_luar), None)
    m_luar = [e for e in e_luar if e["label"].startswith("Saldo SO")]
    check("D3: file terpilih DI LUAR folder sumber → baris khusus "
          "'Saldo SO · File Rekap Mentah' muncul (path + mtime + size)",
          len(m_luar) == 1 and m_luar[0]["path"] == f_luar
          and not m_luar[0].get("missing") and m_luar[0]["size"] > 0)
    # flag 'berubah sejak run terakhir'
    e_chg = scan_source_entries(_CfgRS("file", f_luar), time.time() - 60)
    m_chg = next(e for e in e_chg
                 if e["label"].startswith("Saldo SO"))
    check("D4: baris file terpilih menandai 'berubah' (mtime > "
          "last_run_at) — default tercentang di dialog",
          m_chg["changed"] is True)
    # file hilang → baris missing (merah, tak bisa diceklis)
    e_miss = scan_source_entries(
        _CfgRS("file", str(tmpdir / "hilang.xlsx")), None)
    m_miss = [e for e in e_miss if e["label"].startswith("Saldo SO")]
    check("D5: file terpilih HILANG → baris placeholder 'missing' "
          "(parity 2f-06)",
          len(m_miss) == 1 and m_miss[0].get("missing") is True)
    # path kosong → baris missing
    e_kosong = scan_source_entries(_CfgRS("file", ""), None)
    m_kosong = [e for e in e_kosong if e["label"].startswith("Saldo SO")]
    check("D6: mode file + path kosong → baris placeholder 'missing'",
          len(m_kosong) == 1 and m_kosong[0].get("missing") is True)
    # Skenario ⑲ — Refresh Terpilih meng-invalidasi cache file terpilih
    from src.pipeline.helpers import (fn_buka_sheet,  # noqa: I001
                                      read_cache_invalidate,
                                      read_cache_stats)
    _ = fn_buka_sheet(f_luar, "REKAP MENTAH", raw=True)  # isi cache
    n_before = read_cache_stats()[0]
    n_drop = read_cache_invalidate([f_luar])
    n_after = read_cache_stats()[0]
    check("D7/⑲: read_cache_invalidate(path file terpilih) membuang "
          "entry cache-nya (Refresh Terpilih bekerja)",
          n_before >= 1 and n_drop >= 1 and n_after == n_before - n_drop,
          f"before={n_before} drop={n_drop} after={n_after}")
    # D8 (v3.23.33 AUDIT FIX): info bar dialog membedakan FILE Saldo SO
    # hilang vs FOLDER hilang (dulu semua baris missing dilabeli "folder
    # hilang" — menyesatkan utk baris file).
    from PySide6.QtWidgets import QApplication as _QApp
    if _QApp.instance() is None:
        _QApp(sys.argv[:1])
    from src.ui_qt.refresh_sources import RefreshSourcesDialog

    class _CfgD8:
        RootPath = str(tmpdir / "root_d8_tidak_ada")   # folder hilang
        Folders: ClassVar[dict] = {
            "RekapBerjalan": "1. DEVIASI WEEKLY"}
        SaldoSOSourceMode = "file"
        SaldoSORekapFile = str(tmpdir / "hilang_d8.xlsx")  # file hilang

    _dlg = RefreshSourcesDialog(None, _CfgD8, None)
    _txt_d8 = _dlg._info.text()
    check("D8/fix: info bar akurat — 'folder hilang' + 'file Saldo SO "
          "hilang' dibedakan (bukan semua 'folder hilang')",
          "folder hilang" in _txt_d8
          and "file Saldo SO hilang" in _txt_d8
          and _txt_d8.count("hilang") >= 2,
          f"info={_txt_d8!r}")
    _dlg.close()
    _dlg.deleteLater()

    # ================================================================
    print("\n[§E] UI — kartu Sumber Pengambilan Saldo SO (offscreen)")
    # ================================================================
    import src.ui.followup as _fu  # noqa: I001
    import src.business.followup as _bfu
    _orig_fu_base = _fu._BASE
    _orig_bfu_base = _bfu._BASE
    _fu._BASE = tmpdir          # isolasi store followup (pola layout)
    _bfu._BASE = tmpdir
    import src.ui_qt.views.config_view as _cvmod
    _orig_cfg_path = _cvmod.config_path
    _orig_info = _cvmod.info_box
    _orig_warn = _cvmod.warn_box
    _orig_ask = _cvmod.ask_yes_no
    _boxes: list[tuple] = []
    _cvmod.info_box = lambda *a, **k: _boxes.append(("info", a))
    _cvmod.warn_box = lambda *a, **k: _boxes.append(("warn", a))
    _cvmod.ask_yes_no = lambda *a, **k: (_boxes.append(("ask", a)), True)[1]

    from PySide6.QtCore import QTimer  # noqa: I001
    from PySide6.QtWidgets import QApplication
    from src.ui_qt.state import AppContext
    from src.ui_qt.views.config_view import ConfigViewQt

    if QApplication.instance() is None:
        QApplication(sys.argv[:1])
    ui_cfg = str(tmpdir / "ui_config.json")
    write_config_json(ui_cfg, str(root))
    _cvmod.config_path = lambda: Path(ui_cfg)
    try:
        ctx = AppContext(Config(ui_cfg))
        cv = ConfigViewQt(ctx)

        def _spin(ms: int = 20):
            from PySide6.QtCore import QEventLoop
            loop = QEventLoop()
            QTimer.singleShot(ms, loop.quit)
            loop.exec()

        _spin(60)
        # default tanpa key → radio Folder terpilih + kontrol file mati
        check("E1/①: UI default (tanpa key) → radio FOLDER aktif + "
              "kontrol file DISABLED + label mode folder",
              cv._rb_saldo_folder.isChecked()
              and not cv._rb_saldo_file.isChecked()
              and not cv._ed_saldo_file.isEnabled()
              and not cv._btn_saldo_browse.isEnabled()
              and "FOLDER" in cv._lbl_saldo_folder.text())
        # alihkan ke mode File → kontrol hidup; label arahan muncul
        cv._rb_saldo_file.setChecked(True)
        _spin(30)
        check("E2: alih ke mode FILE → kontrol path + Browse ENABLED; "
              "label validasi memberi arahan (path belum diisi)",
              cv._ed_saldo_file.isEnabled()
              and cv._btn_saldo_browse.isEnabled()
              and "belum diisi" in cv._lbl_saldo_file.text())
        # isi path file valid → label ✓ nama + lokasi
        cv._ed_saldo_file.setText(fpath)
        _spin(30)
        check("E3: path file VALID → label ✓ (nama file + folder + "
              "ukuran)",
              cv._lbl_saldo_file.text().startswith("✓")
              and nama_file_user in cv._lbl_saldo_file.text()
              and "divalidasi saat Proses" in cv._lbl_saldo_file.text())
        # path file hilang → label ✗ jelas
        cv._ed_saldo_file.setText(str(tmpdir / "hilang.xlsx"))
        _spin(30)
        check("E4: path file HILANG → label ✗ 'TIDAK ditemukan' (tanpa "
              "fallback)",
              cv._lbl_saldo_file.text().startswith("✗")
              and "TIDAK ditemukan" in cv._lbl_saldo_file.text())
        # simpan (path valid) → config.json berisi key baru
        cv._ed_saldo_file.setText(fpath)
        _boxes.clear()
        cv._save()
        _spin(30)
        _saved = json.loads(Path(ui_cfg).read_text(encoding="utf-8"))
        check("E5/⑱: 💾 Simpan Config → config.json persist "
              "'SaldoSOSourceMode'='file' + 'SaldoSORekapFile'",
              _saved.get("SaldoSOSourceMode") == "file"
              and _saved.get("SaldoSORekapFile") == fpath
              and any(k[0] == "info" for k in _boxes))
        # Skenario ⑰ — Reload Config memulihkan radio + path dari json
        _d = json.loads(Path(ui_cfg).read_text(encoding="utf-8"))
        _d["SaldoSOSourceMode"] = "folder"
        Path(ui_cfg).write_text(json.dumps(_d), encoding="utf-8")
        cv._rb_saldo_file.setChecked(True)      # kacau form dulu
        cv._ed_saldo_file.setText("")
        cv._load_current()
        _spin(30)
        check("E6/⑰: ↻ Reload Config → radio + path dipulihkan dari "
              "config.json (mode folder; path file TIDAK hilang)",
              cv._rb_saldo_folder.isChecked()
              and cv._ed_saldo_file.text() == fpath)
        # mode file + path kosong → simpan DITOLAK (warn, json tak
        # berubah)
        cv._rb_saldo_file.setChecked(True)
        cv._ed_saldo_file.setText("")
        _boxes.clear()
        cv._save()
        _spin(30)
        _saved2 = json.loads(Path(ui_cfg).read_text(encoding="utf-8"))
        check("E7/④(UI): simpan mode file + path KOSONG → DITOLAK "
              "(peringatan; config.json TIDAK berubah)",
              any(k[0] == "warn" for k in _boxes)
              and _saved2.get("SaldoSOSourceMode") == "folder"
              and _saved2.get("SaldoSORekapFile") == fpath)
        # mode file + file hilang + jawab BATAL → tidak disimpan
        cv._ed_saldo_file.setText(str(tmpdir / "hilang.xlsx"))
        _boxes.clear()
        _cvmod.ask_yes_no = lambda *a, **k: (_boxes.append(("ask", a)),
                                             False)[1]
        cv._save()
        _spin(30)
        _saved3 = json.loads(Path(ui_cfg).read_text(encoding="utf-8"))
        check("E8/⑤(UI): simpan mode file + file HILANG + BATAL → "
              "tidak disimpan (konfirmasi jujur)",
              any(k[0] == "ask" for k in _boxes)
              and _saved3.get("SaldoSOSourceMode") == "folder")
        # jawab SETUJU → tersimpan (jujur — pipeline akan error jelas)
        _boxes.clear()
        _cvmod.ask_yes_no = lambda *a, **k: (_boxes.append(("ask", a)),
                                             True)[1]
        cv._save()
        _spin(30)
        _saved4 = json.loads(Path(ui_cfg).read_text(encoding="utf-8"))
        check("E9: mode file + file hilang + SETUJU → tersimpan (path "
              "dipertahankan; pipeline nanti error jelas)",
              _saved4.get("SaldoSOSourceMode") == "file"
              and _saved4.get("SaldoSORekapFile") == str(tmpdir
                                                         / "hilang.xlsx"))
        # kembali ke mode folder + path valid → path TIDAK dihapus
        cv._rb_saldo_folder.setChecked(True)
        cv._ed_saldo_file.setText(fpath)
        _boxes.clear()
        cv._save()
        _spin(30)
        _saved5 = json.loads(Path(ui_cfg).read_text(encoding="utf-8"))
        check("E10: mode folder + path tersisa → path TETAP disimpan "
              "(bisa dipakai lagi saat beralih kembali; label 'tidak "
              "aktif di mode Folder')",
              _saved5.get("SaldoSOSourceMode") == "folder"
              and _saved5.get("SaldoSORekapFile") == fpath
              and "tidak aktif" in cv._lbl_saldo_file.text())
        # Skenario ⑱ — restart: AppContext+ConfigViewQt BARU membaca
        # config.json yang sama → state sesuai (persist lintas restart)
        cv2 = ConfigViewQt(AppContext(Config(ui_cfg)))
        _spin(60)
        check("E11/⑱: restart (view BARU baca config.json sama) → "
              "state dipulihkan (radio folder + path file)",
              cv2._rb_saldo_folder.isChecked()
              and cv2._ed_saldo_file.text() == fpath
              and not cv2._ed_saldo_file.isEnabled())
        # tunggu worker kategori latar selesai (tanpa leak saat exit)
        _t0 = time.monotonic()
        while ((getattr(cv, "_worker", None) is not None
                or getattr(cv2, "_worker", None) is not None)
               and time.monotonic() - _t0 < 10):
            _spin(50)
        check("E12: worker latar kategori selesai (tanpa leak saat "
              "exit)",
              getattr(cv, "_worker", None) is None
              and getattr(cv2, "_worker", None) is None)
        cv2.deleteLater()
        cv.deleteLater()
    finally:
        _cvmod.config_path = _orig_cfg_path
        _cvmod.info_box = _orig_info
        _cvmod.warn_box = _orig_warn
        _cvmod.ask_yes_no = _orig_ask
        _fu._BASE = _orig_fu_base
        _bfu._BASE = _orig_bfu_base

    # ================================================================
    print("\n[§F] PARITY — jalur folder (lama) vs jalur file (baru)")
    # ================================================================
    # data logis IDENTIK ditulis dua cara: (a) per-resto file di folder
    # (jalur lama), (b) satu workbook gabungan 41 kolom (jalur file).
    par_root = tmpdir / "parity"
    (par_root / "folder").mkdir(parents=True)
    for resto in _RESTOS:
        write_per_resto_file(
            str(par_root / "folder" / f"{resto}.xlsx"), resto,
            jenis_all=_JENIS_ALL, day_fn=_day_qty)
    par_file = str(par_root / "gabungan" / nama_file_user)
    # baris gabungan harus persis baris per-resto (resto di kolom)
    _rows = []
    for resto in _RESTOS:
        for barang, satuan in _BARANGS:
            for jenis in _JENIS_ALL:
                qty = {d: _day_qty(jenis, d) for d in range(1, 32)}
                _rows.append(
                    [f"KAT-{resto[:3]}", "input so harian", jenis, "OK",
                     barang, "ket sintetis", "penyebab sintetis", satuan]
                    + [qty[d] for d in range(1, 32)] + [resto, "TEGAR"])
    write_rekap_workbook(par_file, rows=_rows)

    from src.pipeline.fn_rekap_mentah import fn_rekap_mentah
    old = fn_rekap_mentah(str(par_root / "folder"), "berjalan",
                          jenis_filter=jf)
    new = fn_rekap_mentah_file(par_file, "berjalan", jenis_filter=jf)
    # kolom identik
    check("F1: parity KOLOM — jalur folder (lama) vs file (baru) "
          "menghasilkan kolom identik",
          list(old.columns) == list(new.columns),
          f"old={list(old.columns)} new={list(new.columns)}")
    # jumlah baris identik
    check("F2: parity JUMLAH BARIS — identik",
          len(old) == len(new) == _expected_long_rows(),
          f"old={len(old)} new={len(new)}")
    # isi identik semua dimensi (urutan baris antar-jalur boleh beda —
    # bandingkan sebagai multiset baris ternormalisasi)
    def _norm(df):
        d = df.copy()
        for c in d.columns:
            d[c] = d[c].astype(str)
        return sorted(map(tuple, d.itertuples(index=False, name=None)))
    check("F3: parity ISI semua dimensi (multiset baris ternormalisasi "
          "identik — resto/barang/jenis/hari/nilai/satuan/kategori)",
          _norm(old) == _norm(new),
          f"old={len(_norm(old))} new={len(_norm(new))}")
    # level query penuh: query(mode folder, lalu kosong) ==
    # query(mode file, lalu kosong) — config ditulis MANUAL karena
    # folder berjalan parity bernama 'folder' (bukan default app)
    par_lalu = par_root / "lalu_kosong"
    par_lalu.mkdir(parents=True)
    pq_old = str(par_root / "cfg_old.json")
    pq_new = str(par_root / "cfg_new.json")
    _base = {"RootPath": str(par_root),
             "Folders": {"RekapBerjalan": "folder",
                         "RekapLalu": "lalu_kosong"},
             "Sheets": {}}
    with open(pq_old, "w", encoding="utf-8") as f:
        json.dump({**_base, "SaldoSOSourceMode": "folder"}, f)
    with open(pq_new, "w", encoding="utf-8") as f:
        json.dump({**_base, "SaldoSOSourceMode": "file",
                   "SaldoSORekapFile": par_file}, f)
    with redirect_stdout(io.StringIO()):
        q_old = query_full_rekap_mentah_so(Config(pq_old))
        q_new = query_full_rekap_mentah_so(
            Config(pq_new), expected_period=(2026, 12)
        )
    # URUTAN BARIS antar-jalur memang berbeda BY DESIGN (folder urut
    # nama file per-resto; file urut baris workbook) — paritas DIUKUR
    # pada SEMANTIK: kolom + dtype + multiset baris + jumlah.
    _cols_eq = list(q_old.columns) == list(q_new.columns)
    _dtypes_eq = [str(d) for d in q_old.dtypes] == [str(d) for d in q_new.dtypes]
    check("F4: parity QUERY PENUH — output query_full_rekap_mentah_so "
          "folder vs file identik (kolom + dtype + multiset baris + "
          "jumlah; urutan baris antar-jalur memang beda by-design: "
          "folder urut nama file, file urut baris workbook)",
          _cols_eq and _dtypes_eq and _norm(q_old) == _norm(q_new)
          and len(q_old) == len(q_new) == _expected_long_rows(),
          f"old={len(q_old)} new={len(q_new)} cols_eq={_cols_eq} "
          f"dtypes_eq={_dtypes_eq}")

    # ================================================================
    print("\n[§G] Label NAMA RESTO kanonis setelah pencocokan lintas sumber")
    # ================================================================
    # Reproduksi format sumber file pilihan dan format prefiks bertingkat:
    # nilai mentah "B.1.003.JBGHAS" harus menjadi label "JBGHAS", sama
    # seperti "B.1001.MLGPAR" → "MLGPAR" dan "1234.CKGPAH" → "CKGPAH".
    from_rekap = pd.DataFrame({
        "NAMA RESTO": [
            "B.1.003.JBGHAS",
            "B.1001.MLGPAR",
            "1234.CKGPAH",
            "B.1002.BDGSEK",
            None,
        ]
    })
    from_other_source = pd.DataFrame({
        "NAMA RESTO": ["JBGHAS", "MLGPAR", "CKGPAH", "BDGSEK"]
    })
    resto_reps = _pair_key_reps(
        [from_rekap, from_other_source],
        "NAMA RESTO",
        norm_nama_resto_key_series,
        representative_series_fn=norm_nama_resto_key_series,
    )
    aliases = pd.Series([
        "B.1.003.JBGHAS", "JBGHAS",
        "B.1001.MLGPAR", "MLGPAR",
        "1234.CKGPAH", "CKGPAH",
        "B.1002.BDGSEK", "BDGSEK",
    ])
    alias_labels = norm_nama_resto_key_series(aliases).map(resto_reps)
    expected_labels = [
        "JBGHAS", "JBGHAS", "MLGPAR", "MLGPAR",
        "CKGPAH", "CKGPAH", "BDGSEK", "BDGSEK",
    ]
    check(
        "G1: alias resto ber-prefiks/bertingkat menjadi kode akhir "
        "(termasuk B.1.003.JBGHAS → JBGHAS)",
        alias_labels.tolist() == expected_labels,
        f"hasil={alias_labels.tolist()}",
    )
    check(
        "G2: label hasil normalisasi konsisten untuk resto yang sudah "
        "berupa kode polos",
        all(
            len(label) == 6 and label.isalpha() and label.isupper()
            for label in alias_labels.tolist()
        ),
        f"label={alias_labels.tolist()}",
    )
    null_key = norm_nama_resto_key_series(pd.Series([None])).iloc[0]
    null_label = pd.Series([null_key]).map(resto_reps).iloc[0]
    check(
        "G3: NAMA RESTO null tetap null (tidak berubah menjadi sentinel)",
        pd.isna(null_label),
        f"label_null={null_label!r}",
    )

    # Kontrak default _pair_key_reps untuk Nama Barang harus tetap sama:
    # tidak diberi representative_series_fn → ejaan mentah prioritas
    # tetap dipertahankan, agar perbaikan label resto tidak mengubah nama
    # barang yang terlihat.
    barang_raw = "Gula  Pasir (V.20)"
    barang_frame = pd.DataFrame({"Nama Barang": [barang_raw]})
    barang_reps = _pair_key_reps(
        [barang_frame], "Nama Barang", norm_nama_barang_key_series
    )
    barang_key = norm_nama_barang_key_series(
        pd.Series([barang_raw])
    ).iloc[0]
    check(
        "G4: label Nama Barang tetap mempertahankan ejaan mentah (default "
        "helper tidak berubah)",
        barang_reps.get(barang_key) == barang_raw,
        f"label={barang_reps.get(barang_key)!r}",
    )

    # ================================================================
    print("\n" + "=" * 64)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL "
          f"({time.monotonic() - t_start:.0f}s)")
    if _FAIL:
        print("  GAGAL:")
        for f in _FAILS:
            print(f"   - {f}")
        print("  ADA KEGAGALAN — perbaiki sebelum rilis ✗")
        return 1
    print("  SEMUA TES SUMBER SALDO SO LULUS ✓")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        print("\n  TEST CRASH — FAIL")
        raise SystemExit(2)
