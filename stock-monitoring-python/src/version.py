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

APP_VERSION = "3.23.49"  # v3.23.49 — NARASI CERDAS 3 LANJUTAN (task NARASI-2): (1) WINDOW BULAN INI SAJA — kolom Keterangan export follow up HANYA menghitung bulan berjalan tgl 1..H (user: "keterangan tidak perlu hitung pada bulan lalu hanya perlu hitung di bulan ini dari tgl 1 sampai tanggal H"); kunci penutupan bulan lalu (negatif −25..−31) DIKELUARKAN dari jendela analisis naik/turun/arah/lompatan/konstan/tanpa-sistem/SO-tidak-diinput — anomali yang terjadi di bulan lalu (bukti user: "Hasil SO tgl 30 lalu meningkat…", "tgl 26 lalu turun drastis…") TIDAK lagi dinarasikan; pasangan tanpa satu pun baris 1.SO bulan ini → tanpa narasi (jujur); kolom tanggal export bulan lalu TETAP tampil (hanya narasi yang membatasi jendela). (2) ANGKA SATUAN BESAR (user: "angkanya bisa gak dikonversi dulu pakai satuan dari rekap selisih in ke satuan besar — misal 0 → 10 karton, atau 10 karton 5 pack"): seluruh placeholder kuantitas ({so}/{so_lama}/{so_baru}/{delta}/{dev}/{dev_lalu}/{dev_baru}/{dev_delta}) diformat "N KEMASAN sisa DASAR" (mis. "0 GR → 10 KARTON 478 GR") memakai SATU sumber kebenaran satuan_besar.uraikan_ke_satuan_besar — identik dgn kolom "Selisih IN (Satuan Besar)" (rasio dari data 42.05/32.24, kemasan terbesar valid, konflik rasio dibuang, audit satuan baris == dasar) — via konversi_map pipeline yang SUDAH diteruskan export_xlsx (param Nominal lama) kini juga ke NarasiExportContext; konversi tak terverifikasi → fallback jujur nilai+satuan; TANPA konversi_map → angka polos gaya ID (back-compat pemanggil lama persis v3.23.48). (3) UI CONFIG (user: "ini tampilkan di ui config dong biar aku bisa edit dari situ"): kartu BARU tab ⚙️ Config "Narasi Export Follow Up" (Qt produksi) — checkbox aktif + 5 ambang spin + 9 template teks per kondisi + ↺ Kembalikan Default + 💾 Terapkan & Simpan (atomic write config.json + LIVE-APPLY ctx.config.FollowUpNarasi — export follow up BERIKUTNYA langsung memakai teks baru tanpa restart/re-run) + validasi placeholder validate_narasi_teks (NARASI_PLACEHOLDER satu sumber kebenaran — template rusak DITOLAK sebelum simpan, bukan senyap fallback saat export) + field ikut dirty-tracking Reload Config (pola resto highlight v3.23.46 P2 — baseline per-komponen). ZERO REGRESSION: test_followup_narasi_v32349.py BARU (§A window bulan ini · §B angka satuan besar + user case 0→10.478 & 11.889→5.650 · §C export integration + back-compat tanpa kmap · §D kartu UI config Qt offscreen: load/apply/live-apply/validasi/dirty) digerbangkan CI + run_tests.sh; suite v32348 (58 cek) + naik_drastis + satuan_besar + rasio + followup_so + ui_qt TETAP hijau. ruff = baseline.
