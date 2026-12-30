#!/usr/bin/env bash
# run_tests.sh — v3.23.36 — HARNESS UJI OTOMATIS (auto-Xvfb).
#
# Manfaat plugin pytest-xvbf TANPA konversi pytest: suite kita adalah
# skrip mandiri (test_ui_redesign.py, 1400+ cek) — harness ini hanya
# menjamin display virtual HIDUP sebelum suite berjalan, lalu
# meneruskan exit code suite (CI-friendly).
#
# v3.9.64 — FIX (audit 15-c F-06): xdpyinfo TIDAK lagi hard-require —
# display hidup dicek via xdpyinfo BILA ADA, fallback probe Tk singkat.
#
# Pemakaian (dari folder stock-monitoring-python):
#   bash run_tests.sh                  # pakai .venv/bin/python bila ada
#   PYTHON=python3 bash run_tests.sh   # pakai interpreter lain
#   DISPLAY_NUM=62 bash run_tests.sh   # display Xvfb lain
#
# Xvfb sengaja DIBIARKAN HIDUP setelah selesai (nyaman utk iterasi dev);
# matikan manual: pkill -f "Xvfb :61"
set -u -o pipefail

cd "$(dirname "$0")"

DISPLAY_NUM="${DISPLAY_NUM:-61}"
export DISPLAY_NUM

# --- pilih interpreter ------------------------------------------------------
if [ -z "${PYTHON:-}" ]; then
  if [ -x ".venv/bin/python" ]; then
    PY=".venv/bin/python"
  else
    PY="python3"
  fi
else
  PY="$PYTHON"
fi

# --- v3.9.64 — FIX (audit 15-c F-06): cek display TANPA hard-require -----
# xdpyinfo. Dulu script exit 2 walau Xvfb :N SUDAH HIDUP hanya karena
# xdpyinfo tidak terpasang (x11-utils opsional). Kini: pakai xdpyinfo bila
# ada; kalau tidak, probe socket X + sambungan Tk singkat via interpreter
# terpilih (Python selalu ada di jalur harness ini).
_xvfb_alive() {
  [ -S "/tmp/.X11-unix/X${DISPLAY_NUM}" ] || return 1
  if command -v xdpyinfo >/dev/null 2>&1; then
    xdpyinfo -display ":$DISPLAY_NUM" >/dev/null 2>&1
  else
    DISPLAY=":$DISPLAY_NUM" timeout 6 "$PY" \
      -c "import tkinter; tkinter.Tk().destroy()" >/dev/null 2>&1
  fi
}

# --- pastikan Xvfb :N hidup --------------------------------------------------
if ! _xvfb_alive; then
  echo "[test] memulai Xvfb :$DISPLAY_NUM ..."
  (setsid Xvfb ":$DISPLAY_NUM" -screen 0 1920x1080x24 \
     >"/tmp/xvfb_${DISPLAY_NUM}.log" 2>&1 &)
  for _ in $(seq 1 60); do
    _xvfb_alive && break
    sleep 0.1
  done
fi

if ! _xvfb_alive; then
  echo "[test] Xvfb :$DISPLAY_NUM GAGAL hidup — cek /tmp/xvfb_${DISPLAY_NUM}.log" >&2
  echo "[test] (pastikan Xvfb terpasang: apt install xvfb / x11-utils opsional" >&2
  echo "[test]  sejak v3.9.64 — display hidup dicek tanpa xdpyinfo)" >&2
  exit 2
fi

echo "[test] DISPLAY=:$DISPLAY_NUM · interpreter: $PY"

# v3.9.69 — 6.2 (audit eksternal ke-2): test_mock.py IKUT dijalankan oleh
# harness lokal (dulu hanya test_ui_redesign — baterai mock pipeline tak
# pernah tesar lewat jalur ini; job CI 'tests' sudah menjalankan keduanya
# sejak v3.9.68 — kini jalur lokal pun setara). Exit code = gagal bila
# SALAH SATU saja gagal (CI-friendly, tanpa exec supaya keduanya tetap
# dijalankan dan kegagalan pertama tak menyembunyikan yang kedua).
_rc=0
echo "[test] menjalankan: $PY test_ui_redesign.py $*"
DISPLAY=":$DISPLAY_NUM" "$PY" test_ui_redesign.py "$@" || _rc=$?
echo "[test] menjalankan: $PY test_mock.py"
DISPLAY=":$DISPLAY_NUM" "$PY" test_mock.py || _rc=$?
# v3.23.5 — regression deep-audit calc (murni pandas — tanpa display)
echo "[test] menjalankan: $PY test_calc_audit.py"
"$PY" test_calc_audit.py || _rc=$?
# v3.23.15 — PARITY ZERO-LOGIC PERF (GATE WAJIB: frozen reference
# pra-optimasi 728008f vs implementasi live — 104 cek §1–§10; murni
# pandas, tanpa display). CI release-windows.yml menjalankan suite yang
# sama (gerbang wajib — lihat job tests step "Parity zero-logic perf").
echo "[test] menjalankan: $PY test_perf_parity.py"
"$PY" test_perf_parity.py || _rc=$?
# v3.22.0 — suite UI PySide6 (OFFSCREEN — UI PRODUKSI; tanpa Xvfb)
echo "[test] menjalankan: $PY test_ui_qt.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_ui_qt.py || _rc=$?
# v3.23.6 — regression layout/responsiveness 10 tab (offscreen)
echo "[test] menjalankan: $PY test_ui_layout.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_ui_layout.py || _rc=$?

# v3.23.7 — suite zoom+fit+loading (default 70% + toolbar + fit-to-width
# 12 kombinasi + loading UX)
echo "[test] menjalankan: $PY test_zoom_fit.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_zoom_fit.py || _rc=$?

# v3.23.8 — suite header UX + performa (funnel ala Excel klik release +
# mode CEK Lengkap + separator grup + zebra per-grup + cache interaksi)
echo "[test] menjalankan: $PY test_header_ux_perf.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_header_ux_perf.py || _rc=$?

# v3.23.9 — suite deep filter ⧩ + visibilitas kolom (provider nilai
# popup AutoFilter Excel + kontrak Esc/Selesai/klik-luar + satu sumber
# kebenaran visibilitas + race worker)
echo "[test] menjalankan: $PY test_filter_column_deep.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_filter_column_deep.py || _rc=$?

# v3.23.10 — suite klik nyata funnel SEMUA tab (popup GC + provider
# nilai per view + E2E seleksi tanpa reset + default kolom deviasi +
# separator berwarna + baris aktif + copy per-sel + header IN amber)
echo "[test] menjalankan: $PY test_funnel_click_all_tabs.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_funnel_click_all_tabs.py || _rc=$?

# v3.23.11 — suite deep audit UI/UX keseluruhan (kolom internal __iid
# tak bocor + header tabel kosong difit + distribusi surplus lebar +
# tooltip Info Config JSON penuh)
echo "[test] menjalankan: $PY test_uiux_audit_v32311.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_uiux_audit_v32311.py || _rc=$?

# v3.23.26 — suite filter ✓ follow-up + ★ highlight resto (popup ⧩
# kolom cek dua label ☑ Sudah/☐ Belum Dicentang + WYSIWYG parity
# engine + sort ⇅ kolom ✓ + filter ★ resto tab Deviasi GR/PCS +
# ✕ Reset membersihkan ✓ + ★ sekaligus)
echo "[test] menjalankan: $PY test_filter_check_hl_v32326.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_filter_check_hl_v32326.py || _rc=$?
# v3.23.27 — suite auto-resolve follow up ROUTE "SALDO SO BERBEDA"
# (deteksi SELESAI saat saldo SO rekap Deviasi Weekly revisi berbeda
# dari snapshot; jendela H-2..H+2 basis 1.SO; cakupan RADAR; murni
# pandas — tanpa display)
echo "[test] menjalankan: $PY test_followup_so_v32327.py"
"$PY" test_followup_so_v32327.py || _rc=$?
# v3.23.28 — suite master file DBS Kategori (baca SELEKSI file
# 'DBS_KATEGORI' di folder '21. DBS Kategori' — exact/prefix/fallback
# 'all' + self-heal; murni pandas+openpyxl — tanpa display)
echo "[test] menjalankan: $PY test_dbs_kategori_file_v32328.py"
"$PY" test_dbs_kategori_file_v32328.py || _rc=$?
# v3.23.29 — suite deep audit fix 2-c (separator mapping DI DALAM
# reset — rowCount@modelReset baru; kontrak formatter None = default
# model; filter user bertahan lintas re-run pipeline + validasi
# domain parity Tk — kategori/kolom/CEK stale tak dipasang 0-baris
# senyap; ✕ Reset tetap bersih; sanity sort)
echo "[test] menjalankan: $PY test_deep_audit_v32329.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_deep_audit_v32329.py || _rc=$?
# v3.23.30 — suite urutan daftar filter ⧩ alfabetis A–Z (casefold,
# jumlah tak memengaruhi posisi — dulu terbanyak-duluan; provider +
# fallback + semua tab ber-tabel)
echo "[test] menjalankan: $PY test_filter_order_v32330.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_filter_order_v32330.py || _rc=$?
# v3.23.31 — suite AUDIT & PERBAIKAN FIND/CARI (bug kritis separator
# display-row: data akhir tabel tak pernah discan; navigasi
# Enter/Shift+Enter wrap; Ctrl+F global; Esc/✕; stale-match rebuild
# anchor stabil; batas 5000 per-tabel transparan + muat-lanjut;
# debounce 160ms + scan chunked; highlight semua hasil; performa
# tabel besar terukur)
echo "[test] menjalankan: $PY test_find_v32331.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_find_v32331.py || _rc=$?
# v3.23.32 — suite SUMBER SALDO SO (mode Folder XOR File Rekap Mentah:
# config keys defensif · fn_rekap_mentah_file prioritas sheet REKAP
# MENTAH + NAMA RESTO dari kolom + SO RIIL STORE tetap eksklusi ·
# dispatch XOR tanpa fallback senyap + log sumber aktif · baris refresh
# sumber + dedup · UI kartu radio/Browse/validasi/persist · PARITY
# folder vs file; offscreen utk seksi UI)
echo "[test] menjalankan: $PY test_saldo_source_v32332.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_saldo_source_v32332.py || _rc=$?

# v3.23.36 — FIX (audit FIX-F): SINKRON DRIFT vs CI — 5 suite berjalan di
# job CI 'tests' (release-windows.yml) tapi TIDAK dijalankan harness
# lokal ini. Urutan + mode display meniru step CI masing-masing.

# Parity engine Tk↔Qt (src/business — satu definisi + identik
# nilai-per-nilai; butuh Xvfb utk instance Tk DAN offscreen utk view Qt —
# meniru step CI 'Parity engine Tk↔Qt')
echo "[test] menjalankan: $PY test_engine_parity.py (Xvfb + offscreen)"
DISPLAY=":$DISPLAY_NUM" QT_QPA_PLATFORM=offscreen "$PY" test_engine_parity.py || _rc=$?

# v3.23.12 — suite aksi popup filter ('Hanya Ini' dari sorotan item +
# tombol 'Kosongkan' + state None-vs-[] jujur + Space keyboard +
# double-click hanya-ini; Qt — offscreen, parity step CI)
echo "[test] menjalankan: $PY test_filter_actions_v32312.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_filter_actions_v32312.py || _rc=$?

# v3.23.13 — suite Nominal default + SETUP offline (kolom Nominal Deviasi
# GR/PCS tampil default + kontrak statis SETUP.bat ramah offline)
echo "[test] menjalankan: $PY test_setup_nominal_v32313.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_setup_nominal_v32313.py || _rc=$?

# v3.23.25 — suite klik header netral + tombol ⇅ Urutkan + 🔍 Cari semua
# tab ber-tabel (klik header TIDAK mengurutkan + ▼ Turun dulu +
# ✕ Tanpa Urutan pulih urutan asli)
echo "[test] menjalankan: $PY test_sort_find_v32325.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_sort_find_v32325.py || _rc=$?

# test_filter_qt.py — suite dialog filter ⧩ (kelengkapan opsi + hasil
# apply + interaksi popup) — DULU YATIM total: tak pernah dijalankan CI
# mana pun (kini sudah — step baru di release-windows.yml) DAN tak
# pernah di harness ini; mirror test_ui_qt.py: offscreen.
echo "[test] menjalankan: $PY test_filter_qt.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_filter_qt.py || _rc=$?

# v3.23.46 — suite DEEP AUDIT FIX (23 fix audit 3 arah + cap find
# lintas-tick: salin display-rows separator ✓roles popup · resto
# baseline dirty · re-attach flags · closeEvent anti-zombie ·
# deleteLater menu/dialog/filter · pivot preserve/busy · kategori
# order · Excel WinError 5 · LogTap lock · cap 5000 lintas-tick)
echo "[test] menjalankan: $PY test_deep_audit_v32346.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_deep_audit_v32346.py || _rc=$?
# v3.23.47 — suite REVISI NAIK DRASTIS 3-SYARAT + HAPUS ANALISA COM
# (murni pandas tanpa display): §A dasar 3 syarat + kenaikan berapa pun
# (ambang 50% dihapus sisi naik) · §B/§C 4.IN H & H-1 (hanya 4.IN;
# 5.BM/ACR/BK tak menutup) · §D guard presence SO H & H-1 terekam
# (fill-0 ≠ data) · §E H=1 penutupan bulan lalu · §F audit GR/PCS kunci
# satuan + per-tab · §G Turun Drastis + ambang global hidup · §H analisa
# CEK lain tanpa regresi · §I COM dihapus total + pustaka tetap hidup.
echo "[test] menjalankan: $PY test_naik_drastis_v32347.py"
"$PY" test_naik_drastis_v32347.py || _rc=$?
# v3.23.48 — NARASI CERDAS EXPORT FOLLOW UP (8 kondisi + teks custom
# config "FollowUpNarasi" + istilah "kiriman" + presence-blanking
# kolom tanggal export): §A kontrak module/config · §B kasus user
# PERSIS (SO 225→500 tgl 12 tanpa kiriman — tanggal PERTAMA,
# bukan 14) · §C presence-blanking (tanggal tanpa baris 1.SO → sel
# kosong ≠ 0; baris ADA bernilai 0 tetap 0) · §D back-compat tanpa
# append1_df identik perilaku lama · §E roundtrip impor + idempoten
# (narasi dibuang _cek_from_export; _soft sel kosong ≡ 0) · §F custom
# template + fallback rusak + aktif:false · §G GR/PCS kunci satuan ·
# §H kondisi turun/arah/lompat/konstan/tanpa-sistem/tidak-diinput ·
# §I helper format. Murni pandas + openpyxl — tanpa display.
echo "[test] menjalankan: $PY test_followup_narasi_v32348.py"
"$PY" test_followup_narasi_v32348.py || _rc=$?
# v3.23.49 — NARASI 3 LANJUTAN (window bulan ini + angka satuan besar
# + kartu UI config): §A WINDOW BULAN INI (anomali "tgl 30 lalu"/
# "tgl 26 lalu" bukti user TIDAK dinarasikan; lompatan batas bulan
# dikecualikan; pasangan hanya-bulan-lalu tanpa narasi; naik/turun/
# konstan/SO-tidak-diinput dlm bulan ini tetap terpicu) · §B ANGKA
# SATUAN BESAR (uraikan_ke_satuan_besar satu sumber kebenaran; N
# KEMASAN sisa DASAR; konflik rasio dibuang; tanpa kmap → polos
# back-compat; user case 0→10.478 & 11.889→5.650; NARASI_PLACEHOLDER
# + validate_narasi_teks) · §C export integration (kmap → Keterangan
# satuan besar; window end-to-end; roundtrip impor; presence tetap) ·
# §D KARTU UI CONFIG Qt offscreen (load/apply/live-apply/validasi
# ditolak/baseline per-komponen/Kembalikan Default). Offscreen utk §D.
echo "[test] menjalankan: $PY test_followup_narasi_v32349.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_followup_narasi_v32349.py || _rc=$?
# v3.23.50 — AUDIT DAFTAR BARANG TAB DEVIASI GR/PCS (pertanyaan user:
# "nama barang tab deviasi gr/pcs berdasarkan apa — dbs kategori atau
# bukan? kalau mode pivot gimana?"): §A paritas ROW-SET antar mode
# saldo sistem 42.17 vs pivot (daftar barang identik — mode hanya
# mengganti nilai kolom Sistem) · §B dbs kategori BUKAN sumber baris
# (master hanya mensuplai kolom KATEGORI/AKTIF-NON + filter) · §C
# saldo-only 42.17 tampil kedua mode · §D fokus resto v3.9.18 kedua
# mode · §E semantik Sistem per mode (override/running-stock/keep-zero/
# fallback) · §F jendela H±2 · §G "Tanpa Sistem" hanya mode 42.17 ·
# §H ganti mode = invalidasi SharedPivotCache (epoch basi ditolak) ·
# §I peta kosong kedua mode identik. Murni pandas — tanpa display.
echo "[test] menjalankan: $PY test_deviasi_mode_rows_v32350.py"
"$PY" test_deviasi_mode_rows_v32350.py || _rc=$?
# v3.23.51 — suite auto-resolve follow up ROUTE "SO BARU SETELAH
# JENDELA" (deteksi SELESAI saat hitung mingguan baru datang di
# tanggal SETELAH jendela snapshot H±2 — saldo SO terbaru BERBEDA
# dari anchor kolom T; menutup celah alur mingguan yang membuat
# route v3.23.27 tak pernah terpicu; cakupan RADAR; batas rollover
# bulan konservatif; murni pandas — tanpa display)
echo "[test] menjalankan: $PY test_followup_so_new_v32351.py"
"$PY" test_followup_so_new_v32351.py || _rc=$?
# v3.23.52 — suite PO MENUNGGU DI POPUP DEVIASI GR/PCS (helper
# po_menunggu_nomor_map SATU mekanisme Rekap Selisih IN · 14 skenario
# build_popup_rows task (Nomor PO IN utuh · baris info 'Status Saat
# Ini ⏳ Menunggu' · dedup/terurut · pasangan tak tertukar · GR/PCS
# satuan-scoped) · plumbing Qt offscreen E2E GR+PCS. DULU HANYA di
# job CI 'tests' (step regresi v3.23.52) — TIDAK di harness lokal
# ini (kelas drift audit FIX-F v3.23.36: jalur lokal harus setara
# CI). §C butuh offscreen.)
echo "[test] menjalankan: $PY test_deviasi_popup_po_menunggu_v32352.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_deviasi_popup_po_menunggu_v32352.py || _rc=$?
# v3.23.55 — suite DEEP AUDIT & BUG FIX (F1 konsistensi peta PO
# Menunggu popup Detail Deviasi SHARED — semua entry point produksi
# meneruskan peta dari ctx: drill-down Nominal + Saldo Minus +
# Follow Up + Radar; F2 tooltip + pesan validasi template narasi
# konsisten; F3 dead code CHECK_COL. §A struktur AST + §B kontrak
# pandas + §C E2E Qt offscreen drill-down.)
echo "[test] menjalankan: $PY test_deep_audit_v32355.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_deep_audit_v32355.py || _rc=$?
# v3.23.56 — suite URUTKAN PADA FILTER HEADER (opsi A–Z / Z–A di
# popup ⧩ setiap kolom — sort TUNGGAL sort_once/model.sort; angka
# berdasar NILAI bukan teks tampilan; kosong akhir; dirty+sort
# membawa seleksi + antrean pending render pengganti; Rincian PO
# tetap tanpa sort; ⇅ toolbar tak berubah)
echo "[test] menjalankan: $PY test_filter_sort_v32356.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_filter_sort_v32356.py || _rc=$?
# v3.23.57 — suite PEMILIHAN KEMASAN PER BARIS (revisi rasio satuan:
# kemasan terbesar yang rasionya terpenuhi ≥1x oleh |kuantitas|,
# fallback tingkat berikut, satuan terkecil bila tak ada; negatif
# abs+tanda; konflik/nol/neg/NaN/inf dibuang; kolom Rasio Satuan
# per-baris '-' bila tak ada; kualifikasi == dekomposisi _urai_pack)
echo "[test] menjalankan: $PY test_pilih_kemasan_v32357.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_pilih_kemasan_v32357.py || _rc=$?
# v3.23.58 — suite KOLOM KETERANGAN BM vs IN (diagnosis per baris:
# 'Belum input Barang Masuk' BM 0 padahal Kiriman HO/Supplier/
# Pembelian > 0 · 'Belum Terima Gis' BM > 0 padahal tiga sumber 0 ·
# 'Selisih' bila selisih ≠ 0 · kosong bila cocok; kolom tepat kanan
# 'Rasio Satuan' UI/Analisa/export; guard BM ALL-NaN parity S-20;
# export semua kolom numerik format pemisah ribuan #,##0/#,##0.0)
echo "[test] menjalankan: $PY test_keterangan_selisih_v32358.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_keterangan_selisih_v32358.py || _rc=$?
# v3.23.59 — suite FORECAST KUANTITAS 22.05 (estimasi penjualan H+1:
# config Penjualan2205Mode actual/forecast + ForecastDays; rata-rata
# aktual tgl 1..terakhir / jumlah hari kalender per pasangan Resto ×
# Barang; hari tanpa transaksi = 0; clip s.d. akhir bulan dari TANGGAL
# ASLI; masuk OUT/9.ACR dgn saldo akhir+deviasi ikut; penanda Nomor
# FORECAST 22.05; tanpa duplikasi re-run; murni pandas)
echo "[test] menjalankan: $PY test_forecast_2205_v32359.py (murni pandas)"
"$PY" test_forecast_2205_v32359.py || _rc=$?
# v3.23.60 — suite REKAP SELISIH IN: RETUR 42.15 + RI + IT (task §1-§5:
# ABS(Selisih IN) == ABS(Qty BK) ≠ 0 → 'Retur' prioritas #1; 'Belum
# Terima Gis' HANYA dgn bukti dokumen RI. (doc_prefix_pairs); dokumen
# IT → 'Selisih Kiriman' / 'Kemungkinan GIS dari Resto Lain' (bukti
# 42.15 Terima Gudang Tujuan — gis_terima_map); tanpa bukti → 'Selisih'
# (jangan tuduh); angka sumber BM/IN/Selisih/BK utuh; UI == Analisa ==
# Export; 42.15 multi-baris tgl sama dijumlahkan; resto beda tak cocok)
echo "[test] menjalankan: $PY test_selisih_retur_it_ri_v32360.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_selisih_retur_it_ri_v32360.py || _rc=$?
# v3.23.62 — suite DEEP RESET FILTER AUDIT & CROSS-TAB CONSISTENCY
# (reset 10 tabel: Deviasi GR/PCS · Radar broadcast kategori 'Semua' +
# normalisasi 'Semua'→None · Pivot Resto/Source '(All)'/tanggal/growth ·
# Rekap IN MODE HITUNG bulan_ini + audit_df df_bulan_ini + default
# kategori · Follow Up tanpa sentuh store · Nominal 3 sub-tab terisolasi
# fast-path · Rincian PO; satu-refresh spy; reset saat worker jalan +
# dataset baru; multi-kolom AND pasca reset; idempoten)
echo "[test] menjalankan: $PY test_reset_filter_all_tabs_v32362.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_reset_filter_all_tabs_v32362.py || _rc=$?
# v3.23.63 — suite GROUPED HEADER POPUP COM/ACR + RADAR NO-TOOLTIP
# (induk COM membentang COM+Avg COM · ACR membentang ACR+Avg ACR;
# 12 kolom data utuh; parity popup df == build_popup_rows murni;
# Avg hanya baris H; resize/scroll/zoom; radar: QHelpEvent nyata →
# QToolTip kosong, footer tanpa hover, fungsi interaksi tetap)
echo "[test] menjalankan: $PY test_popup_grouped_header_radar_v32363.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_popup_grouped_header_radar_v32363.py || _rc=$?
# v3.23.64 — suite DEEP AUDIT FOCUS_PAIR DEEP-LINK (★ highlight
# dilepas supaya target terlihat; kategori Semua eksplisit konsisten
# combo==state==compute tanpa desync; CEK ▾ bersih; broadcast sinkron;
# kontrak reset default utuh; H utuh)
echo "[test] menjalankan: $PY test_deep_audit_v32364.py (offscreen)"
QT_QPA_PLATFORM=offscreen "$PY" test_deep_audit_v32364.py || _rc=$?
if [ "$_rc" -ne 0 ]; then
  echo "[test] GAGAL — exit code $_rc (lihat output blok yang gagal di atas)" >&2
fi
exit "$_rc"
