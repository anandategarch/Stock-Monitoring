"""test_naik_drastis_v32347.py — v3.23.47 REVISI LOGIKA "NAIK DRASTIS"
+ HAPUS TOTAL ANALISA COM TINGGI/RENDAH.

Murni pandas (tanpa display — pola test_calc_audit): harness minimal
class Eng(DeviasiEngineMixin) dengan atribut yang dibaca method compute.

REVISI "NAIK DRASTIS" (user — ganti SELURUH syarat lama):
  (1) SO H > SO H-1 — kenaikan BERAPA PUN (ambang 50% lama dihapus di
      sisi naik; ambang Drastis global TETAP dipakai Turun Drastis);
  (2) TIDAK ada transaksi 4.IN tanggal H;
  (3) TIDAK ada transaksi 4.IN tanggal H-1;
  GUARD DATA: SO H dan SO H-1 WAJIB benar-benar TERCATAT (baris ADA —
  pivot fill-0 bukan data; "jangan menganggap data SO yang tidak
  tersedia sebagai nilai nol").

HAPUS ANALISA COM TINGGI/RENDAH (user: "hapus juga analisa Com tinggi
atau Com rendah pada kolom Com"): segmen CEK, opsi filter, warna sel,
spinbox ambang, footer median popup — SEMUA dibongkar; modul pustaka
com_analisa.py TETAP utuh (frozen test_perf_parity §9) & shared_state
load/save_com_ambang tetap (pustaka settings, key lama diabaikan).

Bagian:
  §A dasar 3 syarat + tanpa ambang
  §B syarat 2 — tak ada 4.IN di H (HANYA 4.IN; bukan 5.BM/ACR/BK)
  §C syarat 3 — tak ada 4.IN di H-1
  §D guard data — SO H & H-1 wajib terekam (bukan fill-0)
  §E H=1 — kunci penutupan bulan lalu = SO H-1
  §F audit GR/PCS — kunci SATUAN: per-satuan independen + per-tab
  §G Turun Drastis & ambang global tak tersentuh (naik bebas ambang)
  §H analisa CEK lain tanpa regresi (Beda Tanggal · Hitung Manual ·
     ACR to BOM · BOM 0 · Promix 04 · prioritas · footer CEK)
  §I analisa COM dihapus total (segmen · opsi filter · payload ·
     popup attrs · pustaka tetap hidup)
"""
from __future__ import annotations

import sys
import traceback

sys.path.insert(0, ".")

import pandas as pd

from src.business.deviasi_engine import DeviasiEngineMixin
from src.business.followup import FollowUpStore

_PASS = 0
_FAIL = 0
_SKIP = 0
_COLS = ["JENIS", "Tanggal", "NILAI", "Nama Barang", "NAMA RESTO", "SATUAN"]


def check(name: str, ok: bool, detail: str = "") -> None:
    global _PASS, _FAIL
    if ok:
        _PASS += 1
        print(f"  PASS  {name}")
    else:
        _FAIL += 1
        print(f"  FAIL  {name}  {detail}")


def section(t: str) -> None:
    print(f"\n=== {t} ===")


def row(brg, resto, jenis, tgl, nilai, sat="GR"):
    return {"JENIS": jenis, "Tanggal": tgl, "NILAI": nilai,
            "Nama Barang": brg, "NAMA RESTO": resto, "SATUAN": sat}


class Eng(DeviasiEngineMixin):
    """Harness minimal — atribut yang dibaca _compute_pivot/_prepare_rows
    (duck-typed kontrak mixin; mirror adapter DeviasiEngine ui_qt)."""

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

    def __init__(self, rows, h=10, satuan="GR", drastis=50.0,
                 source=None, store=None, cols=None):
        self.data = pd.DataFrame(rows, columns=cols or _COLS)
        self.tanggal_h = h
        self.satuan_mode = satuan
        self.drastis_pct = drastis
        self.store = store if store is not None else FollowUpStore()
        self._so_source_lookup = source if source is not None else {}
        self.harga_map: dict = {}
        self.konversi_map: dict = {}
        self._tnum = None
        self._tnum_data = None
        self._cached_pivot = None
        self._cached_h = None

    def _aktif_lookup(self, k):
        return "AKTIF"

    def _kategori_lookup(self, k):
        return "-"


def pivot_of(e: Eng) -> pd.DataFrame:
    res = e._compute_pivot()
    e._cached_pivot = res
    e._cached_h = e.tanggal_h
    return res


def cek_of(e: Eng, brg: str, sat: str = "GR") -> str:
    res = pivot_of(e)
    m = (res["Nama Barang"] == brg) & (res["Satuan"].astype(str) == sat)
    if not m.any():
        return "<tak ada baris>"
    return str(res.loc[m, "CEK"].iloc[0])


ST = {"kategori": None, "aktif": None, "cek": [], "col_sel": {},
      "resto_hl": False, "tanggal_h": 10}


def payload_cek(e: Eng, brg: str) -> str:
    """CEK baris pasangan via _prepare_rows (jalur render penuh)."""
    pivot_of(e)
    pay = e._prepare_rows(ST)
    for iid, snap in (pay.get("row_snaps") or {}).items():
        if str(snap.get("barang")) == brg:
            return str((pay.get("cek_map") or {}).get(iid, ""))
    return "<tak ada baris>"


# =====================================================================
# §A — DASAR TIGA SYARAT + TANPA AMBANG
# =====================================================================
def sec_a() -> None:
    section("A. Dasar 3 syarat — kenaikan berapa pun (tanpa ambang)")
    # A1 kenaikan kecil +10% (DI BAWAH ambang lama 50%) → label
    e = Eng([row("A1", "R1", "1.SO", 9, 100.0),
             row("A1", "R1", "1.SO", 10, 110.0)], h=10)
    c = cek_of(e, "A1")
    check("A1: naik +10% tanpa IN H & H-1 → 'Naik Drastis' (ambang "
          "50% lama dihapus)", "Naik Drastis" in c, f"cek={c!r}")

    # A2 kenaikan besar +100% → label
    e = Eng([row("A2", "R1", "1.SO", 9, 100.0),
             row("A2", "R1", "1.SO", 10, 200.0)], h=10)
    c = cek_of(e, "A2")
    check("A2: naik +100% tanpa IN → 'Naik Drastis'", "Naik Drastis" in c,
          f"cek={c!r}")

    # A3 kenaikan mikro +0,5 (100→100,5) → label (berapa pun)
    e = Eng([row("A3", "R1", "1.SO", 9, 100.0),
             row("A3", "R1", "1.SO", 10, 100.5)], h=10)
    c = cek_of(e, "A3")
    check("A3: naik +0,5 saja → 'Naik Drastis' (berapa pun kenaikan)",
          "Naik Drastis" in c, f"cek={c!r}")

    # A4 SO tetap sama → tak berlabel
    e = Eng([row("A4", "R1", "1.SO", 9, 100.0),
             row("A4", "R1", "1.SO", 10, 100.0)], h=10)
    c = cek_of(e, "A4")
    check("A4: SO sama persis → TANPA 'Naik Drastis'",
          "Naik Drastis" not in c, f"cek={c!r}")

    # A5 SO turun → tak berlabel naik
    e = Eng([row("A5", "R1", "1.SO", 9, 100.0),
             row("A5", "R1", "1.SO", 10, 90.0)], h=10)
    c = cek_of(e, "A5")
    check("A5: SO turun → TANPA 'Naik Drastis'",
          "Naik Drastis" not in c, f"cek={c!r}")

    # A6 SO H-1 negatif → naik ke 0 pun terdeteksi (0 > -25)
    e = Eng([row("A6", "R1", "1.SO", 9, -25.0),
             row("A6", "R1", "1.SO", 10, 0.0)], h=10)
    c = cek_of(e, "A6")
    check("A6: SO -25 → 0 (naik, kedua terekam, tanpa IN) → label",
          "Naik Drastis" in c, f"cek={c!r}")


# =====================================================================
# §B — SYARAT 2: TIDAK ADA 4.IN DI TANGGAL H
# =====================================================================
def sec_b() -> None:
    section("B. Syarat 2 — tak ada 4.IN tanggal H (HANYA 4.IN)")
    # B1 4.IN di H mematikan label
    e = Eng([row("B1", "R1", "1.SO", 9, 100.0),
             row("B1", "R1", "1.SO", 10, 200.0),
             row("B1", "R1", "4.IN", 10, 50.0)], h=10)
    c = cek_of(e, "B1")
    check("B1: 4.IN di H (kiriman) → TANPA 'Naik Drastis'",
          "Naik Drastis" not in c, f"cek={c!r}")

    # B2 5.BARANG MASUK di H TIDAK mematikan (bukan 4.IN)
    e = Eng([row("B2", "R1", "1.SO", 9, 100.0),
             row("B2", "R1", "1.SO", 10, 200.0),
             row("B2", "R1", "5.BARANG MASUK", 10, 100.0)], h=10)
    c = cek_of(e, "B2")
    check("B2: 5.BARANG MASUK di H TIDAK menutup label (sumber "
          "penerimaan HANYA 4.IN)", "Naik Drastis" in c, f"cek={c!r}")

    # B3 9.ACR / 8.BARANG KELUAR di H tidak menutup
    e = Eng([row("B3", "R1", "1.SO", 9, 100.0),
             row("B3", "R1", "1.SO", 10, 200.0),
             row("B3", "R1", "9.ACR", 10, 30.0),
             row("B3", "R1", "8.BARANG KELUAR", 10, 10.0)], h=10)
    c = cek_of(e, "B3")
    check("B3: ACR/KIRIMAN KELUAR di H tidak menutup 'Naik Drastis'",
          "Naik Drastis" in c, f"cek={c!r}")

    # B4 4.IN terekam 0 di H = tak ada barang datang → label tetap
    e = Eng([row("B4", "R1", "1.SO", 9, 100.0),
             row("B4", "R1", "1.SO", 10, 200.0),
             row("B4", "R1", "4.IN", 10, 0.0)], h=10)
    c = cek_of(e, "B4")
    check("B4: 4.IN terekam NILAI 0 di H → tetap 'Naik Drastis' "
          "(nilai 0 = tak ada barang datang — konvensi cond_hilang)",
          "Naik Drastis" in c, f"cek={c!r}")

    # B5 4.IN di H-2 TIDAK mematikan (rentang tepat H & H-1)
    e = Eng([row("B5", "R1", "1.SO", 9, 100.0),
             row("B5", "R1", "1.SO", 10, 200.0),
             row("B5", "R1", "4.IN", 8, 70.0)], h=10)
    c = cek_of(e, "B5")
    check("B5: 4.IN di H-2 di luar scope → label tetap",
          "Naik Drastis" in c, f"cek={c!r}")


# =====================================================================
# §C — SYARAT 3: TIDAK ADA 4.IN DI TANGGAL H-1
# =====================================================================
def sec_c() -> None:
    section("C. Syarat 3 — tak ada 4.IN tanggal H-1")
    # C1 4.IN di H-1 mematikan label
    e = Eng([row("C1", "R1", "1.SO", 9, 100.0),
             row("C1", "R1", "4.IN", 9, 30.0),
             row("C1", "R1", "1.SO", 10, 200.0)], h=10)
    c = cek_of(e, "C1")
    check("C1: 4.IN di H-1 → TANPA 'Naik Drastis'",
          "Naik Drastis" not in c, f"cek={c!r}")

    # C2 5.BARANG MASUK di H-1 TIDAK mematikan
    e = Eng([row("C2", "R1", "1.SO", 9, 100.0),
             row("C2", "R1", "5.BARANG MASUK", 9, 120.0),
             row("C2", "R1", "1.SO", 10, 200.0)], h=10)
    c = cek_of(e, "C2")
    check("C2: 5.BARANG MASUK di H-1 tidak menutup (bukan 4.IN)",
          "Naik Drastis" in c, f"cek={c!r}")

    # C3 4.IN terekam 0 di H-1 → label tetap
    e = Eng([row("C3", "R1", "1.SO", 9, 100.0),
             row("C3", "R1", "4.IN", 9, 0.0),
             row("C3", "R1", "1.SO", 10, 200.0)], h=10)
    c = cek_of(e, "C3")
    check("C3: 4.IN terekam 0 di H-1 → label tetap",
          "Naik Drastis" in c, f"cek={c!r}")

    # C4 IN di H DAN H-1 sekaligus → tanpa label
    e = Eng([row("C4", "R1", "1.SO", 9, 100.0),
             row("C4", "R1", "4.IN", 9, 10.0),
             row("C4", "R1", "1.SO", 10, 200.0),
             row("C4", "R1", "4.IN", 10, 20.0)], h=10)
    c = cek_of(e, "C4")
    check("C4: 4.IN di H & H-1 sekaligus → TANPA label",
          "Naik Drastis" not in c, f"cek={c!r}")


# =====================================================================
# §D — GUARD DATA: SO H & H-1 WAJIB TERCATAT (fill-0 ≠ data)
# =====================================================================
def sec_d() -> None:
    section("D. Guard data — SO H & H-1 benar-benar terekam")
    # D1 SO H tak direkam → tanpa label (0 fill-0 PALSU tak dibaca data)
    e = Eng([row("D1", "R1", "1.SO", 9, 100.0),
             row("D1", "R1", "4.IN", 8, 5.0)], h=10)
    c = cek_of(e, "D1")
    check("D1: baris 1.SO TIDAK ADA di H → TANPA 'Naik Drastis' "
          "(jangan anggap tak tersedia sebagai nol)",
          "Naik Drastis" not in c, f"cek={c!r}")

    # D2 SO H-1 tak direkam (kemarin kosong) → tanpa label
    e = Eng([row("D2", "R1", "1.SO", 10, 200.0)], h=10)
    c = cek_of(e, "D2")
    check("D2: baris 1.SO TIDAK ADA di H-1 → TANPA label",
          "Naik Drastis" not in c, f"cek={c!r}")

    # D3 SO H-1 TERCATAT 0 + kenaikan → label (0 tercatat = data sah)
    e = Eng([row("D3", "R1", "1.SO", 9, 0.0),
             row("D3", "R1", "1.SO", 10, 5.0)], h=10)
    c = cek_of(e, "D3")
    check("D3: SO H-1 TERCATAT 0 + SO H 5 → 'Naik Drastis' "
          "(tercatat 0 ≠ tak direkam)",
          "Naik Drastis" in c, f"cek={c!r}")

    # D4 SO H terekam NEGATIF & naik → label (guard lama so_m1>0 tak
    #    lagi menyaring nilai — presence yang menentukan)
    e = Eng([row("D4", "R1", "1.SO", 9, -10.0),
             row("D4", "R1", "1.SO", 10, -5.0)], h=10)
    c = cek_of(e, "D4")
    check("D4: SO -10 → -5 (naik, terekam, tanpa IN) → label",
          "Naik Drastis" in c, f"cek={c!r}")


# =====================================================================
# §E — H=1: KUNCI PENUTUPAN BULAN LALU = SO H-1
# =====================================================================
def sec_e() -> None:
    section("E. H=1 — SO H-1 = penutupan bulan lalu (kunci negatif)")
    # E1 rekap lalu terekam + naik tanpa IN H → label
    e = Eng([row("E1", "R1", "1.SO", -30, 100.0),
             row("E1", "R1", "1.SO", 1, 130.0)], h=1)
    c = cek_of(e, "E1")
    check("E1: penutupan lalu 100 → SO(1) 130 tanpa IN → 'Naik Drastis'",
          "Naik Drastis" in c, f"cek={c!r}")

    # E2 tanpa rekap lalu → SO H-1 tak terekam → tanpa label
    e = Eng([row("E2", "R1", "1.SO", 1, 130.0)], h=1)
    c = cek_of(e, "E2")
    check("E2: tanpa rekap lalu → TANPA label (SO H-1 tak terekam)",
          "Naik Drastis" not in c, f"cek={c!r}")

    # E3 presence PER-PASANGAN: pasangan dgn penutupan lain tetap aman
    e = Eng([row("E3A", "R1", "1.SO", -30, 100.0),
             row("E3A", "R1", "1.SO", 1, 150.0),
             row("E3B", "R1", "1.SO", 1, 150.0)], h=1)
    c_a, c_b = cek_of(e, "E3A"), cek_of(e, "E3B")
    check("E3: presence penutupan PER-PASANGAN — E3A label, E3B tanpa",
          "Naik Drastis" in c_a and "Naik Drastis" not in c_b,
          f"a={c_a!r} b={c_b!r}")

    # E4 penutupan turun (SO(1) < penutupan) → tanpa label naik
    e = Eng([row("E4", "R1", "1.SO", -30, 100.0),
             row("E4", "R1", "1.SO", 1, 90.0)], h=1)
    c = cek_of(e, "E4")
    check("E4: penutupan 100 → SO(1) 90 (turun) → TANPA label naik",
          "Naik Drastis" not in c, f"cek={c!r}")


# =====================================================================
# §F — AUDIT GR/PCS: KUNCI SATUAN + PER-TAB
# =====================================================================
def sec_f() -> None:
    section("F. Audit GR & PCS — kenaikan dinilai per pasangan×SATUAN")
    # F1 pasangan dua-satuan: GR naik terekam; PCS sibling TANPA SO →
    #    GR berlabel, PCS tidak (guard presence per-satuan)
    rows = [
        row("DUAL", "R1", "1.SO", 9, 100.0, "GR"),
        row("DUAL", "R1", "1.SO", 10, 200.0, "GR"),
        # PCS: hanya baris IN di H-2 → baris pivot ADA, TANPA 1.SO
        row("DUAL", "R1", "4.IN", 8, 10.0, "PCS"),
    ]
    e = Eng(rows, h=10)
    c_gr = cek_of(e, "DUAL", "GR")
    c_pcs = cek_of(e, "DUAL", "PCS")
    check("F1: dua-satuan — GR 'Naik Drastis', PCS sibling TANPA "
          "(presence per-satuan)", "Naik Drastis" in c_gr
          and "Naik Drastis" not in c_pcs,
          f"gr={c_gr!r} pcs={c_pcs!r}")

    # F2 kedua satuan terekam & naik → KEDUANYA berlabel (independen)
    rows = [
        row("BOTH", "R1", "1.SO", 9, 100.0, "GR"),
        row("BOTH", "R1", "1.SO", 10, 200.0, "GR"),
        row("BOTH", "R1", "1.SO", 9, 50.0, "PCS"),
        row("BOTH", "R1", "1.SO", 10, 80.0, "PCS"),
    ]
    e = Eng(rows, h=10)
    c_gr = cek_of(e, "BOTH", "GR")
    c_pcs = cek_of(e, "BOTH", "PCS")
    check("F2: kedua satuan naik tanpa IN → KEDUANYA berlabel",
          "Naik Drastis" in c_gr and "Naik Drastis" in c_pcs,
          f"gr={c_gr!r} pcs={c_pcs!r}")

    # F3 IN di GR menutup GR saja — PCS tetap berlabel (kunci satuan)
    rows = [
        row("SPLIT", "R1", "1.SO", 9, 100.0, "GR"),
        row("SPLIT", "R1", "1.SO", 10, 200.0, "GR"),
        row("SPLIT", "R1", "4.IN", 10, 30.0, "GR"),
        row("SPLIT", "R1", "1.SO", 9, 40.0, "PCS"),
        row("SPLIT", "R1", "1.SO", 10, 90.0, "PCS"),
    ]
    e = Eng(rows, h=10)
    c_gr = cek_of(e, "SPLIT", "GR")
    c_pcs = cek_of(e, "SPLIT", "PCS")
    check("F3: 4.IN GR menutup GR saja; PCS tetap 'Naik Drastis'",
          "Naik Drastis" not in c_gr and "Naik Drastis" in c_pcs,
          f"gr={c_gr!r} pcs={c_pcs!r}")

    # F4 jalur render per-tab (_prepare_rows): tab GR & PCS membawa
    #    CEK baris satuan masing-masing (parity jalur view)
    rows = [
        row("TABSRC", "R1", "1.SO", 9, 100.0, "GR"),
        row("TABSRC", "R1", "1.SO", 10, 150.0, "GR"),
        row("TABSRC", "R1", "1.SO", 9, 100.0, "PCS"),
        row("TABSRC", "R1", "1.SO", 10, 150.0, "PCS"),
    ]
    e_gr = Eng(rows, h=10, satuan="GR")
    e_pcs = Eng(rows, h=10, satuan="PCS")
    c_gr, c_pcs = payload_cek(e_gr, "TABSRC"), payload_cek(e_pcs, "TABSRC")
    check("F4: _prepare_rows tab GR & PCS — kedua baris satuan "
          "'Naik Drastis' di tab masing-masing",
          "Naik Drastis" in c_gr and "Naik Drastis" in c_pcs,
          f"gr={c_gr!r} pcs={c_pcs!r}")


# =====================================================================
# §G — TURUN DRASTIS & AMBANG GLOBAL TAK TERSENTUH
# =====================================================================
def sec_g() -> None:
    section("G. Turun Drastis & ambang Drastis global tetap hidup")
    # G1 ambang 50: turun 40% (100→60) TANPA label; turun 60% berlabel
    e = Eng([row("G1A", "R1", "1.SO", 9, 100.0),
             row("G1A", "R1", "1.SO", 10, 60.0),
             row("G1B", "R1", "1.SO", 9, 100.0),
             row("G1B", "R1", "1.SO", 10, 40.0)], h=10, drastis=50.0)
    c_a, c_b = cek_of(e, "G1A"), cek_of(e, "G1B")
    check("G1: ambang 50 — turun 40% tanpa label, turun 60% "
          "'Turun Drastis'", "Turun Drastis" not in c_a
          and "Turun Drastis" in c_b, f"a={c_a!r} b={c_b!r}")

    # G2 ambang diubah 70 → turun 40% KINI berlabel (konfigurasi hidup)
    e = Eng([row("G2", "R1", "1.SO", 9, 100.0),
             row("G2", "R1", "1.SO", 10, 60.0)], h=10, drastis=70.0)
    c = cek_of(e, "G2")
    check("G2: ambang 70 → turun 40% kini 'Turun Drastis' (konfigurasi "
          "ambang Drastis TIDAK dihapus global)",
          "Turun Drastis" in c, f"cek={c!r}")

    # G3 ambang TIDAK memengaruhi Naik: +10% berlabel di ambang 50 & 90
    e50 = Eng([row("G3", "R1", "1.SO", 9, 100.0),
               row("G3", "R1", "1.SO", 10, 110.0)], h=10, drastis=50.0)
    e90 = Eng([row("G3", "R1", "1.SO", 9, 100.0),
               row("G3", "R1", "1.SO", 10, 110.0)], h=10, drastis=90.0)
    c50, c90 = cek_of(e50, "G3"), cek_of(e90, "G3")
    check("G3: kenaikan +10% BEBAS ambang — label di ambang 50 & 90",
          "Naik Drastis" in c50 and "Naik Drastis" in c90,
          f"50={c50!r} 90={c90!r}")

    # G4 varian norec utuh: SO H tak direkam + turun > ambang →
    #    'Turun Drastis (SO Tidak Diinput)'; Naik TANPA SO H tak label
    e = Eng([row("G4A", "R1", "1.SO", 9, 100.0),
             row("G4B", "R1", "1.SO", 9, 100.0)], h=10)
    c_a, c_b = cek_of(e, "G4A"), cek_of(e, "G4B")
    check("G4: norec Turun utuh; Naik tanpa SO H → TANPA label",
          "Turun Drastis (SO Tidak Diinput)" in c_a
          and "Naik Drastis" not in c_b,
          f"a={c_a!r} b={c_b!r}")

    # G5 Hilang dari Pencatatan utuh & tak ikut Naik
    e = Eng([row("G5", "R1", "1.SO", 9, 100.0),
             row("G5", "R1", "1.SO", 10, 0.0)], h=10)
    c = cek_of(e, "G5")
    check("G5: SO 100 → 0 tanpa mutasi → 'Hilang dari Pencatatan' "
          "(bukan Naik)", "Hilang dari Pencatatan" in c
          and "Naik Drastis" not in c, f"cek={c!r}")


# =====================================================================
# §H — ANALISA CEK LAIN TANPA REGRESI
# =====================================================================
def sec_h() -> None:
    section("H. Analisa CEK lain — tanpa regresi")
    # H1 Beda Tanggal (cabang-1 sheet: IN>0 & SO turun & BK=0)
    e = Eng([row("H1", "R1", "1.SO", 9, 200.0),
             row("H1", "R1", "1.SO", 10, 100.0),
             row("H1", "R1", "4.IN", 10, 50.0)], h=10)
    c = cek_of(e, "H1")
    check("H1: 'Beda Tanggal' utuh (IN masuk tapi SO malah turun)",
          "Beda Tanggal" in c, f"cek={c!r}")

    # H2 Hitung Manual + Naik Drastis bergabung ' · ' (semua terpicu)
    e = Eng([row("H2", "R1", "1.SO", 9, 100.0),
             row("H2", "R1", "1.SO", 10, 300.0)], h=10)
    c = cek_of(e, "H2")
    check("H2: 'Hitung Manual' + 'Naik Drastis' tampil BERSAMA "
          "(gabung-semua-label)", "Hitung Manual" in c
          and "Naik Drastis" in c, f"cek={c!r}")

    # H3 ACR to BOM & BOM 0 utuh
    e = Eng([row("H3A", "R1", "1.SO", 10, 300.0),
             row("H3A", "R1", "2.SALDO AKHIR", 10, 100.0),
             row("H3A", "R1", "9.ACR", 5, 50.0),
             row("H3B", "R1", "1.SO", 10, 300.0)], h=10)
    c_a, c_b = cek_of(e, "H3A"), cek_of(e, "H3B")
    check("H3: 'ACR to BOM' (dev 200 > 80%×50) & 'BOM 0' (ACR 0 & "
          "SO>0) utuh", "ACR to BOM" in c_a and "BOM 0" in c_b,
          f"a={c_a!r} b={c_b!r}")

    # H4 Promix 04 prioritas pertama + segmen Naik ikut gabung
    # (SOURCE DATA = kolom df baris 1.SO tanggal H — engine membangun
    # _so_source_lookup dari data, bukan injeksi harness)
    _cols_src = _COLS + ["SOURCE DATA"]
    rows_h4 = [
        {**row("H4", "R1", "1.SO", 9, 100.0), "SOURCE DATA": None},
        {**row("H4", "R1", "1.SO", 10, 200.0),
         "SOURCE DATA": "PROMIX 04 DINE IN"},
    ]
    e = Eng(rows_h4, h=10, cols=_cols_src)
    res = pivot_of(e)
    c = str(res.loc[res["Nama Barang"] == "H4", "CEK"].iloc[0])
    seg = c.split(" \u00b7 ")
    check("H4: 'Promix 04' LABEL UTAMA (prioritas) + segmen "
          "'Naik Drastis' ikut", seg[0].strip() == "Promix 04"
          and "Naik Drastis" in c, f"cek={c!r}")

    # H5 kontrak label kanonik & urutan prioritas tak berubah
    labs = DeviasiEngineMixin._CEK_CHECK_LABELS
    ok = (len(labs) == 14 and "Naik Drastis" in labs
          and labs.index("Naik Drastis")
          == labs.index("Turun Drastis (SO Tidak Diinput)") + 1
          and labs.index("Shift Deviasi")
          == labs.index("Naik Drastis") + 1)
    check("H5: _CEK_CHECK_LABELS 14 label utuh — 'Naik Drastis' "
          "tetap setelah varian norec, sebelum Shift", ok, f"labs={labs}")

    # H6 footer 'CEK n' menghitung baris ber-label kanonik
    # (H6B dibersihkan: SALDO AKHIR H = 100 & ACR 50 → deviasi 0 →
    #  tanpa label ACR/BOM0/Naik)
    e = Eng([row("H6A", "R1", "1.SO", 9, 100.0),
             row("H6A", "R1", "1.SO", 10, 200.0),
             row("H6B", "R1", "1.SO", 9, 100.0),
             row("H6B", "R1", "1.SO", 10, 100.0),
             row("H6B", "R1", "2.SALDO AKHIR", 10, 100.0),
             row("H6B", "R1", "9.ACR", 5, 50.0)], h=10)
    pivot_of(e)
    pay = e._prepare_rows(ST)
    check("H6: footer CEK n — kpi cek_count = 1 (hanya H6A berlabel)",
          pay["kpi"][2] == 1, f"kpi={pay['kpi']}")


# =====================================================================
# §I — ANALISA COM TINGGI/RENDAH DIHAPUS TOTAL
# =====================================================================
def sec_i() -> None:
    section("I. Analisa COM Tinggi/Rendah dihapus total (pustaka utuh)")
    from src.business import com_analisa
    from src.business.cek_filter_base import cek_label_hit
    from src.business.deviasi_popup_rows import build_popup_rows

    # fixture klasik §92: d(H)=COM−ACR melampaui median → DULU
    # 'COM Tinggi (+100,0)': SO t1..t6 konstan (com=0, d=0) lalu SO(7)=0
    # TEREKAM → com(7)=SO(6)+0−0−0=100 → d(7)=100 > median 0.
    rows = [row("COMX", "R1", "1.SO", t, 100.0) for t in range(1, 7)] \
        + [row("COMX", "R1", "1.SO", 7, 0.0)]
    data = pd.DataFrame(rows, columns=_COLS)

    # I1 modul pustaka TETAP hidup (frozen test_perf_parity §9)
    gap = com_analisa.com_gap_map(data, 7, min_pct=0.0)
    check("I1: pustaka com_analisa tetap hidup — peta dua arah utk "
          "fixture klasik terisi", gap.get(("COMX", "R1", "GR"),
                                          (None,))[0] == "tinggi",
          f"gap={gap}")

    # I2 CEK engine TIDAK memuat segmen COM apa pun (utk data yang
    #    DULU memicunya)
    e = Eng(rows, h=7)
    c = cek_of(e, "COMX")
    check("I2: data pemicu klasik TANPA segmen COM di CEK "
          "(analisa dihapus; label lain tetap jujur)",
          "COM" not in c and c.strip() != "", f"cek={c!r}")

    # I3 opsi filter CEK tak lagi menawarkan COM; label lain utuh
    flabs = DeviasiEngineMixin._CEK_FILTER_LABELS
    ok = ("COM Tinggi" not in flabs and "COM Rendah" not in flabs
          and "Naik Drastis" in flabs and "Potensi PO belum dibuat" in flabs
          and "Beda dari Resto Lain" in flabs
          and "Peningkatan Qty" in flabs)
    check("I3: _CEK_FILTER_LABELS tanpa COM; Naik Drastis/PO/Bedaresto/"
          "analisa utuh", ok, f"labels={flabs}")

    # I4 payload render tak bawa kunci sel COM
    e = Eng([row("I4", "R1", "1.SO", 9, 100.0),
             row("I4", "R1", "1.SO", 10, 200.0)], h=10)
    pivot_of(e)
    pay = e._prepare_rows(ST)
    check("I4: payload _prepare_rows TANPA com_tinggi_cells/"
          "com_rendah_cells", "com_tinggi_cells" not in pay
          and "com_rendah_cells" not in pay,
          f"keys={sorted(pay.keys())}")

    # I5 popup rows: attrs med_d/d_h TAK diekspos; rata-rata tetap
    rows_i5 = [row("I5", "R1", "1.SO", t, 100.0) for t in range(1, 8)]
    res = build_popup_rows(pd.DataFrame(rows_i5, columns=_COLS),
                           "I5", "R1", "GR", 7)
    attrs = getattr(res, "attrs", {}) or {}
    check("I5: build_popup_rows tanpa attrs med_d/d_h; avg_days/avg_h "
          "tetap", "med_d" not in attrs and "d_h" not in attrs
          and "avg_days" in attrs and "avg_h" in attrs,
          f"attrs={sorted(attrs.keys())}")

    # I6 cek_label_hit murni tetap generik (back-compat string lama)
    check("I6: cek_label_hit generik tetap mengenali 'COM Tinggi "
          "(+25)' (fungsi prefix murni)",
          cek_label_hit("COM Tinggi (+25)", "COM Tinggi")
          and not cek_label_hit("COM Rendah (-2)", "COM Tinggi"))

    # I7 pustaka settings shared_state tetap (key lama diabaikan app)
    from src.business import shared_state as ss
    ok = (hasattr(ss, "SharedComAmbang")
          and hasattr(ss, "load_com_ambang")
          and hasattr(ss, "save_com_ambang"))
    check("I7: shared_state tetap menyediakan pustaka COM settings "
          "(app tak lagi memakainya)", ok)

    # I8 warna CEK_LABEL_COLORS tanpa COM; Naik Drastis tetap berwarna
    from src.business.cek_filter_base import CEK_LABEL_COLORS
    ok = ("COM Tinggi" not in CEK_LABEL_COLORS
          and "COM Rendah" not in CEK_LABEL_COLORS
          and CEK_LABEL_COLORS.get("Naik Drastis") == "#059669")
    check("I8: CEK_LABEL_COLORS tanpa entri COM; 'Naik Drastis' "
          "tetap #059669", ok)


def main() -> int:
    print("=" * 68)
    print("  SUITE v3.23.47 — REVISI NAIK DRASTIS (3 SYARAT) + HAPUS COM")
    print("=" * 68)
    t0 = pd.Timestamp.now()
    try:
        sec_a()
        sec_b()
        sec_c()
        sec_d()
        sec_e()
        sec_f()
        sec_g()
        sec_h()
        sec_i()
    except Exception:  # noqa: BLE001 — harness: run gagal dihitung FAIL
        traceback.print_exc()
        global _FAIL
        _FAIL += 1
    dt = (pd.Timestamp.now() - t0).total_seconds()
    print("\n" + "=" * 68)
    print(f"HASIL: PASS={_PASS} FAIL={_FAIL} SKIP={_SKIP} "
          f"({dt:.1f}s)")
    print("=" * 68)
    return 1 if _FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
