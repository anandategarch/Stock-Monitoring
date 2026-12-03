# UAT REAL DATA REPORT — Stock Monitoring v3.23.4

Tanggal: 3 Desember 2026 · Branch: `quality/v3.23.4-performance-uat`
Harness: `tools/uat_realdata.py` (UAT end-to-end: pipeline → 10 tab →
export roundtrip → persistensi → signature JSON + mode `--compare`).

## STATUS UTAMA: REAL-DATA UAT = **BLOCKED**

File Excel **produksi** tidak tersedia di environment pengerjaan
(sandbox agent). Pencarian menyeluruh filesystem menemukan HANYA
artefak generator dataset test (`/tmp/t*/`, `/tmp/stock_test_*/` —
dibuat oleh suite test, struktur `9.NEW QUERY` sintetis). Tidak ada
folder data operasional (ekspor Accurate `C:\KERJA\...`), tidak ada
unggahan file bisnis.

Sesuai ketentuan master task §6: *"Jika file produksi tidak tersedia
pada environment agent, tandai UAT sebagai BLOCKED. Jangan membuat
data palsu dan menyebutnya sebagai pengujian produksi."* — tidak ada
klaim PASS produksi dalam laporan ini.

## Yang TETAP terverifikasi (bukan klaim produksi)

### 1. UAT mekanisme penuh — dataset mock 14-sumber (9 PASS · 0 FAIL)

Dataset mock = generator resmi test suite (struktur folder + sheet
IDENTIK produksi: Rekap Mentah berjalan/lalu · 22.05 · 42.15 · 32.24
berjalan/lalu · 42.05 berjalan/lalu · 42.17 Saldo Awal · 42.17 Saldo
Sistem · 41.09 Harga · 32.43 Rincian PO · PI · Konversi · DBS Kategori
· 9901) — pipeline PENUH dari file Excel (bukan DataFrame injeksi):

| Pengujian | Hasil | Bukti |
|---|---|---|
| Pipeline end-to-end | PASS | 923 baris append1 · rincian PO 3 · in-detail 14 · 0,39 s |
| 10 tab render (offscreen) | PASS | 6/8 tab ber-tabel terisi (radar 0 anomali — dataset mock 3 barang; proses+config non-tabel) |
| Filter header ⧩ + reset | PASS | 1→1 baris resto; reset kembali penuh |
| Export Excel + roundtrip openpyxl | PASS | 5 sheet: PIVOT · Append1 · Rincian PO · Rincian IN · Laporan Deviasi (Audit) — 60 KB, terbuka ulang |
| Follow Up ✓ persist | PASS | 1 entri tertulis `followup.json` |
| Restart aplikasi | PASS | followup bertahan (1 == 1) lintas restart MainWindow |
| Isolasi work-dir | PASS | semua output di `/tmp/uat_work_*`; sumber tak tersentuh |

### 2. Comparison baseline v3.23.3 vs v3.23.4 — **32 identik · 0 BEDA**

Menjalankan harness yang sama pada kode baseline (`f9ee5fa`, git
worktree) dan hasil optimasi v3.23.4 (filter + memori), dataset mock
identik, lalu `--compare`:

| Kelompok | Kunci dibandingkan | Hasil |
|---|---|---|
| Pipeline | append1/rincian/in-detail/audit: rows + **hash nilai-per-nilai** + nama & urutan kolom | SEMUA IDENTIK |
| 10 tab | rows + hash DataFrame model per tab | SEMUA IDENTIK |
| Export | urutan sheet · baris per sheet · hash 4 baris pertama (PIVOT + Append1) | SEMUA IDENTIK |
| Persistensi | followup roundtrip | IDENTIK |

Bukti bahwa optimasi v3.23.4 (filter 3–8×; memori −178…−246 MB) TIDAK
mengubah satu nilai bisnis pun pada alur end-to-end.

## Cara menjalankan UAT PRODUKSI (tersedia untuk user)

Harness siap dipakai dengan data aktual — tanpa mengubah file sumber
(pipeline hanya MEMBACA; semua output di work-dir terisolasi):

```bat
:: Windows — dari folder stock-monitoring-python
python tools\uat_realdata.py --mode real --config config.json --work-dir C:\UAT_WORK

:: Bandingkan hasil vs baseline (opsional — jalankan dulu di checkout baseline)
python tools\uat_realdata.py --compare baseline.json baru.json
```

Keluaran: `uat_signature.json` (baris/hash per tahap — tanpa data
sensitif; aman dibagikan) + ringkasan PASS/FAIL. Tidak ada data bisnis
(resto/pemasok/nominal) yang tertulis ke signature — hanya hash
numerik + jumlah baris.

## Ketentuan keamanan data — dipatuhi

- Tidak ada file Excel produksi dikirim ke repository (repo hanya
  berisi harness + generator sintetis).
- Tidak ada nama resto/pemasok/nominal di laporan ini.
- Work-dir terisolasi (`--work-dir`); file sumber read-only.
- Signature JSON hanya berisi hash/jumlah — dapat diaudit sebelum
  dibagikan.

## Temuan selama UAT mekanisme

1. **BUG BASELINE (bukan regresi v3.23.4)**: `AnomaliRadarView.
   _on_shared_changed` memanggil `shared_kategori.value()` — `value`
   adalah `@property` (bukan method) → `TypeError` setiap kategori
   berubah dari tab deviasi; exception ditelan listener suppress →
   filter kategori radar TIDAK ikut berubah (fitur link 2-arah
   v3.18.6 mati satu arah). Ada di baseline `f9ee5fa` (era v3.21+).
   Diperbaiki sebagai perubahan TERPISAH + regression test (aturan
   master task §8 — tidak dicampur optimasi).
2. Perilaku baseline terdokumentasi: nilai numeric-like (mis. '007')
   di kolom ber-format angka tampil '7' (`_fmt_num` parse float —
   identik Tk↔Qt; kode resto produksi non-numeric tidak terdampak).

## Verdict per kriteria UAT (master task §6)

| Tahap | Status | Catatan |
|---|---|---|
| A. Persiapan data produksi | **BLOCKED** | file produksi tak tersedia di environment agent |
| B. Baseline comparison | **PASS (mock)** | 32/32 identik; siap diulang user dgn data produksi |
| C. Uji 10 tab data aktual | **BLOCKED** (produksi) / PASS (mock) | mekanisme terverifikasi |
| D. Uji export | **BLOCKED** (produksi) / PASS (mock) | roundtrip openpyxl OK |
| E. Uji persistensi | **BLOCKED** (produksi) / PASS (mock) | followup lintas restart OK |
| F. Laporan UAT | PASS | dokumen ini |
