"""
deviasi_view.py — Wide matrix Deviasi GR/PCS: 1 baris per (Barang × Resto) sekitar
Tanggal H (kolom SO/In H-2…H+2) + analisa anomali kolom CEK.

TABEL DATAR PER-BARIS — TANPA merge-vertikal (paritas file Excel user: 0 merged
cell): Nama Barang diulang tiap baris; kelompok barang tetap kontigu (sort
default Nama Barang lalu |Deviasi| menurun). v3.11.30 — RANK DIHAPUS TOTAL
dari kolom CEK (user: "hapus aja rank dari kolom cek di tab deviasi gr dan
deviasi pcs"): sel CEK kini murni label anomali + segmen analisa (mis.
"Turun Drastis · Beda dari Resto Lain (Surplus · 18/20 resto lain Defisit)").
Era segmen "Rank N" (v3.11.27-29) ditutup.

KOLOM CEK — SEMUA label anomali terpicu digabung ' · ' (urutan = prioritas):
  Promix 04 → RI Balancing → Kosong (AKTIF) → Non Aktif (Masih Stok) →
  Beda Tanggal → Hitung Manual → Hilang dari Pencatatan → Turun Drastis →
  Turun Drastis (SO Tidak Diinput) → Naik Drastis → Shift Deviasi →
  ACR to BOM → BOM 0
- Promix 04: SOURCE DATA rekap SO ≠ "input so harian" (SO turunan sistem).
- RI Balancing: ada dokumen IN yang periode PO-nya di luar periode bisnis RI (doc_codes).
- Kosong (AKTIF): barang AKTIF & SO(H)<0 (stok fisik minus) · Non Aktif (Masih
  Stok): barang NON AKTIF & SO(H)>0 (master data kronis) — v3.13.0 pecahan
  label lama "Kosong/Non Aktif" (dua anomali beda kelas kini punya label,
  warna & filter sendiri).
- Beda Tanggal: In_H>0 & SO_H<SO_H-1 & BK_H=0 (port cabang-1 formula LET
  sheet user; BK = 8.BARANG KELUAR). v3.13.0 — cabang-2 (SO naik >ambang
  tanpa kiriman) DIGABUNG ke Naik Drastis: satu ambang configurable (dulu
  dobel label + 50% hardcode di cabang-2).
- Hitung Manual: W = SO(H-1)+In_H−BK_H−Out_H; |SO_H−W|/|W| > 1,3 (W=0 → SO_H≠0).
- Hilang dari Pencatatan: SO(H-1)>0, SO(H) tercatat NOL persis, tanpa mutasi
  IN/OUT/BK — v3.13.0 MENGECUALIKAN Turun Drastis (nested; dulu dobel label).
- Turun Drastis: SO_H<ambang%·SO_H-1 & baris SO(H) TERCATAT (penurunan NYATA;
  default 50% — SharedDrastisAmbang). Turun Drastis (SO Tidak Diinput):
  syarat turun sama TAPI baris 1.SO di H TIDAK ada (pivot fill 0 → drop
  palsu 100%) — v3.13.0 DIBEDAKAN (data-quality, merah lebih muda).
  Naik Drastis: SO_H>(1+ambang%)·SO_H-1.
- Shift Deviasi (v3.18.1 — engine anomali_shift, SAMA dgn tab 🚨 Radar
  Anomali): pergeseran LEVEL |deviasi| harian per pasangan × satuan —
  median level pasca-shift ≥ ×2 median baseline & bertahan ≥2 hari di
  level baru (spike 1 hari/pemulihan tak berlabel); satu-satunya label
  yang menilai SERI DEVIASI lintas tanggal (label lain SO/stok per-
  hari). Segmen detail: "Level ×N tgl X (baseline → level · n hari ·
  cocok IN q)" — kecocokan kiriman IN ±1 hari ≈ Δ (pola cut-off).
- ACR to BOM: |Deviasi| > ambang% × Total ACR (default 80; spinbox GR & PCS
  sinkron — SharedACRThreshold, settings.json). BOM 0: Total ACR=0 & SO(H)>0.

SEGMEN ANALISA TAMBAHAN di teks CEK (bergabung ' · '):
- Lalu→kini: Peningkatan/Penurunan Qty ±p% / Berubah Arah — pembanding
  |Deviasi(H)| vs |Dev bulan lalu| (selisih kecil = Stabil). v3.13.0 —
  label menyebut basis QTY eksplisit (kolom % tab 💰 Nominal Deviasi
  berbasis NOMINAL Rp — dua angka bisa berbeda arah, kini tak tertukar).
- COM Tinggi (+x) / COM Rendah (−x): d(H)=COM−ACR melampaui median historis
  ± ambang% × |median| per PASANGAN×SATUAN (v3.13.0 — kunci satuan; dulu
  GR+PCS dijumlahkan lintas satuan) — default 90 (v3.11.30 user: "Default
  90% aja";
  SharedComAmbang; modul com_analisa). Sel CEK baris ber-segmen COM DIWARNAI
  (tinggi rose #be123c / rendah teal #0f766e — tag cell CEK, Tk 9; fallback
  Tk 8: tag baris bila tanpa label utama) + ganti ambang = LANGSUNG apply
  (spinbox → listener → invalidasi cache pivot → re-render).
- Beda dari Resto Lain (v3.11.30 — DATA SAAT INI, TANPA file bulan lalu —
  user: "deviasi yang beda sendiri misal nilainya negatif padahal dalam
  1 grup nama barang dominan positif"): arah deviasi resto MINORITAS dalam
  grup Nama Barang (≥3 baris) — berlawanan ≥ 3× searah DAN ≥2 berlawanan
  di antara pembanding deviasi-nonzero (0/NaN netral); label "(Surplus ·
  18/20 resto lain Defisit)".
- Potensi PO belum dibuat: suplai rekap masuk tanpa penerimaan sistem
  (po_keterangan) — v3.13.0: detail IN kosong → status footer menyatakan
  "tak bisa diverifikasi" (bukan lenyap senyap).

LAIN-LAIN: Dev. Bulan Lalu = nilai ASLI bertanda dari file deviasi resmi (minggu
menyesuaikan H) · Nominal = Harga 41.09 × Deviasi · satuan GR vs non-GR ·
SharedTanggalH (input H hanya di tab GR, PCS ikut; default {7,14,25}) +
SharedPivotCache · minus merah per-cell · highlight Deviasi & SO_H · filter
KATEGORI/AKTIF/⧩ · ✓ follow-up · double-click → popup per tanggal
(deviasi_popup.py; label CEK pertama → warna baris; async + lazy refresh).
"""
import contextlib
import tkinter as tk
from collections.abc import Callable

# v3.23.0 — RE-EXPORT jaga-jalur-lama: nama berikut kini hidup di
# src/business (engine murni); pemanggil lama (suite Tk, test,
# modul sejenis) masih mengimpornya via modul ini — dilindungi
from pathlib import (
    Path,
)
from tkinter import messagebox, ttk
from typing import ClassVar

import pandas as pd

# FIX 6d1-06 — logger modul: kegagalan pivot_table tidak lagi ditelan
# senyap (kelas pola berulang #5) — penyebab di-log sebelum re-raise ke
# jalur on_error run_async.
from ..business import shared_state as _shared_state

# v3.17.0 — load_kronis_threshold/save_kronis_threshold DIHAPUS bersama
# anak tab 'Analisa Kronis' (user: "hapus aja tab analisa kronis dan dead
# code nya hapus") — konsumen satu-satunya adalah app.py pra-pipeline.
from ..business.deviasi_engine import (
    _LOG,
    DeviasiEngineMixin,  # v3.23.0 — engine murni (DECOUPLING P1)
    _cek_label_hit,
    _fmt_selisih_gap,
)
from ..business.shared_state import (
    _SETTINGS_BASE,
    SharedACRThreshold,
    SharedCekRingkas,
    SharedComAmbang,
    SharedDrastisAmbang,
    SharedKategori,
    SharedManualAmbang,
    SharedPivotCache,
    SharedSaldoSistemMode,
    SharedTanggalH,
)


# v3.23.0 — WRAPPER path-aware: engine hidup di src.business.shared_state,
# TAPI path settings dibaca dari NAMESPACE MODUL INI (kontrak lama: test
# suite & pemanggil mem-patch ``deviasi_view.acr_settings_path`` utk
# isolasi tmp — lihat test_ui_redesign §31/§68/§96). Perilaku default
# (tanpa patch) IDENTIK dengan business.
def acr_settings_path():
    return _shared_state.acr_settings_path()


def load_acr_threshold():
    return _shared_state.load_acr_threshold(p=acr_settings_path())


def save_acr_threshold(pct: float) -> None:
    _shared_state.save_acr_threshold(pct, p=acr_settings_path())


def load_com_ambang():
    return _shared_state.load_com_ambang(p=acr_settings_path())


def save_com_ambang(pct: float) -> None:
    _shared_state.save_com_ambang(pct, p=acr_settings_path())


def load_saldo_sistem_mode():
    return _shared_state.load_saldo_sistem_mode(p=acr_settings_path())


def save_saldo_sistem_mode(mode: str) -> None:
    _shared_state.save_saldo_sistem_mode(mode, p=acr_settings_path())


def load_cek_ringkas():
    return _shared_state.load_cek_ringkas(p=acr_settings_path())


def save_cek_ringkas(on: bool) -> None:
    _shared_state.save_cek_ringkas(on, p=acr_settings_path())


def load_drastis_ambang():
    return _shared_state.load_drastis_ambang(p=acr_settings_path())


def save_drastis_ambang(pct: float) -> None:
    _shared_state.save_drastis_ambang(pct, p=acr_settings_path())


def load_manual_ambang():
    return _shared_state.load_manual_ambang(p=acr_settings_path())


def save_manual_ambang(val: float) -> None:
    _shared_state.save_manual_ambang(val, p=acr_settings_path())


def load_h_preset():
    return _shared_state.load_h_preset(p=acr_settings_path())


def save_h_preset(h) -> None:
    _shared_state.save_h_preset(h, p=acr_settings_path())
from ..config import (
    app_base_dir as _app_base_dir,
)
from ..pipeline.helpers import (
    norm_nama_barang_key,
    norm_nama_resto_key,
)
from .anomali_shift import (
    detect_shift_anomalies,
    shift_segment_text,
)
from .cek_filter import (  # v3.19.1 — filter CEK multi-pilih (match-ANY)
    TANPA_CEK,
    CekFilterBar,  # v3.18.7 — pindahan utuh ke cek_filter (anti import
    #  melingkar deviasi_view ↔ cek_filter)
    cek_label_hit,
)
from .cell_tooltip import CellTooltip  # v3.11.47 — hover tooltip kolom CEK
from .com_analisa import (
    COM_RENDAH_LABEL,
    COM_TINGGI_LABEL,
    com_gap_map,
)
from .doc_codes import (
    ri_balancing_docs,
)
from .followup import (
    CHECK_OFF,
    CHECK_ON,
    FollowUpStore,
    row_fingerprint,
)
from .nominal_common import (  # v3.9.34 — Nominal; v3.9.51 — Rp; v3.9.53 — lalu file
    _norm_name_lalu,
    _norm_resto_lalu,
    _norm_sat_lalu,
    dev_lalu_qty_map,  # v3.9.53 — Dev. Bulan Lalu kuantiti dari FILE deviasi
    fmt_rp_cell,
    lalu_fallback_keys,
    lookup_harga_pair,
)
from .po_keterangan import (
    POTENSI_PO_LABEL,
    potensi_po_map,
    potensi_po_verifiable,
)
from .theme import (
    C_ACCENT,
    C_BG,
    C_CARD,
    C_HEADER,
    C_TEXT_MUTED,
    ROW_EVEN,  # v3.9.72 — FIX 4: zebra dari konstanta tema (bukan hex)
    ROW_ODD,  # v3.9.72 — FIX 4: idem
    font,
    register_find_tags,
)
from .widgets import (
    CELL_TAGS_SUPPORTED,
    KATEGORI_BLANK_LABEL,  # v3.9.45 — entry khusus baris tanpa kategori master
    KATEGORI_DEFAULT_LABEL,  # v3.9.49 — entry gabungan default (rekap)
    Card,
    ColumnManager,
    EmptyState,
    GhostButton,
    HeaderFilterGroup,
    HeadingTintOverlay,  # v3.9.51 — strip warna header kolom In (kiriman)
    LegendRow,
    LoadingOverlay,
    TableExpander,
    _set_sort_arrow,  # v3.9.33 — AUDIT FIX (48-d): pasang ulang panah sort
    apply_cell_tag,
    apply_col_sel_restore,  # v3.9.66 — filter persisten antar sesi
    attach_clone_filters,
    auto_fit_columns,
    autofit_tree_once,  # v3.9.55 — F8: auto-fit sekali per muat data
    col_sel_to_json,  # v3.9.66 — filter persisten antar sesi
    enable_col_resize,
    enable_multi_select,
    filter_disp_mask,
    fmt_int_id,
    identify_to_column,
    insert_tree_items,
    kategori_blank_mask,
    kategori_filter_mask,
    kategori_has_default_values,  # v3.9.49 — entry default hanya bila ada di data
    kategori_passthrough,
    open_tree_maximized,
    reset_autofit_once,  # v3.9.55 — F8
    run_async,
    sort_tree_by_column,  # v3.9.68 — pesan jujur 0-baris (⧩ kosong)
    zero_row_filter_message,
)

ANALISA_ARAH_TXT = DeviasiEngineMixin.ANALISA_ARAH_TXT
ANALISA_NAIK_TXT = DeviasiEngineMixin.ANALISA_NAIK_TXT
ANALISA_TURUN_TXT = DeviasiEngineMixin.ANALISA_TURUN_TXT
COLUMNS = DeviasiEngineMixin.COLUMNS
HIGHLIGHT_BG = DeviasiEngineMixin.HIGHLIGHT_BG
HIGHLIGHT_COLS = DeviasiEngineMixin.HIGHLIGHT_COLS
_ANALISA_PCT_RE = DeviasiEngineMixin._ANALISA_PCT_RE
_CEK_CHECK_LABELS = DeviasiEngineMixin._CEK_CHECK_LABELS
_CEK_FILTER_LABELS = DeviasiEngineMixin._CEK_FILTER_LABELS
_LALU_TOL_ABS = DeviasiEngineMixin._LALU_TOL_ABS
_LALU_TOL_REL = DeviasiEngineMixin._LALU_TOL_REL
class DeviasiView(DeviasiEngineMixin, tk.Frame):
    """Wide matrix view untuk DEVIASI GR/PCS.

    satuan_mode: "GR" → hanya SATUAN=GR
                 "PCS" → SATUAN selain GR (PCS, BOTOL, dll)
    """



    # v3.9.61 — SEKAT WARNA KELOMPOK DIHAPUS (user: "hilangkan warna "
    # "untuk sekat visual tiap grup nama barang pada tab deviasi gr dan "
    # "deviasi pcs"): era v3.9.49-60 memakai pita latar grp0/grp1 bergantian
    # per kelompok Nama Barang (terakhir putih ↔ #9aa7b9). Kini baris
    # SELURUHNYA latar seragam (putih) — nama barang tetap PER-BARIS di
    # tiap baris (v3.9.60), kelompok tetap KONTIGU (sort default by
    # Nama Barang), pewarnaan afektif tersisa hanya teks fg (minus
    # merah/nol abu/label CEK) + highlight kolom Deviasi/SO_H. Konstanta
    # GRP_TAG_COLORS/_GRP_TAGS dan mesin _reapply_group_merge dihapus.

    # v3.12.3 — KONFIRMASI UNCHECK ✓ (user: "ada keterangan di tab deviasi
    # pcs dan deviasi gr kalau row ini sudah masuk follow up gak? buat aja
    # kecentang ya di tab deviais pcs dan gr nya dan ada konfirmasi misal
    # aku uncek jaga jaga misal gak sengaja pencet uncek"): klik sel ✓ pada
    # baris yang SUDAH terpantau meminta konfirmasi dulu (askyesno — pola
    # _on_clear followup_view) supaya uncek tak sengaja tidak serta-merta
    # menghapus entri dari followup.json. Mencentang (☐→☑) TIDAK
    # dikonfirmasi. Matikan lewat instance attr (test/programmatic):
    # ``view.confirm_unfollow = False``.
    confirm_unfollow: ClassVar[bool] = True

    # v3.11.27 — MERGE-VERTIKAL DIBUBARKAN TOTAL (user: "ternyata jadi
    # jelek ketika merger vertical, sekarang gak perlu merger vertical
    # kembali menjadi awal aja"): seluruh era merge (v3.11.15-26 — TIGA
    # kolom merge sejajar · merge statis head-only ala Rincian PO ·
    # anotasi ↳ di sel Nama Barang · struktur induk-anak) dibongkar.
    # Tabel kembali DATAR PER-BARIS penuh (paritas Excel user — 0 merged
    # cell): Nama Barang per-baris (Opsi A v3.11.19 tetap), CEK per-baris
    # (label barisnya sendiri + segmen analisa). Konstanta MERGE_COLS dan
    # mesin _static_merge_layout DIHAPUS; RAW tetap utuh di
    # _row_snaps/_cek_map.
    # v3.11.30 — segmen "Rank N" DIHAPUS TOTAL dari CEK (user: "hapus
    # aja rank dari kolom cek") — _CEK_RANK_PREFIX/_CEK_RANK_RE dan
    # _grank_map dibubarkan bersama seluruh jalur rank.

    # v3.9.51 — kolom In (kiriman — BUKAN kolom Stock/SO): header diberi
    # strip warna (user: "Header In_13 atau In 15 (Jika H = 14 contoh
    # nya) diberi warna beda biar aku tau itu bukan kolom Stock") —
    # HeadingTintOverlay (widgets) karena ttk tak punya bg per-heading.
    IN_COLS = ("In_H-1", "In_H", "In_H+1")
    IN_HEADER_COLOR = "#0e7490"   # teal-700 — beda dari latar heading & amber Deviasi/SO_H





    # FIX 6d1-02 — counter load_data aktif (CLASS-level, dibagi antar
    # instance GR & PCS yang sama-sama berlangganan SharedTanggalH).
    # load_data memanggil _h_state.set(default-H-baru) SEBELUM filter
    # kategori/kolom/aktif di-reset → listener _on_shared_h_changed
    # (milik instance INI dan instance SAUDARA) me-render dengan state
    # filter LAMA → tabel kosong transien + status salah, lalu render
    # kedua dari akhir load_data (render ganda). Saat counter > 0 listener
    # hanya mensinkronkan state (chip/entry/cache) TANPA refresh — SATU
    # render benar di akhir load_data tiap view (pola antre _pending_sort).
    _load_depth = 0

    def __init__(self, parent, satuan_mode: str = "GR",
                 go_to_proses: Callable | None = None,
                 followup_store: FollowUpStore | None = None,
                 shared_cache: SharedPivotCache | None = None,
                 h_state: SharedTanggalH | None = None,
                 h_editable: bool = True,
                 acr_state: SharedACRThreshold | None = None,
                 com_state: "SharedComAmbang | None" = None,
                 saldo_sistem_state: "SharedSaldoSistemMode | None" = None,
                 lalu_provider: Callable | None = None,
                 drastis_state: "SharedDrastisAmbang | None" = None,
                 manual_state: "SharedManualAmbang | None" = None,
                 kategori_state: "SharedKategori | None" = None,
                 cek_ringkas_state: "SharedCekRingkas | None" = None):
        super().__init__(parent, bg=C_BG)
        self.data: pd.DataFrame | None = None
        self.in_detail: pd.DataFrame | None = None   # v3.9.23 (poin 6)
        self._ri_bal_cache = None   # v3.9.23 — (df-id, h) → pasangan RI Bal
        self.satuan_mode = satuan_mode
        # v3.9: H dibagi GR & PCS — sumber nilai = SharedTanggalH bila ada
        self._h_state = h_state
        self._h_editable = h_editable
        # v3.9.22: fallback 26 (dynamics: di-reset oleh load_data ke
        # tanggal SO nonzero terakhir — lihat _default_h_from_data)
        self.tanggal_h = h_state.h if h_state is not None else 26
        # v3.9.21 — ambang ACR to BOM dibagi GR & PCS (persen |Deviasi| vs
        # Total ACR); tanpa acr_state (standalone/test) → 80.0.
        self._acr_state = acr_state
        self.acr_threshold = acr_state.pct if acr_state is not None else 80.0
        # v3.11.12 — ambang COM Tinggi/Rendah dibagi GR & PCS (persen
        # selisih-dari-median — user: "set 50% > atau <"); tanpa
        # v3.11.30 — standalone (tanpa com_state) → 90.0 (user:
        # "Default 90% aja"; dulu 50.0).
        self._com_state = com_state
        self.com_ambang = (com_state.pct if com_state is not None
                           else 90.0)
        # v3.11.40 — MODE SALDO SISTEM dibagi GR & PCS (user: "2 mode
        # saldo sistem — default 42.17 folder / opsi pivot saldo akhir").
        # Pola SharedComAmbang: state bersama → listener kedua tab +
        # persist ke settings.json. Override file 42.17 hidup di pivot
        # ter-cache → ganti mode = invalidasi cache + recompute.
        self._saldo_sistem_state = saldo_sistem_state
        self.saldo_sistem_mode = (saldo_sistem_state.mode
                                  if saldo_sistem_state is not None
                                  else "4217")
        # v3.11.56 — U6: ambang Drastis/Manual dibagi GR & PCS (dulu
        # hardcoded 50/1.3 di compute CEK — kini paritas ACR/COM:
        # spinbox kartu Filter + kartu pra-pipeline tab Proses + persist
        # settings.json; ganti = invalidasi cache + recompute kedua tab).
        self._drastis_state = drastis_state
        self.drastis_pct = (drastis_state.pct if drastis_state is not None
                            else 50.0)
        self._manual_state = manual_state
        self.manual_ratio = (manual_state.val if manual_state is not None
                             else 1.3)
        # v3.20.0 — MODE TAMPILAN CEK dibagi GR & PCS (user: "isi dari
        # kolom Cek apakah tidak terlalu panjang jika dimerger semua
        # temuan nya jadi 1 baris gitu? atau ada opsi lain? Cari opsi
        # terbaik ya"): True (DEFAULT) = sel CEK 'label utama +n'
        # (badge jumlah temuan lain); False = teks gabungan utuh ' · '
        # (perilaku lama). HANYA display — ganti mode TANPA invalidasi
        # pivot cache (re-render dari cache; _cek_map RAW tak berubah).
        # Tanpa state (standalone/test) → load_cek_ringkas() (settings
        # persist; default True).
        self._cek_ringkas_state = cek_ringkas_state
        self.cek_ringkas = (cek_ringkas_state.on
                            if cek_ringkas_state is not None
                            else load_cek_ringkas())
        # v3.11.56 — U2: permintaan fokus pasangan deep-link (context menu
        # "Buka di Deviasi GR" dari tab lain — app._go_to_deviasi →
        # focus_pair); dikonsumsi render_done SETELAH baris ter-insert.
        # _pending_focus_st = snapshot filter ⧩ AKTIF saat request dibuat —
        # GUARD: render dgn state filter LAMA (refresh yang mengantre
        # sebelum focus_pair memasang filter) TIDAK boleh mengkonsumsi
        # request (hasil test Xvfb: render #1 filter basi memakan request,
        # render #2 (filter benar) tak lagi memilih baris).
        self._pending_focus: tuple | None = None
        self._pending_focus_st: dict | None = None
        # v3.9.53 — Dev. Bulan Lalu: provider FILE deviasi resmi (app
        # meneruskan komparasi_view._file_df — pola lalu_provider
        # nominal_resto v3.9.36). None (standalone/test) → kolom '-' jujur.
        # File berganti → app memanggil on_lalu_file_changed (clear cache +
        # refresh — lihat _on_dev_file_loaded).
        self._lalu_provider = lalu_provider
        self._cached_pivot = None
        self._cached_h = None
        self._shared_cache = shared_cache   # dibagi GR & PCS (v3.3)
        # v3.9.34 — kolom Nominal: harga 41.09 + peta rasio dari pipeline
        # (audit_result['harga_map'] / ['konversi_map'] — diteruskan app
        # lewat load_data). Cache (barang, satuan) → harga_norm dibangun
        # sekali per data di _compute_pivot (reset di load_data — pola
        # _aktif_lookup).
        self.harga_map: dict = {}
        self.konversi_map: dict | None = None
        self._harga_pair_cache: dict | None = None
        self._aktif_lookup = {}
        # v3.9.13: lookup KATEGORI per barang (pola _aktif_lookup) + seleksi
        # combobox KATEGORI (None = "Semua" = tanpa filter).
        self._kategori_lookup = {}
        self._kategori_sel: str | None = None
        # v3.18.6 — seleksi kategori DIBAGI dgn tab satuan-saudara & tab 🚨
        # Radar Anomali (SharedKategori — pola SharedTanggalH): ganti
        # kategori di salah satu tempat → ketiga tempat mengikuti.
        self._kategori_state = kategori_state
        if kategori_state is not None:
            kategori_state.subscribe(self._on_shared_kategori_changed)
        # v3.9.49 — filter AKTIF/NON (pindahan dari kolom tabel;
        # None = "Semua" = tanpa filter).
        self._aktif_sel: str | None = None
        # v3.19.1 — filter helper CEK MULTI-PILIH (label ringkasan tanpa
        # angka — match-ANY; None = tanpa filter = semua baris lolos).
        self._cek_sel: set[str] | None = None
        self.go_to_proses = go_to_proses
        self._busy = False
        self._pending = False
        self._dirty = False                # lazy refresh (v3.2)
        self.store = followup_store       # shared FollowUpStore (v3.2)
        self._fp_map: dict[str, str] = {}     # iid → fingerprint
        self._row_snaps: dict[str, dict] = {}  # iid → snapshot raw (v3.2)
        # v3.11.15 — iid → teks CEK utuh (RAW — label gabung ' · '):
        # sumber kanonik sort kolom CEK · filter clone ⛶ · auto-fit.
        # v3.11.30 — RANK DIHAPUS TOTAL dari CEK (user) — _grank_map
        # (rank kelompok era v3.11.16-29) dibubarkan bersama segmennya.
        # v3.20.0 — tetap RAW di mode Ringkas (tooltip/sort/parser ▲▼
        # membaca teks utuh); teks DISPLAY ringkas hidup di
        # _cek_disp_map (dibangun _prepare_rows per render).
        self._cek_map: dict[str, str] = {}
        # v3.20.0 — iid → teks CEK DISPLAY (ringkas 'label +n' atau utuh
        # sesuai mode) — sumber auto-fit pengukuran lebar + nilai filter
        # clone ⛶ (WYSIWYG).
        self._cek_disp_map: dict[str, str] = {}
        # v3.9.2: minus merah PER CELL (Tk 9 `tag cell`) — fallback Tk 8:
        # tag per baris (perilaku lama)
        self._cell_tags = CELL_TAGS_SUPPORTED
        self._neg_cells: list = []   # [(iid, 'Deviasi')] — dipasang ulang
                                     # setelah insert / sort / clone
        self._zero_cells: list = []  # [(iid, 'Deviasi')] deviasi == 0
        # v3.11.30 — sel CEK baris ber-segmen COM Tinggi/Rendah diwarnai
        # (user: "kasih warna com tinggi atau com rendah") — tag cell
        # (Tk 9), dipasang ulang pasca sort/clone (pola _neg_cells).
        self._com_tinggi_cells: list = []   # [(iid, 'CEK')]
        self._com_rendah_cells: list = []   # [(iid, 'CEK')]
        # v3.23.19 — RESTORE RESTO KHUSUS DRIVEN-CONFIG (user: "tambahkan
        # fitur highlight nama resto ... config di awal supaya aku bisa
        # pilih resto mana yang mau aku highlight"): sel Resto resto
        # terpilih self.resto_highlight (mixin default frozenset() —
        # Tk tanpa config → kosong = polos v3.23.17–18; engine kini
        # meng-emisi payload 'resto_khusus_cells' bila set terisi).
        # Dipasang ulang pasca sort/clone (pola _neg_cells).
        self._resto_khusus_cells: list = []   # [(iid, 'Resto')]
        # v3.9.18 — highlight kolom Deviasi & SO_H. FIX 35-b (audit 34-b
        # RISK-1): WAJIB diinisialisasi di __init__ — _sort_by /
        # _reapply_cell_tags bisa jalan SEBELUM render pertama (clone ⛶ /
        # pemanggil program) → AttributeError di Tk 9 tanpa ini.
        self._hl_cells: list = []
        self._tnum = None                 # cache pd.to_numeric(Tanggal)
        self._tnum_data = None             # FIX D-01: identitas objek data milik _tnum
        # FIX B-08 (audit 2-b): sort saat render batch → ANTRE (bukan dibuang
        # senyap) — pola _pending_sort komparasi/laporan v3.9.5.
        self._pending_sort = None
        # v3.9.33 — AUDIT FIX (48-d HIGH / P0) -------------------------------
        # Clone ⛶ basi: window clone memegang SALINAN baris saat dibuka
        # (iid identik dgn tabel utama). Saat view re-render, _fp_map/
        # _row_snaps DIGANTI → klik ✓ / double-click di clone lama
        # men-toggle pasangan SALAH (persist followup.json) & membaca
        # snapshot H salah. Kini: (1) setiap re-render MENUTUP semua
        # clone hidup, (2) generasi render dicatat di tree clone saat
        # dibuka — handler ✓/double-click mengabaikan clone generasi
        # lama (defense-in-depth).
        self._render_gen = 0
        self._clone_wins: list = []

        self._build_ui()
        self._setup_tags()
        # v3.9.33 — AUDIT FIX (48-e P1): sinkron ✓ lintas tab — baris
        # ditambah/dikeluarkan dari tab ☑ Follow Up (atau tab GR↔PCS)
        # memperbarui sel ✓ di sini TANPA re-render penuh (dulu sel
        # basi ☑ bertahan sampai render berikutnya). add_listener
        # idempoten (bound method dicek ==).
        if self.store is not None:
            self.store.add_listener(self._on_followup_store_changed)
        if self.data is not None:
            self._refresh()
        else:
            self._show_empty()

    # =========================================================================
    # UI BUILD
    # =========================================================================
    def _build_ui(self):
        mode_label = "GR" if self.satuan_mode == "GR" else "PCS / non-GR"

        # --- Empty state ---
        self.empty = EmptyState(
            self, title=f"Belum ada data Deviasi {mode_label}",
            cta_text="Jalankan Pipeline",
            on_cta=lambda: self.go_to_proses() if self.go_to_proses else None)
        self.empty.pack(fill="both", expand=True, padx=12, pady=12)

        # --- Konten utama ---
        self.content = tk.Frame(self, bg=C_BG)

        # (v3.2) KPI row DIHAPUS — tabel kini lebar & besar; ringkasan
        # (baris · total deviasi · anomali CEK) ada di status footer.

        # --- Filter card ---
        # v3.9: H diatur di tab GR (edit) / tab PCS chip read-only
        fcard = Card(self.content, title="Filter")
        fcard.pack(fill="x", padx=12, pady=(12, 0))
        self._fcard = fcard
        fbody = fcard.body()

        r0 = tk.Frame(fbody, bg=C_CARD)
        r0.pack(fill="x")
        # v3.5: RESTO combo DIHAPUS (duplikat → filter header kolom Resto ⧩)
        tk.Label(r0, text="TANGGAL H", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8, "bold")).pack(side="left")
        if self._h_editable:
            self.tanggal_h_var = tk.StringVar(value=str(self.tanggal_h))
            tanggal_h_entry = ttk.Entry(r0, textvariable=self.tanggal_h_var,
                                        width=6)
            tanggal_h_entry.pack(side="left", padx=(6, 8))
            tanggal_h_entry.bind("<Return>",
                                 lambda e: self._on_tanggal_h_change())
            GhostButton(r0, text="Apply H",
                        command=self._on_tanggal_h_change).pack(
                side="left", padx=(0, 8))
            # v3.11.11 — petunjuk default otomatis (user: "nilai H bisa gak
            # detect tanggal terdekat?"): default = hari SO standar terdekat
            # {7,14,25} dari tanggal SO terakhir data (28→25, 20→14).
            tk.Label(r0, text="default: hari SO standar terdekat (7/14/25)",
                     bg=C_CARD, fg=C_TEXT_MUTED, font=font(7)).pack(
                side="left", padx=(0, 18))
        else:
            # v3.9: tab PCS tidak punya input H — chip read-only yang ikut
            # berubah saat H di-apply di tab Deviasi GR
            self._h_chip_var = tk.StringVar(value=str(self.tanggal_h))
            chip = tk.Frame(r0, bg="#f1f5f9", highlightbackground="#e2e8f0",
                            highlightthickness=1)
            chip.pack(side="left", padx=(6, 18))
            tk.Label(chip, textvariable=self._h_chip_var, bg="#f1f5f9",
                     fg=C_ACCENT, font=font(11, "bold")).pack(
                side="left", padx=(10, 0), pady=(2, 3))
            # v3.9.33 — AUDIT FIX (48-f UX): chip H read-only kini ber-
            # petunjuk di mana mengubahnya (dulu angka H berdiri sendiri
            # tanpa penjelasan — user tidak tahu harus ke tab GR).
            tk.Label(chip, text="· atur di 📦 Deviasi GR", bg="#f1f5f9",
                     fg=C_TEXT_MUTED, font=font(8)).pack(
                side="left", padx=(4, 10), pady=(2, 3))
        GhostButton(r0, text="✕ Reset Filter",
                    command=self._reset_filter).pack(side="left")

        # v3.9.13 — filter KATEGORI (user: "tambah filter kategori di tab
        # deviasi pcs dan gr"); diterapkan POST-PIVOT di _prepare_rows
        # supaya SharedPivotCache GR+PCS tetap dihitung 1×.
        # v3.9.49 — lebar combo dinaikkan (label entry gabungan default
        # kategori Rekap Mentah panjang: 'COM DEVIASI - RESTO + Biaya
        # Packaging - RESTO'). v3.9.55 — label gabungan kini RINGKA
        # 'Deviasi (COM + Packaging)' (user: "tambah kategorinya jadi 2 aja
        # dan default Deviasi") → lebar 34 cukup utk label + nilai DBS
        # terpanjang.
        r0b = tk.Frame(fbody, bg=C_CARD)
        r0b.pack(fill="x", pady=(6, 0))
        tk.Label(r0b, text="KATEGORI", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8, "bold")).pack(side="left")
        self._kategori_var = tk.StringVar(value="Semua")
        self._kategori_combo = ttk.Combobox(
            r0b, textvariable=self._kategori_var, state="readonly",
            width=34, font=font(9))
        self._kategori_combo.pack(side="left", padx=(6, 0))
        self._kategori_combo.bind(
            "<<ComboboxSelected>>", lambda e: self._on_kategori_changed())

        # v3.9.49 — filter AKTIF/NON (user: "kolom Aktif dan non aktif
        # pindah ke bagian filter dekat kategori aja"): kolom tabel
        # AKTIF/NON dihapus dari COLUMNS; combobox ini menggantikan fungsi
        # visibilitasnya. Nilai "Semua" default = perilaku tabel lama
        # (tak ada penyaringan); AKTIF / NON AKTIF = filter nilai master
        # (case-insensitive + strip — identik normalisasi CEK 'Kosong
        # (AKTIF)'/'Non Aktif (Masih Stok)'); '(Kosong)' = barang tanpa
        # status master
        # (kelas 100383 — pola entry '(Tanpa Kategori)').
        tk.Label(r0b, text="AKTIF/NON", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8, "bold")).pack(side="left", padx=(18, 0))
        self._aktif_var = tk.StringVar(value="Semua")
        self._aktif_combo = ttk.Combobox(
            r0b, textvariable=self._aktif_var, state="readonly",
            width=12, font=font(9))
        self._aktif_combo["values"] = [
            "Semua", "AKTIF", "NON AKTIF", "(Kosong)"]
        self._aktif_combo.pack(side="left", padx=(6, 0))
        self._aktif_combo.bind(
            "<<ComboboxSelected>>", lambda e: self._on_aktif_changed())

        # v3.19.1 — FILTER HELPER CEK MULTI-PILIH (user: "di kolom Cek
        # tab deviasi gr dan pcs itu seperti nya perlu helper filter.
        # Buat filter seperti Akfit/non yaa jadi nama filter nya CEK dan
        # isi nya ringkasan aja misal: ACR TO BOM / COM RENDAH / COM
        # TINGGI / BEDA TANGGAL / SHIFT DEVIASI dan lain lain jadi gak
        # perlu sebut angka nya kalau di filter helper ini" + "oiya
        # filter helper CEK bisa multi filter ya"): bar tombol "CEK ▾"
        # (pola AKTIF/NON) + jendela checkbutton multi-pilih (CekFilterBar
        # — file baru cek_filter.py) — baris ditampilkan bila SALAH SATU
        # segmen teks CEK-nya ber-prefiks SALAH SATU label tercentang
        # (match-ANY; 'COM Tinggi (+25)' cocok 'COM Tinggi' — angka tak
        # perlu); opsi '(tanpa CEK)' utk baris tanpa label; tanpa seleksi
        # = semua baris lolos (perilaku awal).
        self._cek_bar = CekFilterBar(
            r0b, labels=self._CEK_FILTER_LABELS,
            on_apply=self._on_cek_filter)
        self._cek_bar.pack(side="left", padx=(18, 0))

        # v3.9.21 — AMBANG ACR to BOM (user: "di bagian ACR to BOM itu
        # harusnya ada threshold > 80% absolute dan aku bisa atur"):
        # CEK terpicu bila |Deviasi| > ambang% × Total ACR. Spinbox kedua
        # tab sinkron (SharedACRThreshold — pola TANGGAL H); ubah →
        # pivot cache dibersihkan + refresh (CEK hidup di pivot ter-cache).
        tk.Label(r0b, text="AMBANG ACR to BOM", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8, "bold")).pack(side="left", padx=(18, 0))
        self._acr_var = tk.StringVar(value=str(int(self.acr_threshold))
                                     if float(self.acr_threshold).is_integer()
                                     else str(self.acr_threshold))
        acr_spin = ttk.Spinbox(
            r0b, textvariable=self._acr_var, from_=1, to=200,
            increment=1, width=5, font=font(9),
            command=self._on_acr_threshold_change)
        acr_spin.pack(side="left", padx=(6, 0))
        acr_spin.bind("<Return>", lambda e: self._on_acr_threshold_change())
        tk.Label(r0b, text="% ×BOM", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8)).pack(side="left", padx=(3, 0))

        # v3.11.12 — AMBANG COM TINGGI/RENDAH (user: "Di tab deviasi Gr
        # dan PCS kolom Cek kan ada analisa COM nah itu bisa gak set
        # 50% > atau < COM rendah atau COM tinggi nya?"): segmen COM
        # terpicu bila selisih d(H) dari median MELAMPAUI ambang% ×
        # |median|. Spinbox kedua tab sinkron (SharedComAmbang — pola
        # AMBANG ACR); ubah → pivot cache dibersihkan + refresh (segmen
        # COM hidup di pivot ter-cache). 0 = semua selisih (perilaku
        # lama); default 50 (permintaan user).
        tk.Label(r0b, text="AMBANG COM ±", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8, "bold")).pack(side="left", padx=(18, 0))
        self._com_var = tk.StringVar(value=self._fmt_threshold(
            float(self.com_ambang)))
        com_spin = ttk.Spinbox(
            r0b, textvariable=self._com_var, from_=0, to=500,
            increment=5, width=5, font=font(9),
            command=self._on_com_ambang_change)
        com_spin.pack(side="left", padx=(6, 0))
        com_spin.bind("<Return>", lambda e: self._on_com_ambang_change())
        tk.Label(r0b, text="% dr median", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8)).pack(side="left", padx=(3, 0))

        # v3.11.40 — MODE SALDO SISTEM (user: "Di tab deviasi gr dan pcs aku
        # bisa pakai 2 mode saldo sistem yaitu ambil dari saldo akhir pivot
        # tabel atau dari folder 6. 42.17 ... Secara default pakai yang dari
        # folder 4217 dulu terus ada opsi pakai yang dari pivot tabel"):
        # combobox sinkron kedua tab (pola AMBANG ACR/COM). "42.17" = peta
        # SALDO SISTEM file 42.17 folder '6. 42.17' menimpa running-stock
        # (DEFAULT — user: "saat ini sudah benar"); "Pivot" = saldo akhir
        # pivot tabel (running-stock JENIS '2.SALDO AKHIR' tanggal H, TANPA
        # override). Ganti = LANGSUNG apply (listener → invalidasi cache
        # pivot → refresh kedua tab).
        tk.Label(r0b, text="SALDO SISTEM", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8, "bold")).pack(side="left", padx=(18, 0))
        self._saldo_sistem_var = tk.StringVar(
            value=("42.17" if self.saldo_sistem_mode == "4217"
                   else "Pivot"))
        self._saldo_sistem_combo = ttk.Combobox(
            r0b, textvariable=self._saldo_sistem_var, state="readonly",
            width=8, font=font(9))
        self._saldo_sistem_combo["values"] = ["42.17", "Pivot"]
        self._saldo_sistem_combo.pack(side="left", padx=(6, 0))
        self._saldo_sistem_combo.bind(
            "<<ComboboxSelected>>",
            lambda e: self._on_saldo_sistem_mode_change())

        # v3.11.56 — U6: AMBANG DRASTIS ± (dulu HARDCODED 50): Turun
        # Drastis terpicu bila SO_H < (pct/100)·SO(H−1); Naik Drastis
        # bila SO_H > (1+pct/100)·SO(H−1). Spinbox kedua tab sinkron
        # (SharedDrastisAmbang — pola AMBANG ACR/COM); ganti → invalidasi
        # pivot cache + refresh kedua tab. Label 'Beda Tanggal' TIDAK ikut
        # (port formula VBA sheet user — kontrak tetap 150%). 50 =
        # perilaku lama PERSIS (backward-compat).
        tk.Label(r0b, text="AMBANG DRASTIS ±", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8, "bold")).pack(side="left", padx=(18, 0))
        self._drastis_var = tk.StringVar(value=self._fmt_threshold(
            float(self.drastis_pct)))
        drastis_spin = ttk.Spinbox(
            r0b, textvariable=self._drastis_var, from_=5, to=95,
            increment=5, width=5, font=font(9),
            command=self._on_drastis_ambang_change)
        drastis_spin.pack(side="left", padx=(6, 0))
        drastis_spin.bind("<Return>",
                          lambda e: self._on_drastis_ambang_change())
        tk.Label(r0b, text="% drastis", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8)).pack(side="left", padx=(3, 0))

        # v3.11.56 — U6: AMBANG HITUNG MANUAL × (dulu HARDCODED 1.3 —
        # ambang sel Y1 sheet user): terpicu bila |SO_H−W|/|W| > rasio.
        # Spinbox kedua tab sinkron (SharedManualAmbang); 1,3 = perilaku
        # lama PERSIS.
        tk.Label(r0b, text="AMBANG MANUAL", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8, "bold")).pack(side="left", padx=(18, 0))
        self._manual_var = tk.StringVar(value=self._fmt_threshold(
            float(self.manual_ratio)))
        manual_spin = ttk.Spinbox(
            r0b, textvariable=self._manual_var, from_=1.05, to=5.0,
            increment=0.05, width=5, font=font(9),
            command=self._on_manual_ambang_change)
        manual_spin.pack(side="left", padx=(6, 0))
        manual_spin.bind("<Return>",
                         lambda e: self._on_manual_ambang_change())
        tk.Label(r0b, text="× rasio", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8)).pack(side="left", padx=(3, 0))

        # --- Tabel card ---
        tcard = Card(self.content)
        tcard.pack(fill="both", expand=True, padx=12, pady=(10, 0))
        tbody = tcard.body()

        # Header tabel: judul + tombol perbesar
        head = tk.Frame(tbody, bg=C_CARD)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        mode_label = "GR" if self.satuan_mode == "GR" else "PCS / non-GR"
        title_label = tk.Label(
            head, text=f"Matrix Deviasi {mode_label} — CEK Anomaly",
            bg=C_CARD, fg=C_HEADER, font=font(10, "bold"))
        title_label.pack(side="left")
        # v3.9 (ala Waste): ⛶ = Layar Penuh (window terpisah)
        btn_max = GhostButton(head, text="⛶ Layar Penuh",
                              command=self._maximize)
        btn_max.pack(side="right")
        # v3.9 (ala Waste): ⤢ = Perbesar (in-place — ciutkan baris kontrol
        # supaya tabel memakai seluruh tinggi tab; v3.9.59 fix 2f-13 label
        # kanonik ⤢='Perbesar' — dulu '⤢ Perbesar Tabel')
        btn_expand = GhostButton(head, text="⤢ Perbesar")
        btn_expand.pack(side="right", padx=(0, 6))
        btn_cols = GhostButton(head, text="◱ Kolom",
                               command=lambda: self._colmgr.open_panel())
        btn_cols.pack(side="right", padx=(0, 6))
        btn_fit = GhostButton(head, text="↔ Auto-Fit", command=self._auto_fit)
        btn_fit.pack(side="right", padx=(0, 6))
        # v3.9.55 — TOMBOL SORT ANALISA CEK (user: "DI tab deviasi GR dan PCS
        # dan tombol buat sort kenaikan atau penurunan tertinggi berdasarkan
        # kolom CEK yang compare dengan file deviasi bulan lalu"): sortir
        # tabel oleh segmen analisa lalu→kini di teks CEK (kolom yang
        # membandingkan |Deviasi kini| vs |DEV Lalu file ⚖|).
        # ▲ Kenaikan: baris 'Peningkatan Qty +p%' teratas (p% terbesar
        # dulu); ▼ Penurunan: 'Penurunan Qty -p%' teratas (penurunan
        # terdalam dulu); 'Berubah Arah' di bawah baris ber-label; sisanya
        # (tanpa analisa) di ekor — urutan relatif lama dipertahankan.
        # v3.13.0 — teks tombol ikut rename label analisa (basis Qty
        # eksplisit — lihat ANALISA_NAIK_TXT).
        btn_sort_up = GhostButton(
            head, text="▲ Kenaikan Qty",
            command=lambda: self._sort_analisa("naik"))
        btn_sort_up.pack(side="left", padx=(0, 6))
        btn_sort_down = GhostButton(
            head, text="▼ Penurunan Qty",
            command=lambda: self._sort_analisa("turun"))
        btn_sort_down.pack(side="left")
        # v3.20.0 — TOGGLE MODE TAMPILAN CEK (user: "isi dari kolom Cek
        # apakah tidak terlalu panjang jika dimerger semua temuan nya
        # jadi 1 baris gitu? atau ada opsi lain? Cari opsi terbaik ya"):
        # Ringkas (DEFAULT) = label utama + badge '+n' temuan lain
        # (mis. 'Turun Drastis +2' — scannable, warna baris tetap label
        # utama); Lengkap = teks gabungan utuh ' · ' (perilaku lama).
        # Detail lengkap SELALU tersedia: hover tooltip (teks utuh) +
        # double-click (rincian per-temuan). Toggle dibagi GR & PCS +
        # persist settings.json; sort ▲▼/filter/parser tetap baca teks
        # MENTAH (_cek_map) di kedua mode.
        self._cek_mode_btn = GhostButton(
            head, text=("CEK: Ringkas" if self.cek_ringkas
                        else "CEK: Lengkap"),
            command=self._toggle_cek_ringkas)
        self._cek_mode_btn.pack(side="left", padx=(14, 0))

        col_ids = [c[0] for c in self.COLUMNS]
        self.tree = ttk.Treeview(tbody, columns=col_ids, show="headings",
                                 selectmode="extended")

        for col_name, width, anchor in self.COLUMNS:
            self.tree.column(col_name, width=width, minwidth=34, anchor=anchor)
            display = self._col_display_name(col_name)
            # v3.11.14 — polish tabel ala Excel (audit visual referensi
            # Forest-ttk/tksheet): heading mengikuti ANCHOR kolomnya —
            # angka rata kanan dgn header rata kanan, teks rata kiri
            # (dulu semua heading center default → mismatch vs data).
            self.tree.heading(col_name, text=display, anchor=anchor)

        vsb = ttk.Scrollbar(tbody, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(tbody, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree.grid(row=1, column=0, sticky="nsew")
        vsb.grid(row=1, column=1, sticky="ns")
        hsb.grid(row=2, column=0, sticky="ew")
        tbody.grid_rowconfigure(1, weight=1)
        tbody.grid_columnconfigure(0, weight=1)

        # v3.4: drag tepi heading = resize lebar kolom; double-click tepi =
        # auto-fit (dipasang SEBELUM HeaderFilter supaya "break" efektif)
        enable_col_resize(self.tree)
        enable_multi_select(self.tree)  # v3.9.32

        # v3.11.47 — Fitur 2: tooltip hover kolom CEK (narasi panjang
        # sering terpotong: "Rank N · <label> · Beda dari Resto Lain (…) ·
        # ACR to BOM 12%"). Provider ambil dari _cek_map (RAW teks display
        # — pola _on_tree_motion cursor hand2 sudah ada di kolom ✓, bind
        # add="+" tidak mengganggu). Tip muncul juga di kolom Nama Barang
        # bila panjang (≥ 30 char — anti-noise cell pendek).
        # v3.11.48 — FIX audit: kolom NAMA BARANG (bukan UPPERCASE —
        # sebelumnya "NAMA BARANG" tidak match column id "Nama Barang"
        # → dead code). KATEGORI/NOMOR PO/#KET PO tidak ada di tree
        # (dihapus v3.9.29 / tidak pernah ada) → dihapus dari tuple.
        # _tip_provider tetap closure (pola _maximize punya _clone_tip_provider
        # sendiri — ganda sedikit, TAPI avoids cross-method scope leak).
        def _tip_provider(iid: str, col: str) -> str | None:
            if col == "CEK":
                txt = self._cek_map.get(str(iid)) if self._cek_map else None
                if not txt:
                    return None
                # v3.20.0 — mode Ringkas: tooltip = daftar temuan utuh
                # bila sel display MENYEMBUNYIKAN segmen (raw ≠ display)
                # ATAU teks panjang (aturan lama ≥ 20 char — sel utuh pun
                # bisa terpotong di lebar kolom sempit).
                _disp = self._cek_disp_map.get(str(iid))
                if txt != _disp or len(txt) >= 20:
                    return txt
                return None
            if col == "Nama Barang":
                try:
                    txt = self.tree.set(iid, col)
                except tk.TclError:
                    return None
                if not txt or txt == "-":
                    return None
                return txt if len(txt) >= 30 else None
            return None

        self._cell_tip = CellTooltip(
            self.tree, provider=_tip_provider,
            delay_ms=500, max_width=540)

        # Footer: status
        foot = tk.Frame(tbody, bg=C_CARD)
        foot.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        self.status_var = tk.StringVar(value="Belum ada data.")
        # v3.9.59 — AUDIT FIX 2d-10: status real ±180-250 char, label
        # single-line pack side=right terpotong dari KIRI (jumlah baris/
        # Total |Deviasi| — info terpenting — hilang duluan). Kini label
        # TANPA textvariable: teks ditulis lewat trace status_var (var
        # tetap PENUH — status_var.get() dipakai assert test & flash)
        # dgn WRAP maks 2 baris + ekor '…' bila tak muat; wraplength
        # adaptif lebar footer (bind <Configure>). Baris pertama (KPI
        # utama) selalu utuh — yang terpotong segmen diagnostik ekor.
        self.status_label = tk.Label(foot, bg=C_CARD, fg=C_HEADER,
                                     font=font(8, "bold"), anchor="e",
                                     justify="right")
        self.status_label.pack(side="right", fill="x", expand=True)
        self._status_wrap = 760
        self.status_var.trace_add("write", self._on_status_var_write)
        foot.bind("<Configure>", self._on_foot_configure, add="+")
        self._on_status_var_write()

        # Loading overlay (stacking di atas tree)
        self.overlay = LoadingOverlay(tbody, "Menghitung deviasi…")

        # v3.5: filter header ⧩ di SEMUA kolom (kecuali ✓ = toggle)
        _filter_cols = [c[0] for c in self.COLUMNS if c[0] != "✓"]
        self._col_sel: dict = {c: None for c in _filter_cols}
        self.header_filters = HeaderFilterGroup(
            self.tree, _filter_cols,
            get_values=self._col_values,
            on_apply=self._on_col_filter,
            on_sort=lambda c, d: self._sort_by(c, reverse=d))

        # v3.6: hide/unhide kolom (klik kanan heading / tombol ◱ Kolom)
        # v3.9.52 — SATUAN disembunyikan SEJAK AWAL di tab Deviasi GR & PCS
        # (user: "Secara default hide kolom Satuan di tab Deviasi Gr dan
        # PCS"): di tab GR nilainya seragam 'GR' (redundan), di PCS pun
        # mode-nya sudah ditentukan tab — kolom tetap bisa di-unhide via
        # ◱ Kolom / klik kanan; NILAI tetap hidup (snapshot follow-up,
        # popup rincian, filter mode Satuan — displaycolumns hanya soal
        # tampilan; clone ⛶ menyalin displaycolumns sumber).
        self._colmgr = ColumnManager(
            self.tree,
            open_filter=lambda c: self.header_filters.open_popup(c),
            default_hidden=["Satuan"])

        # v3.9.55 — AUTO-FIT MERGE-AWARE: era merge-vertikal nilai baris
        # lanjutan BLANK → pengukuran sampel auto_fit_columns bisa
        # kehilangan nama terpanjang. v3.9.60 nilai kembali PER-BARIS
        # (override redundant-by-design — tetap dipakai supaya pengukuran
        # membaca nilai RAW snapshot/_cek_map apa pun state display).
        # v3.9.56 — getter jadi METHOD bersama (_merge_value_get): dipakai
        # juga filter clone ⛶ (value_get attach_clone_filters — nilai RAW
        # supaya kelompok utuh lolos filter by Nama Barang).
        # v3.11.15 — kini juga kolom CEK (_cek_map).
        # v3.11.19 — OPSI A: Nama Barang kini PER-BARIS di payload (getter
        # snapshot tetap — nilai identik dgn display; redundan-by-design
        # supaya pengukuran/auto-fit tak peka state display kolom mana pun).
        # v3.11.27 — _cek_map kini "Rank N · <label>" (auto-fit mengukur
        # teks CEK sebenarnya — kolom Rank sudah tidak ada).
        self.tree._autofit_value_get = self._merge_value_get

        # v3.9.51 — strip warna header kolom In (kiriman — BUKAN Stock):
        # In_H-1 / In_H / In_H+1 (heading dinamis In_13/In_14/In_15 saat
        # H=14) — ttk tak punya background per-heading → overlay strip
        # tipis 6px di atas heading (teks & corong ⧩ tak tertutup).
        self._in_tint = HeadingTintOverlay(
            self.tree, list(self.IN_COLS), self.IN_HEADER_COLOR)
        # v3.9.60 — NILAI PER-BARIS: Nama Barang ditulis payload di
        # SETIAP baris kelompoknya, TANPA widget tambahan & TANPA state
        # display yang bisa basi (era sticky v3.9.55-59 dihapus — lihat
        # komentar _prepare_rows).
        # v3.9.61 — sekat warna kelompok dihapus (baris seragam putih).
        # v3.11.15-19 — era hook sticky scroll (bind di sini) DIHAPUS.
        # v3.11.27 — merge-vertikal DIBUBARKAN TOTAL: tabel datar per-baris
        # penuh (CEK per-baris "Rank N · label", kolom Rank dihapus) —
        # TANPA layout pass apa pun pasca render/sort/clone.

        # Legend CEK
        legend = LegendRow(self.content, [
            ("Promix 04", "#0e7490"),     # v3.9.19 — kondisi ke-0
            ("RI Balancing", "#92400e"),  # v3.9.23 (poin 6) — kondisi ke-1
            # v3.20.0 — label "Tanpa Sistem" (Saldo SO rekap ADA · saldo
            # sistem 42.17 TIDAK — Sistem kolom = fallback running-stock).
            # v3.20.1 — fix user: "ADA" = saldo NYATA (so_h ≠ 0) — SO
            # rekap 0 (kosong) TIDAK lagi memicu label ini apapun nilai
            # Sistemnya (0 maupun > 0).
            # v3.20.2 — fix user (SBYDAR MIKA/CUP DIPPING): "saldo 42.17
            # TIDAK" kini mencakup NOL — pasangan di-peta keep_zero
            # bersaldo 0 (sistem bilang stok KOSONG) + SO fisik nyata ≠ 0
            # juga ber-label (sistem tak memiliki saldo barang itu).
            # v3.23.18 — gap SIMETRIS (user: "itu kondisi di mana saldo
            # sistem ada saldo nya dan saldo kolom H tidak ada atau
            # sebaliknya?"): arah BALIK kini ikut ber-label — saldo
            # sistem 42.17 ADA (≠0) & saldo kolom H TIDAK ADA (SO rekap
            # H kosong/'-' — tak direkam maupun terekam 0).
            (("Tanpa Sistem · gap dua arah: (SO rekap H ≠0 & 42.17 "
              "TIDAK/NOL) ATAU (42.17 ≠0 & kolom H kosong)"),
             "#4d7c0f"),
            ("Kosong (AKTIF)", "#b45309"),
            # v3.13.0 — pecahan label lama "Kosong/Non Aktif".
            ("Non Aktif (Masih Stok)", "#d97706"),
            ("Beda Tanggal", "#2563eb"),
            # v3.9.59 — AUDIT FIX 2d-04: swatch disinkronkan ke warna
            # render tag cek_manual #c2410c (fix kontras v3.9.50 — dulu
            # legend masih #ea580c → pemetaan warna legenda ≠ warna sel).
            ("Hitung Manual", "#c2410c"),
            # v3.11.7 — 2 label anomali baru (gabung-semua-label).
            ("Hilang dari Pencatatan", "#991b1b"),
            ("Naik Drastis", "#059669"),
            # v3.18.1 — label Shift Deviasi (engine Radar Anomali).
            ("Shift Deviasi · pergeseran level deviasi (deteksi tab 🚨 "
             "Radar — segmen Level ×N tgl X)", "#c026d3"),
            ("Turun Drastis", "#dc2626"),
            # v3.13.0 — varian SO(H) tak diinput (data-quality, muda).
            ("Turun Drastis (SO Tidak Diinput)", "#ef4444"),
            ("ACR to BOM", "#7c3aed"),   # v3.9.6 — kondisi ke-5
            # v3.11.9 — label ke-10 BOM 0 (Total ACR 0 & SO(H) > 0).
            ("BOM 0", "#475569"),
            # v3.11.7 — segmen COM Tinggi (pemakaian aktual > sistem).
            # v3.11.12 — teks + ambang% dr median (spinbox kartu Filter).
            # v3.11.30 — default ambang 90 (user: "Default 90% aja").
            ("COM Tinggi · segmen CEK · sel berwarna (COM vs ACR · > ambang% dr median)",
             "#be123c"),
            # v3.11.8 — segmen COM Rendah (sistem mencatat pemakaian
            # lebih besar dari fisik — arah bawah median).
            ("COM Rendah · segmen CEK · sel berwarna (COM vs ACR · > ambang% dr median)",
             "#0f766e"),
            # v3.11.9 — segmen Beda dari Resto Lain (v3.11.30 — data
            # saat ini tanpa file bulan lalu; resto minoritas arah
            # dalam grup nama barang; ambang rasio v3.11.22).
            ("Beda dari Resto Lain · segmen CEK", "#a21caf"),
            # v3.20.0 — MODE TAMPILAN CEK (toggle toolbar "CEK: Ringkas/
            # Lengkap"): Ringkas = label utama + badge '+n' temuan lain;
            # hover tooltip = teks utuh; popup detail = rincian per-
            # temuan; sort ▲▼/filter tetap baca teks mentah.
            (("CEK Ringkas · sel 'label utama +n' (tombol toolbar · "
              "hover tooltip / popup detail = temuan utuh)"), "#0f766e"),
            ("negatif (merah)", "#dc2626"),
            # v3.9.18 — highlight kolom Deviasi & SO_H
            ("kolom Deviasi/SO_H", self.HIGHLIGHT_BG),
            # v3.9.51 — strip header kolom In (kiriman — bukan Stock)
            ("header kolom In (kiriman)", self.IN_HEADER_COLOR),
            # v3.9.51 — segmen analisa deviasi lalu-kini di teks CEK
            # (label legend TANPA panah '→' — cek v3.9.8 static-label);
            # v3.9.53 — sumber lalu kini FILE deviasi (⚖), minggu ikut H.
            ("analisa dev lalu-kini (teks CEK · file Komparasi)", "#475569"),
            # v3.9.53 — kolom Dev. Bulan Lalu = nilai ASLI file deviasi
            # (⚖; minus merah kurung — BUKAN absolut; minggu menyesuaikan H)
            ("Dev. Bulan Lalu (file Komparasi)", "#dc2626"),
            # v3.9.59 — AUDIT FIX 2d-08: kolom ✓ (satu-satunya kolom
            # ikon-only tanpa affordance — dikecualikan dari filter ⧩)
            # kini dijelaskan di legenda: mencentang = masuk/keluarkan
            # daftar pantauan (persist followup.json, tab ☑ Follow Up).
            # v3.12.3 — ☑ juga utk entri IMPOR (pasangan-sama) + uncek
            # dikonfirmasi (jaga-jaga klik tak sengaja — user).
            ("✓ = tambah/keluarkan daftar pantauan (tab Follow Up; "
             "☑ = baris/pasangan sudah masuk daftar — uncek ada konfirmasi)",
             "#475569"),
        ])
        legend.pack(fill="x", padx=12, pady=(6, 0))
        self._legend = legend

        # v3.9 (ala Waste): ⤢ Perbesar — ciutkan kartu Filter + judul
        # + legenda; tombol toolbar tetap tampil supaya bisa dikembalikan.
        self._expander = TableExpander(
            btn_expand, [self._fcard, title_label, legend])

        # v3.9: berlangganan perubahan H bersama (tab PCS otomatis ikut;
        # FIX B-07: tab GR juga berlangganan supaya Reset Filter H=25 dari
        # tab mana pun tersinkron ke KEDUA tab — Apply H di GR tetap aman:
        # SharedPivotCache ter-lock, pivot tetap dihitung 1×).
        if self._h_state is not None:
            self._h_state.subscribe(self._on_shared_h_changed)
        # v3.9.21 — ambang ACR dibagi GR & PCS (spinbox kedua tab);
        # unsubscribe defensif pola H (lihat _on_view_destroy).
        if self._acr_state is not None:
            self._acr_state.subscribe(self._on_shared_acr_changed)
        # v3.11.12 — ambang COM dibagi GR & PCS (pola ambang ACR).
        if self._com_state is not None:
            self._com_state.subscribe(self._on_shared_com_changed)
        # v3.11.40 — mode saldo sistem dibagi GR & PCS (pola ambang COM).
        if self._saldo_sistem_state is not None:
            self._saldo_sistem_state.subscribe(
                self._on_shared_saldo_sistem_changed)
        # v3.11.56 — U6: ambang Drastis/Manual dibagi GR & PCS (pola COM).
        if self._drastis_state is not None:
            self._drastis_state.subscribe(self._on_shared_drastis_changed)
        if self._manual_state is not None:
            self._manual_state.subscribe(self._on_shared_manual_changed)
        # v3.20.0 — mode tampilan CEK Ringkas dibagi GR & PCS (pola mode
        # saldo sistem; listener = re-render TANPA invalidasi pivot cache
        # — perubahan display-only).
        if self._cek_ringkas_state is not None:
            self._cek_ringkas_state.subscribe(
                self._on_shared_cek_ringkas_changed)
        # FIX 6d1-05 — binding Destroy juga dipasang saat view memegang
        # listener FollowUpStore (dulu hanya bila h_state/acr_state ada —
        # view ber-store tanpa state bersama tak pernah melepas listener
        # store di _on_view_destroy).
        if (self._h_state is not None or self._acr_state is not None
                or self._com_state is not None
                or self._saldo_sistem_state is not None
                or self._drastis_state is not None
                or self._manual_state is not None
                or self._cek_ringkas_state is not None
                or self.store is not None):
            # FIX C-07 (audit 2-c): unsubscribe defensif saat view destroy
            # (pola laporan/komparasi) — tanpa ini listener tetap
            # hidup bila suatu saat view direbuild (dobel-refresh zombie).
            self.bind("<Destroy>", self._on_view_destroy, add="+")

        self.tree.bind("<Double-1>", self._on_double_click, add="+")  # FIX B-04
        # v3.2: klik sel kolom ✓ → toggle follow-up (tree-agnostic)
        self.tree.bind("<Button-1>", self._on_tree_click, add="+")
        # v3.9.72 — FIX 7 (task 2-b): cursor hand2 saat hover sel kolom ✓
        # (pola followup_view 2e-05 — sinyal klik-able; guard perubahan
        # nilai supaya configure() tak dipanggil tiap event Motion).
        self.tree.bind("<Motion>", self._on_tree_motion, add="+")

    def _on_tree_motion(self, event):
        """v3.9.72 — FIX 7 (task 2-b): cursor hand2 di atas sel kolom ✓
        (aksi klik = centang follow-up; tanpa ini cursor default = tak
        ada sinyal kolom ✓ interaktif — parity followup_view 2e-05).
        Guard perubahan: cursor hanya dikonfigurasi saat NILAINYA berubah
        (configure() per event Motion = Tcl churn di tabel 30k baris)."""
        tree = event.widget
        try:
            hand = (tree.identify_region(event.x, event.y) == "cell"
                    and identify_to_column(
                        tree, tree.identify_column(event.x)) == "✓"
                    and tree.identify_row(event.y))
            _cur = "hand2" if hand else ""
            if str(tree.cget("cursor")) != _cur:
                tree.configure(cursor=_cur)
        except tk.TclError:
            return

    def _on_view_destroy(self, event):
        if event.widget is not self:
            return
        # v3.11.48 — FIX audit #9: explicit CellTooltip destroy (sebelumnya
        # rely on Tk destroy cascade — tidak deterministic). Hanya destroy
        # bila ada (init bisa gagal sebelum _cell_tip dibuat).
        _ct = getattr(self, "_cell_tip", None)
        if _ct is not None:
            with contextlib.suppress(Exception):
                _ct.destroy()
            self._cell_tip = None
        # v3.11.48 — FIX audit #8: tutup SEMUA clone ⛶ (CellTooltip clone
        # ikut di-destroy via _close_stale_clones cleanup hook).
        with contextlib.suppress(Exception):
            self._close_stale_clones()
        if self._h_state is not None:
            self._h_state.unsubscribe(self._on_shared_h_changed)
        if self._acr_state is not None:
            self._acr_state.unsubscribe(self._on_shared_acr_changed)
        if self._com_state is not None:
            self._com_state.unsubscribe(self._on_shared_com_changed)
        # v3.11.40 — lepas listener mode saldo sistem (pola ambang COM).
        if self._saldo_sistem_state is not None:
            self._saldo_sistem_state.unsubscribe(
                self._on_shared_saldo_sistem_changed)
        # v3.11.56 — U6: lepas listener ambang Drastis/Manual.
        if self._drastis_state is not None:
            self._drastis_state.unsubscribe(self._on_shared_drastis_changed)
        if self._manual_state is not None:
            self._manual_state.unsubscribe(self._on_shared_manual_changed)
        # v3.20.0 — lepas listener mode tampilan CEK Ringkas.
        if self._cek_ringkas_state is not None:
            self._cek_ringkas_state.unsubscribe(
                self._on_shared_cek_ringkas_changed)
        # FIX 6d1-05 — lepas listener FollowUpStore (API remove_listener
        # v3.9.42 tersedia tapi tak pernah dipasang; _on_view_destroy dulu
        # hanya me-unsubscribe h_state/acr_state): tanpa ini listener zombie
        # menumpuk bila view suatu saat direbuild — callback _notify
        # mendarat di view mati (ditelan guard winfo_exists) + daftar
        # listener tumbuh tanpa batas.
        if self.store is not None:
            with contextlib.suppress(Exception):
                self.store.remove_listener(
                    self._on_followup_store_changed)

    # v3.9.21 — handler spinbox ambang ACR (dipanggil tombol spin / Enter).
    def _on_acr_threshold_change(self):
        try:
            val = float(str(self._acr_var.get()).strip().replace(",", "."))
        except ValueError:
            self._acr_var.set(self._fmt_threshold(self.acr_threshold))
            return
        if not (1.0 <= val <= 200.0):
            messagebox.showwarning(
                "Ambang ACR to BOM",
                "Ambang harus angka 1–200 (persen × Total ACR).",
                parent=self.winfo_toplevel())
            self._acr_var.set(self._fmt_threshold(self.acr_threshold))
            return
        if self._acr_state is not None:
            # jalur utama: state bersama → listener kedua tab + persist
            self._acr_state.set(val)
            save_acr_threshold(val)
        else:
            # standalone (tanpa shared state): refresh instance ini saja
            self.acr_threshold = val
            self._cached_pivot = None
            self._refresh()

    @staticmethod
    def _fmt_threshold(pct: float) -> str:
        f = float(pct)
        return str(int(f)) if f.is_integer() else str(f)

    # v3.9.21 — listener state bersama (dipanggil SharedACRThreshold saat
    # ambang diubah dari tab mana pun — termasuk tab ini sendiri).
    def _on_shared_acr_changed(self, new_pct):
        self.acr_threshold = float(new_pct)
        if hasattr(self, "_acr_var"):
            self._acr_var.set(self._fmt_threshold(self.acr_threshold))
        # CEK hidup di pivot ter-cache → invalidasi + recompute (H tetap).
        self._cached_pivot = None
        if self._shared_cache is not None:
            self._shared_cache.clear()
        if self.winfo_ismapped():
            self._refresh()
        else:
            self._dirty = True

    # v3.11.12 — handler spinbox AMBANG COM (dipanggil tombol spin /
    # Enter; pola _on_acr_threshold_change).
    def _on_com_ambang_change(self):
        try:
            val = float(str(self._com_var.get()).strip().replace(",", "."))
        except ValueError:
            self._com_var.set(self._fmt_threshold(self.com_ambang))
            return
        if not (0.0 <= val <= 500.0):
            messagebox.showwarning(
                "Ambang COM",
                "Ambang harus angka 0–500 (persen dari |median| selisih "
                "COM). 0 = semua selisih memicu label.",
                parent=self.winfo_toplevel())
            self._com_var.set(self._fmt_threshold(self.com_ambang))
            return
        if self._com_state is not None:
            # jalur utama: state bersama → listener kedua tab + persist
            self._com_state.set(val)
            save_com_ambang(val)
        else:
            # standalone (tanpa shared state): refresh instance ini saja
            self.com_ambang = val
            self._cached_pivot = None
            self._refresh()

    # v3.11.12 — listener state bersama (dipanggil SharedComAmbang saat
    # ambang COM diubah dari tab mana pun — termasuk tab ini sendiri;
    # pola _on_shared_acr_changed).
    def _on_shared_com_changed(self, new_pct):
        self.com_ambang = float(new_pct)
        if hasattr(self, "_com_var"):
            self._com_var.set(self._fmt_threshold(self.com_ambang))
        # segmen COM hidup di pivot ter-cache → invalidasi + recompute.
        self._cached_pivot = None
        if self._shared_cache is not None:
            self._shared_cache.clear()
        if self.winfo_ismapped():
            self._refresh()
        else:
            self._dirty = True

    # v3.11.40 — handler combobox MODE SALDO SISTEM (pola
    # _on_com_ambang_change). Dipanggil <<ComboboxSelected>>.
    def _on_saldo_sistem_mode_change(self):
        raw = str(self._saldo_sistem_var.get()).strip()
        mode = ("pivot" if raw == "Pivot" else "4217")
        if self._saldo_sistem_state is not None:
            # jalur utama: state bersama → listener kedua tab + persist.
            # set() no-op bila nilai sama (tak memicu refresh berlebih).
            if self._saldo_sistem_state.set(mode):
                save_saldo_sistem_mode(mode)
        else:
            # standalone (tanpa shared state): refresh instance ini saja.
            self.saldo_sistem_mode = mode
            self._cached_pivot = None
            if self._shared_cache is not None:
                self._shared_cache.clear()
            self._refresh()

    # v3.11.56 — U6: listener state bersama (dipanggil SharedSaldoSistemMode
    # saat mode diubah dari tab mana pun — termasuk tab ini sendiri;
    # pola _on_shared_com_changed).
    def _on_shared_saldo_sistem_changed(self, new_mode):
        self.saldo_sistem_mode = str(new_mode)
        if hasattr(self, "_saldo_sistem_var"):
            self._saldo_sistem_var.set(
                "42.17" if self.saldo_sistem_mode == "4217" else "Pivot")
        # override saldo sistem hidup di pivot ter-cache → invalidasi +
        # recompute (H tetap; mode "pivot" = TANPA override file 42.17).
        self._cached_pivot = None
        if self._shared_cache is not None:
            self._shared_cache.clear()
        if self.winfo_ismapped():
            self._refresh()
        else:
            self._dirty = True

    # v3.20.0 — MODE TAMPILAN CEK: tombol toggle "CEK: Ringkas/Lengkap"
    # (toolbar tabel). Jalur utama: state bersama → kedua tab ikut +
    # persist settings.json; standalone (tanpa state): instance ini saja.
    def _toggle_cek_ringkas(self):
        new_val = not self.cek_ringkas
        if self._cek_ringkas_state is not None:
            self._cek_ringkas_state.set(new_val)
            save_cek_ringkas(new_val)
        else:
            self.cek_ringkas = new_val
            save_cek_ringkas(new_val)
            self._sync_cek_mode_button()
            if self.winfo_ismapped():
                self._refresh()
            else:
                self._dirty = True

    # v3.20.0 — listener state bersama (dipanggil SharedCekRingkas saat
    # mode di-toggle dari tab mana pun — termasuk tab ini sendiri; pola
    # _on_shared_saldo_sistem_changed TANPA invalidasi cache: perubahan
    # display-only, _prepare_rows ulang dari pivot ter-cache).
    def _on_shared_cek_ringkas_changed(self, new_on):
        self.cek_ringkas = bool(new_on)
        self._sync_cek_mode_button()
        if self.winfo_ismapped():
            self._refresh()
        else:
            self._dirty = True

    # v3.20.0 — label tombol toggle mengikuti mode (dipanggil listener +
    # toggle standalone; guard hasattr utk fase init pra-tombol/test).
    def _sync_cek_mode_button(self):
        btn = getattr(self, "_cek_mode_btn", None)
        if btn is None:
            return
        with contextlib.suppress(tk.TclError):
            btn.configure(
                text=("CEK: Ringkas" if self.cek_ringkas
                      else "CEK: Lengkap"))

    # v3.11.56 — U6: handler spinbox AMBANG DRASTIS (dipanggil tombol
    # spin / Enter; pola _on_com_ambang_change).
    def _on_drastis_ambang_change(self):
        try:
            val = float(str(self._drastis_var.get()).strip()
                        .replace(",", "."))
        except ValueError:
            self._drastis_var.set(self._fmt_threshold(self.drastis_pct))
            return
        if not (5.0 <= val <= 95.0):
            messagebox.showwarning(
                "Ambang Drastis",
                "Ambang harus angka 5–95 (persen perubahan SO vs kemarin). "
                "50 = perilaku bawaan (Turun < 50% / Naik > 150%).",
                parent=self.winfo_toplevel())
            self._drastis_var.set(self._fmt_threshold(self.drastis_pct))
            return
        if self._drastis_state is not None:
            # jalur utama: state bersama → listener kedua tab + persist
            self._drastis_state.set(val)
            save_drastis_ambang(val)
        else:
            # standalone (tanpa shared state): refresh instance ini saja
            self.drastis_pct = val
            self._cached_pivot = None
            self._refresh()

    # v3.11.56 — U6: listener state bersama (dipanggil SharedDrastisAmbang
    # saat ambang diubah dari tab mana pun — termasuk kartu pra-pipeline
    # tab Proses; pola _on_shared_com_changed).
    def _on_shared_drastis_changed(self, new_pct):
        self.drastis_pct = float(new_pct)
        if hasattr(self, "_drastis_var"):
            self._drastis_var.set(self._fmt_threshold(self.drastis_pct))
        # label Drastis hidup di pivot ter-cache → invalidasi + recompute.
        self._cached_pivot = None
        if self._shared_cache is not None:
            self._shared_cache.clear()
        if self.winfo_ismapped():
            self._refresh()
        else:
            self._dirty = True

    # v3.11.56 — U6: handler spinbox AMBANG HITUNG MANUAL (rasio W —
    # pola _on_drastis_ambang_change).
    def _on_manual_ambang_change(self):
        try:
            val = float(str(self._manual_var.get()).strip()
                        .replace(",", "."))
        except ValueError:
            self._manual_var.set(self._fmt_threshold(self.manual_ratio))
            return
        if not (1.05 <= val <= 5.0):
            messagebox.showwarning(
                "Ambang Hitung Manual",
                "Ambang harus angka 1,05–5,0 (rasio |SO−W|/|W|). "
                "1,3 = ambang bawaan (sel Y1 sheet user).",
                parent=self.winfo_toplevel())
            self._manual_var.set(self._fmt_threshold(self.manual_ratio))
            return
        if self._manual_state is not None:
            self._manual_state.set(val)
            save_manual_ambang(val)
        else:
            self.manual_ratio = val
            self._cached_pivot = None
            self._refresh()

    # v3.11.56 — U6: listener state bersama ambang Hitung Manual.
    def _on_shared_manual_changed(self, new_val):
        self.manual_ratio = float(new_val)
        if hasattr(self, "_manual_var"):
            self._manual_var.set(self._fmt_threshold(self.manual_ratio))
        self._cached_pivot = None
        if self._shared_cache is not None:
            self._shared_cache.clear()
        if self.winfo_ismapped():
            self._refresh()
        else:
            self._dirty = True







    def _confirm_unfollow(self, snap: dict, n_ent: int) -> bool:
        """v3.12.3 — konfirmasi sebelum MENGELUARKAN baris dari daftar
        ☑ Follow Up via uncek ✓ di tab Deviasi GR/PCS (user: "ada
        konfirmasi misal aku uncek jaga jaga misal gak sengaja pencet
        uncek"). Return True = lanjut hapus; False = batal (baris tetap
        terpantau). Opt-out programmatic: ``view.confirm_unfollow =
        False`` (default aktif — ClassVar)."""
        if not self.confirm_unfollow:
            return True
        resto = str(snap.get("resto", "") or "")
        barang = str(snap.get("barang", "") or "")
        extra = (f"\n({n_ent} entri lama pasangan ini ikut terhapus)"
                 if n_ent > 1 else "")
        try:
            return messagebox.askyesno(
                "Keluarkan dari daftar Follow Up?",
                "Keluarkan baris ini dari daftar ☑ Follow Up?\n\n"
                f"Resto : {resto}\n"
                f"Barang : {barang}{extra}\n\n"
                "Klik Tidak bila centang ini lepas tanpa sengaja — "
                "baris tetap dipantau.\n"
                "Daftar yang terhapus masih bisa dipulihkan lewat "
                "📥 Impor Excel di tab ☑ Follow Up (bila ada file "
                "export).",
                parent=self.winfo_toplevel())
        except tk.TclError:
            # view/toplevel mati di tengah dialog — jangan blok hapus
            return True

    def _on_tree_click(self, event):
        tree = event.widget
        # v3.9.33 — AUDIT FIX (48-d HIGH / P0): clone ⛶ generasi lama
        # (dibuka sebelum re-render terakhir) → handler DIABAIKAN senyap —
        # dulu klik ✓ di clone basi men-toggle pasangan/ baris SALAH.
        if getattr(tree, "_view_gen", None) not in (None, self._render_gen):
            return
        try:
            if tree.identify_region(event.x, event.y) != "cell":
                return
            # v3.7 FIX: cocokkan NAMA kolom (bukan posisi display '#1') —
            # setelah kolom ✓ disembunyikan, posisi #1 jatuh ke kolom lain
            # → toggle follow-up terpicu dari kolom yang salah.
            col = identify_to_column(tree, tree.identify_column(event.x))
            if col != "✓":
                return
            row_iid = tree.identify_row(event.y)
        except Exception:
            return
        if not row_iid or self.store is None:
            return
        fp = self._fp_map.get(row_iid)
        snap = self._row_snaps.get(row_iid)
        if not fp or snap is None:
            return
        # FIX 6d1-01 — _fp_map kini memuat fp STABIL (tanpa 'cek' volatil).
        # Uncheck: hapus SEMUA entri ber-identitas-stabil sama (kunci stabil
        # + entri lama era fp-volatil — menyapu duplikat/orphan sekaligus).
        # Check: tambahkan SATU entri ber-kunci stabil (tahan perubahan
        # ambang ACR / file lalu berikutnya).
        # v3.12.3 — snap ikut diberikan: entri PASANGAN-sama (IMPOR /
        # nilai-tergeser — sumber ☑ yang fp-nya tak cocok) ikut tersapu
        # saat uncheck; dan uncek DIKONFIRMASI dulu (jaga-jaga klik tak
        # sengaja — user).
        keys = self._followup_keys_for(fp, snap)
        if keys:
            if not self._confirm_unfollow(snap, len(keys)):
                # batal — sel TETAP ☑, tak ada mutasi store
                try:
                    self.status_var.set(
                        "Batal — baris tetap di daftar ☑ Follow Up "
                        f"(total {len(self.store)} baris)")
                except tk.TclError:
                    pass
                return
            for k in keys:
                self.store.toggle(k, snap)
            checked_now = bool(self._followup_keys_for(fp, snap))
        else:
            checked_now = self.store.toggle(fp, snap)
        try:
            tree.set(row_iid, "✓", CHECK_ON if checked_now else CHECK_OFF)
        except tk.TclError:
            pass
        n = len(self.store)
        self.status_var.set(
            f"{'Masuk' if checked_now else 'Keluar'} daftar Follow Up — total "
            f"{n} baris" if n else "Dikeluarkan — daftar Follow Up kosong")

    # ------------------------------------------------------------------
    # v3.9.59 — AUDIT FIX 2d-10: status footer wrap maks 2 baris
    # ------------------------------------------------------------------
    def _on_foot_configure(self, event):
        """wraplength label status mengikuti lebar footer (resize/zoom)."""
        wl = max(240, int(event.width) - 12)
        if abs(wl - self._status_wrap) >= 8:
            self._status_wrap = wl
            self._on_status_var_write()

    def _on_status_var_write(self, *_):
        """Render status_var → label (wrap ≤ 2 baris, ekor '…').

        status_var TETAP berisi teks penuh (dibaca test/flash); hanya
        TAMPILAN label yang dibatasi — dulu label single-line terpotong
        dari KIRI oleh packer."""
        try:
            text = self.status_var.get()
        except tk.TclError:
            return
        lbl = getattr(self, "status_label", None)
        if lbl is None or not text:
            if lbl is not None:
                with contextlib.suppress(tk.TclError):
                    lbl.configure(text=text)
            return
        wl = max(240, getattr(self, "_status_wrap", 760))
        _f = font(8, "bold")
        try:
            line_h = max(1, _f.metrics("linespace"))
        except (AttributeError, tk.TclError):
            line_h = 15   # tuple-font pre-root — estimasi aman

        def _fits(t: str) -> bool:
            with contextlib.suppress(tk.TclError):
                lbl.configure(text=t, wraplength=wl)
                return lbl.winfo_reqheight() <= 2 * line_h + 2
            return False

        if _fits(text):
            return
        # potong dari KANAN (biner-search): KPI utama di AWAL teks
        # dipertahankan; yang terpotong segmen diagnostik panjang di ekor.
        lo, hi = 0, len(text)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if _fits(text[:mid].rstrip() + "…"):
                lo = mid
            else:
                hi = mid - 1
        with contextlib.suppress(tk.TclError):
            lbl.configure(text=text[:lo].rstrip() + "…", wraplength=wl)

    # v3.9.33 — AUDIT FIX (48-e P1) -------------------------------------------
    def _on_followup_store_changed(self, store=None):
        """Listener FollowUpStore (dipanggil toggle/clear dari tab mana
        pun): jadwalkan pembaruan sel ✓ di main thread — tanpa re-render
        penuh (pola followup_view; view bisa sudah mati → telan TclError)."""
        try:
            if not self.winfo_exists():
                return
            self.after(0, self._refresh_check_cells)
        except tk.TclError:
            pass

    def _refresh_check_cells(self):
        """Perbarui SEMUA sel kolom ✓ dari state store saat ini (iid →
        fingerprint via _fp_map; baris tanpa fp di-skip).

        v3.12.3 — ☑ juga level PASANGAN: index pasangan dibangun SEKALI
        per pemanggilan (pola _legacy_fp_index — store kecil); baris
        ber-pasangan sama dgn entri IMPOR / nilai-tergeser ikut ☑ walau
        fp-nya tak cocok (user: "ada keterangan ... sudah masuk follow
        up gak?")."""
        if self.store is None or not self._fp_map:
            return
        try:
            children = self.tree.get_children("")
        except tk.TclError:
            return
        # FIX 6d1-01 — ☑ bila entri ber-kunci stabil ADA **atau** entri lama
        # ber-identitas-stabil sama masih terdaftar (fp era volatil).
        legacy = self._legacy_fp_index()
        pair_idx = self._pair_key_index()   # v3.12.3 — level pasangan
        for iid in children:
            fp = self._fp_map.get(iid)
            if fp is None:
                continue
            snap = self._row_snaps.get(iid)   # v3.12.3 — pair-match
            checked = (self.store.has(fp) or fp in legacy
                       or (snap is not None
                           and bool(self._pair_matched_keys(snap,
                                                            pair_idx))))
            try:
                self.tree.set(
                    iid, "✓",
                    CHECK_ON if checked else CHECK_OFF)
            except tk.TclError:
                return   # tree/view mati di tengah loop — batal

    def ensure_refreshed(self):
        """Lazy refresh (v3.2): compute hanya saat tab ini terlihat."""
        if self._dirty and self.data is not None and not self.data.empty:
            self._dirty = False
            self._refresh()

    # =========================================================================
    # v3.11.56 — U2: DEEP-LINK FOKUS PASANGAN (dipanggil app._go_to_deviasi
    # dari context menu "🔎 Buka di 📦 Deviasi GR" tab Saldo Minus /
    # Analisa Kronis / Rekap Selisih IN / Nominal Deviasi)
    # =========================================================================
    def focus_pair(self, resto: str | None = None,
                   barang: str | None = None):
        """Pindah fokus ke pasangan (resto, barang): reset filter tabel
        (⧩ + KATEGORI + AKTIF — biar pasangan tak tersembunyi filter
        lama; H BERSAMA tidak disentuh), pasang filter kolom Resto /
        Nama Barang programatik (HeaderFilterGroup.set_selected — pola
        restore filter persisten v3.9.66), render, lalu pilih + gulir
        ke barisnya (render_done → _consume_pending_focus).

        resto/barang None = filter kolom itu tidak diubah (dipakai
        deep-link resto-saja dari tab Nominal Deviasi)."""
        if self.data is None or self.data.empty:
            return
        # bersihkan filter lama (parity ✕ Reset Filter — TANPA reset H:
        # deep-link tidak boleh mengubah jendela analisa tanggal).
        for c in self._col_sel:
            self._col_sel[c] = None
        self.header_filters.clear_all()
        # KATEGORI → "Semua" (BUKAN default gabungan 'Deviasi' — hasil
        # test Xvfb: pasangan deep-link bisa ber-kategori lain; tujuan
        # deep-link = pasangan TERLIHAT, apapun kategorinya).
        self._kategori_var.set("Semua")
        self._kategori_sel = None
        if hasattr(self, "_aktif_var"):
            self._reset_aktif()
        for col, want in (("Resto", resto), ("Nama Barang", barang)):
            if want is None:
                continue
            # cocokkan nilai DISPLAY (filter membandingkan nilai
            # terformat — _col_values; pola restore v3.9.66),
            # case-insensitive supaya nama mentah dari tab sumber tetap
            # kena (mis. casing beda / spasi tepi).
            _wn = str(want).strip().casefold()
            match = next((v for v in self._col_values(col)
                          if str(v).strip().casefold() == _wn), None)
            if match is None:
                continue   # nilai tak ada di tab ini (mode satuan beda?)
            self._col_sel[col] = {match}
            self.header_filters.set_selected(col, {match})
        self._pending_focus = (resto, barang)
        # snapshot STATE FILTER LENGKAP saat request dibuat (col_sel ⧩ +
        # KATEGORI + AKTIF — hasil test Xvfb ke-2: guard col_sel saja tak
        # cukup, render #1 dgn kategori default lama (0 baris) tetap
        # memakan request). st render milik request dibandingkan penuh
        # di _consume_pending_focus.
        self._pending_focus_st = {
            "col_sel": {c: s for c, s in self._col_sel.items()
                        if s is not None},
            "kategori": self._kategori_sel,
            "aktif": self._aktif_sel,
        }
        self._refresh()

    def _consume_pending_focus(self, payload: dict | None = None):
        """v3.11.56 — U2: pilih + gulir ke baris pasangan deep-link.

        Dipanggil render_done (baris sudah ter-insert). GUARD: payload
        membawa snapshot filter (st.col_sel) yang dipakai job render ini —
        bila BEDA dgn _pending_focus_st (render mengantre SEBELUM
        focus_pair memasang filter → filter basi), request DILEWATI dan
        menunggu render milik request itu sendiri (guard _busy/_pending
        _refresh mengantrekan ulang dgn state filter baru). Pasangan tak
        ketemu pada render yang BENAR (mode satuan beda — barang PCS di
        tab GR dsb.) → pesan status jujur arahkan ke tab pasangan."""
        pf = self._pending_focus
        if pf is None:
            return
        if payload is not None:
            _guard = payload.get("_focus_guard")
            _want = self._pending_focus_st
            if (_guard is not None and _want is not None
                    and _guard != _want):
                return   # render basi — bukan render milik request fokus
        self._pending_focus = None
        self._pending_focus_st = None
        resto, barang = pf

        def _norm(s) -> str:
            return str(s).strip().casefold()

        targets = []
        for iid, snap in self._row_snaps.items():
            if resto is not None and _norm(snap.get("resto")) != _norm(resto):
                continue
            if (barang is not None
                    and _norm(snap.get("barang")) != _norm(barang)):
                continue
            targets.append(iid)
            if len(targets) >= 200:
                break
        if not targets:
            _lbl = []
            if barang is not None:
                _lbl.append(str(barang))
            if resto is not None:
                _lbl.append(f"({resto})")
            self.status_var.set(
                "Pasangan " + " ".join(_lbl)
                + " tidak ada di tab ini (mode satuan GR — coba tab "
                  "🧩 Deviasi PCS bila barang non-GR).")
            return
        with contextlib.suppress(tk.TclError):
            self.tree.selection_set(targets)
            self.tree.focus(targets[0])
            self.tree.see(targets[0])

    def on_lalu_file_changed(self):
        """v3.9.53 — file deviasi (tab ⚖ Komparasi) berganti: load baru /
        ditutup / auto-load startup. Sumber kolom 'Dev. Bulan Lalu' +
        ANALISA CEK lalu-kini basi → longgarkan SEMUA cache pivot (identitas
        file = bagian kunci SharedPivotCache — clear supaya recompute
        dijamin; dua lapis dgn cache-miss otomatis) + refresh. Tab
        tersembunyi cukup ditandai dirty (pola _on_shared_h_changed /
        on_lalu_file_changed nominal_resto v3.9.36). Dipanggil app dari
        _on_dev_file_loaded di main thread."""
        self._cached_pivot = None
        self._cached_h = None
        if self._shared_cache is not None:
            self._shared_cache.clear()
        if not self.winfo_ismapped():
            self._dirty = True
            return
        self._refresh()



    def _merge_value_get(self, iid, col, cur):
        """v3.9.55/56 — nilai RAW per iid (sumber: snapshot barang /
        _cek_map) — dipakai (a) auto_fit_columns pengukuran lebar
        (tree._autofit_value_get), (b) filter clone ⛶ (attach_clone_
        filters value_get), (c) sort value_get jalurnya terpisah
        (closure di _sort_by). Kolom lain → nilai display tree (cur).
        v3.11.16 — CEK/Rank kini nilai KELOMPOK (_gcek_map/_grank_map —
        display merge per-kelompok sejajar; per-baris RAW tetap di
        _cek_map/_rank_map utk popup/follow-up).
        v3.11.19 — OPSI A: Nama Barang kini PER-BARIS di payload —
        cabang snapshot di bawah redundan-by-design (nilai identik dgn
        display; tetap dipertahankan agar auto-fit/filter-clone tak
        peka state display).
        v3.11.27 — kolom Rank DIHAPUS (cabangnya dibongkar); CEK kini
        PER-BARIS datar dgn prefiks "Rank N · " (_cek_map = teks display
        utuh — auto-fit mengukur teks sebenarnya).
        v3.20.0 — CEK: sumber nilai = teks DISPLAY (_cek_disp_map —
        ringkas 'label +n' atau utuh sesuai mode; WYSIWYG utk auto-fit
        & filter clone ⛶). Teks MENTAH utuh tetap di _cek_map (tooltip,
        sort kolom CEK, parser analisa ▲▼ — tak peka mode)."""
        if col == "Nama Barang":
            snap = self._row_snaps.get(str(iid))
            if snap:
                return str(snap.get("barang", cur))
        elif col == "CEK":
            ck = self._cek_disp_map.get(str(iid))
            if ck is not None:
                return str(ck)
            ck = self._cek_map.get(str(iid))
            if ck is not None:
                return str(ck)
        return cur

    def _col_values(self, col: str) -> list:
        """Nilai unik TERFORMAT utk popup filter header (v3.5 — semua
        kolom).

        v3.9.19: sumber nilai = baris yang TAMPIL SAAT INI (_filtered_
        pivot — mode Satuan + KATEGORI + filter kolom lain; kolom ini
        sendiri dikecualikan) — dulu pivot MENTAH: tab PCS bisa
        menampilkan nilai CEK yang hanya ada di baris GR (mis. "Beda
        Tanggal" padahal tidak ada baris PCS ber-CEK itu) dan KATEGORI
        Deviasi menampilkan nilai dari kategori lain.
        v3.11.27 — kolom Rank DIHAPUS (cabang derived-nya dibongkar —
        rank kini segmen teks CEK, bukan kolom filter). v3.20.1 — Rank
        KEMBALI sbg kolom NYATA di pivot frame (pengganti SO_H+2) →
        jalur generik bekerja TANPA cabang derived (bug laten ⧩ Rank
        era v3.9.65/acb78a6 tertutup by-design)."""
        pivot_df = self._filtered_pivot(exclude_col=col)
        if pivot_df is None or pivot_df.empty or col not in pivot_df.columns:
            return []
        return self._format_col_series(col, pivot_df[col]).unique().tolist()


    def _on_col_filter(self, col: str, selected):
        self._col_sel[col] = selected
        self._refresh()

    # v3.9.13 — combobox KATEGORI ("Semua" = tanpa filter).
    # v3.9.19 — DEFAULT seleksi = kategori "Deviasi" (permintaan user:
    # "secara default kategori terfilter ke kategori Deviasi") —
    # dicocokkan case-insensitive dgn nilai data (mis. "DEVIASI");
    # fallback "Semua" bila kategori itu tidak ada di data.
    # v3.9.49 — DEFAULT BARU: entry GABUNGAN kategori Rekap Mentah
    # (user: "jadi secara default di semua tab kategori sudah pilih: COM
    # DEVIASI - RESTO dan Biaya Packaging - RESTO") bila data memuat
    # salah satu nilai rekap; fallback legacy 'Deviasi' → 'Semua'.
    def _on_kategori_changed(self):
        val = self._kategori_var.get()
        self._kategori_sel = None if (not val or val == "Semua") else val
        # v3.18.6 — push ke SharedKategori: tab satuan-saudara & tab 🚨
        # Radar Anomali ikut memfilter kategori yang sama (user: "kategori
        # nya ngelink ke deviasi gr dan pcs misal di situ buka apa maka di
        # radar anomali juga bakal memfilter kategori itu"). set() hanya
        # memanggil bila nilai benar-benar berubah — pemanggil (view ini)
        # tak di-refresh ganda.
        if self._kategori_state is not None:
            self._kategori_state.set(val)
        self._refresh()

    def _on_shared_kategori_changed(self, new_val: str):
        """v3.18.6 — listener SharedKategori (kategori diganti di tempat
        lain — tab saudara / tab 🚨 Radar): sinkronkan combobox + seleksi
        TANPA memanggil set() kembali (anti-loop; pemanggil asal sudah
        memfilter dgn nilai ini). Pola _on_shared_h_changed: load_data
        sedang berjalan (load_depth) → state saja; tab tersembunyi →
        dirty; data kosong → jangan render."""
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        self._kategori_var.set(new_val)
        self._kategori_sel = None if (not new_val or new_val == "Semua") \
            else new_val
        # FIX 6d1-02 pola: load_data (instance ini / saudara) sedang
        # berjalan → jangan refresh dgn state filter lama; akhir
        # load_data me-render dgn state baru.
        if type(self)._load_depth > 0:
            return
        if self._dirty:
            return          # belum pernah dirender — refresh saat tab dibuka
        if not self.winfo_ismapped():
            self._dirty = True
            return
        if self.data is not None and not self.data.empty:
            self._refresh()

    def _default_kategori_value(self) -> str:
        values = list(self._kategori_combo["values"] or [])
        if KATEGORI_DEFAULT_LABEL in values:
            return KATEGORI_DEFAULT_LABEL
        for v in values:
            if str(v).strip().lower() == "deviasi":
                return str(v)
        return "Semua"

    def _reset_kategori(self):
        val = self._default_kategori_value()
        self._kategori_var.set(val)
        self._kategori_sel = None if val == "Semua" else val
        # v3.18.6 — reset data-driven ikut di-broadcast (GR/PCS/radar
        # kembali sinkron ke default yang sama — pola reset H lewat
        # SharedTanggalH; set() no-op bila nilai tak berubah). Guard
        # _load_depth dipasang di CALL-SITE load_data (di sana sibling
        # cukup sinkron state tanpa refresh ganda); jalur lain
        # (_reset_filter / kategori manual) → sibling ikut refresh.
        if self._kategori_state is not None:
            self._kategori_state.set(val)

    # v3.9.49 — combobox AKTIF/NON ("Semua" = tanpa filter — pindahan
    # kolom tabel ke bagian filter, dekat KATEGORI).
    def _on_aktif_changed(self):
        val = self._aktif_var.get()
        self._aktif_sel = None if (not val or val == "Semua") else val
        self._refresh()

    def _reset_aktif(self):
        self._aktif_var.set("Semua")
        self._aktif_sel = None

    # v3.19.1 — bar CEK multi-pilih (CekFilterBar — tanpa seleksi =
    # semua baris lolos — pola AKTIF/NON; label ringkasan tanpa angka;
    # kecocokan prefix segmen teks CEK, match-ANY).
    def _on_cek_filter(self, sel):
        """v3.19.1 — callback Terapkan CekFilterBar (multi-pilih):
        `sel` = set label tercentang (None = tanpa filter) → refresh.
        """
        self._cek_sel = sel
        self._refresh()

    def _reset_cek(self):
        if getattr(self, "_cek_bar", None) is not None:
            self._cek_bar.reset()
        self._cek_sel = None

    # --- v3.9.66 — FILTER PERSISTEN ANTAR SESI (quick win Wave 1 #1) -------
    # Snapshot / pulihkan kombinasi filter view ini (app menyimpan semua
    # view ke settings.json saat jendela ditutup + memanggil restore SEKALI
    # setelah load_data run pipeline PERTAMA sesi berikutnya).
    # TANGGAL H & AMBANG ACR TIDAK ikut: H = jendela data bersama dgn
    # default dinamis dari data (v3.9.22 — "tanggal harusnya tanggal 26"),
    # ACR = ambang ANALISA (bukan penyaringan baris).
    def capture_filter_state(self) -> dict:
        """v3.9.66 — snapshot filter aktif → dict JSON-safe (app simpan
        ke settings.json, key 'filter_state.deviasi_gr/deviasi_pcs')."""
        st = col_sel_to_json(self._col_sel)
        st["kategori"] = self._kategori_var.get()
        if hasattr(self, "_aktif_var"):
            st["aktif"] = self._aktif_var.get()
        # v3.19.1 — filter CEK multi-pilih ikut bertahan lintas sesi
        # (list label terurut — JSON-safe; sesi lama ber-STRING tetap
        # dibaca restore — pola AKTIF).
        if getattr(self, "_cek_bar", None) is not None:
            _sel = self._cek_bar.selection()
            if _sel is not None:
                st["cek"] = sorted(_sel)
            else:
                st["cek"] = None
        return st

    def restore_filter_state(self, state) -> None:
        """v3.9.66 — pulihkan snapshot capture_filter_state.

        Combobox KATEGORI/AKTIF divalidasi terhadap values data BARU
        (pola preserve v3.9.42): nilai hilang → seleksi default tetap
        (tidak memasang filter 0-baris senyap). View tersembunyi → CUKUP
        menulis state (dirty flag load_data masih terpasang — compute
        saat tab dibuka memakai state yang sudah dipulihkan)."""
        if not isinstance(state, dict):
            return
        if self.data is None or bool(getattr(self.data, "empty", True)):
            return
        changed = apply_col_sel_restore(
            self, state, self._col_sel, self.header_filters)
        _kv = state.get("kategori")
        if isinstance(_kv, str):
            try:
                _kvals = list(self._kategori_combo["values"])
            except tk.TclError:
                _kvals = []
            if _kv in _kvals and self._kategori_var.get() != _kv:
                self._kategori_var.set(_kv)
                self._kategori_sel = (None if _kv == "Semua" else _kv)
                changed = True
        if hasattr(self, "_aktif_var"):
            _av = state.get("aktif")
            if isinstance(_av, str):
                try:
                    _avals = list(self._aktif_combo["values"])
                except tk.TclError:
                    _avals = []
                if (_av in _avals
                        and self._aktif_var.get() != _av):
                    self._aktif_var.set(_av)
                    self._aktif_sel = (None if _av == "Semua" else _av)
                    changed = True
        # v3.19.1 — filter CEK multi-pilih dipulihkan (pola AKTIF;
        # domain statis + validasi per-label; format LAMA string tunggal
        # dari sesi v3.18.7 tetap dibaca).
        if getattr(self, "_cek_bar", None) is not None:
            _cv = state.get("cek")
            if _cv is None or _cv == "Semua":
                pass
            else:
                _labs = (set(_cv) if isinstance(_cv, (list, tuple, set))
                         else {_cv})
                _ok = {str(l).strip() for l in _labs
                        if (str(l).strip() in self._CEK_FILTER_LABELS
                            or str(l).strip() == TANPA_CEK)}
                if _ok and self._cek_bar.selection() != _ok:
                    self._cek_bar.set_selection(_ok)
                    self._cek_sel = _ok
                    changed = True
        if changed and self.winfo_ismapped():
            self._refresh()

    def _show_empty(self):
        self.content.pack_forget()
        self.empty.pack(fill="both", expand=True, padx=12, pady=12)

    def _show_content(self):
        self.empty.pack_forget()
        self.content.pack(fill="both", expand=True)

    def _setup_tags(self, tree=None):
        tree = tree if tree is not None else self.tree
        # v3.9.64 — FIX (audit 15-c F-01): tag Cari (Ctrl+F) WAJIB
        # didaftarkan SEBELUM tag bg view (prioritas = urutan create).
        register_find_tags(tree)
        # v3.9.72 — FIX 4 (task 2-b): ZEBRA diaktifkan kembali (v3.9.61
        # menghapus SEMUA latar baris saat sekat GRUP dimatikan atas
        # permintaan user — zebra genap/ganjil ikut lenyap padahal semua
        # view utama lain memakainya; baris seragam putih menyulitkan
        # pelacakan baris lebar 20+ kolom). Konstanta tema ROW_EVEN/
        # ROW_ODD (bukan hex); URUTAN create tetap find-tags DULU
        # (15-c F-01 — tag Cari tetap menang atas zebra).
        tree.tag_configure("evenrow", background=ROW_EVEN)
        tree.tag_configure("oddrow", background=ROW_ODD)
        # v3.9.61 — sekat warna kelompok DIHAPUS (user): konfigurasi tag
        # grp0/grp1 (band latar putih ↔ slate) tidak lagi dipasang.
        tree.tag_configure("negative", foreground="#dc2626")
        tree.tag_configure("zero_dev", foreground="#64748b")
        # v3.9.2 — minus merah PER CELL (bukan satu baris penuh)
        tree.tag_configure("neg_cell", foreground="#dc2626")
        tree.tag_configure("zero_cell", foreground="#64748b")
        # v3.9.18 — highlight latar lembut kolom Deviasi & SO_H
        tree.tag_configure("hl_cell", background=self.HIGHLIGHT_BG)
        # CEK — palet modern (sejalan design system)
        tree.tag_configure("cek_kosong", foreground="#b45309")   # amber
        # v3.13.0 — pecahan NON AKTIF dari 'Kosong/Non Aktif': amber
        # lebih muda (master data kronis — beda kelas dari stok minus).
        tree.tag_configure("cek_nonaktif", foreground="#d97706")
        tree.tag_configure("cek_tanggal", foreground="#2563eb")  # blue
        tree.tag_configure("cek_manual", foreground="#c2410c")   # orange-700 (v3.9.50: kontras 2,89→3,9:1 di atas bg grp_head — audit 3-c)
        tree.tag_configure("cek_drastis", foreground="#dc2626")  # red
        # v3.13.0 — varian data-quality: SO(H) tak direkam (merah lebih
        # muda — penurunan palsu krn input SO H belum ada, bukan anomali
        # stok nyata).
        tree.tag_configure("cek_drastis_norec", foreground="#ef4444")
        tree.tag_configure("cek_acr", foreground="#7c3aed")      # purple
        # v3.11.7 — 2 label anomali baru (gabung-semua-label CEK).
        tree.tag_configure("cek_hilang", foreground="#991b1b")  # red-800
        tree.tag_configure("cek_naik", foreground="#059669")    # emerald
        # v3.18.1 — label "Shift Deviasi" (pergeseran level |deviasi| —
        # engine tab 🚨 Radar Anomali): fuchsia — kontras dgn SELURUH
        # tag cek_* lain (merah/amber/biru/oranye/emerald/ungu/teal).
        tree.tag_configure("cek_shift", foreground="#c026d3")
        # v3.9.19 — kondisi ke-0 "Promix 04" (SO bersumber non input so
        # harian): teal
        tree.tag_configure("cek_promix", foreground="#0e7490")
        # v3.9.23 (poin 6) — kondisi ke-1 "RI Balancing": amber gelap
        # (keluarga warna sama dgn popup Rincian IN v3.9.19 #b45309,
        # dgn nuansa lebih tua supaya terbedakan dari Kosong (AKTIF))
        tree.tag_configure("cek_ri_bal", foreground="#92400e")
        # v3.20.0 — label "Tanpa Sistem" (Saldo SO rekap Deviasi Weekly
        # ADA di H, saldo sistem 42.17 TIDAK — gap data sistem; kolom
        # Sistem = fallback running-stock): lime-700 — satu-satunya
        # hijau-lime di palet (beda dr emerald cek_naik #059669) utk
        # kelas temuan "data sistem tidak ada" ≠ anomali pola angka.
        # v3.20.2 — "TIDAK" kini mencakup NOL: pasangan di-peta keep_zero
        # bersaldo 0 + SO fisik nyata ≠ 0 juga ber-label (user SBYDAR
        # MIKA/CUP DIPPING — sistem tak memiliki saldo barang itu).
        tree.tag_configure("cek_tanpa_sistem", foreground="#4d7c0f")
        # v3.11.9 — kondisi ke-10 "BOM 0" (Total ACR 0 & SO(H) > 0):
        # slate — anomali data (nir-pemakaian) ≠ anomali pola angka.
        tree.tag_configure("cek_bom0", foreground="#475569")
        # v3.11.30 — WARNA COM (user: "kasih warna com tinggi atau com
        # rendah"): rose utk Tinggi · teal utk Rendah (sejalan legend).
        # Tag CELL (Tk 9) mewarnai sel CEK saja; tag baris = fallback
        # Tk 8 (dipakai _prepare_rows bila tanpa label utama).
        tree.tag_configure("com_tinggi_cell", foreground="#be123c")
        tree.tag_configure("com_rendah_cell", foreground="#0f766e")
        # v3.23.19 — RESTORE bg amber sel Resto resto terpilih-config
        # (kontrak v3.11.40 #fef3c7 — amber-100; menang atas zebra utk
        # sel Resto itu saja). Default payload kosong = tanpa efek.
        tree.tag_configure("resto_khusus_cell", background="#fef3c7")
        tree.tag_configure("cek_com_tinggi", foreground="#be123c")
        tree.tag_configure("cek_com_rendah", foreground="#0f766e")


    def _update_headings(self):
        # v3.5: heading tanpa command (klik = popup filter ⧩; sort via
        # popup) — nama display di-refresh per tanggal H
        for col_name, _, _ in self.COLUMNS:
            self.tree.heading(col_name,
                              text=self._col_display_name(col_name))
        if getattr(self, "header_filters", None) is not None:
            self.header_filters.refresh_icons()
        # v3.9.33 — AUDIT FIX (48-d LOW): menulis ulang teks heading (per
        # ganti H) MENGHAPUS panah indikator sort ↓/↑ — pasang ulang dari
        # state sort terakhir tree (sort_tree_by_column menyimpannya di
        # tree._last_sort; dulu indikator hilang diam-diam tiap Apply H).
        _ls = getattr(self.tree, "_last_sort", None)
        if _ls is not None:
            with contextlib.suppress(tk.TclError):
                _set_sort_arrow(self.tree, _ls[0], _ls[1])


    # v3.11.44 — populasi nilai combobox KATEGORI (di-SCOPE per mode
    # satuan tab ini — GR/PCS; SATUAN per pasangan) dari self.data.
    # Di-extract dari load_data supaya bisa dipanggil ulang oleh
    # on_kategori_manual_changed (kategori manual instant-apply: app
    # memutasi KATEGORI append1_df in-place — TANPA re-run pipeline).
    # v3.11.6 ISSUE 1 (keluarga bug "filter menawarkan nilai kosong"):
    # nilai KATEGORI di-SCOPE per mode satuan supaya daftar ≡ baris tabel
    # (kategori yang barangnya SEMUA PCS tak muncul di tab GR dsb).
    # v3.9.45/46/49 — entry '(Tanpa Kategori)' + GABUNGAN rekap + scope
    # (lihat riwayat blok asli di load_data pra-extract).
    def _repopulate_kategori_combo(self):
        data = self.data
        _kdf = data
        if (data is not None and "SATUAN" in getattr(data, "columns", [])
                and "KATEGORI" in getattr(data, "columns", [])):
            _sat = data["SATUAN"].astype(str).str.strip().str.upper()
            _kdf = data[_sat == "GR"] if self.satuan_mode == "GR" \
                else data[_sat != "GR"]
        if _kdf is not None and "KATEGORI" in getattr(_kdf, "columns", []):
            _kv = _kdf["KATEGORI"].dropna().astype(str).str.strip()
            kategori_vals = sorted(v for v in _kv.unique() if v)
        else:
            kategori_vals = []
        _kv45 = ["Semua"]
        if kategori_has_default_values(
                _kdf.get("KATEGORI") if _kdf is not None else None):
            _kv45.append(KATEGORI_DEFAULT_LABEL)
        _kv45.append(KATEGORI_BLANK_LABEL)
        _kv45 += kategori_vals
        self._kategori_combo["values"] = _kv45

    # v3.11.44 — kategori manual (config ⚙️) berubah: KATEGORI append1_df
    # SUDAH di-mutasi in-place oleh app._apply_kategori_manual_live →
    # invalidasi pivot cache (kategori lookup + filter POST-pivot membaca
    # nilai KATEGORI baked di compute) + repopulate combo + refresh.
    # ROOT CAUSE fix user: "mapping kategori manual udah mapping kok gak
    # masuk di list deviasi gr dan deviasi pcs" — dulu kategori manual
    # hanya di-apply append1 LANGKAH 5d saat pipeline RUN (log lama:
    # "diterapkan mulai run pipeline berikutnya" — user tak sadar harus
    # re-run). Kini INSTANT.
    def on_kategori_manual_changed(self):
        if self.data is None or self.data.empty:
            return
        self._cached_pivot = None
        if self._shared_cache is not None:
            self._shared_cache.clear()
        self._kategori_lookup = {}   # diisi ulang di _compute_pivot
        self._repopulate_kategori_combo()
        self._reset_kategori()
        if self.winfo_ismapped():
            self._refresh()
        else:
            self._dirty = True

    def load_data(self, data: pd.DataFrame,
                  in_detail: pd.DataFrame | None = None,
                  harga_map: dict | None = None,
                  konversi_map: dict | None = None,
                  saldo_sistem_map: dict | None = None):
        """v3.11.44 — lihat _repopulate_kategori_combo /
        on_kategori_manual_changed (blok populasi kategori di-extract utk
        instant-apply kategori manual)."""
        self.data = data
        # v3.9.23 (poin 6) — detail dokumen IN per-dokumen (query_in):
        # sumber CEK "RI Balancing" kolom utama (bulan Nomor RI ≠ bulan
        # Nomor PO; pemetaan Nomor↔Nomor PO BERSIH per baris dokumen,
        # tidak ter-campur seperti kolom gabungan di frame final).
        # None (pemanggil lama/test) → kondisi tidak berlaku.
        self.in_detail = in_detail
        # v3.9.34 — kolom Nominal: harga 41.09 + peta rasio satuan
        # (audit_result['harga_map']/['konversi_map']); None/pemanggil
        # lama → tanpa harga → SEMUA sel Nominal tampil '-' (kompatibel).
        self.harga_map = harga_map or {}
        self.konversi_map = konversi_map
        # v3.11 — SALDO SISTEM 42.17 (folder '6. 42.17', format sama dgn
        # saldo awal; user: "khusus saldo sistem di tab deviasi gr dan
        # deviasi pcs ambil dari folder ...\\6. 42.17"): peta
        # {(Nama Barang, NAMA RESTO): nilai} MENIMPA kolom Sistem pada
        # tanggal analisa H; pasangan tak ada di peta (folder kosong /
        # barang tak bersaldo di 42.17) → fallback running-stock
        # (perilaku lama — "lainnya tak perlu diubah"). None/pemanggil
        # lama/test → peta kosong → tabel identik pra-v3.11.
        self.saldo_sistem_map = saldo_sistem_map or {}
        self._harga_pair_cache = None   # dibangun ulang di _compute_pivot
        self._ri_bal_cache = None   # v3.9.23 — cache pasangan per (df, h)
        self._cached_pivot = None
        self._cached_h = None
        # v3.9.55 — F8: data baru → auto-fit SEKALI lagi saat render pertama
        reset_autofit_once(self)
        if self._shared_cache is not None:
            self._shared_cache.clear()
        self._aktif_lookup = {}
        self._kategori_lookup = {}   # v3.9.13 — diisi ulang di _compute_pivot
        self._so_source_lookup = {}  # v3.9.19 — diisi ulang di _compute_pivot
        self._tnum = None  # reset cache to_numeric(Tanggal)
        # v3.11.56 — U2: data baru → permintaan fokus deep-link lama basi
        # (row_snaps/iid segera berganti — lihat _render_rows).
        self._pending_focus = None
        self._pending_focus_st = None
        # v3.9.33 — AUDIT FIX (48-d HIGH / P0): data berganti → semua clone
        # ⛶ hidup menampilkan salinan baris LAMA (iid sama, pasangan beda)
        # → DITUTUP + generasi naik (guard handler ✓/double-click clone).
        self._render_gen += 1
        self._close_stale_clones()
        # v3.9: pulihkan layout bila sedang di-perbesar ⤢ (data baru =
        # layout baru — jangan terjebak setengah-collapse)
        if getattr(self, "_expander", None) is not None:
            self._expander.reset()
        # v3.9.22 — DEFAULT H DINAMIS: data baru → H di-reset ke tanggal SO
        # NONZERO terakhir, lalu v3.11.11 di-SNAP ke hari SO STANDAR
        # {7,14,25} terdekat ke belakang (user: "nilai H bisa gak detect
        # tanggal terdekat? ... H itu umum nya hanya 7, 14, dan 25 aja" —
        # supersede permintaan v3.9.22 "tanggal 26"). set() men-trigger
        # listener tab lain (chip PCS/Laporan/Komparasi ikut); nilai sama
        # → no-op. Pola reset kategori default DEVIASI tetap.
        # FIX 6d1-02 — counter _load_depth (class-level) menahan SEMUA
        # listener _on_shared_h_changed selama blok ini (instance ini +
        # saudara GR/PCS): dulu set() me-render DI TENGAH load dengan
        # filter kategori/kolom/aktif LAMA (render #1 = 0 baris + status
        # salah) sebelum reset filter di bawah → render #2 dari akhir
        # load_data. Kini SATU render di akhir load_data (state filter
        # baru sudah diterapkan).
        type(self)._load_depth += 1
        try:
            # v3.11.56 — PRE-SET PRA-PIPELINE: H dikunci user SEBELUM
            # pipeline (h_preset settings.json — kartu pra-pipeline tab
            # 🚀 Proses) → data baru TIDAK men-snap H ke tanggal SO
            # terakhir; render pertama LANGSUNG memakai H pilihan user
            # (permintaan user: "biar gak nunggu loading 2x"). Kunci
            # dilepas clear_preset() (checkbox "Auto" kartu pra-pipeline).
            _preset_locked = (bool(getattr(self._h_state, "preset_locked",
                                           False))
                              if self._h_state is not None else False)
            _new_h = self._default_h_from_data(data)
            if _new_h is not None and not _preset_locked:
                if self._h_state is not None:
                    self._h_state.set(_new_h)
                    self.tanggal_h = self._h_state.h
                else:
                    self.tanggal_h = _new_h
            elif self._h_state is not None and self.tanggal_h != self._h_state.h:
                self.tanggal_h = self._h_state.h
        finally:
            type(self)._load_depth -= 1
        if hasattr(self, "_h_chip_var"):
            self._h_chip_var.set(str(self.tanggal_h))
        if self._h_editable and hasattr(self, "tanggal_h_var"):
            self.tanggal_h_var.set(str(self.tanggal_h))
        # v3.9.33 — AUDIT FIX (48-f HIGH sebagian): 0 baris pasca-pipeline →
        # EMPTY STATE + status berpenjelasan aksi (dulu _show_content()
        # TANPA SYARAT → tabel kosong senyap di belakang pipeline
        # "SELESAI" hijau — user tak tahu harus cek folder data/RootPath;
        # pola teks lama "Belum ada data." dipertahankan di awal).
        _data_empty = data is None or getattr(data, "empty", True)
        if not _data_empty:
            self._show_content()
        for c in self._col_sel:
            self._col_sel[c] = None
        self.header_filters.clear_all()
        # v3.9.13: isi combobox KATEGORI dari kolom data (merge "21. DBS
        # Kategori" di append1) + reset seleksi — "Semua" = tanpa filter.
        # v3.11.44 — blok populasi di-extract ke _repopulate_kategori_combo
        # (dipakai juga on_kategori_manual_changed — instant-apply kategori
        # manual tanpa re-run pipeline).
        # v3.18.6 — guard _load_depth saat reset kategori (pola FIX 6d1-02
        # blok H di atas): broadcast SharedKategori men-SINKRONKAN state
        # saudara (combobox + seleksi) TANPA refresh ganda di tengah load
        # — tiap view me-render sekali di akhir load_data-nya sendiri.
        type(self)._load_depth += 1
        try:
            self._repopulate_kategori_combo()
            self._reset_kategori()
        finally:
            type(self)._load_depth -= 1
        # v3.9.49 — filter AKTIF/NON direset ke 'Semua' tiap load data
        # (pola _reset_kategori; kolom pindahan dari tabel → filter).
        if hasattr(self, "_aktif_var"):
            self._reset_aktif()
        # v3.19.1 — filter CEK multi-pilih ikut di-reset (pola AKTIF/NON).
        if getattr(self, "_cek_bar", None) is not None:
            self._reset_cek()
        if _data_empty:
            self._show_empty()
            self.status_var.set(
                "Belum ada data — 0 baris terbaca dari pipeline "
                "(cek folder data / RootPath di tab Config).")
            return
        # (v3.2) lazy refresh: hanya compute bila tab ini sedang terlihat;
        # tab lain menunggu dipilih (app memanggil ensure_refreshed).
        if self.winfo_ismapped():
            self._refresh()
        else:
            self._dirty = True


    # =========================================================================
    # RENDER (async + batched — logika filter identik versi lama)
    # =========================================================================
    def _refresh(self, sync: bool = False):
        if self.data is None or self.data.empty:
            self.status_var.set("Belum ada data.")
            return
        if self._busy:
            self._pending = True
            return
        self._busy = True
        st = {
            # v3.9.13: seleksi kosong = filter aktif (0 baris) — jangan
            # ditelan truthiness `if s` (set() dari HeaderFilter baru
            # berarti "tidak ada baris", bukan "tanpa filter").
            "col_sel": {c: s for c, s in self._col_sel.items()
                        if s is not None},
            "tanggal_h": self.tanggal_h,
            "kategori": self._kategori_sel,   # v3.9.13
            "aktif": self._aktif_sel,         # v3.9.49 — filter AKTIF/NON
            "cek": self._cek_sel,             # v3.19.1 — CEK multi-pilih
        }

        def work():
            # FIX D-01 (audit 2-d): capture data & H SEKALI di awal job.
            # Dulu cache.get/put + _compute_pivot membaca self.data /
            # self.tanggal_h BERULANG selama compute — main thread
            # (load_data setelah pipeline / Apply H) bisa menukarnya di
            # tengah → entry cache (data_baru, h_baru) berisi pivot
            # (data_lama, h_lama) → refresh berikutnya HIT cache basi:
            # angka pipeline LAMA tampil dengan data BARU, senyap.
            # Kini seluruh operasi job memakai identitas pra-capture.
            data = self.data
            h = self.tanggal_h
            # v3.9.53 — FILE deviasi (sumber kolom Dev. Bulan Lalu + analisa
            # CEK lalu-kini) di-capture SEKALI di awal job (pola FIX D-01);
            # identitasnya jadi BAGIAN KUNCI SharedPivotCache → file
            # berganti (load baru/tutup di tab ⚖) otomatis cache-MISS →
            # pivot dihitung ulang dgn file baru (on_lalu_file_changed
            # juga clear + refresh — dua lapis anti-stale).
            lalu_df = (self._lalu_provider() if self._lalu_provider
                       else None)
            if lalu_df is not None:
                lalu_map, lalu_label = dev_lalu_qty_map(lalu_df, h=h)
            else:
                lalu_map, lalu_label = {}, None
            pivot = None
            cache = self._shared_cache
            if cache is not None:
                # v3.9: lock dipegang SELAMA get+compute+put — GR & PCS
                # bisa refresh bersamaan (Apply H); tanpa lock kedua thread
                # sama-sama miss → compute dobel + entry tertimpa.
                with cache.lock:
                    pivot = cache.get(data, h, lalu_df)
                    if pivot is None:
                        pivot = self._compute_pivot(data, h, lalu_map,
                                                     lalu_label)
                        if pivot is not None:
                            cache.put(data, h, pivot, lalu_df)
            else:
                pivot = self._compute_pivot(data, h, lalu_map, lalu_label)
            self._cached_pivot = pivot
            self._cached_h = h
            out = self._prepare_rows(st)
            # v3.11.56 — U2: echo snapshot STATE FILTER job ini (col_sel +
            # kategori + aktif — guard konsumsi _pending_focus: render
            # dgn state LAMA tak boleh memakan request deep-link; lihat
            # _consume_pending_focus).
            out["_focus_guard"] = {"col_sel": st["col_sel"],
                                  "kategori": st["kategori"],
                                  "aktif": st["aktif"]}
            return out

        def done(payload):
            self._render_rows(payload)

        # FIX B-01: _busy wajib di-reset saat compute GAGAL — tanpa ini
        # view mati permanen setelah 1x error (Apply H / filter / reset
        # berikutnya ditelan senyap oleh guard `if self._busy: return`).
        def on_error(err):
            self._busy = False
            self._pending = False
            self.status_var.set(f"⚠ Gagal menghitung deviasi: {err}")

        run_async(self, work, done, overlay=self.overlay,
                  loading_text="Menghitung deviasi…", on_error=on_error,
                  sync=sync)



    def _render_rows(self, payload: dict):
        # v3.9.33 — AUDIT FIX (48-d HIGH / P0): baris/iid di-render ulang
        # (_fp_map/_row_snaps segera diganti di bawah) → clone ⛶ yang
        # masih hidup memegang salinan LAMA (iid sama, pasangan berbeda)
        # → DITUTUP (clone basi lebih buruk daripada tertutup) + generasi
        # naik (guard handler ✓/double-click clone).
        self._render_gen += 1
        self._close_stale_clones()
        self.tree.delete(*self.tree.get_children())
        self._update_headings()
        self.header_filters.refresh_icons()
        self._fp_map = payload.get("fp_map", {})
        self._row_snaps = payload.get("row_snaps", {})
        # v3.11.15 — teks CEK utuh per iid (sumber sort/auto-fit/clone).
        # v3.20.0 — _cek_map tetap MENTAH utuh (tooltip/sort/parser ▲▼);
        # teks DISPLAY (ringkas/lengkap) hidup di _cek_disp_map (auto-fit
        # pengukuran lebar + nilai filter clone ⛶ — WYSIWYG).
        self._cek_map = payload.get("cek_map", {})
        self._cek_disp_map = payload.get("cek_disp_map", {})
        # v3.9.2 — cell minus per-cell (dipasang ulang juga setelah sort/clone)
        self._neg_cells = payload.get("neg_cells", [])
        self._zero_cells = payload.get("zero_cells", [])
        # v3.11.30 — sel CEK COM Tinggi/Rendah (dipasang ulang pasca
        # sort/clone — pola _neg_cells).
        self._com_tinggi_cells = payload.get("com_tinggi_cells", [])
        self._com_rendah_cells = payload.get("com_rendah_cells", [])
        # v3.23.19 — RESTORE sel Resto resto terpilih-config (dipasang
        # ulang pasca sort/clone — pola _neg_cells; engine meng-emisi
        # payload 'resto_khusus_cells' bila self.resto_highlight terisi —
        # default [] = polos v3.23.17–18).
        self._resto_khusus_cells = payload.get("resto_khusus_cells", [])
        # v3.9.18 — highlight kolom Deviasi & SO_H (dipasang ulang juga
        # setelah sort/clone — delete+reinsert me-reset tag cell)
        self._hl_cells = payload.get("hl_cells", [])
        # ringkasan (baris · total deviasi · anomali) ada di status footer —
        # KPI row atas tabel sudah dihapus (v3.2)
        self.status_var.set(payload["status"])

        def render_done():
            # v3.9.2: tag PER-CELL setelah semua item ter-insert
            self._reapply_render_decorations(self.tree)
            # v3.9.55 — F8: auto-fit kolom SEKALI per muat data (user:
            # "waktu pertama kali buka program sudah diset ke auto fit").
            autofit_tree_once(self, self.tree)
            # v3.11.56 — U2: deep-link selesai render → pilih + gulir ke
            # baris pasangan (filter sudah ter-apply pra-refresh oleh
            # focus_pair; guard _focus_guard memastikan render ini milik
            # request — render filter basi dilewati).
            self._consume_pending_focus(payload)
            self._busy = False
            if self._pending:
                self._pending = False
                self._refresh()
            elif self._pending_sort:
                # FIX B-08 (audit 2-b): mainkan sort yang mengantre saat
                # render batch — dulu klik sort saat rendering dibuang
                # SENYAP (tampak "tidak jalan").
                # v3.9.55 — pending_sort kini 3-tupel (col, reverse, parse)
                # — sort analisa CEK (tombol ▲/▼) juga bisa mengantre.
                col, rev, pse = self._pending_sort
                self._pending_sort = None
                self._sort_by(col, reverse=rev, parse=pse)

        insert_tree_items(self.tree, payload["items"], batch=500,
                          on_done=render_done)

    def _reapply_render_decorations(self, tree):
        """v3.9.49 — pasang ulang SEMUA dekorasi render pasca-insert/sort/
        filter-clone: tag per-cell (minus/nol/highlight). Satu pintu supaya
        semua jalur (render_done · _sort_by · on_after_filter clone ·
        on_render_done clone) konsisten.
        v3.9.51 — + reposisi strip header kolom In (HeadingTintOverlay).
        v3.9.55-59 — + merge-vertikal nilai nama/rank (era sticky).
        v3.9.60 — nilai PER-BARIS dari payload (bukan bagian dekorasi).
        v3.9.61 — band kelompok DIHAPUS (sekat warna dilepas user);
        dekorasi tinggal tag per-cell + tint header.
        v3.11.27 — _static_merge_layout DIBUBARKAN (merge-vertikal
        dibongkar total — tabel datar per-baris; nilai CEK datang utuh
        dari payload, TANPA re-layout pasca-sort).
        v3.11.32 — ZEBRA PER-GRUP dikembalikan (user: 'tiap nama barang
        yang beda ada semacam penanda visual oh ini sudah grup barang
        lain') — tag evenrow/oddrow dipasang dinamis per-kelompok Nama
        Barang kontigu di urutan tampak saat ini (bukan dibakar di
        payload — ikut urutan sort aktif)."""
        self._reapply_cell_tags(tree)
        self._apply_group_zebra(tree)
        _tint = getattr(tree, "_heading_tint", None)
        if _tint is not None and getattr(_tint, "_alive", False):
            with contextlib.suppress(tk.TclError):
                _tint.refresh()

    def _apply_group_zebra(self, tree):
        """v3.11.32 — zebra per-grup Nama Barang. Walk tree.get_children
        di URUTAN TAMPAK SAAT INI, lookup Nama Barang per iid lewat
        self._row_snaps; tiap kali Nama Barang berubah dari baris
        sebelumnya → toggle paritas (evenrow/oddrow). Hasilnya: kelompok
        barang kontigu mendapat pita latar sama; batas grup kelihatan
        instan. Idempoten (strip zebra tag lama sebelum re-apply).

        Berlaku utk tabel utama + clone ⛶ (tree dilewatkan param). Tag
        evenrow/oddrow sudah di-configure di _setup_tags (slate halus
        #ffffff / #f8fafc). Tag per-cell (com_tinggi_cell etc.) hanya
        set foreground → bg zebra tembus (Tk precedence bg cell > bg row
        HANYA bila cell tag set background — com_*_cell tidak)."""
        try:
            children = list(tree.get_children(""))
        except (tk.TclError, AttributeError):
            return
        if not children:
            return
        snaps = self._row_snaps
        prev_barang = None
        grp_parity = 0          # 0 = evenrow, 1 = oddrow
        for iid in children:
            snap = snaps.get(str(iid)) or {}
            barang = str(snap.get("barang", ""))
            if barang != prev_barang:
                grp_parity ^= 1
                prev_barang = barang
            zebra_tag = "evenrow" if grp_parity == 0 else "oddrow"
            existing = list(tree.item(iid, "tags") or ())
            # buang zebra tag sebelumnya (idempotent), pertahankan tag lain
            cleaned = [t for t in existing if t not in ("evenrow", "oddrow")]
            cleaned.append(zebra_tag)
            tree.item(iid, tags=tuple(cleaned))

    def _reapply_cell_tags(self, tree):
        """v3.9.2 — pasang ulang tag per-cell minus di tree manapun
        (tabel utama / clone ⛶). Sort = delete+reinsert → tag cell hilang
        → dipanggil lagi dari _sort_by dan on_render_done clone."""
        if not self._cell_tags:
            return
        # v3.9.42 — audit 61-c P1-2: guard list-non-kosong DIHAPUS —
        # render baru TANPA sel minus harus MENGHAPUS sel lama (list
        # kosong = clear di overlay — semantik replace); guard lama
        # meninggalkan label overlay STALE (nilai/warna lama menimpa
        # data baru — iid deterministik row_i).
        apply_cell_tag(tree, "neg_cell", self._neg_cells)
        apply_cell_tag(tree, "zero_cell", self._zero_cells)
        # v3.9.18 — highlight kolom Deviasi & SO_H (Tk 9; no-op Tk 8)
        apply_cell_tag(tree, "hl_cell", self._hl_cells)
        # v3.11.30 — warna sel CEK COM Tinggi/Rendah (Tk 9; no-op Tk 8 —
        # fallback tag baris sudah dibawa items payload render).
        apply_cell_tag(tree, "com_tinggi_cell", self._com_tinggi_cells)
        apply_cell_tag(tree, "com_rendah_cell", self._com_rendah_cells)
        # v3.23.19 — sel Resto resto terpilih-config (Tk 9; no-op Tk 8 —
        # pola com_* cell).
        apply_cell_tag(tree, "resto_khusus_cell", self._resto_khusus_cells)


    # =========================================================================
    # ⛶ PERBESAR (fullscreen)
    # =========================================================================
    def _maximize(self):
        mode_label = "GR" if self.satuan_mode == "GR" else "PCS"

        def filter_setup(new_tree):
            # v3.6: funnel ⧩ + sort jalan juga di window besar
            # FIX B-02 (audit 2-b): on_after_filter — tag minus per-cell
            # dipasang ulang setelah filter clone REBUILD (delete+insert);
            # fix v3.9.5 19-a #3 dulu hanya diterapkan di komparasi/laporan.
            # v3.9.56 — value_get merge-aware: filter clone ⛶ by Nama
            # Barang/Rank mencocokkan nilai RAW snapshot (kelompok UTUH
            # lolos; v3.9.60 nilai tree kini per-baris — RAW tetap kanonik).
            attach_clone_filters(
                new_tree,
                [c[0] for c in self.COLUMNS if c[0] != "✓"],
                get_values=self._col_values,
                value_get=self._merge_value_get,
                on_sort=lambda c, d, t=new_tree: self._sort_by(c, reverse=d,
                                                               tree=t),
                on_after_filter=lambda t=new_tree:
                    self._reapply_render_decorations(t))

        win, new_tree = open_tree_maximized(
            self.tree, f"Deviasi {mode_label} — CEK Anomaly",
            setup_tags=lambda t: self._setup_tags(t),
            on_double_click=self._on_double_click,
            on_filter_setup=filter_setup,
            on_render_done=self._reapply_render_decorations)  # v3.9.2/49 per-cell
        # v3.9.33 — AUDIT FIX (48-d HIGH / P0): catat clone hidup +
        # generasi render saat dibuka (guard handler + penutupan saat
        # re-render — lihat _close_stale_clones).
        self._register_clone(win, new_tree)
        # v3.9.51 — strip header kolom In jalan juga di clone ⛶ (overlay
        # milik tree clone; label anak tree → mati otomatis saat window
        # clone ditutup).
        with contextlib.suppress(tk.TclError):
            HeadingTintOverlay(new_tree, list(self.IN_COLS),
                               self.IN_HEADER_COLOR)
        # v3.9.61 — tanpa band kelompok di clone ⛶ (sekat warna dihapus);
        # nilai nama/rank sudah per-baris di salinan item clone.
        # v3.2: kolom ✓ aktif juga di window perbesar (iid identik)
        new_tree.bind("<Button-1>", self._on_tree_click, add="+")
        # v3.11.48 — FIX audit #8: CellTooltip juga di clone ⛶ (sebelumnya
        # tip tidak muncul di window maximize — padahal scenario utama user
        # "cek CEK panjang" sering di maximize). Provider pakai instance
        # method self._tip_provider (_cek_map keys konsisten krn clone
        # preserve iid; baca dari self.tree asli — tree.set di clone juga
        # valid krn iid sama, TAPI col Nama Barang pakai new_tree.set utk
        # pastikan nilai clone tree yg dipakai).
        def _clone_tip_provider(iid: str, col: str) -> str | None:
            if col == "CEK":
                txt = (self._cek_map.get(str(iid))
                       if self._cek_map else None)
                if not txt:
                    return None
                # v3.20.0 — mirror _tip_provider utama: tampil bila sel
                # display menyembunyikan segmen (Ringkas) / teks panjang.
                _disp = self._cek_disp_map.get(str(iid))
                if txt != _disp or len(txt) >= 20:
                    return txt
                return None
            if col == "Nama Barang":
                try:
                    txt = new_tree.set(iid, col)
                except tk.TclError:
                    return None
                if not txt or txt == "-":
                    return None
                return txt if len(txt) >= 30 else None
            return None

        clone_tip = CellTooltip(
            new_tree, provider=_clone_tip_provider,
            delay_ms=500, max_width=540)
        # simpan di win supaya tidak GC; destroy saat clone window ditutup.
        win._cell_tip = clone_tip
        # destroy saat window clone ditutup (pola _close_stale_clones).
        def _on_clone_close():
            with contextlib.suppress(Exception):
                clone_tip.destroy()
        win._cell_tip_cleanup = _on_clone_close
        return win, new_tree

    def _register_clone(self, win, new_tree):
        """v3.9.33 — AUDIT FIX (48-d HIGH / P0): catat window clone ⛶ yang
        hidup + generasi render saat dibuka (tree clone diberi atribut
        _view_gen; handler ✓/double-click memeriksanya)."""
        new_tree._view_gen = self._render_gen
        self._clone_wins.append(win)

    def _close_stale_clones(self):
        """v3.9.33 — AUDIT FIX (48-d HIGH / P0): tutup SEMUA clone ⛶ yang
        masih hidup — dipanggil saat data/re-render mengganti baris (iid
        dipetakan ulang; clone basi men-toggle pasangan SALAH). Window
        yang sudah ditutup user cukup dibersihkan dari daftar.

        v3.11.48 — FIX audit #8: destroy CellTooltip clone SEBELUM window
        di-destroy (pola _on_view_destroy — explicit cleanup)."""
        for w in self._clone_wins:
            try:
                if w.winfo_exists():
                    # v3.11.48 — cleanup CellTooltip clone dulu
                    cleanup = getattr(w, "_cell_tip_cleanup", None)
                    if cleanup is not None:
                        with contextlib.suppress(Exception):
                            cleanup()
                    w.destroy()
            except tk.TclError:
                pass
        self._clone_wins = []

    def _on_tanggal_h_change(self):
        """Apply H dari tab GR (v3.9: satu-satunya jalur ubah H).

        Nilai baru disimpan ke SharedTanggalH → listener (tab PCS +
        Laporan + tab GR sendiri) ikut refresh.
        v3.9.5 FIX (audit 19-c #2 — P2): dulu refresh eksplisit JUGA
        dijalankan setelah set() — padahal listener GR sendiri sudah
        me-render → GR dirender 2× tiap klik Apply (sort/selection
        ter-reset dua kali, waktu render 2×). Kini refresh eksplisit
        hanya bila H TIDAK berubah (listener tidak menembak; perilaku
        lama Apply = re-render tetap terjaga)."""
        try:
            new_h = int(self.tanggal_h_var.get())
        except ValueError:
            # v3.9.59 — AUDIT FIX 2d-09: judul dialog EN 'Invalid' →
            # konvensi app Indonesia (pola widgets._validate_int).
            messagebox.showwarning("Input tidak valid",
                                   "Tanggal H harus angka",
                                   parent=self.winfo_toplevel())
            self.tanggal_h_var.set(str(self.tanggal_h))
            return
        if not (1 <= new_h <= 31):
            messagebox.showwarning("Input tidak valid",
                                   "Tanggal H harus 1-31",
                                   parent=self.winfo_toplevel())
            self.tanggal_h_var.set(str(self.tanggal_h))
            return
        changed = False
        if self._h_state is not None:
            # set() memicu listener (PCS + Laporan + GR sendiri) — refresh
            # #1 terjadi di listener; hanya jalan bila H benar-benar berubah
            changed = self._h_state.set(new_h)
        if not changed or self._dirty:
            # H sama (listener tidak menembak) / view belum pernah dirender
            # → refresh eksplisit tetap diperlukan (Apply = re-render)
            self.tanggal_h = new_h
            self._cached_pivot = None
            self._refresh()

    def _on_shared_h_changed(self, new_h: int):
        """Listener tab pengikut (v3.9): H diubah/reset → ikut tanpa input.

        Chip/entry nilai H diperbarui + pivot cache dilonggarkan + refresh
        (bila tab belum pernah dilihat: tetap dirty, di-refresh saat
        tab dibuka — ensure_refreshed)."""
        self.tanggal_h = int(new_h)
        self._cached_pivot = None
        self._cached_h = None
        if hasattr(self, "_h_chip_var"):
            self._h_chip_var.set(str(new_h))
        # FIX B-07: sync juga entry H di tab GR (reset dari tab lain)
        if self._h_editable and hasattr(self, "tanggal_h_var"):
            self.tanggal_h_var.set(str(new_h))
        # FIX 6d1-02 — load_data (instance ini / saudara GR-PCS) sedang
        # berjalan: JANGAN refresh di tengah load dengan state filter lama
        # — akhir load_data memanggil _refresh/_dirty tunggal dengan state
        # filter baru (lihat _load_depth).
        if type(self)._load_depth > 0:
            return
        if self._dirty:
            return          # belum pernah dirender — refresh saat tab dibuka
        # FIX C-08 (audit 2-c): pane TIDAK terlihat → cukup _dirty (pola
        # laporan/komparasi v3.9.5 audit 19-c #3) — dulu _prepare_rows
        # + render penuh dijalankan untuk tab tersembunyi (pemborosan;
        # pivot tetap 1× via SharedPivotCache, hanya render yang terbuang).
        if not self.winfo_ismapped():
            self._dirty = True
            return
        if self.data is not None and not self.data.empty:
            self._refresh()

    def _reset_filter(self):
        for c in self._col_sel:
            self._col_sel[c] = None
        self.header_filters.clear_all()
        self._reset_kategori()   # v3.9.13 — combobox kategori ikut di-reset
        self._reset_aktif()      # v3.9.49 — combobox AKTIF/NON ikut di-reset
        self._reset_cek()        # v3.18.7 — combobox CEK ikut di-reset
        # FIX B-07: ✕ Reset Filter kini juga me-reset TANGGAL H ke default
        # — sebelumnya nilai H lama tetap aktif, semantik reset tidak total
        # dan membingungkan. (v3.9: reset lewat SharedTanggalH supaya KEDUA
        # tab Deviasi GR & PCS ikut kembali.)
        # v3.9.22: default = tanggal SO nonzero terakhir (dulu konstan 25;
        # user: "Tanggal harusnya tanggal 26 bukan dari tanggal 25") —
        # fallback 26 bila data tak ber-SO.
        # v3.11.11: _default_h_from_data kini di-SNAP ke hari SO standar
        # {7,14,25}; fallback tanpa-SO kembali KONSTAN 25 (deterministik —
        # konstanta pra-v3.9.22; deteksi kalender hanya dipakai app saat
        # STARTUP sebelum ada data).
        # v3.9.5 FIX (audit 19-c #2): H berubah → listener GR sendiri sudah
        # me-render; refresh eksplisit hanya bila H TIDAK berubah (dulu:
        # dobel render tiap reset).
        # v3.11.56 — PRE-SET: H terkunci pra-pipeline (preset_locked) →
        # ✕ Reset Filter TIDAK men-snap H ke default data (kunci tetap
        # dipegang user; lepas kunci lewat checkbox "Auto" kartu
        # pra-pipeline tab 🚀 Proses).
        if (self._h_state is not None
                and getattr(self._h_state, "preset_locked", False)):
            _default_h = int(self._h_state.h)
        else:
            _default_h = self._default_h_from_data(self.data) or 25
        h_changed = self.tanggal_h != _default_h
        if h_changed:
            self.tanggal_h = _default_h
            self._cached_pivot = None
            self._cached_h = None
            if self._h_state is not None:
                # set() men-trigger listener tab lain (termasuk entry/chip H);
                # pivot dihitung ulang 1× lewat SharedPivotCache.
                self._h_state.set(_default_h)
            if self._h_editable and hasattr(self, "tanggal_h_var"):
                self.tanggal_h_var.set(str(_default_h))
            if hasattr(self, "_h_chip_var"):
                self._h_chip_var.set(str(_default_h))
        if not h_changed or self._dirty:
            self._refresh()


    def _sort_by(self, col: str, reverse: bool = True, tree=None,
                 parse=None, value_get=None):
        """Sort kolom — engine LINEAR v3.3 (delete+reinsert, bukan
        treemove O(n²) yang membekukan UI di tabel besar).
        v3.9.2: delete+reinsert me-reset tag PER-CELL → dipasang ulang.
        v3.9.6: parser Indonesia utk kolom numerik + 'Dev to BOM%'
        (persen) — nilai format '1.234.567'/'(5,00)%' kini terurut benar.
        v3.9.55 — (a) parse bisa di-pass pemanggil (tombol analisa CEK ▲/▼
        memakai parser tuple (tier, pct)); (b) kolom Nama Barang memakai
        value_get dari snapshot — kunci sort nilai PENUH per baris
        supaya kelompok bergerak utuh + urutan dalam kelompok stabil.
        v3.11.15 — (a) + kolom CEK memakai value_get _cek_map; (b)
        dekorasi (tag cell) dipasang lewat on_done sort — jalur insert
        BATCHED (≥1500 baris) dulu memasangnya saat tree masih PARSIAL
        (bug laten era v3.9.72; sinkron tetap dipanggil sebelum return).
        v3.11.27 — kolom Rank DIHAPUS (cabangnya dibongkar); sort CEK
        kini PER-BARIS dgn kunci (rank numerik, teks): prefiks "Rank N"
        teks CEK diparse sbg INT (leksikografis 'Rank 10' < 'Rank 2'
        dihindari), label sisa teks sbg tiebreak — kelompok barang
        searisan rank berdekatan (rank = properti kelompok — konstan
        semua barisnya)."""
        if self._busy and tree is None:
            # FIX B-08 (audit 2-b): sort saat render batch → ANTRE, bukan
            # dibuang senyap (fix v3.9.5 19-b #6 dulu hanya sampai komparasi
            # & laporan — view ini terlewat).
            self._pending_sort = (col, reverse, parse)
            return   # render batch masih berjalan — sort ditunda (v3.3)
        tree = tree if tree is not None else self.tree
        # v3.9.34 — Out_H/BK_H keluar tampilan; Nominal masuk parser
        # format Indonesia (mis. '(1.825)' → -1825, '-' → 0).
        # v3.11.27 — "Rank" keluar daftar (kolomnya dihapus).
        # v3.20.1 — Rank KEMBALI sbg kolom tabel (pengganti SO_H+2) →
        # parser numerik (urut 1,2,…,10 numerik — bukan leksikografis
        # '10' < '2'); SO_H+2 keluar daftar (kolomnya dihapus).
        numeric_like = col in (
            "SO_H-2", "SO_H-1", "In_H-1", "SO_H", "In_H",
            "SO_H+1", "In_H+1", "Rank", "Sistem", "Deviasi",
            "Nominal", "Dev to BOM%", "Dev. Bulan Lalu")
        if parse is None:
            parse = self._parse_num_id if numeric_like else None
        # v3.9.55 — kunci sort kolom merge-vertikal dari sumber RAW.
        # v3.11.16 — value_get eksplisit dari pemanggil (analisa ▲▼:
        # label PER-BARIS _cek_map) MENGUNGGULI default kolom.
        if value_get is None:
            if col == "Nama Barang":
                _snaps = self._row_snaps

                def _vg_barang(iid, _s=_snaps):
                    return str((_s.get(str(iid)) or {}).get("barang", ""))
                value_get = _vg_barang
            elif col == "CEK":
                # v3.11.30 — kunci sort = teks CEK PER-BARIS murni
                # (_cek_map — label anomali + segmen analisa; prefiks
                # Rank dihapus total) — sort teks biasa (label utama
                # mengelompokkan baris sejenis).
                _cmap = self._cek_map

                def _vg_cek(iid, _c=_cmap):
                    return str(_c.get(str(iid), ""))
                value_get = _vg_cek
        sort_tree_by_column(
            tree, col, reverse=reverse, parse=parse,
            value_get=value_get,
            on_done=lambda t=tree: self._reapply_render_decorations(t))




    def _auto_fit(self):
        """v3.4 — auto-fit lebar semua kolom ke konten."""
        auto_fit_columns(self.tree)

    # =========================================================================
    # DOUBLE-CLICK → POPUP (tree-agnostic via event.widget)
    # =========================================================================
    def _on_double_click(self, event):
        if self.data is None or self.data.empty:
            return

        tree = event.widget
        # v3.9.33 — AUDIT FIX (48-d HIGH / P0): clone ⛶ generasi lama
        # (dibuka sebelum re-render terakhir) → snapshot H/_row_snaps
        # tidak lagi cocok dgn baris clone → DIABAIKAN senyap.
        if getattr(tree, "_view_gen", None) not in (None, self._render_gen):
            return
        row_iid = tree.identify_row(event.y)
        if not row_iid:
            return

        # v3.3: double-click di sel kolom ✓ = toggle follow-up
        # (dulu tetap membuka popup detail — kurang intuitif)
        # v3.7 FIX: cocokkan NAMA kolom (bukan posisi display '#1') —
        # setelah kolom ✓ disembunyikan, posisi #1 jatuh ke kolom lain.
        try:
            if identify_to_column(tree, tree.identify_column(event.x)) == "✓":
                self._on_tree_click(event)
                return
        except Exception:
            pass

        values = tree.item(row_iid, "values")
        if not values:
            return

        col_ids = [c[0] for c in self.COLUMNS]
        row_data = dict(zip(col_ids, values))
        # v3.9.55 — pasangan dibaca dari SNAPSHOT RAW (nilai tak
        # terformat → lebih aman; v3.9.60 nilai tree kembali per-baris,
        # snapshot tetap sumber kanonik).
        # _view_gen guard di atas memastikan snapshot cocok dgn render
        # tree ini (clone basi diabaikan).
        _snap = self._row_snaps.get(str(row_iid))
        if _snap is not None:
            nama_barang = _snap.get("barang") or row_data.get("Nama Barang")
            nama_resto = _snap.get("resto") or row_data.get("Resto")
            # T-2 FIX — satuan "" (baris pivot satuan-NaN, pasangan
            # IN-only) dinormalisasi ke None: popup memakai None = TANPA
            # filter satuan; "" lolos guard `is not None` di popup tapi
            # tak pernah cocok di mask SATUAN (NaN → astype(str) 'nan' ≠
            # '') → popup KOSONG utk baris itu.
            satuan = (_snap.get("satuan") or row_data.get("Satuan")
                      or None)
        else:
            nama_barang = row_data.get("Nama Barang")
            nama_resto = row_data.get("Resto")
            satuan = row_data.get("Satuan")

        if not nama_barang:
            return

        # v3.9.18 — POPUP RINGKAS (permintaan user: "pop up di deviasi GR
        # ataupun PCS hanya tampilkan: nama barang, nama resto, nilai
        # saldo akhir, nilai SO, nilai IN, nilai deviasi"): popup source
        # rows lama (JENIS/Nomor/Nomor PO/Tgl-Jam/KATEGORI/SOURCE) DIGANTI
        # tabel ringkas per Tanggal — hanya Nama Barang · Nama Resto ·
        # Saldo Akhir · SO · IN · Deviasi. Popup source rows lama tetap
        # dipakai tab lain (Pivot/Laporan) — tidak tersentuh.
        from src.ui.deviasi_popup import show_deviasi_popup
        root = self.winfo_toplevel()

        show_deviasi_popup(
            root, self.data,
            nama_barang=nama_barang,
            nama_resto=nama_resto,
            satuan=satuan,
            h=self.tanggal_h,
            # v3.19.2 — param in_detail popup DIHAPUS bersama kolom
            # "Keterangan PO" (potensi PO tetap hidup di segmen CEK).
            # v3.11.59 — FIX POPUP 42.17 (P1): teruskan peta + mode saldo
            # sistem (sumber yang sama dgn blok override kolom Sistem di
            # _compute_pivot) supaya Saldo Akhir baris H → Deviasi popup
            # identik kolom Sistem/Deviasi tabel utama. Mode "4217"
            # (default) = override file 42.17; "pivot" = running-stock.
            # getattr: saldo_sistem_map baru diisi load_data (standalone/
            # pra-load → None = perilaku lama).
            saldo_sistem_map=getattr(self, "saldo_sistem_map", None),
            saldo_sistem_mode=self.saldo_sistem_mode,
            # v3.20.0 — teks CEK MENTAH baris ini (_cek_map — utuh di
            # kedua mode tampilan) → kartu 'TEMUAN CEK' per-segmen di
            # popup (rincian lengkap pelengkap mode Ringkas 'label +n').
            cek_text=self._cek_map.get(str(row_iid)),
        )




