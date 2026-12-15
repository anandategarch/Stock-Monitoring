"""test_ux_deep_v32345.py — REGRESSION SUITE v3.23.45 (DEEP UX FIX).

Permintaan user:
  "DEEP UX FIX & IMPROVEMENT STOCK MONITORING v3.23.44" — 5 pekerjaan:

  P1  Ctrl+F: klik baris lain setelah mencari JANGAN membuat tabel
      melompat kembali ke hasil pencarian lama.
  P2  Pivot dua panel: sinkronisasi baris aktif DUA ARAH (identitas
      stabil, tanpa event loop, copy satu sel tetap satu sel).
  P3  Popup Ctrl+F saat pindah tab: popup lama DITUTUP BERSIH
      (highlight + timer + generation guard), Ctrl+F menyasar tabel
      tab aktif (pivot = kedua pane, nominal = sub-tab aktif).
  P4  Reload Config: KONFIRMASI bila ada perubahan belum disimpan;
      autosave tidak dianggap dirty; validasi file dulu (tidak
      setengah-update).
  P5  Layar penuh SEMUA tab analisis (pivot dua panel bersama,
      nominal sub-tab aktif) — state tabel utuh, tanpa duplikat.

Gate permanen supaya kontrak baru tidak terulang mundur:

§A  P1 — CTRL+F TIDAK LOMPAT BALIK (klik baris lain saat popup
    aktif; klik berulang; Enter & Shift+Enter tetap benar; zebra/
    highlight visual tidak memicu rescan; reset dataset saat
    pencarian aktif; perubahan KONTEN tetap memicu rescan).
§B  P2 — PIVOT SINKRON SELEKSI DUA ARAH (kiri→kanah, kanan→kiri,
    identitas __iid, tanpa ping-pong, copy satu sel utuh, scroll
    sync tak tersentuh).
§C  P3 — LIFECYCLE POPUP SAAT PINDAH TAB & SUB-TAB (tutup bersih:
    highlight/timer/query/_ACTIVE; Ctrl+F ke tabel tab aktif;
    pivot dua pane; nominal sub-tab aktif).
§D  P4 — KONFIRMASI RELOAD CONFIG (dirty akurat, autosave tak
    dirty, Muat Ulang vs Batal, default Batal, validasi dulu).
§E  P5 — LAYAR PENUH SEMUA TAB (tombol ada di 8 tab, objek asli
    di-reparent bukan diduplikasi, state utuh, Escape/Kembali,
    idempoten, pivot dua pane satu jendela, nominal sub-tab aktif,
    popup Ctrl+F hidup di dalam & sesudah layar penuh).

Isolasi: offscreen + DataTable unit + MainWindow mock pipeline
(pola test_sort_find_v32325 — satu sumber generator test_mock) +
ConfigViewQt dgn config tmp terisolasi (pola test_saldo_source).
"""
from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path
from typing import ClassVar

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

try:  # glvnd vendor utk sistem minimal (parity test_ui_qt bootstrap)
    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()
except Exception:
    pass

import pandas as pd
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialog,
    QMainWindow,
    QPushButton,
)

from src.ui_qt.widgets import (
    DataTable,
    TableFindPopup,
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


def wait_scan(popup, app, timeout: float = 30.0) -> bool:
    """Pump sampai scan chunked selesai (debounce + chunk timer mati)."""
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < timeout:
        app.processEvents()
        if not (popup._debounce.isActive() or popup._chunk.isActive()):
            return True
        time.sleep(0.005)
    return False


def expected_matches(tables, q: str) -> int:
    """Ground truth independen: hitung langsung atas display rows."""
    n = 0
    for t in (tables if isinstance(tables, (list, tuple)) else [tables]):
        m = t.model_()
        for r in range(m.rowCount()):
            if m.is_separator(r):
                continue
            for c in range(m.columnCount()):
                if t.isColumnHidden(c):
                    continue
                if q in m.text_at(r, c).lower():
                    n += 1
    return n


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


def fs_button(view):
    """Tombol ⛶ Layar Penuh di view (None bila tak ada)."""
    for b in view.findChildren(QPushButton):
        if b.text().startswith("⛶"):
            return b
    return None


# ================================================================
# §A — P1: Ctrl+F tidak melompat balik saat klik baris lain
# ================================================================
def section_a(app, pump) -> None:
    print("\n[§A] P1 — Ctrl+F: klik baris lain TIDAK lompat balik "
          "(perubahan visual ≠ data)")
    rows = []
    for i in range(120):
        name = (f"Barang ZZZ {i}" if i in (3, 40, 90)
                else f"Barang-{i:03d}")
        rows.append({"Barang": name, "Qty": str(i)})
    df = pd.DataFrame(rows)

    host = QMainWindow()
    table = DataTable()
    table.set_dataframe(df)
    host.setCentralWidget(table)
    host.resize(1280, 720)
    host.show()
    pump(8)

    popup = open_table_find(table)
    check("A0: popup Find terbuka utk tabel (non-modal)",
          popup is not None and not popup.isModal())
    popup._edit.setText("zzz")
    ok_scan = wait_scan(popup, app)
    check("A0b: scan selesai (debounce+chunk)", ok_scan)
    exp = expected_matches(table, "zzz")
    check("A0c: semua match ditemukan", len(popup._matches) == exp,
          f"{len(popup._matches)}=={exp}")
    # sanity: _show_current mendarat di match pertama (baris 3)
    first_row = table.currentIndex().row()
    check("A0d: kursor mendarat di match pertama",
          first_row == 3, f"row={first_row}")

    # A1 — klik baris lain → TIDAK melompat balik ke hasil lama
    click_cell(table, 15, 0, pump)
    vbar_after_click = table.verticalScrollBar().value()
    pump(40, 25)          # >> debounce rescan 250 ms
    cur = table.currentIndex().row()
    check("A1: klik baris lain → kursor TETAP di baris klik "
          "(tidak direbut balik ke match lama)", cur == 15,
          f"row={cur} (match lama=3)")
    check("A1b: posisi scroll TIDAK melompat balik",
          table.verticalScrollBar().value() == vbar_after_click,
          f"{table.verticalScrollBar().value()}=={vbar_after_click}")

    # A2 — klik BERULANG: tiga baris berbeda, tak ada auto-scroll balik
    ok = True
    detail = []
    for r in (30, 60, 100):
        click_cell(table, r, 0, pump)
        pump(40, 25)
        c = table.currentIndex().row()
        detail.append(f"{r}→{c}")
        ok = ok and c == r
    check("A2: klik berulang ×3 — kursor mengikuti klik TERAKHIR "
          "tiap kali (tanpa lompatan balik)", ok, " ".join(detail))

    # A3 — bukti mekanisme: klik memancarkan dataChanged PURE-VISUAL
    #      (roles=[BackgroundRole]) — bukan "semua role berubah"
    captured: list[list] = []
    try:
        table.model_().dataChanged.connect(
            lambda *_a: captured.append(list(_a[2] or [])))
    except TypeError:
        captured = []
    click_cell(table, 12, 0, pump)
    pump(12)
    bg = int(Qt.ItemDataRole.BackgroundRole)
    ok = bool(captured) and all(
        set(roles) <= {bg} for roles in captured)
    check("A3: klik baris → dataChanged membawa roles VISUAL SAJA "
          "[BackgroundRole]", ok,
          f"{len(captured)} emit; roles={captured[:3]}")

    # A4 — Enter & Shift+Enter TETAP BENAR setelah interaksi klik
    QTest.keyClick(popup._edit, Qt.Key.Key_Return)
    pump(8)
    r_after_enter = table.currentIndex().row()
    check("A4: Enter → mendarat di match BERIKUTNYA",
          r_after_enter == 40, f"row={r_after_enter}")
    QTest.keyClick(popup._edit, Qt.Key.Key_Return,
                   Qt.KeyboardModifier.ShiftModifier)
    pump(8)
    r_after_shift = table.currentIndex().row()
    check("A4b: Shift+Enter → mendarat di match SEBELUMNYA",
          r_after_shift == 3, f"row={r_after_shift}")

    # A5 — zebra toggle (visual) TIDAK memicu pencarian ulang
    click_cell(table, 15, 0, pump)
    popup._rescan.stop()
    model = table.model_()
    model.set_group_zebra(True)
    pump(6)
    check("A5: set_group_zebra → rescan TIDAK dinyalakan (visual)",
          not popup._rescan.isActive())
    pump(40, 25)
    check("A5b: zebra — kursor & jumlah match tak tersentuh",
          table.currentIndex().row() == 15
          and len(popup._matches) == exp,
          f"row={table.currentIndex().row()} "
          f"matches={len(popup._matches)}=={exp}")
    model.set_group_zebra(False)
    pump(6)

    # A6 — RESET dataset saat pencarian aktif → hasil dibangun ulang
    rows2 = [{"Barang": (f"Barang QQQ {i}" if i == 5
                         else f"Baru-{i:03d}"), "Qty": str(i)}
             for i in range(60)]
    table.set_dataframe(pd.DataFrame(rows2))
    pump(40, 25)          # modelReset → rescan debounce
    wait_scan(popup, app)
    exp2 = expected_matches(table, "zzz")
    check("A6: reset dataset saat pencarian aktif → hasil LAMA "
          "dibuang (query 'zzz' → 0 di data baru)",
          len(popup._matches) == exp2 == 0,
          f"matches={len(popup._matches)} exp={exp2}")
    popup._edit.setText("qqq")
    wait_scan(popup, app)
    exp3 = expected_matches(table, "qqq")
    check("A6b: pencarian BARU di data baru bekerja (tanpa indeks "
          "basi/crash)", len(popup._matches) == exp3 == 1,
          f"matches={len(popup._matches)} exp={exp3}")
    check("A6c: kursor mendarat di match data baru (row 5)",
          table.currentIndex().row() == 5)

    # A7 — perubahan KONTEN TETAP memicu rescan (filter tak kebablasan)
    popup._rescan.stop()
    ok_vis = ok_plain = ok_disp = None
    # (a) emit visual-only → diabaikan
    model.dataChanged.emit(model.index(0, 0), model.index(0, 0),
                          [Qt.ItemDataRole.BackgroundRole])
    ok_vis = not popup._rescan.isActive()
    popup._rescan.stop()
    # (b) emit TANPA roles → rescan (kompatibilitas emitter lama)
    model.dataChanged.emit(model.index(0, 0), model.index(0, 0))
    ok_plain = popup._rescan.isActive()
    popup._rescan.stop()
    # (c) emit dgn role KONTEN (DisplayRole) → rescan
    model.dataChanged.emit(model.index(0, 0), model.index(0, 0),
                          [Qt.ItemDataRole.DisplayRole])
    ok_disp = popup._rescan.isActive()
    popup._rescan.stop()
    check("A7: filter roles presisi — visual diabaikan; TANPA roles "
          "& role konten tetap rescan",
          ok_vis and ok_plain and ok_disp,
          f"visual_ignored={ok_vis} no_roles_rescan={ok_plain} "
          f"display_rescan={ok_disp}")

    popup.close()
    host.close()
    pump(6)


# ================================================================
# §B..§E dibangun di atas MainWindow + dataset mock pipeline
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


def ctrl_f(win, pump) -> None:
    QTest.keyClick(win, Qt.Key.Key_F,
                   Qt.KeyboardModifier.ControlModifier)
    pump(8)


def section_b(win, app, pump) -> None:
    print("\n[§B] P2 — Pivot: sinkronisasi baris aktif DUA PANEL "
          "dua arah, tanpa event loop, copy utuh")
    win._go_tab("pivot")
    pump(200, 10)
    pv = win._views["pivot"]
    name_t, main_t = pv._tbl_name, pv._tbl_main
    n = name_t.model_().rowCount()
    if n < 2:
        skip("§B seluruh — pivot mock < 2 baris", f"rows={n}")
        return

    # B1 — klik pane KIRI (nama) → baris pasangan pane KANAN tersorot
    r = min(1, n - 1)
    click_cell(name_t, r, 0, pump)
    pump(20)
    check("B1: klik pane nama → current pane matriks ikut (row "
          f"{r})", main_t.currentIndex().row() == r,
          f"main row={main_t.currentIndex().row()}")
    check("B1b: baris AKTIF (tint) pane pasangan ikut tersinkron",
          main_t.model_().active_row() == r,
          f"active={main_t.model_().active_row()}")

    # B2 — klik pane KANAN (matriks) → balik arah ke pane KIRI
    r2 = min(0, n - 1)
    click_cell(main_t, r2, 1, pump)
    pump(20)
    check("B2: klik pane matriks → current pane nama ikut",
          name_t.currentIndex().row() == r2,
          f"name row={name_t.currentIndex().row()}")
    check("B2b: baris aktif pane nama tersinkron",
          name_t.model_().active_row() == r2)

    # B3 — TIDAK ADA EVENT LOOP (guard reentrancy, tepat 1 putaran)
    cnt = {"name": 0, "main": 0}
    name_t.selectionModel().currentChanged.connect(
        lambda *_a: cnt.__setitem__("name", cnt["name"] + 1))
    main_t.selectionModel().currentChanged.connect(
        lambda *_a: cnt.__setitem__("main", cnt["main"] + 1))
    click_cell(name_t, r, 0, pump)
    pump(40, 10)
    check("B3: guard anti event loop — tepat 1 sinyal per pane "
          "(tanpa ping-pong)", cnt["name"] == 1 and cnt["main"] == 1,
          f"name={cnt['name']} main={cnt['main']}")
    check("B3b: _sel_lock lepas kembali (tidak macet)",
          getattr(pv, "_sel_lock", None) is False)

    # B4 — copy SATU SEL tidak berubah jadi copy baris (NoUpdate)
    click_cell(main_t, r, 1, pump)
    pump(12)
    sel_main = main_t.selectionModel().selection().indexes()
    QApplication.clipboard().setText("")
    QTest.keyClick(main_t, Qt.Key.Key_C,
                   Qt.KeyboardModifier.ControlModifier)
    pump(4)
    clip = QApplication.clipboard().text()
    want = main_t.model_().text_at(r, 1)
    check("B4: copy satu sel → NILAI sel itu saja (bukan baris)",
          clip == want and "\t" not in clip and "\n" not in clip,
          f"clip={clip!r} want={want!r}")
    check("B4b: seleksi per-sel utuh — TIDAK ada seleksi baris penuh "
          "di pane mana pun",
          len(sel_main) == 1
          and len(name_t.selectionModel().selection().indexes()) <= 1,
          f"sel_main={len(sel_main)} "
          f"sel_name={len(name_t.selectionModel().selection().indexes())}")

    # B5 — identitas STABEL (__iid), bukan nomor indeks
    iid = str(name_t.model_().row_key(r))
    got = pv._rows_by_iid.get(iid)
    check("B5: peta identitas __iid tersedia & konsisten",
          got == r, f"iid={iid} map={got} row={r}")
    win._go_tab("dev_gr")          # paksa re-render pivot
    pump(60, 10)
    win._go_tab("pivot")
    pump(200, 10)
    iid2 = str(name_t.model_().row_key(r))
    check("B5b: re-render → peta iid dibangun ulang (tak basi)",
          pv._rows_by_iid.get(iid2) == r,
          f"iid={iid2} map={pv._rows_by_iid.get(iid2)}")
    click_cell(name_t, r, 0, pump)
    pump(20)
    partner = main_t.currentIndex().row()
    check("B5c: pasangan dicocokkan via identitas (row_key sama)",
          partner == r
          and str(main_t.model_().row_key(partner)) == iid2,
          f"partner={partner}")

    # B6 — sinkronisasi SCROLL VERTIKAL lama tak tersentuh
    # (mock pivot pendek — bila seluruh baris muat tanpa scroll, vbar
    # tak bergerak: skip jujur, bukan gagal)
    if name_t.verticalScrollBar().maximum() > 0:
        name_t.verticalScrollBar().setValue(1)
        pump(12)
        check("B6: sinkronisasi scroll vertikal tetap berjalan",
              main_t.verticalScrollBar().value() == 1,
              f"main vbar={main_t.verticalScrollBar().value()}")
        name_t.verticalScrollBar().setValue(0)
        pump(4)
    else:
        skip("B6: sync scroll vertikal — pivot mock muat tanpa scroll "
             "(range vbar=0; sync diuji struktural di E6b)")


# ================================================================
# §C — P3: lifecycle popup Ctrl+F saat pindah tab / sub-tab
# ================================================================
def section_c(win, app, pump) -> None:
    print("\n[§C] P3 — Popup Ctrl+F saat pindah TAB: tutup bersih, "
          "Ctrl+F menyasar tabel tab aktif")

    # C1 — pindah TAB UTAMA: popup ditutup + highlight dibersihkan
    win._go_tab("dev_gr")
    pump(120, 10)
    dev = win._views["dev_gr"]
    ctrl_f(win, pump)
    popup1 = TableFindPopup._ACTIVE
    check("C0: Ctrl+F membuka popup tabel tab aktif",
          popup1 is not None)
    popup1._edit.setText("bumbu")   # dataset mock: deviasi GR = BUMBU PASTA KUAH
    wait_scan(popup1, app)
    dev_hl = dev._table.model_().find_highlight()[0]
    exp_c0 = expected_matches(dev._table, "bumbu")
    check("C0b: hasil pencarian deviasi di-highlight",
          len(popup1._matches) > 0 and len(dev_hl) > 0
          and len(popup1._matches) == exp_c0,
          f"matches={len(popup1._matches)}=={exp_c0} hl={len(dev_hl)}")

    win._go_tab("radar")
    pump(120, 10)
    check("C1: pindah tab → popup TERTUTUP (tak menempel di tab baru)",
          TableFindPopup._ACTIVE is None and not popup1.isVisible())
    check("C1b: highlight tabel tab LAMA dibersihkan",
          dev._table.model_().find_highlight()[0] == set())
    timers_idle = (not popup1._debounce.isActive()
                   and not popup1._chunk.isActive()
                   and not popup1._rescan.isActive())
    check("C1c: timer debounce/scan/rescan di-stop",
          timers_idle)
    check("C1d: query & state navigasi dibersihkan",
          popup1._query == "" and popup1._pos == -1)

    # C2 — Ctrl+F di tab BARU menyasar tabel TAB BARU
    ctrl_f(win, pump)
    popup2 = TableFindPopup._ACTIVE
    radar = win._views["radar"]
    check("C2: Ctrl+F di tab baru → popup menyasar tabel tab AKTIF",
          popup2 is not None and popup2 is not popup1
          and popup2._tables[0] is radar._table)
    check("C2b: popup LAMA tidak dihidupkan ulang",
          not popup1.isVisible())
    popup2.close()
    pump(6)

    # C3 — NOMINAL sub-tab: popup ditutup saat ganti sub-tab
    win._go_tab("nominal")
    pump(120, 10)
    nom = win._views["nominal"]
    ctrl_f(win, pump)
    popup3 = TableFindPopup._ACTIVE
    check("C3: Ctrl+F nominal (sub-tab 0 aktif) → menyasar tabel "
          "sub-tab AKTIF", popup3 is not None
          and popup3._tables[0] is nom._tbl1)
    nom._tabs.setCurrentIndex(1)      # pindah sub-tab
    pump(40, 10)
    check("C3b: pindah SUB-TAB nominal → popup ditutup bersih",
          TableFindPopup._ACTIVE is None and not popup3.isVisible())

    # C4 — Ctrl+F di sub-tab BARU menyasar tabelnya (bukan sub-tab lain)
    ctrl_f(win, pump)
    popup4 = TableFindPopup._ACTIVE
    check("C4: Ctrl+F sub-tab 'Tanpa Harga' → menyasar tabel sub-tab "
          "itu", popup4 is not None and popup4._tables[0] is nom._tbl2)
    popup4.close()
    pump(6)

    # C5 — PIVOT: Ctrl+F menyasar KEDUA panel
    win._go_tab("pivot")
    pump(200, 10)
    pv = win._views["pivot"]
    ctrl_f(win, pump)
    popup5 = TableFindPopup._ACTIVE
    tables5 = list(popup5._tables) if popup5 else []
    check("C5: Ctrl+F pivot → popup menyasar KEDUA panel",
          popup5 is not None and len(tables5) == 2
          and tables5[0] is pv._tbl_name
          and tables5[1] is pv._tbl_main)
    popup5._edit.setText("gula")
    wait_scan(popup5, app)
    check("C5b: pencarian gabungan dua pane menemukan match",
          len(popup5._matches) > 0,
          f"matches={len(popup5._matches)}")

    # C5c — pindah tab dari pivot: highlight KEDUA panel dibersihkan
    win._go_tab("followup")
    pump(100, 10)
    check("C5c: pindah tab dari pivot → popup tertutup & highlight "
          "KEDUA panel bersih",
          TableFindPopup._ACTIVE is None
          and pv._tbl_name.model_().find_highlight()[0] == set()
          and pv._tbl_main.model_().find_highlight()[0] == set())


# ================================================================
# §D — P4: konfirmasi Reload Config
# ================================================================
class _FakeQMB:
    """QMessageBox palsu — selalu non-blok; pilihan dikendalikan
    lewat atribut kelas ``choice`` ("reload" / lainnya)."""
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


def section_d(app, pump, tmpdir: Path) -> None:
    print("\n[§D] P4 — Reload Config: konfirmasi perubahan belum "
          "disimpan (dirty akurat, autosave tak dirty)")
    import src.ui_qt.views.config_view as cvmod

    ui_cfg = tmpdir / "ux45_config.json"
    cfg = {"RootPath": str(tmpdir) + os.sep,
           "Folders": {"RekapBerjalan": "1. DEVIASI WEEKLY",
                       "RekapLalu": "1.12 Rekap Mentah Bulan Lalu"},
           "Sheets": {}, "DeviasiBulananJumlah": 1,
           "SaldoSOSourceMode": "folder", "SaldoSORekapFile": "",
           "RestoHighlight": []}
    with open(ui_cfg, "w", encoding="utf-8") as f:
        import json
        json.dump(cfg, f, ensure_ascii=False, indent=2)

    orig_path = cvmod.config_path
    orig_info = cvmod.info_box
    orig_warn = cvmod.warn_box
    boxes: list[tuple] = []
    cvmod.config_path = lambda: ui_cfg
    cvmod.info_box = lambda *a, **k: boxes.append(("info", a))
    cvmod.warn_box = lambda *a, **k: boxes.append(("warn", a))
    import PySide6.QtWidgets as QTW
    orig_qmb = QTW.QMessageBox
    # konstanta enum asli utk fake (QMessageBox.Icon/ ButtonRole
    # dipakai oleh _on_reload_clicked)
    _FakeQMB.Icon = orig_qmb.Icon
    _FakeQMB.ButtonRole = orig_qmb.ButtonRole

    from src.config import Config
    from src.ui_qt.state import AppContext
    from src.ui_qt.views.config_view import ConfigViewQt

    try:
        ctx = AppContext(Config(str(ui_cfg)))
        cv = ConfigViewQt(ctx)
        pump(20)
        root_file = cfg["RootPath"]

        # D0 — baseline: form == file → TIDAK dirty
        check("D0: awal hidup — form bersih (tak ada konfirmasi "
              "palsu)", cv._config_dirty() is False)

        # D1 — reload saat BERSIH → TANPA dialog konfirmasi
        _FakeQMB.shown = []
        QTW.QMessageBox = _FakeQMB
        try:
            cv._on_reload_clicked()
        finally:
            QTW.QMessageBox = orig_qmb
        pump(10)
        check("D1: reload saat bersih → LANGSUNG muat ulang "
              "(tanpa dialog)", len(_FakeQMB.shown) == 0,
              f"dialogs={len(_FakeQMB.shown)}")
        check("D1b: form tetap terisi nilai file",
              cv._ed_root.text() == root_file)

        # D2 — dirty + BATAL → form TIDAK tersentuh
        cv._ed_root.setText("ZZZ_DIRTY_PATH")
        check("D2: edit RootPath → terdeteksi dirty",
              cv._config_dirty() is True)
        _FakeQMB.shown = []
        _FakeQMB.choice = "cancel"
        QTW.QMessageBox = _FakeQMB
        try:
            cv._on_reload_clicked()
        finally:
            QTW.QMessageBox = orig_qmb
        pump(10)
        shown = _FakeQMB.shown[0] if _FakeQMB.shown else None
        check("D2b: dialog konfirmasi MUNCUL saat dirty",
              len(_FakeQMB.shown) == 1)
        if shown:
            check("D2c: teks dialog = pesan wajib 'belum disimpan…'",
                  "belum disimpan" in shown.text
                  and "Muat ulang" in shown.text, shown.text[:60])
            check("D2d: tombol DEFAULT = Batal (aman)",
                  shown.default_text == "Batal",
                  f"default={shown.default_text!r}")
        check("D2e: Batal → perubahan form UTUH (tak dibuang)",
              cv._ed_root.text() == "ZZZ_DIRTY_PATH")

        # D3 — dirty + MUAT ULANG → buang perubahan, baca file
        _FakeQMB.shown = []
        _FakeQMB.choice = "reload"
        QTW.QMessageBox = _FakeQMB
        try:
            cv._on_reload_clicked()
        finally:
            QTW.QMessageBox = orig_qmb
        pump(10)
        check("D3: Muat Ulang → perubahan DIBUANG (nilai file "
              "kembali)", cv._ed_root.text() == root_file,
              f"root={cv._ed_root.text()!r}")
        check("D3b: setelah reload sukses → dirty kembali BERSIH",
              cv._config_dirty() is False)

        # D4 — field AUTOSAVE (kategori manual) TIDAK dianggap dirty
        # v3.23.49 — kontrak diperluas: komponen "narasi" (kartu
        # Narasi Export Follow Up — field menunggu 💾 Terapkan &
        # Simpan, pola resto_hl) kini ikut dirty-tracking; intent D4
        # tetap: autosave kategori TIDAK masuk snapshot.
        state_keys = set(cv._config_form_state().keys())
        check("D4: snapshot dirty HANYA field form (autosave kategori "
              "tak masuk)", state_keys == {
                  "root", "dev", "jumlah", "saldo_mode",
                  "saldo_file", "resto_hl", "narasi"},
              f"keys={state_keys}")
        ok_saved = cv._kategori_manual_save({"ZZUX45": "KATTEST"})
        pump(10)
        check("D4b: mutasi kategori manual tersimpan KE FILE (autosave)",
              ok_saved is True)
        check("D4c: mutasi autosave → form TETAP bersih (tak dirty)",
              cv._config_dirty() is False)
        cv._kategori_manual_save({}, removes=("ZZUX45",))
        pump(6)

        # D5 — resto highlight: edit → dirty; Terapkan & Simpan → bersih
        cv._ed_resto_hl.setText("MLGPAR")
        check("D5: edit teks resto → dirty (perubahan menunggu tombol)",
              cv._config_dirty() is True)
        cv._apply_resto_highlight()
        pump(10)
        check("D5b: Terapkan & Simpan resto → dirty BERSIH kembali",
              cv._config_dirty() is False)
        cv._ed_resto_hl.setText("")
        cv._apply_resto_highlight()
        pump(6)

        # D6 — file RUSAK → form TIDAK disentuh (validasi dulu)
        cv._ed_root.setText("ZZ_KEEPSAFE")
        cv._snapshot_form_clean()
        raw = ui_cfg.read_bytes()
        ui_cfg.write_bytes(b"NOT JSON {{{ broken")
        boxes.clear()
        _FakeQMB.shown = []
        QTW.QMessageBox = _FakeQMB
        try:
            cv._on_reload_clicked()
        finally:
            QTW.QMessageBox = orig_qmb
        pump(10)
        warn_shown = any(k == "warn" for k, _a in boxes)
        check("D6: config.json rusak → peringatan, form TIDAK "
              "diubah (tak setengah-update)",
              cv._ed_root.text() == "ZZ_KEEPSAFE" and warn_shown,
              f"root={cv._ed_root.text()!r} warn={warn_shown}")
        ui_cfg.write_bytes(raw)
        cv._ed_root.setText(root_file)
        cv._snapshot_form_clean()

        # D7 — Simpan Config sukses → baseline dirty diperbarui
        cv._ed_dev.setText("ZZDEV_FOLDER")
        check("D7: edit DeviasiBulananFolder → dirty",
              cv._config_dirty() is True)
        boxes.clear()
        cv._save()
        pump(10)
        check("D7b: simpan BERHASIL (info muncul)",
              any(k == "info" for k, _a in boxes))
        check("D7c: setelah simpan → dirty BERSIH (reload berikutnya "
              "tanpa konfirmasi palsu)", cv._config_dirty() is False)
        cv._ed_dev.setText("1.12 Rekap Mentah Bulan Lalu")
        cv._save()
        pump(6)
    finally:
        QTW.QMessageBox = orig_qmb
        cvmod.config_path = orig_path
        cvmod.info_box = orig_info
        cvmod.warn_box = orig_warn


# ================================================================
# §E — P5: layar penuh semua tab analisis
# ================================================================
def section_e(win, app, pump) -> None:
    print("\n[§E] P5 — Layar penuh: SEMUA tab analisis, objek asli "
          "reparent (state utuh), Escape/Kembali, idempoten")

    # E1 — tombol ⛶ ada di semua tab analisis
    for key in ("pivot", "dev_gr", "dev_pcs", "radar", "in_selisih",
                "nominal", "followup", "rincian"):
        btn = fs_button(win._views[key])
        check(f"E1: tombol ⛶ Layar Penuh ada di tab '{key}'",
              btn is not None)
    nom = win._views["nominal"]
    check("E1b: nominal — tombol di TIAP sub-tab (3)",
          len([b for b in nom.findChildren(QPushButton)
               if b.text().startswith("⛶")]) == 3)

    # E2 — deviasi: buka → objek ASLI pindah ke dialog (bukan klon)
    win._go_tab("dev_gr")
    pump(120, 10)
    dev = win._views["dev_gr"]
    t_dev = dev._table
    col0 = next((c for c in range(t_dev.model_().columnCount())
                 if not t_dev.isColumnHidden(c)), 0)
    # state awal yang TIDAK diubah auto-fit responsif (catatan: lebar &
    # visibilitas kolom memang DIREFIT desain saat viewport berubah —
    # perilaku identik ⛶ deviasi LAMA — bukan regresi)
    t_dev.setCurrentIndex(t_dev.model_().index(0, col0))
    t_dev.verticalScrollBar().setValue(1)
    pump(8)
    v_before = t_dev.verticalScrollBar().value()
    sel_before = t_dev.currentIndex()
    rows_before = t_dev.model_().rowCount()
    cols_before = t_dev.model_().columnCount()
    dev._toggle_fullscreen()      # jalur tombol lama (parity G3)
    pump(20)
    dlg = dev._fs_host.dialog()
    check("E2: dialog layar penuh terbuka (non-modal)",
          dlg is not None and not dlg.isModal())
    check("E2b: kontrak lama _fullscreen_dlg tetap terisi (parity)",
          dev._fullscreen_dlg is dlg)
    check("E2c: TABEL ASLI pindah ke dialog (objek sama, bukan "
          "duplikat)", t_dev.window() is dlg and dlg is not win)
    # E4 — Escape menutup & mengembalikan
    QTest.keyClick(dlg, Qt.Key.Key_Escape)
    pump(20)
    check("E4: Escape → dialog tertutup, tabel PULANG ke halaman asal",
          dev._fs_host.dialog() is None
          and t_dev.window() is win and t_dev.isVisible())
    # E3 — state tabel utuh pasca layar penuh (seleksi, scroll, data)
    check("E3: state utuh — seleksi, posisi scroll, data tabel "
          "bertahan",
          t_dev.currentIndex() == sel_before
          and t_dev.verticalScrollBar().value() == v_before
          and t_dev.model_().rowCount() == rows_before
          and t_dev.model_().columnCount() == cols_before,
          f"vbar={t_dev.verticalScrollBar().value()}=={v_before} "
          f"rows={t_dev.model_().rowCount()}=={rows_before}")

    # E5 — idempoten: toggle=tutup; open ganda tak menumpuk dialog
    dev._toggle_fullscreen()
    pump(16)
    d1 = dev._fs_host.dialog()
    dev._fs_host.open()          # open kedua → no-op
    pump(8)
    n_dlgs = len([d for d in win.findChildren(QDialog)
                  if d.windowTitle().endswith("Layar Penuh")
                  and d.isVisible()])
    check("E5: open ganda TIDAK menumpuk dialog (satu jendela)",
          d1 is not None and n_dlgs == 1, f"dialogs={n_dlgs}")
    dev._fs_host.toggle()        # toggle saat terbuka → tutup
    pump(16)
    check("E5b: toggle saat terbuka = TUTUP (idempoten)",
          dev._fs_host.dialog() is None)

    # E6 — pivot: KEDUA panel dalam SATU jendela, fitur tetap jalan
    win._go_tab("pivot")
    pump(200, 10)
    pv = win._views["pivot"]
    split, name_t, main_t = pv._split, pv._tbl_name, pv._tbl_main
    pv._fs_host.open()
    pump(20)
    dlg_p = pv._fs_host.dialog()
    check("E6: pivot fullscreen → KONTAINER kedua panel dalam SATU "
          "jendela", dlg_p is not None
          and split.window() is dlg_p
          and name_t.window() is dlg_p
          and main_t.window() is dlg_p)
    n = name_t.model_().rowCount()
    if n >= 1:
        # seleksi dua panel tetap hidup DI DALAM jendela
        click_cell(name_t, 0, 0, pump)
        pump(12)
        check("E6b: dalam jendela — sinkron seleksi dua panel TETAP "
              "berjalan",
              main_t.currentIndex().row() == 0,
              f"main row={main_t.currentIndex().row()}")
        # scroll-sync tetap hidup (pivot mock pendek → range 0 = skip
        # jujur; korespondensi baris tetap 1:1)
        if name_t.verticalScrollBar().maximum() > 0:
            name_t.verticalScrollBar().setValue(1)
            pump(8)
            check("E6c: dalam jendela — scroll-sync dua panel tetap "
                  "berjalan",
                  main_t.verticalScrollBar().value() == 1)
            name_t.verticalScrollBar().setValue(0)
            pump(4)
        else:
            skip("E6c: scroll-sync dalam jendela — pivot mock muat "
                 "tanpa scroll (vbar range 0)")
    QTest.keyClick(dlg_p, Qt.Key.Key_Escape)
    pump(20)
    check("E6d: keluar pivot fullscreen → splitter pulang, kedua "
          "panel utuh", pv._fs_host.dialog() is None
          and split.window() is win)

    # E7 — nominal: layar penuh tabel SUB-TAB AKTIF (bukan sub-tab lain)
    win._go_tab("nominal")
    pump(120, 10)
    nom = win._views["nominal"]
    nom._tabs.setCurrentIndex(0)
    pump(20)
    nom._fs_host.open()
    pump(16)
    dlg_n1 = nom._fs_host.dialog()
    check("E7: nominal sub-tab 'Per Resto' aktif → tabel SUB-TAB itu "
          "yang dibesarkan", dlg_n1 is not None
          and nom._tbl1.window() is dlg_n1)
    nom._fs_host.close()
    pump(12)
    nom._tabs.setCurrentIndex(1)
    pump(20)
    nom._fs_host.open()
    pump(16)
    dlg_n2 = nom._fs_host.dialog()
    check("E7b: ganti sub-tab 'Tanpa Harga' → tabel sub-tab BARU "
          "yang dibesarkan (bukan sub-tab lain)",
          dlg_n2 is not None and dlg_n2 is not dlg_n1
          and nom._tbl2.window() is dlg_n2
          and nom._tbl1.window() is win)
    check("E7c: judul jendela menyebut sub-tab aktif",
          "Tanpa Harga" in dlg_n2.windowTitle(),
          dlg_n2.windowTitle())
    nom._fs_host.close()
    pump(12)

    # E8 — radar, rekap selisih IN, follow up, rincian PO
    for key, label in (("radar", "Radar Anomali"),
                       ("in_selisih", "Rekap Selisih IN"),
                       ("followup", "Follow Up"),
                       ("rincian", "Rincian PO")):
        win._go_tab(key)
        pump(120, 10)
        view = win._views[key]
        t = view._table
        # catat keadaan awal (view bisa wajar menyembunyikan tabelnya —
        # mis. Follow Up kosong menampilkan EmptyState: tabel HIDDEN
        # sebelum & sesudah layar penuh = perilaku BENAR, bukan bug)
        was_visible = t.isVisible()
        view._fs_host.open()
        pump(14)
        dlg_v = view._fs_host.dialog()
        inside = dlg_v is not None and t.window() is dlg_v
        # tombol Kembali menutup & memulangkan
        btn_back = next(
            (b for b in (dlg_v.findChildren(QPushButton)
                         if dlg_v else [])
             if b.text().startswith("⤢")), None)
        if btn_back is not None:
            btn_back.click()
        else:
            view._fs_host.close()
        pump(14)
        back = (view._fs_host.dialog() is None
                and t.window() is win
                and (not was_visible or t.isVisible()))
        check(f"E8: '{label}' — buka & Kembali: objek asli pulang "
              f"(utuh: {'tampak' if was_visible else 'tersembunyi-sesuai-asal'})",
              inside and back)

    # E9 — popup Ctrl+F ↔ layar penuh interplay
    win._go_tab("dev_gr")
    pump(120, 10)
    dev = win._views["dev_gr"]
    t_dev = dev._table
    ctrl_f(win, pump)
    popup_a = TableFindPopup._ACTIVE
    if popup_a is None:
        # jendela aktif masih di dialog terakhir — pulangkan aktivasi
        # (production path _restore.activateWindow) lalu coba lagi
        win.activateWindow()
        ctrl_f(win, pump)
        popup_a = TableFindPopup._ACTIVE
    check("E9: popup aktif di tab deviasi (pra-fullscreen)",
          popup_a is not None)
    dev._fs_host.open()
    pump(16)
    dlg_f = dev._fs_host.dialog()
    check("E9b: masuk layar penuh → popup LAMA ditutup bersih",
          popup_a is None
          or (TableFindPopup._ACTIVE is None
              and not popup_a.isVisible()))
    # Ctrl+F DI DALAM jendela layar penuh (shortcut lokal dialog)
    QTest.keyClick(dlg_f, Qt.Key.Key_F,
                   Qt.KeyboardModifier.ControlModifier)
    pump(14)
    popup_b = TableFindPopup._ACTIVE
    check("E9c: Ctrl+F di dalam layar penuh → popup BARU menyasar "
          "tabel & ber-parent ke jendela layar penuh",
          popup_b is not None and popup_b._tables[0] is t_dev
          and popup_b.parentWidget() is dlg_f,
          f"parent_is_dlg={popup_b.parentWidget() is dlg_f if popup_b else None}")
    if popup_b is not None:
        popup_b._edit.setText("bumbu")
        wait_scan(popup_b, app)
        check("E9d: pencarian BEKERJA di dalam layar penuh",
              len(popup_b._matches) > 0, f"matches={len(popup_b._matches)}")
    QTest.keyClick(dlg_f, Qt.Key.Key_Escape)
    pump(20)
    check("E9e: keluar layar penuh → tabel pulang & popup tertutup",
          dev._fs_host.dialog() is None and t_dev.window() is win
          and TableFindPopup._ACTIVE is None)
    # Ctrl+F sesudah keluar: popup RE-USED tampak kembali di jendela
    # utama (re-attach — bukan terkubur di dialog tersembunyi)
    ctrl_f(win, pump)
    popup_c = TableFindPopup._ACTIVE
    check("E9f: Ctrl+F setelah keluar layar penuh → popup TAMPIL "
          "kembali di jendela utama (re-attach parent)",
          popup_c is not None and popup_c.isVisible()
          and popup_c.parentWidget() is win,
          f"visible={popup_c.isVisible() if popup_c else None} "
          f"parent_is_win={popup_c.parentWidget() is win if popup_c else None}")
    if popup_c is not None:
        popup_c.close()
        pump(6)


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
    print("  TEST UX DEEP FIX v3.23.45 (P1 Ctrl+F · P2 Pivot ·")
    print("  P3 lifecycle popup · P4 reload config · P5 layar penuh)")
    print("=" * 64)

    # §A — unit terisolasi (DataTable + QMainWindow host)
    section_a(app, pump)

    # §B..§E — MainWindow + dataset mock pipeline
    win = build_main_window(app, pump)
    if win is None:
        check("A-M: dataset mock terisi (append1)", False,
              "pipeline None")
        return _summary()
    check("M0: dataset mock terisi (append1)", True)

    try:
        section_b(win, app, pump)
        section_c(win, app, pump)
        with tempfile.TemporaryDirectory() as td:
            section_d(app, pump, Path(td))
        section_e(win, app, pump)
    finally:
        # bersih-bersih: popup + semua dialog layar penuh
        p = TableFindPopup._ACTIVE
        if p is not None:
            try:
                p.close()
            except RuntimeError:
                pass
        for v in win._views.values():
            host = getattr(v, "_fs_host", None)
            if host is not None and host.is_open():
                host.close()
        pump(10)
        win.close()
    return _summary()


if __name__ == "__main__":
    sys.exit(main())
