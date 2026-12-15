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

APP_VERSION = "3.23.50"  # v3.23.50 — AUDIT DAFTAR BARANG TAB DEVIASI GR/PCS (task AUDIT-MODE): jawaban pertanyaan user "nama barang pada tab deviasi gr dan deviasi pcs itu berdasarkan apa? berdasarkan dbs kategori atau bukan? terus kalau mode pivot gimana? (aku cek di mode pivot ada barang di dbs kategori gak muncul; belum coba mode 42.17)": (1) NAMA BARANG TAB 📦/🧩 = PASANGAN DATA PIPELINE (rekap 1. DEVIASI WEEKLY jendela H±2 · saldo awal 42.17 folder 6.1 — pasangan saldo-only tetap tampil fix v3.9.32 · kiriman 4.IN & barang keluar jendela H±2), DIBATASI resto ber-rekap (fokus resto v3.9.18) — BUKAN dbs kategori: master 21. DBS Kategori hanya mensuplai kolom KATEGORI + AKTIF/NON (merge append1 LANGKAH 5) + isi combobox filter; master TIDAK PERNAH menambah baris. (2) MODE SALDO SISTEM "42.17" vs "Pivot" HANYA mengganti sumber NILAI kolom Sistem (override file folder 6. 42.17 vs running-stock pivot; Deviasi/Nominal/Rank/CEK ikut nilai) — DAFTAR BARANG IDENTIK di kedua mode: barang yang tidak muncul di mode Pivot PASTI juga tidak muncul di mode 42.17 (pengamatan user bukan efek mode). (3) Penyebab barang "ada di dbs kategori" tak muncul (kedua mode): pasangan tanpa baris data bulan berjalan / resto tanpa rekap / kiriman luar jendela H±2 / saldo awal kena whitelist KategoriBarang4217 / filter UI aktif — didokumentasikan README seksi FAQ baru. TIDAK ADA BUG perilaku — jawaban DIKUNCI gerbang regresi test_deviasi_mode_rows_v32350.py BARU 46/0 (murni pandas): §A paritas row-set antar mode (pivot df + _prepare_rows items/row_snaps + kolom non-Sistem identik) · §B dbs kategori bukan sumber baris · §C saldo-only 42.17 kedua mode · §D fokus resto · §E semantik Sistem per mode (override/running-stock/keep-zero/fallback) · §F jendela H±2 · §G Tanpa Sistem hanya mode 42.17 · §H ganti mode = invalidasi SharedPivotCache (epoch basi ditolak) · §I peta kosong kedua mode identik. ZERO REGRESSION: naik_drastis 46/0 · engine_parity 23/0 · calc_audit 71/0 · narasi v32348/v32349 · kategori_stale · worker_inflight TETAP HIJAU; ruff 144 = baseline (file baru 0 isu); digerbangkan CI + run_tests.sh.
