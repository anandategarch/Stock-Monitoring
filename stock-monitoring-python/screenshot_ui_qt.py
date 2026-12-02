"""screenshot_ui_qt.py — SCREENSHOT 10 TAB UI PRODUKSI PySide6 (v3.23.0,
master task §8 UI/UX Quality Review): offscreen + QWidget.grab() per tab,
2 resolusi (1366×768 · 1920×1080) → docs/screenshots/*.png.

Perilaku:
1. QApplication offscreen + MainWindow (mock dataset — tanpa data bisnis).
2. Pipeline mock dijalankan (WorkerWorker sync) supaya tab terisi data —
   fallback: tanpa data (EmptyState) tetap difoto.
3. Tiap tab: _go_tab(key) → pump → win.grab() → save PNG.
4. Ringkasan resolusi → docs/screenshots/summary.md.

Pemakaian:
    QT_QPA_PLATFORM=offscreen python screenshot_ui_qt.py
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

try:
    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()
except Exception:  # noqa: S110 — bootstrap best-effort
    pass

OUT = PROJECT_ROOT / "docs" / "screenshots"
RESOS = [(1366, 768), (1920, 1080)]


def pump(app, n: int = 60, ms: int = 20) -> None:
    for _ in range(n):
        app.processEvents()
        time.sleep(ms / 1000)


def main() -> int:
    from PySide6.QtWidgets import QApplication

    from src.ui_qt.app import MainWindow, _TABS
    from src.ui_qt.theme import QSS

    app = QApplication(sys.argv[:1])
    app.setStyleSheet(QSS)

    # dataset mock (reuse generator test_ui_qt — tanpa data bisnis)
    from test_ui_qt import _build_mock_dataset
    from src.main import run_pipeline

    win = MainWindow()
    win._zoom.set_level(80)
    win.show()

    data_ok = False
    try:
        import tempfile
        with tempfile.TemporaryDirectory(prefix="shot_") as td:
            cfg = _build_mock_dataset(Path(td))
            app1, po, ind, aud = run_pipeline(
                config_path=str(cfg), verbose=False)
            if app1 is not None and len(app1):
                win.ctx.set_dataset(app1, po, ind, aud)
                data_ok = True
    except Exception as e:  # noqa: BLE001 — fallback empty-state
        print(f"  ! pipeline mock gagal ({e!r}) — foto empty-state saja")

    OUT.mkdir(parents=True, exist_ok=True)
    summary: list[str] = [
        "# Screenshot 10 Tab — UI PySide6 (offscreen)\n",
        f"Dataset mock: {'OK' if data_ok else 'EMPTY-STATE'} · "
        f"Zoom 80% (default)\n",
    ]
    for w, h in RESOS:
        win.resize(w, h)
        pump(app, 30)
        print(f"\n== {w}×{h} ==")
        summary += [f"\n## {w}×{h}\n", "| Tab | File |", "|---|---|"]
        for _label, key in _TABS:
            win._go_tab(key)
            pump(app, 40)
            fname = f"{w}x{h}_{key}.png"
            pm = win.grab()
            pm.save(str(OUT / fname), "PNG")
            print(f"  ✓ {fname} ({pm.width()}×{pm.height()})")
            summary.append(f"| {_label} | {fname} |")
        # maximized check (full window)
        win.showMaximized()
        pump(app, 40)
        pm = win.grab()
        fname = f"{w}x{h}_maximized.png"
        pm.save(str(OUT / fname), "PNG")
        print(f"  ✓ {fname}")
        summary.append(f"| Maximized | {fname} |")
        win.showNormal()
        pump(app, 20)

    (OUT / "summary.md").write_text("\n".join(summary) + "\n",
                                    encoding="utf-8")
    print(f"\n→ {OUT} ({summary.count(' | ')} gambar)")
    win.close()
    app.processEvents()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
