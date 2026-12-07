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

APP_VERSION = "3.23.23"  # v3.23.23 — 3 FIX USER: (1) lepas ✓ follow-up LANGSUNG mengeluarkan tanpa popup konfirmasi (5 tempat Qt+Tk — user: "Harusnya untuk hapus follow up"); (2) GROWTH basis baru "vs Tgl 1 (Bulan)" & jadi default UI Qt (hitung dari tgl 1 — user) + fallback toleran; (3) AUTO FILE DEVIASI BULAN LALU: pencarian nama file TOLERAN (bulan singkat/tahun 2-digit) + normalisasi folder + pesan diagnostik (lihat CHANGELOG v3.23.23).
