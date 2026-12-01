"""
app.py — Shell UI Stock Monitoring vX.Y.Z.

Struktur jendela (ala aplikasi Waste):
    ┌────────────────────────────────────────────────────┐
    │ ⬛ Toolbar gelap: 📊 judul + vX.Y.Z  + [💾 Export] │
    ├────────────────────────────────────────────────────┤
    │ Tab modern ber-ikon (9 tab, fungsi tidak berubah) │
    ├────────────────────────────────────────────────────┤
    │ Konten card-based per view (tabel lebar & besar)   │
    ├────────────────────────────────────────────────────┤
    │ StatusBar: ● status data + ringkasan baris          │
    └────────────────────────────────────────────────────┘

10 tab:
  1. ⚙️ Config          : RootPath + info config + Identifikasi Kategori
                          Manual (default filter Whitelist 42.17; kolom
                          "Di Deviasi Weekly"; sort belum-direkap dulu)
  2. 🚀 Proses          : kontrol pipeline + KPI + konsol log gelap
  3. 🧮 Pivot Table     : pivot matrix Excel-like (per resto default;
                          rentang tanggal default tgl 25-31 bulan lalu
                          s/d 31 bulan berjalan; v3.17.0 — baris 10.%
                          Growth Deviasi dari 3.DEVIASI, hanya mode
                          TANGGAL: (Dev(t)−Dev(t−1))÷|Dev(t−1)|×100)
  4. 📦 Deviasi GR      : wide matrix + CEK anomaly (satuan GR) + ✓;
                          satu-satunya input TANGGAL H + Apply H
                          (berlaku juga ke tab PCS) + spinbox AMBANG
                          ACR to BOM + kolom Nominal
  5. 🧩 Deviasi PCS     : wide matrix + CEK anomaly (non-GR) + ✓ (chip
                          H read-only, ikut tab GR; spinbox ambang ACR
                          sinkron) + kolom Nominal
  6. 📤 Rekap Selisih IN: SATU tabel IN (Accurate) vs Barang Masuk +
                          kolom SO + kolom Hasil Audit (logika macro
                          VBA × data app) + drill-down
  7. ☑ Follow Up        : daftar baris tercentang + export
  8. 🛒 Rincian PO      : rekap PO + item (baris teal/putih)

(v3.12.1 — tab ⚖ Laporan Versus DIHAPUS (user: "hapus tab laporan
versus") — view/export/parser kolom ekstra dibongkar bersama dead
code-nya, pola v3.11.30. File deviasi bulan lalu tetap dimuat app-level
→ kolom 'Nominal Deviasi Bulan Lalu' tab 🧮 + analisa lalu-kini tab
📦/🧩 tetap hidup.)

(v3.17.0 — anak tab 'Analisa Kronis' (tab 🧮 Nominal Deviasi) DIHAPUS
bersama dead code-nya (user: "hapus aja tab analisa kronis dan dead
code nya hapus" — view, hitung_saldo_minus_kronis, kolom Frek Minus,
jalur semua_sumber, threshold pra-pipeline) — pola v3.12.1. Anak tab
tersisa: Per Resto · Tanpa Harga · Saldo Sistem Minus.)

(v3.11.30 — tab 📋 Laporan Deviasi DIHAPUS total bersama 3 modenya
— ⚖ Komparasi File Deviasi · 🚨 Anomali COM · 💰 Nominal (H) — user:
"Hapus tab laporan deviasi dan dead code nya". Yang bertahan: file
deviasi bulan lalu kini dimuat app-level (auto folder config / tombol
📂 kartu DEV BULANAN) → kolom 'Dev. Bulan Lalu' + analisa lalu-kini
tab 📦/🧩 + popup Nominal Deviasi tetap hidup; parser pindah ke
src/ui/deviasi_file.py.)

Pipeline dijalankan di thread terpisah; log stdout dipipakan lewat
queue thread-safe; tombol Stop mengirim stop_event yang dicek pipeline
di checkpoint major. Placeholder "vX.Y.Z" pada docstring ini
disubstitusi ke APP_VERSION saat import (judul/statusbar selalu
menampilkan versi aktual).
"""
import contextlib
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import warnings
from pathlib import Path

# Suppress openpyxl noise warnings (no default style, etc.)
warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import pandas as pd

# Pastikan parent folder di sys.path agar `from src...` jalan
# v3.9.62 — _BASE frozen-aware: dihitung INLINE (bootstrap — sys.path
# harus siap SEBELUM import src.*); modul bersama app_base_dir() dari
# src/config.py (dipakai CONFIG_PATH/_SETTINGS_PATH) di-import SETELAH
# sys.path siap — mode PyInstaller → base = folder .exe.
_BASE = (Path(sys.executable).resolve().parent
         if getattr(sys, "frozen", False)
         else Path(__file__).resolve().parent.parent.parent)
if str(_BASE) not in sys.path:
    sys.path.insert(0, str(_BASE))

from src.config import app_base_dir as _app_base_dir

# v3.9.72 — FIX (audit UX 2-c / startup -300..500ms): import src.main
# TIDAK LAGI di level modul — rantai import itu menyeret SELURUH graf
# pipeline (semua fn_*.py + queries + rincian_po) plus openpyxl (via
# export_sheets) ke waktu STARTUP app padahal pipeline baru dibutuhkan
# saat user klik MULAI. Kontrak nama TETAP: run_pipeline/PipelineStopped
# tetap atribut modul src.ui.app (test §68 mem-monkeypatch
# _appmod.run_pipeline sebelum menjalankan worker) → keduanya None di
# import-time dan diikat SEKALI oleh _ensure_pipeline_symbols() di
# KEPALA worker (sebelum blok try — except-clause butuh nama terikat).
# Test yang mem-patch src.ui.app.run_pipeline TIDAK ditimpa: binding
# run_pipeline hanya dilakukan bila masih None.
run_pipeline = None          # diikat _ensure_pipeline_symbols() (worker)
PipelineStopped = None       # idem — dipakai except worker + isinstance
from src.pipeline.fn_4217 import DEFAULT_KATEGORI_WHITELIST
from src.pipeline.helpers import (
    KATEGORI_REKAP_VALUES,  # v3.11.45 — dialog kategori: rekap dulu
    norm_nama_barang_key,  # v3.11.35 — _kat_norm kanonik (rapat-spasi)
    norm_nama_barang_key_series,  # v3.11.44 — instant-apply kategori manual
    read_cache_invalidate,
    read_cache_reset_counters,
    read_cache_stats,
)
from src.ui.anomali_radar_view import AnomaliRadarView  # v3.18 — 🚨
from src.ui.deviasi_file import (  # v3.11.30 — parser file deviasi (relokasi
    _BULAN_NAME,  # dari komparasi_deviasi_view — tab 📋
    auto_bulanan_paths,  # Laporan Deviasi dihapus total)
    bulan_mundur_list,
    parse_deviasi_file,
)
from src.ui.deviasi_view import (
    DeviasiView,
    SharedACRThreshold,
    SharedCekRingkas,  # v3.20.0 — mode tampilan CEK Ringkas/Lengkap
    SharedComAmbang,
    SharedDrastisAmbang,  # v3.11.56 — U6: ambang Turun/Naik Drastis bersama
    SharedKategori,  # v3.18.6 — kategori ter-link 📦/🧩/🚨 Radar
    SharedManualAmbang,  # v3.11.56 — U6: ambang Hitung Manual bersama
    SharedPivotCache,
    SharedSaldoSistemMode,  # v3.11.40 — mode saldo sistem 42.17/pivot
    SharedTanggalH,
    load_acr_threshold,
    load_cek_ringkas,  # v3.20.0 — persist mode tampilan CEK
    load_com_ambang,
    load_drastis_ambang,  # v3.11.56 — U6: persist ambang Drastis
    load_h_preset,  # v3.11.56 — pra-pipeline: H preset
    load_manual_ambang,  # v3.11.56 — U6: persist ambang Hitung Manual
    load_saldo_sistem_mode,
    save_acr_threshold,  # v3.11.56 — pra-pipeline: persist ambang
    save_com_ambang,
    save_drastis_ambang,  # v3.11.56 — U6
    save_h_preset,  # v3.11.56 — pra-pipeline
    save_manual_ambang,  # v3.11.56 — U6
    save_saldo_sistem_mode,
)
from src.ui.diagnostics import (  # v3.15 — observabilitas persisten
    log_callback_exception,  # (app.log rotasi + crash.log
    log_crash,  # ber-timestamp + excepthook global)
    mirror_text,  # mirror konsol UI → file
    setup_diagnostics,
)
from src.ui.export_sheets import ExportCancelled, add_pivot_sheet, tgl_label
from src.ui.followup import FollowUpStore
from src.ui.followup_view import FollowUpView
from src.ui.in_selisih_view import InSelisihView
from src.ui.nominal_resto_view import NominalRestoView
from src.ui.pivot_view import PivotTableView
from src.ui.refresh_sources import RefreshSourcesDialog
from src.ui.rincian_po_view import RincianPoView, _resto_name
from src.ui.theme import (
    C_AMBER,
    C_BG,
    C_CARD,
    C_GREEN,
    C_HEADER,
    C_ORANGE,
    C_RED,
    C_TEXT_MUTED,
    apply_theme,
    ctrl_wheel_dispatch,
    font,
    rescale_named_fonts,
    set_ui_scale,
    set_zoom_wheel_handler,
)
from src.ui.widgets import (
    AccentButton,
    DangerButton,
    GhostButton,
    KpiCard,
    KpiRow,
    LoadingOverlay,
    NotebookTabTooltips,
    Spinner,
    StatusBar,
    Toolbar,
    auto_fit_columns,
    fmt_int_id,
    gc_shield_acquire,
    gc_shield_release,
    install_wheel_router,
    make_log_console,
    make_tree,
    open_tree_find,
    run_async,
)


def _ensure_pipeline_symbols():
    """v3.9.72 — FIX (audit UX 2-c / startup): import src.main SEKALI
    secara LAZY (pertama kali dipanggil) dan kembalikan kelas
    PipelineStopped.

    Mengapa helper (bukan import langsung di fungsi worker): except-
    clause ``except PipelineStopped:`` mengevaluasi NAMA MODUL pada saat
    exception propagasi — binding global HARUS sudah terjadi SEBELUM
    blok try; helper ini dipanggil di KEPALA worker (jalur asli) dan
    lazily di _on_pipeline_done (jalur test yang memanggil done secara
    langsung dgn instance _PS68 — src.main biasanya sudah di sys.modules
    saat itu, binding = murah).

    Anti-timpa monkeypatch test: ``run_pipeline`` hanya diikat bila masih
    None — test §68 mem-patch src.ui.app.run_pipeline SEBELUM worker
    jalan; patch itu bukan None → binding dilewati → worker tetap
    memanggil versi patch. PipelineStopped dipakai sbg penanda
    'sudah diimport' (kelas tak pernah dipatch test → aman)."""
    global run_pipeline, PipelineStopped
    if PipelineStopped is None:
        from src.main import PipelineStopped as _PS
        PipelineStopped = _PS
        if run_pipeline is None:
            from src.main import run_pipeline as _RP
            run_pipeline = _RP
    return PipelineStopped


# --- Konstanta UI -----------------------------------------------------------
APP_TITLE = "Stock Monitoring"
APP_VERSION = "3.20.2"  # v3.20.2 — FIX 'TANPA SISTEM' TIDAK TERDETEKSI SAAT DI-PETA 42.17 SALDO 0 + AUDIT LINTAS JALUR (user: "kenapa SBYDAR Mika/cup dipping So 25 lebih dari 0 dan sistem 0 tidak terdektsi tanpa sistem dikolom cek tab deviasi pcs dan deviasi gr" + "Cek juga bug analisa di kolom Cek barangkali ada eror yang serupa dengan tanpa sistem"): (A) FIX cond_tanpa_sistem — 'Tanpa Sistem' kini DUA bentuk gap sistem: (a) pasangan tak ada di peta 42.17 (kontrak v3.20.0) ATAU (b) ADA di peta tapi saldo sistem TEPAT 0 (keep_zero — kasus user SBYDAR MIKA/CUP DIPPING (V.20): SO_25 24.916 nyata, Sistem '-' = 0, dulu CEK hanya 'Shift Deviasi +6'): v3.20.0 salah kelas 'saldo 0 = informasi sah' — keberadaan baris hanya bukti sistem MELACAK barang, BUKAN bukti deviasi terverifikasi; sistem bilang stok KOSONG padahal fisik ada = sistem TIDAK memiliki saldo barang itu → Deviasi = SO murni (24.916 − 0) sama tak terverifikasinya dgn pasangan tak di-peta; implementasi _sis_nol = _ss_mask & (sistem == 0) → cond = ((~_ss_mask) | _sis_nol) & _so_h_rec & (so_h != 0); kontrak lain utuh (di-peta saldo > 0 → bukan label; SO 0 → tanpa label apapun nilai peta [fix v3.20.1 utuh]; so_h < 0 saldo minus nyata → tetap ber-label; mode pivot / peta kosong → kondisi mati; prioritas tetap ke-2 sbg LABEL UTAMA — label pola angka mis. Shift Deviasi turun jadi segmen + badge +n); tab 📦 GR & 🧩 PCS keduanya (pivot cache dikongsi — _compute_pivot satu tempat); legend disinkron 'Tanpa Sistem · Saldo SO rekap ADA (≠0) · saldo 42.17 TIDAK/NOL'. (B) AUDIT LINTAS JALUR kelas error serupa (saldo 0 keep_zero diperlakukan salah sbg 'tak ada data' — falsy-check): HASIL HANYA cond_tanpa_sistem yang salah kelas; jalur saudara SUDAH BENAR (notna()/is-not-None — 0 = nilai NYATA 'sistem bilang stok kosong') & di-PIN §118 supaya tak bisa regresi senyap: engine Shift Deviasi titik H = |SO_H − 0| · popup Detail Deviasi baris H (Saldo Akhir 0 & Deviasi = SO_H − 0 persis tabel utama) · nominal tab 🧮 Qty = SO_H − 0 · analisa lalu→kini (label struktural tetap utama, segmen analisa basis deviasi peta mengikuti di belakang); kolom Sistem tabel utama sudah di-PIN §86-b. Tests: §117 A5 DITULIS ULANG (kontrak baru — RMAP di-peta saldo 0 + SO 30 → LABEL UTAMA) + A7/A8 BARU + B1 diperluas + §118 BARU 4 cek (A1 engine/B1 popup/C1 nominal/E1 analisa urutan). Suite: 1775 PASS 0 FAIL + mock ALL PASS + ruff 198 = baseline.  # v3.20.1 — FIX CEK 'TANPA SISTEM' PALSU SAAT SO(H)=0 + KOLOM RANK PENGGANITI SO_H+2 (user: "ada bug di mana kondisi SO 0 dan saldo Sistem 0 menghasilkan analisa palsu tanpa sistem padahal kedua nya kosong. Dan ini enggak hanya kondisi SO 0 tapi sistem >0 ya tapi juga kebalikan yaitu Sistem tidak sama dengan 0 tapi SO 0" + "Hapus Kolom SO 27 dalam arti H = 25 dan buat analisa baru yaitu Rank per group Nama Barang dengan rankingkan absolute kuantiti deviasi. Misal TGRGEL, air mineral 2500, MLGPAR air mineral 1230. Maka Kolom Rank untuk TGRGEL 1 karna tertinggi secara absolute kuantii deviasi nya. Tempatkan kolom Rank pada SO 27 jika H = 25 ya sebagia ganti nya"): (A) FIX 'TANPA SISTEM' — cond_tanpa_sistem kini +syarat so_h ≠ 0: baris 1.SO rekap terekam bernilai 0 = saldo SO KOSONG ('Saldo SO ada' bermakna = saldo NYATA ≠ 0) → TAK lagi di-Tanpa-Sistem-kan APAPUN nilai Sistemnya (fallback running-stock 0 MAUPUN > 0 — keduanya dilaporkan user sbg analisa palsu); so_h < 0 (saldo minus tercatat) tetap SAH ber-label; kontrak lain utuh (SO≠0 tak-di-peta → tetap label; di-peta keep_zero → bukan; mode pivot/peta kosong → kondisi mati); legend 'Tanpa Sistem · Saldo SO rekap ADA (≠0) · saldo 42.17 TIDAK'. (B) KOLOM RANK — 'SO_H+2' (heading 'SO_27' saat H=25) DIHAPUS dari tampilan tab 📦/🧩, 'Rank' (50px center) di posisi yang sama (indeks 11 antara In_H+1 & Sistem): peringkat PER-BARIS resto dalam grup Nama Barang by |Deviasi| desc (TGRGEL |2500| → 1, MLGPAR |1230| → 2); IKAT method='min' (pola sheet asli user 13,13,13,16 — sama berbagi peringkat, berikutnya LONCAT); Deviasi 0 = TANPA peringkat ('-'); grup di-key (Nama Barang, kelas satuan GR/PCS — pivot cache dikongsi 📦/🧩, tanpa kelas baris GR & PCS barang sama saling berebut lintas tab); dihitung di _compute_pivot sbg kolom NYATA pivot frame (bukan derived) → popup ⧩ + filter col_sel generik (bug laten acb78a6 era v3.9.65 tertutup by-design) + rank STABIL tak renumber mengikuti filter; sort ▲▼ numerik; data SO_H+2 tetap internal utk snapshot so_p2 follow-up (pola Out_H/BK_H v3.9.34 — fingerprint tak berubah); era merge-vertikal v3.11.16-29 tetap bubaran; prefiks 'Rank N' tetap absen dari teks CEK (kontrak v3.11.30 utuh). Tests: §117 BARU 7 cek (fix: SO-0 & sistem-0 / SO-0 & sistem-40 tanpa label · SO-50 / SO--25 tetap ber-label · di-peta keep_zero · mode pivot mati · render GUI tag cek_tanpa_sistem) + §1/§61-d/§62-g/§62-h/§77-d(×4: ground-truth nilai rank ikat+loncat+nol, ⧩ terisi, filter {'1'} 6 baris, basi 'Stok Seharusnya')/§98-A2 disinkron (Rank indeks 11, SO_H+2 lenyap). Suite: 1769 PASS 0 FAIL + mock ALL PASS.  # v3.20.0 — KOLOM CEK: MODE RINGKAS + LABEL "TANPA SISTEM" (user: "isi dari kolom Cek apakah tidak terlalu panjang jika dimerger semua temuan nya jadi 1 baris gitu? atau ada opsi lain? Cari opsi terbaik ya" + "tambah juga analisa baru yaitu: analisa kolom cek untuk tampilkan analisa 'Tanpa Sistem' jika Saldo SO (File excel dari Folder Deviasi Weekly) ada namun Saldo sistem (File 42.17) tidak ada"): (A) OPSI TERBAIK KOLOM CEK = MODE TAMPILAN RINGKAS (DEFAULT) — sel = LABEL UTAMA (penentu warna/prioritas/footer) + badge '+n' jumlah temuan lain (mis. 'Turun Drastis +2'; segmen tunggal tampil apa adanya); teks gabungan utuh ' · ' 4-6 segmen = 150-200 karakter vs lebar kolom 210px (~30 karakter) — terpotong visual & sulit discan; detail LENGKAP tetap hidup: hover tooltip (teks utuh — muncul juga saat sel ringkas menyembunyikan segmen), POPUP double-click kartu baru 'TEMUAN CEK' SATU BARIS PER TEMUAN ber-warna palet label (deviasi_popup cek_text; cek_filter.CEK_LABEL_COLORS single-source), tombol toolbar 'CEK: Ringkas/Lengkap' utk kembali ke perilaku lama (SharedCekRingkas dibagi 📦/🧩 + persist settings.json key cek_ringkas; ganti mode = re-render TANPA invalidasi pivot cache — display-only); sort ▲▼ Kenaikan/Penurunan (parser %), sort kolom CEK, filter ⧩ + CEK ▾, snapshot follow-up, footer 'CEK n' & warna baris SEMUA tetap baca teks MENTAH _cek_map (satu-sumber kebenaran; display ringkas = _cek_disp_map → _merge_value_get WYSIWYG utk auto-fit/filter clone). (B) LABEL BARU 'TANPA SISTEM' — cond_tanpa_sistem = baris 1.SO rekap Deviasi Weekly ADA di tanggal H (_so_h_rec) TAPI pasangan TIDAK ada di peta saldo sistem 42.17 (folder '6. 42.17'; _ss_mask di-hoist) → kolom Sistem jatuh ke fallback running-stock, angka Deviasi tak bisa dibandingkan ke 42.17 (barang tak terlacak sistem); HANYA aktif mode '4217' & peta non-kosong (mode pivot/peta kosong → mati — tak bisa membuktikan 'tak ada di sistem' tanpa file); saldo sistem 42.17 = 0 = informasi SAH (keep_zero) → BUKAN Tanpa Sistem; SO tak direkam di H tetap milik 'Turun Drastis (SO Tidak Diinput)'; prioritas ke-2 setelah Promix 04/RI Balancing (kelas temuan struktur/provenans data — menentukan cara baca seluruh baris); _CEK_CHECK_LABELS 13→14 label (ikut otomatis CEK ▾ + tag warna cek_tanpa_sistem lime-700 + legend); followup._CEK_CANONICAL_LABELS disinkron (+'Shift Deviasi' yang tertinggal v3.18.1). Tests: helper CEK (_cek33/_row_vals30/_vals38/_cek29/_rendered31/_cek94d*/_merge_raw_runs/§61/§98-A4/§99-A2/§109-B1/§115-B2) kini membaca teks MENTAH _cek_map/display _cek_disp_map (kontrak hitungan tak peka mode tampilan); §109-A1/§115-A1/§115-B1 14/21 label; §2c hint legenda tanpa kata 'klik'  # v3.19.3 — ENGINE v4.1.0 — PARITAS BASIS DEVIASI H: SALDO SISTEM 42.17 (kasus user SUMPIT (V.30) · BJMHAS · PCS — "kena flag di tanggal 16 namun ditanggal 25 yang merupakan kolom H atau key = 25 deviasi nya sudah turun dibanding tanggal 16-24. Ini harusnya aman dan gak kena flag karna deviasi di tanggal 25 atau kolom H nya ternyata turun meskipun tgl 16-24 meningkat coba cek dan deep analisa apakah masukan ku benar atau punya kelemahan?"): MASUKAN USER BENAR — akar masalah FP-4 = DUA definisi Deviasi tanggal H hidup berdampingan: tabel utama 📦/🧩 & popup baris H = SO_H − SALDO SISTEM 42.17 (folder '6. 42.17', mode default "4217") = 31.163, sementara baris '3.DEVIASI' frame yang dibaca engine v4.0.0 = SO − SALDO AKHIR running-stock ≈ 58.394 (saldo running masih minus (20.338); snapshot 42.17 ditarik user = +6.893) → G1/G3 melihat titik H "masih di level baru" (54.846-62.890 tgl 16-24) → baris keluar padahal popup menampilkan 31.163 (SUDAH TURUN) — premis v4.0.0 "deret identik popup" patah TEPAT di baris H setiap kali 42.17 ≠ running-stock. FIX: anomali_shift v4.1.0 — detect_shift_anomalies(+saldo_sistem_map, +saldo_sistem_mode): bila map non-kosong & mode "4217" & pasangan punya baris 3.DEVIASI di H → titik H DIGANTI abs(Σ '1.SO' tanggal H − saldo sistem) — formula PERSIS kolom Deviasi tab 📦/🧩 & popup baris H (baris '1.SO' kini ikut diekstrak _pair_frames; kunci peta dinormalisasi _norm_ss_name/_norm_ss_resto MIRROR konvensi lookup tabel utama/popup); kasus user: titik H 31.163 < band level baru ±36.549 → run PUTUS G1/G3 → TIDAK di-flag (tamat = tak dianalisa — prinsip FP-3); dua arah jujur: saldo sistem −20.338 → dev_h 58.394 TETAP ter-flag dgn angka = kolom Deviasi tabel utama; mode "pivot"/map kosong/None → perilaku v4.0.0 utuh (pemanggil lama/test tak berubah); MEMO single-entry diperluas (data, h, identitas map, mode) — map kosong objek-{} BERBEDA (radar vs deviasi_view) dinormalisasi None supaya tetap BERBAGI; wiring: radar _refresh meneruskan map+mode + LISTENER MODE saldo sistem bersama (toggle 42.17↔Pivot tab 📦/🧩 kini memicu deteksi ulang radar — dulu baris basi mode lama) + deviasi_view CEK 'Shift Deviasi' meneruskan map+mode (paritas radar ↔ label CEK + memo shared — app meneruskan objek peta sama ke kedua view). Tests §116 (8 cek): A1 repro kasus user (tanpa peta: tgl 16 durasi 10 dev_h 58.394 BM 33.000; dgn peta 6.893: LENYAP) · A2 pasangan tanpa entri peta tak tersentuh · A3 mode pivot tanpa override · A4 saldo −20.338 tetap flag (dua arah) · A5 memo identitas · A6 Σ SO dobel + resto ber-titik · B1 radar wiring map (baris lenyap) · B2 listener mode toggle (pivot → baris kembali, Deviasi 58.394).  # v3.19.2 — HAPUS KOLOM "Keterangan PO" DI POPUP (tab Pivot + tab Deviasi GR/PCS) + dead code (user: "pop up di tab pivot kolom keterangan PO hapus aja. POP up di tab deviasi gr dan pcs kolom keternagan PO juga hapus aja ya, hapus juga dead code nya"): (1) details_popup — kolom KETERANGAN PO lenyap dari COLUMNS + blok pengisinya (potensi_po_map/po_nomor_map/po_nomor_map_3243 per baris) + param in_detail/rincian_po_df dibuang; kolom Nomor & Nomor PO data baris TETAP; kolom BARANG MASUK tetap. (2) deviasi_popup — kolom Keterangan PO lenyap dari COLUMNS + pengisi potensi_po_label_for + param in_detail dibuang (pemanggil deviasi_view/radar dibersihkan). (3) pivot_view.load_data — param in_detail/rincian_po_df dibuang; radar.load_data — param in_detail dibuang; wiring app mengikuti. (4) po_keterangan — fungsi mati DIHAPUS: potensi_po_label_for · po_nomor_map(+_build+_NOMOR_CACHE) · po_nomor_for · po_nomor_3243_for; YANG TETAP: potensi_po_map + potensi_po_verifiable + POTENSI_PO_LABEL (segmen CEK "Potensi PO belum dibuat" tab 📦/🧩) · po_nomor_map_3243 + po_status_map_3243 (kolom Nomor/Status PO tab Saldo Minus). (5) import Optional dead dihapus. Tab Rincian PO (anotasi ↳ Pemasok) TIDAK tersentuh — itu tabel, bukan popup. Tests §28 (12 kolom) + §86 d/e (kolom hilang, param dibuang).  # v3.19.1 — FILTER HELPER CEK MULTI-PILIH (user: "oiya filter helper CEK bisa multi filter ya"): combobox CEK v3.18.7 → CekFilterBar (file BARU src/ui/cek_filter.py) — tombol "CEK ▾" + jendela checkbutton multi-pilih (match-ANY: baris "COM TINGGI · BEDA TANGGAL" lolos bila salah satu tercentang); domain TETAP 20 label ringkasan kanonik tanpa angka (kecocokan prefix _cek_label_hit dipertahankan — 'COM Tinggi (+25)' cocok 'COM Tinggi'); opsi '(tanpa CEK)' utk baris tanpa label; Reset/tanpa-seleksi = semua lolos; capture/restore lintas sesi kini list label (format string lama tetap dibaca); cek_label_hit dipindah ke cek_filter.py (alias utk pemanggil lama — anti import melingar). Tests §115-B1..B5 (multi match-ANY + capture/restore list + migrasi string lama).  # v3.19.0 — ENGINE v4.0.0 — REDesign AKURASI SHIFT DEVIASI (2 kasus false positive user: "kenapa bisa kedetect shift deviasi denan rasio ratusan kali? padahal kan deviasi di tanggal 25 atau kolom H nya kecil aja dibanding base line atau hari hari kemarin dan naik nya cuman 1 hari aja di tanggal 24" + sebelumnya growth bertahap 1-25): 4 GERBONG VALIDASI — G1 run ≥2 hari BERSAMBUNG di level baru (tgl yang turun memutus run — spike 1-hari gagal, akar Rasio ×857,9 STEROFOAM KGNSUD: tgl 24 = 6.007, tgl 25 KEMBALI 4), G2 MENDADAK (lompatan 1-hari ≥ 50% jarak baseline→level — growth bertahap/ramp ditolak, substitusi gate Theil-Sen v3.18.4), G3 MASIH AKTIF DI H (nilai terakhir masih di level baru — spike yang sudah tamat tak tampil), G4 AMANG (≥×2 baseline DAN Δ absolut ≥ 5 anti-noise); deret dibaca LANGSUNG dari baris 3.DEVIASI per pasangan (identik popup Detail Deviasi — radar & popup tak mungkin bertentangan); record +field kategori utk filter lintas-tab; shift_segment_text + MEMO single-entry di-PORT utuh (API pemanggil tak berubah). Verifikasi demo 5 kasus PASS (STEROFOAM tak terdeteksi · BJMHAS tetap benar tgl 23 durasi 3 cocok IN 1.000 · ramp tolak · spike-tengah vs shift-ujung · baseline-0 terdeteksi).  # v3.18.7 — FILTER HELPER CEK (user: "di kolom Cek tab deviasi gr dan pcs itu seperti nya perlu helper filter. Buat filter seperti Akfit/non yaa jadi nama filter nya CEK dan isi nya ringkasan aja misal: ACR TO BOM / COM RENDAH / COM TINGGI / BEDA TANGGAL / SHIFT DEVIASI dan lain lain jadi gak perlu sebut angka nya kalau di filter helper ini"): combobox CEK di kartu Filter tab 📦/🧩 (pola AKTIF/NON) — Semua + 20 LABEL RINGKASAN tanpa angka (13 label kanonik + COM Tinggi/Rendah + Potensi PO + Beda dari Resto Lain + Peningkatan/Penurunan Qty + Berubah Arah); kecocokan _cek_label_hit = prefix segmen teks CEK ('COM Tinggi (+25)' cocok 'COM Tinggi'); 0-baris jujur + capture/restore + reset (pola AKTIF). Tests §115 (6 cek).  # v3.18.6 — FILTER KATEGORI RADAR TER-LINK 📦/🧩 (user: "di tab radar anomali juga bisa filter kategori ya misal Deviasi atau packaging sama kaya di tab deviasi gr dan pcs dan kateogri nya ngelink ke deviasi gr dan pcs misal di situ buka apa maka di radar anomali juga bakal memfilter kateogri itu"): SharedKategori (pola SharedTanggalH) dibagikan 📦 GR · 🧩 PCS · 🚨 Radar — ganti kategori di salah satu → ketiganya ikut; radar: combobox KATEGORI lintas satuan + peta _pair_kategori_map + filter kategori_match_mask kanonik + tooltip Kategori + load_data ikut shared; deviasi: _on_kategori_changed push shared + listener (guard _load_depth). Tests §114 (7 cek).  # v3.18.5 — ⚑ TANGGAL KEJADIAN DI POPUP (user: "waktu pop up muncul di tab radar anomali kasih tanda dong di bagian tanggal nya yang terpicu nya mungkin warna gitu biar aku langsung lihat oh dari tanggal ini kelihata anomali nya gitu"): show_deviasi_popup/DeviasiPopup param mark_tgl — baris Tanggal == tgl_shift berprefiks ⚑ + latar amber kuat #FDE68A (Tk 9 per-cell tag shift_tgl; Tk 8 baris utuh) + footer legenda; radar double-click meneruskan rec tgl_shift; tanpa mark_tgl = perilaku lama utuh. Tests §113 (5 cek).  # v3.18.4 — ENGINE SHIFT: NAIK BERTAHAP (RAMP) ≠ SHIFT (user — popup CUP 16 - BAKSO · MLGPAR PCS deviasi 55→103 bertahap tgl 1-25: "kenapa jadi terdeteksi shift deviasi? padahal menurutku itu wajar karna naik nya deviasi atau growth nya deviasi naik bertahap dan bukan langsung melonjak konsisten gitu dari tanggal 1 sampai 25 nya coba cek lagi"): GATE STABILITAS LEVEL — slope Theil-Sen jendela level × span tanggal ≥ STAB_FRAC (0,35)×Δ → seri masih memanjat = ramp bertahap → SKIP (BJMHAS panjatan 97 = 8,7% dari Δ 1.119 lolos; CUP 16 41 = 57% dari Δ 71,5 ditolak); kwargs stab_frac bypass memo; subtitle+legend radar menyatakan guard. Tests §112 (4 cek).
# v3.16.0 — DEEP AUDIT V3 (user: "Deep audit lagi dan fix push to stock monitoring repo ku"): 6 agen audit paralel menyisir seluruh modul (pivot/popup · selisih+engine VBA · export · pipeline · deviasi+nominal · sub-tab) → 35 perbaikan TERVERIFIKASI repro, ter-tag U/M/P/X/E: U-1/2/3 filter ⧩ anak tab Saldo Minus & Analisa Kronis MATI SENYAP (TypeError arity on_apply + clear() vs clear_all()); U-12/13 CEK "Potensi PO"/"RI Balancing" kunci kanonik; U-14 popup Deviasi bulan-lalu tak lagi MENGARANG Deviasi=SO penuh (presence baris 2.SALDO AKHIR); M-1/2/3 tab 📤 lookup kanonik menyeluruh (popup Rincian IN · catatan B1/B2 · KATEGORI/Satuan); M-4 review baseline tgl-1 engine tak BOCOR ke non-kandidat (PERLU REVIEW palsu + KPI bengkak); M-5..8 sort analisa kronologis + chip mask + swap _refresh + pesan file-terkunci; P-1 pd.NA "<NA>" popup; P-2 ⧩ pivot label-vs-mentah 4 titik; P-3 penawaran SALDO-AWAL-only dihapus; P-4 catatan base COM finalisasi SETELAH filter resto; P-5 sentinel NaN-resto; P-6 parse tgl tervalidasi utk popup; P-7 KeyError guard; P-8 _busy pra-filter_state; P-9 sort campuran + id kolom int; P-10 COM NaN → sel export KOSONG; P-11 cache po_nomor_map/3243; X-1/2 writer NaN/inf-safe (OOXML invalid → Excel repair); X-3 None→""; X-4 judul sheet sanitize; E-1 KUNCI-HIGH string "100383.0" ≡ float 100383.0 ≡ "100383" (pasangan numerik tak lagi TERBELAH 2 grup pivot — saldo/SO salah di KEDUA pecahan); E-2/3 header rekap per-resto TOLERAN ("JENIS " dulu KeyError PEMBUNUH pipeline; " 5"/"1.0" lenyap senyap; duplikat KATEGORI); E-4 satuan keep=last (bulan berjalan otoritatif — mirror 5c); E-5 fn_9901 .xlsb MULTI-SHEET via _list_sheet_names (sheet 2..N dulu tak pernah terbaca); E-6/7 log peek-gagal + fallback engine; E-8 konversi factorize (parity identik); E-9 PO tanpa nama tak terfabrikasi kategori; E-10 dead code dihapus; U-4/5/6/7/8/9/15 (export atomik kronis · near-zero display · tie-break minggu · no-op line · sort nilai ⧩ · pesan terkunci · "(0,0)"). Struktur kolom output TIDAK berubah. Verifikasi: suite UI 1676 PASS 0 FAIL + mock ALL PASS + ruff 0.17.1 = 199 ≤ 201 + probe E2E per-fix. Rincian: CHANGELOG.md v3.16.0.
# v3.15.0 — CI HIJAU + OBSERVABILITAS PERSISTEN + PACKAGING PRO (batch 3 permintaan user: "Perbaiki 6 isu ruff (±15 menit) → CI hijau lagi"; "Penulisan versi ke EXE (version stamping) + ikon + pembersihan README (5 titik basi)"; "Berkas log + excepthook global (RotatingFileHandler + crash.log dengan cap waktu/timestamp)"): (1) RUFF 6 isu baru era v3.14.x di-fix (I001 pivot_view ×2 + details_popup, UP037 fn_audit, RUF012 in_selisih ClassVar, FURB192 nominal_common max()) → 201 tepat = baseline gerbang CI (2 run GHA terakhir GAGAL 207>201 — rilis EXE terblokir); (2) src/ui/diagnostics.py BARU — logs/app.log RotatingFileHandler 2MB×3 UTF-8 di app_base_dir() (handler di ROOT logger + logging.captureWarnings → record _LOG modul mana pun + warning Python ikut tercatat; dulu 4 modul pakai logging TANPA satu pun handler — record lenyap total), MIRROR StreamToQueue (konsol UI tab 🚀 → file bersamaan — jejak run pipeline utuh di disk, konsol terpangkas 3000→2000 tak lagi membuang bukti; baris-utuh via buffer newline; anti-rekursi guard thread-local), excepthook global sys+threading (jejak file DITAMBAHKAN sebelum perilaku default dirantai), report_callback_exception di-override di instance root (tkinter merutekan callback SEMUA widget ke root — exception handler tombol dulu hanya print ke konsol; SystemExit tak pernah sampai/KeyboardInterrupt diteruskan default TANPA crash.log), crash.log kini APPEND per-kejadian dgn header timestamp+versi+pid (dulu ditimpa — crash beruntun saling menimpa jejak; launcher run_app.py/src.ui.__main__ TETAP stdlib-murni dgn writer append sendiri — jalur itu hidup justru saat modul proyek gagal import); (3) stock-monitoring.spec — version= resource dibaca OTOMATIS dari APP_VERSION src/ui/app.py (regex → build/version_info.txt VSVersionInfo; properti file .exe dulu 0.0.0.0 — user tak bisa cek versi build, akar kasus "tetap sama aja" v3.11.45) + icon= assets/icon.ico multi-resolusi 16..256 (dulu ikon generic PyInstaller — memperparah false-positive antivirus) — keduanya Windows-only gating (jalur dev Linux smoke tetap polos); (4) README root + python 5 titik basi dibersihkan (versi terkini, "10 tab analisa"→9, bullet fitur ⚖ Laporan Versus yang dihapus v3.12.1, klaim ruff baseline ≤18→≤201, 2 file terhapus dari tabel Isi Repository root + stat jumlah baris kode) + .gitignore: logs/ diabaikan, assets/*.png di-whitelist (root *.png); (5) CI py_compile: referensi bench_views.py (file dihapus v3.11.54) dibersihkan dari compileall. Verifikasi: ruff 0.17.1 = 201 EXACT + py_compile semua + suite UI penuh + mock PASS. Rincian: CHANGELOG.md v3.15.0.
# v3.14.1 — PERBAIKAN BUG MENYELURUH (AUDIT EKSTERNAL 45 FILE): K-1 jangkar so_lalu_map hari TERAKHIR (baseline tgl-1 — dulu TERAWAL → deviasi phantom); K-2/T-4 kunci Bulan Lalu BER-SATUAN + fallback drift satuan (TOTAL nominal lalu 2× utk barang GR+PCS; kolom Dev. Bulan Lalu salah satuan); T-1 kunci merge audit dinormalisasi (drift ejaan antar file); T-2 popup satuan kosong; T-3 fallback saldo akhir pasca t-1; T-5 override 42.17 tanpa kolom H; T-6 jendela verifikasi PO hari TERAKHIR; T-7 rentang tanggal pivot/popup KRONOLOGIS (26•..31• tak lagi terbuang; default -25); S-1 fn_4205 NA-resto; S-2 konversi prioritas #Sat. Terkecil; S-3 mangling '5_1'; S-4 dedup 9901 lintas sumber; S-6/S-11 harga 4109 per periode + exact "Total"; S-7 label minggu deterministik; S-8 minus per-satuan; S-9 Eksklusif pra-filter; S-13 basis COM NaN parity engine; S-15 guard audit_kpi; S-17 PO tanpa nomor per-grup; S-18 flag refresh waktu MULAI; S-19 export atomik; S-20 remark B4 tanpa BM; L-3/L-4/L-5/L-6/L-7 + display -0,00%; test diselaraskan ke semantik engine V2 (9 asersi by-design v3.14.0) + kunci 3-tuple + T9b NA-resto; 4 temuan false positive DITOLAK (S-5, S-14, S-16, L-2). Rincian: CHANGELOG.md v3.14.1.
# v3.13.2 — KOLOM BARANG MASUK DI POPUP TAB PIVOT (user: "cek bagian tab pivot waktu pop up bisa gak tampilan juga kolom barang masuk?"): show_details_popup param baru with_barang_masuk (default False — pemanggil lama followup_view/analisa_kronis_view/saldo_minus_view & test tak berubah) + DetailsPopup param columns (definisi kolom popup OVERRIDABLE — default COLUMNS modul); jalur pivot (pivot_view._on_double_click) mengaktifkan kolom "BARANG MASUK" disisip TEPAT DI KANAN NILAI (lebar 85, anchor e): qty rekap resto (JENIS '5.BARANG MASUK') per pasangan × Tanggal tiap baris popup — nilai baris (mis. 4.IN double-click) langsung terbanding dgn BM rekap resto di tanggal yang sama. Peta _barang_masuk_map(data) dibangun dari FRAME PENUH append1 (df popup ter-filter jenis/tanggal umumnya justru MEMBUANG baris BM — pola peta KETERANGAN PO), kunci KANONIK norm_nama_barang_key × norm_nama_resto_key × int(Tanggal) (konvensi v3.11.59 — drift ejaan pasangan tetap cocok; norm idempoten), agregasi Σ NILAI per (pasangan, tgl) + cache per identitas frame (double-click berulang tak menghitung ulang groupby 200k baris); lookup miss → None → tampil KOSONG (dibedakan dari BM terekam 0 → '-' via _fmt_nilai — format identik NILAI: ribuan Indonesia, minus kurung, TANPA ikut total NILAI footer / tag minus per-cell — BM nilai REFERENSI pasangan×tanggal, bukan nilai baris). _prepare_rows param columns (posisi nilai mengikuti kolom popup aktual); FIX menyertai: zip(COL_IDS, values) di menu konteks & Ctrl+C diganti zip(tree["columns"], values) — pemetaan posisi tetap benar walau tree punya kolom ekstra (clone ⛶ ikut aman: kolom disalin dari tree sumber). Data tanpa baris BM sama sekali → kolom tetap tampil (kosong) supaya layout stabil. v3.13.1 — DEEP AUDIT SEMUA PERHITUNGAN & LOGIKA (user: "Deep audit dan fix ya ... cek semua perhitungan dan logika barang kali ada yang salah"): audit menyeluruh 26 modul perhitungan (pipeline fn_* + append1 + helpers + konversi_satuan + running stock + engine audit fn_audit + COM kanonik 4-implementasi + nominal/week bucketing/po_keterangan/followup auto-resolve/sort engine/app wiring) → 2 BUG terbukti via repro eksekusi & di-fix: (1) _so_h_rec BER-SATUAN (deviasi_view._compute_pivot) — kunci lama (barang, resto) tanpa satuan padahal pivot rows per (barang, resto, SATUAN): pasangan dua-satuan yang SO-nya hanya diinput di GR membuat baris PCS dianggap "SO terekam di H" via sibling → SALAH LABEL "Hilang dari Pencatatan" (so_h==0 & tanpa mutasi = tuduhan stok lenyap) padahal SO satuan itu sekadar belum diinput — harusnya "Turun Drastis (SO Tidak Diinput)" (fitur v3.13.0 jebol utk pasangan dua-satuan; repro: KOPI GR SO t10 ada · PCS t10 tidak → dulu PCS "Hilang dari Pencatatan", kini varian norec); kunci kini 3-tuple + SATUAN apa adanya (fillna "" — mirror nilai index pivot); guard: label Hilang/Turun-Drastis-nyata pasangan satu-satuan TAK berubah (§105-A/B). (2) KOLOM Nomor PO / Status PO TAB SALDO SISTEM MINUS (saldo_minus_view._compute) — lookup lama pasangan RAW minus_df (rep ejaan append1: resto ber-titik "1041.MLGPAR", barang mixed-case) vs peta po_nomor_map_3243/po_status_map_3243 ber-kunci KANONIK norm_nama_barang_key × norm_nama_resto_key ("MLGPAR") → SELALU MISS utk pasangan drifted → kolom PO kosong senyap sejak v3.11.42 (kelas bug v3.11.59 yang tersisa di jalur ini — sisi peta sudah kanonik, sisi konsumen belum); lookup kini menormalkan kedua sisi (norm idempoten — repro E2E: kolom terisi "PO.2026.10.001 / Menunggu diproses"). Test §105 (A label PCS norec · B guard 3 label lama · C kolom PO terisi + idempotensi norm) → 1678 PASS 0 FAIL @1920x1080 + test_mock ALL PASS. Diverifikasi BUKAN bug: 3 test zoom/geometry gagal di Xvfb lain-resolusi = artefak environment (ekspektasi hardcoded 1920x1080; bukti: 1675/1675 lulus di 1920x1080), kandidat SA=0 di _extract_append1_maps (fn_4217 sudah membuang SALDO AWAL=0 sejak awal — tak pernah ada divergence). v3.13.0 — REVISI DEVIASI: TURUN DRASTIS DIBEDAKAN + COM KUNCI SATUAN + POTENSI PO + 4 MERGE LABEL CEK (user: "aku mau turun drastis dibedakan, com kunci satuan, potensi PO. mau coba yang gabung"): (1) TURUN DRASTIS DIBEDAKAN — pivot fill-0 tak membedakan "SO tercatat 0" vs "baris 1.SO tak ada di H" → drop palsu 100% setiap SO tak diinput; kini _drastis_base × _so_h_rec: baris 1.SO TERCATAT & turun > ambang → "Turun Drastis" (penurunan NYATA, termasuk SO 0 persis DENGAN mutasi); baris 1.SO TAK ADA di H → "Turun Drastis (SO Tidak Diinput)" (data-quality — merah muda #ef4444, tag cek_drastis_norec, legend + _CEK_CHECK_LABELS); guard so_m1>0 tetap mencegah dominasi ala aturan SO-stale v3.9.22. (2) MERGE-1 — Beda Tanggal cabang-2 (SO naik >50% HARDCODE tanpa kiriman) DIHAPUS & digabung ke Naik Drastis SATU ambang configurable (dulu dobel label "Beda Tanggal · Naik Drastis" + ambang tak konsisten saat Drastis diubah); Beda Tanggal kini murni cabang-1 sheet (IN>0 & SO turun & BK=0 — pemakaian tak disyaratkan, port persis sheet). (3) MERGE-2 — Hilang dari Pencatatan MENGECUALIKAN Turun Drastis (nested; dulu dobel "Hilang dari Pencatatan · Turun Drastis" — informasi sama 2×; prioritas label utama tetap Hilang). (4) MERGE-3 — "Kosong/Non Aktif" DIPECAH: "Kosong (AKTIF)" (AKTIF & SO(H)<0 — stok fisik minus, amber #b45309) + "Non Aktif (Masih Stok)" (NON AKTIF & SO(H)>0 — kondisi master data KRONIS, amber muda #d97706, tag cek_nonaktif) → _CEK_CHECK_LABELS 12 label. (5) MERGE-4 — label analisa lalu-kini di-RENAME basis eksplisit "Peningkatan/Penurunan Qty ±p%" (dulu "…Tertinggi" — menyesatkan pasca hapus-Rank v3.11.30 & bisa BERTENTANGAN arah dgn % NOMINAL tab 💰); kolom tab 💰 di-rename "Persen Kenaikan/Penurunan (Nominal)" (12 referensi + lebar 150); tombol sort "▲ Kenaikan Qty"/"▼ Penurunan Qty"; followup._ANALISA_PREFIXES mengenali prefix LAMA+BARU (entri persisten lama tetap berprefiks "Analisa: " — roundtrip impor v3.12.2 tak patah). (6) MERGE-5 + COM KUNCI SATUAN — com_analisa._build_matrices: pivot index + SATUAN ternormalisasi (strip+upper, NaN→""; pasangan GR+PCS = DUA baris matriks TERPISAH — dulu nilai dua satuan DIJUMLAHKAN lintas satuan → angka pembentuk label CEK tak cocok dgn popup per-satuan); com_gap_map/com_tinggi_map/com_rendah_map ber-kunci 3-TUPLE (barang, resto, satuan); deviasi_view lookup pakai pivot["SATUAN"] ternormalisasi (mirror konvensi); popup Deviasi footer kini menampilkan "d(H) X vs median Y (selisih ±Z)" (_com_d_median — mirror com_analisa, ≥3 hari valid) → label CEK COM Tinggi/Rendah kini bisa DIBUKTIKAN langsung dari popup (dulu hanya Avg COM/Avg ACR = MEAN terpisah — statistik beda dari MEDIAN selisih yang dipakai label). (7) POTENSI PO — (a) details_popup: label potensi tanggal-spesifik TAK lagi ditenggelamkan oleh 3243 (asumsi "3243 ada ⇒ PO sudah dibuat" terlalu kuat — PO bisa bulan lain/sudah selesai; dulu mematikan label utk SEMUA tanggal pasangan; kini tampil BERDAMPING dgn nomor PO: "ada PO tercatat, tapi penerimaan tanggal ini belum") + kunci lookup KANONIK norm_nama_* (sisi pemanggil dulu RAW astype(str) — kelas bug v3.11.59 yang tersisa di jalur ini); (b) potensi_po_verifiable(in_detail) fungsi baru + status footer tab 📦/🧩 "Potensi PO: detail IN kosong — tak bisa diverifikasi" (pembeda "bukan potensi" vs "fitur mati krn data" — dulu lenyap senyap). Tests: asersi label lama di-update (§32/§33/§38/§61/§65/§68/§92/§93/§94/§96 + filter legend §4) — TAK-DIREKAM kini "Turun Drastis (SO Tidak Diinput)", HILANG-MURNI kini "Hilang dari Pencatatan" tunggal, BEDA4/BEDA-TGL-BK kini tanpa segmen Beda Tanggal, kunci peta COM 3-tuple +"GR", label analisa "Qty". v3.12.4 — FIX CUT-OFF 1 HARI + KOLOM KODE IT/RI TAB 📤 REKAP SELISIH IN (user: "coba cek perhitungan dan logika nya, hasil dari input barang masuk tgl 5 tapi IN di tanggal 6 malah menghasilkan Deviasi murni yang harusnya cut off resolved. Tambah 1 kolom di sebelah kanan PO menungu yaitu kolom KODE IT/RI nah itu dari 42.05 dengan nomor misal IT.2026.10.24306 atau dari 3224 misal RI.2026.11.16044 atau kode PI.... dari 9901. Itu cuman tiap ada data IN>0 ya"): (1) FIX ENGINE build_audit_rekap — aturan VALID (Sistem Masuk) "SO naik + BM=0 + IN>0 → omit selisih" kini hanya aktif bila TIDAK ADA rentang gantung terbuka (start_idx < 0). AKAR BUG: barang tiba fisik t5 (BM diinput t5) + penerimaan sistem HO t6 + barang baru terhitung SO BESOKNYA (SO t6 naik +217) → omit terpicu di t6 → selisih −IN TAK masuk saldo kumulatif → +BM t5 gantung sampai akhir grup → DEVIASI MURNI "Sisa Gantung +217 (Sejak Tgl 5)" padahal pola 1-hari cut-off klasik (persis warning session sebelumnya "kalau SO tanggal 6 naik +217,080 → jadi DEVIASI MURNI + VALID"). Kini baris IN diakumulasi NORMAL saat rentang terbuka → saldo kembali 0 → KEDUA baris CUT-OFF RESOLVED "Beda 1 Hari (Periode Tgl 5 - 6)". Kasus VALID murni (resto lupa input BM — saldo bersih saat IN datang) TAK berubah (start_idx=-1 → omit tetap jalan); kasus IN cuma menutup SEBAGIAN BM → sisa yang genuine tetap DEVIASI MURNI (lebih informatif dari orphan penuh). (2) KOLOM 'Kode IT/RI' — engine _kode_it_ri_map/_apply_kode_it_ri (fn_audit, dipanggil build_audit_from_app kedua varian + jalur kosong): {(resto, barang, tgl) → 'IT.2026.10.24306, RI.2026.11.16044'} dari detail IN (42.05/42.05 Lalu → IT/SJ, 32.24/32.24 Lalu → RI, 99.01 → PI), HANYA baris ber-Value ≠ 0 ("cuman tiap ada data IN>0"); nomor ganda (multi line-item satu dokumen) DEDUP; >1 dokumen/tanggal digabung ', ' TERURUT; kunci DINORMALISASI kanonik (norm_nama_resto_key/barang_key — paritas _apply_po_menunggu v3.11.34, ejaan drift rekap↔IN tetap cocok); baris bulan-lalu (42.05/32.24 Lalu ber-Tanggal negatif) ikut terkode. View: COLUMNS + ('Kode IT/RI', 150, 'w') TEPAT KANAN 'PO Menunggu' + _compute_base bawa kolom (frame lama → '' → '-') + _format_col_values cabang teks ('' → '-' konsisten KATEGORI/Satuan) → filter ⧩/sort/ColumnManager otomatis. Export: AUDIT_EXPORT_COLUMNS + 'Kode IT/RI' (checkbox dialog opsi export, default aktif) + build_selisih_export_df branch teks (baris tanpa IN → sel kosong) + lebar kolom 26; sheet app-level "Laporan Deviasi (Audit)" ikut otomatis (kolom di frame audit). Test §104: A repro engine BM t5 + IN t6 + SO naik t6 → CUT-OFF RESOLVED ×2 "Beda 1 Hari" (dulu DEVIASI MURNI + VALID); B VALID murni tanpa BM tetap terpicu (omit=1 tak berubah); C resolusi sebagian BM 100 vs IN 80 → sisa +20 DEVIASI MURNI genuine; D _kode_it_ri_map dedup/multi-dok/gabung urut/IN=0 kosong/ejaan drift cocok; E kolom engine hadir kedua varian + jalur kosong; F view kolom 15 (posisi kanan PO Menunggu) + render kode baris IN + '-' tanpa IN; G export AUDIT_EXPORT_COLUMNS + build_selisih_export_df bawa kolom. v3.12.3 — KETERANGAN ☑ FOLLOW-UP DI TAB DEVIASI GR/PCS + KONFIRMASI UNCEK (user: "ada keterangan di tab deviasi pcs dan deviasi gr kalau row ini sudah masuk follow up gak? buat aja kecentang ya di tab deviais pcs dan gr nya dan ada konfirmasi misal aku uncek jaga jaga misal gak sengaja pencet uncek"): (1) KETERANGAN ☑ kini LEVEL PASANGAN — kolom ✓ tab 📦/🧩 dulu hanya mencocokkan fp stabil (asal|resto|barang|satuan|h|so|sistem|deviasi) → entri hasil 📥 IMPOR v3.12.2 (asal 'IMPORT', satuan '' — format export tak membawa keduanya) TIDAK PERNAH menandai baris pasangan sama (impor selesai → tab deviasi tampak belum dipantau sama sekali — titik nyeri user); kini _pair_key_index/_pair_matched_keys (pola _legacy_fp_index — index dibangun sekali per render/click, normalisasi norm_nama_resto_key/barang_key mirror auto_resolve v3.11.59): ☑ bila entri fp-exact ATAU identitas-stabil lama ATAU pasangan-sama (entri satuan sama + entri satuan '' impor — entri GR vs PCS tetap terisolasi per tab, tak pernah saling cocok). Terpasang di 3 titik: render baris (checked), _refresh_check_cells (listener store — uncek dari tab mana pun ikut sinkron), _followup_keys_for(fp, snap) — uncek menyapu entri pasangan-sama penyebab ☑ (impor + era nilai-tergeser) sekalian. (2) KONFIRMASI UNCEK — _confirm_unfollow (ClassVar confirm_unfollow=True, opt-out programmatic): klik/double-click sel ✓ pada baris YANG SUDAH ☑ → messagebox.askyesno (pola _on_clear followup_view — judul 'Keluarkan dari daftar Follow Up?', isi Resto/Barang + petunjuk pulihan 📥 Impor Excel; parent winfo_toplevel; >1 entri → info 'entri lama pasangan ikut terhapus') → Tidak = BATAL (sel tetap ☑, status 'Batal — baris tetap di daftar', store tak tersentuh); centang ☐→☑ TIDAK dikonfirmasi (tambah bukan operasi destruktif). TclError saat dialog → lanjut hapus (view mati). Sel pasca-uncek di-recompute dari state store sebenarnya (bukan kebalikan toggle — entri pasangan lain bisa masih menandai). (3) Legenda ✓ di-update ('☑ = baris/pasangan sudah masuk daftar — uncek ada konfirmasi'). Test §103: A normalisasi kunci pasangan; B index pasangan + isolasi satuan GR↔PCS; C render ☑ dari entri IMPORT saja (fp beda total); D uncek + dialog 'Tidak' → batal (store utuh, sel ☑, status Batal); E dialog 'Ya' → entri terhapus, sel ☐, status Keluar; F centang TIDAK memanggil dialog; G listener notify_changed → _refresh_check_cells menandai ☑ tanpa render penuh; H opt-out confirm_unfollow=False; I dialog args (judul/parent/isi resto-barang); J legacy fp-sweep tanpa snap tak berubah. v3.12.2 — IMPOR FOLLOW UP (pemulihan daftar terhapus dari file EXPORT Excel — user: "ada opsi import Follow up misal follow up kemarin terhapus, format nya sama kaya waktu export excel follow up"): (1) FollowUpStore.import_xlsx(path) — baca file OUTPUT export_xlsx persis (sheet 'FOLLOW UP': Resto · Nama Barang · [5 kolom SO tgl — heading tanggal dinamis] · Sistem · Deviasi · Loss Surplus to BOM · Keterangan) → snapshot dibangun ulang (cek via _cek_from_export inverse _cek_display_text: '-'→'' + buang prefiks 'Analisa: '; h dari heading kolom T; asal 'IMPORT' → aman dari auto_resolve) & MERGE — dedup SOFT-KEY data-penuh minus asal/satuan/h (impor atas daftar yg masih ada / impor ulang file sama = TIDAK menduplikasi; _norm_num menyetarakan int/float openpyxl) + persist followup.json; idempoten; error jujur 'format tidak dikenali' utk file asing; tanpa _notify dari thread worker → notify_changed() dipanggil view di main thread (pola konvensi auto_resolve). (2) View tab ☑: tombol 📥 Impor Excel SELALU aktif (skenario utama daftar KOSONG) + EmptyState CTA sekunder baru (cta2_text/on_cta2 — kartu aksi tersembunyi saat kosong, pintu pemulihan WAJIB di empty state) + _on_import run_async (thread worker baca file, done main-thread ringkasan n_added/n_dup/n_blank). (3) Pendahulu v3.2 'Impor Hasil TL' beda fungsi (menandai SELESAI; dihapus user v3.8) — method import_workbook lama tetap tidak ada. Test §102: roundtrip export→clear→import (3 snapshot: lengkap/legacy-tanpa-tanggal/cek-Analisa-prefiks) + persist restart + idempoten + dedup soft-key vs baris asli + format-error + heading literal T-2..T+2 (h '') + wiring view (btn_import aktif + CTA empty state + notify_changed → render). v3.12.1 — HAPUS TAB ⚖ LAPORAN VERSUS + FIX "filter tidak berfungsi" tab 🧮 Nominal Deviasi (user: "hapus tab laporan versus. cek penyebab filter tidak berfungsi di tab nominal deviasi"). (1) Tab ⚖ Laporan Versus + view/export/parser 11 kolom ekstra (AREA/PENJUALAN/Akun + 8 QTY/NOMINAL WASTE/SUSUT/TRIAL/LOSS) dibongkar total bersama dead code-nya (pola v3.11.30 — file laporan resmi tetap dimuat app-level, kolom 'Nominal Deviasi Bulan Lalu' tab 🧮 + analisa lalu-kini tetap hidup). (2) FIX AKAR filter ⧩ tab 🧮 + anak tab (Tanpa Harga/Saldo Minus/Kronis) + 3 view lain (Deviasi GR/PCS, Rekap Selisih IN, Rincian PO): popup HeaderFilter meng-emit seleksi ber-LABEL TAMPILAN (_filter_disp_value — ''/'nan' → '(Kosong)', spasi tepi 'GR ' → 'GR␣'), view filter dgn fmt.isin(sel) atas nilai MENTAH → baris DICENTANG justru terbuang (centang semua = hilang; search 'MLG' = 0 baris; kolom ber-sel kosong tak pernah cocok). Fix: helper filter_disp_mask(fmt, sel) cocokkan mentah ATAU label (pola clone ⛶ v3.11.10) + peta NOHARGA_COL_TO_DF resolve 3 kolom TAMPILAN → df ('Kategori'→'KATEGORI', 'Kuantiti Deviasi'→'Qty Deviasi', 'Keterangan'→'Harga Tampil') yang dulu skip senyap. Test §101 (4 skenario: centang semua = semua lolos; satu nilai = hanya itu; search+Enter; '(Kosong)' match sel kosong). v3.11.59 — AUDIT FORMULA SEMUA TAB: 13 fix terbukti (rumus COM kanonik 3-implementasi, popup & tab Nominal hormati mode saldo sistem 42.17, swap tanggal kronologis, kunci kanonik sa/bk + po_keterangan + followup, resto kosong 2205, PO tanpa nomor, saldo minus tanpa fabrikasi 0, fmt harga negatif, label harga 41.09)  # v3.11.59 — AUDIT FORMULA SEMUA TAB (user: "cek formula atau rumus di semua tab sesuai gak?") → 13 fix terbukti: (1) rumus COM kini KANONIK 3-implementasi (fn_audit + pivot_view _compute_com diselaraskan dgn deviasi_popup/com_analisa — pivot: fallback series SEMUA-NOL membuat pasangan tanpa SALDO AWAL dianggap SA=0 → base-0 palsu di t=1 & fallback SO penutupan dead-code; fn_audit: basis baris aktivitas pasangan sendiri yang lebih lama alih-alih kolom global sebelumnya → 3 nilai beda utk input sama; kini: SA(1) → SO penutupan → 0 utk t=1, SO wajib terekam di kolom global sebelumnya utk t>1, miss → NaN); (2) popup Deviasi (double-click) kini menghormati mode saldo sistem 42.17 (baris H identik kolom Deviasi tabel — dulu bertentangan: tabel −909 vs popup 30); (3) segmen "Beda dari Resto Lain" tidak lagi terkontaminasi lintas-satuan GR↔PCS + resto dihitung UNIK; (4) tab Nominal Deviasi menghormati mode saldo sistem (subscribe SharedSaldoSistemMode — dulu mode Pivot diabaikan → deviasi tab 🧮 ≠ tab 📦/🧩 utk pasangan sama); (5) Rekap Selisih IN: swap rentang tanggal dua-negatif kini kronologis (tgl_chrono_key — dulu swap numerik → tabel KOSONG utk "25• s/d 31•"); (6) peta sa/bk main.py kunci ternormalisasi (dulu RAW → Qty SO Kemarin/BK salah senyap utk nama mixed-case/spasi-ganda); (7) po_keterangan 4 peta ber-kunci kanonik dua sisi (dulu label "Potensi PO belum dibuat" PALSU + Nomor/Status PO 3243 kosong utk pasangan drifted); (8) followup auto-resolve: syarat basis konsisten (snapshot.sistem == saldo revisi — dulu auto-DONE palsu jalur dev==0 saat snapshot berbasis 42.17) + kunci kanonik (dulu "pasangan hilang" palsu) + export ber-prefiks "Analisa: " + heading tanggal bulan-lalu "31•" (dulu "−1"/"0" menyesatkan di H≤2); (9) fn_2205 resto string-kosong dibuang (dulu pasangan hantu (barang, '')); (10) Rincian PO tanpa Nomor # tetap tampil "(Tanpa Nomor)" (dulu hilang senyap + grand total salah); (11) Saldo Minus/Kronis tanpa fill_value=0 fabrikasi (Min/Max/Tipe hanya atas tanggal TEREKAM — dulu Max Qty 0.0 palsu & Tipe Fluktuatif palsu utk pasangan sparse); (12) fmt_harga_id mempertahankan tanda negatif; (13) label "harga 41.09 kosong" dibedakan dari "barang tak ada di 41.09" (janji fn_4109.build_harga_map terpenuhi). Test: test_ui_redesign 1630 PASS/3 FAIL zoom pre-existing (identik baseline git stash) + 5 asersi COM di-update ke basis kanonik; test_mock ALL PASS. v3.11.58 — DEEP AUDIT "mapping manual di config" (KategoriManual) → 5 fix: (1) key app_map daftar 42.17 kini kanonik rapat-spasi (norm_nama_barang_key_series — dulu strip+upper → nama ber-spasi ganda miss senyap → "Kategori (app)" kosong palsu → barang salah ditandai perlu identifikasi); (2) tab Rekap Selisih IN ikut di-refresh instant-apply (on_kategori_manual_changed baru — dulu TERLEWAT v3.11.44: kolom KATEGORI + filter ⧩ default 'Deviasi' basi sampai re-run); (3) HAPUS mapping kini instant-revert via snapshot pra-manual per sesi (_kat_pra_manual — dulu kolom "Kategori (app)" menampilkan nilai manual yang sudah dihapus); (4) penanda BARU tidak lagi terserap setiap refresh card (guard identitas frame — seen hanya diperluas saat data 42.17 baru per-run); (5) teks status card jujur soal instant-apply (dulu menyuruh tunggu re-run padahal sudah langsung). v3.11.57 — FIX pra-pipeline (user: "kolom H sebelum proses pipeline aku isi 5 ... di tab deviasi gr dan pcs tetap 25 mendeteksi tanggal terdekat"): nilai yang DIKETIK di spin kartu Pra-Pipeline kini di-commit saat <FocusOut> + di-flush tepat sebelum pipeline berjalan (_start_pipeline) — sebelumnya hanya panah spin/Enter yang meng-commit, alur 'ketik 5 → klik 🚀 MULAI PROSES' membuang nilai secara senyap.
# (pin versi 3.11.30 + §13b/§94-H masih kunci analisa 6-seksi lama yang
# dihapus user di v3.11.31 → crash _btn94.invoke() mematikan ±1100 baris
# test akhir) di-rewrite jujur mengunci kontrak analisa selisih baru
# (Resto·Tgl·Barang·Selisih IN) + README root disinkronkan. Riwayat:
# v3.11.35 — DEEP AUDIT FIX (5 agents): 2 P0 crash
# (bench/screenshot), 1 P1 dead feature (Button-1> bind), 5 P0/P1
# normalization consistency (saldo_awal_map, bk_map, konversi_satuan,
# 4 kategori merges, _kat_norm, _rekap_barangs), 1 P3 v3.11.33 regression
# (fn_4217 prefix-match shortest-first), unused imports + README cleanup.
# Barang — kunci pasangan dinormalisasi kanonik (UPPER+rapat-spasi) di
# kedua sisi (fn_audit _po_menunggu_pairs + _apply_po_menunggu); (2) popup
# Rekap Selisih IN — chip ringkasan per-SOURCE IN (42.05/3224/99.01 +
# Bulan Lalu) dihapus; (3) zebra Deviasi GR/PCS diperkuat (#f8fafc →
# #f1f5f9).
# reconciliation (umur/leaderboard/sistemik/resolve/anomali/COM-minus) DIHAPUS
# → tabel SELISIH (Resto · Tanggal · Nama Barang) urut |selisih|↓ + sort kolom;
# dead code dibersihkan (_compute_analisa/_render_analisa 6-seksi/_as_*/_tgl_short
# /_analisa_helpers/_analisa_sec/_open_analisa_section/_A_TREND_FG/_ANALISA_SEC_META).
# User: "di tab rekap selisih IN bagian analisa, aku pengen ditampilkan selisih
# resto dan nama barang dan tanggal. hapus aja analisa analisa sebelum nya
# ganti dengan yang baru. Hapus juga dead code nya."
# (riwayat v3.11.15 — MERGE-VERTIKAL KOLOM CEK + RANK + NAMA BARANG: head-run per kolom + sticky stateless + _cek_map; SUPERSEDE v3.11.16: run CEK/Rank diganti span kelompok sejajar — data produksi label/rank unik membuat run nyaris tak pernah menempel.)
# (riwayat v3.11.14 — POLISH TABEL ALA EXCEL: HEADING IKUT ANCHOR KOLOM — audit visual 3×VLM vs referensi GitHub Forest-ttk-theme/tksheet/ttkbootstrap; SEMUA tree memasang anchor heading = anchor kolomnya (angka rata kanan, teks rata kiri, ✓ center) — 15 file/20+ tree + clone menyalin anchor sumber + heading dinamis preserve; KPI cards dievaluasi & tidak ditambahkan (arah user "biar clean"); TES §97.)
# (riwayat v3.11.12 — TIGA permintaan user: AMBANG COM ±% dr median (spinbox GR/PCS sinkron, persist com_ambang_pct default 50) + transparansi periode→file target auto bulan lalu (bulan_mundur_list) + scroll vertikal tab Config (canvas + router roda).)
# (riwayat v3.11.10 — AUDIT 5-AGEN: 23 BUG TERVERIFIKASI DIPERBAIKI + FIX CRASH LIVE TypeError 'suppress' object is not callable; fondasi presence append1 _SO_REKAM/_SA_REKAM, fn_9901 dedup lintas-sheet, kunci ternormalisasi __k_barang/__k_resto, GR/PCS strip+upper, widgets clone/sort/auto-fit, ⧉ filter (Kosong)/kronologis/GR␣/TSV/pd.NA, app lifecycle x/y+generation-token+export-guard+F5-silent; 1802/1802 PASS.)
# (riwayat v3.11.8 — EMPAT permintaan user: (1) IDENTIFIKASI KATEGORI MANUAL BERSUMBER 42.17 — daftar kiri tab ⚙️ Config dari SALDO SISTEM 42.17 folder '6. 42.17' (SEMUA barang bersaldo + Kategori 42.17 + Kategori app efektif + pencarian + penanda BARU via kategori_seen.json) + tombol 🎯 mengisi/menimpa (prioritas 5d). (2) COM RENDAH — com_analisa dua arah strict ("COM Rendah (−x)" d(H) < median). (3) STRIP "🎯 SELISIH TERBANYAK — BARANG × RESTO" tab 📤 Rekap Selisih IN (klik chip = toggle ⧩). (4) FIX KUANTITI NOMINAL = SO_H − saldo sistem 42.17 (konsisten tab Deviasi GR/PCS).)
# FIX 6a-07: header docstring (judul + sketsa ASCII toolbar di atas)
# memakai placeholder "vX.Y.Z" yang disubstitusi ke versi AKTUAL saat
# import — dulu literal "v3.9.22" basi 35 rilis (titlebar/statusbar
# badge sudah benar; APP_VERSION tetap satu-sumber kebenaran versi —
# TIDAK ada bump versi di fix ini).
if __doc__:
    __doc__ = __doc__.replace("vX.Y.Z", f"v{APP_VERSION}")
# v3.9.59 — REVIEW UI/UX SEBAR-AGENT (user: "Review ui UX full sebar
# agent dan fix"): 6 agent audit UI/UX PARALEL read-only (2-a shell/
# theme · 2-b widgets · 2-c pivot/komparasi/laporan · 2-d deviasi+popup
# · 2-e selisih/nominal/PO/followup · 2-f support+cross-cutting) → 67
# temuan TERVERIFIKASI (1 HIGH / 25 MED / 41 LOW) + 60+ hipotesis
# ditolak dgn bukti → 6 agent fix PARALEL kepemilikan-file terpisah +
# verifikasi utama. SEMUA fix: (2a) STATUSBAR pesan panjang kini
# dipotong '…' (badge versi/zoom tak tertimpa; teks penuh tersimpan;
# recompute saat resize) · TINGGI bar toolbar/statusbar IKUT ZOOM ×ui_scale
# (48→96 / 34→68 @200%; dulu judul & badge zoom terpotong) · rujukan
# tab hantu '⚙ Pengaturan' → '⚙️ Config' (15 situs) · baris tab
# notebook COMPACT-LABEL saat meluap di zoom tinggi/jendela sempit
# (tab kanan tetap terjangkau) · hint zoom CTRL+roda tampil sejak
# start (bukan hanya setelah zoom) · copy EN/ID disatukan ('💾 Export
# Excel' · '↻ Refresh Sumber' · 'baris Append1' · 'tampilan') · dialog
# simpan-config menyebut data lama tampil sampai pipeline ulang ·
# focus_set notebook pasca pipeline-done (12 jalur) · export: nama file
# ber-timestamp semua jalur + error file-terkunci ramah ID + tawaran
# 'Buka folder' · waktu proses terakhir 'Data: dd-mm HH:MM' di status.
# (2b) HeaderFilter: nilai panjang lebar popup DINAMIS (cap 460px,
# truncation '…') · PREVIEW live-search mengikuti OPERATOR (dulu
# menampilkan nilai yang TIDAK dipilih Enter; kontrak §94 tetap) ·
# hint 'Enter = pilih nilai' · NAVIGASI KEYBOARD daftar nilai (Up/
# Down/Space + ring fokus; Down dari entry masuk daftar) · panel ◱
# tombol seragam Ghost · FLASH_MS tunggal 2500ms (dulu 3,0 vs 2,5s) ·
# clone ⛶ berjudul '(salinan)' · KpiRow kartu SERAGAM (uniform grid +
# tepi simetris) · GhostButton cursor hand2. (2c) pivot: rentang
# tanggal terbalik → swap + ENTRY DISINKRONKAN + warning (dulu senyap)
# · Top-N non-numerik → revert + ⚠ (paritas dgn negatif) · guidance
# 0-baris via SUBTITLE EmptyState (dulu tersembunyi di balik overlay)
# · 'Apply' → 'Terapkan' · baris MODE kembar di 📋 → 'TAMPILAN' (view-
# spesifik) · laporan 0-anomali → EmptyState jujur 'tidak ada anomali
# utk filter aktif' · footer hint 'Dobel-klik = detail · ✓ = pantau' ·
# export pivot fmt_int_id ('1.347'). (2d) STICKY MERGE: baris display
# nilai kini BBOX-TERVERIFIKASI (dulu bisa mendarat di baris terpotong
# tak terlihat pada offset fraksional — gejala 'nama barang tidak
# muncul' kambuh via drag scrollbar) · BAND grup #9aa7b9 (kontras
# 2,44:1 vs 1,096:1 — sekat kelompok benar-benar terlihat) ·
# DeviasiPopup DAPAT COPY (menu klik-kanan Nomor/PO + tombol 📋 +
# flash — paritas DetailsPopup) · Ctrl+C DetailsPopup: seleksi REGION
# sel prioritas (dulu menimpa binding region ala Excel) · flash label
# jujur (Nomor vs Nomor PO) · judul popup wraplength adaptif (bug HANG
# resize ronde-1 juga diperbaiki: filter event.widget child) · legenda
# swatch CEK #c2410c sinkron + entri '✓ = pantauan' · messagebox
# 'Invalid' → 'Input tidak valid' · footer deviasi wrap 2 baris (dulu
# klip dari kiri). (2e) nominal ⧉ nilai 'Rp …' IDENTIK sel (dulu
# '1.825' vs 'Rp 1.825' → filter clone 0 baris) · chips Rincian IN +
# KPI Rekap Selisih WRAP (dulu chip/kartu terakhir hilang @minsize) ·
# status jujur saat KATEGORI menghabiskan baris · FOLLOW UP angka
# format INDONESIA ('1.234,5' · '(1.234)' · '-' — dulu EN) · hint ✓
# destruktif di footer + cursor hand2 · leaderboard '+N resto
# lainnya' (dulu senyap terpotong 12) · Rincian PO BISA SORT (satu-
# satunya tabel tanpa sort) · EmptyState follow-up 'centang ✓ di tab
# Deviasi' (bukan 'jalankan pipeline') · popup nominal MODAL (grab) ·
# legenda marker nominal ('*'/'—') · export Rekap IN ATOMIK. (2f)
# config: pesan error rujuk '⚙️ Config' + JUJUR (hapus config.json
# TIDAK meregenerasi — dulu klaim palsu) · export pivot/selisih/
# follow-up ATOMIK (tmp+os.replace; dulu timpa parsial) · refresh:
# file berubah tampil MTIME + folder HILANG tampil baris 'Hilang' ·
# followup.json korup → PERINGATAN pengguna (dulu senyap: .bad +
# daftar lenyap) + API last_recovery/last_save_error utk view ·
# tanggal dialog refresh seragam. (P0) PANDAS 3 COMPAT: fresh install
# (requirements pandas>=2.0.0 resolve 3.x) CRASH pipeline
# 'assignment destination is read-only' (to_numpy CoW read-only) →
# copy=True (pandas 2 & 3) + PIN pandas<3 (semantik astype(str) NaN +
# parser tanggal berubah di pandas 3 — data diverifikasi di 2.x).
# VERIFIKASI: test_ui_redesign 1402/1402 PASS (1379 + §69 BARU 23
# check) + test_mock ALL PASS + ruff 195 < baseline 204 + py_compile
# + smoke 2 entry tanpa crash.log + probe ≈60 file (audit + fix +
# verifikasi per-agent). 20 file.
# v3.9.58 — DEEP AUDIT SEBAR-AGENT (user: "Deep audit dan fix sebar
# agent full"): 7 agent audit PARALEL read-only (6-a app/state/threading ·
# 6-b widgets ·  6-c pivot/laporan/komparasi · 6-d1 deviasi · 6-d2
# selisih/nominal ·  6-e popup/followup/export ·  6-f pipeline) → 38
# temuan (2 HIGH / 16 MED / 20 LOW) + puluhan probe verifikasi → 6 agent
# fix PARALEL kepemilikan-file terpisah + verifikasi utama. SEMUA fix:
# (6a) export: tombol Export macet-disabled pasca pipeline ERROR/STOP
# dgn data lama (sinkron semua jalur done) · Excel GAGAL menulis FILE
# PARSIAL/korup di tujuan (tmp + os.replace atomik; file lama utuh) ·
# dataset KOSONG "sukses" → IndexError openpyxl + file korup (guard
# df.empty dgn pesan ramah) · ZOOM CTRL+wheel 10× terlalu sensitif di
# roda resolusi tinggi (akumulator delta ala v3.9.57) · statusbar/KPI
# format Inggris "215,950"/"1 rows" → fmt_int_id "215.950"/"1 baris" ·
# worker pipeline hanya menangkap Exception → BaseException meninggalkan
# is_running + GC shield mati se-session (cleanup + re-raise) · header
# docstring basi v3.9.22 → placeholder dinamis.
# (6b) TableExpander.restore() MEMBALIK grup ber-anchor 'before' sama →
# layout tab Rekap Selisih IN ter-scramble pasca ⤢→⤡ (urutan asal
# direkam; restore urut) · Ctrl+C menyalin PANAH SORT ke header TSV +
# auto-fit mengukur panah · apply_cell_tag Tk9-native ADITIF & list
# kosong no-op vs dokumen 6 view "replace/clear" (kini semantic replace
# via tracking + tag cell remove — Tk9) · apply_tree_row_filters cache
# baris PARSIAL bila filter diklik saat copy clone ⛶ berjalan (cancel
# SEBELUM snapshot; sumber _full_items) · refresh saat ⤢ expanded →
# kartu tersembunyi muncul lagi (auto re-hide via <Map>) ·
# insert_tree_items 1 TclError mid-batch → baris dibuang + on_done tak
# pernah terpanggil (per-item try + on_done pasti) · enable_col_resize
# tanpa flag idempoten · Ctrl+C menyalin kolom TERSEMBUNYI.
# (6c/6d1) PIVOT COM rentang tanggal mulai >1: baris COM minus PALSU
# (base SO(t−1) dari matriks PENUH, bukan slice; probe '(5)' → '5') +
# ☑hide-empty bisa menghilangkan baris COM senyap · export 0-item
# karean FILTER kini pesan jujur (bukan "Jalankan pipeline dulu") ·
# deviasi fingerprint ✓ MEMUAT field cek VOLATIL → ambang ACR / file
# lalu ⚖ = centang hilang senyap + orphan (fp stabil cek-dinetralkan +
# legacy match + sweep) · load_data H-default berubah → render GANDA
# dgn filter kategori LAMA (transien tabel kosong; kini 1 render) ·
# H=1: SO_H-2 & SO_H-1 dobel baca kunci −1 + header "SO_0"/"SO_-1"
# fiktif (jujur '-' + label tanggal nyata) · listener FollowUpStore tak
# pernah di-unsubscribe (remove_listener dipasang; akar: binding Destroy
# kondisional) · _compute_pivot telan exception pivot_table senyap.
# (6d2) popup Rincian IN chips 'Barang Masuk'/'Selisih IN' SKALA 1000×
# salah (parse display "1.500" EN; kini RAW _keys) · leaderboard SKOR
# KOLAPSE jadi 1 resto saat baris diklik (skor dari frame pra-filter
# Resto; highlight is_active hidup lagi) · nominal_resto kolom dinamis
# reset displaycolumns TANPA colmgr.apply (hidden muncul lagi + panel
# desinkron) · double-click area kosong membuka popup resto SEBELUMNYA
# (identify_row) · PERF _lalu_map iterrows main-thread 103ms → vektor
# (identik nilai, ≥3×).
# (6e) CLONE ⛶ FOLLOW UP BASI: klik ✓ menghapus baris SALAH (persist
# followup.json!) — guard _view_gen + clone ditutup saat re-render
# (mirror 48-d); Laporan Deviasi kelas sama (_fp_map row_N posisional) ·
# POPUP MODAL kehilangan grab pasca funnel filter dibuka-tutup → main
# window interaktif di bawah popup "modal" (grab dipulihkan di SEMUA
# jalur tutup popup AutoFilter + Panel Kolom) · popup COM t>1 tanpa
# baris BASE SO(t−1) (formula tak bisa direkonstruksi; kini baris base
# + catatan jujur) · Tanggal mentah '-25' → konvensi '25•' + legenda ·
# kolom Cek Follow Up menampilkan segmen ANALISA seolah anomali CEK
# (prefiks 'Analisa: ') · PERF deviasi_popup 95-125ms sinkron main
# thread → mask factorize di-cache per df (A/B identik).
# (6f) fn_4217 melt: kolom ringkasan ber-kurung 'TOTAL (SEMUA GUDANG)'
# jadi resto PHANTOM → saldo 42.17 DOBEL (blacklist token ringkasan —
# gudang asli tetap lolos) · fn_audit kunci grup "Resto|Item" kolisi
# konkatenasi (tuple) · _combined_to_long kolom dobel-hari menimpa
# senyap (preferensi 'Sum of N' / SUM) · Config.folder()/sheet()
# KeyError mentah bila sub-key hilang (RuntimeError Indonesia ala
# v3.9.33). VERIFIKASI: test_ui_redesign 1379/1379 PASS (1308 + §68
# BARU 71 check — port probe terverifikasi: export/zoom/worker ·
# expander/copy/tag/insert · clone basi 6e-01/02 · grab 6e-03 · COM
# base 6c-02 · fingerprint stabil 6d1-01 · 1-render 6d1-02 · H=1 ·
# chips RAW · leaderboard · colmgr · identify_row · phantom-resto ·
# tuple-key · dobel-hari · config · PERF A/B) + test_mock ALL PASS +
# ruff 204 < baseline 205 (0 issue baru) + py_compile + smoke 2 entry.
# v3.9.57 — FIX AUDIT ("scroll daftar nilai filter belum menangani roda
# mouse beresolusi tinggi — cek ini"):
# (1) AKUMULATOR RODA HALUS untuk DAFTAR NILAI ber-canvas: fungsi BARU
#     enable_smooth_wheel_list (padanan enable_smooth_wheel utk Canvas)
#     dipasang di popup filter HeaderFilter (dulu cv.yview_scroll(
#     -1*(e.delta//120)) — roda/trackpad resolusi tinggi mengirim delta
#     < 120 per event → dibulatkan NOL SETIAP event = daftar TIDAK
#     PERNAH bergulir) & panel kolom ColumnManager (dulu trik
#     int(-e.delta/120) or -1 — justru memaksa 1 unit penuh per event
#     kecil = terlalu cepat): kontribusi -delta/120 diakumulasi,
#     int(acc) digulir, sisa dibawa; reset arah saat roda berbalik.
# (2) BINDING TINGKAT POPUP (Toplevel): Windows/Tk 8.6 mengirim wheel
#     ke widget FOKUS (popup memfokuskan ENTRY pencarian → binding
#     canvas lama tak pernah terpanggil dari entry!) — kini wheel di
#     anak APA PUN (entry/checkbox/scrollbar/label) menggulir daftar;
#     event yang jatuh ke canvas berhenti di 'break' (tanpa dobel).
# (3) X11 <Button-4/5> kini TER-BIND (dulu roda Linux hanya via drag
#     scrollbar); ARAH dibawa POLA BINDING (2 handler terpisah), bukan
#     event.num — event_generate sintetis tak bisa men-set %b/num
#     (Tk 9 memetakan <Button-4/5> → tombol fisik 8/9); refactor sama
#     diterapkan ke enable_smooth_wheel (tree — 2 closure terpisah).
# (4) CTRL+Scroll = ZOOM UI tetap murni: handler polos melewatkan
#     event bergaya Control (bit 0x4, tanpa 'break') ke bindtag 'all'
#     (bind_all fallback app); di canvas pola Control-* (bind_ctrl_zoom)
#     lebih spesifik & menang duluan.
# v3.9.56 — FIX BUG USER ("bug nama barang tidak muncul di tab deviasi
# gr dan pcs dan fix yang lain"):
# (1) STICKY MERGE-VERTIKAL: v3.9.55 merge native menulis nilai nama/rank
#     HANYA di baris head kelompok → saat scroll melewati head, viewport
#     penuh baris BLANK (kelompok bisa puluhan baris) = tampak "nama
#     barang tidak muncul". Kini baris DISPLAY per kelompok = head bila
#     terlihat, selain itu BARIS PERTAMA kelompok yang TERLIHAT (ala
#     merged-cell Excel — nilai selalu ada di area terlihat), dipindah
#     otomatis saat scroll (hook: wrap yscrollcommand + <Configure> +
#     _redraw_overlay_now; idempoten tulis-diff; pass murah 0,04 ms;
#     clone ⛶ punya state viewport sendiri; sort/render/filter =
#     normalisasi penuh kebal-state-awal).
# (2) FILTER CLONE ⛶ MERGE-AWARE (bug laten v3.9.51): apply_tree_row_
#     filters mencocokkan nilai DISPLAY tree → filter clone by Nama
#     Barang hanya meloloskan baris head/sticky (kelompok hilang
#     sebagian). Kini value_get(iid, kolom, cur) sumber RAW snapshot
#     (attach_clone_filters → _merge_value_get) → kelompok UTUH lolos.
# v3.9.55 — 8 PERMINTAAN USER ("kerjakan no bug no mistakes dan cek ulang
# jagan asumsi dan no lemet. Deep audit juga program kita biar cepat dan
# smooth"):
# (1) KATEGORI LABEL RINGKA: entry gabungan default kini "Deviasi (COM +
#     Packaging)" (dulu label virtual 49-char — dropdown kembali tampil
#     daftar kategori DBS; label lama tetap dikenali; semantik strict
#     v3.9.53 utuh); lebar combo 46 → 34 (deviasi/pivot/nominal).
# (2) NOMINAL KOSONG (user: "ada deviasi yang tidak ada nominal nya coba
#     cek"): (a) lookup harga 41.09 kini NORMALISASI kunci (strip + rapat
#     spasi + upper — kedua sisi build_harga_map/lookup_harga_pair):
#     selisih kapitalisasi/nama tak lagi membuat Nominal '-' senyap;
#     (b) DIAGNOSTIK transparan di status footer: n baris tanpa nominal
#     diklasifikasi (a tanpa harga 41.09 · b satuan tak terkonversi).
# (3) SKOR RESTO (Rekap Selisih IN; user: "Beri Skor per resto dengan
#     selisih terbanyak ... di tiap tanggal dan di keseluruhan tanggal"):
#     leaderboard kartu 🏆 — skor = item selisih + tanggal terdampak
#     (kronis > insidental, persis contoh user), top-3 medali + bar
#     proporsional; KLIK baris = filter tabel ke resto itu (toggle).
# (4) MERGE-VERTIKAL NATIVE Nama Barang + Rank (user: "Merger Vertical
#     Nama barang dan Rank ... sama kaya di tab rincian PO"): nilai sekali
#     di head run + band kelompok SERAGAM (grp_head & RankMergeOverlay
#     DIHAPUS — label overlay di atas tree = sumber glitch scroll);
#     adjacency dari _row_snaps; sort value_get (kelompok bergerak utuh);
#     double-click baca snapshot (baris lanjutan blank).
# (5) URUTAN KOLOM POPUP Deviasi GR/PCS: Tanggal, SO, Saldo Akhir,
#     Deviasi, COM, IN, Nomor, Nomor PO.
# (6) ANTI-GLITCH SCROLL (user: "Waktu scroll kok banyak glitch?"):
#     sync_tree_scroll_overlays — command scrollbar (vsb+hsb) DIWRAP
#     (drag thumb → redraw overlay sinkron — probe: yscrollcommand baru
#     jalan di IDLE) + bindtag OvScrollSync SETELAH kelas (keyboard) +
#     _redraw_overlay_now ikut refresh HeadingTint; dipasang otomatis di
#     SEMUA tree via enable_col_resize.
# (7) TOMBOL SORT ANALISA CEK (▲ Kenaikan / ▼ Penurunan Tertinggi):
#     sortir oleh segmen analisa lalu→kini di teks CEK (tuple tier+pct;
#     tanpa persen → ±∞; Berubah Arah tier tengah).
# (8) AUTO-FIT PERTAMA BUKA (user: "bisa gak sudah diset ke auto fit
#     biar gak adjust manual lagi?"): jendela MAXIMIZED saat pertama kali
#     + ukuran/maximize TERAKHIR diingat (settings.json, disimpan saat
#     ditutup); kolom auto-fit SEKALI per muat data di SEMUA view utama
#     (autofit_tree_once/reset — merge-aware via _autofit_value_get).
# v3.9.54 — FIX "ADA BUG di pop up pivot tabel yang kosong ketika aku double
# klik. Cari bug secara keseluruhan sebar agent dan fix" (user):
# (1) POPUP PIVOT KOSONG (P0, sejak v3.9.49): _on_double_click pivot
#     meneruskan seleksi KATEGORI combobox (default = entri GABUNGAN
#     VIRTUAL KATEGORI_DEFAULT_LABEL) ke show_details_popup yang memfilter
#     EXACT string — label virtual bukan nilai data → 0 baris → popup
#     KOSONG di setiap double-click dengan kategori default. FIX:
#     kategori_match_mask BARU (pipeline/helpers — mask kanonik 4 cabang
#     virtual: blank-label / gabungan / legacy 'Deviasi' passthrough /
#     exact; semantik PERSIS jalur tampilan view) dipakai kolom KATEGORI
#     popup (details_popup) — re-export widgets.
# (2) AUDIT SEBAR-AGENT (3 agent paralel: 8-a popup-consistency · 8-b
#     fitur v3.9.51-53 · 8-c baseline) → CONFIRMED & DIFIX:
#     - (8-a P0-1) popup baris 6.PEMAKAIAN (COM): JENIS COMPUTED (tak
#       pernah ada di data mentah — _compute_com) → popup kini menampilkan
#       baris PENYUSUN formula (SA/SO/IN/BK) + catatan 'formula COM'
#       (dulu exact-match = 0 baris → popup KOSONG di mode Tanggal);
#     - (8-a P1-2) popup pivot kini meneruskan RENTANG TANGGAL tampilan
#       (tgl_range — parity _compute_payload tnum.between; dulu baris di
#       luar rentang tetap muncul di popup);
#     - (8-a P1-3) popup Follow Up baris asal KOMPARASI: snap menyimpan
#       'resto' bentuk pendek + 'barang' nama FILE → exact-match data app
#       = 0 baris. FIX: field snapshot BARU barang_app/resto_app (diisi
#       komparasi via pair_index bila pair ada di data app; SNAPSHOT_
#       FIELDS +1 — fingerprint 9 field TAK berubah; snap lama → fallback
#       perilaku lama);
#     - (8-a P1-4) nominal_resto _event_col_name: posisi DISPLAY dipetakan
#       ke urutan LOGIS (kelas bug v3.6/v3.7 — sudah difix di semua view
#       lain) → setelah hide kolom, double-click sel 'Tanpa Harga' resolve
#       kolom SALAH. FIX: identify_to_column (displaycolumns-aware);
#     - (8-b P2) RankMergeOverlay.refresh: run LAMA menembus batas tree
#       re-render PARSIAL → IndexError di callback Tk. FIX: klip batas
#       atas children (cap 64 utk perf dipertahankan);
#     - (8-b P2) sort_tree_by_column default parser: 'Rp-aware'
#       SETENGAH (dulu buang ',' tapi TIDAK '.' ribuan → 'Rp 1.825' salah
#       skala 1000×, 'Rp 1.825.567' ValueError → kolom jatuh ke string).
#       FIX: mirror _parse_num_id ('.' ribuan dibuang, ',' desimal,
#       kurung negatif, '—'); non-numerik tetap raise → fallback string;
#     - (8-b doc) docstring rentang minggu komparasi disinkronkan kode
#       (H 15-31 → WEEK 3/4; file user hanya WEEK 1-4).
#     Test §64 BARU 31 check (mask kanonik · popup virtual 5 cabang · COM
#     formula · tgl_range · E2E handler pivot · Follow Up app-namespace +
#     fallback snap lama · guard overlay · parser Rp/ID · col-name
#     display-aware). Baseline 1238 → 1269 PASS.
# v3.9.53 — 3 PERMINTAAN USER (tab 📦 Deviasi GR / 🧩 PCS):
# (1) DEV. BULAN LALU = NILAI ASLI DARI FILE (user: "Deviasi bulan lalu
#     yang ditampilkan di tab deviasi gr danpcs pakai nilai asli yangan
#     pakai nilai absoulte yang ditampilkan. Absoulte untuk perhiutngan
#     saja"): kolom kini bersumber DEV Lalu FILE deviasi resmi (tab ⚖
#     Komparasi — parse_deviasi_file via lalu_provider app, pola
#     nominal_resto v3.9.36) — bertanda (minus kurung merah / plus
#     surplus), PERSIS angka kolom 'DEV Lalu' tab 📋 Laporan Deviasi
#     ('sama seperti di tab laporan deviasi secara kuantiti'); absolut
#     tetap HANYA utk hitungan ANALISA CEK lalu→kini (|kini| vs |lalu|).
#     Dulu v3.9.51-52 Σ 3.DEVIASI tgl negatif rekap lalu (hanya -25..-31,
#     nilai mentah tak sebanding → tampak 'nilai absolute'). Tanpa file →
#     '-' + petunjuk status; file auto-load SAAT STARTUP (maybe_auto_load
#     _last — parse worker, tidak menunggu tab 📋 dibuka); label
#     'WEEK n · bulan' dinyatakan di status + legend.
# (2) MINGGU PEMBANDING MENYESUAIKAN H (user: "Week sudah menyesuaikan
#     kolom H di tab deviasi GR dan PCS untuk Deviasi bulan lalu"):
#     _pilih_minggu_lalu v3.9.41 ('jika week 1 maka ambil data week 1') +
#     bulan TERBARU file (parity hitung_nominal_lalu_pairs tab 🧮).
#     Identitas file = BAGIAN KUNCI SharedPivotCache + on_lalu_file
#     _changed (clear + refresh) — pivot basi mustahil saat file
#     berganti; _on_dev_file_loaded app kini juga menyegarkan GR & PCS.
# (3) KATEGORI DEFAULT GABUNGAN STRICT (user: "kok ada nama barang yang
#     bukan kategori COM Deviasi + Packaging Deviasi misal BASKOM
#     STAINLESS 18 CM, BASKOM STAINLESS UK 26 CM dll coba cek apa ini
#     bug?"): passthrough barang TANPA kategori dihapus dari seleksi
#     default (kebijakan v3.9.45 (a) — barang tanpa kategori master
#     tadinya ikut tampil); kelas 100383 tetap terlindungi KATEGORI
#     REKAP v3.9.49 + entry '(Tanpa Kategori)' + jumlah tersembunyi
#     dinyatakan di status (tidak lenyap senyap). Berlaku konsisten:
#     Deviasi GR/PCS ×2 · Pivot ×2 · 🧮 Nominal Resto (helpers
#     kategori_passthrough).
# v3.9.52 — 2 PERMINTAAN USER (tab 📦 Deviasi GR / 🧩 PCS):
# (1) MERGE-VERTIKAL VISUAL kolom Rank (user: "kolom Rank kok tidak
#     termerger vertcial seperti kemauanku di atas? ... Merger vertcial
#     sama kaya di tab rincian PO"): v3.9.51 menampilkan nilai sekali di
#     baris kepala, TAPI batas warna grp_head-vs-band membuatnya tampak
#     sel TERPISAH (bukan satu sel tinggi) → RankMergeOverlay BARU
#     (widgets) menggambar SATU Label blok kontinu per kelompok ≥2
#     baris: latar warna band kelompok (sekat grp_head digantikan di
#     kolom Rank saja), nilai VERTIKAL CENTERED, seleksi ikut warna
#     seleksi; runs didorong _reapply_rank_merge (satu pintu dekorasi
#     render/sort/clone — urutan visual); reposisi otomatis scroll y/x
#     + resize kolom + zoom (_refit_all_tree_columns walk tree._rank_merge);
#     event area label diteruskan ke tree (pola CellColorOverlay +
#     double-click manual) supaya seleksi/klik-kanan/roda/double-click
#     rincian tetap bekerja; clone ⛶ overlay sendiri (+ dorong ulang
#     runs — insert_tree_items chunk pertama SINKRON: on_render_done
#     clone kecil bisa terjadi sebelum overlay terpasang).
# (2) SATUAN HIDDEN BY DEFAULT (user: "Secara default hide kolom Satuan
#     di tab Deviasi Gr dan PCS"): ColumnManager param BARU
#     default_hidden — DeviasiView pass ["Satuan"] (di tab GR seragam
#     'GR' — redundan; PCS mode sudah ditentukan tab); kolom tetap
#     bisa di-unhide (◱ Kolom / klik kanan); NILAI tetap hidup
#     (snapshot follow-up, popup rincian, filter mode) — displaycolumns
#     hanya soal tampilan; clone ⛶ menyalin displaycolumns sumber.
# v3.9.51 — 5 PERMINTAAN USER (tab 📦 Deviasi GR / 🧩 PCS + Laporan):
# (1) ANALISA di kolom CEK (user: "kolom Cek tambahkan analisa Penurunan
#     tertinggi, peningkatan tertinggi atau berubah arah seperti pada
#     tab laporan deviasi tab analisa. Cuman tidak hanya penurunan tinggi
#     atau peningkatan tinggi tapi berapa persen ... hitung ... di
#     absolute dulu"): per pasangan, |Deviasi(H)| vs |Σ Dev bulan lalu|
#     (3.DEVIASI Tanggal NEGATIF — rekap lalu 25..-31); tanda berlawanan
#     → 'Berubah Arah'; selisih absolut > toleransi → 'Peningkatan/
#     Penurunan Tertinggi ±p%' (basis |lalu|; |lalu|=0 → tanpa persen);
#     Stabil → tanpa label. Segmen ditambah ke teks CEK setelah ' · ';
#     tag warna & filter ⧩ & snapshot follow-up memakai LABEL UTAMA
#     (fingerprint ✓ lama tetap cocok).
# (2) KOLOM RANK MERGE-VERTIKAL per kelompok Nama Barang (pola tab 🛒
#     Rincian PO): rank kini PER BARANG (Σ|Deviasi| kelompok, frame
#     terfilter — renumber per tab/filter) ditampilkan sekali di baris
#     pertama kelompok; baris lanjutan kosong & dipasang ulang mengikuti
#     urutan visual pasca-sort/clone (_reapply_rank_merge).
# (3) KOLOM 'Stok Seharusnya' DIHAPUS dari tampilan GR/PCS → diganti
#     'Dev. Bulan Lalu' (kuantiti, Σ 3.DEVIASI tanggal negatif; NaN →
#     '-' tanpa rekap lalu, 0 → '0'); rumus W tetap internal utk CEK
#     'Hitung Manual'.
# (4) HEADER kolom In (In_H-1/In_H/In_H+1 — dinamis In_13/In_14/In_15
#     saat H=14) diberi STRIP WARNA TEAL (HeadingTintOverlay widgets —
#     ttk tak punya bg per-heading; event diteruskan supaya ⧩/resize/
#     roda tetap bekerja; ikut zoom via _refit_all_tree_columns).
# (5) SEMUA DATA NOMINAL → CURRENCY 'Rp' (fmt_rp_cell nominal_common):
#     kolom Nominal 📦/🧩, mode ⚖ Komparasi, mode 💰 Nominal (H) + baris
#     TOTAL/chip, tab 🧮 Nominal Deviasi + popup + footer; parser sort
#     & popup ⧩ membuang prefiks 'Rp'. KOLOM 'Selisih' mode ⚖ Komparasi
#     DIHAPUS dari tabel (user: "hapus juga kolom selish pada tab
#     laporan deviasi") — nilai internal tetap (Status/analisa/snapshot).
# v3.9.50 — DEEP AUDIT SEMUA FITUR BARU (user: "Deep audit semua
# fitur baru dan fix sebar agent" — 4 agent paralel: 3-a zoom/DPI,
# 3-b pipeline kategori, 3-c UI filter/banding, 3-d regresi+E2E;
# baterai penuh 1159/1159 + mock + ruff 190/15 + E2E real data
# semua HIJAU — temuan di bawah adalah sisa audit, bukan regresi):
# (1) [MAJOR 3-a] ZOOM TIDAK MENSKALAKAN LEBAR KOLOM TABEL: _apply_ui_
#     zoom menyentuh font/rowheight/jendela/overlay tapi BUKAN kolom —
#     auto_fit_columns clamp max_width=340 STATIS → Nama Barang di
#     zoom >±110% mulai TERPOTONG (butuh 634px di 200%, capped 340).
#     FIX: (a) auto_fit_columns menskalakan min_width/max_width/pad ×
#     theme.ui_scale() (pengukuran font(10) ter-zoom sudah benar —
#     hanya BOUNDS-nya yang statis); (b) _apply_ui_zoom memanggil
#     _refit_all_tree_columns() — auto-fit ULANG semua tree (root +
#     popup + clone ⛶, walk winfo_children recursive) setelah font
#     ter-rescale, sebelum invalidasi cache render → kolom mengikuti
#     zoom seperti janji 'zoom seluruh UI' (deterministik dari konten
#     via auto_fit — tanpa drift pembulatan rasio).
# (2) [MINOR 3-a] ROUND-TRIP JENDELA LEWAT CLAMP LAYAR: rasio dikali
#     dari ukuran TER-CLAMP (1100×800 → 200% clamp 1920×1080 → balik
#     100% = 1020×700 minsize, BUKAN 1100×800 — ukuran asli 'terbakar').
#     FIX: _zoom_base_wh (ukuran efektif 100%) + _zoom_expected_wh
#     (ukuran yang kita minta sendiri) + binding <Configure>
#     _on_root_configure: resize MANUAL user → base diperbarui
#     (current/zoom), perubahan dari zoom aplikasi sendiri (match
#     expected, termasuk hasil clamp) → base TIDAK berubah → round-
#     trip 100%→200%→100% EKSAK pulih meski lewat clamp layar.
# (3) [MINOR 3-a] MINSIZE×zoom DI-CLAMP LAYAR PENUH (1920×1080 di zoom
#     200% → user tak bisa mengecilkan jendela sama sekali): clamp
#     minsize kini fraksi 85% layar (bukan 100%).
# (4) [MINOR 3-a] 2 popup tree Nominal per Resto TANPA choke-point
#     (tanpa enable_col_resize → tanpa smooth wheel + binding CTRL
#     widget-level; klaim 'semua tree' meleset): _show_resto_popup +
#     _show_noharga_popup kini enable_col_resize(tree) — parity 14
#     call site lain (zoom tetap jalan via bind_all fallback, tapi
#     roda halus + prioritas binding widget kini utuh).
# (5) [MINOR 3-b] LANGKAH 5c filter blank TAK MEMBUANG '-'/'—' (cermin
#     token kategori_blank_mask): rekap kategori '-' kini TIDAK menimpa
#     master (dulu: item ber-master nyata 'kehilangan' kategorinya).
# (6) [MINOR 3-b] PRECEDENCE 5c: duplikat nama barang di rekap LALU vs
#     BERJALAN → drop_duplicates kini keep="last" (concat b-lalu lalu
#     a-berjalan → BERJALAN menang — bulan berjalan otoritatif; dulu
#     nilai BASI bulan lalu yang menang secara diam-diam).
# (7) [MINOR 3-b] LOG 5c kini juga melaporkan jumlah baris yang NILAINYA
#     BENAR-BENAR berubah dari master (rekonsiliasi audit — dulu hanya
#     'ber-rekap' yang tak membedakan sudah sama/berubah).
# (8) [MINOR 3-b] Asimetri case kategori_multi_values vs kategori_
#     passthrough (label gabungan exact-case vs lower): kini keduanya
#     case-insensitive (landmine pemanggil programatik hilang).
# (9) [MINOR 3-b] Pivot combobox KATEGORI width 16 → 46 (label gabungan
#     49-char default TERPOTONG di tab Pivot; 2 combobox lain sudah 46).
# (10) [MINOR 3-b] Deteksi KATEGORI jalur per-resto kini whitespace-
#     tolerant (strip — parity jalur combined; header 'KATEGORI ' di
#     sheet per-resto legacy tak lagi dibuang senyap).
# (11) [MINOR 3-c] KONTRAS fg cek_manual #ea580c di atas bg grp_head
#     #e2e8f0 = 2,89:1 (< 3:1 WCAG): digelapkan ke #c2410c (≈3,9:1) —
#     teks CEK 'Hitung Manual' di baris pertama kelompok tetap terbaca.
# (12) [MINOR 3-c] '(Kosong)' TERBUKTI BENAR (kategori_blank_mask
#     diterapkan ke kolom AKTIF/NON — helper detektor token blank
#     generik; penamaan saja yang misleading) — tidak diubah, hanya
#     didokumentasikan di sini supaya audit berikutnya tak curiga ulang.
# v3.9.49 — KATEGORI REKAP MENTAH + FILTER AKTIF/NON + SEKAT VISUAL
# KELOMPOK (4 permintaan 1 rilis):
# (1) KOLOM AKTIF/NON → FILTER (user: "kolom Aktif dan non aktif pindah
#     ke bagian filter dekat kategori aja"): kolom tabel dihapus dari
#     Deviasi GR/PCS; combobox AKTIF/NON kini DI KARTU FILTER samping
#     KATEGORI (Semua/AKTIF/NON AKTIF/(Kosong) — kecocokan case-
#     insensitive persis normalisasi CEK; '(Kosong)' = barang tanpa
#     status master, pola '(Tanpa Kategori)'). Nilai TETAP dihitung
#     internal: CEK 'Kosong/Non Aktif' + snapshot follow-up 'aktif'
#     utuh; default 'Semua' = tabel lama tanpa penyaringan.
# (2) KATEGORI DARI REKAP MENTAH + DEFAULT GABUNGAN (user: "sebenernya
#     sudah ada KATEGORI dari file Rekap Mentah folder Deviasi Weekly
#     jadi bisa ambil kategori dari situ jadi secara default di semua
#     tab kategori sudah pilih: COM DEVIASI - RESTO dan Biaya Packaging
#     - RESTO"): fn_rekap_mentah kini MEMBAWA kolom KATEGORI sheet rekap
#     (bila ada — schema lama tetap didukung) → query_full_rekap_
#     mentah_so → append1 LANGKAH 5c: kategori rekap MENIMPA master
#     '21. DBS Kategori' per barang (key ternormalisasi strip+upper;
#     barang tanpa rekap tetap pakai master). Entry combobox GABUNGAN
#     'COM DEVIASI - RESTO + Biaya Packaging - RESTO' (KATEGORI_DEFAULT_
#     LABEL — helpers) jadi DEFAULT di Deviasi GR/PCS · 🧮 Nominal per
#     Resto · Pivot (entry hanya muncul bila data ber-kategori rekap;
#     passthrough blank tetap — proteksi kelas 100383); Rekap Selisih IN:
#     filter header KATEGORI default = kedua nilai rekap yang hadir.
#     Ini juga menjawab "BUMBU PASTA KUAH MLGPAR kenapa masih tidak ada
#     ya?": item kini ber-kategori rekap → tampil di seleksi default
#     (bukan hanya via passthrough/'(Tanpa Kategori)').
# (3) SEKAT VISUAL ANTAR KELOMPOK BARANG di Deviasi GR/PCS (user:
#     "dibagian antara Cabe dan pentol itu ada semacam sekat visual yang
#     membatasi atau menandakan"): striping per-baris (evenrow/oddrow)
#     DIGANTI banding per KELOMPOK Nama Barang — grp0/grp1 = pita latar
#     bergantian per kelompok, grp_head = baris pertama kelompok
#     ber-anggota ≥2 (latar paling tegas = penanda 'kelompok baru');
#     tag dipasang ulang tiap sort/clone/filter mengikuti urutan visual
#     (_reapply_group_bands — invalidate cache overlay Tk 8). Kelompok
#     1-baris hanya pita (sort kolom lain tak bikin tabel seragam abu).
# (4) probe E2E data nyata: 150 barang (65.627 baris) ber-kategori
#     rekap; BUMBU PASTA KUAH (V.20) → 'COM DEVIASI - RESTO' tampil di
#     default; plain saldo-only tetap blank → passthrough default +
#     entry '(Tanpa Kategori)'.
# v3.9.48 — TAMPILAN HD TAJAM + ZOOM RUNTIME (2 keluhan user sekaligus):
# (1) "KOK TIDAK HD?" — akar = KEBIJAKAN opt-out v3.9.47: default
#     DpiAware=false membuat proses DPI-UNAWARE → Windows MENYALIN-
#     BESARKAN (bitmap-stretch) seluruh jendela di layar scaling
#     >100% → semua piksel direntangkan = KABUR (itu yang user lihat
#     sebagai "tidak HD"). FIX DEFAULT BARU: "DpiAware" kini default
#     TRUE (piksel 1:1 TAJAM) + KOMPENSASI GEOMETRI menjawab REGRESI
#     ukuran v3.9.46 yang dulu jadi alasan opt-out: ukuran jendela
#     dikali skala DPI (winfo_fpixels/96, khusus Windows) — 1280×760 di
#     layar 125% → 1600×950 piksel FISIK = ukuran FISIK jendela lama
#     yang di-stretch Windows, TAPI tajam; font tetap POINT (bukan
#     pixel) + tk scaling dari DPI monitor (v3.9.46) → ukuran relatif
#     font:geometry kembali IDENTIK dgn tampilan lama. Opt-out tetap
#     tersedia: "DpiAware": false = pipeline bitmap-stretch lama persis
#     (kabur tapi identik piksel-ke-piksel dgn pra-v3.9.46).
# (2) ZOOM RUNTIME CTRL+Scroll (50%–200%, langkah 10%):
#     - theme.py: font()/mono() kini NAMED FONT BERSAMA (tkfont.Font
#       di-cache per (size, weight)) — zoom cukup configure size SEKALI
#       per font dan SEMUA pemakai (ttk style, tk widget, tag Treeview,
#       konsol log, popup terbuka) re-render HIDUP. apply_theme kini
#       IDEMPOTEN + rowheight = 30×zoom (scale_px) — dipanggil ulang
#       oleh zoomer. auto_fit_columns mengukur dgn font ter-zoom.
#     - anti-BENTROK scroll: pola <Control-MouseWheel>/<Control-Button-4/5>
#       dipasang TINGKAT WIDGET di SEMUA widget scrollable (choke-point
#       enable_smooth_wheel/make_log_console/canvas filter) — pola Control
#       LEBIH SPESIFIK mengalahkan binding <MouseWheel> polos di bindtag
#       yang sama (aturan Tk: binding ter-spesifik menang) → CTRL+roda
#       TIDAK menggulir tabel/log, hanya zoom; roda polos tetap scroll.
#     - efek berlapis _apply_ui_zoom: named font (semua teks) + re-apply
#       theme (rowheight tabel) + ukuran jendela × rasio zoom (menghormati
#       resize manual user; clamp layar + 400×300) + minsize proporsional
#       + invalidasi cache render CellColorOverlay (label sel warna tak
#       tertinggal posisi lama) + badge "Zoom NNN%" di status bar kanan.
#     - dispatch lewat registry theme.set_zoom_wheel_handler (widgets→app
#       tanpa impor melingkar); fallback bind_all utk area non-scrollable
#       + bind_class Listbox (popdown Combobox).
#     - runtime saja (restart → 100%) — sengaja: zoom = preferensi sesi,
#     tidak menulis config.json diam-diam.
# v3.9.47 — FIX REGRESI UKURAN TAMPILAN (user: "kenapa sekarang
# tampilkan program nya lebih besar? kembalikan ke size tampilan
# lama cek dulu coba ini karna apa"):
# AKAR — satu-satunya perubahan v3.9.46 yang menyentuh UKURAN
# rendering adalah audit fix #2 (DPI-awareness Windows): v3.9.46
# memasang per-monitor-v2 awareness SEBELUM tk.Tk() (benar per dok
# Microsoft) → di layar Windows dgn scaling >100% (125%/150%)
# aplikasi berpindah dari pipeline LAMA (proses DPI-unaware →
# Windows bitmap-stretch jendela ke ukuran "normal" yang user lihat
# bertahun-tahun — panggilan awareness v3.9.45 kebetulan GAGAL senyap
# karena dipanggil SETELAH jendela pertama, E_ACCESSDENIED, return
# code tak diperiksa) ke pipeline BARU (pixel asli + tk scaling dari
# DPI monitor) → ukuran bersih NET berubah (di mesin user: LEBIH
# BESAR). KEBIJAKAN: ukuran tampilan yang user kenal MENANG atas
# ketajaman pixel — keduanya tak bisa dijamin identik lintas mesin.
# FIX: intervensi DPI kini OPT-IN via config.json key "DpiAware"
# (default FALSE): False = TIDAK memanggil API awareness sama sekali
# + TIDAK menyentuh tk scaling = pipeline PERSIS efektif pra-v3.9.46
# (Windows bitmap-scale, ukuran lama) · True = mode tajam per-monitor
# v3.9.46 (kode audit #2 yang benar tetap tersedia, hanya harus
# diminta). Key DIBACA mentah (json.load + .get) SEBELUM Tk — penuh
# defensif: config hilang/rusak/bukan dict → False (default aman;
# error config asli tetap dilaporkan app seperti biasa, tidak
# diduplikasi di sini).
# v3.9.46 — AUDIT EKSTERNAL 4 TEMUAN + KATEGORI KOSONG (user):
# (1) [P1] STATUS FINAL JUJUR — status hijau "SELESAI" dulu dipasang
#     SEBELUM view dimuat + mode refresh MENIMPA peringatan dengan hijau
#     polos → user bisa percaya semua view ter-update padahal parsial.
#     Kini: kegagalan view DIKUMPULKAN (failed_views) → status akhir
#     "SELESAI PARSIAL — N view gagal dimuat" (oranye) + view gagal
#     DITANDAI "⚠ Data tampilan BELUM DIPERBARUI…" di status_var-nya
#     sendiri; folder pre-flight hilang + file skip → "SELESAI DENGAN
#     PERINGATAN" (amber, prefight kini diingat sampai run usai);
#     bersih → hijau; mode refresh hanya menambah info "🔄 disegarkan"
#     TANPA menurunkan severitas.
# (2) [P2] DPI WINDOWS — komentar lama mengklaim per-monitor sambil
#     memanggil SetProcessDpiAwareness(1) (= SYSTEM-aware) SETELAH
#     tk.Tk() (terlambat — dok Microsoft: sebelum HWND pertama), tanpa
#     cek HRESULT. Kini: _set_windows_dpi_awareness() DIPANGGIL SEBELUM
#     tk.Tk(); rantai per-monitor-v2 (SetProcessDpiAwarenessContext -4,
#     argtypes c_void_p) → per-monitor (awareness 2) → system; return
#     code SETIAP API diperiksa (gagal senyap tak mungkin); tk scaling
#     dipisah ke _apply_windows_tk_scaling(root) pasca-Tk.
# (3) [P2] COPY LOG — flash "Log TERSALIN" + timer 2,5 dtk bisa
#     mengembalikan status pipeline BASI (pipeline selesai di tengah
#     flash → timer memulihkan "menjalankan…"; copy ke-2 menyimpan teks
#     flash sebagai prev). Kini: prev hanya di-snapshot dari kondisi
#     STABIL; saat timer menyala, status yang sudah DIGANTI pihak lain
#     MENANG — restore dilewati (_log_flash_restore).
# (4) [P3] REFRESH DIALOG — dialog dulu hanya transient: pipeline bisa
#     DIMULAI dari jendela utama selama dialog terbuka → _refresh_sources
#     membuang cache DULU → _start_pipeline menolak → cache terbuang
#     tanpa refresh, senyap. Kini: dialog MODAL (grab_set; grab_release
#     sebelum destroy supaya callback tak terblok) + re-check pipeline
#     TEPAT SEBELUM invalidasi cache (cache tak dibuang bila pipeline
#     hidup, pesan jelas) + guard _start_pipeline tetap lapis terakhir.
# (5) '(Tanpa Kategori)' SELALU ADA (user: "kategori tanpa kategori kok
#     kosong ya di tab deviasi gr dan pcs") — entry v3.9.45 dipasang
#     KONDISIONAL (hanya saat ada baris blank): master yang makin
#     lengkap membuat entry HILANG SENYAP dari dropdown; probe E2E
#     data nyata ×2 tab (GR 1.156 baris / PCS 751) membuktikan LOGIKA
#     filter benar — masalahnya OPDONYA hilang/kosong saat data tanpa
#     baris blank. Kini entry SELALU tampil (deviasi GR+PCS, 🧮, Pivot);
#     bila dipilih saat memang 0 baris kosong → status jujur
#     "0 baris tanpa kategori master — semua barang yang tampil di tab
#     ini sudah punya kategori '21. DBS Kategori'" (bukan tabel kosong
#     misterius).
# v3.9.45 — DUA PERBAIKAN (user: "filter kategori di tab deviasi gr
# dan deviasi pcs kok seperti ngebug ya? karna aku ganti tidak
# terjadi apa apa" + "TAB NOMINAL DEVIASI SUPPORT buat multiple file
# deviasi buat compare dengan beberapa bulan lalu kan?"):
# (1) FILTER KATEGORI STRICT — passthrough v3.9.44 terlalu luas:
#     baris TANPA kategori master ('-', probe data nyata 90% baris
#     pivot!) tampil di seleksi APA PUN → mengganti kategori = no-op
#     (Semua == DEVIASI == 1.347 baris). KEBIJAKAN BARU
#     (kategori_passthrough): passthrough HANYA seleksi default
#     'Deviasi' (perlindungan kelas 100383 tetap utuh — barang
#     ber-deviasi tanpa master tak lenyap senyap) · seleksi eksplisit
#     lain STRICT (filter bekerja normal) · entry combobox BARU
#     '(Tanpa Kategori)' (KATEGORI_BLANK_LABEL) utk akses eksplisit
#     kelas itu · status footer menyebut jumlah blank yang ikut
#     tampil. Dipasang di SEMUA 6 titik: Deviasi GR + PCS ·
#     🧮 pra-compute · Pivot ×2 (mirror combobox di 3 view).
# (2) TAB 🧮 MULTI-BULAN — hitung_nominal_lalu_multi: SATU frame per
#     bulan file deviasi (multi-file ⚖ Komparasi path ';' — v3.9.13)
#     urut terbaru-dulu, minggu TER-COCOK H per bulan; kolom dinamis
#     'Lalu <label bulan>' per bulan ≥2 (heading + TOTAL row + chip +
#     footer + popup rincian per barang per bulan; tree
#     _ensure_tree_columns reconfigure + HeaderFilterGroup.add_columns
#     → filter ⧩/sort aktif juga di kolom baru; bulan utama tetap
#     kolom 'Nominal Deviasi Bulan Lalu' lama — back-compat penuh:
#     hitung_nominal_lalu_pairs(bulan_sel=None) = perilaku lama).
# VERIFIKASI: probe E2E data nyata ×2 (kategori: TEPAT strict 0 vs
# 1.156 dulu; '(Tanpa Kategori)' 1.156 baris blank-only; 100383 tetap
# tampil default; multi-bulan: kolom 'Lalu JULI 2026' + heading label
# + popup 20.AGUSTUS nyata + mock JULI) + test 1076/1076 (§56 19 check
# baru) + mock ALL + ruff src 191 < 195 & test 14 == 14.
# v3.9.44 — FIX "BUMBU PASTA KUAH MLGPAR MASIH BELUM ADA DI TAB
# DEVIASI GR" (user; probe E2E data nyata rekap 01.1 + 42.17 mock):
# item 42.17-only 100383 lolos whitelist v3.9.41 & masuk pipeline
# sampai pivot, TAPI DUA filter menyembunyikannya SENYAP dari view:
# (a) KATEGORI NaN — item tidak terdaftar di master '21. DBS
#     Kategori' user (master hanya punya varian (V.20)) → filter
#     kategori default 'DEVIASI' membuang barisnya ('nan' ≠
#     'DEVIASI'); FIX: pipeline.helpers.kategori_blank_mask — baris
#     TANPA kategori master TIDAK disembunyikan oleh filter kategori
#     (master tak kenal ≠ disembunyikan; tampil di seleksi kategori
#     apa pun; nilai kategori tetap kosong — jujur) di SEMUA 6 titik
#     filter: deviasi_view ×2 (tab GR + PCS) · nominal_resto_view
#     (tab 🧮 pra-compute) · pivot_view ×2 + jejak [INFO] append1
#     (jumlah pasangan saldo-only tanpa kategori master);
# (b) fn_4217 HARDCODE Tanggal=1 utk pasangan saldo-only → baris
#     3.DEVIASI pasangan itu hanya ada di t=1 → hitung_nominal_pairs
#     filter Tanggal==h (h analisa 25/26) membuangnya dari tab 🧮
#     (padahal tab Deviasi GR menampilkannya); FIX: saldo-only
#     fallback — baris 3.DEVIASI t=1 pasangan saldo-only (ada
#     2.SALDO AKHIR@t1 · TANPA rekap 1.SO/5.BARANG MASUK non-nol ·
#     belum termuat di dev) ikut dihitung; pasangan ber-rekap tak
#     tersentuh (nilai tak berubah) & h=1 tanpa duplikasi.
# VERIFIKASI: probe E2E data nyata — plain 100383 TAMPIL di Deviasi
# GR default DEVIASI (Sistem 84.000) + popup 🧮 MLGPAR '(84.000)';
# test_ui_redesign 1057/1057 (§55: 13 check baru) + mock ALL + ruff
# 195 < 196.
# v3.9.43 — FIX LAUNCHER (user: "kenapa mulai.bat tidak bisa launch"):
# v3.9.42 mengganti MULAI.bat dgn wrapper PowerShell Start-Process
# -PassThru + tunggu 5 dtk + goto label — wrapper itu sendiri AKAR
# kegagalan launch di mesin user: (a) AV/SmartScreen/PowerShell
# Constrained-Language memblokir powershell satu-baris ber-Start-
# Process (pola launcher malware); (b) PS dingin >5 dtk salah dibaca
# gagal; (c) race ExitCode-null dibaca "sukses" = mati senyap; (d)
# file ber-line-ending LF-Unix + byte UTF-8 + goto/label → parser
# cmd.exe goyah. FIX: (1) MULAI.bat pola TERBUKTI v3.9.33 kembali
# (`start "" pythonw -m src.ui`) — tanpa powershell, tanpa goto, CRLF
# + ASCII murni; .gitattributes mengunci eol=crlf utk *.bat/*.cmd
# permanen; (2) entry BARU src.ui.__main__ = bootstrap stdlib-murni
# yang menangkap JUGA kegagalan import-level (pandas/tkinter hilang)
# yang main() tidak bisa lihat — dialog + crash.log + exit 1: pythonw
# tidak bisa mati senyap lagi, deteksi pindah KE DALAM Python (tidak
# tergantung powershell/AV/kebijakan mesin); (3) fallback python dgn
# petunjuk pemecah (PATH / SETUP.bat / Unblock ZIP / App Execution
# Aliases); `python -m src.ui.app` tetap didukung seperti biasa.
# v3.9.42 — DEEP AUDIT MENYELURUH (user: "Deep audit all sebar agent dan
# fix"): 4 agen audit paralel (engine / core views / framework / secondary
# + config + tests) menemukan & memperbaiki:
# (1) HOTFIX REGRESI v3.9.40: penerusan event dari sel warna MATI TOTAL
#     (klik-kanan menu copy, drag seleksi, wheel) — event_generate
#     menolak opsi -num/-delta (field Event selalu ada, berisi '??') →
#     TclError ditelan; kini kw selektif (state int, delta int khusus
#     <MouseWheel>) + roda X11 gulir langsung sinkron; modifier state
#     double-click kini sampai ke handler (_fire_tree_bindings %s).
# (2) OVERLAY STALE: guard `if cells:` di 11 view melanggar semantik
#     REPLACE apply_cell_tag → render baru tanpa sel minus
#     meninggalkan nilai/warna LAMA menimpa data baru (iid deterministik)
#     — guard dihapus (list kosong = clear); auto_fit_columns kini
#     memicu redraw overlay (label tak lagi salah posisi setelah
#     Auto-Fit programatik).
# (3) KONSISTENSI 🧮: kolom 'Nominal Deviasi Bulan Lalu' tabel kini
#     JOIN KIRI ke pasangan sekarang hasil filter kategori — SAMA dgn
#     popup rincian (dulu tabel = seluruh file per resto → angka tabel
#     ≠ angka popup utk resto sama); minggu WEEK 3+WEEK 4 (keduanya
#     _h=25) dipilih label TERBESAR deterministik (dulu keep="first"
#     baris file pertama); SATUAN 'GR' vs 'GR ' menyatu (dulu baris
#     kembar di popup); chip 💰 = format tabel (2 desimal, minus
#     kurung).
# (4) ENGINE: to_datetime_robust dayfirst+format='mixed' (tanggal teks
#     dd/mm/yyyy salah hari senyap utk hari ≤12; >12 jadi NaT); fn_9901
#     resto titik TERAKHIR ('B.1001.MLGPAR' → 'MLGPAR', dulu resto
#     phantom); fn_combine_folder log per-file + WARNING multi-file
#     (dobel hitung senyap); sheet_filter LALU diteruskan ke KEDUA
#     langkah scan rekap; fn_4217 guard tabrakan rename + fallback
#     kolom bersuara; Config validasi TIPE KategoriBarang4217 (string →
#     iterasi per-karakter = kelas bug 100383) + JSON rusak → pesan
#     ramah; MULAI.bat fallback pythonw gagal → python; main() crash
#     dialog + crash.log; backup config = file LAMA; refresh parsial
#     mempertahankan filter/seleksi/scroll; followup save-gagal
#     terlihat; _flash_after guard; bench_views diperbaiki.
# (5) POPUP SEMUA BESAR: 🧮 cap 2600×1440 (proporsional di monitor
#     besar), Tanpa Harga + hsb (kolom Keterangan tak terpotong) + Esc
#     + Destroy cleanup + minsize clamp layar kecil; DeviasiPopup cap
#     2200 + kolom diskala; DetailsPopup clamp layar + kolom diskala;
#     ⛶ restore ke ukuran manual TERAKHIR.
# v3.9.41 (user: "100383 BUMBU PASTA KUAH masih belum ada di program ini
# padahal pada gudang MLGPAR di file 42.17 ada saldo nya dan harusnya
# masuk. Cek deep." + "pop up tab nominal deviasi ada bug kurang besar
# dan lebar" + "Nominal deviasi pembanding dari bulan lalu sesuaikan
# week nya jika week 1 maka ambil data week 1 juga"):
# (1) WHITELIST 42.17 VERSI-TOLERAN: token versi ujung kategori
#     (V.1/V.2/V.3 BARU…) dibuang dari KEDUA sisi sebelum prefix-match
#     (_fam_kat/_kat_match) + DEFAULT + 2 varian FOOD legacy '- TIDAK
#     BOLEH' (temuan probe: kategori Accurate nyata; item lama bersaldo
#     terbuang senyap → "tidak muncul"; config user lama yang mem-pin
#     6 entri tetap tertolong oleh family match). Jejak saldo-only
#     append1 kini hanya menghitung SALDO AWAL ≠ 0.
# (2) POPUP 🧮 BESAR/LEBAR: jendela ±94%×88% layar (dulu maks
#     1000×560) + kolom diskala memenuhi lebar jendela + re-scale saat
#     resize (<Configure> idempoten) + tombol ⛶ Perbesar/↺ Muat Lebar;
#     popup Tanpa Harga ikut.
# (3) MINGGU PEMBANDING TER-COCOK: hitung_nominal_lalu_pairs(…, h)
#     memilih minggu file yang MEMUAT H analisa (H 1-7 → WEEK 1; 8-14
#     → WEEK 2; 15-31 → WEEK 3/4; fallback terbesar ≤ target lalu
#     terkecil > target; h=None = minggu terakhir — perilaku lama).
#     Minggu terpilih DISEBUT di heading kolom/footer popup & tabel.
# v3.9.40 (user: "scroll masih seperti glitch coba deep cek"):
# probe Xvfb menemukan akar yang luput dari fix v3.9.29:
# (1) callback yscrollcommand (wrap overlay) baru dipanggil Tk di
#     IDLE — bukan saat yview_scroll dieksekusi — dan place()/
#     place_forget() label juga DEFERRED ke idle geometri → sel warna
#     tertinggal ≥1 frame dari barisnya setiap notch (probe terukur:
#     lab_y=210 vs bbox_y=191) = 'glitch/tearing' yang dilaporkan.
#     FIX: _redraw_overlay_now dipanggil dari DALAM handler roda
#     (setelah yview_scroll — bbox valid saat itu juga) → label
#     pindah + update_idletasks memproses repaint tree & pergeseran
#     label dalam SATU burst sinkron (frame layar tidak pernah
#     menampilkan baris baru dengan label lama).
# (2) CellColorOverlay CACHE RENDER: style/rowheight/font, warna tag
#     baris per iid, anchor kolom — tidak dibaca ulang per sel per
#     notch; lompati configure/place yang tak berubah (164 configure
#     per notch = beban repaint terbesar); invalidasi saat set_cells/
#     Configure; label pool reuse aman (penanda xy di-reset).
# (3) enable_smooth_wheel: sisa akumulator arah lama DIBUANG saat
#     arah roda berbalik (dulu sisa 0.75 'memakan' notch arah baru).
# (4) Event overlay (label sel warna) kini meneruskan modifier
#     state/delta/num — Shift+klik sel warna men-extend seleksi
#     (dulu state hilang), wheel dari label membawa delta.
# v3.9.39 (user: "di tab deviasi GR kok tidak ada Bumbu Pasta Kuah?
# padahal di file 42.17 ada. Dulu pernah aku bilang look up nama barang
# harus dua arah tidak hanya nama barang yang ada di file atau sheet
# Rekap Mentah tapi juga di file 42.17"):
# (1) INVESTIGASI (jawab "cek dulu"): jalur dua arah v3.9.32 (mask
#     saldo-only + SATUAN fallback) TERVERIFIKASI masih bekerja —
#     probe dgn data mirror user (rekap 01.1 nyata: BUMBU PASTA KUAH
#     (V.20) MLGPAR SO W1-25) → pasangan TAMPIL di tab GR, bahkan
#     pasangan resto non-rekap (scope v3.9.18 memang longgar krn
#     baris '1.SO' nilai-0 unpivot). Sisa celah = PEMBACAAN 42.17:
#     whitelist kategori bisa membuang barang SENYAP (safety-net
#     hanya jalan bila SEMUA terbuang) + nama sheet export beda →
#     0 baris senyap;
# (2) WHITELIST PROTECT DUA ARAH: barang yang ber-pasangan di sumber
#     lain (Rekap SO/BM, IN, OUT, BK — _collect_protected_barangs,
#     reorder load append1: transaksi dulu → 4217) SELALU lolos
#     whitelist kategori 42.17 — saldo awal tidak boleh hilang
#     (kalau hilang: Sistem salah / barang lenyap dari Deviasi GR);
# (3) SHEET RESOLVE DEFENSIVE: nama '#42.17. Kuantitas Barang per Gu'
#     tidak ada di file → fallback sheet berprefiks '#42.17' + [INFO]
#     (export Accurate memotong nama 31 karakter — bukan 0 baris);
# (4) LOG TRANSPARAN: barang terbuang whitelist DISEBUT NAMANYA;
#     '4217 dua arah: N barang … dilindungi'; ringkas 'N barang ·
#     M resto'; jejak 'N pasangan saldo-only masuk Deviasi GR/PCS'
#     (nilai non-nol — baris '1.SO' nilai-0 unpivot tak dihitung).
# v3.9.38 (user: "Kuantiti Deviasi 0 takperlu cari harga. Cek juga
# keseluruhan terkait ini" + "Nominal Deviasi total per resto juga
# tambahan di tab nominal deviasi ini buat versus bulan lalu" + harga
# BUMBU PASTA KUAH (V.20) "kok berbeda per gr nya" — manual
# 107,6386854 via saldo akhir nilai/kuantitas):
# (1) VERIFIKASI HARGA: engine fn_4109 = SAMA persis dgn hitungan
#     manual user (Harga = Nilai Saldo Akhir ÷ Kuantitas Saldo Akhir —
#     107,6386854/GR; tampil '107,64' = pembulatan display saja).
#     Akar beda nominal: engine v3.9.36 RECOMPUTE Nominal Bulan Lalu
#     dgn harga 41.09 SEKARANG, sedangkan file laporan resmi memakai
#     harga snapshot saat laporan dibuat (BUMBU PASTA KUAH (V.20)
#     MLGPAR W4 ≈ 113,048/GR → resmi 48.980.811,43 vs recompute
#     46.637.074,58). FIX: Nominal Bulan Lalu kini = KOLOM NOMINAL
#     DEVIASI MILIK FILE (parse_deviasi_file → 'Nominal Deviasi Lalu'
#     exact-match); kosong/format lama → fallback recompute (lama);
# (2) QTY DEVIASI 0 TANPA CARI HARGA — menyeluruh (hitung_nominal_
#     pairs, hitung_nominal_lalu_pairs, kolom Nominal GR/PCS, mode ⚖
#     Komparasi): lookup DILEWATI, Nominal 0.0 BUKAN None → tak
#     dihitung 'tanpa harga' (kolom/popup/footer; dulu menyesatkan);
# (3) KOLOM 'Nominal Deviasi Bulan Lalu' PER RESTO tab 🧮 + baris
#     TOTAL + footer 'TOTAL LALU' + chip (versus bulan lalu; resto
#     tanpa baris di file → '-'; minus merah per-cell).
# v3.9.37 (user: "ada tombol refresh untuk file sumber, bisa gak? dan gak
# harus refresh semua tapi" + "Keterangan PO merger Vertical dengan
# Pemasok sama seperti Status Pesanan Juga dan kolom Keterangan PO hapus
# karna sudah termerger. Tanggal Jam pembuatan Merger vertical dengan
# Nomor #"):
# (1) DIALOG 🔄 REFRESH FILE SUMBER (toolbar + tab Proses): daftar semua
#     file Excel sumber dgn checkbox; default tercentang = file berubah
#     sejak proses terakhir; Refresh Terpilih = hanya file itu dibaca
#     ulang (file lain dari CACHE bacaan — fn_buka_sheet kini cache
#     per file+sheet divalidasi mtime+ukuran); Refresh Semua = buang
#     seluruh cache; run pipeline tetap satu jalur (stop/log/KPI sama);
#     refresh mode TIDAK melompat tab (tetap di tab aktif, data
#     diperbarui in-place);
# (2) RINCIAN PO: kolom Keterangan PO DIHAPUS — nilai jadi anotasi "↳"
#     di kolom Pemasok (pola Status Pesanan v3.9.35, urut status lalu
#     keterangan); kolom Tgl/Jam Pembuatan DIHAPUS — nilai jadi anotasi
#     "↳ 02 Juni 2024 09:00" di kolom Nomor # (#0) baris anak pertama;
#     skema 8 → 6 kolom nilai; tag redup po_status_note utk semua sel
#     anotasi (#0 + Pemasok).
# v3.9.34 (user: kolom Nominal di Deviasi GR/PCS + Komparasi + tab Σ per
# resto):
# (1) kolom Nominal (Harga 41.09 × Qty Deviasi) di tab 📦 Deviasi GR &
#     🧩 Deviasi PCS — kolom Out_H/BK_H dihapus dari tampilan;
# (2) kolom Nominal di mode ⚖ Komparasi File Deviasi (harga × GR Saat
#     Ini);
# (3) TAB BARU 🧮 Nominal Deviasi — Σ (harga × qty deviasi) PER RESTO +
#     baris TOTAL + double-click resto → popup rincian per barang
#     (user: "ada tab nominal Deviasi, isinya total sum dari nama barang
#     kayak di laporan sampel kolom nominal deviasi, yang dapat dari
#     harga × kuantitas deviasi, cuman ini disum per resto");
# (4) helper bersama src/ui/nominal_common.py — SATU sumber kebenaran
#     perhitungan nominal (mode 💰 Nominal (H) + kolom GR/PCS +
#     Komparasi + tab 🧮);
# (5) app meneruskan harga_map/konversi_map (audit_result pipeline) ke
#     deviasi GR/PCS + komparasi + nominal + tab 🧮 Nominal Deviasi.
# v3.9.33 — AUDIT FIX WAVE (Task 48: deep audit 6 agent → 8 HIGH / 31 MED / ~54 LOW):
# (1) clone ⛶ basi ditutup saat re-render + gen-guard (toggle ✓ baris salah);
# (2) fn_9901 dedup baris duplikat lintas sheet/file + log per-sheet;
# (3) filter ⧩ Harga Nominal diperbaiki (mapping 'Harga Tampil');
# (4) font tema lazy-resolve (fallback tidak lagi terkunci sejak import);
# (5) _on_pipeline_done isolasi error per-view + pre-flight folder data;
# (6) H=1 kini resolve SO bulan lalu (key 0 → -1) + saldo-only H<=3;
# (7) Qty PO Menunggu campur satuan → jumlah terkonversi saja;
# (8) konversi_satuan first-match + in_selisih cache race + Nominal pending/busy/TOTAL pin;
# (9) Ctrl+C salin baris multi-select (semua tabel) + Salin Log + ☑ sync lintas tab;
# (10) kolom guard fn_3224/2205/4215 + key Sheets config dihubungkan + ffill kategori per-file;
# (11) README Cara Pakai rewrite + SETUP.bat cek errorlevel + MULAI.bat pythonw.
# v3.9.32 (user: 6 permintaan — "YA KERJAKAN SEMUA DAN PUSH TO GIT HUB"):
# (1) MULTI-SELECT SEMUA TABEL (user: "kenapa aku tidak bisa select ya
#     untuk semua data?"): semua tree selectmode browse → EXTENDED +
#     binding Ctrl+A pilih semua baris (rekursif utk tabel hierarki
#     pivot; Ctrl+Klik tambah/lepas, Shift+Klik rentang) — dulu semua
#     tabel hanya bisa seleksi BARIS TUNGGAL. Interaksi lama (double-click
#     detail, klik ✓, klik-kanan) tak berubah; clone Layar Penuh & popup
#     ikut (widgets.enable_multi_select).
# (2) POPUP DETAIL TAB PIVOT DIPERBESAR (user: "popup di tab pivot ada
#     deviasinya — terlalu kecil, besarkan lagi dan HAPUS tombol
#     perbesar popup pivot"): DetailsPopup kini ±90% layar adaptif
#     (sebelumnya 1100×540; clamp posisi ke layar; minsize tetap 800×320)
#     + tombol ⛶ Perbesar & item menu-nya DIHAPUS KHUSUS jalur pivot
#     (param show_maximize=False; jalur laporan/komparasi/follow-up tetap
#     punya tombol — popup mereka ikut membesar).
# (3) BARANG 42.17-ONLY TAMPIL DI DEVIASI GR/PCS (user: "BUMBU PASTA KUAH
#     hanya ada di 42.17, tidak muncul — apakah lookup cuma dari Deviasi
#     Weekly, tidak dua arah dari 42.17?"): akar = fn_4217 HARDCODE
#     Tanggal=1 → pasangan saldo-only (tanpa rekap SO/IN/out) tak pernah
#     masuk window analisa H±2 (H>3) + pivot_table membuang SATUAN NaN.
#     FIX: (a) baris ('2.SALDO AKHIR', t=1) pasangan TANPA baris window
#     selalu ikut mask + Sistem pasangan itu = saldo 42.17 (Deviasi =
#     0 − saldo — selisih nyata); (b) SATUAN pasangan tanpa rekap diisi
#     dari kolom 'Nama Satuan' file 42.17 (fallback; rekap tetap menang).
#     Pasangan ber-window TIDAK tersentuh (nilai tabel tak berubah).
# (4) FILTER KATEGORI 42.17 LEBIH AWAL (user: "filter data 42.17 pakai
#     kolom kategori barang [whitelist 5 kategori]"): fn_4217 membaca
#     kolom Kategori Barang sebagai kolom id SEBELUM melt (dulu kolom
#     kategori/satuan ter-melt jadi pseudo-baris resto → terbuang senyap)
#     + ffill header grup + whitelist config "KategoriBarang4217"
#     (default: 00.COST, 01.COST-PACKAGING V.2, 01. COST-PACKAGING-TIDAK
#     BOLEH, 10.FOOD [BUMBU|RM|WIP]-COM V.2 — 5 kategori produksi +
#     varian lama; prefix-match case/whitespace-insensitive; file tanpa
#     kolom → tanpa filter; hasil 0 baris → auto-bypass + peringatan).
#     Log '4217 kategori filter: N/M baris lolos'.
# (5) HARGA 41.09 (user: "harga dari file 4109 (41.09) folder 09.Harga
#     [alamat bisa diubah] — kolom harga = Nilai/Kuantitas Saldo Akhir"):
#     modul BARU fn_4109 (header 2 baris dideteksi per NAMA — bukan
#     posisi tetap; subtotal 'Total Nama Barang'/'Total Kategori Barang'
#     dibuang; kategori ffilled; Qty=0 → harga NaN guard; file contoh
#     user 4109.xlsx: AIR MINERAL 1.246,35/BOTOL, GULA 18,25/GR) →
#     audit_result['harga_map'] {barang: (harga, satuan)} GLOBAL +
#     audit_result['konversi_map'] (peta rasio v3.9.31).
# (6) MODE BARU '💰 Nominal (H)' tab 📋 Laporan Deviasi (user: "tab baru
#     Nominal = Harga × kuantitas deviasi, per barang + total"): baris
#     per pasangan (Nama Barang · Resto · Satuan · Harga · Qty Deviasi ·
#     Nominal; qty deviasi = 3.DEVIASI tanggal H — nilai kolom Deviasi
#     tab GR) + baris TOTAL (jumlah qty + nominal; style khusus) + chip
#     total di kartu Filter. HARGA DINORMALISASI ke satuan rekap via peta
#     rasio (harga41 × rasio(rekap)/rasio(41.09) — analisis data real:
#     176/187 match, 5 beda seperti MUTIARA BOBA KG-vs-GR; tanpa
#     harga/rasio → tampil berpenanda '*' & nominal '-', tak dihitung ke
#     total). H bersama (chip read-only + auto-refresh); urutan default
#     |Nominal| menurun; minus merah per-cell; sort parser Indonesia;
#     filter ⧩ + ⛶ + ⤢ + ◱ + ↔.
# v3.9.31 (user: "Kolom Kuantitas di Rincian PO atau file 3243 itu masih
# satuan besar bukan satuan kecil seperti di sheet barang masuk ... air
# mineral di rincian po pakai satuan karton dan sheet barang masuk botol
# ini jadi tidak match waktu cari deviasi murni karna PO belum update
# penerimaan sistem. Solusi: ambil konversi per satuan pada 2 file yaitu
# 32.24 di kolom Rasio Satuan dan Satuan ... dan file 4205 juga pakai
# kolom Rasio Satuan dan #Sat. Kirim" + konfirmasi "tampilkan nilai
# terkonversi" & fallback qty as-is berpenanda): PETA KONVERSI SATUAN
# {(barang, satuan): rasio} + {barang: satuan terkecil} dibangun DI
# MEMORI dari baris IN transaksi aktual (TANPA file master excel
# tambahan — selalu segar): fn_4205 + fn_3224 kini ikut membaca kolom
# 'Rasio Satuan' + '#Sat. Kirim'/'Satuan' + '#Sat. Terkecil' (resolusi
# defensive beda versi export) → dibakukan SATUAN DOK / RASIO SATUAN /
# SATUAN TERKECIL (kolom ekstra tak ikut pivot append1 — pola SOURCE IN
# v3.9.29) → append1 konversi_out (build_konversi_map; konflik rasio
# dihitung utk log) → KEDUA varian audit: qty PO Menunggu = Kuantitas ×
# rasio[(barang, Satuan PO)] → SATUAN TERKECIL — apple-to-apple dgn
# Selisih/Saldo (sisa -120 BOTOL vs PO 5 KARTON = match 120 BOTOL kini
# KELIHATAN; verifikasi data real 42.05: identitas Kuantiti Terima =
# #Qty Kirim × Rasio 4.591/4.591, 0 konflik rasio, rasio konsisten
# lintas resto → join key Nama Barang saja). Lookup gagal → qty PO
# as-is + penanda '*' di catatan (disetujui user); catatan berlabel
# satuan '(qty 120 BOTOL)'; aturan implisit (barang, satuan-PO ==
# satuan terkecil) → rasio 1 (70/152 barang real tanpa baris
# satuan==terkecil di 42.05); desc audit + hitungan 'tdk terkonversi'.
# Tab 🛒 Rincian PO TETAP tampilkan Kuantitas satuan PO asli (satuan
# dokumennya). Kompatibel: pemanggil tanpa peta → perilaku v3.9.30.
# v3.9.30 (user: "ya kerjakan semua dulu dan push to git hub" — konfirmasi
# atas analisis PO 'Menunggu diproses' 32.43: "PO sudah ada tapi penerimaan
# belum di-update di sistem → bisa jadi penyebab deviasi murni"): Rincian
# PO 32.43 kini dibaca SEKALIGUS TANPA filter KATEGORI (build_rincian_po
# semua_out — barang non-DEVIASI-master pun PO-nya ikut terbaca; query
# utama tab 🛒 tetap terfilter DEVIASI persis mirror M) → pasangan (resto
# dari Cabang PO '1370.MLGPAR'→'MLGPAR', barang) ber-Status Pesanan
# 'Menunggu diproses' (extract_po_pending, case-insensitive) diteruskan ke
# KEDUA varian audit (fn_audit._apply_po_menunggu — dipasang SETELAH engine
# VBA, pemanggil lama tanpa PO tak tersentuh): (1) kolom audit 'Qty PO
# Menunggu' (total qty PO menunggu pasangan — konstanta per pasangan);
# (2) catatan 'PO Menunggu: PO.xxx (qty 50) (+m)' di-append ke Detail &
# Catatan Audit HANYA baris DEVIASI MURNI pasangan itu (maks 2 nomor +
# hitungan sisa) — deviasi murni EXPLAINABLE (akan resolve saat PO
# diproses jadi RI) vs perlu audit fisik; (3) KPI 'dev_murni_po'. UI tab
# Rekap Selisih IN: KOLOM BARU 'PO Menunggu' (setelah Saldo; filterable/
# sortable) + KPI chip 'DEV MURNI · PO MENUNGGU' (amber) + opsi kolom
# export 'PO Menunggu' (numerik). PO menunggu = keadaan TERKINI (bukan
# transaksi bertanggal) → tidak difilter varian bulan.
# v3.9.29 (user: "nama barang + resto yang berasal dari 42.05 harusnya
# kategori internal. dari 32.24 eksternal dan 9901 juga eksternal ... aku
# mau ganti" + konfirmasi: campuran→'Campuran'; tanpa IN→kosong; MENGGANTI
# nilai source kiriman + "perbaiki animasi scroll seperti tidak smooth dan
# patah patah" + "hapus kolom kategori di tab deviasi gr dan pcs karna
# sudah ada filter di atasnya"): (1) SOURCE KIRIMAN kini DITURUNKAN per
# pasangan (Nama Barang × NAMA RESTO) dari SUMBER IN AKTUAL — query_in
# men-tag SEMUA baris IN dgn 'SOURCE IN' (dulu hanya detail); append1
# LANGKAH 5b _source_kiriman_per_pair: hanya 42.05/42.05-Lalu → 'Internal',
# hanya 32.24(-Lalu)/99.01 → 'Eksternal', campuran → 'Campuran', pasangan
# tanpa dokumen IN → kosong (None — mirror kolom Z 'Kiriman' sheet terhide
# 'Data Base Cek Deviasi' workbook referensi; verifikasi data referensi:
# IT.=Internal 3.682 baris / RI.=Eksternal 3.377 baris 100% konsisten, 985
# pasangan: 687 Internal / 273 Eksternal / 25 campuran). Merge di frame
# LEBAR → nilai konstan per pasangan terbawa ke format long; kolom master
# DBS Kategori 'SOURCE KIRIMAN' TIDAK diambil lagi (master tetap suplai
# KATEGORI + AKTIF/NON) → filter combobox pivot/popup/export kini
# Internal/Eksternal/Campuran. (2) SCROLL HALUS: enable_smooth_wheel BARU
# (dipasang enable_col_resize = semua tabel + clone ⛶ + popup) — 1 baris
# per notch (default Tk 3 baris = lompatan patah-patah) + akumulator delta
# pecahan utk trackpad/roda resolusi tinggi + 'break' mematikan binding
# kelas (tanpa dobel); CellColorOverlay (Tk 8.6) LABEL POOL (reuse label,
# bukan destroy/create = pop-in telat 1 frame) + reposisi SINKRON di
# _wrap_scroll saat frac berubah (label tidak 'melayang' di baris salah).
# v3.9.28 (user: "push to git hub dan perbaiki stock seharusnya dan hitung
# manual"): AKAR BUG BARU DITEMUKAN & DIFIKS — file .xlsb dibaca engine
# pyxlsb menghasilkan sel TANGGAL sebagai SERIAL MENTAH (46290 = 2026-09-25);
# pd.to_datetime lama membacanya sbg NANODETIK-EPOCH → SEMUA transaksi jatuh
# ke Tanggal=1 → In_H = 0 utk H>1 → "Stok Seharusnya" (W = SO(H-1)+IN_H−
# KIRIMAN_H−PENJUALAN_H) kelebihan potong IN & rasio |H−W|/|W| meledak →
# flag "Hitung Manual" PALSU (reproduksi: sheet '4  42 05' workbook user —
# 4.591 baris serial → 100% hari 1 pra-fix). FIX: helpers.to_datetime_robust
# (BARU) — nilai numeric dlm rentang serial Excel wajar (20000..80000) di-
# konversi via epoch 1899-12-30 (pecahan waktu ikut); date_to_day dibangun
# di atasnya (dipakai 42.05/32.24/22.05/42.15/9901); '#Tgl/Jam Pembuatan IT'
# (fn_4205 + queries 3224/3224-lalu) & kolom tanggal Rincian PO ikut robust.
# VERIFIKASI: pipeline mock 464.205 baris IDENTIK pra-fix (0 baris beda —
# file .xlsx dgn tanggal datetime tak tersentuh); .xlsb user via fn_buka_sheet
# → hari 1..26 tersebar benar (dulu 100% hari 1); fn_4205 dgn mock SERIAL →
# hari 25/30/27 + Tgl/Jam 24 Sep 18:00 benar; parity sheet DEVIASI GR H=25
# (mock + 32.24 eksternal): Hitung Manual program 3 = sheet 3 (overlap 3/3),
# Stok Seharusnya 794→12/1.405 (11 = dokumen ADA di raw 42.05 tapi TIDAK di
# pivot 'Barang Masuk' sheet — inkonsistensi internal workbook; 1 = rekap SO
# vs pivot 'SO BULAN INI' beda) — rumus program = rumus sheet (rekomputasi
# rantai LET dari nilai sheet sendiri: 0 mismatch).
# v3.9.27 (user: "pada rekap selisih in bisa mode hitung bulan lalu dan
# hanya hitung bulan ini. Tapi default hitung bulan ini aja" + "kondisi
# beda tanggal kok menghasilkan data kosong semua? cek file 01.1 CEK
# STOCK V2.xlsb bagian sheet Data Base Cek Deviasi KOLOM Y ... cek semua
# logika nya dan bandingkan dengan yang ada di program"):
# (1) MODE HITUNG tab 📤 Rekap Selisih IN — SegmentBar "MODE HITUNG":
#     "📅 Bulan Ini" (DEFAULT; audit varian bulan berjalan saja — baris
#     Tanggal negatif dibuang sebelum engine, mirror sheet
#     LAPORAN_DEVIASI tgl 1..31; rentang 1..31) | "📆 Lalu + Ini"
#     (audit varian penuh incl. bulan lalu; rentang -31..31). Kedua
#     varian dihitung pipeline SEKALI (audit_result + kunci
#     df_bulan_ini/kpi_bulan_ini/desc_bulan_ini); KPI chips + Saldo +
#     Hasil Audit ikut varian; ketik tanggal negatif → auto pindah
#     Lalu+Ini; Reset & data baru → default Bulan Ini.
# (2) CEK tab Deviasi GR/PCS DI-PORT ULANG PERSIS formula LET sheet
#     terhide 'Data Base Cek Deviasi' kolom Y (LET KondisiKosong/
#     Naikturun/HitungManual/TurunDrastis/KondisiACR; simulasi 2.120
#     baris = label sheet 128/129 eksak): kondisi 2 "Beda Tanggal"
#     J = KIRIMAN KELUAR (8.BARANG KELUAR; dari 9.ACR — bug port
#     pertama; bukti MLGPAR/ADONAN GORENG MEKAR sheet='Beda Tanggal',
#     app lama=''), aturan SO-stale v3.9.22 DIHAPUS (men-flag pasangan
#     ber-SO_H=0 — 'data kosong' — hingga mendominasi), kondisi 3
#     "Hitung Manual" stok = W sheet = SO(H-1)+IN−KIRIMAN−PENJUALAN
#     (dulu sistem+IN−ACR−BK → 266 flag palsu), Stok Seharusnya = W
#     sheet (dulu SO(H-1)−ACR; 794/1.405 baris beda). Gate sheet
#     IF(V="","",…) (Total ACR=0 → CEK kosong 47% baris + kaskade
#     #N/A tanggal di luar cakupan pivot → 'data kosong semua') TIDAK
#     direplikasi — app mengevaluasi kondisi apa adanya (gejala yang
#     user pertanyakan = mekanisme tsb; terdokumentasi docstring
#     deviasi_view).
# v3.9.26 (user: "potensi flip flop itu harusnya yang selisih nya
# dikit aja"): ARAH LABEL ANALISA 'Potensi Flip Flop' DIBALIK —
# audit 41-a (logika hanya di 2 titik komparasi_deviasi_view) +
# 41-b data real (87,9% pasangan flip = Parsial; aturan lama
# melabeli flip miring/noise [DEV 0,1 → GR −780] sbg 'Potensi Flip
# Flop' sedang cermin sejati [−9.525 → +9.551, selisih 26] cuma
# 'Berubah Arah'). DEFINISI BARU: pasangan flip (tanda DEV
# berlawanan) dgn SELISIH MAGNITUDO KECIL (disparitas <
# FFLOP_DISP_MAX 40% — Kategori Sempurna/Dominan; nilai bercermin ±,
# mis. −50 → +55: deviasi sama besarnya cuma pindah sisi → rawan
# bolak-balik) = 'Potensi Flip Flop'; disparitas ≥ 40% (Parsial —
# sisi dominan jauh lebih besar, mis. −100 → +10: deviasi nyaris
# hilang/membesar, arah benar-benar berganti) = 'Berubah Arah'.
# SATU konstanta FFLOP_DISP_MAX 0.40 utk TABEL TOP SELISIH
# (_top_aggregate) & PERUBAHAN ARAH (_render_flip + batas Kategori
# flip — FFLOP ⟺ Sempurna/Dominan, ARAH ⟺ Parsial; batas 0.40
# PERSIS mengikuti Kategori: strictly <). Prioritas np.select utuh
# (flip > Stabil); tanda sama tidak pernah FFLOP; label string,
# warna tag, filter, sort, export TIDAK berubah.
# v3.9.25 (user: "POP UP DI tab deviasi gr dan deviasi pcs perbesar
# lagi dan tambah kolom nomor po dan COM"): popup ringkas Deviasi GR/PCS
# (double-click baris) DIPERBESAR 880×480 → 1180×640 (minsize 820×340;
# judul wraplength 1020) + DUA kolom baru:
# (1) "Nomor PO" — nomor pesanan pembelian (PO......) baris 4.IN per
#     tanggal, split koma → dedup → urut → gabung (pola kolom Nomor
#     v3.9.22; IT. pemindahan biasanya tanpa PO → kosong);
# (2) "COM" — pemakaian harian per tanggal, formula PERSIS baris
#     6.PEMAKAIAN (COM) tab Pivot / 🚨 Anomali COM:
#         com(t) = so_prev(t) + IN(t) − BK(t) − SO(t)
#     _compute_com_series (deviasi_popup) = PORT laporan_deviasi_view.
#     _compute_com_matrix: kolom tanggal GLOBAL (union 4 JENIS — SALDO
#     AWAL/1.SO/4.IN/8.BARANG KELUAR — SEMUA pasangan di frame, persis
#     col_keys laporan; pasangan tanpa baris SO di kolom global t−1
#     dibaca 0); tanggal 1 → base SALDO AWAL pasangan bila ada (audit
#     fix v3.9.5, dibaca TANPA fill), fallback so_prev; parity 48/48
#     nilai vs matrix Anomali COM (diverifikasi test §35 langsung vs
#     matrix). Tanggal di luar kolom global (mis. hanya 2.SALDO AKHIR)
#     → COM kosong. Dihitung DALAM grup satuan yang diklik (FIX 35-b).
#     COM minus ikut merah PER CELL (Tk 9; fallback Tk 8 tag baris).
# v3.9.24 (user: "jika saat ini bulan oktober maka 1 periode nya mulai
# dari 26 september - 25 oktober nah untuk cek RI balancing berarti
# dengan NO. PO yang bukan bulan september dan oktober … AIR MINERAL
# punya resto TGRGEL transaksi tanggal 1 oktober ada RI RI.2026.10.10354
# dengan PO PO.2026.08.00571"):
# DEFINISI RI BALANCING DIPERBAIKI — dari "bulan Nomor RI ≠ bulan
# Nomor PO" (v3.9.19-23) menjadi PERIODE BISNIS 26→25: satu periode =
# tgl 26 bulan lalu s/d tgl 25 bulan ini (mencakup DUA bulan kalender).
# Dokumen RI tgl 1-25 → PO periodenya {bulan-1, bulan}; tgl 26-31 →
# {bulan, bulan+1} (wrap tahun Des↔Jan; tanggal bulan-lalu negatif
# dibaca absolut). Balancing = Nomor PO dari periode DI LUAR dua bulan
# itu — contoh user: RI 1 Okt ↔ PO Agu → balancing; RI 1 Okt ↔ PO Sep
# → BUKAN balancing (v3.9.19-23 SALAH FLAG kasus ini — PO bulan
# sebelumnya satu periode dgn RI-nya). Satu logika doc_codes._ri_
# balancing(nomor, po, tanggal) dipakai CEK kolom utama Deviasi +
# popup Rincian IN + Catatan Audit B1; tanpa tanggal valid (NaN/
# invalid) → fallback aturan lama bulan≠bulan (konservatif).
# v3.9.23 (user: "kerjakan poin 6 dan kerjakan semua poin B"):
# (1) POIN 6 — CEK "RI Balancing" DI KOLOM CEK UTAMA tab Deviasi GR & PCS:
#     pasangan barang×resto yang punya ≥1 dokumen IN dgn periode Nomor RI
#     ≠ periode Nomor PO (tanggal dokumen ≤ H) kini TERFLAG langsung di
#     tabel utama — dulu hanya terlihat di popup Rincian IN (harus buka
#     baris per baris). Prioritas: Promix 04 → RI Balancing → kondisi
#     pola numerik (Kosong/Tanggal/Manual/Drastis/ACR) — anomali
#     struktural dokumen (faktual) di atas heuristik pola; helper
#     diangkat ke modul bersama doc_codes.py (tidak diduplikasi).
# (2) SEMUA POIN B — CATATAN AUDIT OTOMATIS tab Rekap Selisih IN: kolom
#     Catatan Audit diperkaya catatan app per baris (di-append ke catatan
#     engine VBA, dipisah " | " — isi VBA tidak berubah): B1 RI
#     Balancing (nomor dokumen + bulan beda), B2 Nomor Dobel (input
#     ganda/sheet kembar), B3 Selisih IN ≠ 0 (arah & besar perbedaan),
#     B4 BM 0 padahal IN > 0 (input rekap belum diisi). Ikut ke 💾 Export.
# v3.9.22 — 7 permintaan user + deep audit semua perhitungan:
# (1) PER-CELL WARNA DI SEMUA VERSI Tk (user: "Saat ini disemua tab
#     warna masih tidak per cell tapi per row. coba cari alternatif
#     lain"): Tk 8.6 (Python standar Windows) tidak punya API tag cell
#     → ALTERNATIF overlay tk.Label per sel (CellColorOverlay,
#     widgets.py — virtual, event forwarding, double-click manual,
#     merge 2 tag; clone ⛶ & hierarki pivot didukung).
# (2) ANALISA KOMPARASI TUNGGAL (user: "hapus tab liga deviasi" +
#     "hapus arah minoritas" + "dead code nya juga hapus"): bagian
#     Minoritas & Liga dihapus penuh — tersisa Top & Flip.
# (3) CEK "Beda Tanggal" SO-STAEL (user: "Dikolom CEK analisa Beda
#     tanggal kok tidak ada ya"): pasangan dgn tanggal SO nonzero
#     terakhir < H terflag (belum SO tanggal analisa); prioritas
#     Promix 04 tetap pertama.
# (4) POPUP + KOLOM NOMOR (user: "Pop up di tab Deviasi GR dan PCS ada
#     Nomor nya juga Misal IT...... atau RI......"): nomor dokumen IN
#     per tanggal (dedup+urut+koma).
# (5) TANGGAL H DINAMIS (user: "Tanggal harusnya tanggal 26 bukan dari
#     tanggal 25"): H = tanggal SO nonzero terakhir saat data dimuat
#     (fallback 26; reset di ✕ Reset Filter; minggu komparasi 15..31 →
#     WEEK 4 — dulu 26..31 → "WEEK 5" tak pernah ada di file).
# (6) REKAP SELISIH IN default KATEGORI = Deviasi (user: "Rekap selisih
#     IN Default Kategori Deviasi") — di load & reset, tetap fleksibel.
# (7) DEEP AUDIT (user: "deep audit semua perhitungan apakah sudah
#     benar dan sesuai dan valid?"): BUG append1 pivot_table(dropna=
#     False) KOMBINASI KARTESIAN pasangan×tanggal (baris fantom) →
#     groupby+pivot (data real 768.000 → 527.528 baris); JENIS
#     case-drift dinormalisasi; export None → literal 'None' dibersihkan.
# v3.9.21 — 4 permintaan user:
# (1) AMBANG ACR to BOM (user: "di bagian ACR to BOM itu harusnya ada
#     threshold > 80% absolute dan aku bisa atur"): CEK kondisi ke-5 kini
#     |Deviasi| > (ambang/100) × Total ACR — dulu kaku > 100% × Total
#     ACR. Ambang default 80, spinbox "AMBANG ACR to BOM" di kartu Filter
#     KEDUA tab Deviasi GR & PCS (sinkron via SharedACRThreshold — pola
#     TANGGAL H); ubah ambang → pivot cache di-clear + recompute live;
#     nilai bertahan lintas sesi (settings.json, atomic write; file
#     hilang/korup → default 80 senyap).
# (2) PROMIX 04 PER-TANGGAL (user: "pada bagian CEK ada muncul nilai
#     Promix 04 di filter tapi kenapa data nya tidak ada?"): sumber SO
#     kini diresolve PER (pasangan × tanggal) atas baris rekap ber-NILAI
#     NON-NOL (append1 LANGKAH 9 merge per (pasangan, Tanggal); 'input
#     so harian' menang atas promix pada tanggal sama — hitungan manual;
#     baris template bernilai 0/NaN & sumber whitespace-only tidak
#     menentukan). deviasi_view membaca sumber baris 1.SO TANGGAL H —
#     label "Promix 04" muncul HANYA bila SO tanggal analisa BENAR
#     bersumber promix. Menggantikan resolusi pair-level "tanggal
#     tertinggi" yang rapuh: v3.9.19 bisa melabel SEMUA pasangan campuran
#     Promix (tie urutan baris — persis phantom yang user lihat);
#     v3.9.20 swing kebalikan (tak pernah Promix meski SO tanggal H
#     memang turunan promix — data real 01.1 CEK STOCK V2: 12 pasangan
#     promix di tgl 25 kini terlabel benar, 0 phantom).
# (3) TIDAK BERTABRAKAN dgn CEK lain (user: "Promix 04 bakal bertabrakan
#     gak logika nya dengan analisa CEK yang lain?"): prioritas tetap —
#     Promix 04 kondisi PERTAMA (SO sistem-turunan → pola naik/turun SO
#     tak bermakna); dgn resolusi per-tanggal label jadi AKURAT sehingga
#     pasangan so-harian dievaluasi CEK normal sepenuhnya.
# (4) MINUS PER-CELL LAPORAN DEVIASI (user: "nilai minus juga diberi
#     warna merah pada cell aja di tab laporan deviasi"): Anomali COM —
#     Median & Selisih vs Median kini ikut merah per-cell (dulu hanya
#     COM); Liga Deviasi — Rate minus ikut merah (⟺ DEV minus).
# v3.9.20 — DEEP AUDIT & FIX (5 agen audit + 5 agen fix): 1 BUG + 15 RISK diperbaiki + penuntasan "semua filter = data yang ada" (komparasi reset/popup · deviasi satuan/chrono/source · rincian NA/float/NaT/periode · pivot/FU/export · pipeline LANGKAH 9/sheet lalu/fn_4205)
# v3.9.20 — DEEP AUDIT & FIX (gelombang audit 34-a..34-e + fix 35-a..35-d,
# 25 perbaikan; 1 BUG + 15 RISK + 9 hardening/NIT):
# (1) KOMPARASI (35-a/audit 34-a): reset filter 4 tabel analisa (Top/Flip/
#     Minoritas/Liga) di SEMUA jalur reset tabel utama (load_data /
#     _load_paths / _close_file / ✕ Reset Filter — dulu filter basi
#     senyap → 0 baris di file baru); nilai popup filter tabel utama ⚖
#     + Arah Minoritas + Liga Deviasi kini BARIS YANG TAMPIL (param
#     fmt_fn di _filtered_analisa_series — penuntasan "berlaku untuk
#     semua filter"); 4 entri format kolom mati Risk/Bench dibersihkan.
# (2) DEVIASI + POPUP (35-b/audit 34-b): _hl_cells diinisialisasi di
#     __init__ (sort/reapply tag sebelum render pertama tidak lagi
#     AttributeError di Tk 9); popup ringkas memfilter SATUAN — angka
#     GR/PCS = BARIS YANG DIKLIK (dulu menjumlahkan lintas satuan);
#     _chrono_key float-safe (urutan 25•..31• benar utk Tanggal
#     float64); _so_source_lookup keep-LAST sort-Tanggal (preferensi
#     append1 LANGKAH 9 — baris berjalan menang); _compute_cek (kode
#     mati) dihapus penuh.
# (3) RINCIAN PO + RINCIAN IN (35-c1/audit 34-c+34-e): BUG clone ⛶
#     InSelisihView kini reapply tag neg per-cell (on_render_done —
#     dulu minus kehilangan warna di Layar Penuh); _resto_name pd.NA-
#     safe + float integral (1370.0 → "1370", dulu "0"); _fmt_date/
#     _fmt_datetime NaT-safe (dulu ValueError → tab mati); load_data
#     reset combo Cabang/Status (dulu filter basi → 0 baris senyap);
#     RI Balancing membandingkan PERIODE (tahun, bulan) dgn bulan
#     1-2 digit numerik — lintas-tahun-same-month kini terflag;
#     literal "None"/"nan"/"NaT" dibuang dari daftar nilai popup.
# (4) PIVOT + FOLLOWUP + EXPORT (35-c2/audit 34-e): popup Nama Barang
#     pivot = barang yang TAMPIL (RESTO mode Tanggal + SOURCE +
#     KATEGORI + rentang Tanggal + ☑ sembunyikan-baris-kosong; filter
#     sendiri dikecualikan); popup kolom FollowUp = baris tampil; F401
#     C_TEXT_MUTED dibersihkan; merah negatif pivot #CC0000 → #dc2626
#     (seragam 11 view); export sheet "Rincian PO" + kolom Nama Resto
#     (import _resto_name — tanpa duplikasi helper).
# (5) PIPELINE (35-d/audit 34-d): append1 LANGKAH 9 tie-break
#     DETERMINISTIK (mergesort + kunci sekunder bentuk-string SOURCE
#     DATA — tie → "input so harian" menang, konservatif utk CEK
#     Promix 04) + na_position="first" (NA-Tanggal tak pernah menang)
#     + SOURCE DATA di-strip (NA-safe); resolusi sheet folder bulan-
#     lalu: key dedikasi Sheets["Pemindahan4205Lalu"] + fallback
#     prefiks modul "#42.05"/"#32.24" (sheet lalu beda nama ≠ lagi 0
#     baris senyap — 32.24 & 42.05 konsisten); fn_4205 mode "lalu"
#     filter baris resto SEBELUM max_t (mirror persis fn_3224 — NA-
#     resto tak lagi menggeser jendela 5 hari).
# v3.9.19 — KOLOM ANALISA + HAPUS RISIKO/BENCHMARK + DEFAULT KATEGORI + NAMA RESTO PO + FILTER DATA-ADA + PROMIX 04 + 9.ACR + RI BALANCING
# v3.9.19 — 8 permintaan user:
# (1) KOLOM ANALISA (user: "tambah kolom baru untuk keterangan kenaikan
#     tertinggi, penurunan tertinggi, stabil, berubah arah, potensi
#     flip flop pada laporan deviasi tab TOP and FLIP. 1 kolom aja"):
#     bagian 📊 Top & Flip mode 📈 Analisa (tab 📋 Laporan Deviasi) —
#     tabel Top Selisih & Perubahan Arah kini berkolom ANALISA:
#     Kenaikan Tertinggi · Penurunan Tertinggi · Stabil · Berubah Arah
#     · Potensi Flip Flop (tanda berlawanan + disparitas ambang 40%
#     sama dgn Kategori flip; warna per-cell).
# (2) HAPUS BAGIAN (user: "hapus tab resiko flip dan bencmark"):
#     baris BAGIAN kini 3 bagian (Top & Flip · Arah Minoritas · Liga
#     Deviasi) — render/UI/metode ⚡ Risiko Flip & 💰 Benchmark
#     dihapus penuh.
# (3) DEFAULT KATEGORI (user: "secara default kategori terfilter ke
#     kategori Deviasi"): combobox KATEGORI tab Deviasi GR/PCS default
#     "Deviasi" (case-insensitive; fallback "Semua") saat load data &
#     ✕ Reset Filter.
# (4) NAMA RESTO DI RINCIAN PO (user: "tambahkan kolom nama resto di
#     rincian PO"): kolom baru di baris induk — dari Cabang PO
#     ("1370.MLGPAR" → "MLGPAR"), ikut filter header ⧩.
# (5) FILTER = DATA YANG ADA (user: "isi filter harus menampilkan data
#     yang ada aja bukan termasuk data yang tidak ada — berlaku untuk
#     semua filter"): daftar nilai filter header dihitung dari baris
#     yang TAMPIL (mode Satuan + KATEGORI + filter kolom lain — kolom
#     sendiri dikecualikan; perilaku AutoFilter Excel) di tab Deviasi
#     GR/PCS, Rincian PO, Rekap Selisih IN (juga rentang tanggal +
#     hanya-selisih), Anomali COM, dan tabel Top/Flip komparasi.
# (6) CEK "Promix 04" (user: "jika SO nya bersumber tanpa input so
#     harian maka tampilkan Promix 04"): SOURCE DATA REKAP MENTAH
#     JENIS SO ("input so harian" / "input promix 04 dine in" /
#     "take away") dibawa append1 per pasangan; CEK kondisi ke-0
#     (prioritas pertama — pola CEK lain tak bermakna utk SO turunan
#     sistem): bukan "input so harian" → "Promix 04".
# (7) ISTILAH 9.OUT → 9.ACR (user: "ganti istilah 9.OUT menjadi
#     9.ACR"): JENIS penjualan 22.05 kini "9.ACR" (rename_map append1,
#     METRICS pivot, deviasi/komparasi/tests) — data mentah tak berubah.
# (8) CEK "RI Balancing" (user: "jika bulan PO dan bulan RI tidak sama
#     ... kasih aja keterangannya RI Balancing"): popup Rincian IN
#     (tab 📤) berkolom CEK — dokumen RI.2026.10.10354 vs
#     PO.2026.08.00571 (struktur PREFIKS.TAHUN.BULAN.NOMOR): bulan
#     beda → "RI Balancing" (amber per-cell).
# v3.9.18 — FOKUS RESTO 1. DEVIASI WEEKLY + POPUP RINGKAS + KOLOM + HIGHLIGHT (tab Deviasi GR/PCS)
# v3.9.18 — 5 permintaan user utk tab 📦 Deviasi GR & 🧩 Deviasi PCS:
# (1) FOKUS RESTO (user: "resto yang dianalisa hanya berfokus pada
#     resto yang ada di folder 1. DEVIASI WEEKLY aja jangan semua"):
#     pivot hanya memuat pasangan (barang × resto) yang RESTOnya punya
#     data rekap berjalan — JENIS 1.SO / 5.BARANG MASUK dgn Tanggal
#     POSITIF (= sheet '1  DEVIASI WEEKLY' folder RekapBerjalan; rekap
#     bulan lalu bernomor NEGATIF & berasal dari folder lain — tidak
#     ikut menentukan scope). Resto yang hanya ada di sumber app
#     (32.24/42.05/9901/22.05/42.15) dikeluarkan — barisnya dulu
#     menampilkan Deviasi = 0 − Sistem = minus palsu.
# (2) LOOKUP BARANG DUA ARAH (user: "look up nama barang ini pakai dua
#     arah ... tidak hanya barang di folder deviasi weekly aja tapi
#     juga sebaliknya"): barang TIDAK difilter — utk resto rekap,
#     barang ber-SO rekap MAUPUN barang yang HANYA ada di data app
#     (IN/OUT/SALDO AKHIR saja, SO = 0) keduanya tampil.
# (3) POPUP RINGKAS (user: "pop up di deviasi GR ataupun PCS hanya
#     tampilkan: nama barang, nama resto, nilai saldo akhir, nilai SO,
#     nilai IN, nilai deviasi"): double-click kini membuka popup
#     ringkas BARU (src/ui/deviasi_popup.py — judul 'Nama Barang —
#     Nama Resto (satuan)', tabel per Tanggal hanya Tanggal · Saldo
#     Akhir · SO · IN · Deviasi; '25•' = bulan lalu; baris H latar
#     lembut; minus merah per-cell + fallback Tk 8). Popup source
#     rows lama (JENIS/Nomor/Nomor PO/Tgl-Jam/KATEGORI/SOURCE) TIDAK
#     lagi terbuka dari tab ini — tetap dipakai tab Pivot/Laporan.
# (4) KOLOM DIHAPUS (user: "tab deviasi GR dan PCS hapus kolom: max
#     dev, acr, total acr"): kolom Max Deviasi / ACR / Total ACR
#     dihapus dari TAMPILAN GR & PCS — hitungan internal TETAP persis
#     v3.9.6 (CEK kondisi ke-5 'ACR to BOM' · Dev to BOM% · Stok
#     Seharusnya · snapshot loss_bom Follow Up tetap benar).
# (5) HIGHLIGHT (user: "highlight kolom deviasi dan kolom SO H"):
#     latar lembut #fef3c7 di SEMUA sel kolom Deviasi & SO_H via tag
#     cell (Tk 9 — terukur pixel: bg cell-tag menang atas bg
#     evenrow/oddrow; fg minus merah tetap hidup di atasnya; dipasang
#     ulang setelah sort/filter/clone). Fallback Tk 8: tanpa tint
#     kolom. Legenda + chip 'kolom Deviasi/SO_H'.
# v3.9.17 — (1) SUMBER IN BARU (permintaan user: "tambahkan juga di
# alamat C:\KERJA\1. RESTO\9.NEW QUERY\4.1 4205 Bulan Lalu — ini
# sebagai penambah IN untuk periode 25-31 bulan lalu sama seperti 32.24
# bulanlalu"): folder baru config Pemindahan4205Lalu dibaca
# fn_4205(mode="lalu") — MIRROR PERSIS fn_3224 "lalu": 5 hari terakhir
# file bulan lalu (Tanggal >= maxT-4) + Tanggal dinegasikan (hari
# negatif = bulan lalu) → masuk query_in sebagai sumber IN tag
# "42.05 (Bulan Lalu)" + Qty SJ audit (Kiriman HO / export) + popup
# Rincian IN (grup tabel & chip teal). Folder kosong/tidak ada → 0 baris
# senyap (tidak wajib ada tiap bulan). (2) FOLLOW UP MINUS PER-CELL:
# tab ☑ Follow Up kini mewarnai HANYA sel bernilai minus (semua kolom
# numerik — Tk 9 `tag cell`; fallback Tk 8 tag baris, konsisten view
# lain sejak v3.9.2) — dulu tab ini TIDAK punya jalur per-cell: satu
# Deviasi minus mewarnai SELURUH baris + tag 'negative' (menang
# pertama) menimpa warna status resolved/pending; sort & clone ⛶
# memasang ulang tag (pola FIX B-03/B-12).
# v3.9.16 — TOP SELISIH: ABSOLUT + MEDIAN MULTI-FILE (permintaan user,
# khusus mode 📈 Analisa di tab 📋 Laporan Deviasi — tabel utama ⚖ &
# bagian analisa lain TIDAK berubah):
# (1) ABSOLUT: Selisih = |GR Saat Ini| − |DEV Lalu| (kedua nilai
#     diabsolutkan DULU — pembalikan tanda −50 → +30 tidak lagi
#     menggembungkan selisih: dulu 80 kini 20); kolom DEV Lalu / GR
#     Saat Ini tetap NILAI ASLI; Status MATCH/SELISIH (khusus tabel
#     Top Selisih) ikut toleransi Selisih absolut.
# (2) MEDIAN MULTI-FILE: file deviasi >1 → nilai Lalu per pasangan
#     (resto×bahan×minggu sama) = MEDIAN antar-file — SATU baris per
#     pasangan (bukan satu baris per file); yang ditampilkan nilai
#     median saja; Periode 'Median n file · Minggu' (≥2 file) /
#     'BULAN · Minggu' (1 file); kolom Periode kini kolom NYATA.
# v3.9.15 — GELOMBANG 1 (adopsi rumus repo Inventory-Control user; 4
# analisa baru sebagai BAGIAN di mode 📈 Analisa — baris "BAGIAN"
# SegmentBar: Top & Flip · Risiko Flip · Arah Minoritas · Liga Deviasi ·
# Benchmark; hanya bagian AKTIF yang dirender — pola malas v3.9.14,
# komputasi VEKTOR penuh):
# (1) ⚡ RISIKO FLIP PER BAHAN: skor = min(100, 30×Sempurna + 10×Flip),
#     Level TINGGI/SEDANG/RENDAH; klik-2× → popup resto kontributor.
# (2) 🧭 ARAH MINORITAS PER BAHAN: resto yang arah DEV-nya melawan
#     mayoritas (mayoritas ketat) — kandidat salah-input; klik-2× →
#     popup resto minoritas.
# (3) 🏆 LIGA DEVIASI-RATE PER BAHAN: rate = |DEV|/|BOM| per resto;
#     baseline median+MAD → robust-z = (rate−median)/(1,4826×MAD);
#     guard ≥5 resto ber-BOM & MAD>0; DEV 0 ikut populasi tak diranking.
# (4) 💰 BENCHMARK OPPORTUNITY: per resto (kelompok = 3 huruf awal kode
#     resto) loss = Σ|DEV<0|; opportunity = max(0, loss − median
#     kelompok) + total.
# Analisa per-periode (2/3/4) = BULAN TERBARU + SATU minggu snapshot
# (minggu yang memuat H — minggu file kumulatif: menjumlah lintas minggu
# = menghitung ganda).
# v3.9.14 (permintaan user: "tab analisa kenapa lemot sekali" deep audit
# performa + "week di tab analisa harusnya menyesuaikan kolom H — jika 7
# berarti week 1" + "ganti istilah app menjadi Saat ini dan File menjadi
# Lalu") — SEMUA di komparasi_deviasi_view.py:
# (1) PERF: analisa dirender MALAS (hanya saat mode 📈 aktif — dulu ikut
#     dirender walau tersembunyi: ±4,8 dtk freeze PER refresh di file
#     40rb baris); flip VEKTOR (sort+shift — dulu groupby+sort per grup
#     4,7 dtk → ±50ms, hasil identik); nilai app per baris via MERGE
#     vektor (dulu loop Series.get 2,9 dtk → ±60ms; terverifikasi
#     identik); Top Selisih tanpa iterrows.
# (2) MINGGU: Top Selisih & Perubahan Arah difilter minggu yang MEMUAT
#     H (H=7 → WEEK 1) — konsisten tabel utama.
# (3) ISTILAH: kolom *File → *Lalu, *App → *Saat Ini; status 'TIDAK ADA
#     DI DATA APP' → 'TIDAK ADA DI DATA SAAT INI'.
# v3.9.13 (6 permintaan user + adopsi rumus repo Inventory-Control user):
# (1) FILTER "HASIL SEARCH = PILIHAN": Enter di popup filter header
#     (semua tab) menjadikan HASIL PENCARIAN sebagai seleksi — 0 hasil =
#     0 baris (perilaku Excel) + operator teks (Mengandung/Diawali/
#     Diakhiri/Tidak mengandung) + tombol ↔ Balik (invert). State
#     seleksi EKSAK (nilai >3000 non-materialized ikut terhitung);
#     uncheck-semua kini 0 baris (dulu tampil semua).
# (2) FILTER KATEGORI di tab 📦 Deviasi GR & 🧩 Deviasi PCS: kolom
#     KATEGORI (data DBS sudah ada di pipeline) + combobox KATEGORI di
#     kartu Filter (post-pivot — SharedPivotCache tetap 1× GR+PCS).
# (3) PATH FILE DEVIASI tersimpan & BISA DIUBAH: entry editable
#     (multi-file dipisah ";") + 📂 multi-select + ↻; komparasi_last.json
#     {"paths": [...]} + AUTO-LOAD file terakhir saat tab terlihat.
#     FIX BUG v3.9.10: .with_suffix pada str → json TIDAK PERNAH tersimpan
#     sejak v3.9.10 (path file deviasi "tidak pernah teringat").
# (4) KOLOM LAPORAN DEVIASI (permintaan "hapus kolom H, minggu juga
#     hapus, Dev to bom harusnya persen"): kolom Minggu & H DIHAPUS dari
#     tabel (16→14; data internal tetap utk filter minggu/join/popup);
#     DEV App kini %TO BOM — App = DEV·App / |BOM·App| (persen — dulu
#     kuantitas; konsisten %TO BOM File & Dev to BOM% tab Deviasi).
# (5) MODE 📈 ANALISA (adopsi rumus repo Inventory-Control user):
#     Top Selisih (peringkat |GR App − DEV File| tertinggi, Top-N) +
#     PERUBAHAN ARAH ("flip": bulan berurutan MINGGU SAMA dengan tanda
#     DEV berlawanan — minus bulan lalu → surplus sekarang; Disparitas
#     = |P1+P2|/max(|P1|,|P2|): Sempurna <10% / Dominan 10–40% / Parsial
#     ≥40%; urut disparitas naik).
# (6) MULTI-FILE DEVIASI: 📂 askopenfilenames — semua file diparse di
#     worker & digabung; BULAN ikut dedup-key (baris bulan lain TIDAK
#     dibuang); default tabel = BULAN TERBARU (checkbox "Tampilkan semua
#     bulan"); label info per-file; file gagal dilewati (dilaporkan).
# v3.9.12 — TAB 🎯 PARETO DIHAPUS (user: "hapus tab pareto dan dead code nya")
# v3.9.11 (TUNTAS SISA TEMUAN AUDIT — "kerjakan semua & repo pribadi"):
# (0) P0 D-11 DIEKSEKUSI: repo GitHub anandategarch/Stock-Monitoring
#     kini PRIVATE (permintaan user "repo untuk pribadi aja") — workbook
#     produksi + objek 2205.xlsx di history tidak lagi dapat diakses
#     publik; BFG rewrite tidak diperlukan.
# (1) FIX B-21 sort kini BERINDIKATOR ARAH di heading (↓ menurun / ↑
#     menaik; panah lama kolom lain dibersihkan) — sebelumnya sort via
#     popup ↕ mengubah urutan tanpa jejak kolom mana yang terurut.
# (2) FIX B-14 toggle filter di clone ⛶ tidak lagi MENGEMBALIKAN urutan
#     sort (rebuild dulu dari cache urutan asli; sort terakhir kini
#     dijalankan ulang SEBELUM reapply tag per-cell).
# (3) FIX B-09 sort_tree_by_column untuk tree BERHIRARKI: jalur baru
#     tree.move (subtree + text #0 + state open terjaga; jalur lama
#     delete+reinsert MENGHAPUS anak) — latent utk caller saat ini
#     (semua datar), jalur flat O(n) tetap + kini pertahankan text/open.
# (4) FIX B-18 mirror kolom ⛶ DUA ARAH: hide/unhide kolom di tabel
#     UTAMA kini tercermin juga di window clone yang terbuka (dulu satu
#     arah clone→source saja).
# (5) FIX B-17 cursor "watch" LoadingOverlay BER-REFCOUNT per toplevel
#     — overlay pertama yang selesai tidak lagi me-reset cursor saat
#     overlay kedua masih loading; + klaim dilepas saat widget destroy.
# (6) FIX B-16 TableExpander.restore iterasi REVERSE — ≥2 target pack
#     berturut di akhir urutan tidak lagi terpasang TERBALIK.
# (7) FIX B-12 validated_tgl_entry + _on_tanggal_change Selisih IN:
#     pecahan ("7.9") DITOLAK warning+revert — dulu dilantai SENYAP
#     menjadi 7 oleh int(float()).
# (8) FIX B-11 EmptyState frame center ADAPTIF (clamp 520×260) — dulu
#     fixed 520×260: konten CTA terpotong di jendela sempit.
# v3.9.10 (DEEP AUDIT UI/UX ROUND 2 — 4 agent paralel, 37 temuan):
# (1) P1 RACE & ROBUSTNESS: FIX A-01 Stop→MULAI kini menghentikan
#     benar (guard worker masih hidup — dulu 2 pipeline bisa jalan
#     paralel & stop_event.clear() membatalkan Stop); FIX D-01 worker
#     capture data/H di awal compute (cache poisoning — data basi
#     senyap saat pipeline selesai di tengah refresh view); FIX C-02
#     rincian_po & details_popup kini punya on_error (view tidak lagi
#     mati permanen setelah 1 exception — kelas fix B-01 v3.9.1);
#     FIX B-01 sort Rekap Selisih IN pakai parser angka Indonesia;
#     FIX D-04 file Excel terkunci/hilang di-skip → KPI/status kini
#     memberi tahu (dulu "SELESAI" polos menutupi data parsial).
# (2) P2 TABEL: FIX B-02 tag minus/merah per-cell bertahan di clone ⛶
#     setelah filter (4 view + popup detail); FIX B-03 sort Selisih
#     IN tidak lagi menghapus tag minus; FIX B-04 bind add="+" —
#     auto-fit double-click tepi kolom hidup lagi di semua tabel;
#     FIX B-05 filter header >3000 nilai: nilai hasil pencarian di
#     luar cap kini DAPAT dicentang (checkbox lazy); FIX B-06 gc_shield
#     thread-safe (Lock); FIX B-07 filter clone saat copy awal (cancel
#     batch); FIX B-08 sort saat render batch → antre (3 view);
#     FIX D-03 followup render race (cancel insert lama).
# (3) P2 SHELL: FIX A-02 tombol Export disabled kini tampak DIM
#     (set_enabled — fix v3.9.1 akhirnya dipakai di semua call-site);
#     FIX A-03 DPI-awareness Windows 125%/150%; FIX A-04 Ctrl+Tab
#     navigasi tab (notebook.enable_traversal); FIX A-11 routing tab
#     berbasis widget (bukan index — tab disisipkan tak merusak).
# (4) P3 KONSISTENSI: FIX C-03 format angka Indonesia di Rincian PO &
#     popup detail (dulu EN "1,234.5"); FIX C-04 minus merah per-cell
#     di tabel Rekap Selisih IN; FIX C-06 sisa frasa instruksi dipangkas;
#     FIX C-10 footer "rows"→"baris" + fmt Indonesia; FIX C-07/C-08
#     deviasi unsubscribe-H + refresh saat tersembunyi cukup dirty;
#     FIX D-05/D-06 config & komparasi_last atomic write; FIX A-09
#     literal warna → token theme.
# v3.9.12 (TAB 🎯 PARETO DIHAPUS — user: "hapus tab pareto dan dead
# code nya"):
# (1) tab 🎯 Pareto (v3.9.9) DIHAPUS dari notebook — app kembali 9 tab;
#     index tab setelahnya bergeser -1 (routing berbasis widget A-11 —
#     tidak ada index angka ajaib yang perlu digeser).
# (2) DEAD CODE dihapus penuh: src/ui/pareto_view.py (ParetoDeviasiView
#     — subclass DeviasiView, 823 baris) + write_pareto_sheet() section
#     4 di export_sheets.py + integrasi app.py (frame tab, notebook.add,
#     _build_pareto_tab, entry _tab_views, load_data fan-out).
# (3) Fitur lain TIDAK tersentuh: Deviasi GR/PCS tetap memakai
#     SharedPivotCache + SharedTanggalH; ✓ Follow Up dari tab lain
#     tetap jalan; export sheet lain tetap utuh.

# v3.9.6 (3 permintaan user sekaligus):
# (1) "tambah kategori Deviasi pada tab Deviasi PCS dan GR" — 5 kolom
#     baru (mirror sheet DEVIASI GR/PCS workbook asli): Max Deviasi ·
#     ACR (rata-rata penjualan harian = Σ 9.ACR 1..H / H) · Total ACR
#     (BOM per barang×resto = Σ penjualan 1..H) · Dev to BOM% (= Deviasi
#     / Total ACR — "Loss Surplus to BOM") · Stok Seharusnya (= SO(H−1) −
#     ACR) + CEK kondisi ke-5 "ACR to BOM" (|Deviasi| > Total ACR —
#     melengkapi port formula LET yang dulu 4/5 kondisi) + parser sort
#     Indonesia utk semua kolom numerik.
# (2) "Tab selisih in jika tanggal 1 pembanding SO nya SO bulan lalu" —
#     urutan baris audit kini KRONOLOGIS (bulan lalu 25•→31• lalu 1..31);
#     dulu sort numerik membalik urutan bulan lalu sehingga delta SO di
#     tanggal 1 membanding SO tgl 25• (BUKAN SO terakhir bulan lalu).
# (3) "Format Follow UP Seperti File Sample" — tabel + export tab ☑
#     Follow Up kini persis sheet Follow UP file asli: Resto · Nama
#     Barang · SO per tanggal (H-2..H+2, heading angka tanggal) ·
#     Sistem · Deviasi · Loss Surplus to BOM · Keterangan · SO · DEVIASI
#     · Selisih · Selisih Deviasi · Cek FU · PIC (+ pelacakan app).
# v3.9.4 (permintaan user: "Di file sampel kan ada Dev to bom ini kok gak
# ada ya? Padahal data udah lengkap 2205 itu bom. Aku barusan upload file
# deviasi. Nah aku mau compare file deviasi itu dengan yang deviasi di
# Tab deviasi GR terus coba cek kolom status week 1 itu sama dengan 7
# week 2 = 14 dan week = 25. Itu buat kolom h."):
# (1) TAB 📋 LAPORAN DEVIASI kini punya 2 MODE (SegmentBar):
#     ⚖ Komparasi File Deviasi (BARU — default) dan 🚨 Anomali COM (v3.9.3
#     dipertahankan, tinggal ganti segmen).
# (2) MODE KOMPARASI: pilih file deviasi resmi (mis. "20.AGUSTUS 2026.xlsx"
#     — RESTO/NAMA BAHAN/STATUS BULAN/QTY BOM/QTY COM/QTY DEVIASI/% TO
#     BOM). Tiap baris file dibandingkan sisi-app pada KOLOM H menurut
#     STATUS BULAN: WEEK 1→H 7 · WEEK 2→H 14 · WEEK 3/4→H 25 (permintaan
#     user; file sampel memakai WEEK 4, minggu = CUT-OFF KUMULATIF dari
#     tgl 1 — WEEK 2 ≈ 2× WEEK 1, konsisten semantik H).
# (3) "DEV TO BOM" kini ADA di app: BOM·App = Σ penjualan 22.05 (JENIS
#     9.ACR, tgl 1..H — "2205 itu bom"), COM·App = Σ pemakaian com(t)
#     tgl 1..H (com(t) = SO(t-1)+IN(t)−BK(t)−SO(t), formula identik
#     pivot 6.PEMAKAIAN & tab Anomali COM), DEV·App = COM−BOM (formula
#     identik file), GR·App = SO_H − Sistem_H (PERSIS kolom Deviasi di
#     tab 📦 Deviasi GR pada H minggu tsb — aljabar: GR·App = ΣOUT−SA−
#     ΣIN+ΣBK+SO_H = out_cum − com_cum = DEV·App, dua jalur hitung).
# (4) KOLOM: ✓ · Resto · Nama Barang · Satuan · Minggu · H · BOM/COM/DEV/
#     %TO BOM File · BOM/COM/DEV App · GR App · Selisih (GR App − DEV
#     File) · Status (MATCH / SELISIH / TIDAK ADA DI DATA APP / H TIDAK
#     ADA DI DATA). Resto file "1041.BDGUKU"/"B.1001.MLGPAR" dinormalkan
#     ke kode app (BDGUKU/MLGPAR). Default hanya resto yang ada di data
#     app (20 resto cek stock) — centang utk semua 340 cabang.
# (5) Infrastruktur utuh: ✓ follow-up (asal KOMPARASI), filter header ⧩,
#     sort parser Indonesia, ⛶ Layar Penuh, ⤢ Perbesar, ◱ Kolom, ↔
#     Auto-Fit, minus merah per-cell, sel Status hijau/amber/merah,
#     compute async + FIX B-01, path file terakhir diingat
#     (komparasi_last.json) → initialdir dialog.
# v3.9.3 — TAB LAPORAN DEVIASI → DAFTAR ANOMALI PEMAKAIAN (COM)
# v3.9.3 (permintaan user: "hapus isi data pada tab laporan deviasi dan
# sementara ganti dengan list nama barang dan resto yang pemakaian (com)
# nya minus atau lebih tinggi dari median pada pada kolom H"):
# (1) Isi tab 📋 LAPORAN DEVIASI DIGANTI (sementara; tabel Audit Harian
#     lama tersimpan di git history — commit e20141a): kini berisi DAFTAR
#     (Nama Barang × Resto) dengan nilai PEMAKAIAN (COM) pada kolom H yang
#     MINUS (< 0) atau LEBIH TINGGI dari MEDIAN pasangan tsb — v3.9.7
#     (koreksi user): median dihitung ANTAR TANGGAL (com(t) tgl 1..H
#     milik pasangan barang×resto; COM = pemakaian aktual harian di
#     resto, BOM = pemakaian harian versi sistem), BUKAN antar resto.
# (2) COM dihitung dgn formula identik baris 6.PEMAKAIAN (COM) di pivot
#     mode Tanggal: com(t) = SO(t-1) + IN(t) - BK(t) - SO(t), tanggal
#     pertama memakai SALDO AWAL. Matriks COM di-cache per data
#     (H-independen) — ganti H cukup pilih kolom, tanpa recompute pivot.
# (3) TANGGAL H = state bersama (SharedTanggalH v3.9): tab ini menampilkan
#     chip read-only + auto-refresh saat H di-apply di tab 📦 Deviasi GR.
# (4) Kolom: ✓ · Nama Barang · Resto · Satuan · COM (heading dinamis
#     "COM (H=25)") · Median · Selisih vs Median · Status (MINUS /
#     > MEDIAN / MINUS + > MEDIAN). Minus merah PER CELL (v3.9.2) + sel
#     Status merah/amber per-cell; parser sort numerik format Indonesia.
# (5) Follow-up ✓ tetap jalan (asal snapshot = LAPORAN-COM: SO=nilai COM,
#     Sistem=median, Deviasi=selisih, CEK=status).
# v3.9.2 — MINUS MERAH PER CELL + EXPORT PIVOT SESUAI TAMPILAN
# v3.9.2 (permintaan user: "minus harusnya cuman merah per cell bukan per
# baris dan pivot tabel nya bisa export excel"):
# (1) MINUS MERAH PER CELL (bukan per baris) di SEMUA tabel: Pivot matrix,
#     Deviasi GR/PCS, Laporan Deviasi, popup Rincian IN & popup Detail —
#     Tk 9 API `treeview tag cell add` (helper apply_cell_tag); hanya cell
#     bernilai negatif yang merah — label baris & cell lain tetap normal.
#     Baris 3.DEVIASI pivot tidak lagi selalu merah; 7.Selisih ≠ 0 tetap
#     fill merah muda per baris, font merah per-cell pada nilai ≠ 0.
#     Tag cell dipasang ulang otomatis setelah sort (delete+reinsert) &
#     clone ⛶ (hook on_render_done). Fallback Tk 8.6: perilaku lama.
# (2) Tombol 💾 Export Excel di tab 📊 PIVOT: matrix pivot SESUAI
#     TAMPILAN (filter RESTO/SOURCE/KATEGORI + rentang Tanggal + mode
#     🏪/📅 + sembunyikan-baris-kosong + kolom tampil ◱) → .xlsx:
#     minus = font merah PER CELL (mirror UI), 0 = font putih, metric bg,
#     header 25• bulan lalu biru, freeze B8 (write_pivot_display_sheet).
# v3.9.1 — DEEP AUDIT UI/UX → 15 FIX PORT KE v3.9
# v3.9.1 (hasil audit 39 temuan, 3 high — semua fix ditandai "# FIX <ID>"
# di kode, bisa di-grep):
# (1) B-01 (HIGH): _busy di-reset saat compute GAGAL — sebelumnya 1x error
#     membuat view mati permanen (Apply H/filter/reset berikutnya ditelan
#     guard `if self._busy`). on_error dipasang di 3 view (Deviasi/Pivot/
#     Rekap Selisih IN).
# (2) B-02 (HIGH): validasi input TANGGAL konsisten di semua view lewat
#     helper validated_tgl_entry (warning + revert, pola tab Deviasi) —
#     sebelumnya 3 perilaku beda: pivot fallback senyap, selisih int(float)
#     senyap, deviasi modal+revert. Jalur export selisih ikut tervalidasi.
# (3) B-03: popup funnel 600→3000 nilai + label jujur "menampilkan X dari Y".
# (4) B-07: ✕ Reset Filter kini juga reset TANGGAL H ke 25 (v3.9: lewat
#     SharedTanggalH — GR & PCS sync; tab GR ikut berlangganan listener).
# (5) C-03: format angka gaya INDONESIA konsisten (1.234.567 / 1.234,5 /
#     negatif kurung) di 3 view + KPI chips + log audit + popup TOTAL IN.
# (6) C-05: menu ⧩ Filter kolom non-#0 di Pivot tidak mati senyap — kini
#     diarahkan ke filter Nama + status bar menjelaskan.
# (7) A-01/A-02: tombol toolbar disabled kini terlihat DIM (teal→abu)
#     lewat Toolbar.add_action.set_enabled; konvensi konsisten.
# (8) A-04: (dihapus v3.9.8 — window Bantuan dihapus, UI clean).
# (9) A-08: teks fungsional font(8)→font(9): label KPI, legend, counter
#     filter, counter panel kolom, hint window clone (metadata tetap 8).
# Riwayat v3.9.0 — SHARED H + EXPORT AUDIT + RINCIAN PO RINGKAS + STYLE WASTE:
# (1) TANGGAL H dibagi 2 tab: input + "Apply H" hanya di tab 📦 Deviasi
#     GR, otomatis berlaku juga di tab 🧩 Deviasi PCS (chip read-only +
#     refresh otomatis — tidak ada double input; permintaan user);
#     SharedPivotCache thread-safe dgn lock (GR+PCS refresh bersamaan).
# (2) Export Rekap Selisih IN: dialog opsi kolom hasil audit (Hasil Audit /
#     Saldo / Catatan Audit — bisa ditambahkan atau tidak, permintaan user).
# (3) Rincian PO disederhanakan: baris TEAL = info PO lengkap sekali, baris
#     putih = item saja; kolom Tgl/Jam Pembuatan tersembunyi default.
# (4) STYLE WASTE: funnel header MERAH saat terfilter; tabel diperbesar
#     (font 10, rowheight 30); ⤢ Perbesar Tabel + ⛶ Layar Penuh semua tab.
# (5) CRASH FIX laten CPython 3.12 + Tk: GC shield saat thread worker hidup.
# Riwayat: v3.8.0 — selisih IN 1-31; pivot -31..31 (kolom 25•-31• lengkap);
# sheet PIVOT + CF; export selisih per resto; impor TL dihapus. v3.7.0 —
# ENGINE TURBO (output identik, 4× lebih cepat) + fix 9 bug index display.
# v3.6.0 — fix tombol filter; hide/unhide kolom; audit dari data app.
# v3.5.0 — LightMode dihapus; header filter semua kolom; KATEGORI.
# v3.4.0 — lebar kolom adjustable; SO bulan lalu; tab Rekap Selisih IN.
WINDOW_W, WINDOW_H = 1280, 760
# v3.9.48 — dipecah jadi angka utk KOMPENSASI GEOMETRI DPI (nilai string
# tak berubah — pipeline lama tetap "1280x760" di proses DPI-unaware):
# Windows + DpiAware → jendela = WINDOW_W/H × (fpixels/96) supaya
# ukuran FISIK sama dgn jendela lama yang di-bitmap-stretch (tapi TAJAM).
WINDOW_SIZE = f"{WINDOW_W}x{WINDOW_H}"
# FIX (audit 2-a QA visual): tinggi minimum 640 → 700 — di bawah ~695
# h-scrollbar tabel tertabrak tepi bawah (tidak bisa scroll horizontal).
WINDOW_MIN = (1020, 700)


# v3.9.55 — F8: persistensi STATE JENDELA (settings.json — pola
# acr_threshold deviasi_view: read-modify-write atomik; kegagalan I/O
# senyap). Disimpan saat jendela ditutup (jalur WM_DELETE_WINDOW asli —
# bukan root.destroy() langsung milik test); dipulihkan saat startup:
# pertama kali (tanpa state) → MAXIMIZED (auto-fit layar).
# v3.9.65 — ZOOM UI ikut dipersist (key 'ui_zoom' dalam window_state;
# pola sama — read-modify-write atomik): level zoom terakhir user
# dipulihkan saat buka; tanpa state → UI_ZOOM_DEFAULT (zoom-out).
_SETTINGS_PATH = _app_base_dir() / "settings.json"


def _load_window_state():
    """{w, h, maximized, ui_zoom, x, y} tersimpan; None bila tak ada/korup
    (first open). ui_zoom = float 0.5–2.0 (None bila tak ada/rusak).
    v3.11.10 — FIX (audit 3-d #13 / probe9 kasus 2): POSISI x/y kini ikut
    dikembalikan (int asli; bool DITOLAK — bool subclass int). Key x/y
    HANYA disertakan bila keduanya int valid (settings lama tanpa x/y →
    dict tanpa key itu — kontrak round-trip test tetap). Validasi batas
    layar (anti jendela hilang) TETAP di pemanggil (restore __init__)."""
    try:
        with open(_SETTINGS_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        st = data.get("window_state")
        if (isinstance(st, dict) and isinstance(st.get("w"), int)
                and isinstance(st.get("h"), int)
                and st["w"] >= WINDOW_MIN[0] and st["h"] >= WINDOW_MIN[1]):
            # v3.9.65 — zoom tersimpan (validasi rentang; float/int)
            _z = st.get("ui_zoom")
            if isinstance(_z, bool) or not isinstance(
                    _z, (int, float)):
                _z = None
            else:
                _z = float(_z)
                if not (UI_ZOOM_MIN <= _z <= UI_ZOOM_MAX):
                    _z = None
            # v3.11.10 — FIX (audit 3-d #13): pulihkan posisi yang
            # ditulis _save_window_state v3.9.72 (dulu loader membuang
            # x/y → fitur posisi jendela dead wiring — posisi tak pernah
            # diterapkan walau tersimpan tiap close). bool = int subclass
            # → ditolak eksplisit (pola validasi ui_zoom di atas).
            _x = st.get("x")
            _y = st.get("y")
            if isinstance(_x, bool) or not isinstance(_x, int):
                _x = None
            if isinstance(_y, bool) or not isinstance(_y, int):
                _y = None
            _out = {"w": st["w"], "h": st["h"],
                    "maximized": bool(st.get("maximized")),
                    "ui_zoom": _z}
            if _x is not None and _y is not None:
                _out["x"] = _x
                _out["y"] = _y
            return _out
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return None


def _save_window_state(w: int, h: int, maximized: bool,
                       ui_zoom: float | None = None,
                       x: int | None = None, y: int | None = None) -> None:
    """Simpan state jendela (read-modify-write atomik; senyap gagal).
    v3.9.65 — ui_zoom ikut tersimpan bila diberikan (app asli selalu
    mengirim self.ui_zoom saat close); tanpa argumen = tanpa key
    (pemanggil lama tetap bekerja; buka berikutnya pakai default).
    v3.9.72 — FIX 9 (audit UX 2-c): POSISI jendela (x, y) ikut
    tersimpan bila diberikan — pemanggil HANYA mengirimnya saat jendela
    TIDAK maximized (posisi maximized tak bermakna / bisa negatif di
    multi-monitor). Restore memvalidasi jarak masuk akal (anti jendela
    hilang di monitor yang sudah tidak ada — lihat _restore_pos)."""
    old = {}
    try:
        with open(_SETTINGS_PATH, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        if isinstance(loaded, dict):
            old = loaded
    except (OSError, ValueError, TypeError):
        old = {}
    try:
        _st = {"w": int(w), "h": int(h), "maximized": bool(maximized)}
        # v3.9.65 — zoom terakhir user dipulihkan saat buka (default
        # zoom-out bila tak tersimpan)
        if ui_zoom is not None:
            _st["ui_zoom"] = round(float(ui_zoom), 2)
        # v3.9.72 — FIX 9: posisi jendela (hanya non-maximized; None =
        # key tidak ditulis → settings lama tanpa x/y tetap kompatibel)
        if x is not None and y is not None:
            _st["x"] = int(x)
            _st["y"] = int(y)
        old["window_state"] = _st
        tmp = _SETTINGS_PATH.with_suffix(".json.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(old, f, indent=2, ensure_ascii=False)
        os.replace(tmp, _SETTINGS_PATH)
    except (OSError, ValueError, TypeError):
        return


# v3.9.66 — FILTER PERSISTEN ANTAR SESI (quick win #1 roadmap Wave 1,
# pola Snipe-IT): kombinasi filter terakhir PER TAB disimpan saat
# jendela ditutup (settings.json key 'filter_state') & dipulihkan
# SEKALI setelah load_data run pipeline PERTAMA sesi berikutnya.
# load_data me-reset filter (kontrak v3.9.33) — restore menyusul
# SETELAHNYA; run pipeline BERIKUTNYA di sesi yang sama tetap reset
# (perilaku lama utuh — restore tidak pernah menimpa kerja user).
# View-key stabil → nama atribut app (pemetaan tunggal, tak pernah
# berganti nama tab/emoji).
_FILTER_VIEW_KEYS = (
    ("pivot", "pivot_view"),
    ("deviasi_gr", "deviasi_gr_view"),
    ("deviasi_pcs", "deviasi_pcs_view"),
    ("in_selisih", "in_selisih_view"),
    ("nominal_resto", "nominal_resto_view"),
    ("followup", "followup_view"),
    ("rincian_po", "rincian_view"),
)


# v3.9.68 — buffer warning load settings.json (audit eksternal T2):
# _load_filter_state dipanggil SEBELUM StreamToQueue terpasang — print
# langsung akan lenyap sebelum console log hidup. App mem-flush buffer
# ini ke log tab 🚀 Proses begitu redirect aktif (lihat __init__).
_FILTER_LOAD_WARNINGS: list = []


# v3.9.69 — P1.2 (audit eksternal ke-2): pola peringatan yang diterbitkan
# MODUL PIPELINE (src/pipeline/*.py + src/main.py) — kini ikut menaikkan
# status akhir run menjadi "SELESAI DENGAN PERINGATAN" (dulu hanya
# "[WARNING] Skip file" yang dihitung FIX D-04; peringatan skema format
# Accurate v3.9.67 — "[fn_2205] WARNING: kolom VALUE …", salah-ikat
# fallback fn_9901, duplikat combine_folder — hanya jatuh di log, status
# tetap HIJAU padahal data sumber berpotensi lenyap/nyasar).
# Peringatan UI (buka-folder / followup / backup config) SENGAJA tidak
# termasuk — bukan jejak run pipeline. "[WARNING] Skip file" juga
# SENGAJA dikecualikan di sini (sudah dihitung _skipped_files — hitung
# ulang akan menggandakan angka di status).
# KONTRAK TES: §82b memindai SEMUA literal print WARNING di modul
# pipeline dan gagal bila ada format baru yang tak tertangkap pola ini.
# v3.11.57 — +detect_data_period (warning fallback periode v3.11.9
# luput dari pola → tak terhitung _schema_warnings; ditemukan §82b-1
# setelah crash suite v3.11.53 di-repair).
# v3.16.0 — +fn_9901 di branch-1 (audit V3 E-5: warning daftar-sheet
# tak terbaca → fallback sheet pertama; format prefix '[WARNING]
# fn_9901: ...' — fn_9901 sebelumnya hanya lewat branch-2).
_PIPELINE_WARN_RE = re.compile(
    r"\[WARNING\] (?:combine_folder|fn_rekap_mentah|fn_9901|File harga"
    r"|Harga 41\.09|4217|42\.17|detect_data_period)"
    r"|\[(?:fn_\w+|Append1)\][^\n]*?WARNING"
)


def _load_filter_state():
    """v3.9.66 — baca key 'filter_state' settings.json →
    {view_key: dict} | None (tak ada/korup → None).
    Validasi: hanya dict-of-dict yang diterima (entry korup dibuang —
    view lain tetap dipulihkan).
    v3.9.68 — kegagalan kini DI-LOG (audit eksternal T2: dulu korupsi
    file / entry rusak lenyap SENYAP — user tak pernah tahu
    preferensinya tidak dipulihkan; warning di-buffer ke
    _FILTER_LOAD_WARNINGS karena fungsi ini berjalan PRA-redirect).
    v3.11.51 — FIX false-positive: FileNotFoundError di first run
    (file belum dibuat) adalah EXPECTED behavior, BUKAN error —
    sebelumnya warning muncul tiap install baru / pindah folder,
    padahal save_filter_state akan create file saat close app.
    Silent return None khusus FileNotFoundError; OSError lain
    (PermissionError, dll) + ValueError (JSON korup) tetap warning."""
    global _FILTER_LOAD_WARNINGS
    _FILTER_LOAD_WARNINGS = []
    try:
        with open(_SETTINGS_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        # v3.11.51 — file belum ada = first run / install baru / pindah
        # folder. EXPECTED — tidak ada yg dipulihkan krn belum pernah
        # disimpan. Save_filter_state akan create file saat close app.
        # Silent (no warning) — bukan error.
        return None
    except (OSError, ValueError, TypeError) as _exc:
        _FILTER_LOAD_WARNINGS.append(
            f"[PERINGATAN] Filter persist: gagal membaca "
            f"{_SETTINGS_PATH.name} ({_exc!r}) — kombinasi filter "
            "tersimpan TIDAK dipulihkan sesi ini.")
        return None
    if not isinstance(data, dict):
        _FILTER_LOAD_WARNINGS.append(
            "[PERINGATAN] Filter persist: settings.json korup "
            "(bukan objek) — kombinasi filter tersimpan TIDAK "
            "dipulihkan sesi ini.")
        return None
    st = data.get("filter_state")
    if st is None:
        return None
    if not isinstance(st, dict):
        _FILTER_LOAD_WARNINGS.append(
            "[PERINGATAN] Filter persist: key 'filter_state' korup "
            "(bukan dict) — kombinasi filter tersimpan TIDAK "
            "dipulihkan sesi ini.")
        return None
    dropped = [str(k) for k, v in st.items()
               if not (isinstance(v, dict) and v)]
    if dropped:
        _FILTER_LOAD_WARNINGS.append(
            "[PERINGATAN] Filter persist: entry korup dibuang — "
            + ", ".join(dropped) + ".")
    out = {str(k): v for k, v in st.items()
           if isinstance(v, dict) and v}
    return out or None


def _save_filter_state(state: dict) -> None:
    """v3.9.66 — simpan {view_key: dict} ke key 'filter_state'
    (read-modify-write atomik — pola _save_window_state; window_state
    & kunci lain tak tersentuh).
    v3.9.68 — kegagalan kini DI-LOG ke console (audit eksternal T2:
    dulu senyap total — user tidak pernah tahu preferensinya gagal
    tersimpan; dipanggil saat jendela ditutup → log tetap terbaca
    di sesi berikutnya & smoke test)."""
    old = {}
    try:
        with open(_SETTINGS_PATH, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        if isinstance(loaded, dict):
            old = loaded
    except (OSError, ValueError, TypeError):
        old = {}
    try:
        old["filter_state"] = (state if isinstance(state, dict) else {})
        tmp = _SETTINGS_PATH.with_suffix(".json.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(old, f, indent=2, ensure_ascii=False)
        os.replace(tmp, _SETTINGS_PATH)
    except (OSError, ValueError, TypeError) as _exc:
        print("[PERINGATAN] Filter persist: gagal MENYIMPAN kombinasi "
              f"filter ke {_SETTINGS_PATH.name} ({_exc!r}) — sesi "
              "berikutnya memakai kombinasi tersimpan LAMA.")


# v3.9.48 — ZOOM UI runtime (CTRL + Scroll) — rentang & langkah.
# 0.5–2.0 dipilih supaya teks tetap terbaca di kedua ujung (font 8pt
# di 50% ≈ 4pt = lantai scale_pt 4).
# v3.9.65 — DEFAULT 0.8 + PERSIST: user: "bisa gak waktu aku buka udah
# ke zoom out" — app kini TERBUKA dalam keadaan zoom-out 80% (konten
# lebih banyak muat; langkah roda tetap 0.1 → 90%/100% rapi), dan level
# zoom CTRL+roda terakhir DISIMPAN ke settings.json (window_state.
# ui_zoom) → buka berikutnya memulai persis seperti preferensi user.
# Dulu: selalu 100% tiap restart (preferensi sesi — hilang saat tutup).
UI_ZOOM_MIN = 0.5
UI_ZOOM_MAX = 2.0
UI_ZOOM_STEP = 0.1
UI_ZOOM_DEFAULT = 0.8
# v3.9.72 — FIX (audit UX 2-c / perf): jendela debounce BURST zoom roda.
# Setiap langkah zoom menjalankan _apply_ui_zoom yang (a) auto-fit ULANG
# SEMUA Treeview (root+popup+clone — _refit_all_tree_columns, terukur
# ±60ms dgn data pivot) dan (b) update badge → StatusBar._truncate_status
# mem-flush update_idletasks SELURUH app (±76ms setelah named-font berubah
# size) = 126-154ms PER LANGKAH. Burst 6 notch = 0,76-1,54s UI beku.
# Solusi: langkah PERTAMA (roda idle) tetap sinkron penuh MINUS refit
# kolom; langkah berikutnya dalam jendela ini hanya memperbarui STATE
# (self.ui_zoom — kontrak test §58/§68 membaca nilai SEGERA) dan satu
# flush tunggal di ujung burst menjalankan efek visual + refit SEKALI.
ZOOM_BURST_MS = 130

# Path config.json — v3.9.62 frozen-aware (mode dev: root proyek;
# mode PyInstaller onedir: folder .exe — build_exe.py menyalin config
# .json ke samping exe supaya tetap bisa diedit user)
CONFIG_PATH = _app_base_dir() / "config.json"

# --- Freeze-fix konstanta (dipertahankan dari v2.1.1) -----------------------
MAX_CHUNKS_PER_POLL = 200       # max chunks diproses per poll cycle
MAX_CHARS_PER_POLL = 50000      # max karakter di-append per poll (cap buffer)
MAX_LOG_LINES = 3000            # max baris di Text widget (truncate ke 2000)
LOG_POLL_INTERVAL_MS = 100      # interval poll

# Warna status pipeline
_ST_SIAP = ("SIAP — menunggu perintah", C_GREEN)
_ST_RUN = ("Pipeline berjalan…", C_ORANGE)
_ST_DONE = ("SELESAI", C_GREEN)
_ST_STOP = ("DIHENTIKAN oleh user", C_AMBER)
_ST_ERR = ("ERROR — lihat log", C_RED)

# v3.9.59 — FIX 2a-05 (audit 2-a): label COMPACT baris tab notebook —
# dipakai bila estimasi lebar baris tab MELUAP (zoom > 100% / jendela
# sempit — tab paling kanan terpotong dan tak terjangkau mouse;
# ttk.Notebook tidak punya scroll/shrink tab). Emoji dibuang + label
# panjang dipendekkan; badge jumlah '☑ Follow Up (N)' tetap membawa
# (N) — lihat _compact_tab_label / _apply_tab_label_fit.
_TAB_COMPACT_LABELS = {
    "⚙️ Config": "Config",
    "🚀 Proses": "Proses",
    "🧮 Pivot Table": "Pivot",
    "📦 Deviasi GR": "Deviasi GR",
    "🧩 Deviasi PCS": "Deviasi PCS",
    "📤 Rekap Selisih IN": "Selisih IN",
    "📋 Laporan Deviasi": "Laporan",
    "💰 Nominal Deviasi": "Nominal",
    "Follow Up": "Follow Up",
    "🛒 Rincian PO": "Rincian PO",
}
# Estimasi padding per tab: style TNotebook.Tab padding (12, 9) → 2×12
# + tabmargins (6, 8, 6, 0) → 2×6 ≈ 36 px per tab.
_TAB_PAD_EST = 36


def _is_file_locked_error(exc: BaseException) -> bool:
    """v3.9.59 — FIX 2f-09 (audit 2-f): deteksi error "file target
    terkunci / tak bisa ditulis" — tipikal file export masih dibuka di
    Excel saat export dijalankan ulang. Dipakai utk memberi user pesan
    Indonesia yang actionable (bukan exception mentah English)."""
    if isinstance(exc, PermissionError):
        return True
    if isinstance(exc, OSError):
        # winerror 32 = sharing violation, 5 = access denied (Windows);
        # errno 13 = EACCES, 26 = ETXTBSY (POSIX).
        return (getattr(exc, "winerror", None) in (5, 32)
                or getattr(exc, "errno", None) in (13, 26))
    return False


def _open_folder_in_file_manager(path: str) -> bool:
    """v3.9.59 — FIX 2f-09 (audit 2-f): buka folder di file manager
    platform. Windows: os.startfile (API Windows — dicek hasattr dulu);
    macOS: open; lainnya: xdg-open. Gagal → [WARNING] ke log konsol,
    JANGAN raise dari jalur UI."""
    try:
        if hasattr(os, "startfile"):
            os.startfile(path)          # Windows: Explorer
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
        return True
    except OSError as e:
        print(f"[WARNING] Gagal membuka folder ({path}): {e}")
        return False


# --- Helper: redirect stdout ke Text widget via queue -----------------------
class StreamToQueue:
    """Object file-like yang menulis ke queue (thread-safe).

    v3.15 — MIRROR: tiap fragmen juga dikirim ke diagnostics.mirror_text
    → logs/app.log (rotasi 2 MB × 3). Jejak run pipeline utuh di disk —
    app ditutup / konsol UI terpangkas (3000→2000 baris) tidak lagi
    membuang bukti. Anti-rekursi & kegagalan ditangani di dalam
    mirror_text (best-effort — konsol UI tetap sumber primer)."""

    def __init__(self, q: queue.Queue):
        self.q = q

    def write(self, s: str):
        if s:
            self.q.put(s)
            mirror_text(s)

    def flush(self):
        pass


# --- Aplikasi utama ---------------------------------------------------------
class StockMonitorApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        # v3.15 — OBSERVABILITAS PERSISTEN (diagnostics.py): log file
        # rotasi logs/app.log + excepthook global + crash.log ber-
        # timestamp. Dipasang PALING AWAL supaya exception sesudah ini
        # (pembangunan UI pun) sudah meninggalkan jejak file. Idempoten
        # (suite test membuat app puluhan kali — handler tidak dobel).
        setup_diagnostics(_app_base_dir(), app_version=APP_VERSION)
        # v3.15 — exception callback Tk: tkinter merutekan _report_exception
        # SEMUA widget ke root widget Tk. CATATAN: report_callback_exception
        # adalah METODE kelas Tk (bukan Misc) — root app kadang berupa
        # Toplevel (jalur suite test / embed), atribut tak ada → override
        # dilewati aman (routing callback tetap ke Tk asli; hanya tanpa
        # jejak file tambahan). Perilaku default Tkinter (print ke stderr
        # = konsol UI + mirror) dipertahankan, hanya DITAMBAHI jejak
        # app.log + crash.log.
        self._tk_report_cb_orig = getattr(
            root, "report_callback_exception", None)
        if self._tk_report_cb_orig is not None:
            root.report_callback_exception = self._report_callback_exception
        # v3.11.45 — VERSI DI JUDUL WINDOW: user lapor 'tetap sama aja'
        # dua kali — salah satu kemungkinan besar exe/build belum versi
        # terbaru. Versi di judul membuat hal itu langsung terlihat di
        # screenshot/laporan berikutnya (tanpa harus buka tab/tentang).
        self.root.title(f"{APP_TITLE} — Python Edition · v{APP_VERSION}")
        # v3.9.48 — (1) KOMPENSASI GEOMETRI DPI (fix "tidak HD" tanpa
        # regresi ukuran v3.9.46): default "DpiAware" kini TRUE = piksel
        # 1:1 TAJAM (Windows tak lagi bitmap-stretch = sumber kabur);
        # ukuran FISIK lama dipertahankan dgn mengalikan geometry dgn
        # skala DPI efektif (fpixels/96 — hanya Windows; non-Windows &
        # proses unaware = 1.0 → pipeline lama persis).
        # (2) ZOOM RUNTIME — state di bawah, mesin di _setup_ui_zoom.
        self._dpi_scale = self._read_dpi_scale()
        # v3.9.65 — baseline STATE 1.0 (font masih 100% di titik ini);
        # zoom startup (tersimpan / UI_ZOOM_DEFAULT 0.8) DITERAPKAN di
        # akhir __init__ via _apply_ui_zoom(target, resize_window=False)
        # — jangan set self.ui_zoom = target di sini (panggilan _apply
        # jadi no-op <1e-6 & font tak pernah ter-skala).
        self.ui_zoom = 1.0
        # v3.9.72 — FIX burst-roda: state mesin debounce zoom (lihat
        # _zoom_step/_zoom_flush). _zoom_after_id = timer flush pending,
        # _zoom_pending = target yang efek visualnya masih ditangguhkan,
        # _zoom_last_step_at = waktu (monotonic) langkah roda terakhir
        # (deteksi burst: langkah baru < ZOOM_BURST_MS sejak langkah
        # sebelumnya = roda masih berputar cepat).
        self._zoom_after_id = None
        self._zoom_pending = None
        self._zoom_last_step_at = 0.0
        # v3.9.50 — [MINOR 3-a] ROUND-TRIP JENDELA: simpan ukuran BASE
        # (= ukuran efektif di zoom 100%) + ukuran EXPECTED (yang kita
        # minta sendiri via geometry — termasuk hasil clamp layar).
        # Binding <Configure> _on_root_configure membedakan resize MANUAL
        # user (→ base diperbarui = current/zoom) dari perubahan zoom
        # aplikasi sendiri (match expected → base tetap) → kembali ke
        # 100% dari zoom tinggi yang TER-CLAMP layar memulihkan ukuran
        # asli EKSAK (dulu: rasio dihitung dari ukuran ter-clamp →
        # 1100×800 → 200% → 100% = 1020×700 minsize 'collapse').
        self._zoom_base_wh = None
        self._zoom_expected_wh = None
        if self._dpi_scale != 1.0:
            _sw, _sh = (self.root.winfo_screenwidth(),
                        self.root.winfo_screenheight())
            _gw = min(round(WINDOW_W * self._dpi_scale), _sw)
            _gh = min(round(WINDOW_H * self._dpi_scale), _sh)
            self.root.geometry(f"{_gw}x{_gh}")
            self.root.minsize(
                min(round(WINDOW_MIN[0] * self._dpi_scale), _sw),
                min(round(WINDOW_MIN[1] * self._dpi_scale), _sh))
            self._zoom_base_wh = (_gw, _gh)
            self._zoom_expected_wh = (_gw, _gh)
            print(f"[DPI] Kompensasi ukuran jendela ×{self._dpi_scale:.2f} "
                  f"(piksel 1:1 tajam — ukuran fisik = tampilan lama)")
        else:
            self.root.geometry(WINDOW_SIZE)
            self.root.minsize(*WINDOW_MIN)
            self._zoom_base_wh = (WINDOW_W, WINDOW_H)
            self._zoom_expected_wh = (WINDOW_W, WINDOW_H)
        self.root.bind("<Configure>", self._on_root_configure)
        self.root.configure(bg=C_BG)
        # v3.9.55 — F8 (user: "Waktu pertama kali buka program bisa gak
        # sudah diset ke auto fit biar gak adjust manual lagi?"):
        # (a) PERTAMA kali dibuka (tanpa state tersimpan) → jendela
        #     langsung MAXIMIZED (auto-fit layar — tak perlu adjust manual);
        # (b) sesi BERIKUTNYA → ukuran + status maximize TERAKHIR diingat
        #     (settings.json, pola acr_threshold): user resize sekali →
        #     terbuka persis seperti itu lagi. Simpan saat jendela ditutup
        #     (_on_close_window — jalur WM asli, bukan destroy() test).
        _saved_win = _load_window_state()
        # v3.9.66 — FILTER PERSISTEN: kombinasi filter terakhir per tab
        # dibaca SEKALI di startup; DIPULIHKAN setelah load_data run
        # pipeline PERTAMA (load_data me-reset filter — restore menyusul;
        # run berikutnya tetap reset — kontrak v3.9.33). File tak ada /
        # korup → None (sesi baru bersih, perilaku lama).
        self._filter_restore_state = _load_filter_state()
        # v3.9.65 — ZOOM STARTUP (user: "bisa gak waktu aku buka udah ke
        # zoom out"): target zoom = yang TERPERSIST di settings.json
        # (window_state.ui_zoom — level CTRL+roda terakhir user), atau
        # UI_ZOOM_DEFAULT (0.8 = zoom-out) bila belum ada. Diterapkan
        # SETELAH seluruh UI terbangun (font/rowheight/kolom live —
        # resize_window=False: ukuran jendela dikuasai restore F8 di
        # atas, zoom startup hanya mengecilkan KONTEN → lebih banyak
        # baris/kolom terlihat sejak buka).
        _saved_zoom = (_saved_win or {}).get("ui_zoom")
        self._startup_ui_zoom = (float(_saved_zoom)
                                 if _saved_zoom is not None
                                 else UI_ZOOM_DEFAULT)
        if _saved_win is not None:
            _sw = int(self.root.winfo_screenwidth())
            _sh = int(self.root.winfo_screenheight())
            _w = int(min(max(_saved_win.get("w", WINDOW_W),
                             WINDOW_MIN[0]), _sw))
            _h = int(min(max(_saved_win.get("h", WINDOW_H),
                             WINDOW_MIN[1]), _sh))
            # v3.9.72 — FIX 9 (audit UX 2-c): pulihkan POSISI jendela
            # (x/y tersimpan saat close non-maximized). Validasi anti
            # "jendela hilang": posisi hanya dipakai bila SEBAGIAN
            # terlihat di layar primer saat ini (monitor yang dulu ada
            # bisa sudah dicabut — Tk tak punya akses geometri monitor
            # lain portabel). Toleransi negatif kecil (−120px) untuk
            # monitor kiri/atas multi-monitor; titlebar minimal harus
            # berada DI DALAM layar (y ≥ 0). Gagal validasi → fallback
            # perilaku lama (center default Tk).
            _px = _saved_win.get("x")
            _py = _saved_win.get("y")
            _pos = ""
            if (isinstance(_px, int) and isinstance(_py, int)
                    and -120 <= _px <= _sw - 100
                    and 0 <= _py <= _sh - 60):
                _pos = f"+{_px}+{_py}"
            with contextlib.suppress(tk.TclError):
                self.root.geometry(f"{_w}x{_h}{_pos}")
            self._zoom_base_wh = (_w, _h)
            self._zoom_expected_wh = (_w, _h)
            if _saved_win.get("maximized"):
                self._maximize_root_window()
        else:
            self._maximize_root_window()

        # State
        self.log_queue: queue.Queue = queue.Queue()
        self.worker_thread: threading.Thread | None = None
        self.is_running = False
        # stop_event benar-benar memotong pipeline di checkpoint (dipertahankan)
        self.stop_event = threading.Event()
        self.append1_df = None
        self.rincian_po_df = None
        self.in_detail_df = None
        self.audit_result = None      # v3.5: {"df", "kpi", "desc"} audit rekonsiliasi
        # v3.11.8 — daftar barang 42.17 bersaldo + kategori sumbernya
        # (folder '6. 42.17' — bahan section Identifikasi Kategori Manual
        # tab ⚙️ Config; diisi _on_pipeline_done dari audit_result).
        self.kategori_4217_df = None
        # v3.11.28 — set nama barang (ternormalisasi) yang terbaca dari
        # folder DEVIASI WEEKLY (audit_result['rekap_barangs']) utk kolom
        # eksak "Di Deviasi Weekly" section Identifikasi Kategori Manual
        # (user: "mau cek mana nama barang baru di 42.17 yang belum ada
        # di folder file deviasi weekly").
        self.rekap_barangs: set = set()
        self._kat_rows: list = []      # cache baris utk filter pencarian
        # v3.11.58 — snapshot KATEGORI pra-manual per nama (key kanonik
        # norm_nama_barang_key): diisi first-seen oleh
        # _apply_kategori_manual_live; dipulihkan _kategori_revert_manual_live
        # saat HAPUS mapping (instant-revert — lihat sana).
        self._kat_pra_manual: dict = {}
        # v3.11.58 — identitas frame kategori_4217_df yang terakhir dipakai
        # menulis baseline kategori_seen.json + seen PRA-perluasan saat run
        # (acuan penanda BARU utk semua refresh frame itu — guard per-RUN:
        # penanda BARU tak lagi terserap/hilang oleh refresh card akibat
        # aksi identify/edit/hapus mapping).
        self._kat_seen_frame = None
        self._kat_seen_at_run = None
        self._log_line_count = 0
        self._run_start_time: float | None = None
        self._elapsed_after_id = None
        # v3.11.10 — FIX (audit 3-d #14 / probe3): token GENERASI run —
        # dinaikkan tiap _start_pipeline; callback per-run yang dijadwalkan
        # utk generasi lama (done-handler/elapsed/preflight via after(0))
        # no-op supaya stale done run LAMA tak membunuh state run BARU
        # (is_running bohong False, ⏹ mati, elapsed mati — run baru tak
        # bisa dihentikan).
        self._run_generation = 0
        # v3.11.10 — FIX (audit 3-d #15 / probe13): guard re-entri export
        # — job handle run_async memang dibuang (app tidak menyimpannya),
        # jadi app sendiri yang menandai sibuk; _sync_export_buttons ikut
        # membaca flag ini (tombol 💾 tetap disabled selama export jalan).
        self._export_busy = False
        # FIX D-04: penghitung file Excel yang di-skip reader (terkunci/
        # hilang/rusak) — dihitung dari log pipeline, ditampilkan saat
        # pipeline selesai supaya data parsial tidak disembunyikan.
        self._skipped_files = 0
        # v3.9.69 — P1.2 (audit eksternal ke-2): penghitung peringatan
        # FORMAT/pipeline ([fn_XXXX] WARNING · combine_folder · 4217 ·
        # Append1 · Harga 41.09 — pola _PIPELINE_WARN_RE) — peringatan
        # skema tidak lagi berakhir di balik status hijau "SELESAI".
        self._schema_warnings = 0
        # v3.9.37 — waktu pipeline TERAKHIR selesai (time.time()) — acuan
        # umur data statusbar ('Data: dd-mm HH:MM').
        self._last_run_finished_at: float | None = None
        # v3.14.1 — FIX S-18: waktu MULAI run sukses TERAKHIR — basis flag
        # "● berubah" dialog 🔄 Refresh File Sumber (waktu SELESAI melewati-
        # kan file yang berubah DI TENGAH run: dibaca versi lama lalu
        # mtime-nya < waktu selesai → tak pernah ditandai "berubah"
        # padahal data yang tampil belum memuat revisinya).
        self._last_run_started_at: float | None = None

        # v3.2: store follow-up bersama (persist followup.json)
        self.followup_store = FollowUpStore()
        # v3.3: cache pivot Deviasi dibagi GR & PCS (compute 1×, bukan 2×)
        self._deviasi_pivot_cache = SharedPivotCache()
        # v3.9: TANGGAL H dibagi GR & PCS — input 1× (di tab GR), berlaku
        # di kedua tab (permintaan user: tidak double input)
        # v3.9.22: fallback awal 26 (user: "Tanggal harusnya tanggal 26
        # bukan dari tanggal 25"); setelah data dimuat DeviasiView mengatur
        # H DINAMIS ke tanggal SO nonzero terakhir (data user sampai 26).
        # v3.11.11 — nilai awal kini DETEKSI HARI INI: hari SO standar
        # {7,14,25} terdekat ke belakang dari tanggal kalender (user:
        # "nilai H bisa gak detect tanggal terdekat? misal sekarang kan
        # tanggal 28 oh berarti H terdekat nya ke 25 ... misal Sekarang
        # tanggal 20 maka h = 14"); setelah data dimuat, load_data tetap
        # men-snap relatif ke tanggal SO terakhir data.
        # v3.11.56 — PRE-SET PRA-PIPELINE (user: "sekarang aku bisa set
        # kolom H ... sebelum pipeline biar gak nunggu loading 2x"):
        # h_preset settings.json (kartu pra-pipeline tab 🚀 Proses) →
        # nilai awal = preset + DIKUNCI (lock_preset): load_data TIDAK
        # men-snap H ke tanggal SO terakhir data — render pertama
        # pipeline LANGSUNG memakai H pilihan user. None (default /
        # checkbox "Auto") = deteksi hari-standar + snap data (perilaku
        # lama utuh).
        self._h_preset = load_h_preset()
        self._shared_h = SharedTanggalH(
            self._h_preset if self._h_preset is not None
            else SharedTanggalH.detect_standard_h())
        if self._h_preset is not None:
            self._shared_h.lock_preset(self._h_preset)
        # v3.9.21: AMBANG ACR to BOM dibagi GR & PCS (user: "threshold
        # > 80% absolute dan aku bisa atur") — spinbox kedua tab sinkron;
        # nilai bertahan lintas sesi (settings.json), default 80.
        self._shared_acr = SharedACRThreshold(load_acr_threshold())
        # v3.11.12 — ambang COM Tinggi/Rendah dibagi GR & PCS (user:
        # "bisa gak set 50% > atau <") — persist settings.json key
        # com_ambang_pct (default 90 — v3.11.30 user: "Default 90% aja").
        self._shared_com = SharedComAmbang(load_com_ambang())
        # v3.11.40 — MODE SALDO SISTEM dibagi GR & PCS (user: "2 mode
        # saldo sistem — default folder 42.17 / opsi pivot saldo akhir")
        # — persist settings.json key saldo_sistem_mode (default "4217" —
        # user: "saat ini sudah benar"). Combobox kartu Filter kedua tab
        # sinkron; ganti = invalidasi SharedPivotCache + refresh.
        self._shared_saldo_sistem = SharedSaldoSistemMode(
            load_saldo_sistem_mode())
        # v3.11.56 — U6: ambang Drastis / Hitung Manual dibagi GR & PCS
        # (dulu HARDCODED 50 / 1.3 di compute CEK) — spinbox kartu Filter
        # kedua tab + kartu pra-pipeline tab Proses; persist settings.json
        # (default 50 / 1.3 = perilaku lama PERSIS).
        self._shared_drastis = SharedDrastisAmbang(load_drastis_ambang())
        self._shared_manual = SharedManualAmbang(load_manual_ambang())
        # v3.20.0 — MODE TAMPILAN CEK dibagi GR & PCS (user: "isi dari
        # kolom Cek apakah tidak terlalu panjang jika dimerger semua
        # temuan nya jadi 1 baris gitu? atau ada opsi lain? Cari opsi
        # terbaik ya") — Ringkas (DEFAULT) = label utama + badge '+n';
        # toggle tombol toolbar kedua tab; persist settings.json key
        # cek_ringkas; display-only (tanpa invalidasi pivot cache).
        self._shared_cek_ringkas = SharedCekRingkas(load_cek_ringkas())
        # v3.18.6 — seleksi KATEGORI dibagi tab 📦 Deviasi GR & 🧩 PCS &
        # 🚨 Radar Anomali (user: "di tab radar anomali juga bisa filter
        # kategori ya misal Deviasi atau packaging sama kaya di tab
        # deviasi gr dan pcs dan kateogri nya ngelink ke deviasi gr dan
        # pcs misal di situ buka apa maka di radar anomali juga bakal
        # memfilter kateogri itu") — pola SharedTanggalH; default dipegang
        # _reset_kategori deviasi_view saat load_data (broadcast).
        self._shared_kategori = SharedKategori("Semua")
        # v3.17.0 — threshold "kronis" (Frek Minus min — anak tab Analisa
        # Kronis) DIHAPUS bersama tab-nya (user: "hapus aja tab analisa
        # kronis dan dead code nya hapus").
        # v3.11.30 — FILE deviasi bulan lalu kini APP-LEVEL (tab 📋
        # Laporan Deviasi dihapus): sumber lalu_provider tab 📦/🧩 +
        # popup Nominal Deviasi. Diisi tombol 📂 'Muat Sekarang' di
        # tab ⚙️ Config (v3.11.53 — auto-load dihapus).
        self._lalu_file_df = None

        # Style ttk (design system global)
        apply_theme(self.root)

        # Build UI
        self._build_toolbar()
        self._build_statusbar()
        # v3.9.48 — mesin zoom CTRL+Scroll (dipasang SETELAH statusbar —
        # badge zoom menulis ke statusbar kanan; lihat _setup_ui_zoom)
        self._setup_ui_zoom()
        self._build_notebook()

        # Redirect stdout/stderr ke queue
        sys.stdout = StreamToQueue(self.log_queue)
        sys.stderr = StreamToQueue(self.log_queue)
        # v3.9.68 — OBSERVABILITAS (audit eksternal T2): warning baca
        # settings.json dari _load_filter_state (dipanggil PRA-redirect)
        # di-flush ke console log begitu StreamToQueue aktif.
        for _w in _FILTER_LOAD_WARNINGS:
            print(_w)

        # Poll queue untuk update log (batched + throttled — freeze fix)
        self._poll_log_queue()

        # Load config awal ke tab Config
        self._load_config_to_form()

        # v3.9.65 — TERAPKAN ZOOM STARTUP (user: "bisa gak waktu aku buka
        # udah ke zoom out"): seluruh UI (toolbar/statusbar/notebook/semua
        # tree) sudah terbangun → efek berlapis _apply_ui_zoom bekerja
        # lengkap (named font + rowheight + auto-fit kolom + badge).
        # resize_window=False — ukuran/maximize jendela dikuasai restore
        # F8 di atas; zoom startup mengecilkan KONTEN saja. Target =
        # ui_zoom tersimpan (settings.json) atau UI_ZOOM_DEFAULT 0.8.
        # self.ui_zoom masih 1.0 (baseline state) → panggilan di bawah
        # selalu EFEKTIF (bukan no-op); bila target persis 1.0 → skip
        # (tidak ada yang perlu di-scale).
        _z_target = round(min(UI_ZOOM_MAX, max(UI_ZOOM_MIN,
                                               self._startup_ui_zoom)), 2)
        if abs(_z_target - 1.0) > 1e-6:
            self._apply_ui_zoom(_z_target, resize_window=False)

        # v3.9.33 — AUDIT FIX (48-c LOW): tombol X / WM_DELETE_WINDOW — dulu
        # TANPA handler (48-f: tidak ada WM_DELETE_WINDOW) → pipeline hidup
        # saat window ditutup → after() TclError ganda di thread daemon.
        self.root.protocol("WM_DELETE_WINDOW", self._on_close_window)

    # =====================================================================
    # SHELL: TOOLBAR + STATUSBAR + NOTEBOOK
    # =====================================================================
    def _build_toolbar(self):
        self.toolbar = Toolbar(self.root, APP_TITLE, APP_VERSION)
        self.toolbar.pack(side=tk.TOP, fill=tk.X)

        # v3.9.37 — ↻ Refresh Sumber: dialog pilih file sumber yang mau
        # dibaca ulang (selektif — file lain dari cache bacaan).
        # v3.9.59 — FIX 2a-09/2f-13: glyph ↻ + SATU label kanonik per aksi
        # (tombol tab Proses dulu '🔄 Refresh File Sumber…' — dua label
        # untuk dialog yang sama membuat user ragu itu fitur berbeda).
        self.btn_refresh_tb = self.toolbar.add_action(
            "↻ Refresh Sumber", command=self._open_refresh_dialog)
        self.btn_export_tb = self.toolbar.add_action(
            "💾 Export Excel", command=self._export_excel, accent=True)
        # FIX A-02 (audit 2-a): set_enabled → tombol disabled TAMPAK dim
        # (abu) — bukan configure(state) yang meninggalkan warna teal.
        self.btn_export_tb.set_enabled(False)

    def _build_statusbar(self):
        self.statusbar = StatusBar(self.root)
        self.statusbar.pack(side=tk.BOTTOM, fill=tk.X)
        self.statusbar.set_right(f"v{APP_VERSION} · Python Edition")
        # v3.9.59 — FIX 2a-06 (audit 2-a): discoverability zoom — teks
        # status AWAL menyebut CTRL+roda SEKALI (hint '(CTRL+roda)' badge
        # kanan memang hanya tampil saat zoom ≠ 100% — kontrak test §58
        # dipertahankan; dulu user baru tahu fitur zoom ada SETELAH tak
        # sengaja menekan CTRL sambil scroll).
        self.statusbar.set_status(
            "SIAP — menunggu perintah · CTRL+roda = zoom tampilan", C_GREEN)

    # =====================================================================
    # v3.9.48 — ZOOM UI RUNTIME (CTRL + Scroll) — user: "bisa gak kalau
    # aku CTRL + Scroll mouse jadi zoom in dan zoom out?"
    # =====================================================================
    def _read_dpi_scale(self) -> float:
        """Skala DPI efektif utk KOMPENSASI GEOMETRI (Windows + DpiAware
        sukses): winfo_fpixels('1i')/96 — layar 125% → 1.25, 150% → 1.5.
        Proses DPI-unaware (\"DpiAware\": false) melihat 96 virtual → 1.0
        (geometry polos = pipeline lama persis). Non-Windows → 1.0 (X11/
        macOS tak bitmap-stretch; ukuran lama sudah benar di sana).
        Dibaca SEKALI di startup SETELAH main() memasang awareness+scaling
        DPI — jangan dibaca ulang setelah zoom (fpixels ikut tk scaling).
        """
        try:
            if sys.platform != "win32":
                return 1.0
            return max(1.0, round(self.root.winfo_fpixels("1i") / 96.0, 2))
        except tk.TclError:
            return 1.0

    def _setup_ui_zoom(self):
        """Pasang seluruh mesin zoom runtime:
        - handler roda-CTRL → registry theme (semua widget scrollable
          memanggil ctrl_wheel_dispatch via bind_ctrl_zoom — spesifisitas
          pattern Tk memangkas scroll ganda);
        - fallback bind_all utk area NON-scrollable (frame/label/kartu —
          tak ada binding roda lain yang bisa bentrok);
        - kelas Listbox (popdown Combobox — satu-satunya kelas scrollable
          tanpa factory choke-point);
        - badge persen zoom di status bar kanan (hint cara pakai)."""
        set_zoom_wheel_handler(self._on_zoom_wheel)
        for _seq in ("<Control-MouseWheel>", "<Control-Button-4>",
                     "<Control-Button-5>"):
            self.root.bind_all(_seq, self._on_zoom_wheel)
            self.root.bind_class("Listbox", _seq, ctrl_wheel_dispatch)
        # v3.9.72 — FIX 4 (audit UX 2-c): SHORTCUT KEYBOARD.
        # Audit: zoom hanya via CTRL+roda (pengguna keyboard-only tak
        # bisa zoom — WCAG 2.1.1), run pipeline hanya via tombol 🚀 MULAI
        # (tanpa F5/Ctrl+R standar desktop). Kini:
        #   CTRL + / CTRL =  → zoom in 1 langkah (jalur _zoom_step —
        #                      burst keyboard ikut di-debounce, bukan
        #                      refit-storm; keysym kp_add/kp_equal numpad
        #                      ikut ditangkap)
        #   CTRL −          → zoom out 1 langkah
        #   CTRL 0          → reset ke UI_ZOOM_DEFAULT (0.8 — "normal"
        #                      app ini; jalur _apply_ui_zoom langsung =
        #      sinkron, mengambil alih flush pending seperti panggilan
        #      programatik lain)
        #   F5 / CTRL+R     → jalankan pipeline (guard is_running: no-op
        #                      senyap saat sedang berjalan — TANPA dialog
        #                      spam, beda dgn klik tombol yang informatif)
        # Semua handler return "break" (mematikan propagasi bindtag —
        # pola _on_zoom_wheel).
        for _seq in ("<Control-plus>", "<Control-equal>",
                     "<Control-KP_Add>", "<Control-KP_Equal>"):
            self.root.bind_all(_seq, self._on_zoom_key_in)
        self.root.bind_all("<Control-minus>", self._on_zoom_key_out)
        self.root.bind_all("<Control-KP_Subtract>", self._on_zoom_key_out)
        self.root.bind_all("<Control-0>", self._on_zoom_key_reset)
        self.root.bind_all("<F5>", self._on_run_shortcut)
        for _seq in ("<Control-r>", "<Control-R>"):
            self.root.bind_all(_seq, self._on_run_shortcut)
        self._update_zoom_badge()

    def _on_zoom_key_in(self, event=None):
        """v3.9.72 — FIX 4: CTRL+/= zoom in 1 langkah (debounce burst)."""
        self._zoom_step(1)
        return "break"

    def _on_zoom_key_out(self, event=None):
        """v3.9.72 — FIX 4: CTRL− zoom out 1 langkah (debounce burst)."""
        self._zoom_step(-1)
        return "break"

    def _on_zoom_key_reset(self, event=None):
        """v3.9.72 — FIX 4: CTRL0 reset zoom ke default startup (0.8)."""
        try:
            self._apply_ui_zoom(UI_ZOOM_DEFAULT)
        except tk.TclError:
            pass
        return "break"

    def _on_run_shortcut(self, event=None):
        """v3.9.72 — FIX 4: F5/Ctrl+R jalankan pipeline (no-op senyap
        saat sedang berjalan — anti dialog spam dari keyboard repeat).
        v3.11.10 — FIX (audit 3-d #16 / probe4): fase MENGHENTIKAN (⏹
        diklik, worker masih berjalan ke checkpoint — bisa detik di file
        besar) kini JUGA senyap: hint statusbar saja, TANPA dialog (dulu
        tiap auto-repeat F5 memunculkan 1 dialog modal "Masih
        Menghentikan" dari guard-2 _start_pipeline — 3 tekan = 3 dialog,
        ±30/detik saat key ditekan terus — melanggar kontrak anti-spam
        handler ini sendiri; dialog inform tetap utk jalur mouse/tombol
        MULAI yang memang disabled di fase ini)."""
        if getattr(self, "is_running", False):
            return "break"
        worker = getattr(self, "worker_thread", None)
        if worker is not None and worker.is_alive():
            # v3.11.10 — FIX (audit 3-d #16): senyap konsisten fase
            # running; hint statusbar idempoten utk auto-repeat (teks
            # sama ditulis ulang — visualnya tetap satu baris).
            self.statusbar.set_status(
                "Pipeline masih berhenti di checkpoint — tunggu sebentar, "
                "lalu tekan F5 lagi…", C_AMBER)
            return "break"
        self._start_pipeline(refresh_files=False)
        return "break"

    def _on_zoom_wheel(self, event):
        """CTRL + roda: arah atas = perbesar, bawah = perkecil.
        Windows/macOS: event.delta (±120 per notch, trackpad bisa kecil);
        X11: event.num 4 (naik) / 5 (turun).
        Selalu return \"break\" — mematikan binding kelas pada bindtag
        berikutnya supaya tabel/log TIDAK ikut bergulir saat zoom.

        FIX 6a-04: magnitudo delta kini DIHITUNG — akumulator delta
        pecahan (pola enable_smooth_wheel_list): kontribusi delta/120
        dijumlahkan, ``int(acc)`` langkah UI_ZOOM_STEP diterapkan, sisa
        dibawa ke event berikutnya; berbalik arah → sisa arah lama
        dibuang. Dulu hanya TANDA delta yang dipakai (±10% per EVENT):
        roda/trackpad resolusi tinggi mengirim delta < 120 per event
        (banyak event kecil per notch fisik) → 1 notch = +120% zoom
        (langsung clamp 200%), praktis tak terkendali di kelas device
        itu. X11 Button-4/5 tetap 1 langkah per event (perilaku lama).

        v3.9.72 — FIX (audit UX 2-c / perf): langkah kini masuk
        _zoom_step() yang MENDEBOUNCE BURST — roda berputar cepat =
        efek visual + refit kolom SEKALI di ujung burst (dulu 126-154ms
        per langkah ×6 notch = 0,76-1,54s UI beku; lihat ZOOM_BURST_MS).
        Nilai self.ui_zoom tetap berubah SEGERA per langkah (kontrak
        test §58/§68 membaca nilai tanpa menunggu timer)."""
        _d = getattr(event, "delta", 0) or 0
        if _d:
            acc = getattr(self, "_zoom_wheel_acc", 0.0)
            # FIX 6a-04: berbalik arah → buang sisa akumulator ARAH LAMA
            # (tanpa ini sisa arah lama 'memakan' notch pertama arah baru)
            if acc and ((_d > 0) != (acc > 0)):
                acc = 0.0
            acc += _d / 120.0
            steps = int(acc)          # potong menuju nol; sisa dibawa
            self._zoom_wheel_acc = acc - steps
            if steps:
                self._zoom_step(steps)
            return "break"
        _num = getattr(event, "num", 0) or 0
        if _num == 4:
            self._zoom_step(1)
        elif _num == 5:
            self._zoom_step(-1)
        return "break"

    def _zoom_step(self, steps: int):
        """v3.9.72 — FIX (audit UX 2-c): jalur anti-jank utk SATU/BEBERAPA
        langkah zoom — dipakai roda-CTRL (Windows delta / X11 Button-4/5)
        DAN shortcut keyboard Ctrl+plus/minus (FIX 4) supaya keyboard
        burst juga tidak refit-storm.

        DESAIN (mengapa BUKAN debounce penuh di level handler roda):
        - §58(d/g) meng-assert zoom/font/rowheight/jendela/badge SINKRON
          seketika setelah SATU notch dari roda idle → langkah PERTAMA
          tetap memanggil _apply_ui_zoom efek-murah-sinkron (refit kolom
          — bagian ±60ms termahal — yang DITANGGUHKAN; tidak pernah
          di-assert di jalur roda).
        - §68(6a-04) membaca self.ui_zoom SEGERA per langkah pembentuk
          notch (root.update() tidak memajukan waktu 130ms) → di dalam
          burst, STATE di-update sinkron dan efek visualnya menyusul di
          _zoom_flush tunggal (after(ZOOM_BURST_MS) terus di-re-schedule
          selama langkah masih datang).
        - §58(f): di batas clamp 50%/200% langkah = no-op senyap.
        Clamp & pembulatan target IDENTIK _apply_ui_zoom supaya nilai
        state tidak bisa berbeda antar jalur."""
        _target = round(min(UI_ZOOM_MAX, max(
            UI_ZOOM_MIN, self.ui_zoom + steps * UI_ZOOM_STEP)), 2)
        if abs(_target - self.ui_zoom) < 1e-6:
            return   # di batas clamp — no-op (kontrak §58f)
        _now = time.monotonic()
        _hot = (self._zoom_after_id is not None
                or (_now - self._zoom_last_step_at)
                < ZOOM_BURST_MS / 1000.0)
        self._zoom_last_step_at = _now
        if not _hot:
            # Leading edge — langkah tunggal (roda idle): efek murah
            # SINKRON (font/tema/jendela/badge: kontrak §58d); refit
            # kolom dijadwalkan bersama flush (bagian ±60ms termahal).
            # (_apply_ui_zoom meng-reset _zoom_pending → pasang ULANG
            # SETELAH panggilan, urutan penting supaya flush tetap tahu
            # targetnya dan menjalankan refit yang ditangguhkan.)
            self._apply_ui_zoom(_target, refit_columns=False)
        else:
            # Burst: STATE segera (kontrak §68 — ui_zoom == target tepat
            # setelah event), efek visual digabung ke flush tunggal.
            self.ui_zoom = _target
        self._zoom_pending = _target
        self._schedule_zoom_flush()

    def _schedule_zoom_flush(self):
        """v3.9.72 — (re-)jadwalkan flush debounce zoom: selama langkah
        roda/keyboard terus datang dalam jendela ZOOM_BURST_MS, timer
        di-cancel & dipasang ulang → efek visual + refit kolom total
        hanya SEKALI di ujung burst."""
        if self._zoom_after_id is not None:
            with contextlib.suppress(Exception):
                self.root.after_cancel(self._zoom_after_id)
        self._zoom_after_id = self.root.after(
            ZOOM_BURST_MS, self._zoom_flush)

    def _zoom_flush(self):
        """v3.9.72 — ujung burst/idle: jalankan efek visual zoom pada
        target final SEKALI (font/tema/jendela/badge + REFIT SEMUA kolom
        tree — bagian termahal yang sengaja ditangguhkan _zoom_step).
        Guard 'basi': bila _apply_ui_zoom dipanggil LANGSUNG di tengah
        penantian (test/startup/Ctrl+0), pending ini sudah terwakili →
        nilai state tak cocok lagi → skip."""
        self._zoom_after_id = None
        _t = self._zoom_pending
        self._zoom_pending = None
        if _t is None or abs(_t - self.ui_zoom) > 1e-6:
            return   # basi — di-supersede pemanggilan langsung
        self._apply_zoom_effects()   # paksa efek pada self.ui_zoom aktif

    def _apply_ui_zoom(self, value: float,
                       resize_window: bool = True,
                       refit_columns: bool = True) -> bool:
        """Terapkan zoom UI (clamp 50%–200%, bulat 2 desimal). Return
        True bila zoom benar-benar berubah (nilai sama = no-op).

        v3.9.72 — param ``refit_columns`` (FIX audit UX 2-c): False =
        lewati _refit_all_tree_columns (bagian ±60ms termahal). Dipakai
        jalur RODA/_zoom_step (refit digabung ke flush debounce supaya
        burst tidak refit-storm). Pemanggilan LANGSUNG (test § v3.9.50 /
        startup) tetap default True = sinkron penuh — kontrak test
        meng-assert lebar kolom & geometry SEGERA pasca panggilan.
        Pemanggilan langsung juga MEMBATALKAN flush pending (state-nya
        diambil alih; guard 'basi' _zoom_flush = sabuk kedua).

        Efek berlapis (urutan penting — style font membaca zoom aktif):
        (1) FONT NAMED: set_ui_scale + rescale_named_fonts — semua teks
            (ttk style, tk widget, tag tree, konsol log, popup TERBUKA)
            re-render HIDUP;
        (2) STYLE TABEL: apply_theme dipasang ULANG (idempoten) —
            rowheight = 30×zoom (font baris membesar; rowheight statis
            akan memotong teks) + style font ikut ter-refresh;
        (3) JENDELA: ukuran × rasio zoom (menghormati resize manual user;
            clamp batas layar + 400×300 minimum) + minsize proporsional;
        (4) CACHE RENDER: rowheight berubah → cache CellColorOverlay +
            batching insert virtual di-invalidasi (label sel warna tak
            tertinggal di posisi lama);
        (5) BADGE persen di status bar kanan.

        v3.9.65 — resize_window=False (STARTUP): terapkan FONT/ROWHEIGHT/
        KOLOM saja TANPA mengubah ukuran jendela — jendela dibuka persis
        seperti state tersimpan (maximized/float) & konten ter-zoom-out
        → lebih banyak baris terlihat (semantik 'sudah ke zoom out saat
        dibuka'); jendela baru ×rasio saat user CTRL+roda (jalur lama).
        Runtime CTRL+roda tetap resize_window=True (perilaku v3.9.48
        utuh)."""
        _new = round(min(UI_ZOOM_MAX, max(UI_ZOOM_MIN, value)), 2)
        _old = self.ui_zoom
        if abs(_new - _old) < 1e-6:
            return False
        self.ui_zoom = _new
        # v3.9.72 — pemanggilan LANGSUNG mengambil alih flush pending:
        # efeknya sudah sinkron di bawah — timer debounce tidak perlu
        # jalan (nilai state & visual akan sama).
        if self._zoom_after_id is not None:
            with contextlib.suppress(Exception):
                self.root.after_cancel(self._zoom_after_id)
            self._zoom_after_id = None
        self._zoom_pending = None
        self._apply_zoom_effects(resize_window=resize_window,
                                 refit_columns=refit_columns)
        return True

    def _apply_zoom_effects(self, resize_window: bool = True,
                            refit_columns: bool = True):
        """v3.9.72 — lapisan EFEK zoom pada self.ui_zoom AKTIF (dipisah
        dari _apply_ui_zoom supaya _zoom_flush bisa MEMAKSA efek pada
        target yang nilai statenya sudah terpasang oleh jalur burst).
        Idempoten: font/tema/jendela/badge pada nilai sama = no-op murah
        (configure size sama, geometry string sama, teks badge sama)."""
        _new = self.ui_zoom
        # (1) named font bersama — live ke semua pemakai
        set_ui_scale(_new)
        rescale_named_fonts()
        # (2) re-apply theme: rowheight + font style (idempoten)
        with contextlib.suppress(Exception):
            apply_theme(self.root)
        # (2b) v3.9.50 — [MAJOR 3-a] RE-FIT KOLOM SEMUA TABEL: font ter-
        # zoom + bounds auto_fit ter-skala → kolom mengikuti zoom (dulu
        # hanya font/rowheight/jendela — konten tabel terpotong di zoom
        # >±110% karena clamp max_width statis 340px).
        # v3.9.72 — refit_columns=False (jalur roda): DITANGGUHKAN ke
        # flush debounce (lihat _zoom_step) — walk SEMUA tree + Font.
        # measure per kolom (±60ms) tidak pernah per langkah burst.
        if refit_columns:
            self._refit_all_tree_columns()
        # (3) jendela + minsize proporsional — v3.9.50: target = BASE×zoom
        # (bukan current×rasio) supaya round-trip lewat clamp layar pulih
        # eksak; resize manual terus ditrack ke base via _on_root_configure.
        # v3.9.65 — resize_window=False (startup) LEWATI geometry: ukuran
        # jendela dikuasai penuh oleh restore window_state (F8) — zoom
        # startup hanya mengecilkan KONTEN; base/expected tak disentuh.
        with contextlib.suppress(Exception):
            if resize_window and self._zoom_base_wh is not None:
                _bw, _bh = self._zoom_base_wh
                _sw, _sh = (self.root.winfo_screenwidth(),
                            self.root.winfo_screenheight())
                _tw = int(min(max(round(_bw * _new), 400), _sw))
                _th = int(min(max(round(_bh * _new), 300), _sh))
                self.root.geometry(f"{_tw}x{_th}")
                self._zoom_expected_wh = (_tw, _th)
            _ms = self._dpi_scale * _new
            # v3.9.50 — [MINOR 3-a] clamp minsize ke FRAKSI layar (85%):
            # dulu clamp 100% layar → di zoom 200% minsize = layar penuh
            # → user tak bisa mengecilkan jendela sama sekali.
            self.root.minsize(
                min(round(WINDOW_MIN[0] * _ms),
                    int(self.root.winfo_screenwidth() * 0.85)),
                min(round(WINDOW_MIN[1] * _ms),
                    int(self.root.winfo_screenheight() * 0.85)))
        # (4) cache render overlay/tree (rowheight berubah)
        self._invalidate_tree_render_caches()
        # (5) badge
        self._update_zoom_badge()
        # (5b) v3.9.59 — FIX 2a-05: font baris tab ikut membesar saat zoom
        # → cek label compact (debounce — geometry baru belum diterapkan
        # saat baris ini berjalan, <Configure> akan menyusul).
        self._schedule_tab_label_fit()

    def _on_root_configure(self, event):
        """v3.9.50 — [MINOR 3-a] lacak ukuran jendela utk base zoom.

        <Configure> TERIKAT di root menerima event CHILD widget JUGA
        (diprobe: event noteboo/toolbar ber-ukuran inset sampai ke
        binding root — ukuran child akan MENGKORUPSI base). Filter:
        hanya event milik ROOT sendiri (event.widget == root — diprobe
        terpisah: atribut .widget child ≠ root) yang diproses; event
        root yang match _zoom_expected_wh (ukuran yang KITA minta via
        geometry — termasuk hasil clamp layar oleh zoom aplikasi) →
        BUKAN resize user: base tak disentuh (round-trip eksak); beda →
        resize MANUAL user (WM) → base diperbarui = (current/zoom).
        Abaikan ukuran pra-map (< 400×300 — artefak inisialisasi Tk)."""
        with contextlib.suppress(Exception):
            if str(getattr(event, "widget", "")) != str(self.root):
                return
            _w, _h = int(getattr(event, "width", 0) or 0), \
                int(getattr(event, "height", 0) or 0)
            if _w < 400 or _h < 300:
                return
            if (_w, _h) == self._zoom_expected_wh:
                return
            _z = self.ui_zoom or UI_ZOOM_DEFAULT
            self._zoom_base_wh = (max(400, round(_w / _z)),
                                  max(300, round(_h / _z)))
            self._zoom_expected_wh = (_w, _h)

    def _refit_all_tree_columns(self):
        """v3.9.50 — [MAJOR 3-a] auto-fit ULANG semua tree setelah zoom.

        Walk recursive SEMUA widget (root + notebook semua tab + popup
        Toplevel + clone ⛶): tiap ttk.Treeview di-auto_fit_columns dgn
        bounds ter-skala ui_scale + pengukuran font(10) ter-zoom —
        deterministik dari konten (tanpa drift pembulatan rasio ×multi-
        langkah), idempoten, dan konsisten dgn apa yang auto-fit render
        data berikutnya akan hasilkan. Tree kosong hanya mengukur heading
        (murah). Popup yang sedang TERBUKA ikut (janji 'zoom seluruh UI').
        v3.9.51 — strip warna header kolom In (HeadingTintOverlay) ikut
        di-reposisi (lebar kolom berubah pasca auto-fit).
        v3.9.55 — merge-vertikal Rank kini NATIVE (tanpa overlay) → tidak
        ada reposisi overlay rank lagi (RankMergeOverlay dihapus)."""
        def _walk(_w):
            try:
                _kids = _w.winfo_children()
            except tk.TclError:
                return
            for _ch in _kids:
                _walk(_ch)
            if isinstance(_w, ttk.Treeview):
                with contextlib.suppress(Exception):
                    auto_fit_columns(_w)
                # v3.9.51 — reposisi strip header kolom In (bila ada)
                _tint = getattr(_w, "_heading_tint", None)
                if _tint is not None and getattr(_tint, "_alive", False):
                    with contextlib.suppress(Exception):
                        _tint.refresh()
                # v3.9.55 — merge-vertikal Rank kini NATIVE (nilai head +
                # band — RankMergeOverlay dihapus) → tak ada overlay yang
                # perlu di-reposisi pasca auto-fit.
        with contextlib.suppress(Exception):
            _walk(self.root)

    def _invalidate_tree_render_caches(self):
        """Invalidasi cache render SEMUA tree (termasuk popup/clone ⤢):
        CellColorOverlay (v3.9.40) menyimpan (style, rowheight, font) di
        cache sampai <Configure> — zoom di batas layar bisa TIDAK mengubah
        ukuran widget (clamp) → tanpa invalidasi eksplisit, label sel
        warna tertinggal di posisi rowheight lama & batching insert
        virtual salah hitung baris."""
        def _walk(_w):
            try:
                _kids = _w.winfo_children()
            except tk.TclError:
                return
            for _ch in _kids:
                _walk(_ch)
            _ov = getattr(_w, "_cell_color_overlay", None)
            if _ov is not None and getattr(_ov, "_alive", False):
                with contextlib.suppress(Exception):
                    _ov._invalidate_render_cache()
                    _ov._schedule()
        with contextlib.suppress(Exception):
            _walk(self.root)

    def _update_zoom_badge(self):
        """Badge zoom di status bar kanan: hint \"(CTRL+roda)\" tampil
        saat zoom ≠ 100% supaya fitur bisa ditemukan tanpa baca README;
        100% = teks versi polos (identik v3.9.47 — test lama utuh)."""
        with contextlib.suppress(Exception):
            if abs(self.ui_zoom - 1.0) < 1e-6:
                self.statusbar.set_right(f"v{APP_VERSION} · Python Edition")
            else:
                self.statusbar.set_right(
                    f"v{APP_VERSION} · Zoom "
                    f"{round(self.ui_zoom * 100)}% (CTRL+roda) · "
                    f"Python Edition")

    def _data_time_suffix(self) -> str:
        """v3.9.59 — FIX 2f-17 (audit 2-f): umur data terakhir untuk
        statusbar — ' · Data: dd-mm HH:MM' (kosong bila belum pernah
        ada data). Dulu waktu proses terakhir hanya hidup di dalam
        dialog 🔄 Refresh — user tak bisa menilai kesegaran tabel dari
        UI utama."""
        _ts = getattr(self, "_last_run_finished_at", None)
        if not _ts:
            return ""
        return " · Data: " + time.strftime("%d-%m %H:%M",
                                           time.localtime(_ts))

    def _focus_notebook_content(self):
        """v3.9.59 — FIX 2a-11 (audit 2-a): pindahkan fokus keyboard ke
        konten tab AKTIF setelah pergantian tab programatik (pipeline
        selesai → tab Pivot). Dipanggil via after_idle supaya tidak
        mencuri fokus saat user sedang mengetik (Entry/Text/Spinbox
        aktif → skip). Tanpa ini fokus menempel di root: pengguna
        keyboard (Tab/panah/Home) harus klik dulu sebelum bisa
        navigasi tabel."""
        with contextlib.suppress(Exception):
            _cur = self.root.focus_get()
            if isinstance(_cur, (tk.Entry, tk.Text, tk.Spinbox,
                                 ttk.Spinbox)):
                return   # user sedang mengetik — jangan ganggu
            self.notebook.focus_set()   # minimal: Ctrl+Tab traversal hidup
            _sel = self.notebook.select()
            if not _sel:
                return
            _tab = self.root.nametowidget(_sel)
            _stack = list(_tab.winfo_children())
            while _stack:   # BFS → tree pertama tab aktif = fokus tabel
                _w = _stack.pop(0)
                if isinstance(_w, ttk.Treeview):
                    _w.focus_set()
                    return
                _stack.extend(_w.winfo_children())

    def _go_to_proses_tab(self):
        """v3.9.59 — FIX 2a-11 (audit 2-a): pindah ke tab 🚀 Proses secara
        programatik (tombol 'ke tab Proses' di view kosong +
        _start_pipeline) lalu pindahkan fokus keyboard ke konten tab
        via after_idle (lihat _focus_notebook_content). Dulu fokus
        menempel di tombol pemicu/root — pengguna keyboard harus KLIK
        dulu setelah pindah tab sebelum Tab/panah bekerja."""
        self.notebook.select(self.tab_proses)
        self.root.after_idle(self._focus_notebook_content)

    def _go_to_tab(self, tab):
        """v3.11.56 — U2: pilih tab programatik + fokus konten keyboard
        (generalisasi _go_to_proses_tab — tombol Panel Ringkasan tab
        🚀 Proses)."""
        self.notebook.select(tab)
        self.root.after_idle(self._focus_notebook_content)

    def _go_to_deviasi(self, resto=None, barang=None):
        """v3.11.56 — U2: DEEP-LINK ke tab 📦 Deviasi GR; bila resto/barang
        diberikan (context menu "Buka di Deviasi GR" tab Saldo Minus /
        Rekap Selisih IN / Nominal Deviasi) →
        focus_pair memasang filter kolom + memilih baris pasangan.
        after_idle supaya focus_pair berjalan SETELAH event
        <<NotebookTabChanged>> (ensure_refreshed) — sisa tabrakan refresh
        ditangani guard _busy/_pending deviasi_view._refresh."""
        self.notebook.select(self.tab_deviasi_gr)

        def _after():
            self._focus_notebook_content()
            if resto is not None or barang is not None:
                self.deviasi_gr_view.focus_pair(resto, barang)

        self.root.after_idle(_after)

    def _go_to_deviasi_pcs(self):
        """v3.11.56 — U2: tombol Panel Ringkasan → tab 🧩 Deviasi PCS."""
        self._go_to_tab(self.tab_deviasi_pcs)

    def _select_tab_index(self, idx: int):
        """v3.11.56 — U4: Ctrl+1..9 → pilih tab ke-idx (urutan notebook)
        + fokus konten (pola _go_to_proses_tab)."""
        try:
            tabs = self.notebook.tabs()
        except tk.TclError:
            return
        if 0 <= idx < len(tabs):
            self.notebook.select(idx)
            self.root.after_idle(self._focus_notebook_content)

    def _build_notebook(self):
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(expand=True, fill="both", padx=10, pady=(2, 6))

        self.tab_config = tk.Frame(self.notebook, bg=C_BG)
        self.tab_proses = tk.Frame(self.notebook, bg=C_BG)
        self.tab_pivot = tk.Frame(self.notebook, bg=C_BG)
        self.tab_deviasi_gr = tk.Frame(self.notebook, bg=C_BG)
        self.tab_deviasi_pcs = tk.Frame(self.notebook, bg=C_BG)
        self.tab_anomali_radar = tk.Frame(self.notebook, bg=C_BG)  # v3.18
        self.tab_in_selisih = tk.Frame(self.notebook, bg=C_BG)
        # v3.9.34 — tab 🧮 Nominal Deviasi (Σ nominal per resto)
        self.tab_nominal_resto = tk.Frame(self.notebook, bg=C_BG)
        # v3.12.1 — tab ⚖ Laporan Versus DIHAPUS (user: "hapus tab
        # laporan versus") — frame/notebook/build/view/export + dead
        # code parser kolom ekstranya dibongkar (pola v3.11.30).
        self.tab_followup = tk.Frame(self.notebook, bg=C_BG)
        self.tab_rincian = tk.Frame(self.notebook, bg=C_BG)

        self.notebook.add(self.tab_config, text="⚙️ Config")
        self.notebook.add(self.tab_proses, text="🚀 Proses")
        self.notebook.add(self.tab_pivot, text="🧮 Pivot Table")
        self.notebook.add(self.tab_deviasi_gr, text="📦 Deviasi GR")
        self.notebook.add(self.tab_deviasi_pcs, text="🧩 Deviasi PCS")
        # v3.18 — tab 🚨 Radar Anomali (ke-6 — kelompok Pemeriksaan &
        # Rekonsiliasi, tepat setelah tab deviasi; Rincian PO menjadi #10
        # — tetap terjangkau klik/Ctrl+Tab; user: "jadi 1 aja GR dan PCS
        # sekaligus" — radar SATU tabel lintas satuan).
        self.notebook.add(self.tab_anomali_radar, text="🚨 Radar Anomali")
        self.notebook.add(self.tab_in_selisih, text="📤 Rekap Selisih IN")
        # v3.11.30 — tab 📋 Laporan Deviasi DIHAPUS (user: "Hapus tab
        # laporan deviasi dan dead code nya") — 3 mode (Komparasi/Anomali
        # COM/Nominal H) dibongkar; file deviasi bulan lalu kini
        # app-level (_lalu_file_df — diisi tombol 📂 di tab ⚙️ Config).
        # v3.9.34 — tab 🧮 Nominal Deviasi: Σ harga×qty deviasi per resto
        self.notebook.add(self.tab_nominal_resto,
                          text="💰 Nominal Deviasi")
        self.notebook.add(self.tab_followup, text="☑ Follow Up")
        self.notebook.add(self.tab_rincian, text="🛒 Rincian PO")
        # v3.9.59 — FIX 2a-05: register label FULL per tab + pantau
        # lebar baris tab (fallback label compact saat meluap — badge
        # '☑ Follow Up (N)' ikut lewat _set_tab_label supaya konsisten).
        self._tab_full_labels = {
            str(self.tab_config): "⚙️ Config",
            str(self.tab_proses): "🚀 Proses",
            str(self.tab_pivot): "🧮 Pivot Table",
            str(self.tab_deviasi_gr): "📦 Deviasi GR",
            str(self.tab_deviasi_pcs): "🧩 Deviasi PCS",
            str(self.tab_anomali_radar): "🚨 Radar Anomali",  # v3.18
            str(self.tab_in_selisih): "📤 Rekap Selisih IN",
            str(self.tab_nominal_resto): "💰 Nominal Deviasi",
            str(self.tab_followup): "☑ Follow Up",
            str(self.tab_rincian): "🛒 Rincian PO",
        }
        self._tab_compact_mode = False
        self._tab_fit_after_id = None
        self.notebook.bind("<Configure>", self._on_notebook_configure)
        # v3.2: lazy refresh — tab data hanya compute saat TERLIHAT
        # (setelah pipeline selesai hanya tab aktif yang refresh; tab lain
        # menunggu dipilih → app terasa jauh lebih ringan)
        self.notebook.bind("<<NotebookTabChanged>>",
                           self._on_tab_changed)
        # FIX A-04 (audit 2-a): aktifkan navigasi keyboard antar-tab
        # (Ctrl+Tab / Ctrl+Shift+Tab) — ttk notebook punya mekanisme ini
        # tapi harus di-enable eksplisit dari aplikasi.
        self.notebook.enable_traversal()
        # v3.9.68 — TOOLTIP GRUP ALUR KERJA (audit eksternal T5): hover
        # baris tab → label PENUH + nama kelompok alur kerja (menambakan
        # label compact v3.9.59 saat jendela sempit). Tanpa sidebar /
        # redesign — urutan tab memang sudah mengikuti kelompok sejak
        # awal: Operasional → Pemeriksaan & Rekonsiliasi → Analisis →
        # Tindak Lanjut (rekomendasi pengelompokan audit terpenuhi
        # oleh struktur yang ada; yang kurang hanyalah PENAMAAN yang
        # jelas — tooltip menutup itu tanpa merisikokan layout).
        self._tab_groups = {
            str(self.tab_config): "Operasional",
            str(self.tab_proses): "Operasional",
            str(self.tab_pivot): "Operasional",
            str(self.tab_deviasi_gr): "Pemeriksaan & Rekonsiliasi",
            str(self.tab_deviasi_pcs): "Pemeriksaan & Rekonsiliasi",
            str(self.tab_anomali_radar): "Pemeriksaan & Rekonsiliasi",  # v3.18
            str(self.tab_in_selisih): "Pemeriksaan & Rekonsiliasi",
            str(self.tab_nominal_resto): "Analisis",
            str(self.tab_followup): "Tindak Lanjut",
            str(self.tab_rincian): "Tindak Lanjut",
        }
        self._tab_tooltips = NotebookTabTooltips(
            self.notebook, full_labels=self._tab_full_labels,
            groups=self._tab_groups)
        self._update_followup_badge()
        # v3.11.56 — U5: hint pintasan kontekstual per tab (StatusBar
        # set_hint — kiri badge versi). Dipasang _on_tab_changed + awal
        # (build) — discoverability pintasan tanpa dokumentasi terpisah.
        self._tab_hints = {
            str(self.tab_config):
                "📂 Muat file deviasi bulan lalu · Ctrl+1..9 pindah tab",
            str(self.tab_proses):
                "Set pra-pipeline dulu → 🚀 MULAI PROSES · Ctrl+1..9 pindah tab",
            str(self.tab_pivot):
                "Ctrl+F cari · Ctrl+C salin · ⧩ klik judul kolom = filter "
                "· Ctrl+1..9 pindah tab",
            str(self.tab_deviasi_gr):
                "Ctrl+F cari · ⧩ filter kolom · double-click = rincian "
                "· klik-kanan = opsi · Ctrl+1..9 pindah tab",
            str(self.tab_deviasi_pcs):
                "Ctrl+F cari · ⧩ filter kolom · double-click = rincian "
                "· H diatur di tab 📦 · Ctrl+1..9 pindah tab",
            str(self.tab_anomali_radar):
                "double-click = bukti popup per tanggal · klik-kanan = "
                "Buka di Deviasi GR · ⧩ filter + sort kolom · Ctrl+1..9 "
                "pindah tab",  # v3.18
            str(self.tab_in_selisih):
                "Ctrl+F cari · double-click = rincian IN · klik-kanan baris "
                "= Buka di Deviasi GR · Ctrl+1..9 pindah tab",
            str(self.tab_nominal_resto):
                "double-click resto = rincian · klik-kanan = opsi · anak tab: "
                "Tanpa Harga / Saldo Minus · Ctrl+1..9 pindah tab",
            str(self.tab_followup):
                "✓ = keluarkan entri · export Excel tersedia · Ctrl+1..9 pindah tab",
            str(self.tab_rincian):
                "Ctrl+F cari · Ctrl+C salin · Ctrl+1..9 pindah tab",
        }

        self._build_config_tab()
        self._build_proses_tab()
        self._build_pivot_tab()
        self._build_deviasi_gr_tab()
        self._build_deviasi_pcs_tab()
        self._build_anomali_radar_tab()   # v3.18 — 🚨 Radar Anomali
        self._build_in_selisih_tab()
        self._build_nominal_resto_tab()   # v3.9.34 — tab 🧮
        self._build_followup_tab()
        self._build_rincian_tab()
        self._build_tab_views()  # FIX A-11: routing tab berbasis widget
        # v3.9.61 — ROUTER RODA app-wide (user: "tab rekap selisih in aku
        # masih tidak bisa scroll pakai wheele mouse"): binding Toplevel
        # menggulir scrollable DI BAWAH POINTER (baris leaderboard = Label
        # tanpa binding sendiri — dulu mati) + fallback tabel utama tab
        # AKTIF utk area krom (KPI/Filter/footer). Detail: widgets.
        # install_wheel_router.
        install_wheel_router(self.root,
                             get_primary_scrollable=self._primary_scrollable)
        # v3.9.62 — CARI DI TABEL (Ctrl+F — find-window ala tksheet,
        # in-house): binding di TOPLEVEL (bindtag Toplevel ada di rantai
        # SEMUA anak jendela — pola router roda v3.9.61) menjangkar target
        # = tabel utama tab AKTIF (peta _primary_scrollable yang sama);
        # popup TreeFindPopup non-modal + highlight + Enter/Shift-Enter.
        for _seq in ("<Control-f>", "<Control-F>"):
            self.root.bind(_seq, self._on_find_shortcut)
        # v3.11.56 — U4: NAVIGASI KEYBOARD Ctrl+1..9 = lompat LANGSUNG ke
        # tab ke-n (app punya 9 tab — urutan notebook). Melengkapi
        # Ctrl+Tab traversal (urutan berurutan); binding root (pola
        # Ctrl+F) → hidup di semua konteks fokus. Ctrl+0 tetap = reset
        # zoom (v3.9.48) — tidak bentrok.
        for _i in range(1, 10):
            self.root.bind(
                f"<Control-Key-{_i}>",
                lambda _e, _idx=_i - 1: self._select_tab_index(_idx))
        # v3.11.56 — U5: hint awal utk tab aktif pertama (⚙️ Config —
        # event <<NotebookTabChanged>> baru menembak saat user memilih).
        self._update_status_hint()

    def _on_find_shortcut(self, _event=None):
        """v3.9.62 — Ctrl+F: buka/fokus popup Cari di tabel tab aktif
        (tab Config/Proses tanpa tabel data → no-op senyap)."""
        tree = self._primary_scrollable()
        if tree is not None:
            open_tree_find(tree)

    def _update_status_hint(self, sel: str | None = None):
        """v3.11.56 — U5: pasang hint pintasan statusbar utk tab aktif.

        Dipanggil _on_tab_changed (tiap ganti tab) + akhir _build_notebook
        (tab awal). Hint dekoratif — kegagalan apa pun di-swallow supaya
        tak pernah mengganggu navigasi."""
        with contextlib.suppress(Exception):
            if sel is None:
                sel = self.notebook.select()
            hints = getattr(self, "_tab_hints", None)
            sb = getattr(self, "statusbar", None)
            if hints and sb is not None:
                sb.set_hint(hints.get(str(sel), ""))

    def _on_tab_changed(self, _event=None):
        """Tab baru dipilih → pastikan view-nya sudah di-refresh.

        FIX A-11 (audit 2-a): routing berbasis WIDGET FRAME (bukan index
        angka) — v3.9.9 terpaksa reindex manual saat Pareto disisipkan;
        mapping kini dibangun sekali di _build_tab_views() sehingga tab
        baru cukup menambah satu entry, tidak menggeser angka ajaib.
        """
        try:
            sel = self.notebook.select()  # string nama widget Tk
        except Exception:
            return
        # v3.11.56 — U5: hint pintasan kontekstual per tab aktif (di atas
        # guard _tab_views supaya tab ⚙️/🚀 yang tanpa view data tetap
        # dapat hint).
        self._update_status_hint(sel)
        views = getattr(self, "_tab_views", None)
        if not views:
            return
        view = views.get(sel)
        if view is not None and hasattr(view, "ensure_refreshed"):
            view.ensure_refreshed()
        # v3.11.56 — U3: kembali ke tab 🚀 Proses → segarkan baris CEK
        # Panel Ringkasan (pivot 📦 dihitung lazy — angka menyusul
        # setelah user membuka tab 📦; pola ensure_refreshed).
        if sel == str(self.tab_proses):
            with contextlib.suppress(Exception):
                self._refresh_ringkasan_cek()

    def _build_tab_views(self):
        """FIX A-11: peta nama-widget tab → view yang di-lazy-refresh.
        Follow Up sengaja tanpa entry (reaktif via store listener).
        """
        self._tab_views = {
            str(self.tab_pivot): self.pivot_view,
            str(self.tab_deviasi_gr): self.deviasi_gr_view,
            str(self.tab_deviasi_pcs): self.deviasi_pcs_view,
            str(self.tab_anomali_radar): self.anomali_radar_view,  # v3.18
            str(self.tab_in_selisih): self.in_selisih_view,
            # v3.9.34 — dispatch _on_tab_changed → ensure_refreshed
            str(self.tab_nominal_resto): self.nominal_resto_view,
            str(self.tab_rincian): self.rincian_view,
        }

    def _primary_scrollable(self):
        """v3.9.61 — tabel utama TAB AKTIF (fallback router roda —
        install_wheel_router): dipakai saat roda berputar di area krom
        non-scrollable (kartu KPI/Filter/footer/legend) supaya konten
        tab tetap bergulir (perilaku aplikasi modern). Tab
        ⚙️ Config/🚀 Proses tanpa tabel data → None (roda netral)."""
        views = getattr(self, "_tab_views", None)
        if not views:
            return None
        try:
            sel = self.notebook.select()  # string nama widget Tk
        except tk.TclError:   # teardown / notebook belum siap
            return None
        if not sel:
            return None
        view = views.get(sel)
        if view is None and sel == str(self.tab_followup):
            # Follow Up tak ada di _tab_views (reaktif store) — tapi
            # tetap punya tabel utk fallback roda.
            view = self.followup_view
        # v3.9.63 — view dgn ANAK TAB (tab 🧮 Nominal Deviasi —
        # sub-notebook 'Per Resto'/'Tanpa Harga'): primary_tree()
        # memilih tree anak tab AKTIF (fallback roda di krom anak tab
        # menggulir tabel yang TERLIHAT, bukan tabel tersembunyi).
        _pt63 = getattr(view, "primary_tree", None)
        if callable(_pt63):
            tree = _pt63() or getattr(view, "tree", None)
        else:
            tree = getattr(view, "tree", None)
        try:
            if tree is not None and not tree.winfo_exists():
                return None
        except tk.TclError:
            return None
        return tree

    def _update_followup_badge(self):
        """Badge jumlah baris di judul tab Follow Up."""
        with contextlib.suppress(Exception):
            n = len(self.followup_store)
            # FIX H-1 (audit 2-a hipotesis — TERKONFIRMASI): label tab
            # TANPA spasi ganda + padding ramping → semua tab muat di lebar
            # minimum 1020px (dulu ±1280px — tab paling kanan terpotong /
            # tak terjangkau; kritis juga di Windows 125% scaling).
            # v3.9.59 — FIX 2a-05: lewat _set_tab_label supaya mode label
            # compact (baris tab sempit) tetap konsisten dgn badge (N).
            self._set_tab_label(
                self.tab_followup,
                f"☑ Follow Up{' (' + str(n) + ')' if n else ''}")

    # =====================================================================
    # v3.9.59 — FIX 2a-05 (audit 2-a): BARIS TAB ADAPTIF (label compact)
    # =====================================================================
    def _on_notebook_configure(self, _event=None):
        """<Configure> notebook (resize jendela / zoom) → cek muat
        atau tidaknya baris tab (debounce — lihat
        _schedule_tab_label_fit)."""
        self._schedule_tab_label_fit()

    def _schedule_tab_label_fit(self):
        """Debounce 120 ms: resize/zoom memicu SERANGAN event
        <Configure> (tiap langkah geometry) — hanya cek TERAKHIR yang
        dieksekusi, dan cek itu sendiri idempoten (hanya perubahan mode
        yang menulis ulang label tab)."""
        _prev = getattr(self, "_tab_fit_after_id", None)
        if _prev is not None:
            with contextlib.suppress(Exception):
                self.root.after_cancel(_prev)
        self._tab_fit_after_id = self.root.after(
            120, self._apply_tab_label_fit)

    def _compact_tab_label(self, text: str) -> str:
        """Label compact dari label full: buang emoji + perpendek via
        _TAB_COMPACT_LABELS. Suffix badge jumlah ' (N)' (tab Follow Up)
        dipertahankan — informasi penting."""
        for _full, _short in _TAB_COMPACT_LABELS.items():
            if text.startswith(_full):
                return _short + text[len(_full):]
        return text

    def _set_tab_label(self, tab, full_label: str):
        """Simpan label FULL + terapkan ke tab sesuai mode compact
        (2a-05) — dipakai _update_followup_badge supaya badge (N) tidak
        menimpa mode label saat baris tab sempit."""
        self._tab_full_labels[str(tab)] = full_label
        with contextlib.suppress(tk.TclError):
            self.notebook.tab(
                tab, text=(self._compact_tab_label(full_label)
                           if getattr(self, "_tab_compact_mode", False)
                           else full_label))
        self._schedule_tab_label_fit()

    def _apply_tab_label_fit(self):
        """Terapkan label tab FULL/COMPACT sesuai ruang tersedia.

        Estimasi lebar baris = Σ font.measure(label) + padding per tab
        (font = named font style TNotebook.Tab pilihan-selected — bold,
        worst case; ikut ter-rescale saat zoom). Engage compact HANYA
        bila estimasi FULL meluap DAN zoom > 100% — di 100% label
        produksi memang muat (padding ramping fix H-1, terukur ±912px <
        lebar minimum 1020px; estimasi Xvfb lebih lebar karena font
        substitusi). Kembali ke label FULL begitu muat lagi."""
        self._tab_fit_after_id = None
        nb = getattr(self, "notebook", None)
        if nb is None:
            return
        with contextlib.suppress(Exception):
            _avail = int(nb.winfo_width())
            if _avail < 60:   # belum ter-map — tunggu <Configure> berikut
                return
            _f = font(10, "bold")   # named font style tab (selected)
            _full = [self._tab_full_labels.get(str(t), nb.tab(t, "text"))
                     for t in nb.tabs()]
            _est_full = sum(_f.measure(t) + _TAB_PAD_EST for t in _full)
            _est_compact = sum(
                _f.measure(self._compact_tab_label(t)) + _TAB_PAD_EST
                for t in _full)
            _want = (_est_full > _avail and self.ui_zoom > 1.0
                     and _est_compact < _est_full)
            if _want == getattr(self, "_tab_compact_mode", False):
                return   # idempoten — jangan tulis label tanpa perubahan
            self._tab_compact_mode = _want
            for _t in nb.tabs():
                _lbl = self._tab_full_labels.get(str(_t))
                if _lbl is None:
                    continue
                nb.tab(_t, text=(self._compact_tab_label(_lbl) if _want
                                 else _lbl))

    # =====================================================================
    # TAB: CONFIG
    # =====================================================================
    def _build_config_tab(self):
        tab = self.tab_config
        # v3.11.12 — SCROLL VERTIKAL TAB CONFIG (user: "tampilan di
        # config tidak bisa scroll aku harus perkecil dulu unutk bisa
        # lihat tombol proses bandingkan file manual"): 4 kartu
        # bertumpuk (Lokasi Data + Identifikasi Kategori + Auto File
        # Deviasi Bulan Lalu + Info) melebihi tinggi layar kecil →
        # tombol 📂 'Muat ke ⚖ Komparasi Sekarang' tak terlihat tanpa
        # mengecilkan window. Konten kini di CANVAS ber-scrollbar
        # vertikal (pola analisa rekap): roda mouse dicover ROUTER RODA
        # app (install_wheel_router — walk-up dari widget-bawah-pointer
        # menemukan canvas ber-yscrollcommand; Treeview di dalam kartu
        # tetap menggulir dirinya sendiri); scrollbar TIPIS hanya
        # tampil saat konten meluap (pola leaderboard SKOR RESTO —
        # layar besar tak terganggu garis gulir).
        outer = tk.Frame(tab, bg=C_BG)
        outer.pack(fill="both", expand=True, padx=12, pady=12)
        self._cfg_canvas = tk.Canvas(outer, bg=C_BG,
                                     highlightthickness=0, bd=0)
        self._cfg_sb = ttk.Scrollbar(outer, orient="vertical",
                                     command=self._cfg_canvas.yview)
        wrap = tk.Frame(self._cfg_canvas, bg=C_BG)
        self._cfg_wrap = wrap
        self._cfg_winid = self._cfg_canvas.create_window(
            (0, 0), window=wrap, anchor="nw")
        self._cfg_canvas.configure(yscrollcommand=self._cfg_sb.set)
        self._cfg_canvas.pack(side="left", fill="both", expand=True)
        self._cfg_sb.pack(side="right", fill="y")
        wrap.bind("<Configure>", lambda _e: self._cfg_canvas.configure(
            scrollregion=self._cfg_canvas.bbox("all")))
        self._cfg_canvas.bind(
            "<Configure>", lambda _e: (
                self._cfg_canvas.itemconfigure(
                    self._cfg_winid,
                    width=self._cfg_canvas.winfo_width()),
                self._cfg_scroll_fit()))
        # 1 notch roda = ±40px (unit canvas bawaan = 1/10 tinggi
        # jendela — terlalu besar; pola analisa rekap)
        self._cfg_canvas.configure(yscrollincrement=40)

        # --- Card: Lokasi Data ---
        card = tk.Frame(wrap, bg=C_CARD, highlightbackground="#e2e8f0",
                        highlightthickness=1)
        card.pack(fill="x")
        inner = tk.Frame(card, bg=C_CARD)
        inner.pack(fill="x", padx=16, pady=14)

        tk.Label(inner, text="Lokasi Data (RootPath)", bg=C_CARD,
                 fg=C_HEADER, font=font(12, "bold")).pack(anchor="w")

        form = tk.Frame(inner, bg=C_CARD)
        form.pack(fill="x")
        tk.Label(form, text="RootPath", bg=C_CARD, fg=C_HEADER,
                 font=font(9, "bold")).grid(row=0, column=0, sticky="nw", pady=6)
        self.rootpath_var = tk.StringVar()
        self.entry_rootpath = ttk.Entry(form, textvariable=self.rootpath_var)
        self.entry_rootpath.grid(row=0, column=1, sticky="ew", padx=(10, 8), pady=6)
        btn_browse = GhostButton(form, text="📂 Browse…", command=self._browse_folder)
        btn_browse.grid(row=0, column=2, pady=6)
        form.columnconfigure(1, weight=1)

        btn_row = tk.Frame(inner, bg=C_CARD)
        btn_row.pack(fill="x")
        AccentButton(btn_row, text="💾 Simpan Config",
                     command=self._save_config).pack(side="left")
        GhostButton(btn_row, text="↻ Reload Config",
                    command=self._load_config_to_form).pack(
            side="left", padx=(8, 0))

        # --- Card: Identifikasi Kategori Manual (v3.11.7; v3.11.8 sumber
        #     42.17) -------------------------------------------------------
        # user: "untuk nama barang tanpa kategori aku bisa identifikasi
        # manual. Tambah section baru terserah di mana yang isi nya
        # tampilan semua nama barang tanpa kategori dan ada tombol
        # identifikasi nah tombol itu aku bisa pilih itu barangnya akan
        # masuk com deviasi atau packaing atau beban gas dan lain lain
        # dan tesimpan di config dan aku bisa hapus juga atau edit".
        # v3.11.8 (user: "indentifikasi manual sumber nya dari 42.17 dari
        # folder itu ya C:\KERJA\1. RESTO\9.NEW QUERY\6. 42.17. ada filter
        # juga biar aku enak cari nama barang nya dan ada kategori nya
        # juga dari sumber 42.17. Terus hanya ambil yang ada saldo nya aja
        # ya"): daftar KIRI kini bersumber SALDO SISTEM 42.17 (folder
        # '6. 42.17' — snapshot yang user tarik saat analisa) — SEMUA
        # barang bersaldo (bukan hanya yang tanpa kategori) + kolom
        # Kategori 42.17 (kolom 'Kategori Barang' file) + Kategori app
        # (pipeline: rekap mentah/master DBS/mapping manual) + Saldo +
        # pencarian nama barang. Mapping tersimpan config.json key
        # "KategoriManual" — pipeline membacanya di append1 LANGKAH 5d
        # (prioritas TERTINGGI) — diterapkan mulai run pipeline
        # BERIKUTNYA (F5): run pipeline dulu → mapping → run berikutnya.
        kat_card = tk.Frame(wrap, bg=C_CARD, highlightbackground="#e2e8f0",
                            highlightthickness=1)
        kat_card.pack(fill="x", pady=(12, 0))
        kat_inner = tk.Frame(kat_card, bg=C_CARD)
        kat_inner.pack(fill="x", padx=16, pady=(14, 16))

        tk.Label(kat_inner, text="Identifikasi Kategori Manual", bg=C_CARD,
                 fg=C_HEADER, font=font(12, "bold")).pack(anchor="w")
        tk.Label(kat_inner,
                 text="Daftar barang bersaldo dari file 42.17 — kolom "
                      "✓/✗ = nama ada/belum di folder deviasi weekly "
                      "(✗ merah di urutan paling atas, disusul tanpa "
                      "kategori → BARU → nama). Default filter = "
                      "Whitelist 42.17 (scope pipeline — sama seperti "
                      "filter kategori 42.17). Baris amber belum punya "
                      "kategori app: klik 🎯 Identifikasi… untuk mengisi "
                      "(prioritas tertinggi, diterapkan mulai run "
                      "pipeline berikutnya); mapping bisa diedit / "
                      "dihapus kapan saja.",
                 bg=C_CARD, fg=C_TEXT_MUTED, font=font(8),
                 wraplength=860, justify="left").pack(anchor="w", pady=(2, 8))

        kat_grid = tk.Frame(kat_inner, bg=C_CARD)
        kat_grid.pack(fill="x")
        # KIRI — barang bersaldo 42.17 (folder '6. 42.17')
        kat_left = tk.Frame(kat_grid, bg=C_CARD)
        kat_left.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        tk.Label(kat_left, text="Barang bersaldo 42.17 (folder '6. 42.17')",
                 bg=C_CARD, fg=C_HEADER,
                 font=font(9, "bold")).pack(anchor="w")
        # v3.11.8 — FILTER PENCARIAN (user: "ada filter juga biar aku enak
        # cari nama barang nya"): substring case-insensitive atas nama
        # barang + kategori 42.17 + kategori app; live per ketikan
        # (tanpa recompute rows — cache self._kat_rows).
        kat_search = tk.Frame(kat_left, bg=C_CARD)
        kat_search.pack(fill="x", pady=(4, 0))
        self.kat_search_var = tk.StringVar(value="")
        self.kat_search_entry = ttk.Entry(
            kat_search, textvariable=self.kat_search_var)
        self.kat_search_entry.pack(side="left", fill="x", expand=True)
        self.kat_search_entry.bind(
            "<Return>", lambda _e: self._kategori_filter_apply())
        self.kat_search_var.trace_add(
            "write", lambda *_a: self._kategori_filter_apply())
        # v3.11.9 — FILTER DROPDOWN KATEGORI 42.17 (user: "ada filter juga
        # biar aku enak cari nama barang nya" — pelengkap pencarian):
        # combobox READONLY 'Semua' / kategori unik 42.17 / '(Tanpa
        # Kategori 42.17)' — AND dgn pencarian nama (keduanya bisa aktif
        # bersamaan); nilai disegarkan tiap rows baru (lihat
        # _kat_4217_refresh_filter_values); tombol ✕ mereset KEDUANYA.
        self.kat_4217filter_var = tk.StringVar(value=self._KAT_4217_FILTER_WL)
        self.kat_4217_filter_combo = ttk.Combobox(
            kat_search, textvariable=self.kat_4217filter_var,
            state="readonly", width=26)
        self.kat_4217_filter_combo.pack(side="left", padx=(6, 0))
        self.kat_4217_filter_combo.bind(
            "<<ComboboxSelected>>",
            lambda _e: self._kategori_filter_apply())
        GhostButton(kat_search, text="✕",
                    command=self._kategori_search_clear).pack(
            side="left", padx=(6, 0))
        self.kat_4217_tree = make_tree(
            kat_left, ["barang", "kat4217", "katapp", "weekly",
                       "saldo", "status"])
        self.kat_4217_tree.column("barang", width=250, minwidth=160,
                                  anchor="w")
        self.kat_4217_tree.heading("barang", text="Nama Barang",
                                   anchor="w")
        self.kat_4217_tree.column("kat4217", width=165, minwidth=100,
                                  anchor="w")
        self.kat_4217_tree.heading("kat4217", text="Kategori 42.17",
                                   anchor="w")
        self.kat_4217_tree.column("katapp", width=130, minwidth=80,
                                  anchor="w")
        self.kat_4217_tree.heading("katapp", text="Kategori (app)",
                                   anchor="w")
        # v3.11.28 — kolom eksak "Di Deviasi Weekly" (user: "inti nya
        # mau cek mana nama barang baru di 42.17 yang belum ada di
        # folder file deviasi weekly") — ✓ = nama terbaca di folder
        # rekap (1. DEVIASI WEEKLY + bulan lalu); ✗ = belum direkap.
        self.kat_4217_tree.column("weekly", width=84, minwidth=60,
                                  anchor="center")
        self.kat_4217_tree.heading("weekly", text="Di Deviasi Weekly",
                                   anchor="center")
        self.kat_4217_tree.column("saldo", width=70, minwidth=50,
                                  anchor="e")
        self.kat_4217_tree.heading("saldo", text="Saldo", anchor="e")
        self.kat_4217_tree.column("status", width=64, minwidth=48,
                                  anchor="center")
        self.kat_4217_tree.heading("status", text="Status",
                                   anchor="center")
        self.kat_4217_tree.configure(height=10)
        # v3.11.8 — pewarnaan baris: blank (tanpa kategori app — perlu
        # identifikasi, amber) & BARU (pertama kali muncul, merah).
        # v3.11.28 — belum-di-deviasi-weekly (✗) ikut merah (sinyal
        # utama user, selevel BARU).
        self.kat_4217_tree.tag_configure("kat_baru", foreground="#b91c1c")
        self.kat_4217_tree.tag_configure("kat_blank", foreground="#b45309")
        self.kat_4217_tree.tag_configure("kat_noweekly",
                                        foreground="#b91c1c")
        kat_lbtn = tk.Frame(kat_left, bg=C_CARD)
        kat_lbtn.pack(fill="x", pady=(6, 0))
        AccentButton(kat_lbtn, text="🎯 Identifikasi…",
                     command=self._kategori_identify).pack(side="left")
        # KANAN — mapping manual tersimpan (config.json)
        kat_right = tk.Frame(kat_grid, bg=C_CARD)
        kat_right.grid(row=0, column=1, sticky="ew")
        tk.Label(kat_right, text="Mapping manual tersimpan (config.json)",
                 bg=C_CARD, fg=C_HEADER,
                 font=font(9, "bold")).pack(anchor="w")
        self.kat_map_tree = make_tree(kat_right, ["barang", "kategori"])
        self.kat_map_tree.column("barang", width=300, minwidth=180,
                                 anchor="w")
        self.kat_map_tree.heading("barang", text="Nama Barang",
                                  anchor="w")
        self.kat_map_tree.column("kategori", width=140, minwidth=90,
                                 anchor="w")
        self.kat_map_tree.heading("kategori", text="Kategori manual",
                                  anchor="w")
        self.kat_map_tree.configure(height=10)
        kat_rbtn = tk.Frame(kat_right, bg=C_CARD)
        kat_rbtn.pack(fill="x", pady=(6, 0))
        GhostButton(kat_rbtn, text="✏️ Edit…",
                    command=self._kategori_edit).pack(side="left")
        GhostButton(kat_rbtn, text="🗑 Hapus",
                    command=self._kategori_delete).pack(
            side="left", padx=(8, 0))
        kat_grid.columnconfigure(0, weight=3, uniform="kat")
        kat_grid.columnconfigure(1, weight=2, uniform="kat")

        self.kat_status_var = tk.StringVar(value="—")
        tk.Label(kat_inner, textvariable=self.kat_status_var, bg=C_CARD,
                 fg=C_TEXT_MUTED, font=font(8)).pack(anchor="w", pady=(8, 0))
        self._refresh_kategori_manual_card()

        # --- Card: Auto File Deviasi Bulan Lalu (v3.11.9) -------------------
        # user: "auto ambil file deviasi bulan lalu dari folder C:\KERJA\
        # 1. RESTO\99.TOOLS\DATA BASE DEVIASI\DEVIASI_BULANAN, format nama
        # file seperti '20.AGUSTUS 2026'" + "aku bisa setting jumlah file
        # (1..12)": setelah pipeline selesai, tab ⚖ Komparasi otomatis
        # memuat file '20.{BULAN} {TAHUN}' N bulan mundur dari bulan data
        # berjalan. Tersimpan config.json key DeviasiBulananFolder /
        # DeviasiBulananJumlah (dibaca Config; kartu ini editor-nya).
        dbul_card = tk.Frame(wrap, bg=C_CARD,
                             highlightbackground="#e2e8f0",
                             highlightthickness=1)
        dbul_card.pack(fill="x", pady=(12, 0))
        dbul_inner = tk.Frame(dbul_card, bg=C_CARD)
        dbul_inner.pack(fill="x", padx=16, pady=(14, 16))

        tk.Label(dbul_inner, text="Auto File Deviasi Bulan Lalu",
                 bg=C_CARD, fg=C_HEADER,
                 font=font(12, "bold")).pack(anchor="w")
        tk.Label(dbul_inner,
                                  text="Folder file deviasi bulan lalu (nama file mis. "
                      "20.AGUSTUS 2026). Jumlah File = berapa bulan mundur "
                      "dari bulan data (1–12). Manual (default): muat "
                      "sendiri via tombol. Otomatis: dimuat setelah "
                      "pipeline selesai.",
                 bg=C_CARD, fg=C_TEXT_MUTED, font=font(8),
                 wraplength=860, justify="left").pack(anchor="w",
                                                     pady=(2, 8))

        dbul_row = tk.Frame(dbul_inner, bg=C_CARD)
        dbul_row.pack(fill="x")
        self.dev_bulanan_folder_var = tk.StringVar(value="")
        self.dev_bulanan_folder_entry = ttk.Entry(
            dbul_row, textvariable=self.dev_bulanan_folder_var)
        self.dev_bulanan_folder_entry.pack(side="left", fill="x",
                                           expand=True)
        tk.Label(dbul_row, text="Jumlah File (bulan mundur):", bg=C_CARD,
                 fg=C_TEXT_MUTED, font=font(8)).pack(
            side="left", padx=(10, 4))
        self.dev_bulanan_jumlah_var = tk.StringVar(value="1")
        self.dev_bulanan_jumlah_spin = ttk.Spinbox(
            dbul_row, from_=1, to=12, increment=1, width=5,
            textvariable=self.dev_bulanan_jumlah_var)
        self.dev_bulanan_jumlah_spin.pack(side="left")
        GhostButton(dbul_row, text="Simpan",
                    command=self._dev_bulanan_save).pack(
            side="left", padx=(10, 0))

        # v3.11.11 — MODE MUAT + tombol muat manual (user: "autofile
        # deviasi bulan lalu aku bisa proses pipie line sendiri tidak jadi
        # 1 lagi"): 🫵 Manual (DEFAULT) = file bulan lalu TIDAK lagi
        # otomatis dimuat pasca-pipeline — pipeline & komparasi tak
        # "jadi 1"; user memuat sendiri kapan pun lewat tombol 📂 (baca
        # nilai form saat itu, tak perlu 💾 Simpan dulu). Mode
        # tersimpan config.json key DeviasiBulananMode via 💾 Simpan.
        # v3.11.53 — MODE SELECTOR SegmentBar DIHAPUS (user: "hapus
        # auto file deviasi bulan lalu"). Sekarang HANYA manual —
        # tombol 📂 'Muat Sekarang' adalah satu-satunya cara load file
        # deviasi bulan lalu (selalu manual, gak ada auto pasca-pipeline).
        dbul_mode_row = tk.Frame(dbul_inner, bg=C_CARD)
        dbul_mode_row.pack(fill="x", pady=(8, 0))
        tk.Label(dbul_mode_row, text="Muat manual:", bg=C_CARD,
                 fg=C_TEXT_MUTED, font=font(8, "bold")).pack(side="left")
        GhostButton(dbul_mode_row, text="📂 Muat Sekarang",
                    command=self._dev_bulanan_load_now).pack(
            side="left", padx=(12, 0))

        self.dev_bulanan_status_var = tk.StringVar(value="—")
        self._devbul_flash_after = None
        tk.Label(dbul_inner, textvariable=self.dev_bulanan_status_var,
                 bg=C_CARD, fg=C_TEXT_MUTED, font=font(8),
                 wraplength=860, justify="left").pack(
            anchor="w", pady=(6, 0))
        self._dev_bulanan_load_form()

        # --- Card: Info Config (read-only) ---
        info_card = tk.Frame(wrap, bg=C_CARD, highlightbackground="#e2e8f0",
                             highlightthickness=1)
        info_card.pack(fill="both", expand=True, pady=(12, 0))
        info_inner = tk.Frame(info_card, bg=C_CARD)
        info_inner.pack(fill="both", expand=True, padx=16, pady=(14, 16))

        tk.Label(info_inner, text="Info Config (read-only)", bg=C_CARD,
                 fg=C_HEADER, font=font(12, "bold")).pack(anchor="w")

        self.info_tree = make_tree(info_inner, ["item", "value"], show="headings")
        self.info_tree.column("item", width=260, minwidth=160, anchor="w")
        self.info_tree.heading("item", text="Item", anchor="w")
        self.info_tree.column("value", width=420, minwidth=200, anchor="w")
        self.info_tree.heading("value", text="Nilai", anchor="w")

    def _cfg_scroll_fit(self):
        """v3.11.12 — scrollbar tipis tab ⚙️ Config hanya saat konten
        meluap (pola leaderboard v3.9.60; dipanggil tiap <Configure>
        canvas — ukuran window berubah / konten bertambah)."""
        cv = getattr(self, "_cfg_canvas", None)
        sb = getattr(self, "_cfg_sb", None)
        wrap = getattr(self, "_cfg_wrap", None)
        if cv is None or sb is None or wrap is None:
            return
        try:
            if not cv.winfo_exists():
                return
            perlu = wrap.winfo_reqheight() > cv.winfo_height() + 2
            if perlu and not sb.winfo_ismapped():
                sb.pack(side="right", fill="y")
            elif not perlu and sb.winfo_ismapped():
                sb.pack_forget()
        except tk.TclError:
            pass

    def _browse_folder(self):
        folder = filedialog.askdirectory(title="Pilih RootPath")
        if folder:
            if not folder.endswith(os.sep):
                folder += os.sep
            self.rootpath_var.set(folder)

    def _load_config_to_form(self):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
        except FileNotFoundError:
            self._set_info_error(
                f"config.json tidak ditemukan di:\n{CONFIG_PATH}")
            self.rootpath_var.set("")
            return
        except json.JSONDecodeError as e:
            self._set_info_error(f"config.json rusak (JSON invalid):\n{e}")
            self.rootpath_var.set("")
            return

        # v3.9.69 — P2.2 (audit eksternal ke-2): struktur salah kini
        # TERTANGANI di startup — dulu akar non-dict (mis. JSON list)
        # → AttributeError `.get` L2902 dan `Folders`/`Sheets` list →
        # AttributeError `.items()` di _render_info_tree, keduanya
        # dipanggil __init__ → crash.log + dialog (bukan mati senyap,
        # tapi app tak jalan). Pola defensif _config_dpi_aware disalin:
        # nilai salah → tampil JUJUR di area Info Config + default kosong.
        if not isinstance(data, dict):
            self._set_info_error(
                "config.json rusak (struktur salah):\n"
                "akar file harus objek JSON {…}, yang terbaca "
                f"{type(data).__name__}.\n"
                "Perbaiki file (atau hapus — app akan memakai default) "
                "lalu buka kembali.")
            self.rootpath_var.set("")
            return
        rp = data.get("RootPath", "")
        if not isinstance(rp, str):
            # RootPath non-string (list/number) → jangan diredam ke Tcl
            # (StringVar.set menolak non-str); info ⚠ ditampilkan di
            # _render_info_tree lewat section FOLDERS bila terkait —
            # RootPath sendiri dikosongkan (jujur, bukan crash).
            rp = ""
        self.rootpath_var.set(rp)
        self._render_info_tree(data)

    def _render_info_tree(self, data: dict):
        self.info_tree.delete(*self.info_tree.get_children())
        for section, key in [("FOLDERS", "Folders"), ("SHEETS", "Sheets")]:
            sec_id = self.info_tree.insert(
                "", "end", values=(f"== {section} ==", ""))
            self.info_tree.item(sec_id, open=True)
            # v3.9.69 — P2.2: section non-dict (mis. Folders = list)
            # dulu AttributeError `.items()` DI STARTUP → crash.log;
            # kini baris ⚠ jujur — struktur salah TERLIHAT, app tetap hidup
            # (pola defensif _config_dpi_aware).
            sec = data.get(key, {}) if isinstance(data, dict) else {}
            if sec is None:
                continue  # JSON null → kosong (kelunakan lama `or {}`)
            if not isinstance(sec, dict):
                self.info_tree.insert(
                    sec_id, "end",
                    values=(f"⚠ {key} bukan objek JSON "
                            f"({type(sec).__name__}) — diperlakukan kosong",
                            ""))
                continue
            for k, v in sec.items():
                self.info_tree.insert(sec_id, "end", values=(k, v))
        self.info_tree.tag_configure("bold", font=font(9, "bold"))

    def _set_info_error(self, msg: str):
        self.info_tree.delete(*self.info_tree.get_children())
        self.info_tree.insert("", "end", values=("ERROR", msg), tags=("err",))
        self.info_tree.tag_configure("err", foreground=C_RED)

    def _save_config(self):
        new_root = self.rootpath_var.get().strip()
        if not new_root:
            messagebox.showwarning("Validasi", "RootPath tidak boleh kosong.",
                                   parent=self.root)
            return

        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
        except FileNotFoundError:
            data = {}
        except json.JSONDecodeError as e:
            messagebox.showerror(
                "Config Rusak",
                f"config.json tidak bisa dibaca (JSON invalid):\n{e}",
                parent=self.root)
            return

        data["RootPath"] = new_root
        # v3.5: LightMode dihapus — key lama (bila ada) dibuang saat save
        data.pop("LightMode", None)

        # FIX D-05 (audit 2-d): tulis ATOMIK (tmp + os.replace) — crash
        # di tengah write tidak lagi meninggalkan config.json korup
        # (pola sama followup.py; .bak tetap dibuat sebagai cadangan).
        # v3.9.42 — audit 61-c/61-d (F3 P3): .bak dulu ditulis dari `data`
        # (isi BARU — sama dgn config yang baru ditulis) → .bak tidak
        # berguna utk rollback. Kini: .bak = salinan file LAMA via
        # shutil.copy2 SEBELUM tmp/config baru ditulis (rollback bener);
        # gagal copy → [WARNING] (pola log app — app tetap tersimpan).
        backup_path = CONFIG_PATH.with_suffix(".json.bak")
        if CONFIG_PATH.exists():
            try:
                shutil.copy2(CONFIG_PATH, backup_path)
            except OSError as e:
                print(f"[WARNING] Gagal membuat backup config "
                      f"({backup_path.name}): {e}")

        tmp_path = CONFIG_PATH.with_suffix(".json.tmp")
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            os.replace(tmp_path, CONFIG_PATH)
        except Exception as e:
            with contextlib.suppress(Exception):
                tmp_path.unlink(missing_ok=True)
            messagebox.showerror(
                "Gagal Simpan", f"Tidak bisa menulis config.json:\n{e}",
                parent=self.root)
            return

        messagebox.showinfo(
            "Berhasil",
            f"Config disimpan.\n\nRootPath: {new_root}\n\n"
            # v3.9.59 — FIX 2a-10 (audit 2-a): data/view LAMA masih tampil
            # sampai pipeline dijalankan ulang — tanpa kalimat ini user
            # yakin data sudah berganti lalu melihat data lokasi lama.
            "Data lama tetap tampil sampai pipeline dijalankan ulang "
            "(klik MULAI PROSES untuk membaca folder baru).",
            parent=self.root)
        self._load_config_to_form()

    # =====================================================================
    # v3.11.7 — IDENTIFIKASI KATEGORI MANUAL (tab ⚙️ Config)
    # =====================================================================
    _KAT_BLANK_TOKENS = ("", "-", "\u2014")

    # v3.11.9 — filter dropdown kategori 42.17 (Identifikasi Kategori
    # Manual): entry pertama = tanpa filter; entry khusus = baris ber-
    # kategori 42.17 kosong (sumber 42.17 — beda dari filter KATEGORI
    # data run di tab 📦/🧩).
    _KAT_4217_FILTER_ALL = "Semua"
    # v3.11.28 — pseudo-filer DEFAULT "Whitelist 42.17" (user: "tab
    # identifikasi manual secara default filter kategori nya sama
    # dengan filter kategori 42.17 jadi waktu buka aku tidak perlu
    # filter lagi"): tampil hanya barang ber-kategori 42.17 yang
    # lolos whitelist pipeline (config "KategoriBarang4217" — match
    # versi-toleran _kat_4217_whitelist_match). Barang ber-kategori
    # 42.17 KOSONG disembunyikan di mode ini (pipeline juga membuang
    # mereka — whitelist = scope filter).
    _KAT_4217_FILTER_WL = "Whitelist 42.17"
    _KAT_4217_FILTER_BLANK = "(Tanpa Kategori 42.17)"

    # v3.11.29 — KATEGORI 42.17 NON-STOK yang DIBUANG dari daftar
    # Identifikasi Kategori Manual (user: "kolom kategori 42.17 nya
    # take out kategori: SUPPLIES [OTHERS], 00.COST, 21.COST.ASSET,
    # 20.ASSET.ASSET- TIDAK BOLEH — buang aja langsung di awal"):
    # kategori supplies/beban/aset = bukan stok opname resto — barang
    # ber-kategori ini TIDAK PERNAH tampil di daftar (mode filter apa
    # pun, termasuk 'Semua') dan keluar dari dropdown. Murni UI:
    # pipeline 42.17 TETAP membaca saldo utuh (saldo ini dipakai
    # pasangan kolom Sistem di tab Deviasi — membuangnya dari
    # pipeline = merusak perhitungan SO). Match versi-toleran
    # (prefix + family — drift 'V.2'/'V.3 BARU' tetap kena).
    _KAT_4217_EXCLUDE = (
        "SUPPLIES [OTHERS]",
        "00.COST",
        "21.COST.ASSET",
        "20.ASSET.ASSET- TIDAK BOLEH",
    )

    # v3.11.9 — default folder auto file deviasi bulan lalu (config.json
    # tanpa key DeviasiBulananFolder → default in-memory; mirror pola
    # Folders.setdefault Config).
    _DEV_BULANAN_DEF_FOLDER = ("C:\\KERJA\\1. RESTO\\99.TOOLS\\DATA BASE "
                              "DEVIASI\\DEVIASI_BULANAN")

    def _kategori_has_data(self) -> bool:
        """v3.11.8 — ada data daftar 42.17 (kategori_4217_df terisi dari
        run pipeline — folder '6. 42.17')?"""
        df = getattr(self, "kategori_4217_df", None)
        return (df is not None and not getattr(df, "empty", True)
                and "Nama Barang" in getattr(df, "columns", []))

    def _kategori_manual_map(self) -> dict:
        """Baca key 'KategoriManual' dari config.json (toleran — file
        hilang/rusak/struktur salah → kosong; UI tak boleh crash gara-
        gara config rusak — pola defensif _load_config_to_form)."""
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError, ValueError):
            return {}
        km = data.get("KategoriManual", {}) if isinstance(data, dict) else {}
        if not isinstance(km, dict):
            return {}
        return {str(k): str(v) for k, v in km.items()
                if isinstance(k, str) and isinstance(v, str)}

    # v3.11.8 — file 'kategori_seen.json' (SEJAJAR config.json): nama
    # barang (ter-normalisasi strip+upper) yang PERNAH tampil di daftar
    # 42.17 — pembanding penanda 'BARU' (user: "setelah mapping kategori
    # manual apakah ada update terkait kategori barang baru?" — barang
    # yang pertama kali muncul di 42.17 otomatis ditandai tiap run).
    _KAT_SEEN_FILE = "kategori_seen.json"

    def _kategori_seen_path(self):
        return Path(CONFIG_PATH).parent / self._KAT_SEEN_FILE

    def _kategori_seen_load(self):
        """→ None bila file BELUM ADA (run pertama — tak ada penanda BARU,
        file baseline ditulis oleh refresh) · set nama ter-normalisasi
        bila terbaca · set() bila rusak (semua dianggap BARU sekali —
        file ditulis ulang benar = self-healing)."""
        try:
            with open(self._kategori_seen_path(), "r",
                      encoding="utf-8") as f:
                data = json.load(f)
        except FileNotFoundError:
            return None
        except (OSError, json.JSONDecodeError, ValueError):
            return set()
        names = data.get("seen", []) if isinstance(data, dict) else None
        if not isinstance(names, list):
            return set()
        return {str(n) for n in names if str(n).strip()}

    def _kategori_seen_save(self, seen: set) -> bool:
        """Tulis seen-set ATOMIK (tmp + os.replace — pola
        _kategori_manual_save tanpa .bak: file ini re-derivable penuh
        dari satu run). Kegagalan → WARNING log saja (penanda BARU bukan
        fitur kritis)."""
        p = self._kategori_seen_path()
        tmp = p.with_suffix(".json.tmp")
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"seen": sorted(seen)}, f, indent=0,
                          ensure_ascii=False)
            os.replace(tmp, p)
            return True
        except OSError as e:
            print(f"[WARNING] Gagal menulis {p.name}: {e}")
            with contextlib.suppress(OSError):
                tmp.unlink(missing_ok=True)
            return False

    @staticmethod
    def _kat_norm(s) -> str:
        """Kunci nama barang kanonik (UPPER + rapat-spasi — paritas
        append1.py / fn_4217 / fn_audit sejak v3.11.35). Sebelumnya cuma
        strip+upper (tak rapat-spasi → mismatch multi-space drift)."""
        return norm_nama_barang_key(s)

    # v3.11.28 — regex versi-toleran IDENTIK fn_4217._VERSI_UJUNG
    # (token versi ujung 'V.2'/'V.3 BARU' diabaikan saat match family).
    _KAT_VERSI_UJUNG = re.compile(r"V\.?\d+(BARU)?$")

    @classmethod
    def _kat_4217_whitelist_match(cls, kat4217: str) -> bool:
        """v3.11.28 — kategori 42.17 lolos whitelist pipeline? Mirror
        fn_4217._kat_match (versi-toleran): (a) prefix persis ATAU
        (b) prefix FAMILY (token versi ujung dibuang kedua sisi) —
        whitelist config tidak "kedaluwarsa" saat Accurate menaikkan
        versi kategori ('V.2' vs 'V.3 BARU' vs tanpa versi). Whitelist
        dibaca dari config.json key "KategoriBarang4217" (fallback
        default pipeline); kegagalan baca → match longgar = prefix
        keluarga default (defensive, kartu tetap berfungsi)."""
        wl = cls._kat_4217_whitelist()
        if not kat4217 or not wl:
            return False
        k = re.sub(r"\s+", "", str(kat4217).upper())
        for w in wl:
            wn = re.sub(r"\s+", "", str(w).upper())
            if k.startswith(wn):
                return True
            kf = cls._KAT_VERSI_UJUNG.sub("", k)
            wf = cls._KAT_VERSI_UJUNG.sub("", wn)
            if kf.startswith(wf):
                return True
        return False

    @classmethod
    def _kat_4217_exclude_match(cls, kat4217: str) -> bool:
        """v3.11.29 — kategori 42.17 masuk daftar BUANG (non-stok:
        supplies / beban / aset)? Match versi-toleran IDENTIK
        _kat_4217_whitelist_match: (a) prefix persis ATAU (b) prefix
        FAMILY (token versi ujung 'V.2'/'V.3 BARU' dibuang kedua
        sisi) — kategori '20.ASSET.ASSET- TIDAK BOLEH V.2' tetap
        kena entri '20.ASSET.ASSET- TIDAK BOLEH'."""
        k = re.sub(r"\s+", "", str(kat4217).upper())
        if not k:
            return False
        for x in cls._KAT_4217_EXCLUDE:
            xn = re.sub(r"\s+", "", str(x).upper())
            if k.startswith(xn):
                return True
            kf = cls._KAT_VERSI_UJUNG.sub("", k)
            xf = cls._KAT_VERSI_UJUNG.sub("", xn)
            if kf.startswith(xf):
                return True
        return False

    @classmethod
    def _kat_4217_whitelist(cls) -> list:
        """v3.11.28 — daftar whitelist 42.17 dari config.json (key
        "KategoriBarang4217"; type salah / key absen → default
        pipeline DEFAULT_KATEGORI_WHITELIST — mirror validasi Config).
        Cache per-file (mtime) supaya dropdown tidak membaca ulang
        file tiap baris."""
        try:
            p = Path(CONFIG_PATH)
            mtime = p.stat().st_mtime if p.exists() else -1.0
            if (getattr(cls, "_KAT_WL_CACHE", None) is not None
                    and cls._KAT_WL_CACHE[0] == mtime):
                return cls._KAT_WL_CACHE[1]
            wl = None
            if p.exists():
                try:
                    data = json.loads(p.read_text(encoding="utf-8"))
                    raw = data.get("KategoriBarang4217")
                    if isinstance(raw, list) and raw:
                        wl = [str(x) for x in raw]
                except (OSError, ValueError):
                    wl = None       # JSON rusak / baca gagal → default
            if wl is None:
                wl = list(DEFAULT_KATEGORI_WHITELIST)
            cls._KAT_WL_CACHE = (mtime, wl)
            return wl
        except (OSError, ValueError):
            return []

    def _kategori_4217_rows(self, seen) -> list:
        """v3.11.8 — baris daftar barang bersaldo 42.17 (folder
        '6. 42.17'; user: "sumber nya dari 42.17 ... hanya ambil yang ada
        saldo nya aja ya").

        Per barang (agregat lintas resto): saldo = Σ Value (hanya
        barang ber-≥1 resto Value ≠ 0), kategori 42.17 = nilai
        'Kategori Barang' file (first non-blank), kategori app EFEKTIF =
        mapping manual (prioritas tertinggi — LANGKAH 5d) atau kategori
        data run (rekap mentah 5c / master DBS 5), baru = nama belum
        pernah tampil (seen), inweekly = nama ADA di folder deviasi
        weekly (rekap_barangs — v3.11.28). Return list dict utk tree +
        status.

        v3.11.28 — SORT PRIORITAS (user: "sort berdasarkan nama barang
        yang tidak ada kategori nya. Inti nya mau cek mana nama barang
        baru di 42.17 yang belum ada di folder file deviasi weekly"):
        (1) BELUM ada di deviasi weekly (inweekly=False) paling atas
        → (2) tanpa kategori app (blank) → (3) BARU → (4) nama
        alfabetis.

        v3.11.29 — barang ber-kategori 42.17 NON-STOK (supplies /
        beban / aset — _KAT_4217_EXCLUDE) DIBUANG DI AWAL: tidak
        pernah jadi baris (mode filter apa pun) + tidak masuk dropdown
        + tidak menulis baseline seen; jumlah buangan disimpan ke
        self._kat_n_buang (segmen status bar — transparan kenapa
        daftar lebih pendek)."""
        df = getattr(self, "kategori_4217_df", None)
        if df is None or getattr(df, "empty", True) \
                or not {"Nama Barang", "Value"} <= set(
                    getattr(df, "columns", [])):
            return []
        d = df.copy()
        d["Nama Barang"] = d["Nama Barang"].astype(str).str.strip()
        d["Value"] = pd.to_numeric(d["Value"], errors="coerce").fillna(0.0)

        # kategori 42.17 per barang (first non-blank — kolom 'KATEGORI'
        # hasil keep_kategori pipeline)
        kat4217_map: dict = {}
        if "KATEGORI" in d.columns:
            _k = d["KATEGORI"].astype(str).str.strip()
            _ok = (_k.ne("") & ~_k.str.lower().isin(("nan", "none"))
                   & ~_k.isin(self._KAT_BLANK_TOKENS))
            _kk = d.assign(_kv=_k)[_ok]
            if not _kk.empty:
                _kk = _kk.drop_duplicates(subset=["Nama Barang"],
                                          keep="first")
                kat4217_map = dict(zip(_kk["Nama Barang"], _kk["_kv"]))

        # kategori app dari data run (first non-blank per nama — key
        # ter-normalisasi)
        app_map: dict = {}
        dfa = getattr(self, "append1_df", None)
        if dfa is not None and not getattr(dfa, "empty", True) \
                and {"Nama Barang", "KATEGORI"} <= set(
                    getattr(dfa, "columns", [])):
            # v3.11.58 — FIX (audit mapping manual): key dulu CUMA
            # strip+upper (spasi ganda DIPERTAHANKAN) padahal lookup
            # memakai _kat_norm (upper + rapat-spasi, konvensi kanonik
            # v3.11.35) → nama ber-spasi ganda di append1 ("GULA  MERAH")
            # miss senyap → kolom "Kategori (app)" kosong palsu → barang
            # salah ditandai "tanpa kategori (perlu identifikasi)" → user
            # terpancing buat mapping manual redundan. Kini key pakai
            # norm_nama_barang_key_series — paritas penuh dgn lookup +
            # LANGKAH 5d pipeline.
            _a = pd.DataFrame({
                "n": norm_nama_barang_key_series(dfa["Nama Barang"]),
                "k": dfa["KATEGORI"].astype(str).str.strip(),
            })
            _ok = (_a["k"].ne("") & ~_a["k"].str.lower().isin(("nan",
                                                               "none"))
                   & ~_a["k"].isin(self._KAT_BLANK_TOKENS))
            _aa = _a[_ok].drop_duplicates(subset=["n"], keep="first")
            app_map = dict(zip(_aa["n"], _aa["k"]))

        # mapping manual — prioritas TERTINGGI (LANGKAH 5d; umpan balik
        # langsung: nilai tampil seketika, masuk data mulai run berikutnya)
        km_norm = {self._kat_norm(k): v for k, v in
                   self._kategori_manual_map().items()}

        _grp = d.groupby("Nama Barang")["Value"]
        _saldo = _grp.sum()
        _has = _grp.agg(lambda s: bool((s != 0).any()))
        _rekap = getattr(self, "rekap_barangs", None) or set()
        rows = []
        n_buang = 0
        for nama in sorted(_saldo.index):
            if not bool(_has.loc[nama]):
                continue   # hanya yang ada saldo (user)
            # v3.11.29 — kategori 42.17 non-stok DIBUANG DI AWAL
            # (user: "buang aja langsung di awal") — tidak tampil di
            # filter mode mana pun; pipeline tetap baca saldo utuh.
            _k42 = kat4217_map.get(nama, "")
            if _k42 and self._kat_4217_exclude_match(_k42):
                n_buang += 1
                continue
            efektif = km_norm.get(self._kat_norm(nama)) \
                or app_map.get(self._kat_norm(nama)) or ""
            rows.append({
                "barang": str(nama),
                "kat4217": _k42,
                "katapp": efektif,
                "saldo": float(_saldo.loc[nama]),
                "baru": bool(seen is not None
                             and self._kat_norm(nama) not in seen),
                "blank": not efektif,
                "inweekly": self._kat_norm(nama) in _rekap,
            })
        # v3.11.28 — sort prioritas: ✗ belum di deviasi weekly → tanpa
        # kategori app → BARU → nama alfabetis (baris paling atas =
        # persis target user: barang baru 42.17 yang belum direkap).
        rows.sort(key=lambda r: (r["inweekly"], not r["blank"],
                                 not r["baru"], r["barang"]))
        # v3.11.29 — hitungan buangan utk segmen status bar (cache
        # atribut — dibaca _refresh_kategori_manual_card).
        self._kat_n_buang = n_buang
        return rows

    @staticmethod
    def _kat_fmt_saldo(v: float) -> str:
        """Saldo 42.17 gaya Indonesia (ribuan '.'; desimal ','; 0 → '-')."""
        try:
            v = float(v)
        except (TypeError, ValueError):
            return str(v)
        if v == 0:
            return "-"
        if v == int(v):
            return fmt_int_id(int(v))
        return (f"{v:,.1f}".replace(",", "\u00a0").replace(".", ",")
                .replace("\u00a0", "."))

    def _kat_populate_4217_tree(self, rows: list | None = None):
        """Isi tree daftar 42.17 dari rows (default cache self._kat_rows)
        dengan FILTER aktif (user: "ada filter juga biar aku enak cari nama
        barang nya"): PENCARIAN substring case-insensitive atas nama barang
        + kategori 42.17 + kategori app — DAN DROPDOWN KATEGORI 42.17
        (v3.11.9: Semua / kategori unik / (Tanpa Kategori 42.17);
        v3.11.28: + 'Whitelist 42.17' DEFAULT — match versi-toleran,
        kategori 42.17 kosong disembunyikan; AND dgn pencarian —
        keduanya bisa aktif bersamaan)."""
        if not hasattr(self, "kat_4217_tree"):
            return
        tree = self.kat_4217_tree
        tree.delete(*tree.get_children(""))
        if rows is None:
            rows = self._kat_rows
        q = (getattr(self, "kat_search_var", None) and
             self.kat_search_var.get().strip().lower()) or ""
        _f42 = (getattr(self, "kat_4217filter_var", None)
                and self.kat_4217filter_var.get().strip()) \
            or self._KAT_4217_FILTER_ALL
        shown = 0
        for r in rows:
            if q and q not in " ".join(
                    (r["barang"], r["kat4217"], r["katapp"])).lower():
                continue
            # v3.11.9 — filter dropdown kategori 42.17 (AND dgn pencarian)
            if _f42 == self._KAT_4217_FILTER_BLANK:
                if r["kat4217"]:
                    continue
            elif _f42 == self._KAT_4217_FILTER_WL:
                # v3.11.28 — DEFAULT whitelist: hanya barang ber-kategori
                # 42.17 yang lolos whitelist pipeline (match versi-
                # toleran); kategori 42.17 KOSONG disembunyikan (pipeline
                # juga membuang mereka — scope whitelist).
                if not r["kat4217"] \
                        or not self._kat_4217_whitelist_match(r["kat4217"]):
                    continue
            elif _f42 != self._KAT_4217_FILTER_ALL \
                    and r["kat4217"] != _f42:
                continue
            tags = []
            if r["baru"]:
                tags.append("kat_baru")
            elif not r["inweekly"]:
                tags.append("kat_noweekly")
            elif r["blank"]:
                tags.append("kat_blank")
            tree.insert(
                "", "end",
                values=(r["barang"], r["kat4217"] or "-",
                        r["katapp"] or "-",
                        # v3.11.28 — kolom eksak deviasi weekly (✓/✗)
                        ("✓" if r["inweekly"] else "✗"),
                        self._kat_fmt_saldo(r["saldo"]),
                        "BARU" if r["baru"] else ""),
                tags=tuple(tags))
            shown += 1
        if rows and not shown:
            tree.insert("", "end", values=(
                f"(tidak ada barang cocok filter '{q or _f42}')", "", "",
                "", "", ""))

    def _kat_4217_refresh_filter_values(self, rows: list):
        """v3.11.9 — segarkan nilai combobox filter kategori 42.17 dari
        rows: 'Whitelist 42.17' (DEFAULT — v3.11.28) + 'Semua' +
        kategori unik (sorted) + '(Tanpa Kategori 42.17)' bila ada
        baris kosong. Seleksi aktif DIPERTAHANKAN bila masih valid di
        daftar baru (stale → kembali default whitelist)."""
        combo = getattr(self, "kat_4217_filter_combo", None)
        if combo is None:
            return
        vals = [self._KAT_4217_FILTER_WL, self._KAT_4217_FILTER_ALL]
        vals.extend(sorted({r["kat4217"] for r in rows if r["kat4217"]}))
        if any(not r["kat4217"] for r in rows):
            vals.append(self._KAT_4217_FILTER_BLANK)
        try:
            if list(combo["values"]) != vals:
                combo["values"] = vals
            cur = self.kat_4217filter_var.get()
            if cur not in vals:
                self.kat_4217filter_var.set(self._KAT_4217_FILTER_WL)
        except tk.TclError:
            pass     # widget mati → skip senyap

    def _kategori_filter_apply(self, *_args):
        """Callback pencarian (trace + Enter) — repopulasi tanpa
        recompute rows / tanpa menyentuh file seen."""
        if getattr(self, "_kat_rows", None) or self._kategori_has_data():
            self._kat_populate_4217_tree()

    def _kategori_search_clear(self):
        """Tombol ✕ — kosongkan kriteria pencarian + filter kategori
        42.17 kembali DEFAULT 'Whitelist 42.17' (v3.11.28 — dulu
        'Semua'; trace pencarian memanggil _kategori_filter_apply
        sendiri; dropdown perlu reset eksplisit)."""
        if getattr(self, "kat_search_var", None) is not None:
            self.kat_search_var.set("")
        if getattr(self, "kat_4217filter_var", None) is not None:
            self.kat_4217filter_var.set(self._KAT_4217_FILTER_WL)
        self._kategori_filter_apply()

    def _kategori_values(self) -> list:
        """Daftar nilai kategori utk combobox dialog: nilai unik non-blank
        dari data run ini + nilai mapping manual (sorted) — user boleh
        mengetik nilai baru (combobox editable: 'BEBAN GAS - RESTO'
        dll).

        v3.11.45 — NILAI REKAP KANONIK DI DEPAN: 'COM DEVIASI - RESTO' &
        'Biaya Packaging - RESTO' selalu tampil pertama (bila hadir di
        data) — arah mapping manual ke nilai rekap penuh supaya barang
        langsung cocok seleksi default gabungan 'Deviasi (COM +
        Packaging)' semua tab (akar bug user: mapping ke bentuk pendek
        'COM DEVIASI' tersembunyi oleh filter default — v3.11.45 kini
        stem ikut dicocokkan, tapi nilai rekap penuh tetap lebih rapi)."""
        vals = set()
        df = getattr(self, "append1_df", None)
        if df is not None and not getattr(df, "empty", True) \
                and "KATEGORI" in df.columns:
            s = df["KATEGORI"].astype(str).str.strip()
            s = s[~s.isin(self._KAT_BLANK_TOKENS)]
            s = s[~s.str.lower().isin(("nan", "none"))]
            vals.update(v for v in s.unique() if v)
        vals.update(str(v).strip() for v in
                    self._kategori_manual_map().values() if str(v).strip())
        # v3.11.45 — kanonik rekap dulu (urutan tuple), sisanya sorted.
        _head = [v for v in KATEGORI_REKAP_VALUES if v in vals]
        return _head + sorted(vals - set(KATEGORI_REKAP_VALUES))

    def _refresh_kategori_manual_card(self):
        """Isi ulang daftar barang bersaldo 42.17 + mapping manual +
        status. Dipanggil: build tab Config, tiap selesai pipeline
        (_on_pipeline_done), dan tiap simpan/edit/hapus mapping.

        v3.11.8 — juga menyegarkan BASELINE 'barang pernah tampil'
        (kategori_seen.json): run pertama menulis baseline (tanpa
        penanda BARU); run berikutnya menandai nama yang BELUM pernah
        tampil lalu memperluas seen (nama tak berulang BARU).
        v3.11.58 — FIX (audit mapping manual): acuan penanda BARU =
        seen PRA-perluasan di-cache per data run (_kat_seen_at_run);
        perluasan file seen hanya saat data 42.17 berganti (run baru).
        Dulu: (a) seen diserap di SETIAP refresh card — termasuk refresh
        akibat aksi identify/edit/hapus — dan (b) rows dihitung ulang
        dari file seen YANG SUDAH diperluas → penanda BARU barang run
        ini hilang dini (kontras docstring "nama tak berulang BARU"
        yang semantiknya per-RUN)."""
        if not hasattr(self, "kat_4217_tree"):
            return
        seen = self._kategori_seen_load()
        # v3.11.58 — data run baru (frame berganti = run pipeline baru)?
        # Cache seen PRA-perluasan sbg acuan BARU utk SEMUA refresh
        # frame ini (perluasan file terjadi SETELAH rows dihitung).
        _frame = getattr(self, "kategori_4217_df", None)
        _run_baru = (_frame is not None
                     and _frame is not getattr(self, "_kat_seen_frame", None))
        if _run_baru:
            self._kat_seen_frame = _frame
            self._kat_seen_at_run = seen   # None (run pertama) / set
        # acuan BARU: seen saat RUN (cache) — fallback file (frame None /
        # attr belum ada jalur lama) — supaya refresh akibat aksi mapping
        # TIDAK mengubah penanda BARU (paritas tampilan per-run).
        seen_ref = (self._kat_seen_at_run
                    if hasattr(self, "_kat_seen_at_run") else seen)
        rows = self._kategori_4217_rows(seen_ref)
        self._kat_rows = rows
        if _run_baru and rows:
            # perluas file seen SEKALI per run (baseline run pertama /
            # nama baru run ini) — refresh berikut frame ini TIDAK menyentuh
            # file (dulu: terserap tiap refresh → penanda BARU hilang dini).
            cur = {self._kat_norm(r["barang"]) for r in rows}
            if seen is None:
                self._kategori_seen_save(cur)      # baseline run pertama
            elif not cur <= seen:
                self._kategori_seen_save(seen | cur)
        # v3.11.9 — nilai dropdown filter kategori 42.17 disegarkan dari
        # rows baru (seleksi valid dipertahankan).
        self._kat_4217_refresh_filter_values(rows)
        self._kat_populate_4217_tree(rows)
        self.kat_map_tree.delete(*self.kat_map_tree.get_children(""))
        km = self._kategori_manual_map()
        for k in sorted(km):
            self.kat_map_tree.insert("", "end", values=(k, km[k]))
        if not self._kategori_has_data():
            self.kat_4217_tree.delete(*self.kat_4217_tree.get_children(""))
            _ph92 = "(belum ada data 42.17 — jalankan MULAI PROSES)"
            self.kat_4217_tree.insert(
                "", "end",
                values=(_ph92, "", "", "", "", ""))
        n_blank = sum(1 for r in rows if r["blank"])
        n_baru = sum(1 for r in rows if r["baru"])
        # v3.11.28 — jumlah BELUM ada di deviasi weekly (sinyal utama
        # user: barang baru 42.17 yang belum direkap).
        n_nowk = sum(1 for r in rows if not r["inweekly"])
        # v3.11.29 — jumlah kategori non-stok yang dibuang di awal
        # (supplies/cost/asset — transparan kenapa daftar lebih
        # pendek; 0 → segmen disembunyikan).
        n_buang = getattr(self, "_kat_n_buang", 0)
        _buang_seg = f" · {n_buang} non-stok dibuang" if n_buang else ""
        self.kat_status_var.set(
            f"{len(rows)} barang bersaldo 42.17 · {n_nowk} belum di "
            f"deviasi weekly · {n_blank} tanpa kategori (perlu "
            f"identifikasi) · {n_baru} BARU{_buang_seg} · {len(km)} "
            "mapping manual tersimpan — mapping/edit/hapus LANGSUNG "
            "diterapkan ke tab aktif (deviasi GR/PCS · pivot · nominal "
            "· rekap selisih IN) dan permanen di run pipeline "
            "berikutnya.")

    def _kategori_manual_save(self, updates: dict, removes=()) -> bool:
        """Tulis mapping manual ke config.json (read-modify-write ATOMIK —
        mirror _save_config: .bak cadangan + tmp + os.replace; key lain
        tak tersentuh). updates = {nama: kategori}; removes = nama yang
        dihapus (barang kembali ke kategori otomatis). Return True bila
        sukses."""
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
        except FileNotFoundError:
            data = {}
        except json.JSONDecodeError as e:
            messagebox.showerror(
                "Config Rusak",
                f"config.json tidak bisa dibaca (JSON invalid):\n{e}",
                parent=self.root)
            return False
        if not isinstance(data, dict):
            messagebox.showerror(
                "Config Rusak",
                "config.json rusak (akar harus objek JSON {…}).",
                parent=self.root)
            return False
        km = data.get("KategoriManual", {})
        if not isinstance(km, dict):
            km = {}
        for k, v in updates.items():
            km[str(k)] = str(v).strip()
        for k in removes:
            km.pop(str(k), None)
        km = {k: v for k, v in km.items() if str(v).strip()}
        if km:
            data["KategoriManual"] = km
        else:
            data.pop("KategoriManual", None)
        backup_path = CONFIG_PATH.with_suffix(".json.bak")
        if CONFIG_PATH.exists():
            try:
                shutil.copy2(CONFIG_PATH, backup_path)
            except OSError as e:
                print(f"[WARNING] Gagal membuat backup config "
                      f"({backup_path.name}): {e}")
        tmp_path = CONFIG_PATH.with_suffix(".json.tmp")
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            os.replace(tmp_path, CONFIG_PATH)
        except Exception as e:  # noqa: BLE001 — gagal tulis → dialog (pola _save_config)
            with contextlib.suppress(Exception):
                tmp_path.unlink(missing_ok=True)
            messagebox.showerror(
                "Gagal Simpan", f"Tidak bisa menulis config.json:\n{e}",
                parent=self.root)
            return False
        self._refresh_kategori_manual_card()
        return True

    # v3.11.44 — INSTANT-APPLY KATEGORI MANUAL (root cause fix user:
    # "mapping kategori manual di config misal aku udah mapping kok gak
    # masuk di list deviasi gr dan deviasi pcs ya? dan mungkin di tab
    # lainnya juga" + "kok sama aja? tidak terjadi apa apa"): kategori
    # manual baru disimpan → terapkan LANGSUNG ke append1_df IN-MEMORY
    # (mirror apply_kategori_manual append1 LANGKAH 5d — prioritas
    # tertinggi, kunci kanonik norm_nama_barang_key) + refresh view
    # ber-kategori. Dulu kategori manual hanya hidup saat pipeline RUN
    # (log lama: "diterapkan mulai run pipeline berikutnya") — user tak
    # sadar harus re-run → terasa "tidak terjadi apa apa".
    # Dipanggil setelah _kategori_manual_save sukses (Identifikasi/Edit).
    # v3.11.58 — HAPUS kini JUGA instant: nilai PRA-manual per nama
    # di-snapshot (first-seen per sesi, self._kat_pra_manual) saat
    # live-apply; _kategori_revert_manual_live memulihkannya (lihat
    # _kategori_delete). Kasus mapping yang dibakar pipeline di sesi
    # SEBELUMnya (snapshot tak ada) → degrade ke perilaku lama (nilai
    # tetap sampai run berikutnya — pesan log tetap jujur).
    def _apply_kategori_manual_live(self) -> int:
        """Terapkan KategoriManual (config) ke self.append1_df in-place
        + refresh view ber-kategori. Return jumlah baris ter-update."""
        df = getattr(self, "append1_df", None)
        if (df is None or getattr(df, "empty", True)
                or "KATEGORI" not in getattr(df, "columns", [])
                or "Nama Barang" not in getattr(df, "columns", [])):
            return 0
        km = {}
        for k, v in (self._kategori_manual_map() or {}).items():
            kk = norm_nama_barang_key(k)
            vv = str(v).strip()
            if (kk and vv and vv.lower() not in ("nan", "none")
                    and vv not in ("-", "\u2014")):
                km[kk] = vv
        if not km:
            return 0
        keys = norm_nama_barang_key_series(df["Nama Barang"])
        val = keys.map(km)
        has = val.notna()
        n = int(has.sum())
        if n:
            # v3.11.58 — snapshot nilai PRA-manual per nama (first-seen
            # per sesi): hanya nama yang BELUM pernah di-snapshot —
            # nilai pra-edit (manual lama) tidak menimpa nilai otomatis
            # yang tersimpan saat identifikasi pertama.
            _pra = getattr(self, "_kat_pra_manual", None)
            if _pra is None:
                _pra = self._kat_pra_manual = {}
            _pre_kat = df.loc[has, "KATEGORI"]
            for _nk, _pv in zip(keys[has].tolist(),
                                _pre_kat.tolist()):
                _pv_s = str(_pv).strip() if _pv is not None else ""
                if _pv_s and _pv_s.lower() not in ("nan", "none"):
                    _pra.setdefault(_nk, _pv_s)
            df.loc[has, "KATEGORI"] = val[has]   # in-place — shared views
        # refresh view ber-kategori (deviasi GR/PCS + pivot + nominal
        # + rekap selisih IN — v3.11.58: tab terakhir dulu TERLEWAT,
        # kolom KATEGORI + filter ⧩ default-nya basi sampai re-run)
        for view in (getattr(self, "deviasi_gr_view", None),
                     getattr(self, "deviasi_pcs_view", None),
                     getattr(self, "pivot_view", None),
                     getattr(self, "nominal_resto_view", None),
                     getattr(self, "in_selisih_view", None)):
            if view is not None and hasattr(view, "on_kategori_manual_changed"):
                with contextlib.suppress(Exception):
                    view.on_kategori_manual_changed()
        return n

    # v3.11.58 — INSTANT-REVERT HAPUS MAPPING (audit mapping manual):
    # dulu HAPUS tidak instant ("nilai kategori otomatis pra-manual
    # tidak tersimpan di memori") → kolom "Kategori (app)" daftar 42.17
    # menampilkan nilai manual yang SUDAH DIHAPUS seolah kategori
    # efektif (menyesatkan — user kira hapus tidak bekerja). Kini nilai
    # pra-manual dipulihkan dari snapshot sesi (_kat_pra_manual —
    # diisi _apply_kategori_manual_live first-seen per nama) in-place
    # + refresh view ber-kategori (paritas penuh dgn EDIT yang instant).
    # Snapshot tak ada (mapping dibakar pipeline run sesi sebelumnya)
    # → return 0, nilai tetap sampai run berikutnya (perilaku lama,
    # pesan log _kategori_delete tetap jujur soal itu).
    def _kategori_revert_manual_live(self, names) -> int:
        """Pulihkan KATEGORI pra-manual utk `names` (iterable nama barang
        mentah) di self.append1_df in-place + refresh view. Return
        jumlah baris ter-update."""
        df = getattr(self, "append1_df", None)
        _pra = getattr(self, "_kat_pra_manual", None) or {}
        if (df is None or getattr(df, "empty", True) or not _pra
                or "KATEGORI" not in getattr(df, "columns", [])
                or "Nama Barang" not in getattr(df, "columns", [])):
            return 0
        hapus = {}
        for nm in names:
            nk = norm_nama_barang_key(nm)
            if nk in _pra:
                hapus[nk] = _pra.pop(nk)
        if not hapus:
            return 0
        keys = norm_nama_barang_key_series(df["Nama Barang"])
        val = keys.map(hapus)
        has = val.notna()
        n = int(has.sum())
        if n:
            df.loc[has, "KATEGORI"] = val[has]   # in-place — shared views
        for view in (getattr(self, "deviasi_gr_view", None),
                     getattr(self, "deviasi_pcs_view", None),
                     getattr(self, "pivot_view", None),
                     getattr(self, "nominal_resto_view", None),
                     getattr(self, "in_selisih_view", None)):
            if view is not None and hasattr(view, "on_kategori_manual_changed"):
                with contextlib.suppress(Exception):
                    view.on_kategori_manual_changed()
        return n

    # =====================================================================
    # v3.11.9 — AUTO FILE DEVIASI BULAN LALU (tab ⚙️ Config + wiring)
    # =====================================================================
    def _dev_bulanan_load_form(self):
        """Isi form kartu (folder + jumlah + mode) dari config.json —
        toleran (file/rusak → default; mirror _kategori_manual_map).
        v3.11.11 — + DeviasiBulananMode 'manual' (default) | 'auto'."""
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError, ValueError):
            data = {}
        folder = (data.get("DeviasiBulananFolder",
                           self._DEV_BULANAN_DEF_FOLDER)
                  if isinstance(data, dict)
                  else self._DEV_BULANAN_DEF_FOLDER)
        if not isinstance(folder, str) or not folder.strip():
            folder = self._DEV_BULANAN_DEF_FOLDER
        jumlah = (data.get("DeviasiBulananJumlah", 1)
                  if isinstance(data, dict) else 1)
        if isinstance(jumlah, bool) or not isinstance(jumlah, int) \
                or not (1 <= jumlah <= 12):
            jumlah = 1
        # v3.11.53 — mode auto DIHAPUS (user: "hapus auto file deviasi
        # bulan lalu"). Hanya manual via tombol 📂. DeviasiBulananMode
        # diabaikan dari config (force manual).
        if getattr(self, "dev_bulanan_folder_var", None) is not None:
            self.dev_bulanan_folder_var.set(folder)
            self.dev_bulanan_jumlah_var.set(str(jumlah))
            # mode selector dihapus — SegmentBar tidak ada lagi.
        self._dev_bulanan_status_default()

    def _dev_bulanan_status_default(self):
        """Status kartu default (folder ada/belum + jumlah).

        v3.11.12 — + BARIS KEDUA transparansi bulan (user: "gimana cara
        tau misal sekarang bulan september apakah program otomatis
        ambil yang agustus?"): program TIDAK memakai bulan kalender
        mentah — periode = data run terakhir (audit_result['period']
        dari timestamp dokumen IN terbaru; fallback bulan komputer
        bila belum ada run), lalu mundur N bulan → file target
        '{12+month}.{BULAN} {TAHUN}' + tanda ✓/✗ keberadaan di folder.
        v3.11.53 — mode auto dihapus, status selalu "manual"."""
        if getattr(self, "dev_bulanan_status_var", None) is None:
            return
        folder = (getattr(self, "dev_bulanan_folder_var", None)
                  and self.dev_bulanan_folder_var.get().strip()) or ""
        try:
            jumlah = int(self.dev_bulanan_jumlah_var.get())
        except (TypeError, ValueError):
            jumlah = 1
        _ada = os.path.isdir(folder)
        baris1 = (
            f"Folder: {'✓ ada' if _ada else '✗ belum ada di komputer ini'} "
            f"· {jumlah} bulan mundur · manual — muat via tombol "
            "(pipeline tidak otomatis memuat).")
        # v3.11.12 — baris transparansi: periode data → file target
        # N bulan mundur (+ ✓/✗ keberadaan file — folder ada).
        period = ((getattr(self, "audit_result", None) or {})
                  .get("period"))
        if not (isinstance(period, (list, tuple)) and len(period) == 2):
            import datetime as _dt
            _now = _dt.datetime.now()
            period = (_now.year, _now.month)
            _sumber = "bulan komputer — belum ada run pipeline"
        else:
            _sumber = "data run terakhir"
        baris2 = ""
        try:
            _per = (int(period[0]), int(period[1]))
        except (TypeError, ValueError):
            _per = None
        if _per is not None and 1 <= _per[1] <= 12:
            _targets = bulan_mundur_list(_per, jumlah)
            _bases = None
            if _ada:
                try:
                    _ext_ok = {".xlsx", ".xlsm", ".xls", ".xlsb"}
                    _bases = {
                        os.path.splitext(nm)[0].strip().upper()
                        for nm in os.listdir(folder)
                        if os.path.splitext(nm)[1].lower() in _ext_ok}
                except OSError:
                    _bases = None
            _parts = []
            for _y, _m in _targets:
                # v3.11.52 — pattern prefix 12+month (Jan=13, Okt=22, Agu=20)
                _prefix = 12 + _m
                _want = f"{_prefix}.{_BULAN_NAME[_m]} {_y}".upper()
                if _bases is not None:
                    _want += (" ✓" if _want in _bases else " ✗")
                _parts.append(_want)
            if _parts:
                baris2 = (f"Periode data: {_BULAN_NAME[_per[1]]} "
                          f"{_per[0]} ({_sumber}) → file dicari: "
                          + " · ".join(_parts))
        self.dev_bulanan_status_var.set(
            baris1 + (("\n" + baris2) if baris2 else ""))

    def _flash_devbulanan_status(self, msg: str):
        """Flash status kartu 2,5 dtk lalu pulih ke status default
        (pola _flash_status popup; FLASH_MS seragam repo)."""
        if getattr(self, "dev_bulanan_status_var", None) is None:
            return
        self.dev_bulanan_status_var.set(msg)
        if getattr(self, "_devbul_flash_after", None) is not None:
            with contextlib.suppress(Exception):
                self.root.after_cancel(self._devbul_flash_after)
        # v3.11.10 — FIX crash live (laporan user): 'suppress' adalah
        # context manager, BUKAN callable — contextlib.suppress(...)(fn)
        # melempar TypeError "'suppress' object is not callable" di
        # callback after(2500) tiap kali kartu DEV BULANAN di-flash
        # (status tersangkut di pesan flash selamanya). Pola benar:
        # bungkus pemanggilan dalam blok `with` via method kecil.
        self._devbul_flash_after = self.root.after(
            2500, self._devbul_flash_restore)

    def _devbul_flash_restore(self):
        """v3.11.10 — pemulih status kartu DEV BULANAN pasca-flash
        (dipanggil after(2500); widget mungkin sudah hancur saat
        callback jalan → suppress)."""
        with contextlib.suppress(Exception):
            self._dev_bulanan_status_default()

    def _dev_bulanan_save(self):
        """💾 Simpan — tulis folder + jumlah ke config.json key
        DeviasiBulananFolder / DeviasiBulananJumlah (read-modify-write
        ATOMIK .bak + tmp + os.replace — mirror _kategori_manual_save;
        key lain tak tersentuh)."""
        folder = (getattr(self, "dev_bulanan_folder_var", None)
                  and self.dev_bulanan_folder_var.get().strip()) or ""
        try:
            jumlah = int(self.dev_bulanan_jumlah_var.get())
        except (TypeError, ValueError):
            jumlah = 0
        if not folder:
            self._flash_devbulanan_status(
                "⚠ Folder tidak boleh kosong.")
            return
        if not (1 <= jumlah <= 12):
            self._flash_devbulanan_status(
                "⚠ Jumlah File harus angka bulat 1–12.")
            return
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
        except FileNotFoundError:
            data = {}
        except json.JSONDecodeError as e:
            messagebox.showerror(
                "Config Rusak",
                f"config.json tidak bisa dibaca (JSON invalid):\n{e}",
                parent=self.root)
            return
        if not isinstance(data, dict):
            messagebox.showerror(
                "Config Rusak",
                "config.json rusak (akar harus objek JSON {…}).",
                parent=self.root)
            return
        data["DeviasiBulananFolder"] = folder
        data["DeviasiBulananJumlah"] = jumlah
        # v3.11.53 — mode auto DIHAPUS (user: "hapus auto file deviasi
        # bulan lalu"). Selalu manual — gak simpan DeviasiBulananMode lagi
        # (key lama di config lama diabaikan, gak ditimpa).
        backup_path = CONFIG_PATH.with_suffix(".json.bak")
        if CONFIG_PATH.exists():
            with contextlib.suppress(OSError):
                shutil.copy2(CONFIG_PATH, backup_path)
        tmp_path = CONFIG_PATH.with_suffix(".json.tmp")
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            os.replace(tmp_path, CONFIG_PATH)
        except Exception as e:  # noqa: BLE001 — gagal tulis → dialog (pola _save_config)
            with contextlib.suppress(Exception):
                tmp_path.unlink(missing_ok=True)
            messagebox.showerror(
                "Gagal Simpan", f"Tidak bisa menulis config.json:\n{e}",
                parent=self.root)
            return
        self._flash_devbulanan_status(
            f"✓ Tersimpan — {jumlah} bulan mundur · manual — muat via "
            "tombol 📂.")
        self._append_log_batched(
            f"\n[DEV BULANAN] File deviasi bulan lalu tersimpan: "
            f"folder '{folder}' · {jumlah} bulan mundur · mode manual "
            "(v3.11.53 — auto-load dihapus, hanya manual).\n")

    def _dev_bulanan_load_now(self):
        """v3.11.11 — tombol 📂 Muat Sekarang (user: "autofile deviasi
        bulan lalu aku bisa proses pipie line sendiri tidak jadi 1
        lagi"): muat file deviasi '{12+month}.{BULAN} {TAHUN}' N bulan mundur
        SEKARANG — tanpa menunggu/mengulang run pipeline. Folder +
        jumlah dibaca dari FORM saat tombol ditekan (belum perlu 💾
        Simpan); periode = data run terakhir (fallback bulan kalender
        sekarang).
        v3.11.30 — TUJUAN KINI APP-LEVEL (tab 📋 Laporan/komparasi
        dihapus): parse di worker → self._lalu_file_df → kolom Dev.
        Bulan Lalu + analisa lalu-kini + popup Nominal aktif (tanpa
        pindah tab)."""
        folder = (getattr(self, "dev_bulanan_folder_var", None)
                  and self.dev_bulanan_folder_var.get().strip()) or ""
        try:
            jumlah = int(self.dev_bulanan_jumlah_var.get())
        except (TypeError, ValueError):
            jumlah = 0
        if not folder:
            self._flash_devbulanan_status(
                "⚠ Folder kosong — isi folder deviasi bulanan dulu.")
            return
        if not (1 <= jumlah <= 12):
            self._flash_devbulanan_status(
                "⚠ Jumlah File harus angka bulat 1–12.")
            return
        if not os.path.isdir(folder):
            self._flash_devbulanan_status(
                f"✗ Folder belum ada di komputer ini: {folder}")
            return
        _adf = getattr(self, "append1_df", None)
        if _adf is None or getattr(_adf, "empty", True):
            self._flash_devbulanan_status(
                "⚠ Jalankan pipeline (Proses) dulu — kolom Dev. Bulan "
                "Lalu butuh data saat ini.")
            return
        # periode: data run terakhir → fallback bulan sekarang
        period = ((getattr(self, "audit_result", None) or {})
                  .get("period"))
        if not (isinstance(period, (list, tuple)) and len(period) == 2):
            import datetime as _dt
            _now = _dt.datetime.now()
            period = (_now.year, _now.month)
        try:
            cfg = (folder, (int(period[0]), int(period[1])), jumlah)
        except (TypeError, ValueError):
            self._flash_devbulanan_status(
                "⚠ Periode data tidak valid — jalankan pipeline ulang.")
            return
        paths = []
        with contextlib.suppress(Exception):
            paths = auto_bulanan_paths(cfg)
        if not paths:
            self._flash_devbulanan_status(
                # v3.14.1 — FIX L-5: pattern v3.11.52 = prefix 12+bulan
                # (JAN=13 … AGU=20 … DES=24 — '20.' lama hanya kebetulan
                # benar utk Agustus; mirror deviasi_file.auto_bulanan_paths
                # + docstring _dev_bulanan_load_now di atas).
                "✗ Belum ada file '{12+bulan}.{BULAN} {TAHUN}' cocok di "
                "folder itu untuk periode data — cek nama file / jumlah "
                "bulan mundur.")
            return
        self._load_lalu_paths(paths, note="Manual: ")
        self._flash_devbulanan_status(
            f"{len(paths)} file deviasi bulan lalu dimuat — kolom Dev. "
            "Bulan Lalu aktif.")

    def _dev_bulanan_cfg(self, audit_result):
        """v3.11.9 → v3.11.30 — cfg utk deviasi_file.auto_bulanan_paths:
        (folder, (tahun, bulan), jumlah) atau None (fitur mati jujur —
        folder config tak ada / config tak terbaca).

        Folder + jumlah dibaca dari config.json (tersimpan — BUKAN isi
        form yang belum disimpan); periode dari audit_result['period']
        (bulan data berjalan; fallback bulan sekarang — mirror main.py)."""
        folder = None
        jumlah = 1
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                folder = data.get("DeviasiBulananFolder",
                                  self._DEV_BULANAN_DEF_FOLDER)
                jumlah = data.get("DeviasiBulananJumlah", 1)
        except (OSError, json.JSONDecodeError, ValueError):
            return None
        if not isinstance(folder, str) or not folder.strip():
            return None
        if not os.path.isdir(folder):
            return None
        if isinstance(jumlah, bool) or not isinstance(jumlah, int) \
                or not (1 <= jumlah <= 12):
            jumlah = 1
        period = ((audit_result or {}).get("period")
                  if audit_result else None)
        if not (isinstance(period, (list, tuple)) and len(period) == 2):
            import datetime as _dt
            _now = _dt.datetime.now()
            period = (_now.year, _now.month)
        try:
            tahun, bulan = int(period[0]), int(period[1])
        except (TypeError, ValueError):
            return None
        if not (1 <= bulan <= 12):
            return None
        return (folder, (tahun, bulan), jumlah)

    def _kategori_dialog(self, title: str, items: list,
                         current: str = ""):
        """Dialog pilih kategori utk items (list nama barang). Return
        kategori terpilih (string non-kosong) atau None bila dibatalkan.
        Combobox EDITABLE — nilai dari data + mapping manual; user boleh
        mengetik kategori baru (mis. 'BEBAN GAS - RESTO')."""
        win = tk.Toplevel(self.root)
        win.title(title)
        win.transient(self.root)
        win.grab_set()
        win.resizable(False, False)
        body = tk.Frame(win, bg=C_CARD)
        body.pack(fill="both", expand=True, padx=16, pady=14)
        tk.Label(body, text="Barang:", bg=C_CARD, fg=C_HEADER,
                 font=font(9, "bold")).pack(anchor="w")
        preview = items[0] if len(items) == 1 \
            else f"{len(items)} barang dipilih"
        tk.Label(body, text=preview, bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(9), wraplength=420,
                 justify="left").pack(anchor="w", pady=(0, 8))
        tk.Label(body, text="Kategori:", bg=C_CARD, fg=C_HEADER,
                 font=font(9, "bold")).pack(anchor="w")
        var = tk.StringVar(value=current)
        combo = ttk.Combobox(body, textvariable=var,
                             values=self._kategori_values(), width=48)
        combo.pack(fill="x", pady=(2, 12))
        combo.focus_set()
        result = {"v": None}

        def _ok():
            v = var.get().strip()
            if not v:
                messagebox.showwarning(
                    "Validasi", "Kategori tidak boleh kosong.", parent=win)
                return
            result["v"] = v
            win.destroy()

        btns = tk.Frame(body, bg=C_CARD)
        btns.pack(fill="x")
        AccentButton(btns, text="Simpan", command=_ok).pack(side="left")
        GhostButton(btns, text="Batal",
                    command=win.destroy).pack(side="left", padx=(8, 0))
        win.bind("<Return>", lambda _e: _ok())
        win.bind("<Escape>", lambda _e: win.destroy())
        win.wait_window()
        return result["v"]

    def _kategori_identify(self):
        """Tombol 🎯 Identifikasi — barang terpilih di daftar 42.17
        diberi kategori via dialog (multi-select didukung: semua yang
        terpilih dapat kategori yang sama). v3.11.8: daftar = SEMUA
        barang bersaldo 42.17 — identifikasi bisa utk barang TANPA
        kategori app (mengisi) MAUPUN yang sudah ber-kategori (menimpa
        — prioritas tertinggi LANGKAH 5d)."""
        sel = self.kat_4217_tree.selection()
        if not sel:
            messagebox.showwarning(
                "Identifikasi Kategori",
                "Pilih dulu barang (bisa lebih dari satu) di daftar "
                "'Barang bersaldo 42.17'.", parent=self.root)
            return
        items = [self.kat_4217_tree.set(k, "barang") for k in sel
                 if not str(self.kat_4217_tree.set(k, "barang")).startswith(
                     "(")]
        if not items:
            messagebox.showwarning(
                "Identifikasi Kategori",
                "Baris placeholder tidak bisa diidentifikasi — jalankan "
                "MULAI PROSES dulu.", parent=self.root)
            return
        kat = self._kategori_dialog("Identifikasi Kategori", items)
        if not kat:
            return
        if self._kategori_manual_save({b: kat for b in items}):
            # v3.11.44 — INSTANT-APPLY: mutasi append1_df + refresh view
            # ber-kategori (tanpa re-run pipeline — root cause "gak masuk
            # di list deviasi gr dan pcs").
            _n = self._apply_kategori_manual_live()
            self._append_log_batched(
                f"[KATEGORI MANUAL] {len(items)} barang → '{kat}' "
                f"(config.json · {_n:,} baris langsung diterapkan ke "
                "tampilan aktif)\n")

    def _kategori_edit(self):
        """Tombol ✏️ Edit — ubah kategori mapping tersimpan (dialog
        ter-prefill nilai lama)."""
        sel = self.kat_map_tree.selection()
        if not sel:
            messagebox.showwarning(
                "Edit Kategori Manual",
                "Pilih mapping yang mau diedit di daftar 'Mapping manual "
                "tersimpan'.", parent=self.root)
            return
        updates = {}
        for k in sel:
            name = self.kat_map_tree.set(k, "barang")
            kat = self._kategori_dialog(
                "Edit Kategori Manual", [name],
                current=self.kat_map_tree.set(k, "kategori"))
            if not kat:
                return   # batal → stop (mapping sebelumnya tak tersentuh)
            updates[name] = kat
        if updates and self._kategori_manual_save(updates):
            # v3.11.44 — INSTANT-APPLY (pola _kategori_identify).
            _n = self._apply_kategori_manual_live()
            self._append_log_batched(
                f"[KATEGORI MANUAL] {len(updates)} mapping diubah "
                f"(config.json · {_n:,} baris langsung diterapkan)\n")

    def _kategori_delete(self):
        """Tombol 🗑 Hapus — buang mapping manual (barang kembali ke
        kategori otomatis rekap/master di run berikutnya)."""
        sel = self.kat_map_tree.selection()
        if not sel:
            messagebox.showwarning(
                "Hapus Kategori Manual",
                "Pilih mapping yang mau dihapus di daftar 'Mapping manual "
                "tersimpan'.", parent=self.root)
            return
        names = [self.kat_map_tree.set(k, "barang") for k in sel]
        msg = (f"Hapus identifikasi manual utk:\n\n{names[0]}?"
               if len(names) == 1
               else f"Hapus {len(names)} identifikasi manual?")
        if not messagebox.askyesno("Hapus Kategori Manual", msg,
                                   parent=self.root):
            return
        if self._kategori_manual_save({}, removes=names):
            # v3.11.58 — INSTANT-REVERT: pulihkan nilai pra-manual dari
            # snapshot sesi (dulu: kolom "Kategori (app)" terus menampilkan
            # nilai manual yang sudah dihapus sampai re-run — user kira
            # hapus tidak bekerja). Snapshot tak ada (mapping lintas-sesi)
            # → 0 baris dipulihkan, nilai tetap sampai run berikutnya.
            # Card di-refresh LAGI setelah revert: refresh di dalam save
            # terjadi SEBELUM revert (app_map masih memuat nilai manual
            # basi — efektif km_norm sudah kosong karena config dihapus).
            _n = self._kategori_revert_manual_live(names)
            with contextlib.suppress(Exception):
                self._refresh_kategori_manual_card()
            self._append_log_batched(
                f"[KATEGORI MANUAL] {len(names)} mapping dihapus "
                f"(config.json · {_n:,} baris dipulihkan ke kategori "
                "otomatis pra-manual"
                + ("" if _n else
                   " — nilai otomatis tidak tersimpan di sesi ini, "
                   "sepenuhnya segar setelah run pipeline berikutnya")
                + ")\n")

    # =====================================================================
    # TAB: PROSES
    # =====================================================================
    def _build_proses_tab(self):
        tab = self.tab_proses
        wrap = tk.Frame(tab, bg=C_BG)
        wrap.pack(fill="both", expand=True, padx=12, pady=12)

        # --- Card: Kontrol Pipeline ---
        ctrl = tk.Frame(wrap, bg=C_CARD, highlightbackground="#e2e8f0",
                        highlightthickness=1)
        ctrl.pack(fill="x")
        ctrl_inner = tk.Frame(ctrl, bg=C_CARD)
        ctrl_inner.pack(fill="x", padx=16, pady=14)

        tk.Label(ctrl_inner, text="Kontrol Pipeline", bg=C_CARD, fg=C_HEADER,
                 font=font(12, "bold")).pack(anchor="w")

        btns = tk.Frame(ctrl_inner, bg=C_CARD)
        btns.pack(fill="x", pady=(0, 10))
        self.btn_mulai = AccentButton(btns, text="🚀 MULAI PROSES",
                                      command=self._start_pipeline)
        self.btn_mulai.pack(side="left")

        self.btn_stop = DangerButton(btns, text="⏹ Stop", state="disabled",
                                     command=self._stop_pipeline)
        self.btn_stop.pack(side="left", padx=(8, 0))
        # FIX A-02: state disabled dari constructor tidak memakai styling
        # dim → panggil set_enabled sekali supaya konsisten visual.
        self.btn_stop.set_enabled(False)

        self.btn_bersih = GhostButton(btns, text="🧹 Bersihkan Log",
                                      command=self._clear_log)
        self.btn_bersih.pack(side="left", padx=(8, 0))

        # v3.9.33 — AUDIT FIX (48-f MEDIUM): log konsol (state disabled) tidak
        # bisa di-copy — tombol salin SELURUH isi log ke clipboard.
        self.btn_salin_log = GhostButton(btns, text="📋 Salin Log",
                                         command=self._copy_log)
        self.btn_salin_log.pack(side="left", padx=(8, 0))

        # v3.9.37 — ↻ Refresh Sumber: dialog selektif (file yang berubah
        # sejak proses terakhir tercentang default; file lain tak dibaca
        # ulang — cache bacaan).
        # v3.9.59 — FIX 2a-09/2f-13: label disamakan dgn toolbar (dulu
        # '🔄 Refresh File Sumber…' — dua label utk aksi yang sama).
        self.btn_refresh_src = GhostButton(
            btns, text="↻ Refresh Sumber",
            command=self._open_refresh_dialog)
        self.btn_refresh_src.pack(side="left", padx=(8, 0))

        # v3.9.59 — FIX 2a-09/2f-13: label disamakan dgn toolbar (dulu
        # '💾 Export ke Excel' — dua label utk aksi yang sama).
        self.btn_export = GhostButton(btns, text="💾 Export Excel",
                                      state="disabled",
                                      command=self._export_excel)
        self.btn_export.pack(side="left", padx=(8, 0))

        self.status_var = tk.StringVar(value="Status: siap.")
        status_row = tk.Frame(ctrl_inner, bg=C_CARD)
        status_row.pack(fill="x")
        self.status_spinner = Spinner(status_row, size=18, bg=C_CARD)
        self.status_spinner.pack(side="left", padx=(0, 8))
        self.status_spinner.stop()
        tk.Label(status_row, textvariable=self.status_var, bg=C_CARD,
                 fg=C_HEADER, font=font(10, "bold")).pack(anchor="w")
        self.progress = ttk.Progressbar(ctrl_inner, mode="indeterminate",
                                        orient="horizontal")
        self.progress.pack(fill="x", pady=(6, 2))

        # v3.11.56 — KARTU PRA-PIPELINE: set SEMUA parameter analisa
        # SEBELUM proses (user: "sekarang aku bisa set kolom H atau key
        # sebelum pipeline biar gak nunggu loading 2x. Pokok nya semua
        # aku bisa set di awal dulu terus proses pipe line").
        self._build_prepipeline_card(wrap)

        # --- KPI row ---
        kpi_row = KpiRow(wrap)
        self.kpi_status = KpiCard(kpi_row, "Status Pipeline", "SIAP",
                                  "menunggu perintah", C_GREEN)
        self.kpi_elapsed = KpiCard(kpi_row, "Waktu Berjalan", "0.0 dtk",
                                   "sejak MULAI PROSES", C_HEADER)
        # v3.9.59 — FIX 2a-09: label KPI berbahasa Indonesia (dulu 'Rows
        # …' EN — nilai di bawahnya sudah '1.500 baris' per FIX 6a-05,
        # label saja yang tertinggal).
        self.kpi_append = KpiCard(kpi_row, "Baris Append1", "—",
                                  "pipeline belum jalan")
        self.kpi_rincian = KpiCard(kpi_row, "Baris Rincian PO", "—",
                                   "pipeline belum jalan")
        for c in (self.kpi_status, self.kpi_elapsed, self.kpi_append,
                  self.kpi_rincian):
            kpi_row.add(c)
        kpi_row.pack(fill="x", pady=12)

        # --- Konsol log gelap ---
        log_card = tk.Frame(wrap, bg=C_CARD, highlightbackground="#e2e8f0",
                            highlightthickness=1)
        log_card.pack(fill="both", expand=True)
        log_head = tk.Frame(log_card, bg=C_CARD)
        log_head.pack(fill="x", padx=16, pady=(14, 0))
        tk.Label(log_head, text="Log Proses", bg=C_CARD, fg=C_HEADER,
                 font=font(12, "bold")).pack(anchor="w")

        log_wrap = tk.Frame(log_card, bg=C_CARD)
        log_wrap.pack(fill="both", expand=True, padx=16, pady=(8, 16))
        self.log_text, _ = make_log_console(log_wrap)
        # v3.11.56 — U3: PANEL RINGKASAN hasil pipeline — dibangun SETELAH
        # log_card (referensi disimpan utk repack 'before=') dan awalnya
        # TERSEMBUNYI; di-pack ulang + diisi _on_pipeline_done.
        self._log_card_ref = log_card
        self._build_ringkasan_card(wrap)

    # =====================================================================
    # v3.11.56 — KARTU PRA-PIPELINE (tab 🚀 Proses)
    # =====================================================================
    def _build_prepipeline_card(self, parent):
        """v3.11.56 — kartu "set sekali sebelum proses": SEMUA parameter
        analisa (Tanggal H preset + ambang ACR/COM/Drastis/Manual + mode
        Saldo Sistem) yang DULU baru bisa diatur
        SETELAH pipeline (spinbox kartu Filter tab 📦/🧩 → recompute)
        kini bisa diatur di AWAL — render pertama 🚀 MULAI PROSES
        langsung memakai nilai itu (tanpa "load pipeline → set H →
        reload" 2× — keluhan user).
        v3.17.0 — spin KRONIS dihapus bersama anak tab 'Analisa Kronis'.

        Mekanisme: shared state yang SAMA dipakai kedua tab Deviasi
        (listener — sinkron 2 arah dgn spinbox kartu Filter) + persist
        settings.json. H di-kunci via SharedTanggalH.lock_preset →
        load_data TIDAK men-snap H ke data (checkbox "Auto" = perilaku
        lama: deteksi + snap dinamis)."""
        card = tk.Frame(parent, bg=C_CARD, highlightbackground="#e2e8f0",
                        highlightthickness=1)
        card.pack(fill="x", pady=(12, 0))
        inner = tk.Frame(card, bg=C_CARD)
        inner.pack(fill="x", padx=16, pady=(12, 10))

        tk.Label(inner, text="Pra-Pipeline — set sekali, render pertama "
                             "langsung pakai",
                 bg=C_CARD, fg=C_HEADER, font=font(12, "bold")).pack(
            anchor="w")
        tk.Label(inner,
                 text="Atur semua parameter analisa sebelum mulai proses — "
                      "tanpa tunggu render ulang 2×. Nilai sinkron 2 arah "
                      "dengan kartu Filter tab 📦/🧩 dan bertahan lintas "
                      "sesi (settings.json). Tanggal H ter-kunci (preset) "
                      "sampai checkbox Auto dicentang.",
                 bg=C_CARD, fg=C_TEXT_MUTED, font=font(8)).pack(
            anchor="w", pady=(2, 8))

        # --- r1: TANGGAL H (preset) + AMBANG ACR + AMBANG COM ---
        r1 = tk.Frame(inner, bg=C_CARD)
        r1.pack(fill="x")
        tk.Label(r1, text="TANGGAL H", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8, "bold")).pack(side="left")
        self._pre_h_var = tk.StringVar(value=str(self._shared_h.h))
        self._pre_h_spin = ttk.Spinbox(
            r1, textvariable=self._pre_h_var, from_=1, to=31, increment=1,
            width=4, font=font(9), command=self._on_pre_h_change)
        self._pre_h_spin.pack(side="left", padx=(6, 6))
        self._pre_h_spin.bind("<Return>", lambda e: self._on_pre_h_change())
        # v3.11.57 — FIX laporan user ("kolom H aku isi 5 ... tetap 25"):
        # command= spinbox HANYA menembak klik panah ▲▼; <Return> hanya
        # tombol Enter. Ketik lalu klik 🚀 MULAI PROSES = nilai TERBUANG
        # senyap (kartu bahkan masih menampilkan nilai itu). Kini nilai
        # di-commit juga saat fokus meninggalkan spin (<FocusOut>) —
        # jaring kedua: _flush_prepipeline_card di _start_pipeline.
        self._pre_h_spin.bind(
            "<FocusOut>", lambda e: self._on_pre_focusout("h"))
        # Auto = perilaku lama (deteksi dinamis + snap data — no preset)
        self._pre_auto_var = tk.BooleanVar(
            value=not getattr(self._shared_h, "preset_locked", False))
        ttk.Checkbutton(r1, text="Auto (deteksi dari data)",
                        variable=self._pre_auto_var,
                        command=self._on_pre_auto_toggle).pack(
            side="left", padx=(0, 16))
        if not getattr(self._shared_h, "preset_locked", False):
            # mode Auto aktif → spin H non-aktif (nilai deteksi dinamis);
            # uncheck Auto → aktif kembali (nilai jadi preset terkunci).
            self._pre_h_spin.configure(state="disabled")

        tk.Label(r1, text="AMBANG ACR to BOM", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8, "bold")).pack(side="left")
        self._pre_acr_var = tk.StringVar(
            value=self._fmt_pre_num(self._shared_acr.pct))
        acr_spin = ttk.Spinbox(
            r1, textvariable=self._pre_acr_var, from_=1, to=200,
            increment=1, width=5, font=font(9),
            command=self._on_pre_acr_change)
        acr_spin.pack(side="left", padx=(6, 0))
        acr_spin.bind("<Return>", lambda e: self._on_pre_acr_change())
        acr_spin.bind(
            "<FocusOut>", lambda e: self._on_pre_focusout("acr"))  # v3.11.57
        tk.Label(r1, text="% ×BOM", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8)).pack(side="left", padx=(3, 16))

        tk.Label(r1, text="AMBANG COM ±", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8, "bold")).pack(side="left")
        self._pre_com_var = tk.StringVar(
            value=self._fmt_pre_num(self._shared_com.pct))
        com_spin = ttk.Spinbox(
            r1, textvariable=self._pre_com_var, from_=0, to=500,
            increment=5, width=5, font=font(9),
            command=self._on_pre_com_change)
        com_spin.pack(side="left", padx=(6, 0))
        com_spin.bind("<Return>", lambda e: self._on_pre_com_change())
        com_spin.bind(
            "<FocusOut>", lambda e: self._on_pre_focusout("com"))  # v3.11.57
        tk.Label(r1, text="% dr median", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8)).pack(side="left", padx=(3, 0))

        # --- r2: AMBANG DRASTIS + AMBANG MANUAL + SALDO SISTEM ---
        r2 = tk.Frame(inner, bg=C_CARD)
        r2.pack(fill="x", pady=(6, 0))
        tk.Label(r2, text="AMBANG DRASTIS ±", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8, "bold")).pack(side="left")
        self._pre_drastis_var = tk.StringVar(
            value=self._fmt_pre_num(self._shared_drastis.pct))
        drastis_spin = ttk.Spinbox(
            r2, textvariable=self._pre_drastis_var, from_=5, to=95,
            increment=5, width=5, font=font(9),
            command=self._on_pre_drastis_change)
        drastis_spin.pack(side="left", padx=(6, 0))
        drastis_spin.bind(
            "<Return>", lambda e: self._on_pre_drastis_change())
        drastis_spin.bind(
            "<FocusOut>", lambda e: self._on_pre_focusout("drastis"))  # v3.11.57
        tk.Label(r2, text="% drastis", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8)).pack(side="left", padx=(3, 16))

        tk.Label(r2, text="AMBANG MANUAL", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8, "bold")).pack(side="left")
        self._pre_manual_var = tk.StringVar(
            value=self._fmt_pre_num(self._shared_manual.val))
        manual_spin = ttk.Spinbox(
            r2, textvariable=self._pre_manual_var, from_=1.05, to=5.0,
            increment=0.05, width=5, font=font(9),
            command=self._on_pre_manual_change)
        manual_spin.pack(side="left", padx=(6, 0))
        manual_spin.bind("<Return>", lambda e: self._on_pre_manual_change())
        manual_spin.bind(
            "<FocusOut>", lambda e: self._on_pre_focusout("manual"))  # v3.11.57
        tk.Label(r2, text="× rasio", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8)).pack(side="left", padx=(3, 16))

        tk.Label(r2, text="SALDO SISTEM", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8, "bold")).pack(side="left")
        self._pre_saldo_var = tk.StringVar(
            value=("42.17" if self._shared_saldo_sistem.mode == "4217"
                   else "Pivot"))
        saldo_combo = ttk.Combobox(
            r2, textvariable=self._pre_saldo_var, state="readonly",
            width=8, font=font(9))
        saldo_combo["values"] = ["42.17", "Pivot"]
        saldo_combo.pack(side="left", padx=(6, 0))
        saldo_combo.bind("<<ComboboxSelected>>",
                         lambda e: self._on_pre_saldo_change())
        # v3.17.0 — spinbox KRONIS ≥ (anak tab Analisa Kronis) dihapus
        # bersama tab-nya (user: "hapus aja tab analisa kronis dan dead
        # code nya hapus").

        # sinkron 2 arah: ubah dari spinbox kartu Filter tab 📦/🧩 → var
        # kartu pra-pipeline ikut (listener shared state; var.set TIDAK
        # memicu command spinbox → tanpa loop umpan balik).
        self._shared_acr.subscribe(
            lambda v: self._set_pre_var("_pre_acr_var", v))
        self._shared_com.subscribe(
            lambda v: self._set_pre_var("_pre_com_var", v))
        self._shared_drastis.subscribe(
            lambda v: self._set_pre_var("_pre_drastis_var", v))
        self._shared_manual.subscribe(
            lambda v: self._set_pre_var("_pre_manual_var", v))
        self._shared_saldo_sistem.subscribe(
            lambda v: self._set_pre_var(
                "_pre_saldo_var",
                "42.17" if str(v) == "4217" else "Pivot"))
        # H bersama berubah (Apply H tab 📦 / ✕ reset) → var spin ikut.
        self._shared_h.subscribe(self._on_pre_h_sync)

    @staticmethod
    def _fmt_pre_num(v) -> str:
        """v3.11.56 — format angka kartu pra-pipeline ('80', '1.3')."""
        f = float(v)
        return str(int(f)) if f.is_integer() else f"{f:g}"

    def _set_pre_var(self, attr, value):
        """v3.11.56 — listener shared state → var kartu pra-pipeline
        (sinkron 2 arah dgn spinbox kartu Filter tab 📦/🧩)."""
        var = getattr(self, attr, None)
        if var is not None:
            with contextlib.suppress(tk.TclError):
                var.set(value if isinstance(value, str)
                        else self._fmt_pre_num(value))

    def _on_pre_h_sync(self, new_h):
        """v3.11.56 — listener H bersama → var spin kartu pra-pipeline
        (H di-apply/reset dari tab 📦 Deviasi GR dsb.)."""
        var = getattr(self, "_pre_h_var", None)
        if var is not None:
            with contextlib.suppress(tk.TclError):
                var.set(str(int(new_h)))

    def _pre_float(self, var, cur, lo, hi, title, msg, silent=False):
        """v3.11.56 — parse nilai spinbox pra-pipeline (koma/dot ID) +
        validasi rentang; return None + reset var bila tak valid.
        v3.11.57 — silent=True (jalur <FocusOut>): teks tak valid cukup
        di-reset TANPA dialog — FocusOut tidak boleh memicu messagebox
        modal yang memperebutkan fokus (fokus berpindah lagi saat dialog
        ditutup → FocusOut berantai)."""
        try:
            val = float(str(var.get()).strip().replace(",", "."))
        except ValueError:
            var.set(self._fmt_pre_num(cur))
            return None
        if not (lo <= val <= hi):
            if not silent:
                messagebox.showwarning(title, msg, parent=self.root)
            var.set(self._fmt_pre_num(cur))
            return None
        return val

    def _on_pre_h_change(self):
        """v3.11.56 — pra-pipeline: set H PRESET (terkunci) — dipanggil
        spin command / Enter / uncheck Auto. lock_preset → set() state
        (listener view refresh bila H berubah) + preset_locked menahan
        snap load_data run pipeline berikutnya.
        v3.11.57 — dipanggil JUGA dari <FocusOut> spin + flush
        _start_pipeline (FIX "kolom H aku isi 5 ... tetap 25": ketik
        tanpa Enter kini tetap ter-commit). Guard Auto: mode Auto =
        spin non-aktif → tidak ada nilai manual untuk dikunci."""
        # v3.11.57 — mode Auto tercentang: jangan kunci apa pun (FocusOut
        # pada spin disabled / flush pra-pipeline tidak boleh mengunci
        # preset dari teks sisa di spin).
        with contextlib.suppress(tk.TclError):
            if bool(self._pre_auto_var.get()):
                return
        try:
            v = int(float(str(self._pre_h_var.get()).strip()))
        except ValueError:
            self._pre_h_var.set(str(self._shared_h.h))
            return
        v = max(1, min(31, v))
        self._pre_h_var.set(str(v))
        self._shared_h.lock_preset(v)
        save_h_preset(v)
        self._pre_auto_var.set(False)
        # state repair: jalur apapun yang sampai sini = preset manual →
        # spin harus aktif (mis. command spin dari state disabled).
        with contextlib.suppress(tk.TclError):
            self._pre_h_spin.configure(state="normal")

    def _on_pre_auto_toggle(self):
        """v3.11.56 — checkbox Auto: lepas kunci preset → H kembali
        deteksi dinamis (snap data — perilaku lama). Data sudah dimuat →
        snap SEKARANG supaya spin menampilkan nilai yang dipakai run
        berikutnya."""
        if self._pre_auto_var.get():
            self._shared_h.clear_preset()
            save_h_preset(None)
            self._pre_h_spin.configure(state="disabled")
            dv = getattr(self, "deviasi_gr_view", None)
            df = getattr(self, "append1_df", None)
            new_h = None
            if (dv is not None and df is not None
                    and not getattr(df, "empty", True)):
                new_h = dv._default_h_from_data(df)
            if new_h is None:
                # tanpa data (pra-pipeline) → deteksi kalender hari-standar
                # (parity nilai awal startup SharedTanggalH).
                new_h = SharedTanggalH.detect_standard_h()
            if new_h != self._shared_h.h:
                self._shared_h.set(new_h)
            self._pre_h_var.set(str(self._shared_h.h))
        else:
            # manual: kunci nilai spin saat ini sebagai preset.
            self._pre_h_spin.configure(state="normal")
            self._on_pre_h_change()

    def _on_pre_acr_change(self, silent=False):
        val = self._pre_float(
            self._pre_acr_var, self._shared_acr.pct, 1.0, 200.0,
            "Ambang ACR to BOM",
            "Ambang harus angka 1–200 (% × Total ACR/BOM).",
            silent=silent)
        if val is None:
            return
        if self._shared_acr.set(val):
            save_acr_threshold(val)

    def _on_pre_com_change(self, silent=False):
        val = self._pre_float(
            self._pre_com_var, self._shared_com.pct, 0.0, 500.0,
            "Ambang COM",
            "Ambang harus angka 0–500 (persen dari |median| selisih COM).",
            silent=silent)
        if val is None:
            return
        if self._shared_com.set(val):
            save_com_ambang(val)

    def _on_pre_drastis_change(self, silent=False):
        val = self._pre_float(
            self._pre_drastis_var, self._shared_drastis.pct, 5.0, 95.0,
            "Ambang Drastis",
            "Ambang harus angka 5–95 (persen perubahan SO vs kemarin). "
            "50 = bawaan (Turun < 50% / Naik > 150%).",
            silent=silent)
        if val is None:
            return
        if self._shared_drastis.set(val):
            save_drastis_ambang(val)

    def _on_pre_manual_change(self, silent=False):
        val = self._pre_float(
            self._pre_manual_var, self._shared_manual.val, 1.05, 5.0,
            "Ambang Hitung Manual",
            "Ambang harus angka 1,05–5,0 (rasio |SO−W|/|W|). "
            "1,3 = bawaan (sel Y1 sheet user).",
            silent=silent)
        if val is None:
            return
        if self._shared_manual.set(val):
            save_manual_ambang(val)

    def _on_pre_saldo_change(self):
        raw = str(self._pre_saldo_var.get()).strip()
        mode = "pivot" if raw == "Pivot" else "4217"
        if self._shared_saldo_sistem.set(mode):
            save_saldo_sistem_mode(mode)

    def _on_pre_focusout(self, which: str):
        """v3.11.57 — FIX laporan user ("kolom H sebelum proses pipeline
        aku isi 5 ... di tab deviasi gr dan pcs tetap 25 mendeteksi
        tanggal terdekat"): nilai yang DIKETIK di spin kartu Pra-Pipeline
        kini di-commit saat fokus meninggalkan widget (<FocusOut>).

        ROOT CAUSE: command= ttk.Spinbox HANYA menembak klik panah ▲▼ dan
        binding <Return> hanya tombol Enter — alur natural user "ketik
        nilai → langsung klik 🚀 MULAI PROSES" membuang nilai secara
        SENYAP (kartu bahkan masih MENAMPILKAN nilai yang tidak dipakai;
        H tetap terkunci di nilai deteksi 7/14/25 → tab 📦/🧩 menampilkan
        snap tanggal terdekat, bukan angka user).

        Commit di sini SENYAP: teks tak valid/di luar rentang → cukup
        di-balik ke nilai state (FocusOut tidak boleh memicu dialog
        modal yang memperebutkan fokus — dialog menutup → fokus berpindah
        lagi → FocusOut berantai)."""
        with contextlib.suppress(tk.TclError, AttributeError):
            if which == "h":
                # guard Auto ada di _on_pre_h_change (mode Auto = skip)
                self._on_pre_h_change()
            elif which == "acr":
                self._on_pre_acr_change(silent=True)
            elif which == "com":
                self._on_pre_com_change(silent=True)
            elif which == "drastis":
                self._on_pre_drastis_change(silent=True)
            elif which == "manual":
                self._on_pre_manual_change(silent=True)

    def _flush_prepipeline_card(self):
        """v3.11.57 — commit SEMUA nilai spin pra-pipeline yang belum
        ter-commit, TEPAT sebelum pipeline berjalan (semua jalur mulai:
        tombol 🚀 MULAI PROSES, F5, ↻ Refresh Sumber).

        Jaring pengaman <FocusOut>: nilai ketik DIJAMIN terpakai pada run
        INI walau fokus tidak pernah meninggalkan spin (klik tombol via
        keyboard accessibility, Enter virtual, dsb.). Kontrak kartu
        "set sekali → proses" (v3.11.56) kini penuh: apa yang tertulis
        di kartu saat MULAI ditekan = yang dipakai render pertama."""
        for _which in ("h", "acr", "com", "drastis", "manual"):
            self._on_pre_focusout(_which)

    # =====================================================================
    # v3.11.56 — U3: PANEL RINGKASAN hasil pipeline + tombol deep-link
    # lintas tab (U2) — tab 🚀 Proses, muncul setelah run pertama.
    # =====================================================================
    def _update_radar_badge(self):
        """v3.18 — badge jumlah pasangan shift aktif di judul tab radar
        (pola _update_followup_badge — lewat _set_tab_label supaya mode
        label compact tetap konsisten)."""
        with contextlib.suppress(Exception):
            n = int(getattr(self.anomali_radar_view, "_last_count", 0))
            self._set_tab_label(
                self.tab_anomali_radar,
                "🚨 Radar Anomali" + (f" ({n})" if n else ""))

    def _build_ringkasan_card(self, parent):
        card = tk.Frame(parent, bg=C_CARD, highlightbackground="#e2e8f0",
                        highlightthickness=1)
        self._ringkasan_card = card
        inner = tk.Frame(card, bg=C_CARD)
        inner.pack(fill="x", padx=16, pady=(12, 12))
        tk.Label(inner, text="📋 Ringkasan Hasil Pipeline",
                 bg=C_CARD, fg=C_HEADER, font=font(12, "bold")).pack(
            anchor="w")
        self._rk_stats_var = tk.StringVar(value="")
        tk.Label(inner, textvariable=self._rk_stats_var, bg=C_CARD,
                 fg=C_TEXT_MUTED, font=font(9)).pack(anchor="w", pady=(4, 0))
        self._rk_kpi_var = tk.StringVar(value="")
        tk.Label(inner, textvariable=self._rk_kpi_var, bg=C_CARD,
                 fg=C_TEXT_MUTED, font=font(9)).pack(anchor="w", pady=(2, 0))
        self._rk_cek_var = tk.StringVar(value="")
        tk.Label(inner, textvariable=self._rk_cek_var, bg=C_CARD,
                 fg=C_TEXT_MUTED, font=font(9), justify="left",
                 wraplength=860).pack(anchor="w", pady=(2, 0))
        # tombol deep-link (U2): lompat ke tab analisa terkait.
        nav = tk.Frame(inner, bg=C_CARD)
        nav.pack(fill="x", pady=(8, 0))
        GhostButton(nav, text="📦 Deviasi GR",
                    command=lambda: self._go_to_deviasi()).pack(side="left")
        GhostButton(nav, text="🧩 Deviasi PCS",
                    command=self._go_to_deviasi_pcs).pack(
            side="left", padx=(6, 0))
        # v3.18 — deep-link radar anomali (kelompok Pemeriksaan).
        GhostButton(nav, text="🚨 Radar Anomali",
                    command=lambda: self._go_to_tab(
                        self.tab_anomali_radar)).pack(side="left", padx=(6, 0))
        GhostButton(nav, text="📤 Rekap Selisih IN",
                    command=lambda: self._go_to_tab(
                        self.tab_in_selisih)).pack(side="left", padx=(6, 0))
        GhostButton(nav, text="☑ Follow Up",
                    command=lambda: self._go_to_tab(
                        self.tab_followup)).pack(side="left", padx=(6, 0))
        # tersembunyi sampai pipeline pertama sukses — di-pack ulang oleh
        # _update_ringkasan (before=log card → tetap DI ATAS konsol log).
        card.pack_forget()

    def _update_ringkasan(self):
        """v3.11.56 — U3: tampilkan + isi Panel Ringkasan dari hasil run
        terakhir (dipanggil _on_pipeline_done jalur sukses). Gagal
        menghitung bagian mana pun → bagian itu tampil '—' (panel
        ringkasan TIDAK boleh menjatuhkan jalur sukses pipeline)."""
        try:
            self._ringkasan_card.pack(fill="x", pady=(12, 0),
                                      before=self._log_card_ref)
        except (tk.TclError, AttributeError):
            return
        df = getattr(self, "append1_df", None)
        # FIX (test Xvfb): `getattr(df, "columns", []) or []` memicu
        # ValueError 'truth value of Index is ambiguous' saat df non-None
        # (Index pandas tak bisa di-truthify oleh `or`) — dulu tertelan
        # suppress(Exception) pemanggil → panel ringkasan tak pernah
        # terisi. Kini eksplisit per-kasus.
        _cols = list(df.columns) if df is not None else []
        try:
            n_rows = fmt_int_id(len(df)) if df is not None else "0"
        except TypeError:
            n_rows = "0"
        n_resto = (fmt_int_id(df["NAMA RESTO"].nunique())
                   if df is not None and "NAMA RESTO" in _cols else "—")
        n_barang = (fmt_int_id(df["Nama Barang"].nunique())
                    if df is not None and "Nama Barang" in _cols else "—")
        _preset = bool(getattr(self._shared_h, "preset_locked", False))
        _h_badge = (f"{self._shared_h.h} (preset — terkunci)" if _preset
                    else f"{self._shared_h.h} (auto)")
        with contextlib.suppress(tk.TclError):
            self._rk_stats_var.set(
                f"Data: {n_rows} baris · {n_resto} resto · {n_barang} "
                f"barang · Tanggal H aktif: {_h_badge}")
        kpi = ((self.audit_result or {}).get("kpi") or {})
        try:
            _fu_n = len(self.followup_store)
        except TypeError:
            _fu_n = 0
        with contextlib.suppress(tk.TclError):
            self._rk_kpi_var.set(
                "Audit: OK " + fmt_int_id(kpi.get("ok", 0) or 0)
                + " · CUT-OFF " + fmt_int_id(kpi.get("cutoff", 0) or 0)
                + " · DEVIASI MURNI "
                + fmt_int_id(kpi.get("deviasi_murni", 0) or 0)
                + " · COM minus " + fmt_int_id(kpi.get("com_minus", 0) or 0)
                + f" · Follow Up aktif {_fu_n}")
        self._refresh_ringkasan_cek()

    def _refresh_ringkasan_cek(self):
        """v3.11.56 — U3: baris distribusi label CEK (GR) dari pivot
        TER-CACHE deviasi_gr_view — pivot dihitung LAZY (saat tab 📦
        dibuka); dipanggil ulang tiap user kembali ke tab 🚀 Proses
        (_on_tab_changed) supaya angka menyusul tanpa compute paksa."""
        var = getattr(self, "_rk_cek_var", None)
        if var is None:
            return
        pivot = getattr(getattr(self, "deviasi_gr_view", None),
                        "_cached_pivot", None)
        if (pivot is None or getattr(pivot, "empty", True)
                or "CEK" not in getattr(pivot, "columns", [])):
            with contextlib.suppress(tk.TclError):
                var.set("Distribusi CEK: angka tersedia setelah tab 📦 "
                        "Deviasi GR dibuka (pivot dihitung lazy) — "
                        "kembali ke tab ini untuk memuatnya.")
            return
        try:
            s = pivot["CEK"].astype(str).str.strip()
            s = s.map(lambda t: t.split(" · ")[0])
            vc = s[s != ""].value_counts()
            if vc.empty:
                var.set("Distribusi CEK (GR): tidak ada baris ber-label.")
                return
            top = " · ".join(f"{k} {fmt_int_id(v)}"
                             for k, v in vc.head(9).items())
            var.set("Distribusi CEK (GR, " + fmt_int_id(int(vc.sum()))
                    + " baris ber-label): " + top)
        except Exception as exc:  # noqa: BLE001 — panel ringkasan saja
            with contextlib.suppress(tk.TclError):
                var.set(f"Distribusi CEK: gagal dihitung ({exc})")

    def _clear_log(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state="disabled")
        self._log_line_count = 0

    def _copy_log(self):
        """v3.9.33 — AUDIT FIX (48-f MEDIUM): salin SELURUH isi konsol log ke
        clipboard (traceback pipeline jadi bisa dibagikan) + feedback singkat
        di baris status kartu Kontrol Pipeline.

        v3.9.46 — audit 66 temuan #3: feedback TERSALIN tidak lagi bisa
        mengembalikan status pipeline BASI. Dulu: `prev` disimpan → flash
        2,5 dtk → timer memulihkan `prev` APA PUN YANG TERJADI — dua lubang:
        (a) pipeline SELESAI di tengah flash menimpa status_var dengan
        "Status: SELESAI." → timer lalu memulihkan "menjalankan pipeline…"
        (status LIE); (b) copy kedua <2,5 dtk menyimpan TEKS FLASH sebagai
        prev → timer memulihkan notifikasi, bukan status. Kini:
        (a) snapshot prev hanya diambil dari kondisi STABIL (flash lain
            belum aktif);
        (b) saat timer menyala, bila status_var sudah DIGANTI pihak lain
            (pipeline done/error/stop), status TERBARU yang menang —
            restore dilewati (lihat _log_flash_restore)."""
        try:
            content = self.log_text.get("1.0", "end-1c")
        except tk.TclError:
            return
        if not content.strip():
            messagebox.showinfo("Salin Log", "Log masih kosong.",
                                parent=self.root)
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(content)
        n_baris = len(content.splitlines())
        if not getattr(self, "_log_flash_active", False):
            # snapshot hanya dari kondisi stabil — bukan dari teks flash
            # (copy ke-2 dlm rentang flash mempertahankan prev PERTAMA)
            self._log_flash_prev = self.status_var.get()
        self._log_flash_active = True
        self.status_var.set(
            f"Log TERSALIN ke clipboard ({fmt_int_id(n_baris)} baris).")
        if getattr(self, "_log_flash_after", None):
            with contextlib.suppress(Exception):
                self.root.after_cancel(self._log_flash_after)

        self._log_flash_after = self.root.after(
            2500, self._log_flash_restore)

    def _log_flash_restore(self):
        """v3.9.46 — pemulihan status pasca-flash "Log TERSALIN".

        Status pipeline yang LEBIH BARU selalu menang: bila status_var
        sudah berubah sejak flash (pipeline selesai/error/stop di tengah
        2,5 dtk), pemulihan prev DILEWATI — hanya teks flash yang masih
        utuh yang diganti kembali ke prev."""
        self._log_flash_active = False
        self._log_flash_after = None
        if not self.root.winfo_exists():
            return
        cur = self.status_var.get()
        if cur.startswith("Log TERSALIN"):
            self.status_var.set(getattr(self, "_log_flash_prev", ""))

    # =====================================================================
    # LOG QUEUE (freeze fix dipertahankan)
    # =====================================================================
    def _append_log_batched(self, text: str):
        """Append batch text ke konsol log dengan truncation otomatis."""
        if not text:
            return
        self.log_text.configure(state="normal")
        self.log_text.insert(tk.END, text)

        new_lines = text.count("\n")
        self._log_line_count += new_lines

        if self._log_line_count > MAX_LOG_LINES:
            # v3.9.33 — AUDIT FIX (48-f LOW): baris awal dibuang TANPA jejak —
            # user tidak tahu lognya terpangkas. Sisipkan SATU baris marker
            # di puncak supaya jelas (+1 ke hitungan baris).
            self.log_text.delete("1.0", "1001.0")
            self._log_line_count -= 1000
            self.log_text.insert("1.0",
                                 f"(log dipangkas — {fmt_int_id(1000)} "
                                 "baris awal dibuang)\n")
            self._log_line_count += 1

        self.log_text.see(tk.END)
        self.log_text.configure(state="disabled")

    def _poll_log_queue(self):
        """Batch log writes — ambil semua chunks dari queue (dengan cap).

        v3.9.42 — audit 61-c/61-d (F4 P3): reschedule dipindah ke
        `finally` — dulu `self.after(...)` adalah statement terakhir,
        exception di tengah badan (mis. Text widget log mati → TclError
        di _append_log_batched) mematikan polling log PERMANEN senyap:
        log berhenti mengalir tanpa jejak. Guard winfo_exists mencegah
        jadwal baru saat root sudah mati (tidak dobel-reschedule)."""
        try:
            chunks = []
            total_chars = 0
            chunk_count = 0
            try:
                while chunk_count < MAX_CHUNKS_PER_POLL \
                        and total_chars < MAX_CHARS_PER_POLL:
                    chunk = self.log_queue.get_nowait()
                    chunks.append(chunk)
                    total_chars += len(chunk)
                    chunk_count += 1
            except queue.Empty:
                pass

            if chunks:
                text = "".join(chunks)
                # FIX D-04: reader me-log "[WARNING] Skip file ..." ke stdout
                # (helpers.py) — dihitung di sini (jalur log = satu-satunya
                # tempat lewat) TANPA mengubah kontrak pipeline.
                n = text.count("[WARNING] Skip file")
                if n:
                    self._skipped_files += n
                # v3.9.69 — P1.2 (audit eksternal ke-2): peringatan FORMAT
                # pipeline ([fn_XXXX] WARNING · combine_folder · 4217 ·
                # Append1 · Harga 41.09) kini ikut dihitung → status akhir
                # "SELESAI DENGAN PERINGATAN" (dulu hanya Skip file yang
                # dihitung — skema rusak lenyap di balik status HIJAU).
                m = len(_PIPELINE_WARN_RE.findall(text))
                if m:
                    self._schema_warnings += m
                self._append_log_batched(text)
        finally:
            # pola suppress repo — widget mati (TclError) diabaikan; TIDAK
            # dobel-reschedule (poll tunggal, satu jadwal per invokasi).
            with contextlib.suppress(Exception):
                if self.root.winfo_exists():
                    self.root.after(LOG_POLL_INTERVAL_MS,
                                    self._poll_log_queue)

    # =====================================================================
    # PIPELINE CONTROL
    # =====================================================================
    def _start_pipeline(self, refresh_files=False):
        """Jalankan pipeline. refresh_files (v3.9.37):
        - False  → run normal (cache bacaan tetap dipakai utk file yang
          tak berubah — hasil identik, lebih cepat);
        - None   → REFRESH SEMUA (cache bacaan dikosongkan dulu oleh
          _refresh_sources — semua file dibaca ulang);
        - list   → REFRESH TERPILIH (entry cache file itu sudah
          diinvalidasi _refresh_sources — hanya file itu dibaca ulang;
          file lain disajikan cache: "gak harus refresh semua")."""
        if self.is_running:
            messagebox.showinfo(
                "Sedang Berjalan",
                "Pipeline sedang berjalan. Tunggu hingga selesai atau klik Stop.",
                parent=self.root)
            return

        if not CONFIG_PATH.exists():
            messagebox.showerror(
                "Config Tidak Ada",
                f"config.json tidak ditemukan:\n{CONFIG_PATH}", parent=self.root)
            return

        # FIX A-01 (audit 2-a): guard kedua — bila worker LAMA masih hidup
        # (baru di-Stop, belum sampai checkpoint), JANGAN jalankan thread
        # kedua: stop_event.clear() akan membatalkan Stop-nya & dua
        # pipeline berjalan paralel (log tercampur, data last-writer-wins).
        worker = getattr(self, "worker_thread", None)
        if worker is not None and worker.is_alive():
            messagebox.showinfo(
                "Masih Menghentikan",
                "Pipeline sebelumnya masih berhenti di checkpoint.\n"
                "Tunggu sampai status berubah, lalu Mulai lagi.",
                parent=self.root)
            return

        # v3.11.57 — FLUSH kartu pra-pipeline SEBELUM run (setelah semua
        # guard: run pasti berjalan): commit nilai yang DIKETIK user tapi
        # belum ter-commit (ketik tanpa Enter → klik MULAI — FIX laporan
        # "kolom H aku isi 5 ... di tab deviasi tetap 25"). Tanpa flush,
        # teks di kartu bisa berbohong (menampilkan nilai yang TIDAK
        # dipakai run ini).
        self._flush_prepipeline_card()

        # FIX D-04: reset penghitung file yang di-skip reader
        self._skipped_files = 0
        # v3.9.69 — P1.2: reset penghitung peringatan skema pipeline
        # (status akhir mencerminkan run INI — pola FIX D-04).
        self._schema_warnings = 0
        # v3.9.37 — reset penghitung cache hit/miss per-file (log akhir
        # run mencerminkan run INI — file dibaca ulang vs disajikan cache)
        read_cache_reset_counters()

        # v3.9.33 — AUDIT FIX (48-f HIGH-#6): PRE-FLIGHT folder data SEBELUM
        # pipeline — dulu folder hilang / RootPath salah → pipeline berjalan
        # dan berakhir "SELESAI" HIJAU + tabel kosong SENYAP tanpa pesan aksi.
        # Kini kegagalan di-surface AWAL (log + dialog + status amber) lalu
        # run tetap lanjut (perilaku degrade yang sama, kini terlihat).
        # Kontrak: src/pipeline/helpers.preflight_folders(cfg) —
        # missing [(key, full_path)] folder Folders yang tidak ada;
        # counts [(key, n_file_excel)] per folder (folder hilang → 0).
        # v3.9.72 — FIX 7 (audit UX 2-c / perf): scan preflight dipindah ke
        # THREAD WORKER (_preflight_from_worker) — glob+stat 15 folder di
        # MAIN thread membekukan klik→feedback (RootPath network share =
        # multi-detik). Hasil di-marshal balik via after(0) persis dgn UX
        # lama (log + dialog + status amber + self._pre_missing utk status
        # akhir). Reset dulu supaya run INI bersih sebelum hasil scan balik
        # (antrean after FIFO: hasil preflight SELALU sebelum _on_pipeline
        # _done — preflight dijalankan pertama di kepala worker).
        self._pre_missing = []

        is_refresh = refresh_files is not False
        if not is_refresh:
            # v3.9.59 — FIX 2a-11: pindah tab programatik + fokus ikut
            # pindah (dulu fokus menempel di tombol MULAI PROSES).
            self._go_to_proses_tab()
        # v3.9.37 — refresh mode: TETAP di tab aktif (data diperbarui
        # in-place; tab lain menyusul via lazy refresh saat dipilih —
        # "gak harus refresh semua" juga soal gangguan view).
        self.is_running = True
        # v3.11.10 — FIX (audit 3-d #14 / probe3): token generasi run —
        # dinaikkan SETIAP run start (setelah semua guard lolos). Worker
        # membaca nilai ini saat mulai & menempelkannya di callback
        # after(0) yang dijadwalkannya; callback generasi LAMA no-op di
        # _on_pipeline_done/_show_preflight_result/_tick_elapsed (race
        # F5: keypress sudah antre saat worker lama mati → run baru mulai
        # → done-handler basi tetap menembak dan membunuh state run baru:
        # is_running=False, ⏹ disabled, elapsed mati, stop_event tak
        # pernah diset → run baru tak bisa dihentikan).
        self._run_generation = getattr(self, "_run_generation", 0) + 1
        self.stop_event.clear()
        self.btn_mulai.set_enabled(False)
        self.btn_stop.set_enabled(True)
        # FIX A-02: set_enabled (visual dim) — bukan configure(state) polos
        self.btn_export.set_enabled(False)
        self.btn_export_tb.set_enabled(False)
        if is_refresh:
            n_sel = 0 if refresh_files is None else len(refresh_files)
            label = ("SEMUA file sumber" if refresh_files is None
                     else f"{fmt_int_id(n_sel)} file sumber terpilih")
            self.status_var.set(f"Status: menyegarkan {label}…")
            self.statusbar.set_status(
                f"Refresh — {label} (file lain dari cache bacaan)…",
                C_ORANGE)
        else:
            self.status_var.set("Status: menjalankan pipeline…")
            self.statusbar.set_status(*_ST_RUN)
        self.status_spinner.start()
        # v3.9.72 — FIX 7: blok status AMBER "folder tidak ditemukan" kini
        # dipasang oleh _show_preflight_result (hasil scan dari worker,
        # sesaat setelah baris ini) — bukan sinkron di sini (lihat
        # _preflight_from_worker).
        self.kpi_status.set_value(
            "MENYEGARKAN…" if is_refresh else "MENJALANKAN",
            "file sumber diproses ulang…" if is_refresh
            else "pipeline sedang diproses…", C_ORANGE)
        self.progress.start(12)
        self._run_start_time = time.time()
        self._tick_elapsed()

        self._append_log_batched("\n" + "=" * 60 + "\n")
        # v3.11.46 — identitas build di baris pertama log tiap run: log
        # yang di-copy user langsung terlihat versinya (kasus "masih build
        # lama padahal sudah download ulang" tak perlu ditebak lagi —
        # judul window/statusbar ternyata kurang terlihat saat lapor bug).
        self._append_log_batched(f"  BUILD v{APP_VERSION}\n")
        if is_refresh:
            n_sel = 0 if refresh_files is None else len(refresh_files)
            self._append_log_batched(
                " REFRESH FILE SUMBER — "
                f"{'SEMUA' if refresh_files is None else fmt_int_id(n_sel)} "
                "file dibaca ulang dari disk;\n"
                "  file lain memakai bacaan cache (tak berubah — "
                "mtime/ukuran identik).\n")
        else:
            self._append_log_batched("  Memulai pipeline…\n")

        # v3.9.37 — flag refresh diteruskan ke _on_pipeline_done (tetap di
        # tab aktif saat selesai; log penutup beda).
        self._refresh_flag = refresh_files
        self.worker_thread = threading.Thread(
            target=self._run_pipeline_worker, daemon=True)
        self.worker_thread.start()

    def _tick_elapsed(self, _generation: int | None = None):
        """Update KPI waktu berjalan tiap detik selama pipeline aktif.
        v3.11.10 — FIX (audit 3-d #14 / probe3): guard generasi — tick
        yang dijadwalkan run LAMA (run baru sudah mulai lewat celah F5)
        berhenti tanpa menjadwalkan ulang dirinya (dulu rantai timer lama
        hidup berdampingan / dibunuh stale-done run baru)."""
        _gen = (_generation if _generation is not None
                else getattr(self, "_run_generation", 0))
        if (self._run_start_time is None
                or _gen != getattr(self, "_run_generation", 0)):
            return
        elapsed = time.time() - self._run_start_time
        if elapsed < 60:
            txt = f"{elapsed:.0f} dtk"
        else:
            txt = f"{int(elapsed // 60)} mnt {elapsed % 60:.0f} dtk"
        self.kpi_elapsed.set_value(txt)
        self._elapsed_after_id = self.root.after(
            1000, lambda: self._tick_elapsed(_gen))

    def _stop_elapsed(self):
        if self._elapsed_after_id:
            try:
                self.root.after_cancel(self._elapsed_after_id)
            except Exception:
                pass
            self._elapsed_after_id = None

    def _schedule_to_main(self, fn):
        """v3.9.33 — AUDIT FIX (48-c LOW): root.after() dari thread worker
        saat window sudah DITUTUP melempar TclError; jalur except lama
        memanggil after() LAGI → TclError tak tertangkap di thread daemon.
        Kini: root sudah mati → menyerah senyap (proses ikut mati bersama
        main thread — worker memang daemon)."""
        try:
            self.root.after(0, fn)
        except tk.TclError:
            pass

    def _run_pipeline_worker(self):
        """Worker thread: jalankan run_pipeline, tangkap error.

        v3.3 BUG FIX: dulu `except X as e:` + lambda tertunda → Python
        menghapus binding `e` di akhir blok except → NameError saat
        callback berjalan (error pipeline tidak pernah sampai ke UI).
        Kini error ditangkap ke tuple lokal dulu, lambda bebas closure.

        v3.9 CRASH FIX: GC dimatikan selama thread pipeline hidup — GC di
        thread worker bisa mem-finalisasi tk.Variable sisa popup yang
        sudah ditutup (destructor memanggil Tcl dari thread bukan-main →
        segfault CPython 3.12+Tk). Dilepas di _on_pipeline_done (main
        thread) setelah thread dipastikan mati.

        v3.9.72 — FIX 2 (lazy import) + FIX 7 (preflight off-main-thread):
        (a) _ensure_pipeline_symbols() dipanggil SEBELUM blok try — nama
            global PipelineStopped HARUS terikat sebelum except-clause
            dievaluasi; alias lokal _PS dipakai di except supaya tetap
            aman bila import modul gagal (dibungkus try sendiri →
            _on_pipeline_done jalur ERROR, bukan crash senyap thread).
        (b) preflight folder diskscan DI SINI (kepala worker) — lihat
            _preflight_from_worker; log/dialog/status di-marshal ke main
            thread (worker TIDAK pernah menyentuh widget — kontrak 48-c).
        """
        gc_shield_acquire()
        # v3.9.37 — flag refresh (False/None/list) dibaca saat SELESAI:
        # worker tak membaca state app lain saat berjalan (pola lama).
        _rf = getattr(self, "_refresh_flag", False)
        # v3.11.10 — FIX (audit 3-d #14 / probe3): generasi run CAPTURED di
        # sini (kepala worker — saat ini tak ada run baru yang bisa mulai:
        # guard-2 _start_pipeline menolak selama thread ini hidup) dan
        # ditempelkan di SEMUA callback after(0) yang dijadwalkan worker;
        # _on_pipeline_done/_show_preflight_result menolak generasi basi.
        # (Worker yang dipanggil langsung tanpa _start_pipeline — jalur
        # test §6a-06 — membaca nilai apa adanya: generasi cocok, tetap
        # jalan; kontrak lama utuh.)
        _gen = getattr(self, "_run_generation", 0)
        # v3.9.72 — FIX 2: import pipeline lazy; kegagalan import (instal
        # rusak) → jalur ERROR _on_pipeline_done (dialog + log + state
        # reset di main thread) — dulu import seperti ini terjadi di
        # import-time app (crash.log sebelum UI sempat tampil).
        try:
            _PS = _ensure_pipeline_symbols()
        except Exception as _imp_exc:
            import traceback as _tb_imp
            _err = (_imp_exc, _tb_imp.format_exc())
            self._schedule_to_main(lambda: self._on_pipeline_done(
                None, None, None, None, _err, _rf, _gen))
            return
        # v3.9.72 — FIX 7: preflight folder di worker thread (beku-main-
        # thread fix). FIFO after(): hasilnya selalu sampai SEBELUM
        # _on_pipeline_done run ini.
        self._preflight_from_worker(_gen)
        try:
            append1_df, rincian_po_df, in_detail_df, audit_result = run_pipeline(
                verbose=True, stop_event=self.stop_event)
            self._schedule_to_main(lambda: self._on_pipeline_done(
                append1_df, rincian_po_df, in_detail_df, audit_result, None,
                _rf, _gen))
        except _PS as exc:   # PipelineStopped — alias lokal (lazy-safe)
            err = (exc, None)
            self._schedule_to_main(lambda: self._on_pipeline_done(
                None, None, None, None, err, _rf, _gen))
        except Exception as exc:
            import traceback
            err = (exc, traceback.format_exc())
            self._schedule_to_main(lambda: self._on_pipeline_done(
                None, None, None, None, err, _rf, _gen))
        except BaseException as exc:
            # FIX 6a-06: BaseException (SystemExit/KeyboardInterrupt dari
            # kedalaman pipeline) dulu LOLOS kedua handler di atas →
            # _on_pipeline_done tak pernah terjadwal: is_running menempel
            # True (MULAI/⏹ mati seumur sesi), spinner/elapsed jalan terus,
            # dan gc_shield_acquire() tak pernah dilepas (gc.disable()
            # seumur sesi — pola B-20 yang sudah difix di widgets.run_async
            # tapi tidak di worker app). Kini: jadwalkan penyelesaian ERROR
            # (melepas shield GC + reset state + log di MAIN thread) LALU
            # re-raise supaya exception tetap propagasi (KeyboardInterrupt
            # tidak ditelan).
            import traceback
            err = (exc, traceback.format_exc())
            self._schedule_to_main(lambda: self._on_pipeline_done(
                None, None, None, None, err, _rf, _gen))
            raise

    def _preflight_from_worker(self, _generation: int | None = None):
        """v3.9.72 — FIX 7 (audit UX 2-c): PRE-FLIGHT folder data di
        WORKER THREAD (dulu sinkron di _start_pipeline main thread:
        glob+stat 15 folder membekukan UI saat klik MULAI — RootPath di
        network share = multi-detik).

        Bagian worker: pure disk I/O + susun baris log. SEMUA sisi UI
        (log console, dialog peringatan, status amber, self._pre_missing)
        di-marshal ke main thread lewat _schedule_to_main (kontrak 48-c:
        worker tidak pernah menyentuh widget). Kontrak hasil IDENTIK
        jalur lama: missing=[(key,path)], counts=[(key,n)] — folder
        hilang tetap LANJUT run (degrade terlihat, v3.9.33 48-f)."""
        log_lines: list = []
        missing: list = []
        try:
            from src.config import Config
            from src.pipeline.helpers import preflight_folders
            missing, counts = preflight_folders(Config(str(CONFIG_PATH)))
            for key, n in counts:
                log_lines.append(f"  Pre-flight {key}: "
                                 f"{fmt_int_id(n)} file excel\n")
        except ImportError:
            # helper belum tersedia saat runtime → skip pre-flight graceful
            missing = []
        except Exception as exc:  # defensive: config rusak — jangan blokir run
            missing = []
            log_lines.append(
                f"\n[PERINGATAN] Pre-flight folder dilewati: {exc}\n")
        self._schedule_to_main(lambda: self._show_preflight_result(
            missing, log_lines, _generation))

    def _show_preflight_result(self, missing: list, log_lines: list,
                               _generation: int | None = None):
        """v3.9.72 — FIX 7: sisi MAIN-THREAD hasil preflight (dipanggil
        via after(0) dari worker). MEREPLIKASI UX jalur lama persis:
        baris 'Pre-flight <key>: N file excel' → log; folder hilang →
        log + dialog peringatan + statusbar AMBER (bila pipeline masih
        berjalan) + self._pre_missing (dipakai status akhir jujur
        v3.9.46 — 'SELESAI DENGAN PERINGATAN').
        v3.11.10 — FIX (audit 3-d #14 / probe3): guard generasi — hasil
        preflight run LAMA (run baru sudah mulai lewat celah F5) tidak
        lagi menimpa _pre_missing/dialog/status run baru."""
        # v3.11.10 — FIX (audit 3-d #14): generasi basi → buang hasil
        # (informasional; tanpa side-effect pada state run baru).
        if (_generation is not None
                and _generation != getattr(self, "_run_generation", 0)):
            return
        try:
            for _ln in log_lines:
                self._append_log_batched(_ln)
            if missing:
                daftar = "\n".join(f"  • {key} → {path}"
                                   for key, path in missing)
                self._append_log_batched(
                    "\n[PERINGATAN] Folder data TIDAK DITEMUKAN —\n"
                    + daftar +
                    "\n  Pipeline tetap dijalankan (data jadi parsial/kosong).\n")
                messagebox.showwarning(
                    "Folder data tidak ditemukan",
                    "Folder data berikut TIDAK DITEMUKAN:\n\n" + daftar +
                    "\n\nPipeline tetap dijalankan (data bisa parsial/kosong).\n"
                    # v3.9.59 — FIX 2a-04: tab yang dimaksud adalah '
                    # Config' (dulu 'Pengaturan' — tab itu tidak pernah
                    # tampil, panduan jadi dead-end).
                    "Perbaiki RootPath / Folders di tab Config.",
                    parent=self.root)
                # v3.9.33 — status AMBER selama run: kegagalan folder jangan
                # tertutup status "berjalan" polos (48-f: kegagalan senyap).
                # (dipasang di sini — bukan di _start_pipeline — karena hasil
                # scan kini datang asinkron dari worker.)
                if self.is_running:
                    self.statusbar.set_status(
                        "Pipeline berjalan… ⚠ folder data tidak ditemukan "
                        "— lihat log", C_AMBER)
            # v3.9.46 — audit 66 temuan #1: preflight DIINGAT sampai run
            # usai (dibaca _on_pipeline_done utk status akhir jujur).
            self._pre_missing = list(missing)
        except Exception:
            # defensive: jangan pernah biarkan hasil preflight mematikan
            # run yang sedang berjalan (informasional, bukan gating).
            pass

    def _sync_export_buttons(self) -> None:
        """FIX 6a-01 — sinkronkan tombol 💾 Export (toolbar + tab Proses)
        ke ketersediaan data AKTUAL app (kriteria sama dgn guard
        _export_excel: 4 dataset non-kosong).

        Dipanggil di SEMUA jalur keluar _on_pipeline_done (sukses / ERROR /
        STOP) + selesai/gagal export. Dulu hanya jalur SUKSES yang
        meng-enable: run yang gagal/di-STOP padahal data run LAMA masih
        tampil meninggalkan tombol mati selamanya — user dipaksa re-run
        pipeline penuh hanya untuk men-export data lama yang masih valid.
        (Di jalur ERROR/STOP data run lama sengaja DIPERTAHANKAN — self.
        append1_df dkk. tidak ditimpa; tombol mengikuti data itu.)
        v3.10.1 — FIX P3 (bug hunt 1-c): kriteria kini PERSIS guard
        _export_excel (4 dataset + .empty — dulu hanya append1/rincian
        PO is-not-None: data audit/IN-saja membuat tombol mati padahal
        export jalan)."""
        def _ada_baris(df):
            return df is not None and not df.empty

        _audit_df = (self.audit_result.get("df")
                     if self.audit_result else None)
        has_data = (_ada_baris(self.append1_df)
                    or _ada_baris(self.rincian_po_df)
                    or _ada_baris(self.in_detail_df)
                    or _ada_baris(_audit_df))
        # v3.11.10 — FIX (audit 3-d #15 / probe13): tombol tetap DISABLED
        # selama export masih berjalan — jalur ini dipanggil
        # _on_pipeline_done yang TIDAK tahu export lama masih in-flight
        # (dulu 💾 hidup kembali di tengah export → export kedua ke path
        # sama = dua penulis file tmp sama → 'Export Gagal' palsu +
        # data export kedua hilang).
        _exporting = bool(getattr(self, "_export_busy", False))
        self.btn_export.set_enabled(has_data and not _exporting)
        self.btn_export_tb.set_enabled(has_data and not _exporting)

    def _on_pipeline_done(self, append1_df, rincian_po_df, in_detail_df,
                          audit_result, error, refresh_files=False,
                          _generation: int | None = None):
        """Dijadwalkan ke main thread via after().

        v3.9.37 — refresh_files: False = run normal; None = refresh semua;
        list = refresh terpilih → penutup TIDAK melompat ke tab 📊 Pivot
        (tetap di tab aktif; view aktif refresh in-place oleh load_data,
        tab lain menyusul via lazy refresh).
        v3.11.10 — FIX (audit 3-d #14 / probe3): _generation = token run
        yang menjadwalkan callback ini (ditempel worker). Bila run BARU
        sudah dimulai (F5 masuk di celah worker-mati → after(0) basi
        menembak), callback generasi lama NO-OP — dulu ia membunuh state
        run baru (is_running=False, ⏹ disabled, elapsed timer dibatalkan,
        stop_event tak pernah diset → run baru tak bisa dihentikan).
        Pemanggilan LANGSUNG tanpa _generation (jalur test) tetap jalan
        penuh — kontrak lama utuh."""
        # v3.11.10 — FIX (audit 3-d #14): stale-done guard — generasi tak
        # cocok → jangan sentuh state run baru; TAPI shield GC run lama
        # tetap harus dilepas (depth-counted — kalau tidak, gc.disable()
        # menempel seumur sesi). self.worker_thread kini milik run baru
        # (masih hidup) → dipakai sebagai target tunggu (konservatif:
        # depth hanya berkurang setelah semua thread shielded mati).
        if (_generation is not None
                and _generation != getattr(self, "_run_generation", 0)):
            gc_shield_release(getattr(self, "worker_thread", None),
                              retry_widget=self.root)
            return
        # v3.9: lepas GC shield SEBELUM UI work berat — bila thread pipeline
        # belum benar-benar mati, retry 15ms sampai mati (lihat widgets.py)
        gc_shield_release(self.worker_thread, retry_widget=self.root)
        self.progress.stop()
        self.status_spinner.stop()
        self._stop_elapsed()
        self.is_running = False
        self.btn_mulai.set_enabled(True)
        self.btn_stop.set_enabled(False)

        # v3.14.1 — FIX S-18: snapshot waktu MULAI run ini SEBELUM di-nol-
        # kan (dipakai jalur sukses di bawah sebagai basis flag "berubah"
        # 🔄 Refresh — lihat _open_refresh_dialog).
        _run_started_at = self._run_start_time
        # Final elapsed
        if self._run_start_time is not None:
            elapsed = time.time() - self._run_start_time
            self.kpi_elapsed.set_value(f"{elapsed:.1f} dtk", "total waktu proses")
            self._run_start_time = None

        if error is not None:
            exc, tb = error
            # v3.9.72 — FIX 2 (lazy import): PipelineStopped global diikat
            # oleh worker; jalur test memanggil _on_pipeline_done LANGSUNG
            # dgn instance src.main.PipelineStopped (_PS68) tanpa worker →
            # binding lazy di sini (src.main biasanya sudah ada di
            # sys.modules saat itu — murah). isinstance(None) mustahil:
            # bila import gagal, _PS tetap None → dianggap error biasa.
            _PS = PipelineStopped
            if _PS is None:
                with contextlib.suppress(Exception):
                    _PS = _ensure_pipeline_symbols()
            if _PS is not None and isinstance(exc, _PS):
                self.status_var.set("Status: DIHENTIKAN oleh user.")
                self.statusbar.set_status(*_ST_STOP)
                self.kpi_status.set_value("DIHENTIKAN", "oleh user", C_AMBER)
                self._append_log_batched(f"\n[STOP] {exc}\n")
                # FIX 6a-01: jalur STOP juga sinkron tombol export (data
                # run lama masih tampil & masih bisa di-export)
                self._sync_export_buttons()
                return
            self.status_var.set("Status: ERROR.")
            self.statusbar.set_status(*_ST_ERR)
            self.kpi_status.set_value("ERROR", "lihat log untuk detail", C_RED)
            self._append_log_batched("\n[ERROR] Pipeline gagal:\n")
            self._append_log_batched(str(exc) + "\n")
            if tb:
                self._append_log_batched("\n" + tb + "\n")
            messagebox.showerror(
                "Pipeline Gagal",
                f"Terjadi error:\n{exc}\n\nLihat log di tab Proses untuk detail.",
                parent=self.root)
            # FIX 6a-01: jalur ERROR juga sinkron tombol export (data run
            # lama masih tampil & masih bisa di-export)
            self._sync_export_buttons()
            return

        # Sukses — simpan + muat data ke semua view
        # (defensive: caller test boleh pass None — anggap kosong)
        if append1_df is None:
            append1_df = pd.DataFrame()
        if rincian_po_df is None:
            rincian_po_df = pd.DataFrame()
        if in_detail_df is None:
            in_detail_df = pd.DataFrame()
        self.append1_df = append1_df
        self.rincian_po_df = rincian_po_df
        self.in_detail_df = in_detail_df
        # v3.11.8 — daftar barang 42.17 bersaldo + kategori sumbernya
        # (folder '6. 42.17' — audit_result['kategori_4217_df']) utk
        # section Identifikasi Kategori Manual; HARUS tersimpan SEBELUM
        # refresh card di bawah.
        self.kategori_4217_df = ((audit_result or {}).get("kategori_4217_df")
                                 if audit_result else None)
        # v3.11.28 — set nama barang deviasi weekly (kolom "Di Deviasi
        # Weekly" — SEBELUM refresh card di bawah).
        self.rekap_barangs = set(
            (audit_result or {}).get("rekap_barangs") or [])
        # v3.11.7 — refresh daftar barang tanpa kategori (tab ⚙️ Config —
        # fitur pelengkap: kegagalan refresh tak boleh menjatuhkan run,
        # pola _load_view). v3.11.8 — daftar bersumber 42.17.
        with contextlib.suppress(Exception):
            self._refresh_kategori_manual_card()
        self.audit_result = audit_result
        audit_df = audit_result.get("df") if audit_result else None
        # v3.14.1 — FIX S-15: kpi bisa None (audit_result test/parsial tanpa
        # key "kpi") — dulu dipakai LANGSUNG `audit_kpi['ok']` di bawah
        # (TypeError 'NoneType' not subscriptable). Pola _update_ringkasan
        # (:5539) + in_selisih_view (:1272): normalisasi `or {}` + .get
        # default 0 — baris jumlah tetap tampil, nilai KPI jujur 0.
        audit_kpi = ((audit_result.get("kpi") or {})
                     if audit_result else {})
        audit_n = len(audit_df) if audit_df is not None else 0
        # v3.9.59 — FIX 2f-17: waktu selesai dicatat di AWAL jalur sukses
        # (data pipeline sudah balik; loading view menyusul) supaya SEMUA
        # status SELESAI di bawah bisa menyebut umur data (' · Data:
        # dd-mm HH:MM') — dulu timestamp ini hanya hidup di dialog 🔄
        # Refresh, statusbar tak pernah menyebut kesegaran data.
        self._last_run_finished_at = time.time()
        # v3.14.1 — FIX S-18: catat juga waktu MULAI run sukses ini —
        # basis flag "● berubah" dialog 🔄 Refresh (lihat _run_started_at
        # di atas + _open_refresh_dialog). None (pemanggil test langsung
        # tanpa _start_pipeline) → fallback waktu selesai di dialog.
        self._last_run_started_at = _run_started_at
        self.status_var.set("Status: SELESAI.")
        # FIX 6a-05: fmt_int_id + "baris" — dulu grouping EN "215,950
        # rows" di status bar & KPI padahal log/tabel/chip pakai 215.950
        # (campuran lokal satu layar) + "1 rows" (plural EN salah).
        self.statusbar.set_status(
            f"SELESAI — Append1: {fmt_int_id(len(append1_df))} baris · "
            f"Rincian PO: {fmt_int_id(len(rincian_po_df))} baris · "
            f"IN detail: {fmt_int_id(len(in_detail_df))} baris · "
            f"Audit: {fmt_int_id(audit_n)} baris{self._data_time_suffix()}",
            C_GREEN)
        self.kpi_status.set_value("SELESAI", "data siap dianalisis", C_GREEN)
        # v3.9.46 — audit 66 temuan #1: status hijau di atas adalah
        # PROVISORI — status AKHIR jujur ditetapkan SETELAH semua view
        # dimuat (lihat blok "STATUS AKHIR JUJUR" di bawah): kegagalan
        # view / folder hilang / file ter-skip tidak boleh berakhir
        # tampil sebagai sukses penuh. Ditulis dua fase agar chip KPI
        # & log tidak menunggu render view (lambat di data besar).
        self.kpi_append.set_value(fmt_int_id(len(append1_df)),
                                  "baris siap di tab Pivot Table")
        self.kpi_rincian.set_value(fmt_int_id(len(rincian_po_df)),
                                   "baris siap di tab Rincian PO")
        # FIX 6a-05: log penutup ikut fmt_int_id + "baris"
        self._append_log_batched(
            f"\n  Append1: {fmt_int_id(len(append1_df))} baris\n")
        self._append_log_batched(
            f"  Rincian PO: {fmt_int_id(len(rincian_po_df))} baris\n")
        if audit_df is not None and audit_n:
            # FIX C-03: log audit ikut format Indonesia (1.234.567) —
            # konsisten dgn formatter tabel & KPI chips.
            # FIX 6a-05: "rows" → "baris" (plural EN di teks Indonesia).
            self._append_log_batched(
                f"  Audit Rekonsiliasi: {fmt_int_id(audit_n)} baris · "
                f"OK {fmt_int_id(audit_kpi.get('ok', 0))} · "
                f"Cut-off {fmt_int_id(audit_kpi.get('cutoff', 0))} · "
                f"Valid {fmt_int_id(audit_kpi.get('omit', 0))} · "
                f"Deviasi Murni "
                f"{fmt_int_id(audit_kpi.get('deviasi_murni', 0))} · "
                f"Pending Cut-off "
                f"{fmt_int_id(audit_kpi.get('pending', 0))} · "
                f"Open Balance "
                f"{fmt_int_id(audit_kpi.get('open_bal', 0))} · "
                f"Perlu Review "
                f"{fmt_int_id(audit_kpi.get('review', 0))} · "
                f"Sisa Gantung "
                f"{fmt_int_id(audit_kpi.get('deviasi_qty', 0))}\n")
            # v3.9.30 — deviasi murni ber-PO 'Menunggu diproses'
            # (explainable — akan resolve saat PO diproses jadi RI)
            _n_po = audit_kpi.get("dev_murni_po", 0)
            if _n_po:
                self._append_log_batched(
                    f"  Deviasi Murni ber-PO Menunggu: "
                    f"{fmt_int_id(_n_po)} baris — explainable, sisanya "
                    f"perlu audit fisik\n")
        # v3.9.32 — harga 41.09 (mode Nominal siap?)
        _n_harga = len(audit_result.get("harga_map") or {}) \
            if audit_result else 0
        if _n_harga:
            self._append_log_batched(
                f"  Harga 41.09: {fmt_int_id(_n_harga)} barang — mode "
                f"Nominal (H) tab Laporan Deviasi siap\n")
        # v3.9.34 — peta harga 41.09 + peta rasio konversi (dari
        # audit_result pipeline) diteruskan ke SEMUA view nominal:
        # kolom Nominal Deviasi GR/PCS, kolom Nominal mode Komparasi,
        # mode 💰 Nominal (H), tab 🧮 Nominal Deviasi (Σ per resto).
        _hm = (audit_result.get("harga_map") if audit_result else None)
        _kv = (audit_result.get("konversi_map") if audit_result else None)
        # v3.11 — peta SALDO SISTEM 42.17 (folder '6. 42.17') → kolom
        # Sistem tab Deviasi GR/PCS (user: saldo sistem ambil dari file
        # 42.17 yang ditarik saat analisa; pasangan di luar peta →
        # fallback running-stock).
        _ssm = (audit_result.get("saldo_sistem_map")
                if audit_result else None) or {}
        # v3.9.42 — audit 61-c/61-d (F2 P2): jalur REFRESH (refresh_files
        # None/list — "gangguan minimal" janji v3.9.37) meneruskan
        # preserve=True ke view yang mendukungnya: filter ⧩/combo, posisi
        # scroll & seleksi baris DIPERTAHANKAN (validasi combo terhadap
        # values data baru ada di view masing-masing). Run normal
        # (refresh_files=False) tetap reset — perilaku lama.
        _keep_state = refresh_files is not False

        # Load data into views (v3.2: lazy — hanya tab aktif yang compute;
        # tab lain menunggu dipilih via <<NotebookTabChanged>>)
        # v3.9.33 — AUDIT FIX (48-c HIGH-2): ISOLASI ERROR PER-VIEW — dulu
        # 8 load_data berurutan TANPA try/except: satu view exception →
        # view sisanya data BASI + tombol Export tetap mati + log
        # "[SELESAI]" tak pernah tercetak (padahal status bar sudah hijau).
        # Kini tiap view punya try/except sendiri → error DIBISINGKAN ke
        # log dan sisanya tetap dimuat; jalur error pipeline (on_error)
        # tetap terpisah — tidak tertelan di sini.
        # v3.9.46 — audit 66 temuan #1: kegagalan view KINI DIKUMPULKAN
        # (failed_views) → status akhir "SELESAI PARSIAL" + view gagal
        # DITANDAI eksplisit di status_var-nya sendiri ("Data tampilan
        # belum diperbarui") supaya data lama tidak dipakai tanpa sadar.
        failed_views: list = []

        def _load_view(nama: str, fn, view=None) -> None:
            try:
                fn()
            except Exception as exc:  # view gagal ≠ pipeline gagal — lanjut
                failed_views.append(nama)
                self._append_log_batched(
                    f"\n[ERROR] Gagal memuat view {nama}: {exc}\n")
                if view is not None:
                    # TANDAI DI VIEW: yang tampil bukan data run ini
                    with contextlib.suppress(Exception):
                        view.status_var.set(
                            "⚠ Data tampilan BELUM DIPERBARUI — gagal "
                            "memuat run ini (lihat log tab Proses)")

        _load_view("Pivot Table",
                   lambda: self.pivot_view.load_data(append1_df),
                   self.pivot_view)
        # v3.9.23 (poin 6): detail dokumen IN ikut diteruskan ke tab
        # Deviasi GR & PCS — sumber CEK "RI Balancing" kolom utama
        # (bulan Nomor RI ≠ bulan Nomor PO, tanggal dok ≤ H).
        _load_view("Deviasi GR",
                   lambda: self.deviasi_gr_view.load_data(
                       append1_df, in_detail_df,
                       harga_map=_hm, konversi_map=_kv,
                       saldo_sistem_map=_ssm),
                   self.deviasi_gr_view)
        _load_view("Deviasi PCS",
                   lambda: self.deviasi_pcs_view.load_data(
                       append1_df, in_detail_df,
                       harga_map=_hm, konversi_map=_kv,
                       saldo_sistem_map=_ssm),
                   self.deviasi_pcs_view)
        # v3.18 — tab 🚨 Radar Anomali (engine anomali_shift — deteksi
        # pergeseran level deviasi; v3.19.2 in_detail dihapus bersama
        # popup Keterangan PO; harga_map utk est. nominal tooltip
        # (v3.18.3 — eks kolom Est. Nominal), saldo sistem utk popup
        # parity).
        _load_view("Radar Anomali",
                   lambda: self.anomali_radar_view.load_data(
                       append1_df,
                       harga_map=_hm, konversi_map=_kv,
                       saldo_sistem_map=_ssm),
                   self.anomali_radar_view)
        _load_view("Rekap Selisih IN",
                   lambda: self.in_selisih_view.load_data(
                       append1_df, in_detail_df, audit_result=audit_result),
                   self.in_selisih_view)
        # v3.11.53 — FITUR AUTO-LOAD DEVIASI BULAN LALU DIHAPUS (user:
        # "program jadi not responding waktu load deviasi. kalau gitu
        # aku pakai pilih file manual aja. hapus auto file deviasi bulan
        # lalu"). Sekarang file deviasi bulan lalu HANYA dimuat via tombol
        # 📂 'Muat Sekarang' di tab ⚙️ Config (mode manual only). _auto_load_lalu
        # call dihapus; method-nya tetap ada utk backward-compat kode lama
        # tapi tidak dipanggil lagi dari pipeline-done.
        # v3.9.34 — tab 🧮 Nominal Deviasi: Σ nominal per resto
        # v3.11.8 — + peta saldo sistem 42.17 (alasan sama dgn atas).
        # v3.11.42 — + rincian_po_df (3243) utk anak tab 'Saldo Sistem
        # Minus' (kolom Nomor PO / Status PO). saldo_sistem_state sudah
        # di-pass ke __init__ nominal_resto_view (mode dibagi tab 📦/🧩).
        _load_view("Nominal Deviasi",
                   lambda: self.nominal_resto_view.load_data(
                       append1_df, harga_map=_hm, konversi_map=_kv,
                       saldo_sistem_map=_ssm,
                       rincian_po_df=rincian_po_df),
                   self.nominal_resto_view)
        _load_view("Rincian PO",
                   lambda: self.rincian_view.load_data(
                       rincian_po_df, preserve=_keep_state),
                   self.rincian_view)
        # v3.9.66 — FILTER PERSISTEN: pulihkan kombinasi filter terakhir
        # per tab SEKALI (hanya run pertama sesi dgn data non-kosong;
        # load_data barusan me-reset filter — restore menyusul di atasnya;
        # view yang gagal dimuat skip sendiri lewat guard data kosong).
        self._apply_saved_filters_once()
        # v3.11.6 — AUTO-DONE FOLLOW-UP (user: "bisa gak misal aku udah
        # klik data hingga masuk ke follow up kemudian file source nya
        # aku revisi. Otomatis di follow nya udah status done"): baris
        # follow-up DEVIASI GR/PCS berstatus menunggu yang deviasinya
        # tidak ada lagi di data run INI ditandai SELESAI otomatis +
        # dicatat jujur di log (sumber kebenaran: baris JENIS 3.DEVIASI
        # append1 — pasangan hilang / Deviasi(H)=0). Gagal → [WARNING]
        # log saja (bukan gagal pipeline — pola _load_view).
        self._auto_resolve_followup(append1_df)
        # FIX 6a-01: enable via sync helper (kriteria ketersediaan data
        # = guard _export_excel) — jalur ERROR/STOP di atas kini sync juga.
        self._sync_export_buttons()
        # v3.11.56 — U3: PANEL RINGKASAN tab 🚀 Proses — munculkan + isi
        # dari hasil run ini (stats data + KPI audit + Follow Up;
        # distribusi CEK menyusul lazy — lihat _refresh_ringkasan_cek).
        with contextlib.suppress(Exception):
            self._update_ringkasan()

        # =================================================================
        # v3.9.46 — STATUS AKHIR JUJUR (audit 66 temuan #1 — PRIORITAS #1)
        # =================================================================
        # Satu titik penetapan status AKHIR run, berdasar hasil AKTUAL:
        #   view gagal dimuat           → SELESAI PARSIAL (oranye)
        #   folder sumber / file skip /
        #   peringatan format pipeline   → SELESAI DENGAN PERINGATAN (amber)
        #   bersih                      → SELESAI (hijau)
        # Dulu: (a) status hijau dipasang SEBELUM view dimuat dan kegagalan
        # view hanya sempat tampil di log; (b) mode refresh MENIMPA dengan
        # hijau polos "SELESAI — 🔄 file sumber disegarkan" — peringatan
        # file-skip (FIX D-04) hilang tepat di jalur yang paling rawan
        # (user tetap di tab aktif, log Proses tak terlihat). Kini mode
        # refresh hanya menambah INFO "🔄 disegarkan" tanpa menurunkan
        # severitas; peringatan TETAP TERLIHAT sampai run berikutnya.
        _pre_missing = getattr(self, "_pre_missing", None) or []
        _n_missing = len(_pre_missing)
        _skipped = int(getattr(self, "_skipped_files", 0) or 0)
        # v3.9.69 — P1.2 (audit eksternal ke-2): peringatan FORMAT pipeline
        # (skema kolom salah-ikat / VALUE hilang / duplikat multi-file —
        # pola _PIPELINE_WARN_RE) ikut menaikkan severitas: run tetap
        # selesai, tapi user tidak lagi diberi status HIJAU padahal sumber
        # datanya berpotensi lenyap/nyasar (peringatan hanya di log).
        _warn_ct = int(getattr(self, "_schema_warnings", 0) or 0)
        _refresh_sfx = (" — file sumber disegarkan"
                        if refresh_files is not False else "")
        if failed_views:
            # v3.9.59 — FIX 2a-09: istilah dev 'view' → 'tampilan' pada
            # teks user (log teknis per-view tetap memakai 'view').
            _detail = (f"{len(failed_views)} tampilan gagal dimuat ("
                       + ", ".join(failed_views) + ") — lihat log; "
                       "tampilan itu masih menampilkan data LAMA")
            self.status_var.set(
                "Status: SELESAI PARSIAL — sebagian tampilan gagal dimuat.")
            self.statusbar.set_status(
                f"SELESAI PARSIAL{_refresh_sfx} — ⚠ "
                f"{_detail}{self._data_time_suffix()}", C_ORANGE)
            self.kpi_status.set_value("SELESAI PARSIAL", _detail, C_ORANGE)
            self._append_log_batched(
                f"\n[PERINGATAN] SELESAI PARSIAL — {_detail}.\n")
        elif _n_missing or _skipped or _warn_ct:
            # FIX D-04 (audit 2-d): file Excel di-skip reader (terkunci/
            # hilang/rusak) tidak disembunyikan di balik status hijau
            # "SELESAI" — user berhak tahu datanya parsial.
            # v3.9.46: digabung + folder pre-flight ikut dihitung (dulu
            # hanya tampil di awal run lalu tertutup status hijau).
            # v3.9.69 — P1.2: peringatan skema pipeline ikut (audit
            # eksternal ke-2 — data sumber berpotensi lenyap/nyasar).
            _parts = []
            if _n_missing:
                _parts.append(f"{fmt_int_id(_n_missing)} folder sumber "
                              "tidak ditemukan")
            if _skipped:
                _parts.append(f"{fmt_int_id(_skipped)} file Excel "
                              "dilewati (terkunci/hilang/rusak)")
            if _warn_ct:
                _parts.append(f"{fmt_int_id(_warn_ct)} peringatan format "
                              "file sumber (skema kolom berubah — lihat log)")
            _warn = "; ".join(_parts) + " — data parsial, lihat log"
            self.status_var.set("Status: SELESAI DENGAN PERINGATAN.")
            self.statusbar.set_status(
                f"SELESAI DENGAN PERINGATAN{_refresh_sfx} — ⚠ "
                f"{_warn}{self._data_time_suffix()}",
                C_AMBER)
            self.kpi_status.set_value("SELESAI ⚠", _warn, C_AMBER)
            self._append_log_batched(f"\n[PERINGATAN] {_warn}\n")
        elif refresh_files is not False:
            # bersih + mode refresh (v3.9.37): TETAP di tab aktif; judul
            # menyebut REFRESH supaya jelas asal datanya.
            self.statusbar.set_status(
                "SELESAI — file sumber disegarkan"
                f"{self._data_time_suffix()}", C_GREEN)
        # bersih + run normal: status hijau provisori (baris atas) sudah
        # tepat — tidak ditimpa.

        # v3.9.37 — catat waktu selesai (acuan "berubah" dialog Refresh
        # File Sumber; v3.9.59 FIX 2f-17: kini di-set di AWAL jalur sukses
        # supaya statusbar ikut menyebutnya) + observabilitas cache baca
        # file sumber (file dibaca ulang vs disajikan cache —
        # silent-failure culture 48).
        _ent, _nf, _hit, _miss = read_cache_stats()
        if _nf:
            self._append_log_batched(
                f"  File sumber (cache baca): {fmt_int_id(_miss)} file "
                f"dibaca ulang · {fmt_int_id(_hit)} file dipakai dari "
                f"cache ({fmt_int_id(_ent)} bacaan tersimpan)\n")

        if refresh_files is False:
            # Switch to Pivot Table tab (default view) — refresh pivot lewat
            # event tab-changed (lazy loading)
            self.notebook.select(self.tab_pivot)
            self.pivot_view.ensure_refreshed()
            # v3.9.59 — FIX 2a-11: pindahkan fokus keyboard ke konten tab
            # pivot (via after_idle — tidak mencuri fokus bila user sedang
            # mengetik; dulu fokus menempel di root sehingga pengguna
            # keyboard harus KLIK dulu sebelum Tab/panah bekerja).
            self.root.after_idle(self._focus_notebook_content)

            # v3.3: selesai = status bar (hijau) + log — TANPA dialog modal
            # (dulu messagebox "Selesai" mem-blok alur tiap kali pipeline usai)
            self._append_log_batched(
                "\n[SELESAI] Pipeline selesai — data siap dianalisis.\n"
                "Lanjut ke tab Pivot / Deviasi GR / Deviasi PCS /\n"
                "Rekap Selisih IN / Laporan / Nominal Deviasi /\n"
                "Follow Up / Rincian PO.\n")
        else:
            n_sel = 0 if refresh_files is None else len(refresh_files)
            self._append_log_batched(
                f"\n[SELESAI] Refresh file sumber selesai — "
                f"{'SEMUA' if refresh_files is None else fmt_int_id(n_sel)} "
                "file dibaca ulang, data diperbarui.\n")

    def _maximize_root_window(self):
        """v3.9.55 — F8: maximize jendela lintas platform.

        Urutan: (1) state('zoomed') — Windows (juga beberapa WM Linux);
        (2) attributes('-zoomed') — X11 EWMH; (3) fallback geometry 94%
        layar — HANYA bila ada window manager (tanpa WM — Xvfb headless
        test — biarkan geometry default supaya test deterministik).
        _zoom_base_wh/expected diperbarui oleh <Configure> listener saat
        ukuran akhir diketahui (maximize = bukan resize manual user)."""
        try:
            self.root.state("zoomed")
            return
        except tk.TclError:
            pass
        try:
            self.root.attributes("-zoomed", True)
            return
        except tk.TclError:
            pass
        try:
            if not str(self.root.winfo_manager()):
                return   # tanpa WM (headless) — jangan ubah geometry test
        except tk.TclError:
            pass
        with contextlib.suppress(tk.TclError):
            _sw = int(self.root.winfo_screenwidth())
            _sh = int(self.root.winfo_screenheight())
            _w, _h = int(_sw * 0.94), int(_sh * 0.94)
            self.root.geometry(f"{_w}x{_h}")
            self._zoom_base_wh = (_w, _h)
            self._zoom_expected_wh = (_w, _h)

    def _is_root_maximized(self) -> bool:
        """v3.9.55 — F8: status maximize utk disimpan (Windows 'zoomed'
        state; X11 attributes -zoomed)."""
        try:
            if str(self.root.state()) == "zoomed":
                return True
        except tk.TclError:
            pass
        try:
            if int(self.root.attributes("-zoomed")):
                return True
        except (tk.TclError, ValueError, TypeError):
            pass
        return False

    # =====================================================================
    # v3.9.66 — FILTER PERSISTEN ANTAR SESI (quick win #1 Wave 1)
    # =====================================================================
    def _apply_saved_filters_once(self):
        """v3.9.66 — pulihkan kombinasi filter terakhir per tab SEKALI.

        Dipanggil _on_pipeline_done SETELAH fan-out load_data (yang
        me-reset semua filter). Syarat: data non-kosong (0 baris →
        restore ditunda ke run berikutnya — belum ada yang bisa
        difilter). Setelah dipakai → state dilepas (run BERIKUTNYA
        sesi ini kembali ke perilaku reset v3.9.33 — restore tidak
        pernah menimpa kerja user di sesi berjalan).
        v3.9.68 — OBSERVABILITAS (audit eksternal T2): kegagalan
        per-view TIDAK lagi senyap — nama view + penyebab DI-LOG ke
        console log + status bar ringkas; view LAIN tetap dipulihkan.
        Restore TETAP sekali per sesi (KEGAGALAN TIDAK di-retry di run
        berikutnya — kontrak v3.9.33: run ke-2 me-reset filter, retry
        diam-diam justru akan MENIMPA kerja user yang mungkin sudah
        ia atur sendiri; solusi yang benar adalah jejak log, bukan
        retry senyap)."""
        st = getattr(self, "_filter_restore_state", None)
        if not st:
            return
        _df = getattr(self, "append1_df", None)
        if _df is None or bool(getattr(_df, "empty", True)):
            return   # tunda — data belum ada, coba lagi run berikutnya
        self._filter_restore_state = None   # SEKALI saja per sesi
        failed = []
        for key, attr in _FILTER_VIEW_KEYS:
            view = getattr(self, attr, None)
            if view is None:
                continue
            state = st.get(key)
            if not state:
                continue
            try:
                view.restore_filter_state(state)
            except Exception as exc:  # noqa: BLE001 — best-effort/view
                failed.append(key)
                print(f"[PERINGATAN] Filter persist: gagal memulihkan "
                      f"filter tab '{key}': {exc!r}")
        if failed:
            print(f"[PERINGATAN] Filter persist: {len(failed)} tab gagal "
                  f"dipulihkan: {', '.join(failed)} — kombinasi filter "
                  "tab tersebut kembali default sesi ini (detail di atas).")
            with contextlib.suppress(Exception):
                self.status_var.set(
                    f"⚠ Filter {len(failed)} tab gagal dipulihkan — "
                    "detail di log tab Proses")

    # v3.11.6 — AUTO-DONE FOLLOW-UP PASCA-PIPELINE ---------------------------
    def _auto_resolve_followup(self, append1_df) -> None:
        """Baris follow-up DEVIASI GR/PCS berstatus menunggu yang
        deviasinya TIDAK ADA LAGI di data run ini ditandai SELESAI
        otomatis (user: "bisa gak misal aku udah klik data hingga masuk
        ke follow up kemudian file source nya aku revisi. Otomatis di
        follow nya udah status done").

        Aturan verifikasi = FollowUpStore.auto_resolve_pending (baris
        JENIS 3.DEVIASI append1: pasangan hilang / Deviasi(H)=0 /
        seluruh deviasi 0; deviasi masih ≠ 0 → tetap menunggu). Log
        jujur per baris (maks 10 baris detail + ringkasan) + ringkasan
        chip status; kegagalan → [WARNING] log (bukan gagal pipeline —
        pola _load_view: fitur pelengkap tidak boleh menjatuhkan run).
        """
        try:
            store = getattr(self, "followup_store", None)
            if store is None or not store.rows:
                return
            done = store.auto_resolve_pending(append1_df)
            if not done:
                return
            n = len(done)
            self._append_log_batched(
                f"\n[FOLLOW-UP] {fmt_int_id(n)} baris otomatis SELESAI — "
                "deviasi tidak ada lagi di data run ini:\n")
            for fp, reason in done[:10]:
                snap = store.rows.get(fp, {})
                self._append_log_batched(
                    f"  · {snap.get('resto', '?')} · "
                    f"{snap.get('barang', '?')} — {reason}\n")
            if n > 10:
                self._append_log_batched(
                    f"  … dan {fmt_int_id(n - 10)} baris lainnya\n")
            with contextlib.suppress(Exception):
                self.kpi_status.set_value(
                    "SELESAI",
                    f"follow-up: {fmt_int_id(n)} baris auto-done "
                    "(deviasi sudah tidak ada)", C_GREEN)
        except Exception as exc:  # noqa: BLE001 — pelengkap, bukan run
            print(f"[WARNING] followup auto-done gagal: {exc!r}")

    def _capture_filter_state(self) -> dict:
        """v3.9.66 — snapshot SEMUA view → {view_key: dict} (+ '_app').

        Dipanggil _on_close_window. View tanpa data/tanpa filter aktif
        menghasilkan dict kecil/kosong → dibuang (settings.json ramping).
        v3.9.68 — kegagalan per-view DI-LOG (audit eksternal T2: dulu
        senyap total; menutup app tetap tidak boleh gagal, tapi user
        berhak tahu tab mana yang snapshot-nya gagal — jejak ada di
        console log utk sesi berikutnya)."""
        out: dict = {}
        for key, attr in _FILTER_VIEW_KEYS:
            view = getattr(self, attr, None)
            if view is None:
                continue
            try:
                s = view.capture_filter_state()
                if isinstance(s, dict) and s:
                    out[key] = s
            except Exception as exc:  # noqa: BLE001 — close tak boleh gagal
                print(f"[PERINGATAN] Filter persist: gagal mengambil "
                      f"snapshot filter tab '{key}': {exc!r}")
        # v3.11.30 — key '_app' (mode tab 📋 Laporan) dihapus bersama
        # tab-nya; entry lama di settings.json diabaikan aman.
        return out

    def _report_callback_exception(self, exc, val, tb):
        """v3.15 — callback Tk raise: jejak persisten TANPA dialog baru.

        SystemExit tak pernah sampai sini (CallWrapper melempar ulang);
        KeyboardInterrupt diteruskan ke perilaku default TANPA crash.log
        (interupsi manual, bukan crash). Exception lain → app.log +
        crash.log ber-timestamp + cetak default (persis bawaan Tkinter).
        Tidak pernah raise — handler error sendiri tidak boleh menjatuhkan
        loop Tk."""
        if isinstance(exc, type) and issubclass(exc, SystemExit):
            return
        if isinstance(exc, type) and issubclass(exc, KeyboardInterrupt):
            with contextlib.suppress(Exception):
                if self._tk_report_cb_orig is not None:
                    self._tk_report_cb_orig(exc, val, tb)
            return
        with contextlib.suppress(Exception):
            log_callback_exception(exc, val, tb)

    def _on_close_window(self):
        """v3.9.33 — AUDIT FIX (48-c LOW): handler tombol X.

        Pipeline masih berjalan → konfirmasi dulu (worker daemon mati
        bersama proses bila user tetap keluar; tidak ada cleanup khusus
        lain di close path — state persist antara-sesi disimpan oleh
        mekanisme masing-masing saat berubah). Idle → langsung tutup.
        v3.9.55 — F8: sebelum destroy, STATE JENDELA (ukuran/maximize)
        disimpan ke settings.json → sesi berikutnya terbuka persis
        seperti kebiasaan user (tanpa adjust manual).
        v3.9.65 — ZOOM ikut tersimpan (ui_zoom): level CTRL+roda
        terakhir dipulihkan saat buka (default 0.8 bila belum ada).
        v3.9.66 — FILTER ikut tersimpan (filter_state): kombinasi
        filter terakhir per tab dipulihkan saat buka — TIDAK disimpan
        bila sesi ini belum pernah menjalankan pipeline (append1_df
        None): menutup app sebelum run manapun TIDAK boleh menimpa
        kombinasi tersimpan yang masih baik."""
        worker = getattr(self, "worker_thread", None)
        pipeline_hIDup = (self.is_running
                          or (worker is not None and worker.is_alive()))
        if pipeline_hIDup and not messagebox.askyesno(
                "Pipeline Masih Berjalan",
                "Pipeline masih berjalan.\n\nTetap keluar? (proses akan "
                "dihentikan paksa)",
                parent=self.root):
            return
        # v3.9.55 — simpan state jendela (F8); v3.9.65 — + zoom terakhir;
        # v3.9.72 — FIX 9: + POSISI x/y (hanya saat TIDAK maximized —
        # posisi maximized bisa negatif/tak bermakna di multi-monitor)
        with contextlib.suppress(Exception):
            _max = self._is_root_maximized()
            _w = int(self.root.winfo_width())
            _h = int(self.root.winfo_height())
            if _w >= WINDOW_MIN[0] and _h >= WINDOW_MIN[1]:
                _save_window_state(
                    _w, _h, _max,
                    ui_zoom=getattr(self, "ui_zoom", None),
                    x=None if _max else int(self.root.winfo_x()),
                    y=None if _max else int(self.root.winfo_y()))
        # v3.9.66 — simpan kombinasi filter terakhir per tab (hanya bila
        # sesi ini pernah menjalankan pipeline — append1_df ada; menutup
        # app sebelum run TIDAK menimpa state tersimpan yang masih baik).
        with contextlib.suppress(Exception):
            if getattr(self, "append1_df", None) is not None:
                _save_filter_state(self._capture_filter_state())
        self.root.destroy()

    def _stop_pipeline(self):
        """Stop graceful — set stop_event, pipeline memeriksa di checkpoint."""
        if not self.is_running:
            return
        self.stop_event.set()
        self.is_running = False
        self.btn_stop.set_enabled(False)
        self.status_var.set("Status: menghentikan pipeline…")
        self.statusbar.set_status("menghentikan pipeline…", C_AMBER)
        self.kpi_status.set_value("MENGHENTIKAN…", "menunggu checkpoint", C_AMBER)
        self._append_log_batched(
            "\n[STOP] Permintaan stop dikirim. Pipeline akan berhenti "
            "di checkpoint berikutnya.\n")

    # =====================================================================
    # v3.9.37 — 🔄 REFRESH FILE SUMBER (selektif)
    # =====================================================================
    def _open_refresh_dialog(self):
        """Dialog pilih file sumber yang mau dibaca ulang (user: "ada
        tombol refresh untuk file sumber, bisa gak? dan gak harus
        refresh semua tapi"). File tak terpilih TIDAK dibaca ulang —
        bacaan cache-nya (fn_buka_sheet) yang dipakai."""
        if self.is_running:
            messagebox.showinfo(
                "Sedang Berjalan",
                "Pipeline sedang berjalan. Tunggu hingga selesai atau klik "
                "Stop.", parent=self.root)
            return
        worker = getattr(self, "worker_thread", None)
        if worker is not None and worker.is_alive():
            messagebox.showinfo(
                "Masih Menghentikan",
                "Pipeline sebelumnya masih berhenti di checkpoint.\n"
                "Tunggu sampai status berubah, lalu refresh lagi.",
                parent=self.root)
            return
        if not CONFIG_PATH.exists():
            messagebox.showerror(
                "Config Tidak Ada",
                f"config.json tidak ditemukan:\n{CONFIG_PATH}",
                parent=self.root)
            return
        try:
            from src.config import Config
            cfg = Config(str(CONFIG_PATH))
        except (OSError, ValueError, RuntimeError, KeyError) as exc:
            # OSError: file hilang/tak terbaca; ValueError: JSON rusak;
            # RuntimeError/KeyError: config.json tak lengkap (pesan
            # Indonesia v3.9.33 — ditampilkan ke user).
            messagebox.showerror(
                "Config Error",
                f"Tidak bisa membaca config.json:\n{exc}",
                parent=self.root)
            return
        try:
            RefreshSourcesDialog(
                self.root, cfg,
                # v3.14.1 — FIX S-18: basis flag "● berubah" = waktu MULAI
                # run sukses terakhir (BUKAN waktu selesai — file yang
                # berubah DI TENGAH run terbaca versi lamanya; mtime-nya
                # < waktu selesai → tak pernah ditandai "berubah" padahal
                # data yang tampil belum memuat revisinya). Fallback waktu
                # selesai bila start tak tercatat (jalur test langsung).
                last_run_at=(getattr(self, "_last_run_started_at", None)
                             or self._last_run_finished_at),
                on_refresh=self._refresh_sources,
                can_refresh=self._can_refresh_now)
        except Exception as exc:  # defensive — dialog jangan matikan app
            messagebox.showerror(
                "Refresh Sumber",
                f"Gagal membuka dialog:\n{exc}", parent=self.root)

    def _can_refresh_now(self) -> bool:
        """v3.9.46 — audit 66 temuan #4: gate utk dialog 🔄 Refresh (dicek
        SEBELUM dialog menutup diri + SEBELUM cache diinvalidasi): pipeline
        hidup / masih menghentikan → False. Guard _refresh_sources dan
        _start_pipeline tetap ada sebagai lapis pertahanan berikutnya
        (race kecil antara cek ini dan eksekusi callback tetap tertutup)."""
        if self.is_running:
            return False
        worker = getattr(self, "worker_thread", None)
        return not (worker is not None and worker.is_alive())

    def _refresh_sources(self, paths):
        """Callback dialog 🔄 Refresh File Sumber: invalidasi cache bacaan
        (paths=None → SEMUA; list → file terpilih) lalu jalankan pipeline
        refresh mode (tetap di tab aktif; hanya file yang diinvalidasi
        dibaca ulang dari disk).

        v3.9.46 — audit 66 temuan #4: status pipeline di-RE-CHECK TEPAT
        SEBELUM invalidasi cache (dulu hanya dicek saat dialog DIBUKA +
        di _start_pipeline — celah: dialog hanya transient (bukan modal),
        user bisa memulai pipeline dari jendela utama selama dialog terbuka
        → _refresh_sources membuang cache DULU → _start_pipeline menolak
        → cache ter-invalidasi tanpa refresh + dialog sudah tertutup,
        user tak tahu refresh tidak jalan). Kini: pipeline hidup → cache
        TIDAK dibuang + pesan jelas; dialog juga modal (grab_set) supaya
        jendela utama tak bisa memulai pipeline saat dialog terbuka;
        guard _start_pipeline tetap sebagai lapis terakhir."""
        # v3.9.46 — guard SEBELUM invalidasi cache (audit 66 #4)
        if self.is_running:
            messagebox.showinfo(
                "Sedang Berjalan",
                "Pipeline sedang berjalan — cache bacaan TIDAK dibuang dan "
                "refresh DIBATALKAN.\n\nTunggu hingga selesai atau klik "
                "Stop, lalu buka Refresh Sumber lagi.",
                parent=self.root)
            return
        worker = getattr(self, "worker_thread", None)
        if worker is not None and worker.is_alive():
            messagebox.showinfo(
                "Masih Menghentikan",
                "Pipeline sebelumnya masih berhenti di checkpoint — cache "
                "bacaan TIDAK dibuang.\n\nTunggu sampai status berubah, "
                "lalu buka Refresh Sumber lagi.",
                parent=self.root)
            return
        n = read_cache_invalidate(paths)
        if paths is None:
            self._append_log_batched(
                f"\n[REFRESH] Cache baca dibuang SEMUA ({fmt_int_id(n)} "
                "entry) — semua file sumber dibaca ulang dari disk.\n")
        elif n:
            self._append_log_batched(
                f"\n[REFRESH] {fmt_int_id(n)} bacaan file terpilih "
                "dibuang — file itu akan dibaca ulang dari disk.\n")
        else:
            self._append_log_batched(
                "\n[REFRESH] File terpilih belum punya bacaan cache — "
                "akan dibaca saat pipeline berjalan.\n")
        # refresh_files: None = refresh SEMUA; list = refresh TERPILIH
        self._start_pipeline(refresh_files=paths)

    def _export_excel(self):
        """Export data (Append1 + Rincian PO + Rincian IN) ke Excel — async + loading.
        v3.11.10 — FIX (audit 3-d #15 / probe13): guard re-entri — job
        handle run_async memang dibuang app, jadi app menandai
        _export_busy sendiri; entry no-op + hint statusbar saat sibuk
        (semua jalur keluar — done/on_error/⏹ Batal — me-reset flag)."""
        # v3.11.10 — FIX (audit 3-d #15): re-entri DITOLAK (dulu dua
        # penulis openpyxl pada file tmp sama 'filepath + ".tmp.xlsx"'
        # → os.replace pertama menghabiskan tmp, kedua gagal — dialog
        # 'Export Gagal' palsu + data export kedua hilang).
        if getattr(self, "_export_busy", False):
            self.statusbar.set_status(
                "Export sedang berjalan — tunggu sebentar…", C_AMBER)
            return
        # FIX 6a-03: guard kini juga menolak df KOSONG (bukan hanya None),
        # untuk SEMUA dataset alur export (Append1 / Rincian PO / Rincian
        # IN / Audit). Pipeline "sukses" pada folder kosong menghasilkan
        # DataFrame KOSONG (bukan None) → guard lama lolos → workbook
        # TANPA sheet → openpyxl IndexError mentah ("At least one sheet
        # must be visible") + file korup tertinggal di path user. Kini:
        # pesan ramah + TIDAK ADA file dibuat (dialog simpan pun tidak
        # dibuka — tiap sheet punya guard .empty sendiri di work()).
        def _ada_baris(df):
            return df is not None and not df.empty

        _audit_df = (self.audit_result.get("df")
                     if self.audit_result else None)
        if not (_ada_baris(self.append1_df)
                or _ada_baris(self.rincian_po_df)
                or _ada_baris(self.in_detail_df)
                or _ada_baris(_audit_df)):
            _pesan = ("Tidak ada baris untuk di-export — data yang "
                      "tersimpan kosong (lihat log tab Proses)."
                      if (self.append1_df is not None
                          or self.rincian_po_df is not None)
                      else "Belum ada data. Jalankan pipeline dulu.")
            messagebox.showwarning("Export", _pesan, parent=self.root)
            return
        # v3.9.59 — FIX 2f-10: nama file default ber-timestamp (pola pivot
        # 'pivot_{mode}_{YYYYmmdd_HHMM}.xlsx') — dulu hanya pivot yang
        # ber-stempel, jalur utama menimpa export sebelumnya secara default.
        filepath = filedialog.asksaveasfilename(
            title="Simpan sebagai Excel",
            defaultextension=".xlsx",
            filetypes=[("Excel files", "*.xlsx"), ("All files", "*.*")],
            initialfile=("stock_monitoring_"
                         f"{time.strftime('%Y%m%d_%H%M')}.xlsx"),
            parent=self.root,   # v3.10.1 — FIX P3: dialog transient ke app
        )
        if not filepath:
            return

        # v3.11.10 — FIX (audit 3-d #15): tandai sibuk SEBELUM spawn —
        # sumber kebenaran tunggal (handle run_async dibuang; tombol
        # dinonaktifkan via _sync_export_buttons yang membaca flag ini).
        # Dilepas di done()/on_error() — kedua jalur keluar run_async
        # (termasuk ⏹ Batal → on_error(ExportCancelled)).
        self._export_busy = True

        append1_df = self.append1_df
        rincian_po_df = self.rincian_po_df
        in_detail_df = self.in_detail_df
        audit_df = self.audit_result.get("df") if self.audit_result else None

        # loading overlay di tengah jendela utama (dibuat lazily)
        if not hasattr(self, "_export_overlay"):
            self._export_overlay = LoadingOverlay(self.root,
                                                  "Mengekspor ke Excel…")
        # v3.10.1 — FIX P1 (bug hunt 1-c): fitur "EXPORT BATAL" v3.9.72
        # ternyata DEAD WIRING — should_cancel/ExportCancelled ada di
        # export_sheets tapi TIDAK PERNAH dipakai app (add_pivot_sheet
        # dipanggil tanpa should_cancel; on_error tanpa cabang
        # ExportCancelled; overlay tanpa tombol batal) → export besar
        # (sheet PIVOT ditulis sel per sel — bagian terpanjang) tak bisa
        # dibatalkan. Kini: tombol ⏹ Batal di overlay → threading.Event
        # → dicek tiap 32 baris PIVOT (add_pivot_sheet) + antar sheet;
        # batal → tmp dibuang finally, file tujuan tak tersentuh, status
        # "Export dibatalkan" (BUKAN dialog error — kontrak v3.9.72).
        cancel_evt = threading.Event()
        self._export_overlay.show("Mengekspor ke Excel…", delay_ms=0)
        self._export_overlay.set_cancel_command(cancel_evt.set)
        self.btn_export.set_enabled(False)
        self.btn_export_tb.set_enabled(False)

        def _raise_if_cancelled(stage: str):
            if cancel_evt.is_set():
                raise ExportCancelled(
                    f"Export dibatalkan pengguna ({stage})")

        def work():
            # FIX 6a-02: tulis ke file SEMENTARA satu folder dgn tujuan —
            # pandas ExcelWriter.__exit__ memanggil close() TAK-BERSYARAT
            # (workbook TETAP disimpan walau blok with gagal di tengah) →
            # menulis langsung ke path tujuan meninggalkan .xlsx PARSIAL/
            # KORUP yang MENIMPA export LAMA yang baik di path sama.
            # Kini file tujuan hanya tersentuh os.replace() atomik SETELAH
            # sukses penuh; kegagalan apa pun (finally) menghapus tmp.
            # (tmp ber-ekstensi .xlsx — pandas ExcelWriter menolak
            # ekstensi non-Excel seperti ".tmp".)
            tmp_path = filepath + ".tmp.xlsx"
            _ok = False
            try:
                with pd.ExcelWriter(tmp_path, engine="openpyxl") as writer:
                    # v3.8: sheet PIVOT ditulis DULU → jadi tab pertama
                    # (matrix mutasi barang + conditional formatting ala
                    # tab pivot "Mutasi Barang - New" user)
                    add_pivot_sheet(writer, append1_df,
                                    should_cancel=cancel_evt.is_set)
                    _raise_if_cancelled("sebelum sheet Append1")
                    if append1_df is not None and not append1_df.empty:
                        append1_df.to_excel(writer, sheet_name="Append1",
                                            index=False)
                    _raise_if_cancelled("sebelum sheet Rincian PO")
                    if rincian_po_df is not None and not rincian_po_df.empty:
                        # v3.9.19 (paritas UI): kolom "Nama Resto" — derivasi
                        # sama dgn rincian_po_view (Cabang PO → kode resto,
                        # rsplit titik terakhir; tanpa Cabang PO → "") —
                        # disisipkan tepat setelah Tanggal. Baris tanpa kode
                        # Cabang PO (parent tak terisi / NA) → "".
                        po_export = rincian_po_df.copy()
                        nama_resto = (po_export["Cabang PO"].map(_resto_name)
                                      if "Cabang PO" in po_export.columns
                                      else "")
                        po_cols = list(po_export.columns)
                        pos = (po_cols.index("Tanggal") + 1
                               if "Tanggal" in po_cols else 0)
                        po_export.insert(pos, "Nama Resto", nama_resto)
                        po_export.to_excel(writer, sheet_name="Rincian PO",
                                           index=False)
                    _raise_if_cancelled("sebelum sheet Rincian IN")
                    # v3.4: detail IN per dokumen (42.05/32.24/99.01 + nomor)
                    if in_detail_df is not None and not in_detail_df.empty:
                        in_detail_df.to_excel(writer, sheet_name="Rincian IN",
                                              index=False)
                    _raise_if_cancelled("sebelum sheet Laporan Deviasi")
                    # v3.5: hasil Audit Rekonsiliasi (port macro VBA)
                    if audit_df is not None and not audit_df.empty:
                        # v3.11.1 — label tanggal bulan-lalu '25•' (audit
                        # 12-c2 B2: angka minus mentah tanpa legend tak
                        # terbaca — user: "tanggal tampilkan … yaitu 25,26").
                        # COPY — frame view/engine tak dimutasi.
                        _aud = audit_df.copy()
                        _aud_lalu = False
                        if "Tanggal" in _aud.columns:
                            _aud["Tanggal"] = _aud["Tanggal"].map(tgl_label)
                            _aud_lalu = any(
                                str(v).endswith("•")
                                for v in _aud["Tanggal"])
                        _aud.to_excel(
                            writer, sheet_name="Laporan Deviasi (Audit)",
                            index=False)
                        if _aud_lalu:
                            with contextlib.suppress(Exception):
                                from openpyxl.styles import Font as _OF
                                _ws = writer.sheets[
                                    "Laporan Deviasi (Audit)"]
                                _c = _ws.cell(
                                    row=len(_aud) + 3, column=1,
                                    value="• = tanggal bulan lalu")
                                _c.font = _OF(italic=True,
                                              color="FF64748B")
                os.replace(tmp_path, filepath)
                _ok = True
                return filepath
            finally:
                if not _ok:
                    # FIX 6a-02: gagal mid-write → tmp (parsial — bisa
                    # tersimpan paksa oleh __exit__ pandas) DIHAPUS; file
                    # tujuan TIDAK PERNAH tertinggal parsial/korup.
                    with contextlib.suppress(OSError):
                        os.unlink(tmp_path)

        def done(path):
            # v3.11.10 — FIX (audit 3-d #15): lepas guard re-entri DULU
            # supaya _sync_export_buttons mengembalikan tombol (urutan
            # sama di on_error — semua jalur keluar reset flag).
            self._export_busy = False
            # FIX 6a-01: re-enable via sync (kriteria ketersediaan data
            # sama dgn guard export — dulu hanya cek append1_df: export
            # data rincian-PO-saja meninggalkan tombol mati selamanya).
            self._sync_export_buttons()
            # v3.9.59 — FIX 2f-09: tawarkan buka folder lokasi file (dulu
            # user harus menelusuri path manual di Explorer).
            if messagebox.askyesno(
                    "Export Berhasil",
                    f"Data di-export ke:\n{path}\n\nBuka folder lokasi "
                    "file?", parent=self.root):
                _open_folder_in_file_manager(
                    os.path.dirname(os.path.abspath(path)))

        def on_error(e):
            self._export_busy = False   # v3.11.10 — FIX (audit 3-d #15)
            self._sync_export_buttons()   # FIX 6a-01 (lihat done())
            # v3.10.1 — kontrak v3.9.72 yang dulu tak terpasang: BATAL =
            # status ramah + log INFO, BUKAN dialog error (file tujuan tak
            # pernah tersentuh — tmp dibuang finally FIX 6a-02).
            if isinstance(e, ExportCancelled):
                self._append_log_batched(
                    f"\n[INFO] Export dibatalkan: {e}\n")
                self.statusbar.set_status("Export dibatalkan.", C_AMBER)
                return
            # v3.9.59 — FIX 2f-09: detail teknis ke LOG konsol; user diberi
            # pesan Indonesia yang actionable — file terkunci (masih
            # dibuka Excel) dulu tampil sebagai exception mentah English.
            self._append_log_batched(f"\n[ERROR] Export gagal: {e!r}\n")
            if _is_file_locked_error(e):
                messagebox.showerror(
                    "Export Gagal",
                    "File sedang dibuka (Excel?) — tutup dulu lalu "
                    f"ulangi.\n\nPath: {filepath}", parent=self.root)
            else:
                messagebox.showerror(
                    "Export Gagal", f"Tidak bisa export:\n{e}",
                    parent=self.root)

        run_async(self.root, work, done, overlay=self._export_overlay,
                  loading_text="Mengekspor ke Excel…", on_error=on_error)

    # =====================================================================
    # TAB LAIN (view)
    # =====================================================================
    def _build_pivot_tab(self):
        self.pivot_view = PivotTableView(
            self.tab_pivot, go_to_proses=self._go_to_proses_tab)
        self.pivot_view.pack(fill="both", expand=True)

    def _build_deviasi_gr_tab(self):
        # v3.9: tab GR = satu-satunya pemegang input H + Apply H
        self.deviasi_gr_view = DeviasiView(
            self.tab_deviasi_gr, satuan_mode="GR",
            go_to_proses=self._go_to_proses_tab,
            followup_store=self.followup_store,
            shared_cache=self._deviasi_pivot_cache,
            h_state=self._shared_h, h_editable=True,
            acr_state=self._shared_acr,   # v3.9.21 — ambang ACR bersama
            com_state=self._shared_com,   # v3.11.12 — ambang COM bersama
            saldo_sistem_state=self._shared_saldo_sistem,  # v3.11.40 — mode saldo sistem
            drastis_state=self._shared_drastis,  # v3.11.56 — U6: ambang Drastis
            manual_state=self._shared_manual,    # v3.11.56 — U6: ambang Hitung Manual
            kategori_state=self._shared_kategori,  # v3.18.6 — kategori 📦/🧩/🚨 ter-link
            cek_ringkas_state=self._shared_cek_ringkas,  # v3.20.0 — tampilan CEK
            # v3.9.53 — Dev. Bulan Lalu: file deviasi aktif (tab ⚖ Komparasi)
            # via lalu_provider (pola nominal_resto v3.9.36 — lambda selalu
            # membaca _file_df AKTIF; file berganti → _on_dev_file_loaded
            # memanggil on_lalu_file_changed).
            lalu_provider=lambda: self._lalu_file_df)
        self.deviasi_gr_view.pack(fill="both", expand=True)

    def _build_deviasi_pcs_tab(self):
        # v3.9: tab PCS TANPA input H — ikut H bersama dari tab GR
        # (chip read-only + auto-refresh saat H di-apply di tab GR)
        self.deviasi_pcs_view = DeviasiView(
            self.tab_deviasi_pcs, satuan_mode="PCS",
            go_to_proses=self._go_to_proses_tab,
            followup_store=self.followup_store,
            shared_cache=self._deviasi_pivot_cache,
            h_state=self._shared_h, h_editable=False,
            acr_state=self._shared_acr,   # v3.9.21 — ambang ACR bersama
            com_state=self._shared_com,   # v3.11.12 — ambang COM bersama
            saldo_sistem_state=self._shared_saldo_sistem,  # v3.11.40 — mode saldo sistem
            drastis_state=self._shared_drastis,  # v3.11.56 — U6: ambang Drastis
            manual_state=self._shared_manual,    # v3.11.56 — U6: ambang Hitung Manual
            kategori_state=self._shared_kategori,  # v3.18.6 — kategori 📦/🧩/🚨 ter-link
            cek_ringkas_state=self._shared_cek_ringkas,  # v3.20.0 — tampilan CEK
            lalu_provider=lambda: self._lalu_file_df)  # v3.11.30 — app-level
        self.deviasi_pcs_view.pack(fill="both", expand=True)

    def _build_anomali_radar_tab(self):
        """v3.18 — tab 🚨 Radar Anomali: SATU tabel GR+PCS pasangan
        ber-shift level deviasi (engine anomali_shift). H mengikuti
        SharedTanggalH; badge jumlah via on_count_changed. v3.18.6 —
        kategori_state: filter KATEGORI radar ter-link 2-arah dgn tab
        📦 Deviasi GR & 🧩 PCS (SharedKategori)."""
        self.anomali_radar_view = AnomaliRadarView(
            self.tab_anomali_radar,
            go_to_proses=self._go_to_proses_tab,
            go_to_deviasi=self._go_to_deviasi,
            h_state=self._shared_h,
            saldo_sistem_state=self._shared_saldo_sistem,
            on_count_changed=lambda _n: self._update_radar_badge(),
            followup_store=self.followup_store,  # v3.18.2 — kolom ✓
            kategori_state=self._shared_kategori)  # v3.18.6 — ter-link
        self.anomali_radar_view.pack(fill="both", expand=True)

    def _build_in_selisih_tab(self):
        """v3.4 — tab 📤 Rekap Selisih IN (drill-down rincian dokumen IN)."""
        self.in_selisih_view = InSelisihView(
            self.tab_in_selisih,
            go_to_proses=self._go_to_proses_tab,
            go_to_deviasi=self._go_to_deviasi)  # v3.11.56 — U2 deep-link
        self.in_selisih_view.pack(fill="both", expand=True)

    # =====================================================================
    # FILE DEVIASI BULAN LALU (app-level; tab 📋 Laporan Deviasi DIHAPUS
    # v3.11.30). Sumber kolom 'Dev. Bulan Lalu' + analisa lalu-kini tab
    # 📦/🧩 + popup 'Nominal Deviasi Bulan Lalu' tab 🧮.
    # v3.11.53 — auto-load DIHAPUS; file dimuat HANYA via tombol 📂
    # 'Muat Sekarang' di tab ⚙️ Config (parse di worker thread, refresh
    # 3 view via _notify_lalu_consumers).
    # =====================================================================
    def _notify_lalu_consumers(self):
        """File deviasi bulan lalu berganti → segarkan konsumen: kolom
        'Dev. Bulan Lalu' + analisa CEK lalu-kini tab 📦/🧩 (on_lalu_file
        _changed — clear cache pivot + refresh/dirty) & popup 'Nominal
        Deviasi Bulan Lalu' tab 🧮 (pola listener era komparasi
        v3.9.36/53).

        v3.11.50 — FIX audit #10: ganti contextlib.suppress(Exception)
        jadi try/except dgn log WARNING — sebelumnya consumer exception
        senyap, debugging impossible.
        """
        nr = getattr(self, "nominal_resto_view", None)
        if nr is not None:
            try:
                nr.on_lalu_file_changed()
            except Exception as exc:  # noqa: BLE001 — consumer crash ≠ app crash
                print(f"[WARNING] nominal_resto.on_lalu_file_changed: {exc}")
        for dv in (getattr(self, "deviasi_gr_view", None),
                   getattr(self, "deviasi_pcs_view", None)):
            if dv is not None:
                try:
                    dv.on_lalu_file_changed()
                except Exception as exc:  # noqa: BLE001
                    print(f"[WARNING] deviasi_view.on_lalu_file_changed: {exc}")

    def _load_lalu_paths(self, paths, *, note=""):
        """Parse daftar file deviasi (worker — anti-beku, pola v3.9.5)
        → gabung + dedup lintas-file (key identik parse) → simpan
        self._lalu_file_df + segarkan konsumen. File gagal DILEWATI
        selama ≥1 berhasil (mirror _load_paths komparasi lama).

        v3.11.50 — FIX audit #4: bila SEMUA file gagal parse, clear
        self._lalu_file_df + _notify_lalu_consumers (sebelumnya data
        basi dari run sebelumnya tetap dipakai consumer tanpa clear).
        v3.11.50 — FIX audit #8: log baris per file gagal (sebelumnya
        cuma total "Semua file gagal" tanpa detail).
        """
        paths = [str(p).strip() for p in paths if str(p).strip()]
        if not paths:
            return

        def work():
            dfs = []
            n_ok = 0
            fails = []  # v3.11.50 — detail file gagal utk log
            for p in paths:
                res = parse_deviasi_file(p)
                if res["ok"]:
                    dfs.append(res["df"])
                    n_ok += 1
                else:
                    fails.append((p, res.get("error", "unknown error")))
            if not dfs:
                return None, fails
            combined = (dfs[0] if len(dfs) == 1
                        else pd.concat(dfs, ignore_index=True))
            combined = combined.drop_duplicates(
                subset=["_bulan_num", "Minggu", "_resto_norm",
                        "_bahan_norm"], keep="first")
            return combined, n_ok, len(combined), fails

        def done(payload):
            # v3.11.50 — FIX audit #4+#8: parse lengkap handling.
            if payload is None or (isinstance(payload, tuple)
                                    and payload[0] is None):
                # Semua file gagal → clear stale + notify consumers
                fails = (payload[1] if isinstance(payload, tuple)
                         and len(payload) > 1 else [])
                self._lalu_file_df = None
                self._notify_lalu_consumers()
                _detail = ""
                if fails:
                    _detail = " (" + "; ".join(
                        f"{os.path.basename(p)}: {e[:60]}"
                        for p, e in fails[:3]) + ")"
                self._append_log_batched(
                    f"\n[DEV BULANAN] ⚠ Semua {len(fails)} file gagal "
                    f"dibaca{_detail} — kolom Dev. Bulan Lalu kosong "
                    f"run ini.\n")
                return
            combined, n_ok, n_rows, fails = payload
            self._lalu_file_df = combined
            self._notify_lalu_consumers()
            _fail_txt = ""
            if fails:
                _fail_txt = (f" · {len(fails)} file gagal: "
                             + ", ".join(os.path.basename(p)
                                         for p, _ in fails[:3]))
            self._append_log_batched(
                f"\n[DEV BULANAN] {note}{n_ok} file deviasi bulan lalu "
                f"dimuat ({n_rows} baris){_fail_txt} — kolom Dev. Bulan "
                f"Lalu & analisa lalu-kini aktif ("
                + "; ".join(os.path.basename(p) for p in paths) + ").\n")

        def on_error(err):
            self._append_log_batched(
                f"\n[DEV BULANAN] ⚠ Gagal memuat file deviasi bulan lalu: "
                f"{err}\n")

        # v3.11.55 — FIX: pass self.root (tk.Tk), BUKAN self (StockMonitorApp
        # wrapper — plain class, tidak punya .after()/.master/.winfo_exists()).
        # Bug lama: _poll_host(widget) di widgets.py naik rantai .master utk
        # cari Tk root — tapi StockMonitorApp tidak punya .master, sehingga
        # _poll_host return controller itu sendiri → host.after(70, poll)
        # → AttributeError 'StockMonitorApp has no after'. Sebelum v3.11.52
        # jalur ini early-return (file deviasi bulan lalu tak ketemu pattern
        # "20." hardcode) → bug tidak ter-trigger; v3.11.52 fix pattern +
        # v3.11.53 hapus auto-load → user pertama kali klik 📂 manual →
        # exception baru kelihatan. Mirror precedent app.py:6231 (export
        # Excel): run_async(self.root, ...).
        run_async(self.root, work, done, on_error=on_error)

    def _build_nominal_resto_tab(self):
        """v3.9.34 — tab 🧮 Nominal Deviasi: Σ (Harga 41.09 × Qty
        Deviasi) per resto + TOTAL + double-click resto → rincian per
        barang (user: "ada tab nominal Deviasi, isinya total sum dari
        nama barang kayak di laporan sampel kolom nominal deviasi, yang
        dapat dari harga × kuantitas deviasi, cuman ini disum per
        resto").

        v3.11.30 — lalu_provider: sumber kolom 'Nominal Deviasi Bulan
        Lalu' popup = self._lalu_file_df (app-level — era tab ⚖
        Komparasi dihapus; pembaruan dipicu _notify_lalu_consumers)."""
        self.nominal_resto_view = NominalRestoView(
            self.tab_nominal_resto,
            go_to_proses=self._go_to_proses_tab,
            go_to_deviasi=self._go_to_deviasi,   # v3.11.56 — U2 deep-link
            h_state=self._shared_h,
            lalu_provider=lambda: self._lalu_file_df,
            # v3.11.42 — mode saldo sistem dibagi dgn tab 📦/🧩 (utk
            # anak tab 'Saldo Sistem Minus').
            saldo_sistem_state=self._shared_saldo_sistem,
            # rincian_po_df (3243) di-pass saat load_data (bisa None
            # pra-pipeline; __init__ simpan placeholder None).
            rincian_po_df=None)
        self.nominal_resto_view.pack(fill="both", expand=True)

    def _build_followup_tab(self):
        self.followup_view = FollowUpView(
            self.tab_followup, self.followup_store,
            get_data=lambda: self.append1_df,
            go_to_proses=self._go_to_proses_tab)
        self.followup_view.pack(fill="both", expand=True)
        # badge tab ikut berubah saat daftar berubah
        self.followup_store.add_listener(
            lambda _s: self.root.after(0, self._update_followup_badge))

    def _build_rincian_tab(self):
        self.rincian_view = RincianPoView(
            self.tab_rincian,
            go_to_proses=self._go_to_proses_tab)
        self.rincian_view.pack(fill="both", expand=True)


# --- Entry point ------------------------------------------------------------
# v3.9.46 — DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 (handle -4) utk
# SetProcessDpiAwarenessContext; DPIAwareness(2) = PER_MONITOR_DPI_AWARE v1.
_DPI_PMV2_CTX = -4
_DPI_PER_MONITOR_AWARE = 2


def _windows_dpi_awareness_chain(windll) -> str:
    """v3.9.46 — audit 66 temuan #2: rantai pemilihan DPI-awareness Windows
    (PURE — menerima objek windll duck-typed supaya bisa diuji di Linux
    dengan stub; return label mode yang BERHASIL, "" bila semua gagal).

    Urutan (rekomendasi Microsoft — paling modern duluan):
      1. user32.SetProcessDpiAwarenessContext(PER_MONITOR_AWARE_V2)
         (Win10 1703+; BOOL — 0 = gagal, termasuk bila context lain
         sudah terpasang oleh manifest/proses lain)
      2. shcore.SetProcessDpiAwareness(PER_MONITOR_DPI_AWARE) (Win8.1+;
         HRESULT — 0 = S_OK)
      3. user32.SetProcessDPIAware() (system-aware, Win7; BOOL)

    Return code SETIAP API DIPERIKSA — kegagalan API Windows dilaporkan
    lewat HRESULT/BOOL, BUKAN exception (dulu `except` saja → gagal
    senyap dan kode mengira per-monitor aktif padahal tidak)."""
    # 1) per-monitor v2
    try:
        _rc = int(windll.user32.SetProcessDpiAwarenessContext(_DPI_PMV2_CTX))
        if _rc != 0:            # BOOL nonzero = sukses
            return "per-monitor-v2"
    except (AttributeError, TypeError, ValueError):
        pass
    # 2) per-monitor v1
    try:
        _hr = int(windll.shcore.SetProcessDpiAwareness(
            _DPI_PER_MONITOR_AWARE))
        if _hr == 0:            # HRESULT S_OK
            return "per-monitor"
    except (AttributeError, TypeError, ValueError):
        pass
    # 3) system-aware (fallback Win7)
    try:
        if int(windll.user32.SetProcessDPIAware()) != 0:
            return "system"
    except (AttributeError, TypeError, ValueError):
        pass
    return ""


def _set_windows_dpi_awareness() -> str:
    """v3.9.46 — audit 66 temuan #2: pasang DPI-awareness process, TANPA
    argumen root — HARUS dipanggil SEBELUM tk.Tk() (dokumentasi Microsoft:
    default DPI proses ditetapkan sebelum HWND pertama dibuat; dulu
    dipanggil SETELAH root = tk.Tk() → jendela sudah terinisialisasi dgn
    DPI lama).

    v3.9.47 — OPT-IN: fungsi ini hanya dipanggil bila config.json key
    "DpiAware" == true (default false — ukuran tampilan pra-v3.9.46
    dipertahankan; lihat _config_dpi_aware).

    Juga memperbaiki NILAI: komentar lama mengklaim per-monitor sambil
    memanggil SetProcessDpiAwareness(1) — nilai 1 = SYSTEM-DPI-aware.
    Kini benar-benar per-monitor (context -4 → awareness(2) → system).
    No-op (return "") di Linux/macOS. Mode yang terpasang di-return utk
    dicatat di log."""
    if sys.platform != "win32":
        return ""
    try:
        import ctypes
    except ImportError:
        return ""
    try:
        with contextlib.suppress(Exception):
            # argtypes eksplisit: context adalah HANDLE (pointer-sized) —
            # tanpa ini int -4 dikonversi c_int 32-bit (tidak aman di x64)
            _fn = ctypes.windll.user32.SetProcessDpiAwarenessContext
            _fn.argtypes = [ctypes.c_void_p]
            _fn.restype = ctypes.c_int
        return _windows_dpi_awareness_chain(ctypes.windll)
    except Exception:
        # windll tak tersedia (Windows sangat tua / khusus) — aplikasi
        # tetap jalan (OS melakukan bitmap-scaling)
        return ""


def _config_dpi_aware() -> bool:
    """v3.9.47 → v3.9.48 — baca key "DpiAware" dari config.json.

    v3.9.48 — DEFAULT KINI TRUE (keluhan user: "kok program nya seperti
    tidak HD ya tampilan nya?"): proses DPI-unaware (default v3.9.47)
    selalu di-BITMAP-STRETCH Windows di layar scaling >100% → semua
    piksel direntangkan = KABUR. Kini default: proses DPI-aware =
    piksel 1:1 TAJAM, dgn ukuran fisik dipertahankan lewat KOMPENSASI
    GEOMETRI jendela (× fpixels/96 — StockMonitorApp.__init__) + tk
    scaling dari DPI monitor (v3.9.46) — kombinasi = tajam TANPA regresi
    ukuran yang dulu membuat v3.9.47 memilih opt-out. "DpiAware": false
    = opt-out eksplisit ke pipeline bitmap-stretch pra-v3.9.46 persis
    (kabur, ukuran identik piksel-ke-piksel — jalur darurat bila kompensasi
    tak cocok di mesin tertentu).

    Dibaca MENTAH (bukan lewat kelas Config — yang memvalidasi key
    wajib & bisa melempar RuntimeError): keputusan DPI harus tersedia
    SEBELUM tk.Tk() dan tak boleh tersandung masalah config lain
    (error config asli tetap dilaporkan app seperti biasa saat load
    pipeline). Penuh defensif: file hilang / JSON rusak / bukan dict /
    nilai bukan boolean true JSON → DEFAULT (True). STRICT `is True`
    (bukan bool()): string "false"/"true"/angka 1 tak sengaja ditulis
    user TIDAK dianggap aktif (bool("false") == True = jebakan klasik)
    — opt-in maupun opt-out harus boolean JSON eksplisit.
    Exception SPESIFIK (OSError + ValueError — cukup utk open+
    json.load: FileNotFoundError/PermissionError/JSONDecodeError/
    UnicodeDecodeError): bug kode lain tetap tersangkut crash
    handler main() (jujur), bukan ditelan senyap.
    """
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return True
        return data.get("DpiAware", True) is True
    except (OSError, ValueError):
        return True


def _apply_windows_tk_scaling(root: tk.Tk) -> None:
    """v3.9.46 — pasang tk scaling dari DPI aktual (dipisah dari
    _set_windows_dpi_awareness karena butuh root HIDUP; dipanggil SETELAH
    tk.Tk() dibuat). No-op di non-Windows.

    v3.9.47 — OPT-IN: hanya dipanggil bila config "DpiAware" == true
    DAN awareness berhasil terpasang (_dpi_mode != "") — tanpa itu,
    tk scaling TIDAK disentuh sama sekali (pipeline ukuran lama).
    """
    if sys.platform != "win32":
        return
    try:
        dpi = root.winfo_fpixels("1i")  # piksel per inci fisik
        if dpi > 0:
            root.tk.call("tk", "scaling", dpi / 72.0)
    except Exception:
        pass


def main():
    # v3.9.42 — audit 61-c/61-d (F1 P2): startup TANPA try/except +
    # MULAI.bat memakai pythonw (tanpa konsol) → error sebelum redirect
    # stderr internal membuat aplikasi "tidak terbuka" TANPA pesan apa
    # pun (mati senyap). Kini: traceback ditulis ke crash.log (di samping
    # config.json — file satu-satunya jejak saat tanpa konsol) + dialog
    # ramah; `raise` tetap dijaga supaya exit code ≠ 0 (MULAI.bat
    # memakainya utk fallback python dgn traceback di konsol).
    root = None
    try:
        # v3.9.47 → v3.9.48 — DPI-AWARE KINI DEFAULT (fix "tampilan tidak
        # HD" — proses DPI-unaware selalu di-bitmap-stretch Windows di
        # layar scaling >100% = KABUR): "DpiAware" default TRUE = piksel
        # 1:1 tajam (SEBELUM jendela pertama, per dok Microsoft — audit
        # #2 v3.9.46) + tk scaling dari DPI monitor; REGRESI UKURAN
        # v3.9.46 dijawab KOMPENSASI GEOMETRI di StockMonitorApp.__init__
        # (jendela × fpixels/96 → ukuran FISIK = tampilan lama).
        # "DpiAware": false = opt-out eksplisit → TIDAK memanggil API
        # awareness sama sekali + TIDAK menyentuh tk scaling = pipeline
        # bitmap-stretch pra-v3.9.46 persis (kabur, ukuran lama).
        _dpi_mode = ""
        if _config_dpi_aware():
            _dpi_mode = _set_windows_dpi_awareness()
            if _dpi_mode:
                print(f"[DPI] Windows DPI awareness: {_dpi_mode} "
                      "(mode tajam 'DpiAware' default — ukuran fisik "
                      "dipertahankan via kompensasi geometri; CTRL+Scroll "
                      "= zoom 50–200%)")
        root = tk.Tk()
        if _dpi_mode:
            _apply_windows_tk_scaling(root)
        StockMonitorApp(root)
        root.mainloop()
    except Exception:
        import traceback
        tb = traceback.format_exc()
        # crash.log di sebelah config.json (pythonw: tanpa konsol — file
        # satu-satunya jejak; pola suppress = repo, jangan masking error
        # asli dgn exception kedua saat crash handler sendiri bermasalah).
        # v3.15 — crash.log kini APPEND ber-timestamp (dulu write_text
        # menimpa: crash beruntun saling menimpa jejak). base eksplisit —
        # setup_diagnostics bisa belum jalan (kegagalan pra-__init__).
        with contextlib.suppress(Exception):
            log_crash("STARTUP main() — aplikasi gagal memulai", tb,
                      base_dir=CONFIG_PATH.parent)
        with contextlib.suppress(Exception):
            if root is None or not root.winfo_exists():
                root = tk.Tk()
                root.withdraw()
            from tkinter import messagebox
            messagebox.showerror(
                "Stock Monitoring — Gagal Memulai",
                "Terjadi error saat memulai aplikasi.\n\n"
                "Detail tersimpan di crash.log:\n" + tb[-600:])
        raise


if __name__ == "__main__":
    main()
