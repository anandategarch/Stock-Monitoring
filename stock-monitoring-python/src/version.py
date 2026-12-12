"""version.py — APP_TITLE + APP_VERSION: SUMBER TUNGGAL versi aplikasi.

v3.22.0 — dipisah dari src/ui/app.py (era v3.15: versi kanonik di app.py
Tk): PyInstaller version-stamping (stock-monitoring.spec), banner
pipeline (src/main.py), dan UI PySide6 (src/ui_qt/shared.py) kini membaca
versi dari modul NETRAL ini TANPA mengimpor modul UI Tkinter — langkah
decoupling P1 (target: UI Qt tak mengimpor widget Tk utk fungsi bisnis).
src/ui/app.py me-RE-EXPORT konstanta ini supaya pemanggil lama
(``from src.ui.app import APP_VERSION`` — test_ui_redesign §6a-07,
screenshot_ui) tetap hidup tanpa perubahan.

Kontrak sinkron (test_ui_redesign §1): APP_VERSION WAJIB = entri teratas
``## vX.Y.Z`` CHANGELOG.md.
"""

APP_TITLE = "Stock Monitoring"

APP_VERSION = "3.23.39"  # v3.23.39 — CI FIX (2a-03): statusbar badge anti-clip lintas font-metrics — pady tetap mengunci kavitas 18px (margin 0px vs reqheight font(9)); substitusi "times" di runner bergeser (image update) → linespace ≥15px → reqh 19>18 → badge ter-clip 1px (deterministik 2×). Kini fill="y": label mengisi kavitas penuh 32px — robust fontconfig apa pun; visual identik (lihat CHANGELOG v3.23.39).
