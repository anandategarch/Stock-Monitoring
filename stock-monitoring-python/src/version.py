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

APP_VERSION = "3.23.24"  # v3.23.24 — DEEP AUDIT FIX (6): (1) GROWTH baseline mean/median/tgl1 STABIL di tepi kiri data (matrix penuh selalu — dulu rentang dipotong kanan membuat baseline tampil-saja); (2) scan bulan/tahun: prefix 12+m DI DEPAN nama bulan bukan tahun ('24.DESEMBER' tak lagi dibaca 2024); (3) kartu status Auto File Deviasi Bulan Lalu Tk = resolusi LOADER sebenarnya (resolve_bulanan_paths — helper baru; ✓/✗ tak lagi ✗ palsu); (4) diagnostik Tk menyertakan tahun; (5) EXPORT pivot provenance meta INCLUDE METRIK + note growth hanya bila baris growth ikut; (6) race modal export picker tertutup (rows snapshot) (lihat CHANGELOG v3.23.24).
