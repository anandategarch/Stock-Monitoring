# FULL UI AUDIT ALL TABS — Stock Monitoring PySide6 v3.23.6

Tanggal: 3 Desember 2026 · Branch: `quality/full-ui-audit-all-tabs` (PR ke
main — menunggu persetujuan user).
**Baseline audit: main @ `7bce715` (v3.23.5)** — diambil ulang via git
worktree dengan harness final, hasil reproduksi identik: **96 temuan
geometri + GUI beku 1,2-2,6 s** pada set_dataset 120k baris.

Pekerjaan: *"MASTER TASK — FULL APPLICATION UI DEEP AUDIT & REDESIGN —
ALL 10 TABS — Loading, Clipping, Layout, Responsiveness, UX"* + keluhan
spesifik user: *"kenapa aku tidak bisa copy 1 cell aja… waktu aku copy 1
baris ikut semua"*.

Metode: harness audit `tools/audit_ui_layout.py` (geometri widget
interaktif + viewport tabel + overlap + lifecycle loading + latency
event-loop, 10 tab × 3 resolusi × 3 zoom × state kosong/termuat + dataset
besar 120k) → repro per temuan → fix → regression gate permanen
`test_ui_layout.py` (22 cek) → suite penuh (Tk 1775 + Qt 58 + layout 22 +
filter 40 + parity 23 + mock + calc 71) → screenshot before/after
(`docs/screenshots/ui-audit-v3.23.6/` + artifact CI `ui-audit-v3.23.6`).

> Status jujur: semua tab **PASS pada pemeriksaan otomatis offscreen
> multi-resolusi/zoom** + interaksi via test. **NOT TESTED: DPI fisik
> Windows nyata** (runner CI Windows menguji offscreen 100% + emulasi
> ukuran area kerja 125%; verifikasi monitor fisik 125/150% tetap
> disarankan pada mesin user — lihat §Remaining).

---

## A. Ringkasan temuan GLOBAL (baseline v3.23.5 → v3.23.6)

| Kelompok | Temuan baseline (bukti) | Akar masalah | Perbaikan | Hasil |
|---|---|---|---|---|
| Tabel kelaparan viewport | **36 temuan** — tab ⚙️ Config: tabel identifikasi kategori tinggal **0-29px** (`1366x768_z80_CE…config.png` before) | VBox tanpa scroll: 2 kartu atas fixed + deskripsi panjang menggencet kartu identifikasi; QTableView boleh diciutkan layout di bawah sizeHint | QScrollArea seluruh halaman + min-height tabel 240px (identifikasi) / 200px (Info) / 180px (DataTable umum) | **0 temuan** (semua reso×zoom×state) |
| Widget saling menimpa | **60 temuan** — 🚀 Proses z120: 5 baris QFormLayout bertumpuk 5-6px; 🧮 Pivot/📦🧩 Deviasi di 1024px: combo kategori menimpa field tanggal / tombol "Apply H"/"CEK ▾" | (a) QSS `min-height:22px` TIDAK masuk `sizeHint` → widget 32px dilukis di lajur 27px; (b) baris filter 1-line dengan total minimum-width > lebar window → widget digencet di bawah minimum lalu saling menimpa | (a) QSS min-height dihapus (padding 3px — sizeHint ≈ tinggi dilukis); (b) **FlowLayout** baru (adaptasi Qt Flow Layout Example) pada baris filter/toolbar 6 view — me-wrap ke baris berikutnya saat sempit | **0 temuan** |
| GUI beku saat data masuk | set_dataset 120k = **beku 1.220-2.576 ms** (2 pengukuran), 3-8 stall >200ms | seluruh slot `data_ready` 7 view + config card (745 ms pandas) dieksekusi SINKRON dalam satu emisi sinyal = satu blok event-loop; + 3 worker pandas berebut GIL bersamaan | antrean `defer_heavy` (1 handler per pass event loop, FIFO, re-read ctx) + busy-gate (view berikutnya menunggu worker selesai — guard kelaparan 15s) + config card ke FunctionWorker + precompute cache combo di thread pipeline + cache combo dibagi GR↔PCS | **max gap 150-187 ms · 0 stall >200ms** (target task §4 terpenuhi) |
| Window tak muat layar laptop | minimumSize 1020×700 > area kerja 1366×768@125% (±1092×583) → statusbar/dasar tabel terpotong | minimumSize hardcoded | minimumSize 760×520 + `_clamp_to_screen()` (QScreen.availableGeometry) saat show & pindah layar | Muat di 1092×583 (gate B) |
| Salin 1 sel (keluhan user) | Klik sel → **seluruh baris** terpilih; Ctrl+C menyalin baris penuh + header | `SelectionBehavior.SelectRows` — fitur seleksi sel ala Excel Tk v3.9.35 tak pernah di-porting ke Qt | `SelectItems` + Ctrl+C semantik Excel: 1 sel → nilai saja; region → TSV tanpa header; menu konteks 3 aksi (sel/baris penuh/semua) | C1-C3 PASS (nilai PERSIS) |

---

## B. LAPORAN PER TAB (10/10)

Format per task §13. "Screenshot" = `docs/screenshots/ui-audit-v3.23.6/`
(prefiks `before_`/`after_`) + artifact CI lengkap (190 shot).

### 1. ⚙️ Config

| Aspek | Temuan | Akar masalah | Perbaikan | Bukti | Status |
|---|---|---|---|---|---|
| Layout | Tabel identifikasi kategori viewport **0px & 29px** pada SEMUA resolusi (36 temuan gabungan) | VBox 4 kartu tanpa scroll; deskripsi kartu panjang; kartu atas fixed | QScrollArea halaman + min-height 240/240/200px | before/after `…config.png` | PASS |
| Tabel | idem (di atas) | idem | idem | gate §A (0 temuan) | PASS |
| Interaksi | `selectedRows()` berbasis seleksi baris | seleksi kini level sel | `selected_data_rows()` (distinct baris dari seleksi sel + fallback currentIndex) — aksi 🎯/✏️/🗑 tak berubah | gate §C4 | PASS |
| Loading | refresh card 745 ms @120k sinkron di data_ready | `rows_4217` pandas berat di GUI thread | FunctionWorker + guard generasi; sweep closeEvent | gate §D/§E | PASS |
| DPI | — (bagian dari 36 temuan) | — | ikut fix global | gate §B | PASS |

### 2. 🚀 Proses

| Aspek | Temuan | Akar masalah | Perbaikan | Bukti | Status |
|---|---|---|---|---|---|
| Layout | 30 overlap z120 (5-6px × lebar penuh); spin melebar 1122px; @1092×583 baris form bertumpuk & spin 7px | QSS min-height ≠ sizeHint; QFormLayout default AllNonFixedFieldsGrow; total minimum kartu > tinggi tab | QSS padding-only + FieldsStayAtSizeHint + label rata kanan + QScrollArea halaman + min-height field 28px | before/after `…proses.png` (z120) | PASS |
| Loading | tak ada indikator progres saat pipeline | hanya KPI "BERJALAN" + timer | QProgressBar indeterminate (jujur — tanpa persentase palsu; hidden saat selesai/gagal/stop) | gate §D3/§H | PASS |
| Responsiveness | — (kontributor beku global via `_on_done`→`set_dataset`) | rantai sinkron | ikut fix global (defer_heavy) | gate §E (71-92 ms) | PASS |
| Log | bisa tergencet | VBox stretch | min-height 140px | gate §A | PASS |
| Interaksi | Stop/kontrol utuh | — | — | gate §F/§H | PASS |

### 3. 🧮 Pivot Table

| Aspek | Temuan | Akar masalah | Perbaikan | Bukti | Status |
|---|---|---|---|---|---|
| Layout | combo kategori (min-width 170) MENIMPA field tanggal -25 @1024px (9 temuan) | baris filter 1-line > lebar window | FlowLayout (wrap) | before/after `1024…pivot.png` | PASS |
| Tabel | freeze-pane splitter aman (240-480px kiri) | — | — | gate §A | PASS |
| Loading | compute sudah di worker; render slot 30-77 ms @120k | — | ikut busy-gate | gate §E | PASS |
| Interaksi | sort/funnel/export utuh | — | — | suite ui_qt §B/§C + filter 40 | PASS |
| DPI | ikut global | — | clamp + min 760×520 | gate §B | PASS |

### 4. 📦 Deviasi GR

| Aspek | Temuan | Akar masalah | Perbaikan | Bukti | Status |
|---|---|---|---|---|---|
| Layout | overlap "Apply H" (5×26px) & "CEK ▾" (27×26px) @1024px | baris filter 1-line panjang (H+kategori+aktif+CEK+4 ambang+saldo+reset) | FlowLayout filter + toolbar | before/after `1024…dev_gr.png` | PASS |
| Tabel | viewport aman pasca-fix global | — | min-height 180 | gate §A | PASS |
| Loading | load 139 ms @120k (combo) ×2 view | string ops duplikat GR↔PCS | cache combo DIBAGI (1× per dataset) + precompute di thread pipeline | profil stage 5 | PASS |
| Interaksi | salin sel/baris, popup, funnel, sort ▲▼ | — | seleksi sel baru; seleksi baris via menu | gate §C | PASS |

### 5. 🧩 Deviasi PCS

| Aspek | Temuan | Akar masalah | Perbaikan | Bukti | Status |
|---|---|---|---|---|---|
| Layout | 9 temuan overlap (CEK ▾ dll.) @1024-1366px | idem GR | idem GR | before/after `…dev_pcs.png` | PASS |
| Loading | load **377 ms** @120k (paling berat) | hitung string SATUAN+KATEGORI 2× terpisah | cache shared GR↔PCS → ~1× | profil stage 5 | PASS |
| Parity GR | fitur/filter/popup identik (class sama) | — | — | parity 23 + ui_qt 58 | PASS |

### 6. 🚨 Radar Anomali

| Aspek | Temuan | Akar masalah | Perbaikan | Bukti | Status |
|---|---|---|---|---|---|
| Layout | baris kontrol pendek — aman sejak awal, ikut FlowLayout utk konsistensi | — | FlowLayout | after `…radar.png` | PASS |
| Loading | refresh saat busy sudah di-antre (v3.23.5-e) | — | ikut busy-gate global | gate §D/§E | PASS |
| Interaksi | tooltip/deep-link utuh | — | — | ui_qt §R | PASS |

### 7. 📤 Rekap Selisih IN

| Aspek | Temuan | Akar masalah | Perbaikan | Bukti | Status |
|---|---|---|---|---|---|
| Layout | baris filter panjang (mode+hitung+tanggal+apply+✓+reset+export) — potensi timpa @sempit | 1-line | FlowLayout | after `…in_selisih.png` | PASS |
| Tabel | leaderboard skor max-height 190 + tabel utama stretch — aman | — | — | gate §A | PASS |
| Loading | load 155 ms @120k | sinkron di rantai | defer_heavy | gate §E | PASS |

### 8. 💰 Nominal Deviasi

| Aspek | Temuan | Akar masalah | Perbaikan | Bukti | Status |
|---|---|---|---|---|---|
| Layout | baris kategori (min-width 200) @sempit | 1-line | FlowLayout sub-tab Per Resto | after `…nominal.png` | PASS |
| Loading | `_populate_kategori` iterasi Python seluruh baris (100-200 ms @120k) | set-comprehension per baris | iterasi `.unique()` vektor dulu (hasil identik) | profil stage 5 | PASS |
| Tabel | 3 sub-tab tabel min-height terjaga | — | — | gate §A | PASS |

### 9. ☑ Follow Up

| Aspek | Temuan | Akar masalah | Perbaikan | Bukti | Status |
|---|---|---|---|---|---|
| Layout | baris kontrol pendek — aman | — | — | after `…followup.png` | PASS |
| Persistensi | tak tersentuh (anti-korupsi v3.23.5-d utuh) | — | — | ui_qt §K/§L + mock | PASS |
| Interaksi | checkbox/import/export utuh | — | — | ui_qt §K | PASS |

### 10. 🛒 Rincian PO

| Aspek | Temuan | Akar masalah | Perbaikan | Bukti | Status |
|---|---|---|---|---|---|
| Layout | baris cabang/status (min-width 150×2) @sempit | 1-line | FlowLayout | after `…rincian.png` | PASS |
| Loading | debounce busy/pending (v3.23.5-e) utuh | — | ikut defer_heavy | gate §E | PASS |
| Tabel | hierarki + sort dimatikan by-design — utuh | — | — | parity + mock | PASS |

---

## C. Profiling per tab (profil stage 5, dataset 120k baris, offscreen)

| Operasi | v3.23.5 (sinkron di rantai data_ready) | v3.23.6 |
|---|---|---|
| emit `set_dataset` + seluruh slot | 1,8-2,6 s SATU blok beku | emit 0,3-0,5 ms (semua slot di-antre) |
| config card rows_4217 | 745 ms GUI thread | worker background (guard generasi) |
| load pivot / dev_gr / dev_pcs / radar / in_selisih / nominal / rincian | 104/139/377/71/155/96/89 ms berantai | satu per pass event loop; combo GR↔PCS shared (1× hitung) |
| **max event-loop gap 120k** | **1.220-2.576 ms · 3-8 stall >200ms** | **150-187 ms · 0 stall >200ms** |
| max gap data kecil | 248 ms | 71-92 ms |
| max gap steady-state | 16-27 ms | 15-23 ms |

Catatan lingkungan: profil di sandbox Linux offscreen dengan dataset
sintetis kardinalitas realistis (resto tetap, tanggal digeser — varian
30.000-resto-unik yang patologis diukur 1,3 s dan DIPISAHKAN dari angka
laporan karena tidak mewakili produksi ±100-200 resto).

## D. Screenshot before/after

`docs/screenshots/ui-audit-v3.23.6/` — 28 file (14 pasang): temuan utama
(config starved, proses z120 overlap, pivot/deviasi overlap @1024,
big-table) + seluruh 10 tab kondisi termuat. Set lengkap 190 shot
(3 resolusi × 3 zoom × kosong/termuat + 10 big) = **artifact CI
`ui-audit-v3.23.6`** (upload `if: always()`, retensi 30 hari).

## E. Daftar file berubah

| Commit | File |
|---|---|
| `0cf64df` stage 1-2 | `tools/audit_ui_layout.py` BARU · `ruff.toml` |
| `f8f6869` stage 3 | `src/ui_qt/widgets.py` (FlowLayout + seleksi sel + copy + min-height) · `theme.py` (QSS) · `app.py` (DPI clamp) · `views/config_view.py` (selected_data_rows) |
| `5f2dc33` stage 4 | 7 view (FlowLayout) · config (QScrollArea+min) · process (form/log/progress) |
| `60e166b` stage 5 | `state.py` (defer_heavy+busy-gate) · `workers.py` (precompute) · `views/*.py` (deferral) · `deviasi_view.py` (cache shared) · `nominal_view.py` · `config_view.py` (worker) · `app.py` (probe+sweep) · test O6/O7 + filter wait |
| `f9cf265` stage 6 | `test_ui_layout.py` BARU (22 cek) · CI workflow · `run_tests.sh` · `ruff.toml` · `process_view.py` (scroll+min-height field) |
| (final) stage 9 | laporan ini · CHANGELOG · README ×2 · `version.py` |

## F. Hasil regression test (HEAD stage 6, dijalankan ulang)

| Gerbang | Hasil |
|---|---|
| ruff `check .` | **113** — baseline persis (gerbang CI ≤201) |
| py_compile src+tools+7 suite | OK |
| `test_calc_audit.py` | 71/71 PASS |
| `test_mock.py` | ALL PASS |
| `test_ui_qt.py` | 58/58 PASS |
| `test_ui_layout.py` (BARU) | 22/22 PASS |
| `test_filter_qt.py` | 40 PASS (1 SKIP by-design) |
| `test_engine_parity.py` | 23/23 PASS |
| `test_ui_redesign.py` (Tk PENUH, Xvfb 1920×1080) | **1775/1775 PASS** |

## G. Perlindungan kebenaran bisnis (task §11)

- TIDAK ada formula/aturan filter/urutan proses/perilaku export diubah.
- Bukti: suite Tk referensi 1775/1775 (bisnis Tk tak tersentuh) +
  parity Tk↔Qt↔engine 23/23 + mock end-to-end + calc_audit 71/71 —
  hasil bisnis identik; seluruh perubahan adalah cara penjadwalan
  (defer_heavy), tata letak (FlowLayout/scroll/min-height), seleksi
  salin (presentasi), dan guard.
- Satu perubahan perilaku PURNA-DISKAHUSUKAN user: **seleksi salin
  kini level sel** (keluhan "copy 1 baris ikut semua") — salin baris
  penuh tetap tersedia via menu konteks; aksi per-baris (identifikasi/
  edit/hapus) memakai baris dari sel terklik (UX identik).

## H. Hasil Windows build & smoke (bukti CI aktual, HEAD `e82bd24`)

- **Gerbang tes** — run **47073525456** SUCCESS (PR push): seluruh step
  hijau — ruff 113 ≤ 201 · py_compile · validasi config · suite Tk
  penuh 1775 · mock · calc_audit 71 · test_ui_qt 58 ·
  **test_ui_layout 22 (BARU)** · **screenshot audit 10 tab 190 shot
  (BARU)** · parity 23 · filter 40 · thread hygiene · guard entry ·
  smoke 3 entry.
- **Build + verify + smoke EXE Windows** (workflow_dispatch dari HEAD
  branch) — run **47074730928** SUCCESS: job *Build + verify + smoke
  EXE* hijau (build 3-lapis + verify paket + smoke binary 10 tab) —
  binary teruji BENAR-BENAR dari HEAD `e82bd24`.
- Artefak: `StockMonitor-windows-x64` 74,3 MB · `build-report` ·
  **`ui-audit-v3.23.6` 12,0 MB (190 screenshot bukti)**.

## I. Perubahan berisiko (transparansi)

1. **Seleksi sel menggantikan seleksi baris** — perilaku klik berubah
   (parity fitur Tk v3.9.35 + permintaan eksplisit user). Mitigasi:
   menu konteks salin baris penuh + `selected_data_rows()` untuk aksi
   per-baris + gate §C.
2. **Antrean defer_heavy** — pemuatan view kini tersekat 1 per event
   loop pass; bila dataset berganti cepat, FIFO + re-read ctx menjamin
   dataset terbaru menang (gate §G). Risiko: total wall-time pemuatan
   sedikit lebih panjang (by-design: responsivitas > kecepatan total).
3. **Busy-gate 15s guard kelaparan** — worker macet >15s tidak boleh
   memblokir antrean selamanya (handler berikut tetap jalan).
4. **Cache combo GR↔PCS shared (id+len)** — mutasi kategori manual
   in-place kini juga meng-clear cache shared (sudah di-handle +
   diuji jalur kategori manual via ui_qt §O).

## J. Temuan yang belum selesai / batasan (jujur)

| # | Isu | Status |
|---|---|---|
| 1 | **DPI fisik Windows nyata (125/150% monitor aktual) belum diuji** — CI Windows menguji offscreen + emulasi area kerja 1092×583; Qt6 per-monitor DPI ditangani framework + clamp availableGeometry, namun verifikasi visual di monitor fisik tetap disarankan di mesin user | NOT TESTED (di luar environment pengerjaan; task §15 melarang klaim PASS tanpa bukti) |
| 2 | Dataset 900k (bukan 120k) untuk pass BIG tidak dijalankan di sandbox ini (RAM 3,9 GB terbatas + durasi) — benchmark v3.23.4 (900k, worker) + proyeksi linear menunjukkan pola serupa; angka resmi tetap 120k | NOT TESTED @900k di task ini |
| 3 | QPlainTextEdit konsol log di bawah 100px tidak lagi mungkin (min 140px) — tidak ada isu tersisa | — |
| 4 | Real-data UAT produksi (warisan v3.23.4/v3.23.5): harness `tools/uat_realdata.py` siap, file produksi tak tersedia di environment | BLOCKED (user jalankan) |

---

*Semua angka berasal dari log pengujian aktual yang dapat direproduksi
via `tools/audit_ui_layout.py` (before: git worktree `7bce715`) dan
`test_ui_layout.py`. Tidak ada merge/tag/release tanpa persetujuan user.*
