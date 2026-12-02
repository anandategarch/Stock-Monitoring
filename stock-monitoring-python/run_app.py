"""run_app.py — entry FROZEN PyInstaller + jalur dev alternatif (UI Qt).

v3.22.0 — FINALISASI MIGRASI PySide6: entry produksi kini menjalankan
``src.ui_qt.app.main`` (UI PySide6). UI Tk lama (``src.ui``) tetap hidup
sebagai referensi pengujian regresi — BUKAN jalur produksi (kontrak
quality-gate finalisasi: tidak ada entry produksi yang mengarah ke
src.ui).

Versi kanonik = src/version.py APP_VERSION + banner runtime (kontrak
§82f: file ini bebas literal pola-versi — ditengahi tes statis).

Kenapa ada file ini:
- Entry release ``python -m src.ui_qt`` memakai konteks PACKAGE (-m) —
  PyInstaller menganalisis SCRIPT top-level: entry langsung
  ``src/ui_qt/__main__.py`` membuat package ``src`` tak terlacak dari
  dir skrip. Entry di ROOT proyek ini meng-import ``src.ui_qt.app.main``
  → seluruh grafik import (pandas, openpyxl, python-calamine, pyxlsb,
  PySide6) terlacak penuh oleh Analysis.
- Proteksi kegagalan IMPORT tetap ada (paritas proteksi
  src/ui_qt/__main__.py): console exe = False (GUI) → traceback
  ditulis ke crash.log DI SAMPING .exe (app_base_dir frozen-aware) +
  dialog best-effort — exe tidak bisa mati senyap.
- Dialog best-effort memakai PySide6 QMessageBox (aplikasi Qt;
  tkinter TIDAK dibundel di EXE Qt — dialog Tk akan senyap gagal).
  Jalur ini stdlib-murni + Qt-lazy: hidup justru saat modul PROYEK
  gagal di-import; kegagalan dialog dilewati senyap (crash.log tetap).
- Proteksi runtime DI DALAM main() (excepthook src/ui_qt/app.py) tidak
  diduplikasi.
"""
import contextlib
import os
import sys
import traceback
from datetime import datetime
from pathlib import Path

# v3.22.0 — CI headless fallback: GitHub Actions runner (CI=true) tidak
# punya display/GUI stack nyata utk platform Qt default (xcb butuh
# libEGL/xkbcommon-x11 sistem). Smoke test gerbang CI hanya memverifikasi
# app HIDUP tanpa crash — platform offscreen tepat utk itu. Desktop user
# (CI tidak di-set) TIDAK tersentuh; QT_QPA_PLATFORM eksplisit dihormati.
if (os.environ.get("CI") and not os.environ.get("QT_QPA_PLATFORM")
        and sys.platform != "win32"):
    os.environ["QT_QPA_PLATFORM"] = "offscreen"


def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _report_import_failure(tb_text: str) -> None:
    # v3.15 — crash.log kini APPEND ber-timestamp (dulu "w" menimpa:
    # crash beruntun saling menimpa jejak). Stdlib-murni SENGAJA — jalur
    # ini justru hidup saat modul PROYEK (termasuk src.ui_qt.*)
    # gagal di-import; tidak boleh bergantung modul manapun.
    _stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(_base_dir() / "crash.log", "a", encoding="utf-8") as f:
        f.write(f"\n===== [{_stamp}] GAGAL IMPORT (launcher run_app.py — "
                f"UI Qt) pid {os.getpid()} =====\n")
        f.write(tb_text if tb_text.endswith("\n") else tb_text + "\n")
    # dialog best-effort (pola src/ui_qt/__main__.py): PySide6 bila bisa
    # — pelapor tak boleh menimpa error asli; kegagalan dialog dilewati
    # senyap (crash.log tetap ada).
    with contextlib.suppress(Exception):
        from PySide6.QtWidgets import QApplication, QMessageBox
        _app = QApplication.instance() or QApplication(sys.argv[:1])
        QMessageBox.critical(
            None, "Stock Monitoring — Gagal Memulai",
            "Terjadi error saat memuat modul aplikasi.\n\n"
            "Detail tersimpan di crash.log:\n" + tb_text[-600:])


if __name__ == "__main__":
    # v3.22.0-a — pastikan glvnd (libEGL dsb.) tersedia SEBELUM import
    # PySide6 (runner CI minimal tidak memilikinya — lihat
    # src/ui_qt/_qtbootstrap.py; desktop yang sudah punya tak tersentuh).
    try:
        from src.ui_qt._qtbootstrap import ensure_qt_system_libs
        ensure_qt_system_libs()
    except Exception:
        pass
    try:
        from src.ui_qt.app import main
    except Exception:
        _report_import_failure(traceback.format_exc())
        raise SystemExit(1)
    # v3.23.2 — DEEP AUDIT FIX: return value main() WAJIB jadi exit code.
    # Dulu `main()` polos — hasil smoke (0/1) dibuang → gerbang smoke
    # binary (build_exe._smoke_binary: ok = rc == 0) false-negative:
    # EXE rusak tetap "lulus". raise SystemExit(main()) memperbaiki gate.
    raise SystemExit(main())
