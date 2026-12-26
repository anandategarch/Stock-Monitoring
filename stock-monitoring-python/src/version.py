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

APP_VERSION = "3.23.61"  # v3.23.61 — FIX FLAKY F3 CI (test_ui_layout §F): cek "pasca pipeline semua view muat dataset BARU" kini membaca state lewat KONTRAK LAZY TABS v3.23.38 (buka tab pivot+dev_gr dulu via jalur user + tunggu muat tuntas) + ASSERT IDENTITAS OBJEK dataset terbaru (engine.data IS ctx.append1_df — lebih kuat dari cek lama yang bisa lolos dgn baris STALE). Akar masalah: cek lama membaca state internal view TERSEMBUNYI tanpa membuka tabnya — hasil tergantung interleaving drain antrean defer_heavy (satu view per pass + busy-gate 30ms) vs laju loop tab, sehingga commit IDENTIK bisa PASS di run PR (#291) tapi FAIL di run main (#292) di runner CI lambat. Perilaku produksi TIDAK berubah (lazy tabs by design; antrean FIFO self-healing terbukti).