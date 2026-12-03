# AUDIT & PERBAIKAN UI/UX v3.23.7 — ZOOM CONTROL · DEFAULT 70% · FIT-TO-SCREEN · UNIFIED LOADING UX

**Tanggal**: 2026-06 (pengerjaan) · **Branch**: `quality/v3.23.7-zoom-fit-progress` · **Baseline**: main `a19c156` (v3.23.6)
**Task user**: *"Deep audit ui ux untuk aplikasi analisa dan perbaiki dan push to github bertahap"* — dikerjakan 6 stage commit terpisah (bertahap), setiap stage digate regression sebelum commit.

---

## 1. KONDISI SEBELUM (audit baseline v3.23.6)

| Aspek | Kondisi lama | Masalah |
|---|---|---|
| Zoom default | Startup **80%** (`win._zoom.set_level(80)` di `main()` saja) | Level awal tergantung jalur entry; 80% masih memicu tabel melebihi viewport laptop |
| Tombol zoom | **TIDAK ADA** — hanya Ctrl+scroll / Ctrl+= / Ctrl+- / Ctrl+0 (tersembunyi) | User tanpa tahu shortcut tidak punya kendali zoom sama sekali |
| Reset zoom | `reset()` → **100%** | Tombol "Reset" membawa ke level yang BUKAN level awal (menyesatkan) |
| Label level | Tidak ada indikator level aktif permanen | Hanya flash statusbar 2,5 detik |
| Fit tabel | Skala proporsional berhenti di floor keterbacaan; narrow_hide hanya dievaluasi vs FLOOR | Rekap selisih IN @1366 z70 **meluber 15px** (scrollbar horizontal tipis) — vscroll muncul PASCA-fit menyempitkan viewport ±14px; followup 18 kolom Σ≈1569 > 1320 |
| min_w kolom | 84px statis di SEMUA zoom | @200% (font 24px) kolom digencet tak terbaca; @70% boros ruang |
| Sel terpotong | Elide kanan (big-table) tanpa cara lihat teks penuh | Data panjang tak bisa dibaca utuh |
| Ikon & KPI saat zoom | Icon tetap 16px, nilai KpiCard tetap 18px di SEMUA level | Elemen "nyasar" — ikon kecil & angka KPI tidak ikut mengecil/membesar |
| Progress pipeline | Bar indeterminate + KPI waktu saja | Tidak ada info TAHAP — user tidak tahu progres sedang di mana |
| Loader dev bulanan | Label "Memuat N file…" statis; hasil "N baris dari N file" | Tidak ada progres per-file; file gagal parse senyap terhitung sama dengan sukses; klik ganda = hasil lama bisa menimpa baru |
| Isolasi test store followup | Suite mem-patch `_fu._BASE` (namespace ui) | Patch TIDAK menyentuh store BUSINESS yang dipakai AppContext → followup.json tertulis ke REPO (tersembunyi sejak v3.22.0) |

## 2. IMPLEMENTASI ZOOM CONTROL (commit `v3.23.7-a`)

- **`DEFAULT_PCT = 70`** (`src/ui_qt/zoom.py`) — sumber tunggal konstanta default; `reset()` kembali ke 70 (bukan 100).
- Penerapan default **di dalam `MainWindow.__init__`** (`set_level(DEFAULT_PCT)`) — semua jalur entry (main(), smoke test, suite regresi) mendapat level awal sama; baris lama `win._zoom.set_level(80)` di `main()` dihapus.
- **Penerapan SILENT**: pesan statusbar "Zoom tampilan: NN%" kini hanya muncul saat window SUDAH tampil — cold-start tidak lagi menimpa "Siap." dengan pesan zoom yang menyesatkan (belum ada aksi user).
- **Signal `changed(int)`** dipancarkan tiap level berubah → dasar sinkron label/tombol toolbar (termasuk penerapan awal).
- `can_zoom_in()/can_zoom_out()` — status batas untuk tombol.

## 3. TOMBOL & SHORTCUT (task §2 — kontrak penuh)

**Toolbar utama** (selalu terlihat, kanan, setelah 💾 Export):

```
[ − ] [ 70% ] [ ＋ ] [ Reset ]
```

| Kontrol | Perilaku | Tooltip |
|---|---|---|
| `−` | `zoom(-1)` — turun 10%; **auto-disabled di 70%** | "Perkecil tampilan (Ctrl + scroll bawah / Ctrl+-) — batas bawah 70%" |
| `NN%` badge | Label nilai **AKTUAL** (chip teal `#zoomBadge`, min-width 46px — angka tak lompat) | "Level zoom aktif — ubah via Ctrl+scroll, tombol −/＋, atau Reset (default 70%)" |
| `＋` | `zoom(+1)` — naik 10%; **auto-disabled di 200%** | "Perbesar tampilan (Ctrl + scroll atas / Ctrl+=) — batas atas 200%" |
| `Reset` | → **70%** (Ctrl+0) | "Kembalikan zoom ke 70% (Ctrl+0)" |

- Label **selalu** menampilkan nilai aktual (uji C6: ramp 70→80→90→100→110→120 label mengikuti setiap step).
- Shortcut lama **utuh**: Ctrl+scroll · Ctrl++ / Ctrl+= · Ctrl+- · Ctrl+0 (uji D1-D3).
- Batas: 70–200%, step 10% (uji A1-A10). Level aplikasi default 70% tidak dipersist antar sesi (cold start selalu 70% — kontrak §2).
- Lebar toolbar total 631px < minimum window 760px — grup zoom tidak mendorong min-width window (diukur langsung: zoom box x=576 w=176 @760px window).

## 4. FIT-TO-SCREEN & FIT-TO-WIDTH TABEL (commit `v3.23.7-b` + `v3.23.7-d`, task §3+§4)

### 4.1 Algoritma `_auto_columns` (widgets.py DataTable)

1. **min_w adaptif zoom**: floor lebar data 84px @100% diskalakan dari font aktif (clamp 64) — @200% (font 24px) kolom tidak digencet ke 84px; @70% boleh lebih sempit.
2. **Pass-3 narrow_hide lanjutan**: bila setelah skala proporsional + pass-2 buang kelebihan, total MASIH > viewport (floor menang atas proporsi) → sembunyikan kolom narrow_hide TERSISA satu per satu (urutan prioritas view) + skala ulang sampai muat. Tabel TANPA narrow_hide (pivot matrix tanggal — semua kolom = data bisnis) mempertahankan scrollbar horizontal internal (data tidak dikorbankan).
3. **Cadangan scrollbar vertikal**: vscroll muncul PASCA-fit (tinggi baris dihitung `_refit_rows` setelah lebar dipasang) menyempitkan viewport ±14px → cadangkan `PM_ScrollBarExtent` SELALU saat ada baris; bila vscroll akhirnya tidak muncul, `stretchLastSection` menyerap sisanya — cadangan gratis.
4. **Tooltip sel terpotong**: eventFilter viewport `QEvent.ToolTip` — teks sel lebih lebar dari kolom → hover menampilkan teks PENUH. Filter per-BARIS (`install_iid_tooltip` radar/deviasi) tetap MENANG (dipasang belakangan = dieksekusi lebih dulu); elide jadi fallback.

### 4.2 Hasil pengukuran langsung @1366×768 z70 (default cold start; offscreen + bypass clamp, layout dihitung penuh)

| Tabel | Σ lebar kolom | Viewport | FIT |
|---|---|---|---|
| 📦 Deviasi GR | 1320 | 1320 | ✓ |
| 🧩 Deviasi PCS | 1320 | 1320 | ✓ |
| 📤 Rekap Selisih IN | 1307 | 1306 | ✓ (+2 tol) — dulu 1321 (meluber 15px) |
| 💰 Nominal (Per Resto) | 1302 | 1302 | ✓ |
| ☑ Follow Up | 1320 | 1320 | ✓ — dulu 1569 (249px lebih) |
| 🛒 Rincian PO | 1320 | 1320 | ✓ |
| 🧮 Pivot (freeze Nama Barang) | 344 | 344 | ✓ |
| 🧮 Pivot (matrix tanggal) | 944 | 944 | ✓ (kolom = data bisnis; hscroll internal bila perlu) |

**Perubahan profil per-tab** (kolom sekunder disembunyikan HANYA saat ruang kurang — kembali otomatis di layar lebar; terbukti followup @1600: kolom sekunder kembali, Σ1554):

- **☑ Follow Up**: narrow_hide + `Asal` · `Cek FU` · `Loss Surplus to BOM` (setelah `SO`/`DEVIASI` lama). Kolom INTI pemantauan dijaga: ✓/Resto/Nama Barang/T-2..T+2/Sistem/Deviasi/Keterangan/Status TL/PIC.
- **📤 Rekap Selisih IN**: + `Satuan` (info satuan tersedia konteks Nama Barang) — meluber 15px → pas.

**Halaman** (page-level): seluruh kontrol interaktif 10 tab berada dalam window — tidak ada kontrol yang butuh scroll horizontal untuk dijangkau (uji F1: 0 temuan geometri @1024 z70; FlowLayout v3.23.6 + QScrollArea Config/Proses tetap menjadi fondasi).

## 5. POSISI FILTER & HEADER (task §4 — kontrak dua lapis, diverifikasi tidak berubah)

- **Funnel ⧩ per-kolom TETAP di header** (`FilterHeader`): strip 22px + rect teks header menyempit `max(30, w−22)` — @70% font header 8px makin pendek → funnel makin TIDAK menutupi teks (kondisi membaik saat zoom kecil). Klik funnel butuh section ≥60px (guard tetap).
- **Filter global TETAP di toolbar atas tabel** (FlowLayout — wrap saat sempit; v3.23.6).
- **State funnel ⧩ selamat siklus zoom** (uji E2-E4): filter aktif pasca 70→200→70 TIDAK ter-reset — `zoom_refresh` hanya me-refit lebar kolom, model/filter engine tak tersentuh.
- Menu kolom/konteks (salin sel/baris/semua, sort klik-header, manual resize) tetap hidup — `_on_section_resized` guard 0,3s tetap menghormati lebar manual user.

## 6. LOADING & PROGRESS UX (commit `v3.23.7-c`, task §5)

### 6.1 Pipeline (tab 🚀 Proses)

- Baris kontrol: **`Menjalankan pipeline · Tahap k/3: <nama tahap> · NN s`** — parser marker `[1/3]/[2/3]/[3/3]` dari output `run_pipeline` (src/main.py). Baris non-marker diabaikan (uji G4).
- **Statusbar ikut saat TAHAP BERGANTI** (maks 3× per run — bukan spam per detik): user di tab lain tetap tahu progres maju (uji G5).
- Bar indeterminate 120→180px; **TETAP tanpa persentase palsu** (reader pandas per-file tidak bisa dihitung persen — kontrak §5 "persen hanya bila benar-benar bisa dihitung").
- Timer 1s memperbarui durasi di label progres (bukan hanya KPI card). Reset "Tahap 0/3: persiapan" tiap MULAI.

### 6.2 Loader dev bulanan (tab ⚙️ Config)

- Laporan per-file **live**: `Memuat file i/N: <nama file>` (via `FunctionWorker.with_report` → signal `log_line` queued ke main thread — worker tetap tidak menyentuh widget; kontrak worker §1 utuh).
- Bar indeterminate **lokal** kecil (non-modal, bukan dialog global) + label — muncul saat load, hilang saat selesai.
- Ringkasan akhir **eksplisit**: `✓ N baris dari n_ok/total file deviasi bulan lalu · n gagal` — dulu file gagal parse senyap terhitung sama dengan sukses. Semua gagal → pesan ⚠ jujur (perilaku v3.23.5 tetap).
- **Guard generasi anti stale-result**: klik "Muat Sekarang" lagi saat load lama berjalan → hasil/kegagalan load LAMA dibuang, load BARU menang (uji G8-G10 E2E klik ganda: 2 file × 2 run, dataset lalu = hasil load TERBARU).
- Exception per-file kini dihitung gagal + lanjut file berikut (dulu crash worker).

## 7. KONSISTENSI VISUAL ZOOM (task §6)

| Elemen | Sebelum | Sesudah |
|---|---|---|
| Ikon kartu (`Icon`) | 16px statis | Skala dari ukuran dasar × font aktif (11px @70% / 27px @200%) + `zoom_refresh` live |
| Nilai KPI (`KpiCard`) | 18px statis | 1,5× font aktif (12px @70% / 36px @200%) + `zoom_refresh` |
| Ikon QAction toolbar (↻/💾) | 16px statis | Render ulang per level (`_sync_zoom_ui`) |
| Judul EmptyState | 15px statis | Skala proporsional via `build_qss` |
| Font minor 11px / konsol log | Sudah skala (v lama) | Tetap + minor mono ikut |

Refresh zoom **genik**: `findChildren(QWidget).zoom_refresh` (dulu hanya QTableView) — DataTable (fit kolom), Icon, KpiCard satu kontrak nama; best-effort per widget (satu widget rusak tidak menjatuhkan zoom).

## 8. HASIL REGRESSION (bukti lengkap)

| Gate | Hasil |
|---|---|
| ruff | **113 — baseline persis** (stash-compare sebelum/sesudah) |
| py_compile | OK (src + seluruh suite) |
| **test_ui_zoom.py (BARU 56 cek)** | **56/56 PASS** (13s) |
| test_ui_qt.py | 58/58 PASS |
| test_ui_layout.py | 22/22 PASS |
| test_filter_qt.py | 40 PASS · 1 SKIP |
| test_calc_audit.py | 71/71 PASS |
| test_mock.py | ALL PASS |
| test_engine_parity.py | 23/23 PASS |
| test_ui_redesign.py (suite Tk PENUH) | **1775/1775 PASS** — hasil bisnis IDENTIK |
| Sinkron versi §1/§76l | APP_VERSION 3.23.7 = CHANGELOG top = README (root + app) |

**Battery beruntun** (urutan yang dulu pecah karena kebocoran state store — kini hijau): zoom 56 → ui_qt 58 → layout 22 → filter 40.

### Perlindungan rumus bisnis (task §8)

Tidak ada satu pun baris business/pipeline/engine yang diubah. Perubahan murni presentasi: level font/QSS (zoom), lebar kolom (auto-fit), label progres, guard penjadwalan hasil. Bukti: suite Tk penuh 1775/1775 + calc_audit 71/71 + mock + parity 23/23 — **nilai-per-nilai identik** dengan baseline v3.23.6.

## 9. SCREENSHOT BUKTI

`docs/screenshots/zoom-v3.23.7/` (dijalankan test_ui_zoom.py §H, offscreen):

| File | Isi |
|---|---|
| `toolbar_zoom70.png` / `toolbar_zoom100.png` / `toolbar_zoom140.png` | Toolbar @1366×768 — grup `[−][NN%][＋][Reset]` + badge level aktual di tiap zoom |
| `fit1024_z70_dev_gr.png` | Deviasi GR @1024×768 z70 — tabel fit, kolom prioritas terlihat tanpa scroll |
| `fit1024_z70_pivot.png` | Pivot freeze-pane @1024 z70 — pane Nama Barang hidup |
| `fit1024_z70_config.png` | Config @1024 z70 — loader dev bulanan (bar + label) |

CI juga mempertahankan artifact `ui-audit-v3.23.6` (190 shot: 3 resolusi × 3 zoom × kosong/termuat — step tetap jalan di gerbang tes).

## 10. PERUBAHAN FILE (6 commit bertahap)

| Commit | File |
|---|---|
| `v3.23.7-a` zoom control | `src/ui_qt/zoom.py` · `src/ui_qt/app.py` · `src/ui_qt/theme.py` · `src/ui_qt/widgets.py` (icon_header/KpiCatatan) · `src/ui_qt/icons.py` |
| `v3.23.7-b` fit-to-width inti | `src/ui_qt/widgets.py` (_auto_columns pass-3 + min_w adaptif + tooltip elide) |
| `v3.23.7-c` loading UX | `src/ui_qt/views/process_view.py` · `src/ui_qt/views/config_view.py` · `src/ui_qt/workers.py` |
| `v3.23.7-d` fit penyempurnaan | `src/ui_qt/widgets.py` (cadangan vscroll) · `src/ui_qt/views/followup_view.py` · `src/ui_qt/views/in_selisih_view.py` |
| `v3.23.7-e` regression suite | `test_ui_zoom.py` (BARU) · `ruff.toml` · `run_tests.sh` · `.github/workflows/release-windows.yml` · `docs/screenshots/zoom-v3.23.7/` (6 PNG) |
| `v3.23.7-f` dokumen & versi | `src/version.py` · `CHANGELOG.md` · `README.md` (root+app) · `docs/ZOOM_FIT_PROGRESS_AUDIT_v3.23.7.md` |

## 11. TEMUAN TERSISA (jujur)

1. **DPI fisik Windows nyata (125%/150%)** — NOT TESTED di sandbox pengerjaan (offscreen/Xvfb); keterbatasan sama dengan v3.23.6, verifikasi di mesin user disarankan. Emulasi area kerja 1092×583 tetap digate test_ui_layout §B.
2. **Radar fit check N/A di dataset mock** — dataset mock konsisten (3 barang) tidak memicu anomali → tabel radar kosong; geometri tab tetap digate (F1). Algoritma fit = DataTable-level & digate 6 tabel lain dengan baris nyata.
3. **Pipeline per-file tanpa persen** — pembaca file Excel tunggal tidak bisa dihitung persen jujur; kontrak §5 melarang persen palsu → indeterminate + tahap + durasi (keputusan disengaja, bukan keterbatasan).
4. **Kebocoran followup.json lama (pra-v3.23.7)**: test_ui_qt/test_ui_layout era lama masih menulis followup.json/settings.json ke repo (gitignored, isi kosong/default — tidak merusak, tapi isolasi bisnisnya belum dipatch di suite LAMA; test_ui_zoom kini memberi pola patch `_bfu._BASE` yang benar — pembaruan suite lama ditunda agar diff v3.23.7 tetap terbatas pada scope task).
5. **Pivot matrix tanggal sangat lebar di rentang panjang** (31+ kolom tanggal) — muat @1366 z70 (944≤944), tetapi dataset produksi dengan bulan penuh bisa memicu hscroll internal; ini dianggap benar (kolom tanggal = data bisnis, tidak disembunyikan paksa).
