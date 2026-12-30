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

APP_VERSION = "3.23.64"  # v3.23.64 — DEEP AUDIT: FOCUS_PAIR DEEP-LINK 3 BUG FIX (Radar/Nominal "Buka di Deviasi GR"). Tiga cacat pada SATU jalur produksi, dua TERBUKTI dinamis probe v32364 pra-fix: (A) ★ Resto Highlight tidak dilepas — ★ ON utk resto lain → pasangan target TERSEMBUNYI filter highlight → _consume_pending_focus no-op senyap (deep-link "tidak bekerja"); (B) DESYNC kategori kelas B.1b — _kategori_sel=None → compute SEMUA baris → repopulate pasca render pasang default gabungan → TABEL ≠ combo/state → baris menyusut DIAM-DIAM di refresh berikutnya (probe: 30→20); (C) tombol CEK ▾ basi — _cek_sel=None tapi _cek_btn._sel + label 'CEK ▾ (n)' tertinggal. FIX: focus_pair melepas ★ (blockSignals — tanpa refresh ganda) + CEK ▾ (state+label) + kategori 'Semua' EKSPLISIT (combo idx-0 + state None + broadcast 'Semua' — parity Tk focus_pair "pasangan TERLIHAT apapun kategorinya"); _repopulate_kategori_combo(force_default=) membedakan resolusi DEFAULT KONTRAK (✕ Reset Filter · load_data · broadcast 'Semua' antar-tab — B.1b v3.23.62 UTUH, dikunci test F1/F3) vs 'Semua' eksplisit user/deep-link (keep-Semua — konsisten combo==state==compute, stabil lintas refresh). H bersama tak tersentuh. Regression test BARU test_deep_audit_v32364.py (23 cek §A–§I: ★+fokus+1-refresh spy · kategori konsisten+stabil · CEK ▾ via widget _commit jalur produksi · broadcast radar combo sinkron · kontrak reset/broadcast default utuh · H utuh · deep-link select+scroll parity G2 · kategori manual keep-Semua).