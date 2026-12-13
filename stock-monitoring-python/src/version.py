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

APP_VERSION = "3.23.41"  # v3.23.41 — STALE-CACHE KATEGORI MANUAL + FOLLOWUP ORPHAN: 4 bugfix tervalidasi (fast-path ⧩ nominal dihitung ulang pasca KategoriManual — dulu result_raw basi karena id(append1_df) tak berubah saat mutasi in-place; deviasi GR/PCS refresh pasca broadcast — dulu hanya combo tanpa recompute; radar kini terdaftar penerima broadcast kategori manual; followup_resolved.json orphan disinkronkan saat load + toggle re-add mulai bersih + clear() guard kedua sisi). Regression gate baru test_kategori_stale_v32341.py 25/0 (pre-fix 12 FAIL = bukti bug). Zero regression: seluruh 25 suite 0 FAIL · ruff 143 = baseline (lihat CHANGELOG v3.23.41).
