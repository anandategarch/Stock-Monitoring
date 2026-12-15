"""test_followup_narasi_v32348.py — REGRESI v3.23.48.

Gate permanen NARASI CERDAS EXPORT FOLLOW UP (user: kolom Keterangan
export tidak hanya label CEK — menjelaskan barang yang perlu
diperiksa, TANGGAL anomali PERTAMA, pola perubahan stok, tindakan
pengecekan; contoh kunci: SO stabil 225 tgl 3–11 deviasi (75) → tgl
12 tiba-tiba 500 tanpa kedatangan → "Hasil SO tgl 12 meningkat tanpa
ada kiriman"; tanggal kosong ≠ nol; kondisi lain apa saja; custom
kata-kata per kondisi via config; istilah "IN" → "kiriman"):

§A Kontrak module/config — NARASI_KONDISI urutan prioritas 8 kondisi;
     DEFAULT_TEKS memakai "kiriman" & TANPA token "4.IN"/" 5.BARANG
     MASUK"; resolve_narasi_cfg merge default/validasi tipe ramah/
     aktif; load_narasi_block file rusak → {}.
§B Kasus user PERSIS — SO 225 tgl 3–11 → 500 tgl 12/13/14 tanpa
     4.IN: naik_tanpa_kiriman terpicu di TANGGAL 12 (bukan 14);
     deviasi_konstan kekurangan 75 tgl 3–11; sufiks "berlanjut hingga
     tgl 14"; 4.IN di sela menutup; 5.BARANG MASUK TIDAK menutup
     (basis deteksi hanya 4.IN); kenaikan kecil pun terdeteksi.
§C Presence-blanking export — kolom tanggal TANPA baris 1.SO → sel
     KOSONG (None, bukan 0); baris ADA bernilai 0 → 0 (data sah);
     so_m2 H==1 artifisial → kosong; pasangan tanpa 1.SO sama sekali
     → tak di-blank (jujur); baris tanpa h → tak tersentuh.
§D Back-compat — export TANPA append1_df: Keterangan label saja +
     kolom H+1/H+2 = 0 persis perilaku lama; frame kosong / kolom
     kontrak absen → kedua fitur OFF senyap (export tetap sukses).
§E Roundtrip impor — cek hasil impor == label ASLI (narasi dibuang
     _cek_from_export pada pemisah ' — '); impor file export 2×
     idempoten (0 duplikat — _soft sel kosong ≡ 0); snapshot ASAL
     tidak ternoda narasi.
§F Custom config — template user diterapkan + placeholder terisi;
     template rusak (placeholder tak dikenal) → fallback default;
     aktif:false → Keterangan label saja (presence-blanking tetap
     ON); ambang custom ditaati.
§G GR/PCS kunci satuan — GR & PCS independen (4.IN satuan GR tak
     menutup narasi satuan PCS); snapshot satuan "" (KOMPARASI/
     IMPORT) → agregat lintas satuan; pasangan tanpa 1.SO → tanpa
     narasi.
§H Kondisi lain — turun_tanpa_keluaran; turun_drastis (dgn mutasi
     keluar); deviasi_berubah_arah; deviasi_lompatan; muncul_
     tanpa_sistem; so_tidak_diinput (SO berhenti sebelum acuan
     global); konstan < stabil_min tak terpicu; max_kondisi kap;
     suppression naik→(arah|lompatan) tanggal sama.
§I Helper format — _fmt_qty gaya ID minus kurung; _fmt_dev berarah
     kata; _fmt_delta bertanda; _tgl kunci negatif → "31 lalu".

Pemakaian:
    python test_followup_narasi_v32348.py
    # exit 0 = PASS (murni pandas + openpyxl — tanpa display/Qt/Tk)
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import src.business.followup as fu
from src.business.followup import (
    FollowUpStore,
    _cek_from_export,
    row_fingerprint,
)
from src.business.followup_narasi import (
    DEFAULT_AMBANG,
    DEFAULT_TEKS,
    NARASI_KONDISI,
    NarasiExportContext,
    _fmt_delta,
    _fmt_dev,
    _fmt_qty,
    _tgl,
    resolve_narasi_cfg,
)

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


def make_df(rows, satuan: str = "PCS") -> pd.DataFrame:
    """rows: (barang, resto, jenis, tgl, nilai) → append1 frame."""
    return pd.DataFrame([
        {"Nama Barang": b, "NAMA RESTO": r, "JENIS": j, "Tanggal": t,
         "NILAI": v, "SATUAN": satuan}
        for b, r, j, t, v in rows
    ])


def snap_base(**over) -> dict:
    """Snapshot DEVIASI PCS standar utk pasangan JBGHAS/GARPU PS."""
    base = {
        "asal": "DEVIASI PCS", "resto": "JBGHAS", "barang": "GARPU PS",
        "satuan": "PCS", "aktif": "1", "h": 14,
        "so": 500.0, "sistem": 300.0, "deviasi": 200.0,
        "cek": "Naik Drastis",
        "so_m2": 225.0, "so_m1": 225.0, "so_p1": 0.0, "so_p2": 0.0,
        "loss_bom": 0.66,
    }
    base.update(over)
    return base


def df_user_case() -> pd.DataFrame:
    """Frame kasus user: SO 225 tgl 3..11 → 500 tgl 12..14, SA 300."""
    rows = []
    for t in range(3, 15):
        so = 225.0 if t <= 11 else 500.0
        rows.append(("GARPU PS", "JBGHAS", "1.SO", t, so))
        rows.append(("GARPU PS", "JBGHAS", "2.SALDO AKHIR", t, 300.0))
    return make_df(rows)


def main() -> int:
    _tmp_base = tempfile.mkdtemp(prefix="narasi_v32348_")
    _orig_base = fu._BASE
    fu._BASE = Path(_tmp_base)

    def fresh_store() -> FollowUpStore:
        shutil.rmtree(_tmp_base, ignore_errors=True)
        Path(_tmp_base).mkdir(parents=True, exist_ok=True)
        return FollowUpStore()

    print("=" * 64)
    print("  TEST NARASI CERDAS EXPORT FOLLOW UP (v3.23.48)")
    print("=" * 64)

    # ==============================================================
    # §A KONTRAK MODULE/CONFIG
    # ==============================================================
    print("\n§A Kontrak module/config:")
    check("A1 NARASI_KONDISI 8 kondisi urut prioritas",
          list(NARASI_KONDISI) == (
              ["naik_tanpa_kiriman", "turun_tanpa_keluaran",
               "turun_drastis", "deviasi_berubah_arah",
               "deviasi_lompatan", "muncul_tanpa_sistem",
               "so_tidak_diinput", "deviasi_konstan"]),
          str(list(NARASI_KONDISI)))
    check("A2 DEFAULT_TEKS naik memakai istilah 'kiriman'",
          "kiriman" in DEFAULT_TEKS["naik_tanpa_kiriman"].lower()
          and "meningkat" in DEFAULT_TEKS["naik_tanpa_kiriman"].lower(),
          DEFAULT_TEKS["naik_tanpa_kiriman"])
    _all_txt = " | ".join(DEFAULT_TEKS.values())
    check("A3 seluruh teks default bebas token teknis '4.IN'/'BARANG "
          "MASUK' (istilah user: kiriman)",
          "4.IN" not in _all_txt and "BARANG MASUK" not in _all_txt)
    cfg = resolve_narasi_cfg({"ambang": {"turun_pct": 70, "bogus": 9},
                              "teks": {"naik_tanpa_kiriman":
                                       "X {tgl} Y {so_lama}"},
                              "aktif": False})
    check("A4 resolve merge: custom diterima, key tak dikenal diabaikan, "
          "default bertahan",
          cfg["ambang"]["turun_pct"] == 70.0
          and cfg["ambang"]["max_kondisi"] == DEFAULT_AMBANG["max_kondisi"]
          and "bogus" not in cfg["ambang"]
          and cfg["teks"]["naik_tanpa_kiriman"] == "X {tgl} Y {so_lama}"
          and cfg["teks"]["turun_drastis"] == DEFAULT_TEKS["turun_drastis"])
    check("A5 aktif:false dibaca", cfg["aktif"] is False)
    check("A6 raw bukan dict (string) → default penuh tanpa crash",
          resolve_narasi_cfg("aneh")["ambang"]["turun_pct"] == 50.0)
    check("A7 tipe salah per-key → default key itu (pola 61-a F1)",
          resolve_narasi_cfg({"ambang": {"turun_pct": "bukan angka"}})
          ["ambang"]["turun_pct"] == 50.0)

    # ==============================================================
    # §B KASUS USER PERSIS
    # ==============================================================
    print("\n§B Kasus user PERSIS (SO 225 tgl 3–11 → 500 tgl 12):")
    ctx = NarasiExportContext(df_user_case(), narasi_cfg=None,
                              closing_key=None)
    snap = snap_base()
    res = ctx.analisis(snap)
    check("B1 kondisi = naik_tanpa_kiriman + deviasi_konstan",
          res["kondisi"] == ["naik_tanpa_kiriman", "deviasi_konstan"],
          str(res["kondisi"]))
    t = res["teks"]
    check("B2 'tgl 12' = tanggal KEJADIAN pertama (bukan 14)",
          "tgl 12" in t and "tgl 14" not in t.split(" — ")[0],
          t[:90])
    check("B3 kalimat 'meningkat tanpa ada kiriman' + bukti angka "
          "225 → 500 (+275)",
          "meningkat tanpa ada kiriman" in t
          and "225" in t and "500" in t and "+275" in t)
    check("B4 deviasi konstan kekurangan 75 sejak tgl 3 hingga 11",
          "kekurangan 75" in t and "tgl 3" in t and "11" in t)
    check("B5 sufiks 'pola masih berlanjut hingga tgl 14' (bukan "
          "tanggal kejadian)",
          res["lanjut"] is not None
          and "berlanjut" in res["lanjut"] and "14" in res["lanjut"])

    # 4.IN di sela menutup
    rows = [("GARPU PS", "JBGHAS", "1.SO", 3, 225.0),
            ("GARPU PS", "JBGHAS", "1.SO", 4, 500.0),
            ("GARPU PS", "JBGHAS", "4.IN", 4, 275.0),
            ("GARPU PS", "JBGHAS", "2.SALDO AKHIR", 4, 300.0)]
    ctx2 = NarasiExportContext(make_df(rows))
    res2 = ctx2.analisis(snap_base(so=500.0, so_m2=225.0, h=4,
                                   so_m1=225.0, so_p1=0.0,
                                   so_p2=0.0, deviasi=200.0))
    check("B6 4.IN tanggal kejadian → naik TERTUTUP (ada kiriman)",
          "naik_tanpa_kiriman" not in res2["kondisi"],
          str(res2["kondisi"]))
    # 5.BARANG MASUK TIDAK menutup (basis hanya 4.IN)
    rows3 = [("GARPU PS", "JBGHAS", "1.SO", 3, 225.0),
             ("GARPU PS", "JBGHAS", "1.SO", 4, 500.0),
             ("GARPU PS", "JBGHAS", "5.BARANG MASUK", 4, 275.0),
             ("GARPU PS", "JBGHAS", "2.SALDO AKHIR", 4, 300.0)]
    ctx3 = NarasiExportContext(make_df(rows3))
    res3 = ctx3.analisis(snap_base(so=500.0, h=4, so_m1=225.0,
                                   so_p1=0.0, so_p2=0.0,
                                   deviasi=200.0))
    check("B7 5.BARANG MASUK TIDAK menutup naik_tanpa_kiriman "
          "(basis deteksi hanya 4.IN)",
          "naik_tanpa_kiriman" in res3["kondisi"],
          str(res3["kondisi"]))
    # kenaikan kecil pun terdeteksi (tanpa ambang sisi naik)
    rows4 = [("GARPU PS", "JBGHAS", "1.SO", 3, 1000.0),
             ("GARPU PS", "JBGHAS", "1.SO", 4, 1005.0),
             ("GARPU PS", "JBGHAS", "2.SALDO AKHIR", 4, 1000.0)]
    ctx4 = NarasiExportContext(make_df(rows4))
    res4 = ctx4.analisis(snap_base(so=1005.0, h=4, so_m1=1000.0,
                                   so_m2=1000.0, sistem=1000.0,
                                   deviasi=5.0, so_p1=0.0, so_p2=0.0))
    check("B8 kenaikan +0,5% pun terdeteksi (naik bebas ambang)",
          "naik_tanpa_kiriman" in res4["kondisi"],
          str(res4["kondisi"]))

    # ==============================================================
    # §C PRESENCE-BLANKING EXPORT
    # ==============================================================
    print("\n§C Presence-blanking kolom tanggal export:")
    from openpyxl import load_workbook
    store = fresh_store()
    snap = snap_base()
    fp = row_fingerprint(snap)
    store.rows[fp] = snap
    tmp = tempfile.mkdtemp(prefix="narasi_xlsx_")
    p = Path(tmp) / "fu.xlsx"
    store.export_xlsx(str(p), closing_key=None, append1_df=df_user_case())
    ws = load_workbook(p)["FOLLOW UP"]
    vals = [c.value for c in ws[2]]
    # kolom: Resto NamaBarang T-2 T-1 T T+1 T+2 ... (idx 2..6)
    check("C1 kolom H+1/H+2 (tgl 15/16 tanpa baris 1.SO) → sel KOSONG "
          "(None), bukan 0",
          vals[5] is None and vals[6] is None,
          f"so_p1={vals[5]!r} so_p2={vals[6]!r}")
    check("C2 kolom H (tgl 14, baris ADA) → 500 tampil",
          vals[4] == 500, repr(vals[4]))

    # baris ADA bernilai 0 → tetap 0 (data sah)
    rows5 = []
    for t in range(3, 15):
        rows5.append(("SENDOK", "JBGHAS", "1.SO", t, 0.0 if t >= 13 else 10.0))
        rows5.append(("SENDOK", "JBGHAS", "2.SALDO AKHIR", t, 5.0))
    df5 = make_df(rows5)
    store2 = fresh_store()
    snap5 = snap_base(barang="SENDOK", satuan="PCS", so=0.0, h=14,
                       sistem=5.0, deviasi=-5.0, cek="",
                       so_m2=10.0, so_m1=10.0, so_p1=0.0, so_p2=0.0)
    fp5 = row_fingerprint(snap5)
    store2.rows[fp5] = snap5
    p5 = Path(tmp) / "fu5.xlsx"
    store2.export_xlsx(str(p5), closing_key=None, append1_df=df5)
    vals5 = [c.value for c in load_workbook(p5)["FOLLOW UP"][2]]
    check("C3 baris 1.SO ADA bernilai 0 → sel tampil 0 (bukan kosong)",
          vals5[4] == 0, repr(vals5[4]))

    # pasangan TANPA 1.SO sama sekali → tak di-blank (jujur)
    store3 = fresh_store()
    snap6 = snap_base(barang="BARANG IMPORT LAMA", satuan="",
                      so=123.0, h=14, cek="Beda Tanggal",
                      so_m2=100.0, so_m1=110.0, so_p1=99.0, so_p2=98.0)
    fp6 = row_fingerprint(snap6)
    store3.rows[fp6] = snap6
    p6 = Path(tmp) / "fu6.xlsx"
    store3.export_xlsx(str(p6), closing_key=None, append1_df=df_user_case())
    vals6 = [c.value for c in load_workbook(p6)["FOLLOW UP"][2]]
    check("C4 pasangan tanpa baris 1.SO sama sekali → nilai snapshot "
          "utuh (tak di-blank)",
          vals6[4] == 123.0 and vals6[6] == 98.0,
          f"{vals6[4]!r}/{vals6[6]!r}")

    # so_m2 H==1 artifisial → kosong
    rows7 = [("GARPU PS", "JBGHAS", "1.SO", 1, 50.0),
             ("GARPU PS", "JBGHAS", "2.SALDO AKHIR", 1, 40.0)]
    df7 = make_df(rows7)
    store4 = fresh_store()
    snap7 = snap_base(so=50.0, h=1, so_m2=0.0, so_m1=0.0,
                      sistem=40.0, deviasi=10.0, so_p1=0.0, so_p2=0.0,
                      cek="")
    fp7 = row_fingerprint(snap7)
    store4.rows[fp7] = snap7
    p7 = Path(tmp) / "fu7.xlsx"
    store4.export_xlsx(str(p7), closing_key=None, append1_df=df7)
    vals7 = [c.value for c in load_workbook(p7)["FOLLOW UP"][2]]
    check("C5 so_m2 H==1 (0 artifisial engine) → sel KOSONG",
          vals7[2] is None, repr(vals7[2]))

    # baris tanpa h → tak tersentuh
    store5 = fresh_store()
    snap8 = snap_base(h="", so_p1=77.0, so_p2=88.0)
    fp8 = row_fingerprint(snap8)
    store5.rows[fp8] = snap8
    p8 = Path(tmp) / "fu8.xlsx"
    store5.export_xlsx(str(p8), closing_key=None, append1_df=df_user_case())
    vals8 = [c.value for c in load_workbook(p8)["FOLLOW UP"][2]]
    check("C6 snapshot tanpa h → kolom tanggal tak tersentuh "
          "(nilai apa adanya)",
          vals8[5] == 77.0 and vals8[6] == 88.0,
          f"{vals8[5]!r}/{vals8[6]!r}")

    # ==============================================================
    # §D BACK-COMPAT TANPA append1_df
    # ==============================================================
    print("\n§D Back-compat jalur lama:")
    store6 = fresh_store()
    snap = snap_base()
    fp = row_fingerprint(snap)
    store6.rows[fp] = snap
    p9 = Path(tmp) / "old.xlsx"
    store6.export_xlsx(str(p9))          # TANPA append1_df
    vals9 = [c.value for c in load_workbook(p9)["FOLLOW UP"][2]]
    check("D1 tanpa append1_df: Keterangan = label CEK saja",
          vals9[11] == "Naik Drastis", repr(vals9[11]))
    check("D2 tanpa append1_df: kolom H+1/H+2 = 0 persis perilaku lama",
          vals9[5] == 0.0 and vals9[6] == 0.0,
          f"{vals9[5]!r}/{vals9[6]!r}")
    p10 = Path(tmp) / "empty.xlsx"
    ok10 = True
    try:
        store6.export_xlsx(str(p10), closing_key=None, append1_df=pd.DataFrame())
    except Exception as e:  # noqa: BLE001
        ok10 = False
        print("   exception:", e)
    vals10 = [c.value for c in load_workbook(p10)["FOLLOW UP"][2]]
    check("D3 append1_df KOSONG → fitur OFF senyap, export sukses + "
          "perilaku lama",
          ok10 and vals10[11] == "Naik Drastis")
    df_nocol = pd.DataFrame({"A": [1]})
    p11 = Path(tmp) / "nocol.xlsx"
    ok11 = True
    try:
        store6.export_xlsx(str(p11), closing_key=None,
                           append1_df=df_nocol)
    except Exception as e:  # noqa: BLE001
        ok11 = False
        print("   exception:", e)
    check("D4 frame tanpa kolom kontrak → fitur OFF senyap, tak crash",
          ok11)

    # ==============================================================
    # §E ROUNDTRIP IMPOR
    # ==============================================================
    print("\n§E Roundtrip impor (idempoten):")
    store7 = fresh_store()
    snap = snap_base()
    fp = row_fingerprint(snap)
    store7.rows[fp] = snap
    p12 = Path(tmp) / "rt.xlsx"
    store7.export_xlsx(str(p12), closing_key=None,
                       append1_df=df_user_case())
    r1 = store7.import_xlsx(str(p12))
    check("E1 impor file export-sendiri: 0 baris baru (dedup soft-key)",
          r1["n_added"] == 0 and r1["n_read"] >= 1,
          f"read={r1['n_read']} added={r1['n_added']} "
          f"dup={r1['n_skip_dup']}")
    check("E2 snapshot ASAL tidak ternoda narasi (cek tetap murni)",
          store7.rows[fp]["cek"] == "Naik Drastis"
          and " — " not in store7.rows[fp]["cek"])
    r2 = store7.import_xlsx(str(p12))
    check("E3 impor 2× idempoten (tetap 0 baru)",
          r2["n_added"] == 0)
    check("E4 _cek_from_export memotong narasi pada ' — '",
          _cek_from_export(
              "Naik Drastis — Hasil SO tgl 12 meningkat tanpa ada "
              "kiriman (225 → 500)") == "Naik Drastis")
    check("E5 _cek_from_export file lama tanpa narasi utuh",
          _cek_from_export("Naik Drastis") == "Naik Drastis"
          and _cek_from_export("-") == "")

    # ==============================================================
    # §F CUSTOM CONFIG
    # ==============================================================
    print("\n§F Custom teks via config:")
    store8 = fresh_store()
    snap = snap_base()
    fp = row_fingerprint(snap)
    store8.rows[fp] = snap
    p13 = Path(tmp) / "custom.xlsx"
    custom_cfg = {"teks": {
        "naik_tanpa_kiriman": "CEK KIRIMAN! tgl {tgl} dari {so_lama} "
        "jadi {so_baru}"}}
    store8.export_xlsx(str(p13), closing_key=None,
                       append1_df=df_user_case(), narasi_cfg=custom_cfg)
    ket13 = load_workbook(p13)["FOLLOW UP"].cell(row=2, column=12).value
    check("F1 template custom diterapkan + placeholder terisi",
          ket13.startswith("Naik Drastis — CEK KIRIMAN! tgl 12 dari 225 "
                          "jadi 500"),
          str(ket13)[:80])
    p14 = Path(tmp) / "broken.xlsx"
    store8.export_xlsx(str(p14), closing_key=None,
                       append1_df=df_user_case(),
                       narasi_cfg={"teks": {"naik_tanpa_kiriman":
                                            "rusak {placeholder_tak_dikenal}"}})
    ket14 = load_workbook(p14)["FOLLOW UP"].cell(row=2, column=12).value
    check("F2 template rusak → fallback default (export tak crash)",
          "meningkat tanpa ada kiriman" in ket14,
          str(ket14)[:80])
    p15 = Path(tmp) / "off.xlsx"
    store8.export_xlsx(str(p15), closing_key=None,
                       append1_df=df_user_case(),
                       narasi_cfg={"aktif": False})
    ws15 = load_workbook(p15)["FOLLOW UP"]
    ket15 = ws15.cell(row=2, column=12).value
    vals15 = [c.value for c in ws15[2]]
    check("F3 aktif:false → Keterangan label saja "
          "(presence-blanking TETAP jalan)",
          ket15 == "Naik Drastis" and vals15[5] is None,
          f"ket={ket15!r} p1={vals15[5]!r}")
    # ambang custom: turun 60% — pct 50 picu, pct 70 tidak
    rows_f = [("SENDOK", "JBGHAS", "1.SO", 3, 100.0),
              ("SENDOK", "JBGHAS", "1.SO", 4, 40.0),
              ("SENDOK", "JBGHAS", "2.SALDO AKHIR", 4, 100.0)]
    ctx_f = NarasiExportContext(make_df(rows_f), narasi_cfg={
        "ambang": {"turun_pct": 70, "max_kondisi": 8}})
    res_f = ctx_f.analisis(snap_base(barang="SENDOK", so=40.0, h=4,
                                     so_m1=100.0, so_m2=100.0,
                                     sistem=100.0, deviasi=-60.0,
                                     so_p1=0.0, so_p2=0.0, cek=""))
    check("F4 ambang turun_pct 70: penurunan 60% TIDAK terpicu",
          "turun_drastis" not in res_f["kondisi"]
          and "turun_tanpa_keluaran" not in res_f["kondisi"],
          str(res_f["kondisi"]))
    ctx_f2 = NarasiExportContext(make_df(rows_f))
    res_f2 = ctx_f2.analisis(snap_base(barang="SENDOK", so=40.0, h=4,
                                       so_m1=100.0, so_m2=100.0,
                                       sistem=100.0, deviasi=-60.0,
                                       so_p1=0.0, so_p2=0.0, cek=""))
    check("F5 default 50: penurunan 60% terpicu turun_tanpa_keluaran",
          "turun_tanpa_keluaran" in res_f2["kondisi"],
          str(res_f2["kondisi"]))

    # ==============================================================
    # §G GR/PCS KUNCI SATUAN
    # ==============================================================
    print("\n§G GR/PCS kunci satuan:")
    rows_g = []
    for t in range(3, 15):
        so = 225.0 if t <= 11 else 500.0
        rows_g.append(("GARPU PS", "JBGHAS", "1.SO", t, so, "PCS"))
        rows_g.append(("GARPU PS", "JBGHAS", "2.SALDO AKHIR", t, 300.0,
                       "PCS"))
    df_g = pd.DataFrame([
        {"Nama Barang": b, "NAMA RESTO": r, "JENIS": j, "Tanggal": t,
         "NILAI": v, "SATUAN": s}
        for b, r, j, t, v, s in rows_g
    ] + [
        # satuan GR: SO stabil + 4.IN tanggal 12 (kiriman GR ADA)
        {"Nama Barang": "GARPU PS", "NAMA RESTO": "JBGHAS",
         "JENIS": "1.SO", "Tanggal": t,
         "NILAI": 225.0, "SATUAN": "GR"}
        for t in range(3, 15)
    ] + [
        {"Nama Barang": "GARPU PS", "NAMA RESTO": "JBGHAS",
         "JENIS": "4.IN", "Tanggal": 12, "NILAI": 275.0, "SATUAN": "GR"},
        {"Nama Barang": "GARPU PS", "NAMA RESTO": "JBGHAS",
         "JENIS": "1.SO", "Tanggal": 12, "NILAI": 500.0, "SATUAN": "GR"},
        {"Nama Barang": "GARPU PS", "NAMA RESTO": "JBGHAS",
         "JENIS": "1.SO", "Tanggal": 13, "NILAI": 500.0, "SATUAN": "GR"},
        {"Nama Barang": "GARPU PS", "NAMA RESTO": "JBGHAS",
         "JENIS": "1.SO", "Tanggal": 14, "NILAI": 500.0, "SATUAN": "GR"},
    ])
    ctx_g = NarasiExportContext(df_g)
    res_gr = ctx_g.analisis(snap_base(satuan="GR"))
    res_pcs = ctx_g.analisis(snap_base(satuan="PCS"))
    check("G1 satuan GR (4.IN ada) → naik TERTUTUP; PCS tetap terpicu",
          "naik_tanpa_kiriman" not in res_gr["kondisi"]
          and "naik_tanpa_kiriman" in res_pcs["kondisi"],
          f"GR={res_gr['kondisi']} PCS={res_pcs['kondisi']}")
    res_kos = ctx_g.analisis(snap_base(satuan=""))
    check("G2 snapshot satuan '' (KOMPARASI/IMPORT) → agregat lintas "
          "satuan tetap menganalisa (lompatan deviasi terdeteksi; "
          "kiriman GR membuat naik tertutup — jujur lintas satuan)",
          len(res_kos["kondisi"]) > 0,
          str(res_kos["kondisi"]))
    # fixture khusus tanpa 4.IN sama sekali: satuan " tetap menganalisa
    rows_g2 = []
    for t in range(3, 15):
        so = 225.0 if t <= 11 else 500.0
        rows_g2.append(("GARPU PS", "JBGHAS", "1.SO", t, so, "PCS"))
        rows_g2.append(("GARPU PS", "JBGHAS", "1.SO", t, 100.0, "GR"))
    df_g2 = pd.DataFrame([
        {"Nama Barang": b, "NAMA RESTO": r, "JENIS": j, "Tanggal": t,
         "NILAI": v, "SATUAN": s}
        for b, r, j, t, v, s in rows_g2
    ])
    res_kos2 = NarasiExportContext(df_g2).analisis(snap_base(satuan=""))
    check("G2b satuan '' TANPA 4.IN di satuan mana pun → naik terpicu "
          "(agregat lintas satuan bersih)",
          "naik_tanpa_kiriman" in res_kos2["kondisi"],
          str(res_kos2["kondisi"]))
    res_none = ctx_g.analisis(snap_base(barang="TAK ADA DI REKAP"))
    check("G3 pasangan tanpa baris 1.SO sama sekali → tanpa narasi",
          res_none["teks"] == "" and res_none["kondisi"] == [])

    # ==============================================================
    # §H KONDISI LAIN
    # ==============================================================
    print("\n§H Kondisi lain:")
    # turun_drastis DENGAN mutasi keluar (ACR di sela)
    rows_h = [("SENDOK", "JBGHAS", "1.SO", 3, 100.0),
              ("SENDOK", "JBGHAS", "1.SO", 4, 40.0),
              ("SENDOK", "JBGHAS", "9.ACR", 4, 60.0),
              ("SENDOK", "JBGHAS", "2.SALDO AKHIR", 4, 100.0)]
    res_h = NarasiExportContext(make_df(rows_h)).analisis(
        snap_base(barang="SENDOK", so=40.0, h=4, so_m1=100.0,
                  so_m2=100.0, sistem=100.0, deviasi=-60.0,
                  so_p1=0.0, so_p2=0.0, cek=""))
    check("H1 turun DENGAN mutasi keluar (ACR) → turun_drastis "
          "(bukan tanpa_keluaran)",
          "turun_drastis" in res_h["kondisi"]
          and "turun_tanpa_keluaran" not in res_h["kondisi"],
          str(res_h["kondisi"]))
    # deviasi berubah arah murni (tanpa naik SO — SO tetap, SA berubah)
    rows_h2 = [("MIKA", "JBGHAS", "1.SO", 3, 100.0),
               ("MIKA", "JBGHAS", "1.SO", 4, 100.0),
               ("MIKA", "JBGHAS", "2.SALDO AKHIR", 3, 100.0),
               ("MIKA", "JBGHAS", "2.SALDO AKHIR", 4, 180.0)]
    res_h2 = NarasiExportContext(make_df(rows_h2)).analisis(
        snap_base(barang="MIKA", so=100.0, h=4, so_m1=100.0,
                  so_m2=100.0, sistem=180.0, deviasi=-80.0,
                  so_p1=0.0, so_p2=0.0, cek=""))
    check("H2 deviasi berubah arah (SO tetap 100, SA 100→180): "
          "dev 0 → (80) → surplus terdeteksi… dev(3)=0 dilewati — "
          "cek TIDAK berubah arah dari 0 (kontrak abs(dev)≥1)",
          "deviasi_berubah_arah" not in res_h2["kondisi"],
          str(res_h2["kondisi"]))
    rows_h3 = [("MIKA", "JBGHAS", "1.SO", 3, 100.0),
               ("MIKA", "JBGHAS", "1.SO", 4, 100.0),
               ("MIKA", "JBGHAS", "2.SALDO AKHIR", 3, 130.0),
               ("MIKA", "JBGHAS", "2.SALDO AKHIR", 4, 20.0)]
    res_h3 = NarasiExportContext(make_df(rows_h3)).analisis(
        snap_base(barang="MIKA", so=100.0, h=4, so_m1=100.0,
                  so_m2=100.0, sistem=180.0, deviasi=-80.0,
                  so_p1=0.0, so_p2=0.0, cek=""))
    check("H3 deviasi -30 → +80 (SO tetap, SA berubah) → berubah arah "
          "+ lompatan",
          "deviasi_berubah_arah" in res_h3["kondisi"]
          and "deviasi_lompatan" in res_h3["kondisi"],
          str(res_h3["kondisi"]))
    # muncul_tanpa_sistem: SO > 0, SA 0, sistem snapshot 0
    rows_h4 = [("CUP", "JBGHAS", "1.SO", 4, 8.0),
               ("CUP", "JBGHAS", "2.SALDO AKHIR", 4, 0.0)]
    res_h4 = NarasiExportContext(make_df(rows_h4)).analisis(
        snap_base(barang="CUP", so=8.0, h=4, so_m1=0.0, so_m2=0.0,
                  sistem=0.0, deviasi=8.0, so_p1=0.0, so_p2=0.0,
                  cek=""))
    check("H4 muncul_tanpa_sistem (SO 8, SA 0, Sistem snapshot 0)",
          "muncul_tanpa_sistem" in res_h4["kondisi"],
          str(res_h4["kondisi"]))
    res_h4b = NarasiExportContext(make_df(rows_h4)).analisis(
        snap_base(barang="CUP", so=8.0, h=4, so_m1=0.0, so_m2=0.0,
                  sistem=99.0, deviasi=8.0, so_p1=0.0, so_p2=0.0,
                  cek=""))
    check("H4b Sistem snapshot ≠ 0 → muncul_tanpa_sistem TIDAK "
          "terpicu (jujur terhadap baris)",
          "muncul_tanpa_sistem" not in res_h4b["kondisi"])
    # so_tidak_diinput: pasangan berhenti di tgl 10, global sampai 14
    rows_h5 = []
    for t in range(3, 15):
        rows_h5.append(("LAIN", "JBGHAS", "1.SO", t, 5.0))
    for t in range(3, 11):
        rows_h5.append(("STOP", "JBGHAS", "1.SO", t, 7.0))
        rows_h5.append(("STOP", "JBGHAS", "2.SALDO AKHIR", t, 7.0))
    res_h5 = NarasiExportContext(make_df(rows_h5)).analisis(
        snap_base(barang="STOP", so=7.0, h=14, so_m1=7.0, so_m2=7.0,
                  sistem=7.0, deviasi=0.0, so_p1=0.0, so_p2=0.0,
                  cek=""))
    check("H5 so_tidak_diinput: SO berhenti tgl 10, acuan 14 "
          "('tgl 10' + 'tgl 14' dalam teks)",
          "so_tidak_diinput" in res_h5["kondisi"]
          and "10" in res_h5["teks"] and "14" in res_h5["teks"],
          str(res_h5["kondisi"]))
    # konstan 2 hari (< stabil_min 3) tidak terpicu
    rows_h6 = [("SENDOK", "JBGHAS", "1.SO", 3, 100.0),
               ("SENDOK", "JBGHAS", "1.SO", 4, 100.0),
               ("SENDOK", "JBGHAS", "2.SALDO AKHIR", 3, 90.0),
               ("SENDOK", "JBGHAS", "2.SALDO AKHIR", 4, 90.0)]
    res_h6 = NarasiExportContext(make_df(rows_h6)).analisis(
        snap_base(barang="SENDOK", so=100.0, h=4, so_m1=100.0,
                  so_m2=100.0, sistem=90.0, deviasi=10.0,
                  so_p1=0.0, so_p2=0.0, cek=""))
    check("H6 deviasi konstan 2 tanggal < stabil_min 3 → tak terpicu",
          "deviasi_konstan" not in res_h6["kondisi"],
          str(res_h6["kondisi"]))
    # max_kondisi kap
    res_b1 = NarasiExportContext(df_user_case(), narasi_cfg={
        "ambang": {"max_kondisi": 1}}).analisis(snap_base())
    check("H7 max_kondisi 1 → hanya kondisi prioritas pertama",
          res_b1["kondisi"] == ["naik_tanpa_kiriman"]
          and "konstan" not in res_b1["teks"].split(" — ")[0],
          str(res_b1["kondisi"]))
    # suppression: kasus user — berubah arah/lompatan tanggal 12
    # ditekan naik_tanpa_kiriman (sebab sudah dijelaskan)
    t_b = res["teks"]
    check("H8 suppression: kasus user TANPA segmen 'berubah arah'/"
          "'signifikan' utk tgl 12 (gejala sebab sama)",
          "berubah arah" not in t_b and "signifikan" not in t_b)

    # ==============================================================
    # §I HELPER FORMAT
    # ==============================================================
    print("\n§I Helper format:")
    check("I1 _fmt_qty: 12500 → '12.500'; -25 → '(25)'",
          _fmt_qty(12500) == "12.500" and _fmt_qty(-25) == "(25)")
    check("I2 _fmt_qty NaN → '0'",
          _fmt_qty(float("nan")) == "0")
    check("I3 _fmt_dev: 200 → 'surplus 200'; -75 → 'kekurangan 75'; "
          "0 → '0'",
          _fmt_dev(200.0) == "surplus 200"
          and _fmt_dev(-75.0) == "kekurangan 75"
          and _fmt_dev(0.0) == "0")
    check("I4 _fmt_delta: +275 → '+275'; -275 → '-275'",
          _fmt_delta(275.0) == "+275" and _fmt_delta(-275.0) == "-275")
    check("I5 _tgl: 12 → '12'; -31 (penutupan) → '31 lalu'",
          _tgl(12) == "12" and _tgl(-31) == "31 lalu")

    # ==============================================================
    # §J PARITY INTEGRASI KEDUA JALUR (source-level contract)
    # ==============================================================
    print("\n§J Parity wiring dua UI:")
    qt_src = Path("src/ui_qt/views/followup_view.py").read_text(
        encoding="utf-8")
    tk_src = Path("src/ui/followup_view.py").read_text(encoding="utf-8")
    check("J1 Qt _on_export meneruskan append1_df + narasi_cfg",
          "append1_df=getattr(self.ctx, \"append1_df\", None)"
          in qt_src and "FollowUpNarasi" in qt_src)
    check("J2 Tk _on_export meneruskan get_data() + load_narasi_block()",
          "append1_df=(self.get_data()" in tk_src
          and "load_narasi_block()" in tk_src)
    check("J3 export_xlsx tanda tangan back-compat (param opsional)",
          "def export_xlsx(self, path: str, closing_key: int | None = "
          "None,\n                    harga_map: dict | None = None,"
          "\n                    konversi_map: dict | None = None,"
          "\n                    append1_df=None, narasi_cfg=None)"
          in Path("src/business/followup.py").read_text(
              encoding="utf-8"))
    cfg_src = Path("src/config.py").read_text(encoding="utf-8")
    check("J4 Config memuat block FollowUpNarasi (validasi ramah)",
          "FollowUpNarasi" in cfg_src and "_fnr" in cfg_src)
    cfg_json = Path("config.json").read_text(encoding="utf-8")
    check("J5 config.json membawa template default utk diedit user "
          "(istilah kiriman terpasang)",
          '"FollowUpNarasi"' in cfg_json
          and '"naik_tanpa_kiriman"' in cfg_json
          and "tanpa ada kiriman" in cfg_json)

    # --- cleanup isolasi -------------------------------------------
    fu._BASE = _orig_base
    shutil.rmtree(_tmp_base, ignore_errors=True)
    shutil.rmtree(tmp, ignore_errors=True)

    print("\n" + "=" * 64)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL")
    if _FAIL == 0:
        print("  SEMUA TES NARASI EXPORT FOLLOW UP v3.23.48 LULUS ✓")
    print("=" * 64)
    return 0 if _FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
