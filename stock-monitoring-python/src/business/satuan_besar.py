"""satuan_besar.py — kolom presentasi "Selisih IN (Satuan Besar)" (v3.23.42).

Lapisan PRESENTASI tambahan untuk tab 📤 Rekap Selisih IN: menguraikan
nilai ``Selisih IN`` (satuan dasar — GR, dsb.) menjadi jumlah KEMASAN
TERBESAR yang valid + sisa satuan dasar (mis. ``3 KARTON``, ``1 KARTON
200 GR``) supaya mudah dibaca user. Kolom numerik asli TIDAK disentuh —
semua perhitungan downstream (saldo · analisa · export numerik · sort
numerik) tetap memakai angka asli.

SUMBER KONVERSI — SATU-SATUNYA: conversion map app
(``audit_result["konversi_map"]`` ← ``konversi_satuan.build_konversi_map``
dari baris IN 42.05 + 32.24; kunci ``{"rasio": {(barang, satuan): rasio},
"terkecil": {barang: satuan_dasar}}``). TIDAK ada rasio baru/hardcode/
tebakan satuan di modul ini — hanya membaca peta yang sudah ada.

AUDIT KONSISTENSI SATUAN (task §2 — prasyarat konversi):
rantai Selisih IN = BM(rekap resto, kolom SATUAN rekap) − IN(42.05
'#Qty. Terkecil' · 32.24 'Kts (Unit#1)' · 99.01 '#Prime.Qty' = satuan
dasar). Konversi tampilan HANYA sah bila SATUAN baris rekap TERBUKTI ==
satuan dasar conversion map (``terkecil`` barang itu). Bila tidak cocok
(mis. rekap KG tapi dasar GR — data belum terbukti konsisten), hasil
TIDAK dipaksakan: kolom menampilkan NILAI ASLI + satuan yang diketahui
(fallback jujur — task: "jangan menampilkan angka kemasan yang
keliru"/"jangan mengarang hasil konversi").

Penguraian (task §3 — nilai absolut, tanda dipertahankan):
- jumlah kemasan = ⌊|selisih| / rasio⌋ ; sisa = |selisih| − n×rasio;
- kemasan 0 → sisa saja dalam satuan dasar;
- sisa 0 → jangan tampilkan sisa; kemasan & sisa → keduanya;
- negatif → minus di depan HASIL KESELURUHAN; nol → ``0 <dasar>``;
- rasio dipilih = KEMASAN TERBESAR yang valid utk barang itu (rasio
  terbesar > 1 dari peta; rasio ≤ 1 / nol / negatif / NaN dibuang —
  rasio 1 = satuan sama dengan dasar, bukan kemasan);
- higien floating-point: sisa ~±ε relatif rasio dinolkan / dinaikkan
  ke kemasan penuh (anti ``0.00000001``);
- presisi mengikuti data: sisa bulat ditulis bulat (fmt ribuan
  Indonesia), pecahan 1 desimal (paritas _fmt_num engine).
"""
from __future__ import annotations

import math

import pandas as pd

from ..pipeline.helpers import norm_nama_barang_key
from ..pipeline.konversi_satuan import _norm_sat
from .widgets_base import fmt_int_id

__all__ = ["KOLOM_SATUAN_BESAR", "build_satuan_besar_column",
           "uraikan_ke_satuan_besar"]

# Nama kolom tunggal — UI (COLUMNS/_ANALISA_COLS/priority) dan export
# (SELISIH_EXPORT_COLUMNS) memakai konstanta INI supaya judul kolom UI
# dan header Excel SELALU identik (task §5: "judul kolom konsisten").
KOLOM_SATUAN_BESAR = "Selisih IN (Satuan Besar)"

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


def _pilih_kemasan(kmap: dict | None, b_key: str):
    """(satuan_kemasan, rasio) kemasan TERBESAR valid utk barang — atau
    None bila tak ada kemasan > 1 di peta. Rasio ≤ 1 / nol / negatif /
    NaN / non-finite dibuang (rasio 1 = satuan dok == dasar, bukan
    kemasan). Beberapa tingkat kemasan → rasio TERBESAR menang (task
    §3 poin 5); rasio antar barang TIDAK dicampur (kunci (barang,
    satuan) peta sudah per-barang)."""
    if not kmap:
        return None
    rasio_map = kmap.get("rasio") or {}
    best = None
    for (b, s), r in rasio_map.items():
        if b != b_key or not s:
            continue
        try:
            rf = float(r)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(rf) or rf <= 1.0 + _EPS_REL:
            continue
        if best is None or rf > best[1]:
            best = (s, rf)
    return best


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
    pack = _pilih_kemasan(kmap, b_key)
    if pack is None:
        return _fallback(v, s_row)
    s_besar, rasio = pack

    # --- penguraian (absolut → tanda hasil keseluruhan) ---------------
    if v == 0:
        return f"0 {terkecil}"
    a = abs(v)
    n_pack = math.floor(a / rasio + _EPS_REL)
    sisa = a - n_pack * rasio
    _tol = _EPS_REL * max(1.0, rasio)
    if sisa < _tol:            # sisa ~ 0 → hilangkan (anti 0.00000001)
        sisa = 0.0
    elif sisa >= rasio - _tol:  # sisa ~ kemasan penuh → naikkan
        n_pack += 1
        sisa = 0.0
    sign = "-" if v < 0 else ""
    if n_pack <= 0:
        return f"{sign}{_fmt_qty(a)} {terkecil}"
    if sisa == 0:
        return f"{sign}{int(n_pack)} {s_besar}"
    return f"{sign}{int(n_pack)} {s_besar} {_fmt_qty(sisa)} {terkecil}"


def build_satuan_besar_column(selisih, barang, satuan, kmap) -> list:
    """Bangun SELURUH kolom (list[str]) utk frame base engine.

    Vektor-aman utk 10^4..10^5 baris: normalisasi barang HANYA atas
    nilai UNIK (factorize — pola build_konversi_map v3.16.0 E-8), cache
    hasil per (b_key, satuan_row) — baris berulang (pasangan resto×
    barang lintas tanggal dgn selisih sama) tidak membayar ulang
    penguraian, dan validasi audit satuan berjalan sekali per pasangan
    unik. ``selisih``/``barang``/``satuan`` = list-like sejajar.
    """
    n = len(selisih)
    if n == 0:
        return []
    selisih = list(selisih)
    barang = list(barang)
    satuan = list(satuan)

    # normalisasi barang unique-first (regex norm per nilai UNIK saja)
    b_ser = pd.Series(barang, dtype="object")
    _codes, _uniques = b_ser.factorize()
    _ukeys = [norm_nama_barang_key(u) for u in _uniques.tolist()]
    _ukeys.append(norm_nama_barang_key(float("nan")))  # kode -1 (NA)
    b_keys = [_ukeys[c] for c in _codes.tolist()]

    # pre-compute terkecil + kemasan per barang unik (sekali per barang)
    kmap = kmap or {}
    terkecil_of: dict[str, str] = {}
    pack_of: dict[str, tuple | None] = {}
    for bk in set(b_keys):
        if not bk:
            terkecil_of[bk] = ""
            pack_of[bk] = None
            continue
        try:
            terkecil_of[bk] = _norm_sat(
                (kmap.get("terkecil") or {}).get(bk))
        except (TypeError, ValueError, AttributeError):
            terkecil_of[bk] = ""
        pack_of[bk] = _pilih_kemasan(kmap, bk)

    out: list[str] = []
    cache: dict = {}
    for i in range(n):
        bk = b_keys[i]
        s_row = _norm_sat(satuan[i])
        key = (bk, s_row)
        state = cache.get(key)
        if state is None:
            terkecil = terkecil_of.get(bk, "")
            pack = pack_of.get(bk)
            if terkecil and s_row and s_row == terkecil and pack:
                state = ("ok", terkecil, pack[0], pack[1])
            else:
                state = ("fallback",)
            cache[key] = state
        if state[0] == "fallback":
            # nilai tetap PER BARIS (angka beda); hanya validasi yang
            # di-cache per pasangan (barang, satuan)
            out.append(_fallback_val(selisih[i], s_row))
            continue
        _, terkecil, s_besar, rasio = state
        out.append(_urai(selisih[i], s_row, terkecil, s_besar, rasio))
    return out


def _fallback_val(selisih, s_row: str) -> str:
    """_fallback setelah cek NaN (varian utk loop kolom)."""
    v = _to_float(selisih)
    if v is None:
        return "-"
    return _fallback(v, s_row)


def _urai(selisih, s_row: str, terkecil: str, s_besar: str,
          rasio: float) -> str:
    """Penguraian final utk pasangan TERVERVALIDASI (satuan sudah
    cocok — s_row == terkecil)."""
    v = _to_float(selisih)
    if v is None:
        return "-"
    if v == 0:
        return f"0 {terkecil}"
    a = abs(v)
    n_pack = math.floor(a / rasio + _EPS_REL)
    sisa = a - n_pack * rasio
    _tol = _EPS_REL * max(1.0, rasio)
    if sisa < _tol:
        sisa = 0.0
    elif sisa >= rasio - _tol:
        n_pack += 1
        sisa = 0.0
    sign = "-" if v < 0 else ""
    if n_pack <= 0:
        return f"{sign}{_fmt_qty(a)} {terkecil}"
    if sisa == 0:
        return f"{sign}{int(n_pack)} {s_besar}"
    return f"{sign}{int(n_pack)} {s_besar} {_fmt_qty(sisa)} {terkecil}"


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
