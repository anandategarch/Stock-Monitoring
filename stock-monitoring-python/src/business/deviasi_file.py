"""deviasi_file — BACA FILE DEVIASI RESMI (parser murni, tanpa Tk).

v3.11.30 — RELOKASI dari komparasi_deviasi_view.py (tab 📋 Laporan
Deviasi DIHAPUS — user: "Hapus tab laporan deviasi dan dead code nya").
Tab 📋 berisi 3 mode (⚖ Komparasi File Deviasi · 🚨 Anomali COM ·
💰 Nominal (H)) — semuanya dibongkar. Yang DIPERTAHANKAN hanyalah
fungsi murni yang masih dipakai fitur lain:

  - parse_deviasi_file        → sumber kolom 'Dev. Bulan Lalu' tab
                                📦 Deviasi GR / 🧩 PCS + analisa CEK
                                lalu-kini + popup 'Nominal Deviasi
                                Bulan Lalu' tab 🧮 Nominal Deviasi
                                (dimuat via tombol 📂 'Muat Sekarang'
                                di tab ⚙️ Config — v3.11.53 auto-load
                                dihapus, hanya manual);
  - bulan_mundur_list         → transparansi bulan kartu ⚙️ Config;
  - auto_bulanan_paths        → resolusi path '{12+month}.{BULAN}
                                {TAHUN}' N bulan mundur (Jan=13,
                                Okt=22, Agu=20 backward-compat).

Membaca file = TANPA UI; pemanggil menjalankan fungsi ini di thread
worker (pola anti-beku v3.9.5 — file 9,4MB ±8 detik).
"""
import contextlib
import os
import re

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Konstanta minggu/bulan (identik era komparasi)
# ---------------------------------------------------------------------------
# v3.23.15 — PERF (zero-logic): pola regex PRECOMPILED module-level —
# dulu inline literal per panggilan (re.split/re.sub/re.search per-baris
# via .map — cache kompilasi re di-query tiap kali); perilaku IDENTIK.
_BULAN_SPLIT_RE = re.compile(r"[^A-Z0-9]+")
_WS_RE = re.compile(r"\s+")
_DIGIT_RE = re.compile(r"(\d+)")

WEEK_TO_H = {
    "WEEK 1": 7,
    "WEEK 2": 14,
    "WEEK 3": 25,   # user: "week = 25"
    "WEEK 4": 25,   # file sampel memakai WEEK 4 utk cut-off 25
}

# v3.9.13: nama bulan Indonesia → nomor (urutan kronologis lintas file);
# varian typo umum ikut (pola MONTH_MAP repo Inventory-Control user).
# v3.9.13: SINGKATAN 2-4 huruf WAJIB — file asli memakai kode periode
# "201.OKT 26" (OKT = Oktober; tanpa singkatan, semua bulan terparse 0).
_BULAN_NUM = {
    "JANUARI": 1, "JAN": 1, "FEBRUARI": 2, "FEB": 2, "PEBRUARI": 2,
    "PEB": 2, "MARET": 3, "MAR": 3, "APRIL": 4, "APR": 4, "MEI": 5,
    "JUNI": 6, "JUN": 6, "JULI": 7, "JUL": 7, "AGUSTUS": 8, "AGUST": 8,
    "AGU": 8, "AGT": 8, "AGST": 8, "AGS": 8, "SEPTEMBER": 9, "SEP": 9,
    "OKTOBER": 10, "OKTEBER": 10, "OKTO": 10, "OKT": 10,
    "NOVEMBER": 11, "NOPEMBER": 11, "NOV": 11, "NOPE": 11,
    "DESEMBER": 12, "DESE": 12, "DES": 12,
}
_BULAN_NAME = {
    1: "JANUARI", 2: "FEBRUARI", 3: "MARET", 4: "APRIL", 5: "MEI",
    6: "JUNI", 7: "JULI", 8: "AGUSTUS", 9: "SEPTEMBER", 10: "OKTOBER",
    11: "NOVEMBER", 12: "DESEMBER",
}


def norm_dev_folder(folder) -> str:
    """v3.23.23 — normalisasi path folder deviasi bulanan (user:
    "Auto File Deviasi Bulan Lalu cek kenapa tidak bisa"): strip
    spasi & TANDA KUTIP tepi (config diketik manual / copy-paste) +
    PEMISAH direktori menggantung ('C:\\...\\' atau trailing '/' /
    backslash) — tanpa ini os.path.isdir() gagal senyap padahal folder
    NYATA ada. Idempoten; string kosong/None → ''."""
    s = str(folder or "").strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ("'", '"'):
        s = s[1:-1].strip()
    while s and s[-1] in ("\\", "/"):
        s = s[:-1].rstrip()
    return s


def _scan_month_year(base: str):
    """v3.23.23 — (bulan, tahun) dari TOKEN nama file (toleran):
    bulan via NAMA bulan lengkap/singkatan (_BULAN_NUM — 'OKTOBER' /
    'OKT' / 'AGUSTUS' / 'AGT'...), tahun via token 4-DIGIT (1990..2100)
    PRIORITAS dulu, fallback token 2-digit standalone (bukan bagian
    4-digit — token dipisah non-alfanumerik) → 2000+t. Ambil bulan
    nama-PERTAMA + tahun TERAKHIR; tak lengkap → None.

    v3.23.24 — AUDIT (deep) FIX: token 2-digit yang muncul DI DEPAN
    nama bulan DAN bernilai prefix canonical (12+m — JAN=13 …
    DES=24) dibaca PREFIX BULAN, BUKAN tahun (mis. '24.DESEMBER'
    tanpa tahun eksplisit dulu dibaca tahun-2024 palsu → hanya cocok
    target Des-2024 padahal tahun file tak diketahui). Token 2-digit
    SETELAH nama bulan tetap dibaca tahun ('DESEMBER 24' → 2024)."""
    toks = [t for t in _BULAN_SPLIT_RE.split(base.upper()) if t]
    month = None
    month_idx = None
    for i, tok in enumerate(toks):
        if tok in _BULAN_NUM:
            month = _BULAN_NUM[tok]
            month_idx = i
            break
    if month is None:
        return None
    years4 = [int(t) for t in toks
              if t.isdigit() and len(t) == 4 and 1990 <= int(t) <= 2100]
    if years4:
        return (month, years4[-1])
    years2 = [
        int(t) for i, t in enumerate(toks)
        if t.isdigit() and len(t) == 2
        and not (month_idx is not None and i < month_idx
                 and int(t) == 12 + month)]
    if years2:
        return (month, 2000 + years2[-1])
    return None


def bulan_mundur_list(period, jumlah) -> list:
    """v3.11.12 — daftar (tahun, bulan) N bulan MUNDUR dari period
    (urut KRONOLOGIS lama→baru; wrap tahun otomatis — Januari mundur
    1 = Desember tahun sebelumnya). Dipakai auto_bulanan_paths +
    status kartu 'Auto File Deviasi Bulan Lalu' tab ⚙️ Config
    (transparansi "sekarang September → file Agustus" — user: "gimana
    cara tau misal sekarang bulan september apakah program otomatis
    ambil yang agustus?"). Invalid (period bukan (y, m) dgn m 1..12 /
    jumlah < 1) → [] (degrade jujur)."""
    try:
        y, m = int(period[0]), int(period[1])
        n = int(jumlah)
    except (TypeError, ValueError, IndexError):
        return []
    if not (1 <= m <= 12) or n < 1:
        return []
    out = []
    for _ in range(min(n, 12)):
        m -= 1
        if m < 1:
            m = 12
            y -= 1
        out.append((y, m))
    out.reverse()   # kronologis lama → baru
    return out


def _bulan_num(v) -> int:
    """Nomor bulan dari nilai kolom BULAN — TOKEN-SCAN karena file
    asli memakai kode periode: '201.OKT 26' → 10 (OKT), '8.OKTOBER' → 8,
    'JULI' / 'AGUSTUS 2026' → 7 / 8; angka 1..12 → bulan; tak dikenal → 0.
    (dipakai filter bulan-terbaru, dedup multi-bulan & pasangan flip)."""
    s = str(v).strip().upper()
    if not s or s == "NAN":
        return 0
    for tok in _BULAN_SPLIT_RE.split(s):
        if not tok:
            continue
        if tok in _BULAN_NUM:
            return _BULAN_NUM[tok]
        with contextlib.suppress(ValueError, TypeError):
            iv = int(tok)
            if 1 <= iv <= 12:
                return iv
    return 0


def bulan_label(v) -> str:
    """Label bulan kanonik dari nilai BULAN ('205.OKT 26' → 'OKTOBER';
    tak terparse → string mentah)."""
    n = _bulan_num(v)
    return _BULAN_NAME.get(n, str(v).strip())


def h_to_week_target(h: int) -> int:
    """H input → CUT-OFF minggu yang MEMUAT tanggal H (minggu file =
    rentang kumulatif dari tanggal 1; bulan bisnis berakhir tanggal 25):
        H 1–7 → 7 (WEEK 1) · H 8–14 → 14 (WEEK 2) ·
        H 15–31 → 25 (WEEK 3/4 — rentang 15..akhir bulan bisnis)
    v3.9.22: 26..31 kini juga → 25 (dulu → 31 "WEEK 5" — label minggu
    yang tak pernah ada di file → tabel analisa minggu-terfilter KOSONG
    saat H default dinamis 26 dari data user; minggu yang memuat H 26
    = WEEK 4)."""
    h = int(h)
    if h <= 7:
        return 7
    if h <= 14:
        return 14
    return 25


def _norm_resto(v) -> str:
    """'1041.BDGUKU' / 'B.1001.MLGPAR' / 'BDGUKU' → 'BDGUKU'
    (upper + strip + segmen setelah titik TERAKHIR)."""
    s = str(v).strip().upper()
    if "." in s:
        s = s.split(".")[-1].strip()
    return s


def _norm_name(v) -> str:
    """Normalisasi nama barang utk pencocokan: upper + rapat spasi ganda."""
    return _WS_RE.sub(" ", str(v).strip().upper())


def _week_h(label) -> "int | None":
    """'WEEK 1' → 7. Label tak dikenal → heuristik 7×n (maks 31),
    tanpa angka → None."""
    s = str(label).strip().upper()
    if s in WEEK_TO_H:
        return WEEK_TO_H[s]
    m = _DIGIT_RE.search(s)
    if m:
        return min(7 * int(m.group(1)), 31)
    return None


def _norm_col_map(df: pd.DataFrame) -> dict:
    """Peta kolom ternormalisasi (case/spasi diabaikan) → kolom asli."""
    cols = {}
    for c in df.columns:
        cols[str(c).strip().upper().replace(" ", "")] = c
    return cols


def _find_col(cols: dict, *cands):
    for cand in cands:
        key = cand.upper().replace(" ", "")
        if key in cols:
            return cols[key]
    return None


def _missing_required_columns(df: pd.DataFrame) -> list:
    """Label kolom wajib yang hilang dari df ([] = lengkap)."""
    cols = _norm_col_map(df)
    got = {
        "RESTO": _find_col(cols, "RESTO", "NAMARESTO", "CABANG"),
        "NAMA BAHAN": _find_col(cols, "NAMABAHAN", "NAMABARANG", "BARANG",
                                "ITEM"),
        "STATUS BULAN": _find_col(cols, "STATUSBULAN", "STATUSMINGGU",
                                  "WEEK", "MINGGU", "STATUS"),
        "QTY BOM": _find_col(cols, "QTYBOM", "BOM"),
        "QTY COM": _find_col(cols, "QTYCOM", "COM"),
        "QTY DEVIASI": _find_col(cols, "QTYDEVIASI", "DEVIASI"),
    }
    return [label for label, c in got.items() if c is None]


def parse_deviasi_file(path: str) -> dict:
    """Baca & validasi file deviasi (pure — tanpa Tk; mudah diuji).

    Return dict:
        ok: bool
        error: str (bila not ok)
        df: DataFrame ternormalisasi (kolom _resto_norm, _bahan_norm,
            _week, _h) atau None
        meta: {weeks, n_rows, n_resto, bulan, file_name, sheet,
               n_unknown_week, n_duplicates}

    v3.9.5 (audit 19-a #5/#11): duplikat lintas bulan DIHITUNG & dilaporkan
    via meta.n_duplicates (dulu dibuang diam-diam — file "History"
    multi-bulan); sheet dicoba satu per satu sampai ketemu sheet dengan
    kolom wajib (dulu hanya sheet pertama — data di sheet lain → error
    kolom yang menyesatkan).
    """
    meta = {"file_name": os.path.basename(path), "sheet": None,
            "weeks": [], "n_rows": 0, "n_resto": 0, "bulan": []}
    try:
        xl = pd.ExcelFile(path)
    except Exception as e:
        return {"ok": False, "error": f"Gagal membaca file: {e}",
                "df": None, "meta": meta}

    # v3.9.5 (audit 19-a #11): pilih sheet PERTAMA yang punya kolom wajib
    # & berisi baris; bila tidak ada → pakai sheet pertama utk pesan error.
    df = None
    sheet = None
    for sh in xl.sheet_names:
        cand = None
        with contextlib.suppress(Exception):
            cand = xl.parse(sh)
        if cand is None or cand.empty:
            if df is None:
                df, sheet = cand, sh
            continue
        if not _missing_required_columns(cand):
            df, sheet = cand, sh
            break
        if df is None or df.empty:
            df, sheet = cand, sh
    if df is None:
        return {"ok": False, "error": "File kosong (tidak ada baris).",
                "df": None, "meta": meta}
    meta["sheet"] = sheet

    if df.empty:
        return {"ok": False, "error": "File kosong (tidak ada baris).",
                "df": None, "meta": meta}

    missing = _missing_required_columns(df)
    if missing:
        return {"ok": False,
                "error": "Kolom wajib tidak ditemukan: "
                         + ", ".join(missing)
                         + ". Kolom file (sheet " + str(sheet) + "): "
                         + ", ".join(str(c) for c in df.columns[:12]),
                "df": None, "meta": meta}

    # --- deteksi kolom (nama fleksibel, case/space-insensitive) ---
    cols = _norm_col_map(df)
    col_resto = _find_col(cols, "RESTO", "NAMARESTO", "CABANG")
    col_bahan = _find_col(cols, "NAMABAHAN", "NAMABARANG", "BARANG", "ITEM")
    col_week = _find_col(cols, "STATUSBULAN", "STATUSMINGGU", "WEEK",
                         "MINGGU", "STATUS")
    col_bom = _find_col(cols, "QTYBOM", "BOM")
    col_com = _find_col(cols, "QTYCOM", "COM")
    col_dev = _find_col(cols, "QTYDEVIASI", "DEVIASI")
    col_sat = _find_col(cols, "SATUAN", "UOM", "UNIT")
    # v3.9.38 — NOMINAL DEVIASI milik FILE sendiri (angka RESMI laporan:
    # harga snapshot saat laporan dibuat). Dipakai nominal_common.
    # hitung_nominal_lalu_pairs sebagai SUMBER UTAMA 'Nominal Lalu'
    # (dulu dihitung ulang harga 41.09 SEKARANG × DEV Lalu → beda harga
    # snapshot → nominal bulan-lalu menyimpang dari laporan resmi —
    # temuan user "harga per gr nya berbeda" BUMBU PASTA KUAH (V.20):
    # 41.09 sekarang 107,6386854/GR vs file 20.AGUSTUS ±113,048/GR).
    col_nom = _find_col(cols, "NOMINALDEVIASI")
    col_pct = None
    for k, orig in cols.items():
        if k.startswith("%") and "DEVIASI" in k and "BOM" in k:
            col_pct = orig
            break
    col_bulan = _find_col(cols, "BULAN", "MONTH")

    out = pd.DataFrame({
        "Resto": df[col_resto].astype(str),
        "Nama Barang": df[col_bahan].astype(str),
        # v3.9.5 (audit 19-a #13): NaN → '' (astype(str) menghasilkan
        # literal 'nan')
        "Satuan": (df[col_sat].fillna("").astype(str)
                   if col_sat is not None else ""),
        "Minggu": df[col_week].astype(str).str.strip().str.upper(),
        "BOM Lalu": pd.to_numeric(df[col_bom], errors="coerce"),
        "COM Lalu": pd.to_numeric(df[col_com], errors="coerce"),
        "DEV Lalu": pd.to_numeric(df[col_dev], errors="coerce"),
        # v3.9.38 — kolom nominal resmi file (exact-match key
        # 'NOMINALDEVIASI' — bukan NOMINAL WASTE/SUSUT/TRIAL/LOSS;
        # file tanpa kolom → NaN → konsumen fallback hitung ulang).
        "Nominal Deviasi Lalu": (
            pd.to_numeric(df[col_nom], errors="coerce")
            if col_nom is not None else np.nan),
    })
    out["%TO BOM Lalu"] = (pd.to_numeric(df[col_pct], errors="coerce")
                           if col_pct is not None else np.nan)
    out["BULAN"] = (df[col_bulan].fillna("").astype(str).str.strip()
                    if col_bulan is not None else "")

    # v3.12.1 — 11 kolom ekstra v3.12.0 (QTY/NOMINAL WASTE/SUSUT/TRIAL/
    # LOSS-SURPLUS + AREA + PENJUALAN + Akun) DIHAPUS bersama tab ⚖
    # Laporan Versus (user: "hapus tab laporan versus"). Kolom BOM/COM/
    # DEVIASI + Nominal Deviasi Lalu (prav3.12.0) tetap — dipakai tab 🧮
    # Nominal Deviasi & analisa lalu-kini tab 📦/🧩.

    # v3.9.13: BULAN dinormalisasi (upper/strip) + nomor urut bulan —
    # dipakai filter bulan-terbaru & analisa perubahan arah.
    out["BULAN"] = out["BULAN"].astype(str).str.strip().str.upper()
    out["_bulan_num"] = out["BULAN"].map(_bulan_num)

    out["_resto_norm"] = out["Resto"].map(_norm_resto)
    out["_bahan_norm"] = out["Nama Barang"].map(_norm_name)
    out["_h"] = out["Minggu"].map(_week_h)

    # minggu tak dikenal → baris dibuang (dilaporkan via meta)
    bad_week = out["_h"].isna()
    n_bad = int(bad_week.sum())
    out = out[~bad_week].copy()

    # v3.11.50 — FIX audit #8: cek df.empty SETELAH bad_week filter —
    # sebelumnya parse_deviasi_file return ok=True, df=<empty> kalau
    # SEMUA baris punya Minggu tak dikenal (yc "PERIODE 1", "AKHIR")
    # → _load_lalu_paths log "1 file dimuat (0 baris)" menyesatkan.
    # Sekarang return ok=False + error jelas → file dianggap gagal parse.
    if out.empty:
        return {"ok": False, "error": (
            f"Semua {n_bad} baris punya label Minggu tak dikenal "
            "(harus WEEK 1-5 / MINGGU / STATUS). File tidak dimuat."),
            "df": None, "meta": meta}

    # duplikat (BULAN-num, minggu, resto, bahan) → keep first (file sampel
    # unik). v3.9.13: NOMOR BULAN masuk dedup-key — baris bulan lain TIDAK
    # lagi dibuang sebagai "duplikat" (dibutuhkan multi-file & analisa arah;
    # v3.9.5 dulu: baris bulan lain dibuang & dihitung di meta). Nomor
    # bulan (bukan string mentah) — file asli memakai kode periode
    # ("201.OKT 26" vs "202.OKT 26" = bulan SAMA).
    # K-2/T-4 FIX — SATUAN masuk dedup-key: barang multi-satuan (GR + PCS
    # dua baris utk pasangan resto·barang yang sama) mempertahankan SATU
    # baris per satuan (dulu baris satuan kedua dibuang sebagai "duplikat"
    # → nominal/qty bulan-lalu satuan itu hilang total di semua konsumen).
    before_dedup = len(out)
    out = out.drop_duplicates(
        subset=["_bulan_num", "Minggu", "_resto_norm", "_bahan_norm",
                "Satuan"],
        keep="first")
    n_dup = before_dedup - len(out)

    # rapatkan index setelah filter
    out = out.reset_index(drop=True)

    weeks = sorted(out["Minggu"].unique().tolist())
    meta["weeks"] = weeks
    meta["n_rows"] = len(out)
    meta["n_resto"] = int(out["_resto_norm"].nunique())
    if "BULAN" in out.columns:
        bulan = [b for b in out["BULAN"].unique().tolist()
                 if b and b.lower() != "nan"]
        meta["bulan"] = sorted(bulan)[:6]
    meta["n_unknown_week"] = n_bad
    meta["n_duplicates"] = n_dup
    return {"ok": True, "error": None, "df": out, "meta": meta}


def resolve_bulanan_paths(cfg) -> list:
    """v3.23.24 — AUDIT (deep) FIX: resolusi PER-BULAN dari pencarian
    file deviasi bulan lalu, dipisah jadi helper publik — return
    [(y, m, path|None)] urut KRONOLOGIS lama→baru (None = bulan itu
    tak ketemu). Semantik pencarian IDENTIK auto_bulanan_paths
    (canonical-normalized dulu, lalu fallback toleran — lihat
    docstring wrapper di bawah); auto_bulanan_paths kini wrapper
    tipis yang membuang bulan None.

    Dipakai KARTU STATUS 'Auto File Deviasi Bulan Lalu' tab ⚙️ Config
    Tk — ✓/✗ per bulan kini = APA YANG LOADER SEBENARNYA temukan
    (dulu cek pattern ketat mentah: ✗ PALSU padahal tombol 📂 Muat
    Sekarang menemukan file via pencarian toleran — preview kartu
    kontradiktif dgn loader).

    cfg invalid / folder tak ada / 0 file → [] (degrade jujur —
    mirror auto_bulanan_paths)."""
    try:
        folder = norm_dev_folder(str(cfg[0]))
        _period = cfg[1]
        tahun = int(_period[0])
        bulan = int(_period[1])
        jumlah = int(cfg[2])
    except (TypeError, ValueError, IndexError):
        return []
    if not folder or not os.path.isdir(folder):
        return []
    if not (1 <= bulan <= 12):
        return []
    if not (1 <= jumlah <= 12):
        jumlah = 1
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    # base (tanpa ext) → path; ext favorit .xlsx dulu (setdefault
    # menyimpan yang PERTAMA dijumpai — urut prioritas ext).
    _ext_rank = {".xlsx": 0, ".xlsm": 1, ".xls": 2, ".xlsb": 3}
    names = sorted(
        (n for n in names
         if os.path.splitext(n)[1].lower() in _ext_rank),
        key=lambda n: (_ext_rank[os.path.splitext(n)[1].lower()], n))
    by_base: dict = {}
    norm_bases: list = []   # v3.23.23 — (base, path) utk fallback toleran
    for nm in names:
        base = os.path.splitext(nm)[0].strip().upper()
        # v3.11.50 — FIX audit #17: normalisasi whitespace internal (collapse
        # multi-spasi jadi 1 spasi) supaya "20.  AGUSTUS 2026" (spasi ganda
        # setelah titik) match dgn "20.AGUSTUS 2026" target. Case-insensitive
        # (sudah .upper() di atas).
        base = re.sub(r"\s+", " ", base)
        # v3.11.50 — FIX audit #17: hapus spasi SETELAH titik ("20. AGUSTUS"
        # → "20.AGUSTUS") supaya match dgn pattern target "20.{BULAN}" tanpa
        # spasi setelah titik (kebanyakan file user pakai "20.AGUSTUS 2026"
        # tanpa spasi setelah titik; tapi ada juga "20. AGUSTUS 2026").
        base = re.sub(r"\.\s+", ".", base)
        by_base.setdefault(base, os.path.join(folder, nm))
        norm_bases.append((base, os.path.join(folder, nm)))
    # v3.23.23 — index toleran {(m, y): [(score, path), ...]}: score =
    # prefix canonical 12+m (+2) + nama bulan LENGKAP (+2).
    tol: dict = {}
    for base, p in norm_bases:
        my = _scan_month_year(base)
        if my is None:
            continue
        m, y = my
        score = (2 if f"{12 + m}." in base else 0) \
            + (2 if _BULAN_NAME[m] in base else 0)
        tol.setdefault((m, y), []).append((score, p))
    # v3.11.12 — daftar bulan via helper bersama bulan_mundur_list
    # (dipakai juga status kartu ⚙️ Config — transparansi bulan).
    # v3.23.24 — AUDIT (deep) FIX: append TUPLE (y, m, path|None) —
    # bulan tak ketemu tetap hadir dgn None (kartu status Tk butuh
    # ✓/✗ per bulan); auto_bulanan_paths membuang None.
    out = []
    for y, m in bulan_mundur_list((tahun, bulan), jumlah):
        # v3.11.52 — FIX: pattern prefix = 12 + month (user: "Januari start
        # dengan angka 13. Jadi 13.JANUARI 2026 dan Oktober menjadi
        # 22.OKTOBER 2026"). Jan=13, Feb=14, ..., Agu=20, ..., Des=24.
        # Agustus (12+8=20) kebetulan match pattern lama "20." → backward-
        # compat utk file lama 20.AGUSTUS tetap jalan tanpa rename.
        prefix = 12 + m
        want = f"{prefix}.{_BULAN_NAME[m]} {y}".upper()
        # v3.11.50 — FIX audit #17: normalisasi whitespace pada target
        # juga (konsisten dgn by_base keys).
        want = re.sub(r"\s+", " ", want)
        want = re.sub(r"\.\s+", ".", want)
        p = by_base.get(want)
        if p:
            out.append((y, m, p))
            continue
        # v3.23.23 — fallback toleran: kandidat skor tertinggi; seri →
        # urutan `names` (ext-priority lalu alfabetis) dipertahankan.
        cands = tol.get((m, y)) or []
        if cands:
            best = max(c[0] for c in cands)
            out.append((y, m, next(c[1] for c in cands
                                   if c[0] == best)))
        else:
            out.append((y, m, None))
    return out   # [(y, m, path|None)] kronologis lama → baru


def auto_bulanan_paths(cfg) -> list:
    """v3.11.9 → v3.11.30 — daftar path file deviasi bulan lalu utk N
    bulan mundur dari periode data (urut KRONOLOGIS lama→baru).

    cfg = (folder, (tahun, bulan), jumlah):
      - folder    : path absolut folder DEVIASI_BULANAN (config key
                    DeviasiBulananFolder; kartu ⚙️ Config); v3.23.23 —
                    dinormalisasi dulu via norm_dev_folder (kutip tepi /
                    spasi / backslash ekor tak lagi membuat folder
                    "tidak ada" palsu);
      - (t, b)    : periode data BERJALAN (audit_result['period'] —
                    bulan lalu = b−1, wrap tahun);
      - jumlah    : 1..12 — berapa bulan mundur (user: "aku bisa
                    setting jumlah file").

    Nama file = '{12+month}.{BULAN} {TAHUN}' (v3.11.52 — user: "Januari
    start dengan angka 13. Jadi 13.JANUARI 2026 dan Oktober menjadi
    22.OKTOBER 2026"). Pattern prefix = 12 + nomor bulan:
    JAN=13, FEB=14, MAR=15, APR=16, MEI=17, JUN=18, JUL=19, AGU=20,
    SEP=21, OKT=22, NOV=23, DES=24. Agustus (12+8=20) kebetulan match
    pattern lama "20." (backward-compat utk file lama). Case-insensitive
    (uppercase), ext .xlsx (prioritas) / .xlsm / .xls / .xlsb. Folder
    tak ada / cfg invalid / 0 file → [] (degrade jujur).

    v3.23.23 — FALLBACK TOLERAN (user: "kenapa tidak bisa dan muncul
    file tidak ada"): bila nama CANONICAL tak ketemu, folder discan
    ulang per-TOKEN — bulan via nama lengkap/singkatan (OKT/NOV/DES…)
    + tahun 4-digit atau 2-digit stand-alone ('26) DI MANA PUN di nama
    (mis. '22.OKT 2026.xlsx', 'OKTOBER 26.xlsx', 'DEVIASI 23.NOVEMBER
    2026.xlsx' semua cocok). Prioritas kandidat toleran: canonical
    prefix 12+m ada (+2) + nama bulan LENGKAP (+2); seri → file
    pertama urut prioritas-ext. Kandidat canonical TETAP menang mutlak
    (zero-regression folder yang penamaannya sudah benar).

    v3.23.24 — AUDIT (deep) FIX: kini WRAPPER TIPIS atas
    resolve_bulanan_paths ([(y, m, path|None)] per bulan — dipakai
    kartu status Tk supaya ✓/✗ = resolusi loader sebenarnya); bulan
    TANPA file di-skip — kontrak list-of-path lama UTUH (seluruh
    pemanggil Tk/Qt/test tak berubah)."""
    return [p for (_y, _m, p) in resolve_bulanan_paths(cfg) if p]
