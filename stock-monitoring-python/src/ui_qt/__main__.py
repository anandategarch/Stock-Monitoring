"""__main__.py — entry ``python -m src.ui_qt`` (UI PySide6).

v3.22.0 — ENTRY PRODUKSI (finalisasi migrasi): MULAI.bat menjalankan
``pythonw -m src.ui_qt``; entry Tk ``python -m src.ui`` tetap hidup
HANYA sebagai referensi pengujian regresi (suite test_ui_redesign),
bukan jalur produksi.
"""
import os
import sys
import traceback
from datetime import datetime
from pathlib import Path

# v3.22.0 — CI headless fallback (mirror run_app.py; detail di sana).
if (os.environ.get("CI") and not os.environ.get("QT_QPA_PLATFORM")
        and sys.platform != "win32"):
    os.environ["QT_QPA_PLATFORM"] = "offscreen"


def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def _report_failure(kind: str, tb_text: str) -> None:
    """Crash log append ber-timestamp (pola run_app.py Tk)."""
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with open(_base_dir() / "crash.log", "a", encoding="utf-8") as f:
            f.write(f"\n===== [{stamp}] GAGAL {kind} (ui_qt) "
                    f"pid {os.getpid()} =====\n")
            f.write(tb_text if tb_text.endswith("\n") else tb_text + "\n")
    except OSError:
        pass


def _dialog_best_effort(tb_text: str) -> None:
    """Dialog error best-effort (Qt bila bisa; console bila tidak)."""
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox
        _app = QApplication.instance() or QApplication(sys.argv[:1])
        QMessageBox.critical(
            None, "Stock Monitoring (Qt) — Gagal",
            "Aplikasi gagal dijalankan. Detail ditulis ke crash.log:\n\n"
            f"{tb_text[-800:]}")
    except Exception:
        pass


def main() -> int:
    # v3.22.0-a — glvnd vendor bila sistem tak punya (lihat
    # _qtbootstrap.py) — SEBELUM import PySide6.
    try:
        from src.ui_qt._qtbootstrap import ensure_qt_system_libs
        ensure_qt_system_libs()
    except Exception:  # noqa: BLE001, S110 — bootstrap best-effort (detail modul)
        pass
    try:
        from src.ui_qt.app import main as app_main
    except Exception:
        tb = traceback.format_exc()
        print(tb, file=sys.stderr)
        _report_failure("IMPORT", tb)
        _dialog_best_effort(tb)
        return 1
    try:
        return app_main()
    except Exception:
        tb = traceback.format_exc()
        print(tb, file=sys.stderr)
        _report_failure("RUNTIME", tb)
        _dialog_best_effort(tb)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
