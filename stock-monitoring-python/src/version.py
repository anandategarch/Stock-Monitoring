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

APP_VERSION = "3.23.58"  # v3.23.58 — KOLOM KETERANGAN BM vs IN: diagnosis per baris "Belum input Barang Masuk" (BM 0 padahal Kiriman HO/Kiriman Supplier/Pembelian by Resto > 0) / "Belum Terima Gis" (BM > 0 padahal tiga sumber IN 0) / "Selisih" / sel kosong bila cocok; kolom baru TEPAT KANAN 'Rasio Satuan' (UI indeks-12 + Analisa Qt + export 'Selisih IN per Resto'); guard BM ALL-NaN parity S-20 (jangan tuduh 'belum input' tanpa data); export SEMUA kolom numerik format pemisah ribuan '#,##0;(#,##0)' bulat / '#,##0.0;(#,##0.0)' pecahan.
