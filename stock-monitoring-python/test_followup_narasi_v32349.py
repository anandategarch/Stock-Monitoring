"""test_followup_narasi_v32349.py — REGRESI v3.23.49.

Gate permanen NARASI CERDAS 3 LANJUTAN (task NARASI-2 — permintaan
user):
(1) WINDOW BULAN INI: "pada kolom export follow up keterangan nya
    tidak perlu hitung pada bulan lalu hanya perlu hitung di bulan ini
    dari tgl 1 sampai tanggal H" — bukti keluhan: "Hasil SO tgl 30
    lalu meningkat tanpa ada kiriman (0 → 10.478; +10.478); Hasil SO
    tgl 26 lalu turun drastis tanpa ada mutasi keluar (11.889 →
    5.650)" — anomali bulan lalu TIDAK boleh dinarasikan.
(2) ANGKA SATUAN BESAR: "angka nya bisa gak dikonversi dulu pakai
    satuan dari rekap selisih in ke satuan besar? misal 0 -> 10 karton
    gitu atau 10 karton 5pack jadi 11 karton 10 pack" — angka narasi
    memakai uraikan_ke_satuan_besar (identik kolom Selisih IN Satuan
    Besar) via konversi_map.
(3) UI CONFIG: "ini tampilkan di ui config dong biar aku bisa edit
    dari situ" — kartu Narasi Export Follow Up tab ⚙️ Config (Qt):
    aktif/ambang/teks + Terapkan & Simpan (validasi + live-apply).

§A Window bulan ini — anomali tanggal bulan lalu ("tgl 30 lalu"/
    "tgl 26 lalu") TIDAK dinarasikan; perubahan melompati batas bulan
    dikecualikan; naik/turun/konstan/DIINPUT dlm bulan ini tetap
    terpicu; pasangan hanya-bulan-lalu → tanpa narasi; fallback h=None
    tetap bulan ini.
§B Angka satuan besar — helper _fmt_qty_satuan/_fmt_dev_satuan/
    _fmt_delta_satuan: N KEMASAN sisa DASAR; sisa 0; < 1 kemasan;
    konflik rasio dibuang; tanpa kmap → polos (back-compat); satuan
    mismatch/"" → fallback jujur; user case 0→10.478 & 11.889→5.650;
    NARASI_PLACEHOLDER kontrak + validate_narasi_teks.
§C Export integration — export_xlsx + konversi_map → Keterangan
    satuan besar; tanpa kmap → polos; window end-to-end; roundtrip
    impor tetap bersih; presence-blanking tak tersentuh.
§D Kartu UI config (Qt offscreen) — load config custom → form; dirty
    tracking; apply placeholder rusak DITOLAK; apply valid →
    config.json penuh + LIVE-APPLY ctx.config; baseline per-komponen;
    Kembalikan Default; aktif=False.
§E Parity wiring — export_xlsx meneruskan konversi_map; config_view
    pakai validate/resolve; config.json komentar baru; versi.

Pemakaian:
    QT_QPA_PLATFORM=offscreen python test_followup_narasi_v32349.py
    # exit 0 = PASS (§A-§C murni pandas/openpyxl; §D butuh PySide6
    # offscreen — pola test_deep_audit_v32346: bootstrap vendor glvnd)
"""
from __future__ import annotations

import contextlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# glvnd vendor utk sistem minimal (parity test_deep_audit_v32346 /
# test_ui_qt bootstrap) — best-effort: kegagalan tak menjatuhkan suite.
with contextlib.suppress(Exception):
    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()

import pandas as pd

import src.business.followup as fu
from src.business.followup import FollowUpStore, row_fingerprint
from src.business.followup_narasi import (
    DEFAULT_TEKS,
    NARASI_KONDISI,
    NARASI_PLACEHOLDER,
    NarasiExportContext,
    _fmt_delta_satuan,
    _fmt_dev_satuan,
    _fmt_qty_satuan,
    validate_narasi_teks,
)
from src.business.satuan_besar import uraikan_ke_satuan_besar
from src.version import APP_VERSION

_PASS = 0
_FAIL = 0


def check(name: str, ok: bool, detail: str = "") -> bool:
    global _PASS, _FAIL
    mark = "PASS" if ok else "FAIL"
    print(f"  [{mark}] {name}" + (f" — {detail}" if detail else ""))
    if ok:
        _PASS += 1
    else:
        _FAIL += 1
    return ok


def make_df(rows, satuan: str = "GR") -> pd.DataFrame:
    """rows: (barang, resto, jenis, tgl, nilai) → append1 frame."""
    return pd.DataFrame([
        {"Nama Barang": b, "NAMA RESTO": r, "JENIS": j, "Tanggal": t,
         "NILAI": v, "SATUAN": satuan}
        for b, r, j, t, v in rows
    ])


def snap_base(**over) -> dict:
    """Snapshot standar utk pasangan JBGHAS/GARPU PS satuan GR."""
    base = {
        "asal": "DEVIASI GR", "resto": "JBGHAS", "barang": "GARPU PS",
        "satuan": "GR", "aktif": "1", "h": 14,
        "so": 500.0, "sistem": 300.0, "deviasi": 200.0,
        "cek": "Naik Drastis",
        "so_m2": 225.0, "so_m1": 225.0, "so_p1": 0.0, "so_p2": 0.0,
        "loss_bom": 0.66,
    }
    base.update(over)
    return base


def kmap_karton(rasio: float = 1000.0) -> dict:
    """Peta konversi standar: GARPU PS dasar GR, kemasan KARTON."""
    return {"rasio": {("GARPU PS", "KARTON"): float(rasio)},
            "terkecil": {"GARPU PS": "GR"}, "konflik": set(),
            "n_rasio": 1, "n_barang": 1, "n_conflict": 0}


def kmap_pcs_dus() -> dict:
    """Peta alternatif: dasar PCS, kemasan DUS (rasio 24)."""
    return {"rasio": {("GARPU PS", "DUS"): 24.0},
            "terkecil": {"GARPU PS": "PCS"}, "konflik": set(),
            "n_rasio": 1, "n_barang": 1, "n_conflict": 0}


def df_bulan_lalu_anomali() -> pd.DataFrame:
    """Frame bukti user: naik 0→10.478 terjadi tgl -30 lalu; turun
    11.889→5.650 terjadi tgl -26 lalu; bulan ini SO stabil 5.650
    (tgl 1..3)."""
    rows = []
    for t, so, sa in [(-31, 0.0, 0.0), (-30, 10478.0, 0.0),
                      (-26, 11889.0, 0.0), (-25, 5650.0, 0.0)]:
        rows.append(("GARPU PS", "JBGHAS", "1.SO", t, so))
        rows.append(("GARPU PS", "JBGHAS", "2.SALDO AKHIR", t, sa))
    for t in (1, 2, 3):
        rows.append(("GARPU PS", "JBGHAS", "1.SO", t, 5650.0))
        rows.append(("GARPU PS", "JBGHAS", "2.SALDO AKHIR", t, 0.0))
    return make_df(rows)


def main() -> int:
    _tmp_base = tempfile.mkdtemp(prefix="narasi49_")
    _orig_base = fu._BASE
    fu._BASE = Path(_tmp_base)

    def fresh_store() -> FollowUpStore:
        shutil.rmtree(_tmp_base, ignore_errors=True)
        Path(_tmp_base).mkdir(parents=True, exist_ok=True)
        return FollowUpStore()

    print("=" * 64)
    print("  TEST NARASI v3.23.49 — WINDOW BULAN INI + SATUAN BESAR + "
          "UI CONFIG")
    print("=" * 64)

    # ==============================================================
    # §A WINDOW BULAN INI (tgl 1..H — bulan lalu dikecualikan)
    # ==============================================================
    print("\n§A Window bulan ini (bukti user 'tgl 30 lalu'/'tgl 26 "
          "lalu'):")
    ctx = NarasiExportContext(df_bulan_lalu_anomali())
    snap = snap_base(so=5650.0, sistem=0.0, deviasi=5650.0, h=3,
                     so_m2=5650.0, so_m1=5650.0)
    res = ctx.analisis(snap)
    check("A1 anomali naik 'tgl 30 lalu' + turun 'tgl 26 lalu' "
          "TIDAK dinarasikan (naik/turun tak terpicu)",
          "naik_tanpa_kiriman" not in res["kondisi"]
          and "turun_tanpa_keluaran" not in res["kondisi"]
          and "turun_drastis" not in res["kondisi"],
          str(res["kondisi"]))
    check("A2 narasi bebas frasa 'lalu' (tanggal cerita semua bulan "
          "ini)",
          "lalu" not in res["teks"], res["teks"][:80])

    # perubahan MELOMPAT batas bulan (penutupan -30 → tgl 2) dikecualikan
    rows = []
    for t, so in [(-30, 100.0), (2, 500.0), (3, 500.0)]:
        rows.append(("GARPU PS", "JBGHAS", "1.SO", t, so))
        rows.append(("GARPU PS", "JBGHAS", "2.SALDO AKHIR", t, 300.0))
    ctx2 = NarasiExportContext(make_df(rows))
    res2 = ctx2.analisis(snap_base(h=3, so=500.0, so_m1=100.0,
                                   so_m2=100.0, sistem=300.0,
                                   deviasi=200.0, so_p1=0.0, so_p2=0.0))
    check("A3 kenaikan melompati batas bulan (100 tgl 30 lalu → 500 "
          "tgl 2) TIDAK dinarasikan",
          "naik_tanpa_kiriman" not in res2["kondisi"],
          str(res2["kondisi"]))

    # pasangan 1.SO HANYA bulan lalu → tanpa narasi sama sekali
    rows3 = [("GARPU PS", "JBGHAS", "1.SO", -30, 100.0),
             ("GARPU PS", "JBGHAS", "2.SALDO AKHIR", -30, 100.0)]
    ctx3 = NarasiExportContext(make_df(rows3))
    res3 = ctx3.analisis(snap_base(h=3))
    check("A4 pasangan tanpa SATU PUN baris 1.SO bulan ini → jendela "
          "kosong → tanpa narasi",
          res3["kondisi"] == [] and res3["teks"] == "",
          str(res3["kondisi"]))

    # naik DALAM bulan ini tetap terpicu (kasus user v3.23.48 utuh)
    rows4 = []
    for t in (3, 12):
        rows4.append(("GARPU PS", "JBGHAS", "1.SO", t,
                      225.0 if t == 3 else 500.0))
        rows4.append(("GARPU PS", "JBGHAS", "2.SALDO AKHIR", t, 300.0))
    rows4.append(("GARPU PS", "JBGHAS", "1.SO", -31, 100.0))
    rows4.append(("GARPU PS", "JBGHAS", "2.SALDO AKHIR", -31, 300.0))
    ctx4 = NarasiExportContext(make_df(rows4))
    res4 = ctx4.analisis(snap_base())
    check("A5 naik dlm bulan ini (225 tgl 3 → 500 tgl 12) tetap "
          "terpicu + 'tgl 12' tanggal kejadian",
          res4["kondisi"][:1] == ["naik_tanpa_kiriman"]
          and "tgl 12" in res4["teks"],
          res4["teks"][:70])

    # 4.IN dlm bulan ini tetap menutup naik
    rows5 = [("GARPU PS", "JBGHAS", "1.SO", 3, 225.0),
             ("GARPU PS", "JBGHAS", "1.SO", 12, 500.0),
             ("GARPU PS", "JBGHAS", "4.IN", 12, 275.0),
             ("GARPU PS", "JBGHAS", "2.SALDO AKHIR", 3, 300.0),
             ("GARPU PS", "JBGHAS", "2.SALDO AKHIR", 12, 300.0)]
    ctx5 = NarasiExportContext(make_df(rows5))
    res5 = ctx5.analisis(snap_base())
    check("A6 4.IN di tanggal kejadian (bulan ini) menutup naik",
          "naik_tanpa_kiriman" not in res5["kondisi"],
          str(res5["kondisi"]))

    # deviasi_konstan hanya run DALAM bulan ini
    rows6 = []
    for t in range(-31, -24):          # 7 tanggal konstan bulan lalu
        rows6.append(("GARPU PS", "JBGHAS", "1.SO", t, 225.0))
        rows6.append(("GARPU PS", "JBGHAS", "2.SALDO AKHIR", t, 300.0))
    ctx6 = NarasiExportContext(make_df(rows6))
    res6 = ctx6.analisis(snap_base(h=3, so=225.0, sistem=300.0,
                                   deviasi=-75.0))
    check("A7 deviasi_konstan run 7 tanggal BULAN LALU → tidak "
          "terpicu (di luar jendela)",
          "deviasi_konstan" not in res6["kondisi"],
          str(res6["kondisi"]))
    rows7 = []
    for t in range(1, 6):              # 5 tanggal konstan bulan ini
        rows7.append(("GARPU PS", "JBGHAS", "1.SO", t, 225.0))
        rows7.append(("GARPU PS", "JBGHAS", "2.SALDO AKHIR", t, 300.0))
    ctx7 = NarasiExportContext(make_df(rows7))
    res7 = ctx7.analisis(snap_base(h=5, so=225.0, sistem=300.0,
                                   deviasi=-75.0))
    check("A8 deviasi_konstan run 5 tanggal BULAN INI → terpicu "
          "sejak tgl 1 hingga 5",
          "deviasi_konstan" in res7["kondisi"]
          and "tgl 1" in res7["teks"] and "5" in res7["teks"],
          res7["teks"][:80])

    # so_tidak_diinput tetap jalan (semua tanggal bulan ini)
    rows8 = []
    for t in (2, 5):
        rows8.append(("GARPU PS", "JBGHAS", "1.SO", t, 225.0))
        rows8.append(("GARPU PS", "JBGHAS", "2.SALDO AKHIR", t, 300.0))
    rows8.append(("SENDOK LAIN", "JBGHAS", "1.SO", 20, 10.0))
    rows8.append(("SENDOK LAIN", "JBGHAS", "2.SALDO AKHIR", 20, 10.0))
    ctx8 = NarasiExportContext(make_df(rows8))
    res8 = ctx8.analisis(snap_base(h=20, so=225.0, sistem=300.0,
                                   deviasi=-75.0))
    check("A9 so_tidak_diinput (terakhir tgl 5 < acuan 20) tetap "
          "terpicu",
          "so_tidak_diinput" in res8["kondisi"]
          and "tgl 5" in res8["teks"] and "20" in res8["teks"],
          str(res8["kondisi"]))

    # fallback h=None → acuan = max POSITIF pasangan (bulan ini)
    rows9 = [("GARPU PS", "JBGHAS", "1.SO", -30, 100.0),
             ("GARPU PS", "JBGHAS", "1.SO", 4, 100.0),
             ("GARPU PS", "JBGHAS", "2.SALDO AKHIR", -30, 100.0),
             ("GARPU PS", "JBGHAS", "2.SALDO AKHIR", 4, 100.0)]
    ctx9 = NarasiExportContext(make_df(rows9))
    res9 = ctx9.analisis(snap_base(h="", so=100.0, sistem=100.0,
                                   deviasi=0.0, cek=""))
    check("A10 snapshot tanpa h → acuan max positif pasangan (tgl 4), "
          "tanpa narasi bulan lalu",
          "lalu" not in res9["teks"]
          and ("tgl 4" in res9["teks"] or res9["teks"] == ""),
          res9["teks"][:60])

    # muncul_tanpa_sistem memakai tanggal bulan ini
    rows10 = []
    for t in (1, 2, 3):
        rows10.append(("GARPU PS", "JBGHAS", "1.SO", t, 50.0))
        rows10.append(("GARPU PS", "JBGHAS", "2.SALDO AKHIR", t, 0.0))
    ctx10 = NarasiExportContext(make_df(rows10))
    res10 = ctx10.analisis(snap_base(h=3, so=50.0, sistem=0.0,
                                     deviasi=50.0, cek=""))
    check("A11 muncul_tanpa_sistem t_ref = H bulan ini (tgl 3, bukan "
          "kunci bulan lalu)",
          "muncul_tanpa_sistem" in res10["kondisi"]
          and "tgl 3" in res10["teks"] and "lalu" not in res10["teks"],
          res10["teks"][:60])

    # ==============================================================
    # §B ANGKA SATUAN BESAR (rekap selisih IN → narasi)
    # ==============================================================
    print("\n§B Angka satuan besar (uraikan_ke_satuan_besar):")
    km = kmap_karton()
    check("B1 10478 → '10 KARTON 478 GR' (N kemasan + sisa dasar)",
          _fmt_qty_satuan(10478.0, "GARPU PS", "GR", km)
          == "10 KARTON 478 GR")
    check("B2 10000 sisa 0 → '10 KARTON' (tanpa sisa)",
          _fmt_qty_satuan(10000.0, "GARPU PS", "GR", km) == "10 KARTON")
    check("B3 478 < 1 kemasan → '478 GR' (satuan dasar)",
          _fmt_qty_satuan(478.0, "GARPU PS", "GR", km) == "478 GR")
    check("B4 0 → '0 GR'",
          _fmt_qty_satuan(0.0, "GARPU PS", "GR", km) == "0 GR")
    check("B5 TANPA kmap → angka polos gaya ID '10.478' (back-compat "
          "v3.23.48 persis)",
          _fmt_qty_satuan(10478.0, "GARPU PS", "GR", None) == "10.478")
    check("B6 satuan baris ≠ dasar (PCS vs GR) → fallback jujur "
          "nilai+satuan baris",
          _fmt_qty_satuan(10478.0, "GARPU PS", "PCS", km)
          == "10.478 PCS")
    check("B7 satuan '' (KOMPARASI/IMPORT) → angka polos tanpa satuan",
          _fmt_qty_satuan(10478.0, "GARPU PS", "", km) == "10.478")
    check("B8 negatif → kurung konvensi tabel '(10 KARTON 478 GR)'",
          _fmt_qty_satuan(-10478.0, "GARPU PS", "GR", km)
          == "(10 KARTON 478 GR)")
    check("B9 _fmt_dev_satuan: -1075 → 'kekurangan 1 KARTON 75 GR'; "
          "0 → '0'",
          _fmt_dev_satuan(-1075.0, "GARPU PS", "GR", km)
          == "kekurangan 1 KARTON 75 GR"
          and _fmt_dev_satuan(0.0, "GARPU PS", "GR", km) == "0")
    check("B10 _fmt_dev_satuan surplus + tanpa kmap → polos",
          _fmt_dev_satuan(1075.0, "GARPU PS", "GR", km)
          == "surplus 1 KARTON 75 GR"
          and _fmt_dev_satuan(-10478.0, "GARPU PS", "GR", None)
          == "kekurangan 10.478")
    check("B11 _fmt_delta_satuan bertanda: '+10 KARTON 478 GR' / "
          "'-5 KARTON 650 GR' / tanpa kmap '+10.478'",
          _fmt_delta_satuan(10478.0, "GARPU PS", "GR", km)
          == "+10 KARTON 478 GR"
          and _fmt_delta_satuan(-5650.0, "GARPU PS", "GR", km)
          == "-5 KARTON 650 GR"
          and _fmt_delta_satuan(10478.0, "GARPU PS", "GR", None)
          == "+10.478")
    check("B12 identik uraikan_ke_satuan_besar per angka (satu sumber "
          "kebenaran)",
          all(_fmt_qty_satuan(v, "GARPU PS", "GR", km)
              == uraikan_ke_satuan_besar(v, "GARPU PS", "GR", km)
              for v in (10478.0, 10000.0, 478.0, 0.0, 5650.0)))
    # kemasan DUS rasio 24 (satuan dasar PCS)
    kd = kmap_pcs_dus()
    check("B13 dasar PCS + kemasan DUS 24 → '11 DUS 10 PCS' (contoh "
          "user '11 karton 10 pack')",
          _fmt_qty_satuan(274.0, "GARPU PS", "PCS", kd) == "11 DUS 10 PCS")
    # konflik rasio dibuang → fallback nilai+satuan
    kkon = {"rasio": {("GARPU PS", "KARTON"): 1000.0,
                      ("GARPU PS", "PACK"): 10.0},
            "terkecil": {"GARPU PS": "GR"},
            "konflik": {("GARPU PS", "KARTON")}, "n_rasio": 2,
            "n_barang": 1, "n_conflict": 1}
    check("B14 kemasan KONFLIK dibuang → kemasan valid lain menang "
          "(10478 → '1047 PACK 8 GR')",
          _fmt_qty_satuan(10478.0, "GARPU PS", "GR", kkon)
          == "1047 PACK 8 GR")
    kkon2 = {"rasio": {("GARPU PS", "KARTON"): 1000.0},
             "terkecil": {"GARPU PS": "GR"},
             "konflik": {("GARPU PS", "KARTON")}, "n_rasio": 1,
             "n_barang": 1, "n_conflict": 1}
    check("B15 SEMUA kemasan konflik → fallback nilai+satuan "
          "(tanpa menebak)",
          _fmt_qty_satuan(10478.0, "GARPU PS", "GR", kkon2)
          == "10.478 GR")

    # user case end-to-end via analisis(): 0 → 10.478 (naik dlm bulan)
    rows_u = []
    for t, so in [(1, 0.0), (30, 10478.0)]:
        rows_u.append(("GARPU PS", "JBGHAS", "1.SO", t, so))
        rows_u.append(("GARPU PS", "JBGHAS", "2.SALDO AKHIR", t, 0.0))
    ctxu = NarasiExportContext(make_df(rows_u), konversi_map=km)
    resu = ctxu.analisis(snap_base(h=30, so=10478.0, sistem=0.0,
                                   deviasi=10478.0))
    check("B16 user case '0 → 10.478' + kmap → narasi memuat "
          "'0 GR → 10 KARTON 478 GR; +10 KARTON 478 GR'",
          "0 GR → 10 KARTON 478 GR" in resu["teks"]
          and "+10 KARTON 478 GR" in resu["teks"],
          resu["teks"][:110])

    # user case turun: 11.889 → 5.650 dlm bulan ini tanpa mutasi keluar
    rows_v = []
    for t, so in [(2, 11889.0), (9, 5650.0)]:
        rows_v.append(("GARPU PS", "JBGHAS", "1.SO", t, so))
        rows_v.append(("GARPU PS", "JBGHAS", "2.SALDO AKHIR", t, so))
    ctxv = NarasiExportContext(make_df(rows_v), konversi_map=km)
    resv = ctxv.analisis(snap_base(h=9, so=5650.0, sistem=5650.0,
                                   deviasi=0.0))
    check("B17 user case '11.889 → 5.650' + kmap → turun tanpa "
          "keluaran memuat '11 KARTON 889 GR → 5 KARTON 650 GR'",
          "turun_tanpa_keluaran" in resv["kondisi"]
          and "11 KARTON 889 GR → 5 KARTON 650 GR" in resv["teks"],
          resv["teks"][:100])

    # tanpa kmap → narasi angka polos (back-compat end-to-end)
    ctxv2 = NarasiExportContext(make_df(rows_v))
    resv2 = ctxv2.analisis(snap_base(h=9, so=5650.0, sistem=5650.0,
                                     deviasi=0.0))
    check("B18 tanpa kmap → narasi angka polos '11.889 → 5.650' "
          "(persis v3.23.48)",
          "11.889 → 5.650" in resv2["teks"]
          and "KARTON" not in resv2["teks"],
          resv2["teks"][:80])

    # kontrak placeholder: template default hanya memakai placeholder
    # dikenal; NARASI_PLACEHOLDER mencakup 8 kondisi + lanjut
    from string import Formatter

    ok_ph = True
    for k, tpl in DEFAULT_TEKS.items():
        fields = {fn for _, fn, _, _ in Formatter().parse(tpl) if fn}
        if not fields <= set(NARASI_PLACEHOLDER.get(k, ())):
            ok_ph = False
            print(f"     pelanggaran: {k}: {fields}")
    check("B19 DEFAULT_TEKS ⊆ NARASI_PLACEHOLDER (kontrak satu sumber "
          "kebenaran)",
          ok_ph and set(NARASI_PLACEHOLDER) == set(NARASI_KONDISI) | {"lanjut"}
          and len(NARASI_PLACEHOLDER) == 9)
    check("B20 validate_narasi_teks: template sah → []",
          validate_narasi_teks(
              {"naik_tanpa_kiriman": "X {tgl} {so_lama} → {so_baru} +{delta}"})
          == [])
    probs = validate_narasi_teks(
        {"naik_tanpa_kiriman": "X {tgl} {bogus}",
         "lanjut": "pola {tgl_akhir",
         "kondisi_ngaco": "abc",
         "turun_drastis": "   "})
    check("B21 validate_narasi_teks menangkap placeholder tak dikenal "
          "+ kurung tak seimbang + kondisi tak dikenal + kosong",
          len(probs) == 4, str(probs))
    check("B22 validate_narasi_teks non-dict → pesan tipe",
          validate_narasi_teks("aneh") == ["'teks' harus objek "
                                           "{kondisi: template}"])

    # ==============================================================
    # §C EXPORT INTEGRATION (export_xlsx + konversi_map + window)
    # ==============================================================
    print("\n§C Export integration:")
    from openpyxl import load_workbook

    tmp_c = tempfile.mkdtemp(prefix="narasi49_x_")

    store = fresh_store()
    snap_c = snap_base(h=30, so=10478.0, sistem=0.0, deviasi=10478.0,
                       so_m2=0.0, so_m1=0.0, so_p1=0.0, so_p2=0.0)
    fp_c = row_fingerprint(snap_c)
    store.rows[fp_c] = snap_c
    p_c = Path(tmp_c) / "satuan.xlsx"
    store.export_xlsx(str(p_c), closing_key=None,
                      konversi_map=km, append1_df=make_df(rows_u))
    ket = load_workbook(p_c)["FOLLOW UP"][2][11].value
    check("C1 export_xlsx + konversi_map → Keterangan memuat "
          "'0 GR → 10 KARTON 478 GR'",
          "10 KARTON 478 GR" in str(ket), str(ket)[:90])

    p_c2 = Path(tmp_c) / "polos.xlsx"
    store.export_xlsx(str(p_c2), closing_key=None,
                      append1_df=make_df(rows_u))
    ket2 = load_workbook(p_c2)["FOLLOW UP"][2][11].value
    check("C2 export_xlsx TANPA kmap → angka polos (back-compat "
          "pemanggil lama)",
          "10.478" in str(ket2) and "KARTON" not in str(ket2),
          str(ket2)[:80])

    # window bulan-lalu end-to-end: anomali 'tgl 30 lalu' tak muncul
    store2 = fresh_store()
    snap_w = snap_base(so=5650.0, sistem=0.0, deviasi=5650.0, h=3,
                       so_m2=5650.0, so_m1=5650.0, cek="Naik Drastis")
    fp_w = row_fingerprint(snap_w)
    store2.rows[fp_w] = snap_w
    p_w = Path(tmp_c) / "window.xlsx"
    store2.export_xlsx(str(p_w), closing_key=None,
                       konversi_map=km,
                       append1_df=df_bulan_lalu_anomali())
    ket_w = load_workbook(p_w)["FOLLOW UP"][2][11].value
    check("C3 export end-to-end: anomali 'tgl 30 lalu'/'tgl 26 lalu' "
          "TIDAK ditulis (bukti user)",
          "lalu" not in str(ket_w) and "Naik Drastis" in str(ket_w),
          str(ket_w)[:90])

    # roundtrip impor tetap bersih + idempoten dgn narasi satuan besar
    r_imp = store2.import_xlsx(str(p_w))
    check("C4 impor file export-sendiri: 0 duplikat + snapshot asal "
          "tak ternoda narasi",
          r_imp["n_added"] == 0
          and store2.rows[fp_w]["cek"] == "Naik Drastis",
          f"added={r_imp['n_added']}")

    # presence-blanking tak tersentuh konversi_map
    store3 = fresh_store()
    snap_p = snap_base(h=14)
    fp_p = row_fingerprint(snap_p)
    store3.rows[fp_p] = snap_p
    p_p = Path(tmp_c) / "presence.xlsx"
    store3.export_xlsx(str(p_p), closing_key=None, konversi_map=km,
                       append1_df=make_df(rows4))  # SO tgl 3, 12 saja
    vals_p = [c.value for c in
              load_workbook(p_p)["FOLLOW UP"][2]]
    check("C5 presence-blanking tetap jalan bersama kmap (tgl 13/14 "
          "tanpa baris 1.SO → sel KOSONG)",
          vals_p[5] is None and vals_p[6] is None,
          f"{vals_p[5]!r}/{vals_p[6]!r}")

    shutil.rmtree(tmp_c, ignore_errors=True)

    # ==============================================================
    # §D KARTU UI CONFIG (Qt offscreen — pola test_deep_audit §H)
    # ==============================================================
    print("\n§D Kartu UI config (offscreen):")
    import src.ui_qt.views.config_view as cvmod

    td = tempfile.mkdtemp(prefix="narasi49_ui_")
    ui_cfg = Path(td) / "config.json"
    ui_cfg.write_text(json.dumps({
        "RootPath": td + os.sep,
        "Folders": {"RekapBerjalan": "1. DEVIASI WEEKLY"},
        "Sheets": {},
        "FollowUpNarasi": {
            "aktif": True,
            "ambang": {"turun_pct": 40, "max_kondisi": 3},
            "teks": {"naik_tanpa_kiriman":
                     "CUSTOM {tgl} naik ({so_lama} -> {so_baru})"},
        },
    }, indent=2), encoding="utf-8")

    orig = (cvmod.config_path, cvmod.info_box, cvmod.warn_box)
    boxes: list[tuple] = []
    cvmod.config_path = lambda: ui_cfg
    cvmod.info_box = lambda *a, **k: boxes.append(("info", a))
    cvmod.warn_box = lambda *a, **k: boxes.append(("warn", a))

    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(sys.argv[:1])

    def pump(n: int = 8) -> None:
        for _ in range(n):
            app.processEvents()

    from src.config import Config
    from src.ui_qt.state import AppContext
    from src.ui_qt.views.config_view import ConfigViewQt

    cv = None
    try:
        ctx = AppContext(Config(str(ui_cfg)))
        cv = ConfigViewQt(ctx)
        pump(10)
        check("D1 kartu terbangun: 9 field teks + 5 ambang + checkbox",
              len(cv._ed_narasi_teks) == 9
              and len(cv._narasi_amb_widgets) == 5
              and cv._chk_narasi_aktif is not None)
        check("D2 _load_current: template custom + ambang custom "
              "dari config terisi ke form",
              cv._ed_narasi_teks["naik_tanpa_kiriman"].text()
              == "CUSTOM {tgl} naik ({so_lama} -> {so_baru})"
              and abs(cv._narasi_amb_widgets[0].value() - 40.0) < 1e-9
              and cv._narasi_amb_widgets[4].value() == 3
              and cv._ed_narasi_teks["lanjut"].text()
              == DEFAULT_TEKS["lanjut"])
        check("D3 form BERSIH setelah load (baseline dirty)",
              not cv._config_dirty())
        cv._ed_narasi_teks["lanjut"].setText("LANJUT {tgl_akhir}")
        check("D4 edit teks → dirty terdeteksi",
              cv._config_dirty() is True)
        # apply placeholder rusak → DITOLAK
        boxes.clear()
        cv._ed_narasi_teks["lanjut"].setText("bad {nope}")
        cv._narasi_apply()
        saved_bad = json.loads(
            ui_cfg.read_text(encoding="utf-8")).get("FollowUpNarasi",
                                                    {})
        check("D5 template rusak → DITOLAK: warn muncul + config TIDAK "
              "berubah + live-apply tidak jalan",
              any(b[0] == "warn" for b in boxes)
              and saved_bad.get("teks", {}).get(
                  "naik_tanpa_kiriman", "").startswith("CUSTOM")
              and "bad" not in json.dumps(saved_bad)
              and getattr(ctx.config, "FollowUpNarasi", {}).get(
                  "teks", {}).get("naik_tanpa_kiriman", "")
              .startswith("CUSTOM"),
              str([b[1][1][:30] if len(b[1]) > 1 else b[1]
                   for b in boxes])[:80])
        # edit field LAIN (RootPath) → apply narasi TIDAK menyapu dirty
        cv._ed_narasi_teks["lanjut"].setText("pola sampai {tgl_akhir}")
        cv._ed_root.setText("ZZZ_DIRTY_PATH_49")
        boxes.clear()
        cv._narasi_apply()
        pump(6)
        saved = json.loads(
            ui_cfg.read_text(encoding="utf-8"))["FollowUpNarasi"]
        check("D6 apply valid → config.json PENUH (9 teks + 5 ambang + "
              "aktif) + LIVE-APPLY ctx.config",
              saved["teks"]["lanjut"] == "pola sampai {tgl_akhir}"
              and len(saved["teks"]) == 9
              and len(saved["ambang"]) == 5
              and ctx.config.FollowUpNarasi["teks"]["lanjut"]
              == "pola sampai {tgl_akhir}",
              saved["teks"]["lanjut"][:40])
        check("D7 baseline per-komponen: RootPath edit LAIN tetap "
              "dirty setelah apply narasi (pola v3.23.46 P2)",
              cv._config_dirty() is True,
              f"root={cv._ed_root.text()!r}")
        cv._ed_root.setText(str(json.loads(
            ui_cfg.read_text(encoding="utf-8"))["RootPath"]))
        check("D8 RootPath dikembalikan → dirty BERSIH (apply narasi "
              "tak menyisakan false-dirty)",
              not cv._config_dirty())
        # aktif=False → apply → live-apply False
        cv._chk_narasi_aktif.setChecked(False)
        cv._narasi_apply()
        pump(4)
        check("D9 aktif=False → tersimpan + live-apply False (label "
              "NONAKTIF)",
              json.loads(ui_cfg.read_text(
                  encoding="utf-8"))["FollowUpNarasi"]["aktif"] is False
              and ctx.config.FollowUpNarasi["aktif"] is False
              and "NONAKTIF" in cv._lbl_narasi.text())
        # Kembalikan Default → form default, config BELUM berubah
        cv._narasi_default()
        check("D10 Kembalikan Default → form nilai bawaan + dirty "
              "(belum disimpan)",
              cv._ed_narasi_teks["naik_tanpa_kiriman"].text()
              == DEFAULT_TEKS["naik_tanpa_kiriman"]
              and json.loads(ui_cfg.read_text(
                  encoding="utf-8"))["FollowUpNarasi"]["aktif"] is False
              and cv._config_dirty() is True)
        # reload config membaca balik nilai file (validate-then-apply)
        cv._load_current()
        pump(6)
        check("D11 ↻ Reload Config → form mengikuti FILE kembali "
              "(dirty bersih)",
              cv._ed_narasi_teks["naik_tanpa_kiriman"].text()
              .startswith("CUSTOM")
              and not cv._config_dirty())
        # export follow up berikutnya memakai teks live (kontrak Qt)
        qt_fu = Path("src/ui_qt/views/followup_view.py").read_text(
            encoding="utf-8")
        check("D12 jalur export Qt membaca ctx.config.FollowUpNarasi "
              "(live-apply tersambung)",
              "FollowUpNarasi" in qt_fu)
    finally:
        cvmod.config_path, cvmod.info_box, cvmod.warn_box = orig
        if cv is not None:
            cv.close()
        pump(4)
        shutil.rmtree(td, ignore_errors=True)

    # ==============================================================
    # §E PARITY WIRING (source-level contract)
    # ==============================================================
    print("\n§E Parity wiring:")
    fu_src = Path("src/business/followup.py").read_text(encoding="utf-8")
    check("E1 export_xlsx meneruskan konversi_map ke "
          "NarasiExportContext",
          "konversi_map=konversi_map" in fu_src)
    check("E2 export_xlsx docstring v3.23.49 (window + satuan besar)",
          "v3.23.49" in fu_src and "KEMASAN" in fu_src)
    cv_src = Path("src/ui_qt/views/config_view.py").read_text(
        encoding="utf-8")
    check("E3 config_view memakai validate_narasi_teks + "
          "resolve_narasi_cfg (satu sumber kebenaran)",
          "validate_narasi_teks" in cv_src
          and "resolve_narasi_cfg" in cv_src)
    nar_src = Path("src/business/followup_narasi.py").read_text(
        encoding="utf-8")
    check("E4 followup_narasi: window t>=1.0 + uraikan_ke_satuan_besar",
          "t >= 1.0" in nar_src
          and "uraikan_ke_satuan_besar" in nar_src)
    cfg_json = Path("config.json").read_text(encoding="utf-8")
    check("E5 config.json _comment_narasi mendokumentasikan BULAN INI + "
          "SATUAN BESAR + UI Config",
          "BULAN INI" in cfg_json and "SATUAN BESAR" in cfg_json
          and "tab ⚙️ Config" in cfg_json)
    # v3.23.51 — dulunya hard-pin APP_VERSION == "3.23.49" (stale tiap
    # bump versi — pola anti hard-pin v3.11.57 test_ui_redesign §1);
    # kini cek KONSISTENSI: versi aktif HARUS = entri teratas CHANGELOG.
    import re as _re_e6
    _cl_e6 = _re_e6.search(
        r"^## v(\d+\.\d+\.\d+)",
        Path(__file__).with_name("CHANGELOG.md").read_text(
            encoding="utf-8"),
        _re_e6.MULTILINE)
    check("E6 versi aplikasi sinkron dgn entri teratas CHANGELOG",
          _cl_e6 is not None and _cl_e6.group(1) == APP_VERSION,
          f"APP_VERSION={APP_VERSION} · CHANGELOG teratas="
          f"{_cl_e6.group(1) if _cl_e6 else None}")

    # --- cleanup isolasi -------------------------------------------
    fu._BASE = _orig_base
    shutil.rmtree(_tmp_base, ignore_errors=True)

    print("\n" + "=" * 64)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL")
    if _FAIL == 0:
        print("  SEMUA TES NARASI v3.23.49 LULUS ✓")
    print("=" * 64)
    return 0 if _FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
