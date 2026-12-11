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

APP_VERSION = "3.23.31"  # v3.23.31 — AUDIT & PERBAIKAN FIND/CARI: FIX KRITIS pencarian tabel ber-separator (scan kini display rows rowCount() — dulu len(df) memotong data akhir) + Enter/Shift+Enter wrap + Esc/✕ + Ctrl+F global + stale-match rebuild (anchor stabil) + batas 5000 transparan & bisa dilanjutkan + debounce 160ms scan chunked + highlight semua hasil (lihat CHANGELOG v3.23.31).
