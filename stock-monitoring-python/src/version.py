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

APP_VERSION = "3.23.59"  # v3.23.59 — FORECAST KUANTITAS 22.05: config baru "Penjualan2205Mode" actual (DEFAULT — perilaku lama 100%) / forecast + "Penjualan2205ForecastDays" (default 1); mode forecast menghasilkan kuantitas ESTIMASI penjualan utk tanggal setelah laporan Accurate H+1 terakhir (rata-rata = total aktual tgl 1..terakhir aktual / jumlah hari kalender aktual per pasangan Resto × Barang; hari tanpa transaksi = 0; dibatasi sampai AKHIR BULAN dari TANGGAL ASLI sumber pra-day-of-month; presisi desimal utuh; hanya data aktual ter-filter SI — hasil forecast tak pernah jadi historis, tanpa duplikasi saat re-run); masuk pipeline sbg OUT/9.ACR supaya 2.SALDO AKHIR + 3.DEVIASI ikut terhitung, ber-penanda kolom Nomor "FORECAST 22.05" (baris aktual bersih — estimasi tak disamakan dgn transaksi aktual); validasi config ramah (nilai salah → PERINGATAN + default actual/1).
