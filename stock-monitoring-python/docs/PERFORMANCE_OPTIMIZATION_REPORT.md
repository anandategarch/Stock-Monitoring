# PERFORMANCE_OPTIMIZATION_REPORT — v3.23.15 (perf/v3.23.15-zero-logic)

**Kontrak kelas besi: ZERO LOGIC CHANGE · ZERO OUTPUT REGRESSION · LOWER RAM · FASTER PROCESSING.**
Setiap perubahan dibuktikan lawan implementasi pra-optimasi (frozen reference @ git `728008f` / v3.23.14) dengan perbandingan EKSAK; benchmark before/after diukur di MESIN & DATASET YANG SAMA, sekuensial (tanpa kontensi CPU), best-of-3. **Semua angka di bawah direproduksi dari JSON bukti ter-commit `benchmarks/results/` (audit lanjutan PR #11 — lihat §8); verifikasi otomatis: `tools/verify_benchmarks_v32315.py` (84 cek, jadi gerbang CI).**

---

## 1. Ringkasan eksekutif

MIKRO-FUNGSI ENGINE (best-of-3 @ 900k baris, 3.240 pasangan — file: `engine_bench_{before,after}_*.json`):

| Fungsi | Before | After | × |
|---|---|---|---|
| `_pair_frames` | 3.379 s | 0.724 s | **4.67×** |
| `_pair_series_maps` | 2.752 s | 0.628 s | **4.38×** |
| `_pair_kategori_map` | 2.844 s | 0.794 s | **3.58×** |
| `detect_shift_anomalies` (radar flow penuh) | 3.586 s | 0.932 s | **3.85×** |
| `com_gap_map` (kode tak diubah — kontrol) | 2.813 s | 2.786 s | 1.01× (netral, jujur) |
| `.map(_fmt_num)` vs `map_unique` | 0.802 s | 0.291 s | **2.76×** |
| `.map(norm_barang)` vs twin series | 1.267 s | 0.078 s | **16.4×** |

Skala 100k/300k/600k konsisten: engine 3.5–5.1× (lihat `benchmark_summary_v32315.json`).

RAM ENGINE TERISOLASI per fungsi (proses segar per fungsi, peak=max-of-3 — file: `peak_probe_{before,after}_*.json`):

| Fungsi | peak before | peak after | Δ |
|---|---|---|---|
| `_pair_frames` | +315.8 MB | +225.1 MB | **−29%** |
| `_pair_series_maps` | +135.5 MB | +40.3 MB | **−70%** |
| `_pair_kategori_map` | +117.1 MB | +70.4 MB | **−40%** |
| `detect_shift_anomalies` | +197.2 MB | +23.2 MB | **−88%** |

APLIKASI KESELURUHAN (terpisah dari mikro — file: `pipeline_*.json`, `views_qt_*.json`):

| Metrik | Before | After | × |
|---|---|---|---|
| Pipeline end-to-end cold (549k baris, 190 file Excel) | 8.699 s | 7.606 s | 1.14× (I/O-Excel dominan) |
| Pipeline warm / refresh_all | 7.19 / 8.27 s | 6.26 / 6.77 s | 1.15× / 1.22× |
| **First render Qt @ 900k** (2 run/sisi) | 10.045 · 9.657 s | 6.947 · 7.094 s | **1.36–1.45×** (compute 6.708→3.621 s = 1.85×) |
| Filter render (kategori → Semua, cache hit) | 1.476 s | 1.366 s | 1.08× |
| Sort dua pass | 0.738 s | 0.193 s | 3.8× |
| Peak RSS proses PIPELINE (cold/warm) | 501.9 / 533.4 MB | 501.6 / 529.2 MB | netral–turun sedikit |
| Peak RSS steady-state app Qt (final) | 734.5 MB | 714.3 MB | **−3%** |
| Peak RSS TRANSIENT whole-app Qt (2 run/sisi) | 955.0 · 956.0 MB | 1119.4 · 1078.4 MB | **+15% (naik — jujur)** |

**Catatan RAM jujur (audit PR #11):** peak *transient* whole-app Qt terukur **+15% lebih tinggi** setelah optimasi (konsisten di 2 run per sisi) — mekanisme: render/compute kini jauh lebih cepat sehingga alokasi banyak tab hidup bersamaan dalam window lebih pendek (watermark RSS lebih tinggi), bukan kebocoran: final steady-state **turun −3%**, dan RAM per-fungsi engine terisolasi **turun −29..−88%**. Nilai RAM watermark RSS sensitif urutan alokasi (terbukti: pengukuran sekuensial vs terisolasi memberi delta 2× berbeda — karena itu probe terisolasi `peak_probe.py` ditambahkan sebagai bukti attribution yang bersih).

**Output: 100% identik** — 104 cek parity frozen-reference PASS; fingerprint pipeline+engine **26 kunci hash identik before==after**; digest engine_bench identik **di seluruh 4 skala × 4 fungsi**; fingerprint dingin pipeline identik; 15 suite regresi HIJAU.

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
- **`src/business/anomali_shift.py`** `_pair_frames` — loop per-baris 900k → factorize + `np.bincount` (penjumlahan IN/BM/SO BERURUTAN BARIS — bit-identik `slot[0] +=` lama), DEV last-wins segmen stable-sort, IN slot nomor/PO ordered-dedup keep-first per (pasang, tgl), urutan kunci `out`/`in` = kemunculan-pertama (persis), kategori = non-blank pertama, disp = baris pertama. **4.67×; RAM terisolasi −29%.**
- **`src/business/radar_engine.py`** `_pair_series_maps` — last-wins per (pasang, tgl) via `np.lexsort` stable + `dict(zip)` per segmen pasangan. **4.38×; RAM terisolasi −70%.** `_pair_kategori_map` — mask non-blank + keep-first per pasangan. **3.58×; RAM terisolasi −40%.** (angka diukur ulang pasangan fresh — lihat §8; klaim awal sesi awal 5.01×/4.71×/3.88× dgn RAM −73/−95/−72% tercantum di §1 lama dan kini dikoreksi ke bukti ter-commit.)

### STAGE 2 — PIPELINE (30267c4)
Twin series `norm_nama_*_key_series` (pre-existing, paritas per-elemen terdokumentasi + dibuktikan §5) dipasang di SEMUA peta besar: `src/main.py` `_extract_append1_maps` (peta SA/BK), `fn_audit` ×4 blok (`_attach_so_kemarin`, `_apply_kode_it_ri`, `_apply_po_menunggu`, COM Qty BK), `in_selisih_engine` (kunci dup + fallback `_detail_for`), `doc_codes.duplicated_doc_numbers`, `deviasi_engine` (override 42.17 `_ss_keys`, Dev. Bulan Lalu `_r53/_b53/_s53`, RI Balancing, Beda-Resto-Lain), + `_tgl_key` via `map_unique`. Regex precompiled module-level: `helpers._WS_COLLAPSE_RE`, `nominal_common._KAT_COM_RE_I/_KAT_PKG_RE_I` (**semantik per-situs dipertahankan** — jalur lambda ber-IGNORECASE vs `str.contains` case-sensitive), `deviasi_file` ×3, `deviasi_engine._COL_H_RE`. `nominal_common` lambda kategori → `map_unique` (bool dtype dijaga). Hasil: tahap audit **1.31–1.45×**; pipeline end-to-end 1.06–1.10× (dibatasi I/O Excel 190 file).

### STAGES 4–6 — RENDER/FILTER (59e7bfc)
- `widgets_base.filter_disp_mask` — label `⧩` via `_disp_map_series` unique-first **dengan guard invariance**: object dtype ber-unik non-str (int `1` vs float `1.0` — `str()` beda untuk nilai ekual) → fallback jalur `.map` asli eksak; dtype non-object aman. Mask identik (§7: label `'(Kosong)'`/`'␣'`/`'nan'`, dtype numeric, sel unhashable, mixed int/float × 4 sel).
- `deviasi_engine._format_col_series` — SEMUA cabang (Dev to BOM% / Rank / Nominal / Dev. Bulan Lalu / CEK paren-aware / default) → `map_unique`; popup ⧩ + APPLY + render tak lagi memformat ulang seluruh kolom per sel. **2.76×** (0.802→0.291 s @ 900k, pasangan fresh ter-commit).
- `in_selisih_engine._format_col_values` — Tanggal/KEEPZERO/NUM → `map_unique`.

### LINT + REVERT (59bec8f)
`com_gap_map` mikro-vektor `valid` **DIREVERT** — pengukuran bersih data 31-hari realistik (200/2000/6000 pasangan) hanya 0.92–1.04× (NETRAL; klaim 1.63× tak terreproduksi di mesin ini). Per disiplin "tanpa peningkatan terukur ≥15–20% jangan dicatat sukses", kompleksitas tanpa manfaat dihapus (fungsi kembali byte-sama → paritas trivial). + pembersihan ruff (F841/F401/RUF059/I001) → 62 == baseline 62.

---

## 4. Bukti RAM (terisolasi per-fungsi via `benchmarks/peak_probe.py`, proses segar per fungsi, 900k, peak=max-of-3)

| Fungsi | ref (pra) peak | live peak | Δ |
|---|---|---|---|
| `_pair_frames` | +315.8 MB | +225.1 MB | −29% |
| `_pair_series_maps` | +135.5 MB | +40.3 MB | −70% |
| `_pair_kategori_map` | +117.1 MB | +70.4 MB | −40% |
| `detect_shift_anomalies` (flow penuh) | +197.2 MB | +23.2 MB | −88% |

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
python3 benchmarks/engine_bench.py --tag <nama>               # 4 skala best-of-3
python3 benchmarks/peak_probe.py --fn all --tag <nama> --reps 3   # RAM terisolasi per fungsi
python3 benchmarks/synth_data.py --out <dir> --restos 60 --barang 30
python3 benchmarks/fingerprint.py --data-dir <dir> --config <dir>/config.json --tag <nama>
python3 benchmarks/benchmark_views_qt.py --target-rows 900000 --tag <nama>   # first render + filter + 10 tab + peak whole-app
bash run_tests.sh                                             # 11 suite harness (parity ikut)
python3 tools/summarize_benchmarks_v32315.py                 # ringkasan dari file mentah
python3 tools/verify_benchmarks_v32315.py                    # 84 cek bukti (gerbang CI)
```

Bukti before/after TER-COMMIT di `benchmarks/results/` (pasangan fresh sesi audit, script identik kedua sisi — before di git worktree `728008f`):

| Artefak | File |
|---|---|
| Mikro engine 4 skala | `engine_bench_{before,after}_*.json` |
| RAM terisolasi per fungsi | `peak_probe_{before,after}_*.json` |
| Fingerprint output (26 kunci) | `fingerprint_{before,after}.json` |
| Pipeline end-to-end (549k, 190 file) | `pipeline_{before,after}-big_*.json` |
| UI Qt 900k (2 run/sisi) | `views_qt_{before,after}*` × 2 |
| Ringkasan (mikro vs aplikasi DIPISAH) | `benchmark_summary_v32315.json` |

---

## 8. AUDIT LANJUTAN PR #11 (sesi ke-2 — gerbang CI + bukti ter-commit + jujur RAM)

Sesi audit lanjutan menjawab 6 kriteria penyelesaian PR:

1. **Sinkronisasi versi** — README root & README aplikasi kini `v3.23.15` (= `src/version.py` = entri teratas CHANGELOG; §76l `test_ui_redesign` hijau kembali — sebelumnya README masih `v3.23.14` → suite gagal 1 cek).
2. **Parity jadi GERBANG WAJIB** — `test_perf_parity.py` (104 cek) kini dijalankan: (a) `.github/workflows/release-windows.yml` step "Parity zero-logic perf"; (b) `run_tests.sh`; (c) daftar `py_compile` workflow. Tidak ada cek yang dihapus/di-skip/di-nonaktif.
3. **Bukti benchmark ter-commit & terverifikasi** — seluruh pasangan JSON before/after kini masuk repo (`benchmarks/results/`) dgn metadata mesin (CPU/RAM total/Python/pandas/NumPy/PySide6), ukuran dataset, repetisi, timestamp, metode; ringkasan `benchmark_summary_v32315.json` MEMISAHKAN mikro-fungsi vs aplikasi-keseluruhan; **`tools/verify_benchmarks_v32315.py` (84 cek) jadi gerbang CI** memvalidasi: kelengkapan pasangan, metadata jujur, **digest output before==after** (engine 4 skala × 4 fungsi + fingerprint 26 kunci + pipeline dingin), 10 tab terukur & ready kedua sisi, dan angka ringkasan == file mentah.
4. **Perilaku 10 tab diukur** — `benchmark_views_qt.py` baru bagian 9b: aktivasi EKSKLISIT seluruh 10 tab (urutan `_TABS`): busy-clear + rows per tab **kedua sisi sebelum & sesudah** — semua tab ready, none mati.
5. **RAM diukur jujur** — probe terisolasi `peak_probe.py` (−29..−88% per fungsi); steady-state app **−3%**; peak *transient* whole-app **+15%** (2 run/sisi, konsisten) dilaporkan terbuka dgn mekanisme penjelasan — bukan disembunyikan atau dicatut (lihat §1 catatan RAM).
6. **Koreksi angka laporan ke bukti ter-commit** — klaim awal (5.01×/4.71×/3.88×, RAM −73/−95/−72%) berasal dari pengukuran sekuensial sesi-1 yang tak tersimpan sebagai file; angka resmi kini pasangan fresh ter-commit (4.67×/4.38×/3.58× dgn RAM terisolasi −29/−70/−40% dan radar flow −88%) — arah sama, magnitudo konservatif, semua bisa direproduksi dari JSON di repo. Pengukuran sekuensial vs terisolasi terbukti memberi delta berbeda (arena-reuse) — itu alasan probe terisolasi ditambahkan.

**Perintah ke-2 pesawat CI**: step workflow "Verifikasi hasil benchmark ter-commit" menjalankan `tools/verify_benchmarks_v32315.py` — kegagalan apapun di bukti (file hilang, metadata kosong, digest beda, 10-tab tidak ready, summary tak konsisten dgn mentah) = pipeline CI merah.
