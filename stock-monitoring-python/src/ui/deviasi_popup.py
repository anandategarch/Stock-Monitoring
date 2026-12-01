"""
deviasi_popup.py — Popup ringkas per tanggal utk tab Deviasi GR/PCS
(dibuka dengan double-click baris; judul = Nama Barang + Nama Resto).

Kolom: Tanggal · SO · Saldo Akhir · Deviasi (= SO − Saldo Akhir) ·
COM · ACR · Avg COM · Avg ACR · IN · Barang Masuk · Nomor · Nomor PO.
(v3.19.2 — kolom "Keterangan PO" DIHAPUS — user: "pop up di tab
pivot kolom keterangan PO hapus aja. POP up di tab deviasi gr dan pcs
kolom keternagan PO juga hapus aja ya, hapus juga dead code nya".)

- Semua angka difilter SATUAN baris yang diklik (GR atau non-GR).
- COM = pemakaian harian aktual: com(t) = so_prev(t) + IN(t) − BK(t) −
  SO(t); tanggal 1 memakai SALDO AWAL pasangan bila ada (formula
  identik baris 6.PEMAKAIAN tab Pivot/Laporan).
- ACR = pemakaian sistem (9.ACR) per tanggal; Avg COM / Avg ACR
  (rata-rata t=1..H−1) hanya diisi di baris Tanggal H.
- Nomor = dokumen IN per tanggal (IT. = pemindahan 42.05, RI. =
  penerimaan 32.24; >1 digabung koma, didedup + diurut); Nomor PO =
  pesanan pembelian baris 4.IN.
- Barang Masuk = Σ qty 5.BARANG MASUK (rekap resto) per tanggal —
  pembanding langsung IN sistem vs BM rekap (formula pivot
  7.Selisih IN = BM − IN; pola popup Pivot v3.13.2), satuan-scoped
  seperti kolom lain; tanpa baris BM → kosong, BM 0 terekam → '-'.
- Baris Tanggal H diberi latar #fef3c7; tanggal bulan lalu berlabel
  '25•' (urut kronologis 25•…31• lalu 1…31); minus merah per-cell.
- v3.18.5 — MARK TANGGAL KEJADIAN SHIFT (popup dibuka dari tab 🚨 Radar
  Anomali — user: "waktu pop up muncul di tab radar anomali kasih
  tanda dong di bagian tanggal nya yang terpicu nya mungkin warna gitu
  biar aku langsung lihat oh dari tanggal ini kelihata anomali nya"):
  mark_tgl (tgl_shift pasangan) → sel Tanggal diberi prefiks '⚑' +
  latar amber kuat #FDE68A (Tk 8: baris utuh) + keterangan footer —
  tanggal di mana deviasi mulai naik stabil langsung terlihat.
- Ctrl+C salin seleksi TSV · klik-kanan salin sel · Ctrl+F cari.
"""
import tkinter as tk
from tkinter import ttk

import numpy as np
import pandas as pd

from .nominal_common import (  # v3.11.59 — FIX POPUP 42.17: normalisasi
    _norm_name_lalu,  # kunci pasangan peta saldo sistem — KONVENSI
    _norm_resto_lalu,  # identik blok override deviasi_view._compute_pivot
)
from .theme import (
    C_ACCENT_DARK,
    C_ACCENT_SOFT,
    C_BG,
    C_BORDER,
    C_CARD,
    C_HEADER,
    C_TEXT_MUTED,
    font,
    register_find_tags,
)
from .widgets import (
    CELL_TAGS_SUPPORTED,
    FLASH_MS,  # v3.9.59 — fix 2b-07: durasi flash TERSALIN seragam (2500ms)
    AccentButton,
    GhostButton,
    apply_cell_tag,
    auto_fit_columns,
    copy_cell_region_tsv,  # v3.9.59 — 2d-03/2d-05: region sel ala Excel
    copy_tree_selection_tsv,  # v3.9.59 — 2d-03: Ctrl+C multi-baris TSV
    enable_col_resize,
    enable_multi_select,
    fmt_int_id,
    identify_to_column,  # v3.9.59 — 2d-03: posisi display → nama kolom
    install_tree_find_binding,  # v3.9.64 — F-07: Ctrl+F aktif di popup
)

# (column_id, width, anchor) — persis daftar user: saldo akhir, SO, IN,
# deviasi (+ kolom Tanggal sbg sumbu baris; barang & resto di judul).
# v3.9.22 — kolom Nomor (permintaan user: "Pop up di tab Deviasi GR dan
# PCS ada Nomor nya juga Misal IT...... atau RI......"): nomor dokumen
# transaksi IN (IT. = pemindahan 42.05 / RI. = penerimaan 32.24) per
# tanggal — gabungan bila >1 dokumen.
# v3.9.25 — kolom Nomor PO (permintaan user: "tambah kolom nomor po dan
# COM"): nomor pesanan pembelian baris 4.IN per tanggal (pola Nomor) +
# kolom COM (pemakaian harian — formula identik Anomali COM).
# v3.9.22 — kolom Nomor (permintaan user: "Pop up di tab Deviasi GR dan
# PCS ada Nomor nya juga Misal IT...... atau RI......"): nomor dokumen IN
# per tanggal (IT. = pemindahan 42.05, RI. = penerimaan 32.24; >1 dokumen
# digabung koma, didedup + diurut).
# v3.9.25 — kolom Nomor PO (permintaan user: "tambah kolom nomor po dan
# COM"): nomor pesanan pembelian baris 4.IN per tanggal (pola Nomor) +
# kolom COM (pemakaian harian — formula identik Anomali COM).
# v3.9.55 — URUTAN KOLOM (user: "Urutan kolom di pop up deviasi GR dan
# PCS: Tanggal, SO, Saldo Akhir, Deviasi, COM, IN, Nomor, Nomor PO"):
# Tanggal → SO → Saldo Akhir → Deviasi → COM → IN → Nomor → Nomor PO
# (dulu Tanggal, Saldo Akhir, SO, IN, Nomor, Nomor PO, COM, Deviasi).
# v3.11.9 — TIGA kolom baru (user: "popup ... baris key H ... ACR per
# tanggal + Avg COM & Avg ACR (rata-rata 1..H−1) — hanya di baris H"):
# ACR (pemakaian sistem 9.ACR per tanggal) + Avg COM / Avg ACR (diisi
# CUMA di baris Tanggal H — baris lain kosong).
# v3.16.1 — KOLOM "Barang Masuk" (user: "Pada tab deviasi gr dan
# deviasi pcs pop up nya tambahain kolom barang masuk ya"): Σ qty
# JENIS '5.BARANG MASUK' (rekap resto — sumber kolom pivot
# "5.BARANG MASUK" & pengurang formula "7.Selisih IN" = BM − IN) per
# tanggal, disisip tepat di KANAN IN (pola popup Pivot v3.13.2: nilai
# IN sistem vs BM rekap resto bersebelahan, langsung terbanding).
COLUMNS = [
    ("Tanggal", 76, "e"),
    ("SO", 110, "e"),
    ("Saldo Akhir", 110, "e"),
    ("Deviasi", 110, "e"),
    ("COM", 100, "e"),
    ("ACR", 90, "e"),
    ("Avg COM", 92, "e"),
    ("Avg ACR", 92, "e"),
    ("IN", 110, "e"),
    ("Barang Masuk", 100, "e"),
    ("Nomor", 200, "w"),
    ("Nomor PO", 190, "w"),
]

COL_IDS = [c[0] for c in COLUMNS]

_H_ROW_BG = "#fef3c7"   # sama dgn HIGHLIGHT_BG deviasi_view (v3.9.18)

# v3.18.5 — tanda tanggal kejadian shift (popup dari tab 🚨 Radar):
# glyph + latar amber KUAT di sel Tanggal (beda dari latar baris H
# #fef3c7 yang lembut — dua penanda tanggal tak tertukar).
SHIFT_MARK_GLYPH = "⚑"
_SHIFT_TGL_BG = "#FDE68A"   # amber-200
_SHIFT_TGL_FG = "#92400E"   # amber-800

_JENIS_SALDO = "2.SALDO AKHIR"
_JENIS_SO = "1.SO"
_JENIS_IN = "4.IN"

# v3.11.9 — JENIS pemakaian sistem (ACR) — kolom popup baru (mirror
# deviasi_view "9.ACR" / com_analisa).
_JENIS_ACR = "9.ACR"

# v3.16.1 — JENIS qty rekap resto utk kolom popup "Barang Masuk"
# (pengurang formula 7.Selisih IN — mirror details_popup jalur pivot
# v3.13.2 _barang_masuk_map).
_JENIS_BM = "5.BARANG MASUK"

# v3.9.25 — JENIS input formula COM (persis jenis_needed
# laporan_deviasi_view._compute_com_matrix / pivot 6.PEMAKAIAN).
_JENIS_SA = "SALDO AWAL"
_JENIS_BK = "8.BARANG KELUAR"
_COM_JENIS = (_JENIS_SA, _JENIS_SO, _JENIS_IN, _JENIS_BK)

# FIX 6e-PERF (audit 6-e perf note: 95-125 ms SINKRON di main thread per
# double-click @ ~216k baris) — lookup pasangan VEKTOR via factorize
# astype(str) + cache per IDENTITAS objek DataFrame (idiom pipeline
# immutable-copy: semua view menerima objek append1_df yang SAMA → cache
# hit lintas GR/PCS + double-click berturut-turut; guard `is not df` ala
# _cached_data di view — data berganti → cache invalid otomatis).
# Mask lama df[col].astype(str) == value (objek == per ~216k baris ≈
# 10-14 ms × 6-7 panggilan = mayoritas waktu popup) diganti kode int
# (codes == i ≈ 0,1 ms). Hasil IDENTIK: factorize dijalankan ATAS series
# astype(str) → kecocokan string-nya sama persis dgn == versi lama.
# Semua pemanggil (handler double-click / test) berjalan di main thread
# — cache modul tunggal aman.
_PERF_CACHE: dict = {"df": None, "codes": {}, "com_col_keys": None}


def _perf_state(df: pd.DataFrame) -> dict:
    """FIX 6e-PERF — state cache utk objek df ini (reset saat identitas
    berganti)."""
    if _PERF_CACHE["df"] is not df:
        _PERF_CACHE["df"] = df
        _PERF_CACHE["codes"] = {}
        _PERF_CACHE["com_col_keys"] = None
    return _PERF_CACHE


def _col_codes(df: pd.DataFrame, name: str):
    """FIX 6e-PERF — (codes ndarray, {nilai_str: kode}) utk kolom
    astype(str) — di-cache per identitas df."""
    st = _perf_state(df)
    ent = st["codes"].get(name)
    if ent is None:
        s = df[name].astype(str)
        codes, uniques = pd.factorize(s)
        ent = (codes, {v: i for i, v in enumerate(uniques.tolist())})
        st["codes"][name] = ent
    return ent


def _col_code_mask(df: pd.DataFrame, name: str, value) -> np.ndarray:
    """FIX 6e-PERF — mask boolean ndarray kolom == str(value)
    (IDENTIK df[name].astype(str) == str(value), via kode factorize;
    nilai tak ada → semua-False, sama seperti == versi lama)."""
    codes, lut = _col_codes(df, name)
    i = lut.get(str(value))
    if i is None:
        return np.zeros(codes.shape, dtype=bool)
    return codes == i


def _col_isin_mask(df: pd.DataFrame, name: str, values) -> np.ndarray:
    """FIX 6e-PERF — mask boolean ndarray kolom astype(str) ∈ values
    (IDENTIK df[name].astype(str).isin(values))."""
    codes, lut = _col_codes(df, name)
    ids = [lut[v] for v in values if v in lut]
    if not ids:
        return np.zeros(codes.shape, dtype=bool)
    return np.isin(codes, ids)


def _com_col_keys(df: pd.DataFrame) -> list:
    """FIX 6e-PERF — kolom tanggal GLOBAL union 4 JENIS COM (persis
    col_keys _compute_com_series versi lama: sorted set to_numeric
    Tanggal baris 4 JENIS, kunci _chrono_key) — di-cache per identitas
    df (deterministik per data)."""
    st = _perf_state(df)
    if st["com_col_keys"] is None:
        m = _col_isin_mask(df, "JENIS", _COM_JENIS)
        tn = pd.to_numeric(df.loc[m, "Tanggal"], errors="coerce")
        st["com_col_keys"] = sorted(set(tn.dropna().tolist()),
                                     key=_chrono_key)
    return st["com_col_keys"]


class DeviasiPopup(tk.Toplevel):
    """Popup ringkas: nilai kunci per Tanggal utk 1 pasangan (barang, resto).

    v3.20.0 — cek_text: teks CEK MENTAH baris sumber (label gabung
    ' · ' dgn segmen analisa) → kartu 'TEMUAN CEK' di atas tabel: SATU
    baris per temuan ber-warna palet label (jauh lebih terbaca drpd
    teks gabungan 1 baris — jawaban opsi terbaik utk kolom Cek yang
    terlalu panjang). None/pemanggil lama → tanpa kartu (perilaku
    lama; tab 🚨 Radar tak meneruskan — baris radar bukan baris CEK)."""

    def __init__(self, parent, title: str, rows: pd.DataFrame,
                 h_label: str = "", mark_tgl=None, cek_text=None):
        super().__init__(parent)
        self._title = title
        self.title(f"Detail Deviasi — {title}")
        try:
            # v3.9.25: 880×480 → 1180×640 (permintaan user "perbesar
            # lagi" + 2 kolom baru Nomor PO & COM).
            # v3.9.33 — AUDIT FIX (48-c MEDIUM): ukuran ADAPTIF + clamp
            # posisi KEDUA SISI (mirror DetailsPopup v3.9.32) — dulu
            # fixed 1180×640 hanya clamp batas 0 → di layar kecil popup
            # melebihi layar / posisi off-screen kanan-bawah.
            # v3.9.42 — audit 61-d P3: cap 1180/640 → 2200/1000 — cap lama
            # membuat popup TIDAK proporsional di monitor >1300px (1920 →
            # 1180 = 61% layar; kelas keluhan user "popup kurang besar").
            sw = max(int(self.winfo_screenwidth()), 1024)
            sh = max(int(self.winfo_screenheight()), 640)
            pw = min(2200, int(sw * 0.90))
            ph = min(1000, int(sh * 0.86))
            px = parent.winfo_rootx() + (parent.winfo_width() - pw) // 2
            py = parent.winfo_rooty() + (parent.winfo_height() - ph) // 2
            px = max(0, min(px, sw - pw))
            py = max(0, min(py, sh - ph))
            self.geometry(f"{pw}x{ph}+{px}+{py}")
            self._geom_w = pw   # v3.9.42 — utk skala kolom (isi lebar)
        except Exception:
            self.geometry("1180x640")
        self.minsize(820, 340)
        self.configure(bg=C_BG)

        # Modal — block parent sampai ditutup (pola DetailsPopup)
        self.transient(parent)
        self.grab_set()

        self.rows = rows
        self._h_label = h_label
        # v3.18.5 — label tanggal kejadian shift (⚑ — dari tab 🚨 Radar):
        # dicocokkan ke label Tanggal terformat (_fmt_tanggal — '23' /
        # '25•' bulan lalu) di _render.
        self._mark_label = (_fmt_tanggal(mark_tgl)
                            if mark_tgl is not None else "")
        # v3.20.0 — rincian temuan CEK per-segmen (kartu di atas tabel).
        _ct = str(cek_text or "").strip()
        self._cek_segments = ([s.strip() for s in _ct.split(" \u00b7")
                               if s.strip()]
                              if _ct and _ct != "-" else [])
        self._shift_cells: list = []   # [(iid, "Tanggal")] — Tk 9 per-cell
        # v3.9.2 (pola): minus merah PER CELL — fallback Tk 8 tag baris
        self._cell_tags = CELL_TAGS_SUPPORTED
        self._neg_cells: list = []
        # v3.9.59 — AUDIT FIX 2d-03: state flash status copy (pola
        # DetailsPopup — dulu Ctrl+C/TANPA menu klik-kanan & tombol copy,
        # fitur copy praktis tak terdiscover di popup ini).
        self._base_status = ""
        self._flash_after = None

        self._build_ui(title)

        # v3.9.42 — audit 61-d P3: kolom DISKALA memenuhi lebar jendela
        # (pola popup 🧮 v3.9.41 — dulu fixed-width → sisi kanan jendela
        # kosong abu di monitor besar; kelas keluhan 'kurang lebar').
        import contextlib as _cl42
        with _cl42.suppress(tk.TclError):
            _avail = int(getattr(self, "_geom_w", 0)) - 48
            _total = sum(w for _n, w, _a in COLUMNS)
            if _total > 0 and _avail > _total:
                _extra = _avail - _total
                for _n, _w, _a in COLUMNS:
                    self.tree.column(
                        _n, width=_w + int(_extra * _w / _total))

        self._render()

        self.focus_set()
        self.bind("<Escape>", lambda e: self.destroy())

    # =====================================================================
    # UI
    # =====================================================================
    def _build_ui(self, title: str):
        # --- Header band gelap (pola DetailsPopup) ---
        header = tk.Frame(self, bg=C_HEADER)
        header.pack(fill="x")
        head_in = tk.Frame(header, bg=C_HEADER)
        head_in.pack(fill="x", padx=16, pady=12)

        tk.Label(head_in, text="Detail Deviasi", bg=C_HEADER,
                 fg="#5eead4", font=font(8, "bold")).pack(anchor="w")
        # judul = NAMA BARANG — NAMA RESTO (dua-duanya, permintaan user)
        title_lbl = tk.Label(head_in, text=title, bg=C_HEADER,
                             fg="#f1f5f9", font=font(12, "bold"),
                             wraplength=1020, justify="left")
        title_lbl.pack(anchor="w", pady=(2, 0))
        # v3.9.59 — AUDIT FIX 2d-07: wraplength ADAPTIF (dulu fixed 1020
        # — jendela bisa diciutkan sampai minsize 820: judul panjang
        # berhenti wrap & terpotong kanan; di monitor lebar wrap terlalu
        # dini). Bind <Configure> popup → wraplength mengikuti lebar.
        # RESUME-D: bind di TOPLEVEL menangkap event <Configure> SEMUA
        # widget turunan (bindtags default memuat toplevel) — e.width bisa
        # = lebar tombol/scrollbar anak → wraplength kacau + loop layout
        # (probe fd_popup2 hang saat resize). Guard e.widget is self.
        def _on_title_cfg(e, _lbl=title_lbl):
            if e.widget is not self:
                return   # Configure anak (btn/scrollbar) — bukan popup
            try:
                _lbl.configure(
                    wraplength=max(300, min(1020, e.width - 60)))
            except tk.TclError:
                pass
        self.bind("<Configure>", _on_title_cfg, add="+")

        btn_fit = tk.Button(
            head_in, text="↔ Auto-Fit", command=self._auto_fit,
            bg="#1e293b", fg="#e2e8f0", activebackground="#334155",
            activeforeground="#ffffff", bd=0, relief="flat",
            highlightthickness=0, cursor="hand2", font=font(9, "bold"),
            padx=12, pady=5)
        btn_fit.pack(side="right", anchor="ne")

        # --- Body: kartu TEMUAN CEK (v3.20.0) + tabel -------------------
        body = tk.Frame(self, bg=C_BG)
        body.pack(fill="both", expand=True, padx=12, pady=12)

        # v3.20.0 — KARTU TEMUAN CEK: satu baris per segmen teks CEK
        # mentah, ber-warna palet label (mirror legend/kolom tabel) —
        # pengganti membaca teks gabungan panjang di sel (mode Ringkas
        # menampilkan 'label utama +n' → rincian utuh hidup di sini +
        # tooltip hover). Segmen tak-berlabel-warna (detail 'Level ×N
        # tgl X' / analisa lalu-kini) → abu senyap.
        if self._cek_segments:
            from .cek_filter import _cek_segment_color
            cek_card = tk.Frame(body, bg=C_CARD,
                                highlightbackground=C_BORDER,
                                highlightthickness=1)
            cek_card.pack(fill="x", pady=(0, 8))
            cek_in = tk.Frame(cek_card, bg=C_CARD)
            cek_in.pack(fill="x", padx=10, pady=(6, 8))
            tk.Label(cek_in, bg=C_CARD, fg=C_HEADER, font=font(9, "bold"),
                     text=(f"TEMUAN CEK ({len(self._cek_segments)}) — "
                           "kolom Cek baris ini")).pack(anchor="w")
            for _seg in self._cek_segments:
                _col = _cek_segment_color(_seg) or C_TEXT_MUTED
                tk.Label(cek_in, text=f"\u2022  {_seg}", bg=C_CARD,
                         fg=_col, font=font(9), anchor="w",
                         justify="left", wraplength=1400).pack(
                    anchor="w", pady=(2, 0))

        card = tk.Frame(body, bg=C_CARD, highlightbackground=C_BORDER,
                        highlightthickness=1)
        card.pack(fill="both", expand=True)
        card_in = tk.Frame(card, bg=C_CARD)
        card_in.pack(fill="both", expand=True, padx=8, pady=8)

        self.tree = ttk.Treeview(card_in, columns=COL_IDS, show="headings",
                                 selectmode="extended")
        for col_name, width, anchor in COLUMNS:
            self.tree.column(col_name, width=width, minwidth=50,
                             anchor=anchor)
            # v3.11.14 — heading ikut anchor kolom (pola Excel)
            self.tree.heading(col_name, text=col_name, anchor=anchor)

        vsb = ttk.Scrollbar(card_in, orient="vertical",
                            command=self.tree.yview)
        hsb = ttk.Scrollbar(card_in, orient="horizontal",
                            command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set,
                            xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        card_in.grid_rowconfigure(0, weight=1)
        card_in.grid_columnconfigure(0, weight=1)

        self._setup_tags(self.tree)
        # v3.9.64 — FIX (audit 15-c F-07): Ctrl+F aktif DI DALAM popup
        # (Toplevel sendiri — bindtag-nya tak memuat binding root app).
        install_tree_find_binding(self, lambda: self.tree)
        # v3.4 (pola): drag tepi heading = resize; double-click = auto-fit
        enable_col_resize(self.tree)
        enable_multi_select(self.tree)  # v3.9.32

        # v3.9.59 — AUDIT FIX 2d-03: interaksi COPY (port pola DetailsPopup
        # — menu klik-kanan 5-perintah + Ctrl+C + double-click cell + tombol
        # footer 📋 + flash TERSALIN; popup ini MEMAKAI kolom Nomor & Nomor
        # PO jadi paritas interaksi dgn popup kembar seharusnya ada).
        self.tree.bind("<Button-3>", self._on_context_menu, add="+")
        self.tree.bind("<Double-1>", self._on_double_click, add="+")
        # bind TANPA add='+' mengganti binding _copy_rows
        # enable_multi_select — _on_copy_key memprioritaskan region sel
        # dulu (fix 2d-05) supaya perilaku Ctrl+C tidak menyimpang dari
        # tabel lain (region aktif → copy region, bukan Nomor baris).
        self.tree.bind("<Control-c>", self._on_copy_key)
        self.tree.bind("<Control-C>", self._on_copy_key)

        # --- Footer: status + tombol ---
        foot = tk.Frame(self, bg=C_BG)
        foot.pack(fill="x", padx=12, pady=(0, 12))

        self.status_var = tk.StringVar()
        self.status_label = tk.Label(foot, textvariable=self.status_var,
                                     bg=C_BG, fg=C_TEXT_MUTED, font=font(9))
        self.status_label.pack(side="left")

        # v3.9.59 — 2d-03: tombol footer copy SEMUA nilai unik (pola
        # DetailsPopup; label & istilah identik).
        btn_copy_nomor = GhostButton(
            foot, text="📋 Semua Nomor",
            command=lambda: self._copy_all_unique("Nomor"))
        btn_copy_nomor.pack(side="right", padx=(6, 0))
        btn_copy_po = GhostButton(
            foot, text="📋 Semua Nomor PO",
            command=lambda: self._copy_all_unique("Nomor PO"))
        btn_copy_po.pack(side="right", padx=(6, 0))
        AccentButton(foot, text="Tutup (Esc)",
                     command=self.destroy).pack(side="right", padx=(6, 0))

    def _setup_tags(self, tree=None):
        tree = tree if tree is not None else self.tree
        # v3.9.64 — FIX (audit 15-c F-01): tag Cari (Ctrl+F) WAJIB
        # didaftarkan SEBELUM tag bg view (prioritas = urutan create).
        register_find_tags(tree)
        tree.tag_configure("evenrow", background="#ffffff")
        tree.tag_configure("oddrow", background="#f8fafc")
        tree.tag_configure("negative", foreground="#dc2626")
        tree.tag_configure("neg_cell", foreground="#dc2626")  # v3.9.2 pola
        # v3.9.18 — baris Tanggal H (satu-satunya tag utk baris H:
        # TANPA evenrow — tidak ada konflik opsi background antar tag)
        tree.tag_configure("h_row", background=_H_ROW_BG)
        # v3.18.5 — sel Tanggal tanggal-kejadian shift (⚑): latar amber
        # kuat + teks amber-800 (Tk 8: baris utuh — fallback di _render).
        tree.tag_configure("shift_tgl", background=_SHIFT_TGL_BG,
                           foreground=_SHIFT_TGL_FG)
        tree.tag_configure("shift_mark_row", background=_SHIFT_TGL_BG)

    # =====================================================================
    # RENDER (sync — tabel kecil ≤ ~62 baris)
    # =====================================================================
    def _render(self):
        self.tree.delete(*self.tree.get_children())
        self._neg_cells = []
        self._shift_cells = []   # v3.18.5 — sel ⚑ Tanggal kejadian shift
        rows = self.rows
        n = len(rows)

        if n == 0:
            self._base_status = "Tidak ada data utk kombinasi ini."
            self.status_var.set(self._base_status)
            return

        for i, rec in enumerate(rows.to_dict("records")):
            # v3.9.22 — kolom Nomor ikut (posisi mengikuti COLUMNS)
            values = [rec.get(c, "") for c in COL_IDS]
            tags = []
            # v3.18.5 — MARK ⚑ TANGGAL KEJADIAN SHIFT (popup dari tab 🚨
            # Radar — user: "kasih tanda dong di bagian tanggal nya yang
            # terpicu nya mungkin warna gitu"): prefiks glyph + sel
            # Tanggal diberi latar amber kuat (Tk 9 per-cell; Tk 8:
            # baris utuh) — tanggal deviasi mulai naik stabil langsung
            # terlihat di bukti per-tanggal ini.
            if self._mark_label and str(rec["Tanggal"]) == self._mark_label:
                values[0] = f"{SHIFT_MARK_GLYPH} {rec['Tanggal']}"
                if self._cell_tags:
                    self._shift_cells.append((f"row_{i}", "Tanggal"))
                else:
                    tags.append("shift_mark_row")
            if self._h_label and rec["Tanggal"] == self._h_label:
                tags.append("h_row")       # baris Tanggal H — latar lembut
            else:
                tags.append("evenrow" if i % 2 == 0 else "oddrow")
            has_neg = False
            # v3.9.25 — COM ikut minus merah per-cell (kolom numerik);
            # v3.11.9 — ACR + Avg COM / Avg ACR ikut (kolom numerik baru);
            # v3.16.1 — Barang Masuk ikut (koreksi rekap minus → merah).
            for col in ("Saldo Akhir", "SO", "IN", "Barang Masuk", "COM",
                        "ACR", "Avg COM", "Avg ACR", "Deviasi"):
                if _is_neg_display(rec.get(col, "")):
                    has_neg = True
                    if self._cell_tags:
                        self._neg_cells.append((f"row_{i}", col))
            if has_neg and not self._cell_tags:
                tags.append("negative")     # fallback Tk 8 — tag baris
            self.tree.insert("", "end", iid=f"row_{i}", values=values,
                             tags=tuple(tags))

        # v3.9.42 — audit 61-c P1-2: guard non-kosong dihapus (list kosong
        # = clear overlay).
        if self._cell_tags:
            apply_cell_tag(self.tree, "neg_cell", self._neg_cells)
            # v3.18.5 — sel Tanggal ⚑ tanggal kejadian shift (amber kuat).
            apply_cell_tag(self.tree, "shift_tgl", self._shift_cells)

        # footer status: jumlah baris + legenda '•' bila ada bulan lalu
        has_lalu = any(str(v).endswith("\u2022") for v in rows["Tanggal"])
        status = f"{n} baris"
        if has_lalu:
            status += " \u00b7 \u2022 = bulan lalu"
        if self._h_label:
            status += f" \u00b7 H={self._h_label}"
        # v3.18.5 — legenda penanda ⚑ (hanya bila tanggal kejadian aktif):
        # user tahu ⚑ tgl X = tanggal deviasi mulai naik stabil (dari tab
        # 🚨 Radar Anomali — bukan sekadar dekorasi warna).
        if self._mark_label:
            status += (f" \u00b7 \u2691 = tanggal kejadian shift "
                       f"(tgl {self._mark_label} — deviasi mulai naik "
                       "stabil; dari tab \U0001F6A8 Radar Anomali)")
        # v3.11.9 — info rata-rata COM/ACR jendela 1..H−1 (baris key H):
        # jumlah hari valid (SO tercatat kedua ujung — mirror com_analisa).
        _attrs = getattr(rows, "attrs", None) or {}
        _avg_h = _attrs.get("avg_h")
        _avg_days = _attrs.get("avg_days")
        if _avg_h is not None and _avg_days is not None:
            try:
                status += (f" \u00b7 rata-rata tgl 1\u2013{int(_avg_h) - 1}: "
                           f"{int(_avg_days)} hari valid")
            except (TypeError, ValueError):
                pass
        # v3.13.0 — median d(t)=COM−ACR vs d(H): bukti label CEK
        # "COM Tinggi/Rendah" kini terbaca langsung dari popup (dulu
        # user hanya melihat Avg COM/Avg ACR = MEAN terpisah — tak bisa
        # membuktikan label yang membandingkan MEDIAN selisih).
        _med_d = _attrs.get("med_d")
        _d_h = _attrs.get("d_h")
        if _med_d is not None and _d_h is not None:
            _gap_d = float(_d_h) - float(_med_d)
            _gap_txt = self._fmt_num(abs(_gap_d))
            if _gap_d > 0:
                _gap_txt = f"+{_gap_txt}"
            elif _gap_d < 0:
                _gap_txt = f"-{_gap_txt}"
            status += (f" \u00b7 d(H) {self._fmt_num(_d_h)} vs median "
                       f"{self._fmt_num(_med_d)} (selisih {_gap_txt})")
        # v3.9.59 — 2d-03: simpan status dasar utk pemulihan flash copy
        self._base_status = status
        self.status_var.set(status)

    def _auto_fit(self):
        """v3.4 (pola) — auto-fit lebar kolom ke konten."""
        auto_fit_columns(self.tree)

    # =====================================================================
    # v3.9.59 — AUDIT FIX 2d-03: COPY Nomor / Nomor PO (port pola
    # DetailsPopup: klik-kanan menu konteks + Ctrl+C + double-click cell
    # + tombol footer 📋 + flash TERSALIN — istilah & urutan identik).
    # =====================================================================
    def _copy_to_clipboard(self, text, label: str):
        text = str(text or "").strip()
        if not text:
            self._flash_status("⚠ Tidak ada yang bisa di-copy (nilai kosong).")
            return
        self.clipboard_clear()
        self.clipboard_append(text)
        shown = text if len(text) <= 60 else text[:60] + "…"
        self._flash_status(f"{label} TERSALIN ke clipboard: {shown}")

    def _flash_status(self, msg: str):
        if self._flash_after:
            try:
                self.after_cancel(self._flash_after)
            except tk.TclError:
                pass
        self.status_var.set(msg)
        self.status_label.configure(fg=C_ACCENT_DARK)

        def restore():
            # popup bisa ditutup < 3 detik — jangan sentuh widget mati
            # (pola FIX D-09 DetailsPopup).
            if not self.winfo_exists():
                return
            self.status_var.set(self._base_status)
            self.status_label.configure(fg=C_TEXT_MUTED)

        # v3.9.59 — fix 2b-07 (agent B): 3000 literal → konstanta bersama
        # FLASH_MS (2500ms — seragam dgn details_popup/app; pola port
        # 2d-03 tetap identik hanya durasinya).
        self._flash_after = self.after(FLASH_MS, restore)

    def _on_context_menu(self, event):
        tree = event.widget
        iid = tree.identify_row(event.y)
        if not iid:
            return
        try:
            # multi-select: baris yang diklik sudah terseleksi → PERTAHANKAN
            # seleksi (pola fix 48-c DetailsPopup)
            if iid not in tree.selection():
                tree.selection_set(iid)
            tree.focus(iid)
        except tk.TclError:
            pass
        menu = self._build_copy_menu(iid, tree)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            try:
                menu.grab_release()
            except tk.TclError:
                pass

    def _build_copy_menu(self, iid, tree):
        """Bangun menu konteks copy (dipisah dari _on_context_menu supaya
        bisa diuji/di-invoke tanpa posting menu)."""
        values = tree.item(iid, "values")
        if not values:
            return tk.Menu(self, tearoff=0)
        row = dict(zip(COL_IDS, values))
        nomor = str(row.get("Nomor", "") or "").strip()
        nomor_po = str(row.get("Nomor PO", "") or "").strip()

        def _lbl(s: str) -> str:
            if not s:
                return "(kosong)"
            return s[:26] + ("…" if len(s) > 26 else "")

        menu = tk.Menu(self, tearoff=0, bg=C_CARD, fg=C_HEADER,
                       activebackground=C_ACCENT_SOFT,
                       activeforeground=C_ACCENT_DARK,
                       font=font(9), bd=0, relief="flat")
        menu.add_command(
            label=f"Copy Nomor — {_lbl(nomor)}",
            command=lambda: self._copy_to_clipboard(nomor, "Nomor"))
        menu.add_command(
            label=f"Copy Nomor PO — {_lbl(nomor_po)}",
            command=lambda: self._copy_to_clipboard(nomor_po, "Nomor PO"))
        # pasangan kedua nomor dokumen baris tanggal itu (tab-separated —
        # paste Excel: 2 sel)
        pair = "\t".join(p for p in (nomor, nomor_po) if p)
        menu.add_command(
            label=f"Copy Nomor + Nomor PO — {_lbl(nomor or nomor_po)}",
            command=lambda: self._copy_to_clipboard(
                pair, "Nomor + Nomor PO"))
        menu.add_separator()
        menu.add_command(
            label="📋 Copy seluruh baris (tab-separated)",
            command=lambda: self._copy_row(iid, tree))
        menu.add_command(
            label="📋 Copy SEMUA Nomor (unik)",
            command=lambda: self._copy_all_unique("Nomor"))
        menu.add_command(
            label="📋 Copy SEMUA Nomor PO (unik)",
            command=lambda: self._copy_all_unique("Nomor PO"))
        return menu

    def _copy_row(self, iid, tree):
        values = tree.item(iid, "values")
        if not values:
            return
        self._copy_to_clipboard("\t".join(str(v) for v in values),
                                "Baris lengkap")

    def _copy_all_unique(self, col: str):
        df = self.rows
        if df is None or df.empty or col not in df.columns:
            self._flash_status("Tidak ada data untuk di-copy.")
            return
        # kolom Nomor/Nomor PO popup ini = GABUNGAN beberapa nomor per
        # tanggal ('A, B') → pecah per nomor supaya benar2 unik.
        uniq: set = set()
        for v in df[col].dropna().astype(str):
            for part in str(v).split(","):
                part = part.strip()
                if part:
                    uniq.add(part)
        vals = sorted(uniq)
        if not vals:
            self._flash_status("Tidak ada nilai untuk di-copy.")
            return
        self._copy_to_clipboard("\n".join(vals),
                                f"{len(vals)} nilai {col} (unik)")

    def _on_double_click(self, event):
        """Double-click cell Nomor / Nomor PO → langsung copy nilai cell
        (pola DetailsPopup; resolve posisi-display → nama kolom aktual
        supaya kolom disembunyikan tidak salah sasaran)."""
        tree = event.widget
        iid = tree.identify_row(event.y)
        col = tree.identify_column(event.x)
        if not iid or not col or col == "#0":
            return
        col_name = identify_to_column(tree, col)
        if col_name in ("Nomor", "Nomor PO"):
            val = tree.set(iid, col_name)
            self._copy_to_clipboard(val, col_name)

    def _on_copy_key(self, _event):
        """Ctrl+C (pola DetailsPopup): region sel aktif ala Excel MENANG,
        >1 baris terpilih → TSV, 1 baris → Nomor (fallback Nomor PO —
        label flash sesuai kolom ASAL nilai)."""
        tree = self.tree
        # 2d-05 — region sel aktif → copy REGION (persis prioritas
        # widgets._copy_rows; binding ini mengganti binding itu di tree
        # popup — tanpa cek, seleksi sel yang di-highlight diacuhkan).
        if getattr(tree, "_cellsel_active", False):
            n = copy_cell_region_tsv(tree)
            if n:
                self._flash_status(
                    f"{n} baris region TERSALIN (tab-separated) "
                    f"ke clipboard.")
                return
        sel = tree.selection()
        if not sel:
            return
        if len(sel) > 1:
            n = copy_tree_selection_tsv(tree)
            if n:
                self._flash_status(
                    f"{n} baris TERSALIN (tab-separated) ke clipboard.")
            return
        values = tree.item(sel[0], "values")
        if not values:
            return
        row = dict(zip(COL_IDS, values))
        label = "Nomor"
        val = str(row.get("Nomor", "") or "")
        if not val:
            label = "Nomor PO"
            val = str(row.get("Nomor PO", "") or "")
        if val:
            self._copy_to_clipboard(val, label)

    # =====================================================================
    # FORMAT
    # =====================================================================
    @staticmethod
    def _fmt_num(val) -> str:
        """Format angka Indonesia (pola DeviasiView._fmt_num): 0 → '-',
        minus dalam kurung, 1 desimal bila pecahan."""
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
        # v3.16.0 — FIX (audit V3 U-15): nilai nyaris-nol NEGATIF (mis.
        # -0.04) jangan tampil artefak '(0,0)' — clamp display-only
        # (mirror L-1 _fmt_pct deviasi_view + U-15 deviasi_view._fmt_num).
        if v == 0 or (v < 0 and abs(v) < 0.05):
            return "-"
        if v == int(v):
            s = fmt_int_id(v)
        else:
            s = f"{v:,.1f}".replace(",", "\u00a0").replace(".", ",") \
                .replace("\u00a0", ".")
        if v < 0:
            return f"({s[1:]})"
        return s


def _is_neg_display(s) -> bool:
    """True bila string tampilan bernilai minus — '(1.234)' / '(12,5)'."""
    t = str(s or "").strip()
    return t.startswith("(") and t.endswith(")")


def _fmt_tanggal(t) -> str:
    """Tanggal → label: positif '25'; bulan lalu (negatif) '25•'
    (konvensi pivot_view — kronologis: 25• … 31• lalu 1 … 31)."""
    try:
        d = int(t)
    except (TypeError, ValueError):
        return str(t)
    if d < 0:
        return f"{-d}•"
    return str(d)


def _chrono_key(t):
    """Kunci urut numerik: bulan lalu (25•…31•) dulu, lalu 1..31 —
    negatif → abs(d) (25..31), positif → 100+d (101..131); ascending
    kronologis: 25•, 26•, … 31•, 1, 2, … 31 (konvensi pivot_view).

    FIX 35-b (audit 34-b RISK-3): parse via float — Tanggal float64
    (mis. ada NaN → pd.to_numeric menghasilkan float) membuat str(t)
    = '-25.0' yang GAGAL di int() → guard 999999 → bulan lalu TERBALIK
    senyap (31• dulu). int(float(...)) menerima '-25.0'/'-25' sama
    saja; guard 999999 tetap sbg fallback terakhir (NA/label non-angka).
    """
    try:
        d = int(float(str(t).rstrip("•")))
    except (TypeError, ValueError):
        return 999999
    return abs(d) if d < 0 else 100 + d


def _compute_com_series(df: pd.DataFrame, nama_barang: str,
                        nama_resto: str, satuan: str | None = None) -> dict:
    """v3.9.25 — COM (pemakaian) per tanggal utk 1 pasangan (barang, resto).

    PORT PERSIS laporan_deviasi_view._compute_com_matrix (tab 🚨 Anomali
    COM / baris 6.PEMAKAIAN (COM) — formula v3.9.5):
        com(t) = so_prev(t) + IN(t) − BK(t) − SO(t)

    SEMANTIK KOLOM GLOBAL (diverifikasi parity vs matrix laporan):
    so_prev(t) = SO pasangan di tanggal kolom GLOBAL SEBELUM t — kolom
    global = union tanggal baris 4 JENIS (SALDO AWAL · 1.SO · 4.IN ·
    8.BARANG KELUAR) dari SEMUA pasangan di frame (persis col_keys
    laporan).

    v3.11.10 — FIX (audit 3-a) bug #1/#2: HANYA hari yang SO-nya
    tercatat di KEDUA ujung yang menghasilkan com —
      • SO(t) tak direkam (tak ada baris 1.SO pasangan di tanggal itu)
        → com(t) ABSENT (popup menampilkan kolom kosong, bukan angka
        0-based garbage — probe_valid_days BEBEK t3 dulu menampilkan
        35 = SO(2)+IN(3)−0);
      • basis so_prev(t) = nilai SO kolom global sebelumnya HANYA bila
        1.SO pasangan tercatat di kolom itu (t4 BEBEK: kolom t3 hanya
        ber-IN → com(4) absent, dulu −15 = 0−SO(4));
      • com(1) = SALDO AWAL(1) bila ada baris SA asli, else nilai SO
        penutupan bulan lalu (kolom negatif kronologis TERAKHIR yang
        MEREKAM 1.SO pasangan — BEBEK: penutupan −28=40, bukan kunci
        kalender terakhir −30 yang hanya ber-BM → com(1)=10, dulu
        −30); keduanya absen → com(1) absent.
    (Baris filler 1.SO/SALDO AWAL NILAI=0 sudah dibuang di append1 —
    fix fondasi audit 3-0; presence di sini = benar-benar direkam.)

    Dihitung DALAM grup satuan yang diklik (pola FIX 35-b — konsisten
    dgn angka popup GR/PCS; matriks Anomali COM level pasangan tanpa
    satuan → identik utk pasangan 1-satuan, seluruh data real).
    Return: {tanggal(float) → nilai com} — HANYA tanggal ber-com
    bermakna; kosong bila tak ada baris.
    """
    if df is None or df.empty:
        return {}

    # kolom GLOBAL (semua pasangan — mirror col_keys laporan)
    # FIX 6e-PERF — astype(str)+isin+to_numeric full-frame di-cache per
    # identitas df (IDENTIK hasil versi lama).
    col_keys = _com_col_keys(df)
    if not col_keys:
        return {}

    # baris pasangan (+satuan) 4 JENIS
    # FIX 6e-PERF — mask via kode factorize (IDENTIK astype(str) == /
    # isin versi lama; objek == full-frame × 4 diganti kode int).
    mask = (_col_code_mask(df, "Nama Barang", nama_barang)
            & _col_code_mask(df, "NAMA RESTO", nama_resto)
            & _col_isin_mask(df, "JENIS", _COM_JENIS))
    if satuan is not None:
        mask &= _col_code_mask(df, "SATUAN", satuan)
    sub = df[mask]
    if sub.empty:
        return {}

    tgl = pd.to_numeric(sub["Tanggal"], errors="coerce")
    nilai = pd.to_numeric(sub["NILAI"], errors="coerce")
    sub = sub.assign(_t=tgl, _v=nilai).dropna(subset=["_t"])
    if sub.empty:
        return {}

    # SALDO AWAL mentah per tanggal (TANPA fill — bedakan 'SA ada' dari
    # 'SA tidak ada'; mirror jenis_df(..., fill=False) laporan; dobel
    # SA dijumlahkan defensif — pivot laporan memakai aggfunc sum).
    sa_raw: dict = {}
    sa_rows = sub[sub["JENIS"].astype(str) == _JENIS_SA] \
        .dropna(subset=["_v"])
    for t, v in zip(sa_rows["_t"], sa_rows["_v"]):
        sa_raw[t] = sa_raw.get(t, 0.0) + float(v)

    # pivot SO/IN/BK per tanggal pasangan (fill 0 — mirror jenis_df
    # fill=True laporan; reindex ke kolom GLOBAL dilakukan via .get)
    piv = sub[sub["JENIS"].astype(str)
              .isin((_JENIS_SO, _JENIS_IN, _JENIS_BK))] \
        .pivot_table(index="_t", columns="JENIS", values="_v",
                     aggfunc="sum", fill_value=0.0)
    for col in (_JENIS_SO, _JENIS_IN, _JENIS_BK):
        if col not in piv.columns:
            piv[col] = 0.0

    def _num(v) -> float:
        """float() NaN/invalid-safe → 0.0 (defensif — pivot sudah
        fill 0, jalur .get default 0.0)."""
        try:
            f = float(v)
        except (TypeError, ValueError):
            return 0.0
        return 0.0 if pd.isna(f) else f

    so_s = piv[_JENIS_SO]
    in_s = piv[_JENIS_IN]
    bk_s = piv[_JENIS_BK]

    # v3.11.10 — FIX (audit 3-a): kehadiran 1.SO pasangan per tanggal
    # (baris ADA ≠ nilai 0) + SO penutupan = kolom negatif kronologis
    # TERAKHIR yang MEREKAM 1.SO pasangan ini (kunci kalender terakhir
    # bisa hanya ber-BM/IN tanpa SO — probe_valid_days BEBEK: −30 ber-BM,
    # penutupan nyata −28 ber-SO 40).
    so_pres: set = {
        float(t) for t in sub.loc[
            sub["JENIS"].astype(str) == _JENIS_SO, "_t"].tolist()}
    closing = None
    for t in reversed(col_keys):
        if float(t) < 0 and float(t) in so_pres:
            closing = _num(so_s.get(t, 0.0))
            break

    com: dict = {}
    for i, t in enumerate(col_keys):
        if float(t) not in so_pres:
            continue          # SO(t) tak direkam → com(t) tak bermakna
        try:
            is_t1 = int(float(t)) == 1
        except (TypeError, ValueError):
            is_t1 = False
        if is_t1:
            if t in sa_raw:
                base = sa_raw[t]       # basis com(1) = SA pair (audit fix)
            elif closing is not None:
                base = closing         # else: SO penutupan bulan lalu
            else:
                continue               # tanpa basis → com(1) undefined
        elif i == 0:
            continue                   # kolom pertama: tak ada t−1
        elif float(col_keys[i - 1]) not in so_pres:
            continue          # SO(t−1) tak direkam → basis 0 = garbage
        else:
            base = _num(so_s.get(col_keys[i - 1], 0.0))
        com[t] = (base + _num(in_s.get(t, 0.0)) - _num(bk_s.get(t, 0.0))
                  - _num(so_s.get(t, 0.0)))
    return com


def _acr_series(df: pd.DataFrame, nama_barang: str, nama_resto: str,
                satuan: str | None = None) -> dict:
    """v3.11.9 — ACR (pemakaian sistem, JENIS 9.ACR) per tanggal utk 1
    pasangan: {tanggal(float) → Σ nilai} (baris dobel dijumlahkan;
    satuan-scoped — pola FIX 35-b, konsisten dgn kolom COM popup)."""
    if df is None or df.empty:
        return {}
    mask = (_col_code_mask(df, "Nama Barang", nama_barang)
            & _col_code_mask(df, "NAMA RESTO", nama_resto)
            & df["JENIS"].isin((_JENIS_ACR,)).to_numpy())
    if satuan is not None:
        mask &= _col_code_mask(df, "SATUAN", satuan)
    sub = df[mask]
    if sub.empty:
        return {}
    sub = sub.assign(
        _t=pd.to_numeric(sub["Tanggal"], errors="coerce"),
        _v=pd.to_numeric(sub["NILAI"], errors="coerce"),
    ).dropna(subset=["_t", "_v"])
    if sub.empty:
        return {}
    g = sub.groupby("_t")["_v"].sum()
    return {float(t): float(v) for t, v in g.items()}


def _bm_series(df: pd.DataFrame, nama_barang: str, nama_resto: str,
               satuan: str | None = None) -> dict:
    """v3.16.1 — Barang Masuk (JENIS 5.BARANG MASUK, qty rekap resto)
    per tanggal utk 1 pasangan: {tanggal(float) → Σ nilai} (baris dobel
    dijumlahkan; satuan-scoped — pola _acr_series, konsisten dgn kolom
    COM/ACR popup — pasangan 2-satuan mengagregasi grup satuan yang
    diklik, mirror fix 35-b)."""
    if df is None or df.empty:
        return {}
    mask = (_col_code_mask(df, "Nama Barang", nama_barang)
            & _col_code_mask(df, "NAMA RESTO", nama_resto)
            & df["JENIS"].isin((_JENIS_BM,)).to_numpy())
    if satuan is not None:
        mask &= _col_code_mask(df, "SATUAN", satuan)
    sub = df[mask]
    if sub.empty:
        return {}
    sub = sub.assign(
        _t=pd.to_numeric(sub["Tanggal"], errors="coerce"),
        _v=pd.to_numeric(sub["NILAI"], errors="coerce"),
    ).dropna(subset=["_t", "_v"])
    if sub.empty:
        return {}
    g = sub.groupby("_t")["_v"].sum()
    return {float(t): float(v) for t, v in g.items()}


def _pair_presence(df: pd.DataFrame, nama_barang: str, nama_resto: str,
                   jenis: str, satuan: str | None = None) -> set:
    """v3.11.9 — set tanggal(float) yang punya BARIS JENIS utk pasangan
    (presence — membedakan 'baris ada bernilai 0' dari 'tidak direkam',
    mirror com_analisa _mat(..., presence=True))."""
    if df is None or df.empty:
        return set()
    mask = (_col_code_mask(df, "Nama Barang", nama_barang)
            & _col_code_mask(df, "NAMA RESTO", nama_resto)
            & df["JENIS"].isin((jenis,)).to_numpy())
    if satuan is not None:
        mask &= _col_code_mask(df, "SATUAN", satuan)
    sub = df[mask]
    if sub.empty:
        return set()
    tgl = pd.to_numeric(sub["Tanggal"], errors="coerce")
    return {float(t) for t in tgl.dropna().tolist()}


def _com_acr_avg(df: pd.DataFrame, nama_barang: str, nama_resto: str,
                 satuan: str | None, h) -> tuple:
    """v3.11.9 — rata-rata COM & ACR jendela 1..H−1 utk baris key H
    (user: "kolom ACR per tanggal + Avg COM & Avg ACR (rata-rata
    1..H−1) — hanya di baris H").

    Hari VALID = hari yang COM-nya bermakna (mirror com_analisa):
    baris 1.SO tercatat di KEDUA ujung (t−1 & t); t=1 → SALDO AWAL(1)
    ada ATAU 1.SO penutupan bulan lalu (kolom negatif kronologis
    TERAKHIR yang MEREKAM SO — v3.11.10 audit 3-a). ACR dirata-rata
    pada hari valid yang SAMA
    (window tunggal apple-to-apple; tanggal tanpa baris 9.ACR
    menyumbang 0 — pemakaian sistem nihil).

    Return (avg_com, avg_acr, n_valid); n_valid == 0 → (nan, nan, 0)
    — baris H tetap tampil TANPA angka rata-rata (jujur, statistik
    tipis — pola degrade repo)."""
    try:
        h_i = int(h)
    except (TypeError, ValueError):
        return (float("nan"), float("nan"), 0)
    if h_i < 2:
        return (float("nan"), float("nan"), 0)

    com = _compute_com_series(df, nama_barang, nama_resto, satuan)
    if not com:
        return (float("nan"), float("nan"), 0)
    acr = _acr_series(df, nama_barang, nama_resto, satuan)
    so_pres = _pair_presence(df, nama_barang, nama_resto, _JENIS_SO, satuan)
    sa_pres = _pair_presence(df, nama_barang, nama_resto, _JENIS_SA, satuan)

    # kolom negatif kronologis TERAKHIR yang MEREKAM SO pasangan ini
    # (penutupan bulan lalu — basis sah alternatif com(1); mirror
    # com_analisa). v3.11.10 — FIX (audit 3-a) bug #1: kunci kalender
    # terakhir bisa HANYA ber-BM/IN tanpa baris 1.SO (probe_valid_days
    # BEBEK: −30 ber-BM, penutupan nyata −28 ber-SO) — tanpa filter ini
    # hari-1 salah dinyatakan tak valid (n=2, harusnya 3; Avg COM 5 →
    # 6,67 / Avg ACR 4 → 2,67).
    col_keys = _com_col_keys(df)
    neg_so = [t for t in col_keys
              if float(t) < 0 and float(t) in so_pres]
    prev_neg = float(neg_so[-1]) if neg_so else None

    n, s_com, s_acr = 0, 0.0, 0.0
    for t in range(1, h_i):
        tf = float(t)
        if tf not in so_pres:
            continue
        if t == 1:
            ok_prev = ((tf in sa_pres)
                       or (prev_neg is not None and prev_neg in so_pres))
        else:
            ok_prev = float(t - 1) in so_pres
        if not ok_prev:
            continue
        n += 1
        s_com += float(com.get(tf, 0.0))
        s_acr += float(acr.get(tf, 0.0))
    if n == 0:
        return (float("nan"), float("nan"), 0)
    return (s_com / n, s_acr / n, n)


def _com_d_median(df: pd.DataFrame, nama_barang: str, nama_resto: str,
                  satuan: str | None, h) -> "tuple[float, float, int] | None":
    """v3.13.0 — median d(t) = COM−ACR jendela valid 1..H−1 + d(H) utk
    baris key H — BUKTI label CEK "COM Tinggi/Rendah" dari popup
    (segmen CEK membandingkan d(H) vs MEDIAN selisih, sedangkan kolom
    Avg COM/Avg ACR = MEAN terpisah — dulu user tak bisa membuktikan
    label dari popup; kini footer menampilkan keduanya, mirror
    com_analisa pasca kunci-satuan).

    Validitas hari = _com_acr_avg (SO tercatat kedua ujung; t=1 pakai
    SALDO AWAL / SO penutupan bulan lalu). Return (median, d_H,
    n_valid); None bila < 3 hari sampel valid (mirror
    com_analisa._MIN_VALID_DAYS — label CEK tak pernah terpicu di bawah
    itu) atau d(H) tak valid."""
    try:
        h_i = int(h)
    except (TypeError, ValueError):
        return None
    if h_i < 2:
        return None

    com = _compute_com_series(df, nama_barang, nama_resto, satuan)
    if not com:
        return None
    acr = _acr_series(df, nama_barang, nama_resto, satuan)
    so_pres = _pair_presence(df, nama_barang, nama_resto, _JENIS_SO, satuan)
    sa_pres = _pair_presence(df, nama_barang, nama_resto, _JENIS_SA, satuan)

    col_keys = _com_col_keys(df)
    neg_so = [t for t in col_keys
              if float(t) < 0 and float(t) in so_pres]
    prev_neg = float(neg_so[-1]) if neg_so else None

    vals: list = []
    d_h = None
    for t in range(1, h_i + 1):
        tf = float(t)
        if tf not in so_pres:
            continue
        if t == 1:
            ok_prev = ((tf in sa_pres)
                       or (prev_neg is not None and prev_neg in so_pres))
        else:
            ok_prev = float(t - 1) in so_pres
        if not ok_prev:
            continue
        d_t = float(com.get(tf, 0.0)) - float(acr.get(tf, 0.0))
        if t < h_i:
            vals.append(d_t)
        else:
            d_h = d_t
    if len(vals) < 3 or d_h is None:
        return None
    return (float(np.median(vals)), float(d_h), len(vals))


def build_popup_rows(data: pd.DataFrame, nama_barang: str,
                     nama_resto: str, satuan: str | None = None,
                     h: int | None = None,
                     saldo_sistem_map: dict | None = None,
                     saldo_sistem_mode: str = "4217"
                     ) -> pd.DataFrame:
    """Pure pandas (thread-safe) — siapkan baris popup per Tanggal.

    Hanya 3 JENIS yang dipakai (permintaan user: nilai saldo akhir, SO,
    IN, deviasi — TANPA OUT/BARANG KELUAN/BARANG MASUK):
      Saldo Akhir = Σ 2.SALDO AKHIR · SO = Σ 1.SO · IN = Σ 4.IN
      Deviasi = SO − Saldo Akhir (baris H dapat menimpa Saldo Akhir
      dgn saldo sistem 42.17 — lihat blok v3.11.59 di bawah; HANYA
      baris Tanggal H yang identik kolom Deviasi tabel utama, baris
      lain = deviasi running-stock harian).

    v3.9.25 — dua kolom baru (user: "tambah kolom nomor po dan COM"):
      Nomor PO = nomor pesanan pembelian baris 4.IN per tanggal
                 (split koma → dedup → urut → gabung — pola Nomor);
      COM      = pemakaian harian, formula PERSIS
                 laporan_deviasi_view._compute_com_matrix
                 (_compute_com_series — kolom tanggal GLOBAL, parity
                 vs matrix Anomali COM). Tanggal tampil di luar kolom
                 global (mis. hanya 2.SALDO AKHIR) → COM kosong (tab
                 Anomali COM juga tak punya nilainya). v3.11.10 —
                 tanggal yang SO(t)/SO(t−1)-nya tak tercatat juga
                 kosong (com undefined, bukan 0-based garbage — audit
                 3-a bug #1/#2).

    satuan (FIX 35-b / audit 34-b RISK-2): tabel utama memivot per
    (Nama Barang × NAMA RESTO × SATUAN) — pasangan yang punya baris GR
    DAN PCS menghasilkan 2 baris terpisah, jadi popup HARUS mengagregasi
    grup satuan yang sama dgn BARIS YANG DIKLIK (dulu jumlah lintas-
    satuan: GR Dev 2 + PCS Dev 5 → popup 7, tak cocok dgn keduanya).
    KEPUTUSAN kesamaan STRICT (TANPA OR satuan-NA): pivot utama
    (pivot_table dropna default) MENGHAPUS baris ber-SATUAN NA dari
    semua grup — baris NA tidak pernah menyumbang nilai baris tabel
    utama manapun (probe 35b_probe_na_satuan), jadi memasukkannya akan
    membuat popup LEBIH BESAR dari baris utama DAN terhitung ganda di
    popup GR maupun PCS. Di output pipeline append1 SATUAN memang
    konstan per pasangan (lookup LANGKAH 8 fillna per pasangan) — bentuk
    2-satuan hanya dari data satuan eksplisit, persis bentuk yang
    dimodelkan indeks pivot. None = tanpa filter satuan (perilaku lama
    utk pemanggil lain).

    v3.19.2 — kolom "Keterangan PO" + param in_detail DIHAPUS (user:
    "pop up di tab deviasi gr dan pcs kolom keternagan PO juga hapus
    aja ya, hapus juga dead code nya") — potensi PO tetap hidup sbg
    segmen CEK tabel utama (po_keterangan.potensi_po_map di
    deviasi_view, TIDAK dihapus).

    v3.11.9 — kolom "ACR" + "Avg COM" / "Avg ACR" (h diberikan):
    ACR = Σ 9.ACR per tanggal (pemakaian sistem); Avg COM / Avg ACR
    = rata-rata COM / ACR jendela 1..H−1 hari-valid — DIISI CUMA di
    baris Tanggal H (user: "hanya di baris H"; baris lain kosong);
    n hari valid terekspos via out.attrs["avg_days"] / ["avg_h"] utk
    footer status. h None/pemanggil lama → kolom ACR tetap (data-
    driven), kolom Avg kosong semua.

    v3.11.59 — FIX POPUP 42.17 (P1): kolom "Saldo Akhir" baris
    Tanggal H kini MENGIKUTI mode saldo sistem tabel utama. Mode
    "4217" (default) DAN pasangan ada di saldo_sistem_map (peta
    {(Nama Barang, NAMA RESTO): nilai} folder '6. 42.17' — peta yang
    sama dgn kolom Sistem tabel, diteruskan DeviasiView.
    _on_double_click) → Saldo Akhir baris H = nilai sistem 42.17
    (Deviasi baris H = SO_H − sistem, PERSIS kolom Deviasi tabel
    utama; dulu running-stock → Deviasi popup BERTENTANGAN dgn
    tabel). Baris tanggal LAIN tetap running-stock (tabel utama hanya
    menimpa Sistem di H). Mode "pivot" / peta kosong / pasangan tak
    ada di peta → perilaku lama (running-stock semua baris).
    saldo_sistem_map None/pemanggil lama → tanpa override (test
    kompatibel).

    v3.16.1 — KOLOM "Barang Masuk" (user: "Pada tab deviasi gr dan
    deviasi pcs pop up nya tambahain kolom barang masuk ya"):
    Σ NILAI JENIS '5.BARANG MASUK' (qty rekap resto) per tanggal —
    pembanding langsung IN sistem vs BM rekap (formula pivot
    7.Selisih IN = BM − IN; pola popup Pivot v3.13.2), satuan-scoped
    (_bm_series mirror _acr_series). Tanggal tanpa baris BM → NaN
    (kolom kosong — 'tak direkam' ≠ 'BM 0'; di data real append1
    baris BM ter-fillna 0 per tanggal rekap → '-' = tanpa gerakan).
    Indeks baris TETAP 3 JENIS (tanggal BM-only tak memunculkan
    baris baru — pola kolom ACR v3.11.9; kolom lama tak bergeser
    selain sisipan baru).
    """
    empty = pd.DataFrame(columns=["Tanggal", "Saldo Akhir", "SO", "IN",
                                  "Barang Masuk", "Nomor", "Nomor PO",
                                  "COM", "ACR", "Avg COM", "Avg ACR",
                                  "Deviasi"])
    if data is None or data.empty:
        return empty

    df = data
    # T-2 FIX — normalisasi sentinel satuan: "" (baris pivot satuan-NaN /
    # sel tree kosong, pasangan IN-only) ≡ None = TANPA filter satuan.
    # Sebelumnya "" lolos guard `is not None` di mask SATUAN & helper
    # satuan-scoped (COM/ACR/Avg/presence) lalu _col_code_mask(df,
    # "SATUAN", "") tak pernah cocok (SATUAN NaN → astype(str) 'nan') →
    # popup KOSONG utk baris itu; normalisasi di sini menjaga SEMUA
    # lookup satuan fungsi ini konsisten.
    satuan = satuan or None
    # FIX 6e-PERF — mask pasangan via kode factorize astype(str) (cache
    # per identitas df; IDENTIK hasil mask versi lama — objek == full-
    # frame × 3 + astype × 3 per popup diganti kode int ≈ 0,1 ms).
    # JENIS tetap isin RAW (persis versi lama — tanpa astype).
    mask = (_col_code_mask(df, "Nama Barang", nama_barang)
            & _col_code_mask(df, "NAMA RESTO", nama_resto)
            & df["JENIS"].isin(
                (_JENIS_SALDO, _JENIS_SO, _JENIS_IN)).to_numpy())
    # FIX 35-b — filter SATUAN grup yang diklik (astype(str) dua sisi:
    # encoding identik dgn nilai kolom Satuan yang dirender tree).
    if satuan is not None:
        mask &= _col_code_mask(df, "SATUAN", satuan)
    sub = df[mask]
    if sub.empty:
        return empty

    tgl = pd.to_numeric(sub["Tanggal"], errors="coerce")
    nilai = pd.to_numeric(sub["NILAI"], errors="coerce")
    sub = sub.assign(_t=tgl, _v=nilai).dropna(subset=["_t"])

    if sub.empty:
        return empty

    # v3.9.22 — Nomor dokumen IN per tanggal (user: "Pop up di tab
    # Deviasi GR dan PCS ada Nomor nya juga Misal IT...... atau
    # RI......"): kumpulkan Nomor baris 4.IN per tanggal (satu baris
    # bisa memuat beberapa nomor sekaligus, dipisah koma di data sumber
    # → dipecah, didedup, diurut, digabung kembali).
    _nomor_per_tgl: dict = {}
    # v3.9.25 — Nomor PO baris 4.IN per tanggal (pola Nomor: split koma
    # → dedup → urut → gabung; IT. pemindahan biasanya tanpa PO → kosong).
    _po_per_tgl: dict = {}
    if "Nomor" in sub.columns:
        in_rows = sub[sub["JENIS"] == _JENIS_IN]
        for _t, _no in zip(in_rows["_t"], in_rows["Nomor"]):
            if pd.isna(_no):
                continue
            for part in str(_no).split(","):
                part = part.strip()
                if part:
                    _nomor_per_tgl.setdefault(_t, set()).add(part)
        if "Nomor PO" in in_rows.columns:
            for _t, _po in zip(in_rows["_t"], in_rows["Nomor PO"]):
                if pd.isna(_po):
                    continue
                for part in str(_po).split(","):
                    part = part.strip()
                    if part:
                        _po_per_tgl.setdefault(_t, set()).add(part)

    # v3.9.25 — COM per tanggal (formula identik Anomali COM; dihitung
    # TERPISAH dari pivot tampilan 3 JENIS supaya union tanggal-nya =
    # persis union 4 JENIS laporan — baris tampilan tidak berubah).
    _com_by_t = _compute_com_series(df, nama_barang, nama_resto, satuan)

    wide = sub.pivot_table(index="_t", columns="JENIS", values="_v",
                           aggfunc="sum", fill_value=0.0)

    for col in (_JENIS_SALDO, _JENIS_SO, _JENIS_IN):
        if col not in wide.columns:
            wide[col] = 0.0

    out = pd.DataFrame({
        "_t": wide.index,
        "Saldo Akhir": wide[_JENIS_SALDO].to_numpy(),
        "SO": wide[_JENIS_SO].to_numpy(),
        "IN": wide[_JENIS_IN].to_numpy(),
    })
    # v3.11.59 — FIX POPUP 42.17 (P1): tabel utama (blok override
    # deviasi_view._compute_pivot) MENIMPA kolom Sistem dgn saldo
    # sistem file 42.17 folder '6. 42.17' saat mode "4217" (default)
    # — popup dulu TIDAK menerima peta/mode itu → Deviasi baris H =
    # SO_H − running-stock, BERTENTANGAN dgn kolom Deviasi tabel
    # (bukti eksekusi: tabel Sistem=999/Deviasi=−909 vs popup baris H
    # Saldo Akhir=60/Deviasi=30). Kini di BARIS Tanggal H SAJA:
    # Saldo Akhir = nilai peta 42.17 (kunci normalisasi identik tabel
    # utama: _norm_name_lalu(b) + "\x1f" + _norm_resto_lalu(r)) →
    # Deviasi H = SO_H − sistem PERSIS tabel; baris tanggal LAIN
    # tetap running-stock (tabel hanya menimpa Sistem di H). Mode
    # "pivot"/peta kosong/pasangan tak ada di peta/nilai NaN → tanpa
    # override (perilaku lama; mirror mask notna tabel utama — entri
    # bernilai NaN efektif tidak menimpa).
    _ss_val = None
    if saldo_sistem_map and saldo_sistem_mode == "4217" and h is not None:
        _ss_lookup = {f"{_norm_name_lalu(b)}\x1f{_norm_resto_lalu(r)}": v
                      for (b, r), v in saldo_sistem_map.items()}
        _ss_val = _ss_lookup.get(
            f"{_norm_name_lalu(nama_barang)}\x1f"
            f"{_norm_resto_lalu(nama_resto)}")
    _ss_applied_t = None
    if _ss_val is not None and not pd.isna(_ss_val):
        _ss_mask_h = out["_t"].astype(float) == float(h)
        if _ss_mask_h.any():
            out.loc[_ss_mask_h, "Saldo Akhir"] = float(_ss_val)
            _ss_applied_t = float(h)
    # v3.16.0 — FIX (audit V3 U-14): Deviasi hanya dihitung bila baris
    # 2.SALDO AKHIR benar-benar ADA pada tanggal itu (atau baris H
    # ter-override 42.17 di atas). pivot_table(fill_value=0.0) dulu
    # MENGARANG Saldo Akhir=0 utk tanggal tanpa baris saldo → Deviasi
    # = SO − 0 = SO PENUH: semua baris bulan-lalu (rekap lalu tak
    # membawa baris saldo) menampilkan "Deviasi" setinggi SO penutupan
    # — angka salah yang terlihat user di setiap popup berisi baris
    # bulan-lalu. Tanggal tanpa baris saldo → NaN (tampil kosong —
    # 'tidak ada baris' ≠ 'nilai 0', mirror kolom COM/ACR; presence
    # check ala so_pres _compute_com_series).
    _saldo_dates = frozenset(
        float(t) for t in sub.loc[sub["JENIS"] == _JENIS_SALDO, "_t"])
    out["Deviasi"] = [
        (float(s) - float(a))
        if (float(t) in _saldo_dates or float(t) == _ss_applied_t)
        else float("nan")
        for t, s, a in zip(out["_t"], out["SO"], out["Saldo Akhir"])
    ]
    out["Nomor"] = [", ".join(sorted(_nomor_per_tgl.get(t, ())))
                    for t in out["_t"]]
    out["Nomor PO"] = [", ".join(sorted(_po_per_tgl.get(t, ())))
                       for t in out["_t"]]
    # v3.9.25 — COM: numerik mentah (belum diformat) supaya minus tetap
    # terdeteksi _is_neg_display setelah diformat; tanggal di luar union
    # 4 JENIS → NaN (kolom kosong, bukan 0).
    out["COM"] = [_com_by_t.get(t, float("nan")) for t in out["_t"]]

    # v3.11.9 — ACR per tanggal (pemakaian sistem 9.ACR); tanggal tanpa
    # baris 9.ACR → NaN (kolom kosong — bedakan 'pemakaian 0' tak
    # lazim dari 'tidak ada baris'; mirror COM).
    _acr_by_t = _acr_series(df, nama_barang, nama_resto, satuan)
    out["ACR"] = [_acr_by_t.get(t, float("nan")) for t in out["_t"]]

    # v3.16.1 — Barang Masuk per tanggal (qty rekap resto
    # 5.BARANG MASUK — pembanding IN, pola popup Pivot v3.13.2);
    # tanggal tanpa baris BM → NaN (kolom kosong — 'tak direkam' ≠
    # 'BM 0'; mirror COM/ACR).
    _bm_by_t = _bm_series(df, nama_barang, nama_resto, satuan)
    out["Barang Masuk"] = [_bm_by_t.get(t, float("nan"))
                           for t in out["_t"]]

    # v3.11.9 — Avg COM / Avg ACR: diisi CUMA di baris Tanggal H.
    out["Avg COM"] = float("nan")
    out["Avg ACR"] = float("nan")
    _avg_days = None
    # v3.13.0 — median d(t)=COM−ACR + d(H) (bukti label CEK COM
    # Tinggi/Rendah; diekspos via attrs utk footer, bukan kolom baru).
    _med_d = None
    _d_h = None
    if h is not None:
        _avg_com, _avg_acr, _avg_days = _com_acr_avg(
            df, nama_barang, nama_resto, satuan, h)
        _h_mask = out["_t"].astype(float) == float(h)
        if _h_mask.any():
            _i = int(out.index[_h_mask][0])
            out.at[_i, "Avg COM"] = _avg_com
            out.at[_i, "Avg ACR"] = _avg_acr
        _med_info = _com_d_median(df, nama_barang, nama_resto, satuan, h)
        if _med_info is not None:
            _med_d, _d_h = _med_info[0], _med_info[1]

    # label tampilan + urut kronologis (numerik — negatif abs 25..31
    # < positif 101..131, jadi bulan lalu dulu lalu 1..31)
    out["Tanggal"] = out["_t"].map(_fmt_tanggal)
    out = out.assign(_k=out["_t"].map(_chrono_key)) \
        .sort_values("_k") \
        .drop(columns=["_k"]).reset_index(drop=True)

    # format angka Indonesia (string — siap render); v3.11.9 — ACR +
    # Avg COM / Avg ACR ikut (NaN → ''); v3.16.1 — Barang Masuk ikut
    # (pola kolom numerik; NaN → '').
    for col in ("Saldo Akhir", "SO", "IN", "Barang Masuk", "COM", "ACR",
                "Avg COM", "Avg ACR", "Deviasi"):
        out[col] = out[col].map(DeviasiPopup._fmt_num)

    res = out[["Tanggal", "Saldo Akhir", "SO", "IN", "Barang Masuk",
               "Nomor", "Nomor PO", "COM", "ACR", "Avg COM", "Avg ACR",
               "Deviasi"]]
    # v3.11.9 — ekspos info rata-rata utk footer popup (set pada frame
    # FINAL — pandas attrs tidak selalu propagasi lewat seleksi kolom).
    if h is not None:
        res.attrs["avg_days"] = _avg_days
        res.attrs["avg_h"] = h
        # v3.13.0 — median d & d(H) utk footer (None bila < 3 hari
        # valid — mirror ambang com_analisa).
        res.attrs["med_d"] = _med_d
        res.attrs["d_h"] = _d_h
    return res


def show_deviasi_popup(parent, data: pd.DataFrame, nama_barang: str,
                       nama_resto: str, satuan: str | None = None,
                       h: int | None = None,
                       saldo_sistem_map: dict | None = None,
                       saldo_sistem_mode: str = "4217",
                       mark_tgl=None, cek_text=None):
    """Buka popup ringkas utk pasangan (barang, resto).

    Dipanggil dari DeviasiView._on_double_click (tab Deviasi GR & PCS,
    termasuk window clone ⛶ — event.widget-agnostic).

    v3.18.5 — mark_tgl: tanggal KEJADIAN shift pasangan (dari tab 🚨
    Radar Anomali — rec['tgl_shift']): sel Tanggal baris itu diberi ⚑ +
    latar amber kuat + keterangan footer (user: "kasih tanda dong di
    bagian tanggal nya yang terpicu nya"). None/pemanggil lama → tanpa
    penanda (perilaku tab 📦/🧩 tak berubah).

    v3.19.2 — param in_detail DIHAPUS bersama kolom "Keterangan PO"
    (user: "kolom keternagan PO juga hapus aja ya, hapus juga dead
    code nya") — potensi PO tetap hidup sbg segmen CEK tabel utama.

    v3.11.59 — FIX POPUP 42.17 (P1): saldo_sistem_map +
    saldo_sistem_mode diteruskan dari view (peta folder '6. 42.17' +
    mode "4217"/"pivot") supaya Saldo Akhir baris H → Deviasi popup
    identik kolom Sistem/Deviasi tabel utama (lihat
    build_popup_rows v3.11.59). None/default → perilaku lama
    (running-stock; test kompatibel).

    v3.20.0 — cek_text: teks CEK MENTAH baris sumber (deviasi_view
    meneruskan _cek_map) → kartu 'TEMUAN CEK' per-segmen di atas tabel
    (rincian lengkap sel Cek — pelengkap mode Ringkas). None → tanpa
    kartu (pemanggil lama/radar — perilaku lama utuh).
    """
    title = f"{nama_barang} — {nama_resto}"
    if satuan:
        title += f"  ({satuan})"

    rows = build_popup_rows(data, nama_barang, nama_resto, satuan=satuan,
                            h=h,
                            saldo_sistem_map=saldo_sistem_map,
                            saldo_sistem_mode=saldo_sistem_mode)
    h_label = _fmt_tanggal(h) if h is not None else ""
    popup = DeviasiPopup(parent, title, rows, h_label=h_label,
                         mark_tgl=mark_tgl, cek_text=cek_text)
    return popup
