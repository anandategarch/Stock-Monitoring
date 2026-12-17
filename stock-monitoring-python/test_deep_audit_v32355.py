"""test_deep_audit_v32355.py — DEEP AUDIT & BUG FIX v3.23.55 (di atas v3.23.54 — tombol Follow Up popup Nominal, PR #43 concurrent).

TIGA temuan audit (digerbangkan suite ini):
  F1 (P1 — INTEGRASI LINTAS-FITUR v3.23.52↔v3.23.53): popup Detail
      Deviasi adalah SATU dialog SHARED di window utama (win._dev_popup)
      yang dipakai ulang lintas tab — tapi hanya tab Deviasi GR/PCS yang
      meneruskan ``po_menunggu_map``; drill-down Nominal v3.23.53 (PR
      #42, dibuat SETELAH v3.23.52) membuka popup INI tanpa peta →
      baris info 'Status Saat Ini ⏳ Menunggu' MUNCUL-HILANG tergantung
      jalur buka. FIX: SEMUA entry point produksi (nominal drill-down +
      nominal Saldo Minus + follow up + radar) kini meneruskan peta dari
      ctx — konten pasangan IDENTIK dari mana pun dibuka; pasangan tanpa
      PO menunggu / peta kosong → tampilan PERSIS seperti sebelumnya
      (rule v3.23.52 tak berubah; default fungsi None tetap).
  F2 (P2 — UI/teks kontradiktif): tooltip field template narasi bilang
      "Kosong → pakai default bawaan" PADAHAL validate_narasi_teks
      MENOLAK template kosong saat Terapkan & Simpan (kontrak test
      v3.23.49 B21) → user disesatkan. FIX: tooltip + pesan validasi
      kini konsisten ("gunakan tombol '↺ Kembalikan Default'").
  F3 (P3 — dead code): konstanta CHECK_COL di src/ui_qt/models.py tak
      pernah dibaca siapa pun (tools/dead_code_scan: occ=1) → dihapus.

Isolasi: §A/§B murni pandas/AST (tanpa display); §C harness Qt
offscreen (pola test_deviasi_popup_po_menunggu_v32352 §C). Digerbangkan
run_tests.sh + CI release-windows.yml.
"""
from __future__ import annotations

import ast
import os
import sys
import types
from pathlib import Path

sys.path.insert(0, ".")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# glvnd vendor loader — HANYA utk soname yang hilang di sistem (pola
# test_ui_qt.py v3.22.0-a): runner minimal tanpa libEGL tetap bisa
# memuat PySide6; sistem lengkap tidak tersentuh.
try:
    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()
except Exception:
    pass

import pandas as pd

from src.business.deviasi_popup_rows import build_popup_rows
from src.business.followup_narasi import validate_narasi_teks
from src.pipeline.fn_audit import PO_STATUS_MENUNGGU, po_menunggu_nomor_map

_PASS = 0
_FAIL = 0
_FAILS: list[str] = []

# Kolom append1 ala produksi (pola test_deviasi_popup_po_menunggu_v32352).
_COLS = ["JENIS", "Tanggal", "NILAI", "Nama Barang", "NAMA RESTO",
         "SATUAN", "Nomor", "Nomor PO"]

_SRC = Path(__file__).resolve().parent / "src" / "ui_qt" / "views"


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


# =========================================================================
# §A — STRUKTUR: SEMUA entry point popup membawa po_menunggu_map (F1)
#       + pesan/tooltip konsisten (F2) + dead code hilang (F3)
# =========================================================================
def test_structure():
    section("A. Struktur source (AST — tanpa display)")

    # A1 — SEMUA call show_deviasi_popup_qt pada view produksi membawa
    # keyword po_menunggu_map (invarian F1 — popup shared harus identik
    # dari semua entry point). deviasi_view.py ikut dicek (v3.23.52).
    views = ["deviasi_view.py", "nominal_view.py", "followup_view.py",
             "anomali_radar_view.py"]
    total_calls = 0
    missing = []
    for vf in views:
        tree = ast.parse((_SRC / vf).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fname = node.func
            if not (isinstance(fname, ast.Name)
                    and fname.id == "show_deviasi_popup_qt"):
                continue
            total_calls += 1
            if not any(kw.arg == "po_menunggu_map"
                       for kw in node.keywords):
                missing.append(f"{vf}:{node.lineno}")
    check("A1a: seluruh call popup produksi ditemukan (>= 5)",
          total_calls >= 5, f"n={total_calls}")
    check("A1b: SEMUA entry point meneruskan po_menunggu_map (F1)",
          not missing, f"tanpa peta: {missing}")

    # A2 — F2b: pesan validasi template kosong menyebut tombol yang
    # BENAR ('gunakan tombol', bukan 'kosongkan tombol' kacau-balau).
    probs = validate_narasi_teks({"naik_tanpa_kiriman": "   "})
    check("A2a: template kosong → 1 masalah",
          len(probs) == 1, str(probs))
    check("A2b: pesan memakai 'gunakan tombol ↺ Kembalikan Default'",
          bool(probs) and "gunakan tombol" in probs[0]
          and "Kembalikan Default" in probs[0], str(probs))
    probs_ok = validate_narasi_teks(
        {"naik_tanpa_kiriman": "SO naik tgl {tgl} ({so_lama} → {so_baru})"})
    check("A2c: template sah tetap diterima (tanpa regresi)",
          probs_ok == [], str(probs_ok))

    # A3 — F3: dead code CHECK_COL hilang dari models.py.
    import src.ui_qt.models as _models
    check("A3: models.py tidak lagi mengekspor CHECK_COL (dead code)",
          not hasattr(_models, "CHECK_COL"))

    # A4 — F2a: tooltip field narasi di config_view konsisten dgn
    # kontrak validasi (DITOLAK saat simpan + arahkan tombol Default;
    # frasa menyesatkan lama hilang).
    cfg_src = (_SRC / "config_view.py").read_text(encoding="utf-8")
    check("A4a: tooltip narasi memuat 'DITOLAK saat simpan'",
          "DITOLAK saat simpan" in cfg_src)
    check("A4b: frasa menyesatkan lama ('Kosong → pakai default') "
          "hilang dari tooltip narasi",
          "Kosong → pakai default" not in cfg_src)


# =========================================================================
# §B — KONTRAK FUNGSI TAK BERUBAH (purna pandas — rule v3.23.52 utuh)
# =========================================================================
def test_contract():
    section("B. Kontrak build_popup_rows (rule v3.23.52 tak berubah)")

    df = pd.DataFrame(base_rows(), columns=_COLS)

    # B1 — default fungsi po_menunggu_map=None → TANPA baris info
    # (jalur pemanggil lama/test — C5 v3.23.52 tetap jujur).
    base = build_popup_rows(df, "Kopi ABC", "1041.MLGPAR", satuan="GR",
                            h=10)
    check("B1: tanpa peta → popup tanpa baris info (default fungsi)",
          "Status Saat Ini" not in base["Tanggal"].tolist(),
          str(base["Tanggal"].tolist()))

    # B2 — peta end-to-end dari po_menunggu_nomor_map (drift ejaan
    # Cabang PO/Nama Barang tetap cocok — SATU mekanisme v3.23.52) →
    # baris info muncul di kolom Nomor PO; nomor PO IN (4.IN) tak
    # tersentuh.
    po = pd.DataFrame([
        {"Status Pesanan Pembelian": PO_STATUS_MENUNGGU,
         "Nomor #": "PO.2026.12.00451", "Nama Barang": "  kopi abc  ",
         "Cabang PO": "1370.MLGPAR", "Kuantitas": 10, "Satuan": "KARTON"},
        {"Status Pesanan Pembelian": PO_STATUS_MENUNGGU,
         "Nomor #": "PO.2026.12.00999", "Nama Barang": "KOPI ABC",
         "Cabang PO": "B.1001.MLGPAR", "Kuantitas": 5, "Satuan": "KARTON"},
        {"Status Pesanan Pembelian": "Selesai",
         "Nomor #": "PO.2026.12.00888", "Nama Barang": "KOPI ABC",
         "Cabang PO": "1370.MLGPAR", "Kuantitas": 7, "Satuan": "KARTON"},
    ])
    m = po_menunggu_nomor_map(po)
    check("B2a: peta = pasangan kanonik + nomor 'Menunggu' terurut",
          m == {("MLGPAR", "KOPI ABC"): ["PO.2026.12.00451",
                                          "PO.2026.12.00999"]}, f"m={m}")
    r = build_popup_rows(df, "Kopi ABC", "1041.MLGPAR", satuan="GR",
                         h=10, po_menunggu_map=m)
    tgl = r["Tanggal"].tolist()
    check("B2b: baris info paling bawah 'Status Saat Ini'",
          tgl and tgl[-1] == "Status Saat Ini", str(tgl))
    check("B2c: kolom Nomor PO baris info ber-penanda ⏳ kedua nomor",
          "⏳ Menunggu: PO.2026.12.00451, PO.2026.12.00999"
          in r["Nomor PO"].tolist(), str(r["Nomor PO"].tolist()))
    in_po = [v for t, v in zip(tgl, r["Nomor PO"].tolist())
             if t == "5"]
    check("B2d: nomor PO IN baris 4.IN tgl 5 tak tersentuh (rule #1)",
          in_po == ["PO.2026.12.00440"], str(in_po))

    # B3 — pasangan LAIN (resto/barang beda) → tak pernah bocor; frame
    # identik lama (rule #6 v3.23.52 tetap).
    r_other = build_popup_rows(
        df, "Kopi ABC", "1041.MLGPAR", satuan="GR", h=10,
        po_menunggu_map={("BDGUKU", "KOPI ABC"): ["PO.X"]})
    check("B3: peta pasangan lain → frame identik tanpa baris info",
          r_other.equals(base))


# =========================================================================
# §C — Qt offscreen E2E: drill-down Nominal v3.23.53 kini membawa peta
#      (F1 — jalur persis klik user; pola §C v32352)
# =========================================================================
def test_qt_drilldown():
    section("C. Qt offscreen — drill-down Nominal + Saldo Minus (F1)")
    try:
        from PySide6.QtWidgets import QApplication
    except Exception as e:  # pragma: no cover — env tanpa PySide6
        check("C0: PySide6 tersedia", False, str(e))
        return
    from src.ui_qt.state import AppContext
    from src.ui_qt.views.deviasi_view import DeviasiDetailDialog
    from src.ui_qt.views.nominal_view import NominalViewQt
    from src.ui_qt.widgets import DataTable

    if QApplication.instance() is None:
        QApplication(sys.argv[:1])

    def spin(ms: int = 25) -> None:
        from PySide6.QtCore import QEventLoop, QTimer
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    cfg = types.SimpleNamespace(RestoHighlight=())
    ctx = AppContext(cfg)

    df = pd.DataFrame(base_rows(), columns=_COLS)
    MAP = {("MLGPAR", "KOPI ABC"): ["PO.2026.12.00451"]}

    # C1 — jalur PRODUKSI set_dataset → ctx.po_menunggu_map (utuh
    # v3.23.52, sekali lagi dipertegas di audit ini).
    ctx.set_dataset(df, pd.DataFrame(), pd.DataFrame(),
                    {"po_menunggu_map": MAP, "harga_map": {}})
    check("C1: ctx.po_menunggu_map terisi via set_dataset",
          ctx.po_menunggu_map == MAP, str(ctx.po_menunggu_map))

    def _popup_rows(host) -> pd.DataFrame:
        dlg = getattr(host, "_dev_popup", None)
        rows = pd.DataFrame()
        if dlg is not None:
            for t in dlg.findChildren(DataTable):
                if t.model_().rowCount() > len(rows):
                    rows = t.model_().dataframe
        return rows

    # C2 — drill-down Nominal (v3.23.53 _on_double_nominal_pair): rec
    # metadata ala popup per-resto → popup SHARED berisi baris info.
    view = NominalViewQt(ctx)
    view.show()
    spin()
    view.data = df          # dataset pipeline (jalur produksi: load_data)
    view._on_double_nominal_pair(
        {"__barang": "Kopi ABC", "__satuan": "GR",
         "__resto": "1041.MLGPAR"})
    spin(60)
    dlg = getattr(view.window(), "_dev_popup", None)
    check("C2a: popup detail terbuka dari drill-down Nominal",
          dlg is not None and isinstance(dlg, DeviasiDetailDialog))
    rows2 = _popup_rows(view.window())
    check("C2b: baris info 'Status Saat Ini' TAMPIL dari drill-down "
          "(F1 — dulu hilang: PR #42 tak meneruskan peta)",
          (not rows2.empty)
          and "Status Saat Ini" in rows2["Tanggal"].tolist()
          and "⏳ Menunggu: PO.2026.12.00451"
          in rows2["Nomor PO"].tolist(),
          rows2[["Tanggal", "Nomor PO"]].to_dict()
          if not rows2.empty else "no rows")
    if dlg is not None:
        dlg.close()

    # C3 — Saldo Minus (nominal _on_double_minus): rec kolom minus →
    # popup SHARED berisi baris info (entry point ke-2 dalam view sama).
    view._on_double_minus({"Nama Barang": "Kopi ABC",
                           "Resto": "1041.MLGPAR", "Satuan": "GR"})
    spin(60)
    rows3 = _popup_rows(view.window())
    check("C3: baris info TAMPIL dari Saldo Minus (F1)",
          (not rows3.empty)
          and "Status Saat Ini" in rows3["Tanggal"].tolist(),
          str(rows3["Tanggal"].tolist()) if not rows3.empty else "no rows")

    # C4 — pasangan TANPA PO menunggu + peta kosong → popup PERSIS lama
    # (rule v3.23.52: tanpa PO → tampilan tak berubah; C5 v32352 tetap).
    ctx.set_dataset(df.copy(), pd.DataFrame(), pd.DataFrame(),
                    {"harga_map": {}})
    check("C4a: peta kosong pasca set_dataset baru",
          ctx.po_menunggu_map == {}, str(ctx.po_menunggu_map))
    view._on_double_nominal_pair(
        {"__barang": "Kopi ABC", "__satuan": "GR",
         "__resto": "1041.MLGPAR"})
    spin(60)
    rows4 = _popup_rows(view.window())
    check("C4b: peta kosong → popup TANPA baris info (identik lama)",
          (not rows4.empty)
          and "Status Saat Ini" not in rows4["Tanggal"].tolist(),
          str(rows4["Tanggal"].tolist()))

    # C5 — baris TOTAL popup per-resto TANPA metadata → sengaja tak
    # membuka popup (kontrak v3.23.53 G2 utuh).
    n_before = 0
    view._on_double_nominal_pair({"__barang": "", "__satuan": "",
                                   "__resto": ""})
    spin(40)
    dlg5 = getattr(view.window(), "_dev_popup", None)
    rows5 = _popup_rows(view.window())
    n_after = 0 if rows5.empty else len(rows5)
    check("C5: rec tanpa metadata (baris TOTAL) → tak membuka popup",
          (dlg5 is None or rows5.empty
           or "Status Saat Ini" not in rows5["Tanggal"].tolist()),
          f"before={n_before} after={n_after}")

    # cleanup — tutup view + popup; ctx.shutdown sapu worker/timer.
    try:
        if dlg is not None:
            dlg.close()
    except Exception:
        pass
    try:
        view.hide()
        view.deleteLater()
    except Exception:
        pass
    try:
        ctx.shutdown()
    except Exception:
        pass
    spin(50)


def main() -> int:
    print("=" * 72)
    print("test_deep_audit_v32355.py — DEEP AUDIT & BUG FIX v3.23.55")
    print("  F1 konsistensi peta PO Menunggu popup shared · F2 teks "
          "validasi/tooltip narasi · F3 dead code CHECK_COL")
    print("=" * 72)
    test_structure()
    test_contract()
    test_qt_drilldown()
    print("\n" + "=" * 72)
    print(f"HASIL: {_PASS} PASS · {_FAIL} FAIL")
    if _FAILS:
        print("GAGAL:")
        for f in _FAILS:
            print(f"  - {f}")
        print("AUDIT FIX v3.23.55 GAGAL — perbaiki sebelum merge ✗")
        return 1
    print("SEMUA TES DEEP AUDIT v3.23.55 LULUS ✓")
    return 0


if __name__ == "__main__":
    sys.exit(main())
