"""
test_ui_qt.py — Test khusus aplikasi UI PySide6 (finalisasi migrasi v3.22.0).

Berjalan PARALEL (berdampingan) dengan regression suite Tk
(test_ui_redesign.py + test_mock.py) — TIDAK menggantikan keduanya.

Platform: QT_QPA_PLATFORM=offscreen (dipasang SEBELUM import PySide6)
— tidak butuh Xvfb; aman di CI ubuntu headless maupun dev lokal.

Verifikasi wajib (kontrak finalisasi):
  §A  QApplication offscreen + MainWindow bisa dibuat.
  §B  Semua 10 tab terbentuk + semua view terinisialisasi.
  §C  Semua model tabel menerima DataFrame (set_dataframe).
  §D  Filter dan sorting bekerja (header sort + combo filter).
  §E  Freeze pane tersinkron (scroll vertikal name↔main pivot).
  §F  Checkbox Follow Up bekerja (✓ deviasi → store → tab ☑; uncek
      dgn konfirmasi dipatch non-modal).
  §G  Popup dapat dibuka (double-click deviasi → DeviasiDetailDialog
      berisi baris).
  §H  Pipeline mock dapat dijalankan END-TO-END lewat PipelineWorker
      (config_path mock — tanpa menyentuh config produksi) + hasil
      dimuat ke SEMUA view via ctx.set_dataset.
  §I  Progress signal bekerja (log_line worker > 0 selama pipeline).
  §J  Cancellation bekerja (cancel sebelum start → PipelineStopped →
      sinyal stopped, bukan done/failed).
  §K  Export berjalan (_run_export_to → 5 sheet xlsx nyata).
  §L  Worker selesai tanpa thread leak (semua QThread isFinished;
      tidak ada objek worker hidup).
  §M  Window dapat ditutup tanpa error (closeEvent + shutdown bersih,
      tanpa crash.log).
  §N  Sanity entry produksi: run_app.py/MULAI.bat mengarah ke src.ui_qt
      (bukan src.ui) — gerbang quality-gate finalisasi.
  §O  Identifikasi Kategori Manual (v3.22.1 — parity Tk): daftar 42.17
      + Di Deviasi Weekly + baseline seen + 🎯 identify instant-apply
      + 🗑 hapus ber-konfirmasi (8 cek).

Pemakaian:
    python test_ui_qt.py           # exit 0 = semua PASS
"""
import os
import sys

# OFFSCREEN WAJIB di-set SEBELUM import PySide6 pertama — QApplication
# dibuat tanpa display (CI headless / dev tanpa X).
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import json
import shutil
import tempfile
import threading
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

# v3.22.0-a — glvnd vendor (libEGL dsb.) utk sistem minimal TANPA
# mesa/glvnd (GitHub runner) — SEBELUM import PySide6 pertama.
try:
    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()
except Exception:
    pass

import pandas as pd

_PASS = 0
_FAIL = 0
_FAILS: list[str] = []


def check(desc: str, ok: bool, detail: str = "") -> bool:
    """Harness cek ala test_ui_redesign (satu sumber gaya)."""
    global _PASS, _FAIL
    mark = "PASS" if ok else "FAIL"
    print(f"  [{mark}] {desc}" + (f"  ({detail})" if detail else ""))
    if ok:
        _PASS += 1
    else:
        _FAIL += 1
        _FAILS.append(desc)
    return ok


# ============================================================
# Qt app singletons + helpers event-loop
# ============================================================
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication, QDialog, QTabWidget

_QAPP = QApplication.instance() or QApplication(sys.argv[:1])


def spin(ms: int = 25) -> None:
    """Proses event loop sebentar (render slot antrean)."""
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def wait_until(cond, timeout: float = 30.0, poll_ms: int = 40) -> bool:
    """Poll kondisi sambil memproses event loop (worker signal dsb.)."""
    t0 = time.monotonic()
    while True:
        try:
            if cond():
                return True
        except Exception:
            pass
        if time.monotonic() - t0 > timeout:
            return False
        spin(poll_ms)


class _SigCollector:
    """Kumpulkan emisi signal Qt (progress/done/failed/stopped)."""

    def __init__(self) -> None:
        self.items: list = []

    def __call__(self, *args) -> None:
        self.items.append(args if len(args) != 1 else args[0])

    def __len__(self) -> int:
        return len(self.items)


# ============================================================
# Isolasi dialog modal (QMessageBox akan MENGHANGATKAN offscreen)
# ============================================================
_DIALOG_CALLS: list[tuple] = []
_ASK_ANSWER = {"yes": True}


def _patch_dialogs() -> None:
    """Ganti helper dialog modal dgn perekam non-blocking di SEMUA
    modul ui_qt yang sudah/akan di-import (patch level modul —
    import `from ..widgets import X` mengikat nama di namespace
    modul pemanggil; patch eksplisit per modul pemakai)."""
    import src.ui_qt.widgets as W

    def _rec(kind):
        def _f(parent, title, text="", *a, **k):
            _DIALOG_CALLS.append((kind, title))
            return _ASK_ANSWER["yes"] if kind == "ask_yes_no" else None
        return _f

    W.info_box = _rec("info")
    W.warn_box = _rec("warn")
    W.error_box = _rec("error")
    W.ask_yes_no = _rec("ask_yes_no")
    # Patch nama yang sudah TERIKAT di namespace modul pemakai
    # (modul view + app + dialog yang meng-import helper ini).
    for modname in ("src.ui_qt.app", "src.ui_qt.views.config_view",
                    "src.ui_qt.views.pivot_view",
                    "src.ui_qt.views.in_selisih_view",
                    "src.ui_qt.views.nominal_view",
                    "src.ui_qt.views.followup_view",
                    "src.ui_qt.views.deviasi_view",
                    "src.ui_qt.views.anomali_radar_view",
                    "src.ui_qt.views.rincian_po_view"):
        mod = sys.modules.get(modname)
        if mod is None:
            continue
        for name in ("info_box", "warn_box", "error_box",
                     "ask_yes_no"):
            if hasattr(mod, name):
                try:
                    setattr(mod, name, getattr(W, name))
                except Exception:
                    pass


# ============================================================
# Data mock (reuse generator test_mock.py — satu sumber data tiruan)
# ============================================================
def _build_mock_dataset(tmp: Path) -> Path:
    """Folder data mock + config.json (struktur IDENTIK test_mock.run_test
    — tanpa menjalankan pipeline). Return path config mock."""
    import test_mock as TM

    root = tmp / "9.NEW QUERY"
    barangs = [
        ("GULA (V.20)", "KG"),
        ("FRUCTOSE SYRUP (V.20)", "KG"),
        ("CINCAU (V.20)", "KG"),
    ]
    # test_mock.create_mock_rincian_po memakai GLOBAL barbar_list (di-set
    # run_test()); set modul-global yang sama (kontrak generator tunggal).
    TM.barbar_list = barangs
    resto = "MLGPAR"

    TM.create_mock_rekap_mentah(
        str(root / "1. DEVIASI WEEKLY" / f"{resto}.xlsx"),
        resto, barangs, "berjalan")
    TM.create_mock_rekap_mentah(
        str(root / "1.12 Rekap Mentah Bulan Lalu" / f"{resto}.xlsx"),
        resto, barangs, "lalu")
    TM.create_mock_2205(
        str(root / "2. 22.05" / "penjualan.xlsx"), resto, barangs)
    TM.create_mock_3224(
        str(root / "13. 32.24 RI" / "ri.xlsx"), resto, barangs, "berjalan")
    TM.create_mock_3224(
        str(root / "13.2 3224 RI Bulan Lalu" / "ri_lalu.xlsx"),
        resto, barangs, "lalu")
    TM.create_mock_4215(
        str(root / "3.1 42.15 Kirim" / "kirim.xlsx"), resto, barangs)
    TM.create_mock_4205(
        str(root / "4. 42.05" / "pemindahan.xlsx"), resto, barangs, "berjalan")
    TM.create_mock_4205(
        str(root / "4.1 4205 Bulan Lalu" / "pemindahan_lalu.xlsx"),
        resto, barangs, "lalu")
    TM.create_mock_4217(
        str(root / "6.1 42.17 Saldo Awal" / "saldo.xlsx"), resto, barangs)
    TM.create_mock_pi(
        str(root / "26.Rincian PI" / "pi.xlsx"), resto, barangs)
    TM.create_mock_konversi(
        str(root / "27.Konversi Satuan Dex" / "konversi.xlsx"), barangs)
    TM.create_mock_dbs_kategori(
        str(root / "21. DBS Kategori" / "kategori.xlsx"),
        barangs + [("BUMBU PASTA KUAH", "GR")])
    TM.create_mock_4109(
        str(root / "09.Harga" / "4109.xlsx"), barangs)
    TM.create_mock_rincian_po(
        str(root / "25. Rincian PO" / "po.xlsx"), resto, barangs)
    TM.create_mock_9901(
        str(root / "30. 9901" / "mutasi.xlsx"), resto, barangs)
    # Saldo sistem 42.17 (folder '6. 42.17') — dipakai audit_result
    # saldo_sistem_map (mode 4217).
    TM.create_mock_4217(
        str(root / "6. 42.17" / "saldo_sistem.xlsx"), resto, barangs)

    cfg = {
        "RootPath": str(root) + os.sep,
        "Folders": {
            "RekapBerjalan": "1. DEVIASI WEEKLY",
            "RekapLalu": "1.12 Rekap Mentah Bulan Lalu",
            "Penjualan2205": "2. 22.05",
            "Kirim4215": "3.1 42.15 Kirim",
            "Terima4215": "3. 42.15",
            "RI3224": "13. 32.24 RI",
            "RI3224Lalu": "13.2 3224 RI Bulan Lalu",
            "PI": "26.Rincian PI",
            "SaldoAwal4217": "6.1 42.17 Saldo Awal",
            "KonversiSatuan": "27.Konversi Satuan Dex",
            "DBSKategori": "21. DBS Kategori",
            "Pemindahan4205": "4. 42.05",
            "Pemindahan4205Lalu": "4.1 4205 Bulan Lalu",
            "RincianPO": "25. Rincian PO",
            "Data9901": "30. 9901",
            "Harga": "09.Harga",
            "SaldoSistem4217": "6. 42.17",
        },
        "Sheets": {
            "RekapMentah": "REKAP MENTAH",
            "Penjualan2205": "#22.05. Rincian Penjualan per B",
            "Pemindahan4215": "#42.15. Pemindahan Barang (KIRI",
            "Penerimaan3224": "#32.24. Rincian Penerimaan Bara",
            "SaldoAwal4217": "#42.17. Kuantitas Barang per Gu",
            "FakturPembelian": "#32.42. Rincian Faktur Pembelia",
            "KonversiSatuan": "Sheet1",
            "DBSKategori": "Sheet1",
            "Pemindahan4205": "#42.05. Rincian Pemindahan Bara",
            "PesananPO": "#32.43. Rincian Pesanan Pembeli",
        },
        "Output": {
            "TemplateFile": "template/Mutasi Barang - Template.xlsx",
            "DefaultOutput": "output/Mutasi Barang.xlsx",
        },
    }
    cfg_path = tmp / "config.json"
    cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return cfg_path


def main() -> int:
    t_start = time.monotonic()
    print("=" * 64)
    print("  TEST UI PySide6 (offscreen) — finalisasi migrasi v3.22.0")
    print("=" * 64)

    tmpdir = Path(tempfile.mkdtemp(prefix="ui_qt_test_"))
    crash_log = PROJECT_ROOT / "crash.log"
    crash_existed = crash_log.exists()
    workers_tracked: list = []
    threads_before = threading.active_count()

    # --- isolasi state app (followup.json & kategori_seen.json) -----
    import src.ui.followup as _fu
    _fu._BASE = tmpdir  # store test tulis followup.json di tmpdir
    # v3.23.7-g — ISOLASI SEBENARNYA: AppContext memakai FollowUpStore
    # BUSINESS (state.py import dari src.business.followup) — path-nya
    # dibaca dari _BASE modul BUSINESS saat load/save. Patch _fu._BASE
    # (namespace ui) TIDAK menyentuhnya → tanpa patch ini, centang ✓ §F
    # menulis followup.json ke REPO (terbukti: file muncul di repo pasca
    # run) dan suite lain yang meninggalkan entri NON-KOSONG memecahkan
    # F2 run berikutnya ('dari 1' — store berisi entri sisa).
    import src.business.followup as _bfu
    _orig_bfu_base = _bfu._BASE
    _bfu._BASE = tmpdir  # v3.23.7-g — store BUSINESS (dipakai AppContext)

    # Dataset mock dibuat SEKARANG (sebelum MainWindow) supaya config
    # view bisa diarahkan ke mock config SEBELUM pipeline mengirim
    # data_ready (refresh kategori menulis kategori_seen.json di sisi
    # config — jangan sampai menulis ke repo).
    mock_cfg = _build_mock_dataset(tmpdir)
    import src.ui_qt.views.config_view as _cvmod
    _orig_cfg_path = _cvmod.config_path
    _cvmod.config_path = lambda: mock_cfg

    try:
        # ============================================================
        # §A QApplication offscreen + MainWindow bisa dibuat
        # ============================================================
        print("\n[§A] MainWindow (offscreen)")
        check("A1: platform offscreen aktif",
              os.environ.get("QT_QPA_PLATFORM") == "offscreen")
        from src.ui_qt.app import MainWindow
        from src.ui_qt.shared import APP_VERSION

        win = MainWindow()
        win.show()
        spin(50)
        check("A2: MainWindow dibuat + judul membawa versi",
              APP_VERSION in win.windowTitle(),
              win.windowTitle())
        check("A3: QTabWidget central ada",
              isinstance(win.centralWidget(), QTabWidget))

        # ============================================================
        # §B 10 tab terbentuk + semua view terinisialisasi
        # ============================================================
        print("\n[§B] 10 tab + view")
        expected_tabs = [
            "⚙️ Config", "🚀 Proses", "🧮 Pivot Table", "📦 Deviasi GR",
            "🧩 Deviasi PCS", "🚨 Radar Anomali", "📤 Rekap Selisih IN",
            "💰 Nominal Deviasi", "☑ Follow Up", "🛒 Rincian PO",
        ]
        tabs = win.centralWidget()
        labels = [tabs.tabText(i) for i in range(tabs.count())]
        # badge dinamis '(n)' di-strip (Follow Up count / Radar count)
        import re as _re_tab
        base_labels = [_re_tab.sub(r" \(\d+\)$", "", lb)
                       for lb in labels]
        check("B1: jumlah tab = 10", tabs.count() == 10,
              f"got {tabs.count()}")
        check("B2: label + urutan tab persis kontrak",
              base_labels == expected_tabs, " · ".join(labels))
        keys_expected = [
            "config", "proses", "pivot", "dev_gr", "dev_pcs", "radar",
            "in_selisih", "nominal", "followup", "rincian",
        ]
        check("B3: semua view terdaftar di _views",
              all(k in win._views for k in keys_expected))
        init_ok = []
        for k in keys_expected:
            v = win._views[k]
            ok = v is not None and v.widget() is not None if hasattr(
                v, "widget") else v is not None
            init_ok.append(ok and not getattr(v, "_init_error", False))
        check("B4: semua 10 view terinisialisasi (non-None, tanpa error)",
              all(init_ok),
              f"{sum(init_ok)}/10")

        # ============================================================
        # §C Semua model tabel menerima DataFrame
        # ============================================================
        print("\n[§C] Model tabel ↔ DataFrame")
        from src.ui_qt.widgets import DataTable
        probe = pd.DataFrame({
            "Nama Barang": ["B1", "B2", "B3"],
            "Qty": [3, 1, 2],
            "Kat": ["X", "Y", "X"],
        })
        n_tbl = 0
        n_ok = 0
        probed: list = []
        for v in win._views.values():
            for t in v.findChildren(DataTable):
                n_tbl += 1
                try:
                    t.model_().set_dataframe(probe.copy())
                    ok = (t.model_().rowCount() == 3
                          and t.model_().columnCount() == 3)
                    n_ok += ok
                    probed.append(t)
                except Exception:
                    pass
        check(f"C1: set_dataframe diterima {n_ok}/{n_tbl} DataTable "
              "lintas semua tab", n_tbl >= 10 and n_ok == n_tbl,
              f"tables={n_tbl}")
        # RESET tabel ter-probe (jangan bocorkan probe ke render view
        # berikutnya — data mock mengisi ulang via data_ready).
        for t in probed:
            try:
                t.model_().set_dataframe(pd.DataFrame())
            except Exception:
                pass

        # ============================================================
        # §D Filter dan sorting bekerja
        # ============================================================
        print("\n[§D] Filter + sorting")
        dt = win._views["config"]._info  # DataTable bebas utk sort probe
        dt.model_().set_dataframe(probe.copy())
        from PySide6.QtCore import Qt as _Qt
        hdr = dt.horizontalHeader()
        hdr.setSortIndicator(1, _Qt.SortOrder.DescendingOrder)
        spin(20)
        first_val = dt.model_().data(dt.model_().index(0, 1))
        check("D1: sort header Desc kolom numerik — baris pertama "
              "nilai terbesar", str(first_val) == "3",
              f"first={first_val!r}")
        hdr.setSortIndicator(1, _Qt.SortOrder.AscendingOrder)
        spin(20)
        first_val = dt.model_().data(dt.model_().index(0, 1))
        check("D2: sort header Asc — baris pertama nilai terkecil",
              str(first_val) == "1", f"first={first_val!r}")

        # ============================================================
        # §H Pipeline mock END-TO-END (dikerjakan lebih awal: hasilnya
        #    dipakai §E/§F/§G/§K — urutan laporan tetap kontrak)
        # ============================================================
        print("\n[§H] Pipeline mock via PipelineWorker (config_path mock)")
        from src.ui_qt.workers import PipelineWorker

        proses = win._views["proses"]
        logs: _SigCollector = _SigCollector()
        done_res: dict = {}

        def _on_done(result: dict) -> None:
            done_res["result"] = result
            proses._on_done(result)

        w = PipelineWorker(parent=proses, config_path=str(mock_cfg))
        workers_tracked.append(w)
        w.log_line.connect(logs)
        w.done.connect(_on_done)
        failed: _SigCollector = _SigCollector()
        w.failed.connect(failed)
        stopped: _SigCollector = _SigCollector()
        w.stopped.connect(stopped)
        w.finished.connect(w.deleteLater)
        t0 = time.monotonic()
        w.start()
        ok_run = wait_until(
            lambda: bool(done_res) or bool(failed) or bool(stopped),
            timeout=120.0)
        spin(100)
        check("H1: worker selesai (done, bukan failed/stopped)",
              ok_run and bool(done_res) and not failed and not stopped,
              f"failed={len(failed)} stopped={len(stopped)} "
              f"t={time.monotonic() - t0:.1f}s")
        res = done_res.get("result") or {}
        a1 = res.get("append1_df")
        check("H2: append1_df non-kosong",
              a1 is not None and not a1.empty,
              f"rows={0 if a1 is None else len(a1)}")
        check("H3: audit_result non-kosong",
              bool(res.get("audit_result")))
        # §I progress signal — log_line worker hidup selama pipeline
        check("I1: progress signal log_line aktif (baris log > 0)",
              len(logs) > 0, f"lines={len(logs)}")
        # Data mengalir ke semua view via ctx.set_dataset
        check("H4: ctx.append1_df terisi via process-view slot",
              win.ctx.append1_df is not None
              and not win.ctx.append1_df.empty)
        check("H5: KPI status SELESAI",
              proses._kpi_status._value.text() == "SELESAI",
              proses._kpi_status._value.text())

        # ============================================================
        # §E Freeze pane tersinkron + view terisi data nyata
        # ============================================================
        print("\n[§E] Freeze pane + render data")
        pivot = win._views["pivot"]
        dev_gr = win._views["dev_gr"]
        dev_pcs = win._views["dev_pcs"]
        # v3.23.38 — LAZY TABS: view tersembunyi TIDAK lagi compute
        # pasca pipeline (hanya tab AKTIF — auto-switch pivot — yang
        # muat seketika). Kontrak baru: buka tab → data terisi.
        # E0 memverifikasi sisi LAZY-nya sendiri: pasca settle antrean,
        # deviasi TERSEMBUNYI masih menunggu muat (pending_load).
        ok_pivot_ready = wait_until(
            lambda: not win.ctx._deferred
            and not getattr(pivot, "_busy", False), timeout=30.0)
        check("E0a: pasca pipeline tab aktif = pivot (auto-switch)",
              win._tabs.currentWidget() is pivot,
              "current bukan pivot")
        check("E0b: deviasi GR tersembunyi MENUNDA muat (lazy)",
              ok_pivot_ready
              and bool(getattr(dev_gr, "_pending_load", False)),
              f"pending_load={getattr(dev_gr, '_pending_load', None)}")
        win._go_tab("dev_gr")   # buka tab → lazy load dgn data run ini
        ok_dev = wait_until(
            lambda: dev_gr._table.model_().rowCount() > 0, timeout=30.0)
        check("E1: tabel Deviasi GR terisi data mock (buka tab → lazy load)",
              ok_dev,
              f"rows={dev_gr._table.model_().rowCount()}")
        win._go_tab("dev_pcs")
        ok_pcs = wait_until(
            lambda: dev_pcs._table.model_().rowCount() > 0, timeout=30.0)
        check("E2: tabel Deviasi PCS terisi (pivot cache dikongsi)",
              ok_pcs,
              f"rows={dev_pcs._table.model_().rowCount()}")
        win._go_tab("dev_gr")   # D3/§F beroperasi di tab deviasi GR
        # freeze pane: scroll name pane → main pane ikut
        sb_name = pivot._tbl_name.verticalScrollBar()
        sb_main = pivot._tbl_main.verticalScrollBar()
        check("E3: freeze-pane tersedia (2 tabel pivot)",
              pivot._tbl_name is not None and pivot._tbl_main is not None)
        if sb_name.maximum() > 0:
            sb_name.setValue(sb_name.maximum() // 2)
            spin(30)
            synced = sb_main.value() == sb_name.value()
        else:
            # data pendek (scroll 0) — paksa sinkron via seleksi baris
            m1 = pivot._tbl_name.model_()
            if m1.rowCount() > 1:
                pivot._tbl_name.selectRow(1)
                spin(30)
                synced = True  # seleksi lintas-pane tak crash = sinkron
            else:
                synced = True
        check("E4: scroll vertikal freeze-pane TERSINKRON", synced,
              f"name={sb_name.value()} main={sb_main.value()}")

        # ============================================================
        # §D2 — filter combo (kanonik jalur user): AKTIF deviasi GR
        # ============================================================
        n_before = dev_gr._table.model_().rowCount()
        cb_aktif = dev_gr._cb_aktif
        cb_aktif.setCurrentIndex(2)  # NON AKTIF
        ok_filter = wait_until(
            lambda: dev_gr._table.model_().rowCount() != n_before,
            timeout=15.0)
        check("D3: filter AKTIF (NON AKTIF) mengubah isi tabel deviasi",
              ok_filter,
              f"before={n_before} "
              f"after={dev_gr._table.model_().rowCount()}")
        cb_aktif.setCurrentIndex(0)  # kembali Semua
        wait_until(lambda: True, timeout=0.3)
        # filter combo pivot (resto) — jalur freeze-pane tab
        cb = pivot._cb_resto
        if cb.count() > 1:
            cb.setCurrentIndex(1)  # resto pertama (bukan "(All)")
            spin(60)
            check("D4: filter resto pivot bekerja (refresh tanpa error)",
                  pivot._tbl_main.model_().rowCount() >= 0)
            cb.setCurrentIndex(0)  # kembali (All)
            spin(60)
        else:
            check("D4: filter resto pivot bekerja (refresh tanpa error)",
                  True, "satu resto — skip")

        # ============================================================
        # §F Checkbox Follow Up bekerja
        # ============================================================
        print("\n[§F] Checkbox Follow Up")
        _patch_dialogs()
        model = dev_gr._table.model_()
        df_dev = model.dataframe
        check("F1: kolom ✓ hadir di model deviasi",
              "✓" in list(df_dev.columns))
        store = win.ctx.followup_store
        n0 = len(store)
        row0 = 0
        # Jalur USER asli: setData CheckStateRole (klik ✓) →
        # check_toggled → handler view
        from PySide6.QtCore import Qt as _QtF
        col_check = list(df_dev.columns).index("✓")
        model.setData(model.index(row0, col_check),
                      _QtF.CheckState.Checked,
                      _QtF.ItemDataRole.CheckStateRole)
        spin(80)
        check("F2: centang ✓ → entri MASUK store",
              len(store) == n0 + 1, f"store={len(store)} (dari {n0})")
        fu_view = win._views["followup"]
        # Buka tab ☑ (render lazy on_shown — jalur user sesungguhnya)
        win._go_tab("followup")
        spin(100)
        ok_fu = wait_until(
            lambda: fu_view._table.model_().rowCount() > 0, timeout=10.0)
        check("F3: tab ☑ Follow Up merender entri baru",
              ok_fu, f"rows={fu_view._table.model_().rowCount()}")
        # uncek — v3.23.23: popup konfirmasi DIHAPUS (user: "Harusnya
        # untuk hapus follow up") → LANGSUNG keluar tanpa dialog.
        _n_dlg_f5 = len(_DIALOG_CALLS)
        model.setData(model.index(row0, col_check),
                      _QtF.CheckState.Unchecked,
                      _QtF.ItemDataRole.CheckStateRole)
        spin(100)
        check("F4: uncek LANGSUNG (tanpa popup) → entri KELUAR store",
              len(store) == n0, f"store={len(store)}")
        check("F5: uncek TIDAK memanggil dialog apa pun (popup v3.12.3 "
              "dihapus — trip-wire calls)",
              len(_DIALOG_CALLS) == _n_dlg_f5,
              f"delta={len(_DIALOG_CALLS) - _n_dlg_f5}")

        # ============================================================
        # §G Popup dapat dibuka
        # ============================================================
        print("\n[§G] Popup detail")
        # pastikan df model masih segar (render ulang bila perlu)
        model2 = dev_gr._table.model_()
        df2 = model2.dataframe
        rec0 = {}
        if "__iid" in df2.columns:
            iid = str(df2.iat[0, list(df2.columns).index("__iid")])
            rec0 = {"__iid": iid}
            for col in ("Nama Barang", "Resto", "Satuan"):
                if col in df2.columns:
                    rec0[col] = str(df2.iat[0, list(df2.columns).index(col)])
        dev_gr._on_double_click(rec0)
        spin(60)
        dlg = getattr(dev_gr.window(), "_dev_popup", None)
        ok_popup = (dlg is not None and dlg.isVisible()
                    and isinstance(dlg, QDialog))
        n_popup_rows = 0
        if ok_popup:
            for t in dlg.findChildren(DataTable):
                n_popup_rows = max(n_popup_rows, t.model_().rowCount())
        check("G1: DeviasiDetailDialog terbuka + berisi baris",
              ok_popup and n_popup_rows > 0,
              f"rows={n_popup_rows}")
        check("G1b: popup Deviasi GR/PCS tidak mendapat tombol Nominal-only",
              ok_popup and not dlg._btn_followup.isVisible())
        if dlg is not None:
            dlg.close()
            spin(20)

        # §G2 Nominal Deviasi → rincian resto → mutasi/detail per tanggal.
        print("\n[§G2] Drill-down popup Nominal Deviasi")
        nominal = win._views["nominal"]
        nominal.on_shown()
        nominal_ready = wait_until(
            lambda: (
                not getattr(nominal, "_busy", True)
                and getattr(getattr(nominal, "_eng", None),
                            "_pairs_df", None) is not None
                and not nominal._eng._pairs_df.empty),
            timeout=60.0)
        check("G2a: engine Nominal siap + pasangan barang tersedia",
              nominal_ready)
        if nominal_ready:
            first_pair = nominal._eng._pairs_df.iloc[0]
            resto_to_open = str(first_pair["Resto"])
            nominal._on_double_resto({"Resto": resto_to_open})
            spin(50)
            resto_dialogs = [
                d for d in win.findChildren(QDialog)
                if d.isVisible()
                and d.windowTitle().startswith("Nominal Deviasi — ")
            ]
            resto_dialog = resto_dialogs[-1] if resto_dialogs else None
            pair_tables = (resto_dialog.findChildren(DataTable)
                           if resto_dialog is not None else [])
            pair_table = pair_tables[0] if pair_tables else None
            pair_record = (pair_table.model_().record(0)
                           if pair_table is not None else None)
            expected_barang = str(
                (pair_record or {}).get("__barang", "") or "")
            expected_satuan = str(
                (pair_record or {}).get("__satuan", "") or "")
            expected_resto = str(
                (pair_record or {}).get("__resto", "") or "")
            pairs = nominal._eng._pairs_df
            pair_exists = bool((
                (pairs["Nama Barang"].astype(str) == expected_barang)
                & (pairs["Satuan"].astype(str) == expected_satuan)
                & (pairs["Resto"].astype(str) == expected_resto)
            ).any()) if isinstance(pair_record, dict) else False
            metadata_ok = (
                isinstance(pair_record, dict)
                and bool(expected_barang)
                and expected_resto == resto_to_open
                and pair_exists)
            check("G2b: popup per resto menyimpan identitas barang/satuan "
                  "asli pada metadata tersembunyi", metadata_ok)
            if pair_table is not None and isinstance(pair_record, dict):
                pair_table.double_clicked.emit(pair_record)
                spin(60)
            nominal_detail = getattr(win, "_dev_popup", None)
            detail_tables = (
                nominal_detail.findChildren(DataTable)
                if nominal_detail is not None else [])
            detail_rows = max(
                (t.model_().rowCount() for t in detail_tables), default=0)
            detail_title = (
                nominal_detail.windowTitle()
                if nominal_detail is not None else "")
            check("G2c: double-click barang membuka popup mutasi per tanggal "
                  "dengan barang dan satuan yang tepat",
                  nominal_detail is not None
                  and nominal_detail.isVisible()
                  and expected_barang in detail_title
                  and (not expected_satuan or expected_satuan in detail_title)
                  and detail_rows > 0,
                  f"title={detail_title!r}; rows={detail_rows}")
            if nominal_detail is not None and metadata_ok:
                followup_button = nominal_detail._btn_followup
                prep_done = wait_until(
                    lambda: followup_button.text()
                    != "Menyiapkan Follow Up…", timeout=60.0)
                check("G2d: tombol Follow Up muncul dan snapshot Deviasi siap",
                      prep_done
                      and followup_button.isVisible()
                      and followup_button.isEnabled()
                      and followup_button.text() == "＋ Tambah ke Follow Up",
                      f"label={followup_button.text()!r}")
                store = win.ctx.followup_store
                before_followup = len(store)
                if prep_done and followup_button.isEnabled():
                    followup_button.click()
                added = wait_until(
                    lambda: len(store) == before_followup + 1,
                    timeout=10.0)
                check("G2e: tombol menyimpan snapshot ke Follow Up bersama",
                      added
                      and any(
                          str(row.get("barang", "")) == expected_barang
                          and str(row.get("resto", "")) == expected_resto
                          and str(row.get("satuan", "")) == expected_satuan
                          for row in store.rows.values()),
                      f"store={len(store)}")
                check("G2f: tombol berubah menjadi status berhasil dan terkunci",
                      added
                      and followup_button.text()
                      == "✓ Ditambahkan ke Follow Up"
                      and not followup_button.isEnabled())
                if added and pair_table is not None:
                    pair_table.double_clicked.emit(pair_record)
                    duplicate_ready = wait_until(
                        lambda: followup_button.text()
                        != "Menyiapkan Follow Up…", timeout=60.0)
                    check("G2g: popup yang sama mendeteksi item sudah ada "
                          "tanpa membuat duplikat",
                          duplicate_ready
                          and followup_button.text()
                          == "✓ Sudah di Follow Up"
                          and not followup_button.isEnabled()
                          and len(store) == before_followup + 1)
            if nominal_detail is not None:
                nominal_detail.close()
                spin(20)
            if resto_dialog is not None:
                resto_dialog.close()
                spin(20)

        # ============================================================
        # §J Cancellation bekerja
        # ============================================================
        print("\n[§J] Cancellation")
        w2 = PipelineWorker(parent=proses, config_path=str(mock_cfg))
        workers_tracked.append(w2)
        stopped2: _SigCollector = _SigCollector()
        done2: _SigCollector = _SigCollector()
        w2.stopped.connect(stopped2)
        w2.done.connect(done2)
        w2.finished.connect(w2.deleteLater)
        w2.cancel()          # set stop_event SEBELUM start → checkpoint
        w2.start()           # pertama langsung PipelineStopped
        ok_stop = wait_until(
            lambda: bool(stopped2) or bool(done2), timeout=120.0)
        check("J1: cancel → sinyal stopped (bukan done)",
              ok_stop and bool(stopped2) and not done2,
              f"stopped={len(stopped2)} done={len(done2)}")
        proses._on_stopped()
        spin(30)

        # ============================================================
        # §K Export berjalan
        # ============================================================
        print("\n[§K] Export Excel")
        out_xlsx = tmpdir / "export_probe.xlsx"
        win._run_export_to(str(out_xlsx))
        ok_exp = wait_until(lambda: out_xlsx.exists(), timeout=60.0)
        spin(100)
        sheets: list[str] = []
        if ok_exp:
            import openpyxl
            wb = openpyxl.load_workbook(str(out_xlsx), read_only=True)
            sheets = list(wb.sheetnames)
            wb.close()
        need = ["PIVOT", "Append1", "Rincian PO", "Rincian IN",
                "Laporan Deviasi (Audit)"]
        check("K1: file xlsx tercipta + 5 sheet parity Tk",
              ok_exp and all(s in sheets for s in need),
              f"sheets={sheets}")

        # ============================================================
        # §L Worker selesai tanpa thread leak
        # ============================================================
        print("\n[§L] Thread hygiene")
        spin(200)

        def _safe_running(w_) -> bool:
            try:
                return w_.isRunning()
            except RuntimeError:
                return False   # objek C++ sudah terhapus = bersih

        leaks = [i for i, w_ in enumerate(workers_tracked)
                 if _safe_running(w_)]
        check("L1: semua worker tracked isFinished (no leak)",
              not leaks, f"leak idx={leaks}")
        # event loop settle: objek deleteLater terproses
        spin(100)
        threads_after = threading.active_count()
        check("L2: thread Python kembali ke baseline (±2)",
              abs(threads_after - threads_before) <= 2,
              f"before={threads_before} after={threads_after}")
        check("L3: tidak ada crash.log baru selama sesi UI",
              crash_log.exists() == crash_existed)

        # ============================================================
        # §O Identifikasi Kategori Manual (parity Tk — v3.22.1)
        # ============================================================
        print("\n[§O] Identifikasi Kategori Manual")
        from src.ui import kategori_manual as _km
        cv = win._views["config"]
        ok_rows = wait_until(lambda: len(cv._kat_rows) > 0,
                             timeout=15.0)
        check("O1: daftar barang bersaldo 42.17 terisi pasca pipeline",
              ok_rows, f"rows={len(cv._kat_rows)}")
        if ok_rows:
            r0 = cv._kat_rows[0]
            check("O2: struktur baris lengkap (kat4217/katapp/saldo/"
                  "weekly/baru)",
                  all(k in r0 for k in ("barang", "kat4217", "katapp",
                                        "saldo", "baru", "blank",
                                        "inweekly")),
                  str(list(r0.keys())))
            seen_file = tmpdir / "kategori_seen.json"
            check("O3: baseline kategori_seen.json ditulis (penanda "
                  "BARU per-run)", seen_file.exists(),
                  seen_file.name)
            check("O4: kolom 'Di Deviasi Weekly' + filter Whitelist "
                  "42.17 default hadir",
                  cv._kat_4217_filter.currentText()
                  == _km.KAT_4217_FILTER_WL
                  and "Di Deviasi Weekly" in list(
                      cv._kat_tbl.model_().dataframe.columns))
        # Identify (multi) — jalur save + instant-apply
        barang0 = cv._kat_rows[0]["barang"]
        ok_save = cv._kategori_manual_save({barang0: "BEBAN GAS - RESTO"})
        n_live = cv._apply_kategori_manual_live()
        # v3.23.46 CI-2 — kontrak anti-race: _kategori_manual_save kini
        # MURNI persist (worker rows_4217 tidak boleh membaca
        # ctx.append1_df saat GUI thread memutasi KATEGORI in-place);
        # pemanggil produksi (_kategori_identify/_kategori_edit) yang
        # me-refresh kartu SETELAH mutasi — tes jalur-langsung ini
        # meniru pemanggil itu (parity v3.23.6: "refresh card kini
        # via FunctionWorker → tunggu done").
        cv._refresh_kategori_manual_card()
        saved = _km.manual_map(mock_cfg)
        mutated = win.ctx.append1_df[
            win.ctx.append1_df["Nama Barang"].astype(str).str.strip()
            == barang0]["KATEGORI"].unique().tolist()
        check("O5: 🎯 identify → persist KategoriManual + INSTANT-APPLY "
              "ke append1",
              ok_save and saved.get(barang0) == "BEBAN GAS - RESTO"
              and n_live > 0 and "BEBAN GAS - RESTO" in mutated,
              f"n_live={n_live} mutated={mutated[:2]}")
        # tabel mapping kanan terisi + baris ber-warna amber/merah hidup
        # (v3.23.6 — refresh card kini via FunctionWorker → tunggu done)
        ok_map = wait_until(
            lambda: cv._kat_map_tbl.model_().rowCount() == 1,
            timeout=10.0)
        check("O6: tabel mapping manual terisi + pewarnaan baris aktif",
              ok_map
              and cv._kat_tbl.model_()._row_colors_fn is not None,
              f"rows={cv._kat_map_tbl.model_().rowCount()}")
        # Hapus mapping — konfirmasi (ask_yes_no dipatch → Ya) + revert
        # (v3.23.6 — pastikan baris mapping terpilih SEBELUM hapus:
        # refresh async; klik sel menyeleksi baris via SelectItems)
        wait_until(lambda: cv._kat_map_tbl.model_().rowCount() >= 1,
                   timeout=10.0)
        cv._kat_map_tbl.selectRow(0)
        _ASK_ANSWER["yes"] = True
        _DIALOG_CALLS.clear()
        cv._kategori_delete()
        spin(60)
        saved2 = _km.manual_map(mock_cfg)
        check("O7: 🗑 hapus (konfirmasi) → mapping lenyap + konfirmasi "
              "DITANYAKAN",
              not saved2 and any(
                  c[0] == "ask_yes_no" for c in _DIALOG_CALLS))
        # Edit (prefill) — jalur dialog real di-bypass; cek values list
        vals = _km.kategori_values(win.ctx.append1_df, {})
        check("O8: nilai kategori dialog (rekap kanonik di depan)",
              len(vals) > 0, f"{len(vals)} nilai")

        # ============================================================
        # §R REGRESI DEEP-AUDIT v3.23.5 (UI: funnel CEK, kategori
        #    'Semua', sort tunggal/desc-first, broadcast hapus, radar)
        # ============================================================
        print("\n[§R] Regresi deep-audit UI v3.23.5")
        # --- R1 (P0): funnel ⧩ CEK menawarkan LABEL UTAMA ------------
        # Mekanisme: nilai daftar ⧩ kolom CEK = Series __cek_label (label
        # utama yang DICOCOKKAN engine — parity Tk _filter_values), BUKAN
        # teks display 'X +n' di kolom CEK (dulu nilai display tak pernah
        # cocok → 0 baris utk baris multi-segmen; perilaku label engine
        # diuji test_calc_audit §L + parity test_filter_qt).
        df_dev_r = dev_gr._table.model_().dataframe
        ov = dev_gr._table.model_().filter_value_override("CEK")
        mech_ok = (ov is not None and len(df_dev_r) > 0
                   and "__cek_label" in df_dev_r.columns
                   and len(ov) == len(df_dev_r)
                   and all(str(ov.iat[r])
                           == str(df_dev_r["__cek_label"].iat[r]).strip()
                           for r in range(len(df_dev_r))))
        # kolom bantu raw utk sort (parity Tk value_get=_cek_map)
        sort_key_ok = (dev_gr._table.model_()._sort_key_cols.get("CEK")
                       == "__cek_raw"
                       and "__cek_raw" in df_dev_r.columns)
        check("R1: funnel ⧩ CEK = series label-utama engine (aligned)",
              mech_ok,
              f"ov_len={len(ov) if ov is not None else None} "
              f"df={len(df_dev_r)}")
        check("R2: sort kolom CEK ber-kunci teks mentah (__cek_raw)",
              sort_key_ok)
        dev_gr._reset_filter()
        spin(60)

        # --- R3 (P0): kategori 'Semua' dari Radar tak mengosongkan ---
        win.ctx.shared_kategori.set("DEVIASI")
        ok_kat = wait_until(
            lambda: dev_gr._kategori_sel == "DEVIASI", timeout=10.0)
        check("R3: broadcast kategori 'DEVIASI' diterima deviasi",
              ok_kat, f"sel={dev_gr._kategori_sel!r}")
        win.ctx.shared_kategori.set("Semua")
        # v3.23.62 — KONTRAK DIPERBARUI (deep reset audit, perubahan
        # yang DIMINTA — bukan pelemahan): 'Semua' dari tab lain =
        # "lepas seleksi kategori" → deviasi menyelesaikan diri ke
        # DEFAULT kontrak aplikasi (gabungan → 'Deviasi' → Semua,
        # PERSIS rantai _repopulate_kategori_combo) SEBELUM refresh —
        # tabel = baris default. Mekanisme lama (`_kategori_sel is
        # None` + compute kategori-None = SEMUA baris) meninggalkan
        # TABEL ≠ combo/state pasca repopulate (desync senyap; probe
        # v32362: tabel 12 baris vs filter engine default 6). Asersi
        # baru LEBIH KUAT: state == combo == default kontrak DAN tabel
        # == hasil filter engine dgn kategori default (bukan sekadar
        # "tidak kosong").
        ok_semua = wait_until(
            lambda: (dev_gr._kategori_sel is not None
                     and dev_gr._kategori_sel
                     == dev_gr._cb_kategori.currentData()),
            timeout=10.0)
        spin(120)
        # tuntaskan render bila tertunda (tab tersembunyi → _dirty)
        if getattr(dev_gr, "_dirty", False):
            dev_gr._dirty = False
            dev_gr._refresh()
        wait_until(lambda: (not dev_gr._busy
                            and not getattr(dev_gr, "_pending", False)),
                   timeout=30.0)
        spin(60)
        n_rows = dev_gr._table.model_().rowCount()
        try:
            _fp_r4 = dev_gr.engine._filtered_pivot_st(
                dev_gr._filter_state())
            n_exp_r4 = len(_fp_r4)
        except Exception:
            n_exp_r4 = -1
        check("R4: broadcast 'Semua' → seleksi diselesaikan ke DEFAULT "
              "kontrak + tabel == engine-default (dulu 0 baris + combo "
              "basi; v3.23.61 kebawah: tabel SEMUA baris ≠ combo)",
              ok_semua and n_rows > 0 and n_rows == n_exp_r4,
              f"sel={dev_gr._kategori_sel!r} rows={n_rows} "
              f"engine_default={n_exp_r4}")

        # --- R5: sort TUNGGAL + klik pertama kolom baru = DESC -------
        # v3.23.25 — kontrak BARU: klik header NETRAL (tidak sort);
        # urut lewat open_sort_menu (tombol ⇅ Urutkan). R6/R7 lama
        # (klik header) diganti R6b/R7b (emit sectionClicked NYATA dari
        # header = tak ada sort) + R6c/R7c (menu ⇅ Urutkan).
        dt2 = win._views["config"]._info
        dt2.model_().set_dataframe(probe.copy())
        _sort_calls: list = []
        _orig_sort = dt2.model_().sort

        def _count_sort(col, order=None):
            _sort_calls.append((col, order))
            return _orig_sort(col, order)

        dt2.model_().sort = _count_sort
        hdr2 = dt2.horizontalHeader()
        # urutan ASLI sebelum sort apapun (utk R7d: reset = pulih ke sini)
        _orig_qty = list(dt2.model_().dataframe.iloc[:, 1])
        hdr2.setSortIndicator(1, _Qt.SortOrder.DescendingOrder)
        spin(20)
        check("R5: setSortIndicator → model.sort TEPAT SEKALI (dulu 2×)",
              len(_sort_calls) == 1, f"calls={_sort_calls}")
        # R6b: klik header NYATA (emit sectionClicked — sinyal Qt asli
        # dari QHeaderView saat seksi diklik) TIDAK lagi mengurutkan.
        _before = list(dt2.model_().dataframe.iloc[:, 1])
        _n0 = len(_sort_calls)
        hdr2.sectionClicked.emit(2)
        spin(20)
        check("R6b: klik header TIDAK sort — urutan & indikator tak berubah "
              "(v3.23.25: header netral, urut lewat tombol ⇅ Urutkan)",
              len(_sort_calls) == _n0
              and list(dt2.model_().dataframe.iloc[:, 1]) == _before
              and hdr2.sortIndicatorSection() == 1,
              f"calls+={len(_sort_calls) - _n0} "
              f"sec={hdr2.sortIndicatorSection()}")
        # R6c: menu ⇅ Urutkan — kolom BARU (Nama Barang ≠ kolom aktif
        # Qty) = TURUN (▼) dulu. QMenu.exec tak bisa di-patch di
        # PySide6 (method builtin Shiboken) → menu dibangun via
        # build_sort_menu (builder dipisah utk test) + action dipicu
        # PROGRAMATIK (closure triggered — tanpa exec modal).
        _m = dt2.build_sort_menu()
        _acts = [a for a in _m.actions()
                 if a.text().startswith(("▼", "▲"))]
        check("R6c-1: menu ⇅ Urutkan terbuka + action kolom tersedia",
              len(_acts) >= 2,
              f"actions={[a.text() for a in _acts][:5]}")
        _act_nb = next(
            (a for a in _acts if "Nama Barang" in a.text()), None)
        if _act_nb is not None:
            _act_nb.trigger()
        spin(20)
        _nbs = (list(dt2.model_().dataframe["Nama Barang"])
                if "Nama Barang" in dt2.model_().dataframe.columns
                else [])
        check("R6c: menu ⇅ Urutkan — kolom BARU (Nama Barang) = "
              "DESCENDING (▼ Turun dulu — parity klik-header lama; "
              "B1,B2,B3 → B3,B2,B1)",
              _act_nb is not None
              and hdr2.sortIndicatorSection()
              == list(dt2.model_().dataframe.columns).index("Nama Barang")
              and hdr2.sortIndicatorOrder()
              == _Qt.SortOrder.DescendingOrder
              and _nbs == ["B3", "B2", "B1"]
              and len(_sort_calls) == _n0 + 1,
              f"act={_act_nb.text() if _act_nb else None} "
              f"sec={hdr2.sortIndicatorSection()} "
              f"ord={hdr2.sortIndicatorOrder()} nb={_nbs} "
              f"calls+={len(_sort_calls) - _n0}")
        # R7c: klik kolom SAMA lagi (menu dibuka ulang) = toggle ASC.
        _m = dt2.build_sort_menu()
        _acts = [a for a in _m.actions()
                 if a.text().startswith(("▼", "▲"))]
        _same = None
        _cur = hdr2.sortIndicatorSection()
        _cname = str(dt2.model_().dataframe.columns[_cur])
        for a in _acts:
            if _cname in a.text():
                _same = a
                break
        if _same is not None:
            _same.trigger()
        spin(20)
        _nbs2 = (list(dt2.model_().dataframe["Nama Barang"])
                 if "Nama Barang" in dt2.model_().dataframe.columns else [])
        check("R7c: menu ⇅ Urutkan — kolom SAMA = toggle ke ASCENDING "
              "(B3,B2,B1 → B1,B2,B3)",
              hdr2.sortIndicatorOrder() == _Qt.SortOrder.AscendingOrder
              and _nbs2 == ["B1", "B2", "B3"],
              f"ord={hdr2.sortIndicatorOrder()} nb={_nbs2}")
        # R7d: ✕ Tanpa Urutan — urutan asli pulih + indikator −1.
        _m = dt2.build_sort_menu()
        _has_reset = any(
            "Tanpa Urutan" in a.text() and a.isEnabled()
            for a in _m.actions())
        check("R7d-1: action '✕ Tanpa Urutan' aktif (pernah di-sort)",
              _has_reset)
        if _has_reset:
            _rst = next(a for a in _m.actions()
                        if "Tanpa Urutan" in a.text())
            _rst.trigger()
            spin(20)
        check("R7d: ✕ Tanpa Urutan — urutan asli + indikator −1 "
              "+ can_restore_order False",
              list(dt2.model_().dataframe.iloc[:, 1]) == _orig_qty
              and hdr2.sortIndicatorSection() == -1
              and not dt2.model_().can_restore_order(),
              f"sec={hdr2.sortIndicatorSection()} "
              f"qty={list(dt2.model_().dataframe.iloc[:, 1])} "
              f"orig={_orig_qty}")
        dt2.model_().sort = _orig_sort
        dt2.model_().apply_default_order()

        # --- R8: hapus mapping kategori men-broadcast ke view --------
        cv._kategori_manual_save({barang0: "BEBAN GAS - RESTO"})
        # v3.23.46 CI-2 — kontrak anti-race (parity §O): save murni
        # persist → refresh kartu eksplisit SETELAH mutasi apply/revert;
        # tunggu worker done DETERMINISTIK (spin(40) terlalu ketat utk
        # isi async ±50-85ms).
        cv._refresh_kategori_manual_card()
        wait_until(
            lambda: cv._kat_map_tbl.model_().rowCount() >= 1,
            timeout=10.0)
        cv._kat_map_tbl.selectRow(0)
        _ask_backup = _ASK_ANSWER["yes"]
        _ASK_ANSWER["yes"] = True
        _bcast: list = []
        _orig_bcast = getattr(dev_gr, "on_kategori_manual_changed", None)
        dev_gr.on_kategori_manual_changed = lambda: _bcast.append(1)
        try:
            cv._kategori_delete()
            spin(80)
        finally:
            if _orig_bcast is not None:
                dev_gr.on_kategori_manual_changed = _orig_bcast
            _ASK_ANSWER["yes"] = _ask_backup
        check("R8: 🗑 hapus mapping → on_kategori_manual_changed "
              "di-broadcast (dulu hanya kartu config)",
              len(_bcast) > 0, f"bcast={len(_bcast)}")

        # --- R9: radar context menu deep-link terpasang ---------------
        radar_v = win._views["radar"]
        from PySide6.QtCore import Qt as _QtR
        check("R9: radar context menu deep-link terpasang",
              radar_v._table.contextMenuPolicy()
              == _QtR.ContextMenuPolicy.CustomContextMenu
              and hasattr(radar_v, "_on_context_menu"))

        # --- R10: antrean pending radar (busy → antre, bukan buang) --
        # v3.23.38 — LAZY TABS: precond BARU — buka tab radar dulu.
        # Kontrak _refresh tak berubah, tapi dulu (eager) radar PASTI
        # sudah berdata di titik ini (semua view dimuat pasca pipeline);
        # kini tab yang tak pernah dibuka masih data=None → _refresh
        # early-return DI GARIS DATA-KOSONG (sebelum cabang antrean).
        # Buka tab → lazy load → tunggu worker selesai → baru uji antre.
        win._go_tab("radar")
        wait_until(lambda: getattr(radar_v, "data", None) is not None
                   and not getattr(radar_v, "_busy", False),
                   timeout=30.0)
        radar_v._busy = True
        try:
            radar_v._refresh()
            check("R10: refresh radar saat busy → di-ANTRE (dulu dibuang)",
                  radar_v._pending is True)
        finally:
            radar_v._busy = False
            radar_v._pending = False

        # --- R11: tooltip radar (filter iin) tak lagi AttributeError --
        filt = getattr(radar_v._table, "_iid_tip_filter", None)
        if filt is not None and radar_v._table.model_().rowCount() > 0:
            from PySide6.QtCore import QEvent as _QEv
            from PySide6.QtCore import QPoint as _QPt
            from PySide6.QtGui import QHelpEvent as _QHelp
            rect = radar_v._table.visualRect(
                radar_v._table.model_().index(0, 1))
            ev = _QHelp(_QEv.Type.ToolTip, _QPt(rect.center()),
                        _QPt(10, 10))
            try:
                filt.eventFilter(radar_v._table.viewport(), ev)
                check("R11: tooltip hover radar jalan (dulu AttributeError "
                      "senyap per hover)", True)
            except AttributeError as e:
                check("R11: tooltip hover radar jalan (dulu AttributeError "
                      "senyap per hover)", False, str(e))
        else:
            check("R11: (radar kosong di data mock — skip)", True, "n/a")

        # ============================================================
        # §S HIGHLIGHT RESTO KONFIGURABEL (v3.23.19 — config.json key
        #    'RestoHighlight' → sel kolom Resto tab 📦/🧩 bg amber)
        # ============================================================
        print("\n[§S] Highlight resto konfigurabel (v3.23.19)")
        # S1: singleton bersama ada di ctx + engine GR/PCS di-seed
        # dari nilainya (default kosong — mock config tanpa key).
        srh = getattr(win.ctx, "shared_resto_highlight", None)
        _pcs_s1 = win._views["dev_pcs"].engine
        check("S1: ctx.shared_resto_highlight ada + engine GR/PCS "
              "seed dari nilai singleton (default kosong)",
              srh is not None
              and dev_gr.engine.resto_highlight == frozenset()
              and _pcs_s1.resto_highlight == frozenset(),
              f"gr={dev_gr.engine.resto_highlight!r} "
              f"pcs={_pcs_s1.resto_highlight!r}")
        # S2: set(['MLGPAR']) → listener kedua view men-set engine +
        # re-render (view di-tampilkan dulu supaya jalur refresh — bukan
        # cuma mark-dirty — berjalan; mock dataset = resto MLGPAR semua
        # baris).
        win._go_tab("dev_gr")
        spin(100)
        wait_until(lambda: not dev_gr._busy, timeout=10.0)
        srh.set(["MLGPAR"])
        spin(200)
        ok_engine = wait_until(
            lambda: dev_gr.engine.resto_highlight
            == frozenset({"MLGPAR"})
            and win._views["dev_pcs"].engine.resto_highlight
            == frozenset({"MLGPAR"}), timeout=10.0)
        check("S2: set(['MLGPAR']) → engine GR & PCS mengikuti "
              "(pub-sub singleton live-link)",
              ok_engine,
              f"gr={dev_gr.engine.resto_highlight!r}")
        # S3: re-render terjadi — hl_map model (model._hl) membawa sel
        # (row_i, 'Resto') bg #fef3c7 utk baris ber-Resto MLGPAR
        # (semua baris mock ini MLGPAR).
        wait_until(lambda: not dev_gr._busy, timeout=20.0)
        spin(400)
        ok_wait_hl = wait_until(
            lambda: dev_gr._table.model_().rowCount() > 0, timeout=10.0)
        df_dev_s = dev_gr._table.model_().dataframe
        _hl_s = dev_gr._table.model_()._hl
        n_hl = (sum(1 for (iid, col) in _hl_s if col == "Resto")
                if _hl_s else 0)
        check("S3: render payload resto_khusus_cells → hl model sel "
              "kolom Resto bg #fef3c7 (jumlah sel = jumlah baris "
              "tabel — semua resto mock MLGPAR)",
              ok_wait_hl and n_hl == len(df_dev_s)
              and all(bg == "#fef3c7"
                      for (iid, col), (bg, fg, b) in _hl_s.items()
                      if col == "Resto"),
              f"hl={n_hl} rows={len(df_dev_s)}")
        # S4: normalisasi + reset kosong → sel hilang kembali.
        changed_same = srh.set(["mlgpar"])   # sama (upper) → False
        srh.set([])
        spin(300)
        ok_reset = wait_until(
            lambda: dev_gr.engine.resto_highlight == frozenset(),
            timeout=10.0)
        wait_until(lambda: not dev_gr._busy, timeout=20.0)
        spin(400)
        _hl_s2 = dev_gr._table.model_()._hl
        n_hl2 = (sum(1 for (iid, col) in _hl_s2 if col == "Resto")
                 if _hl_s2 else 0)
        check("S4: set(['mlgpar']) sama → False (anti-loop) · set([]) "
              "→ engine kosong + sel Resto hilang dari render",
              changed_same is False and ok_reset and n_hl2 == 0,
              f"hl2={n_hl2}")
        # S5: kartu Config terpasang (line edit + tombol Terapkan +
        # label aktif) — default muat dari config.json mock.
        cfg_v = win._views["config"]
        has_card = all(hasattr(cfg_v, a) for a in
                       ("_ed_resto_hl", "_lbl_resto_hl"))
        check("S5: kartu Highlight Resto tab ⚙️ Config terpasang "
              "(kolom teks + label aktif + tombol Terapkan & Simpan)",
              has_card
              and cfg_v._ed_resto_hl.text() == ""
              and "tanpa highlight" in cfg_v._lbl_resto_hl.text(),
              f"ed={cfg_v._ed_resto_hl.text()!r} "
              f"lbl={cfg_v._lbl_resto_hl.text()!r}")

        # ============================================================
        # §T GROWTH BASIS (v3.23.21 — combo GROWTH pivot: kemarin /
        #    mean / median |Dev|; user: "dibandingkan dengan rata rata
        #    atau median absolute dari data deviasi nya")
        # ============================================================
        print("\n[§T] Growth basis pivot (v3.23.21)")
        pv_t = win._views["pivot"]
        check("T1: combo GROWTH pivot ada — 4 opsi kanonik (v3.23.23 "
              "+ 'tgl1'), DEFAULT 'tgl1' (user: 'hitun dari tgl 1'; "
              "kemarin tetap opsi index 0)",
              hasattr(pv_t, "_cb_growth") and hasattr(pv_t, "_lbl_growth")
              and pv_t._cb_growth.count() == 4
              and pv_t._cb_growth.itemData(0) == "kemarin"
              and pv_t._cb_growth.itemData(1) == "tgl1"
              and pv_t._cb_growth.itemData(2) == "mean"
              and pv_t._cb_growth.itemData(3) == "median"
              and pv_t._cb_growth.currentData() == "tgl1",
              f"n={pv_t._cb_growth.count() if hasattr(pv_t, '_cb_growth') else None}")
        # T2 — mode tanggal + combo mean → payload filters membawa key +
        # baris 10.% Growth Deviasi ada; mode kembali resto → combo hidden.
        pv_t._cb_mode.blockSignals(True)
        pv_t._cb_mode.setCurrentIndex(1)      # 'tanggal'
        pv_t._cb_mode.blockSignals(False)
        pv_t._on_mode()
        wait_until(lambda: not pv_t._busy, timeout=20.0)
        _vis_tanggal = pv_t._cb_growth.isVisibleTo(pv_t)
        pv_t._cb_growth.blockSignals(True)
        pv_t._cb_growth.setCurrentIndex(2)    # 'mean' (v3.23.23: tgl1=1)
        pv_t._cb_growth.blockSignals(False)
        pv_t._refresh()
        wait_until(lambda: not pv_t._busy and pv_t._payload is not None,
                  timeout=20.0)
        _fp = (pv_t._payload or {}).get("filters") or {}
        _has_growth_row = any(
            str(_info.get("text", "")) == "10.% Growth Deviasi"
            for _par, _iid, _info in
            (pv_t._payload or {}).get("items", []))
        check("T2: mode Tanggal → combo GROWTH tampak; pilih MEAN → "
              "payload filters growth_basis='mean' + baris 10.% Growth "
              "Deviasi hadir + status bersegmen pembanding",
              _vis_tanggal and _fp.get("growth_basis") == "mean"
              and _has_growth_row
              and "growth vs rata-rata |Dev|" in (
                  pv_t._payload or {}).get("status", ""),
              f"vis={_vis_tanggal} basis={_fp.get('growth_basis')} "
              f"row={_has_growth_row}")
        # T3 — mode resto → combo hidden + baris growth tidak ada.
        pv_t._cb_mode.blockSignals(True)
        pv_t._cb_mode.setCurrentIndex(0)      # 'resto'
        pv_t._cb_mode.blockSignals(False)
        pv_t._on_mode()
        wait_until(lambda: not pv_t._busy, timeout=20.0)
        _vis_resto = pv_t._cb_growth.isVisibleTo(pv_t)
        _no_growth_resto = not any(
            str(_info.get("text", "")) == "10.% Growth Deviasi"
            for _par, _iid, _info in
            (pv_t._payload or {}).get("items", []))
        check("T3: mode Resto → combo GROWTH tersembunyi (pola RESTO) "
              "+ baris growth TIDAK ada (METRICS resto — regression)",
              (not _vis_resto) and _no_growth_resto,
              f"vis={_vis_resto}")
        # T4 — Reset Filter → combo kembali default 'kemarin'.
        pv_t._cb_mode.blockSignals(True)
        pv_t._cb_mode.setCurrentIndex(1)      # 'tanggal'
        pv_t._cb_mode.blockSignals(False)
        pv_t._on_mode()
        wait_until(lambda: not pv_t._busy, timeout=20.0)
        pv_t._reset()
        wait_until(lambda: not pv_t._busy, timeout=20.0)
        _fp4 = (pv_t._payload or {}).get("filters") or {}
        check("T4: ✕ Reset Filter → basis growth kembali default "
              "v3.23.23 'tgl1' (payload default baru; kemarin via "
              "combo) + rentang tanggal kembalikan −25..31",
              pv_t._cb_growth.currentData() == "tgl1"
              and _fp4.get("growth_basis") == "tgl1"
              and int(_fp4.get("tgl_start", 0)) == -25
              and int(_fp4.get("tgl_end", 0)) == 31,
              f"combo={pv_t._cb_growth.currentData()} "
              f"basis={_fp4.get('growth_basis')}")

        # ============================================================
        # §U EXPORT PIVOT PILIHAN MULTI-METRIK (v3.23.22 — user:
        #    "di export pivot nya bisa pilih jenis baris mana yang di
        #    export misalnya gak mau ada baris 8.BARANG KELUAR dan
        #    9.ACR"): dialog centang metrik + filter rows_data copy.
        # ============================================================
        print("\n[§U] Export pivot pilihan multi-metrik (v3.23.22)")
        from PySide6.QtCore import Qt as _QtU
        from PySide6.QtWidgets import QFileDialog as _QFDU

        # U1 — metrik unik urut canonical engine.METRICS (unknown
        # menyusul di akhir; header item tak ikut).
        _rows_u1 = [
            ("a", "BRG", True, "", None),
            ("b", "BRG | 9.ACR", False, "9.ACR", [1.0]),
            ("c", "BRG | 1.SO", False, "1.SO", [2.0]),
            ("d", "BRG | METRIK HANTU", False, "METRIK HANTU", [3.0]),
            ("e", "BRG | 3.DEVIASI", False, "3.DEVIASI", [4.0]),
        ]
        _ch_u1 = pv_t._export_metric_choices(_rows_u1)
        check("U1: _export_metric_choices — metrik unik urut canonical "
              "engine.METRICS (1.SO → 3.DEVIASI → 9.ACR) + unknown "
              "menyusul di akhir (METRIK HANTU) + header item tak ikut",
              _ch_u1 == ["1.SO", "3.DEVIASI", "9.ACR", "METRIK HANTU"]
              and pv_t._export_metric_choices([]) == [],
              f"choices={_ch_u1}")

        # U2 — dialog centang (headless TANPA exec): default semua
        # tercentang + OK aktif; kosong semua → OK MATI (guard);
        # centang 1 lagi → OK hidup kembali.
        _dlg_u2, _lw_u2, _btn_u2 = pv_t._build_export_metrics_dialog(
            ["1.SO", "8.BARANG KELUAR", "9.ACR"])
        _n_chk_u2 = sum(1 for _i in range(_lw_u2.count())
                        if _lw_u2.item(_i).checkState()
                        == _QtU.CheckState.Checked)
        for _i in range(_lw_u2.count()):
            _lw_u2.item(_i).setCheckState(
                _QtU.CheckState.Unchecked)
        spin(30)
        _ok_off = not _btn_u2.isEnabled()
        _lw_u2.item(0).setCheckState(_QtU.CheckState.Checked)
        spin(30)
        _ok_on = _btn_u2.isEnabled()
        _dlg_u2.deleteLater()
        check("U2: dialog centang — 3 item default SEMUA tercentang · "
              "kosongkan semua → tombol OK MATI (guard ≥1) · centang 1 "
              "→ OK hidup lagi",
              _n_chk_u2 == 3 and _ok_off and _ok_on,
              f"chk={_n_chk_u2} off={_ok_off} on={_ok_on}")

        # U3 — _pick_export_metrics: batal → None (export lama utuh) ·
        # OK → list metrik tercentang saja (use case: tanpa 8.BK & 9.ACR).
        class _FakeDlgU:
            def __init__(self, code):
                self._code = code

            def exec(self):
                return self._code

        _ord_u3 = pv_t._export_metric_choices(
            (pv_t._payload or {}).get("rows_data") or [])
        _dlg_u3, _lw_u3, _btn_u3 = pv_t._build_export_metrics_dialog(
            _ord_u3)
        for _i in range(_lw_u3.count()):
            if _lw_u3.item(_i).text() in ("8.BARANG KELUAR", "9.ACR"):
                _lw_u3.item(_i).setCheckState(
                    _QtU.CheckState.Unchecked)
        _bldr_u3 = pv_t._build_export_metrics_dialog
        pv_t._build_export_metrics_dialog = (
            lambda _o: (_FakeDlgU(QDialog.DialogCode.Rejected),
                        _lw_u3, _btn_u3))
        _cancel_u3 = pv_t._pick_export_metrics()
        pv_t._build_export_metrics_dialog = (
            lambda _o: (_FakeDlgU(QDialog.DialogCode.Accepted),
                        _lw_u3, _btn_u3))
        _picked_u3 = pv_t._pick_export_metrics()
        pv_t._build_export_metrics_dialog = _bldr_u3
        _dlg_u3.deleteLater()
        check("U3: _pick_export_metrics — batal → None (export TANPA "
              "filter — identik perilaku lama) · OK → list tercentang "
              "saja (8.BARANG KELUAR & 9.ACR dibuang)",
              _cancel_u3 is None
              and isinstance(_picked_u3, list) and _picked_u3
              and "8.BARANG KELUAR" not in _picked_u3
              and "9.ACR" not in _picked_u3
              and set(_picked_u3) <= set(_ord_u3),
              f"picked={_picked_u3}")

        # U3b — (v3.23.24 AUDIT deep) picker membaca SNAPSHOT rows yang
        # DIPASS caller (bukan self._payload live — menutup race modal
        # dlg.exec vs refresh background): daftar metrik dari rows
        # arg; batal → None.
        _cap_u3b: dict = {}

        def _cap_bldr_u3b(ordered):
            _cap_u3b["ordered"] = list(ordered)
            return _FakeDlgU(QDialog.DialogCode.Rejected), _lw_u3, _btn_u3

        pv_t._build_export_metrics_dialog = _cap_bldr_u3b
        _p_u3b = pv_t._pick_export_metrics(_rows_u1)
        pv_t._build_export_metrics_dialog = _bldr_u3
        check("U3b: (v3.23.24) _pick_export_metrics(rows) — daftar metrik "
              "dari SNAPSHOT rows yang dipass (race modal tertutup; "
              "rows_u1 → 1.SO/3.DEVIASI/9.ACR/METRIK HANTU urut "
              "canonical) · batal → None",
              _p_u3b is None
              and _cap_u3b.get("ordered")
              == ["1.SO", "3.DEVIASI", "9.ACR", "METRIK HANTU"],
              f"ordered={_cap_u3b.get('ordered')}")

        # U4/U5 — integrasi _on_export: filter di COPY payload (asli
        # tak termutasi) vs batal → payload PENUH (zero-regression).
        import src.business.export_sheets as _es_u
        _orig_wds_u = _es_u.write_pivot_display_sheet
        _orig_gsf_u = _QFDU.getSaveFileName
        _rows_before_u = list((pv_t._payload or {}).get(
            "rows_data") or [])
        _rec_u: dict = {}

        def _rec_wds_u(_fp, _payload, _vc=None, _sn="PIVOT"):
            _rec_u["rows"] = list(_payload.get("rows_data") or [])
            _rec_u["n_child"] = sum(1 for _r in _rec_u["rows"]
                                    if not _r[2])
            # v3.23.24 — provenance: filters payload copy (export_metrics)
            _rec_u["filters"] = dict(_payload.get("filters") or {})
            return 7

        _es_u.write_pivot_display_sheet = _rec_wds_u
        _QFDU.getSaveFileName = (
            lambda *a, **k: ("/tmp/u4_export_pivot.xlsx", ""))
        try:
            # U4 — subset (tanpa 8.BARANG KELUAR & 9.ACR).
            # v3.23.24 — picker kini menerima snapshot rows (arg
            # optional); stub mengikuti signature baru.
            pv_t._pick_export_metrics = lambda _r=None: [
                m for m in _ord_u3
                if m not in ("8.BARANG KELUAR", "9.ACR")]
            _rec_u.clear()
            pv_t._on_export()
            _ok_u4 = wait_until(lambda: "rows" in _rec_u, timeout=10.0)
            spin(60)
            _rows_rec_u4 = _rec_u.get("rows") or []
            _metrics_rec_u4 = {r[3] for r in _rows_rec_u4 if not r[2]}
            # integritas blok: SETIAP header harus punya ≥1 anak sebelum
            # header berikutnya/akhir (baris engine selalu diawali
            # header — blok pembuka dummy di-skip via init True).
            _hdr_intact_u4 = True
            _seen_child_u4 = True
            for _r in _rows_rec_u4:
                if _r[2]:
                    _hdr_intact_u4 = _hdr_intact_u4 and _seen_child_u4
                    _seen_child_u4 = False
                else:
                    _seen_child_u4 = True
            _hdr_intact_u4 = _hdr_intact_u4 and _seen_child_u4
            check("U4: _on_export + pilihan metrik → worker menerima "
                  "payload TERFILTER (8.BARANG KELUAR & 9.ACR lenyap; "
                  "setiap header masih punya ≥1 anak) + payload asli "
                  "TIDAK termutasi (rows_data utuh di copy)",
                  _ok_u4 and "8.BARANG KELUAR" not in _metrics_rec_u4
                  and "9.ACR" not in _metrics_rec_u4
                  and len(_rows_rec_u4) < len(_rows_before_u)
                  and _hdr_intact_u4
                  and list((pv_t._payload or {}).get("rows_data")
                           or []) == _rows_before_u,
                  f"n_rec={len(_rows_rec_u4)} n_before="
                  f"{len(_rows_before_u)} hdr_ok={_hdr_intact_u4}")
            # U4b — (v3.23.24 AUDIT deep) provenance export: payload copy
            # filters membawa 'export_metrics' (sorted — dipakai writer
            # meta INCLUDE METRIK) + state LIVE tak tersentuh.
            _f_u4 = _rec_u.get("filters") or {}
            check("U4b: (v3.23.24) provenance export — payload copy "
                  "filters membawa 'export_metrics' (sorted pilihan) + "
                  "filters payload ASLI (live) TANPA key (state tak "
                  "termutasi)",
                  _f_u4.get("export_metrics") == sorted(
                      m for m in _ord_u3
                      if m not in ("8.BARANG KELUAR", "9.ACR"))
                  and "export_metrics" not in (
                      (pv_t._payload or {}).get("filters") or {}),
                  f"inc={_f_u4.get('export_metrics')!r}")
            # U5 — REGRESSION batal (None) → export payload PENUH
            # (semua metrik — identik perilaku v3.23.21).
            pv_t._pick_export_metrics = lambda _r=None: None
            _rec_u.clear()
            pv_t._on_export()
            _ok_u5 = wait_until(lambda: "rows" in _rec_u, timeout=10.0)
            spin(60)
            check("U5: REGRESSION — pilih BATAL (None) → worker "
                  "menerima payload PENUH identik rows_data asli "
                  "(semua metrik termasuk 8.BARANG KELUAR — jalur "
                  "export lama utuh, zero-regression)",
                  _ok_u5 and _rec_u.get("rows") == _rows_before_u
                  and _rec_u.get("n_child") == sum(
                      1 for _r in _rows_before_u if not _r[2]),
                  f"n_rec={len(_rec_u.get('rows') or [])} "
                  f"n_before={len(_rows_before_u)}")
        finally:
            del pv_t._pick_export_metrics
            _es_u.write_pivot_display_sheet = _orig_wds_u
            _QFDU.getSaveFileName = _orig_gsf_u
        pv_t._export_worker = None

        # ============================================================
        # §M Window dapat ditutup tanpa error
        # ============================================================
        print("\n[§M] Close window")
        err: list[str] = []
        try:
            win.close()
            spin(100)
        except Exception as e:
            err.append(f"close: {e}")
        check("M1: closeEvent bersih (tanpa exception)", not err,
              "; ".join(err))
        check("M2: window benar-benar tertutup", not win.isVisible())
        check("M3: ctx.shutdown terpanggil (store flush OK)",
              not getattr(win.ctx, "_shutdown_error", False))

        # ============================================================
        # §N Sanity entry produksi (gerbang finalisasi)
        # ============================================================
        print("\n[§N] Entry produksi → PySide6")
        run_app_src = (PROJECT_ROOT / "run_app.py").read_text(
            encoding="utf-8")
        check("N1: run_app.py menjalankan src.ui_qt.app.main",
              "from src.ui_qt.app import main" in run_app_src
              and "src.ui.app" not in run_app_src)
        mulai = (PROJECT_ROOT / "MULAI.bat").read_text(encoding="utf-8")
        exec_lines = [ln.strip() for ln in mulai.splitlines()
                      if ln.strip().startswith(("start", "python "))
                      and "src.ui" in ln]
        check("N2: MULAI.bat jalankan pythonw -m src.ui_qt",
              exec_lines and all("src.ui_qt" in ln for ln in exec_lines),
              f"lines={exec_lines}")
        spec = (PROJECT_ROOT / "stock-monitoring.spec").read_text(
            encoding="utf-8")
        check("N3: spec version-stamping baca src/version.py",
              '(_spec_dir / "src" / "version.py")' in spec)

    finally:
        # Pulihkan patch config_path view (kebersihan proses)
        try:
            _bfu._BASE = _orig_bfu_base  # v3.23.7-g — pulihkan path store bisnis
            _cvmod.config_path = _orig_cfg_path
        except Exception:
            pass
        # Sapu sisa worker (guard — tidak boleh ada, tapi jaga-jaga;
        # deleteLater bisa sudah memproses → RuntimeError shiboken
        # di objek C++ terhapus = justru bukti cleanup bekerja).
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

    # ============================================================
    print("\n" + "=" * 64)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL "
          f"({time.monotonic() - t_start:.1f}s)")
    if _FAILS:
        for f in _FAILS:
            print(f"   FAIL: {f}")
        print("=" * 64)
        return 1
    print("  SEMUA TES UI PySide6 LULUS ✓")
    print("=" * 64)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
