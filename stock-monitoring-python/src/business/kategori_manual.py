"""kategori_manual.py — logika murni Identifikasi Kategori Manual (v3.22.1).

DIEKSTRAK PERSIS dari metode class App di src/ui/app.py (era v3.11.7 →
v3.11.58) ke modul NETRAL bebas-import-Tkinter — langkah P1 decoupling:
UI PySide6 (src/ui_qt/views/config_view.py) dan UI Tk (src/ui/app.py —
kini wrapper tipis) memakai SATU sumber kebenaran; perilaku & hasil data
IDENTIK (tanpa implementasi kedua yang bisa bergeser).

Isi (murni — pandas/stdlib saja, tanpa widget):
- Konstanta: token blank, exclude non-stok, filter 42.17, regex versi.
- Persistence: manual_map/manual_save (config.json key 'KategoriManual',
  read-modify-write atomik + .bak) + kategori_seen.json (baseline BARU).
- Match whitelist/exclude 42.17 versi-toleran (prefix + family).
- rows_4217(): baris daftar barang bersaldo 42.17 (sort prioritas ✗
  belum-weekly → blank → BARU → nama; buang non-stok; kategori efektif
  manual > app-run).
- apply_live()/revert_live(): instant-apply / instant-revert KategoriManual
  ke append1_df in-place (mirror pipeline LANGKAH 5d — prioritas
  tertinggi, kunci kanonik norm_nama_barang_key) + snapshot pra-manual
  per sesi (pra) utk revert.

Kontrak versi riwayat lengkap: lihat komentar APP_VERSION src/version.py
+ CHANGELOG (v3.11.7/8/9/28/29/44/58, v3.20.2).
"""
from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
from pathlib import Path

import pandas as pd

# AUDIT FIX 4c-6 (import style): relatif `..pipeline` — konsisten dgn
# modul business lain; absolute `src.` patah di PyInstaller/alternate
# package root.
from ..pipeline.fn_4217 import DEFAULT_KATEGORI_WHITELIST
from ..pipeline.helpers import (
    KATEGORI_REKAP_VALUES,  # v3.11.45 — dialog kategori: rekap dulu
    norm_nama_barang_key,
    norm_nama_barang_key_series,
)


def fmt_int_id(v) -> str:
    """Format int ribuan Indonesia (paritas src/ui/widgets.py fmt_int_id
    — murni, sengaja tak meng-import modul widget Tk: modul ini harus
    hidup TANPA tkinter [target decoupling P1])."""
    return f"{int(v):,}".replace(",", ".")

# --- Konstanta (paritas class-attr App Tk — lihat _KAT_* app.py) -----
KAT_BLANK_TOKENS = ("", "-", "\u2014")
KAT_4217_FILTER_ALL = "Semua"
KAT_4217_FILTER_WL = "Whitelist 42.17"
KAT_4217_FILTER_BLANK = "(Tanpa Kategori 42.17)"

# kategori supplies/beban/aset = bukan stok opname resto (user v3.11.29:
# "take out kategori: SUPPLIES [OTHERS], 00.COST, 21.COST.ASSET,
# 20.ASSET.ASSET- TIDAK BOLEH — buang aja langsung di awal"): barang
# ber-kategori ini TIDAK PERNAH tampil di daftar (mode filter apa pun)
# dan keluar dari dropdown. Murni UI: pipeline 42.17 TETAP membaca saldo
# utuh (saldo dipakai pasangan kolom Sistem tab Deviasi). Match
# versi-toleran (prefix + family — drift 'V.2'/'V.3 BARU' tetap kena).
KAT_4217_EXCLUDE = (
    "SUPPLIES [OTHERS]",
    "00.COST",
    "21.COST.ASSET",
    "20.ASSET.ASSET- TIDAK BOLEH",
)

# regex versi-toleran IDENTIK fn_4217._VERSI_UJUNG (token versi ujung
# 'V.2'/'V.3 BARU' diabaikan saat match family).
KAT_VERSI_UJUNG = re.compile(r"V\.?\d+(BARU)?$")

_KAT_SEEN_FILE = "kategori_seen.json"

# Cache whitelist per (path, mtime) — paritas cls._KAT_WL_CACHE Tk +
# sadar-path (modul dipakai Tk DAN Qt yang bisa berbeda lokasi config).
_KAT_WL_CACHE: tuple | None = None


# ============================================================
# Persistence — KategoriManual (config.json)
# ============================================================
def manual_map(config_path) -> dict:
    """Baca key 'KategoriManual' dari config.json (toleran — file
    hilang/rusak/struktur salah → kosong; UI tak boleh crash gara-gara
    config rusak)."""
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError, ValueError):
        return {}
    km = data.get("KategoriManual", {}) if isinstance(data, dict) else {}
    if not isinstance(km, dict):
        return {}
    return {str(k): str(v) for k, v in km.items()
            if isinstance(k, str) and isinstance(v, str)}


def manual_save(config_path, updates: dict, removes=()) -> tuple[bool, str]:
    """Tulis mapping manual ke config.json (read-modify-write ATOMIK —
    .bak cadangan + tmp + os.replace; key lain tak tersentuh).
    updates = {nama: kategori}; removes = nama yang dihapus (barang
    kembali ke kategori otomatis).

    Return (ok, pesan_error) — pesan_error kosong saat sukses; pemanggil
    UI (Tk/Qt) menampilkan dialog sesuai platform (parity
    _kategori_manual_save Tk)."""
    cp = Path(config_path)
    try:
        with open(cp, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        data = {}
    except json.JSONDecodeError as e:
        return False, (f"config.json tidak bisa dibaca (JSON invalid):\n"
                       f"{e}")
    if not isinstance(data, dict):
        return False, "config.json rusak (akar harus objek JSON {…})."
    km = data.get("KategoriManual", {})
    if not isinstance(km, dict):
        km = {}
    for k, v in updates.items():
        km[str(k)] = str(v).strip()
    for k in removes:
        km.pop(str(k), None)
    km = {k: v for k, v in km.items() if str(v).strip()}
    if km:
        data["KategoriManual"] = km
    else:
        data.pop("KategoriManual", None)
    backup_path = cp.with_suffix(".json.bak")
    if cp.exists():
        try:
            shutil.copy2(cp, backup_path)
        except OSError:
            pass          # backup gagal → WARNING saja (paritas Tk)
    tmp_path = cp.with_suffix(".json.tmp")
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp_path, cp)
    except Exception as e:
        with contextlib.suppress(Exception):
            tmp_path.unlink(missing_ok=True)
        return False, f"Tidak bisa menulis config.json:\n{e}"
    return True, ""


# ============================================================
# Persistence — kategori_seen.json (baseline penanda BARU)
# ============================================================
def seen_path(config_path) -> Path:
    return Path(config_path).parent / _KAT_SEEN_FILE


def seen_load(config_path):
    """→ None bila file BELUM ADA (run pertama — tanpa penanda BARU,
    baseline ditulis refresh) · set nama ter-normalisasi bila terbaca ·
    set() bila rusak (semua dianggap BARU sekali — self-healing)."""
    try:
        with open(seen_path(config_path), "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return None
    except (OSError, json.JSONDecodeError, ValueError):
        return set()
    names = data.get("seen", []) if isinstance(data, dict) else None
    if not isinstance(names, list):
        return set()
    return {str(n) for n in names if str(n).strip()}


def seen_save(config_path, seen: set) -> bool:
    """Tulis seen-set ATOMIK (tmp + os.replace — tanpa .bak: file ini
    re-derivable penuh dari satu run). Kegagalan → WARNING saja (penanda
    BARU bukan fitur kritis)."""
    p = seen_path(config_path)
    tmp = p.with_suffix(".json.tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"seen": sorted(seen)}, f, indent=0,
                      ensure_ascii=False)
        os.replace(tmp, p)
        return True
    except OSError:
        with contextlib.suppress(OSError):
            tmp.unlink(missing_ok=True)
        return False


# ============================================================
# Match kategori 42.17 (versi-toleran)
# ============================================================
def kat_norm(s) -> str:
    """Kunci nama barang kanonik (UPPER + rapat-spasi — paritas
    append1.py / fn_4217 / fn_audit sejak v3.11.35)."""
    return norm_nama_barang_key(s)


def whitelist_match(kat4217: str, whitelist: list) -> bool:
    """Kategori 42.17 lolos whitelist pipeline? (versi-toleran): (a)
    prefix persis ATAU (b) prefix FAMILY (token versi ujung dibuang kedua
    sisi) — whitelist config tidak 'kedaluwarsa' saat Accurate menaikkan
    versi kategori ('V.2' vs 'V.3 BARU' vs tanpa versi)."""
    if not kat4217 or not whitelist:
        return False
    k = re.sub(r"\s+", "", str(kat4217).upper())
    for w in whitelist:
        wn = re.sub(r"\s+", "", str(w).upper())
        if k.startswith(wn):
            return True
        kf = KAT_VERSI_UJUNG.sub("", k)
        wf = KAT_VERSI_UJUNG.sub("", wn)
        if kf.startswith(wf):
            return True
    return False


def exclude_match(kat4217: str) -> bool:
    """Kategori 42.17 masuk daftar BUANG (non-stok)? Match versi-toleran
    identik whitelist_match (prefix persis ATAU family — kategori
    '20.ASSET.ASSET- TIDAK BOLEH V.2' tetap kena entri tanpa versi)."""
    k = re.sub(r"\s+", "", str(kat4217).upper())
    if not k:
        return False
    for x in KAT_4217_EXCLUDE:
        xn = re.sub(r"\s+", "", str(x).upper())
        if k.startswith(xn):
            return True
        kf = KAT_VERSI_UJUNG.sub("", k)
        xf = KAT_VERSI_UJUNG.sub("", xn)
        if kf.startswith(xf):
            return True
    return False


def whitelist(config_path) -> list:
    """Daftar whitelist 42.17 dari config.json (key 'KategoriBarang4217';
    type salah / key absen → default pipeline DEFAULT_KATEGORI_WHITELIST).
    Cache per (path, mtime) — paritas cls._KAT_WL_CACHE Tk + sadar-path
    (modul kini dipakai Tk DAN Qt yang bisa berbeda lokasi config)."""
    global _KAT_WL_CACHE
    try:
        p = Path(config_path)
        mtime = p.stat().st_mtime if p.exists() else -1.0
        cache_key = (str(p), mtime)
        if (_KAT_WL_CACHE is not None
                and _KAT_WL_CACHE[0] == cache_key):
            return _KAT_WL_CACHE[1]
        wl = None
        if p.exists():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                raw = data.get("KategoriBarang4217")
                if isinstance(raw, list) and raw:
                    wl = [str(x) for x in raw]
            except (OSError, ValueError):
                wl = None       # JSON rusak / baca gagal → default
        if wl is None:
            wl = list(DEFAULT_KATEGORI_WHITELIST)
        _KAT_WL_CACHE = (cache_key, wl)
        return wl
    except (OSError, ValueError):
        # v3.23.5 — AUDIT FIX 1-g#7 (deep audit): error baca (izin /
        # race dgn replace atomik) dulu mengembalikan [] → whitelist
        # filter TAMPILKAN NOTHING senyap; default dipakai (error ≠
        # "user mengosongkan whitelist" — file hilang saja memakai
        # default di cabang atas).
        return list(DEFAULT_KATEGORI_WHITELIST)


# ============================================================
# Baris daftar barang bersaldo 42.17
# ============================================================
def rows_4217(kategori_4217_df, append1_df, manual: dict, seen,
              rekap_barangs) -> tuple[list, int]:
    """Baris daftar barang bersaldo 42.17 (folder '6. 42.17').

    Per barang (agregat lintas resto): saldo = Σ Value (hanya barang
    ber-≥1 resto Value ≠ 0), kategori 42.17 = 'Kategori Barang' file
    (first non-blank), kategori app EFEKTIF = mapping manual (prioritas
    tertinggi — LANGKAH 5d) atau kategori data run, baru = nama belum
    pernah tampil (seen), inweekly = nama ADA di folder deviasi weekly.

    Sort prioritas: (1) BELUM di deviasi weekly → (2) tanpa kategori app
    → (3) BARU → (4) nama alfabetis.

    Return (rows, n_buang) — n_buang = jumlah barang non-stok yang
    dibuang di awal (supplies/cost/asset — transparan kenapa daftar
    lebih pendek)."""
    df = kategori_4217_df
    if df is None or getattr(df, "empty", True) \
            or not {"Nama Barang", "Value"} <= set(
                getattr(df, "columns", [])):
        return [], 0
    d = df.copy()
    d["Nama Barang"] = d["Nama Barang"].astype(str).str.strip()
    d["Value"] = pd.to_numeric(d["Value"], errors="coerce").fillna(0.0)

    # kategori 42.17 per barang (first non-blank — kolom 'KATEGORI'
    # hasil keep_kategori pipeline)
    kat4217_map: dict = {}
    if "KATEGORI" in d.columns:
        _k = d["KATEGORI"].astype(str).str.strip()
        _ok = (_k.ne("") & ~_k.str.lower().isin(("nan", "none"))
               & ~_k.isin(KAT_BLANK_TOKENS))
        _kk = d.assign(_kv=_k)[_ok]
        if not _kk.empty:
            _kk = _kk.drop_duplicates(subset=["Nama Barang"],
                                      keep="first")
            kat4217_map = dict(zip(_kk["Nama Barang"], _kk["_kv"]))

    # kategori app dari data run (first non-blank per nama — key
    # ter-normalisasi kanonik rapat-spasi; FIX v3.11.58)
    app_map: dict = {}
    dfa = append1_df
    if dfa is not None and not getattr(dfa, "empty", True) \
            and {"Nama Barang", "KATEGORI"} <= set(
                getattr(dfa, "columns", [])):
        _a = pd.DataFrame({
            "n": norm_nama_barang_key_series(dfa["Nama Barang"]),
            "k": dfa["KATEGORI"].astype(str).str.strip(),
        })
        _ok = (_a["k"].ne("") & ~_a["k"].str.lower().isin(("nan",
                                                           "none"))
               & ~_a["k"].isin(KAT_BLANK_TOKENS))
        _aa = _a[_ok].drop_duplicates(subset=["n"], keep="first")
        app_map = dict(zip(_aa["n"], _aa["k"]))

    # mapping manual — prioritas TERTINGGI (LANGKAH 5d)
    km_norm = {kat_norm(k): v for k, v in (manual or {}).items()}

    _grp = d.groupby("Nama Barang")["Value"]
    _saldo = _grp.sum()
    _has = _grp.agg(lambda s: bool((s != 0).any()))
    _rekap = rekap_barangs or set()
    rows = []
    n_buang = 0
    for nama in sorted(_saldo.index):
        if not bool(_has.loc[nama]):
            continue   # hanya yang ada saldo (user)
        _k42 = kat4217_map.get(nama, "")
        if _k42 and exclude_match(_k42):
            n_buang += 1
            continue    # non-stok dibuang di awal (v3.11.29)
        efektif = km_norm.get(kat_norm(nama)) \
            or app_map.get(kat_norm(nama)) or ""
        rows.append({
            "barang": str(nama),
            "kat4217": _k42,
            "katapp": efektif,
            "saldo": float(_saldo.loc[nama]),
            "baru": bool(seen is not None
                         and kat_norm(nama) not in seen),
            "blank": not efektif,
            "inweekly": kat_norm(nama) in _rekap,
        })
    rows.sort(key=lambda r: (r["inweekly"], not r["blank"],
                             not r["baru"], r["barang"]))
    return rows, n_buang


def fmt_saldo(v: float) -> str:
    """Saldo 42.17 gaya Indonesia (ribuan '.'; desimal ','; 0 → '-')."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return str(v)
    if v == 0:
        return "-"
    if v == int(v):
        return fmt_int_id(int(v))
    return (f"{v:,.1f}".replace(",", "\u00a0").replace(".", ",")
            .replace("\u00a0", "."))


def kategori_values(append1_df, manual: dict) -> list:
    """Daftar nilai kategori utk combobox dialog: nilai unik non-blank
    dari data run + nilai mapping manual (sorted) — user boleh mengetik
    nilai baru. NILAI REKAP KANONIK DI DEPAN ('COM DEVIASI - RESTO' &
    'Biaya Packaging - RESTO' — v3.11.45) supaya mapping langsung cocok
    seleksi default gabungan 'Deviasi' semua tab."""
    vals = set()
    df = append1_df
    if df is not None and not getattr(df, "empty", True) \
            and "KATEGORI" in getattr(df, "columns", []):
        s = df["KATEGORI"].astype(str).str.strip()
        s = s[~s.isin(KAT_BLANK_TOKENS)]
        s = s[~s.str.lower().isin(("nan", "none"))]
        vals.update(v for v in s.unique() if v)
    vals.update(str(v).strip() for v in (manual or {}).values()
                if str(v).strip())
    _head = [v for v in KATEGORI_REKAP_VALUES if v in vals]
    return _head + sorted(vals - set(KATEGORI_REKAP_VALUES))


# ============================================================
# Instant-apply / instant-revert (v3.11.44 / v3.11.58)
# ============================================================
def apply_live(df, manual: dict, pra: dict | None) -> int:
    """Terapkan KategoriManual (config) ke append1_df IN-PLACE (mirror
    apply_kategori_manual append1 LANGKAH 5d — prioritas tertinggi,
    kunci kanonik norm_nama_barang_key). Return jumlah baris ter-update.

    pra = dict snapshot nilai PRA-manual per nama-norm (first-seen per
    sesi — diisi di sini; dipakai revert_live)."""
    if (df is None or getattr(df, "empty", True)
            or "KATEGORI" not in getattr(df, "columns", [])
            or "Nama Barang" not in getattr(df, "columns", [])):
        return 0
    km = {}
    for k, v in (manual or {}).items():
        kk = norm_nama_barang_key(k)
        vv = str(v).strip()
        if (kk and vv and vv.lower() not in ("nan", "none")
                and vv not in ("-", "\u2014")):
            km[kk] = vv
    if not km:
        return 0
    keys = norm_nama_barang_key_series(df["Nama Barang"])
    val = keys.map(km)
    has = val.notna()
    n = int(has.sum())
    if n:
        if pra is not None:
            _pre_kat = df.loc[has, "KATEGORI"]
            for _nk, _pv in zip(keys[has].tolist(),
                                _pre_kat.tolist()):
                _pv_s = str(_pv).strip() if _pv is not None else ""
                if _pv_s and _pv_s.lower() not in ("nan", "none"):
                    pra.setdefault(_nk, _pv_s)
        df.loc[has, "KATEGORI"] = val[has]   # in-place — shared views
    return n


def revert_live(df, names, pra: dict | None) -> int:
    """Pulihkan KATEGORI pra-manual utk `names` (iterable nama barang
    mentah) di append1_df in-place (instant-revert HAPUS — v3.11.58).
    Return jumlah baris ter-update. pra kosong/tak-ada nama → 0 (nilai
    tetap sampai run berikutnya — perilaku lama, pesan UI jujur)."""
    _pra = pra or {}
    if (df is None or getattr(df, "empty", True) or not _pra
            or "KATEGORI" not in getattr(df, "columns", [])
            or "Nama Barang" not in getattr(df, "columns", [])):
        return 0
    hapus = {}
    for nm in names:
        nk = norm_nama_barang_key(nm)
        if nk in _pra:
            hapus[nk] = _pra.pop(nk)
    if not hapus:
        return 0
    keys = norm_nama_barang_key_series(df["Nama Barang"])
    val = keys.map(hapus)
    has = val.notna()
    n = int(has.sum())
    if n:
        df.loc[has, "KATEGORI"] = val[has]   # in-place — shared views
    return n
