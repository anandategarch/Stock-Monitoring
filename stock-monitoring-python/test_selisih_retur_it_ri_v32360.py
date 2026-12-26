"""test_selisih_retur_it_ri_v32360.py — REKAP SELISIH IN: RETUR 42.15,
RI, IT (v3.23.60) — regresi 11 skenario task §5.

§A  UNIT build_keterangan_column — Retur ±(tanda), ABS tidak sama,
    nol bukan retur, prioritas P1–P5, toleransi desimal, bk None
    (pemanggil lama), bukti RI/IT/GIS
§B  MAP 42.15 — _extract_append1_maps (bk_map: agregasi multi-baris
    42.15 tanggal sama + artifact NILAI=0 dibuang + kunci resto
    berbeda TIDAK tercampur) + _extract_gis_terima_map (agregasi,
    nol dibuang, pasangan berbeda terpisah)
§C  FN_4215 — side "kirim" → NAMA RESTO dari Gudang PENGIRIM;
    side "terima" → NAMA RESTO dari Gudang TUJUAN (bukti GIS resto
    lain — task §3 "Gudang Pengirim dan Gudang Tujuan")
§D  PIPELINE END-TO-END — fn_audit (Qty BK per resto — barang sama
    resto beda TIDAK cocok) + engine _compute_base: keterangan per
    baris 5 pasangan (Retur/Selisih/Belum Terima Gis/Selisih
    Kiriman/Kemungkinan GIS dari Resto Lain) + angka sumber utuh
    (paritas bukti ON vs OFF: SEMUA kolom identik kecuali Keterangan)
§E  KONSISTENSI UI == ANALISA == EXPORT + render Qt offscreen
    (keterangan sama di tabel utama, analisa, dan export Excel)

Jalankan: QT_QPA_PLATFORM=offscreen python3 test_selisih_retur_it_ri_v32360.py
"""
import os
import sys

import pandas as pd

from src.business.export_sheets import (
    SELISIH_EXPORT_COLUMNS,
    build_selisih_export_df,
)
from src.business.keterangan_selisih import (
    KETERANGAN_BELUM_INPUT_BM,
    KETERANGAN_BELUM_TERIMA_GIS,
    KETERANGAN_GIS_RESTO_LAIN,
    KETERANGAN_RETUR,
    KETERANGAN_SELISIH,
    KETERANGAN_SELISIH_KIRIMAN,
    KOLOM_KETERANGAN,
    build_keterangan_column,
)

# OFFSCREEN WAJIB di-set SEBELUM import PySide6 pertama (pola §F
# test_keterangan_selisih_v32358).
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()
except Exception:
    pass

_PASS = 0
_FAIL = 0


def section(title: str) -> None:
    print(f"\n== {title} ==")


def check(desc: str, cond, detail: str = "") -> bool:
    global _PASS, _FAIL
    if bool(cond):
        _PASS += 1
        print(f"  PASS  {desc}")
    else:
        _FAIL += 1
        print(f"  FAIL  {desc}" + (f"  [{detail}]" if detail else ""))
    return bool(cond)


# ------------------------------- §A ---------------------------------
def sec_a_unit() -> None:
    section("A. UNIT build_keterangan_column — Retur/RI/IT/GIS")
    check("A1 (§5.1) Selisih +20 & Qty BK −20 → 'Retur'",
          build_keterangan_column([0.0], [0.0], [0.0], [0.0], [20.0],
                                 qty_bk=[-20.0]) == [KETERANGAN_RETUR])
    check("A2 (§5.2) Selisih −20 & Qty BK +20 → 'Retur'",
          build_keterangan_column([0.0], [20.0], [0.0], [0.0], [-20.0],
                                 qty_bk=[20.0]) == [KETERANGAN_RETUR])
    check("A3 (§5.3) ABS tidak sama (20 vs 15) → BUKAN Retur "
          "(BM 0 + IN 20 → 'Belum input Barang Masuk')",
          build_keterangan_column([0.0], [20.0], [0.0], [0.0], [-20.0],
                                 qty_bk=[15.0])
          == [KETERANGAN_BELUM_INPUT_BM])
    check("A3b ABS hampir sama TAPI di luar toleransi (20 vs 20.001) → "
          "BUKAN Retur (toleransi _EPS 0.0001 — tidak melebar)",
          build_keterangan_column([0.0], [20.0], [0.0], [0.0], [-20.0],
                                 qty_bk=[20.001])
          == [KETERANGAN_BELUM_INPUT_BM])
    check("A3c desimal: Selisih 2.5 & BK 2.5 → 'Retur' (toleransi aman)",
          build_keterangan_column([0.0], [0.0], [0.0], [0.0], [2.5],
                                 qty_bk=[2.5]) == [KETERANGAN_RETUR])
    check("A4 (§5.4) nol bukan retur: sel 0 & BK 0 → sel kosong",
          build_keterangan_column([5.0], [5.0], [0.0], [0.0], [0.0],
                                 qty_bk=[0.0]) == [""])
    check("A4b nol bukan retur: sel 0 & BK 5 (BM cocok) → sel kosong "
          "(bukan 'Retur')",
          build_keterangan_column([5.0], [5.0], [0.0], [0.0], [0.0],
                                 qty_bk=[5.0]) == [""])
    check("A5 prioritas §4.1: Retur MENANG atas 'Belum input BM' "
          "(BM 0 + IN 10 + BK 10)",
          build_keterangan_column([0.0], [10.0], [0.0], [0.0], [-10.0],
                                 qty_bk=[10.0]) == [KETERANGAN_RETUR])
    check("A6 prioritas §4.1: Retur MENANG atas 'Belum Terima Gis' "
          "(BM 20 + IN 0 + BK 20 + bukti RI)",
          build_keterangan_column([20.0], [0.0], [0.0], [0.0], [20.0],
                                 qty_bk=[20.0], ri_ctx=[True])
          == [KETERANGAN_RETUR])
    check("A7 (§5.7) RI terbukti: BM 10 + IN 0 + ri_ctx → "
          "'Belum Terima Gis'",
          build_keterangan_column([10.0], [0.0], [0.0], [0.0], [10.0],
                                 ri_ctx=[True])
          == [KETERANGAN_BELUM_TERIMA_GIS])
    check("A7b (§5.7) RI TIDAK terbukti: tanpa ri_ctx → 'Selisih' "
          "(jangan tuduh tanpa bukti — task §2)",
          build_keterangan_column([10.0], [0.0], [0.0], [0.0], [10.0])
          == [KETERANGAN_SELISIH])
    check("A8 (§5.8) dokumen IT TIDAK otomatis 'Belum Terima GIS': "
          "BM 10 + IN 0 + it_ctx → 'Selisih Kiriman'",
          build_keterangan_column([10.0], [0.0], [0.0], [0.0], [10.0],
                                 it_ctx=[True])
          == [KETERANGAN_SELISIH_KIRIMAN])
    check("A8b IT tanpa selisih-penerimaan (BM 5, IN 5) → sel kosong "
          "(diagnosis tidak menuduh baris cocok)",
          build_keterangan_column([5.0], [5.0], [0.0], [0.0], [0.0],
                                 it_ctx=[True]) == [""])
    check("A9 (§5.9) GIS resto lain DIDUKUNG data (gis_ctx qty ≠ 0) → "
          "'Kemungkinan GIS dari Resto Lain'",
          build_keterangan_column([10.0], [0.0], [0.0], [0.0], [10.0],
                                 gis_ctx=[10.0])
          == [KETERANGAN_GIS_RESTO_LAIN])
    check("A9b GIS TANPA data (gis_ctx 0) + tanpa bukti lain → "
          "'Selisih' (tidak mengarang GIS resto lain)",
          build_keterangan_column([10.0], [0.0], [0.0], [0.0], [10.0],
                                 gis_ctx=[0.0]) == [KETERANGAN_SELISIH])
    check("A10 bk NaN dibaca 0 (baris tanpa 42.15) → bukan Retur",
          build_keterangan_column([0.0], [20.0], [0.0], [0.0], [-20.0],
                                 qty_bk=[float("nan")])
          == [KETERANGAN_BELUM_INPUT_BM])
    check("A11 pemanggil LAMA tanpa param bukti (5 arg) → perilaku "
          "tanpa-bukti: BM 0 + IN 10 → 'Belum input BM'",
          build_keterangan_column([0.0], [10.0], [0.0], [0.0], [-10.0])
          == [KETERANGAN_BELUM_INPUT_BM])
    check("A12 baris campuran: satu panggilan multi-baris tiap baris "
          "diagnosis sendiri (Retur/Selisih Kiriman/kosong)",
          build_keterangan_column(
              [20.0, 20.0, 5.0], [0.0, 0.0, 5.0], [0.0, 0.0, 0.0],
              [0.0, 0.0, 0.0], [20.0, 17.0, 0.0],
              qty_bk=[20.0, 3.0, 0.0],
              it_ctx=[False, False, False])
          == [KETERANGAN_RETUR, KETERANGAN_SELISIH_KIRIMAN, ""])


# ------------------------------- §B ---------------------------------
def sec_b_maps() -> None:
    section("B. MAP 42.15 — bk_map & gis_terima_map")
    from src.main import _extract_append1_maps, _extract_gis_terima_map

    # (§5.6) Beberapa transaksi 42.15 pada tanggal yang sama
    # DIJUMLAHKAN dengan benar (8 + 12 = 20).
    append1 = pd.DataFrame({
        "JENIS": ["8.BARANG KELUAR", "8.BARANG KELUAR",
                  "8.BARANG KELUAR", "SALDO AWAL"],
        "NAMA RESTO": ["SBYKET", "SBYKET", "MLGPAR", "MLGPAR"],
        "Nama Barang": ["GULA PASIR", "GULA PASIR", "GULA PASIR",
                        "BERAS"],
        "Tanggal": [5, 5, 5, 1],
        "NILAI": [8.0, 12.0, 0.0, 100.0],
    })
    sa, bk = _extract_append1_maps(append1)
    _ = sa   # peta SA tidak dipakai skenario ini (hanya bk_map)
    check("B1 (§5.6) dua baris 42.15 tgl sama (8+12) → Σ 20 di bk_map",
          bk.get(("SBYKET", "GULA PASIR", 5)) == 20.0, str(bk))
    check("B2 artifact NILAI=0 dibuang (baris MLGPAR tak masuk peta)",
          ("MLGPAR", "GULA PASIR", 5) not in bk, str(bk))
    # (§5.5) Barang sama tetapi resto berbeda → kunci TIDAK tercampur:
    # bk_map hanya memuat (SBYKET, GULA PASIR, 5) — pasangan
    # (MLGPAR, GULA PASIR, 5) tidak pernah melihat nilai BK resto lain.
    check("B3 (§5.5) kunci resto BERBEDA tidak tercampur — lookup "
          "(MLGPAR, GULA PASIR, 5) tidak ada",
          ("MLGPAR", "GULA PASIR", 5) not in bk, str(bk))

    gis_df = pd.DataFrame({
        "NAMA RESTO": ["MLGPAR", "MLGPAR", "MLGPAR", "SBYKET"],
        "Nama Barang": ["TEH", "TEH", "BERAS", "TEH"],
        "Tanggal": [5, 5, 6, 5],
        "Value": [4.0, 6.0, 0.0, 3.0],
    })
    gis = _extract_gis_terima_map(gis_df)
    check("B4 gis_terima_map agregasi 4+6 → 10 utk (MLGPAR, TEH, 5)",
          gis.get(("MLGPAR", "TEH", 5)) == 10.0, str(gis))
    check("B5 gis_terima_map nol dibuang + pasangan lain terpisah",
          ("MLGPAR", "BERAS", 6) not in gis
          and gis.get(("SBYKET", "TEH", 5)) == 3.0, str(gis))
    check("B6 defensif: frame None / kosong → peta kosong",
          _extract_gis_terima_map(None) == {}
          and _extract_gis_terima_map(pd.DataFrame()) == {})
    check("B7 defensif: frame tanpa kolom → peta kosong (tanpa crash)",
          _extract_gis_terima_map(pd.DataFrame({"A": [1]})) == {})


# ------------------------------- §C ---------------------------------
def sec_c_fn4215() -> None:
    section("C. FN_4215 — side kirim (Pengirim) vs terima (Tujuan)")
    import src.pipeline.fn_4215 as m4215

    prom = pd.DataFrame({
        "Tanggal": [pd.Timestamp("2026-12-05")] * 3,
        "Gudang Pengirim": ["MALANG (MLGPAR)"] * 3,
        "Gudang Tujuan": ["SURABAYA (SBYKET)", "SURABAYA (SBYKET)",
                          "MALANG (MLGPAR)"],
        "Nama Barang": ["GULA PASIR", "TEH", "BERAS"],
        "Kts Diterima": [8.0, 5.0, 2.0],
    })
    _orig = m4215.fn_combine_folder
    m4215.fn_combine_folder = lambda *a, **k: prom.copy()
    try:
        kirim = m4215.fn_4215("folder", "kirim")
        terima = m4215.fn_4215("folder", "terima")
    finally:
        m4215.fn_combine_folder = _orig
    check("C1 side 'kirim': NAMA RESTO dari Gudang PENGIRIM (semua "
          "MLGPAR) — sumber Qty BK existing",
          kirim["NAMA RESTO"].tolist() == ["MLGPAR"] * 3
          and kirim["Value"].tolist() == [8.0, 5.0, 2.0],
          str(kirim.to_dict("list")))
    check("C2 side 'terima': NAMA RESTO dari Gudang TUJUAN (SBYKET, "
          "SBYKET, MLGPAR) — bukti GIS dari resto lain (task §3)",
          terima["NAMA RESTO"].tolist() == ["SBYKET", "SBYKET",
                                            "MLGPAR"]
          and terima["Value"].tolist() == [8.0, 5.0, 2.0],
          str(terima.to_dict("list")))
    check("C3 tanggal day-of-month utk kedua sisi (5)",
          kirim["Tanggal"].tolist() == [5, 5, 5]
          and terima["Tanggal"].tolist() == [5, 5, 5])


# ---------------- fixture pipeline end-to-end (§D) -------------------
_PAIRS = [("GULA PASIR", "MLGPAR"),   # A: tanpa bukti → 'Selisih'
          ("GULA PASIR", "SBYKET"),   # B: bk 20 → 'Retur'
          ("BERAS", "MLGPAR"),        # C: bukti RI → 'Belum Terima Gis'
          ("KOPI", "MLGPAR"),         # D: konteks IT → 'Selisih Kiriman'
          ("TEH", "MLGPAR")]          # E: GIS terima → 'GIS Resto Lain'


def _rekap() -> pd.DataFrame:
    rows = []
    for b, r in _PAIRS:
        rows.append({"NAMA RESTO": r, "Nama Barang": b, "JENIS": "SO",
                     "Tanggal": 1, "Value": 100.0})
        rows.append({"NAMA RESTO": r, "Nama Barang": b, "JENIS": "SO",
                     "Tanggal": 5, "Value": 100.0})
    for b, r in _PAIRS:
        rows.append({"NAMA RESTO": r, "Nama Barang": b,
                     "JENIS": "BARANG MASUK", "Tanggal": 5,
                     "Value": 20.0})
    return pd.DataFrame(rows)


def _in_detail() -> pd.DataFrame:
    """Dokumen RI. utk BERAS/MLGPAR tgl 3 + IT. utk KOPI/MLGPAR tgl 2
    (bukti pasangan tanggal LAIN — bukti konteks TIDAK terikat tanggal
    baris)."""
    return pd.DataFrame({
        "NAMA RESTO": ["MLGPAR", "MLGPAR"],
        "Nama Barang": ["BERAS", "KOPI"],
        "Tanggal": [3, 2],
        "Value": [50.0, 30.0],
        "Nomor": ["RI.2026.12.100", "IT.2026.12.200"],
        "Nomor PO": [None, None],
        "#Tgl/Jam Pembuatan IT": [None, None],
        "SOURCE IN": ["32.24", "42.05"],
        "JENIS": ["IN", "IN"],
    })


def _bk_append1() -> pd.DataFrame:
    """42.15 Kirim SBYKET tgl 5 = 8 + 12 (dua transaksi dijumlahkan)."""
    return pd.DataFrame({
        "JENIS": ["8.BARANG KELUAR", "8.BARANG KELUAR"],
        "NAMA RESTO": ["SBYKET", "SBYKET"],
        "Nama Barang": ["GULA PASIR", "GULA PASIR"],
        "Tanggal": [5, 5],
        "NILAI": [8.0, 12.0],
    })


def _gis_df() -> pd.DataFrame:
    """42.15 Terima TEH → MLGPAR tgl 5 = 20 (GIS dari resto lain)."""
    return pd.DataFrame({
        "NAMA RESTO": ["MLGPAR"],
        "Nama Barang": ["TEH"],
        "Tanggal": [5],
        "Value": [20.0],
    })


def _data_map() -> pd.DataFrame:
    return pd.DataFrame({
        "Nama Barang": [p[0] for p in _PAIRS],
        "NAMA RESTO": [p[1] for p in _PAIRS],
        "SATUAN": ["GR"] * len(_PAIRS),
        "KATEGORI": ["DEVIASI"] * len(_PAIRS),
    })


def _eng():
    from src.business.in_selisih_engine import InSelisihEngineMixin

    class _E(InSelisihEngineMixin):
        pass

    e = _E()
    e._satuan_map = {}
    e._kategori_map = {}
    e._cell_tags = True
    e._cached_base = None
    e._cached_base_data = None
    e._cached_base_detail = None
    e._cached_base_audit = None
    e.audit_result = None
    e.in_detail = None
    return e


def _ket_of(base, resto, barang, tgl):
    f = base[(base["Resto"] == resto)
             & (base["Nama Barang"] == barang)
             & (pd.to_numeric(base["Tanggal"],
                              errors="coerce") == tgl)]
    if f.empty:
        return None
    return f.iloc[0][KOLOM_KETERANGAN]


def sec_d_pipeline() -> None:
    section("D. PIPELINE end-to-end — fn_audit Qty BK + engine base")
    from src.main import _extract_append1_maps, _extract_gis_terima_map
    from src.pipeline.fn_audit import build_audit_from_app

    rekap = _rekap()
    det = _in_detail()
    _sa, bk = _extract_append1_maps(_bk_append1())
    gis_map = _extract_gis_terima_map(_gis_df())

    audit_df, kpi, _desc = build_audit_from_app(
        rekap, det, bk_map=bk, period=(2026, 12))

    # fn_audit Qty BK: hanya baris (SBYKET, GULA PASIR, 5) ber-20;
    # (MLGPAR, GULA PASIR, 5) NaN — barang sama resto beda TIDAK cocok.
    bkb = audit_df[(audit_df["Resto"] == "SBYKET")
                   & (audit_df["Nama Item"] == "GULA PASIR")
                   & (audit_df["Tanggal"] == 5)]["Qty BK"]
    bka = audit_df[(audit_df["Resto"] == "MLGPAR")
                   & (audit_df["Nama Item"] == "GULA PASIR")
                   & (audit_df["Tanggal"] == 5)]["Qty BK"]
    check("D1 (§5.5/§5.6) fn_audit Qty BK baris SBYKET = 20 "
          "(Σ 8+12) — barang sama resto lain (MLGPAR) NaN",
          (len(bkb) == 1 and float(bkb.iloc[0]) == 20.0
           and bool(pd.isna(bka.iloc[0])) if len(bka) else True),
          f"bkB={bkb.tolist()} bkA={bka.tolist()}")

    # engine base dengan SEMUA bukti (in_detail + gis map)
    e = _eng()
    data = _data_map()
    e.data = data
    e.audit_df = audit_df
    e.in_detail = det
    e.audit_result = {"df": audit_df, "konversi_map": None,
                      "gis_terima_map": gis_map}
    e._ensure_maps(data)
    base = e._compute_base(data, audit_df, det)

    exp = {
        # (§5.5) resto MLGPAR tak melihat BK SBYKET → tanpa bukti → Selisih
        ("MLGPAR", "GULA PASIR", 5): KETERANGAN_SELISIH,
        # (§5.1/§5.6) retur: |20| == |Σ BK 20| → Retur
        ("SBYKET", "GULA PASIR", 5): KETERANGAN_RETUR,
        # bukti dokumen RI. (tanggal lain — bukti pasangan)
        ("MLGPAR", "BERAS", 5): KETERANGAN_BELUM_TERIMA_GIS,
        ("MLGPAR", "KOPI", 5): KETERANGAN_SELISIH_KIRIMAN,
        ("MLGPAR", "TEH", 5): KETERANGAN_GIS_RESTO_LAIN,
        # baris IN tanpa BM rekap (bukti dok. tanggal lain) → P2 lama
        ("MLGPAR", "BERAS", 3): KETERANGAN_BELUM_INPUT_BM,
        ("MLGPAR", "KOPI", 2): KETERANGAN_BELUM_INPUT_BM,
    }
    for (r, b, t), want in exp.items():
        check(f"D2 keterangan ({b}, {r}, t{t}) == '{want}'",
              _ket_of(base, r, b, t) == want,
              str(_ket_of(base, r, b, t)))
    # baris SO-only tgl 1 (BM NaN → 0, IN 0, sel 0) → sel kosong
    check("D3 baris SO-only (tgl 1) → sel kosong (tidak ada selisih)",
          all(_ket_of(base, r, b, 1) == "" for b, r in _PAIRS))

    # (§5.10) angka sumber & hasil perhitungan UTUH — paritas bukti
    # ON vs OFF: SEMUA kolom base identik KECUALI kolom Keterangan
    # (.equals = NaN-aware — NaN di lokasi sama dianggap sama).
    e0 = _eng()
    e0.data = data
    e0.audit_df = audit_df
    e0.in_detail = None
    e0.audit_result = {"df": audit_df, "konversi_map": None}
    e0._ensure_maps(data)
    base0 = e0._compute_base(data, audit_df, None)
    _cols = [c for c in base.columns if c != KOLOM_KETERANGAN]
    same = all(base[c].equals(base0[c]) for c in _cols)
    check("D4 (§5.10) paritas bukti ON vs OFF: semua kolom numerik + "
          "status + catatan IDENTIK (bukti hanya mengubah Keterangan)",
          same,
          str([c for c in _cols if not base[c].equals(base0[c])]))
    # bukti ri_ctx/it_ctx/gis_ctx benar-benar dipakai: tanpa bukti
    # (in_detail None + tanpa gis map) baris RI/IT/GIS kehilangan
    # label buktinya → 'Selisih'; baris BK TETAP 'Retur' karena Qty BK
    # kolom audit v3.10 lama (fitur existing — tidak bergantung bukti
    # baru).
    check("D5 bukti dipakai: tanpa in_detail/gis map → BERAS/KOPI/TEH "
          "tgl 5 'Selisih' (bukti RI/IT/GIS mati); GULA/SBYKET TETAP "
          "'Retur' (Qty BK = kolom audit lama)",
          _ket_of(base0, "MLGPAR", "BERAS", 5) == KETERANGAN_SELISIH
          and _ket_of(base0, "MLGPAR", "KOPI", 5) == KETERANGAN_SELISIH
          and _ket_of(base0, "MLGPAR", "TEH", 5) == KETERANGAN_SELISIH
          and _ket_of(base0, "SBYKET", "GULA PASIR", 5)
          == KETERANGAN_RETUR,
          str([_ket_of(base0, r, b, 5) for b, r in _PAIRS]))
    # angka sumber per baris B: BM 20 / IN 0 / Selisih 20 / BK 20
    fB = base[(base["Resto"] == "SBYKET")
              & (base["Nama Barang"] == "GULA PASIR")
              & (base["Tanggal"] == 5)].iloc[0]
    check("D6 (§5.10) angka sumber utuh: BM 20 · IN 0 · Selisih IN 20 · "
          "Qty BK 20 (Retur hanya label — angka tak diganti)",
          float(fB["Barang Masuk"]) == 20.0
          and float(fB["IN"]) == 0.0
          and float(fB["Selisih IN"]) == 20.0
          and float(fB["Qty BK"]) == 20.0,
          str(fB[["Barang Masuk", "IN", "Selisih IN", "Qty BK"]]
              .to_dict()))
    # KPI audit tidak tersentuh keterangan (kpi dict dari fn_audit)
    check("D7 KPI audit utuh (rows > 0; keterangan tidak menyentuh "
          "engine audit)", int(kpi.get("rows", 0)) > 0
          and isinstance(kpi, dict), str(kpi))
    return base


# ------------------------------- §E ---------------------------------
def sec_e_consistency(base) -> None:
    section("E. UI == ANALISA == EXPORT (§5.11)")
    e = _eng()
    e._cached_base = base
    st = {"tgl_start": 1, "tgl_end": 31, "col_sel": {},
          "only_selisih": False}
    payload = e._prepare_rows(st)
    from src.business.in_selisih_engine import COLUMNS
    col_ids = [c[0] for c in COLUMNS]
    idx = col_ids.index(KOLOM_KETERANGAN)
    check("E1 payload tabel utama: keterangan per baris == base "
          "(urut payload = urut base)",
          [it[2]["values"][idx] for it in payload["items"]]
          == base[KOLOM_KETERANGAN].tolist(),
          str([it[2]["values"][idx] for it in payload["items"]][:5]))

    an = e._compute_analisa_rows(base)
    f_sel = base[pd.to_numeric(base["Selisih IN"],
                               errors="coerce").fillna(0.0) != 0.0]
    check("E2 analisa: rows_keterangan SEJAJAR baris selisih ≠ 0 "
          "(multiset == base baris terfilter)",
          len(an["rows_keterangan"]) == len(f_sel)
          and sorted(an["rows_keterangan"])
          == sorted(f_sel[KOLOM_KETERANGAN].tolist()),
          f"an={len(an['rows_keterangan'])} base={len(f_sel)}")
    check("E3 analisa memuat label baru (Retur / Selisih Kiriman / "
          "GIS Resto Lain / Belum Terima Gis)",
          {KETERANGAN_RETUR, KETERANGAN_SELISIH_KIRIMAN,
           KETERANGAN_GIS_RESTO_LAIN, KETERANGAN_BELUM_TERIMA_GIS}
          <= set(an["rows_keterangan"]),
          str(sorted(set(an["rows_keterangan"]))))

    ex = build_selisih_export_df(base, 1, 31)
    check("E4 export: kolom 'Keterangan' hadir setelah 'Rasio Satuan' "
          "+ nilai IDENTIK base (UI == export)",
          SELISIH_EXPORT_COLUMNS.index(KOLOM_KETERANGAN)
          == SELISIH_EXPORT_COLUMNS.index("Rasio Satuan") + 1
          and ex[KOLOM_KETERANGAN].tolist()
          == base[KOLOM_KETERANGAN].tolist(),
          str(ex[KOLOM_KETERANGAN].tolist()[:5]))

    # Qt offscreen render tabel utama — label tampil di UI PRODUKSI
    try:
        from test_ui_qt import spin, wait_until
    except Exception as exc:
        check("E5 harness Qt tersedia", False, f"import gagal: {exc}")
        return
    from PySide6.QtWidgets import QApplication

    from src.ui_qt.views.in_selisih_view import InSelisihViewQt
    if QApplication.instance() is None:  # pragma: no cover
        QApplication([])

    class _Signal:
        def connect(self, *_a, **_k):
            pass

    class _Ctx:
        data_ready = _Signal()
        append1_df = None
        in_detail_df = None
        audit_result = None
        defer_heavy = staticmethod(lambda f: f())

        def log(self, *_a):
            pass

        def set_status(self, *_a):
            pass

    view = InSelisihViewQt(_Ctx())
    view.resize(1920, 900)
    view.show()
    view._render(payload)
    ok = wait_until(lambda: view._table.model().rowCount() == len(base),
                    timeout=15.0)
    model = view._table.model()
    cols_t = [model.column_name(i) for i in range(model.columnCount())]
    idx_ket = (cols_t.index(KOLOM_KETERANGAN)
               if KOLOM_KETERANGAN in cols_t else -1)
    ket_vals = ([model.text_at(r, idx_ket) for r in range(model.rowCount())]
                if idx_ket >= 0 else [])
    check("E5 render Qt: kolom 'Keterangan' nilai == base (label "
          "Retur/RI/IT/GIS tampil di UI)",
          ok and idx_ket >= 0
          and ket_vals == base[KOLOM_KETERANGAN].tolist(),
          f"n={model.rowCount()} vals={ket_vals[:6]}")
    view.hide()
    view.deleteLater()
    spin(30)


def main() -> None:
    print("test_selisih_retur_it_ri_v32360 — REKAP SELISIH IN: "
          "RETUR 42.15 + RI + IT (v3.23.60)")
    sec_a_unit()
    sec_b_maps()
    sec_c_fn4215()
    base = sec_d_pipeline()
    sec_e_consistency(base)
    print(f"\nTOTAL: PASS={_PASS} FAIL={_FAIL}")
    if _FAIL:
        sys.exit(1)


if __name__ == "__main__":
    main()
