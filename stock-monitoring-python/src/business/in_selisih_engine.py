"""in_selisih_engine.py — InSelisihEngineMixin: engine KOMPUTASI murni (v3.23.0 — DECOUPLING P1).

Ekstraksi VERBATIM dari ``InSelisihView`` (src/ui/in_selisih_view.py) —
formula TIDAK ditulis ulang: potongan source dipindah apa adanya.
class Tk lama MEWARIS Mixin ini (definisi tunggal — tidak ada duplikasi),
UI PySide6 mengimpor Mixin langsung (berhenti impor class widget Tk).
Kontrak atribut duck-typed: instance Tk & Qt sama-sama menyediakan
atribut instance yang dirujuk method (terbukti jalan duck-typed sejak
v3.21.0; daftar lengkap di laporan ekstraksi tools/).
"""
from __future__ import annotations

__all__ = ["InSelisihEngineMixin"]
import numpy as np
import pandas as pd

from ..pipeline.helpers import (
    map_unique,
    norm_nama_barang_key,
    norm_nama_barang_key_series,
    norm_nama_resto_key,
    norm_nama_resto_key_series,
)
from .doc_codes import (
    _doc_code_str,
    _doc_period,
    _ri_balancing,
    doc_prefix_pairs,
    duplicated_doc_numbers,
)
from .export_sheets import tgl_label, tgl_range_mask
from .keterangan_selisih import (
    KOLOM_KETERANGAN,
    build_keterangan_column,
)
from .satuan_besar import (
    KOLOM_RASIO_SATUAN,
    KOLOM_SATUAN_BESAR,
    build_satuan_besar_columns,
)
from .widgets_base import filter_disp_mask, fmt_int_id, zero_row_filter_message

# ==================== helper module-level (verbatim) ====================

# v3.9.30 — KOLOM BARU 'PO Menunggu' (setelah Saldo): total qty PO
# 32.43 ber-status 'Menunggu diproses' utk pasangan (resto, barang)
# itu — penjelas deviasi murni (PO sudah dibuat, penerimaan/RI belum
# di-update sistem → selisih gantung akan resolve saat PO diproses).
# Nilai konstanta per pasangan; baris DEVIASI MURNI pasangan itu juga
# dapat catatan 'PO Menunggu: PO.xxx (qty n)' (fn_audit, ikut export).
# v3.12.4 — KOLOM BARU 'Kode IT/RI' (tepat di KANAN 'PO Menunggu' —
# user: "Tambah 1 kolom di sebelah kanan PO menunggu yaitu kolom KODE
# IT/RI"): nomor dokumen penerimaan per baris — 42.05 → IT.2026.10.24306,
# 32.24 → RI.2026.11.16044, 99.01 → PI.…; HANYA baris ber-IN ≠ 0
# ("cuman tiap ada data IN>0"); >1 dokumen/tanggal digabung ', '
# (dedup + urut — engine fn_audit _kode_it_ri_map/_apply_kode_it_ri);
# baris tanpa IN → '-'. Ikut export (AUDIT_EXPORT_COLUMNS) + sheet
# "Laporan Deviasi (Audit)" app-level (kolom ikut frame audit).
COLUMNS = [
    ("Resto", 74, "w"),
    ("Tanggal", 64, "e"),
    ("Nama Barang", 200, "w"),
    ("KATEGORI", 110, "w"),
    ("Satuan", 56, "w"),
    ("Hasil SO", 90, "e"),         # ← kolom SO (v3.6)
    # v3.11 — kolom "SO Kemarin" (saldo kemarin) DIHAPUS dari tabel
    # (user: "di tab rekap selisin in hapus kolom saldo kemarin") —
    # nilai TETAP dihitung engine (bahan kolom COM + chip popup) & tetap
    # tampil di chip popup Rincian IN; hanya kolom tabel yang hilang.
    ("COM", 92, "e"),              # v3.11 — pindah ke KANAN 'Hasil SO'
                                      # (user: "Kolom COM pindah disebelah
                                      # kanan Hasil SO")
    ("Barang Masuk", 110, "e"),    # = BM rekap (input resto — BASIS selisih
                                      # sejak v3.11.5 kembali ke rumus lama)
    ("IN", 96, "e"),               # = Penerimaan Sistem (42.05+32.24+99.01)
    ("Selisih IN", 100, "e"),      # v3.11.5 = BM − IN (rumus lama;
                                      # v3.10..3.11.4 sempat ΔSO − IN)
    # v3.23.42 — KOLOM PRESENTASI "Selisih IN (Satuan Besar)": uraian
    # nilai Selisih IN ke kemasan terbesar valid ("3 KARTON" /
    # "1 KARTON 200 GR") dari conversion map audit — TEKS, bukan
    # pengganti kolom numerik (sort/analisa/export angka tetap pakai
    # kolom asli). Satuan baris divalidasi == satuan dasar peta dulu;
    # tak valid → nilai asli + satuan baris (tanpa konversi ngarang —
    # lihat src/business/satuan_besar.py).
    (KOLOM_SATUAN_BESAR, 132, "w"),
    # v3.23.43 — KOLOM PRESENTASI "Rasio Satuan": rasio kemasan yang
    # BENAR-BENAR dipakai baris itu ("1 KARTON = 5.200 GR") dari
    # conversion map — TEKS, sepersis kolom Satuan Besar; data tak
    # lengkap / pasangan rasio konflik → '-' (jangan menebak — task §4).
    (KOLOM_RASIO_SATUAN, 118, "w"),
    # v3.23.58 — KOLOM PRESENTASI "Keterangan": diagnosis BM vs IN per
    # baris — "Belum input Barang Masuk" (BM 0 padahal Kiriman HO /
    # Kiriman Supplier / Pembelian by Resto > 0) · "Belum Terima Gis"
    # (BM > 0 padahal tiga sumber IN 0) · "Selisih" (kuantitas tidak
    # cocok) · sel kosong bila cocok — TEKS, dari kolom base (lihat
    # src/business/keterangan_selisih.py).
    (KOLOM_KETERANGAN, 140, "w"),
    ("Saldo", 100, "e"),           # saldo kumulatif audit (basis baru)
    ("PO Menunggu", 96, "e"),      # v3.9.30 — qty PO 32.43 'Menunggu diproses'
    ("Kode IT/RI", 150, "w"),      # v3.12.4 — nomor dokumen IN (IT/RI/PI),
                                      # hanya baris ber-IN ≠ 0
    ("Hasil Audit", 150, "w"),     # ← kolom hasil audit (v3.6)
    ("Catatan Audit", 260, "w"),
]

# Kolom numerik (utk format & filter nilai)
# v3.11 — "SO Kemarin" keluar (kolom tabel dihapus; nilai tetap hidup
# di base utk chip popup/analisa/export-less).
_NUM_COLS = {"Hasil SO", "COM", "Barang Masuk", "IN",
             "Selisih IN", "Saldo", "PO Menunggu"}

# v3.10.1 — FIX P2 (bug hunt 1-c): kolom yang NOLNYA MEANINGFUL — 0
# ditampilkan '0' (bukan '-' paritas _fmt_num): "COM" 0 = pemakaian
# pas balik. Tabel dulu menampilkan '-' utk 0 sah → tak terbedakan
# dari "belum direkam"/"tak ada basis" (NaN) — inkonsisten dgn chip
# popup (_fmt_num_keepzero) & export (menulis 0).
# v3.11 — "SO Kemarin" keluar set (kolom tabel dihapus).
# v3.11.1 — + "Hasil SO" (audit 12-c2 B4): SO tercatat 0 = stok
# terhitung KOSONG (informasi sah) — tabel dulu '-' tak terbedakan
# dari "belum direkam" (NaN), sementara export menulis 0.
_KEEPZERO_COLS = {"COM", "Hasil SO"}

# Warna status — mirror conditional formatting VBA (soft colors)
_STATUS_TAG = {
    "OK (Matching)": "st_ok",
    "OK (Dalam Cut-off)": "st_ok",
    "VALID (Sistem Masuk)": "st_valid",
    "CUT-OFF RESOLVED": "st_cutoff",
    "DEVIASI MURNI": "st_dev",
    # v3.14 — ENGINE AUDIT V2 (adaptasi RULE ENGINE V2): status baru
    "PENDING CUT-OFF": "st_pending",
    "NO MOVEMENT - OPEN BALANCE": "st_openbal",
}

_STATUS_TAG_CFG = {
    # hijau soft — OK (RGB 226,239,218 / 55,86,35)
    "st_ok": {"background": "#e2efda", "foreground": "#375623"},
    # biru soft executive — VALID (RGB 222,235,247 / 31,78,120)
    "st_valid": {"background": "#deebf7", "foreground": "#1f4e78"},
    # kuning soft — CUT-OFF (RGB 255,242,204 / 128,96,0)
    "st_cutoff": {"background": "#fff2cc", "foreground": "#806000"},
    # merah soft — DEVIASI MURNI (RGB 252,228,214 / 198,89,17)
    "st_dev": {"background": "#fce4d4", "foreground": "#c65911"},
    # v3.14 — oranye soft — PENDING CUT-OFF (RGB 252,229,205 / 153,76,0
    # — mirror ApplyStatusFormat VBA class 4)
    "st_pending": {"background": "#fce5cd", "foreground": "#994c00"},
    # v3.14 — kuning soft — NO MOVEMENT - OPEN BALANCE (RGB
    # 255,242,204 / 128,96,0 — mirror ApplyStatusFormat VBA class 5)
    "st_openbal": {"background": "#fff2cc", "foreground": "#806000"},
}

def _tgl_key(t):
    """v3.9.23 — kunci tanggal numerik utk catatan audit (NaN → None;
    int supaya 25.0 == 25 cocok dgn key dict)."""
    try:
        if pd.isna(t):
            return None
    except (TypeError, ValueError):
        return None
    try:
        return int(float(t))
    except (TypeError, ValueError):
        return None

def _join_notes(vba: str, notes) -> str:
    """v3.9.23 (poin B) — gabung catatan engine VBA + catatan otomatis
    app: VBA tetap PERTAMA (isi lama tidak berubah), catatan app
    di-append dipisah ' | '. Catatan VBA '-' dianggap kosong."""
    vba = str(vba).strip() if vba is not None else ""
    if not notes:
        return vba
    app = " | ".join(notes)
    if vba in ("", "-", "nan", "None"):
        return app
    return f"{vba} | {app}"

def _ri_balancing_by_date(in_detail: pd.DataFrame | None) -> dict:
    """v3.9.23 (poin B1) — dokumen RI Balancing per
    {(barang, resto): {tgl: [(nomor, po_period), ...]}} — nomor dokumen
    RI ber-periode PO di luar periode bisnisnya (v3.9.24: 26→25 —
    PO bulan SEBELUM RI tetap satu periode, tak dihitung) + periode
    PO-nya ("2026-08"), dikelompokkan PER TANGGAL dokumennya (catatan
    menempel pada baris tabel bertanggal sama; urut nomor). Logika
    periode = _ri_balancing (doc_codes, tanggal-aware)."""
    out: dict = {}
    if in_detail is None or getattr(in_detail, "empty", True):
        return out
    need = {"Nomor", "Nomor PO", "Nama Barang", "NAMA RESTO", "Tanggal"}
    if not need <= set(getattr(in_detail, "columns", [])):
        return out
    for nomor, nomor_po, b, r, t in zip(in_detail["Nomor"],
                                        in_detail["Nomor PO"],
                                        in_detail["Nama Barang"],
                                        in_detail["NAMA RESTO"],
                                        in_detail["Tanggal"]):
        if _ri_balancing(nomor, nomor_po, t) == "":
            continue
        n = _doc_code_str(nomor)
        if not n:
            continue
        tkey = _tgl_key(t)
        if tkey is None:
            continue
        p_po = _doc_period(nomor_po)
        po_txt = (f" (PO {p_po[0]:04d}-{p_po[1]:02d})"
                  if p_po is not None else "")
        # v3.16.0 — FIX (audit V3 M-2): kunci NORMALIZED — lookup _add
        # memakai nama baris tabel (engine, ternormalisasi); ejaan mentah
        # file 32.24/42.05 tak lagi bikin catatan B1 lenyap di pasangan drift.
        per_pair = out.setdefault(
            (norm_nama_barang_key(str(b)), norm_nama_resto_key(str(r))), {})
        lst = per_pair.setdefault(tkey, [])
        item = (n, po_txt)
        if item not in lst:
            lst.append(item)
    for per_pair in out.values():
        for lst in per_pair.values():
            lst.sort()
    return out

def _duplicated_doc_dates(in_detail: pd.DataFrame | None,
                          dup: dict) -> dict:
    """v3.9.23 (poin B2) — tanggal kemunculan nomor dobel: dari hasil
    duplicated_doc_numbers (pasangan → {nomor: jumlah}), petakan ke
    {(barang, resto): {tgl: [(nomor, jumlah), ...]}} supaya catatan
    "Nomor dobel" menempel pada baris tabel bertanggal dokumen itu
    (urut nomor)."""
    out: dict = {}
    if in_detail is None or getattr(in_detail, "empty", True) or not dup:
        return out
    need = {"Nomor", "Nama Barang", "NAMA RESTO", "Tanggal"}
    if not need <= set(getattr(in_detail, "columns", [])):
        return out
    d = in_detail[in_detail["Nomor"].notna()].copy()
    if d.empty:
        return out
    d["_nomor"] = d["Nomor"].map(_doc_code_str)
    d = d[d["_nomor"].ne("")]
    if d.empty:
        return out
    d["_tgl"] = map_unique(d["Tanggal"], _tgl_key)
    d = d[d["_tgl"].notna()]
    # v3.16.0 — FIX (audit V3 M-2): kunci dup kini NORMALIZED (doc_codes
    # duplicated_doc_numbers di-normalize saat build) — pembanding sisi
    # baris ikut dinormalisasi supaya pasangan drift tetap ketemu;
    # out-key ikut kanonik (sinkron _add lookup engine-normalized).
    d["_b"] = norm_nama_barang_key_series(d["Nama Barang"].astype(str))
    d["_r"] = norm_nama_resto_key_series(d["NAMA RESTO"].astype(str))
    for (b, r), nomors in dup.items():
        sub = d[(d["_b"] == str(b))
                & (d["_r"] == str(r))
                & (d["_nomor"].isin(nomors))]
        if sub.empty:
            continue
        for t, nomor in zip(sub["_tgl"], sub["_nomor"]):
            out.setdefault((str(b), str(r)), {}).setdefault(
                int(t), []).append((str(nomor), int(nomors[str(nomor)])))
    for per_pair in out.values():
        for lst in per_pair.values():
            lst.sort()
            # dedup (dokumen dobel muncul di >1 tanggal → tiap tanggal
            # cukup satu entri)
            seen = set()
            lst[:] = [x for x in lst if not (x[0] in seen or seen.add(x[0]))]
    return out

def _fmt_num(val) -> str:
    """Format angka: 0 → '-', ribuan koma, negatif dalam kurung (merah via tag)."""
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return "-"
    try:
        if pd.isna(val):
            return "-"
    except (TypeError, ValueError):
        pass
    try:
        v = float(val)
    except (TypeError, ValueError):
        return str(val)
    if v == 0:
        return "-"
    # FIX C-03: format angka gaya Indonesia — 1.234.567 / 1.234,5
    # (sebelumnya koma gaya Inggris: 1,234,567 / 1,234.5).
    if v == int(v):
        s = fmt_int_id(v)
    else:
        s = f"{v:,.1f}".replace(",", "\u00a0").replace(".", ",").replace("\u00a0", ".")
    if v < 0:
        return f"({s[1:]})"
    return s

def _fmt_num_keepzero(val) -> str:
    """v3.10 — varian _fmt_num utk nilai yang NOLNYA MEANINGFUL (chip
    popup 'SO Kemarin' / 'COM'): 0 → '0' (SO kemarin 0 = stok memang
    kosong kemarin; COM 0 = pemakaian pas balik); hanya None/NaN → '-'.
    Sisanya identik _fmt_num (ribuan Indonesia, negatif kurung)."""
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return "-"
    try:
        if pd.isna(val):
            return "-"
    except (TypeError, ValueError):
        pass
    try:
        v = float(val)
    except (TypeError, ValueError):
        return str(val)
    if v == 0:
        return "0"
    if v == int(v):
        s = fmt_int_id(v)
    else:
        s = f"{v:,.1f}".replace(",", "\u00a0").replace(".", ",").replace("\u00a0", ".")
    if v < 0:
        return f"({s[1:]})"
    return s

def _raw_num(arr, i):
    """FIX 6d2-01 — nilai numerik MENTAH kolom numpy (None bila kolom tak
    ada / NaN/invalid) — utk chip ringkasan popup Rincian IN: nilai display
    diformat _fmt_num Indonesia ('1.500') dan TIDAK boleh di-parse ulang
    dengan float EN (1.5 — salah skala 1000×)."""
    if arr is None:
        return None
    try:
        v = arr[i]
        if pd.isna(v):
            return None
        return float(v)
    except (TypeError, ValueError, IndexError):
        return None

def _fmt_tgl_ui(val) -> str:
    """Label tanggal utk TABEL & daftar nilai filter: '25•' / '5'
    (string — paritas _fmt_int lama utk positif supaya kecocokan ⧩
    filter header dgn nilai TERFORMAT tetap konsisten; NaN → '')."""
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return ""
    lab = tgl_label(val)
    return lab if isinstance(lab, str) else str(lab)

def _format_col_values(col: str, series: pd.Series) -> pd.Series:
    """Format satu kolom DataFrame → string tampilan (dipakai filter header
    & render — nilai filter selalu identik dgn yang tampil di tabel).
    v3.10.1 — "SO Kemarin"/"COM" pakai _fmt_num_keepzero (0 meaningful).
    v3.11.1 — Tanggal bulan-lalu ber-label '25•' (audit 12-c2 B2 —
    konvensi pivot; angka minus mentah tak terbaca; entry rentang
    tetap numerik −25..−31).
    v3.12.4 — "Kode IT/RI": teks kode dokumen; kosong → '-' (paritas
    kolom teks lain: KATEGORI/Satuan '-' saat tak ada)."""
    if col == "Tanggal":
        return map_unique(series, _fmt_tgl_ui)
    if col == "Kode IT/RI":
        # v3.12.4 — '' (baris tanpa IN ≠ 0) → '-' agar terbedakan dari
        # sel kosong literal & konsisten dgn gaya kolom teks tabel.
        return (series.fillna("").astype(str)
                .replace({"": "-", "nan": "-", "None": "-"}))
    if col in _KEEPZERO_COLS:
        return map_unique(series, _fmt_num_keepzero)
    if col in _NUM_COLS:
        return map_unique(series, _fmt_num)
    return series.astype(str)



class InSelisihEngineMixin:
    """Engine rekap selisih IN (base compute · analisa · audit notes · detail) — ekstraksi verbatim dari InSelisihView Tk."""

    # ------------------------------------------------------- COMPUTE ----
    def _compute_base(self, data: pd.DataFrame | None = None,
                      audit_df: pd.DataFrame | None = None,
                      in_detail: pd.DataFrame | None | bool = False
                      ) -> pd.DataFrame:
        """Bangun tabel tampilan dari hasil audit fn_audit (data app) +
        map Satuan/KATEGORI (v3.6).
        FIX D-01: data/audit_df bisa di-pass eksplisit (identitas pra-
        capture worker) — default membaca self.* (kompatibel test).
        v3.9.23 (poin B — "catatan Audit pada tab rekap selisih IN"):
        kolom Catatan Audit DIPERKAYA catatan otomatis app (RI
        Balancing / Nomor Dobel / Selisih IN / BM kosong) —
        ditambahkan SETELAH catatan engine VBA (dipisah ' | '),
        sehingga isi VBA asli tidak berubah; in_detail default =
        self.in_detail (sentinel False = tanpa enrichment, utk
        pemanggil lama/test yang tak peduli)."""
        df = self.audit_df if audit_df is None else audit_df
        if df is None or df.empty:
            return pd.DataFrame()
        data = self.data if data is None else data
        if in_detail is False:
            in_detail = self.in_detail
        if data is not None and not data.empty:
            self._ensure_maps(data)

        # v3.10 — deteksi format audit: kolom basis "SO kemarin" hadir
        # (pipeline v3.10) → "Barang Masuk" = BM rekap display ("Qty BM
        # Rekap"; v3.11.5: slot "Qty SO Harian" = BM hadir kembali di
        # output fn_audit — dua kolom itu kini identik isinya, "Qty BM
        # Rekap" tetap dibaca duluan). Format LAMA (test / pemanggil
        # lama tanpa kolom v3.10) → fallback slot lama (BM rekap
        # juga isinya — perilaku identik pra-v3.10).
        # v3.11.5 — flag basis v3.10 TIDAK lagi dipakai di jalur ini
        # (Selisih IN = BM − IN di semua format — narasi catatan selalu
        # jalur lama).
        # v3.10.1 — FIX P2 (bug hunt 1-b): kolom BM di-GUARD (frame v3.10
        # PARSIAL — punya "Qty SO Kemarin" tapi tanpa "Qty BM Rekap" —
        # dulu KeyError 'Qty BM Rekap' → seluruh tabel gagal via on_error;
        # kini degrade kolom NA '-' seperti kolom v3.10 lain).
        _bm_col = None
        if "Qty BM Rekap" in df.columns:
            _bm_col = "Qty BM Rekap"
        elif "Qty SO Harian" in df.columns:
            _bm_col = "Qty SO Harian"

        def _num_or_na(src_col: str) -> pd.Series:
            """Kolom numerik v3.10 — hilang di format lama → NA (tampil
            '-' / sel kosong export, konsisten 'Hasil SO')."""
            if src_col in df.columns:
                return pd.to_numeric(df[src_col], errors="coerce")
            return pd.Series([pd.NA] * len(df), index=df.index,
                             dtype="Float64")

        out = pd.DataFrame({
            "Resto": df["Resto"].astype(str),
            "Tanggal": pd.to_numeric(df["Tanggal"], errors="coerce"),
            "Nama Barang": df["Nama Item"].astype(str),
            "Hasil SO": pd.to_numeric(df["Hasil SO"], errors="coerce"),
            # v3.11.5 — BM rekap kembali jadi BASIS selisih (rumus lama);
            # ΔSO/SO Kemarin tetap sbg kolom bantu (COM + analisa + chip
            # popup).
            # (FIX: else-branch WAJIB df["Qty SO Harian"] — literal string
            # di-pd.to_numeric = NaN kolom penuh, BM legacy lenyap.)
            "Barang Masuk": (pd.to_numeric(df[_bm_col], errors="coerce")
                             if _bm_col is not None else
                             pd.Series([pd.NA] * len(df),
                                       index=df.index, dtype="Float64")),
            "SO Kemarin": _num_or_na("Qty SO Kemarin"),
            "COM": _num_or_na("Qty COM"),
            "IN": pd.to_numeric(df["Penerimaan Sistem"], errors="coerce"),
            # v3.11.5 — Selisih IN = Selisih Harian engine; nilainya =
            # BM − IN (rumus lama dipulihkan; slot engine = BM rekap).
            "Selisih IN": pd.to_numeric(df["Selisih Harian"],
                                         errors="coerce"),
            "Saldo": pd.to_numeric(df["Saldo Kumulatif"], errors="coerce"),
            # v3.9.30 — qty PO 'Menunggu diproses' per pasangan (kolom
            # ditambah fn_audit saat pipeline membawa Rincian PO 32.43;
            # audit_df lama/test tanpa kolom → NA → tampil '-')
            "PO Menunggu": (pd.to_numeric(df["Qty PO Menunggu"],
                                           errors="coerce")
                             if "Qty PO Menunggu" in df.columns else
                             pd.Series([pd.NA] * len(df),
                                       index=df.index, dtype="Float64")),
            # v3.12.4 — kode dokumen penerimaan (IT/RI/PI) per baris
            # ber-IN ≠ 0; frame audit lama/test tanpa kolom → '' → '-'.
            "Kode IT/RI": (df["Kode IT/RI"].fillna("").astype(str)
                           if "Kode IT/RI" in df.columns else
                           pd.Series([""] * len(df), index=df.index,
                                     dtype="object")),
            "Hasil Audit": df["Status Analisis Audit"].astype(str),
            # v3.9.33 — AUDIT FIX (48-e): NaN/None di kolom catatan engine
            # jangan jadi literal 'nan'/'None' setelah astype(str) —
            # dinolkan di SUMBER (sel tampil kosong, export bersih, dan
            # _join_notes konsisten di kedua jalur dgn/tanpa catatan app;
            # dulu baris tanpa catatan tampil 'nan' di kolom Catatan
            # Audit + ikut ke export).
            "Catatan Audit": (df["Detail & Catatan Audit"]
                              .where(df["Detail & Catatan Audit"].notna(),
                                     "")
                              .astype(str)),
        })
        # v3.8: komponen IN per sumber (utk 💾 Export per resto — kolom
        # Kiriman HO / Kiriman Supplier / Pembelian by Resto; tidak
        # ditampilkan di tabel, hanya dibawa oleh base)
        for col_out, col_in in (("42.05", "Qty SJ"),
                                 ("32.24", "Qty RI"),
                                 ("99.01", "Qty Pembelian")):
            out[col_out] = pd.to_numeric(df.get(col_in),
                                         errors="coerce") \
                if col_in in df.columns else pd.Series(
                    [pd.NA] * len(out), dtype="Float64")
        # v3.10 — kolom bantu analisa (TIDAK ditampilkan di tabel — sumber
        # seksi 📈 Anomali ΔSO / COM Minus mode Analisa; format lama → NA):
        # "Delta SO" = ΔSO mentah; "Qty BK" = barang keluar 42.15 per baris.
        for col_out, col_in in (("Delta SO", "Qty Delta SO"),
                                 ("Qty BK", "Qty BK")):
            out[col_out] = _num_or_na(col_in)
        out.insert(3, "KATEGORI",
                   [self._kategori_map.get(norm_nama_barang_key(b), "-")
                    for b in out["Nama Barang"]])
        out["Satuan"] = [self._satuan_map.get(
                              (norm_nama_barang_key(b),
                               norm_nama_resto_key(r)), "-")
                          for b, r in zip(out["Nama Barang"],
                                          out["Resto"])]
        # v3.23.42 — kolom presentasi "Selisih IN (Satuan Besar)"
        # + v3.23.43 "Rasio Satuan" (TEKS; task §3/§4/§6): ambil nilai
        # selisih ASLI lalu uraikan ke kemasan terbesar valid via
        # conversion map audit_result['konversi_map'] (satuan baris
        # divalidasi == satuan dasar peta dulu — tak valid → nilai asli
        # + satuan baris; rasio HANYA dari peta, per-barang, tanpa
        # hardcode; pasangan konflik dibuang, rasio kolom baru → '-').
        # Kolom numerik "Selisih IN" TIDAK disentuh — perhitungan
        # saldo/analisa/export numerik tetap memakai angka asli.
        # Tk legacy: getattr default None → jalur fallback jujur
        # (Tk load_data kini juga menyimpan audit_result — parity).
        _besar, _rasio = build_satuan_besar_columns(
            out["Selisih IN"].tolist(), out["Nama Barang"].tolist(),
            out["Satuan"],
            (getattr(self, "audit_result", None) or {})
            .get("konversi_map"))
        out[KOLOM_SATUAN_BESAR] = _besar
        out[KOLOM_RASIO_SATUAN] = _rasio
        # v3.23.58 — KOLOM PRESENTASI "Keterangan": diagnosis BM vs IN
        # per baris ("Belum input Barang Masuk" / "Belum Terima Gis" /
        # "Selisih" / kosong bila cocok) — TEKS; sumber = kolom base BM
        # + komponen 42.05/32.24/99.01 + Selisih IN ASLI (angka tidak
        # dihitung ulang; kolom numerik tak tersentuh). Guard BM-tak-
        # diketahui parity B4/S-20 (kolom BM ALL-NaN → jangan tuduh
        # "belum input"). Lihat src/business/keterangan_selisih.py.
        # v3.23.60 — bukti per baris (task §1–§4): Qty BK 42.15 Kirim
        # (Retur: ABS(Selisih IN) == ABS(Qty BK)) · bukti dokumen RI./
        # IT. pasangan dari detail IN ("Belum Terima Gis" HANYA dengan
        # bukti RI. — task §2; dokumen IT. → diagnosis "Selisih
        # Kiriman", bukan tuduhan otomatis — task §3) · peta
        # penerimaan pemindahan 42.15 sisi TERIMA (audit_result
        # 'gis_terima_map' → "Kemungkinan GIS dari Resto Lain").
        # Angka sumber BM/IN/Selisih/BK TIDAK dihitung ulang.
        _ri_pairs = doc_prefix_pairs(in_detail, "RI.")
        _it_pairs = doc_prefix_pairs(in_detail, "IT.")
        _gis_map = ((getattr(self, "audit_result", None) or {})
                    .get("gis_terima_map") or {})
        _rk = norm_nama_resto_key_series(out["Resto"].astype(str))
        _bk_key = norm_nama_barang_key_series(out["Nama Barang"].astype(str))
        _tgl_num = pd.to_numeric(out["Tanggal"], errors="coerce")
        _ri_flags, _it_flags, _gis_qty = [], [], []
        for _r, _b, _t in zip(_rk, _bk_key, _tgl_num):
            _ri_flags.append((_b, _r) in _ri_pairs)
            _it_flags.append((_b, _r) in _it_pairs)
            _g = _gis_map.get((_r, _b, int(_t))) if pd.notna(_t) else None
            _gis_qty.append(float(_g) if _g is not None else 0.0)
        out[KOLOM_KETERANGAN] = build_keterangan_column(
            out["Barang Masuk"], out["42.05"], out["32.24"],
            out["99.01"], out["Selisih IN"],
            qty_bk=(out["Qty BK"] if "Qty BK" in out.columns else None),
            ri_ctx=_ri_flags, it_ctx=_it_flags, gis_ctx=_gis_qty)
        # v3.9.23 (poin B) — CATATAN AUDIT OTOMATIS: catatan app
        # (RI Balancing · Nomor Dobel · Selisih IN · BM kosong)
        # di-APPEND ke catatan engine VBA (" | "); catatan VBA asli
        # tetap di posisi pertama — isi lama tidak berubah.
        # v3.11.5 — basis_v310 SELALU False: narasi B3 kembali ke bentuk
        # lama "IN a > BM b" (BM kini basis selisih) & B4b "SO belum
        # direkam" INERT lagi (selisih BM−IN tak menunggu input SO).
        # Param tetap ada (kompatibel pemanggil lama; jalur ΔSO hanya
        # relevan bila basis v3.10..3.11.4 dipakai lagi).
        _notes = self._build_audit_notes(out, in_detail,
                                         basis_v310=False)
        if _notes:
            # v3.23.5 — AUDIT FIX 1-f#2 (deep audit): lookup kunci di-
            # NORMALISASI (mirror _add — pipeline fn_audit mengirim nama
            # kanonik, tapi pemanggil dgn frame format-lama ('mlgpar',
            # 'Gula (V.20)') dulu kehilangan SEMUA catatan B1-B5 senyap;
            # kelas drift yang di-fixed M-2 di sisi build tapi tidak di
            # sisi baca).
            out["Catatan Audit"] = [
                _join_notes(vba, _notes.get(
                    (norm_nama_resto_key(str(r)), _tgl_key(t),
                     norm_nama_barang_key(str(b)))))
                for vba, r, t, b in zip(out["Catatan Audit"],
                                        out["Resto"], out["Tanggal"],
                                        out["Nama Barang"])
            ]
        return out

    def _build_audit_notes(self, out: pd.DataFrame,
                           in_detail: pd.DataFrame | None,
                           basis_v310: bool = False) -> dict:
        """v3.9.23 (poin B — user: "catatan Audit pada tab rekap
        selisih IN") — catatan audit OTOMATIS per baris tabel
        (Resto, Tanggal, Nama Barang), dihitung dari detail dokumen
        IN per-dokumen + angka baris itu sendiri:

        B1 · RI Balancing — dokumen IN pada baris itu yang bulan
            Nomor RI-nya ≠ bulan Nomor PO-nya (logika sama popup
            Rincian IN v3.9.19, kini di modul bersama doc_codes):
            "RI Balancing: RI.2026.10.10354 (PO 2026-08)" — maks 2
            nomor dituliskan, sisanya dihitung.
        B2 · Nomor Dobel — nomor dokumen sama muncul >1 baris utk
            pasangan (barang, resto) yang sama = input ganda /
            sheet kembar (gejala audit 37-a R2 — fn_9901 membaca
            semua sheet): "Nomor dobel: IT.2026.09.00123 ×2".
        B3 · Selisih IN — BM (input rekap harian) ≠ IN (penerimaan
            sistem): "Selisih IN (3) (IN 13 > BM 10)" — tanda & arah
            perbedaan langsung terbaca tanpa buka popup (minus gaya
            kurung akuntan _fmt_num — kontrak §B2 test_ui_redesign).
        B4 · BM kosong — BM 0 padahal IN sistem > 0 (input rekap
            belum diisi — data quality, mirror temuan audit 37-a
            R1): "BM 0 padahal IN 13 (input rekap belum diisi)".
        B4b · SO belum direkam (v3.10 basis "SO kemarin" — INERT sejak
            v3.11.5: rumus lama BM−IN tidak bergantung SO; hanya relevan
            bila basis v3.10..3.11.4 dipakai): baris beraktivitas IN tapi
            Hasil SO kosong → ΔSO tak diketahui → Selisih IN bulan baru
            tampak −IN penuh (gantung semu) sampai SO diisi: "SO belum
            direkam (ΔSO tak diketahui — selisih menunggu input SO)".
        B5 · COM minus (v3.10) — pemakaian aktual COM = SO(t−1) + IN
            − BK − SO(t) < 0 (barang "muncul dari mana-mana" —
            sinyal kuat input SO salah/kurang): "COM −n (pemakaian
            negatif — cek input SO)".

        Return dict {(resto, tgl_num, barang): [note, ...]} — baris
        tanpa temuan tidak masuk (catatan VBA tetap sendirian).
        Angka mengikuti format Indonesia _fmt_num (identik kolom
        tabel, filter ⧩ tetap konsisten dgn tampilan).
        """
        if out is None or out.empty:
            return {}
        notes: dict = {}

        def _add(r, t, b, note):
            # v3.16.0 — FIX (audit V3 M-2): kunci NORMALIZED — baris tabel
            # (engine) ber-nama kanonik; peta B1/B2 juga kanonik sejak
            # perbaikan ini → catatan menempel di pasangan drift juga.
            notes.setdefault(
                (norm_nama_resto_key(str(r)), _tgl_key(t),
                 norm_nama_barang_key(str(b))), []).append(note)

        # --- B1: RI Balancing (per tanggal — dokumen milik baris itu) ---
        rib = _ri_balancing_by_date(in_detail)
        if rib:
            for (b, r), per_tgl in rib.items():
                for t, docs in per_tgl.items():
                    shown = [f"{n}{po}" for n, po in docs[:2]]
                    extra = len(docs) - len(shown)
                    txt = ", ".join(shown)
                    if extra > 0:
                        txt += f" (+{extra})"
                    _add(r, t, b, f"RI Balancing: {txt}")

        # --- B2: Nomor dobel (level pasangan; baris bertanggal dokumen
        #     itu yang diberi catatan — dobel berdampak di tanggal itu) ---
        dup = duplicated_doc_numbers(in_detail)
        if dup:
            _dup_at = _duplicated_doc_dates(in_detail, dup)
            for (b, r), per_tgl in _dup_at.items():
                for t, items_ in per_tgl.items():
                    shown = [f"{n} ×{c}" for n, c in items_[:2]]
                    extra = len(items_) - len(shown)
                    txt = ", ".join(shown)
                    if extra > 0:
                        txt += f" (+{extra})"
                    _add(r, t, b, f"Nomor dobel: {txt}")

        # --- B3 + B4: dari angka baris tabel itu sendiri (vektor) ---
        # B4 DIDAHULUKAN dari B3 (Selisih = BM − IN identitas aljabar
        # — bila BM 0 & IN > 0 maka selisih PASTI ≠ 0, dan diagnosis
        # yang benar bukan "selisih angka" melainkan "input rekap belum
        # diisi"; B3 umum hanya bila BM & IN sama-sama terisi).
        # v3.10.1 — FIX P1 (bug hunt 1-a/1-b): narasi v3.10 jujur ke basis
        # ΔSO−IN — pertidaksamaan lama "IN a > BM b" bisa PALSU (BM kini
        # kolom display, bukan basis: probe "Selisih IN 20 (BM 10 > IN
        # 13)"). ΔSO diketahui → arah membandingkan ΔSO vs IN; ΔSO tak
        # diketahui → catatan basis (bukan pertidaksamaan ngawur).
        # v3.11.5 — KEMBALI KE RUMUS LAMA: pemanggilan utama SELALU
        # basis_v310=False → jalur narasi lama "IN a > BM b" (BM kembali
        # jadi basis); cabang ΔSO hanya utk kompatibilitas basis
        # v3.10..3.11.4 bila dipakai lagi.
        bm_raw = pd.to_numeric(out["Barang Masuk"], errors="coerce")
        bm = bm_raw.fillna(0).to_numpy(dtype="float64")
        # v3.14.1 — FIX S-20 (audit): B4 ("BM 0 padahal IN … (input rekap
        # belum diisi)") hanya bila data BM (penerimaan rekap) ADA di
        # cakupan tabel. Kolom "Barang Masuk" ALL-NaN = sumber rekap BM
        # tidak ada/tak terbaca sama sekali (bm_agg kosong di
        # build_audit_input / format audit lama tanpa kolom BM) — BM TIDAK
        # DIKETAHUI, bukan 0: dulu fillna(0) menyamarkan absennya data →
        # SEMUA baris ber-IN dituduh "input rekap belum diisi" (false
        # positive). Baris per-baris NaN tetap sah didiagnosis B4 bila
        # kolom punya ≥1 nilai tercatat (rekap BM ada utk pasangan/tanggal
        # lain — baris ini memang belum diisi).
        _bm_ada = bool(bm_raw.notna().any())
        ins = pd.to_numeric(out["IN"], errors="coerce") \
            .fillna(0).to_numpy(dtype="float64")
        sel = pd.to_numeric(out["Selisih IN"], errors="coerce") \
            .fillna(0).to_numpy(dtype="float64")
        dsov = (pd.to_numeric(out["Delta SO"], errors="coerce")
                .to_numpy(dtype="float64")
                if "Delta SO" in out.columns else None)
        # v3.10 — B4b (Hasil SO kosong) & B5 (COM minus): kolom mungkin
        # tak ada di format lama → penuh NaN → catatan tak pernah muncul.
        sov = (pd.to_numeric(out["Hasil SO"], errors="coerce")
               .to_numpy(dtype="float64") if "Hasil SO" in out.columns
               else None)
        comv = (pd.to_numeric(out["COM"], errors="coerce")
                .to_numpy(dtype="float64") if "COM" in out.columns
                else None)

        def _nz(v) -> str:
            # v3.11.1 — FIX P3 (audit 12-c2 B5): angka 0 di NARASI dicetak
            # '0' (bukan '-' — narasi lama "IN - > ΔSO (200)" tak
            # terbaca; 0 = IN/ΔSO/BM nihil adalah informasi).
            return "0" if float(v) == 0 else _fmt_num(v)

        for i in range(len(out)):
            r = out["Resto"].iat[i]
            b = out["Nama Barang"].iat[i]
            t = out["Tanggal"].iat[i]
            if comv is not None and not np.isnan(comv[i]) and comv[i] < 0:
                # v3.10.1 — FIX P2 (bug hunt 1-b): 'COM -n' di NARASI (dulu
                # 'COM (n)' — kurung akuntan tabel jadi aneh di kalimat).
                _add(r, t, b,
                     f"COM -{_fmt_num(abs(comv[i]))} (pemakaian negatif — "
                     f"cek input SO)")
            if (basis_v310 and sov is not None and np.isnan(sov[i])
                    and ins[i] > 0):
                # v3.10.1 — FIX P2 (bug hunt 1-b): B4b hanya utk format
                # v3.10 — di basis lama BM−IN selisih TIDAK bergantung SO,
                # klaim "ΔSO tak diketahui" salah.
                _add(r, t, b,
                     "SO belum direkam (ΔSO tak diketahui — selisih "
                     "menunggu input SO)")
            if _bm_ada and bm[i] == 0 and ins[i] > 0:
                _add(r, t, b,
                     f"BM 0 padahal IN {_fmt_num(ins[i])} "
                     f"(input rekap belum diisi)")
            elif sel[i] != 0:
                if basis_v310:
                    if dsov is not None and not np.isnan(dsov[i]):
                        arah = (f"IN {_nz(ins[i])} > "
                                f"ΔSO {_nz(dsov[i])}"
                                if sel[i] < 0 else
                                f"ΔSO {_nz(dsov[i])} > "
                                f"IN {_nz(ins[i])}")
                    else:
                        arah = ("basis SO kemarin tak ada (ΔSO belum "
                                "dapat dihitung)")
                else:
                    arah = (f"IN {_nz(ins[i])} > BM {_nz(bm[i])}"
                            if sel[i] < 0 else
                            f"BM {_nz(bm[i])} > IN {_nz(ins[i])}")
                # v3.23.5 — AUDIT 1-f#3 DITOLAK: format minus '(3)'
                # adalah KONTRAK terkunci test_ui_redesign §B2
                # ("Selisih IN (3) (IN 13 > BM 10)") — docstring B3
                # ('Selisih IN −3') yang basi; docstring diperbaiki,
                # perilaku TIDAK berubah.
                _add(r, t, b,
                     f"Selisih IN {_fmt_num(sel[i])} ({arah})")
        return notes

    # ---------------------------------------------- ANALISA MODE (v3.10)
    def _compute_analisa_rows(self, f: pd.DataFrame | None) -> dict:
        """v3.11.31 — ANALISA SELISIH per (Resto, Barang, Tanggal).

        Menggantikan _compute_analisa 6-seksi (v3.10-v3.11.30) — user:
        "aku pengen ditampilkan selisih resto dan nama barang dan tanggal.
        hapus aja analisa analisa sebelum nya ganti dengan yang baru."

        Sumber = frame TERFILTER rentang tanggal + \u23a9 + filter Resto
        (PRA checkbox 'Hanya Selisih \u2260 0' — analisa tetap melihat
        SEMUA baris bermasalah walau checkbox display menyaring tabel).
        Return list baris {(resto, tgl_label, barang, selisih_float,
        kategori)} urut |selisih| \u2193 + ringkasan (n_total, n_selisih,
        sum_abs, n_resto, n_barang). tgl_label = _fmt_tgl_ui ('25\u2022'
        / '5') — paritas tabel utama."""
        out: dict = {"rows": [], "rows_besar": [], "rows_rasio": [],
                     "rows_keterangan": [],
                     "n_total": 0, "n_selisih": 0, "sum_abs": 0.0,
                     "n_resto": 0, "n_barang": 0}
        if f is None or f.empty or "Selisih IN" not in f.columns:
            return out
        out["n_total"] = len(f)
        sel = pd.to_numeric(f["Selisih IN"], errors="coerce").fillna(0.0)
        mask = sel != 0.0
        fa = f.loc[mask].copy()
        if fa.empty:
            return out
        sela = sel.loc[mask]
        fa = fa.assign(_sel=sela.to_numpy(),
                       _abs=sela.abs().to_numpy())
        fa = fa.sort_values("_abs", ascending=False).reset_index(drop=True)
        _have = set(fa.columns)

        def _col(name: str, default: str = "") -> list:
            return (fa[name].astype(str).tolist() if name in _have
                    else [default] * len(fa))

        resto = _col("Resto")
        barang = _col("Nama Barang")
        kategori = _col("KATEGORI")
        tgl_raw = (pd.to_numeric(fa["Tanggal"], errors="coerce")
                   if "Tanggal" in _have
                   else pd.Series([float("nan")] * len(fa)))
        tgl_lab = [_fmt_tgl_ui(v) for v in tgl_raw.tolist()]
        selisih = fa["_sel"].astype(float).tolist()
        out["rows"] = list(zip(resto, tgl_lab, barang, selisih, kategori))
        # v3.23.42 — baris satuan-besar SEJAJAR rows (key terpisah:
        # Tk legacy membongkar rows sbg 5-tuple — kontrak payload lama
        # DIPERTAHANKAN; view Qt mem-zip keduanya utk kolom analisa).
        out["rows_besar"] = (fa[KOLOM_SATUAN_BESAR].astype(str).tolist()
                             if KOLOM_SATUAN_BESAR in _have
                             else [""] * len(fa))
        # v3.23.43 — baris rasio satuan SEJAJAR rows_besar (kolom
        # "Rasio Satuan" mode 📈 Analisa — kontrak 5-tuple tetap utuh).
        out["rows_rasio"] = (fa[KOLOM_RASIO_SATUAN].astype(str).tolist()
                             if KOLOM_RASIO_SATUAN in _have
                             else [""] * len(fa))
        # v3.23.58 — baris keterangan SEJAJAR rows_besar/rows_rasio
        # (kolom "Keterangan" mode 📈 Analisa — kontrak rows 5-tuple
        # tetap utuh; view Qt mem-zip utk kolom analisa).
        out["rows_keterangan"] = (fa[KOLOM_KETERANGAN].astype(str).tolist()
                                  if KOLOM_KETERANGAN in _have
                                  else [""] * len(fa))
        out["n_selisih"] = len(fa)
        out["sum_abs"] = float(fa["_abs"].sum())
        out["n_resto"] = (fa["Resto"].nunique()
                          if "Resto" in _have else 0)
        out["n_barang"] = (fa["Nama Barang"].nunique()
                           if "Nama Barang" in _have else 0)
        return out

    def _ensure_maps(self, df):
        """Lookup satuan per (barang, resto) + kategori per barang (v3.5).

        v3.16.0 — FIX (audit V3 M-3): kunci map kini KANONIK
        (norm_nama_barang_key × norm_nama_resto_key) — sebelumnya RAW
        ejaan perwakilan append1 sedangkan lookup memakai nama ENGINE
        (UPPER-normalized) → pasangan drift ('Gula (V.20)' vs
        'GULA (V.20)') tampil '-' di kolom KATEGORI & Satuan tabel
        DAN export-nya; kini kategori/satuan tetap nyambung apa pun
        ejaannya (lookup sisi engine juga dinormalisasi — idempoten)."""
        if not self._satuan_map and "SATUAN" in df.columns:
            sat = (df[["Nama Barang", "NAMA RESTO", "SATUAN"]]
                   .dropna(subset=["SATUAN"])
                   .drop_duplicates(subset=["Nama Barang", "NAMA RESTO"],
                                    keep="first"))
            self._satuan_map = {
                (norm_nama_barang_key(str(b)), norm_nama_resto_key(str(r))):
                    str(s)
                for b, r, s in zip(sat["Nama Barang"], sat["NAMA RESTO"],
                                   sat["SATUAN"])
            }
        if not self._kategori_map and "KATEGORI" in df.columns:
            kat = (df[["Nama Barang", "KATEGORI"]]
                   .dropna(subset=["KATEGORI"])
                   .drop_duplicates(subset=["Nama Barang"], keep="first"))
            self._kategori_map = {
                norm_nama_barang_key(str(b)): str(k)
                for b, k in zip(kat["Nama Barang"], kat["KATEGORI"])
            }

    def _prepare_rows(self, st: dict) -> dict:
        base = self._cached_base
        if base is None or base.empty:
            return {"items": [], "status": "Tidak ada data."}

        # v3.9.72 — FIX 5 (audit UX 2-b): total baris base (pra filter
        # tanggal/⧩/checkbox) — utk status "n dari N baris" (parity
        # pivot "terfilter X/Y").
        _total_base_rows = len(base)

        f = base
        # rentang tanggal — display-only (audit dihitung dari data penuh;
        # ini hanya menyembunyikan baris dari tampilan)
        if st["tgl_start"] is not None and st["tgl_end"] is not None:
            # v3.11.1 — FIX P1 (audit 12-c2 B1): rentang KRONOLOGIS —
            # numerik mentah membuang hari 26•..31• saat start=−25.
            f = f[tgl_range_mask(f["Tanggal"],
                                 st["tgl_start"], st["tgl_end"])]

        # v3.17.0 — snapshot konteks PRA-⧩ `f_ctx` (dasar chip SELISIH
        # TERBANYAK barang×resto v3.11.8) DIHAPUS bersama strip-nya.

        # filter header ⧩ — kecocokan nilai TERFORMAT (identik dgn
        # yang tampil di tabel).
        # FIX 6d2-02 — kolom 'Resto' DIKECUALIKAN dari loop dan diterapkan
        # SETELAH snapshot f_pre: SKOR RESTO dihitung dari frame
        # PRA-FILTER-RESTO (rentang tanggal + ⧩ kolom lain + varian MODE
        # HITUNG tetap kontekstual) supaya leaderboard TIDAK kolapse ke 1
        # resto saat barisnya diklik (klik = fokus TABEL ke resto itu,
        # bukan menyusutkan papan skor — medali '#1' dari 1 peserta
        # menyesatkan); highlight is_active _render_resto_scores jadi
        # benar-benar berfungsi (dulu dead: board terfilter Resto hanya
        # memuat resto aktif sendiri).
        _resto_sel = st["col_sel"].get("Resto")
        for col, sel in st["col_sel"].items():
            if col == "Resto":
                continue
            if col in f.columns:
                fmt = _format_col_values(col, f[col])
                # v3.12.1 — FIX filter: label ATAU mentah (pola v3.11.10)
                f = f[filter_disp_mask(fmt, sel)]

        # v3.9.55 — F3: snapshot frame pra-only_selisih (dasar SKOR RESTO
        # — baris selisih sama baik checkbox aktif / tidak).
        # FIX 6d2-02 — kini juga pra-filter-Resto (lihat komentar di atas).
        f_pre = f

        if _resto_sel is not None and "Resto" in f.columns:
            fmt_r = _format_col_values("Resto", f["Resto"])
            # v3.12.1 — FIX filter: label ATAU mentah (pola v3.11.10)
            f = f[filter_disp_mask(fmt_r, _resto_sel)]

        # v3.10 — snapshot konteks analisa: POST rentang tanggal + ⧩ +
        # filter Resto, PRA checkbox 'Hanya Selisih ≠ 0' (analisa memang
        # tentang baris bermasalah — checkbox display tidak boleh
        # mengosongkan mode 📈 Analisa).
        f_analisa = f

        if st["only_selisih"] and "Selisih IN" in f.columns:
            sv = pd.to_numeric(f["Selisih IN"], errors="coerce").fillna(0)
            f = f[sv != 0]

        # v3.9.55 — F3: SKOR RESTO (user: "Beri Skor per resto dengan
        # selisih terbanyak ... Selisih terbanyak di tiap tanggal dan di
        # keseluruhan tanggal") — dihitung dari frame TERFILTER rentang
        # tanggal + ⧩ lain (konteks apa yang sedang dilihat) KECUALI
        # filter Resto (FIX 6d2-02 — klik leaderboard tak boleh
        # menyusutkan papan skor; baris resto aktif di-highlight);
        # baris selisih = Selisih IN ≠ 0 (tak terpengaruh checkbox
        # 'Hanya Selisih ≠ 0' — skor selalu tentang baris bermasalah).
        # SKOR = jumlah ITEM selisih + jumlah TANGGAL terdampak
        # (bonus kronis: resto yang selisih TIAP tanggal periode 1-14
        # [14 item + 14 tgl = 28] mengungguli resto 1-tanggal-5-item [5+1
        # = 6] — persis contoh user). Diurut skor ↓, item ↓, nama resto ↑.
        resto_scores = []
        try:
            if "Selisih IN" in f_pre.columns:
                _sv3 = pd.to_numeric(f_pre["Selisih IN"],
                                     errors="coerce").fillna(0)
                _sel = f_pre[_sv3 != 0]
                if not _sel.empty:
                    _t_all = pd.to_numeric(f_pre["Tanggal"],
                                           errors="coerce")
                    _n_tgl_range = int(_t_all.dropna().nunique())
                    _resto_s = _sel["Resto"].astype(str)
                    _tgl_s = pd.to_numeric(_sel["Tanggal"],
                                           errors="coerce")
                    _grp = _sel.assign(_r=_resto_s, _t=_tgl_s).groupby("_r")
                    for resto, gdf in _grp:
                        n_items = len(gdf)
                        n_dates = int(gdf["_t"].dropna().nunique())
                        sum_abs = float(
                            pd.to_numeric(gdf["Selisih IN"],
                                          errors="coerce").abs().sum())
                        resto_scores.append({
                            "resto": resto, "n_items": n_items,
                            "n_dates": n_dates, "sum_abs": sum_abs,
                            "skor": n_items + n_dates,
                        })
                    resto_scores.sort(
                        key=lambda r: (-r["skor"], -r["n_items"],
                                       str(r["resto"])))
                    resto_scores = [
                        {**r, "n_tgl_range": _n_tgl_range}
                        for r in resto_scores]
        except (KeyError, TypeError, ValueError):
            resto_scores = []

        # v3.17.0 — blok worker SELISIH TERBANYAK BARANG × RESTO
        # (barang_scores) DIHAPUS bersama strip UI-nya (user: "bagian
        # selisih terbanyak barang x resto hapus aja dan dead code nya
        # hapus juga").

        if f.empty:
            # v3.9.68 — TRI-STATE (audit eksternal T1): pesan jujur bila
            # penyebabnya seleksi ⧩ KOSONG (filter aktif → 0 baris).
            return {"items": [],
                    "status": (zero_row_filter_message(st["col_sel"])
                               or "Tidak ada data setelah filter."),
                    "resto_scores": resto_scores,
                    # v3.10 — analisa tetap dihitung dari konteks pra-
                    # checkbox (mode 📈 tidak ikut kosong saat checkbox
                    # 'Hanya Selisih ≠ 0' menyaring tabel kosong).
                    "analisa": self._compute_analisa_rows(f_analisa)}

        col_ids = [c[0] for c in COLUMNS]

        # format kolom sekali (vektor per kolom — lebih cepat dari per-sel)
        formatted = {}
        for c in col_ids:
            if c in f.columns:
                formatted[c] = _format_col_values(c, f[c]).tolist()
            elif c in (KOLOM_SATUAN_BESAR, KOLOM_RASIO_SATUAN,
                       KOLOM_KETERANGAN):
                # v3.23.42/v3.23.43/v3.23.58 — defensif: base lama/test
                # tanpa kolom presentasi → '-' (jangan KeyError → tabel
                # mati total).
                formatted[c] = ["-"] * len(f)

        status_s = f["Hasil Audit"].astype(str).tolist()

        resto_np = f["Resto"].astype(str).to_numpy()
        barang_np = f["Nama Barang"].astype(str).to_numpy()
        tgl_np = pd.to_numeric(f["Tanggal"], errors="coerce").to_numpy()

        n = len(f)
        items = []
        # FIX 6d2-05/6d2-01 — payload kunci MENTAH per iid {iid: raw}:
        # resto/barang/tgl + bm/selisih numerik mentah (chip ringkasan
        # popup — display '1.500' Indonesia tidak boleh di-parse float
        # EN). Dibangun sesuai urutan item row_i (iid stabil di sort/clone).
        keys = {}
        # FIX C-04 (audit 2-c): minus merah PER CELL di kolom numerik —
        # mirror pola deviasi v3.9.2 (Tk 9 tag cell; fallback Tk 8 = tag
        # baris 'negative' yang sudah dikonfigurasi _setup_tags).
        neg_cells: list = []
        num_raw = {}
        for c in _NUM_COLS:
            if c in f.columns:
                num_raw[c] = pd.to_numeric(f[c], errors="coerce").to_numpy()
        # FIX 6d2-01 — kolom numerik MENTAH utk chip popup (lihat _raw_num)
        _bm_np = num_raw.get("Barang Masuk")
        _sel_np = num_raw.get("Selisih IN")
        # v3.11 — "SO Kemarin" DIHAPUS dari _NUM_COLS (kolom tabel
        # dihapus user) tapi nilai chip popup Rincian IN TETAP hidup:
        # array mentah dibaca LANGSUNG dari frame base (bukan lewat
        # num_raw _NUM_COLS — supaya TIDAK ikut loop neg_cells per-cell
        # utk kolom yang tak dirender lagi).
        _sok_np = (pd.to_numeric(f["SO Kemarin"], errors="coerce")
                   .to_numpy() if "SO Kemarin" in f.columns else None)
        _com_np = num_raw.get("COM")
        for i in range(n):
            values = tuple(formatted[c][i] for c in col_ids)
            st_tag = _STATUS_TAG.get(status_s[i])
            tags = [st_tag] if st_tag else \
                ["evenrow" if i % 2 == 0 else "oddrow"]
            row_neg = False
            for c, raw in num_raw.items():
                v = raw[i]
                if pd.notna(v) and v < 0:
                    if self._cell_tags:
                        neg_cells.append((f"row_{i}", c))
                    else:
                        row_neg = True
            if row_neg:
                tags.append("negative")
            items.append(("", f"row_{i}", {"values": values,
                                            "tags": tuple(tags)}))
            # key utk drill-down: resto/barang/tgl MENTAH + bm/selisih
            # mentah per iid (FIX 6d2-05/6d2-01 — lihat komentar deklarasi
            # `keys` di atas; dikonsumsi _on_double_click)
            t = tgl_np[i]
            keys[f"row_{i}"] = {
                "resto": str(resto_np[i]),
                "barang": str(barang_np[i]),
                "tgl": None if pd.isna(t) else int(t),
                "bm": _raw_num(_bm_np, i),
                "selisih": _raw_num(_sel_np, i),
                # v3.10 — basis "SO kemarin" + pemakaian aktual utk chip
                # popup (None bila kolom tak ada di format lama → chip
                # disembunyikan, bukan 0 palsu).
                "so_kemarin": _raw_num(_sok_np, i),
                "com": _raw_num(_com_np, i),
            }

        # ringkasan status
        # FIX C-10 (audit 2-c): koma ribuan EN ("1,234") terbaca desimal
        # dalam konvensi ID — kini fmt_int_id (⨯ konsistensi footer lain).
        status_txt = f"{n} dari {_total_base_rows} baris · " + " · ".join(
            f"{k}: {fmt_int_id(v)}" for k, v in
            pd.Series(status_s).value_counts().head(3).items())
        return {"items": items, "status": status_txt, "keys": keys,
                "neg_cells": neg_cells,
                "resto_scores": resto_scores,
                # v3.10 — payload analisa mode 📈 (dihitung worker ini;
                # checkbox 'Hanya Selisih ≠ 0' diabaikan — lihat f_analisa)
                "analisa": self._compute_analisa_rows(f_analisa)}

    def _detail_for(self, resto, barang, tgl) -> pd.DataFrame | None:
        """Ambil detail IN utk (resto, barang, tgl).

        v3.9.72 — FIX 2 (task 2-b): tiga mask astype(str)/to_numeric atas
        frame PENUH per double-click (50-150ms+ @data real) kini memakai
        cache Series pra-string-kan (dibangun SEKALI di worker _refresh;
        identitas frame dicek supaya cache basi tak terpakai; reindex ke
        index subset pasca-mask tetap MURAH vs astype(str) ulang — mask
        boolean hanya menyusut baris, index subset selalu ⊂ index asli)."""
        det = self.in_detail
        if det is None or det.empty:
            # tidak ada detail IN (mis. sumber 42.05/3224/9901 kosong) —
            # tampilkan popup kosong supaya user tahu tidak ada dokumen
            return pd.DataFrame(columns=["NAMA RESTO", "Nama Barang",
                                         "Tanggal", "Value", "Nomor",
                                         "Nomor PO", "#Tgl/Jam Pembuatan IT",
                                         "SOURCE IN", "JENIS"])
        scols = (self._scols_cache
                 if self._scols_cache_detail is det else None)

        def _s(col):
            s = (scols or {}).get(col)
            if s is not None:
                return s.reindex(d.index)
            # v3.16.0 — FIX (audit V3 M-1): fallback cache-miss juga
            # NORMALIZED (parity jalur cache — dgn tanpa ini, double-click
            # sebelum refresh pertama membandingkan mentah vs kanonik).
            # v3.23.15 — PERF: twin series (paritas per-elemen .map).
            _norm_s = (norm_nama_resto_key_series
                       if col == "NAMA RESTO"
                       else norm_nama_barang_key_series)
            return _norm_s(d[col].astype(str))

        d = det
        # v3.16.0 — FIX (audit V3 M-1): kedua sisi KANONIK — baris tabel
        # (engine) ber-nama ternormalisasi; in_detail membawa ejaan file
        # mentah ('gula  (V.20)') → perbandingan mentah me-miss senyap,
        # popup "Rincian IN" kosong di baris yang MENUNJUKKAN IN=10.
        d = d[_s("NAMA RESTO") == norm_nama_resto_key(str(resto))]
        d = d[_s("Nama Barang") == norm_nama_barang_key(str(barang))]
        t = pd.to_numeric(d["Tanggal"], errors="coerce")
        d = d[t == tgl]
        if d.empty:
            return d
        return d.reset_index(drop=True)

