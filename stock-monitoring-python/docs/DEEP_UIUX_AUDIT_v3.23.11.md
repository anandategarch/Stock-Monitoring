# Deep Audit UI/UX Keseluruhan — v3.23.11

> Laporan wajib audit menyeluruh (pola laporan v3.23.9/v3.23.10).
> Branch: `quality/v3.23.11-deep-uiux-audit` · Basis: main `100b451` (v3.23.10).
> User: *"Deep audit lagi ui ux keseluruhan dan push to git hub, kalau ada PR langsung merger"*.

## 1. Metode audit

1. **Screenshot 10 tab** @1366×768 + 1920×1080 (`screenshot_ui_qt.py`, dataset mock, zoom 80%) — 22 gambar.
2. **Audit visual VLM** 2 batch (5+5 tab) + klarifikasi zoom-crop 6 region — daftar temuan kandidat.
3. **Verifikasi kode** tiap klaim VLM — 3 klaim SALAH BACA ('Selisin'→benar 'Selisih IN', 'RICIAN PO'→benar 'BARIS RINCIAN PO', 'DEVASI'→benar 'DEVIASI'; 'Slap.'→benar 'Siap.'): tidak ada typo di kode, klaim ditolak.
4. **Reproduksi programatik** `tools/probe_audit_v32311.py` SEBELUM perubahan — prinsip *bukti dulu, baru ubah*.
5. Fix minimal & terarah → probe after → regresi permanen `test_uiux_audit_v32311.py` → seluruh suite → bukti visual after (VLM verifikasi).

## 2. Kondisi sebelum perbaikan (probe before: 1 PASS · 4 FAIL)

| # | Gejala (user/VLM lihat) | Reproduksi probe | Akar masalah |
|---|---|---|---|
| P1 | Kolom sampah `__iid` tampil di ujung tabel Radar | `visible_column_names()` berisi `__iid` saat 0 anomali | `_apply_filters` jalur 0-baris panggil `model_().set_dataframe(df+__iid)` — BYPASS `DataTable.set_dataframe` (pemilik penyembunyi `__*`); guard `not df.empty` juga melewatkan df kosong |
| P2 | Header 'Tanggal Kejadian' Radar terpotong 'nggal Kejadian' | seksi=100px < butuh≈108px | `_auto_columns` early-return `df.empty` → tabel kosong tak pernah difit → seksi default 100px |
| P3 | Kolom CEK Deviasi GR kosong raksasa (~500px); Skor Resto 1 nilai '8' tersebar 1700px | CEK=583px vs kolom terlebar lain 137px @1920 | `setStretchLastSection(True)` menumpuk SELURUH surplus viewport pada kolom terakhir |
| P4 | Nilai Info Config = string JSON mentah terpotong dua sisi, tak bisa lihat penuh | df Info tanpa `__iid`/tooltip; nilai `[:200]` | `json.dumps(v)[:200]` display-satu-satunya — tanpa jalur baca nilai penuh |

## 3. Perbaikan (file & fungsi)

| File | Perubahan |
|---|---|
| `src/ui_qt/widgets.py` | (a) `set_dataframe`: guard `not df.empty` DIHAPUS dari loop penyembunyi `__*` + wrap-mode — df 0-baris berkolom tetap menyembunyikan internal; (b) `_auto_columns`: escape dipersempit `len(df.columns)==0` — tabel kosong difit berdasar lebar header; (c) `_auto_columns`: DISTRIBUSI SURPLUS proporsional (Σ tetap == viewport) |
| `src/ui_qt/views/anomali_radar_view.py` | 2 jalur kosong (no-data & filter-0) → jalur tabel penuh dgn argumen = render normal |
| `src/ui_qt/views/in_selisih_view.py` | jalur 0-item tabel utama + Skor → jalur tabel penuh |
| `src/ui_qt/views/nominal_view.py` | jalur 0-item t1/t2/t3 + `_clear_tables` → jalur tabel penuh |
| `src/ui_qt/views/rincian_po_view.py` | jalur 0-item → jalur tabel penuh |
| `src/ui_qt/views/pivot_view.py` | jalur 0-item kedua pane (freeze) → jalur tabel penuh |
| `src/ui_qt/views/config_view.py` | Info Config: kolom `__iid` kunci tooltip + `install_iid_tooltip` → hover = JSON lengkap pretty-print (≤1200 char); display tetap ≤200 |

## 4. Bukti after

- Probe `tools/probe_audit_v32311.py`: **5 PASS · 0 FAIL** (dulu 1/4).
- Regresi permanen `test_uiux_audit_v32311.py` (BARU): **21 PASS · 0 FAIL · 0 SKIP** — §B invariant 15 DataTable tanpa `__*`; §C 8 jalur 0-item header difit; §D surplus + Σ==viewport + tanpa scrollbar; §E tooltip + display ≤200; §F no-elide tetap.
- Visual after (VLM baca screenshot baru): radar `__iid` hilang + 'Tanggal Kejadian' utuh ✔; CEK proporsional ✔; PCS seimbang ✔; Info bersih ✔; Skor seimbang ✔.
- Angka kunci: CEK 583→99px (max lain 156px) · 'Tanggal Kejadian' 100→352px · Σ kolom Deviasi GR 1874 == viewport 1874.

## 5. Hasil quality gate (semua suite)

| Suite | Hasil |
|---|---|
| test_uiux_audit_v32311 (BARU) | 21/0/0 |
| test_ui_qt | 58/0 |
| test_ui_layout | 22/0 |
| test_zoom_fit | 32/0 |
| test_header_ux_perf | 34/0 |
| test_filter_qt | 39/0/2 |
| test_funnel_click_all_tabs | 87/0/0 |
| test_filter_column_deep | 54/0/1 |
| test_engine_parity | 23/0 |
| test_calc_audit | 71/0 |
| test_mock | LULUS |
| test_ui_redesign (Tk 1775 cek) | 1775/0 |
| py_compile | OK |
| ruff | 118 (= baseline main 118; 0 isu baru) |

## 6. Temuan audit yang TIDAK diubah (jujur — bukan bug / risiko > nilai)

1. **Campuran istilah EN/ID** ('Reset Filter', 'Auto-Fit', 'Export Excel', 'Apply H') — kontrak label lintas versi; parity suite Tk 1775 cek meng-assert label; rombak label = proyek tersendiri.
2. **Footer 'Siap.'** — klaim VLM 'terpotong Slap.' salah baca; teks benar.
3. **'_comment_9901'** di Info Config — kunci DATA milik config.json user, bukan kebocoran kode.
4. **Kolom kosong di Nominal t1** (COM Deviasi dll) — kondisi dataset mock tanpa data COM, bukan defect UI.
5. **Format '(1.833,33)%'** — format persen ID konsisten lintas tab; angka benar dari data.
6. **Log proses kosong** sebelum pipeline jalan — by design.
7. **Zoom 80% + tombol Reset di header** — fitur v3.23.7 yang disengaja.

## 7. Klasifikasi temuan

- **P1 (diperbaiki):** `__iid` bocor (Radar + guard umum) — kolom internal tampil ke user.
- **P2 (diperbaiki):** header tabel kosong terpotong — keterbacaan.
- **P3 (diperbaiki):** kolom terakhir menyerap surplus — estetika/keseimbangan layout.
- **P4 (diperbaiki):** Info Config tak terbaca — aksesibilitas nilai.
- **P3-ditunda:** konsistensi bahasa label (lihat §6.1).
