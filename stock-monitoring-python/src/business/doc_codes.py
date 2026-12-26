"""
doc_codes.py — Parsing kode dokumen IN + aturan "RI Balancing" (shared).

Struktur kode: PREFIKS.TAHUN.BULAN.NOMOR (mis. "PO.2026.08.00571",
"RI.2026.10.10354") — bulan 1-2 digit dibandingkan NUMERIK ("8" ==
"08"; di luar 1..12 → tidak cocok).

Dipakai bersama in_selisih_view (popup Rincian IN + Catatan Audit) dan
deviasi_view (CEK "RI Balancing"); in_selisih_view me-re-export nama
lama (_doc_code_str/_doc_period/_doc_month/_ri_balancing) demi
kompatibilitas test.

RI Balancing (v3.23.17 — klarifikasi user, menggantikan periode
bisnis 26→25 v3.9.24):
- Balancing = PERIODE Nomor PO BUKAN {bulan proses, bulan lalu}
  (user: "kondisinya harusnya jika Nomor PO PO.2026.11.26783 pada
  angka 11 itu bukan bulan ini atau bulan lalu ... Misal aku proses
  bulan ini dan nomor POnya PO.2026.12.02043 dan bulan lalu
  PO.2026.11.27838, yang memenuhi RI balancing adalah nomor PO
  PO.2026.09.27838").
- Bulan proses per-dokumen: Tanggal POSITIF (rekap berjalan) → bulan
  nomor RI-nya; Tanggal NEGATIF (dokumen bulan lalu) → bulan RI + 1;
  tanpa tanggal valid → fallback bulan RI-nya sendiri.
- Hanya dokumen ber-prefiks "RI." (PI = invoice pembelian, bukan
  balancing).
- Aturan lama 26→25 (RI tgl 26-31 menyeret bulan +1 ke periode)
  DIHAPUS bersama _ri_period_months (dead code) — PO bulan lalu
  (mis. PO.2026.11 saat proses Desember) salah-flag balancing oleh
  RI bertgl 26-31 (akar keluhan user).
"""
import re

import pandas as pd

# v3.16.0 — FIX (audit V3 U-13/M-2): kunci pasangan (barang, resto)
# dinormalisasi saat BUILD — drift ejaan lintas-file ('Air Mineral  600ML'
# vs 'AIR MINERAL 600ML' — kasus nyata T-1) tak lagi bikin lookup
# consumer (deviasi_view CEK, in_selisih Catatan Audit) me-miss senyap.
# Normalisasi idempoten pada nilai yang sudah kanonik.
from ..pipeline.helpers import (
    norm_nama_barang_key,
    norm_nama_barang_key_series,
    norm_nama_resto_key,
    norm_nama_resto_key_series,
)

# v3.9.19 — struktur kode dokumen: PREFIKS.TAHUN.BULAN.NOMOR
# (mis. "PO.2026.08.00571" / "RI.2026.10.10354" — 2026 tahun, 08/10
# bulan). FIX 35-c1: bulan boleh 1-2 digit ("RI.2026.8.10354" non-
# zero-pad dulu gagal pola → CEK senyap kosong) + validasi 1..12.
_DOC_CODE_RE = re.compile(r"^[A-Za-z]+\.(\d{4})\.(\d{1,2})\.")


def _doc_code_str(code) -> str:
    """Kode dokumen → teks aman (None/pd.NA/NaN → "")."""
    if code is None:
        return ""
    try:
        if pd.isna(code):
            return ""
    except (TypeError, ValueError):
        pass
    return str(code).strip()


def _doc_period(code):
    """FIX 35-c1 — (tahun, bulan) dari kode dokumen
    "PO.2026.08.00571" → (2026, 8); None bila pola tidak cocok /
    bulan di luar 1..12 ("RI.2026.13.1" → None). Bulan 1-2 digit
    dibandingkan NUMERIK (8 == 08)."""
    m = _DOC_CODE_RE.match(_doc_code_str(code))
    if not m:
        return None
    try:
        year = int(m.group(1))
        month = int(m.group(2))
    except ValueError:
        return None
    if not 1 <= month <= 12:
        return None
    return (year, month)


def _doc_month(code) -> "int | None":
    """Bulan dari kode dokumen PO.2026.08.00571 → 8; None bila pola
    tidak cocok / nilai kosong (FIX 35-c1: bulan 1-2 digit + sanity
    1..12 via _doc_period)."""
    period = _doc_period(code)
    return period[1] if period is not None else None


def _shift_period(y: int, m: int, delta: int):
    """v3.9.24 — geser (tahun, bulan) sebanyak delta bulan, year-aware
    (Des + 1 → Jan tahun depan; Jan − 1 → Des tahun lalu)."""
    idx = (y * 12) + (m - 1) + delta
    return (idx // 12, idx % 12 + 1)


def _day_of(tanggal):
    """v3.9.24 — tanggal dokumen (kolom Tanggal = HARI bulan; bulan-lalu
    NEGATIF, mis. -28 = tgl 28 bulan lalu) → hari absolut 1..31;
    None bila kosong/NaN/bukan angka/di luar 1..31 (→ fallback aturan
    lama). Float '20.0' / teks '24' diterima."""
    if tanggal is None:
        return None
    try:
        if pd.isna(tanggal):
            return None
    except (TypeError, ValueError):
        pass
    try:
        day = abs(int(float(tanggal)))
    except (TypeError, ValueError):
        return None
    return day if 1 <= day <= 31 else None


def _ri_balancing(nomor, nomor_po, tanggal=None) -> str:
    """v3.23.17 (klarifikasi user) — "RI Balancing" bila PERIODE Nomor
    PO BUKAN {bulan proses, bulan lalu}: contoh proses Desember 2026 —
    PO.2026.12 (bulan ini) & PO.2026.11 (bulan lalu) → BUKAN
    balancing; PO.2026.09 (bulan lebih lama) → "RI Balancing"
    (user: "kondisinya harusnya jika Nomor PO PO.2026.11.26783 pada
    angka 11 itu bukan bulan ini atau bulan lalu. Misal aku proses
    bulan ini dan nomor POnya PO.2026.12.02043 dan bulan lalu
    PO.2026.11.27838, yang memenuhi RI balancing adalah nomor PO
    PO.2026.09.27838").

    Bulan proses per-dokumen (kolom Tanggal = hari bulan; bulan-lalu
    NEGATIF):
    - Tanggal POSITIF (dokumen rekap berjalan) → bulan nomor RI-nya;
    - Tanggal NEGATIF (dokumen bulan lalu) → bulan nomor RI + 1
      (dokumen RI.2026.11 di proses Desember);
    - tanpa tanggal valid (None/NaN/invalid — panggilan 2-arg test
      lama §29/§30) → FALLBACK: bulan proses = bulan RI-nya sendiri
      (tebakan terbaik yang tersedia — PO bulan sama / sebulan sebelum
      RI dianggap normal, bukan balancing).

    Menggantikan aturan periode bisnis 26→25 v3.9.24 (RI tgl 26-31
    menyeret bulan +1 ke periode → PO bulan lalu, mis. PO.2026.11
    saat proses Desember, SALAH-FLAG balancing oleh RI bertgl 26-31
    Desember — akar keluhan user).

    Tetap hanya dokumen RI (prefiks "RI." — PI = invoice pembelian,
    bukan balancing); bulan 1-2 digit numerik ("8" == "08")."""
    n = _doc_code_str(nomor)
    if not n.upper().startswith("RI."):
        return ""
    p_ri = _doc_period(n)
    p_po = _doc_period(nomor_po)
    if p_ri is None or p_po is None:
        return ""
    # bulan proses per-dokumen: positif = bulan RI; negatif = +1 bulan
    ref = p_ri
    if _day_of(tanggal) is not None:
        try:
            if float(tanggal) < 0:
                ref = _shift_period(*p_ri, 1)
        except (TypeError, ValueError):
            pass
    return "RI Balancing" if p_po not in {ref, _shift_period(*ref, -1)} \
        else ""


def doc_prefix_pairs(in_detail: "pd.DataFrame | None",
                     prefix: str) -> set:
    """v3.23.60 — BUKTI KONTEKS DOKUMEN per pasangan (task §2/§3):
    set {(barang_norm, resto_norm)} pasangan yang punya ≥1 dokumen
    Nomor ber-awalan ``prefix`` (mis. "RI." / "IT.") di frame detail
    IN per-dokumen (seluruh sumber 42.05/32.24/99.01 — bulan berjalan
    LALU bulan lalu; bukti pasangan, TIDAK terikat tanggal baris).

    Dipakai keterangan_selisih: "Belum Terima Gis" hanya bila pasangan
    punya bukti dokumen RI. (task §2); dokumen IT. tidak otomatis
    dituduh "Belum Terima GIS" → diagnosis "Selisih Kiriman" (task
    §3). Kunci NORMALIZED kanonik (paritas ri_balancing_docs v3.16.0
    — drift ejaan lintas-file tak bikin lookup miss). Frame kosong /
    tanpa kolom Nomor → set kosong (tanpa bukti — jangan menuduh)."""
    out: set = set()
    if in_detail is None or getattr(in_detail, "empty", True):
        return out
    cols = set(getattr(in_detail, "columns", []))
    if not {"Nomor", "Nama Barang", "NAMA RESTO"} <= cols:
        return out
    pref = str(prefix).upper()
    d = in_detail[in_detail["Nomor"].notna()]
    if d.empty:
        return out
    for nomor, b, r in zip(d["Nomor"], d["Nama Barang"],
                           d["NAMA RESTO"]):
        n = _doc_code_str(nomor)
        if not n or not n.upper().startswith(pref):
            continue
        out.add((norm_nama_barang_key(str(b)),
                 norm_nama_resto_key(str(r))))
    return out


def ri_balancing_docs(in_detail: pd.DataFrame | None):
    """v3.9.23 — daftar dokumen IN "RI Balancing" per pasangan
    (Nama Barang, NAMA RESTO) dari frame detail IN per-dokumen.
    v3.23.17: kolom Tanggal baris ikut dipakai (bulan proses /
    bulan lalu — lihat _ri_balancing); frame tanpa kolom Tanggal →
    fallback bulan RI-nya sendiri.

    Return dict {(barang, resto): [nomor, ...]} — nomor dokumen RI
    ber-periode PO di luar {bulan proses, bulan lalu} (urut, unik). Frame in_detail
    berasal dari query_in: kolom NAMA RESTO · Nama Barang · Tanggal ·
    Value · Nomor · Nomor PO · SOURCE IN · JENIS (per dokumen × item —
    pemetaan Nomor↔Nomor PO BERSIH, tidak ter-campur seperti kolom
    gabungan di frame final). Dipakai:
    - deviasi_view → CEK "RI Balancing" kolom utama (pasangan
      ber-dokumen balancing TERFLAG);
    - in_selisih_view → Catatan Audit (nomor dokumen dituliskan).
    """
    out: dict = {}
    if in_detail is None or getattr(in_detail, "empty", True):
        return out
    cols = set(getattr(in_detail, "columns", []))
    if not {"Nomor", "Nomor PO", "Nama Barang", "NAMA RESTO"} <= cols:
        return out
    has_tgl = "Tanggal" in cols
    tgl_iter = (in_detail["Tanggal"] if has_tgl
                else [None] * len(in_detail))
    for nomor, nomor_po, b, r, t in zip(in_detail["Nomor"],
                                       in_detail["Nomor PO"],
                                       in_detail["Nama Barang"],
                                       in_detail["NAMA RESTO"],
                                       tgl_iter):
        if _ri_balancing(nomor, nomor_po, t) == "":
            continue
        # v3.16.0 — FIX (audit V3 U-13): kunci NORMALIZED (barang, resto)
        # — drift ejaan in_detail vs append1 tak lagi me-miss di consumer.
        key = (norm_nama_barang_key(str(b)),
               norm_nama_resto_key(str(r)))
        n = _doc_code_str(nomor)
        if n and n not in out.setdefault(key, []):
            out[key].append(n)
    return out


def duplicated_doc_numbers(in_detail: pd.DataFrame | None) -> dict:
    """v3.9.23 (poin B — catatan audit) — deteksi NOMOR DOBEL pada
    detail IN per dokumen: nomor dokumen sama muncul >1 baris untuk
    (Resto, Barang) PASANGAN YANG SAMA = input ganda (double-entry /
    sheet kembar — gejala RISK R2 audit 37-a: fn_9901 membaca semua
    sheet → IN terhitung 2×).

    Satu dokumen yang sah memuat >1 item berbeda TIDAK terflag
    (grouping per pasangan barang); begitu pula dokumen yang berisi
    item yang sama di resto lain. Return dict
    {(barang, resto): {nomor: jumlah_baris}} hanya utk pasangan yang
    punya nomor dobel.
    """
    out: dict = {}
    if in_detail is None or getattr(in_detail, "empty", True):
        return out
    cols = {"Nomor", "Nama Barang", "NAMA RESTO"}
    if not cols <= set(getattr(in_detail, "columns", [])):
        return out
    d = in_detail[in_detail["Nomor"].notna()].copy()
    if d.empty:
        return out
    d["_nomor"] = d["Nomor"].map(_doc_code_str)
    d = d[d["_nomor"].ne("")]
    if d.empty:
        return out
    # v3.16.0 — FIX (audit V3 M-2): groupby per kunci NORMALIZED —
    # baris kembar yang ejaannya drift ('gula  (V.20)' vs 'GULA (V.20)'
    # dalam SATU dokumen) dulu terhitung 2 grup terpisah → nomor dobel
    # lolos tak terflag; kunci out juga normalized (sinkron consumer).
    d["_b"] = norm_nama_barang_key_series(d["Nama Barang"])
    d["_r"] = norm_nama_resto_key_series(d["NAMA RESTO"])
    grp = d.groupby(["_b", "_r", "_nomor"],
                    dropna=False).size().reset_index(name="_n")
    dup = grp[grp["_n"] > 1]
    for b, r, nomor, n in zip(dup["_b"], dup["_r"],
                              dup["_nomor"], dup["_n"]):
        out.setdefault((b, r), {})[str(nomor)] = int(n)
    return out
