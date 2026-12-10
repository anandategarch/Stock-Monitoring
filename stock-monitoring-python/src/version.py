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

APP_VERSION = "3.23.26"  # v3.23.26 — FILTER ✓ CENTANG + ★ RESTO HIGHLIGHT (tab Deviasi GR/PCS): funnel ⧩ kolom ✓ menawarkan ☑ Sudah Dicentang / ☐ Belum Dicentang (status centang = kontrak render PERSIS — fp_stable + store + entri lama + pasangan → _followup_check_mask; ✓ bukan kolom pivot); menu ⇅ Urutkan menawarkan "✓ Follow Up" (▼ Turun = ☑ lebih dulu — generik semua tabel ber-kolom ✓); tombol ★ Resto Highlight kartu Filter = hanya baris resto highlight (normalisasi PERSIS pewarnaan sel Resto amber — WYSIWYG; set kosong → pesan jujur); popup ⧩ kolom lain mencerminkan kedua filter; ✕ Reset Filter membersihkan (lihat CHANGELOG v3.23.26).
