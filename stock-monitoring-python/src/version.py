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

APP_VERSION = "3.23.44"  # v3.23.44 — FIX PRESISI TAMPILAN RASIO SATUAN (temuan user pasca-merge PR #31): _fmt_qty 1-desimal membulatkan rasio pecahan >1 desimal — sampel 32.24 real memuat rasio 500000.004 yang berpotensi tampil '500.000,0' (bukan nilai presisi) di kolom "Rasio Satuan". FIX MINIMAL: formatter baru _fmt_rasio (satuan_besar.py) — rasio datang LANGSUNG dari data sumber (bukan hasil hitung) → ditampilkan TANPA pembulatan (repr shortest round-trip, gaya Indonesia: 500000.004 → '500.000,004'; bulat tetap ribuan-titik '5.400'; pecahan 1-desimal paritas lama '25,5'); dipakai HANYA utk teks kolom rasio — perhitungan dekomposisi tetap rasio ASLI (float peta utuh), qty/sisa (hasil hitung, rawan residu float) TETAP _fmt_qty 1-desimal paritas _fmt_num engine. Rantai presisi utuh end-to-end: header asli 42.05/32.24 → build_konversi_map (round-trip float PERSIS) → kolom → payload/📈 Analisa/export Excel IDENTIK (string di-COPY dari base — satu sumber kebenaran). ZERO REGRESSION: seluruh ekspektasi v3.23.42/v3.23.43 utuh (5.400/25,5/5.200 + uraian besar + guard konflik + first-win lookup_rasio) · kolom numerik & rumus lama tak tersentuh · mapping 32.24/42.05 tak berubah. Regression gate: test_rasio_presisi_v32344.py 34/0 DIGERBANGKAN CI (unit _fmt_rasio + batasan _fmt_qty · dekomposisi rasio ASLI · multi-tingkat/konflik · end-to-end header asli kedua format · integrasi payload/analisa/export · render Qt offscreen). RILIS EXE: build-windows CI ter-skip by-design pada push/PR main (hanya tag v*/workflow_dispatch) — tag v3.23.44 dipush pasca-merge supaya EXE baru memuat fitur Satuan Besar lengkap. ruff baseline tak berubah (nol isu baru).
