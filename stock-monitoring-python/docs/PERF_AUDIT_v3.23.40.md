# LAPORAN AUDIT PERFORMA v3.23.40 — AUDIT LANJUTAN (9 FIX P0-P3)

> Sesi lanjutan master prompt "DEEP PERFORMANCE AUDIT & OPTIMIZATION".
> Basis: v3.23.39 (HEAD). Metode: audit 2 subagent paralel (views+models,
> pipeline+engine — 32 file dibaca penuh, 21 temuan), fix terurut prioritas,
> verifikasi paritas beku + benchmark before/after **HARI YANG SAMA**
> (bukan lintas-sesi), dataset sintetis murni (tanpa Excel/data asli).

## 1. Temuan → Fix (urut prioritas)

| # | Pri | Lokasi | Masalah | Fix | Bukti |
|---|-----|--------|---------|-----|-------|
| 1 | P0 | `nominal_view._render_minus` | Closure `_row_colors` membangun ulang set konsisten/fluktuatif **per baris** saat paint → O(n×m) hash-set; freeze 3-10 s @ ribuan baris minus | Hoist kedua set ke luar closure (dibangun sekali per render) | Keanggotaan set identik → warna identik; funnel+ui_qt PASS |
| 2 | P1 | `nominal_common` + `_compute_resto` | `hitung_nominal_pairs` dipanggil **2×** per compute (via `pasangan_tanpa_harga_global` + `agregasi_nominal_per_resto`, input identik saat tanpa filter kategori) + `lookup_harga_pair` (regex + ≤4× `lookup_rasio`) per baris meski barang sama lintas resto | Param `pairs` opsional utk share hasil (None = perilaku lama) + memo lookup per (barang, satuan) unik | Golden 20k adversarial: noharga/g/pairs **IDENTIK**; attrs `deviasi_only_dropped` terjaga |
| 3 | P1 | `nominal_view._refresh` | Klik ⧩ sub-tab Per Resto menjalankan ULANG seluruh engine (agregasi 300-900k baris + noharga + merge lalu + compute minus ≈ 1,5-4 s) padahal hanya `col_sel1` berubah | FAST-PATH: sig input engine (id data/peta + H + kategori + mode + lalu) identik → hanya `_prepare_rows` di worker | Probe 250k: **0,039 s vs 0,897 s = 23×**, render IDENTIK; ganti H → full path otomatis |
| 4 | P1 | pivot/nominal/radar/rincian/in_selisih `_on_data_ready_now` | Race double-compute: closure kembar antrean defer lintas run (run-2 selesai saat antrean run-1 belum kosong) memuat dataset TERBARU dua kali → compute 2× + reset ⧩ user | Guard identitas dataset (pola deviasi v3.23.38): dataset yang sudah dimuat (objek identik) tak dimuat ulang | Run baru selalu buat DataFrame baru → identitas andal; suite UI/funnel PASS |
| 5 | P1 | `anomali_radar_view._kategori_match` | `pd.Series([val])` + pipeline `kategori_match_mask` **per baris** di `_apply_filters` + popup ⧩ (≈30-80 µs × n anomali, main thread) | `_kategori_filter_rows`: SATU `kategori_match_mask` utk seluruh kolom nilai (elementwise terbukti) | Golden 10 seleksi adversarial (blank/passthrough/gabungan/exact/None): MATCH semua |
| 6 | P2 | `com_analisa.com_gap_map` | `.loc[pair]` × 4 frame + loop hari `days.index(t−1)` O(days²) **per pasangan** — 2,79 s @900k per ganti (data, h, ambang); dipanggil compute tab Deviasi | Matriks numpy sekali + valid-mask per kolom dari SO asli; median jendela tetap per pasangan; urutan output identik | Parity §9 frozen-ref 10/10; bench 377k: cache-hit **0,230→0,016 s (14×)**; output old==new IDENTIK |
| 7 | P2 | `models.sort` | Kunci sort jalur parser = `.map` Python per baris tiap klik (parse_num_id / parser kronologi / _chk_key) | `map_unique` unique-first (parser hanya utk nilai unik) + `astype(bool)` utk kolom ✓ (dtype infer `.map` terjaga) | test_sort_find 41/0; parity §6 (map_unique) sudah beku |
| 8 | P2 | `widgets.set_dataframe` (wrap-cache) & `resizeEvent` (throttle) | — | **DICOBA & DIGUGURKAN** dgn bukti: retensi wrap-cache → re-render filter TIDAK membaik (+13% render-only) tapi RAM peak +89 MB & final +115 MB (tekanan memori perlambat paint/scroll); throttle drag-resize → melanggar kontrak settle-fit <30 ms (test zoom W2 FAIL) | Bisect empiris; keputusan: RAM terkendali & kontrak test menang (terdokumentasi di kode) |
| 9 | P2 | `followup_view` minus-scan | PER SEL: 2× `list.index` (di loop terdalam!) + 2× `iat` + parse — ±33k parse + 66k list.index per refresh @ 500 baris FU, main thread | Per KOLOM vektor via `map_unique` + `_neg` (highlight iff parse SUKSES dan < 0 — mirror try/except lama) | test_followup_so 36/0; ui_qt 80/0 |

## 2. Benchmark before/after (900k baris sintetis, HARI SAMA)

`benchmarks/benchmark_views_qt.py --target-rows 900000 --restos 8 --barang 403`
(before = HEAD v3.23.39 stash; after = v3.23.40 final)

| Metrik | before | after | delta |
|---|---:|---:|---:|
| startup_s | 0,445 | 0,456 | +2,5% (noise) |
| first_render_s (auto-switch pivot) | 1,467 | 1,575 | +7,4% (dalam rentang lintas-run 1,47-1,58) |
| **open_dev_tab_s** | **4,412** | **3,594** | **−18,5%** (FIX-6) |
| **open_dev_compute_s** | **3,590** | **2,788** | **−22,3%** (FIX-6) |
| rerender_cache_s | 0,337 | 0,343 | +1,8% |
| filter_render_s | 0,798 | 0,819 | +2,6% |
| filter_render_only_s | 0,259 | 0,263 | +1,5% |
| sort_two_pass_s | 0,147 | 0,150 | +2,0% |
| scroll_30_steps_s | 0,855 | 0,814 | −4,8% |
| **scroll_max_step_gap_s** | 0,040 | 0,033 | **−17,5%** |
| pivot_render_s | 0,344 | 0,340 | −1,2% |
| Aktifasi nominal | 4,164 | 4,001 | −3,9% |
| Aktifasi pivot | 0,903 | 0,855 | −5,3% |
| Pindah-tab murni (semua 10 tab) | 0,021-0,029 | 0,021-0,027 | flat ✓ |
| RAM peak (MB) | 828,4 | 868,3 | +4,8% (bounded cache `_last_payload` nominal; tanpa leak — dicabut di load_data) |

**Interaksi pengguna (probe terpisah, 250k sintetis):** klik ⧩ Per Resto
**0,897 s → 0,039 s (23×)**, hasil render IDENTIK (FIX-3).
**com_gap_map cache-hit path:** 0,230 s → 0,016 s (**14×**), output identik (FIX-6).

## 3. Verifikasi zero-regression

- `test_perf_parity.py` (frozen reference v3.23.15 + sektor baru): **110/0**
- `test_engine_parity.py`: **23/0** · `test_calc_audit.py`: **71/0**
- `test_ui_redesign.py` @resolusi CI 1920×1080: **1820/0**
- `test_ui_qt.py` 80/0 · `test_funnel_click_all_tabs.py` 80/0 (+2 skip)
- `test_zoom_fit.py` 38/0 · `test_header_ux_perf.py` 34/0 · `test_ui_layout.py` 24/0
- `test_filter_qt.py` 39/0 · `test_filter_actions_v32312.py` 27/0 ·
  `test_filter_check_hl_v32326.py` (lulus) · `test_filter_column_deep.py` (lulus) ·
  `test_filter_order_v32330.py` 26/0 · `test_find_v32331.py` 42/0 ·
  `test_sort_find_v32325.py` 41/0 · `test_setup_nominal_v32313.py` 25/0 ·
  `test_dbs_kategori_file_v32328.py` 25/0 · `test_saldo_source_v32332.py` 73/0 ·
  `test_followup_so_v32327.py` 36/0 · `test_deep_audit_v32329.py` (lulus) ·
  `test_mock.py` (lulus)
- Golden ad-hoc: FIX-2 (share pairs) IDENTIK · FIX-5 (kategori rows) 10/10 MATCH ·
  FIX-6 (com old==new) IDENTIK
- `probe_fastpath_v32340.py` (baru): 8/0
- Ruff: 58 isu (= baseline HEAD, nol isu baru) · py_compile bersih

## 4. File yang diubah

| File | Perubahan |
|---|---|
| `src/business/nominal_common.py` | memo lookup `hitung_nominal_pairs` + param `pairs` opsional (2 fungsi) |
| `src/business/nominal_resto_engine.py` | share `_shared_pairs` + import |
| `src/business/com_analisa.py` | vektorisasi `com_gap_map` |
| `src/ui_qt/views/nominal_view.py` | FIX-1 hoist + FIX-3 fast-path + FIX-4 guard + invalidasi cache load_data |
| `src/ui_qt/views/pivot_view.py` | FIX-4 guard |
| `src/ui_qt/views/anomali_radar_view.py` | FIX-4 guard + FIX-5 `_kategori_filter_rows` |
| `src/ui_qt/views/rincian_po_view.py` | FIX-4 guard |
| `src/ui_qt/views/in_selisih_view.py` | FIX-4 guard |
| `src/ui_qt/views/followup_view.py` | FIX-9 minus-scan vektor |
| `src/ui_qt/models.py` | FIX-7 kunci sort unique-first |
| `src/ui_qt/widgets.py` | FIX-8 keputusan terdokumentasi (dicoba & digugurkan) |
| `src/version.py` · `CHANGELOG.md` · README ×2 | versi + riwayat |
| `probe_fastpath_v32340.py` (baru) | probe golden fast-path |
| `benchmarks/results/views_qt_after_v32340.json` (baru) | bukti benchmark after |

## 5. Temuan audit TIDAK yang diimplementasikan (kandidat sesi berikutnya)

Risiko/biaya tinggi terhadap kontrak zero-logic, didokumentasikan utk sesi
berikutnya (urut dampak): dedup audit 2× run (`fn_audit` varian penuh vs
bulan-ini — orkestrasi `run_pipeline`), vektorisasi `_prepare_rows` deviasi
(loop 17 kolom per pasangan), vektorisasi `in_selisih_engine` normalisasi
per-baris, `pivot_engine._compute_payload` loop items×metrik×kolom,
`com_gap_map` build-matrix (−0,28 s masih di `_build_matrices`),
normalisasi pra-melt fn_4217, copy ganda `query_in`, cache groupby
rincian_po, debounce resize dengan kontrak settle-fit yang direvisi.
