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

APP_VERSION = "3.23.55"  # v3.23.55 — DEEP AUDIT & BUG FIX (di atas v3.23.54 tombol Follow Up popup Nominal): F1 konsistensi peta PO Menunggu pada popup Detail Deviasi SHARED (semua entry point produksi — nominal drill-down/minus, follow up, radar — kini meneruskan peta dari ctx; konten pasangan identik dari mana pun dibuka) · F2 tooltip narasi + pesan validasi template kosong konsisten (gunakan tombol → Kembalikan Default) · F3 dead code CHECK_COL dihapus.
