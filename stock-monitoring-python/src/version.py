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

APP_VERSION = "3.23.42"  # v3.23.42 — KOLOM PRESENTASI "Selisih IN (Satuan Besar)" (task PR feat): uraian nilai Selisih IN ke kemasan terbesar valid dari conversion map audit_result['konversi_map'] (build_konversi_map 42.05+32.24 — "3 KARTON" / "1 KARTON 200 GR"; rasio HANYA dari peta per-barang, tanpa hardcode/tebakan) di tabel + mode 📈 Analisa + export Excel (judul & nilai string IDENTIK UI — di-copy dari kolom base, satu sumber kebenaran). AUDIT SATUAN (prasyarat task §2): kolom dihitung HANYA bila satuan baris rekap TERBUKTI == satuan dasar peta (terkecil barang); satuan beda/kosong/dasar-tak-diketahui → FALLBACK nilai asli + satuan baris ("5.400 KG" — jangan menampilkan angka kemasan keliru). Penguraian: |selisih| ÷ rasio kemasan terbesar > 1 → n kemasan + sisa satuan dasar; tanda minus di hasil keseluruhan; nol → "0 GR"; residu floating-point dinolkan (±ε relatif); rasio ≤ 1 / nol / negatif / NaN / inf dibuang; multi-tingkat kemasan → rasio terbesar menang; kunci barang norm kanonik — rasio antar barang TIDAK dicampur. Performa: normalisasi barang unique-first (factorize — pola E-8) + cache validasi per (barang, satuan) + pre-compute kemasan per barang unik. ZERO REGRESSION: kolom numerik "Selisih IN" + seluruh rumus lama TIDAK disentuh (B4-B9 suite: BM/IN/Saldo/SO/COM identik input) · kontrak payload analisa 5-tuple DIPERTAHANKAN (rows_besar kunci terpisah — Tk legacy unpack aman) · Tk kini menyimpan audit_result (parity konversi dgn Qt) · defensif: base lama tanpa kolom → '-' di _prepare_rows & export (bukan KeyError). Regression gate: test_satuan_besar_v32342.py 73/0 DIGERBANGKAN CI (18 skenario task §7 + integrasi engine/payload/analisa/export + render Qt offscreen: tabel, analisa, kolom priority tampak tanpa aktivasi manual). ruff 143 = baseline (nol isu baru).
