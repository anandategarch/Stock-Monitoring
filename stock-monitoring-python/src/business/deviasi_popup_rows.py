"""deviasi_popup_rows.py — pembangun baris popup Detail Deviasi
(kolom kronologis) — ekstraksi VERBATIM dari src/ui/deviasi_popup.py
(v3.23.0 — DECOUPLING P1; pemanggil lama src.ui.deviasi_popup memakai
re-export — satu sumber kebenaran).

Transform terdokumentasi (satu-satunya non-verbatim): referensi
``DeviasiPopup.<fn>`` di dalam fungsi diganti ``<fn>`` (fungsi
module-level di file ini — body identik); versi class Tk kini
MENDELEGASI ke sini (staticmethod binding) supaya tetap satu definisi.
"""
from __future__ import annotations

import threading

import numpy as np
import pandas as pd

# v3.23.0 — konstanta JENIS popup (verbatim dari src/ui/deviasi_popup.py;
# satu sumber — deviasi_popup Tk memakai nilai yang sama via pemanggilan
# fungsi-fungsi di sini).
_JENIS_SALDO = "2.SALDO AKHIR"
_JENIS_SO = "1.SO"
_JENIS_IN = "4.IN"
_JENIS_ACR = "9.ACR"
_JENIS_BM = "5.BARANG MASUK"
_JENIS_SA = "SALDO AWAL"
_JENIS_BK = "8.BARANG KELUAR"
_COM_JENIS = (_JENIS_SA, _JENIS_SO, _JENIS_IN, _JENIS_BK)
_PERF_CACHE: dict = {"df": None, "codes": {}, "com_col_keys": None}
# AUDIT FIX 4c-2 (thread-safety): _PERF_CACHE modul-level di-reset
# (_perf_state) lalu di-isi (_col_codes/_com_col_keys) dua langkah —
# dua thread dgn frame BERBEDA bisa saling menimpa di antara reset
# dan isi → mask dibangun utk frame yang salah. RLock: semua akses
# cache satu kritikal-seksi (re-entrant — _col_code_mask → _col_codes
# → _perf_state panggilan bersarang thread yang sama aman).
_PERF_LOCK = threading.RLock()

from .nominal_common import _norm_name_lalu, _norm_resto_lalu
from .widgets_base import fmt_int_id


def _fmt_num(val) -> str:
    """Format angka Indonesia (pola DeviasiView._fmt_num): 0 → '-',
    minus dalam kurung, 1 desimal bila pecahan."""
    # v3.11.10 — FIX (audit 3-c #22): pd.NA ≡ NaN → "" (guard
    # `isinstance(val, float)` meloloskan pd.NA → float(pd.NA)
    # TypeError → str '<NA>' tampil; probe p01 agent1b).
    if val is None:
        return ""
    try:
        if pd.isna(val):
            return ""
    except (TypeError, ValueError):
        pass
    try:
        v = float(val)
    except (TypeError, ValueError):
        return str(val)
    # v3.16.0 — FIX (audit V3 U-15): nilai nyaris-nol NEGATIF (mis.
    # -0.04) jangan tampil artefak '(0,0)' — clamp display-only
    # (mirror L-1 _fmt_pct deviasi_view + U-15 deviasi_view._fmt_num).
    if v == 0 or (v < 0 and abs(v) < 0.05):
        return "-"
    if v == int(v):
        s = fmt_int_id(v)
    else:
        s = f"{v:,.1f}".replace(",", "\u00a0").replace(".", ",") \
            .replace("\u00a0", ".")
    if v < 0:
        return f"({s[1:]})"
    return s


def _fmt_tanggal(t) -> str:
    """Tanggal → label: positif '25'; bulan lalu (negatif) '25•'
    (konvensi pivot_view — kronologis: 25• … 31• lalu 1 … 31)."""
    try:
        d = int(t)
    except (TypeError, ValueError):
        return str(t)
    if d < 0:
        return f"{-d}•"
    return str(d)


def _acr_series(df: pd.DataFrame, nama_barang: str, nama_resto: str,
                satuan: str | None = None) -> dict:
    """v3.11.9 — ACR (pemakaian sistem, JENIS 9.ACR) per tanggal utk 1
    pasangan: {tanggal(float) → Σ nilai} (baris dobel dijumlahkan;
    satuan-scoped — pola FIX 35-b, konsisten dgn kolom COM popup)."""
    if df is None or df.empty:
        return {}
    mask = (_col_code_mask(df, "Nama Barang", nama_barang)
            & _col_code_mask(df, "NAMA RESTO", nama_resto)
            & df["JENIS"].isin((_JENIS_ACR,)).to_numpy())
    if satuan is not None:
        mask &= _col_code_mask(df, "SATUAN", satuan)
    sub = df[mask]
    if sub.empty:
        return {}
    sub = sub.assign(
        _t=pd.to_numeric(sub["Tanggal"], errors="coerce"),
        _v=pd.to_numeric(sub["NILAI"], errors="coerce"),
    ).dropna(subset=["_t", "_v"])
    if sub.empty:
        return {}
    g = sub.groupby("_t")["_v"].sum()
    return {float(t): float(v) for t, v in g.items()}


def _bm_series(df: pd.DataFrame, nama_barang: str, nama_resto: str,
               satuan: str | None = None) -> dict:
    """v3.16.1 — Barang Masuk (JENIS 5.BARANG MASUK, qty rekap resto)
    per tanggal utk 1 pasangan: {tanggal(float) → Σ nilai} (baris dobel
    dijumlahkan; satuan-scoped — pola _acr_series, konsisten dgn kolom
    COM/ACR popup — pasangan 2-satuan mengagregasi grup satuan yang
    diklik, mirror fix 35-b)."""
    if df is None or df.empty:
        return {}
    mask = (_col_code_mask(df, "Nama Barang", nama_barang)
            & _col_code_mask(df, "NAMA RESTO", nama_resto)
            & df["JENIS"].isin((_JENIS_BM,)).to_numpy())
    if satuan is not None:
        mask &= _col_code_mask(df, "SATUAN", satuan)
    sub = df[mask]
    if sub.empty:
        return {}
    sub = sub.assign(
        _t=pd.to_numeric(sub["Tanggal"], errors="coerce"),
        _v=pd.to_numeric(sub["NILAI"], errors="coerce"),
    ).dropna(subset=["_t", "_v"])
    if sub.empty:
        return {}
    g = sub.groupby("_t")["_v"].sum()
    return {float(t): float(v) for t, v in g.items()}


def _chrono_key(t):
    """Kunci urut numerik: bulan lalu (25•…31•) dulu, lalu 1..31 —
    negatif → abs(d) (25..31), positif → 100+d (101..131); ascending
    kronologis: 25•, 26•, … 31•, 1, 2, … 31 (konvensi pivot_view).

    FIX 35-b (audit 34-b RISK-3): parse via float — Tanggal float64
    (mis. ada NaN → pd.to_numeric menghasilkan float) membuat str(t)
    = '-25.0' yang GAGAL di int() → guard 999999 → bulan lalu TERBALIK
    senyap (31• dulu). int(float(...)) menerima '-25.0'/'-25' sama
    saja; guard 999999 tetap sbg fallback terakhir (NA/label non-angka).
    """
    try:
        d = int(float(str(t).rstrip("•")))
    except (TypeError, ValueError):
        return 999999
    return abs(d) if d < 0 else 100 + d


def _col_code_mask(df: pd.DataFrame, name: str, value) -> np.ndarray:
    """FIX 6e-PERF — mask boolean ndarray kolom == str(value)
    (IDENTIK df[name].astype(str) == str(value), via kode factorize;
    nilai tak ada → semua-False, sama seperti == versi lama)."""
    # AUDIT FIX 4c-2: reset+isi+pakai kode atomik antar-thread.
    with _PERF_LOCK:
        codes, lut = _col_codes(df, name)
        i = lut.get(str(value))
        if i is None:
            return np.zeros(codes.shape, dtype=bool)
        return codes == i


def _col_codes(df: pd.DataFrame, name: str):
    """FIX 6e-PERF — (codes ndarray, {nilai_str: kode}) utk kolom
    astype(str) — di-cache per identitas df."""
    # AUDIT FIX 4c-2: reset (identitas berganti) + isi cache SATU
    # kritikal-seksi — tanpa kunci, isi thread lain tertimpa reset
    # thread sebelah → entri codes utk frame yang salah.
    with _PERF_LOCK:
        st = _perf_state(df)
        ent = st["codes"].get(name)
        if ent is None:
            s = df[name].astype(str)
            codes, uniques = pd.factorize(s)
            ent = (codes, {v: i for i, v in enumerate(uniques.tolist())})
            st["codes"][name] = ent
        return ent


def _col_isin_mask(df: pd.DataFrame, name: str, values) -> np.ndarray:
    """FIX 6e-PERF — mask boolean ndarray kolom astype(str) ∈ values
    (IDENTIK df[name].astype(str).isin(values))."""
    # AUDIT FIX 4c-2: reset+isi+pakai kode atomik antar-thread.
    with _PERF_LOCK:
        codes, lut = _col_codes(df, name)
        ids = [lut[v] for v in values if v in lut]
        if not ids:
            return np.zeros(codes.shape, dtype=bool)
        return np.isin(codes, ids)


def _com_acr_avg(df: pd.DataFrame, nama_barang: str, nama_resto: str,
                 satuan: str | None, h) -> tuple:
    """v3.11.9 — rata-rata COM & ACR jendela 1..H−1 utk baris key H
    (user: "kolom ACR per tanggal + Avg COM & Avg ACR (rata-rata
    1..H−1) — hanya di baris H").

    Hari VALID = hari yang COM-nya bermakna (mirror com_analisa):
    baris 1.SO tercatat di KEDUA ujung (t−1 & t); t=1 → SALDO AWAL(1)
    ada ATAU 1.SO penutupan bulan lalu (kolom negatif kronologis
    TERAKHIR yang MEREKAM SO — v3.11.10 audit 3-a). ACR dirata-rata
    pada hari valid yang SAMA
    (window tunggal apple-to-apple; tanggal tanpa baris 9.ACR
    menyumbang 0 — pemakaian sistem nihil).

    Return (avg_com, avg_acr, n_valid); n_valid == 0 → (nan, nan, 0)
    — baris H tetap tampil TANPA angka rata-rata (jujur, statistik
    tipis — pola degrade repo)."""
    try:
        h_i = int(h)
    except (TypeError, ValueError):
        return (float("nan"), float("nan"), 0)
    if h_i < 2:
        return (float("nan"), float("nan"), 0)

    com = _compute_com_series(df, nama_barang, nama_resto, satuan)
    if not com:
        return (float("nan"), float("nan"), 0)
    acr = _acr_series(df, nama_barang, nama_resto, satuan)
    so_pres = _pair_presence(df, nama_barang, nama_resto, _JENIS_SO, satuan)
    sa_pres = _pair_presence(df, nama_barang, nama_resto, _JENIS_SA, satuan)

    # kolom negatif kronologis TERAKHIR yang MEREKAM SO pasangan ini
    # (penutupan bulan lalu — basis sah alternatif com(1); mirror
    # com_analisa). v3.11.10 — FIX (audit 3-a) bug #1: kunci kalender
    # terakhir bisa HANYA ber-BM/IN tanpa baris 1.SO (probe_valid_days
    # BEBEK: −30 ber-BM, penutupan nyata −28 ber-SO) — tanpa filter ini
    # hari-1 salah dinyatakan tak valid (n=2, harusnya 3; Avg COM 5 →
    # 6,67 / Avg ACR 4 → 2,67).
    col_keys = _com_col_keys(df)
    neg_so = [t for t in col_keys
              if float(t) < 0 and float(t) in so_pres]
    prev_neg = float(neg_so[-1]) if neg_so else None

    n, s_com, s_acr = 0, 0.0, 0.0
    for t in range(1, h_i):
        tf = float(t)
        if tf not in so_pres:
            continue
        if t == 1:
            ok_prev = ((tf in sa_pres)
                       or (prev_neg is not None and prev_neg in so_pres))
        else:
            ok_prev = float(t - 1) in so_pres
        if not ok_prev:
            continue
        n += 1
        s_com += float(com.get(tf, 0.0))
        s_acr += float(acr.get(tf, 0.0))
    if n == 0:
        return (float("nan"), float("nan"), 0)
    return (s_com / n, s_acr / n, n)


def _com_col_keys(df: pd.DataFrame) -> list:
    """FIX 6e-PERF — kolom tanggal GLOBAL union 4 JENIS COM (persis
    col_keys _compute_com_series versi lama: sorted set to_numeric
    Tanggal baris 4 JENIS, kunci _chrono_key) — di-cache per identitas
    df (deterministik per data)."""
    # AUDIT FIX 4c-2: reset+isi+simpan com_col_keys atomik — tanpa
    # kunci thread lain bisa me-reset cache di antara cek dan simpan
    # → kunci tanggal utk frame yang salah tersimpan sebagai "hit".
    with _PERF_LOCK:
        st = _perf_state(df)
        if st["com_col_keys"] is None:
            m = _col_isin_mask(df, "JENIS", _COM_JENIS)
            tn = pd.to_numeric(df.loc[m, "Tanggal"], errors="coerce")
            st["com_col_keys"] = sorted(set(tn.dropna().tolist()),
                                         key=_chrono_key)
        return st["com_col_keys"]


# v3.23.47 — _com_d_median DIHAPUS (bukti label CEK "COM Tinggi/
# Rendah" dari popup — analisa COM dihapus total atas permintaan user;
# footer popup kini hanya menyajikan rata-rata COM/ACR mentah). Kolom
# popup COM/ACR/Avg COM/Avg ACR (data mentah) TETAP utuh.


def _compute_com_series(df: pd.DataFrame, nama_barang: str,
                        nama_resto: str, satuan: str | None = None) -> dict:
    """v3.9.25 — COM (pemakaian) per tanggal utk 1 pasangan (barang, resto).

    PORT PERSIS laporan_deviasi_view._compute_com_matrix (tab 🚨 Anomali
    COM / baris 6.PEMAKAIAN (COM) — formula v3.9.5):
        com(t) = so_prev(t) + IN(t) − BK(t) − SO(t)

    SEMANTIK KOLOM GLOBAL (diverifikasi parity vs matrix laporan):
    so_prev(t) = SO pasangan di tanggal kolom GLOBAL SEBELUM t — kolom
    global = union tanggal baris 4 JENIS (SALDO AWAL · 1.SO · 4.IN ·
    8.BARANG KELUAR) dari SEMUA pasangan di frame (persis col_keys
    laporan).

    v3.11.10 — FIX (audit 3-a) bug #1/#2: HANYA hari yang SO-nya
    tercatat di KEDUA ujung yang menghasilkan com —
      • SO(t) tak direkam (tak ada baris 1.SO pasangan di tanggal itu)
        → com(t) ABSENT (popup menampilkan kolom kosong, bukan angka
        0-based garbage — probe_valid_days BEBEK t3 dulu menampilkan
        35 = SO(2)+IN(3)−0);
      • basis so_prev(t) = nilai SO kolom global sebelumnya HANYA bila
        1.SO pasangan tercatat di kolom itu (t4 BEBEK: kolom t3 hanya
        ber-IN → com(4) absent, dulu −15 = 0−SO(4));
      • com(1) = SALDO AWAL(1) bila ada baris SA asli, else nilai SO
        penutupan bulan lalu (kolom negatif kronologis TERAKHIR yang
        MEREKAM 1.SO pasangan — BEBEK: penutupan −28=40, bukan kunci
        kalender terakhir −30 yang hanya ber-BM → com(1)=10, dulu
        −30); keduanya absen → com(1) absent.
    (Baris filler 1.SO/SALDO AWAL NILAI=0 sudah dibuang di append1 —
    fix fondasi audit 3-0; presence di sini = benar-benar direkam.)

    Dihitung DALAM grup satuan yang diklik (pola FIX 35-b — konsisten
    dgn angka popup GR/PCS; matriks Anomali COM level pasangan tanpa
    satuan → identik utk pasangan 1-satuan, seluruh data real).
    Return: {tanggal(float) → nilai com} — HANYA tanggal ber-com
    bermakna; kosong bila tak ada baris.
    """
    if df is None or df.empty:
        return {}

    # kolom GLOBAL (semua pasangan — mirror col_keys laporan)
    # FIX 6e-PERF — astype(str)+isin+to_numeric full-frame di-cache per
    # identitas df (IDENTIK hasil versi lama).
    col_keys = _com_col_keys(df)
    if not col_keys:
        return {}

    # baris pasangan (+satuan) 4 JENIS
    # FIX 6e-PERF — mask via kode factorize (IDENTIK astype(str) == /
    # isin versi lama; objek == full-frame × 4 diganti kode int).
    mask = (_col_code_mask(df, "Nama Barang", nama_barang)
            & _col_code_mask(df, "NAMA RESTO", nama_resto)
            & _col_isin_mask(df, "JENIS", _COM_JENIS))
    if satuan is not None:
        mask &= _col_code_mask(df, "SATUAN", satuan)
    sub = df[mask]
    if sub.empty:
        return {}

    tgl = pd.to_numeric(sub["Tanggal"], errors="coerce")
    nilai = pd.to_numeric(sub["NILAI"], errors="coerce")
    sub = sub.assign(_t=tgl, _v=nilai).dropna(subset=["_t"])
    if sub.empty:
        return {}

    # SALDO AWAL mentah per tanggal (TANPA fill — bedakan 'SA ada' dari
    # 'SA tidak ada'; mirror jenis_df(..., fill=False) laporan; dobel
    # SA dijumlahkan defensif — pivot laporan memakai aggfunc sum).
    sa_raw: dict = {}
    sa_rows = sub[sub["JENIS"].astype(str) == _JENIS_SA] \
        .dropna(subset=["_v"])
    for t, v in zip(sa_rows["_t"], sa_rows["_v"]):
        sa_raw[t] = sa_raw.get(t, 0.0) + float(v)

    # pivot SO/IN/BK per tanggal pasangan (fill 0 — mirror jenis_df
    # fill=True laporan; reindex ke kolom GLOBAL dilakukan via .get)
    piv = sub[sub["JENIS"].astype(str)
              .isin((_JENIS_SO, _JENIS_IN, _JENIS_BK))] \
        .pivot_table(index="_t", columns="JENIS", values="_v",
                     aggfunc="sum", fill_value=0.0)
    for col in (_JENIS_SO, _JENIS_IN, _JENIS_BK):
        if col not in piv.columns:
            piv[col] = 0.0

    def _num(v) -> float:
        """float() NaN/invalid-safe → 0.0 (defensif — pivot sudah
        fill 0, jalur .get default 0.0)."""
        try:
            f = float(v)
        except (TypeError, ValueError):
            return 0.0
        return 0.0 if pd.isna(f) else f

    so_s = piv[_JENIS_SO]
    in_s = piv[_JENIS_IN]
    bk_s = piv[_JENIS_BK]

    # v3.11.10 — FIX (audit 3-a): kehadiran 1.SO pasangan per tanggal
    # (baris ADA ≠ nilai 0) + SO penutupan = kolom negatif kronologis
    # TERAKHIR yang MEREKAM 1.SO pasangan ini (kunci kalender terakhir
    # bisa hanya ber-BM/IN tanpa SO — probe_valid_days BEBEK: −30 ber-BM,
    # penutupan nyata −28 ber-SO 40).
    so_pres: set = {
        float(t) for t in sub.loc[
            sub["JENIS"].astype(str) == _JENIS_SO, "_t"].tolist()}
    closing = None
    for t in reversed(col_keys):
        if float(t) < 0 and float(t) in so_pres:
            closing = _num(so_s.get(t, 0.0))
            break

    com: dict = {}
    for i, t in enumerate(col_keys):
        if float(t) not in so_pres:
            continue          # SO(t) tak direkam → com(t) tak bermakna
        try:
            is_t1 = int(float(t)) == 1
        except (TypeError, ValueError):
            is_t1 = False
        if is_t1:
            if t in sa_raw:
                base = sa_raw[t]       # basis com(1) = SA pair (audit fix)
            elif closing is not None:
                base = closing         # else: SO penutupan bulan lalu
            else:
                continue               # tanpa basis → com(1) undefined
        elif i == 0:
            continue                   # kolom pertama: tak ada t−1
        elif float(col_keys[i - 1]) not in so_pres:
            continue          # SO(t−1) tak direkam → basis 0 = garbage
        else:
            base = _num(so_s.get(col_keys[i - 1], 0.0))
        com[t] = (base + _num(in_s.get(t, 0.0)) - _num(bk_s.get(t, 0.0))
                  - _num(so_s.get(t, 0.0)))
    return com


def _pair_presence(df: pd.DataFrame, nama_barang: str, nama_resto: str,
                   jenis: str, satuan: str | None = None) -> set:
    """v3.11.9 — set tanggal(float) yang punya BARIS JENIS utk pasangan
    (presence — membedakan 'baris ada bernilai 0' dari 'tidak direkam',
    mirror com_analisa _mat(..., presence=True))."""
    if df is None or df.empty:
        return set()
    mask = (_col_code_mask(df, "Nama Barang", nama_barang)
            & _col_code_mask(df, "NAMA RESTO", nama_resto)
            & df["JENIS"].isin((jenis,)).to_numpy())
    if satuan is not None:
        mask &= _col_code_mask(df, "SATUAN", satuan)
    sub = df[mask]
    if sub.empty:
        return set()
    tgl = pd.to_numeric(sub["Tanggal"], errors="coerce")
    return {float(t) for t in tgl.dropna().tolist()}


def _perf_state(df: pd.DataFrame) -> dict:
    """FIX 6e-PERF — state cache utk objek df ini (reset saat identitas
    berganti)."""
    # AUDIT FIX 4c-2: reset di bawah kunci (pemanggil memegang
    # _PERF_LOCK — RLock re-entrant utk panggilan bersarang).
    with _PERF_LOCK:
        if _PERF_CACHE["df"] is not df:
            _PERF_CACHE["df"] = df
            _PERF_CACHE["codes"] = {}
            _PERF_CACHE["com_col_keys"] = None
        return _PERF_CACHE


def build_popup_rows(data: pd.DataFrame, nama_barang: str,
                     nama_resto: str, satuan: str | None = None,
                     h: int | None = None,
                     saldo_sistem_map: dict | None = None,
                     saldo_sistem_mode: str = "4217",
                     po_menunggu_map: dict | None = None
                     ) -> pd.DataFrame:
    """Pure pandas (thread-safe) — siapkan baris popup per Tanggal.

    Hanya 3 JENIS yang dipakai (permintaan user: nilai saldo akhir, SO,
    IN, deviasi — TANPA OUT/BARANG KELUAN/BARANG MASUK):
      Saldo Akhir = Σ 2.SALDO AKHIR · SO = Σ 1.SO · IN = Σ 4.IN
      Deviasi = SO − Saldo Akhir (baris H dapat menimpa Saldo Akhir
      dgn saldo sistem 42.17 — lihat blok v3.11.59 di bawah; HANYA
      baris Tanggal H yang identik kolom Deviasi tabel utama, baris
      lain = deviasi running-stock harian).

    v3.9.25 — dua kolom baru (user: "tambah kolom nomor po dan COM"):
      Nomor PO = nomor pesanan pembelian baris 4.IN per tanggal
                 (split koma → dedup → urut → gabung — pola Nomor);
      COM      = pemakaian harian, formula PERSIS
                 laporan_deviasi_view._compute_com_matrix
                 (_compute_com_series — kolom tanggal GLOBAL, parity
                 vs matrix Anomali COM). Tanggal tampil di luar kolom
                 global (mis. hanya 2.SALDO AKHIR) → COM kosong (tab
                 Anomali COM juga tak punya nilainya). v3.11.10 —
                 tanggal yang SO(t)/SO(t−1)-nya tak tercatat juga
                 kosong (com undefined, bukan 0-based garbage — audit
                 3-a bug #1/#2).

    satuan (FIX 35-b / audit 34-b RISK-2): tabel utama memivot per
    (Nama Barang × NAMA RESTO × SATUAN) — pasangan yang punya baris GR
    DAN PCS menghasilkan 2 baris terpisah, jadi popup HARUS mengagregasi
    grup satuan yang sama dgn BARIS YANG DIKLIK (dulu jumlah lintas-
    satuan: GR Dev 2 + PCS Dev 5 → popup 7, tak cocok dgn keduanya).
    KEPUTUSAN kesamaan STRICT (TANPA OR satuan-NA): pivot utama
    (pivot_table dropna default) MENGHAPUS baris ber-SATUAN NA dari
    semua grup — baris NA tidak pernah menyumbang nilai baris tabel
    utama manapun (probe 35b_probe_na_satuan), jadi memasukkannya akan
    membuat popup LEBIH BESAR dari baris utama DAN terhitung ganda di
    popup GR maupun PCS. Di output pipeline append1 SATUAN memang
    konstan per pasangan (lookup LANGKAH 8 fillna per pasangan) — bentuk
    2-satuan hanya dari data satuan eksplisit, persis bentuk yang
    dimodelkan indeks pivot. None = tanpa filter satuan (perilaku lama
    utk pemanggil lain).

    v3.19.2 — kolom "Keterangan PO" + param in_detail DIHAPUS (user:
    "pop up di tab deviasi gr dan pcs kolom keternagan PO juga hapus
    aja ya, hapus juga dead code nya") — potensi PO tetap hidup sbg
    segmen CEK tabel utama (po_keterangan.potensi_po_map di
    deviasi_view, TIDAK dihapus).

    v3.11.9 — kolom "ACR" + "Avg COM" / "Avg ACR" (h diberikan):
    ACR = Σ 9.ACR per tanggal (pemakaian sistem); Avg COM / Avg ACR
    = rata-rata COM / ACR jendela 1..H−1 hari-valid — DIISI CUMA di
    baris Tanggal H (user: "hanya di baris H"; baris lain kosong);
    n hari valid terekspos via out.attrs["avg_days"] / ["avg_h"] utk
    footer status. h None/pemanggil lama → kolom ACR tetap (data-
    driven), kolom Avg kosong semua.

    v3.11.59 — FIX POPUP 42.17 (P1): kolom "Saldo Akhir" baris
    Tanggal H kini MENGIKUTI mode saldo sistem tabel utama. Mode
    "4217" (default) DAN pasangan ada di saldo_sistem_map (peta
    {(Nama Barang, NAMA RESTO): nilai} folder '6. 42.17' — peta yang
    sama dgn kolom Sistem tabel, diteruskan DeviasiView.
    _on_double_click) → Saldo Akhir baris H = nilai sistem 42.17
    (Deviasi baris H = SO_H − sistem, PERSIS kolom Deviasi tabel
    utama; dulu running-stock → Deviasi popup BERTENTANGAN dgn
    tabel). Baris tanggal LAIN tetap running-stock (tabel utama hanya
    menimpa Sistem di H). Mode "pivot" / peta kosong / pasangan tak
    ada di peta → perilaku lama (running-stock semua baris).
    saldo_sistem_map None/pemanggil lama → tanpa override (test
    kompatibel).

    v3.16.1 — KOLOM "Barang Masuk" (user: "Pada tab deviasi gr dan
    deviasi pcs pop up nya tambahain kolom barang masuk ya"):
    Σ NILAI JENIS '5.BARANG MASUK' (qty rekap resto) per tanggal —
    pembanding langsung IN sistem vs BM rekap (formula pivot
    7.Selisih IN = BM − IN; pola popup Pivot v3.13.2), satuan-scoped
    (_bm_series mirror _acr_series). Tanggal tanpa baris BM → NaN
    (kolom kosong — 'tak direkam' ≠ 'BM 0'; di data real append1
    baris BM ter-fillna 0 per tanggal rekap → '-' = tanpa gerakan).
    Indeks baris TETAP 3 JENIS (tanggal BM-only tak memunculkan
    baris baru — pola kolom ACR v3.11.9; kolom lama tak bergeser
    selain sisipan baru).

    v3.23.52 — BARIS INFO "Status Saat Ini" PO MENUNGGU (user: PO
    ber-Status 'Menunggu diproses' Rincian PO 32.43 juga terlihat
    di popup GR/PCS, BUKAN hanya di tab Rekap Selisih IN):
    param ``po_menunggu_map`` = {(resto, barang): [nomor PO, ...]}
    (pipeline po_menunggu_nomor_map — SATU mekanisme identifikasi
    dgn Rekap Selisih IN; kunci pasangan KANONIK norm_nama_resto_key
    × norm_nama_barang_key — lookup di sini menormalkan
    nama_resto/nama_barang dgn _norm_resto_lalu/_norm_name_lalu yang
    mendelegasi ke fungsi KANONIK yang sama → drift ejaan/
    kapitalisasi/format Cabang-PO tetap cocok). Pasangan punya PO
    menunggu → SATU baris info paling bawah: Tanggal = 'Status Saat
    Ini', kolom Nomor PO = '⏳ Menunggu: PO.xxx, PO.yyy' (dedup +
    terurut — defensif di sini juga), kolom lain kosong.
    PO menunggu = keadaan TERKINI (bukan transaksi bertanggal) →
    nomornya TIDAK pernah masuk sel Nomor PO baris tanggal mana pun
    (baris 4.IN tetap murni transaksi IN — nomor PO IN tak boleh
    hilang/berubah; PO menunggu tak boleh dianggap IN aktual di
    tanggal tertentu). Baris info TIDAK menyentuh nilai/satuan GR/PCS
    apa pun (agregasi numerik per satuan tak berubah — semua kolom
    numerik baris info kosong).
    ``po_menunggu_map`` None/kosong/pasangan tak ada/popup data
    kosong → output PERSIS perilaku lama (tanpa baris info —
    pemanggil lain/test lama tak tersentuh).
    """
    empty = pd.DataFrame(columns=["Tanggal", "Saldo Akhir", "SO", "IN",
                                  "Barang Masuk", "Nomor", "Nomor PO",
                                  "COM", "ACR", "Avg COM", "Avg ACR",
                                  "Deviasi"])
    if data is None or data.empty:
        return empty

    df = data
    # T-2 FIX — normalisasi sentinel satuan: "" (baris pivot satuan-NaN /
    # sel tree kosong, pasangan IN-only) ≡ None = TANPA filter satuan.
    # Sebelumnya "" lolos guard `is not None` di mask SATUAN & helper
    # satuan-scoped (COM/ACR/Avg/presence) lalu _col_code_mask(df,
    # "SATUAN", "") tak pernah cocok (SATUAN NaN → astype(str) 'nan') →
    # popup KOSONG utk baris itu; normalisasi di sini menjaga SEMUA
    # lookup satuan fungsi ini konsisten.
    satuan = satuan or None
    # FIX 6e-PERF — mask pasangan via kode factorize astype(str) (cache
    # per identitas df; IDENTIK hasil mask versi lama — objek == full-
    # frame × 3 + astype × 3 per popup diganti kode int ≈ 0,1 ms).
    # JENIS tetap isin RAW (persis versi lama — tanpa astype).
    mask = (_col_code_mask(df, "Nama Barang", nama_barang)
            & _col_code_mask(df, "NAMA RESTO", nama_resto)
            & df["JENIS"].isin(
                (_JENIS_SALDO, _JENIS_SO, _JENIS_IN)).to_numpy())
    # FIX 35-b — filter SATUAN grup yang diklik (astype(str) dua sisi:
    # encoding identik dgn nilai kolom Satuan yang dirender tree).
    if satuan is not None:
        mask &= _col_code_mask(df, "SATUAN", satuan)
    sub = df[mask]
    if sub.empty:
        return empty

    tgl = pd.to_numeric(sub["Tanggal"], errors="coerce")
    nilai = pd.to_numeric(sub["NILAI"], errors="coerce")
    sub = sub.assign(_t=tgl, _v=nilai).dropna(subset=["_t"])

    if sub.empty:
        return empty

    # v3.9.22 — Nomor dokumen IN per tanggal (user: "Pop up di tab
    # Deviasi GR dan PCS ada Nomor nya juga Misal IT...... atau
    # RI......"): kumpulkan Nomor baris 4.IN per tanggal (satu baris
    # bisa memuat beberapa nomor sekaligus, dipisah koma di data sumber
    # → dipecah, didedup, diurut, digabung kembali).
    _nomor_per_tgl: dict = {}
    # v3.9.25 — Nomor PO baris 4.IN per tanggal (pola Nomor: split koma
    # → dedup → urut → gabung; IT. pemindahan biasanya tanpa PO → kosong).
    _po_per_tgl: dict = {}
    if "Nomor" in sub.columns:
        in_rows = sub[sub["JENIS"] == _JENIS_IN]
        for _t, _no in zip(in_rows["_t"], in_rows["Nomor"]):
            if pd.isna(_no):
                continue
            for part in str(_no).split(","):
                part = part.strip()
                if part:
                    _nomor_per_tgl.setdefault(_t, set()).add(part)
        if "Nomor PO" in in_rows.columns:
            for _t, _po in zip(in_rows["_t"], in_rows["Nomor PO"]):
                if pd.isna(_po):
                    continue
                for part in str(_po).split(","):
                    part = part.strip()
                    if part:
                        _po_per_tgl.setdefault(_t, set()).add(part)

    # v3.9.25 — COM per tanggal (formula identik Anomali COM; dihitung
    # TERPISAH dari pivot tampilan 3 JENIS supaya union tanggal-nya =
    # persis union 4 JENIS laporan — baris tampilan tidak berubah).
    _com_by_t = _compute_com_series(df, nama_barang, nama_resto, satuan)

    wide = sub.pivot_table(index="_t", columns="JENIS", values="_v",
                           aggfunc="sum", fill_value=0.0)

    for col in (_JENIS_SALDO, _JENIS_SO, _JENIS_IN):
        if col not in wide.columns:
            wide[col] = 0.0

    out = pd.DataFrame({
        "_t": wide.index,
        "Saldo Akhir": wide[_JENIS_SALDO].to_numpy(),
        "SO": wide[_JENIS_SO].to_numpy(),
        "IN": wide[_JENIS_IN].to_numpy(),
    })
    # v3.11.59 — FIX POPUP 42.17 (P1): tabel utama (blok override
    # deviasi_view._compute_pivot) MENIMPA kolom Sistem dgn saldo
    # sistem file 42.17 folder '6. 42.17' saat mode "4217" (default)
    # — popup dulu TIDAK menerima peta/mode itu → Deviasi baris H =
    # SO_H − running-stock, BERTENTANGAN dgn kolom Deviasi tabel
    # (bukti eksekusi: tabel Sistem=999/Deviasi=−909 vs popup baris H
    # Saldo Akhir=60/Deviasi=30). Kini di BARIS Tanggal H SAJA:
    # Saldo Akhir = nilai peta 42.17 (kunci normalisasi identik tabel
    # utama: _norm_name_lalu(b) + "\x1f" + _norm_resto_lalu(r)) →
    # Deviasi H = SO_H − sistem PERSIS tabel; baris tanggal LAIN
    # tetap running-stock (tabel hanya menimpa Sistem di H). Mode
    # "pivot"/peta kosong/pasangan tak ada di peta/nilai NaN → tanpa
    # override (perilaku lama; mirror mask notna tabel utama — entri
    # bernilai NaN efektif tidak menimpa).
    _ss_val = None
    if saldo_sistem_map and saldo_sistem_mode == "4217" and h is not None:
        _ss_lookup = {f"{_norm_name_lalu(b)}\x1f{_norm_resto_lalu(r)}": v
                      for (b, r), v in saldo_sistem_map.items()}
        _ss_val = _ss_lookup.get(
            f"{_norm_name_lalu(nama_barang)}\x1f"
            f"{_norm_resto_lalu(nama_resto)}")
    _ss_applied_t = None
    if _ss_val is not None and not pd.isna(_ss_val):
        _ss_mask_h = out["_t"].astype(float) == float(h)
        if _ss_mask_h.any():
            out.loc[_ss_mask_h, "Saldo Akhir"] = float(_ss_val)
            _ss_applied_t = float(h)
    # v3.16.0 — FIX (audit V3 U-14): Deviasi hanya dihitung bila baris
    # 2.SALDO AKHIR benar-benar ADA pada tanggal itu (atau baris H
    # ter-override 42.17 di atas). pivot_table(fill_value=0.0) dulu
    # MENGARANG Saldo Akhir=0 utk tanggal tanpa baris saldo → Deviasi
    # = SO − 0 = SO PENUH: semua baris bulan-lalu (rekap lalu tak
    # membawa baris saldo) menampilkan "Deviasi" setinggi SO penutupan
    # — angka salah yang terlihat user di setiap popup berisi baris
    # bulan-lalu. Tanggal tanpa baris saldo → NaN (tampil kosong —
    # 'tidak ada baris' ≠ 'nilai 0', mirror kolom COM/ACR; presence
    # check ala so_pres _compute_com_series).
    _saldo_dates = frozenset(
        float(t) for t in sub.loc[sub["JENIS"] == _JENIS_SALDO, "_t"])
    out["Deviasi"] = [
        (float(s) - float(a))
        if (float(t) in _saldo_dates or float(t) == _ss_applied_t)
        else float("nan")
        for t, s, a in zip(out["_t"], out["SO"], out["Saldo Akhir"])
    ]
    out["Nomor"] = [", ".join(sorted(_nomor_per_tgl.get(t, ())))
                    for t in out["_t"]]
    out["Nomor PO"] = [", ".join(sorted(_po_per_tgl.get(t, ())))
                       for t in out["_t"]]
    # v3.9.25 — COM: numerik mentah (belum diformat) supaya minus tetap
    # terdeteksi _is_neg_display setelah diformat; tanggal di luar union
    # 4 JENIS → NaN (kolom kosong, bukan 0).
    out["COM"] = [_com_by_t.get(t, float("nan")) for t in out["_t"]]

    # v3.11.9 — ACR per tanggal (pemakaian sistem 9.ACR); tanggal tanpa
    # baris 9.ACR → NaN (kolom kosong — bedakan 'pemakaian 0' tak
    # lazim dari 'tidak ada baris'; mirror COM).
    _acr_by_t = _acr_series(df, nama_barang, nama_resto, satuan)
    out["ACR"] = [_acr_by_t.get(t, float("nan")) for t in out["_t"]]

    # v3.16.1 — Barang Masuk per tanggal (qty rekap resto
    # 5.BARANG MASUK — pembanding IN, pola popup Pivot v3.13.2);
    # tanggal tanpa baris BM → NaN (kolom kosong — 'tak direkam' ≠
    # 'BM 0'; mirror COM/ACR).
    _bm_by_t = _bm_series(df, nama_barang, nama_resto, satuan)
    out["Barang Masuk"] = [_bm_by_t.get(t, float("nan"))
                           for t in out["_t"]]

    # v3.11.9 — Avg COM / Avg ACR: diisi CUMA di baris Tanggal H.
    out["Avg COM"] = float("nan")
    out["Avg ACR"] = float("nan")
    _avg_days = None
    if h is not None:
        _avg_com, _avg_acr, _avg_days = _com_acr_avg(
            df, nama_barang, nama_resto, satuan, h)
        _h_mask = out["_t"].astype(float) == float(h)
        if _h_mask.any():
            _i = int(out.index[_h_mask][0])
            out.at[_i, "Avg COM"] = _avg_com
            out.at[_i, "Avg ACR"] = _avg_acr

    # label tampilan + urut kronologis (numerik — negatif abs 25..31
    # < positif 101..131, jadi bulan lalu dulu lalu 1..31)
    out["Tanggal"] = out["_t"].map(_fmt_tanggal)
    out = out.assign(_k=out["_t"].map(_chrono_key)) \
        .sort_values("_k") \
        .drop(columns=["_k"]).reset_index(drop=True)

    # format angka Indonesia (string — siap render); v3.11.9 — ACR +
    # Avg COM / Avg ACR ikut (NaN → ''); v3.16.1 — Barang Masuk ikut
    # (pola kolom numerik; NaN → '').
    for col in ("Saldo Akhir", "SO", "IN", "Barang Masuk", "COM", "ACR",
                "Avg COM", "Avg ACR", "Deviasi"):
        out[col] = out[col].map(_fmt_num)

    res = out[["Tanggal", "Saldo Akhir", "SO", "IN", "Barang Masuk",
               "Nomor", "Nomor PO", "COM", "ACR", "Avg COM", "Avg ACR",
               "Deviasi"]]
    # v3.23.52 — BARIS INFO "Status Saat Ini" PO MENUNGGU (lihat
    # docstring): pasangan ber-PO 'Menunggu diproses' → satu baris
    # info paling bawah, kolom Nomor PO berpenanda ⏳ — satu-satunya
    # tambahan; sel Nomor PO baris tanggal mana pun TIDAK tersentuh
    # (murni transaksi IN — rule #1/#2). Lookup kunci KANONIK
    # (_norm_resto_lalu/_norm_name_lalu mendelegasi ke
    # norm_nama_resto_key/norm_nama_barang_key — fungsi yang sama dgn
    # _po_menunggu_pairs sisi PO → drift ejaan/kapitalisasi/Cabang-PO
    # tetap cocok). Dedup+urut defensif (peta produksi sudah dedup+
    # urut; pemanggil masa depan dgn daftar mentah tetap aman).
    # res kosong (popup tanpa baris tanggal) → TANPA baris info:
    # jalur empty-state dialog ('Tidak ada baris data pasangan ini')
    # tak boleh berubah wujud oleh peta.
    if po_menunggu_map and not res.empty:
        _po_wait = po_menunggu_map.get(
            (_norm_resto_lalu(nama_resto), _norm_name_lalu(nama_barang)))
        if _po_wait:
            _po_wait = sorted({str(_n).strip() for _n in _po_wait
                               if str(_n).strip()})
        if _po_wait:
            _info = {c: "" for c in res.columns}
            _info["Tanggal"] = "Status Saat Ini"
            _info["Nomor PO"] = "⏳ Menunggu: " + ", ".join(_po_wait)
            res = pd.concat(
                [res, pd.DataFrame([_info], columns=list(res.columns))],
                ignore_index=True)
    # v3.11.9 — ekspos info rata-rata utk footer popup (set pada frame
    # FINAL — pandas attrs tidak selalu propagasi lewat seleksi kolom;
    # concat v3.23.52 tak melestarikan attrs → pasang SETELAH sisipan).
    if h is not None:
        res.attrs["avg_days"] = _avg_days
        res.attrs["avg_h"] = h
    return res


