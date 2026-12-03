"""audit_ui_layout.py — DEEP AUDIT UI 10 TAB: geometri/clipping multi-resolusi
+ zoom, event-loop latency per tab, lifecycle loading, screenshot bukti.

v3.23.6 — MASTER TASK "FULL APPLICATION UI DEEP AUDIT & REDESIGN" (STAGE 1-2).
Tool ini adalah ALAT AUDIT (bukan test gate — gate ada di test_ui_layout.py):
menghasilkan report JSON + markdown + screenshot PNG untuk dianalisis manusia.

Yang diperiksa per (resolusi × zoom × state data) × 10 tab:
  GEOMETRI:
  - widget interaktif (tombol/combo/spin/checkbox/lineedit/toolbutton)
    terpotong batas window (toleransi 2px) — kecuali di dalam QScrollArea
    (wajar bisa discroll; scrollarea-nya yang harus visible);
  - widget interaktif visible bermatra nol (layout dipaksa);
  - QTableView/QTableWidget kehilangan viewport (height < 120px /
    width < 200px) — "tabel hanya menyisakan beberapa piksel";
  - QPlainTextEdit (konsol log) height < 100px;
  - overlap antar widget interaktif sibling (bukan ancestor-descendant);
  - status bar & toolbar masih terlihat.
  LATENCY (event-loop stall, bukan durasi worker):
  - max gap antar tick QTimer presisi 5 ms selama: set_dataset → render,
    dan on_shown tiap tab (target gap < 100 ms; stall > 200 ms dicatat).
  LIFECYCLE LOADING:
  - busy-cursor override nyangkut setelah pekerjaan selesai;
  - status "⏳ …" (running) tersisa setelah semua selesai;
  - worker masih hidup setelah selesai.

Pemakaian (dari stock-monitoring-python/):
    DISPLAY=:61 python tools/audit_ui_layout.py            # audit + shot
    python tools/audit_ui_layout.py --only-geometry        # tanpa pipeline
    python tools/audit_ui_layout.py --out /tmp/audit_out   # dir output lain
Dataset mock = generator test_ui_qt._build_mock_dataset (identik CI) +
opsi --big-rows N (append1 sintetis besar utk mode big-table >3000 baris).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

if not os.environ.get("DISPLAY"):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:  # glvnd vendor utk sistem minimal (parity test_ui_qt bootstrap)
    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()
except Exception:  # best-effort (setara suite lain)
    pass

from PySide6.QtCore import QObject, QPoint, QRect, Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSpinBox,
    QTableView,
    QTableWidget,
    QToolButton,
    QWidget,
)

_TAB_ORDER_LABEL = "config proses pivot dev_gr dev_pcs radar in_selisih nominal followup rincian"

INTERACTIVE = (QPushButton, QToolButton, QComboBox, QSpinBox,
               QDoubleSpinBox, QCheckBox, QRadioButton, QLineEdit)

TOL_PX = 2          # toleransi batas window
TBL_MIN_H = 120     # tabel di bawah ini = "kehilangan viewport"
TBL_MIN_W = 200
LOG_MIN_H = 100


def pump(app: QApplication, n: int = 40, ms: int = 20) -> None:
    """Proses event loop tanpa app.exec (pola screenshot_ui_qt)."""
    for _ in range(n):
        app.processEvents()
        time.sleep(ms / 1000.0 / n)


class LatencyProbe(QObject):
    """Ukur event-loop stall: gap antar tick QTimer presisi.

    QTimer hanya menembak saat event loop hidup — panggilan sinkron
    pemblokir di GUI thread terlihat sebagai gap besar pada tick
    berikutnya (inilah "stall" yang dirasakan user, bukan durasi worker).
    """

    def __init__(self, interval_ms: int = 5) -> None:
        super().__init__()
        self._interval = interval_ms
        self._last = 0.0
        self.gaps: list[float] = []
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self._tick)

    def _tick(self) -> None:
        now = time.perf_counter()
        if self._last:
            self.gaps.append(now - self._last)
        self._last = now

    def start(self) -> None:
        self.gaps = []
        self._last = time.perf_counter()
        self._timer.start(self._interval)

    def stop(self) -> None:
        self._timer.stop()

    def stats(self) -> dict:
        gs = sorted(self.gaps) or [0.0]
        n = len(gs)
        p99 = gs[min(n - 1, int(n * 0.99))]
        return {"n": n, "max_ms": round(gs[-1] * 1000, 1),
                "p99_ms": round(p99 * 1000, 1),
                "n_over_100ms": sum(1 for g in gs if g > 0.100),
                "n_over_200ms": sum(1 for g in gs if g > 0.200)}


def _inside_scrollarea(w: QWidget) -> bool:
    p = w.parentWidget()
    while p is not None:
        if isinstance(p, QScrollArea):
            return True
        p = p.parentWidget()
    return False


def audit_tab_geometry(win, tab_key: str, ctx_desc: str) -> list[dict]:
    """Semua cek geometri utk tab AKTIF → list temuan."""
    out: list[dict] = []
    win_rect = QRect(0, 0, win.width(), win.height())
    widgets = win.findChildren(QWidget)

    for w in widgets:
        if not w.isVisible() or w is win:
            continue
        try:
            top = w.window()
        except RuntimeError:
            continue  # widget C++ sudah mati (proxy)
        if top is not win:
            continue  # popup/menu terpisah bukan bagian window audit
        is_interactive = isinstance(w, INTERACTIVE)
        try:
            wr = QRect(w.mapTo(win, QPoint(0, 0)), w.size())
        except RuntimeError:
            continue
        # zero-size (layout dipaksa / widget di-remes > 0 tapi dapat 0)
        if (is_interactive or isinstance(w, (QTableView, QTableWidget,
                                              QPlainTextEdit))) \
                and (w.width() <= 0 or w.height() <= 0):
            out.append({"tab": tab_key, "ctx": ctx_desc,
                        "check": "zero_size",
                        "widget": w.objectName() or w.__class__.__name__,
                        "detail": f"{w.__class__.__name__} visible "
                                  f"{w.width()}x{w.height()}"})
            continue
        # clipping batas window — hanya widget non-scrollarea
        if is_interactive and not _inside_scrollarea(w) \
                and (wr.left() < -TOL_PX or wr.top() < -TOL_PX
                     or wr.right() > win_rect.right() + TOL_PX
                     or wr.bottom() > win_rect.bottom() + TOL_PX):
                out.append({
                    "tab": tab_key, "ctx": ctx_desc, "check": "clipped",
                    "widget": (w.objectName() or "") or w.__class__.__name__,
                    "detail": f"{w.__class__.__name__} '{_btn_text(w)}' "
                              f"rect=({wr.left()},{wr.top()},{wr.width()}x"
                              f"{wr.height()}) window={win.width()}x"
                              f"{win.height()}"})
        # tabel kehilangan viewport
        if isinstance(w, (QTableView, QTableWidget)) and w.isVisible():
            vp = w.viewport()
            if vp is not None and (vp.height() < TBL_MIN_H
                                   or vp.width() < TBL_MIN_W):
                out.append({"tab": tab_key, "ctx": ctx_desc,
                            "check": "table_viewport_starved",
                            "widget": w.objectName() or w.__class__.__name__,
                            "detail": f"viewport {vp.width()}x"
                                      f"{vp.height()} (min {TBL_MIN_W}x"
                                      f"{TBL_MIN_H})"})
        # konsol log kehilangan ruang
        if isinstance(w, QPlainTextEdit) and w.isVisible() \
                and w.objectName() == "log" and w.height() < LOG_MIN_H:
            out.append({"tab": tab_key, "ctx": ctx_desc,
                        "check": "log_starved",
                        "widget": "log",
                        "detail": f"height {w.height()} < {LOG_MIN_H}"})

    # overlap antar widget interaktif (bukan ancestor-descendant)
    ints: list[tuple[QWidget, QRect]] = []
    for w in widgets:
        if w.isVisible() and isinstance(w, INTERACTIVE) \
                and w.width() > 0 and w.height() > 0 and w.window() is win:
            try:
                ints.append((w, QRect(w.mapTo(win, QPoint(0, 0)), w.size())))
            except RuntimeError:
                continue
    for i in range(len(ints)):
        for j in range(i + 1, len(ints)):
            a, ra = ints[i]
            b, rb = ints[j]
            if a.isAncestorOf(b) or b.isAncestorOf(a):
                continue
            inter = ra.intersected(rb)
            if inter.isValid() and inter.width() > 4 and inter.height() > 4:
                out.append({"tab": tab_key, "ctx": ctx_desc,
                            "check": "overlap",
                            "widget": f"{_name(a)} × {_name(b)}",
                            "detail": f"intersect {inter.width()}x"
                                      f"{inter.height()}"})
    return out


def _name(w: QWidget) -> str:
    return (w.objectName() or "") + ":" + _btn_text(w) or \
        w.__class__.__name__


def _btn_text(w: QWidget) -> str:
    for attr in ("text",):
        fn = getattr(w, attr, None)
        if callable(fn):
            try:
                return str(fn())[:24]
            except Exception:
                pass
    return ""


def wait_settle(win, app, timeout: float = 120.0) -> None:
    """Tunggu antrean defer + seluruh worker view selesai (v3.23.6:
    slot data_ready kini DIFER + busy-gate — lifecycle check 'stuck'
    baru adil setelah semua pekerjaan benar-benar selesai)."""
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < timeout:
        app.processEvents()
        time.sleep(0.002)
        ctx = getattr(win, "ctx", None)
        queue_busy = bool(getattr(ctx, "_deferred", None))
        views_busy = any(getattr(v, "_busy", False)
                         for v in win._views.values())
        if not queue_busy and not views_busy:
            app.processEvents()
            time.sleep(0.05)
            if not any(getattr(v, "_busy", False)
                       for v in win._views.values()) \
                    and not bool(getattr(ctx, "_deferred", None)):
                return


def lifecycle_findings(win) -> list[dict]:
    """Cek indikator loading yang tak pernah selesai (setelah pump)."""
    out: list[dict] = []
    app = QApplication.instance()
    if app is not None and app.overrideCursor() is not None:
        out.append({"tab": "*", "ctx": "lifecycle", "check": "busy_cursor_stuck",
                    "widget": "QApplication.overrideCursor",
                    "detail": "override cursor masih aktif setelah selesai"})
    sb = win.statusBar()
    if sb is not None and sb.isVisible():
        txt = win._lbl_status.text() if hasattr(win, "_lbl_status") else ""
        if txt.startswith("⏳"):
            out.append({"tab": "*", "ctx": "lifecycle",
                        "check": "status_running_stuck",
                        "widget": "statusbar", "detail": f"status='{txt}'"})
    for key, view in win._views.items():
        for attr in ("_worker", "_export_worker"):
            w = getattr(view, attr, None)
            if w is None:
                continue
            try:
                if w.isRunning():
                    out.append({"tab": key, "ctx": "lifecycle",
                                "check": "worker_alive",
                                "widget": attr,
                                "detail": "worker masih berjalan"})
            except RuntimeError:
                pass
    return out


def build_big_append1(base_df, n_rows: int):
    """Append1 sintetis besar — KARDINALITAS REALISTIS (v3.23.6: resto
    TETAP seperti data dasar, duplikasi menggeser Tanggal 1..31; varian
    awal memberi suffix resto unik per salinan → 30.000 resto unik =
    kardinalitas groupby patologis yang TIDAK pernah ada di produksi
    (±100-200 resto) dan menstarvasi GIL main-thread → angka latency
    menyesatkan). Layout/latency mode big-table (>3000 baris), TANPA
    jalur pipeline."""
    import pandas as pd
    if base_df is None or base_df.empty:
        return None
    reps = max(1, n_rows // max(1, len(base_df)))
    parts = []
    for i in range(reps):
        d = base_df.copy()
        if "Tanggal" in d.columns:
            d["Tanggal"] = ((pd.to_numeric(d["Tanggal"], errors="coerce")
                             .fillna(1) + i) % 31) + 1
        parts.append(d)
    big = pd.concat(parts, ignore_index=True)
    return big.iloc[:n_rows].copy()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(PROJECT_ROOT / "tools" / "audit_out"))
    ap.add_argument("--only-geometry", action="store_true",
                    help="lewati pipeline mock (audit empty-state saja)")
    ap.add_argument("--big-rows", type=int, default=0,
                    help="tambah pass dataset besar sintetis (jumlah baris)")
    ap.add_argument("--resos", default="1920x1080,1366x768,1024x768")
    ap.add_argument("--zooms", default="70,80,100,120")  # v3.23.7: 70 = default startup
    ap.add_argument("--shots", action="store_true",
                    help="simpan screenshot PNG per tab (bukti)")
    args = ap.parse_args()

    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    shots = outdir / "shots"
    if args.shots:
        shots.mkdir(parents=True, exist_ok=True)

    from src.ui_qt.app import _TABS, MainWindow
    from src.ui_qt.theme import QSS

    app = QApplication(sys.argv[:1])
    app.setStyleSheet(QSS)

    import tempfile
    tmpdir = Path(tempfile.mkdtemp(prefix="ui_audit_"))
    # isolasi state app (parity test_ui_qt) — jangan tulis repo
    import src.ui.followup as _fu
    _fu._BASE = tmpdir
    import src.ui_qt.views.config_view as _cvmod
    _orig_cfg_path = _cvmod.config_path

    findings: list[dict] = []
    latency: list[dict] = []

    win = MainWindow()
    # v3.23.7 — baseline antar-fase = default startup 70% (dulu 80)
    win._zoom.set_level(70)
    win.show()

    resos = [tuple(int(x) for x in r.split("x")) for r in args.resos.split(",")]
    zooms = [int(z) for z in args.zooms.split(",")]

    # ---------------- state A: kosong ----------------
    states: list[tuple[str, str]] = [("empty", "A: kosong")]

    data_ok = False
    app1 = po = ind = aud = None
    if not args.only_geometry:
        try:
            from src.main import run_pipeline
            from test_ui_qt import _build_mock_dataset
            cfg = _build_mock_dataset(tmpdir)
            _cvmod.config_path = lambda: cfg
            app1, po, ind, aud = run_pipeline(
                config_path=str(cfg), verbose=False)
            data_ok = app1 is not None and len(app1) > 0
        except Exception as exc:  # audit lanjut empty-state
            print(f"  ! pipeline mock gagal: {exc!r}")
        if data_ok:
            states.append(("loaded", "C/E: mock kecil terpasang"))

    def visit_all(state_tag: str) -> None:
        # v3.23.6 — FIX: nama file shot DI-SANITASI (label 'C/E' lama
        # mengandung '/' → QPixmap.save menulis ke subdirektori tak-ada
        # → shot state termuat GAGAL SENYAP; hanya state kosong tersimpan)
        safe = "".join(ch if ch.isalnum() or ch in "-_=." else "_"
                       for ch in state_tag)
        for _label, key in _TABS:
            win._go_tab(key)
            pump(app, 40)
            ctxd = f"{state_tag}"
            findings.extend(audit_tab_geometry(win, key, ctxd))
            if args.shots:
                pm = win.grab()
                pm.save(str(shots / f"{safe}_{key}.png"), "PNG")

    def latency_pass(state_tag: str) -> None:
        probe = LatencyProbe()
        probe.start()
        t0 = time.perf_counter()
        dur: dict[str, float] = {}
        for _label, key in _TABS:
            win._go_tab(key)
            pump(app, 40)
            dur[key] = time.perf_counter() - t0
        total = time.perf_counter() - t0
        pump(app, 20)
        probe.stop()
        st = probe.stats()
        latency.append({"ctx": state_tag, "total_s": round(total, 2),
                        "per_tab_s": {k: round(v, 2) for k, v in dur.items()},
                        **st})

    for w, h in resos:
        win.resize(w, h)
        pump(app, 30)
        for z in zooms:
            win._zoom.set_level(z)
            pump(app, 30)
            tag = f"{w}x{h}_z{z}"
            for st_key, st_desc in states:
                visit_all(f"{tag}|{st_desc}")

    # set data → ukur stall set_dataset + render pertama tiap tab
    if data_ok:
        win.resize(1366, 768)
        win._zoom.set_level(70)
        pump(app, 30)
        probe = LatencyProbe()
        probe.start()
        t0 = time.perf_counter()
        win.ctx.set_dataset(app1, po, ind, aud)
        pump(app, 60)
        setdur = time.perf_counter() - t0
        for _label, key in _TABS:
            win._go_tab(key)
            pump(app, 60)
        probe.stop()
        st = probe.stats()
        latency.append({"ctx": "set_dataset+first-visit-all(1366x768,z80)",
                        "total_s": round(setdur, 2), **st})
        wait_settle(win, app)
        findings.extend(lifecycle_findings(win))
        # pass loaded penuh (semua reso×zoom)
        for w, h in resos:
            win.resize(w, h)
            pump(app, 30)
            for z in zooms:
                win._zoom.set_level(z)
                pump(app, 30)
                tag = f"{w}x{h}_z{z}"
                visit_all(f"{tag}|C/E: mock kecil terpasang")
        # kondisi F: gunakan filter (buka funnel utk kolom pertama tabel
        # tab deviasi GR) — popup adalah window terpisah; cukup pastikan
        # combo kategori terbuka (geometry) via cekclipping umum sudah
        # tercakup; di sini cukup latency-nya.
        latency_pass("loaded-settled(1366x768,z80)")

    # ---------------- dataset besar sintetis ----------------
    if data_ok and args.big_rows:
        big = build_big_append1(app1, args.big_rows)
        if big is not None:
            win.resize(1366, 768)
            win._zoom.set_level(70)
            pump(app, 30)
            # v3.23.6 — parity jalur PRODUKSI: PipelineWorker precompute
            # cache combo kategori (_katval_shared) DI THREAD WORKER
            # sebelum done → ukur perilaku yang sama di sini (tanpa ini
            # pass BIG mengukur jalur cache-miss yang di produksi tak
            # pernah terjadi pasca pipeline).
            try:
                from src.ui_qt.views.deviasi_view import _katval_shared
                _katval_shared(big)
            except Exception:
                pass
            probe = LatencyProbe()
            probe.start()
            t0 = time.perf_counter()
            win.ctx.set_dataset(big, po, ind, aud)
            pump(app, 120)
            setdur = time.perf_counter() - t0
            probe.stop()
            st = probe.stats()
            latency.append({
                "ctx": f"set_dataset BIG {args.big_rows} baris (1366x768,z80)",
                "total_s": round(setdur, 2), **st})
            wait_settle(win, app)
            findings.extend(lifecycle_findings(win))
            for _label, key in _TABS:
                win._go_tab(key)
                pump(app, 60)
            findings.extend(audit_tab_geometry(
                win, "ALL-after-big", f"big {args.big_rows}"))
            if args.shots:
                for _label, key in _TABS:
                    win._go_tab(key)
                    pump(app, 40)
                    pm = win.grab()
                    pm.save(str(shots / f"big_{key}.png"), "PNG")

    _cvmod.config_path = _orig_cfg_path
    win.close()
    app.processEvents()

    # ---------------- laporan ----------------
    by_check: dict[str, int] = {}
    for f in findings:
        by_check[f["check"]] = by_check.get(f["check"], 0) + 1
    report = {
        "meta": {
            "app": "Stock Monitoring UI Qt",
            "resos": [list(r) for r in resos],
            "zooms": zooms,
            "data": "mock" if data_ok else "empty-only",
            "big_rows": args.big_rows,
            "n_findings": len(findings),
        },
        "findings": findings,
        "findings_by_check": by_check,
        "latency": latency,
    }
    (outdir / "report.json").write_text(
        json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")

    lines = ["# UI Layout Audit — 10 tab\n",
             f"Temuan: {len(findings)} (per cek: {by_check})\n"]
    for lat in latency:
        lines.append(
            f"- LATENCY {lat['ctx']}: max {lat['max_ms']}ms · p99 "
            f"{lat['p99_ms']}ms · >100ms:{lat['n_over_100ms']} · "
            f">200ms:{lat['n_over_200ms']}")
    for f in findings:
        lines.append(f"- [{f['check']}] {f['tab']} @ {f['ctx']}: "
                     f"{f['widget']} — {f['detail']}")
    (outdir / "report.md").write_text("\n".join(lines) + "\n",
                                      encoding="utf-8")
    print("\n".join(lines[:80]))
    print(f"\n→ {outdir}/report.json (+ report.md"
          + (f", {len(list(shots.glob('*.png')))} shots" if args.shots else "")
          + ")")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
