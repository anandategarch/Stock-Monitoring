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

APP_VERSION = "3.23.62"  # v3.23.62 — DEEP RESET FILTER AUDIT & CROSS-TAB CONSISTENCY (task master): (B.1) Radar reset kini broadcast kategori 'Semua' ke shared state + _on_shared_changed menormalkan 'Semua'→None (dulu string 'Semua' mentah → _kategori_sel exact-match 'SEMUA' = tabel radar 0 baris tiap tab lain reset, dan reset Radar membiarkan Deviasi GR/PCS tetap terfilter = desync antar-tab); (B.2) Pivot reset melepas Resto/Source kembali '(All)' + kategori/tanggal −25..31/sembunyi-baris-kosong/growth tgl1 — MODE Resto/Tanggal dipertahankan (preferensi tampilan); (B.3) blockSignals checkbox saat reset Pivot & Rekap Selisih IN (dulu setChecked memicu stateChanged→_refresh pertama state setengah-reset + _refresh kedua = komputasi+render duplikat); (B.4) Rekap Selisih IN reset mengembalikan MODE HITUNG 'bulan_ini' + audit_df df_bulan_ini + cache diinvalidasi + default KATEGORI rekap-deviasi (parity load_data); (C) pemerataan: tombol ✕ Reset Filter BARU tab Follow Up (tanpa menyentuh store/followup.json/centang ✓) + Nominal 3 sub-tab (Per Resto via fast-path tanpa recompute engine; Tanpa Harga & Saldo Minus re-render lokal tanpa worker); Deviasi GR/PCS & Rincian PO diverifikasi regression test. Regression test baru test_reset_filter_all_tabs_v32362.py (46+ cek: reset 10 tabel + sinkron kategori antar-tab + reset saat worker berjalan + dataset baru + satu-refresh spy + multi-kolom AND pasca reset + reset berulang idempoten + data Follow Up utuh).