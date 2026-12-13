"""
test_worker_inflight_v32341.py — Regression gate CI-2 (v3.23.41):
perubahan SAAT worker masih berjalan + struktur konsisten_cells +
kunci IO follow-up + status jujur persist + epoch SharedPivotCache.

Kasus (semua berakar pada audit CI-2 pengguna):

  §B STRUKTUR konsisten_cells/fluktuatif_cells (P0 — traceback AKTUAL
      CI run 49080860514, nominal_view.py:942 "ValueError: too many
      values to unpack (expected 2)"): engine saldo_minus mengirim
      LIST STRING row-id, konsumsi lama meng-unpack sbg pasangan →
      _render_minus GAGAL sebelum set_dataframe (tabel minus basi).
  §C EPOCH SharedPivotCache (unit): put dgn epoch basi DITOLAK —
      invalidasi di tengah compute tidak bisa ditimpa balik oleh
      worker lama (anti re-entry).
  §D IN-FLIGHT kategori manual — DEVIASI: broadcast saat
      _compute_pivot berjalan → pivot final memuat KATEGORI BARU
      (pre-fix: worker lama menaruh pivot basi SETELAH clear →
      refresh berikutnya cache-HIT pivot kategori lama).
  §E IN-FLIGHT kategori manual — NOMINAL: broadcast saat
      _compute_resto berjalan → worker lama dibuang (gen) → engine
      dihitung ulang + cache fast-path ⧩ terisi hasil TERBARU.
  §F IN-FLIGHT kategori manual — RADAR: broadcast saat
      detect_shift_anomalies berjalan → gen dibump + pending di-flush
      + combo kategori memuat kategori baru.
  §G RADAR dataset BERGANTI saat worker jalan: hasil worker dataset
      LAMA dibuang; recompute dijalankan atas dataset BARU.
  §H RADAR dataset KOSONG saat worker jalan: baris lama TIDAK
      "hidup lagi" oleh done() worker basi (pre-fix: permanen sampai
      refresh berikutnya — jalur empty tak memasang _pending).
  §I FOLLOW UP impor vs CHECKBOX ✓ + tombol KOSONGKAN: mutasi store
      di tengah impor/export worker = race (merge tertimpa / export
      crash dict-changed-size) → centang ditolak + sel dipulihkan;
      Kosongkan diblok; tombol dinonaktifkan selama IO.
  §J FOLLOW UP status JUJUR saat persist gagal: impor dengan save()
      gagal → TIDAK ada status "✓ Impor" (hanya ⚠ KE MEMORI) + label
      kartu memuat ⚠; clear() dengan save gagal → ⚠ (bukan sukses).

Jalur uji §D/§E/§F = JALUR PRODUKSI penuh: pipeline mock (data
sintetis test_mock) → Config._kategori_manual_save +
_apply_kategori_manual_live (broadcast on_kategori_manual_changed)
SAAT worker target sedang berjalan (diperlambat deterministik).

Pemakaian:
    QT_QPA_PLATFORM=offscreen python test_worker_inflight_v32341.py
    exit 0 = semua PASS.
"""
import os
import sys

# OFFSCREEN WAJIB di-set SEBELUM import PySide6 pertama (pola
# test_ui_qt.py — reuse QApplication + helper dari modul itu).
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import shutil
import tempfile
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

try:
    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()
except Exception:
    pass

import pandas as pd

# Helper test_ui_qt: QApplication offscreen + spin/wait_until +
# _build_mock_dataset (generator data sintetis — SATU sumber tiruan
# dengan test_mock/test_ui_qt; TIDAK menyentuh data Excel asli).
from test_ui_qt import _build_mock_dataset, spin, wait_until

_PASS = 0
_FAIL = 0
_FAILS: list[str] = []

KAT_F = "ZZZ-INFLIGHT-DEV"      # §D deviasi
KAT_G = "ZZZ-INFLIGHT-NOM"      # §E nominal
KAT_H = "ZZZ-INFLIGHT-RADAR"    # §F radar


def check(desc: str, ok: bool, detail: str = "") -> bool:
    global _PASS, _FAIL
    mark = "PASS" if ok else "FAIL"
    print(f"  [{mark}] {desc}" + (f"  ({detail})" if detail else ""))
    if ok:
        _PASS += 1
    else:
        _FAIL += 1
        _FAILS.append(desc)
    return ok


def main() -> int:
    t_start = time.monotonic()
    tmpdir = Path(tempfile.mkdtemp(prefix="qt_inflight_"))
    workers_tracked: list = []

    import src.business.followup as _bfu
    _orig_bfu_base = _bfu._BASE
    _bfu._BASE = tmpdir   # store business followup → tmp (pola §M test_ui_qt)

    mock_cfg = _build_mock_dataset(tmpdir)
    import src.ui_qt.views.config_view as _cvmod
    _orig_cfg_path = _cvmod.config_path
    _cvmod.config_path = lambda: mock_cfg

    # Patch-point yang dipulihkan di finally (semua modul/instance).
    _patches: list = []

    def _patch(obj, name, value):
        _patches.append((obj, name, getattr(obj, name)))
        setattr(obj, name, value)

    try:
        # ============================================================
        # §A Setup — MainWindow + pipeline mock END-TO-END
        # ============================================================
        print("\n[§A] Setup (mock pipeline — data sintetis)")
        from src.ui_qt.app import MainWindow

        win = MainWindow()
        win.show()
        spin(50)

        from src.ui_qt.workers import PipelineWorker

        proses = win._views["proses"]
        done_res: dict = {}

        def _on_done(result: dict) -> None:
            done_res["result"] = result
            proses._on_done(result)

        w = PipelineWorker(parent=proses, config_path=str(mock_cfg))
        workers_tracked.append(w)
        w.done.connect(_on_done)
        failed: list = []
        w.failed.connect(lambda m, tb: failed.append(m))
        w.finished.connect(w.deleteLater)
        w.start()
        ok_run = wait_until(lambda: bool(done_res) or bool(failed),
                            timeout=120.0)
        spin(200)
        check("A1: pipeline mock selesai (done, bukan failed)",
              ok_run and bool(done_res) and not failed,
              f"failed={failed}")
        a1 = win.ctx.append1_df
        check("A2: ctx.append1_df terisi",
              a1 is not None and not a1.empty)
        if not (done_res and not failed):
            print("FATAL: setup pipeline gagal — skip sisa suite.")
            return 1

        nom = win._views["nominal"]
        dev = win._views["dev_gr"]
        radar = win._views["radar"]
        cv = win._views["config"]
        fv = win._views["followup"]

        win._go_tab("dev_gr")
        ok_dev = wait_until(
            lambda: dev._table.model_().rowCount() > 0, timeout=30.0)
        check("A3: tabel Deviasi GR terisi (lazy load)", ok_dev)
        if not ok_dev:
            print("FATAL: deviasi kosong — skip sisa suite.")
            return 1
        df_dev = dev._table.model_().dataframe
        barang_dev = str(df_dev["Nama Barang"].iloc[0])

        win._go_tab("radar")
        ok_radar = wait_until(
            lambda: not getattr(radar, "_pending_load", False)
            and radar.data is not None
            and not getattr(radar, "_busy", False), timeout=30.0)
        check("A4: radar termuat + idle", ok_radar)

        win._go_tab("nominal")
        ok_nom = wait_until(
            lambda: (not getattr(nom, "_busy", False)
                     and getattr(nom, "_last_payload", None) is not None),
            timeout=60.0)
        check("A5: nominal compute selesai (payload fast-path terisi)",
              ok_nom)
        if not ok_nom:
            print("FATAL: nominal tidak siap — skip sisa suite.")
            return 1

        # ============================================================
        # §B STRUKTUR konsisten_cells / fluktuatif_cells (traceback CI)
        # ============================================================
        print("\n[§B] Struktur konsisten_cells/fluktuatif_cells "
              "(traceback CI run 49080860514)")
        from src.business.saldo_minus_engine import MINUS_COLUMNS
        _cols_b = [c[0] for c in MINUS_COLUMNS]

        def _minus_item(i: int, tipe: str):
            vals = ["RESTO-B", "BARANG-B", "PCS", "-3", "25", "4",
                    "-3", "-1", tipe, "PO-1", "OPEN", "ket"]
            return ("", f"row_{i}", {"values": vals, "tags": ()})

        payload_b = {
            "items": [_minus_item(0, "Konsisten"),
                      _minus_item(1, "Fluktuatif")],
            "status": "tes", "kpi": "tes",
            "neg_cells": [("row_0", "Qty Mulai Minus")],
            "resto_khusus_cells": [],
            # kontrak ENGINE aktual: list STRING row-id (bukan pasangan)
            "konsisten_cells": ["row_0"],
            "fluktuatif_cells": ["row_1"],
        }
        err_b: list = []
        try:
            nom._render_minus(payload_b)
        except Exception as e:   # pre-fix: ValueError unpack (expected 2)
            err_b.append(f"{type(e).__name__}: {e}")
        model_b = nom._tbl3.model_()
        check("B1: _render_minus TIDAK raise pada bentuk LIST STRING "
              "row-id (kontrak engine saldo_minus)",
              not err_b and model_b.rowCount() == 2,
              f"err={err_b} rows={model_b.rowCount()}")
        fn_b = getattr(model_b, "_row_colors_fn", None)
        ok_b2 = callable(fn_b) and \
            fn_b({"__iid": "row_0"}) == ("#991b1b", None, False) and \
            fn_b({"__iid": "row_1"}) == ("#b45309", None, False) and \
            fn_b({"__iid": "row_9"}) == (None, None, False)
        check("B2: warna baris Konsisten (merah) / Fluktuatif (amber) "
              "TERPASANG via _row_colors (pre-fix: set tak pernah "
              "dibangun — exception lebih dulu)", ok_b2)
        # bentuk pasangan (iid, kolom) — kontrak neg_cells — juga
        # dinormalisasi (tahan-bentuk utk penyelarasan struktur masa depan)
        payload_b2 = dict(payload_b,
                          konsisten_cells=[("row_0", "Tipe")],
                          fluktuatif_cells=[("row_1", "Tipe")])
        err_b2: list = []
        try:
            nom._render_minus(payload_b2)
        except Exception as e:
            err_b2.append(f"{type(e).__name__}: {e}")
        model_b2 = nom._tbl3.model_()
        fn_b2 = getattr(model_b2, "_row_colors_fn", None)
        ok_b3 = (not err_b2 and model_b2.rowCount() == 2
                 and callable(fn_b2)
                 and fn_b2({"__iid": "row_0"}) == ("#991b1b", None, False)
                 and fn_b2({"__iid": "row_1"}) == ("#b45309", None, False))
        check("B3: bentuk PASANGAN (iid, kolom) dinormalisasi sama "
              "(elemen pertama = row-id)", ok_b3,
              f"err={err_b2}")

        # ============================================================
        # §C EPOCH SharedPivotCache (unit — anti re-entry)
        # ============================================================
        print("\n[§C] SharedPivotCache epoch — put epoch-basi DITOLAK")
        from src.business.shared_state import SharedPivotCache
        c = SharedPivotCache()
        d1, d2 = object(), object()
        p1, p2, p3 = object(), object(), object()
        e0 = c.epoch
        check("C1: put dgn epoch SAAT INI diterima",
              c.put(d1, 25, p1, epoch=e0) is True
              and c.get(d1, 25) is p1)
        c.clear()
        e1 = c.epoch
        check("C2: clear() membuang entri + BUMP epoch",
              e1 == e0 + 1 and c.get(d1, 25) is None)
        check("C3: put epoch BASI DITOLAK — pivot kategori lama dari "
              "worker in-flight tak bisa masuk kembali",
              c.put(d1, 25, p1, epoch=e0) is False
              and c.get(d1, 25) is None)
        check("C4: put dgn epoch BARU diterima kembali",
              c.put(d1, 25, p2, epoch=e1) is True
              and c.get(d1, 25) is p2)
        check("C5: backward-compat Tk — put TANPA epoch diterima apa "
              "adanya (jalur sinkron, tanpa worker in-flight)",
              c.put(d2, 26, p3) is True and c.get(d2, 26) is p3)
        c.clear()
        check("C6: epoch basi ditolak JUGA utk kunci (data,h) lain — "
              "kunci identitas tak menyelamatkan hasil basi",
              c.put(d1, 25, p1, epoch=e1) is False
              and c.get(d1, 25) is None)

        # ============================================================
        # §D IN-FLIGHT kategori manual — DEVIASI (anti re-entry pivot)
        # ============================================================
        print(f"\n[§D] In-flight kategori manual — Deviasi "
              f"({barang_dev!r} → {KAT_F})")
        win._go_tab("dev_gr")
        wait_until(lambda: not getattr(dev, "_busy", False)
                   and not getattr(dev, "_pending", False), timeout=60.0)
        spin(100)
        eng_d = dev.engine
        _orig_cp = eng_d._compute_pivot
        n_cp = {"n": 0}

        def _slow_cp(data, h, lalu_map=None, lalu_label=None):
            # compute SEKARANG (pra-mutasi) lalu tahan — meniru worker
            # yang mulai SEBELUM broadcast kategori manual.
            res = _orig_cp(data, h, lalu_map, lalu_label)
            n_cp["n"] += 1
            time.sleep(0.9)
            return res

        _patch(eng_d, "_compute_pivot", _slow_cp)
        # Pra-kondisi deterministik: bersihkan cache bersama + cache
        # engine supaya worker PERTAMA benar-benar menjalankan compute
        # PENUH (tanpa ini worker-1 cache-HIT entri §A → skenario
        # in-flight compute-saat-invalidasi tak pernah terjadi).
        win.ctx.shared_pivot_cache.clear()
        eng_d._cached_pivot = None
        eng_d._cached_h = None
        gen_d0 = getattr(dev, "_gen", 0)
        dev._refresh()
        ok_d_busy = wait_until(lambda: getattr(dev, "_busy", False),
                               timeout=10.0)
        ok_save_d = cv._kategori_manual_save({barang_dev: KAT_F})
        n_live_d = cv._apply_kategori_manual_live()
        spin(50)
        gen_d1 = getattr(dev, "_gen", 0)
        check("D1: broadcast saat worker deviasi BERJALAN → gen dibump "
              "(hasil worker lama dibuang) + KATEGORI termutasi in-place",
              ok_d_busy and ok_save_d and n_live_d > 0 and gen_d1 > gen_d0,
              f"busy={ok_d_busy} n_live={n_live_d} "
              f"gen {gen_d0}→{gen_d1}")
        ok_d_settle = wait_until(
            lambda: (not getattr(dev, "_busy", False)
                     and not getattr(dev, "_pending", False)
                     and not getattr(dev, "_dirty", False)), timeout=60.0)
        spin(200)
        n_cp_final = n_cp["n"]
        check("D2: pasca settle, recompute penuh dijalankan "
              "(_compute_pivot ≥ 2×: worker basi + worker baru)",
              ok_d_settle and n_cp_final >= 2,
              f"n_compute_pivot={n_cp_final} settle={ok_d_settle}")
        pv_d = getattr(eng_d, "_cached_pivot", None)
        kat_pivot_d: list = []
        if pv_d is not None and len(pv_d) and "KATEGORI" in pv_d.columns \
                and "Nama Barang" in pv_d.columns:
            kat_pivot_d = pv_d[
                pv_d["Nama Barang"].astype(str) == barang_dev
            ]["KATEGORI"].dropna().astype(str).unique().tolist()
        check("D3: pivot FINAL memuat KATEGORI BARU utk pasangan "
              "(anti re-entry: pivot basi worker lama TIDAK masuk "
              "kembali via cache bersama — pre-fix: cache-HIT basi)",
              kat_pivot_d == [KAT_F], f"pivot={kat_pivot_d}")
        cache_d = win.ctx.shared_pivot_cache
        ent_d = getattr(cache_d, "_entry", None)
        ok_d4 = (ent_d is not None and len(ent_d) >= 5
                 and ent_d[2] is pv_d)
        check("D4: entri SharedPivotCache = pivot TERBARU (epoch saat "
              "ini; bukan warisan worker basi)", ok_d4)

        # ============================================================
        # §E IN-FLIGHT kategori manual — NOMINAL (worker dibuang)
        # ============================================================
        print(f"\n[§E] In-flight kategori manual — Nominal (→ {KAT_G})")
        win._go_tab("nominal")
        wait_until(lambda: not getattr(nom, "_busy", False)
                   and not getattr(nom, "_pending", False), timeout=60.0)
        wait_until(lambda: getattr(nom, "_last_payload", None) is not None,
                   timeout=60.0)
        spin(100)
        eng_n = nom._eng
        _orig_cr = eng_n._compute_resto
        n_cr = {"n": 0}

        def _slow_cr(data, h):
            res = _orig_cr(data, h)
            n_cr["n"] += 1
            time.sleep(0.9)
            return res

        _patch(eng_n, "_compute_resto", _slow_cr)
        # Pra-kondisi deterministik: batalkan cache fast-path ⧩ supaya
        # worker PERTAMA mengambil jalur PENUH (tanpa ini worker-1
        # fast-path — hanya _prepare_rows, _compute_resto tak dipanggil
        # → skenario in-flight engine-saat-invalidasi tak terjadi).
        nom._last_payload = None
        nom._last_sig = None
        n_cr0 = n_cr["n"]
        gen_e0 = getattr(nom, "_gen", 0)
        nom._refresh()
        ok_e_busy = wait_until(lambda: getattr(nom, "_busy", False),
                               timeout=10.0)
        # target kategori nominal: barang KEDUA data (bebas — asersi
        # mekanisme; nominal filter kategori via _kategori_sel).
        _barangs_n = sorted(a1["Nama Barang"].dropna()
                            .astype(str).unique().tolist())
        barang_nom = next((b for b in _barangs_n if b != barang_dev),
                          _barangs_n[0])
        ok_save_e = cv._kategori_manual_save({barang_nom: KAT_G})
        n_live_e = cv._apply_kategori_manual_live()
        spin(50)
        gen_e1 = getattr(nom, "_gen", 0)
        check("E1: broadcast saat worker nominal BERJALAN → gen dibump "
              "+ cache fast-path dibatalkan",
              ok_e_busy and ok_save_e and n_live_e > 0 and gen_e1 > gen_e0,
              f"busy={ok_e_busy} gen {gen_e0}→{gen_e1}")
        ok_e_settle = wait_until(
            lambda: (not getattr(nom, "_busy", False)
                     and not getattr(nom, "_pending", False)
                     and not getattr(nom, "_dirty", False)), timeout=60.0)
        spin(200)
        check("E2: engine nominal DIHITUNG ULANG pasca broadcast "
              "in-flight (_compute_resto ≥ 2× sejak trigger)",
              ok_e_settle and (n_cr["n"] - n_cr0) >= 2,
              f"n_compute={n_cr['n'] - n_cr0} settle={ok_e_settle}")
        check("E3: cache fast-path ⧩ terisi hasil TERBARU (payload+sig "
              "bukan warisan pra-broadcast; pre-fix fast-path memfilter "
              "result_raw kategori lama)",
              getattr(nom, "_last_payload", None) is not None
              and getattr(nom, "_last_sig", None) is not None)

        # ============================================================
        # §F IN-FLIGHT kategori manual — RADAR (combo + recompute)
        # ============================================================
        print(f"\n[§F] In-flight kategori manual — Radar (→ {KAT_H})")
        win._go_tab("radar")
        wait_until(lambda: not getattr(radar, "_busy", False)
                   and not getattr(radar, "_pending", False)
                   and not getattr(radar, "_dirty", False), timeout=60.0)
        spin(100)
        import src.ui_qt.views.anomali_radar_view as radar_mod
        _orig_detect = radar_mod.detect_shift_anomalies
        n_dt = {"n": 0}

        def _slow_detect(data, h, **kw):
            res = _orig_detect(data, h, **kw)
            n_dt["n"] += 1
            time.sleep(0.8)
            return res

        _patch(radar_mod, "detect_shift_anomalies", _slow_detect)
        gen_f0 = getattr(radar, "_gen", 0)
        radar._refresh()
        ok_f_busy = wait_until(lambda: getattr(radar, "_busy", False),
                               timeout=10.0)
        _barangs_r = [b for b in _barangs_n if b not in (barang_dev,
                                                         barang_nom)]
        barang_radar = _barangs_r[0] if _barangs_r else barang_nom
        ok_save_f = cv._kategori_manual_save({barang_radar: KAT_H})
        n_live_f = cv._apply_kategori_manual_live()
        spin(50)
        gen_f1 = getattr(radar, "_gen", 0)
        check("F1: broadcast saat worker radar BERJALAN → gen dibump "
              "(worker basi dibuang; pre-v3.23.41 radar bahkan tak "
              "menerima broadcast)",
              ok_f_busy and ok_save_f and n_live_f > 0 and gen_f1 > gen_f0,
              f"busy={ok_f_busy} gen {gen_f0}→{gen_f1}")
        ok_f_settle = wait_until(
            lambda: (not getattr(radar, "_busy", False)
                     and not getattr(radar, "_pending", False)
                     and not getattr(radar, "_dirty", False)), timeout=60.0)
        spin(200)
        combo_f = {radar._cb_kategori.itemData(i)
                   for i in range(radar._cb_kategori.count())}
        check("F2: combo kategori radar MEMUAT kategori manual baru "
              "pasca broadcast in-flight + settle",
              KAT_H in combo_f,
              f"combo={sorted(str(x) for x in combo_f)[:5]}…")
        check("F3: deteksi radar DIJALANKAN ULANG (detect ≥ 2×: worker "
              "basi dibuang + worker baru dgn data termutasi)",
              ok_f_settle and n_dt["n"] >= 2,
              f"n_detect={n_dt['n']} settle={ok_f_settle}")

        # ============================================================
        # §G RADAR dataset BERGANTI saat worker jalan
        # ============================================================
        print("\n[§G] Radar — dataset berganti saat worker berjalan")
        wait_until(lambda: not getattr(radar, "_busy", False)
                   and not getattr(radar, "_pending", False), timeout=60.0)
        spin(100)
        data_g1 = radar.data
        data_g2 = a1.copy()   # objek BARU (identitas beda), isi termutasi
        check("G0: prasyarat — dataset baru BEDA OBJEK dari yang lama",
              data_g1 is not data_g2)
        detect_ids: list = []

        def _trace_detect(data, h, **kw):
            res = _orig_detect(data, h, **kw)
            detect_ids.append(id(data))
            time.sleep(0.8)
            return res

        _patch(radar_mod, "detect_shift_anomalies", _trace_detect)
        gen_g0 = getattr(radar, "_gen", 0)
        radar._refresh()
        ok_g_busy = wait_until(lambda: getattr(radar, "_busy", False),
                               timeout=10.0)
        radar.load_data(data_g2)   # dataset berganti DI TENGAH compute
        gen_g1 = getattr(radar, "_gen", 0)
        check("G1: load_data dgn dataset BARU saat worker jalan → gen "
              "dibump (hasil worker dataset LAMA dibuang — parity "
              "nominal/deviasi load_data)",
              ok_g_busy and gen_g1 > gen_g0,
              f"busy={ok_g_busy} gen {gen_g0}→{gen_g1}")
        ok_g_settle = wait_until(
            lambda: (not getattr(radar, "_busy", False)
                     and not getattr(radar, "_pending", False)),
            timeout=60.0)
        spin(200)
        check("G2: recompute dijalankan atas dataset BARU (detect "
              "terakhir membaca data_g2, bukan dataset lama)",
              ok_g_settle and bool(detect_ids)
              and detect_ids[-1] == id(data_g2)
              and radar.data is data_g2,
              f"n_detect={len(detect_ids)} "
              f"last_is_g2={bool(detect_ids) and detect_ids[-1] == id(data_g2)}")

        # ============================================================
        # §H RADAR dataset KOSONG saat worker jalan
        # ============================================================
        print("\n[§H] Radar — dataset KOSONG saat worker berjalan")
        wait_until(lambda: not getattr(radar, "_busy", False)
                   and not getattr(radar, "_pending", False), timeout=60.0)
        spin(100)
        # detect PALSU: 1 baris sintetis (mock nyata = 0 anomali —
        # tidak bisa membuktikan baris lama 'hidup lagi'); penundaan
        # tetap diberikan supaya load_data terjadi di tengah compute.
        _anom_row = {
            "resto": "RESTO-SINT", "barang": "BARANG-SINT",
            "satuan": "PCS", "kb": "barang-sint", "kr": "resto-sint",
            "satn": "PCS", "tgl_shift": 3, "durasi": 2, "ratio": 0.5,
            "dev_h": -12.0, "delta": -12.0, "in_qty": None,
            "in_tgl": None, "in_match": False,
        }

        def _fake_detect(data, h, **kw):
            time.sleep(0.8)
            return pd.DataFrame([_anom_row])

        _patch(radar_mod, "detect_shift_anomalies", _fake_detect)
        gen_h0 = getattr(radar, "_gen", 0)
        radar._refresh()
        ok_h_busy = wait_until(lambda: getattr(radar, "_busy", False),
                               timeout=10.0)
        radar.load_data(pd.DataFrame())   # dataset BARU = KOSONG
        gen_h1 = getattr(radar, "_gen", 0)
        check("H1: load_data KOSONG saat worker jalan → gen dibump "
              "(worker dataset lama dibatalkan)",
              ok_h_busy and gen_h1 > gen_h0,
              f"busy={ok_h_busy} gen {gen_h0}→{gen_h1}")
        ok_h_settle = wait_until(
            lambda: (not getattr(radar, "_busy", False)
                     and not getattr(radar, "_pending", False)),
            timeout=60.0)
        spin(200)
        rows_h = getattr(radar, "_rows_all", None)
        check("H2: tabel TETAP KOSONG — baris dataset lama TIDAK "
              "'hidup lagi' oleh done() worker basi (pre-fix: "
              "_rows_all ditimpa baris lama + jalur empty tak "
              "memasang _pending → basi PERMANEN)",
              ok_h_settle and radar.data is not None and radar.data.empty
              and rows_h == []
              and radar._table.model_().rowCount() == 0,
              f"rows={0 if rows_h is None else len(rows_h)} "
              f"table={radar._table.model_().rowCount()}")

        # ============================================================
        # §I FOLLOW UP — impor aman vs checkbox ✓ + tombol Kosongkan
        # ============================================================
        print("\n[§I] Follow Up — kunci IO: impor vs checkbox & Kosongkan")
        import src.ui_qt.views.followup_view as fvmod
        from src.business.followup import SNAPSHOT_FIELDS
        store = win.ctx.followup_store
        win._go_tab("followup")
        spin(100)
        row_a = {k: f"fuio-a-{k}" for k in SNAPSHOT_FIELDS}
        row_b = {k: f"fuio-b-{k}" for k in SNAPSHOT_FIELDS}
        store.toggle("fp-fuio-a", row_a)
        store.toggle("fp-fuio-b", row_b)
        spin(200)
        wait_until(lambda: fv._table.model_().rowCount() >= 2,
                   timeout=30.0)
        path_fu = tmpdir / "fu_io_v32341.xlsx"
        store.export_xlsx(str(path_fu))
        check("I1: prasyarat — 2 baris follow up terdaftar + file "
              "export tersedia",
              len(store) == 2 and path_fu.exists())

        _boxes = {"info": [], "warn": []}

        class _FakeFD:
            @staticmethod
            def getOpenFileName(*_a, **_k):
                return (str(path_fu), "")

        _patch(fvmod, "QFileDialog", _FakeFD)
        _patch(fvmod, "info_box",
               lambda p, t, x: _boxes["info"].append((t, x)))
        _patch(fvmod, "warn_box",
               lambda p, t, x: _boxes["warn"].append((t, x)))
        _patch(fvmod, "ask_yes_no", lambda *a, **k: True)

        _orig_import = store.import_xlsx

        def _slow_import(path):
            time.sleep(0.7)
            return _orig_import(path)

        _patch(store, "import_xlsx", _slow_import)
        fv._on_import()
        ok_i_busy = wait_until(lambda: fv._io_busy(), timeout=10.0)
        check("I2: pekerjaan impor BERJALAN (worker hidup) + tombol "
              "Kosongkan/Export/Impor dinonaktifkan",
              ok_i_busy and not fv._btn_clear.isEnabled()
              and not fv._btn_import.isEnabled()
              and not fv._btn_export.isEnabled())

        # (a) checkbox ✓ di-uncheck saat impor jalan → DITOLAK + pulih
        fv._on_check_toggled(0, False, None)
        spin(50)
        df_i2 = fv._table.model_().dataframe
        ci_i2 = list(df_i2.columns).index("✓")
        check("I3: uncheck ✓ saat impor jalan → DITOLAK: baris TETAP "
              "terdaftar + sel checkbox DIPULIHKAN (pre-fix: toggle "
              "mutasi store dari thread UI di tengah merge worker)",
              store.has("fp-fuio-a") and len(store) == 2
              and bool(df_i2.iat[0, ci_i2]) is True,
              f"n={len(store)} ✓={bool(df_i2.iat[0, ci_i2])}")

        # (b) tombol Kosongkan saat impor jalan → DIBLOK
        fv._on_clear()
        spin(50)
        check("I4: Kosongkan saat impor jalan → DIBLOK (info muncul, "
              "store tak tersentuh — pre-fix: clear() di tengah "
              "pembacaan/merge worker = race)",
              len(_boxes["info"]) >= 1 and len(store) == 2,
              f"info={len(_boxes['info'])} n={len(store)}")

        ok_i_done = wait_until(lambda: not fv._io_busy(), timeout=60.0)
        spin(200)
        check("I5: impor selesai (semua duplikat — n_added 0) + tombol "
              "dipulihkan sesuai state store",
              ok_i_done and len(store) == 2
              and fv._btn_clear.isEnabled()
              and fv._btn_export.isEnabled()
              and fv._btn_import.isEnabled())

        # ============================================================
        # §J FOLLOW UP — status jujur saat penyimpanan gagal
        # ============================================================
        print("\n[§J] Follow Up — tanpa status berhasil saat simpan gagal")
        statuses: list = []
        ctx = win.ctx
        _orig_set_status = ctx.set_status

        def _rec_status(text, kind="running"):
            statuses.append((str(text), kind))
            _orig_set_status(text, kind)

        _patch(ctx, "set_status", _rec_status)
        # kosongkan store dulu supaya impor menambah baris (n_added>0)
        store.clear()
        spin(150)
        _patch(store, "save", lambda p=None: False)   # persist GAGAL

        fv._on_import()
        ok_j_done = wait_until(lambda: not fv._io_busy(), timeout=60.0)
        spin(250)
        n_add_j = len(store)
        ok_j_no_succ = not any(t.startswith("✓ Impor")
                               for t, _k in statuses)
        ok_j_warn = any(("KE MEMORI" in t and "gagal disimpan" in t)
                        for t, _k in statuses)
        ok_j_box = any("gagal disimpan" in x for _t, x in _boxes["warn"])
        check("J1: impor dgn save() GAGAL → TIDAK ada status '✓ Impor' "
              "(pre-fix: res['error'] tetap None → sukses palsu)",
              ok_j_done and n_add_j == 2 and ok_j_no_succ,
              f"rows={n_add_j} status✓={ok_j_no_succ}")
        check("J2: status yang tampil = peringatan jujur (⚠ KE MEMORI "
              "+ gagal disimpan) + dialog peringatan",
              ok_j_warn and ok_j_box,
              f"warn_status={ok_j_warn} box={ok_j_box}")
        check("J3: label kartu follow up memuat catatan ⚠ TIDAK "
              "TERSIMPAN (parity Tk _consume_store_notes)",
              "⚠" in fv._lbl.text(), f"label={fv._lbl.text()!r}")

        # clear() dengan persist gagal → ⚠ (bukan 'dikosongkan')
        statuses.clear()
        fv._on_clear()
        spin(250)
        ok_j4 = (len(store) == 0
                 and not any(t == "Daftar Follow Up dikosongkan"
                             for t, _k in statuses)
                 and any(("MEMORI" in t and "gagal" in t)
                         for t, _k in statuses))
        check("J4: Kosongkan dgn save() GAGAL → status ⚠ jujur (bukan "
              "'Daftar Follow Up dikosongkan')",
              ok_j4, f"statuses={[t for t, _ in statuses][:3]}")

        # ============================================================
        # §K Cleanup — tutup window tanpa crash
        # ============================================================
        print("\n[§K] Cleanup")
        win.close()
        spin(100)
        check("K1: window tertutup bersih (tanpa exception)", True)

    finally:
        # pulihkan SEMUA patch (modul + instance) — urutan terbalik tak
        # wajib karena tioidak ada patch bertumpuk pada nama sama.
        for obj, name, orig in reversed(_patches):
            try:
                setattr(obj, name, orig)
            except Exception:
                pass
        try:
            _bfu._BASE = _orig_bfu_base
            _cvmod.config_path = _orig_cfg_path
        except Exception:
            pass
        for w_ in workers_tracked:
            try:
                if w_.isRunning():
                    cancel = getattr(w_, "cancel", None)
                    if callable(cancel):
                        cancel()
                    w_.wait(3000)
            except RuntimeError:
                pass
        shutil.rmtree(tmpdir, ignore_errors=True)

    print("\n" + "=" * 64)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL "
          f"({time.monotonic() - t_start:.1f}s)")
    if _FAILS:
        for f in _FAILS:
            print(f"   FAIL: {f}")
        print("=" * 64)
        return 1
    print("  SEMUA TES WORKER IN-FLIGHT + IO-LOCK LULUS ✓")
    print("=" * 64)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
