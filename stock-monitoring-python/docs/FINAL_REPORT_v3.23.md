# FINAL QUALITY GATE REPORT — Stock Monitoring PySide6 (v3.23.x)

Tanggal laporan final: 3 Desember 2026 · Branch kerja:
`quality/v3.23.4-performance-uat` (PR ke main — menunggu persetujuan user).
Baseline awal pekerjaan: v3.23.3 @ `f9ee5fa` (main, CI hijau).
Versi aplikasi: **v3.23.4** (`src/version.py` — kontrak sinkron CHANGELOG
§1 + headline README root/app §76l terverifikasi).

> Riwayat laporan: bagian A–H di bawah adalah laporan era v3.23.1 yang
> DIPERTAHANKAN sebagai catatan historis (sesuai kebijakan: kegagalan/
> temuan lama tidak disembunyikan). Bagian **FQG-v3.23.4** (paling bawah)
> adalah kondisi MUTAKHIR hasil pekerjaan v3.23.4 (performance +
> dokumentasi + UAT) yang menggantikan angka-angka lama bila bertabrakan.

## A. Kondisi repository sebelum perbaikan (v3.22.1, historis)

- HEAD `a7e1068` (v3.22.1) — UI PySide6 produksi + kategori manual + benchmark.
- Workflow CI lama (v3.9.68): TIDAK menjalankan `test_ui_qt.py`, tanpa
  guard entry produksi, tanpa thread hygiene, tanpa packaged smoke test.
- Qt masih mengimpor class widget Tk untuk engine-adapter (9 class view).
- `build_exe.py` berhenti di "PyInstaller sukses" — tanpa verify/smoke.
- README app masih menyebut "Python + Tkinter" + versi v3.21.1.
- `WORKFLOW-QT-PENDING.md` menunggu token ber-scope `workflow`.

## B. Temuan yang berhasil diperbaiki (v3.23.0–v3.23.1, historis)

1. CI workflow v3.23.0 final diaktifkan (17 step tests + build Windows 3-lapis).
2. Decoupling P1: lapisan `src/business/` (22 modul murni) — UI Qt berhenti
   mengimpor class widget Tk; nol tkinter di grafik jalur produksi.
3. Smoke test mode EXE (`SM_SMOKE_TEST=1`, 23 cek) + `build_exe.py` 3 lapis.
4. Parity engine: `test_engine_parity.py` (23 cek).
5. FIX produksi: `closeEvent` crash saat worker deleted.
6. Packaging: `excludes=["tkinter"]` diterapkan SETELAH bukti.
7. Dokumentasi README×2, SETUP.bat, WORKFLOW-QT-PENDING (resolved).
8. Screenshot 22 PNG di `docs/screenshots/`.
9. Benchmark 4 skala + `docs/BENCHMARK_QT_v3.23.0.md`.

## C. Daftar file berubah v3.23.0–v3.23.1 (historis)

| Commit | Isi |
|---|---|
| `77aeb49` v3.23.0 | +`src/business/*`, smoke mode, build 3-lapis, CI final, parity test |
| `ce9fa9b` v3.23.0-a | HOTFIX urutan step CI |
| `8ee5961` v3.23.0-b | FIX guard + `__iid` hidden + benchmark + screenshots |
| `f80b242` v3.23.1 | spec `excludes=["tkinter"]` (bukti lengkap) |
| `37222a6` v3.23.1-a | FIX guard spec |

## D. Status 10 tab — SEMUA HIJAU (verifikasi ulang v3.23.4)

Matriks parity per fitur kini berada INLINE di laporan ini (referensi
`docs/FEATURE_PARITY.md` pada laporan lama menunjuk dokumen yang tidak
pernah ada — link rusak ditemukan audit v3.23.4 dan diperbaiki):

| Tab | Parity bukti | Test |
|---|---|---|
| Config (incl. Kategori Manual) | ✓ | TU§O 8 cek · TR§92/94 · modul sama |
| Proses | ✓ | TU§H/I/J (worker/log/cancel) · UAT mock |
| Pivot | ✓ | EP items 30=30 · TU§E freeze-pane · UAT hash |
| Deviasi GR/PCS | ✓ | EP nilai baris identik · TU§D/§F/§G · TF§B 17 pola filter |
| Radar | ✓ (+FIX kategori link v3.23.4) | EP `_row_build` satu definisi · TR§108-110 · TF§H02 |
| Rekap Selisih IN | ✓ | EP `_cached_base` IDENTIK · UAT hash |
| Nominal | ✓ | EP `_result_df` IDENTIK nilai-per-nilai · UAT hash |
| Follow Up | ✓ | EP 21 nilai identik · TU§F · UAT persist lintas restart |
| Rincian PO | ✓ | EP · TU§K · UAT export sheet |

## E. Perbandingan business logic (mutakhir v3.23.4)

`test_engine_parity.py` — **23 PASS** (satu-definisi 9 mixin · kemurnian
business+ui_qt tanpa tkinter · parity perilaku nilai-per-nilai).
**TAMBAHAN v3.23.4**: `test_filter_qt.py` 40 cek (parity jalur-user vs
engine referensi 17 pola filter + race/stale/reset/tab-switch/cache) dan
**UAT comparison baseline vs v3.23.4: 32/32 identik** (pipeline hash +
kolom + 10 tab hash + export + persistensi — `tools/uat_realdata.py
--compare`). Optimasi filter & memori NOL perubahan nilai bisnis.

## F. CI & test (mutakhir v3.23.4, lokal + GitHub Actions)

| Gerbang | Hasil |
|---|---|
| ruff | **113 ≤ 201** (= baseline v3.23.3) |
| py_compile semua | PASS |
| Suite UI Tk penuh (Xvfb) | **1775/1775 PASS** (RC=0) |
| test_ui_qt (PySide6 produksi) | **47/47 PASS** |
| test_engine_parity | **23/23 PASS** |
| test_filter_qt (BARU v3.23.4) | **40/40 PASS** |
| test_mock (pipeline mock) | **ALL PASS** |
| UAT mekanisme mock (`uat_realdata.py`) | **9/9 PASS** |
| GitHub Actions branch `quality/v3.23.4-performance-uat` | lihat §FQG-v3.23.4.F |

## G. Build & smoke EXE Windows (era v3.23.1, historis — lihat FQG untuk mutakhir)

| | v3.23.0-b (`8ee5961`) | v3.23.1 (`37222a6`, excludes Tk) |
|---|---|---|
| Build | 81,2 s | 70,6 s |
| Verify | PySide6 155 file · qwindows.dll ✓ | sama |
| Artefak | 186,3 MB | **178,6 MB** (−7,7 MB) |

Smoke binary 23/23 PASS pada kedua build (bukti windows-latest).

## H. Benchmark (era v3.23.0 → bandingkan dengan FQG-v3.23.4.C/D)

Baseline v3.23.0/3.23.3: first render 2,58–22,45 s · filter 0,47–3,22 s ·
peak RSS 335–1.380 MB (4 skala, dataset sintetis —
`docs/BENCHMARK_QT_v3.23.0.md`).

---

# FQG-v3.23.4 — LAPORAN QUALITY GATE MUTAKHIR (3 Desember 2026)

Pekerjaan: *"MASTER TASK — POST v3.23.3: PERFORMANCE OPTIMIZATION,
DOCUMENTATION CLEANUP & REAL DATA UAT"* (6 temuan audit).

## A. Repository

- Branch: `quality/v3.23.4-performance-uat` (dari main `f9ee5fa`).
- Baseline: v3.23.3 @ `f9ee5fa` · Final: v3.23.4 (lihat `git log` branch).
- Commit per kelompok (audit-able):
  1. `ba89ac8` — dokumentasi sinkron (P2 ×3: CHANGELOG versi-kanonik
     netral · README 9→10 tab + baris Radar Anomali · headline versi
     root+app v3.23.4).
  2. `0c98db5` — optimasi FILTER (P1): profil cProfile 900k → hapus
     duplikasi combo-repopulate + cache nilai combo + `test_filter_qt.py`
     39 cek + `tools/profile_filter_qt.py`.
  3. `fbbca22` — optimasi MEMORI (P1): profil 3 lapis → pair-key subset ·
     dropna subset-kolom · rantai copy dihapus + 3 tools profiling.
  4. `ee90dc9` — UAT harness `tools/uat_realdata.py` +
     `docs/UAT_REAL_DATA_REPORT.md` (BLOCKED produksi, jujur).
  5. (commit final) — fix bug baseline radar kategori (terpisah §8) +
     regression H02 + FINAL_REPORT rewrite ini.
- TIDAK ada merge ke main / tag / GitHub Release (menunggu persetujuan
  user, sesuai perintah).

## B. Dokumentasi (temuan P2 #1–#3 — SEMUA FIXED)

| Temuan audit | Perbaikan | Bukti |
|---|---|---|
| Changelog pembuka menyebut v3.22.0 | Baris versi-kanonik NETRAL (sejarah pemindahan tetap di entri v3.22.0) | `CHANGELOG.md` baris 3 |
| README "9 tab analisa" | "10 tab" + tabel Tab Data memuat baris 🚨 Radar Anomali (urutan identik `_TABS` app.py) + deskripsi per-tab dicek | `README.md` §Fitur & §Tab Data |
| FINAL_REPORT head v3.23.1-a | Di-rewrite jadi laporan final bertingkat (historis + FQG-v3.23.4 mutakhir) | dokumen ini |
| Link `docs/FEATURE_PARITY.md` (dokumen tak pernah ada) | Matriks parity dipindah INLINE §D | dokumen ini |
| Sinkron versi | APP_VERSION=3.23.4 == CHANGELOG §1 == README root §76l == README app | kontrak suite Tk §1/§76l PASS (1775/1775) |

SETUP.bat / MULAI.bat / WORKFLOW-QT-PENDING.md diaudit — sudah benar
(PySide6 produksi + Tk hanya referensi regresi); AUDIT_PERFORMANCE_REPORT
dipertahankan sebagai arsip historis era v3.17.

## C. Filter — sebelum/sesudah (temuan P1 #4 — PASS, target terlampaui)

Profil pembuktian (`tools/profile_filter_qt.py`, cProfile 900k): 86%
waktu refresh filter = `_repopulate_kategori_combo` ×2 (merge artifact)
dgn 5,4jt string ops pandas per refresh; engine compute hanya ~10%
(worker thread). Fix: hapus duplikasi (idempotent — hasil identik) +
cache nilai combo per (identitas data, satuan_mode) + invalidasi
eksplisit saat mutasi in-place kategori manual.

| Skala | v3.23.3 | v3.23.4 | Peningkatan |
|---|---:|---:|---|
| 100k | 0,47 s | **0,155 s** | 3,0× |
| 300k | 1,38 s | **0,409 s** | 3,4× |
| 600k | 2,72 s | **0,800 s** | 3,4× |
| 900k | 3,22 s | **0,392 s** | **8,2×** |

- Target ≤2,5 s (900k): **TERLAMPAUI** (0,39 s).
- Event-loop: GUI-thread render saat filter 0,04–0,28 s; sort 0,09–0,13 s;
  scroll max-gap 0,01 s (semua skala) — GUI tetap responsif.
- Parity hasil: `test_filter_qt.py` 40/40 (17 pola edge: unicode/leading
  zero/spasi/case/negatif-format-ID/nol/NaN/CEK/multi-select/multi-kolom/
  0-baris/reset) + race 6-filter beruntun (generation-ID buang stale) +
  reset & ganti-tab saat worker jalan + cache invalidasi mutasi in-place.

## D. Memori — sebelum/sesudah (temuan P1 #5 — PASS, stretch hampir)

Profil pembuktian (3 tools: fase / per-engine peak sampler / granular
per-operasi): kontributor = `_compute_pivot` +220,5MB (pair-key concat
900k 2×) + `hitung_saldo_minus_pairs` +182,3MB (4× salinan frame + dropna
full-frame 98,2MB). Verifikasi anti-duplikasi: satu objek DataFrame
dipakai bersama (id identik) — bukan duplikasi.

| Skala | Peak v3.23.3 | Peak v3.23.4 | Hemat |
|---|---:|---:|---|
| 100k | 335 MB | 296,1 MB | −38,9 MB |
| 300k | 562 MB | 521,1 MB | −40,9 MB |
| 600k | 944 MB | 873,4 MB | −70,6 MB |
| 900k | 1.380 MB | **1.134,2 MB** | **−245,8 MB (−17,8%)** |

- Target stretch ≤1.100 MB (900k): **1.134,2 — belum penuh (−34 MB)**.
  Sisa terukur: fragmentasi arena allocator CPython + intermediate
  pandas (hash/drop_duplicates 900k). TIDAK ada dtype-downcast /
  presisi dikorbankan demi angka (aturan DATA CORRECTNESS > PERFORMANCE).
- First render ikut turun: 900k 22,45→20,78 s · 600k 15,78→14,08 s.
- Dataset kecil TANPA degradasi (100k justru −11,6%).
- Pergantian dataset: objek lama TERIRILIS (verifikasi id) — residual RSS
  = fragmentasi pymalloc, bukan leak. Tanpa `gc.collect()` hack.
- Uji RAM rendah: host benchmark = Linux RAM **3,9 GB** — dataset 900k
  (terberat) full-run tanpa crash/tekanan memori fatal (bukti empiris
  terbaik yang tersedia). Pengujian **Windows 4 GB aktual = BLOCKED**
  (tidak ada mesin Windows di environment pengerjaan).

## E. Real-Data UAT (temuan P1 #6 — BLOCKED produksi, mekanisme PASS)

- **BLOCKED**: file Excel produksi tidak tersedia di environment agent
  (pencarian menyeluruh; hanya artefak generator test). Sesuai ketentuan
  task: TIDAK ada klaim PASS produksi palsu.
- Yang terverifikasi: UAT mekanisme mock **9/9 PASS** (pipeline 923
  baris dari Excel 14-sumber · 10 tab · filter+reset · export 5-sheet
  roundtrip openpyxl · followup persist lintas restart).
- **Comparison baseline vs v3.23.4 (dataset identik): 32/32 identik**
  (hash nilai-per-nilai pipeline + kolom + 10 tab + export + persistensi).
- Harness untuk user menjalankan UAT produksi aktual tersedia:
  `python tools/uat_realdata.py --mode real --config config.json
  --work-dir C:\UAT_WORK` (+ `--compare` untuk diff baseline).
  Detail: `docs/UAT_REAL_DATA_REPORT.md`.

## F. Testing & CI (bukti log lokal + Actions)

Lokal (environment pengerjaan, Xvfb :61 + offscreen + glvnd vendor):
ruff 113 · py_compile OK · **suite Tk 1775/1775 (RC=0)** · test_ui_qt
**47/47** · parity **23/23** · test_filter **40/40** · test_mock ALL
PASS · UAT mock 9/9.

**GitHub Actions AKTUAL (hijau, 3 Des 2026, HEAD `bf9872e`):**
- Run **`47020139963`** (workflow_dispatch, branch kerja) — SUCCESS:
  - Job *Gerbang tes* (6m05s) — SEMUA step hijau: ruff baseline ·
    py_compile · validasi config · **suite Tk penuh (Xvfb)** · **mock
    end-to-end** · **test_ui_qt (UI produksi)** · **parity engine** ·
    thread hygiene · guard entry produksi · smoke 3 entry.
  - Job *Build + verify + smoke EXE* (2m25s) — SUCCESS: build_exe.py
    3-lapis (PyInstaller → verify paket → **smoke binary 23 cek**) +
    artefak `StockMonitor-windows-x64` 74,3 MB (zip) + `build-report`.
- Run **`47020128702`** (pull_request #1) — SUCCESS.

## G. Windows EXE (v3.23.4 — bukti aktual)

Build pada HEAD branch kerja sesuai arahan task §7 ("binary yang diuji
benar-benar berasal dari commit terbaru"): job Build+verify+smoke
SUCCESS (run `47020139963`, 2m25s) — konfigurasi packaging tak berubah
(spec `excludes=["tkinter"]` tetap; Tcl/Tk tidak masuk paket). Artefak
zip aplikasi 74,3 MB + laporan build tersedia di tab Actions (retensi
standar GitHub).

## H. Remaining Issues

| # | Isu | Dampak | Prioritas |
|---|---|---|---|
| 1 | Real-data UAT produksi belum dijalankan (BLOCKED — file tak tersedia) | Validasi data bisnis aktual tertunda ke user (harness siap) | **P1** — user jalankan `uat_realdata.py --mode real` |
| 2 | Target memori stretch 1.100 MB belum penuh (1.134,2 MB) | Operasional 4 GB masih layak (1,13 GB peak + OS) namun margin tipis | P2 — butuh rework fragmentasi (allocator) |
| 3 | First render 900k masih 20,8 s (compute engine di worker — GUI tak membeku, event-gap render 0,04 s) | Tunggu awal dataset besar; tidak memblokir interaksi | P2 |
| 4 | Perilaku baseline: identifier numeric-like ('007') tampil '7' di kolom ber-format angka (`_fmt_num`) | Kosmetik; kode resto produksi non-numeric tak terdampak | P3 — didokumentasikan (TF B02b/B02c) |
| 5 | max event-loop gap 1,0–1,7 s SEPERTI first render | Penyebab: `ctx.set_dataset` sinkron (build df + set model) di main thread, bukan compute (worker) | P3 |

## I. Rekomendasi

- **Layak UAT produksi**: YA — mekanisme end-to-end terverifikasi penuh
  (mock 9/9 + comparison 32/32 + regresi 1775+47+23+40). User menjalankan
  `tools/uat_realdata.py --mode real` pada data aktual sebelum rilis.
- **Layak operasional**: YA untuk merge ke main SETELAH (a) UAT produksi
  user PASS, (b) CI branch hijau, (c) build Windows + smoke binary pada
  HEAD branch hijau. Dataset ≤900k pada RAM 4 GB: layak (peak 1,13 GB) —
  validasi aktual di mesin Windows 4 GB tetap disarankan.
- **Batasan**: angka benchmark dari sandbox Linux (4-core, RAM 3,9 GB,
  offscreen) — mesin user Windows dapat berbeda; UAT produksi user
  menjadi keputusan akhir.
- **Langkah berikutnya**: (1) user review PR + jalankan UAT real;
  (2) merge; (3) tag v3.23.4 + GitHub Release (butuh persetujuan user);
  (4) backlog: fragmentasi allocator (issue #2), startup 900k (#3).

---

*Semua angka dalam laporan ini berasal dari log pengujian aktual yang
dijalankan ulang pada tanggal laporan (bukan salinan laporan lama);
riwayat kegagalan era sebelumnya dipertahankan di bagian historis.*
