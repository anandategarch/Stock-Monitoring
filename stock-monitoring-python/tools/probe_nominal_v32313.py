"""probe_nominal_v32313.py — PROBE VERIFIKASI v3.23.13.

Keluhan user: "pada tab devaisi gr dan deviasi pcs kolom nominal
secara default muncul juga ya".

Dugaan akar masalah: ``Nominal`` adalah kandidat PERTAMA
``narrow_hide`` di DeviasiViewQt → pada lebar layar umum laptop
(1366 / scaling 125% = efektif ~1536 / window tak dimaksimalkan)
loop sembunyikan-sekunder fit responsif menyembunyikan Nominal
SEBAGAI YANG PERTAMA → user melihat kolom Nominal hilang "default".

Probe ini memverifikasi PADA TABEL NYATA (MainWindow + dataset
sintetis multi-resto, parity test_filter_actions_v32312 §A):

  G* Deviasi GR  : kolom Nominal TAMPIL (tidak tersembunyi) pada
                   lebar 1366 dan 900 — pra-fix diharapkan GAGAL.
  P* Deviasi PCS : idem — pra-fix diharapkan GAGAL.
  C* KONTRAK LAMA yang TIDAK BOLEH rusak oleh fix:
      C1 'Dev. Bulan Lalu' tetap default-hidden (v3.23.10);
      C2 perilaku responsif tetap hidup (auto-hide masih terjadi
          di 900 — kini menyasar Sistem/Satuan, bukan Nominal);
      C3 kolom prioritas tidak pernah auto-hidden.

Pemakaian:
    DISPLAY=:61 python tools/probe_nominal_v32313.py
    # exit 0 = fix terverifikasi (pra-fix: exit = jumlah FAIL)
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

_PASS = 0
_FAIL = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global _PASS, _FAIL
    mark = "PASS" if ok else "FAIL"
    print(f"  [{mark}] {name}" + (f" — {detail}" if detail else ""))
    if ok:
        _PASS += 1
    else:
        _FAIL += 1


def main() -> int:
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication(sys.argv[:1])

    import src.ui.followup as _fu
    _fu._BASE = Path(tempfile.gettempdir()) / "probe_nominal_v32313_fu"
    if _fu._BASE.exists():
        shutil.rmtree(_fu._BASE, ignore_errors=True)
    _fu._BASE.mkdir(parents=True, exist_ok=True)

    print("=" * 66)
    print("  PROBE NOMINAL DEFAULT v3.23.13 — Deviasi GR/PCS")
    print("=" * 66)

    from benchmarks import synth_data as sd
    df, _n_pairs = sd.make_big_append1(12, 20)
    # make_big_append1 = semua SATUAN 'GR' → setengah resto dijadikan
    # 'PCS' supaya tab Deviasi PCS juga ber-baris (keluhan user
    # menyebut KEDUA tab: "deviasi gr dan deviasi pcs").
    for r in sorted(df["NAMA RESTO"].unique())[:6]:
        df.loc[df["NAMA RESTO"] == r, "SATUAN"] = "PCS"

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
    tabs = win._tabs

    def activate(key: str):
        dev = win._views[key]
        for i in range(tabs.count()):
            if tabs.widget(i) is dev:
                tabs.setCurrentIndex(i)
                break
        pump(100)
        wait_settled(dev)
        return dev

    def col_hidden(dev, name: str) -> bool | None:
        cols = list(dev._table.model_().dataframe.columns)
        if name not in cols:
            return None
        return dev._table.isColumnHidden(cols.index(name))

    def probe_view(key: str, label: str) -> None:
        dev = activate(key)
        check(f"{label} render selesai (ada baris)",
              len(dev._table.model_().dataframe) > 0)

        # --- lebar laptop umum 1366 ---------------------------------
        nom = col_hidden(dev, "Nominal")
        check(f"{label}@1366 kolom Nominal TAMPIL default", nom is False,
              f"isColumnHidden={nom} · auto_hidden="
              f"{dev._table.auto_hidden_columns()} · narrow_hide="
              f"{dev._table._narrow_hide}")

        # --- stress lebar sempit 900 --------------------------------
        win.resize(900, 700)
        pump(150)
        wait_settled(dev)
        nom9 = col_hidden(dev, "Nominal")
        auto9 = dev._table.auto_hidden_columns()
        check(f"{label}@900 kolom Nominal TETAP tampil (bukan kandidat "
              f"auto-hide)", nom9 is False,
              f"isColumnHidden={nom9} · auto_hidden={auto9}")

        # C1 — kontrak v3.23.10: Dev. Bulan Lalu default-hidden
        dh = dev._table.default_hidden_columns()
        check(f"{label}@900 C1 'Dev. Bulan Lalu' tetap default-hidden "
              f"(kontrak v3.23.10)", dh == ["Dev. Bulan Lalu"],
              f"default_hidden={dh}")

        # C2 — kontrak responsif: auto-hide MASIH bekerja di sempit
        # (menyasar kandidat sekunder; bukan berarti fit mati)
        check(f"{label}@900 C2 auto-hide responsif tetap hidup "
              f"(ada kolom sekunder disembunyikan)",
              len(auto9) >= 1, f"auto_hidden={auto9}")

        # C3 — kontrak v3.23.9: kolom prioritas tak pernah auto-hidden
        prio = set(dev._table._priority_cols)
        check(f"{label}@900 C3 kolom prioritas tak pernah disembunyikan",
              not (prio & set(auto9)),
              f"tabrakan={sorted(prio & set(auto9))}")

        # kembali ke lebar standar utk view berikutnya
        win.resize(1366, 800)
        pump(120)
        wait_settled(dev)

    print("\n[1] Deviasi GR:")
    probe_view("dev_gr", "GR")
    print("\n[2] Deviasi PCS:")
    probe_view("dev_pcs", "PCS")

    print("\n" + "=" * 66)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL")
    print("=" * 66)
    win.close()
    return _FAIL


if __name__ == "__main__":
    sys.exit(main())
