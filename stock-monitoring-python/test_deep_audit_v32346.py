"""test_deep_audit_v32346.py — REGRESSION SUITE v3.23.46
(DEEP AUDIT FIX).

v3.23.46 — DEEP AUDIT FIX (regression gate). 22 perbaikan audit atas
v3.23.45 (commit 95566d2) dikunci permanen di 11 seksi:

§A  A-4/A-7 — salin BARIS TAMPILAN (display): tabel ber-separator grup
    menyalin SEMUA baris data (tanpa baris kosong / ekor terpotong);
    sinyal ``copied`` melaporkan jumlah NYATA (cap 20000 jujur).
§B  P2 — roles ✓ EKSPLISIT (set_check_state/setData CheckState +
    Background) + popup Find TIDAK lompat balik saat toggle ✓ di baris
    lain; emit tanpa-roles & role-konten tetap memicu rescan.
§C  scan chunked DIBATALKAN saat model reset (indeks pra-reset tak
    pernah di-commit); rescan terjadwal DIHENTIKAN saat pengguna
    mengetik query baru.
§D  C-F1 — re-attach popup Find mempertahankan window TYPE
    Tool|Frameless (bukan child polos yang terpotong).
§E  C-F2/F3 — closeEvent MainWindow menutup dialog layar penuh SEMUA
    tab + popup Find (tak ada jendela yatim / proses zombie).
§F  A-4/C-F4/B-F6 — dialog layar penuh tak bocor (deleteLater) +
    sinyal ``finished`` host + paritas _fullscreen_dlg SEMUA jalur
    tutup (Escape/✕/⤢ Kembali/toggle).
§G  A-5/A-6/B-F5 — menu klik-kanan/◱ Kolom/⇅ Urut, filter tooltip iid,
    popup CEK ▾: tak ada widget bocor (deleteLater / WA_DeleteOnClose).
§H  B-F1 — Terapkan & Simpan resto meng-snapshot HANYA field resto:
    edit field LAIN tetap terdeteksi dirty (tanpa false-dirty).
§I  B-F2 — urutan aksi kategori: save → apply/revert → refresh kartu
    (kartu tak lagi membaca df yang sedang dimutasi in-place).
§J  B-F3/B-F4/C-F7 — seleksi combo pivot DIPULIHKAN saat repopulate;
    worker compute in-flight DIBATALKAN saat kategori manual berubah;
    pesan ramah "dibuka di Excel" utk gagal export Windows
    "[WinError 5] Access is denied" (non-lock tetap generik).
§K  C-F6/C-F8 — "✓ Berubah" tidak menandai baris folder HILANG;
    _LogTap thread-safe (baris antar-thread tak tercampur/rusak).
§L  FIX-5 — cap hasil _MAX_PER_TABLE kini LINTAS-TICK: baseline match
    dicatat sekali per tabel per scan (dulu dihitung ulang TIAP tick
    → per-tick <= _SCAN_BUDGET_ROWS = 2000 < 5000 → cap tak pernah
    aktif: tabel 60.000 all-match 1 kolom menghasilkan 60000 match
    tanpa checkpoint). Probe → cap 5000 + checkpoint "muat-lanjut";
    multi-tabel tetap PER-TABEL; kontrol negatif < batas tak tersentuh.

Isolasi: offscreen + DataTable unit + ConfigViewQt dgn config tmp
terisolasi (pola test_ux_deep_v32345 §D) + MainWindow mock pipeline
(pola test_sort_find_v32325 — satu sumber generator test_mock).
"""
from __future__ import annotations

import contextlib
import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import ClassVar

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

# glvnd vendor utk sistem minimal (parity test_ui_qt bootstrap) —
# best-effort: kegagalan bootstrap tak boleh menjatuhkan suite.
with contextlib.suppress(Exception):
    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()

import pandas as pd
from PySide6.QtCore import (
    QCoreApplication,
    QEvent,
    QObject,
    QPoint,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialog,
    QMainWindow,
    QMenu,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from src.ui_qt.views.deviasi_view import (
    CekFilterButton,
    CekFilterMenu,
)
from src.ui_qt.widgets import (
    DataTable,
    TableFindPopup,
    TableFullscreenHost,
    install_iid_tooltip,
    open_table_find,
)

_PASS = 0
_FAIL = 0
_FAILS: list[str] = []
_SKIP = 0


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


def skip(desc: str, why: str = "") -> None:
    global _SKIP
    print(f"  [SKIP] {desc}" + (f"  ({why})" if why else ""))
    _SKIP += 1


def make_pump(app):
    def pump(n: int = 14, ms: float = 20.0) -> None:
        for _ in range(n):
            app.processEvents()
            time.sleep(ms / 1000.0)
    return pump


def wait_scan(popup, app, timeout: float = 60.0) -> bool:
    """Pump sampai scan chunked selesai (debounce + chunk timer mati)."""
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < timeout:
        app.processEvents()
        if not (popup._debounce.isActive() or popup._chunk.isActive()):
            return True
        time.sleep(0.005)
    return False


def click_cell(table: DataTable, row: int, col: int = 0,
               pump=None, n: int = 4) -> None:
    """Klik mouse NYATA pada sel (jalur user — mousePressEvent →
    _active_touched → currentChanged), scroll dulu bila perlu."""
    idx = table.model_().index(row, col)
    table.scrollTo(
        idx, QAbstractItemView.ScrollHint.PositionAtCenter)
    if pump:
        pump(n)
    rect = table.visualRect(idx)
    QTest.mouseClick(table.viewport(), Qt.MouseButton.LeftButton,
                     pos=rect.center())
    if pump:
        pump(n)


def probe_visible(w) -> bool:
    """Aman: visible bila wrapper hidup, False bila C++ sudah mati."""
    try:
        return bool(w.isVisible())
    except RuntimeError:
        return False


def probe_dead(w) -> bool:
    """True bila wrapper C++ sudah terhapus (akses apa pun →
    RuntimeError)."""
    try:
        w.objectName()
        return False
    except RuntimeError:
        return True


def flush_deferred_delete(app, pump) -> None:
    """Pastikan deleteLater benar-benar dieksekusi — harness tanpa
    app.exec() harus mem-flush DeferredDelete eksplisit (di produksi
    event loop memprosesnya saat kontrol kembali)."""
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    pump(6)


def wait_workers_idle(win, pump, timeout: float = 12.0) -> bool:
    """Tunggu SEMUA worker background (per-view + app) selesai —
    RuntimeError shiboken = "sudah selesai" (pola closeEvent)."""
    def _alive(w) -> bool:
        try:
            return bool(w.isRunning())
        except RuntimeError:
            return False

    t0 = time.perf_counter()
    while time.perf_counter() - t0 < timeout:
        busy: list[str] = []
        for key, view in win._views.items():
            for attr in ("_worker", "_export_worker", "_kat_worker"):
                w = getattr(view, attr, None)
                if w is not None and _alive(w):
                    busy.append(f"{key}.{attr}")
        w = getattr(win, "_export_worker", None)
        if w is not None and _alive(w):
            busy.append("app._export_worker")
        if not busy:
            return True
        pump(10, 5)
    return False


# ================================================================
# §A — A-4/A-7: salin baris TAMPILAN (display) + cap 20000 jujur
# ================================================================
def section_a(app, pump) -> None:
    print("\n[§A] A-4/A-7 — Salin baris TAMPILAN: separator grup utuh, "
          "cap 20000 dilaporkan jujur")
    df = pd.DataFrame({
        "Nama": ["A", "A", "B", "B", "B", "C"],
        "Barang": ["n1", "n2", "n3", "n4", "n5", "n6"],
        "Qty": ["1", "2", "3", "4", "5", "6"],
    })
    host = QMainWindow()
    table = DataTable()
    m = table.model_()
    m.set_group_separators("Nama")
    table.set_dataframe(df)
    table.set_dataframe(df)      # rebuild ulang — mapping separator ikut
    host.setCentralWidget(table)
    host.resize(1100, 500)
    host.show()
    pump(10)

    check("A1: rebuild set_dataframe — rowCount 8 (6 data + 2 separator "
          "grup A|B, B|C)", m.rowCount() == 8,
          f"rowCount={m.rowCount()}")

    cap: list[tuple] = []
    table.copied.connect(lambda n, c: cap.append((n, c)))
    QApplication.clipboard().setText("")
    table._copy_rows_tsv(None)
    clip = QApplication.clipboard().text()
    lines = clip.split("\n")
    no_blank = all(ln.strip() for ln in lines)
    check("A2: 'Salin Semua Baris Tampil' → 7 baris (header + 6 data), "
          "TANPA baris kosong separator",
          len(lines) == 7 and no_blank,
          f"lines={len(lines)} kosong={not no_blank}")
    barang = [ln.split("\t")[1] for ln in lines[1:]]
    check("A2b: kolom Barang urut n1..n6 — ekor TIDAK terpotong, isi "
          "TIDAK bergeser (bug lama: len(df) dipakai sbg rentang display)",
          barang == ["n1", "n2", "n3", "n4", "n5", "n6"],
          f"{barang}")
    check("A3: sinyal copied == (6 baris, 3 kolom)",
          cap == [(6, 3)], f"{cap}")

    # A4 — cap 20000 dilaporkan JUJUR (dulu: emit len(rows) penuh)
    big = pd.DataFrame({
        "Nama": ["G"] * 20005,
        "Barang": [f"b{i}" for i in range(20005)],
        "Qty": ["0"] * 20005,
    })
    m.set_group_separators(None)
    table.set_dataframe(big)
    pump(6)
    check("A4a: tabel 20005 baris tanpa separator — rowCount utuh",
          m.rowCount() == 20005, f"rowCount={m.rowCount()}")
    cap.clear()
    table._copy_rows_tsv(None)
    check("A4b: salin SEMUA → baris TERSALIN 20000 & copied jujur "
          "(20000, 3) — bukan (20005, 3)",
          cap == [(20000, 3)], f"{cap}")
    cap.clear()
    QApplication.clipboard().setText("")
    table.selectAll()
    table._copy_selection_to_clipboard()
    check("A4c: selectAll + salin seleksi → cap 20000 jujur "
          "(parity _copy_rows_tsv)", cap == [(20000, 3)], f"{cap}")

    table.clearSelection()
    host.close()
    pump(4)


# ================================================================
# §B — roles ✓ eksplisit + popup Find tak lompat balik saat toggle ✓
# ================================================================
def section_b(app, pump) -> None:
    print("\n[§B] P2 — dataChanged ✓ roles eksplisit; popup Find tak "
          "lompat balik saat toggle ✓ (CheckStateRole visual-utk-cari)")
    rows = []
    for i in range(20):
        barang = f"b1x{i}" if i % 5 == 0 else f"b{i}"
        rows.append({"✓": False, "Barang": barang, "G": "g"})
    df = pd.DataFrame(rows)
    host = QMainWindow()
    table = DataTable()
    m = table.model_()
    m.set_check_column("✓")
    table.set_dataframe(df)
    host.setCentralWidget(table)
    host.resize(1100, 600)
    host.show()
    pump(10)

    captured: list[set] = []

    def _on_changed(*a):
        captured.append({int(r) for r in (a[2] or [])})

    m.dataChanged.connect(_on_changed)
    want = {int(Qt.ItemDataRole.CheckStateRole),
            int(Qt.ItemDataRole.BackgroundRole)}
    m.set_check_state(2, True)
    check("B1: set_check_state ✓ → dataChanged roles == "
          "{CheckState, Background} (bukan 'semua role')",
          bool(captured) and captured[-1] == want,
          f"roles={captured[-1] if captured else None}")
    captured.clear()
    ok_set = m.setData(m.index(3, 0), Qt.CheckState.Checked,
                       Qt.ItemDataRole.CheckStateRole)
    check("B2: setData jalur user (toggle kolom ✓) → roles SAMA "
          "(parity set_check_state)",
          ok_set and bool(captured) and captured[-1] == want,
          f"ok={ok_set} roles={captured[-1] if captured else None}")

    # B3..B6 — THE BUG: toggle ✓ di baris lain saat pencarian aktif
    popup = open_table_find(table)
    check("B3: popup Find terbuka utk tabel (non-modal)",
          popup is not None and not popup.isModal())
    popup._edit.setText("b1x")
    ok_scan = wait_scan(popup, app)
    check("B4: scan 'b1x' → 4 match (baris 0/5/10/15)",
          ok_scan and len(popup._matches) == 4,
          f"scan={ok_scan} matches={len(popup._matches)}")
    QTest.keyClick(popup._edit, Qt.Key.Key_Return)   # anchor → match ke-2
    pump(8)
    check("B5: Enter → mendarat di match BERIKUTNYA (baris 5)",
          table.currentIndex().row() == 5,
          f"row={table.currentIndex().row()}")
    click_cell(table, 15, 0, pump)          # user pindah ke baris lain
    check("B6a: klik baris 15 → kursor di baris 15",
          table.currentIndex().row() == 15,
          f"row={table.currentIndex().row()}")
    m.set_check_state(15, True)
    pump(20, 25)      # >> jendela rescan 250 ms (20×25 ms)
    check("B6: toggle ✓ di baris lain → kursor TETAP 15, popup TIDAK "
          "lompat balik, rescan TIDAK dinyalakan",
          table.currentIndex().row() == 15
          and not popup._rescan.isActive(),
          f"row={table.currentIndex().row()} "
          f"rescan_aktif={popup._rescan.isActive()}")

    # B7/B8 — pemisahan roles tetap BENAR (tak kebablasan)
    popup._rescan.stop()
    m.dataChanged.emit(m.index(4, 1), m.index(4, 1))       # tanpa roles
    check("B7: emit dataChanged TANPA roles → rescan DINYALAKAN "
          "(kompatibilitas emitter lama)", popup._rescan.isActive())
    pump(30, 10)                  # biarkan rescan 250 ms selesai
    popup._rescan.stop()
    m.dataChanged.emit(m.index(4, 1), m.index(4, 1),
                       [Qt.ItemDataRole.DisplayRole])
    check("B8: emit dgn role KONTEN (DisplayRole) → rescan tetap "
          "dinyalakan (perubahan teks sel diproses)",
          popup._rescan.isActive())
    popup._rescan.stop()
    popup.close()
    host.close()
    pump(6)


# ================================================================
# §C — scan dibatalkan saat model reset; rescan stop saat mengetik
# ================================================================
def section_c(app, pump) -> None:
    print("\n[§C] — Scan chunked DIBATALKAN saat model reset; rescan "
          "terjadwal dihentikan saat user mengetik query baru")
    df = pd.DataFrame({"X": [f"val{i}" for i in range(60000)]})
    host = QMainWindow()
    table = DataTable()
    table.set_dataframe(df)
    host.setCentralWidget(table)
    host.resize(900, 500)
    host.show()
    pump(8)

    popup = open_table_find(table)
    check("C0: popup Find terbuka (60000 baris)", popup is not None)
    popup._edit.setText("val")
    ok_scan = wait_scan(popup, app, 60.0)
    check("C0b: scan awal selesai (chunked)", ok_scan,
          f"matches={len(popup._matches)}")

    popup._start_scan(preserve=False)     # restart scan → chunk in-flight
    if not popup._chunk.isActive():
        skip("C1..C4 — budget chunk menelan seluruh tabel sinkron "
             "(tak ada scan in-flight utk dibatalkan)")
    else:
        g0 = popup._gen
        table.set_dataframe(df)           # modelReset di tengah scan
        check("C1: modelReset saat scan → generation NAIK (hasil scan "
              "pra-reset dibuang)",
              popup._gen == g0 + 1, f"gen {g0}→{popup._gen}")
        check("C2: chunk timer DIHENTIKAN (indeks pra-reset tak "
              "pernah di-commit sbg match)",
              not popup._chunk.isActive(),
              f"chunk_aktif={popup._chunk.isActive()}")
        check("C3: rescan (anchor stabil) dijadwalkan",
              popup._rescan.isActive())
        popup._edit.setText("valx")       # user mengetik query baru
        check("C4: mengetik query BARU → rescan terjadwal DIHENTIKAN "
              "(tak ada lompat-balik ke anchor lama)",
              not popup._rescan.isActive(),
              f"rescan_aktif={popup._rescan.isActive()}")
    popup.close()
    host.close()
    pump(6)


# ================================================================
# §D — C-F1: re-attach popup Find mempertahankan window TYPE
# ================================================================
def section_d(app, pump) -> None:
    print("\n[§D] C-F1 — re-attach popup Find: window TYPE Tool|"
          "Frameless TIDAK di-reset oleh setParent")
    hostw = QWidget()
    lay = QVBoxLayout(hostw)
    table = DataTable()
    table.set_dataframe(pd.DataFrame({"X": ["a", "b"]}))
    lay.addWidget(table)
    hostw.resize(900, 400)
    hostw.show()
    pump(10)

    popup = open_table_find(table)
    f0 = int(popup.windowFlags()) if popup is not None else 0
    check("D1: popup awal — Tool window ber-parent jendela host "
          "(isWindow; Tool|Frameless terpasang)",
          popup is not None and popup.isWindow()
          and bool(f0 & int(Qt.WindowType.Tool))
          and bool(f0 & int(Qt.WindowType.FramelessWindowHint)),
          f"flags={f0:#x}")
    check("D1b: parent popup = jendela PEMILIK tabel (hostw)",
          popup.parentWidget() is hostw)

    host = TableFullscreenHost(hostw, lambda: table, lambda: "Tes")
    host.open()
    pump(10)
    dlg = host.dialog()
    check("D2: masuk layar penuh → dialog aktif & tampak",
          dlg is not None and dlg.isVisible())
    host._find_in_fullscreen()
    pump(8)
    p2 = TableFindPopup._ACTIVE
    check("D3: Ctrl+F DI DALAM layar penuh → popup re-attach ber-parent "
          "ke DIALOG (di atas jendela layar penuh)",
          p2 is not None and p2.parentWidget() is dlg,
          f"parent_is_dlg={p2.parentWidget() is dlg if p2 else None}")
    host.close()
    pump(12)
    check("D4: keluar layar penuh → host tertutup, tabel pulang ke "
          "jendela asal", not host.is_open()
          and table.window() is hostw)
    p3 = open_table_find(table)
    f3 = int(p3.windowFlags()) if p3 is not None else 0
    check("D5: Ctrl+F SESUDAH keluar layar penuh → popup TETAP jendela "
          "Tool|Frameless (setParent 1-argumen tak merusak kontrak "
          "tipe jendela — perbaikan bug permanen-utk-tabel-itu)",
          p3 is not None and p3.parentWidget() is hostw
          and p3.isWindow()
          and bool(f3 & int(Qt.WindowType.Tool))
          and bool(f3 & int(Qt.WindowType.FramelessWindowHint)),
          f"flags={f3:#x} sama_dgn_awal={f3 == f0}")
    if p3 is not None:
        p3.close()
    hostw.close()
    pump(6)


# ================================================================
# §G — A-5/A-6/B-F5: widget tak bocor (menu/tooltip/popup CEK)
# ================================================================
def _close_popup_later(app, ms: int = 120) -> None:
    """Jadwalkan penutup popup aktif (QMenu.exec non-blok di offscreen).
    Dua jadwal (failsafe) — hanya menyentuh QMenu."""
    def _close():
        m = app.activePopupWidget()
        if isinstance(m, QMenu):
            m.close()

    QTimer.singleShot(ms, _close)
    QTimer.singleShot(ms + 2500, _close)


def section_g(app, pump) -> None:
    print("\n[§G] A-5/A-6/B-F5 — menu klik-kanan/◱ Kolom/⇅ Urut, filter "
          "tooltip iid, popup CEK ▾: SEMUA dihapus usai dipakai")
    host = QMainWindow()
    table = DataTable()
    table.set_dataframe(pd.DataFrame({"A": ["x", "y"], "B": ["1", "2"]}))
    host.setCentralWidget(table)
    host.resize(900, 400)
    host.show()
    pump(10)

    n0 = len(table.findChildren(QMenu))
    _close_popup_later(app)
    table.open_sort_menu()
    pump(10)
    flush_deferred_delete(app, pump)
    n1 = len(table.findChildren(QMenu))
    check("G1: buka-tutup menu ⇅ Urutkan → menu DIHAPUS (deleteLater "
          "usai exec)", n1 == n0, f"{n0}→{n1}")
    _close_popup_later(app)
    table.open_sort_menu()
    pump(10)
    flush_deferred_delete(app, pump)
    n2 = len(table.findChildren(QMenu))
    check("G2: buka-tutup menu urut KEDUA kalinya → tak menumpuk",
          n2 == n0, f"{n0}→{n2}")

    _close_popup_later(app)
    table.open_column_menu()          # exec + batal (klik luar / timer)
    pump(10)
    flush_deferred_delete(app, pump)
    n3 = len(table.findChildren(QMenu))
    check("G3: menu ◱ Kolom BATAL (jalur early-return) → tetap "
          "dihapus (deleteLater SEBELUM return)",
          n3 == n0, f"{n0}→{n3}")

    if table.state() == QAbstractItemView.State.NoState:
        _close_popup_later(app)
        table._on_context_menu(QPoint(3, 3))
        pump(10)
        flush_deferred_delete(app, pump)
        n4 = len(table.findChildren(QMenu))
        check("G4: menu klik-kanan (batal) → dihapus usai exec",
              n4 == n0, f"{n0}→{n4}")
    else:
        skip("G4 — state tabel bukan NoState (skip jujur)")

    install_iid_tooltip(table, lambda iid: "tip")
    f1 = table._iid_tip_filter
    install_iid_tooltip(table, lambda iid: "tip2")
    f2 = table._iid_tip_filter
    check("G5: pasang ulang tooltip iid → objek filter BARU "
          "(bukan filter lama dipakai ulang)",
          f2 is not None and f2 is not f1)
    pump(10)
    flush_deferred_delete(app, pump)
    check("G6: filter tooltip LAMA benar-benar dihapus (wrapper C++ "
          "mati — tak bocor satu filter per render)",
          probe_dead(f1))

    btn_host = QWidget()
    lay2 = QVBoxLayout(btn_host)
    btn = CekFilterButton(lambda sel: None)
    lay2.addWidget(btn)
    btn_host.show()
    pump(6)
    btn._open()
    pump(6)
    menus = btn.findChildren(CekFilterMenu)
    check("G7: buka CEK ▾ → SATU popup menu (anak tombol)",
          len(menus) == 1, f"n={len(menus)}")
    dead = False
    if menus:
        menus[0].close()
        pump(10)
        dead = probe_dead(menus[0])
    check("G8: tutup popup CEK → widget DIHAPUS (WA_DeleteOnClose)",
          dead)
    btn_host.close()
    host.close()
    pump(6)


# ================================================================
# §H — B-F1: resto apply tak menyapu baseline dirty field lain
# ================================================================
def _write_isolated_config(ui_cfg: Path, tmpdir: Path) -> dict:
    cfg = {
        "RootPath": str(tmpdir) + os.sep,
        "Folders": {"RekapBerjalan": "1. DEVIASI WEEKLY",
                    "RekapLalu": "TIDAK ADA"},
        "Sheets": {}, "DeviasiBulananJumlah": 1,
        "SaldoSOSourceMode": "folder", "SaldoSORekapFile": "",
        "RestoHighlight": [],
    }
    ui_cfg.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return cfg


class _FakeQMB:
    """QMessageBox palsu — non-blok; pilihan via atribut kelas
    ``choice`` ("reload" / lainnya)."""
    choice = None
    shown: ClassVar[list] = []

    def __init__(self, parent=None):
        self._btns: list = []
        self.text = ""
        self.itext = ""
        self.default_text = ""
        type(self).shown.append(self)

    def setWindowTitle(self, _t): pass
    def setIcon(self, _i): pass
    def setText(self, t): self.text = t
    def setInformativeText(self, t): self.itext = t

    def addButton(self, text, _role):
        class _B:
            def __init__(s, t): s.t = t
        b = _B(text)
        self._btns.append((text, b))
        return b

    def setDefaultButton(self, b):
        self.default_text = next(
            (t for t, bb in self._btns if bb is b), "?")

    def exec(self):
        return 0

    def clickedButton(self):
        if type(self).choice == "reload":
            return next(b for t, b in self._btns if t == "Muat Ulang")
        return None


def section_h(app, pump, tmpdir: Path) -> None:
    print("\n[§H] B-F1 — Terapkan & Simpan resto: edit field LAIN tetap "
          "dirty (baseline hanya resto yang diperbarui)")
    import src.ui_qt.views.config_view as cvmod

    ui_cfg = tmpdir / "h46_config.json"
    cfg = _write_isolated_config(ui_cfg, tmpdir)

    orig = (cvmod.config_path, cvmod.info_box, cvmod.warn_box,
            cvmod.error_box)
    boxes: list[tuple] = []
    cvmod.config_path = lambda: ui_cfg
    cvmod.info_box = lambda *a, **k: boxes.append(("info", a))
    cvmod.warn_box = lambda *a, **k: boxes.append(("warn", a))
    cvmod.error_box = lambda *a, **k: boxes.append(("error", a))
    import PySide6.QtWidgets as QTW
    orig_qmb = QTW.QMessageBox
    _FakeQMB.Icon = orig_qmb.Icon
    _FakeQMB.ButtonRole = orig_qmb.ButtonRole
    from src.config import Config
    from src.ui_qt.state import AppContext
    from src.ui_qt.views.config_view import ConfigViewQt

    cv = None
    try:
        ctx = AppContext(Config(str(ui_cfg)))
        cv = ConfigViewQt(ctx)
        pump(20)
        cv._load_current()
        pump(10)
        check("H1: muat config → form BERSIH (baseline dirty terbentuk)",
              not cv._config_dirty())
        root_file = cfg["RootPath"]
        cv._ed_root.setText("ZZZ_DIRTY_PATH_46")
        check("H2: edit RootPath → dirty terdeteksi",
              cv._config_dirty() is True)
        cv._ed_resto_hl.setText("MLGPAR")
        cv._apply_resto_highlight()
        pump(10)
        check("H3: Terapkan & Simpan resto → edit RootPath LAIN TETAP "
              "DIRTY (dulu: _snapshot_form_clean menyapu SEMUA field "
              "jadi 'bersih' — reload senyap membuang edit)",
              cv._config_dirty() is True,
              f"root={cv._ed_root.text()!r}")
        _FakeQMB.shown = []
        QTW.QMessageBox = _FakeQMB
        try:
            cv._on_reload_clicked()
        finally:
            QTW.QMessageBox = orig_qmb
        pump(6)
        check("H4: reload saat dirty → dialog konfirmasi MUNCUL "
              "('belum disimpan…') — proteksi konfirmasi tetap hidup",
              len(_FakeQMB.shown) == 1
              and "belum disimpan" in _FakeQMB.shown[0].text,
              (_FakeQMB.shown[0].text[:60]
               if _FakeQMB.shown else "-"))
        cv._ed_root.setText(root_file)
        check("H5: RootPath dikembalikan → dirty BERSIH kembali "
              "(resto tak menyisakan false-dirty)",
              cv._config_dirty() is False)
    finally:
        QTW.QMessageBox = orig_qmb
        cvmod.config_path, cvmod.info_box, cvmod.warn_box, \
            cvmod.error_box = orig
        if cv is not None:
            cv.close()
        pump(6)


# ================================================================
# §I — B-F2: urutan aksi kategori (save → apply/revert → refresh)
# ================================================================
def section_i(app, pump, tmpdir: Path) -> None:
    print("\n[§I] B-F2 — urutan aksi kategori: SIMPAN → apply/revert → "
          "REFRESH KARTU (kartu baca df pasca-mutasi)")
    import src.ui_qt.views.config_view as cvmod

    ui_cfg = tmpdir / "i46_config.json"
    _write_isolated_config(ui_cfg, tmpdir)

    orig = (cvmod.config_path, cvmod.info_box, cvmod.warn_box,
            cvmod.error_box, cvmod.ask_yes_no)
    cvmod.config_path = lambda: ui_cfg
    cvmod.info_box = lambda *a, **k: None
    cvmod.warn_box = lambda *a, **k: None
    cvmod.error_box = lambda *a, **k: None
    cvmod.ask_yes_no = lambda *a, **k: True
    from src.config import Config
    from src.ui_qt.state import AppContext
    from src.ui_qt.views.config_view import ConfigViewQt

    cv = None
    order: list[str] = []
    try:
        ctx = AppContext(Config(str(ui_cfg)))
        cv = ConfigViewQt(ctx)
        pump(12)
        orig_apply = cv._apply_kategori_manual_live
        orig_refresh = cv._refresh_kategori_manual_card
        orig_dialog = cv._kategori_dialog
        orig_rows = cv._kat_selected_rows
        orig_map_rows = cv._kat_selected_map_rows
        cv._apply_kategori_manual_live = \
            lambda: (order.append("apply"), 5)[1]
        cv._refresh_kategori_manual_card = \
            lambda: order.append("refresh")
        cv._kategori_dialog = lambda *a, **k: "KATEGORI-X"
        try:
            order.clear()
            ok_save = cv._kategori_manual_save(
                {"ZZ46A": "KATEGORI-X"})
            check("I1: _kategori_manual_save MURNI simpan — TANPA "
                  "refresh kartu (worker tak membaca df yang sedang "
                  "dimutasi)",
                  ok_save and order == [],
                  f"ok={ok_save} order={order}")
            cv._kat_selected_rows = lambda: [{"barang": "ZZ46A"}]
            order.clear()
            cv._kategori_identify()
            check("I2: identifikasi → urutan apply LIVE → refresh "
                  "KARTU (refresh di AKHIR, pasca-mutasi)",
                  order == ["apply", "refresh"], f"order={order}")
            orig_revert = cvmod._katman.revert_live
            cvmod._katman.revert_live = \
                lambda *a, **k: (order.append("revert"), 0)[1]
            try:
                cv._kat_selected_map_rows = \
                    lambda: [("ZZ46A", "old")]
                order.clear()
                cv._kategori_delete()
                check("I3: hapus → urutan revert IN-PLACE → refresh "
                      "KARTU (bukan refresh di tengah mutasi)",
                      order == ["revert", "refresh"], f"order={order}")
            finally:
                cvmod._katman.revert_live = orig_revert
        finally:
            cv._apply_kategori_manual_live = orig_apply
            cv._refresh_kategori_manual_card = orig_refresh
            cv._kategori_dialog = orig_dialog
            cv._kat_selected_rows = orig_rows
            cv._kat_selected_map_rows = orig_map_rows
    finally:
        cvmod.config_path, cvmod.info_box, cvmod.warn_box, \
            cvmod.error_box, cvmod.ask_yes_no = orig
        if cv is not None:
            cv.close()
        pump(6)


# ================================================================
# §J — B-F3/B-F4/C-F7: pivot preserve + busy guard + pesan Excel-lock
# ================================================================
def section_j(win, app, pump) -> None:
    print("\n[§J] B-F3/B-F4/C-F7 — combo pivot dipulihkan saat "
          "repopulate; worker in-flight dibatalkan; pesan Excel-lock")
    import src.ui_qt.app as appmod
    import src.ui_qt.workers as wkmod

    win._go_tab("pivot")
    pump(200, 10)
    pv = win._views["pivot"]
    cb = pv._cb_resto
    if cb.count() >= 2:
        v1 = cb.itemData(1)
        cb.setCurrentIndex(1)
        pump(40, 10)
        pv._populate_filters()
        check("J1: repopulate combo resto → seleksi VALID dipulihkan "
              "(bukan reset senyap ke '(All)')",
              cb.currentData() == v1,
              f"cur={cb.currentData()!r} v1={v1!r}")
    else:
        skip("J1 — combo resto mock < 2 entri", f"count={cb.count()}")

    cb.blockSignals(True)
    cb.insertItem(0, "GHOST46", "GHOST46")
    cb.setCurrentIndex(0)
    cb.blockSignals(False)
    pv._populate_filters()
    check("J2: seleksi HILANG dari data → jatuh ke '(All)' (None) — "
          "bukan nilai basi",
          cb.currentData() is None, f"cur={cb.currentData()!r}")

    for _ in range(60):           # pastikan worker render J1 selesai
        if not getattr(pv, "_busy", False):
            break
        pump(4, 5)
    pv._busy = True
    g0 = getattr(pv, "_gen", 0)
    pv.on_kategori_manual_changed()
    ok_j3 = (getattr(pv, "_gen", 0) == g0 + 1) and pv._pending
    pv._busy = False
    pv._pending = False
    check("J3: kategori manual berubah saat worker compute in-flight "
          "→ DIBATALKAN (gen+1) + re-render di-antre (_pending)",
          ok_j3, f"gen {g0}→{getattr(pv, '_gen', 0)}")

    # J4..J6 — export: Excel-lock message (C-F7)
    class _FakeFW(QObject):
        done = Signal(object)
        failed = Signal(str, str)
        finished = Signal()

        def __init__(self, fn, *a, parent=None, **k):
            super().__init__(parent)
            self._fn = fn

        def start(self):
            pass

        def isRunning(self):
            return False

    warned: list[tuple] = []

    class _FakeMB:
        StandardButton = QMessageBox.StandardButton
        Icon = QMessageBox.Icon

        @staticmethod
        def warning(*a, **k):
            warned.append(a)

        @staticmethod
        def question(*a, **k):
            return QMessageBox.StandardButton.Yes

        @staticmethod
        def information(*a, **k):
            return None

    orig_fw = wkmod.FunctionWorker
    orig_qmb = appmod.QMessageBox
    wkmod.FunctionWorker = _FakeFW       # _run_export_to: call-time
    appmod.QMessageBox = _FakeMB          # on_fail: name modul app
    try:
        with tempfile.TemporaryDirectory() as tdj:
            out_path = os.path.join(tdj, "out46.xlsx")
            win._run_export_to(out_path)
            wk = getattr(win, "_export_worker", None)
            check("J4: _run_export_to → worker export tercipta (tak "
                  "re-trigger ganda; fake worker dipakai)",
                  wk is not None and isinstance(wk, _FakeFW))
            if wk is not None:
                wk.failed.emit(
                    "[WinError 5] Access is denied: 'C:/out.xlsx'",
                    "tb")
                pump(6)
                check("J5: gagal export Excel-LOCK (Windows "
                      "'[WinError 5] Access is denied') → pesan RAMAH "
                      "'dibuka di Excel — tutup dulu'",
                      any("dibuka di Excel" in str(a) for a in warned),
                      f"n={len(warned)}")
                warned.clear()
                wk.failed.emit("RuntimeError: boom", "tb")
                pump(6)
                check("J6: gagal export NON-lock → pesan GENERIK "
                      "(tanpa klaim palsu 'dibuka di Excel')",
                      bool(warned)
                      and all("dibuka di Excel" not in str(a)
                              for a in warned),
                      f"n={len(warned)}")
    finally:
        wkmod.FunctionWorker = orig_fw
        appmod.QMessageBox = orig_qmb
        pump(6)


# ================================================================
# §F — A-4/C-F4/B-F6: dialog leak + finished + _fullscreen_dlg parity
# ================================================================
def section_f(win, app, pump) -> None:
    print("\n[§F] A-4/C-F4/B-F6 — dialog layar penuh: tanpa bocor "
          "(deleteLater) + sinyal finished + paritas _fullscreen_dlg")
    win._go_tab("dev_gr")
    pump(120, 10)
    dev = win._views["dev_gr"]
    host = dev._fs_host
    base_n = len(win.findChildren(QDialog))
    emits = [0]
    host.finished.connect(lambda: emits.__setitem__(0, emits[0] + 1))

    for _ in range(3):
        host.open()
        pump(8)
        host.close()
        pump(8)
    pump(20, 5)
    flush_deferred_delete(app, pump)
    n_after = len(win.findChildren(QDialog))
    check("F1: 3× buka-tutup layar penuh → TIDAK ADA dialog bocor "
          "(deleteLater di _restore)",
          n_after == base_n, f"{base_n}→{n_after}")
    check("F2: sinyal finished host terpancar 3× (state sinkron "
          "pemanggil di SETiap jalur tutup)",
          emits[0] == 3, f"emits={emits[0]}")

    host.open()
    pump(10)
    dlg = host.dialog()
    check("F3: dialog layar penuh aktif kembali",
          dlg is not None and dlg.isVisible())
    n0 = emits[0]
    dlg.close()          # jalur ✕ jendela / Escape
    pump(20, 5)
    flush_deferred_delete(app, pump)
    check("F4: tutup via dialog.close() (✕/Escape) → finished "
          "terpancar & host.dialog() kembali None",
          emits[0] == n0 + 1 and host.dialog() is None,
          f"emits {n0}→{emits[0]}")
    check("F5: wrapper dialog MATI — deleteLater benar-benar "
          "menghapus objek (tak hanya disembunyikan)",
          probe_dead(dlg))

    dev._toggle_fullscreen()
    pump(12)
    dlg2 = dev._fullscreen_dlg
    check("F6: _toggle_fullscreen → kontrak lama _fullscreen_dlg "
          "terisi (dialog aktif, parity tombol lama)",
          dlg2 is not None and dlg2 is host.dialog(),
          f"fullscreen_dlg={dlg2 is not None}")
    dlg2.close()
    pump(20, 5)
    flush_deferred_delete(app, pump)
    check("F7: tutup via ✕/Escape → _on_fs_finished MEN-NULL-KAN "
          "_fullscreen_dlg (kontrak aktif/None di SEMUA jalur tutup)",
          dev._fullscreen_dlg is None and host.dialog() is None)


# ================================================================
# §E — C-F2/F3: closeEvent menutup layar penuh + popup Find
# ================================================================
def section_e(win, app, pump) -> None:
    print("\n[§E] C-F2/F3 — closeEvent MainWindow: dialog layar penuh + "
          "popup Find ikut tertutup (tak ada jendela yatim)")
    import src.ui_qt.app as appmod

    check("E0: semua worker background idle pra-tutup (tanpa jalur "
          "drain-question)", wait_workers_idle(win, pump, 12.0))

    win._go_tab("dev_gr")
    pump(120, 10)
    dev = win._views["dev_gr"]
    dev._fs_host.open()
    pump(12)
    dlg = dev._fs_host.dialog()
    check("E1: dialog layar penuh terbuka",
          dlg is not None and dlg.isVisible())
    p = open_table_find(dev._table)
    check("E2: popup Find terbuka di atas dialog (parent dialog)",
          p is not None and p.isVisible())

    real_qmb = appmod.QMessageBox

    class _QMBYes:
        StandardButton = QMessageBox.StandardButton
        Icon = QMessageBox.Icon

        @staticmethod
        def question(*a, **k):
            return QMessageBox.StandardButton.Yes

        @staticmethod
        def information(*a, **k):
            return None

        @staticmethod
        def warning(*a, **k):
            return None

    appmod.QMessageBox = _QMBYes      # defensif: question→Yes bila ada
    try:
        win.close()
    finally:
        appmod.QMessageBox = real_qmb
    pump(10)
    flush_deferred_delete(app, pump)
    check("E3: closeEvent → host layar penuh TERTUTUP",
          not dev._fs_host.is_open())
    check("E4: dialog layar penuh tak tampak lagi (dihapus, bukan "
          "yatim tersembunyi)", not probe_visible(dlg))
    check("E5: popup Find tak tampak lagi & _ACTIVE bersih (lifecycle "
          "popup dituntaskan di jalur keluar aplikasi)",
          not probe_visible(p) and TableFindPopup._ACTIVE is None)


# ================================================================
# §K — C-F6/C-F8: ✓ Berubah vs baris hilang + _LogTap thread-safe
# ================================================================
def section_k(app, pump, tmpdir: Path) -> None:
    print("\n[§K] C-F6/C-F8 — '✓ Berubah' tak menandai baris HILANG; "
          "_LogTap dua thread: baris utuh tak rusak")
    folder = tmpdir / "1. DEVIASI WEEKLY"
    folder.mkdir()
    pd.DataFrame({"A": [1, 2]}).to_excel(folder / "data.xlsx",
                                         index=False)
    cfg_path = tmpdir / "k46_config.json"
    cfg = {
        "RootPath": str(tmpdir) + os.sep,
        "Folders": {"RekapBerjalan": "1. DEVIASI WEEKLY",
                    "RekapLalu": "TIDAK ADA"},
        "Sheets": {}, "DeviasiBulananJumlah": 1,
        "SaldoSOSourceMode": "folder", "SaldoSORekapFile": "",
        "RestoHighlight": [],
    }
    cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")

    from src.config import Config
    from src.ui_qt.refresh_sources import RefreshSourcesDialog

    dlg = RefreshSourcesDialog(None, Config(str(cfg_path)), None)
    pump(8)
    missing = [i for i, e in enumerate(dlg._entries)
               if e.get("missing")]
    normal = [i for i, e in enumerate(dlg._entries)
              if not e.get("missing")]
    if not missing or not normal:
        skip("K1..K3 — baris hilang/normal tak lengkap",
             f"missing={len(missing)} normal={len(normal)}")
    else:
        i0 = missing[0]
        j0 = normal[0]
        check("K1: baris folder HILANG — kolom ☑ KOSONG (merah, tanpa "
              "checkbox palsu)",
              dlg._table.item(i0, 0).text() == "")
        dlg._entries[j0]["changed"] = True
        dlg._check_changed()
        check("K2: '✓ Berubah' → baris HILANG tetap KOSONG (dulu ikut "
              "dicoret ☐ palsu)",
              dlg._table.item(i0, 0).text() == "")
        check("K3: baris NORMAL berubah → tercentang ☑",
              dlg._table.item(j0, 0).text() == "☑",
              repr(dlg._table.item(j0, 0).text()))
    dlg.close()
    pump(4)

    from src.ui_qt.workers import _LogTap
    lines: list[str] = []
    tap = _LogTap(lines.append)

    def _writer(tag: str) -> None:
        for i in range(300):
            tap.write(f"{tag}{i:04d}\n")

    th1 = threading.Thread(target=_writer, args=("AAAA",))
    th2 = threading.Thread(target=_writer, args=("BBBB",))
    th1.start()
    th2.start()
    th1.join()
    th2.join()
    bad = [ln for ln in lines
           if len(ln) != 8 or ln[:4] not in ("AAAA", "BBBB")]
    # v3.23.46 — LOGTAP: pembatasan panjang tak boleh merusak baris.
    check("K4: _LogTap dua thread × 300 tulis → 600 baris UTUH "
          "(tak tercampur/tak terpotong — lock per-operasi)",
          not bad and len(lines) == 600,
          f"n={len(lines)} rusak={bad[:3]}")


# ================================================================
# §L — FIX-5: cap _MAX_PER_TABLE lintas-tick (baseline per tabel)
# ================================================================
def section_l(app, pump) -> None:
    print("\n[§L] FIX-5 — Cap 5000/tabel LINTAS-TICK aktif: baseline "
          "dicatat sekali per tabel per scan (dulu dihitung ulang tiap "
          "tick → cap tak pernah terpicu)")

    # L1 — tabel 60.000 baris all-match 1 KOLOM: scan menyeberang
    # ~30 tick budget (2000 baris/tick) — per-tick hanya ≤2000 match
    # < 5000, jadi kode LAMA (base dihitung ulang tiap tick) tak
    # pernah memicu cap: 60000 match, checkpoint KOSONG (probe audit).
    # Kontrak v3.23.31: berhenti di 5000 + checkpoint utk resume.
    host = QMainWindow()
    big = DataTable()
    big.set_dataframe(pd.DataFrame(
        {"X": [f"val{i}" for i in range(60000)]}))
    host.setCentralWidget(big)
    host.resize(900, 500)
    host.show()
    pump(8)
    popup = open_table_find(big)
    check("L1a: popup Find terbuka (tabel 60.000 baris, 1 kolom)",
          popup is not None)
    popup._edit.setText("val")
    ok = wait_scan(popup, app, 90.0)
    check("L1b: scan selesai & CAP TERPICU LINTAS-TICK — 5000 match "
          "(bukan 60000; baseline per tabel, bukan per tick)",
          ok and len(popup._matches) == 5000,
          f"scan={ok} matches={len(popup._matches)}")
    check("L1c: checkpoint tabel-0 tercatat (resume muat-lanjut) + "
          "_truncated_any jujur True",
          popup._truncated_any
          and popup._checkpoints == {0: (5000, 0)},
          f"checkpoints={popup._checkpoints} "
          f"truncated={popup._truncated_any}")

    # L2 — label status TRANSPARAN: penanda "+" + "dibatasi" + hint
    # cara melanjutkan (kontrak: pemotongan tak boleh senyap).
    txt = popup._lbl.text()
    check("L2: label status menandai pemotongan — '+' + 'dibatasi' + "
          "hint muat-lanjut",
          "dibatasi" in txt and "+" in txt and "muat" in txt,
          f"label={txt!r}")

    # L3 — resume: Enter di hasil TERAKHIR → _extend memuat batch
    # berikutnya dari checkpoint (jalur §E test_find_v32331 — sama).
    before = len(popup._matches)
    popup._pos = before - 1
    popup._show_current()
    popup._next()      # di akhir + truncated → extend (bukan wrap)
    n_after = len(popup._matches)
    check("L3a: Enter di akhir → batch BERIKUTNYA termuat "
          "(5000 → 10000), checkpoint MAJU",
          n_after == before + 5000
          and popup._checkpoints == {0: (10000, 0)},
          f"before={before} after={n_after} "
          f"checkpoints={popup._checkpoints}")
    txt = popup._lbl.text()
    check("L3b: mendarat di match BARU pertama + label tetap jujur "
          "('dibatasi' masih ada — sisa belum habis)",
          popup._pos == before and "dibatasi" in txt,
          f"pos={popup._pos} label={txt!r}")
    # habiskan seluruh sisa (10 batch × 5000) — saat tabel BENAR-BENAR
    # habis, checkpoint kosong & penanda pemotongan HARUS lenyap.
    guard = 0
    while popup._checkpoints and guard < 20:
        popup._pos = len(popup._matches) - 1
        popup._show_current()
        popup._next()
        guard += 1
    txt = popup._lbl.text()
    check("L3c: seluruh 60000 termuat via resume berulang — checkpoint "
          "habis, _truncated_any PULIH False, label TANPA penanda "
          "potong (jujur utuh)",
          len(popup._matches) == 60000 and not popup._checkpoints
          and not popup._truncated_any
          and "dibatasi" not in txt and txt.endswith("/60000 cocok"),
          f"matches={len(popup._matches)} extend={guard} "
          f"label={txt!r}")
    popup.close()
    host.close()
    pump(4)

    # L4 — kontrol negatif: 3000 baris all-match (menyeberang 2 tick,
    # tetap < 5000) → TIDAK boleh terpotong oleh fix.
    host4 = QMainWindow()
    small = DataTable()
    small.set_dataframe(pd.DataFrame(
        {"X": [f"v{i}" for i in range(3000)]}))
    host4.setCentralWidget(small)
    host4.show()
    pump(6)
    p4 = open_table_find(small)
    p4._edit.setText("v")
    ok4 = wait_scan(p4, app, 30.0)
    check("L4: kontrol negatif — 3000 all-match (lintas 2 tick) TIDAK "
          "terpotong: match penuh 3000, checkpoint kosong",
          ok4 and len(p4._matches) == 3000 and not p4._checkpoints
          and not p4._truncated_any,
          f"scan={ok4} matches={len(p4._matches)} "
          f"checkpoints={p4._checkpoints} "
          f"truncated={p4._truncated_any}")
    p4.close()
    host4.close()
    pump(4)

    # L5 — multi-tabel (pivot): cap PER TABEL — tabel-2 mulai baseline
    # segar (bukan global); kedua tabel kena batas 5000 sendiri-sendiri.
    host5 = QMainWindow()
    ta = DataTable()
    tb = DataTable()
    ta.set_dataframe(pd.DataFrame(
        {"X": [f"v{i}" for i in range(6000)]}))
    tb.set_dataframe(pd.DataFrame(
        {"Y": [f"v{i}" for i in range(6000)]}))
    host5.setCentralWidget(ta)
    host5.show()
    pump(6)
    p5 = open_table_find([ta, tb])
    p5._edit.setText("v")
    ok5 = wait_scan(p5, app, 30.0)
    na = sum(1 for t, _ in p5._matches if t is ta)
    nb = sum(1 for t, _ in p5._matches if t is tb)
    check("L5: dua tabel 6000 all-match → tiap tabel capped 5000 "
          "SENDIRI (total 10000 — batas PER-TABEL, bukan global)",
          ok5 and len(p5._matches) == 10000 and na == 5000 and nb == 5000,
          f"scan={ok5} total={len(p5._matches)} t1={na} t2={nb}")
    check("L5b: checkpoint TERPISAH utk kedua tabel (kunci ti 0 & 1)",
          p5._checkpoints == {0: (5000, 0), 1: (5000, 0)}
          and p5._truncated_any,
          f"checkpoints={p5._checkpoints}")
    p5.close()
    host5.close()
    pump(4)


# ================================================================
# MainWindow + dataset mock pipeline (pola test_ux_deep_v32345)
# ================================================================
def build_main_window(app, pump):
    from src.main import run_pipeline
    from src.ui_qt.app import MainWindow
    from src.ui_qt.theme import QSS
    from test_ui_qt import _build_mock_dataset

    app.setStyleSheet(QSS)
    win = MainWindow()
    win.show()
    win.resize(1600, 900)
    pump(30)

    with tempfile.TemporaryDirectory() as td:
        cfg = _build_mock_dataset(Path(td))
        app1, po, ind, aud = run_pipeline(config_path=str(cfg),
                                          verbose=False)
    if app1 is None or not len(app1):
        return None
    win.ctx.set_dataset(app1, po, ind, aud)
    pump(160, 15)
    return win


# ================================================================
def _summary() -> int:
    print()
    print("=" * 64)
    print(f"  HASIL: PASS={_PASS}  FAIL={_FAIL}  SKIP={_SKIP}")
    print("=" * 64)
    if _FAILS:
        print("  Gagal:")
        for d in _FAILS:
            print(f"    - {d}")
    return 1 if _FAIL else 0


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv[:1])
    pump = make_pump(app)

    print("=" * 64)
    print("  TEST DEEP AUDIT FIX v3.23.46 — gerbang regresi 22 fix")
    print("  (copy display · roles ✓ · scan cancel · re-attach popup ·")
    print("   closeEvent · dialog leak · widget leak · resto dirty ·")
    print("   urutan kategori · pivot preserve/busy · Excel-lock ·")
    print("   refresh hilang · LogTap thread-safe · cap 5000 "
          "lintas-tick)")
    print("=" * 64)

    # §A..§D, §G — unit terisolasi (DataTable / QWidget host)
    section_a(app, pump)
    section_b(app, pump)
    section_c(app, pump)
    section_d(app, pump)
    section_g(app, pump)

    # §H/§I/§K — ConfigViewQt + RefreshSources dgn config tmp
    with tempfile.TemporaryDirectory() as td:
        section_h(app, pump, Path(td))
        section_i(app, pump, Path(td))
        section_k(app, pump, Path(td))

    # §L — unit terisolasi: popup Find cap 5000 lintas-tick (FIX-5)
    section_l(app, pump)

    # §J/§F/§E — MainWindow + dataset mock pipeline
    win = build_main_window(app, pump)
    if win is None:
        check("M0: dataset mock terisi (append1)", False,
              "pipeline None")
        return _summary()
    check("M0: dataset mock terisi (append1)", True)

    try:
        section_j(win, app, pump)
        section_f(win, app, pump)
        section_e(win, app, pump)   # E menutup jendela — paling akhir
    finally:
        p = TableFindPopup._ACTIVE
        if p is not None:
            try:
                p.close()
            except RuntimeError:
                pass
        for v in win._views.values():
            host = getattr(v, "_fs_host", None)
            if host is not None:
                try:
                    if host.is_open():
                        host.close()
                except RuntimeError:
                    pass
        pump(10)
        win.close()
    return _summary()


if __name__ == "__main__":
    sys.exit(main())
