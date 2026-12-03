"""radar_engine.py — RadarEngineMixin: engine KOMPUTASI murni (v3.23.0 — DECOUPLING P1).

Ekstraksi VERBATIM dari ``AnomaliRadarView`` (src/ui/anomali_radar_view.py) —
formula TIDAK ditulis ulang: potongan source dipindah apa adanya.
class Tk lama MEWARIS Mixin ini (definisi tunggal — tidak ada duplikasi),
UI PySide6 mengimpor Mixin langsung (berhenti impor class widget Tk).
Kontrak atribut duck-typed: instance Tk & Qt sama-sama menyediakan
atribut instance yang dirujuk method (terbukti jalan duck-typed sejak
v3.21.0; daftar lengkap di laporan ekstraksi tools/).
"""
from __future__ import annotations

__all__ = ["RadarEngineMixin"]
import math

import numpy as np
import pandas as pd

from ..pipeline.helpers import (
    norm_nama_barang_key,
    norm_nama_resto_key,
)
from .followup import row_fingerprint
from .nominal_common import fmt_rp_cell
from .widgets_base import fmt_int_id

# ==================== helper module-level (verbatim) ====================

# Kolom (id, lebar, anchor) — GR+PCS SATU tabel (pasangan GR/PCS = 2
# baris terpisah, satuan DILIPAT ke Nama Barang "CUP 14 (V.20) · PCS" —
# user v3.18.3 minta kolom inti saja).
# v3.18.2 — kolom ✓ AWAL (tambah/keluarkan daftar ☑ Follow Up — pola
# deviasi GR/PCS; satu-satunya kolom ikon-only, dikecualikan dari ⧩).
# v3.18.3 — KOLOM INTI (user): "Resto · Nama Barang · Tanggal Kejadian
# (tanggal shift) · Durasi · Rasio · Deviasi (tanggal H — bukan
# akumulasi)" + Penyebab (pertanyaan inti user: "apa karna pengaruh
# IN atau gimana meningkat?") — bukti lain di tooltip hover baris.
COLUMNS = [
    ("✓", 34, "center"),
    ("Resto", 70, "w"),
    ("Nama Barang", 235, "w"),
    ("Tanggal Kejadian", 95, "e"),  # tgl shift — tgl mulai stabil naik
    ("Durasi", 60, "e"),           # hari di level baru (bukan jendela)
    ("Rasio", 60, "e"),            # level ÷ baseline (×N) — sort default ↓
    ("Deviasi", 90, "e"),           # |dev| tanggal H — nilai terkini
    ("Penyebab", 205, "w"),         # dipicu IN / IN ≠ Δ / tanpa kiriman
]

def _tooltip_text(rec: dict, harga=None, kategori: str = "") -> str:
    """v3.18.3 — Narasi lengkap utk tooltip hover baris radar: seluruh
    bukti yang DULU-nya kolom tabel (baseline, level, Δ, z, IN + nomor
    IT/RI & PO, BM, est nominal) dilipat ke satu teks — tabel kolom
    inti, analisa tetap lengkap (user: "bisa gak jadi lebih sederhana
    aja tampilan nya" + "perkuat analisa sesuai kebutuhan ku"). Pure —
    dihitung di worker thread _row_build.
    v3.18.6 — baris kategori pasangan (transparansi filter linked 📦/🧩)."""
    F = RadarEngineMixin._fmt_num
    lines = [
        (f"{rec.get('resto') or ''} · {rec.get('barang') or ''}"
         f" · {rec.get('satuan') or '-'}"),
    ]
    if kategori:
        lines.append(f"Kategori: {kategori}")
    lines += [
        (f"Deviasi naik stabil sejak tgl {F(rec.get('tgl_shift'))} — "
         f"{int(rec.get('durasi') or 0)} hari di level baru (naik 1 hari "
         "lalu turun = spike, bukan anomali)"),
        (f"Baseline {F(rec.get('baseline'))} "
         f"({int(rec.get('n_baseline') or 0)} hari) → level baru "
         f"{F(rec.get('level'))} (median pasca-shift)"),
    ]
    dev_h = rec.get("dev_h")
    if dev_h is not None and not (isinstance(dev_h, float)
                                  and pd.isna(dev_h)):
        lines.append(f"Deviasi H (tgl {F(rec.get('dev_h_tgl'))}): "
                     f"{F(dev_h)} — nilai terkini, BUKAN akumulasi")
    delta = float(rec.get("delta") or 0.0)
    lines.append(f"Rasio {RadarEngineMixin._fmt_ratio(rec.get('ratio'))}"
                 f" · Δ +{F(delta)} · z {RadarEngineMixin._fmt_z(rec.get('z'))}")
    in_qty = rec.get("in_qty")
    has_in = in_qty is not None and not (
        isinstance(in_qty, float) and pd.isna(in_qty))
    if has_in:
        try:
            pct = (f" ({round(100.0 * float(in_qty) / delta)}% dari Δ)"
                   if delta else "")
        except (ZeroDivisionError, ValueError):
            pct = ""
        verdict = ("≈ Δ — cocok kiriman, pola cut-off input?"
                   if rec.get("in_match")
                   else "≠ Δ — kiriman tak menjelaskan seluruh lompatan")
        lines.append(f"IN sistem {F(in_qty)} tgl "
                     f"{F(rec.get('in_tgl'))}{pct} · {verdict}")
        if rec.get("in_nomor"):
            lines.append(f"Nomor IT/RI: {rec.get('in_nomor')}")
        if rec.get("in_nomor_po"):
            lines.append(f"Nomor PO: {rec.get('in_nomor_po')}")
    else:
        lines.append("Tanpa kiriman IN ±1 hari sekitar tgl shift — naik "
                     "tanpa sebab sistem")
    bm_qty = rec.get("bm_qty")
    if bm_qty is not None and not (isinstance(bm_qty, float)
                                   and pd.isna(bm_qty)):
        lines.append(f"BM rekap tgl {F(rec.get('bm_tgl'))}: "
                     f"{F(bm_qty)} (pembanding fisik resto)")
    if harga is not None:
        try:
            nominal = float(harga) * delta
            lines.append(f"Est. nominal: Δ {F(delta)} × harga "
                         f"{F(harga)} = {fmt_rp_cell(nominal)}")
        except (TypeError, ValueError):
            pass
    lines.append("Double-click = bukti per tanggal · ✓ = daftarkan ke "
                 "Follow Up")
    return "\n".join(lines)

def _pair_series_maps(df, h) -> tuple[dict, dict, dict]:
    """v3.18.2 — Peta {(kb, kr, satn): {tgl: nilai}} utk 1.SO /
    2.SALDO AKHIR / 3.DEVIASI (tgl ≥ 1 semua tanggal terekam — lookup
    so/sistem/deviasi + so_m2..so_p2 snapshot follow-up baris radar).
    Pure pandas — thread-safe (dipanggil worker _refresh)."""
    empty = ({}, {}, {})
    if df is None or getattr(df, "empty", True):
        return empty
    cols = set(df.columns)
    if not {"Nama Barang", "NAMA RESTO", "JENIS", "NILAI"} <= cols:
        return empty
    # v3.23.5 — AUDIT FIX 1-e#5 (deep audit): guard kolom Tanggal —
    # duplikat guard engine _pair_frames (anomali_shift.py): tanpa ini
    # frame tanpa Tanggal → KeyError mematikan refresh radar; Tanggal
    # fraksional (mis. 4.5) → TypeError astype Int64 — engine sendiri
    # memotong via int(t), di sini disamakan (round dulu).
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

def _pair_kategori_map(df) -> dict:
    """v3.18.6 — Peta {(kb, kr, satn): KATEGORI} dari frame utk filter
    kategori radar (linked tab 📦/🧩). Kategori = atribut barang
    (merge master '21. DBS Kategori' + rekap mentah di append1) —
    first NON-BLANK per pasangan menang (baris blank/'-'/'nan' tak
    menimpa nilai terisi). Pure pandas — worker-thread-safe."""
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



class RadarEngineMixin:
    """Engine radar anomali (deret pasangan · perhitungan shift · baris radar) — ekstraksi verbatim dari AnomaliRadarView Tk."""

    # ------------------------------------------------------------------
    # ROW BUILD (pure — thread-safe)
    # ------------------------------------------------------------------
    @staticmethod
    def _fmt_num(val) -> str:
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
        # v3.23.5 — AUDIT FIX 1-e#11 (deep audit): guard inf —
        # float('inf') == int(...) → OverflowError (crash latent;
        # _fmt_ratio/_fmt_z sudah punya guard masing-masing).
        if not math.isfinite(v):
            return "∞" if v > 0 else "-∞"
        if v == int(v):
            return fmt_int_id(v)
        s = f"{v:,.1f}".replace(",", "\u00a0").replace(
            ".", ",").replace("\u00a0", ".")
        return s

    @classmethod
    def _fmt_ratio(cls, ratio) -> str:
        try:
            ratio = float(ratio)
        except (TypeError, ValueError):
            return "-"
        if pd.isna(ratio):
            return "-"
        if ratio == float("inf"):
            return "×∞"
        return f"×{cls._fmt_num(ratio)}"

    @classmethod
    def _fmt_z(cls, z) -> str:
        try:
            z = float(z)
        except (TypeError, ValueError):
            return "-"
        if pd.isna(z):
            return "-"
        if z == float("inf"):
            return "∞"
        return cls._fmt_num(round(z, 1))

    def _row_build(self, rec: dict, harga, h,
                   so_map: dict | None = None,
                   sa_map: dict | None = None,
                   dv_map: dict | None = None,
                   kat_map: dict | None = None) -> dict:
        """Baris tampil: display strings + raw values (sort/filter) +
        record engine (popup) + snapshot follow-up (v3.18.2 — nilai
        so/sistem/deviasi per tanggal H dari frame, pola snap
        deviasi_view; kosong bila tanggal tak terekam) + v3.18.3
        cause_tag & tooltip (analisa lengkap — bukti yang dulunya
        kolom) + v3.18.6 kategori pasangan (filter linked 📦/🧩)."""
        in_qty = rec.get("in_qty")
        has_in = in_qty is not None and not (
            isinstance(in_qty, float) and pd.isna(in_qty))
        delta = rec.get("delta")
        # v3.18.3 — Penyebab 3 keadaan (pertanyaan inti user: "apa karna
        # pengaruh IN atau gimana meningkat?"): dipicu IN (cocok, hijau)
        # · IN ≠ Δ (kiriman ada tapi tak menjelaskan, amber) · tanpa
        # kiriman (naik tanpa sebab sistem, merah).
        if has_in:
            qty_txt = self._fmt_num(in_qty)
            if rec.get("in_match"):
                penyebab = f"Dipicu IN {qty_txt} tgl {self._fmt_num(rec.get('in_tgl'))}"
                cause_tag = "cocok_in"
            else:
                penyebab = (f"IN {qty_txt} tgl "
                            f"{self._fmt_num(rec.get('in_tgl'))} ≠ Δ "
                            f"{self._fmt_num(delta)}")
                cause_tag = "in_sebagian"
        else:
            penyebab = "Tanpa kiriman IN"
            cause_tag = "tanpa_kiriman"
        dev_h = rec.get("dev_h")
        has_dev = dev_h is not None and not (
            isinstance(dev_h, float) and pd.isna(dev_h))
        # v3.18.3 — satuan DILIPAT ke Nama Barang ("CUP 14 (V.20) · PCS"
        # — user minta kolom inti; pasangan GR/PCS tetap 2 baris).
        barang = str(rec.get("barang") or "")
        satuan = str(rec.get("satuan") or "")
        nama = f"{barang} · {satuan}" if satuan and satuan != "-" else barang
        disp = {
            "Resto": str(rec.get("resto") or ""),
            "Nama Barang": nama,
            "Tanggal Kejadian": self._fmt_num(rec.get("tgl_shift")),
            "Durasi": f"{int(rec.get('durasi') or 0)} hari",
            "Rasio": self._fmt_ratio(rec.get("ratio")),
            # |dev| TANGGAL H — nilai terkini, BUKAN akumulasi (user).
            "Deviasi": self._fmt_num(dev_h) if has_dev else "-",
            "Penyebab": penyebab,
        }
        raw = {
            "Resto": disp["Resto"], "Nama Barang": nama,
            "Tanggal Kejadian": float(rec.get("tgl_shift") or 0),
            "Durasi": float(rec.get("durasi") or 0),
            "Rasio": (float("inf") if (r := rec.get("ratio")) is None
                      else float(r)),
            "Deviasi": (float(dev_h) if has_dev else float("nan")),
            "Penyebab": (1 if has_in and rec.get("in_match")
                         else (0 if has_in else -1)),
        }
        # v3.18.2 — snapshot follow-up baris radar (fp STABIL: cek "" —
        # pola _fp_stable deviasi_view; nilai so/sistem/deviasi + so_m2..
        # p2 dari peta per tanggal, kosong bila tak terekam).
        key = (rec.get("kb"), rec.get("kr"), rec.get("satn"))
        so_map = so_map or {}
        sa_map = sa_map or {}
        dv_map = dv_map or {}
        kat_map = kat_map or {}
        _val = lambda m, t: m.get(key, {}).get(t, "")
        # v3.18.6 — kategori pasangan (atribut barang — first non-blank
        # dari frame; kosong = '(Tanpa Kategori)' jalur filter).
        kategori = kat_map.get(key, "")
        snap = {
            "asal": "RADAR",
            "resto": str(rec.get("resto") or ""),
            "barang": str(rec.get("barang") or ""),
            "satuan": str(rec.get("satuan") or ""),
            "aktif": "",
            "h": h,
            "so": _val(so_map, h),
            "sistem": _val(sa_map, h),
            "deviasi": _val(dv_map, h),
            "cek": "",
            "so_m2": _val(so_map, h - 2),
            "so_m1": _val(so_map, h - 1),
            "so_p1": _val(so_map, h + 1),
            "so_p2": _val(so_map, h + 2),
            "loss_bom": "",
            "barang_app": str(rec.get("barang") or ""),
            "resto_app": str(rec.get("resto") or ""),
        }
        return {"disp": disp, "raw": raw, "rec": rec, "snap": snap,
                "fp": row_fingerprint(snap),
                # v3.18.3 — keadaan penyebab (warna baris) + tooltip
                # analisa lengkap (dihitung pure di worker thread).
                "cause_tag": cause_tag,
                "kategori": kategori,   # v3.18.6 — filter linked 📦/🧩
                "tip": _tooltip_text(rec, harga, kategori=kategori)}

