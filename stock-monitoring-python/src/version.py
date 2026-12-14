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

APP_VERSION = "3.23.43"  # v3.23.43 — FIX SATUAN BESAR (task PR fix): (1) MAPPING 32.24 — kolom sumber satuan terkecil yang benar adalah 'Satuan (Unit#1)' (header ASLI export 32.24 real; kandidat UTAMA KOL_TERKECIL resolve_konversi_kolom, alias lama '#Sat. Terkecil'/'Sat. Terkecil' tetap fallback first-match) — sebelumnya terkecil 32.24 hanya bisa di-INFER dari baris rasio==1; mapping 42.05 TIDAK berubah (sudah benar). (2) KOLOM BARU "Rasio Satuan" tepat setelah "Selisih IN (Satuan Besar)" (tabel + 📈 Analisa + export Excel — judul & nilai IDENTIK UI): rasio kemasan yang BENAR-BENAR dipakai baris itu, format "1 KARTON = 5.200 GR" (gaya Indonesia paritas _fmt_num; rasio HANYA dari conversion map — tanpa hardcode). (3) GUARD KONFLIK (task §4): pasangan (barang, satuan) dgn rasio BEDA antar baris sumber dicatat build_konversi_map di set "konflik" → DIBUANG dari pemilihan kemasan (jangan menebak / memakai rasio meragukan — kolom Rasio Satuan '-'; kemasan valid lain tetap dipakai; SEMUA konflik → fallback nilai asli + satuan). Kebijakan first-win lookup_rasio (PO Menunggu) TIDAK berubah — perhitungan lama utuh. ZERO REGRESSION: kolom numerik "Selisih IN" + seluruh rumus lama TIDAK disentuh · API build_satuan_besar_column dipertahankan (wrapper satu-pass build_satuan_besar_columns) · kontrak analisa 5-tuple utuh (rows_rasio kunci terpisah) · defensif base lama → '-' di _prepare_rows & export. Regression gate: test_rasio_satuan_v32343.py 52/0 DIGERBANGKAN CI (header asli kedua format · pipeline mock · set konflik · kolom rasio · guard konflik · integrasi engine/payload/analisa/export · render Qt offscreen). ruff 143 = baseline (nol isu baru).
