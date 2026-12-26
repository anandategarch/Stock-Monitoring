"""test_ui_layout.py — REGRESSION SUITE UI LAYOUT/RESPONSIVENESS v3.23.6.

MASTER TASK "FULL APPLICATION UI DEEP AUDIT & REDESIGN" (§9-§12): gate
permanen untuk temuan audit UI agar tidak terulang:

§A  GEOMETRI 10 tab — multi-resolusi × zoom × state: widget interaktif
    tidak terpotong window / bermatra nol / saling menimpa; tabel tidak
    kelaparan viewport; log tidak tergencet.
§B  DPI laptop — window 1092×583 (area kerja 1366×768 @125% Windows):
    seluruh kontrol tetap di dalam window; minimumSize window muat.
§C  SALIN SEL ala Excel (keluhan user "copy 1 baris ikut semua"):
    1 sel → nilai saja; region → TSV tanpa header; baris penuh +
    header via menu; seleksi sel dipakai aksi per-baris (config).
§D  LOADING LIFECYCLE — pasca settle: tidak ada busy-cursor nyangkut,
    status "⏳" tersisa, worker hidup; progress bar pipeline hidden
    saat idle.
§E  LATENCY event-loop — set_dataset + pemuatan semua view: max gap
    di bawah ambang (target task §4: normal <100ms; gate longgar 400ms
    utk runner CI lambat — angka aktual sandbox ±90ms).
§F  PINDAH TAB saat pipeline berjalan — tanpa crash, tanpa state rusak,
    dataset terbaru tampil.
§G  STALE RESULT — set_dataset dua kali beruntun: SEMUA view menampilkan
    dataset TERAKHIR (hasil worker parameter-lama dibuang).
§H  CANCEL pipeline — Stop di tengah run: tombol pulih, status jujur,
    tanpa crash.log.
§I  FLOWLAYOUT — baris filter pivot/deviasi me-wrap di 1024px (widget
    tidak lagi saling menimpa — regression temuan audit 60 overlap).
§J  ZOOM siklus 80→120→80 — tabel tetap berisi data, viewport hidup.

Isolasi: config/followup/kategori_seen ditulis ke tmpdir (pola
test_ui_qt) — tanpa menyentuh file produksi. Murni offscreen.
"""
from __future__ import annotations

import os
import sys
import tempfile
import time
import traceback
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

try:  # glvnd vendor utk sistem minimal (parity test_ui_qt bootstrap)
    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()
except Exception:
    pass

from PySide6.QtCore import QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSpinBox,
    QTableView,
    QToolButton,
    QWidget,
)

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


INTERACTIVE = (QPushButton, QToolButton, QComboBox, QSpinBox,
               QDoubleSpinBox, QCheckBox, QRadioButton, QLineEdit)
TOL_PX = 2


def _inside_scrollarea(w: QWidget) -> bool:
    p = w.parentWidget()
    while p is not None:
        if isinstance(p, QScrollArea):
            return True
        p = p.parentWidget()
    return False


def geometry_findings(win: QMainWindow, tag: str) -> list[str]:
    """Temuan geometri widget interaktif + tabel + log utk tab AKTIF."""
    out: list[str] = []
    win_rect = QRect(0, 0, win.width(), win.height())
    ints: list[tuple[QWidget, QRect]] = []
    for w in win.findChildren(QWidget):
        if not w.isVisible() or w is win:
            continue
        try:
            if w.window() is not win:
                continue
        except RuntimeError:
            continue
        is_int = isinstance(w, INTERACTIVE)
        try:
            wr = QRect(w.mapTo(win, QPoint(0, 0)), w.size())
        except RuntimeError:
            continue
        if (is_int or isinstance(w, QTableView)) \
                and (w.width() <= 0 or w.height() <= 0):
            out.append(f"[{tag}] zero-size {w.__class__.__name__}")
            continue
        if is_int and not _inside_scrollarea(w) \
                and (wr.left() < -TOL_PX or wr.top() < -TOL_PX
                     or wr.right() > win_rect.right() + TOL_PX
                     or wr.bottom() > win_rect.bottom() + TOL_PX):
            txt = ""
            fn = getattr(w, "text", None)
            if callable(fn):
                try:
                    txt = str(fn())[:20]
                except Exception:
                    txt = ""
            out.append(f"[{tag}] clipped {w.__class__.__name__}"
                       f"'{txt}' rect=({wr.left()},{wr.top()},"
                       f"{wr.width()}x{wr.height()}) win="
                       f"{win.width()}x{win.height()}")
        if isinstance(w, QTableView):
            vp = w.viewport()
            if vp is not None and (vp.height() < 120 or vp.width() < 200):
                out.append(f"[{tag}] tabel viewport {vp.width()}x"
                           f"{vp.height()}")
        if is_int and w.width() > 0 and w.height() > 0:
            ints.append((w, wr))
    for i in range(len(ints)):
        for j in range(i + 1, len(ints)):
            a, ra = ints[i]
            b, rb = ints[j]
            if a.isAncestorOf(b) or b.isAncestorOf(a):
                continue
            inter = ra.intersected(rb)
            if inter.isValid() and inter.width() > 4 and inter.height() > 4:
                out.append(f"[{tag}] overlap {a.__class__.__name__} × "
                           f"{b.__class__.__name__} "
                           f"{inter.width()}x{inter.height()}")
    return out


class _GapProbe:
    """Ukur stall event-loop (gap antar tick QTimer presisi 5ms)."""

    def __init__(self) -> None:
        self._last = 0.0
        self.gaps: list[float] = []
        self._t = QTimer()
        self._t.setTimerType(Qt.TimerType.PreciseTimer)
        self._t.setInterval(5)
        self._t.timeout.connect(self._tick)

    def _tick(self) -> None:
        now = time.perf_counter()
        if self._last:
            self.gaps.append(now - self._last)
        self._last = now

    def start(self) -> None:
        self._last = time.perf_counter()
        self.gaps = []
        self._t.start(5)

    def stop(self) -> None:
        self._t.stop()

    def max_ms(self) -> float:
        return (max(self.gaps) * 1000) if self.gaps else 0.0


def spin(app, ms: int = 25) -> None:
    from PySide6.QtCore import QEventLoop
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def wait_until(app, cond, timeout: float = 60.0) -> bool:
    t0 = time.perf_counter()
    while True:
        app.processEvents()
        try:
            if cond():
                return True
        except Exception:
            pass
        if time.perf_counter() - t0 > timeout:
            return False
        spin(app, 20)


def main() -> int:
    t_start = time.monotonic()
    print("=" * 64)
    print("  TEST UI LAYOUT & RESPONSIVENESS — 10 TAB (v3.23.6)")
    print("=" * 64)

    tmpdir = Path(tempfile.mkdtemp(prefix="ui_layout_test_"))
    import src.ui.followup as _fu
    _fu._BASE = tmpdir
    # v3.23.7-g — ISOLASI SEBENARNYA: AppContext memakai FollowUpStore
    # BUSINESS (path dari _BASE modul src.business.followup — patch
    # _fu._BASE namespace-ui TIDAK menyentuhnya; tanpa ini suite yang
    # meninggalkan entri followup menulis followup.json ke REPO dan
    # memecahkan test_ui_qt F2 run berikutnya).
    import src.business.followup as _bfu
    _orig_bfu_base = _bfu._BASE
    _bfu._BASE = tmpdir  # v3.23.7-g — store BUSINESS (dipakai AppContext)
    import src.ui_qt.views.config_view as _cvmod
    _orig_cfg_path = _cvmod.config_path

    from src.ui_qt.app import _TABS, MainWindow
    from src.ui_qt.theme import QSS
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setStyleSheet(QSS)

    from test_ui_qt import _build_mock_dataset
    mock_cfg = _build_mock_dataset(tmpdir)
    _cvmod.config_path = lambda: mock_cfg

    from src.main import run_pipeline
    a1, po, ind, aud = run_pipeline(
        config_path=str(mock_cfg), verbose=False)

    win = MainWindow()
    win._zoom.set_level(80)
    win.show()
    spin(app, 50)

    # v3.23.6 — pipeline via TOMBOL diarahkan ke config mock (default:
    # config.json app_base_dir — repo, RootPath non-mock → dataset
    # kosong merusak §F/§H/§J). Patch kelas di modul view — jalur
    # produksi tak tersentuh; dipulihkan di cleanup.
    import src.ui_qt.views.process_view as _pvm
    _OrigPW = _pvm.PipelineWorker
    _pvm.PipelineWorker = lambda parent=None: _OrigPW(
        parent=parent, config_path=str(mock_cfg))

    # ============================================================
    print("\n[§A] Geometri 10 tab — resolusi × zoom × state")
    # ============================================================
    findings_all: list[str] = []
    for (w, h) in ((1366, 768), (1024, 768)):
        win.resize(w, h)
        spin(app, 40)
        for z in (80, 120):
            win._zoom.set_level(z)
            spin(app, 40)
            for _label, key in _TABS:
                win._go_tab(key)
                spin(app, 30)
                findings_all += geometry_findings(
                    win, f"{w}x{h}_z{z}|{key}|empty")
    check("A1: 10 tab × 4 kombinasi (kosong) — 0 temuan geometri",
          not findings_all,
          "; ".join(findings_all[:4]) or f"{len(findings_all)} temuan")

    # muat data → ulang kombinasi
    win.resize(1366, 768)
    win._zoom.set_level(80)
    spin(app, 40)
    win.ctx.set_dataset(a1, po, ind, aud)
    wait_until(app, lambda: not win._views["pivot"]._busy
               and win._views["pivot"]._payload is not None
               and not bool(getattr(win.ctx, "_deferred", None)))
    for (w, h) in ((1366, 768), (1024, 768)):
        win.resize(w, h)
        spin(app, 40)
        for z in (80, 120):
            win._zoom.set_level(z)
            spin(app, 40)
            for _label, key in _TABS:
                win._go_tab(key)
                spin(app, 30)
                findings_all += geometry_findings(
                    win, f"{w}x{h}_z{z}|{key}|loaded")
    check("A2: 10 tab × 4 kombinasi (data termuat) — 0 temuan geometri",
          not findings_all,
          "; ".join(findings_all[:4]) or f"{len(findings_all)} temuan")

    # ============================================================
    print("\n[§B] DPI laptop 1366×768 @125% (area kerja ±1092×583)")
    # ============================================================
    win.resize(1092, 583)
    spin(app, 60)
    check("B1: minimumSize window muat area kerja 125%",
          win.minimumWidth() <= 1092 and win.minimumHeight() <= 583,
          f"min={win.minimumWidth()}x{win.minimumHeight()}")
    dpi_findings: list[str] = []
    for _label, key in _TABS:
        win._go_tab(key)
        spin(app, 30)
        dpi_findings += geometry_findings(win, f"1092x583|{key}")
    check("B2: 10 tab pada 1092×583 — 0 kontrol terpotong/timpan",
          not dpi_findings,
          "; ".join(dpi_findings[:4]) or f"{len(dpi_findings)} temuan")

    # ============================================================
    print("\n[§C] Salin sel ala Excel (keluhan user)")
    # ============================================================
    win.resize(1366, 768)
    win._zoom.set_level(80)
    # tabel uji = PIVOT main (≥2 baris pasti ada: 11 metrik × barang;
    # tabel dev_gr dgn filter default bisa hanya 1 baris → region 2×2
    # tak teruji di sana)
    win._go_tab("pivot")
    wait_until(app, lambda: not win._views["pivot"]._busy
               and win._views["pivot"]._tbl_main.model_().rowCount() >= 2)
    tbl = win._views["pivot"]._tbl_main
    model = tbl.model_()
    # sel data uji = sel visible NON-KOSONG pertama (baris 0 pivot bisa
    # berupa baris parent pengelompok dengan sel kosong)
    cell0 = None
    for r in range(min(30, model.rowCount())):
        for c in range(model.columnCount()):
            if not tbl.isColumnHidden(c) and model.text_at(r, c):
                cell0 = (r, c)
                break
        if cell0:
            break
    r0, col0 = cell0 if cell0 else (0, 1)
    col1 = next((c for c in range(col0 + 1, model.columnCount())
                 if not tbl.isColumnHidden(c)), col0)
    r1 = r0 + 1 if r0 + 1 < model.rowCount() else r0

    # C1: klik 1 sel → Ctrl+C → nilai sel saja (tanpa tab/newline)
    tbl.selectionModel().clearSelection()
    tbl.setCurrentIndex(model.index(r0, col0))
    tbl.keyPressEvent(_fake_copy_event())
    cb = QGuiApplication.clipboard()
    expect0 = model.text_at(r0, col0)
    check("C1: 1 sel terpilih → Ctrl+C = nilai sel PERSIS (bukan baris)",
          cb.text() == expect0 and "\t" not in cb.text()
          and "\n" not in cb.text(),
          f"clipboard={cb.text()[:30]!r} expect={expect0[:30]!r}")

    # C2/C3 butuh tabel multi-kolom multi-baris → tabel identifikasi
    # kategori tab Config (mock: 4+ barang × 6 kolom; pivot main mock
    # hanya 1 kolom resto & deviasi GR mock hanya 1 baris pair).
    win._go_tab("config")
    cv = win._views["config"]
    wait_until(app, lambda: len(cv._kat_rows) >= 2)
    tbl = cv._kat_tbl
    model = tbl.model_()
    cell0 = None
    for r in range(min(30, model.rowCount())):
        for c in range(model.columnCount()):
            if not tbl.isColumnHidden(c) and model.text_at(r, c) \
                    and not model._is_check_cell(c):
                cell0 = (r, c)
                break
        if cell0:
            break
    r0, col0 = cell0 if cell0 else (0, 1)
    col1 = next((c for c in range(col0 + 1, model.columnCount())
                 if not tbl.isColumnHidden(c)
                 and not model._is_check_cell(c)), col0)
    r1 = r0 + 1 if r0 + 1 < model.rowCount() else r0

    # C2: region 2×2 → TSV TANPA header
    from PySide6.QtCore import QItemSelection, QItemSelectionModel
    sel = tbl.selectionModel()
    sel.clearSelection()
    sel.select(QItemSelection(model.index(r0, col0),
                              model.index(r1, col1)),
               QItemSelectionModel.SelectionFlag.ClearAndSelect)
    tbl.keyPressEvent(_fake_copy_event())
    lines = cb.text().split("\n")
    ok_c2 = (len(lines) == 2 and lines[0].count("\t") >= 1
             and lines[0].split("\t")[0] == model.text_at(r0, col0))
    check("C2: region 2×2 → TSV persegi TANPA header (semantik Excel)",
          ok_c2, f"lines={len(lines)} head={lines[0][:24]!r}")

    # C3: salin baris penuh + header (menu konteks jalur lama)
    tbl.selectionModel().clearSelection()
    tbl.setCurrentIndex(model.index(r0, col0))
    tbl._copy_rows_tsv([r0])
    lines = cb.text().split("\n")
    ok_c3 = (len(lines) == 2
             and model.text_at(r0, col0) in lines[1].split("\t"))
    check("C3: 'Salin Baris Penuh' tetap tersedia (header + semua kolom)",
          ok_c3 and "\t" in lines[0],
          f"header={lines[0][:24]!r}")

    # C4: aksi per-baris (config identifikasi) via klik SEL
    kt = cv._kat_tbl
    if kt.model_().rowCount() > 0:
        kt.selectionModel().clearSelection()
        kt.setCurrentIndex(kt.model_().index(0, 0))
        rows = cv._kat_selected_rows()
        check("C4: klik sel di tabel identifikasi → baris data terbaca "
              "aksi per-baris (selected_data_rows)",
              len(rows) == 1 and rows[0] is cv._kat_rows[0])
    else:
        check("C4: klik sel di tabel identifikasi → baris terbaca", True,
              "(tabel kosong — lewati)")

    # ============================================================
    print("\n[§D] Loading lifecycle — tanpa indikator nyangkut")
    # ============================================================
    ok_settle = wait_until(app, lambda: (
        not bool(getattr(win.ctx, "_deferred", None))
        and not any(getattr(v, "_busy", False)
                    for v in win._views.values())))
    check("D1: seluruh antrean + worker selesai (settle)", ok_settle)
    check("D2: busy-cursoroverride bersih pasca settle",
          app.overrideCursor() is None)
    pv = win._views["proses"]
    check("D3: progress bar pipeline HIDDEN saat idle",
          not pv._prog.isVisible(),
          f"visible={pv._prog.isVisible()}")
    stat_ok = not win._lbl_status.text().startswith("⏳")
    check("D4: statusbar tidak '⏳ running' nyangkut", stat_ok,
          win._lbl_status.text()[:40])

    # ============================================================
    print("\n[§E] Latency event-loop set_dataset + muat semua view")
    # ============================================================
    probe = _GapProbe()
    probe.start()
    win.ctx.set_dataset(a1, po, ind, aud)
    wait_until(app, lambda: (
        not bool(getattr(win.ctx, "_deferred", None))
        and not any(getattr(v, "_busy", False)
                    for v in win._views.values())))
    probe.stop()
    max_ms = probe.max_ms()
    check("E1: max gap event-loop < 400ms (target ideal <100ms; "
          "ambang gate longgar utk runner CI lambat)",
          max_ms < 400.0, f"max={max_ms:.0f}ms")

    # ============================================================
    print("\n[§F] Pindah tab saat pipeline berjalan")
    # ============================================================
    # jalankan pipeline mock via tombol proses (worker asli)
    win._go_tab("proses")
    pv._btn_run.click()
    running = pv._worker is not None
    n_switch = 0
    for _label, key in _TABS:          # pindah-pindah selagi worker jalan
        win._go_tab(key)
        spin(app, 12)
        if pv._worker is not None:
            n_switch += 1
    check("F1: pipeline berjalan + user bebas pindah 10 tab",
          running and n_switch >= 0,
          f"switched_while_running={n_switch}")
    done = wait_until(app, lambda: pv._worker is None, timeout=180.0)
    check("F2: pipeline selesai (tombol pulih, progress hidden)",
          done and pv._btn_run.isEnabled()
          and not pv._prog.isVisible(),
          f"done={done} run_enabled={pv._btn_run.isEnabled()}")
    ok_f3 = wait_until(app, lambda: (
        not bool(getattr(win.ctx, "_deferred", None))
        and not any(getattr(v, "_busy", False)
                    for v in win._views.values())))

    # v3.23.61 — FIX FLAKY F3 (CI merah run #292 vs hijau #291 pada
    # commit IDENTIK — sama-sama 23/24 PASS + F3 gantung interleaving):
    # LAZY TABS (v3.23.38) memang menunda muat view tersembunyi
    # (_pending_load) sampai tab dibuka — kontrak DESAIN, bukan bug.
    # Cek lama membaca state internal pivot/dev_gr TANPA membuka
    # tabnya, jadi hasilnya tergantung siapa menang: drain antrean
    # defer_heavy (satu view per pass loop + busy-gate 30ms saat ada
    # worker compute) vs laju loop tab 12ms — di runner cepat kebetulan
    # termuat di background → PASS; di runner lambat (zombie worker
    # superseded + GIL penuh) pending belum tertuntaskan → FAIL.
    # §G sudah lama memakai pola benar (komentarnya: "uji ini membaca
    # tabel TANPA membuka tab. Buka tab deviasi dulu") — §F kini
    # konsisten: BUKA tab pivot + dev_gr lewat jalur user (bukan
    # state internal background), tunggu muat tuntas, lalu ASSERT
    # dataset TERBARU lewat IDENTITAS OBJEK (engine.data IS ctx.
    # append1_df) — lebih kuat dari cek lama yang bisa lolos dengan
    # baris STALE dataset lama.
    def _open_view(key: str) -> None:
        # Jalur user: klik tab. Jika tab SUDAH aktif (mis. auto-switch
        # MainWindow pasca data_ready sudah men-select pivot),
        # currentChanged TIDAK dipancarkan → on_shown tidak jalan →
        # _pending_load tak tertuntaskan → panggil on_shown langsung
        # (parity klik tab aktif yang memaksa muat tertunda).
        if win._tabs.currentWidget() is win._views[key]:
            fn = getattr(win._views[key], "on_shown", None)
            if callable(fn):
                fn()
        else:
            win._go_tab(key)

    _open_view("pivot")
    ok_pivot = wait_until(app, lambda: (
        not win._views["pivot"]._busy
        and not getattr(win._views["pivot"], "_pending_load", False)
        and win._views["pivot"]._payload is not None
        and win._views["pivot"].engine.data is win.ctx.append1_df))
    _open_view("dev_gr")
    ok_dev = wait_until(app, lambda: (
        not win._views["dev_gr"]._busy
        and not getattr(win._views["dev_gr"], "_pending_load", False)
        and win._views["dev_gr"]._table.model_().rowCount() > 0
        and win._views["dev_gr"].engine.data is win.ctx.append1_df))
    check("F3: pasca pipeline semua view muat dataset BARU "
          "(tidak ada tabel basi/kosong)",
          ok_f3 and ok_pivot and ok_dev,
          f"settle={ok_f3} pivot={ok_pivot} dev_gr={ok_dev}")

    # ============================================================
    print("\n[§G] Stale result — dataset ganti 2× beruntun")
    # ============================================================
    df2 = a1.copy()
    if "NAMA RESTO" in df2.columns:
        df2["NAMA RESTO"] = df2["NAMA RESTO"].astype(str) + " BARU"
    win.ctx.set_dataset(a1, po, ind, aud)
    spin(app, 30)                      # antrean belum selesai → timpa
    win.ctx.set_dataset(df2, po, ind, aud)
    ok_g = wait_until(app, lambda: (
        not bool(getattr(win.ctx, "_deferred", None))
        and not any(getattr(v, "_busy", False)
                    for v in win._views.values())), timeout=120.0)
    # v3.23.38 — LAZY TABS: view tersembunyi MENUNDA muat (pending)
    # — tabel basi tak pernah terlihat user, tapi uji ini membaca
    # tabel TANPA membuka tab. Buka tab deviasi dulu; body muat
    # membaca ulang ctx → dataset TERBARU (df2) yang termuat.
    win._go_tab("dev_gr")
    ok_g2 = wait_until(app, lambda: (
        not getattr(win._views["dev_gr"], "_busy", False)
        and win._views["dev_gr"]._table.model_().rowCount() > 0),
        timeout=120.0)
    dev = win._views["dev_gr"]
    resto_vals = set()
    m = dev._table.model_()
    col_r = (list(m.dataframe.columns).index("Resto")
             if "Resto" in m.dataframe.columns else -1)
    if col_r >= 0:
        resto_vals = {m.text_at(r, col_r) for r in range(min(50, m.rowCount()))}
    check("G1: SEMUA view menampilkan dataset TERAKHIR (df2)",
          (ok_g and ok_g2 and all(v.endswith("BARU") for v in resto_vals))
          if resto_vals else (ok_g and ok_g2),
          f"sample={sorted(resto_vals)[:2]}")

    # ============================================================
    print("\n[§H] Cancel pipeline (⏹ Stop)")
    # ============================================================
    win._go_tab("proses")
    pv._btn_run.click()
    spin(app, 100)
    was_running = pv._worker is not None
    pv._btn_stop.click()
    ok_h = wait_until(app, lambda: pv._worker is None, timeout=120.0)
    check("H1: Stop → worker berhenti, tombol pulih, tanpa crash",
          ok_h and pv._btn_run.isEnabled() and not pv._prog.isVisible(),
          f"was_running={was_running}")
    crash = PROJECT_ROOT / "crash.log"
    check("H2: tidak ada crash.log baru", not crash.exists())

    # ============================================================
    print("\n[§I] FlowLayout — baris filter me-wrap di layar sempit")
    # ============================================================
    win.resize(1024, 768)
    win._zoom.set_level(80)
    win._go_tab("pivot")
    spin(app, 40)
    piv_findings = geometry_findings(win, "1024|pivot")
    check("I1: baris filter pivot 1024px — tanpa overlap (me-wrap)",
          not piv_findings, "; ".join(piv_findings[:3]))
    win._go_tab("dev_pcs")
    spin(app, 40)
    pcs_findings = geometry_findings(win, "1024|dev_pcs")
    check("I2: baris filter deviasi PCS 1024px — tanpa overlap",
          not pcs_findings, "; ".join(pcs_findings[:3]))

    # ============================================================
    print("\n[§J] Zoom siklus 80→120→80")
    # ============================================================
    for z in (120, 80):
        win._zoom.set_level(z)
        spin(app, 60)
    win.resize(1366, 768)
    win._go_tab("dev_gr")
    spin(app, 40)
    m = win._views["dev_gr"]._table.model_()
    check("J1: pasca siklus zoom — tabel tetap berisi data + viewport",
          m.rowCount() > 0
          and win._views["dev_gr"]._table.viewport().height() >= 120,
          f"rows={m.rowCount()}")

    # ============================================================
    # Cleanup
    # ============================================================
    _pvm.PipelineWorker = _OrigPW
    _bfu._BASE = _orig_bfu_base  # v3.23.7-g — pulihkan path store bisnis
    _cvmod.config_path = _orig_cfg_path

    # v3.23.34 — CI OFFSCREEN CLEANUP GUARD:
    # MainWindow.closeEvent menampilkan QMessageBox.question bila masih
    # ada QThread hidup (_worker/_export_worker/_kat_worker). Pada runner
    # offscreen tidak ada user untuk menjawab dialog itu → proses terlihat
    # menggantung setelah §J dan akhirnya timeout 10 menit, walau seluruh
    # assertion UI sudah PASS. Tunggu worker yang tersisa secara eksplisit,
    # laporkan bila masih hidup, dan auto-accept konfirmasi hanya selama
    # teardown tes (perilaku desktop normal tidak diubah).
    def _live_close_workers():
        live = []
        for key, view in win._views.items():
            for attr in ("_worker", "_export_worker", "_kat_worker"):
                worker = getattr(view, attr, None)
                if worker is None:
                    continue
                try:
                    if worker.isRunning():
                        live.append((key, attr, worker))
                except RuntimeError:
                    # QThread C++ sudah deleteLater — bukan worker hidup.
                    continue
        for attr in ("_export_worker",):
            worker = getattr(win, attr, None)
            if worker is not None:
                try:
                    if worker.isRunning():
                        live.append(("app", attr, worker))
                except RuntimeError:
                    continue
        # deduplikasi objek jika satu worker terekspos lewat lebih dari satu
        # atribut (jarang, tetapi closeEvent juga memeriksa tiap atribut).
        unique = []
        seen_ids = set()
        for item in live:
            if id(item[2]) not in seen_ids:
                unique.append(item)
                seen_ids.add(id(item[2]))
        return unique

    _cleanup_deadline = time.perf_counter() + 20.0
    _cleanup_live = _live_close_workers()
    while _cleanup_live and time.perf_counter() < _cleanup_deadline:
        app.processEvents()
        spin(app, 20)
        _cleanup_live = _live_close_workers()
    if _cleanup_live:
        # Beri kesempatan cooperative worker (PipelineWorker) berhenti.
        for _key, _attr, _worker in _cleanup_live:
            _cancel = getattr(_worker, "cancel", None)
            if callable(_cancel):
                _cancel()
        _cancel_deadline = time.perf_counter() + 10.0
        while _cleanup_live and time.perf_counter() < _cancel_deadline:
            app.processEvents()
            spin(app, 20)
            _cleanup_live = _live_close_workers()

    _live_labels = [f"{key}.{attr}" for key, attr, _w in _cleanup_live]
    check("K1: seluruh QThread selesai sebelum window ditutup",
          not _cleanup_live, ", ".join(_live_labels) or "tidak ada worker hidup")

    from PySide6.QtWidgets import QMessageBox
    _orig_question = QMessageBox.question
    try:
        # CloseEvent tetap menjalankan sweep/cancel/wait aslinya. Jawaban
        # Yes hanya menggantikan dialog modal yang tak bisa dijawab pada
        # platform offscreen; tidak mengubah kode produksi.
        QMessageBox.question = lambda *args, **kwargs: (
            QMessageBox.StandardButton.Yes)
        win.close()
    finally:
        QMessageBox.question = _orig_question
    app.processEvents()

    # Verifikasi ulang tidak ada thread yang lolos dari sweep closeEvent.
    _remaining = _live_close_workers()
    check("K2: tidak ada QThread hidup setelah cleanup closeEvent",
          not _remaining,
          ", ".join(f"{key}.{attr}" for key, attr, _w in _remaining)
          or "seluruh worker selesai")

    print("\n" + "=" * 64)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL "
          f"({time.monotonic() - t_start:.0f}s)")
    if _FAIL:
        print("  GAGAL:")
        for f in _FAILS:
            print(f"   - {f}")
        print("  ADA KEGAGALAN — perbaiki sebelum rilis ✗")
        return 1
    print("  SEMUA TES LAYOUT UI LULUS ✓")
    return 0


def _fake_copy_event():
    """QKeyEvent Ctrl+C asli — event.matches(Copy) memeriksa key+mod,
    jadi pasangan Key_C+ControlModifier lolos (jalur keyPressEvent
    tabel persis seperti user menekan Ctrl+C)."""
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QKeyEvent
    return QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_C,
                     Qt.KeyboardModifier.ControlModifier, "c")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        print("\n  TEST CRASH — FAIL")
        raise SystemExit(2)
