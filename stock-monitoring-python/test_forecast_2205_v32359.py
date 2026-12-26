"""test_forecast_2205_v32359.py — v3.23.59 FORECAST KUANTITAS 22.05.

Fitur (laporan Accurate H+1 telat — tanggal 26, data 22.05 baru s.d.
tanggal 25): mode forecast menghasilkan kuantitas ESTIMASI tanggal
terakhir aktual+1 .. akhir bulan dari rata-rata aktual per pasangan
NAMA RESTO × Nama Barang, masuk pipeline sebagai OUT / 9.ACR (SALDO
AKHIR + DEVIASI ikut terhitung) dengan penanda kolom Nomor
"FORECAST 22.05".

Murni pandas + openpyxl (pola test_calc_audit / test_saldo_source —
tanpa display). Mock file builder non-2205 DIKEMBALI dari test_mock
(satu sumber kebijakan format — pola import test_ui_qt).

Sembilan bukti wajib spesifikasi (§ mapping):
  1. Mode actual output IDENTIK versi sebelumnya ......... §A/§D1/§E3
  2. Rata-rata per barang & resto benar .................. §C1/§C2
  3. Hari tanpa transaksi dihitung nol ................... §C2
  4. Forecast beberapa hari: tanggal+kuantitas benar ..... §C3
  5. Tidak melewati akhir bulan .......................... §C4/§B1
  6. Tidak duplikasi saat pipeline dijalankan ulang ...... §D3/§D4
  7. Forecast tidak memengaruhi rata-rata aktual ......... §D4/§C7
  8. Saldo akhir + deviasi benar akibat integrasi ....... §E1/§E2
  9. Config lama tanpa key baru tetap jalan ............. §A1/§A5

Bagian:
  §A config: default/validasi/peringatan (config lama kompatibel)
  §B fn_2205 forecast_ctx: tanggal ASLI → periode + akhir bulan
     (Feb 28 dari tanggal asli, bukan tebakan day-of-month), schema
     output tetap 4 kolom, folder bercampur bulan dikecualikan,
     filter SI tetap berlaku bagi dasar forecast.
  §C builder unit: rumus, hari-nol, multi-hari, clip EOM, presisi,
     actual tak ditimpa, deterministik, guard.
  §D query_out: actual identik, forecast + penanda Nomor, re-run
     tanpa duplikasi, pergeseran saat aktual bertambah (forecast
     tak pernah jadi historis).
  §E build_append1 E2E (mock file penuh): SALDO AKHIR berjalan
     berkurang @rata-rata/hari, DEVIASI = SO − SALDO AKHIR,
     penanda terbawa ke output final, baris non-forecast IDENTIK
     antar mode (zero regression), 1.SO/4.IN tak tersentuh
     (kolom H+1 basis data sama).
  §F rekapitulasi + kontrak schema output append1 tak berubah.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import traceback
from datetime import datetime

sys.path.insert(0, ".")

import pandas as pd

_PASS = 0
_FAIL = 0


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


# ---------------------------------------------------------------------------
# Mock builder — 2205 dgn tanggal TERKENDALI (test_mock.create_mock_2205
# hanya 1 tanggal; forecast butuh rentang + bulan spesifik). Format file
# IDENTIK (4 baris metadata + header baris 5).
# ---------------------------------------------------------------------------
def create_mock_2205_rows(filepath, rows):
    """rows = list (kode, tanggal datetime, pelanggan, barang, kuantitas)."""
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "#22.05. Rincian Penjualan per B"
    for i in range(4):
        ws.cell(row=i + 1, column=1, value=f"Metadata {i+1}")
    headers = ["Nomor #", "Tanggal", "Nama Pelanggan", "Nama Barang",
               "Kuantitas"]
    for c, h in enumerate(headers, 1):
        ws.cell(row=5, column=c, value=h)
    for r, row in enumerate(rows, 6):
        for c, v in enumerate(row, 1):
            ws.cell(row=r, column=c, value=v)
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    wb.save(filepath)
    wb.close()


def create_mock_rekap_so(filepath, resto, barang, so_map, satuan="KG"):
    """Rekap mentah BERJALAN (header baris 1) — SO value per
    {tgl: qty}; so_map kosong = tanpa baris SO."""
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "REKAP MENTAH"
    headers = ["NAMA RESTO", "SOURCE DATA", "JENIS", "STATUS",
               "NAMA BARANG", "SATUAN"] + [str(d) for d in range(1, 32)]
    for c, h in enumerate(headers, 1):
        ws.cell(row=1, column=c, value=h)
    r = 2
    for tgl, qty in so_map.items():
        row = [resto, "input so harian", "SO", "OK", barang, satuan] \
            + [qty if d == tgl else 0 for d in range(1, 32)]
        for c, v in enumerate(row, 1):
            ws.cell(row=r, column=c, value=v)
        r += 1
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    wb.save(filepath)
    wb.close()


# Konfigurasi base utk E2E — Folders/Sheets minimal lengkap (mirror
# kontrak Config: RootPath + Folders + Sheets wajib; folder kosong = 0
# baris senyap — pola test_mock).
def _base_cfg(root):
    return {
        "RootPath": root + os.sep,
        "Folders": {
            "RekapBerjalan": "1. DEVIASI WEEKLY",
            "RekapLalu": "1.12 Rekap Mentah Bulan Lalu",
            "Penjualan2205": "2. 22.05",
            "Kirim4215": "3.1 42.15 Kirim",
            "Terima4215": "3. 42.15",
            "RI3224": "13. 32.24 RI",
            "RI3224Lalu": "13.2 3224 RI Bulan Lalu",
            "SaldoAwal4217": "6.1 42.17 Saldo Awal",
            "DBSKategori": "21. DBS Kategori",
            "Pemindahan4205": "4. 42.05",
            "Pemindahan4205Lalu": "4.1 4205 Bulan Lalu",
            "Data9901": "30. 9901",
        },
        "Sheets": {
            "RekapMentah": "REKAP MENTAH",
            "Penjualan2205": "#22.05. Rincian Penjualan per B",
            "Pemindahan4215": "#42.15. Pemindahan Barang (KIRI",
            "Penerimaan3224": "#32.24. Rincian Penerimaan Bara",
            "SaldoAwal4217": "#42.17. Kuantitas Barang per Gu",
            "FakturPembelian": "#32.42. Rincian Faktur Pembelia",
            "DBSKategori": "Sheet1",
            "Pemindahan4205": "#42.05. Rincian Pemindahan Bara",
            "Pemindahan4205Lalu": "#42.05. Rincian Pemindahan Bara",
            "PesananPO": "#32.43. Rincian Pesanan Pembeli",
        },
    }


def _write_cfg(tmp, name, cfg):
    p = os.path.join(tmp, name)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    return p


def _mk_dir(p):
    os.makedirs(p, exist_ok=True)


# ===========================================================================
# §A KONFIGURASI + VALIDASI
# ===========================================================================
def test_config():
    section("§A Konfigurasi: default actual + validasi ramah (config lama kompatibel)")
    from src.config import Config

    tmp = tempfile.mkdtemp()
    try:
        # A1 — config lama TANPA key baru → actual/1 (bukti 9)
        p = _write_cfg(tmp, "lama.json", {
            "RootPath": "X:/", "Folders": {}, "Sheets": {}})
        c = Config(p)
        check("A1 config lama tanpa key → Penjualan2205Mode 'actual'",
              c.Penjualan2205Mode == "actual",
              f"got {c.Penjualan2205Mode!r}")
        check("A1b config lama tanpa key → ForecastDays 1",
              c.Penjualan2205ForecastDays == 1,
              f"got {c.Penjualan2205ForecastDays!r}")

        # A2 — key valid diterima (case-insensitive trim)
        p2 = _write_cfg(tmp, "fc.json", {
            "RootPath": "X:/", "Folders": {}, "Sheets": {},
            "Penjualan2205Mode": "Forecast", "Penjualan2205ForecastDays": 5})
        c2 = Config(p2)
        check("A2 mode 'Forecast' (campuran huruf) → 'forecast' · days 5",
              c2.Penjualan2205Mode == "forecast"
              and c2.Penjualan2205ForecastDays == 5,
              f"got {c2.Penjualan2205Mode!r}/{c2.Penjualan2205ForecastDays!r}")

        # A3 — nilai mode tidak valid → PERINGATAN + default actual
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            c3 = Config(_write_cfg(tmp, "bad.json", {
                "RootPath": "X:/", "Folders": {}, "Sheets": {},
                "Penjualan2205Mode": "bogus"}))
        out3 = buf.getvalue()
        check("A3 mode 'bogus' → actual + PERINGATAN jelas",
              c3.Penjualan2205Mode == "actual" and "PERINGATAN" in out3
              and "Penjualan2205Mode" in out3,
              f"mode={c3.Penjualan2205Mode!r} out={out3!r}")

        # A4 — days tidak valid (bool/negatif/float/teks) → PERINGATAN + 1
        for label, val in (("A4a bool", True), ("A4b negatif", -3),
                           ("A4c float", 1.5), ("A4d teks", "dua")):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                c4 = Config(_write_cfg(tmp, "d.json", {
                    "RootPath": "X:/", "Folders": {}, "Sheets": {},
                    "Penjualan2205ForecastDays": val}))
            out4 = buf.getvalue()
            check(f"{label} days {val!r} → 1 + PERINGATAN",
                  c4.Penjualan2205ForecastDays == 1
                  and "PERINGATAN" in out4
                  and "Penjualan2205ForecastDays" in out4,
                  f"days={c4.Penjualan2205ForecastDays!r}")

        # A5 — days 0 valid (tanpa forecast), days 31 valid
        c5 = Config(_write_cfg(tmp, "nol.json", {
            "RootPath": "X:/", "Folders": {}, "Sheets": {},
            "Penjualan2205ForecastDays": 0}))
        check("A5 days 0 diterima (forecast aktif tapi 0 hari)",
              c5.Penjualan2205ForecastDays == 0)

        # A6 — config.json repo membawa key (default actual — jalan aman)
        repo_cfg = Config(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                       "config.json"))
        check("A6 config.json repo → mode actual + days 1 (default aman)",
              repo_cfg.Penjualan2205Mode == "actual"
              and repo_cfg.Penjualan2205ForecastDays == 1)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ===========================================================================
# §B FN_2205 forecast_ctx — TANGGAL ASLI → PERIODE + AKHIR BULAN
# ===========================================================================
def test_fn_2205_ctx():
    section("§B fn_2205 forecast_ctx: periode dari TANGGAL ASLI (bukan day-of-month)")
    from src.pipeline.fn_2205 import fn_2205

    tmp = tempfile.mkdtemp()
    root = os.path.join(tmp, "root")
    try:
        f2205 = os.path.join(root, "2. 22.05", "p.xlsx")
        # Feb 2026 (28 hari — kabisat bukan) — aktual s.d. tgl 25
        rows = [["ACR.2026.02.0001", datetime(2026, 2, 1),
                 "RESTO MALANG (MLGPAR)", "GULA (V.20)", 10.0],
                ["ACR.2026.02.0002", datetime(2026, 2, 25),
                 "RESTO MALANG (MLGPAR)", "GULA (V.20)", 15.0]]
        create_mock_2205_rows(f2205, rows)

        # B1 — tanpa ctx: schema + baris IDENTIK versi lama (bukti 1)
        q_plain = fn_2205(os.path.join(root, "2. 22.05"))
        check("B1 tanpa ctx: schema 4 kolom identik versi lama",
              list(q_plain.columns) == ["Tanggal", "NAMA RESTO",
                                        "Nama Barang", "Value"]
              and len(q_plain) == 2,
              f"cols={list(q_plain.columns)}")

        # B2 — dgn ctx: output TETAP identik, ctx terisi dari tanggal asli
        ctx = {}
        q_ctx = fn_2205(os.path.join(root, "2. 22.05"), forecast_ctx=ctx)
        pd.testing.assert_frame_equal(q_plain, q_ctx)
        check("B2 dgn ctx: output IDENTIK + ctx terisi (Feb 2026 → 28 hari)",
              ctx.get("period") == (2026, 2)
              and ctx.get("days_in_month") == 28
              and ctx.get("last_actual_date") == pd.Timestamp(2026, 2, 25)
              and list(q_ctx.columns) == ["Tanggal", "NAMA RESTO",
                                          "Nama Barang", "Value"],
              f"ctx={ {k: v for k, v in ctx.items() if k != 'in_bulan'} }")

        # B3 — folder bercampur dua bulan: baris bulan lain DIKECUALIKAN
        rows_mix = rows + [
            ["ACR.2026.01.0099", datetime(2026, 1, 30),
             "RESTO MALANG (MLGPAR)", "GULA (V.20)", 999.0]]
        create_mock_2205_rows(f2205, rows_mix)
        ctx2 = {}
        q2 = fn_2205(os.path.join(root, "2. 22.05"), forecast_ctx=ctx2)
        check("B3 folder campur Jan+Feb: periode = bulan terakhir (Feb)",
              ctx2.get("period") == (2026, 2) and ctx2.get("days_in_month") == 28,
              f"ctx={ {k: v for k, v in ctx2.items() if k != 'in_bulan'} }")
        _inb = ctx2.get("in_bulan")
        check("B3b mask in_bulan menandai 2 baris Feb True + baris Jan "
              "False (dikecualikan dari rata-rata)",
              _inb is not None and len(_inb) == 3
              and list(_inb) == [True, True, False]
              and len(q2) == 3,
              f"in_bulan={list(_inb) if _inb is not None else None}")

        # B4 — filter SI tetap berlaku utk dasar forecast
        rows_si = rows + [
            ["SI.2026.02.9999", datetime(2026, 2, 25),
             "RESTO MALANG (MLGPAR)", "GULA (V.20)", 500.0]]
        create_mock_2205_rows(f2205, rows_si)
        ctx3 = {}
        q3 = fn_2205(os.path.join(root, "2. 22.05"), forecast_ctx=ctx3)
        check("B4 baris SI tetap DIBUANG (dasar forecast = sumber ter-filter)",
              len(q3) == 2 and abs(float(q3["Value"].sum()) - 25.0) < 1e-9
              and int(q3["Tanggal"].max()) == 25,
              f"rows={len(q3)} sum={q3['Value'].sum()}")

        # B5 — tanggal asli tidak ter-parse (teks aneh) → periode None,
        # forecast jujur dilewati (bukan menebak bulan)
        rows_bad = [["ACR.2026.02.0001", "tidak-tanggal",
                     "RESTO MALANG (MLGPAR)", "GULA (V.20)", 10.0]]
        create_mock_2205_rows(f2205, rows_bad)
        ctx4 = {}
        fn_2205(os.path.join(root, "2. 22.05"), forecast_ctx=ctx4)
        check("B5 tanggal asli tak ter-parse → ctx period None (skip jujur)",
              ctx4.get("period") is None and ctx4.get("days_in_month") is None,
              f"ctx={ {k: v for k, v in ctx4.items() if k != 'in_bulan'} }")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ===========================================================================
# §C BUILDER UNIT — RUMUS / HARI-NOL / MULTI-HARI / CLIP EOM / PRESISI
# ===========================================================================
def test_builder():
    section("§C Builder forecast: rumus · hari-nol · multi-hari · clip EOM · presisi")
    from src.pipeline.fn_2205_forecast import FORECAST_MARKER, build_forecast_2205

    ctx = {"period": (2026, 12), "days_in_month": 31}

    def mk(t, r, b, v, inb=None):
        c = {"period": (2026, 12), "days_in_month": 31, "in_bulan": inb} \
            if inb is not None else ctx
        return c, pd.DataFrame({
            "Tanggal": pd.array(t, dtype="Int64"),
            "NAMA RESTO": r, "Nama Barang": b, "Value": v})

    # C1 — rumus per pasangan (bukti 2): contoh user 250/25 = 10
    _c, act = mk([1, 2, 25], ["R1"]*3, ["GULA"]*3, [100.0, 100.0, 50.0])
    fc = build_forecast_2205(act, 1, _c, log=False)
    check("C1 rata-rata per pasangan: 250/25 = 10 → forecast tgl 26 = 10",
          len(fc) == 1 and int(fc["Tanggal"].iloc[0]) == 26
          and abs(float(fc["Value"].iloc[0]) - 10.0) < 1e-9,
          f"\n{fc.to_string()}")

    # C2 — hari tanpa transaksi = NOL (bukti 3): transaksi hanya tgl 1 &
    # 25 (2 hari ber-transaksi) → penyebut tetap 25 hari kalender
    _c2, act2 = mk([1, 25], ["R1"]*2, ["GULA"]*2, [200.0, 50.0])
    fc2 = build_forecast_2205(act2, 1, _c2, log=False)
    check("C2 hari tanpa transaksi dihitung 0: 250/25=10 (bukan 250/2=125)",
          len(fc2) == 1 and abs(float(fc2["Value"].iloc[0]) - 10.0) < 1e-9,
          f"value={fc2['Value'].iloc[0] if len(fc2) else None}")

    # C2b — per pasangan INDEPENDEN (Resto × Barang)
    _c3, act3 = mk([1, 5, 1, 5], ["RA", "RA", "RB", "RB"],
                   ["GULA"]*2 + ["SUSU"]*2, [10.0, 15.0, 100.0, 25.0])
    fc3 = build_forecast_2205(act3, 1, _c3, log=False)
    v = {(r, b): float(x) for r, b, x in
         zip(fc3["NAMA RESTO"], fc3["Nama Barang"], fc3["Value"])}
    check("C2b rata-rata TERPISAH per Resto × Barang: RA·GULA 25/5=5 · "
          "RB·SUSU 125/5=25",
          v == {("RA", "GULA"): 5.0, ("RB", "SUSU"): 25.0}, f"{v}")

    # C3 — multi-hari (bukti 4): L=25 days=5 → 26..30 qty=avg tiap hari
    _c4, act4 = mk([1, 25], ["R1"]*2, ["GULA"]*2, [200.0, 50.0])
    fc4 = build_forecast_2205(act4, 5, _c4, log=False)
    check("C3 forecast 5 hari: tgl 26..30 · qty = 10 tiap hari",
          list(fc4["Tanggal"]) == [26, 27, 28, 29, 30]
          and all(abs(x - 10.0) < 1e-9 for x in fc4["Value"]),
          f"\n{fc4.to_string()}")

    # C4 — clip akhir bulan (bukti 5): Feb 2026 (28) L=27 days=3 → hanya 28
    ctx_feb = {"period": (2026, 2), "days_in_month": 28}
    act5 = pd.DataFrame({"Tanggal": pd.array([1, 27], dtype="Int64"),
                         "NAMA RESTO": ["R"]*2, "Nama Barang": ["G"]*2,
                         "Value": [28.0, 54.0]})
    fc5 = build_forecast_2205(act5, 3, ctx_feb, log=False)
    check("C4a Feb (28 hari) L=27 days=3 → hanya tgl 28 (tidak lewat EOM)",
          list(fc5["Tanggal"]) == [28], f"{list(fc5['Tanggal'])}")
    # L=28 (akhir bulan persis) → tanpa forecast
    act6 = act5.copy()
    act6["Tanggal"] = pd.array([1, 28], dtype="Int64")
    fc6 = build_forecast_2205(act6, 3, ctx_feb, log=False)
    check("C4b L=28 (akhir bulan) → forecast KOSONG",
          fc6.empty, f"rows={len(fc6)}")

    # C5 — presisi desimal dipertahankan: 100/3 tanpa pembulatan
    ctx_dec = {"period": (2026, 12), "days_in_month": 31}
    act7 = pd.DataFrame({"Tanggal": pd.array([1, 2, 3], dtype="Int64"),
                         "NAMA RESTO": ["R"]*3, "Nama Barang": ["G"]*3,
                         "Value": [50.0, 20.0, 30.0]})
    fc7 = build_forecast_2205(act7, 1, ctx_dec, log=False)
    check("C5 presisi desimal: total 100 / 3 hari = 33.333... utuh",
          len(fc7) == 1 and abs(float(fc7["Value"].iloc[0]) - 100.0 / 3) < 1e-12,
          f"value={fc7['Value'].iloc[0] if len(fc7) else None}")

    # C6 — data aktual tidak ditimpa: forecast hanya tanggal > L per
    # pasangan (tak pernah menimpa tanggal aktual pasangan itu)
    _c8, act8 = mk([1, 25, 1, 10], ["RA", "RA", "RB", "RB"],
                   ["G"]*4, [200.0, 50.0, 30.0, 90.0])
    fc8 = build_forecast_2205(act8, 5, _c8, log=False)
    by_pair_max_actual = {("RA"): 25, ("RB"): 10}
    ok = True
    for r, t in zip(fc8["NAMA RESTO"], fc8["Tanggal"]):
        if int(t) <= by_pair_max_actual[r]:
            ok = False
    check("C6 forecast STRICTLY > tanggal terakhir aktual pasangan "
          "(aktual RA s.d. 25 · RB s.d. 10)",
          ok and set(fc8["NAMA RESTO"]) == {"RA", "RB"},
          f"\n{fc8[['NAMA RESTO','Tanggal']].to_string()}")

    # C7 — deterministik: builder murni dari aktual (bukti 7) — hasil
    # ulang IDENTIK; forecast tak pernah jadi input historis
    a = build_forecast_2205(act8, 5, _c8, log=False)
    b = build_forecast_2205(act8, 5, _c8, log=False)
    try:
        pd.testing.assert_frame_equal(a, b)
        ok = True
    except AssertionError:
        ok = False
    check("C7 builder deterministik — run ulang IDENTIK (tak ada akumulasi)",
          ok and len(a) == len(b))

    # C8 — guards: days 0 / ctx None / period None / frame kosong / ctx
    # tanpa days_in_month
    check("C8a guards: days 0 / ctx None / period None / frame kosong "
          "→ semua kosong tanpa exception",
          build_forecast_2205(act8, 0, _c8, log=False).empty
          and build_forecast_2205(act8, 1, None, log=False).empty
          and build_forecast_2205(act8, 1, {"period": None}, log=False).empty
          and build_forecast_2205(pd.DataFrame(), 1, _c8, log=False).empty
          and build_forecast_2205(None, 1, _c8, log=False).empty
          and build_forecast_2205(act8, 1, {"period": (2026, 2)},
                                  log=False).empty)

    # C9 — NaN Value = 0 (parity pivot fillna 0), hari tetap dihitung
    _c9, act9 = mk([1, 5], ["R"]*2, ["G"]*2, [10.0, float("nan")])
    fc9 = build_forecast_2205(act9, 1, _c9, log=False)
    check("C9 Value NaN dihitung 0 (parity pivot): total 10 / 5 = 2",
          len(fc9) == 1 and abs(float(fc9["Value"].iloc[0]) - 2.0) < 1e-9,
          f"value={fc9['Value'].iloc[0] if len(fc9) else None}")

    # C10 — penanda Nomor + schema output
    check("C10 penanda: semua baris forecast ber-Nomor 'FORECAST 22.05' + "
          "schema [Tanggal, NAMA RESTO, Nama Barang, Value, Nomor]",
          (fc9["Nomor"] == FORECAST_MARKER).all()
          and list(fc9.columns) == ["Tanggal", "NAMA RESTO", "Nama Barang",
                                    "Value", "Nomor"])

    # C11 — Tanggal di luar 1..EOM dibuang dari dasar (defensif)
    _c11, act11 = mk([0, 25, 32], ["R"]*3, ["G"]*3, [999.0, 50.0, 999.0])
    fc11 = build_forecast_2205(act11, 1, _c11, log=False)
    check("C11 tanggal 0/32 (luar kalender bulan) dibuang — avg = 50/25=2",
          len(fc11) == 1 and abs(float(fc11["Value"].iloc[0]) - 2.0) < 1e-9)


# ===========================================================================
# §D QUERY_OUT — INTEGRASI + RE-RUN + PERGESERAN AKTUAL
# ===========================================================================
def test_query_out():
    section("§D query_out: actual identik · forecast + penanda · re-run tanpa duplikasi")
    from src.config import Config
    from src.pipeline.fn_2205 import fn_2205
    from src.pipeline.fn_2205_forecast import FORECAST_MARKER
    from src.pipeline.queries import query_out

    tmp = tempfile.mkdtemp()
    root = os.path.join(tmp, "root")
    try:
        f2205 = os.path.join(root, "2. 22.05", "p.xlsx")
        rows = [["ACR.2026.02.0001", datetime(2026, 2, 1),
                 "RESTO MALANG (MLGPAR)", "GULA (V.20)", 10.0],
                ["ACR.2026.02.0002", datetime(2026, 2, 5),
                 "RESTO MALANG (MLGPAR)", "GULA (V.20)", 15.0]]
        create_mock_2205_rows(f2205, rows)
        cfg_base = _base_cfg(root)
        _mk_dir(os.path.join(root, cfg_base["Folders"]["RekapLalu"]))
        _mk_dir(os.path.join(root, cfg_base["Folders"]["RI3224Lalu"]))
        _mk_dir(os.path.join(root, cfg_base["Folders"]["Kirim4215"]))
        _mk_dir(os.path.join(root, cfg_base["Folders"]["Pemindahan4205"]))
        _mk_dir(os.path.join(root, cfg_base["Folders"]["Pemindahan4205Lalu"]))
        _mk_dir(os.path.join(root, cfg_base["Folders"]["Data9901"]))

        # D1 — mode actual: IDENTIK versi lama (bukti 1) — bandingkan
        # langsung dgn fn_2205 + JENIS (jalur pra-fitur)
        p_actual = _write_cfg(tmp, "actual.json", cfg_base)
        out_actual = query_out(Config(p_actual))
        manual = fn_2205(os.path.join(root, "2. 22.05")).copy()
        manual["JENIS"] = "OUT"
        try:
            pd.testing.assert_frame_equal(
                out_actual.reset_index(drop=True),
                manual.reset_index(drop=True), check_dtype=False)
            ok = True
        except AssertionError:
            ok = False
        check("D1 mode actual: query_out IDENTIK jalur lama (fn_2205 + "
              "JENIS) — schema tanpa kolom baru",
              ok and list(out_actual.columns) == ["Tanggal", "NAMA RESTO",
                                                  "Nama Barang", "Value",
                                                  "JENIS"],
              f"cols={list(out_actual.columns)}")

        # D2 — mode forecast: aktual + forecast + penanda Nomor
        cfg_fc = json.loads(json.dumps(cfg_base))
        cfg_fc["Penjualan2205Mode"] = "forecast"
        cfg_fc["Penjualan2205ForecastDays"] = 3
        p_fc = _write_cfg(tmp, "fc.json", cfg_fc)
        out_fc = query_out(Config(p_fc))
        check("D2 mode forecast: 2 aktual + 3 forecast (L=5 → 6..8, "
              "EOM Feb=28) dgn JENIS OUT",
              len(out_fc) == 5
              and (out_fc["JENIS"] == "OUT").all()
              and list(out_fc[out_fc["Nomor"] == FORECAST_MARKER]["Tanggal"]) \
                  == [6, 7, 8],
              f"\n{out_fc.to_string()}")
        # avg = 25/5 = 5.0
        fc_vals = out_fc.loc[out_fc["Nomor"] == FORECAST_MARKER, "Value"]
        check("D2b kuantitas forecast = rata-rata aktual 25/5 = 5.0",
              all(abs(v - 5.0) < 1e-9 for v in fc_vals))
        # baris aktual TIDAK ber-penanda
        check("D2c baris aktual bersih (Nomor NaN — estimasi tidak "
              "menempel di transaksi aktual)",
              out_fc.loc[out_fc["Nomor"] != FORECAST_MARKER, "Nomor"] \
                  .isna().all()
              and len(out_fc[out_fc["Nomor"].isna()]) == 2)

        # D3 — re-run pipeline: TANPA duplikasi (bukti 6)
        out_fc2 = query_out(Config(p_fc))
        try:
            pd.testing.assert_frame_equal(out_fc, out_fc2)
            ok = True
        except AssertionError:
            ok = False
        check("D3 pipeline dijalankan ulang → hasil IDENTIK (0 baris "
              "forecast ganda)", ok)

        # D4 — aktual bertambah (laporan H+1 masuk tgl 6): forecast
        # bergeser, TIDAK memakai forecast lama sbg historis (bukti 7)
        rows_next = rows + [["ACR.2026.02.0003", datetime(2026, 2, 6),
                             "RESTO MALANG (MLGPAR)", "GULA (V.20)", 30.0]]
        create_mock_2205_rows(f2205, rows_next)
        out_next = query_out(Config(p_fc))
        fc_next = out_next[out_next["Nomor"] == FORECAST_MARKER]
        # rata-rata baru = (10+15+30)/6 = 9.1667 (bukan (25+15)/8 = 5 bila
        # forecast lama ikut terhitung)
        exp_avg = 55.0 / 6.0
        check("D4a aktual bertambah tgl 6 → forecast bergeser ke 7..9 "
              "(tak menimpa tanggal aktual baru)",
              list(fc_next["Tanggal"]) == [7, 8, 9],
              f"{list(fc_next['Tanggal'])}")
        check("D4b rata-rata baru murni dari aktual: 55/6 = "
              f"{exp_avg:.4f} (forecast lama TIDAK jadi historis — "
              "bukan 40/8 = 5)",
              all(abs(v - exp_avg) < 1e-9 for v in fc_next["Value"])
              and abs(exp_avg - 5.0) > 1e-6,
              f"values={list(fc_next['Value'])}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ===========================================================================
# §E BUILD_APPEND1 E2E — SALDO AKHIR / DEVIASI / PENANDA / ZERO-REGRESSION
# ===========================================================================
def test_append1_e2e():
    section("§E build_append1 E2E: saldo akhir · deviasi · penanda · zero-regression")
    import test_mock as TM
    from src.config import Config
    from src.pipeline.append1 import build_append1
    from src.pipeline.fn_2205_forecast import FORECAST_MARKER

    tmp = tempfile.mkdtemp()
    root = os.path.join(tmp, "root")
    try:
        bar = "GULA (V.20)"
        resto = "MLGPAR"
        barbar_list = [(bar, "KG")]

        f2205 = os.path.join(root, "2. 22.05", "p.xlsx")
        # Sep 2026 (30 hari). Aktual: tgl 1 = 10, tgl 5 = 15 → L=5,
        # total 25, avg 5.0. (32.24 test_mock: IN 20 tgl 5. 42.17: SA 200.)
        rows = [["ACR.2026.09.0001", datetime(2026, 9, 1),
                 f"RESTO MALANG ({resto})", bar, 10.0],
                ["ACR.2026.09.0002", datetime(2026, 9, 5),
                 f"RESTO MALANG ({resto})", bar, 15.0]]
        create_mock_2205_rows(f2205, rows)
        TM.create_mock_3224(os.path.join(root, "13. 32.24 RI", "ri.xlsx"),
                            resto, barbar_list, "berjalan")
        TM.create_mock_4217(os.path.join(root, "6.1 42.17 Saldo Awal",
                                         "saldo.xlsx"), resto, barbar_list)
        TM.create_mock_dbs_kategori(
            os.path.join(root, "21. DBS Kategori", "kategori.xlsx"),
            barbar_list)
        # Rekap SO tgl 7 = 185 → DEVIASI: actual 185−195 = −10 ·
        # forecast 185−185 = 0
        create_mock_rekap_so(
            os.path.join(root, "1. DEVIASI WEEKLY", f"{resto}.xlsx"),
            resto, bar, {7: 185})
        _mk_dir(os.path.join(root, "1.12 Rekap Mentah Bulan Lalu"))
        _mk_dir(os.path.join(root, "13.2 3224 RI Bulan Lalu"))
        _mk_dir(os.path.join(root, "3.1 42.15 Kirim"))
        _mk_dir(os.path.join(root, "4. 42.05"))
        _mk_dir(os.path.join(root, "4.1 4205 Bulan Lalu"))
        _mk_dir(os.path.join(root, "30. 9901"))

        cfg_base = _base_cfg(root)
        p_actual = _write_cfg(tmp, "actual.json", cfg_base)

        cfg_fc = json.loads(json.dumps(cfg_base))
        cfg_fc["Penjualan2205Mode"] = "forecast"
        cfg_fc["Penjualan2205ForecastDays"] = 3
        p_fc = _write_cfg(tmp, "fc.json", cfg_fc)

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            a_actual = build_append1(Config(p_actual))
        buf2 = io.StringIO()
        with contextlib.redirect_stdout(buf2):
            a_fc = build_append1(Config(p_fc))
        log2 = buf2.getvalue()

        check("E0 log run forecast menyatakan forecast aktif + penanda",
              "FORECAST 22.05 aktif" in log2 and FORECAST_MARKER in log2)

        # Skema output append1 TAK BERUBAH (bukti kontrak)
        check("E0b schema output append1 IDENTIK antar mode (kontrak "
              "final_columns tak berubah)",
              list(a_actual.columns) == list(a_fc.columns))

        def _series(df, jenis):
            m = df[df["JENIS"] == jenis]
            return {int(r.Tanggal): float(r.NILAI) for r in m.itertuples()}

        sa_actual = _series(a_actual, "2.SALDO AKHIR")
        sa_fc = _series(a_fc, "2.SALDO AKHIR")
        dev_actual = _series(a_actual, "3.DEVIASI")
        dev_fc = _series(a_fc, "3.DEVIASI")

        # Kronologi: SA 200 · t1 OUT 10 → 190 · t5 IN 20 OUT 15 → 195
        # (aktual, kedua mode). Rekap mock merekam SO=0 di SEMUA tanggal
        # 1..31 (baris pivot ada di tiap tanggal) → saldo akhir terisi
        # 190/195/180 flat antar-jendela.
        _exp_sa_actual = {d: (190.0 if d <= 4 else 195.0) for d in range(1, 32)}
        _exp_sa_fc = {d: (190.0 if d <= 4 else 195.0) if d <= 5
                      else (190.0 if d == 6 else 185.0 if d == 7 else 180.0)
                      for d in range(1, 32)}
        # E1 — SALDO AKHIR (bukti 8): berjalan aktual flat 195 setelah t5 ·
        #      forecast berkurang @rata-rata 5/hari: t6 190 · t7 185 · t8 180
        check("E1a saldo akhir mode ACTUAL: t1..4 190 · t5..31 195 flat "
              "(tanpa estimasi)",
              sa_actual == _exp_sa_actual,
              f"got={ {k: v for k, v in sa_actual.items() if k <= 10} }")
        check("E1b saldo akhir mode FORECAST: berjalan berkurang "
              "@rata-rata 5/hari — t6 190 · t7 185 · t8+ 180",
              sa_fc == _exp_sa_fc,
              f"got={ {k: v for k, v in sa_fc.items() if k <= 10} }")

        # E2 — DEVIASI = SO − SALDO AKHIR per tanggal (SO rekap: 0 kecuali
        # t7 = 185)
        _exp_dev_actual = {d: ((185.0 if d == 7 else 0.0) - _exp_sa_actual[d])
                           for d in range(1, 32)}
        _exp_dev_fc = {d: ((185.0 if d == 7 else 0.0) - _exp_sa_fc[d])
                       for d in range(1, 32)}
        check("E2a deviasi mode ACTUAL: SO t7 185 − saldo 195 = −10",
              dev_actual == _exp_dev_actual and dev_actual[7] == -10.0,
              f"t7={dev_actual.get(7)}")
        check("E2b deviasi mode FORECAST: SO t7 185 − saldo (dgn estimasi "
              "pemakaian) 185 = 0 — deviasi MURNI karena estimasi pemakaian",
              dev_fc == _exp_dev_fc and dev_fc[7] == 0.0,
              f"t7={dev_fc.get(7)}")

        # E3 — ZERO REGRESSION pada data aktual (bukti 1 & 8): baris yang
        # TIDAK BOLEH berubah antar mode = SEMUA JENIS non-OUT + 9.ACR
        # aktual (tgl ≤ 5) + saldo/deviasi tgl ≤ 5. Baris 9.ACR tgl 6..8
        # (baru, ber-penanda) dan saldo/deviasi tgl > 5 (ikut estimasi —
        # DAMPAK yang DIMINTA fitur) memang berbeda.
        common = ["Nama Barang", "NAMA RESTO", "Tanggal", "JENIS", "NILAI"]

        def _static(df):
            m = (~df["JENIS"].isin(("9.ACR", "2.SALDO AKHIR", "3.DEVIASI"))) \
                | (pd.to_numeric(df["Tanggal"], errors="coerce") <= 5)
            return df[m][common].sort_values(
                ["Tanggal", "JENIS"]).reset_index(drop=True)

        try:
            pd.testing.assert_frame_equal(_static(a_actual), _static(a_fc),
                                          check_dtype=False)
            ok = True
        except AssertionError as e:
            ok = False
            print("    diff:", str(e)[:300])
        check("E3 baris non-dampak IDENTIK antar mode (1.SO · 4.IN · 9.ACR "
              "aktual · saldo/deviasi tgl ≤ 5) — zero regression pada data "
              "aktual", ok,
              f"rows actual={len(_static(a_actual))} "
              f"fc={len(_static(a_fc))}")

        # E3b — baris 1.SO & 4.IN (basis kolom H+1 deviasi engine) UTUH
        # di SEMUA tanggal (forecast hanya menyentuh OUT)
        _so_in = a_fc[a_fc["JENIS"].isin(("1.SO", "4.IN"))]
        _so_in_a = a_actual[a_actual["JENIS"].isin(("1.SO", "4.IN"))]
        try:
            pd.testing.assert_frame_equal(
                _so_in_a[common].sort_values(["Tanggal", "JENIS"])
                .reset_index(drop=True),
                _so_in[common].sort_values(["Tanggal", "JENIS"])
                .reset_index(drop=True), check_dtype=False)
            ok = True
        except AssertionError:
            ok = False
        check("E3b baris 1.SO + 4.IN IDENTIK antar mode SEMUA tanggal — "
              "basis kolom H+1/H+2 (SO_H+1, In_H+1) tak tersentuh", ok)

        # E4 — penanda terbawa ke output final: baris 9.ACR tgl 6..8
        acr_fc = a_fc[(a_fc["JENIS"] == "9.ACR")]
        fc_rows = acr_fc[acr_fc["Nomor"] == FORECAST_MARKER]
        act_rows = acr_fc[acr_fc["Nomor"] != FORECAST_MARKER]
        check("E4a baris 9.ACR forecast ber-penanda Nomor FORECAST 22.05 "
              "(tgl 6..8 = 5.0 — teridentifikasi saat ditampilkan/diexport)",
              {int(r.Tanggal): float(r.NILAI) for r in fc_rows.itertuples()}
              == {6: 5.0, 7: 5.0, 8: 5.0},
              f"\n{fc_rows[['Tanggal','NILAI','Nomor']].to_string()}")
        # Nomor baris aktual = nomor dokumen di tanggal itu (kolom info
        # shared per pasangan×tanggal — perilaku lama); TANPA penanda
        # forecast menempel di transaksi aktual. (Baris 9.ACR NILAI-0 di
        # tanggal lain = filler unpivot fillna(0) — perilaku lama.)
        _act_t1 = act_rows[(act_rows["Tanggal"] == 1)
                           & (act_rows["Nama Barang"] == bar)]
        _act_t5 = act_rows[(act_rows["Tanggal"] == 5)
                           & (act_rows["Nama Barang"] == bar)]
        _fc_le5 = act_rows[(pd.to_numeric(act_rows["Tanggal"], errors="coerce") <= 5)
                           & (act_rows["Nomor"] == FORECAST_MARKER)]
        check("E4b baris 9.ACR aktual TANPA penanda forecast (t1 10 · "
              "t5 15; tanggal ≤ 5 bebas FORECAST)",
              len(_act_t1) == 1 and float(_act_t1["NILAI"].iloc[0]) == 10.0
              and len(_act_t5) == 1 and float(_act_t5["NILAI"].iloc[0]) == 15.0
              and _fc_le5.empty,
              f"\n{act_rows.head(8).to_string()}")

        # E5 — baris IN AKTUAL (NILAI 20 tgl 5): nomor dokumen tetap
        # terbaca + bebas penanda forecast. Catatan perilaku kolom info
        # shared per pasangan×tanggal (arsitektur lama append1 — Nomor
        # digabung lintas JENIS di tanggal sama): di tanggal forecast,
        # Nomor baris JENIS lain menampilkan penanda tanggal itu — nilai
        # NILAI tetap per-JENIS persis (0 = tanpa gerakan IN nyata).
        in_rows = a_fc[a_fc["JENIS"] == "4.IN"]
        _in_real = in_rows[pd.to_numeric(in_rows["NILAI"], errors="coerce") == 20.0]
        check("E5 baris 4.IN aktual (20.0 tgl 5) tetap ber-Nomor dokumen "
              "IT.2026.09.2000 + bebas penanda forecast",
              len(_in_real) == 1 and int(_in_real["Tanggal"].iloc[0]) == 5
              and "IT.2026.09.2000" in str(_in_real["Nomor"].iloc[0])
              and FORECAST_MARKER not in str(_in_real["Nomor"].iloc[0]),
              f"{_in_real[['Tanggal','NILAI','Nomor']].to_string()}")
        _in_t6 = in_rows[pd.to_numeric(in_rows["Tanggal"], errors="coerce") == 6]
        check("E5b tanggal forecast: NILAI 4.IN tetap 0 persis (estimasi "
              "HANYA 9.ACR — kuantitas IN tak terestimasi)",
              len(_in_t6) == 1 and float(_in_t6["NILAI"].iloc[0]) == 0.0,
              f"{_in_t6[['Tanggal','NILAI','Nomor']].to_string()}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ===========================================================================
# §F REKAPITULASI + resolve_forecast_mode DEFENSIF
# ===========================================================================
def test_resolve_and_summary():
    section("§F resolve_forecast_mode defensif + rekapitulasi kontrak")
    from src.pipeline.fn_2205_forecast import resolve_forecast_mode

    class _NoAttrs:
        pass

    class _HasAttrs:
        Penjualan2205Mode = "FORECAST"
        Penjualan2205ForecastDays = 4

    class _BadAttrs:
        Penjualan2205Mode = "bogus"
        Penjualan2205ForecastDays = "xx"

    class _NegAttrs:
        Penjualan2205Mode = "forecast"
        Penjualan2205ForecastDays = -7

    check("F1 objek config TANPA atribut baru (mock lama) → actual/1 "
          "(defensif — pipeline lama tak runtuh)",
          resolve_forecast_mode(_NoAttrs()) == ("actual", 1))
    check("F2 atribut valid diterima (case-insensitive)",
          resolve_forecast_mode(_HasAttrs()) == ("forecast", 4))
    check("F3 nilai tidak valid → actual (guard jalur pemanggil)",
          resolve_forecast_mode(_BadAttrs()) == ("actual", 1))
    check("F4 days negatif → 0 (bukan crash)",
          resolve_forecast_mode(_NegAttrs()) == ("forecast", 0))


def main() -> bool:
    print("=" * 72)
    print(" TEST FORECAST KUANTITAS 22.05 — v3.23.59")
    print("=" * 72)
    tests = [
        ("§A Konfigurasi + validasi", test_config),
        ("§B fn_2205 forecast_ctx (tanggal asli)", test_fn_2205_ctx),
        ("§C Builder unit (rumus/hari-nol/EOM/presisi)", test_builder),
        ("§D query_out integrasi + re-run", test_query_out),
        ("§E build_append1 E2E (saldo/deviasi/penanda)", test_append1_e2e),
        ("§F resolve defensif + rekapitulasi", test_resolve_and_summary),
    ]
    crashed = 0
    for name, fn in tests:
        try:
            fn()
        except Exception:
            crashed += 1
            print(f"\n  CRASH di {name}:")
            traceback.print_exc()
    print("\n" + "=" * 72)
    print(f" HASIL: {_PASS} PASS · {_FAIL} FAIL · {crashed} CRASH")
    print("=" * 72)
    return _FAIL == 0 and crashed == 0


if __name__ == "__main__":
    try:
        ok = main()
        sys.exit(0 if ok else 1)
    except Exception as e:
        print(f"\n[ERROR] {e}")
        traceback.print_exc()
        sys.exit(1)
