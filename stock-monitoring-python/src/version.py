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

APP_VERSION = "3.23.51"  # v3.23.51 — AUTO-SELESAI FOLLOW UP ROUTE "SO BARU SETELAH JENDELA" (task FU-DONE-2): user menanyakan LAGI permintaan yang sama dengan v3.23.27 ("pada tab follow up gak bisa detect kaalu follow up nya sudah selesai? selesai dalam arti misal nilai saldo so pada folder deviasi weekly berbeda itu sudah bisa dianggap selesai") → route v3.23.27 TIDAK PERNAH terpicu di alur nyata. AKAR CELAH: route itu hanya membandingkan saldo SO tanggal YANG SAMA di jendela H-2..H+2, sedangkan rekap Deviasi Weekly MENUMPUK file mingguan — hitung mingguan baru datang di tanggal SETELAH jendela (mis. flag h=15, re-count minggu berikutnya tgl 22), tanggal lama tak pernah direvisi, deviasi HISTORIS di H tetap ≠ 0 di append1 → semua jalur diam → baris MENUNGGU selamanya padahal resto sudah re-stock-opname. ROUTE BARU di auto_resolve_pending (DEVIASI GR/PCS + RADAR): ada 1.SO pasangan di revisi pada tanggal d ≥ h+3 dengan nilai BERBEDA dari ANCHOR = snapshot 'so' (kolom T — nilai yang user lihat saat mencentang; BUKAN so_p1/so_p2 yang bisa 0-artifisial pivot utk tanggal tanpa data, BUKAN Sistem ber-basis 42.17) → SELESAI "saldo SO rekap Deviasi Weekly berbeda dari snapshot (SO baru tgl 22 50→98; …)" — semua tanggal berbeda ascending; PIC AUTO + kolom kerja Selisih/Selisih Deviasi informatif; deviasi revisi masih ≠ 0 pun tetap SELESAI (preseden v3.23.27 — sisa anomali = kondisi BARU). Saldo baru SAMA dgn anchor → BUKAN 'berbeda' → jalur lama APA ADANYA. Skip jujur: 'so' absen/""/tak-parse · h None · penutupan bulan lalu (negatif, kronologis lebih tua) · tanggal dalam jendela (domain v3.23.27) · epsilon 1e-6. Urutan alasan 5 (jendela) → 6 (setelah-jendela) → 3/4 — cabang jalur-3 dev≠0 'continue' tak menelan deteksi (kasus inti user justru dev lama masih ≠ 0). Batas rollover bulan KONSERVATIF terdokumentasi (tanggal bulan-baru 1..3 ≤ h+2 angka → route diam; resolusi via jalur 2/4/manual — dikunci tes §16). ZERO REGRESSION: gerbang BARU test_followup_so_new_v32351.py 34/0 (murni pandas) — §1 core alur mingguan (SO baru tgl 22 ≠ anchor 50, dev masih −50 → SELESAI + alasan PERSIS) · §2 multi-tanggal · §3 kontrol saldo sama → MENUNGGU · §4 jalur lama 3 · §5 tepi h+3/h+2 + urutan 5→6 · §6 anchor skip jujur + RADAR · §7 anchor 0 · §8 h None · §9 penutupan negatif · §10 epsilon · §11 jalur 1/2/4 · §12 kolom kerja · §13 idempoten+persist+listener · §14 asal eksklusif · §15 pra-v3.9.6 · §16 rollover; followup_so_v32327 36/0 · naik_drastis 46/0 · engine_parity 23/0 · calc_audit 71/0 · narasi v32348/49 · kategori_stale · worker_inflight TETAP HIJAU; fixture §91 GULA h 25→30 diadaptasi (mock SO semua-tanggal vs route baru — pola adaptasi v3.23.27); ruff 144 = baseline (file baru 0 isu); digerbangkan CI + run_tests.sh.
