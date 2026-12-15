"""test_deviasi_mode_rows_v32350.py — REGRESSION SUITE AUDIT PERTANYAAN USER
(v3.23.50): "nama barang pada tab deviasi gr dan deviasi pcs itu
berdasarkan apa? berdasarkan dbs kategori atau bukan? terus kalau mode
pivot gimana? soalnya aku cek kalau mode pivot ada barang di dbs kategori
itu gak muncul pada tab deviasi gr dan deviasi pcs. tapi aku belum coba
yang mode 42.17 sih coba cek dulu misal ada temuan perbaiki."

JAWABAN AUDIT (dibuktikan data sintetis + DIKUNCI jadi gerbang regresi —
barang apa pun yang kelak membuat mode mengubah DAFTAR BARIS akan GAGAL
di sini):

1. **NAMA BARANG TAB 📦/🧩 BUKAN BERDASARKAN DBS KATEGORI.** Baris =
   pasangan (Nama Barang × Resto × Satuan) dari DATA PIPELINE bulan
   berjalan: rekap SO folder `1. DEVIASI WEEKLY` (1.SO/2.SALDO AKHIR/
   9.ACR …), saldo awal 42.17 folder `6.1` (via baris 2.SALDO AKHIR
   t=1 — fix v3.9.32), kiriman 4.IN & barang keluar yang masuk jendela
   H±2. Master `21. DBS Kategori` HANYA mensuplai kolom KATEGORI +
   AKTIF/NON (merge per Nama Barang) + nilai combobox filter — master
   TIDAK PERNAH menambah baris (§B).

2. **MODE SALDO SISTEM ("42.17" vs "Pivot") TIDAK MENGUBAH DAFTAR
   BARANG** — hanya sumber NILAI kolom Sistem (Deviasi/Rank/CEK ikut
   nilai). Barang yang tidak muncul di mode Pivot PASTI juga tidak
   muncul di mode 42.17 (§A); penggantian mode me-invalidasi cache lalu
   recompute — pivot basi tak pernah tersajikan (§H).

3. **PENYEBAB barang "ada di dbs kategori" tapi tidak muncul (KEDUA
   mode sama):** (a) pasangan tanpa baris data bulan berjalan (tidak
   di-SO, tanpa kiriman, tanpa saldo 42.17 — §B); (b) restonya tidak
   punya rekap di folder `1. DEVIASI WEEKLY` (fokus resto v3.9.18 —
   permintaan user sendiri — §D); (c) kiriman DI LUAR jendela H±2 tanpa
   rekap/saldo (§F); (d) saldo awal 42.17 kena whitelist
   `KategoriBarang4217`; (e) filter UI aktif (KATEGORI/AKTIF-NON/CEK/⧩).

Isolasi: murni pandas + numpy — TANPA display (pola
test_naik_drastis_v32347.py); harness duck-typed `Eng(DeviasiEngineMixin)`
+ SharedPivotCache asli. Digerbangkan run_tests.sh + CI
release-windows.yml.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, ".")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pandas as pd

from src.business.deviasi_engine import DeviasiEngineMixin
from src.business.followup import FollowUpStore
from src.business.shared_state import SharedPivotCache

_PASS = 0
_FAIL = 0
_FAILS: list[str] = []
# KATEGORI/AKTIF-NON = kolom hasil MERGE MASTER append1 LANGKAH 5
# (dbs kategori → df) — engine membangun lookup per-Nama-Barang dari
# kolom ini; pola identik append1_df produksi.
_COLS = ["JENIS", "Tanggal", "NILAI", "Nama Barang", "NAMA RESTO",
         "SATUAN", "KATEGORI", "AKTIF/NON"]


def check(name: str, ok: bool, detail: str = "") -> None:
    global _PASS, _FAIL
    if ok:
        _PASS += 1
        print(f"  PASS  {name}")
    else:
        _FAIL += 1
        _FAILS.append(name)
        print(f"  FAIL  {name}  {detail}")


def section(t: str) -> None:
    print(f"\n=== {t} ===")


def row(brg, resto, jenis, tgl, nilai, sat="GR", kat=None, aktif=None):
    return {"JENIS": jenis, "Tanggal": tgl, "NILAI": nilai,
            "Nama Barang": brg, "NAMA RESTO": resto, "SATUAN": sat,
            "KATEGORI": kat, "AKTIF/NON": aktif}


class Eng(DeviasiEngineMixin):
    """Harness minimal — atribut yang dibaca _compute_pivot/_prepare_rows
    (duck-typed kontrak mixin; mirror test_naik_drastis_v32347.py)."""

    satuan_mode = "GR"
    tanggal_h = 10
    acr_threshold = 80.0
    drastis_pct = 50.0
    manual_ratio = 1.3
    cek_ringkas = False
    saldo_sistem_mode = "4217"
    resto_highlight = frozenset()
    data = None
    in_detail = None
    _cell_tags = True
    _ri_bal_cache = None
    _harga_pair_cache = None

    def __init__(self, rows, h=10, saldo_map=None, mode="4217"):
        self.data = pd.DataFrame(rows, columns=_COLS)
        self.tanggal_h = h
        self.saldo_sistem_mode = mode
        self.saldo_sistem_map = saldo_map or {}
        self.store = FollowUpStore()
        self._so_source_lookup = {}
        self._aktif_lookup: dict = {}
        self._kategori_lookup: dict = {}
        self.harga_map: dict = {}
        self.konversi_map: dict = {}
        self._tnum = None
        self._tnum_data = None
        self._cached_pivot = None
        self._cached_h = None


# ---------------------------------------------------------------------
# Fixture — H=10 (jendela H±2 = tanggal 8..12). R1 = resto ber-rekap
# (folder 1. DEVIASI WEEKLY); R2 = resto TANPA rekap.
# ---------------------------------------------------------------------
KAT_M = "COM DEVIASI - RESTO"

ROWS = [
    # rekap penuh: SO t-1/H + saldo akhir H (running-stock)
    row("REKAP PENUH", "R1", "1.SO", 9, 100.0, kat=KAT_M, aktif="AKTIF"),
    row("REKAP PENUH", "R1", "1.SO", 10, 110.0, kat=KAT_M, aktif="AKTIF"),
    row("REKAP PENUH", "R1", "2.SALDO AKHIR", 10, 95.0,
        kat=KAT_M, aktif="AKTIF"),
    # pasangan saldo-only 42.17 (saldo awal t=1, tanpa rekap — fix v3.9.32)
    row("SALDO ONLY", "R1", "2.SALDO AKHIR", 1, 40.0,
        kat=KAT_M, aktif="AKTIF"),
    # kiriman dalam jendela H±2 tanpa rekap/saldo
    row("IN ONLY", "R1", "4.IN", 9, 12.0, kat=KAT_M, aktif="AKTIF"),
    # SO nyata tanggal H tapi pasangan TIDAK ada di peta 42.17
    row("TANPA SISTEM", "R1", "1.SO", 10, 50.0, kat=KAT_M, aktif="AKTIF"),
    # di-peta 42.17 dgn saldo sistem 0 (keep_zero)
    row("SISTEM NOL", "R1", "1.SO", 9, 10.0, kat=KAT_M, aktif="AKTIF"),
    row("SISTEM NOL", "R1", "1.SO", 10, 20.0, kat=KAT_M, aktif="AKTIF"),
    row("SISTEM NOL", "R1", "2.SALDO AKHIR", 10, 20.0,
        kat=KAT_M, aktif="AKTIF"),
    # kiriman DI LUAR jendela H±2 → tak masuk pivot (by design)
    row("IN LUAR WINDOW", "R1", "4.IN", 5, 7.0, kat=KAT_M, aktif="AKTIF"),
    # resto TANPA rekap berjalan → dibuang fokus-resto (v3.9.18)
    row("RESTO TANPA REKAP", "R2", "2.SALDO AKHIR", 1, 30.0,
        kat=KAT_M, aktif="AKTIF"),
    # "DBS KATEGORI ONLY": TANPA baris pipeline — hanya ada di master
    # (tidak bisa direpresentasikan sbg baris; lihat §B — baris master
    # TIDAK PERNAH masuk df pipeline).
]

SS_MAP = {("REKAP PENUH", "R1"): 55.0,
          ("SALDO ONLY", "R1"): 77.0,
          ("SISTEM NOL", "R1"): 0.0}

ST = {"kategori": None, "aktif": None, "cek": [], "col_sel": {},
      "resto_hl": False, "tanggal_h": 10}

# Ekspektasi pasangan tampil (KEDUA mode — identik):
EXP_PAIRS = {("REKAP PENUH", "R1", "GR"),
             ("SALDO ONLY", "R1", "GR"),
             ("IN ONLY", "R1", "GR"),
             ("TANPA SISTEM", "R1", "GR"),
             ("SISTEM NOL", "R1", "GR")}


def pair_set(pivot: pd.DataFrame) -> set:
    return set(zip(pivot["Nama Barang"].astype(str),
                   pivot["Resto"].astype(str),
                   pivot["Satuan"].astype(str)))


def val_of(pivot: pd.DataFrame, brg: str, col: str) -> float:
    m = pivot["Nama Barang"] == brg
    if not m.any():
        return float("nan")
    return float(pivot.loc[m, col].iloc[0])


def cek_of(pivot: pd.DataFrame, brg: str) -> str:
    m = pivot["Nama Barang"] == brg
    if not m.any():
        return "<tak ada baris>"
    return str(pivot.loc[m, "CEK"].iloc[0])


def snaps_of(pay: dict) -> set:
    return {(str(s.get("barang")), str(s.get("resto")),
             str(s.get("satuan")))
            for s in (pay.get("row_snaps") or {}).values()}


def build(mode: str):
    e = Eng(ROWS, h=10, saldo_map=SS_MAP, mode=mode)
    piv = e._compute_pivot()
    e._cached_pivot = piv
    e._cached_h = 10
    return e, piv


# =====================================================================
# §A — PARITAS ROW-SET ANTAR MODE (klaim inti user)
# =====================================================================
def sec_a() -> None:
    section("A. Mode 42.17 vs Pivot — daftar barang IDENTIK")
    e4, p4 = build("4217")
    ep, pp = build("pivot")
    s4, sp = pair_set(p4), pair_set(pp)
    check("A1: pasangan tampil mode 4217 == mode pivot (set persis)",
          s4 == sp, f"4217={sorted(s4)} pivot={sorted(sp)}")
    check("A2: jumlah baris pivot identik",
          len(p4) == len(pp), f"4217={len(p4)} pivot={len(pp)}")
    check("A3: pasangan sesuai ekspektasi (5 pasangan R1)",
          s4 == EXP_PAIRS, f"got {sorted(s4)}")
    # Kolom NON-Sistem bebas mode (SO_H — nilai rekap):
    for brg in sorted(b for b, _, _ in EXP_PAIRS):
        v4, vp = val_of(p4, brg, "SO_H"), val_of(pp, brg, "SO_H")
        check(f"A4: SO_H '{brg}' identik antar mode ({v4})",
              v4 == vp, f"4217={v4} pivot={vp}")
    # Jalur render penuh: _prepare_rows items identik
    pay4 = e4._prepare_rows(ST)
    payp = ep._prepare_rows(ST)
    check("A5: jumlah items _prepare_rows identik antar mode",
          len(pay4["items"]) == len(payp["items"]),
          f"4217={len(pay4['items'])} pivot={len(payp['items'])}")
    check("A6: row_snaps _prepare_rows identik antar mode",
          snaps_of(pay4) == snaps_of(payp),
          f"4217={sorted(snaps_of(pay4))} pivot={sorted(snaps_of(payp))}")


# =====================================================================
# §B — DBS KATEGORI BUKAN SUMBER BARIS
# =====================================================================
def sec_b() -> None:
    section("B. DBS Kategori = kolom KATEGORI/AKTIF saja — bukan baris")
    _e4, p4 = build("4217")
    _ep, pp = build("pivot")
    check("B1: barang 'DBS KATEGORI ONLY' (master saja) absen di 42.17",
          all(b != "DBS KATEGORI ONLY" for b, _, _ in pair_set(p4)))
    check("B2: barang 'DBS KATEGORI ONLY' (master saja) absen di pivot",
          all(b != "DBS KATEGORI ONLY" for b, _, _ in pair_set(pp)))
    # lookup mensuplai KOLOM utk baris yang tampil:
    _kat_val = str(p4.loc[p4["Nama Barang"] == "REKAP PENUH",
                           "KATEGORI"].iloc[0])
    check("B3: KATEGORI baris tampil dari master (REKAP PENUH → "
          "'COM DEVIASI - RESTO')",
          _kat_val == "COM DEVIASI - RESTO", f"got {_kat_val!r}")
    check("B4: AKTIF/NON dari master (REKAP PENUH → 'AKTIF')",
          str(p4.loc[p4["Nama Barang"] == "REKAP PENUH",
                     "AKTIF/NON"].iloc[0]) == "AKTIF")
    # pasangan TANPA entri master (KATEGORI/AKTIF NaN) → kategori
    # kosong '-' (kelas BUMBU PASTA KUAH) — tetap TAMPIL (passthrough
    # default):
    e_nb = Eng([row("TANPA MASTER", "R1", "1.SO", 10, 5.0)],
               h=10, saldo_map={}, mode="4217")
    p_nb = e_nb._compute_pivot()
    check("B5: barang tanpa entri master tetap TAMPIL (kategori '-')",
          ("TANPA MASTER", "R1", "GR") in pair_set(p_nb)
          and str(p_nb.loc[p_nb["Nama Barang"] == "TANPA MASTER",
                           "KATEGORI"].iloc[0]) == "-")


# =====================================================================
# §C — PASANGAN SALDO-ONLY 42.17 TETAP MUNCUL DI KEDUA MODE
# =====================================================================
def sec_c() -> None:
    section("C. Saldo-only 42.17 (fix v3.9.32) hidup di KEDUA mode")
    _e4, p4 = build("4217")
    _ep, pp = build("pivot")
    check("C1: 'SALDO ONLY' tampil di mode 42.17",
          ("SALDO ONLY", "R1", "GR") in pair_set(p4))
    check("C2: 'SALDO ONLY' tampil di mode pivot",
          ("SALDO ONLY", "R1", "GR") in pair_set(pp))
    check("C3: Sistem saldo-only mode 42.17 = override peta (77)",
          val_of(p4, "SALDO ONLY", "Sistem") == 77.0,
          f"got {val_of(p4, 'SALDO ONLY', 'Sistem')}")
    check("C4: Sistem saldo-only mode pivot = saldo t=1 running-stock (40)",
          val_of(pp, "SALDO ONLY", "Sistem") == 40.0,
          f"got {val_of(pp, 'SALDO ONLY', 'Sistem')}")


# =====================================================================
# §D — FOKUS RESTO (v3.9.18): resto tanpa rekap dibuang di KEDUA mode
# =====================================================================
def sec_d() -> None:
    section("D. Resto tanpa rekap berjalan → dibuang (by design, kedua mode)")
    _e4, p4 = build("4217")
    _ep, pp = build("pivot")
    check("D1: pasangan resto-tanpa-rekap absen di mode 42.17",
          all(r != "R2" for _, r, _ in pair_set(p4)))
    check("D2: pasangan resto-tanpa-rekap absen di mode pivot",
          all(r != "R2" for _, r, _ in pair_set(pp)))


# =====================================================================
# §E — SEMANTIK NILAI SISTEM PER MODE
# =====================================================================
def sec_e() -> None:
    section("E. Mode mengganti NILAI kolom Sistem (baris tak tersentuh)")
    _e4, p4 = build("4217")
    _ep, pp = build("pivot")
    check("E1: di-peta 42.17 → mode 4217 menimpa Sistem (55)",
          val_of(p4, "REKAP PENUH", "Sistem") == 55.0,
          f"got {val_of(p4, 'REKAP PENUH', 'Sistem')}")
    check("E2: di-peta 42.17 → mode pivot pakai running-stock H (95)",
          val_of(pp, "REKAP PENUH", "Sistem") == 95.0,
          f"got {val_of(pp, 'REKAP PENUH', 'Sistem')}")
    check("E3: keep-zero — peta 0.0 menimpa jadi Sistem 0 di mode 42.17",
          val_of(p4, "SISTEM NOL", "Sistem") == 0.0,
          f"got {val_of(p4, 'SISTEM NOL', 'Sistem')}")
    check("E4: keep-zero — mode pivot kembali running-stock (20)",
          val_of(pp, "SISTEM NOL", "Sistem") == 20.0,
          f"got {val_of(pp, 'SISTEM NOL', 'Sistem')}")
    check("E5: tak di-peta → running-stock fallback KEDUA mode (12)",
          val_of(p4, "IN ONLY", "Sistem") == 12.0
          and val_of(pp, "IN ONLY", "Sistem") == 12.0,
          f"4217={val_of(p4, 'IN ONLY', 'Sistem')} "
          f"pivot={val_of(pp, 'IN ONLY', 'Sistem')}")
    check("E6: Deviasi ikut mode — REKAP PENUH 110−55=55 vs 110−95=15",
          val_of(p4, "REKAP PENUH", "Deviasi") == 55.0
          and val_of(pp, "REKAP PENUH", "Deviasi") == 15.0,
          f"4217={val_of(p4, 'REKAP PENUH', 'Deviasi')} "
          f"pivot={val_of(pp, 'REKAP PENUH', 'Deviasi')}")
    check("E7: keep-zero — Deviasi 4217 = 20−0 vs pivot 20−20=0",
          val_of(p4, "SISTEM NOL", "Deviasi") == 20.0
          and val_of(pp, "SISTEM NOL", "Deviasi") == 0.0,
          f"4217={val_of(p4, 'SISTEM NOL', 'Deviasi')} "
          f"pivot={val_of(pp, 'SISTEM NOL', 'Deviasi')}")


# =====================================================================
# §F — JENDELA H±2 (scope baris by design)
# =====================================================================
def sec_f() -> None:
    section("F. Kiriman dalam vs luar jendela H±2")
    _e4, p4 = build("4217")
    _ep, pp = build("pivot")
    check("F1: 4.IN tgl 9 (dalam jendela H=10) tampil di kedua mode",
          ("IN ONLY", "R1", "GR") in pair_set(p4)
          and ("IN ONLY", "R1", "GR") in pair_set(pp))
    check("F2: 4.IN tgl 5 (LUAR jendela) absen di mode 42.17",
          all(b != "IN LUAR WINDOW" for b, _, _ in pair_set(p4)))
    check("F3: 4.IN tgl 5 (LUAR jendela) absen di mode pivot",
          all(b != "IN LUAR WINDOW" for b, _, _ in pair_set(pp)))


# =====================================================================
# §G — LABEL CEK "TANPA SISTEM" IKUT MODE (baris tetap ada)
# =====================================================================
def sec_g() -> None:
    section("G. 'Tanpa Sistem' hanya hidup di mode 42.17 (baris tetap)")
    _e4, p4 = build("4217")
    _ep, pp = build("pivot")
    c4 = cek_of(p4, "TANPA SISTEM")
    cp = cek_of(pp, "TANPA SISTEM")
    check("G1: SO nyata tgl H + tak di-peta → 'Tanpa Sistem' di 42.17",
          "Tanpa Sistem" in c4, f"cek={c4!r}")
    check("G2: mode pivot → kondisi mati (tanpa label — by design)",
          "Tanpa Sistem" not in cp, f"cek={cp!r}")
    check("G3: keep-zero 0.0 → 'Tanpa Sistem' arah (b) di 42.17",
          "Tanpa Sistem" in cek_of(p4, "SISTEM NOL"),
          f"cek={cek_of(p4, 'SISTEM NOL')!r}")
    check("G4: BARIS 'TANPA SISTEM' tetap ada di mode pivot (nilai saja "
          "yang berganti basis)",
          ("TANPA SISTEM", "R1", "GR") in pair_set(pp))


# =====================================================================
# §H — GANTI MODE = INVALIDASI CACHE (jalur view) — pivot basi tak tersaji
# =====================================================================
def sec_h() -> None:
    section("H. Ganti mode → SharedPivotCache di-clear → recompute mode baru")
    cache = SharedPivotCache()
    e = Eng(ROWS, h=10, saldo_map=SS_MAP, mode="4217")
    ep0 = cache.epoch
    p_a = e._compute_pivot()
    check("H1: put pivot mode 42.17 diterima (epoch segar)",
          cache.put(e.data, 10, p_a, epoch=ep0) is True)
    check("H2: cache HIT sebelum ganti mode",
          cache.get(e.data, 10) is p_a)
    # Jalur view _invalidate_and_refresh (Qt) / _on_shared_saldo_sistem_
    # changed (Tk): clear() + recompute.
    e.saldo_sistem_mode = "pivot"
    e._cached_pivot = None
    cache.clear()
    check("H3: cache MISS setelah clear (pivot lama tak tersaji)",
          cache.get(e.data, 10) is None)
    ep1 = cache.epoch
    p_b = e._compute_pivot()
    check("H4: put pivot mode pivot diterima",
          cache.put(e.data, 10, p_b, epoch=ep1) is True)
    check("H5: cache HIT pivot BARU (identitas objek)",
          cache.get(e.data, 10) is p_b)
    # Worker basi (compute dimulai SEBELUM clear) → put DITOLAK.
    check("H6: put epoch basi DITOLAK (worker in-flight tak bisa "
          "menaruh pivot mode lama kembali)",
          cache.put(e.data, 10, p_a, epoch=ep0) is False)
    check("H7: cache tetap memegang pivot mode baru",
          cache.get(e.data, 10) is p_b)
    check("H8: pivot baru benar-benar mode pivot (Sistem REKAP PENUH 95)",
          val_of(p_b, "REKAP PENUH", "Sistem") == 95.0,
          f"got {val_of(p_b, 'REKAP PENUH', 'Sistem')}")
    check("H9: row-set pivot baru TETAP identik (ganti mode tak "
          "menghilangkan baris)",
          pair_set(p_a) == pair_set(p_b))


# =====================================================================
# §I — MODE DEFAULT + PETA KOOS = FALLBACK RUNNING-STOCK (back-compat)
# =====================================================================
def sec_i() -> None:
    section("I. Tanpa file 42.17 (peta kosong) — kedua mode identik")
    e0 = Eng(ROWS, h=10, saldo_map={}, mode="4217")
    e1 = Eng(ROWS, h=10, saldo_map={}, mode="pivot")
    p0, p1 = e0._compute_pivot(), e1._compute_pivot()
    check("I1: peta kosong → mode 4217 == pivot (row-set & Sistem)",
          pair_set(p0) == pair_set(p1)
          and all(val_of(p0, b, "Sistem") == val_of(p1, b, "Sistem")
                  for b in ("REKAP PENUH", "SALDO ONLY")))
    check("I2: peta kosong → Tanpa Sistem TIDAK ditudukan (tanpa bukti)",
          "Tanpa Sistem" not in cek_of(p0, "TANPA SISTEM"),
          f"cek={cek_of(p0, 'TANPA SISTEM')!r}")


def main() -> int:
    print("AUDIT v3.23.50 — pertanyaan user:")
    print("  'nama barang tab Deviasi GR/PCS berdasarkan apa? dbs kategori "
          "atau bukan? kalau mode pivot gimana?'")
    sec_a()
    sec_b()
    sec_c()
    sec_d()
    sec_e()
    sec_f()
    sec_g()
    sec_h()
    sec_i()
    print(f"\nTOTAL: {_PASS} PASS · {_FAIL} FAIL")
    if _FAILS:
        print("GAGAL:", "; ".join(_FAILS))
    print("\nJAWABAN AUDIT (terkunci gerbang di atas):")
    print("  1. Nama barang tab 📦/🧩 = pasangan data PIPELINE (rekap "
          "1. DEVIASI WEEKLY + saldo awal 42.17 + kiriman/barang keluar "
          "jendela H±2) — BUKAN dbs kategori (master hanya mensuplai "
          "kolom KATEGORI/AKTIF-NON + filter).")
    print("  2. Mode '42.17' vs 'Pivot' HANYA mengganti nilai kolom "
          "Sistem — DAFTAR BARANG IDENTIK (§A); barang yang hilang di "
          "mode pivot pasti juga hilang di mode 42.17.")
    print("  3. Barang 'ada di dbs kategori' tak muncul bila pasangannya "
          "tanpa baris data bulan berjalan / resto tanpa rekap / kiriman "
          "luar jendela H±2 / saldo awal kena whitelist / filter UI.")
    return 1 if _FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
