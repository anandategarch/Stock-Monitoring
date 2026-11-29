"""
anomali_shift.py — Engine deteksi 🚨 SHIFT DEVIASI (v4.0.0 — REDESIGN
AKURASI: dua false positive user diperbaiki total).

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
       mulai turun maka gak perlu dijadikan analisa").
  (G4) AMANG — level ≥ ×2 baseline (RATIO_CUT) DAN jarak absolut
       level−baseline ≥ MIN_ABS_DELTA (5) agar pasangan malingdang
       (baseline 0,3 → level 1,0 = "×3,3") tidak dibisingkan noise.

  Sumber data: baris '3.DEVIASI' dari frame long append1 per pasangan
  (kb × kr × satn) — SAMA persis dengan yang ditampilkan popup Detail
  Deviasi (double-click radar), jadi angka radar & popup tak mungkin
  saling bertentangan (akar FP-1 lama: engine membangun deret sendiri
  dengan pengisian/penyelarasan berbeda → "Deviasi H 6.004" padahal
  popup menampilkan 4).

Konstanta antarmuka (dipertahankan — view anomali_radar_view.py tak
perlu berubah): RATIO_CUT (legenda ambang) + detect_shift_anomalies(
data, h) → DataFrame record: resto · barang · satuan · kb · kr ·
satn · tgl_shift · durasi · baseline · n_baseline · level · ratio ·
z · delta · dev_h · dev_h_tgl · in_qty · in_tgl · in_match · in_nomor
· in_nomor_po · bm_qty · bm_tgl · kategori (BARU v4.0.0 — utk filter
kategori lintas-tab Radar ↔ Deviasi GR/PCS) + shift_segment_text(rec,
fmt_num) (narasi label CEK 'Shift Deviasi' & kolom radar — port utuh
dari v3.18) + MEMO single-entry {(identitas frame, h) → hasil} (port
dari v3.18.1 — konsumen Radar + pivot Deviasi GR + PCS memanggil dgn
(data, H) SAMA per run → deteksi berat cukup SEKALI).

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
                BUKAN akumulasi) · dev_h_tgl = tanggalnya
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

import pandas as pd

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
# normalisasi kunci pasangan (mirror helpers.norm_nama_*_key — definisi
# lokal agar modul tetap bisa diuji berdiri-sendiri saat diimpor test)
# ---------------------------------------------------------------------------
def _norm_key(s) -> str:
    return " ".join(str(s or "").upper().split())


def _norm_barang(s) -> str:
    return _norm_key(s)


def _norm_resto(s) -> str:
    return _norm_key(s)


def _norm_satuan(s) -> str:
    return str(s or "").strip().upper()


# ---------------------------------------------------------------------------
# ekstraksi deret per pasangan dari frame long
# ---------------------------------------------------------------------------
def _pair_frames(df: pd.DataFrame):
    """{(kb, kr, satn): {"tgl": {tgl: |dev|}, "disp": {...}, "kategori": str,
    "in": {tgl: [qty, nomor, po]}, "bm": {tgl: qty}}}.

    Hanya baris Tanggal ≥ 1 (baris bulan-lalu ber-tanggal negatif
    diabaikan — konvensi frame append1). Pure pandas, thread-safe
    (dipanggil worker _refresh radar).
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

    kb_s = barang.map(_norm_barang)
    kr_s = resto.map(_norm_resto)
    sat_s = satuan.map(_norm_satuan)

    m = tnum.notna() & (tnum >= 1) & (jenis.isin(
        [_JENIS_DEV, _JENIS_IN, _JENIS_BM]))
    if not bool(m.any()):
        return out

    for kb, kr, sat, j, t, v, nm, po, kat, br, rs in zip(
            kb_s[m].tolist(), kr_s[m].tolist(), sat_s[m].tolist(),
            jenis[m].tolist(), tnum[m].tolist(), nilai[m].tolist(),
            nomor[m].tolist(), nomor_po[m].tolist(), kategori[m].tolist(),
            barang[m].tolist(), resto[m].tolist()):
        key = (kb, kr, sat)
        rec = out.setdefault(key, {
            "tgl": {}, "disp": {"barang": br, "resto": rs,
                                 "satuan": sat},
            "kategori": "", "in": {}, "bm": {},
        })
        t = int(t)
        v = float(v) if pd.notna(v) else 0.0
        if j == _JENIS_DEV:
            rec["tgl"][t] = abs(v)          # analisa MAGNITUD (naik/level)
        elif j == _JENIS_IN:
            if v or nm or po:
                slot = rec["in"].setdefault(t, [0.0, [], []])
                slot[0] += abs(v)
                if nm and nm not in slot[1]:
                    slot[1].append(nm)
                if po and po not in slot[2]:
                    slot[2].append(po)
        elif j == _JENIS_BM:
            rec["bm"][t] = rec["bm"].get(t, 0.0) + abs(v)
        if kat and not rec["kategori"]:
            rec["kategori"] = str(kat)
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
    # pasangan ber-2 shift berurut dilaporkan dari lompatan pertama.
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
# MEMO single-entry v3.18.1 (port): {(identitas frame is, h) → hasil} —
# konsumen Radar + Deviasi GR + PCS memanggil dgn (data, H) SAMA per run
# → deteksi berat (scan per pasangan) cukup SEKALI; frame dipegang kuat
# oleh memo (dilepas saat entri baru menimpa — satu frame saja).
# ---------------------------------------------------------------------------
def detect_shift_anomalies(data: pd.DataFrame, h: int) -> pd.DataFrame:
    """Deteksi pasangan shift deviasi aktif dari frame long `data` s/d
    tanggal `h`. Return DataFrame kosong (kolom lengkap) bila tak ada /
    `h` tak valid. Pure — thread-safe."""
    try:
        _hk = int(h)
    except (TypeError, ValueError):
        return pd.DataFrame([], columns=_RECORD_COLUMNS)
    _m = _MEMO.get("e")
    if _m is not None and _m[0] is data and _m[1] == _hk:
        return _m[2]
    out = _detect_impl(data, _hk)
    _MEMO["e"] = (data, _hk, out)
    return out


# v3.18.1 — single-entry memo detect_shift_anomalies (lihat docstring).
_MEMO: dict = {}


def _detect_impl(data: pd.DataFrame, h: int) -> pd.DataFrame:
    rows: list[dict] = []
    if data is None or getattr(data, "empty", True):
        return pd.DataFrame(rows, columns=_RECORD_COLUMNS)

    for (kb, kr, satn), p in _pair_frames(data).items():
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
