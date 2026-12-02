# FINAL QUALITY GATE REPORT — Stock Monitoring PySide6 (v3.23.x)

Tanggal: 2 Desember 2026 · Baseline sebelum perbaikan: v3.22.1 @ `a7e1068`
Head akhir: v3.23.1-a @ `37222a6` · Semua CI hijau (push + workflow_dispatch).

## A. Kondisi repository sebelum perbaikan

- HEAD `a7e1068` (v3.22.1) — UI PySide6 produksi + kategori manual + benchmark.
- **Workflow CI lama (v3.9.68)**: TIDAK menjalankan `test_ui_qt.py`, tanpa
  guard entry produksi, tanpa thread hygiene, tanpa packaged smoke test.
- **Qt masih mengimpor class widget Tk** untuk engine-adapter (9 class view).
- `build_exe.py` berhenti di "PyInstaller sukses" — tanpa verify/smoke.
- README app masih menyebut "Python + Tkinter" + versi v3.21.1.
- `WORKFLOW-QT-PENDING.md` menunggu token ber-scope `workflow`.

## B. Temuan yang berhasil diperbaiki

1. CI workflow v3.23.0 final diaktifkan (17 step tests + build Windows 3-lapis).
2. Decoupling P1: lapisan `src/business/` (22 modul murni) — UI Qt berhenti
   mengimpor class widget Tk; **nol tkinter di grafik jalur produksi**.
3. Smoke test mode EXE (`SM_SMOKE_TEST=1`, 23 cek) + `build_exe.py` 3 lapis.
4. Parity engine: `test_engine_parity.py` (23 cek) — satu-definisi 9 mixin +
   parity nilai-per-nilai Tk↔Qt pada dataset mock yang sama.
5. FIX produksi: `closeEvent` crash saat worker deleted (shiboken RuntimeError).
6. Packaging: `excludes=["tkinter"]` diterapkan SETELAH bukti (kontrak §10).
7. Dokumentasi README×2, SETUP.bat, requirements, WORKFLOW-QT-PENDING (resolved).
8. Screenshot 22 PNG (10 tab × 2 resolusi + maximized) di `docs/screenshots/`.
9. Benchmark re-run 4 skala + laporan `docs/BENCHMARK_QT_v3.23.0.md`.

## C. Daftar file berubah (5 commit)

| Commit | Isi |
|---|---|
| `77aeb49` v3.23.0 | +`src/business/*` (22), extract via `tools/extract_engine.py`, shim di 21 file `src/ui/*`, import `src/ui_qt/*` → business, smoke mode `app.py`, `build_exe.py` 3-lapis, workflow CI, `test_engine_parity.py`, version 3.23.0 |
| `ce9fa9b` v3.23.0-a | HOTFIX urutan step CI (verifikasi setelah pip install) |
| `8ee5961` v3.23.0-b | FIX guard `rem` false-positive + `__iid` hidden + benchmark doc + screenshots |
| `f80b242` v3.23.1 | spec `excludes=["tkinter"]` (bukti lengkap) + screenshot tool |
| `37222a6` v3.23.1-a | FIX guard spec (excludes sah; guard entry Analysis/hiddenimports) |

## D. Status 10 tab — SEMUA HIJAU

Lengkap: `docs/FEATURE_PARITY.md` (matriks + bukti per fitur). Summary:

| Tab | Parity bukti | Test |
|---|---|---|
| Config (incl. Kategori Manual) | ✓ | TU§O 8 cek · TR§92/94 · modul sama |
| Proses | ✓ | TU§H/I/J (worker/log/cancel) |
| Pivot | ✓ | EP items 30=30 · TU§E freeze-pane |
| Deviasi GR/PCS | ✓ | EP nilai baris identik · TU§D/§F/§G |
| Radar | ✓ | EP `_row_build` satu definisi · TR§108-110 |
| Rekap Selisih IN | ✓ | EP `_cached_base` IDENTIK 93×21 |
| Nominal | ✓ | EP `_result_df` IDENTIK nilai-per-nilai |
| Follow Up | ✓ | EP 21 nilai identik · TU§F |
| Rincian PO | ✓ | EP · TU§K |

## E. Perbandingan business logic

`test_engine_parity.py` — **23 PASS**:
- §1 identitas: `DeviasiView._compute_pivot is DeviasiEngineMixin._compute_pivot`
  (dst. 9 method) — TIDAK ada duplikasi formula.
- §2/§3 kemurnian: 22 modul business + 11 modul ui_qt dimuat TANPA tkinter.
- §4 perilaku: pipeline mock sama → nominal `_result_df` identik
  nilai-per-nilai; rekap IN `_cached_base` identik (93×21, 0 sel beda);
  deviasi baris+nilai identik; pivot items 30=30; followup 21 nilai identik.

## F. CI & test (GitHub Actions aktual)

Run terakhir `37222a6` (push + dispatch): **success**.
17 step: ruff(≤201) · py_compile · config · **suite Tk 1775** · mock ·
**test_ui_qt** · **parity engine** · thread hygiene · guard entry · smoke 3 entry.
Lokal: suite Tk **1775/1775** · test_ui_qt **47/47** · parity **23/23** ·
mock ALL PASS · ruff **135 ≤ 201**.

## G. Build & smoke EXE Windows (bukti windows-latest)

| | v3.23.0-b (`8ee5961`) | v3.23.1 (`37222a6`, excludes Tk) |
|---|---|---|
| Build | 81,2 s | 70,6 s |
| Verify | PySide6 155 file · **qwindows.dll** ✓ · config.json ✓ | sama |
| Artefak | 186,3 MB | **178,6 MB** (−7,7 MB, Tcl/Tk hilang) |
| **SMOKE BINARY** | **23/23 PASS** | **23/23 PASS** |
| Log | `build-report` artefak GHA | sama |

Smoke cek: qapp offscreen · MainWindow · **10 tab init+on_shown** ·
imports pipeline (pandas/openpyxl/calamine/pyxlsb di konteks frozen) ·
config/settings/followup read+rw non-destruktif · runtime dir writable ·
clean close · tanpa crash.log. Build lokal Linux juga hijau (verify +
smoke 23/23, artefak 404,8 MB, TCL/TK hilang dari `_internal`).

## H. Benchmark (re-run, sebelum vs sesudah decoupling)

| Skala | First render (v3.22.1 → v3.23.x) | Peak RSS |
|---|---|---|
| 100k | 2,61 s → **2,58 s** | 335 MB |
| 300k | 7,00 s → 7,28 s | 562 MB |
| 600k | 15,71 s → 15,78 s | 944 MB |
| 900k | 22,44 s → 22,45 s | 1.430 → **1.380 MB** |

Scroll max-gap 0,01 s di semua skala; sort 0,09–0,11 s; compute vs render
dipisah (render main-thread 0,21–1,45 s). **Tidak ada degradasi** pasca
decoupling; peak 900k −3,5%. Detail: `docs/BENCHMARK_QT_v3.23.0.md`.

## I. Audit arsitektur & dependency Tkinter

- Grafik jalur produksi: `run_app.py → src/ui_qt → src/business` —
  **0 import tkinter** (bukti runtime subprocess: CLEAN; EXE tanpa Tcl/Tk).
- Satu-satunya `import tkinter` tersisa: lazy `_notify_recovery` di
  `business/followup.py` (dialog pemulihan jalur Tk; guard ImportError —
  headless aman). Tak pernah dieksekusi di jalur Qt.
- UI Tk legacy (`src/ui/*`) kini WISHER tipis: class view mewarisi Mixin
  engine yang sama + shim re-export — bukan sumber formula lagi.
- `excludes=["tkinter"]` ditambahkan SETELAH tiga bukti (parity §3, smoke
  source, smoke binary) — sesuai kontrak §10.

## J. Screenshot UI/UX

`docs/screenshots/` — 22 PNG: 10 tab × (1366×768, 1920×1080) + maximized.
Review: layout rapi, heatmap & freeze-pane benar, tidak ada widget
terpotong, dialog aman (smoke non-modal), zoom 80% default konsisten.
Perbaikan hasil audit: kolom internal `__iid` kini disembunyikan.

## K. Masalah tersisa (jujur)

1. **§109-C1 suite Tk** — race memo single-entry `detect_shift_anomalies`
   antar worker async (popup §106 late-finish menimpa memo sebelum C1
   membaca). 1774/1775; bukan correctness (B1-B3 PASS; parity PASS);
   memo = cache optimisasi. Belum diubah (test tidak boleh diubah & race
   pre-existing design). Kandidat perbaikan berikutnya: memo per-identitas
   df dengan evict LRU (butuh koordinasi kontrak test).
2. Filter 900k O(n) 3,2 s di main thread — kandidat async berikutnya.
3. Peak RSS 900k 1,38 GB — masih tinggi utk mesin 4 GB (opsi evict-cache
   & downcast dtype, belum dilakukan demi correctness).
4. `benchmark_views.py` (Tk) tidak di-setara-kan dgn Qt — tidak diklaim
   perbandingan Tk vs Qt (kontrak master task §7).
5. GitHub Release/tag belum dibuat (menunggu persetujuan; workflow siap).

## L. Rekomendasi operasional

- **SIAP PRODUKSI**: gunakan artefak `StockMonitor-windows-x64` dari run
  `37222a6` (atau tag `v3.23.1` bila user ingin rilis resmi + Release).
- Update produksi: timpa folder aplikasi; `config.json`/`settings.json`/
  `followup.json` pengguna di samping .exe TIDAK tertimpa (terverifikasi
  smoke §8-§9).
- Lanjutan opsional: memo per-df LRU (§109-C1), filter async (900k),
  cache eviction untuk mesin 4 GB.

---

## M. ADDENDUM — DEEP AUDIT v3.23.2 (audit mendalam pasca-laporan)

User: *"Deep audit dan fix dan push to github repo stock monitoring"*.

**Hasil audit lingkup penuh (semua bukti lokal + CI):**

| Area | Hasil | Bukti |
|---|---|---|
| Suite Tk penuh (§109-C1 termasuk) | **1775/1775 PASS, EXIT=0** | `/tmp/suite_tk.log` — §109-C1 PASS, race memo TAK muncul lagi |
| TRACE-TEMP residue anomali_shift | BERSIH (0) | rg `_trace_call` src/ tools/ = 0 |
| parity engine | 23/23 PASS | test_engine_parity (27,9s) |
| test_ui_qt | 47/47 PASS | offscreen 2,9s |
| smoke mode | 23/23 + EXIT propagation teruji 2 sisi | 22/23→EXIT=1 · 23/23→EXIT=0 |
| ruff | 140 ≤ baseline 201 (0 isu serius — semua gaya) | `--statistics`: BLE001/RUF100/ISC004/PLC0414 dst |
| secrets/token di source & tracked files | BERSIH (0) | rg `ghp_…` = 0 |
| hardcoded path | hanya komentar docstring historis | rg `/home/z` |
| tkinter di business | hanya lazy-guard ImportError followup + docstring (kontrak v3.23.1) | sed 330-365 followup.py |
| atomic write | os.replace di semua modul persisten | followup.py:360,929 · app.py:363,575 |
| spec PyInstaller | excludes=["tkinter"] terdokumentasi + guard CI entry run_app.py | stock-monitoring.spec:143 |

**Dua temuan diperbaiki (v3.23.2):**

1. **P0 `run_app.py` exit-code propagation** — `main()` polos membuang
   hasil smoke → gerbang `build_exe._smoke_binary` (`ok = rc == 0`)
   false-negative: EXE gagal smoke tetap "lulus". Fix
   `raise SystemExit(main())` — teruji dua sisi.
2. **Smoke `no_crash_log_after_close` uji DELTA** `_crash_sig(size,mtime_ns)`
   — crash.log basi dari run lama tidak lagi memicu false-positive
   "BARU tertulis saat close" (tetap di-flag startup, semestinya).

**Fix mengikuti (v3.23.2-a):** kontrak §76l headline README ROOT wajib
ikut APP_VERSION — bump versi tanpa update headline membuat CI merah
4df5c39 (1774/1775, hanya §76l). Diperbaiki root+app README; pelajaran
tercatat: dua kontrak sinkron versi = CHANGELOG §1 + README ROOT §76l.

Re-dispatch build EXE di c052439 membuktikan HEAD final terbangun +
smoke binary lulus.
