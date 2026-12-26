# Stock Monitoring — Python Edition (PySide6)

Aplikasi desktop untuk monitoring stok resto. Porting pipeline Power Query M (1.009 baris, 30 query) ke Python — membaca export Accurate Online, menggabungkan, memutar (pivot), menghitung running stock & deviasi, lalu menampilkan langsung di UI tanpa output Excel perantara.

> **UI PRODUKSI = PySide6** (sejak v3.22.0): `MULAI.bat` → `pythonw -m src.ui_qt`; build EXE PyInstaller entry Qt. **UI Tkinter lama tetap hidup HANYA sebagai referensi pengujian regresi** (`python -m src.ui`) — bukan jalur produksi.
>
> **Versi terkini: v3.23.61** — riwayat lengkap: [CHANGELOG.md](CHANGELOG.md)

## Fitur Utama

- **Stabil Gerbang CI — Fix Flaky F3 Regression UI Layout (v3.23.61)** — cek "pasca pipeline semua view muat dataset BARU" kini deterministik mengikuti kontrak LAZY TABS: buka tab pivot+dev_gr via jalur user → tunggu muat tuntas → ASSERT identitas objek dataset terbaru (`engine.data IS ctx.append1_df`) — lebih kuat dari cek lama yang bisa lolos dgn baris stale. Akar: cek lama membaca state internal view tersembunyi tanpa membuka tabnya (interleaving drain antrean vs loop tab — commit identik bisa PASS di PR tapi FAIL di main). Zero production change.
- **Pipeline end-to-end** dari 14 sumber Excel (Rekap Mentah, 22.05, 42.15, 32.24, 42.05, 9901, 42.17 Saldo Awal & Sistem, 41.09 Harga, 32.43 Rincian PO, DBS Kategori) → 892k+ baris append1 terstruktur
- **Rekap Selisih IN — Retur 42.15 / RI / IT (v3.23.60)** — keterangan "Retur" saat `ABS(Selisih IN) == ABS(Qty BK)` (barang keluar 42.15 Kirim, keduanya ≠ 0 — prioritas #1 Clear/Terselesaikan); "Belum Terima Gis" kini **hanya** dengan bukti konteks dokumen RI. per pasangan (resto × barang); dokumen IT. tidak otomatis dituduh → diagnosis "Selisih Kiriman" (konteks IT./Qty BK) atau "Kemungkinan GIS dari Resto Lain" (bukti penerimaan pemindahan 42.15 sisi Terima — Gudang Tujuan); tanpa bukti apapun → "Selisih" (perlu pemeriksaan manual). Angka sumber BM/IN/Selisih/BK, saldo kumulatif, KPI, dan status audit tidak tersentuh — bukti hanya mengubah kolom Keterangan (UI == Analisa == Export).
- **Forecast Kuantitas 22.05 (v3.23.59)** — estimasi penjualan saat laporan Accurate H+1 telat (tgl 26, data 22.05 s.d. tgl 25): config `Penjualan2205Mode` = `actual` (DEFAULT — data asli tanpa perubahan hasil, config lama kompatibel) / `forecast` + `Penjualan2205ForecastDays` (jumlah hari tambahan setelah tanggal aktual terakhir, default 1, dibatasi s.d. akhir bulan dari **tanggal asli** sumber). Rata-rata = total aktual tgl 1..terakhir aktual / jumlah hari kalender aktual **per pasangan Resto × Barang** (hari tanpa transaksi = 0; presisi desimal utuh; hanya data ter-filter kode SI; hasil forecast tak pernah jadi historis — tanpa duplikasi saat re-run). Estimasi masuk pipeline sbg `9.ACR` supaya `2.SALDO AKHIR` + `3.DEVIASI` ikut terhitung, ber-penanda kolom Nomor **`FORECAST 22.05`** — baris aktual tetap bersih (estimasi tidak disamakan dgn transaksi aktual).
- **Sumber Pengambilan Saldo SO pilihan (v3.23.32–v3.23.35)** — kartu tab ⚙️ Config: **Folder Deviasi Weekly** (default — perilaku lama) **XOR satu File Rekap Mentah** pilihan (mis. `REKAP MENTAH_01-07 DESEMBER 2026_TEGAR.xlsx` — prioritas sheet `REKAP MENTAH`, NAMA RESTO dari kolom; XOR: mode file = folder tidak dibaca; tanpa fallback senyap — error jelas; v3.23.33: sheet ber-nama 'LALU' di-skip di mode berjalan; v3.23.34: validasi periode terhadap data IN + empty/identity guard; v3.23.35: label NAMA RESTO dikanonisasi ke kode setelah titik terakhir, termasuk format prefiks bertingkat seperti `B.1.003.JBGHAS` → `JBGHAS`)
- **10 tab analisa** dengan tabel interaktif (tombol urut ⇅, filter ⧩, tombol cari 🔍 di semua tab, multi-select, copy Excel-style, auto-fit, layar penuh)
- **Analisa deviasi otomatis** — kolom CEK dengan 14 label anomali (Promix 04, RI Balancing, **Tanpa Sistem** (v3.20.0; v3.20.1 fix: hanya bila Saldo SO rekap **ADA & ≠ 0** — SO rekap 0 = saldo kosong, TIDAK lagi memicu label apapun nilai Sistemnya, 0 maupun > 0; v3.20.2 fix: gap sistem kini DUA bentuk — pasangan tak ada di peta 42.17 **atau ADA di peta tapi saldo sistem 42.17 = 0** (keep_zero, kasus SBYDAR MIKA/CUP DIPPING: SO 24.916 nyata & sistem 0) — sistem bilang stok KOSONG padahal fisik ada = sistem tak memiliki saldo barang itu; di-peta saldo > 0 → bukan label; v3.23.18 fix: gap **SIMETRIS DUA ARAH** — saldo sistem 42.17 ADA (≠ 0) & **saldo kolom H TIDAK ADA** (SO rekap H kosong '-' — tak direkam maupun terekam 0) ikut ber-label: satu sisi bersaldo nyata & sisi lain kosong → "Tanpa Sistem" terpicu ke arah mana pun; batas v3.20.1 utuh — pasangan TAK di-peta / di-peta 0 & kolom H 0 → tetap tanpa label, di-peta ≠ 0 & SO ≠ 0 → tetap tanpa label), Kosong (AKTIF), Non Aktif (Masih Stok), Beda Tanggal, Hitung Manual, Hilang dari Pencatatan, Turun Drastis + varian SO Tidak Diinput, Naik Drastis, Shift Deviasi, ACR to BOM, BOM 0) + segmen COM Tinggi/Rendah per satuan, Beda dari Resto Lain, Potensi PO belum dibuat, analisa lalu-kini berbasis Qty
- **Kolom Rank per grup Nama Barang (v3.20.1)** — pengganti kolom `SO_H+2`/"SO 27" (posisi sama, antara In_H+1 & Sistem): peringkat resto dalam grup Nama Barang by **|Deviasi|** — mis. TGRGEL |2500| → Rank 1, MLGPAR |1230| → Rank 2; ikat berbagi peringkat (`1,1,3` — pola sheet asli 13,13,13,16), Deviasi 0 = tanpa peringkat `-`; per-tab GR/PCS terpisah; rank stabil tak ikut filter; data SO 2-hari-setelah-H tetap hidup internal utk snapshot follow-up
- **Mode tampilan CEK Ringkas (v3.20.0)** — sel kolom Cek = label utama + badge `+n` jumlah temuan lain (mis. `Turun Drastis +2`) — jawaban atas teks gabungan 1 baris yang terlalu panjang (150–200 karakter vs lebar kolom ~30); detail lengkap tetap hidup: hover tooltip (teks utuh), popup double-click kartu **TEMUAN CEK** satu baris per temuan ber-warna palet label, tombol toggle `CEK: Ringkas/Lengkap` di toolbar (dibagi tab 📦/🧩 + persist); sort/filter/snapshot tetap baca teks mentah di kedua mode
- **🚨 Radar Anomali Shift Deviasi** — pasangan (Barang × Resto × Satuan) yang deviasinya TERGESER LEVEL: engine v4.0.0 4 gerbong validasi (≥2 hari BERSAMBUNG di level baru · lompatan MENDADAK ≥50% Δ · MASIH AKTIF di tanggal H · ×2 baseline + Δ≥5); naik bertahap/ramp & spike 1-hari/sudah-tamat DILEWATI; deret dibaca langsung dari baris 3.DEVIASI (identik popup) dgn TITIK H basis saldo sistem 42.17 (v4.1.0 — paritas kolom Deviasi tabel utama: bila saldo sistem ≠ running-stock, titik H = abs(SO_H − saldo sistem 42.17) — baris radar & popup tak mungkin bertentangan); kolom inti Resto · Nama Barang · Tanggal Kejadian · Durasi · Rasio · Deviasi · Penyebab + tooltip analisa lengkap; popup Detail Deviasi menandai ⚑ tanggal kejadian (v3.18.5); filter KATEGORI ter-link 2-arah dgn tab 📦/🧩 (v3.18.6)
- **Filter helper CEK multi-pilih** tab 📦/🧩 — tombol CEK ▾ + jendela checkbutton, match-ANY: label ringkasan tanpa angka: ACR to BOM · COM Rendah/Tinggi · Beda Tanggal · Shift Deviasi dll + opsi (tanpa CEK) (v3.19.1; kecocokan prefix tetap v3.18.7)
- **Saldo sistem minus** — rekapan pasangan Eksternal/Campuran dengan saldo < 0 di rentang 1..H, dengan keterangan mulai minus dari tanggal berapa
- **% Growth Deviasi (pivot)** — baris `10.% Growth Deviasi` di tab Pivot (mode Tanggal): persen kenaikan/penurunan deviasi per tanggal dari baris `3.Deviasi` — **absolut penuh** `(|Dev(t)|−|Dev(t−1)|) ÷ |Dev(t−1)| × 100` (arah dari magnitudo) + **heatmap per-sel**: merah = deviasi naik / hijau = turun, intensitas <5%/<25%/<100%/≥100% (v3.17.0; rumus & heatmap v3.17.1)
- **File deviasi bulan lalu** — dimuat manual via tombol 📂 (parse async, gak bekui UI), pattern `{12+month}.{BULAN} {TAHUN}.xlsx`
- **Log persisten + crash trace** — `logs/app.log` (rotasi otomatis) merekam seluruh log run pipeline & exception runtime; `crash.log` append ber-timestamp per kejadian (v3.15)
- **Tooltip hover** untuk cell panjang (CEK narasi, Keterangan, Rekomendasi) — muncul dekat cursor
- **Persistensi** — filter, ukuran window, zoom, threshold ACR/COM, mode tampilan CEK tersimpan lintas sesi (settings.json)
- **DPI-aware** — tajam di layar scaling 125%/150%; zoom Ctrl+Scroll 50%–200%

## Persyaratan

- **Windows** + **Python 3.12**
- Jalankan `SETUP.bat` sekali untuk install dependency:
  ```
  pandas>=2,<3 · openpyxl · numpy · python-calamine · pyxlsb · PySide6
  ```
  (pandas dipin `<3` — semantik CoW pandas 3 belum terverifikasi)
- Tcl/Tk HANYA diperlukan bila menjalankan UI referensi regresi (`python -m src.ui`) / suite Tk — jalur produksi Qt tidak memakainya.

## Cara Pakai

1. **SETUP** (sekali) — klik dua kali `SETUP.bat`
2. **MULAI** — klik dua kali `MULAI.bat` (UI terbuka tanpa jendela console; log ada di tab 🚀 Proses)
3. **Config** (tab ⚙️ Config) — set **RootPath** ke folder data bulanan (mis. `C:\KERJA\1. RESTO\9.NEW QUERY\`). Sub-folder & nama sheet bisa diubah via key `Folders` / `Sheets` di `config.json`
4. **Proses** (tab 🚀 Proses) — klik **MULAI PROSES**. Pre-flight memeriksa semua folder data; log real-time tampil di konsol gelap. Tombol **Refresh Sumber** membaca ulang file terpilih saja
5. **TANGGAL H** — input H + tombol Apply H hanya ada di tab **Deviasi GR**; semua tab lain memakai H yang sama (chip read-only, refresh otomatis)

### File Deviasi Bulan Lalu (manual)

1. Tab ⚙️ Config → kartu **DEV BULANAN** → isi folder + jumlah bulan mundur
2. Klik 💾 Simpan (optional — tombol 📂 baca form saat itu)
3. Run pipeline (Proses) → selesai tanpa auto-load
4. Klik tombol 📂 **Muat Sekarang** saat butuh file deviasi bulan lalu → parse async → kolom **Dev. Bulan Lalu** terisi di tab Deviasi GR/PCS + popup Nominal Deviasi
5. Pattern nama file: `{12+month}.{BULAN} {TAHUN}.xlsx` — mis. `13.JANUARI 2026.xlsx`, `22.OKTOBER 2026.xlsx`, `20.AGUSTUS 2026.xlsx` (Agustus backward-compat dgn pattern lama "20.")

## Tab Data

| Tab | Isi |
|---|---|
| ⚙️ Config | RootPath, Folders, Sheets, KategoriBarang4217, kartu DEV BULANAN (pencarian file **toleran v3.23.23**: bulan lengkap/singkat + tahun 4/2 digit + normalisasi path — mis. "22.OKT 2026.xlsx"/"OKTOBER 26.xlsx" cocok; pesan kosong kini sebut bulan dicari + isi folder), kartu **HIGHLIGHT RESTO** (pilih resto → sel kolom Resto tab 📦/🧩 bg amber — persist `RestoHighlight` + live-apply tanpa re-run pipeline), ambang COM, DPI |
| 🚀 Proses | Kontrol pipeline (MULAI/Stop/Refresh Sumber), KPI real-time, log konsol gelap, tombol Export Excel |
| 🧮 Pivot Table | Matrix per Resto/Tanggal (rentang default 25•–31• bulan lalu s/d 31 berjalan; kategori default "Deviasi") + baris **10.% Growth Deviasi** dari 3.Deviasi per tanggal (mode Tanggal saja; **pembanding via combo GROWTH** — vs Tgl 1 (Bulan) (**default v3.23.23** — hitung dari tgl 1: tanda + = deviasi membesar sejak awal bulan; kolom tgl 1 = 0%) / vs Hari Kemarin (rumus absolut penuh) / vs Rata-rata |Dev| / vs Median |Dev|; v3.23.21+v3.23.23) + **export pilihan multi-metrik** (dialog centang jenis baris — mis. tanpa 8.BARANG KELUAR & 9.ACR; header barang tetap ditulis bila masih punya anak; batal = semua baris; v3.23.22) |
| 📦 Deviasi GR / 🧩 Deviasi PCS | Analisa deviasi per barang×resto — kolom **CEK** (12 label anomali: Turun Drastis dibedakan vs SO Tidak Diinput, Kosong (AKTIF) vs Non Aktif (Masih Stok), Beda Tanggal, Hitung Manual, Hilang dari Pencatatan, Naik Drastis, ACR to BOM, BOM 0, Promix 04, RI Balancing + segmen COM Tinggi/Rendah per satuan, Beda dari Resto Lain, Potensi PO, Peningkatan/Penurunan Qty ±p%), minus merah per-cell (v3.23.18: warna font dekoratif hanya kolom CEK — v3.23.17 — TAPI nilai minus tetap merah di semua kolom), popup detail per tanggal (footer: median d & gap), kolom Nominal (Harga 41.09 × Qty Deviasi), kolom **Dev. Bulan Lalu**, tooltip hover cell CEK. **Daftar baris = pasangan data pipeline** (lihat FAQ di bawah), **bukan** isi master DBS Kategori; combobox **SALDO SISTEM** (`42.17`/`Pivot`) HANYA mengganti sumber nilai kolom *Sistem* — daftar barang tidak berubah (v3.23.50) |
| 🚨 Radar Anomali | Pasangan (Barang × Resto × Satuan) dengan deviasi TERGESER LEVEL — engine 4 gerbong validasi (≥2 hari bersambung · lompatan mendadak ≥50% · masih aktif di tanggal H · ×2 baseline + Δ≥5); kolom Resto · Nama Barang · Tanggal Kejadian · Durasi · Rasio · Deviasi · Penyebab + tooltip analisa lengkap; filter KATEGORI ter-link 2-arah dgn tab 📦/🧩 |
| 📤 Rekap Selisih IN | IN (Accurate) vs Barang Masuk + kolom SO + Hasil Audit + PO Menunggu; mode hitung Bulan Ini / Lalu+Ini; mode 📈 Analisa = tabel selisih (Resto·Tgl·Barang) urut \|selisih\|↓; export per resto |
| 💰 Nominal Deviasi | Σ Nominal Deviasi per resto + perbandingan bulan lalu + baris TOTAL. Sub-tab: **Per Resto** · **Tanpa Harga** (global) · **Saldo Sistem Minus** (pasangan Eksternal/Campuran minus) · *(v3.17.0 — sub-tab **Analisa Kronis** dihapus)* |
| ☑ Follow Up | Shortlist baris tercentang (persist `followup.json`) + kolom **Nominal** (Harga 41.09 × deviasi snapshot, format Rp) + export (Nominal ikut) · impor pemulihan · **auto-selesai** saat data revisi menunjukkan tindak lanjut berefek (saldo SO rekap Deviasi Weekly berbeda dari snapshot — dalam jendela H±2 v3.23.27 / **SO baru SETELAH jendela** mingguan v3.23.51 — / deviasi hilang atau 0; RADAR ikut) |
| 🛒 Rincian PO | Daftar PO + item; keterangan & status tampil sebagai anotasi `↳` di kolom Pemasok/Nomor # |

### FAQ: Daftar Barang Tab 📦 Deviasi GR / 🧩 Deviasi PCS (v3.23.50)

**Nama barang di tab ini berdasarkan apa — DBS Kategori atau bukan?**
**Bukan.** Baris tabel = pasangan **(Nama Barang × Resto × Satuan)** dari **data pipeline bulan berjalan**:

1. Rekap SO folder `1. DEVIASI WEEKLY` (1.SO / 2.SALDO AKHIR / 9.ACR …) — tanggal yang masuk jendela analisa **H±2**
2. Saldo awal 42.17 folder `6.1 42.17 Saldo Awal` — pasangan yang SATU-SATUNYA datanya saldo 42.17 tetap tampil (fix v3.9.32 "BUMBU PASTA KUAH tidak muncul")
3. Kiriman `4.IN` (42.05/32.24/9901) & barang keluar (42.15) yang jatuh di jendela H±2

Master `21. DBS Kategori` **hanya** mensuplai kolom KATEGORI + AKTIF/NON (merge per nama barang) dan isi combobox filter KATEGORI — master **tidak pernah menambah baris**.

**Kalau mode Pivot / 42.17 gimana — apakah daftar barang berubah?**
**Tidak.** Combobox **SALDO SISTEM** di kartu Filter hanya mengganti **sumber nilai kolom *Sistem***: `42.17` = timpa nilai dari file folder `6. 42.17` (snapshot tarikan user); `Pivot` = running-stock pivot (saldo akhir terhitung). Kolom Deviasi/Nominal/Rank/CEK mengikuti nilai Sistem — **daftar barang identik di kedua mode** (terkunci test `test_deviasi_mode_rows_v32350.py`). Barang yang tidak muncul di mode Pivot pasti juga tidak muncul di mode 42.17.

**Kenapa barang yang ada di DBS Kategori tidak muncul di tab?**
Salah satu dari (cek berurutan): (a) pasangannya **tidak punya baris data** bulan berjalan — tidak di-SO, tanpa kiriman, tanpa saldo 42.17; (b) **restonya tidak punya rekap** di folder `1. DEVIASI WEEKLY` (fokus resto — permintaan desain v3.9.18); (c) kiriman terjadi **di luar jendela H±2** tanpa rekap/saldo; (d) saldo awal 42.17-nya **terbuang whitelist** `KategoriBarang4217` (kategori di luar daftar & tanpa pasangan rekap/IN/out — nama barangnya tercetak di log pipeline "4217 whitelist terbuang"); (e) **filter UI aktif** (KATEGORI / AKTIF-NON / CEK / ⧩ kolom / ★ Resto Highlight) — coba ✕ Reset Filter.

## Interaksi Tabel (semua tab)

- **Klik header = NETRAL** (v3.23.25 — tidak lagi mengurutkan) · urut lewat tombol **⇅ Urutkan** (pilih kolom: baru = ▼ Turun dulu, kolom sama = balik arah; ✕ Tanpa Urutan = urutan asli) · **ikon ⧩** = filter (daftar nilai = hanya data yang ada) · **🔍 Cari / Ctrl+F** = popup cari teks di tabel (pivot: gabungan pane nama + matriks; Enter = berikutnya, Shift+Enter = sebelumnya, Esc = tutup; semua hasil disorot; tabel ber-separator discan penuh — v3.23.31)
- **Multi-select**: Ctrl+Klik / Shift+Klik / Ctrl+A · **Ctrl+C** salin (tab-separated → paste ke Excel)
- **Seleksi sel ala Excel**: klik → jangkar, drag/Shift+klik → blok; Ctrl+C menyalin sel ter-highlight
- **Klik-kanan judul** = sembunyikan/auto-fit kolom; tombol Layar Penuh · Perbesar Tabel · Kolom · Auto-Fit
- **Klik ✓** = masuk/keluarkan Follow Up (v3.23.23 — lepas ✓ LANGSUNG mengeluarkan tanpa popup) · **double-click baris** = popup detail
- **Hover cell panjang** (CEK, Keterangan, Rekomendasi) = tooltip muncul 0,5 detik dekat cursor

## Struktur Kode

```
src/
├── main.py, config.py         # entry CLI + config loader
├── pipeline/                  # porting Power Query (fn_2205 … fn_9901)
│   ├── queries.py             # orchestrator utama
│   ├── append1.py             # pipeline utama (892k baris)
│   ├── rincian_po.py          # Rincian PO 32.43
│   ├── konversi_satuan.py     # peta rasio satuan
│   ├── fn_audit.py            # selisih IN, status audit, COM, detect_data_period
│   ├── fn_4217.py             # Saldo Awal & Sistem 42.17
│   ├── fn_rekap_mentah.py     # Rekap Mentah SO
│   └── fn_2205 … fn_9901     # readers per sumber Excel
├── business/                 # ENGINE KOMPUTASI MURNI (v3.23.0 — tanpa
│   │                         # tkinter/Qt widget; dipakai BERSAMA Tk & Qt)
│   ├── pivot_engine.py       # Mixin pivot (matrix per resto/tanggal)
│   ├── deviasi_engine.py     # Mixin deviasi GR/PCS + CEK label
│   ├── in_selisih_engine.py  # Mixin rekap selisih IN + audit
│   ├── nominal_resto_engine.py · saldo_minus_engine.py
│   ├── followup_engine.py · rincian_po_engine.py · radar_engine.py
│   ├── shared_state.py       # 12 singleton lintas-tab + settings.json
│   ├── followup.py · export_sheets.py · deviasi_file.py · kategori_manual.py
│   └── …                     # helper murni (nominal_common, anomali_shift, …)
├── ui_qt/                    # UI PRODUKSI (PySide6 — adaptasi Waste)
│   ├── app.py                # MainWindow + toolbar + statusbar + smoke mode
│   ├── views/                # 10 tab (config/proses/pivot/deviasi×2/radar/
│   │                         # in_selisih/nominal/followup/rincian)
│   ├── models.py             # StockDataFrameModel (QAbstractTableModel)
│   ├── workers.py            # QThread worker (pipeline/export/parse)
│   ├── theme.py · widgets.py · icons.py · zoom.py
│   └── __main__.py           # entry `python -m src.ui_qt` (PRODUKSI)
└── ui/                        # UI Tk REFERENSI REGRESI (bukan produksi;
    ├── app.py                 # StockMonitorApp (7.500+ baris)
    ├── widgets.py             # komponen reusable (Treeview, HeaderFilter, dll)
    ├── theme.py               # design system (colors, fonts)
    ├── deviasi_view.py        # tab 📦/🧩 (5.200+ baris)
    ├── nominal_resto_view.py  # tab 💰 + 3 sub-tab (2.700+ baris)
    ├── saldo_minus_view.py    # sub-tab Saldo Sistem Minus
    ├── cell_tooltip.py        # reusable hover tooltip
    ├── diagnostics.py         # log file rotasi + excepthook global + crash.log (v3.15)
    ├── deviasi_file.py        # parse file deviasi bulan lalu
    ├── nominal_common.py      # hitung saldo minus, nominal lalu
    ├── po_keterangan.py       # peta PO 3243
    ├── details_popup.py       # popup drill-down
    ├── deviasi_popup.py       # popup ringkas per tanggal
    ├── in_selisih_view.py     # tab 📤
    ├── pivot_view.py          # tab 🧮
    ├── rincian_po_view.py     # tab 🛒
    ├── followup_view.py       # tab ☑
    ├── followup.py            # FollowUpStore (persist JSON)
    ├── refresh_sources.py     # dialog Refresh Sumber
    ├── export_sheets.py       # Export Excel multi-sheet
    ├── com_analisa.py         # segmen CEK COM
    ├── doc_codes.py           # kode dokumen
    └── __main__.py            # entry `python -m src.ui` (regresi)
```

## Testing & CI

```bash
bash run_tests.sh              # suite Tk + mock + Qt (auto-Xvfb/offscreen)
QT_QPA_PLATFORM=offscreen python test_ui_qt.py          # suite UI PySide6 (produksi)
DISPLAY=:99 QT_QPA_PLATFORM=offscreen python test_engine_parity.py  # parity engine
```

GitHub Actions (`.github/workflows/release-windows.yml`) menjalankan gerbang tes pada **tiap push/PR**: ruff (baseline ≤ 201) · py_compile · validasi config.json · **suite UI Tk penuh** (referensi regresi) · **pipeline mock** · **suite UI PySide6 offscreen** (produksi) · **parity engine Tk↔Qt** · guard entry produksi · thread hygiene · smoke 3 entry. Rilis EXE (tag `v*` / dispatch) hanya dibuat bila gerbang hijau — dan build-nya sendiri DIUJI (lihat Build EXE).

Benchmark performa (P1, v3.17.2) — `benchmarks/` (dataset sintetis, tanpa data bisnis):

```bash
python benchmarks/synth_data.py --out /tmp/bench --restos 16 --barang 20   # buat dataset
python benchmarks/benchmark_pipeline.py --data-dir /tmp/bench --config /tmp/bench/config.json --tag 100k
python benchmarks/benchmark_views.py --restos 18 --barang 20 --tag 100k      # butuh Xvfb
python benchmarks/benchmark_report.py                                        # rapikan hasil → markdown
```

Mengukur: pipeline per-tahap (cold/warm/refresh cache), peak RAM (psutil), pivot/deviasi/nominal compute + render + sort + filter + export. `psutil` hanya tooling benchmark — bukan dependency runtime.

Benchmark UI PRODUKSI Qt (v3.23.0):

```bash
QT_QPA_PLATFORM=offscreen python benchmarks/benchmark_views_qt.py --target-rows 100000
# 100k/300k/600k/900k: startup · first render (compute vs render DIPISAH) ·
# cache-hit · filter · sort · scroll · event-loop gap · peak RSS → benchmarks/results/
```

## Build EXE (Windows)

```bash
python build_exe.py         # build 3 lapis: PyInstaller → VERIFY → SMOKE
python build_exe.py --no-smoke   # build + verify saja (debug)
```

`build_exe.py` TIDAK berhenti di "PyInstaller sukses" (v3.23.0 — quality gate P0):
1. **BUILD** — PyInstaller onedir → `dist/StockMonitor/` (log `build/build_log.txt`).
2. **VERIFY** — audit paket: binary ada · PySide6 terkumpul · plugin platform Qt (`qwindows.dll`) · `config.json` tersalin samping .exe · ukuran (laporan `build/build_report.json`).
3. **SMOKE BINARY** — menjalankan **hasil packaging** (bukan source) dengan `SM_SMOKE_TEST=1`: QApplication + platform plugin · MainWindow · 10 tab init+render · import dependensi pipeline (pandas/calamine/pyxlsb) di konteks frozen · config/settings/followup terbaca+tulis · close bersih · tanpa `crash.log` (log `build/smoke_test_binary.log`; exit code = gerbang).

File runtime pengguna (`config.json`, `settings.json`, `followup.json`) hidup SAMPING .exe — tetap editable & aman saat update aplikasi.

## Konfigurasi

`config.json` (auto-generated saat simpan dari tab ⚙️ Config):

| Key | Deskripsi |
|---|---|
| `RootPath` | Folder data bulanan (export Accurate Online) |
| `Folders` | Sub-folder per sumber (RekapBerjalan, Penjualan2205, dll) |
| `Sheets` | Nama sheet Excel per sumber |
| `KategoriBarang4217` | Whitelist kategori saldo 42.17 (8 kategori default) |
| `DeviasiBulananFolder` | Folder file deviasi bulan lalu |
| `DeviasiBulananJumlah` | Jumlah bulan mundur (1–12) |
| `DpiAware` | Aktifkan DPI-awareness (default `true`) |
| `acr_threshold` | Ambang ACR to BOM (%) |
| `com_ambang_pct` | Ambang COM Tinggi/Rendah (median ± %) |
| `saldo_sistem_mode` | Mode saldo sistem (`4217` / `pivot`) |
| `KategoriManual` | Mapping kategori manual per barang |
| `RestoHighlight` | Daftar code resto yang sel kolom Resto tab Deviasi GR/PCS di-highlight amber (v3.23.19 — dipilih via kartu Highlight Resto tab ⚙️ Config; `[]` = tanpa highlight) |

`settings.json` (auto-generated saat close app):

| Key | Deskripsi |
|---|---|
| `window_state` | Ukuran, posisi, maximised, zoom UI |
| `filter_state` | Kombinasi filter per tab (pulih lintas sesi) |
| `acr_threshold`, `com_ambang_pct`, `saldo_sistem_mode` | State shared lintas tab |

## Troubleshooting Startup

- **Aplikasi tidak terbuka**: cek `crash.log` di folder aplikasi (append ber-timestamp per kejadian); dialog error best-effort juga muncul.
- **`pythonw` tidak ada**: `MULAI.bat` otomatis fallback ke `python` (console terlihat).
- **"Python was not found"**: Windows memakai stub Store — matikan App Execution Aliases lalu install dari python.org (centang "Add to PATH").
- **ZIP hasil download diblokir**: klik kanan folder → Properties → Unblock (atau SmartScreen "More info → Run anyway").
- **Antivirus menandai EXE**: false-positive umum PyInstaller — pilih "Allow".

## Versi & Changelog

Versi kanonik: `APP_VERSION` di `src/version.py` (netral — dibaca UI Qt, pipeline, dan stamping EXE). Riwayat lengkap per-commit: `git log --oneline` atau [CHANGELOG.md](CHANGELOG.md).

- **v3.23.51 — AUTO-SELESAI FOLLOW UP ROUTE "SO BARU SETELAH JENDELA"**: permintaan v3.23.27 muncul LAGI karena route lama TIDAK PERNAH terpicu di alur nyata — route v3.23.27 hanya membandingkan saldo SO tanggal YANG SAMA di jendela H±2, sedangkan rekap Deviasi Weekly menumpuk file mingguan: hitung mingguan baru datang di tanggal SETELAH jendela (mis. flag h=15, re-count minggu berikutnya tgl 22), tanggal lama tak pernah direvisi, deviasi historis di H tetap ≠ 0 → baris MENUNGGU selamanya. Route baru di `auto_resolve_pending` (DEVIASI GR/PCS + RADAR): 1.SO pasangan di revisi pada tanggal d ≥ h+3 BERBEDA dari **anchor snapshot `so` (kolom T)** → SELESAI `"saldo SO rekap Deviasi Weekly berbeda dari snapshot (SO baru tgl 22 50→98)"` — PIC AUTO; deviasi revisi masih ≠ 0 pun tetap SELESAI (sisa anomali = kondisi BARU, centang ulang bila mau dipantau). Saldo baru SAMA → jalur lama apa adanya. Anchor = kolom T (bukan so_p1/so_p2 0-artifisial pivot, bukan Sistem 42.17); penutupan bulan lalu (negatif) & tanggal dalam jendela dikecualikan; epsilon 1e-6; urutan alasan 5→6→3/4 (cabang dev≠0 jalur 3 tak menelan deteksi); batas rollover bulan konservatif terdokumentasi. Gate: test_followup_so_new_v32351.py **34/0** (murni pandas) + followup_so_v32327 36/0 + seluruh suite hijau · fixture §91 GULA h 25→30 diadaptasi (mock SO semua-tanggal) · ruff 144 = baseline.

- **v3.23.50 — AUDIT DAFTAR BARANG TAB DEVIASI GR/PCS**: jawaban pertanyaan "nama barang tab 📦/🧩 berdasarkan apa — dbs kategori atau bukan? kalau mode pivot gimana?": (1) baris = **pasangan data pipeline** (rekap `1. DEVIASI WEEKLY` jendela H±2 · saldo awal 42.17 `6.1` — pasangan saldo-only tetap tampil · kiriman/barang keluar jendela H±2, dibatasi resto ber-rekap) — **bukan** isi master DBS Kategori (master hanya mensuplai kolom KATEGORI/AKTIF-NON + filter); (2) combobox **SALDO SISTEM** hanya mengganti sumber nilai kolom *Sistem* — **daftar barang identik di mode 42.17 & Pivot** (barang yang hilang di mode Pivot pasti juga hilang di mode 42.17); (3) penyebab barang DBS Kategori tak muncul: tanpa baris data bulan berjalan / resto tanpa rekap / kiriman luar jendela H±2 / saldo awal kena whitelist `KategoriBarang4217` / filter UI. TIDAK ADA BUG — jawaban dikunci gerbang regresi `test_deviasi_mode_rows_v32350.py` (46/0: paritas row-set antar mode · dbs kategori bukan sumber baris · saldo-only kedua mode · fokus resto · semantik Sistem per mode · jendela H±2 · "Tanpa Sistem" hanya mode 42.17 · invalidasi cache ganti mode · peta kosong) + seksi README **FAQ: Daftar Barang Tab Deviasi**. Zero regression: naik_drastis 46/0 · engine_parity 23/0 · calc_audit 71/0 · narasi v32348/49 · kategori_stale · worker_inflight hijau · ruff 144 = baseline.

- **v3.23.49 — NARASI CERDAS 3 LANJUTAN (window bulan ini + angka satuan besar + kartu UI config)**: (1) narasi Keterangan export follow up hanya menghitung **bulan berjalan tgl 1..H** — anomali bulan lalu (bukti user: "Hasil SO tgl 30 lalu meningkat…", "tgl 26 lalu turun drastis…") TIDAK lagi dinarasikan; (2) seluruh angka narasi dikonversi **satuan besar** memakai satu sumber kebenaran `satuan_besar.uraikan_ke_satuan_besar` — identik kolom "Selisih IN (Satuan Besar)" (mis. user case 0 → 10.478 = "10 KARTON 478 GR"; 11.889 → "11 KARTON 889 GR"; konversi tak terverifikasi → fallback jujur nilai+satuan; tanpa peta → angka polos back-compat); (3) kartu BARU tab ⚙️ Config **"Narasi Export Follow Up"** (checkbox aktif + 5 ambang + 9 template per kondisi + validasi placeholder DITOLAK sebelum simpan + 💾 Terapkan & Simpan live-apply tanpa restart + ↺ Kembalikan Default + dirty-tracking). Gate: test_followup_narasi_v32349.py 46/0 + seluruh suite hijau · ruff 144 = baseline.

- **v3.23.48 — NARASI CERDAS EXPORT FOLLOW UP**: kolom Keterangan export Excel kini menjelaskan anomali secara naratif — barang apa, TANGGAL KEJADIAN PERTAMA (contoh user: SO stabil 225 tgl 3–11 deviasi (75) → 500 tgl 12 tanpa kiriman → "Hasil SO tgl 12 meningkat tanpa ada kiriman (225 → 500; +275)" + "pola masih berlanjut hingga tgl 14" — tanggal kejadian, bukan tanggal terakhir pola). **8 KONDISI** urut prioritas: naik_tanpa_kiriman · turun_tanpa_keluaran (stok lenyap tanpa mutasi keluar) · turun_drastis · deviasi_berubah_arah · deviasi_lompatan (change-point) · muncul_tanpa_sistem · so_tidak_diinput · deviasi_konstan (informatif "selisih tetap") + sufiks berlanjut. **ISTILAH "KIRIMAN"** menggantikan "IN" di seluruh teks (basis deteksi tetap baris 4.IN — 5.BARANG MASUK/ACR tidak menutup, mirror Naik Drastis v3.23.47). **TEKS CUSTOM VIA CONFIG** key "FollowUpNarasi" (aktif/ambang/template per kondisi dengan placeholder {tgl}/{so_lama}/{so_baru}/{delta}/…; template rusak → fallback default; aktif:false → kembali label saja). **PRESENCE-BLANKING** kolom tanggal export H-2..H+2: tanggal TANPA baris 1.SO → sel KOSONG (bukan 0 palsu — bukti export kolom 15/16; baris ADA bernilai 0 tetap 0; so_m2 H==1 artifisial → kosong). **ROUNDTRIP IMPOR BERSIH**: narasi dibuang _cek_from_export (pemisah " — ") → fingerprint stabil; _soft sel kosong ≡ 0 → impor idempoten. Sumber = append1 per pasangan×SATUAN×tanggal (tanggal tanpa baris ≠ nol; GR/PCS independen); TANPA dataset → export identik perilaku lama (back-compat penuh). Perhitungan Deviasi/Nominal/mekanisme centang/auto-selesai/UI tabel Keterangan TIDAK tersentuh. Regression gate: test_followup_narasi_v32348.py 58/0 DIGERBANGKAN CI; seluruh suite 0 FAIL · ruff = baseline.
- **v3.23.47 — NAIK DRASTIS 3-SYARAT + HAPUS ANALISA COM**: label CEK "Naik Drastis" kini KONJUNGSI TIGA SYARAT — SO H > SO H-1 (kenaikan BERAPA PUN; ambang 50% lama dihapus sisi naik), TIDAK ada 4.IN tanggal H, TIDAK ada 4.IN tanggal H-1 (hanya 4.IN — 5.BARANG MASUK/ACR/KIRIMAN tidak menutup) — dengan GUARD DATA baris 1.SO WAJIB terekam di H & H-1 (pivot fill-0 ≠ data; SO H-1 TERCATAT 0 + naik tetap berlabel; H=1 memakai penutupan bulan lalu per-pasangan). Turun Drastis + ambang Drastis global + seluruh analisa CEK lain TIDAK tersentuh; dampak GR & PCS dinilai per pasangan×SATUAN (4.IN satuan GR tak menutup label PCS). ANALISA "COM Tinggi/Rendah" DIHAPUS TOTAL: segmen CEK, opsi filter, warna sel, legend, spinbox AMBANG COM (Filter Tk/Qt + pra-pipeline), footer popup "d(H) vs median" — semua dibongkar; modul pustaka com_analisa + settings shared_state tetap utuh (tanpa konsumen); data mentah COM (kolom popup, 6.PEMAKAIAN (COM) tab Pivot) tetap. Regression gate: test_naik_drastis_v32347.py 46/0 DIGERBANGKAN CI; 28 gerbang 1322/0/6skip · ui_redesign 1824/0 · ruff 143 = baseline.
- **v3.23.46 — DEEP AUDIT FIX — 23 fix terverifikasi audit 3 arah**: salin baris tampil display-rows (tabel ber-separator) · toggle ✓ tak lompat-balik popup Find (roles) · resto baseline dirty per-field · re-attach popup Tool|Frameless · closeEvent anti-zombie · bocoran menu/dialog/filter dihapus · pivot resto/source preserve + busy guard · kategori order anti-race · Excel WinError 5 ramah · LogTap lock · cap 5000 match per-tabel lintas-tick aktif (bug v3.23.31).
- **v3.23.45 — DEEP UX FIX (5 pekerjaan, master task user)**: (P1) **Ctrl+F tak melompat balik** — klik baris lain setelah mencari tidak lagi direbut kembali ke hasil lama: emitter pewarnaan (baris aktif/zebra/highlight) kini memancarkan `dataChanged` dgn `roles=[BackgroundRole]` (murni visual) dan popup Find mengabaikan perubahan roles-visual (`_FIND_VISUAL_ROLES`) — rescan hanya saat ISI DATA berubah (edit H/✓/refresh; roles kosong tetap rescan — kompatibel emitter lama). (P2) **Pivot sinkron seleksi dua arah** — klik/keyboard satu panel → baris pasangan panel satunya ikut disorot; identitas baris stabil `__iid` (bukan indeks, peta di-refresh tiap render); guard reentrancy tanpa ping-pong; `NoUpdate` → copy satu sel tetap satu sel. (P3) **Lifecycle popup Ctrl+F** — pindah tab utama / sub-tab Nominal menutup popup bersih (highlight semua tabel target + timer debounce/scan/rescan + generation guard + query + `_ACTIVE`); Ctrl+F selalu menyasar tabel tab aktif (pivot = kedua panel, nominal = sub-tab aktif); popup ber-parent jendela pemilik (tak tertelan) + re-attach saat reuse (tak terkubur di dialog layar penuh). (P4) **Konfirmasi Reload Config** — dirty hanya field form menunggu tombol (kategori manual autosave TAK dirty); dialog "Ada perubahan konfigurasi yang belum disimpan…" default **Batal**; Muat Ulang vs Batal; `_load_current` validate-then-apply (file rusak → form tak tersentuh, tak setengah-update); baseline bersih pasca reload/simpan/terapkan. (P5) **Layar penuh SEMUA tab analisis** via helper reusable `TableFullscreenHost`: Pivot Table (KEDUA panel + freeze-pane + scroll-sync + seleksi-sync dalam SATU jendela) · Deviasi GR/PCS · Radar Anomali · Rekap Selisih IN · Nominal Deviasi (tabel SUB-TAB AKTIF) · Follow Up · Rincian PO — objek asli di-reparent (state tabel utuh: filter/kolom/sort/scroll/seleksi/highlight), Escape/✕/⤢ Kembali memulangkan, idempoten, Ctrl+F lokal hidup di dalam jendela layar penuh. Regression gate: test_ux_deep_v32345.py 93/0+2skip DIGERBANGKAN CI; seluruh logika bisnis tak tersentuh; seluruh suite 0 FAIL · ruff 143 = baseline.
- **v3.23.44 — FIX PRESISI TAMPILAN "Rasio Satuan"**: rasio pecahan MULTI-DESIMAL kini tampil TANPA pembulatan — temuan pasca-merge: sampel 32.24 real memuat rasio `500000.004` yang berpotensi tampil `500.000,0` (bukan nilai presisi). Formatter baru `_fmt_rasio` (gaya Indonesia, repr shortest round-trip): `500000.004` → `500.000,004`; bulat tetap `5.400`; pecahan 1-desimal paritas lama `25,5`. Perhitungan dekomposisi TETAP rasio asli (float peta utuh); qty/sisa (hasil hitung, rawan residu float) tetap 1 desimal paritas `_fmt_num` engine. Rantai presisi utuh end-to-end: header asli 42.05/32.24 → peta round-trip → kolom → 📈 Analisa + export Excel IDENTIK. Mapping 32.24/42.05, guard konflik, lookup PO Menunggu, kolom numerik & seluruh perhitungan lama utuh. Rilis EXE v3.23.44 via tag (build CI memang hanya jalan pada tag `v*`). Regression gate: test_rasio_presisi_v32344.py 34/0 DIGERBANGKAN CI; seluruh suite 0 FAIL · ruff 143 = baseline.
- **v3.23.43 — FIX SATUAN BESAR + KOLOM "Rasio Satuan"**: mapping satuan terkecil file 32.24 diperbaiki — kolom sumber yang benar adalah `Satuan (Unit#1)` (header ASLI export 32.24 real; kini kandidat UTAMA KOL_TERKECIL, alias lama tetap fallback; mapping 42.05 tak berubah). Kolom baru **Rasio Satuan** tepat setelah "Selisih IN (Satuan Besar)" di tabel + 📈 Analisa + export Excel: rasio kemasan yang BENAR-BENAR dipakai, format `1 KARTON = 5.200 GR` (tanpa hardcode — dari conversion map). Rasio pasangan konflik antar baris sumber DIBUANG dari konversi (jangan menebak — kolom menampilkan `-`; kemasan valid lain tetap dipakai; lookup PO Menunggu first-win tak berubah). Kolom numerik & seluruh perhitungan lama utuh. Regression gate: test_rasio_satuan_v32343.py 52/0 DIGERBANGKAN CI; seluruh suite 0 FAIL · ruff 143 = baseline.
- **v3.23.42 — KOLOM "Selisih IN (Satuan Besar)"**: tab 📤 Rekap Selisih IN menampilkan uraian kemasan terbesar di KANAN Selisih IN — "15.600 GR" → "3 KARTON", "5.400 GR" → "1 KARTON 200 GR" (rasio HANYA dari conversion map audit 42.05+32.24, per-barang, tanpa hardcode) di tabel + mode 📈 Analisa + export Excel (judul & nilai string IDENTIK UI). Konversi dihitung HANYA bila satuan baris rekap TERBUKTI = satuan dasar peta — rekap KG vs dasar GR / peta kosong / dasar tak diketahui → nilai asli + satuan baris (jangan menampilkan angka kemasan keliru); nol → "0 GR"; tanda minus di hasil keseluruhan; residu floating-point dinolkan. Kolom numerik "Selisih IN" + seluruh rumus lama TIDAK disentuh (lapisan presentasi); kontrak payload analisa 5-tuple dipertahankan (rows_besar kunci terpisah — Tk legacy aman); Tk kini menyimpan audit_result (parity konversi). Regression gate: test_satuan_besar_v32342.py 73/0 DIGERBANGKAN CI (18 skenario task + engine/payload/analisa/export/render Qt); seluruh suite 0 FAIL · ruff 143 = baseline.
- **v3.23.38 — LAZY TABS**: tab non-aktif menunda muat sampai dibuka — settle pasca-pipeline @900k 12.55→1.52s (8,3× · −88%), peak RSS −10%, final RSS −20%, perpindahan tab tetap ~0.02s; hasil per view IDENTIK (zero logic change, paritas full-suite 0 FAIL).
- **v3.23.41 — STALE-CACHE KATEGORI MANUAL + FOLLOWUP ORPHAN + CI-2 (10 FIX)**: KategoriManual memutasi KATEGORI append1_df in-place (id objek tetap) → 4 cache basi dibersihkan — fast-path ⧩ Nominal kini dihitung ulang pasca perubahan kategori (bukan result_raw lama) · Deviasi GR/PCS refresh tabel (bukan hanya combo) · Radar terdaftar penerima broadcast kategori manual · followup_resolved.json orphan disinkronkan (toggle re-add mulai MENUNGGU, bukan mewarisi SELESAI; clear() guard kedua sisi). Ronde CI-2: traceback render minus diperbaiki (konsisten_cells/fluktuatif_cells = list string row-id — ValueError unpack menghentikan _render_minus, traceback aktual CI) · radar membatalkan worker lama saat dataset berganti/kosong · follow-up terkunci saat impor/export (checkbox ✓ + Kosongkan) · status jujur saat persist gagal (tanpa "✓ berhasil" palsu) · SharedPivotCache epoch anti re-entry (pivot kategori lama dari worker in-flight tak bisa masuk kembali pasca invalidasi). Regression gate: test_kategori_stale_v32341.py 25/0 KINI DIGERBANGKAN CI (dulu yatim) + test_worker_inflight_v32341.py BARU 39/0 (pre-fix GAGAL dgn traceback PERSIS CI); seluruh suite 0 FAIL · ruff 143 = baseline.
- **v3.23.40 — AUDIT PERF LANJUTAN (9 FIX P0-P3)**: fast-path ⧩ Nominal Per Resto 23× (0,897→0,039 s, render identik) · buka tab Deviasi −20% (com_gap_map vektor, output identik) · guard identitas dataset 5 view anti double-compute · radar kategori vektor · kunci sort unique-first · minus-scan followup vektor · row_colors minus O(n²) diangkat · share hitung_nominal_pairs + memo harga · retensi wrap-cache & throttle resize dicoba-digugurkan (RAM menang). Zero regression: parity 110/0 + engine 23/0 + suite penuh 0 FAIL (lihat docs/PERF_AUDIT_v3.23.40.md).
- **v3.23.39 — CI FIX (2a-03)**: statusbar badge anti-clip lintas font-metrics — pady tetap (kavitas 18px, margin 0) → fill=y (kavitas penuh 32px); visual identik @100%, robust fontconfig runner apa pun.

## Lisensi

Internal — porting pipeline Power Query M untuk monitoring stok resto.
