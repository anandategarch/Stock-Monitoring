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

APP_VERSION = "3.23.60"  # v3.23.60 — REKAP SELISIH IN RETUR/RI/IT: keterangan "Retur" saat ABS(Selisih IN) == ABS(Qty BK 42.15) ≠ 0 (toleransi _EPS paritas fn_audit — prioritas #1 Clear/Terselesaikan); "Belum Terima Gis" kini HANYA dgn bukti konteks dokumen RI. per pasangan (doc_prefix_pairs — BM>0 & IN==0 tanpa bukti → tidak lagi otomatis dituduh); dokumen IT. tidak otomatis "Belum Terima GIS" → diagnosis "Selisih Kiriman" (konteks IT./BK 42.15) / "Kemungkinan GIS dari Resto Lain" (bukti penerimaan pemindahan 42.15 sisi TERIMA Gudang Tujuan — query_4215_gudang_terima BARU → audit_result["gis_terima_map"], tanpa folder → peta kosong → tak pernah salah tuduh); angka sumber BM/IN/Selisih IN/Qty BK + saldo kumulatif + KPI + status audit TIDAK tersentuh (bukti hanya mengubah kolom Keterangan — UI/Analisa/Export identik).