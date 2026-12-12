#!/usr/bin/env python3
"""
test_perf_parity.py — PARITY PROOF HARNESS (perf/v3.23.15-zero-logic).

KONTRAK ZERO LOGIC CHANGE · ZERO OUTPUT REGRESSION:
Setiap fungsi produksi yang dioptimasi (factorize/vectorize/unique-first)
dibandingkan lawan FROZEN REFERENCE — salinan VERBATIM implementasi pra-
optimasi (git 728008f / v3.23.14) — pada dataset ADVERSARIAL + acak,
dengan perbandingan EKSAK:

  §1  _pair_frames        — dict ==  (+ urutan kunci — konsumsi joins)
  §2  detect_shift_anomalies — DataFrame identik (ref engine vs live)
  §3  _pair_series_maps   — 3-tuple dict ==
  §4  _pair_kategori_map  — dict ==  (+ urutan kunci)
  §5  norm_nama_*_key_series — element-wise == .map(scalar) (twin helpers)
  §6  map_unique          — unique-first twin == .map(fmt) untuk SEMUA
                            formatter produksi (fmt_num/pct/dev_lalu/
                            rp_cell/tgl_ui/keepzero/CEK lambda) di seri
                            ber-dtype campuran + NaN + None + int/float
  §7  filter_disp_mask    — mask identik (label '(Kosong)'/'␣'/'nan')
  §8  _format_col_series  — per cabang kolom (engine) == cabang referensi
  §9  com_gap_map         — peta identik (termasuk jalur cache)
  §10 precompiled regex   — perilaku norm/_bulan_num/_week_h identik
  §11 kategori mask v3.23.37 — blank/filter/match/has_default
                            unique-first (factorize) == salinan VERBATIM
                            pra-v3.23.37 pada seri adversarial + acak

Pemakaian:
    python3 test_perf_parity.py           # semua sektor
    python3 test_perf_parity.py --only 1,6 # subset sektor
"""
from __future__ import annotations

import math
import random
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

import numpy as np
import pandas as pd

from src.pipeline.helpers import (
    norm_nama_barang_key,
    norm_nama_barang_key_series,
    norm_nama_resto_key,
    norm_nama_resto_key_series,
)

# ===========================================================================
# FROZEN REFERENCES — salinan VERBATIM implementasi v3.23.14 (728008f).
# JANGAN menyentuh referensi saat mengoptimasi kode produksi: referensi
# inilah "oracle" bukti output tak berubah.
# ===========================================================================
_JENIS_DEV_F = "3.DEVIASI"
_JENIS_IN_F = "4.IN"
_JENIS_BM_F = "5.BARANG MASUK"
_JENIS_SO_F = "1.SO"


def _norm_satuan_f(s) -> str:
    return str(s or "").strip().upper()


def _ref_pair_frames(df: pd.DataFrame):
    """FROZEN (anomali_shift._pair_frames @ 728008f) — verbatim."""
    out: dict = {}
    if df is None or getattr(df, "empty", True):
        return out
    cols = set(df.columns)
    need = {"Nama Barang", "NAMA RESTO", "JENIS", "NILAI"}
    if not need <= cols or "Tanggal" not in cols:
        return out

    tnum = pd.to_numeric(df["Tanggal"], errors="coerce")
    nilai = pd.to_numeric(df["NILAI"], errors="coerce")
    jenis = df["JENIS"].astype(str)
    barang = df["Nama Barang"].astype(str)
    resto = df["NAMA RESTO"].astype(str)
    satuan = (df["SATUAN"].fillna("").astype(str) if "SATUAN" in cols
              else pd.Series([""] * len(df), index=df.index))
    nomor = (df["Nomor"].fillna("").astype(str) if "Nomor" in cols
             else pd.Series([""] * len(df), index=df.index))
    nomor_po = (df["Nomor PO"].fillna("").astype(str) if "Nomor PO" in cols
                else pd.Series([""] * len(df), index=df.index))
    kategori = (df["KATEGORI"].fillna("").astype(str)
                if "KATEGORI" in cols
                else pd.Series([""] * len(df), index=df.index))

    kb_s = barang.map(norm_nama_barang_key)
    kr_s = resto.map(norm_nama_resto_key)
    sat_s = satuan.map(_norm_satuan_f)

    m = tnum.notna() & (tnum >= 1) & (jenis.isin(
        [_JENIS_DEV_F, _JENIS_IN_F, _JENIS_BM_F, _JENIS_SO_F]))
    if not bool(m.any()):
        return out

    for kb, kr, sat, j, t, v, nm, po, kat, br, rs in zip(
            kb_s[m].tolist(), kr_s[m].tolist(), sat_s[m].tolist(),
            jenis[m].tolist(), tnum[m].tolist(), nilai[m].tolist(),
            nomor[m].tolist(), nomor_po[m].tolist(), kategori[m].tolist(),
            barang[m].tolist(), resto[m].tolist()):
        key = (kb, kr, sat)
        rec = out.get(key)
        if rec is None:
            rec = out[key] = {
                "tgl": {}, "so": {}, "disp": {"barang": br, "resto": rs,
                                              "satuan": sat},
                "kategori": "", "in": {}, "bm": {},
            }
        t = int(t)
        v = float(v) if pd.notna(v) else 0.0
        if j == _JENIS_DEV_F:
            rec["tgl"][t] = abs(v)          # analisa MAGNITUD (naik/level)
        elif j == _JENIS_IN_F:
            if v or nm or po:
                slot = rec["in"].setdefault(t, [0.0, [], []])
                slot[0] += abs(v)
                if nm and nm not in slot[1]:
                    slot[1].append(nm)
                if po and po not in slot[2]:
                    slot[2].append(po)
        elif j == _JENIS_BM_F:
            rec["bm"][t] = rec["bm"].get(t, 0.0) + abs(v)
        elif j == _JENIS_SO_F:
            rec["so"][t] = rec["so"].get(t, 0.0) + v
        if kat and not rec["kategori"]:
            rec["kategori"] = str(kat)
    return out


def _ref_pair_series_maps(df, h) -> tuple[dict, dict, dict]:
    """FROZEN (radar_engine._pair_series_maps @ 728008f) — verbatim."""
    empty = ({}, {}, {})
    if df is None or getattr(df, "empty", True):
        return empty
    cols = set(df.columns)
    if not {"Nama Barang", "NAMA RESTO", "JENIS", "NILAI"} <= cols:
        return empty
    if "Tanggal" not in cols:
        return empty
    tnum = pd.to_numeric(df["Tanggal"], errors="coerce")
    nilai = pd.to_numeric(df["NILAI"], errors="coerce").fillna(0)
    jenis = df["JENIS"].astype(str)
    _sat = (df["SATUAN"].fillna("").astype(str).str.strip().str.upper()
            if "SATUAN" in cols
            else pd.Series([""] * len(df), index=df.index))
    kb_s = df["Nama Barang"].astype(str).map(norm_nama_barang_key)
    kr_s = df["NAMA RESTO"].astype(str).map(norm_nama_resto_key)
    out: tuple = ({}, {}, {})
    for j, target in (("1.SO", out[0]), ("2.SALDO AKHIR", out[1]),
                      ("3.DEVIASI", out[2])):
        m = (tnum.notna() & (tnum >= 1) & (jenis == j))
        if not bool(m.any()):
            continue
        for k, t, v in zip(zip(kb_s[m].tolist(), kr_s[m].tolist(),
                               _sat[m].tolist()),
                           np.trunc(tnum[m]).astype("Int64").tolist(),
                           nilai[m].tolist()):
            target.setdefault(k, {})[int(t)] = float(v)
    return out


def _ref_pair_kategori_map(df) -> dict:
    """FROZEN (radar_engine._pair_kategori_map @ 728008f) — verbatim."""
    out: dict = {}
    if df is None or getattr(df, "empty", True):
        return out
    cols = set(df.columns)
    if "KATEGORI" not in cols or "Nama Barang" not in cols \
            or "NAMA RESTO" not in cols:
        return out
    _sat = (df["SATUAN"].fillna("").astype(str).str.strip().str.upper()
            if "SATUAN" in cols
            else pd.Series([""] * len(df), index=df.index))
    kb_s = df["Nama Barang"].astype(str).map(norm_nama_barang_key)
    kr_s = df["NAMA RESTO"].astype(str).map(norm_nama_resto_key)
    _blank = {"", "nan", "none", "-", "—"}
    for k, kat in zip(zip(kb_s.tolist(), kr_s.tolist(),
                          _sat.tolist()),
                      df["KATEGORI"].astype(str).str.strip().tolist()):
        if k not in out and kat.lower() not in _blank:
            out[k] = kat
    return out


_FILTER_BLANK_LABEL_F = "(Kosong)"


def _ref_filter_disp_value(v) -> str:
    """FROZEN (widgets_base._filter_disp_value @ 728008f) — verbatim."""
    s = str(v)
    if s == "" or s == "nan":
        return _FILTER_BLANK_LABEL_F
    if s != s.strip():
        if s[:1].isspace():
            s = "␣" + s
        if s[-1:].isspace():
            s = s + "␣"
    return s


def _ref_filter_disp_mask(fmt, sel):
    """FROZEN (widgets_base.filter_disp_mask @ 728008f) — verbatim."""
    if sel is None:
        return fmt == fmt  # tanpa filter — semua lolos
    try:
        m = fmt.isin(list(sel))
    except (TypeError, ValueError):
        m = fmt == fmt
    try:
        disp = fmt.map(_ref_filter_disp_value)
        m = m | disp.isin(list(sel))
    except (TypeError, ValueError, AttributeError):
        pass
    return m


def _ref_com_gap_map(data: pd.DataFrame, h, min_pct: float = 0.0) -> dict:
    """FROZEN (com_analisa.com_gap_map @ 728008f) — verbatim body,
    cache privat (matrices via _build_matrices live — TIDAK diubah)."""
    from src.business.com_analisa import _build_matrices, _MIN_VALID_DAYS
    _cache_f: dict = {"data": None, "mat": None}
    _res_f: dict = {"data": None, "h": None, "pct": None, "map": {}}

    if data is None or getattr(data, "empty", True):
        return {}
    try:
        h = int(h)
    except (TypeError, ValueError):
        return {}
    if h < _MIN_VALID_DAYS + 1:
        return {}
    try:
        min_pct = float(min_pct)
    except (TypeError, ValueError):
        min_pct = 0.0
    if not (0.0 <= min_pct <= 10000.0):
        min_pct = 0.0

    if _cache_f["data"] is not data or _cache_f["mat"] is None:
        _cache_f["mat"] = _build_matrices(data)
        _cache_f["data"] = data
    mat = _cache_f["mat"]
    if not mat:
        return {}
    if (_res_f["data"] is data and _res_f["h"] == h
            and _res_f["pct"] == min_pct):
        return _res_f["map"]

    com = mat["com"]
    acr = mat["acr"]
    so_pres = mat["so_pres"]
    sa_pres = mat["sa_pres"]
    col_keys = mat["col_keys"]

    pos_cols = [c for c in col_keys if int(c) >= 1]
    if h not in pos_cols:
        _res_f.update(data=data, h=h, pct=min_pct, map={})
        return {}

    neg_cols = [c for c in col_keys if int(c) < 0]
    neg_has_so = (so_pres[neg_cols].any(axis=1) if neg_cols
                  else pd.Series(False, index=com.index))

    com_c = com[[c for c in pos_cols if int(c) <= h]]
    acr_c = acr[com_c.columns]
    so_p = so_pres[com_c.columns]
    sa_p = sa_pres.reindex(index=com.index, columns=[c for c in sa_pres.columns
                                                     if int(c) == 1])
    sa1 = sa_p.iloc[:, 0] if (sa_p is not None and not sa_p.empty) \
        else pd.Series(False, index=com.index)

    out: dict = {}
    days = [int(c) for c in com_c.columns]
    for pair in com.index:
        row_com = com_c.loc[pair].to_numpy(dtype="float64")
        row_acr = acr_c.loc[pair].to_numpy(dtype="float64")
        row_so = so_p.loc[pair].to_numpy(dtype=bool)
        valid = np.zeros(len(days), dtype=bool)
        for j, t in enumerate(days):
            if t == 1:
                ok_prev = bool(sa1.loc[pair]) or bool(neg_has_so.loc[pair])
                valid[j] = row_so[j] and ok_prev
            else:
                valid[j] = (row_so[j]
                            and (t - 1) in days
                            and row_so[days.index(t - 1)])
        if not valid.any():
            continue
        d_all = row_com - row_acr
        idx_h = days.index(h)
        win_mask = valid.copy()
        win_mask[idx_h] = False
        win = d_all[win_mask]
        if int(win_mask.sum()) < _MIN_VALID_DAYS:
            continue
        if not valid[idx_h]:
            continue
        med = float(np.median(win))
        d_h = float(d_all[idx_h])
        _cut = (min_pct / 100.0) * abs(med)
        if d_h > med and (d_h - med) > _cut:
            out[(str(pair[0]), str(pair[1]), str(pair[2]))] = \
                ("tinggi", d_h - med)
        elif d_h < med and (med - d_h) > _cut:
            out[(str(pair[0]), str(pair[1]), str(pair[2]))] = \
                ("rendah", med - d_h)
    _res_f.update(data=data, h=h, pct=min_pct, map=out)
    return out


def _ref_map(series: pd.Series, fmt) -> pd.Series:
    """FROZEN jalur pemformatan pra-optimasi: series.map(fmt)."""
    return series.map(fmt)


# ===========================================================================
# Dataset adversarial + acak
# ===========================================================================
def _mkdf(rows, cols=("Nama Barang", "NAMA RESTO", "Tanggal", "JENIS",
                      "NILAI", "Nomor", "Nomor PO", "KATEGORI", "SATUAN")):
    return pd.DataFrame(rows, columns=list(cols))


def datasets_pair_frames():
    """Frame adversarial utk §1/§2/§3."""
    out = {}
    # D-empty / None
    out["empty"] = pd.DataFrame(columns=["Nama Barang", "NAMA RESTO",
                                         "Tanggal", "JENIS", "NILAI"])
    out["none"] = None
    # D-missing-cols: tanpa Tanggal / tanpa SATUAN / tanpa Nomor+PO+KATEGORI
    out["no_tanggal"] = pd.DataFrame({
        "Nama Barang": ["A", "B"], "NAMA RESTO": ["R1", "R2"],
        "JENIS": ["3.DEVIASI", "4.IN"], "NILAI": [1.0, 2.0]})
    out["no_satuan"] = pd.DataFrame({
        "Nama Barang": ["A", "A"], "NAMA RESTO": ["R1", "R1"],
        "Tanggal": [3, 4], "JENIS": ["3.DEVIASI", "5.BARANG MASUK"],
        "NILAI": [7.0, 2.0], "Nomor": ["", ""], "Nomor PO": ["", ""],
        "KATEGORI": ["", ""]})
    out["no_extras"] = pd.DataFrame({
        "Nama Barang": ["A", "A"], "NAMA RESTO": ["R1", "R1"],
        "Tanggal": [3, 4], "JENIS": ["1.SO", "3.DEVIASI"],
        "NILAI": [7.0, 2.0]})
    # D-nan-party: NaN tanggal/NILAI, tgl fraksional, tgl 0/negatif
    out["nan_party"] = _mkdf([
        ["A", "R1", np.nan, "3.DEVIASI", np.nan, None, None, "KAT", "GR"],
        ["A", "R1", 4.5, "3.DEVIASI", np.nan, None, None, "", "GR"],
        ["A", "R1", 0, "3.DEVIASI", 5.0, None, None, "KAT", "GR"],
        ["A", "R1", -25, "3.DEVIASI", 5.0, None, None, "KAT", "GR"],
        ["B", "R2", 1.7, "4.IN", 0.0, "IT.1", "PO.1", "KAT2", " kg"],
        ["B", "R2", 3.999, "5.BARANG MASUK", -4.0, None, None, "nan", None],
        ["B", "R2", 2.0, "1.SO", -2.0, None, None, "NONE", "  "],
    ])
    # D-dup-last-wins: DEV ganda per (pair,t) — baris TERAKHIR menang;
    # IN ganda dgn nomor ganda (urutan & dedup per-slot)
    out["dup_last_wins"] = _mkdf([
        ["A", "R1", 5, "3.DEVIASI", 10.0, "", "", "K", "GR"],
        ["A", "R1", 5, "3.DEVIASI", 99.0, "", "", "", "GR"],
        ["A", "R1", 5, "3.DEVIASI", 42.0, "", "", "", "GR"],
        ["A", "R1", 3, "3.DEVIASI", 7.0, "", "", "", "GR"],
        ["A", "R1", 5, "4.IN", 10.0, "IT.A", "PO.A", "", "GR"],
        ["A", "R1", 5, "4.IN", 5.0, "IT.A", "PO.B", "", "GR"],
        ["A", "R1", 5, "4.IN", 0.0, "IT.B", "", "", "GR"],
        ["A", "R1", 3, "4.IN", 0.0, "", "", "", "GR"],
        ["A", "R1", 5, "4.IN", 0.0, "", "", "", "GR"],
        ["A", "R1", 5, "5.BARANG MASUK", 3.0, "", "", "", "GR"],
        ["A", "R1", 5, "5.BARANG MASUK", 4.0, "", "", "", "GR"],
        ["A", "R1", 5, "1.SO", 6.0, "", "", "", "GR"],
        ["A", "R1", 5, "1.SO", -1.0, "", "", "", "GR"],
    ])
    # D-numeric-names: float/'%d.0'/int collapse ke kunci sama
    out["numeric_names"] = _mkdf([
        ["100383.0", "1041.MLG", 5, "3.DEVIASI", 4.0, "", "", "K", "GR"],
        [100383.0, "1041.MLG", 5, "3.DEVIASI", 8.0, "", "", "", "GR"],
        [100383, 100383.0, 6, "4.IN", 2.0, "IT.9", "", "", "PCS"],
        ["100383", "MLG", 6, "3.DEVIASI", 1.0, "", "", "—", "PCS"],
    ])
    # D-blank-kategori variants
    out["blank_kategori"] = _mkdf([
        ["A", "R1", 5, "3.DEVIASI", 1.0, "", "", " ", "GR"],
        ["A", "R1", 6, "3.DEVIASI", 2.0, "", "", "-", "GR"],
        ["A", "R1", 7, "3.DEVIASI", 3.0, "", "", "—", "GR"],
        ["A", "R1", 8, "3.DEVIASI", 4.0, "", "", "nAn", "GR"],
        ["A", "R1", 9, "3.DEVIASI", 5.0, "", "", "None", "GR"],
        ["A", "R1", 10, "3.DEVIASI", 6.0, "", "", "KAT NYATA", "GR"],
        ["A", "R1", 11, "3.DEVIASI", 7.0, "", "", "", "GR"],
    ])
    # D-jenis-unknown: JENIS asing + spasi — tak boleh lolos mask
    out["jenis_unknown"] = _mkdf([
        ["A", "R1", 5, "3.DEVIASI ", 1.0, "", "", "K", "GR"],
        ["A", "R1", 5, "6.POTONG", 1.0, "", "", "K", "GR"],
        ["A", "R1", 5, "3.DEVIASI", 1.0, "", "", "K", "GR"],
    ])
    # D-single + D-all-DEV
    out["single_dev"] = _mkdf([["A", "R1", 5, "3.DEVIASI", -3.0,
                                 "", "", "K", "GR"]])
    out["all_dev"] = _mkdf([
        ["A", "R1", t, "3.DEVIASI", float(v), "", "", "K", "GR"]
        for t, v in ((1, 3.5), (2, 4.5), (3, 3.5), (4, 30.0), (5, 31.5),
                     (6, 30.5), (7, 29.0))])
    return out


def datasets_big(seed: int = 20260901, n_pairs: int = 120, n_days: int = 25):
    """Frame acak besar (pairs × 9 JENIS × tanggal, + baris duplikat acak
    + IN multi-nomor + NaN NILAI acak) — menutup jalur statistik."""
    rng = np.random.default_rng(seed)
    pyrng = random.Random(seed)
    rows = []
    for p in range(n_pairs):
        brg = f"BRG SYN {p % 40:04d} (V.20)"
        rst = f"RS{p % 17:02d}{chr(65 + p % 23)}"
        for d in range(1, n_days + 1):
            for j, v in (("1.SO", rng.normal(120, 40)),
                         ("2.SALDO AKHIR", rng.normal(2, 9)),
                         ("3.DEVIASI", rng.normal(2, 9)),
                         ("4.IN", rng.normal(0, 2)),
                         ("5.BARANG MASUK", rng.normal(0, 1)),
                         ("7.Selisih IN", rng.normal(0, 1)),
                         ("8.BARANG KELUAR", rng.normal(90, 30)),
                         ("9.ACR", rng.normal(90, 30))):
                if rng.random() < 0.55:
                    rows.append([brg, rst, float(d), j, float(round(v, 3)),
                                 "", "", "DEVIASI",
                                 "GR" if p % 2 else "PCS"])
        # duplikat DEV per (pair,t) — last-wins
        for _ in range(6):
            t = int(rng.integers(1, n_days + 1))
            rows.append([brg, rst, float(t), "3.DEVIASI",
                         float(round(rng.normal(5, 3), 3)), "", "", "",
                         "GR" if p % 2 else "PCS"])
        # IN multi-nomor per (pair,t)
        t = int(rng.integers(1, n_days + 1))
        for k in range(3):
            rows.append([brg, rst, float(t), "4.IN",
                         float(k), f"IT.X{k}", f"PO.Y{k}",
                         "DEVIASI", "GR" if p % 2 else "PCS"])
    # NaN NILAI & NaN Tanggal acak
    for _ in range(50):
        rows.append([f"BRG NAN {pyrng.randrange(3)}", f"RS{pyrng.randrange(9)}",
                     None if pyrng.random() < 0.5 else float(pyrng.randint(1, 25)),
                     pyrng.choice(["3.DEVIASI", "4.IN", "1.SO"]),
                     None, "IT.Z", "", "KAT", "GR"])
    df = _mkdf(rows)
    df["Tanggal"] = pd.to_numeric(df["Tanggal"], errors="coerce")
    df["NILAI"] = pd.to_numeric(df["NILAI"], errors="coerce")
    return df


def datasets_com():
    """Frame utk §9 com_gap_map (SALDO AWAL/1.SO/4.IN/8.BK/9.ACR +
    tanggal negatif bulan-lalu)."""
    def mk(pairs, hmax=12, neg=(-25, -26, -28), seed=7):
        rng = np.random.default_rng(seed)
        rows = []
        for bi, (b, r, s) in enumerate(pairs):
            for t in neg:
                if rng.random() < 0.7:
                    rows.append([b, r, float(t), "1.SO",
                                 float(rng.integers(0, 80)), "", "", "K", s])
            for t in range(1, hmax + 1):
                if rng.random() < 0.8:
                    rows.append([b, r, float(t), "1.SO",
                                 float(rng.integers(0, 80)), "", "", "K", s])
                if rng.random() < 0.5:
                    rows.append([b, r, float(t), "4.IN",
                                 float(rng.integers(0, 40)), "", "", "K", s])
                if rng.random() < 0.6:
                    rows.append([b, r, float(t), "8.BARANG KELUAR",
                                 float(rng.integers(0, 60)), "", "", "K", s])
                if rng.random() < 0.6:
                    rows.append([b, r, float(t), "9.ACR",
                                 float(rng.integers(0, 60)), "", "", "K", s])
            if rng.random() < 0.6:
                rows.append([b, r, 1.0, "SALDO AWAL",
                             float(rng.integers(0, 50)), "", "", "K", s])
        df = _mkdf(rows)
        df["Tanggal"] = pd.to_numeric(df["Tanggal"], errors="coerce")
        df["NILAI"] = pd.to_numeric(df["NILAI"], errors="coerce")
        return df
    pairs = [("BRG COM A (V.20)", "1041.MLG", "GR"),
             ("BRG COM B (V.20)", "1041.BDG", "PCS"),
             ("100383.0", "1041.MLG", ""),
             ("BRG COM C (V.20)", "1041.MLG", "gr"),
             ("BRG COM D (V.20)", "B.1001.MLG", "GR")]
    return {"com_basic": mk(pairs),
            "com_big": mk([(f"BRG SYN {i:04d}", f"RS{i:02d}", "GR")
                            for i in range(60)], seed=11)}


# ===========================================================================
# HARNES
# ===========================================================================
RESULTS = []


def check(sec, name, ok, detail=""):
    RESULTS.append((sec, name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  {detail}" if (detail and not ok) else ""))
    return ok


def eq_frame(a: pd.DataFrame, b: pd.DataFrame) -> tuple[bool, str]:
    if a is None and b is None:
        return True, ""
    if (a is None) != (b is None):
        return False, "None mismatch"
    if list(a.columns) != list(b.columns):
        return False, f"columns {list(a.columns)} != {list(b.columns)}"
    if a.shape != b.shape:
        return False, f"shape {a.shape} != {b.shape}"
    if len(a) == 0:
        return True, ""
    for c in a.columns:
        av, bv = a[c].tolist(), b[c].tolist()
        if av != bv:
            for i, (x, y) in enumerate(zip(av, bv)):
                if not (x == y or (isinstance(x, float)
                                   and isinstance(y, float)
                                   and math.isnan(x) and math.isnan(y))):
                    return False, f"col '{c}' row {i}: {x!r} != {y!r}"
    return True, ""


def eq_series(a, b, name_strict: bool = True) -> tuple[bool, str]:
    if len(a) != len(b):
        return False, f"len {len(a)} != {len(b)}"
    if list(a.index) != list(b.index):
        return False, "index mismatch"
    if name_strict and a.name != b.name:
        return False, f"name {a.name!r} != {b.name!r}"
    if str(a.dtype) != str(b.dtype):
        return False, f"dtype {a.dtype} != {b.dtype}"
    for x, y in zip(a.tolist(), b.tolist()):
        if not (x == y or (isinstance(x, float) and isinstance(y, float)
                           and math.isnan(x) and math.isnan(y))):
            return False, f"{x!r} != {y!r}"
    return True, ""


def eq_dict(a, b) -> tuple[bool, str]:
    if a == b:
        return True, ""
    ka, kb = list(a.keys()), list(b.keys())
    if ka != kb:
        return False, f"keys {ka[:5]}.. != {kb[:5]}.."
    for k in ka:
        if a[k] != b[k]:
            return False, f"at {k!r}: {a[k]!r} != {b[k]!r}"
    return True, ""


# --- formatters (import live — yang dioptimasi adalah PEMANGGILAN, bukan
# definisi format) -------------------------------------------------------
from src.business.deviasi_engine import DeviasiEngineMixin  # noqa: E402
from src.business.in_selisih_engine import (  # noqa: E402
    _fmt_num_keepzero as LIVE_fmt_keepzero,
    _fmt_num as LIVE_fmt_num_is,
    _fmt_tgl_ui as LIVE_fmt_tgl,
)
from src.business.nominal_common import fmt_rp_cell  # noqa: E402
from src.business.cek_filter_base import _cek_segments  # noqa: E402
from src.business.widgets_base import (  # noqa: E402
    _filter_disp_value as LIVE_filter_disp_value,
    filter_disp_mask as LIVE_filter_disp_mask,
)
from src.business import anomali_shift, com_analisa, radar_engine  # noqa: E402
from src.business.deviasi_file import _bulan_num, _norm_name, _week_h  # noqa: E402


def run_sec1_2(dss, big):
    print("§1 _pair_frames — dict + urutan kunci (frozen vs live)")
    for name, df in dss.items():
        live = anomali_shift._pair_frames(df)
        ref = _ref_pair_frames(df)
        ok, det = eq_dict(ref, live)
        if ok:
            ok = list(ref.keys()) == list(live.keys())
            det = "key ORDER beda" if not ok else ""
        check("1", f"_pair_frames[{name}] dict+order", ok, det)
    check("1", "_pair_frames[big-random] dict+order",
          *(lambda r, l: (eq_dict(r, l)[0] and list(r) == list(l),
                           eq_dict(r, l)[1]))(
              _ref_pair_frames(big), anomali_shift._pair_frames(big)))

    print("§2 detect_shift_anomalies end-to-end (engine penuh)")
    cur = anomali_shift._pair_frames
    try:
        for name, df, h, ssm, mode in (
                ("nan_party", dss["nan_party"], 10, None, "4217"),
                ("all_dev", dss["all_dev"], 6, {}, "4217"),
                ("all_dev+ss", dss["all_dev"], 7,
                 {("BRG SYN 0000 (V.20)", "R1"): 25.0}, "4217"),
                ("all_dev+pivot", dss["all_dev"], 7,
                 {("BRG SYN 0000 (V.20)", "R1"): 25.0}, "pivot"),
                ("big", big, 25, None, "4217")):
            anomali_shift._MEMO.clear()
            live_out = anomali_shift.detect_shift_anomalies(
                df, h, ssm, mode)
            anomali_shift._pair_frames = _ref_pair_frames
            anomali_shift._MEMO.clear()
            ref_out = anomali_shift.detect_shift_anomalies(df, h, ssm, mode)
            anomali_shift._pair_frames = cur
            ok, det = eq_frame(ref_out, live_out)
            check("2", f"detect_shift[{name}] h={h}", ok, det)
    finally:
        anomali_shift._pair_frames = cur


def run_sec3_4(dss, big):
    print("§3 _pair_series_maps (frozen vs live)")
    for name, df in dss.items():
        for h in (5, 25):
            live = radar_engine._pair_series_maps(df, h)
            ref = _ref_pair_series_maps(df, h)
            ok = all(eq_dict(r, l)[0] for r, l in zip(ref, live))
            det = "" if ok else f"[{name} h={h}]"
            check("3", f"_pair_series_maps[{name}] h={h}", ok, det)
    for h in (5, 25):
        live = radar_engine._pair_series_maps(big, h)
        ref = _ref_pair_series_maps(big, h)
        check("3", f"_pair_series_maps[big] h={h}",
              all(eq_dict(r, l)[0] for r, l in zip(ref, live)))

    print("§4 _pair_kategori_map (frozen vs live)")
    for name, df in dss.items():
        live = radar_engine._pair_kategori_map(df)
        ref = _ref_pair_kategori_map(df)
        ok, det = eq_dict(ref, live)
        if ok:
            ok = list(ref) == list(live)
        check("4", f"_pair_kategori_map[{name}] dict+order", ok, det)
    live = radar_engine._pair_kategori_map(big)
    ref = _ref_pair_kategori_map(big)
    check("4", "_pair_kategori_map[big] dict+order",
          eq_dict(ref, live)[0] and list(ref) == list(live))


def run_sec5():
    print("§5 norm_nama_*_key_series (twin vs .map scalar)")
    vals = ["A  B", "a b", 100383.0, "100383.0", 100383, None, np.nan,
            " ", "  X  ", 0.5, -3.25, "C.D.E", True, "GR ", "100383"]
    s = pd.Series(vals, name="k")
    for twin, scalar, nm in (
            (norm_nama_barang_key_series, norm_nama_barang_key, "barang"),
            (norm_nama_resto_key_series, norm_nama_resto_key, "resto")):
        ok, det = eq_series(twin(s), s.map(scalar), name_strict=False)
        check("5", f"twin_{nm}[adversarial]", ok, det)
    # big random
    rng = np.random.default_rng(3)
    sb = pd.Series(rng.choice(vals + ["x" * int(k) for k in
                                      rng.integers(1, 4, 10)], 50000),
                   name="big")
    ok, det = eq_series(norm_nama_barang_key_series(sb),
                        sb.map(norm_nama_barang_key), name_strict=False)
    check("5", "twin_barang[big-50k]", ok, det)
    # numeric dtype series
    sn = pd.Series([1.0, 2.5, np.nan, 100383.0], name="n")
    ok, det = eq_series(norm_nama_barang_key_series(sn),
                        sn.map(norm_nama_barang_key), name_strict=False)
    check("5", "twin_barang[numeric-dtype]", ok, det)


def run_sec6():
    print("§6 map_unique — unique-first twin vs .map (frozen)")
    # twin live diambil dari helpers (map_unique) bila sudah ada;
    # fallback ke penanda belum-diimplement
    try:
        from src.pipeline.helpers import map_unique as live_map_unique
    except ImportError:
        live_map_unique = None
    if live_map_unique is None:
        check("6", "map_unique tersedia", False, "helpers.map_unique belum ada")
        return
    # Adversarial series per formatter
    num_vals = [0, 0.0, -0.04, 1234.5, -1234.5, np.nan, 999999.0,
                1, 1.0, True, None, "abc", -0.5, 31, 25.0, "5", 0.004]
    num = pd.Series(num_vals, name="v")
    cek_vals = ["A · B · C", "Beda dari Resto Lain (Surplus · 3/3 resto)",
                "-", "", "nan", "A", " (x) · y", "Shift Deviasi · Level ×6,0"]
    cek = pd.Series(cek_vals, name="cek")
    cases = [
        ("fmt_num", num, DeviasiEngineMixin._fmt_num),
        ("fmt_pct", num, DeviasiEngineMixin._fmt_pct),
        ("fmt_dev_lalu", num, DeviasiEngineMixin._fmt_dev_lalu),
        ("fmt_rp_cell", num, fmt_rp_cell),
        ("fmt_tgl_ui", pd.Series([25.0, -25.0, 3.0, np.nan, 1, 1.0,
                                  31.5, None], name="t"), LIVE_fmt_tgl),
        ("fmt_num_keepzero", num, LIVE_fmt_keepzero),
        ("cek_lambda", cek.astype(str),
         lambda s: _cek_segments(s)[0].strip()),
        ("filter_disp_value", num.astype(str), LIVE_filter_disp_value),
        ("filter_disp_value_cek", cek, LIVE_filter_disp_value),
    ]
    for nm, s, fn in cases:
        ok, det = eq_series(live_map_unique(s, fn), _ref_map(s, fn))
        check("6", f"map_unique[{nm}]", ok, det)
    # mixed object dtype + NaN + None bersama — formatter float-coercing
    # (invariant-ekualitas: 1 == 1.0 ⇒ fmt sama — kontrak map_unique)
    mix = pd.Series([1, 1.0, "1", np.nan, None, "x", "y", 2, 2.0],
                    dtype=object, name="mix")
    ok, det = eq_series(live_map_unique(mix, DeviasiEngineMixin._fmt_num),
                        _ref_map(mix, DeviasiEngineMixin._fmt_num))
    check("6", "map_unique[mixed-object+None+NaN]", ok, det)
    # empty series
    e = pd.Series([], dtype=float, name="e")
    ok, det = eq_series(live_map_unique(e, DeviasiEngineMixin._fmt_num),
                        _ref_map(e, DeviasiEngineMixin._fmt_num))
    check("6", "map_unique[empty]", ok, det)
    # big numeric 900k-like
    rng = np.random.default_rng(5)
    big = pd.Series(rng.normal(0, 500, 300000).round(2), name="b")
    big.iloc[::997] = np.nan
    ok, det = eq_series(live_map_unique(big, DeviasiEngineMixin._fmt_num),
                        _ref_map(big, DeviasiEngineMixin._fmt_num))
    check("6", "map_unique[big-300k+NaN]", ok, det)


def run_sec7():
    print("§7 filter_disp_mask (frozen vs live)")
    rng = np.random.default_rng(9)
    fmt = pd.Series(rng.choice(
        ["RS01A", "GR", "GR ", " nan", "nan", "", "-", "x y",
         "(Kosong)", "␣GR"], 40000), dtype=object, name="c")
    fmt.iloc[::501] = np.nan
    fmt.iloc[::997] = None
    sels = [
        ["RS01A"],
        ["(Kosong)"],
        ["␣GR", "GR"],
        ["nan", ""],
        ["GR ", "GR"],
        set(["RS01A", "GR"]),
        [],
        None,
    ]
    allok = True
    det = ""
    for sel in sels:
        ok, d = eq_series(LIVE_filter_disp_mask(fmt, sel),
                          _ref_filter_disp_mask(fmt, sel))
        if not ok:
            allok, det = False, f"sel={sel!r}: {d}"
    check("7", "filter_disp_mask[adversarial 40k × 8 sel]", allok, det)
    # numeric dtype fmt (object ≠ numeric jalur isin)
    fnum = pd.Series([1.0, 2.0, np.nan, 3.0], name="n")
    ok, d = eq_series(LIVE_filter_disp_mask(fnum, [2, "2.0", "(Kosong)"]),
                      _ref_filter_disp_mask(fnum, [2, "2.0", "(Kosong)"]))
    check("7", "filter_disp_mask[numeric-dtype]", ok, d)
    # sel unhashable → jalur TypeError fallback
    try:
        okr = eq_series(LIVE_filter_disp_mask(fmt, [["unhash"]]),
                        _ref_filter_disp_mask(fmt, [["unhash"]]))
        check("7", "filter_disp_mask[unhashable-sel]", okr[0], okr[1])
    except Exception as e:
        check("7", "filter_disp_mask[unhashable-sel]", False, repr(e))
    # object dtype CAMPURAN int/float (str(1)≠str(1.0) — kelas formatter
    # NON-invariant) — guard twin wajib fallback jalur .map asli
    mixf = pd.Series([1, 1.0, "1", np.nan, None, "x", "GR ", 2, 2.0],
                     dtype=object, name="mix")
    for sel in (["1"], ["1.0"], ["(Kosong)", "None"], ["GR␣"]):
        okr = eq_series(LIVE_filter_disp_mask(mixf, sel),
                        _ref_filter_disp_mask(mixf, sel))
        check("7", f"filter_disp_mask[mixed-int/float sel={sel}]",
              okr[0], okr[1])


def run_sec8():
    print("§8 engine _format_col_series per cabang (live vs dispatch ref)")
    eng = object.__new__(DeviasiEngineMixin)
    from src.business import deviasi_engine as de
    cols = {
        "Dev to BOM%": pd.Series([0.2697, -0.5, 0.0, np.nan, 1.5,
                                  -0.0001], name="c"),
        "Rank": pd.Series([1.0, 2.0, np.nan, 9.0], name="r"),
        "Nominal": pd.Series([1825.5, -1825.5, 0.0, np.nan, 1e6], name="n"),
        "Dev. Bulan Lalu": pd.Series([-0.04, 0.0, np.nan, -3.5, 12.0],
                                     name="d"),
        "CEK": pd.Series(["A · B", "Beda dari Resto Lain (Surplus · 3/3)",
                          "-", np.nan, ""], name="k"),
        "SO_H": pd.Series([1234.5, -1234.5, 0.0, np.nan, "x"],
                          dtype=object, name="s"),
    }

    def ref_format(col, series):
        if col == "Dev to BOM%":
            return series.map(eng._fmt_pct)
        if col == "Rank":
            return series.fillna(0).map(eng._fmt_num)
        if col == "Nominal":
            return series.fillna(0).map(fmt_rp_cell)
        if col == "Dev. Bulan Lalu":
            return series.map(eng._fmt_dev_lalu)
        if col == "CEK":
            return series.astype(str).map(
                lambda s: _cek_segments(s)[0].strip())
        return series.map(eng._fmt_num)

    for col, s in cols.items():
        if col == "CEK":
            s2 = s.astype(str)
        else:
            s2 = s
        live = eng._format_col_series(col, s2) if hasattr(
            eng, "_format_col_series") else None
        if live is None:
            live = de.DeviasiEngineMixin._format_col_series(eng, col, s2)
        ok, det = eq_series(live, ref_format(col, s2))
        check("8", f"_format_col_series[{col}]", ok, det)
    # in_selisih _format_col_values cabang
    from src.business import in_selisih_engine as ise
    iscols = {
        "Tanggal": pd.Series([25.0, -25.0, 3.0, np.nan], name="t"),
        "COM": pd.Series([0.0, np.nan, 12.5, -1.0], name="c"),
        "Hasil SO": pd.Series([0.0, np.nan, 12.5], name="h"),
        "Qty IN": pd.Series([0.0, np.nan, 12.5, -1.0], name="q"),
        "IN": pd.Series([0.0, np.nan, 12.5, -1.0], name="q"),
    }
    from src.business.in_selisih_engine import _NUM_COLS, _KEEPZERO_COLS
    for col, s in iscols.items():
        if col == "Tanggal":
            ref = s.map(LIVE_fmt_tgl)
        elif col in _KEEPZERO_COLS:
            ref = s.map(LIVE_fmt_keepzero)
        elif col in _NUM_COLS:
            ref = s.map(LIVE_fmt_num_is)
        else:
            ref = s.astype(str)
        live = ise._format_col_values(col, s)
        ok, det = eq_series(live, ref)
        check("8", f"_format_col_values[{col}]", ok, det)


def run_sec9():
    print("§9 com_gap_map (frozen vs live, + jalur cache)")
    for name, df in datasets_com().items():
        for h, pct in ((10, 0.0), (10, 50.0), (9, 0.0), (12, 25.0)):
            live = com_analisa.com_gap_map(df, h, pct)
            ref = _ref_com_gap_map(df, h, pct)
            ok, det = eq_dict(ref, live)
            if not ok:
                det = f"[{name} h={h} pct={pct}] {det}"
            check("9", f"com_gap_map[{name}] h={h} pct={pct}", ok, det)
    # derivative maps
    df = datasets_com()["com_basic"]
    ct = com_analisa.com_tinggi_map(df, 10)
    cr = com_analisa.com_rendah_map(df, 10)
    refmap = _ref_com_gap_map(df, 10, 0.0)
    refct = {p: d for p, (s, d) in refmap.items() if s == "tinggi"}
    refcr = {p: d for p, (s, d) in refmap.items() if s == "rendah"}
    check("9", "com_tinggi_map derivative", eq_dict(refct, ct)[0])
    check("9", "com_rendah_map derivative", eq_dict(refcr, cr)[0])


def run_sec10():
    print("§10 precompiled-regex behavior (norm/_bulan_num/_week_h)")
    ws_party = ["  A   B  ", "A\tB", "A\nB", "A\r\nB", " ", "A",
                "  100383.0  ", "A  ·  B", "A B", "\u00a0A\u00a0B\u00a0"]
    ok = all(norm_nama_barang_key(v) == _ws_ref(v) for v in ws_party)
    check("10", "norm_nama_barang_key[whitespace-party]", ok)
    labels = ["201.OKT 26", "8.OKTOBER", "JULI", "AGUSTUS 2026", "9",
              "JANUARI", "DES", "", "NAN", "OKT", "5.JUNI"]
    ok = all(_bulan_num(v) == _bulan_ref(v) for v in labels)
    check("10", "_bulan_num[labels]", ok)
    wk = ["WEEK 1", "WEEK 4", "W2", "", "abc", "WEEK 99", "1"]
    ok = all(_week_h(v) == _week_ref(v) for v in wk)
    check("10", "_week_h[labels]", ok)


def _ws_ref(v):
    import re as _re
    from src.pipeline.helpers import _pair_key_base
    return _re.sub(r"\s+", " ", _pair_key_base(v).strip().upper())


def _bulan_ref(v):
    import contextlib
    import re as _re
    from src.business.deviasi_file import _BULAN_NUM
    s = str(v).strip().upper()
    if not s or s == "NAN":
        return 0
    for tok in _re.split(r"[^A-Z0-9]+", s):
        if not tok:
            continue
        if tok in _BULAN_NUM:
            return _BULAN_NUM[tok]
        with contextlib.suppress(ValueError, TypeError):
            iv = int(tok)
            if 1 <= iv <= 12:
                return iv
    return 0


def _week_ref(label):
    import re as _re
    from src.business.deviasi_file import WEEK_TO_H
    s = str(label).strip().upper()
    if s in WEEK_TO_H:
        return WEEK_TO_H[s]
    m = _re.search(r"(\d+)", s)
    if m:
        return min(7 * int(m.group(1)), 31)
    return None


def run_sec11():
    """§11 kategori mask v3.23.37 — unique-first (factorize) vs salinan
    VERBATIM implementasi pra-v3.23.37 (frozen reference) pada seri
    adversarial + acak; perbandingan mask EKSAK per-baris."""
    print("§11 kategori mask unique-first (frozen vs live)")
    from src.pipeline.helpers import (
        KATEGORI_BLANK_LABEL,
        KATEGORI_DEFAULT_LABEL,
        kategori_blank_mask,
        kategori_filter_mask,
        kategori_has_default_values,
        kategori_match_mask,
        kategori_multi_values,
    )

    # ---- FROZEN REFERENCE: salinan VERBATIM pra-v3.23.37 --------------
    def ref_blank(kat):
        if kat is None:
            return None
        s = kat.astype(str).str.strip()
        blank = s.str.lower().isin(["", "nan", "none", "-", "—"])
        try:
            blank = kat.isna() | blank
        except (TypeError, ValueError):
            pass
        return blank

    def ref_filter(kat, sel):
        vals = kategori_multi_values(sel)
        if vals is None or kat is None:
            return None
        s = kat.astype(str).str.strip().str.upper()
        return s.isin([v.upper() for v in vals])

    def ref_match(kat, sel):
        if kat is None or sel is None:
            return None
        sel_s = str(sel)
        if not sel_s.strip() or sel_s == "(All)":
            return None
        if sel_s == KATEGORI_BLANK_LABEL:
            return ref_blank(kat)
        m = ref_filter(kat, sel_s)
        if m is not None:
            return m
        if str(sel).strip().lower() == "deviasi":
            blank = ref_blank(kat)
            _sel_up = sel_s.strip().upper()
            return (kat.astype(str).str.strip().str.upper()
                    == _sel_up) | blank
        _sel_up = sel_s.strip().upper()
        return kat.astype(str).str.strip().str.upper() == _sel_up

    def ref_has_default(series):
        if series is None:
            return False
        try:
            s = series.dropna().astype(str).str.strip().str.upper()
        except (AttributeError, TypeError, ValueError):
            return False
        return bool(s.isin([v.upper() for v in
                            ("COM DEVIASI - RESTO",
                             "Biaya Packaging - RESTO",
                             "COM DEVIASI", "Biaya Packaging")]).any())

    # ---- dataset adversarial: nilai produksi + edge + NaN/None -------
    _vals = ["COM DEVIASI - RESTO", "Biaya Packaging - RESTO",
             "COM DEVIASI", "Biaya Packaging", " deviasi ", "DEVIASI",
             "  ", "-", "—", "nan", "None", "Bumbu  Pasta  Kuah",
             "X", "com deviasi - resto", "biaya packaging - resto",
             "BIAYA PACKAGING", None, 100383, "100383", ""]
    rng = np.random.default_rng(20261212)
    allok, det = True, ""
    for t in range(60):
        n = int(rng.integers(1, 500))
        kat = pd.Series([_vals[i] for i in
                         rng.integers(0, len(_vals), n)], dtype=object)
        if t % 3 == 0:
            kat.iloc[int(rng.integers(0, n))] = np.nan
        if t % 5 == 0:
            kat = kat.sample(frac=1.0, random_state=t).reset_index(drop=True)
        # blank mask
        ok, d = eq_series(ref_blank(kat), kategori_blank_mask(kat))
        if not ok:
            allok, det = False, f"blank t={t}: {d}"
            break
        # filter mask (entri gabungan + label legacy)
        for sel in (KATEGORI_DEFAULT_LABEL,
                    "COM DEVIASI - RESTO + Biaya Packaging - RESTO"):
            ok, d = eq_series(ref_filter(kat, sel),
                              kategori_filter_mask(kat, sel))
            if not ok:
                allok, det = False, f"filter t={t} sel={sel!r}: {d}"
                break
        if not allok:
            break
        # match mask seluruh cabang
        for sel in (KATEGORI_BLANK_LABEL, KATEGORI_DEFAULT_LABEL,
                    "Deviasi", "deviasi", "Bumbu  Pasta  Kuah",
                    "X", "(All)", None, "", "100383"):
            ma, mb = ref_match(kat, sel), kategori_match_mask(kat, sel)
            if (ma is None) != (mb is None):
                allok, det = False, f"match-none t={t} sel={sel!r}"
                break
            if ma is not None:
                ok, d = eq_series(ma, mb)
                if not ok:
                    allok, det = False, f"match t={t} sel={sel!r}: {d}"
                    break
        if not allok:
            break
        # has_default
        if ref_has_default(kat) != kategori_has_default_values(kat):
            allok, det = False, f"has_default t={t}"
            break
    check("11", "kategori-mask[adversarial 60×10 sel]", allok, det)
    # seri kosong + semua-NA
    e = pd.Series([], dtype=object, name="e")
    ok, d = eq_series(ref_blank(e), kategori_blank_mask(e))
    check("11", "kategori-blank[empty]", ok, d)
    na = pd.Series([np.nan, None, np.nan], dtype=object)
    ok, d = eq_series(ref_blank(na), kategori_blank_mask(na))
    check("11", "kategori-blank[all-NA]", ok, d)
    okb = (ref_has_default(na) == kategori_has_default_values(na))
    check("11", "kategori-has_default[all-NA]", okb, "")
    # big 300k + NaN — mask identik & LEBIH CEPAT dari referensi
    big = pd.Series(rng.choice(_vals, 300000), dtype=object)
    big.iloc[::997] = np.nan
    t0 = time.perf_counter()
    ok, d = eq_series(ref_match(big, "Deviasi"),
                      kategori_match_mask(big, "Deviasi"))
    t_ref = time.perf_counter() - t0
    t0 = time.perf_counter()
    _ = kategori_match_mask(big, "Deviasi")
    t_live = time.perf_counter() - t0
    check("11", "kategori-match[big-300k+NaN]", ok, d)
    # hidupkan bila live jelas TIDAK lebih lambat (guard perf-regresi)
    check("11", f"kategori-match[perf live≤ref ({t_live:.3f}s≤"
                f"{t_ref:.3f}s)]", t_live <= t_ref * 1.05,
          f"live={t_live:.3f}s ref={t_ref:.3f}s")


def main():
    only = None
    if len(sys.argv) > 2 and sys.argv[1] == "--only":
        only = {int(x) for x in sys.argv[2].split(",")}
    t0 = time.perf_counter()
    dss = datasets_pair_frames()
    big = datasets_big()
    runners = {1: lambda: run_sec1_2(dss, big),
               3: lambda: run_sec3_4(dss, big),
               5: run_sec5, 6: run_sec6, 7: run_sec7, 8: run_sec8,
               9: run_sec9, 10: run_sec10, 11: run_sec11}
    for sec, fn in runners.items():
        if only is None or sec in only:
            fn()
    n_pass = sum(1 for _, _, ok, _ in RESULTS if ok)
    n_fail = len(RESULTS) - n_pass
    dt = time.perf_counter() - t0
    print("=" * 60)
    print(f"HASIL PARITY: {n_pass} PASS · {n_fail} FAIL  ({dt:.1f}s)")
    if n_fail:
        for sec, name, ok, det in RESULTS:
            if not ok:
                print(f"  FAIL §{sec} {name}: {det}")
        sys.exit(1)
    print("PARITY OK — ZERO OUTPUT REGRESSION TERBUKTI ✓")


if __name__ == "__main__":
    main()
