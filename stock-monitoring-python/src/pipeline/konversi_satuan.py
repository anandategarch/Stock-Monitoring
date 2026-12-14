"""
konversi_satuan.py — Peta konversi satuan per (Nama Barang × Satuan).

Mengubah qty PO (satuan besar, mis. karton) ke SATUAN TERKECIL agar
apple-to-apple dengan Selisih/Saldo di rantai IN (42.05/32.24/99.01).

Peta dibangun DI MEMORI dari baris IN hasil query_in (tanpa file master
excel — selalu segar mengikuti data transaksi). Sumber kolom: 42.05
('#Sat. Kirim' + 'Rasio Satuan' + '#Sat. Terkecil') dan 32.24 ('Satuan'
+ 'Rasio Satuan' + 'Satuan (Unit#1)'), dibakukan ke kolom standar
SATUAN DOK / RASIO SATUAN / SATUAN TERKECIL oleh resolve_konversi_kolom
(first-match kandidat nama, beda versi export Accurate ditoleransi).

v3.23.43 — FIX MAPPING 32.24 (task §1): kolom sumber satuan terkecil
export 32.24 yang benar adalah 'Satuan (Unit#1)' (label header ASLI
file — dulu mapping kandidat hanya '#Sat. Terkecil'/'Sat. Terkecil'
yang tidak pernah ada di export 32.24 real → terkecil hanya bisa
di-INFER dari baris rasio==1). 'Satuan (Unit#1)' kini kandidat UTAMA
KOL_TERKECIL utk sumber 3224; alias lama tetap fallback first-match.
Mapping 42.05 ('#Sat. Kirim'/'Rasio Satuan'/'#Sat. Terkecil') TIDAK
berubah (task §2 — sudah benar).

Aturan lookup (lookup_rasio):
1. exact (barang, satuan-PO) di peta → rasio;
2. satuan-PO == satuan terkecil barang → rasio implisit 1 (banyak barang
   tanpa baris satuan==terkecil di 42.05);
3. tidak ketemu → (None, terkecil) — pemanggil menampilkan qty as-is +
   penanda.

Kebijakan data: konflik (barang, satuan) → nilai PERTAMA menang + dihitung
utk log + pasangan dicatat di set "konflik" (v3.23.43 — konsumen
presentasi Satuan Besar/Rasio Satuan MEMBUANG pasangan meragukan tsb,
lookup_rasio PO Menunggu TIDAK berubah); rasio <= 0 / NaN dibuang;
terkecil dari '#Sat. Terkecil' (42.05) / 'Satuan (Unit#1)' (32.24 —
v3.23.43) menang, baris rasio == 1 menginferensi satuan dasar. Kunci =
(barang, satuan) — nama satuan sama ≠ rasio sama antar barang; rasio
pecahan ada.
"""
import pandas as pd

from .helpers import norm_nama_barang_key  # v3.11.35 — kunci kanonik paritas append1

# Nama kolom BAKU pada frame hasil fn_4205/fn_3224 (schema konsisten
# supaya concat query_in menyatukan kedua sumber; 99.01 tanpa kolom
# ini → NaN oleh concat sort=False — aman, #Prime.Qty sudah satuan dasar)
KOL_SATUAN_DOK = "SATUAN DOK"
KOL_RASIO = "RASIO SATUAN"
KOL_TERKECIL = "SATUAN TERKECIL"

# Kandidat nama kolom asli per sumber — beda versi export Accurate
# (file user: '#Sat. Kirim'; salinan lama workbook: 'Satuan') → resolusi
# defensive first-match, satu kolom saja supaya rename tidak tabrakan
_KANDIDAT_4205 = {
    KOL_SATUAN_DOK: ["#Sat. Kirim", "Satuan"],
    KOL_RASIO: ["Rasio Satuan"],
    KOL_TERKECIL: ["#Sat. Terkecil", "Sat. Terkecil"],
}
# v3.23.43 — KOL_TERKECIL 32.24: kandidat UTAMA = 'Satuan (Unit#1)'
# (header ASLI export 32.24 real — task §1); alias lama tetap fallback
# (first-match resolve — file versi lain tak putus).
_KANDIDAT_3224 = {
    KOL_SATUAN_DOK: ["Satuan"],
    KOL_RASIO: ["Rasio Satuan"],
    KOL_TERKECIL: ["Satuan (Unit#1)", "#Sat. Terkecil", "Sat. Terkecil"],
}


def resolve_konversi_kolom(prom_columns, sumber: str) -> dict:
    """{nama kolom BAKU: nama kolom ASLI di sheet} — first-match dari
    kandidat; kolom tak ada → tidak masuk dict (frame final diberi
    kolom NA oleh pemanggil supaya schema concat konsisten).

    v3.9.33 — AUDIT FIX (48-a): dict-comprehension lama menimpa nilai per
    kandidat → LAST-match menang ('Satuan' menimpa '#Sat. Kirim' bila
    keduanya ada — KONTRA janji first-match docstring ini). Loop
    eksplisit: kandidat PERTAMA yang ditemukan per kolom baku menang
    (break) — fallback kandidat kedua tetap terpakai bila utama absen
    (salinan lama workbook 'Satuan')."""
    kandidat = _KANDIDAT_4205 if sumber == "4205" else _KANDIDAT_3224
    cols = set(prom_columns) if prom_columns is not None else set()
    out: dict = {}
    for std, cands in kandidat.items():
        for c in cands:
            if c in cols:
                out[std] = c
                break  # first-match — kandidat berikutnya TIDAK menimpa
    return out


def _norm_sat(v) -> str:
    """Satuan → 'BOTOL' (strip + upper); None/NaN/blank → ''."""
    if v is None:
        return ""
    try:
        if pd.isna(v):
            return ""
    except (TypeError, ValueError):
        pass
    s = str(v).strip().upper()
    return "" if s in ("NAN", "NONE") else s


def build_konversi_map(in_df: "pd.DataFrame | None") -> dict:
    """Peta konversi dari frame gabungan IN (hasil query_in — kolom
    ekstra SATUAN DOK / RASIO SATUAN / SATUAN TERKECIL dari fn_4205 +
    fn_3224; kolom bulan-lalu ikut — makin banyak baris makin lengkap
    coverage pasangan (barang, satuan)).

    Return {"rasio": {(barang, satuan): float},
            "terkecil": {barang: satuan_upper},
            "konflik": {(barang, satuan), ...} — pasangan dgn rasio
            BEDA antar baris (v3.23.43 — rasio meragukan; konsumen
            presentasi membuangnya, kebijakan first-win utk lookup
            PO Menunggu TIDAK berubah),
            "n_rasio": int, "n_barang": int, "n_conflict": int}.

    Kebijakan konflik (barang, satuan sama, rasio beda — tidak pernah
    teramati di data real 42.05 tapi 32.24 bisa beda versi): nilai
    PERTAMA yang terlihat dipakai + dihitung utk log + pasangan
    masuk set "konflik"; rasio <= 0 / NaN dibuang. Terkecil: kolom
    '#Sat. Terkecil' (42.05) / 'Satuan (Unit#1)' (32.24 — v3.23.43)
    menang; baris rasio == 1 (satuan dokumen = satuan dasar) sebagai
    inferensi.
    """
    out = {"rasio": {}, "terkecil": {}, "konflik": set(), "n_rasio": 0,
           "n_barang": 0, "n_conflict": 0}
    if in_df is None or getattr(in_df, "empty", True):
        return out
    cols = set(getattr(in_df, "columns", []))
    if not {KOL_SATUAN_DOK, KOL_RASIO, "Nama Barang"} <= cols:
        return out

    n = len(in_df)
    sat = in_df[KOL_SATUAN_DOK].tolist()
    rasio = pd.to_numeric(in_df[KOL_RASIO], errors="coerce").tolist()
    terk = (in_df[KOL_TERKECIL].tolist() if KOL_TERKECIL in cols
            else [None] * n)
    # v3.16.0 — FIX (audit V3 E-8): normalisasi barang HANYA atas nilai
    # UNIK (factorize — pola _norm_pair_key_series helpers) — frame IN
    # real (32.24+42.05 ×2 periode + 9901) 10^4..10^5 baris mengulang
    # regex norm PER BARIS (~1-3 dtk Python murni per run); hasil
    # IDENTIK per-baris (norm murni per nilai + kode -1/NA dipetakan ke
    # norm(NaN) = sentinel — semantik loop lama dipertahankan).
    _codes, _uniques = in_df["Nama Barang"].factorize()
    _b_keys_unique = [norm_nama_barang_key(u) for u in _uniques.tolist()]
    _b_keys_unique.append(norm_nama_barang_key(float("nan")))  # kode -1
    b_keys = [_b_keys_unique[c] for c in _codes]
    # FIX S-2 (audit 1-e): inferensi terkecil (rasio==1, jalur 32.24 tanpa
    # kolom '#Sat. Terkecil') DITUNDA ke pass-2 — lihat catatan di bawah.
    _infer_terkecil: dict = {}
    for i in range(n):
        # v3.11.35 — kunci barang DINORMALISASI kanonik (UPPER + rapat-
        # spasi) paritas append1.py + fn_audit._po_menunggu_pairs (v3.11.34).
        # Sebelumnya cuma .strip() → mismatch saat PO case/whitespace
        # beda dari IN → lookup_rasio miss → PO Menunggu tak terkonversi.
        # (v3.16.0 E-8: nilai pre-computed via factorize — lihat atas.)
        b = b_keys[i]
        if not b:
            continue
        s = _norm_sat(sat[i])
        r = rasio[i]
        if not s or r is None or pd.isna(r) or float(r) <= 0:
            continue
        key = (b, s)
        prev = out["rasio"].get(key)
        if prev is None:
            out["rasio"][key] = float(r)
        elif abs(prev - float(r)) > 1e-9:
            # v3.23.43 — pasangan rasio BEDA antar baris dicatat di set
            # "konflik" (rasio meragukan — jangan ditebak; konsumen
            # presentasi Satuan Besar/Rasio Satuan membuangnya).
            out["n_conflict"] += 1
            out["konflik"].add(key)
        t = _norm_sat(terk[i])
        if t:
            out["terkecil"].setdefault(b, t)
        elif float(r) == 1.0:
            # satuan dokumen == satuan dasar (baris rasio 1) — INFERENSI,
            # prioritas DI BAWAH kolom '#Sat. Terkecil' (pass-2 di bawah)
            _infer_terkecil.setdefault(b, s)
    # FIX S-2 (audit 1-e): prioritas satuan terkecil pernah TERBALIK —
    # setdefault SATU pass membuat baris PERTAMA menang: baris 32.24
    # (tanpa kolom '#Sat. Terkecil') yang muncul lebih dulu di concat
    # query_in menutup nilai kolom '#Sat. Terkecil' 42.05 yang
    # otoritatif — MELANGGAR kebijakan docstring ini ("kolom '#Sat.
    # Terkecil' (42.05) menang; baris rasio == 1 … sebagai inferensi").
    # Dua pass: pass-1 (loop atas) = nilai kolom eksplisit; pass-2 =
    # inferensi rasio==1 HANYA mengisi barang tanpa nilai eksplisit.
    for _b, _s in _infer_terkecil.items():
        out["terkecil"].setdefault(_b, _s)
    out["n_rasio"] = len(out["rasio"])
    out["n_barang"] = len({b for b, _ in out["rasio"]})
    return out


def lookup_rasio(kmap: "dict | None", barang, satuan) -> tuple:
    """(rasio | None, satuan_terkecil | None) utk (barang, satuan PO).

    1. exact (barang, sat-upper) di peta → rasio;
    2. sat == terkecil barang → 1.0 (aturan implisit);
    3. tak ketemu → (None, terkecil) — pemanggil pakai fallback
       qty as-is + penanda.
    """
    if not kmap or barang is None or satuan is None:
        return None, None
    # v3.11.35 — idempotent normalize (aman bila pemanggil sudah
    # norm_nama_barang_key — fn_audit._po_menunggu_pairs demikian).
    b = norm_nama_barang_key(barang)
    s = _norm_sat(satuan)
    if not b or not s:
        return None, None
    terk = kmap.get("terkecil", {}).get(b)
    rasio = kmap.get("rasio", {}).get((b, s))
    if rasio is None and terk is not None and s == terk:
        rasio = 1.0
    return rasio, terk
