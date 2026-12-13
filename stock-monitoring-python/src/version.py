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

APP_VERSION = "3.23.40"  # v3.23.40 — AUDIT PERF LANJUTAN: 9 fix P0-P3 (row_colors O(n²), share hitung_nominal_pairs + memo lookup harga, fast-path ⧩ nominal t1 23×, guard identitas dataset 5 view anti double-compute, radar kategori vektor, com_gap_map vektor −20% buka tab deviasi, kunci sort unique-first, minus-scan followup vektor; retensi wrap-cache dicoba & digugurkan — RAM menang). Zero regression: parity 110/0 + engine 23/0 + seluruh suite 0 FAIL + probe golden fast-path IDENTIK (lihat docs/PERF_AUDIT_v3.23.40.md).
