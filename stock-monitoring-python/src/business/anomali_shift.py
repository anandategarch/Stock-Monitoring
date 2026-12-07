"""
anomali_shift.py — Engine deteksi 🚨 SHIFT DEVIASI (v4.1.0 — PARITAS
BASIS DEVIASI H DGN TABEL UTAMA/POPUP: override saldo sistem 42.17).

MASALAH v3.x (laporan user, 2 kasus nyata + 1 kasus tren):
  FP-1 "SPIKE 1 HARI SALAH DIHITUNG 2 HARI" (STEROFOAM DIMSUM V.20 ·
  KGNSUD · PCS): deviasi harian kecil (baseline ±7, tgl 5-23), tgl 24
  lompat 6.007 (IN 6.000 masuk fisik), tgl 25 KEMBALI 4 — naik 1 hari
  saja. Engine lama menghitung "2 hari di level baru" (hari di level
  dihitung TAK-BERSAMBUNG — tgl 24 & 26 lolos, tgl 25=4 bolong di
  tengah tak diperiksa) → level 6.005,5 · Rasio ×857,9 · muncul di
  Radar padahal kejadian sudah TAMAT (spike murni).
  FP-2 "GROWTH BERTAHAP" (gambar user: deviasi naik pelan-pelan tgl
  1 s/d 25): kenaikan bertahap = WAJAR (user: "naik nya bertahap dan
  bukan langsung melonjak konsisten") — engine lama tetap men-flagnya
  sbg shift karena hanya melihat level-vs-baseline, TAK memeriksa
  apakah LOMPATANNYA MENDADAK.
  FP-3 "TAMPIL SAAT SUDAH TAMAT": radar menampilkan pasangan yang
  deviasinya SUDAH turun kembali ke baseline sebelum tanggal H —
  baris basi (tidak aktif) tetap dianalisa.
  FP-4 "BASIS DEVIASI H TAK SENADA" (v4.1.0 — kasus user SUMPIT
  (V.30) · BJMHAS · PCS): ⚑ tgl 16 padahal popup Detail Deviasi
  menampilkan Deviasi tgl 25 (kolom H) SUDAH TURUN (31.163 vs level
  54.846-62.890 tgl 16-24). Akar: DUA definisi Deviasi di tanggal H
  hidup berdampingan — (a) tabel utama 📦/🧩 & popup baris H =
  SO_H − SALDO SISTEM 42.17 (folder '6. 42.17', mode default "4217"
  — override v3.11) = 31.163; (b) baris '3.DEVIASI' frame =
  SO − SALDO AKHIR running-stock ≈ 58.394 (saldo masih minus
  (20.338) di running-stock — snapshot 42.17 yang ditarik user saat
  analisa mengatakan +6.893). Engine v4.0.0 membaca (b) → G1/G3
  melihat deviasi H "masih di level baru" → baris keluar, angka
  BERTENTANGAN dengan popup yang dilihat user. Premis v4.0.0 "deret
  identik dgn popup" hanya benar utk tanggal < H — PATAH tepat di
  baris H setiap kali saldo sistem 42.17 ≠ running-stock.
  FIX: titik H deret engine kini MENGIKUTI basis tabel utama —
  detect_shift_anomalies(data, h, saldo_sistem_map, mode): bila map
  non-kosong & mode "4217" & pasangan punya baris 3.DEVIASI di H →
  nilai titik H DIGANTI abs(SO_H − saldo sistem) — formula PERSIS
  kolom Deviasi tab 📦/🧩 & popup baris H (Σ '1.SO' tanggal H −
  nilai peta; pasangan tanpa baris di H / tanpa entri peta → nilai
  running-stock tetap). Mode "pivot" = TANPA override (paritas mode
  tabel utama). Tanpa map (pemanggil lama/test) → perilaku v4.0.0
  utuh.

DESAIN v4.0.0 — 4 GERBONG VALIDASI (semua harus lolos):
  (G1) STABILITAS BERSAMBUNG — "≥2 hari di level baru" kini berarti
       ≥2 tanggal BERSAMBUNG (run kontigu dari tanggal shift s/d
       tanggal terakhir terekam ≤ H) di mana SETIAP hari berada DI
       LEVEL BARU (band ≥ baseline + 50% dari jarak baseline→level).
       Tanggal yang turun kembali (mis. tgl 25 = 4) MEMUTUS run —
       spike 1-hari otomatis gagal. Run dihitung DARI BELAKANG
       (tanggal terakhir) sehingga hanya shift yang MASIH AKTIF di
       ujung data yang lolos.
  (G2) MENDADAK (abruptness) — lompatan satu-hari di tanggal shift
       (|dev(t)| − |dev(t−1)|) harus ≥ 50% dari jarak baseline→level.
       Growth bertahap (naik 10-20/hari selama 25 hari) gagal di sini:
       level baru tercapai lewat tangga kecil, bukan lompatan.
       (Substitusi gate Theil-Sen ramp v3.18.4 — G2 menolak ramp dgn
       syarat yang sama tetapi lebih murah & lebih tegas.)
  (G3) MASIH AKTIF DI H — nilai deviasi TERAKHIR (tanggal terekam
       terbesar ≤ H) harus masih berada di level baru. Spike yang
       sudah turun kembali SEBELUM H tidak ditampilkan lagi (pola user
       v3.18.3: "jika deviasi meningkat di 1 hari dan trend besok nya
       mulai turun maka gak perlu dijadikan analisa"). v4.1.0: bila
       tanggal terakhir = H & saldo sistem 42.17 aktif, nilai titik H
       = basis tabel utama (SO_H − saldo sistem) — FP-4.
  (G4) AMANG — level ≥ ×2 baseline (RATIO_CUT) DAN jarak absolut
       level−baseline ≥ MIN_ABS_DELTA (5) agar pasangan malingdang
       (baseline 0,3 → level 1,0 = "×3,3") tidak dibisingkan noise.

  Sumber data: baris '3.DEVIASI' dari frame long append1 per pasangan
  (kb × kr × satn) — SAMA persis dengan yang ditampilkan popup Detail
  Deviasi (double-click radar) untuk tanggal < H, DAN identik dengan
  kolom Deviasi tabel utama di tanggal H lewat override saldo sistem
  42.17 (v4.1.0 — baris '1.SO' ikut terekam untuk formula Σ SO(H) −
  sistem), jadi angka radar & popup tak mungkin saling bertentangan
  (akar FP-1 lama: engine membangun deret sendiri dengan pengisian/
  penyelarasan berbeda → "Deviasi H 6.004" padahal popup menampilkan
  4; akar FP-4: titik H basis running-stock padahal popup 42.17).

Konstanta antarmuka (dipertahankan — view anomali_radar_view.py tak
perlu berubah): RATIO_CUT (legenda ambang) + detect_shift_anomalies(
data, h, saldo_sistem_map=None, saldo_sistem_mode="4217") → DataFrame
record: resto · barang · satuan · kb · kr ·
satn · tgl_shift · durasi · baseline · n_baseline · level · ratio ·
z · delta · dev_h · dev_h_tgl · in_qty · in_tgl · in_match · in_nomor
· in_nomor_po · bm_qty · bm_tgl · kategori (BARU v4.0.0 — utk filter
kategori lintas-tab Radar ↔ Deviasi GR/PCS) + shift_segment_text(rec,
fmt_num) (narasi label CEK 'Shift Deviasi' & kolom radar — port utuh
dari v3.18) + MEMO single-entry {(identitas frame, h, identitas map,
mode) → hasil} (port dari v3.18.1 — konsumen Radar + pivot Deviasi
GR + PCS memanggil dgn argumen SAMA per run → deteksi berat cukup
SEKALI; map kosong/None dinormalisasi None supaya pemanggil radar &
deviasi_view ber-map-kosong (objek {} berbeda) tetap BERBAGI memo).

Metrik (dipertahankan dari v3.18 — definisi sama, kini jujur):
  tgl_shift   = tanggal MULAI run naik-bersambung (Tanggal Kejadian)
  durasi      = jumlah tanggal terekam dalam run (hari di level baru)
  baseline    = median |dev| seluruh tanggal tercatat SEBELUM run
                (n_baseline = jumlahnya)
  level       = median |dev| hari-hari run (median pasca-shift)
  ratio       = level ÷ baseline (×N; baseline≈0 → ×∞)
  z           = (level − baseline) ÷ MAD baseline (∞ bila MAD=0)
  delta       = level − baseline
  dev_h       = |dev| tanggal terekam TERAKHIR ≤ H (nilai terkini,
                BUKAN akumulasi) · dev_h_tgl = tanggalnya — v4.1.0:
                bila tanggalnya = H & saldo sistem 42.17 aktif, nilainya
                = basis tabel utama (SO_H − saldo sistem, bukan
                running-stock '3.DEVIASI')
  IN-match    = total '4.IN' pasangan ±1 hari sekitar tgl_shift
                (in_qty, in_tgl, in_nomor IT/RI, in_nomor_po);
                cocok bila |in_qty − delta| ≤ 25% delta (cut-off input
                sistem) — else "kiriman tak menjelaskan seluruh
                lompatan" (amber di view).
  BM rekap    = total '5.BARANG MASUK' pasangan pada tgl_shift
                (pembanding fisik resto).

Verifikasi: 3 repro kasus user + 2 edge (run bolong tengah;
bulan-lalu tanggal negatif diabaikan) — lihat catatan commit v4.0.0.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from ..pipeline.helpers import (
    map_unique,
    norm_nama_barang_key,
    norm_nama_barang_key_series,
    norm_nama_resto_key,
    norm_nama_resto_key_series,
)

# v3.23.5 — AUDIT FIX 1-e#1: delegasi ke helper KANONIK (alias lokal
# menjaga nama pemanggilan lama — lihat catatan blok normalisasi di
# bawah).
_norm_barang = norm_nama_barang_key
_norm_resto = norm_nama_resto_key

# --- ambang (semua const — legenda view membaca RATIO_CUT) ---------------
RATIO_CUT = 2.0          # level ≥ ×2 baseline (intact v3.18)
MIN_BASELINE_DAYS = 3     # butuh ≥3 hari pra-shift utk median stabil
MIN_DAYS_AT_LEVEL = 2     # ≥2 hari BERSAMBUNG di level baru (G1)
STABLE_FRAC = 0.50        # band "di level baru": baseline + 50% jarak (G1)
JUMP_FRAC = 0.50          # lompatan 1-hari ≥ 50% jarak = MENDADAK (G2)
MIN_ABS_DELTA = 5.0       # jarak minimal absolut — anti noise (G4)
IN_MATCH_TOL = 0.25       # |in_qty − delta| ≤ 25% × delta → cocok

_RECORD_COLUMNS = [
    "resto", "barang", "satuan", "kb", "kr", "satn", "kategori",
    "tgl_shift", "durasi", "baseline", "n_baseline", "level",
    "ratio", "z", "delta", "dev_h", "dev_h_tgl",
    "in_qty", "in_tgl", "in_match", "in_nomor", "in_nomor_po",
    "bm_qty", "bm_tgl",
]

_JENIS_DEV = "3.DEVIASI"
_JENIS_IN = "4.IN"
_JENIS_BM = "5.BARANG MASUK"
_JENIS_SO = "1.SO"          # v4.1.0 — Σ SO per tanggal (basis override H)

# v4.1.0 — mode saldo sistem (mirror SharedSaldoSistemMode deviasi_view:
# "4217" default = peta folder '6. 42.17' menimpa; "pivot" = tanpa
# override — basis H engine mengikuti mode yang dilihat user di tabel).
_SS_MODE_4217 = "4217"


# ---------------------------------------------------------------------------
# helper statistik kecil (median/MAD — tanpa dependensi eksternal)
# ---------------------------------------------------------------------------
def _median(vals: list[float]) -> float:
    if not vals:
        return 0.0
    sv = sorted(vals)
    n = len(sv)
    return (sv[n // 2] if n % 2 else 0.5 * (sv[n // 2 - 1] + sv[n // 2]))


def _mad(vals: list[float], med: float | None = None) -> float:
    if not vals:
        return 0.0
    if med is None:
        med = _median(vals)
    return _median([abs(v - med) for v in vals])


# ---------------------------------------------------------------------------
# normalisasi kunci pasangan — v3.23.5 AUDIT FIX 1-e#1 (deep audit):
# _norm_barang/_norm_resto kini mendelegasi ke helpers.norm_nama_*_key
# KANONIK (import alias di blok atas). Mirror lokal lama (upper + rapat
# spasi saja) TIDAK dikanonikkan bentuk numerik ('100383.0' float via
# reader .xlsb → kunci beda dari '100383' pivot) → snapshot radar
# so/sistem/deviasi KOSONG + kategori masuk bucket "(Tanpa Kategori)"
# + CEK 'Shift Deviasi' MISS pasangan yang sama (kb engine ≠ kunci
# helpers di radar_engine._pair_series_maps / _pair_kategori_map /
# deviasi_engine lookup) — memecah paritas radar ↔ label CEK ↔ tabel
# utama utk kelas nama numerik (v3.16.0 E-1). Pipeline.helpers murni
# pandas — bebas siklus import.
# ---------------------------------------------------------------------------
def _norm_satuan(s) -> str:
    return str(s or "").strip().upper()


# v4.1.0 — normalisasi kunci peta saldo sistem 42.17 (konvensi join
# yang sama dgn lookup override deviasi_view._compute_pivot & popup
# baris H — keduanya via _norm_name_lalu/_norm_resto_lalu
# nominal_common, yang sejak v3.23.5 juga mendelegasi ke helpers
# kanonik — mirror tetap SATU konvensi). Pasangan yang dioverride
# tabel utama PASTI juga teroverride di titik H deret engine.
def _norm_ss_name(s) -> str:
    return _norm_barang(s)


def _norm_ss_resto(s) -> str:
    return _norm_resto(s)


# ---------------------------------------------------------------------------
# ekstraksi deret per pasangan dari frame long
# ---------------------------------------------------------------------------
def _pair_frames(df: pd.DataFrame):
    """{(kb, kr, satn): {"tgl": {tgl: |dev|}, "so": {tgl: Σ SO},
    "disp": {...}, "kategori": str, "in": {tgl: [qty, nomor, po]},
    "bm": {tgl: qty}}}.

    Hanya baris Tanggal ≥ 1 (baris bulan-lalu ber-tanggal negatif
    diabaikan — konvensi frame append1). v4.1.0 — baris '1.SO' ikut
    diekstrak (rec["so"] Σ per tanggal — basis override titik H
    abs(SO_H − saldo sistem 42.17), formula identik kolom Deviasi
    tabel utama/popup baris H). Pure pandas, thread-safe (dipanggil
    worker _refresh radar).

    v3.23.15 — PERF (zero-logic): loop per-baris 900k → FACTORIZE-
    VECTORIZE. Semantik diawetkan EKSAK (bukti test_perf_parity §1/§2
    — frozen reference):
    - kb/kr/sat via TWIN series (O nilai-uniq; paritas per-elemen
      dgn .map skalar yang dipakai versi lama);
    - pasangan → kode integer (3 factorize + kombinasi; urutan kunci
      `out` = kemunculan-pertama — factorize menjaga urutannya);
    - DEV: last-wins per (pasang, tgl) via segmen terurut-stable;
    - IN: Σ abs(v) via np.bincount (akumulasi BERURUTAN BARIS —
      bit-identik dgn `slot[0] +=` lama); daftar nomor/PO =
      ordered-dedup keep-first per (pasang, tgl) — urutan & isi slot
      identik; urutan kunci dict "in" = kemunculan-pertama tgl;
    - BM/SO: Σ per (pasang, tgl) via bincount (urutan penjumlahan
      identik jalur lama);
    - kategori = non-kosong PERTAMA per pasangan (mask + keep-first);
    - disp = baris pertama pasangan (raw br/rs, sat ternormal).
    """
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

    m = tnum.notna() & (tnum >= 1) & (jenis.isin(
        [_JENIS_DEV, _JENIS_IN, _JENIS_BM, _JENIS_SO]))
    if not bool(m.any()):
        return out

    # --- array subset (posisi baris termask — semua sejajar) ---------
    kb_s = norm_nama_barang_key_series(barang[m])
    kr_s = norm_nama_resto_key_series(resto[m])
    sat_s = map_unique(satuan[m], _norm_satuan)
    t_f = pd.to_numeric(tnum[m], errors="coerce").to_numpy(
        dtype="float64")
    v_f = nilai[m].to_numpy(dtype="float64")
    v0 = np.where(np.isnan(v_f), 0.0, v_f)     # v = float(v)/0.0 (jalur lama)
    j_arr = jenis[m].to_numpy(dtype=object)
    kb = kb_s.to_numpy(dtype=object)
    kr = kr_s.to_numpy(dtype=object)
    sat = sat_s.to_numpy(dtype=object)
    br = barang[m].to_numpy(dtype=object)
    rs = resto[m].to_numpy(dtype=object)
    nm = nomor[m].to_numpy(dtype=object)
    po = nomor_po[m].to_numpy(dtype=object)
    kat = kategori[m].to_numpy(dtype=object)

    # --- kode pasangan (kemunculan-pertama) ---------------------------
    kbc, kbu = pd.factorize(kb_s)
    krc, kru = pd.factorize(kr_s)
    stc, stu = pd.factorize(sat_s)
    nrk, nst = max(len(kru), 1), max(len(stu), 1)
    pid = (kbc.astype("int64") * nrk + krc) * nst + stc
    pc, pu = pd.factorize(pid)
    n_pairs = len(pu)
    if n_pairs == 0:
        return out
    puids = np.asarray(pu, dtype="int64")
    kb_codes = puids // (nrk * nst)
    rem_codes = puids % (nrk * nst)
    kr_codes = rem_codes // nst
    sat_codes = rem_codes % nst
    kbu_a = np.asarray(kbu, dtype=object)
    kru_a = np.asarray(kru, dtype=object)
    stu_a = np.asarray(stu, dtype=object)
    keys = [(kbu_a[kb_codes[c]], kru_a[kr_codes[c]], stu_a[sat_codes[c]])
            for c in range(n_pairs)]

    # --- baris pertama tiap pasangan (disp) + kategori non-kosong -----
    order = np.argsort(pc, kind="stable")
    spc = pc[order]
    seg_starts = np.nonzero(np.concatenate(
        ([True], spc[1:] != spc[:-1])))[0]
    first_rows = order[seg_starts]            # baris pertama per kode
    br_first = br[first_rows]
    rs_first = rs[first_rows]
    sat_first = sat[first_rows]

    kat_arr = np.full(n_pairs, "", dtype=object)
    kat_nonblank = kat != ""
    if kat_nonblank.any():
        idx = np.nonzero(kat_nonblank)[0]
        pcs = pc[idx]
        o2 = np.argsort(pcs, kind="stable")
        s2 = pcs[o2]
        st2 = np.nonzero(np.concatenate(
            ([True], s2[1:] != s2[:-1])))[0]
        kat_arr[s2[st2]] = kat[idx[o2[st2]]]

    # --- rakit rec (urutan kunci out = kode = kemunculan-pertama) -----
    recs = []
    for c in range(n_pairs):
        rec = {"tgl": {}, "so": {}, "disp": {
            "barang": br_first[c], "resto": rs_first[c],
            "satuan": sat_first[c]},
            "kategori": str(kat_arr[c]), "in": {}, "bm": {}}
        out[keys[c]] = rec
        recs.append(rec)

    t_i = t_f.astype("int64")                 # int(t) — trunc

    # --- DEV: last-wins per (pasang, tgl) -----------------------------
    mdev = j_arr == _JENIS_DEV
    if mdev.any():
        d_pc, d_t, d_v = pc[mdev], t_i[mdev], v0[mdev]
        tmax = int(d_t.max())
        gc, gu = pd.factorize(d_pc * (tmax + 1) + d_t)
        o = np.argsort(gc, kind="stable")     # baris per gid, urut asli
        sg = gc[o]
        starts = np.nonzero(np.concatenate(
            ([True], sg[1:] != sg[:-1])))[0]
        ends = np.concatenate((starts[1:], [len(sg)]))
        last_rows = o[ends - 1]
        pair_of = d_pc[o][starts]
        t_of = d_t[o][starts]
        val_of = np.abs(d_v[last_rows])
        for g in range(len(gu)):
            recs[pair_of[g]]["tgl"][int(t_of[g])] = float(val_of[g])

    # --- IN: slot [Σ|v|, nomor-urut-dedup, po-urut-dedup] -------------
    min_ = j_arr == _JENIS_IN
    if min_.any():
        i_pc, i_t, i_v = pc[min_], t_i[min_], v0[min_]
        i_nm, i_po = nm[min_], po[min_]
        keep = (i_v != 0) | (i_nm != "") | (i_po != "")
        if keep.any():
            k_pc, k_t, k_v = i_pc[keep], i_t[keep], i_v[keep]
            k_nm, k_po = i_nm[keep], i_po[keep]
            tmax = int(k_t.max())
            gc, gu = pd.factorize(k_pc * (tmax + 1) + k_t)
            sums = np.bincount(gc, weights=np.abs(k_v),
                               minlength=len(gu))
            # posisi KEMUNCULAN-PERTAMA per gid (argsort stable — bukan
            # posisi perubahan segmen: gid ter-interleave) → (pair, tgl)
            # per gid & urutan kunci dict "in" = kemunculan-pertama
            og = np.argsort(gc, kind="stable")
            sgc = gc[og]
            gstarts = np.nonzero(np.concatenate(
                ([True], sgc[1:] != sgc[:-1])))[0]
            first_pos = og[gstarts]
            pair_of, t_of = k_pc[first_pos], k_t[first_pos]
            nm_lists: dict = {}
            has_nm = k_nm != ""
            if has_nm.any():
                dedn = pd.DataFrame(
                    {"g": gc[has_nm], "n": k_nm[has_nm]}
                ).drop_duplicates(keep="first")
                for g, n in zip(dedn["g"].tolist(),
                               dedn["n"].tolist()):
                    nm_lists.setdefault(g, []).append(n)
            po_lists: dict = {}
            has_po = k_po != ""
            if has_po.any():
                dedp = pd.DataFrame(
                    {"g": gc[has_po], "p": k_po[has_po]}
                ).drop_duplicates(keep="first")
                for g, p in zip(dedp["g"].tolist(),
                               dedp["p"].tolist()):
                    po_lists.setdefault(g, []).append(p)
            for g in range(len(gu)):
                recs[pair_of[g]]["in"][int(t_of[g])] = [
                    float(sums[g]), nm_lists.get(g, []),
                    po_lists.get(g, [])]

    # --- BM / SO: Σ per (pasang, tgl) via bincount (urutan baris) -----
    for jkey, target, weights in ((_JENIS_BM, "bm", np.abs(v0)),
                                  (_JENIS_SO, "so", v0)):
        mj = j_arr == jkey
        if not mj.any():
            continue
        b_pc, b_t = pc[mj], t_i[mj]
        w = weights[mj]
        tmax = int(b_t.max())
        gc, gu = pd.factorize(b_pc * (tmax + 1) + b_t)
        sums = np.bincount(gc, weights=w, minlength=len(gu))
        # posisi kemunculan-pertama per gid (argsort stable — gid
        # ter-interleave; urutan kunci = kemunculan-pertama tgl)
        og = np.argsort(gc, kind="stable")
        sgc = gc[og]
        gstarts = np.nonzero(np.concatenate(
            ([True], sgc[1:] != sgc[:-1])))[0]
        first_pos = og[gstarts]
        pair_of, t_of = b_pc[first_pos], b_t[first_pos]
        for g in range(len(gu)):
            recs[pair_of[g]][target][int(t_of[g])] = float(sums[g])
    return out


# ---------------------------------------------------------------------------
# deteksi shift utk satu deret — 4 gerbong validasi (G1..G4)
# ---------------------------------------------------------------------------
def _detect_one(tgl_dev: dict[int, float], h: int) -> dict | None:
    """Kembalikan record shift AKTIF utk deret |dev| per tanggal, atau None.

    G1 run kontigu dari tanggal terakhir · G2 lompatan mendadak ·
    G3 aktif di tanggal terakhir · G4 ambang ratio+delta.
    """
    ds = sorted(t for t in tgl_dev if 1 <= t <= h)
    if len(ds) < MIN_BASELINE_DAYS + MIN_DAYS_AT_LEVEL:
        return None                      # data terlalu sedikit

    last = ds[-1]
    # kandidat run-start s: tanggal di mana run naik BERSAMBUNG s/d last
    # dimulai. Diuji dari yang paling AWAL yang memenuhi semua gerbong —
    # bila kandidat awal GAGAL (nilai tengah run di bawah band), kandidat
    # run-start BERIKUTNYA diuji: pasangan ber-multi-shift dilaporkan
    # dari run-start TERAKHIR yang lolos semua gerbong (run kontigu di
    # level final — v3.23.5 komentar diluruskan; perilaku tak berubah).
    for i in range(MIN_BASELINE_DAYS, len(ds) - MIN_DAYS_AT_LEVEL + 1):
        s = ds[i]
        pre = [tgl_dev[d] for d in ds[:i]]
        run = [tgl_dev[d] for d in ds[i:]]
        if len(run) < MIN_DAYS_AT_LEVEL:
            continue
        baseline = _median(pre)
        level = _median(run)
        delta = level - baseline
        # G4 — ambang (ratio & jarak absolut; baseline≈0 → butuh delta)
        if delta < MIN_ABS_DELTA:
            continue
        if baseline > 0 and level < RATIO_CUT * baseline:
            continue
        if baseline <= 0 and level < MIN_ABS_DELTA:
            continue                      # baseline nol: cukup delta floor
        # G1 — stabilitas bersambung: SEMUA hari run di band level baru
        band = baseline + STABLE_FRAC * delta
        if any(v < band for v in run):
            continue                      # ada hari turun → run putus
        # G2 — mendadak: lompatan 1-hari di tanggal shift signifikan
        jump = tgl_dev[s] - tgl_dev[ds[i - 1]]
        if jump < JUMP_FRAC * delta:
            continue                      # tangga kecil = growth bertahap
        # (run kontigu s/d last oleh konstruksi ds[i:] → G3 otomatis:
        #  nilai TERAKHIR run harus ≥ band — dicek eksplisit utk kejelasan)
        if tgl_dev[last] < band:
            continue                      # sudah turun sebelum H — tamat

        z = ((delta / _mad(pre, baseline)) if _mad(pre, baseline) > 0
             else float("inf"))
        ratio = (level / baseline) if baseline > 0 else float("inf")
        return {
            "tgl_shift": s,
            "durasi": len(run),
            "baseline": baseline,
            "n_baseline": len(pre),
            "level": level,
            "ratio": ratio,
            "z": z,
            "delta": delta,
            "dev_h": tgl_dev[last],
            "dev_h_tgl": last,
        }
    return None


# ---------------------------------------------------------------------------
# API — dipanggil anomali_radar_view._refresh (worker thread) +
# deviasi_view._compute_pivot (label CEK 'Shift Deviasi').
# MEMO single-entry v3.18.1 (port): {(identitas frame is, h, identitas
# map, mode) → hasil} — konsumen Radar + Deviasi GR + PCS memanggil dgn
# argumen SAMA per run → deteksi berat (scan per pasangan) cukup SEKALI;
# frame & map dipegang kuat oleh memo (dilepas saat entri baru menimpa —
# satu pasangan objek saja). Map kosong/None dinormalisasi None dulu
# supaya radar (map {} objek A) & deviasi_view (map {} objek B) tetap
# BERBAGI hasil saat tak ada data 42.17.
# ---------------------------------------------------------------------------
def detect_shift_anomalies(
        data: pd.DataFrame, h: int,
        saldo_sistem_map: dict | None = None,
        saldo_sistem_mode: str | None = "4217") -> pd.DataFrame:
    """Deteksi pasangan shift deviasi aktif dari frame long `data` s/d
    tanggal `h`. Return DataFrame kosong (kolom lengkap) bila tak ada /
    `h` tak valid. Pure — thread-safe.

    v4.1.0 — `saldo_sistem_map` (peta {(Nama Barang, NAMA RESTO): nilai}
    folder '6. 42.17' — snapshot ditarik user saat analisa) +
    `saldo_sistem_mode` ("4217" default / "pivot"): bila map non-kosong
    & mode "4217", TITIK H deret per pasangan diganti basis tabel utama
    abs(Σ '1.SO' tanggal H − saldo sistem) — formula PERSIS kolom
    Deviasi tab 📦/🧩 & popup baris H (FP-4: angka radar tak lagi
    bertentangan dgn popup saat saldo sistem 42.17 ≠ running-stock).
    Mode "pivot" / map kosong/None → titik H running-stock (perilaku
    v4.0.0 utuh — pemanggil lama/test tak berubah)."""
    try:
        _hk = int(h)
    except (TypeError, ValueError):
        return pd.DataFrame([], columns=_RECORD_COLUMNS)
    _ss = saldo_sistem_map if saldo_sistem_map else None
    _mode = _SS_MODE_4217 if saldo_sistem_mode is None \
        else str(saldo_sistem_mode)
    _m = _MEMO.get("e")
    if (_m is not None and _m[0] is data and _m[1] == _hk
            and _m[2] is _ss and _m[3] == _mode):
        return _m[4]
    out = _detect_impl(data, _hk, _ss, _mode)
    _MEMO["e"] = (data, _hk, _ss, _mode, out)
    return out


# v3.18.1 — single-entry memo detect_shift_anomalies (lihat docstring).
_MEMO: dict = {}


def _detect_impl(data: pd.DataFrame, h: int,
                 ss_map: dict | None = None,
                 ss_mode: str = _SS_MODE_4217) -> pd.DataFrame:
    rows: list[dict] = []
    if data is None or getattr(data, "empty", True):
        return pd.DataFrame(rows, columns=_RECORD_COLUMNS)

    # v4.1.0 — lookup peta saldo sistem 42.17 (kunci normalisasi MIRROR
    # deviasi_view._compute_pivot/_ss_lookup & deviasi_popup._ss_lookup:
    # _norm_ss_name + _norm_ss_resto — pasangan yang dioverride tabel
    # utama PASTI teroverride di deret engine; map dipegang penuh oleh
    # pemanggil, cukup dict items).
    ss_lookup: dict | None = None
    if ss_map and ss_mode == _SS_MODE_4217:
        ss_lookup = {
            f"{_norm_ss_name(b)}\x1f{_norm_ss_resto(r)}": v
            for (b, r), v in ss_map.items()
        }

    for (kb, kr, satn), p in _pair_frames(data).items():
        # v4.1.0 — OVERRIDE TITIK H (FP-4): pasangan ber-baris deviasi di
        # tanggal H & ber-entri saldo sistem 42.17 → nilai H = basis
        # tabel utama abs(SO_H − saldo sistem) — run G1/G3 & dev_h kini
        # menilai angka YANG DILIHAT USER di kolom Deviasi/popup, bukan
        # running-stock basi. Tanpa baris di H (deret tamat lebih awal /
        # pasangan tanpa entri peta) → nilai running-stock tetap.
        if ss_lookup is not None and h in p["tgl"]:
            _ss_v = ss_lookup.get(
                f"{_norm_ss_name(p['disp']['barang'])}\x1f"
                f"{_norm_ss_resto(p['disp']['resto'])}")
            if _ss_v is not None and not pd.isna(_ss_v):
                p["tgl"][h] = abs(p["so"].get(h, 0.0) - float(_ss_v))
        det = _detect_one(p["tgl"], h)
        if det is None:
            continue
        # --- IN ±1 hari sekitar tgl_shift (pembanding sebab) -----------
        s = det["tgl_shift"]
        in_rows = [(t, slot) for t, slot in p["in"].items()
                   if abs(t - s) <= 1]
        in_qty = in_tgl = in_nomor = in_nomor_po = None
        in_match = False
        if in_rows:
            in_tgl = min(t for t, _ in in_rows)      # tgl kiriman pertama
            in_qty = sum(slot[0] for _, slot in in_rows)
            in_match = abs(in_qty - det["delta"]) <= (
                IN_MATCH_TOL * det["delta"])
            nomors = [nm for _, slot in in_rows for nm in slot[1]]
            pos = [po for _, slot in in_rows for po in slot[2]]
            in_nomor = ", ".join(dict.fromkeys(nomors)) or None
            in_nomor_po = ", ".join(dict.fromkeys(pos)) or None
        # --- BM rekap tgl shift (pembanding fisik resto) ----------------
        bm_qty = p["bm"].get(s)
        rows.append({
            "resto": p["disp"]["resto"],
            "barang": p["disp"]["barang"],
            "satuan": p["disp"]["satuan"] or "-",
            "kb": kb, "kr": kr, "satn": satn,
            "kategori": p["kategori"],
            **det,
            "in_qty": in_qty, "in_tgl": in_tgl, "in_match": in_match,
            "in_nomor": in_nomor, "in_nomor_po": in_nomor_po,
            "bm_qty": bm_qty, "bm_tgl": (s if bm_qty is not None else None),
        })
    out = pd.DataFrame(rows, columns=_RECORD_COLUMNS)
    if out.empty:
        return out
    return out.sort_values(["ratio", "delta"], ascending=False,
                           kind="mergesort").reset_index(drop=True)


def shift_segment_text(rec: dict, fmt_num) -> str:
    """Segmen teks CEK/radar dari record hasil deteksi (fmt_num = callable
    format angka gaya Indonesia milik pemanggil — pola _fmt_num
    deviasi_view/radar; dipakai label CEK 'Shift Deviasi' & kolom radar
    supaya narasi IDENTIK di kedua tempat):
    'Level ×6,0 tgl 23 (224 → 1.343 · 3 hari · cocok IN 1.000)'."""
    ratio = rec.get("ratio")
    try:
        ratio = float(ratio)
    except (TypeError, ValueError):
        return ""
    if math.isnan(ratio):          # NaN — tanpa teks
        return ""
    if math.isinf(ratio):          # pembagi ~0 → rasio tak hingga
        ratio_txt = "×∞"
    else:
        ratio_txt = f"×{ratio:,.1f}".replace(",", "\u00a0").replace(
            ".", ",").replace("\u00a0", ".")
    base = fmt_num(rec.get("baseline"))
    lvl = fmt_num(rec.get("level"))
    dur = rec.get("durasi")
    tgl = rec.get("tgl_shift")
    seg = f"Level {ratio_txt} tgl {fmt_num(tgl) if tgl is not None else '?'}"
    if base and lvl:
        seg += f" ({base} → {lvl}"
        if dur:
            seg += f" · {int(dur)} hari"
        seg += ")"
    if rec.get("in_match") and rec.get("in_qty"):
        seg += f" · cocok IN {fmt_num(rec.get('in_qty'))}"
    return seg
