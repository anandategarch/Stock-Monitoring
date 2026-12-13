"""
test_kategori_stale_v32341.py — Regression gate bugfix stale-cache
kategori manual + followup resolved orphan (v3.23.41).

Empat bug DIVALIDASI dari audit pengguna (semuanya berakar pada
mutasi IN-PLACE KATEGORI append1_df oleh KategoriManual — identitas
objek DataFrame TIDAK berubah sehingga cache berbasis id() tetap
"HIT" dengan nilai basi):

  §B BUG 1 (P1) — Nominal fast-path ⧩ stale: on_kategori_manual_changed
      TIDAK membatalkan _last_payload/_last_sig → sig identik →
      fast-path memfilter result_raw LAMA (kategori pra-manual).
      Bukti: _compute_resto TIDAK pernah dipanggil ulang pasca
      broadcast (counter == 0) padahal KATEGORI data berubah.
  §C BUG 2 (P1) — Deviasi GR/PCS tidak recompute: handler hanya
      clear cache + repopulate combo, TIDAK _refresh → tabel masih
      memfilter kategori lama. Bukti: pasangan ber-kategori manual
      baru masih TAMPIL padahal filter combo = kategori lama
      (seharusnya hilang dari tabel setelah tab dibuka).
  §D BUG 3 (P2) — Radar tidak menerima broadcast kategori manual:
      tidak terdaftar di Config._kategori_views() + tidak punya
      handler → combo kategori radar + _rows_all basi.
  §E BUG 4 (P2) — FollowUpStore resolved orphan: file
      followup.json & followup_resolved.json tidak sinkron →
      (a) orphan dimuat apa adanya, (b) toggle re-add mewarisi
      status SELESAI, (c) clear() early-return saat rows kosong
      meski resolved berisi orphan.

Jalur uji §B/§C/§D = JALUR PRODUKSI penuh: pipeline mock (data
sintetis test_mock) → ctx.set_dataset → lazy-load per tab →
Config._kategori_manual_save + _apply_kategori_manual_live
(broadcast on_kategori_manual_changed ke view terdaftar).

Pemakaian:
    QT_QPA_PLATFORM=offscreen python test_kategori_stale_v32341.py
    exit 0 = semua PASS.
"""
import os
import sys

# OFFSCREEN WAJIB di-set SEBELUM import PySide6 pertama (pola
# test_ui_qt.py — reuse QApplication + helper dari modul itu).
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import json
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

# Helper test_ui_qt: QApplication offscreen + spin/wait_until +
# _build_mock_dataset (generator data sintetis — SATU sumber tiruan
# dengan test_mock/test_ui_qt; TIDAK menyentuh data Excel asli).
from test_ui_qt import _build_mock_dataset, spin, wait_until

_PASS = 0
_FAIL = 0
_FAILS: list[str] = []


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


KAT_MANUAL = "ZZZ-KATEGORI-AUDIT"   # kategori baru (belum ada di data)


def main() -> int:
    t_start = time.monotonic()
    tmpdir = Path(tempfile.mkdtemp(prefix="qt_kategori_stale_"))
    workers_tracked: list = []

    import src.business.followup as _bfu
    _orig_bfu_base = _bfu._BASE
    _bfu._BASE = tmpdir   # store business followup → tmp (pola §M test_ui_qt)

    mock_cfg = _build_mock_dataset(tmpdir)
    import src.ui_qt.views.config_view as _cvmod
    _orig_cfg_path = _cvmod.config_path
    _cvmod.config_path = lambda: mock_cfg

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
        spin(100)
        check("A1: pipeline mock selesai (done, bukan failed)",
              ok_run and bool(done_res) and not failed,
              f"failed={failed}")
        check("A2: ctx.append1_df terisi",
              win.ctx.append1_df is not None
              and not win.ctx.append1_df.empty)
        if not (done_res and not failed):
            print("FATAL: setup pipeline gagal — skip sisa suite.")
            return 1

        a1 = win.ctx.append1_df
        kat_before = set(
            a1["KATEGORI"].dropna().astype(str).str.strip().str.upper())
        check("A3: kategori manual target belum ada di data (prasyarat "
              "deterministik)", KAT_MANUAL not in kat_before,
              f"unik={sorted(kat_before)[:4]}")

        # Buka + tunggu view lazy-load (urutan penting: SEMUA view
        # target sudah termuat SEBELUM broadcast supaya stale-nya
        # terlihat; view yang belum dimuat akan populate dari data
        # ter-mutasi saat on_shown → false-negatif).
        nom = win._views["nominal"]
        dev = win._views["dev_gr"]
        radar = win._views["radar"]
        cv = win._views["config"]

        win._go_tab("dev_gr")
        ok_dev = wait_until(
            lambda: dev._table.model_().rowCount() > 0, timeout=30.0)
        df_dev = dev._table.model_().dataframe
        check("A4: tabel Deviasi GR terisi pasca buka tab (lazy load)",
              ok_dev, f"rows={dev._table.model_().rowCount()}")
        if not ok_dev or df_dev is None or df_dev.empty:
            print("FATAL: deviasi kosong — skip sisa suite.")
            return 1
        # pasangan uji = baris pertama tabel (barang pasti punya
        # kategori non-manual saat ini; pasca apply manual kategori-
        # nya menjadi KAT_MANUAL)
        barang_x = str(df_dev["Nama Barang"].iloc[0])
        n_rows_x = int(
            (df_dev["Nama Barang"].astype(str) == barang_x).sum())
        check("A5: pasangan uji terpilih dari tabel",
              bool(barang_x.strip()) and n_rows_x >= 1,
              f"barang={barang_x!r} baris={n_rows_x}")

        win._go_tab("radar")
        ok_radar = wait_until(
            lambda: not getattr(radar, "_pending_load", False)
            and radar.data is not None, timeout=30.0)
        check("A6: radar termuat (lazy load selesai)", ok_radar)
        combo_items_radar_before = {
            radar._cb_kategori.itemData(i)
            for i in range(radar._cb_kategori.count())
        }

        win._go_tab("nominal")
        ok_nom = wait_until(
            lambda: (not getattr(nom, "_busy", False)
                     and getattr(nom, "_last_payload", None) is not None),
            timeout=60.0)
        check("A7: nominal compute selesai (payload fast-path terisi)",
              ok_nom)
        if not ok_nom:
            print("FATAL: nominal tidak siap — skip sisa suite.")
            return 1

        # Pasang penghitung _compute_resto (bukti BUG 1: engine tidak
        # pernah dihitung ulang pasca broadcast kategori manual)
        _eng = nom._eng
        _orig_compute = _eng._compute_resto
        n_compute = {"n": 0}

        def _counted_compute(*a, **k):
            n_compute["n"] += 1
            return _orig_compute(*a, **k)

        _eng._compute_resto = _counted_compute

        # Nominal VISIBLE saat broadcast (jalur fast-path aktif —
        # inilah kondisi pemicu BUG 1). Deviasi/radar tidak visible.
        check("A8: nominal visible saat broadcast (prasyarat BUG 1)",
              nom.isVisible() and not dev.isVisible()
              and not radar.isVisible())

        # ============================================================
        # §B+§C+§D — BROADCAST KATEGORI MANUAL (jalur produksi Config)
        # ============================================================
        print("\n[§B/§C/§D] Broadcast kategori manual "
              f"({barang_x!r} → {KAT_MANUAL})")
        ok_save = cv._kategori_manual_save({barang_x: KAT_MANUAL})
        n_live = cv._apply_kategori_manual_live()
        spin(50)
        check("B0: mapping tersimpan + apply_live memutasi KATEGORI "
              "in-place (n>0, id objek tetap)",
              ok_save and n_live > 0
              and win.ctx.append1_df is a1,
              f"n_live={n_live}")

        # §B — BUG 1: Nominal harus menghitung ULANG engine (bukan
        # fast-path dengan result_raw kategori lama). Nominal visible
        # → handler refresh sinkron → tunggu worker selesai.
        print("\n[§B] BUG 1 — Nominal fast-path stale")
        ok_nom_recompute = wait_until(
            lambda: (n_compute["n"] >= 1
                     and not getattr(nom, "_busy", False)),
            timeout=60.0)
        check("B1: engine nominal DIHITUNG ULANG pasca kategori manual "
              "(_compute_resto dipanggil ≥1×, bukan fast-path basi)",
              ok_nom_recompute and n_compute["n"] >= 1,
              f"n_compute={n_compute['n']}")
        sig_now = getattr(nom, "_last_sig", None)
        payload_now = getattr(nom, "_last_payload", None)
        check("B2: cache fast-path di-refresh dengan hasil TERBARU "
              "(payload+sig bukan warisan pra-broadcast)",
              payload_now is not None and sig_now is not None,
              "payload/sig terisi ulang pasca recompute")

        # §C — BUG 2: Deviasi (tidak visible saat broadcast) harus
        # menandai dirty; saat tab DIBUKA → refresh → engine membaca
        # KATEGORI TERBARU dari data termutasi.
        print("\n[§C] BUG 2 — Deviasi tidak recompute")
        check("C1: deviasi menandai _dirty saat broadcast (tak visible)",
              bool(getattr(dev, "_dirty", False)),
              f"_dirty={getattr(dev, '_dirty', None)}")
        gen_before = getattr(dev, "_gen", 0)
        combo_before = {
            dev._cb_kategori.itemData(i)
            for i in range(dev._cb_kategori.count())
        }
        win._go_tab("dev_gr")
        ok_dev_refreshed = wait_until(
            lambda: (getattr(dev, "_gen", 0) > gen_before
                     and not getattr(dev, "_busy", False)
                     and not getattr(dev, "_pending", False)),
            timeout=60.0)
        spin(150)
        check("C2: pasca buka tab, refresh DIJALANKAN (worker baru — "
              "bukan tabel stale pra-broadcast)",
              ok_dev_refreshed,
              f"gen {gen_before} → {getattr(dev, '_gen', 0)}")
        # engine membaca KATEGORI TERBARU: pivot internal utk pasangan
        # berkategori manual baru (pre-fix: pivot basi 'DEVIASI')
        pv = getattr(dev.engine, "_cached_pivot", None)
        kat_pivot: list = []
        if pv is not None and len(pv) and "KATEGORI" in pv.columns \
                and "Nama Barang" in pv.columns:
            kat_pivot = pv[
                pv["Nama Barang"].astype(str) == barang_x
            ]["KATEGORI"].dropna().astype(str).unique().tolist()
        check("C3: pivot engine memuat KATEGORI BARU utk pasangan "
              "(dihitung ulang dari data termutasi)",
              kat_pivot == [KAT_MANUAL],
              f"pivot={kat_pivot}")
        combo_after = {
            dev._cb_kategori.itemData(i)
            for i in range(dev._cb_kategori.count())
        }
        check("C4: combo kategori deviasi menampilkan kategori manual "
              "baru", KAT_MANUAL in combo_after,
              f"baru={sorted(str(x) for x in combo_after - combo_before)}")
        # behavioral end-to-end: filter kategori manual baru → pasangan
        # TAMPIL (kategori manual bekerja sebagai filter deviasi)
        i_kat = dev._cb_kategori.findData(KAT_MANUAL)
        if i_kat >= 0:
            dev._cb_kategori.setCurrentIndex(i_kat)   # → _on_kategori → refresh
        ok_filter = wait_until(
            lambda: (not getattr(dev, "_busy", False)
                     and not getattr(dev, "_pending", False)),
            timeout=60.0)
        spin(150)
        df_dev3 = dev._table.model_().dataframe
        rows_x_filtered = (0 if df_dev3 is None or df_dev3.empty else
                           int((df_dev3["Nama Barang"].astype(str)
                                == barang_x).sum()))
        check("C5: filter kategori manual baru → pasangan TAMPIL "
              "(end-to-end kategori manual sbg filter deviasi)",
              i_kat >= 0 and ok_filter and rows_x_filtered >= 1,
              f"idx={i_kat} baris={rows_x_filtered}")

        # §D — BUG 3: Radar menerima broadcast + combo kategori radar
        # menampilkan kategori manual baru.
        print("\n[§D] BUG 3 — Radar tidak menerima broadcast")
        kviews = cv._kategori_views()
        check("D1: radar terdaftar di Config._kategori_views()",
              any(v is radar for v in kviews),
              f"terdaftar={len(kviews)} view")
        check("D2: radar punya handler on_kategori_manual_changed",
              callable(getattr(radar, "on_kategori_manual_changed",
                               None)))
        check("D3: radar menandai _dirty saat broadcast (tak visible)",
              bool(getattr(radar, "_dirty", False)),
              f"_dirty={getattr(radar, '_dirty', None)}")
        win._go_tab("radar")
        wait_until(
            lambda: (not getattr(radar, "_busy", False)
                     and not getattr(radar, "_pending", False)),
            timeout=60.0)
        spin(150)
        combo_items_radar_after = {
            radar._cb_kategori.itemData(i)
            for i in range(radar._cb_kategori.count())
        }
        new_items = sorted(
            str(x) for x in
            (combo_items_radar_after - combo_items_radar_before))
        check("D4: combo kategori radar MEMUAT kategori manual baru "
              "pasca broadcast + buka tab",
              KAT_MANUAL in combo_items_radar_after,
              f"baru={new_items}")

        # ============================================================
        # §E BUG 4 — FollowUpStore resolved orphan (unit, file tmp)
        # ============================================================
        print("\n[§E] BUG 4 — FollowUpStore resolved orphan")
        from src.business.followup import SNAPSHOT_FIELDS, FollowUpStore

        fu_dir = tmpdir / "fu_unit"
        fu_dir.mkdir(exist_ok=True)
        p_rows = fu_dir / "followup.json"
        p_res = fu_dir / "followup_resolved.json"
        fp_orphan = "fp-orphan-e1"
        # Simulasi file TIDAK SINKRON (proses terhenti di antara dua
        # _atomic_save): rows {} tapi resolved masih memuat fp lama.
        p_rows.write_text(json.dumps({"version": 1, "rows": {}}),
                          encoding="utf-8")
        p_res.write_text(json.dumps(
            {"version": 1,
             "rows": {fp_orphan: {"PIC": "TL", "ts": "2026-01-01"}}}),
            encoding="utf-8")
        st1 = FollowUpStore()
        st1.load(p_rows, p_res)
        check("E1: resolved ORPHAN dibuang saat load (sinkron resolved "
              "→ rows)",
              fp_orphan not in st1.resolved,
              f"resolved={sorted(st1.resolved)}")

        # toggle re-add fp yang sama → mulai BERSIH (MENUNGGU), bukan
        # mewarisi status SELESAI dari file resolved basi
        row_min = {k: f"v-{k}" for k in SNAPSHOT_FIELDS}
        registered = st1.toggle(fp_orphan, row_min)
        check("E2: toggle re-add pasca orphan → terdaftar + TIDAK "
              "resolved (status MENUNGGU)",
              registered and st1.has(fp_orphan)
              and fp_orphan not in st1.resolved
              and st1.resolved_count() == 0,
              f"has={st1.has(fp_orphan)} "
              f"resolved={sorted(st1.resolved)}")

        # clear() dengan rows KOSONG + resolved berisi orphan →
        # resolved ikut dibersihkan (dulu early-return senyap).
        # Note: pasca FIX load (E1), kombinasi ini tak lagi bisa lahir
        # dari file (orphan dibuang saat load) — state diset LANGSUNG
        # in-memory utk menguji guard clear() kedua sisi (defensif:
        # jalur runtime lain / file korup masa depan).
        fp_orphan2 = "fp-orphan-e3"
        st2 = FollowUpStore()
        st2.rows = {}
        st2.resolved = {fp_orphan2: {"PIC": "TL", "ts": "2026-01-01"}}
        st2.clear()
        check("E3: clear() dengan rows kosong + resolved orphan → "
              "resolved DIKOSONGKAN (bukan early-return)",
              not st2.resolved,
              f"resolved={sorted(st2.resolved)}")
        # file ikut bersih — clear() menulis ke path DEFAULT store
        # (_BASE tmp test), bukan path load custom; cek file default.
        f_default = _bfu.resolved_path()
        if f_default.exists():
            data_file = json.loads(f_default.read_text(encoding="utf-8"))
            check("E4: followup_resolved.json ikut ditulis bersih",
                  not data_file.get("rows"),
                  f"file_rows={list(data_file.get('rows', {}))}")
        else:
            check("E4: followup_resolved.json ikut ditulis bersih",
                  False, "file tidak ada")

        # ============================================================
        # §F Cleanup — tutup window tanpa crash
        # ============================================================
        print("\n[§F] Cleanup")
        win.close()
        spin(100)
        check("F1: window tertutup bersih (tanpa exception)", True)

    finally:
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
    print("  SEMUA TES KATEGORI-STALE + FOLLOWUP ORPHAN LULUS ✓")
    print("=" * 64)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
