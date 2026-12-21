"""satuan_besar.py — kolom presentasi "Selisih IN (Satuan Besar)" (v3.23.42)
dan "Rasio Satuan" (v3.23.43).

Lapisan PRESENTASI tambahan untuk tab 📤 Rekap Selisih IN: menguraikan
nilai ``Selisih IN`` (satuan dasar — GR, dsb.) menjadi jumlah KEMASAN
TERBESAR yang valid + sisa satuan dasar (mis. ``3 KARTON``, ``1 KARTON
200 GR``) supaya mudah dibaca user, dan menampilkan RASIO kemasan yang
benar-benar dipakai (``1 KARTON = 5.200 GR``). Kolom numerik asli TIDAK
disentuh — semua perhitungan downstream (saldo · analisa · export
numerik · sort numerik) tetap memakai angka asli.

SUMBER KONVERSI — SATU-SATUNYA: conversion map app
(``audit_result["konversi_map"]`` ← ``konversi_satuan.build_konversi_map``
dari baris IN 42.05 + 32.24; kunci ``{"rasio": {(barang, satuan): rasio},
"terkecil": {barang: satuan_dasar}, "konflik": {(barang, satuan), ...}}``).
TIDAK ada rasio baru/hardcode/tebakan satuan di modul ini — hanya membaca
peta yang sudah ada.

AUDIT KONSISTENSI SATUAN (task §2 — prasyarat konversi):
rantai Selisih IN = BM(rekap resto, kolom SATUAN rekap) − IN(42.05
'#Qty. Terkecil' · 32.24 'Kts (Unit#1)' · 99.01 '#Prime.Qty' = satuan
dasar). Konversi tampilan HANYA sah bila SATUAN baris rekap TERBUKTI ==
satuan dasar conversion map (``terkecil`` barang itu). Bila tidak cocok
(mis. rekap KG tapi dasar GR — data belum terbukti konsisten), hasil
TIDAK dipaksakan: kolom menampilkan NILAI ASLI + satuan yang diketahui
(fallback jujur — task: "jangan menampilkan angka kemasan yang
keliru"/"jangan mengarang hasil konversi").

RASIO MERAGUKAN (task §4 — v3.23.43): pasangan (barang, satuan) yang
rasionya BEDA antar baris sumber dicatat build_konversi_map di set
``"konflik"`` → kemasan tsb DIBUANG dari pemilihan (jangan menebak /
memakai rasio yang meragukan — kolom "Rasio Satuan" menampilkan '-';
bila kemasan valid lain tersedia, kemasan itulah yang dipakai).

Penguraian (task §3 — nilai absolut, tanda dipertahankan):
- jumlah kemasan = ⌊|selisih| / rasio⌋ ; sisa = |selisih| − n×rasio;
- kemasan 0 → sisa saja dalam satuan dasar;
- sisa 0 → jangan tampilkan sisa; kemasan & sisa → keduanya;
- negatif → minus di depan HASIL KESELURUHAN; nol → ``0 <dasar>``;
- v3.23.57 — PEMILIHAN KEMASAN PER BARIS BERDASARKAN KUANTITAS
  (revisi "pemilihan rasio satuan"): daftar kemasan valid barang
  itu diurutkan rasio TERBESAR → terkecil, lalu baris memakai
  kemasan TERBESAR yang rasionya masih dapat dipenuhi MINIMAL
  1 KALI oleh nilai absolut kuantitas; bila kemasan terbesar tak
  cukup → kemasan berikutnya yang lebih kecil; bila TIDAK ADA
  kemasan yang terpenuhi → kuantitas ditampilkan dalam satuan
  terkecil. (KARTON 1.000 / PACK 100 / PCS 1: 1.250 → "1 KARTON
  250 PCS"; 550 → "5 PACK 50 PCS"; 75 → "75 PCS"; -550 →
  "-5 PACK 50 PCS".) Kriteria "terpenuhi ≥ 1 kali" memakai inti
  dekomposisi yang SAMA (``_urai_pack`` — toleransi float identik),
  jadi kualifikasi selalu konsisten dgn hasil;
- rasio kandidat yang DIBUANG: rasio ≤ 1 / nol / negatif / NaN /
  non-finite (rasio 1 = satuan sama dengan dasar, bukan kemasan)
  + pasangan konflik v3.23.43;
- higien floating-point: sisa ~±ε relatif rasio dinolkan / dinaikkan
  ke kemasan penuh (anti ``0.00000001``);
- presisi mengikuti data: sisa bulat ditulis bulat (fmt ribuan
  Indonesia), pecahan 1 desimal (paritas _fmt_num engine);
- kolom "Rasio Satuan" (v3.23.57): menampilkan rasio kemasan yang
  BENAR-BENAR DIPILIH baris itu (mengikuti kuantitas — bisa beda
  antar baris barang yang sama); tak ada kemasan yang terpenuhi
  (kuantitas 0 / di bawah kemasan terkecil / NaN) → ``-``;
- RASIO (v3.23.44 fix presisi): rasio datang LANGSUNG dari data
  sumber (bukan hasil hitung) → ditampilkan TANPA pembulatan
  (``500.000,004``); qty/sisa (hasil hitung) tetap 1 desimal.
"""
from __future__ import annotations

import math

import pandas as pd

from ..pipeline.helpers import norm_nama_barang_key
from ..pipeline.konversi_satuan import _norm_sat
from .widgets_base import fmt_int_id

__all__ = [
    "KOLOM_RASIO_SATUAN",
    "KOLOM_SATUAN_BESAR",
    "build_satuan_besar_column",
    "build_satuan_besar_columns",
    "uraikan_ke_satuan_besar",
]

# Nama kolom tunggal — UI (COLUMNS/_ANALISA_COLS/priority) dan export
# (SELISIH_EXPORT_COLUMNS) memakai konstanta INI supaya judul kolom UI
# dan header Excel SELALU identik (task §5: "judul kolom konsisten").
KOLOM_SATUAN_BESAR = "Selisih IN (Satuan Besar)"
# v3.23.43 — kolom presentasi "Rasio Satuan" (task §3): rasio kemasan
# yang BENAR-BENAR dipakai baris itu, format "1 KARTON = 5.200 GR";
# data konversi tak lengkap / konflik → '-' (task §4). v3.23.57 —
# kemasan dipilih PER BARIS berdasar kuantitas → nilai kolom ini
# bisa BERBEDA antar baris barang yang sama; tak ada kemasan yang
# terpenuhi → '-'.
KOLOM_RASIO_SATUAN = "Rasio Satuan"

# Toleransi floating-point relatif rasio (task §3 poin 10): sisa dalam
# pita [−ε·rasio, +ε·rasio] dibaca 0; sisa dalam [rasio−ε·rasio, rasio)
# dibaca kemasan penuh. 1e-9 relatif cukup utk data qty (presisi ±0.1)
# sekaligus jauh di bawah konflik rasio nyata.
_EPS_REL = 1e-9


def _fmt_qty(v: float) -> str:
    """Angka gaya Indonesia (paritas _fmt_num engine): bulat → ribuan
    titik ('5.200'); pecahan → 1 desimal koma ('200,5')."""
    if v == int(v):
        return fmt_int_id(v)
    return f"{v:,.1f}".replace(",", "\u00a0").replace(".", ",") \
        .replace("\u00a0", ".")


def _fmt_rasio(v: float) -> str:
    """Rasio TANPA pembulatan (fix presisi v3.23.44): bulat → ribuan
    titik ('5.400'); pecahan → SEMUA digit nilai sumber, koma desimal
    ('500.000,004' — sampel 32.24 real memuat rasio 500000.004;
    _fmt_qty 1-desimal menampilkannya '500.000,0' ≠ nilai presisi).

    Rasio datang LANGSUNG dari data sumber (kolom 'Rasio Satuan' —
    bukan hasil pengurangan) sehingga bebas artefak floating-point;
    repr = shortest round-trip → tampil PERSIS nilai file (jangan
    menebak/membulatkan). Sisa/qty (hasil hitung a−n·rasio) TETAP
    memakai _fmt_qty 1-desimal — paritas _fmt_num engine + penahan
    residu float ('0,1' bukan '0,0999999999998').
    """
    v = float(v)
    if v == int(v):
        return fmt_int_id(v)
    s = repr(v)
    # defensif: notasi ilmiah/inf/nan tak teramati di jalur rasio
    # (kemasan terpilih selalu rasio > 1) → jatuh ke format lama.
    if "e" in s or "E" in s or "inf" in s or "nan" in s:
        return _fmt_qty(v)
    int_part, _, frac = s.partition(".")
    sign = "-" if int_part.startswith("-") else ""
    if sign:
        int_part = int_part[1:]
    return f"{sign}{fmt_int_id(int(int_part))},{frac}"


def _pilih_kemasan(kmap: dict | None, b_key: str) -> list:
    """[(satuan_kemasan, rasio), ...] kemasan VALID utk barang —
    TERURUT rasio TERBESAR → TERKECIL, atau [] bila tak ada kemasan
    > 1 di peta (v3.23.57 — revisi "pemilihan rasio satuan": daftar
    PENUH disiapkan per barang; kemasan yang DIPAKAI dipilih per
    baris berdasarkan kuantitas di ``_urai`` — bukan sekali memilih
    rasio terbesar untuk seluruh barang).
    Rasio ≤ 1 / nol / negatif / NaN / non-finite dibuang (rasio 1 =
    satuan dok == dasar, bukan kemasan); beberapa tingkat kemasan
    SEMUA disiapkan terurut; rasio antar barang TIDAK dicampur
    (kunci (barang, satuan) peta sudah per-barang).
    v3.23.43 (task §4): pasangan di set "konflik" (rasio BEDA antar
    baris sumber — meragukan) DIBUANG dari pemilihan — jangan menebak
    / memakai rasio yang diragukan; kemasan valid lain tetap masuk
    daftar. Urutan stabil: rasio sama → urutan sisipan peta."""
    if not kmap:
        return []
    rasio_map = kmap.get("rasio") or {}
    konflik = kmap.get("konflik") or frozenset()
    out: list[tuple[str, float]] = []
    for (b, s), r in rasio_map.items():
        if b != b_key or not s:
            continue
        if (b, s) in konflik:
            continue
        try:
            rf = float(r)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(rf) or rf <= 1.0 + _EPS_REL:
            continue
        out.append((s, rf))
    out.sort(key=lambda t: t[1], reverse=True)
    return out


def _urai_pack(a: float, rasio: float) -> tuple:
    """(n_pack, sisa) dekomposisi SATU kemasan — INTI BERSAMA
    (v3.23.57): dipakai BAIK oleh kualifikasi "kemasan ini dapat
    dipenuhi ≥ 1 kali" MAUPUN penguraian akhir, sehingga kriteria
    pemilihan dan hasil SELALU konsisten (toleransi float identik —
    tidak ada logika duplikat). Persis dekomposisi lama:
    n = ⌊a/rasio + ε⌋; sisa dalam pita [−ε·rasio, +ε·rasio] dibaca 0;
    sisa ~ kemasan penuh (a/rasio mendekati n+1 dari bawah) dinaikkan
    jadi kemasan + sisa 0 (anti residu float 0.00000001)."""
    n_pack = math.floor(a / rasio + _EPS_REL)
    sisa = a - n_pack * rasio
    _tol = _EPS_REL * max(1.0, rasio)
    if sisa < _tol:            # sisa ~ 0 → hilangkan (anti 0.00000001)
        sisa = 0.0
    elif sisa >= rasio - _tol:  # sisa ~ kemasan penuh → naikkan
        n_pack += 1
        sisa = 0.0
    return n_pack, sisa


def _fallback(v: float, satuan_norm: str) -> str:
    """Nilai asli + satuan yang DIKETAHUI (task §3 poin 9 — jangan
    mengarang konversi): satuan kosong/'-' → nilai saja. Nol → '0'
    (+satuan) — konsisten format, bukan '-' (kolom ini bermakna per
    baris). Nilai NaN ditangani SEBELUM masuk sini ('-')."""
    unit = "" if satuan_norm in ("", "-", "NAN", "NONE") else satuan_norm
    if v == 0:
        return f"0 {unit}".strip()
    s = _fmt_qty(abs(v))
    if unit:
        s = f"{s} {unit}"
    return (f"-{s}") if v < 0 else s


def uraikan_ke_satuan_besar(selisih, barang, satuan, kmap) -> str:
    """Format SATU nilai Selisih IN → string "n KEMASAN sisa DASAR".

    Keamanan (task §3 poin 8-10): selisih non-numerik/NaN → '-';
    barang kosong / satuan dasar tak diketahui / satuan baris ≠ satuan
    dasar / tanpa kemasan valid → FALLBACK nilai asli + satuan baris
    (tidak pernah mengarang hasil konversi).
    """
    # --- nilai: numerik & terhingga ---------------------------------
    if selisih is None:
        return "-"
    try:
        if pd.isna(selisih):
            return "-"
    except (TypeError, ValueError):
        pass
    try:
        v = float(selisih)
    except (TypeError, ValueError):
        return "-"
    if not math.isfinite(v):
        return "-"

    s_row = _norm_sat(satuan)

    # --- prasyarat konversi: kunci barang + peta ----------------------
    kmap = kmap or {}
    b_key = ""
    if barang is not None:
        # data sheet pengguna tak boleh menjatuhkan render tabel
        try:
            b_key = norm_nama_barang_key(str(barang))
        except (TypeError, ValueError, AttributeError):
            b_key = ""
    if not b_key:
        return _fallback(v, s_row)
    terkecil = ""
    try:
        terkecil = _norm_sat((kmap.get("terkecil") or {}).get(b_key))
    except (TypeError, ValueError, AttributeError):
        terkecil = ""
    # AUDIT SATUAN (task §2): baris rekap HARUS terbukti bersistem
    # satuan dasar peta. Satuan baris kosong ('-'/NA di rekap) atau
    # beda dasar → konversi DITOLAK (jangan menebak skala).
    if not terkecil or not s_row or s_row != terkecil:
        return _fallback(v, s_row)
    # v3.23.57 — daftar kemasan TERURUT (terbesar → terkecil);
    # kemasan yang dipakai dipilih PER BARIS oleh _urai sesuai
    # kuantitas (bukan sekali terbesar utk seluruh barang).
    packs = _pilih_kemasan(kmap, b_key)
    if not packs:
        return _fallback(v, s_row)
    s, _chosen = _urai(v, terkecil, packs)
    return s


def build_satuan_besar_columns(selisih, barang, satuan, kmap) -> tuple:
    """Bangun DUA kolom presentasi sekaligus (satu pass — v3.23.43):
    (list "Selisih IN (Satuan Besar)", list "Rasio Satuan").

    Kolom "Rasio Satuan" (task §3): rasio kemasan yang BENAR-BENAR
    dipakai utk baris itu — format "1 KARTON = 5.200 GR" (angka gaya
    Indonesia paritas _fmt_qty; rasio HANYA dari peta, tanpa hardcode).
    v3.23.57 — kemasan dipilih PER BARIS berdasar kuantitas (lihat
    ``_urai``): nilai kolom ini bisa BERBEDA antar baris barang yang
    sama (mis. 15.600 GR → KARTON; 200 GR → LUSIN; 8 GR → '-').
    Data konversi tak lengkap / pasangan konflik (task §4) / tak ada
    kemasan yang terpenuhi → '-'.

    Vektor-aman utk 10^4..10^5 baris (pola build_satuan_besar_column):
    normalisasi barang HANYA atas nilai UNIK (factorize), cache hasil
    per (b_key, satuan_row), pre-compute terkecil + DAFTAR kemasan
    (terurut terbesar → terkecil) per barang unik — daftar dihitung
    SEKALI per barang; pemilihan kemasan per baris hanya menyapu
    daftar pendek itu (biasanya 1-3 kemasan). ``selisih``/``barang``/
    ``satuan`` = list-like sejajar.
    """
    besar, rasio = [], []
    n = len(selisih)
    if n == 0:
        return besar, rasio
    selisih = list(selisih)
    barang = list(barang)
    satuan = list(satuan)

    # normalisasi barang unique-first (regex norm per nilai UNIK saja)
    b_ser = pd.Series(barang, dtype="object")
    _codes, _uniques = b_ser.factorize()
    _ukeys = [norm_nama_barang_key(u) for u in _uniques.tolist()]
    _ukeys.append(norm_nama_barang_key(float("nan")))  # kode -1 (NA)
    b_keys = [_ukeys[c] for c in _codes.tolist()]

    # pre-compute terkecil + daftar kemasan per barang unik (sekali
    # per barang — v3.23.57: _pilih_kemasan kini DAFTAR terurut desc)
    kmap = kmap or {}
    terkecil_of: dict[str, str] = {}
    packs_of: dict[str, list] = {}
    for bk in set(b_keys):
        if not bk:
            terkecil_of[bk] = ""
            packs_of[bk] = []
            continue
        try:
            terkecil_of[bk] = _norm_sat(
                (kmap.get("terkecil") or {}).get(bk))
        except (TypeError, ValueError, AttributeError):
            terkecil_of[bk] = ""
        packs_of[bk] = _pilih_kemasan(kmap, bk)

    cache: dict = {}
    for i in range(n):
        bk = b_keys[i]
        s_row = _norm_sat(satuan[i])
        key = (bk, s_row)
        state = cache.get(key)
        if state is None:
            terkecil = terkecil_of.get(bk, "")
            packs = packs_of.get(bk) or []
            if terkecil and s_row and s_row == terkecil and packs:
                state = ("ok", terkecil, packs)
            else:
                state = ("fallback",)
            cache[key] = state
        if state[0] == "fallback":
            # nilai tetap PER BARIS (angka beda); hanya validasi yang
            # di-cache per pasangan (barang, satuan). Rasio tak
            # terverifikasi → '-' (task §4 — jangan tebak).
            besar.append(_fallback_val(selisih[i], s_row))
            rasio.append("-")
            continue
        _, terkecil, packs = state
        # v3.23.57 — pemilihan kemasan PER BARIS (kuantitas baris ini);
        # kualifikasi & penguraian satu inti _urai_pack (tanpa duplikat
        # toleransi float). Cache hanya menyimpan data validasi +
        # daftar kemasan — kemasan TERPILIH bisa beda antar baris.
        s, chosen = _urai(selisih[i], terkecil, packs)
        besar.append(s)
        # v3.23.44 — presisi penuh utk rasio (fix _fmt_qty 1-desimal:
        # rasio sumber 500000.004 tampil '500.000,004', bukan
        # '500.000,0'); rasio tetap HANYA dari peta — tanpa hardcode.
        # v3.23.57 — rasio KEMASAN TERPILIH baris ini; tak ada kemasan
        # yang terpenuhi → '-' (task §8).
        rasio.append(f"1 {chosen[0]} = {_fmt_rasio(chosen[1])} {terkecil}"
                     if chosen else "-")
    return besar, rasio


def build_satuan_besar_column(selisih, barang, satuan, kmap) -> list:
    """Bangun SELURUH kolom "Selisih IN (Satuan Besar)" (list[str]) utk
    frame base engine (API v3.23.42 — dipertahankan; engine kini
    memakai build_satuan_besar_columns satu-pass utk DUA kolom).

    Vektor-aman utk 10^4..10^5 baris: normalisasi barang HANYA atas
    nilai UNIK (factorize — pola build_konversi_map v3.16.0 E-8), cache
    hasil per (b_key, satuan_row) — baris berulang (pasangan resto×
    barang lintas tanggal dgn selisih sama) tidak membayar ulang
    penguraian, dan validasi audit satuan berjalan sekali per pasangan
    unik. ``selisih``/``barang``/``satuan`` = list-like sejajar.
    """
    return build_satuan_besar_columns(selisih, barang, satuan, kmap)[0]


def _fallback_val(selisih, s_row: str) -> str:
    """_fallback setelah cek NaN (varian utk loop kolom)."""
    v = _to_float(selisih)
    if v is None:
        return "-"
    return _fallback(v, s_row)


def _urai(selisih, terkecil: str, packs: list) -> tuple:
    """Penguraian utk pasangan TERVERVALIDASI (satuan baris sudah
    cocok — s_row == terkecil) + daftar kemasan TERURUT terbesar →
    terkecil (``_pilih_kemasan``).

    v3.23.57 — PEMILIHAN KEMASAN PER BARIS BERDASARKAN KUANTITAS:
    sapu daftar dari TERBESAR; pakai kemasan PERTAMA yang rasionya
    masih dapat dipenuhi MINIMAL 1 KALI oleh |kuantitas| (dekomposisi
    _urai_pack menghasilkan n_pack ≥ 1 — kualifikasi == hasil, satu
    inti toleransi float). Kemasan terbesar tak cukup → kemasan
    berikutnya yang lebih kecil; TIDAK ADA yang terpenuhi → kuantitas
    dalam satuan terkecil. Negatif: pemilihan memakai nilai ABSOLUT,
    tanda minus tetap di depan hasil keseluruhan.

    Return (teks, kemasan_terpilih): kemasan_terpilih = (satuan,
    rasio) yang dipakai baris itu, atau None bila tak ada kemasan /
    nol / NaN (kolom "Rasio Satuan" menampilkan '-')."""
    v = _to_float(selisih)
    if v is None:
        return "-", None
    if v == 0:
        return f"0 {terkecil}", None
    a = abs(v)
    sign = "-" if v < 0 else ""
    for s_besar, rasio in packs:      # terbesar → terkecil
        n_pack, sisa = _urai_pack(a, rasio)
        if n_pack >= 1:
            if sisa == 0:
                return f"{sign}{int(n_pack)} {s_besar}", (s_besar, rasio)
            return (f"{sign}{int(n_pack)} {s_besar} "
                    f"{_fmt_qty(sisa)} {terkecil}"), (s_besar, rasio)
    # tak ada kemasan yang dapat dipenuhi → satuan terkecil (sisa
    # kuantitas utuh, task §4/§7)
    return f"{sign}{_fmt_qty(a)} {terkecil}", None


def _to_float(v):
    """float | None (None = NaN/invalid/non-finite — kolom '-')."""
    if v is None:
        return None
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None
