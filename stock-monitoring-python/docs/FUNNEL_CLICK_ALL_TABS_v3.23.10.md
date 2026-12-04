# LAPORAN v3.23.10 — FIX "FILTER HEADER TIDAK BISA DIKLIK" SEMUA TAB + PROVIDER NILAI SEMUA VIEW + VISUAL

Branch: `quality/v3.23.10-funnel-click-all-tabs` (dari `main` = `60d109c`, PR #6 v3.23.9).
Permintaan user: *"Cek filter header pada semua tab kenapa tidak bisa diklik … popup nyata … tidak langsung menghilang … alternatif nilai tetap tersedia … tidak membutuhkan reset seluruh tabel … default kolom deviasi dicentang semua kecuali dev bulan lalu … separator grup diberi warna … klik row ada warnanya tapi copy 1 cell saja … Header IN 24 dan IN 26 diberi warna … kerjakan dan validasi dan push bertahap."*

---

## 1. KONDISI SEBELUM PERBAIKAN (reproduksi, bukan spekulasi)

Probe `tools/probe_funnel_all_tabs.py` (jalur klik NYATA: `QApplication.sendEvent` press+release ke **viewport** header pada zona funnel — event ke widget header-nya sendiri DITELAN karena QHeaderView adalah QAbstractScrollArea):

| # | Gejala user | Reproduksi (baseline main `60d109c`) |
|---|---|---|
| P0-1 | "Klik funnel tidak membuka apa-apa / popup langsung menghilang" | Klik nyata di SEMUA tab (dev_gr/dev_pcs/radar/in_selisih/nominal×3/followup/rincian): `_open_hf_menu` TERPANGGIL (spy) tapi popup LENYAP dari `topLevelWidgets` <150ms — **108 kolom funnel × 0 popup bertahan** |
| P0-2 | "Alternatif nilai tidak tersedia saat popup dibuka ulang" (tab non-deviasi) | Popup view non-deviasi memakai fallback `model.dataframe` = hasil filter AKTIF termasuk filter kolom sendiri (bug P0 v3.23.9 yang hanya difix deviasi — temuan P3 laporan v3.23.10) |
| P1 | Filter ⧩ nominal t1 kolom non-Rp tidak pernah mengubah tabel | E2E klik nyata: worker raise `AttributeError: '_NominalEngine' object has no attribute '_is_lalu_extra'` → "compute nominal gagal" (bug pra-ada sejak duck type dibuat) |
| V-1 | Separator grup tak terlihat (sama dgn background) | `data()` BackgroundRole baris separator = `#ffffff` = latar tabel |
| V-2 | Klik baris tidak ada umpan balik warna | Seleksi per-sel teal hanya di 1 sel; baris lain putih/zebra |
| V-3 | Kolom IN tak tertandai | Semua header `#f8fafc` seragam |

## 2. AKAR MASALAH (dibuktikan)

1. **P0-1 — GC popup parentless**: `_HeaderFilterMenu` dibuat `parent=None` di `DataTable._open_hf_menu` dan hanya dipegang **variabel lokal**. Begitu metode return: tidak ada referensi Python, tidak ada parent C++ → PySide6 GC menghancurkan widget C++ seketika (popup hidup <1 frame). **Eksperimen konfirmasi**: dengan referensi Python ditahan (subclass spy yang mendaftarkan diri), popup terbuka & bertahan 150ms+; tanpa referensi → lenyap. Mengapa tak tertangkap regresi v3.23.8/9: test §K **mem-spy `_open_hf_menu` dan sengaja tidak membuka popup nyata** ("offscreen tak bisa menampilkan popup") — dan test B v3.23.9 membangun popup secara manual (bukan lewat klik).
2. **P0-2 — fallback df model**: hanya DeviasiViewQt yang memasok `values_fn` (v3.23.9); 6 view lain memakai fallback yang membaca df hasil filter (nilai kolom sendiri ikut tersaring).
3. **P1 — duck type kurang method**: `_NominalEngine` menyalin `_format_col_series` tapi bukan `_is_lalu_extra` yang dipanggilnya untuk kolom non-Rp → AttributeError di worker.
4. **V-1/V-2/V-3**: warna konstanta (putih polos; tanpa konsep baris aktif; QSS header seragam — BackgroundRole model TIDAK dihormati QHeaderView, dibuktikan eksperimen subclass).

## 3. PERBAIKAN (4 stage, dipush bertahap)

| Stage | Commit | Isi |
|---|---|---|
| a | `1fd0e05` | **P0-1**: `_open_hf_menu` — parent=self (ownership C++) + referensi aktif `_hf_active_menu` + tutup/deleteLater menu lama. |
| b | `67c56b7` | **P0-2**: provider `_hf_values` BARU di radar / in_selisih / nominal t1-t2-t3 / followup / rincian (replay PERSIS urutan+semantik filter tiap view — helper engine langsung, tanpa menyalin rumus) + **P1** `_is_lalu_extra` di duck `_NominalEngine`. |
| c | `8f89849` | **Default kolom deviasi**: parameter BARU `set_dataframe(default_hidden=)` — semua kolom TAMPIL kecuali `Dev. Bulan Lalu` (tetap ditawarkan menu ◱ Kolom sbg centang mati; override user menang permanen; dipisah dari auto-hide responsif; footer jujur). |
| d | `8fa43c4` | **Visual**: `SEPARATOR_BG #e2e8f0` · `ACTIVE_ROW_BG #dcf3ec` baris aktif (`set_active_row` + gate interaksi — current index otomatis (0,0) pasca load TIDAK menyalakan tint) + copy TETAP per-sel · `IN_HEADER_BG #fde68a` header kolom `In_*` (custom paint penuh + `_draw_funnel_icon` ekstraksi — funnel kolom IN tetap hidup). |

## 4. BUKTI SESUDAH (jalur klik nyata, bukan popup manual)

- **Probe** `tools/probe_funnel_all_tabs.py`: **163 PASS 0 FAIL** — sweep semua tab × kolom funnel (popup terbuka & BERTAHAN 200ms) + E2E per tab: kunci 1 nilai (klik **INDIKATOR** checkbox `SE_ItemViewItemCheckIndicator` — klik area teks tidak men-toggle di item view Qt) → Selesai nyata → tabel BERUBAH → buka ulang: **alternatif TETAP tersedia** → **GANTI seleksi TANPA reset** → tabel berubah lagi (bukti KONTEN kolom — dua resto bisa punya jumlah baris sama).
- **Regresi permanen** `test_funnel_click_all_tabs.py` BARU **87 PASS 0 FAIL 0 SKIP** (§B GC · §C sweep · §D E2E · §E default kolom E1-E8 · §F separator · §G baris aktif + Ctrl+C = nilai sel persis · §H header IN + funnel hidup) — offscreen (CI-portable), masuk `run_tests.sh` + CI step baru.
- **Bukti visual** `tools/screenshot_v32310.py` 10 PNG dari jalur klik nyata (popup via klik funnel; menu ◱ Kolom via klik tombol nyata — foto diambil timer DI DALAM loop modal `exec`) — **terverifikasi VLM**: popup nilai+centang+jumlah terlihat; separator abu-abu muda antar grup; baris aktif teal; header `In_24`/`In_26` amber; menu "Dev. Bulan Lalu" tercentang=False.
- **Default kolom**: 8 skenario terverifikasi (default hidden; ada di menu; centang → tampil; bertahan pasca refresh; ↺ Otomatis → default lagi; @800px auto-hidden terpisah bersih; footer dua catatan; `__*` tetap tersembunyi).

## 5. REGRESI PENUH

| Suite | Hasil |
|---|---|
| test_funnel_click_all_tabs (BARU) | **87 PASS · 0 FAIL** |
| test_filter_column_deep | 54 PASS · 0 FAIL · 1 SKIP (jujur, pra-ada) |
| test_header_ux_perf | 34/34 (S3/S6 diperbarui menegakkan spec baru user — separator berwarna; bukan pelemahan) |
| test_ui_qt / test_ui_layout / test_zoom_fit | 58 / 22 / 32 — semua LULUS |
| test_filter_qt | 39 PASS · 0 FAIL · 2 SKIP (skip identik baseline main — dibuktikan stash-run) |
| test_calc_audit / test_engine_parity | 71 / 23 — LULUS |
| test_mock | ALL PASSED (setelah membersihkan `followup.json` stray yang ditulis probe versi awal — kini probe mengisolasi modul BUSINESS juga, pola test_ui_qt v3.23.7-g) |
| test_ui_redesign (Tk 1775) | 1773 PASS · 2 FAIL — **GAGAL IDENTIK di baseline main** (stash-run; Tk font-metrics sandbox; CI main hijau — bukan regresi) |
| py_compile / ruff 0.17.1 | OK · 118 < baseline 131 < gerbang 201 |

## 6. TEMUAN JUJUR / BATASAN

1. **Pivot**: dua tabel freeze-pane TIDAK punya kolom funnel (by-design — panel "Filter Pivot" sendiri); klik-nyata popup di tab pivot tidak ada yang bisa diuji.
2. **In_selisih fixture**: butuh audit-result sintetis dari pasangan NYATA append1 (merge KATEGORI via `_ensure_maps`) + nilai Selisih Harian variasi — tanpa itu popup 1 nilai/empty-state jujur (bukan bug).
3. **Saldo-minus t3 & ctx.rincian_po_df**: memuat PO sintetis via ctx mengubah hasil engine t3 ("dibuang sumber Internal" → 0 tampil) — probe memuat PO langsung ke view rincian; interaksi engine dicatat di probe, TIDAK diubah (di luar scope).
4. **Ekstensi fixture probe menulis followup.json ke REPO** pada versi awal (patch `_fu._BASE` saja) — file stray sempat memecahkan test_mock lokal; dibersihkan + probe kini men-patch modul business juga.
5. **Tint baris aktif menutup warna-zebra/heatmap/CEK-bg sementara** pada baris aktif (prioritas "ke mana aku melihat"; highlight sel eksplisit `hl` tetap menang; foreground minus-merah tak tersentuh) — pilihan sadar demi keterbacaan umpan balik klik.
