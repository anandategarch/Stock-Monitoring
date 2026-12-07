# PERFORMANCE_OPTIMIZATION_REPORT — v3.23.15 (perf/v3.23.15-zero-logic)

**Kontrak kelas besi: ZERO LOGIC CHANGE · ZERO OUTPUT REGRESSION · LOWER RAM · FASTER PROCESSING.**
Setiap perubahan dibuktikan lawan implementasi pra-optimasi (frozen reference @ git `728008f` / v3.23.14) dengan perbandingan EKSAK; benchmark before/after diukur di MESIN & DATASET YANG SAMA, sekuensial (tanpa kontensi CPU), best-of-3.

---

## 1. Ringkasan eksekutif

| Lapis | Metrik (900k baris, 3.240 pasangan) | Before | After | Δ |
|---|---|---|---|---|
| Engine | `_pair_frames` | 3.616 s | 0.722 s | **5.01×** |
| Engine | `_pair_series_maps` | 2.857 s | 0.606 s | **4.71×** |
| Engine | `_pair_kategori_map` | 2.868 s | 0.738 s | **3.88×** |
| Engine | `detect_shift_anomalies` (radar flow penuh) | 3.574 s | 0.941 s | **3.80×** |
| Render | format kolom `map_unique` vs `.map` | 0.815 s | 0.287 s | **2.84×** |
| Pipeline | tahap audit `build_audit_from_app` | 1.44 s | 1.03 s | **1.40×** |
| Pipeline | end-to-end cold (549k baris, 190 file) | 8.15 s | 7.70 s | 1.06× (I/O-Excel dominan) |
| RAM | `_pair_frames` peak | +310.7 MB | +82.9 MB | **−73%** |
| RAM | `_pair_series_maps` peak | +114.0 MB | +6.2 MB | **−95%** |
| RAM | `_pair_kategori_map` peak | +118.1 MB | +32.7 MB | **−72%** |

Skala lain (100k/300k/600k) konsisten: engine 3.8–5.5×, format 2.8×, audit 1.31–1.45×.

**Output: 100% identik** — 104 cek parity frozen-reference PASS; fingerprint pipeline+engine 26 kunci hash identik before==after; 15 suite regresi HIJAU.

---

## 2. Metode pembuktian (disiplin bukti-dulu)

1. **`test_perf_parity.py`** (baru, 104 cek / 10 sektor §1–§10) — setiap fungsi yang diubah dibandingkan lawan SALINAN VERBATIM implementasi pra-optimasi pada dataset ADVERSARIAL (NaN/None campuran, int-vs-float ekual `1`/`1.0`, tanggal fraksional/negatif/nol, duplikat (pasang,tgl) last-wins, IN multi-nomor urutan+dedup, kategori blank 6 varian, nama numerik `'100383.0'`, kolom hilang, dtype object campuran) + big-random (~28k baris terseed). Cek mencakup: dict `==` **+ urutan kunci** (konsumsi joins), DataFrame `==` penuh (detect_shift end-to-end 3 mode saldo-sistem), mask Series `==` (filter), Series `==` nilai+index+dtype+name (formatter).
2. **`benchmarks/fingerprint.py`** (baru) — pipeline produksi penuh (build_append1 → rincian PO → maps → audit 2 varian → harga 41.09) + engine di atas frame yang sama, di-hash sel-per-sel: **26 kunci identik** antara worktree baseline (`728008f` pristine, `git worktree`) dan branch perf — termasuk `audit_df`, `audit_kpi`, `sa_map`/`bk_map`, `pair_frames`, `detect_*`, `com_*`, `dup_doc_numbers`.
3. **`benchmarks/engine_bench.py`** (baru) — 4 skala (100k/300k/600k/900k), best-of-3, sampler RSS 50 ms, digest hasil per fungsi (digest before == after di semua skala — beban kerja identik terbukti).
4. **Regresi penuh** — 15 suite (lihat §5).
5. **ruff** — 62 isu `src/` == baseline 62 (0 isu baru; diff selisih semuanya line-shift isu pra-ada).

---

## 3. Perubahan (per commit, branch `perf/v3.23.15-zero-logic`)

### SETUP (a9218ab)
`test_perf_parity.py` (104 cek) + `benchmarks/engine_bench.py` + `benchmarks/fingerprint.py`.

### STAGE 3 — ENGINE (2749cf9)
- **`src/pipeline/helpers.py`** — `map_unique(series, fmt_fn)` BARU: unique-first twin `series.map(fmt)` (factorize C-level; fmt hanya untuk nilai UNIK; baris NA diformat per-baris — None vs NaN vs `pd.NA` dibedakan persis jalur `.map`; dtype bool inference mirror `.map`; name/index dipertahankan). Kontrak: formatter WAJIB murni fungsi nilai & invariant-ekualitas (semua formatter produksi memenuhi — float-coercing/string-based). + `_WS_COLLAPSE_RE` precompiled.
- **`src/business/anomali_shift.py`** `_pair_frames` — loop per-baris 900k → factorize + `np.bincount` (penjumlahan IN/BM/SO BERURUTAN BARIS — bit-identik `slot[0] +=` lama), DEV last-wins segmen stable-sort, IN slot nomor/PO ordered-dedup keep-first per (pasang, tgl), urutan kunci `out`/`in` = kemunculan-pertama (persis), kategori = non-blank pertama, disp = baris pertama. **5.01×; RAM −73%.**
- **`src/business/radar_engine.py`** `_pair_series_maps` — last-wins per (pasang, tgl) via `np.lexsort` stable + `dict(zip)` per segmen pasangan. **4.71×; RAM −95%.** `_pair_kategori_map` — mask non-blank + keep-first per pasangan. **3.88×; RAM −72%.**

### STAGE 2 — PIPELINE (30267c4)
Twin series `norm_nama_*_key_series` (pre-existing, paritas per-elemen terdokumentasi + dibuktikan §5) dipasang di SEMUA peta besar: `src/main.py` `_extract_append1_maps` (peta SA/BK), `fn_audit` ×4 blok (`_attach_so_kemarin`, `_apply_kode_it_ri`, `_apply_po_menunggu`, COM Qty BK), `in_selisih_engine` (kunci dup + fallback `_detail_for`), `doc_codes.duplicated_doc_numbers`, `deviasi_engine` (override 42.17 `_ss_keys`, Dev. Bulan Lalu `_r53/_b53/_s53`, RI Balancing, Beda-Resto-Lain), + `_tgl_key` via `map_unique`. Regex precompiled module-level: `helpers._WS_COLLAPSE_RE`, `nominal_common._KAT_COM_RE_I/_KAT_PKG_RE_I` (**semantik per-situs dipertahankan** — jalur lambda ber-IGNORECASE vs `str.contains` case-sensitive), `deviasi_file` ×3, `deviasi_engine._COL_H_RE`. `nominal_common` lambda kategori → `map_unique` (bool dtype dijaga). Hasil: tahap audit **1.31–1.45×**; pipeline end-to-end 1.06–1.10× (dibatasi I/O Excel 190 file).

### STAGES 4–6 — RENDER/FILTER (59e7bfc)
- `widgets_base.filter_disp_mask` — label `⧩` via `_disp_map_series` unique-first **dengan guard invariance**: object dtype ber-unik non-str (int `1` vs float `1.0` — `str()` beda untuk nilai ekual) → fallback jalur `.map` asli eksak; dtype non-object aman. Mask identik (§7: label `'(Kosong)'`/`'␣'`/`'nan'`, dtype numeric, sel unhashable, mixed int/float × 4 sel).
- `deviasi_engine._format_col_series` — SEMUA cabang (Dev to BOM% / Rank / Nominal / Dev. Bulan Lalu / CEK paren-aware / default) → `map_unique`; popup ⧩ + APPLY + render tak lagi memformat ulang seluruh kolom per sel. **2.84×** (0.815→0.287 s @ 900k).
- `in_selisih_engine._format_col_values` — Tanggal/KEEPZERO/NUM → `map_unique`.

### LINT + REVERT (59bec8f)
`com_gap_map` mikro-vektor `valid` **DIREVERT** — pengukuran bersih data 31-hari realistik (200/2000/6000 pasangan) hanya 0.92–1.04× (NETRAL; klaim 1.63× tak terreproduksi di mesin ini). Per disiplin "tanpa peningkatan terukur ≥15–20% jangan dicatat sukses", kompleksitas tanpa manfaat dihapus (fungsi kembali byte-sama → paritas trivial). + pembersihan ruff (F841/F401/RUF059/I001) → 62 == baseline 62.

---

## 4. Bukti RAM (terisolasi, proses per-fungsi, 900k)

| Fungsi | ref (pra) peak | live peak | Δ |
|---|---|---|---|
| `_pair_frames` | +310.7 MB | +82.9 MB | −73% |
| `_pair_series_maps` | +114.0 MB | +6.2 MB | −95% |
| `_pair_kategori_map` | +118.1 MB | +32.7 MB | −72% |

Akar: jalur lama membangun **objek Python per baris** (string kunci ternormalisasi `barang.map(norm)` = ±900k objek str baru per kolom ×3-4 peta + zip 11 kolom `.tolist()`); twin membangun string hanya untuk **nilai unik** dan berbagi pointer (fancy-index) — baris tinggal pointer 8-byte ke string unik.

---

## 5. Regresi (15 suite, semua HIJAU)

| Suite | Hasil |
|---|---|
| test_ui_redesign | **1775 PASS · 0 FAIL** |
| test_mock | **ALL TESTS PASSED** |
| test_calc_audit | 71 PASS · 0 FAIL |
| test_ui_qt | 58 PASS · 0 FAIL |
| test_engine_parity | 23 PASS · 0 FAIL |
| test_ui_layout | 22 PASS · 0 FAIL |
| test_uiux_audit_v32311 | 21 PASS · 0 FAIL |
| test_zoom_fit | 33 PASS · 0 FAIL |
| test_header_ux_perf | 34 PASS · 0 FAIL |
| test_filter_column_deep | 54 PASS · 0 SKIP |
| test_funnel_click_all_tabs | 87 PASS · 0 FAIL |
| test_filter_qt | SEMUA LULUS |
| test_filter_actions_v32312 | 27 PASS · 0 FAIL |
| test_setup_nominal_v32313 | 25 PASS · 0 FAIL |
| **test_perf_parity (BARU)** | **104 PASS · 0 FAIL** |

Catatan lingkungan (bukan kode): sandbox tanpa glvnd → `test_uiux_audit_v32311` mengimpor `PySide6.QtWidgets` sebelum bootstrap gagal `libEGL.so.1` — **identik di worktree baseline** (pre-existing env; repo punya `vendor/qt-libs` + `_qtbootstrap` yang dipakai suite lain). Dengan `LD_LIBRARY_PATH=vendor/qt-libs` suite lulus 21/0.

---

## 6. Yang TIDAK berubah (janda anti-regresi)

- SELURUH formula bisnis: Rank (Nama Barang + satuan class), Dev to BOM%, Nominal harga 41.09, saldo sistem 42.17, running stock, SO H-2..H+2, Deviasi, CEK semua kondisi, Shift Deviasi (G1–G4 + override titik H), COM Tinggi/Rendah, Potensi PO, Beda dari Resto Lain, GR/PCS.
- SELURUH perilaku UI: zoom, AutoFilter (daftar nilai/label `(Kosong)`/`␣`, reopen, sort pasca-filter), copy Excel-style, Follow Up checkbox, highlight, heatmap, tooltip, separator grup, kolom tersembunyi, pivot freeze pane.
- Refresh kontrak: perubahan satu file hanya mebandingkan ulang file itu; perbandingan float tanpa toleransi otomatis baru; UI teknologi tidak diganti.
- `com_gap_map`, `_build_matrices`, CEK lambda filter, `_prepare_rows` loop render, dict-map C-level (`_ss_lookup`/`_lmap53`/`_fb53`/`_aktif_lookup`/`_kategori_lookup`) — tidak disentuh.

---

## 7. Reproduksi

```bash
python3 test_perf_parity.py                                   # 104 PASS
python3 benchmarks/engine_bench.py --tag <nama>               # 4 skala
python3 benchmarks/synth_data.py --out <dir> --restos 60 --barang 30
python3 benchmarks/fingerprint.py --data-dir <dir> --config <dir>/config.json --tag <nama>
bash run_tests.sh                                             # 10 suite harness
```

Baseline before/after disimpan: `benchmarks/results/engine_bench_{before,after}_*.json`, `pipeline_{before-big-clean,after-big}_*.json`, `fingerprint_{before,after}.json`.
