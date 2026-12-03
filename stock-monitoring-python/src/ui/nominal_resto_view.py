"""
nominal_resto_view.py — Tab 🧮 Nominal Deviasi: Σ Nominal per resto
(Harga 41.09 × Qty Deviasi tanggal H) + pembanding bulan lalu.

Anak tab: "Per Resto" (tabel utama) dan "Tanpa Harga" (barang tanpa
harga GLOBAL — semua resto & kategori, tanpa filter kategori utama).
Filter KATEGORI default "Deviasi" (case-insensitive; fallback "Semua").

Kolom: Resto · COM Deviasi · Biaya Packaging (Σ nominal per klas
substring "COM"/"PACKAGING" pada KATEGORI) · Nominal Deviasi (heading
dinamis "(H=n)") · Nominal Deviasi Bulan Lalu (Σ "Nominal Lalu" file
deviasi tab ⚖ per resto; multi-bulan) · Persen Kenaikan/Penurunan (Nominal) =
(H − Lalu) ÷ |Lalu| × 100. Baris TOTAL di ujung; urutan default
|Σ Nominal| MENURUN.

Double-click baris resto → popup rincian per barang (Nama Resto · Nama
Barang · Kuantiti Deviasi · Nominal Deviasi Sekarang · Nominal Deviasi
Bulan Lalu; minggu pembanding TER-COCOK mengikuti H) — jendela besar
responsif + 💾 Export Excel (nilai mentah, baris TOTAL tebal, meta
sumber/H/bulan lalu/minggu pembanding).

TANGGAL H = state bersama (chip read-only + auto-refresh dari tab 📦
Deviasi GR). Minus merah per-cell; format angka Indonesia; filter ⧩ +
sort (TOTAL dipin) + ⛶ + ⤢ + ◱ Kolom + ↔ Auto-Fit + Ctrl+C salin.
"""
import contextlib
import tkinter as tk
from collections.abc import Callable
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

import pandas as pd

# kolom popup rincian per resto (double-click) — v3.9.36 (user: "pop up
# per item dengan kolom: Nama resto, nama barang, Kuantiti deviasi,
# Nominal deviasi Sekarang, Nominal deviasi bulan lalu")
# v3.9.41 — lebar basis DILEBARKAN + kolom DISKALA memenuhi lebar
# jendela (user: "pop up tab nominal deviasi ada bug kurang besar dan
# lebar" — dulu total 660px di jendela 1000px → sisi kanan kosong).
from ..business.nominal_resto_engine import (
    NOHARGA_COL_TO_DF,
    NOHARGA_COLUMNS,
    NominalRestoEngineMixin,  # v3.23.0 — engine murni (DECOUPLING P1)
)

# v3.23.0 — RE-EXPORT jaga-jalur-lama: nama berikut kini hidup di
# src/business (engine murni); pemanggil lama (suite Tk, test,
# modul sejenis) masih mengimpornya via modul ini — dilindungi
from .nominal_common import (
    HARGA_41_KOSONG_LABEL,
    _norm_name_lalu,
    _norm_resto_lalu,
    _norm_sat_lalu,  # K-2/T-4 FIX — kunci satuan join file lalu
    agregasi_nominal_per_resto,
    fmt_nominal_cell,
    fmt_pct_cell,
    fmt_rp_cell,
    hitung_nominal_lalu_multi,
    hitung_persen_kenaikan,
    lalu_fallback_keys,  # K-2/T-4 FALLBACK — drift satuan file↔sekarang
    pasangan_tanpa_harga_global,
)
from .theme import (
    C_ACCENT,
    C_BG,
    C_CARD,
    C_HEADER,
    C_TEXT_MUTED,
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
    LoadingOverlay,
    TableExpander,
    apply_cell_tag,
    apply_col_sel_restore,  # v3.9.66 — filter persisten antar sesi
    attach_clone_filters,
    auto_fit_columns,
    autofit_tree_once,  # v3.9.55 — F8
    col_sel_to_json,  # v3.9.66 — filter persisten antar sesi
    enable_col_resize,
    enable_multi_select,
    filter_disp_mask,  # v3.12.1 — FIX: seleksi ⧩ label-vs-mentah
    fmt_int_id,
    insert_tree_items,
    kategori_blank_mask,  # v3.9.44 — passthrough barang tanpa kategori master
    kategori_filter_mask,  # v3.9.49 — mask seleksi kategori gabungan
    kategori_has_default_values,  # v3.9.49 — entry default hanya bila ada di data
    kategori_passthrough,  # v3.9.45 — passthrough HANYA seleksi default
    open_tree_maximized,
    reset_autofit_once,  # v3.9.55 — F8
    restore_tree_view,  # v3.9.72 — FIX 6: pulihkan scroll+seleksi pasca rebuild
    run_async,
    snapshot_tree_view,  # v3.9.72 — FIX 6: snapshot sebelum delete+re-render
    sort_tree_by_column,
    zero_row_filter_message,  # v3.9.68 — pesan jujur 0-baris (⧩ kosong)
)

COLUMNS = NominalRestoEngineMixin.COLUMNS
POPUP_COLUMNS = [
    ("Nama Resto", 110, "w"),
    ("Nama Barang", 260, "w"),
    ("Kuantiti Deviasi", 120, "e"),
    ("Nominal Deviasi Sekarang", 160, "e"),
    ("Nominal Deviasi Bulan Lalu", 160, "e"),
]




# ---------------------------------------------------------------------------
# v3.9.41 — POPUP BESAR + KOLOM RESPONSIF (user: "pop up tab nominal
# deviasi ada bug kurang besar dan lebar coba cek juga"):
# (1) jendela ±94% × 88% layar (dulu maks 1000×560 — terasa kecil di
#     monitor besar);
# (2) lebar kolom DISKALA memenuhi lebar jendela (proporsional bobot
#     basis; dulu kolom fixed 660px → sisa kanan jendela kosong abu);
# (3) re-scale OTOMATIS saat user me-resize jendela (binding <Configure>,
#     idempoten — selalu hitung ulang dari lebar basis, tanpa drift);
# (4) tombol ⛶ Perbesar (toggle ~layar penuh) + ↔ Muat Lebar (reset).
# ---------------------------------------------------------------------------
def _popup_geometry(win, w_max=2600, h_max=1440,
                    w_frac=0.94, h_frac=0.88) -> "tuple[int, int]":
    """Geometri popup adaptif besar + clamp posisi tengah layar.
    → (w, h) aktual (utk skala kolom awal).
    v3.9.41: batas atas DINAIKKAN (1800×900 — layar besar 1920 kini
    benar-benar 'besar & lebar'; dulu cap 1000×540 + 0.85×0.8 layar →
    terasa kecil; user: "pop up ... kurang besar dan lebar").
    v3.9.42 — audit 61-b P2: cap DINAIKAN lagi (2600×1440) — cap 1800
    membuat popup di monitor >1920 TIDAK proporsional (2560×1440 →
    1800×900 = 70%×62% layar; 4K → 47%). kini proporsional penuh di
    layar ≤2600px."""
    try:
        sw = win.winfo_screenwidth()
        sh = win.winfo_screenheight()
    except tk.TclError:
        return w_max, h_max
    w = min(w_max, max(720, int(sw * w_frac)))
    hgt = min(h_max, max(420, int(sh * h_frac)))
    x = max(0, min(int(sw / 2 - w / 2), sw - w))
    y = max(0, min(int(sh / 2 - hgt / 2), sh - hgt))
    try:
        win.geometry(f"{w}x{hgt}+{x}+{y}")
    except tk.TclError:
        pass
    return w, hgt


def _scale_popup_columns(tree, col_spec, avail_w) -> None:
    """Skala lebar kolom memenuhi avail_w (proporsional bobot basis).

    Idempoten: selalu hitung ulang DARI LEBAR BASIS (bukan lebar
    sekarang) → dipanggil berulang (resize) tidak men-drift. avail_w
    lebih kecil dari total basis → kolom kembali ke basis (scroll-x
    treeview ambil alih)."""
    total = sum(w for _n, w, _a in col_spec)
    if total <= 0:
        return
    extra = max(0, int(avail_w) - total)
    for name, w, _anchor in col_spec:
        new_w = w + int(extra * w / total)
        try:
            tree.column(name, width=new_w)
        except tk.TclError:
            pass


def _bind_popup_rescale(win, tree, col_spec) -> None:
    """Re-scale kolom saat jendela popup di-resize user (<Configure>;
    guard delta >8px supaya tidak churn loop."""
    def _on_cfg(e, _tree=tree, _spec=col_spec, _win=win):
        if e.widget is not _win:
            return
        last = getattr(_win, "_rescale_w", None)
        if last is not None and abs(e.width - last) < 8:
            return
        _win._rescale_w = e.width
        # v3.9.42 — audit 61-b P3: simpan ukuran manual TERAKHIR (bukan
        # saat maks) → ⛶ toggle balik ke ukuran manual terakhir user
        # (dulu geometri tersimpan saat toggle PERTAMA — resize manual
        # setelahnya terlupakan).
        if not getattr(_win, "_is_max", False):
            _win._geom_manual_wh = (e.width, e.height)
        _scale_popup_columns(_tree, _spec, e.width - 36)
    try:
        win.bind("<Configure>", _on_cfg, add="+")
    except tk.TclError:
        pass


def _toggle_popup_max(win, tree, col_spec) -> None:
    """Toggle ⛶ Layar Penuh: ~layar penuh ↔ geometri normal (kolom ikut
    re-scale via binding <Configure>).
    v3.9.59 — FIX 2e-07/2f-13: label kanon ⛶ = 'Layar Penuh' (aksi
    resize jendela sendiri ke ~ukuran layar — bukan clone window).
    v3.9.42 — audit 61-b P3: restore memakai ukuran manual TERAKHIR
    (di-save binding <Configure>) — bukan geometri saat toggle pertama."""
    is_max = getattr(win, "_is_max", False)
    try:
        if not is_max:
            win._geom_normal = win.geometry()
            sw = win.winfo_screenwidth()
            sh = win.winfo_screenheight()
            win.geometry(f"{max(720, sw - 16)}x{max(420, sh - 72)}+8+32")
            win._is_max = True
        else:
            wh = getattr(win, "_geom_manual_wh", None)
            geom = getattr(win, "_geom_normal", None)
            if wh:
                sw = win.winfo_screenwidth()
                sh = win.winfo_screenheight()
                w, h = wh
                x = max(0, min(int(sw / 2 - w / 2), sw - w))
                y = max(0, min(int(sh / 2 - h / 2), sh - h))
                win.geometry(f"{w}x{h}+{x}+{y}")
            elif geom:
                win.geometry(geom)
            win._is_max = False
    except tk.TclError:
        pass


def _popup_head_buttons(head, win, tree, col_spec) -> None:
    """Tombol ⛶ Layar Penuh + ↺ Muat Lebar di head popup (pola tombol
    popup v3.9.32).
    v3.9.59 — FIX 2e-07: '⛶ Perbesar' → '⛶ Layar Penuh' (kata
    'Perbesar' dipakai ⤢ in-place '⤢ Perbesar Tabel' — dua aksi beda
    tak boleh sebutan sama; ⛶ selalu = Layar Penuh)."""
    GhostButton(head, text="⛶ Layar Penuh",
                command=lambda: _toggle_popup_max(win, tree, col_spec)
                ).pack(side="right", padx=(6, 0))
    GhostButton(head, text="↺ Muat Lebar",
                command=lambda: _scale_popup_columns(
                    tree, col_spec, win.winfo_width() - 36)
                ).pack(side="right", padx=(6, 0))


class NominalRestoView(NominalRestoEngineMixin, tk.Frame):
    """Tab 🧮 Nominal Deviasi — Σ (Harga × Qty Deviasi) per resto."""


    # v3.9.63 — klas nominal + persen (parser sort _parse_num_id kini
    # '%'-aware: '+12,5%' → 12.5).
    NUMERIC_COLS = ("COM Deviasi", "Biaya Packaging", "Nominal Deviasi",
                    "Nominal Deviasi Bulan Lalu",
                    "Persen Kenaikan/Penurunan (Nominal)")

    # v3.9.45 — id kolom BASIS (statis) — pembanding utk register kolom
    # dinamis 'Lalu <label>' di _ensure_tree_columns.
    COLUMNS_IDS = tuple(c[0] for c in COLUMNS)

    def __init__(self, parent, go_to_proses: Callable | None = None,
                 h_state=None, lalu_provider: Callable | None = None,
                 saldo_sistem_state=None,
                 rincian_po_df: pd.DataFrame | None = None,
                 go_to_deviasi: Callable | None = None):
        super().__init__(parent, bg=C_BG)
        self.data: pd.DataFrame | None = None
        self.go_to_proses = go_to_proses
        # v3.11.56 — U2: deep-link ke tab 📦 Deviasi GR (context menu
        # klik-kanan baris resto tabel utama + diteruskan ke anak tab
        # Saldo Minus utk menu pasangan).
        self._go_to_deviasi = go_to_deviasi
        self._h_state = h_state
        self.tanggal_h = int(h_state.h) if h_state is not None else 25
        self.harga_map: dict = {}
        self.konversi_map: dict | None = None
        # v3.11.8 — peta saldo sistem 42.17 (folder '6. 42.17') utk
        # konsistensi Qty Deviasi dgn tab 📦/🧩 (SO_H − saldo 42.17 saat
        # pasangan ada di peta — nominal_common.hitung_nominal_pairs).
        self.saldo_sistem_map: dict = {}
        # v3.9.36 — provider FILE DEVIASI (tab ⚖ Komparasi): () → df
        # parse_deviasi_file atau None. App memasang lambda pembaca
        # komparasi_view._file_df (referensi diganti — bukan dimutasi —
        # jadi pembacaan provider selalu segar); file berganti → app
        # memanggil on_lalu_file_changed().
        self._lalu_provider = lalu_provider
        self._lalu_df: pd.DataFrame | None = None   # snapshot popup lalu
        self._lalu_loaded = False      # provider pernah mengembalikan df
        self._lalu_week: str | None = None  # v3.9.41 label minggu lalu
        # v3.9.45 — MULTI-BULAN (user: "tab nominal deviasi support buat
        # multiple file deviasi buat compare dengan beberapa bulan
        # lalu"): [(label_bulan, pairs_df)] SEMUA bulan file deviasi
        # urut terbaru-dulu (index 0 = 'bulan lalu' utama = kolom
        # 'Nominal Deviasi Bulan Lalu' yang sudah ada); bulan ≥2 =
        # kolom dinamis 'Lalu <label>' (self._lalu_extra).
        self._lalu_frames: list = []
        self._lalu_extra: list = []   # [(col_id, label, week)] bulan ≥2
        # v3.11.42 — anak tab 'Saldo Sistem Minus' (saldo_minus_view):
        # mode saldo sistem dibagi dgn tab 📦/🧩 (SharedSaldoSistemMode)
        # + rincian_po_df (3243) utk kolom Nomor PO / Status PO.
        self._saldo_sistem_state = saldo_sistem_state
        # v3.11.59 — FIX (bug 1, HIGH): MODE saldo sistem (pivot/4217)
        # kini dibaca view ini (pola saldo_minus_view:172-174 — dulu
        # hanya state-nya disimpan TANPA pernah membaca mode).
        # hitung_nominal_pairs menerima saldo_sistem_mode: mode "pivot"
        # → TANPA override 42.17 (Qty = 3.DEVIASI) — konsisten kolom
        # Deviasi tab 📦/🧩 (dulu tab 🧮 SELALU override bila peta
        # terisi → dua tab menampilkan deviasi BEDA utk pasangan sama).
        self.saldo_sistem_mode = (saldo_sistem_state.mode
                                  if saldo_sistem_state is not None
                                  else "4217")
        self._rincian_po_df = rincian_po_df
        # v3.9.63 — ANAK TAB 'Tanpa Harga' (global): frame pasangan tanpa
        # harga dari data MENTAH (pasangan_tanpa_harga_global — dihitung
        # di _compute_resto bersama tabel utama) + filter kategori & ⧩
        # anak tab SENDIRI (default 'Semua' = global — tidak terikat
        # filter KATEGORI tab Per Resto).
        self._noharga_df: pd.DataFrame | None = None
        self._nh_neg_cells: list = []   # v3.9.64 — N9: minus merah per-cell anak tab
        self._nh_kategori_sel: str | None = None
        self._nh_col_sel: dict = {
            c[0]: None for c in NOHARGA_COLUMNS}
        self._nh_insert_cancel = None
        # v3.9.36 — filter KATEGORI (pola deviasi_view v3.9.19):
        # None = 'Semua' = tanpa filter; default 'Deviasi'.
        self._kategori_sel: str | None = None
        # v3.9.59 — FIX 2e-03: jumlah baris 3.DEVIASI@H TANPA filter
        # kategori (dihitung _compute_resto; dipakai pesan status jujur
        # saat kategori menghabiskan semua baris).
        self._n_dev_h_unfiltered = 0
        # v3.11.9 — jumlah pasangan non-deviasi yang dikecualikan
        # deviasi_only (agregasi pairs attrs) — dipakai status.
        self._nondev_dropped: int | None = None
        self._busy = False
        self._pending = False
        self._dirty = False                # lazy refresh (pola v3.2)
        self._render_gen = 0
        self._insert_cancel = None
        self._pending_sort = None
        # v3.9.72 — FIX 6: snapshot scroll+seleksi rebuild terakhir
        # (dipulihkan di _render_done / _render_done_guard).
        self._view_snap = None
        self._result_df = None
        self._pairs_df: pd.DataFrame | None = None   # rincian popup
        self._detail_wins: list = []       # popup rincian hidup
        self._col_sel: dict = {c: None for c in
                               [c[0] for c in self.COLUMNS]}
        # v3.9.2 minus merah PER CELL (fallback Tk 8 per baris)
        self._cell_tags = CELL_TAGS_SUPPORTED
        self._neg_cells: list = []
        self._total_cells: list = []       # sel baris TOTAL (style khusus)

        self._build_ui()
        self._setup_tags()
        self._show_empty()

    # =========================================================================
    # UI BUILD
    # =========================================================================
    def _build_ui(self):
        self.empty = EmptyState(
            self, title="Belum ada data Nominal Deviasi per resto",
            cta_text="Jalankan Pipeline",
            on_cta=lambda: self.go_to_proses() if self.go_to_proses
            else None)
        self.empty.pack(fill="both", expand=True, padx=12, pady=12)

        self.content = tk.Frame(self, bg=C_BG)

        # v3.9.63 — ANAK TAB (user: "dan itu buat anak tab baru di nominal
        # deviasi yang menampilkan secara global"): sub-notebook anak tab —
        # 'Per Resto' (tabel utama + filter KATEGORI utama — perilaku lama
        # utuh) + 'Tanpa Harga' (daftar barang tanpa harga GLOBAL semua
        # resto & kategori + filter kategori SENDIRI).
        # v3.11.42 — + anak tab 'Saldo Sistem Minus' (saldo sistem minus
        # 1..H, hanya Eksternal/Campuran — saldo_minus_view).
        # v3.17.0 — anak tab 'Analisa Kronis' DIHAPUS total bersama dead
        # code-nya (user: "hapus aja tab analisa kronis dan dead code nya
        # hapus"; pola v3.12.1 tab ⚖ Laporan Versus) — sub-tab kini 3.
        self._sub_nb = ttk.Notebook(self.content)
        self._sub_nb.pack(fill="both", expand=True)
        self._tab_main = tk.Frame(self._sub_nb, bg=C_BG)
        self._tab_noharga = tk.Frame(self._sub_nb, bg=C_BG)
        self._tab_minus = tk.Frame(self._sub_nb, bg=C_BG)
        self._sub_nb.add(self._tab_main, text="Per Resto")
        self._sub_nb.add(self._tab_noharga, text="Tanpa Harga")
        self._sub_nb.add(self._tab_minus, text="Saldo Sistem Minus")

        # --- Filter card: chip H bersama (read-only) + TOTAL chip ---
        fcard = Card(self._tab_main, title="Filter")
        fcard.pack(fill="x", padx=12, pady=(12, 0))
        self._fcard = fcard
        fbody = fcard.body()

        r1 = tk.Frame(fbody, bg=C_CARD)
        r1.pack(fill="x")
        # chip H read-only + petunjuk (pola mode Nominal v3.9.33)
        tk.Label(r1, text="TANGGAL H · atur di 📦 Deviasi GR", bg=C_CARD,
                 fg=C_TEXT_MUTED, font=font(8, "bold")).pack(side="left")
        self._h_chip_var = tk.StringVar(value=str(self.tanggal_h))
        chip = tk.Frame(r1, bg="#f1f5f9", highlightbackground="#e2e8f0",
                        highlightthickness=1)
        chip.pack(side="left", padx=(6, 18))
        tk.Label(chip, textvariable=self._h_chip_var, bg="#f1f5f9",
                 fg=C_ACCENT, font=font(11, "bold")).pack(
            padx=10, pady=(2, 3))
        self._total_var = tk.StringVar(value="")
        tk.Label(r1, textvariable=self._total_var, bg=C_CARD,
                 fg=C_HEADER, font=font(9, "bold")).pack(
            side="left", padx=(8, 0))
        GhostButton(r1, text="✕ Reset Filter",
                    command=self._reset_filter).pack(side="left",
                                                     padx=(18, 0))
        tk.Label(r1, text="double-click resto → rincian per barang · "
                            "barang tanpa harga → anak tab 'Tanpa Harga'",
                 bg=C_CARD, fg=C_TEXT_MUTED, font=font(8)).pack(
            side="right")

        # v3.9.36 — filter KATEGORI (user: "tambah filter Kategori dengan
        # default pilihan Kategori = Deviasi"; pola r0b deviasi_view):
        # 'Semua' = tanpa filter; DEFAULT 'Deviasi' (case-insensitive).
        # v3.9.49 — DEFAULT BARU: entry gabungan kategori Rekap Mentah
        # (user: "secara default di semua tab kategori sudah pilih: COM
        # DEVIASI - RESTO dan Biaya Packaging - RESTO") bila ada di data;
        # combo dilebarkan utk label gabungan panjang.
        # v3.9.55 — label gabungan kini RINGKA 'Deviasi (COM + Packaging)'
        # → lebar 34 (parity deviasi/pivot).
        r1b = tk.Frame(fbody, bg=C_CARD)
        r1b.pack(fill="x", pady=(6, 0))
        tk.Label(r1b, text="KATEGORI", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8, "bold")).pack(side="left")
        self._kategori_var = tk.StringVar(value="Semua")
        self._kategori_combo = ttk.Combobox(
            r1b, textvariable=self._kategori_var, state="readonly",
            width=34, font=font(9))
        self._kategori_combo.pack(side="left", padx=(6, 0))
        self._kategori_combo.bind(
            "<<ComboboxSelected>>", lambda e: self._on_kategori_changed())
        tk.Label(r1b, text="default: kategori Rekap Mentah (pola tab "
                            "Deviasi GR) · kolom Bulan Lalu = file "
                            "deviasi (atur di tab ⚙️ Config)",
                 bg=C_CARD, fg=C_TEXT_MUTED, font=font(8)).pack(
            side="left", padx=(12, 0))

        # --- Tabel card ---
        tcard = Card(self._tab_main)
        tcard.pack(fill="both", expand=True, padx=12, pady=(10, 0))
        tbody = tcard.body()

        head = tk.Frame(tbody, bg=C_CARD)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        self._title_label = tk.Label(
            head, text="Nominal Deviasi per Resto — Σ (Harga 41.09 × "
                       "Qty Deviasi) — H shared",
            bg=C_CARD, fg=C_HEADER, font=font(10, "bold"))
        self._title_label.pack(side="left")
        btn_max = GhostButton(head, text="⛶ Layar Penuh",
                              command=self._maximize)
        btn_max.pack(side="right")
        btn_expand = GhostButton(head, text="⤢ Perbesar Tabel",
                                 command=lambda: None)
        btn_expand.pack(side="right", padx=(0, 6))
        btn_cols = GhostButton(head, text="◱ Kolom",
                               command=lambda: self._colmgr.open_panel())
        btn_cols.pack(side="right", padx=(0, 6))
        btn_fit = GhostButton(head, text="↔ Auto-Fit",
                              command=self._auto_fit)
        btn_fit.pack(side="right", padx=(0, 6))

        col_ids = [c[0] for c in self.COLUMNS]
        self.tree = ttk.Treeview(tbody, columns=col_ids, show="headings",
                                 selectmode="extended")

        for col_name, width, anchor in self.COLUMNS:
            self.tree.column(col_name, width=width, minwidth=34,
                             anchor=anchor)
            # v3.11.14 — heading ikut anchor kolom (pola Excel)
            self.tree.heading(col_name, text=col_name, anchor=anchor)

        vsb = ttk.Scrollbar(tbody, orient="vertical",
                            command=self.tree.yview)
        hsb = ttk.Scrollbar(tbody, orient="horizontal",
                            command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set,
                            xscrollcommand=hsb.set)

        self.tree.grid(row=1, column=0, sticky="nsew")
        vsb.grid(row=1, column=1, sticky="ns")
        hsb.grid(row=2, column=0, sticky="ew")
        tbody.grid_rowconfigure(1, weight=1)
        tbody.grid_columnconfigure(0, weight=1)

        enable_col_resize(self.tree)
        enable_multi_select(self.tree)
        self.tree.bind("<Double-1>", self._on_double_click)
        # v3.11.56 — U2: context menu deep-link (klik-kanan baris resto →
        # filter pasangan resto itu di tab 📦 Deviasi GR).
        self.tree.bind("<Button-3>", self._on_context_menu, add="+")

        foot = tk.Frame(tbody, bg=C_CARD)
        foot.grid(row=3, column=0, columnspan=2, sticky="ew",
                  pady=(6, 0))
        self.status_var_label = tk.StringVar(value="Belum ada data.")
        tk.Label(foot, textvariable=self.status_var_label, bg=C_CARD,
                 fg=C_HEADER, font=font(8, "bold")).pack(side="right")

        self.overlay = LoadingOverlay(tbody, "Menghitung nominal per "
                                              "resto…")

        self.header_filters = HeaderFilterGroup(
            self.tree, col_ids,
            get_values=self._col_values,
            on_apply=self._on_col_filter,
            on_sort=lambda c, d: self._sort_by(c, reverse=d))

        self._colmgr = ColumnManager(
            self.tree,
            open_filter=lambda c: self.header_filters.open_popup(c))

        self._expander = TableExpander(btn_expand, [fcard,
                                                    self._title_label])

        # chip H bersama + auto-refresh saat H diubah di tab Deviasi GR
        if self._h_state is not None:
            self._h_state.subscribe(self._on_shared_h_changed)
        # v3.11.59 — FIX (bug 1, HIGH): subscribe MODE saldo sistem
        # bersama (pola saldo_minus_view:203-205) — mode "4217" ↔
        # "pivot" diubah di tab 📦/🧩 → tab 🧮 recompute (Qty Deviasi
        # ikut mode: override SO_H − saldo 42.17 vs 3.DEVIASI).
        if self._saldo_sistem_state is not None:
            self._saldo_sistem_state.subscribe(
                self._on_shared_saldo_sistem_changed)
        if (self._h_state is not None
                or self._saldo_sistem_state is not None):
            self.bind("<Destroy>", self._on_view_destroy, add="+")

        # v3.9.63 — anak tab 'Tanpa Harga' (global) — dibangun SETELAH
        # tree utama (header_filters/_colmgr utama tak terganggu).
        self._build_noharga_tab()
        # v3.11.42 — anak tab 'Saldo Sistem Minus' (saldo_minus_view).
        # v3.11.56 — U2: go_to_deviasi diteruskan (menu pasangan).
        from .saldo_minus_view import SaldoMinusView
        self._saldo_minus_view = SaldoMinusView(
            self._tab_minus,
            h_state=self._h_state,
            saldo_sistem_state=self._saldo_sistem_state,
            go_to_proses=self.go_to_proses,
            go_to_deviasi=self._go_to_deviasi)
        self._saldo_minus_view.pack(fill="both", expand=True)
        # v3.11.44 — FIX WIRING (root cause "saldo minus tidak terjadi apa
        # apa"): SaldoMinusView punya siklus refresh SENDIRI (lazy — load_data
        # saat tab tersembunyi hanya menandai _dirty). Tanpa dua jalur ini
        # _dirty TIDAK PERNAH di-clear → tabel menampilkan 'Belum ada data.'
        # selamanya walau data ada:
        # (1) klik anak tab 'Saldo Sistem Minus' → ensure_refreshed;
        # (2) nominal_resto_view.ensure_refreshed (main tab dibuka) →
        #     propagate ke anak tab (pola app-level notebook).
        self._sub_nb.bind(
            "<<NotebookTabChanged>>", self._on_sub_tab_changed, add="+")

    # =========================================================================
    # v3.9.63 — ANAK TAB 'TANPA HARGA' (GLOBAL)
    # =========================================================================
    def _build_noharga_tab(self):
        """v3.9.63 — ANAK TAB 'Tanpa Harga' (user: "barang yang tidak ada
        harga nya sesuai kategori yang difilter misal deviasi COM +
        packaging berarti hanya menampilkan sesuai kategori aja. dan itu
        buat anak tab baru di nominal deviasi yang menampilkan secara
        global"): daftar pasangan tanpa harga GLOBAL (semua resto &
        kategori — pasangan_tanpa_harga_global, TANPA filter kategori
        tab Per Resto) + kolom Kategori + combobox KATEGORI sendiri
        (default 'Semua' = global; memilih kategori/gabungan → hanya
        menampilkan sesuai kategori itu). Menggantikan popup double-click
        kolom 'Tanpa Harga' (kolomnya dihapus v3.9.63)."""
        fcard = Card(self._tab_noharga, title="Filter")
        fcard.pack(fill="x", padx=12, pady=(12, 0))
        fbody = fcard.body()

        r = tk.Frame(fbody, bg=C_CARD)
        r.pack(fill="x")
        self._nh_h_var = tk.StringVar(value=str(self.tanggal_h))
        tk.Label(r, text="TANGGAL H", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8, "bold")).pack(side="left")
        _nh_chip = tk.Frame(r, bg="#f1f5f9",
                            highlightbackground="#e2e8f0",
                            highlightthickness=1)
        _nh_chip.pack(side="left", padx=(6, 14))
        tk.Label(_nh_chip, textvariable=self._nh_h_var, bg="#f1f5f9",
                 fg=C_ACCENT, font=font(11, "bold")).pack(
            padx=10, pady=(2, 3))
        tk.Label(r, text="KATEGORI", bg=C_CARD, fg=C_TEXT_MUTED,
                 font=font(8, "bold")).pack(side="left")
        self._nh_kategori_var = tk.StringVar(value="Semua")
        self._nh_kategori_combo = ttk.Combobox(
            r, textvariable=self._nh_kategori_var, state="readonly",
            width=34, font=font(9))
        self._nh_kategori_combo.pack(side="left", padx=(6, 0))
        self._nh_kategori_combo.bind(
            "<<ComboboxSelected>>",
            lambda e: self._on_nh_kategori_changed())
        GhostButton(r, text="✕ Reset Filter",
                    command=self._nh_reset_filter).pack(
            side="left", padx=(12, 0))
        tk.Label(r, text="GLOBAL — semua resto & kategori (tidak terikat "
                         "filter tab Per Resto) · barang tanpa harga tidak "
                         "ikut Σ Nominal Deviasi",
                 bg=C_CARD, fg=C_TEXT_MUTED, font=font(8)).pack(
            side="right")

        # --- Tabel card ---
        tcard = Card(self._tab_noharga)
        tcard.pack(fill="both", expand=True, padx=12, pady=(10, 0))
        tbody = tcard.body()

        head = tk.Frame(tbody, bg=C_CARD)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        tk.Label(head, text="Barang Tanpa Harga — global (semua resto & "
                            "kategori) — tidak ikut Σ Nominal Deviasi",
                 bg=C_CARD, fg=C_HEADER, font=font(10, "bold")).pack(
            side="left")
        GhostButton(head, text="↔ Auto-Fit",
                    command=lambda: auto_fit_columns(
                        self.tree_noharga)).pack(side="right")

        _nh_ids = [c[0] for c in NOHARGA_COLUMNS]
        self.tree_noharga = ttk.Treeview(
            tbody, columns=_nh_ids, show="headings",
            selectmode="extended")
        for col_name, width, anchor in NOHARGA_COLUMNS:
            self.tree_noharga.column(col_name, width=width, minwidth=34,
                                     anchor=anchor)
            # v3.11.14 — heading ikut anchor kolom (pola Excel)
            self.tree_noharga.heading(col_name, text=col_name,
                                      anchor=anchor)

        vsb = ttk.Scrollbar(tbody, orient="vertical",
                            command=self.tree_noharga.yview)
        hsb = ttk.Scrollbar(tbody, orient="horizontal",
                            command=self.tree_noharga.xview)
        self.tree_noharga.configure(yscrollcommand=vsb.set,
                                    xscrollcommand=hsb.set)
        self.tree_noharga.grid(row=1, column=0, sticky="nsew")
        vsb.grid(row=1, column=1, sticky="ns")
        hsb.grid(row=2, column=0, sticky="ew")
        tbody.grid_rowconfigure(1, weight=1)
        tbody.grid_columnconfigure(0, weight=1)

        enable_col_resize(self.tree_noharga)
        enable_multi_select(self.tree_noharga)
        self._setup_tags(self.tree_noharga)

        foot = tk.Frame(tbody, bg=C_CARD)
        foot.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        self._nh_status_var = tk.StringVar(value="Belum ada data.")
        tk.Label(foot, textvariable=self._nh_status_var, bg=C_CARD,
                 fg=C_HEADER, font=font(8, "bold")).pack(side="right")

        # filter header ⧩ + sort (pola tabel utama; nilai = DISPLAY)
        self._nh_filters = HeaderFilterGroup(
            self.tree_noharga, _nh_ids,
            get_values=self._nh_col_values,
            on_apply=self._on_nh_col_filter,
            on_sort=lambda c, d: self._sort_noharga_by(c, reverse=d))

    def primary_tree(self):
        """v3.9.63 — tree utama utk FALLBACK router roda app (pola
        app._primary_scrollable): anak tab 'Tanpa Harga' aktif → tree
        anak tab (roda di krom kartu Filter anak tab bergulir tabelnya);
        selain itu tree utama 'Per Resto'."""
        try:
            if str(self._sub_nb.select()) == str(self._tab_noharga):
                return self.tree_noharga
        except tk.TclError:
            pass
        return self.tree

    def _on_nh_kategori_changed(self):
        """Combobox KATEGORI anak tab berubah → re-render TABEL anak tab
        saja (frame global SUDAH dihitung — tanpa recompute pipeline)."""
        val = self._nh_kategori_var.get()
        self._nh_kategori_sel = None if (not val or val == "Semua") else val
        self._render_noharga()

    def _nh_reset_filter(self):
        """Reset filter anak tab: kategori kembali 'Semua' (GLOBAL) + ⧩
        bersih → re-render."""
        for c in self._nh_col_sel:
            self._nh_col_sel[c] = None
        self._nh_filters.clear_all()
        self._nh_kategori_var.set("Semua")
        self._nh_kategori_sel = None
        self._render_noharga()

    # --- v3.9.66 — FILTER PERSISTEN ANTAR SESI (quick win Wave 1 #1) -------
    # Snapshot / pulihkan kedua tabel tab 🧮: Per Resto (⧩ + KATEGORI) +
    # anak tab Tanpa Harga (⧩ + KATEGORI global). v3.9.68 — anak tab
    # AKTIF kini IKUT disimpan & dipulihkan (audit eksternal T6: user
    # yang terakhir menyelidiki 'Tanpa Harga' tidak perlu berpindah
    # subtab ulang tiap buka app; pemilih tampilan — dipulihkan TANPA
    # memicu refresh, terpisah dari logika filter data).
    def capture_filter_state(self) -> dict:
        """v3.9.66 — snapshot filter aktif → dict JSON-safe (app simpan
        ke settings.json, key 'filter_state.nominal_resto')."""
        st = col_sel_to_json(self._col_sel)
        st["kategori"] = self._kategori_var.get()
        _nh = col_sel_to_json(self._nh_col_sel)
        if _nh:
            st["nh_col_sel"] = _nh
        st["nh_kategori"] = self._nh_kategori_var.get()
        # v3.9.68 — T6 (audit eksternal): anak tab aktif ikut diingat.
        st["subtab"] = ("noharga"
                       if str(self._sub_nb.select())
                       == str(self._tab_noharga) else "perresto")
        return st

    def restore_filter_state(self, state) -> None:
        """v3.9.66 — pulihkan snapshot capture_filter_state.

        Combobox KATEGORI (keduanya) divalidasi terhadap values data
        BARU (pola preserve v3.9.42). Refresh SEKALI di akhir bila ada
        perubahan: _refresh men-render kedua tabel (utama + anak tab,
        v3.9.64 FIX 6) memakai state yang sudah dipulihkan; bila
        `_noharga_df` belum siap, render anak tab menyusul dari hasil
        compute worker (jalur normal)."""
        if not isinstance(state, dict):
            return
        if self.data is None or bool(getattr(self.data, "empty", True)):
            return
        # v3.9.68 — T6 (audit eksternal): pulihkan anak tab AKTIF dulu
        # (pemilih tampilan — TANPA memicu refresh; nilai asing/absen →
        # tetap default 'Per Resto').
        _sub = state.get("subtab")
        with contextlib.suppress(tk.TclError):
            if _sub == "noharga":
                self._sub_nb.select(self._tab_noharga)
            elif _sub == "perresto":
                self._sub_nb.select(self._tab_main)
        changed = apply_col_sel_restore(
            self, state, self._col_sel, self.header_filters)
        _kv = state.get("kategori")
        if isinstance(_kv, str):
            try:
                _kvals = list(self._kategori_combo["values"])
            except tk.TclError:
                _kvals = []
            if (_kv in _kvals
                    and self._kategori_var.get() != _kv):
                self._kategori_var.set(_kv)
                self._kategori_sel = (None if _kv == "Semua" else _kv)
                changed = True
        _nh_state = state.get("nh_col_sel")
        if (isinstance(_nh_state, dict)
                and apply_col_sel_restore(
                    self, _nh_state, self._nh_col_sel,
                    self._nh_filters)):
            changed = True
        _nk = state.get("nh_kategori")
        if isinstance(_nk, str):
            try:
                _nvals = list(self._nh_kategori_combo["values"])
            except tk.TclError:
                _nvals = []
            if (_nk in _nvals
                    and self._nh_kategori_var.get() != _nk):
                self._nh_kategori_var.set(_nk)
                self._nh_kategori_sel = (
                    None if _nk == "Semua" else _nk)
                changed = True
        if not changed:
            return
        if self.winfo_ismapped():
            self._refresh()
        # tab tersembunyi → dirty flag load_data terpasang; anak tab
        # ikut di-render oleh _refresh saat tab dibuka.

    def _nh_format_col_series(self, col: str, series):
        """Format nilai kolom anak tab utk ⧩ (identik dgn sel tampil)."""
        if col == "Kuantiti Deviasi":
            return series.map(fmt_nominal_cell)
        if col == "Kategori":
            return series.map(self._nh_kategori_disp)
        # v3.12.1 — FIX filter: 'Keterangan' diformat dari kolom df
        # 'Harga Tampil' via _noharga_ket — identik dgn sel yang tampil
        # (dulu astype(str) → daftar nilai popup ≠ tampilan tabel).
        if col == "Keterangan":
            return series.map(self._noharga_ket)
        return series.astype(str)

    @staticmethod
    def _nh_kategori_disp(kat) -> str:
        """Kategori pasangan utk tampilan anak tab (blank → '(Tanpa
        Kategori)' — konvensi label combobox)."""
        s = str(kat).strip() if kat is not None else ""
        if s.lower() in ("", "nan", "none", "-"):
            return KATEGORI_BLANK_LABEL
        return s

    def _nh_col_values(self, col: str) -> list:
        """Nilai unik TERFORMAT utk popup ⧩ anak tab (pola _col_values:
        seleksi kolom LAIN diterapkan dulu supaya daftar selaras).
        v3.12.1 — FIX "filter tidak berfungsi": resolve kolom TAMPILAN
        → kolom df via NOHARGA_COL_TO_DF (dulu 'Kategori'/'Kuantiti
        Deviasi'/'Keterangan' tak pernah match kolom df → popup selalu
        'Tidak ada nilai yang bisa difilter')."""
        df = self._noharga_df
        if df is None or df.empty:
            return []
        df_col = NOHARGA_COL_TO_DF.get(col, col)
        if df_col not in df.columns:
            return []
        f = df
        m = self._kategori_mask_series(f["KATEGORI"],
                                       self._nh_kategori_sel)
        if m is not None:
            f = f[m]
        for c, sel in self._nh_col_sel.items():
            if sel is None or c == col:
                continue
            c_df = NOHARGA_COL_TO_DF.get(c, c)
            if c_df not in f.columns:
                continue
            fmt = self._nh_format_col_series(c, f[c_df])
            # v3.12.1 — FIX filter tidak berfungsi: seleksi popup ber-
            # LABEL tampilan ('␣'/'(Kosong)') — cocokkan mentah ATAU label
            f = f[filter_disp_mask(fmt, sel)]
        if f.empty:
            return []
        return self._nh_format_col_series(col, f[df_col]).unique().tolist()

    def _on_nh_col_filter(self, col: str, selected):
        self._nh_col_sel[col] = selected
        self._render_noharga()

    def _sort_noharga_by(self, col: str, reverse: bool = False):
        """Sort kolom anak tab (pola _sort_by; 'Kuantiti Deviasi'
        numerik — parser persen/Indonesia sama)."""
        parse = (self._parse_num_id if col == "Kuantiti Deviasi"
                 else None)
        sort_tree_by_column(self.tree_noharga, col, reverse=reverse,
                            parse=parse)
        # v3.9.64 — N9: pasang ulang minus merah per-cell pasca-sort
        # (sort = move — iid tetap; reapply defensif pola tabel utama)
        self._reapply_nh_cell_tags()

    @staticmethod
    def _kategori_mask_series(kat, sel):
        """v3.9.63 — mask kategori KANONIK utk render anak tab (semantik
        PERSIS blok filter _compute_resto: blank-label → blank mask;
        entri gabungan → kategori_filter_mask; legacy 'Deviasi' →
        passthrough blank; lainnya strict exact). sel kosong → None
        (tanpa filter)."""
        if not sel:
            return None
        if sel == KATEGORI_BLANK_LABEL:
            return kategori_blank_mask(kat)
        m = kategori_filter_mask(kat, sel)
        if m is not None:
            return m
        if kategori_passthrough(sel):
            return (kat.astype(str) == str(sel)) | kategori_blank_mask(
                kat).fillna(False)
        return kat.astype(str) == str(sel)

    def _reapply_nh_cell_tags(self, _tree=None):
        """v3.9.64 — FIX (audit 15-a N9): minus merah PER-CELL kolom
        'Kuantiti Deviasi' anak tab 'Tanpa Harga' (parity tabel utama +
        popup lama — dulu '(8)' tampil hitam). Dipanggil on_done
        insert_tree_items (tag cell terpasang SETELAH semua baris hidup)
        + pasca-sort; apply_cell_tag best-effort (Tk 8 no-op senyap)."""
        apply_cell_tag(self.tree_noharga, "neg_cell", self._nh_neg_cells)

    def _render_noharga(self):
        """Render tabel anak tab 'Tanpa Harga' dari frame GLOBAL
        self._noharga_df + filter kategori/⧩ anak tab (tanpa recompute —
        frame dihitung _compute_resto bersama tabel utama)."""
        if getattr(self, "_nh_insert_cancel", None) is not None:
            self._nh_insert_cancel()
            self._nh_insert_cancel = None
        self.tree_noharga.delete(
            *self.tree_noharga.get_children(""))
        # v3.9.64 — N8: segarkan ikon ⧩ (pola _render_rows — dulu hanya
        # di-clear saat load_data, ikon filter aktif bisa tersisa basi)
        # + N9: reset daftar sel minus + lepas tag cell lama.
        self._nh_neg_cells = []
        apply_cell_tag(self.tree_noharga, "neg_cell", [])
        if getattr(self, "_nh_filters", None) is not None:
            with contextlib.suppress(Exception):
                self._nh_filters.refresh_icons()
        self._nh_h_var.set(str(self.tanggal_h))
        df = self._noharga_df
        if df is None:
            self._nh_status_var.set(
                "Belum ada data — 0 baris terbaca dari pipeline (cek "
                "folder data / RootPath di tab Config).")
            return
        if df.empty:
            self._nh_status_var.set(
                "Tidak ada pasangan tanpa harga " + (
                    f"(KATEGORI {self._nh_kategori_sel})."
                    if self._nh_kategori_sel
                    else f"tanggal H={self.tanggal_h} — semua pasangan "
                         "ber-harga 41.09."))
            return
        f = df
        m = self._kategori_mask_series(f["KATEGORI"],
                                       self._nh_kategori_sel)
        if m is not None:
            f = f[m]
        # filter header ⧩ (nilai TERFORMAT — identik yang tampil)
        # v3.12.1 — FIX filter tidak berfungsi: seleksi popup ber-LABEL
        # tampilan (spasi tepi 'GR ' → 'GR␣', sel kosong → '(Kosong)') —
        # cocokkan nilai mentah ATAU label (pola clone ⛶ v3.11.10)
        # + resolve kolom TAMPILAN → kolom df via NOHARGA_COL_TO_DF
        # (dulu 3 dari 6 kolom skip senyap — nama tidak pernah match).
        for col, sel in self._nh_col_sel.items():
            if sel is None:
                continue
            df_col = NOHARGA_COL_TO_DF.get(col, col)
            if df_col not in f.columns:
                continue
            fmt = self._nh_format_col_series(col, f[df_col])
            f = f[filter_disp_mask(fmt, sel)]
        if f.empty:
            # v3.9.68 — TRI-STATE (audit eksternal T1): bila penyebabnya
            # seleksi ⧩ KOSONG → pesan jujur eksplisit + cara keluar.
            _hint = zero_row_filter_message(self._nh_col_sel)
            if _hint:
                self._nh_status_var.set(_hint)
                return
            _act = ", ".join(c for c, s in self._nh_col_sel.items()
                             if s is not None)
            self._nh_status_var.set(
                f"0 dari {fmt_int_id(len(df))} pasangan tanpa harga "
                f"lolos filter aktif"
                + (f" (KATEGORI: {self._nh_kategori_sel})"
                   if self._nh_kategori_sel else "")
                + (f" ({_act})" if _act else "") + ".")
            return
        items = []
        f = f.reset_index(drop=True)
        for i in range(len(f)):
            row = f.iloc[i]
            _qty76 = row.get("Qty Deviasi", 0)
            values = (
                str(row["Resto"]),
                self._nh_kategori_disp(row.get("KATEGORI")),
                str(row["Nama Barang"]),
                str(row.get("Satuan", "-")),
                fmt_nominal_cell(_qty76),
                self._noharga_ket(row.get("Harga Tampil")),
            )
            tags = ["evenrow" if i % 2 == 0 else "oddrow"]
            items.append(("", f"row_{i}",
                          {"values": values, "tags": tuple(tags)}))
            # v3.9.64 — N9: nilai Kuantiti Deviasi minus → tag per-cell
            try:
                if float(_qty76) < 0:
                    self._nh_neg_cells.append(
                        (f"row_{i}", "Kuantiti Deviasi"))
            except (TypeError, ValueError):
                pass
        self._nh_insert_cancel = insert_tree_items(
            self.tree_noharga, items, batch=500,
            on_done=self._reapply_nh_cell_tags)
        _n_all = len(df)
        status = (f"{fmt_int_id(len(f))} dari {fmt_int_id(_n_all)} "
                  f"pasangan tanpa harga · GLOBAL semua kategori & resto "
                  f"· TANGGAL H = {self.tanggal_h}")
        if self._nh_kategori_sel:
            status += f" · KATEGORI {self._nh_kategori_sel}"
        status += " · nominal '-' (transparan — tidak dihitung Σ)"
        self._nh_status_var.set(status)

    def _on_view_destroy(self, event):
        # v3.11.59 — FIX (bug 1): unsubscribe KEDUA state bersama
        # (pola saldo_minus_view:936-943 — dulu hanya h_state; listener
        # saldo_sistem_state tertinggal di state → leak + callback mati).
        if event.widget is not self:
            return
        if self._h_state is not None:
            with contextlib.suppress(Exception):
                self._h_state.unsubscribe(self._on_shared_h_changed)
        if self._saldo_sistem_state is not None:
            with contextlib.suppress(Exception):
                self._saldo_sistem_state.unsubscribe(
                    self._on_shared_saldo_sistem_changed)

    # v3.11.44 — FIX WIRING: klik sub-notebook anak tab → bila tab
    # 'Saldo Sistem Minus' terpilih → pastikan view-nya di-refresh
    # (clear _dirty tertinggal dari load_data saat tersembunyi).
    # v3.17.0 — branch anak tab 'Analisa Kronis' dihapus bersama tab-nya.
    def _on_sub_tab_changed(self, event):
        try:
            sel = str(self._sub_nb.select())
            if sel == str(self._tab_minus):
                _smv = getattr(self, "_saldo_minus_view", None)
                if _smv is not None:
                    _smv.ensure_refreshed()
        except tk.TclError:
            pass

    def _on_shared_h_changed(self, h):
        """Listener H bersama (pola mode Nominal v3.9.33): pane
        tersembunyi cukup ditandai dirty + chip diperbarui; refresh
        penuh saat tab terlihat (ensure_refreshed)."""
        self.tanggal_h = int(h)
        if hasattr(self, "_h_chip_var"):
            self._h_chip_var.set(str(self.tanggal_h))
        if self._dirty:
            return
        if not self.winfo_ismapped():
            self._dirty = True
            return
        if self.data is not None and not self.data.empty:
            self._refresh()

    # v3.11.59 — FIX (bug 1, HIGH): listener MODE saldo sistem bersama
    # (pola saldo_minus_view._on_shared_saldo_sistem_changed — tiruan
    # persis termasuk penanganan dirty). Mode berubah → simpan mode baru
    # + recompute: _compute_resto selalu menghitung ulang per _refresh
    # (tak ada cache hasil — invalidasi = trigger _refresh saja; tabel
    # utama & anak tab Tanpa Harga sama-sama ikut karena keduanya
    # dihitung/di-render dari _refresh). Tab tersembunyi → _dirty,
    # di-clear ensure_refreshed saat tab dibuka.
    def _on_shared_saldo_sistem_changed(self, new_mode):
        self.saldo_sistem_mode = str(new_mode)
        if self._dirty:
            return
        if not self.winfo_ismapped():
            self._dirty = True
            return
        if self.data is not None and not self.data.empty:
            self._refresh()

    # =========================================================================
    # FILTER / SORT
    # =========================================================================
    def _reset_filter(self):
        for c in self._col_sel:
            self._col_sel[c] = None
        self.header_filters.clear_all()
        self._reset_kategori()    # v3.9.36 — reset = default 'Deviasi'
        self._refresh()

    # v3.9.36 — combobox KATEGORI ("Semua" = tanpa filter; pola
    # deviasi_view v3.9.19; default 'Deviasi' — case-insensitive).
    # v3.9.49 — default BARU: entry gabungan kategori Rekap Mentah bila
    # ada di data; fallback legacy 'Deviasi' → 'Semua'.
    def _on_kategori_changed(self):
        val = self._kategori_var.get()
        self._kategori_sel = None if (not val or val == "Semua") else val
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

    def _col_values(self, col: str) -> list:
        """Nilai unik TERFORMAT utk popup filter header (pola mode
        Nominal v3.9.33 — nilai identik dgn sel yang tampil)."""
        result = self._result_df
        if result is None or result.empty:
            return []
        f = result
        for c, sel in self._col_sel.items():
            if sel is None or c == col:
                continue
            if c in f.columns:
                fmt = self._format_col_series(c, f[c])
                # v3.12.1 — FIX filter tidak berfungsi: label ATAU mentah
                f = f[filter_disp_mask(fmt, sel)]
        if f.empty or col not in f.columns:
            return []
        return self._format_col_series(col, f[col]).unique().tolist()


    def _on_col_filter(self, col: str, selected):
        self._col_sel[col] = selected
        self._refresh()



    def _ensure_tree_columns(self):
        """v3.9.45 — sinkronkan kolom tree dgn _result_cols() saat
        himpunan bulan-lalu berubah (pola _render_payload pivot_view:
        reset displaycolumns dulu — Tk memvalidasi displaycolumns lama
        terhadap daftar kolom baru 'Invalid column index'). Filter ⧩
        kolom yang hilang dibuang (bulan tak lagi dimuat)."""
        col_ids = self._result_cols()
        if list(self.tree["columns"]) == col_ids:
            return
        try:
            self.tree.configure(displaycolumns="#all")
        except tk.TclError:
            pass
        self.tree["columns"] = col_ids
        for col_name, width, anchor in self.COLUMNS:
            self.tree.column(col_name, width=width, minwidth=34,
                             anchor=anchor)
            # v3.11.14 — heading ikut anchor kolom (pola Excel)
            self.tree.heading(col_name, text=col_name, anchor=anchor)
        for _cid, _lab, _wk in self._lalu_extra:
            self.tree.column(_cid, width=130, minwidth=34, anchor="e")
            # v3.11.14 — heading ikut anchor kolom (pola Excel)
            self.tree.heading(_cid, text=_cid, anchor="e")
        # header filter/sort aktif juga di kolom baru (idempoten)
        self.header_filters.add_columns(
            [c for c in col_ids if c not in self.COLUMNS_IDS])
        # filter kolom bulan lama yang tak ada lagi → buang
        for c in list(self._col_sel):
            if c not in col_ids:
                del self._col_sel[c]
        # FIX 6d2-03 — mirror in_selisih _apply_columns v3.7 (defensive):
        # reconfigure columns di atas me-reset displaycolumns ke '#all' →
        # state kolom TERSEMBUNYI user (ColumnManager) WAJIB di-re-apply
        # setelah rebuild — tanpa ini kolom yang di-hide muncul lagi +
        # panel ◱ Kolom desync (checkbox basi) saat bulan file deviasi
        # berubah (multi-bulan ⚖ Komparasi). Prune dulu kolom hidden yang
        # tak ada lagi (bulan lalu tak lagi dimuat).
        self._colmgr.hidden = [c for c in self._colmgr.hidden
                               if c in col_ids]
        self._colmgr.apply()

    def _sort_by(self, col: str, reverse: bool = False):
        if col not in self._result_cols():
            return
        if self._busy:
            self._pending_sort = (col, reverse)
            return
        parse = (self._parse_num_id
                 if (col in self.NUMERIC_COLS
                     or self._is_lalu_extra(col)) else None)
        sort_tree_by_column(self.tree, col, reverse=reverse, parse=parse)
        self._pin_total_row(self.tree)
        self._reapply_cell_tags(self.tree)
        self._pending_sort = None

    def _pin_total_row(self, tree):
        """Baris TOTAL dipin di UJUNG setelah sort (pola mode Nominal
        v3.9.33 — sort menurun jangan melompatkan TOTAL ke atas)."""
        try:
            if "row_total" in tree.get_children(""):
                tree.move("row_total", "", "end")
        except tk.TclError:
            pass


    @staticmethod
    def _parse_num_id(s):
        """Parser sort format Indonesia (pola mode Nominal): '1.234' =
        1234, '(1.234)' = -1234, '-' = 0, '12,5' = 12.5.
        v3.9.51: prefiks 'Rp ' dibuang DULU (fmt_rp_cell — kolom nominal:
        'Rp 1.825' → 1825, '(Rp 1.825)' → -1825) SEBELUM split parts[0].
        v3.9.63: sufiks '%' juga dibuang (fmt_pct_cell — kolom Persen
        Kenaikan/Penurunan: '+12,5%' → 12.5, '-8,3%' → -8.3; '-' → 0)."""
        s = str(s).replace("—", "").replace("Rp ", "") \
            .replace("Rp", "").replace("%", "").strip()
        parts = s.split()
        if parts:
            s = parts[0]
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
        tree.tag_configure("evenrow", background="#ffffff")
        tree.tag_configure("oddrow", background="#f8fafc")
        tree.tag_configure("negative", foreground="#dc2626")
        tree.tag_configure("neg_cell", foreground="#dc2626")
        tree.tag_configure("total", background="#e2e8f0",
                           foreground="#0f172a")
        tree.tag_configure("total_cell", background="#e2e8f0",
                           foreground="#0f172a")

    # =========================================================================
    # DATA LOADING
    # =========================================================================
    def load_data(self, data: pd.DataFrame, harga_map: dict | None = None,
                  konversi_map: dict | None = None,
                  saldo_sistem_map: dict | None = None,
                  rincian_po_df: pd.DataFrame | None = None):
        self.data = data
        self.harga_map = harga_map or {}
        self.konversi_map = konversi_map
        # v3.11.8 — peta saldo sistem 42.17 (opsional; None/{} = Qty
        # Deviasi = 3.DEVIASI apa adanya — perilaku lama).
        self.saldo_sistem_map = saldo_sistem_map or {}
        # v3.11.42 — rincian_po_df (3243) utk anak tab 'Saldo Sistem Minus'
        # (kolom Nomor PO / Status PO). Bisa None (jalur test/standalone).
        if rincian_po_df is not None:
            self._rincian_po_df = rincian_po_df
        self._render_gen += 1
        # v3.9.55 — F8: data baru → auto-fit SEKALI lagi saat render pertama
        reset_autofit_once(self)
        if self._insert_cancel is not None:
            self._insert_cancel()
            self._insert_cancel = None
        self._result_df = None
        self._pairs_df = None
        self._lalu_df = None          # v3.9.36 — snapshot basi dihapus
        self._lalu_loaded = False
        # v3.9.45 — snapshot multi-bulan ikut direset
        self._lalu_frames = []
        self._lalu_extra = []
        self._close_detail_wins()
        if getattr(self, "_expander", None) is not None:
            self._expander.reset()
        self._show_content()
        for c in self._col_sel:
            self._col_sel[c] = None
        self.header_filters.clear_all()
        # v3.9.36 — isi combobox KATEGORI dari kolom data (merge '21.
        # DBS Kategori' di append1 — pola deviasi_view) + reset seleksi
        # ke DEFAULT 'Deviasi' (case-insensitive, fallback 'Semua').
        # v3.11.44 — blok populasi nilai di-extract ke
        # _repopulate_kategori_values() (dipakai juga
        # on_kategori_manual_changed — kategori manual instant-apply).
        self._repopulate_kategori_values()
        # Filter ⧩ anak tab + frame global ikut di-reset.
        self._nh_kategori_var.set("Semua")
        self._nh_kategori_sel = None
        for c in self._nh_col_sel:
            self._nh_col_sel[c] = None
        self._nh_filters.clear_all()
        self._noharga_df = None
        if self._nh_insert_cancel is not None:
            self._nh_insert_cancel()
            self._nh_insert_cancel = None
        # lazy refresh — compute hanya bila tab terlihat
        if self.winfo_ismapped():
            self._refresh()
        else:
            self._dirty = True
        # v3.11.42 — delegate ke anak tab 'Saldo Sistem Minus'
        # (SaldoMinusView punya listener h_state & saldo_sistem_state
        # sendiri utk auto-refresh mode/H; load_data di sini teruskan
        # data + saldo_sistem_map + rincian_po_df).
        # v3.11.43 — contextlib.suppress DIHAPUS (menelan error senyap —
        # user kesulitan debug "saldo minus kosong"). Error ditangkap &
        # di-log via status SaldoMinusView sendiri (pola _on_error run_async).
        if getattr(self, "_saldo_minus_view", None) is not None:
            try:
                self._saldo_minus_view.load_data(
                    data, self.saldo_sistem_map, self._rincian_po_df)
            except Exception as exc:
                print(f"[WARNING] SaldoMinusView load_data gagal: {exc}")
        # footer informatif jalur 0-baris (pola v3.9.33)
        if data is None or len(data) == 0:
            self.status_var_label.set(
                "Belum ada data — 0 baris terbaca dari pipeline "
                "(cek folder data / RootPath di tab Config).")

    def ensure_refreshed(self):
        """Lazy refresh (v3.2): compute hanya saat tab ini terlihat."""
        if self._dirty and self.data is not None \
                and not self.data.empty:
            self._dirty = False
            self._refresh()
        # v3.11.44 — FIX WIRING (root cause "saldo minus tidak terjadi apa
        # apa"): propagate ke anak tab 'Saldo Sistem Minus' — SaldoMinusView
        # punya siklus lazy refresh SENDIRI; tanpa propagate ini _dirty
        # tertinggal dari load_data (tab tersembunyi saat pipeline run)
        # TIDAK PERNAH di-clear → tabel 'Saldo Sistem Minus' kosong selamanya.
        _smv = getattr(self, "_saldo_minus_view", None)
        if _smv is not None:
            _smv.ensure_refreshed()

    # v3.11.44 — populasi nilai combobox KATEGORI (tab utama + anak tab
    # Tanpa Harga) dari self.data — di-extract dari load_data supaya bisa
    # dipanggil ulang on_kategori_manual_changed (kategori manual
    # instant-apply: app memutasi KATEGORI append1_df in-place lalu memanggil
    # on_kategori_manual_changed — TANPA menunggu re-run pipeline).
    def _repopulate_kategori_values(self):
        data = self.data
        # v3.9.45 — entry '(Tanpa Kategori)' saat ADA baris tanpa master
        # (akses eksplisit kelas 100383); v3.9.46 — entry SELALU ADA
        # (mirror deviasi_view).
        if data is not None and "KATEGORI" in getattr(data, "columns", []):
            _kv = data["KATEGORI"].dropna().astype(str).str.strip()
            kategori_vals = sorted(v for v in _kv.unique() if v)
        else:
            kategori_vals = []
        # v3.9.49 — entry GABUNGAN default (kategori Rekap Mentah) hanya
        # saat data memuat salah satu nilai rekap (pola deviasi_view).
        _kv45 = ["Semua"]
        if kategori_has_default_values(
                data.get("KATEGORI") if data is not None else None):
            _kv45.append(KATEGORI_DEFAULT_LABEL)
        _kv45.append(KATEGORI_BLANK_LABEL)
        _kv45 += kategori_vals
        self._kategori_combo["values"] = _kv45
        self._reset_kategori()
        # v3.9.63 — combobox KATEGORI ANAK TAB 'Tanpa Harga': daftar nilai
        # sama dgn tab utama; DEFAULT 'Semua' = GLOBAL.
        self._nh_kategori_combo["values"] = _kv45

    # v3.11.44 — kategori manual (config ⚙️) berubah: KATEGORI append1_df
    # SUDAH di-mutasi in-place oleh app._apply_kategori_manual_live →
    # repopulate nilai combo + recompute (klasifikasi COM/Packaging hidup
    # di _compute_resto dari data KATEGORI). Tanpa re-run pipeline.
    def on_kategori_manual_changed(self):
        if self.data is None or self.data.empty:
            return
        self._repopulate_kategori_values()
        if self._busy:
            self._pending = True
            return
        if self.winfo_ismapped():
            self._refresh()
        else:
            self._dirty = True

    def on_lalu_file_changed(self):
        """v3.9.36 — file deviasi (tab ⚖ Komparasi) berubah (load baru /
        ditutup) → snapshot Bulan Lalu basi: refresh bila tab terlihat,
        tandai dirty bila tersembunyi (pola listener SharedTanggalH)."""
        if self.data is None or self.data.empty:
            return
        if self._busy:
            self._pending = True
            return
        if not self.winfo_ismapped():
            self._dirty = True
            return
        self._refresh()



    # =========================================================================
    # REFRESH + RENDER
    # =========================================================================
    def _refresh(self, sync: bool = False):
        if self.data is None or self.data.empty:
            # v3.9.64 — FIX (audit 15-a R4): data kosong TIDAK boleh
            # menyisakan baris LAMA di layar — dulu early-return tanpa
            # clear → tabel utama + anak tab masih menampilkan render
            # sebelumnya dgn status "Belum ada data." (menyesatkan).
            # Bersihkan kedua tabel + tag per-cell + frame anak tab,
            # lalu render anak tab (status anak tab jujur).
            if self._insert_cancel is not None:
                self._insert_cancel()
                self._insert_cancel = None
            if self._nh_insert_cancel is not None:
                self._nh_insert_cancel()
                self._nh_insert_cancel = None
            self._noharga_df = None
            self._neg_cells = []
            self._total_cells = []
            self._nh_neg_cells = []
            with contextlib.suppress(tk.TclError):
                self.tree.delete(*self.tree.get_children(""))
            apply_cell_tag(self.tree, "neg_cell", [])
            apply_cell_tag(self.tree, "total_cell", [])
            self._render_noharga()
            self.status_var_label.set("Belum ada data.")
            with contextlib.suppress(Exception):
                self._total_var.set("")
            return
        if self._busy:
            self._pending = True
            return
        self._busy = True
        self._dirty = False          # clear saat refresh berjalan (pola 48-e)
        data = self.data
        h = self.tanggal_h
        gen = self._render_gen
        # v3.9.72 — FIX 1 (task 2-b): filter ⧩ + materialisasi baris
        # pindah ke WORKER (pola deviasi_view._refresh — capture `st` di
        # awal job; sub-tab Tanpa Harga & heading tetap di main thread).
        # Dulu _render_rows menyaring pandas + loop format per resto di
        # MAIN thread (satu-satunya view yang masih begitu): blokir
        # 50-150ms+ per klik filter/KATEGORI + LoadingOverlay tak sempat
        # menutup jalur itu.
        st = {
            "col_sel": {c: s for c, s in self._col_sel.items()
                        if s is not None},
        }

        def work():
            result = self._compute_resto(data, h)
            return self._prepare_rows(result, st, h)

        def done(payload):
            if gen != self._render_gen:
                self._busy = False
                if self._pending:
                    self._pending = False
                    self._refresh()
                return
            self._render_rows(payload)

        def on_error(err):
            self._busy = False
            self._pending = False
            self.status_var_label.set(
                f"⚠ Gagal menghitung nominal per resto: {err}")

        run_async(self, work, done, overlay=self.overlay,
                  loading_text="Menghitung nominal per resto…",
                  on_error=on_error, sync=sync)


    def _render_rows(self, payload: dict):
        """v3.9.72 — FIX 1 (task 2-b): hanya sentuhan WIDGET — populasi
        tree dari payload worker (items/status/chip/sel minus dihitung
        _prepare_rows di worker). Sub-tab 'Tanpa Harga' tetap dirender
        di sini (frame global dihitung _compute_resto)."""
        if self._insert_cancel is not None:
            self._insert_cancel()
            self._insert_cancel = None
        # v3.9.72 — FIX 6: simpan posisi scroll+seleksi SEBELUM delete
        # (rebuild karena filter/KATEGORI/H); dipulihkan di
        # _render_done / _render_done_guard (kedua jalur keluar).
        self._view_snap = snapshot_tree_view(self.tree)
        self.tree.delete(*self.tree.get_children(""))
        self._close_detail_wins()    # data baru → popup rincian basi
        self._neg_cells = []
        self._total_cells = []
        # v3.9.45 — kolom dinamis 'Lalu <label>' per bulan file deviasi
        # (multi-file ⚖ Komparasi): sinkronkan dulu SEBELUM heading
        # (heading kolom baru baru bisa dipasang).
        self._ensure_tree_columns()

        # heading dinamis mengikuti TANGGAL H
        self.tree.heading(
            "Nominal Deviasi",
            text=f"Nominal Deviasi (H={self.tanggal_h})")
        # v3.9.41 — heading lalu menyebut MINGGU pembanding ter-cocok;
        # v3.9.45 — multi-bulan: bulan utama + label bulan ≥2 di
        # heading kolom dinamis (label bulan + minggu masing-masing).
        _lab0 = (self._lalu_frames[0][0]
                 if self._lalu_frames else None)
        self.tree.heading(
            "Nominal Deviasi Bulan Lalu",
            text=("Nominal Deviasi Bulan Lalu"
                  + (f" · {_lab0}" if _lab0 else "")
                  + (f" ({self._lalu_week})" if self._lalu_week else "")))
        for _cid, _lab, _wk in self._lalu_extra:
            self.tree.heading(
                _cid,
                text=_cid + (f" ({_wk})" if _wk else ""))
        if getattr(self, "header_filters", None) is not None:
            self.header_filters.refresh_icons()
        # v3.9.63 — render ANAK TAB 'Tanpa Harga' GLOBAL di sini (SEBELUM
        # cabang kosong): frame dihitung _compute_resto dari data mentah
        # — tak tergantung hasil/filter kategori tabel utama, jadi tetap
        # dirender walau tabel utama kosong/terfilter habis.
        self._render_noharga()

        self._neg_cells = payload.get("neg_cells", [])
        self._total_cells = payload.get("total_cells", [])
        self.status_var_label.set(payload.get("status", ""))
        with contextlib.suppress(Exception):
            self._total_var.set(payload.get("total_chip", ""))

        # v3.9.72 — jalur kosong (tanpa baris / habis terfilter):
        # items kosong → insert_tree_items memanggil on_done SINKRON,
        # tapi lewat guard supaya tag cell lama juga dilepas
        # (satu pintu keluar — pola 48-e FIX 2/3).
        if not payload.get("items"):
            self._render_done_guard()
            return

        self._insert_cancel = insert_tree_items(
            self.tree, payload["items"], batch=500, on_done=self._render_done)

    def _render_done_guard(self):
        """Jalur hasil-kosong tetap berakhir di render_done (reset
        _busy + proses pending — pola 48-e FIX 2/3 mode Nominal)."""
        # v3.9.72 — FIX 6: pulihkan scroll+seleksi (yview fraction;
        # seleksi difilter ke iid yang masih ada) — jalur kosong juga
        # rebuild, posisi user jangan lompat ke atas.
        restore_tree_view(self.tree, self._view_snap)
        self._view_snap = None
        self._reapply_cell_tags(self.tree)
        # v3.9.55 — F8: auto-fit kolom SEKALI per muat data
        autofit_tree_once(self, self.tree)
        self._busy = False
        if self._pending:
            self._pending = False
            self._pending_sort = None
            self._refresh()
        elif self._pending_sort:
            col, rev = self._pending_sort
            self._pending_sort = None
            self._sort_by(col, reverse=rev)

    def _render_done(self):
        # v3.9.72 — FIX 6: pulihkan scroll+seleksi pasca batch insert
        # (rebuild filter/KATEGORI/H — jangan lompat ke atas di tengah
        # daftar; lalu buang snapshot supaya sort/clone berikutnya bebas).
        restore_tree_view(self.tree, self._view_snap)
        self._view_snap = None
        self._reapply_cell_tags(self.tree)
        # v3.9.55 — F8: auto-fit kolom SEKALI per muat data
        autofit_tree_once(self, self.tree)
        self._busy = False
        if self._pending:
            self._pending = False
            self._pending_sort = None
            self._refresh()
        elif self._pending_sort:
            col, rev = self._pending_sort
            self._pending_sort = None
            self._sort_by(col, reverse=rev)

    def _reapply_cell_tags(self, tree):
        """Pasang ulang tag per-cell (sort/clone = delete+reinsert →
        tag ter-reset; pola mode Nominal).
        v3.9.42 — audit 61-c P1-2: guard non-kosong dihapus (list kosong
        = clear overlay — render tanpa sel minus tidak meninggalkan
        label STALE)."""
        if not self._cell_tags:
            return
        apply_cell_tag(tree, "neg_cell", self._neg_cells)
        apply_cell_tag(tree, "total_cell", self._total_cells)

    # =========================================================================
    # v3.11.56 — U2: DEEP-LINK (context menu utama + pintu anak tab)
    # =========================================================================
    def _on_context_menu(self, event):
        """v3.11.56 — U2: klik-kanan baris resto → menu deep-link "Buka
        di 📦 Deviasi GR" (filter kolom Resto saja — barang=None; pola
        menu popup InDetailPopup). Baris TOTAL dilewati."""
        if self._go_to_deviasi is None:
            return
        tree = event.widget
        iid = tree.identify_row(event.y)
        if not iid or iid == "row_total":
            return
        try:
            if iid not in tree.selection():
                tree.selection_set(iid)
            resto = str(tree.set(iid, "Resto")).strip()
        except tk.TclError:
            return
        if not resto:
            return
        menu = tk.Menu(tree, tearoff=0)
        menu.add_command(
            label=f"🔎 Buka resto {resto[:32]} di 📦 Deviasi GR",
            command=lambda: self._go_to_deviasi(resto, None))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    # =========================================================================
    # DOUBLE-CLICK → POPUP (rincian per resto / tanpa harga)
    # =========================================================================
    def _on_double_click(self, event):
        tree = event.widget
        try:
            # FIX 6d2-04 — resolve baris dari POSISI KLIK (identify_row),
            # bukan selection(): double-click di AREA KOSONG di bawah
            # baris terakhir TIDAK mengubah seleksi Tk → kode lama memakai
            # seleksi LAMA → popup resto SEBELUMNYA terbuka 'dari kotak
            # kosong' (parity in_selisih_view._on_double_click /
            # InDetailPopup). getattr: pemanggil programatik/test bisa
            # mengirim event tanpa posisi → fallback seleksi (perilaku
            # lama utuh utk jalur tanpa koordinat).
            _y = getattr(event, "y", None)
            iid = tree.identify_row(_y) if _y is not None else None
            if _y is not None and not iid:
                return          # klik area kosong — jangan buka popup basi
            if iid is None:
                sel = tree.selection()
                if not sel:
                    return
                iid = sel[0]
            # v3.9.63 — cabang kolom 'Tanpa Harga' DIHAPUS (kolomnya tak
            # ada lagi; daftar tanpa harga kini anak tab 'Tanpa Harga').
            # Baris TOTAL → tanpa popup (dulu: sel Tanpa Harga TOTAL →
            # popup SEMUA resto).
            if iid == "row_total":
                return
            resto = str(tree.set(iid, "Resto"))
        except tk.TclError:
            return
        self._show_resto_popup(resto)

    def _close_detail_wins(self):
        # v3.9.42 — iterasi COPY: binding <Destroy> (cleanup manual)
        # menghapus elemen dari list SAAT destroy → iterasi list asli
        # langsung = RuntimeError 'list changed size during iteration'.
        for w in list(self._detail_wins):
            with contextlib.suppress(tk.TclError):
                w.destroy()
        self._detail_wins = []

    def _lalu_map(self) -> dict:
        """v3.9.36 — peta (_resto_norm, _bahan_norm) → baris frame
        Bulan Lalu (snapshot self._lalu_df).
        K-2/T-4 FIX — kunci kini BER-SATUAN (_resto_norm, _bahan_norm,
        satuan): barang multi-satuan (GR+PCS) punya SATU entri per
        satuan (baris sekarang GR & PCS tidak lagi mencocokkan rekaman
        lalu yang sama → tidak terhitung 2× di TOTAL).
        PERF 6d2 (audit 6-d2) — dibangun VEKTOR (zip kolom +
        to_dict("records")), bukan `iloc` per baris: pembuatan Series per
        baris ~100ms @5.000 baris di MAIN thread SETIAP popup rincian
        dibuka (file deviasi multi-bulan nyata 10-30 ribu baris → ratusan
        ms). Kontrak konsumen identik: nilai = baris ber-.get kolom (dict
        record, bukan Series — konsumen hanya memanggil
        .get("Nominal Lalu") / cek None); kunci ganda: baris TERAKHIR
        menang (identik semantik loop lama)."""
        lalu = self._lalu_df
        if lalu is None or lalu.empty:
            return {}
        keys = zip(lalu["_resto_norm"].astype(str).tolist(),
                   lalu["_bahan_norm"].astype(str).tolist(),
                   lalu["Satuan"].map(_norm_sat_lalu).tolist())
        return dict(zip(keys, lalu.to_dict("records")))

    def _lalu_maps(self) -> list:
        """v3.9.45 — list peta (_resto_norm, _bahan_norm, satuan) → baris
        frame Bulan Lalu PER BULAN (index 0 = bulan utama self._lalu_df;
        index berikut = bulan ≥2 self._lalu_frames[1:]) — popup rincian
        multi-bulan.
        K-2/T-4 FIX — kunci BER-SATUAN (mirror _lalu_map).
        PERF 6d2 (audit 6-d2) — vektor per frame (lihat _lalu_map)."""
        maps = []
        for _lab, _fr in self._lalu_frames:
            m = {}
            if _fr is not None and not _fr.empty:
                keys = zip(_fr["_resto_norm"].astype(str).tolist(),
                           _fr["_bahan_norm"].astype(str).tolist(),
                           _fr["Satuan"].map(_norm_sat_lalu).tolist())
                m = dict(zip(keys, _fr.to_dict("records")))
            maps.append(m)
        return maps

    @staticmethod
    def _lalu_fb_map_from(frame) -> dict:
        """K-2/T-4 FALLBACK — peta {(resto_norm, bahan_norm): baris} dari
        frame lalu, HANYA utk pasangan ber-PERSIS-SATU satuan: menopang
        lookup popup saat satuan FILE ≠ satuan data sekarang (drift
        rename KG↔GR antar bulan / file tanpa kolom Satuan). Pasangan
        multi-satuan TIDAK dimasukkan (ambigu — kunci eksak satuan
        wajib mengenai)."""
        if frame is None or frame.empty:
            return {}
        rn = frame["_resto_norm"].astype(str).tolist()
        bn = frame["_bahan_norm"].astype(str).tolist()
        sn = frame["Satuan"].map(_norm_sat_lalu).tolist()
        fb_ok = lalu_fallback_keys(zip(rn, bn, sn))
        return {(r, b): rec for (r, b), rec in zip(
            zip(rn, bn), frame.to_dict("records")) if (r, b) in fb_ok}

    def _lalu_fb_map(self) -> dict:
        """K-2/T-4 FALLBACK utk bulan utama (mirror _lalu_map)."""
        return self._lalu_fb_map_from(self._lalu_df)

    def _lalu_fb_maps(self) -> list:
        """K-2/T-4 FALLBACK per bulan (mirror _lalu_maps — index paritas)."""
        return [self._lalu_fb_map_from(_fr) for _lab, _fr
                in self._lalu_frames]

    def _show_resto_popup(self, resto: str):
        """Popup RINCIAN PER ITEM utk satu resto (double-click baris) —
        v3.9.36 5 kolom (user: "Nama resto, nama barang, Kuantiti
        deviasi, Nominal deviasi Sekarang, Nominal deviasi bulan lalu").
        Data = self._pairs_df (sekarang) + self._lalu_df (bulan lalu —
        snapshot compute terakhir, read-only).
        v3.9.45 — MULTI-BULAN: + SATU KOLOM 'Lalu <label>' per bulan
        file deviasi ≥2 (user: "support buat multiple file deviasi buat
        compare dengan beberapa bulan lalu") — popup = pembanding per
        barang lintas beberapa bulan sekaligus."""
        pairs = self._pairs_df
        if pairs is None or pairs.empty:
            return
        sub = pairs[pairs["Resto"].astype(str) == str(resto)].copy()
        if sub.empty:
            return
        lalu_map = self._lalu_map()
        # K-2/T-4 FALLBACK — peta (resto, barang) pasangan satu-satuan
        # (drift satuan file↔sekarang; mirror _assign_lalu_column)
        lalu_fb = self._lalu_fb_map()
        # v3.9.45 — peta per bulan ≥2 (kolom dinamis popup)
        _maps_extra = self._lalu_maps()[1:]
        _fb_extra = self._lalu_fb_maps()[1:]
        _extra_cols = [(cid, 150, "e")
                       for cid, lab, wk in self._lalu_extra]

        win = tk.Toplevel(self)
        win.title(f"Nominal Deviasi — {resto} (H={self.tanggal_h})")
        self._detail_wins.append(win)
        win.protocol("WM_DELETE_WINDOW", win.destroy)
        # v3.9.42 — audit 61-b P3: popup ditutup manual → buang dari
        # _detail_wins (dulu referensi + closure df tertahan sampai
        # refresh berikutnya) + Esc menutup (pola popup lain).
        win.bind("<Destroy>", lambda _e, _w=win: (
            _w in self._detail_wins and self._detail_wins.remove(_w)),
            add="+")
        win.bind("<Escape>", lambda _e, _w=win: _w.destroy())
        with contextlib.suppress(tk.TclError):
            win.transient(self.winfo_toplevel())
        # v3.9.59 — FIX 2e-10: MODAL (grab_set) — paritas popup
        # drill-down tab lain (InDetailPopup in_selisih / deviasi_popup /
        # DetailsPopup semua grab). Dulu non-modal → jendela utama
        # tetap interaktif saat popup terbuka + popup ganda menumpuk;
        # destroy melepas grab otomatis.
        with contextlib.suppress(tk.TclError):
            win.grab_set()

        body = tk.Frame(win, bg=C_BG)
        body.pack(fill="both", expand=True)

        head = tk.Frame(body, bg=C_CARD)
        head.pack(fill="x")
        tk.Label(head, text=f"Rincian per barang — resto {resto} · "
                            f"TANGGAL H {self.tanggal_h}",
                 bg=C_CARD, fg=C_HEADER, font=font(10, "bold")).pack(
            side="left", padx=10, pady=8)
        # v3.9.41 — minggu pembanding file lalu DISEBUT (user: "sesuaikan
        # week nya" — supaya jelas minggu mana yang dibandingkan).
        _wk_txt = (f" · minggu {self._lalu_week} (ter-cocok H)"
                   if self._lalu_week else "")
        tk.Label(head,
                 text="Sekarang = Harga 41.09 × Deviasi (H) · Bulan Lalu "
                      f"= nilai RESMI file deviasi{_wk_txt}",
                 bg=C_CARD, fg=C_TEXT_MUTED, font=font(8)).pack(
            side="right", padx=10)

        # v3.9.45 — kolom popup = BASIS + kolom dinamis per bulan ≥2
        # (heading menyebut label bulan + minggu ter-cocok masing2).
        _popup_cols = list(POPUP_COLUMNS) + _extra_cols
        col_ids = [c[0] for c in _popup_cols]
        tree = ttk.Treeview(body, columns=col_ids, show="headings",
                            selectmode="extended")
        # v3.9.50 — [MINOR audit 3-a] choke-point: popup ini dulu TANPA
        # enable_col_resize → tanpa smooth wheel + binding CTRL-zoom
        # tingkat widget (parity 14 call site tree lain).
        enable_col_resize(tree)
        # v3.9.41 — tombol ⛶/↺ (user: "pop up ... kurang besar dan
        # lebar") — setelah tree dibuat (command men-reference tree).
        _popup_head_buttons(head, win, tree, _popup_cols)
        # v3.11.3 — 💾 Export Excel di POPUP (user: "tab nominal deviasi
        # bisa export jga waktu pop up") — LATE-BINDING: payload dibaca
        # dari win._export_payload SAAT KLIK (dilekatkan SETELAH seluruh
        # baris selesai dibangun di bawah — tombol tak membekukan
        # snapshot saat konstruksi).
        GhostButton(head, text="💾 Export Excel",
                    command=lambda _w=win: self._on_popup_export_excel(_w)
                    ).pack(side="right", padx=(6, 0))
        for col_name, width, anchor in _popup_cols:
            tree.column(col_name, width=width, minwidth=34,
                        anchor=anchor)
            # v3.11.14 — heading ikut anchor kolom (pola Excel)
            tree.heading(col_name, text=col_name, anchor=anchor)
        for _cid, _lab, _wk in self._lalu_extra:
            # v3.11.14 — heading ikut anchor kolom (pola Excel)
            tree.heading(_cid, text=_cid + (f" ({_wk})" if _wk else ""),
                         anchor="e")
        tree.tag_configure("evenrow", background="#ffffff")
        tree.tag_configure("oddrow", background="#f8fafc")
        tree.tag_configure("negative", foreground="#dc2626")
        tree.tag_configure("neg_cell", foreground="#dc2626")
        tree.tag_configure("total", background="#e2e8f0",
                           foreground="#0f172a")
        tree.tag_configure("total_cell", background="#e2e8f0",
                           foreground="#0f172a")

        neg_cells = []
        total_cells = []
        items = []
        # v3.11.3 — baris export MENTAH (paralel loop items — 💾 popup)
        export_rows = []
        sub = sub.reset_index(drop=True)
        _nolalu = 0
        # v3.23.5 — AUDIT FIX 1-g#2 (deep audit): FALLBACK satuan-drift
        # dibatasi ke pasangan SEKARANG ber-PERSIS-SATU satuan (mirror
        # lingkup _assign_lalu_column engine): pasangan multi-satuan
        # (GR+PCS dua baris) dulu menarik rekaman lalu SATU-satuan VIA
        # fallback PADA KEDUA baris → baris PCS cocok eksak + baris GR
        # cocok fallback = rekaman yang sama TERHITUNG 2× di TOTAL
        # popup (tabel kolom menampilkan 1× — popup ≠ tabel utk resto
        # yang sama).
        _sat_n = {}
        for _i in range(len(sub)):
            _rb = (_norm_resto_lalu(resto),
                   _norm_name_lalu(sub.iloc[_i]["Nama Barang"]))
            _sat_n[_rb] = _sat_n.get(_rb, 0) + 1
        _single_rb = {rb for rb, n in _sat_n.items() if n == 1}
        # v3.9.45 — Σ per bulan ≥2 (hanya pasangan yang TAMPIL — join
        # kiri dari pasangan sekarang, pola TOTAL LALU utama)
        totals_extra = [0.0] * len(_maps_extra)
        for i in range(len(sub)):
            row = sub.iloc[i]
            nom = row.get("Nominal")
            # pasangan Bulan Lalu — kunci ternormalisasi (pola join
            # komparasi: '1030.BDGSET' ↔ 'BDGSET'); K-2/T-4 FIX —
            # BER-SATUAN: baris satuan (GR/PCS) mencocokkan rekaman lalu
            # SATUANNYA sendiri (dulu kedua baris satuan mencocokkan
            # rekaman (resto, barang) yang sama).
            _key_l = (_norm_resto_lalu(resto),
                      _norm_name_lalu(row["Nama Barang"]),
                      _norm_sat_lalu(row["Satuan"]))
            lrow = lalu_map.get(_key_l)
            if lrow is None and _key_l[:2] in _single_rb:
                # K-2/T-4 FALLBACK — satuan file ≠ satuan sekarang →
                # kunci (resto, barang) bila tak ambigu (satu satuan
                # KEDUA sisi — v3.23.5: pasangan sekarang multi-satuan
                # TIDAK boleh fallback, lihat precompute _single_rb)
                lrow = lalu_fb.get(_key_l[:2])
            nom_lalu = lrow.get("Nominal Lalu") if lrow is not None \
                else None
            if lrow is None:
                _nolalu += 1
            # nilai per bulan ≥2 + akumulasi total popup
            vals_extra = []
            for _mi, _m in enumerate(_maps_extra):
                _r = _m.get(_key_l)
                if _r is None and _key_l[:2] in _single_rb:
                    _r = _fb_extra[_mi].get(_key_l[:2]) \
                        if _mi < len(_fb_extra) else None
                _v = _r.get("Nominal Lalu") if _r is not None else None
                vals_extra.append(_v)
                try:
                    if _v is not None and not pd.isna(_v):
                        totals_extra[_mi] += float(_v)
                except (TypeError, ValueError):
                    pass
            values = (
                str(resto), str(row["Nama Barang"]),
                fmt_nominal_cell(row.get("Qty Deviasi", 0)),
                # v3.9.51 — kolom nominal popup → Currency Rp (Qty tetap
                # format kuantitas).
                fmt_rp_cell(nom),
                fmt_rp_cell(nom_lalu),
            ) + tuple(fmt_rp_cell(v) for v in vals_extra)
            tags = ["evenrow" if i % 2 == 0 else "oddrow"]
            nom_v = None
            try:
                if nom is not None and not pd.isna(nom):
                    nom_v = float(nom)
            except (TypeError, ValueError):
                nom_v = None
            noml_v = None
            try:
                if nom_lalu is not None and not pd.isna(nom_lalu):
                    noml_v = float(nom_lalu)
            except (TypeError, ValueError):
                noml_v = None
            _neg_any = ((nom_v is not None and nom_v < 0)
                        or (noml_v is not None and noml_v < 0))
            if self._cell_tags:
                if nom_v is not None and nom_v < 0:
                    neg_cells.append(
                        (f"row_{i}", "Nominal Deviasi Sekarang"))
                if noml_v is not None and noml_v < 0:
                    neg_cells.append(
                        (f"row_{i}", "Nominal Deviasi Bulan Lalu"))
                for _j, _ev in enumerate(vals_extra):
                    _evf = None
                    try:
                        if _ev is not None and not pd.isna(_ev):
                            _evf = float(_ev)
                    except (TypeError, ValueError):
                        _evf = None
                    if _evf is not None and _evf < 0:
                        neg_cells.append(
                            (f"row_{i}", _extra_cols[_j][0]))
                        _neg_any = True
            elif _neg_any:
                tags.append("negative")
            items.append(("", f"row_{i}",
                          {"values": values, "tags": tuple(tags)}))
            # v3.11.3 — baris export MENTAH paralel (bukan string format
            # ID/'Rp' — angka bisa dihitung ulang di Excel; None/NaN →
            # sel KOSONG oleh writer — paritas export v3.11.2).
            export_rows.append(
                [str(resto), str(row["Nama Barang"]),
                 row.get("Qty Deviasi", 0), nom, nom_lalu]
                + list(vals_extra))

        total_nom = float(sub["Nominal"].dropna().sum()) \
            if "Nominal" in sub.columns else 0.0
        # Σ Bulan Lalu hanya pasangan yang TAMPIL di popup ini (join
        # kiri dari pasangan sekarang — pasangan file-tak-match tak
        # ditarik; skipna seperti TOTAL sekarang).
        total_lalu = 0.0
        for i in range(len(sub)):
            # K-2/T-4 FIX — kunci BER-SATUAN: tiap baris satuan sekarang
            # menarik nominal lalu satuanNYA → TOTAL menjumlah tiap baris
            # satuan TEPAT SEKALI (dulu baris GR & PCS pasangan multi-
            # satuan mencocokkan rekaman (resto, barang) yang sama →
            # nominal lalu terhitung 2×).
            _rb_i = (_norm_resto_lalu(resto),
                     _norm_name_lalu(sub.iloc[i]["Nama Barang"]))
            lrow = lalu_map.get(
                (_rb_i[0], _rb_i[1],
                 _norm_sat_lalu(sub.iloc[i]["Satuan"])))
            if lrow is None and _rb_i in _single_rb:
                # K-2/T-4 FALLBACK — drift satuan (satu-satuan tak
                # ambigu KEDUA sisi — v3.23.5 guard _single_rb)
                lrow = lalu_fb.get(_rb_i)
            if lrow is not None:
                v = lrow.get("Nominal Lalu")
                try:
                    if v is not None and not pd.isna(v):
                        total_lalu += float(v)
                except (TypeError, ValueError):
                    pass
        items.append(("", "row_total", {
            "values": ("TOTAL", "", "",
                       fmt_rp_cell(total_nom),
                       fmt_rp_cell(total_lalu))
            + tuple(fmt_rp_cell(v) for v in totals_extra),
            "tags": ("total",)}))
        for c in col_ids:
            total_cells.append(("row_total", c))
        # v3.11.3 — baris TOTAL export (MENTAH): Σ qty + Σ nominal kolom
        # yang tampil (skipna — pola TOTAL UI; tabel UI menampilkan kolom
        # qty TOTAL kosong, export menyertakan Σ qty supaya bisa dihitung
        # — transparan kontrak TOTAL mode 💰 v3.11.2).
        try:
            _tot_qty = float(pd.to_numeric(
                sub["Qty Deviasi"], errors="coerce").fillna(0).sum())
        except (KeyError, TypeError, ValueError):
            _tot_qty = 0.0
        export_rows.append(["TOTAL", None, _tot_qty, total_nom,
                            total_lalu] + list(totals_extra))

        vsb = ttk.Scrollbar(body, orient="vertical", command=tree.yview)
        # v3.9.42 — audit 61-b P2: + SCROLLBAR HORIZONTAL — total lebar
        # kolom bisa melebihi jendela saat dikecilkan (dulu kolom
        # Keterangan/kanan TERPOTONG tanpa cara melihatnya).
        wrap = tk.Frame(body, bg=C_BG)
        hsb = ttk.Scrollbar(wrap, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vsb.set,
                       xscrollcommand=hsb.set)
        hsb.pack(side="bottom", fill="x")
        tree.pack(side="top", fill="both", expand=True)
        wrap.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        enable_multi_select(tree)   # Ctrl+A + Ctrl+C TSV

        insert_tree_items(tree, items, batch=500, on_done=lambda: (
            apply_cell_tag(tree, "neg_cell", neg_cells),
            apply_cell_tag(tree, "total_cell", total_cells)))

        foot = tk.Frame(body, bg=C_CARD)
        foot.pack(fill="x")
        n_no = int(sub["Nominal"].isna().sum()) \
            if "Nominal" in sub.columns else 0
        foot_txt = (f"{len(sub)} barang · {fmt_int_id(n_no)} tanpa harga · "
                    f"TOTAL SEKARANG {fmt_rp_cell(total_nom)} · "
                    f"TOTAL BULAN LALU {fmt_rp_cell(total_lalu)}")
        if self._lalu_week:
            foot_txt += f" · Lalu: minggu {self._lalu_week} (ter-cocok H)"
        # v3.9.45 — total per bulan ≥2 di footer popup
        for _mi, (_cid, _lab, _wk) in enumerate(self._lalu_extra):
            foot_txt += (f" · {_lab} "
                         f"{fmt_rp_cell(totals_extra[_mi])}")
        if not self._lalu_loaded:
            foot_txt += " · file deviasi belum dimuat (klik 📂 di tab ⚙️ Config)"
        elif _nolalu:
            foot_txt += (f" · {fmt_int_id(_nolalu)} barang tanpa "
                         "pasangan di file")
        tk.Label(foot, text=foot_txt,
                 bg=C_CARD, fg=C_HEADER, font=font(8, "bold")).pack(
            side="left", padx=10, pady=6)
        # v3.9.59 — FIX 2f-13: 'Tutup (Esc)' (kanon — popup ini bind
        # <Escape>; 'Tutup' polos menyembunyikan shortcut).
        GhostButton(foot, text="Tutup (Esc)", command=win.destroy).pack(
            side="right", padx=10, pady=4)

        # v3.11.3 — payload EXPORT popup (dibaca tombol 💾 saat KLIK —
        # late-binding): kolom PERSIS heading tree (kolom dinamis bulan
        # ≥2 ber-minggu ikut — mirror tree.heading di atas), baris nilai
        # MENTAH + TOTAL, meta 5 baris (SUMBER/RESTO/TANGGAL H/BULAN
        # LALU/MINGGU PEMBANDING) + note = foot_txt (paritas footer).
        _lalu_lab = (self._lalu_frames[0][0]
                     if self._lalu_frames else None)
        win._export_payload = {
            "resto": str(resto),
            "cols": ([c[0] for c in POPUP_COLUMNS]
                     + [_cid + (f" ({_wk})" if _wk else "")
                        for _cid, _lab, _wk in self._lalu_extra]),
            "rows": export_rows,
            "meta": [
                ("SUMBER", ("Nominal Deviasi — popup Rincian per Resto "
                            "(Harga 41.09 × Deviasi H)")),
                ("RESTO", str(resto)),
                ("TANGGAL H", str(self.tanggal_h)),
                ("BULAN LALU", str(_lalu_lab) if _lalu_lab else "-"),
                ("MINGGU PEMBANDING",
                 (f"{self._lalu_week} (ter-cocok H)"
                  if self._lalu_week else "-")),
            ],
            "note": foot_txt,
        }

        # v3.9.41 — ukuran BESAR (±94%×88% layar; dulu maks 1000×560)
        # + kolom diskala memenuhi lebar jendela + re-scale saat resize
        # (user: "pop up tab nominal deviasi ada bug kurang besar dan
        # lebar")
        # v3.9.42 — minsize DI-CLAMP ke geometri layar (audit 61-b P3:
        # minsize 900 di layar <960 melebarkan jendela MELAMPAUI layar).
        _w41, _h41 = _popup_geometry(win)
        _scale_popup_columns(tree, _popup_cols, _w41 - 36)
        _bind_popup_rescale(win, tree, _popup_cols)
        win.minsize(min(900, _w41), min(420, _h41))
        win.focus_set()

    # ---------------------------------------------------------------------
    # v3.11.3 — 💾 EXPORT EXCEL POPUP RINCIAN (user: "tab nominal
    # deviasi bisa export jga waktu pop up") — pola export v3.11.2
    # "SESUAI TAMPILAN" diterapkan ke POPUP per resto: kolom dinamis
    # bulan ≥2 ber-minggu ikut, angka mentah, minus merah kurung
    # (number-format [Red] writer), baris TOTAL ditebalkan, atomik.
    # ---------------------------------------------------------------------

    @staticmethod
    def _popup_resto_filename(resto) -> str:
        """Komponen nama file dari nama resto — disanitasi (karakter
        selain alfanumerik/._- → '_' + strip '_' tepi) supaya aman
        lintas OS; resto nyata '1001.MLGPAR' tetap terbaca."""
        return ("".join(ch if (ch.isalnum() or ch in "._-") else "_"
                       for ch in str(resto)).strip("_") or "resto")

    def _on_popup_export_excel(self, win):
        """v3.11.3 — Export POPUP RINCIAN per resto SESUAI TAMPILAN
        (user: "tab nominal deviasi bisa export jga waktu pop up"):
        kolom = heading popup (kolom dinamis bulan ≥2 ber-minggu ikut);
        urutan + baris = persis popup; baris TOTAL di ekor (ditebalkan
        writer + Σ qty). Guard pola FIX 6c-03: popup tanpa payload/baris
        → WARNING (bukan file dialog diam-diam)."""
        payload = getattr(win, "_export_payload", None) or {}
        if not payload.get("rows"):
            messagebox.showwarning(
                "Export",
                "Popup belum punya baris rincian untuk diekspor.",
                parent=win)
            return
        resto = str(payload.get("resto") or "resto")
        stamp = datetime.now().astimezone().strftime("%Y%m%d_%H%M")
        # v3.9.59 (pola 2f-10): nama file default ber-stempel + resto
        # disanitasi (karakter path → '_').
        filepath = filedialog.asksaveasfilename(
            title="Simpan Rincian Nominal Deviasi (sesuai tampilan)",
            defaultextension=".xlsx",
            filetypes=[("Excel files", "*.xlsx"), ("All files", "*.*")],
            initialfile=(f"nominal_deviasi_popup_"
                         f"{self._popup_resto_filename(resto)}_"
                         f"{stamp}.xlsx"),
            parent=win,
        )
        if not filepath:
            return
        self._do_popup_export_excel(win, filepath)

    def _do_popup_export_excel(self, win, filepath: str):
        """Inti export popup — dipisah dari _on_popup_export_excel supaya
        bisa dipanggil langsung oleh test TANPA dialog (pola §88 pivot).
        SINKRON sadar (bukan run_async): baris per-resto TERBATAS (popup
        = satu resto — export cepat) + overlay loading milik jendela
        utama TIDAK TERLIHAT di belakang popup modal (grab_set v3.9.59)
        — jadi pekerjaan dijalankan seketika + umpan balik messagebox
        ber-parent popup."""
        # lazy import — hindari circular import (pola §88 view lain).
        from .export_sheets import _is_file_locked_error, write_table_display_sheet
        payload = getattr(win, "_export_payload", None) or {}
        rows = [list(r) for r in (payload.get("rows") or [])]
        cols = [str(c) for c in (payload.get("cols") or [])]
        if not rows or not cols:
            messagebox.showwarning(
                "Export", "Popup belum punya baris rincian untuk "
                "diekspor.", parent=win)
            return
        resto = str(payload.get("resto") or "resto")
        widths = {"Nama Resto": 14, "Nama Barang": 32,
                  "Kuantiti Deviasi": 14,
                  "Nominal Deviasi Sekarang": 18,
                  "Nominal Deviasi Bulan Lalu": 18}
        # kolom dinamis bulan ≥2 (heading ber-minggu — panjang).
        for _h in cols[5:]:
            widths[_h] = 18
        try:
            n = write_table_display_sheet(
                filepath, "Rincian Nominal Deviasi", cols, rows,
                meta_rows=(payload.get("meta") or []),
                widths=widths,
                # baris TOTAL (terakhir) ditebalkan + fill lembut.
                bold_last_rows=1,
                note=payload.get("note") or None)
        except Exception as e:
            # v3.16.0 — FIX (audit V3 U-9): file terkunci (masih dibuka
            # Excel) dulu tampil exception mentah English — kini pesan
            # Indonesia yang actionable (mirror app._export_excel 2f-09).
            if _is_file_locked_error(e):
                messagebox.showerror(
                    "Export Gagal",
                    "File sedang dibuka (Excel?) — tutup dulu lalu "
                    f"ulangi.\n\nPath: {filepath}", parent=win)
            else:
                messagebox.showerror(
                    "Export Gagal", f"Tidak bisa export:\n{e}",
                    parent=win)
            return
        if not n:
            messagebox.showwarning(
                "Export", "Tidak ada baris rincian untuk diekspor.",
                parent=win)
            return
        messagebox.showinfo(
            "Export Berhasil",
            (f"Rincian Nominal Deviasi — resto {resto} "
             f"({fmt_int_id(n)} baris termasuk TOTAL)\n"
             f"di-export ke:\n{filepath}"),
            parent=win)


    # =========================================================================
    # TOOLBAR TABEL
    # =========================================================================
    def _auto_fit(self):
        auto_fit_columns(self.tree)

    def _maximize(self):
        def filter_setup(new_tree):
            def _after_filter(t=new_tree):
                self._pin_total_row(t)
                self._reapply_cell_tags(t)

            attach_clone_filters(
                new_tree, self._result_cols(),
                get_values=lambda c: self._col_values(c),
                on_after_filter=_after_filter)

        return open_tree_maximized(
            self.tree, "Nominal Deviasi per Resto",
            setup_tags=lambda t: self._setup_tags(t),
            on_filter_setup=filter_setup,
            on_render_done=self._reapply_cell_tags)
