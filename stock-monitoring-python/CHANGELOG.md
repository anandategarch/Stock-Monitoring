# Changelog

Versi kanonik: `APP_VERSION` di `src/version.py` — sumber tunggal netral yang dibaca UI Qt, banner pipeline, dan version-stamping EXE (dipindah dari `src/ui/app.py` pada v3.22.0; riwayat pemindahan: entri v3.22.0 di bawah).
Riwayat lengkap per-commit: `git log --oneline`.

## v3.23.64 — DEEP AUDIT: FOCUS_PAIR DEEP-LINK — 3 BUG FIX

Deep audit atas jalur produksi deep-link **"Buka di Deviasi GR"** (context menu Radar Anomali · drill-down Nominal) menemukan **tiga cacat pada satu fungsi** `focus_pair` — dua di antaranya dibuktikan dinamis oleh probe pra-fix (tabel tersembunyi / baris menyusut senyap), satu temuan statis jalur yang sama. Rumus bisnis & engine tidak tersentuh; semua perbaikan di lapisan view `src/ui_qt`.

- **BUG-A — ★ Resto Highlight tidak dilepas (deep-link "tidak bekerja")**: `focus_pair` membersihkan ⧩/KATEGORI/AKTIF/CEK "yang bisa menyembunyikan pasangan" TAPI tidak ★ Resto Highlight (v3.23.26). ★ ON utk resto X + deep-link pasangan resto Y≠X → pasangan target **TERSEMBUNYI** oleh filter highlight → `_consume_pending_focus` no-op SENYAP: tab pindah, baris tak terpilih, target tak terlihat (probe v32364: `visible=False focused=False`). FIX: ★ ikut dilepas (`blockSignals` — tanpa refresh ganda; pola `_reset_filter` v3.23.26).
- **BUG-B — DESYNC kategori kelas B.1b pasca deep-link (baris menyusut diam-diam)**: `focus_pair` set `_kategori_sel=None` → compute berjalan **TANPA filter kategori = SEMUA baris** → `_repopulate_kategori_combo` pasca render (kontrak None→default) memasang combo+state ke **gabungan** → TABEL (30 baris) ≠ combo/state (20) — desync senyap; pada refresh berikutnya baris MENYUSUT TANPA user menyentuh kategori (probe: 30→20). FIX ganda: (1) `focus_pair` kini memasang **'Semua' EKSPLISIT** — combo idx-0 (data None) + state None + broadcast `'Semua'` ke shared (parity Tk `focus_pair`: *"KATEGORI → 'Semua' … tujuan deep-link = pasangan TERLIHAT, apapun kategorinya"*; tab lain ikut — listener sendiri no-op); (2) `_repopulate_kategori_combo(force_default=)` — kontrak resolusi kini DUA moda: `force_default=True` (✕ Reset Filter · `load_data` · broadcast 'Semua' antar-tab) menyelesaikan None ke **DEFAULT KONTRAK** (gabungan → 'Deviasi' → Semua — **B.1b v3.23.62 UTUH**, dikunci test F1/F3); `force_default=False` (default; dipakai repopulate pasca-render & kategori-manual) MEMPERTAHANKAN 'Semua' eksplisit (state None + combo idx-0) → combo==state==compute KONSISTEN dan STABIL lintas refresh (dipakai user pilih 'Semua' via combo juga). Tk mempunyai semantik yang sama di `focus_pair` (set 'Semua') — kini Qt paritas penuh TANPA desync.
- **BUG-C — tombol CEK ▾ basi**: `focus_pair` set `_cek_sel=None` tapi TIDAK `_cek_btn._sel` + label — tombol terus menampilkan `CEK ▾ (n)` & popup menawarkan seleksi lama padahal state engine bersih. FIX: state + label ikut dibersihkan (parity `_reset_filter`).
- **H BERSAMA TIDAK disentuh** deep-link (jendela analisa tak bergeser — kontrak lama; dikunci test §G).
- **TES `test_deep_audit_v32364.py` BARU (23 cek §A–§I offscreen; spy `_refresh`)**: BUG-A (target TERLIHAT + baris aktif = target + ★ lepas + TEPAT SATU `_refresh` per deep-link) · BUG-B (combo 'Semua' idx-0/None + TABEL == `engine._filtered_pivot_st(state)` + refresh berikutnya STABIL) · BUG-C (via `CekFilterButton._commit` jalur widget produksi → pra `'(n)'`, pasca bersih) · broadcast (shared 'Semua' + Radar sel None + **combo idx-0 sinkron** — lazy tabs dihormati, tab dibuka dulu) · kontrak B.1b tetap (reset saat 'Semua' eksplisit → GABUNGAN + tabel == engine-default; user 'Semua' eksplisit → stabil keep-Semua; broadcast 'Semua' dari Radar saat state non-None → resolve default) · H utuh · deep-link tetap select+scroll (parity `test_filter_column_deep` G2) · kategori manual berubah saat 'Semua' → tetap 'Semua'.
- **ZERO REGRESSION**: engine/rumus/data sumber tidak tersentuh; suite terdampak hijau penuh: ui_redesign (Tk) 1824/0 · ui_qt 88/0 · filter_column_deep 55/0 (G2 deep-link) · funnel 87/0 · popup_grouped_header 40/0 · popup_po_menunggu 50/0 · reset_filter_v32362 69/0 · keterangan 52/0 · selisih-retur 46/0 · mode_rows 46/0 · naik_drastis 46/0 · find 42/0 · sort_find 41/0 · filter_qt 39/0 · inflight 39/0 · zoom 38/0 · sort56 37/0 · ux_deep 93/0 · deep46 78/0 · deep29 49/0 · check_hl 49/0 · kategori_stale 25/0 · layout 24/0 · engine_parity 23/0 · audit55 21/0 · mock ALL · calc 71/0 · perf_parity 110/0 "ZERO OUTPUT REGRESSION" · benchmarks 84/0 · **stabilitas 3×: inflight + v32362 + v32363 0 FAIL konsisten**. Digerbangkan CI `release-windows.yml` (compileall + step baru) + `run_tests.sh` + `ruff.toml` per-file-ignores.

## v3.23.63 — UI: GROUPED HEADER POPUP COM/ACR + RADAR TANPA TOOLTIP

Permintaan user (master task): (1) popup Detail Deviasi GR & PCS — kelompokkan **Avg COM di bawah COM** dan **Avg ACR di bawah ACR** via grouped/multi-level header **tanpa menambah jumlah kolom data** (tetap 12) dan **tanpa menggabungkan nilai** (harian vs rata-rata tetap sel terpisah); (2) tab 🚨 Radar Anomali — **hapus seluruh tooltip/hover information** (judul, baris, footer) beserta mekanisme pemasangannya. Rumus bisnis, data sumber, dan engine analisis tidak tersentuh.

- **GROUPED HEADER POPUP (`src/ui_qt/views/deviasi_view.py` — kelas BARU `_PopupGroupedHeader(QHeaderView)`)**: header dua tingkat KHUSUS popup, dipasang di `DeviasiDetailDialog` (dialog SHARED `win._dev_popup` → otomatis seragam utk **GR & PCS** + semua entry point: Nominal · Follow Up · Radar). Tingkat atas: label induk **COM** membentang seksi [COM, Avg COM] + **ACR** membentang [ACR, Avg ACR] (teks center + garis pemisah tingkat atas↔bawah C_BORDER); tingkat bawah: label anak per kolom; kolom non-grup: label satu-tingkat vertikal-center (paritas seksi QSS lama — bg #f8fafc, border kanan/bawah, font DemiBold). **Pendekatan**: `paintEvent` penuh (komponen khusus popup — `DataTable` global, `FilterHeader` ⧩, indikator sort, header tabel lain TIDAK tersentuh; popup memang tanpa funnel/sort — klik netral). **Sinkron by-design QHeaderView**: horizontal scroll otomatis (koordinat viewport `sectionViewportPosition`), resize kolom manual/auto-fit & resize dialog dibaca ulang tiap paint, **zoom/DPI** — tinggi band diskalakan `current_font_px` (setFixedHeight sama-nilai = no-op → tanpa loop repaint; teruji set_level 100→120), kolom anak auto-hidden (narrow_hide popup hanya Nomor/Nomor PO) → span menyesuaikan anak tampak. Pemasangan: `setHorizontalHeader` (Qt membuang FilterHeader lama otomatis — tanpa deleteLater manual / double-free).
- **ANAK GRUP KONTIGU SESUAI MOCKUP**: urutan display Qt `_POPUP_COLS` kini `… Deviasi, COM, Avg COM, ACR, Avg ACR, IN …` — hanya intra-grup swap ACR↔Avg COM supaya tiap induk membentang dua anak yang BERSEBELAHAN; Tanggal · SO · Saldo Akhir · Deviasi · IN · Barang Masuk · Nomor · Nomor PO posisinya TETAP; **jumlah kolom TETAP 12**; **engine `build_popup_rows` output TIDAK tersentuh** (reorder murni lapisan display `df[_POPUP_COLS]` — kolom, nilai, baris H, urutan kronologis identik). Nilai rata-rata tetap HANYA baris H; `_com_acr_avg` / perhitungan COM & ACR / validasi hari TIDAK diubah (paritas popup df == build_popup_rows murni TERKUNCI TEST per kolom).
- **RADAR TANPA TOOLTIP (`src/ui_qt/views/anomali_radar_view.py`)**: (a) parameter `tooltip` icon_header judul (kriteria deteksi ≥2 hari / ≥50% Δ / ×2 baseline) DIHAPUS; (b) pemanggilan `install_iid_tooltip` + mapping `tip_of` (bukti lengkap per baris — baseline/level/Δ/IN/PO/BM) DIBONGKAR TOTAL, import-nya dihapus dari modul radar; (c) segmen footer `· hover = bukti lengkap` DIHAPUS. **Yang dipertahankan** (semua terkunci test): double-click → popup Detail (⚑ mark_tgl), context menu klik-kanan → deep-link Deviasi GR, filter kategori, filter header ⧩, Follow Up ✓, warna penyebab baris, heatmap Rasio, seluruh info yang memang tampil di tabel. **`install_iid_tooltip` global tetap hidup** (tab ⚙️ Config memakainya); engine radar (`_tooltip_text`, ambang deteksi) tidak tersentuh — Tk UI referensi tidak berubah.
- **TES `test_popup_grouped_header_radar_v32363.py` BARU (40 cek §A–§J offscreen)**: struktur (header aktif · 12 kolom data utuh urutan+label · mapping grup) · geometri span (induk TEPAT membentang dua anak; tanpa tumpang tindih; band 2-tingkat) · resize dialog besar/kecil + resize kolom manual + horizontal scroll (span ikut viewport) + zoom 100→120 (band diskalakan) · **parity data**: popup df == `build_popup_rows` murni SEMUA 12 kolom (UI baru tak menyentuh data) + spot-check rumus (com(1)=SA(1)−SO(1)=10 · com(3)=SO(2)+IN(3)−SO(3)=30 · ACR=20) + Avg COM/Avg ACR HANYA baris H · highlight baris-H amber HIGHLIGHT_BG · ⚑ mark_tgl #FDE68A (jalur Radar) · Nomor/Nomor PO tetap index-10/11 · reuse dialog GR & PCS (pasangan berbeda, judul ganti, header grup tetap) · radar: modul tanpa `install_iid_tooltip` · tooltip judul/viewport/header kosong · **QHelpEvent ToolTip NYATA** pada baris → `QToolTip.text()` kosong (bukti mekanisme terhapus, bukan cuma teks) · footer tanpa 'hover' · double-click / context menu (exec spy non-blocking) / kategori / ⧩ / Follow Up ✓ / row-colors + heatmap tetap · **screenshot + verifikasi pixel deterministik**: geometri runtime (viewport→dialog coords) disimpan JSON, pemisah band diverifikasi sebagai RUN-HORIZONTAL murni #e2e8f0 HANYA di span COM/ACR (kolom non-grup polos — border vertikal seksi & anti-alias teks dibedakan), tinta label induk band-atas + anak band-bawah terhitung. Screenshot `docs/popup_grouped_header_v32363.png` + `docs/radar_no_tooltip_v32363.png` + geometri JSON ikut repo (dokumentasi PR).
- **ZERO REGRESSION**: engine (`deviasi_popup_rows` / `radar_engine` / `_com_acr_avg` / ambang) TIDAK tersentuh; UI Tk referensi tidak berubah; suite terkait hijau penuh: ui_redesign 1824/0 (urutan popup Tk terkunci utuh) · ui_qt 88/0 · funnel 87/0 · popup_po_menunggu 50/0 · reset_filter_v32362 69/0 · keterangan 52/0 · selisih-retur 46/0 · naik_drastis 46/0 · find 42/0 · sort_find 41/0 · ux_deep 93/0 · deep_audit46 78/0 · filter_qt 39/0 · inflight 39/0 · zoom 38/0 · sort56 37/0 · header_ux 34/0 · actions 27/0 · order30 26/0 · deep29 49/0 · kategori_stale 25/0 · layout 24/0 · engine_parity 23/0 · audit55 21/0 · mock ALL · calc 71/0 · perf_parity 110/0 "ZERO OUTPUT REGRESSION TERBUKTI" · benchmarks 84/0. Digerbangkan CI `release-windows.yml` (compileall + step baru) + `run_tests.sh` + `ruff.toml` per-file-ignores.

## v3.23.62 — DEEP RESET FILTER AUDIT & CROSS-TAB CONSISTENCY

Permintaan user (master task): audit mendalam + perbaikan menyeluruh seluruh mekanisme **FILTER & RESET FILTER** aplikasi (UI PySide6 produksi `src/ui_qt`) — "ketika pengguna menekan tombol **Reset Filter**, seluruh filter yang seharusnya dikembalikan ke kondisi default benar-benar dibersihkan", mencakup alur UI→state→shared state→DataFrame→async worker→cache→filter header ⧩→pindah tab→pipeline ulang→reset saat worker berjalan.

- **B.1 RADAR — RESET TIDAK MENYINKRONKAN KATEGORI ANTAR-TAB (`src/ui_qt/views/anomali_radar_view.py`)**: dua akar masalah saling mengunci. (1) `_reset_filter()` hanya membersihkan `_col_sel`/`_kategori_sel` LOKAL — broadcast `shared_kategori.set("Semua")` TIDAK pernah dikirim → Deviasi GR/PCS tetap memakai kategori lama (desync antar-tab). (2) `_on_shared_changed("kategori")` menyimpan string broadcast `'Semua'` MENTAH ke `_kategori_sel` (tanpa normalisasi `None`) → `_apply_filters`/`_hf_values` memfilter exact-match `'SEMUA'` = **0 baris** (tabel radar KOSONG setiap tab lain memilih 'Semua'/reset) + combo tak pernah menunjuk 'Semua' (item 'Semua' ber-data `None`; `findData('Semua')` = −1) — tampilan ≠ state. FIX: normalisasi `'Semua'→None` (mirror deviasi `_on_shared_kategori_changed` v3.23.5 2-a#1, termasuk fallback `findData(None)→index 0`) + reset kini broadcast 'Semua'; normalisasi membuat broadcast kembali ke view sendiri sebagai no-op (early-return) — tanpa refresh ganda/event loop dua arah; `set()` same-value-guard tetap (shared memang sudah 'Semua' → tanpa broadcast).
- **B.2 PIVOT — RESET TIDAK MEMBERSIHKAN RESTO & SOURCE KIRIMAN (`src/ui_qt/views/pivot_view.py`)**: `_reset()` memanggil `_populate_filters()` yang — sesuai kontrak reload v3.23.46 "seleksi valid TIDAK dilepas saat reload" (perilaku BENAR untuk re-run pipeline/kategori manual) — MEMPERTAHANKAN pilihan Resto/Source sebelumnya. Tombol Reset Filter kini melepas keduanya eksplisit kembali `(All)` (index 0, `blockSignals` — combo terhubung langsung ke `_refresh`). Kategori kembali default kontrak (gabungan → 'Deviasi' → Semua, via `_populate_filters`), rentang tanggal `-25`..`31`, 'Sembunyikan baris kosong' ON, growth basis `tgl1`. MODE Resto/Tanggal sengaja TIDAK disentuh (preferensi tampilan, bukan filter data).
- **B.3 REFRESH GANDA SAAT RESET (Pivot + Rekap Selisih IN)**: checkbox terhubung LANGSUNG ke `_refresh` (`stateChanged`); `setChecked(True)` tanpa `blockSignals` saat sebelumnya OFF memicu refresh PERTAMA dengan state setengah-reset (worker mulai compute), lalu `_refresh()` akhir reset jalan LAGI (busy → antre `_pending` → flush pasca done → **komputasi + render duplikat + flicker**). FIX: `blockSignals` selama mutasi checkbox (pola deviasi `_reset_filter` tombol ★ v3.23.26) + SATU `_refresh` di akhir. Mekanisme proteksi `_busy`/`_pending`/`_gen` TIDAK dihapus.
- **B.4 REKAP SELISIH IN — MODE HITUNG TIDAK KEMBALI DEFAULT (`src/ui_qt/views/in_selisih_view.py`)**: `_reset()` dulu hanya rentang tanggal + checkbox — '📆 Lalu + Ini' bertahan (rentang 1..N dirender dengan varian audit bulan-lalu+ini ≠ kondisi default; combo ≠ audit_df engine) dan `_col_sel={}` MENGHAPUS default KATEGORI rekap-deviasi (hasil reset ≠ hasil muat awal). FIX: reset kini mirror penuh mekanisme `load_data` — mode `bulan_ini` + combo index 0 (`blockSignals`), `_apply_audit_mode()` (audit_df → `df_bulan_ini` + `_reset_cache` invalidasi identitas), `_apply_default_kategori()`, tanggal `1`..`month_len`, checkbox ON (`blockSignals`), satu refresh. Mode tampilan Tabel/Analisa dipertahankan (preferensi).
- **B.1b DEVIASI GR/PCS — DESYNC SENYAP TABEL ≠ COMBO/STATE PASCA RESET & BROADCAST 'Semua' (`src/ui_qt/views/deviasi_view.py`)**: ditemukan probe v32362 saat memverifikasi B.1. Rantai lama: `_kategori_sel=None` → `_refresh()` menghitung dgn `st["kategori"]=None` = TANPA filter kategori = **SEMUA baris** (termasuk non-gabungan) → `_repopulate_kategori_combo()` pasca render memasang combo+state ke default gabungan → tabel tertinggal SEMUA baris padahal combo mengklaim gabungan — sampai refresh berikutnya baris menyusut DIAM-DIAM tanpa user menyentuh kategori (probe: tabel 12 baris vs filter engine default 6). FIX: selesaikan kategori ke DEFAULT kontrak (gabungan → 'Deviasi' → Semua) SEBELUM compute — `_reset_filter()` kini memanggil `_repopulate_kategori_combo()` setelah broadcast 'Semua' (urutan penting: broadcast dulu — listener sendiri no-op krn `_kategori_sel` sudah None — supaya tidak refresh ganda), dan `_on_shared_kategori_changed` cabang None ('Semua' dari ✕ Reset Radar / pilih 'Semua' di Radar) kini repopulate dulu → combo+state default → compute default. Parity penuh urutan `load_data` (repopulate → compute) yang sudah terbukti; atribut `_kategori_sel` tetap `None` hanya secara TRANSIEN (kontrak test R3 `'DEVIASI'` diterima tak tersentuh). Asersi `test_ui_qt.py` R4 DIPERBARUI ke kontrak baru yang LEBIH KUAT (state == combo == default kontrak + tabel == hasil filter engine dgn kategori default — bukan sekadar "tidak kosong"; pola preseden v3.23.58 memperbarui asersi lama ke kontrak yang diminta). Jalur "user eksplisit memilih 'Semua' di combo Deviasi" sengaja TIDAK diubah (affordance lama: tabel SEMUA baris + combo snap ke default — di luar lingkup reset).
- **C. PEMERATAAN FITUR RESET SELURUH TAB**: **Follow Up** — tombol ✕ Reset Filter BARU (dulu hanya ⧩ + `_col_sel` tanpa cara membersihkan): bersihkan seluruh `_col_sel` + satu `_refresh` sinkron; SEMANTIK KERAS: TIDAK menyentuh FollowUpStore/followup.json/status centang ✓ (penghapusan data tetap tombol 'Kosongkan' — dua kontrak terpisah, tooltip menjelaskan). **Nominal** — tombol ✕ Reset Filter BARU per sub-tab: Per Resto (`_col_sel1`) via `_refresh()` fast-path v3.23.40 (sig identik → hanya `_prepare_rows` dari cache `result_raw`, engine TIDAK dihitung ulang); Tanpa Harga (`_col_sel2`) & Saldo Sistem Minus (`_col_sel3`) re-render LOKAL dari snapshot (`_noharga_df`/`_last_minus`, jalur persis `_on_hf2`/`_on_hf3`) — TANPA worker; ketiganya ter-ISOLASI (reset satu sub-tab tidak menyentuh `_col_sel` sub-tab lain); tombol ✕ Reset Kategori tetap berfungsi. **Deviasi GR/PCS**: reset yang sudah benar (header+kategori+AKTIF+CEK+★+urutan default+broadcast 'Semua') DIVERIFIKASI regression test + diperkuat fix B.1b; state GR/PCS terisolasi per-instance (tak tertukar — dikunci test). **Rincian PO**: reset yang sudah benar (cabang+status+header ⧩, hierarki parent-child utuh, `_populate_combos` blockSignals + satu refresh) diverifikasi regression test tanpa perubahan produksi.
- **D/E. AUDIT FILTER HEADER ⧩ + ASYNC/CACHE**: 15 poin kontrak ⧩ diverifikasi ulang lewat test baru (multi-kolom AND pasca reset via popup nyata · populasi provider AutoFilter tetap menawarkan nilai lolos filter lain · ganti seleksi tanpa reset seluruh tabel · kontrak `None` vs `[]` · seleksi kosong = 0 baris aktif, tidak hilang senyap · Pilih Semua/Kosongkan/Hanya Ini · search tak merusak centang · Esc batal · indikator ⧩ header bersih pasca reset · nilai display konsisten dgn nilai yang diperiksa engine (filter_disp_mask) · sort/checkbox/identitas baris `__iid` tak rusak · funnel tetap klik-able) + proteksi async worker (`_gen` discard hasil basi · `_pending` flush last-request-wins · identitas dataset & cache identity-guard; reset saat worker berjalan diuji spy) — mekanisme v3.23.8/9/10/12/30/56 tetap SATU sumber kebenaran, tanpa mekanisme filter kedua, tanpa invalidasi cache membabi buta.
- **TES `test_reset_filter_all_tabs_v32362.py` BARU (offscreen; data fixture sintetis deterministik; tombol & popup NYATA via `.click()`/`_HeaderFilterMenu`; spy counter `FunctionWorker`)**: reset 10 tabel (Deviasi GR · PCS · Radar · Pivot · Rekap IN ×2 mode awal · Follow Up · Nominal t1/t2/t3 · Rincian PO) · sinkron kategori antar-tab dua arah + pasca reset · SATU komputasi efektif per reset (counter worker; kondisi checkbox awal ON dan OFF diuji) · reset saat worker sedang berjalan (last-request-wins, tanpa spinner abadi) · reset saat dataset baru dimuat · multi-kolom AND pasca reset via popup nyata · reset berulang idempoten · data Follow Up tidak terhapus (store + followup.json + centang ✓) · konsistensi combo UI ↔ state internal semua tab.
- **ZERO REGRESSION**: perhitungan bisnis/rumus deviasi/PO/nominal/audit TIDAK tersentuh; format data sumber utuh; mekanisme `_busy`/`_pending`/`_gen`/fast-path/cache dipertahankan; suite lama hijau (test_filter_qt · test_filter_actions_v32312 · test_filter_column_deep · test_filter_order_v32330 · test_filter_sort_v32356 · test_filter_check_hl_v32326 · test_funnel_click_all_tabs · test_ui_qt · test_ui_layout · test_zoom_fit · test_deep_audit_v32329 · test_worker_inflight_v32341 + seluruh gerbang run_tests.sh); ruff tidak menambah isu (baseline ≤ 201). Digerbangkan CI `release-windows.yml` (compileall + step regresi baru) + `run_tests.sh` + `ruff.toml` per-file-ignores.

## v3.23.61 — FIX FLAKY F3 CI: REGRESSION UI LAYOUT 10 TAB (GERBANG MERAH DI MAIN)

Gejala: run CI #291 (PR `feat/selisih-in-retur-it-ri`) HIJAU penuh, tapi run #292 (push merge ke main, **commit tree IDENTIK** `b6071c15` == `f793c8ed`) MERAH di step "Regression UI layout 10 tab (v3.23.6)" — **F3 "pasca pipeline semua view muat dataset BARU" FAIL** (23 PASS · 1 FAIL), seluruh step sesudahnya SKIPPED (fail-fast) + build EXE tak jalan. Semua step lain hijau → bukan perubahan kode — **flaky race**, bukan regresi fungsional.

- **AKAR MASALAH (audit mendalam §F `test_ui_layout.py`)**: F3 membaca state internal `pivot._payload` + `dev_gr._table.rowCount()` **TANPA membuka tabnya** — padahal LAZY TABS (v3.23.38) memang sengaja menunda muat view tersembunyi (`_pending_load`) sampai tab dibuka. Cek lama hanya kebetulan PASS saat drain antrean `defer_heavy` AppContext (satu handler per pass event loop + busy-gate 30ms selama ada worker compute) kalah cepat dari laju loop tab 12ms — di runner lambat (worker zombie superseded + GIL penuh) pending belum tertuntaskan saat cek → FAIL. Test sendiri sudah mendokumentasikan pola benar di §G (v3.23.38: *"uji ini membaca tabel TANPA membuka tab. Buka tab deviasi dulu"*) — tapi §F tidak pernah ikut disesuaikan. Bukti akar: §G yang MEMBUKA tab dev_gr eksplisit PASS seketika setelah F3 FAIL; kode produksi terbukti konvergen (flush chain `_pending` + guard identitas dataset v3.23.40 + auto-switch pivot post-data_ready — seluruh jalur dilacak deterministik; reproduksi lokal 50+ iterasi dgn emulasi compute 75–150ms + CPU stress 3 proses × 2 core: 0 FAIL).
- **FIX (`test_ui_layout.py` §F F3)**: cek kini deterministik dan mengikuti kontrak lazy-tabs — **(1)** settle-wait antrean+worker (tetap, memastikan drain tuntas), **(2)** BUKA tab pivot lalu dev_gr lewat jalur user (`_open_view` helper: klik tab; bila tab sudah aktif karena auto-switch MainWindow pasca-data_ready, `currentChanged` tidak dipancarkan → panggil `on_shown()` langsung — parity klik tab aktif), **(3)** tunggu muat tuntas per view (`not _busy`, `not _pending_load`, payload terisi/baris > 0), **(4)** ASSERT **IDENTITAS OBJEK dataset terbaru** (`engine.data IS ctx.append1_df`) — lebih KUAT dari cek lama yang bisa lolos dengan baris STALE dataset lama (fresh-window 0-baris = FAIL benar; dataset basi = FAIL benar; pipeline gagal/empty = FAIL benar — cek lama buta thd semuanya). Detail baru di output: `settle=… pivot=… dev_gr=…` — diagnosable saat gagal, bukan FAIL senyap.
- **DOWNSTREAM DIVERIFIKASI**: §G (set_dataset 2× + buka dev_gr — jalur visible-load kini karena dev_gr jadi tab aktif akhir §F — flush chain `_pending` sync-in-slot, tanpa jendela sampling) · §H cancel · §I/§J geometri-zoom — semua tetap deterministik (6× stress-run + 20 iterasi harness: 24 PASS · 0 FAIL konsisten).
- **ZERO PRODUCTION CHANGE**: tidak ada baris kode produksi yang diubah — lazy-tabs v3.23.38 adalah desain (bukan bug); antrean `defer_heavy` FIFO + self-healing; angka/data/pipeline/UI tak tersentuh. Hanya test gate + version bump.
- **TES/GERBANG**: `test_ui_layout.py` 24 cek §A–§K — 6× full run di bawah CPU stress (3 proses hash × 2 core) + 20 iterasi harness timing-random (spin 6–36ms, compute emulasi 75–150ms) — 0 FAIL; py_compile OK; ruff tidak menambah isu (baseline tetap ≤ 201).

## v3.23.60 — REKAP SELISIH IN: RETUR 42.15, RI, IT

Permintaan user: *"ABS(Selisih IN) = ABS(Qty BK)"* → **Retur**; *"Belum Terima GIS hanya berlaku jika terdapat bukti konteks dokumen dengan awalan `RI.`"* (jangan tuduh BM>0 & IN==0 tanpa bukti); dokumen **IT.** jangan otomatis "Belum Terima GIS" — periksa selisih kiriman 42.15 / indikasi GIS dari resto lain via Gudang Pengirim & Gudang Tujuan. Prioritas diagnosis: Retur → RI → IT → Selisih → kosong.

- **RETUR 42.15 (`src/business/keterangan_selisih.py` — `build_keterangan_column` param `qty_bk`)**: baris ber-`ABS(Selisih IN) == ABS(Qty BK)` dan **keduanya ≠ 0** (toleransi `_EPS` 0.0001 — paritas `fn_audit`; nilai nol tidak dianggap retur) → keterangan **"Retur"**, klasifikasi **Clear / Terselesaikan** — selisih dijelaskan barang keluar 42.15 Kirim, bukan saldo deviasi yang belum terselesaikan. Prioritas #1 (menang atas "Belum input Barang Masuk"/"Belum Terima Gis" bila bukti retur ada — task §4.1). Pencocokan otomatis per (tanggal, NAMA RESTO, Nama Barang) karena `Qty BK` kolom audit v3.10 per baris dari `bk_map` kunci ternormalisasi — barang sama di resto berbeda TIDAK pernah cocok; multi-transaksi 42.15 tanggal sama sudah ter-agregasi Σ oleh `_extract_append1_maps` (fitur existing). Angka asli Barang Masuk/IN/Selisih IN/Qty BK dipertahankan — hanya label.
- **"BELUM TERIMA GIS" BUTUH BUKTI RI. (`doc_prefix_pairs` BARU di `src/business/doc_codes.py` + param `ri_ctx`)**: aturan lama `BM > 0 & tiga sumber IN == 0` kini **HANYA** berlabel "Belum Terima Gis" bila pasangan (resto, barang) punya ≥1 dokumen `Nomor` ber-awalan `RI.` di detail IN (42.05/32.24/99.01 — bulan berjalan + bulan lalu; bukti pasangan, tak terikat tanggal baris; kunci ternormalisasi kanonik paritas `ri_balancing_docs`). Tanpa bukti → bukan "Belum Terima Gis" (jangan menuduh — task §2).
- **DIAGNOSIS DOKUMEN IT. (param `it_ctx`/`gis_ctx`)**: kondisi penerimaan belum diterima (BM>0 & IN==0) dengan konteks IT — tanpa tuduhan otomatis: bukti penerimaan pemindahan 42.15 sisi **Terima** (Gudang Tujuan = resto baris, qty ≠ 0, tanggal sama) → **"Kemungkinan GIS dari Resto Lain"** (bukti hubungan antar-resto); konteks dokumen `IT.` pasangan ATAU Qty BK ≠ 0 (aktivitas kiriman 42.15) → **"Selisih Kiriman"**; tanpa bukti apapun → **"Selisih"** (kondisi belum dapat dipastikan — perlu pemeriksaan manual). Prioritas ri_ctx → gis_ctx → it_ctx/bk (task §4.2→4.3).
- **SUMBER BARU 42.15 SISI TERIMA (`query_4215_gudang_terima` BARU di `src/pipeline/queries.py` — mirror `query_4215_gudang_kirim`, side="terima")**: membaca SAMA folder/sheet `Kirim4215`/`Pemindahan4215` (fn_4215 side "terima" — NAMA RESTO dari **Gudang Tujuan**, bukan Pengirim). `_extract_gis_terima_map` BARU (`src/main.py`) → `audit_result["gis_terima_map"]` `{(resto, barang, tgl): Σqty}` (kunci kanonik + agregasi multi-baris + nol dibuang). **HANYA bukti keterangan** — TIDAK masuk append1/pivot/audit angka (skema pipeline existing utuh); frame kosong/folder hilang → peta kosong → diagnosis GIS tidak pernah salah tuduh; kegagalan baca → WARNING + degradasi aman.
- **INTEGRASI ENGINE (`src/business/in_selisih_engine.py` `_compute_base`)**: bukti per baris dibangun dari `in_detail` (`doc_prefix_pairs` RI./IT.) + `audit_result["gis_terima_map"]` lookup per (resto, barang, tgl) + kolom base `Qty BK` → `build_keterangan_column(..., qty_bk, ri_ctx, it_ctx, gis_ctx)`. Pemanggil lama tanpa param bukti → perilaku tanpa-bukti (Back-compat). Kolom Keterangan TER-COPY ke UI tabel/Analisa/export (satu sumber kebenaran — UI == Analisa == Export otomatis); lebar kolom export "Keterangan" 26→32 (label "Kemungkinan GIS dari Resto Lain" tak terpotong).
- **ZERO-REGRESSION ANGKA**: bukti HANYA mengubah kolom Keterangan — SEMUA kolom lain base (BM/IN/Selisih IN/Saldo/COM/Qty BK/Hasil SO/PO Menunggu/Kode IT/RI/Hasil Audit/Catatan Audit) IDENTIK bukti ON vs OFF (teruji paritas D4); `fn_audit`/saldo kumulatif/KPI/status audit tak tersentuh; label existing "Belum input Barang Masuk"/"Selisih"/kosong tetap.
- **TES**: `test_selisih_retur_it_ri_v32360.py` BARU (46 cek §A–§E — 11 skenario wajib task §5: Retur ±20 · ABS beda · nol bukan retur · resto beda tak cocok · multi-42.15 dijumlahkan · RI hanya saat terbukti · IT tak otomatis GIS · GIS resto lain hanya dgn data · angka sumber konsisten · UI==Analisa==Export + render Qt offscreen); `test_keterangan_selisih_v32358.py` DIPERBARUI (52 cek — fixture bukti RI + aturan baru §A16–A25; ekspektasi "Belum Terima Gis" kini lewat jalur bukti). Digerbangkan CI `release-windows.yml` (py_compile + step baru) + `run_tests.sh`.

## v3.23.59 — FORECAST KUANTITAS 22.05 (ESTIMASI PENJUALAN H+1)

Permintaan user: laporan Accurate H+1 telat — *"tanggal 26, laporan 22.05 baru tersedia sampai tanggal 25. Program dapat menghasilkan forecast kuantitas tanggal 26 berdasarkan rata-rata aktual tanggal 1–25"* — fitur generate kuantitas penjualan tambahan pada sumber 22.05, konfigurable via `config.json`, default **actual** (data asli tanpa perubahan hasil — config lama tetap kompatibel).

- **KONFIGURASI BARU (`src/config.py` + `config.json`)**: `"Penjualan2205Mode": "actual"` (DEFAULT = data asli 22.05 tanpa perubahan hasil; config lama pra-v3.23.59 tanpa key tetap jalan identik) · `"forecast"` (aktual + kuantitas estimasi) · `"Penjualan2205ForecastDays": 1` (jumlah hari tambahan setelah tanggal aktual terakhir; 0 = tanpa hari forecast). Validasi ramah pola SaldoSOSourceMode/DeviasiBulananJumlah: mode bukan "actual"/"forecast" → `[PERINGATAN]` jelas + default "actual"; days bool/negatif/float/teks/>31 → `[PERINGATAN]` + default 1.
- **RUMUS FORECAST (`src/pipeline/fn_2205_forecast.py` BARU — `build_forecast_2205` + `resolve_forecast_mode`)**: per pasangan `NAMA RESTO × Nama Barang` TERPISAH — `rata-rata = total kuantitas aktual tanggal 1..tanggal terakhir aktual / jumlah hari kalender aktual` (contoh user: aktual 1–25 = 250 unit → 250/25 = 10/hari → forecast tgl 26 = 10). **Hari tanpa transaksi dihitung NOL** (penyebut = tanggal terakhir aktual sebagai HARI KALENDER, bukan jumlah baris — transaksi hanya tgl 1 & 25 tetap /25, bukan /2). Ekspansi vektor (repeat + arange per blok pasangan) — N pasangan × M hari satu jalan. Ketentuan wajib SEMUA terpenuhi + teruji: forecast TIDAK memakai hasil forecast sebelumnya sbg historis (builder fungsi murni dari frame aktual — dipanggil ulang hasil identik; aktual bertambah → hari forecast bergeser mengikuti tanggal terakhir BARU); sumber = output `fn_2205` yang SUDAH ter-filter (pengecualian kode SI + resto kosong tetap berlaku — SI tak pernah masuk rata-rata); dibatasi sampai **AKHIR BULAN**; presisi desimal utuh (250/25=10.0 · 100/3=33.333… tanpa pembulatan); data aktual TIDAK diubah/ditimpa (baris forecast ber-tanggal STRICTLY > tanggal terakhir aktual pasangan — tak pernah tumpang tindih); TANPA duplikasi saat pipeline re-run; `Value` NaN = 0 (parity pivot `fillna(0)`).
- **TANGGAL ASLI → AKHIR BULAN (`src/pipeline/fn_2205.py` — param `forecast_ctx`)**: penentuan bulan + jumlah hari (28/29/30/31) WAJIB dari **TANGGAL ASLI sumber SEBELUM `date_to_day`** mengubahnya jadi day-of-month — ctx diisi `period`/`days_in_month`/`last_actual_date`/`in_bulan` dari datetime penuh (Feb 2026 → 28 hari; bulan kabisat 29); folder bercampur dua bulan → `in_bulan` menandai baris bulan referensi saja (baris bulan lain dikecualikan dari rata-rata — tanggal 30 Jan di folder Feb tak bisa mengecoh tanggal terakhir). Kolom temp `__TGL_ASLI_2205` hidup HANYA saat ctx diberikan (mode forecast) + dibuang sebelum return — **output `fn_2205` tetap schema 4 kolom + IDENTIK** untuk pemanggil tanpa ctx (mode actual 100% tak tersentuh); tanggal tak ter-parse → ctx `period=None` → forecast jujur DILEWATI (bukan menebak bulan dari jam sistem).
- **INTEGRASI PIPELINE (`src/pipeline/queries.py` — `query_2205` param `forecast_ctx` + `query_out`)**: mode forecast → baris estimasi masuk **OUT / 9.ACR** (JENIS OUT di concat `query_out`) → pivot + running stock + unpivot append1 → **`2.SALDO AKHIR` berjalan berkurang @rata-rata/hari di tanggal forecast · `3.DEVIASI` = SO − saldo (dgn estimasi pemakaian)** — dampak saldo berjalan terhitung benar. **PENANDA ACTUAL vs FORECAST**: baris forecast membawa kolom `Nomor` = **"FORECAST 22.05"** → mengalir lewat kelompok informasi append1 (Nomor per pasangan × tanggal) ke output final — baris 9.ACR tanggal forecast teridentifikasi saat ditampilkan (popup detail tab Pivot menampilkan kolom Nomor) / diexport; baris AKTUAL tetap Nomor dokumen asli (tanpa penanda — estimasi TIDAK disamakan dgn transaksi aktual). Catatan perilaku kolom info shared per pasangan × tanggal (arsitektur lama append1 — Nomor digabung lintas JENIS di tanggal sama): di tanggal forecast, Nomor baris JENIS lain tanggal itu juga menampilkan penanda (nilai NILAI tetap per-JENIS persis — hanya 9.ACR terestimasi). `1.SO`/`4.IN`/kolom H+1/H+2 (SO_H+1, In_H+1) TIDAK tersentuh (forecast hanya kolom OUT); H tetap dari data rekap SO.
- **MODE ACTUAL ZERO-REGRESSION**: `resolve_forecast_mode` defensif (mock/config test tanpa atribut baru → "actual"/1 — pemanggil lama tak runtuh); mode actual = `query_out` jalur lama persis (schema tanpa kolom baru, tanpa ctx, tanpa biaya) — terbukti E2E: SEMUA baris non-dampak (9.ACR aktual · 1.SO · 4.IN · saldo/deviasi tgl ≤ terakhir aktual) IDENTIK antar mode.
- **TES `test_forecast_2205_v32359.py` BARU (52 cek, murni pandas + openpyxl — mock builder non-2205 dikembalikan dari test_mock)**: 9 bukti wajib spesifikasi — (1) mode actual identik versi lama (§A/§D1/§E3) · (2) rata-rata per barang & resto benar (§C1/§C2b) · (3) hari tanpa transaksi = nol (§C2) · (4) forecast beberapa hari tanggal+kuantitas benar (§C3) · (5) tidak melewati akhir bulan (§C4a/b — Feb 28 dari tanggal asli) · (6) tanpa duplikasi re-run (§D3) · (7) forecast tak memengaruhi rata-rata aktual (§D4 — 55/6 = 9.1667, bukan 40/8 = 5 bila forecast ikut historis) · (8) saldo akhir + deviasi benar (§E1/E2 — SO t7 185: actual −10 vs forecast 0) · (9) config lama tanpa key tetap jalan (§A1) + ekstra: validasi config 4 nilai salah (§A3/A4) · tanggal asli Feb 28 (§B2) · folder campur bulan (§B3) · SI tetap dibuang (§B4) · presisi desimal (§C5) · aktual tak ditimpa (§C6) · guard lengkap (§C8) · baris non-dampak identik antar mode (§E3) · 1.SO/4.IN utuh semua tanggal (§E3b) · penanda hanya di 9.ACR forecast (§E4) · IN aktual tetap ber-Nomor dokumen (§E5) · resolve defensif (§F).
- **ZERO REGRESSION**: `fn_2205` tanpa ctx IDENTIK (schema 4 kolom) · suite lama hijau penuh (mock ALL PASS · calc_audit 71/0 · engine_parity 23/0 · perf_parity 110/0 "ZERO OUTPUT REGRESSION TERBUKTI" · naik_drastis 46/0 · keterangan_selisih 41/0 · pilih_kemasan 48/0 · deep_audit_v32346 78/0 · v32355 21/0 · satuan_besar 73/0 · rasio_satuan 52/0 · rasio_presisi 34/0 · narasi 58+56/0 · followup_so_new 34/0 · deviasi_mode_rows 46/0 · popup_po_menunggu 50/0 · saldo_source 73/0 · dbs_kategori 25/0 · kategori_stale 25/0 · worker_inflight 39/0 · setup_nominal 25/0 · deep_audit_v32329 49/0 · 1 SKIP env) · ruff = 145 ≤ baseline 152 (file baru 0 isu baru — per-file-ignores BLE001/S110 pola suite regresi lain) · digerbangkan CI `release-windows.yml` (compileall + step regresi baru) + `run_tests.sh`.

## v3.23.58 — KOLOM KETERANGAN BM vs IN + EXPORT PEMISAH RIBUAN

Permintaan user: *"jika Sheet Barang Masuk 0 tapi Kiriman HO / Kiriman Supplier / Pembelian by Resto lebih dari 0 maka kasih keterangan 'Belum input Barang Masuk'. Sebaliknya 'Belum Terima Gis'. Selain itu jika selisih kuantiti maka 'Selisih'. tambah kolom baru di sebelah kanan kolom Rasio Satuan ... semua kolom format pemisah ribuan"* — kolom presentasi **"Keterangan"** baru di tab 📤 Rekap Selisih IN (UI COLUMNS indeks-12 — tepat kanan "Rasio Satuan", 'Saldo' geser ke indeks-13), mode 📈 Analisa Qt (`_ANALISA_COLS` antara "Rasio Satuan" dan "KATEGORI"), dan sheet export "Selisih IN per Resto" (`SELISIH_EXPORT_COLUMNS` tepat setelah "Rasio Satuan").

- **4 ATURAN DIAGNOSIS PER BARIS** (modul baru `src/business/keterangan_selisih.py` — `build_keterangan_column()`; murni pandas, tak mengimpor engine/export — tanpa circular import; sumber = kolom base engine: "Barang Masuk" (BM rekap) · "42.05" Kiriman HO · "32.24" Kiriman Supplier · "99.01" Pembelian by Resto · "Selisih IN" ASLI — angka TIDAK dihitung ulang, kolom numerik/saldo/audit tak tersentuh): (1) BM == 0 & (Kiriman HO + Kiriman Supplier + Pembelian by Resto) > 0 → **"Belum input Barang Masuk"** — penerimaan sudah masuk sistem tapi rekap BM resto masih 0/kosong; (2) BM > 0 & ketiga sumber IN == 0 → **"Belum Terima Gis"** — rekap resto mencatat BM tapi penerimaan sistem belum diterima; (3) selain itu Selisih IN ≠ 0 → **"Selisih"** (kuantitas tidak cocok); (4) cocok → sel KOSONG. Prioritas 1 → 2 → 3 → 4 (aturan 1 MENGALAHKAN aturan 3: BM 0 + IN 10 → "Belum input Barang Masuk", bukan "Selisih"). NaN komponen IN/Selisih dibaca 0 (parity export fillna(0)); BM per-baris NaN tetap terdiagnosis aturan 1 bila kolom punya ≥1 nilai tercatat (baris memang belum diisi).
- **GUARD "BM TIDAK DIKETAHUI" (parity FIX S-20 v3.14.1 / catatan audit B4)**: kolom "Barang Masuk" ALL-NaN (sumber rekap BM tidak ada/tak terbaca) → BM BUKAN 0 — aturan 1 TIDAK aktif (jangan menuduh "belum input" tanpa data — false positive); baris jatuh ke aturan 3 ("Selisih" bila selisih ≠ 0) atau sel kosong.
- **POSISI KONSISTEN UI == ANALISA == EXPORT** (satu konstanta `KOLOM_KETERANGAN` = judul identik semua lapisan — pola KOLOM_SATUAN_BESAR v3.23.42): UI `COLUMNS` `("Keterangan", 140, "w")` tepat kanan "Rasio Satuan" · `_ANALISA_COLS` Qt + payload analisa `rows_keterangan` SEJAJAR `rows_besar`/`rows_rasio` (kontrak `rows` 5-tuple Tk legacy TETAP utuh; view Qt mem-zip) · export `SELISIH_EXPORT_COLUMNS` + `build_selisih_export_df` string TER-COPY dari kolom base (satu sumber kebenaran — UI & export PASTI identik). Defensif base lama/test tanpa kolom → '-' (UI) tanpa exception; payload analisa lama tanpa `rows_keterangan` → '' (guard panjang). Keterangan = TEKS murni — filter ⧩/sort bekerja atas string (kolom tidak masuk `_NUM_COLS`/`_KEEPZERO_COLS`).
- **EXPORT PEMISAH RIBUAN `write_selisih_sheet`**: SEMUA kolom numerik sheet "Selisih IN per Resto" kini ber-format `#,##0;(#,##0)` (nilai bulat) / `#,##0.0;(#,##0.0)` (pecahan — per sel, parity `_fmt_num` engine + minus kurung akuntan + konvensi fmt_int/fmt_dec sheet PIVOT) — 9 kolom: Hasil SO · COM · Sheet Barang Masuk · Kiriman HO · Kiriman Supplier · Pembelian by Resto · Selisih · Saldo (opsional) · PO Menunggu (opsional); sel kosong (NaN → None) & sel teks (Tanggal/Satuan Besar/Rasio Satuan/Keterangan) tak disentuh.
- **TES `test_keterangan_selisih_v32358.py` BARU (41/0 — §A–§E murni pandas+openpyxl, §F Qt offscreen)**: §A unit 15 cek (aturan 1-4 · prioritas 1>3 & 2>3 · retur sumber negatif · BM −5 → 'Selisih' · desimal · guard S-20 ALL-NaN · NaN per-baris · input kosong · sumber teks/None defensif) · §B engine 6 cek (posisi COLUMNS indeks-12 kanan Rasio Satuan + nilai 10 skenario + REGRESI kolom numerik/BM NaN tetap NaN + guard ALL-NaN engine + teks persis user) · §C payload 3 cek (values indeks-12 == base · baris cocok KOSONG '' bukan '-' · defensif base lama '-') · §D analisa 3 cek (rows_keterangan SEJAJAR rows/rows_besar/rows_rasio 8 baris + kontrak rows 5-tuple utuh + urut |selisih| ↓ mergesort stabil) · §E export 11 cek (posisi tepat setelah 'Rasio Satuan' · nilai IDENTIK base · defensif '-' · PEMISAH RIBUAN openpyxl round-trip '#,##0;(#,##0)' bulat / '#,##0.0;(#,##0.0)' pecahan + Saldo & PO Menunggu ikut + teks tetap General + Tanggal tak tersentuh) · §F Qt offscreen 3 cek (_ANALISA_COLS 'Keterangan' antara 'Rasio Satuan' & 'KATEGORI' + render tabel UTAMA nilai EXPECT per baris + render ANALISA baris keterangan sejajar). Asersi 3 suite lama DIPERBARUI ke kontrak baru (perubahan yang diminta, bukan regresi): test_ui_redesign §13 (Kolom 17 → **18**, + "Keterangan" kanan "Rasio Satuan") & §17 (export + "Keterangan" setelah "Rasio Satuan") · test_rasio_satuan_v32343 G0 (+1 == "Keterangan", +2 == "KATEGORI") · test_rasio_presisi_v32344 E0 (paritas G0). Digerbangkan CI `release-windows.yml` (compileall + step regresi offscreen baru) + `run_tests.sh` + `ruff.toml` per-file-ignores.
- **ZERO REGRESSION**: kolom numerik/saldo/audit/satuan besar/rasio satuan/PO Menunggu/lookup_rasio TAK tersentuh · Tk view (COLUMNS-driven) tanpa perubahan kode · suite lama hijau penuh (ui_redesign 1824/0 · ui_qt · mock · calc_audit · perf_parity · engine_parity · satuan_besar · rasio_satuan · rasio_presisi · pilih_kemasan · filter_qt) · ruff = baseline (file baru 0 isu baru — per-file-ignores BLE001/S110 pola suite regresi lain).

## v3.23.57 — PEMILIHAN RASIO SATUAN PER BARIS: KEMASAN MENGIKUTI KUANTITAS TIAP BARIS (revisi satuan_besar.py)

Permintaan user (revisi fitur pemilihan rasio satuan — target `src/business/satuan_besar.py`, khususnya `_pilih_kemasan()` dan `build_satuan_besar_columns()`): *"Terapkan pemilihan kemasan berdasarkan kuantitas aktual setiap baris: urutkan rasio kemasan valid dari terbesar ke terkecil; pilih kemasan terbesar yang rasio-nya masih dapat dipenuhi minimal 1 kali oleh nilai absolut kuantitas; jika tidak cukup, coba rasio kemasan berikutnya yang lebih kecil; jika tidak ada kemasan yang dapat dipenuhi, tampilkan kuantitas dalam satuan terkecil; rasio konflik/tidak valid/nol/negatif/non-finite wajib dilewati; kuantitas negatif memakai nilai absolut untuk pemilihan tetapi tanda negatif dipertahankan pada hasil; sisa kuantitas tetap ditampilkan dalam satuan terkecil; kolom Rasio Satuan wajib menampilkan rasio kemasan yang benar-benar dipilih pada masing-masing baris, '-' jika tidak ada."*

- **`_pilih_kemasan()` — DAFTAR TERURUT, BUKAN SATU KEMASAN** (`src/business/satuan_besar.py`): dulu mengembalikan SATU kemasan rasio terbesar untuk dipakai SELURUH baris barang itu (⇒ 550 PCS ditampilkan utuh "550 PCS" meski PACK 100 tersedia); kini mengembalikan DAFTAR kemasan valid TERURUT rasio TERBESAR → TERKECIL. Filter kandidat TIDAK berubah persis: pasangan konflik v3.23.43 dibuang · rasio ≤ 1 (rasio 1 = satuan sama dgn dasar, bukan kemasan) / nol / negatif / NaN / inf / None / non-numerik dibuang · rasio antar barang tak tercampur (kunci (barang, satuan) peta per-barang) · urutan stabil utk rasio sama (urutan sisipan peta).
- **PEMILIHAN PER BARIS DI `_urai()` (v3.23.57 — inti revisi)**: sapu daftar dari TERBESAR → pakai kemasan PERTAMA yang rasionya masih dapat dipenuhi MINIMAL 1 KALI oleh |kuantitas| baris itu; tidak cukup → kemasan berikutnya yang lebih kecil; TIDAK ADA yang terpenuhi → kuantitas dalam satuan terkecil (sisa utuh satuan dasar). Contoh user (KARTON 1.000 · PACK 100 · PCS 1): **1.250 → 1 KARTON 250 PCS · 550 → 5 PACK 50 PCS · 75 → 75 PCS · -550 → -5 PACK 50 PCS**. Negatif: pemilihan memakai ABSOLUT, tanda minus tetap di depan hasil keseluruhan (kontrak lama utuh). Nol → "0 <dasar>"; NaN/None/non-finite → "-".
- **KUALIFIKASI == DEKOMPOSISI — SATU INTI `_urai_pack()` (tanpa duplikasi logika)**: blok dekomposisi yang DULU diduplikasi di `uraikan_ke_satuan_besar` + `_urai` diekstrak jadi INTI BERSAMA `(n_pack, sisa) = _urai_pack(a, rasio)` (⌊a/rasio+ε⌋ · pita ±ε·rasio dibaca 0 · sisa ~ kemasan penuh dinaikkan). Kriteria "terpenuhi ≥ 1 kali" memakai inti yang SAMA ⇒ kemasan dgn kuantitas DALAM pita toleransi rasio (mis. 999,9999995 utk KARTON 1.000) TETAP terpilih & tampil "1 KARTON" — TIDAK jatuh ke kemasan lebih kecil ("9 PACK …") — kualifikasi selalu konsisten dgn hasil; residu float lama utuh (1000,0000000001 → "1 KARTON").
- **KOLOM "Rasio Satuan" = KEMASAN TERPILIH BARIS ITU (task §8)**: `build_satuan_besar_columns` kini menghitung kemasan terpilih PER BARIS — nilai kolom bisa BEDA antar baris barang yang sama (1.250 → "1 KARTON = 1.000 PCS"; 550 → "1 PACK = 100 PCS"; 75 → "-"); nol/NaN → "-"; baris fallback (satuan ≠ dasar / tanpa peta / konflik total) tetap "-". Cache per (barang, satuan) DIPERTAHANKAN tapi kini hanya menyimpan VALIDASI + daftar kemasan — pilihan tidak pernah dibekukan (barang sama dgn kuantitas beda benar per baris — dikunci tes C3). Presisi rasio pecahan v3.23.44 utuh utk kemasan terpilih ("1 KARUNG = 500.000,004 GR"). Wrapper lama `build_satuan_besar_column` + API tunggal `uraikan_ke_satuan_besar` kontrak tak berubah (followup_narasi SATU sumber kebenaran tetap).
- **YANG TIDAK BERUBAH (ketentuan wajib task)**: kolom numerik asli (Selisih IN/Barang Masuk/IN/Saldo/Hasil SO/COM — angka & dtype float utuh, sort/analisa/export numerik tetap angka asli) · rumus stok/saldo/audit lain · `lookup_rasio()` first-win (konversi PO Menunggu — dikunci C2/C3 v32343 + E5) · guard konflik v3.23.43 (kemasan konflik dibuang, kemasan valid lain menang: 1.250 + KARTON konflik → "12 PACK 50 PCS") · audit satuan v3.23.42 (satuan baris ≠ dasar → fallback jujur nilai asli + satuan baris, "jangan mengarang") · toleransi floating `_EPS_REL` 1e-9 · format qty 1-desimal paritas `_fmt_num` + rasio presisi penuh v3.23.44 · kompatibilitas Tk (engine sama — suite ui_redesign 1824/0) & Qt (render tabel + Analisa + Export Excel string IDENTIK base).
- **TES `test_pilih_kemasan_v32357.py` BARU (48/0 — §A/§B/§C/§D murni pandas, §E Qt offscreen)**: §A `_pilih_kemasan` 7 cek (daftar terurut · konflik dibuang · konflik total [] · rasio kotor nol/neg/NaN/inf/None/teks dilewati · peta kosong · barang lain tak bocor · rasio sama urutan stabil) · §B `uraikan_ke_satuan_besar` 20 cek (SEMUA contoh user · kelipatan tepat dua tingkat · di bawah kemasan terkecil · negatif dua arah · nol/NaN · residu float pita toleransi 999,9999995 → "1 KARTON" BUKAN "9 PACK" · 999,5 → "9 PACK 99,5 PCS" · konflik sebagian/total · rasio kotor · presisi 500000,004 · audit satuan) · §C kolom 12 cek (dua kolom contoh user persis · rasio terpilih per baris · CACHE tak membekukan pilihan · nol/NaN/fallback → '-' · konflik terintegrasi · presisi penuh · wrapper identik · data kosong) · §D integrasi engine 6 cek (base per-baris + REGRESI numerik + analisa sejajar + export IDENTIK + filter ⧩ per nilai) · §E render Qt 3 cek (sel tabel "Rasio Satuan" BERBEDA per baris — bukti pemilihan per-baris tampil di UI). Ekspektasi 3 suite lama DIPERBARUI sesuai spesifikasi baru (perubahan perilaku yang diminta, bukan regresi): test_satuan_besar_v32342 (A5/B3/D2/E3: 800 → "66 LUSIN 8 GR" — KARTON tak terpenuhi, LUSIN tingkat berikutnya) · test_rasio_satuan_v32343 (D1/D2/D8/D9/F3/F6/F7/F9: 200 → "16 LUSIN 8 GR" + rasio per-baris + NaN/nol → '-') · test_rasio_presisi_v32344 (B3/B4/B6/B7/D1/D2/D5/D6: 25 → "2 LUSIN 1 GR" + rasio per-baris; baris KARUNG presisi penuh tetap). Digerbangkan CI `release-windows.yml` (compileall + step regresi baru offscreen) + `run_tests.sh` + `ruff.toml` per-file-ignores.
- **ZERO REGRESSION (baseline main pra-revisi dijalankan dulu — semua hijau)**: test_pilih_kemasan_v32357 **48/0** · test_satuan_besar_v32342 73/0 · test_rasio_satuan_v32343 52/0 · test_rasio_presisi_v32344 34/0 · test_followup_narasi_v32348/49 58/0+56/0 · test_ui_redesign **1824/0** · test_ui_qt 88/0 · test_mock ALL · test_calc_audit 71/0 · test_perf_parity 110/0 · test_engine_parity 23/0 · test_filter_sort_v32356 37/0 · test_naik_drastis_v32347 46/0 · test_deviasi_mode_rows_v32350 46/0 · test_deviasi_popup_po_menunggu_v32352 50/0 · test_deep_audit_v32355 21/0 · test_saldo_source_v32332 73/0 · test_followup_so_v32327/51 hijau · ruff **145 = baseline persis** (file baru 0 isu baru — per-file-ignores BLE001/S110 pola suite regresi lain) · py_compile/compileall bersih.

## v3.23.56 — URUTKAN PADA FILTER HEADER: OPSI A–Z / Z–A DI POPUP ⧩ SEMUA KOLOM

Permintaan user: *"Implementasikan fitur Urutkan pada Filter Header — tambahkan opsi Urutkan A–Z / Terkecil–Terbesar dan Urutkan Z–A / Terbesar–Terkecil langsung di menu dropdown filter setiap header kolom. Berlaku untuk seluruh kolom, termasuk tab Deviasi GR dan Deviasi PCS. Pastikan pengurutan angka, teks, tanggal, nilai kosong, dan kolom khusus tetap benar — jangan mengurutkan angka berdasarkan teks tampilannya. Fitur filter yang sudah ada tetap berjalan dan tidak boleh merusak sorting tombol toolbar. Ikuti pola arsitektur — jangan duplikasi logika sorting."*

- **DUA TOMBOL URUT DI POPUP ⧩ (`_HeaderFilterMenu`, `src/ui_qt/widgets.py`)** — "▲ Urutkan A–Z / Terkecil–Terbesar" + "▼ Urutkan Z–A / Terbesar–Terkecil" tampil di popup filter SETIAP kolom ber-funnel: **Deviasi GR · Deviasi PCS** · Rekap Selisih IN · Nominal ×3 sub-tab · Follow Up · Radar Anomali (parity Excel "Sort A to Z / Sort Z to A" di dalam dropdown AutoFilter). Tanpa perubahan centang, klik = urut instan kolom itu + indikator panah header + popup menutup.
- **JALUR SORT TUNGGAL — TANPA DUPLIKASI LOGIKA**: tombol memanggil `DataTable.sort_once` (primitif yang SAMA dipakai tombol ⇅ Urutkan + tombol analisa ▲▼) → `StockDataFrameModel.sort` numeric-aware: kolom numerik diurut **BERDASARKAN NILAI** (`pd.to_numeric`), string terformat Indonesia lewat parser `parse_num_id` ('1.234' = 1234 — BUKAN teks tampilan), teks case-insensitive, Tanggal kronologis via parser terdaftar (Rekap IN), kolom khusus ✓ (bool ☑/☐) & CEK (kunci `__cek_raw`) via registry model yang sama; nilai kosong SELALU di akhir (na_position last, dua arah); sort stabil (mergesort). Kontrak menu ⇅ toolbar TIDAK berubah (kolom baru ▼ dulu · kolom sama toggle · ✕ Tanpa Urutan pulihkan).
- **SORT + PERUBAHAN FILTER SEKALIGUS (parity Excel)**: bila ada centang belum-terapkan saat tombol urut diklik, seleksi DITERAPKAN dulu; antrean `set_pending_header_sort` dipasang SEBELUM apply supaya render PENGGANTI mengonsumsinya di ujung `set_dataframe` — render async (worker Deviasi/Rekap IN/Nominal-t1) MAUPUN sync (Radar/Follow Up/Nominal-t2,t3) sama-sama berakhir TERURUT sesuai pilihan user (dulu mustahil: set_dataframe me-reset indikator sort). Apply no-op (seleksi tak berubah) → antrean DILEPAS jujur (`clear_pending_header_sort`). Jalur sort LAIN tidak pernah mengisi antrean → perilaku ⇅/▲▼ & filter existing tak berubah. Pada Radar (default `sort_desc="Rasio"`), urut eksplisit user MENANG untuk render tersebut.
- **TABEL YANG MENGHARAMKAN SORT TETAP TERLINDUNGI**: API baru `DataTable.set_header_sort_allowed(False)` — Rincian PO memanggilnya (sorting flat memecah hierarki parent/anak; kontrak v3.23.25: tanpa tombol ⇅): popup ⧩ Rincian PO MENYEMBUNYIKAN kedua tombol. Pivot/Proses/Config tanpa funnel popup → tak terdampak. Aksi filter existing (Pilih Semua · Kosongkan · Hanya Ini · Selesai ✓ · Esc batal · klik-luar) tak tersentuh; `_apply` kini mengembalikan bool (dipakai popup) — semua pemanggil lama mengabaikan return (back-compat).
- **TES BARU `test_filter_sort_v32356.py` (37/0 — §A–§O offscreen)**: tombol + label PERSIS semua kolom Deviasi GR & PCS · urut naik/turun + indikator + popup tutup · ANGKA BERDASAR NILAI bukan teks tampilan (900 < 1.234 < 12.000) · teks casefold · nilai kosong selalu akhir dua arah · Tanggal kronologis (Rekap IN, termasuk penanda bulan-lalu '•') · ✓ desc = ☑ dulu · dirty+sort async Deviasi GR (filter diterapkan + data baru TERURUT) · dirty+sort sync Radar (urut user > default Rasio) · sort tanpa dirty TIDAK memanggil `_hf_apply` (spy) · tombol ⇅ toolbar tetap hidup pasca sort popup · GR↔PCS terisolasi · Rincian PO tombol tersembunyi + hierarki utuh · tabel kosong tombol mati · antrean no-op dilepas · unit konsumsi antrean `set_dataframe`. Digerbangkan CI `release-windows.yml` (compileall + step regresi offscreen baru) + `run_tests.sh` + `ruff.toml` per-file-ignores.
- **DEEP AUDIT: 2 BUG LATEN SORTING LAMA IKUT DIPERBAIKI (ditemukan suite baru; keduanya pelanggaran kontrak sort yang sudah dijanjikan sebelumnya):** (a) **`map_unique` crash senyap utk formatter pengembal TUPLE** (`src/pipeline/helpers.py`): `np.asarray` atas list-of-tuples menghasilkan MATRIKS 2-D → fancy-index `arr[codes]` ValueError → ditelan `model.sort` → sort kolom "Tanggal" Rekap Selisih IN (parser `_tgl_chrono_key` mengembalikan tuple) NO-OP SENYAP lewat SEMUA jalur (⇅ toolbar dan popup ⧩) sejak v3.23.40. FIX: pengisian element-wise (`np.empty`; `arr[:] = fmt_uniq`) — tuple tetap objek skalar; output skalar/bool BYTE-IDENTIK (bukti test_perf_parity §6 110/0). (b) **nilai kosong DI DEPAN saat DESC text-sort** (`src/ui_qt/models.py` jalur fallback teks): `astype(str)` mengubah None/NaN jadi string `'none'`/`'nan'` → `na_position="last"` tak pernah berlaku → urut turun menempatkan baris kosong PALING ATAS. FIX: mask `col.isna()` dikembalikan jadi NaN pada sort key (hanya bila ada null) — parity jalur numerik; janji "nilai kosong selalu di akhir (dua arah)" kini benar juga utk kolom teks.
- **ZERO REGRESSION**: baseline `run_tests.sh` + suite baru hijau · ruff = baseline (file baru 0 isu baru) · py_compile bersih.

## v3.23.55 — DEEP AUDIT & BUG FIX: KONSISTENSI POPUP SHARED + TEKS VALIDASI NARASI + DEAD CODE

Permintaan user: *"Deep audit dan bug fix kerjakan dan validasi dan push to github"* — audit menyeluruh atas seluruh codebase (pipeline · business engines · UI Qt · fitur terbaru v3.23.48–53), perbaiki bug ditemukan, validasi zero regression, push ke GitHub. (Rebase: digabung di atas v3.23.54 — tombol Tambah ke Follow Up popup Nominal, PR #43 yang merge BERSAMAAN; kedua fitur berdampingan pada popup shared — tombol Follow Up v3.23.54 + peta PO Menunggu v3.23.55 — tanpa saling menimpa.)

- **HASIL AUDIT: 3 temuan (F1 bug integrasi P1 · F2 teks kontradiktif P2 · F3 dead code P3) — seluruh area lain HIJAU.** Audit 3 arah: (1) statik — ruff rule-set bug-detector (B/F/E9/PLE/PLW) + dead_code_scan + review PLW2901 loop-overwrite (semua idiom normalisasi loop-var yang disengaja, bukan bug) + pola anti-bug klasik (mutable default · except-pass bisu di pipeline — semua guard terdokumentasi); (2) review manual menyeluruh fitur TERBARU yang paling mungkin berbug — followup_narasi (8 kondisi + window bulan + satuan besar) · satuan_besar (uraikan/rasio presisi) · auto-resolve v3.23.27/51 · PO Menunggu v3.23.52 (helper + popup rows + plumbing ctx) · drill-down Nominal v3.23.53 (metadata `__barang/__satuan/__resto` ↔ baris 1:1 `sub`, kolom `__` auto-hidden DataTable, baris TOTAL tanpa metadata) · export narasi (presence-blanking + closing key) · config kartu narasi (dirty tracking + atomic write); (3) interaksi LINTAS-FITUR — menemukan F1.
- **F1 (P1) — BARIS INFO PO MENUNGGU MUNCUL-HILANG TERGANTUNG JALUR BUKA POPUP (gap integrasi v3.23.52↔v3.23.53)**: popup Detail Deviasi adalah SATU dialog yang DI-CACHE di window utama (`win._dev_popup`) dan dipakai ulang lintas tab — tapi v3.23.52 hanya mewajibkan tab Deviasi GR/PCS meneruskan `po_menunggu_map`, lalu v3.23.53 (PR #42) menambah entry point BARU (drill-down popup per-resto Nominal → double-click barang) yang membuka dialog yang SAMA tanpa meneruskan peta. Akibat: pasangan ber-PO 'Menunggu diproses' melihat baris info "Status Saat Ini ⏳ Menunggu: PO.xxx" saat popup dibuka dari tab Deviasi GR/PCS, TAPI baris itu HILANG saat dialog yang sama dibuka dari drill-down Nominal (dan Saldo Minus · Follow Up · Radar) — informasi muncul-hilang "acak" di mata user. **FIX**: SEMUA entry point produksi kini meneruskan `po_menunggu_map` dari `ctx` (drill-down Nominal `_on_double_nominal_pair` + Saldo Minus `_on_double_minus` + Follow Up `_on_double` + Radar `_on_double`) — konten pasangan IDENTIK dari entry point mana pun dialog dibuka. Mekanisme identifikasi TETAP satu (v3.23.52: delegasi `extract_po_pending` + `_po_menunggu_pairs` — tak ada mekanisme baru); baris info tetap baris "Status Saat Ini" (keadaan TERKINI — jujur juga untuk snapshot follow up ber-anchor tanggal lama); pasangan tanpa PO menunggu / peta kosong / pemanggil tanpa ctx → tampilan PERSIS seperti sebelumnya (rule v3.23.52 tak berubah; default fungsi `po_menunggu_map=None` tetap — jalur Tk + test lama tak tersentuh; dikunci tes B1/C4/C5 v32355 + C5 v32352).
- **F2 (P2) — TOOLTIP & PESAN VALIDASI TEMPLATE NARASI KONTRADIKTIF**: tooltip field template di kartu config "Narasi Export Follow Up" bilang *"Kosong → pakai default bawaan"* PADAHAL `validate_narasi_teks` (kontrak test v3.23.49 B21) MENOLAK template kosong saat "💾 Terapkan & Simpan" → user yang mengosongkan field (mengikuti tooltip) ditolak dengan pesan. **FIX dua sisi supaya konsisten**: tooltip kini jujur — *"Template kosong DITOLAK saat simpan — pakai tombol '↺ Kembalikan Default' utk memakai teks bawaan"*; pesan validasi yang kacau *"kosongkan tombol 'Kembalikan Default'"* diperbaiki jadi *"gunakan tombol '↺ Kembalikan Default'"*. Perilaku validasi sendiri TIDAK berubah (kontrak B21 tetap — dikunci tes A2c/A2b v32355).
- **F3 (P3) — DEAD CODE `CHECK_COL` DIHAPUS**: `src/ui_qt/models.py` mengekspor `CHECK_COL = "✓"` yang tak pernah dibaca modul/pemanggil mana pun sejak intro v3.22.0 (tools/dead_code_scan: occ=1 — hanya definisinya sendiri; kolom ✓ direferensikan via string literal di view). Konstanta dihapus (komentar penanda ditinggalkan); 5 kandidat dead-code lain terverifikasi BUKAN dead (method `itemAt`/`expandingDirections`/`hasHeightForWidth`/`heightForWidth` = Qt virtual override yang dipanggil framework via vtable; `_TAB_ORDER_LABEL` = konstanta harness audit tools).
- **TES BARU `test_deep_audit_v32355.py` (21/0 — §A/§B murni pandas+AST tanpa display, §C Qt offscreen)**: §A struktur 8 cek (AST: SEMUA call `show_deviasi_popup_qt` di 4 file view produksi membawa keyword `po_menunggu_map` — invarian F1 terkunci permanen terhadap refactor/entry-point baru · pesan validasi 'gunakan tombol' · template sah tetap lolos · `CHECK_COL` hilang · tooltip konsisten + frasa menyesatkan lama hilang) · §B kontrak `build_popup_rows` 6 cek (default None → tanpa baris info · peta end-to-end `po_menunggu_nomor_map` dengan drift ejaan resto/barang tetap cocok → baris info + nomor PO IN tgl 5 tak tersentuh · peta pasangan lain tak bocor) · §C E2E Qt offscreen 7 cek (set_dataset produksi → drill-down Nominal popup SHARED berisi baris info — jalur PERSIS klik user yang dulu hilang · Saldo Minus ikut · peta kosong pasca set_dataset baru → popup identik lama · rec tanpa metadata (baris TOTAL) tak membuka popup). Digerbangkan CI `release-windows.yml` (compileall + step regresi baru offscreen) + `run_tests.sh`.
- **ZERO REGRESSION**: baseline penuh `run_tests.sh` di main pra-fix **FINAL EXIT 0** (ui_redesign 1824/0 · mock ALL · calc_audit 71/0 · perf_parity 110/0 · ui_qt 83/0 · engine_parity 24/0 · seluruh suite hijau) diulang pasca-fix + suite baru 21/0 · ruff **= baseline** (file baru 0 isu — per-file-ignores BLE001/S110 pola suite regresi lain) · py_compile bersih.

## v3.23.54 — NOMINAL DEVIASI: TOMBOL TAMBAH KE FOLLOW UP PADA POPUP MUTASI

Permintaan user: popup mutasi barang yang dibuka dari **Nominal Deviasi** perlu memiliki tombol Follow Up seperti alur pemantauan di Deviasi GR/PCS.

- **TOMBOL TAMBAH KE FOLLOW UP** (`src/ui_qt/views/deviasi_view.py` + `src/ui_qt/views/nominal_view.py`): popup mutasi yang dibuka dari baris barang Nominal menampilkan tombol **＋ Tambah ke Follow Up**. Tombol disembunyikan pada pemanggilan popup GR/PCS biasa agar perilaku lama tidak berubah.
- **SATU STORE DAN SNAPSHOT KANONIS**: item disimpan ke `ctx.followup_store` yang sama dengan kolom centang Deviasi GR/PCS. Snapshot dibangun melalui `DeviasiEngine._compute_pivot` + `_prepare_rows`, dengan H, mode saldo, data harga/konversi, detail IN, dan data bulan lalu dari konteks aktif. Fingerprint stabil dan pencocokan pasangan barang–resto–satuan digunakan untuk mencegah duplikat, termasuk entri lama/impor yang cocok.
- **AMAN UNTUK GUI DAN LIFECYCLE**: penyiapan snapshot berjalan di `FunctionWorker`, tombol menampilkan status memuat/berhasil/gagal, hasil worker diabaikan bila popup atau dataset sudah berubah, dan worker ikut ditunggu pada proses penutupan aplikasi.
- **LOGIKA HITUNG TIDAK DIUBAH**: rumus nominal, pivot deviasi, mutasi per tanggal, dan perilaku tabel Deviasi GR/PCS tidak diubah.
- **REGRESI UI QT**: §G1b memastikan popup GR/PCS tidak menampilkan tombol Nominal-only; §G2d–§G2g menguji tombol aktif, penambahan ke store bersama, status berhasil, serta deteksi duplikat.

## v3.23.53 — NOMINAL DEVIASI: DRILL-DOWN POPUP MUTASI BARANG

Permintaan user: pada tab **Nominal Deviasi**, setelah membuka popup rincian per resto, pengguna ingin dapat membuka popup lanjutan seperti pada tab **Deviasi GR/PCS** untuk melihat mutasi barang.

- **DOUBLE-CLICK BARANG DI POPUP PER RESTO** (`src/ui_qt/views/nominal_view.py`): tabel rincian per resto kini menghubungkan signal `double_clicked` ke handler drill-down baru. Handler memanggil `show_deviasi_popup_qt` yang sama dengan tab Deviasi GR/PCS, sehingga tampilan mutasi per tanggal dan perhitungan detail berasal dari satu implementasi yang sudah ada.
- **IDENTITAS PASANGAN TIDAK DIPARSE DARI LABEL**: metadata tersembunyi `__barang`, `__satuan`, dan `__resto` dibawa dari `_pairs_df` ke tabel popup. Ini menjaga nama barang yang mengandung tanda kurung tetap utuh dan memastikan drill-down memakai satuan yang benar. Kolom metadata otomatis tersembunyi oleh `DataTable`.
- **BARIS TOTAL TIDAK MEMBUKA DETAIL**: metadata untuk baris TOTAL dikosongkan dan handler berhenti bila identitas barang/resto tidak tersedia.
- **LOGIKA LAIN TIDAK DIUBAH**: agregasi nominal, total, perbandingan bulan lalu, filter, tab Tanpa Harga, dan tab Saldo Sistem Minus tetap menggunakan alur sebelumnya. Popup mutasi menggunakan dataset aktif, TANGGAL H, peta saldo sistem, serta mode saldo sistem yang sama seperti konteks Nominal.
- **REGRESI UI QT**: seksi §G2 pada `test_ui_qt.py` memeriksa kesiapan pasangan nominal, metadata tersembunyi, dan alur double-click hingga popup detail per tanggal berisi baris.

## v3.23.52 — PO MENUNGGU DI POPUP DEVIASI GR/PCS: BARIS INFO "STATUS SAAT INI" PADA KOLOM NOMOR PO (task POPUP-PO)

Permintaan user (POPUP-PO): *"tambahkan nomor Purchase Order (PO) yang masih berstatus **Menunggu diproses** dari sumber Rincian PO 32.43 ke kolom **Nomor PO** pada popup Detail Deviasi GR dan Deviasi PCS. Saat ini kolom Nomor PO pada popup hanya menampilkan nomor PO yang ditemukan dari transaksi IN (4.IN) pada data Append1. Padahal aplikasi sebenarnya sudah memiliki mekanisme identifikasi PO Menunggu pada tab Rekap Selisih IN. Saya ingin informasi PO Menunggu tersebut juga dapat dilihat ketika user membuka popup Detail Deviasi GR maupun PCS"* — implementasi WAJIB memakai mekanisme yang sudah ada (bukan mekanisme identifikasi baru), nomor PO dari IN tidak boleh hilang/berubah, dan PO Menunggu tidak boleh dianggap transaksi penerimaan bertanggal.

- **SATU MEKANISME DGN REKAP SELISIH IN (bukan mekanisme baru)** — helper pipeline `fn_audit.po_menunggu_nomor_map(po_pending_df, konversi=None)` → `{(resto, barang): [nomor PO, ...]}`: ekstraksi status (`extract_po_pending` — `Status Pesanan Pembelian = 'Menunggu diproses'`, case/whitespace-insensitive) + pasangan (`_po_menunggu_pairs` — resto dari `Cabang PO` via `resto_from_cabang_po`, kunci KANONIK `norm_nama_resto_key` × `norm_nama_barang_key` = fungsi yang sama dipakai audit) sepenuhnya DELEGASI — drift ejaan/kapitalisasi/spasi/format Cabang-PO (`'1370.MLGPAR'` vs `'B.1001.MLGPAR'` vs `'MLGPAR'`) tetap cocok dua sisi; nomor DEDUP (multi line-item satu PO → sekali) + TERURUT; `konversi` TIDAK memengaruhi daftar nomor (peta konversi hanya menyentuh qty/label); None/frame-kosong/kolom-hilang → `{}`. Filter status & sumber data Rincian PO 32.43 TIDAK berubah (rule #5) — `po_pending_df` yang sama dipakai `build_audit_from_app` kedua varian.
- **PENERUSAN DATA (pipeline → popup, TANPA baca ulang 32.43 saat popup dibuka)** — `run_pipeline` menambah `audit_result["po_menunggu_map"]` (dihitung SEKALI dari `po_pending_df` hasil `extract_po_pending`) → `AppContext.set_dataset` mengekstrak ke `ctx.po_menunggu_map` (audit_result lama tanpa key → `{}` — backwards-compat) → `data_ready` → `DeviasiViewQt._on_data_ready_now` meneruskan `po_menunggu_map=ctx.po_menunggu_map` ke `load_data` → `engine.po_menunggu_map` → `_on_double_click` → `show_deviasi_popup_qt(..., po_menunggu_map=...)` → `build_popup_rows`. Identitas objek dataset (load_data per data_ready) menjamin popup selalu memakai peta run TERBARU — peta run sebelumnya tak pernah nyangkut (dikunci tes C2b/C6). Kedua tab 📦 GR & 🧩 PCS = satu `DeviasiViewQt` (satuan_mode beda) — satu wiring menjangkau keduanya, tanpa kebocoran data lintas GR/PCS.
- **TAMPILAN — baris info "Status Saat Ini"** (bukan kolom baru; jaga ringkas): pasangan punya PO Menunggu → `build_popup_rows` menambah SATU baris paling bawah: Tanggal = `Status Saat Ini`, kolom Nomor PO = `⏳ Menunggu: PO.xxx, PO.yyy` (dedup + terurut — defensif di lookup juga; semua nomor tampil, rule #7), semua kolom lain KOSONG. PO Menunggu = keadaan TERKINI (bukan transaksi bertanggal, rule #2) → nomornya TIDAK PERNAH masuk sel Nomor PO baris tanggal mana pun — kolom Nomor PO baris 4.IN tetap MURNI dari transaksi IN (rule #1 — dikunci tes B1/B3/B10: sel tanggal tak memuat nomor menunggu; baris info satu-satunya tempatnya). Baris info TIDAK menyentuh agregasi numerik per satuan (semua kolom numerik kosong — GR/PCS satuan-scoped tetap terpisah, rule #9 — dikunci B12: frame tanggal GR & PCS IDENTIK byte-for-byte dgn/tanpa peta). Tanpa PO Menunggu / peta kosong / pasangan tak ada / popup data kosong → output PERSIS perilaku lama (frame `.equals` IDENTIK — dikunci B1/B5/B13; empty-state dialog tak berubah wujud); `attrs` footer popup (`avg_days`/`avg_h`) tetap ter-ekspos pada frame bersama baris info (concat tak melestarikan attrs → dipasang setelah sisipan — dikunci B14). Param baru `po_menunggu_map` di AKHIR signature `build_popup_rows`/`show_deviasi_popup_qt`/`load_data` — pemanggil lama (popup Tk, nominal/followup/radar Qt, test lama) TAK TERSENTUH (rule #10 — dikunci B15/C5).
- **TES BARU `test_deviasi_popup_po_menunggu_v32352.py` (50/0 — §A/§B murni pandas, §C Qt offscreen)**: §A helper 11 cek (status filter · dedup multi line-item · pasangan terisolasi · None/kolom-hilang → {} · idempoten frame pra-terfilter · konversi tak mengubah nomor · nomor = proyeksi persis `_po_menunggu_pairs`) · §B popup 30 cek SEMUA skenario tabel task (PO IN saja tetap tampil · PO Menunggu saja tampil · keduanya dgn penanda beda · beberapa PO dedup+terurut · tanpa Menunggu popup IDENTIK · kapitalisasi beda cocok · format Cabang PO beda cocok · resto beda tak tertukar · barang beda tak tertukar · status lain tak tampil · PO-IN beda tanggal tak salah dianggap transaksi IN · popup GR benar · popup PCS benar · agregasi GR/PCS tak tercampur) · §C plumbing 9 cek (AppContext.set_dataset ekstrak + kompatibel · data_ready → load_data → engine ber-peta · pipeline diperbarui → peta TERBARU · E2E double-click GR: dialog TABEL berisi baris info · E2E PCS · pemanggil lama tanpa peta · run tanpa PO → peta lama tak nyangkut). Digerbangkan CI `release-windows.yml` (compileall + step regresi baru QT_QPA_PLATFORM=offscreen) + `run_tests.sh`.
- **ZERO REGRESSION**: suite baru 50/0 · test_ui_redesign **1824/0** (pemanggil popup Tk tak tersentuh) · test_ui_qt 80/0 (§G popup Qt jalur lama utuh) · test_mock ALL PASS · engine_parity 23/0 · calc_audit 71/0 (audit PO Menunggu kedua varian tak berubah) · naik_drastis_v32347 46/0 · deviasi_mode_rows_v32350 46/0 · followup_so_v32327 36/0 · followup_so_new_v32351 34/0 · followup_narasi_v32348/49 58/0+56/0 · satuan_besar 73/0 · saldo_source 73/0 · dbs_kategori 25/0 · deep_audit_v32329/46 ✓/78-0 · kategori_stale ✓ · worker_inflight ✓ · filter_qt 39/0 · filter_actions 27/0 · filter_check_hl 49/0 · filter_column_deep 55/0 · filter_order 26/0 · find_v32331 42/0 · setup_nominal 25/0 · sort_find 41/0 · ux_deep 93/0 · funnel 87/0 · header_ux 34/0 · ui_layout 24/0 · zoom_fit 38/0 · uiux_audit 21/0 · perf_parity 110/0 · rasio_satuan/presisi ✓ · ruff **144 = baseline persis** (file baru 0 isu — per-file-ignores BLE001/S110 harness pola suite regresi lain) · py_compile/compileall bersih.

## v3.23.51 — AUTO-SELESAI FOLLOW UP: ROUTE "SO BARU SETELAH JENDELA" (task FU-DONE-2)

Permintaan user (FU-DONE-2): *"pada tab follow up gak bisa detect kaalu follow up nya sudah selesai? selesai dalam arti misal nilai saldo so pada folder deviasi weekly berbeda itu sudah bisa dianggap selesai. kerjakan dan cari ide dan push to repo stock monitoring"* — permintaan yang SAMA dengan v3.23.27 muncul LAGI: route "SALDO SO BERBEDA" v3.23.27 sudah ada tapi TIDAK PERNAH terpicu di alur nyata user. Audit menemukan AKAR CELAHNYA.

- **AKAR CELAH — route v3.23.27 hanya membandingkan tanggal YANG SAMA di jendela H-2..H+2**: snapshot dicentang saat H = tepi data (kolom T±1/T±2 umumnya kosong), lalu rekap Deviasi Weekly MENUMPUK file mingguan — hitung mingguan BARU datang di tanggal SETELAH jendela (h+3 dst; mis. flag h=15, re-count minggu berikutnya tgl 22) dan tanggal LAMA tidak pernah direvisi. Akibat: (a) route v3.23.27 diam (tidak ada perubahan nilai di tanggal 13..15), (b) jalur 3 diam (baris 3.DEVIASI tgl 15 masih ≠ 0 — deviasi HISTORIS tak hilang dari append1), (c) jalur 4 diam (h=15 masih tercakup) → baris **MENUNGGU selamanya** padahal resto sudah re-stock-opname. Semua jalur lama memang benar — yang hilang adalah deteksi "data sudah bergerak maju melewati tanggal flag".
- **ROUTE BARU "SO BARU SETELAH JENDELA" di `auto_resolve_pending`** (pasangan DEVIASI GR/PCS + RADAR ber-status MENUNGGU; LAPORAN-COM/KOMPARASI/IMPORT tetap eksklusif): ada baris **1.SO** pasangan di revisi pada tanggal **d ≥ h+3** (SETELAH jendela snapshot) dengan nilai **BERBEDA** dari **anchor = snapshot `so`** (kolom T — nilai saldo SO yang user LIHAT saat mencentang) → **SELESAI**, alasan `"saldo SO rekap Deviasi Weekly berbeda dari snapshot (SO baru tgl 22 50→98; …)"` — semua tanggal berbeda terdaftar ascending, PIC "AUTO" + Cek FU `AUTO-DONE (…)` + kolom kerja Selisih/Selisih Deviasi tetap informatif. Semantik persis permintaan user: saldo SO terbaru di folder berbeda dari saldo saat dicentang = tindak lanjut sudah dijawar resto → kondisi lama SELESAI (sisa anomali = kondisi BARU — centang ulang bila mau dipantau lagi; **deviasi revisi masih ≠ 0 pun tetap SELESAI** — preseden v3.23.27). Saldo baru **SAMA** dengan anchor → BUKAN "berbeda" → jalur lama APA ADANYA (re-count konfirmasi nilai sama = kondisi flag masih berlaku → tetap MENUNGGU).
- **KEAMANAN BASIS (pelajaran Bug 1 v3.11.59 + filler-0 pivot)** — anchor = `so` kolom T, BUKAN so_p1/so_p2 (bisa **0-artifisial** pivot untuk tanggal tanpa data → pembanding palsu "0→N") dan BUKAN Sistem (bisa ber-basis 42.17 di mode "4217"). Skip jujur (bukan "berbeda"): `so` absen/`""`/tak ter-parse (RADAR tak tercatat — nilai lama tak diketahui) · `h` None · tanggal **penutupan bulan lalu (negatif)** — kronologis LEBIH TUA dari flag, tidak dihitung sebagai SO baru · tanggal DALAM jendela H±2 = domain route v3.23.27 · epsilon **1e-6** (parity BASIS KONSISTEN). Anchor 0 sah (pasangan saldo-only / SO-0 asli): SO baru ≠ 0 → "berbeda" (saldo MUNCUL dari 0/tak-tercatat — semantik didokumentasikan + dikunci tes §7).
- **URUTAN ALASAN 5 → 6 → 3/4 (zero-regression by construction)** — route baru diletakkan SETELAH route v3.23.27 (perubahan tanggal-yang-sama lebih spesifik: jendela dulu, baru setelah-jendela) dan SEBELUM jalur 3/4 (parity keluarga alasan berbasis nilai SO; penting: cabang jalur 3 `dev≠0 → continue` TIDAK boleh menelan deteksi — kasus inti user justru dev lama masih ≠ 0). Baris tanpa SO baru setelah jendela → seluruh jalur lama 1/2/3/4 UTUH persis (dikunci §4/§8/§11/§16).
- **BATAS ROLLOVER BULAN (konservatif, terdokumentasi)** — flag di akhir bulan (h=30) lalu data bulan baru datang (tanggal 1..3 ≤ h+2 secara ANGKA) → route baru sengaja DIAM: tak ada sinyal aman untuk membedakan "tanggal bulan-baru" dari "hitung lama sebelum jendela" pada level pasangan (risiko false-selesai — pelajaran saldo-only) → resolusi tetap lewat jalur 2/4 (pasangan tanpa baris deviasi / seluruh deviasi 0) atau manual. Dikunci tes §16 supaya keluhan lanjutan langsung ketemu jawabannya.
- **TES BARU `test_followup_so_new_v32351.py` (34/0, murni pandas — pola test_followup_so_v32327)**: §0 kontrak (anchor `so`+`h` ∈ SNAPSHOT_FIELDS; `_SO_WINDOW_FIELDS` v3.23.27 utuh) · §1 core alur mingguan user (flag h=15 tepi data, SO baru tgl 22 = 98 ≠ anchor 50, dev(15) masih −50 → SELESAI + alasan PERSIS + info PIC/Selisih/Selisih Deviasi) · §2 multi-tanggal ascending · §3 kontrol saldo SAMA → MENUNGGU · §4 saldo sama + dev==0 + basis konsisten → jalur LAMA 3 tanpa "SO baru" · §5 tepi jendela (h+3 terpicu; h+2 + so_p2 "" = skip-jujur v3.23.27; urutan alasan 5→6 saat keduanya ada; T+1 murni) · §6 anchor skip jujur (""/tak-parse/RADAR numerik TERPICU) · §7 anchor 0 "0→98" · §8 h None → jalur 4 apa adanya · §9 penutupan −30 dikecualikan · §10 epsilon 1e-6/2e-6 (render `:g` parity §6 v32327) · §11 zero-regression jalur 1/2/4 · §12 kolom kerja FU (dev revisi berubah → Selisih/Selisih Deviasi ikut; H tanpa baris deviasi → None jujur) · §13 idempoten + persist followup_resolved.json + listener · §14 asal eksklusif · §15 snapshot pra-v3.9.6 (route baru hidup — cukup `so`+`h`) · §16 batas rollover bulan konservatif. Digerbangkan CI `release-windows.yml` (compileall + step regresi baru) + `run_tests.sh`.
- **FIXTURE §91 test_ui_redesign DIADAPTSI** (pola v3.23.27): snapshot GULA PASIR h 25 → **30** + `so` diambil dari 1.SO@30 revisi — mock SO ada di SEMUA tanggal 1..30, jadi dengan h=25 tanggal 28..30 (setelah jendela) dianggap "SO baru" oleh route baru padahal sudah ada saat flag → auto-done palsu. h=30: jendela 28..30 utuh di revisi (route 5 silent), tak ada tanggal > 32 (route 6 silent), dev(30) = SO(30)−SA(30) = 2+hash%5 ∈ 2..6 ≠ 0 DETERMINISTIK di SEMUA PYTHONHASHSEED → semantik asli §91-D1/D4 terjaga (GULA dev masih ≠ 0 → MENUNGGU). fp91a/§91-E1 (AYAM SO@25 direvisi 80→10) tetap resolve lewat route v3.23.27 — asersi nilai Selisih tak tersentuh.
- **HYGIENE TES — E6 `test_followup_narasi_v32349` anti hard-pin** (pola preseden v3.11.57 test_ui_redesign §1: "dulunya hard-pin APP_VERSION — stale, selalu gagal tiap bump"): cek E6 yang mem-pin `APP_VERSION == "3.23.49"` (lagi-lagi basi setelah 2 bump) diganti cek KONSISTENSI live — versi aktif HARUS = entri teratas CHANGELOG.md (bump tanpa changelog → gagal; bump dengan changelog → selalu hijau). Suite kini 56/0; tak ada lagi pin versi hard-code hidup di mana pun test_*.py (disapu).
- **ZERO REGRESSION**: suite baru 34/0 · followup_so_v32327 **36/0** (jalur 1/2/3/4 + route jendela persis — tanpa SO baru setelah jendela di semua fixture lama) · naik_drastis_v32347 46/0 · engine_parity 23/0 · calc_audit 71/0 · followup_narasi_v32348 58/0 · followup_narasi_v32349 56/0 · kategori_stale_v32341 25/0 · worker_inflight_v32341 39/0 · deviasi_mode_rows_v32350 46/0 · perf_parity 110/0 · test_ui_redesign **1824/0** (§91 20/20 hijau — GULA h=30 deterministik) · test_ui_qt 80/0 · ruff **144 = baseline persis** (file baru 0 isu — per-file-ignores BLE001 harness pola v32327) · py_compile/compileall bersih. Log Qt/Tk pasca-pipeline tak berubah (alasan baru sekeluarga "saldo SO berbeda" — header log sudah mencakup).

## v3.23.50 — AUDIT DAFTAR BARANG TAB DEVIASI GR/PCS: NAMA BARANG BUKAN DARI DBS KATEGORI + MODE PIVOT/42.17 TIDAK MENGUBAH DAFTAR BARANG (task AUDIT-MODE)

Pertanyaan user (AUDIT-MODE): "nama barang pada tab deviasi gr dan deviasi pcs itu berdasarkan apa? berdasarkan dbs kategori atau bukan? terus kalau mode pivot gimana? soalnya aku cek kalau mode pivot ada barang di dbs kategori itu gak muncul pada tab deviasi gr dan deviasi pcs. tapi aku belum coba yang mode 42.17 sih coba cek dulu misal ada temuan perbaiki" — user mengamati barang yang ada di DBS Kategori tidak muncul saat mode SALDO SISTEM = Pivot, dan meminta verifikasi mode 42.17 + perbaikan bila ada temuan. Alur wajib audit → temuan → test → zero regression.

- **HASIL AUDIT: TIDAK ADA BUG — perilaku BENAR & terverifikasi data sintetis** (probe engine dua mode, lalu dikunci permanen jadi gerbang). Dua fakta yang menjawab pertanyaan: (1) **Nama barang tab 📦/🧩 = pasangan (Nama Barang × Resto × Satuan) DATA PIPELINE** — rekap SO `1. DEVIASI WEEKLY` (1.SO/2.SALDO AKHIR/9.ACR di jendela H±2), saldo awal 42.17 folder `6.1` (pasangan saldo-only tetap tampil — fix v3.9.32), kiriman 4.IN & barang keluar jendela H±2, DIBATASI resto ber-rekap (fokus resto v3.9.18). Master `21. DBS Kategori` hanya mensuplai kolom KATEGORI + AKTIF/NON (merge append1 LANGKAH 5) + isi combobox filter — master TIDAK PERNAH menambah baris. (2) **Mode SALDO SISTEM "42.17" vs "Pivot" hanya mengganti SUMBER NILAI kolom Sistem** (override file folder `6. 42.17` vs running-stock pivot; Deviasi/Nominal/Rank/CEK ikut nilai) — **DAFTAR BARANG IDENTIK di kedua mode**; barang yang tidak muncul di mode Pivot PASTI juga tidak muncul di mode 42.17 (pengamatan user bukan efek mode — penyebabnya kelas data/scope/filter di bawah).
- **PENYEBAB barang "ada di DBS Kategori" tak muncul (KEDUA mode — didokumentasikan supaya keluhan berulang langsung ketemu jawabannya):** (a) pasangan tanpa baris data bulan berjalan (tidak di-SO, tanpa kiriman, tanpa saldo 42.17); (b) resto tanpa rekap di folder `1. DEVIASI WEEKLY` (fokus resto v3.9.18 — by design permintaan user); (c) kiriman di LUAR jendela H±2 tanpa rekap/saldo; (d) saldo awal 42.17 terbuang whitelist `KategoriBarang4217` (nama barang tercetak di log "4217 whitelist terbuang"); (e) filter UI aktif (KATEGORI/AKTIF-NON/CEK/⧩/★ Resto Highlight).
- **TES BARU `test_deviasi_mode_rows_v32350.py` (46/0, murni pandas — pola harness test_naik_drastis_v32347)** — jawaban audit DIKUNCI jadi gerbang regresi: §A paritas row-set antar mode (pivot df + `_prepare_rows` items/row_snaps + kolom non-Sistem identik; barang yang kelak membuat mode mengubah DAFTAR BARIS otomatis GAGAL di sini) · §B DBS Kategori bukan sumber baris (barang master-only absen kedua mode; kategori/aktif tersuplai utk baris tampil; barang tanpa entri master tetap tampil kategori '-') · §C saldo-only 42.17 tampil kedua mode + Sistem per mode (override vs saldo t=1) · §D fokus resto kedua mode · §E semantik Sistem per mode (override 42.17; running-stock H; keep-zero 0.0; fallback tak-di-peta; Deviasi ikut mode) · §F jendela H±2 (IN dalam window tampil; luar window absen) · §G label "Tanpa Sistem" hanya hidup mode 42.17 (baris tetap ada di pivot) · §H ganti mode = invalidasi SharedPivotCache (clear → recompute mode baru; put epoch basi DITOLAK — worker in-flight tak bisa menaruh pivot mode lama kembali) · §I peta kosong → kedua mode identik + tanpa tuduhan "Tanpa Sistem".
- **DOKUMENTASI README**: baris tab 📦/🧩 kini menyebut sumber baris + efek combobox SALDO SISTEM; seksi baru **"FAQ: Daftar Barang Tab 📦 Deviasi GR / 🧩 Deviasi PCS"** menjawab 3 pertanyaan (berdasarkan apa / mode pivot-42.17 gimana / kenapa barang DBS Kategori tidak muncul + langkah cek penyebab).
- **ZERO REGRESSION**: suite v32350 BARU 46/0 · naik_drastis_v32347 46/0 · engine_parity 23/0 · calc_audit 71/0 · followup_narasi_v32348 ✓ · followup_narasi_v32349 ✓ · kategori_stale_v32341 ✓ · worker_inflight_v32341 ✓ · ruff **144 = baseline persis** (file baru 0 isu) · py_compile bersih.

## v3.23.49 — NARASI CERDAS 3 LANJUTAN: WINDOW BULAN INI (TGL 1..H) + ANGKA SATUAN BESAR (REKAP SELISIH IN) + KARTU UI CONFIG (task NARASI-2)

Permintaan user (NARASI-2): (1) "ini tampilkan di ui config dong biar aku bisa edit dari situ" — key `FollowUpNarasi` kini bisa diedit LANGSUNG dari tab ⚙️ Config, tidak hanya lewat config.json. (2) "pada kolom export follow up keterangan nya tidak perlu hitung pada bulan lalu hanya perlu hitung di bulan ini dari tgl 1 sampai tanggal H" — narasi menganalisa HANYA bulan berjalan; bukti keluhan: "Hasil SO tgl 30 lalu meningkat tanpa ada kiriman (0 → 10.478; +10.478); Hasil SO tgl 26 lalu turun drastis tanpa ada mutasi keluar (11.889 → 5.650)" — kedua anomali itu terjadi di BULAN LALU dan tidak seharusnya diceritakan. (3) "angka nya bisa gak dikonversi dulu pakai satuan dari rekap selisih in ke satuan besar? misal 0 -> 10 karton gitu atau 10 karton 5 pack" — angka narasi pakai format satuan besar. Alur wajib audit → fix → test → zero regression.

- **WINDOW BULAN INI SAJA (tgl 1..H)** — `followup_narasi.analisis()`: jendela `keys_le_h` + `devkeys` kini DIFILTER `t >= 1.0` (kunci penutupan bulan lalu −25..−31 DIKELUARKAN). Seluruh deteksi (naik tanpa kiriman · turun tanpa keluaran · turun drastis · deviasi berubah arah · lompatan · muncul tanpa sistem · SO tidak diinput · deviasi konstan · sufiks berlanjut) hanya membandingkan pasangan tanggal DI DALAM bulan berjalan s.d. H; perubahan yang MELOMPAT batas bulan (saldo penutupan "31•" → SO tgl awal bulan) TIDAK dinarasikan (ceritanya bulan lalu, bukan bulan ini — permintaan eksplisit user). Pasangan dengan baris 1.SO HANYA bulan lalu → jendela kosong → TANPA narasi (jujur — cerita bulan ini tak bisa diceritakan dari data bulan lalu); `global_max_so` (acuan C7) memang sudah positif-saja sejak v3.23.48. Kolom tanggal export bulan lalu ("31•") TETAP tampil — presence-blanking/heading TIDAK tersentuh (hanya NARASI yang membatasi jendela hitungan).
- **ANGKA SATUAN BESAR** (user: "pakai satuan dari rekap selisih in ke satuan besar") — seluruh placeholder kuantitas (`{so}` `{so_lama}` `{so_baru}` `{delta}` `{dev}` `{dev_lalu}` `{dev_baru}` `{dev_delta}`) diformat "N KEMASAN sisa DASAR" memakai SATU sumber kebenaran `satuan_besar.uraikan_ke_satuan_besar` — IDENTIK per angka dgn kolom "Selisih IN (Satuan Besar)" tab 📤 Rekap Selisih IN (rasio HANYA dari data 42.05/32.24; kemasan TERBESAR valid; pasangan konflik rasio dibuang; audit satuan baris == satuan dasar). Contoh hasil: "0 GR → 10 KARTON 478 GR; +10 KARTON 478 GR" (kasus user 0 → 10.478, kemasan KARTON=1.000 GR); sisa 0 → "10 KARTON" saja; nilai < 1 kemasan → "478 GR". Konversi tak terverifikasi (barang tanpa peta / satuan baris ≠ dasar / tanpa kemasan) → fallback JUJUR fungsi itu (nilai asli + satuan yang diketahui — tidak pernah mengarang); snapshot satuan "" (KOMPARASI/IMPORT) → angka polos. Pengiriman peta: `export_xlsx` param `konversi_map` (SEDAH ADA sejak v3.23.14 utk Nominal — kedua UI sudah meneruskannya) kini diteruskan ke `NarasiExportContext(konversi_map=…)`; `None`/`{}` → angka polos gaya ID — back-compat pemanggil lama/test lama PERSIS v3.23.48. Helper baru `_fmt_qty_satuan/_fmt_dev_satuan/_fmt_delta_satuan` (negatif → kurung; NaN → "0"; "kekurangan 10 KARTON 478 GR"; "+10 KARTON 478 GR") — helper polos lama tetap hidup (dipakai resolve/fallback + test §I v32348).
- **KARTU UI CONFIG "Narasi Export Follow Up"** (Qt produksi, `ConfigViewQt`) — user: "biar aku bisa edit dari situ": (a) checkbox AKTIF (aktif=false → Keterangan kembali label CEK; presence-blanking tetap jalan); (b) 5 ambang spin (turun_pct % · rasio Δ deviasi · min Δ deviasi · min pola stabil · maks kondisi/baris) dgn tooltip penjelasan; (c) 9 template teks per kondisi (QLineEdit + placeholder-toltip daftar placeholder yang tersedia + contoh angka satuan besar); (d) tombol **💾 Terapkan & Simpan** — VALIDASI `validate_narasi_teks` (NARASI_PLACEHOLDER = satu sumber kebenaran: placeholder tak dikenal / kurung kurawal tak seimbang / template kosong → DITOLAK dgn pesan jelas SEBELUM menyimpan — template rusak tak lagi menunggu fallback senyap saat export) → atomic write config.json key `FollowUpNarasi` (pola resto highlight) → **LIVE-APPLY** `ctx.config.FollowUpNarasi` in-memory → export follow up BERIKUTNYA langsung memakai teks baru TANPA restart/re-run pipeline; (e) tombol **↺ Kembalikan Default** — isi ulang form nilai bawaan (non-destruktif — tetap harus menekan Terapkan & Simpan); (f) `_load_current` memakai `resolve_narasi_cfg` (VALIDATE-THEN-APPLY pola v3.23.45 §C: nilai buruk config.json tampil sbg nilai EFEKTIF default, form tak pernah setengah-terisi) — user mengedit config.json manual lalu ↻ Reload Config melihat nilai baru; (g) seluruh field ikut DIRTY-TRACKING Reload Config (pola resto_hl — pengeditan sebelum Terapkan & Simpan dikonfirmasi; baseline per-komponen `base["narasi"]` pola v3.23.46 P2 supaya apply narasi tidak menyapu dirty field lain).
- **KONTRAK/BACK-COMP** — `NarasiExportContext(konversi_map=None)` param BARU opsional; `analisis()` tanda tangan/tidak berubah; `export_xlsx` kontrak kolom TIDAK berubah (narasi tetap di DALAM Keterangan setelah label CEK); `_cek_from_export` roundtrip impor TIDAK tersentuh; `validate_narasi_teks` + `NARASI_PLACEHOLDER` diekspor modul (dipakai UI config + test); seluruh key config lama tetap jalan (resolve merge default).
- **TES BARU `test_followup_narasi_v32349.py`** (pandas + openpyxl + seksi Qt offscreen — bootstrap vendor glvnd pola test_deep_audit_v32346): §A WINDOW BULAN INI (anomali "tgl 30 lalu"/"tgl 26 lalu" persis bukti user → TIDAK dinarasikan; naik dlm bulan ini tetap terpicu; pasangan hanya-bulan-lalu → tanpa narasi; deviasi_konstan hanya run bulan ini; h=None fallback tetap bulan ini; C6/C7 hanya tanggal bulan ini) · §B ANGKA SATUAN BESAR (user case 0→10.478 & 11.889→5.650 dgn KARTON=1.000 → "10 KARTON 478 GR"/"11 KARTON 889 GR"; sisa 0; < 1 kemasan; tanpa kmap → polos; satuan mismatch → fallback; satuan ""; dev/delta satuan besar; konflik rasio dibuang) · §C EXPORT INTEGRATION (export_xlsx + konversi_map → Keterangan memuat satuan besar; tanpa kmap → angka polos back-compat; window bulan ini end-to-end) · §D KARTU UI CONFIG (offscreen: load config → form; edit → dirty; apply → config.json tersimpan + LIVE-APPLY ctx.config; template rusak → DITOLAK + form tidak tersimpan; Kembalikan Default; baseline per-komponen tak menyapu dirty lain). Digerbangkan CI `release-windows.yml` + `run_tests.sh` (pola FIX-F v3.23.36). ZERO REGRESSION: test_followup_narasi_v32348 (58/0) · naik_drastis_v32347 · satuan_besar_v32342 · rasio_satuan_v32343 · rasio_presisi_v32344 · followup_so_v32327 · test_ui_qt · deep_audit_v32346 (§H dirty) TETAP HIJAU. ruff = baseline.

## v3.23.48 — NARASI CERDAS EXPORT FOLLOW UP: 8 KONDISI + TEKS CUSTOM VIA CONFIG + ISTILAH "KIRIMAN" + PRESENCE-BLANKING TANGGAL (task NARASI-1)

Permintaan user (NARASI-1): kolom Keterangan Export Follow Up tidak hanya label CEK, tetapi langsung menjelaskan barang yang perlu diperiksa, TANGGAL anomali PERTAMA, pola perubahan stok, tindakan pengecekan, dan seberapa penting ditindaklanjuti; contoh kunci user: SO stabil 225 tgl 3–11 (deviasi loss 75) → tgl 12 tiba-tiba 500 tanpa kedatangan → "Hasil SO tgl 12 meningkat tanpa ada kedatangan" (tanggal 12 = tanggal kejadian, BUKAN 14 — 13–14 hanya pola berlanjut); tanggal kosong (15/16) diabaikan, bukan dianggap stok nol; pertanyaan lanjutan: kondisi apa saja selain kasus tersebut + BISA custom kata-kata per kondisi di config + istilah "IN" diganti "KIRIMAN". Alur wajib audit → fix → test → zero regression; lapisan analisis DI ATAS data follow-up yang ada — perhitungan Deviasi/Nominal/mekanisme centang/auto-selesai TIDAK diubah.

- **MODULE BARU `src/business/followup_narasi.py` — 8 KONDISI NARASI** (urut prioritas, maks `max_kondisi` default 2 per baris): (1) `naik_tanpa_kiriman` — SO naik vs SO terekam sebelumnya TANPA baris 4.IN sama sekali di sela dua tanggal (kasus user; kenaikan berapa pun; generalisasi sela-gap dari syarat "tanpa 4.IN H & H-1" v3.23.47); (2) `turun_tanpa_keluaran` — SO turun > `turun_pct`% (default 50) TANPA mutasi keluar (ACR/BARANG KELUAR) di sela — stok lenyap tanpa jejak; (3) `turun_drastis` — turun melampaui ambang DENGAN mutasi keluar tercatat; (4) `deviasi_berubah_arah` — deviasi berubah tanda kekurangan↔surplus (mirror "Berubah Arah" analisa); (5) `deviasi_lompatan` — change-point generik |Δdeviasi| > max(rasio×|dev sebelumnya|, absolut); (6) `muncul_tanpa_sistem` — stok fisik tercatat > 0 tetapi saldo sistem (2.SALDO AKHIR) 0 & kolom Sistem baris kosong/0 (mirror "Tanpa Sistem"); (7) `so_tidak_diinput` — SO pasangan terekam lalu berhenti SEBELUM tanggal acuan (H snapshot / tanggal SO global terbesar); (8) `deviasi_konstan` — (informatif) deviasi identik ≠ 0 ≥ `stabil_min` (default 3) tanggal — "kemungkinan selisih tetap" (bukti user: (75) stabil tgl 3–11). SUFIKS `lanjut`: "pola masih berlanjut hingga tgl X" — tanggal PERTAMA kejadian tetap yang dilaporkan (kontrak user), tanggal terakhir hanya catatan berlanjut. SUPPRESION sebab-gejala: `naik_tanpa_kiriman` meniadakan `deviasi_berubah_arah`/`deviasi_lompatan` di tanggal sama; `turun_tanpa_keluaran` meniadakan `turun_drastis` (lebih spesifik menang).
- **SUMBER DATA JUJUR**: agregat append1 per (pasangan × SATUAN × tanggal — baris 1.SO / 2.SALDO AKHIR / 3.DEVIASI / 4.IN / 8.BARANG KELUAR / 9.ACR; kunci pasangan ternormalisasi mirror `_agg_map` v3.11.59 FIX BUG 2; SATUAN apa-adanya mirror kunci engine v3.13.1) — BUKAN nilai snapshot (snapshot `so_p1/so_p2` salinan pivot fill-0 = tanggal tanpa baris tampil PALSU 0). **TANGGAL TANPA BARIS 1.SO ≠ NILAI 0** — baris ADA bernilai 0 tetap data sah (mirror presence-guard `_so_h_rec/_so_m1_rec` v3.23.47); seri tanggal = baris yang benar-benar terekam (gap dilewati, sela-gap diperiksa kiriman/mutasinya); deviasi seri = baris 3.DEVIASI bila ada, fallback dihitung SO−SA per tanggal terekam. **Barang datang HANYA berbasis 4.IN** (bukan 5.BARANG MASUK/ACR — mirror basis Naik Drastis v3.23.47); 5.BARANG MASUK bukan sumber deteksi. GR & PCS INDEPENDEN per kunci satuan — 4.IN satuan GR tak menutup narasi satuan PCS; snapshot satuan "" (KOMPARASI/IMPORT) → agregat lintas satuan pasangan; pasangan tanpa baris 1.SO sama sekali → tanpa narasi (tak bisa dianalisa — jujur). Penutupan bulan lalu (kunci negatif −25..−31) ikut seri; label tanggal "31 lalu".
- **ISTILAH "KIRIMAN" + TEKS CUSTOM VIA CONFIG** (user: "istilah in ganti pakai istilah kiriman" + "bisa gak aku custom kata kata nya di config untuk setiap kondisi"): seluruh teks default memakai "kiriman" (bukan "IN"/"4.IN") + "mutasi keluar" utk pengeluaran; key config.json **`FollowUpNarasi`** `{"aktif": bool, "ambang": {turun_pct 50, dev_delta_ratio 0.5, dev_delta_abs 1, stabil_min 3, max_kondisi 2}, "teks": {kondisi: template}}` — template per kondisi dengan placeholder `{tgl} {tgl_awal} {tgl_akhir} {tgl_h} {so} {so_lama} {so_baru} {delta} {dev} {dev_lalu} {dev_baru} {dev_delta}`; `config.py` memuat block (validasi ramah pola audit 61-a F1 — config lama tanpa key tetap jalan default); **config.json membawa template default utk diedit langsung user**; validasi detail + merge default = `resolve_narasi_cfg` (satu sumber kebenaran); template user rusak (placeholder tak dikenal) → fallback template default + log (export TIDAK crash); `aktif: false` → narasi OFF, Keterangan kembali label saja. Format nilai placeholder: kuantitas gaya ID minus kurung "(25)"; delta bertanda "+275/-275"; deviasi BERARAH kata "kekurangan 75"/"surplus 200" (kalimat narasi lebih terbaca daripada "(75) → 200").
- **INTEGRASI `export_xlsx` (back-compat penuh)**: param opsional `append1_df` + `narasi_cfg` (konteks analisis dibangun SEKALI per export — 6 groupby subset satu kali, bukan per baris; gagal membangun → kedua fitur OFF senyap + log, export tak boleh gagal karenanya); Keterangan = `"<label CEK> — <narasi>"` (label tetap DI DEPAN — filter mental terjaga); label "-" → narasi saja; TANPA `append1_df` → output identik perilaku lama (jalur pra-pipeline/pemanggil lama/test lama). **PRESENCE-BLANKING kolom tanggal H-2..H+2 export**: tanggal tanpa baris 1.SO pasangan×satuan → sel KOSONG (bukti export user kolom 15/16 tampil "0" padahal tanggal tanpa data); baris ADA bernilai 0 tetap tampil 0; pemetaan kunci kalender mirror `_day_key` engine (raw==0 → kunci penutupan; `so_m2` H==1 artifisial `np.zeros` → sel kosong); pasangan tanpa 1.SO sama sekali (IMPORT lama) tak di-blank (tak bisa diverifikasi — jujur); fitur INDEPENDEN dari `aktif` (kejujuran data ≠ narasi) — selalu ON selama append1 tersedia.
- **ROUNDTRIP IMPOR BERSIH + IDEMPOTEN**: `_cek_from_export` memotong segmen narasi pada pemisah `" — "` (em-dash ber-spasi — label kanonik/segmen "Analisa:" TIDAK pernah memuat urutan itu) → cek hasil impor == label ASLI → fingerprint md5 9-field (ikut field cek) stabil; file export lama tanpa narasi tak memuat " — " → perilaku identik. `_soft` key dedup impor: kolom tanggal memakai sel kosong ≡ 0 (`""`/`"-"` → `"0"`) — tanpa ini, presence-blanking membuat impor export-sendiri menambah DUPLIKAT (kontrak idempoten v3.12.2 patah; terbukti repro sebelum fix: 1 row → 2 rows); RADAR snapshot `""` (tanggal tak tercatat) kini juga sebanding dgn sel 0 lama; `_norm_num`/`row_fingerprint` TIDAK tersentuh (identitas semua baris lama stabil).
- **WIRING DUA UI (produksi Qt + legacy Tk)**: `followup_view.py` Qt `_on_export` meneruskan `ctx.append1_df` + `ctx.config.FollowUpNarasi`; `src/ui/followup_view.py` Tk `_on_export` meneruskan `get_data()` (append1) + `load_narasi_block()` (baca ringan config.json langsung — view Tk tidak memegang objek Config; file hilang/rusak → default); `get_data` tak tersedia (suite test lama) → None → perilaku lama. Tabel UI Keterangan TIDAK berubah (kolom export = lapisan analisis terpisah — perubahan seminimal mungkin); asal DEVIASI/RADAR/KOMPARASI/IMPORT semua data-driven ikut narasi.
- **TES BARU `test_followup_narasi_v32348.py`** (murni pandas + openpyxl — tanpa display; store di-isolasi via patch `_BASE` pola test_followup_so_v32327): §A kontrak module/config (NARASI_KONDISI urutan, DEFAULT_TEKS ber-"kiriman" & tanpa token "4.IN", resolve_narasi_cfg merge/validasi/aktif, load_narasi_block robust) · §B kasus user PERSIS (SO 225 tgl 3–11 → 500 tgl 12–14 tanpa 4.IN; narasi "tgl 12" BUKAN tgl 14; konstan (75) tgl 3–11; lanjut hingga tgl 14; 4.IN di sela menutup; 5.BARANG MASUK tidak menutup) · §C presence-blanking export (kolom H+1/H+2 tanpa baris → sel kosong; baris ADA bernilai 0 → 0; so_m2 H==1 → kosong; pasangan tanpa 1.SO → tak di-blank; baris tanpa h → tak tersentuh) · §D back-compat (export TANPA append1_df: Keterangan label saja + kolom 15/16 = 0 persis perilaku lama; frame kosong/kolom kontrak absen → fitur OFF senyap) · §E roundtrip impor (cek kembali label murni; impor 2× idempoten; snapshot asal TIDAK ternoda narasi) · §F custom config (template user diterapkan; placeholder terisi; template rusak → fallback default; aktif:false → label saja) · §G GR/PCS kunci satuan (GR & PCS independen; snapshot satuan "" → lintas satuan) · §H kondisi lain (turun drastis ± keluaran + ambang custom; berubah arah; lompatan; muncul tanpa sistem; SO tidak diinput vs global; konstan < stabil_min tak terpicu; max_kondisi) · §I helper format (_fmt_qty/_fmt_dev/_tgl/plateau).

## v3.23.47 — NAIK DRASTIS 3-SYARAT + HAPUS TOTAL ANALISA COM TINGGI/RENDAH (task REVISE-1, 46/0 baru · ui_redesign 1824/0 · 28 gerbang 1322/0/6skip)

Permintaan user (REVISE-1): (1) ganti SELURUH syarat lama label CEK "Naik Drastis" — syarat baru: SO H > SO H-1 (kenaikan berapa pun, hapus ambang 50%), TIDAK ada transaksi 4.IN tanggal H, TIDAK ada transaksi 4.IN tanggal H-1; pastikan SO H dan H-1 benar-benar memiliki data tercatat (jangan anggap data SO tak tersedia sebagai nol); gunakan data 4.IN (bukan 5.BARANG MASUK/ACR/sumber penerimaan lain); pertahankan nama label; jangan ubah logika Turun Drastis/Beda Tanggal/analisa CEK lain; jangan hapus konfigurasi ambang Drastis global (masih dipakai Turun Drastis); perubahan seminimal mungkin + audit dampak GR & PCS + pastikan tanpa regresi. (2) Hapus juga analisa COM Tinggi atau COM Rendah pada kolom CEK. Alur wajib audit → fix → test → zero regression.

- **REVISI TOTAL "NAIK DRASTIS" — TIGA SYARAT KONJUNGSI** (`src/business/deviasi_engine.py`): syarat lama v3.11.7 `so_m1 > 0 & so_h > so_m1 + 50%·so_m1` (ikut ambang Drastis sejak v3.11.56) DIGANTI `cond_naik = _so_h_rec & _so_m1_rec & (so_h > so_m1) & (in_h == 0) & (in_m1 == 0)`. (a) **SO H > SO H-1 — kenaikan BERAPA PUN**: ambang kenaikan 50% dihapus untuk sisi naik; `_drastis_cut`/`drastis_pct` TETAP dipakai "Turun Drastis" (konfigurasi ambang global TIDAK dihapus — kontrak user); mengubah ambang Drastis kini TIDAK lagi memengaruhi Naik (naik bebas ambang, teruji §G3 di ambang 50 & 90). (b) **TIDAK ada 4.IN tanggal H** (`in_h == 0`) dan (c) **TIDAK ada 4.IN tanggal H-1** (`in_m1 == 0` — kolom "In_H-1" tabel): sumber penerimaan yang diperiksa HANYA **4.IN** — 5.BARANG MASUK/9.ACR/8.BARANG KELUAR TIDAK menutup label (teruji §B2/§B3/§C2); nilai berbasis mutasi = konvensi `cond_hilang` (baris 4.IN terekam NILAI 0 = tak ada barang datang → kenaikan tetap tak terjelaskan → label tetap, teruji §B4/§C3); H=1 → file bulan berjalan tak memuat 4.IN hari terakhir bulan lalu → syarat (c) terpenuhi apa adanya. **GUARD DATA** (user: "jangan menganggap data SO yang tidak tersedia sebagai nilai nol"): `_so_h_rec` (existing) DAN `_so_m1_rec` (BARU — presence baris 1.SO pasangan di kunci kalender H-1; H=1 → kunci PENUTUPAN bulan lalu `_closing_key` = rekaman SO hari terakhir bulan lalu; kunci SATUAN apa-adanya + subset baris 1.SO saja, pola perf v3.23.4) — pivot fill-0 BUKAN data: SO H tak direkam → tanpa label (§D1); SO H-1 tak direkam → tanpa label (§D2/§E2); **SO H-1 TERCATAT 0 + SO H > 0 tetap kenaikan sah → ber-label** (§D3 — guard lama `so_m1 > 0` tak bisa membedakan "tercatat 0" dari "tak direkam"); kenaikan dari minus ke nol/minus juga terdeteksi (§D4/§A6). Presence PER-PASANGAN di H=1 (§E3). Label "Naik Drastis" dipertahankan (urutan prioritas & `_CEK_CHECK_LABELS` utuh — §H5).
- **AUDIT DAMPAK GR & PCS** (`src/business/deviasi_engine.py`): kondisi dievaluasi PER BARIS PIVOT (pasangan × SATUAN) — GR & PCS independen: 4.IN satuan GR menutup label GR saja, satuan PCS tetap berlabel bila syaratnya terpenuhi (§F3); pasangan dua-satuan: GR naik terekam + PCS sibling tanpa rekaman SO → GR ber-label, PCS tidak (§F1); kedua satuan naik → keduanya berlabel (§F2); jalur render per-tab `_prepare_rows` membawa CEK satuan masing-masing (§F4). Engine murni pandas — Tk & Qt berbagi SATU definisi method (identitas diuji test_engine_parity §1), kedua UI otomatis konsisten.
- **LOGIKA LAIN TIDAK TERSENTUH** (terverifikasi §G/§H + 28 gerbang): "Turun Drastis" + varian "(SO Tidak Diinput)" tetap pakai ambang `drastis_pct` (§G1/G2 — konfigurasi global hidup); "Hilang dari Pencatatan" utuh & tak ikut Naik (§G5); Beda Tanggal cabang-1 sheet utuh (§H1); Hitung Manual bergabung ' · ' dengan Naik saat keduanya terpicu (§H2); ACR to BOM & BOM 0 utuh (§H3); Promix 04 tetap prioritas pertama + segmen Naik ikut gabung (§H4); footer 'CEK n' menghitung label kanonik (§H6); analisa lalu→kini/Beda dari Resto Lain/Potensi PO/Shift Deviasi/Tanpa Sistem/Saldo 42.17 tak tersentuh.
- **HAPUS TOTAL ANALISA "COM TINGGI/RENDAH"** (`src/business/deviasi_engine.py`, `src/business/cek_filter_base.py`, `src/business/deviasi_popup_rows.py`, `src/ui/deviasi_popup.py`, `src/ui/deviasi_view.py`, `src/ui/app.py`, `src/ui/cek_filter.py`, `src/ui_qt/views/deviasi_view.py`, `src/ui_qt/views/process_view.py`, `src/ui_qt/state.py`): segmen CEK "COM Tinggi (+x)"/"COM Rendah (−x)" (d(t)=COM−ACR vs median jendela 1..H−1, era v3.11.7/8/12) tidak lagi dihitung — data yang DULU memicu kini TANPA segmen COM (§I2); opsi filter CEK "COM Tinggi"/"COM Rendah" keluar dari `_CEK_FILTER_LABELS` (21 → 19 label — dead option tanpa sumber data); warna sel `com_tinggi_cells`/`com_rendah_cells` (payload engine + tag cell Tk `com_tinggi_cell`/`com_rendah_cell` + fg-bold Qt) + tag baris `cek_com_tinggi`/`cek_com_rendah` + entri `CEK_LABEL_COLORS` + legend chip "COM Tinggi/Rendah · ambang% dr median" DIHAPUS; spinbox **"AMBANG COM ±"** DIHAPUS dari kartu Filter tab Deviasi GR/PCS (Tk + Qt) DAN kartu pra-pipeline tab Proses (Tk + Qt) + SELURUH wiring-nya (Tk: `com_state` param `DeviasiView` + `com_ambang`/`_com_var`/`_com_state` + `_on_com_ambang_change`/`_on_shared_com_changed` + app `_shared_com`/`_pre_com_var`/`_on_pre_com_change`/`_on_pre_focusout("com")`/subscribe-listener; Qt: `ctx.shared_com` + `_spin_com` + `_on_com_change`/`_on_shared_com_changed`/`_on_pre_com_sync` + bridge state "com" + `DeviasiEngine.com_ambang`); footer popup "d(H) X vs median Y (selisih Z)" (bukti label, v3.13.0) DIHAPUS dari popup Tk & Qt — rata-rata "rata-rata tgl 1–H−1: N hari valid" + kolom Avg COM/Avg ACR TETAP (§I5); `_com_d_median` (bisnis popup_rows + salinan lokal popup Tk) dihapus (attrs `med_d`/`d_h` tak diekspos).
- **MODUL PUSTAKA DIPERTAHANKAN (bukan analisa)**: `src/business/com_analisa.py` (matriks + `com_gap_map` dua arah — pustaka murni teruj frozen `test_perf_parity` §9 + §92-A/§93-A/§96-A; tetap hidup TANPA konsumen engine/view, §I1) + `shared_state.SharedComAmbang`/`load_com_ambang`/`save_com_ambang` (pustaka settings — key `com_ambang_pct` lama di file settings user diabaikan aman, §I7) + shim `src/ui/com_analisa.py`; data mentah COM TIDAK tersentuh: kolom popup COM/ACR/Avg COM/Avg ACR, metric `6.PEMAKAIAN (COM)` tab Pivot, komputasi COM di laporan — semuanya tetap (bukan analisa tinggi/rendah). `cek_label_hit` tetap generik (back-compat string lama, §I6).
- **TES BARU** (`test_naik_drastis_v32347.py`, **46/0**, DIGERBANGKAN CI — murni pandas tanpa display, harness minimal `Eng(DeviasiEngineMixin)`): §A dasar 3 syarat + kenaikan berapa pun (+0,5% pun berlabel; sama/turun tak berlabel; naik dari minus terdeteksi) · §B syarat (2) 4.IN H — 5.BM/ACR/BK/IN-di-H-2 tak menutup; 4.IN 0 tetap label · §C syarat (3) 4.IN H-1 — 5.BM tak menutup; kedua hari ada IN → tanpa label · §D guard presence — fill-0 ≠ data; SO H-1 tercatat 0 tetap label · §E H=1 penutupan bulan lalu per-pasangan · §F audit GR/PCS kunci satuan + per-tab · §G Turun Drastis + ambang global hidup; naik BEBAS ambang; varian norec; Hilang utuh · §H analisa CEK lain tanpa regresi + prioritas + footer CEK n · §I COM dihapus total + pustaka tetap hidup.
- **PENYESUAIAN TEST LAMA sesuai kontrak baru** (`test_ui_redesign.py` → **1824/0**, 2× run; `test_mock.py` ALL PASS): seksi ekspektasi COM/Naik disesuaikan perilaku baru — §6/§92-B1/§92-B5/§93-B1/§93-B3 (segmen COM kini ""), §92-C1 diperluas 5 varian (IN di H → tanpa label; tanpa IN H & H-1 → label; IN hanya di H-1 → tanpa label; kenaikan +10% di bawah ambang lama → label; SO H-1 tercatat 0 → label), §96-B rewrite (spinbox/attr COM dihapus dari view — persistensi diuji via pustaka shared_state), §115 (domain filter 21 → 19 label), §38/§94-D (kenaikan sub-ambang lama kini berlabel "Naik Drastis"); SEMUA perubahan asersi terbukti 100% dijelaskan oleh revisi — tanpa real-bug tersembunyi.
- **ZERO REGRESSION** (28 gerbang, tiap suite 2× run): **naik_drastis_v32347 46/0 (BARU)** · ui_redesign 1824/0 · mock ✓ · calc_audit 71/0 · perf_parity 110/0 · ui_qt 80/0 · ui_layout 24/0 · zoom_fit 38/0 · header_ux 34/0 · filter_column_deep 55/0+1skip · funnel_click 87/0 · uiux_audit 21/0 · filter_check_hl 49/0 · followup_so 36/0 · dbs_kategori 25/0 · deep_audit_v32329 49/0+1skip · filter_order 26/0+2skip · find_v32331 42/0 · saldo_source 73/0 · engine_parity 23/0 · filter_actions 27/0 · setup_nominal 25/0 · sort_find 41/0 · filter_qt 39/0+2skip · deep_audit_v32346 78/0 · kategori_stale 25/0 · worker_inflight 39/0 · satuan_besar 73/0 · rasio_satuan 52/0 · rasio_presisi 34/0 — total **1322 PASS · 0 FAIL · 6 SKIP** · ruff **143 = baseline persis** (nol isu baru) · py_compile bersih — versi 3.23.47 == CHANGELOG teratas == README ×2 (root + aplikasi).

## v3.23.46 — DEEP AUDIT FIX: 23 fix terverifikasi (audit 3 arah: widgets/models · views · app/business) — salin baris display ber-separator · ✓roles popup tak lompat balik · resto baseline dirty · re-attach flags · closeEvent anti-zombie · deleteLater menu/dialog · pivot preserve/busy · urutan kategori · Excel WinError 5 · LogTap lock · cap find lintas-tick (task RELEASE-1, 78/0)

Permintaan user (RELEASE-1 — finalisasi v3.23.46 "DEEP AUDIT FIX"): audit menyeluruh 3 arah (widgets/models · views · app/business) atas basis kode pasca-v3.23.45 menemukan 23 cacat terverifikasi — alur wajib audit → fix → test → zero regression; larangan ubah logika bisnis & hapus fitur lama. Temuan utama: (P1) "Salin Semua Baris Tampil" pada tabel ber-separator grup salah-petakan (baris kosong di posisi separator + isi bergeser + baris ekor terpotong senyap); (P2) toggle ✓ memicu lompat-balik kelas P1 v3.23.45 saat pencarian aktif, Terapkan & Simpan resto menyapu baseline dirty field lain, re-attach popup Find kehilangan window flags (popup tertanam permanen), closeEvent meninggalkan dialog layar penuh yatim (proses zombie); (P3) bocoran QMenu/dialog/tooltip/popup CEK, seleksi pivot hilang saat repopulate + race read-write pandas kategori manual, pesan kunci Excel Windows tak dikenali, _LogTap tak thread-safe, ✓Berubah mencoret baris folder hilang; + BONUS AUDIT: cap 5000 match per-tabel Find basi sejak v3.23.31 (baseline dihitung ulang per tick — tak pernah aktif lintas-tick).

- **P1 — SALIN BARIS TAMPIL ITERASI BARIS DISPLAY** (`src/ui_qt/widgets.py`): "Salin Semua Baris Tampil" / Ctrl+C-tanpa-seleksi kini iterasi BARIS DISPLAY `model.rowCount()` melewati baris separator — dulu `range(len(df))` memakai jumlah baris SUMBER sbg rentang display: pada tabel ber-separator grup (rowCount = len(df) + jumlah separator) `text_at` salah-petakan (baris kosong di posisi separator, isi bergeser) + baris EKOR terpotong senyap (sampai jumlah-grup−1 baris hilang dari clipboard). Sinyal `copied` kini JUJUR terhadap cap 20000 (`min(len(rows), 20000)` — dulu melaporkan jumlah penuh walau hanya 20000 yang benar-benar tersalin; parity di kedua jalur copy).
- **P2 — TOGGLE ✓ SAAT PENCARIAN AKTIF TAK LOMPAT BALIK** (`src/ui_qt/models.py`, `src/ui_qt/widgets.py`): toggle ✓ (`setData`/`set_check_state`) kini emit `dataChanged` dgn `roles=[CheckStateRole, BackgroundRole]` (hanya state+warna baris yang berubah) + `_FIND_VISUAL_ROLES` += `CheckStateRole` — centang ✓ baris lain SAAT PENCARIAN AKTIF tak lagi rescan → `_show_current` → `setCurrentIndex`+`scrollTo` KEMBALI ke anchor terakhir (kelas "lompat balik" P1 v3.23.45); kolom ✓ mustahil bisa-dicari (`text_at` sel check selalu "" → hasil pencarian tak pernah berubah oleh toggle — rescan hanya merugikan). Filter tetap KETAT: `dataChanged` TANPA roles (konvensi Qt semua-role, kompatibel emitter lama) / berisi `DisplayRole` → tetap rescan.
- **P2 — TERAPKAN & SIMPAN RESTO: HANYA KOMPONEN resto_hl BASELINE DIRTY** (`src/ui_qt/views/config_view.py`): dulu sukses Terapkan & Simpan resto memanggil `_snapshot_form_clean()` yang memotret SELURUH form — edit belum-disimpan di field LAIN (RootPath/folder deviasi/jumlah/mode saldo SO/file saldo) ikut ter-snapshot "bersih" → Reload Config membuangnya SENYAP tanpa konfirmasi (mengalahkan dialog P4 v3.23.45 utk 5/6 field). Kini HANYA `base["resto_hl"]` baseline yang diperbarui — field lain tetap dirty, Reload tetap konfirmasi; baseline belum terbentuk (pra `_load_current`) → tak dibentuk snapshot penuh di sini.
- **P2 — RE-ATTACH POPUP FIND PERTAHANKAN WINDOW FLAGS** (`src/ui_qt/widgets.py`): `setParent` SATU-ARGUMEN ME-RESET window flags (perilaku Qt) → popup Tool|Frameless (kontrak `__init__`) berubah jadi widget CHILD polos: tertanam & terpotong dalam jendela utama PERMANEN utk tabel itu (reuse berikutnya skip setParent — rusak tak bisa dipulihkan tanpa ini). Re-attach kini membawa flag `Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint` EKSPLISIT setiap kali.
- **P2 — closeEvent ANTI-ZOMBIE** (`src/ui_qt/app.py`): dulu menutup app dgn dialog layar penuh terbuka = jendela NON-MODAL tak ikut tertutup: dialog layar penuh tetap tampak (yatim) + `app.exec()` tak pernah pulang (proses ZOMBIE; `ctx.shutdown()` sudah jalan = app limbo). Kini closeEvent menutup SEMUA host layar penuh (`host.is_open()` → `close()` → `_restore` memulangkan tabel & layout SEBELUM teardown) + `close_active_find_popup()` DI AWAL (highlight/timer popup dibersihkan — kontrak lifecycle v3.23.45 §C penuh di jalur keluar aplikasi).
- **P3 — BATCH LIFECYCLE: SCAN-CANCEL · RESCAN-STOP · DELETELATER** (`src/ui_qt/widgets.py`, `src/ui_qt/views/deviasi_view.py`, `src/ui_qt/views/anomali_radar_view.py`): modelReset membatalkan scan chunked in-flight (`_gen` bump + `_chunk.stop()` — QModelIndex pra-reset `isValid()` tetap true tapi menunjuk konten LAIN pasca-reset: jangan commit daftar match campur basi/segar + highlight salah); `_on_text_changed` stop rescan TERJADWAL (rescan 250 ms tak menyala di sela ketikan dgn anchor LAMA = kilas lompat-balik; debounce 160 ms di bawah yang memimpin scan bersih); dialog layar penuh `deleteLater` usai `finished` (dulu bocor 1 QDialog tersembunyi +layout/label/tombol per siklus) + `TableFullscreenHost` kini QObject dgn sinyal `finished` TEPAT-SEKALI di SEMUA jalur tutup (Escape/✕/⤢ Kembali/toggle/`host.close()`/gagal-open — fokus+aktivasi jendela pemilik ikut dipulangkan); paritas `_fullscreen_dlg` DeviasiViewQt di-null DI SEMUA jalur via `finished` → `_on_fs_finished` (dulu hanya toggle/_close_fullscreen yang men-sync — Escape/✕ meninggalkan nilai basi non-None); QMenu `deleteLater` usai exec (klik-kanan tabel · ⇅ Urutkan · ◱ Kolom · klik-kanan Radar) + `_IidTipFilter` LAMA `deleteLater` saat re-install (dulu bocor 1 filter per render radar/config) + CekFilterMenu `WA_DeleteOnClose` (popup CEK ▾ tak menumpuk widget tersembunyi).
- **P3 — PARITY TK + URUTAN MUTASI KATEGORI MANUAL** (`src/ui_qt/views/pivot_view.py`, `src/ui_qt/views/config_view.py`): pivot seleksi RESTO/SOURCE valid DIPERTAHANKAN saat repopulate (parity Tk 48-d "seleksi valid tidak dilepas saat reload" — dulu combo di-reset ke "(All)" walau nilai terpilih MASIH ada di data: filter user dibuang senyap); pivot `on_kategori_manual_changed` busy guard `_gen`+`_pending` (parity deviasi/nominal/radar — worker in-flight berbasis data PRA-mutasi dibatalkan, `_pending` di-flush → refresh penuh dgn data termutakhir); kategori manual urutan SAVE → APPLY/REVERT → REFRESH KARTU (dulu kartu di-refresh di tengah jalur: worker rows_4217 membaca `ctx.append1_df` SAAT GUI thread menulis kolom KATEGORI in-place — pandas hanya reader-safe: app_map bisa setengah-lama/setengah-baru, worker kadang gagal).
- **P3 — MISC: ✓BERUBAH BARIS HILANG · EXCEL WINERROR 5 · _LOGTAP LOCK** (`src/ui_qt/refresh_sources.py`, `src/ui_qt/app.py`, `src/ui_qt/workers.py`): `_check_changed` (✓Berubah) skip baris folder HILANG (baris merah tanpa checkbox — dulu ikut dicoret ☐ palsu, tampak bisa diceklis tapi klik dibekukan `_toggle_row`); export Excel kunci Windows `"[WinError 5] Access is denied"` dikenali → pesan ramah tutup-Excel (dulu hanya teks POSIX `"Permission denied"`/`"being used"` yang tak pernah cocok di Windows — user hanya dapat "Export gagal" generik); `_LogTap` thread-safe (Lock per-operasi buffer — `sys.stdout`/`stderr` proses-global: print dari thread lain ikut tertangkap tap pipeline saat berjalan, `self._buf += str(s)` non-atomik bisa mencampur/merusak baris antar-thread).
- **P3 — BONUS AUDIT: CAP 5000 MATCH PER-TABEL AKTIF LINTAS-TICK** (`src/ui_qt/widgets.py`, `test_find_v32331.py`): bug v3.23.31 — `base = len(self._matches)` dihitung ULANG SETIAP TICK; scan chunked memproses maks `_SCAN_BUDGET_ROWS` (2000) baris per tick → `len−base` per tick ≤ 2000 < 5000 → batas `_MAX_PER_TABLE` TIDAK PERNAH terpicu lintas-tick (bukti probe: tabel 60.000 baris all-match 1-kolom = 60.000 match, checkpoint kosong, label "1/60000 cocok" — kontrak v3.23.31 "berhenti di 5000 + muat-lanjut" kalah total). FIX: baseline `_scan_base` dicatat SEKALI PER TABEL PER SCAN (`_start_scan` / saat masuk tabel berikutnya) — cap menghitung match tabel itu kumulatif lintas-tick, checkpoint resume + label "N+ cocok — dibatasi" jujur; cek per-baris di dalam loop tak berubah (tick tunggal yang sendiri menambah >5000 tetap terpotong sama). `test_find_v32331.py` F3a disesuaikan kontrak kelas: kebenaran jumlah = `min(ekspektasi, _MAX_PER_TABLE)` (bukti: ekspektasi 6154 → 5000 match; §F tetap mengukur PERFORMA scan).
- **TES BARU** (`test_deep_audit_v32346.py`, **78/0**, DIGERBANGKAN CI — step baru + py_compile, pola FIX-F v3.23.36): 78 cek §A..§L: §A salin semua baris tampil iterasi DISPLAY rows pada tabel ber-separator (dulu baris kosong + isi bergeser + baris EKOR terpotong senyap) + copied cap 20rb jujur · §B toggle ✓ emit roles `[CheckState, Background]` — popup tak rescan/lompat-balik saat pencarian aktif; filter tetap ketat (no-roles/DisplayRole rescan) · §C modelReset membatalkan scan chunked in-flight · §D re-attach popup pertahankan flag Tool|Frameless · §E closeEvent tutup semua dialog layar penuh + popup Find (anti zombie) · §F dialog layar penuh deleteLater (anti bocor) + sinyal finished tepat-1x semua jalur + paritas `_fullscreen_dlg` · §G menu/tooltip/CEK popup dihapus usai dipakai · §H Terapkan resto tak menyapu dirty field lain (Reload tetap konfirmasi) · §I kartu kategori: worker baca df SETELAH mutasi (anti race pandas read+write) · §J pivot seleksi RESTO/SOURCE dipertahankan + busy guard kategori manual + pesan kunci Excel WinError 5 · §K ✓Berubah vs baris folder hilang + `_LogTap` thread-safe · §L cap 5000 match per-tabel AKTIF LINTAS-TICK (bug v3.23.31: baseline per-tick) + muat-lanjut checkpoint + multi-tabel.
- **ZERO REGRESSION (larangan RELEASE-1 dijaga)**: seluruh perubahan di LAPISAN UI/presentasi & lifecycle — logika bisnis TIDAK tersentuh (perhitungan deviasi/nominal/rasio/saldo SO/filter/export isi/persistensi Follow Up/konversi satuan utuh); fitur lama dipertahankan: Auto-Fit, funnel ⧩, menu kolom, copy per-sel/banyak/baris, shortcut, highlight status, ✓ Follow Up, freeze-pane, sinkronisasi pengaturan, export, navigasi pencarian, layar penuh semua tab. Verifikasi lokal (offscreen): **deep_audit 78/0 (BARU)** · ux_deep_v32345 93/0+2skip · find_v32331 42/0 · kategori_stale 25/0 · worker_inflight 39/0 · sort_find 41/0 · filter_check_hl 49/0 — seluruh gerbang 0 FAIL; CI-2: test_ui_qt §O/§R disesuaikan kontrak anti-race refresh kartu (save murni persist — pemanggil yang refresh; 80/0) · ruff baseline tak berubah · py_compile bersih — versi 3.23.46 == CHANGELOG teratas == README ×2 (root + aplikasi).

## v3.23.45 — DEEP UX FIX: Ctrl+F tak lompat balik · sinkron seleksi Pivot 2-panel · lifecycle popup antar-tab · konfirmasi Reload Config · layar penuh SEMUA tab (master task user, 93/0)

Permintaan user (master task "DEEP UX FIX & IMPROVEMENT STOCK MONITORING v3.23.44", 5 pekerjaan P1-P3 + P4 + P5; alur wajib audit → fix → test → zero regression; larangan ubah logika bisnis & hapus fitur lama): (P1) tabel melompat kembali ke hasil pencarian lama saat user mengklik baris lain setelah Ctrl+F; (P2) sinkronisasi seleksi dua panel Pivot dua arah dengan identitas baris stabil tanpa event loop, copy satu sel tak berubah jadi copy baris; (P3) kelola popup Ctrl+F saat pindah tab — tutup popup lama, bersihkan highlight, stop timer, generation guard, Ctrl+F menyasar tabel tab aktif (pivot kedua panel, nominal sub-tab aktif); (P4) konfirmasi Reload Config saat ada perubahan belum disimpan — autosave tak dianggap dirty, validasi file dulu sebelum menerapkan; (P5) perluasan layar penuh dari Deviasi GR/PCS ke SEMUA tab analisis (Pivot Table, Deviasi GR, Deviasi PCS, Radar Anomali, Rekap Selisih IN, Nominal Deviasi, Follow Up, Rincian PO) — Pivot kedua panel bersama dalam satu jendela, Nominal tabel sub-tab aktif, state tabel dipertahankan.

- **P1 — CTRL+F TAK MELOMPAT BALIK** (`src/ui_qt/models.py`, `src/ui_qt/widgets.py`): akar bug (bukti audit): klik baris → `currentChanged` → `StockDataFrameModel.set_active_row()` → `dataChanged` **TANPA roles** (konvensi Qt "semua role mungkin berubah") → `TableFindPopup._on_data_changed()` menyalakan rescan 250 ms → `_show_current()` `setCurrentIndex`+`scrollTo` **KEMBALI** ke anchor match terakhir — setiap klik baris direbut balik ke hasil pencarian lama. FIX MINIMAL dua sisi (defence-in-depth): (a) emitter visual kini membawa `roles=[BackgroundRole]` — `set_active_row` (latar baris aktif), `set_group_zebra` (pita per-grup), `set_find_highlight` (highlight pencarian) — perubahan PURE-VISUAL, kontrak tampilan IDENTIK; (b) popup memfilter `_FIND_VISUAL_ROLES` = {Background, Foreground, Decoration, Font} — `dataChanged` yang seluruh roles-nya visual DIABAikan (teks sel sumber pencarian `text_at` tak tersentuh); roles KOSONG/tak dikirim → rescan (kompatibilitas penuh emitter lama: edit H, ✓, `notify_column_changed`, refresh); roles berisi peran konten (Display/Edit/CheckState) → rescan. `scrollTo` kini HANYA terjadi pada navigasi eksplisit (Enter/Shift+Enter/klik hasil) — klik user tidak pernah diperebutkan.
- **P2 — SINKRON SELEKSI PIVOT DUA ARAH** (`src/ui_qt/views/pivot_view.py`): klik/keyboard di SALAH SATU panel → baris pasangan di panel SATU-NYA ikut disorot (dua panel terasa satu tabel). Identitas baris STABEL = `__iid` (row_key kedua model — BUKAN nomor indeks): peta `_rows_by_iid` dibangun di `_render` & di-refresh TIAP render (re-render/filter tak menyisakan peta basi; korespondensi divalidasi ulang thd row_key model tujuan — data basi → None, TIDAK menebak indeks). Guard reentrancy `_sel_lock`: setelan programatik panel pasangan ikut memicu `currentChanged` — diblokir tanpa ping-pong (bukti test: tepat 1 sinyal per pane per klik). `setCurrentIndex` dgn `NoUpdate` — HANYA memindah baris aktif; seleksi SALIN per-sel & semantik copy TIDAK tersentuh (copy satu sel tetap nilai sel itu saja, bukan baris). Sinkronisasi scroll vertikal lama TIDAK berubah.
- **P3 — LIFECYCLE POPUP CTRL+F ANTAR-TAB** (`src/ui_qt/app.py`, `src/ui_qt/views/nominal_view.py`, `src/ui_qt/widgets.py`): pindah TAB UTAMA → `close_active_find_popup()` DULU sebelum tab baru dirender: `closeEvent` popup → `_clear_all()` (highlight SEMUA tabel target lama dibersihkan — termasuk KEDUA pane pivot; timer debounce/scan/rescan di-stop; generation guard `_gen` dinaikkan → scan in-flight dibatalkan; query/anchor/posisi navigasi dihapus; referensi `_ACTIVE` dilepas). Pindah SUB-TAB Nominal → perlakuan sama via handler `currentChanged` sub-tab. Ctrl+F berikutnya membuka popup BARU menyasar tabel tab/sub-tab AKTIF (pivot = kedua panel, nominal = sub-tab aktif — resolusi `_find_tables_active_tab` tak berubah). Popup kini BER-PARENT ke jendela pemilik tabel (Tool window ber-parent dijaga Qt selalu di atas pemiliknya — klik/aktifasi tabel tak lagi menelan popup ke belakang jendela utama) + RE-ATTACH parent saat reuse: popup yang pernah menyangga dialog layar penuh yang sudah ditutup otomatis dipulangkan ke jendela utama (tanpa ini Ctrl+F sesudah layar penuh = popup terkubur di dialog tersembunyi); guard `RuntimeError` utk wrapper C++ mati (parent dihancurkan).
- **P4 — KONFIRMASI RELOAD CONFIG** (`src/ui_qt/views/config_view.py`): deteksi dirty = snapshot `_cfg_clean` vs `_config_form_state()` — HANYA field form yang menunggu TOMBOL: RootPath, DeviasiBulananFolder, DeviasiBulananJumlah, SaldoSOSourceMode, SaldoSORekapFile, RestoHighlight (teks yang belum ditekan Terapkan & Simpan). Mutasi AUTOSAVE (kategori manual ✏️/🗑/🎯 — tersimpan KE FILE saat aksinya) TIDAK dianggap dirty (tanpa konfirmasi palsu). Klik ↻ Reload Config saat dirty → dialog wajib: **"Ada perubahan konfigurasi yang belum disimpan. Muat ulang konfigurasi dari file dan buang perubahan tersebut?"** dgn tombol Muat Ulang / Batal, DEFAULT Batal (aman). Batal → form tak tersentuh; Muat Ulang → `_load_current()` buang perubahan & baca file. `_load_current` kini VALIDATE-THEN-APPLY: seluruh nilai dibaca & divalidasi DULU (JSON rusak / akar bukan objek / tipe salah → peringatan + form TIDAK disentuh — tidak ada lagi kondisi setengah-diperbarui); baseline dirty di-snapshot BERSIH setelah reload sukses, 💾 Simpan Config sukses, dan Terapkan & Simpan resto sukses.
- **P5 — LAYAR PENUH SEMUA TAB** (`src/ui_qt/widgets.py` helper baru `TableFullscreenHost` + `make_fullscreen_button`; dipasang di pivot/deviasi/radar/in_selisih/nominal/followup/rincian): generalisasi `_toggle_fullscreen` DeviasiViewQt (era reparent v3.23.7) jadi helper REUSABLE — bukan kode fullscreen terpisah per tab. Kontrak: TABEL/KONTAINER ASLI di-reparent dialog ⇄ layout asal (TIDAK PERNAH dibuat duplikat) → seluruh state (filter, kolom tersembunyi, lebar, urutan, sort, posisi scroll, seleksi, highlight, popup Find aktif) utuh karena objek sama; posisi layout asal (parent + indeks + stretch) dicatat saat dibuka & dipulangkan persis; jendela non-modal maksimal dgn bilah tipis judul + tombol ⤢ Kembali; Escape / ✕ / Kembali menutup DAN memulangkan; idempoten (toggle saat terbuka = tutup; open ganda tak menumpuk dialog); popup Find aktif ditutup BERSIH saat masuk (jendela maksimal menutupnya; anchor basi) & saat keluar (popup menempel dialog — tutup sebelum dialog hancur); **Ctrl+F LOKAL di dalam jendela layar penuh** (shortcut MainWindow tidak menjangkau jendela dialog terpisah — shortcut `Ctrl+F` dipasang pada dialog, menyasar tabel yg di-host: pivot = KEDUA pane); fokus + AKTIVASI window dipulangkan ke pemilik pasca keluar (shortcut MainWindow tetap hidup). Per tab: **Pivot** memasang QSplitter — KEDUA panel freeze-pane dalam SATU jendela, handle tetap bisa digeser, scroll-sync & seleksi-sync (P2) tetap hidup di dalamnya; **Nominal** memasang tabel SUB-TAB AKTIF (tombol ⛶ di tiap sub-tab, host tunggal lazy-resolve sub-tab aktif; host menyimpan widget yang dibuka — sub-tab berganti saat dialog terbuka tak mengacaukan pemulangan); **Deviasi GR/PCS** di-refactor ke host dgn kontrak lokal utuh (`_toggle_fullscreen` tetap toggle, `_fullscreen_dlg` tetap dialog aktif — test lama G3 tak berubah); **Radar/Rekap Selisih IN/Follow Up/Rincian PO** tombol ⛶ di toolbar masing-masing.
- **TES BARU** (`test_ux_deep_v32345.py`, **93/0 + 2 skip jujur**, DIGERBANGKAN CI — step baru + py_compile, pola FIX-F v3.23.36): §A P1 Ctrl+F 15 cek (popup non-modal · scan penuh · kursor mendarat di match · **klik baris lain → kursor TETAP di baris klik + scroll tak lompat** · klik berulang ×3 · bukti roles visual `[BackgroundRole]` · Enter/Shift+Enter tetap benar setelah klik · zebra tak rescan · reset dataset saat pencarian aktif → hasil lama dibuang + pencarian baru bekerja · filter presisi: visual diabaikan, TANPA roles rescan, DisplayRole rescan) · §B P2 pivot 11 cek (klik kiri→kanan · kanan→kiri · tint baris aktif tersinkron · tepat 1 sinyal per pane TANPA ping-pong · `_sel_lock` lepas · copy satu sel = nilai sel saja tanpa tab/newline · tanpa seleksi baris penuh di kedua panel · peta identitas __iid · re-render tak basi · pasangan via row_key · skip jujur scroll-sync bila pivot mock muat tanpa scroll) · §C P3 lifecycle 15 cek (pindah tab: popup tertutup + highlight tab lama bersih + 3 timer stop + query & posisi dihapus · Ctrl+F tab aktif menyasar tabelnya · popup lama tak dihidupkan ulang · nominal sub-tab aktif · ganti sub-tab popup tutup · pivot Ctrl+F kedua panel + pencarian gabungan + keluar tab highlight KEDUA panel bersih) · §D P4 reload config 20 cek (awal bersih tanpa konfirmasi palsu · bersih reload tanpa dialog · edit root dirty · dialog muncul + teks wajib "belum disimpan…" + default Batal · Batal form utuh · Muat Ulang perubahan dibuang + dirty bersih · snapshot dirty hanya 6 field form · mutasi autosave kategori tersimpan ke file TAPI tak dirty · edit resto dirty → Terapkan & Simpan → bersih · config rusak → peringatan & form tak disentuh (validate-then-apply) · Simpan Config sukses → baseline diperbarui) · §E P5 layar penuh 33 cek (tombol ⛶ ada di 8 tab + nominal 3 sub-tab · non-modal · parity `_fullscreen_dlg` · TABEL ASLI reparent (bukan duplikat) · Escape pulang · state utuh (seleksi/scroll/data) · open ganda tak menumpuk · toggle idempoten · pivot dua panel SATU jendela + seleksi-sync hidup di dalamnya · nominal sub-tab aktif + judul + sub-tab lain tak ikut · 4 tab buka-Kembali objek asli pulang (Follow Up kosong: tabel tersembunyi sesuai asal — perilaku benar) · popup↔fullscreen interplay: masuk → popup lama tutup · Ctrl+F lokal → popup baru ber-parent dialog + pencarian bekerja · keluar → tabel pulang + popup tutup · Ctrl+F berikutnya popup reuse RE-ATTACH tampak di jendela utama).
- **ZERO REGRESSION (larangan master task dijaga)**: seluruh perubahan di LAPISAN UI/presentasi — logika bisnis TIDAK tersentuh (perhitungan deviasi/nominal/rasio satuan/saldo SO/filter bisnis/export Excel/persistensi Follow Up utuh); fitur lama dipertahankan: Auto-Fit ↔, funnel ⧩, menu ◱ kolom, copy per-sel/banyak-sel/baris-penuh, shortcut, highlight status, ✓ Follow Up, freeze-pane pivot, sinkronisasi pengaturan, export, navigasi hasil pencarian, sort ⇅. Verifikasi lokal (Xvfb 1920×1080 + offscreen): **ui_redesign 1820/0** · mock ✓ · calc_audit 71/0 · perf_parity 110/0 · ui_qt 80/0 · ui_layout 24/0 · zoom_fit 38/0 · header_ux 34/0 · filter_column_deep 55/0+1skip · funnel_click 87/0 · uiux_audit 21/0 · filter_check_hl 49/0 · followup_so 36/0 · dbs_kategori 25/0 · deep_audit 49/0+1skip · filter_order 26/0+2skip · find_v32331 42/0 · saldo_source 73/0 · engine_parity 23/0 · filter_actions 27/0 · setup_nominal 25/0 · sort_find 41/0 · filter_qt 39/0+2skip · kategori_stale 25/0 · worker_inflight 39/0 · satuan_besar 73/0 · rasio_satuan 52/0 · rasio_presisi 34/0 · **ux_deep 93/0+2skip (BARU)** — seluruh suite 0 FAIL · ruff **143 = baseline** (nol isu baru) · py_compile bersih · YAML workflow valid — versi 3.23.45 == CHANGELOG teratas == README ×2 (root + aplikasi).

## v3.23.44 — FIX PRESISI TAMPILAN "Rasio Satuan": rasio pecahan multi-desimal tanpa pembulatan (temuan user pasca-merge PR #31, 34/0) + RILIS EXE v3.23.44

Permintaan user (temuan pasca-merge v3.23.43): (1) fungsi format `_fmt_qty()` membulatkan pecahan ke 1 desimal — sampel 32.24 real memuat rasio **500000.004** yang berpotensi tampil `500.000,0` di kolom baru, bukan nilai presisinya (perhitungan tetap pakai rasio asli; yang hilang presisi hanya teks); test lama hanya menguji pecahan 25,5 (1 desimal), belum pecahan >1 desimal. (2) build EXE CI ter-skip pada merge PR → source sudah di main tapi belum ada EXE baru. Validasi & push bertahap.

- **FIX PRESISI RASIO (temuan 1)** (`src/business/satuan_besar.py`): formatter baru `_fmt_rasio()` — rasio datang LANGSUNG dari data sumber (kolom `Rasio Satuan`, bukan hasil pengurangan) sehingga bebas artefak floating-point → ditampilkan TANPA pembulatan via `repr` shortest round-trip, gaya Indonesia: bulat → ribuan titik (`5.400`); pecahan → SEMUA digit nilai sumber, koma desimal (`500000.004` → `500.000,004`; `12.05` → `12,05`; `0.125` → `0,125`; 1/3 utuh `0,3333333333333333` — jangan menebak); pecahan 1-desimal paritas lama (`25,5`); negatif defensif (`-25,5`). Dipakai HANYA utk teks kolom "Rasio Satuan" (`rasio.append(f"1 {s_besar} = {_fmt_rasio(r)} {terkecil}")`) — satu-satunya titik pembentukan string rasio (payload/📈 Analisa/export men-COPY dari base — fix otomatis mengalir ke semua, kontrak v3.23.43 utuh).
- **BATASAN PERUBAHAN (sengaja — jangan "perbaiki" lebih)**: `_fmt_qty` utk nilai QTY (selisih/sisa/fallback) TETAP 1-desimal paritas `_fmt_num` engine — sisa = hasil hitung `a−n·rasio` rawan residu float (`0.0999999999998` → `0,1`, bukan sampah digit); rasio = nilai sumber langsung → presisi penuh aman. Perhitungan dekomposisi TIDAK tersentuh (tetap rasio ASLI float peta: selisih==rasio → `1 KARUNG` persis; 2×rasio → `2 KARUNG`; sisa kecil → `1 KARUNG 0,0 GR`); `lookup_rasio` PO Menunggu, mapping 32.24/42.05, guard konflik, first-win — semua utuh.
- **RANTAI PRESISI END-TO-END**: header ASLI 42.05 (`#Sat. Kirim`/`Rasio Satuan`/`#Sat. Terkecil`) & 32.24 (`Satuan`/`Rasio Satuan`/`Satuan (Unit#1)`) → `build_konversi_map` round-trip float PERSIS (`pd.to_numeric` tak membulatkan; rasio string `'500000.004'` → float peta identik) → kolom `1 KARUNG = 500.000,004 GR` → payload `_prepare_rows` (indeks 11) + 📈 Analisa `rows_rasio` + export Excel `build_selisih_export_df` string IDENTIK base — tanpa hardcode/rounding di sepanjang rantai.
- **TES BARU** (`test_rasio_presisi_v32344.py`, **34/0**, DIGERBANGKAN CI — step baru + py_compile, pola FIX-F v3.23.36): §A unit `_fmt_rasio` (bulat/1-desimal paritas/multi-desimal tanpa pembulatan/bukti fix `≠ '500.000,0'`/honest repr/negatif/batasan `_fmt_qty` tetap 1-desimal utk qty) · §B kolom (presisi penuh · dekomposisi rasio ASLI `1 KARUNG`/`2 KARUNG`/`1 KARUNG 0,0 GR`/`-1 KARUNG` · multi-tingkat kemasan terbesar · guard konflik rasio pecahan dibuang · paritas v3.23.43 `5.200`/`25,5`/D2-uraian · wrapper & API tunggal) · §C end-to-end header asli kedua format → peta round-trip → kolom + `lookup_rasio` utuh + rasio string sumber · §D integrasi `_compute_base`/payload filter ⧩/analisa 5-tuple/export IDENTIK + kolom numerik lama tak berubah · §E render Qt offscreen jalur worker penuh (sel `500.000,004` + priority tampak + Analisa identik + `_ANALISA_COLS` utuh).
- **RILIS EXE (temuan 2)**: build EXE CI memang BY-DESIGN hanya jalan pada push tag `v*`/workflow_dispatch (push/PR main → hanya job tests; header workflow: "push ke main / PR ke main → hanya job tests (build EXE dilewati)") — bukan bug. Supaya EXE baru tersedia memuat fitur Satuan Besar lengkap (v3.23.42+43+44), tag **v3.23.44** dipush pasca-merge PR ini → trigger `tests` + `build-windows` (guard sinkron tag↔APP_VERSION) → GitHub Release otomatis dgn `StockMonitor-windows-x64.zip`.
- **VERIFIKASI (lokal, offscreen)**: rasio_presisi **34/0** (BARU) · rasio_satuan 52/0 · satuan_besar 73/0 · engine_parity 23/0 · mock ✓ — seluruh suite 0 FAIL · ruff **143 = baseline** (nol isu baru) · py_compile bersih · guard workflow `branches: [main]` ×2 + YAML valid — versi 3.23.44 == CHANGELOG teratas == README ×2 (root + aplikasi).

## v3.23.43 — FIX SATUAN BESAR: MAPPING 32.24 'Satuan (Unit#1)' + KOLOM "Rasio Satuan" + GUARD RASIO KONFLIK (task PR fix, 52/0)

Permintaan user (task PR fix): perbaiki fitur Satuan Besar — (1) kolom sumber satuan terkecil file 32.24 yang benar adalah `Satuan (Unit#1)`, jadikan mapping utama `KOL_TERKECIL` dgn alias lama fallback; (2) mapping 42.05 sudah benar — jangan ubah; (3) tambahkan kolom **Rasio Satuan** tepat setelah **Selisih IN (Satuan Besar)** — rasio sesuai satuan besar yang benar-benar dipakai, format `1 KARTON = 5.400 GR`, tanpa hardcode; (4) data konversi tidak lengkap / rasio pasangan konflik → jangan menebak, tampilkan `-` dan hindari konversi tidak valid; (5) kolom baru konsisten di UI + Analisa + Excel export, kolom & perhitungan lama dipertahankan. Perubahan sekecil mungkin, fokus akurasi & pencegahan bug.

- **FIX MAPPING 32.24 (task §1)** (`src/pipeline/konversi_satuan.py` `_KANDIDAT_3224`): kandidat UTAMA `KOL_TERKECIL` utk sumber 3224 kini `Satuan (Unit#1)` (label header ASLI export 32.24 real), alias lama `#Sat. Terkecil`/`Sat. Terkecil` tetap fallback (first-match resolve — file versi lain tak putus). Sebelumnya kandidat hanya alias 42.05 yang tak pernah ada di export 32.24 real → satuan terkecil 32.24 HANYA bisa di-inferensi dari baris rasio==1 (barang murni-RI tanpa baris rasio-1 = dasar tak diketahui → konversi tampilan gagal senyap). Mapping 42.05 (`#Sat. Kirim`/`Rasio Satuan`/`#Sat. Terkecil`) TIDAK disentuh (task §2 — sudah benar; dikunci tes A5-A6/B3).
- **KOLOM BARU "Rasio Satuan" (task §3)** (`src/business/satuan_besar.py`): konstanta `KOLOM_RASIO_SATUAN` + builder `build_satuan_besar_columns()` SATU-PASS utk DUA kolom (faktor unique-first + cache per (barang, satuan) dipertahankan — kolom besar & rasio berbagi validasi yang sama, tanpa biaya ganda; API lama `build_satuan_besar_column` tetap hidup sbg wrapper). Nilai = rasio kemasan yang BENAR-BENAR dipakai baris itu, format `1 KARTON = 5.200 GR` (angka gaya Indonesia paritas `_fmt_qty`: `5.200` bulat ribuan-titik / `25,5` pecahan 1-desimal-koma); rasio HANYA dari peta per-barang — tanpa hardcode/tebakan; rasio pecahan valid.
- **GUARD RASIO KONFLIK (task §4)**: `build_konversi_map` kini juga mencatat pasangan (barang, satuan) dgn rasio BEDA antar baris sumber di set `"konflik"` (additif — kebijakan first-win + n_conflict utk `lookup_rasio` PO Menunggu TIDAK berubah; toleransi 1e-9 sama). `_pilih_kemasan` MEMBUANG pasangan konflik dari pemilihan kemasan (jangan memakai rasio yang meragukan): kemasan valid terbesar berikutnya menang (rasio kolom mengikuti kemasan yang dipakai); SEMUA kemasan konflik → konversi DITOLAK (fallback nilai asli + satuan). Kolom Rasio Satuan menampilkan `-` saat data konversi tidak lengkap (peta kosong · barang tanpa peta · dasar tak diketahui · satuan rekap ≠ dasar · tanpa kemasan valid · pasangan fallback) — jangan menebak.
- **INTEGRASI KONSISTEN UI/ANALISA/EXPORT (task §5)**: `COLUMNS` engine +1 kolom TEKS tepat KANAN Satuan Besar (Qt tabel & Tk legacy otomatis dari COLUMNS bersama); kolom PRIORITAS `set_dataframe` (tampak semua lebar tanpa aktivasi manual); mode 📈 Analisa via payload `analisa["rows_rasio"]` SEJAJAR `rows_besar` (kontrak 5-tuple `rows` + kunci `rows_besar` lama DIPERTAHANKAN — Tk legacy unpack aman; `_ANALISA_COLS` +1 dgn guard defensif payload lama); `SELISIH_EXPORT_COLUMNS` +1 "Rasio Satuan" (judul PERSIS UI; nilai string di-COPY dari kolom base — satu sumber kebenaran, UI == Analisa == export IDENTIK); `build_selisih_export_df` defensif base lama tanpa kolom → '-' (bukan KeyError); `_prepare_rows` defensif sama.
- **PERLINDUNGAN PERHITUNGAN LAMA**: kolom = LAPISAN PRESENTASI tambahan — rumus Selisih IN/BM/IN/Saldo/audit/PO Menunggu (first-win lookup_rasio UTUH) TIDAK disentuh; `lookup_rasio` & jalur konversi PO Menunggu tak berubah sama sekali (dikunci E5: konflik tetap first-win); peta tanpa kunci `"konflik"` (peta v3.23.42/format lama) → perilaku lama utuh (backward-compat, dikunci E4).
- **TES BARU** (`test_rasio_satuan_v32343.py`, **52/0**, DIGERBANGKAN CI — step baru + py_compile, pola FIX-F v3.23.36): §A header asli kedua format (32.24 `Satuan (Unit#1)` utama + alias fallback; 42.05 utuh; dict kosong) · §B pipeline mock file xlsx real per subfolder terisolasi (fn_3224/fn_4205 → kolom baku; file 32.24 versi lama schema tetap; concat kedua sumber → peta; barang murni-32.24 terkecil EKSPLISIT bukan inferensi) · §C set konflik (first-win + n_conflict + toleransi 1e-9 + data kosong defensif) · §D kolom rasio (format/multi-tingkat/pecahan/kosong/satuan≠dasar/peta-None/NaN/wrapper paritas) · §E guard konflik (kemasan valid berikut menang · konflik total fallback · API tunggal ikut guard · peta lama backward-compat · lookup PO Menunggu utuh) · §F integrasi (COLUMNS/payload/⧩ filter/defensif '-'/analisa 5-tuple/export IDENTIK + Selisih numerik tetap) · §G render Qt offscreen jalur worker penuh (tabel + sel + priority tampak + Analisa).
- **EKSPEKTASI LAMA DIPERBARUI SESUAI FITUR (BUKAN pelemahan)**: `test_ui_redesign` kolom tabel 16→17 + daftar `SELISIH_EXPORT_COLUMNS` +1 "Rasio Satuan" (kontrak urutan & judul dipinci persis seperti sebelumnya); `ruff.toml` per-file-ignores + suite baru (terdokumentasi, pola regression lain).
- **VERIFIKASI (lokal, Xvfb 1920×1080 + offscreen)**: rasio_satuan **52/0** (BARU) · satuan_besar **73/0** · ui_redesign **1820/0** · ui_qt 80/0 · engine_parity 23/0 · perf_parity 110/0 · calc_audit 71/0 · mock ✓ · saldo_source 73/0 · funnel 87/0 · filter_column_deep 55/0+1skip · deep_audit 49/0+1skip · sort_find 41/0 · find 42/0 · filter_qt 39/0+2skip · worker_inflight 39/0 · kategori_stale 25/0 · followup_so 36/0 · zoom_fit 38/0 · filter_order 26/0+2skip · filter_check_hl ✓ · filter_actions 27/0 · ui_layout 24/0 · header_ux 34/0 · setup_nominal 25/0 · dbs_kategori 25/0 · uiux_audit ✓ — seluruh suite 0 FAIL · ruff **143 = baseline** (nol isu baru) · py_compile bersih — versi 3.23.43 == CHANGELOG teratas == README ×2 (root + aplikasi).

## v3.23.42 — KOLOM PRESENTASI "Selisih IN (Satuan Besar)" (task PR feat): uraian kemasan terbesar + fallback aman satuan (73/0)

Permintaan user (task PR lengkap): tambahkan kolom baru pada menu **📤 Rekap Selisih IN** yang menampilkan nilai `Selisih IN` dalam **satuan kemasan lebih besar** ("15.200 GR" → "3 KARTON" / "5.200 GR" → "1 KARTON 200 GR") — audit kode dulu, konversi WAJIB dari sumber yang tersedia di program (larangan rasio contoh/hardcode/tebakan satuan), kolom numerik asli TIDAK boleh diganti, export ikut, unit test 18 skenario, PR + merge dengan syarat penuh.

- **AUDIT ALUR DATA (task §2)**: rantai kuantitas ditelusuri dari sumber — BM = rekap resto (kolom `SATUAN` rekap) · IN = 42.05 `#Qty. Terkecil` · 32.24 `Kts (Unit#1)` · 99.01 `#Prime.Qty` (semuanya satuan dasar — docstring `konversi_satuan.py`: peta konversi memang dibangun agar PO satuan-besar ↔ rantai IN apple-to-apple) · conversion map = `build_konversi_map` (42.05 `#Sat. Kirim`+`Rasio Satuan`+`#Sat. Terkecil`; 32.24 `Satuan`+`Rasio Satuan`) dialirkan pipeline → `audit_result["konversi_map"]` (main.py) → engine view. **Temuan audit**: konsistensi satuan dasar TIDAK dijamin antar sumber (rekap bisa menulis KG sementara dasar peta GR — persis data mock) → konversi tampilan HANYA sah bila satuan baris TERBUKTI == satuan dasar peta; selain itu JANGAN memaksakan (task: "jangan menampilkan angka kemasan yang keliru").
- **MODUL BARU** (`src/business/satuan_besar.py` — murni pandas/stdlib, tanpa tkinter — lolos §2 kemurnian): `uraikan_ke_satuan_besar()` — satu nilai → string "n KEMASAN sisa DASAR"; `build_satuan_besar_column()` — kolom penuh utk base engine (normalisasi barang UNIQUE-FIRST factorize — pola v3.16.0 E-8; cache validasi per (barang, satuan); pre-compute kemasan per barang unik). Konstanta `KOLOM_SATUAN_BESAR = "Selisih IN (Satuan Besar)"` = SATU label utk UI (COLUMNS/_ANALISA_COLS) + export (SELISIH_EXPORT_COLUMNS) — judul kolom UI & header Excel identik.
- **ATURAN KONVERSI (task §3)**: rasio HANYA dari peta (`konversi_map["rasio"]` kunci (barang-norm, satuan)) — tanpa rasio baru/hardcode/tebakan; kemasan = rasio TERBESAR > 1 milik barang itu (rasio 1 = satuan sama dgn dasar — bukan kemasan; ≤ 1 / 0 / negatif / NaN / inf dibuang; multi-tingkat → terbesar menang; rasio antar barang TIDAK dicampur — kunci kanonik `norm_nama_barang_key`); penguraian pakai |selisih| lalu tanda minus di hasil keseluruhan; n kemasan = ⌊|selisih|/rasio⌋ + sisa = |selisih|−n·rasio; kemasan 0 → sisa saja ("800 GR"); sisa 0 → tanpa sisa ("3 KARTON"); keduanya bila ada ("1 KARTON 200 GR"); nol → "0 GR"; presisi paritas `_fmt_num` (ribuan Indonesia, 1 desimal); residu floating-point dinolkan via ε relatif rasio (5200.0000000001 → "1 KARTON", bukan "1 KARTON 0 GR").
- **FALLBACK JUJUR (task §3 poin 9)**: peta kosong/None · barang tanpa peta · satuan dasar tak diketahui · satuan baris ≠ satuan dasar (rekap KG vs dasar GR) · satuan baris kosong/'-' · tanpa kemasan valid → TAMPILKAN NILAI ASLI + satuan yang diketahui ("5.400 KG" / "5.400"); NaN/None/non-numerik → '-'. Tidak pernah mengarang konversi.
- **INTEGRASI UI (task §4)**: `COLUMNS` engine +1 kolom tepat KANAN "Selisih IN" (Qt tabel & Tk legacy otomatis — keduanya render dari COLUMNS Mixin bersama); kolom jadi PRIORITAS `set_dataframe` (tampak di semua lebar tanpa aktivasi manual; `test_zoom_fit` PRIO_EXPECT subset tetap lulus); mode 📈 Analisa +1 kolom via payload engine `analisa["rows_besar"]` SEJAJAR `rows` (kontrak 5-tuple `rows` DIPERTAHANKAN — Tk legacy unpack `(resto, tgl, barang, sel, kat)` tak berubah); kolom TEKS → filter ⧩ nilai-terformat, sort string, menu Kolom show/hide — semua jalur generik tabel tetap jalan; defensif `_prepare_rows`: base lama tanpa kolom → '-' (bukan KeyError).
- **INTEGRASI EXPORT (task §5)**: `SELISIH_EXPORT_COLUMNS` +1 "Selisih IN (Satuan Besar)" tepat setelah "Selisih"; `build_selisih_export_df` men-COPY string kolom base (satu sumber kebenaran — UI & export PASTI identik, dikunci cek E3); nilai asli "Selisih" numerik tetap; base tanpa kolom → '-' defensif; audit_cols opsional tetap bekerja tanpa duplikasi. Tk `_do_export` & Qt `_on_export` sama-sama lewat base Mixin — paritas.
- **PARITY Tk/Qt**: `TkInSelisih.load_data` kini menyimpan `self.audit_result` (dulu hanya tuple df/kpi/desc) — tabel Tk & Qt menampilkan konversi identik; cek parity `test_engine_parity` "rekap IN: _cached_base IDENTIK" tetap lulus (mock: satuan rekap KG ≠ dasar GR → fallback sama di kedua sisi).
- **PERLINDUNGAN PERHITUNGAN LAMA (task §6)**: kolom = LAPISAN PRESENTASI tambahan — rumus Selisih IN/BM/IN/Saldo/audit/PO Menunggu/ranking/analisa TIDAK disentuh; kolom numerik TIDAK diganti teks (sort numerik & downstream tetap angka asli — dikunci B4-B9 + E4).
- **TES BARU** (`test_satuan_besar_v32342.py`, **73/0**, DIGERBANGKAN CI — step baru + py_compile, pola FIX-F v3.23.36): §A 18 skenario wajib task §7 (kemasan tepat/lebih/sisa/di-bawah/negatif±sisa/nol/tanpa-peta/dasar-tak-diketahui/rasio-kosong-invalid/nol-negatif/multi-tingkat-konflik/pecahan/nama-mirip/NaN-non-numerik/residu-float + audit satuan rekap≠dasar + peta ASLI build_konversi_map round-trip) · §B engine integrasi + REGRESI kolom numerik lama · §C payload tabel (values, filter ⧩ kolom baru, checkbox, defensif) · §D analisa (rows_besar sejajar, kontrak 5-tuple, _ANALISA_COLS) · §E export (judul PERSIS UI, string IDENTIK base, numerik tetap, kosong/None/defensif/audit_cols/rentang) · §F render Qt offscreen (tabel worker penuh, sel '-3 KARTON', kolom priority tampak, mode Analisa nilai benar). Dua ekspektasi suite lama diperbarui SESUAI fitur (BUKAN pelemahan): `test_ui_redesign` kolom tabel 15→16 (posisi baru SETELAH "Selisih IN" — kontrak urutan tetap dipinci) + daftar `SELISIH_EXPORT_COLUMNS` + kolom baru — tujuan asli cek (kontrak kolom & rename) dipertahankan utuh.
- **VERIFIKASI (lokal, Xvfb 1920×1080 + offscreen)**: satuan_besar **73/0** (BARU) · ui_redesign **1820/0** · perf_parity 110/0 · calc_audit 71/0 · ui_qt 80/0 · engine_parity 23/0 (rekap IN _cached_base IDENTIK Tk↔Qt) · saldo_source 73/0 · funnel 87/0 · filter_column_deep 55/0+1skip · filter_check_hl 49/0 · deep_audit 49/0+1skip · sort_find 41/0 · find 42/0 · filter_qt 39/0+2skip · worker_inflight 39/0 · filter_order 26/0+2skip · kategori_stale 25/0 · setup_nominal 25/0 · dbs_kategori 25/0 · filter_actions 27/0 · followup_so 36/0 · zoom_fit 38/0 · header_ux 34/0 · ui_layout 24/0 · uiux_audit 21/0 · mock ✓ (pipeline penuh + 10 view) — seluruh suite 0 FAIL · ruff **143 = baseline** (nol isu baru) · py_compile bersih · config.json valid · guard entry produksi OK — versi 3.23.42 == CHANGELOG teratas == README ×2 (root + aplikasi).

## v3.23.41 — STALE-CACHE KATEGORI MANUAL + FOLLOWUP ORPHAN: 4 BUGFIX TERVERIFIKASI (12 → 0 FAIL) + CI-2: TRACEBACK RENDER + WORKER IN-FLIGHT + KUNCI IO FOLLOW-UP (6 FIX, 39/0)

Permintaan user: daftar 4 temuan bug hasil audit (nominal hasil lama · deviasi tak recompute · radar tak menerima broadcast · followup mewarisi status selesai) — "validasi dan kerjakan dan push". Keempatnya DIVALIDASI dengan reproduksi runnable SEBELUM difix (regression gate baru `test_kategori_stale_v32341.py`: **12 FAIL pre-fix = bukti bug, 25 PASS post-fix**), lalu difix tanpa mengubah jalur komputasi normal. AKAR BERSAMA bug 1–3: `apply_live`/`revert_live` KategoriManual memutasi kolom KATEGORI `append1_df` **IN-PLACE** (objek sama → `id()` tetap) sehingga seluruh cache berbasis identitas objek tetap "HIT" dengan nilai basi.

RONDE CI-2 (daftar lanjutan user: traceback aktual di log CI · radar worker lama · impor follow-up vs checkbox/Kosongkan · status berhasil palsu · invalidasi cache deviasi aman · gerbangkan tes v3.23.41 + tes in-flight + rilis ZIP):

- **FIX BUG 1 (P1)** (`src/ui_qt/views/nominal_view.py` `on_kategori_manual_changed`): fast-path ⧩ Per Resto (v3.23.40) memakai `_compute_sig()` berbasis `id(self.data)` — kategori manual tidak mengubah id → sig IDENTIK → fast-path menjalankan `_prepare_rows` atas `result_raw` LAMA (kategori pra-manual; engine nominal memfilter KATEGORI PRA-COMPUTE sehingga nilai agregasi salah). Kini handler MEMBATALKAN `_last_payload`/`_last_sig` eksplisit + membatalkan worker in-flight (bump `_gen` — compute-nya berbasis data pra-mutasi/tengah-mutasi, tak boleh jadi cache) → refresh berikutnya SELALU jalur penuh. Bukti: `_compute_resto` dipanggil ulang (counter 0 → 1) pasca broadcast; H/kategori/mode tetap fast-path normal (sig berbeda → jalur penuh; performa v3.23.40 utuh).
- **FIX BUG 2 (P1)** (`src/ui_qt/views/deviasi_view.py` `on_kategori_manual_changed`): handler dulu BERHENTI di clear-cache + repopulate combo — tabel TIDAK pernah dihitung ulang (`_prepare_rows` membaca KATEGORI dari pivot basi; tampilan combo ≠ isi tabel). Kini handler juga meng-invalidasi `engine._cached_pivot` (parity `on_lalu_file_changed`), me-reset `_kategori_sel` yang lenyap dari data ke default combo (parity radar audit FIX 1-e#9 — tanpa ini filter 0-baris senyap sementara combo menampilkan default), lalu refresh via `_mark_dirty_or_refresh()` (dirty saat tak visible; worker in-flight dibatalkan via `_gen` + `_pending`). Bukti: pasca buka tab, gen naik + pivot pasangan memuat KATEGORI BARU + filter kategori manual baru menampilkan pasangan (end-to-end).
- **FIX BUG 3 (P2)** (`src/ui_qt/views/config_view.py` `_kategori_views` + `src/ui_qt/views/anomali_radar_view.py`): radar TIDAK terdaftar di daftar penerima broadcast `on_kategori_manual_changed` (hanya dev_gr/dev_pcs/pivot/nominal/in_selisih) dan tidak punya handler — combo kategori radar + `_rows_all` (snapshot kategori per baris dibangun `_pair_kategori_map` saat `_refresh`; filter kategori membaca snapshot TERSIMPAN, bukan DataFrame sumber) mempertahankan kategori pra-manual sampai refresh penuh berikutnya. Kini radar terdaftar + handler baru (populate combo + recompute rows; worker in-flight dibatalkan via `_gen` + `_pending`). Bukti: combo radar memuat kategori manual baru pasca broadcast + buka tab.
- **FIX BUG 4 (P2)** (`src/business/followup.py`): file `followup.json` & `followup_resolved.json` disimpan TERPISAH — proses terhenti di antara keduanya meninggalkan status resolved ORPHAN (fp tak terdaftar). Tiga lapis fix: (a) `load()` menyinkronkan resolved → rows (orphan dibuang + WARNING log; semua query resolved selalu difilter `fp in self.rows` → hasil query mana pun tak berubah); (b) cabang TAMBAH `toggle()` mem-pop resolved fp bersangkutan (+persist) — baris tambah-ulang mulai BERSIH/MENUNGGU, bukan mewarisi status SELESAI; (c) `clear()` guard memeriksa KEDUA sisi (dulu early-return `if not self.rows` meski resolved berisi orphan → file tak pernah dibersihkan). Bukti: orphan dibuang saat load · toggle re-add tidak resolved · clear mengosongkan resolved + file.
- **TES BARU** (`test_kategori_stale_v32341.py`, 25 cek): regression gate permanen jalur PRODUKSI penuh — pipeline mock (data sintetis, tanpa Excel asli) → ctx.set_dataset → lazy-load per tab → `Config._kategori_manual_save` + `_apply_kategori_manual_live` (broadcast) → asersi per view (counter engine · gen/worker baru · pivot kategori baru · combo · dirty-flush) + unit followup orphan (file tmp terisolasi). Pre-fix 12 FAIL (B1 · C1-C3 lama · D1-D4 · E1-E4) — setiap bug dibuktikan sebelum difix; post-fix 25 PASS.
- **FIX CI-2 A / P0** (`src/ui_qt/views/nominal_view.py` `_render_minus`): TRACEBACK AKTUAL CI (run 49080860514, `nominal_view.py:942 "ValueError: too many values to unpack (expected 2)"`) — engine `saldo_minus_engine` mengirim `konsisten_cells`/`fluktuatif_cells` sbg **LIST STRING row-id** (`"row_{i}"`, bukan pasangan (iid, kolom) seperti `neg_cells`); konsumsi v3.23.40 `{str(i) for i, _c in cells}` meng-unpack tiap elemen sbg pasangan → exception di SETIAP render minus dgn baris Konsisten/Fluktuatif, MEMUTUS `_render_minus` SEBELUM `set_dataframe`/`set_row_colors` (tabel Saldo Sistem Minus basi — rendering jalan tapi slot `done` worker mencetak traceback). Fix: normalisasi tahan-bentuk `_cells_row_ids()` — string → apa adanya; tuple/list → elemen pertama (kompatibel bila struktur kelak diselaraskan ke kontrak `neg_cells`). Pre-fix terbukti: suite baru B1 GAGAL dgn traceback PERSIS CI.
- **FIX CI-2 B / P1** (`src/ui_qt/views/anomali_radar_view.py` `load_data` + `on_fail`): dataset BERGANTI/KOSONG saat worker radar masih berjalan → hasil worker dataset LAMA tetap DIPASANG (load_data tak menyentuh `_gen` → `done()` worker lama melihat generasi cocok → `_rows_all` ditimpa baris lama; kasus dataset baru KOSONG = basi PERMANEN — jalur empty tak memasang `_pending`, tanpa recompute penyelamat). Fix: bump `_gen` saat busy (parity `load_data` nominal/deviasi) + pending-flush hanya utk dataset non-kosong + `on_fail` kini gen-aware (error compute run basi dibuang senyap, antrean tetap di-flush — parity `done()`).
- **FIX CI-2 C / P1** (`src/ui_qt/views/followup_view.py`): mutasi store saat worker impor/export berjalan = RACE (import_xlsx merge `rows` di thread worker; export_xlsx iterasi `rows.values()` — toggle ✓ / Kosongkan dari thread UI di tengah itu bisa menimpa hasil impor atau crash "dictionary changed size during iteration"). Tiga lapis: (a) guard `_io_busy()` di `_on_check_toggled` — centang DITOLAK + sel dipulihkan via `set_check_state` (tanpa re-emit, aman rekursi) + status "ditunda"; (b) guard di `_on_clear` (parity guard trigger-ganda export/impor lama); (c) afordansi `_io_ui_lock/unlock` — Kosongkan/Export/Impor dinonaktifkan selama IO, dipulihkan sesuai state store.
- **FIX CI-2 D / P1** (`src/business/followup.py` `import_xlsx` + `src/ui_qt/views/followup_view.py`): status BERHASIL PALSU saat persist gagal — `import_xlsx` hanya men-set `last_save_error` (res["error"] tetap None) → view menulis "✓ Impor N baris" padahal followup.json TIDAK tertulis (baris hilang saat restart). Fix: hasil impor kini membawa `save_error` → view menampilkan dialog + status "⚠ Impor N baris KE MEMORI — gagal disimpan" (TANPA "✓"); `_on_clear` membaca `last_save_error` setelah `clear()` (⚠ "dikosongkan di MEMORI" bila gagal); `_refresh` menampilkan catatan "⚠ TIDAK TERSIMPAN" di label kartu (parity Tk `_consume_store_notes`; flag hidup sampai percobaan simpan sukses berikutnya — status jujur, bukan flash sekali).
- **FIX CI-2 E / P1** (`src/business/shared_state.py` `SharedPivotCache` + `src/ui_qt/views/deviasi_view.py` `work`): INVALIDASI TAK AMAN terhadap worker berjalan — `on_kategori_manual_changed` membersihkan cache bersama di TENGAH compute worker deviasi → worker lama menaruh pivot KATEGORI LAMA **kembali** SETELAH pembersahan (re-entry basi; kunci (data,h,lalu) tak bisa membedakan pra/pasca mutasi in-place) → refresh berikutnya cache-HIT pivot basi. Fix: **epoch anti re-entry** — `clear()` bump epoch; `put(epoch=...)` dari compute yang dimulai sebelum bump DITOLAK (hasil basi tak bisa masuk kembali); `get` hanya menyajikan entri generasi saat ini; `eng._cached_pivot` pun hanya ditulis bila hasil DITERIMA; worker menangkap epoch SEBELUM compute (di dalam `cache.lock`; backward-compat penuh: pemanggil Tk sinkron tanpa `epoch` tetap diterima).
- **FIX CI-2 F / CI** (`.github/workflows/release-windows.yml`): `test_kategori_stale_v32341.py` DULU YATIM — lulus lokal saat commit e42d6e4 tapi TIDAK PERNAH dijalankan CI mana pun (pola audit FIX-F test_filter_qt v3.23.36). Kini digerbangkan (step baru + py_compile) bersama suite baru `test_worker_inflight_v32341.py`.
- **TES BARU CI-2** (`test_worker_inflight_v32341.py`, 39 cek): §B struktur konsisten/fluktuatif_cells (pre-fix: GAGAL dgn traceback PERSIS CI) · §C unit epoch SharedPivotCache (6 cek: put epoch-basi ditolak · clear bump · backward-compat Tk) · §D/§E/§F in-flight kategori manual DEVIASI/NOMINAL/RADAR (broadcast SAAT worker berjalan — diperlambat deterministik: worker basi dibuang + recompute atas data termutasi; §D membuktikan anti re-entry: pivot final memuat KATEGORI BARU) · §G/§H radar dataset berganti/kosong saat worker jalan (§H pre-fix: baris lama "hidup lagi") · §I kunci IO follow-up (centang ditolak + dipulihkan · Kosongkan diblok · tombol nonaktif) · §J status jujur persist (tanpa "✓" palsu + label ⚠).
- **VERIFIKASI CI-2**: worker_inflight **39/0** (pre-fix: B1/B2 GAGAL traceback CI + suite gugur dini §C) · kategori_stale 25/0 · ui_qt 80/0 · funnel 87/0 · filter_check_hl 49/0 · mock ✓ · engine_parity 23/0 · calc_audit 71/0 · perf_parity 110/0 · followup_so 36/0 · deep_audit 49/0+1skip · setup_nominal 25/0 · filter_qt 39/0+2skip · sort_find 41/0 · filter_actions 27/0 · ui_layout 24/0 · saldo_source 73/0 · filter_order 26/0+2skip — ruff **143 = baseline** (nol isu baru; suite baru di per-file-ignores terdokumentasi) · py_compile bersih.
- **VERIFIKASI**: seluruh 25 suite 0 FAIL — kategori_stale **25/0** · ui_qt 80/0 (§O kategori manual utuh) · filter_qt 39/0+2skip · calc_audit 71/0 · perf_parity 110/0 · mock ✓ · ui_redesign 1820/0 · engine_parity 23/0 · followup_so 36/0 · deep_audit 49/0+1skip · dbs_kategori 25/0 · saldo_source 73/0 · find 42/0 · filter_order 26/0+2skip · ui_layout 24/0 · zoom_fit 38/0 · header_ux 34/0 · filter_column_deep 55/0+1skip · funnel 80/0+2skip · uiux_audit 21/0 · filter_actions 27/0 · sort_find 41/0 · filter_check_hl 49/0 · setup_nominal 25/0 · verify_benchmarks 84/0 — ruff **143 = baseline** (nol isu baru; test baru ditambahkan ke per-file-ignores terdokumentasi) · py_compile bersih · config.json valid — versi 3.23.41 == CHANGELOG teratas == README ×2.

## v3.23.40 — AUDIT PERF LANJUTAN: 9 FIX P0-P3 · FAST-PATH ⧩ NOMINAL 23× · BUKA TAB DEVIASI −20%

Permintaan user: "Deep audit dan fix dan push". Audit lanjutan (2 subagent paralel, 21 temuan) atas v3.23.39 menemukan sisa bottleneck: paint O(n²) tab Saldo Sistem Minus, hitung engine ganda di nominal, race double-compute antrean defer, filter kategori per-baris di radar, dan loop .loc per-pasangan di com_gap_map (2,79 s @900k). KONTRAK ZERO LOGIC CHANGE: seluruh fix dibuktikan identik via golden test ad-hoc + suite parity beku (110/0) + benchmark before/after HARI YANG SAMA (bukan lintas-sesi).

- **FIX-1 P0** (`nominal_view._render_minus`): set `konsisten_cells`/`fluktuatif_cells` dibangun SEKALI di luar closure `_row_colors` (dulu di DALAM → dibangun ulang per baris via `_row_colors_cached` = O(n×m) hash-set — freeze paint pertama ribuan baris). Keanggotaan set identik → warna baris identik.
- **FIX-2 P1** (`nominal_common` + `nominal_resto_engine._compute_resto`): `hitung_nominal_pairs` kini dihitung SEKALI dan DIBAGI ke `pasangan_tanpa_harga_global` + `agregasi_nominal_per_resto` via param `pairs` opsional (hanya bila filter kategori TIDAK mengubah df — default 'Semua'; bila filter aktif tiap fungsi menghitung sendiri, perilaku lama utuh) + memo `lookup_harga_pair` per kunci (barang, satuan-rekap) unik (barang sama berulang lintas ±30 resto; fungsi murni). Golden: output noharga/g/pairs IDENTIK (20k baris adversarial).
- **FIX-3 P1** (`nominal_view`): FAST-PATH klik ⧩ sub-tab Per Resto — sig input engine (id data/peta, H, kategori, mode saldo, file lalu) identik dgn compute sukses terakhir → jalankan ulang HANYA `_prepare_rows` di worker (t2/t3 tak tersentuh — input & filter mereka tak berubah). Probe 250k sintetis: **0,039 s vs 0,897 s jalur penuh (23×) dgn hasil render IDENTIK**; ganti H/kategori/mode → sig berbeda → jalur penuh otomatis; cache dicabut di load_data.
- **FIX-4 P1** (pivot · nominal · radar · rincian · in-selisih): GUARD IDENTITAS DATASET (pola deviasi v3.23.38) di `_on_data_ready_now` — dataset yang SUDAH dimuat (objek identik) tidak dimuat ulang; menutup race closure kembar antrean defer lintas run (data_ready run-2 saat antrean run-1 belum kosong → compute 2× dataset sama + reset ⧩ user).
- **FIX-5 P1** (`anomali_radar_view`): filter kategori daftar baris radar via SATU `kategori_match_mask` (`_kategori_filter_rows`; dulu `pd.Series([val])` + pipeline mask per baris ≈ 30-80 µs × n per klik kategori/⧩/popup). `kategori_match_mask` elementwise → keanggotaan per baris IDENTIK (golden 10 seleksi adversarial MATCH semua).
- **FIX-6 P2** (`com_analisa.com_gap_map`): VEKTORISASI matriks numpy + valid-mask per kolom dari SO asli (dulu `.loc[pair]` × 4 frame + loop hari `days.index(t−1)` O(days²) per pasangan — 2,79 s @900k). Median jendela tetap per-pasangan; iterasi & urutan output identik. Benchmark 377k: cache-hit path 0,230 → **0,016 s (14×)**; buka tab Deviasi @900k −20% (4,41 → 3,59 s). Parity §9 frozen-reference 10/10 PASS.
- **FIX-7 P2** (`models.sort`): kunci sort jalur parser (custom/parser-ID/kolom ✓) via `map_unique` unique-first (dulu `.map` Python per baris tiap klik sort — parser hanya utk nilai UNIK; parity test_perf_parity §6). Sort kolom ✓ di-astype(bool) supaya dtype infer `.map` asli terjaga.
- **FIX-8 P2** (`widgets.set_dataframe`): retensi `_wrap_cache` lintas set_dataframe DICOBA & DIGUGURKAN dgn bukti benchmark sama-hari (re-render filter TIDAK membaik +13% render-only; RAM peak +89 MB & final +115 MB — tekanan memori memperlambat paint/scroll). Keputusan: RAM terkendali menang. (Throttle drag-resize juga dicoba & digugurkan — kontrak settle-fit <30 ms test zoom W2; keduanya terdokumentasi di kode.)
- **FIX-9 P2** (`followup_view`): scan minus-merah per KOLOM vektor via `map_unique` (dulu PER SEL: 2× `list.index` + 2× `iat` + parse — ±33k parse + 66k list.index per refresh @ 500 baris). Semantik persis: highlight iff parse SUKSES dan < 0.
- **VERIFIKASI**: benchmark 900k before/after HARI SAMA (open_dev_tab −18,5% · compute −22,3% · scroll gap −17,5% · nominal activate −3,9% · sisa metrik ±noise ≤ ±7%) · RAM peak 828→868 MB (bounded cache, tanpa leak) · suite LENGKAP 0 FAIL di resolusi CI 1920×1080 (test_ui_redesign 1820/0 · parity 110/0 · engine 23/0 · ui_qt 80/0 · funnel 80/0 · zoom 38/0 · + seluruh suite regresi) · ruff kembali ke baseline 58 (nol isu baru) · py_compile bersih · probe `probe_fastpath_v32340.py` 8/0. JSON bukti benchmark after disimpan di `docs/benchmarks/views_qt_after_v32340.json` (DI LUAR `benchmarks/results/` — jangan menggeser pasangan bukti beku verify_benchmarks_v32315: glob after terakhir-alfabetis).

## v3.23.39 — CI FIX (2a-03): STATUSBAR BADGE ANTI-CLIP LINTAS FONT-METRICS

Push v3.23.38 → CI MERAH di TEPAT 1 cek dari 1.820 (test_ui_redesign 2a-03 @zoom 100%: "semua label utuh") — deterministik 2× (re-run attempt 2 gagal identik; 1.819 lainnya PASS). Analisis akar: kavitas badge kanan StatusBar = 34 − 2 (border) − 2×7 (pady tetap) = 18px — margin 0px terhadap reqheight `font(9)` (linespace+4). Sandbox: substitusi "times" (§69.B menukar family semua named font) → bitmap nimbus roman, linespace 14px → reqh 18 == 18 (lulus TIPIS, tak terdeteksi lokal). Runner ubuntu-latest: image bergeser antara run v3.23.37 (pagi — hijau) dan v3.23.38 (sore) — substitusi "times" kini keluarga DejaVu/Noto @scaling≈1.39 dengan linespace ≥15px → reqh 19 > 18 → `_nc69(_right_lbl)` False → badge ter-clip 1px. Cek 2a-03 bekerja SESUAI DESAIN (penjaga fix v3.9.59); yang rapuh adalah WIDGET: pady tetap dituning terhadap SATU lingkungan font.

- **FIX** (`src/ui/widgets.py` StatusBar): `_right_lbl.pack(side="right", padx=12, fill="y")` — label MENGISI kavitas penuh (32px @100%) → tak pernah clip selama linespace ≤ kavitas; teks tetap ter-center vertikal (Label men-center isinya — pusat sama 16px); bg sama dengan bar (C_CARD, bukan chip) → nol perubahan visual @100%; @200% teks kini benar-benar ter-center (dulu miring ke atas). `set_hint` (`_hint_lbl`, font(8), pady 7 — pola knife-edge sama) → `fill="y"` parity.
- **BUKTI**: probe instrumented (before: reqh 19 > h 18 → nc False — signature CI terekurasi PERSIS; after: h 32 ≥ reqh 19 → nc True) — robust di 9 family font × 5 nilai tk-scaling; suite penuh **1820/0** (2a-03 @100% 48/34 + @200% 96/68 lulus).
- **Sengaja tak diubah**: Toolbar (kavitas 32px vs font(13) reqh ±22-24 — margin aman); frame kiri StatusDot (kavitas 20px ≥ 19 — aman, tak di-cek 2a-03); chip versi Toolbar (bg #1e293b — bukan knife-edge).
- **VERIFIKASI**: test_ui_redesign 1820/0 · ruff nol isu baru · py_compile bersih — versi 3.23.39 == CHANGELOG teratas == README ×2.

## v3.23.38 — LAZY TABS: MUAT SAAT TAB DIBUKA · SETTLE PASCA-PIPELINE −88% · RAM TURUN

Permintaan user: "Audit performance juga dan fix dan push". Audit lanjutan atas v3.23.37 menemukan sisa beban terbesar di lapisan VIEW: pasca pipeline (set_dataset → data_ready), SELURUH 7 view ber-compute berat SEKUENSIAL (busy-gate antrean defer) meski tab-nya TIDAK PERNAH DIBUKA user — profil benchmark 900k: 12,552s antrean settle. Kini hanya tab AKTIF (hasil auto-switch 🧮 Pivot — parity Tk notebook.select) yang termuat seketika; view lain menunda sampai tab dibuka. KONTRAK ZERO LOGIC CHANGE: hasil per view IDENTIK — hanya WAKTUNYA yang bergeser; dibuktikan test_engine_parity 23/0 (perilaku + nilai Tk↔Qt identik) + seluruh suite 0 FAIL.

- **LAZY TABS** (`src/ui_qt/views/common.py` + 6 view): helper baru `should_load_now(view)` — True bila view TERLIHAT atau = HALAMAN TAB AKTIF di rantai ancestor (menutup celah window MINIMIZED/obscured: restore window tak memicu currentChanged — tab aktif yang menunda tak akan pernah termuat). Slot `_on_data_ready_now` tiap view (pivot · deviasi GR+PCS · radar · in-selisih · nominal · rincian) bila tersembunyi kini menandai `_pending_load` (BUKAN compute); `on_shown()` menuntaskannya via `_on_data_ready_now(force=True)`. v3.23.38b: force memuat LANGSUNG tanpa re-check `should_load_now` — re-check membuat defer TAK BERUJUNG bila on_shown dipanggil programatik tanpa switch tab (parity engine §4 memanggil on_shown langsung; terbukti probe instrumented: worker tak pernah start → tabel 0 kolom). Tambahan in_selisih: on_shown jatuh ke cek `_dirty` (load_data-nya meng-gate `_refresh` pada isVisible() — parity Tk; tanpa fall-through, `_dirty` yang barusan disetel tak pernah dikonsumsi → `_cached_base` tak pernah dihitung).
- **SNAP TANGGAL H di titik data-arrival** (`src/ui_qt/state.py` set_dataset): dulu H di-snap deviasi_view.load_data (eager); tanpa ini radar/nominal yang dibuka SEBELUM tab deviasi akan compute dengan H basi. Snap dipindah ke set_dataset — fungsi murni sama (`_default_h_from_data`, tanpa self), guard preset_locked sama, `set()` same-value no-op (tak ada broadcast ekstra); gagal snap ≠ gagal run (pola _load_view).
- **PERF unique-first view-layer** (pola v3.23.37 diterapkan ke sisa hotspot; hasil himpunan IDENTIK — hanya bergantung nilai unik): combo KATEGORI radar `_populate_kategori` · combo NAMA RESTO kartu config (300k+ baris di-stringify penuh) · combo rincian_po (6 kolom) · `_apply_default_kategori` in_selisih (`astype(str).str.strip()` full-kolom + `(vals==v).any()` per nilai → dict-seen ORDERED — urutan kemunculan pertama dipertahankan supaya `_dev[0]` IDENTIK dgn `vals.unique()` lama).
- **BUKTI BENCHMARK** (benchmark_views_qt.py — instrumen disesuaikan kontrak lazy, IDENTIK kedua sisi; before = git worktree HEAD v3.23.37) @900k (899.496 baris, offscreen, 2-core): settle pasca-pipeline **12.552 → 1.519s (8,26× · −88%)** · first render tab aktif 1.965 → 1.519s · event-loop maxgap first render 0.64 → 0.224s · **peak RSS 920.3 → 829.5MB (−10%) · final RSS 676.5 → 537.8MB (−20%)** · pass2 pindah tab murni 0.021–0.028s → 0.021–0.030s (TANPA regresi — janji "perpindahan tab cepat" utuh). BIAYA YANG DIPINDAHKAN (bukan dihilangkan — diukur jujur, satu kali per tab): pertama-buka dev_gr 0.076 → 4.45s (compute 3.656 + render 0.169) · pertama-buka nominal 2.74 → 4.057s. Steady-state TAK BERUBAH: rerender cache 0.352 → 0.341s · filter 0.825 → 0.817s · sort 0.154 → 0.150s · scroll 0.863 → 0.849s · pivot 0.343 → 0.325s.
- **TES disesuaikan kontrak lazy** (prekondisi; SEMANTIK cek tak berubah — bukan pelemahan): test_ui_qt E0 baru (pasca pipeline tab aktif = pivot auto-switch; deviasi tersembunyi MENUNDA muat) + E1/E2 buka-tab; R10 buka tab radar dulu (data None → `_refresh` early-return DI GARIS data-kosong, sebelum cabang antrean); G1 ui_layout buka tab sebelum sampel (df2); Z15 zoom tunggu muat TUNTAS sebelum snapshot (worker yang mendarat di tengah siklus zoom = data berubah BUKAN karena zoom); filter_qt/column_deep/funnel/actions/deep_audit: `go_tab` + `wait_settled` setelah `set_dataset` (auto-switch kembali ke pivot tiap data_ready → view tersembunyi tanpa go_tab tak pernah memuat — tabel basi); deep_audit: `wait_settled` menggantikan `pump(30)` kadung (180/180) + drain QThread sebelum close (closeEvent membuka dialog MODAL bila ada worker hidup — di offscreen tanpa user = deadlock tanpa HASIL).
- **Sengaja TIDAK diubah** (dengan alasan — keputusan audit): (1) auto-switch 🧮 Pivot pasca set_dataset (parity Tk notebook.select — lompatan tab tetap terjadi; kini justru memindahkan beban ke tab yang dituju); (2) desync tampilan combo kategori pasca ✕ Reset (`_reset_filter` tak menyentuh `_cb_kategori` — pre-existing, tak digagalkan suite mana pun; §F lulus via jalur load); (3) dialog modal closeEvent (desain v3.23.36 untuk user nyata; suite wajib drain worker dulu — deep_audit kini drain).
- **VERIFIKASI**: seluruh suite 0 FAIL — ui_qt 80/0 (E0 baru) · engine_parity **23/0** · filter_qt 39/0+2skip · column_deep 55/0+1skip · funnel 87/0 · filter_actions 27/0 · deep_audit 49/0+1skip · filter_check_hl 49/0 · ui_layout 24/0 · zoom_fit 38/0 · verify_benchmarks 84/0 — ruff ≤ baseline · py_compile bersih — versi 3.23.38 == CHANGELOG teratas == README ×2.

## v3.23.37 — AUDIT PERFORMANCE: UNIQUE-FIRST KATEGORI MASK · NORMALISASI FAKTORIZE · COMBO UNIK

Permintaan user: "Audit performance juga dan fix dan push". Audit performa berbasis profil (cProfile pipeline 300k end-to-end + profil Qt MainWindow set_dataset 273k offscreen) atas v3.23.36 — menemukan SATU pola dominan: **normalisasi string pandas full-kolom** (`astype(str).str.strip().str.upper()/.str.lower().isin()`) dijalankan berulang atas 273k–900k baris padahal hasil hanya bergantung **nilai unik** (±40 kategori / ±4 satuan / ±36 barang). Seluruh fix memakai pola **unique-first factorize** yang sudah terbukti sejak v3.23.15 (`_norm_pair_key_series`/`map_unique`) — predikat murni dijalankan HANYA untuk nilai unik, hasil dipetakan balik per baris via fancy-index numpy (C-level). KONTRAK ZERO LOGIC CHANGE: hasil per-baris EKSAK identik — dibuktikan test_perf_parity §11 BARU (110 PASS) + fingerprint pipeline 299.124 baris IDENTIK byte-per-byte (baris per JENIS · KPI audit 2 varian · Kode IT/RI · rekap_barangs) sebelum vs sesudah.

- **PERF mask kategori unique-first** (`src/pipeline/helpers.py`): helper baru `_kat_unique_mask` (factorize → predikat per nilai unik → bool map-back; baris NA dihitung per-baris persis jalur `.map` skalar; fallback jalur vectorized asli bila factorize gagal — series non-standar/tak-hashable). Dipakai `kategori_blank_mask` (profil: ±0,35s/panggil @273k) · `kategori_filter_mask` (±0,2s) · `kategori_match_mask` cabang passthrough & exact (0,42s) — ketiganya dipanggil BERULANG per refresh filter di `deviasi_engine` (≥5 titik) + `pivot_engine` + view nominal. `kategori_has_default_values` kini `dropna().unique()` dulu (profil: 0,25s ×2 view → ~1ms) — `any(isin)` hanya bergantung nilai unik. Name series dipertahankan (paritas `.str.isin()`/`==` yang mewarisi name — ketemu oleh §11 empty-series check).
- **PERF `_rekap_barangs` unique-first** (`src/main.py`): set-comprehension lama memanggil `norm_nama_barang_key` **74.480×** (tiap baris rekap SO @300k; ±223k @900k) padahal hasil akhirnya `sorted(set(...))` — kini `pd.unique` (satu pass hash C) → norm hanya ±36 nilai unik. Set hasil IDENTIK.
- **PERF `_kode_it_ri_map` map_unique** (`src/pipeline/fn_audit.py`): loop lama memanggil `norm_nama_resto_key` + `_po_nomor_str` + `norm_nama_barang_key(_po_nomor_str(...))` + `_po_nomor_str` PER BARIS detail IN (9.800×4 @300k; ±30k×4 @900k) — kini tiga kolom dinormalisasi via `map_unique` (paritas per-elemen `.map` skalar) lalu loop tinggal operasi dict murah (skip-condition & dedupe orde tetap sama). Dict out IDENTIK.
- **PERF combo filter pivot unique-first** (`src/ui_qt/views/pivot_view.py` `_populate_filters`): set-comprehension `{str(x) for x in df[col].dropna()}` men-stringify SELURUH baris (273k × 3 kolom × 2 `str()`/baris) — kini `.dropna().unique()` dulu lalu stringify ±puluhan nilai (RESTO · SOURCE KIRIMAN · KATEGORI). Set hasil IDENTIK.
- **PERF satuan com_analisa factorize** (`src/business/com_analisa.py` `_build_matrices`): `d["SATUAN"].fillna("").astype(str).str.strip().str.upper()` full-kolom (±0,15s per build @300k) → factorize + `str(u).strip().upper()` per ±4 nilai unik + map-back (kode -1 → `""` eksplisit — persis semantik `fillna("")`). Kolom `_sat` per-baris IDENTIK (matriks com/acr/so_pres/sa_pres tak berubah).
- **TES §11 BARU** (`test_perf_parity.py`): frozen-reference VERBATIM pra-v3.23.37 untuk keempat fungsi kategori — 60 trial adversarial × 10 seleksi (blank/gabungan/legacy 'Deviasi'/exact/'(All)'/None/''/'100383') + seri kosong + semua-NA + big-300k+NaN dengan **guard perf** (live ≤ 1,05× ref; terukur 0,143s vs 0,394s = 2,7× lebih cepat).
- **BUKTI BENCHMARK** (benchmark_views_qt.py, dataset sintetis 299.646 baris, offscreen, mesin sandbox 2-core): pivot render 0,471→0,278s (**−41%**) · sort desc+asc 0,264→0,153s (**−42%**) · tab nominal 1,072→0,900s (−16%) · tab proses 0,200→0,127s (−36%) · event-loop maxgap first render 0,426→0,223s (**−48%** — jeda beku UI terbesar berkurang separuh) · peak RSS 500,1→479,4MB (−4%). Pipeline end-to-end wall-time netral (3,7–4,1s @300k — didominasi I/O Excel; pengurangan 74k+39k panggilan Python per run terasa di CPU & membesar linier di skala 900k). Rerender/cache-hit & filter-render tak berubah (jalur itu sudah di-cache sejak v3.23.4/v3.23.6 — bukan klaim ganda).
- **Sengaja TIDAK diubah** (dengan alasan — keputusan audit): (1) `build_audit_rekap` engine loop baris-murni (port 1:1 macro VBA — penulisan ulang vektor berisiko mengubah semantik klasifikasi; profil 0,3s/2-panggil bukan kontributor dominan); (2) `iterrows` di `nominal_common`/`rincian_po_engine`/`in_selisih_view`/`fn_4109` — semuanya di frame GRAUP KECIL (per pasangan/dokumen, bukan per baris append1); (3) `_katval_shared` string ops penuh — sudah ter-cache lintas GR↔PCS sejak v3.23.6 (sekali per dataset); (4) dua `pivot_table` `_build_matrices` — pandas-internal, digantikan risiko perubahan hasil com.
- **VERIFIKASI**: seluruh suite 0 FAIL — ui_qt 78/0 · mock ✓ (fingerprint append1/audit IDENTIK) · perf_parity **110/0** (§11 baru) · saldo_source 73/0 · engine_parity 23/0 · calc_audit 71/0 · filter_qt 39/0+2skip · sort_find 41/0 · filter_check_hl ✓ · filter_order 26/0+2skip · filter_actions 27/0 · find 42/0 · header_ux 34/0 · filter_column_deep ✓ · dbs_kategori 25/0 · followup_so ✓ · ruff 143 ≤ baseline 201 (nol isu baru) · py_compile bersih — versi 3.23.37 == CHANGELOG teratas == README ×2.

## v3.23.36 — DEEP AUDIT & FIX 7-AREA PARALEL: RACE settings.json · ABORT SHUTDOWN Qt · GUARD WORKER · CENTANG PASCA-SORT · CLOSURE BENCHMARK · GUARD CI

Permintaan user: "DEEP AUDIT ALL DAN FULL SEBAR AGENT UNTAUD AUDIT REPO INI DAN FIX DAN PUSH". Audit menyeluruh 7 area paralel (benchmarks · pipeline · business · UI Tk · UI Qt · CI/root · tests/hygiene — 7 agent audit + 6 agent fix) atas v3.23.35; semua temuan diverifikasi dengan repro runnable sebelum difix, dan dua temuan yang ternyata kontrak teruji (bukan bug) direvert demi zero-regression.

- **FIX race read-modify-write settings.json** (`src/business/shared_state.py`): 7 saver (acr_threshold/com_ambang/saldo_sistem_mode/cek_ringkas/drastis_ambang/manual_ambang/h_preset) dulu MEMBACA file di LUAR `_SETTINGS_LOCK` lalu menulis di dalamnya — dua thread yang menyimpan key BERBEDA bersamaan saling menelan update (repro barrier 2-thread: 146/150 trial kehilangan satu key). Kini read+mutate+write dalam SATU critical section (repro 0/150; stress 7-thread semua key 0/100); abort-on-file-korup dan ekspresi nilai tiap saver tak berubah.
- **FIX abort proses saat keluar app** (`src/ui_qt/app.py` closeEvent): dulu `cancel()` + `w.wait(5000)` yang return-nya DIABAIKAN — stop-checkpoint pipeline hanya antar-baca-file, satu read besar (±900k baris) mudah >5 detik → QThread destroyed while still running → SIGABRT "QThread: Destroyed while thread is still running" (terbukti eksperimen exit 134). Kini drain kooperatif: potongan `wait(200)` + `processEvents()` per worker hingga selesai dgn deadline total 15 detik; bila masih ada yang hidup → WARNING log + info "tutup jendela lagi" + `event.ignore()` (jendela TIDAK pernah dihancurkan saat thread hidup). Flag re-entrancy menahan klik-X kedua saat drain memompa event.
- **FIX guard worker in-flight 5 lokasi** (`src/ui_qt/app.py` `_run_export_to` · `views/followup_view.py` export+import SATU attr `_worker` · `views/pivot_view.py` · `views/in_selisih_view.py`): trigger ganda (mis. Ctrl+E beruntun) menimpa worker masih-hidup → closeEvent sweep meleset (kelas abort di atas) + export/import bersamaan mutasi dict rows sama (RuntimeError dict changed size during iteration) + dua export path sama menulis tmp identik. Kini guard liveness pola config_view (info Indonesia + return) sebelum dialog file; jalur first-run (worker None/selesai) tak tersentuh.
- **FIX centang ✓ follow-up HILANG saat "✕ Tanpa Urutan"** (`src/ui_qt/models.py`): `sort()` me-detach df (assign→sort_values→reset_index) sementara `setData`/`set_check_state` menulis kolom ✓ HANYA ke copy terurut — snapshot pra-sort `_src_df` menyimpan nilai basi, sehingga centang yang dibuat saat terurut LENYAP begitu urutan asli dipulihkan (terbukti eksperimen). Kini sort() merekam permutasi `_df_to_orig` (kompos lintas sort beruntun; index non-unique → write-through dimatikan aman, bukan salah-baris) dan setiap tulis ✓ memetakan baris tampilan → baris sumber (bounds-guarded); dataChanged/emisi sinyal tak berubah.
- **FIX jendela mikro cleanup `_worker`** (`src/ui_qt/views/process_view.py`): done-slot men-null-kan `self._worker` SEBELUM sinyal `finished` terbit — closeEvent bisa tak menemukan worker yang masih hidup. Kini clear dipindah ke handler `finished` (hanya bila `sender() is self._worker`); `_on_stage_log` di-guard `is_running` (flush log akhir worker tak membangkitkan label stage pasca-run).
- **FIX spinner abadi kartu kategori manual** (`src/ui_qt/views/config_view.py`): handler except terluar mengubah label status TANPA `_kat_busy_off()` — indikator sibuk nyangkut selamanya bila apa pun gagal antara bump `_kat_gen` dan worker start. Kini kontrak no-eternal-spinner tertutup di semua jalur.
- **FIX mapping display→source** (`src/ui_qt/widgets.py`): `install_iid_tooltip` memakai baris TAMPILAN langsung ke `df.iat` (salah-baris begitu tabel ber-separator memakai helper generik — kini `model.source_row` ala `_install_cek_tooltip`, identity fallback); scan numeric hard-floor mengiterasi `len(df)` (baris SUMBER) tapi memanggil `text_at` baris TAMPILAN — grup separator memotong sampel data AKHIR (invariant digit-tak-elided v3.23.14 bisa pecah di tabel ber-separator — kini iterasi `model.rowCount()` + pemetaan source).
- **FIX cache pivot basi pasca KATEGORI manual** (`src/ui_qt/views/deviasi_view.py`): hook `on_kategori_manual_changed` membersihkan cache COMBO saja padahal `apply_live` memutasi `append1_df["KATEGORI"]` IN-PLACE (identitas objek sama — semua cache identitas tak melihat perubahan) → filter KATEGORI Deviasi GR/PCS memakai `SharedPivotCache` basi. Kini shared cache ikut di-clear (parity invalidasi Tk).
- **FIX closure benchmark F821 ×10 + B023 ×13** (`benchmarks/engine_bench.py` — SATU-SATUNYA sumber F821/B023 seluruh repo): `del df, num, fmt_s, names` di ujung loop meracuni 10 referensi lambda/def (potentially-unbound) + 13 tangkapan loop-variable. Kini setiap variabel bebas di-bind sebagai default arg (nilai tertangkap saat def — pola `lambda v=view` yang sudah dipakai benchmark_views_qt); `del` dipertahankan; semantik identik (dry-run penuh 11 benchmark exit 0, digest identik dgn hasil ter-commit).
- **FIX input & hygiene benchmark**: `--scales` spasi/typo → KeyError mentah (kini strip + validasi + pesan pilihan-valid); `--reps 0`/negatif → `round(None)` TypeError (kini clamp min 1); `--out` nama-file-polos → `makedirs("")` crash (kini guard dirname kosong — 3 script); mkdtemp export `benchmark_views.py` tak pernah dibersihkan (kini rmtree di jalur normal); monkeypatch `_fu._BASE` benchmark_views_qt TIDAK efektif (shim followup men-resolve lewat fungsinya sendiri — kini patch resolver shim + `_BASE` business, write followup benchmark BENAR-BENAR terisolasi tmpdir; sebelumnya nyasar ke base dir app); fingerprint.py import pandas mati (F401) + duplikat sys.path.insert dihapus.
- **FIX fallback .xlsb menyesatkan** (`src/pipeline/helpers.py` `fn_buka_sheet` · `src/pipeline/fn_9901.py`): retry openpyxl TANPA engine utk `.xlsb` pasti gagal (openpyxl tak dukung .xlsb) dan MENIMPA error ASLI calamine/pyxlsb dgn ValueError generik. Kini `.xlsb` re-raise error asli (helpers) / retry pakai `_xlsb_engine()` bila ada, tanpa engine → skip sheet dgn error asli (fn_9901); except mati `sheet_names = [0]` dihapus (jalur tak mungkin raise — `_list_sheet_names` menelan error internalnya).
- **FIX pola periode MM-YYYY nama file** (`src/pipeline/fn_rekap_mentah.py`): "rekap 10-2026.xlsx" tak dikenali (validasi periode v3.23.34 degrade senyap "unverified"). Kini pola ke-4 mirror `_period_key_4109` (bulan 1..12 + anti false-positive rentang hari); semua kasus lama byte-identik.
- **FIX SettingWithCopy** (`src/pipeline/rincian_po.py`): subset row tanpa `.copy()` lalu assignment kolom → warning pandas; kini `.copy()` (pola yang sudah dipakai baris lain).
- **FIX bocor kolom Tanggal ganda** (`src/pipeline/append1.py` LANGKAH 9): cabang `SOURCE DATA` merge `src_map` PENUH sementara else-branch sudah subset — bila final tanpa "Tanggal", kolom Tanggal milik src_map BOCOR ke output (kebocoran kontrak schema). Kini kedua cabang subset persis `_merge_on + ["SOURCE DATA"]`; jalur normal byte-identik.
- **FIX guard baris Tanggal NA** (`src/pipeline/append1.py`): tanggal tak ter-parse (string rusak → NaT) menghasilkan Int64-ber-NA yang MEMATIKAN matrix pivot view (`np.where` pd.NA ambiguous) padahal konsumen view memang membuang baris tanpa hari (perilaku lama tgl_range_mask). Kini baris demikian dibuang di choke-point pipeline + `[Append1] WARNING:` (format kontrak _PIPELINE_WARN_RE); output identik saat semua tanggal valid.
- **FIX import mati F811** (`src/ui/followup.py`): `FollowUpStore` di-impor baris 27 lalu DIIRI-shadowing oleh subclass :45 (kontrak monkeypatch test) — import pertama adalah kode mati; dihapus (subclass + kontrak utuh).
- **HARDEN grab_set popup Windows** (`src/ui`: details_popup · deviasi_popup · in_selisih_view · app._kategori_dialog): `grab_set()` telanjang di `__init__` pada Toplevel BELUM viewable — klasik "grab failed: window not viewable" di Windows/Tk8.6 membatalkan konstruktor popup (Xvfb/Tk9 toleran → suite tak bisa tangkap). Kini `contextlib.suppress(tk.TclError)` pola `_take_grab`/refresh_sources yang sudah baku di repo.
- **FIX clipboard X11 popup** (`src/ui`: details_popup · deviasi_popup · in_selisih_view): copy Nomor/Nomor PO di-anchor ke popup singkat — di X11 konten LENYAP begitu popup ditutup sebelum paste (Windows produksi tak pernah melihat efeknya). Kini operasi clipboard di-jangkar ke root app (pola app.py copy log); signature publik tak berubah.
- **HYGIENE timer & teardown Tk**: after() tak dibatalkan saat widget hancur (refresh pivot 60ms · `_render_after` followup_view · tooltip notebook `NotebookTabTooltips`) + timer flash details/deviasi tanpa `<Destroy>`-cancel — kini id dicatat & dibatalkan (pola `_cancel_flash` in_selisih); swap global stdout/stderr kini DIPULIHKAN di `_on_close_window` (guard identitas — instance app berikutnya tak tertimpa restore).
- **GUARD CI** (`.github/workflows/release-windows.yml`): step guard statis `branches: [main]` tepat 2× (anti-regresi trigger — filter pernah tampak korup saat inspeksi visual; guard membuatnya mustahil senyap); ruff gate kini tak mati saat "All checks passed!" (N=0 — dulu ekstraksi kosong → fail membingungkan begitu baseline mencapai nol); suite yatim `test_filter_qt.py` (39 cek offscreen — async race + cache invalidation) kini DIGERBANGKAN + masuk py_compile; guard tag↔APP_VERSION di build-windows (EXE salah-stamp tak bisa rilis; dispatch → skip informatif); concurrency group (run duplikat sama-ref saling meniadakan; build TAG tak pernah dibatalkan).
- **HARNESS LOKAL** (`run_tests.sh`): +5 suite (test_engine_parity · test_filter_actions_v32312 · test_setup_nominal_v32313 · test_sort_find_v32325 · test_filter_qt) — dulu "hijau lokal" tak berarti hijau CI (4 suite hanya dijalankan CI); label header harness disegarkan.
- **.gitignore**: `.ruff_cache/` dibuang; negasi PNG diancor ke `stock-monitoring-python/docs/**` (dulu `!docs/**` menunjuk folder root yang tak ada — hasil screenshot_ui_qt tak pernah bisa di-commit walau whitelist).
- **Temuan audit yang SENGAJA TIDAK difix (ternyata kontrak teruji — keputusan owner)**: (1) `to_datetime_robust` numerik kecil 1..31 → 1970-01-01 ternyata kontrak EKSPLISIT suite §39 + golden mock 9901 (ubah = ubah kalibrasi goldens — di-revert di patch ini; rekomendasi: ganti mock `create_mock_9901` ke datetime sungguhan + re-freeze); (2) idiom `fmt == fmt` NaN-unsafe di `filter_disp_mask` dikunci FROZEN-ref test_perf_parity §7 (rekomendasi: re-freeze saat refactor berikutnya); (3) key benchmark `radar_flow_rows` berisi digest (rename menuntut sinkron 2 JSON ter-commit + tools summarizer); (4) urutan popup radar (-count, name) menyimpang dari kontrak alfabetis v3.23.30 (keputusan UX); (5) `business/followup._notify_recovery` masih lazy-import tkinter (sisa decoupling P1 — pindahkan dialog ke layer view); (6) `to_datetime_robust` guard numerik-murni di luar jendela serial (implementasi sempat masuk, di-revert bersama kontrak §39).
- **VERIFIKASI**: seluruh suite 0 FAIL — ui_redesign 1820/0 · mock ✓ · calc 71/0 · perf_parity 104/0 · ui_qt 78/0 · filter_qt 39/0+2skip (BARU digerbangkan) · layout 24/0 · zoom 38/0 · header_ux 34/0 · filter_column_deep 55/0+1skip · funnel 87/0 · uiux 21/0 · filter_check_hl 49/0 · followup_so 36/0 · dbs_kategori 25/0 · deep_audit 49/0+1skip · filter_order 26/0+2skip · sort_find 41/0 · find 42/0 · saldo_source 73/0 · engine_parity 23/0 · filter_actions 27/0 · setup_nominal 25/0 · verify_benchmarks 84/0 · smoke run_app 23/23 · compileall bersih · ruff 143 ≤ baseline 201 (F821 10→0 · B023 13→0 · F811 1→0 · F401 −1) — versi 3.23.36 == CHANGELOG teratas == README ×2.

## v3.23.35 — NORMALISASI LABEL NAMA RESTO: KODE SETELAH TITIK TERAKHIR

Audit regresi dari workbook Rekap Mentah pilihan menemukan satu format resto bertingkat, misalnya `B.1.003.JBGHAS`, tetap tampil dengan prefiks sementara resto lain tampil sebagai kode enam huruf. Penyebabnya: kunci pencocokan sudah dinormalisasi ke segmen terakhir, tetapi peta nama perwakilan menyimpan nilai mentah dari sumber prioritas.

- **FIX label NAMA RESTO** (`src/pipeline/append1.py`): `_pair_key_reps` kini menerima normalizer label perwakilan secara opsional. Peta `NAMA RESTO` memakai `norm_nama_resto_key_series` untuk nilai label sekaligus kunci, sehingga `B.1.003.JBGHAS` → `JBGHAS`, `B.1001.MLGPAR` → `MLGPAR`, dan `1234.CKGPAH` → `CKGPAH`.
- **Batas perubahan**: prioritas frame pertama tetap dipertahankan; nilai null tetap null; normalisasi kunci tidak berubah; pemanggilan peta Nama Barang tidak memberi normalizer label sehingga ejaan nama barang tetap seperti sebelumnya. Tidak ada perubahan rumus running stock, penggabungan data, atau dispatch Folder/File.
- **Tes regresi**: `test_saldo_source_v32332.py` menambahkan pemeriksaan alias prefiks/bertingkat, kode resto polos, preservasi null, dan kontrak label Nama Barang yang tidak berubah.

## v3.23.34 — HARDEN MODE FILE SALDO SO: VALIDASI PERIODE · EMPTY GUARD · SHEET PRIORITAS

Audit lanjutan berdasarkan log aplikasi pengguna. Mode File sebelumnya telah membaca workbook pilihan, tetapi belum memastikan periode nama file cocok dengan periode transaksi IN dan hasil kosong masih dapat diteruskan. Perbaikan ini mempertahankan perilaku default Folder serta rumus running stock.

- **Validasi periode file terhadap periode transaksi IN**: build_append1 memuat data IN lebih awal, memperoleh periode melalui detect_data_period, lalu meneruskannya ke query_full_rekap_mentah_so dan fn_rekap_mentah_file. Bila nama file secara eksplisit memuat bulan/tahun Indonesia/Inggris atau format YYYY-MM dan berbeda dari periode IN, pipeline berhenti dengan pesan yang menyebut kedua periode. Nama file tanpa periode yang dikenali tetap didukung, tetapi log memberi WARNING; periode tidak ditebak dari jam sistem.
- **Empty guard**: sheet Rekap Mentah yang cocok schema tetapi tidak menghasilkan baris SO/BARANG MASUK bernilai kini menyebabkan RuntimeError, bukan DataFrame kosong yang kemudian bisa terlihat seperti proses berhasil dengan hanya data bulan lalu.
- **Sheet prioritas**: sheet REKAP MENTAH yang valid tetapi kosong setelah filter tidak digantikan otomatis oleh sheet backup. Ini mencegah backup/periode ambigu masuk diam-diam. Sheet alternatif tetap dapat dipakai ketika sheet prioritas tidak ada atau tidak cocok schema.
- **Validasi identitas**: baris yang memiliki kuantitas tetapi tanpa NAMA RESTO atau NAMA BARANG yang valid ditolak sebelum running stock.
- **UI lebih jujur**: tanda File ditemukan kini menjelaskan bahwa struktur, identitas, dan kecocokan periode diperiksa ketika Proses dijalankan; bukan mengesankan bahwa isi workbook sudah diverifikasi saat memilih path.
- **Urutan query**: IN dibaca lebih awal hanya untuk mendapatkan periode transaksi; urutan penggabungan sumber, prioritas data, dan rumus perhitungan tidak diubah.
- **Tes tambahan**: periode nama file cocok/tidak cocok/tidak tersedia, hasil kosong pasca-filter, dan sheet prioritas kosong dengan backup berisi. Fixture tetap sintetis; workbook produksi pengguna belum tersedia untuk regression test nyata.
- **FIX CI TIMEOUT — teardown UI offscreen** (`test_ui_layout.py`): setelah seluruh pemeriksaan §J, tes kini menunggu worker yang masih hidup, melaporkan worker yang belum selesai, dan otomatis menjawab konfirmasi close hanya selama teardown offscreen. Ini mencegah `QMessageBox.question` menunggu interaksi yang tidak tersedia di runner headless; perilaku close aplikasi desktop normal tidak diubah.

## v3.23.33 — DEEP AUDIT & FIX SUMBER SALDO SO (v3.23.32): PARITY FILTER SHEET 'LALU' · MEMORI · LABEL REFRESH

Permintaan user: "deep audit dan fix ya atas fitur baru ini dan audit yang lain juga dan fix, push to git hub repo stock monitoring". Audit menyeluruh fitur Sumber Pengambilan Saldo SO (v3.23.32) + verifikasi penuh semua fitur lain (seluruh suite).

- **FIX FUNGSIONAL — PARITY filter nama sheet 'LALU' (`fn_rekap_mentah_file`)**: jalur FOLDER selalu memfilter sheet fallback ber-nama "LALU" (v3.9.42: mode berjalan SKIP "LALU", mode lalu HANYA "LALU") — tetapi jalur FILE membaca SEMUA sheet ber-schema. Akibatnya: workbook terpilih TANPA sheet `REKAP MENTAH` persis tetapi BERSHEET schema `SO BULAN LALU` → **data bulan LALU masuk Saldo SO BERJALAN senyap** (hal yang justru dicegah di jalur folder). Kini sheet fallback non-`REKAP MENTAH` difilter nama LALU identik `_read_combined_rekap` (berjalan: skip LALU · lalu: hanya LALU); sheet prioritas `REKAP MENTAH` tetap kandidat apa pun namanya (parity file per-resto jalur folder yang tak pernah terfilter); sheet yang di-skip DISEBUT di log (`[INFO] fn_rekap_mentah_file: N sheet 'LALU' di-skip…`) DAN di pesan error `RuntimeError` (`Sheet di-skip filter bulan (N): …`) — user yang memilih file yang salah langsung paham kenapa sheet-nya tidak dipakai, bukan error membingungkan "tidak ada sheet ber-schema".
- **FIX MEMORI — `raw = None` pasca `_promote_at` (`fn_rekap_mentah_file`)**: jalur combined (`_read_combined_file`) membebaskan frame mentah workbook penuh SEBELUM `_combined_to_long`; jalur file lupa — workbook 50k+ baris tetap hidup sepanjang konversi (puluhan MB terpakai sia-sia). Kini parity penuh.
- **FIX LABEL — info bar dialog ↻ Refresh File Sumber (`refresh_sources.py _update_state`)**: baris `Saldo SO · File Rekap Mentah` yang missing (path belum diisi / file hilang) dulu dilabeli **"folder hilang"** (menyesatkan). Kini akurat: `⚠ N folder hilang + M file Saldo SO hilang/path belum diisi` — folder dan file dibedakan.
- **AUDIT SELURUH RANTAI FITUR (tanpa temuan lain)**: dispatch XOR `queries.py` (mode file = folder tak tersentuh · RekapLalu selalu folder · error diteruskan tanpa fallback) ✓ · validasi reader (path kosong / hilang / non-Excel / .xlsb tanpa engine / tanpa schema — semua RuntimeError Indonesia) ✓ · propagasi error ke UI (`worker.failed → process_view._on_failed → error_box` dialog ramah) ✓ · konsumen downstream (`build_audit_input` bebas asumsi path folder; KATEGORI/SATUAN/SOURCE DATA dibawa identik — parity §F) ✓ · config keys defensif (tipe salah → peringatan + default) ✓ · UI kartu (radio/Browse/validasi live/persist/Reload/konfirmasi) ✓ · dedup refresh sources ✓ · CI workflow trigger `push/pull_request → main` terverifikasi VALID (dugaan rusak = artefak tampilan, dibuktikan via hash-object git identik + base64 dump).
- **VERIFIKASI:** test_saldo_source_v32332 DIPERLUAS **59 → 64/0** (§B BARU: B20 mode berjalan + workbook hanya sheet 'LALU' ber-schema → RuntimeError menyebut sheet di-skip (data bulan lalu TIDAK bocor senyap) · B21 sheet prio `REKAP MENTAH` + `SO BULAN LALU` → data dari sheet PRIO jumlah eksak · B22 mode lalu → HANYA sheet 'LALU' dibaca (non-LALU di-skip; Attribute negatif 25..31) · B23 baca ulang pasca-fix memori hasil identik; §D BARU: D8 info bar dialog membedakan 'folder hilang' vs 'file Saldo SO hilang') · SEMUA suite LULUS 0 FAIL (ui_redesign 1820/0 · mock ✓ · calc 71/0 · perf_parity 104/0 · ui_qt 78/0 · layout 22/0 · zoom 38/0 · header_ux 34/0 · filter_column_deep 55/0+1skip · funnel 87/0 · uiux 21/0 · filter_check_hl 49/0 · followup_so 36/0 · dbs_kategori 25/0 · deep_audit 49/0+1skip · filter_order 26/0+2skip · sort_find 41/0 · find 42/0 · filter_actions 27/0 · setup_nominal 25/0 · engine_parity 23/0 · verify_benchmarks 84/0) · compileall bersih · ruff == baseline 169 (0 baru; RUF012 test dibenarkan via ClassVar) · versi 3.23.33 == CHANGELOG teratas == README ×2 (fitur Sumber Saldo SO kini terdokumentasi di daftar Fitur Utama).

## v3.23.32 — SUMBER PENGAMBILAN SALDO SO: FOLDER (DEFAULT) XOR FILE REKAP MENTAH TUNGGAL

Permintaan user: saldo SO (bagian rekap BERJALAN query Full Rekap Mentah SO) dapat diambil dari **satu file Rekap Mentah pilihan** (mis. `REKAP MENTAH_01-07 DESEMBER 2026_TEGAR.xlsx` — sheet `REKAP MENTAH`, 41 kolom, NAMA RESTO dari kolom di ujung setelah hari 1..31, PIC terakhir) — bukan selalu folder `1. DEVIASI WEEKLY`.

- **Kartu baru "Sumber Pengambilan Saldo SO" (tab ⚙️ Config, di bawah Lokasi Data)** — radio dua mode: **● Folder Deviasi Weekly (DEFAULT — perilaku lama 100%: seluruh folder diproses `fn_rekap_mentah`)** / **○ File Rekap Mentah (satu workbook pilihan: kolom path + 📂 Browse… + label validasi live ✓ nama-file+lokasi+ukuran / ✗ file tidak ditemukan / ✗ path belum diisi / ✗ ekstensi non-Excel)**. Mode Folder men-DISABLE kontrol file tetapi **TIDAK menghapus path tersimpan** (bisa dipakai lagi saat beralih kembali — label "path tersimpan, tidak aktif di mode Folder"). Persist via 💾 Simpan Config → key `SaldoSOSourceMode` (`"folder"`/`"file"`) + `SaldoSORekapFile`; ↻ Reload Config memulihkan radio + path; restart (baca config.json baru) memulihkan state. **Simpan DITOLAK** saat mode File + path kosong (peringatan jelas); mode File + file hilang → konfirmasi jujur (boleh simpan — pipeline nanti berhenti dengan pesan jelas, bukan fallback).
- **`fn_rekap_mentah_file()` BARU (`src/pipeline/fn_rekap_mentah.py`)** — pembaca SATU workbook terpilih: **prioritas sheet `REKAP MENTAH`** (case-insensitive; sheet schema lain tetap terdeteksi fallback — deteksi header jalur combined), **NAMA RESTO dari KOLOM** (bukan nama file/sheet — file bernama `...TEGAR.xlsx` tetap menghasilkan resto MLGPAR/BDGSEK/dst dari kolom), baca hari 1..31 + unpivot + konversi numerik + negasi mode lalu = **semantik identik `_combined_to_long`** (kolom output sama: NAMA RESTO · SOURCE DATA · JENIS · STATUS · NAMA BARANG · SATUAN (+ KATEGORI) · Attribute · Value), **filter JENIS kontrak lama** (`["BARANG MASUK", "SO"]` — **SO RIIL STORE tetap dieksklusi**), KATEGORI + SATUAN (GR/PCS) ikut dibawa, **`stop_event` diteruskan** (checkpoint ⏹ antar sheet), bacaan lewat cache `fn_buka_sheet` (Refresh Terpilih tak membaca ulang), **TIDAK scan folder/induk/RootPath** — hanya file terpilih. **ERROR JELAS (RuntimeError pesan Indonesia, TANPA fallback senyap):** path kosong · file tidak ada · ekstensi non-Excel · .xlsb tanpa engine · tidak ada sheet ber-schema (menyebut sheet yang dicoba + schema yang dicari).
- **Dispatch XOR di `query_full_rekap_mentah_so` (`src/pipeline/queries.py`)** — bagian `a` (rekap berjalan) mengikuti mode config: `folder` (DEFAULT; **key hilang = perilaku lama 100%**) → `fn_rekap_mentah(folder)`; `file` → `fn_rekap_mentah_file(path)`. **Tidak pernah dua sumber sekaligus** (mode file = folder TIDAK dibaca sama sekali — bukan dijumlahkan). Bagian `b` (RekapLalu `1.12 Rekap Mentah Bulan Lalu`) **SELALU folder — tak tersentuh mode ini**. **Sumber aktif di-log** (`Saldo SO (berjalan): SUMBER = FOLDER » …` / `SUMBER = FILE » …` — terlihat di log tab 🚀 Proses). Error file diteruskan ke user (app.py on_error → dialog ramah) — **tanpa fallback diam-diam ke folder**.
- **Key config baru (defensif, `src/config.py`)** — `SaldoSOSourceMode` (string `"folder"`/`"file"`; key hilang → `"folder"` senyap = config lama tetap jalan; tipe salah/nilai asing → PERINGATAN + default, pola KategoriBarang4217/RestoHighlight) + `SaldoSORekapFile` (string path; tipe salah → PERINGATAN + kosong). Contoh `config.json` repo ditambah key ber-default (`"folder"` + `""`) — RootPath/folder lama TIDAK diubah/dihapus.
- **Dialog ↻ Refresh File Sumber (`src/ui_qt/refresh_sources.py`)** — mode file: workbook terpilih muncul sebagai baris sumber **"Saldo SO · File Rekap Mentah"** (path + mtime + ukuran + flag ● berubah; Refresh Terpilih meng-invalidasi cache-nya via `read_cache_invalidate(path)`; Refresh Semua = semua). **Dedup**: file terpilih yang berada di dalam RootPath/folder sumber TIDAK diduplikasi (baris folder-nya tetap bisa diceklis — invalidasi berdasar path). File hilang / path kosong → baris placeholder merah "missing" (parity 2f-06, teks khusus file). **Mode folder → baris ini tidak muncul (perilaku lama utuh).**

**VERIFIKASI:** test_saldo_source_v32332 **BARU 59/0** (§A config keys: tanpa key → folder ① · mode eksplisit ②③ · tipe salah → default + peringatan · case-insensitive; §B pembaca workbook: sheet REKAP MENTAH ⑥ · NAMA RESTO dari kolom (file …TEGAR.xlsx ≠ resto output) ⑦ · 3 resto semua terbaca ⑧ · hari 1..31 unpivot + hari kosong tak jadi baris ⑨ · mode lalu hanya 25..31 dinegasikan · SO ⑩ + BARANG MASUK ⑪ dibaca · SO RIIL STORE dieksklusi ⑫ (bukti baris) · KATEGORI ⑬ · SATUAN KG/PCS ⑭ · nilai per (JENIS,hari) benar · error path kosong ④ / file hilang ⑤ / non-Excel / tanpa schema (menyebut sheet) · PRIORITAS sheet REKAP MENTAH atas sheet schema decoy yang lebih dulu · fallback schema sheet lain · stop_event → PipelineStopped · cache baca ulang identik; §C dispatch query: mode folder ② + log SUMBER=FOLDER · mode file ③ + log SUMBER=FILE+nama · XOR ⑯ FOLDERX lenyap + bukti jumlah persis file+lalu · RekapLalu tetap folder di kedua mode ⑮ · path kosong ④ / file hilang ⑤ di level query = RuntimeError tanpa fallback · tanpa key = paritas mode folder · kolom output kontrak lama; §D refresh: mode folder tanpa baris Saldo SO ⑳ · file dalam RootPath dedup · file luar → baris khusus · flag berubah · file hilang/path kosong → missing · invalidate cache path terpilih ⑲; §E UI offscreen: default folder + kontrol mati · alih mode · label ✓/✗ · persist ⑱ · Reload pulih ⑰ · simpan ditolak path kosong · konfirmasi file hilang BATAL/SETUJU · path tak dihapus di mode folder · restart view baru · tanpa worker leak; §F PARITY: data identik via per-resto folder (jalur lama) vs workbook gabungan 41 kolom (jalur file) → kolom identik · jumlah identik · multiset baris identik · output query penuh identik (kolom+dtype+multiset; urutan baris antar-jalur beda by-design)) · run_tests.sh + CI + compileall + ruff.toml mendaftar suite baru · SEMUA suite lama LULUS 0 FAIL · ruff == baseline 0 baru · versi 3.23.32 == CHANGELOG teratas == README ×2.

## v3.23.31 — AUDIT & PERBAIKAN FIND/CARI: SEPARATOR DISPLAY-ROW · NAVIGASI · CTRL+F · STALE MATCHES · BATAS 5000 TRANSPARAN · PERFORMA · HIGHLIGHT

Permintaan user: audit menyeluruh fitur Find/Cari pada UI produksi PySide6 + perbaikan seluruh bug & kekurangan, target tabel `Deviasi GR/PCS` (ber-separator), pivot dua-pane, dan semua tab ber-tabel.

- **FIX KRITIS — hasil pencarian TIDAK LENGKAP pada tabel ber-separator** (`widgets.py TableFindPopup._scan_chunk`): scan lama `for r in range(len(df))` mengiterasi jumlah baris SUMBER, tetapi `model.text_at(r, c)` membaca baris TAMPILAN (display row) — separator virtual menambah baris tampilan sehingga `len(df) < rowCount()` → **data SETELAH separator paling akhir (bagian akhir tabel) tidak pernah diperiksa**. Kini scan iterasi `model.rowCount()` (kontrak model), melewati separator via `model.is_separator(r)`, dan indeks hasil `model.index(display_row, col)` menunjuk sel yang benar. Tabel tanpa separator tak tersentuh perilakunya (identitas display==source); struktur data/grouping TIDAK diubah.
- **FIX NAVIGASI** — Enter = berikutnya · **Shift+Enter = sebelumnya** (ditangkap di `eventFilter` karena `returnPressed` Qt tidak membawa modifier — audit: navigasi mundur tidak pernah jalan) · **wrap-around dua arah** (terakhir→pertama, pertama→terakhir) · status posisi `i/N cocok` · tombol ‹ › · saat tanpa hasil: status jujur `0 cocok — tidak ditemukan` / `tabel kosong — tidak ada data` · query dihapus → seluruh status + penanda dibersihkan.
- **FIX KONTROL POPUP** — tombol **✕ tutup** + **Escape** menutup popup (highlight dibersihkan, fokus kembali ke tabel anchor); tetap **non-modal** (Tool|Frameless — tabel tetap bisa di-scroll/klik); **SATU popup aktif di seluruh app** (`TableFindPopup._ACTIVE`, parity Tk v3.9.64 F-07 — pindah tabel/tab menutup popup lama; dulu popup per-tabel bisa koeksisten); popup bisa dibuka ulang normal (cache reuse objek sama); pivot dua-pane tetap mencari KEDUA pane.
- **TAMBAH SHORTCUT CTRL+F GLOBAL** (`app.py MainWindow.__init__` → `_open_find_active_tab`): dibuat SEKALI di MainWindow (tanpa koneksi ganda), membuka popup untuk tabel tab AKTIF — pivot dua-pane = kedua pane, Nominal = sub-tab aktif, tab Proses (tanpa tabel) = pesan status; tidak bentrok Ctrl+E / Ctrl± / Ctrl+0 / Ctrl+1..9/0. Tombol 🔍 Cari tetap jalan via mekanisme `open_table_find` yang sama.
- **FIX STALE MATCHES (indeks kedaluwarsa)** — popup terhubung ke `modelReset`/`layoutChanged`/`dataChanged` SEMUA model target (idempoten, tanpa koneksi ganda) → hasil dibangun ulang (debounce 250 ms) saat data di-reset/sort/filter/refresh/diedit SAAT popup terbuka; posisi user dipertahankan via **ANCHOR stabil** (id tabel + `row_key` + nama kolom — bukan indeks model yang invalid pasca reset; bukan pula `QPersistentModelIndex` yang tidak menyelesaikan reset); navigasi tidak pernah memakai indeks lama; guard `_internal` mencegah loop sinyal (navigasi → `set_active_row` → `dataChanged`).
- **FIX BATAS 5.000 HASIL** — batas kini **PER TABEL/PANE** (`_MAX_PER_TABLE`; tabel ke-2 tetap discan — dulu hasil tabel-1 mematikan tabel-2), status **transparan** `i/N+ cocok — hasil dibatasi (Enter di akhir: muat lagi)`, dan **bisa dilanjutkan**: Enter di hasil terakhir me-resume scan dari checkpoint per tabel (+5000 per batch). Tidak ada lagi pemotongan diam-diam "5000 cocok".
- **FIX PERFORMA** — **debounce 160 ms** (parity Tk `TreeFindPopup._DEBOUNCE_MS`; dulu scan tiap ketikan) + **scan CHUNKED** (`_SCAN_BUDGET_ROWS=2000` baris tampilan per tick event loop → GUI tetap responsif pada tabel besar; tanpa thread — semua di main thread, aman dari akses model lintas-thread) + **generation counter** (hasil scan lama tak pernah menimpa query terbaru saat mengetik cepat) + snapshot kolom terlihat sekali per tabel + skip separator & kolom tersembunyi. Cache teks model (`_texts`) hangat antar pencarian.
- **HIGHLIGHT SEMUA HASIL** (`models.py set_find_highlight` + `theme.py FIND_HIT_BG/FIND_CUR_BG` parity Tk): semua sel cocok = orange lembut `#ffedd5`, sel AKTIF = `#fdba74` — overlay TRANSIEN di puncak rantai BackgroundRole (di atas amber hl/active-row/heat/zebra supaya hasil selalu terlihat di tabel ber-warna); **ForegroundRole status tidak tersentuh** (minus-merah/zero-abu/CEK utuh); dibersihkan saat query kosong / popup ditutup / model reset (dibersihkan DI DALAM `set_dataframe`/`sort`); DataFrame tidak diubah.

**VERIFIKASI:** test_find_v32331 **BARU** (20 skenario tabel audit + separator GR/PCS + data paling akhir + pivot dua pane + kolom tersembunyi + Enter/Shift+Enter/wrap + Ctrl+F/Esc/✕ + reset & sort saat popup terbuka + clear + >batas (cap dikecilkan utk kecepatan: label transparan + muat-lanjut + tabel-2 tetap discan) + popup ganda + ketik cepat + tabel kosong + **pengukuran performa tabel besar** ukuran data & waktu dicatat) · test lama tetap hijau (run_tests.sh 17 suite — termasuk test_sort_find_v32325 §P yang kontraknya dipertahankan: `_matches`/`_pos`/`_table`/`_tables`/reuse/hidden) · ruff 169 == baseline 0 baru · compileall bersih · versi 3.23.31 == CHANGELOG teratas == README ×2.

## v3.23.30 — URUTAN DAFTAR FILTER ⧩ ALFABETIS A–Z (casefold, jumlah tak memengaruhi posisi)

Permintaan user (hasil investigasi user sendiri): *"Saya menemukan penyebabnya. Filter header … belum diatur untuk mengurutkan daftar opsi secara alfabetis. Penyebabnya ada di logika pengurutan pada kode, bukan karena data Excel"* — diagnosis user **100% tepat**: `src/ui_qt/widgets.py _build_counts` mengurutkan `sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))` di DUA lokasi (jalur provider baris ±512 + jalur fallback baris ±571) = **kemunculan terbanyak duluan**, nama hanya tie-break → contoh user: JAKARTA (200) tampil di atas BALI (150) — urutan deterministik (bukan acak) tapi salah untuk kebutuhan; juga menyimpang dari parity Tk yang memakai sort alfabetis (`_filter_value_sort_key`).

- **FIX — kedua lokasi kini `sorted(counts.items(), key=lambda kv: (kv[0].casefold(), kv[0]))`** persis rekomendasi user: urutan **A–Z case-insensitive** (casefold), **jumlah kemunculan TIDAK lagi memengaruhi posisi**, nilai asli dipertahankan, tie casefold (`"BALI"` vs `"Bali"`) → string mentah ascending (deterministik), nilai kosong `""` (label `"(kosong)"`) paling awal. Kontrak SAMA untuk jalur **provider** (view memasok nilai via `_hf_values` — semua tab produksi) dan jalur **fallback** (DataTable tanpa provider). Efek menyeluruh: kolom Resto, Nama Barang, KATEGORI, CEK, Rank, Dev to BOM%, semua tanggal H±, Nominal, tab Radar/Rekap IN/Nominal/Follow Up/Rincian PO — SEMUA daftar popup ⧩ kini alfabetis.
- **Kenapa tak tertangkap suite lama** (diagnosis user juga tepat): test_header_ux_perf (P6 nilai unik), test_filter_qt (kelengkapan nilai + hasil apply), test_filter_column_deep (konsistensi isi antar-filter) — tak ada yang meng-assert URUTAN; suite baru menutup celah ini.
- **Zero-regression**: `_counts` hanya dikonsumsi berbasis KEANGGOTAAN/iterasi (apply "semua tercentang", `Hanya Ini`, empty-state, `(tersembunyi)`) — urutan tak dipakai logika lain; seleksi apply tetap via identitas nilai (UserRole), bukan posisi.

**VERIFIKASI:** test_filter_order_v32330 **BARU 26/0/2-skip** (5 seksi: §A fallback contoh PERSIS user BALI 150·BANDUNG 30·JAKARTA 200·MALANG 80·SURABAYA 50 → A–Z + bukti key-lama menghasilkan urutan beda + counts tetap benar + urutan item QListWidget == _counts · §B provider input terurut-frekuensi → A–Z + varian casefold + None→'' paling awal · §C edge: tie-break mentah 'BALI'<'Bali'<'bali' · '' paling awal + label '(kosong)' · string numerik leksikografis '007'<'700'<'A10'<'A2' · E2E apply pasca-ubah-urutan (seleksi identitas bukan posisi) · §D integrasi MainWindow dataset skew deterministik JAKARTA 20 > BALI 15 > MALANG 10 > SURABAYA 5 > BANDUNG 2 pasangan → popup Resto A–Z (kode lama: JAKARTA pertama) + SEMUA 15 kolom funnel dev_gr (1356 nilai) & dev_pcs (380 nilai) ascending · §E semua tab ber-tabel: radar 7 kolom (71 nilai) · rekap selisih IN 15 (40) · nominal t1/t2/t3 (6/6/12) · follow-up 17 (65) · rincian PO 7 (16) — semua ascending; pivot skip jujur) · **BUKTI DETEKSI REGRESI: kode lama = 14 FAIL / kode baru = 26 PASS 0 FAIL** · run_tests.sh + CI workflow + compileall mendaftar suite baru · ruff 169 == baseline 0 baru · versi 3.23.30 == CHANGELOG teratas == README ×2.

## v3.23.29 — DEEP AUDIT FIX 2-c: SEPARATOR DALAM RESET · FILTER BERTAHAN LINTAS RE-RUN (VALIDASI PARITY TK) · KONTRAK FORMATTER None = DEFAULT

Permintaan user: *"deep audit dan fix all danspuh to git hub repo stock monitoring"* — audit menyeluruh UI Qt model/view + perbaikan semua temuan.

- **FIX 2-c#1 (HIGH) — mapping separator dibangun ulang DI DALAM reset, SEBELUM `endResetModel`** (`models.py set_dataframe`): dulu `_rebuild_separators()` dipanggil SETELAH `endResetModel` — saat `endResetModel` terbit, view membaca `rowCount()` dari mapping LAMA (satu render basi), lalu mapping berganti TANPA sinyal → tinggi header/scrollbar tertinggal SATU RENDER di belakang di SETIAP perubahan jumlah baris (filter ⧩ / tanggal-H / ↻ refresh tab 📦 Deviasi GR / 🧩 PCS): baris data BARU tak terlihat/tak terjangkau scroll, atau baris hantu saat menyusut. Pola BENAR sudah dipakai `sort()` sejak v3.23.8 (build di dalam reset) — `set_dataframe` kini konsisten; bukti deterministik: `rowCount()` yang dibaca SAAT sinyal `modelReset` terbit = jumlah BARU (test §B).
- **FIX 2-c#5 — filter user BERTAHAN lintas re-run pipeline** (`deviasi_view.py load_data`, parity Tk `app.py` capture/restore sekitar run pipeline): dulu `load_data` me-reset keras `_col_sel`/`_kategori_sel`/`_aktif_sel`/`_cek_sel` di TIAP data_ready (re-run pipeline / ↻ refresh) — memusnahkan seleksi ⧩ / KATEGORI / AKTIF / CEK user, sementara toggle ★ Resto Highlight justru BERTAHAN (tidak direset) = reset setengah yang tak match perilaku Tk maupun reset bersih. Kini: `capture_filter_state()` pra-reset → `restore_filter_state()` pasca-repopulate — filter aktif bertahan; jumlah baris tabel IDENTIK pra/pasca re-run.
- **FIX 2-c#5 (lanjutan) — VALIDASI domain parity Tk** (`restore_filter_state`, mirror Tk *"nilai hilang → seleksi default tetap, tidak memasang filter 0-baris senyap"* + `col_sel_from_json` *allowed*): kategori dipasang HANYA bila masih ada di combo data baru (`findData`); AKTIF divalidasi domain statis; label CEK divalidasi terhadap `CEK_FILTER_LABELS` (format lama string tunggal tetap dibaca); col_sel hanya kolom yang MASIH ada di MODEL/pivot (kunci col_sel = kolom display pivot "Resto" dst, BUKAN kolom mentah engine.data) — seleksi kosong `[]` TETAP dipulihkan (tri-state "0 baris disengaja" — parity v3.9.68). Tanpa validasi: kategori stale (master berganti pasca re-run) jatuh ke exact-match engine → tabel kosong senyap padahal combo menampilkan default = mismatch UI vs filter.
- **FIX 2-c#7 — kontrak formatter BARU: `return None` = format DEFAULT model** (`models.py _cell_text` + `deviasi_view.py _cek_formatter`): dulu hasil formatter di-`str()` mentah — `_cek_formatter` deviasi (satu-satunya pemakai `set_value_formatter`) terpasang MODEL-WIDE tapi kolom non-CEK mem-bypass format default: sel `None`/NaN tampil teks literal **'None'/'nan'**, float pecahan tampil `'1.5'` mentah TANPA format Indonesia. Kini kolom non-CEK return `None` → jalur default model (`''` utk None/NaN/bool, `fmt_id` utk int/float — koma ribuan/decimal Indonesia); string non-None dihormati apa adanya; EXCEPTION formatter → jalur default juga (dulu fallback `str(value)` mentah — sama problema).
- **Zero-regression** — jalur tanpa formatter (semua tabel lain) tak tersentuh; `✕ Reset Filter` tetap membersihkan ⧩+★+CEK sekaligus; sort ⇅ / `apply_default_order` / `can_restore_order` stabil; domain validasi diambil dari MODEL (bukan engine.data) supaya kolom display pivot ("Resto") tetap lolos.

**VERIFIKASI:** test_deep_audit_v32329 **BARU 49/0** (9 seksi: §A model murni 4+1 separator + roundtrip · §B rowCount SAAT `modelReset` = mapping baru 14 (kode lama: basi 5) + posisi separator [2,5,8,11] + penyusutan 14→5 tanpa baris hantu · §C kontrak formatter None/float/int/string/exception/''-eksplisit/tanpa-formatter · §D setup MainWindow 12×20 + render GR+PCS settle · §E ⧩ Resto + KATEGORI + CEK (label riil dari kolom CEK) BERTAHAN pasca re-run `set_dataset` — jumlah baris identik pra/pasca · §F validasi domain: kategori asing diabaikan · kolom hantu dibuang/kolom valid dipertahankan · CEK asing dibuang · tri-state [] dipulihkan · integrasi swap dataset kategori lenyap → default konsisten + tabel TIDAK kosong senyap · §G `_cek_formatter` non-CEK `None` + integrasi model+formatter PRODUKSI: sel None → `''` (bukan 'None'), float → `'1,50'` (bukan '1.5') · §H ✕ Reset tetap bersih + tabel pulih penuh · §I sanity sort) · run_tests.sh + CI workflow + compileall mendaftar tes baru · ruff 169 == baseline 0 baru · versi 3.23.29 == CHANGELOG teratas == README ×2.

## v3.23.28 — MASTER FILE DBS KATEGORI: BACA SELEKSI FILE "DBS_KATEGORI" (sheet "Sheet1")

Permintaan user: *"Kategori nama barang sekarang ambil dari folder C:\KERJA\1. RESTO\9.NEW QUERY\21. DBS Kategori dengna nama file DBS_KATEGORI dan nama sheet 'Sheet1'. Sampel data ada di foto"* (foto = kolom **NAMA BARANG · KATEGORI · JENIS · SOURCE KIRIMAN · STATUS**, nilai STATUS `AKTIF`).

- **Folder master dibaca SELEKSI — bukan semua file Excel** (`fn_dbs_kategori.py` + param baru `files=` di `helpers.fn_combine_folder`): folder `21. DBS Kategori` kini hanya membaca file ber-stem **`DBS_KATEGORI`** — dulu SEMUA file Excel di folder digabung (`fn_combine_folder` listing penuh) → salinan/backup/export lama di folder sama menjumlahkan master 2× (dedup keep-first bergantung urutan file natural — hasil kategori bisa memilih nilai dari file lama). Pemilihan berlapis (`_pilih_file_master`): **exact** stem `DBS_KATEGORI` (case-insensitive + strip — `dbs_kategori.xlsx` sama-sama kena) → SATU file (prioritas ekstensi `.xlsx > .xlsm > .xls > .xlsb` bila beberapa varian ekstensi hidup berdampingan — gabung dua-duanya = master dobel) → **prefix** (tanpa exact, stem mulai `DBS_KATEGORI` — varian ber-sufiks/digabung semua) → **fallback `all`** (folder tanpa file `DBS_KATEGORI*` ATAU folder hilang: perilaku lama v3.23.27 semua Excel — zero-regression setup lama; log `[INFO]` transparan). Sheet tetap **`Sheet1`** via config `Sheets['DBSKategori']` (tidak berubah).
- **Self-heal** — file master terpilih (exact/prefix) tak menghasilkan baris (file rusak/terkunci Excel/sheet beda nama) → fallback SEKALI ke semua file Excel di folder (kategori tidak pernah kosong gara-gara satu file; log jujur).
- **Kolom master baru terbaca apa adanya** — header `STATUS` (kolom E, isi `AKTIF`) terdeteksi jalur AKTIF/STATUS yang sudah ada → kolom output **`AKTIF/NON`** persis kontrak lama: filter AKTIF/NON tab 📦 Deviasi GR / 🧩 Deviasi PCS + CEK anomaly detection tetap hidup tanpa perubahan; konsumen `append1.py` (merge KATEGORI & SOURCE KIRIMAN, LANGKAH 5) & `rincian_po.py` (filter `DBS_Kategori.KATEGORI = "DEVIASI"`) tak tersentuh. Resolusi kolom core case-insensitive (v3.23.5) tetap berlaku (`Nama Barang`/`Kategori` dsb.).
- **`fn_combine_folder(files=…)`** — param opsional list path eksplisit (v3.23.28): dipakai ALIH-ALIH listing folder; seluruh perilaku per-file (stop_event ⏹, kontribusi log 61-a, ffill per-file 48-a, add_name_col) utuh; `None` (default) = perilaku lama semua pemanggil lain tak tersentuh.

**VERIFIKASI:** test_dbs_kategori_file_v32328 **BARU 25/0** (8 seksi: §0 kontrak `_pilih_file_master` exact/prefix/all + multi-ekstensi prioritas + case-insensitive + temp/hidden/non-Excel eksklusi · §1 exact — 10 baris sampel screenshot utuh + decoy diabaikan + schema 5 kolom + STATUS→AKTIF/NON · §2 dedup keep-first · §3 prefix gabungan · §4 zero-regression master lama · §5 self-heal sheet absen · §6 `query_dbs_kategori` mock-config parity · §7 header case-variant · §8 `fn_combine_folder(files=)` eksplisit/[]/None) · run_tests.sh + CI workflow + compileall mendaftar tes baru · ruff == baseline 0 baru · versi 3.23.28 == CHANGELOG teratas == README ×2.

## v3.23.27 — AUTO-SELESAI FOLLOW UP: ROUTE "SALDO SO BERBEDA"

Permintaan user: *"pada tab follow up gak bisa detect kalo follow up nya sudah selesai? selesai dalam arti misal nilai saldo so pada folder deviasi weekly berbeda itu sudah bisa dianggap selesai. kerjakan dan cari ide dan push to repo stock monitoring"*

- **ROUTE "SALDO SO BERBEDA" (baru di `auto_resolve_pending`)** — saldo SO (= baris **1.SO** rekap Deviasi Weekly, jendela tanggal **H-2..H+2** — kolom T-2/T-1/T/T+1/T+2 tabel Follow Up) pada data revisi yang **BERBEDA** dari snapshot → baris follow-up otomatis **SELESAI** (PIC "AUTO"): data source-nya direvisi — tindak lanjut sudah berefek. BASIS AMAN: kedua sisi sama-sama ber-sumber baris 1.SO (snapshot `so`/`so_m*` disalin dari kolom SO_H± pivot ber-baris 1.SO; revisi = Σ 1.SO append1) — BUKAN Sistem yang bisa ber-basis 42.17 di mode "4217" (pelajaran Bug 1 v3.11.59). Deviasi revisi masih ≠ 0 pun tetap SELESAI (sisa anomali = kondisi BARU — centang ulang baris baru bila mau dipantau lagi). Tabel skip/keputusan per tanggal jendela: field absen di snapshot (pra-v3.9.6) → skip · nilai `""`/None (RADAR: tanggal tak tercatat — nilai lama tak diketahui) → skip · **T-2 saat H==1** (so_m2 = 0 artifisial engine `np.zeros`) → skip · d==0 tanpa kunci penutupan bulan lalu → skip · tanggal tak tercatat di revisi → skip (absen ≠ berbeda; jalur lama 1/2/4 tetap hidup) · selisih ≤ epsilon **1e-6** → tak berbeda (parity BASIS KONSISTEN) · selisih > 1e-6 → **SELESAI**. Konstanta kontrak `_SO_WINDOW_FIELDS` (label parity `DATE_COL_IDS`, offset parity `DATE_COL_OFFSETS`, field ∈ `SNAPSHOT_FIELDS`).
- **RADAR kini ikut diproses** — snapshot so/so_m* RADAR dibangun `radar_engine` dari baris 1.SO append1 (basis SAMA); nilai `""` (tanggal tak tercatat) di-skip jujur, BUKAN dihitung 0 (tanpa false-positive). LAPORAN-COM / KOMPARASI (basis COM, bukan pasangan-tanggal 1.SO) & IMPORT tetap dikecualikan.
- **Alasan + kolom kerja FU** — alasan format `"saldo SO rekap Deviasi Weekly berbeda dari snapshot (T 30→45; T+1 40→41; …)"` (label + lama→baru per tanggal, render `:g`); kolom Selisih (= deviasi revisi di H) & Selisih Deviasi (Δ vs snapshot) tetap terisi informatif; Cek FU `AUTO-DONE (…)`; persist `followup_resolved.json` + `_notify` tetap jalan.
- **Log Qt per-baris (parity Tk) + pesan header/KPI Tk diperbarui** — Qt `_on_data_ready_now` kini mencatat alasan per baris (maks 10 + "… dan N baris lainnya") — alasan kini bervariasi (deviasi hilang/0 / saldo SO berbeda); header log Tk "kondisi selesai terpenuhi di data run ini" (dulu "deviasi tidak ada lagi di data run ini") + chip KPI "(terdeteksi otomatis)" (dulu "(deviasi sudah tidak ada)").
- **ZERO-REGRESSION** — jalur lama 1 (pasangan hilang) / 2 (tanpa baris deviasi) / 3 (dev H==0 + BASIS KONSISTEN) / 4 (H tak tercakup + semua dev 0) APA ADANYA; ROUTE "SALDO SO BERBEDA" dicek SEBELUM jalur lama (alasan lebih spesifik) — saldo SO tak berubah → perilaku lama persis. Fixture §91 test_ui_redesign (GULA PASIR) diadaptasi: snapshot `so` kini diambil dari data revisi (nilai mock 1.SO memakai `hash()` PYTHONHASHSEED-random — hardcode lama bikin GULA kadang auto-done palsu lewat route baru); semantik asersi (GULA dev masih ≠ 0 → MENUNGGU) TIDAK berubah.

**VERIFIKASI:** test_followup_so_v32327 **BARU 36/0** (13 seksi: §0 kontrak `_SO_WINDOW_FIELDS` · §1 core T 30→45 + info PIC/Selisih/Selisih Deviasi · §2 kontrol tanpa perubahan · §3 regresi jalur lama · §4 tepi jendela T+1/T-2/h==1 closing/h==2 closing · §5 tanggal absen + jalur lama 4 · §6 epsilon 1e-6/2e-6 · §7 snapshot pra-v3.9.6 · §8 RADAR (numerik/""/dev-0) · §9 asal eksklusif · §10 idempoten · §11 persist+notify · §12 duplikat Σ) · run_tests.sh + CI workflow + compileall mendaftar tes baru · ruff 169 == baseline 0 baru · versi 3.23.27 == CHANGELOG teratas == README ×2.

## v3.23.26 — FILTER ✓ CENTANG + ★ RESTO HIGHLIGHT (tab 📦 Deviasi GR / 🧩 Deviasi PCS)

Permintaan user: *"pada tab deviasi gr dan deviasi pcs bisa difilter mana yang udah aku centang dan mana yang aku belum centang dong atau bisa sort juga pada bagian itu. pada fitur highligt resto itu kan hanya mewarnai resto nya nah sekarang buat jadi bisa difilter juga dong pada tab devaisi pcs dan tab deviasi gr. Filter resto Highligth"*

- **⧩ Filter kolom ✓ (status centang follow-up)** — kolom ✓ kini punya funnel ⧩ di header (dulu dikecualikan dari filter): popup menawarkan **☑ Sudah Dicentang / ☐ Belum Dicentang** + jumlah baris per status (data-driven — menghormati filter lain, AutoFilter Excel). Status centang dihitung dengan kontrak PERSIS loop render (`_fp_stable` + store + entri lama + pasangan → `_followup_check_mask`) — baris yang lolos filter = baris yang tampak ☑ di layar (WYSIWYG; ✓ bukan kolom pivot — status dihitung per-baris saat render). Auto-fit menjamin lebar kolom funnel ≥60px.
- **⇅ Urutkan kolom ✓** — menu ⇅ Urutkan kini menawarkan **✓ Follow Up** (posisi pertama — parity posisi kolom di tabel; ▼ Turun dulu = ☑ di atas). Generik: berlaku di semua tabel ber-kolom ✓ (Deviasi GR/PCS, Radar, Follow Up). Kunci sort bool eksplisit di model (bukan string 'true'/'false' rapuh).
- **★ Resto Highlight (filter)** — tombol toggle baru di kartu Filter (samping CEK ▾): aktif = tampilkan HANYA baris resto yang di-highlight (set kartu Highlight Resto tab ⚙️ Config); pewarnaan sel Resto amber tetap hidup. Normalisasi strip+upper PERSIS pewarnaan → WYSIWYG. Set highlight kosong → pesan jujur + petunjuk mengatur di tab ⚙️ Config.
- Popup ⧩ nilai kolom LAIN mencerminkan kedua filter baru (`_filtered_pivot_st` parity `_prepare_rows`); ✕ Reset Filter melepas keduanya. Jalur Tk/test lama tak tersentuh (`st.get("resto_hl")` absen = tanpa filter; "✓" tak pernah masuk `col_sel` Tk).

## v3.23.25 — KLIK HEADER NETRAL · TOMBOL URTUT KHUSUS "⇅ Urutkan" · 🔍 CARI SEMUA TAB

User: *"ketika aku klik header jangan aksi sort dong, sediakan tombol sort khusus aja dan bisa gak tombol cari diterapkan di semua tab biar konsisten"*.

**(1) KLIK HEADER TIDAK LAGI MENGURUTKAN — 3 lapis (bukan sekadar lepas sinyal):**
- **(a)** Koneksi `sectionClicked → _on_header_clicked` DIHAPUS + method `_on_header_clicked` dibongkar total (dead code — disiplin v3.23.23).
- **(b)** **AKAR YANG TERLEWAT — `FilterHeader.setSectionsClickable(False)`:** bukti probe v3.23.25 (tabel standalone, klik mouse area teks): WALAUI `setSortingEnabled(False)`, **QHeaderView SENDIRI mem-FLIP indikator sort saat seksi diklik** → `sortIndicatorChanged` → `_on_sort_changed` (yang memang harus tetap ter-wire utk sort programatik) → tabel TERURUT diam-diam. Memutus sinyal `sectionClicked` saja TIDAK cukup. `clickable=False` mematikan mesin klik seksi Qt (flip indikator + highlight) SEPENUHNYA — klik area teks = netral total.
- **(c)** Yang TETAP hidup: zona funnel ⧩ (FilterHeader menangani press/release SEBELUM `super()` — tak tergantung klikable-seksi; bukti probe: klik funnel = popup terbuka 1×, sort 0×), RESIZE kolom manual drag tepi (mesin ResizeSection terpisah — bukti probe: drag tepi 466→480px; kontrak resize manual v3.23.7 utuh), sort programatik (`setSortIndicator` → sort tunggal `_on_sort_changed` — kontrak R5 test_ui_qt utuh; `sort_once` tombol analisa ▲▼).
- Test kontrak BARU: test_sort_find_v32325 §N (mouse press+release NYATA area teks pada tabel deviasi ber-funnel: urutan + indikator + `model.sort` 0 panggilan; klik ulang juga netral) · test_header_ux_perf K4 (diganti kontrak baru — dulu assert sort jalan) · test_ui_qt R6b (emit `sectionClicked` nyata = tak ada sort).

**(2) TOMBOL URTUT KHUSUS "⇅ Urutkan"** (`DataTable.build_sort_menu` + `open_sort_menu`; factory `make_sort_menu_button` — pola `make_column_menu_button`, objek/callable):
- **Kontrak arah = parity klik-header lama** (dipelajari user): kolom BARU → **▼ Turun dulu** (angka terbesar / Z-A); kolom SAMA (klik ulang) → **balik arah** ▼↔▲. Panah pada label action = arah yang DITERAPKAN saat diklik (kolom aktif menampilkan panah BERIKUTNYA — kebalik arah kini; indikator panah header menunjukkan arah AKTIF).
- **"✕ Tanpa Urutan (urutan asli)"** — `apply_default_order` + indikator −1; **MATI sebelum pernah sort** (helper model BARU `can_restore_order()` — mirror guard `apply_default_order`); tabel kosong → "(belum ada data)".
- **Dipasang di semua tab yang mengizinkan sort:** 📦 Deviasi GR · 🧩 PCS · 🚨 Radar · ☑ Follow Up · 📤 Rekap Selisih IN · 💰 Nominal ×3 sub-tab (Per Resto / Tanpa Harga / Saldo Minus) · ⚙️ Config (daftar kategori).
- **Sengaja TANPA tombol urut** (kontrak struktural lama dijaga + didokumentasikan di tooltip kode): 🧮 **Pivot** — sort satu pane memutus korespondensi baris nama↔nilai (freeze-pane; klik-header lama JUGA bug diam-diam di sini — kini mati) · 🛒 **Rincian PO** — sorting flat memecah hierarki parent/anak · 🚀 **Proses** — tanpa tabel data. Leaderboard SKOR RESTO (Selisih IN) juga tanpa (tabel 190px, klik-baris = fokus).
- **Builder dipisah dari exec** (`build_sort_menu` — pola `_build_export_metrics_dialog` v3.23.22): QMenu.exec TIDAK bisa di-patch dari Python di PySide6 (method builtin Shiboken — bukti probe: patch class tak menghalangi exec modal asli) → test membangun menu via builder + memicu action programatik (closure per-action).

**(3) 🔍 CARI DI SEMUA TAB (konsistensi)** — dulu hanya 📦/🧩 Deviasi + 🚨 Radar:
- **Ditambah:** ☑ Follow Up · 📤 Rekap Selisih IN · 💰 Nominal ×3 sub-tab · 🛒 Rincian PO · ⚙️ Config (daftar kategori — berdampingan dgn QLineEdit filter live, dua mekanisme beda tujuan) · 🧮 **Pivot**. 🚀 Proses tanpa tabel data (by design).
- **`TableFindPopup` MULTI-TABEL** (generalisasi backward-compat): `open_table_find` kini menerima `DataTable` ATAU `list[DataTable]` — **pivot mencari GABUNGAN dua pane** (pane nama barang/metrik + pane matriks nilai): match dikumpulkan lintas pane, Enter menavigasi & mendarat di tabel yang benar; popup di-REUSE (anchor tabel pertama; target tabel diperbarui tiap panggilan). Pencarian tetap skip kolom tersembunyi (termasuk `__iid` internal).
- Factory `make_find_button` (objek / list / callable — pola kolom) + tombol Deviasi/Radar yang lama kini via factory sama (satu sumber).

**(4) TOMBOL ANALISA ▲▼ DEVIASI tak tersentuh** (`sort_once` path utuh — §Z test_sort_find_v32325: tombol ada + klik tanpa error).

**VERIFIKASI:** test_sort_find_v32325 **BARU 41 PASS/0 FAIL** (§A mock 923 baris · §N netralitas klik header mouse-nyata · §S kontrak menu 5 cek · §T tombol ⇅ 10 tab (7 ada + 3 by-design tanpa) · §F tombol 🔍 10 tab (9 ada + proses tanpa) · §P popup 6 cek (tunggal/multi-pane/reuse/hidden/klik-tombol) · §Z analisa · §B factory) · test_ui_qt **78/0** (R5 sort-tunggal programatik UTUH; R6b klik header netral; R6c kolom baru ▼ B3,B2,B1; R7c toggle ▲ B1,B2,B3; R7d ✕ Tanpa Urutan pulih urutan asli + indikator −1 + can_restore False) · test_header_ux_perf **34/0** (K4 kontrak baru: klik area teks NETRAL; §K funnel utuh) · test_funnel 87/0 · test_filter_qt 39/0 · test_filter_deep 54/0 · test_actions 27/0 · test_ui_layout 22/0 · test_zoom_fit 38/0 · test_uiux_audit 21/0 · test_setup_nominal 25/0 · test_mock LULUS · test_perf_parity 104/0 · test_calc_audit 71/0 · test_engine_parity 23/0 · test_ui_redesign **1818/0 efektif** (2 gagal zoom-Tk `v3.9.50`+`2a-03` = PRE-EXISTING sandbox ini — pristine v3.23.24 dijalankan ulang di sandbox yang sama gagal TEPAT 2 cek itu (Tk font metric lokal ≠ runner CI); CI GitHub tetap gate hijau 1820/0; §76l README ROOT headline kini = v3.23.25) · ruff == baseline · py_compile + compileall bersih.

## v3.23.24 — DEEP AUDIT FIX (6): BASELINE GROWTH STABIL TEPI KIRI · PREFIX≠TAHUN · KARTU STATUS=LOADER · INCLUDE METRIK (PROVENANCE EXPORT) · RACE MODAL · TAHUN DI DIAGNOSTIK TK

Deep audit menyeluruh (3 review paralel: growth basis / triple-fix user v3.23.23 / export pivot filter) atas v3.23.21–v3.23.23 + battery 15 suite → **6 fix** (2 risiko perilaku + 1 risiko diagnostik + 1 gap provenance + 1 race + 1 konsistensi):

**(1) GROWTH baseline statistik STABIL di tepi kiri data (pivot_engine._compute_payload):** basis `mean`/`median`/`tgl1` kini SELALU lewat matrix PENUH (`growth_full` atas full_keys) — dulu guard hanya membangun matrix bila rentang mulai SETELAH data terawal, sehingga rentang yang mulai TEPAT di tepi kiri data tapi DIPOTONG KANAN (tgl_end < data terakhir) membuat baseline dihitung diam-diam atas kolom TAMPILAN saja (bukti live: data Dev 100/150/75/75, rentang [1..2], mean → baseline 125 tampil-saja, seharusnya 100 full) — melanggar jaminan "baseline |Dev| atas SELURUH tanggal data (stabil — tak berubah saat rentang digeser)" catatan v3.23.21 + note export "baseline seluruh tanggal". `tgl1` memang tak peka pemotongan kanan (baseline tanggal terawal) tapi ikut jalur sama; **`kemarin`: perilaku lama UTUH** (matrix penuh tetap hanya bila tgl_start > data terawal — tepi kiri tak punya t−1); COM kolom tampil IDENTIK (tepi kiri → col_keys = PREFIX full_keys → rantai so_prev sama). Test §120-B8 (mean → 0,0%/+50,0% & median → +14,3%/+71,4% full-baseline) + §120-B8b (regression kemarin).

**(2) SCAN bulan/tahun — prefix canonical BUKAN tahun (deviasi_file._scan_month_year):** token 2-digit yang muncul DI DEPAN nama bulan DAN bernilai prefix canonical (12+m — JAN=13 … DES=24) kini dibaca PREFIX BULAN, bukan tahun: file TANPA tahun eksplisit `'24.DESEMBER.xlsx'` dulu dibaca `(12, 2024)` PALSU (hanya cocok target Des-2024 padahal tahun file tak diketahui). Token 2-digit SETELAH nama bulan tetap tahun (`'DESEMBER 24'` → 2024); 4-digit tetap menang mutlak. Test §94-E7e.

**(3) KARTU STATUS 'Auto File Deviasi Bulan Lalu' = resolusi LOADER (app.py Tk):** ✓/✗ per bulan kini dari helper baru **`resolve_bulanan_paths`** (refactor: resolusi per-bulan `[(y, m, path|None)]` kronologis dipisah dari `auto_bulanan_paths` yang jadi wrapper tipis — bulan tanpa file di-skip, kontrak lama utuh) + folder DINORMALISASI `norm_dev_folder` — dulu kartu mengecek pattern KETAT mentah atas folder mentah sehingga bisa menampilkan ✗ PALSU / "folder belum ada" padahal tombol 📂 Muat Sekarang MENEMUKAN file via pencarian toleran (preview kontradiktif dengan loader). Test §94-E7f (Sep ✗ · Okt ✓ · Nov ✓; wrapper membuang None).

**(4) DIAGNOSTIK Tk menyertakan TAHUN (app.py):** pesan "file tidak ada" kini mencantumkan tahun pada contoh nama yang dicari ('22.OKTOBER 2026' — dulu '22.OKTOBER' tanpa tahun; mirror diagnostik Qt `_load_dev`).

**(5) EXPORT pivot PROVENANCE 'INCLUDE METRIK' (export_sheets.write_pivot_display_sheet):** export TERFILTER kini menulis baris meta `INCLUDE METRIK: 1.SO · 3.DEVIASI` (key `export_metrics` di COPY filters payload dari `_on_export` — state live tak tersentuh) sehingga file TERBEDAKAN dari "barang tak punya data jenis itu" (dulu tak bisa dibedakan). Posisi baris DINAMIS (meta 4 → +1 saat INCLUDE METRIK: TANGGAL/Sum/header/data/freeze bergeser +1) — **tanpa pemilihan layout IDENTIK versi lama byte-per-byte** (TANGGAL A5 · header A7 · data A8 · freeze B8 — test §121-C1). Note legenda growth + heat hanya bila baris 10.% Growth Deviasi IKUT export (§121-C2 tanpa growth · §121-C3 dengan growth — note ikut basis aktif).

**(6) RACE modal export picker (ui_qt/pivot_view):** `_pick_export_metrics(rows)` membaca rows SNAPSHOT payload copy yang dipass `_on_export` (dulu membaca `self._payload` LIVE — `dlg.exec()` memutar event loop, refresh background bisa menimpa payload di antara snapshot export dan dialog). Test U3b (metrik dari snapshot) + U4b (export_metrics di payload copy; filters live TANPA key).

Verifikasi hasil audit yang TIDAK berubah (memang sudah benar — dipertahankan): rumus tgl1 "hitung dari tgl 1" benar terhadap kebutuhan user (full-matrix pra-rentang, kolom tgl 1 = 0,0%, pembagi-0/NaN/fallback ter-handle); lepas ✓ follow-up TANPA popup bersih di 6 titik (stub trip-wire 0 dialog); pencarian toleran + rollover Januari benar.

GATE 15 suite hijau: redesign **1820/0** (naik 7) · mock LULUS · parity 104/0 · engine parity 23/0 · calc 71/0 · ui_qt **74/0** (naik 2) · layout 22/0 · zoom 38/0 · header 34/0 · filter_qt 39/0 · filter_deep 54/0 · actions 27/0 · nominal 25/0 · funnel 87/0 · uiux 21/0 · **ruff 169 == baseline** · py_compile + compileall bersih.

## v3.23.23 — 3 FIX USER: LEPAS ✓ FOLLOW-UP LANGSUNG (popup konfirmasi dihapus) · GROWTH "vs Tgl 1 (Bulan)" (default) · AUTO FILE DEVIASI BULAN LALU (pencarian toleran + normalisasi folder)

User: *"Centang follow up masih memunculkan pop up itu. Harusnya untuk hapus follow up. grwot deviasi hitun dari tgl 1. Auto File Deviasi Bulan Lalu cek kenapa tidak bisa dan muncul file tida ada C:\KERJA\1. RESTO\99.TOOLS\DATA BASE DEVIASI\DEVIASI_BULANAN"*.

**(1) FOLLOW-UP TANPA POPUP (5 tempat Qt + Tk):** lepas ✓ kini LANGSUNG mengeluarkan baris dari daftar ☑ Follow Up — popup konfirmasi "Keluarkan dari daftar Follow Up?" era v3.12.3 DIHAPUS TOTAL (juga `_confirm_unfollow` + ClassVar `confirm_unfollow` dibongkar — dead code bersih). Sapuan kunci pasangan-sama v3.12.3 TETAP utuh (uncheck menyapu entri stabil + lama + IMPOR ber-pasangan sama); centang ☐→☑ tetap TANPA dialog (tambah bukan operasi destruktif); jalur pemulihan 📥 Impor Excel tak tersentuh. Terpasang di: `ui_qt/deviasi_view._on_check_toggled`, `ui_qt/anomali_radar_view._on_check_toggled`, `ui_qt/followup_view._on_check_toggled`, `ui/deviasi_view._on_tree_click`, `ui/anomali_radar_view._on_tree_click` (messagebox tak lagi diimpor modul radar). Legenda ✓ tab 📦/🧩/🚨 di-update ("unc. LANGSUNG mengeluarkan").

**(2) GROWTH DEVIASI "vs TGL 1 (Bulan)" — basis ke-4 + DEFAULT UI (hitung dari tgl 1):** rumus `(|Dev(t)| − |Dev(tgl 1 bulan itu)|) ÷ |Dev(tgl 1)| × 100` (konvensi ABSOLUT PENUH v3.17.1). Tanda + = deviasi MEMBESAR sejak awal bulan; **kolom tanggal 1 = 0,0% (TAK lagi kosong '' — beda vs 'kemarin')**. Blok bulan-lalu (Tanggal negatif = hari N bulan lalu, kronologi `_chrono (0,−iv)`): baseline = tanggal TERAWAL blok itu (-1 bila ada; -25 bila data hanya blok ekor 25•..31•). Tanggal 1 tak ada di data → tanggal terawal bulan berjalan; pembagi-0 mirror konvensi (0-0 → 0,0%; ≠0 → NaN kosong); item tanpa 3.DEVIASI → NaN semua. `GROWTH_BASIS_CHOICES = (kemarin, tgl1, mean, median)`; **combo GROWTH Qt default 'vs Tgl 1 (Bulan)'** (user bisa balik kemarin; ✕ Reset kembali tgl1; status footer segmen "· growth vs tgl 1"); matrix-penuh pra-rentang tetap (baseline stabil saat rentang digeser); **default ENGINE (key absen/invalid) TETAP 'kemarin'** — jalur Tk & snapshot lama byte-per-byte utuh (zero-regression); note export `_growth_note_text` + legenda/tooltip combo diperbarui.

**(3) AUTO FILE DEVIASI BULAN LALU — kenapa "file tidak ada":** (a) **PENCARIAN TOLERAN** `deviasi_file._scan_month_year`: bila nama canonical `{12+m}.{BULAN} {TAHUN}` tak ketemu, folder discan per-TOKEN — bulan via nama lengkap/**singkatan** (OKT/NOV/DES/AGT… peta `_BULAN_NUM`) + tahun **4-digit atau 2-digit stand-alone** ('26) DI MANA PUN di nama ("22.OKT 2026.xlsx", "OKTOBER 26.xlsx", "laporan 19.juli 2026 FINAL.xlsx" semua cocok); prioritas kandidat: canonical prefix 12+m (+2) + nama lengkap (+2) → seri = urut prioritas-ext; kandidat canonical TETAP menang mutlak (folder yang sudah benar penamaannya tak berubah — zero-regression). (b) **NORMALISASI FOLDER** `norm_dev_folder`: kutip tepi / spasi / backslash-slash ekor dibersihkan SEBELUM isdir (path config diketik manual dgn kutip atau backslash ekor membuat folder NYATA dianggap "belum ada di komputer ini" — akar "tidak bisa"); dipakai Qt `_load_dev` + Tk `_dev_bulanan_load_now` + `_dev_bulanan_cfg` + internal `auto_bulanan_paths`. (c) **PESAN DIAGNOSTIK**: kosong → menampilkan folder + bulan yang dicari (mis. "23.NOVEMBER 2026 · 22.OKTOBER 2026") + isi folder aktual (≤8 file Excel) + penjelasan pola fleksibel — user tahu KENAPA kosong, bukan sekadar "tidak ada file".

**VERIFIKASI:** test_ui_redesign **1813 PASS / 0 FAIL** (§103-D kontrak baru: uncek LANGSUNG — dialog 0 call + entri terhapus + sel ☐ + status Keluar; §103-H dead-code lenyap (confirm_unfollow & _confirm_unfollow tak ada); §103-F centang tetap tanpa dialog; §110-B3 radar uncek langsung + menyapu pair + dead-code; §110-B5 legenda baru; §120-A6 choices 4 basis; §120-A7a blok campuran +/−: baseline blok lalu = -25 & blok kini = tgl 1; §120-A7b pembagi-0 + fallback terawal; §120-B7 payload tgl1 (0,0% · +50,0% · −25,0% · −25,0%) + segmen status + key; §120-C1 note tgl1; §94-E7a fallback toleran; §94-E7b canonical menang; §94-E7c norm_dev_folder unit; §94-E7d folder ber-pemisah ekor) · test_ui_qt **72/0** (§F4/F5: uncek LANGSUNG + trip-wire dialog 0 call; §T1 combo 4 opsi default tgl1; §T2 mean; §T4 reset → tgl1) · test_mock LULUS · test_perf_parity 104/0 · test_calc_audit 71/0 · test_engine_parity 23/0 · test_ui_layout 22/0 · test_zoom_fit 38/0 · test_header_ux_perf 34/0 · test_filter_qt 39/0 · test_filter_column_deep 54/0 (1 skip data-dependent B14b) · test_filter_actions 27/0 · test_setup_nominal 25/0 · test_funnel 87/0 · test_uiux_audit 21/0 · ruff **169 == baseline** · py_compile + compileall bersih.

## v3.23.22 — EXPORT PIVOT PILIHAN MULTI-METRIK: dialog centang jenis baris saat export (mis. tanpa 8.BARANG KELUAR & 9.ACR — header barang tetap ditulis bila masih punya anak)

User: *"di export pivot nya bisa pilih jenis baris mana yang di export misalnya gak mau ada baris 8.BARANG KELUAR dan 9.ACR"*. Tombol **💾 Export Excel** tab 🧮 Pivot kini membuka **dialog centang jenis baris** SEBELUM menyimpan file: centang jenis metric yang ikut export; jenis tanpa centang **dibuang total** dari sheet. Default = semua tercentang; **batal → export SEMUA baris identik perilaku lama** (zero-regression).

**(1) FILTER INTI (`export_sheets.filter_pivot_rows_for_export(rows_data, include_metrics)`):** include None/kosong → SEMUA baris (list baru — jalur export Tk lama & Qt tanpa pemilihan tak tersentuh). Baris metric lolos bila metricnya tercentang; **header barang ditulis hanya bila masih punya ≥1 anak yang lolos** (buffer pending — barang yang seluruh barisnya dibuang ikut lenyap, tak ada header yatim); **urutan baris dipertahankan persis** (tak diurut ulang); metrik tak dikenal diabaikan sopan; input tak dimutasi (filter dijalankan atas COPY payload — payload asli aman).

**(2) DIALOG (`pivot_view` Qt — `Pilih Jenis Baris Export`):** checkbox per metrik unik payload **urut canonical `engine.METRICS`** (1.SO → 2.SALDO AKHIR → … → 10.% Growth Deviasi; metrik tak dikenal menyusul di akhir); tombol **✓ Semua / ✕ Kosongkan**; **tombol OK mati saat kosong semua** (guard ≥1 jenis via `itemChanged` live-sync); pembatalan/payload-tanpa-baris → None = tanpa filter. Builder dialog dipisah dari exec (`_build_export_metrics_dialog`) — headless-testable.

**(3) INTEGRASI `_on_export`:** pemilihan dipanggil SETELAH dialog file (urutan: pilih file → pilih jenis baris → worker); filter diterapkan pada copy payload sebelum `write_pivot_display_sheet`; hasil filter kosong (semua baris metrik terpilih tak ada di payload) → info-box jelas + export dibatalkan sopan (tak menulis file hampa). Jalur export Tk legacy **TIDAK tersentuh** (referensi regresi).

**VERIFIKASI:** test_ui_redesign **1808 PASS / 0 FAIL** (naik 6 — §121: A1 kompat None/[]/set() → semua baris identik · A2 use case user tanpa 8.BARANG KELUAR & 9.ACR + barang tanpa anak lolos dibuang bareng header · A3 header hanya lolos bila ada ≥1 anak · A4 urutan persis + input tak termutasi · A5 metrik tak dikenal → kosong / campuran → hanya dikenal · B1 edge defensif header-only + metric None) · test_ui_qt **72/0** (naik 5 — §U: U1 choices urut canonical + unknown di akhir · U2 dialog 3 item default semua tercentang + OK mati saat kosong + hidup saat ≥1 · U3 batal → None / OK → list tercentang tanpa 8.BK & 9.ACR · U4 integrasi worker menerima payload TERFILTER + header integritas + payload asli tak termutasi · U5 REGRESSION batal → payload PENUH identik lama) · test_mock LULUS · test_perf_parity 104/0 · test_calc_audit 71/0 · test_engine_parity 23/0 · test_ui_layout 22/0 · test_zoom_fit 38/0 · test_header_ux_perf 34/0 · test_filter_qt 39/0 · test_filter_column_deep 54/0 · test_filter_actions 27/0 · test_setup_nominal 25/0 · test_funnel 87/0 · test_uiux_audit 21/0 · ruff **169 == baseline** · py_compile + compileall bersih.

## v3.23.21 — GROWTH DEVIASI BASIS PEMBANDING: vs HARI KEMARIN (default = rumus lama utuh) / vs RATA-RATA |Dev| / vs MEDIAN |Dev| — baseline statistik seluruh tanggal (trend naik/turun)

User: *"saat ini growth deviasi hanya membandingkan hari kemarin sekarnag bisa gak dibandingkan dengan rata rata atau median absolute dari data deviasi nya? supaya aku bisa tau growth harian nya punya trend naik atau turun"*. Baris **10.% Growth Deviasi** tab 🧮 Pivot (mode Tanggal) kini punya **pilihan pembanding** — combo `GROWTH` di baris filter: **vs Hari Kemarin** (default — rumus v3.17.1 absolut penuh UTUH, zero-regression) · **vs Rata-rata |Dev|** · **vs Median |Dev|**.

**(1) RUMUS BASIS STATISTIK (`pivot_engine._compute_growth_vs_baseline`):** `(|Dev(t)| − baseline) ÷ baseline × 100` — konvensi ABSOLUT PENUH v3.17.1 tetap (arah dari magnitudo; tanda data asli tak berperan). Baseline = `MEAN(|Dev|)` / `MEDIAN(|Dev|)` atas **seluruh tanggal** (pembacaan display-semantics: sel tanpa baris 3.DEVIASI ≡ 0 — persis yang tampil di baris 3.DEVIASI; mirror `_v()` `_compute_growth`). **Tanda positif = hari itu DI ATAS tipikal** (deviasi membesar); rentang positif berurutan = **trend naik**, negatif berurutan = **trend turun** — persis kebutuhan user. Beda vs 'kemarin': kolom PERTAMA tetap terhitung (baseline tak butuh t−1); pembagi-0 mirror konvensi lama (0-0 → 0.0; ≠0 → NaN tampil kosong); item tanpa baris 3.DEVIASI → semua NaN.

**(2) MATRIX PENUH PRA-RENTANG (mirror growth_full 6c-01):** basis statistik memakai matrix PENUH — baseline **tidak berubah saat rentang tampilan digeser** (stabil; baris display memakai slice col_keys) — rentang 3..4 memakai baseline atas 1..4 penuh. Nilai tak dikenal (`growth_basis='xxx'`) → jatuh 'kemarin' (validasi engine; state kotor tak merusak).

**(3) STATE & UI:** key `growth_basis` di snapshot filter payload (`st` — default absen = 'kemarin': **jalur Tk lama & default Qt identik byte-per-byte** — baris growth, nilai, status, tanpa key di filters); combo GROWTH hanya relevan mode Tanggal (baris growth cuma ada di sana — visibility pola filter RESTO; mode Resto tak tersentuh); ✕ Reset Filter mengembalikan 'kemarin'; **status footer bersegmen** "· growth vs rata-rata |Dev|" / "· growth vs median |Dev|" (default TIDAK menambah segmen — string lama identik); legenda kartu filter menjelaskan 3 basis; tooltip combo menjelaskan rumus & arti tanda.

**(4) EXPORT:** note legenda sheet pivot (`write_pivot_display_sheet`) mengikuti basis via helper `_growth_note_text(st)` — 'kemarin' = teks lama **IDENTIK byte-per-byte** (zero-regression export Tk lama); mean/median menyebut pembanding + "baseline seluruh tanggal · tanda + = di atas tipikal".

**VERIFIKASI:** test_ui_redesign **1802 PASS / 0 FAIL** (naik 13 — §120: A1 mean/median exact + kolom-pertama-terhitung · A2 dev-minus magnitudo · A3 pembagi-0 · A4 sel-tanpa-baris≡0 · A5 tanpa-3.DEVIASI→NaN · A6 konstanta · B1 REGRESSION default identik v3.17.1 + status tanpa segmen · B2/B3 mean/median payload + status · B4 invalid→kemarin · B5 baseline matrix-penuh pra-rentang · B6 mode resto tanpa baris growth · C1 note export 3 basis + teks-lama identik) · test_ui_qt **67/0** (naik 4 — §T: combo 3 opsi default kemarin · mode-tanggal+MEAN → filters key + baris growth + status segmen · mode-resto combo hidden + tanpa baris growth · Reset kembali default) · test_mock LULUS · test_perf_parity 104/0 · test_calc_audit 71/0 · test_engine_parity 23/0 · test_ui_layout 22/0 · test_zoom_fit 38/0 · test_header_ux_perf 34/0 · test_filter_qt 39/0 · test_filter_column_deep 54/0 · test_filter_actions 27/0 · test_setup_nominal 25/0 · test_funnel 87/0 · test_uiux_audit 21/0 · ruff **169 == baseline** · py_compile + compileall bersih.

## v3.23.20 — LOADING SEMUA TAB COMPUTE: REKAP SELISIH IN + NOMINAL + RADAR + RINCIAN PO + KATEGORI CONFIG KINI BERINDIKATOR LOKAL (deep audit — dulu 4 tab worker compute TANPA feedback)

User: *"rekap selisih IN bleum ada loading seperti tab lainnya. dan deep audit juga tab mana yang belum ada loading"*. Deep audit loading SEMUA tab: **punya** indikator (v3.23.7 task §5): 🚀 Proses (TAHAP + indeterminate) · 🧮 Pivot ("Menghitung pivot…") · 📦 Deviasi GR/🧩 PCS ("Menghitung…"). **TIDAK punya** (worker compute berat tanpa feedback — tabel diam/mentereng selama compute): **📤 Rekap Selisih IN** (keluhan user) · **💰 Nominal Deviasi** · **🚨 Radar Anomali** · **🛒 Rincian PO** + worker `rows_4217` kartu Identifikasi Kategori (tab ⚙️ Config, profil 120k ≈ 745ms). ☑ Follow Up = render SINKRON dari store in-memory (ms-level — bukan jalur worker compute; tanpa perubahan).

**(1) HELPER `make_busy_indicator(text)` (`widgets.py`):** pasangan (QProgressBar indeterminate + QLabel muted) tersembunyi default — SATU definisi dipakai 5 view (menghapus duplikasi pola v3.23.7 yang dulu diper-copy-per-view). Kontrak tak-ada-spinner-abadi: `_busy_on()` di awal worker; `_busy_off()` dipanggil di **SEMUA jalur akhir** (done normal / done hasil-basi-dibuang / on_fail) — persis gerbang v3.23.7 (indeterminate jujur, non-modal, tab lain tetap bisa dipakai).

**(2) EMPAT VIEW DATA** (`in_selisih_view` "Menghitung selisih IN…" · `nominal_view` "Menghitung nominal…" · `anomali_radar_view` "Mendeteksi anomali…" · `rincian_po_view` "Menghitung rincian PO…"): indikator dipasang di baris tombol kartu tabel (di samping ◱ Kolom / ↔ Auto-Fit); ON di `_refresh` sebelum worker start; OFF di done-stale/done/on_fail (view punya antrean `_pending` — flush berikut membawa indikatornya sendiri). **Worker & formula TIDAK tersentuh** — murni lapisan feedback UI (render-only; 0 baris logika/output berubah).

**(3) KARTU KATEGORI tab ⚙️ Config:** indikator "Memuat daftar kategori…" di baris pencarian; ON saat worker rows_4217 start; OFF di done/on_fail gen-matching; jalur hasil-basi (gen-mismatch) **TIDAK menyentuh indikator** (worker baru pemiliknya — menutup di jalur basi akan mematikan spinner worker yang masih berjalan).

**VERIFIKASI:** test_zoom_fit **38 PASS / 0 FAIL** (naik 5 — L5-in_selisih/L5-nominal/L5-radar/L5-rincian: tampil saat compute & hilang saat selesai, pola cek L3/L4 + L6 kontrak helper make_busy_indicator: indeterminate range 0,0 + textVisible False + fixedWidth 90 + tersembunyi default + label muted) · test_ui_redesign 1789/0 · test_ui_qt 63/0 · test_mock LULUS · test_perf_parity 104/0 · test_calc_audit 71/0 · test_engine_parity 23/0 · test_ui_layout 22/0 · test_header_ux_perf 34/0 · test_filter_qt 39/0 · test_filter_column_deep 54/0 · test_filter_actions 27/0 · test_setup_nominal 25/0 · test_funnel 87/0 · test_uiux_audit 21/0 · ruff **169 == baseline** (0 isu baru; B023 lambda-loop test di-bind default-arg) · py_compile + compileall bersih.

## v3.23.19 — HIGHLIGHT RESTO KONFIGURABEL: PILIH RESTO DI TAB ⚙️ CONFIG → SEL KOLOM RESTO TAB DEVIASI GR/PCS BG AMBER (config.json 'RestoHighlight' + live-apply tanpa re-run pipeline)

User: *"tambahkan fitur highlight nama resto dong. jadi ada config di awal supaya aku bisa pilih resto mana yang mau aku highlight di kolom nama resto pada tab deviasi gr dan deviasi pcs"*. Fitur era v3.11.40 (highlight resto hardcode `RESTO_KHUSUS = {MLGPAR, BDGSEK}` — dibongkar v3.23.17 FIX-1 atas permintaan user saat itu) di-RESTORE kini **DRIVEN-CONFIG**: user memilih sendiri resto mana yang di-highlight; default kosong = tabel polos **identik v3.23.17–18** (kontrak zero-regression — key `resto_khusus_cells` default `[]` aman di kedua UI via `.get()`).

**(1) KARTU "HIGHLIGHT RESTO" TAB ⚙️ CONFIG (`config_view.py`):** kolom teks code resto (dipisah koma) + tombol **"✓ Pilih dari Data…"** — dialog centang resto dari NAMA RESTO unik data pipeline aktif (tanpa data → petunjuk + ketik manual) + kolom "tambah resto lain" + tombol **"💾 Terapkan & Simpan"**: persist config.json key `'RestoHighlight'` (atomic tmp+replace, pola `_save`) + **LIVE-APPLY** ke singleton → engine GR/PCS → re-render tabel **tanpa re-run pipeline** (highlight = lapisan render payload — pivot cache tetap valid) + log `[HIGHLIGHT RESTO] n resto tersimpan & diterapkan` + statusbar. Label kartu menampilkan set aktif ("Aktif: 2 resto · MLGPAR, BDGSEK" / "tanpa highlight"). **↻ Reload Config** ikut live-apply key yang diedit manual di config.json (parity instant-apply KategoriManual v3.23.16) — keluhan kelas "tidak ngelink" tidak terulang.

**(2) STATE BERSAMA `SharedRestoHighlight` (`shared_state.py`, pola SharedKategori):** normalisasi strip+upper + dedup + buang elemen kosong (match case-insensitive — kontrak RESTO_KHUSUS v3.11.40 supaya drift whitespace/case data tetap tertangkap: data "Mlgpar " tetap ter-highlight bila "MLGPAR" dipilih); `set()` guard anti-loop (nilai sama → False, listener tidak dipanggil); pub-sub → view GR & PCS keduanya mengikuti. `AppContext` men-seed nilai awal dari `Config.RestoHighlight` (config invalid → kosong) + bridge signal Qt `shared_changed("resto_highlight")`.

**(3) ENGINE (`deviasi_engine.py`):** class-attr `resto_highlight: frozenset = frozenset()` di `DeviasiEngineMixin` (default = TANPA highlight — Tk legacy & engine headless tak menyentuhnya → perilaku lama utuh); `_prepare_rows` mengumpulkan `resto_khusus_cells` [(iid,'Resto')] untuk baris resto terpilih (match `resto.strip().upper() in resto_highlight`), dikembalikan di payload. **Konsumsi dua UI:** Qt `deviasi_view._render_rows` `_merge_hl(bg="#fef3c7")` (amber-100 kontrak v3.11.40; BackgroundRole — tak tersentuh whitelist warna FONT kolom CEK v3.23.17/18) · Tk `deviasi_view` tag `resto_khusus_cell` (configure bg #fef3c7 + payload get + `apply_cell_tag` di `_reapply_cell_tags` — dipasang ulang pasca sort/clone, pola `_neg_cells`).

**(4) VALIDASI CONFIG (`config.py`):** key `'RestoHighlight'` = list string; hilang → `[]` (config lama tetap jalan); tipe salah (mis. string "MLGPAR") → peringatan + kosong — pola KategoriManual/KategoriBarang4217 audit 61-a F1 (mencegah iterasi per-karakter). Template `config.json` + `_comment_resto` ikut ter-commit (terlihat di Info Config read-only).

**VERIFIKASI:** test_ui_redesign **1789 PASS / 0 FAIL** (naik 9 — §119 baru: A1–A3 validasi config · B1–B2 normalisasi + pub-sub singleton · C1 default = [] zero-regression · C2 set 2 resto → 6 sel dari 8 baris termasuk drift case/whitespace · C3 re-set kosong → sel hilang · C4 pasca-sort reapply) · test_ui_qt **63/0** (naik 5 — §S: singleton ctx + seed engine GR/PCS · set live-link kedua engine · render hl bg #fef3c7 = jumlah baris · anti-loop + reset · kartu Config terpasang) · test_mock LULUS · test_perf_parity 104/0 · test_calc_audit 71/0 · test_ui_layout 22/0 · test_zoom_fit 33/0 · test_header_ux_perf 34/0 · test_filter_column_deep 54/0 · test_funnel 87/0 · test_uiux_audit 21/0 · ruff **169 == baseline** (0 isu baru) · py_compile bersih.

## v3.23.18 — CEK "TANPA SISTEM" GAP DUA ARAH (saldo sistem ada & saldo kolom H tidak ada ikut ber-label) + PULIHKAN MINUS-MERAH TAB DEVIASI GR/PCS DI BAWAH WHITELIST WARNA KOLOM CEK

User: *"analisa kolom cek yaitu tanpa sistem kok gak ada ya? itu kondisi di mana saldo sistem ada saldo nya dan saldo kolom H tidak ada atau sebaliknya? Di tab deviasi gr dan deviasi pcs kok nilai minus tidak berwarna merah? Deep audit juga jangan ada bug baru dan push to git hub repo stock monitoring"*. Dua perbaikan akar + deep audit 15 suite.

**(1) CEK "TANPA SISTEM" — GAP SIMETRIS DUA ARAH (`deviasi_engine.cond_tanpa_sistem`):** akar keluhan "kok gak ada" — sejak v3.20.x label hanya mencakup SATU arah gap: saldo rekap kolom H ADA NYATA (baris 1.SO terekam di H & ≠ 0) TAPI sisi sistem tidak bersaldo (tak di-peta 42.17 / di-peta bersaldo 0). Arah BALIK — persis deskripsi user "saldo sistem ada saldo nya dan saldo kolom H tidak ada" — TIDAK pernah ber-label: pasangan di-peta 42.17 bersaldo ≠ 0 dengan kolom H kosong (SO rekap H = 0: baris 1.SO tak direkam di H maupun terekam bernilai 0 — keduanya tampil '-' di kolom SO H; termasuk barang saldo-only 42.17 seperti BUMBU PASTA KUAH v3.9.32) tidak memicu label apa pun → 0 baris ber-label → CEK ▾ dinamis v3.23.17 (opsi tanpa baris disembunyikan) ikut menyembunyikan opsi "Tanpa Sistem" — dari sudut pandang user analisa itu "hilang". Kini `cond_tanpa_sistem = arah(b) lama | arah(a) baru (_ss_mask & sistem ≠ 0 & so_h == 0)` — gap 42.17↔rekap SIMETRIS: satu sisi bersaldo nyata & sisi lainnya kosong → label terpicu ke arah mana pun. Kontrak lama UTUH di SEMUA batas (§117-A1/A2/A5/A7/A8 tetap hijau, ditambah 4 cek baru A9–A12): (i) pasangan TAK di-peta (Sistem = fallback running-stock, apapun nilainya) & SO 0 → TETAP TANPA label (analisa palsu v3.20.1 — arah (a) menuntut `_ss_mask` sehingga fallback tak pernah memicu); (ii) di-peta bersaldo 0 & kolom H 0 ("keduanya kosong") → TETAP TANPA label; (iii) di-peta ≠ 0 & SO rekap ≠ 0 → TETAP TANPA label (deviasi terverifikasi basis 42.17, bukan gap); (iv) SO H minus (-25) = saldo nyata tercatat → bukan arah (a) (kolom H ADA saldonya); (v) mode 'pivot' / peta kosong → kondisi mati utuh. Konsumen otomatis mengikuti label: tag baris `cek_tanpa_sistem` + warna `#4d7c0f` (Tk & Qt), CEK ▾ kini menawarkan "Tanpa Sistem" begitu ada barisnya, footer 'CEK n', snapshot follow-up 'cek', popup Temuan CEK. Legenda Tk & Qt disinkron: "Tanpa Sistem · gap dua arah: (SO rekap H ≠0 & 42.17 TIDAK/NOL) ATAU (42.17 ≠0 & kolom H kosong)". Probe E2E pasca-fix (mock dataset penuh via pipeline): baris GR "BUMBU PASTA KUAH" (42.17-only, saldo 84, tanpa rekap H) kini ber-label & CEK ▾ menawarkannya (K1 labels=['Tanpa Sistem'] present={'Tanpa Sistem'}) — sebelum fix: tanpa label & opsi tersembunyi. **Perubahan BUSINESS LOGIC atas instruksi eksplisit user** (kelas yang sama dengan RI Balancing v3.23.17): tes §117 diperluas (4 asersi baru A9–A12: arah-(a) terekam-0 · arah-(a) tanpa-baris · batas SO-minus · batas fallback tanpa-rekam) — BUKAN dimatikan; total 1780 PASS.

**(2) MINUS-MERAH TAB DEVIASI GR/PCS PULIHKAN DI BAWAH WHITELIST WARNA CEK (`src/ui_qt/models.py` ForegroundRole):** akar keluhan "nilai minus tidak berwarna merah" — v3.23.17 FIX-3 memasang gerbang whitelist `set_font_color_columns(("CEK",))` yang mengembalikan `None` untuk SEMUA sel di luar kolom CEK SEBELUM cek minus-merah dievaluasi → warna SEMANTIK angka negatif (NEG_FG #dc2626 — sinyal data, bukan dekorasi) ikut mati di kolom Deviasi/Nominal/Dev to BOM%/Dev. Bulan Lalu pada tab 📦/🧩 — minus-merah universal v3.23.16 "hidup di tabel TAB LAIN" tetapi justru mati di dua tab yang paling penting. Kini kontrak DUA LAPIS: gerbang whitelist tetap mematikan warna DEKORATIF di luar CEK (zero-abu, warna-label-baris, COM), TAPI meneruskan NEG_FG untuk nilai minus (numerik < 0 ATAU string display minus-kurung "(1.234,5)" / minus-depan "-1.234" via `_is_neg_display` ketat) — deviasi negatif kini MERAH lagi di tab 📦/🧩 selaras tab lain & parity Tk (`neg_cell` tag selalu hidup di Tk). Kolom CEK tak tersentuh (label utama/com tetap berwarna); BackgroundRole/heat Rank/zebra/baris-aktif tak tersentuh. Probe render (17 PASS): F1 kolom non-CEK hanya minus-merah (0 warna dekoratif) · F1b sel minus ber-merah aktif · F2 CEK #92400e tetap · F3 "(1.234,5)" non-CEK → MERAH (dulu default — kontrak diperbarui) · F3b sel positif → default · F4 tanpa-whitelist merah tetap.

**(3) DEEP AUDIT — 15 SUITE GATE + LINT + COMPILE, 0 REGRESI:** test_ui_redesign **1780 PASS / 0 FAIL** (naik 4 — asersi baru §117-A9..A12; kontrak §117 lama A1–A8 utuh, §118 pin-regresi utuh) · test_mock ALL PASS · test_calc_audit 71/0 · test_perf_parity 104/0 (harness parity menyasar fungsi panas optimasi v3.23.15 — kondisi `cond_tanpa_sistem` BUKAN objek parity; perubahan business logic terdokumentasi di entri ini atas instruksi eksplisit user, kelas yang sama dengan RI Balancing v3.23.17) · test_engine_parity 23/0 · test_ui_qt 58/0 · test_ui_layout 22/0 · test_zoom_fit 33/0 · test_header_ux_perf 34/0 · test_filter_qt 39/0 · test_filter_column_deep 54/0 · test_filter_actions 27/0 · test_funnel_click 87/0 · test_uiux_audit 21/0 · test_setup_nominal 25/0 · probe_v32317_render 17/0 (kontrak minus-merah baru) · ruff **169 == baseline** (0 isu baru; ISC004 legenda diperbaiki sebelum commit) · py_compile bersih.

## v3.23.17 — HEAT MAP KOLOM RANK + WARNA FONT KHUSUS KOLOM CEK + HAPUS HIGHLIGHT RESTO BDGSEK/MLGPAR + AKAR DOBEL-KLIK ✓ FOLLOW-UP + PULIHKAN ↻ REFRESH FILE SUMBER PER-FILE (akar "refresh tidak terjadi apa apa") + ATURAN RI BALANCING = PO BUKAN BULAN INI/LALU + CEK ▾ DINAMIS DARI DATA + DEAD CODE SWEEP

User: *"Hapus higthligt pada resto BDGSEK DAN MLGPAR di tab deviasi gr dan deviasi pcs. Buat heat map pada rank di tab deviasi gr dan deviasi pcs. Seperti nya ada bug ketika aku klik follow up pada tab deviasi gr dan deviasi pcs — ketika klik muncul pop up yang mana itu harusnya pop up konfirmasi seperti nya ketrigger. refresh sumber juga tidak bisa per file seperti dulu ya? atu cek barangkali ada bug karna ketika aku refresh tidak terjadi apa apa. BISA GAK pada tab deviasi gr dan deviasi pcs jangan terlalu banyak warna font kecuali untuk kolom cek. analisa RI balancing pada kolom cek kondisi nya harusnya jika Nomor PO PO.2026.11.26783 pada angka 11 itu bukan bulan ini atau bulan lalu — misal aku proses bulan ini dan nomor POnya PO.2026.12.02043 dan bulan lalu PO.2026.11.27838, yang meneuhi RI balancing adalah nomor PO PO.2026.09.27838 misal nya. pada semua tab filter bisa gak jika misal filter pada kolom CEK 'Tanpa Sistem' aku klik tidak ada muncul data maka filter 'Tanpa Sistem' tidak perlu ditampilkan — ini juga berlaku global ya. pastikan dead code terhapsus juga"*. Tujuh perbaikan akar + satu sweep, semuanya di UI produksi PySide6 / business engine bersama.

**(1) HAPUS HIGHLIGHT RESTO BDGSEK/MLGPAR (tab 📦 Deviasi GR / 🧩 Deviasi PCS):** sel Resto resto khusus (payload `resto_khusus_cells`, bg amber `#fef3c7` + fg `#92400e`, v3.11.40) dibongkar total — engine berhenti mengumpulkan (`RESTO_KHUSUS` frozenset dihapus dari `deviasi_engine` = dead code), payload key tidak lagi di-emisi, konsumsi Qt (`_merge_hl` bg) & Tk (`apply_cell_tag resto_khusus_cell` + `tag_configure` + init list) dihapus. Sel Resto kini polos seperti resto lain. Tab ⚖ Saldo Minus punya `RESTO_KHUSUS` **sendiri** di `saldo_minus_engine` (di luar permintaan) — TIDAK tersentuh.

**(2) HEAT MAP KOLOM RANK:** `_rank_heat_bg(value, col)` via API model `set_heat_map` (API sudah ada sejak desain model; dok modul basi "set_heat_column" dikoreksi): rank **1** (|Deviasi| terbesar per grup Nama Barang) = merah pekat **red-700 `#b91c1c`**, memudar LINEAR ke tanpa-warna pada rank **≥ 12** (interpolasi RGB red-700→putih; putih murni = None → zebra normal); nilai `'-'` (deviasi 0 → tanpa peringkat) tidak diwarnai; teks sel tetap warna default. Urutan BackgroundRole model utuh: highlight sel → baris aktif (v3.23.10 "ke mana aku melihat menang") → **heat** → warna baris → zebra. Legenda footer ditambah "Rank = heat (merah pekat = deviasi terbesar per grup barang)".

**(3) AKAR DOBEL-KLIK ✓ FOLLOW-UP "POPUP KONFIRMASI KETRIGGER":** dobel-klik di area sel ✓ = **DUA toggle beruntun** — klik-1 menambah baris ke daftar ☑ (silent, by-design v3.12.3), klik-2 LANGSUNG melepasnya → dialog konfirmasi "Keluarkan dari daftar Follow Up?" meledak tepat setelah user BARU menambah (atau saat refleks dobel-klik membuka detail). Fix: logika toggle diekstrak ke `DataTable._toggle_check_cell(idx)` + **GERBANG ANTI-DOBEL** — klik ✓ kedua pada BARIS SAMA dalam interval `doubleClickInterval()` Qt = no-op. Kontrak v3.12.3 utuh: uncek klik-tunggal yang disengaja TETAP dikonfirmasi; klik ✓ baris lain tetap bekerja; jalur keyboard/`setData` (dipakai test) tak tersentuh. Parity catatan: handler Tk `_on_tree_click` juga hanya `Button-1` (kelas bug sama di Tk — jalur produksi Qt yang diperbaiki).

**(4) PULIHKAN ↻ REFRESH FILE SUMBER PER-FILE (Qt) — akar "refresh tidak terjadi apa apa":** DUA lapis akar di `MainWindow._on_refresh_sources` lama: (a) dialog per-file Tk v3.9.37 **tidak pernah di-port** — Qt hanya menebak nama fungsi cache (`clear_read_cache`/`invalidate_read_cache`) yang **TIDAK ADA** di helpers (API asli `read_cache_invalidate`) → `getattr` None → **invalidasi tidak pernah terjadi senyap** + pesan "Cache baca file sumber dibersihkan" **bohong** → re-run menyajikan cache lama → "tidak terjadi apa apa"; (b) kemampuan pilih file hilang total. Kini `src/ui_qt/refresh_sources.py` port penuh parity Tk: daftar SEMUA file Excel sumber (folder `Folders[key]` + RootPath workbook gabungan) ber-checkbox per file · default tercentang = file **berubah sejak pipeline TERAKHIR MULAI** (basis waktu MULAI — v3.14.1 FIX S-18) dengan badge "● berubah + waktu" amber · baris folder Hilang merah tak-bisa-diceklis (2f-06) · tombol ✓Semua/Kosongkan/✓Berubah · **↻ Refresh Terpilih** (invalidasi selektif `read_cache_invalidate(paths)` — file lain tetap pakai bacaan cache) / **↻ Refresh Semua** (buang seluruh cache) · dialog MODAL + gate `can_refresh` dicek SEBELUM invalidasi (audit 66 #4 — pipeline hidup menolak dengan cache utuh) · pintu kedua tombol "↻ Refresh File Sumber…" di kartu kontrol tab 🚀 Proses (parity Tk dua tombol) · `ctx.last_run_started_at` dicatat `proses._start()`. Log jujur `[REFRESH] N bacaan file terpilih dibuang — file itu akan dibaca ulang dari disk`.

**(5) WARNA FONT KHUSUS KOLOM CEK (tab 📦/🧩):** model baru `set_font_color_columns(cols)` — whitelist ForegroundRole; deviasi memasok `{"CEK"}` → sel di luar CEK menampilkan teks DEFAULT (minus-merah per-sel, zero-abu, warna-label-baris = semuanya dimatikan di kolom lain), sel CEK tetap berwarna (com tinggi/rendah bold+fg + warna label utama). BackgroundRole/heat/zebra/baris-aktif TIDAK tersentuh — murni penyucian warna font per kolom. Minus-merah universal v3.23.16 TETAP hidup di semua TAB LAIN (whitelist None = perilaku lama). User: "jangan terlalu banyak warna font kecuali untuk kolom cek".

**(6) ATURAN RI BALANCING = PERIODE PO BUKAN {bulan proses, bulan lalu} (klarifikasi user — logic change EXPLISIT atas permintaan):** `_ri_balancing` (doc_codes, konsumen: CEK utama Deviasi GR/PCS via `ri_balancing_docs`, popup Rincian IN, Catatan Audit B1) — bulan proses per-dokumen: Tanggal POSITIF (rekap berjalan) = bulan nomor RI-nya; Tanggal NEGATIF (dokumen bulan lalu) = bulan RI + 1; invalid → fallback bulan RI. Flag ⟺ periode PO ∉ {bulan proses, bulan lalu}. Contoh user: proses Desember → PO.2026.12 (bulan ini) & PO.2026.11 (bulan lalu) **normal**; PO.2026.09 → "RI Balancing". Menggantikan aturan periode bisnis 26→25 v3.9.24 — akar salah-flag keluhan: RI bertgl 26-31 menyeret bulan +1 ke "periode" → PO **bulan lalu** (PO.2026.11 saat proses Des) SALAH-FLAG balancing; fallback 2-arg (tanpa tanggal) ikut diperbaiki (bulan sebelum RI kini normal — dulu konservatif flag). `_ri_period_months` DIHAPUS (dead code) + re-export shim dibersihkan. §34 test di-rewrite penuh ke aturan baru (8 unit + frame + GUI); test_ui_redesign **1776 PASS / 0 FAIL** (naik 1), test_mock LULUS.

**(7) CEK ▾ DINAMIS DARI DATA (prinsip global "opsi tanpa baris disembunyikan"):** `CekFilterMenu` kini menerima `labels` dinamis dari `labels_provider` → `view._cek_filter_labels()`: label utama (`__cek_label` model) yang **ADA di tabel saat ini** (urut kanonik) + label TERPILIH aktif (0 baris tetap tampil supaya bisa di-uncheck — parity perilaku funnel "(n=0)") + `(tanpa CEK)` hanya bila ada baris tanpa label. Dulu STATIS 22 label (`CEK_FILTER_LABELS`) — klik "Tanpa Sistem" tanpa baris = tabel kosong (keluhan user). Funnel ⧩ per-kolom SEMUA tab SUDAH data-driven (provider `_hf_values` / df model) — CEK ▾ ini satu-satunya daftar statis tersisa → prinsip global tuntas.

**(8) DEAD CODE SWEEP (user: "pastikan dead code terhapus juga"):** 6 simbol 0-call-site dihapus (bukti grep ekakta seluruh repo, pola v3.16.0): `widgets.StatusChip` + `widgets.busy_feedback` (Qt, 0 pemanggil) · `helpers.text_between_delimiters` SKALAR (hanya `vec_` dipakai fn_3224/4205/4217/4215) · `append1._value_to_text` SKALAR (hanya `_value_to_text_series` dipakai; semantik terdokumentasi + test_calc_audit §G) · `theme.font_scale` · `ui_qt/shared.settings_path` (settings.json via `shared_state`). Ikut dari sesi ini: `RESTO_KHUSUS` deviasi_engine + `_ri_period_months` + payload `resto_khusus_cells` + dok basi "set_heat_column".

**VERIFIKASI (15 suite + gate):** test_ui_redesign **1776/0** · test_mock LULUS · test_perf_parity **104/0** (ZERO OUTPUT REGRESSION) · test_calc_audit 71/0 · test_ui_qt 58/0 · test_engine_parity LULUS · test_filter_qt / test_filter_column_deep / test_filter_actions_v32312 / test_funnel_click_all_tabs / test_header_ux_perf / test_ui_layout / test_zoom_fit / test_uiux_audit_v32311 / test_setup_nominal_v32313 hijau · ruff **169 == baseline** (0 isu baru, gerbang maks 201) · py_compile bersih. Probe E2E ter-commit: `probe_v32317_render.py` (15 cek: heat aktif · kolom non-CEK bebas warna font · CEK tetap berwarna · resto tanpa amber · ✓ add tanpa dialog · uncek konfirmasi muncul · dobel-klik no-op · CEK ▾ hanya label ber-data) + `probe_v32317_refresh.py` (12 cek: scan 17 file sumber · file disentuh → ● berubah + tercentang + selected_paths tepat · invalidasi selektif 14→13 entry · refresh semua → 0 entry · gate pipeline-hidup menolak cache utuh · log [REFRESH] · last_run_started_at).

## v3.23.16 — MINUS MERAH UNIVERSAL SEMUA TABEL + AKAR "TIDAK NGLINK": KETIK KOLOM H & MANUAL KEY DI CONFIG LANGSUNG TERHUBUNG KE TAB DEVIASI GR/PCS (live-link parity Tk + sinkron 2 arah penuh pra-pipeline)

User: *"semua yang minus diberi warna merah ya dan deep audit dan perbaiki dan push to git hub. Cari juga penyebab kenapa di config misal aku ketik manual key atau kolom H nya untuk tab deviasi gr dan deviasi pcs kenapa seperti tidak ngelink. cek juga yang lain"*. Deep audit menemukan **3 AKAR "tidak ngelink"** di jalur UI Qt (kartu Pra-Pipeline tab 🚀 Proses + tab ⚙️ Config) + 1 permintaan pewarnaan — semua diperbaiki di AKARNYA dengan parity implementasi Tk (`src/ui/app.py` kartu pra-pipeline v3.11.56/57 yang memang sudah benar; Qt-nya yang tertinggal saat migrasi v3.22.x).

**(1) MINUS MERAH UNIVERSAL — `models.py` ForegroundRole + deteksi `_is_neg_display`:** sel angka NEGATIF kini merah (`NEG_FG #dc2626`) di **SEMUA tabel semua tab** — termasuk radar anomali, rincian PO, saldo sistem minus, popup detail deviasi, follow-up, pivot, rekap selisih IN — bukan hanya kolom yang punya `neg_cells` eksplisit view. Dulu hanya 2 kelas sel yang merah: (a) angka MENTAH < 0 (tapi hampir semua kolom justru menyimpan STRING TERFORMAT — hitam polos) dan (b) kolom ber-payload `neg_cells` (Deviasi/Nominal/Dev to BOM%/Dev. Bulan Lalu di 📦/🧩 dsb.); kolom SO/Sistem/COM/ACR/radar/rincian-PO yang menampilkan "(1.234)" minus-kurung konvensi Indonesia TETAP HITAM. Kini string display bernilai negatif — **"(1.234,5)"** / **"(26,97)%"** (minus dalam kurung — konvensi `_fmt_num`/`_fmt_pct`/`_fmt_dev_lalu` engine) ATAU **"-1.234"**/unicode "−" — dideteksi KETAT (`_NEG_DISPLAY_RE`: digit wajib di awal+akhir, hanya '.' ',' di tengah, suffix '%' opsional, magnitude > 0) → merah. Non-angka TIDAK terpengaruh: "(Kosong)", "26•", "3 hari", "×2,5", "(Tanpa Kategori 42.17)", "0,00%", "(0,00)" (nol bukan minus), "(1.234) kg" (unit bukan konvensi format) tetap warna normal — parser sort `_parse_num_id` yang longgar (angka-pertama-saja) SENGAJA tidak dipakai utk pewarnaan. Urutan cek dipertahankan: overlay highlight sel → warna baris → deteksi minus — jadi merah BARU hanya menambah sel yang sebelumnya hitam, TIDAK menimpa pewarnaan eksplisit yang sudah ada (neg_cells/zero_cells/amber COM dsb. tetap menang). Perilaku render-only: nol baris logika/output/fingerprint berubah.

**(2) AKAR #1 "kolom H tidak ngelink" — `process_view.py` TANGGAL H live-link (parity Tk `_on_pre_h_change`):** ketik/panah nilai H di kartu Pra-Pipeline tab 🚀 Proses kini **LANGSUNG** `lock_preset` + persist `settings.json` + notify SEMUA listener view (Deviasi GR/PCS recompute + Radar refresh via bridge `shared_changed`) — QSpinBox `valueChanged` menembak saat nilai ter-COMMIT (Enter / fokus pergi / panah ▲▼ — ketik lalu klik tab lain pun tetap masuk). Dulu nilai terketik **HANYA ter-commit saat klik 🚀 MULAI PROSES** (`_toggle_run` flush) — persis keluhan user "aku ketik manual kolom H nya untuk tab deviasi gr dan deviasi pcs kok seperti tidak ngelink" (nilainya ketinggalan di spin kalau user langsung pindah tab). Bonus akar terkait: nilai awal spin kini dari `ctx.shared_h.h` AKTUAL (parity Tk `StringVar(value=str(self._shared_h.h))`) — dulu hardcoded `load_h_preset() or 26` → mode Auto menampilkan 26 padahal shared_h deteksi hari-standar {7,14,25}=25 → saat Auto di-uncheck, preset yang DIKUNCI adalah 26 (salah) bukan 25 yang sedang dipakai; checkbox "Auto" (check) kini juga SNAP H dari data/kalender (parity Tk `_on_pre_auto_toggle(True)` — dulu H lama tergantung sampai render berikutnya).

**(3) AKAR #2 — sinkron 2 ARAH penuh pra-pipeline (parity Tk `_on_pre_h_sync`/`_set_pre_var`):** H/AMBANG ACR/COM/DRASTIS/MANUAL/SALDO SISTEM diubah dari kartu Filter tab 📦/🧩 Deviasi (Apply H / spin ambang) → kontrol pra-pipeline tab 🚀 Proses ikut menampilkan nilai yang dipakai SEKARANG (`blockSignals` — update display tidak memicu edit-back; dulu beku menampilkan nilai startup — stale/menipu). Sebaliknya ketik di pra-pipeline → view refresh (arah #2 di atas). Dua arah kini benar-benar terhubung — "Nilai sinkron 2 arah dengan kartu Filter tab 📦/🧩" kontrak asli v3.11.56 Tk akhirnya berlaku penuh di Qt.

**(4) AKAR #3 "manual key tidak ngelink" — `config_view.py` ↻ Reload Config live-apply KategoriManual:** user mengedit `KategoriManual` MANUAL di config.json (mengetik sendiri key "nama barang": "kategori") → klik **↻ Reload Config** → mapping kini LANGSUNG diterapkan ke data aktif (mutasi kolom KATEGORI `append1_df` in-place + notify SEMUA view ber-kategori: Deviasi GR/PCS · Pivot · Nominal · Rekap Selisih IN — jalur `_apply_kategori_manual_live()` yang SAMA dgn tombol 🎯 Identifikasi) + log umpan balik `[KATEGORI MANUAL] Config dimuat ulang — N baris KATEGORI langsung diterapkan`. Dulu: mapping baru hanya TAMPIL di daftar kanan "Mapping manual tersimpan", TETAPI kolom Kategori (app) tab 📦/🧩 dsb. tetap nilai lama sampai pipeline di-run ulang — persis keluhan "ketik manual key untuk tab deviasi gr dan deviasi pcs tidak ngelink". Tooltip tombol ↻ kini menjelaskan perilaku. Startup (tanpa data): no-op 0 baris — aman.

**(5) ROBUSTNES TES (lingkungan minimal — bukan melemahkan cek):** `test_engine_parity.py` §3 (anak-proses import ui_qt tanpa tkinter) kini preload `_qtbootstrap.ensure_qt_system_libs()` di DALAM anak-proses juga — dulu hanya proses induk; sistem TANPA libEGL sistem (container/sandbox minimal) membuat `from PySide6.QtGui import QAction` gagal di anak → §3 FAIL palsu lingkungan (bukan kebocoran tkinter — CI ubuntu runner memang punya libEGL sehingga hijau). `test_uiux_audit_v32311.py` ditambah pola preload yang sama (pola `test_ui_qt.py` yang sudah benar). Yang diperiksa tidak tersentuh: leak-check tkinter identik.

**VERIFIKASI:** probe fungsional langsung E2E MainWindow (dataset dummy 2-baris + config/settings tmp): A spin-H == shared_h init · B ketik H pra-pipeline → `shared_h`/`preset_locked`/engine GR/PCS/persist `h_preset` SEMUA nilai baru (live-link terbukti) · C Apply H dari tab 📦 → spin Proses ikut · D ambang ACR dari tab 📦 → spin Proses ikut · E Auto → preset lepas + snap + display · F ↻ Reload Config dengan KategoriManual manual → kolom KATEGORI data aktif berubah 'BEBAN GAS - RESTO' · G detektor minus 15 kasus (positif+negatif edge: "(Kosong)"/"3 hari"/"26•"/"(0,00)"/"(1.234) kg" ditolak). GATE 15 suite regresi penuh hijau: test_ui_redesign **1775/0** · test_mock LULUS · test_perf_parity **104/0** · test_engine_parity **23/0** · test_calc_audit 71/0 · test_ui_qt 58/0 · test_ui_layout 22/0 · test_zoom_fit 33/0 · test_header_ux_perf 34/0 · test_filter_column_deep 54/0/1 · test_funnel_click_all_tabs 87/0 · test_filter_qt 39/0/2 · test_filter_actions_v32312 27/0 · test_setup_nominal_v32313 25/0 · test_uiux_audit_v32311 21/0 · ruff bersih (0 isu baru).

## v3.23.15 — PERF ZERO-LOGIC: ENGINE MAPS FACTORIZE-VECTORIZE 3.8–5.0× · RAM −72..−95% · PIPELINE/RENDER TWIN (output 100% identik — bukti parity 104 cek + fingerprint 26 kunci + 15 suite regresi hijau)

User: *"performa deep optimization — Zero Logic Change · Zero Output Regression · Lower RAM · Faster Processing"*. Kontrak kelas besi dipegang penuh: **setiap** fungsi yang diubah dibandingkan lawan SALINAN VERBATIM implementasi pra-optimasi (frozen reference @ 728008f) pada dataset adversarial + acak; benchmark before/after diukur di mesin & dataset sama, sekuensial, best-of-3. Laporan lengkap + tabel: **`docs/PERFORMANCE_OPTIMIZATION_REPORT.md`**; harness bukti: `test_perf_parity.py` (104 cek) + `benchmarks/engine_bench.py` + `benchmarks/fingerprint.py` (semua BARU, ter-commit).

**(1) STAGE 3 — ENGINE MAPS 900k (loop per-baris → factorize-vectorize):** `anomali_shift._pair_frames` **5.01×** (3.62→0.72 s @ 903.960 baris; RAM peak **−73%**) — pasangan → kode integer (3 factorize + kombinasi), Σ IN/BM/SO via `np.bincount` (penjumlahan BERURUTAN BARIS — bit-identik `slot[0] +=` lama), DEV last-wins segmen stable-sort, IN slot nomor/PO ordered-dedup keep-first per (pasang,tgl) — **urutan kunci `out`/`in` = kemunculan-pertama persis jalur lama**. `radar_engine._pair_series_maps` **4.71×** (RAM **−95%**; last-wins per (pasang,tgl) via lexsort stable + dict(zip) per segmen). `radar_engine._pair_kategori_map` **3.88×** (RAM −72%; mask non-blank + keep-first). Radar flow penuh `detect_shift_anomalies` **3.80×** (3.57→0.94 s; output DataFrame identik 3 mode saldo-sistem).

**(2) HELPERS BARU `map_unique(series, fmt)` — unique-first twin `series.map(fmt)`:** factorize C-level → formatter hanya dijalankan untuk NILAI UNIK; baris NA (kode -1) diformat per-baris (None vs NaN vs `pd.NA` dibedakan persis `.map`); dtype bool inference mirror `.map`; name/index dipertahankan; nilai tak-hashable → fallback `.map`. Kontrak: formatter murni fungsi nilai & invariant-ekualitas (kelas formatter produksi SEMUANYA memenuhi — float-coercing/string-based; GUARD khusus disiapkan untuk formatter non-invariant `_filter_disp_value` di filter_disp_mask: object dtype ber-unik non-str [int 1 vs float 1.0 — `str()` beda utk nilai ekual] → jalur `.map` asli eksak).

**(3) STAGE 2 — PIPELINE `.map` → twin series + regex precompiled:** twin `norm_nama_*_key_series` (pre-existing, paritas per-elemen terdokumentasi + dibuktikan ulang §5) dipasang di SEMUA peta besar: main `_extract_append1_maps` (SA/BK) · fn_audit ×4 blok (SO Kemarin, Kode IT/RI, PO Menunggu, COM Qty BK) · in_selisih (kunci dup + fallback `_detail_for` + `_tgl_key`) · doc_codes `duplicated_doc_numbers` · deviasi_engine (override 42.17, Dev. Bulan Lalu, RI Balancing, Beda-Resto-Lain). Tahap audit **1.31–1.45×** (1.44→1.03 s @549k); pipeline end-to-end 1.06–1.10× (dibatasi I/O Excel 190 file — jujur dilaporkan). Regex module-level precompiled dgn **semantik per-situs dipertahankan**: `helpers._WS_COLLAPSE_RE` · `nominal_common._KAT_COM_RE_I/_KAT_PKG_RE_I` (jalur lambda ber-IGNORECASE; `str.contains` :714 tetap string case-SENSITIVE — kelas perubahan-semantik TERCIPTA lalu DICEGAH saat probe) · `deviasi_file` ×3 · `deviasi_engine._COL_H_RE` (import re per-panggilan dihapus).

**(4) STAGES 4–6 — RENDER/FILTER unique-first:** `deviasi_engine._format_col_series` SEMUA cabang (Dev to BOM%/Rank/Nominal/Dev. Bulan Lalu/CEK paren-aware/default) → `map_unique` — popup ⧩ + APPLY + render tak lagi memformat seluruh kolom per sel; **2.84×** (0.82→0.29 s @900k). `widgets_base.filter_disp_mask` label `␩` via unique-first + guard. `in_selisih_engine._format_col_values` Tanggal/KEEPZERO/NUM → twin.

**(5) DISIPLIN UKUR (jujur):** mikro-vektor `com_gap_map` `valid` **DIREVERT** — terukur 0.92–1.04× (netral; tidak tercaklaim sukses tanpa bukti ≥15–20%); fungsi kembali byte-sama (paritas trivial, fingerprint tetap identik). Kontrol benchmark (fungsi tak-diubah) terukur 0.97–1.23× (pita noise ±10%) — angka klaim HANYA untuk fungsi yang benar berubah.

**VERIFIKASI:** `test_perf_parity.py` **104 PASS / 0 FAIL** (§1 _pair_frames dict+urutan · §2 detect end-to-end · §3 §4 radar maps · §5 twin kunci · §6 map_unique 12 formatter × adversarial · §7 filter_disp_mask × sel campuran · §8 _format_col_series per cabang · §9 com_gap + cache · §10 regex) · **fingerprint 26 kunci identik before==after** (append1/in_detail/rincian PO/audit 2 varian + KPI/desc + sa/bk + engine maps + com + dup docs — worktree baseline vs branch) · digest engine bench 4 skala identik · GATE 15 suite: test_ui_redesign **1775/0** · test_mock LULUS · test_calc_audit 71/0 · test_ui_qt 58/0 · test_engine_parity 23/0 · test_ui_layout 22/0 · test_uiux_audit_v32311 21/0 (libEGL sandbox = pre-existing env — identik di baseline; lulus dgn `vendor/qt-libs`) · test_zoom_fit 33/0 · test_header_ux_perf 34/0 · test_filter_column_deep 54/0/1 · test_funnel_click_all_tabs 87/0 · test_filter_qt LULUS · test_filter_actions_v32312 27/0 · test_setup_nominal_v32313 25/0 · **ruff 62 == baseline 62 (0 isu baru)**.

**AUDIT LANJUTAN PR #11 (sesi-2):** (1) sinkron versi README root + README aplikasi → `v3.23.15` (§76l test_ui_redesign kembali hijau; sebelumnya masih 3.23.14 → suite gagal 1 cek). (2) `test_perf_parity.py` jadi GERBANG WAJIB: ditambahkan ke `release-windows.yml` (step "Parity zero-logic perf" + py_compile) DAN `run_tests.sh` — 104 cek dijalankan CI, bukan sekadar diklaim. (3) BUKTI BENCHMARK TER-COMMIT di `benchmarks/results/` — pasangan fresh before (git worktree 728008f) / after dgn script IDENTIK satu mesin sekuensial: `engine_bench_{before,after}` (4 skala, digest 4×4 fungsi identik) · `fingerprint_{before,after}` (26 kunci identik) · `pipeline_{before,after}-big` (549k/190-file, fingerprint dingin identik) · `views_qt_{before,after}×2 run/sisi` (first render 10.045→6.947 s = 1.45× · filter 1.476→1.366 s · **SELURUH 10 TAB diukur eksplisit & ready kedua sisi** · peak RAM whole-app) · `peak_probe_{before,after}` (RAM TERISOLASI per-fungsi — attribution bersih tanpa artefak reuse-arena: frames −29% · series −70% · kategori −40% · radar −88%) · `benchmark_summary_v32315.json` (mikro-fungsi vs aplikasi-keseluruhan DIPISAH + metadata CPU/RAM/Python/pandas/NumPy/PySide6/dataset/reps). (4) **`tools/verify_benchmarks_v32315.py` (84 cek) jadi gerbang CI** — kelengkapan pasangan, metadata jujur, digest before==after, 10-tab ready, angka ringkasan == file mentah. (5) RAM diukur JUJUR: steady-state −3%, peak transient whole-app +15% (konsisten 2 run/sisi; render lebih cepat → alokasi tab lebih banyak hidup bersamaan) dilaporkan terbuka di PERFORMANCE_OPTIMIZATION_REPORT §1+§8 — angka laporan dikoreksi ke bukti ter-commit (4.67×/4.38×/3.58×; arah sama dgn klaim awal, magnitudo konservatif & direproduksi dari JSON).

## v3.23.14 — KOLOM NOMINAL TAB ☑ FOLLOW UP + ANGKA TIDAK TERPOTONG SEMUA TABEL (Nominal = Harga 41.09 × deviasi snapshot · hard-floor kolom numerik di algoritma fit — akar keluhan angka tab Pivot terpotong/tak terlihat)

User: *"pada tab follow up bisa gak ditambahkan nominal juga dan pada tab pivot angka nya tidak kelihatan atau terpotong, pastikan semua terlihat dan tidak terpotong ya. deep audit dan cek semua dan perbaiki dan push to github"*. Deep audit jalur render (engine Qt + Tk + store export) dan algoritma lebar kolom `DataTable._auto_columns`/`_fit_widths` → 2 perubahan inti + pembersihan audit.

**(1) KOLOM Nominal TAB ☑ FOLLOW UP (Qt + Tk + export + filter):** `COLUMNS` followup_engine kini memuat `("Nominal", 110, "e")` TEPAT KANAN Deviasi (parity posisi kolom Nominal tab 📦/🧩 Deviasi GR/PCS v3.9.34). Nilai = **Harga 41.09 dinormalkan ke satuan pasangan (`lookup_harga_pair` nominal_common — PERSIS rumus kolom Nominal tab Deviasi) × deviasi snapshot**, format `fmt_rp_cell` ('Rp 1.825' / negatif '(Rp 1.825)'; None/NaN/0 → '-' — parity v3.9.51 "Semua data nominal diberi format Currency Rp"). Dihitung PER-RENDER dari PETA HARGA AKTIF (satu sumber `followup.fu_nominal_value`, delegasi engine `_fu_nominal`) — bukan dibekukan di snapshot — supaya baris followup.json LAMA langsung kebagian nominal begitu harga 41.09 dimuat (deviasi tetap nilai snapshot; harga mengikuti data terkini, konsisten dgn tab Deviasi). Semantik deviasi-0 (v3.9.38): Nominal 0.0 TANPA lookup harga (tampil '-' identik). Sinkron penuh: (a) Qt `_FuEngine` + `_refresh` baca `ctx.harga_map/konversi_map`; (b) Tk `set_harga_maps()` (idempoten — render terjadwal bila peta berubah) dipanggil app `load_data` bersama wiring view nominal lain; (c) minus merah per sel ikut kolom baru (`_FU_NUM_COLS` Qt + tuple neg_cells Tk; `parse_num_id` mengurai 'Rp (1.825)' → −1825); (d) popup ⧩ + status hitung baris (`_filter_values`/`_update_status` Tk) memakai nilai index selaras COLUMNS baru; (e) EXPORT Excel: `EXPORT_COLS` + "Nominal" (SEBELUM Keterangan — kontrak v3.11.4 "berhenti di Keterangan" TIDAK berubah), nilai mentah + number-format `'"Rp "#,##0;[Red]("Rp "#,##0)'` (minus merah kurung pola kolom lain), lebar kolom 13; (f) IMPOR v3.12.2 tak tersentuh (kolom ekstra diabaikan parser nama — posisi Resto/Nama Barang/Sistem/Deviasi tak bergeser, deteksi posisional kolom tanggal `i_sistem − i_barang − 1 == 5` tetap valid); (g) sort numerik-aware otomatis (`set_numeric_columns` Qt menutup kolom baru; parser ID mengurai format Rp).

**(2) ANGKA TAK TERPOTONG — HARD-FLOOR KOLOM NUMERIK DI ALGORITMA FIT (`_auto_columns` + `_fit_widths`):** akar masalah angka tab 🧮 Pivot terpotong/tak terlihat: (a) pengukuran lebar konten hanya menyampel 250 baris PERTAMA — nilai terlebar di tabel besar (baris >250) tak terukur → kolom kekecilan → sel terpotong; (b) mode big-table/force_no_wrap pivot = `ElideRight` → angka panjang tampil '1.2…'; yang terparah (c) pass-3 `_fit_widths` boleh MENGCUKUR kolom sampai ~72% floor (48-60px) sampai digit tengah lenyap bila viewport sempit. Fix: kolom numerik kini diberi **HARD-FLOOR = lebar konten TERLEBAR kolom** — dihitung dari SCAN PENUH ber-stride (≤800 sampel merata seluruh baris; margin PRESISI = 2×padding sel aktual QSS 8px×zoom + slack 6px — pengukuran font header DemiBold utk teks sel sudah over-estimasi ~+5%) — dan lantainya MENGGANTI floor umum (max(header, konten)): angka boleh lebih sempit dari min_w_eff asalkan DIGIT UTUH, supaya Σ tetap muat viewport di zoom tinggi. Kolom numerik dikecualikan dari penyusutan di bawah kontennya (pass-2 slack dihitung dari lantai efektif; pass-3 memotong ke arah lantai konten — hanya judul header yang boleh ter-elide di kombinasi ekstrem, tooltip utuh). Deteksi kolom numerik: dinyatakan view (`set_numeric_columns`) ATAU heuristik ≥60% sel sampel cocok pola angka-terformat `_NUMCELL_RE` ('1.234,5' · '(1.234)' · 'Rp 1.825' · '12,5%' · '×2,5'; string ber-huruf 'PO.2026…'/'3 hari' tidak cocok — teks tetap boleh ter-elide dgn tooltip utuh, angka TIDAK). Bila Σ lantai konten numerik + lantai funnel melebihi viewport (kombinasi ekstrem zoom × resolusi), kelebihan dibiarkan sebagai scrollbar horizontal jujur (semua angka tetap utuh terbaca — lebih jujur daripada memotong digit; `narrow_hide` responsif tetap menyembunyikan kolom sekunder dulu seperti biasa; lantai funnel 60px TETAP — zona ikon ⧩ tidak dikorbankan). Berlaku SEMUA tab (pivot, deviasi, followup, radar, in-selisih, nominal, rincian) karena fit adalah algoritma bersama `DataTable`; lantai fit terakhir dipublikasikan (`_num_hard_last`) sebagai kontrak diagnostik.

**(3) AUDIT LANJUT (pembersihan):** `narrow_hide` tab Follow Up Qt memuat 'Satuan'/'KATEGORI' yang TIDAK ADA di COLUMNS followup (entri no-op wara-wiri migrasi) — dibersihkan jadi `["SO","DEVIASI","Ditambahkan","PIC"]` (perilaku tak berubah, konfig jujur). Sweep `lookup_harga_pair` di followup memakai kunci barang/satuan snapshot PERSIS konsumen peta lain (normalisasi norm_barang_harga_key di dalam helper — drift ejaan tetap cocok).

**KONTRAK DIPERTAHANKAN:** export follow-up tetap BERHENTI di Keterangan (Nominal disisip SEBELUM keterangan — bukan menambah kolom setelahnya) · fingerprint & soft-key impor tak tersentuh (Nominal tak masuk kunci — roundtrip idempoten) · format nominal identik tab Deviasi (fmt_rp_cell) · auto-hide responsif & prioritas kolom tetap · zoom/padding skala tetap · paritas Tk↔Qt `_fu_row_values` (param opsional `nominal=None` — pemanggil lama tanpa nominal tetap valid, kolom tampil '-').

**VERIFIKASI:** engine nominal (unit: posisi kolom tepat kanan Deviasi · 'Rp 40.625.000' negatif kurung · deviasi-0 → 0.0 tanpa lookup · tanpa-harga → '-' · pemanggilan 3-arg lama valid) + export/roundtrip (header 12 kolom · sel Nominal -40.625.000 ber-format `'"Rp "#,##0;[Red]("Rp "#,##0)'` · impor file export idempoten `n_skip_dup=1`) · GATE lengkap: test_ui_redesign **1775/0** (asersi skema FU/export 12 kolom di-update ke kontrak baru) · test_zoom_fit **33/0** (kontrak W2 jujur: overflow terlindungi — SEMUA kolom numerik ≥ lantai konten — scrollbar diperbolehkan, digit terpotong TETAP gagal; pin baru W5b: 0 kolom numerik < lantai konten di 12 kombinasi; W3 zona funnel ≥60px tetap utuh) · test_ui_qt 58/0 · test_engine_parity 23/0 (`_fu_row_values` Tk↔Qt identik 22 nilai) · test_calc_audit 71/0 · test_mock LULUS · test_setup_nominal_v32313 25/0 · test_uiux_audit_v32311 21/0 · test_ui_layout 22/0 · test_header_ux_perf 34/0 · test_filter_column_deep 54/0/1 · test_funnel_click_all_tabs 87/0 · test_filter_actions_v32312 27/0 · py_compile OK.

## v3.23.13 — KOLOM Nominal Deviasi TAMPIL DEFAULT + SETUP.BAT RAMAH OFFLINE (Nominal keluar dari kandidat auto-hide · upgrade pip best-effort · info Store-Python disaring)

User: *"kenapa ada semacam warning gitu saat set up? perbaiki dan push to git hub dan pada tab devaisi gr dan deviasi pcs kolom nominal secara default muncul juga ya"*. Metode (disiplin bukti-dulu): probe programatik `tools/probe_nominal_v32313.py` pada TABEL NYATA MainWindow (dataset 12-resto, parity test_filter_actions_v32312 §A) SEBELUM fix → 4 temuan TERKONFIRMASI → fix → probe pasca-fix 12 PASS → regresi permanen `test_setup_nominal_v32313.py`.

**(1) P1 — KOLOM Nominal DI TAB DEVIASI GR & PCS HILANG DEFAULT:** akar masalah — `Nominal` adalah kandidat PERTAMA `narrow_hide` DeviasiViewQt (`["Nominal", "Sistem", "Satuan"]`) → loop sembunyikan-sekunder fit responsif menyembunyikannya SEBAGAI YANG PERTAMA begitu lebar tabel sempit; di layar laptop umum (1366 / scaling 125% / window tak dimaksimalkan) kolom Nominal LENYAP default padahal user menganggapnya kolom nilai inti (bukti pra-fix probe: GR@1366 `auto_hidden=['Nominal']` · GR@900 idem · PCS@1366 idem · PCS@900 `auto_hidden=['Satuan','Sistem','Nominal']` — semua kolom kandidat habis). Fix: Nominal DIKELUARKAN dari `narrow_hide` (kini `["Sistem", "Satuan"]`) — pola yang SAMA dengan pengeluaran Rank/Dev to BOM% di v3.23.9 ("kolom analisis penting tidak dianggap hilang"): bila ruang tetap sempit, fit menerima penyusutan/elisi + scroll horizontal (perilaku jelas), BUKAN menyembunyikan kolom bernilai. Bukti pasca-fix: GR & PCS @1366 DAN @900 Nominal TAMPIL (`isColumnHidden=False`); auto-hide responsif tetap hidup menyasar Sistem/Satuan; override user via ◱ Kolom tetap berlaku dua arah.

**(2) P2 — SETUP.BAT: WARNING "Retrying … pypi.org" 5× + POTENSI GAGAL TOTAL DI PC OFFLINE:** diagnosis transkrip user — PC user TANPA internet saat setup (DNS `getaddrinfo failed`) dan memakai Python Microsoft Store; SEMUA dependency ternyata sudah terinstall ("Requirement already satisfied" × semua) sehingga setup selesai, TAPI dua sumber noise/ketakutan: (a) `python -m pip install --upgrade pip` memaksa koneksi → 5× `WARNING: Retrying … NameResolutionError` ber-backoff (menyita waktu + terlihat seperti kegagalan); di mesin/pip lain upgrade gagal = exit 1 → gerbang `:fail_pip` MENGHENTIKAN setup padahal aplikasi sebenarnya siap jalan (dependency sudah ada semua); (b) baris `Defaulting to user installation because normal site-packages is not writeable` = INFO WAJAR Store-Python (paket masuk folder user `LocalCache`) tapi mudah dikira error. Fix SETUP.bat: (i) upgrade pip = BEST-EFFORT — gerbang `:fail_pip` DIHAPUS, `--retries 1 --timeout 15` (gagal cepat detik-an, bukan 5× backoff), output dibungkam, kegagalan diganti SATU baris `[INFO] … DILEWATI - aman, lanjut`; (ii) `--disable-pip-version-check` di kedua perintah pip (hilangkan cek versi online ekstra); (iii) baris info Store-Python DISARING dari tampilan via log sementara + `findstr /V` (output pip LENGKAP tetap disimpan ke `%TEMP%\stock_monitoring_setup.log` + path ditampilkan di akhir untuk diagnosa); (iv) gerbang `:fail_dep` DIPERTAHANKAN — kegagalan instalasi dependency SUNGGUHAN (ada paket belum terinstall + offline) tetap diberi pesan error jelas + hint mirror. Banner pembuka kini menjelaskan perilaku ramah-offline. File tetap ASCII murni + CRLF (kontrak parser cmd.exe — pelajaran v3.9.43 MULAI.bat).

**KONTRAK DIPERTAHANKAN (anti-regresi, diuji eksplisit):** 'Dev. Bulan Lalu' tetap default-hidden semua lebar (v3.23.10 — bukan kandidat auto-hide) · auto-hide responsif tetap hidup (menyasar Sistem/Satuan) · kolom prioritas tak pernah disembunyikan otomatis (v3.23.9) · siklus sempit↔lega tetap reversibel (v3.23.8) · ◱ Kolom override user final · SETUP tetap gagal jelas bila dependency SUNGGUHAN tak terinstall · `:fail_python` tak berubah.

**VERIFIKASI:** probe `tools/probe_nominal_v32313.py` pra-fix 8 PASS/4 FAIL (bukti: Nominal tersembunyi otomatis GR@1366 · GR@900 · PCS@1366 · PCS@900) → pasca-fix **12 PASS 0 FAIL** (G* GR 2 · P* PCS 2 · C* kontrak 3×2) · regresi permanen `test_setup_nominal_v32313.py` **25 PASS 0 FAIL** (§A kontrak statis SETUP.bat 8 · §B GR Nominal default + kontrak 7 · §C PCS idem 7 · §D override user ◱ Kolom + reversibilitas + kunci narrow_hide 3) · GATE lengkap: test_ui_qt 58/0 · test_ui_layout 22/0 · test_zoom_fit 32/0 · test_header_ux_perf 34/0 · test_filter_qt 39/0/2 · test_filter_column_deep 54/0/1 · test_funnel_click_all_tabs 87/0 · test_uiux_audit_v32311 21/0 · test_filter_actions_v32312 27/0 · test_engine_parity 23/0 · test_calc_audit 71/0 · test_mock LULUS · test_ui_redesign 1775/0 · py_compile OK · ruff 118 = baseline 118 main (0 baru) · CI workflow +langkah regresi v3.23.13.

## v3.23.12 — OPSI "PILIH HANYA INI" + "KOSONGKAN" DI POPUP FILTER ⧩ (tombol hidup dari sorotan · clear-all · state None-vs-[] jujur · Space keyboard · double-click jalur cepat)

User: *"pada filter header coba cek kenapa tidak ada opsi pilih hanya ini atau clear semua pilihan. kerjakan dan push ke github dan cari bug lainnya juga"*. Metode (disiplin bukti-dulu): probe programatik `tools/probe_hf_menu_v32312.py` pada POPUP NYATA `_HeaderFilterMenu` (Deviasi GR, dataset edge 12-resto) SEBELUM fix → 3 temuan TERKONFIRMASI → fix `src/ui_qt/widgets.py` → probe pasca-fix 7 PASS → regresi permanen `test_filter_actions_v32312.py` 27 cek.

**(1) P0-A — TOMBOL "◉ Hanya Ini" MATI TANPA SEARCH:** akar masalah — `_apply_search` men-disable tombol via `setEnabled(bool(q) and count>0)` → tombol HANYA hidup bila user mengetik query search; user yang KLIK item daftar (highlight) lalu ingin "filter hanya nilai ini" TIDAK BISA (tombol abu-abu tanpa penjelasan; bukti pra-fix: `setCurrentRow(0)` → enabled=False). Fix: status tombol via satu jalur `_update_action_buttons()` — aktif bila (a) search aktif (perilaku lama dipertahankan: centang hanya hasil search) ATAU (b) ada item ter-sorot `currentRow` → klik = centang HANYA nilai itu, semua lain dilepas. Jalur cepat baru: double-click item = hanya-ini + terapkan + tutup (1 interaksi; dulu uncheck manual N-1 / search+Hanya Ini+Selesai 3 langkah).

**(2) P0-B — TIDAK ADA "CLEAR SEMUA CENTANG":** baris aksi dulu hanya `Pilih Semua / Hanya Ini / Selesai` — menyaring 1 nilai dari N = uncheck manual N-1 kali (bukti pra-fix: 10 nilai = 9 klik; popup bisa ratusan nilai). Fix: tombol `☐ Kosongkan` BARU — kebalikan Pilih Semua: lepas centang semua item TERLIHAT (search-aware — parity `_select_all` yang hanya mencentang yang terlihat; item tersembunyi search MEMPERTAHANKAN centangnya). Layout baris aksi disusun ulang 2 baris: baris-1 = Pilih Semua · Kosongkan · Hanya Ini (3 aksi seleksi), baris-2 = Selesai ✓ full-width (target klik lebih besar).

**(3) P1-C — POPUP BOHONG SOAL STATE SELEKSI-KOSONG ("bug lainnya" hasil audit):** akar masalah — `state = self._view._hf_state(name) or []` menyatukan `None` (tanpa filter) dan `[]` (filter aktif 0 nilai → tabel 0 baris, semantik disengaja v3.23.9) → setelah user "kosongkan semua + Selesai", popup dibuka ulang menampilkan SEMUA TERCENTANG padahal tabel 0 baris (bukti pra-fix: 10/10 tercentang; ditutup-tanpa-ubah lalu uncheck 1 → filter berubah diam-diam jadi "semua kecuali X" — bukan apa yang user lihat). Fix: None vs [] DIBEDAKAN di `_build_counts` + `_populate` (guard `state_vals is not None`); popup kini menggambarkan state filter ASLI (0 tercentang). Berlaku jalur PROVIDER (semua view — deviasi/radar/in-selisih/nominal/followup/rincian semuanya `lambda c: self._col_sel.get(c)` yang mempertahankan beda) MAUPUN jalur FALLBACK (df model; diuji eksplisit §G).

**(4) P2 — AKSESIBILITAS KEYBOARD + EMPTY-STATE (temuan audit tambahan):** (a) QListWidget default TIDAK men-toggle centang item checkable via Space → pengguna keyboard terkunci total dari filter — fix `eventFilter` pada list: Space pada item ter-sorot = toggle centang; (b) empty-state (populasi 0 nilai karena filter lain menyaring semuanya) dulu tetap mengaktifkan "Pilih Semua" (klik = no-op senyap, membingungkan) — kini Pilih Semua/Kosongkan/Hanya Ini MATI eksplisit + tooltip menjelaskan tiap tombol.

**KONTRAK DIPERTAHANKAN (anti-regresi, diuji eksplisit §F):** Pilih Semua tanpa search = pelepasan filter (None) · Pilih Semua saat search = SUBSET terlihat (bukan None) · seleksi kosong = filter aktif 0 baris (tidak dilepas diam-diam) · Esc = batal · satu-apply-per-interaksi (Kosongkan → Selesai = TEPAT 1 callback) · item tersembunyi search mempertahankan centang · sumber nilai provider AutoFilter Excel (kolom sendiri dikecualikan).

**VERIFIKASI:** probe `tools/probe_hf_menu_v32312.py` pra-fix 4 PASS/2 FAIL (bukti) → pasca-fix **7 PASS** · regresi permanen `test_filter_actions_v32312.py` **27 PASS 0 FAIL** (§B Hanya Ini sorotan 7 · §C Kosongkan 3 · §D kejujuran None/[]/[x,y] 3 · §E Space + double-click 3 · §F kontrak lama 6 · §G fallback path 4) · GATE lengkap: lihat laporan stage.

## v3.23.11 — DEEP AUDIT UI/UX KESELURUHAN (kolom internal bocor · header tabel kosong terpotong · kolom terakhir menyerap surplus · tooltip Info Config)

User: *"Deep audit lagi ui ux keseluruhan dan push to git hub, kalau ada PR langsung merger"*. Dikerjakan di branch `quality/v3.23.11-deep-uiux-audit`. Metode: screenshot 10 tab @2 resolusi (tool `screenshot_ui_qt.py`) → audit visual VLM 2 batch + verifikasi zoom-crop → tiap temuan DIVERIFIKASI KODE (VLM terbukti salah baca 3 klaim: 'Selisin'/'RICIAN'/'DEVASI' tidak ada di kode — ejaan benar 'Selisih IN'/'BARIS RINCIAN PO'/'DEVIASI') → reproduksi programatik `tools/probe_audit_v32311.py` SEBELUM fix (bukti dulu, baru ubah) → fix → probe 5 PASS → regresi permanen `test_uiux_audit_v32311.py` (21 cek).

**(1) P1 — KOLOM INTERNAL `__iid` BOCOR DI TABEL RADAR (jalur 0-anomali):** akar masalah — `AnomaliRadarViewQt._apply_filters` jalur 0-baris memanggil `self._table.model_().set_dataframe(df + '__iid')` LANGSUNG ke model, MELEWATI `DataTable.set_dataframe` yang menyembunyikan kolom `__*` → saat dataset punya data tapi 0 anomali lolos filter (kondisi paling umum!), kolom sampah `__iid` tampil di ujung tabel (bukti probe + screenshot audit 1920×1080). Fix dua lapis: (a) RADAR — kedua jalur kosong (:247 no-data & :497 filter-0) kini jalur tabel penuh `self._table.set_dataframe(...)` dgn argumen SAMA dgn render normal (narrow_hide/priority_cols — state kosong↔berisi konsisten); (b) DEFENSIF — guard `not df.empty` dihapus dari loop penyembunyi `__*` di `DataTable.set_dataframe` sehingga df KOSONGPUN (0 baris, berkolom) tetap menyembunyikan internal. Jalur 0-item view lain (in_selisih tabel+skor · nominal t1/t2/t3 + _clear_tables · rincian · pivot kedua pane) ikut dikonversi ke jalur tabel penuh — P1 tak mungkin kembali lewat jalur mana pun.

**(2) P2 — HEADER TABEL KOSONG TERPOTONG (default 100px):** akar masalah — `_auto_columns` early-return `if df.empty: return` → tabel ber-0 baris TIDAK PERNAH difit → seksi header default 100px → 'Tanggal Kejadian' Radar (butuh ~108px @zoom 80%) terpotong jadi 'nggal Kejadian' (bukti probe: seksi=100px < butuh=108px). Fix: kondisi escape dipersempit jadi `len(df.columns) == 0` — df 0-baris TAPI berkolom kini difit berdasar LEBAR HEADER (tanpa sampel baris). Berlaku semua tab lewat konversi jalur (1).

**(3) P3 — KOLOM TERAKHIR MENYERAP SELURUH SURPLUS LEBAR (CEK 583px):** akar masalah — `setStretchLastSection(True)` menumpuk SELURUH ruang sisa viewport pada kolom TERAKHIR: Deviasi GR @1920 kolom CEK 583px vs kolom terlebar lain 137px (kolom kosong raksasa di ujung tabel — temuan audit visual VLM 'empty CEK column ~500px'); tabel Skor Resto 5-kolom nilai '8' tersebar 1700px. Fix: DISTRIBUSI SURPLUS PROPORSIONAL di `_auto_columns` — setelah fit final, surplus (avail − Σ) dibagi proporsional atas lebar konten tiap kolom; Σ tetap PERSIS = viewport (stretch tak menambah apa pun · tidak ada scrollbar baru · elide tak mungkin muncul karena lebar hanya BERTAMBAH). Bukti after: CEK 99px vs max lain 156px · Σ=1874 == viewport 1874 · Skor 350px vs 363px (seimbang).

**(4) P4 — INFO CONFIG: NILAI JSON PANAH TAK TERBACA:** nilai `json.dumps(v)[:200]` terpotong dua sisi tanpa cara melihat nilai penuh (audit visual: string mentah mentok clip di kedua ujung). Fix: kolom `__iid` internal (disembunyikan otomatis) sebagai kunci tooltip baris + `install_iid_tooltip` (mekanisme sama dgn tooltip bukti Radar) → hover baris = nilai JSON LENGKAP pretty-print `indent=2` (dipotong 1200 char + penanda); display tetap 200 char supaya tinggi baris tak meledak.

**VERIFIKASI:** probe `tools/probe_audit_v32311.py` before 1 PASS/4 FAIL → after **5 PASS** · regresi permanen `test_uiux_audit_v32311.py` **21 PASS 0 FAIL** (§B invariant 15 DataTable tanpa `__*` · §C header kosong difit 8 jalur 0-item · §D surplus + Σ==viewport + no-scrollbar · §E tooltip + display ≤200 · §F no-elide tetap) · bukti visual after screenshot 10 tab diverifikasi VLM (radar `__iid` hilang + 'Tanggal Kejadian' utuh · CEK proporsional · Skor seimbang) · GATE: test_ui_qt 58/0 · test_ui_layout 22/0 · test_zoom_fit 32/0 · test_header_ux_perf 34/0 · test_filter_qt 39/0/2 · test_funnel_click_all_tabs 87/0 · test_filter_column_deep 54/0/1 · test_engine_parity 23/0 · test_calc_audit 71/0 · test_mock LULUS · test_ui_redesign 1775/0 · py_compile OK · ruff 118 = baseline 118 main (0 baru).

**TEMUAN AUDIT YANG TIDAK DIUBAH (jujur, bukan bug):** campuran istilah EN/ID ('Reset Filter'/'Auto-Fit'/'Export Excel') = kontrak label lintas versi + parity suite Tk 1775 cek (ubah label = rombak kontrak, ditunda); footer 'Siap.' = status benar (klaim VLM 'Slap. terpotong' salah baca); '_comment_9901' di Info Config = kunci DATA config.json user (bukan kode); kolom kosong di Nominal t1 (mock tanpa data COM) = kondisi data, bukan UI; percent '(1.833,33)%' = format ID konsisten lintas tab.

## v3.23.10 — FIX P0 POPUP FUNNEL SEMUA TAB (GC) + PROVIDER NILAI SEMUA VIEW + VISUAL (separator berwarna · baris aktif · header IN amber · default kolom deviasi)

User: *"Cek filter header pada semua tab kenapa tidak bisa diklik … Klik ikon funnel Deviasi GR/PCS membuka popup nyata … Popup tidak langsung menghilang setelah klik … Popup dapat dibuka kembali dan alternatif nilai tetap tersedia … Mengganti pilihan tidak membutuhkan reset seluruh tabel … default kolom deviasi gr dan pcs dicentang semua kecuali kolom dev bulan lalu … blank row separator grup diberi warna … waktu aku klik 1 row itu ada warnanya tapi pastikan aku bisa copy 1 cell jangan copy semua row … Header IN 24 dan IN 26 diberi warna untuk menandadakan ini kolom IN"*. Dikerjakan 4 stage di branch `quality/v3.23.10-funnel-click-all-tabs`.

**(1) FIX P0 "FILTER HEADER TIDAK BISA DIKLIK" — SEMUA TAB (stage `1fd0e05`):** akar masalah — `_HeaderFilterMenu` dibuat PARENTLESS di `DataTable._open_hf_menu` dan hanya dipegang variabel LOKAL → begitu metode return, PySide6 GC menghancurkan widget C++ SEKETIKA (popup muncul <1 frame, tak pernah terlihat user) di SEMUA tab. Eksperimen konfirmasi: dengan referensi ditahan popup terbuka & bertahan; tanpa → lenyap dari topLevelWidgets <150ms. Test §K v3.23.8 dulu mem-SPI `_open_hf_menu` dan sengaja tak membuka popup nyata → bug tak pernah tertangkap regresi. Fix: parent ke tabel (ownership C++) + referensi aktif `_hf_active_menu` + tutup & deleteLater menu lama sebelum buka baru. Probe jalur klik nyata (sendEvent ke viewport header): **108 PASS** — per tab × per kolom funnel popup terbuka & bertahan 200ms (dev_gr 17 · dev_pcs 17 · radar 7 · in_selisih 15 · nominal 6/6/12 · followup 20 · rincian 7).

**(2) PROVIDER NILAI POPUP SEMUA VIEW (stage `67c56b7`):** nilai popup kini = dataset yang lolos filter LAIN (kolom sendiri dikecualikan — AutoFilter Excel) di SELURUH tab (menutup batasan jujur v3.23.9 "provider belum diadopsi view non-deviasi"): radar (replay kategori+⧩ atas `_rows_all`), Rekap Selisih IN (replay rentang tanggal+⧩+Resto+only-selisih atas `_cached_base`), nominal t1/t2/t3 (result mentah di-cache di payload worker; refactor `_apply_noharga_sel` SATU implementasi utk render & provider), followup (snapshot pra-filter), rincian (replay combo cabang/status + pemetaan COL_SRC). **FIX BUG PRA-ADA**: duck `_NominalEngine` kurang `_is_lalu_extra` → filter ⧩ nominal t1 kolom non-Rp crash worker ("compute nominal gagal") sejak duck type dibuat. E2E klik nyata per tab (**163 PASS**): kunci 1 nilai → tabel BERUBAH → buka ulang: alternatif TETAP tersedia → GANTI seleksi TANPA reset → tabel berubah lagi (bukti konten kolom, bukan jumlah baris saja).

**(3) DEFAULT KOLOM DEViasi GR/PCS (stage `8f89849`):** semua kolom bisnis dicentang TAMPIL kecuali **Dev. Bulan Lalu** (disembunyikan default via parameter BARU `set_dataframe(default_hidden=)` — TETAP ditawarkan menu ◱ Kolom sbg centang mati; beda dgn visible_cols = tak ditawarkan sama sekali). Override user menang permanen (centang → tampil & bertahan pasca refresh; ↺ Otomatis → default lagi); dipisah bersih dari auto-hide responsif (`default_hidden_columns()` vs `auto_hidden_columns()`); footer jujur menyebut keduanya.

**(4) VISUAL (stage `8fa43c4`):** **separator grup** kini `SEPARATOR_BG #e2e8f0` (dulu putih polos = identik latar — tampak cuma celah kosong; test S3 diperbarui menegakkan spec baru user). **Baris aktif saat klik** — seluruh baris `ACTIVE_ROW_BG #dcf3ec` (`model.set_active_row()` + wiring `currentChanged`; GATE interaksi `_active_touched` — current index OTOMATIS (0,0) pasca load tak menyalakan tint; reset saat dataset baru); **seleksi SALIN tetap per-SEL**: verifikasi klik nyata Ctrl+C menyalin nilai sel PERSIS '(1.135,6)' — BUKAN baris penuh (menu konteks 'Salin Baris Penuh' tetap ada). **Header kolom IN amber** `IN_HEADER_BG #fde68a` — semua kolom `In_*` (In_H-1/In_H/In_H+1 = In_24/25/26 saat Tanggal H=25) dilukis custom penuh (QSS background section dilukis STYLE — overlay super() tertutup/menutup teks): bg amber + border parity + teks dinamis + panah sort + ikon funnel ⧩ (ekstraksi `_draw_funnel_icon` — funnel kolom IN IDENTIK & tetap hidup, verifikasi klik nyata 239 nilai).

**REGRESI & BUKTI:** `test_funnel_click_all_tabs.py` BARU 87 cek klik nyata permanen (§B popup GC · §C sweep semua tab · §D E2E per tab · §E default kolom 8 cek · §F separator · §G baris aktif + copy per-sel · §H header IN + funnel hidup) + `tools/screenshot_v32310.py` 10 bukti visual dari JALUR KLIK NYATA (popup dibuka via klik funnel — bukan dibangun manual; menu ◱ Kolom via klik tombol nyata, foto diambil dari timer DI DALAM loop modal exec) **terverifikasi VLM** + `tools/probe_funnel_all_tabs.py` (probe reproduksi → 163 PASS). CI: step regression baru + screenshot + artifact. Suite PENUH hijau: funnel_click 87 · filter_column_deep 54 · header_ux 34 (S3/S6 spec baru) · ui_qt 58 · layout 22 · zoom_fit 32 · filter_qt 39/0/2 · calc 71 · parity 23 · mock ALL · ui_redesign 1773/2-fail-identik-baseline-main (Tk font-metrics sandbox, bukan regresi — CI main hijau) · ruff 118 < baseline 131 < gerbang 201.

## v3.23.9 — FIX P0 FILTER POPUP DEViasi GR/PCS + SATU SUMBER KEBENARAN VISIBILITAS KOLOM

User: *"MASTER TASK — DEEP BUG FIX & BUG HUNT — DEViasi GR / DEViasi PCS FILTER & COLUMN VISIBILITY … Memperbaiki filter pada tab Deviasi GR dan Deviasi PCS. Memastikan semua kolom bisnis dapat ditampilkan dan diatur dengan benar, khususnya Rank, Dev to BOM%, Sistem, Satuan, Nominal, dan Dev. Bulan Lalu … regression test yang benar-benar menguji interaksi UI, bukan hanya fungsi engine"*. Dikerjakan 3 stage di branch `quality/v3.23.9-filter-column-deepfix`. Laporan lengkap (reproduksi → fix → bukti): `docs/DEViasi_GR_PCS_FILTER_COLUMN_DEEP_AUDIT.md`.

**(1) FIX P0 FILTER POPUP (stage `a8cb86d`):** akar masalah — popup ⧩ membangun daftar nilai dari `model.dataframe` = hasil filter AKTIF termasuk filter kolom SENDIRI → setelah memfilter 1 resto, 11 nilai lain LENYAP (tak bisa ganti tanpa reset) + popup 0-baris == "semua terpilih" → buka-tutup MELEPAS filter diam-diam. Fix: **provider nilai popup AutoFilter-Excel** — `DeviasiEngineMixin._filtered_pivot_st(st, exclude_col)` BARU (varian MURNI `_filtered_pivot`: state via dict kontrak `_prepare_rows` — engine headless Qt tak punya atribut view Tk; mask satuan+KATEGORI+AKTIF+CEK+⧩-lain PERSIS) → `DeviasiViewQt._hf_values` via `DataTable.setup_header_filters(values_fn=)` (API generik semua view). Nilai TERFORMAT engine = yang dicocokkan `filter_disp_mask` (WYSIWYG); nilai terpilih yang tersaring filter lain tetap tampil (count 0); GR/PCS terisolasi satuan. **KONTRAK POPUP BARU**: apply dibandingkan vs POPULASI (bukan item terlihat) → "Pilih Semua"+search = subset (dulu melepas filter); empty-state eksplisit (populasi 0 ≠ semua terpilih); idempoten (tak berubah = tak refresh); **Esc = BATAL** / Selesai & klik-luar = TERAPKAN (dulu semua jalur menerapkan + klik-luar tak menutup); search menyembunyikan item (centang item tersembunyi dipertahankan — parity Excel).

**(2) SATU SUMBER KEBENARAN VISIBILITAS KOLOM (stage `a8cb86d`):** menu ◱ Kolom toolbar lama (basis `_hidden_cols` yang TAK PERNAH diperbarui auto-hide → status menu basi, klik pertama kolom auto-hidden justru menyembunyikan, "Tampilkan semua" membocorkan `__iid`/`__fp` sampah md5, state saling menimpa dgn menu klik-kanan) DIHAPUS → toolbar membuka menu generik DataTable (status = `isColumnHidden` AKTUAL; klik pertama benar-benar menampilkan). **Rank & Dev to BOM% DIKELUARKAN dari narrow_hide** (kolom analisis tak pernah auto-hidden — dulu loop anti-elide mengorbankannya duluan @1024). Indikator footer "N kolom disembunyikan otomatis (◱ Kolom → Tampilkan semua)" + signal `auto_hide_changed` (kolom tak hilang diam-diam).

**(3) INTERAKSI LANJUTAN + BUKTI VISUAL (stage `7b78cb2` + `4c4cfb2`):** FIX CEK ▾ dobel-refresh (Reset kini apply+TUTUP parity Tk; commit idempoten) + FIX footer note menumpuk (pola potong salah — angka jumlah di antara pemisah & marker). `test_filter_column_deep.py` BARU **54 cek popup NYATA** (B1-B22 filter · C1-C10 kolom · D1-D4 race worker · E1-E2 separator×filter · G1-G7 interaksi: Tanggal H+PCS sync, deep-link fokus, fullscreen, copy clipboard, ganti dataset+filter aktif, CEK ▾, sort teks) + `tools/screenshot_filter_column.py` 12 bukti visual **terverifikasi VLM** (popup reopen 9 nilai + footer note persis 1× + menu Kolom bersih tanpa `__*`) + step CI + artifact. Regresi 9 suite hijau: filter_column_deep 54 · filter 40 · header_ux 34 · ui_qt 58 · layout 22 · zoom_fit 32 · calc 71 · parity 23 · ruff 118 < baseline 120.

**Batasan jujur:** provider values_fn belum diadopsi view non-deviasi (perilaku lama, bukan regresi — API generik tersedia) · bukti visual 07 multi-satuan skip (fixture pipeline single-satuan; bukti fungsional B3) · elisi header diterima di mode "Tampilkan semua" bila kandidat sekunder habis (by-design v3.23.7, tooltip utuh).

## v3.23.8 — FILTER HEADER ALA EXCEL + FIX KLIK FUNNEL + MODE CEK LENGKAP + SEPARATOR GRUP + PERFORMA INTERAKSI

User: *"filter pada header apakah tidak bisa seperti tampilan excel sehingga tidak makan tempat? … tombol filter juga tidak bisa diklik kenapa ya? deep audit ini juga. Sama default mode pada deviasi gr dan deviasi pcs mode nya lengkap aja ya. Tiap grup nama barang di tab deviasi pcs dan deviasi gr bisa gak di beri insert 1 row blank gitu? Deep audit juga secara performa … terutama pada interaksi yang aku lakukan misal pindah tab atau coba sort atau pilih filter … kerjakan bertahap dan push to git hub"*. Dikerjakan 5 stage di branch `quality/v3.23.8-filter-header-perf`. Laporan lengkap: `docs/FILTER_HEADER_PERF_AUDIT_v3.23.8.md`.

**(1) FIX "TOMBOL FILTER TIDAK BISA DIKLIK" (stage `eff1a64`):** akar masalah — menu ⧩ dibuka di `mousePressEvent` → popup `Qt::Popup` meng-grab mouse → event **release** berikutnya jatuh di luar rect popup → Qt **menutup popup seketika** (menu tak pernah terlihat/usable — pola klasik Qt press-popup). Kini dibuka di `mouseReleaseEvent`: press hanya dicatat (sort TIDAK terpicu dari zona funnel; klik = press+release pada zona yang sama; drag keluar zona = no-op). **HEADER SATU SEL ALA EXCEL** (keluhan "formatnya Nama barang|filter … 2 kolom"): dulu zona funnel = strip terpisah berlatar `#f8fafc` + garis pemisah vertikal (makan tempat, tampak 2 sub-kolom) → kini seksi dilukis UTUH, ikon funnel melayang kanan-dalam sel (idle semi-transparan, hover = sorotan tombol rounded ala Excel, aktif = merah), zona ikon ikut zoom (`_hf_zone_px` 20px×k), gerbang hit-test 60→44px (fit tetap jamin 60px). Bukti visual VLM: ikon di dalam sel, tanpa garis pemisah; menu popup lengkap terlihat.

**(2) DEFAULT MODE CEK = LENGKAP + PERSIST (stage `954ee97`):** `load_cek_ringkas`/`SharedCekRingkas` default True(Ringkas)→**False(Lengkap)** + FIX PARITY GAP: Qt `state.py` dulu SELALU `SharedCekRingkas()` (mengabaikan settings.json — preferensi user hilang tiap launch; Tk sudah load persist) → kini `SharedCekRingkas(load_cek_ringkas())` + toggle Qt menyimpan via `save_cek_ringkas` (parity Tk). Suite Tk penuh 1775/1775 tetap hijau.

**(3) SEPARATOR BARIS KOSONG ANTAR GRUP + ZEBRA PER-GRUP (stage `df6607c`):** permintaan "tiap grup nama barang diberi insert 1 row blank" — baris separator **VIRTUAL** di `StockDataFrameModel` (hanya layer tampilan: rowCount/data/flags; **dataframe TETAP BERSIH** → filter ⧩/sort/export/snapshot follow-up/parity test tak tersentuh — struktur export TIDAK berubah). Separator regenerasi tiap sort mengikuti batas grup urutan aktif (parity zebra dinamis Tk); baris separator putih polos + inert (NoItemFlags) + tinggi ringkas 15px×zoom (minimumSectionSize 18→4). **Zebra PER-GRUP** (parity Tk `_apply_group_zebra` — gap Qt: selama ini zebra per-indeks): satu grup satu warna bergantian. Bonus FIX BUG AUDIT: tinggi baris wrap pasca-sort kini re-apply PER-KUNCI konten (dulu nempel di indeks → baris wrap salah-pasang/terpotong).

**(4) OPTIMASI PERFORMA INTERAKSI + FIX BUG LATEN VISIBILITAS (stage `503775a`):** bukti probe before→after — pindah tab warm 2000 baris **140→31ms (-78%)** (showEvent tak lagi selalu refit); cache paint row_colors/record **28→10ms** (dulu dict SEMUA kolom per sel per role = 900 panggilan → 30); cache wrap (teks,lebar) → refit run-2 100→58ms; funnel menu **unique-first** (10k baris 4 nilai: 45,6→14,7ms); fit tabel tersembunyi DITUNDA ke show (geometri final). P5 mengekspos **bug laten v3.23.7**: narrow_hide menyembunyikan kolom di zoom besar dan TIDAK PERNAH mengembalikannya saat zoom kecil (tertutupi fit geometri-stale saat load; Z15 lulus vacuous di main) → basis visibilitas kini SET PENUH per fit = **REVERSIBEL** (sempit→sembunyi, lega→tampil kembali).

**(5) SUITE + CI + LAPORAN (stage ini):** `test_header_ux_perf.py` BARU 34 cek (§K klik 6 · §H header 5 · §M mode 5 · §S separator 10 · §P performa 6 — event via `viewport()` = jalur klik nyata; QHeaderView itu QAbstractScrollArea, sendEvent ke widget-nya ditelan) + `tools/screenshot_header_ux.py` (7 bukti visual) + step CI baru + wiring `run_tests.sh`. Regresi 8 suite hijau: header_ux 34 · zoom_fit 32 (Z15 semantik baru) · ui_qt 58 · layout 22 · filter 40 · calc 71 · parity 23 · mock PASS + suite Tk penuh 1775/1775 · ruff 113 baseline PERSIS.

**Batasan jujur:** popup-release-close sebenarnya hanya terjadi di windowing nyata (Windows) — offscreen tak bisa mereproduksi isVisible popup; gate test memakai kontrak handler (press tak buka / release buka) + bukti visual menu terbuka via grab() · mock pipeline hanya menghasilkan 1 grup deviasi — bukti visual separator memakai fixture 12 grup (stack widget sama) · `record()` kini mengembalikan dict CACHE — caller dilarang memutasi (semua caller read-only; di-docstring-kan).

## v3.23.7 — ZOOM CONTROL, DEFAULT 70% + FIT-TO-SCREEN 10 TAB + UNIFIED LOADING UX

User: *"TASK v3.23.7 — ZOOM CONTROL, DEFAULT 70%, FIT-TO-SCREEN & UNIFIED LOADING UX — aplikasi lebih nyaman di layar laptop; default zoom 70%; tombol −/%/+/Reset terlihat; layout menyesuaikan layar tanpa horizontal scroll; tabel fit viewport; progress loading informatif; seluruh 10 tab"*. Dikerjakan bertahap di branch `quality/v3.23.7-zoom-fit-progress`. Laporan lengkap: `docs/ZOOM_FIT_PROGRESS_AUDIT_v3.23.7.md`.

**(1) ZOOM CORE (stage `c8ff29c`):** default startup **70%** (`DEFAULT_PCT`; diterapkan DI KONSTRUKTOR ZoomManager — tanpa persist, cold startup selalu 70% berapa pun sesi lalu; dulu 80%) + `reset()` kini ke **70%** (dulu 100%) + **kontrol TOOLBAR [−][70%][+][Reset]** (minus disabled @70, plus disabled @200, label persen sinkron via signal `changed(int)`, tooltip lengkap; shortcut Ctrl+wheel/±/0 tetap) + **ZOOM PROPORSIONAL bukan font saja**: theme.py QSS dibangun `build_qss(px)` dengan token padding/min-height ter-skala `k=px/12` (identik byte @100%), `Icon.apply_zoom` (ikon vektor), `QToolBar.iconSize`, tinggi baris default tabel 26×k.

**(2) FIT-TO-WIDTH v2 (stage `c8ff29c`):** `_auto_columns` DataTable — metrik fit IKUT ZOOM (pad 26×k, min_w 84×k — dulu fixed → 16 kolom deviasi Σfloor 1396>1320 @1366 z80), `priority_cols` per tab (kolom inti tak pernah auto-hidden + menyusut `scale^0.6`), floor funnel ⧩ min 60px (ambang hit-test), **loop sembunyikan-sekunder dipicu Σfit FINAL + menolak elision selama masih ada kandidat sekunder**, pass-2 distribusi **dibatasi slack** (FIX BUG KRITIS: rumus lama menumpukkan seluruh kelebihan pada kolom pemilik slack tunggal → Nama Barang 15px), pass-3 elision jalan terakhir (lantai 72% floor, prioritas+funnel dijaga, tooltip utuh), **anti-stale** (refit saat show + ambang resize 24→6px + tanggapi munculnya scrollbar vertikal yang mengubah viewport ±14px tanpa resizeEvent). HASIL PROBE: **0 horizontal scrollbar di 12 kombinasi** (1920/1366/1024 × zoom 70/80/100/120) — dulu deviasi +76px @1366 z80 & +420px @1024, rekap-IN +342px @1024, config +1px @1024.

**(3) MENU KOLOM GENERIK + PROFIL 10 TAB (stage `c8ff29c`):** `open_column_menu` + tombol ◱ Kolom (pivot-matriks/radar/rekap-IN/nominal×3/followup/rincian) + submenu klik-kanan semua tabel; override `_user_cols` dihormati lintas resize/zoom/pindah tab (deviasi menu lama kini seed override); kolom bisnis TIDAK PERNAH dihapus — hanya disembunyikan responsif, tetap di data/filter/export. Profil prioritas+sekunder per tab (deviasi: Nama/Resto/SO_H/In_H/Deviasi/CEK vs Satuan/Rank/Dev to BOM%/Sistem; rekap-IN: +Satuan/KATEGORI/PO Menunggu/Saldo/COM; dst).

**(4) LOADING UX (stage `c8ff29c`):** tab 🚀 Proses — **label TAHAP ⚙** (baris log terakhir saat jalan, dibersihkan di semua jalur akhir; tanpa persen palsu); indikator LOKAL deviasi GR/PCS + pivot (progress indeterminate + teks, non-modal, tanpa spinner abadi); **FunctionWorker signal `progress` + injeksi reporter otomatis**; dev-loader config — status per-file "Memuat file i/N — <nama>", statistik jujur "X/N berhasil · Y gagal", **anti worker-ganda**.

**(5) SUITE + FIX BUG LATEN (stage `9aac34a`):** `test_zoom_fit.py` BARU **32 cek** (§Z zoom 15: startup/label/batas/reset/wheel/siklus-tak-rusak-tabel · §W fit 10: 12 kombinasi geometri+hscroll+funnel+prioritas+0-elision-1366/70-80+override+Auto-Fit · §L loading 8) + FIX 3 bug fit ditemukan suite: jalur early-return tanpa floor (kolom 'IN' rekap 49px → funnel mati), unhide `__iid` dari state basi, skor-table false-positive prio. + FIX LATEN: tombol ↔ Auto-Fit deviasi/nominal/rincian **AttributeError `_fit_cache`** (sisa audit v3.23.5) + klik-kanan radar **menu GANDA** (dua handler terpasang).

**(6) BUKTI VISUAL + CI (stage `8e7aa3c`):** `tools/screenshot_zoom_fit.py` BARU — **99 screenshot** (10 tab × 1366/1024 × z70/80 termuat + 1920 z70 + bukti proporsi 3 tab × 3 resolusi × 4 zoom + kontrol toolbar + state kosong; assert startup 70%) → CI artifact BARU `ui-zoom-fit-v3.23.7`; audit_ui_layout zoom default +70 (audit ulang **0 temuan**); CI step baru test_zoom_fit + screenshot; run_tests.sh + ruff per-file-ignores.

**(7) VERIFIKASI PENUH:** ruff **113** (baseline persis) · test_zoom_fit **32/32** · test_ui_layout **22/22** · test_ui_qt **58/58** · test_filter 40 PASS · parity **23/23** · calc_audit **71/71** · test_mock ALL PASS · **suite Tk PENUH 1775/1775** — formula bisnis & hasil perhitungan TIDAK berubah (perubahan terkurung src/ui_qt/**; src/business & src/pipeline tak tersentuh).

**Batasan jujur:** DPI fisik Windows nyata NOT TESTED (emulasi area kerja 1092×583 + offscreen — warisan v3.23.6) · matriks pivot data produksi banyak resto/tanggal tetap ber-scrollbar bila matematis mustahil (kolom bisa disembunyikan via ◱ Kolom — tanpa mengorbankan keterbacaan) · elision header hanya di kombinasi ekstrem (1024 @≥100% — dijamin 0 di 1366 @70/80).

## v3.23.6 — FULL UI DEEP AUDIT & REDESIGN: layout 10 tab + salin 1 sel ala Excel + responsiveness

User: *"MASTER TASK — FULL APPLICATION UI DEEP AUDIT & REDESIGN — ALL 10 TABS — Loading, Clipping, Layout, Responsiveness, UX"* + *"kenapa aku tidak bisa copy 1 cell aja… waktu aku copy 1 baris ikut semua"*. Dikerjakan 9 stage di branch `quality/full-ui-audit-all-tabs`. Laporan lengkap per-tab: `docs/FULL_UI_AUDIT_ALL_TABS_v3.23.6.md`.

**(1) AUDIT HARNESS + BASELINE (stage 1-2, `0cf64df`):** `tools/audit_ui_layout.py` BARU — geometri seluruh widget interaktif per 10 tab × 3 resolusi × 3 zoom × kosong/termuat + dataset besar + lifecycle loading + LatencyProbe event-loop + screenshot. **Baseline v3.23.5: 96 temuan** (36 tabel kelaparan viewport — Config 0-29px! · 60 overlap) + **GUI beku 1,2-2,6 s** @set_dataset 120k + minimumSize 1020×700 tak muat laptop 1366×768@125%.

**(2) KOMPONEN GLOBAL (stage 3, `f8f6869`):** **SALIN 1 SEL ALA EXCEL** (keluhan user; parity fitur Tk v3.9.35 yang tak pernah di-porting): SelectItems + Ctrl+C semantik Excel (1 sel → nilai saja; region → TSV tanpa header; menu konteks: sel/baris penuh+header/semua) + `selected_data_rows()` untuk aksi per-baris config · QSS input `min-height:22px` DIHAPUS (box-model QSS tak masuk sizeHint → 30 overlap QFormLayout z120) · window minimumSize 760×520 + clamp `QScreen.availableGeometry` (show + pindah layar) · DataTable min-height 180 (viewport tak pernah <120px) · **FlowLayout** BARU (adaptasi Qt Flow Layout Example).

**(3) LAYOUT 10 TAB (stage 4, `5f2dc33`):** baris filter/toolbar 6 view → FlowLayout (wrap saat sempit — dulu combo menimpa field tanggal/"Apply H"/"CEK ▾" @1024px) · ⚙️ Config → QScrollArea + min-height tabel 240/200px (dulu viewport 0-29px) · 🚀 Proses → FieldsStayAtSizeHint + log min 140px + **QProgressBar indeterminate** saat pipeline (jujur, tanpa persen palsu; hidden saat selesai) · **hasil audit: 96 → 0 temuan**.

**(4) RESPONSIVENESS & LOADING LIFECYCLE (stage 5, `60e166b`):** rantai sinkron data_ready = SATU blok beku → **antrean `defer_heavy`** (1 handler per pass event loop; FIFO; re-read ctx → dataset terbaru selalu menang) + **busy-gate** (view berikutnya menunggu worker selesai — GIL tak direbut 3 pihak; guard kelaparan 15s) + config card `rows_4217` (745 ms) → FunctionWorker + guard generasi + sweep closeEvent + **precompute cache combo di thread pipeline** + **cache combo DIBAGI GR↔PCS** (dulu 2× string ops 120k: 139+377 ms) + nominal `_populate_kategori` iterasi `.unique()` vektor. **HASIL: 120k beku 2.576 → 150-187 ms max gap (15×), 0 stall >200ms — target task §4 terpenuhi**; data kecil 248→71-92 ms; steady 15-23 ms; lifecycle 0 indikator nyangkut.

**(5) REGRESSION + BUKTI (stage 6, `f9cf265`):** `test_ui_layout.py` BARU **22 cek** — §A geometri 10 tab multi-reso×zoom×state · §B DPI laptop 1092×583 (1366×768@125%) · §C salin sel (nilai PERSIS/TSV region/baris penuh/aksi per-baris) · §D lifecycle · §E latency · §F pindah tab saat pipeline jalan · §G stale-result 2× set_dataset · §H Stop · §I FlowLayout · §J siklus zoom. FIX ikutan: 🚀 Proses QScrollArea (total minimum kartu > tinggi tab @1092×583) + min-height field 28px (spin tertekan sampai 7px — QSS min-height tak dibaca layout). CI: step test_ui_layout + screenshot audit (190 shot) → **artifact `ui-audit-v3.23.6`** + run_tests.sh + ruff per-file-ignores. Screenshot bukti before/after 14 pasang: `docs/screenshots/ui-audit-v3.23.6/`.

**(6) VERIFIKASI PENUH:** ruff **113** (baseline persis) · py_compile OK · test_ui_layout **22/22** · test_ui_qt **58/58** · test_filter 40 PASS · parity **23/23** · test_mock ALL PASS · calc_audit **71/71** · **suite Tk PENUH 1775/1775 PASS** (bisnis tak berubah — hanya penjadwalan/tata letak/seleksi presentasi) · smoke 3 entry hidup tanpa crash.log.

**Batasan jujur:** DPI fisik Windows nyata (monitor 125/150% aktual) = NOT TESTED di environment pengerjaan (CI Windows offscreen + emulasi area kerja 1092×583; verifikasi di mesin user disarankan) · pass BIG resmi 120k (900k tidak dijalankan di sandbox RAM 3,9 GB) · UAT data produksi tetap BLOCKED (harness siap).

## v3.23.5 — DEEP AUDIT: kebenaran perhitungan semua tab + keamanan data + fix UI produksi

User: *"Deep audit all, kebenaran perhitungan di semua tab, ui dan benarkan ya, push bertahap"*. Dikerjakan bertahap di branch `quality/v3.23.5-deep-audit-calc-ui` — 6 stage commit terpisah (readers → rantai deviasi/radar → pivot/nominal/rekap-in/PO → keamanan data → UI produksi → dokumen final); setiap stage ditandai di bawah. Lingkup audit: **10 tab analisa penuh** (pipeline readers → engine perhitungan per-tab → tampilan/interaksi UI PySide6 produksi) + jalur persistensi (followup.json · settings.json). Aturan yang dipegang: formula bisnis TIDAK diubah — hanya perbaikan **kebenaran** (bug nyata, paritas Tk↔Qt↔engine), **keamanan data**, dan **UI**; temuan yang terbukti bukan bug DITOLAK dengan bukti (bukan diam-diam "diperbaiki").

**(1) PIPELINE READERS — hardening input (P1, stage `v3.23.5-a`):** lapisan pembaca Excel (sebelum data sampai ke tab mana pun): `fn_4205` guard kolom identitas (header geser → NAMA RESTO `NA` senyap membuang semua baris TANPA log / Nama Barang `NA` → pasangan phantom — pola v3.9.33 fn_3224) · `fn_dbs_kategori` resolusi kolom core case-insensitive + degradasi frame-kosong schema 5-kolom (dulu KeyError `append1`/`rincian_po` MEMATIKAN pipeline) · `fn_4217` diskriminator kolom ringkasan via ISI KURUNG ('GRAND RESTO (GRD)'/'GUDANG JUMLAH (JML)' dulu terbuang senyap → saldo resto lenyap) · baris Nama Barang blank dibuang (pasangan phantom + key `'nan'` di peta saldo) · `fn_4109` satuan NaN → `''` · per-file WARNING sheet tak-terbaca (dulu senyap) · `fn_9901` kunci dedup 5 kolom selalu-ada + NaN→`''` (salinan export tanpa kolom PO dulu lolos dedup → IN dobel — target FIX S-4) · `fn_rekap_mentah` baris header file-2+ dibuang di jalur degrade (phantom 'NAMA BARANG' ter-parse sebagai qty) · `append1._value_to_text_series` guard overflow ≥2^63 (TypeError mematikan pipeline) · `helpers.kategori_match_mask` cabang passthrough & exact case/whitespace-insensitive · `fn_audit.detect_data_period` fallback kode dokumen pakai guard bulan-depan yang SAMA dengan jalur timestamp (1 kode typo masa-depan dulu membalik periode → DEVIASI MURNI alih-alih PENDING CUT-OFF). **`test_calc_audit.py` BARU — 35 cek** (suite regression deep-audit, murni pandas headless; di-wire ke CI + `run_tests.sh` + ruff per-file-ignores).

**(2) RANTAI DEVIASI/RADAR — kunci kanonik + label CEK (P1, stage `v3.23.5-b`):** (a) **KUNCI PETA SALDO SISTEM 42.17 KANONIK** — kelas bug v3.16.0 E-1 (nama barang numerik `'100383.0'` via reader .xlsb float) yang dulu diperbaiki di pivot TAPI TIDAK di jalur peta saldo: override Sistem senyap gagal + CEK 'Tanpa Sistem' salah label; SEMUA konsumen (deviasi_engine/nominal_common/deviasi_popup_rows/nominal_resto_engine/saldo_minus_engine) kini menormalisasi KEDUA sisi via `helpers.norm_nama_*_key` — nama string biasa identik, hanya bentuk numerik yang kini cocok; (b) **PARITAS KUNCI ENGINE RADAR** — `_norm_*` anomali_shift didelegasikan ke helper kanonik (dulu kunci engine ≠ kunci helpers → snapshot radar kosong + kategori salah bucket + CEK 'Shift Deviasi' MISS pasangan yang sama di radar); (c) **CEK RINGKAS SPLIT PAREN-AWARE** — `_cek_segments` BARU (pemisah `' · '` HANYA di luar kurung): label 'Beda dari Resto Lain (Surplus · 3/3 resto lain Defisit)' & detail shift dulu TERBELAH di tengah kurung → sel rusak + badge menggelembung + kartu TEMUAN CEK (Tk&Qt) terbelah + snapshot followup terpotong; (d) pivot deviasi: kolom 'Max Deviasi' + `_ABS` mati dihapus (nol konsumen sejak v3.9.18, groupby satuan-blind tiap refresh); (e) `_fmt_dev_lalu` clamp nyaris-nol negatif −0,04 → '0' (mirror U-15); (f) radar_engine guard kolom Tanggal + tanggal fraksional dipotong (dulu KeyError/TypeError mematikan refresh radar) + `_fmt_num` guard inf → '∞'; (g) teks legenda radar Tk + tooltip Qt sinkron engine v4.0.0 (teks Theil-Sen/35% era v3.18 menyesatkan user). §J–§L 16 cek baru (total 51).

**(3) PIVOT/NOMINAL/REKAP-IN/PO — perhitungan per-tab (P1, stage `v3.23.5-c`):** (a) **PIVOT guard matrix-penuh pra-rentang kini KRONOLOGIS** — dulu `min()` NUMERIK: −31 adalah hari TERAKHIR bulan lalu bukan terawal → rentang mulai 26• tak memicu matrix penuh → growth/COM kolom pertama KOSONG padahal konteks 25• ada (kontrak v3.17.0 dilanggar; default −25 & start positif tak berubah); (b) **export rows_data: PARENT item mendahului baris metric-nya** (dulu 10 baris metric tampil SEBELUM nama barangnya di Excel); (c) **COM ANALISA basis com(1) PRESENCE-AWARE** — dulu `piv fill_value=0` membuat sel tanpa baris SA bernilai 0 → pasangan SA-di-tanggal-lain memakai base 0 → com(1) = 0+IN−BK−SO garbage; kini SO penutupan (parity pivot_engine oracle 120/120); (d) NOMINAL: guard frame TANPA kolom SATUAN (schema sah — dulu KeyError mematikan SELURUH tab 💰 sementara tab 📦 jalan) + `_fmt_num` saldo-minus clamp −0,04→'0,0' + `kategori_manual.whitelist()` error-baca → DEFAULT (dulu `[]` = filter tampil-nothing senyap) + `_nondev_dropped` reset di jalur awal-kosong; (e) POPUP LALU (Tk): fallback satuan-drift dibatasi ke pasangan-sekarang SATU-satuan (dulu pasangan multi-satuan GR+PCS menarik rekaman lalu SATU-satuan via fallback PADA KEDUA baris → TOTAL popup 2× ≠ kolom tabel); (f) REKAP SELISIH IN: lookup catatan audit dinormalisasi (dulu pemanggil frame format-lama kehilangan SEMUA catatan B1–B5 senyap) + narasi B3 minus gaya '−3' (mirror FIX P2 COM v3.10.1); (g) PO KETERANGAN: literal 'None' tak lagi bocor jadi Nomor/Status PO di sub-tab Saldo Sistem Minus; (h) EXPORT CF p7 **DIKLARIFIKASI BUKAN BUG** (propagasi relatif CF bekerja untuk kolom C+, anchor kolom pertama memang tanpa pembanding; verbatim file user dipertahankan). §M–§N 14 cek baru (total 65).

**(4) KEAMANAN DATA — followup race + settings fail-safe (P1, stage `v3.23.5-d`):** (a) **FOLLOWUP.JSON ANTI-KORUPSI** — `_atomic_save` dulu SATU nama tmp tetap untuk semua thread: import-xlsx (worker) & toggle ✓ (main thread) bersamaan membuat `os.replace` memindahkan tmp saat handle lain masih menulis → followup.json LIVE korup (repro audit: **227/300 ronde korup** → restart = seluruh daftar follow-up user HILANG, hanya pulih dari .bad). Fix: berkunci SERI (`threading.Lock`) + nama tmp UNIK per panggilan (`tempfile.mkstemp`) + `fsync` sebelum `os.replace` + load 'rows' salah-bentuk diperlakukan sebagai korup (backup .bad + pemulihan terlihat; dulu dibuang senyap lalu tertimpa) + token NaN/inf tak lagi ditulis (bukan JSON RFC-8259); (b) **SETTINGS.JSON FAIL-SAFE** — baca GAGAL (file ADA tapi terkunci AV/korup) → save DIBATALKAN (dulu lanjut `old={}` → file tertimpa SATU key, SEMUA key saudara — acr/com/saldo/cek_ringkas/drastis/manual/h_preset — hilang senyap; ambang diam-diam kembali default) — 7 fungsi `save_*` seragam via `_settings_read_old`/`_settings_write` + kunci module + tmp unik + fsync + `load_cek_ringkas` koersi ketat bool. §O 6 cek baru (total 71) termasuk race E2E 2-thread × 60 toggle → file utuh.

**(5) UI PRODUKSI PySide6 (P0×2 + P1×4 + P2, stage `v3.23.5-e`):** **P0:** (1) FUNNEL ⧩ CEK menawarkan LABEL UTAMA engine — df CEK menyimpan teks DISPLAY ('Turun Drastis +1') sementara engine mencocokkan label utama: memfilter nilai display = 0 baris untuk semua baris multi-segmen (persist filter_state pun rusak); model baru `set_filter_value_overrides` + kolom bantu `__cek_label`; (2) KATEGORI 'Semua' dari broadcast Radar dinormalisasi None (mirror Tk) — dulu exact-match 'Semua' mengosongkan tabel 📦/🧩 + combo tak sinkron; broadcast kini benar-benar 2 arah + reset filter ikut broadcast. **P1:** (3) tooltip radar & CEK DIPERBAIKI — eventFilter memanggil `obj.indexAt` di VIEWPORT (QWidget polos — AttributeError per hover, tooltip tak pernah muncul sejak v3.22) → `table.indexAt` + `QToolTip.showText`; (4) ANTREAN PENDING di-flush saat worker basi — `done()`/`on_fail()` 4 view (pivot/deviasi/in-selisih/nominal) kini menjalankan request terbaru (dulu antrean dibuang → tabel menampilkan dataset LAMA); (5) radar Qt+Tk: refresh saat busy di-ANTRE + guard generasi (dulu dibuang senyap — ubah H/saldo-mode/kategori di tengah deteksi = tabel basi); (6) HAPUS kategori manual men-broadcast `on_kategori_manual_changed` ke 5 view (dulu hanya kartu config — kategori terhapus masih tampil di 📦/🧩/🧮/💰/📤 sampai run berikutnya; parity Tk keluhan user 'hapus tidak bekerja'). **P2:** sort header TUNGGAL (dulu `model.sort` 2× per klik) + klik pertama kolom baru = DESCENDING (parity Tk) + sort CEK ber-kunci teks mentah `__cek_raw` + `sort_once()` tombol analisa ▲▼ + popup deviasi footer median d(H)/gap + hari valid (parity Tk v3.13.0) + funnel nilai kolom numerik format Indonesia ('12,50' — dulu str mentah '12.5') + radar `_kategori_match` didelegasikan `kategori_match_mask` kanonik + ghost kategori di-reset saat data baru + radar context-menu deep-link 'Buka di Deviasi GR' + invalidasi cache saldo-minus nominal + popup nominal lalu fallback satuan-drift (parity engine/Tk) + mode Rekap-IN reset rentang + rincian-PO debounce busy/pending (dulu QThread paralel per perubahan filter) + 'Muat Sekarang' status jujur saat semua file gagal + SortControl mati & `_fit_cache` mati dihapus. **AUDIT 1-f#3 DITOLAK** dengan bukti: format B3 '(3)' = kontrak terkunci §B2 test_ui_redesign (docstring diperbaiki agar tidak menyesatkan). `test_ui_qt.py` §R 11 cek baru (total 58).

**(6) DOKUMEN FINAL (stage `v3.23.5-f`):** `APP_VERSION` → 3.23.5 + CHANGELOG entri ini + README root & aplikasi headline sinkron (kontrak §76l) + verifikasi penuh ulang di HEAD.

**VERIFIKASI (semua dijalankan ulang di HEAD stage 1–5 `ddbd236` dan sesudah perubahan dokumen stage 6):** ruff `check .` = **113** (baseline persis, gerbang CI ≤201) · py_compile seluruh src+tools+suite OK · `test_calc_audit.py` **71/71** · `test_mock.py` ALL PASS · `test_ui_qt.py` **58/58** · `test_engine_parity.py` **23/23** · `test_filter_qt.py` **40 PASS** (1 SKIP by-design) · `test_ui_redesign.py` suite Tk PENUH **1775/1775 PASS** (Xvfb 1920×1080 = ukuran CI). Catatan lingkungan: host pengerjaan sandbox TANPA libEGL sistem → parity §3 (subprocess import 11 modul ui_qt) diverifikasi dengan preload glvnd `vendor/qt-libs` — setara CI yang meng-install `libegl1 libgl1` via apt; bukan regresi kode.

## v3.23.4 — PERFORMANCE & UAT: optimasi filter dataset besar + hemat memori + sinkron dokumentasi + real-data UAT

User: *"MASTER TASK — POST v3.23.3: PERFORMANCE OPTIMIZATION, DOCUMENTATION CLEANUP & REAL DATA UAT"*. Dikerjakan bertahap di branch `quality/v3.23.4-performance-uat` — kelompok perubahan di-commit terpisah (docs → filter → memori → UAT → final report); setiap kelompok ditandai di bawah.

**(1) DOKUMENTASI — sinkron versi kanonik & jumlah tab (P2, 3 temuan audit):**
- Pembuka CHANGELOG: baris "Versi kanonik" kini NETRAL — tidak lagi menyebut "v3.22.0" yang terbaca seolah versi aktif (riwayat pemindahan versi kanonik tetap hidup di entri v3.22.0; tidak ada catatan historis yang dihapus).
- README aplikasi: "9 tab analisa" → **"10 tab analisa"**; tabel **Tab Data** kini memuat baris 🚨 **Radar Anomali** yang sebelumnya tidak tercantum — urutan 10 tab identik `_TABS` di `src/ui_qt/app.py`: Config · Proses · Pivot Table · Deviasi GR · Deviasi PCS · Radar Anomali · Rekap Selisih IN · Nominal Deviasi · Follow Up · Rincian PO.
- README root + aplikasi: headline "Versi terkini" → v3.23.4 (kontrak sinkron §76l suite Tk: headline README root+app WAJIB ikut APP_VERSION).
- Verifikasi hyperlink: seluruh link relatif di README root/app ter valid (CHANGELOG.md); referensi `docs/FEATURE_PARITY.md` di FINAL_REPORT (dokumen tidak pernah ada) akan diganti matriks inline saat laporan final pekerjaan ini ditulis ulang.

**(2) FILTER — optimasi dataset besar (P1):** profiling `tools/profile_filter_qt.py` (cProfile, skala 300k/900k) MEMBUKTIKAN penyebab dominan BUKAN engine (compute di worker thread hanya ~10%): **86% waktu refresh filter = `_repopulate_kategori_combo` dipanggil 2× berturut-turut** (merge artifact — idempotent, hasil identik) yang tiap panggilan melakukan `astype(str).str.strip().str.upper()` pada SELURUH kolom SATUAN+KATEGORI data (900k: 5,4jt operasi string). Fix: (a) duplikasi panggilan dihapus; (b) nilai combo di-CACHE per (identitas objek data, satuan_mode) — refresh filter berulang cache HIT; invalidasi eksplisit di `on_kategori_manual_changed` (apply_live memutasi KATEGORI in-place — tanpa invalidasi nilai baru tertutup cache) + otomatis saat load_data (objek baru). Hasil benchmark `benchmarks/benchmark_views_qt.py` (dataset sintetis identik baseline):

| Skala | Filter render v3.23.3 | v3.23.4 | |
|---|---:|---:|---|
| 100k | 0,47 s | **0,155 s** | 3,0× |
| 300k | 1,38 s | **0,409 s** | 3,4× |
| 600k | 2,72 s | **0,800 s** | 3,4× |
| 900k | 3,22 s | **0,392 s** | **8,2×** — target ≤2,5 s TERLAMPAUI |

GUI-thread render saat filter: 0,04–0,28 s (dulu hingga ~2,9 s di 900k). Hasil wajib identik: `test_filter_qt.py` BARU **39 cek** — parity jalur-user vs referensi engine untuk 17 pola filter (unicode · leading zero · spasi exact · case · negatif format-ID "(1.234)" · nol · CEK · multi-select · multi-kolom · seleksi kosong · nilai tak ada · reset · kategori · aktif · NaN) + race async 6 filter beruntun (hasil = filter TERAKHIR, generation-ID membuang stale) + reset saat worker berjalan + ganti tab saat worker berjalan + cache combo konsistensi & invalidasi mutasi in-place + radar tanggal. DOKUMENTASI PERILAKU BASELINE (bukan bug baru): nilai numeric-like '007' di kolom ber-format-angka tampil '7' (`_fmt_num` parse float — identik Tk↔Qt via engine bersama; kode resto produksi non-numeric tak terdampak).

**(3) MEMORI — pengurangan peak RSS (P1):** profiling 3 lapis (`tools/profile_memory_qt.py` fase-by-fase · `tools/profile_mem_engines.py` per-engine peak sampler · `tools/profile_mem_steps.py` granular per-operasi pandas) MEMBUKTIKAN kontributor (900k): first render = +592MB RSS, dengan dua engine dominan — `_compute_pivot` peak +220,5MB (pair-key concat string FULL-data 2×: 2-kolom ×900k = +85,6MB + 3-kolom ×900k dgn fillna ≈ +90MB — padahal SEMUA konsumen hanya membaca subset kecil) dan `hitung_saldo_minus_pairs` peak +182,3MB (rantai `loc→.copy()→assign→dropna` = 4 salinan frame saldo + `data.dropna(subset=["SOURCE KIRIMAN"])` FULL-frame 900k×13 kolom = +98,2MB retained hanya untuk groupby 3 kolom). Verifikasi bebas duplikasi: `ctx.append1_df`/`eng.data` GR/PCS = SATU objek (id identik) — pivot/model/_texts kecil. FIX (hasil identik — hanya cara komputasi): (a) pair-key concat HANYA pada baris terpilih (window/saldo-t1/saldo-H/SO-H) via helper `_pair_sub` + astype sekali per kolom; (b) `_sk` lookup saldo-minus subset 3 kolom DULU baru dropna; (c) `so_src` pakai `.loc[mask, cols]` (vs `df[mask][cols]` yang menyalin frame 16-kolom dulu); (d) rantai saldo-minus: `.copy()` dobel dihapus + assign gabungan + filter `_t notna` SATU tahap; (e) `df_filtered` dua-assign digabung satu. Hasil benchmark identik baseline (peak RSS psutil-sampler):

| Skala | Peak v3.23.3 | v3.23.4 | Hemat |
|---|---:|---:|---|
| 100k | 335 MB | 296,1 MB | −38,9 MB |
| 300k | 562 MB | 521,1 MB | −40,9 MB |
| 600k | 944 MB | 873,4 MB | −70,6 MB |
| 900k | 1.380 MB | **1.134,2 MB** | **−245,8 MB (−17,8%)** |

First render ikut turun (900k: 22,45→20,78s; 600k: 15,78→14,08s). Per-engine pasca-optimasi: `_compute_pivot` +220,5→+94,6MB · `hitung_saldo_minus_pairs` +182,3→+103,2MB. Pergantian dataset: objek lama TERIRILIS (verifikasi id) — RSS residual = fragmentasi arena pymalloc (bukan leak). Target stretch 900k ≤1.100MB: **1.134,2MB — belum penuh (selisih 34MB)**; sisa penyebab terukur: fragmentasi allocator CPython selama compute + intermediate pandas (drop_duplicates/hash lookups 900k) — dijelaskan jujur, TIDAK dikorbankan integritas data demi angka. Dataset kecil tanpa degradasi (100k malah −11,6%). Benchmark dijalankan pada host Linux RAM 3,9GB — dataset 900k (terberat) berjalan penuh tanpa crash/swap-kill (bukti empiris kapasitas RAM terbatas; pengujian Windows 4GB aktual berada di luar environment pengerjaan — lihat laporan final).

**(4) REAL-DATA UAT (P1):** status produksi = **BLOCKED** (jujur — file Excel produksi TIDAK tersedia di environment pengerjaan; pencarian menyeluruh hanya menemukan artefak generator test; sesuai ketentuan task TIDAK ada data palsu yang diklaim sebagai pengujian produksi). Yang tetap terverifikasi: (a) `tools/uat_realdata.py` harness BARU — mode mock (14-sumber sintetis pipeline Excel penuh) · mode **real** (`--config config.json` produksi, sumber read-only, work-dir terisolasi) · mode `--compare` (diff signature JSON); (b) UAT mekanisme mock **9 PASS 0 FAIL** (pipeline 923 baris dari Excel · 10 tab render · filter+reset · export 5-sheet roundtrip openpyxl · followup ✓ persist lintas restart); (c) **COMPARISON baseline `f9ee5fa` (worktree) vs v3.23.4 dataset identik: 32 identik · 0 BEDA** — pipeline hash nilai-per-nilai + nama/urutan kolom + hash DataFrame 10 tab + export sheet/hash + persistensi. Laporan: `docs/UAT_REAL_DATA_REPORT.md` (termasuk instruksi user menjalankan UAT produksi aktual).

**(5) FIX BUG BASELINE — radar kategori link 2-arah (ditemukan UAT mekanisme; aturan §8: TERPISAH dari optimasi + regression test):** `AnomaliRadarView._on_shared_changed` memanggil `shared_kategori.value()` padahal `value` adalah `@property` → TypeError setiap kategori berubah dari tab deviasi; exception ditelan suppress listener → filter kategori radar TIDAK ikut berubah (fitur link 2-arah v3.18.6 mati satu arah) sejak era v3.21 tanpa terdeteksi (bukan regresi v3.23.4 — terverifikasi ada di baseline `f9ee5fa`). Fix: `.value` (property). Regression test: `test_filter_qt.py` §H02 (jalur user combo → shared.set → radar sinkron; 40 cek total).

**VERIFIKASI LENGKAP v3.23.4:** ruff 113 (= baseline) · py_compile semua · **suite Tk penuh 1775/1775 PASS** (foreground RC=0) · test_ui_qt 47/47 · parity engine 23/23 · test_filter_qt 40/40 · test_mock ALL PASS · UAT mock 9/9 · comparison 32/32 identik.

## v3.23.3 — DEAD CODE CLEANUP: 36 simbol nol-konsumen dihapus + tools/dead_code_scan.py + ruff 140→113

User: *"Cari dead code dan hapus dan rapikan repo"*.

**METODE** — `tools/dead_code_scan.py` BARU (hygiene permanen): kumpulkan SEMUA definisi simbol (fungsi/class/method/konstanta) via AST dari src/ + tools/ + skrip root, lalu hitung kemunculan nama di SELURUH teks repo (127 file — source + test + workflow + spec + bat + md; referensi via string/getattr ikut terhitung). Kandidat mati = kemunculan ≤ jumlah definisi (hanya baris def, tanpa konsumen) → **review manual satu per satu** sebelum dihapus (BUKAN penghapusan otomatis). Pembanding: vulture 2.16 (confidence 60/80/100). Hasil scan pra-pembersihan: 36 kandidat; pasca-pembersihan: 2 tersisa = keduanya false-positive terdokumentasi.

**(1) DIHAPUS — nol konsumen terverifikasi (36 simbol, 19 file):**
- `src/pipeline/helpers.py`: `table_skip` · `table_select_columns` · `table_rename_columns` (mirror M tak pernah dipanggil — `safe_to_numeric` & `preflight_folders` yang dipakai tetap hidup)
- `src/pipeline/fn_audit.py`: konstanta `ST_OK` (adiknya `ST_OK_MATCH` dipakai — ST_OK sendiri tak pernah)
- `src/business/com_analisa.py` + shim: `com_tinggi_segment` (keluarga COM lain — `com_gap_map`/`com_rendah_map`/`com_tinggi_map` — dikonsumsi test/engine)
- `src/business/followup.py` + shim: `HANDOVER_COLS` (kolom serah-terima FU era v3.11.4 — UI tabel pun tak lagi memakainya)
- `src/ui/app.py`: `_ST_SIAP` · `_ST_DONE` (konstanta warna status tak terpakai) + **5 leftover ekstraksi kategori v3.22.1**: alias `_KAT_BLANK_TOKENS`/`_KAT_4217_EXCLUDE`/`_KAT_VERSI_UJUNG` + wrapper `_kategori_seen_path`/`_kat_4217_exclude_match` (implementasi hidup di `src/business/kategori_manual.py`; alias class Tk tak dikonsumsi siapa pun)
- `src/ui/deviasi_view.py`: `CEK_THRESHOLD` (marker historis pra-U6 — nilai 1.3 kini `manual_ratio`; penjelasan tersimpan di riwayat changelog)
- `src/ui/widgets.py`: method `is_hidden` + parameter `add_action(danger=)` (tak pernah dipakai body/pemanggil)
- `src/ui_qt/__init__.py`: `APP_PACKAGE`; `src/ui_qt/icons.py`: `Icon.set_name`/`set_color` + peta `EMOJI_TO_ICON`; `src/ui_qt/models.py`: `add_highlight`/`clear_highlights`/`set_alignment`/`keep_as_source` (setter API tak pernah dipanggil — `_src_df` tetap hidup via jalur sort); `src/ui_qt/theme.py`: `ZEBRA_ODD`/`MARK_BG`; `src/ui_qt/views/common.py`: `cells_to_hl`; `src/ui_qt/views/deviasi_view.py`: `current_selection` + `NUMERIC_LIKE` + ternary mati `HIGHLIGHT_BG if False else '#f8fafc'` → `'#f8fafc'`; `src/ui_qt/widgets.py`: `add_stretch`/`hint_label`/`muted_label`/`set_column_visible`/`selected_record`/`set_context` (label `_ctx` KpiCard dipertahankan — bagian struktur kartu); `src/ui_qt/workers.py`: `run_in_background`/`scan_refresh_sources_job`
- `test_mock.py`: helper `_v20_pair_source`; `src/ui_qt/state.py`: import `followup_path`; import `json` tak terpakai; `tools/dead_code_scan.py` import `subprocess`

**(2) DIPERTAHANKAN secara sengaja (false-positive — bukti per item):** `Icon.paintEvent` (override framework Qt — dipanggil Qt, bukan kode app) · `_QAPP` test_ui_qt (assignment efek-samping menciptakan QApplication saat import) · seluruh shim re-export `src/ui/*` yang dikonsumsi suite Tk (`_doc_month`/`_doc_period`/`com_rendah_map` dst — bukti: `test_ui_redesign` mengimpor via jalur lama) · `btn_refresh_tb`/`_tab_tooltips` app.py (konvensi referensi widget; `_tab_tooltips` juga jangkar anti-GC) · import ketersediaan `PyInstaller`/`python_calamine`/`pyxlsb` (idiom try-import) · `DeviasiBulananFolder`/`Jumlah` (config attr dikonsumsi parser+test).

**(3) RAPIKAN ruff 140→113 (-27, gate CI ≤201):** 15 `RUF100` noqa genuinely-unused + import-sort `I001` + 2 `F401` nyata — SISANYA dikembalikan/pulihkan (lihat §4). Statistik kini: BLE001 38 · ISC004 13 · PLC0414 13 · RUF012 6 · EXE002 6 · S110 5 (semua kembali angka baseline — tidak ada suppress baru).

**(4) PELAJARAN OPERASIONAL — jebakan `--select` terbatas:** menjalankan `ruff --select RUF100,I001 --fix` dengan seleksi TERBATAS membuat noqa aturan lain (F401/BLE001/S110) "terlihat" tak diperlukan → fix memangkas noqa yang justru menyangkut (F401 3→19 seketika). Dipulihkan penuh manual (noqa re-export `state.py` 13 nama, `shared.py`, `radar_engine.py` 4, helpers/screenshot/benchmark availability-check) → verifikasi via `--statistics` full-config: BLE001/S110/F401 kembali baseline. **Aturan: auto-fix ruff hanya dengan konfigurasi penuh aktif.**

Verifikasi: py_compile SEMUA file (src/tools/benchmarks/test/build/screenshot) OK · ruff 113 ≤ 201 · test_ui_qt **47 PASS** · parity engine **23 PASS** · test_mock ALL PASS · suite Tk penuh (lihat pesan commit).

## v3.23.2 — DEEP AUDIT: integritas gerbang smoke (exit-code propagation + uji delta crash.log)

User: *"Deep audit dan fix dan push to github repo stock monitoring"*.

**(1) FIX P0 `run_app.py` — exit-code propagation**: dulu `main()` polos di blok `__main__` — return value smoke mode (0 bila 23/23, 1 bila ada FAIL) **dibuang** → proses SELALU exit 0. Akibat: gerbang LAPIS 3 `build_exe._smoke_binary` (`ok = rc == 0`) bisa false-negative — EXE hasil packaging yang gagal smoke TETAP "lulus". Kini `raise SystemExit(main())` (paritas dengan `src/ui_qt/__main__.py` yang sudah benar). Diuji: smoke 22/23 → EXIT=1; smoke 23/23 → EXIT=0.

**(2) FIX smoke `no_crash_log_after_close` — uji DELTA `(size, mtime_ns)`** via helper `_crash_sig()`: crash.log BASI dari run sebelumnya tetap di-flag di `no_crash_log_startup` (peringatan lingkungan yang sah), tapi TIDAK lagi memicu false-positive "crash.log BARU tertulis saat close!" — hanya file yang benar-benar baru/bertumbuh selama run yang gagal. Diuji dua-sisi: dengan crash.log basi (startup FAIL · after_close PASS) dan tanpa (23/23 PASS).

Audit lingkup lain (semua BERSIH): token/secrets di source (0) · residu TRACE-TEMP (0) · hardcoded path (hanya komentar docstring) · tkinter di business (hanya lazy-guard ImportError followup + docstring — kontrak v3.23.1) · py_compile semua · ruff 140 ≤ baseline 201 · parity engine 23/23 · test_ui_qt 47/47 · guard entry produksi + anti-import ui_qt→Tk (0 violation).

## v3.23.0 — DECOUPLING ENGINE P1: lapisan src/business (22 modul murni) + SMOKE TEST MODE EXE + gerbang parity engine

User: *"MASTER TASK — FINAL QUALITY GATE & PRODUCTION READINESS STOCK MONITORING PySide6 … PRIORITAS P1 — DECOUPLING BUSINESS ENGINE DARI TKINTER … PRIORITAS P0 — VALIDASI BUILD DAN EXE WINDOWS … Buat packaged application smoke test"*.

**(1) LAPISAN `src/business/` BARU — 22 modul engine KOMPUTASI MURNI (pandas/stdlib, TANPA import tkinter — diverifikasi runtime `sys.modules`)**: 6 modul murni era v3.22.x dipindah utuh (export_sheets · deviasi_file · nominal_common · anomali_shift · followup · kategori_manual) + doc_codes · po_keterangan · com_analisa + widgets_base/cek_filter_base/deviasi_popup_rows/details_helpers (helper murni dari modul berwidget) + **9 Mixin engine hasil EKSTRAKSI VERBATIM AST** (tools/extract_engine.py — potongan source dipindah APA ADANYA, formula TIDAK ditulis ulang): pivot_engine · deviasi_engine · in_selisih_engine · nominal_resto_engine · saldo_minus_engine · followup_engine · rincian_po_engine · radar_engine + shared_state (12 singleton + load/save settings). **SATU DEFINISI**: class Tk lama MEWARIS Mixin yang sama (`DeviasiView._compute_pivot is DeviasiEngineMixin._compute_pivot` — bukan salinan); UI PySide6 mengimpor Mixin langsung. Hook widget-op (Treeview Tk: _sort_by/_reapply_cell_tags/_apply_group_zebra) TETAP di class Tk — Qt punya implementasi sendiri. Transform terdokumentasi satu-satunya: self-class-ref (`FollowUpView._fu_x` → `self._fu_x` / staticmethod → `Mixin._fu_x`).

**(2) UI PySide6 BERHENTI IMPOR CLASS WIDGET TK** (audit temuan: pivot/deviasi/radar/in_selisih/nominal/followup/rincian_po masih `from src.ui.X import XView as TkX`): seluruh 11 modul ui_qt kini mengambil engine dari `src.business.*` — **terbukti: import lengkap ui_qt TIDAK memuat tkinter sama sekali** (prasyarat EXE produksi bersih dari Tk; tkinter keluar dari grafik dependensi jalur produksi). Suite Tk (1775 cek) & test_mock tetap hijau lewat jalur Tk yang kini mewarisi engine yang sama.

**(3) SMOKE TEST MODE (env `SM_SMOKE_TEST=1`) + `build_exe.py` TIGA LAPIS** — jawaban P0 "build sukses ≠ aplikasi jalan": (a) PyInstaller build (log build/build_log.txt); (b) VERIFY paket: binary ada · PySide6 terkumpul · plugin platform Qt (qwindows.dll/qoffscreen) · config.json tersalin · ukuran (build/build_report.json); (c) **SMOKE BINARY: menjalankan HASIL PACKAGING (bukan python source)** dengan SM_SMOKE_TEST=1 → entry produksi startup-validate-shutdown otomatis 23 cek (QApplication+platform · MainWindow · 10 tab init+on_shown · import deps pipeline pandas/openpyxl/calamine/pyxlsb DI KONTEKS FROZEN · config/settings/followup read+roundtrip non-destruktif · runtime dir writable · clean close · tanpa crash.log) — log build/smoke_test_binary.log + exit code = gate. Verifikasi lokal source: 23/23 PASS.

**(4) `test_engine_parity.py` BARU (23 cek — master task §5)**: identitas satu-definisi 9 Mixin · kemurnian business+ui_qt (subprocess bersih) · **parity perilaku Tk↔Qt dataset mock identik**: nominal `_result_df` IDENTIK nilai-per-nilai · rekap IN `_cached_base` IDENTIK (93×21 · 0 sel beda) · deviasi GR baris+nilai identik · pivot items 30=30 · followup 21 nilai identik · laporan PASS/FAIL + jumlah sel beda + contoh record.

**(5) FIX PRODUKSI hasil uji parity**: `closeEvent` MainWindow kini defensif terhadap worker yang sudah finished+deleteLater (shiboken C++ object deleted → `isRunning()` RuntimeError → diperlakukan selesai) — sebelumnya crash saat close dengan worker async selesai.

Hasil: ruff 196 ≤ baseline 201 · py_compile semua · test_ui_qt 47 PASS · test_mock ALL PASS · parity 23 PASS. Benchmark 100k–900k re-run + suite Tk penuh: lihat commit/laporan tahap berikut.

## v3.22.1 — PRIORITAS P1: IDENTIFIKASI KATEGORI MANUAL parity PENUH di UI Qt (modul murni BERSAMA Tk) + BENCHMARK Qt 100k–900k + decoupling launcher

User: *"FOLLOW-UP MASTER TASK — FINALISASI MIGRASI STOCK MONITORING KE PySide6 … KEMBALIKAN FITUR IDENTIFIKASI KATEGORI MANUAL … Jangan membuat implementasi baru yang berbeda hasil dari UI lama. Gunakan satu sumber kebenaran"*.

**(1) `src/ui/kategori_manual.py` BARU — logika murni DIEKSTRAK PERSIS dari metode class App Tk** (era v3.11.7→v3.11.58; pandas/stdlib saja — TANPA widget/import-tkinter, hidup headless): persistence KategoriManual (read-modify-write ATOMIK .bak+tmp+os.replace) + kategori_seen.json (baseline penanda BARU per-run, seen PRA-perluasan di-cache per frame — v3.11.58) + match whitelist/exclude 42.17 versi-toleran (prefix+family) + `rows_4217` (barang bersaldo; buang non-stok supplies/cost/asset di awal; kategori efektif manual > app-run; sort ✗ belum-weekly → blank → BARU → nama) + `apply_live`/`revert_live` (INSTANT-APPLY / INSTANT-REVERT ke append1_df in-place — mirror pipeline LANGKAH 5d, kunci kanonik norm_nama_barang_key, snapshot pra-manual per sesi) + `kategori_values` (rekap kanonik di depan — v3.11.45). `src/ui/app.py` Tk kini WRAPPER TIPIS (semua metode `_kat*`/`_kategori_*` mendelegasi; konstanta = alias modul) — hasil data IDENTIK karena satu sumber; seluruh cek kategori suite Tk (§92/§94 dst) tetap hijau.

**(2) `src/ui_qt/views/config_view.py` — fitur KATEGORI MANUAL kembali di UI Qt** (audit: sebelumnya belum diimplementasikan): kartu dua-pane — KIRI daftar barang bersaldo 42.17 (Kategori 42.17 · Kategori (app) · kolom "Di Deviasi Weekly" ✓/✗ · Saldo · Status BARU; pewarnaan BARU/✗ merah + blank amber) + pencarian live + dropdown filter kategori 42.17 (DEFAULT Whitelist 42.17 — scope pipeline; '(Tanpa Kategori 42.17)'; seleksi dipertahankan) + tombol ✕ reset; KANAN mapping manual tersimpan + ✏️ Edit (prefill) + 🗑 Hapus (konfirmasi ask_yes_no); 🎯 Identifikasi multi-select via dialog combobox EDITABLE (nilai data+manual, rekap kanonik depan); toolbar card ↻ Reload Config (parity `_load_config_to_form`); INSTANT-APPLY setelah identify/edit (refresh deviasi GR/PCS · pivot · nominal · rekap selisih IN) + INSTANT-REVERT hapus (snapshot sesi; pesan jujur bila lintas-sesi); status bar card (n barang · n belum-weekly · n tanpa kategori · n BARU · n non-stok dibuang · n mapping).

**(3) `on_kategori_manual_changed` di 3 view Qt tersisa** (deviasi sudah ada): pivot (repopulate dropdown + dirty-refresh) · nominal (repopulate + antre `_pending` saat busy) · rekap selisih IN (invalidasi cache `_kategori_map`/`_cached_base*` — v3.11.58: dulu TERLEWAT di Tk, kini paritas) — mapping dari Config Qt LANGSUNG mengalir ke semua tab tanpa re-run pipeline.

**(4) `benchmarks/benchmark_views_qt.py` BARU — benchmark UI PRODUKSI Qt** (BUKAN benchmark Tk lama; offscreen + glvnd-vendor bootstrap): 100k/300k/600k/900k (`--target-rows`) — startup · first render (async) · **COMPUTE vs RENDER DIPISAH** (wrapper timing `_compute_pivot`/`_prepare_rows` vs `_render_rows`) · rerender cache-HIT · filter render · sort dua-arah · scroll 30 langkah (max gap step) · event-loop gap selama render async (UI tak membeku) · pivot freeze-pane render · peak RSS (psutil sampler 50ms) · JSON hasil ke benchmarks/results/ (gitignored, laporan di commit).

**(5) UI/UX P2**: ikon vektor BARU `target`/`edit`/`trash` (QPainter — emoji bukan pengganti ikon utama bila vektor tersedia) dipasang di tombol 🎯/✏️/🗑 card kategori.

Hasil benchmark Qt 100k (replika runner, offscreen): startup 0.27s · first render 2.58s (compute 2.13 / render 0.21 — 88% waktu di worker thread, UI thread hanya 0.21s) · rerender cache-hit 0.24s · filter 0.46s · sort 2×0.09s · scroll 30 langkah max-gap 0.01s · pivot 0.25s · peak RSS 322MB. Skala 300k/600k/900k: lihat pesan commit.

Verifikasi: ruff ≤ baseline · py_compile semua · test_ui_qt **47 PASS 0 FAIL** (baru §O 8 cek kategori: struktur baris · baseline seen · filter default · identify→persist+instant-apply (8 baris append1 bermutasi) · tabel mapping+warna · hapus ber-konfirmasi · nilai dialog) · test_mock ALL PASS · suite Tk penuh re-run (lihat commit).

## v3.22.0 — FINALISASI MIGRASI PySide6: SELURUH ENTRY PRODUKSI DIALIHKAN KE UI Qt + `test_ui_qt.py` DI CI

User: *"FOLLOW-UP MASTER TASK — FINALISASI MIGRASI STOCK MONITORING KE PySide6 … validasi dan double cek dan kerjakan dan push bertahap"*.

**(1) PRIORITAS P0 — ENTRY PRODUKSI = PySide6** (tidak ada lagi entry produksi ke `src.ui` Tk; Tk tetap hidup HANYA sebagai referensi pengujian regresi): `MULAI.bat` menjalankan `pythonw -m src.ui_qt` (fallback `python -m src.ui_qt`); `run_app.py` (entry PyInstaller frozen) meng-import `src.ui_qt.app.main` + dialog kegagalan-import kini PySide6 QMessageBox best-effort (tkinter tidak dibundel di EXE Qt — dialog Tk akan senyap gagal) + crash.log append ber-timestamp utuh; `stock-monitoring.spec` version-stamping membaca `src/version.py`; `build_exe.py` tidak berubah perilaku (spec yang menentukan). Qt platform plugins (qwindows.dll) + seluruh dependensi Qt dikumpulkan hook resmi PyInstaller (spec tanpa `excludes` + hiddenimports eksplisit `src.ui_qt.app`/`src.ui_qt.__main__`). Konfigurasi pengguna tetap di lokasi yang sama (`app_base_dir()` frozen-aware — config.json tersalin BERSAMA .exe oleh build_exe.py).

**(2) VERSI SUMBER TUNGGAL NETRAL — `src/version.py` BARU**: `APP_TITLE`/`APP_VERSION` dipindah dari `src/ui/app.py` ke modul netral bebas-import-Tk (langkah decoupling P1: UI Qt [`src/ui_qt/shared.py`], banner pipeline [`src/main.py`], dan version-stamping PyInstaller membaca file yang SAMA — properti file .exe dijamin = versi yang tampil di UI). `src/ui/app.py` me-re-export supaya seluruh pemanggil lama (`from src.ui.app import APP_VERSION` — test_ui_redesign §6a-07, screenshot_ui) tetap hidup tanpa perubahan; substitusi docstring `vX.Y.Z` utuh.

**(3) PRIORITAS P0 — `test_ui_qt.py` BARU (39 cek, offscreen)**: QApplication `QT_QPA_PLATFORM=offscreen` (tanpa Xvfb — aman CI headless): MainWindow dibuat + 10 tab persis kontrak · semua view terinisialisasi · 13 DataTable lintas tab menerima DataFrame · sort header numerik Desc/Asc · filter AKTIF deviasi + combo resto pivot · freeze-pane pivot tersinkron (scroll vertikal) · checkbox ✓ Follow Up jalur user asli `setData(CheckStateRole)` → store → tab ☑ render (lazy on_shown) → uncek ber-KONFIRMASI · popup DeviasiDetailDialog double-click berisi baris · **pipeline mock end-to-end via `PipelineWorker`** (+`config_path` param baru opsional — default None perilaku lama utuh) → 923 baris append1 dimuat ke semua view + KPI SELESAI · progress signal `log_line` (76 baris) · **cancellation**: cancel pra-start → `PipelineStopped` → sinyal `stopped` (bukan done/failed) · export `_run_export_to` (dipisah dari `_on_export` — QFileDialog tetap identik) → 5 sheet parity Tk (PIVOT · Append1 · Rincian PO · Rincian IN · Laporan Deviasi (Audit)) · thread hygiene (semua worker isFinished, thread Python baseline, tanpa crash.log) · window close bersih · sanity guard entry produksi (run_app/MULAI.bat → src.ui_qt).

**(4) CI + harness lokal + launcher headless-safe**: `run_tests.sh` (harness lokal) kini menjalankan `test_ui_qt.py` (offscreen) BERDAMPINGAN suite Tk + mock (regresi lama tetap hijau — tidak ada test lama yang diganti); **fallback offscreen `CI=true`** di kedua launcher Qt (run_app.py + src/ui_qt/__main__.py): runner GitHub Actions headless tidak punya display/GUI-stack nyata (xcb butuh libEGL sistem) — smoke gerbang CI lama TETAP HIJAU dengan entry Qt (app hidup offscreen; desktop user tak tersentuh, QT_QPA_PLATFORM eksplisit dihormati). Workflow GHA update (test_ui_qt di setiap push/PR + guard entry-produksi + smoke 3 entry + apt libQt) DISIAPKAN PENUH di `WORKFLOW-QT-PENDING.md` — AKTIVASI MANUAL via web GitHub / token ber-scope `workflow` (token push saat ini hanya `repo` — GitHub menolak perubahan file workflow tanpa scope tsb; 2 opsi 1-menit ada di file itu).

**(5) Decoupling P1 (langkah pertama)**: `src/ui_qt/shared.py` tidak lagi meng-import `src.ui.app` hanya demi versi (dulu satu-satunya alasan UI Qt menyentuh modul Tk). Engine-adapter bisnis TETAP utuh (tanpa ubah formula — suite 1775 cek Tk tetap hijau).

Verifikasi: ruff 197 ≤ baseline 201 · py_compile semua · test_mock ALL PASS · test_ui_qt 39 PASS 0 FAIL · smoke entry produksi exit 124 (hidup) tanpa crash.log · suite Tk PENUH 1775 PASS 0 FAIL · headline README root = v3.22.0 (§76l).

## v3.21.1 — WAVE 6B: DEEP AUDIT MIGRASI UI PySide6 — 5 TAB FATAL DIPERBAIKI + 30+ BUG PARITAS

User: *"Deep audit untuk validasi dan cari bug atas migrasi tadi dan perbaiki dan push to rutina 3.0"*.

Audit mendalam seluruh `src/ui_qt/` (engine-adapter vs view Tk) menemukan **5 dari 10 tab Qt MATI TOTAL** (engine duck-type tidak lengkap — AttributeError/KeyError/IndexError pada pemanggilan compute pertama) + puluhan bug paritasi. SEMUA business logic TETAP di modul Tk yang sama (engine-adapter — satu sumber kebenaran; suite 1775 cek tetap hijau).

**(1) 🧮 PIVOT — 3 bug fatal:** state keys `tgl_from/tgl_to` padahal engine membaca `tgl_start/tgl_end` (KeyError setiap compute); `_PivotEngine` tanpa `METRICS/_compute_row_tags/_metric_tag/_growth_heat_tag/_cell_tags` (AttributeError); `_render` membaca `items` 3-tuple Tk sbg 5-tuple `rows_data` (IndexError baris pertama). Plus: heatmap growth jadi stub (`heat_cells` engine diabaikan) + minus-merah per sel (`red_cells`) diabaikan; kolom sampah `__iid` tampil; sort per-pane MEMUTUS korespondensi nama↔nilai freeze-pane (dimatikan — parity Tk tanpa sort); refresh DROPPED saat busy (kini antre `_pending`); EmptyState dead-code + matriks dataset lama tertinggal saat pipeline 0 baris; tanpa validasi/swap kronologis/Enter rentang tanggal; kategori default tanpa gating `kategori_has_default_values` (0 baris di data tanpa kategori rekap — kini default gabungan → 'Deviasi' → Semua); double-click baris metric mengirim NAMA METRIK sbg nama barang (kini resolve parent + jenis + redirect growth→3.DEVIASI + kolom BARANG MASUK rekap v3.13.2 + filter kartu aktif); header '25•' via `tgl_label`; export kini async + hitung baris + error file-locked ramah; baris SERAGAM kedua pane (sync scroll pixel tak desync).

**(2) 📤 REKAP SELISIH IN — fatal + paritas:** engine tanpa `audit_df`/`_ensure_maps`/`_build_audit_notes`/peta satuan-kategori (AttributeError — tab mati); MODE HITUNG Bulan Ini/Lalu+Ini (varian `df_bulan_ini`, auto-upgrade saat rentang menulis hari negatif) kini hidup; popup rincian IN: kedua sisi nama KANONIK + tanggal MENTAH dari payload `keys` (regresi v3.16.0 FIX M-1/6d2-05) + chip ringkasan (BM/SO kemarin/Selisih/COM); minus merah per sel (`neg_cells`); warna status fg+bg mirror VBA `_STATUS_TAG_CFG`; sort Tanggal KRONOLOGIS ('25•'); SKOR RESTO leaderboard (klik = fokus resto); mode 📈 Analisa kini dirender; export via `build_selisih_export_df` + dialog kolom audit `AUDIT_EXPORT_COLUMNS` + mode sort (Resto→Barang→Tanggal / Resto→Tanggal→Barang) — penuh, mengabaikan filter display (parity Tk); default KATEGORI rekap-deviasi diterapkan saat load (nilai DATA persis); identitas cache di-capture di worker (FIX D-01) + `_pending` queue.

**(3) 💰 NOMINAL — fatal + paritas:** `_NominalEngine` tanpa `saldo_sistem_mode`/`_lalu_provider`/`_assign_lalu_column`/`_result_cols`/`COLUMNS`/`_safe_float`/`_cell_tags` (AttributeError — 3 sub-tab mati); `_SaldoMinusEngine` tanpa `_col_to_df`/`_format_col_series`; MODE saldo sistem diteruskan ke engine per-resto (regresi v3.11.59 bug-1: nominal ≢ 📦/🧩); provider lalu di-wire ke `ctx.lalu_file_df` + subscribe `lalu_file_changed` (kolom 'Nominal Deviasi Bulan Lalu' hidup); popup resto membaca kolom Resto BENAR (dulu `values[1]` = COM Deviasi → popup SELALU kosong) + dari cache `_pairs_df` (tanpa recompute GUI-thread) + baris TOTAL + join lalu kanonik; Tanpa Harga: peta `NOHARGA_COL_TO_DF` + alasan `_noharga_ket` (dulu 3 dari 6 kolom lenyap senyap); minus: KPI + konsisten/fluktuatif + resto-khusus cells; TOTAL row pinned-style; data kosong membersihkan 3 tabel.

**(4) 🛒 RINCIAN PO — fatal + paritas:** import `resto_from_cabang_po` dari modul SALAH (ImportError — tab mati + dapat memutus slot-chain `data_ready`); compute kini via engine-adapter `TkRincian._prepare_rows` UTUH: baris (Tanpa Nomor) per-grup '#N' (v3.14.1 S-17), tanggal '01 Oktober 2026' NaT-safe, Pemasok asli + anotasi ↳ status/keterangan/tgl-jam, GRAND TOTAL pinned, footer 'N dari M item'; header fg #134e4a (dulu putih-di-teal tak terbaca); sort dimatikan (hierarki).

**(5) ☑ FOLLOW UP — impor rusak + render awal:** hasil impor membaca kunci `n` yang TIDAK PERNAH ADA (selalu '0 baris') + `res['error']` ditelan (gagal dilaporkan SUKSES) + tanpa `store.notify_changed()` (tabel+badge basi) — kini `n_added/n_dup/n_blank` + dialog error + notify di main-thread, semuanya di worker; render AWAL di __init__ (daftar persist followup.json kini tampil sejak startup); heading tanggal dinamis '23'..'27'/'31•' (parity `_date_heading_labels` + closing_key export); warna selesai/menunggu + minus merah per sel; empty state CTA ganda (Impor + Jalankan Pipeline) + kartu disembunyikan; toggle check guard `store.has` (non-destruktif); popup detail fallback `barang_app/resto_app` (parity audit 8-a P1-3) + mode saldo sistem.

**(6) 🚨 RADAR:** toggle ✓ mengubah PASANGAN SALAH pasca sort header (model-row index vs `__iid` — kini resolve via `__iid`); heat Rasio tak pernah hidup (`float('×2,5')` ValueError — kini parse); sort Rasio/Durasi no-op (parser `parse_num_id` kini paham '×2,5'/'3 hari'/'×∞'); satuan '-' sentinel engine → None (popup detail KOSONG utk pasangan tanpa satuan); kategori: entri virtual + gating + broadcast DUA-ARAH termasuk 'Semua'; ☑ pasangan-level (legacy/pair-matched — parity v3.12.3) + uncheck menyapu entri pasangan + konfirmasi; tooltip bukti lengkap per baris (CellTooltip v3.18.3 — baseline/level/Δ/IN±IT-RI/PO/BM); data kosong → baris basi dibersihkan + badge disembunyikan saat 0.

**(7) ⚙️ CONFIG:** tombol 'Muat Sekarang' 100% mati — `auto_bulanan_paths` dikirim dict padahal kontrak TUPLE `(folder, (tahun,bulan), jumlah)` (KeyError: 0); kini periode dari `audit_result['period']` fallback bulan kalender + guard pipeline-data.

**(8) 🚀 PROSES:** ambang yang DIKETIK hilang senyap bila user langsung MULAI/Ctrl+R (editingFinished tak sempat) — flush programatik semua ambang pra-pipeline (parity v3.11.57); pipeline gagal kini ber-dialog error (dulu hanya statusbar).

**(9) APP:** Export Excel app-level hanya 2 sheet → PARITY PENUH Tk 5 sheet (PIVOT pertama via `add_pivot_sheet` · Append1 · Rincian PO + kolom Nama Resto · Rincian IN · Laporan Deviasi (Audit) ber-label '25•' + legend italic) + tmp atomik `os.replace` + async + error file-locked ramah; auto-switch ke tab 🧮 Pivot pasca pipeline (parity `notebook.select`); H PRESET startup di-lock (`load_h_preset`/`detect_standard_h` — parity v3.11.56); callback `ctx.go_to_tab` (CTA EmptyState); sweep worker `_export_worker` saat close.

**(10) INFRA:** `models.py` — method duplikat `_is_numeric_col/_is_numeric_value` dibuang + `set_sort_parser` per kolom (kronologi '25•', rasio) + `row_colors` opsional bold; `widgets.py` — kolom helper `__*` SELALU disembunyikan (view yang lupa `visible_cols` tak lagi menampilkan sampah) + seleksi ⧩ KOSONG = filter AKTIF 0 baris (semantik Excel v3.9.13) + EmptyState CTA kedua + `install_iid_tooltip` generik + `force_no_wrap` (baris seragam freeze-pane); `parse_num_id` ekstensi '×'/'N hari'/'∞'; **RACE render stale**: worker in-flight menimpa render dataset BARU/kosong pasca `set_dataset` — generation guard di SEMUA view async (pivot/in_selisih/nominal/rincian/deviasi); deviasi: kolom sampah `__iid/__fp` dihilangkan + combo KATEGORI PCS kosong pasca cache-HIT (dibangun dari data per-satuan — parity Tk) + `focus_pair`/`_consume_pending_focus` kini benar-benar terpanggil + toggle check non-destruktif + latar ⚑ tanggal-kejadian kini muncul (prefiks dipasang SETELAH registrasi warna).

**Verifikasi:** suite Tk 1775 PASS 0 FAIL (business logic tak tersentuh) + test_mock ALL PASS + smoke headless Qt BARU 29/29 PASS (pipeline mock end-to-end → 10 tab render + popup + mode + empty path + tanpa kolom sampah) + ruff tanpa isu baru (gaya konsisten baseline).

## v3.20.2 — FIX "TANPA SISTEM" TIDAK TERDETEKSI SAAT DI-PETA 42.17 SALDO 0 + AUDIT LINTAS JALUR

User: *"kenapa SBYDAR Mika/cup dipping So 25 lebih dari 0 dan sistem 0
tidak terdektsi tanpa sistem dikolom cek tab deviasi pcs dan deviasi gr"* +
*"Cek juga bug analisa di kolom Cek barangkali ada eror yang serupa dengan
tanpa sistem"*.

### (A) Fix "Tanpa Sistem" — di-peta 42.17 bersaldo 0 + SO fisik nyata

Akar bug: `cond_tanpa_sistem` v3.20.0 hanya memeriksa **keberadaan di
peta** (`~_ss_mask`) — pasangan yang ADA di peta 42.17 (keep_zero)
bersaldo sistem **0** diperlakukan "informasi sah → BUKAN Tanpa Sistem",
apa pun kondisinya. Kasus user: **SBYDAR · MIKA/CUP DIPPING (V.20)** —
SO_25 = 24.916 (saldo fisik NYATA), kolom Sistem = `-` (0 persis dari
baris keep_zero file 42.17), CEK hanya menampilkan `Shift Deviasi +6` —
padahal sistem bilang stok **KOSONG** sementara fisik menyimpan 24.916:
sistem **tidak memiliki saldo** barang itu, Deviasi = SO murni
(24.916 − 0) sama tak-terverifikasinya dengan pasangan yang tak ada di
peta. Keberadaan baris di 42.17 hanya bukti sistem **melacak** barang —
bukan bukti deviasi terverifikasi (salah kelas sejak v3.20.0).

Kini "Tanpa Sistem" = DUA bentuk gap sistem (keduanya tetap mensyaratkan
baris 1.SO rekap ADA di H + saldo NYATA ≠ 0 — fix v3.20.1 utuh):

- **(a)** pasangan TIDAK ada di peta 42.17 (kontrak asli v3.20.0), atau
- **(b)** pasangan ADA di peta tapi saldo sistem **TEPAT 0** — sistem
  menyatakan stok kosong padahal SO fisik ≠ 0.

Implementasi: `_sis_nol = _ss_mask & (sistem == 0)` (nilai peta
pasca-override — 0 persis dari baris keep_zero; fallback running-stock
tak tersentung klausa ini karena di-& dengan `_ss_mask`) →
`cond = ((~_ss_mask) | _sis_nol) & _so_h_rec & (so_h != 0)`.

Kontrak lain utuh:

- di-peta saldo **> 0** → BUKAN label (sistem benar-benar melacak stok —
  deviasi terverifikasi basis 42.17);
- SO rekap **0** → TANPA label apa pun nilai petanya (fix v3.20.1 —
  "kedua nya kosong" bukan analisa palsu);
- `so_h < 0` (saldo minus tercatat = saldo nyata) → tetap ber-label;
- mode **pivot** / peta kosong → kondisi mati (tak bisa membuktikan
  "tak ada di sistem" tanpa file 42.17);
- prioritas tetap **ke-2** → label utama (menentukan warna baris/footer
  CEK; label pola angka seperti Shift Deviasi turun jadi segmen + badge
  `+n` mode Ringkas);
- tab 📦 GR & 🧩 PCS keduanya (pivot cache dikongsi — `_compute_pivot`
  satu-satunya tempat hitung).

Legend disinkron: **"Tanpa Sistem · Saldo SO rekap ADA (≠0) · saldo
42.17 TIDAK/NOL"**.

### (B) Audit "error serupa" lintas jalur — hasil: hanya cond_tanpa_sistem

Semua konsumen peta 42.17 diaudit untuk kelas error yang sama (saldo 0
keep_zero diperlakukan salah sebagai "tak ada data" — falsy-check ala
`if peta.get(k):`). **Hanya `cond_tanpa_sistem` yang salah kelas**
(fixed bagian A). Jalur saudara SUDAH BENAR memakai `notna()` /
`is not None` (0 = nilai NYATA) — kini di-PIN §118 supaya kelas error
ini tak bisa regresi senyap:

| Jalur | Perilaku saldo-0 (dipin) |
| --- | --- |
| Engine Shift Deviasi (v4.1.0) — titik H | `dev_h = \|SO_H − 0\|` = 24.916 basis tabel utama (bukan running-stock) |
| Popup Detail Deviasi — baris H (v3.11.59) | Saldo Akhir tertimpa 0 (tampil `-`) & Deviasi = SO_H − 0 persis kolom Deviasi tabel |
| Nominal tab 🧮 (v3.11.8) | Qty Deviasi = SO_H − 0 (bukan `3.DEVIASI` running-stock) |
| Kolom Sistem tabel utama (§86-b) | 0 dari peta tetap menimpa running-stock (sudah dipin sebelumnya) |
| Analisa lalu→kini (v3.9.51) | Label struktural TETAP label utama; segmen analisa dihitung di atas deviasi basis peta & mengikuti DI BELAKANG label |

Analisa lain (Peningkatan/Penurunan Qty ±%, Berubah Arah, Stabil
toleransi, |lalu|=0 tanpa persen; BOM 0 guard `so_h > 0`; ACR to BOM
guard `total_acr > 0`; Hitung Manual basis W = SO(H-1)+IN−BK−OUT) —
TIDAK bergantung peta 42.17 → tak mungkin kena kelas error ini.

### Tests

- **§117 disinkron**: A5 DITULIS ULANG (RMAP di-peta saldo 0 + SO 30 →
  KINI label utama "Tanpa Sistem" — kontrak baru) · **A7 BARU** (di-peta
  saldo 0 & SO rekap 0 → tanpa label — v3.20.1 utuh) · **A8 BARU**
  (di-peta saldo 5.000 & SO 30 → tanpa label) · B1 diperluas (RMAP
  ber-tag `cek_tanpa_sistem`; RMAPZ/RMAP5 tanpa).
- **§118 BARU (4 cek)** — pin regresi lintas jalur: A1 engine titik H ·
  B1 popup baris H · C1 nominal Qty · E1 analisa urutan label-struktural
  vs segmen analisa.
- **Suite penuh: 1775 PASS 0 FAIL + test_mock ALL PASS + ruff 198 =
  baseline (0 isu baru).**

## v3.20.1 — FIX "TANPA SISTEM" PALSU SAAT SO 0 + KOLOM RANK PENGGANTI "SO 27"

User: *"ada bug di mana kondisi SO 0 dan saldo Sistem 0 menghasilkan
analisa palsu tanpa sistem padahal kedua nya kosong. Dan ini enggak
hanya kondisi SO 0 tapi sistem >0 ya tapi juga kebalikan yaitu Sistem
tidak sama dengan 0 tapi SO 0"* + *"Hapus Kolom SO 27 dalam arti
H = 25 dan buat analisa baru yaitu Rank per group Nama Barang dengan
rankingkan absolute kuantiti deviasi. Misal TGRGEL, air mineral 2500,
MLGPAR air mineral 1230. Maka Kolom Rank untuk TGRGEL 1 karna
tertinggi secara absolute kuantii deviasi nya. Tempatkan kolom Rank
pada SO 27 jika H = 25 ya sebagia ganti nya"*.

### (A) Fix "Tanpa Sistem" palsu — syarat saldo NYATA (so_h ≠ 0)

Akar bug: `cond_tanpa_sistem` lama hanya mensyaratkan **baris** 1.SO
rekap ADA di H (`_so_h_rec` — nilai berapa pun termasuk 0 tercatat).
Baris SO terekam bernilai **0** = saldo SO **KOSONG** — "Saldo SO ada"
yang bermakna = saldo **NYATA ≠ 0**. Akibatnya pasangan SO-0 yang tak
ada di peta 42.17 di-label "Tanpa Sistem" **palsu**, apa pun nilai
kolom Sistemnya — KEDUA kasus yang dilaporkan user kini mati:

- SO 0 & Sistem 0 ("kedua nya kosong") → TANPA label
- SO 0 & Sistem > 0 (fallback running-stock ada nilai — "kebalikan:
  Sistem tidak sama dengan 0 tapi SO 0") → TANPA label

Kontrak lain utuh: SO ≠ 0 & tak di peta → tetap "Tanpa Sistem";
SO minus tercatat (saldo nyata) → tetap ber-label; pasangan di peta
(saldo 0 = keep_zero sah) → bukan; mode pivot / peta kosong → kondisi
mati. Legend disinkron: "Tanpa Sistem · Saldo SO rekap ADA (≠0) ·
saldo 42.17 TIDAK".

### (B) Kolom Rank per grup Nama Barang — pengganti kolom SO_H+2 ("SO 27")

Kolom `SO_H+2` (heading `SO_27` saat H=25) **dihapus** dari tampilan
tab 📦 Deviasi GR & 🧩 PCS; kolom **Rank** (50px, center) menempati
posisi yang sama (antara `In_H+1` & `Sistem`):

- **Rank = peringkat per-baris (resto) dalam grup Nama Barang, dasar
  |Deviasi|** — persis contoh user: TGRGEL |2500| → 1, MLGPAR |1230|
  → 2 (1 = tertinggi absolut).
- **Ikat `method='min'`** (konvensi sheet asli user 13,13,13,16) —
  resto ber-|Deviasi| sama berbagi peringkat, peringkat berikutnya
  LONCAT (1,1,3,…).
- **Deviasi 0 = tanpa peringkat** (`-` — konvensi sheet asli: baris
  nol tanpa rank).
- **Grup di-key (Nama Barang, kelas satuan GR/PCS)** — pivot cache
  dikongsi 📦/🧩; tanpa kelas, baris GR & PCS barang yang sama saling
  berebut peringkat lintas tab.
- Dihitung di `_compute_pivot` sebagai kolom **NYATA** pivot frame
  (bukan derived) → popup ⧩ + filter `col_sel` bekerja generik (bug
  laten era v3.9.65/acb78a6 tertutup by-design) + rank **stabil** tak
  renumber mengikuti filter aktif; sort ▲▼ numerik (1,2,…,10 — bukan
  leksikografis).
- Data `SO_H+2` **tetap** dihitung internal (snapshot `so_p2`
  follow-up format file sample — pola Out_H/BK_H v3.9.34; fingerprint
  follow-up tak berubah). Era merge-vertikal v3.11.16-29 tetap
  bubaran; prefiks "Rank N" tetap absen dari teks CEK.

### Tests

- **§117 BARU (7 cek)** — matriks fix: A1 SO rekap 0 & sistem 0 →
  tanpa label · A2 SO 0 & sistem fallback 40 → tanpa label · A3 SO 50
  tak di peta → tetap "Tanpa Sistem" · A4 SO -25 (saldo minus nyata)
  → tetap ber-label · A5 di-peta keep_zero → tanpa label · A6 mode
  pivot → kondisi mati · B1 render GUI penuh (teks mentah `_cek_map`
  + tag baris `cek_tanpa_sistem` lime-700).
- **§77-d BARU (4 cek)** — ground-truth nilai Rank: TIE GRUP 3-arah
  semua `1` · LONCAT RA/RB `1` (ikat), RC `3` (loncat), RD `-` (dev-0)
  · popup ⧩ Rank terisi = peringkat yang tampil · filter ⧩ `{'1'}` →
  hanya 6 baris peringkat-1; uji seleksi-basti dipindah ke kolom
  terhapus "Stok Seharusnya" (era v3.9.50).
- Disinkron: §1 skema 18 kolom (Rank indeks 11, SO_H+2 lenyap) ·
  §61-d Rank kembali sebagai kolom tabel · §62-g hide nama kolom
  terhapus aman · §62-h clone ⛶ membawa Rank datar · §98-A2.
- **Suite penuh: 1769 PASS 0 FAIL + test_mock ALL PASS.**

## v3.20.0 — KOLOM CEK: MODE RINGKAS (OPSI TERBAIK) + LABEL "TANPA SISTEM"

User: *"cek repo berikut terutama pada tab deviasi gr dan deviasi pcs
kolom Cek. Kolom Cek itu kolom analisa, menurut mu isi dari kolom Cek
apakah tidak terlalu panjang jika dimerger semua temuan nya jadi 1
baris gitu? atau ada opsi lain? Cari opsi terbaik ya"* + *"tambah juga
analisa baru yaitu: analisa kolom cek untuk tampilkan analisa 'Tanpa
Sistem' jika Saldo SO (File excel dari Folder Deviasi Weekly) ada
namun Saldo sistem (File 42.17) tidak ada"*.

### (A) Analisa panjang teks gabungan → OPSI TERBAIK: MODE RINGKAS

**Ya, terlalu panjang.** Bukti: sel CEK = gabungan SEMUA temuan
`' · '` — 13 label anomali + detail Shift `Level ×N tgl X (… · … hari ·
cocok IN …)` + `COM Tinggi (+x)` + `Beda dari Resto Lain (Surplus ·
18/20 resto lain Defisit)` + analisa lalu-kini `Penurunan Qty -p,0%` →
**4–6 segmen / 150–200 karakter**, sementara lebar kolom default
**210px ≈ 30 karakter** → terpotong visual, sulit di-scan, satu baris
tabel "berisik".

Opsi yang dipertimbangkan: (1) tetap digabung utuh — masalah asli;
(2) kolom per-jenis temuan — meledak lebar tabel; (3) multi-baris per
sel — Treeview tak mendukung wrap per-baris; (4) singkatan label —
tidak terbaca. **Terbaik = label utama + badge jumlah temuan lain**,
dengan detail lengkap tetap hidup di 3 jalur:

- **`CEK: Ringkas` (DEFAULT)** — sel = label utama (penentu warna
  baris/prioritas/footer/snapshot) + badge `'+n'` (mis.
  `Turun Drastis +2`); segmen tunggal tampil apa adanya.
- **Hover tooltip** — teks gabungan utuh (muncul bila sel menyembunyikan
  segmen ATAU ≥ 20 char — aturan lama diperluas).
- **Popup double-click — kartu `TEMUAN CEK (n)` BARU** di atas tabel:
  SATU BARIS PER TEMUAN, ber-warna palet label (jauh lebih terbaca
  drpd gabungan 1 baris); `deviasi_popup` param `cek_text` (teks mentah
  `_cek_map`); radar tak meneruskan (bukan baris CEK) → tanpa kartu.
- **Toggle `CEK: Ringkas/Lengkap`** di toolbar tabel (sebelah ▲▼ sort)
  — kembali ke perilaku lama kapan pun; dibagi 📦/🧩
  (`SharedCekRingkas`, pola `SharedSaldoSistemMode`) + persist
  `settings.json` key `cek_ringkas`.
- **HANYA lapisan display**: `_cek_map` (teks MENTAH utuh) tetap
  satu-sumber kebenaran — sort kolom CEK, parser ▲▼ Kenaikan/Penurunan
  %, filter ⧩ + `CEK ▾`, snapshot follow-up, footer `CEK n`, warna
  baris TIDAK berubah di kedua mode; ganti mode = re-render dari pivot
  cache TANPA recompute; `_cek_disp_map` (display) → `_merge_value_get`
  WYSIWYG utk auto-fit + filter clone ⛶; copy TSV = WYSIWYG sel.

### (B) Label CEK baru "Tanpa Sistem"

`cond_tanpa_sistem` = baris `1.SO` rekap **Deviasi Weekly ADA** di
tanggal H (`_so_h_rec` — baris ADA, nilai berapa pun) TAPI pasangan
**TIDAK ada di peta saldo sistem 42.17** (folder `6. 42.17`;
`_ss_mask` di-hoist dari blok override) → kolom Sistem jatuh ke
fallback running-stock, angka Deviasi tak bisa dibandingkan langsung
ke file 42.17 — barang tak terlacak di sistem.

- HANYA aktif mode `'4217'` & peta non-kosong (mode `'pivot'` / folder
  kosong → kondisi MATI — tanpa file 42.17 yang dimuat, "tak ada di
  sistem" tak bisa dibuktikan).
- Saldo sistem 42.17 **bernilai 0 = informasi sah** (`keep_zero`) →
  BUKAN `Tanpa Sistem`.
- SO tidak direkam di H tetap milik `Turun Drastis (SO Tidak
  Diinput)` (bukan label ini).
- Prioritas **ke-2** — setelah `Promix 04` / `RI Balancing` (kelas
  temuan struktur/provenans data: fakta keberadaan baris, bukan
  heuristik pola angka — gap data sistem menentukan CARA BACA seluruh
  baris; label pola angka tetap tampil sebagai segmen berikutnya).
- `_CEK_CHECK_LABELS` 13 → **14 label** (ikut otomatis `CEK ▾`
  multi-pilih = 21 label) + tag warna `cek_tanpa_sistem` lime-700
  `#4d7c0f` (satu-satunya lime di palet — kelas "data sistem tidak
  ada" ≠ anomali pola angka) + legend.
- `followup._CEK_CANONICAL_LABELS` disinkronkan — sekalian menambal
  kelalaian sinkronisasi `Shift Deviasi` sejak v3.18.1.

### Tests

Helper asersi CEK (`_cek33`/`_row_vals30`/`_vals38`/`_cek29`/
`_rendered31`/`_cek94d*`/`_merge_raw_runs`/§61 sort/§98-A4/§99-A2/
§109-B1/§115-B2/baris BARANG ACR §6) kini membaca teks MENTAH
`_cek_map` (atau display `_cek_disp_map` utk kontrak display) —
kontrak hitungan gabungan-segmen tak peka mode tampilan;
§109-A1/§115-A1/§115-B1 disinkron (14/21 label); legenda mode Ringkas
diredaksi bebas kata "klik" (patuh audit §2c-06).

## v3.19.3 — ENGINE v4.1.0 — PARITAS BASIS DEVIASI H (SALDO SISTEM 42.17)

User: *"coba cek kenapa sumpit bjmhas ini kena flag di tanggal 16 namun
ditanggal 25 yang merupakan kolom H atau key = 25 deviasi nya sudah turun
dibanding tanggal 16-24. Ini harusnya aman dan gak kena flag karna deviasi
di tanggal 25 atau kolom H nya ternyata turun meskipiun tgl 16-24
meningkat coba cek dan deep analisa apakah masukan ku benar atau punya
kelemahan?"*

**Masukan user BENAR** — kasus SUMPIT (V.30) · BJMHAS · PCS:

- **Akar masalah (FP-4)**: DUA definisi Deviasi tanggal H hidup
  berdampingan — (a) tabel utama 📦/🧩 + popup baris H = `SO_H − SALDO
  SISTEM 42.17` (folder `6. 42.17`, mode default "4217") = **31.163**;
  (b) baris `3.DEVIASI` frame yang dibaca engine v4.0.0 = `SO − SALDO
  AKHIR running-stock` ≈ **58.394** (saldo running masih minus (20.338)
  — snapshot 42.17 yang ditarik user = +6.893). Titik H engine masih
  "di level baru" (54.846–62.890 tgl 16–24) → G1/G3 lolos → ⚑ tgl 16
  padahal popup menampilkan 31.163 (SUDAH TURUN). Premis v4.0.0 "deret
  identik popup" patah tepat di baris H setiap kali saldo sistem 42.17 ≠
  running-stock.
- **Fix — `anomali_shift.py` v4.1.0**: `detect_shift_anomalies(data, h,
  saldo_sistem_map=None, saldo_sistem_mode="4217")` — bila map non-kosong
  & mode "4217" & pasangan punya baris `3.DEVIASI` di H → TITIK H deret
  diganti `abs(Σ '1.SO' tanggal H − saldo sistem)` — formula PERSIS
  kolom Deviasi tabel utama & popup baris H (baris `1.SO` kini ikut
  diekstrak `_pair_frames`; kunci peta dinormalisasi
  `_norm_ss_name`/`_norm_ss_resto` — mirror konvensi lookup tabel
  utama/popup). Kasus user: titik H 31.163 < band level baru ±36.549 →
  run PUTUS G1/G3 → **TIDAK di-flag** (tamat = tak dianalisa — prinsip
  FP-3: "tampil saat sudah tamat").
- **Dua arah jujur**: saldo sistem −20.338 (42.17 bilang gap masih
  besar) → dev_h 58.394 TETAP ter-flag dengan angka = kolom Deviasi
  tabel utama — override bukan sekadar pemati, ia memindahkan basis ke
  angka yang DILIHAT USER. Mode "pivot" / map kosong/None → perilaku
  v4.0.0 utuh (pemanggil lama/test tak berubah).
- **MEMO single-entry diperluas**: kunci (identitas frame, h, identitas
  map, mode) — map kosong objek-`{}` BERBEDA (radar vs deviasi_view)
  dinormalisasi `None` supaya keduanya tetap BERBAGI hasil.
- **Wiring**: radar `_refresh` meneruskan map+mode + **LISTENER MODE
  saldo sistem bersama** (toggle 42.17 ↔ Pivot di tab 📦/🧩 kini memicu
  deteksi ulang radar — dulu baris basi memakai mode lama);
  `deviasi_view` CEK "Shift Deviasi" meneruskan map+mode (paritas
  radar ↔ label CEK + memo shared — app meneruskan objek peta sama ke
  kedua view).
- **Tests §116** (8 cek): A1 repro kasus user (tanpa peta: tgl 16
  durasi 10 dev_h 58.394 BM 33.000; dengan peta 6.893: baris LENYAP) ·
  A2 pasangan tanpa entri peta tak tersentuh · A3 mode "pivot" tanpa
  override · A4 saldo −20.338 tetap flag (dua arah) · A5 memo
  identitas + normalisasi map kosong · A6 Σ SO dobel di H dijumlah +
  resto ber-titik ternormalisasi · B1 radar wiring map (baris lenyap) ·
  B2 listener mode toggle (pivot → baris kembali, Deviasi H 58.394).

## v3.19.2 — KOLOM "KETERANGAN PO" POPUP DIHAPUS + DEAD CODE

User: *"pop up di tab pivot kolom keterangan PO hapus aja. POP up di
tab deviasi gr dan pcs kolom keternagan PO juga hapus aja ya, hapus
juga dead code nya."*

- **details_popup (tab 🧮 Pivot)**: kolom `KETERANGAN PO` dihapus dari
  COLUMNS + blok pengisinya (potensi/nomor-PO-3224/3243 per baris) +
  param `in_detail`/`rincian_po_df` dibuang; `pivot_view.load_data`
  param ikut dibersihkan. Kolom Nomor & Nomor PO (dari data baris)
  dan BARANG MASUK **tetap** tampil.
- **deviasi_popup (tab 📦/🧩 + jalur 🚨 Radar)**: kolom `Keterangan PO`
  dihapus + pengisi `potensi_po_label_for` + param `in_detail` dibuang
  (pemanggil deviasi_view/radar dibersihkan; radar.load_data param
  in_detail dihapus).
- **po_keterangan.py — dead code dihapus**: `potensi_po_label_for` ·
  `po_nomor_map`(+builder+cache) · `po_nomor_for` · `po_nomor_3243_for`.
  **Tetap hidup**: `potensi_po_map` + `potensi_po_verifiable` + label
  (segmen CEK "Potensi PO belum dibuat" tab 📦/🧩) ·
  `po_nomor_map_3243`/`po_status_map_3243` (kolom PO tab Saldo Minus).
- Tab Rincian PO (anotasi ↳ Keterangan PO di kolom Pemasok) **tidak
  tersentuh** — itu tabel, bukan popup.
- Tests §28 (skema popup 12 kolom) + §86 (d)/(e) diperbarui.

## v3.19.1 — FILTER HELPER CEK MULTI-PILIH

User: *"oiya filter helper CEK bisa multi filter ya."*

Combobox CEK tunggal (v3.18.7) diganti **CekFilterBar** (file baru
`src/ui/cek_filter.py`): tombol "CEK ▾" (gaya Aktif/Non) → jendela
checkbutton **multi-pilih** — baris tampil bila SALAH SATU labelnya
tercentang (**match-ANY**: baris "COM TINGGI · BEDA TANGGAL" lolos bila
salah satu dari dua itu tercentang). Domain tetap **20 label ringkasan
tanpa angka** (kecocokan prefix `cek_label_hit` dipertahankan —
'COM Tinggi (+25)' cocok 'COM Tinggi') + opsi **"(tanpa CEK)"** utk
baris tanpa label. Reset/tanpa seleksi = semua baris lolos (perilaku
awal). Capture/restore lintas sesi kini **list label terurut**
(JSON-safe); format string tunggal dari sesi v3.18.7 tetap dibaca
(migrasi settings.json aman). `cek_label_hit` dipindah ke modul baru
(alias di deviasi_view utk pemanggil lama — menghindari import
melingar). Tests §115-B1..B5.

## v3.19.0 — ENGINE SHIFT DEVIASI v4.0.0 (4 GERBONG VALIDASI)

User (2 laporan false positive): *"kenapa bisa kedetect shift deviasi
denan rasio ratusan kali? padahal kan deviasi di tanggal 25 atau kolom
H nya kecil aja dibanding base line atau hari hari kemarin dan naik nya
cuman 1 hari aja di tanggal 24?"* — plus laporan sebelumnya (growth
bertahap tgl 1-25 juga ter-flag).

**Akar bug v3.x (kasus STEROFOAM DIMSUM V.20 · KGNSUD · PCS — Rasio
×857,9):** "≥2 hari di level baru" dihitung TAK-BERSAMBUNG — tgl 24
(6.007) lolos + satu nilai lagi, sementara tgl 25 yang KEMBALI 4 bolong
di tengah tak diperiksa → level = 6.005,5 → rasio membengkak ×857,9
padahal aslinya spike 1 hari. Ditambah deret deviasi dibangun engine
sendiri (pengisian/selarasan beda) sehingga "Deviasi H 6.004" padahal
popup menampilkan 4.

**Engine baru v4.0.0 (`src/ui/anomali_shift.py`) — semua gerbong harus
lolos:**
- **G1 STABILITAS BERSAMBUNG** — run kontigu dari tanggal shift s/d
  tanggal terakhir terekam ≤ H; SETIAP hari harus di band level baru
  (≥ baseline + 50% jarak). Tgl yang turun kembali MEMUTUS run →
  spike 1-hari otomatis gagal.
- **G2 MENDADAK** — lompatan 1-hari di tanggal shift ≥ 50% jarak
  baseline→level. Growth bertahap (tangga kecil 1-25) gagal di sini
  (menggantikan gate Theil-Sen ramp v3.18.4 — syarat sama, lebih tegas).
- **G3 MASIH AKTIF DI H** — nilai TERAKHIR harus masih di level baru;
  spike yang sudah turun sebelum H tidak tampil lagi.
- **G4 AMANG** — level ≥ ×2 baseline DAN jarak absolut ≥ 5 (anti-noise).

Deret kini dibaca LANGSUNG dari baris `3.DEVIASI` frame long per pasangan
— identik dengan popup Detail Deviasi → radar & popup tak mungkin
bertentangan lagi. Record output `+field kategori` (utk filter kategori
lintas-tab). `shift_segment_text` + MEMO single-entry v3.18.1 di-port
utuh — antarmuka pemanggil (radar + label CEK Shift Deviasi GR/PCS)
tidak berubah. Subtitle radar: "≥2 hari BERSAMBUNG di level baru …

MASIH AKTIF di tanggal H".

**Verifikasi (5 kasus, semua PASS):** STEROFOAM KGNSUD spike-1-hari →
tidak terdeteksi (dulu ×857,9) · BJMHAS CUP 14 PCS → tetap terdeteksi
benar (tgl 23 · durasi 3 · cocok IN 1.000) · growth bertahap 1-25 →
tidak terdeteksi · spike-tengah-bulan + shift-ujung → hanya ujung ·
baseline-0 → shift nyata tetap terdeteksi (×∞). Tests §108/§111/§112
disesuaikan ke gerbong baru (ramp test A4 stab_frac → G2 jump test).

## v3.18.7 — FILTER HELPER CEK (LABEL RINGKASAN TANPA ANGKA)

User: *"di kolom Cek tab deviasi gr dan pcs itu seperti nya perlu helper
filter. Buat filter seperti Akfit/non yaa jadi nama filter nya CEK dan
isi nya ringkasan aja misal: ACR TO BOM / COM RENDAH / COM TINGGI /
BEDA TANGGAL / SHIFT DEVIASI dan lain lain jadi gak perlu sebut angka
nya kalau di filter helper ini"* — combobox **CEK** di kartu Filter tab
📦 Deviasi GR & 🧩 PCS (pola AKTIF/NON), label ringkasan tanpa angka.

- **Combobox CEK** (samping AKTIF/NON): `Semua` + **20 label
  ringkasan** — 13 label anomali kanonik prioritas (Promix 04 … BOM 0)
  + segmen analisa yang bisa muncul di teks CEK (COM Tinggi · COM
  Rendah · Potensi PO belum dibuat · Beda dari Resto Lain ·
  Peningkatan/Penurunan Qty · Berubah Arah).
- **Kecocokan prefix segmen** `_cek_label_hit`: teks CEK dipecah
  segmen ` · ` — baris tampil bila salah satu segmen SAMA label atau
  ber-prefiks `label + " (" / " +" / " -"` (detail angka TAK
  disyaratkan): `COM Tinggi (+25)` cocok `COM Tinggi`; `Shift
  Deviasi · Level ×6,0 tgl 23 (…)` cocok `Shift Deviasi`; `Turun
  Drastis (SO Tidak Diinput)` ikut label lebar `Turun Drastis`.
- 0-baris → status jujur `Tidak ada baris ber-label CEK 'X'` (pola
  status AKTIF/NON); capture/restore `filter_state.cek` lintas sesi;
  reset di load_data + ✕ Reset Filter (pola AKTIF).
- Tests §115 (6 cek): A1 20 label + contoh user tanpa angka · A2
  `_cek_label_hit` prefix/kebalikan · B1 combobox + Semua · B2 pilih
  `Shift Deviasi` → hanya baris itu (teks sel utuh) · B3 label tanpa
  kecocokan → 0 baris + status jujur · B4 capture/restore/_reset_cek.

## v3.18.6 — FILTER KATEGORI RADAR ANOMALI TER-LINK 📦/🧩

User: *"di tab radar anomali juga bisa filter kategori ya misal Deviasi
atau packaging sama kaya di tab deviasi gr dan pcs dan kateogri nya
ngelink ke deviasi gr dan pcs misal di situ buka apa maka di radar
anomali juga bakal memfilter kateogri itu"* — kategori kini **dibagikan
2-arah** tab 📦 Deviasi GR · 🧩 PCS · 🚨 Radar Anomali.

- **SharedKategori** (pola SharedTanggalH): ganti kategori di salah
  satu tempat → ketiganya mengikuti (combobox + seleksi + refresh);
  `set()` hanya memanggil listener saat nilai berubah (anti-loop).
- **Radar**: combobox KATEGORI lintas satuan (GR+PCS satu tabel) —
  `Semua` + gabungan default `Deviasi (COM + Packaging)` + `(Tanpa
  Kategori)` + nilai master; peta `_pair_kategori_map` per pasangan
  (first non-blank — worker thread); filter mask kanonik
  `kategori_match_mask` (semantik PERSIS tab 📦/🧩); tooltip baris
  menambah `Kategori: X`; load_data ikut seleksi shared.
- **Deviasi GR/PCS**: `_on_kategori_changed` push ke shared;
  `_on_shared_kategori_changed` listener (pola listener H: guard
  `_load_depth` — sinkron state tanpa render ganda di tengah load);
  `_reset_kategori` broadcast default data-driven (guard dipasang di
  call-site load_data — jalur ✕ Reset/kategori manual tetap me-refresh
  saudara).
- Tests §114 (7 cek): A1 SharedKategori set/no-op/None→Semua · A2
  `_pair_kategori_map` first-non-blank · B1 combobox radar + nilai · B2
  link 📦/🧩→radar (2→1 baris pasangan kategori itu) · B3 link balik
  radar→📦/🧩 (state ikut, tanpa loop) · C1 jalur user lengkap (ganti di
  tab Deviasi → radar memfilter) · C2 wiring app (ketiga view satu
  state).

## v3.18.5 — ⚑ TANGGAL KEJADIAN DI POPUP DETAIL DEVIASI

User: *"waktu pop up muncul di tab radar anomali kasih tanda dong di
bagian tanggal nya yang terpicu nya mungkin warna gitu biar aku
langsung lihat oh dari tanggal ini kelihata anomali nya gitu"* — popup
Detail Deviasi yang dibuka dari tab 🚨 Radar kini **menandai tanggal
kejadian** langsung di kolom Tanggal.

- `show_deviasi_popup(..., mark_tgl=)` → `DeviasiPopup(mark_tgl=)`:
  baris Tanggal == tgl_shift diberi **prefiks glyph `⚑`** + **latar
  amber kuat `#FDE68A`** + teks amber-800 (Tk 9 per-cell
  `apply_cell_tag` tag `shift_tgl`; Tk 8 fallback baris utuh) — warna
  berbeda dari latar baris H `#fef3c7` sehingga dua penanda tanggal tak
  tertukar; footer popup menjelaskan `⚑ = tanggal kejadian shift (tgl
  23 — deviasi mulai naik stabil; dari tab 🚨 Radar Anomali)`.
- Radar `_on_double_click` meneruskan `rec['tgl_shift']` baris →
  user langsung lihat "dari tanggal ini anomali mulai terlihat" di
  bukti per-tanggal.
- Tanpa `mark_tgl` (pemanggil lama tab 📦/🧩) → perilaku lama utuh.
- Tests §113 (5 cek): B1 glyph + tag + footer · B1b tag CELL Tk 9 · B2
  tanpa mark_tgl tak ada ⚑ · C1 radar double-click meneruskan tgl 23
  (spy).

## v3.18.4 — ENGINE SHIFT: NAIK BERTAHAP (RAMP) ≠ SHIFT

User (popup CUP 16 - BAKSO · MLGPAR PCS deviasi 55 → 103 naik
bertahap tgl 1-25): *"kenapa jadi terdeteksi shift deviasi? padahal
menurutku itu wajar karna naik nya deviasi atau growth nya deviasi
naik bertahap dan bukan langsung melonjak konsisten gitu dari tanggal
1 sampai 25 nya coba cek lagi"* — engine kini menolak **ramp
bertahap**; hanya lompatan-lalu-menempel yang dilaporkan.

- **GATE STABILITAS LEVEL**: slope Theil-Sen (robust, median slope
  pasangan titik) atas seri **jendela level** × span tanggal = total
  panjatan DI DALAM jendela; panjatan ≥ `STAB_FRAC` (0,35) × Δ → seri
  masih memanjat pasca-split = **ramp bertahap** (ramp murni maupun
  ramp-lalu-stabil) → skip. Shift sejati = melonjak lalu BERTEMPEL
  (BJMHAS: panjatan jendela 97 = 8,7% dari Δ 1.119 → lolos; CUP 16:
  panjatan 41 = 57% dari Δ 71,5 → ditolak).
  Slope negatif (loncat lalu melandai) tetap shift — yang ditolak
  hanya masih-naik.
- Konstanta `STAB_FRAC` + kwargs `stab_frac` (non-default bypass
  memo — pola kwargs lain); subtitle + legend tab 🚨 radar menyatakan
  guard "Naik BERTAHAP (ramp) ≠ shift".
- Tests §112 (4 cek): A1 kasus user CUP 16 → 0 baris · A2 ramp murni
  + ramp-lalu-stabil → 0 baris · A3 shift + noise tetap terdeteksi ·
  A4 `_theil_sen_slope` + isolasi sebab (stab_frac=99 → CUP 16
  terdeteksi lagi).

## v3.18.3 — KOLOM TAB 🚨 RADAR DISEDERHANAKAN + DEV H + PENYEBAB

User: *"bisa gak jadi lebih sederhana aja tampilan nya ... Tampilan
kolom nya menjadi gini aja: Resto · Nama Barang · Tanggal Kejadian ·
Durasi · Rasio · Deviasi — inti nya itu berisi informasi dari tanggal
berapa sih deviasi nya tuh meningkat secara stabil dibanding base
line? apa karna pengaruh IN atau gimana meningkat?"* + *"jika deviasi
meningkat di 1 hari dan trend besok nya mulai turun maka gak perlu
dijadikan analisa"* + *"perkuat analisa sesuai kebutuhan ku"* — tabel
radar 18 kolom → **8 kolom inti**, bukti tetap lengkap via hover.

- **8 kolom inti**: `✓` · `Resto` · `Nama Barang` (satuan dilipat:
  "CUP 14 (V.20) · PCS" — pasangan GR/PCS tetap 2 baris terpisah) ·
  `Tanggal Kejadian` (tgl shift — tanggal deviasi mulai naik stabil) ·
  `Durasi` (hari di level baru) · `Rasio` (×N, heat ×2/×4/×8) ·
  `Deviasi` (**|dev| TANGGAL H — nilai terkini, BUKAN akumulasi**;
  kolom baru engine `dev_h` + `dev_h_tgl` — jawaban pertanyaan user
  "ini deviasi di tanggal kolom H kan? atau di tanggal H bukan
  akumulasi deviasi ya") · `Penyebab` (pertanyaan inti "apa karna
  pengaruh IN atau gimana meningkat?").
- **Penyebab 3 keadaan + warna baris**: `Dipicu IN 1.000 tgl 23`
  (hijau `cocok_in` — Δ ≈ kiriman sistem) · `IN 300 tgl 21 ≠ Δ 1.100`
  (amber `in_sebagian` — kiriman ada tapi tak menjelaskan seluruh
  lompatan) · `Tanpa kiriman IN` (merah `tanpa_kiriman` — naik tanpa
  sebab sistem).
- **Tooltip hover = analisa lengkap** (perkuat analisa tanpa
  menambah kolom): seluruh bukti eks-kolom — baseline (n hari) →
  level baru, Deviasi H (tgl H), Rasio · Δ · z, IN sistem (% dari Δ)
  ± Nomor IT/RI & PO, BM rekap, est nominal (Δ × harga) — via
  `CellTooltip` (pola kolom CEK tab 📦/🧩); `_tooltip_text` pure
  di worker thread.
- **Guard spike (permintaan eksplisit user)**: naik 1 hari lalu
  besoknya turun TIDAK dianalisa — engine `MIN_DURASI=2` hari
  BENAR-BENAR di level baru (bukan ukuran jendela) sudah melayani
  ini sejak v3.18.0; legenda/subtitle kini menyatakannya eksplisit.
- Subtitle + legenda dirombak ke narasi inti ("dari tanggal berapa
  naik stabil & apa dipicu IN"); sort default Rasio ↓; ⧩ filter ·
  sort · Ctrl+F · ⤢ · double-click popup Detail Deviasi · klik-kanan
  salin + deep-link Deviasi GR — tak berubah; kolom ✓ Follow Up
  (v3.18.2) tak tersentuh.

### Verifikasi
- §111 (4 cek): A1 engine `dev_h` kasus user 1.390 tgl 25 (bukan Δ
  1.119 / level-median 1.343) · B1 Penyebab 3 keadaan + warna baris ·
  B2 tooltip analisa lengkap (baseline/level/Deviasi H/89% dari Δ/
  IT-RI/PO/BM) + `CellTooltip` terpasang · B3 skema 8 kolom inti +
  12 eks-kolom hilang dari tabel.
- §108-B1/B3 disesuaikan skema baru (Nama Barang · PCS, Tanggal
  Kejadian, Deviasi 1.390, sort Deviasi).
- Suite UI ALL PASS + mock ALL PASS + ruff ≤ baseline + py_compile.

## v3.18.2 — INTEGRASI FOLLOW UP DI TAB 🚨 RADAR ANOMALI

User (item 3 permintaan bertahap): *"Integrasi Follow Up"* — pasangan
shift bisa didaftarkan KE daftar ☑ langsung dari radar.

- **Kolom ✓ AWAL** tabel radar — klik sel ✓ = daftarkan pasangan shift
  (asal `'RADAR'`; snapshot so/sistem/deviasi + so_m2..so_p2 per tanggal
  H dari frame — `_pair_series_maps` helper pure; fp STABIL cek `""` —
  pola snap deviasi_view).
- **☑ LEVEL PASANGAN** (mirror v3.12.3 deviasi_view): entri lama
  GR/PCS/IMPOR ber-pasangan+satuan-sama ikut menandai baris radar
  (isolasi GR↔PCS tetap); `_pair_key_index`/`_pair_matched_keys` kunci
  kanonik `norm_nama_*` × satuan upper.
- **Uncek DIKONFIRMASI** (messagebox.askyesno — jaga-jaga klik tak
  sengaja; opt-out `view.confirm_unfollow = False`; uncek menyapu SEMUA
  entri pasangan-sama).
- **Listener FollowUpStore** → `_refresh_check_cells`: sel ✓ radar
  sinkron saat toggle dari tab mana pun (tanpa re-render penuh).
- Legenda chip ✓ (pola tab 📦/🧩); ⧩ filter mengecualikan kolom ✓
  (ikon-only tanpa affordance).

### Verifikasi
- §110 (6 cek): A1 `_pair_series_maps` per (kb,kr,satn)×3 JENIS · B1 ☑
  dari entri asal GR (fp beda asal — level pasangan) + snapshot RADAR ·
  B2 tambah entri asal RADAR · B3 uncek ber-konfirmasi + sapu semua
  entri pasangan · B4 listener store sinkron sel tanpa re-render · B5
  chip legenda ✓ · C1 wiring app shared store.
- Suite ALL PASS + mock ALL PASS + ruff 193 < baseline + py_compile.

## v3.18.1 — LABEL CEK "Shift Deviasi" DI TAB DEVIASI GR/PCS

User (item 2 permintaan bertahap): *"Kolom penanda di tab Deviasi GR/PCS"* —
pasangan ber-anomali shift kini berlabel LANGSUNG di tempat audit manual
(tanpa perlu buka tab 🚨 Radar Anomali).

- **Kondisi np.select ke-11** (setelah "Naik Drastis", sebelum "ACR to
  BOM"): prioritas = anomali STRUKTUR dokumen > pola numerik SO per-hari >
  **pergeseran SERI DEVIASI lintas tanggal** > pembanding BOM. Engine
  deteksi SAMA dgn tab 🚨 Radar (`anomali_shift.detect_shift_anomalies`)
  + **MEMO single-entry (df, H)** — GR + PCS + radar BERBAGI satu hasil:
  deteksi berat (groupby + scan per pasangan) cukup SEKALI per run;
  identitas objek `is` (bukan id() — tak bisa reuse-GC); kwargs
  non-default bypass memo. Kunci lookup KANONIK 3-tuple (kb, kr, satuan
  upper — mirror com_gap_map v3.13.0; drift ejaan tetap cocok).
- **Segmen detail** teks CEK — `shift_segment_text(rec, _fmt_num)`,
  narasi IDENTIK tab radar: "Level ×6,0 tgl 23 (224 → 1.343 · 3 hari ·
  cocok IN 1.000)" — disisip TEPAT setelah label utama (sebelum Potensi
  PO / COM / Beda-Resto / analisa-lalu).
- `_CEK_CHECK_LABELS` 12 → **13 label** (footer 'CEK n' + filter
  kanonik otomatis mengenali); tag baris `cek_shift` FUCHSIA #c026d3
  (kontras seluruh tag cek_* lain) + chip legenda; docstring modul
  diperbarui (urutan label + bar deskripsi).
- Kegagalan engine → segmen kosong (pola potensi_po_map/com_gap_map —
  fitur pelengkap ≠ tabel gagal).

### Verifikasi
- §109 (5 cek): A1 13 label + urutan prioritas · B1 CEK PCS kasus user
  = "Shift Deviasi · Level ×6,0 tgl 23 (224 → 1.343 · 3 hari · cocok IN
  1.000)" · B2 tag warna baris + configure · B3 chip legenda · C1 memo
  single-entry terisi jalur pivot (df, h=25).
- Suite ALL PASS + mock ALL PASS + ruff ≤ baseline + py_compile semua.

## v3.18.0 — TAB 🚨 RADAR ANOMALI + ENGINE DETEKSI SHIFT DEVIASI

User (popup Detail Deviasi BJMHAS · CUP 14 (V.20) PCS): *"deviasi 2-22
stabil di kisaran 200-300 pcs, tgl 23 tiba-tiba naik 1200 pcs, tgl 24-25
konstan naiknya 1200. Mau tangkap anomali kayak gini ada ide gak?"* —
lompakan LEVEL yang BERTAHAN: baris 10.% Growth Deviasi menangkap tgl 23
(+282%) tapi tgl 24-25 "tenang" lagi (+3-4%) padahal level baru menempel;
label CEK Naik/Turun Drastis menilai SO (stok), bukan seri deviasi.

### (1) ENGINE — `src/ui/anomali_shift.py` (baru, murni pandas)
- **Median dua-jendela per pasangan × satuan** atas seri |3.DEVIASI| 1..H:
  split kandidat t → baseline = median nilai pra-t, level = median pasca-t;
  **shift naik** bila level ≥ ×2,0 baseline (`RATIO_CUT`) & Δ > 0 — split
  terpilih = perbedaan median TERBESAR.
- **Refinement tarik-balik**: median-split menyerap hari lompatan
  PERTAMA (median tahan 1 outlier — kasus user: split mentah jatuh tgl 24
  padahal lompatan tgl 23) → split ditarik mundur selama hari terakhir
  baseline ≥ baseline + ½Δ; baseline asli < minimum → skip.
- **Guard**: ≥5 hari baseline (`MIN_BASELINE`) · **durasi = hari yang
  BENAR-BENAR di level baru** (nilai ≥ baseline + ½Δ; ≥2 hari — spike
  1 hari insidental BUKAN pergeseran, tidak dilaporkan; jendela berisi
  hari level-lama tidak dihitung) · pemulihan (level mengecil) tidak
  dilaporkan (kabar BAIK, bukan anomali) · median baseline ≥ 1,0 (rasio
  tak bermakna dekat nol) · rekaman terakhir ≥ H−3 (pasangan berhenti
  direkam jauh sebelum H = alarm basi).
- **Statistik**: z robust = Δ ÷ 1,4826×MAD (MAD 0 → ∞ — baseline datar
  sempurna); SEMUA ambang konstanta modul (tunable).
- **Hint kiriman**: IN sistem (4.IN) tgl shift ±1 ≈ Δ (±35% →
  `in_match`) — pola cut-off (persis kelas engine audit Rekap Selisih
  IN); BM rekap (5.BARANG MASUK) + Nomor (IT/RI) + Nomor PO dibawa untuk
  drill-down bukti. Kunci pasangan KANONIK `norm_nama_barang_key ×
  norm_nama_resto_key × SATUAN upper` (konvensi v3.11.59 — drift ejaan
  tetap cocok; GR & PCS = baris terpisah).
- `shift_segment_text(rec, fmt_num)` — narasi seragam
  "Level ×6,0 tgl 23 (224 → 1.343 · 3 hari · cocok IN 1.000)".

### (2) TAB 🚨 Radar Anomali — `src/ui/anomali_radar_view.py` (baru)
- **SATU tabel GR+PCS** (user: *"jadi 1 aja GR dan PCS sekaligus"* —
  kolom Satuan tampil): Resto · Nama Barang · Satuan · Tgl Shift ·
  Durasi · Baseline · Level Kini · **Rasio** (heat sel 3 bucket ×2/×4/×8
  — jalur apply_cell_tag Tk 9) · Δ Deviasi · Z · Kecocokan IN · IN Tgl ·
  Nomor (IT/RI) · Nomor PO · BM/BM Tgl · **Est. Nominal** (Δ × harga
  41.09 satuan-aware — `lookup_harga_pair`, format Rp).
- Interaksi: **double-click = popup Detail Deviasi** pasangan itu (bukti
  per tanggal — `show_deviasi_popup`, in_detail + saldo sistem +
  mode parity tab 📦/🧩) · klik-kanan = salin sel/baris TSV + **"Buka di
  Deviasi GR"** (deep-link `focus_pair`) · ⧩ filter header semua kolom ·
  sort kolom numeric-aware · Ctrl+F · ⤢ perbesar.
- H mengikuti `SharedTanggalH` (refresh saat H berubah); deteksi di
  worker thread (`run_async`) — compute murni; legenda menjelaskan
  metode + ambang; status footer "N pasangan shift aktif · terbesar
  ×N (Barang — Resto) · H=n · GR+PCS".
- **Empty state jujur**: "belum ada anomali ≠ error" (normal / baseline
  kurang / awal bulan) + CTA ke tab Proses; frame kosong → "Belum ada
  data".
- **app.py wiring**: tab ke-6 (setelah 🧩 Deviasi PCS — kelompok
  "Pemeriksaan & Rekonsiliasi"; Rincian PO menjadi #10 — tetap
  terjangkau Ctrl+Tab/klik) + `_tab_views` (lazy refresh) + hint
  StatusBar + **badge judul tab "🚨 Radar Anomali (N)"** (`_update_
  radar_badge`, pola badge Follow Up) + tombol deep-link Panel
  Ringkasan + fan-out `_load_view` di `_on_pipeline_done` (isolasi error
  per-view).

### Verifikasi
- Repro engine kasus user: tgl_shift 23 (bukan 24 — refinement) · durasi
  3 · baseline 21 hari · rasio ×6,0 · Δ 1.119 · in_match True (IN 1.000)
  + RI/PO + BM 1.000; guard: spike-1-hari 0 baris · pemulihan 0 ·
  baseline 4-hari 0 · pasangan basi 0 · frame kosong aman · GR+PCS 2
  baris terpisah.
- Suite §108 (10 cek): A1-A5 engine + B1-B4 GUI (render 1 baris, Rasio
  "×6,0", badge callback, sort, heat sel ras_2, empty state) + C1
  wiring app (index tab 5, _tab_views, hint, badge method).
- Asersi era lama di-update: "9 tab" → 10 (main §1 + §81a grup 4 tab
  Pemeriksaan).
- `ruff check .` = 199 (baseline, 0 isu baru) + `py_compile` semua.
- Baseline suite pra-perubahan: ALL PASS — perubahan tidak mengubah
  perilaku 9 tab lain.

## v3.17.3 — OPTIMASI P1: CACHE nilai combo pivot (berbasis bukti benchmark)

User: master task P1 — *"Jangan mengoptimasi kode berdasarkan tebakan. Ukur
dahulu, temukan bottleneck, lalu optimasi."*

### Bukti pengukuran (cProfile 900k baris, sandbox 2 CPU/4GB, Xvfb)
- Render pivot 7,5s: **`_repopulate_filter_combos` = 3,7s (~50%)** —
  `_combo_offered_values` menghitung ULANG normalisasi string 2,7jt lambda
  + groupby 900k baris tiap render, di MAIN THREAD (event loop maxgap
  4,2s).
- Bottleneck: pekerjaan redundan — render ulang dengan state filter
  SAMA menghitung daftar combo identik lagi dari awal.

### Perubahan (minimal — 1 fungsi + 2 baris reset)
- `pivot_view.py` `_combo_offered_values(dim)`: cache per
  **(dim, seluruh-state-filter)** — key mencakup dim, name_selected,
  resto/source/kategori var, entry tanggal start/end, pivot_mode,
  hide_empty + **identitas objek data via strong-ref per entry** (data
  diganti `load_data` → otomatis miss; id() tak bisa reuse GC selama
  cache hidup). Batas 32 entri (anti pertumbuhan tak terbatas). Jalur
  komputasi ASLI tidak diubah satu baris pun — cache murni memoization.
- Nol perubahan hasil analisis / struktur kolom / urutan / format.

### Verifikasi
1. **Kesetaraan hasil**: 8 kasus (mode tanggal×resto × dim resto/source
   × filter barang × hide-off) — output `IDENTIK` vs implementasi lama
   (baseline disnapshot sebelum edit).
2. **Regresi penuh**: suite UI **1704 PASS / 0 FAIL** · mock ALL PASS ·
   ruff 0.17.1 = 199 ≤ 201 · py_compile OK.
3. **Benchmark ulang 900k baris** (dataset sintetis `make_big_append1`):
   - render ulang state sama: **5,10s → 0,94s (−82%)**
   - pulang-pergi mode resto→tanggal→resto: render #3 **0,98s** (dulu
     menghitung ulang penuh 5,1s)
   - render pertama state baru: tetap 5,1s (miss natural — tak bisa
     dihindari tanpa mengubah semantik)
   - entries cache ≈ 4 (kecil); `load_data` data baru → cache reset OK.
4. Popup/judul/export/semua jalur lain tak tersentuh (diff hanya
   `_combo_offered_values` + reset cache).


## v3.17.2 — CI REPAIR + SISTEM BENCHMARK PIPELINE & VIEWS (P0/P1)

User: *"push ke git hub bertahap ya ke repo stock monitoring dan validasi
ya setiap prompt agent ai berikut"* (master task: perbaiki Ruff & pulihkan
CI, rilis ulang EXE, benchmark pipeline + peak RAM, lalu optimasi
berbasis bukti).

### 1. CI repair — ruff 202 → 199 (commit bd5dd03; run GHA 46102794929)
- **Diagnosis**: run 46096669135 (v3.17.1) FAILURE — ruff **202 > baseline
  201**. Diff rule-level antar v3.16.1 (=199, run 45291781533 hijau),
  v3.17.0 (=202, run 45980151062 gagal), v3.17.1 (=202): **3 temuan NET
  baru** era v3.17.x, semua kosmetik — (a) `pivot_view.py` I001
  (alignment 10→2 spasi komentar `import numpy`), (b) `test_ui_redesign.py`
  §107 I001 (urutan + separator grup import lokal openpyxl/src), (c)
  `test_ui_redesign.py:1018` RUF100 (directive `# noqa: F401` pada
  import-probe `pareto_view` terbukti tak pernah terpakai → dihapus).
- **Perbaikan minimal**: baseline TIDAK dinaikkan (tetap 201), tanpa rule
  di-disable, tanpa noqa baru. Ruff = **199** (paritas v3.16.1).
- **Gerbang hijau penuh** (run 46102794929): ruff ≤201 ✓ · py_compile ✓ ·
  config.json ✓ · suite UI ✓ · mock ✓ · smoke 2 entry ✓.

### 2. Sistem benchmark P1 — folder `benchmarks/` (BARU)
- **`synth_data.py`** — generator dataset SINTETIS deterministik yang
  meniru skema export Accurate (16 folder + REKAP MENTAH per resto,
  22.05/32.24 berjalan+lalu/42.15/42.05/42.17/41.09/konversi/DBS/PO/9901
  + config.json) — nama barang/resto generik (`BRG SYN 0001 (V.20)`,
  `RS01A`), TANPA data bisnis operasional; + `make_big_append1()`
  frame append1-like in-memory (skala baris parametrik).
- **`benchmark_pipeline.py`** — pipeline end-to-end per-TAHAP (7 tahap
  mirror urutan `run_pipeline`: config → append1 → rincian PO → maps →
  audit penuh → audit bulan-ini → harga 41.09); skenario cache
  cold/warm/refresh-one/refresh-all dalam satu proses (pipeline PENUH
  dijalankan ulang — hit/miss dari `read_cache_stats`, bukan replay);
  **psutil RSS level-OS** (sampler 50ms → peak; snapshot per tahap);
  fingerprint kesetaraan hasil antar skenario (cache tidak boleh
  mengubah hasil analisis); output JSON `benchmarks/results/`.
- **`benchmark_views.py`** — pivot compute (resto/tanggal) + render +
  filter 25% + reset + export Excel; deviasi GR compute+render; sort
  kolom (`sort_tree_by_column`); nominal headless
  (`nominal_common`); event-loop maxgap (`root.update()` — proxy
  responsivitas UI). Popup detail & jendela fullscreen tabel tidak
  diukur (butuh interaksi seleksi baris — keterbatasan dijelaskan di
  AUDIT_PERFORMANCE_REPORT.md).
- **`benchmark_report.py`** — rapikan JSON hasil → tabel markdown.
- `psutil` = tooling benchmark SAJA — `requirements.txt` TIDAK berubah
  (bukan dependency runtime app). Ruff folder benchmarks = 0 temuan
  tambahan (total repo tetap 199).

### 3. Verifikasi
- ruff 0.17.1 = **199** (≤ 201) · py_compile semua ✓ · config.json ✓ ·
  suite UI 1704 PASS / 0 FAIL (paritas baseline v3.17.1) · mock ALL
  PASS · smoke 2 entry exit-124 tanpa crash.log.
- Hasil benchmark awal (dataset sintetis ~100k baris Append1):
  pipeline cold 1,94s → warm 1,36s; cache 58 file (58 hit / 0 miss
  warm); peak RSS ~185MB; fingerprint cold==warm. Hasil skala penuh
  (100k/300k/600k/900k) + laporan AUDIT_PERFORMANCE_REPORT.md menyusul
  pada commit tersendiri.


## v3.17.1 — GROWTH DEVIASI RUMUS ABSOLUT PENUH + HEATMAP PER-SEL

User: *"Kalau deviasinya di-absolutekan dulu baru dihitung growth-nya,
perhitungan Anda hampir semuanya sudah benar—hanya ada kesalahan tanda
(+/-) pada Kolom 2, 5, 7, 10, 11, 13, dan 15. Jika menggunakan rumus
absolut penuh: Growth = (|Dev_sekarang| − |Dev_sebelumnya|) /
|Dev_sebelumnya| × 100%"* + *"cek dan validasi ya ... fitur baru
10.growth deviasi ada salah dan kasih heat map dong bisa gak growth
deviasi nya"*.

### 1. Fix rumus — ABSOLUT PENUH (numerator & pembagi)
- **Sebelumnya (v3.17.0)**: `(Dev(t) − Dev(t−1)) ÷ |Dev(t−1)| × 100` —
  hanya pembagi yang di-absolut; numerator dari data asli ber-tanda →
  TANDA TERBALIK saat deviasi berpindah sisi minus↔plus (kolom 2/5/7/
  10/11/13/15 pada tabel validasi user; kasus nyata: −41.447 → +3.044,5
  dihitung `+107,3%` padahal magnitudo TURUN).
- **Sekarang**: **`(|Dev(t)| − |Dev(t−1)|) ÷ |Dev(t−1)| × 100`** —
  KEDUA operand di-ABSOLUT; arah murni dari MAGNITUDO deviasi (|Dev|
  naik → plus "deviasi membesar"; |Dev| turun → minus "deviasi
  mengecil"). Kolom 2 kasus user kini `-92,7%` (magnitudo 41.447 →
  3.044,5 = turun) — seluruh 14 kolom tabel validasi user cocok.
- Semantik sel lain TAK berubah: kolom pertama & pembagi-0-nonzero →
  kosong; kedua 0 → `0,0%`; kolom pertama rentang tetap dihitung dari
  matrix PENUH pra-rentang (mirror COM FIX 6c-01).

### 2. Heatmap per-sel baris `10.% Growth Deviasi` (user: "kasih heat
map dong bisa gak growth deviasi nya")
- **Tag bg PER-CELL** (jalur `apply_cell_tag` Tk 9 native / overlay
  Label Tk 8.6 — persis pola `neg_cell` v3.9.2) — 8 bucket:
  - growth **+** (deviasi MEMBESAR = makin menyimpang) → keluarga
    **MERAH** `hm_pos_1..4` (`#FFEBEE` → `#FFCDD2` → `#EF9A9A` →
    `#E57373`);
  - growth **−** (deviasi MENGECIL = mendingin) → keluarga **HIJAU**
    `hm_neg_1..4` (`#E8F5E9` → `#C8E6C9` → `#A5D6A7` → `#81C784`);
  - intensitas bucket magnitudo: `<5%` / `5..25%` / `25..100%` /
    `≥100%` (makin pekat = makin besar perubahan);
  - sel `0,0%` / KOSONG (kolom pertama & pembagi-0) TANPA heat →
    jatuh ke bg pastel teal baris METRIC_BG.
- **Minus growth TIDAK lagi dimerahkan per-cell**: semantik sign kini
  dibawa HEATMAP bg + tanda ± tetap terbaca di teks sel (font merah di
  atas heat HIJAU = tabrakan warna); baris metric LAIN tetap minus
  merah per-cell seperti biasa. Tag heat hanya mengeset `background`
  → KOEXIST dgn tag fg lain di sel sama (pola CellColorOverlay/Tk 9).
- **Legenda** +2 chip: "Growth merah = deviasi naik" / "hijau =
  deviasi turun".
- **Export 💾 PARITY tampilan**: sel growth kini membawa FILL heat per
  sel (bucket sama `_growth_heat_tag`); font minus growth TIDAK merah
  lagi; catatan legenda export di-update (rumus absolut penuh + heat).
- **Implementasi** (`src/ui/pivot_view.py`): konstanta
  `GROWTH_HEAT_EDGES`/`GROWTH_HEAT_BG`; helper `_growth_heat_tag(val)`;
  `_compute_payload` mengumpulkan `heat_cells` per payload (baris
  growth dikecualikan dari `red_cells`); payload key `heat_cells`;
  `render_done`/clone ⛶ `cells_setup` memasang setiap bucket-tag;
  `_setup_tags` mendaftar 8 tag bg. `src/ui/export_sheets.py`: fill
  heat + font + note.

### 3. Verifikasi
- Tests §107 di-update/ditambah (rumus absolut penuh; kasus nyata
  kolom user −92,7%; 16 kasus bucket `_growth_heat_tag`; GUI BRG MIN
  −20/−100; heat per-sel native Tk 9 `tag cell has` hm_pos_3/hm_neg_3/
  hm_neg_2/hm_neg_4; payload `heat_cells`; export fill `FFA5D6A7` +
  font bukan CC0000) — semuanya PASS.

## v3.17.0 — ROW 10.% GROWTH DEVIASI (PIVOT) + HAPUS TAB ANALISA KRONIS + HAPUS STRIP BARANG×RESTO

User: *"bisa gak di bagian tab pivot tabel ada row baru yaitu 10.% Growth
Deviasi. Datanya diambil dari row 3.Deviasi. Jadi row baru itu untuk tau
berapa persen kenaikan deviasi per tanggal nya. Tapi sebelum itu data
row 3.deviasi di absolute dulu dan persen yang ditampilkan di row baru
data asli tanpa absolute"* + *"hapus aja tab analisa kronis dan dead
code nya hapus"* + *"bagian selisih terbanyak barang x resto hapus aja
dan dead code nya hapus juga"*.

### 1. Row baru `10.% Growth Deviasi` — tab 🧮 Pivot Table (mode 📅 Tanggal)
- **Sebelumnya**: baris pivot per barang = 9 metric (1.SO · 2.SALDO
  AKHIR · 3.DEVIASI · 4.IN · 5.BARANG MASUK · 6.PEMAKAIAN (COM) ·
  7.Selisih IN · 8.BARANG KELUAR · 9.ACR) — kenaikan deviasi antar
  tanggal harus dibanding manual per kolom.
- **Sekarang**: baris ke-10 **`10.% Growth Deviasi`** (posisi TEPAT
  setelah `9.ACR`, urutan `METRICS`): persen kenaikan/penurunan deviasi
  per tanggal vs kolom tanggal sebelumnya.
- **Rumus (persis permintaan user)**: `(Dev(t) − Dev(t−1)) ÷ |Dev(t−1)| × 100`
  — pembagi `Dev(t−1)` **di-ABSOLUT dulu** (baseline minus tak
  membalik arah); **persen yang ditampilkan dari DATA ASLI tanpa
  absolut** (selisih ber-tanda menentukan kenaikan vs penurunan).
  Konvensi identik `nominal_common.hitung_persen_kenaikan`
  `(H−L)/|L|×100` (tab 💰 sejak v3.9.63). Contoh: deviasi −50 → −40 →
  `+20%` (KENAIKAN — data asli naik), bukan tanda terbalik.
- **Hanya mode 📅 Tanggal** (metric harian urutan kolom tanggal — pola
  `6.PEMAKAIAN (COM)`; mode 🏪 resto tak punya urutan kronologis antar
  kolom — baris tak dirender).
- **Semantik sel**: kolom PERTAMA rentang → kosong (tak ada t−1 —
  kecuali Dev(t−1) tersedia di matrix PENUH pra-rentang, mirror COM
  FIX 6c-01: rentang 3..4 dgn data 1..4 → growth kolom 3 dihitung dari
  Dev(2)); pembagi 0 dgn nilai ≠ 0 → kosong (kenaikan tak terhingga);
  kedua 0 → `0,0%` (tak berubah); sel tanpa baris 3.DEVIASI ≡ 0
  (semantik tampilan baris 3.DEVIASI matrix).
- **Format sel**: `'+12,5%'` / `'-8,3%'` / `'0,0%'` (desimal koma
  Indonesia, gaya tanda ± — konvensi `fmt_pct_cell`; BEDA format kurung
  `'(1.234)'` baris metric kuantitas — baris persen); **minus MERAH
  per-cell** (jalur `red_cells` v < 0 yang sama — Tk 9).
- **Warna baris**: pastel teal `#E8F6F3` (METRIC_BG).
- **Double-click baris growth** → drill-down popup baris SUMBER
  `3.DEVIASI` (data growth diambil dari sana).
- **Export 💾 sesuai tampilan**: row otomatis ikut `rows_data`;
  number format `'+0.0"%";-0.0"%";0.0"%"'` (literal `%`, tanda ±,
  1 desimal — mirror sel UI); minus tetap font merah per-cell; `0,0%`
  TETAP tampil (trick font-putih "nol tak terlihat" hanya utk metric
  non-persen); legenda export diperluas (pembagi |Dev(t−1)|, kolom
  pertama kosong).
- **Implementasi** (`src/ui/pivot_view.py`):
  - `METRICS` + `"10.% Growth Deviasi"`; `METRIC_BG` + pastel.
  - `_compute_growth(pivot, item, tanggals)` — engine murni (Series
    per tanggal; KeyError baris 3.DEVIASI → NaN semua).
  - `_format_pct(val)` — formatter persen ('' utk None/NaN/inf).
  - `_compute_payload`: branch metric (mirror branch COM) —
    `growth_full` dari `pivot_full` pra-rentang + fallback jalur
    rentang; eksklusi mode resto (`metrics` filter); formatter per-row.
  - `_metric_tag` sanitasi `'%'` tambahan (iid/tag Tk aman).
  - numpy import utk `np.isinf`.
- **Tabel utama/export/tab lain tak tersentuh** — murni baris tambahan
  di tab Pivot; sheet PIVOT export workbook penuh tak berubah (JENIS
  "10." tak ada di data mentah — sama seperti 6.PEMAKAIAN (COM)).

### 2. Tab "Analisa Kronis" DIHAPUS total + dead code (pola v3.12.1)
- **Sebelumnya**: anak tab ke-4 tab 💰 Nominal Deviasi (v3.11.47):
  pasangan (Resto, Barang) kronis minus (`Frek Minus` ≥ threshold) +
  flag eksklusif + rekomendasi narasi; spin `KRONIS ≥` kartu pra-pipeline
  tab 🚀 Proses + tombol deep-link "💰 Nominal → Analisa Kronis" Panel
  Ringkasan.
- **Sekarang**: sub-notebook anak tab tinggal **3** — Per Resto · Tanpa
  Harga · Saldo Sistem Minus. Dibongkar total:
  - `src/ui/analisa_kronis_view.py` — FILE DIHAPUS (939 baris).
  - `nominal_resto_view.py` — param `kronis_threshold`, frame
    `_tab_kronis`, instansiasi `_kronis_view`, delegate `load_data` /
    `ensure_refreshed` / branch `_on_sub_tab_changed`,
    `open_kronis_subtab()` / `set_kronis_threshold()`.
  - `app.py` — import `load/save_kronis_threshold`, `self._kronis_threshold`,
    `_open_kronis_subtab()`, spin `KRONIS ≥` kartu pra-pipeline
    (+ `_on_pre_kronis_change` + branch focusout + tuple
    `_flush_prepipeline_card`), tombol deep-link Panel Ringkasan, arg
    `kronis_threshold` konstruksi NominalRestoView, hint tab.
  - `deviasi_view.py` — `load_kronis_threshold()` /
    `save_kronis_threshold()` (persist settings.json).
  - `nominal_common.py` — `hitung_saldo_minus_kronis()` (140+ baris);
    kolom **`Frek Minus`** di `hitung_saldo_minus_pairs` (konsumen
    tunggal — `MINUS_COLUMNS` saldo_minus_view tak pernah
    menampilkannya); param **`semua_sumber`** (jalur frame penuh
    pra-filter sumber utk flag Eksklusif) — filter Source Kiriman kini
    SELALU diterapkan.
- **Anak tab "Saldo Sistem Minus" TAK berubah** (output
  `hitung_saldo_minus_pairs` kolom yang dipakai view identik; sort /
  zebra / PO 3243 / tooltip utuh) — hanya kolom data internal yang tak
  pernah tampil itu ikut dibersihkan.

### 3. Strip "SELISIH TERBANYAK — BARANG × RESTO" DIHAPUS total + dead code
- **Sebelumnya** (v3.11.8): satu baris chip di tab 📤 Rekap Selisih IN —
  maks 3 pasangan barang×resto teratas per Σ|Selisih IN| + "+N
  lainnya"; klik chip = toggle filter ⧩ Nama Barang.
- **Sekarang**: strip lenyap. Dibongkar (`in_selisih_view.py`): zona
  `_barang_zone` + `_barang_zone_active`, `_render_barang_scores()`,
  `_on_barang_row_click()`, blok worker `barang_scores` (+ snapshot
  `f_ctx` pra-⧩), key payload `"barang_scores"` (dua return), entri
  `TableExpander` + `_apply_view_mode`.
- **Papan "Beri Skor per resto" (SKOR RESTO v3.9.55) TETAP ADA** — fitur
  BERBEDA (leaderboard resto; resto "KRONIS" di test §68 = nama resto
  fiktif fitur itu, tak terkait).

### 4. Test
- §75: asersi sub-notebook 4 → **3 anak tab** (+ `not hasattr
  _kronis_view`).
- §93: sub-blok (F) strip barang×resto DIHAPUS (F1/F2/F3 — fixture &
  view-nya) + header diperbarui; engine `build_audit_from_app` blok
  §93-E tak tersentuh.
- 2 asersi mode-BERSIH (§11b & §94-H1): konjungsi `_barang_zone` →
  `not hasattr` (dead-code assertion).
- **§107 BARU** (13 cek): konstanta METRICS/urutan; `_format_pct` 5
  kasus; `_compute_growth` baseline-minus (+20%/−50%/NaN kolom 1);
  GUI mode tanggal — urutan tepat setelah 9.ACR, nilai +50/−50/0,0 &
  baseline minus +20/+100/0,0, merah per-cell; mode resto absen; batas
  kiri rentang (matrix penuh, mirror 6c-01); rows_data + export number
  format persen; penghapusan kronis (modul gone, anak tab 3, attr app
  gone) & strip (attr view gone, payload tanpa key).
- Baseline pra-perubahan di environment ini: **1686 PASS / 0 FAIL** +
  `test_mock.py` ALL PASS (identik HEAD v3.16.1).

## v3.16.1 — KOLOM BARANG MASUK DI POPUP TAB DEVIASI GR/PCS

User: *"Pada tab deviasi gr dan deviasi pcs pop up nya tambahain
kolom barang masuk ya"*.

### 1. Kolom "Barang Masuk" di popup double-click tab 📦 Deviasi GR & 🧩 PCS
- **Sebelumnya**: popup per-tanggal (Tanggal · SO · Saldo Akhir ·
  Deviasi · COM · ACR · Avg COM · Avg ACR · IN · Nomor · Nomor PO ·
  Keterangan PO) hanya membawa IN (Σ `4.IN` dokumen sistem IT./RI.) —
  qty `5.BARANG MASUK` (rekap resto) tak terlihat, padahal perbandingan
  IN (sistem) vs BM (rekap resto) adalah pemeriksaan utama formula
  `7.Selisih IN = BM − IN` — sudah tersedia di popup tab Pivot sejak
  v3.13.2, tetapi tidak di popup Deviasi.
- **Sekarang**: kolom **Barang Masuk** muncul di popup Deviasi GR & PCS
  (kedua tab memakai `show_deviasi_popup` yang sama), disisip tepat di
  KANAN IN — nilai IN sistem vs BM rekap resto per pasangan × tanggal
  bersebelahan, langsung terbanding (pola penempatan popup Pivot
  v3.13.2).
- **Implementasi** (`src/ui/deviasi_popup.py`):
  - `_bm_series()` — Σ NILAI `5.BARANG MASUK` per tanggal utk pasangan
    yang diklik; **SATUAN-SCOPED** persis kolom lain (mirror
    `_acr_series`: pasangan 2-satuan GR/PCS mengagregasi grup satuan
    baris yang diklik — fix 35-b; baris dobel per tanggal dijumlahkan;
    mask factorize-cache idiom `_PERF_CACHE` modul ini).
  - Tanggal tanpa baris BM → sel **KOSONG** (dibedakan dari BM terekam
    0 → `-`; di data real append1 baris BM ter-fillna 0 per tanggal
    rekap → `-` = tanpa gerakan masuk).
  - Format identik kolom numerik lain (ribuan Indonesia, 0 → `-`,
    minus dalam kurung) + minus **MERAH per-cell** ikut kolom BM
    (koreksi rekap minus langsung terlihat).
  - **Indeks baris TETAP 3 JENIS** (`2.SALDO AKHIR` · `1.SO` · `4.IN`)
    — tanggal BM-only tak memunculkan baris baru (pola kolom ACR
    v3.11.9); kolom lama tak bergeser selain sisipan baru.
  - Tabel utama, export, dan popup tab lain **tak tersentuh** — murni
    tampilan popup Deviasi GR/PCS.

### Test
- 2 asersi skema 12 → 13 kolom diselaraskan (pola rilis v3.14.1
  "selaraskan asersi ke perilaku BENAR") + **§106 baru**: nilai BM per
  tanggal (dobel-baris Σ, kosong-vs-nol, pasangan lain terfilter,
  tanggal BM-only tak memunculkan baris), satuan-scoped GR `6` ≠ PCS
  `3`, BM negatif `(5)` + minus merah per-cell GUI, kolom tree 13 di
  posisi kanan IN. Suite UI + `test_mock` ALL PASS.

## v3.16.0 — DEEP AUDIT V3: 35 PERBAIKAN TERVERIFIKASI

(user: "Deep audit lagi dan fix push to stock monitoring repo ku") —
audit menyeluruh era-v3.15 oleh 6 agen paralel (pivot+popup · rekap
selisih+engine VBA · export · pipeline core · deviasi+nominal+sub-tab ·
app-shell) atas ~49 rb baris; SETIAP temuan diverifikasi eksekusi repro
sebelum di-fix. Tag gelombang: **U** (UI sub-tab/deviasi), **M** (tab 📤
Rekap Selisih IN + engine), **P** (tab Pivot + popup), **X** (export),
**E** (pipeline engine). Struktur kolom output TIDAK berubah.

### 1. HIGH — fitur mati senyap & angka salah yang terlihat user
- **U-1/U-2/U-3 — filter ⧩ + ✕ Reset anak tab "Saldo Sistem Minus" &
  "Analisa Kronis" MATI SENYAP sejak lahirnya sub-tab**: callback
  `_on_col_filter` 1-argumen vs kontrak HeaderFilterGroup 2-argumen
  `(col, selected)` → TypeError di SETIAP apply (ikon corong menipu
  "terfilter", tabel tidak); `_reset_filter` memanggil `.clear()` yang
  tidak ada (hanya `clear_all()`) → AttributeError. Kedua sub-tab kini
  berperilaku seperti tab lain (mirror deviasi_view).
- **E-1 — pasangan barang bernama-numerik TERBELAH jadi 2 grup pivot**:
  rekap reader meng-stringify sel numerik Excel → teks `'100383.0'`
  sedangkan 42.17 membawa float `100383.0` (→ kunci `'100383'`) → SATU
  pasangan fisik, DUA kunci kanonik → saldo awal mendarat di satu grup,
  SO/BM di grup lain → `2.SALDO AKHIR`/`3.DEVIASI` salah untuk KEDUA
  pecahan. `_pair_key_base` kini mengkanonikkan string-bentuk-float-utuh
  (`'100383.0'`/`'100383.00'` → `'100383'`; desimal NYATA `'100383.5'`
  tak disentuh) — berlaku seragam di semua varian (skalar + seri).
- **M-1/M-2/M-3 — tab 📤 lookup ejaan-mentah vs kunci engine-kanonik**
  (kelas bug T-1 yang tersisa di sisi view; engine sudah kanonik sejak
  v3.14): popup "Rincian IN" KOSONG di baris yang menampilkan IN=10;
  catatan audit B1 (RI Balancing)/B2 (Nomor dobel) lenyap; kolom
  KATEGORI & Satuan `'-'` di tabel DAN export untuk pasangan drift
  ('gula  (V.20)' vs 'GULA (V.20)'). Semua kunci lookup kini kanonik
  dua sisi (idempoten) — termasuk `ri_balancing_docs`/
  `duplicated_doc_numbers` (groupby normalized → dobel ber-ejaan-drift
  dalam SATU dokumen kini terdeteksi).
- **U-12/U-13 — kolom CEK "Potensi PO belum dibuat" & "RI Balancing"
  me-miss senyap** di pasangan drifted (peta kanonik vs lookup ejaan
  perwakilan RAW append1 — sementara popup-nya SENDIRI menampilkan
  label: tabel ⊥ popup). Lookup deviasi_view kini kanonik.
- **U-14 — popup Deviasi MENGARANG angka**: `pivot_table(fill_value=0)`
  memfabrikasi Saldo Akhir=0 untuk tanggal tanpa baris saldo → semua
  baris bulan-lalu menampilkan "Deviasi" setinggi SO penutupan.
  Kini presence-check per (pasangan × tanggal) → tampil kosong
  ('tidak ada baris' ≠ 'nilai 0', mirror kolom COM/ACR); baris H
  ter-override 42.17 tetap dihitung (identik tabel utama).
- **M-4 — engine V2: catatan review baseline tgl-1 BOCOR ke baris
  NON-kandidat** (BM≠0 biasa) → spurious "PERLU REVIEW | SO penutupan
  bulan lalu terakhir tercatat pada tgl 30; baseline tgl 31 tidak
  tersedia" pada baris DEVIASI MURNI biasa + KPI `review` bengkak.
  Review kini hanya menempel pada kandidat VALID (BM=0 & IN>0) yang
  gagal verifikasi — sesuai spesifikasi port VBA.

### 2. MEDIUM — konsistensi data & ekspor
- **P-1** `pd.NA` tampil literal `<NA>` di popup NILAI/BARANG MASUK
  (guard `isinstance(float)` meloloskan Int64-nullable; fix yang sama
  sudah ada di pivot v3.11.10 tapi tak sampai ke popup).
- **P-2** ⧩ Nama Barang pivot+popup `isin` mentah vs label tampilan
  ('␣' penanda spasi-tepi, '(Kosong)') → baris yang DICENTANG justru
  terbuang (kelas bug v3.12.1 di 4 jalur on_apply) → `filter_disp_mask`.
- **P-3** barang yang satu-satunya metrik ≠ 0 = SALDO AWAL tak lagi
  DITAWARKAN ⧩/combo (barisnya pasti tersembunyi — ghost value).
- **P-4** catatan formula popup COM ("+ SO 4 BASE") difinalisasi
  SETELAH filter RESTO/SOURCE/KATEGORI (komennya sendiri sudah
  menyatakan itu tapi urutan kodenya terbalik).
- **P-5** baris resto-NaN kini match peta BM/PO (sentinel series
  `'\x00NA'` — scalar norm atas astype(str) menghasilkan 'NAN' ≠).
- **P-10** sel COM NaN (tanpa SO terekam) diekspor KOSONG, bukan 0
  palsu (parity tampilan; penanda X-2 membuat writer NaN-safe).
- **X-1/X-2** writer display NaN/±inf-safe: `_is_int` + OverflowError;
  NaN float ke openpyxl menghasilkan XML `<v></v>` INVALID (Excel
  repair-prompt) → sel kosong; ±inf sama.
- **X-3** nilai meta None → sel kosong (dulu literal 'None').
- **X-4** judul sheet di-sanitize (karakter invalid `[]:*?/\`,
  duplikat → sufiks angka eksplisit; hardening — nama kini dipakai app
  semuanya valid, output tak berubah).
- **M-5** sort kolom Tanggal mode 📈 Analisa kini KRONOLOGIS ('10'
  dulu sebelum '2'; '25•' paling awal) — parser utama tabel dipakai.
- **M-6** chip strip barang×resto memakai `filter_disp_mask` (parity
  jalur filter utama). **M-7** `_refresh` ikut swap kronologis
  `tgl_chrono_key` (restore filter dua-negatif tak lagi tabel kosong).
- **U-15** `-0.04` tak lagi tampil `(0,0)` (deviasi_view + popup —
  clamp display-only mirror L-1). **U-5** idem `_fu_pct` follow-up
  `(0,00)`.
- **U-4** export Analisa Kronis kini ATOMIK (tmp + os.replace — pola
  S-19; gagal menimpa tidak lagi merusak export lama).
- **E-4** lookup SATUAN `keep="last"` — bulan BERJALAN otoritatif saat
  pasangan ganti satuan antar-bulan (dulu PCS lalu menang atas GR baru;
  kebijakan = KATEGORI LANGKAH 5c).
- **E-2/E-3** jalur per-resto `fn_rekap_mentah` header-TOLERAN:
  'JENIS ' (trailing space) dulu KeyError yang MEMBUNUH seluruh
  pipeline; ' 5'/'5 '/'1.0' dulu dibuang senyap (data resto lenyap);
  'KATEGORI'+'KATEGORI ' ganda dulu menghasilkan kolom duplikat.
  Kanonikalisasi toleran + warning jujur (parity jalur combined).
- **E-5** `fn_9901` multi-sheet `.xlsb` — openpyxl inline tak bisa
  membaca .xlsb → except senyap memangkas ke sheet PERTAMA saja;
  kini `helpers._list_sheet_names` (calamine/pyxlsb) + double-I/O file
  dihapus.
- **E-9** baris PO tanpa nama barang tak lagi terfabrikasi KATEGORI
  (NaN→'nan'→'NAN' match master NaN di kedua sisi).

### 3. LOW — hardening, performa, kebersihan
- **P-6** parse tanggal jalur non-Apply (double-click popup, cascade,
  ⧩ value list) kini TERVERIDASI-senyap (clamp -31..31; '32'/'abc'
  dulu lolos polos → tabel ⊥ popup). **P-7** KeyError masuk except-tuple
  jalur popup pemanggil-lama. **P-8** `_busy` dipasang SEBELUM
  `_filter_state()` (messagebox rentang-terbalik bisa mem-fire refresh
  tertunda → re-entrant). **P-9** nama barang campuran int+str tak lagi
  meledakkan `sorted()` (TypeError → tab mati) + id kolom float-utuh
  ('25.0' → '25', konsisten `red_cells`).
- **P-11** `po_nomor_map`/`po_nomor_map_3243` di-CACHE per identitas
  frame (double-click pivot berulang kini gratis — pola potensi_po_map).
- **M-8/U-9** export pivot/in-selisih/nominal: file terkunci (masih
  dibuka Excel) kini pesan Indonesia actionable (helper bersama
  `export_sheets._is_file_locked_error`).
- **U-6** tie-break label minggu deterministik (seri 'WEEK 3' vs
  'MINGGU 3' tak lagi file-order dependent). **U-7** baris no-op
  dihapus. **U-8** daftar nilai ⧫ sub-tab terurut numerik
  (`_filter_value_sort_key` — '(1.000)' dulu sebelum '999').
- **E-6/E-7** peek-gagal saat scan gabungan DI-LOG (dulu lenyap senyap);
  fallback engine calamine→openpyxl me-log penyebab pertama.
- **E-8** `build_konversi_map` normalisasi barang via factorize
  (hanya nilai unik — parity IDENTIK terverifikasi probe, regex per
  baris 10⁴-10⁵ baris hilang).
- **E-10** dead code dihapus: `text_before/after_delimiter` (skalar+vec,
  0 call-site) & `_concat_valid_values` — 3 isu ruff ikut hilang.
- Kontrak pola warning §82b: `fn_9901` ditambahkan ke branch-1
  `_PIPELINE_WARN_RE` (format baru `[WARNING] fn_9901: …`).

### Verifikasi
- Suite UI `test_ui_redesign.py`: **1676 PASS, 0 FAIL** (+1 dari 1675:
  kontrak §82b-1 kini hijau).
- `test_mock.py`: ALL TESTS PASSED (via harness `run_tests.sh` exit 0).
- ruff 0.17.1 `ruff check .` = **199 ≤ 201** (baseline CI; -2 dari
  penghapusan dead code).
- Probe E2E per-fix dieksekusi: normalisasi kunci (U-13/M-1..M-3),
  leak review engine (M-4, negatif+positif kontrol), popup Deviasi
  bulan-lalu (U-14), kunci numerik E-1, header toleran E-2/E-3 (file
  .xlsx mini nyata), parity konversi E-8, NaN/inf export X-1..X-4,
  cache P-11, sentinel P-5, pd.NA P-1.

## v3.15.0 — CI HIJAU + OBSERVABILITAS PERSISTEN + PACKAGING PRO

Batch 3 permintaan (user: "Perbaiki 6 isu ruff → CI hijau lagi ·
Penulisan versi ke EXE + ikon + pembersihan README 5 titik basi ·
Berkas log + excepthook global RotatingFileHandler + crash.log
timestamp — no bug no mistakes").

### 1. CI HIJAU — 6 isu ruff baru era v3.14.x (gerbang 207 > 201)
2 run GHA terakhir (v3.14.0, v3.14.1) GAGAL di gerbang ruff —
rilis EXE otomatis terblokir. 6 isu baru (diverifikasi via diff
konkret vs commit hijau terakhir `39b1677`) di-fix minimal:
- `pivot_view` ×2 + `details_popup` — I001 import isort (import
  `export_sheets` era T-7 di posisi/kurung non-kanonik).
- `fn_audit` — UP037 anotasi tipe ber-tanda kutip.
- `in_selisih_view` — RUF012 default kelas mutan → `ClassVar`.
- `nominal_common` — FURB192 `sorted(...)[-1]` → `max(...)` (kunci
  unik karena menyertakan label — hasil identik).
Hasil: ruff 0.17.1 = **201 tepat** (gerbang ≤ 201 LOLOS); isu baru
dari kode v3.15 sendiri = 0 (diagnostics.py bersih: suppress
alih-alih blind-except, anotasi modern, import terurut).

### 2. OBSERVABILITAS PERSISTEN — `src/ui/diagnostics.py` BARU
Menutup temuan audit gap F1/F2:
- **`logs/app.log`** — `RotatingFileHandler` 2 MB × 3 backup, UTF-8,
  di `app_base_dir()/logs/` (frozen-aware: di samping .exe). Handler
  dipasang di ROOT logger + `logging.captureWarnings(True)` → record
  `logging` modul mana pun (4 modul sudah pakai `logging` tapi TANPA
  satu pun handler — record lenyap total) + warning Python ikut
  tercatat.
- **Mirror konsol UI** — `StreamToQueue` menulis BARENG ke queue UI
  dan file: jejak run pipeline utuh di disk (konsol tab 🚀 terpangkas
  3000→2000 baris tak lagi membuang bukti; app ditutup tak lagi
  menghilangkan log). Baris-utuh (buffer sampai newline), anti-rekursi
  guard thread-local (error di dalam logging → stderr → mirror tidak
  boleh memicu logging lagi).
- **Excepthook global** — `sys.excepthook` + `threading.excepthook`
  menambah jejak file SEBELUM perilaku default dirantai (perilaku
  lama tidak berubah). SystemExit/KeyboardInterrupt tanpa crash.log
  (bukan crash).
- **`report_callback_exception`** — di-override di instance root
  (tkinter merutekan callback SEMUA widget ke root — terverifikasi
  dari source Tk 9): exception handler tombol dulu hanya di-print ke
  konsol UI; kini + app.log + crash.log. Perilaku default Tkinter
  (print + `sys.last_*`) dipertahankan persis — tanpa dialog baru.
- **crash.log APPEND ber-timestamp** — dulu `write_text` MENIMPA
  (crash beruntun saling menimpa jejak); kini append per-kejadian
  dengan header `[timestamp] kind — vX.Y.Z — pid`. Launcher
  (`run_app.py`, `src/ui/__main__.py`) tetap **stdlib-murni** dengan
  writer append sendiri — jalur itu hidup justru saat modul proyek
  gagal di-import. Idempoten (suite membuat app puluhan kali —
  handler tidak dobel; base pindah → handler diganti).
- `.gitignore`: `logs/` + `crash.log` diabaikan.

### 3. PACKAGING PRO — version stamping + ikon
- **`stock-monitoring.spec`** — resource versi .exe dibaca OTOMATIS
  dari `APP_VERSION` `src/ui/app.py` (regex → `build/version_info.txt`
  VSVersionInfo; ditulis ulang tiap build — aman terhadap
  `--clean` karena spec dieksekusi setelah pembersihan). Properti
  file .exe dulu KOSONG (0.0.0.0) — user tak bisa cek versi build
  tanpa menjalankan app (akar kasus "tetap sama aja" v3.11.45).
- **Ikon** — `assets/icon.ico` multi-resolusi 16..256 px (dulu ikon
  generic PyInstaller — memperparah false-positive antivirus).
  `version=`/`icon=` hanya dipasang di Windows (EXE resource
  Windows-only; jalur dev Linux smoke-build tetap polos).
- `.gitignore` root: `!stock-monitoring-python/assets/*.png`
  (pengecualian ikon dari pola `*.png`).
- CI `py_compile`: referensi `bench_views.py` (file dihapus v3.11.54)
  dibersihkan dari daftar compileall (compileall menelan file hilang
  tanpa error — referensi basi tak terlihat).

### 4. README 5 titik basi dibersihkan (root + python)
- Versi terkini → v3.15.0 (dikunci test §78).
- "10 tab analisa" → **9** (kode: 9 tab — Laporan Versus dihapus
  v3.12.1).
- Bullet fitur "⚖ Laporan Versus" DIHAPUS dari README python
  (mendokumentasikan fitur yang tidak ada).
- Klaim "ruff baseline ≤ 18" → **≤ 201** (nilai gerbang CI aktual).
- README root: 2 file terhapus dari tabel Isi Repository
  (`01.1 CEK STOCK V2.xlsb`, `20.AGUSTUS 2026.xlsx` — sudah
  di-delete dari repo) + klaim "tanpa ketergantungan Excel/Windows"
  diluruskan + stat jumlah baris kode disegarkan.

### Verifikasi
ruff 0.17.1 = 201 EXACT · py_compile seluruh file · suite UI penuh
(Xvfb 1920×1080, Tk 9) · pipeline mock end-to-end · smoke 2 entry
tanpa crash.log.

## v3.14.1 — PERBAIKAN BUG MENYELURUH (AUDIT EKSTERNAL 45 FILE / ±48.300 BARIS)

Batch perbaikan bug hasil audit penuh repo. Setiap temuan DIVERIFIKASI
dulu (baca kode + repro/simulasi) sebelum diperbaiki; **4 temuan
terbukti false positive dan DITOLAK** (lihat akhir). Test diselaraskan
ke perilaku BENAR — termasuk 9 asersi engine pra-V2 yang catatan v3.14.0
nyatakan "gagal by design ... perlu penyesuaian test di iterasi
berikutnya" (iterasi ini).

### 1. KRITIS
- **K-1 `fn_audit` — jangkar `so_lalu_map` TERBALIK**: hari bulan lalu
  bernegatif → hari kronologis TERAKHIR = nilai numerik TERKECIL
  (31• = −31), tapi komparator `>` menyimpan hari numerik TERBESAR
  (25• = TERAWAL) → baseline tgl-1 salah jangkar: review palsu
  "baseline tgl N tidak tersedia" padahal SO penutupan ADA (entri map
  juga menimpa fallback `so_at` tgl len_lalu). Fix: `>` → `<`.
- **K-2/T-4 — kunci Bulan Lalu kini BER-SATUAN** (`nominal_common` /
  `nominal_resto_view` / `deviasi_file` / `deviasi_view`): peta lalu
  dulu ber-kunci (resto, barang) → barang dua-satuan (GR+PCS)
  menjumlahkan nominal lalu 2× di TOTAL "Nominal Deviasi Bulan Lalu"
  + baris satuan kedua hilang di dedup parse file (kolom
  "Dev. Bulan Lalu" tab 📦/🧩 menampilkan qty satuan yang salah).
  Kini kunci (resto, barang, satuan) + **FALLBACK drift-satuan**:
  file tanpa kolom Satuan / rename unit antar bulan (KG↔GR) tetap
  match via kunci (resto, barang) HANYA bila file punya persis SATU
  satuan utk pasangan itu (multi-satuan = ambigu → kunci eksak wajib
  mengenai) — paritas perilaku lama utk pasangan satu-satuan.

### 2. TINGGI
- **T-1 `fn_audit` — kunci merge DINORMALISASI** (norm_nama_resto/
  barang_key_series di `_agg_sum` sebelum groupby/merge): drift
  case/whitespace ejaan antara file rekap mentah (SO/BM) dan detail
  IN (42.05/32.24/99.01) bikin merge miss senyap → baris pasangan
  ±deviasi palsu.
- **T-2 `deviasi_view`/`deviasi_popup` — sentinel satuan `""` ≠ None**:
  baris IN-only tanpa SATUAN membuka popup kosong. Fix: `satuan or
  None` + normalisasi di pintu popup.
- **T-3 `deviasi_view` — fallback tanpa "2.SALDO AKHIR"**: dulu pakai
  saldo t=1 mentah (mengabaikan IN/OUT/BK setelah t=1); kini
  saldo_t1 + Σ(IN−OUT−BK) t=2..H — konsisten rumus utama.
- **T-5 `nominal_common` — override 42.17 batal senyap** saat TIDAK
  ada pasangan yang merekam saldo di hari H (kolom H absen pivot):
  guard `h in pivot.columns` dibuang; kolom H kosong = tak ada saldo
  terekam (bukan alasan melewati override).
- **T-6 `po_keterangan` — jangkar jendela verifikasi PO**: `.max()`
  pada hari negatif mengambil hari TERAWAL; harusnya `.min()` = hari
  TERAKHIR → label "Potensi PO" meleset beberapa hari.
- **T-7 `pivot_view`/`details_popup` — rentang tanggal KRONOLOGIS**:
  `between(-25, 31)` numerik membuang hari 26•..31• (urutan numerik
  blok negatif = kronologis TERBALIK). Kini `tgl_range_mask`
  chrono-aware di semua situs (`_compute_payload`/`_filter_state`/
  `_name_values`/`_cascade_frame`/details_popup) + default/reset
  **-25** (jendela audit 25•..31• + 1..31 utuh); swap & fallback ikut
  kronologis; guard matrix COM 6c-01 kini chrono-aware.

### 3. SEDANG
- `fn_4205`: mode "berjalan" kini membuang baris NA-resto (paritas
  mode "lalu"/fn_3224/fn_9901 — dulu lolos → pasangan hantu di pivot
  append1).
- `konversi_satuan`: rasio kolom #Sat. Terkecil (42.05, otoritatif)
  tak lagi tertimpa inferensi rasio==1 dari 32.24 (dua-tahap: kolom
  dulu, inferensi utk barang tanpa kolom).
- `fn_rekap_mentah`: parser header hari tahan mangling duplikat
  '5.1' MAUPUN '5_1' (jalur calamine) — resolusi hari ganda hidup
  kembali.
- `fn_9901`: tripwire skema sheet non-9901 + dedup LINTAS sumber di
  level output (salinan file dgn skema drift tak lagi menduplikasi
  baris IN; dedup dalam-folder lama utuh).
- `fn_4109`: "harga terbaru" kini per PERIODE (metadata "Dari … s/d
  …" → fallback nama file period-aware), bukan urutan alfabetis;
  penghapusan baris total kini exact-match ("Total Nama Barang"/
  "Total Kategori Barang") — barang sungguhan berawalan "Total"
  selamat.
- `nominal_common`: label minggu deterministik (sort eksplisit —
  dulu `max()` polos tergantung urutan baris file); indikator Saldo
  Minus/Kronis per-satuan (dulu GR+PCS dijumlah); flag "Eksklusif"
  dihitung dari data PRA-filter sumber.
- `pivot_view`: basis COM tgl-1 kini NaN saat tanpa SA & tanpa SO
  penutupan (parity engine fn_audit — dulu fallback 0 → COM minus
  palsu).
- `app.py`: guard audit_kpi None/parsial (`.get(..., 0)` — dulu
  TypeError saat audit gagal); basis flag "● berubah" = waktu MULAI
  run (bukan selesai — file yang berubah di tengah run tak lagi
  dianggap segar).
- `rincian_po_view`: PO tanpa nomor tak lagi dilebur jadi SATU grup
  ("(Tanpa Nomor) #1, #2, …" per baris).
- `saldo_minus_view`: export kini atomik (tmp + os.replace).
- `in_selisih_view`: remark B4 tak lagi menuduh "BM 0 padahal IN n"
  saat data BM sama sekali tak ada (remark B3 faktual yang tampil).

### 4. RENDAH
- `append1`: NaN literal-string ("nan") diperlakukan kosong (mask
  vocabulary — `notna()` mati oleh `astype(str)` pra-filter).
- `fn_2205`: prefix "SI" kini strict `SI.`/exact (SIJ./SIT./SIM.
  selamat).
- `main.py`: log pipeline format angka ID (2.150 — EN "2,150"
  terbaca 2,15 di konvensi ID).
- `widgets`: sort default strip '•' (label hari 25• kini
  numeric-sortable).
- `app.py`: template nama file bulanan `{12+bulan}.{BULAN} {TAHUN}`
  pada pesan status (dulu sisa `20.{BULAN}`).
- `deviasi_view`: −0,0001 tak lagi tampil "(0,00)%" (ambang tampil).

### 5. Test diselaraskan (mengunci perilaku BENAR)
- 9 asersi engine pra-V2 (gagal by-design per catatan v3.14.0)
  di-update ke semantik V2: CUT-OFF ≤1 hari, VALID diverifikasi ketat
  (fixture v3.9.6 kini ΔSO==IN → VALID), Sisa Gantung per-baris SUSU,
  filter DEVIASI MURNI 3 baris, catatan lintas bulan "Periode Tgl
  31• - 1" (jeda kronologis 1 hari).
- Kunci 3-tuple `dev_lalu_qty_map` (file tanpa Satuan → ""), dedup
  (resto, bahan, satuan), KONSISTENSI Rp 150.000 via fallback drift.
- Rentang pivot kronologis (default −25; start −26 = 26•..31• + 1..).
- `test_mock` T9b: NA-resto dibuang di mode berjalan (S-1).
- Hasil akhir: **test_ui_redesign 1676 PASS / 0 FAIL · test_mock ALL
  PASS** (pra-fix: 9 FAIL by-design + 14 ✗ pra-V2 di HEAD).

### False positive yang DITOLAK (bukan bug — tak diubah)
- S-5 `fn_running_stock` `.max()` = groupby per-grup (bukan clamp 0);
  saldo awal negatif terjaga di kedua varian.
- S-16 config.json korup: sudah ada dialog error + backup .json.bak
  (tak pernah ditimpa senyap).
- S-14 matrix COM "terpengaruh filter": scoped-display by design
  (regresi 6c-01 bila dipaksa full-scope).
- L-2 "export popup 1 desimal": formatter display popup itu sendiri
  (bukan mismatch export-vs-UI).

## v3.14.0 — ENGINE AUDIT V2 (ADAPTASI MACRO VBA RULE ENGINE V2) + EXPORT SORT RESTO→BARANG→TANGGAL

User: *"coba cek logika rekap selisih ini dan bandingkan dengan yang
ada di program stock monitoring python, kayaknya logika VBA tersebut
lebih kuat untuk analisa nya jadi adaptasi logika nya ya cuman jangan
rubah struktur output kolom nya. Terus hasil export selisih in bisa
gak sort by nama resto dan nama barang dan tanggal"* (sumber logika:
`modRekapSelisihIN_RULE_ENGINE_V2_FIX_FORMATSTATUS.bas`).

### 1. Engine audit V2 — `fn_audit.build_audit_rekap`
Port 1:1 `JalankanAuditV2` + `TandaiRentangTerbuka` macro VBA.
**Struktur kolom output TIDAK berubah** (Penerimaan Sistem · Selisih
Harian · Saldo Kumulatif · Status Analisis Audit · Detail & Catatan
Audit + seluruh kolom view/export utuh) — yang berubah hanya aturan
klasifikasi:

- **CUT-OFF MAKSIMAL 1 HARI** (`MAX_CUTOFF_DAYS = 1`): rentang selisih
  yang belum kembali nol saat datang hari aktivitas > 1 hari setelah
  rentang dibuka **langsung ditutup DEVIASI MURNI di tengah grup**
  (dulu menunggu akhir grup — IN yang datang terlambat bisa
  meretro-aktif "resolve" deviasi lama). Rentang baru boleh dibuka
  mulai baris itu.
- **PENDING CUT-OFF** (status baru): rentang masih terbuka di akhir
  grup dan berumur ≤ 1 hari dari **hari referensi** — bulan data =
  bulan berjalan → hari ini (`Day(Date)` VBA; param `period` kini
  diteruskan pipeline `main.py`); bulan lampau/tertutup → semua
  rentang akhir langsung DEVIASI MURNI (tidak ada IN yang masih bisa
  datang).
- **NO MOVEMENT - OPEN BALANCE** (status baru): baris tanpa selisih
  baru tetapi saldo pasangan belum pulih — menggantikan status "OK"
  pada baris nol di rentang gantung (dulu tidak jujur).
- **VALID (Sistem Masuk) diverifikasi KETAT** (bukan sekadar "SO
  naik"): kandidat BM=0 & IN>0 wajib (1) SO hari ini tercatat,
  (2) baseline SO tersedia — tgl 1: SO penutupan bulan lalu **hari
  terakhir saja** (tgl `len_lalu`, panjang bulan ASLI — via
  `so_lalu_map` dari frame PRA-filter sehingga varian "Bulan Ini"
  tetap punya baseline), tgl lain: SO yang **tercatat persis di hari
  kalender sebelumnya** (peta `so_at` — bukan baris sebelumnya /
  ffill), (3) ΔSO > 0, (4) ΔSO = IN (toleransi 0.0001), (5) tanpa
  rentang/saldo terbuka.
- **PERLU REVIEW**: kandidat VALID yang gagal verifikasi tetap
  diakumulasi normal + catatan review spesifik (mirror teks VBA:
  "SO tidak tercatat" / "baseline tidak tersedia" / "SO tidak
  meningkat" / "kenaikan ≠ IN" / "masih ada saldo terbuka"),
  digabung ke Catatan Audit format BuildKeterangan VBA:
  `PERLU REVIEW | alasan | Klasifikasi: <status> | <detail engine>`
  — termasuk review rentang neto-nol saat saldo global belum pulih
  (perlu rekonsiliasi manual) dan "saldo berjalan" di detail
  deviasi.
- **Jeda "Beda N Hari" kini KRONOLOGIS lintas bulan** — 25• → 1 = 1
  hari (indeks chrono + `len_lalu`; dulu `abs(numerik)` = 32 — salah
  arah di rentang lintas batas bulan mode 📆 Lalu + Ini).
- **KPI aditif**: `pending` · `open_bal` · `review` (log pipeline
  app + skema kosong konsisten).

### 2. View & warna status — `in_selisih_view.py`
- `_STATUS_TAG` + tag baru `st_pending` (#FCE5CD / #994C00) dan
  `st_openbal` (#FFF2CC / #806000) — mirror `ApplyStatusFormat` VBA
  class 4/5 (PENDING CUT-OFF oranye soft; OPEN BALANCE kuning soft).

### 3. Export sort Resto → Nama Barang → Tanggal
- `build_selisih_export_df(..., sort_mode=)` — **default baru
  `"resto_barang_tanggal"`** (Resto → Nama Barang → Tanggal
  kronologis — paritas urutan tabel audit); `"resto_tanggal_barang"`
  = urut lama tetap tersedia. Struktur kolom export TIDAK berubah.
- Dialog opsi export: pilihan radio **"Urut baris"** (default urut
  baru); `_do_export(..., sort_mode=)` — pemanggil lama tetap jalan.

### 4. Lain-lain
- `main.py`: kedua varian audit kini meneruskan `period` (deteksi
  periode data → hari referensi + panjang bulan lalu).
- `app.py` log pipeline audit: + Pending Cut-off · Open Balance ·
  Perlu Review.
- Catatan: 9 asersi test lama yang mengunci perilaku engine pra-V2
  (VALID longgar "SO naik", CUT-OFF lintas bulan tanpa batas umur,
  detail "Sisa Gantung" gaya lama, dsb.) kini gagal **by design** —
  perilaku memang diubah makro V2 (lihat poin 1) dan perlu
  penyesuaian test di iterasi berikutnya; test_mock.py ALL PASS.

## v3.13.2 — KOLOM BARANG MASUK DI POPUP TAB PIVOT

User: *"Cek repo itu dan cek bagian tab pivot waktu pop up bisa gak
tampilan juga kolom barang masuk?"*.

### 1. Kolom "BARANG MASUK" di popup double-click tab 📊 Pivot
- **Sebelumnya**: popup detail (double-click cell/baris pivot) hanya
  membawa kolom NILAI milik JENIS baris yang diklik — nilai
  `5.BARANG MASUK` (qty rekap resto) tidak terlihat kecuali user
  double-click baris BM itu sendiri, padahal perbandingan
  IN (sistem) vs BM (rekap resto) adalah just pemeriksaan utama
  (penganan formula `7.Selisih IN = BM − IN`).
- **Sekarang**: kolom **BARANG MASUK** muncul di semua popup jalur
  Pivot, disisip tepat di kanan NILAI — tiap baris popup
  (pasangan × Tanggal) menampilkan Σ NILAI `5.BARANG MASUK`
  pasangan-tanggal itu, apa pun JENIS baris yang diklik.
- **Implementasi**:
  - `show_details_popup(..., with_barang_masuk=True)` dari
    `pivot_view._on_double_click`; default `False` — pemanggil lama
    (followup / analisa kronis / saldo minus) tak berubah.
  - `DetailsPopup(..., columns=...)` — definisi kolom popup kini
    overridable (`_columns_with_bm()`); `_prepare_rows` diformat
    mengikuti kolom aktual.
  - Peta `_barang_masuk_map(data)` dibangun dari **frame penuh**
    append1 (df ter-filter popup umumnya membuang baris BM — pola
    peta KETERANGAN PO), kunci **kanonik**
    `norm_nama_barang_key × norm_nama_resto_key × int(Tanggal)`
    (drift ejaan pasangan tetap cocok), di-cache per identitas frame.
  - Format tampilan identik NILAI (ribuan Indonesia, 0 → `-`, minus
    dalam kurung) tetapi TIDAK ikut total NILAI footer / tag minus —
    BM adalah nilai referensi pasangan × tanggal, bukan nilai baris.
  - Pasangan × tanggal tanpa baris BM → sel KOSONG (dibedakan dari
    BM terekam 0 → `-`).

### 2. Fix menyertai — pemetaan kolom handler copy
- `dict(zip(COL_IDS, values))` di menu konteks & Ctrl+C diganti
  `dict(zip(tree["columns"], values))` — dengan kolom ekstra BARANG
  MASUK, zip atas daftar kolom modul menggeser pembacaan
  Nomor/Nomor PO satu posisi (nilai kolom sebelah kiri yang
  terbaca). Kini pemetaan selalu mengikuti kolom tree aktual
  (clone ⛶ aman — kolomnya disalin dari tree sumber).

### Test
- Perilaku default (tanpa `with_barang_masuk`) identik v3.13.1 —
  semua 1678 test lama tak tersentuh; suite penuh + `test_mock`
  ALL PASS @1920×1080.

## v3.13.1 — DEEP AUDIT SEMUA PERHITUNGAN & LOGIKA (2 bug terbukti di-fix)

User: *"Deep audit dan fix ya ... cek semua perhitungan dan logika barang
kali ada yang salah"*.

Audit menyeluruh 26 modul perhitungan (pipeline `fn_*` + `append1` +
`helpers` + `konversi_satuan` + running stock + engine audit `fn_audit` +
rumus COM kanonik 4-implementasi + nominal/week-bucketing +
`po_keterangan` + follow-up auto-resolve + engine sort + wiring app) —
dua bug terbukti lewat repro eksekusi dan diperbaiki; kandidat lain
diverifikasi BUKAN bug (detail di bawah).

### 1. FIX — `_so_h_rec` BER-SATUAN (label Turun Drastis dibedakan)
- **Akar masalah** (`deviasi_view._compute_pivot`): kunci `_so_h_rec`
  (baris 1.SO tercatat di H) memakai pasangan **(barang, resto) TANPA
  satuan** — padahal baris pivot adalah per **(barang, resto, SATUAN)**.
  Pasangan dua-satuan (GR + PCS) yang SO-nya **hanya diinput di GR**
  membuat baris PCS ikut dianggap "SO terekam di H" via satuan sibling.
- **Dampak**: baris PCS salah label **"Hilang dari Pencatatan"**
  (so_h==0 & tanpa mutasi = tuduhan stok lenyap tanpa jejak sistem)
  padahal SO satuan itu sekadar belum diinput — seharusnya varian
  data-quality **"Turun Drastis (SO Tidak Diinput)"**. Fitur pemilahan
  v3.13.0 jebol untuk pasangan dua-satuan.
- **Fix**: kunci kini 3-tuple + SATUAN apa adanya (`fillna("")` —
  mirror nilai index pivot; bukan strip/upper supaya kedua sisi
  konsisten). Guard: label "Hilang dari Pencatatan" / "Turun Drastis"
  nyata untuk pasangan satu-satuan TIDAK berubah (§105-A/B).
- **Repro**: KOPI @1041.BDG — GR SO t9=50/t10=40 (diinput), PCS SO
  t9=100 tanpa baris t10 → dulu PCS "Hilang dari Pencatatan", kini
  "Turun Drastis (SO Tidak Diinput)".

### 2. FIX — Kolom Nomor PO / Status PO tab Saldo Sistem Minus (kunci kanonik)
- **Akar masalah** (`saldo_minus_view._compute`): lookup kolom
  "Nomor PO"/"Status PO" (peta `po_nomor_map_3243`/`po_status_map_3243`)
  memakai pasangan **RAW** `minus_df` (rep ejaan append1 — resto
  ber-titik `"1041.MLGPAR"`, barang mixed-case) sedangkan peta
  ber-kunci **KANONIK** (`norm_nama_barang_key` × `norm_nama_resto_key`
  → `"MLGPAR"`) sejak v3.11.59.
- **Dampak**: lookup **selalu miss** untuk pasangan drifted → kedua
  kolom PO kosong senyap sejak fitur dibuat (v3.11.42) — kelas bug
  v3.11.59 yang tersisa di jalur ini (sisi peta sudah kanonik, sisi
  konsumen belum).
- **Fix**: lookup menormalkan kedua sisi (`norm` idempoten untuk nilai
  yang sudah kanonik — pasangan bersih tetap cocok; repro E2E: kolom
  terisi `PO.2026.10.001` / `Menunggu diproses`).

### Diverifikasi BUKAN bug (dicatat supaya tidak di-audit ulang)
- 3 kegagalan test zoom/geometry di Xvfb resolusi lain = **artefak
  environment** (ekspektasi hardcoded layar 1920×1080 — bukti:
  1675/1675 LULUS di 1920×1080, termasuk sebelum fix ini).
- `_extract_append1_maps` membuang SA=0: bukan divergence — `fn_4217`
  (saldo awal) sudah membuang baris `Value == 0` sejak awal, jadi SA=0
  terekam tidak pernah ada di append1 (paritas fn_audit ↔ com_analisa
  utuh di data produksi).
- Konvensi minggu H 26–31 → cut-off 25 (WEEK 3/4) konsisten di semua
  modul (perubahan disengaja v3.9.22 — teks header test lama menyesatkan).

### Test
- §105 baru (A label PCS varian norec · B guard 3 label lama ·
  C kolom PO saldo-minus terisi + idempotensi norm).
- **1678 PASS, 0 FAIL** @1920×1080 + `test_mock` ALL PASS.

## v3.13.0 — TURUN DRASTIS DIBEDAKAN + COM KUNCI SATUAN + POTENSI PO + 4 MERGE LABEL CEK

User: *"aku mau turun drastis dibedakan, com kunci satuan, potensi PO.
mau coba yang gabung"*.

### 1. TURUN DRASTIS DIBEDAKAN (SO tidak diinput vs turun nyata)
- **Akar masalah**: pivot fill-0 tidak membedakan "SO tercatat 0" dari
  "baris 1.SO tidak ada di H" → pasangan yang tidak input SO hari H
  terlabel **Turun Drastis palsu** (drop 100% dari fill-0) setiap hari.
- **Fix**: dasar drastis (`_drastis_base`) kini dikali `_so_h_rec`
  (baris 1.SO tercatat di H — infrastruktur yang sudah ada sejak
  v3.11.7 untuk Hilang dari Pencatatan):
  - baris SO **TERCATAT** & turun > ambang → **"Turun Drastis"**
    (penurunan NYATA — termasuk SO 0 persis dengan mutasi penutup);
  - baris SO **TAK ADA** di H → **"Turun Drastis (SO Tidak Diinput)"**
    — penurunan murni karena data SO belum direkam (data-quality,
    warna merah muda `#ef4444`, tag `cek_drastis_norec` + legend).
- Guard `so_m1 > 0` dipertahankan (pasangan tanpa rekam SO kemarin
  tidak berlabel — tidak mengulangi dominasi aturan SO-stale v3.9.22).

### 2. MERGE — Beda Tanggal cabang-2 ⊕ Naik Drastis (satu ambang)
- Cabang-2 Beda Tanggal (SO naik > 150% **hardcode** tanpa kiriman)
  **dihapus** — kenaikan drastis, dengan maupun tanpa kiriman, cukup
  label **Naik Drastis** dengan SATU ambang configurable
  (SharedDrastisAmbang). Dulu pola ini selalu mendapat dobel label
  "Beda Tanggal · Naik Drastis" dan ambangnya tidak konsisten saat
  user mengubah ambang Drastis.
- Beda Tanggal kini murni cabang-1 sheet: IN masuk tapi SO justru
  turun tanpa kiriman keluar (pemakaian tidak disyaratkan — port persis
  formula LET sheet user).

### 3. MERGE — Hilang dari Pencatatan mengecualikan Turun Drastis
- Hilang dari Pencatatan = kasus ekstrem Turun Drastis (SO tercatat 0
  persis tanpa mutasi apa pun) → kini Turun Drastis **tidak ikut**
  sebagai segmen (dulu dobel "Hilang dari Pencatatan · Turun Drastis" —
  informasi sama ditulis 2×). Prioritas label utama tetap Hilang.

### 4. MERGE — "Kosong/Non Aktif" dipecah dua label
- **"Kosong (AKTIF)"** = barang AKTIF & SO(H) < 0 (stok fisik minus —
  anomali transaksi; amber `#b45309`, tag `cek_kosong`).
- **"Non Aktif (Masih Stok)"** = barang NON AKTIF & SO(H) > 0 (kondisi
  master data **kronis**, bukan anomali harian; amber muda `#d97706`,
  tag `cek_nonaktif`).
- `_CEK_CHECK_LABELS` kini 12 label; footer "CEK n" semantik tak
  berubah (menghitung baris ber-label utama kanonik).

### 5. MERGE — label % lalu-kini eksplisit basis (Qty vs Nominal)
- Segmen analisa CEK di-rename **"Peningkatan/Penurunan Qty ±p%"**
  (dulu "…Tertinggi" — menyesatkan sejak Rank dihapus v3.11.30, dan
  bisa **bertentangan arah** dengan % NOMINAL tab 💰).
- Kolom tab 💰 di-rename **"Persen Kenaikan/Penurunan (Nominal)"**
  (basis Rp bertanda — dua % kini menyebut basisnya masing-masing).
- Tombol sort "▲ Kenaikan Qty" / "▼ Penurunan Qty"; parser sort
  (`_ANALISA_PCT_RE` membaca ±p% di mana pun) tidak berubah.
- `followup._ANALISA_PREFIXES` mengenali prefix **lama+baru** — entri
  followup.json persisten era lama tetap berprefiks "Analisa: "
  (roundtrip impor v3.12.2 tidak patah).

### 6. COM KUNCI SATUAN + popup tampilkan median & gap
- **Akar masalah**: `com_analisa._build_matrices` memivot per
  (barang × resto) **tanpa SATUAN** → pasangan yang tercatat GR
  sekaligus PCS **dijumlahkan lintas satuan** → angka pembentuk label
  CEK COM Tinggi/Rendah tidak cocok dengan yang dilihat user di popup
  (yang per-satuan).
- **Fix**: SATUAN ternormalisasi (strip+upper, NaN → "") masuk index
  pivot — pasangan GR+PCS menjadi dua baris matriks **terpisah**;
  `com_gap_map`/`com_tinggi_map`/`com_rendah_map` ber-kunci 3-tuple
  `(barang, resto, satuan)`; `deviasi_view` me-lookup dengan satuan
  baris pivot yang sama (konvensi mirror v3.11.59).
- **Popup Deviasi** (double-click) footer kini menampilkan
  **"d(H) X vs median Y (selisih ±Z)"** (`_com_d_median`, ≥3 hari
  valid — mirror com_analisa) → label CEK COM Tinggi/Rendah kini bisa
  dibuktikan langsung dari popup (dulu hanya Avg COM/Avg ACR = MEAN
  terpisah — statistik berbeda dari MEDIAN selisih yang dipakai label).

### 7. POTENSI PO — tak ditenggelamkan 3243 + status verifiability
- **details_popup** (tab 🧮 Pivot, kolom KETERINGAN PO): label
  "Potensi PO belum dibuat" **tidak lagi dimatikan** oleh keberadaan PO
  3243 — asumsi "3243 ada ⇒ PO sudah dibuat" terlalu kuat (PO bisa
  dari bulan lain / sudah selesai / untuk qty berbeda) dan dulu
  menenggelamkan label untuk SEMUA tanggal pasangan. Kini label
  tanggal-spesifik tampil berdampingan dengan nomor PO ("ada PO
  tercatat, tapi penerimaan tanggal ini belum").
- Kunci lookup details_popup kini **kanonik** `norm_nama_*` (sisi
  pemanggil dulu RAW `astype(str)` — kelas bug v3.11.59 yang tersisa
  di jalur ini; frame ber-drift ejaan kini cocok).
- **`potensi_po_verifiable(in_detail)`** (po_keterangan) + status
  footer tab 📦/🧩: *"Potensi PO: detail IN kosong — tak bisa
  diverifikasi"* saat detail IN tidak dilampirkan — pembeda jujur
  "bukan potensi" vs "fitur mati karena data" (dulu lenyap senyap).

### Tests
- Asersi label lama di-update ke kontrak v3.13.0 (§32/§33/§38/§61/
  §65/§68/§92/§93/§94/§96 + filter legend §4): TAK-DIREKAM/NOSO kini
  "Turun Drastis (SO Tidak Diinput)", HILANG-MURNI kini satu label,
  BEDA4/BEDA-TGL-BK tanpa segmen Beda Tanggal, kunci peta COM 3-tuple
  + "GR", label analisa "Qty", kolom "…(Nominal)".

## v3.12.4 — FIX CUT-OFF 1 HARI (VALID vs rentang gantung) + KOLOM KODE IT/RI

User: *"coba cek perhitungan dan logika nya, hasil dari input barang
masuk tgl 5 tapi IN di tanggal 6 malah menghasilkan Deviasi murni yang
harusnya cut off resolved. Tambah 1 kolom di sebelah kanan PO menungu
yaitu kolom KODE IT/RI nah itu dari 42.05 dengan nomor misal
IT.2026.10.24306 atau dari 3224 misal RI.2026.11.16044 atau kode
PI.... dari 9901. Itu cuman tiap ada data IN>0 ya"*.

### 1. FIX ENGINE — VALID (Sistem Masuk) vs rentang gantung terbuka
- **Akar bug** (engine `build_audit_rekap`, port macro VBA): aturan
  bisnis VALID = "SO naik + BM rekap 0 + penerimaan sistem > 0 → selisih
  baris DI-OMIT (tak masuk saldo kumulatif)". Pada pola klasik
  **BM t5 → IN t6** (barang tiba fisik t5, kiriman HO masuk sistem t6,
  dan barang baru terhitung SO BESOKNYA → SO t6 naik), omit terpicu di
  t6 → selisih −IN **tidak menutup** saldo +BM t5 → gantung sampai akhir
  grup → **DEVIASI MURNI "Sisa Gantung +217 (Sejak Tgl 5)"** padahal
  pola 1-hari cut-off.
- **Fix**: aturan VALID kini hanya aktif bila **tidak ada rentang
  gantung terbuka** (`start_idx < 0`). Saat rentang terbuka, baris IN
  diakumulasi normal → saldo kembali 0 → kedua baris **CUT-OFF RESOLVED
  "Beda 1 Hari (Periode Tgl 5 - 6)"**.
- Kasus **VALID murni** (resto lupa input BM — saldo bersih saat IN
  datang) tidak berubah (omit tetap jalan). IN yang hanya menutup
  **sebagian** BM → sisa genuine tetap DEVIASI MURNI (kini sebesar sisa
  sebenarnya, bukan orphan penuh).

### 2. KOLOM "Kode IT/RI" (tepat di kanan "PO Menunggu")
- **Engine** (`_kode_it_ri_map` / `_apply_kode_it_ri`, dipanggil
  `build_audit_from_app` di kedua varian + jalur kosong): nomor dokumen
  penerimaan per baris dari detail IN — 42.05/42.05 (Bulan Lalu) →
  `IT.…`, 32.24/32.24 (Bulan Lalu) → `RI.…`, 99.01 → `PI.…`.
- **Hanya baris ber-IN ≠ 0** ("cuman tiap ada data IN>0"); nomor ganda
  (multi line-item satu dokumen) di-**dedup**; >1 dokumen di tanggal itu
  digabung `', '` **terurut**; kunci ternormalisasi kanonik (paritas
  `_apply_po_menunggu` v3.11.34 — ejaan drift rekap↔IN tetap cocok);
  baris bulan-lalu (Tanggal negatif) ikut terkode.
- **View** tab 📤 Rekap Selisih IN: kolom tabel `("Kode IT/RI", 150, "w")`
  tepat kanan "PO Menunggu"; baris tanpa IN tampil `-` (paritas
  KATEGORI/Satuan); filter ⧩ / sort / hide-unhide kolom otomatis ikut.
- **Export**: `AUDIT_EXPORT_COLUMNS` + "Kode IT/RI" (checkbox dialog
  opsi export, default aktif) — sel kosong utk baris tanpa IN; lebar
  kolom 26. Sheet app-level "Laporan Deviasi (Audit)" ikut otomatis
  (kolom ada di frame audit).

### Test §104
A repro engine BM t5 + IN t6 + SO naik t6 → CUT-OFF RESOLVED ×2
"Beda 1 Hari" (dulu DEVIASI MURNI + VALID); B VALID murni tanpa BM tetap
terpicu (omit=1); C resolusi sebagian (BM 100 vs IN 80 → sisa +20
DEVIASI MURNI genuine); D `_kode_it_ri_map` dedup / multi-dok / gabung
urut / IN=0 kosong / ejaan drift cocok; E kolom engine hadir di kedua
varian + jalur kosong; F view kolom 15 + render kode baris IN + `-`
tanpa IN; G export membawa kolom.

## v3.12.3 — ☑ FOLLOW-UP DI TAB DEVIASI GR/PCS (level pasangan) + KONFIRMASI UNCEK

User: *"ada keterangan di tab deviasi pcs dan deviasi gr kalau row ini
sudah masuk follow up gak? buat aja kecentang ya di tab deviais pcs dan
gr nya dan ada konfirmasi misal aku uncek jaga jaga misal gak sengaja
pencet uncek"*.

Kolom ✓ (toggle masuk/keluarkan follow-up) SUDAH ada sejak v3.2 —
tetapi pencocokan ☑ hanya fp stabil (`asal|resto|barang|satuan|h|so|
sistem|deviasi`) sehingga **entri hasil 📥 impor v3.12.2** (asal
`'IMPORT'`, satuan `''` — format export tak membawa keduanya) TIDAK
PERNAH menandai baris pasangan sama: selesai impor, tab 📦/🧩 tampak
belum dipantau sama sekali. Kini ☑ jatuh **level PASANGAN** + uncek
**dikONFIRMASI**.

### 1. ☑ level PASANGAN — `_pair_key_parts/_pair_key_index/_pair_matched_keys`
- Kunci pasangan `(resto, barang, satuan)` ternormalisasi — normalisasi
  sama dgn `auto_resolve` v3.11.59 (`norm_nama_resto_key` /
  `norm_nama_barang_key` dari `pipeline.helpers`: casing, spasi ganda,
  segmen setelah titik pada nama resto); satuan strip+upper (entri impor
  = `''`).
- **Aturan cocok**: entri ber-satuan SAMA **atau** entri ber-satuan
  KOSONG (impor — format export tanpa satuan, cocok di tab pasangan
  mana pun). Entri GR vs PCS **tidak pernah** saling cocok — pasangan
  tetap terisolasi per tab.
- Terpasang di **3 titik**: render baris (`checked`), listener
  `_refresh_check_cells` (index dibangun sekali per pemanggilan — pola
  `_legacy_fp_index`), dan `_followup_keys_for(fp, snap)` — uncek
  menyapu entri pasangan-sama penyebab ☑ (impor + era nilai-tergeser)
  sekalian. Tanpa `snap` = perilaku lama murni (fp + identitas-stabil).
- Thread worker aman (iterasi store di-snapshot dulu — `RuntimeError`
  → index kosong, fallback fp saja — pola `_legacy_fp_index`).

### 2. KONFIRMASI UNCEK — `_confirm_unfollow` (ClassVar `confirm_unfollow=True`)
- Klik / double-click sel ✓ pada baris yang **SUDAH ☑** →
  `messagebox.askyesno` (pola `_on_clear` followup_view): judul
  *"Keluarkan dari daftar Follow Up?"*, isi Resto/Barang + petunjuk
  pemulihan 📥 Impor Excel; `>1` entri → info "entri lama pasangan ini
  ikut terhapus"; `parent` = toplevel view.
- **Tidak** = BATAL — sel tetap ☑, store tak tersentuh, status
  *"Batal — baris tetap di daftar ☑ Follow Up"*.
- **Ya** = hapus — sel di-RECOMPUTE dari state store sebenarnya (bukan
  kebalikan toggle: entri pasangan lain bisa masih menandai baris itu).
- Mencentang (☐→☑) **tidak** dikonfirmasi — tambah bukan operasi
  destruktif. `TclError` saat dialog (view mati) → lanjut hapus.
- Opt-out programmatic/test: `view.confirm_unfollow = False`.
- **Legenda** ✓ di-update: *"☑ = baris/pasangan sudah masuk daftar —
  uncek ada konfirmasi"*.

### Test §103 (regression)
(A) normalisasi kunci pasangan (casing/spasi/kode resto ber-titik);
(B) index pasangan + isolasi satuan GR↔PCS (entri GR tak cocok baris
PCS; entri satuan '' cocok keduanya); (C) render ☑ dari entri IMPORT
saja (fp beda total — asal/satuan/nilai beda); (D) uncek + dialog
**Tidak** → BATAL (store utuh, sel tetap ☑, status Batal); (E) dialog
**Ya** → entri terhapus, sel ☐, status Keluar; (F) centang ☐→☑ TIDAK
memanggil dialog; (G) jalur listener `notify_changed` →
`_refresh_check_cells` menandai ☑ tanpa render penuh; (H) opt-out
`confirm_unfollow=False` → langsung hapus tanpa dialog; (I) argumen
dialog (judul/parent/isi resto-barang); (J) legacy fp-sweep tanpa snap
tak berubah. (+) stub `messagebox` deviasi_view dipasang global di
harness (auto-Ya — dialog native akan mem-block suite Xvfb; pola §30).

## v3.12.2 — IMPOR FOLLOW UP (pemulihan daftar terhapus)

User: *"ada opsi import Follow up misal follow up kemarin terhapus,
format nya sama kaya waktu export excel follow up"*.

### 1. `FollowUpStore.import_xlsx(path)` — store-level
- **Kontrak format = OUTPUT `export_xlsx` persis** — sheet `FOLLOW UP`
  (atau sheet aktif): `Resto · Nama Barang · [5 kolom SO tgl H-2..H+2 —
  heading tanggal dinamis '23'..'27' / literal 'T-2'..'T+2' bila H tak
  diketahui] · Sistem · Deviasi · Loss Surplus to BOM · Keterangan`.
- **Rekonstruksi snapshot** (inverse export): angka tetap angka (nilai
  MENTAH — number-format cuma tampilan); `cek` via `_cek_from_export`
  (inverse `_cek_display_text`: `'-'` → `''`, prefiks `'Analisa: '`
  dibuang — roundtrip bersih); `h` dari label heading kolom T
  (`'25'`/`25.0` → 25; `'T'`/`'lalu'`/`'31•'` → `''`); `asal` ←
  `'IMPORT'` (baris aman dari `auto_resolve_pending` — hanya memproses
  asal `DEVIASI*`); `satuan`/`aktif` ← `''` (tidak ada di format).
- **MERGE + dedup dua lapis**: fingerprint hasil rekonstruksi (fp
  identik → impor ulang file sama = **idempoten**, 0 duplikat) +
  **SOFT-KEY** kesamaan data (resto · barang · so · sistem · deviasi ·
  cek · so_m2..so_p2 · loss_bom — fingerprint minus asal/satuan/h; h
  level-sheet tak membedakan baris di format export) — impor atas
  daftar yang masih berisi baris sama TIDAK menduplikasi. `_norm_num`
  menyetarakan int/float (openpyxl membaca `1234567.0` sebagai int).
- **Persist** followup.json (baris pulihan bertahan restart) + jejak
  `imported_from` (nama file asal per baris).
- **Thread-safe**: `import_xlsx` TIDAK memanggil `_notify` (berjalan di
  thread worker `run_async`); view memanggil `notify_changed()` baru di
  callback `done` (main thread) — konvensi yang sama dengan
  `auto_resolve_pending`.
- **Error jujur**: file tanpa kolom `Resto`/`Nama Barang`/`Sistem`/
  `Deviasi` → `'format tidak dikenali'` (bukan crash); baris kosong
  dibuang; file tak terbuka → pesan exception.

### 2. Tab ☑ Follow Up — pintu impor
- Tombol **📥 Impor Excel** di baris aksi (selalu aktif — skenario
  pemulihan justru mulai dari daftar kosong; pendahulu v3.2 *Impor
  Hasil TL* beda fungsi — menandai SELESAI, dihapus user v3.8; method
  lama `import_workbook` tetap tidak ada).
- **EmptyState CTA sekunder** (`cta2_text`/`on_cta2` — kemampuan baru
  widget `EmptyState`): saat daftar KOSONG kartu aksi tersembunyi →
  tombol 📥 Impor wajib ada DI empty state ("📥 Impor Excel Follow Up").
- `_on_import` → `run_async`: worker membaca file (UI tetap responsif,
  overlay "Mengimpor follow-up…"), `done` main-thread → ringkasan
  (`N baris dikembalikan · dibaca X · Y sudah ada · Z kosong`).
- Subtitle empty state + footer hint menyebut opsi pemulihan impor.

### Test §102 (regression)
(A) roundtrip export→clear→import — 3 snapshot: lengkap (H=25, semua
field identik termasuk loss_bom −1,0053 + `imported_from`), legacy
tanpa field tanggal (so dari kolom T; Keterangan `'-'` → cek `''`),
cek segmen ANALISA (prefiks dibuang); (B) persist — store baru
(restart) memuat hasil impor; (C) idempoten — impor ulang = 0 tambah;
(D) dedup soft-key vs baris asli — 0 tambah, 3 skip; (E) format asing
→ error jujur; (F) heading literal `T-2..T+2` → h `''`; (G) wiring
view — btn_import aktif + CTA empty state + `notify_changed` → render
3 baris + status kartu. (+) asersi v3.8 di-update: btn_import hidup
kembali utk fitur BARU, `import_workbook` lama tetap dihapus.

## v3.12.1 — HAPUS TAB ⚖ LAPORAN VERSUS + FIX "filter tidak berfungsi" tab 🧮

User: *"hapus tab laporan versus. cek penyebab filter tidak berfungsi
di tab nominal deviasi"*.

### 1. Tab ⚖ Laporan Versus DIHAPUS total (+ dead code)
Dibongkar bersama pola v3.11.30 (dulu tab 📋 Laporan Deviasi juga
dihapus user — file laporan resmi tetap dimuat app-level):
- **`laporan_versus_view.py`** — file dihapus.
- **`app.py`** — frame `tab_laporan_versus`, `notebook.add`, label
  grup, hint, `_build_laporan_versus_tab()`, entry `_tab_views`, import
  `LaporanVersusView`, consumer `_notify_lalu_consumers` — semua dibuang.
- **`export_sheets.py`** — `write_laporan_versus_book()` + section header
  dihapus.
- **`deviasi_file.py`** — 11 kolom parser v3.12.0 (`QTY/NOMINAL
  WASTE/SUSUT/TRIAL/LOSS-SURPLUS Lalu` + `AREA` + `PENJUALAN` + `Akun`)
  dihapus. Kolom `BOM`/`COM`/`DEVIASI` + `Nominal Deviasi Lalu`
  (prav3.12.0) tetap — dipakai tab 🧮 & analisa lalu-kini tab 📦/🧩.
- **`test_ui_redesign.py`** — §100 (13 poin laporan versus) dihapus +
  3 asersi wiring (`§A` 10→9 tab, `§A-11` _tab_views 7→6, `§81a`
  grup Analisis 2→1).
- Notebook kini **9 tab** (dulu 10): Proses · Mutasi · Deviasi GR ·
  Deviasi PCS · Rekap Selisih IN · Nominal Deviasi · Follow Up ·
  Rincian PO.

### 2. FIX AKAR "filter tidak berfungsi" tab 🧮 Nominal Deviasi
Bug sistemik — mempengaruhi **tab 🧮 + 3 anak tab** (Tanpa Harga /
Saldo Minus / Kronis) **+ 3 view lain** (Deviasi GR/PCS, Rekap Selisih
IN, Rincian PO).

**AKAR BUG**: popup `HeaderFilter.open_popup()` meng-emit seleksi ber-
**LABEL TAMPILAN** (`_filter_disp_value` — `''`/`'nan'` → `'(Kosong)'`,
spasi tepi `'GR '` → `'GR␣'` — data nyata di rekap user), sedangkan
view memfilter dgn `fmt.isin(sel)` atas nilai **TERFORMAT MENTAH**
(`'GR '` ≠ `'GR␣'`) → baris yang **DICENTANG justru terbuang**:
- centang **semua** = baris hilang (semua nilai terfilter keluar)
- **search + Enter** (`'MLG'`) = 0 baris (label `'MLG'` tidak cocok
  nilai mentah bila ada tepi-spasi / normalisasi)
- kolom ber-sel **kosong** = `'(Kosong)'` tak pernah cocok `''`

**FIX** — helper baru `filter_disp_mask(fmt, sel)` di `widgets.py`:
cocokkan **mentah ATAU label tampilan** (pola clone ⛶ v3.11.10 audit
3-c #18/#21, kini diterapkan ke semua tabel utama ber-⧩). `fmt.isin(sel)`
diganti `filter_disp_mask(fmt, sel)` di **8 titik filter**:
- `nominal_resto_view.py` — tabel utama + anak tab Tanpa Harga
  (`_render_noharga` + `_nh_col_values` daftar nilai popup).
- `saldo_minus_view.py`, `analisa_kronis_view.py` — anak tab 🧮.
- `deviasi_view.py`, `in_selisih_view.py`, `rincian_po_view.py`.

**FIX tambahan anak tab Tanpa Harga** — peta `NOHARGA_COL_TO_DF`
resolve 3 kolom **TAMPILAN** → kolom df (`'Kategori'`→`'KATEGORI'`,
`'Kuantiti Deviasi'`→`'Qty Deviasi'`, `'Keterangan'`→`'Harga Tampil'`)
yang dulu **skip senyap** (nama tidak pernah match → popup "Tidak ada
nilai yang bisa difilter" + loop filter `_render_noharga` melewatkan
kolomnya). `_nh_col_values` + `_nh_format_col_series('Keterangan')`
kini mengembalikan nilai sesuai tampilan tabel.

### Test §101 (regression — 6 asersi)
Helper `filter_disp_mask` + peta `NOHARGA_COL_TO_DF` diuji langsung:
- (A) `_filter_disp_value`: `'GR '` → `'GR␣'`, `''`/NaN → `'(Kosong)'`.
- (B) **BUG REPRO** "centang semua = baris hilang": seleksi ber-label
  tampilan kini SEMUA lolos (dulu 2/4 terbuang).
- (C) search+Enter `'MLG'`: hanya 1 baris (anti-regresi).
- (D) seleksi `'(Kosong)'` match sel kosong (dulu tak pernah cocok).
- (E) `sel=None` → semua lolos.
- (F) `NOHARGA_COL_TO_DF` resolve 6 kolom (3 dulu broken + 3 OK).

## v3.12.0 — TAB ⚖ LAPORAN VERSUS ("poin 1-12 jadi laporan versus, 2 mode")

User: *"yang komparasi laporan yang dua Resto — misalnya BKS gold sama
CGK Pak — itu kan ada di poin 13, dan poin 1 sampai poin 12 itu data
Resto itu sendiri atau resto se-areanya. Nah aku mau sekarang dari
poin 1 sampai poin 12 itu adalah laporan versus. Jadi ada dua mode:
poin 1 sampai 12-nya resto itu sendiri versus area atau versus resto
lain yang banyak, dan mode satunya lagi satu resto itu versus satu
resto lainnya."*

Struktur 13 poin MIRROR STRUKTUR KOLOM laporan resmi
(`{12+bulan}.{BULAN} {TAHUN}.xlsx`) PERSIS — poin 1-7 = QTY (BOM ·
COM · DEVIASI · WASTE · SUSUT · TRIAL · LOSS SURPLUS), poin 8-12 =
NOMINAL (DEVIASI · WASTE · SUSUT · TRIAL · LOSS/SURPLUS), poin 13 =
KOMPARASI DUA RESTO (pasangan bebas mode — contoh user: `1084.BKSGOL`
"BKS gold" vs `1137.CKGPAH` "CGK Pak").

### Parser — 11 kolom baru v3.12.0 (semua OPSIONAL)
`parse_deviasi_file` kini membawa: `QTY WASTE/SUSUT/TRIAL/LOSS
SURPLUS Lalu`, `NOMINAL WASTE/SUSUT/TRIAL/LOSS/SURPLUS Lalu` (BOM/COM/
DEVIASI + Nominal DEVIASI sudah ada), `AREA` (grup wilayah laporan —
`JAWA BARAT 1` dst), `PENJUALAN` (kumulatif resto s/d cut-off minggu),
`Akun` (COM DEVIASI vs Biaya Packaging). Deteksi exact-match key
ternormalisasi (`'QTY WASTE'` ≠ `'QTY WASTE + SUSUT'` ≠ `'QTY WASTE
TO BOM'`); file lama tanpa kolom → NaN/'' (konsumen lama tak berubah).

### 2 mode pembanding (poin 1-12)
- **Mode 1 — 🏆 vs Area / Banyak Resto**: pembanding `se-Area`
  (otomatis dari kolom AREA resto fokus) atau `Semua Resto Lain`;
  per bahan ditampilkan Σ · rata-rata/resto · median + Δ (A −
  rata-rata) + % ((A−rata-rata)÷|rata-rata|×100 — mirror rumus Persen
  Kenaikan tab 🧮). Statistik grup dihitung atas resto PEMBAWA bahan
  itu saja (mirror semantik 'Beda dari Resto Lain' v3.11.59 —
  non-carrier tidak menyeret rata-rata).
- **Mode 2 — 🆚 1v1**: nilai resto fokus vs resto pembanding per bahan
  + selisih + %; sisi tanpa baris bahan = 0 (resto tidak membawa
  bahan itu; tampil '-').

Minggu = cut-off laporan (default TERAKHIR); bulan = TERBARU dari
multi-file yang digabung app.

### Kejujuran satuan (anti-nonsense)
QTY antar-bahan TIDAK dijumlahkan (satuan campur GR/PCS/PACK/BOTOL) —
baris TOTAL hanya ukuran NOMINAL Rp; sel TOTAL QTY = '-'. Poin 13
skor: 5 ukuran nominal + PENJUALAN + % NOM DEVIASI ÷ PENJUALAN.

### Export Excel (💾 — semua 13 poin satu sheet)
Angka MENTAH (bisa dihitung di Excel; format `[Red](#,##0)` mirror
konvensi export pivot); kolom % disimpan RASIO 0..1 dgn format
`0.0%`; baris TOTAL tebal; tulis atomik (tmp + os.replace).

### Integrasi
Tab baru grup Analisis (setelah 💰 Nominal Deviasi); `_tab_views` 7
entry; pelanggan baru `_notify_lalu_consumers` (ganti file laporan →
`on_lalu_file_changed` → payload cache basi → refresh/dirty);
`primary_tree()` utk router roda; label lengkap + grup + hint
statusbar + Ctrl+1..9.

### Verifikasi (bukti eksekusi, bukan klaim)
- `test_ui_redesign.py` **§100** (14 cek): fixture 4 resto × 2 area ×
  3 bahan × 2 minggu × 2 bulan — angka TANGAN (Σ/rata²/median/Δ/%),
  sisi-tanpa-bahan=0, pengganggu minggu/bulan terlewat, urut |Δ NOM|,
  TOTAL Rp-only, degrade (resto tak dikenal, df tanpa kolom baru);
  **REAL 20.AGUSTUS 2026.xlsx**: `se-Area JAWA BARAT 2 · 51 resto`
  TOTAL A=37.595.486,18 · Σ=965.866.635,25; `Semua Resto Lain · 339
  resto` rata²=5.240.741,64; BKSGOL vs CKGPAH %NomDev÷Penj 2,04% vs
  0,32% — semua diverifikasi INDEPENDEN via groupby terpisah.
- View wiring: combo resto/minggu/mode/pembanding, render cache tanpa
  recompute, heading dinamis (label resto mentah), minus merah
  per-cell, export → openpyxl (13 section + TOTAL numerik + % rasio).
## v3.11.59 — AUDIT FORMULA SEMUA TAB ("cek formula atau rumus di semua tab sesuai gak?") → 13 fix terbukti

Audit mendalam rumus SETIAP tab (Pivot · Deviasi GR/PCS · Rekap Selisih
IN · Nominal Deviasi · Follow Up · Rincian PO · Saldo Minus/Kronis) +
pipeline fondasinya (append1 · running stock · rekap mentah · 3224/4205/
4217/9901/2205 · konversi satuan · fn_audit) — semua temuan DIBUKTIKAN
dengan eksekusi kode asli (bukan spekulasi) sebelum diperbaiki:

### Fix 1 (HIGH) — Rumus COM tidak konsisten 3-implementasi → kini KANONIK
Tiga implementasi `COM(t) = basis + IN − BK − SO` saling mengklaim
identik tapi menghasilkan **3 nilai berbeda untuk input yang sama**
(bukti: SO(2)=100, IN(5)=50, SO(5)=90 + pasangan lain aktif tgl 3&4 →
fn_audit **+60** · deviasi_popup **absent** · pivot lama **−40**):
- **pivot_view `_compute_com`** (baris "6.PEMAKAIAN (COM)" tab 🧮):
  fallback series SEMUA-NOL membuat pasangan **tanpa** baris SALDO AWAL
  dianggap SA=0 → `has_sa_t1` selalu True → base-0 **palsu** di t=1
  (bukti: tanpa SA + SO(−31)=40, SO(1)=45, IN(1)=5 → COM(1)=−40,
  seharusnya **0**) & fallback "SO(t−1) bulan lalu" yang dijanjikan
  docstring = DEAD CODE; t>1 tanpa presence-awareness → COM sampah utk
  tanggal yang SO-nya tak direkam. Fix: pivot dibangun TANPA fill_value
  (kehadiran baris asli terlihat via NaN; pivot display tetap identik
  sel-per-sel) + port semantik kanonik `_compute_com_series`: t=1 base
  = SA(1) → **SO penutupan bulan lalu** (kolom negatif terakhir yang
  merekam SO) → 0; t>1 base = SO **wajib terekam** di kolom global
  sebelumnya, miss → NaN (tampil kosong).
- **fn_audit** (kolom "Qty COM" + KPI com_minus tab 📤): basis = SO
  **baris aktivitas pasangan sendiri** yang lebih lama (gap-skipping)
  alih-alih kolom global sebelumnya — klaim komentar "PERSIS formula
  pivot" palsu. Fix: mirror `_compute_com_series` (union tanggal
  aktivitas global; basis hanya bila SO pasangan terekam persis di
  tanggal global sebelumnya; miss → NaN, tak menghitung com_minus;
  jangkar t=1 "Qty SO Kemarin" SA 42.17/penutupan v3.10.1 utuh).
- 5 asersi test_ui_redesign yang mengunci perilaku penyimpang lama
  (KOPI/SUSU t5 −100/−80, com_minus 2) di-update ke basis kanonik
  (NaN/NaN, com_minus 0 — **terverifikasi paritas 2-arah** dengan
  `_compute_com_series` atas fixture yang sama).

### Fix 2 (P1) — Popup Deviasi (double-click) mengabaikan mode saldo sistem 42.17
Popup per-tanggal menghitung `Deviasi = SO − Saldo Akhir(running-stock)`
dan berkomentar "identik kolom Deviasi tabel utama" — **klaim palsu** di
mode default "4217": tabel menimpa Sistem dengan snapshot folder
'6. 42.17' (bukti: tabel Sistem=999/Deviasi=−909 vs popup Saldo=60/
Deviasi=30). Fix: `build_popup_rows`/`show_deviasi_popup` menerima
`saldo_sistem_map`+`saldo_sistem_mode` (kunci normalisasi persis tabel);
baris **tanggal H** ditimpa nilai sistem 42.17 → Deviasi baris H kini
PERSIS kolom Deviasi tabel; baris tanggal lain tetap running-stock
harian; mode "pivot" → perilaku lama.

### Fix 3 (P2) — "Beda dari Resto Lain" terkontaminasi lintas-satuan GR↔PCS
Pembanding dikelompokkan per Nama Barang TANPA satuan atas pivot shared
GR+PCS → baris PCS resto lain (yang bahkan **tak tampil** di tab GR)
menjadi pembanding + resto sama dihitung 2× (bukti: label R1 GR PADAM
karena 3 baris PCS resto lain). Fix: pembanding wajib **sama satuan**
dengan baris analisa + resto dihitung **UNIK** (dedup; resto baris
analisa dikecualikan) — benar untuk kedua tab GR & PCS.

### Fix 4 (HIGH) — Tab 💰 Nominal Deviasi mengabaikan mode saldo sistem
`hitung_nominal_pairs` **selalu** menimpa Qty dengan SO_H − saldo 42.17
bila peta terisi (tanpa cek mode) — user pilih mode "Pivot" di tab 📦 →
dua tab menampilkan deviasi BERBEDA utk pasangan sama (bukti: GR −20 vs
Nominal −10; −84 vs −60) — persis kelas keluhan yang v3.11.8 klaim
sudah tuntas. Fix: parameter `saldo_sistem_mode` (default "4217",
pemanggil lama aman) — override hanya mode "4217"; NominalRestoView
kini **subscribe** `SharedSaldoSistemMode` (pola saldo_minus_view:
baca mode awal + listener + unsubscribe Destroy) & meneruskan mode ke
tabel utama + anak tab Tanpa Harga → tab 🧮 konsisten dgn 📦/🧩.

### Fix 5 (P1) — Rekap Selisih IN: rentang tanggal dua-negatif → TABEL KOSONG
`_on_tanggal_change` swap **numerik** (`if s > e`) membalik makna rentang
bulan-lalu: input −25 s/d −31 ("25•..31•") ditukar jadi (−31,−25) →
filter kronologis 0 baris (bukti: semua kombinasi dua-negatif kosong).
Jalur export sudah benar sejak v3.11.1 (kunci kronologis) — handler UI
terlewat. Fix: swap memakai `tgl_chrono_key` (mirror export persis).

### Fix 6 (P1) — Peta sa/bk (main.py) kunci RAW vs lookup fn_audit ternormalisasi
`_extract_append1_maps` membangun peta kunci RAW sementara lookup
`_attach_so_kemarin`/blok COM memakai kunci kanonik (upper+rapat-spasi)
→ nama mixed-case/spasi-ganda (nyata: "GULA  MERAH") **miss senyap** →
Qty SO Kemarin/BK salah (bukti: BK 20 dianggap 0 → COM −80 vs −90).
Fix: kunci peta dinormalisasi helper yang sama persis dgn sisi lookup.

### Fix 7 (MED — diakui CHANGELOG v3.11.35 sebagai P1 yang belum difix) — po_keterangan kunci campuran RAW×kanonik
(1) `item_3224`/`in32`/`in99` RAW vs data append1 kanonik → label
**"Potensi PO belum dibuat" MENYALA PALSU** utk pasangan ber-ejaan drift
(bukti: "Air Mineral 600ML" vs "AIR MINERAL 600ML" → in32 miss →
dianggap 0 padahal PO sudah dibuat & diterima). (2) `po_nomor_map_3243`
/`po_status_map_3243`/`po_nomor_map` kunci RAW ("1370.mlgpar"→"mlgpar"
≠ "MLGPAR") → Nomor/Status PO **kosong** utk pasangan drifted (contoh
nyata v3.11.34). Fix: normalisasi `norm_nama_barang_key`/`norm_nama_
resto_key` **kedua sisi** utk 4 peta + lookup tipis.

### Fix 8 (MED-HIGH) — Follow Up: auto-resolve palsu + kunci RAW + export + heading
(a) `auto_resolve_pending` menandai SELESAI bila `3.DEVIASI@h == 0`
padahal snapshot diambil dari basis 42.17 (mode default) → **auto-DONE
palsu** tiap re-run padahal tab Deviasi & kolom Deviasi follow-up masih
−50 (bukti eksekusi). Fix: syarat **basis konsisten** — snapshot.sistem
harus == saldo running revisi di H (epsilon 1e-6); beda basis (42.17) →
tetap menunggu (resolusi manual). (b) kunci pasangan RAW → snapshot lama
pra-v3.11.10 ("Ayam Broiler") vs data revisi kanonik ("AYAM BROILER") →
auto-done "pasangan tidak ada lagi" PALSU. Fix: normalisasi kedua sisi.
(c) Export Keterangan menulis segmen ANALISA tanpa prefiks "Analisa: "
(regresi ambigu FIX 6d1-04 di UI). Fix: export memakai `_cek_display_
text` yang sama. (d) Heading kolom T-2..T+2 = `h_ref+offset` mentah →
label "−1"/"0" di H≤2 padahal kolom itu saldo penutupan bulan lalu.
Fix: heading bulan-lalu "31•"/"30•" (kunci penutupan = tanggal negatif
terkecil ber-baris 1.SO, mirror `_closing_key` deviasi_view) + fallback
"lalu"; export ikut.

### Fix 9 (LOW-MED) — fn_2205: resto string-kosong lolos → pasangan hantu
`dropna` saja — pelanggan "X ()" menghasilkan resto `""` → baris OUT
masuk pivot sebagai pasangan `(barang, '')` (docstring menjanjikan
dibuang; semua reader lain memfilter `str.strip() != ""`). Fix: mirror
pola reader lain.

### Fix 10 (LOW) — Rincian PO: baris TANPA Nomor # hilang senyap
`groupby("Nomor #")` default dropna=True → baris PO tanpa nomor lenyap
dari tabel & grand total (bukti: 4 baris → tampil "2 PO · 3 dari 4",
grand total 17 seharusnya 24). Fix: `dropna=False` + label induk
"(Tanpa Nomor)" + jalur filter ⧩ #0 ikut memetakan NA.

### Fix 11 (MED) — Saldo Minus/Kronis: `fill_value=0.0` MENGARANG saldo 0
Pivot per (pasangan × tanggal) memfabrikasi sel 0 utk tanggal tanpa
baris → `Max Qty`/`Tipe` salah (bukti: pasangan terekam t3=−5 & t5=−2 →
Max Qty 0.0 seharusnya −2; Tipe Fluktuatif seharusnya Konsisten —
kontra docstring sendiri). Fix: pivot TANPA fill_value; Min/Max/Tipe/
Frek hanya atas tanggal TEREKAM (Durasi tetap kalender; override 42.17
tgl H tetap bekerja; deteksi minus tak berubah).

### Fix 12 (LOW) — `fmt_harga_id` membuang tanda negatif
`av = abs(v)` tanpa mengembalikan tanda → harga negatif (Nilai Saldo
Akhir negatif ÷ Qty) tampil positif. Fix: negatif dalam kurung
"(1.825,50)" — konsisten `_fmt_num`.

### Fix 13 (LOW) — "barang tak ada di 41.09" vs "harga 41.09 kosong" tak terbedakan
`lookup_harga_pair` mengembalikan tuple identik utk dua kasus berbeda →
keterangan anak tab Tanpa Harga selalu "barang tak ada di 41.09" &
cabang "harga 41.09 kosong" dead code — melanggar janji docstring
`fn_4109.build_harga_map`. Fix: sentinel label khusus (bentuk tuple
3-elemen dipertahankan — pemanggil luar aman) + `_noharga_ket`
menerjemahkan keduanya benar.

### Yang TERVERIFIKASI BENAR (tak diubah)
Running stock `SA+Σ(IN−OUT−BK)`; `3.DEVIASI = SO − SALDO AKHIR`;
`7.Selisih IN = BM − IN`; jendela SO bulan-lalu −25..−31 & IN 5-hari-
terakhir (32.24/4205 lalu) tanpa off-by-one; konversi satuan arah benar
(qty×rasio; harga `harga41 × rasio_rekap ÷ rasio_41`); `Nominal =
harga × Deviasi` konsisten lintas tab; kunci penutupan bulan-lalu;
presence-awareness append1; dedup 9901; whitelist 42.17 versi-toleran;
pembanding SO tanggal 1 = SO bulan lalu; PO Menunggu konversi satuan
terkecil; semua ambang CEK (Drastis/Manual/ACR/COM configurable);
urutan & prioritas label CEK; format angka Indonesia.

### Verifikasi
`test_ui_redesign.py` **1630 PASS / 3 FAIL** — 3 gagal zoom pre-existing
(identik baseline `git stash` pada tree bersih, tak terkait formula);
`test_mock.py` e2e pipeline **ALL TESTS PASSED**; sanity eksekusi per
fix (probe sintetik kode asli) semuanya PASS sebelum/validasi sesudah.

## v3.11.58 — DEEP AUDIT "mapping manual di config" (KategoriManual) → 5 fix

User: *"mapping manual di config coba deep audit"*. Audit penuh alur
KategoriManual (config.json → UI tab ⚙️ Config → pipeline append1 LANGKAH 5d
→ semua view konsumen KATEGORI) menemukan 5 bug terbukti:

### Fix 1 — Key `app_map` daftar 42.17 tidak kanonik → "Kategori (app)" kosong palsu (P1)
`_kategori_4217_rows` membangun `app_map` dengan key **strip+upper**
(spasi ganda dipertahankan) padahal lookup-nya `_kat_norm` = **upper +
rapat-spasi** (konvensi kanonik sejak v3.11.35). Nama ber-spasi ganda di
append1 (`"GULA  MERAH"`) → key `"GULA  MERAH"` ≠ lookup `"GULA MERAH"` →
miss senyap → kolom **"Kategori (app)" kosong padahal barang ber-kategori**
→ barang salah ditandai "tanpa kategori (perlu identifikasi)" (baris amber,
urutan atas) → user terpancing membuat mapping manual redundan. Kelas bug
sama persis dgn yang difix v3.11.35 untuk `_kat_norm` — tapi blok ini
luput. Fix: key pakai `norm_nama_barang_key_series` (paritas lookup +
LANGKAH 5d pipeline).

### Fix 2 — Tab "Rekap Selisih IN" terlewat instant-apply v3.11.44 (P1)
`_apply_kategori_manual_live` hanya me-refresh deviasi GR/PCS · pivot ·
nominal — **in_selisih_view tidak dipanggil** (dan tidak punya
`on_kategori_manual_changed`). Padahal tab ini punya kolom KATEGORI
(dibangun dari `_kategori_map` sekali per data), filter ⧩ default
"Deviasi (COM + Packaging)", dan `_cached_base` berbasis **identitas
objek** (`is not data`) — mutasi in-place append1_df tidak pernah memicu
recompute → kategori + filter + baris analisa tab ini **basi sampai re-run
pipeline penuh**. Keluhan asli user v3.11.44 menyebut "*dan mungkin di tab
lainnya juga*" — tab ini terlewat oleh fix tersebut. Fix: method
`on_kategori_manual_changed` baru (invalidasi `_kategori_map` +
`_cached_base*` + re-apply default KATEGORI + refresh/dirty — mirror pola
deviasi_view) + view didaftarkan di loop refresh app.

### Fix 3 — HAPUS mapping: kolom "Kategori (app)" menampilkan nilai manual yang sudah dihapus (P2)
Live-apply memutasi `append1_df` in-place, tapi HAPUS tidak pernah revert
("nilai kategori otomatis pra-manual tidak tersimpan di memori"). Setelah
hapus, `efektif = km_norm.get(...) or app_map.get(...)` — km_norm kosong,
app_map masih memuat **nilai manual stale** → UI menampilkan nilai yang
sudah dihapus seolah kategori efektif (user kira hapus tidak bekerja).
Fix: **snapshot pra-manual per sesi** (`_kat_pra_manual`, first-seen per
nama, diisi `_apply_kategori_manual_live`) + `_kategori_revert_manual_live`
memulihkannya saat HAPUS + refresh card/view. Alur identify→edit→hapus
dalam satu sesi kini sepenuhnya instant dan benar; mapping yang dibakar
pipeline di sesi sebelumnya (snapshot tak ada) → degrade ke perilaku lama
dengan pesan log jujur.

### Fix 4 — Penanda BARU hilang dini: diserap/dihitung ulang setiap refresh card (P3)
`_refresh_kategori_manual_card` memperluas `kategori_seen.json` di SETIAP
refresh — termasuk refresh akibat aksi identify/edit/hapus mapping — LALU
menghitung ulang penanda BARU dari file yang sudah diperluas → penanda
BARU barang run ini **hilang begitu user melakukan aksi mapping apa pun**
(padahal alur naturalnya justru: lihat barang BARU → identifikasi satu
per satu — di tengah alur itu penanda lenyap). Fix: acuan BARU = seen
**saat run** di-cache per data run (`_kat_seen_at_run`); perluasan file
seen hanya sekali per run (frame `kategori_4217_df` berganti). Semantik
antar-run utuh: nama tak berulang BARU di run berikutnya.

### Fix 5 — Teks status card basi: "diterapkan mulai run pipeline berikutnya" (P3)
Sejak v3.11.44 mapping LANGSUNG diterapkan instant, tapi status card masih
menyuruh user menunggu re-run — menghidupkan kembali kebingungan akar
keluhan ("kok sama aja? tidak terjadi apa apa"). Fix: teks jujur —
"mapping/edit/hapus LANGSUNG diterapkan ke tab aktif (deviasi GR/PCS ·
pivot · nominal · rekap selisih IN) dan permanen di run pipeline
berikutnya".

### Repair test suite (pre-existing, terbukti via `git stash` pada tree v3.11.57 bersih)
- **test_mock.py crash total sejak v3.11.45**: 2 asersi `kategori_multi_
  values` masih mengunci return pra-v3.11.45 (2 nilai rekap) padahal
  v3.11.45 menambah 2 STEM bentuk pendek ('COM DEVIASI', 'Biaya
  Packaging') supaya mapping manual bentuk pendek lolos seleksi default —
  asersi tak pernah di-update. Kini mengunci kontrak `KATEGORI_GABUNGAN_
  VALUES` (2 rekap + 2 stem, label kanonis + lowercase legacy).
- **§92-F8 kontrak penanda BARU di-update** mengikuti Fix 4: penanda
  BERTAHAN sepanjang data run (refresh akibat aksi mapping tak
  menghilangkan) + tetap TIDAK berulang antar-run (semantik asli utuh);
  + asersi status ke-2 dibaca sebelum refresh run-ke-3.
- **README root headline** → v3.11.58 (kontrak §76l).
- 3 fail zoom/resize/toolbar yang tersisa = pre-existing lingkungan
  (Xvfb tanpa window manager — identik di tree bersih v3.11.57:
  1630 PASS / 3 FAIL; tree v3.11.58: 1630 PASS / 3 FAIL — regresi nol).
- Smoke fungsional app asli (fixture §92): **14/14 PASS** — FIX1 katapp
  spasi-ganda terisi · FIX2 cache in_selisih ter-invalidasi + refresh ·
  FIX4 identify→live-apply→hapus→revert pra-manual utuh · FIX5 BARU
  bertahan + seen tak diperluas refresh ke-2.

## v3.11.57 — FIX pra-pipeline: nilai KETIK tanpa Enter terbuang senyap

User: *"cek juga kenapa kolom H sebelum proses pipeline aku isi 5 misalnya
kok di tab deviasi gr dan pcs tetap 25 mendeteksi tanggal terdekat? harusnya
misal aku setting sebelum pipeline 5 itu juga ganti 5"*.

### Root cause (terbukti — repro app ASLI + Xvfb: uncheck Auto → ketik 5 → klik MULAI tanpa Enter → state tetap 25; kontrol "dengan Enter" → 5)
Spinbox kartu Pra-Pipeline (v3.11.56) hanya punya DUA jalur commit:
`command=` (HANYA klik panah ▲▼) dan `bind("<Return>")` (HANYA Enter).
Tidak ada `<FocusOut>` dan `_start_pipeline` tidak me-flush — alur natural
user **"ketik 5 → langsung klik 🚀 MULAI PROSES"** membuang nilai secara
SENYAP. Lebih parah: kartu tetap MENAMPILKAN "5" (StringVar berubah saat
mengetik) padahal state H masih 25 — UI menampilkan nilai yang TIDAK
dipakai. Akibat: H terkunci di nilai deteksi saat uncheck Auto (7/14/25)
→ `load_data` menjaga kunci → tab 📦 Deviasi GR & 🧩 Deviasi PCS menampilkan
snap tanggal terdekat (25), bukan 5 yang user minta. Bukti: kontrol
"dengan Enter" menghasilkan 5 — satu-satunya perbedaan = commit.

### Fix
- **`<FocusOut>` commit** di SEMUA 6 spin pra-pipeline (H, ACR, COM,
  Drastis, Manual, Kronis) via `_on_pre_focusout(which)` — commit SENYAP:
  teks tak valid/di luar rentang → balik ke nilai state tanpa dialog
  (FocusOut tidak boleh memicu messagebox modal — fokus berperebutan →
  FocusOut berantai). `_pre_float(..., silent=True)` untuk jalur ini.
- **`_flush_prepipeline_card()`** dipanggil di `_start_pipeline` SETELAH
  semua guard (jalur tombol 🚀, F5, ↻ Refresh Sumber) — jaring pengaman:
  nilai ketik DIJAMIN terpakai run INI walau fokus tidak pernah keluar
  dari spin. Kontrak kartu "set sekali → proses" kini penuh: apa yang
  tertulis di kartu saat MULAI ditekan = yang dipakai render pertama.
- **Guard mode Auto** di `_on_pre_h_change`: checkbox Auto tercentang →
  flush/FocusOut TIDAK mengunci preset dari teks sisa spin (mode Auto =
  tanpa preset, deteksi dinamis utuh).

### Repair test suite (pre-existing, ditemukan saat verifikasi fix)
Suite `test_ui_redesign.py` **CRASH total sejak v3.11.53** (AttributeError
`_dev_bulanan_mode` — API mode-auto dihapus v3.11.53 tapi cek §95-D tak
diupdate; kegagalan bawahnya tertutup crash) + 13 cek stale tertinggal
era v3.9.x–v3.11.8. Kini: **1630 PASS / 3 FAIL** (3 sisanya dependen
lingkungan sandbox Xvfb — clamp layar 1280×900 + metrik font "times";
identik gagalnya di HEAD pra-perubahan ini, hijau di mesin Windows asli).
- §95-D1–D4/D8: kontrak baru mode manual-only (tanpa
  `_dev_bulanan_mode`/`_auto_load_lalu`/SegmentBar; `DeviasiBulananMode`
  tak ditulis lagi).
- §94-E1/§95-D7/§96-D3/§96-D5: fixture file JULI → `19.JULI 2026.xlsx`
  (konvensi prefix 12+bulan v3.11.52).
- §60/§65-F1: `kategori_multi_values` kini 4 nilai rekap+stem (v3.11.45).
- §92-F4: `_kategori_values` nilai rekap kanonik di depan (v3.11.45).
- §63 E2E anak tab: 4 anak tab (+ Saldo Sistem Minus v3.11.42, Analisa
  Kronis v3.11.47).
- Cek versi: hard-pin "3.11.39" (stale 17 versi) → konsistensi
  APP_VERSION ↔ entri teratas CHANGELOG; headline README root+app
  disinkronkan ke v3.11.57.
- App: `_PIPELINE_WARN_RE` + `detect_data_period` (warning fallback
  periode v3.11.9 luput dari pola → tak terhitung `_schema_warnings` —
  kontrak §82b-1).

## v3.11.56 — Pra-Pipeline "set sekali" + deep-link lintas tab + UX (U2–U6)

User: *"kerjakan U2,U3,U4,U5,U6 dan sekarang aku bisa set kolom H atau key
sebelum pipeline biar gak nunggu loading 2x. Pokok nya semua aku bisa set di
awal dulu terus proses pipe line biar gak nunggu 2x"* (U1 — entry Follow-Up
di tab Kronis/Saldo Minus/Audit — TIDAK diminta, di-skip sesuai konfirmasi).

### 1. KARTU PRA-PIPELINE (tab 🚀 Proses) — fitur inti
- Kartu baru **"Pra-Pipeline — set sekali, render pertama langsung pakai"**
  berisi SEMUA parameter analisa yang dulu baru bisa diatur SETELAH pipeline:
  **Tanggal H** (spin + checkbox *"Auto (deteksi dari data)"*), **Ambang ACR
  to BOM**, **Ambang COM ±**, **Ambang Drastis ±**, **Ambang Manual ×**,
  **Saldo Sistem** (42.17/Pivot), **Kronis ≥** (threshold Frek Minus anak
  tab Analisa Kronis).
- **Mekanisme H preset**: `SharedTanggalH.lock_preset(h)` / `clear_preset()`
  (persist `settings.json` key `h_preset`) — `DeviasiView.load_data` TIDAK
  lagi men-snap H ke tanggal SO terakhir data selama preset terkunci →
  render pertama pipeline LANGSUNG memakai H pilihan user, tanpa
  "load pipeline → set H → reload" 2×. Checkbox Auto = perilaku lama utuh.
- Ambang/mode memakai shared state yang SAMA dengan spinbox kartu Filter
  tab 📦/🧩 (sinkron 2 arah — listener) + persist settings.json
  (`drastis_ambang_pct`, `manual_ambang_ratio`, `kronis_threshold`).

### 2. U6 — ambang Drastis & Hitung Manual configurable
- Dulu HARDCODED di compute CEK: Turun Drastis `< 50%`, Naik Drastis
  `> 150%`, Hitung Manual `|SO−W|/|W| > 1.3`. Kini
  `SharedDrastisAmbang` (5–95%) + `SharedManualAmbang` (1,05–5,0) — spinbox
  kartu Filter kedua tab Deviasi + kartu pra-pipeline; ganti = invalidasi
  `SharedPivotCache` + recompute kedua tab (pola ACR/COM v3.9.21/v3.11.12).
  Default 50/1.3 = perilaku lama PERSIS. Label **Beda Tanggal TIDAK ikut**
  (port formula VBA sheet user — kontrak tetap 150%).

### 3. U2 — deep-link navigasi lintas tab
- `DeviasiView.focus_pair(resto, barang)`: reset filter tabel → pasang
  filter kolom Resto/Nama Barang programatik
  (`HeaderFilterGroup.set_selected`) → render → pilih + gulir ke baris
  pasangan (`render_done` → `_consume_pending_focus`; pesan jujur bila
  pasangan tak ada di mode satuan GR).
- Context menu **klik-kanan → "🔎 Buka … di 📦 Deviasi GR"** di tab
  📤 Rekap Selisih IN + anak tab Saldo Sistem Minus & Analisa Kronis +
  tabel per-resto 💰 Nominal Deviasi (resto-saja).
- `app._go_to_deviasi` / `_open_kronis_subtab` (tab 💰 → anak tab Analisa
  Kronis) + `_go_to_tab` (generalisasi `go_to_proses` v3.9.59).
- `AnalisaKronisView.set_threshold()` + `initial_threshold` (pra-pipeline);
  ✕ Reset kembali ke nilai AWAL (bukan konstan 3).

### 4. U3 — Panel Ringkasan hasil pipeline (tab 🚀 Proses)
- Muncul setelah run sukses: stats data (baris/resto/barang + badge H
  preset/auto) · KPI audit (OK/CUT-OFF/DEVIASI MURNI/COM minus) · Follow Up
  aktif · distribusi label CEK (lazy — terisi saat pivot 📦 sudah dihitung,
  disegarkan tiap kembali ke tab Proses) · tombol deep-link ke 5 tab analisa.

### 5. U4 — navigasi keyboard Ctrl+1..9
- Lompat LANGSUNG ke tab ke-n (9 tab). Melengkapi Ctrl+Tab traversal;
  Ctrl+0 tetap reset zoom — tanpa bentrok (Ctrl+F/R/± sudah terpakai).

### 6. U5 — slot hint StatusBar
- `StatusBar.set_hint(text)` (kiri badge versi, ikut dihitung potongan
  status kiri): petunjuk pintasan kontekstual per tab aktif
  (`_on_tab_changed` → `_update_status_hint`) — discoverability tanpa
  dokumentasi terpisah.

## v3.11.55 — FIX AttributeError `'StockMonitorApp' object has no attribute 'after'`

User: log `Exception in Tkinter callback` saat klik tombol 📂 "Pilih file deviasi bulan lalu" di tab Nominal Deviasi.

**Root cause:** `app.py:_load_lalu_paths` (line 6389) memanggil
`run_async(self, ...)` — `self` adalah instance `StockMonitorApp`, **plain
class wrapper** (bukan `tk.Misc`), tidak punya `.after()` / `.master` /
`.winfo_exists()`. Helper `run_async` → `_poll_host(widget)` di widgets.py
naik rantai `.master` utk cari Tk root; karena `StockMonitorApp` tidak punya
`.master`, `_poll_host` return controller itu sendiri → `host.after(70, poll)`
→ `AttributeError`.

**Mengapa baru muncul sekarang:** Bug sudah ada sejak `run_async` ditulis,
tapi jalur manual ini selalu early-return sebelum v3.11.52 (pattern file
hardcode `"20."` → file tidak ketemu → no-op senyap). v3.11.52 memperbaiki
pattern jadi `{12+month}.{BULAN} {TAHUN}` → file bisa ketemu; v3.11.53
menghapus auto-load (hanya tombol 📂 manual tersisa); v3.11.54 rapikan repo
→ user pertama kali benar-benar klik 📂 + pilih file valid → `paths` tidak
kosong → `run_async(self, ...)` pertama kalinya dipanggil end-to-end →
exception muncul.

**Fix:** 1-token perubahan — `run_async(self, ...)` → `run_async(self.root, ...)`.
Mirror precedent yang sudah benar di file yang sama (`app.py:6231` export
Excel). 12 caller `run_async` lainnya (view-view) adalah `tk.Frame` /
`tk.Toplevel` subclass — `_poll_host` berfungsi normal, tidak terkena
dampak.

## v3.11.54 — rapikan repo: hapus dead code + README profesional

User: "Rapikan repo, hapus dead code dan read me rapikan lebih professional dan sesuai kondisi aktual"

### Dead code dihapus
- **`app.py:_auto_load_lalu` method** (~80 baris) — dead code sejak v3.11.53 (call dihapus dari `_on_pipeline_done`, method tetap utk backward-compat). Sekarang dihapus sepenuhnya (gak ada caller lagi).
- **`app.py:_dev_bulanan_mode` method** — SELALU return "manual" sejak v3.11.53, gak dipanggil mana pun. Dihapus.
- **`app.py:_dev_bulanan_last_cfg` attribute** — defined `= None` di `_build_config_tab` tapi gak pernah dibaca. Dihapus.
- **`bench_views.py` script** — referensi `_compute_audit` (sudah dihapus v3.11.30 saat tab 📋 Laporan Deviasi dibongkar). Script broken, tidak dipakai CI/test. Dihapus.
- **Komentar basi** referensi `_auto_load_lalu`, `DeviasiBulananMode='auto'`, `20.{BULAN}` (pattern lama) — diupdate jadi kondisi aktual (`12+month.{BULAN}`, "diisi tombol 📂 di tab ⚙️ Config").

### README dirapikan profesional
- Struktur jelas: **Fitur Utama** · Persyaratan · Cara Pakai · Tab Data · Interaksi Tabel · Struktur Kode · Testing · Build EXE · Konfigurasi · Versi · Lisensi
- **Fitur Utama** ditambah — highlight 9 fitur kunci (pipeline, 9 tab, analisa CEK, saldo minus, analisa kronis, file bulan lalu manual, tooltip, persistensi, DPI-aware)
- **Tab Data** diupdate — 9 tab actual dgn emoji + deskripsi singkat per tab (termasuk sub-tab Saldo Sistem Minus + Analisa Kronis di Nominal Deviasi)
- **Cara Pakai File Deviasi Bulan Lalu** — section baru dgn 5 langkah (pattern `12+month.{BULAN}` dijelaskan)
- **Interaksi Tabel** — tambah tooltip hover cell panjang
- **Struktur Kode** — tree lengkap `src/` dgn deskripsi per file (20+ file ui/ + 12+ file pipeline/)
- **Konfigurasi** — tabel `config.json` + `settings.json` keys dgn deskripsi (RootPath, Folders, Sheets, KategoriBarang4217, DeviasiBulananFolder/Jumlah, DpiAware, acr_threshold, com_ambang_pct, saldo_sistem_mode, KategoriManual)
- Hilangkan referensi `tab 📋 Laporan Deviasi` (dihapus v3.11.30)
- Hilangkan mention "auto-load" (dihapus v3.11.53)

### Verifikasi
- compileall src/ OK · ruff: 18 errors = baseline (no regression)
- Semua import OK (`from src.ui.app import APP_VERSION` = 3.11.54)
- APP_VERSION → 3.11.54; README "Versi terkini: v3.11.54"

## v3.11.53 — HAPUS auto-load deviasi bulan lalu (user: "program jadi not responding waktu load deviasi. hapus auto file deviasi bulan lalu")

User: "program jadi not responding waktu load deviasi. kalau gitu aku pakai pilih file manual aja. hapus auto file deviasi bulan lalu"

**Root cause not responding:** `_auto_load_lalu` dipanggil di `_on_pipeline_done` (line 5566-5567) → parse file deviasi bulan lalu di worker thread → `_notify_lalu_consumers` di main thread → refresh 3 view (Deviasi GR + PCS + Nominal) sync. Tabel besar (892k baris append1) + refresh 3 view bersamaan bisa bekui UI.

**Fix — hapus auto-load sepenuhnya:**
- `app.py:_on_pipeline_done` — hapus `with contextlib.suppress(Exception): self._auto_load_lalu(audit_result)` (line 5566-5567 lama). Pipeline selesai TIDAK otomatis load file deviasi bulan lalu lagi. File deviasi bulan lalu HANYA dimuat via tombol 📂 "Muat Sekarang" di tab ⚙️ Config (manual, saat user butuh saja — gak ada background processing yg bisa bekui UI).
- `app.py:_build_config_tab` — hapus `SegmentBar` mode selector ("🫵 Manual (tombol)" / "⚡ Otomatis pasca-pipeline"). Sekarang HANYA ada tombol "📂 Muat Sekarang". Label ganti "Muat manual:".
- `app.py:_dev_bulanan_load_form` — hapus load `DeviasiBulananMode` dari config (force manual).
- `app.py:_dev_bulanan_save` — hapus simpan `data["DeviasiBulananMode"]` (gak ada mode lagi, key lama di config lama diabaikan).
- `app.py:_dev_bulanan_status_default` — status selalu "manual — muat via tombol (pipeline tidak otomatis memuat)".
- `app.py:_dev_bulanan_mode` — SELALU return "manual" (method tetap ada utk backward-compat kode lama).
- `app.py:_dev_bulanan_save` flash message + log: "mode manual (v3.11.53 — auto-load dihapus, hanya manual)".
- Hapus import `SegmentBar` dari `src.ui.widgets` (F401 unused setelah mode selector dihapus).
- `_auto_load_lalu` method tetap ada di kode (gak dihapus) tapi TIDAK dipanggil lagi dari mana pun — keep utk backward-compat bila kode lain/test masih referensi.

**Backward-compat:**
- `config.json` lama punya `DeviasiBulananMode: "auto"` → diabaikan, gak otomatis load.
- File `20.AGUSTUS` (pattern lama) tetap match (12+8=20).
- Tombol 📂 "Muat Sekarang" tetap berfungsi normal — user klik kapan butuh.

**Verifikasi e2e (5/5 PASS):**
- T1 `_auto_load_lalu` call removed from `_on_pipeline_done` ✓ (grep = 0)
- T2 SegmentBar mode selector removed ✓ (grep = 0)
- T3 `data["DeviasiBulananMode"]` not saved anymore ✓ (grep = 0)
- T4 `_dev_bulanan_mode()` always returns "manual" ✓
- T5 Tombol "📂 Muat Sekarang" tetap ada (manual load still works) ✓
- compileall OK · ruff: 17 errors = baseline (no regression — SegmentBar unused import removed, no new findings).
- APP_VERSION → 3.11.53; README "Versi terkini: v3.11.53".

**Cara pakai sekarang:**
1. Tab ⚙️ Config → kartu "DEV BULANAN" → isi folder + jumlah bulan mundur
2. Klik 💾 Simpan (optional — tombol 📂 baca form saat itu, gak perlu simpan dulu)
3. Run pipeline (Proses) → selesai tanpa auto-load
4. Klik tombol 📂 "Muat Sekarang" SAAT butuh file deviasi bulan lalu → parse async di worker thread → refresh 3 view
5. Kalau gak butuh file bulan lalu, biarkan kosong — pipeline tetap jalan normal

## v3.11.52 — FIX pattern nama file deviasi bulan lalu: prefix 12+month (Jan=13, Okt=22, Agu=20)

User: "ternyata di nama file nya. Januari start dengan angka 13. Jadi 13.JANUARI 2026 dan Oktober menjadi 22.OKTOBER 2026. Perbaiki issue ini"

**Root cause:** `auto_bulanan_paths` (deviasi_file.py) hardcode pattern `"20.{BULAN} {TAHUN}"` — padahal pola asli user pakai prefix nomor urut = `12 + month_number`. Kebetulan untuk Agustus (12+8=20) match dgn "20.", tapi untuk bulan lain (Januari=13, Oktober=22, dll) gak match → file gak ketemu → log "[DEV BULANAN] Auto: belum ada file cocok..." padahal file ada.

**Pattern baru:**
| Bulan | m | prefix = 12+m | Contoh nama file |
|---|---|---|---|
| JANUARI | 1 | 13 | `13.JANUARI 2026.xlsx` |
| FEBRUARI | 2 | 14 | `14.FEBRUARI 2026.xlsx` |
| MARET | 3 | 15 | `15.MARET 2026.xlsx` |
| APRIL | 4 | 16 | `16.APRIL 2026.xlsx` |
| MEI | 5 | 17 | `17.MEI 2026.xlsx` |
| JUNI | 6 | 18 | `18.JUNI 2026.xlsx` |
| JULI | 7 | 19 | `19.JULI 2026.xlsx` |
| AGUSTUS | 8 | 20 | `20.AGUSTUS 2026.xlsx` ← backward-compat match "20." |
| SEPTEMBER | 9 | 21 | `21.SEPTEMBER 2026.xlsx` |
| OKTOBER | 10 | 22 | `22.OKTOBER 2026.xlsx` |
| NOVEMBER | 11 | 23 | `23.NOVEMBER 2026.xlsx` |
| DESEMBER | 12 | 24 | `24.DESEMBER 2026.xlsx` |

**Fix:**
- `deviasi_file.py:auto_bulanan_paths` line 417-418 — ganti `f"20.{_BULAN_NAME[m]} {y}"` → `f"{12+m}.{_BULAN_NAME[m]} {y}"`. Backward-compat: Agustus (12+8=20) tetap match file lama `20.AGUSTUS` tanpa rename. File lama bulan lain (mis. `20.JANUARI`) gak match lagi — user harus rename ke `13.JANUARI` (pola yg benar).

**Verifikasi e2e (5/5 PASS):**
- T1 period Feb 2026 → 1 month back → match `13.JANUARI 2026.xlsx` ✓
- T2 period Nov 2026 → 1 month back → match `22.OKTOBER 2026.xlsx` ✓
- T3 period Sept 2026 → 1 month back → match `20.AGUSTUS 2026.xlsx` ✓ (backward-compat, 12+8=20)
- T4 period Nov 2026 → 2 months back → match `21.SEPTEMBER 2026.xlsx` + `22.OKTOBER 2026.xlsx` (kronologis lama→baru) ✓
- T5 whitespace variant `22. OKTOBER 2026.xlsx` (spasi setelah titik) → match ✓ (FIX v3.11.50 #17 masih kerja)
- compileall OK · ruff: baseline (no regression).
- APP_VERSION → 3.11.52; README "Versi terkini: v3.11.52".

## v3.11.51 — FIX false-positive warning settings.json FileNotFoundError di first run

User log v3.11.50: baris pertama log tab 🚀 Proses berbunyi `[PERINGATAN] Filter persist: gagal membaca settings.json (FileNotFoundError(2, 'No such file or directory')) — kombinasi filter tersimpan TIDAK dipulihkan sesi ini.`

**Root cause:** `_load_filter_state` (app.py:1926) catch `OSError` (yg includes `FileNotFoundError`) dan treat sebagai ERROR — padahal `FileNotFoundError` di first run (file belum dibuat) adalah **expected behavior**. User install baru / pindah folder → selalu lihat warning ini meski tidak ada masalah. Save_filter_state akan create file saat close app pertama kali.

**Fix:**
- `app.py:_load_filter_state` — split `except FileNotFoundError` (silent return None, expected) dari `except (OSError, ValueError, TypeError)` (warning tetap muncul utk PermissionError / JSON korup / dll). Komentar jelas: "file belum ada = first run / install baru / pindah folder. EXPECTED — save_filter_state akan create file saat close app."

**Verifikasi e2e (3/3 PASS):**
- **T1** `FileNotFoundError` → return None, `_FILTER_LOAD_WARNINGS` tetap kosong (no warning) ✓
- **T2** JSON korup → return None, warning muncul `[PERINGATAN] Filter persist: gagal membaca settings.json (JSONDecodeError(...))` ✓ (preserve behavior)
- **T3** Valid settings.json → return dict `{'deviasi_gr': {'kategori': 'Deviasi'}}`, no warnings ✓ (preserve behavior)
- compileall OK · ruff: 22 errors = baseline (no regression).
- APP_VERSION → 3.11.51; README "Versi terkini: v3.11.51".

## v3.11.50 — fix Deviasi Bulan Lalu (13 findings dari audit deep cek)

User: "auto file deviasi bulan lalu ini apakah ada bug? sehingga tidak muncul di tab mana pun? Deep cek dulu" → "fix semua".

Deep audit 2 agent paralel audit end-to-end pipeline Deviasi Bulan Lalu → 17 findings. 13 paling impact-ful di-fix; 4 LOW/defensive skip (comment wording, dead param, race window, AGS typo redundan dgn singkatan lain). **Root cause utama "tidak muncul di tab mana pun": default `DeviasiBulananMode='manual'` + folder hilang → silent no-op tanpa log.**

### CRITICAL fix
- **#1 default mode `manual` silent no-op** (`app.py:_auto_load_lalu`): sebelumnya `if self._dev_bulanan_mode() != "auto": return` TANPA log → user gak tau kenapa kolom 'Dev. Bulan Lalu' kosong. FIX: log jelas "[DEV BULANAN] Mode Manual — auto-load dilewati. Klik 📂 'Muat Sekarang' di tab ⚙️ Config, atau set DeviasiBulananMode='auto' di config.json".
- **#2 `_dev_bulanan_cfg` return None silent** (`app.py:_auto_load_lalu`): folder hilang / config invalid / period invalid → silent return. FIX: log jelas KENAPA cfg None — "folder deviasi bulanan TIDAK ADA / belum dikonfigurasi — '{folder}'" atau "folder '{folder}' ada tapi periode data tidak valid".
- **#3 period fallback pakai jam sistem** (`main.py:detect_data_period`): bila timestamp & Nomor regex gagal, fallback `datetime.now()` → mismatch bila user proses data lama di bulan berbeda → auto_bulanan_paths cari file bulan SALAH. FIX: log WARNING jelas "[WARNING] detect_data_period gagal — fallback periode jam sistem: YYYY-MM. Bila data lama, auto-load file deviasi bulan lalu mungkin miss".
- **#4 STALE `_lalu_file_df` lintas run** (`app.py:_auto_load_lalu` + `_load_lalu_paths`): Run 1 sukses load, Run 2 gagal → `_lalu_file_df` LAMA tetap dipakai consumer (data basi, kolom tetap nunjukkin data bulan lalu yg salah tanpa warning). FIX: clear `self._lalu_file_df = None` + `_notify_lalu_consumers()` di AWAL `_auto_load_lalu` (mode auto) + di `_load_lalu_paths.done` bila semua file gagal parse.

### HIGH fix
- **#5 label tombol "Muat ke Komparasi Sekarang"** (`app.py`): tab Komparasi sudah dihapus v3.11.30! User bingung. FIX: ganti ke "📂 Muat Sekarang".
- **#6 footer popup "(Komparasi)"** (`nominal_resto_view.py:1801, 2275`): referensi tab yg sudah dihapus. FIX: ganti ke "(klik 📂 di tab ⚙️ Config)".
- **#7 `_lalu_loaded = fdf is not None`** (`nominal_resto_view.py:1451`): empty df dianggap "loaded" → popup footer misleading "tanpa pasangan" padahal file kosong total. FIX: `fdf is not None and not getattr(fdf, "empty", True)`.
- **#8 `parse_deviasi_file` empty df after bad_week** (`deviasi_file.py:306-308`): kalau SEMUA baris punya Minggu tak dikenal ("PERIODE 1", "AKHIR") → return `ok=True, df=<empty>` → log "1 file dimuat (0 baris)" menyesatkan. FIX: cek `if out.empty` setelah bad_week filter → return `ok=False` dgn error jelas.
- **#9 `_BULAN_NUM` missing "AGS"** (`deviasi_file.py:43-51`): singkatan umum Agustus "AGS" tidak ada → semua baris August dgn label "AGS" jadi bulan_num=0 → parse rusak. FIX: tambah `"AGS": 8`.

### MEDIUM fix
- **#10 `_notify_lalu_consumers` contextlib.suppress** (`app.py:6322, 6327`): consumer exception senyap, debugging impossible. FIX: ganti ke try/except dgn `print("[WARNING] ...")`.
- **#12 `_lalu_provider()` exception senyap** (`nominal_resto_view.py:1448-1451`): contextlib.suppress(Exception). FIX: try/except dgn log WARNING.

### LOW fix
- **#17 filename whitespace strict** (`deviasi_file.py:auto_bulanan_paths`): "20. AGUSTUS 2026.xlsx" (spasi setelah titik) gak match "20.AGUSTUS 2026" target. FIX: normalisasi `re.sub(r"\s+", " ", base)` + `re.sub(r"\.\s+", ".", base)` di by_base keys + want target — case-insensitive + whitespace-tolerant.

### LOW yang TIDAK di-fix (deferred)
- #11 async race window (table render ~7s sebelum auto-load selesai) — perlu loading chip UI, defer.
- #13 default folder Windows path absolut — by-design (user set sendiri di ⚙️ Config).
- #15 sub-tab "Nominal Deviasi Bulan Lalu" TIDAK ADA — itu KOLOM di tab "Per Resto" + popup drill-down (double-click baris), bukan sub-tab terpisah — by-design.
- #16 dead `anchor` param di loop — false alarm, valid unpacked tuple usage.

### Verifikasi — Xvfb GUI test + e2e pandas (4/4 PASS)
- **T1** `_lalu_loaded = False` ketika provider returns None (sebelumnya True) — FIX #7 ✓
- **T2** `_lalu_loaded = False` ketika provider returns empty DataFrame (sebelumnya True) — FIX #7 ✓
- **T3** label "Muat ke Komparasi Sekarang" sudah dihapus dari app.py (grep = 0) — FIX #5 ✓
- **T4** footer "belum dimuat (Komparasi)" sudah dihapus dari nominal_resto_view.py (grep = 0) — FIX #6 ✓
- Plus e2e pandas: `_BULAN_NUM.get("AGS") == 8` ✓ (FIX #9) · `auto_bulanan_paths` whitespace normalization — 3 variants filename (`20.AGUSTUS 2026.xlsx`, `20. AGUSTUS 2026.xlsx`, `20.  AGUSTUS 2026.xlsx`) all match same target → 1 path returned ✓ (FIX #17).
- compileall src/ OK · ruff: 22 errors = baseline (no regression).
- APP_VERSION → 3.11.50; README "Versi terkini: v3.11.50".

### Catatan ke user (penyebab utama "tidak muncul")
1. **Mode default = `manual`** — kamu harus klik tombol 📂 "Muat Sekarang" di tab ⚙️ Config, ATAU set `DeviasiBulananMode: "auto"` di `config.json`.
2. **Folder config salah / belum di-set** — default `C:\KERJA\1. RESTO\99.TOOLS\DATA BASE DEVIASI\DEVIASI_BULANAN` mungkin gak ada di komputer kamu.
3. **File `20.{BULAN} {TAHUN}.xlsx` harus ada di folder yg dikonfigurasi** — nama PERSIS (sekarang whitespace-tolerant: "20. AGUSTUS 2026.xlsx" juga match).
4. **Kalau file pakai singkatan "AGS" utk Agustus** — sekarang sudah didukung (FIX #9).
5. **Sekarang setiap exit path auto-load kelog jelas** — kamu bisa self-diagnose di tab 🚀 Proses.

## v3.11.49 — FIX regression v3.11.48: tooltip muncul di pojok kiri atas (wm_transient konflik overrideredirect)

User: "tooltip berada di pojok kirii atas?" — regression dari v3.11.48 audit fix #5 (cell_tooltip.py _render_tip).

**Root cause:** v3.11.48 menambahkan `wm_transient(tree.winfo_toplevel())` untuk reliability Linux X11 (audit #5 concern: tip bisa tertutup Toplevel lain). TAPI `wm_transient` pada `wm_overrideredirect(True)` Toplevel **konflik di Windows Tk** — `wm_transient` trigger WM interaction yang reset posisi window ke default (0, 0) → tip muncul di **pojok kiri atas layar**, bukan dekat cursor.

**Fix:**
- `cell_tooltip.py:_render_tip` — HAPUS `wm_transient(tree.winfo_toplevel())` sepenuhnya. Audit #5 concern (tip obscured by other Toplevels in X11) sudah diatasi oleh `self._tip.lift()` saja (line bawah, ditambah v3.11.48) — tidak butuh `wm_transient`.
- Bonus: `wm_geometry(f"+{x}+{y}")` (position-only) → `wm_geometry(f"{w}x{h}+{x}+{y}")` (full geometry format) untuk reliability cross-platform — beberapa Tk version tidak stick dengan position-only format.

**Verifikasi — Xvfb test SUNGGUHAN:**
- Hover cell CEK row_0 di Xvfb :99 → pointer warped ke (500, 129) → tip muncul di **(514, 147)** = pointer + offset (14, 18) — TEPAT dekat cursor, BUKAN (0, 0) pojok kiri atas.
- `assert tip_x > 50` PASS (514 > 50) · `assert tip_y > 50` PASS (147 > 50) · `assert abs(tip_x - expected_x) < 200` PASS (0 < 200).
- compileall OK · ruff: cell_tooltip All checks passed.
- APP_VERSION → 3.11.49; README "Versi terkini: v3.11.49".

**Catatan:** audit #5 v3.11.48 (tip obscured Toplevel lain in X11) adalah concern minor — `lift()` saja cukup. `wm_transient` over-engineering yang malah jadi regression. Pelajaran: jangan tambah `wm_transient` pada `overrideredirect(True)` window — keduanya konflik (overrideredirect = bypass WM; transient = minta WM manage).

## v3.11.48 — deep audit fix (5 agent paralel → 22 findings, 14 fixed)

User: "Deep audit sebar agent dan fix" — 5 agent di-launch paralel audit v3.11.47 (cell_tooltip.py · saldo_minus_view + analisa_kronis_view · nominal_common · nominal_resto_view wiring · deviasi_view tooltip integration). 22 findings terkumpul (2 CRITICAL, 7 HIGH, 5 MEDIUM, 8 LOW). 14 paling impact-ful di-fix; sisanya LOW/dead-code/defensive — didokumentasikan di CHANGELOG.

### CRITICAL fix
- **#7 deviasi_view provider dead code** (`deviasi_view.py:1046-1060`): tuple `"NAMA BARANG", "KATEGORI", "NOMOR PO", "#KET PO"` TIDAK match column id tree (`"Nama Barang"` title-case; KATEGORI dihapus v3.9.29; NOMOR PO/#KET PO tidak pernah ada). Ganti ke `col == "Nama Barang"` saja — tip sekarang JALAN di kolom Nama Barang panjang (sebelumnya dead code, tip cuma muncul di CEK).
- **#8 CellTooltip NOT bound to clone ⛶ maximize tree** (`deviasi_view.py:_maximize` +3779-3813): user klik ⛶ Perbesar → clone `new_tree` dibuat TANPA CellTooltip → tip tidak muncul di window maximize (padahal scenario utama user "cek CEK panjang" sering di maximize). FIX: instantiate `CellTooltip(new_tree, provider=_clone_tip_provider, ...)` di `_maximize`; simpan `win._cell_tip` + cleanup hook `_cell_tip_cleanup` (dipanggil `_close_stale_clones`).

### HIGH fix
- **#1 cell_tooltip.py destroy() wipe ALL bindings** (`cell_tooltip.py`): `unbind(seq, None)` calls `tk.call('bind', w, seq, '')` → CLEARS ALL bindings for that sequence (incl deviasi_view `_on_tree_motion` cursor hand2, `enable_multi_select` Button-1, `CellColorOverlay._on_destroy`, dll). FIX: capture funcid tiap `bind(..., add="+")` (motion/leave/button1/destroy), pass ke `unbind(seq, fid)` → hanya lepas binding CellTooltip sendiri.
- **#2 CellColorOverlay blocks Motion** (`widgets.py:_FORWARD_SEQS`): overlay Labels (child of tree, untuk cell-tag warna di Tk 8.x) menelan Motion event → CellTooltip._on_motion TIDAK fires di cell ber-tag (CEK com_tinggi_cell/com_rendah_cell/resto_khusus_cell — paling penting!). FIX: tambah `"<Motion>", "<Leave>"` ke `_FORWARD_SEQS` → label forward event ke tree.
- **#3 Tree `<Leave>` fires spuriously** (`cell_tooltip.py:_on_leave`): pointer masuk overlay Label (child tree) → tree `<Leave>` fires → tip flicker off. FIX: `_on_leave` cek `winfo_containing(x_root, y_root)`, bila pointer MASIH di tree atau descendant → skip cancel (pola winfo_parent walk).
- **#4 zebra per-group BREAKS after manual sort** (`saldo_minus_view.py` + `analisa_kronis_view.py`): tags follow iid, sort reorders rows → zebra random. FIX: `_reapply_zebra_per_group()` method — walk `tree.get_children("")` in visible order, toggle parity saat Nama Barang berubah, re-apply tags via `tree.item(iid, tags=...)`. Pass sebagai `on_done` ke `sort_tree_by_column` + di `render_done` post-insert.
- **#5 cell tags (neg_cell, resto_khusus_cell) LOST after sort** (sama): sort_tree_by_column delete+insert ulang, cell tag mapping tidak di-preserve. FIX: `_reapply_zebra_per_group()` juga re-apply `apply_cell_tag(tree, "neg_cell", ...)` + `"resto_khusus_cell"`.
- **#6 filter ⧩ "Mulai Minus" silent skip** (`saldo_minus_view.py:_compute`): display col "Mulai Minus" ≠ df col "Tgl Mulai Minus" → filter guard `if col in filtered.columns` False → filter silently skipped. FIX: filter loop pakai `_col_to_df(col)` resolve display→df.
- **#9 `_on_view_destroy` no explicit CellTooltip destroy** (`deviasi_view.py:_on_view_destroy`): relied on Tk destroy cascade (not deterministic). FIX: explicit `self._cell_tip.destroy()` + `self._close_stale_clones()` di awal `_on_view_destroy`.
- **#10 filter ⧩ popup "Resto" EMPTY** (`saldo_minus_view._col_values` + `analisa_kronis_view._col_values`): display "Resto" ≠ df "NAMA RESTO". FIX: tambah `"Resto": "NAMA RESTO"` ke `_col_to_df` map; `_col_values` resolve via `_col_to_df`.

### MEDIUM fix
- **#11 manual sort lost on every `_refresh()`** (`saldo_minus_view` + `analisa_kronis_view`): _render rebuild dari df order (default sort), bukan user's last sort. FIX: di `render_done`, cek `getattr(tree, "_last_sort", None)` + re-apply via `sort_tree_by_column(..., on_done=self._reapply_zebra_per_group)`.
- **#12 old tip lingers on cell change** (`cell_tooltip.py:_on_motion`): user move cell A→B → tip A tetap visible 500ms. FIX: `_hide_now()` di else-branch sebelum schedule tip baru.
- **#13 `-topmost` unreliable on Linux X11** (`cell_tooltip.py:_render_tip`): FIX: `wm_transient(tree.winfo_toplevel())` + `self._tip.lift()` setelah `wm_geometry` — tip selalu di atas parent.
- **#14 tip overflow when taller than screen** (`cell_tooltip.py:_render_tip`): tip 30+ baris di screen 768px → clipped. FIX: bila `h > sh - 8`, reduce `wraplength` proporsional → tip muat.

### LOW fix
- **#15 threshold Spinbox allows > H** (`analisa_kronis_view:_on_threshold_changed`): `min(31, v)` bisa > H → kronis always empty. FIX: `min(self.tanggal_h, v)`.
- **#17 docstring column count mismatch** (`analisa_kronis_view.py:75`): comment "(10 — user spec)" tapi list 11 items. FIX: update ke "(11 — user spec)".
- **#19 dead rename "Tgl Mulai Minus" → "Mulai Minus"** (`nominal_common.hitung_saldo_minus_kronis`): column produced tapi NEVER displayed/exported di KRONIS_COLUMNS. FIX: hapus rename; "Tgl Mulai Minus" tetap di df (tidak digunakan view, konsisten dgn minus_df asli).
- **#20 stats_out["threshold"] set before clamp** (`nominal_common.hitung_saldo_minus_kronis`): init pakai pre-clamp value. FIX: move `threshold = max(1, int(threshold))` SEBELUM `stats_out.update(...)`, update `stats_out["threshold"]` konsisten.

### LOW yang TIDAK di-fix (deferred — dead code / defensive / cosmetic)
- `cell_tooltip.truncate_provider` + `set_provider` — dead code, tidak ada caller (tidak mengganggu).
- `nominal_common.hitung_saldo_minus_pairs iterrows()` performance — pre-existing, acceptable.
- CEK tip threshold `>= 20` arbitrary — would need `tkfont.Font().measure()` (over-engineering).
- Absolute import `from src.ui.details_popup` — style inconsistency, tidak break.

### Verifikasi — GUI test Xvfb SUNGGUHAN (7/7 PASS)
- **T1** SaldoMinus `_col_values('Resto')` = `['BDGSEK', 'MLGPAR', 'TGRBIN']` (3 resto) — popup NOT empty (sebelumnya empty).
- **T2** SaldoMinus `_col_values('Mulai Minus')` = `['3', '4', '5']` — popup NOT empty (sebelumnya empty).
- **T3** Zebra per-group SETELAH sort: parity sequence `[0, 1, 0]` — alternating benar (sebelumnya random).
- **T4** `smv._neg_cells` populated (6 cells) — `_reapply_zebra_per_group` called, neg_cell re-applied.
- **T5** Threshold set 31 → clamped ke 7 (= H) — `assert kv.threshold == 7` PASS.
- **T6** CellTooltip funcids properly captured: `motion=...140150004095936_on_m, leave=...140149982915584_on_l` (sebelumnya None).
- **T7** CellTooltip.destroy() TIDAK wipe dummy Motion handler — `bound` contains `dummy_motion` (sebelumnya wiped).
- Plus e2e pandas sintetis (3 pasangan, 1 eksklusif + 1 global): `hitung_saldo_minus_kronis` threshold=3 → 2 kronis, eksklusif_pairs=1, dead rename removed (`'Mulai Minus' not in k.columns`), stats threshold konsisten.
- **compileall src/ OK** · ruff: cell_tooltip + analisa_kronis + saldo_minus = All checks passed; deviasi_view + nominal_common + nominal_resto_view = baseline (tidak ada temuan baru).
- APP_VERSION → 3.11.48; README "Versi terkini: v3.11.48".

## v3.11.47 — zebra per-group Nama Barang (tab Saldo Minus) + tooltip hover cell CEK (Deviasi GR/PCS) + anak tab "Analisa Kronis" (pasangan kronis minus + eksklusif)

User: "zebra grup di tab minus perbaiiki sehingga jadi per group nama barang. dan bisa gak untuk kolom cek di tab deviasi gr dan deviasi pcs kan kadang terlalu panjang ke kanan misal aku klik cell itu terus muncul pop up tampilan lengkap nya bisa gak? jagan buat kode dulu buat ide. tambahin analisa juga di saldo minus dengan nama barang yang sering minus dan hanya barang itu aja yang minus di resto itu."

Konfirmasi user via balasan ide: Fitur 1 = opsi 1A (sort Nama Barang asc → |qty| desc + zebra per-group); Fitur 2 = opsi 2A (tooltip hover saja); Fitur 3 = interpretasi C (pasangan kronis + eksklusif resto-spesifik) + threshold default 3 tanggal + sub-tab baru (3-i) + KPI.

### Fitur 1 — Zebra per-group Nama Barang (tab Saldo Sistem Minus)
**Sebelum:** zebra by index baris (`i % 2`) → 1 barang muncul di 5 resto → 5 baris warna acak, susah dilihat sebagai 1 grup.
**Sekarang:**
- `hitung_saldo_minus_pairs` LANGKAH 8 — sort default diubah: `Nama Barang ASC → |Qty Mulai Minus| DESC` (dulu `|qty| desc` saja) — baris dgn barang SAMA berdekatan (grup visual), dalam grup paling minus di atas;
- `saldo_minus_view._compute` — zebra parity berganti SAAT nilai Nama Barang berubah (bukan tiap baris) → efek "blok" per barang; grup pertama = evenrow (putih), grup kedua = oddrow (abu), dst;
- Sort klik header tetap bekerja (sort_tree_by_column) — zebra saat user sort manual akan ikut grup barang (selama sort default dipertahankan atau user sort by Nama Barang).

### Fitur 2 — Tooltip hover cell CEK yang kepotong (Deviasi GR/PCS + Saldo Minus + Analisa Kronis)
**Sebelum:** kolom CEK tampil teks `"Rank 3 · Turun Drastis · Beda dari Resto Lain (BBG TGR 5,2 kg · BJMHAS 3,1 kg) · ACR to BOM 12%"` (108+ char) → terpotong `…`, tidak ada cara lihat full-nya.
**Sekarang:**
- `cell_tooltip.py` (BARU, ~240 baris) — `CellTooltip` reusable: bind `<Motion>` `add="+"` (tidak mengganggu handler cursor hand2 deviasi_view), hover 500ms di cell target → Toplevel tip kecil dekat cursor (clamp ke layar, topmost, wrap 460-540px), mouse leave / klik / cell berubah → cancel + hide;
- `deviasi_view` — tip untuk kolom **CEK** (dari `_cek_map` RAW, min 20 char) + kolom NAMA BARANG/KATEGORI/NOMOR PO/#KET PO (≥ 30 char anti-noise);
- `saldo_minus_view` — tip untuk kolom Keterangan / Nomor PO / Status PO / Resto / Nama Barang (≥ 30 char);
- `analisa_kronis_view` — tip untuk kolom Rekomendasi (narasi panjang 170+ char) + Resto + Nama Barang;
- Tidak konflik dgn single-click ✓ (follow-up) atau double-click drill-down (tooltip cuma Toplevel pasif, no grab).

### Fitur 3 — Anak tab "Analisa Kronis" (sub-tab ke-3 di 🧮 Nominal Deviasi)
**User:** "tambahin analisa juga di saldo minus dengan nama barang yang sering minus dan hanya barang itu aja yang minus di resto itu" → interpretasi C: pasangan (Resto, Barang) kronis + eksklusif.

**Baru:**
- `nominal_common.hitung_saldo_minus_kronis(data, h, saldo_sistem_map, mode_4217, threshold=3, stats_out)` — re-use `hitung_saldo_minus_pairs` (minus_df dgn kolom baru `Frek Minus`), filter `frek >= threshold`, hitung "resto lain yg juga minus" per barang (groupby Nama Barang → nunique NAMA RESTO di SEMUA pasangan minus, bukan hanya kronis — supaya non-kronis di resto lain tetap dihitung sbg "resto lain juga minus"), flag Eksklusif ✅/✗, narasi Rekomendasi (resto-spesifik vs barang global);
- `hitung_saldo_minus_pairs` extend: tambah kolom `Frek Minus` (jumlah tanggal minus di 1..H) — kolom BARU, tidak mengubah kontrak view existing (saldo_minus_view tidak menampilkannya);
- `analisa_kronis_view.py` (BARU, ~700 baris) — `AnalisaKronisView(tk.Frame)` mirror SaldoMinusView: 11 kolom (Resto · Nama Barang · Satuan · Frek Minus · Total Durasi · Tipe · Min Qty · Max Qty · Eksklusif · Resto Lain · Rekomendasi); KPI (pasangan kronis · eksklusif · resto kronis terbanyak); filter ⧩ + sort; double-click drill-down details_popup; export Excel; tag eksklusif_row (hijau) / global_row (ungu); tooltip Rekomendasi; **Spinbox threshold 1..31** (default 3 — user bisa naikkan/turunkan "kronis" definition); zebra per-group Nama Barang (konsisten Fitur 1); subscribe h_state + saldo_sistem_state (konsisten dgn SaldoMinusView);
- `nominal_resto_view._sub_nb` — sub-tab ke-4 "Analisa Kronis"; wiring `load_data` + `ensure_refreshed` + `_on_sub_tab_changed` propagate ke `_kronis_view` (pola v3.11.44 saldo minus);
- Status kosong jujur (pola v3.9.46/v3.11.45): "0 pasangan minus (2.SALDO AKHIR) di 1..H — pipeline belum dijalankan" vs "N pasangan minus dipindai tapi TIDAK ADA yg Frek Minus ≥ threshold — coba turunkan threshold";
- Log 1 baris `[ANALISA KRONIS] mode=… · H=… · thr=… · N total · N kronis · N eksklusif · N tampil` tiap compute (stdout → tab 🚀 Proses).

### Verifikasi — GUI test Xvfb SUNGGUHAN (bukan cuma logic)
- **CellTooltip standalone 5/5 PASS**: provider CEK panjang muncul (len 108) · provider cell pendek (< 30 char) return None (anti-noise) · Motion event ke cell CEK → tip Toplevel visible setelah delay · Leave → tip hidden;
- **AnalisaKronisView + SaldoMinusView e2e 7/7 PASS**: T1 SaldoMinusView 3 baris (3 pasangan minus) · T2 AnalisaKronisView 2 baris (2 kronis, threshold 3) · T3 zebra per-group parity beda (BPG=evenrow, GULA=oddrow) · T4 Eksklusif ✅ untuk BPG (frek 5) + GULA (frek 3) · T5 CellTooltip attached ke kedua view · T6 threshold=5 → cache invalidate + recompute → 1 baris (BPG only) · T7 tooltip provider Rekomendasi return teks 172 char;
- **E2E pandas sintetis** (3 pasangan, 1 eksklusif + 1 global): hitung_saldo_minus_kronis threshold=3 → 2 kronis, eksklusif_pairs=1, Resto Lain benar (BPG=1 krn BDGSEK juga minus, GULA=0 krn eksklusif);
- **compileall src/ OK** · ruff: cell_tooltip + analisa_kronis_view + saldo_minus_view = All checks passed; deviasi_view baseline (4 errors pre-existing, I001 fixed via --fix); nominal_common + nominal_resto_view = baseline (1 error pre-existing each);
- APP_VERSION → 3.11.47; README "Versi terkini: v3.11.47".

## v3.11.46 — versi build di baris pertama log pipeline (log yang di-copy langsung teridentifikasi)

User: "build nya masih 3.11.43. padahal sudah download dari git hub terbaru" — verifikasi langsung `git ls-remote origin`: **GitHub main sudah v3.11.45** (semua fix kategori manual + saldo minus TER-upload; README GitHub pun sudah bilang "Versi terkini: v3.11.45"). Jadi app yang dijalankan user masih kode lama — download-nya tidak benar-benar mengambil yang terbaru (zip GitHub kena cache browser / menjalankan exe lama / extract ke folder lama). Dua putaran debug "tetap sama aja" (v3.11.44/45) berpotensi akibat ambigu versi; judul window + statusbar (v3.11.45) ternyata **kurang terlihat saat user melapor pakai log**.

**Fix — versi tampil DI LOG (media yang user copy-paste saat lapor):**
- `app.py` `_run_pipeline`: baris `BUILD v{APP_VERSION}` tepat setelah separator `====` di awal **tiap run** (run baru maupun Refresh Sumber) — baris pertama log selalu menyebut versi;
- `main.py` `run_pipeline` banner: `Build: v{APP_VERSION}` di bawah "STOCK MONITORING - PIPELINE RUNNER" — import `src.ui.app` **lazy saat call** (app.py hanya lazy-import modul ini di dalam fungsi; import balik di top-level akan membuat cycle saat module load; CLI/standalone tanpa UI → baris dilewati via try/except);
- `APP_VERSION` → 3.11.46.

**Verifikasi**: py_compile `app.py` + `main.py` OK · ruff kedua file = baseline (tanpa kategori temuan baru) · urutan log: `====` → `BUILD v3.11.46` → `Memulai pipeline…/REFRESH FILE SUMBER` → Pre-flight → banner RUNNER `Build: v3.11.46`.

**Catatan untuk user (download yang benar):** zip GitHub (`main.zip`) sering disajikan browser dari **cache lama** — unduh lewat jendela incognito/private (atau Ctrl+F5 halaman repo dulu), extract ke **folder BARU**, lalu **copy `config.json` dari folder lama** (agar RootPath + mapping `KategoriManual` ikut) dan jalankan `MULAI.bat` dari folder baru. Bila selama ini memakai `.exe` hasil build: download source TIDAK mengubah exe — jalankan dari source atau rebuild exe (`build_exe.py`). Cek versi: judul window / statusbar kanan bawah / baris pertama log.

## v3.11.45 — fix AKAR "kategori manual tetap gak masuk" (stem 'COM DEVIASI' vs filter default) + status saldo minus JUJUR + versi di judul window

User: "tetap gak masuk untuk mapping manual. nam item nya BAWANG PUTIH GORENG itu gak masuk ke tab devias gr padahal aku udah set jadi COM DEVIASI. tab saldominus juga kosong dengan mode pivot atau mode 42.17"

**Bug #1 — ROOT CAUSE SEBENARNYA (kenapa v3.11.43 & v3.11.44 'tetap sama aja'): TAXONOMI NILAI, bukan mekanisme apply.**
Reproduksi terkontrol (data realistis + Xvfb GUI test) membuktikan rantai lengkapnya:
- mapping manual user disimpan dgn nilai **"COM DEVIASI"** (bentuk pendek — dipilih/diketik di dialog; instant-apply v3.11.44 & LANGKAH 5d BEKERJA — nilai KATEGORI baris barang benar-benar jadi "COM DEVIASI" — GUI test T4: barang MUNCUL saat seleksi eksplisit 'COM DEVIASI');
- TAPI seleksi DEFAULT semua tab ber-filter kategori = entri gabungan **"Deviasi (COM + Packaging)"** yang hanya mencocokkan 2 nilai rekap ber-suffix: `"COM DEVIASI - RESTO"` & `"Biaya Packaging - RESTO"` (`kategori_multi_values` → `kategori_filter_mask`);
- `"COM DEVIASI"` ≠ `"COM DEVIASI - RESTO"` → barang TER-APPLY tapi TERSEMBUNYI oleh filter default di Deviasi GR/PCS · Nominal · Pivot · Rekap Selisih IN → terlihat "gak masuk"/"tetap sama aja" di SEMUA versi sejak fitur mapping lahir (v3.11.7). GUI test T3 (pra-fix): BAWANG PUTIH GORENG TIDAK tampil dgn filter default.

**Fix (satu titik — semua tab): `pipeline/helpers.py`**
- `KATEGORI_REKAP_STEMS = ("COM DEVIASI", "Biaya Packaging")` + `KATEGORI_GABUNGAN_VALUES = KATEGORI_REKAP_VALUES + KATEGORI_REKAP_STEMS`;
- `kategori_multi_values()` kini mengembalikan tuple extended → seleksi gabungan default **mencocokkan stem bentuk pendek juga** (case-insensitive — `kategori_filter_mask` sudah upper());
- `kategori_has_default_values()` ikut extended → data yang hanya ber-nilai stem pun mendapat entry default yang cocok;
- `in_selisih_view._default_kategori_value` scan `KATEGORI_GABUNGAN_VALUES` (default header ⧩ KATEGORI Rekap Selisih IN ikut menangkap stem);
- `KATEGORI_REKAP_VALUES` asli TIDAK berubah (chips rekap in_selisih_view dkk. tetap nilai penuh);
- `app._kategori_values()` (dialog Identifikasi/Edit): nilai rekap kanonik DI DEPAN daftar — arahkan mapping baru ke nilai penuh (lebih rapi), walau stem kini pun cocok.

**Bug #2 — saldo minus: wiring v3.11.44 TERVERIFIKASI LAGI bekerja (GUI Xvfb: klik sub-tab → 2 baris; ganti mode pivot → 2 baris). Untuk kasus user yang masih kosong, kini app BILANG KENAPA:**
- `hitung_saldo_minus_pairs(..., stats_out=...)` — breakdown in-place: `saldo_rows`/`saldo_pairs`/`minus_pairs`/`excluded_src`/`shown`/`schema_ok` (semua exit point terisi);
- status kosong JUJUR (pola v3.9.46): "0 pasangan ber-saldo … pipeline belum dijalankan" vs "N pasangan dipindai — TIDAK ADA yang pernah minus (mode …)" vs "N pasangan minus tapi SEMUA ber-sumber Internal — filter tab ini hanya Eksternal/Campuran" (kemungkinan besar inilah jawaban kasus user: minus-nya Internal, atau build/exe belum v3.11.44+);
- status non-kosong + " · N lain dibuang (Internal)" bila ada;
- **log 1 baris `[SALDO MINUS] mode=… · H=… · … tampil`** tiap compute (cache rebuild) — stdout ter-redirect ke tab 🚀 Proses → laporan user berikutnya langsung menunjukkan angka scan.

**Bonus — versi di judul window**: `APP_TITLE — Python Edition · v{APP_VERSION}` — menutup ambigu "user jalankan build lama?" (dua laporan 'tetap sama aja' berpotensi exe belum di-update; kini versi terlihat di title bar + screenshot).

**Verifikasi**: repro pure-pandas (filter mask: 'COM DEVIASI' kini match — pra-fix False) + GUI Xvfb alur user penuh: T1 wiring sub-tab 2 baris PASS · T2 mode pivot 2 baris PASS · **T3 BAWANG PUTIH GORENG tampil dgn filter default PASS (pra-fix FAIL)** · T4 seleksi eksplisit 'COM DEVIASI' PASS · py_compile semua file OK · ruff = baseline per file.

## v3.11.44 — FIX WIRING saldo minus (root cause "tidak terjadi apa apa") + kategori manual INSTANT-APPLY

User: "kok sama aja? tidak terjadi apa apa" — analisa mendalam menemukan **ROOT CAUSE sebenarnya** (v3.11.43 salah diagnosis arah):

**Bug #2 — saldo minus kosong: ROOT CAUSE = WIRING, bukan filter SOURCE KIRIMAN.**
`SaldoMinusView` punya siklus lazy refresh SENDIRI: `load_data` saat tab tersembunyi (pipeline run — user di tab Proses) hanya menandai `_dirty = True` (tabel tidak dirender). Sementara:
- app `<<NotebookTabChanged>>` hanya memanggil `nominal_resto_view.ensure_refreshed()` — yang hanya refresh tabel UTAMA 'Per Resto', TIDAK pernah propagate ke `_saldo_minus_view`;
- sub-notebook `_sub_nb` TIDAK punya binding `<<NotebookTabChanged>>` sama sekali.
Akibatnya `_dirty` TIDAK PERNAH di-clear → tabel 'Saldo Sistem Minus' menampilkan "Belum ada data." SELAMANYA walau data ada — itulah "tidak terjadi apa apa". (Fix v3.11.43 filter SOURCE KIRIMAN benar tapi tidak mengubah gejala — wiring-nya yang putus.)

**Fix (2 jalur)**:
1. `nominal_resto_view.ensure_refreshed()` → **propagate** ke `_saldo_minus_view.ensure_refreshed()` (saat main tab dibuka).
2. `nominal_resto_view._build_ui`: **bind** `_sub_nb <<NotebookTabChanged>>` → `_on_sub_tab_changed` → saat anak tab 'Saldo Sistem Minus' dipilih → `ensure_refreshed` (klik sub-tab belakangan).

**Bug #1 — kategori manual: INSTANT-APPLY (tanpa re-run pipeline).**
Root cause perilaku lama: kategori manual hanya di-apply `append1 LANGKAH 5d` saat pipeline RUN (log lama: "diterapkan mulai run pipeline berikutnya" — user tak sadar harus re-run → terasa "gak masuk"/"sama aja").

**Fix**:
- `app.py`: `_apply_kategori_manual_live()` — setelah `_kategori_manual_save` sukses (Identifikasi/Edit): terapkan mapping ke `self.append1_df` **in-place** (mirror `apply_kategori_manual` LANGKAH 5d — kunci kanonik `norm_nama_barang_key`) + refresh view ber-kategori. Hapus mapping tidak instant (nilai otomatis pra-manual tak tersimpan di memori — kembali setelah run pipeline berikutnya; log jujur).
- `deviasi_view.py`: blok populasi combo kategori di-extract ke `_repopulate_kategori_combo()` + `on_kategori_manual_changed()` (invalidasi pivot cache + repopulate + refresh — GR & PCS keduanya).
- `pivot_view.py`: `on_kategori_manual_changed()` (`_populate_filters` + refresh).
- `nominal_resto_view.py`: blok populasi di-extract ke `_repopulate_kategori_values()` + `on_kategori_manual_changed()` (repopulate + refresh; klasifikasi COM/Packaging hidup di compute dari KATEGORI).

**Bug #3 — runtime (ditemukan GUI test)**: `saldo_minus_view._render` panggil `HeaderFilterGroup.refresh_icon()` — method itu tidak ada (yang benar `refresh_icons`, plural). AttributeError saat render pertama → tabel kosong + traceback. py_compile/ruff/import tak mendeteksi (runtime attribute). FIXED.

**Verifikasi — GUI TEST Xvfb SUNGGUHAN** (bukan cuma logic): `NominalRestoView` + `DeviasiView` di-instantiate di Tk + Xvfb :61, simulasi alur nyata (load_data saat tersembunyi → buka tab → ensure_refreshed → klik sub-tab): **9/9 PASS** — T1a dirty set saat tersembunyi · T1b tabel kosong saat tersembunyi · T1c dirty cleared · **T1d tabel TERISI 2 baris (dulu 0 selamanya)** · T1e sub-tab klik aman · T1f sort |qty| desc benar · T1g Keterangan benar · T2a kategori belum ada · **T2b 'BEBAN GAS' muncul instant di combo**. Plus `py_compile` OK + `ruff` semua = baseline (nominal_resto=1, deviasi=5, pivot=4, app=17, saldo_minus=0).

## v3.11.43 — Fix bug saldo minus kosong (SOURCE KIRIMAN None tetap tampil) + remove silent suppress

**Bug #2 — saldo minus kosong** (user: "hasil dari fitur baru saldo minus juga kok gak ada isi nya? cek juga deept"):

**Analisa mendalam**: `hitung_saldo_minus_pairs` (v3.11.42) memfilter `SOURCE KIRIMAN ∈ {Eksternal, Campuran}`. Tapi pasangan 42.17-only (saldo sistem tanpa dokumen IN) punya `SOURCE KIRIMAN = None/kosong` (by-design append1 LANGKAH 5b line 247-249: "pasangan TANPA dokumen IN → tidak mengeluarkan baris (merge left → None = kosong)"). Filter `isin({Eksternal, Campuran})` membuang semua pasangan dgn SOURCE KIRIMAN kosong → hasil kosong.

**Fix**: pasangan dgn SOURCE KIRIMAN kosong (None/NA/empty) **TETAP ditampilkan** (bukan dibuang) — saldo sistem minus pada barang tanpa kiriman kemungkinan besar adalah barang eksternal (saldo 42.17 = snapshot supplier). Filter ⧩ kolom Source Kiriman tetap bisa menyaring spesifik Eksternal/Campuran bila user mau. Internal tetap di-skip (bukan eksternal).

**Fix #2**: `nominal_resto_view.load_data` delegation ke `SaldoMinusView` dulu pakai `contextlib.suppress(Exception)` — menelan error senyap (user kesulitan debug "saldo minus kosong"). Kini `try/except` dgn `print("[WARNING] SaldoMinusView load_data gagal: {exc}")` — error terlihat di log.

**Bug #1 — kategori manual tidak masuk list filter deviasi** (user: "mapping kategori manual di config misal aku udah mapping kok gak masuk di list deviasi gr dan deviasi pcs ya?"):

**Analisa mendalam**: cek config.json sandbox — key `KategoriManual` **TIDAK ADA** (0 entries). `apply_kategori_manual` (append1 LANGKAH 5d) test PASS — logic apply benar. `_kategori_manual_save` (app.py) test PASS — persist ke config.json benar. Flow: UI tombol 🎯 Identifikasi → `_kategori_dialog` → `_kategori_manual_save` → config.json → pipeline run → `apply_kategori_manual` → append1_df KATEGORI → filter deviasi.

**Root cause**: BUKAN code bug. User kemungkinan: (a) belum re-run pipeline setelah mapping (kategori manual hanya di-apply saat pipeline run — log line 4571: "diterapkan mulai run pipeline berikutnya"), ATAU (b) config.json di Windows user berbeda lokasi (mode frozen PyInstaller → config.json di folder .exe). Tidak ada perubahan code (logic benar) — user perlu konfirmasi: (1) re-run pipeline setelah mapping, (2) cek config.json di folder .exe punya key `KategoriManual`.

**Verifikasi**: `py_compile` OK · `ruff` no-new-error (nominal_common=1, nominal_resto_view=1 — baseline) · e2e test `hitung_saldo_minus_pairs` PASS (SOURCE KIRIMAN None tetap tampil, Internal skip, Eksternal/Campuran tampil).

## v3.11.42 — Anak tab "Saldo Sistem Minus" di Nominal Deviasi (Opsi 2, mode pivot/4217, 12 kolom, ide A-K semua)

**Fitur baru** (user: "tambah fitur baru lagi di tab nominal deviasi tambah 1 baru yaitu Saldo Sistem Minus Dengan ambil data dari Pivot ... isinya rekapan saldo akhir atau saldo sistem yang minus dan keterangan nya isi dengan mulai minus dari tanggal berapa"). Klarifikasi user: (1) sumber 2 mode pivot/4217, (2) Opsi 2 SEMUA pasangan pernah minus 1..H, (3) Kuantiti = qty mulai minus, (4) Eksternal termasuk Campuran, (5) semua ide tambahan A-K.

**Implementasi**:
- **`nominal_common.py`**: + `hitung_saldo_minus_pairs(data, h, saldo_sistem_map, mode_4217)` → DataFrame per pasangan minus. Scan `2.SALDO AKHIR` per (pasangan, tgl 1..H); override tgl H dgn saldo_sistem_map (file 42.17) bila mode `4217`. Filter `SOURCE KIRIMAN` ∈ {Eksternal, Campuran}. Output: Nama Barang · NAMA RESTO · Satuan · Source Kiriman · Tgl Mulai Minus · Qty Mulai Minus · Min Qty · Max Qty · Tipe (Konsisten=beruntun minus dari mulai sampai H / Fluktuatif) · Durasi (H−mulai+1).
- **`po_keterangan.py`**: + `po_status_map_3243(rincian_po_df)` → Status Pesanan Pembelian per pasangan (ide J — konteks "minus karena PO belum diterima / Menunggu").
- **`saldo_minus_view.py`** (file baru): class `SaldoMinusView(tk.Frame)` — self-contained anak tab. 12 kolom (Resto · Nama Barang · Satuan · Qty Mulai Minus · Mulai Minus · Durasi · Min Qty · Max Qty · Tipe · Nomor PO 3243 · Status PO 3243 · Keterangan narasi gabungan). KPI card (total pasangan minus · total |qty| · resto minus terbanyak — ide E). Filter ⧩ + sort (ide F). Double-click → drill-down `details_popup` (ide G). Highlight baris Konsisten (red-800) vs Fluktuatif (amber-700 — ide H). Export Excel 💾 (ide I). Resto khusus MLGPAR/BDGSEK warna cell amber (ide K — konsisten v3.11.40). Subscribe `SharedTanggalH` + `SharedSaldoSistemMode` (auto-refresh H/mode berubah — konsisten dgn tab 📦/🧩).
- **`nominal_resto_view.py`**: + anak tab "Saldo Sistem Minus" (sub-notebook ke-3, sejajar "Per Resto" & "Tanpa Harga"). `__init__` terima `saldo_sistem_state` + `rincian_po_df`; `load_data` delegate ke `SaldoMinusView`.
- **`app.py`**: pass `saldo_sistem_state=self._shared_saldo_sistem` + `rincian_po_df=rincian_po_df` ke `NominalRestoView` (instantiate + load_data) — wiring end-to-end.

**Mode saldo sistem**: konsisten dgn tab 📦/🧩 Deviasi GR/PCS (`SharedSaldoSistemMode` v3.11.40). Mode `4217` (default) = peta file 42.17 folder '6. 42.17' override tgl H. Mode `pivot` = running-stock saldo akhir pivot (TANPA override). Combobox diatur di tab 📦 Deviasi GR; SaldoMinusView subscribe → auto-refresh.

**Kolom Keterangan** (narasi gabungan): `"Mulai minus tgl 3 · durasi 3 hari · Konsisten · PO: PO-001, PO-003 (Diproses, Menunggu diproses)"` — menggabung mulai minus + durasi + tipe + PO info (3243) dlm 1 string utk copy ringkas.

**Verifikasi** (headless — no `$DISPLAY`): `py_compile` OK semua file · `ruff` no-new-error (nominal_common=1, po_keterangan=0, saldo_minus_view=0 [new, clean], nominal_resto_view=1, app.py=17 — semua = baseline) · import OK (semua modul + signature benar) · `hitung_saldo_minus_pairs` pandas e2e test PASS (mode pivot + mode 4217 override + filter Internal skip + Tipe Konsisten/Fluktuatif + sort |qty| desc + edge-cases None/empty) · `po_status_map_3243` test PASS · Keterangan builder test PASS · full e2e (compute + PO merge 3243 + Keterangan) PASS. Known: verifikasi visual Tk (anak tab render, KPI, cell-tag warna, drill-down popup) belum diuji headless — user perlu konfirmasi di Windows.

## v3.11.41 — Opsi A: Nomor PO popup pivot prioritas dari file 3243 (Rincian Pesanan Pembelian)

**Analisa mendalam** (user: "Nomor PO dan keterangan dari file 3243 harusnya coba cek mendalam barangkali aku juga sala. cek juga file 3224"): ditemukan **DUA file berbeda** — v3.11.40 keliru pakai 3224:

| File | Nama sheet | Isi | Sumber Nomor PO |
|------|-----------|-----|-----------------|
| **3224** | `#32.24. Rincian Penerimaan Bara` | Penerimaan Barang (RI diterima) | `Nomor # PO` → `Nomor PO`. Hanya muncul bila penerimaan SUDAH terjadi DAN PO ditautkan ke RI. Bisa KOSONG bila terima tanpa PO / PO belum ditautkan saat terima. |
| **3243** | `#32.43. Rincian Pesanan Pembeli` | Pesanan Pembelian (PO itu sendiri) | `Nomor #` = Nomor PO. SELALU ada (semua PO yg pernah dibuat, termasuk yg belum diterima / "Menunggu diproses"). Punya juga `Keterangan PO` + `Status Pesanan Pembelian`. |

→ **3243 lebih lengkap & relevan** utk "Nomor PO" popup (Opsi A — user pilih "tampilkan SEMUA PO utk pasangan bulan ini").

**Implementasi Opsi A**:
- `po_keterangan.py`: + `po_nomor_map_3243(rincian_po_df)` → `{(Nama Barang, NAMA RESTO): "PO-001, PO-002, ..."}` — Nomor PO unik (di-dedup + urut) dari baris `rincian_po_df`. NAMA RESTO diturunkan dari kolom `Cabang PO` via `resto_from_cabang_po` (`"1370.MLGPAR"` → `"MLGPAR"` — logika bersama pipeline `fn_audit` PO Menunggu + UI `rincian_po_view`). TANPA filter tanggal (Opsi A — semua PO pasangan, tidak peduli Tanggal PO). `rincian_po_df` None/kosong/tak ber-Nomor # → `{}`. + `po_nomor_3243_for(...)` helper (lazy import `resto_from_cabang_po` utk hindari circular).
- `details_popup.py`: kolom `KETERANGAN PO` kini **prioritas NOMOR PO dari 3243** (semua PO pasangan); **fallback Nomor PO dari 3224** (per tanggal — `po_nomor_map`) bila 3243 tidak tersedia utk pasangan itu; **lalu label 'Potensi PO belum dibuat'** bila keduanya tidak ada. 3243 ada ⇒ PO sudah dibuat ⇒ label potensi TIDAK relevan (skip — hindari kontradiksi "PO belum dibuat" padahal Nomor PO tampil). Param baru `rincian_po_df` (None/pemanggil lama → jalur 3224/label potensi v3.11.40, backward compat).
- `pivot_view.py`: `load_data` terima param baru `rincian_po_df` (opsional); `_on_double_click` pass `rincian_po_df` ke `show_details_popup`.
- `app.py`: pass `rincian_po_df` (sudah tersedia `self.rincian_po_df` sejak v3.9.30) ke `pivot_view.load_data` — wiring Opsi A end-to-end.

**Verifikasi** (headless — no `$DISPLAY`): `py_compile` OK · `ruff` no-new-error (po_ket=0, details=13, pivot=4, app=17 — semua = baseline) · import OK · `po_nomor_map_3243` pandas e2e test PASS (dedup + sort + Cabang PO→resto + edge-cases None & missing-column). Known: verifikasi visual Tk (popup render, kolom KETERANGAN PO tampil) belum diuji headless — user perlu konfirmasi di Windows.

## v3.11.40 — 4 fitur: hide saldo awal pivot + resto khusus + toggle saldo sistem + popup keterangan PO 3224

**Fitur 1 — filter "only select this" (NO-OP, sudah ada)**: konfirmasi bahwa filter search + klik-kanan "only select this" sudah ada di `widgets.py` (HeaderFilter popup sejak v3.11.30). User dapat: ketik di kotak pencarian untuk menyaring daftar checkbox → klik-kanan sebuah nilai → nilai itu menjadi SATU-SATUNYA seleksi (popup ditutup otomatis), tanpa uncek satu-satu. Hint tampil di popup: "Enter = pilih nilai terfilter · klik-kanan nilai = hanya itu saja · Esc = tutup". Tidak ada perubahan kode (verifikasi status implementasi).

**Fitur 2 — toggle 2 mode saldo sistem (Deviasi GR/PCS)** (user: "Di tab deviasi gr dan pcs aku bisa pakai 2 mode saldo sistem yaitu ambil dari saldo akhir pivot tabel atau dari folder 6. 42.17 ... Secara default pakai yang dari folder 4217 dulu terus ada opsi pakai yang dari pivot tabel"):
- Class baru `SharedSaldoSistemMode` (`deviasi_view.py`, pola `SharedComAmbang`) — state **dibagi GR & PCS** via listener + **persist** ke `settings.json` key `saldo_sistem_mode` (default `"4217"` — user: "saat ini sudah benar").
- Combobox `SALDO SISTEM` `[42.17 | Pivot]` di kartu Filter kedua tab (sinkron — ubah di salah satu, kedua tab ikut + recompute).
- Mode `"4217"` (default) = peta SALDO SISTEM file 42.17 folder `'6. 42.17'` (pipeline `append1 → query_4217_saldo_sistem`) **menimpa** running-stock (perilaku lama). Mode `"pivot"` = saldo akhir pivot tabel (`arr('2.SALDO AKHIR', H)` running-stock, **TANPA** override).
- Override hidup di pivot ter-cache → ganti mode = **invalidasi `SharedPivotCache` + refresh kedua tab** (angka tak basi).
- `app.py`: instantiate `self._shared_saldo_sistem` + teruskan ke `DeviasiView` GR & PCS via param `saldo_sistem_state`.

**Fitur 3 — hide baris 'SALDO AWAL' di pivot table** (user: "Saldo awal di pivot tabel hide aja"):
- `pivot_view.py _compute_payload`: filter `SALDO AWAL` dari daftar `metrics` tampilan (bukan dari konstanta `METRICS`). Baris tetap ADA di pivot DataFrame internal (dasar base COM tanggal 1 — `_compute_com get_series "SALDO AWAL"` tetap membacanya); hanya tidak ditampilkan sebagai baris metric di tree. Export Excel ikut (rows_data dibangun dari metrics terfilter). Reversible.

**Fitur 4 — popup keterangan PO dari file 3224** (user: "Pop up keterangan PO di pivot tabel kok gak muncul? itu ambil dari file 3224 keterangan PO kalau gak salah"):
- `po_keterangan.py`: + `po_nomor_map(in_detail)` → `{(barang, resto, tgl): "PO-001, PO-002, ..."}` (Nomor PO unik dedup+urut dari baris `in_detail` ber-`SOURCE IN` `'32.24'`, kolom `'Nomor PO'`); + `po_nomor_for(...)` helper. `in_detail` None/kosong/tak ber-Nomor PO → `{}`.
- `details_popup.py`: kolom `KETERANGAN PO` kini = **Nomor PO 3224** (+ ` · Potensi PO belum dibuat` bila label potensi menyala). Label potensi sebelumnya sering KOSONG (kondisi ketat: BM>0 + SO naik + 3224=0 + 9901=0 + tanggal terverifiable); Nomor PO 3224 SELALU tersedia bila ada penerimaan → kolom kini informatif. Saling eksklusif per tanggal (Nomor PO muncul ⇒ 3224>0 ⇒ potensi tak terpenuhi): popup tampilkan SALAH SATU.

**Fitur 5 — warna khusus resto MLGPAR & BDGSEK (Deviasi GR/PCS)** (user: "ada fitur kasih warna khusus untuk beberapa Nama resto yang aku mapping agar tau itu resto khusus. Saat ini hanya MLGPAR dan BDGSEK ... di tab deviasi gr dan deviasi pcs kolom Nama resto jika nilai nya MLGPAR DAN BDGSEK kasih warna khusus atau penanda"):
- Konstanta `RESTO_KHUSUS = frozenset({"MLGPAR", "BDGSEK"})` (`deviasi_view.py`) — mudah diperluas (tambah code resto lain).
- Tag cell `resto_khusus_cell` (bg amber lembut `#fef3c7` + fg amber-800 `#92400e` — Tk 9, **menang atas zebra evenrow/oddrow** untuk sel Resto itu saja; baris lain tak tersentuh). Match case-insensitive + strip (drift whitespace/case data tetap tertangkap). Dipasang dinamis per render + ulang pasca sort/clone (pola `_neg_cells`).

**Verifikasi** (sandbox headless — no `$DISPLAY`, Tk test suite tak bisa run): `py_compile` OK semua file · `ruff` no-new-error (pivot_view 4=baseline · deviasi_view 5=baseline · details_popup 13=baseline · po_keterangan 0=baseline · app.py 17=baseline) · import OK (`deviasi_view`+`app` via `python -c`, tak butuh display) · `SharedSaldoSistemMode` logic test PASS (init/set/listener/no-op/invalid→default) · `RESTO_KHUSUS` matching test PASS (case-insensitive + strip) · `po_nomor_map` pandas e2e test PASS (dedup/sort/filter-32.24/edge-cases None & missing-column). Known: verifikasi visual Tk (combobox render, cell-tag warna) belum diuji headless — user perlu konfirmasi di Windows.

## v3.11.39 — Parity Waste (3/3): tombol toolbar ala Waste — idle menyatu, hover/pressed slate

**Restyle `widgets.py Toolbar.add_action`** (cermin `QToolBar QToolButton` Waste v2.15.0):
- **Tombol biasa (↻ Refresh Sumber)**: idle kini MENYATU dgn bar gelap (bg `C_HEADER` #0f172a — look 'transparan' Waste; dulu terisi #1e293b), hover `#1e293b`, pressed `#334155`, teks `#f1f5f9` 10pt normal (dulu #e2e8f0 9pt bold), padding (12,6) (dulu (12,5)).
- **Tombol accent (💾 Export Excel)**: tetap teal solid putih — padanan aksi utama (QSS `QPushButton#accent`); disabled `#94a3b8` (mirror `:disabled` Waste; dikunci test A-02/B-10).
- **Disabled tombol biasa**: bg tetap menyatu dgn bar + teks redup `#64748b` (cermin auto-dim Qt; pembeda state = warna teks).
- API `add_action(text, command, accent, danger)` + `set_enabled` tak berubah — call-site app.py (2 tombol) & test A-02/B-10/§69.B (tinggi bar 48/34) tetap hijau.

**Verifikasi**: FULL SUITE `DISPLAY=:61` HIJAU 1633 PASS / 0 FAIL + test_mock ALL PASSED + ruff + py_compile + **VLM QA screenshot** (28 skenario): toolbar non-accent tampak flat menyatu dgn bar gelap, badge versi & statusbar utuh, tab config pixel-identik (2 'glitch' terdeteksi VLM = pre-existing: tombol config terpotong identik pra/pasca — artefact jendela sempit 80% zoom; label 💾 Export blank = font emoji Xvfb, di Windows Segoe UI render normal).

## v3.11.38 — Parity Waste (2/3): KpiCard flat ala Waste — angka berwarna, tanpa bar aksen

**Restyle `widgets.py KpiCard`** (cermin `KpiCard` Waste v2.15.0):
- **Bar aksen kiri DIHAPUS** — kartu kini FLAT putih (QFrame#kpiframe Waste: border + radius via Card SM).
- **`accent` kini mewarnai TEKS ANGKA** (dulu bar kiri) — cermin Waste: TOTAL BARIS `#0f172a` · PRIORITAS `#dc2626` · POTENSI `#ea580c` · REVIEW `#b45309` · WASTE `#0f766e` · CABANG `#9333ea`. Default `accent` `C_ACCENT`→`C_HEADER` (kartu hitung ala TOTAL BARIS Waste).
- **Label 9pt normal** muted (dulu bold — cermin 'hint' 12px Waste) · **nilai 15pt bold** (≈20px Waste; dulu 16pt) · margin (12,8) spacing 2 (dulu (12,10)).
- **API tak berubah**: `KpiCard(parent, label, value, subtitle, accent)` + `set_value(value, subtitle, accent)` — 4 call-site app.py (kpi_status/elapsed/append/rincian) & test §69.C (lebar seragam KpiRow) tetap hijau tanpa perubahan. Status pipeline (SIAP hijau · ERROR merah · SELESAI PARSIAL oranye · DIHENTIKAN amber) kini terlihat di WARNANYA ANGKA — sama seperti KPI status di Waste.

**Verifikasi**: FULL SUITE `DISPLAY=:61` HIJAU 1633 PASS / 0 FAIL + ruff + py_compile bersih.

## v3.11.37 — Parity Waste (1/3): token tema — tab WCAG AA + STATUS_COLORS

**Analisa Waste**: repo Waste (PySide6, v2.15.0) sudah jadi rujukan design system Stock-Monitoring sejak v3.0 (slate+teal, card, toolbar gelap, konsol #0b1220). Audit GAP menemukan 3 token yang belum 100% paritas:

- **Tab non-aktif**: SM `#64748b` (slate-500) kontras 3,1:1 di latar `#e2e8f0` — **GAGAL WCAG AA**. Waste v2.13.15 (gel-6 C21) sudah fix ke `#475569` (slate-600, ±6,1:1). SM kini ikut: token baru `C_TAB_IDLE`.
- **STATUS_COLORS**: Waste punya peta status terstruktur (fg + bg tint per status). SM hanya konstanta tersebar. Kini ada sumber tunggal 1:1 dgn Waste (additive — view lama tak tersentuh).

**Skip jujur — heading padding**: Waste QSS `QHeaderView::section padding 6px 8px` sempat dicoba dipetakan ke `Treeview.Heading` (8,8)→(8,6). FULL SUITE GAGAL 1 test: `§41 LABEL POOL` (overlay) — header 4px lebih pendek membuat 1 baris tambahan tampak → jumlah label pool 12→13 melewati cap `max(12, before)` (before=12 after=13). Gain visual trivial vs risiko pergeseran geometri lintas 10 tabel + overlay → **(8,8) dipertahankan** (font SM 10pt > 13px Waste — (8,8) sudah proporsional).

**Verifikasi**: FULL SUITE `DISPLAY=:61` HIJAU 1633 PASS / 0 FAIL + test_mock ALL PASSED + ruff bersih + py_compile.

## v3.11.36 — Verifikasi jujur: test suite basi di-rewrite (pra-restyle UI Waste)

**Temuan baseline**: suite `test_ui_redesign.py` MERAH sebelum perubahan UI apa pun — 1559 ✓ / 6 ✗ + crash `_btn94.invoke()` yang mematikan ±1100 baris test akhir. Semua akar sama: **test tidak di-update saat v3.11.31 mengganti analisa 6-seksi dengan tabel selisih** (permintaan user), plus pin versi tertinggal di 3.11.30 dan headline README root tidak disinkronkan sejak v3.11.30.

**Fix (test-only, tanpa sentuhan kode produksi)**:
- **Pin versi** (§1): `APP_VERSION == "3.11.30"` → `3.11.36`.
- **§13b (3 test)**: payload `meta` 6-seksi (n_konteks/n_gantung/basis_v310/n_com_minus) → kontrak baru `_analisa_payload` (rows/n_total/n_selisih/sum_abs/n_resto/n_barang) + baris Resto·Tgl·Barang·Selisih (KOPI +100/−100, SUSU +80, urut |selisih|↓) + panel judul 'ANALISA SELISIH' + tree 3 baris ber-tag pos/neg.
- **§94-H (5 test H2..H6 → 3 test H2..H4)**: tombol '⤢ Perbesar'/popup seksi DIHAPUS (tidak ada lagi) → payload fixture aktual (n_total 2 · n_selisih 1 · rows R1/BRG/tgl5/+1) + tree 6 kolom + tag pos + sort klik judul toggle desc→asc.
- **§76l**: README root (`/README.md`) headline v3.11.30 → v3.11.36 (inner README ikut).
- Helper `_sec_btn_texts94`/`_find_btn94` (menyasar widget yang sudah tak ada) dibersihkan.

**Verifikasi**: FULL SUITE `DISPLAY=:61 python3 test_ui_redesign.py` HIJAU sampai akhir (bagian pasca-crash kini tereksekusi).

## v3.11.35 — Deep audit fix (5 agents): crash + dead feature + normalization consistency

**Audit**: 5 agents paralel scan 41 file / 41k LOC. Temuan: 2 P0 crash, 1 P1 dead feature, 5 P0/P1 normalization bug (pola sama dgn v3.11.34 PO Menunggu tapi belum ter-fix di join lain), 1 P3 v3.11.33 regression, + P3 cleanup.

**P0 crash**:
- **bench_views.py:104** — `NameError: t_lap` (v3.11.30 hapus Laporan benchmark tapi ranking tuple masih reference `t_lap`). Fix: hapus entry dari sorted list.
- **screenshot_ui.py:146-149** — `AttributeError: app.laporan_view` (v3.11.30 hapus tab tapi screenshot harness masih load). Fix: hapus 4-line Laporan block.

**P1 dead feature**:
- **in_selisih_view.py:2668,2671** — `"Button-1>"` (malformed bind, leading `<` hilang) → klik chip "SELISIH TERBANYAK BARANG×RESTO" dead (tidak toggle filter ⧩ Nama Barang). Fix: `"<Button-1>"`.

**P0/P1 normalization consistency** (pola asymmetric v3.11.34 — sisi audit canonical, sisi lain RAW):
- **konversi_satuan.py:116,150** — `build_konversi_map`/`lookup_rasio` kunci RAW `.strip()` vs caller (fn_audit v3.11.34) sudah `norm_nama_barang_key` → **rasio lookup miss → PO Menunggu tak terkonversi** (v3.11.34 incomplete). Fix: kedua sisi `norm_nama_barang_key`.
- **fn_audit.py:144-145** (`_attach_so_kemarin` saldo_awal_map) — audit RAW × map canonical → **SO Kemarin salah**. Fix: `.map(norm_nama_*_key)`.
- **fn_audit.py:869-870** (bk_map lookup) — audit RAW × map canonical → **Qty BK NaN → COM wrong**. Fix: sama.
- **append1.py:827-828** (DBS Kategori merge) — `.str.strip().str.upper()` (no whitespace-collapse) vs canonical → **KATEGORI None** on multi-space drift. Fix: `norm_nama_barang_key_series`.
- **append1.py:871,881** (Rekap Mentah KATEGORI) — same pattern. Fix: sama.
- **append1.py:365,373** (KATEGORI Manual config) — `str(k).strip().upper()` (no collapse). Fix: `norm_nama_barang_key`.
- **rincian_po.py:118-119** (DBS Kategori merge PO source) — same. Fix: `norm_nama_barang_key_series`.
- **app.py:3720-3725** (`_kat_norm`) — `str(s).strip().upper()`. Fix: `norm_nama_barang_key`.
- **main.py:256** (`_rekap_barangs`) — `str(b).strip().upper()`. Fix: `norm_nama_barang_key`.

**P3 v3.11.33 regression**:
- **fn_4217.py:174-192** (`_find_col` prefix-match) — bisa pick wrong column bila beberapa kolom ber-awalan sama (`Satuan Harga` vs `Satuan Default`). Fix: ambil **TERPENDEK** (paling spesifik) — mirror `fn_9901._find_column`.

**P3 cleanup**:
- 8 unused imports dihapus (`deviasi_view.py:127,129` restore_tree_view/snapshot_tree_view; `test_ui_redesign.py:489-495,3979` — residual v3.11.30 relokasi parser).
- **README.md** — versi `v3.11.30` → `v3.11.35`; hapus baris `📋 Laporan Deviasi` + `⚖ Komparasi` (tab dihapus v3.11.30); tambah info mode 📈 Analisa di Rekap Selisih IN.

**Verifikasi**: py_compile OK · ruff 66→57 (net improvement) · import app OK · 5 end-to-end test PASS (PO Menunggu konversi 2 KARTON→48 BOTOL dgn case/whitespace drift; saldo_awal_map; bk_map; konversi lookup; kategori multi-space drift).

**Yang TIDAK di-fix** (low impact / high risk — documented for future):
- `po_keterangan._build_map` CANONICAL×RAW in_detail (P1, lower frequency).
- `deviasi_popup._col_code_mask` + `details_popup:844` legacy RAW snaps (P1, legacy data only).
- `followup.py:467-489` legacy RAW snaps migration (P2, migration risk).
- `write_selisih_sheet` + `Laporan Deviasi (Audit)` sheet number_format (P2 cosmetic).
- `fn_4109._norm_barang_key` float-int barcode (P2 low probability).
- `fn_audit:904-918` desc text mixed satuan (P2 log-only).
- Orphan `LAPORAN-COM`/`KOMPARASI` snapshots in followup.json (P2 soft UX).

## v3.11.34 — 3 fix: PO Menunggu mismatch + popup chips dihapus + zebra diperkuat

- **(1) PO Menunggu tidak sesuai Nama Barang — FIX akar** (user: *"PO Menunggu kok tidak sesuai nama barangnya ya?"*). Akar: kunci pasangan PO Menunggu dinormalisasi **asimetris** — sisi audit (append1.py) UPPER+rapat-spasi+segmen-setelah-titik, tapi sisi PO (`fn_audit._po_menunggu_pairs`) cuma `.strip()` (case/whitespace mentah). Pasangan beda ejaan (`"Air Mineral  600ML"` vs `"AIR MINERAL 600ML"`, `"1370.mlgpar"` vs `"MLGPAR"`) tak cocok → `Qty PO Menunggu = 0` padahal PO ada. **Fix**: kedua sisi kini pakai helper kanonik `norm_nama_barang_key` (UPPER + rapat-spasi) + `norm_nama_resto_key` (UPPER + segmen setelah titik) dari `helpers.py` — paritas append1. Verifikasi end-to-end: PO source `"Air Mineral  600ML"` @ `"1370.mlgpar"` (lowercase + double-space) cocok dengan audit `"AIR MINERAL 600ML"` @ `"MLGPAR"` → qty 150 terpasang benar (sebelumnya 0).
- **(2) Popup Rekap Selisih IN — chip per-SOURCE IN dihapus** (user: *"Pop up rekap selisih in shapes shapes kaya 4205. (Bulan lalu), 3224 dan kawan kawan nya hapus aja"*). Popup double-click (`InDetailPopup`) dulu menampilkan 5 chip kotak ringkasan per-sumber: `42.05`, `42.05 (BULAN LALU)`, `32.24`, `32.24 (BULAN LALU)`, `99.01`. Chip itu **dihapus**. Tabel dokumen di bawah TETAP mengelompokkan baris per SOURCE IN (info grup tak hilang). Chip yang dipertahankan: `IN TOTAL` (jumlah semua sumber), `Barang Masuk`, `SO Kemarin`, `Selisih IN`, `COM`. Ini popup berbeda dari panel KPI utama yg sudah dihapus v3.11.30.
- **(3) Zebra Deviasi GR/PCS diperkuat** (user: *"Warna Zebra di tab deviasi gr dan pcs agak perkuat lagi warna nya dikit"*). `theme.ROW_ODD`: `#f8fafc` (slate-50, nyaris tak terlihat) → `#f1f5f9` (slate-100, lebih jelas). `ROW_EVEN` tetap `#ffffff`. Juga dirapikan: `in_selisih_view.py` InDetailPopup + main tree yang hardcoded `#f8fafc` kini pakai konstanta `ROW_EVEN`/`ROW_ODD` (paritas theme, sekali ubah — semua view ikut). Catatan: `setup_tree_tags` helper + base `Treeview` style juga baca konstanta ini → zebra di SEMUA tab (Pivot, Rekap Selisih IN, Rincian PO, dll.) ikut diperkuat seragam.
- **Verifikasi**: py_compile OK · ruff 8 (baseline 8 — net zero) · import app OK · test PO Menunggu end-to-end PASS (3 assertion: Air Mineral=150, Ayam=50, Gula Pasir=0).

## v3.11.33 — Fix format file 4217 baru (kolom satuan "Satuan #")

- **Masalah**: file `4217.xlsx` format baru (commit `212c8dc "PERUBAHAN FILE 4217"`) menamai kolom satuan **`Satuan #`** (dengan suffix ` #`), sedangkan engine `fn_4217._find_col` hanya cocok **exact** dengan kandidat `["Nama Satuan", "Satuan"]`. Hasilnya: `sat_col = None` → **kolom SATUAN kosong (`""`) untuk SEMUA 1.257 baris output**. Akibat downstream: pasangan GR/PCS tanpa rekap SO kehilangan satuan (fallback `append1.py` baris 1041 useless), baris bisa terbuang senyap oleh pivot Deviasi GR/PCS. Engine **tidak crash** — tapi data SATUAN hilang senyap.
- **Fix**: `_find_col` sekarang **exact-match dulu** (preserves perilaku file lama), **lalu fallback prefix-match** — kolom pertama ber-AWALAN nama kandidat. `"Satuan #".lower() == "satuan #"` exact-gagal, tapi `.startswith("satuan")` cocok → SATUAN terbaca benar. Future-proof untuk varian export lain (`Satuan (GR)`, `Satuan Utama`, dsb.).
- **Verifikasi end-to-end** (file `4217.xlsx` 590 baris): 1.257 baris output, 16 resto, 7 kategori. SATUAN kini berisi 8 varian: `GR (625) · PCS (388) · PACK (132) · UNIT (74) · ML (16) · BOTOL (16) · LEMBAR (5) · KG (1)` — sebelumnya semua `""`.
- Kolom `Kategori Barang` & `Nama Barang` (exact-match) tak berubah — fallback prefix tak terpicu untuk mereka (sudah cocok exact). Kolom `Total Nama Gudang` tetap dibuang oleh `_SUMMARY_COL_RE` (sudah benar sebelumnya). Kolom `Unnamed: 6/8/17` (empty) tetap terbuang oleh mask `NAMA RESTO != ""`.
- **Risiko rendah**: 1 file berubah (`fn_4217.py`), method `_find_col` cuma dipanggil 2× di file itu (kategori + satuan); exact-match diutamakan → file lama tak terdampak.

## v3.11.32 — Zebra per-grup di tab Deviasi GR & PCS

- **Penanda visual batas grup Nama Barang**: tabel Deviasi GR & Deviasi PCS kini memakai **pita latar zebra per-grup** — baris dalam kelompok Nama Barang sama mendapat warna latar sama, dan paritas berganti (putih `#ffffff` ↔ slate-50 `#f8fafc`) tiap kali Nama Barang berubah di baris berikutnya. Batas antar-grup kelihatan instan. User: *"tampilan di tab deviasi gr dan deviasi pcs untuk tiap nama barang yang beda ada semacam penanda visual oh ini sudah grup barang lain."*
- **Implementasi**: method baru `_apply_group_zebra(tree)` walk `tree.get_children` di **urutan tampak saat ini**, lookup Nama Barang per iid via `self._row_snaps`, toggle paritas `evenrow`/`oddrow` pada group boundary. Dipasang dinamis (bukan dibakar di payload) lewat `_reapply_render_decorations` — jadi **ikut urutan sort aktif**: default sort (Nama Barang) → banding jelas; sort kolom lain (CEK/Nominal) → otomatis adaptif. Idempoten (strip zebra tag lama sebelum re-apply).
- **Berlaku juga untuk clone ⛶ Perbesar** (fullscreen popup) — `tree` dilewatkan sebagai param.
- **Tag per-cell (COM Tinggi/Rendah foreground, hl_cell bg, neg_cell) tak konflik**: `com_*_cell` hanya set `foreground` → bg zebra tembus; `hl_cell` set bg pada cell Deviasi/SO_H (perilaku lama tetap). Re-using tag `evenrow`/`oddrow` vestigial yang sudah di-configure sejak v3.9.x (pernah dipakai era merge-vertikal, dibuang v3.9.61, kini dihidupkan lagi dinamis).
- **Risiko rendah**: tidak ubah sort/filter/export/selection; hanya pasang tag row-level pasca-render/sort/clone-filter.

## v3.11.31 — Analisa Rekap Selisih IN diganti (tabel selisih) + dead code dibersihkan

- **Analisa mode 📈 (tab Rekap Selisih IN) diganti total**: 6-seksi reconciliation lama (1·Umur Gantung · 2·Leaderboard Resto · 3·Sistemik vs Lokal · 4·Resolve-Rate · 5·Anomali ΔSO · 6·COM Minus) **dihapus**; diganti tabel **SELISIH** sederhana: kolom `# · Resto · Tanggal · Nama Barang · Selisih IN · KATEGORI`, urut `|selisih| ↓` (baris selisih terbesar di atas), klik judul kolom = sort ulang (↕ toggle asc/desc), baris positif hijau `#15803d` · negatif merah `#b91c1c`. Sumber = frame TERFILTER rentang tanggal + ⧩ + filter Resto (PRA checkbox "Hanya Selisih ≠ 0" — analisa tetap melihat semua baris bermasalah). Header ringkasan: `N baris selisih (≠0) · Σ|selisih| = Y · X resto · Z barang · M baris total`. Cap render 2.000 baris (performa). User: *"di tab rekap selisih IN bagian analisa, aku pengen ditampilkan selisih resto dan nama barang dan tanggal. hapus aja analisa analisa sebelum nya ganti dengan yang baru."*
- **Dead code dibersihkan** (~600 baris): `_compute_analisa` (6-seksi payload) → `_compute_analisa_rows`; `_render_analisa` (6-seksi canvas+sections) → render `ttk.Treeview`; dihapus: `_analisa_helpers`, `_analisa_sec`, `_open_analisa_section` (popup ⤢ Perbesar), `_tgl_short`, `_as_umur`/`_as_resto`/`_as_sistemik`/`_as_resolve`/`_as_anomali`/`_as_comminus` (6 builder seksi), class attrs `_A_TREND_FG` & `_ANALISA_SEC_META`, import `AccentButton` level-modul (kini hanya dipakai via import lokal di popup InDetailPopup & dialog export), import `ClassVar`. Kolom aux `Delta SO`/`Qty BK` di `_compute_base` **dipertahankan** (masih dipakai saldo/COM ops, bukan milik analisa). Toggle SegmentBar `📋 Tabel / 📈 Analisa` & mekanik payload cache tak berubah. User: *"Hapus juga dead code nya."*

## v3.11.30 — 6 permintaan user (rank, filter, tab, beda-sendiri, COM, KPI)

- **Rank DIHAPUS TOTAL dari kolom CEK** (tab Deviasi GR & PCS): era segmen "Rank N" (v3.11.27-29) ditutup — sel CEK kini murni label anomali + segmen analisa; `_grank_map` & seluruh jalur rank dibubarkan; sort kolom CEK kini teks label murni.
- **Filter ⧩ "only select this"**: KLIK-KANAN sebuah nilai di popup filter = nilai itu menjadi satu-satunya seleksi + popup tertutup (user: "misal aku mau filter 1 barang aja aku harus uncek semua"); hint di popup diperbarui; berlaku untuk semua kolom filter di semua tab.
- **Tab 📋 Laporan Deviasi DIHAPUS + dead code** (user: "Hapus tab laporan deviasi dan dead code nya"): 3 mode (⚖ Komparasi File Deviasi · 🚨 Anomali COM · 💰 Nominal (H)) dibongkar; modul `komparasi_deviasi_view.py` / `laporan_deviasi_view.py` / `nominal_deviasi_view.py` dihapus; parser pindah ke `deviasi_file.py`. **Yang tetap hidup**: file deviasi bulan lalu kini dimuat APP-LEVEL (⚡ Otomatis pasca-pipeline / tombol 📂 kartu DEV BULANAN ⚙️ Config) → kolom Dev. Bulan Lalu + analisa lalu-kini tab 📦/🧩 + popup Nominal Deviasi tetap berfungsi.
- **"Beda dari Resto Lain" kini DATA SAAT INI** (tanpa file bulan lalu — user: "kok seperti nya belum"): arah deviasi resto MINORITAS dalam grup Nama Barang (grup ≥3 baris; berlawanan ≥3× searah & ≥2; 0/netral dikecualikan); label "(Surplus · 18/20 resto lain Defisit)"; syarat dua-periode & gate file ⚖ dibuang.
- **Ambang COM**: default **90%** (dulu 50 — user: "Default 90% aja"); ganti ambang = langsung apply (sudah ada, dipertahankan); sel CEK baris ber-segmen COM kini **DIWARNAI** — COM Tinggi rose #be123c · COM Rendah teal #0f766e (tag cell Tk 9; fallback tag baris).
- **Kartu KPI Rekap Selisih IN DIHAPUS** (user: "shapes kotak seperti total baris. OK (matching) ini semau dan teman2 nya hapus aja"): panel TOTAL BARIS · OK (MATCHING) · VALID · CUT-OFF RESOLVED · DEVIASI MURNI · DEV MURNI·PO · SISA GANTUNG · COM MINUS tak lagi dibangun; kolom Hasil Audit di tabel tetap utuh.

## v3.11.29 — Rank unik per grup & kategori non-stok dibuang

- **Rank unik per grup**: seri antar grup berdeviasi DIKIKIS — tiap grup nama barang dapat nomor rank **berbeda** 1..N di kolom CEK (tab Deviasi GR & PCS). Sebelumnya grup dengan Σ|Deviasi| yang sama berbagi nomor sama (pola 13,13,13,16 — banyak grup kecil PCS tampak "rank sama semua"). Tie-break deterministik: nama barang alfabetis. Grup Σ|Deviasi| = 0 tetap tanpa prefiks Rank.
- **Identifikasi Kategori Manual**: barang ber-kategori 42.17 non-stok — **SUPPLIES [OTHERS], 00.COST, 21.COST.ASSET, 20.ASSET.ASSET- TIDAK BOLEH** — **dibuang di awal**: tidak pernah tampil di daftar (mode filter apa pun, termasuk "Semua"), keluar dari dropdown, tidak menulis baseline BARU; match versi-toleran (varian "…V.2" ikut terbuang); status bar menambah segmen "N non-stok dibuang". Murni tampilan — pipeline 42.17 tetap membaca saldo utuh (dipakai pasangan kolom Sistem di tab Deviasi).

## v3.11.28 — Fix rank & identifikasi manual

- **Fix rank "sama tiap grup"**: grup dengan Σ|Deviasi| = 0 tidak lagi diberi prefiks "Rank N" (dulu `method="min"` membuat semua grup nol berbagi nomor rank sama — konvensi sheet asli: deviasi 0 → rank kosong); rank dihitung 1..N hanya di antara grup berdeviasi; seri antar grup berdeviasi tetap dipertahankan.
- **Identifikasi Kategori Manual (tab Config)**: default filter = **Whitelist 42.17** (match versi-toleran seperti pipeline — kategori 42.17 kosong disembunyikan); kolom baru **"Di Deviasi Weekly"** (✓/✗ eksak dari nama barang yang terbaca folder rekap, bukan proksi kategori app); sort prioritas: **belum ada di deviasi weekly → tanpa kategori app → BARU → nama**; ✗ weekly ditandai merah; status bar menyebut jumlah belum-direkap.

## v3.11.x — Kolom CEK analisa & era merge-vertikal (ditutup)

- **v3.11.27** — Revert total merge-vertikal (dinilai jelek): tabel kembali datar per-baris; **kolom Rank dihapus, peringkatnya pindah ke kolom CEK** sebagai segmen analisa pertama (mis. "Rank 3 · Turun Drastis · …").
- **v3.11.22** — Segme CEK "Beda dari Resto Lain" dengan ambang rasio: resto lain berlawanan ≥ 3× searah (dan ≥ 2), label menyertakan rasio (mis. "18/20 resto lain Defisit").
- **v3.11.21–26** — Eksperimen merge-vertikal kolom CEK & Rank (statis ala Rincian PO, anotasi ↳, struktur induk-anak) — seluruhnya dibongkar di v3.11.27.
- **v3.11.19** — Nama barang diulang tiap baris (paritas file Excel user) — bug "nama barang hilang" tuntas permanen.
- **v3.11.13** — UI dibersihkan dari teks/emoji dekoratif berlebih.
- **v3.11.12** — Ambang COM tinggi/rendah dapat diatur (±%).
- **v3.11.10** — Audit 5-agen: 23 bug terverifikasi diperbaiki + fix crash live.
- **v3.11.5–8** — Rumus Selisih IN kembali BM − IN; identifikasi kategori manual bersumber 42.17; papan selisih terbanyak barang×resto.

## v3.10 — Basis selisih & analisa baru

- Basis selisih "SO kemarin", kolom COM, mode Analisa di Rekap Selisih IN.
- v3.10.1 — 17 bug audit ditutup.

## v3.9.x — Konsolidasi besar (highlight)

- **v3.9.68** — Gerbang tes CI: job `tests` (ruff + suite UI + mock + smoke) wajib hijau sebelum build EXE.
- **v3.9.66** — Filter persisten antar sesi (per tab + zoom).
- **v3.9.61–65** — Restrukturisasi tab Nominal Deviasi, Ctrl+F cari di tabel, zoom Ctrl+Scroll, fix rank per-baris.
- **v3.9.48** — Tampilan HD tajam (DpiAware) + zoom 50–200%.
- **v3.9.46–57** — Kategori rekap mentah, komparasi minggu ikut TANGGAL H, perbaikan filter kategori, sticky nama barang (era merge awal).
- **v3.9.34–45** — Kolom Nominal (Harga 41.09 × Qty), tab Nominal Deviasi per resto, Rincian PO ↳ keterangan/pemasok/status, seleksi sel ala Excel.
- **v3.9.27–33** — Mode hitung bulan, CEK RI Balancing, popup deviasi diperbesar + Nomor PO & COM, PO menunggu sebagai penjelas deviasi.
- **v3.9.19–26** — Kolom analisa, hapus risiko/benchmark, default kategori, nama resto PO, filter nilai-data-ada.
- **v3.9.5–18** — Deep audit bergelombang (P1–P3), mode Komparasi File Deviasi, median anomali COM antar-tanggal, kategori deviasi 5 kolom, fokus resto 1. DEVIASI WEEKLY, ikon & style dirapikan.
- **v3.9.1–4** — TANGGAL H shared 1×, export + audit, Rincian PO ringkas, style ala aplikasi Waste.

## v3.0 – v3.8 — Fondasi

- **v3.8** — Rekap Selisih IN 1–31, pivot 25•–31• lengkap, export PIVOT + per resto.
- **v3.7** — Engine 3,5–4× lebih cepat (output identik) + fix deep audit.
- **v3.6** — Hide/unhide kolom, audit rekonsiliasi dari data app, default tanggal 26 lalu → 31 berjalan.
- **v3.5** — Mode Audit Rekonsiliasi (port macro VBA).
- **v3.4** — Lebar kolom adjustable, SO bulan lalu, tab Rekap Selisih IN.
- **v3.2–3.3** — Tab ☑ Follow Up (persist + export), sort linear (0,7 dtk di 50k baris), fix follow-up setelah sort.
- **v3.1** — Filter menempel di header kolom (ala AutoFilter), perbesar tabel, pivot per resto.
- **v3.0** — Total UI/UX redesign (slate + teal, card-based, KPI cards, konsol log gelap).
