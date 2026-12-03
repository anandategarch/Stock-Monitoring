# LAPORAN AUDIT & IMPLEMENTASI — ZOOM CONTROL, DEFAULT 70%, FIT-TO-SCREEN & UNIFIED LOADING UX (v3.23.7)

- **Task**: v3.23.7 — ZOOM CONTROL, DEFAULT 70%, FIT-TO-SCREEN & UNIFIED LOADING UX (16 seksi spesifikasi user).
- **Branch**: `quality/v3.23.7-zoom-fit-progress` (baseline main `a19c156` @ v3.23.6).
- **Aturan emas**: formula bisnis / sumber data / kategorisasi / urutan pipeline / logika filter engine / hasil pivot/deviasi/nominal/rekap-IN/radar/followup/rincian-PO / struktur export **TIDAK DISENTUH** — perubahan hanya zoom, layout, kolom tampilan, dan progress feedback. Bukti: seluruh suite bisnis hijau identik (lihat §10).
- **Dokumen ini**: laporan wajib task §10 — kondisi sebelum, implementasi zoom, perubahan default, tombol & shortcut, fit-to-screen per tab, strategi fit-to-width, filter header, loading progress, screenshot, hasil regression, perubahan file, temuan tersisa.

---

## 1. KONDISI SEBELUM (baseline v3.23.6)

| Aspek | Kondisi v3.23.6 | Akar masalah |
|---|---|---|
| Default zoom startup | 80% (`win._zoom.set_level(80)` di `main()`; parity `UI_ZOOM` Tk lama 0.8) | User ingin 70% agar tabel lebar muat layar laptop |
| `ZoomManager.reset()` | kembali ke **100%** | `reset()` hardcode 100 — tidak konsisten dengan default 80 sekalipun |
| Kontrol zoom di toolbar | TIDAK ADA — hanya shortcut tersembunyi (Ctrl+wheel, Ctrl±, Ctrl+0) | zoom.py hanya eventFilter + shortcut; user "tidak tahu bisa zoom" |
| Zoom mengubah | **hanya font-size QSS** | `build_qss()` substitusi string font-size saja — ikon, padding tombol, tinggi baris tetap (task §6: "jangan zoom hanya mengubah font") |
| Metrik fit kolom | `pad=26px` & `min_w=84px` **fixed** di semua zoom | `_auto_columns` tidak membaca `current_font_px()` → 16 kolom deviasi Σfloor 1.396px > viewport 1.320px @1366 z80 → **scrollbar horizontal** |
| Tabel rekap Selisih IN @1024 | Σ kolom **1.320-1.342px** vs viewport 978px → scrollbar 340px+ | `narrow_hide` hanya 2 kolom (`Kode IT/RI`, `Catatan Audit`) dan keduanya memang sudah tidak tampak → **tidak ada kandidat untuk disembunyikan** |
| Tabel Config @1024 | meluap 1px (573 vs 572) — scrollbar tipis | ambang refit `resizeEvent` 24px + munculnya scrollbar vertikal mengubah viewport ±14px **tanpa resizeEvent** |
| Pemicu sembunyi kolom | Σfloor dini | kasus "Σfloor ≤ avail tapi Σfinal > avail" (sisa 1-15px setelah pass-2 tanpa slack) lolos → scrollbar 1-15px |
| Tombol ↔ Auto-Fit (deviasi/nominal/rincian) | **AttributeError `_fit_cache`** setiap klik | field dihapus audit v3.23.5 tapi 3 call-site `.clear()` tersisa |
| Klik-kanan tabel Radar | **DUA menu beruntun** (salin → deep-link) | DataTable pasang handler konteks default; radar memasang handler kedua tanpa disconnect |
| Loading pipeline | progress indeterminate + KPI waktu (ada, baik) | tanpa nama tahap aktual — user tidak tahu "sedang apa" |
| Muat file deviasi bulanan | teks tunggal `Memuat N file…` | worker tanpa progress per-file, tanpa statistik gagal, **tanpa guard klik-ganda** |
| Compute deviasi/pivot (ganti filter) | tanpa indikator lokal apa pun | `_busy` hanya flag internal |

Bukti probe geometri (dataset mock, 12 kombinasi 3 resolusi × 4 zoom): **scrollbar horizontal tertinggal di deviasi GR/PCS (1366@80 +76px; 1024 semua zoom 340-420px), rekap Selisih IN (1024 +342px), Config (1024 +1px)**.

---

## 2. IMPLEMENTASI ZOOM (task §2)

### 2.1 Default startup 70%

- `zoom.py`: konstanta baru `DEFAULT_PCT = 70`. `ZoomManager.__init__` kini **menerapkan 70% langsung di konstruktor** (`self._pct = DEFAULT_PCT; self._apply()`) — MainWindow membangun toolbar/tabs/statusbar lebih dulu sehingga aman.
- `main()` di `app.py`: baris `win._zoom.set_level(80)` **dihapus** (dulu sumber default 80%).
- **Tanpa persistensi zoom** — cold startup selalu 70% berapa pun zoom sesi sebelumnya (tidak ada baca/tulis settings.json untuk zoom — sesuai permintaan "tidak dipengaruhi zoom sesi sebelumnya").
- `reset()` kembali ke **70%** (bukan 100%): guard awal `if self._pct == DEFAULT_PCT: return`.
- Batas tetap: MIN 70 / MAX 200 / STEP 10.

### 2.2 Tombol toolbar [ − ][ 70% ][ + ][ Reset ]

Ditambahkan di toolbar utama (kanan, setelah 💾 Export Excel + separator):

- **−** (QToolButton 30px): `zoom(-1)`; **disabled @70%**; tooltip "Perkecil tampilan 10% (Ctrl+− / Ctrl+scroll). Batas bawah 70%."
- **Label persen** (chip gelap 52px, center, bold): selalu nilai aktual; tooltip rentang 70–200%.
- **+** (QToolButton 30px): `zoom(+1)`; **disabled @200%**; tooltip "Perbesar 10% (Ctrl++). Batas atas 200%."
- **Reset** (QToolButton): `reset()` → 70%; tooltip "Kembali ke zoom default 70% (Ctrl+0)".

Sinkronisasi: signal baru `ZoomManager.changed(int)` dipancarkan setiap `_apply()`; slot `MainWindow._on_zoom_changed` memperbarui label + status enable. Toolbar tetap ringkas (klaster ±120px; spacer menyerap lebar sisa; ekstensi `>>` otomatis Qt pada zoom ekstrem).

### 2.3 Shortcut lama tetap berfungsi

Ctrl+wheel (eventFilter app-wide), Ctrl++/Ctrl+= (in), Ctrl+− (out), Ctrl+0 (reset→70) — tidak diubah; **dibuktikan test Z12/Z13** (event wheel asli `QWheelEvent` dikirim ke window).

### 2.4 Zoom proporsional — bukan font saja (task §6)

| Komponen | Mekanisme skala |
|---|---|
| Font dasar + minor | `build_qss(px)` (token `font_px`/`minor_px`) |
| Padding tombol/field/header/tab/menu/tooltip/progress | token `{btn_pv}px {btn_ph}px` dst. — `k = px/12` (QSS identik byte @100%, hanya 2 rule aditif) |
| Ikon vektor kartu (`icon_header`) | `Icon.apply_zoom(k)` — base-size diingat, siklus 70→120→70 tanpa drift |
| Ikon toolbar | `QToolBar.setIconSize(16×k)` |
| Tinggi baris tabel default | 26px×k (`zoom_refresh`) |
| Metrik fit kolom | pad 26×k, min_w 84×k (lihat §4) |

---

## 3. FIT-TO-SCREEN 10 TAB (task §3)

### 3.1 Hasil matriks (dataset mock termuat, offscreen)

**0 horizontal scrollbar pada SEMUA tabel di 12 kombinasi** (1920×1080, 1366×768, 1024×768 × zoom 70/80/100/120) — dibuktikan `test_zoom_fit.py` §W2 + probe. Kontrol interaktif 0 terpotong/menimpa (§W1, reuse `geometry_findings` v3.23.6).

### 3.2 Fit-to-screen per tab

| Tab | Perbaikan v3.23.7 |
|---|---|
| ⚙️ Config | tabel identifikasi kini lewat `set_dataframe` (auto-fit aktif — dulu `model.set_dataframe` tanpa fit) + profil prioritas; guard `__iid` tak pernah di-unhide Pasang |
| 🚀 Proses | label TAHAP ⚙ (log terakhir) di kartu kontrol; layout v3.23.6 dipertahankan |
| 🧮 Pivot | tombol ◱ Kolom + ↔ Auto-Fit untuk pane matriks (kolom resto/tanggal bisa disembunyikan user; default semua tampil); indikator lokal compute; freeze-pane + sync scroll utuh |
| 📦/🧩 Deviasi GR/PCS | prioritas Nama Barang/Resto/SO_H/In_H/Deviasi/CEK; sekunder Satuan/Rank/Dev to BOM%/Sistem disembunyikan otomatis HANYA saat sempit (tetap di menu ◱ Kolom); indikator lokal; FIX Auto-Fit `_fit_cache`; menu Kolom lama kini membekukan pilihan user (`_seed_user_cols`) |
| 🚨 Radar | prioritas Resto/Nama Barang/Rasio/Tanggal Kejadian; tombol ◱ Kolom; **FIX klik-kanan menu ganda** |
| 📤 Rekap Selisih IN | prioritas Resto/Tanggal/Nama Barang/Selisih IN/Hasil Audit; sekunder diperluas (Satuan/KATEGORI/PO Menunggu/Saldo/COM — urutan sembunyi); tombol ◱ Kolom + Auto-Fit baru |
| 💰 Nominal | tombol ◱ Kolom + Auto-Fit di KETIGA sub-tab (Per Resto/Tanpa Harga/Saldo Minus); FIX Auto-Fit `_fit_cache`; profil prioritas per tabel |
| ☑ Follow Up | tombol ◱ Kolom; prioritas ✓/Resto/Nama Barang/Status TL/Asal; urutan sembunyi diperluas |
| 🛒 Rincian PO | tombol ◱ Kolom; prioritas Nomor #/Tanggal/Nama Resto/Nama Barang/Kuantitas; FIX Auto-Fit `_fit_cache` |

### 3.3 Strategi fit-to-width (`_auto_columns` v2 — widgets.py)

1. **Metrik ikut zoom**: `pad = max(16, 26×k)`, `min_w_eff = max(52, 84×k)`.
2. **Floor per kolom**: header (+22px zona funnel ⧩, +min 60px utk kolom funnel — ambang hit-test `FilterHeader._hit_funnel`), dibatasi cap/width_caps.
3. **Floor diterapkan SEBELUM cek-muat** (FIX bug: jalur early-return dulu mengembalikan lebar konten mentah → kolom 'IN' rekap 49px, funnel mati).
4. **Scale-down berbobot prioritas**: kolom prioritas menyusut `scale^0.6` (lebih kecil), sekunder mengompensasi; pass-2 distribusi berulang **dibatasi slack** (FIX bug kritis: rumus proporsional lama menumpuk seluruh kelebihan pada kolom pemilik slack tunggal → Nama Barang 15px).
5. **Loop sembunyikan-sekunder**: sembunyikan kandidat `narrow_hide` satu-satu HINGGA (a) muat viewport DAN (b) **tidak ada header ter-elide** — lebih baik menyembunyikan kolom sekunder daripada memotong judul. Pemicu = Σfit FINAL (bukan Σfloor dini — FIX scrollbar tipis 1-15px).
6. **Pass-3 elision jalan terakhir**: bila kandidat sekunder habis (tinggal kolom inti, mis. deviasi 12 kolom @1024 z120), cukur non-prioritas → non-funnel → semua, lantai 60px funnel / 72% floor lain; tooltip menampilkan nilai utuh (model `ToolTipRole` >18 karakter sudah ada).
7. **Override user** (`_user_cols`) dari menu ◱ Kolom dihormati penuh — tidak pernah ditimpa auto-hide lintas resize/zoom/pindah tab.
8. **Anti-stale**: refit saat `showEvent` (geometri tab tersembunyi basi), ambang `resizeEvent` 24→6px, tanggapi `verticalScrollBar().rangeChanged` (munculnya vbar mengubah viewport ±14px tanpa resizeEvent — FIX scrollbar 14px).
9. **Interaksi terlindungi**: sorting, funnel, frozen pane pivot, seleksi, copy-cell, tinggi baris, state filter engine — tak tersentuh fit (dibuktikan Z15 data/sort/kolom identik lintas siklus zoom; test_filter_qt 40 PASS).

### 3.4 Filter posisi (task §4) — dipertahankan sesuai permintaan

- **Per kolom**: funnel ⧩ TETAP di dalam header (`FilterHeader` utuh: indikator aktif, popup nilai, cari, pilih semua, hanya-ini, tooltip). Bukti: §W3 funnel hidup ≥60px semua kombinasi + verifikasi visual VLM (ikon funnel tampak). Zona funnel di-reserve di kanan judul (paintSection menyempit) — teks judul ter-elide, TIDAK menimpa funnel.
- **Global**: tetap di toolbar FlowLayout di atas tabel (me-wrap saat sempit — v3.23.6), tidak dipaksakan ke header kolom.

---

## 4. LOADING & PROGRESS UX (task §5)

### 4.1 Pipeline utama (tab 🚀 Proses)

- Indikator animasi indeterminate (dipertahankan, jujur — **tanpa persentase palsu**).
- **Label TAHAP ⚙**: baris log terakhir saat worker berjalan (mis. "⚙ [Append1] Pivot + running stock…"), elide manual 96 karakter, **disembunyikan di semua jalur akhir** (selesai/gagal/dihentikan).
- Waktu berjalan: KPI WAKTU BERJALAN (tick 1s) — sudah ada.
- Status akhir: KPI STATUS SELESAI/ERROR/DIHENTIKAN + statusbar + dialog error — sudah ada.
- Tombol ⏹ Stop tetap.
- Pindah tab saat pipeline jalan tetap bebas (antrean `defer_heavy` v3.23.6; test_ui_layout §F).

### 4.2 Muat file deviasi bulanan (tab ⚙️ Config)

- Status per-file jujur: **"Memuat file i/N — <nama file>"** (basename saja) via signal `progress` FunctionWorker (GUI tetap responsif — penguraian di thread).
- Statistik akhir: "✓ N baris · **X/N file berhasil · Y gagal** di-parse" atau (semua gagal) "⚠ 0 baris — SEMUA N file gagal di-parse".
- **Anti worker-ganda**: klik "Muat Sekarang" lagi saat berjalan → info "masih berjalan", tidak spawn worker kedua.
- Dibuktikan test L6/L7/L8 (parse di-patch: 1 sukses + 1 gagal; semua gagal).

### 4.3 Refresh per tab (indikator lokal)

- **Deviasi GR/PCS + Pivot**: progress indeterminate kecil (90px) + teks "Menghitung…" / "Menghitung pivot…" di toolbar tabel — muncul saat `_busy`, hilang di SEMUA jalur akhir (sukses/gagal/hasil-basi-dibuang). Tidak modal, tidak overlay, tidak spinner abadi.
- FunctionWorker: signal `progress(str)` + **injeksi reporter otomatis** (fn dengan parameter `report` — backward compatible).

---

## 5. BUKTI SCREENSHOT (task §7)

Tool baru `tools/screenshot_zoom_fit.py` → **99 PNG** per run (CI artifact `ui-zoom-fit-v3.23.7`, retensi 30 hari):

| Set | Isi |
|---|---|
| `loaded_{reso}_z{zoom}_{tab}.png` | 10 tab × (1366×768 z70/80 · 1024×768 z70/80 · 1920×1080 z70) — **bukti utama zoom 70% + fit** |
| `zoomscale_{reso}_z{zoom}_{pivot|dev_gr|in_selisih}.png` | 3 tab representatif × 3 resolusi × 4 zoom — bukti proporsi (ikon/padding ikut skala) |
| `zoom_toolbar_default_70 / _120 / reset_back_70.png` | bukti kontrol [−][70%][+][Reset] + siklus reset |
| `empty_1366x768_z70_{tab}.png` | 10 tab state kosong (window cold-start kedua, assert startup 70%) |

Verifikasi visual (VLM): klaster zoom lengkap terlihat (minus + chip 70% + plus + Reset; minus disabled @70); tabel deviasi @1366 z70 muat viewport tanpa hscroll, header terbaca, funnel ⧩ tampak.

---

## 6. HASIL REGRESSION (semua hijau, bisnis tak berubah)

| Suite | Hasil |
|---|---|
| `test_zoom_fit.py` (BARU — 32 cek §Z/§W/§L) | **32/32 PASS** |
| `test_ui_layout.py` (22 cek v3.23.6, tak diubah) | 22/22 PASS |
| `test_ui_qt.py` | 58/58 PASS |
| `test_filter_qt.py` | 40 PASS · 1 SKIP |
| `test_calc_audit.py` (kebenaran perhitungan) | **71/71 PASS** |
| `test_mock.py` (pipeline end-to-end) | ALL PASS |
| `test_engine_parity.py` (Tk↔Qt↔engine nilai-per-nilai) | **23/23 PASS** |
| `test_ui_redesign.py` (suite Tk PENUH — referensi bisnis) | **1775/1775 PASS** |
| `tools/audit_ui_layout.py` (zoom 70,80,100,120) | **0 temuan** |
| ruff | 113 (baseline persis) |
| py_compile seluruh file | OK |

**Perlindungan rumus bisnis (task §8)**: tidak ada satu baris pun di `src/business/**`, `src/pipeline/**`, atau engine yang diubah (perubahan terkurung `src/ui_qt/**` + test + tools + CI). Parity nilai sebelum/sesudah dibuktikan oleh test_engine_parity 23/23 + calc_audit 71/71 + mock ALL PASS pada branch ini vs baseline.

---

## 7. PERUBAHAN FILE

| File | Perubahan |
|---|---|
| `src/ui_qt/zoom.py` | DEFAULT_PCT 70 + apply di konstruktor + reset 70 + signal changed + segarkan ikon/iconSize/tinggi baris |
| `src/ui_qt/theme.py` | QSS template + `build_qss(px)` token padding/min-height ter-skala (+`font_scale()`) |
| `src/ui_qt/app.py` | kontrol zoom toolbar + `_on_zoom_changed` + hapus set_level(80) |
| `src/ui_qt/icons.py` | `Icon.apply_zoom(k)` (base-size + repaint) |
| `src/ui_qt/widgets.py` | `_auto_columns` v2 (metrik zoom, floor funnel 60, hide-loop anti-elide, override user, pass-2 slack-capped, pass-3 elision, anti-stale show/vbar/threshold) + menu kolom generik (`open_column_menu`, `_apply_column_menu_choice`, `_column_menu_actions`, `_seed_user_cols`) + `make_column_menu_button` + submenu klik-kanan |
| `src/ui_qt/workers.py` | FunctionWorker `progress` + injeksi reporter |
| `src/ui_qt/views/process_view.py` | label TAHAP ⚙ |
| `src/ui_qt/views/config_view.py` | dev-loader per-file + statistik + anti-ganda; tabel identifikasi via set_dataframe + profil |
| `src/ui_qt/views/deviasi_view.py` | prioritas/narrow profil + indikator lokal + FIX `_fit_cache` + menu kolom seed override |
| `src/ui_qt/views/pivot_view.py` | tombol Kolom/Auto-Fit + indikator lokal + tabel dibuat dulu (urutan referensi) |
| `src/ui_qt/views/in_selisih_view.py` | profil + tombol Kolom/Auto-Fit |
| `src/ui_qt/views/nominal_view.py` | FIX `_fit_cache` + tombol Kolom/Auto-Fit ×3 + profil |
| `src/ui_qt/views/rincian_po_view.py` | FIX `_fit_cache` + tombol Kolom + profil |
| `src/ui_qt/views/followup_view.py` | tombol Kolom + profil |
| `src/ui_qt/views/anomali_radar_view.py` | tombol Kolom + profil + FIX menu konteks ganda |
| `test_zoom_fit.py` | BARU — 32 cek |
| `tools/screenshot_zoom_fit.py` | BARU — 99 shot bukti |
| `tools/audit_ui_layout.py` | zoom default +70, baseline antar-fase 70 |
| `.github/workflows/release-windows.yml` | step test_zoom_fit + step screenshot zoom-fit + artifact `ui-zoom-fit-v3.23.7` + py_compile list |
| `run_tests.sh`, `ruff.toml` | suite baru masuk harness + per-file-ignores |
| `src/version.py`, `CHANGELOG.md`, `README.md` ×2 | versi 3.23.7 (kontrak §1/§76l) |

---

## 7b. BUKTI CI AKTUAL (GitHub Actions, branch `quality/v3.23.7-zoom-fit-progress`)

| Run | Isi | Hasil |
|---|---|---|
| `47093347839` (push ff58605, event pull_request) | **Gerbang tes** penuh: ruff 113 baseline · suite Tk 1775/1775 · mock end-to-end · calc_audit 71/71 · test_ui_qt 58/58 · test_ui_layout 22/22 · **test_zoom_fit 32/32 (step BARU)** · screenshot audit 10 tab 3-reso×**4-zoom (70/80/100/120)** · **screenshot zoom-fit v3.23.7 (step BARU)** · parity 23/23 · smoke 3 entry | **SUCCESS** (semua step hijau) |
| `47094832047` (workflow_dispatch dari HEAD) | **Build + verify + smoke EXE Windows** — `build_exe.py` 3 lapis (build PyInstaller → verify paket → SMOKE TEST binary: 10 tab init + dependensi + config + runtime writable + clean close) | **SUCCESS** — artefak `StockMonitor-windows-x64` **78,0 MB** + `build-report` |

Artefak run: `ui-zoom-fit-v3.23.7` (6,5 MB — 99 screenshot bukti zoom 70/80/100/120 × 3 resolusi + state kosong + kontrol toolbar) · `ui-audit-v3.23.6` (16,0 MB — kini memuat zoom 70) · `StockMonitor-windows-x64` + `build-report`.

## 8. TEMUAN TERSISA / BATASAN JUJUR

1. **DPI fisik Windows nyata (125/150% pada monitor aktual)**: diverifikasi via emulasi area kerja 1092×583 (test_ui_layout §B) + matriks offscreen — **NOT TESTED pada monitor fisik Windows** di environment pengerjaan (warisan batasan v3.23.6); disarankan verifikasi singkat di mesin user.
2. **Matriks pivot dengan data produksi banyak resto/tanggal**: kolom matriks dibiarkan semua tampak + scrollbar horizontal tetap ada bila matematis mustahil (mis. 30+ kolom tanggal) — sesuai task ("jangan mengorbankan keterbacaan demi menghilangkan scrollbar"); user dapat menyembunyikan kolom via ◱ Kolom baru. Dataset mock hanya 1 resto sehingga bukti screenshot matriks lebar belum terwakili.
3. **Zoom 200% pada window sangat sempit**: konten toolbar dapat masuk ekstensi `>>` bawaan Qt (perilaku standar, bukan clipping).
4. **Elision header di kombinasi ekstrem** (1024×768 @zoom ≥100% dengan 12 kolom inti deviasi): judul kolom non-prioritas ter-elide (tooltip utuh tersedia) — pilihan sadar karena menyembunyikan kolom inti analisa lebih merugikan; di target laptop utama 1366×768 @70/80 **dijamin 0 elision** (test W4b).
5. **UAT data produksi**: tetap BLOCKED (harness `tools/uat_realdata.py` siap, tidak dijalankan di sandbox).

## 9. STATUS AKHIR TERHADAP ACCEPTANCE CRITERIA (task §9)

| Kriteria | Status |
|---|---|
| Startup 70% | ✅ (Z1; konstruktor, tanpa persist) |
| Tombol zoom in/out terlihat | ✅ (toolbar + bukti screenshot + VLM) |
| Reset ke 70% | ✅ (Z10/Z11) |
| 10/10 tab lolos pemeriksaan | ✅ (W1-W8: geometri + fit + funnel + prioritas + override) |
| Toolbar filter tidak menimpa widget lain | ✅ (FlowLayout v3.23.6 dipertahankan; W1 0 overlap) |
| Default laptop tanpa horizontal scroll layout halaman | ✅ (W2: 0 hscroll tabel di 12 kombinasi) |
| Kolom penting terbaca | ✅ (W4 prioritas tampak; W4b 1366@70/80 = 0 elision) |
| Kolom bisnis dihapus | ❌ TIDAK ADA yang dihapus — hanya disembunyikan responsif, selalu bisa dimunculkan (menu ◱ Kolom), tetap di data/export |
| Loading berhenti saat selesai | ✅ (L1-L4; semua jalur akhir) |
| Progress palsu | ❌ TIDAK ADA — indeterminate jujur + nama tahap aktual |
| Fungsi bisnis berubah | ❌ TIDAK — parity 23/23 + calc 71/71 + mock + Tk 1775/1775 |

## 12. ADDENDUM v3.23.7-g — DEEP AUDIT LANJUTAN: ISOLASI FollowUpStore SEBENARNYA (3 suite)

**Temuan (direproduksi penuh):** patch `_fu._BASE = tmpdir` (namespace `src.ui.followup`) TIDAK mengisolasi store followup yang DIPAKAI AppContext — `state.py` mengimpor `FollowUpStore` dari `src.business.followup` yang membaca `_BASE` modul BUSINESS (app_base_dir = folder repo). Akibat: `test_ui_qt.py` §F (centang ✓) menulis `followup.json` + `followup_resolved.json` ke REPO setiap run (terbukti: file muncul pasca run; gitignored jadi tak terlihat) — dan suite mana pun yang meninggalkan entri NON-KOSONG memecahkan `test_ui_qt` F2 run berikutnya (`store=1 (dari 1)` — toggle ✓ row yang sudah terdaftar tidak menambah entri).

**Fix (aditif — hanya file test):** `test_ui_qt.py` · `test_ui_layout.py` · `test_zoom_fit.py` kini juga mem-patch `src.business.followup._BASE = tmpdir` (+ pulihkan di cleanup) — path load/save store bisnis benar-benar mengarah ke tmpdir per-proses.

**Verifikasi:** battery `test_zoom_fit 32/32 → test_ui_qt 58/58 → test_ui_layout 22/22` beruntun HIJAU + `followup.json` TIDAK lagi tertulis di repo (dicek langsung pasca battery) · ruff 113 (baseline persis) · py_compile OK.
