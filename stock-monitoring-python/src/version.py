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

APP_VERSION = "3.23.57"  # v3.23.57 — PEMILIHAN RASIO SATUAN PER BARIS (revisi satuan_besar.py): kemasan dipilih BERDASARKAN KUANTITAS tiap baris — daftar kemasan valid terurut terbesar→terkecil (_pilih_kemasan), dipakai kemasan terbesar yang rasionya terpenuhi ≥1x oleh |kuantitas| (contoh: 1.250 → 1 KARTON 250 PCS; 550 → 5 PACK 50 PCS; 75 → 75 PCS; -550 → -5 PACK 50 PCS); tak ada yang terpenuhi → satuan terkecil; kualifikasi == dekomposisi (inti bersama _urai_pack); kolom 'Rasio Satuan' per-baris ('-' bila tak ada); kolom numerik asli + lookup_rasio + PO Menunggu tak tersentuh.
