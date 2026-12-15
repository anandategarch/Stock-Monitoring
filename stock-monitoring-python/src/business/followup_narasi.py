"""followup_narasi.py — v3.23.48 — NARASI CERDAS EXPORT FOLLOW UP.

Lapisan ANALISIS tambahan di atas snapshot Follow Up (user: kolom
Keterangan export tidak hanya label CEK, tetapi menjelaskan: barang
apa yang perlu diperiksa, anomali terjadi KAPAN, apa pola perubahan
stoknya, tindakan pengecekan apa yang perlu dilakukan, dan seberapa
penting untuk ditindaklanjuti).

PRINSIP DESAIN (kontrak user, jangan dilanggar):
- Sumber data = pipeline append1 (baris JENIS "1.SO" / "2.SALDO
  AKHIR" / "3.DEVIASI" / "4.IN" / "8.BARANG KELUAR" / "9.ACR" per
  pasangan × SATUAN × tanggal) — BUKAN nilai snapshot (snapshot
  so_p1/so_p2 disalin dari pivot fill-0 → tanggal tanpa baris
  tampil PALSU 0, bukti export user kolom 15/16).
- TANGGAL TANPA BARIS 1.SO ≠ NILAI 0: baris 1.SO ADA bernilai 0
  tetap data SAH; tanggal tanpa baris di-skip (mirror guard
  presence _so_h_rec/_so_m1_rec deviasi_engine v3.23.47).
- ISTILAH "KIRIMAN" (user: "istilah in ganti pakai istilah
  kiriman"): teks default memakai "kiriman" utk barang datang;
  "mutasi keluar" utk pemakaian/pengeluaran. Deteksi barang datang
  TETAP berbasis baris "4.IN" saja (bukan 5.BARANG MASUK/ACR) —
  mirror basis syarat "Naik Drastis" v3.23.47.
- TANGGAL PERTAMA kejadian yang dilaporkan (bukan tanggal terakhir
  pola); pola berlanjut → catatan "pola masih berlanjut hingga tgl X"
  (user: "Tanggal 12 adalah tanggal kejadian, bukan tanggal 14").
- Perubahan SEMINIMAL mungkin: lapisan EXPORT saja — perhitungan
  Deviasi / Nominal / Loss BOM / mekanisme centang / auto-selesai /
  kolom UI TIDAK tersentuh. export_xlsx TANPA append1_df = perilaku
  lama PERSIS (back-compat penuh).

KONDISI NARASI (urutan = prioritas laporan; maks N kondisi per baris
= ambang "max_kondisi", default 2):
  1. naik_tanpa_kiriman  — SO naik vs SO terekam sebelumnya TANPA
     kiriman (4.IN) sama sekali di sela dua tanggal (kasus user:
     SO 225→500 tgl 12, saldo tetap 300, deviasi (75)→+200).
  2. turun_tanpa_keluaran— SO turun drastis TANPA mutasi keluar
     (ACR/BARANG KELUAR) di sela — stok lenyap tanpa jejak sistem.
  3. turun_drastis       — SO turun melampaui ambang % (default 50,
     mirror ambang Drastis global) DENGAN mutasi keluar tercatat.
  4. deviasi_berubah_arah— deviasi berubah tanda (kekurangan ↔
     surplus) — mirror segmen "Berubah Arah" analisa deviasi.
  5. deviasi_lompatan   — |Δ deviasi| melampaui max(rasio×|dev
     sebelumnya|, minimum absolut) setelah pola stabil — change-
     point generik (gejala; ditekan bila kondisi 1 terpicu di
     tanggal sama — akar sebab sudah dijelaskan kondisi 1).
  6. muncul_tanpa_sistem — stok fisik tercatat > 0 pada tanggal
     acuan tetapi saldo sistem (2.SALDO AKHIR) 0 dan kolom Sistem
     baris kosong/0 — mirror "Tanpa Sistem".
  7. so_tidak_diinput   — SO pasangan terekam lalu BERHENTI sebelum
     tanggal acuan H, sementara rekap global masih ber-SO di H —
     mirror "SO Tidak Diinput".
  8. deviasi_konstan    — (informatif) deviasi identik ≠ 0 selama
     ≥ stabil_min tanggal — kemungkinan selisih tetap/saldo awal
     (bukti user: deviasi (75) stabil tgl 3–11).
  + lanjut (sufiks)     — pola naik/turun masih bertahan hingga
     tanggal terakhir plateau.

CONFIG (config.json key "FollowUpNarasi" — BISA DIEDIT USER; pola
validasi ramah KategoriBarang4217 audit 61-a F1):
  {"aktif": true,
   "ambang": {"turun_pct": 50, "dev_delta_ratio": 0.5,
              "dev_delta_abs": 1, "stabil_min": 3, "max_kondisi": 2},
   "teks": {"naik_tanpa_kiriman": "Hasil SO tgl {tgl} meningkat tanpa
             ada kiriman ({so_lama} → {so_baru}; +{delta})", …}}
  - Key "teks" per kondisi = template bebas; placeholder tersedia
    per kondisi (lihat DEFAULT_TEKS). Template rusak (placeholder
    tak dikenal) → fallback template default (export tidak crash).
  - "aktif": false → narasi OFF (Keterangan perilaku lama), tetapi
    presence-blanking kolom tanggal export TETAP jalan (kejujuran
    data terpisah dari narasi).

PLACEHOLDER FORMAT NILAI:
  {so}/{so_lama}/{so_baru}  → angka gaya ID (negatif kurung "(25)")
  {delta}                   → "+275" / "-275"
  {dev}/{dev_lalu}/{dev_baru} → "kekurangan 75" / "surplus 200" / "0"
  {dev_delta}               → "+275" / "-275"
  {tgl}/{tgl_lalu}          → "12" / "31 lalu" (penutupan bulan lalu)
  {tgl_awal}/{tgl_akhir}/{tgl_h} → angka tanggal
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

import pandas as pd

from ..pipeline.helpers import (
    norm_nama_barang_key,
    norm_nama_barang_key_series,
    norm_nama_resto_key,
    norm_nama_resto_key_series,
)
from .widgets_base import fmt_int_id

__all__ = [
    "DEFAULT_AMBANG", "DEFAULT_TEKS", "NARASI_KONDISI",
    "NarasiExportContext", "load_narasi_block", "resolve_narasi_cfg",
]

_LOG = logging.getLogger("stock_monitoring.followup_narasi")

# ==================== default ambang + teks (v3.23.48) ====================

DEFAULT_AMBANG = {
    # SO turun drastis bila penurunan > turun_pct% dari SO terekam
    # sebelumnya (mirror semantik ambang Drastis global engine —
    # nilai default sama 50; di sini INDEPENDEN supaya user bisa
    # menyetel narasi tanpa menyentuh ambang CEK engine).
    "turun_pct": 50.0,
    # |Δ deviasi| signifikan bila > max(dev_delta_ratio × |dev
    # sebelumnya|, dev_delta_abs) — rasio utk pola stabil besar,
    # absolut utk lantai noise kecil.
    "dev_delta_ratio": 0.5,
    "dev_delta_abs": 1.0,
    # jumlah tanggal minimal utk pola stabil/konstan.
    "stabil_min": 3,
    # maksimum kondisi per baris (urutan prioritas NARASI_KONDISI).
    "max_kondisi": 2,
}

NARASI_KONDISI = (
    "naik_tanpa_kiriman",
    "turun_tanpa_keluaran",
    "turun_drastis",
    "deviasi_berubah_arah",
    "deviasi_lompatan",
    "muncul_tanpa_sistem",
    "so_tidak_diinput",
    "deviasi_konstan",
)

# Template default — istilah "kiriman" (bukan "IN") per permintaan
# user; kalimat aktif + angka pembuktian supaya bisa langsung dibaca
# petugas resto tanpa membuka app.
DEFAULT_TEKS = {
    "naik_tanpa_kiriman": (
        "Hasil SO tgl {tgl} meningkat tanpa ada kiriman "
        "({so_lama} → {so_baru}; +{delta})"),
    "turun_tanpa_keluaran": (
        "Hasil SO tgl {tgl} turun drastis tanpa ada mutasi keluar "
        "({so_lama} → {so_baru})"),
    "turun_drastis": (
        "Hasil SO tgl {tgl} turun drastis ({so_lama} → {so_baru})"),
    "deviasi_berubah_arah": (
        "Deviasi berubah arah pada tgl {tgl} "
        "(dari {dev_lalu} menjadi {dev_baru})"),
    "deviasi_lompatan": (
        "Deviasi berubah signifikan pada tgl {tgl} "
        "(dari {dev_lalu} menjadi {dev_baru}; perubahan {dev_delta})"),
    "muncul_tanpa_sistem": (
        "Stok fisik {so} tercatat tgl {tgl} tetapi saldo sistem 0 — "
        "periksa pencatatan sistem"),
    "so_tidak_diinput": (
        "SO terakhir terekam tgl {tgl}; hasil SO tgl {tgl_h} "
        "belum diinput"),
    "deviasi_konstan": (
        "Deviasi konstan {dev} sejak tgl {tgl_awal} hingga "
        "{tgl_akhir} — kemungkinan selisih tetap"),
    "lanjut": "pola masih berlanjut hingga tgl {tgl_akhir}",
}


# ==================== format nilai placeholder ====================

def _fmt_qty(v) -> str:
    """Kuantitas gaya ID: 12500 → '12.500'; negatif KURUNG '(25)'
    (konvensi tabel app); pecahan 1 desimal koma; NaN/None → '0'.
    fmt_int_id SUDAH menyertakan minus utk input negatif → gunakan
    ABS lalu bungkus kurung (bug dobel-tanda '(-25)' tertutup §I1)."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    if pd.isna(f):
        return "0"
    neg = f < 0
    af = abs(f)
    if abs(af - round(af)) < 1e-9:
        s = fmt_int_id(round(af))
    else:
        s = (f"{af:,.1f}".replace(",", "\u00a0")
             .replace(".", ",").replace("\u00a0", "."))
    return f"({s})" if neg else s


def _fmt_delta(v) -> str:
    """Perubahan bertanda ASCII: '+275' / '-275' (Excel-safe)."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    if pd.isna(f):
        return "0"
    sign = "+" if f >= 0 else "-"
    q = _fmt_qty(abs(f))
    return f"{sign}{q}"


def _fmt_dev(v) -> str:
    """Deviasi BERARAH kata: 200 → 'surplus 200'; -75 →
    'kekurangan 75'; 0 → '0' (kalimat narasi lebih mudah dibaca
    daripada '(75) → 200')."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    if pd.isna(f) or abs(f) < 1e-9:
        return "0"
    if f > 0:
        return f"surplus {_fmt_qty(f)}"
    return f"kekurangan {_fmt_qty(-f)}"


def _tgl(v) -> str:
    """Label tanggal placeholder: 12 → '12'; kunci negatif
    (penutupan bulan lalu, −31) → '31 lalu' (mirror konvensi
    '31•' heading + narasi jujur)."""
    try:
        t = round(float(v))
    except (TypeError, ValueError):
        return str(v)
    return f"{abs(t)} lalu" if t < 0 else str(t)


def _falsy_num(v) -> bool:
    """Nilai kosong/nol/NaN untuk cek kolom Sistem snapshot
    (pola _fu_isblank followup_engine + 0 dianggap 'tanpa sistem
    tercatat')."""
    if v is None or (isinstance(v, str) and not v.strip()):
        return True
    try:
        return bool(pd.isna(v)) or float(v) == 0.0
    except (TypeError, ValueError):
        return False


# ==================== config resolve + load ====================

def resolve_narasi_cfg(raw) -> dict:
    """Gabung config user ("FollowUpNarasi" config.json) dengan
    default. Tipe salah → peringatan + default per-key (pola ramah
    KategoriBarang4217 audit 61-a F1 — config lama/tanpa key tetap
    jalan). Return {"aktif": bool, "ambang": {...}, "teks": {...}}.
    """
    out = {"aktif": True,
           "ambang": dict(DEFAULT_AMBANG),
           "teks": dict(DEFAULT_TEKS)}
    if not isinstance(raw, dict):
        if raw not in (None, ""):
            _LOG.warning("config 'FollowUpNarasi' harus objek "
                         "{\"aktif\": …, \"ambang\": {…}, \"teks\": {…}} "
                         "— memakai default bawaan")
        return out
    _akt = raw.get("aktif", True)
    if isinstance(_akt, bool):
        out["aktif"] = _akt
    elif _akt not in (None, ""):
        _LOG.warning("config 'FollowUpNarasi.aktif' harus true/false "
                     "— memakai default true")
    _amb = raw.get("ambang", {})
    if isinstance(_amb, dict):
        for k, dv in DEFAULT_AMBANG.items():
            uv = _amb.get(k, dv)
            if isinstance(uv, bool) or not isinstance(uv, (int, float)):
                if uv != dv:
                    _LOG.warning("config 'FollowUpNarasi.ambang.%s' "
                                 "harus angka — memakai default %s",
                                 k, dv)
                continue
            if k in ("stabil_min", "max_kondisi"):
                if uv < 1:
                    _LOG.warning("config 'FollowUpNarasi.ambang.%s' "
                                 "harus ≥ 1 — memakai default %s", k, dv)
                    continue
                out["ambang"][k] = int(uv)
            else:
                out["ambang"][k] = float(uv)
    elif _amb not in (None, ""):
        _LOG.warning("config 'FollowUpNarasi.ambang' harus objek "
                     "{key: angka} — memakai default")
    _teks = raw.get("teks", {})
    if isinstance(_teks, dict):
        for k, uv in _teks.items():
            if k not in DEFAULT_TEKS:
                _LOG.warning("config 'FollowUpNarasi.teks.%s' bukan "
                             "kondisi dikenal (ada: %s) — diabaikan",
                             k, ", ".join(NARASI_KONDISI))
                continue
            if not isinstance(uv, str) or not uv.strip():
                _LOG.warning("config 'FollowUpNarasi.teks.%s' harus "
                             "string tak kosong — memakai default", k)
                continue
            out["teks"][k] = uv
    elif _teks not in (None, ""):
        _LOG.warning("config 'FollowUpNarasi.teks' harus objek "
                     "{kondisi: template} — memakai default")
    return out


def load_narasi_block(config_path=None) -> dict:
    """Baca MENTAH key "FollowUpNarasi" dari config.json (tanpa
    memvalidasi seluruh config — jalur ringan view Tk/pemanggil yang
    tidak memegang objek Config; jalur Qt memakai
    ctx.config.FollowUpNarasi yang sudah tervalidasi kelas Config).
    File hilang/rusak/key absen → {} (narasi default)."""
    try:
        from ..config import app_base_dir
        p = (Path(config_path) if config_path
             else app_base_dir() / "config.json")
        with open(p, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:  # jalur ringan — file rusak → default, jangan crash
        _LOG.warning("baca config.json utk narasi gagal (%s) — "
                     "memakai default narasi", e)
        return {}
    if not isinstance(data, dict):
        return {}
    blk = data.get("FollowUpNarasi", {})
    return blk if isinstance(blk, dict) else {}


# ==================== agregat append1 per (pasangan, satuan) ====================

def _agg_pair_satuan(sub: pd.DataFrame, jenis: str) -> dict:
    """Σ NILAI per (resto, barang, SATUAN, tanggal) utk satu JENIS —
    kunci pasangan DINORMALISASI (mirror _agg_map followup v3.11.59
    FIX BUG 2) + SATUAN APA-ADANYA fillna "" (mirror kunci satuan
    deviasi_engine v3.13.1 — snapshot satuan berasal dari data yang
    sama). Duplikat baris ditutup Σ (defensif)."""
    out: dict = {}
    if sub is None or getattr(sub, "empty", True):
        return out
    rows = sub[sub["JENIS"].astype(str).str.strip() == jenis]
    if rows.empty:
        return out
    tnum = pd.to_numeric(rows["Tanggal"], errors="coerce")
    if "SATUAN" in rows.columns:
        sat = rows["SATUAN"].fillna("").astype(str)
    else:
        sat = pd.Series([""] * len(rows), index=rows.index)
    agg = (pd.to_numeric(rows["NILAI"], errors="coerce")
           .fillna(0).groupby([
               norm_nama_resto_key_series(rows["NAMA RESTO"].astype(str)),
               norm_nama_barang_key_series(rows["Nama Barang"].astype(str)),
               sat, tnum]).sum())
    for (r, b, s, t), v in agg.items():
        if pd.notna(t):
            out.setdefault((r, b, s), {})[float(t)] = float(v)
    return out


# ==================== konteks analisis per-export ====================

class NarasiExportContext:
    """Agregat append1 dibangun SEKALI per export, dipakai semua
    baris (export = aksi user sekali-jalan; frame 900k-baris pun
    6 groupby subset satu kali = detik-an, BUKAN per-render).

    Dipakai export_xlsx utk DUA fitur independen:
    (1) narasi Keterangan (aktif bisa OFF via config);
    (2) presence-blanking kolom tanggal H-2..H+2 — tanggal tanpa
        baris 1.SO → sel KOSONG (bukan 0 palsu; bukti export user
        kolom 15/16) — selalu ON selama append1 tersedia.
    """

    def __init__(self, append1_df, narasi_cfg=None,
                 closing_key: int | None = None):
        need = {"Nama Barang", "NAMA RESTO", "Tanggal", "JENIS",
                "NILAI"}
        cols = set(getattr(append1_df, "columns", []))
        if append1_df is None or getattr(append1_df, "empty", True) \
                or not need <= cols:
            raise ValueError("append1_df kosong / tanpa kolom kontrak "
                             f"(butuh: {sorted(need)})")
        self.cfg = resolve_narasi_cfg(narasi_cfg)
        self.closing_key = closing_key
        _jenis = ("1.SO", "2.SALDO AKHIR", "3.DEVIASI", "4.IN",
                  "8.BARANG KELUAR", "9.ACR")
        _jn = append1_df["JENIS"].astype(str).str.strip()
        _sub = append1_df[_jn.isin(_jenis)]
        self.so_map = _agg_pair_satuan(_sub, "1.SO")
        self.sa_map = _agg_pair_satuan(_sub, "2.SALDO AKHIR")
        self.dev_map = _agg_pair_satuan(_sub, "3.DEVIASI")
        self.in_map = _agg_pair_satuan(_sub, "4.IN")
        self.bk_map = _agg_pair_satuan(_sub, "8.BARANG KELUAR")
        self.acr_map = _agg_pair_satuan(_sub, "9.ACR")
        # pasangan (resto, barang) yang punya baris 1.SO APA PUN —
        # pasangan TANPA baris 1.SO sama sekali (IMPORT lama / 42.17
        # only) tak bisa diverifikasi → jangan blank, jangan narasi.
        self.pair_has_so = {(r, b) for (r, b, _s) in self.so_map}
        # tanggal SO positif TERBESAR global (tanggal acuan data —
        # dipakai bila snapshot tanpa h).
        _mx: list[float] = []
        for _m in self.so_map.values():
            _pos = [t for t in _m if t >= 1.0]
            if _pos:
                _mx.append(max(_pos))
        self.global_max_so = int(max(_mx)) if _mx else None
        # cache fallback satuan-"" (KOMPARASI/IMPORT): Σ lintas satuan
        self._pair_series_cache: dict = {}

    # -- seri per pasangan: satuan eksak; satuan "" → Σ lintas satuan
    def _series(self, which: str, r, b, s) -> dict:
        m = getattr(self, which)
        if s:
            return m.get((r, b, s), {})
        ck = (which, r, b)
        if ck not in self._pair_series_cache:
            agg: dict = {}
            for (rr, bb, _ss), mm in m.items():
                if rr == r and bb == b:
                    for t, v in mm.items():
                        agg[t] = agg.get(t, 0.0) + v
            self._pair_series_cache[ck] = agg
        return self._pair_series_cache[ck]

    # -- presence-blanking kolom tanggal export --------------------------
    def tanggal_tanpa_data(self, r, b, s, day_key) -> bool:
        """True = kolom tanggal export untuk (pasangan, satuan) di
        day_key itu TIDAK punya baris 1.SO → sel seharusnya KOSONG
        (bukan angka 0). Jujur: pasangan tanpa 1.SO sama sekali /
        satuan tak dikenal di rekap / day_key None → False (jangan
        blank — data tak bisa diverifikasi)."""
        if day_key is None or (r, b) not in self.pair_has_so:
            return False
        if s:
            m = self.so_map.get((r, b, s))
            if m is None:
                return False       # satuan tak dikenal — jangan blank
            return float(day_key) not in m
        d = float(day_key)
        for (rr, bb, _ss), mm in self.so_map.items():
            if rr == r and bb == b and d in mm:
                return False       # ada baris 1.SO (satuan mana pun)
        return True

    # -- analisis satu snapshot ------------------------------------------
    def analisis(self, snap: dict) -> dict:
        """Kembalikan {"kondisi": [key, …] (urut prioritas),
        "teks": str, "lanjut": str|None} utk SATU baris follow-up.
        Pasangan tanpa baris 1.SO sama sekali → kosong (tak bisa
        dianalisa — kolom tanggal di-blank jujur oleh pemanggil)."""
        empty = {"kondisi": [], "teks": "", "lanjut": None}
        r = norm_nama_resto_key(str(snap.get("resto", "") or ""))
        b = norm_nama_barang_key(str(snap.get("barang", "") or ""))
        if not r or not b:
            return empty
        s = str(snap.get("satuan", "") or "")
        so_s = self._series("so_map", r, b, s)
        if not so_s:
            return empty          # tanpa riwayat 1.SO — tak ada cerita

        amb = self.cfg["ambang"]
        h_raw = snap.get("h")
        try:
            h_int = (round(float(h_raw))
                     if h_raw not in ("", None) and float(h_raw) >= 1
                     else None)
        except (TypeError, ValueError):
            h_int = None
        keys = sorted(so_s.keys())
        # tanggal acuan data: H snapshot bila sah, else tanggal SO
        # positif terbesar pasangan (jemaat data global bila ada).
        h_ref = h_int if h_int is not None else None
        if h_ref is None:
            _pos = [t for t in keys if t >= 1.0]
            h_ref = (int(max(_pos)) if _pos else None)
        keys_le_h = [t for t in keys
                     if h_ref is None or t <= float(h_ref)]

        trig: dict[str, dict] = {}   # key → ctx (≤1 per kondisi)

        # ---- C1 naik_tanpa_kiriman + C2/C3 turun (kejadian PERTAMA)
        in_s = self._series("in_map", r, b, s)
        out_s = None  # lazy Σ ACR+BK
        rise = None
        drop = None
        for i in range(1, len(keys_le_h)):
            t0, t1 = keys_le_h[i - 1], keys_le_h[i]
            v0, v1 = so_s[t0], so_s[t1]
            if v1 > v0 + 1e-9 and rise is None:
                kiriman = sum(v for t, v in in_s.items()
                              if t0 < t <= t1)
                if kiriman <= 1e-9:
                    rise = (t0, t1, v0, v1)
            if (drop is None and v0 > 1e-9
                    and (v0 - v1) / v0 > amb["turun_pct"] / 100.0):
                if out_s is None:
                    acr = self._series("acr_map", r, b, s)
                    bk = self._series("bk_map", r, b, s)
                    out_s = {t: acr.get(t, 0.0) + bk.get(t, 0.0)
                             for t in set(acr) | set(bk)}
                keluar = sum(v for t, v in out_s.items()
                             if t0 < t <= t1)
                drop = (t0, t1, v0, v1, keluar)
            if rise is not None and drop is not None:
                break
        lanjut_key = None
        lanjut_tgl = None
        if rise is not None:
            t0, t1, v0, v1 = rise
            trig["naik_tanpa_kiriman"] = {
                "tgl": _tgl(t1), "so_lama": _fmt_qty(v0),
                "so_baru": _fmt_qty(v1),
                "delta": _fmt_qty(v1 - v0)}
            lanjut_key = ("naik_tanpa_kiriman", t1, v1)
        if drop is not None:
            t0, t1, v0, v1, keluar = drop
            key = ("turun_tanpa_keluaran" if keluar <= 1e-9
                   else "turun_drastis")
            trig.setdefault(key, {
                "tgl": _tgl(t1), "so_lama": _fmt_qty(v0),
                "so_baru": _fmt_qty(v1)})
            if lanjut_key is None:
                lanjut_key = (key, t1, v1)

        # plateau lanjut: tanggal berturut SETELAH kejadian dgn SO
        # tetap di level baru → tanggal TERAKHIR pola (bukan tanggal
        # kejadian) → catatan "berlanjut".
        if lanjut_key is not None:
            _key, t1, v1 = lanjut_key
            idx = keys_le_h.index(t1)
            while (idx + 1 < len(keys_le_h)
                   and abs(so_s[keys_le_h[idx + 1]] - v1) < 1e-9):
                idx += 1
            if keys_le_h[idx] > t1:
                lanjut_tgl = _tgl(keys_le_h[idx])

        # ---- seri deviasi: baris 3.DEVIASI bila ada, else SO − SA
        dev_s = self._series("dev_map", r, b, s)
        if not dev_s:
            sa_s = self._series("sa_map", r, b, s)
            dev_s = {t: so_s[t] - sa_s[t]
                     for t in so_s if t in sa_s}
        devkeys = sorted(dev_s.keys())
        devkeys = [t for t in devkeys
                   if h_ref is None or t <= float(h_ref)]

        # ---- C4 berubah arah + C5 lompatan (kejadian PERTAMA)
        for i in range(1, len(devkeys)):
            t0, t1 = devkeys[i - 1], devkeys[i]
            d0, d1 = dev_s[t0], dev_s[t1]
            if d0 == 0 or d1 == 0:
                continue
            if (d0 * d1 < 0 and abs(d1) >= amb["dev_delta_abs"]
                    and "deviasi_berubah_arah" not in trig):
                trig["deviasi_berubah_arah"] = {
                    "tgl": _tgl(t1), "dev_lalu": _fmt_dev(d0),
                    "dev_baru": _fmt_dev(d1),
                    "dev_delta": _fmt_delta(d1 - d0)}
            cut = max(amb["dev_delta_ratio"] * abs(d0),
                      amb["dev_delta_abs"])
            if (abs(d1 - d0) > cut
                    and "deviasi_lompatan" not in trig):
                trig["deviasi_lompatan"] = {
                    "tgl": _tgl(t1), "dev_lalu": _fmt_dev(d0),
                    "dev_baru": _fmt_dev(d1),
                    "dev_delta": _fmt_delta(d1 - d0)}
            if ("deviasi_berubah_arah" in trig
                    and "deviasi_lompatan" in trig):
                break

        # ---- C6 muncul_tanpa_sistem (tanggal acuan ≤ H)
        t_ref = (float(h_int) if (h_int is not None
                                  and float(h_int) in so_s)
                 else (max(keys_le_h) if keys_le_h else None))
        if t_ref is not None:
            sa_s = self._series("sa_map", r, b, s)
            v_ref = so_s.get(float(t_ref), 0.0)
            if (v_ref > 1e-9 and _falsy_num(snap.get("sistem"))
                    and abs(sa_s.get(float(t_ref), 1.0)) < 1e-9):
                trig["muncul_tanpa_sistem"] = {
                    "tgl": _tgl(t_ref), "so": _fmt_qty(v_ref)}

        # ---- C7 so_tidak_diinput: SO berhenti SEBELUM tanggal
        # acuan, sementara rekap GLOBAL masih ber-SO di tanggal itu.
        # Acuan = H snapshot bila sah, else tanggal SO positif
        # TERBESAR GLOBAL (bukan max pasangan sendiri — itu tak
        # pernah memicu karena selalu == tanggal SO terakhir).
        c7_ref = h_int if h_int is not None else self.global_max_so
        if c7_ref is not None and keys_le_h:
            last_so = max(keys_le_h)
            if last_so < float(c7_ref):
                trig["so_tidak_diinput"] = {
                    "tgl": _tgl(last_so), "tgl_h": _tgl(c7_ref)}

        # ---- C8 deviasi_konstan (informatif): run terpanjang
        # nilai identik ≠ 0 (epsilon 1e-6) ≥ stabil_min tanggal.
        if len(devkeys) >= amb["stabil_min"]:
            best = None
            i = 0
            while i < len(devkeys):
                c = dev_s[devkeys[i]]
                if abs(c) < 1e-6:
                    i += 1
                    continue
                j = i
                while (j + 1 < len(devkeys)
                       and abs(dev_s[devkeys[j + 1]] - c) < 1e-6):
                    j += 1
                if (best is None or (j - i + 1)
                        > (best[1] - best[0] + 1)):
                    best = (i, j)
                i = j + 1
            if best is not None and (best[1] - best[0] + 1) \
                    >= amb["stabil_min"]:
                trig["deviasi_konstan"] = {
                    "dev": _fmt_dev(dev_s[devkeys[best[0]]]),
                    "tgl_awal": _tgl(devkeys[best[0]]),
                    "tgl_akhir": _tgl(devkeys[best[1]])}

        # ---- suppress gejala sebab: naik_tanpa_kiriman sudah
        # menjelaskan perubahan arah/lompatan di tanggal sama;
        # turun_tanpa_keluaran meniadakan turun_drastis (lebih spesifik
        # menang — keduanya kejadian turun PERTAMA yang sama).
        if "naik_tanpa_kiriman" in trig:
            _t = trig["naik_tanpa_kiriman"]["tgl"]
            for _k in ("deviasi_berubah_arah", "deviasi_lompatan"):
                if _k in trig and trig[_k].get("tgl") == _t:
                    del trig[_k]
        if ("turun_tanpa_keluaran" in trig
                and "turun_drastis" in trig):
            del trig["turun_drastis"]

        # ---- urut prioritas + kap max_kondisi + render teks
        teks = self.cfg["teks"]
        out_keys: list[str] = []
        parts: list[str] = []
        for k in NARASI_KONDISI:
            if k not in trig or len(out_keys) >= amb["max_kondisi"]:
                continue
            ctx = trig[k]
            txt = None
            try:
                txt = teks[k].format(**ctx)
            except (KeyError, IndexError, ValueError):
                _LOG.warning("template narasi '%s' rusak — fallback "
                             "default", k)
            if txt is None or not txt:
                try:
                    txt = DEFAULT_TEKS[k].format(**ctx)
                except (KeyError, IndexError, ValueError):
                    _LOG.warning("template default narasi '%s' gagal "
                                 "render — kondisi dilewati", k)
                    continue
            out_keys.append(k)
            parts.append(txt)

        lanjut_txt = None
        if lanjut_tgl is not None and out_keys:
            try:
                lanjut_txt = teks["lanjut"].format(tgl_akhir=lanjut_tgl)
            except (KeyError, IndexError, ValueError):
                lanjut_txt = DEFAULT_TEKS["lanjut"].format(
                    tgl_akhir=lanjut_tgl)

        full = "; ".join(parts)
        if full and lanjut_txt:
            full = f"{full}; {lanjut_txt}"
        return {"kondisi": out_keys, "teks": full, "lanjut": lanjut_txt}

    def narasi_untuk(self, snap: dict) -> str:
        """Teks narasi final satu baris ("" bila nonaktif / tanpa
        kondisi). Pemanggil menempel: label CEK — narasi."""
        if not self.cfg["aktif"]:
            return ""
        try:
            return self.analisis(snap).get("teks", "")
        except Exception as e:  # export tak boleh crash — baris dilewati
            _LOG.warning("narasi gagal utk %s/%s (%s) — dilewati",
                         snap.get("resto", ""), snap.get("barang", ""),
                         e)
            return ""
