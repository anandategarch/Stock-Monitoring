"""
export_sheets.py — Pembangun sheet export Excel (dipanggil UI di thread
worker; pure pandas + openpyxl — import openpyxl LAZY per-fungsi).

1. build_selisih_export_df / write_selisih_sheet → sheet "Selisih IN
   per Resto": Resto · Tanggal · Nama Barang · Kategori · Satuan ·
   Hasil SO · COM (tepat kanan Hasil SO) · Sheet Barang Masuk ·
   Kiriman HO (42.05) · Kiriman Supplier (32.24) · Pembelian by Resto
   (99.01) · Selisih; v3.14 urut DEFAULT Resto → Nama Barang →
   Tanggal KRONOLOGIS (bulan lalu 25•..31• lalu 1..) — sort_mode
   "resto_tanggal_barang" = urut lama Resto → Tanggal → Nama Barang;
   audit_cols opsional ("Hasil Audit" · "Saldo" · "Catatan Audit")
   setelah Selisih.
2. add_pivot_sheet → sheet "PIVOT" mirror tab "Mutasi Barang - New"
   milik user — page-filter (All), header tanggal −25..−31 lalu 1..31
   kronologis, Sum of NILAI + conditional formatting persis file user
   (p7 1.SO naik → bold hijau · p6 3.DEVIASI → border bawah · p5
   7.Selisih IN ≠ 0 → bold merah + fill FFC9C9 · p4 sel 0 → font
   putih · p3 5.BARANG MASUK → font hijau C6EFCE · p2 4.IN → font
   kuning FFEB9C · p1 tanggal < 0 → bold + fill biru muda);
   should_cancel dicek per-baris → ExportCancelled.
3. write_pivot_display_sheet → matrix pivot SESUAI TAMPILAN (minus =
   font merah per cell, 0 = font putih).
4. write_table_display_sheet → writer generik "sesuai tampilan" utk
   tab 📋 Laporan Deviasi (mode ⚖ Komparasi · 🚨 Anomali COM (H) ·
   💰 Nominal (H)).
"""
import math
import os
import tempfile
from collections.abc import Callable

import numpy as np
import pandas as pd

from .keterangan_selisih import KOLOM_KETERANGAN

# Urutan metric — identik pivot_view.METRICS (satu sumber kebenaran)
from .pivot_engine import (
    PivotEngineMixin as PivotTableView,  # v3.23.0 — DECOUPLING P1 (alias verbatim: isi file tak berubah)
)
from .satuan_besar import KOLOM_RASIO_SATUAN, KOLOM_SATUAN_BESAR


class ExportCancelled(RuntimeError):
    """v3.9.72 — FIX 8 (audit UX 2-c): export DIBATALKAN user (tombol
    ⏹ / Esc saat overlay export aktif). RuntimeError jinak — jalur
    on_error app._export_excel memetakan ke pesan status "Export
    dibatalkan" (bukan dialog error); file tujuan tak pernah tersentuh
    (tmp dibuang oleh finally FIX 6a-02)."""


# Urutan metric — identik pivot_view.METRICS (satu sumber kebenaran).
# v3.9.72 — FIX integrasi: baris ini terhapus saat penyisipan class
# ExportCancelled di atas (NameError METRICS di build_pivot_matrix) —
# dipulihkan PERSIS seperti sebelumnya.
METRICS = list(PivotTableView.METRICS)


# Warna CF — dibaca dari dxf file "Mutasi Barang - New - Copy.xlsx"
C_SO_GREEN = "FF00B050"      # dxf14: bold + hijau
C_SELISIH_RED = "FFFF0000"   # dxf12: bold + merah
C_SELISIH_FILL = "FFFFC9C9"
C_WHITE = "FFFFFFFF"         # dxf11: font putih (nol disembunyikan)
C_IN_FONT = "FF9C5700"       # dxf9: 4.IN
C_IN_FILL = "FFFFEB9C"
C_BM_FONT = "FF006100"       # dxf10: 5.BARANG MASUK
C_BM_FILL = "FFC6EFCE"
C_HDR_FILL = "FFB4C6E7"      # dxf8: theme8 tint 0.6 (header tgl bulan lalu)

# Kolom export Selisih IN per resto (nama PERSIS permintaan user v3.8)
# v3.11 — "COM" jadi kolom INTI tepat di kanan "Hasil SO" (user:
# "Kolom COM pindah disebelah kanan Hasil SO ... terutama pada hasil
# export file excel nya") — paritas urutan tabel UI; NaN (SO belum
# direkam/basis tak ada) → sel KOSONG konsisten "Hasil SO".
SELISIH_EXPORT_COLUMNS = [
    "Resto", "Tanggal", "Nama Barang", "Kategori", "Satuan", "Hasil SO",
    "COM",
    "Sheet Barang Masuk", "Kiriman HO", "Kiriman Supplier",
    "Pembelian by Resto", "Selisih",
    # v3.23.42 — kolom presentasi konversi kemasan besar (TEKS —
    # judul PERSIS kolom UI; nilai = string yg sama persis dgn yang
    # tampil di tabel — diambil LANGSUNG dari kolom base engine).
    "Selisih IN (Satuan Besar)",
    # v3.23.43 — kolom presentasi "Rasio Satuan" (task §3): rasio
    # kemasan yang dipakai ("1 KARTON = 5.200 GR") — di-copy dari
    # kolom base (satu sumber kebenaran: UI == Analisa == export).
    "Rasio Satuan",
    # v3.23.58 — kolom "Keterangan": diagnosis BM vs IN per baris
    # ("Belum input Barang Masuk" / "Belum Terima Gis" / "Selisih" /
    # sel kosong bila cocok) — di-copy dari kolom base (sumber
    # tunggal: UI == Analisa == export).
    "Keterangan",
]

# v3.9: kolom hasil audit OPSIONAL (ditambahkan setelah Selisih bila
# pengguna mencentangnya di dialog opsi export — sumber kolom = base)
# v3.9.30: + "PO Menunggu" (qty PO 32.43 'Menunggu diproses' per
# pasangan — penjelas deviasi murni; numerik, NaN/0 → 0.0)
# v3.9.31: nilai qty PO Menunggu TERKONVERSI ke satuan terkecil (peta
# rasio 42.05+32.24 — apple-to-apple dgn Selisih; baris tak
# terkonversi = qty satuan PO asli, penanda '*' ada di Catatan Audit)
# v3.9: kolom hasil audit OPSIONAL (ditambahkan setelah Selisih bila
# dipilih di dialog export). v3.10: + "SO Kemarin" & "COM" (basis
# selisih baru — numerik, NaN → sel kosong).
# v3.11 — "SO Kemarin" DIHAPUS & "COM" dipindah jadi kolom INTI
# (user: "hapus kolom saldo kemarin. Kolom COM pindah disebelah kanan
# Hasil SO") — keduanya keluar dari daftar opsi; "COM" kini selalu
# ikut (posisi tetap di SELISIH_EXPORT_COLUMNS di atas).
# v3.12.4 — + "Kode IT/RI" tepat setelah "PO Menunggu" (user: "Tambah
# 1 kolom di sebelah kanan PO menunggu yaitu kolom KODE IT/RI"): nomor
# dokumen penerimaan per baris ber-IN ≠ 0 (42.05 → IT.…, 32.24 →
# RI.…, 99.01 → PI.…; teks, gabung ', ' bila >1 dokumen).
AUDIT_EXPORT_COLUMNS = ["Hasil Audit", "Saldo", "Catatan Audit",
                        "PO Menunggu", "Kode IT/RI"]


# =============================================================================
# 1. REKAP SELISIH IN PER RESTO
# =============================================================================
def _num_col(f: pd.DataFrame, name: str) -> pd.Series:
    """Kolom numerik defensif — kolom hilang → Series NA (bukan scalar)."""
    if name in f.columns:
        return pd.to_numeric(f[name], errors="coerce")
    return pd.Series(pd.NA, index=f.index, dtype="Float64")


# ---------------------------------------------------------------------------
# v3.11.1 — KUNCI/LABEL TANGGAL LINTAS BULAN (audit 12-c2)
# ---------------------------------------------------------------------------
# Encoding pipeline: Tanggal negatif = HARI bulan lalu (−25 = hari 25,
# −30/−31 = penutupan). Di blok negatif, urutan NUMERIK = kronologis
# TERBALIK → filter/sort/label numerik mentah salah arah.
def tgl_chrono_key(v):
    """Kunci kronologis skalar: t=−25 → (0,25) < t=−26 → (0,26) < t=1 →
    (1,1) — identik _chrono / fn_audit _k1/_k2 (satu konvensi app)."""
    try:
        iv = int(v)
    except (TypeError, ValueError):
        return (2, str(v))
    return (0, -iv) if iv < 0 else (1, iv)


def tgl_range_mask(t: pd.Series, start: int, end: int) -> pd.Series:
    """Mask rentang tanggal KRONOLOGIS (v3.11.1 — FIX P1 audit 12-c2
    bug B1): filter numerik lama (t >= start) & (t <= end) membuat
    start=−25 (maksud user: “mulai hari 25”) membuang hari 26•..31•
    SENYAP — di blok negatif, numerik = kronologis terbalik (“start”
    berperan sebagai “end”). Bandingkan via kunci kronologis mirror
    sort fn_audit/export. NaN → False (baris tanpa tanggal dibuang —
    perilaku lama)."""
    tv = pd.to_numeric(t, errors="coerce")
    sk = tgl_chrono_key(start)
    ek = tgl_chrono_key(end)
    k1 = pd.Series(np.where(tv < 0, 0, 1), index=t.index)
    k2 = pd.Series(np.where(tv < 0, -tv, tv), index=t.index)
    ge = (k1 > sk[0]) | ((k1 == sk[0]) & (k2 >= sk[1]))
    le = (k1 < ek[0]) | ((k1 == ek[0]) & (k2 <= ek[1]))
    return ge & le


def tgl_label(v):
    """Label tanggal bulan-lalu: −25 → '25•' (positif apa adanya, NaN →
    NaN/None). Konvensi '•' = bulan lalu — mirror header sheet PIVOT
    (legend '• = bulan lalu' ditulis footer sheet selisih/audit).
    v3.11.1 — FIX P2 audit 12-c2 bug B2 (user: “tanggal TAMPILKAN urut
    yaitu 25,26 … terutama pada hasil export file excel” — angka minus
    mentah tanpa legend tak terbaca)."""
    try:
        iv = int(v)
    except (TypeError, ValueError):
        return v
    return f"{-iv}•" if iv < 0 else iv


def build_selisih_export_df(base: pd.DataFrame, tgl_start: int = 1,
                            tgl_end: int = 31,
                            audit_cols: list | None = None,
                            sort_mode: str = "resto_barang_tanggal",
                            ) -> pd.DataFrame:
    """Bangun tabel rekap Selisih IN per resto dari base (keluaran
    InSelisihView._compute_base — sudah membawa komponen 42.05/32.24/99.01).

    - Filter: rentang tanggal aktif KRONOLOGIS (default 1–31 = bulan
      berjalan saja; start negatif = hari bulan lalu — v3.11.1 FIX P1
      audit 12-c2: numerik mentah membuang 26•..31• saat start=−25).
    - Urut: v3.14 — ``sort_mode`` (user: "hasil export selisih in bisa
      gak sort by nama resto dan nama barang dan tanggal"):
      * "resto_barang_tanggal" (DEFAULT BARU): Resto → Nama Barang →
        Tanggal kronologis — paritas urutan tabel audit (baris satu
        pasangan resto×barang berkelompok, tanggal naik di dalamnya);
      * "resto_tanggal_barang" (lama): Resto → Tanggal → Nama Barang.
      Tanggal tetap KRONOLOGIS (25•, 26•, … 31•, 1, 2, … — kunci
      (0, −t) utk t<0 / (1, t) utk t≥1, mirror fn_audit _k1/_k2).
    - Hasil SO: NaN → sel kosong (tanggal tanpa SO tercatat);
      komponen IN & selisih: NaN → 0.
    - v3.9: audit_cols = subset AUDIT_EXPORT_COLUMNS → kolom tsb
      DITAMBAHKAN setelah Selisih (None/[] = tanpa audit).
      "Saldo" mengikuti nilai audit dari data PENUH (bukan rentang tampilan)
      — konsisten dgn kolom Saldo di tabel UI.
    """
    audit_cols = [c for c in (audit_cols or [])
                  if c in AUDIT_EXPORT_COLUMNS]
    empty = pd.DataFrame(columns=SELISIH_EXPORT_COLUMNS + audit_cols)
    if base is None or base.empty:
        return empty

    f = base
    # v3.11.1 — FIX P1 (audit 12-c2 B1): rentang KRONOLOGIS — numerik
    # mentah (t >= start) membuang hari 26•..31• saat start=−25.
    f = f[tgl_range_mask(f["Tanggal"], tgl_start, tgl_end)]
    if f.empty:
        return empty

    out = pd.DataFrame({
        "Resto": f["Resto"].astype(str),
        "Tanggal": pd.to_numeric(f["Tanggal"], errors="coerce")
                      .astype("Int64"),
        "Nama Barang": f["Nama Barang"].astype(str),
        # FIX R7 (audit 37-a): None/pd.NA jangan menjadi literal "None"
        # di Excel — bersihkan dgn fillna("") (astype(str) saja menulis
        # 'None'/'<NA>').
        "Kategori": (f["KATEGORI"].fillna("").astype(str)
                     if "KATEGORI" in f.columns else
                     pd.Series(["-"] * len(f), index=f.index)),
        "Satuan": (f["Satuan"].fillna("").astype(str)
                   if "Satuan" in f.columns else
                   pd.Series(["-"] * len(f), index=f.index)),
        "Hasil SO": _num_col(f, "Hasil SO"),
        # v3.11 — COM kolom INTI di kanan Hasil SO (paritas tabel UI;
        # NaN → sel KOSONG di bawah — konsisten "Hasil SO", 0 → 0).
        "COM": _num_col(f, "COM").astype("Float64"),
        "Sheet Barang Masuk": _num_col(f, "Barang Masuk").fillna(0.0),
        "Kiriman HO": _num_col(f, "42.05").fillna(0.0),
        "Kiriman Supplier": _num_col(f, "32.24").fillna(0.0),
        "Pembelian by Resto": _num_col(f, "99.01").fillna(0.0),
        "Selisih": _num_col(f, "Selisih IN").fillna(0.0),
        # v3.23.42 — kolom presentasi "Selisih IN (Satuan Besar)":
        # string uraian kemasan TER-COPY dari kolom base engine
        # (sumber tunggal — UI & export PASTI identik, task §5);
        # nilai asli "Selisih" numerik TETAP tersedia di kolom
        # sebelumnya. Base lama/test tanpa kolom → '-' (defensif,
        # jangan mengarang konversi tanpa data).
        "Selisih IN (Satuan Besar)": (
            f[KOLOM_SATUAN_BESAR].astype(str)
            if KOLOM_SATUAN_BESAR in f.columns else
            pd.Series(["-"] * len(f), index=f.index, dtype="object")),
        # v3.23.43 — kolom presentasi "Rasio Satuan": string TER-COPY
        # dari kolom base engine (sumber tunggal — UI & export PASTI
        # identik, task §5); base lama/test tanpa kolom → '-'
        # (defensif — jangan mengarang rasio tanpa data).
        "Rasio Satuan": (
            f[KOLOM_RASIO_SATUAN].astype(str)
            if KOLOM_RASIO_SATUAN in f.columns else
            pd.Series(["-"] * len(f), index=f.index, dtype="object")),
        # v3.23.58 — kolom "Keterangan": string TER-COPY dari kolom
        # base engine (sumber tunggal — UI & export PASTI identik);
        # base lama/test tanpa kolom → '-' (defensif).
        "Keterangan": (
            f[KOLOM_KETERANGAN].astype(str)
            if KOLOM_KETERANGAN in f.columns else
            pd.Series(["-"] * len(f), index=f.index, dtype="object")),
    })

    # v3.9: kolom hasil audit opsional — dibangun SEBELUM sort_values
    # (assignment Series sejajar INDEX f; setelah reset_index(drop=True)
    # index-nya berubah → nilai akan salah baris bila ditambahkan belakangan).
    # Sumber = base: nilai audit dihitung dari data PENUH oleh fn_audit,
    # tidak terpotong rentang tanggal tampilan (konsisten dgn UI).
    for col in audit_cols:
        if col == "Saldo":
            out[col] = _num_col(f, "Saldo").astype("Float64")
        elif col == "PO Menunggu":   # v3.9.30 — numerik (pair-level)
            # v3.9.31 — nilai terkonversi satuan terkecil (fallback qty
            # PO asli utk pasangan tak terkonversi — label '*' di catatan)
            out[col] = _num_col(f, "PO Menunggu").fillna(0.0)
        elif col == "Kode IT/RI":     # v3.12.4 — teks (kode dokumen IN)
            # baris tanpa IN ≠ 0 → '' (sel kosong — "cuman tiap ada data
            # IN>0"; base lama tanpa kolom → seluruh kolom kosong)
            out[col] = (f["Kode IT/RI"].fillna("").astype(str)
                        if "Kode IT/RI" in f.columns else "")
        elif col in f.columns:
            out[col] = f[col].astype(str)
        else:
            out[col] = ""

    # v3.14 — URUT BARIS per sort_mode (user: "sort by nama resto dan
    # nama barang dan tanggal"); tanggal tetap KRONOLOGIS (mirror
    # fn_audit _k1/_k2 + _chrono): tanggal negatif (bulan lalu) diurutkan
    # HARI NAIK (25•, 26•, …, 31•) LALU tanggal berjalan 1..N.
    # mergesort = stabil. (float64 — Int64/pd.NA di np.where menghasilkan
    # object + pd.NA yang tak terurut bersih; NaN float + na_position
    # "last" aman.)
    _tnum = pd.to_numeric(out["Tanggal"], errors="coerce") \
        .astype("float64")
    out = out.assign(
        _k1=np.where(_tnum < 0, 0, 1),
        _k2=np.where(_tnum < 0, -_tnum, _tnum),
    )
    _sort_cols = (["Resto", "Nama Barang", "_k1", "_k2"]
                  if sort_mode != "resto_tanggal_barang"
                  else ["Resto", "_k1", "_k2", "Nama Barang"])
    out = out.sort_values(_sort_cols,
                          kind="mergesort", na_position="last") \
        .drop(columns=["_k1", "_k2"]).reset_index(drop=True)
    # v3.11.1 — FIX P2 (audit 12-c2 B2): LABEL tanggal bulan-lalu
    # '25•' (setelah sort — sort tetap numerik di atas). Positif tetap
    # int; legend '• = bulan lalu' ditulis footer sheet (user: "tanggal
    # tampilkan urut yaitu 25,26 … terutama pada hasil export").
    out["Tanggal"] = out["Tanggal"].map(tgl_label)
    # Hasil SO NaN → None (sel kosong di Excel, bukan 0)
    out["Hasil SO"] = out["Hasil SO"].astype("Float64").where(
        out["Hasil SO"].notna(), other=None)
    # v3.11 — COM NaN → None (sel kosong — konsisten Hasil SO; 0 tetap
    # tertulis 0 — pemakaian pas balik adalah informasi).
    out["COM"] = out["COM"].astype("Float64").where(
        out["COM"].notna(), other=None)
    return out[SELISIH_EXPORT_COLUMNS + audit_cols]


def write_selisih_sheet(writer, df: pd.DataFrame,
                        sheet_name: str = "Selisih IN per Resto") -> None:
    """Tulis df (keluaran build_selisih_export_df) ke sheet aktif writer +
    styling: header bold, freeze panes, autofilter, lebar kolom.
    v3.9.72 — openpyxl di-import LAZY di dalam fungsi (FIX 2: rantai
    ±210ms openpyxl tidak lagi dibayar saat STARTUP app)."""
    # v3.9.72 — lazy openpyxl (FIX 2): lihat catatan modul.
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    df.to_excel(writer, sheet_name=sheet_name, index=False)
    ws = writer.sheets[sheet_name]

    head_font = Font(bold=True, color="FF1E293B")
    head_fill = PatternFill("solid", start_color="FFE2E8F0",
                            end_color="FFE2E8F0")
    for cell in ws[1]:
        cell.font = head_font
        cell.fill = head_fill

    widths = {
        "Resto": 14, "Tanggal": 10, "Nama Barang": 32, "Kategori": 18,
        "Satuan": 10, "Hasil SO": 14, "COM": 12, "Sheet Barang Masuk": 18,
        "Kiriman HO": 14, "Kiriman Supplier": 16,
        "Pembelian by Resto": 18, "Selisih": 14,
        # v3.9: kolom audit opsional
        "Hasil Audit": 22, "Saldo": 12, "Catatan Audit": 40,
        "PO Menunggu": 14,   # v3.9.30
        "Kode IT/RI": 26,    # v3.12.4 — IT.2026.10.24306 (+gabungan)
        "Keterangan": 32,  # v3.23.60 — 26→32: 'Kemungkinan GIS dari
                           # Resto Lain' (29 char) tak terpotong
    }
    for j, col in enumerate(df.columns, start=1):
        ws.column_dimensions[get_column_letter(j)].width = \
            widths.get(col, 12)
    # v3.23.58 — SEMUA kolom numerik: format PEMISAH RIBUAN (user:
    # "semua kolom format pemisah ribuan") — '#,##0' utk nilai bulat /
    # '#,##0.0' utk pecahan (paritas _fmt_num engine), minus tampil
    # kurung akuntan (paritas tabel + sheet PIVOT fmt_int/fmt_dec);
    # sel kosong (NaN → None) & sel teks tak disentuh.
    _ribuan_cols = ("Hasil SO", "COM", "Sheet Barang Masuk",
                    "Kiriman HO", "Kiriman Supplier",
                    "Pembelian by Resto", "Selisih", "Saldo",
                    "PO Menunggu")
    _fmt_int, _fmt_dec = "#,##0;(#,##0)", "#,##0.0;(#,##0.0)"
    for j, col in enumerate(df.columns, start=1):
        if col not in _ribuan_cols:
            continue
        for i in range(2, len(df) + 2):
            _cell = ws.cell(row=i, column=j)
            if _cell.value is None or isinstance(_cell.value, str):
                continue
            _cell.number_format = (_fmt_int if _is_int(_cell.value)
                                   else _fmt_dec)
    ws.freeze_panes = "A2"
    if len(df) > 0:
        ws.auto_filter.ref = (f"A1:{get_column_letter(len(df.columns))}"
                              f"{len(df) + 1}")
        # v3.11.1 — legend bulan-lalu (audit 12-c2 B2): sel Tanggal
        # ber-label '25•' tanpa penjelas = angka ajaib; footer kecil di
        # bawah tabel (di luar rentang autofilter).
        if "Tanggal" in df.columns and any(
                str(v).endswith("•") for v in df["Tanggal"]):
            _leg = ws.cell(row=len(df) + 3, column=1,
                           value="• = tanggal bulan lalu")
            _leg.font = Font(italic=True, color="FF64748B")


# =============================================================================
# 2. SHEET PIVOT (mirror "Mutasi Barang - New" user)
# =============================================================================
def _chrono(v):
    """Urut kronologis: hari negatif (bulan lalu) -25 → -31 lalu 1..31
    (identik pivot_view._chrono)."""
    try:
        iv = int(v)
        return (0, -iv) if iv < 0 else (1, iv)
    except (TypeError, ValueError):
        return (2, str(v))


def build_pivot_matrix(append1_df: pd.DataFrame) -> tuple:
    """Pivot Sum of NILAI: baris = Nama Barang (header) × JENIS (metric),
    kolom = Tanggal urut kronologis. Return (rows, date_cols) dengan
    rows = list (label, is_item, values-atau-None). Pure — tanpa openpyxl."""
    if append1_df is None or append1_df.empty:
        return [], []
    df = append1_df
    if not {"Nama Barang", "JENIS", "Tanggal", "NILAI"} <= set(df.columns):
        return [], []

    p = df.pivot_table(index=["Nama Barang", "JENIS"], columns="Tanggal",
                       values="NILAI", aggfunc="sum", fill_value=0)
    if p.empty:
        return [], []

    date_cols = sorted(p.columns.tolist(), key=_chrono)
    p = p[date_cols].reset_index()

    rank = {m: i for i, m in enumerate(METRICS)}
    p = p.assign(__rank=p["JENIS"].map(
        lambda j: rank.get(str(j), len(METRICS))))
    p = p.sort_values(["Nama Barang", "__rank", "JENIS"],
                      kind="mergesort")

    labels = p["Nama Barang"].tolist()
    jenis = p["JENIS"].tolist()
    vals = p[date_cols].to_numpy(dtype="float64")

    rows = []
    prev_item = None
    for i in range(len(p)):
        item = str(labels[i])
        if item != prev_item:
            rows.append((item, True, None))
            prev_item = item
        rows.append((str(jenis[i]), False, vals[i]))
    return rows, date_cols


def add_pivot_sheet(writer, append1_df: pd.DataFrame,
                    sheet_name: str = "PIVOT",
                    should_cancel: Callable[[], bool] | None = None) -> bool:
    """Tambah sheet PIVOT ke writer aktif (panggil SEBELUM sheet lain agar
    jadi tab pertama). Return True bila sheet dibuat.

    v3.9.72 — FIX 8 (audit UX 2-c): ``should_cancel`` opsional dicek tiap
    32 baris data (sheet PIVOT ditulis SEL PER SEL — bagian terpanjang
    export, satu-satunya yang bisa dipotong HALUS); True → raise
    ExportCancelled → tmp dibuang finally FIX 6a-02, file tujuan tak
    pernah tersentuh, app memetakan ke status "Export dibatalkan".
    v3.9.72 — openpyxl di-import LAZY di dalam fungsi (FIX 2)."""
    # v3.9.72 — lazy openpyxl (FIX 2): lihat catatan modul.
    from openpyxl.formatting.rule import CellIsRule, FormulaRule, Rule
    from openpyxl.styles import Border, Font, PatternFill, Side
    from openpyxl.styles.differential import DifferentialStyle
    from openpyxl.utils import get_column_letter

    rows, date_cols = build_pivot_matrix(append1_df)
    if not rows or not date_cols:
        return False

    wb = writer.book
    if sheet_name in wb.sheetnames:      # idempoten saat re-export
        del wb[sheet_name]
    ws = wb.create_sheet(sheet_name)

    # --- layout identik tab pivot file user ---
    ws["A1"] = "NAMA RESTO"
    ws["B1"] = "(All)"
    ws["A2"] = "SOURCE KIRIMAN"
    ws["B2"] = "(All)"
    ws["A3"] = "KATEGORI"
    ws["B3"] = "(All)"
    ws["A5"] = "Sum of NILAI"
    ws["B5"] = "Column Labels"
    ws["A6"] = "Row Labels"
    for j, t in enumerate(date_cols, start=2):
        c = ws.cell(row=6, column=j)
        try:
            c.value = int(t)
        except (TypeError, ValueError):
            c.value = t

    bold = Font(bold=True)
    r = 7
    first_metric_row = None
    # v3.9.72 — FIX 8: cek batal tiap 32 baris (murah: satu pemanggilan
    # lambda per iterasi ke-32; sheet 100k baris tetap responsif ⏹).
    _cancel_n = 0
    for label, is_item, vals in rows:
        _cancel_n += 1
        if (should_cancel is not None and (_cancel_n % 32) == 0
                and should_cancel()):
            raise ExportCancelled(
                "Export dibatalkan pengguna (sheet PIVOT, baris "
                f"{_cancel_n})")
        cell = ws.cell(row=r, column=1, value=label)
        if is_item:
            cell.font = bold
        else:
            if first_metric_row is None:
                first_metric_row = r
            if vals is not None:
                for j, v in enumerate(vals, start=2):
                    ws.cell(row=r, column=j, value=float(v))
        r += 1
    last_row = r - 1
    last_col = get_column_letter(1 + len(date_cols))

    ws.column_dimensions["A"].width = 30
    for j in range(2, 2 + len(date_cols)):
        ws.column_dimensions[get_column_letter(j)].width = 11
    ws.freeze_panes = "B7"

    # --- conditional formatting (persis file user; anchor baris metric
    #     pertama = baris 8 pada layout standar) ---
    a = first_metric_row if first_metric_row is not None else 8

    # p1: header tanggal < 0 (bulan lalu) → bold + fill biru muda
    ws.conditional_formatting.add(
        f"B6:{last_col}6",
        CellIsRule(operator="lessThan", formula=["0"],
                   font=Font(bold=True),
                   fill=PatternFill(start_color=C_HDR_FILL,
                                    end_color=C_HDR_FILL, fill_type="solid")))

    # p2: kolom A containsText "4.IN" → font amber + fill kuning
    rule_in = Rule(
        type="containsText", operator="containsText", text="4.IN",
        dxf=DifferentialStyle(
            font=Font(color=C_IN_FONT),
            fill=PatternFill(bgColor=C_IN_FILL)))
    rule_in.formula = ['NOT(ISERROR(SEARCH("4.IN",A7)))']
    ws.conditional_formatting.add(f"A7:A{last_row}", rule_in)

    # p3: kolom A containsText "5.BARANG MASUK" → font hijau + fill hijau
    rule_bm = Rule(
        type="containsText", operator="containsText", text="5.BARANG MASUK",
        dxf=DifferentialStyle(
            font=Font(color=C_BM_FONT),
            fill=PatternFill(bgColor=C_BM_FILL)))
    rule_bm.formula = ['NOT(ISERROR(SEARCH("5.BARANG MASUK",A7)))']
    ws.conditional_formatting.add(f"A7:A{last_row}", rule_bm)

    data_range = f"B{a}:{last_col}{last_row}"

    # p4: cellIs = 0 → font putih (nol "tak terlihat" — trik file user)
    ws.conditional_formatting.add(
        data_range,
        CellIsRule(operator="equal", formula=["0"],
                   font=Font(color=C_WHITE)))

    # p5: Selisih IN ≠ 0 → bold merah + fill merah muda
    ws.conditional_formatting.add(
        data_range,
        FormulaRule(
            formula=[f'AND($A{a}="7.Selisih IN",B{a}<>0)'],
            font=Font(bold=True, color=C_SELISIH_RED),
            fill=PatternFill(start_color=C_SELISIH_FILL,
                             end_color=C_SELISIH_FILL, fill_type="solid")))

    # p6: baris DEVIASI → border bawah tipis
    ws.conditional_formatting.add(
        data_range,
        FormulaRule(
            formula=[f'$A{a}="3.DEVIASI"'],
            border=Border(bottom=Side(style="thin"))))

    # p7: baris 1.SO naik vs kolom tanggal SEBELUMNYA → bold hijau
    # (rumus user, verbatim). v3.23.5 catatan audit 1-h#4: formula
    # anchor 'B>A' membandingkan angka vs TEKS label → sel KOLOM
    # PERTAMA memang tak pernah berlaku — DAN ITU SEMANTIK YANG BENAR
    # (tanggal pertama tak punya pembanding); propagasi relatif CF
    # membuat C>B, D>C, … membandingkan angka-vs-angka dan bekerja.
    # Tak diubah (verbatim file user).
    ws.conditional_formatting.add(
        data_range,
        FormulaRule(
            formula=[f'AND($A{a}="1.SO",B{a}>A{a})'],
            font=Font(bold=True, color=C_SO_GREEN)))

    return True


# =============================================================================
# 3. SHEET PIVOT SESUAI TAMPILAN (v3.9.2 — export tombol 💾 di tab Pivot)
# =============================================================================
def _col_label(c) -> str:
    """Label kolom persis heading UI: tgl bulan lalu = '25•' (legend •)."""
    try:
        ci = int(float(str(c)))
        return f"{abs(ci)}•" if ci < 0 else str(ci)
    except (TypeError, ValueError):
        return str(c)


def _is_int(v: float) -> bool:
    # v3.16.0 — FIX (audit V3 X-1): + OverflowError (int(inf) meledak —
    # tak tertangkap → crash writer display) + nilai NON-FINITE bukan
    # int (±inf/NaN → sel kosong di jalur pemanggil, bukan crash).
    try:
        fv = float(v)
    except (TypeError, ValueError, OverflowError):
        return False
    if not math.isfinite(fv):
        return False
    return fv == int(fv)


# v3.16.0 — FIX (audit V3 X-4): karakter invalid judul sheet openpyxl
# ([]:*?/\ — openpyxl RAISES ValueError bila lolos ke ws.title).
_SHEET_TITLE_INVALID = set("[]:*?/\\")


def _is_file_locked_error(exc: BaseException) -> bool:
    """v3.16.0 — FIX (audit V3, M-8/U-9 parity): deteksi error "file
    target terkunci / tak bisa ditulis" — tipikal file export masih
    dibuka di Excel saat export dijalankan ulang. Dipakai on_error export
    view (pivot_view / in_selisih_view / nominal_resto_view) utk pesan
    Indonesia yang actionable (bukan exception mentah English).
    Copy logika app._is_file_locked_error (FIX 2f-09) — ditaruh di modul
    export bersama supaya view tak perlu import app (melingkar)."""
    if isinstance(exc, PermissionError):
        return True
    if isinstance(exc, OSError):
        # winerror 32 = sharing violation, 5 = access denied (Windows);
        # errno 13 = EACCES, 26 = ETXTBSY (POSIX).
        return (getattr(exc, "winerror", None) in (5, 32)
                or getattr(exc, "errno", None) in (13, 26))
    return False


def _safe_sheet_title(name: str, existing: "set | None" = None) -> str:
    """v3.16.0 — FIX (audit V3 X-4): judul sheet openpyxl-SAFE — buang
    karakter invalid, potong 31, dan bila bentrok dgn judul sheet lain
    di workbook tambahkan sufiks angka (openpyxl me-rename duplikat
    SENYAP 'PIVOT' → 'PIVOT1'; eksplisit lebih jujur). Nama yang sudah
    valid + unik dikembalikan APA ADANYA (semua nama sheet app hari ini
    valid → output tak berubah; pure hardening)."""
    base = "".join(ch for ch in str(name)
                   if ch not in _SHEET_TITLE_INVALID)
    base = base[:31] or "Sheet"
    title = base
    k = 1
    while existing and title in existing:
        suffix = str(k)
        title = base[:31 - len(suffix)] + suffix
        k += 1
    return title


def _growth_note_text(st: dict) -> str:
    """v3.23.21 — segmen note growth export pivot sesuai basis
    pembanding aktif (``st['growth_basis']`` — snapshot filter payload):
    'kemarin' (default/key-hilang) = teks lama IDENTIK byte-per-byte
    (zero-regression jalur/export Tk lama), 'mean'/'median' = teks
    pembanding statistik |Dev|, 'tgl1' (v3.23.23) = pembanding tanggal
    1 bulan. Dipakai write_pivot_display_sheet."""
    _gb = str(st.get("growth_basis") or "kemarin")
    if _gb == "tgl1":
        return ("10.% Growth Deviasi = ±x,x% vs TGL 1 BULAN "
                "(|Dev(t)|−|Dev(tgl 1)|)÷|Dev(tgl 1)| · tanda + = "
                "deviasi membesar sejak awal bulan · kolom tgl 1 = "
                "0%")
    if _gb == "mean":
        return ("10.% Growth Deviasi = ±x,x% vs RATA-RATA |Dev| "
                "(|Dev(t)|−MEAN|Dev|)÷MEAN|Dev| · baseline seluruh "
                "tanggal · tanda + = di atas tipikal")
    if _gb == "median":
        return ("10.% Growth Deviasi = ±x,x% vs MEDIAN |Dev| "
                "(|Dev(t)|−MEDIAN|Dev|)÷MEDIAN|Dev| · baseline seluruh "
                "tanggal · tanda + = di atas tipikal")
    return ("10.% Growth Deviasi = ±x,x% ABSOLUT PENUH "
            "(|Dev(t)|−|Dev(t−1)|)÷|Dev(t−1)| · kolom pertama kosong")


def filter_pivot_rows_for_export(rows_data, include_metrics):
    """v3.23.22 — filter baris METRIK utk export pivot per pilihan user
    (user: "di export pivot nya bisa pilih jenis baris mana yang di
    export ... misalnya gak mau ada baris 8.BARANG KELUAR dan 9.ACR").

    Kontrak:
    - ``include_metrics`` None / kosong → SEMUA baris (identik jalur
      lama — zero-regression: jalur export Tk & Qt tanpa pemilihan tak
      tersentuh).
    - Baris metric (``is_item`` False) lolos bila ``metric`` di
      ``include_metrics``.
    - Header item (``is_item`` True) ditulis hanya bila punya ≥1 anak
      yang lolos (buffer pending: header tanpa anak lolos DIBUANG).
    - Urutan baris dipertahankan persis (tidak diurut ulang).
    Return list BARU (input tidak dimutasi — payload copy di caller).
    """
    if not include_metrics:
        return list(rows_data)
    keep = {str(m) for m in include_metrics}
    out: list = []
    pending_item = None   # header item menunggu anak yang lolos
    for row in rows_data:
        # row = (iid, label, is_item, metric, vals) — kontrak rows_data
        is_item = bool(row[2])
        if is_item:
            # header baru menimpa pending lama (header tanpa anak lolos
            # dibuang — dua header berurutan tak pernah terjadi di
            # payload engine, tapi tetap defensif).
            pending_item = row
            continue
        if str(row[3]) in keep:
            if pending_item is not None:
                out.append(pending_item)
                pending_item = None
            out.append(row)
    return out


def write_pivot_display_sheet(filepath: str, payload: dict,
                              visible_cols: list | None = None,
                              sheet_name: str = "PIVOT") -> int:
    """v3.9.2 — Export TABEL PIVOT SESUAI TAMPILAN ke file .xlsx tunggal
    (permintaan user: "pivot tabel nya bisa export excel").

    payload = hasil PivotTableView._compute_payload — sudah memperhitungkan
    filter RESTO/SOURCE/KATEGORI + rentang TANGGAL + mode 🏪 resto / 📅
    tanggal + ☑ sembunyikan baris kosong. visible_cols = daftar kolom yang
    TAMPIL di tabel (displaycolumns — None = semua kolom payload).

    Style mirror UI v3.9.2 (minus merah PER CELL, bukan per baris):
    - header kolom tanggal bulan lalu (label 25•) → bold + fill biru muda
    - baris nama barang → bold + fill abu (ala tag item_header)
    - baris 4.IN / 5.BARANG MASUK → warna metric utuh (fg+bg)
    - baris 7.Selisih IN (ada nilai ≠ 0) → fill merah muda (ala anomaly)
    - nilai MINUS → font merah hanya di CELL itu (kurung ala UI)
    - nilai 0 → font putih "tak terlihat" (trik file user, CF p4)
    Return jumlah baris data yang ditulis.
    """
    rows = payload.get("rows_data") or []
    columns = [str(c) for c in payload.get("columns") or []]
    if not rows or not columns:
        return 0

    # kolom tampil (urut displaycolumns tree bila diberikan)
    if visible_cols:
        vis = [str(c) for c in visible_cols]
        idx = [i for i, c in enumerate(columns) if c in vis]
    else:
        idx = list(range(len(columns)))
    if not idx:
        idx = list(range(len(columns)))

    st = payload.get("filters") or {}
    mode = st.get("mode") or payload.get("col_kind") or "resto"
    mode_label = "Per Tanggal" if mode == "tanggal" else "Per Resto"
    t1, t2 = st.get("tgl_start", 1), st.get("tgl_end", 31)
    # v3.23.24 — AUDIT (deep) FIX: pilihan metrik export dicatat di
    # payload copy caller (pivot_view Qt — key 'export_metrics' di COPY
    # filters, state live tak tersentuh). Tanpa key = export TANPA
    # pemilihan → layout IDENTIK versi lama (meta 4 baris → TANGGAL=5 /
    # SUM=6 / header=7 / data=8 / freeze B8).
    _inc = st.get("export_metrics")

    # v3.9.72 — lazy openpyxl (FIX 2): lihat catatan modul. (Font dipakai
    # di seluruh styling sheet display; get_column_letter utk lebar kolom.)
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    ws = wb.active
    # v3.16.0 — FIX (audit V3 X-4): judul sheet di-SANITIZE (karakter
    # invalid + duplikat — lihat _safe_sheet_title).
    ws.title = _safe_sheet_title(
        sheet_name, {s.title for s in wb.worksheets if s is not ws})

    # --- baris filter (ala layout "Mutasi Barang - New" + info mode) ---
    meta = [
        ("MODE", mode_label),
        # v3.16.0 — FIX (audit V3 X-3): None → '(All)' — .get(k, default)
        # hanya menyala utk key HILANG, bukan nilai None (dulu 'None'
        # tampil di meta export).
        ("NAMA RESTO", st.get("resto") or "(All)"),
        ("SOURCE KIRIMAN", st.get("source") or "(All)"),
        ("KATEGORI", st.get("kategori") or "(All)"),
    ]
    # v3.23.24 — AUDIT (deep) FIX: baris meta "INCLUDE METRIK" saat
    # export TERFILTER — provenance: file kini terbedakan dari "barang
    # tak punya data jenis itu" (dulu export terfilter vs tak-terdata
    # tak bisa dibedakan). Urut stabil ' · '-joined.
    if _inc:
        meta.append(("INCLUDE METRIK",
                     " · ".join(str(m) for m in _inc)))
    # v3.23.24 — posisi baris DINAMIS (meta 4 baris → TANGGAL=5 /
    # SUM=6 / header=7 / data mulai=8 — IDENTIK lama bila tanpa
    # pemilihan; +1 baris saat INCLUDE METRIK hadir).
    _r_tgl = len(meta) + 1
    _r_sum = _r_tgl + 1
    _r_hdr = _r_sum + 1
    _r_data = _r_hdr + 1
    for i, (k, v) in enumerate(meta, start=1):
        ws.cell(row=i, column=1, value=k).font = Font(bold=True,
                                                      color="FF475569")
        ws.cell(row=i, column=2, value=v)
    ws.cell(row=_r_tgl, column=1, value="TANGGAL").font = Font(
        bold=True, color="FF475569")
    ws.cell(row=_r_tgl, column=2,
            value=f"{t1} s/d {t2} (negatif = bulan lalu)")
    ws.cell(row=_r_sum, column=1, value="Sum of NILAI").font = Font(
        bold=True)
    ws.cell(row=_r_sum, column=2, value="Column Labels").font = Font(
        bold=True)
    hdr = ws.cell(row=_r_hdr, column=1, value="Row Labels")
    hdr.font = Font(bold=True)
    hdr.fill = PatternFill(start_color="FFE2E8F0", end_color="FFE2E8F0",
                           fill_type="solid")

    # header kolom — label persis UI (25• = bulan lalu → biru muda bold)
    for j, ci in enumerate(idx, start=2):
        c = columns[ci]
        cell = ws.cell(row=_r_hdr, column=j, value=_col_label(c))
        cell.font = Font(bold=True)
        try:
            if int(float(str(c))) < 0:
                cell.fill = PatternFill(start_color=C_HDR_FILL,
                                        end_color=C_HDR_FILL,
                                        fill_type="solid")
        except (TypeError, ValueError):
            pass

    # --- data ---
    METRIC_BG = {k: v for k, v in PivotTableView.METRIC_BG.items()}
    fmt_int, fmt_dec = "#,##0;(#,##0)", "#,##0.0;(#,##0.0)"
    # v3.17.0 — baris 10.% Growth Deviasi: nilai = persen-point (12,5
    # = +12,5%); format literal '%' dgn tanda ± (mirror tampilan UI
    # '+12,5%' / '-8,3%').
    # v3.17.1 — minus growth TIDAK lagi font merah: semantik sign dibawa
    # HEATMAP fill per sel (merah=deviasi naik / hijau=turun — parity UI).
    fmt_pct = '+0.0"%";-0.0"%";0.0"%"'
    r = _r_data
    n_data = 0
    for iid, label, is_item, metric, vals in rows:
        cell = ws.cell(row=r, column=1, value=str(label))
        if is_item:
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color="FFE2E8F0",
                                    end_color="FFE2E8F0", fill_type="solid")
        else:
            n_data += 1
            # fill + fg baris metric — mirror tag UI (in/bm/anomaly/bg)
            fill = None
            fg = None
            if metric == "4.IN":
                fill, fg = C_IN_FILL, C_IN_FONT
            elif metric == "5.BARANG MASUK":
                fill, fg = C_BM_FILL, C_BM_FONT
            elif metric == "7.Selisih IN":
                fill = C_SELISIH_FILL   # fg dipecah per-cell di bawah
            else:
                bg = METRIC_BG.get(metric)
                if bg:
                    fill = "FF" + bg.lstrip("#").upper()
            if fill:
                cell.fill = PatternFill(start_color=fill, end_color=fill,
                                        fill_type="solid")
            if fg:
                cell.font = Font(color=fg)
            for j, ci in enumerate(idx, start=2):
                try:
                    v = float(vals[ci])
                except (TypeError, ValueError, IndexError):
                    continue
                # v3.16.0 — FIX (audit V3 X-2): NaN (baris COM tanpa SO
                # terekam — payload P-10 kini membawa NaN) / ±inf → sel
                # KOSONG (bukan 0 palsu; openpyxl menulis <v></v> XML
                # INVALID utk NaN float → Excel repair prompt).
                if not math.isfinite(v):
                    continue
                vc = ws.cell(row=r, column=j, value=v)
                if metric == "10.% Growth Deviasi":
                    # v3.17.0 — persen growth (1 desimal, tanda ±,
                    # suffix '%' literal — mirror sel UI).
                    vc.number_format = fmt_pct
                    # v3.17.1 — HEATMAP fill per sel (parity UI: bucket
                    # sama _growth_heat_tag; merah=|Dev| naik, hijau=turun;
                    # sel 0/NaN tanpa heat → bg pastel baris METRIC_BG).
                    _h = PivotTableView._growth_heat_tag(v)
                    if _h is not None:
                        _bg = "FF" + PivotTableView.GROWTH_HEAT_BG[
                            _h].lstrip("#").upper()
                        vc.fill = PatternFill(start_color=_bg, end_color=_bg,
                                              fill_type="solid")
                else:
                    vc.number_format = fmt_int if _is_int(v) else fmt_dec
                # MINUS → font merah PER CELL (permintaan v3.9.2);
                # Selisih IN ≠ 0 → merah (anomaly per cell, mirror UI);
                # v3.17.1 — baris growth DIKECUALIKAN (minus hijau-heat,
                # bukan merah — mirror UI heatmap).
                red = (v < 0 and metric != "10.% Growth Deviasi") or (
                    metric == "7.Selisih IN" and v != 0)
                if red:
                    vc.font = Font(color="FFCC0000",
                                   bold=metric == "7.Selisih IN")
                elif v == 0 and metric != "10.% Growth Deviasi":
                    # nol tak terlihat (0,0% growth TETAP tampil — mirror
                    # UI '0,0%' v3.17.0)
                    vc.font = Font(color=C_WHITE)
                elif fg:
                    vc.font = Font(color=fg)
        r += 1
    last_row = r - 1

    # catatan legenda
    # v3.23.21 — segmen growth note mengikuti basis pembanding aktif
    # (st['growth_basis']; default 'kemarin' = teks identik versi
    # lama byte-per-byte — zero-regression utk jalur/export Tk lama).
    # v3.23.24 — AUDIT (deep) FIX: segmen growth + heat hanya bila
    # baris 10.% Growth Deviasi IKUT export (terpilih / tanpa filter) —
    # export terfilter TANPA growth tak lagi menyandang legenda rumus
    # growth (menyesatkan: file tak terbedakan dari "barang tanpa
    # data growth"). Tanpa pemilihan → teks IDENTIK lama byte-per-byte.
    _growth_in = (not _inc
                  or "10.% Growth Deviasi" in {str(m) for m in _inc})
    if _growth_in:
        _note_v = ("• = tanggal bulan lalu · nilai dalam kurung = minus "
                   "(font merah) · 0 disembunyikan (font putih) · "
                   + _growth_note_text(st) +
                   " · heat merah = deviasi naik, "
                   "hijau = turun")
    else:
        _note_v = ("• = tanggal bulan lalu · nilai dalam kurung = minus "
                   "(font merah) · 0 disembunyikan (font putih)")
    note = ws.cell(row=last_row + 2, column=1, value=_note_v)
    note.font = Font(italic=True, color="FF94A3B8")

    ws.column_dimensions["A"].width = 30
    for j in range(2, 2 + len(idx)):
        ws.column_dimensions[get_column_letter(j)].width = 11
    ws.freeze_panes = f"B{_r_data}"   # tanpa filter = B8 (IDENTIK lama)

    # v3.9.59 — FIX 2f-04 (audit 2-f): tulis ATOMIK (tmp + os.replace —
    # pola 6a-02 app._export_excel). wb.save(filepath) dulu menulis
    # LANGSUNG ke path tujuan → exception di tengah (disk penuh / error
    # styling) meninggalkan .xlsx PARSIAL yang MENIMPA export LAMA yang
    # baik di path sama. Kini file tujuan hanya tersentuh os.replace()
    # atomik SETELAH sukses penuh; kegagalan apa pun (finally) menghapus
    # tmp (tmp ber-ekstensi .xlsx — ekstensi .tmp polos dihindari demi
    # konsistensi dgn pola app & file manager preview).
    # AUDIT FIX 4c-5 (race nama tmp tetap): "filepath.tmp.xlsx" FIXED —
    # dua export serentak ke path sama saling menimpa tmp yang SAMA
    # (file korup / replace gagal). Kini tmp UNIK per panggilan
    # (tempfile.mkstemp — pola followup._atomic_save); fd ditutup
    # langsung, wb.save menulis sendiri ke path tmp.
    fd, tmp_name = tempfile.mkstemp(
        dir=os.path.dirname(os.path.abspath(str(filepath))),
        prefix=os.path.basename(str(filepath)) + ".",
        suffix=".tmp.xlsx")
    os.close(fd)
    tmp_path = tmp_name
    _ok = False
    try:
        wb.save(tmp_path)
        os.replace(tmp_path, str(filepath))
        _ok = True
    finally:
        if not _ok:
            try:
                if os.path.exists(tmp_path):
                    os.unlink(tmp_path)
            except OSError:
                pass
    return n_data


# =============================================================================
# 5. WRITER TABEL GENERIK "SESUAI TAMPILAN" (v3.11.2 — tab 📋 Laporan Deviasi)
# =============================================================================
def _cell_value(v):
    """Normalisasi nilai sel utk write_table_display_sheet.
    Return (None, None) bila kosong (None/NaN/NA/±inf → sel KOSONG —
    konsisten export Selisih IN "Hasil SO"; v3.16.0 X-2: ±inf ikut
    dikosongkan — openpyxl menulis XML invalid utk non-finite),
    (True, float) utk angka, (False, str) utk teks. bool → teks (tak
    pernah angka)."""
    if v is None:
        return None, None
    if isinstance(v, str):
        return False, v
    try:
        if pd.isna(v):          # NaN / pd.NA / pd.NaT (skalar saja)
            return None, None
    except (TypeError, ValueError):
        pass
    if isinstance(v, bool):
        return False, str(v)
    if isinstance(v, (int, float, np.integer, np.floating)):
        try:
            fv = float(v)
        except (TypeError, ValueError, OverflowError):
            return False, str(v)
        # v3.16.0 — FIX (audit V3 X-2): ±inf → sel KOSONG.
        if not math.isfinite(fv):
            return None, None
        return True, fv
    return False, str(v)


def write_table_display_sheet(filepath, sheet_name, columns, rows,
                              meta_rows=None, pct_cols=(), widths=None,
                              note=None, bold_last_rows=0) -> int:
    """v3.11.2 — Export TABEL GENERIK SESUAI TAMPILAN ke .xlsx tunggal
    (permintaan user: "Tambahkan export Excel di tab laporan deviasi yang
    sudah ada pop up nya") — dipakai 3 mode tab 📋 Laporan Deviasi:
    ⚖ Komparasi File Deviasi · 🚨 Anomali COM (H) · 💰 Nominal (H).

    - columns: daftar nama kolom (label PERSIS heading tabel UI — dinamis
      ikut mode, mis. "COM (H=25)"); rows: list baris nilai MENTAH (angka
      numerik asli — bukan string format ID — supaya bisa dihitung di
      Excel; None/NaN → sel kosong; urutan = urutan payload render =
      filter ⧩/mode aktif ikut, sort default view — kontrak yang sama dgn
      export pivot v3.9.2 "sesuai tampilan").
    - meta_rows: list (key, value) di atas header (pola layout
      write_pivot_display_sheet — SUMBER/TANGGAL H/FILE).
    - Angka: format per-cell mirror konvensi export pivot — bulat
      "#,##0;[Red](#,##0)" / pecahan "#,##0.0;[Red](#,##0.0)" → minus
      otomatis MERAH + KURUNG via number-format Excel ([Red]) — murah utk
      baris besar (tanpa objek Font per sel).
    - pct_cols: nama kolom RASIO (0..1) → format "0.0%;[Red](0.0%)"
      (kolom %TO BOM Lalu / DEV Saat Ini komparasi — paritas UI yang
      menampilkan persen).
    - bold_last_rows: N baris TERAKHIR ditebalkan + fill lembut (baris
      TOTAL mode 💰 Nominal — jumlah kolom yang tampil, transparan).
    - widths: dict kolom → lebar (default 12); note: legend kecil di bawah
      tabel (italic abu — pola footer legend sheet Selisih/Audit v3.11.1).
    - Tulis ATOMIK (tmp + os.replace — pola 2f-04/6a-02; kegagalan apa
      pun meninggalkan file tujuan tak tersentuh).
    Return jumlah baris data yang ditulis (0 = tabel kosong, file TIDAK
    dibuat)."""
    columns = [str(c) for c in (columns or [])]
    rows = [list(r) for r in (rows or [])]
    if not columns or not rows:
        return 0
    pct_cols = set(pct_cols or ())

    # v3.9.72 — lazy openpyxl (FIX 2): lihat catatan modul.
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    # v3.16.0 — FIX (audit V3 X-4): judul sheet di-SANITIZE (mirror
    # write_pivot_display_sheet).
    ws.title = _safe_sheet_title(
        sheet_name, {s.title for s in wb.worksheets if s is not ws})

    # --- baris meta (ala layout pivot display: SUMBER/TANGGAL H/FILE) ---
    r = 1
    for k, v in (meta_rows or []):
        ws.cell(row=r, column=1, value=str(k)).font = Font(
            bold=True, color="FF475569")
        # v3.16.0 — FIX (audit V3 X-3): nilai meta None → sel KOSONG
        # (dulu literal 'None' tertulis di file export).
        ws.cell(row=r, column=2, value="" if v is None else str(v))
        r += 1
    if meta_rows:
        r += 1                      # satu baris kosong pemisah

    hdr_row = r
    head_font = Font(bold=True, color="FF1E293B")
    head_fill = PatternFill("solid", start_color="FFE2E8F0",
                            end_color="FFE2E8F0")
    for j, col in enumerate(columns, start=1):
        c = ws.cell(row=hdr_row, column=j, value=col)
        c.font = head_font
        c.fill = head_fill

    fmt_int = "#,##0;[Red](#,##0)"
    fmt_dec = "#,##0.0;[Red](#,##0.0)"
    fmt_pct = "0.0%;[Red](0.0%)"
    total_fill = PatternFill("solid", start_color="FFF1F5F9",
                             end_color="FFF1F5F9")
    n = len(rows)
    bold_last_rows = max(0, min(int(bold_last_rows or 0), n))
    for i, row in enumerate(rows, start=1):
        rr = hdr_row + i
        is_total = i > n - bold_last_rows
        for j, col in enumerate(columns, start=1):
            v = row[j - 1] if j - 1 < len(row) else None
            is_num, val = _cell_value(v)
            if val is None and not is_num:
                continue            # sel kosong (None/NaN)
            cell = ws.cell(row=rr, column=j)
            if is_num:
                cell.value = val
                cell.number_format = (fmt_pct if col in pct_cols else
                                      (fmt_int if _is_int(val) else fmt_dec))
            else:
                cell.value = val
            if is_total:
                cell.font = Font(bold=True)
                cell.fill = total_fill
    last_row = hdr_row + n

    # legend kecil di bawah tabel (di luar rentang autofilter)
    if note:
        _note = ws.cell(row=last_row + 2, column=1, value=str(note))
        _note.font = Font(italic=True, color="FF64748B")

    for j, col in enumerate(columns, start=1):
        ws.column_dimensions[get_column_letter(j)].width = \
            (widths or {}).get(col, 12)
    ws.freeze_panes = f"A{hdr_row + 1}"
    ws.auto_filter.ref = (f"A{hdr_row}:{get_column_letter(len(columns))}"
                          f"{last_row}")

    # v3.9.59 — FIX 2f-04: tulis ATOMIK (tmp + os.replace — pola 6a-02).
    # AUDIT FIX 4c-5 (race nama tmp tetap): tmp UNIK per panggilan
    # (tempfile.mkstemp — dulu "filepath.tmp.xlsx" FIXED, dua export
    # serentak ke path sama saling menimpa; pola followup._atomic_save).
    fd, tmp_name = tempfile.mkstemp(
        dir=os.path.dirname(os.path.abspath(str(filepath))),
        prefix=os.path.basename(str(filepath)) + ".",
        suffix=".tmp.xlsx")
    os.close(fd)
    tmp_path = tmp_name
    _ok = False
    try:
        wb.save(tmp_path)
        os.replace(tmp_path, str(filepath))
        _ok = True
    finally:
        if not _ok:
            try:
                if os.path.exists(tmp_path):
                    os.unlink(tmp_path)
            except OSError:
                pass
    return n
