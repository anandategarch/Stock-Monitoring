"""shot_hf_v32312.py — bukti visual popup filter v3.2312 (lokal, tidak
di-commit): tombol 'Pilih Semua · Kosongkan · Hanya Ini' + 'Selesai'.
 Jalur klik nyata: funnel header kolom Resto (mouseReleaseEvent).
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import shutil
import tempfile
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

try:
    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()
except Exception:
    pass

import pandas as pd


def main() -> int:
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication(sys.argv[:1])

    import src.ui.followup as _fu
    _fu._BASE = Path(tempfile.gettempdir()) / "shot_hf_v32312_fu"
    if _fu._BASE.exists():
        shutil.rmtree(_fu._BASE, ignore_errors=True)
    _fu._BASE.mkdir(parents=True, exist_ok=True)

    from benchmarks import synth_data as sd
    df, _n = sd.make_big_append1(12, 20)
    restos = sorted(df["NAMA RESTO"].unique())
    for i, nm in enumerate(["R-ALPHA", "R-BETA", "R-GAMMA", "R-DELTA",
                            "CAFÉ Ünïcödé 東京", "  PADDED  ", "007",
                            "restoLower"]):
        df.loc[df["NAMA RESTO"] == restos[i], "NAMA RESTO"] = nm
    df.loc[df["NAMA RESTO"] == "R-ALPHA", "SATUAN"] = "PCS"
    df.loc[df["NAMA RESTO"] == "R-GAMMA", "SATUAN"] = "GR "

    from src.ui_qt.app import MainWindow
    win = MainWindow()
    win.show()
    win.resize(1366, 800)

    def pump(ms: int = 15) -> None:
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def wait_settled(dev, timeout: float = 120.0) -> bool:
        t0 = time.perf_counter()
        while (dev._busy or getattr(dev, "_pending", False)
               or bool(getattr(win.ctx, "_deferred", None))):
            pump(15)
            if time.perf_counter() - t0 > timeout:
                return False
        pump(30)
        return not dev._busy and not getattr(dev, "_pending", False)

    win.ctx.set_dataset(df, pd.DataFrame(), pd.DataFrame(), None)
    dev = win._views["dev_gr"]
    wait_settled(dev)
    tabs = win._tabs
    for i in range(tabs.count()):
        if tabs.widget(i) is dev:
            tabs.setCurrentIndex(i)
            break
    pump(150)
    wait_settled(dev)

    out = Path("/tmp/shots_v32312")
    out.mkdir(exist_ok=True)

    # 1 — popup via jalur klik nyata funnel header kolom Resto
    dev._table._open_hf_menu(col := list(
        dev._table.model_().dataframe.columns).index("Resto"))
    pump(120)
    m = dev._table._hf_active_menu
    m._list.setCurrentRow(2)      # sorot item → 'Hanya Ini' hidup
    pump(60)
    m.grab().save(str(out / "01_popup_actions.png"))

    # 2 — klik 'Hanya Ini' (tanpa search) → tabel tersaring
    m._only_this()
    pump(250)
    wait_settled(dev)
    win.grab().save(str(out / "02_after_hanya_ini_filtered.png"))
    m.close()
    pump(60)

    # 3 — buka ulang: hanya nilai terpilih tercentang + tombol Kosongkan
    dev._table._open_hf_menu(col)
    pump(120)
    dev._table._hf_active_menu.grab().save(
        str(out / "03_reopen_state_honest.png"))
    dev._table._hf_active_menu.close()
    pump(60)
    dev._reset_filter()
    wait_settled(dev)

    for f in sorted(out.glob("*.png")):
        print(f"OK {f} ({f.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
