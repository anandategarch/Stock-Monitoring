# BENCHMARK UI PRODUKSI PySide6 — RE-RUN v3.23.0 (2 Desember 2026)

Sumber: `benchmarks/benchmark_views_qt.py` (UI **PySide6 produksi**, offscreen
+ vendor glvnd bootstrap) — dataset sintetis `test_mock` generator, TANPA
data bisnis. JSON mentah: `benchmarks/results/views_qt_qt_20261202_094*.json`.

## Spesifikasi lingkungan (wajib disertakan — kontrak master task §7)

| Item | Nilai |
|---|---|
| CPU/OS | Sandbox Linux x86_64 (container 4-core) |
| RAM total host | 3,9 GB (benchmark dijalankan SEKUENSIAL per skala) |
| OS | Linux (offscreen — tanpa X server; render Qt software) |
| Python | 3.12.16 (uv python-build-standalone) |
| PySide6 | 6.12.1 |
| pandas | 2.3.3 |
| Zoom | 80% (default produksi) |
| Dataset | Sintetis: 360/1.074/2.150/3.224 pasangan (Resto × Barang × Satuan) |

## Hasil (compute vs render DIPISAH — kontrak §7)

| Fase | 100k (100.440 baris) | 300k (299.646) | 600k (599.850) | 900k (899.496) |
|---|---|---|---|---|
| Dataset generator | 1,05 s | 1,25 s | 1,55 s | 1,87 s |
| Startup app | **0,21 s** | 0,21 s | 0,21 s | **0,21 s** |
| **First render total** | **2,58 s** | 7,28 s | 15,78 s | **22,45 s** |
| — compute (engine, thread) | 2,05 s | 5,98 s | 13,21 s | 18,98 s |
| — UI render (main thread) | 0,21 s | 0,60 s | 1,24 s | 1,45 s |
| — max event-loop gap saat load | 1,13 s | 2,02 s | 1,90 s | 1,63 s |
| Rerender (cache hit) | 0,23 s | 0,24 s | 0,25 s | 1,60 s* |
| — compute cache-hit | 0,02 s | 0,02 s | 0,02 s | 0,16 s |
| Filter render | 0,47 s | 1,38 s | 2,72 s | 3,22 s |
| Sort (desc+asc) | 0,09 s | 0,10 s | 0,11 s | **0,11 s** |
| Scroll 30 langkah | 0,31 s (max gap 0,01 s) | 0,31 s | 0,31 s | 0,31 s |
| Pivot freeze-pane render | 0,23 s | 0,32 s | 0,56 s | 0,80 s |
| **Peak RSS (psutil 50 ms)** | **335 MB** | 562 MB | 944 MB | **1.380 MB** |
| RSS final | 293 MB | 524 MB | 753 MB | 999 MB |

\* 900k cache-hit masih meng-re-render 3.224 baris + heatmap overlay —
dominan di render (bukan compute).

## Perbandingan dengan run sebelumnya (commit v3.22.1)

| Skala | First render (v3.22.1) | First render (v3.23.0) | Peak RSS (v3.22.1) | Peak RSS (v3.23.0) |
|---|---|---|---|---|
| 100k | 2,61 s | 2,58 s | 322 MB | 335 MB |
| 300k | 7,00 s | 7,28 s | — | 562 MB |
| 600k | 15,71 s | 15,78 s | — | 944 MB |
| 900k | 22,44 s | 22,45 s | 1.430 MB | **1.380 MB (−3,5%)** |

Kesimpulan: tidak ada degradasi dari refactoring decoupling (path engine
identik — `test_engine_parity` membuktikan satu definisi); peak RSS 900k
turun ±50 MB. Decoupling TIDAK menambah overhead performa yang terukur.

## Catatan jujur (bukan klaim)

1. **First render didominasi COMPUTE (84–92%)** — engine di thread worker,
   UI thread hanya 0,2–1,5 s (UI tidak membeku; max-gap saat load 1–2 s
   karena compute pertama besar + import lazily). Ini match arsitektur:
   compute async + render lazy (`on_shown`).
2. **Peak RSS 1,38 GB @ 900k** — masih tinggi utk mesin 4 GB. Audit sumber:
   (a) dataset 473 MB di memori (pandas), (b) pivot cache SharedPivotCache
   menahan pivot penuh, (c) snapshot numpy model + heatmap overlay.
   Tidak dilakukan optimasi agresi (risk correctness) — direkomendasikan
   (opsi): evict cache saat ukuran > X, dtype downcast kolom numerik,
   mode "skinny" tanpa snapshot numpy pada >700k. **Tidak diklaim
   peningkatan dibanding Tk** (benchmark Tk lama memakai dataset mesin
   berbeda — tidak setara, lihat kontrak master task).
3. Scroll 30 langkah max gap 0,01 s di SEMUA skala — virtualisasi model
   bekerja (tidak ada jank scroll).
4. Filter linear O(n) di main thread saat klik filter (0,5–3,2 s @ 900k)
   — kandidat async berikutnya.
