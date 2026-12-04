# DEEP AUDIT — FILTER ⧩ & VISIBILITAS KOLOM DEViasi GR / DEViasi PCS (v3.23.9)

Laporan wajib master task **"DEEP BUG FIX & BUG HUNT — STOCK MONITORING
v3.23.8 → perbaikan v3.23.9 — DEViasi GR / DEViasi PCS FILTER & COLUMN
VISIBILITY"**. Branch: `quality/v3.23.9-filter-column-deepfix`
(basis `main` @ `1a1e055` = v3.23.8). Semua bug **direproduksi dulu
(probe) → diperbaiki → dibuktikan tak terjadi lagi (probe ulang +
regresi permanen + bukti visual VLM)**.

---

## 1. Kondisi sebelum perbaikan (baseline main 1a1e055)

Keluhan inti user: *"Memperbaiki filter pada tab Deviasi GR dan Deviasi
PCS … Memastikan semua kolom bisnis dapat ditampilkan dan diatur dengan
benar, khususnya Rank, Dev to BOM%, Sistem, Satuan, Nominal, dan Dev.
Bulan Lalu … deep bug hunt seluruh interaksi … regression test yang
benar-benar menguji interaksi UI."*

Audit menemukan 3 kelompok akar masalah (semua direproduksi):

| # | Gejala yang dirasakan user | Reproduksi (probe) |
|---|---|---|
| F1 | Filter Resto dipakai → popup dibuka lagi → **nilai resto lain LENYAP**; pilihan tak bisa diganti tanpa ✕ Reset Filter | `probes/probe_repro_v332.py` P1: sebelum filter popup menawarkan 12 nilai → setelah `Resto=[R-ALPHA]` popup hanya menawarkan **1 nilai** (11 lenyap) |
| F2 | Filter aktif → popup dibuka-tutup → **filter hilang diam-diam** | P5: seleksi `[]` (0 baris disengaja) → buka-tutup popup → state `[]` berubah `None` tanpa aksi user |
| F3 | "Pilih Semua" saat sedang mencari (search) → **filter malah dilepas** | P6: subset terlihat tercentang → apply menganggap "semua" → `None` |
| F4 | Satu alur (Pilih Semua → Selesai) memicu **refresh 2×** | probe#2 P7: callback `_hf_apply` terpanggil 2× `(Resto, None)` |
| F5 | **Esc tidak bisa membatalkan** — semua jalur tutup menerapkan | probe#2 P8: uncheck semua → tutup → filter `[]` diterapkan paksa |
| F6 | Klik di luar popup **tidak menutup** popup | probe#2 P9: klik posisi (-50,-50) → popup tetap terbuka |
| F7 | Ketik di kolom cari → **centang yang baru diubah hilang** | audit kode `_populate` (rebuild dari state aktif per ketikan) |
| C1 | Menu ◱ Kolom (toolbar) **tidak sinkron** dengan tabel — kolom yang disembunyikan otomatis tampak TERCENTANG | probe#2 C1: viewport 1024 → 4 kolom auto-hidden aktual, tapi menu membaca `_hidden_cols` = kosong (semua tampak tercentang) |
| C2 | Klik PERTAMA kolom auto-hidden **tidak menampilkan** (harus klik 2×) | probe#2 C2: klik-1 'Satuan' → kolom tetap tersembunyi (malah masuk `_hidden_cols`) |
| C3 | "Tampilkan semua kolom" toolbar **menampilkan kolom sampah** `__iid`/`__fp` (md5) | probe#1 C3: setelah pilihan menu toolbar, `__iid` & `__fp` menjadi visible |
| C4 | Kolom disembunyikan otomatis **diam-diam tanpa indikator** | probe#1 C4: footer tidak menyebut apa pun |
| C5 | Rank & Dev to BOM% **hilang duluan** di layar 1024 | probe ulang: loop anti-elide menyembunyikan ke-6 kandidat narrow_hide — Rank & Dev to BOM% di tengah urutan jadi korban |
| C6 | Dua mekanisme menu kolom **saling menimpa state** (toolbar `_hidden_cols` vs klik-kanan `_user_cols`) | probe#2 C6 + audit kode: hide via klik-kanan → refresh → kolom hilang dari menu toolbar; hide via toolbar → kolom hilang dari menu klik-kanan |
| X1 | CEK ▾ "Reset" lalu "Selesai" = **refresh ganda** | probe (spy jalur captured-callback tombol): 2× `on_change(None)`; Tk menutup popup saat Reset, Qt tidak |
| X2 | Footer indikator kolom (fitur baru v3.23.9-a) **menumpuk ganda** | bukti visual VLM + probe `count(marker)==2`: `'… · 2 kolom disembunyikan otomatis (…) · 4 kolom disembunyikan otomatis (…)'` |

## 2. Akar masalah yang terbukti

### 2.1 Filter popup (P0) — `_HeaderFilterMenu._build_counts` membaca `model.dataframe`

`model.dataframe` adalah **hasil filter SUDAH-AKTIF** (termasuk filter
kolom itu sendiri). Popup karenanya hanya menawarkan nilai yang lolos
filter kolomnya sendiri → F1. Helper parity Tk `_filtered_pivot` tidak
bisa dipakai engine headless Qt karena membaca atribut VIEW
(`self._col_sel`/`self._kategori_sel`) yang tidak dimiliki
`DeviasiEngine` Qt — inilah kenapa jalur df dipakai saat migrasi.

### 2.2 Semantik popup ambigu

- `_apply` membandingkan "semua tercentang" terhadap **jumlah item yang
  TERLIHAT** (`self._list.count()`), bukan populasi nilai: 0 item ==
  "semua terpilih" → F2; item tersaring search == "semua" → F3.
- `hideEvent` SELALU `_apply()` → F4 (dobel dgn tombol) + F5 (Esc
  menerapkan).
- `mousePressEvent` menelan event di luar rect → F6.
- `_populate` dibangun ulang per ketikan search dari state AKTIF → F7.

### 2.3 Visibilitas kolom — dua sumber kebenaran

- `DeviasiViewQt._hidden_cols` (menu toolbar) TIDAK PERNAH diperbarui
  oleh auto-hide responsif `DataTable._auto_columns` (narrow_hide) →
  C1; toggle menu toolbar menulis `setColumnHidden` + `_hidden_cols`
  dengan arah kebalikan dari intensi user utk kolom auto-hidden → C2;
  loop pasang-pasangnya ikut me-unhide `__iid`/`__fp` → C3.
- Menu klik-kanan (generik DataTable) memakai `_user_cols` — state
  BERBEDA → C6: pilihan satu jalur tidak terlihat jalur lain, dan
  `visible_cols` yang di-passing `set_dataframe` mengecualikan kolom
  pilihan user jalur lain (kolom lenyap dari menu sama sekali).
- Tanpa indikator → C4. Urutan `narrow_hide` menempatkan Rank & Dev to
  BOM% di tengah kandidat → C5.

### 2.4 Interaksi lanjutan

- CEK ▾: `_reset` menerapkan `on_change(None)` tanpa menutup popup
  (Tk: `withdraw`) → "Selesai" berikutnya menerapkan ulang → X1;
  `_commit` tidak idempoten (buka + Selesai tanpa perubahan = refresh
  sia-sia).
- Footer note: pemotongan `split(" · " + marker)` tidak pernah cocok
  karena angka jumlah berada di antara pemisah dan marker
  (`" · 2 kolom disembunyikan…"`) → X2.

## 3. Langkah reproduksi tiap bug (ringkas, jalur user)

1. **F1/F2 (P0)**: buka Deviasi GR → klik funnel ⧩ Resto → centang 1
   resto → Selesai → klik funnel Resto lagi → hanya resto itu yang
   tersedia; ganti resto harus lewat ✕ Reset Filter. Varian 0-baris:
   uncheck semua → Selesai (0 baris) → buka-tutup popup → filter
   hilang sendiri.
2. **F3**: aktifkan filter Resto 1 nilai → buka popup → ketik resto
   lain di cari → "☑ Pilih Semua" → filter malah DILEPAS.
3. **F4**: buka popup → "☑ Pilih Semua" → "Selesai ✓" → refresh jalan
   2× (terlihat dari spinner/footer berkedip 2×; probe: callback 2×).
4. **F5**: buka popup → uncheck beberapa nilai → tekan Esc → filter
   berubah (harusnya batal).
5. **F6**: buka popup → klik di tabel (di luar popup) → popup tetap
   menutupi tabel.
6. **F7**: buka popup → uncheck 1 nilai → ketik di cari → centangan
   tadi kembali (perubahan dibuang).
7. **C1/C2**: kecilkan window ke 1024 (kolom sekunder auto-hidden) →
   tombol ◱ Kolom toolbar → kolom tersembunyi TAMPIL TERCENTANG → klik
   kolom itu → tidak muncul (klik kedua baru muncul).
8. **C3**: ◱ Kolom toolbar → "Tampilkan semua kolom" → kolom `__iid` /
   `__fp` (teks md5) muncul di ujung kanan tabel.
9. **C5**: window 1024 zoom 100% → kolom Rank & Dev to BOM% ikut
   lenyap (auto-hidden) padahal kolom analisis.
10. **X1**: tombol CEK ▾ → Reset → Selesai ✓ → tabel refresh 2×.
11. **X2**: render (footer ber-note) → ◱ Kolom → Tampilkan semua →
    kembali Otomatis + resize → note duplikat di footer.

## 4. File & fungsi yang diubah

| File | Perubahan |
|---|---|
| `src/business/deviasi_engine.py` | **BARU** `DeviasiEngineMixin._filtered_pivot_st(st, exclude_col)` — varian MURNI `_filtered_pivot` (state via dict `st` kontrak `_prepare_rows`; mask satuan+KATEGORI+AKTIF+CEK+⧩-lain PERSIS urutan/semantik `_prepare_rows`) |
| `src/ui_qt/widgets.py` | `_HeaderFilterMenu` KONTRAK BARU (docstring 4 poin): jalur PROVIDER `_hf_values` + fallback df lama; empty-state `_empty_lbl`; apply vs populasi `_counts` + idempoten `_same_sel`; dirty-tracking `itemChanged`; `hideEvent` apply-bila-dirty; `keyPressEvent` Esc=batal; `_finish` (Selesai/klik-luar=apply+tutup); `mousePressEvent` klik-luar menutup; search `setHidden` (centang item tersembunyi dipertahankan; `_HF_SEARCH_ROLE`); `_select_all` hanya item terlihat (Excel "Select All Search Results"); `_only_search`. `DataTable.setup_header_filters(+values_fn)`; `_hf_values`; `auto_hidden_columns()`; signal `auto_hide_changed`; `_auto_columns` paksa `__*` hidden + emit signal |
| `src/ui_qt/views/deviasi_view.py` | Engine binding `_filtered_pivot_st`; `_filter_state()` (satu sumber state); `_hf_values()` provider popup; `setup_header_filters(…, values_fn)`; **DIHAPUS** `_hidden_cols` + `_open_column_menu` (toolbar ◱ Kolom → menu generik `DataTable.open_column_menu`); `visible_cols` = seluruh COLUMNS; `narrow_hide` tanpa Rank/Dev to BOM%; footer indikator `_refresh_footer_hidden_note` (potong dari `·` terakhir sebelum marker + satu jalur pemasangan); `CekFilterMenu._reset` apply+close; `CekFilterButton._commit` idempoten |
| `test_filter_column_deep.py` | **BARU** — 54 cek regresi permanen (lihat §7) |
| `tools/screenshot_filter_column.py` | **BARU** — 12 bukti visual (lihat §9) |
| `run_tests.sh`, `ruff.toml`, `.github/workflows/release-windows.yml` | wiring suite + tool baru + step CI + artifact |

## 5. Solusi teknis (ringkas)

1. **Provider nilai popup AutoFilter-Excel**: daftar nilai = nilai
   TERFORMAT engine (`_format_col_series` — persis nilai yang
   dicocokkan `filter_disp_mask` saat apply → WYSIWYG + konsisten)
   dari pivot yang lolos **filter LAIN** (kolom sendiri dikecualikan).
   KATEGORI + AKTIF/NON + CEK multi-pilih + ⧩ kolom lain dihormati;
   GR/PCS tetap terisolasi satuan; nilai terpilih yang tersaring
   filter lain TETAP tampil (count 0, "tersembunyi — lepas filter
   lain") — tidak hilang dari state diam-diam.
2. **Semantik apply eksplisit**: semua nilai populasi tercentang →
   filter dilepas; sebagian → filter subset; kosong → 0 baris
   (disengaja); populasi kosong → empty-state (apply no-op). Satu
   callback per interaksi + idempoten (tak berubah → tak refresh).
   Esc = batal; Selesai & klik-luar = terapkan.
3. **Satu sumber kebenaran visibilitas**: seluruh kolom bisnis
   ditawarkan; penyembunyian hanya oleh (a) responsif otomatis
   (narrow_hide — kini TANPA Rank & Dev to BOM%) atau (b) override
   user via menu generik; status menu = `isColumnHidden` aktual;
   indikator footer + signal `auto_hide_changed`.
4. **CEK ▾ parity Tk**: Reset = apply + tutup; commit idempoten.

## 6. Perbandingan sebelum ↔ sesudah (bukti probe)

| Probe | Sebelum (main 1a1e055) | Sesudah (branch) |
|---|---|---|
| P1 popup Resto pasca filter 1 resto | **1 nilai** (11 lenyap) | **9 nilai** utuh (hanya resto terpilih tercentang) — VLM verifikasi visual: 9 nilai + jumlah per nilai |
| P2 ganti resto via popup | tidak bisa (nilai lain absen) | bisa (B2/B2b hijau) |
| P5 buka-tutup popup 0-baris | filter `[]` → `None` diam-diam | filter `[]` TETAP `[]` (B7/B7b) |
| P6 Pilih-Semua + search | filter dilepas (`None`) | subset `{terpilih, hasil-search}` (B20) |
| P7 callback per alur PilihSemua+Selesai | 2× | 1× (B16); tanpa perubahan 0× (B17) |
| P8/P9 Esc & klik-luar | Esc menerapkan; klik-luar tak menutup | Esc batal (B15); klik-luar menutup+menerapkan (B18) |
| C1 status menu vs aktual @1024 | 4 kolom auto-hidden tampak tercentang | sinkron 100% (C2) |
| C2 klik-1 kolom auto-hidden | tetap tersembunyi | TAMPIL (C3) |
| C3 __iid/__fp setelah Tampilkan-semua | visible (sampah md5) | tetap hidden (C4) |
| C5 Rank & Dev to BOM% @1024 & 800 | auto-hidden | TIDAK PERNAH auto-hidden (C7) |
| C4 indikator kolom tersembunyi | tidak ada | footer "N kolom disembunyikan otomatis (◱ Kolom → Tampilkan semua)" — persis 1× (C10 + VLM) |
| X1 CEK ▾ Reset→Selesai | 2× refresh | Reset menutup + total 2 callback utk 2 AKSI berbeda (G6) |
| X2 footer note | menumpuk ganda | persis 1 catatan (probe count=1) |

## 7. Daftar & hasil test

| Suite | Hasil |
|---|---|
| **test_filter_column_deep.py (BARU)** — §A fixture edge · §B filter popup nyata B1-B22 (nilai tetap tersedia, ganti pilihan, PCS multi-satuan ikut Satuan bukan Resto sendiri, CEK exclude-self + ikut Resto + state dipertahankan, Pilih Semua melepas, uncheck semua = 0 baris, 0-baris tak reset, format Indonesia, counts = populasi, KATEGORI, AKTIF/NON per-barang, isolasi GR/PCS, unicode/whitespace/leading-zero/mixed-case, NaN→'-', Esc batal, Selesai 1×, no-op 0×, klik-luar, search pertahankan centang, PilihSemua-search = subset, empty-state, parity `_filtered_pivot_st`↔`_prepare_rows`) · §C kolom C1-C10 · §D race D1-D4 · §E separator×filter E1-E2 · §G interaksi lanjut G1-G7 (Tanggal H + PCS sync, deep-link fokus, fullscreen, copy clipboard, ganti dataset + filter aktif, CEK ▾ menu, sort teks) | **54 PASS · 0 FAIL · 1 SKIP** (B14b '—' absen di fixture — skip jujur) |
| test_filter_qt.py (parity filter + race) | 40 PASS · 0 FAIL · 1 SKIP |
| test_header_ux_perf.py (§K klik funnel, §S separator, §P performa) | 34 PASS · 0 FAIL |
| test_ui_qt.py (10 tab + mock + followup + popup + export + thread) | 58 PASS · 0 FAIL |
| test_ui_layout.py (responsiveness 10 tab) | 22 PASS · 0 FAIL |
| test_zoom_fit.py (zoom 70-120 × 3 resolusi × fit + loading) | 32 PASS · 0 FAIL |
| test_calc_audit.py (engine calc 71 cek) | 71 PASS · 0 FAIL |
| test_engine_parity.py (Tk↔Qt parity) | 23 PASS · 0 FAIL |
| py_compile (src + suite + tools) | OK |
| ruff (gerbang CI maks 201) | **118** < baseline main 120 |

## 8. Screenshot bukti (12 + 1 skip jujur — `tools/screenshot_filter_column.py`, artifact CI `ui-filter-column-v3.23.9`)

| File | Bukti |
|---|---|
| 01/04 deviasi GR/PCS sebelum filter | tabel termuat penuh, funnel dalam sel header |
| 02/05 sesudah filter resto | tabel tersaring 1 resto (footer "20 dari 200") |
| 03/06 popup dibuka kembali | **SEMUA nilai resto tetap ditawarkan** (9 resto + jumlah per nilai, hanya terpilih tercentang) — bukti visual fix P0, diverifikasi VLM |
| 07 multi-kolom popup Satuan | SKIP jujur — fixture pipeline single-satuan di PCS; bukti multi-satuan (PCS/BOTOL/pcs) ada di test B3/B3b/B3c |
| 08/08b nol baris + popup tak reset | footer 0-baris + popup menawarkan nilai populasi (tak reset diam-diam) |
| 09 semua kolom aktif | 17 kolom bisnis tampil, `__iid`/`__fp` tetap tersembunyi (teks-bukti: True) |
| 10 footer indikator @1024 | "4 kolom disembunyikan otomatis (◱ Kolom → Tampilkan semua)" — VLM: persis SATU kali |
| 11 close-up Rank + Dev to BOM% ×2 | kolom analisis terlihat @1024 (nilai Rank 1,2,3…; persen Dev to BOM%) |
| 12 menu ◱ Kolom pasca resize+zoom | daftar kolom dgn centang = visibilitas aktual; TANPA entri `__iid`/`__fp` (VLM verifikasi) |

**Verifikasi VLM** (z-ai vision): popup-reopen = "9 nilai resto, hanya
R-GAMMA tercentang, jumlah per nilai" ✓; footer = "N=4, muncul persis
satu kali" ✓; menu kolom = "bersih — tidak ada kolom sampah/internal
ter-expose" ✓.

**Catatan jujur pengujian offscreen vs Windows**: popup `Qt::Popup`
dan hover/klik nyata hanya terjadi penuh di windowing produksi
(Windows). Gate memakai jalur handler + event sintetis ke viewport +
bukti visual `grab()` (pola v3.23.8 yang sudah terbukti); kontrak
Esc/Selesai/klik-luar diuji via `keyPressEvent`/`mousePressEvent`
sintetis + `close()` jalur nyata.

## 9. Temuan yang belum terselesaikan (jujur)

1. **Provider nilai popup belum dipasang di view lain** (nominal×3,
   radar, rekap-IN, followup, rincian-PO masih fallback df — popup
   mereka memuat nilai hasil filter kolom sendiri; perilaku SAMA
   dgn sebelumnya, bukan regresi). API generik `values_fn` sudah
   tersedia — adopsi per view butuh provider engine masing-masing
   (di luar scope task ini yang memfocus Deviasi GR/PCS).
2. **B14b SKIP**: nilai '—' (Dev to BOM% BOM-0) tidak ada di fixture
   sintetis — jalur filter-nya identik dgn B14 ('-') yang hijau;
   data produksi user memuat kasus ini (laporan v3.23.5).
3. **Bukti visual 07 multi-satuan** memakai fixture pipeline
   single-satuan → di-skip; bukti fungsional ada di B3 (PCS/BOTOL/pcs
   + trailing-space 'GR ').
4. **Elision header di mode "Tampilkan semua" @1366**: 17 kolom
   dipadatkan proporsional — sebagian judul ter-elide (perilaku
   by-design task v3.23.7 §3: elisi diterima bila kandidat sekunder
   habis; tooltip menampilkan teks utuh).
5. Tk (jalur referensi) popup `_col_values` belum memakai
   `_filtered_pivot_st` — Tk tetap memakai `_filtered_pivot` lama
   (tanpa filter AKTIF/NON + CEK pada daftar nilai). Qt kini LEBIH
   ketat (sesuai kontrak task); penyelarasan Tk menyusul bila diminta
   (jalur Tk = referensi regresi, bukan produksi).

## 10. Status akhir per acceptance criteria

| Kriteria | Status | Bukti |
|---|---|---|
| Filter GR bekerja benar | ✅ | §B hijau (GR tab) |
| Filter PCS bekerja benar | ✅ | B3/B12 + §G5 (PCS tab) |
| Pilihan filter tetap tersedia saat popup dibuka ulang | ✅ | B1/B2/B4a + VLM shot 03 |
| Filter dapat diganti tanpa reset seluruh tabel | ✅ | B2/B2b |
| Filter nol baris tidak reset sendiri | ✅ | B6/B7/B7b |
| Filter multi-kolom konsisten (AND) | ✅ | B3b/B4b/B9 + test_filter_qt B09 |
| Reset tidak merusak state lain | ✅ | D2 + test_filter_qt §E |
| Rank tersedia & dapat ditampilkan | ✅ | C1/C7/C8 (tidak pernah auto-hidden) |
| Dev to BOM% tersedia & dapat ditampilkan | ✅ | C1/C7/C8 |
| Kolom lain dapat ditampilkan kembali | ✅ | C3/C4/C5/C6 |
| Menu Kolom sinkron dgn visibilitas aktual | ✅ | C2 + VLM shot 12 |
| Resize & zoom tidak merusak preferensi | ✅ | C8/C9 + test_zoom_fit 32/32 |
| Sort, separator, follow-up, popup detail, deep-link tetap benar | ✅ | G2/G7 + §E + test_header_ux_perf §S 34/34 + test_ui_qt 58/58 |
| Tidak ada regresi tab lain | ✅ | test_ui_qt/layout/zoom_fit/calc/parity semua hijau |
| Semua test relevan lulus | ✅ | 9 suite + py_compile + ruff 118<201 |
| Bukti visual aplikasi | ✅ | 12 screenshot + verifikasi VLM (offscreen; Windows via CI artifact yang sama) |
| Laporan audit akhir tersedia | ✅ | dokumen ini |

## 11. Klasifikasi objektif

| Kelas | Temuan |
|---|---|
| **P0** | F1 popup kehilangan nilai (filter tak bisa diganti) · F2 filter 0-baris reset diam-diam · C1+C2 menu kolom toolbar basi + klik pertama tak menampilkan |
| **P1** | F3 Pilih-Semua+search melepas filter · F4 refresh ganda ⧩ · F5 Esc menerapkan · F7 search buang centang · C3 __iid/__fp tampil · C5 Rank/DevBOM hilang duluan · C6 dua mekanisme menu · X1 CEK ▾ refresh ganda · X2 footer note ganda |
| **P2** | F6 klik-luar tak menutup · C4 tanpa indikator kolom tersembunyi |
| **P3** | provider values_fn belum diadopsi view lain (terdokumentasi §9) |

Semua P0/P1/P2 yang termasuk scope task (Deviasi GR/PCS + komponen
bersama) **diperbaiki dan dibuktikan**. P3 terdokumentasi sebagai
pekerjaan lanjutan.
