"""probe_hf_menu_v32312.py — PROBE VERIFIKASI v3.23.12 (pasca-fix).

Keluhan user: "pada filter header coba cek kenapa tidak ada opsi pilih
hanya ini atau clear semua pilihan".

Pra-fix (bukti, lihat riwayat commit) 3 temuan TERKONFIRMASI pada
POPUP NYATA (_HeaderFilterMenu). Pasca-fix probe ini memverifikasi
perbaikannya:

  P0-A "Hanya Ini" kini hidup dari SOROTAN item — dulu hanya aktif
       bila query search TIDAK kosong (item di-highlight pun tombol
       tetap abu-abu — user tak bisa filter-hanya-ini tanpa search).

  P0-B Tombol "☐ Kosongkan" BARU — dulu baris aksi hanya Pilih Semua
       / Hanya Ini / Selesai; menyaring 1 nilai dari N = uncheck
       manual N-1 kali (popup bisa ratusan nilai).

  P1-C State seleksi-kosong ([] = filter aktif 0 nilai → tabel 0
       baris) kini TAMPIL ASLI (0 tercentang) saat popup dibuka ulang
       — dulu ``state or []`` menyatukan None/[] → popup menampilkan
       SEMUA tercentang padahal tabel 0 baris (popup bohong).

Pemakaian:
    DISPLAY=:61 python tools/probe_hf_menu_v32312.py   # exit 0 = fix terverifikasi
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
    from PySide6.QtWidgets import QApplication, QPushButton
    QApplication.instance() or QApplication(sys.argv[:1])

    import src.ui.followup as _fu
    _fu._BASE = Path(tempfile.gettempdir()) / "probe_hf_v32312_fu"
    if _fu._BASE.exists():
        shutil.rmtree(_fu._BASE, ignore_errors=True)
    _fu._BASE.mkdir(parents=True, exist_ok=True)

    print("=" * 66)
    print("  PROBE VERIFIKASI v3.23.12 — 'Hanya Ini' / 'Kosongkan'")
    print("=" * 66)

    from benchmarks import synth_data as sd
    df, _n = sd.make_big_append1(12, 20)
    restos = sorted(df["NAMA RESTO"].unique())
    names = ["R-ALPHA", "R-BETA", "R-GAMMA", "R-DELTA",
             "CAFÉ Ünïcödé", "  PADDED  ", "007", "restoLower"]
    for i, nm in enumerate(names):
        df.loc[df["NAMA RESTO"] == restos[i], "NAMA RESTO"] = nm
    df.loc[df["NAMA RESTO"] == "R-ALPHA", "SATUAN"] = "PCS"
    df.loc[df["NAMA RESTO"] == "R-BETA", "SATUAN"] = "BOTOL"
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
    ok = wait_settled(dev)
    check("render awal selesai", ok,
          f"GR={len(dev._table.model_().dataframe)} baris")

    from PySide6.QtCore import Qt

    from src.ui_qt.widgets import _HeaderFilterMenu

    def col_idx(name: str) -> int:
        return list(dev._table.model_().dataframe.columns).index(name)

    def menu_of(name: str) -> _HeaderFilterMenu:
        m = _HeaderFilterMenu(dev._table, col_idx(name))
        m.show()
        pump(20)
        return m

    def n_checked(m) -> int:
        n = 0
        for i in range(m._list.count()):
            if m._list.item(i).checkState() == Qt.CheckState.Checked:
                n += 1
        return n

    def n_rows() -> int:
        return len(dev._table.model_().dataframe)

    # ==============================================================
    # P0-A — "Hanya Ini" mati walau item di-highlight
    # ==============================================================
    print("\n[P0-A] Tombol 'Hanya Ini' tanpa search:")
    m = menu_of("Resto")
    m._list.setCurrentRow(0)          # user KLIK item pertama (highlight)
    pump(20)
    only_no_search = m._b_only.isEnabled()
    check("[FIX P0-A] 'Hanya Ini' AKTIF saat item di-highlight (tanpa search)",
          only_no_search, f"enabled={only_no_search}")
    # sanity: tanpa sorotan & tanpa search → tombol mati (tak ada target)
    m._list.setCurrentRow(-1)
    pump(20)
    check("[FIX P0-A] tanpa sorotan & tanpa search → tombol mati (wajar)",
          not m._b_only.isEnabled())
    m._list.setCurrentRow(0)
    n_items = m._list.count()
    m.close()
    m.deleteLater()
    pump(20)

    # ==============================================================
    # P0-B — tidak ada tombol clear-semua
    # ==============================================================
    print("\n[P0-B] Inventaris tombol baris aksi:")
    m = menu_of("Resto")
    btns = [b.text() for b in m.findChildren(QPushButton)]
    has_clear = any(("kosong" in t.lower()) or ("hapus" in t.lower())
                    or ("clear" in t.lower()) for t in btns)
    check("[FIX P0-B] Ada tombol 'Kosongkan' (clear semua centang)",
          has_clear, f"tombol={btns}")
    check("Konteks: N nilai unik kini 1 klik Kosongkan (dulu N-1 uncheck)",
          n_items >= 5, f"{n_items} nilai")
    m.close()
    m.deleteLater()
    pump(20)

    # ==============================================================
    # P1-C — state seleksi-kosong hilang saat dibuka ulang
    # ==============================================================
    print("\n[P1-C] State seleksi-kosong (filter aktif 0 nilai):")
    dev._on_header_filter("Resto", [])     # seleksi kosong → 0 baris
    ok = wait_settled(dev)
    check("apply seleksi kosong → tabel 0 baris (kontrak v3.23.9)",
          ok and n_rows() == 0, f"baris={n_rows()}")
    m = menu_of("Resto")
    nc = n_checked(m)
    check("[FIX P1-C] Popup menampilkan state ASLI (0 item tercentang)",
          nc == 0, f"tercentang={nc}/{m._list.count()}")
    m.close()
    m.deleteLater()
    pump(20)

    # bersihkan state utk harness lain
    dev._reset_filter()
    wait_settled(dev)

    print("\n" + "=" * 66)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL")
    print("  (semua PASS = fix v3.23.12 terverifikasi)")
    print("=" * 66)
    return 0 if _FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
