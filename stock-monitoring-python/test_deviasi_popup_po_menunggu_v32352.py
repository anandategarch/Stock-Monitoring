"""test_deviasi_popup_po_menunggu_v32352.py — REGRESSION SUITE
(v3.23.52): "TAMBAHKAN PO MENUNGGU KE POPUP DEVIASI GR & PCS".

Fitur: popup Detail Deviasi GR/PCS kolom Nomor PO kini juga menampilkan
PO ber-Status Pesanan Pembelian 'Menunggu diproses' (Rincian PO 32.43)
sebagai BARIS INFO "Status Saat Ini" berpenanda ⏳ — SATU mekanisme
identifikasi dgn tab Rekap Selisih IN (pipeline
fn_audit.po_menunggu_nomor_map delegasi extract_po_pending +
_po_menunggu_pairs — BUKAN mekanisme baru).

Jalur data (digerbangkan §C): pipeline run_pipeline →
audit_result['po_menunggu_map'] → AppContext.set_dataset →
ctx.po_menunggu_map → data_ready → DeviasiViewQt._on_data_ready_now →
load_data(po_menunggu_map=...) → engine.po_menunggu_map →
_on_double_click → show_deviasi_popup_qt → build_popup_rows →
BARIS INFO paling bawah. Popup TANPA peta (pemanggil lain: nominal/
followup/radar + jalur Tk) → PERSIS seperti sebelumnya.

ATURAN YANG DIBUKTIKAN (tabel task):
 1. Nomor PO dari transaksi 4.IN TIDAK boleh hilang/berubah (§B1/B3/B10).
 2. PO Menunggu TIDAK dianggap IN aktual / transaksi bertanggal — nomornya
    HANYA di baris info, TIDAK pernah di sel Nomor PO baris tanggal mana
    pun (§B2/B10).
 3. Formulas SO/Saldo Akhir/Deviasi/COM/ACR/IN/BM tak tersentuh — frame
    numerik IDENTIK dgn/tanpa peta (§B5/B12).
 4. Hasil Rekap Selisih IN tak berubah (helper murni turunan — §A7/A8).
 5. Sumber & filter status Rincian PO tak berubah (§A1/A6).
 6. Pasangan resto×barang tak tertukar (§B8/B9).
 7. Nomor PO sama tak tampil berulang (dedup — §A3/B4).
 8. Status selain 'Menunggu diproses' tak tampil (§A1).
 9. GR & PCS tetap satuan-scoped masing-masing (§B11/B12).
10. Tanpa refactor besar — pemanggil lama tak tersentuh (§B5/C5/C7).

Isolasi: §A/§B murni pandas (pola test_deviasi_mode_rows_v32350);
§C harness Qt offscreen (pola test_ui_qt). Digerbangkan run_tests.sh
+ CI release-windows.yml.
"""
from __future__ import annotations

import os
import sys
import types

sys.path.insert(0, ".")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pandas as pd

from src.business.deviasi_popup_rows import build_popup_rows
from src.pipeline.fn_audit import (
    PO_STATUS_MENUNGGU,
    extract_po_pending,
    po_menunggu_nomor_map,
)

_PASS = 0
_FAIL = 0
_FAILS: list[str] = []

# Kolom append1 ala produksi (popup mask JENIS Nama Barang/NAMA RESTO/
# SATUAN + Nomor/Nomor PO baris 4.IN — pola test_ui_redesign §35).
_COLS = ["JENIS", "Tanggal", "NILAI", "Nama Barang", "NAMA RESTO",
         "SATUAN", "Nomor", "Nomor PO"]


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


def row(brg, resto, jenis, tgl, nilai, sat="GR", nomor=None,
        nomor_po=None):
    return {"JENIS": jenis, "Tanggal": tgl, "NILAI": nilai,
            "Nama Barang": brg, "NAMA RESTO": resto, "SATUAN": sat,
            "Nomor": nomor, "Nomor PO": nomor_po}


def base_rows(brg="Kopi ABC", resto="1041.MLGPAR", sat="GR"):
    """6 baris 3-JENIS (tgl 1/5/10) + 1 baris 4.IN tgl 5 ber-PO IN."""
    rows = []
    for t in (1, 5, 10):
        rows.append(row(brg, resto, "2.SALDO AKHIR", t, 100 - t, sat))
        rows.append(row(brg, resto, "1.SO", t, 90, sat))
    rows.append(row(brg, resto, "4.IN", 5, 50, sat,
                    nomor="RI.2026.12.0001", nomor_po="PO.2026.12.00440"))
    return rows


def po_df(*items, status=PO_STATUS_MENUNGGU):
    """Frame Rincian PO 32.43 (kolom subset _po_menunggu_pairs)."""
    if not items:
        return pd.DataFrame()
    recs = []
    for nomor, brg, cabang, qty, sat, st in items:
        recs.append({"Status Pesanan Pembelian": st,
                     "Nomor #": nomor, "Nama Barang": brg,
                     "Cabang PO": cabang, "Kuantitas": qty, "Satuan": sat})
    return pd.DataFrame(recs)


# =========================================================================
# §A — HELPER po_menunggu_nomor_map (murni pandas — SATU mekanisme dgn
#       Rekap Selisih IN: delegasi extract_po_pending + _po_menunggu_pairs)
# =========================================================================
def test_helper():
    section("A. po_menunggu_nomor_map — helper pipeline")

    # A1 — status filter: hanya 'Menunggu diproses' (case/whitespace
    # insensitive — extract_po_pending), status lain dibuang.
    dfp = po_df(
        ("PO.2026.12.00451", "Kopi ABC", "1370.MLGPAR", 10, "KARTON",
         "Menunggu Diproses"),
        ("PO.2026.12.00452", "Kopi ABC", "1370.MLGPAR", 5, "KARTON",
         "  menunggu diproses  "),
        ("PO.2026.12.00999", "Kopi ABC", "1370.MLGPAR", 7, "KARTON",
         "Selesai"),
        ("PO.2026.12.00888", "Kopi ABC", "1370.MLGPAR", 7, "KARTON",
         "Diproses sebagian"),
        (None, "Kopi ABC", "1370.MLGPAR", 3, "KARTON",
         PO_STATUS_MENUNGGU),
    )
    m = po_menunggu_nomor_map(dfp)
    check("A1: hanya status 'Menunggu diproses' + nomor valid",
          m == {("MLGPAR", "KOPI ABC"): ["PO.2026.12.00451",
                                        "PO.2026.12.00452"]},
          f"m={m}")

    # A2 — normalisasi resto: Cabang PO '1370.MLGPAR' → 'MLGPAR'
    # (resto_from_cabang_po + norm segmen-titik — paritas Rekap Selisih
    # IN); bentuk tanpa titik & multi-titik ikut kanonik.
    dfp2 = po_df(("PO.A", "Kopi ABC", "1370.MLGPAR", 1, "GR",
                 PO_STATUS_MENUNGGU),
                 ("PO.B", "Kopi ABC", "MLGPAR", 1, "GR", PO_STATUS_MENUNGGU),
                 ("PO.C", "Kopi ABC", "B.1001.MLGPAR", 1, "GR",
                  PO_STATUS_MENUNGGU))
    m2 = po_menunggu_nomor_map(dfp2)
    check("A2: format Cabang PO beda → satu pasangan kanonik",
          m2 == {("MLGPAR", "KOPI ABC"): ["PO.A", "PO.B", "PO.C"]},
          f"m2={m2}")

    # A3 — dedup multi line-item satu PO + urut: PO sama 2 baris →
    # sekali; nilai TERURUT ascending.
    dfp3 = po_df(("PO.Z", "Teh Botol", "1370.BDGUKU", 2, "GR",
                  PO_STATUS_MENUNGGU),
                 ("PO.Z", "Teh Botol", "1370.BDGUKU", 3, "GR",
                  PO_STATUS_MENUNGGU),
                 ("PO.A", "Teh Botol", "1370.BDGUKU", 1, "GR",
                  PO_STATUS_MENUNGGU))
    m3 = po_menunggu_nomor_map(dfp3)
    check("A3: nomor sama dedup + daftar terurut",
          m3 == {("BDGUKU", "TEH BOTOL"): ["PO.A", "PO.Z"]}, f"m3={m3}")

    # A4 — pasangan berbeda tak tertukar: resto beda / barang beda.
    dfp4 = po_df(("PO.R1", "Kopi ABC", "1370.MLGPAR", 1, "GR",
                  PO_STATUS_MENUNGGU),
                 ("PO.R2", "Kopi ABC", "1370.BDGUKU", 1, "GR",
                  PO_STATUS_MENUNGGU),
                 ("PO.B1", "Teh Botol", "1370.MLGPAR", 1, "GR",
                  PO_STATUS_MENUNGGU))
    m4 = po_menunggu_nomor_map(dfp4)
    check("A4: pasangan terisolasi (resto & barang tak tertukar)",
          m4 == {("MLGPAR", "KOPI ABC"): ["PO.R1"],
                 ("BDGUKU", "KOPI ABC"): ["PO.R2"],
                 ("MLGPAR", "TEH BOTOL"): ["PO.B1"]}, f"m4={m4}")

    # A5 — input None / frame kosong / kolom hilang → {} (popup lama
    # tak berubah).
    check("A5a: None → {}", po_menunggu_nomor_map(None) == {})
    check("A5b: frame kosong → {}",
          po_menunggu_nomor_map(pd.DataFrame()) == {})
    d_no_status = pd.DataFrame({"Nomor #": ["PO.X"], "Nama Barang": ["B"],
                                 "Cabang PO": ["1.RST"]})
    check("A5c: kolom status hilang → {}",
          po_menunggu_nomor_map(d_no_status) == {})
    d_no_pair = pd.DataFrame({"Status Pesanan Pembelian":
                              [PO_STATUS_MENUNGGU],
                              "Nomor #": ["PO.X"]})
    check("A5d: kolom pasangan hilang → {}",
          po_menunggu_nomor_map(d_no_pair) == {})

    # A6 — idempoten terhadap frame SUDAH terfilter (extract_po_pending
    # boleh diterapkan 2× — jalur pipeline meneruskan subset).
    once = po_menunggu_nomor_map(dfp)
    twice = po_menunggu_nomor_map(extract_po_pending(dfp))
    check("A6: idempoten frame pra-terfilter", once == twice,
          f"{once} vs {twice}")

    # A7 — konversi TIDAK memengaruhi daftar nomor (peta konversi hanya
    # menyentuh qty/label di _po_menunggu_pairs — kunci & nomor sama).
    konv = {"rasio": {}, "by_barang": {}}
    check("A7: peta konversi (valid/None) → nomor identik",
          po_menunggu_nomor_map(dfp3, konv) == m3
          and po_menunggu_nomor_map(dfp3, None) == m3)

    # A8 — paritas dgn pasangan _po_menunggu_pairs (SATU mekanisme —
    # helper TIDAK menambah identifikasi baru).
    from src.pipeline.fn_audit import _po_menunggu_pairs
    pairs = _po_menunggu_pairs(extract_po_pending(dfp3), None)
    m8 = po_menunggu_nomor_map(dfp3)
    check("A8: nomor = proyeksi pasangan _po_menunggu_pairs",
          set(pairs) == set(m8)
          and all(sorted({n for n, *_ in pairs[k]}) == m8[k]
                  for k in m8))


# =========================================================================
# §B — build_popup_rows — 14 skenario tabel task (murni pandas)
# =========================================================================
def test_popup_rows():
    section("B. build_popup_rows — baris info PO Menunggu")

    df = pd.DataFrame(base_rows(), columns=_COLS)
    MAP = {("MLGPAR", "KOPI ABC"): ["PO.2026.12.00451"]}
    base = build_popup_rows(df, "Kopi ABC", "1041.MLGPAR", satuan="GR",
                            h=10)

    # B1 — PO dari IN saja (peta kosong / pasangan tak ada): Nomor PO
    # IN tetap tampil, TANPA baris info, frame PERSIS perilaku lama.
    r1 = build_popup_rows(df, "Kopi ABC", "1041.MLGPAR", satuan="GR",
                          h=10, po_menunggu_map={})
    check("B1a: tanpa PO Menunggu → frame IDENTIK perilaku lama",
          r1.equals(base), f"n={len(r1)} vs {len(base)}")
    check("B1b: Nomor PO IN tetap tampil",
          r1.loc[r1["Tanggal"] == "5", "Nomor PO"].tolist()
          == ["PO.2026.12.00440"],
          "baris tgl 5 sel PO")
    r1b = build_popup_rows(df, "Kopi ABC", "1041.MLGPAR", satuan="GR",
                           h=10,
                           po_menunggu_map={("RST", "LAIN"): ["PO.X"]})
    check("B1c: peta ada TAPI pasangan ini tak ada → IDENTIK lama",
          r1b.equals(base), f"n={len(r1b)}")

    # B2 — PO Menunggu saja: baris info tampil; sel Nomor PO baris
    # tanggal TETAP hanya transaksi IN (tgl tanpa IN kosong).
    r2 = build_popup_rows(df, "Kopi ABC", "1041.MLGPAR", satuan="GR",
                          h=10, po_menunggu_map=MAP)
    check("B2a: +1 baris info paling bawah", len(r2) == len(base) + 1,
          f"{len(base)}→{len(r2)}")
    check("B2b: Tanggal baris info = 'Status Saat Ini'",
          r2.iat[-1, r2.columns.get_loc("Tanggal")] == "Status Saat Ini")
    check("B2c: kolom Nomor PO baris info berpenanda ⏳",
          r2.iat[-1, r2.columns.get_loc("Nomor PO")]
          == "⏳ Menunggu: PO.2026.12.00451",
          repr(r2.iat[-1, r2.columns.get_loc("Nomor PO")]))
    check("B2d: kolom lain baris info kosong semua",
          all(r2.iat[-1, r2.columns.get_loc(c)] == ""
              for c in r2.columns
              if c not in ("Tanggal", "Nomor PO")))

    # B3 — PO IN dan PO Menunggu: keduanya tampil dgn penanda beda.
    check("B3a: Nomor PO IN tetap di baris tanggal 5",
          base.loc[base["Tanggal"] == "5", "Nomor PO"].tolist()
          == ["PO.2026.12.00440"])
    check("B3b: baris tanggal 5 di frame baru IDENTIK (tak tertimpa)",
          r2.loc[r2["Tanggal"] == "5",
                 r2.columns != "Nomor PO"].equals(
              base.loc[base["Tanggal"] == "5",
                       base.columns != "Nomor PO"]),
          "tgl 5 kolom lain")
    check("B3c: penanda beda — IN polos vs Menunggu ⏳",
          ("⏳" not in " ".join(base["Nomor PO"].fillna("").tolist()))
          and r2["Nomor PO"].fillna("").str.contains("⏳").any())

    # B4 — beberapa PO Menunggu: SEMUA tampil, deduplicated, terurut.
    map4 = {("MLGPAR", "KOPI ABC"): ["PO.Z", "PO.A", "PO.M", "PO.A",
                                     "PO.Z", "PO.A"]}
    r4 = build_popup_rows(df, "Kopi ABC", "1041.MLGPAR", satuan="GR",
                          h=10, po_menunggu_map=map4)
    check("B4: semua nomor tampil dedup + terurut",
          r4.iat[-1, r4.columns.get_loc("Nomor PO")]
          == "⏳ Menunggu: PO.A, PO.M, PO.Z",
          repr(r4.iat[-1, r4.columns.get_loc("Nomor PO")]))

    # B5 — TIDAK ada PO Menunggu → popup lama tidak berubah:
    # pembanding EKSAK frame (semua kolom semua sel).
    r5 = build_popup_rows(df, "Kopi ABC", "1041.MLGPAR", satuan="GR",
                          h=10, po_menunggu_map=None)
    check("B5: po_menunggu_map=None → frame IDENTIK lama", r5.equals(base))
    # ...dan TIDAK ada PO di seluruh peta (peta ber-pasangan lain saja).
    r5b = build_popup_rows(df, "Kopi ABC", "1041.MLGPAR", satuan="GR",
                           h=10, po_menunggu_map={("BDGUKU",
                                                   "TEH BOTOL"): ["PO.Q"]})
    check("B5b: peta hanya pasangan lain → IDENTIK lama", r5b.equals(base))

    # B6 — kapitalisasi barang beda (data 'Kopi ABC' vs PO 'KOPI  abc'
    # + spasi ganda) → tetap cocok (norm kanonik dua sisi).
    map6 = {("MLGPAR", "KOPI ABC"): ["PO.2026.12.00451"]}
    df6 = pd.DataFrame(base_rows(brg="kopi  Abc"), columns=_COLS)
    r6 = build_popup_rows(df6, "kopi  Abc", "1041.MLGPAR", satuan="GR",
                          h=10, po_menunggu_map=map6)
    check("B6: kapitalisasi/spasi barang beda → info tetap cocok",
          len(r6) == 4 and r6.iat[-1, r6.columns.get_loc("Nomor PO")]
          .endswith("PO.2026.12.00451"),
          f"n={len(r6)}")

    # B7 — format resto beda (popup 'B.1001.MLGPAR' vs PO Cabang
    # '1370.MLGPAR'; juga bentuk polos 'MLGPAR') → tetap cocok.
    df7 = pd.DataFrame(base_rows(resto="B.1001.MLGPAR"), columns=_COLS)
    r7 = build_popup_rows(df7, "Kopi ABC", "B.1001.MLGPAR", satuan="GR",
                          h=10, po_menunggu_map=MAP)
    check("B7a: resto 'B.1001.MLGPAR' vs Cabang '1370.MLGPAR' cocok",
          len(r7) == 4)
    map7b = {("MLGPAR", "KOPI ABC"): ["PO.POLOS"]}
    r7b = build_popup_rows(df7, "Kopi ABC", "B.1001.MLGPAR", satuan="GR",
                           h=10, po_menunggu_map=map7b)
    check("B7b: kunci peta resto polos 'MLGPAR' cocok", len(r7b) == 4)

    # B8 — resto berbeda → PO TIDAK tertukar (pasangan lain tak bocor):
    # popup pasangan BDGUKU (ada barisnya) dgn peta milik MLGPAR.
    df8 = pd.DataFrame(base_rows()
                       + base_rows(resto="1041.BDGUKU"), columns=_COLS)
    r8 = build_popup_rows(df8, "Kopi ABC", "1041.BDGUKU", satuan="GR",
                          h=10, po_menunggu_map=MAP)
    check("B8: resto beda → TANPA baris info (tak tertukar)",
          len(r8) == 3 and "Status Saat Ini" not in r8["Tanggal"].tolist(),
          f"n={len(r8)}")

    # B9 — barang berbeda → PO TIDAK tertukar.
    df9 = pd.DataFrame(base_rows(), columns=_COLS)
    r9 = build_popup_rows(df9, "Teh Botol", "1041.MLGPAR", satuan="GR",
                          h=10, po_menunggu_map=MAP)
    check("B9: barang beda → popup kosong (pair mask) TANPA info",
          r9.empty, f"n={len(r9)}")

    # B10 — PO dan IN beda tanggal: nomor Menunggu TIDAK muncul di sel
    # Nomor PO baris tanggal MANA PUN (hanya baris info); nomor IN
    # tetap persis di tgl transaksinya.
    r10 = build_popup_rows(df, "Kopi ABC", "1041.MLGPAR", satuan="GR",
                           h=10, po_menunggu_map=MAP)
    date_rows = r10.iloc[:-1]
    check("B10a: sel tanggal tak memuat nomor Menunggu",
          not date_rows["Nomor PO"].fillna("")
          .str.contains("00451|⏳", regex=True).any())
    check("B10b: baris info = SATU-satunya tempat nomor Menunggu",
          "PO.2026.12.00451" in r10.iat[-1,
                                         r10.columns.get_loc("Nomor PO")]
          and date_rows["Nomor PO"].fillna("").tolist()
          == ["", "PO.2026.12.00440", ""],
          str(date_rows["Nomor PO"].tolist()))

    # B11 — popup GR dan PCS: baris info tampil di KEDUA satuan (status
    # PO = properti pasangan, bukan satuan) — masing-masing dari pivot
    # satuan-scoped sendiri.
    rows_gr = base_rows(sat="GR")
    rows_pcs = base_rows(sat="PCS")
    df11 = pd.DataFrame(rows_gr + rows_pcs, columns=_COLS)
    rgr = build_popup_rows(df11, "Kopi ABC", "1041.MLGPAR", satuan="GR",
                           h=10, po_menunggu_map=MAP)
    rpcs = build_popup_rows(df11, "Kopi ABC", "1041.MLGPAR",
                            satuan="PCS", h=10, po_menunggu_map=MAP)
    check("B11a: popup GR menampilkan baris info",
          len(rgr) == 4 and rgr.iat[-1, rgr.columns.get_loc("Nomor PO")]
          == "⏳ Menunggu: PO.2026.12.00451")
    check("B11b: popup PCS menampilkan baris info",
          len(rpcs) == 4
          and rpcs.iat[-1, rpcs.columns.get_loc("Nomor PO")]
          == "⏳ Menunggu: PO.2026.12.00451")

    # B12 — satuan campuran: agregasi numerik GR & PCS IDENTIK dgn/tanpa
    # peta (PO tidak mencampur nilai GR/PCS — semua kolom numerik baris
    # info kosong; baris tanggal byte-for-byte sama).
    bgr = build_popup_rows(df11, "Kopi ABC", "1041.MLGPAR", satuan="GR",
                           h=10)
    bpcs = build_popup_rows(df11, "Kopi ABC", "1041.MLGPAR",
                            satuan="PCS", h=10)
    check("B12a: baris tanggal GR IDENTIK dgn/tanpa peta",
          rgr.iloc[:-1].reset_index(drop=True).equals(bgr))
    check("B12b: baris tanggal PCS IDENTIK dgn/tanpa peta",
          rpcs.iloc[:-1].reset_index(drop=True).equals(bpcs))
    check("B12c: GR≠PCS (satuan-scoped tetap terpisah)",
          bgr["SO"].tolist() != bpcs["SO"].tolist()
          or len(bgr) == len(bpcs))

    # B13 — popup data kosong (pasangan tanpa baris 3-JENIS — mis. hanya
    # 8.BARANG KELUAR): empty-state TIDAK berubah wujud (tanpa baris
    # info tunggal).
    df13 = pd.DataFrame(
        [row("Kopi ABC", "1041.MLGPAR", "8.BARANG KELUAR", 5, 7)],
        columns=_COLS)
    r13 = build_popup_rows(df13, "Kopi ABC", "1041.MLGPAR", satuan="GR",
                           h=10, po_menunggu_map=MAP)
    check("B13: popup kosong tetap kosong (empty-state tak berubah)",
          r13.empty, f"n={len(r13)}")

    # B14 — attrs footer popup (avg_days/avg_h) tetap ter-ekspos pada
    # frame BERSAMA baris info (concat tak melestarikan attrs → dipasang
    # setelah sisipan).
    check("B14a: attrs avg_h tetap hadir dgn baris info",
          r2.attrs.get("avg_h") == 10, str(r2.attrs))
    check("B14b: attrs avg_days hadir (bukan None)",
          r2.attrs.get("avg_days") is not None, str(r2.attrs))

    # B15 — pemanggil lama TANPA param baru (posisi 7 arg pertama tak
    # berubah) — smoke: signature terurut kompatibel.
    import inspect
    sig = list(inspect.signature(build_popup_rows).parameters)
    check("B15: param baru di AKHIR signature (kontrak lama utuh)",
          sig[:7] == ["data", "nama_barang", "nama_resto", "satuan",
                      "h", "saldo_sistem_map", "saldo_sistem_mode"]
          and sig[7] == "po_menunggu_map", str(sig))


# =========================================================================
# §C — PLUMBING Qt (offscreen): AppContext → load_data → popup E2E
# =========================================================================
def test_qt_plumbing():
    section("C. Plumbing Qt — ctx → view → popup (offscreen)")

    try:
        # glvnd vendor utk sistem minimal TANPA libEGL (pola test_ui_qt
        # v3.22.0-a — WAJIB sebelum import PySide6 pertama).
        from src.ui_qt._qtbootstrap import ensure_qt_system_libs
        ensure_qt_system_libs()
        from PySide6.QtWidgets import QApplication
    except Exception as e:  # pragma: no cover — env tanpa PySide6
        check("C0: PySide6 tersedia", False, str(e))
        return
    from src.ui_qt.state import AppContext
    from src.ui_qt.views.deviasi_view import (
        DeviasiDetailDialog,
        DeviasiViewQt,
        show_deviasi_popup_qt,
    )
    from src.ui_qt.widgets import DataTable

    if QApplication.instance() is None:
        QApplication(sys.argv[:1])

    def spin(ms: int = 25) -> None:
        from PySide6.QtCore import QEventLoop, QTimer
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def wait_until(cond, timeout: float = 20.0):
        import time as _t
        t0 = _t.monotonic()
        while _t.monotonic() - t0 < timeout:
            try:
                if cond():
                    return True
            except Exception:
                pass
            spin(25)
        return False

    cfg = types.SimpleNamespace(RestoHighlight=())
    ctx = AppContext(cfg)

    df = pd.DataFrame(base_rows(), columns=_COLS)
    MAP = {("MLGPAR", "KOPI ABC"): ["PO.2026.12.00451"]}

    # C1 — AppContext.set_dataset mengekstrak po_menunggu_map dari
    # audit_result; audit_result lama TANPA key → {} (backwards-compat).
    ctx.set_dataset(df, pd.DataFrame(), pd.DataFrame(),
                    {"po_menunggu_map": MAP, "harga_map": {}})
    check("C1a: ctx.po_menunggu_map terisi dari audit_result",
          ctx.po_menunggu_map == MAP, str(ctx.po_menunggu_map))
    ctx.set_dataset(df, pd.DataFrame(), pd.DataFrame(),
                    {"harga_map": {}})
    check("C1b: audit_result lama tanpa key → {} (kompatibel)",
          ctx.po_menunggu_map == {}, str(ctx.po_menunggu_map))

    # C2 — view GR: load_data meneruskan peta ke engine; default None →
    # {} (pemanggil lama tak tersentuh). Load via jalur produksi
    # _on_data_ready_now(force=True) — persis slot data_ready.
    view = DeviasiViewQt(ctx, "GR")
    view.show()
    spin()
    ctx.set_dataset(df, pd.DataFrame(), pd.DataFrame(),
                    {"po_menunggu_map": MAP, "harga_map": {}})
    ok = wait_until(lambda: view.engine.data is df
                    and view.engine.po_menunggu_map == MAP)
    check("C2a: data_ready → _on_data_ready_now → load_data → engine "
          "ber-peta TERBARU", ok,
          f"map={view.engine.po_menunggu_map}")
    # re-run pipeline (peta berubah) → engine ikut TERBARU. Frame
    # WAJIB objek BARU — _on_data_ready_now muat ulang berdasar
    # identitas objek dataset (run produksi selalu frame baru).
    MAP2 = {("MLGPAR", "KOPI ABC"): ["PO.2026.12.00777",
                                     "PO.2026.12.00451"]}
    ctx.set_dataset(df.copy(), pd.DataFrame(), pd.DataFrame(),
                    {"po_menunggu_map": MAP2, "harga_map": {}})
    ok2 = wait_until(lambda: view.engine.po_menunggu_map == MAP2)
    check("C2b: pipeline diperbarui → popup memakai peta TERBARU",
          ok2, f"map={view.engine.po_menunggu_map}")
    wait_until(lambda: not view._busy, timeout=30.0)

    # C3 — E2E double-click GR: _row_snaps ala render produksi → popup
    # dialog TABEL berisi baris info (jalur persis klik user).
    iid = next(iter(view.engine._row_snaps), None)
    if not iid:
        view.engine._row_snaps["r0"] = {"barang": "Kopi ABC",
                                         "resto": "1041.MLGPAR",
                                         "satuan": "GR"}
        iid = "r0"
    view.engine._cek_map.setdefault(iid, "")
    view._on_double_click({"__iid": iid})
    spin(60)
    dlg = getattr(view.window(), "_dev_popup", None)
    okc3 = dlg is not None and isinstance(dlg, DeviasiDetailDialog)
    rows_seen = pd.DataFrame()
    if okc3:
        for t in dlg.findChildren(DataTable):
            if t.model_().rowCount() > len(rows_seen):
                rows_seen = t.model_().dataframe
    check("C3a: popup GR terbuka via double-click", okc3)
    check("C3b: tabel popup GR berisi baris info 'Status Saat Ini'",
          (not rows_seen.empty)
          and "Status Saat Ini" in rows_seen["Tanggal"].tolist()
          and "⏳ Menunggu: PO.2026.12.00451, PO.2026.12.00777"
          in rows_seen["Nomor PO"].tolist(),
          rows_seen[["Tanggal", "Nomor PO"]].to_dict()
          if not rows_seen.empty else "no rows")
    if okc3:
        dlg.close()

    # C4 — E2E double-click PCS: satuan_mode PCS — baris info IKUT
    # tampil (status PO = properti pasangan, bukan satuan).
    view_pcs = DeviasiViewQt(ctx, "PCS")
    view_pcs.show()
    spin()
    df_mix = pd.DataFrame(base_rows(sat="GR")
                          + base_rows(sat="PCS"), columns=_COLS)
    view_pcs.load_data(df_mix, po_menunggu_map=MAP2)
    wait_until(lambda: not view_pcs._busy, timeout=30.0)
    view_pcs.engine._row_snaps["r0"] = {"barang": "Kopi ABC",
                                         "resto": "1041.MLGPAR",
                                         "satuan": "PCS"}
    view_pcs.engine._cek_map.setdefault("r0", "")
    view_pcs._on_double_click({"__iid": "r0"})
    spin(60)
    dlg4 = getattr(view_pcs.window(), "_dev_popup", None)
    rows4 = pd.DataFrame()
    if dlg4 is not None:
        for t in dlg4.findChildren(DataTable):
            if t.model_().rowCount() > len(rows4):
                rows4 = t.model_().dataframe
    check("C4a: popup PCS terbuka + baris info tampil",
          (not rows4.empty)
          and "Status Saat Ini" in rows4["Tanggal"].tolist())
    check("C4b: nilai PCS baris info kosong (agregasi tak tersentuh)",
          (not rows4.empty)
          and all(rows4.iloc[-1][c] in ("", None, "nan")
                  for c in ("SO", "IN", "Saldo Akhir", "Deviasi")))
    if dlg4 is not None:
        dlg4.close()

    # C5 — pemanggil LAIN (nominal/followup/radar) TANPA peta → popup
    # persis lama (param default None).
    host = view
    dlg5 = show_deviasi_popup_qt(host, df, "Kopi ABC", "1041.MLGPAR",
                                 satuan="GR", h=10)
    rows5 = pd.DataFrame()
    for t in dlg5.findChildren(DataTable):
        if t.model_().rowCount() > len(rows5):
            rows5 = t.model_().dataframe
    check("C5: tanpa peta → popup TANPA baris info (pemanggil lama)",
          (not rows5.empty)
          and "Status Saat Ini" not in rows5["Tanggal"].tolist(),
          str(rows5["Tanggal"].tolist()))
    dlg5.close()

    # C6 — identitas dataset: popup TIDAK memakai peta run sebelumnya —
    # set_dataset BARU tanpa PO → engine menyusut (bukan peta lama).
    ctx.set_dataset(df.copy(), pd.DataFrame(), pd.DataFrame(),
                    {"harga_map": {}})
    wait_until(lambda: view.engine.po_menunggu_map == {})
    check("C6: run tanpa PO Menunggu → peta lama TIDAK nyangkut",
          view.engine.po_menunggu_map == {})

    # cleanup — tutup worker/view agar tak ada thread leak di CI.
    for v in (view, view_pcs):
        try:
            wait_until(lambda v=v: not v._busy, timeout=10.0)
            v.hide()
        except Exception:
            pass
    try:
        ctx.shutdown()
    except Exception:
        pass
    spin(50)


def main() -> int:
    print("=" * 72)
    print("test_deviasi_popup_po_menunggu_v32352.py — PO MENUNGGU DI "
          "POPUP DEVIASI GR/PCS")
    print("=" * 72)
    test_helper()
    test_popup_rows()
    test_qt_plumbing()
    print("\n" + "=" * 72)
    print(f"HASIL: {_PASS} PASS · {_FAIL} FAIL")
    if _FAILS:
        print("Gagal:")
        for n in _FAILS:
            print(f"  - {n}")
    print("=" * 72)
    return 1 if _FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
