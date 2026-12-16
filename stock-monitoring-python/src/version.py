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

APP_VERSION = "3.23.52"  # v3.23.52 — PO MENUNGGU DI POPUP DEVIASI GR/PCS (task POPUP-PO): kolom Nomor PO popup Detail Deviasi kini juga menampilkan PO ber-Status "Menunggu diproses" Rincian PO 32.43 — SATU mekanisme identifikasi dgn tab Rekap Selisih IN (pipeline fn_audit.po_menunggu_nomor_map delegasi extract_po_pending + _po_menunggu_pairs; kunci pasangan KANONIK norm_nama_resto_key x norm_nama_barang_key — drift ejaan/kapitalisasi/format Cabang-PO tetap cocok; nomor DEDUP + TERURUT). Jalur data: run_pipeline -> audit_result["po_menunggu_map"] -> AppContext.set_dataset -> ctx.po_menunggu_map -> data_ready -> DeviasiViewQt._on_data_ready_now -> load_data(po_menunggu_map=...) -> engine.po_menunggu_map -> _on_double_click -> show_deviasi_popup_qt -> build_popup_rows (param BARU di AKHIR signature — pemanggil lama tak tersentuh). Tampilan: SATU baris info paling bawah Tanggal "Status Saat Ini" + kolom Nomor PO "⏳ Menunggu: PO.xxx, PO.yyy" (dedup + terurut; kolom lain kosong) — PO menunggu = keadaan TERKINI bukan transaksi bertanggal -> nomornya TIDAK pernah masuk sel Nomor PO baris tanggal mana pun (Nomor PO dari 4.IN tetap murni utuh); baris info TIDAK menyentuh agregasi numerik GR/PCS per satuan (frame tanggal IDENTIK dgn/tanpa peta — dikunci tes B5/B12); tanpa PO menunggu / peta kosong / popup kosong -> output PERSIS lama. GRB/PCS dua tab satu view — info tampil di kedua satuan scope. Gerbang baru test_deviasi_popup_po_menunggu_v32352.py 50/0 (§A helper 11 · §B popup 30 skenario task · §C plumbing Qt offscreen 9: set_dataset->load_data->double-click E2E GR+PCS, peta run TERBARU, pemanggil lama tanpa peta); ui_redesign 1824/0 · ui_qt 80/0 · mock ALL · engine_parity 23/0 · calc_audit 71/0 · naik_drastis 46/0 · deviasi_mode_rows 46/0 · followup_so 36/0+34/0 · narasi 58/0+56/0 · satuan_besar 73/0 · saldo_source 73/0 · deep_audit 78/0 · seluruh suite lain HIJAU; ruff 144 = baseline persis (file baru 0 isu — per-file-ignores BLE001/S110 harness pola suite lain) · digerbangkan CI release-windows.yml (compileall + step regresi baru).