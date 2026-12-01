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
import json
import logging
import os
import re
import threading
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import messagebox, ttk
from typing import ClassVar

import numpy as np
import pandas as pd

from ..config import app_base_dir as _app_base_dir  # v3.9.62 — frozen-aware
from ..pipeline.helpers import (  # v3.12.3 — kunci pasangan ternormalisasi
    norm_nama_barang_key,  # (mirror followup.auto_resolve — ☑ level
    norm_nama_resto_key,  #  pasangan utk entri IMPOR/nilai-tergeser)
)
from .anomali_shift import (  # v3.18.1 — label CEK "Shift Deviasi"
    detect_shift_anomalies,  # (engine tab 🚨 Radar Anomali — memo shared)
    shift_segment_text,
)
from .cek_filter import (  # v3.19.1 — filter CEK multi-pilih (match-ANY)
    TANPA_CEK,
    CekFilterBar,
    cek_label_hit,  # v3.18.7 — pindahan utuh ke cek_filter (anti import
    #  melingkar deviasi_view ↔ cek_filter)
)
from .cell_tooltip import CellTooltip  # v3.11.47 — hover tooltip kolom CEK
from .com_analisa import (  # v3.11.7 — segmen CEK "COM Tinggi" (COM
    COM_RENDAH_LABEL,  # v3.11.8 — arah bawah median (sistem > fisik)
    COM_TINGGI_LABEL,  # = pemakaian aktual vs ACR = pemakaian sistem)
    com_gap_map,  # v3.11.8 — peta gabungan dua arah (tinggi/rendah)
)
from .doc_codes import ri_balancing_docs  # v3.9.23 (poin 6)
from .followup import CHECK_OFF, CHECK_ON, FollowUpStore, row_fingerprint
from .nominal_common import (  # v3.9.34 — Nominal; v3.9.51 — Rp; v3.9.53 — lalu file
    _norm_name_lalu,  # v3.9.53 — kunci pasangan file deviasi (mirror komparasi)
    _norm_resto_lalu,  # v3.9.53 — idem (sisi resto)
    _norm_sat_lalu,  # T-4 FIX — idem (sisi satuan — kunci 3-tuple)
    dev_lalu_qty_map,  # v3.9.53 — Dev. Bulan Lalu kuantiti dari FILE deviasi
    fmt_rp_cell,
    lalu_fallback_keys,  # T-4 FALLBACK — pasangan satu-satuan utk drift satuan
    lookup_harga_pair,
)
from .po_keterangan import (  # v3.11 — keterangan PO "Potensi PO belum
    POTENSI_PO_LABEL,  # dibuat" di CEK + popup (32.24/eksternal/campuran)
    potensi_po_map,
    potensi_po_verifiable,  # v3.13.0 — status footer detail IN kosong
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
    filter_disp_mask,  # v3.12.1 — FIX: seleksi ⧩ label-vs-mentah
    fmt_int_id,
    identify_to_column,
    insert_tree_items,
    kategori_blank_mask,  # v3.9.44 — passthrough barang tanpa kategori master
    kategori_filter_mask,  # v3.9.49 — mask seleksi kategori gabungan
    kategori_has_default_values,  # v3.9.49 — entry default hanya bila ada di data
    kategori_passthrough,  # v3.9.45 — passthrough HANYA seleksi default
    open_tree_maximized,
    reset_autofit_once,  # v3.9.55 — F8
    run_async,
    sort_tree_by_column,
    zero_row_filter_message,  # v3.9.68 — pesan jujur 0-baris (⧩ kosong)
)

# FIX 6d1-06 — logger modul: kegagalan pivot_table tidak lagi ditelan
# senyap (kelas pola berulang #5) — penyebab di-log sebelum re-raise ke
# jalur on_error run_async.
_LOG = logging.getLogger("stock_monitoring.deviasi")

# v3.11.40 — RESTO KHUSUS (user: "ada fitur kasih warna khusus untuk
# beberapa Nama resto yang aku mapping ... Saat ini hanya MLGPAR dan
# BDGSEK"): set resto code yang di tandai khusus di kolom Resto tab
# Deviasi GR/PCS. Frozenset — mudah diperluas (tambah code resto lain).
# Match case-insensitive + strip (lihat _prepare_rows) supaya drift
# whitespace/case data tetap tertangkap.
RESTO_KHUSUS = frozenset({"MLGPAR", "BDGSEK"})


def _fmt_selisih_gap(v: float) -> str:
    """v3.11.7 — format selisih di atas median utk segmen "COM Tinggi":
    bertanda, ribuan '.', desimal ',' (gaya format analisa lalu→kini —
    3-replace konsisten formatter app). v3.11.8 — dipakai juga arah
    "COM Rendah" (nilai dilaporkan NEGATIF: selisih di bawah median)."""
    return (f"{float(v):+,.1f}"
            .replace(",", "\u00a0").replace(".", ",")
            .replace("\u00a0", "."))


class SharedPivotCache:
    """Cache pivot Deviasi yang DIBAGI antar view GR & PCS (v3.3).

    _compute_pivot() tidak bergantung satuan (filter GR/PCS terjadi di
    _prepare_rows) — sebelumnya tab DEVIASI GR dan DEVIASI PCS masing-
    masing menghitung pivot identik 2× (waktu + memori ganda).

    v3.9: + lock — Apply H kini me-refresh GR & PCS BERSAMAAN (shared H);
    tanpa lock kedua thread bisa sama-sama cache-miss → compute dobel +
    entry tertimpa objek berbeda (tes "objek DataFrame sama" gagal
    intermiten). Dengan lock: 1 compute, pemakai kedua dapat objek sama.
    """

    def __init__(self):
        self._entry: tuple | None = None   # (data_ref, h, pivot_df, lalu_ref)
        self.lock = threading.Lock()

    def get(self, data, h, lalu=None):
        # v3.9.53 — identitas FILE deviasi (sumber kolom 'Dev. Bulan
        # Lalu') menjadi BAGIAN KUNCI: file berganti (load/tutup tab ⚖)
        # → otomatis miss → pivot dihitung ulang dgn file baru (entri
        # basi mustahil — tanpa ini pivot (data,h) lama terus di-hit).
        # Default lalu=None = perilaku lama (pemanggil tanpa file).
        ent = self._entry
        if (ent is not None and ent[0] is data and ent[1] == h
                and ent[3] is lalu):
            return ent[2]
        return None

    def put(self, data, h, pivot, lalu=None):
        self._entry = (data, h, pivot, lalu)

    def clear(self):
        self._entry = None


class SharedTanggalH:
    """State TANGGAL H yang DIBAGI antar tab Deviasi GR & PCS (v3.9).

    Permintaan user: input H cukup 1× dan berlaku di KEDUA tab — sebelumnya
    tiap tab punya entry H sendiri (harus input 2×, nilai bisa beda).

    - Tab 📦 Deviasi GR memegang input + tombol "Apply H" (satu-satunya
      jalur mengubah H).
    - Tab 🧩 Deviasi PCS berlangganan: saat H berubah, chip nilai H di UI
      diperbarui + view di-refresh (pivot cache dibagi, jadi hitung 1×).
    """

    # v3.11.11 — hari SO STANDAR (user: "H itu umum nya hanya 7, 14, dan
    # 25 aja"): default H di-snap ke nilai terdekat ke BELAKANG dari
    # himpunan ini (contoh user: sekarang tgl 28 → H 25; sekarang tgl 20
    # → H 14). Dipakai _default_h_from_data (load_data/✕ Reset Filter)
    # dan nilai awal SharedTanggalH di app (sebelum ada data).
    STANDARD_H_DAYS: ClassVar[tuple] = (7, 14, 25)

    def __init__(self, initial: int = 26):
        """v3.9.22: fallback awal 26 (user: "Tanggal harusnya tanggal 26
        bukan dari tanggal 25" — data rekap user kini sampai tanggal 26;
        setelah data dimuat nilai di-reset DINAMIS oleh DeviasiView.
        load_data). v3.11.11: reset dinamis kini di-SNAP ke hari SO standar
        {7,14,25} (permintaan user terbaru — lihat detect_standard_h);
        app meng-inject nilai awal hasil deteksi hari-ini.
        v3.11.56 — PRE-SET: bila initial berasal dari h_preset settings
        (user set SEBELUM pipeline), app juga memanggil lock_preset() →
        load_data/✕-reset TIDAK men-snap H ke data (render pertama
        langsung pakai H pilihan user — tanpa re-render kedua)."""
        self._h = int(initial)
        self._listeners: list[Callable] = []
        # v3.11.56 — True = H dikunci nilai user (pra-pipeline); auto-snap
        # data dilewati sampai clear_preset() dipanggil (tombol "Auto").
        self.preset_locked = False

    def lock_preset(self, h: int) -> None:
        """v3.11.56 — kunci H ke nilai pilihan user (pra-pipeline): set
        nilai + tandai locked (load_data/✕-reset tidak menimpa)."""
        self.preset_locked = True
        self.set(int(h))

    def clear_preset(self) -> None:
        """v3.11.56 — lepas kunci: kembali ke auto-deteksi (snap data)."""
        self.preset_locked = False

    @staticmethod
    def detect_standard_h(day=None) -> int:
        """v3.11.11 — hari SO STANDAR terdekat ke BELAKANG dari {7,14,25}
        (user: "nilai H bisa gak detect tanggal terdekat? misal sekarang
        kan tanggal 28 oh berarti H terdekat nya ke 25 berarti default 25.
        misal Sekarang tanggal 20 maka h = 14. H itu umum nya hanya 7,
        14, dan 25 aja").

        Aturan = hari standar TERAKHIR yang sudah TERLEWAT (≤ day):
        day 28 → 25 · day 20 → 14 · day 8 → 7 · day 25 → 25.
        day < 7 (awal bulan) → 25 (periode berjalan masih berangkat dari
        tanggal 25 bulan lalu). day None → hari ini (kalender komputer).
        """
        if day is None:
            import datetime as _dt
            day = _dt.datetime.now().day
        try:
            day = int(day)
        except (TypeError, ValueError):
            return 25
        for c in reversed(SharedTanggalH.STANDARD_H_DAYS):  # 25,14,7
            if day >= c:
                return c
        return 25

    @property
    def h(self) -> int:
        return self._h

    def subscribe(self, fn: Callable):
        """Daftarkan listener fn(new_h) — dipanggil tiap H berubah."""
        self._listeners.append(fn)

    def unsubscribe(self, fn: Callable) -> None:
        """v3.9.5 (audit 19-b #3): lepas listener — dipanggil saat view
        yang berlangganan di-destroy (mencegah listener zombie / callback
        ganda bila view direbuild)."""
        with contextlib.suppress(ValueError):
            self._listeners.remove(fn)

    def set(self, new_h: int) -> bool:
        """Ubah H + panggil SEMUA listener. Return True bila nilai berubah."""
        new_h = int(new_h)
        if new_h == self._h:
            return False
        self._h = new_h
        for fn in list(self._listeners):
            # listener view tidak boleh menjatuhkan pemanggil — telan error
            with contextlib.suppress(Exception):
                fn(new_h)
        return True


class SharedACRThreshold:
    """State AMBANG ACR to BOM (%) yang DIBAGI antar tab Deviasi GR & PCS
    (v3.9.21 — permintaan user: "di bagian ACR to BOM itu harusnya ada
    threshold > 80% absolute dan aku bisa atur").

    CEK "ACR to BOM" terpicu bila |Deviasi| > (ambang/100) × Total ACR —
    dulu kaku > 100% × Total ACR. Default 80; diatur 1..200 via spinbox
    di kartu Filter kedua tab (sinkron seperti TANGGAL H).

    Nilai dibaca/ditulis ke settings.json folder aplikasi (pola
    followup.json: atomic save; file hilang/korup → default 80 senyap).
    """

    def __init__(self, initial: float = 80.0):
        self._pct = float(initial)
        self._listeners: list[Callable] = []

    @property
    def pct(self) -> float:
        return self._pct

    def subscribe(self, fn: Callable):
        self._listeners.append(fn)

    def unsubscribe(self, fn: Callable) -> None:
        with contextlib.suppress(ValueError):
            self._listeners.remove(fn)

    def set(self, new_pct) -> bool:
        """Ubah ambang + panggil SEMUA listener. Return True bila berubah."""
        try:
            new_pct = float(new_pct)
        except (TypeError, ValueError):
            return False
        if not (1.0 <= new_pct <= 200.0) or new_pct == self._pct:
            return False
        self._pct = new_pct
        for fn in list(self._listeners):
            with contextlib.suppress(Exception):
                fn(new_pct)
        return True


class SharedComAmbang:
    """v3.11.12 — State AMBANG COM Tinggi/Rendah (%) yang DIBAGI antar
    tab Deviasi GR & PCS (user: "Di tab deviasi Gr dan PCS kolom Cek
    kan ada analisa COM nah itu bisa gak set 50% > atau < COM rendah
    atau COM tinggi nya?").

    Segmen CEK "COM Tinggi (+x)" / "COM Rendah (−x)" terpicu bila
    selisih d(H) dari median historis MELAMPAUI (ambang/100) ×
    |median| — dulu semua selisih bertanda memicu. Default 90
    (v3.11.30 — user: "Default 90% aja"; dulu 50); diatur 0..500 via
    spinbox di kartu Filter kedua tab (sinkron seperti TANGGAL H &
    AMBANG ACR — pola SharedACRThreshold). 0 = perilaku lama (semua
    selisih). Ganti ambang = LANGSUNG apply (listener → clear cache
    pivot → refresh kedua tab).

    Nilai dibaca/ditulis ke settings.json folder aplikasi (key
    com_ambang_pct — pola acr_threshold: atomic save; file
    hilang/korup → default 90 senyap).
    """

    def __init__(self, initial: float = 90.0):
        self._pct = float(initial)
        self._listeners: list[Callable] = []

    @property
    def pct(self) -> float:
        return self._pct

    def subscribe(self, fn: Callable):
        self._listeners.append(fn)

    def unsubscribe(self, fn: Callable) -> None:
        with contextlib.suppress(ValueError):
            self._listeners.remove(fn)

    def set(self, new_pct) -> bool:
        """Ubah ambang + panggil SEMUA listener. Return True bila berubah."""
        try:
            new_pct = float(new_pct)
        except (TypeError, ValueError):
            return False
        if not (0.0 <= new_pct <= 500.0) or new_pct == self._pct:
            return False
        self._pct = new_pct
        for fn in list(self._listeners):
            with contextlib.suppress(Exception):
                fn(new_pct)
        return True


class SharedSaldoSistemMode:
    """v3.11.40 — State MODE SALDO SISTEM yang DIBAGI antar tab Deviasi
    GR & PCS (user: "Di tab deviasi gr dan pcs aku bisa pakai 2 mode saldo
    sistem yaitu ambil dari saldo akhir pivot tabel atau dari folder
    6. 42.17 ... Secara default pakai yang dari folder 4217 dulu terus
    ada opsi pakai yang dari pivot tabel").

    Mode:
    - "4217" (DEFAULT) — kolom Sistem = peta SALDO SISTEM file 42.17
      folder '6. 42.17' (snapshot user tarik saat analisa; pipeline
      append1 → query_4217_saldo_sistem) MENIMPA running-stock. Pasangan
      tak ada di peta → fallback running-stock (perilaku lama).
    - "pivot" — kolom Sistem = SALDO AKHIR pivot (JENIS '2.SALDO AKHIR'
      tanggal H di append1 — running-stock; TANPA override file 42.17).

    Sinkron seperti TANGGAL H / AMBANG ACR / AMBANG COM (pola
    SharedComAmbang): ubah di salah satu tab → listener bersihkan
    SharedPivotCache + refresh KEDUA tab (override hidup di pivot
    ter-cache — tanpa invalidasi, tabel basi menampilkan mode lama).

    Nilai dibaca/ditulis ke settings.json (key saldo_sistem_mode —
    pola com_ambang_pct: atomic save; file hilang/korup → default
    "4217" senyap)."""

    DEFAULT = "4217"
    PIVOT = "pivot"
    _VALID = frozenset({DEFAULT, PIVOT})

    def __init__(self, initial: str = DEFAULT):
        self._mode = initial if initial in self._VALID else self.DEFAULT
        self._listeners: list[Callable] = []

    @property
    def mode(self) -> str:
        return self._mode

    def subscribe(self, fn: Callable):
        self._listeners.append(fn)

    def unsubscribe(self, fn: Callable) -> None:
        with contextlib.suppress(ValueError):
            self._listeners.remove(fn)

    def set(self, new_mode) -> bool:
        """Ubah mode + panggil SEMUA listener. Return True bila berubah."""
        if new_mode not in self._VALID or new_mode == self._mode:
            return False
        self._mode = new_mode
        for fn in list(self._listeners):
            with contextlib.suppress(Exception):
                fn(new_mode)
        return True


# v3.20.0 — state MODE TAMPILAN KOLOM CEK yang DIBAGI antar tab Deviasi
# GR & PCS (user: "isi dari kolom Cek apakah tidak terlalu panjang jika
# dimerger semua temuan nya jadi 1 baris gitu? atau ada opsi lain?
# Cari opsi terbaik ya"). OPSI TERBAIK (analisa panjang): teks gabungan
# ' · ' 4-6 segmen (label + detail shift + COM + Beda Resto + analisa
# lalu-kini) = 150-200 karakter — jauh melampaui lebar kolom 210px
# (~30 karakter), terpotong visual & sulit discan. Mode tampilan:
# - "ringkas" (DEFAULT) — sel = LABEL UTAMA (penentu warna/prioritas)
#   + badge '+n' (jumlah temuan lain), mis. 'Turun Drastis +2'. Detail
#   LENGKAP tetap hidup di: tooltip hover (teks utuh), popup double-
#   click (rincian per-temuan — v3.20.0), sort ▲▼ (parser baca teks
#   mentah), filter CEK ▾ (kecocokan prefix teks mentah), copy toggle
#   mode. Satu baris = satu informasi utama → tabel mudah discan.
# - "lengkap" — perilaku lama PERSIS (semua segmen digabung ' · ').
# HANYA lapisan DISPLAY: _cek_map (teks mentah utuh) tetap satu-sumber
# kebenaran — snapshot follow-up, footer 'CEK n', warna baris, filter,
# sort, dan pivot cache TIDAK tersentuh (ganti mode = re-render dari
# cache, tanpa recompute).
# Nilai dibaca/ditulis ke settings.json (key cek_ringkas — pola
# com_ambang_pct: atomic save; file hilang/korup → default True senyap).
class SharedCekRingkas:

    def __init__(self, initial: bool = True):
        self._on = bool(initial)
        self._listeners: list[Callable] = []

    @property
    def on(self) -> bool:
        return self._on

    def subscribe(self, fn: Callable):
        self._listeners.append(fn)

    def unsubscribe(self, fn: Callable) -> None:
        with contextlib.suppress(ValueError):
            self._listeners.remove(fn)

    def set(self, new_on) -> bool:
        """Ubah mode + panggil SEMUA listener. Return True bila berubah."""
        new_on = bool(new_on)
        if new_on == self._on:
            return False
        self._on = new_on
        for fn in list(self._listeners):
            with contextlib.suppress(Exception):
                fn(new_on)
        return True


# v3.11.56 — U6: state AMBANG DRASTIS (%) yang DIBAGI antar tab Deviasi
# GR & PCS (dulu HARDCODED 50 — kini paritas ACR/COM: spinbox + settings).
# Satu ambang men-drive DUA label mirror:
#   Turun Drastis: SO_H < (pct/100) × SO(H-1)          [50 → < 50%]
#   Naik Drastis : SO_H > (1 + pct/100) × SO(H-1)      [50 → > 150%]
# pct=50 = perilaku lama PERSIS (backward-compat). Label "Beda Tanggal"
# TIDAK ikut (port formula VBA sheet user — kontrak tetap 150%).
class SharedDrastisAmbang:

    def __init__(self, initial: float = 50.0):
        self._pct = float(initial)
        self._listeners: list[Callable] = []

    @property
    def pct(self) -> float:
        return self._pct

    def subscribe(self, fn: Callable):
        self._listeners.append(fn)

    def unsubscribe(self, fn: Callable) -> None:
        with contextlib.suppress(ValueError):
            self._listeners.remove(fn)

    def set(self, new_pct) -> bool:
        """Ubah ambang + panggil SEMUA listener. Return True bila berubah."""
        try:
            new_pct = float(new_pct)
        except (TypeError, ValueError):
            return False
        if not (5.0 <= new_pct <= 95.0) or new_pct == self._pct:
            return False
        self._pct = new_pct
        for fn in list(self._listeners):
            with contextlib.suppress(Exception):
                fn(new_pct)
        return True


# v3.11.56 — U6: state AMBANG HITUNG MANUAL (rasio) yang DIBAGI antar
# tab Deviasi GR & PCS (dulu HARDCODED 1.3 — ambang sel Y1 sheet user;
# kini paritas ACR/COM: spinbox + settings). 1.3 = perilaku lama PERSIS.
class SharedManualAmbang:

    def __init__(self, initial: float = 1.3):
        self._val = float(initial)
        self._listeners: list[Callable] = []

    @property
    def val(self) -> float:
        return self._val

    def subscribe(self, fn: Callable):
        self._listeners.append(fn)

    def unsubscribe(self, fn: Callable) -> None:
        with contextlib.suppress(ValueError):
            self._listeners.remove(fn)

    def set(self, new_val) -> bool:
        """Ubah ambang + panggil SEMUA listener. Return True bila berubah."""
        try:
            new_val = float(new_val)
        except (TypeError, ValueError):
            return False
        if not (1.05 <= new_val <= 5.0) or new_val == self._val:
            return False
        self._val = new_val
        for fn in list(self._listeners):
            with contextlib.suppress(Exception):
                fn(new_val)
        return True


# v3.18.6 — state seleksi KATEGORI yang DIBAGI lintas tab Deviasi GR & PCS
# & tab 🚨 Radar Anomali (user: "di tab radar anomali juga bisa filter
# kategori ya misal Deviasi atau packaging sama kaya di tab deviasi gr
# dan pcs dan kateogri nya ngelink ke deviasi gr dan pcs misal di situ
# buka apa maka di radar anomali juga bakal memfilter kateogri itu").
# Pola SharedTanggalH: pemegang combobox → set() → SEMUA subscriber
# mengikuti (combobox + seleksi + refresh); set() hanya memanggil saat
# nilai BENAR-BENAR berubah (guard anti-loop — pemegang asal tak
# dipanggil ulang dgn nilai sama). Radar = tabel LINTAS satuan (GR+PCS
# satu tabel) → pilihan kategori yang sama berlaku di ketiga tempat.
class SharedKategori:

    def __init__(self, initial: str = "Semua"):
        self._val = str(initial)
        self._listeners: list[Callable] = []

    @property
    def value(self) -> str:
        return self._val

    def subscribe(self, fn: Callable):
        self._listeners.append(fn)

    def unsubscribe(self, fn: Callable) -> None:
        with contextlib.suppress(ValueError):
            self._listeners.remove(fn)

    def set(self, new_val) -> bool:
        """Ubah kategori + panggil SEMUA listener. Return True bila berubah.

        None/kosong → "Semua" (tanpa penyaringan — konvensi combobox)."""
        new_val = str(new_val).strip() if new_val is not None else ""
        if not new_val:
            new_val = "Semua"
        if new_val == self._val:
            return False
        self._val = new_val
        for fn in list(self._listeners):
            with contextlib.suppress(Exception):
                fn(new_val)
        return True


# --- persistensi ambang ACR (settings.json — pola followup.json) ----------
# v3.9.62 — frozen-aware (app_base_dir): mode PyInstaller → folder .exe.
_SETTINGS_BASE = _app_base_dir()


def acr_settings_path() -> Path:
    return _SETTINGS_BASE / "settings.json"


def load_acr_threshold() -> float:
    """Ambang tersimpan (default 80.0 bila file hilang/korup/nilai di luar
    1..200 — senyap, tidak menjatuhkan app)."""
    try:
        with open(acr_settings_path(), "r", encoding="utf-8") as f:
            val = float(json.load(f).get("acr_threshold_pct", 80.0))
        return val if 1.0 <= val <= 200.0 else 80.0
    except (OSError, ValueError, TypeError, AttributeError):
        return 80.0


def save_acr_threshold(pct: float) -> None:
    """Simpan atomik (tmp → replace); kegagalan I/O senyap; key lain di
    settings.json dipertahankan (read-modify-write)."""
    p = acr_settings_path()
    old = {}
    try:
        with open(p, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        if isinstance(loaded, dict):
            old = loaded
    except (OSError, ValueError, TypeError):
        old = {}
    try:
        old["acr_threshold_pct"] = round(float(pct), 2)
        tmp = p.with_suffix(p.suffix + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(old, f, indent=2, ensure_ascii=False)
        os.replace(tmp, p)
    except (OSError, ValueError, TypeError):
        return


def load_com_ambang() -> float:
    """v3.11.12 — ambang COM Tinggi/Rendah tersimpan (default 90.0 bila
    file hilang/korup/nilai di luar 0..500 — senyap; v3.11.30 — user:
    "Default 90% aja", dulu 50.0)."""
    try:
        with open(acr_settings_path(), "r", encoding="utf-8") as f:
            val = float(json.load(f).get("com_ambang_pct", 90.0))
        return val if 0.0 <= val <= 500.0 else 90.0
    except (OSError, ValueError, TypeError, AttributeError):
        return 90.0


def save_com_ambang(pct: float) -> None:
    """v3.11.12 — simpan atomik key com_ambang_pct (mirror
    save_acr_threshold: read-modify-write, key lain utuh)."""
    p = acr_settings_path()
    old = {}
    try:
        with open(p, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        if isinstance(loaded, dict):
            old = loaded
    except (OSError, ValueError, TypeError):
        old = {}
    try:
        old["com_ambang_pct"] = round(float(pct), 2)
        tmp = p.with_suffix(p.suffix + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(old, f, indent=2, ensure_ascii=False)
        os.replace(tmp, p)
    except (OSError, ValueError, TypeError):
        return


def load_saldo_sistem_mode() -> str:
    """v3.11.40 — mode saldo sistem tersimpan (default "4217" bila file
    hilang/korup/nilai tak valid — senyap)."""
    try:
        with open(acr_settings_path(), "r", encoding="utf-8") as f:
            val = str(json.load(f).get("saldo_sistem_mode", "4217"))
        return val if val in ("4217", "pivot") else "4217"
    except (OSError, ValueError, TypeError, AttributeError):
        return "4217"


def save_saldo_sistem_mode(mode: str) -> None:
    """v3.11.40 — simpan atomik key saldo_sistem_mode (mirror
    save_com_ambang: read-modify-write, key lain utuh)."""
    p = acr_settings_path()
    old = {}
    try:
        with open(p, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        if isinstance(loaded, dict):
            old = loaded
    except (OSError, ValueError, TypeError):
        old = {}
    try:
        old["saldo_sistem_mode"] = str(mode)
        tmp = p.with_suffix(p.suffix + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(old, f, indent=2, ensure_ascii=False)
        os.replace(tmp, p)
    except (OSError, ValueError, TypeError):
        return


# v3.20.0 — persist MODE TAMPILAN KOLOM CEK 'Ringkas' (mirror
# load/save_saldo_sistem_mode — pola com_ambang_pct).
def load_cek_ringkas() -> bool:
    """Mode tampilan CEK tersimpan (default True = Ringkas — label utama
    + badge '+n' temuan lain; bila file hilang/korup → default senyap)."""
    try:
        with open(acr_settings_path(), "r", encoding="utf-8") as f:
            return bool(json.load(f).get("cek_ringkas", True))
    except (OSError, ValueError, TypeError, AttributeError):
        return True


def save_cek_ringkas(on: bool) -> None:
    """Simpan atomik key cek_ringkas (read-modify-write, key lain di
    settings.json utuh — mirror save_com_ambang)."""
    p = acr_settings_path()
    old = {}
    try:
        with open(p, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        if isinstance(loaded, dict):
            old = loaded
    except (OSError, ValueError, TypeError):
        old = {}
    try:
        old["cek_ringkas"] = bool(on)
        tmp = p.with_suffix(p.suffix + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(old, f, indent=2, ensure_ascii=False)
        os.replace(tmp, p)
    except (OSError, ValueError, TypeError):
        return


# v3.11.56 — U6: persist ambang Drastis/Manual (mirror com_ambang_pct).
def load_drastis_ambang() -> float:
    """Ambang Drastis % tersimpan (default 50.0 bila file hilang/korup/
    nilai di luar 5..95 — senyap; 50 = perilaku hardcoded lama)."""
    try:
        with open(acr_settings_path(), "r", encoding="utf-8") as f:
            val = float(json.load(f).get("drastis_ambang_pct", 50.0))
        return val if 5.0 <= val <= 95.0 else 50.0
    except (OSError, ValueError, TypeError, AttributeError):
        return 50.0


def save_drastis_ambang(pct: float) -> None:
    """Simpan atomik key drastis_ambang_pct (mirror save_com_ambang)."""
    p = acr_settings_path()
    old = {}
    try:
        with open(p, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        if isinstance(loaded, dict):
            old = loaded
    except (OSError, ValueError, TypeError):
        old = {}
    try:
        old["drastis_ambang_pct"] = round(float(pct), 2)
        tmp = p.with_suffix(p.suffix + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(old, f, indent=2, ensure_ascii=False)
        os.replace(tmp, p)
    except (OSError, ValueError, TypeError):
        return


def load_manual_ambang() -> float:
    """Ambang Hitung Manual (rasio) tersimpan (default 1.3 bila file
    hilang/korup/nilai di luar 1.05..5.0 — senyap; 1.3 = ambang sel Y1
    sheet user, perilaku hardcoded lama)."""
    try:
        with open(acr_settings_path(), "r", encoding="utf-8") as f:
            val = float(json.load(f).get("manual_ambang_ratio", 1.3))
        return val if 1.05 <= val <= 5.0 else 1.3
    except (OSError, ValueError, TypeError, AttributeError):
        return 1.3


def save_manual_ambang(val: float) -> None:
    """Simpan atomik key manual_ambang_ratio (mirror save_com_ambang)."""
    p = acr_settings_path()
    old = {}
    try:
        with open(p, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        if isinstance(loaded, dict):
            old = loaded
    except (OSError, ValueError, TypeError):
        old = {}
    try:
        old["manual_ambang_ratio"] = round(float(val), 2)
        tmp = p.with_suffix(p.suffix + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(old, f, indent=2, ensure_ascii=False)
        os.replace(tmp, p)
    except (OSError, ValueError, TypeError):
        return


# v3.11.56 — PRE-SET PRA-PIPELINE: Tanggal H yang di-set user SEBELUM
# pipeline (supaya render pertama langsung pakai H itu — tanpa re-render
# kedua). None = auto (deteksi hari-standar + snap data — perilaku lama).
def load_h_preset():
    """int 1..31 tersimpan, atau None (auto — default)."""
    try:
        with open(acr_settings_path(), "r", encoding="utf-8") as f:
            val = json.load(f).get("h_preset")
        if val is None:
            return None
        if isinstance(val, bool) or not isinstance(val, int):
            return None
        return val if 1 <= val <= 31 else None
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def save_h_preset(h):
    """Simpan key h_preset (int 1..31 atau None = auto — key DIHAPUS
    supaya file settings bersih; mirror pola atomic)."""
    p = acr_settings_path()
    old = {}
    try:
        with open(p, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        if isinstance(loaded, dict):
            old = loaded
    except (OSError, ValueError, TypeError):
        old = {}
    try:
        if h is None:
            old.pop("h_preset", None)
        else:
            old["h_preset"] = int(h)
        tmp = p.with_suffix(p.suffix + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(old, f, indent=2, ensure_ascii=False)
        os.replace(tmp, p)
    except (OSError, ValueError, TypeError):
        return


# v3.17.0 — load_kronis_threshold/save_kronis_threshold DIHAPUS bersama
# anak tab 'Analisa Kronis' (user: "hapus aja tab analisa kronis dan dead
# code nya hapus") — konsumen satu-satunya adalah app.py pra-pipeline.


# v3.18.7 — kecocokan label ringkasan CEK (filter helper — user:
# "isi nya ringkasan aja misal: ACR TO BOM / COM RENDAH / COM TINGGI /
# BEDA TANGGAL / SHIFT DEVIASI dan lain lain jadi gak perlu sebut
# angka nya"): teks CEK dipecah segmen (' · ') — kecocokan bila segmen
# SAMA label atau ber-prefiks label + ' (' (detail angka) / ' +' /
# ' -' (persen analisa Qty) — 'COM Tinggi (+25)' cocok 'COM Tinggi';
# 'Peningkatan Qty +25,0%' cocok 'Peningkatan Qty'; segmen detail
# shift 'Level ×6,0 tgl 23 (…)' tak pernah cocok label (tak disyaratkan).
# Case-insensitive (label kanonik & segmen dinormalisasi lower).
# v3.19.1 — definisi dipindah ke cek_filter.py (bar multi-pilih memakai
# kecocokan sama); alias utk pemanggil lama (test §115 import dari sini).
_cek_label_hit = cek_label_hit


class DeviasiView(tk.Frame):
    """Wide matrix view untuk DEVIASI GR/PCS.

    satuan_mode: "GR" → hanya SATUAN=GR
                 "PCS" → SATUAN selain GR (PCS, BOTOL, dll)
    """

    COLUMNS = [
        ("✓", 34, "center"),
        ("Resto", 70, "w"),
        ("Nama Barang", 180, "w"),
        ("Satuan", 50, "w"),
        # v3.9.29 — kolom KATEGORI DIHAPUS dari tabel (user: "hapus kolom
        # kategori di tab deviasi gr dan pcs karna sudah ada filter di
        # atasnya") — combobox KATEGORI di kartu Filter tetap; nilai tetap
        # hidup di pivot internal (filter post-pivot baris 1471).
        # v3.9.49 — kolom AKTIF/NON DIHAPUS dari tabel (user: "kolom Aktif
        # dan non aktif pindah ke bagian filter dekat kategori") — kini
        # combobox AKTIF/NON di kartu Filter (samping KATEGORI); nilai
        # tetap dihitung internal (CEK 'Kosong (AKTIF)'/'Non Aktif
        # (Masih Stok)' + snapshot
        # follow-up 'aktif' — baris dibangun dari cols_np, bukan COLUMNS).
        ("SO_H-2", 70, "e"),
        ("SO_H-1", 70, "e"),
        ("In_H-1", 70, "e"),
        ("SO_H", 70, "e"),
        ("In_H", 70, "e"),
        ("SO_H+1", 70, "e"),
        ("In_H+1", 70, "e"),
        # v3.20.1 — KOLOM RANK pengganti "SO_H+2" (user: "Hapus Kolom
        # SO 27 dalam arti H = 25 dan buat analisa baru yaitu Rank per
        # group Nama Barang dengan rankingkan absolute kuantiti
        # deviasi ... Tempatkan kolom Rank pada SO 27 jika H = 25 ya
        # sebagai gantinya"): heading 'SO 27' = kolom SO_H+2 saat H=25.
        # Rank = peringkat |Deviasi| per grup Nama Barang (1 = terbesar,
        # ikat method='min' — pola sheet asli user 13,13,13,16; deviasi
        # 0 = tanpa peringkat '-'). Data SO_H+2 TETAP dihitung internal
        # (snapshot so_p2 follow-up — pola Out_H/BK_H v3.9.34).
        ("Rank", 50, "center"),
        ("Sistem", 80, "e"),
        ("Deviasi", 80, "e"),
        # v3.9.34 — kolom Nominal (Harga 41.09 × Deviasi) + Out_H/BK_H
        # dihapus dari tampilan (permintaan user; nilai internal TETAP
        # dihitung utk Stok Seharusnya W=SO(H-1)+IN−BK−OUT & CEK).
        ("Nominal", 100, "e"),
        # v3.11.30 — RANK DIHAPUS TOTAL dari CEK (user: "hapus aja rank
        # dari kolom cek di tab deviasi gr dan deviasi pcs") — era
        # v3.11.27-29 (kolom Rank → segmen "Rank N" di teks CEK) ditutup.
        # v3.9.18 — kolom Max Deviasi / ACR / Total ACR DIHAPUS dari
        # tampilan (permintaan user); nilainya TETAP dihitung internal
        # (CEK "ACR to BOM" · Dev to BOM% · Stok Seharusnya ikut pakai).
        ("Dev to BOM%", 85, "e"),      # Deviasi / Total ACR (Loss Surplus to BOM)
        # v3.9.51 — "Stok Seharusnya" (W sheet, v3.9.27) DIHAPUS dari
        # TAMPILAN (user: "Stock seharusnya hide pada deviasi gr dan
        # deviasi pcs ganti dengan Deviasi bulan lalu sama seperti di
        # tab laporan deviasi secara kuantiti") — rumus W tetap dihitung
        # INTERNAL utk kondisi CEK-3 'Hitung Manual' (stok =
        # so_m1+in_h−bk_h−out_h, blok CEK di bawah).
        # v3.9.53 — sumber DIGANTI: DEV Lalu FILE deviasi (tab ⚖ Komparasi) —
        # nilai ASLI bertanda + minggu/bulan MENYESUAIKAN H (dulu Σ 3.DEVIASI
        # rekap lalu -25..-31 — cakupan terbatas, tak sebanding angka resmi).
        ("Dev. Bulan Lalu", 95, "e"),
        # v3.9.51 — CEK 120 → 210: label anomali + segmen analisa deviasi
        # lalu→kini (dipisah ' · '). v3.11.7 — SEMUA label anomali
        # terpicu kini ikut bergabung ' · ' (urutan prioritas) + segmen
        # "COM Tinggi" (COM vs ACR — lihat com_analisa).
        # v3.11.30 — TANPA prefiks Rank (dihapus total — user).
        ("CEK", 210, "w"),
    ]

    # v3.9.18 — kolom yang di-HIGHLIGHT latar lembut (permintaan user:
    # "highlight kolom deviasi dan kolom SO H") — tag cell Tk 9.
    HIGHLIGHT_COLS = ("Deviasi", "SO_H")
    HIGHLIGHT_BG = "#fef3c7"   # amber-100 — latar lembut, teks tetap terbaca

    # v3.9.61 — SEKAT WARNA KELOMPOK DIHAPUS (user: "hilangkan warna "
    # "untuk sekat visual tiap grup nama barang pada tab deviasi gr dan "
    # "deviasi pcs"): era v3.9.49-60 memakai pita latar grp0/grp1 bergantian
    # per kelompok Nama Barang (terakhir putih ↔ #9aa7b9). Kini baris
    # SELURUHNYA latar seragam (putih) — nama barang tetap PER-BARIS di
    # tiap baris (v3.9.60), kelompok tetap KONTIGU (sort default by
    # Nama Barang), pewarnaan afektif tersisa hanya teks fg (minus
    # merah/nol abu/label CEK) + highlight kolom Deviasi/SO_H. Konstanta
    # GRP_TAG_COLORS/_GRP_TAGS dan mesin _reapply_group_merge dihapus.

    # v3.11.56 — nilai historis (dokumentasi): ambang Hitung Manual kini
    # instance attr manual_ratio (SharedManualAmbang — spinbox kartu
    # Filter + kartu pra-pipeline tab Proses; default 1.3 = ambang sel
    # Y1 sheet user). Konstanta dipertahankan sbg penanda era pra-U6.
    CEK_THRESHOLD = 1.3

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

    # v3.9.51 — ANALISA DEVIASI LALU→KINI di CEK (label = kata user;
    # klasifikasi mirror mode 📈 Analisa tab 📋 Laporan Deviasi).
    # v3.13.0 — RENAME basis QTY eksplisit (merge analisa % vs tab 💰):
    # "Tertinggi" menyesatkan (Rank dihapus v3.11.30 — label hanya
    # berarti melewati toleransi) & % NOMINAL tab 💰 bisa bertentangan
    # arah dgn % qty absolut-disini → label menyebut basisnya. Parser
    # sort/_ANALISA_PCT_RE tak berubah (regex baca ±p% di mana pun);
    # followup._ANALISA_PREFIXES mengenali prefix LAMA+BARU (entri
    # persisten lama tetap berprefiks 'Analisa: ').
    ANALISA_NAIK_TXT = "Peningkatan Qty"
    ANALISA_TURUN_TXT = "Penurunan Qty"
    ANALISA_ARAH_TXT = "Berubah Arah"

    # Toleransi 'Stabil' analisa lalu→kini (mirror TOL_ABS/TOL_REL
    # komparasi — selisih ≤ ini tak diberi label analisa).
    _LALU_TOL_ABS = 1.0
    _LALU_TOL_REL = 0.0001

    # v3.9.51 — label anomali check kanonik (urutan np.select CEK):
    # pembanding hitungan 'CEK n' footer & pembeda dari segmen analisa.
    # v3.11.7 — +Hilang dari Pencatatan & Naik Drastis; v3.11.9 — +BOM 0.
    # v3.13.0 — "Kosong/Non Aktif" DIPECAH ("Kosong (AKTIF)" + "Non
    # Aktif (Masih Stok)") & +varian "Turun Drastis (SO Tidak
    # Diinput)" → 12 label; v3.18.1 +"Shift Deviasi" → 13 label; footer
    # 'CEK n' tetap menghitung BARIS ber-label utama kanonik
    # (semantik tak berubah). v3.20.0 — +"Tanpa Sistem" → 14 label
    # (Saldo SO rekap ADA di H namun pasangan TAK ada di peta saldo
    # sistem 42.17 — lihat kondisi cond_tanpa_sistem). v3.20.1 — fix
    # user: "Tanpa Sistem" kini mensyaratkan so_h ≠ 0 (SO rekap 0 =
    # saldo KOSONG — analisa palsu saat SO 0 & sistem 0 / sistem > 0).
    _CEK_CHECK_LABELS = (
        "Promix 04", "RI Balancing", "Tanpa Sistem", "Kosong (AKTIF)",
        "Non Aktif (Masih Stok)", "Beda Tanggal", "Hitung Manual",
        "Hilang dari Pencatatan", "Turun Drastis",
        "Turun Drastis (SO Tidak Diinput)", "Naik Drastis",
        "Shift Deviasi",
        "ACR to BOM", "BOM 0")

    # v3.18.7 — LABEL RINGKASAN utk FILTER HELPER CEK (user: "terus coba
    # cek di kolom Cek tab deviasi gr dan pcs itu seperti nya perlu
    # helper filter. Buat filter seperti Akfit/non yaa jadi nama filter
    # nya CEK dan isi nya ringkasan aja misal: ACR TO BOM / COM RENDAH /
    # COM TINGGI / BEDA TANGGAL / SHIFT DEVIASI dan lain lain jadi gak
    # perlu sebut angka nya kalau di filter helper ini"): 14 label utama
    # kanonik (v3.20.0 +Tanpa Sistem) + segmen analisa yang bisa muncul
    # di teks CEK — TANPA
    # angka. Kecocokan: segmen teks CEK ber-prefiks label (lihat
    # _cek_label_hit — 'COM Tinggi (+25)' cocok 'COM Tinggi'; label
    # 'Turun Drastis' juga menampung varian '(SO Tidak Diinput)').
    _CEK_FILTER_LABELS = _CEK_CHECK_LABELS + (
        "COM Tinggi", "COM Rendah", "Potensi PO belum dibuat",
        "Beda dari Resto Lain", "Peningkatan Qty", "Penurunan Qty",
        "Berubah Arah")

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
        # v3.11.40 — RESTO KHUSUS (user): sel Resto resto yg di-map khusus
        # (MLGPAR/BDGSEK) — tag CELL (Tk 9 — bg amber lembut menang atas
        # zebra evenrow/oddrow utk sel Resto itu saja).
        self._resto_khusus_cells: list = []  # [(iid, 'Resto')]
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
            ("Tanpa Sistem · Saldo SO rekap ADA (≠0) · saldo 42.17 TIDAK/NOL",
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

    # =========================================================================
    # ✓ FOLLOW-UP (v3.2) — klik sel ✓ = daftarkan / keluarkan
    # =========================================================================
    @staticmethod
    def _fp_stable(row: dict) -> str:
        """FIX 6d1-01 — fingerprint STABIL: bagian 'cek' dinetralkan.

        row_fingerprint (followup.py) menggabung label CEK ke md5 — label
        itu VOLATIL: berubah oleh ambang ACR to BOM (kartu Filter — CEK
        kondisi ke-5) / ambang COM Tinggi-Rendah (v3.11.12 — spinbox
        kartu Filter, segmen COM) / file deviasi bulan lalu (tab ⚖ —
        segmen analisa lalu→kini jadi snap['cek']) TANPA baris data
        berubah → fp berubah → centang
        ✓ hilang senyap + entri orphan menetap di followup.json. Identitas
        stabil = 8 field v3.2 (asal|resto|barang|satuan|h|so|sistem|
        deviasi); format/urutan field row_fingerprint dipertahankan,
        bagian 'cek' dikosongkan (entri lama yang kebetulan ber-cek kosong
        otomatis match persis). Entri lama ber-cek tak match string →
        dicocokkan lewat _legacy_fp_index / _followup_keys_for."""
        return row_fingerprint({**row, "cek": ""})

    def _legacy_fp_index(self) -> dict:
        """FIX 6d1-01 — {fp-stabil → kunci-aktual} entri store LAMA.

        Entri followup.json era pra-fix berkunci fp yang memuat label
        'cek' saat dicentang — kunci itu TIDAK match fp stabil string-nya,
        tapi identitas stabilnya (dihitung ulang dari snapshot entri)
        tetap sama → dicocokkan via index ini. Thread worker aman: iterasi
        di-snapshot dulu (RuntimeError bila store dimutasi bersamaan →
        index kosong, fallback has(fp) saja)."""
        store = self.store
        if store is None or not store.rows:
            return {}
        try:
            items = list(store.rows.items())
        except RuntimeError:      # dict dimutasi main thread saat iterasi
            return {}
        idx: dict = {}
        for k, s in items:
            # snapshot json selalu dict (divalidasi FollowUpStore.load);
            # row_fingerprint total utk input mapping json.
            sid = self._fp_stable(s)
            if sid != k:
                idx.setdefault(sid, k)
        return idx

    def _followup_keys_for(self, fp: str, snap: dict | None = None) -> list:
        """FIX 6d1-01 — SEMUA kunci store yang mewakili baris ber-fp stabil:
        kunci stabil itu sendiri + entri lama ber-identitas sama (era
        fp-volatil bisa meninggalkan >1 entri per baris — uncheck
        menyapu semuanya, entri orphan tidak menetap).

        v3.12.3 — ``snap`` diberikan (jalur klik ✓ / render) → entri
        ber-PASANGAN-sama ikut tersapu: kunci pasangan+satuan sama
        (entri IMPOR / entri era nilai-tergeser — ☑ di baris ini bisa
        datang dari entri yang fp-nya tak lagi cocok). Tanpa snap =
        perilaku lama murni (fp + identitas-stabil)."""
        store = self.store
        if store is None:
            return []
        try:
            items = list(store.rows.items())
        except RuntimeError:
            return [fp] if store.has(fp) else []
        keys: list = []

        def _add(k: str) -> None:
            if k and k not in keys:
                keys.append(k)

        # v3.12.3 — pencocokan PASANGAN (hanya bila snapshot baris ada)
        if snap is not None:
            for k in self._pair_matched_keys(snap, self._pair_key_index()):
                _add(k)
        for k, s in items:
            if k == fp:
                _add(k)
                continue
            if self._fp_stable(s) == fp:
                _add(k)
        return keys

    # ------------------------------------------------------------------
    # v3.12.3 — ☑ LEVEL PASANGAN (entri IMPOR / nilai-tergeser)
    # ------------------------------------------------------------------
    @staticmethod
    def _pair_key_parts(snap: dict) -> tuple[str, str, str]:
        """(resto, barang, satuan) ternormalisasi — kunci pasangan baris
        deviasi / snapshot follow-up. Normalisasi sama dgn
        followup.auto_resolve (norm_nama_resto_key / norm_nama_barang_key
        dari pipeline.helpers — ejaan/casing/spasi ganda tak memutus
        kecocokan); satuan di-upper + strip (entri IMPOR = '')."""
        return (
            norm_nama_resto_key(snap.get("resto", "") or ""),
            norm_nama_barang_key(snap.get("barang", "") or ""),
            str(snap.get("satuan", "") or "").strip().upper(),
        )

    def _pair_key_index(self) -> dict:
        """v3.12.3 — {(resto, barang, satuan) → [kunci store]} SELURUH
        entri follow-up (asal apapun — termasuk IMPOR). Dipakai
        pencocokan ☑ level PASANGAN: entri impor v3.12.2 (asal IMPORT,
        satuan '' — format export tak membawa satuan/asal) dan entri
        era nilai-tergeser tetap terdeteksi di baris pasangan sama walau
        fp-nya tak lagi cocok (user: "ada keterangan ... kalau row ini
        sudah masuk follow up gak?"). Thread worker aman: iterasi
        di-snapshot dulu (RuntimeError → index kosong, fallback fp
        saja — pola _legacy_fp_index)."""
        store = self.store
        if store is None or not store.rows:
            return {}
        try:
            items = list(store.rows.items())
        except RuntimeError:      # dict dimutasi main thread saat iterasi
            return {}
        idx: dict = {}
        for k, s in items:
            idx.setdefault(self._pair_key_parts(s), []).append(k)
        return idx

    def _pair_matched_keys(self, snap: dict, pair_idx: dict) -> list:
        """v3.12.3 — kunci store yang cocok level PASANGAN dgn baris
        ``snap``: entri ber-satuan SAMA (pasangan yang sama) + entri
        ber-satuan KOSONG (impor — format export tak membawa satuan,
        cocok di tab pasangan mana pun). Entri ber-satuan BERBEDA (GR vs
        PCS) tidak pernah cocok — pasangan tetap terisolasi per tab."""
        if not pair_idx:
            return []
        r, b, s = self._pair_key_parts(snap)
        out: list = []
        for key in ((r, b, s), (r, b, "")):
            for k in pair_idx.get(key) or ():
                if k not in out:
                    out.append(k)
        return out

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

    def _filtered_pivot(self, exclude_col: str | None = None):
        """v3.9.19 — baris pivot YANG TAMPIL SAAT INI (permintaan user:
        "isi filter harus menampilkan data yang ada aja bukan termasuk
        data yang tidak ada"): mode Satuan + filter KATEGORI + filter
        header kolom LAIN (kolom `exclude_col` sendiri dikecualikan —
        perilaku AutoFilter Excel: daftar nilai = nilai yang TERLIHAT).
        VEKTOR (pivot di-cache) — murah, dipanggil saat popup dibuka."""
        pivot_df = self._cached_pivot
        if pivot_df is None or pivot_df.empty:
            return pivot_df
        filtered = pivot_df
        # mode Satuan (GR / non-GR) — baris tampil per tab
        # v3.11.10 — FIX (audit 3-a) bug #7: normalisasi strip+upper —
        # SATUAN 'GR ' (trailing space, 57 nilai di data user — README
        # v3.9.42) kini masuk tab GR, konsisten dgn scoping dropdown
        # KATEGORI (strip+upper, _update_kategori_values) & jalur
        # norm_sat (probe p16: G2 'GR ' mendarat di tab GR, bukan PCS).
        _sat_u = filtered["Satuan"].astype(str).str.strip().str.upper()
        if self.satuan_mode == "GR":
            filtered = filtered[_sat_u == "GR"]
        else:
            filtered = filtered[_sat_u != "GR"]
        # filter KATEGORI combobox
        if self._kategori_sel and "KATEGORI" in filtered.columns:
            # v3.9.45 — REKONSILIASI dua keluhan user: (v3.9.44) barang
            # tanpa kategori master (KATEGORI '-' — contoh BUMBU PASTA
            # KUAH 100383) tidak boleh lenyap senyap → passthrough di
            # seleksi DEFAULT Deviasi; (v3.9.45) "ganti kategori tidak
            # terjadi apa apa" — passthrough UNIVERSAL v3.9.44 + master
            # yang men-cover sebagian barang (90% baris '-') bikin
            # filter no-op → seleksi eksplisit lain kini STRICT + entry
            # KATEGORI_BLANK_LABEL utk khusus baris tanpa kategori.
            if self._kategori_sel == KATEGORI_BLANK_LABEL:
                filtered = filtered[
                    kategori_blank_mask(filtered["KATEGORI"])]
            elif kategori_filter_mask(filtered["KATEGORI"],
                                      self._kategori_sel) is not None:
                # v3.9.49 — entri GABUNGAN default (kategori Rekap Mentah).
                # v3.9.53 — kini STRICT: HANYA nilai kategori yang cocok
                # (user: "kok ada nama barang yang bukan kategori COM
                # Deviasi + Packaging Deviasi misal BASKOM STAINLESS 18 CM
                # ... coba cek apa ini bug?" — passthrough blank v3.9.45(a)
                # membuat barang TANPA kategori ikut tampil di seleksi
                # default; proteksi kelas 100383 kini dipenuhi kategori
                # rekap v3.9.49 — kelas tanpa kategori = entry
                # '(Tanpa Kategori)' + jumlahnya dinyatakan di status,
                # tidak lenyap senyap). Popup ⧩ konsisten dgn tabel.
                filtered = filtered[kategori_filter_mask(
                    filtered["KATEGORI"], self._kategori_sel)]
            elif kategori_passthrough(self._kategori_sel):
                _blank = kategori_blank_mask(filtered["KATEGORI"])
                filtered = filtered[
                    (filtered["KATEGORI"].astype(str)
                     == str(self._kategori_sel))
                    | _blank]
            else:
                filtered = filtered[
                    filtered["KATEGORI"].astype(str)
                    == str(self._kategori_sel)]
        # filter header kolom lain (nilai TERFORMAT — identik render)
        # v3.12.1 — FIX filter: seleksi popup ber-LABEL tampilan ('␣' /
        # '(Kosong)') — cocokkan mentah ATAU label (pola v3.11.10 clone).
        for col, sel in self._col_sel.items():
            if sel is None or col == exclude_col:
                continue
            if col in filtered.columns:
                fmt = self._format_col_series(col, filtered[col])
                filtered = filtered[filter_disp_mask(fmt, sel)]
        return filtered

    def _cek_display_text(self, txt) -> str:
        """v3.20.0 — teks CEK utk SEL TABEL sesuai mode tampilan.

        Mode Ringkas (self.cek_ringkas=True, DEFAULT): label utama
        (segmen pertama — penentu warna baris/prioritas/footer) + badge
        '+n' dengan n = jumlah segmen lain, mis. 'Turun Drastis +2'.
        Segmen tunggal / sel kosong tampil apa adanya. Mode Lengkap:
        teks gabungan utuh ' · ' (perilaku lama PERSIS). Teks MENTAH
        tetap utuh di _cek_map (tooltip/sort/parser/follow-up).
        """
        t = str(txt or "").strip()
        if not self.cek_ringkas or not t or t == "-":
            return str(txt) if txt else ""
        parts = t.split(" \u00b7 ")
        if len(parts) <= 1:
            return t
        return f"{parts[0]} +{len(parts) - 1}"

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

    def _format_col_series(self, col: str, series):
        """Format kolom → string tampilan (identik render tabel).
        v3.9.51: Nominal → Currency Rp; Dev. Bulan Lalu → format khusus
        (NaN vs 0 dibedakan); CEK → LABEL UTAMA (sebelum ' · ') supaya
        popup ⧩ & APPLY tetap mengelompokkan label anomali check."""
        if col == "Dev to BOM%":
            return series.map(self._fmt_pct)
        if col == "Rank":
            # v3.20.1 — NaN (deviasi 0 → tanpa peringkat) → 0 → '-'
            # identik sel tabel (pola Nominal v3.9.34 — NaN mentah akan
            # tampil string kosong di popup ⧩, inkonsisten dgn sel).
            return series.fillna(0).map(self._fmt_num)
        if col == "Nominal":
            # v3.9.34 — NaN (tanpa harga) → 0 → '-' identik sel tabel
            # (NaN mentah akan tampil string kosong di popup ⧩ —
            # inkonsisten dgn tabel). v3.9.51 — format Currency Rp.
            return series.fillna(0).map(fmt_rp_cell)
        if col == "Dev. Bulan Lalu":
            return series.map(self._fmt_dev_lalu)
        if col == "CEK":
            # v3.9.51 — nilai popup = label utama; analisa lalu→kini
            # hanyalah segmen teks (mis. 'Turun Drastis · Penurunan
            # Qty -25,3%' → entri 'Turun Drastis').
            return series.astype(str).map(lambda s: s.split(" \u00b7 ")[0])
        return series.map(self._fmt_num)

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
        tree.tag_configure("cek_com_tinggi", foreground="#be123c")
        tree.tag_configure("cek_com_rendah", foreground="#0f766e")
        # v3.11.40 — RESTO KHUSUS (user: "kasih warna khusus untuk beberapa
        # Nama resto yang aku mapping"): sel Resto resto yg di-map khusus
        # (MLGPAR/BDGSEK — RESTO_KHUSUS) diwarnai bg amber lembut + fg
        # amber-800 (tag CELL Tk 9 — menang atas zebra evenrow/oddrow utk
        # sel Resto itu saja; baris lain tak tersentuh). Warna kontras
        # dgn semua tag cek_* (red/amber/blue/orange/purple/teal/rose).
        tree.tag_configure("resto_khusus_cell", background="#fef3c7",
                           foreground="#92400e")

    # =========================================================================
    # LOGIKA (identik versi lama)
    # =========================================================================
    def _col_display_name(self, col_name: str) -> str:
        import re
        h = self.tanggal_h
        m = re.match(r"^(.*)_H([+-]\d+)?$", col_name)
        if m:
            prefix = m.group(1)
            offset_str = m.group(2)
            offset = int(offset_str) if offset_str else 0
            date = h + offset
            # FIX 6d1-03 — tanggal 0 / −1 TIDAK pernah ada sebagai tanggal
            # (rekap bulan lalu memakai kunci −1 = saldo penutupan):
            # header lama 'SO_0'/'SO_-1' men-label tanggal yang tak pernah
            # ada. Kolom ber-date 0 menampilkan penutupan bulan lalu
            # (pemetaan 0→−1 fix 48-b) → label jujur '…_lalu'; date < 0
            # (H=1, SO dua hari sebelum tanggal 1 — nilai dinolkan di
            # _compute_pivot) → label '…_—' dengan sel '-'.
            if date == 0:
                return f"{prefix}_lalu"
            if date < 0:
                return f"{prefix}_\u2014"
            return f"{prefix}_{date}"
        return col_name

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

    # =========================================================================
    # DATA LOADING
    # =========================================================================
    def _default_h_from_data(self, data) -> "int | None":
        """v3.9.22 — tanggal SO NONZERO terakhir (positif) dari data:
        default TANGGAL H saat data dimuat. Baris template 0 tidak dihitung
        (kalau dihitung, kolom template 27..31 akan melompatkan H ke 31).
        Return None bila tidak ada baris SO → pemanggil memakai nilai
        state/fallback.

        v3.11.11 — SNAP ke hari SO STANDAR {7,14,25} terdekat ke belakang
        (user: "nilai H bisa gak detect tanggal terdekat? ... H itu umum
        nya hanya 7, 14, dan 25 aja" — SUPERSEDES permintaan lama v3.9.22
        "tanggal 26 bukan 25"): tanggal SO terakhir 26/27/28 (koreksi
        terlambat dsb.) kini di-snap ke 25; 15..24 → 14; 8..13 → 7.
        Deteksi TETAP berbasis data (bukan kalender hari ini) supaya file
        bulan lama pun disnap relatif ke datanya sendiri."""
        if data is None or getattr(data, "empty", True):
            return None
        if "JENIS" not in getattr(data, "columns", []):
            return None
        so = data[data["JENIS"] == "1.SO"]
        if so.empty:
            return None
        t = pd.to_numeric(so["Tanggal"], errors="coerce")
        v = pd.to_numeric(so["NILAI"], errors="coerce").fillna(0)
        m = (t >= 1) & (v != 0)
        if not bool(m.any()):
            return None
        h = int(t[m].max())
        h = max(1, min(h, 31))
        # v3.11.11 — snap ke hari standar (contoh: 26→25, 20→14, 30→25)
        return SharedTanggalH.detect_standard_h(h)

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
    # PIVOT COMPUTATION (v3.2 — VEKTORISASI numpy, hasil identik versi lama)
    # =========================================================================
    def _compute_pivot(self, data: pd.DataFrame | None = None,
                       h: int | None = None,
                       lalu_map: dict | None = None,
                       lalu_label: str | None = None) -> pd.DataFrame:
        """FIX D-01 (audit 2-d): data/h bisa di-pass eksplisit (identitas
        yang dicapture worker) — default membaca self.* (kompatibel
        pemanggilan lama/test).

        v3.9.53 — lalu_map/lalu_label: peta {(resto_norm, bahan_norm,
        satuan_norm): qty} + label 'WEEK n · <bulan>' dari FILE deviasi
        (dibangun work()
        via dev_lalu_qty_map sekali per job — pivot di-cache ber-identitas
        file). None/{} = tanpa file → kolom Dev. Bulan Lalu semua NaN
        (tampil '-')."""
        if data is None:
            data = self.data
        if h is None:
            h = self.tanggal_h
        if data is None or data.empty:
            return pd.DataFrame()

        df = data

        # cache to_numeric(Tanggal) per objek data (hindari recompute tiap H)
        # FIX D-01: di-key IDENTITAS objek — reset/reset-silang dari main
        # thread tidak bisa membuat cache milik data lain terpakai.
        tnum = self._tnum if self._tnum_data is df else None
        if tnum is None:
            tnum = pd.to_numeric(df["Tanggal"], errors="coerce")
            self._tnum = tnum
            self._tnum_data = df

        # v3.11.1 — kunci PENUTUPAN nyata (audit 12-a/12-b bug 4): kunci
        # negatif TERKECIL yang ber-baris SO (rekap lalu = −25..−31 →
        # penutupan = −30/−31, hari TERAKHIR bulan lalu). Premis lama fix
        # 48-b "−1 = saldo penutupan bulan lalu" SALAH — pipeline TIDAK
        # PERNAH memproduksi kunci −1 (42.17 → tgl 1; 3224/4205 lalu = 5
        # hari terakhir) → SO_H-1 di H=1 selalu 0 padahal penutupan ada
        # → W/'Stok Seharusnya'/CEK H=1 salah basis. Tanpa SO bulan-lalu
        # di frame → fallback −1 (inert — arr() 0, perilaku lama).
        _so_lalu_keys = tnum[(df["JENIS"] == "1.SO") & (tnum < 0)]
        _closing_key = (int(_so_lalu_keys.min())
                        if len(_so_lalu_keys) else -1)

        tanggal_range = [h - 2, h - 1, h, h + 1, h + 2]
        # v3.9.33 — AUDIT FIX (48-b P1, MAKSUD asli): H≤2 → kunci penutupan
        # ikut window supaya lookup _day_key SO(H−2)/SO(H−1) menemukan
        # barisnya. v3.11.1: kunci penutupan NYATA menggantikan myth −1
        # (H=1 dulu range −1..3 — kolom penutupan tak pernah ada di
        # pivot → SO_H-1 selalu 0). H≥3 tak berubah.
        if h <= 2 and _closing_key not in tanggal_range:
            tanggal_range.append(_closing_key)
        relevant_jenis = ["1.SO", "2.SALDO AKHIR", "4.IN", "9.ACR",
                          "8.BARANG KELUAR"]

        # cache to_numeric(Tanggal) per objek data — dipindah ke ATAS
        # (v3.11.1: kunci penutupan butuh tnum sebelum tanggal_range).
        mask = (df["JENIS"].isin(relevant_jenis)) & (tnum.isin(tanggal_range))

        # v3.9.32 — BARANG 42.17-ONLY (user: "kenapa barang yang hanya ada
        # di 42.17, mis. BUMBU PASTA KUAH, tidak muncul di Deviasi GR?"):
        # fn_4217 HARDCODE Tanggal=1 untuk semua baris saldo → pasangan
        # yang SATU-SATUNYA datanya saldo 42.17 (tanpa rekap SO/IN/out)
        # hanya punya baris t=1 → TIDAK PERNAH masuk window H±2 (H>3)
        # → lenyap dari tabel. FIX: baris ('2.SALDO AKHIR', t=1) pasangan
        # yang TIDAK punya baris window mana pun SELALU ikut (pair
        # muncul) + Sistem pasangan itu = saldo t=1 (lihat bawah).
        # Pasangan ber-window TIDAK tersentuh (nilai tabel tak berubah).
        _pair_key = (df["Nama Barang"].astype(str) + "\x1f"
                     + df["NAMA RESTO"].astype(str))
        _window_pairs = pd.Index(_pair_key[mask].unique())
        _saldo_t1 = (df["JENIS"] == "2.SALDO AKHIR") & (tnum == 1)
        _mask_saldo_only = _saldo_t1 & ~_pair_key.isin(_window_pairs)
        mask = mask | _mask_saldo_only
        df_filtered = df[mask].assign(Tanggal_num=tnum[mask].to_numpy())
        # v3.9.33 — AUDIT FIX (48-d MEDIUM): pasangan IN-only (42.05/
        # 32.24/9901 — tanpa rekap-SO & tanpa 42.17) ber-SATUAN NaN lenyap
        # SENYAP dari pivot_table (index NaN di-drop secara default) →
        # janji lookup barang dua arah v3.9.18 tak penuh. SATUAN NaN →
        # "" (string kosong); pasangan ber-SATUAN asli tak tersentuh.
        if "SATUAN" in df_filtered.columns:
            df_filtered = df_filtered.assign(
                SATUAN=df_filtered["SATUAN"].fillna(""))

        if "AKTIF/NON" in df.columns and "Nama Barang" in df.columns:
            aktif_df = (
                df[["Nama Barang", "AKTIF/NON"]]
                .dropna(subset=["AKTIF/NON"])
                .drop_duplicates(subset=["Nama Barang"], keep="first")
            )
            self._aktif_lookup = dict(zip(
                aktif_df["Nama Barang"].astype(str),
                aktif_df["AKTIF/NON"].astype(str)
            ))
        else:
            self._aktif_lookup = {}

        # v3.9.13: lookup KATEGORI per barang (pola _aktif_lookup — kolom
        # KATEGORI hasil merge "21. DBS Kategori", 1:1 per Nama Barang).
        # Nilai di-strip supaya cocok dgn nilai combobox (juga di-strip).
        if "KATEGORI" in df.columns and "Nama Barang" in df.columns:
            kategori_df = (
                df[["Nama Barang", "KATEGORI"]]
                .dropna(subset=["KATEGORI"])
                .drop_duplicates(subset=["Nama Barang"], keep="first")
            )
            self._kategori_lookup = dict(zip(
                kategori_df["Nama Barang"].astype(str),
                kategori_df["KATEGORI"].astype(str).str.strip()
            ))
        else:
            self._kategori_lookup = {}

        # v3.9.19 — lookup SOURCE DATA per (barang, resto) dari baris
        # JENIS 1.SO. v3.9.21 — PER-TANGGAL (fix "Promix 04 muncul di
        # filter tapi data tidak ada"): sumber = baris 1.SO pada
        # TANGGAL ANALISA H saja (append1 LANGKAH 9 kini merge sumber per
        # (pasangan × tanggal) atas baris rekap ber-NILAI non-nol — 'input
        # so harian' menang atas promix pada tanggal sama; baris template
        # bernilai 0 tidak ikut menentukan). Pasangan tanpa SO ber-sumber
        # di tanggal H → tak berlabel Promix (kondisi tak berlaku).
        self._so_source_lookup = {}
        if "SOURCE DATA" in df.columns:
            so_src = df[
                (df["JENIS"] == "1.SO") & df["SOURCE DATA"].notna()
            ][["Nama Barang", "NAMA RESTO", "Tanggal", "SOURCE DATA"]]
            if not so_src.empty:
                _t = pd.to_numeric(so_src["Tanggal"], errors="coerce")
                so_src = so_src[_t == int(h)]
            if not so_src.empty:
                # dedup defensif per pasangan: 'input so harian' menang
                # (sudah unik per (pasangan×tanggal) dari LANGKAH 9 —
                # jalur ini hanya utk input df buatan/test).
                so_src = so_src.assign(
                    _s=so_src["SOURCE DATA"].astype(str))
                so_src = so_src[
                    so_src["_s"].str.strip().ne("")]
                so_src = (
                    so_src.assign(
                        _harian=so_src["_s"].str.strip().str.lower()
                        == "input so harian")
                    .sort_values("_harian", kind="mergesort")
                    .drop_duplicates(subset=["Nama Barang", "NAMA RESTO"],
                                     keep="last")
                )
                self._so_source_lookup = {
                    (str(b), str(r)): str(v).strip()
                    for b, r, v in zip(so_src["Nama Barang"],
                                       so_src["NAMA RESTO"],
                                       so_src["SOURCE DATA"])
                }

        # v3.9.23 (poin 6) — CEK "RI Balancing" KOLOM UTAMA: pasangan
        # (barang, resto) yang punya ≥1 dokumen IN ber-PERIODE Nomor PO
        # DI LUAR periode bisnis RI-nya (v3.9.24 klarifikasi user: satu
        # periode = tgl 26 bulan lalu s/d 25 bulan RI — RI 1 Okt ↔ PO
        # Sep TETAP satu periode [tak di-flag]; PO Agu di luar periode
        # → balancing) dgn TANGGAL DOKUMEN ≤ H (scope analisa — dokumen
        # tercatat setelah H belum termasuk; tanggal bulan-lalu negatif
        # tetap masuk, kronologis sebelum tanggal 1). Logika periode =
        # _ri_balancing (doc_codes — sama dgn popup Rincian IN & Catatan
        # Audit, tanggal-aware batas 25/26 + wrap tahun, hanya dokumen
        # berprefiks "RI.").
        # Cache per (identitas in_detail, h) — scan O(n) regex hanya saat
        # data/H berubah, bukan tiap refresh.
        _rib = self._ri_bal_cache
        _det = self.in_detail
        if _rib is not None and _rib[0] is _det and _rib[1] == h:
            self._ri_bal_pairs = _rib[2]
        else:
            if _det is not None and not _det.empty \
                    and "Tanggal" in getattr(_det, "columns", []):
                _t = pd.to_numeric(_det["Tanggal"], errors="coerce")
                _det_in_scope = _det[_t <= h]
            else:
                _det_in_scope = None
            self._ri_bal_pairs = frozenset(
                ri_balancing_docs(_det_in_scope).keys())
            self._ri_bal_cache = (_det, h, self._ri_bal_pairs)

        if df_filtered.empty:
            return pd.DataFrame()

        try:
            pivot = df_filtered.pivot_table(
                index=["Nama Barang", "NAMA RESTO", "SATUAN"],
                columns=["JENIS", "Tanggal_num"],
                values="NILAI",
                aggfunc="sum",
                fill_value=0,
            )
        except Exception:
            # FIX 6d1-06 — dulu exception ditelan senyap → frame kosong →
            # status generik 'Tidak ada data.' TANPA penyebab (kelas pola
            # berulang #5). Kini: log penyebab + RE-RAISE → run_async
            # on_error menampilkan status '⚠ Gagal menghitung deviasi:'
            # + me-reset _busy/_pending (jalur error yang sudah ada).
            _LOG.warning("deviasi: pivot_table gagal dibangun",
                         exc_info=True)
            raise

        if pivot.empty:
            return pd.DataFrame()

        pivot = pivot.reset_index()

        # v3.9.18 — FOKUS RESTO FOLDER "1. DEVIASI WEEKLY" (permintaan
        # user: "resto yang dianalisa hanya berfokus pada resto yang ada
        # di folder 1. DEVIASI WEEKLY aja jangan semua"). JENIS 1.SO /
        # 5.BARANG MASUK hanya bersumber dari rekap mentah; Tanggal POSITIF
        # = rekap berjalan (sheet '1  DEVIASI WEEKLY' folder RekapBerjalan)
        # — rekap bulan lalu dinegasikan (negatif) dan berasal dari folder
        # lain (1.12 Rekap Mentah Bulan Lalu), jadi TIDAK ikut menentukan
        # scope. Resto tanpa rekap (hanya ada di 32.24/42.05/9901/22.05/
        # 42.15) dikeluarkan — dulu barisnya menampilkan Deviasi =
        # 0 − Sistem = minus palsu.
        # BARANG tetap DUA ARAH (permintaan user: "look up nama barang ini
        # pakai dua arah ... tidak hanya barang di folder deviasi weekly
        # aja tapi juga sebaliknya"): barang ber-rekap MAUPUN barang yang
        # hanya ada di data app utk resto rekap — keduanya tampil.
        rekap_mask = df["JENIS"].isin(("1.SO", "5.BARANG MASUK")) & (tnum >= 1)
        rekap_restos = pd.Index(
            df.loc[rekap_mask, "NAMA RESTO"].astype(str).unique())
        pivot = pivot[
            pivot["NAMA RESTO"].astype(str).isin(rekap_restos)]

        n = len(pivot)

        # v3.9.33 — AUDIT FIX (48-b P1): kunci tanggal SO bulan-lalu. Rekap
        # bulan lalu bernomor NEGATIF dan Tanggal 0 TIDAK PERNAH ada (baris
        # template kosong). Lookup SO(H−1)/SO(H−2) lama membaca kunci 0 saat
        # H≤2 → SELALU 0: di H=1, SO bulan lalu hanya terbaca sebagai
        # SO(H−2) sehingga W/CEK/Stok Seharusnya salah.
        # v3.11.1 — FIX (audit 12-a/12-b bug 4): premis lama “−1 = saldo
        # penutupan bulan lalu” SALAH — pipeline TIDAK PERNAH memproduksi
        # kunci −1 (rekap lalu = −25..−31; 42.17 → tgl 1; 3224/4205 lalu =
        # 5 hari terakhir). Penutupan = hari TERAKHIR bulan lalu yang
        # tercatat SO = kunci NEGATIF TERKECIL di frame. Pemetaan 0 →
        # kunci penutupan NYATA itu: H=1 → SO(H−1) = penutupan; H=2 →
        # SO(H−2) = penutupan; H≥3 tak berubah (konsisten fix fn_audit
        # v3.9.6). Tanpa SO bulan-lalu di frame → fallback −1 (inert —
        # arr() 0, perilaku lama). (Kunci dihitung di ATAS, sebelum
        # tanggal_range — window H≤2 memuatnya supaya lookup menemukan
        # barisnya.)

        def _day_key(t) -> int:
            return _closing_key if t == 0 else t

        def arr(jenis: str, tgl) -> np.ndarray:
            """Kolom (JENIS, Tanggal) sebagai array float64 (0 bila absen) —
            semantik identik get_val versi lama (NaN → 0)."""
            key = (jenis, float(tgl))
            if key in pivot.columns:
                return pd.to_numeric(
                    pivot[key], errors="coerce").fillna(0).to_numpy(
                    dtype="float64")
            return np.zeros(n, dtype="float64")

        # FIX 6d1-03 — H=1: SO(H−2) jatuh ke tanggal −1 = kunci rekap
        # PENUTUPAN bulan lalu — kunci yang SAMA dengan SO(H−1) (lewat
        # pemetaan 0→−1 fix 48-b) → dua kolom tampil DUPLIKAT saldo
        # penutupan. "Tanggal dua hari sebelum tanggal 1" tak pernah ada
        # (kunci −2 tidak ada di data) → kolom jujur kosong (0 → tampil
        # '-' di _fmt_num — pola `else 0` _prepare_rows); saldo penutupan
        # tetap tampil SEKALI di SO(H−1). H=2 tak berubah (SO(H−2) =
        # penutupan by-design fix 48-b); H≥3 tak tersentuh.
        so_m2 = (np.zeros(n, dtype="float64") if h == 1
                 else arr("1.SO", _day_key(h - 2)))
        so_m1 = arr("1.SO", _day_key(h - 1))
        in_m1 = arr("4.IN", h - 1)
        so_h = arr("1.SO", h)
        in_h = arr("4.IN", h)
        out_h = arr("9.ACR", h)
        bk_h = arr("8.BARANG KELUAR", h)
        so_p1 = arr("1.SO", h + 1)
        in_p1 = arr("4.IN", h + 1)
        so_p2 = arr("1.SO", h + 2)
        sistem = arr("2.SALDO AKHIR", h)

        # v3.9.32 — pasangan SALDO-ONLY (42.17): satu-satunya barisnya
        # ('2.SALDO AKHIR', t=1) → Sistem = saldo running-stock t=1
        # (= saldo 42.17; tidak ada mutasi sesudahnya). Deviasi = SO_H
        # (0) − saldo → pasangan tampil dgn selisih nyata, bukan 0−0.
        # v3.9.33 — AUDIT FIX (48-b P1-LOW): dulu mask hanya mencakup
        # pasangan TANPA baris window (efektif saat H>3) — untuk H≤3
        # baris t=1 42.17 MASUK window → Sistem = arr('2.SALDO AKHIR',
        # H) = 0 → fix v3.9.32 INERT (Deviasi 0−0). Kini cabang np.where
        # juga mencakup pasangan TANPA baris saldo ('2.SALDO AKHIR', H)
        # — Sistem = saldo t=1 juga (Deviasi = SO_H − saldo). Pasangan
        # BER baris saldo di H (AYAM-style) tetap jalur normal — nilai
        # tabel tak berubah (regresi diuji /tmp).
        # T-3 FIX — fallback kini = saldo t=1 + Σ mutasi (IN − OUT − BK)
        # tanggal 2..H (lihat blok _saldo_only_rows di bawah); dulu CUMA
        # saldo t=1 → SEMUA mutasi setelah t=1 diabaikan.
        _saldo_h_pairs = pd.Index(_pair_key[
            (df["JENIS"] == "2.SALDO AKHIR") & (tnum == h)].unique())
        _pk_pivot = (pivot["Nama Barang"].astype(str) + "\x1f"
                     + pivot["NAMA RESTO"].astype(str))
        # v3.11.7 — pasangan dgn BARIS 1.SO di tanggal H (baris ADA ≠
        # nilai 0 — arr() fill 0 tak membedakan): dasar kondisi CEK
        # "Hilang dari Pencatatan" (SO tercatat NOL persis, bukan
        # sekadar tak direkam → tampil '-' di tabel).
        #
        # v3.13.1 — FIX DEEP AUDIT (repro /home/z/audit/repro1): kunci
        # kini BER-SATUAN. Pivot rows = (Nama Barang, NAMA RESTO,
        # SATUAN) — kunci lama (barang, resto) tanpa satuan membuat
        # baris PCS pasangan yang SO-nya hanya diinput di GR (satuan
        # sibling) ikut dianggap "SO terekam di H" → SALAH LABEL:
        # "Hilang dari Pencatatan" (so_h==0 & tanpa mutasi) padahal SO
        # satuan itu sekadar belum diinput — harusnya varian data-
        # quality "Turun Drastis (SO Tidak Diinput)". SATUAN di-key APA
        # ADANYA (fillna "" — mirror nilai index pivot; bukan
        # strip/upper: pivot juga raw) supaya kedua sisi konsisten.
        if "SATUAN" in df.columns:
            _pk_sat_src = (df["Nama Barang"].astype(str) + "\x1f"
                           + df["NAMA RESTO"].astype(str) + "\x1f"
                           + df["SATUAN"].fillna("").astype(str))
            _so_h_pairs = pd.Index(_pk_sat_src[
                (df["JENIS"] == "1.SO") & (tnum == h)].unique())
            _pk_pivot_sat = (_pk_pivot + "\x1f"
                             + pivot["SATUAN"].astype(str))
            _so_h_rec = _pk_pivot_sat.isin(_so_h_pairs).to_numpy()
        else:
            _so_h_pairs = pd.Index(_pair_key[
                (df["JENIS"] == "1.SO") & (tnum == h)].unique())
            _so_h_rec = _pk_pivot.isin(_so_h_pairs).to_numpy()
        _saldo_only_rows = ~(_pk_pivot.isin(_window_pairs)
                             & _pk_pivot.isin(_saldo_h_pairs)).to_numpy()
        if _saldo_only_rows.any():
            # T-3 FIX — fallback pasangan TANPA baris '2.SALDO AKHIR' di
            # H: saldo t=1 + Σ mutasi (IN − OUT − BK) tanggal 2..H per
            # (pasangan, satuan) — konsisten rumus running-stock pipeline
            # (SALDO AKHIR = saldo_awal + cumsum mutasi; dulu CUMA saldo
            # t=1 → mutasi setelah t=1 diabaikan, mis. saldo 42.17 t=1
            # + IN t=5). Dihitung dari df PENUH, bukan pivot: window pivot
            # hanya H±2 (mutasi 2..H−3 tak pernah masuk pivot) & baris
            # saldo t=1 hanya di-pull utk pasangan NON-window (pasangan
            # window H>3 ber-basis 0 di pivot). Join key-frame = pola
            # blok Total ACR di bawah; pasangan tanpa mutasi setelah t=1
            # → nilai saldo t=1 persis perilaku lama (regresi §44/§55).
            _is_sa1 = ((df["JENIS"] == "2.SALDO AKHIR") & (tnum == 1))
            _is_mov = (df["JENIS"].isin(("4.IN", "9.ACR",
                                         "8.BARANG KELUAR"))
                       & (tnum > 1) & (tnum <= h))
            _fb_mask = (_is_sa1 | _is_mov).fillna(False).to_numpy(
                dtype=bool)
            _fb_src = df[_fb_mask]
            if _fb_src.empty:
                _sistem_fb = np.zeros(n, dtype="float64")
            else:
                _fb_sign = np.where(
                    (_fb_src["JENIS"] == "4.IN").to_numpy()
                    | (_fb_src["JENIS"] == "2.SALDO AKHIR").to_numpy(),
                    1.0, -1.0)
                _fb_sum = _fb_src.assign(
                    _v=_fb_sign * pd.to_numeric(
                        _fb_src["NILAI"], errors="coerce").fillna(0.0)
                    .to_numpy(dtype="float64"),
                    SATUAN=_fb_src["SATUAN"].fillna(""),
                ).groupby(["Nama Barang", "NAMA RESTO", "SATUAN"],
                          as_index=False, dropna=False)["_v"].sum()
                _fb = pd.DataFrame({
                    "Nama Barang": pivot["Nama Barang"].to_numpy(),
                    "NAMA RESTO": pivot["NAMA RESTO"].to_numpy(),
                    "SATUAN": pivot["SATUAN"].to_numpy(),
                }).merge(_fb_sum, on=["Nama Barang", "NAMA RESTO",
                                      "SATUAN"], how="left")
                _sistem_fb = _fb["_v"].fillna(0.0).to_numpy(
                    dtype="float64")
            sistem = np.where(_saldo_only_rows, _sistem_fb, sistem)

        # v3.11 — SALDO SISTEM dari file 42.17 folder '6. 42.17' (format
        # sama dgn saldo awal; user: "harusnya khusus saldo sistem di
        # tab deviasi gr dan deviasi pcs ambil dari folder ...6. 42.17.
        # Lain nya tak perlu diubah"). Pasangan yang ADA di peta
        # (pipeline: append1 → query_4217_saldo_sistem, keep_zero —
        # saldo 0 sistem = informasi sah) → Sistem = nilai file (snapshot
        # 42.17 yang user tarik saat analisa), MENIMPA running-stock &
        # cabang saldo-only di atas. Pasangan TAK ada di peta → nilai
        # running-stock tetap dipakai (fallback perilaku lama — folder
        # kosong / barang tak bersaldo di 42.17). Kolom lain (SO_H,
        # Deviasi = SO_H − Sistem, Nominal, Rank) mengikuti otomatis.
        _ss_map = getattr(self, "saldo_sistem_map", None) or {}
        # v3.20.0 — _ss_mask di-HOIST keluar blok (init None): mask
        # "pasangan ADA di peta 42.17" kini juga dipakai kondisi CEK
        # "Tanpa Sistem" (user: "tampilkan analisa 'Tanpa Sistem' jika
        # Saldo SO ada namun Saldo sistem tidak ada") — None = override
        # 42.17 TIDAK aktif (peta kosong / mode 'pivot') → kondisi mati.
        _ss_mask: np.ndarray | None = None
        # v3.11.40 — MODE SALDO SISTEM (user: "2 mode saldo sistem — default
        # 42.17 / opsi pivot"): mode "pivot" = TANPA override file 42.17
        # (pakai running-stock saldo akhir pivot = arr('2.SALDO AKHIR', H)
        # + cabang saldo-only di atas). Mode "4217" (default) = override
        # file 42.17 diterapkan (perilaku lama — user: "sudah benar").
        if _ss_map and self.saldo_sistem_mode == "4217":
            # v3.11.1 — kunci dinormalisasi (upper + rapat spasi + segmen
            # resto setelah titik — konvensi join file lalu/komparasi):
            # drift whitespace/case file 42.17 ('AYAM ', 'ayam') tak lagi
            # me-miss override SENYAP (audit 12-a probe 2.2/2.4 — data asli
            # terukur 0 drift, murni hardening; nama persis tetap match).
            _ss_lookup = {f"{_norm_name_lalu(b)}\x1f{_norm_resto_lalu(r)}": v
                          for (b, r), v in _ss_map.items()}
            _ss_keys = (pivot["Nama Barang"].astype(str)
                        .map(_norm_name_lalu) + "\x1f"
                        + pivot["NAMA RESTO"].astype(str)
                        .map(_norm_resto_lalu))
            _ss_vals = _ss_keys.map(_ss_lookup)
            _ss_mask = _ss_vals.notna().to_numpy()
            if _ss_mask.any():
                sistem = np.where(
                    _ss_mask,
                    _ss_vals.fillna(0.0).to_numpy(dtype="float64"),
                    sistem)
                _LOG.info(
                    "deviasi %s: saldo sistem 42.17 ('6. 42.17') menimpa "
                    "kolom Sistem utk %d/%d pasangan (sisanya fallback "
                    "running-stock)",
                    self.satuan_mode, int(_ss_mask.sum()), n)

        # v3.9.53 — DEVIASI BULAN LALU (kuantiti) per pasangan = DEV Lalu
        # FILE deviasi resmi (tab ⚖ Komparasi — parse_deviasi_file) — NILAI
        # ASLI bertanda (user: "Deviasi bulan lalu yang ditampilkan di tab
        # deviasi gr dan pcs pakai nilai asli jangan pakai nilai absolute
        # yang ditampilkan. Absolute untuk perhitungan saja"); minggu
        # pembanding MENYESUAIKAN H (user: "Week ... menyesuaikan kolom H
        # di tab deviasi GR dan PCS untuk Deviasi bulan lalu" — mirror
        # _pilih_minggu_lalu v3.9.41 "jika week 1 maka ambil data week 1
        # juga") + bulan TERBARU file (parity hitung_nominal_lalu_pairs
        # tab 🧮 — angka PERSIS sama dgn kolom 'DEV Lalu' tab 📋 Laporan
        # Deviasi). Dulu v3.9.51-52: Σ 3.DEVIASI tgl negatif rekap lalu —
        # cakupan rekap lalu HANYA tgl -25..-31 (fn_rekap_mentah mode
        # 'lalu') & nilai mentahnya tak sebanding kuantitas deviasi resmi
        # → DIGANTI sumber file. NaN = pasangan tanpa file/tanpa baris
        # pembanding (tampil '-'); ABSOLUTE dipakai HANYA klasifikasi
        # ANALISA CEK lalu→kini di bawah (|kini| vs |lalu|). Kunci pasangan
        # (resto_norm, bahan_norm, satuan_norm) — mirror normalisasi join
        # komparasi; T-4 FIX — satuan masuk kunci (barang dua-satuan GR+PCS
        # dulu SATU entri: tab GR & tab PCS sama-sama menampilkan qty
        # satuan pertama — salah satuan; kini per-satuan).
        if lalu_map:
            _r53 = pivot["NAMA RESTO"].astype(str).map(_norm_resto_lalu)
            _b53 = pivot["Nama Barang"].astype(str).map(_norm_name_lalu)
            _s53 = pivot["SATUAN"].astype(str).map(_norm_sat_lalu)
            _lkey53 = _r53 + "\x1f" + _b53 + "\x1f" + _s53
            _lmap53 = {f"{r}\x1f{b}\x1f{s}": q
                       for (r, b, s), q in lalu_map.items()}
            dev_lalu = _lkey53.map(_lmap53).to_numpy(dtype="float64")
            # T-4 FALLBACK — baris yang MISS kunci eksak satuan dicoba
            # lagi kunci (resto, barang) HANYA bila file punya PERSIS
            # SATU satuan utk pasangan itu (drift rename satuan file↔
            # sekarang mis. KG↔GR, atau file TANPA kolom Satuan → semua
            # ''; pasangan multi-satuan = ambigu → tanpa fallback).
            _miss53 = np.isnan(dev_lalu)
            if _miss53.any():
                _fb_ok53 = lalu_fallback_keys(lalu_map.keys())
                _fb53 = {f"{r}\x1f{b}": q
                         for (r, b, s), q in lalu_map.items()
                         if (r, b) in _fb_ok53}
                if _fb53:
                    _dev_fb53 = (_r53 + "\x1f" + _b53).map(_fb53)\
                        .to_numpy(dtype="float64")
                    dev_lalu[_miss53] = _dev_fb53[_miss53]
        else:
            dev_lalu = np.full(n, np.nan, dtype="float64")

        deviasi = so_h - sistem

        # v3.20.1 — KOLOM RANK per grup NAMA BARANG (user: "Hapus Kolom
        # SO 27 dalam arti H = 25 dan buat analisa baru yaitu Rank per
        # group Nama Barang dengan rankingkan absolute kuantiti deviasi.
        # Misal TGRGEL, air mineral 2500, MLGPAR air mineral 1230. Maka
        # Kolom Rank untuk TGRGEL 1 karna tertinggi secara absolute
        # kuantii deviasi nya"): peringkat PER-BARIS (resto) dalam
        # kelompok Nama Barang, dasar |Deviasi| (kolom yang sama yang
        # tampil — ikut mode saldo sistem aktif). IKAT = method='min'
        # (konvensi sheet asli user: 13,13,13,16 — resto ber-|dev| sama
        # berbagi peringkat, berikutnya LONCAT); Deviasi 0 = TANPA
        # peringkat (NaN → tampil '-' — konvensi sheet asli: baris nol
        # tanpa rank). Grup di-key (Nama Barang, kelas satuan tab
        # GR/PCS) — pivot cache DIKONGSI GR+PCS (SharedPivotCache):
        # tanpa kelas, baris GR & PCS barang sama saling berebut
        # peringkat lintas tab; kelas = strip+upper == 'GR' (mirror
        # filter _prepare_rows/_filtered_pivot) → peringkat PERSIS
        # per-tab. Dihitung di pivot (bukan _prepare_rows) supaya
        # popup ⧩ kolom Rank + filter col_sel bekerja generik (kolom
        # ADA di frame — menutup kembali bug laten acb78a6 era
        # v3.9.65 dgn jalur generik, tanpa cabang derived) & rank
        # STABIL tak renumber mengikuti filter aktif.
        _sat_cls201 = np.where(
            pivot["SATUAN"].astype(str).str.strip().str.upper().to_numpy()
            == "GR", "GR", "PCS")
        _rk201 = pd.DataFrame({
            "key": (pivot["Nama Barang"].astype(str).to_numpy()
                    + "\x1f" + _sat_cls201),
            "absd": np.abs(deviasi)})
        _rk201["absd"] = _rk201["absd"].where(_rk201["absd"] != 0.0)
        rank = (_rk201["absd"].groupby(_rk201["key"])
                .rank(method="min", ascending=False)
                .to_numpy(dtype="float64"))

        # --- v3.9.6: KATEGORI DEVIASI (mirror sheet DEVIASI GR/PCS asli) ---
        # Total ACR = BOM per (barang, resto, satuan) = Σ penjualan 9.ACR
        # tanggal 1..H (kolom "Dev to BOM%" sheet asli = Deviasi/Total ACR —
        # terverifikasi nilai-per-nilai dari sheet DEVIASI GR file user).
        h_safe = max(1, h)
        out_mask = (df["JENIS"] == "9.ACR") & (tnum >= 1) & (tnum <= h)
        out_df = df[out_mask]
        if not out_df.empty:
            _nil = pd.to_numeric(out_df["NILAI"], errors="coerce")
            out_sum = (
                # v3.9.33 — AUDIT FIX (48-d): SATUAN NaN → "" (join Total
                # ACR konsisten dgn pivot yang kini ber-SATUAN "")
                out_df.assign(_n=_nil,
                              SATUAN=out_df["SATUAN"].fillna(""))
                .groupby(["Nama Barang", "NAMA RESTO", "SATUAN"],
                         as_index=False, dropna=False)["_n"].sum()
            )
            # join via key-frame (pivot masih berkolom MultiIndex (JENIS,
            # Tanggal) — tidak bisa di-merge langsung)
            keys_df = pd.DataFrame({
                "Nama Barang": pivot["Nama Barang"].to_numpy(),
                "NAMA RESTO": pivot["NAMA RESTO"].to_numpy(),
                "SATUAN": pivot["SATUAN"].to_numpy(),
            }).merge(out_sum, on=["Nama Barang", "NAMA RESTO", "SATUAN"],
                     how="left")
            total_acr = pd.to_numeric(keys_df["_total_acr"] if "_total_acr"
                                      in keys_df.columns else keys_df["_n"],
                                      errors="coerce").fillna(0.0) \
                .to_numpy(dtype="float64")
        else:
            total_acr = np.zeros(n, dtype="float64")
        acr = total_acr / h_safe                    # rata-rata penjualan harian
        with np.errstate(divide="ignore", invalid="ignore"):
            dev_to_bom = np.where(total_acr > 0, deviasi / total_acr, 0.0)
        # v3.9.27 — STOK SEHARUSNYA = W sheet 'Data Base Cek Deviasi'
        # (SO(H-1) + IN_H − KIRIMAN KELUAR_H − PENJUALAN_H — bukti data
        # real: MLGPAR/ADONAN GORENG sheet 72.589,5 vs rumus lama
        # 83.098,5). v3.9.51: kolom TAMPILAN 'Stok Seharusnya' diganti
        # 'Dev. Bulan Lalu' (lihat COLUMNS); nilai W tetap hidup sebagai
        # variabel `stok` di blok CEK kondisi-3 'Hitung Manual' di bawah
        # — rumus persis sama (so_m1 + in_h − bk_h − out_h).

        # --- CEK vektorisasi (np.select — urutan kondisi PERSIS versi lama) ---
        barang_s = pivot["Nama Barang"].astype(str)
        aktif_s = (barang_s.map(self._aktif_lookup).fillna("")
                   .astype(str).str.strip().str.upper())
        # v3.9.13: KATEGORI per barang (v3.9.29: kolom TABEL dihapus —
        # nilai tetap dipakai filter combobox post-pivot; konvensi '-'
        # bila kosong — identik in_selisih_view).
        kategori_s = (barang_s.map(self._kategori_lookup).fillna("-")
                      .astype(str))
        a = aktif_s.to_numpy()

        cond_kosong_aktif = (a == "AKTIF") & (so_h < 0)
        cond_nonaktif_stok = (a == "NON AKTIF") & (so_h > 0)

        # v3.9.27 (user: "Kondisi beda tanggal kok menghasilkan data kosong
        # semua? cek file 01.1 CEK STOCK V2.xlsb bagian sheet Data Base
        # Cek Deviasi KOLOM Y ... cek semua logika nya dan bandingkan
        # dengan yang ada di program") — KONDISI 2 "Beda Tanggal" kini
        # PORT PERSIS formula LET sheet (audit 42: simulasi 2.120 baris
        # workbook = label cached Y 128/129 eksak):
        #   v2 = (I>0 & H<F & J=0) | (H > F+50%F & I=0 & J=0)
        #   I = "In H" (IN di H) · F = SO(H-1) · H = SO_H ·
        #   J = "Out H" = KIRIMAN KELUAR di H.
        # DUA perbaikan vs v3.9.6-v3.9.26:
        # (1) J dulu dibaca dari 9.ACR (PENJUALAN) — SALAH sumber: sheet
        #     memakai KIRIMAN KELUAR (= 8.BARANG KELUAR app). Bukti data
        #     real: MLGPAR/ADONAN GORENG MEKAR — SO 202.000 > 110.289 +
        #     50%·110.289 dgn IN=0 & KIRIMAN KELUAR=0 → sheet "Beda
        #     Tanggal", app lama '' (out_h PENJUALAN 37.699,5 ≠ 0 mematikan
        #     kondisi). Perbaikan ini juga = akar masalah permintaan
        #     v3.9.22 ("Beda tanggal kok tidak ada ya"): pola asli nyaris
        #     tak pernah terpicu BUKAN karena datanya tak ada, melainkan
        #     salah kolom pembanding.
        # (2) ATURAN SO-STALE v3.9.22 (pasangan dgn tanggal SO nonzero
        #     terakhir < H) DIHAPUS — TIDAK ada di formula sheet; di data
        #     real ia menlabel mayoritas pasangan (H=25: 598/1.346 GR;
        #     H≥26: ~SEMUA) yang justru ber-DATA KOSONG (SO_H=0 → tampil
        #     '-' — itulah "menghasilkan data kosong semua" yang user
        #     pertanyakan), menenggelamkan label sheet yang bermakna.
        # v3.13.0 — MERGE (user: "mau coba yang gabung"): cabang-2 (SO
        # naik >150% TANPA kiriman — hardcode 50%) DIHAPUS dari Beda
        # Tanggal — kenaikan drastis dgn/tanpa kiriman cukup "Naik
        # Drastis" SATU ambang configurable (dulu dobel label "Beda
        # Tanggal · Naik Drastis" & ambang tak konsisten saat user
        # mengubah ambang Drastis). Beda Tanggal kini MURNI cabang-1
        # sheet: IN masuk tapi SO malah TURUN tanpa kiriman keluar
        # (pemakaian/penjualan TIDAK disyaratkan — port persis sheet).
        # S-10 FIX — SO TAK DIINPUT ≠ SO TERCATAT 0: 'Beda Tanggal' &
        # 'Hitung Manual' hanya bila baris 1.SO ADA di H (_so_h_rec —
        # pola cond_hilang/cond_drastis_norec). SO H hilang → pivot
        # fill-0 membuat so_h=0 PALSU (turun/rasio sampah) → serahkan ke
        # label missing-SO yg sesuai ('Turun Drastis (SO Tidak
        # Diinput)' bila pola turunnya terpenuhi) / CEK kosong, bukan
        # label pola-angka sheet.
        cond_tanggal = ((in_h > 0) & (so_h < so_m1) & (bk_h == 0)
                        & _so_h_rec)

        # v3.9.27 — kondisi 3 "Hitung Manual": STOK kini = W sheet
        # (= Stok Seharusnya): W = F + I − J − S = SO(H-1) + IN_H −
        # KIRIMAN KELUAR_H − PENJUALAN_H. Dulu stok = sistem + in_h −
        # out_h − bk_h (base SALDO AKHIR sistem) → 266 "Hitung Manual"
        # palsu di data real (base sistem + komponen ganda), mis.
        # PWKTAM/ADONAN PANGSIT: stok lama = 27.870+0−102.330−0 =
        # −74.460 → rasio 6,8 > 1,3 padahal W sheet = 553.695−102.330 =
        # 451.365 → rasio 0,039 — tidak terpicu. Ambang 1,3 tetap
        # (sel Y1 sheet), termasuk kasus W=0 & H≠0.
        stok = so_m1 + in_h - bk_h - out_h
        stok_safe = np.where(stok == 0, 1.0, stok)
        ratio = np.abs(so_h - stok) / np.abs(stok_safe)
        # v3.11.56 — U6: ambang HITUNG MANUAL kini configurable (dulu
        # hardcoded 1.3 — ambang sel Y1 sheet user): SharedManualAmbang —
        # spinbox kartu Filter + kartu pra-pipeline tab Proses + persist
        # settings.json (default 1.3 = perilaku lama PERSIS).
        # S-10 FIX — mirror guard cond_tanggal: rasio/stok-W hanya
        # bermakna bila SO H TERCATAT (_so_h_rec).
        cond_manual = _so_h_rec & np.where(
            stok == 0, so_h != 0, ratio > float(self.manual_ratio))

        with np.errstate(divide="ignore", invalid="ignore"):
            drop_ratio = np.divide(
                so_h, so_m1, out=np.full(n, np.inf), where=so_m1 > 0)
        # v3.11.56 — U6: ambang DRASTIS kini configurable (dulu hardcoded
        # 50): SharedDrastisAmbang — Turun Drastis bila drop_ratio <
        # pct/100; Naik Drastis bila SO_H > (1+pct/100)·SO(H−1) (mirror
        # di bawah). 50 = perilaku lama PERSIS.
        _drastis_cut = float(self.drastis_pct) / 100.0
        _drastis_base = (so_m1 > 0) & (drop_ratio < _drastis_cut)

        # v3.11.7 — kondisi "Naik Drastis" (user: "aku tertarik naik
        # drastis"; mirror Turun Drastis): SO(H) melonjak > (1+ambang)
        # dari SO(H−1) — v3.11.56 kini ikut ambang Drastis configurable
        # (_drastis_cut — dulu konstan 50%). v3.13.0 — MERGE dgn Beda
        # Tanggal cabang-2 (dihapus): kenaikan drastis — DENGAN maupun
        # TANPA kiriman — cukup label ini SATU ambang configurable.
        # so_m1 = 0 tak berlabel (barang baru / rekaman pertama ≠
        # anomali — mirror guard so_m1 > 0 Turun Drastis).
        cond_naik = (so_m1 > 0) & (so_h > so_m1 + _drastis_cut * so_m1)

        # v3.11.7 — kondisi "Hilang dari Pencatatan" (user: "aku
        # tertarik ... Hilang dari pencatatan"): kemarin bersaldo (>0),
        # hari ini SO tercatat NOL PERSIS — baris 1.SO ADA di H
        # (_so_h_rec; baris TAK ada = tak direkam → varian "SO Tidak
        # Diinput" di bawah, bukan label ini) — TANPA mutasi penutup apa
        # pun (IN/OUT/BK = 0) → stok lenyap tanpa jejak sistem: kasus
        # ekstrem Turun Drastis, beda kelas kecurigaan. v3.13.0 —
        # MERGE (nested): Hilang MENGECUALIKAN Turun Drastis (dulu dobel
        # 'Hilang dari Pencatatan · Turun Drastis' — informasi sama
        # ditulis 2×; prioritas label utama tetap Hilang).
        cond_hilang = ((so_m1 > 0) & (so_h == 0) & (in_h == 0)
                       & (bk_h == 0) & (out_h == 0) & _so_h_rec)

        # v3.13.0 — TURUN DRASTIS DIBEDAKAN (user: "aku mau turun
        # drastis dibedakan"): baris 1.SO TERCATAT di H (_so_h_rec) &
        # turun melampaui ambang → "Turun Drastis" (penurunan NYATA —
        # termasuk SO tercatat 0 persis DENGAN mutasi penutup). Baris
        # 1.SO TAK ADA di H (pivot fill 0 → drop_ratio 0 = drop palsu
        # 100%) → "Turun Drastis (SO Tidak Diinput)" — penurunan murni
        # karena SO hari H belum direkam (data-quality; SO(H−1) wajib
        # > 0 supaya pasangan tanpa rekam SO kemarin pun tak berlabel
        # — jangan ulangi dominasi aturan SO-stale v3.9.22 yang pernah
        # menenggelamkan label sheet).
        cond_drastis = _drastis_base & _so_h_rec & ~cond_hilang
        cond_drastis_norec = _drastis_base & ~_so_h_rec

        # v3.9.6: kondisi ke-5 "ACR to BOM" — |Deviasi| melebihi ambang%
        # × Total ACR (BOM/penjualan 1..H): selisih stok lebih besar dari
        # pemakaian teoretis sebulan → pasti salah. Melengkapi port
        # formula LET (dulu "4 dari 5 kondisi — ACR butuh BOM, TODO");
        # kategori sama persis string sheet Follow UP / DEVIASI GR file
        # asli user.
        # v3.9.21 (user: "harusnya ada threshold > 80% absolute dan aku
        # bisa atur"): dulu kaku > 100% × Total ACR — kini ambang bisa
        # diatur (default 80; spinbox kedua tab; SharedACRThreshold).
        _acr_cut = float(self.acr_threshold) / 100.0
        cond_acr = (total_acr > 0) & (np.abs(deviasi) > _acr_cut * total_acr)

        # v3.11.9 — kondisi ke-10 "BOM 0" (user: "analisa BOM 0 di kolom
        # CEK bila ACR = 0 dan ada Saldo SO"): Total ACR sebulan (Σ 9.ACR
        # 1..H) NOL PERSIS — sistem tidak mencatat pemakaian apa pun —
        # namun SO(H) tercatat POSITIF → stok mengendap tanpa perputaran
        # sistem: BOM (Bill of Material) nihil, selisih tak bisa
        # diverifikasi lewat penjualan. so_h > 0 otomatis berarti baris
        # SO tercatat (fill-0 pivot: tak direkam → 0 → tak lolos guard).
        # Prioritas PALING BAWAH (di bawah ACR to BOM): kasus khusus
        # tanpa pemakaian — label lain yang juga terpicu lebih actionable.
        cond_bom0 = (total_acr == 0) & (so_h > 0)

        # v3.9.19 — kondisi ke-0 "Promix 04" (PRIORITAS PERTAMA):
        # SO pasangan ini bersumber BUKAN "input so harian" (mis. promix
        # 04 dine in / take away — SO turunan sistem penjualan) → pola
        # CEK lain (naik/turun SO, rasio stok) tidak bermakna utk SO
        # turunan; tampilkan sumbernya. Tanpa data SOURCE DATA (pasangan
        # tanpa rekap SO) → kondisi tidak berlaku (bukan promix).
        so_src_s = pd.Series(
            [self._so_source_lookup.get((b, r), "")
             for b, r in zip(barang_s, pivot["NAMA RESTO"].astype(str))],
            index=barang_s.index,
        )
        cond_promix = so_src_s.str.strip().str.lower().ne("") \
            & so_src_s.str.strip().str.lower().ne("input so harian")

        # v3.9.23 (poin 6) — kondisi ke-1 "RI Balancing": pasangan punya
        # dokumen IN (bulan Nomor RI ≠ bulan Nomor PO, tanggal dok ≤ H).
        # PRIORITAS: tetap di bawah Promix 04 (SO turunan sistem — by
        # design v3.9.19), di ATAS kondisi pola numerik (Kosong/Tanggal/
        # Manual/Drastis/ACR): anomali STRUKTUR DOKUMEN (faktual — RI
        # benar-benar dibuat beda bulan dari PO) lebih pasti & lebih
        # actionable daripada heuristik pola angka. (v3.9.22-26 aturan
        # SO-stale pernah mendominasi 97,8% pasangan GR — dihapus
        # v3.9.27, lihat blok kondisi 2 di atas.)
        _ri_bal_pairs = getattr(self, "_ri_bal_pairs", frozenset())
        # v3.16.0 — FIX (audit V3 U-13): kunci lookup dinormalisasi —
        # ri_balancing_docs (doc_codes) kini ber-kunci kanonik; sisi
        # pivot memakai ejaan perwakilan RAW append1 (bisa '1041.BDGUKU'
        # / drift case) → tanpa normalisasi sini, label "RI Balancing"
        # me-miss senyap utk pasangan drift (kelas bug v3.11.59 yang
        # tersisa di jalur ini). Normalisasi idempoten pada nilai
        # kanonik (mirror blok override 42.17 L3287).
        _bk_s = barang_s.map(norm_nama_barang_key)
        _rk_s = pivot["NAMA RESTO"].astype(str).map(norm_nama_resto_key)
        cond_ri_bal = np.array(
            [(b, r) in _ri_bal_pairs
             for b, r in zip(_bk_s, _rk_s)],
            dtype=bool,
        )

        # v3.18.1 — kondisi "Shift Deviasi" (engine anomali_shift — SAMA
        # dgn tab 🚨 Radar Anomali; memo single-entry (data, H) → GR/PCS/
        # radar BERBAGI hasil, deteksi berat hanya SEKALI per run):
        # pergeseran LEVEL |deviasi| harian per pasangan × satuan —
        # median level pasca-shift ≥ ×2 median baseline & ≥2 hari di
        # level baru (spike 1 hari / pemulihan tak berlabel). Kasus user:
        # BJMHAS · CUP 14 PCS — stabil (224) tgl 2-22 → (1.293) tgl 23
        # bersama IN 1.000 → KONSTAN (1.343)/(1.390) tgl 24-25: growth
        # harian 'tenang' lagi di 24-25 padahal level baru MENEMPEL —
        # satu-satunya label CEK yang menilai SERI DEVIASI lintas
        # tanggal (label lain SO/stok per-hari). Kunci KANONIK 3-tuple
        # (kb, kr, satuan upper — mirror com_gap_map v3.13.0). Kegagalan
        # engine → segmen kosong (fitur pelengkap ≠ tabel gagal — pola
        # potensi_po_map/com_gap_map di atas).
        _sh_map: dict = {}
        try:
            # v4.1.0 — basis Deviasi H engine mengikuti peta saldo sistem
            # 42.17 + mode tabel utama (PARITAS dgn tab 🚨 Radar & kolom
            # Deviasi tabel ini sendiri — FP-4: tanpa ini radar & label
            # CEK bisa saling bertentangan saat 42.17 ≠ running-stock;
            # memo single-entry BERBAGI dgn radar karena app meneruskan
            # objek peta yang sama ke kedua view).
            _anom = detect_shift_anomalies(
                data, h,
                saldo_sistem_map=getattr(self, "saldo_sistem_map", None),
                saldo_sistem_mode=getattr(self, "saldo_sistem_mode",
                                          "4217"))
        except Exception:  # noqa: BLE001 — segmen ≠ tabel gagal
            _LOG.debug("deviasi: peta shift anomali gagal dibangun",
                       exc_info=True)
            _anom = None
        if _anom is not None and not _anom.empty:
            for _rec in _anom.to_dict("records"):
                _sh_map[(_rec["kb"], _rec["kr"], _rec["satn"])] = _rec
        cond_shift = np.zeros(n, dtype=bool)
        _sh_txt = np.full(n, "", dtype=object)
        if _sh_map:
            _sat_sh = (pivot["SATUAN"].fillna("").astype(str)
                       .str.strip().str.upper().to_numpy())
            for _i, (_b, _r, _s) in enumerate(zip(
                    _bk_s.to_numpy(), _rk_s.to_numpy(), _sat_sh)):
                _rec = _sh_map.get((_b, _r, _s))
                if _rec is not None:
                    cond_shift[_i] = True
                    _sh_txt[_i] = shift_segment_text(_rec, self._fmt_num)

        # v3.20.0 — kondisi "Tanpa Sistem" (user: "tambah juga analisa
        # baru yaitu: analisa kolom cek untuk tampilkan analisa 'Tanpa
        # Sistem' jika Saldo SO (File excel dari Folder Deviasi Weekly)
        # ada namun Saldo sistem (File 42.17) tidak ada"): pasangan punya
        # baris Saldo SO rekap Deviasi Weekly pada tanggal analisa H
        # (_so_h_rec — baris ADA) dengan SALDO BERNILAI (so_h ≠ 0)
        # TAPI TIDAK ada di peta saldo sistem 42.17 (folder '6. 42.17',
        # keep_zero — saldo 0 sistem = informasi SAH yang TETAP dianggap
        # "ada"). Kolom Sistem pasangan ini jatuh ke fallback
        # running-stock → angka Deviasi TIDAK bisa dibandingkan langsung
        # ke file 42.17 → barang tak terlacak di sistem (master data
        # gudang / kategori 42.17 tak memuat pasangan ini).
        # v3.20.1 — FIX BUG USER ("ada bug di mana kondisi SO 0 dan saldo
        # Sistem 0 menghasilkan analisa palsu tanpa sistem padahal kedua
        # nya kosong. Dan ini enggak hanya kondisi SO 0 tapi sistem >0
        # ya tapi juga kebalikan yaitu Sistem tidak sama dengan 0 tapi
        # SO 0"): syarat so_h ≠ 0 DITAMBAHKAN — baris 1.SO rekap yang
        # terekam bernilai 0 = saldo SO KOSONG ("Saldo SO ada" yang
        # bermakna = saldo NYATA ≠ 0), apapun nilai kolom Sistemnya
        # (fallback 0 MAUPUN > 0 — keduanya dilaporkan user sebagai
        # analisa palsu): pasangan SO-0/tak-di-peta TIDAK lagi
        # di-Tanpa-Sistem-kan. so_h < 0 (saldo minus tercatat) tetap
        # SAH (saldo nyata — bukan kosong).
        # v3.20.2 — FIX BUG USER ("kenapa SBYDAR Mika/cup dipping So 25
        # lebih dari 0 dan sistem 0 tidak terdeteksi tanpa sistem di
        # kolom cek tab deviasi pcs dan deviasi gr"): kasus nyata —
        # pasangan ADA di peta 42.17 (keep_zero) tapi saldo sistemnya
        # TEPAT 0 (kolom Sistem tampil '-') SEDANGKA SO fisik nyata
        # (24.916) → v3.20.0 salah kelas: "saldo 0 sistem = informasi
        # sah" hanya berlaku utk KEBERADAAN BARIS (bukti sistem
        # MELACAK barang), BUKAN utk kesimpulan "deviasi
        # terverifikasi" — sistem bilang stok KOSONG padahal fisik ada
        # = sistem TIDAK memiliki saldo barang ini → Deviasi = SO murni
        # (24.916 − 0) sama tak terverifikasinya dgn pasangan tak
        # di-peta. "Tanpa Sistem" kini DUA bentuk: (a) tak ada di peta
        # 42.17, (b) ADA di peta tapi saldo sistem = 0 — keduanya
        # hanya bila SO rekap NYATA (≠ 0, v3.20.1). Kontrak lain utuh:
        # di-peta saldo > 0 → BUKAN (sistem benar-benar melacak stok);
        # SO 0 → TANPA label apapun nilai peta (v3.20.1); mode pivot /
        # peta kosong → kondisi mati.
        # PRIORITASI ke-2 — setelah Promix 04/RI Balancing (kelas
        # temuan STRUKTUR/PROVENANS DATA: fakta keberadaan baris, bukan
        # heuristik pola angka — label pola angka di bawahnya tetap
        # tampil sbg segmen); gap data sistem menentukan CARA BACA
        # seluruh baris (basis pembanding), pola angka baru bermakna
        # setelah basisnya jelas.
        # _ss_mask None = peta 42.17 kosong / mode 'pivot' → kondisi
        # MATI (tanpa file 42.17 yang dimuat, "tak ada di sistem" tak
        # bisa dibuktikan — jangan menuduh tanpa bukti; mode pivot =
        # user memilih basis running-stock by design).
        cond_tanpa_sistem = np.zeros(n, dtype=bool)
        if _ss_mask is not None:
            # v3.20.2 — _sis_nol: pasangan ADA di peta 42.17 tapi saldo
            # sistemnya 0 (sistem = nilai peta pasca-override — 0 persis
            # dari baris keep_zero file; fallback running-stock tak
            # tersentung klausa ini karena di-& dgn _ss_mask).
            _sis_nol = _ss_mask & (sistem == 0)
            cond_tanpa_sistem = (((~_ss_mask) | _sis_nol) & _so_h_rec
                                 & (so_h != 0))

        # v3.11.7 — SEMUA LABEL TERPICU TAMPIL BERGABUNG ' · ' (user:
        # "Semua yang terpicu"): dulu np.select mengembalikan HANYA
        # label prioritas pertama — kondisi lain yang juga terpenuhi
        # tenggelam (mis. In>0 & SO turun ≥50% memicu Beda Tanggal DAN
        # Turun Drastis, hanya Beda Tanggal yang tampil). Urutan segmen
        # = URUTAN PRIORITAS; label PERTAMA tetap menentukan warna
        # baris + footer 'CEK n' + snapshot follow-up 'cek' (konsumen
        # split(' · ')[0] tak berubah makna; fp menetralkan 'cek').
        _CEK_COND_LABELS = (
            (cond_promix.to_numpy(dtype=bool), "Promix 04"),
            (cond_ri_bal, "RI Balancing"),
            (cond_tanpa_sistem, "Tanpa Sistem"),
            (cond_kosong_aktif, "Kosong (AKTIF)"),
            (cond_nonaktif_stok, "Non Aktif (Masih Stok)"),
            (cond_tanggal, "Beda Tanggal"),
            (cond_manual, "Hitung Manual"),
            (cond_hilang, "Hilang dari Pencatatan"),
            (cond_drastis, "Turun Drastis"),
            (cond_drastis_norec, "Turun Drastis (SO Tidak Diinput)"),
            (cond_naik, "Naik Drastis"),
            (cond_shift, "Shift Deviasi"),
            (cond_acr, "ACR to BOM"),
            (cond_bom0, "BOM 0"),
        )
        cek = np.array(
            [" \u00b7 ".join(lbl for c, lbl in _CEK_COND_LABELS
                              if bool(c[i]))
             for i in range(n)], dtype=object)

        # v3.9.51 — ANALISA DEVIASI LALU→KINI di teks CEK (user: "kolom
        # Cek tambahkan analisa Penurunan tertinggi, peningkatan tertinggi
        # atau berubah arah seperti pada tab laporan deviasi tab analisa.
        # Cuman tidak hanya penurunan tinggi atau peningkatan tinggi tapi
        # berapa persen penurunann atau peningkatan tersebut. Tapi hitung
        # penurunan dan peningkatan kuantiti deviasi di absolute dulu
        # ya."). Pembanding = |Deviasi(H)| vs |Σ Dev bulan lalu| —
        # ABSOLUT DULU (mirror v3.9.16 komparasi); klasifikasi mirror
        # ANALISA komparasi: tanda berlawanan → Berubah Arah; |selisih| ≤
        # toleransi → Stabil (TANPA label — CEK tetap fokus anomali);
        # selisih > 0 → Peningkatan Qty +p%, < 0 → Penurunan
        # Qty -p% (basis |lalu|; |lalu|=0 → label tanpa persen —
        # pembagian tak terdefinisi). Pasangan tanpa baris rekap lalu →
        # tanpa analisa. Segmen ditambahkan ke teks CEK dengan pemisah
        # ' · ' (label anomali check tetap di depan).
        _has_lalu = ~np.isnan(dev_lalu)
        _a_now = np.abs(deviasi)
        _a_lalu = np.abs(dev_lalu)
        _sel_l = _a_now - _a_lalu
        _tol_l = self._LALU_TOL_ABS + self._LALU_TOL_REL * _a_lalu
        _flip_l = _has_lalu & ((deviasi * dev_lalu) < 0.0)
        with np.errstate(divide="ignore", invalid="ignore"):
            _pct_l = np.where(_a_lalu > 0, _sel_l / _a_lalu, np.nan)
        ana = []
        for i in range(n):
            if not _has_lalu[i]:
                ana.append("")
            elif _flip_l[i]:
                ana.append(self.ANALISA_ARAH_TXT)
            elif abs(_sel_l[i]) <= _tol_l[i]:
                ana.append("")                    # Stabil — tanpa label
            else:
                _lab = (self.ANALISA_NAIK_TXT if _sel_l[i] > 0
                        else self.ANALISA_TURUN_TXT)
                _p = _pct_l[i]
                if not np.isnan(_p):
                    _sp = (f"{abs(_p) * 100:,.1f}"
                           .replace(",", "\u00a0").replace(".", ",")
                           .replace("\u00a0", "."))
                    _lab = f"{_lab} {'+' if _p > 0 else '-'}{_sp}%"
                ana.append(_lab)
        # v3.11 — KETERANGAN PO "Potensi PO belum dibuat" (user: "khusus
        # nama barang yang ada di file 32.24 atau eksternal atau campuran
        # tambah logika misal BARANG MASUK ada SO naik tapi 3224 0 dan
        # 9901 0 maka tambah keterangan = Potensi PO belum dibuat"):
        # segmen CEK pada TANGGAL ANALISA H — pasangan bersuplai
        # eksternal/campuran (32.24/9901) dgn BM rekap > 0 + SO naik,
        # namun TANPA penerimaan sistem 32.24 & 9901 → fisik naik tanpa
        # jejak sistem → besar kemungkinan PO belum dibuat di Accurate.
        # Logika/scope lengkap + cache per identitas data: po_keterangan.
        try:
            _po_map = potensi_po_map(data, self.in_detail)
        except Exception:  # noqa: BLE001 — keterangan ≠ tabel gagal
            _LOG.debug("deviasi: peta keterangan PO gagal dibangun",
                       exc_info=True)
            _po_map = {}
        _po_seg = np.zeros(n, dtype=bool)
        if _po_map:
            _h_int = int(h)
            # v3.16.0 — FIX (audit V3 U-12): potensi_po_map ber-kunci
            # KANONIK (norm_nama_barang_key × norm_nama_resto_key —
            # po_keterangan._build_map) tapi lookup memakai ejaan RAW
            # perwakilan append1 → pasangan drift ('1041.BDGUKU' dsb.)
            # me-miss senyap: kolom CEK tanpa "Potensi PO belum dibuat"
            # PADAHAL popup (potensi_po_label_for — normalisasi internal)
            # MENUNJUKKAN label-nya. Lookup kini ber-kunci kanonik
            # (idempoten — mirror U-13 di atas).
            _po_seg = np.array(
                [_h_int in _po_map.get((b, r), ())
                 for b, r in zip(_bk_s, _rk_s)],
                dtype=bool,
            )

        # v3.11.7 — SEGME "COM Tinggi (+x)" (user: "coba eksplore terkait
        # COM yang ditambahkan di kolom CEK ... selisih COM di tanggal 7
        # dengan acr > dari selisih median nya nah tambahkan analisa COM
        # Tinggi"): d(t) = COM(t) − ACR(t) per pasangan — COM = pemakaian
        # aktual resto, ACR = pemakaian sistem; d(H) > median d(t)
        # t=1..H−1 (≥3 hari valid, SO tercatat kedua ujung — anti label
        # palsu data sparse v3.9.27) → pemakaian fisik melampaui sistem
        # → pemicu deviasi stok. x = selisih di atas median. Modul
        # com_analisa: matriks H-independen per identitas data + hasil
        # per H — SharedPivotCache ber-key (data, h) menjamin tak basi;
        # kegagalan → segmen kosong (fitur pelengkap ≠ tabel gagal —
        # pola po_keterangan).
        # v3.11.8 — DUA ARAH (user: "enggak hanya com tinggi ya com rendah
        # juga masuk analisa"): d(H) < median → sistem mencatat pemakaian
        # LEBIH BESAR dari fisik → segmen "COM Rendah (−x)" (x = selisih
        # di bawah median; satu pasangan hanya satu arah — strict dua
        # sisi di com_gap_map).
        # v3.11.12 — AMBANG (user: "bisa gak set 50% > atau <"): min_pct
        # dari self.com_ambang (spinbox kartu Filter, dibagi GR & PCS via
        # SharedComAmbang) — gap wajib melampaui ambang% × |median|
        # sebelum pasangan diberi label (0 = semua selisih, perilaku
        # lama; default 50).
        try:
            _com_tmap = com_gap_map(data, int(h),
                                    min_pct=float(self.com_ambang))
        except Exception:  # noqa: BLE001 — segmen analisa ≠ tabel gagal
            _LOG.debug("deviasi: peta COM Tinggi/Rendah gagal dibangun",
                       exc_info=True)
            _com_tmap = {}
        _com_txt = np.full(n, "", dtype=object)
        if _com_tmap:
            # v3.13.0 — KUNCI SATUAN: peta COM kini ber-kunci
            # (barang, resto, satuan-ternormalisasi) — mirror
            # com_analisa._build_matrices ('GR'/'GR '/'gr' satu
            # kelompok; pasangan GR+PCS dianalisa TERPISAH, paritas
            # popup per-satuan & pivot tabel utama).
            _sat_com = (pivot["SATUAN"].astype(str)
                        .str.strip().str.upper().to_numpy())
            for _i, (_b, _r) in enumerate(zip(
                    barang_s.to_numpy(),
                    pivot["NAMA RESTO"].astype(str).to_numpy())):
                _ex = _com_tmap.get((_b, _r, _sat_com[_i]))
                if _ex is not None:
                    _side, _gap = _ex
                    if _side == "tinggi":
                        _com_txt[_i] = (f"{COM_TINGGI_LABEL} "
                                        f"({_fmt_selisih_gap(_gap)})")
                    else:
                        _com_txt[_i] = (f"{COM_RENDAH_LABEL} "
                                        f"({_fmt_selisih_gap(-_gap)})")

        # v3.11.9 — SEGME "Beda dari Resto Lain" (user: "deviasi yang beda
        # dari resto lain (mis. surplus sendiri dan bulanan juga surplus)"):
        # pasangan ini searah DUA-DUANYA — deviasi(H) DAN deviasi bulan lalu
        # sama-sama surplus / sama-sama defisit (dua-duanya non-zero non-NaN)
        # — sementara resto lain utk barang+SATUAN yang sama DIDOMINASI arah
        # BERLAWANAN → perilaku resto ini menyendiri (bukan pola barang
        # lintas-resto — mis. master harga/satuan salah).
        # v3.11.22 — AMBANG RASIO (user meminta ULANG: "deviasi yang beda
        # dari resto lain, misal surplus sendiri dan bulanan juga surplus
        # — tambahkan di kolom cek" — label nyaris TAK PERNAH terlihat):
        # syarat lama "TIDAK ADA satu pun resto lain searah" (_same == 0)
        # terbukti nyaris mustahil di data produksi (probe data asli user
        # probes/v31122: 698 kandidat searah-dua-periode di GR — median 13
        # resto lain searah → HANYA 3 baris kena; PCS 0/690): barang yang
        # sama cenderung seragam arahnya lintas resto (pola barang), resto
        # yang benar-benar menyendiri tetap punya beberapa "teman" arah
        # yang tak relevan → veto total membunuh segmen. SYARAT BARU:
        # resto lain BERLAWANAN ≥ 3× resto lain searah (≥75% pembanding
        # berlawanan) DAN ≥2 berlawanan — subsumsi perilaku lama utk grup
        # kecil (same=0 & opp>=2 tetap kena — grup 3 resto tak berubah).
        # Label menyertakan rasio: "Beda dari Resto Lain (Surplus ·
        # 18/20 resto lain Defisit)" — N = resto lain berlawanan, M =
        # pembanding ber-deviasi-nonzero (resto lain ber-deviasi 0/NaN
        # tetap NETRAL — tak masuk pembilang/penyebut, tak memveto).
        # v3.11.30 — DATA SAAT INI SAJA, TANPA file bulan lalu (user:
        # "deviasi yang beda sendiri misal nilai nya negatif padahal dalam
        # 1 grup nama barang dominan positif — udah bekerja kan? kok
        # seperti nya belum"): syarat dua-periode (searah H & lalu) + gate
        # `if lalu_map` membuat segmen MATI bila file ⚖ tak dimuat — padahal
        # keluhan user murni arah DATA SAAT INI. Kini: grup = NAMA BARANG
        # (v3.11.59: + SATUAN — pembanding se-satuan dgn baris analisa,
        # lihat blok fix v3.11.59 di bawah), kandidat
        # = baris ber-deviasi ≠ 0 (arah lalu TAK lagi disyaratkan), ambang
        # rasio v3.11.22 tetap. Hanya bila len(idxs) ≥ 3 (self + ≥2 resto
        # lain pembanding). Resto lain ber-deviasi 0/NaN dianggap NETRAL
        # (bukan searah, bukan berlawanan — tak memveto).
        # v3.11.59 — FIX "BEDA DARI RESTO LAIN" (P2): grup lama = NAMA
        # BARANG saja atas SEMUA baris pivot shared GR+PCS — baris PCS
        # resto lain (yang bahkan tak tampil di tab GR) ikut jadi
        # pembanding & resto yang sama terhitung 2x (baris GR + PCS)
        # -> label PADAM (bukti: barang X GR R1=+90, R2-R4=-90; PCS
        # R5-R7=+90 -> di tab GR R1 seharusnya 'Surplus - 3/3 resto lain
        # Defisit' tapi same=3 dari PCS R5-R7 mematikan label). Kini
        # (a) SATUAN masuk kunci grup — pembanding WAJIB sama satuan
        # dgn baris yang dianalisa (normalisasi strip+upper, mirror
        # filter tab _prepare_rows: 'GR '/'gr' satu kelompok dgn 'GR';
        # di tab PCS pembanding = baris non-GR bersatuan sama), dan
        # (b) resto dihitung UNIK — resto sama dgn baris analisa
        # dikecualikan (identitas resto = _norm_resto_lalu, konvensi
        # join repo); resto lain dgn >1 baris se-satuan (duplikat raw
        # 'GR' vs 'GR ') cukup 1x — baris ber-deviasi-nonzero PERTAMA
        # yang menang (urutan pivot, deterministik); resto ber-deviasi
        # 0/NaN di semua barisnya tetap NETRAL. Ambang rasio v3.11.22
        # & format label TIDAK berubah.
        _br_txt = np.full(n, "", dtype=object)
        _grp_br: dict = {}
        # v3.11.59 — kunci grup (barang, satuan-ternormalisasi) +
        # identitas resto ternormalisasi utk dedup (konvensi join repo).
        _resto_br = (pivot["NAMA RESTO"].astype(str)
                     .map(_norm_resto_lalu).to_numpy())
        _satuan_br = (pivot["SATUAN"].astype(str).str.strip()
                      .str.upper().to_numpy())
        for _i, _b in enumerate(barang_s.to_numpy()):
            _grp_br.setdefault((str(_b), _satuan_br[_i]), []).append(_i)
        for _idxs in _grp_br.values():
            if len(_idxs) < 3:
                continue
            for _i in _idxs:
                _d0 = float(deviasi[_i])
                if _d0 == 0.0:
                    continue
                _r0 = _resto_br[_i]
                _same = 0
                _opp = 0
                _seen_br: set = set()
                for _j in _idxs:
                    if _j == _i:
                        continue
                    _rj = _resto_br[_j]
                    if _rj == _r0:
                        continue   # resto sama dgn baris analisa
                    _dj = float(deviasi[_j])
                    if _dj == 0.0:
                        continue   # NETRAL — tak masuk pembilang/penyebut
                    if _rj in _seen_br:
                        continue   # resto ini sudah menyumbang 1x
                    _seen_br.add(_rj)
                    if (_dj > 0.0) == (_d0 > 0.0):
                        _same += 1
                    else:
                        _opp += 1
                # v3.11.22 — ambang RASIO pengganti veto-total:
                # berlawanan ≥ 3× searah (≥75% pembanding) & ≥2
                # berlawanan (lihat blok komentar v3.11.22 di atas).
                if _opp >= 3 * _same and _opp >= 2:
                    _side = "Surplus" if _d0 > 0.0 else "Defisit"
                    _oside = "Defisit" if _d0 > 0.0 else "Surplus"
                    _br_txt[_i] = (
                        f"Beda dari Resto Lain ({_side} \u00b7 "
                        f"{_opp}/{_opp + _same} resto lain {_oside})")

        if any(ana) or _po_seg.any() or any(_com_txt) or any(_br_txt) \
                or cond_shift.any():
            cek = np.array(
                [" \u00b7 ".join(p for p in (c, sh,
                                             POTENSI_PO_LABEL if po else "",
                                             ct, br, a) if p)
                 for c, sh, po, ct, br, a in zip(cek, _sh_txt, _po_seg,
                                                 _com_txt, _br_txt, ana)],
                dtype=object)

        result = pd.DataFrame({
            "Resto": pivot["NAMA RESTO"].astype(str).to_numpy(),
            "Nama Barang": barang_s.to_numpy(),
            "Satuan": pivot["SATUAN"].astype(str).to_numpy(),
            "AKTIF/NON": aktif_s.to_numpy(),
            "KATEGORI": kategori_s.to_numpy(),   # v3.9.13
            "SO_H-2": so_m2,
            "SO_H-1": so_m1,
            "In_H-1": in_m1,
            "SO_H": so_h,
            "In_H": in_h,
            "Out_H": out_h,
            "BK_H": bk_h,
            "SO_H+1": so_p1,
            "In_H+1": in_p1,
            "SO_H+2": so_p2,
            "Sistem": sistem,
            "Deviasi": deviasi,
            "_ABS": np.abs(deviasi),
            # v3.20.1 — Rank per grup Nama Barang (kelas satuan tab) by
            # |Deviasi| desc method='min'; deviasi 0 → NaN ('-').
            "Rank": rank,
            "CEK": cek,
            # v3.9.6 — kategori Deviasi:
            "Max Deviasi": np.abs(deviasi),   # di-update per-barang di bawah
            "ACR": acr,
            "Total ACR": total_acr,
            "Dev to BOM%": dev_to_bom,
            "Dev. Bulan Lalu": dev_lalu,   # v3.9.53 — NaN = tanpa file/pasangan
        })
        # v3.9.53 — label sumber Dev. Bulan Lalu ("WEEK n · <bulan>") menempel
        # di frame pivot: view cache-HIT (PCS membaca frame yang SAMA via
        # SharedPivotCache) → label konsisten antar tab; dibaca _prepare_rows
        # utk status (None = tanpa file → petunjuk muat file tab 📋 ⚖).
        result.attrs["dev_lalu_label"] = lalu_label
        # v3.13.0 — POTENSI PO verifiability: detail IN kosong/tak
        # lengkap → peta potensi kosong (bukan berarti "tidak ada
        # potensi") — _prepare_rows menyatakan di status footer
        # (pembeda "bukan potensi" vs "tak bisa diverifikasi").
        result.attrs["po_verifiable"] = potensi_po_verifiable(
            self.in_detail)

        # v3.9.34 — kolom Nominal = Harga 41.09 (dinormalkan ke satuan
        # pasangan) × Deviasi (helper bersama nominal_common; None → NaN
        # bila barang tak ada di 41.09 / harga None / satuan tak
        # ter-cover rasio → tampil '-'). Cache (barang, satuan) → harga
        # = TUPLE (peta, dict) — PEMBACA memvalidasi identitas `is`
        # (v3.9.34a RACE FIX, mirror komparasi: worker in-flight dgn peta
        # lama boleh menulis — tuple ber-peta-lama otomatis dibuang saat
        # dibaca → rebuild dari peta aktif; load_data reset tetap jalan).
        # Out_H/BK_H TETAP dihitung di result (rumus internal Stok
        # Seharusnya & CEK) — hanya kolom TAMPILAN yang dihapus.
        _c34 = self._harga_pair_cache
        if _c34 is not None and _c34[0] is self.harga_map:
            _cache: dict = _c34[1]
        else:
            _cache = {}
            # v3.9.38 — pasangan Deviasi PERSIS 0 TAK PERLU CARI HARGA
            # (user: "Kuantiti Deviasi 0 takperlu cari harga. Cek juga
            # keseluruhan terkait ini"): lookup dilewati utk baris qty-0
            # (cache tetap dibangun utk pasangan ≠ 0 — pasangan lain
            # resto lain boleh memakai kunci sama).
            _devn34 = pd.to_numeric(result["Deviasi"], errors="coerce")
            for _b, _s, _d in zip(result["Nama Barang"].astype(str),
                                  result["Satuan"].astype(str), _devn34):
                if (_b, _s) in _cache:
                    continue
                if pd.notna(_d) and float(_d) == 0.0:
                    continue          # qty dev 0 → tak perlu harga
                _cache[(_b, _s)] = lookup_harga_pair(
                    self.harga_map, self.konversi_map, _b, _s)[0]
            self._harga_pair_cache = (self.harga_map, _cache)
        _hpn = [_cache.get((str(_b), str(_s)))
                for _b, _s in zip(result["Nama Barang"],
                                  result["Satuan"])]
        # v3.9.38 — Deviasi 0 → Nominal 0.0 TANPA harga (mirror
        # nominal_common; tampil '-' identik NaN — perubahan semantik:
        # bukan 'tanpa harga').
        result["Nominal"] = pd.Series(
            [0.0 if (pd.notna(_d) and float(_d) == 0.0)
             else (np.nan if _h is None else float(_h) * float(_d))
             for _h, _d in zip(_hpn, pd.to_numeric(
                 result["Deviasi"], errors="coerce"))],
            dtype="float64")

        if result.empty:
            return result

        # v3.9.51 — Rank lama (per-BARIS dalam kelompok barang — 1..k per
        # resto) DIHAPUS dari pivot: kini RANK PER BARANG (Σ|Deviasi|
        # kelompok) dihitung di _prepare_rows atas frame TERFILTER (benar
        # per tab GR/PCS + renumber mengikuti filter aktif) dan tampil
        # MERGE-VERTIKAL per kelompok (pola tab 🛒 Rincian PO).
        # Max Deviasi = max |Deviasi| per barang (semua resto — terverifikasi
        # dari sheet DEVIASI GR file asli: kolom == groupby-max ABS Deviasi)
        result["Max Deviasi"] = result.groupby("Nama Barang")["_ABS"] \
            .transform("max")

        result = result.drop(columns=["_ABS"])
        return result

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

    def _prepare_rows(self, st: dict) -> dict:
        """Pure pandas: filter cached pivot + sort → items tree (thread-safe)."""
        pivot_df = self._cached_pivot
        if pivot_df is None or pivot_df.empty:
            return {"items": [], "kpi": (0, 0.0, 0),
                    "status": "Tidak ada data."}

        # Filter by Satuan mode
        # v3.11.10 — FIX (audit 3-a) bug #7: strip+upper (mirror
        # _filtered_pivot) — 'GR ' trailing-space masuk tab GR
        # (probe p16; README v3.9.42: 57 nilai 'GR ' di data user).
        _sat_u = pivot_df["Satuan"].astype(str).str.strip().str.upper()
        if self.satuan_mode == "GR":
            filtered = pivot_df[_sat_u == "GR"]
        else:
            filtered = pivot_df[_sat_u != "GR"]
        # v3.9.72 — FIX 5 (audit UX 2-b): total baris TAB (pra filter
        # KATEGORI/AKTIF/⧩) — utk status "n dari N baris" (parity dgn
        # pivot "terfilter X/Y" — user tahu filter aktif menyaring
        # sebagian data, bukan data memang cuma segitu).
        _total_tab_rows = len(filtered)

        # v3.9.13: filter KATEGORI POST-PIVOT (SharedPivotCache tetap dihitung
        # 1× utk GR+PCS — permintaan user: "tambah filter kategori di tab
        # deviasi pcs dan gr"). KATEGORI per-barang (1:1) → filter ini
        # barang-granular.
        # v3.9.45 — passthrough HANYA seleksi default 'Deviasi' (kelas
        # 100383 tetap tampil by default); seleksi eksplisit lain STRICT
        # (fix "ganti kategori tidak terjadi apa apa" — 90% baris '-'
        # membuat passthrough universal v3.9.44 = filter no-op);
        # KATEGORI_BLANK_LABEL = khusus baris tanpa kategori master.
        _nblank_hidden = 0   # v3.9.53 — transparansi barang blank tersembunyi
        if st.get("kategori") and "KATEGORI" in filtered.columns:
            if st["kategori"] == KATEGORI_BLANK_LABEL:
                filtered = filtered[
                    kategori_blank_mask(filtered["KATEGORI"])]
                if filtered.empty:
                    # v3.9.46 — pesan KOSONG yang jujur (bukan generik):
                    # entry SELALU ada sekarang — bila 0 baris, bilang
                    # KENAPA (semua baris tampil di tab ini sudah
                    # berkategori master) supaya tak dicurigai bug.
                    return {"items": [], "kpi": (0, 0.0, 0),
                            "status": (
                                "0 baris tanpa kategori master — semua "
                                "barang yang tampil di tab "
                                f"{self.satuan_mode} ini sudah punya "
                                "kategori '21. DBS Kategori'.")}
            elif kategori_filter_mask(filtered["KATEGORI"],
                                      st["kategori"]) is not None:
                # v3.9.49 — entri GABUNGAN default (kategori Rekap Mentah).
                # v3.9.53 — kini STRICT: HANYA nilai kategori yang cocok
                # (user: "kok ada nama barang yang bukan kategori COM
                # Deviasi + Packaging Deviasi misal BASKOM STAINLESS 18
                # CM, BASKOM STAINLESS UK 26 CM dll coba cek apa ini
                # bug?" — passthrough blank v3.9.45 (a) membuat barang
                # TANPA kategori (BASKOM dll.) ikut tampil di seleksi
                # default. Proteksi kelas 100383 kini dipenuhi KATEGORI
                # REKAP v3.9.49 (barang ber-deviasi ber-kategori rekap
                # tetap tampil, mis. BUMBU PASTA KUAH (V.20)); kelas
                # TANPA kategori = entry '(Tanpa Kategori)' + jumlah
                # tersembunyi dinyatakan di status — tidak lenyap senyap).
                _mmask = kategori_filter_mask(
                    filtered["KATEGORI"], st["kategori"])
                _nblank_hidden = int((~_mmask & kategori_blank_mask(
                    filtered["KATEGORI"])).sum())
                filtered = filtered[_mmask]
            elif kategori_passthrough(st["kategori"]):
                _blank = kategori_blank_mask(filtered["KATEGORI"])
                filtered = filtered[
                    (filtered["KATEGORI"].astype(str)
                     == str(st["kategori"]))
                    | _blank]
            else:
                filtered = filtered[
                    filtered["KATEGORI"].astype(str)
                    == str(st["kategori"])]
            if filtered.empty:
                return {"items": [], "kpi": (0, 0.0, 0),
                        "status": "Tidak ada baris untuk kategori ini."}

        # v3.9.49 — filter AKTIF/NON (user: "kolom Aktif dan non aktif
        # pindah ke bagian filter dekat kategori aja" — pindahan kolom
        # tabel). Nilai pivot dinormalisasi (strip+upper) saat compute —
        # kecocokan identik CEK 'Kosong (AKTIF)'/'Non Aktif (Masih
        # Stok)'; '(Kosong)' = barang
        # tanpa status master (kelas 100383 — pola blank kategori).
        if st.get("aktif") and "AKTIF/NON" in filtered.columns:
            if st["aktif"] == "(Kosong)":
                filtered = filtered[
                    kategori_blank_mask(filtered["AKTIF/NON"])]
            else:
                _a = filtered["AKTIF/NON"].astype(str).str.strip().str.upper()
                filtered = filtered[_a == str(st["aktif"]).strip().upper()]
            if filtered.empty:
                return {"items": [], "kpi": (0, 0.0, 0),
                        "status": ("Tidak ada baris untuk status "
                                    f"AKTIF/NON '{st['aktif']}'.")}

        # v3.19.1 — FILTER HELPER CEK MULTI-PILIH (user: "Buat filter
        # seperti Akfit/non yaa jadi nama filter nya CEK dan isi nya
        # ringkasan aja ... jadi gak perlu sebut angka nya" + "oiya
        # filter helper CEK bisa multi filter ya"): baris ditampilkan
        # bila SALAH SATU segmen teks CEK ber-prefiks SALAH SATU label
        # tercentang (match-ANY) — segmen = potongan teks ber-pisah ' · '
        # (label utama maupun segmen analisa COM/PO/Bedaresto/lalu-kini);
        # 'COM Tinggi (+25)' cocok 'COM Tinggi'; 'Turun Drastis (SO
        # Tidak Diinput)' ikut label lebar 'Turun Drastis'; detail
        # 'Level ×N tgl X' segmen SHIFT tidak pernah cocok label
        # (angkanya justru yang tak disyaratkan — user). '(tanpa CEK)'
        # menampung baris tanpa label.
        if st.get("cek"):
            _labs = {str(x).strip() for x in st["cek"]}
            _hit_labs = {l.lower() for l in _labs if l != TANPA_CEK}
            _tanpa = TANPA_CEK in _labs
            filtered = filtered[filtered["CEK"].astype(str).map(
                lambda t: any(_cek_label_hit(t, _l) for _l in _hit_labs)
                or (_tanpa and (not str(t).strip()
                                or str(t).strip() == "-")))]
            if filtered.empty:
                return {"items": [], "kpi": (0, 0.0, 0),
                        "status": ("Tidak ada baris ber-label CEK "
                                    f"{sorted(_labs)} di tab "
                                    f"{self.satuan_mode} ini.")}

        # v3.5: filter header ⧩ — kecocokan nilai TERFORMAT (identik dgn
        # yang tampil di tabel; menggantikan RESTO/Nama Barang combo)
        # v3.12.1 — FIX filter: seleksi popup ber-LABEL tampilan ('␣' /
        # '(Kosong)') — cocokkan mentah ATAU label (pola v3.11.10 clone).
        for col, sel in st["col_sel"].items():
            if col in filtered.columns:
                fmt = self._format_col_series(col, filtered[col])
                filtered = filtered[filter_disp_mask(fmt, sel)]

        if filtered.empty:
            # v3.9.68 — TRI-STATE (audit eksternal T1): bila penyebab 0
            # baris adalah seleksi ⧩ KOSONG (filter aktif — bisa terjadi
            # lintas sesi via restore), katakan EXPLISIT + cara keluar.
            _hint = zero_row_filter_message(st["col_sel"])
            _generic = (f"Tidak ada data "
                        f"{'GR' if self.satuan_mode == 'GR' else 'PCS'} "
                        f"setelah filter.")
            return {"items": [], "kpi": (0, 0.0, 0),
                    "status": _hint or _generic}

        filtered = (
            filtered
            .assign(_abs_dev=filtered["Deviasi"].abs())
            .sort_values(["Nama Barang", "_abs_dev"], ascending=[True, False])
            .drop(columns=["_abs_dev"])
        )

        # v3.9.51 — pivot basi tanpa kolom baru (teoretis — cache direset
        # load_data): guard supaya _prepare_rows tetap jalan.
        if "Dev. Bulan Lalu" not in filtered.columns:
            filtered = filtered.assign(**{"Dev. Bulan Lalu": np.nan})

        col_ids = [c[0] for c in self.COLUMNS]
        n = len(filtered)
        total_dev = float(filtered["Deviasi"].abs().sum())
        cek_series = filtered["CEK"].astype(str).str.strip()
        # v3.9.51 — hitung baris ber-LABEL ANOMALI CHECK saja (label
        # kanonik _CEK_CHECK_LABELS): baris yang teks CEK-nya HANYA
        # segmen analisa lalu-kini ('Berubah Arah' / 'Penurunan
        # Qty -25,0%' / dst) bukan
        # anomali check — jangan menggelembungkan angka 'CEK n' footer.
        _cek_primary61 = cek_series.str.split(" \u00b7 ").str[0]
        cek_count = int(_cek_primary61.isin(self._CEK_CHECK_LABELS).sum())
        # v3.9.61 — SEKAT WARNA KELOMPOK dihapus (urutan render tetap di-
        # sort by (Nama Barang, |Dev| desc) → kelompok barang KONTIGU).
        # v3.11.32 — ZEBRA PER-GRUP DIKEMBALIKAN (user: 'penanda visual oh
        # ini sudah grup barang lain'): pita latar evenrow/oddrow dipasang
        # DINAMIS per-kelompok di _apply_group_zebra (bukan dibakar di
        # payload — ikut urutan sort aktif); mesin band lama (grp0/grp1
        # baked di items) TETAP dihapus.
        items = []
        fp_map = {}
        row_snaps = {}
        neg_cells = []    # v3.9.2 — per-cell minus (kolom Deviasi)
        zero_cells = []   # v3.9.2 — per-cell deviasi == 0
        hl_cells = []     # v3.9.18 — highlight kolom Deviasi & SO_H
        # v3.11.30 — sel CEK COM Tinggi/Rendah (warna — user).
        com_tinggi_cells = []
        com_rendah_cells = []
        # v3.11.40 — sel Resto resto khusus (MLGPAR/BDGSEK — user).
        resto_khusus_cells = []
        store = self.store
        asal = f"DEVIASI {self.satuan_mode}"
        # FIX 6d1-01 — index entri store lama (kunci fp era volatil 'cek'):
        # {identitas-stabil → kunci aktual}. Baris tetap ☑ meski label
        # CEK-nya berubah pasca-entri (ambang ACR to BOM / file lalu);
        # uncheck menghapus entri lama tsb via _followup_keys_for.
        legacy_fp = self._legacy_fp_index()
        # v3.12.3 — index PASANGAN (sekali per render — pola legacy_fp):
        # baris ber-pasangan sama dgn entri IMPOR / era nilai-tergeser
        # tetap ☑ (fp beda asal/satuan/h — user: "ada keterangan ... sudah
        # masuk follow up gak? buat aja kecentang ya").
        pair_idx = self._pair_key_index() if store is not None else {}
        # v3.3.1 FIX "Saldo SO kosong semua": vektorisasi v3.2 lupa memasukkan
        # kolom matrix selain SO_H/Sistem/Deviasi ke cols_np → semua kolom
        # SO_H-2 … SO_H+2, In, Out, BK jatuh ke `else 0` → selalu tampil "-".
        # Kini SEMUA kolom numerik diekstrak (identik perilaku v3.1 row.get).
        # v3.9.34 — Out_H/BK_H keluar tampilan (tetap dipakai rumus
        # internal); Nominal masuk jalur numerik (NaN tanpa harga → 0
        # → tampil '-'). v3.20.1 — Rank MASUK (kolom tabel pengganti
        # SO_H+2); SO_H+2 TETAP diekstrak walau keluar tampilan —
        # snapshot so_p2 (follow-up format file sample) membacanya.
        cols_np = {c: filtered[c].to_numpy() for c in
                   ("Resto", "Nama Barang", "Satuan",
                    "AKTIF/NON", "CEK")}   # v3.9.29 — KATEGORI keluar tampilan
        for c in ("SO_H-2", "SO_H-1", "In_H-1", "SO_H", "In_H",
                  "SO_H+1", "In_H+1", "SO_H+2", "Rank",
                  "Sistem", "Deviasi", "Nominal",
                  "Dev to BOM%"):
            cols_np[c] = pd.to_numeric(
                filtered[c], errors="coerce").fillna(0).to_numpy(
                dtype="float64")
        # v3.9.51 — Dev. Bulan Lalu: NaN DIPERTAHANKAN (format khusus
        # _fmt_dev_lalu — '-' = tanpa rekap lalu vs '0' = ada, bernilai 0;
        # fillna(0) akan menyamarkan keduanya).
        cols_np["Dev. Bulan Lalu"] = pd.to_numeric(
            filtered["Dev. Bulan Lalu"], errors="coerce").to_numpy(
            dtype="float64")
        # v3.11.30 — RANK DIHAPUS TOTAL dari kolom CEK (user: "hapus aja
        # rank dari kolom cek di tab deviasi gr dan deviasi pcs"): sel
        # CEK = label PER-BARIS murni (label anomali + segmen analisa,
        # raw _cek_disp). RAW: _cek_map (teks display utuh) + snapshot
        # (label utama utk follow-up). Era prefiks "Rank N · "
        # (v3.11.27-29) ditutup.
        # v3.20.0 — MODE TAMPILAN CEK: _cek_disp kini bisa RINGKAS
        # (label utama + badge '+n' — lihat _cek_display_text) sesuai
        # self.cek_ringkas; teks MENTAH utuh tetap disimpan utuh di
        # _cek_map (tooltip/sort/parser ▲▼/test) — display saja yang
        # dipadatkan.
        _cek_raw = [self._fmt_num(cols_np["CEK"][i]) for i in range(n)]
        _cek_disp = [self._cek_display_text(t) for t in _cek_raw]
        cek_map = {}    # v3.11.15 — teks CEK MENTAH per iid
        cek_disp_map = {}   # v3.20.0 — teks CEK DISPLAY per iid
        for i in range(n):
            barang = str(cols_np["Nama Barang"][i])
            resto = str(cols_np["Resto"][i])
            values = [""] * len(col_ids)  # ✓ diisi di bawah
            for j, col_id in enumerate(col_ids):
                if col_id == "✓":
                    continue
                val = cols_np[col_id][i] if col_id in cols_np else 0
                # v3.11.27 — cabang "Rank" DIHAPUS bersama kolomnya
                # (peringkat pindah ke segmen pertama teks CEK — lihat
                # blok elif col_id == "CEK" di bawah).
                if col_id == "Nama Barang":
                    # v3.11.19 — OPSI A "PARITAS EXCEL USER": nama
                    # barang DIULANG di SETIAP baris (file kerja user =
                    # 0 merged cell — nama selalu tampak; keluhan
                    # "hanya 1 nama per grup" berulang 3× sejak v3.9.55
                    # tuntas permanen). v3.11.27 — tabel datar total;
                    # nilai mentah identik tetap di snapshot utk
                    # double-click/follow-up/sort/filter.
                    values[j] = barang
                elif col_id == "CEK":
                    # v3.11.30 — TANPA prefiks Rank (dihapus total —
                    # user): PER-BARIS datar — label anomali baris ini +
                    # segmen analisa (raw _cek_disp, termasuk "Beda dari
                    # Resto Lain (…)" v3.11.22). snap['cek'] (follow-up)
                    # TETAP label utama RAW — tak tersentuh.
                    values[j] = _cek_disp[i]
                elif col_id == "Dev. Bulan Lalu":
                    values[j] = self._fmt_dev_lalu(val)
                elif col_id == "Dev to BOM%":
                    values[j] = self._fmt_pct(val)
                elif col_id == "Nominal":
                    # v3.9.51 — Currency Rp (user: "Semua data nominal
                    # diberi format Currency Rp") — NaN/0 tetap '-'.
                    values[j] = fmt_rp_cell(val)
                else:
                    values[j] = self._fmt_num(val)

            # v3.2: fingerprint + snapshot (raw, tanpa format tampilan)
            # v3.9.6: snapshot diperluas — kolom tanggal SO (H-2..H+2) +
            # Loss Surplus to BOM (= Dev to BOM%) utk format Follow Up
            # "seperti file sample" (sheet Follow UP file asli user).
            snap = {
                "asal": asal,
                "resto": resto,
                "barang": barang,
                "satuan": str(cols_np["Satuan"][i]),
                "aktif": str(cols_np["AKTIF/NON"][i]),
                "h": st["tanggal_h"],
                "so": float(cols_np["SO_H"][i]),
                "sistem": float(cols_np["Sistem"][i]),
                "deviasi": float(cols_np["Deviasi"][i]),
                "cek": (str(cols_np["CEK"][i]).split(" \u00b7 ")[0]),
                "so_m2": float(cols_np["SO_H-2"][i]),
                "so_m1": float(cols_np["SO_H-1"][i]),
                "so_p1": float(cols_np["SO_H+1"][i]),
                "so_p2": float(cols_np["SO_H+2"][i]),
                "loss_bom": float(cols_np["Dev to BOM%"][i]),
            }
            # FIX 6d1-01 — fp STABIL (bagian 'cek' volatil dinetralkan —
            # lihat _fp_stable): centang bertahan saat label CEK berubah;
            # entri lama dicocokkan lewat identitas-stabil (legacy_fp).
            # v3.12.3 — ☑ level PASANGAN: entri IMPOR (asal IMPORT,
            # satuan '') / entri era nilai-tergeser tetap menandai baris
            # pasangan sama (pencocokan fp mentah saja akan menyembunyikan
            # ☑ — baris hasil impor v3.12.2 tampak belum dipantau).
            fp = self._fp_stable(snap)
            checked = store is not None and (
                store.has(fp) or fp in legacy_fp
                or bool(self._pair_matched_keys(snap, pair_idx)))
            values[0] = CHECK_ON if checked else CHECK_OFF
            fp_map[f"row_{i}"] = fp
            row_snaps[f"row_{i}"] = snap
            # v3.11.15 — teks CEK utuh per iid (sumber sort kolom CEK,
            # auto-fit, filter clone ⛶, tombol analisa ▲▼).
            # v3.20.0 — MENTAH utuh (mode Ringkas tak memengaruhi);
            # teks display ringkas hidup di cek_disp_map.
            cek_map[f"row_{i}"] = _cek_raw[i]
            cek_disp_map[f"row_{i}"] = _cek_disp[i]

            tags = []
            deviasi = cols_np["Deviasi"][i]
            if pd.notna(deviasi):
                # v3.9.2: minus merah PER CELL (kolom Deviasi saja) —
                # sebelumnya SATU nilai minus membuat SELURUH BARIS merah.
                # Fallback Tk 8: perilaku lama (tag per baris).
                if deviasi < 0:
                    if self._cell_tags:
                        neg_cells.append((f"row_{i}", "Deviasi"))
                    else:
                        tags.append("negative")
                elif deviasi == 0:
                    if self._cell_tags:
                        zero_cells.append((f"row_{i}", "Deviasi"))
                    else:
                        tags.append("zero_dev")
            # v3.9.34 — mirror pola Deviasi utk kolom Nominal: minus
            # merah PER CELL (NaN tanpa harga di-skip; fallback Tk 8 =
            # tag baris 'negative' — persis jalur Deviasi).
            nominal = cols_np["Nominal"][i] if "Nominal" in cols_np \
                else None
            if pd.notna(nominal) and nominal < 0:
                if self._cell_tags:
                    neg_cells.append((f"row_{i}", "Nominal"))
                else:
                    tags.append("negative")
            # v3.9.6: kolom kategori Deviasi — minus merah PER CELL juga di
            # "Dev to BOM%" & "Stok Seharusnya" (ACR/Total ACR/Max Deviasi
            # non-negatif by construction).
            if self._cell_tags:
                if cols_np["Dev to BOM%"][i] < 0:
                    neg_cells.append((f"row_{i}", "Dev to BOM%"))
                # v3.9.51 — Stok Seharusnya keluar tampilan; minus merah
                # kini ke kolom penggantinya (Dev. Bulan Lalu bisa negatif).
                _dl = cols_np["Dev. Bulan Lalu"][i]
                if not (isinstance(_dl, float) and np.isnan(_dl)) \
                        and _dl < 0:
                    neg_cells.append((f"row_{i}", "Dev. Bulan Lalu"))
            # v3.9.18 — highlight latar lembut kolom Deviasi & SO_H
            # (permintaan user: "highlight kolom deviasi dan kolom SO H")
            # utk SEMUA baris; dikumpulkan utk tag cell (Tk 9 — terukur
            # probe: bg cell-tag menang atas bg evenrow/oddrow; fallback
            # Tk 8 tanpa tint kolom).
            if self._cell_tags:
                for hl_col in self.HIGHLIGHT_COLS:
                    hl_cells.append((f"row_{i}", hl_col))
            # v3.9.51 — kecocokan tag warna pada LABEL UTAMA teks CEK
            # (segmen analisa lalu→kini setelah ' · ' tak memengaruhi
            # warna — label anomali check tetap pewarna).
            cek_val = cek_series.iloc[i].split(" \u00b7 ")[0]
            if cek_val == "Promix 04":           # v3.9.19 — kondisi ke-0
                tags.append("cek_promix")
            elif cek_val == "RI Balancing":      # v3.9.23 (poin 6) — ke-1
                tags.append("cek_ri_bal")
            elif cek_val == "Tanpa Sistem":      # v3.20.0 — ke-2
                tags.append("cek_tanpa_sistem")
            elif cek_val == "Kosong (AKTIF)":    # v3.13.0 — pecahan lama
                tags.append("cek_kosong")
            elif cek_val == "Non Aktif (Masih Stok)":    # v3.13.0 — idem
                tags.append("cek_nonaktif")
            elif cek_val == "Beda Tanggal":
                tags.append("cek_tanggal")
            elif cek_val == "Hitung Manual":
                tags.append("cek_manual")
            elif cek_val == "Hilang dari Pencatatan":   # v3.11.7
                tags.append("cek_hilang")
            elif cek_val == "Turun Drastis":
                tags.append("cek_drastis")
            elif cek_val == "Turun Drastis (SO Tidak Diinput)":  # v3.13.0
                tags.append("cek_drastis_norec")
            elif cek_val == "Naik Drastis":               # v3.11.7
                tags.append("cek_naik")
            elif cek_val == "Shift Deviasi":               # v3.18.1
                tags.append("cek_shift")
            elif cek_val == "ACR to BOM":
                tags.append("cek_acr")
            elif cek_val == "BOM 0":                     # v3.11.9
                tags.append("cek_bom0")
            # v3.11.30 — WARNA COM TINGGI/RENDAH (user: "kasih warna com
            # tinggi atau com rendah"): sel CEK baris ber-segmen COM
            # diwarnai via tag CELL (Tk 9 — menang atas tag baris utk sel
            # itu saja; baris lain tetap warna label utamanya). Fallback
            # Tk 8 (tanpa tag cell): tag BARIS hanya bila TANPA label
            # utama (label utama tetap prioritas pewarna baris).
            _cek_full30 = str(cek_series.iloc[i])
            if COM_TINGGI_LABEL in _cek_full30:
                if self._cell_tags:
                    com_tinggi_cells.append((f"row_{i}", "CEK"))
                elif not tags:
                    tags.append("cek_com_tinggi")
            elif COM_RENDAH_LABEL in _cek_full30:
                if self._cell_tags:
                    com_rendah_cells.append((f"row_{i}", "CEK"))
                elif not tags:
                    tags.append("cek_com_rendah")
            # v3.9.61 — tanpa tag band kelompok (sekat warna dihapus —
            # user: "hilangkan warna untuk sekat visual tiap grup nama
            # barang"); tag tersisa hanya pewarnaan afektif (minus/nol/
            # label CEK).
            # v3.11.40 — RESTO KHUSUS (user): sel Resto resto yg di-map
            # khusus (MLGPAR/BDGSEK) diwarnai via tag CELL (Tk 9 — bg
            # amber menang atas zebra utk sel Resto itu saja). Match
            # case-insensitive + strip (drift whitespace/case data tetap
            # tertangkap). Fallback Tk 8: tag baris tak dipakai (penanda
            # via cell saja — konsisten dgn com_*/hl_* cell).
            if resto.strip().upper() in RESTO_KHUSUS:
                resto_khusus_cells.append((f"row_{i}", "Resto"))

            items.append(("", f"row_{i}", {"values": values,
                                            "tags": tuple(tags)}))

        status = (
            f"{n} dari {_total_tab_rows} baris {self.satuan_mode} · "
            f"Total |Deviasi| "
            f"{self._fmt_num(total_dev)} · CEK {cek_count} · "
            f"H={st['tanggal_h']}")
        # v3.9.45 — transparansi passthrough: seleksi default Deviasi
        # meng-include baris tanpa kategori master → SEBUT jumlahnya di
        # status (kelas 100383 terlihat, bukan lega; entry
        # '(Tanpa Kategori)' utk melihat khusus kelas itu).
        if st.get("kategori") and kategori_passthrough(st["kategori"]) \
                and "KATEGORI" in filtered.columns:
            _nblank = int(
                kategori_blank_mask(filtered["KATEGORI"]).sum())
            if _nblank:
                status += (f" · {_nblank} tanpa kategori master "
                           f"(pilih '{KATEGORI_BLANK_LABEL}')")
        # v3.9.53 — transparansi seleksi default GABUNGAN kini STRICT:
        # barang tanpa kategori (BASKOM dll.) TERSEMBUNYI → jumlahnya
        # dinyatakan (bukan lenyap senyap — kelas 100383 tetap bisa
        # dibuka lewat entry '(Tanpa Kategori)').
        if _nblank_hidden:
            status += (f" · {_nblank_hidden} baris tanpa kategori "
                       f"tersembunyi (lihat '{KATEGORI_BLANK_LABEL}')")
        # v3.9.55 — F2 DIAGNOSTIK NOMINAL KOSONG (user: "ada deviasi yang
        # tidak ada nominal nya coba cek"): baris ber-Deviasi ≠ 0 tapi
        # Nominal '-' diklasifikasikan penyebabnya — (a) barang TANPA harga
        # di 41.09 (tak ada di sheet / harga NaN) vs (b) satuan rekap tak
        # ter-konversi ke satuan 41.09 (harga ADA — beda satuan, label
        # bintang). Jujur di status footer (bukan '-' misterius).
        _diag_nom = self._diag_nominal_kosong(filtered)
        if _diag_nom:
            _n_miss, _n_noharga, _n_nosat = _diag_nom
            status += (f" · {_n_miss} tanpa nominal "
                       f"({_n_noharga} tanpa harga 41.09 · "
                       f"{_n_nosat} satuan tak terkonversi)")
        # v3.9.53 — asal angka Dev. Bulan Lalu JELIHAT di status: minggu
        # + bulan file deviasi yang dipakai (minggu MENYESUAIKAN H), atau
        # petunjuk memuat file bila belum ada (kolom '-' jujur).
        _lalu_lab = None
        try:
            _lalu_lab = pivot_df.attrs.get("dev_lalu_label")
        except (AttributeError, TypeError, ValueError):
            _lalu_lab = None
        if _lalu_lab:
            status += f" · Dev. Bulan Lalu: file {_lalu_lab}"
        elif "Dev. Bulan Lalu" in filtered.columns \
                and int(pd.isna(filtered["Dev. Bulan Lalu"]).sum()) > 0:
            status += (" · Dev. Bulan Lalu: — (muat via tombol 📂 kartu "
                       "DEV BULANAN tab ⚙️ Config)")
        # v3.13.0 — POTENSI PO jujur: detail IN kosong/tak lengkap →
        # segmen "Potensi PO belum dibuat" tak bisa diverifikasi —
        # dinyatakan EKSPLISIT di status (dulu lenyap senyap; user tak
        # bisa membedakan "bukan potensi" vs "fitur mati krn data").
        try:
            _po_verif = pivot_df.attrs.get("po_verifiable", True)
        except (AttributeError, TypeError, ValueError):
            _po_verif = True
        if not _po_verif:
            status += (" · Potensi PO: detail IN kosong — tak bisa "
                       "diverifikasi")
        return {"items": items, "kpi": (n, total_dev, cek_count),
                "status": status, "fp_map": fp_map, "row_snaps": row_snaps,
                "cek_map": cek_map,
                "cek_disp_map": cek_disp_map,
                "neg_cells": neg_cells, "zero_cells": zero_cells,
                "hl_cells": hl_cells,
                "com_tinggi_cells": com_tinggi_cells,
                "com_rendah_cells": com_rendah_cells,
                "resto_khusus_cells": resto_khusus_cells}

    def _diag_nominal_kosong(self, filtered) -> "tuple[int, int, int] | None":
        """v3.9.55 — (n_tanpa_nominal, n_tanpa_harga, n_satuan_tak_konversi)
        utk baris Deviasi ≠ 0 ber-Nominal NaN; None bila tidak ada baris
        seperti itu. Klasifikasi per pasangan (barang, satuan) via
        lookup_harga_pair — label '-' = tanpa harga 41.09; bintang '*' =
        harga ada tapi satuan tak ter-konversi (beda satuan). Hitungan =
        jumlah BARIS (lookup di-dedup per pasangan unik)."""
        try:
            _dev = pd.to_numeric(filtered["Deviasi"], errors="coerce")
            _nom = pd.to_numeric(filtered["Nominal"], errors="coerce")
            _miss = filtered[_dev.notna() & (_dev != 0) & _nom.isna()]
            if _miss.empty:
                return None
            cls: dict = {}
            for _b, _s in zip(_miss["Nama Barang"].astype(str),
                              _miss["Satuan"].astype(str)):
                key = (_b, _s)
                if key in cls:
                    continue
                _h, _lab, _bint = lookup_harga_pair(
                    self.harga_map, self.konversi_map, _b, _s)
                cls[key] = ("nosat" if _bint else "noharga") \
                    if _h is None else "ok"
            n_noharga = sum(1 for _b, _s in
                            zip(_miss["Nama Barang"].astype(str),
                                _miss["Satuan"].astype(str))
                            if cls.get((_b, _s)) == "noharga")
            n_nosat = sum(1 for _b, _s in
                          zip(_miss["Nama Barang"].astype(str),
                              _miss["Satuan"].astype(str))
                          if cls.get((_b, _s)) == "nosat")
            if n_noharga == 0 and n_nosat == 0:
                return None
            return (len(_miss), n_noharga, n_nosat)
        except (KeyError, TypeError, ValueError):
            return None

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
        # v3.11.40 — sel Resto resto khusus (MLGPAR/BDGSEK — user).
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
        # v3.11.40 — RESTO KHUSUS (user): warna sel Resto MLGPAR/BDGSEK.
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

    @staticmethod
    def _parse_num_id(s):
        """v3.9.6: parser sort format Indonesia: '1.234' = 1234,
        '(1.234)' = -1234, '-' = 0, '12,5' = 12.5, '26,97%' = 26.97.
        (Parser default widgets menganggap '1.234' = 1.234 dan '(5,00)%'
        = -500 — salah utk format Indonesia; identik fix komparasi v3.9.3.)
        v3.9.51: prefiks 'Rp ' (fmt_rp_cell — kolom Nominal) dibuang dulu
        ('Rp 1.825' → 1825, '(Rp 1.825)' → -1825)."""
        s = str(s).replace("%", "").replace("—", "").replace("Rp", "") \
            .strip()
        if s in ("-", ""):
            return 0.0
        neg = s.startswith("(") and s.endswith(")")
        if neg:
            s = s[1:-1]
        s = s.replace(".", "").replace(",", ".")
        try:
            v = float(s)
        except ValueError:
            return 0.0
        return -v if neg else v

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

    # v3.9.55 — SORT ANALISA CEK (tombol ▲ Kenaikan / ▼ Penurunan) --------
    _ANALISA_PCT_RE = re.compile(r"([+-])([\d.,]+)%")

    def _sort_analisa(self, mode: str):
        """v3.9.55 — sortir tabel oleh segmen ANALISA lalu→kini di teks
        CEK (user: "tombol buat sort kenaikan atau penurunan tertinggi
        berdasarkan kolom CEK yang compare dengan file deviasi bulan
        lalu").

        mode 'naik'  → 'Peningkatan Qty +p%' teratas (p% terbesar
        dulu; tanpa persen (|lalu|=0) dianggap +∞ — peningkatan tanpa
        dasar pembanding), lalu 'Berubah Arah', lalu sisanya.
        mode 'turun' → 'Penurunan Qty -p%' teratas (penurunan
        terdalam dulu; tanpa persen = -∞), lalu 'Berubah Arah', lalu
        sisanya. Urutan relatif baris sebanding dipertahankan (sort
        Python stabil). Sort ASCENDING dgn kunci majemuk (2-tier, ±pct)
        — tier 2 → grup pertama, pct dibalik tanda sesuai mode supaya
        SATU arah sort menghasilkan urutan benar utk KEDUA mode (dulu
        tuple (tier, pct) + reverse per mode membuat turun terbalik:
        baris TANPA label naik ke atas)."""
        parse = self._analisa_parse(mode)
        # v3.11.16 — kunci sort analisa = label CEK PER-BARIS RAW
        # (_cek_map) — segmen analisa lalu→kini adalah properti BARIS
        # (per resto). v3.11.27 — _cek_map ber-prefiks "Rank N · " —
        # parser analisa tetap bekerja (regex/pencarian label mencari
        # di mana pun dalam teks; prefiks rank tak memengaruhi tier/pct).
        _cmap_sa = self._cek_map

        def _vg_cek_row(iid, _c=_cmap_sa):
            return str(_c.get(str(iid), ""))
        self._sort_by("CEK", reverse=False, parse=parse,
                      value_get=_vg_cek_row)

    def _analisa_parse(self, mode: str):
        """Parser sort utk teks CEK → tuple kunci ASCENDING:
        (2 - tier, ±pct) — tier 2 = baris ber-label analisa arah mode,
        1 = 'Berubah Arah', 0 = lainnya; pct dibalik tanda utk mode
        'naik' (persen terbesar → kunci terkecil = teratas) dan
        dipertahankan bertanda utk 'turun' (penurunan terdalam =
        terkecil = teratas; tanpa persen → -∞). Tuple konsisten (tanpa
        mixed-type) di dlm sort_tree_by_column."""
        naik = mode == "naik"
        naik_txt = self.ANALISA_NAIK_TXT
        turun_txt = self.ANALISA_TURUN_TXT
        arah_txt = self.ANALISA_ARAH_TXT
        rex = self._ANALISA_PCT_RE

        def parse(s):
            t = str(s)
            label_hit = (naik_txt if naik else turun_txt)
            if label_hit in t:
                m = rex.search(t)
                if m:
                    pct = float(m.group(2)
                                .replace(".", "").replace(",", "."))
                    if m.group(1) == "-":
                        pct = -pct
                else:
                    # tanpa persen (|lalu|=0): kunci akhir -∞ di KEDUA mode
                    # (naik membalik tanda → sentinel inf; turun langsung).
                    pct = float("inf") if naik else float("-inf")
                # naik: persen terbesar dulu → balik tanda; turun:
                # penurunan terdalam (paling negatif) dulu → tanda asli.
                return (0, (-pct if naik else pct))
            if arah_txt in t:
                return (1, 0.0)
            return (2, 0.0)
        return parse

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

    # =========================================================================
    # HELPERS (identik versi lama)
    # =========================================================================
    @staticmethod
    def _fmt_num(val) -> str:
        # v3.11.10 — FIX (audit 3-c #22): pd.NA ≡ NaN → "" (guard
        # `isinstance(val, float)` meloloskan pd.NA → float(pd.NA)
        # TypeError → str '<NA>' tampil; probe p01 agent1b).
        if val is None:
            return ""
        try:
            if pd.isna(val):
                return ""
        except (TypeError, ValueError):
            pass
        try:
            v = float(val)
        except (TypeError, ValueError):
            return str(val)
        # v3.16.0 — FIX (audit V3 U-15): nilai nyaris-nol NEGATIF
        # (mis. -0.04) jangan tampil artefak '(0,0)' — kurung menyirat-
        # kan nilai minus nyata padahal magnitudonya di bawah resolusi
        # tampil 1-desimal; clamp display-only (mirror L-1 _fmt_pct).
        if v == 0 or (v < 0 and abs(v) < 0.05):
            return "-"
        # FIX C-03: format angka gaya Indonesia — 1.234.567 / 1.234,5
        # (sebelumnya koma gaya Inggris: 1,234,567 / 1,234.5).
        if v == int(v):
            s = fmt_int_id(v)
        else:
            s = f"{v:,.1f}".replace(",", "\u00a0").replace(".", ",").replace("\u00a0", ".")
        if v < 0:
            return f"({s[1:]})"
        return s

    @staticmethod
    def _fmt_int(val) -> str:
        if val is None or (isinstance(val, float) and pd.isna(val)):
            return ""
        try:
            return str(int(val))
        except (TypeError, ValueError):
            return str(val)

    @staticmethod
    def _fmt_dev_lalu(val) -> str:
        """v3.9.53 — Dev. Bulan Lalu (FILE deviasi ⚖): NaN (tanpa file /
        pasangan tak ada di file) → '-'; 0 → '0' (ADA data bernilai nol
        — dibedakan dari tanpa data); lainnya NILAI ASLI bertanda format
        Indonesia (minus dalam kurung + merah per-cell — plus = surplus
        polos; absolut TIDAK dipakai di tampilan, hanya di hitungan
        analisa CEK)."""
        if val is None or (isinstance(val, float) and pd.isna(val)):
            return "-"
        try:
            v = float(val)
        except (TypeError, ValueError):
            return str(val)
        if v == 0:
            return "0"
        if v == int(v):
            s = fmt_int_id(v)
        else:
            s = f"{v:,.1f}".replace(",", "\u00a0").replace(
                ".", ",").replace("\u00a0", ".")
        return f"({s[1:]})" if v < 0 else s

    @staticmethod
    def _fmt_pct(val) -> str:
        """v3.9.6: ratio (0.2697) → '26,97%' (kolom Dev to BOM%) — format
        identik komparasi/laporan (Indonesia, minus kurung, -0.0 → 0,00%)."""
        if val is None or (isinstance(val, float) and pd.isna(val)):
            return "—"
        try:
            val = float(val)
        except (TypeError, ValueError):
            return str(val)
        # L-1 FIX — nilai nyaris-nol: |persen| di bawah ambang tampil
        # 2-desimal (< 0,005) → 0.0 dulu — minus mungil (mis. deviasi
        # -0,0001 vs ACR besar → persen -0,0001) jangan tampil artefak
        # negatif-nol '(0,00)%'; nilai data TIDAK disentuh (display-only).
        if abs(val * 100.0) < 0.005:
            val = 0.0
        if val == 0:
            return "0,00%"
        s = f"{val * 100:,.2f}".replace(",", "\u00a0").replace(
            ".", ",").replace("\u00a0", ".")
        if val < 0:
            return f"({s[1:]})%"
        return f"{s}%"
