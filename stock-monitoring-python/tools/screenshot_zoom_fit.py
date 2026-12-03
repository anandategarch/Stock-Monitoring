"""tools/screenshot_zoom_fit.py — BUKTI VISUAL zoom 70% + fit-to-width
v3.23.7 (task §7: "Buktikan zoom 70% benar-benar berfungsi di screenshot.
Tambahkan screenshot artifact baru").

Matriks bukti (offscreen, dataset mock parity test_ui_qt):
- 10 TAB × (1366×768, 1024×768) × zoom 70% & 80% — state TERMUAT
  (target laptop utama task §3).
- 10 TAB × 1920×1080 × zoom 70% — state terpasang (desktop).
- ZOOM BUKTI LANJUT: tab representatif (pivot + deviasi GR + rekap IN)
  × 3 resolusi × zoom 70/80/100/120 — memperlihatkan proporsi ikon/
  padding/baris ikut diskalakan (task §6), bukan font saja.
- State KOSONG @1366×768 × zoom 70%.

Output: <out>/*.png + ringkasan jumlah shot (dipakai step CI
"Screenshot zoom-fit" → artifact ui-zoom-fit-v3.23.7).

Pemakaian:
  QT_QPA_PLATFORM=offscreen python tools/screenshot_zoom_fit.py \
      --out "$RUNNER_TEMP/ui-zoom-fit-v3.23.7"
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

try:  # glvnd vendor (parity test_ui_qt bootstrap)
    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()
except Exception:
    pass

from PySide6.QtWidgets import QApplication


def pump(app, ms: int) -> None:
    t0 = time.monotonic()
    while time.monotonic() - t0 < ms / 1000:
        app.processEvents()


def wait_until(app, cond, timeout: float = 120.0) -> bool:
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
        pump(app, 20)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(
        PROJECT_ROOT / "tools" / "zoom_fit_out"))
    args = ap.parse_args()

    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)

    from src.ui_qt.app import _TABS, MainWindow
    from src.ui_qt.theme import QSS

    app = QApplication(sys.argv[:1])
    app.setStyleSheet(QSS)

    tmpdir = Path(tempfile.mkdtemp(prefix="zoom_fit_shot_"))
    import src.ui.followup as _fu
    _fu._BASE = tmpdir
    import src.ui_qt.views.config_view as _cvmod
    _orig_cfg_path = _cvmod.config_path

    from src.main import run_pipeline
    from test_ui_qt import _build_mock_dataset
    cfg = _build_mock_dataset(tmpdir)
    _cvmod.config_path = lambda: cfg
    a1, po, ind, aud = run_pipeline(config_path=str(cfg), verbose=False)

    win = MainWindow()
    # v3.23.7 — startup 70% adalah default konstruktor; set_level hanya
    # menegaskan (bukti screenshot dimulai dari keadaan produksi nyata).
    assert win._zoom.pct() == 70, \
        f"startup zoom harus 70%, dapat {win._zoom.pct()}%"
    win.show()
    pump(app, 60)

    n_shots = 0

    def shot(name: str) -> None:
        nonlocal n_shots
        pm = win.grab()
        if pm.save(str(outdir / f"{name}.png"), "PNG"):
            n_shots += 1
        else:
            print(f"  ! gagal simpan {name}.png")

    def visit(label: str) -> None:
        win._go_tab(label)
        pump(app, 60)

    print("== matriks bukti v3.23.7 (zoom 70% + fit-to-width) ==")

    # ---- state TERMUAT: 10 tab × (1366, 1024) × zoom 70/80 ----------
    win.ctx.set_dataset(a1, po, ind, aud)
    wait_until(app, lambda: (
        not bool(getattr(win.ctx, "_deferred", None))
        and not any(getattr(v, "_busy", False)
                    for v in win._views.values())))
    for (w, h) in ((1366, 768), (1024, 768), (1920, 1080)):
        win.resize(w, h)
        pump(app, 50)
        zooms = (70, 80) if (w, h) != (1920, 1080) else (70,)
        for z in zooms:
            win._zoom.set_level(z)
            pump(app, 50)
            for _label, key in _TABS:
                visit(key)
                shot(f"loaded_{w}x{h}_z{z}_{key}")

    # ---- bukti proporsi zoom (task §6): tab representatif 4 zoom ----
    for (w, h) in ((1920, 1080), (1366, 768), (1024, 768)):
        win.resize(w, h)
        pump(app, 50)
        for z in (70, 80, 100, 120):
            win._zoom.set_level(z)
            pump(app, 50)
            for key in ("pivot", "dev_gr", "in_selisih"):
                visit(key)
                shot(f"zoomscale_{w}x{h}_z{z}_{key}")

    # ---- bukti label toolbar zoom (kontrol [−][70%][+][Reset]) -------
    win.resize(1366, 768)
    win._zoom.set_level(70)
    pump(app, 50)
    visit("proses")
    shot("zoom_toolbar_default_70")
    win._zoom.set_level(120)
    pump(app, 50)
    shot("zoom_toolbar_120")
    win._zoom.reset()
    pump(app, 50)
    shot("zoom_toolbar_reset_back_70")

    # ---- state KOSONG @1366 z70 ------------------------------------
    # (window baru tanpa dataset — kondisi cold-start nyata)
    win2 = MainWindow()
    win2.resize(1366, 768)
    win2.show()
    pump(app, 80)
    assert win2._zoom.pct() == 70
    for _label, key in _TABS:
        win2._go_tab(key)
        pump(app, 40)
        pm = win2.grab()
        if pm.save(str(outdir / f"empty_1366x768_z70_{key}.png"), "PNG"):
            n_shots += 1
    win2.close()
    pump(app, 40)

    _cvmod.config_path = _orig_cfg_path
    win.close()
    pump(app, 40)

    print(f"== SELESAI: {n_shots} screenshot → {outdir} ==")
    return 0 if n_shots > 0 else 1


if __name__ == "__main__":
    sys.exit(main())
