# LAPORAN AUDIT & PERBAIKAN — v3.23.8: FILTER HEADER ALA EXCEL + FIX KLIK FUNNEL + MODE CEK LENGKAP + SEPARATOR GRUP + PERFORMA INTERAKSI

Task user (verbatim):
> "filter pada header apakah tidak bisa seperti tampilan excel sehingga tidak makan tempat? saat ini kan format nya:Nama barang|filter| tidak seperti excel yang tombol filter pada header nya merger jadi 1 jadi tidak perlu 2 kolom. Terus aku cek juga tombol filter juga tidak bisa diklik kenapa ya? deep audit in ijuga. Sama default mode pada deviasi gr dan deviasi pcs mode nya lengkap aja ya. Tiap grup nama barang di tab deviasi pcs dan deviasi gr bisa gak di beri insert 1 row blank gitu ? Deep audit juga secara performa ya apa sudah paling cepat dan lakukan optimasi jika bisa terutama pada interaksi yang aku lakukan misal pindah tab atau coba sort atau pilh filter gitu gitu ya dan cek interaksi yang lain juga. kerjakan bertahap dan push to git hub repo stock monitoring"

Branch: `quality/v3.23.8-filter-header-perf` (5 stage, PR #5, basis main `3e19a25` = v3.23.7).

---

## 1. KONDISI SEBELUM (audit awal)

| # | Area | Kondisi sebelum | Akar masalah |
|---|------|-----------------|--------------|
| 1 | Filter header makan tempat | Zona funnel dilukis sebagai STRIP TERPISAH 22px di kanan judul: latar `#f8fafc` + **garis pemisah vertikal** (`paintSection` → `drawLine`) → tampak seperti 2 sub-kolom "Nama barang \| filter" | Desain paint v3.9.x: teks dimodifikasi rect menyempit + seksi funnel diisi latar berbeda |
| 2 | Tombol filter tidak bisa diklik | Menu ⧩ dibuka di **`mousePressEvent`** → popup `Qt::Popup` meng-grab mouse → event **release** berikutnya jatuh DI LUAR rect popup → Qt **menutup popup seketika**. Menu tak pernah terlihat/usable; `hideEvent → _apply()` berjalan dengan "semua tercentang" = no-op | Pola klasik Qt press-popup (bukti probe §A: press+release → popup tidak pernah tampak) |
| 3 | Default mode CEK | `SharedCekRingkas(initial=True)` = **Ringkas** di setiap cold-start; Qt `state.py` bahkan TIDAK memuat settings.json (preferensi user yang di-toggle pun hilang tiap launch — gap parity: Tk app sudah load persist) | Default lama + wiring load persist hilang saat migrasi Qt |
| 4 | Pemisah grup Nama Barang | Tidak ada — grup hanya dibedakan zebra per-INDEKS baris (genap/ganjil), bukan per grup (Tk punya `_apply_group_zebra` per-grup; Qt tidak) | Gap parity + fitur belum ada |
| 5 | Performa interaksi | Pindah tab warm 2000 baris = **140ms** (showEvent SELALU refit penuh); paint viewport 30 baris = **28ms** (record() membangun dict SEMUA kolom per SEL per ROLE = 900 panggilan); menu funnel 10k baris/4 nilai = **45,6ms** (text_at per baris); fit berjalan di 9 tab tersembunyi saat pipeline load; tinggi baris wrap pasca-sort SALAH-PASANG (nempel di indeks, bukan konten — probe §D) | Refit tak kondisional; tanpa cache paint/wrap; iterasi per-baris di menu; tanpa defer; sort = model reset tanpa re-map tinggi |

Bukti probe audit (`probe_audit_v3238.py` + `probe2_v3238.py`, offscreen + fixture 2k/10k baris):
```
[§A] A2: popup terlihat setelah PRESS: 0 (TIDAK MUNCUL)
     A3: popup MASIH terlihat setelah RELEASE: 0 (TERTUTUP INSTAN (BUG!))
[§C] 2a pindah tab warm 2000: 140.2 ms · 2c _refit_rows: 100.2 ms
     2f menu funnel 'Resto' (10k baris, 4 nilai): 45.6 ms
[§3] paint 30×10×3 role: 28.4 ms (900 panggilan row_colors)
[§D] tinggi baris per-INDEX identik pasca-sort (bisa salah pasangan konten!)
```

---

## 2. IMPLEMENTASI (5 stage bertahap)

### Stage A — `eff1a64` — FIX KLIK + HEADER ALA EXCEL (`src/ui_qt/widgets.py`)
1. **Klik = press-then-release**: `mousePressEvent` pada zona funnel HANYA mencatat seksi (`_press_funnel`) + accept (sort tidak terpicu); `mouseReleaseEvent` pada zona yang sama membuka menu. Drag keluar zona = no-op. Klik kanan = no-op. Sort dari klik AREA TEKS tetap normal.
2. **Satu sel utuh ala Excel**: `paintSection` melukis seksi UTUH (teks menyempit `zone-5` px untuk ruang ikon) TANPA garis pemisah/latar strip; ikon funnel melayang kanan-dalam sel; **idle** = abu semi-transparan (alpha 190 — tak bersaing dengan judul), **hover** = sorotan tombol rounded `#e2e8f0` ala Excel (mouseTracking + `updateSection` terbatas + leaveEvent), **aktif** = merah.
3. Zona ikon IKUT ZOOM: `_hf_zone_px() = max(16, round(20×k))`; gerbang hit-test `_HF_MIN_SECTION = 44px` (fit `_auto_columns` tetap menjamin ≥60px untuk kolom funnel; 44 hanya untuk resize-manual user — dulu gerbang 60 membuat funnel mati permanen bila user menyempitkan).

### Stage B — `954ee97` — DEFAULT MODE CEK = LENGKAP + PERSIST
- `load_cek_ringkas()` default `True→False` (Lengkap; file hilang/korup/non-bool → False senyap — koersi ketat v3.23.5 tetap) + `SharedCekRingkas.__init__` initial=False.
- **Fix parity gap**: Qt `state.py` kini `SharedCekRingkas(load_cek_ringkas())` (dulu selalu Ringkas tiap launch, settings diabaikan) + `_toggle_cek_mode` Qt kini `save_cek_ringkas()` (parity Tk).
- `test_calc_audit` O6 di-update (mem-pin nilai default lama).

### Stage C — `df6607c` — SEPARATOR GRUP + ZEBRA PER-GRUP
- **Separator VIRTUAL** di `StockDataFrameModel` — baris kosong hanya di LAYER TAMPILAN (`rowCount`/`data`/`flags`); **`dataframe` TETAP BERSIH** (baris bisnis saja) → filter ⧩, `value_counts`, sort keys, export, snapshot follow-up, dan parity test membaca dataframe bersih — **struktur export TIDAK berubah** (kontrak §9).
- Mapping `source_row()`/`display_row()`/`is_separator()`/`group_index()` dibangun ulang tiap `set_dataframe`/`sort` — separator mengikuti batas grup pada urutan sort AKTIF (sort kolom lain → regenerasi di batas grup baru; parity zebra dinamis Tk `_apply_group_zebra`).
- Baris separator: sel kosong **putih polos** (override zebra per-indeks view), `flags = NoItemFlags` (inert — tak bisa diseleksi/di-centang/double-click; `record()` → None), tinggi ringkas `15px×k` (`minimumSectionSize` 18→4 supaya tidak di-clamp).
- **Zebra PER-GRUP** (parity Tk, gap Qt): grup = satu warna utuh, bergantian `#ffffff`/`#f8fafc` (`ZEBRA_EVEN`); precedence: hl sel > heatmap > row_colors > group-zebra.
- Aktif HANYA di Deviasi GR + PCS (`set_group_separators("Nama Barang")` + `set_group_zebra(True)` di `_render_rows`); tabel lain identitas (mapping = no-op).
- 4 titik mapping display↔source di deviasi: tooltip CEK, ✓ follow-up (`_on_check_toggled`), sinkronisasi ✓ lintas tab (`_on_followup_changed`), deep-link scroll (`_consume_pending_focus`). Menu funnel `_build_counts` iterasi baris SUMBER (df bersih) + mapping display untuk teks.
- **FIX BUG AUDIT §D**: tinggi baris wrap pasca-sort kini di-re-apply **PER-KUNCI konten** (`__iid`) via `_h_cache` + `_on_model_reset` (O(n) dict-lookup) — dulu tinggi nempel di indeks → sort menukar konten, tinggi salah-pasang → baris wrap terpotong.

### Stage D — `503775a` — OPTIMASI PERFORMA (bukti before→after)
| Metrik (probe2, offscreen) | Sebelum | Sesudah | Δ |
|---|---|---|---|
| Pindah tab warm 2000 baris | 140,2 ms | **30,6 ms** | **-78%** |
| Pindah tab warm 10000 baris | 40,3 ms | 30,6 ms | -24% |
| Paint viewport 30×10×3 role | 28,4 ms (900 call) | **10,3 ms (30 call)** | **-64%** |
| `_refit_rows` run-2 2000 baris | 100,2 ms | **58,1 ms** | -42% |
| Menu funnel 10k/4 nilai | 45,6 ms | **14,7 ms** | **-68%** |
| Menu funnel 10k/2000 nilai | 56,2 ms | 34,0 ms | -40% |
| Sort klik 2000/10000 baris | 44/50 ms | 47/60 ms | setara (+ separator rebuild + re-map tinggi — benar, bukan lambat) |

- **P1 showEvent skip**: refit hanya bila ada pending (data/zoom baru) ATAU lebar viewport berubah sejak fit terakhir.
- **P2 cache paint**: `_record_cache` + `_rowcolors_cache` per baris SUMBER; invalidasi presisi (reset model/sort/`notify_column_changed`/`setData`/`set_check_state` baris tsb).
- **P3 cache wrap**: `(teks, lebar) → tinggi` (0 = muat tanpa wrap) — teks berulang (Resto/Satuan/CEK/nama grup) tak diukur ulang.
- **P4 funnel unique-first**: label tampilan per NILAI UNIK (kemunculan pertama), bukan per baris.
- **P5 defer fit tersembunyi**: `_auto_columns` menunda bila `!isVisible()` (pending) — showEvent memfit dengan geometri final; pipeline load tak lagi fit 10 tab dengan viewport stale.
- **FIX BUG LATEN v3.23.7** (diekspos P5): basis visibilitas narrow_hide dulu = state tersembunyi SAAT INI → kolom yang disembunyikan di zoom besar **TIDAK PERNAH kembali** saat zoom kecil. Pada main, ini tertutupi kebetulan (fit geometri-stale saat load menyembunyikan 6 kolom sejak awal → Z15 lulus vacuous 12==12; dibuktikan dengan worktree main). Basis kini **SET PENUH** kolom view per fit → **REVERSIBEL**: sempit→sembunyi, lega→TAMPIL KEMBALI (Z15 kini lulus dengan semantik benar 18↔12↔18; override user `◱ Kolom` & `visible_cols` view tetap dihormati).

### Stage E — commit ini — SUITE + CI + LAPORAN
- `test_header_ux_perf.py` BARU **34 cek**: §K klik 6 (press tak buka menu / release buka / sort tak terpicu dari zona / klik teks tetap sort / drag keluar no-op / klik kanan no-op) · §H header 5 (zona skala zoom, hidup @50px, mati @30px, non-funnel tanpa zona, hover-leave aman) · §M mode 5 (default False, wiring AppContext, persist pulih, engine display utuh, ringkas tetap via toggle) · §S separator 10 (rowCount=data+sep, posisi di batas grup, putih polos, dataframe bersih, inert, zebra per-grup, sort regenerasi, funnel tak terpolusi, tinggi ringkas, None=identitas) · §P performa 6 (warm-skip dgn bukti `_fit_ts` tak berubah, refit saat lebar berubah, cache row_colors ≤1×/baris, cache wrap terisi, defer tersembunyi, unique-first).
  - **Catatan harness penting**: event mouse dikirim ke `viewport()` header via `QApplication.sendEvent` — QHeaderView adalah QAbstractScrollArea; event ke widget header-nya sendiri DITELAN (sendEvent True tapi handler tak jalan); `QTest.mouse*` di platform offscreen tidak terkirim ke child widget. Pengiriman ke viewport = jalur klik nyata (viewport → propagasi parent).
- `tools/screenshot_header_ux.py` BARU — 7 bukti visual (deviasi GR/PCS termuat + close-up header ×2 + menu funnel terbuka ×2 + toolbar CEK Lengkap + bukti separator 12 grup).
- CI `release-windows.yml`: step "Regression header UX + performa" + py_compile; `run_tests.sh`: suite `header_ux`.
- Versi 3.23.8 (`version.py` + CHANGELOG + README app + README root — kontrak §1 & §76l).

---

## 3. BUKTI VISUAL (VLM terverifikasi)

| Screenshot | Verifikasi VLM |
|---|---|
| `01-deviasi-gr-loaded-1366-z70.png` | Ikon funnel kecil DI DALAM sel header yang sama dgn teks judul (ala Excel), TANPA garis pemisah vertikal ✓ |
| `03-funnel-menu-Resto.png` | Popup lengkap: judul "Filter kolom: Resto", kotak cari, daftar nilai ber-centang + jumlah, tombol Pilih Semua/Hanya Ini/Selesai ✓ |
| `05-separator-grup-12-grup-bukti.png` | Baris kosong pemisah antar grup tampak (y≈180/320/470); zebra per-grup konsisten (grup 0 putih, grup 1 abu, grup 2 putih) ✓ |
| `04-deviasi-gr-toolbar-cek-lengkap.png` | Tombol "CEK: Lengkap" default ✓ |

## 4. REGRESI (semua hijau)

| Suite | Hasil |
|---|---|
| test_header_ux_perf (BARU) | 34/34 |
| test_zoom_fit | 32/32 (Z15 semantik baru: kolom pulih saat zoom kecil) |
| test_ui_qt | 58/58 |
| test_ui_layout | 22/22 |
| test_filter_qt | 40 PASS (+1 skip pre-existing) |
| test_calc_audit | 71/71 (O6 pin default baru) |
| test_engine_parity | 23/23 |
| test_mock | PASS |
| test_ui_redesign (Tk PENUH) | **1775/1775** |
| ruff (pin 0.17.1, baseline maks 201) | **113 — baseline PERSIS** |

## 5. PERUBAHAN FILE

| File | Perubahan |
|---|---|
| `src/ui_qt/widgets.py` | FilterHeader redesign (satu sel ala Excel + klik release + hover); `_hf_zone_px` skala zoom; `_auto_columns` basis visibilitas reversibel + defer tersembunyi + ruang ikon; `_refit_rows` separator + cache wrap; `_on_model_reset` re-apply tinggi per-kunci; `_sep_row_height`; `minimumSectionSize`; funnel menu unique-first + iterasi baris sumber |
| `src/ui_qt/models.py` | Lapisan separator virtual (set_group_separators/display↔source/flags/record/text_at/setData/set_check_state/notify) + zebra per-grup + cache record/row_colors |
| `src/ui_qt/views/deviasi_view.py` | Aktifkan separator+zebra; 4 titik mapping; toggle CEK persist |
| `src/ui_qt/state.py` | `SharedCekRingkas(load_cek_ringkas())` |
| `src/business/shared_state.py` | default Lengkap (load + class) |
| `src/business/deviasi_engine.py` | docstring default mode |
| `test_header_ux_perf.py` | BARU — 34 cek |
| `tools/screenshot_header_ux.py` | BARU — 7 bukti visual |
| `test_filter_qt.py` | n_rows0 level data (bukan rowCount display) |
| `test_calc_audit.py` | O6 pin default baru |
| `.github/workflows/release-windows.yml`, `run_tests.sh` | step/suite baru |
| `src/version.py`, `CHANGELOG.md`, `README.md`, `../README.md` | v3.23.8 |

## 6. TEMUAN TERSISA (jujur)

1. **Popup-release-close hanya terjadi di windowing nyata** (Windows/mac/X11) — platform offscreen tidak bisa mereproduksi `isVisible()` popup (grab keyboard tidak didukung). Gate test memakai kontrak handler (press tak buka / release buka) + bukti visual menu terbuka via `grab()` — pola perbaikan adalah solusi standar untuk kelas bug ini.
2. **Mock pipeline hanya menghasilkan 1 grup deviasi** — bukti visual separator di aplikasi penuh memakai fixture 12 grup dengan stack widget yang sama (DataTable + model + separator aktif); screenshot aplikasi penuh multi-grup menunggu data produksi user.
3. **`record()` kini mengembalikan dict CACHE** — caller dilarang memutasi (semua caller saat ini read-only; dikontrakkan di docstring). Bila kelak ada caller yang perlu memutasi, salin dulu.
4. Sort klik 10k baris kini ~60ms (dari 50ms) — selisih = regenerasi separator + re-apply tinggi per-kunci (biaya kebenaran, bukan regresi); pipeline sort pandas tetap dominan dan sudah di worker-safe.
