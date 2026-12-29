"""views/in_selisih_view.py — tab 📤 Rekap Selisih IN (PySide6).

Compute via engine Tk-shared (``_compute_base`` + ``_prepare_rows`` +
``_ensure_maps`` + ``_build_audit_notes`` + ``_detail_for`` — parity
penuh rumus rekonsiliasi audit). Mode Tabel/Analisa + MODE HITUNG
(Bulan Ini / Lalu + Ini) + SKOR RESTO leaderboard + popup rincian IN
(kunci kanonik + tanggal mentah — parity v3.16.0 FIX M-1/6d2-05).

v3.21.1 AUDIT FIX (deep audit migrasi):
- Engine LENGKAP: audit_df (dari audit_result['df'/'df_bulan_ini']
  sesuai MODE HITUNG) + _ensure_maps/_build_audit_notes + peta
  satuan/kategori + _cell_tags (dulu AttributeError — tab mati total).
- Capture identitas cache (data/in_detail/audit_df) di worker +
  _pending queue (parity FIX D-01/B-08 Tk).
- Popup: kedua sisi nama KANONIK + tanggal mentah dari payload keys.
- Warna status fg+bg mirror VBA (_STATUS_TAG_CFG) + minus merah
  per sel (neg_cells).
- Rentang tanggal: validasi + swap kronologis + Enter.
- Default KATEGORI rekap-deviasi diterapkan saat load (v3.9.22).
- Export: dialog kolom audit + mode sort → build_selisih_export_df
  (penuh, abaikan filter display) — async.
"""
from __future__ import annotations

import logging
import math
from typing import ClassVar

import pandas as pd
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.business.export_sheets import build_selisih_export_df

from ..theme import NEG_FG
from ..widgets import (
    Card,
    DataTable,
    EmptyState,
    FlowLayout,
    TableFullscreenHost,
    WLabel,
    icon_header,
    info_box,
    make_busy_indicator,
    make_column_menu_button,
    make_find_button,
    make_fullscreen_button,
    make_sort_menu_button,
    warn_box,
)
from .common import payload_to_df

_LOG = logging.getLogger("stock_monitoring.ui_qt.inselisih")

# v3.23.10 — helper provider popup ⧩ (parity rantai filter
# _prepare_rows: rentang tanggal + ⧩ + Resto + only-selisih)
from src.business.export_sheets import tgl_range_mask as _tgl_range_mask
from src.business.in_selisih_engine import (
    _STATUS_TAG,
    _STATUS_TAG_CFG,
    COLUMNS,
)
from src.business.in_selisih_engine import (
    InSelisihEngineMixin as TkInSelisih,  # v3.23.0 — engine murni (DECOUPLING P1)
)
from src.business.in_selisih_engine import _format_col_values as _fmt_col_vals
from src.business.keterangan_selisih import KOLOM_KETERANGAN
from src.business.satuan_besar import KOLOM_RASIO_SATUAN, KOLOM_SATUAN_BESAR
from src.business.widgets_base import filter_disp_mask as _filter_disp_mask

# Warna status per LABEL (fg, bg) — mirror VBA ApplyStatusFormat
# (audit: dulu fg saja + palet salah — baris DEVIASI MURNI kehilangan
# fill salmon-nya).
_ST_COLORS = {
    label: (cfg["foreground"], cfg["background"])
    for tag, cfg in _STATUS_TAG_CFG.items()
    for label, t2 in _STATUS_TAG.items() if t2 == tag
}


def _tgl_chrono_key(v):
    """Kunci kronologis '25•' > '24•' … '31' (parity tgl_chrono_key)."""
    try:
        iv = int(float(str(v).replace(",", ".").rstrip("\u2022")))
    except (TypeError, ValueError):
        return (2, str(v))
    return (0, -iv) if iv < 0 else (1, iv)


def _parse_tgl(text) -> int | None:
    try:
        v = int(str(text).strip())
    except (TypeError, ValueError):
        return None
    return v if -31 <= v <= 31 else None


class _InSelisihEngine:
    """Method compute murni Tk-shared (duck-typed self) — LENGKAP."""

    _compute_base = TkInSelisih._compute_base
    _prepare_rows = TkInSelisih._prepare_rows
    _compute_analisa_rows = TkInSelisih._compute_analisa_rows
    _ensure_maps = TkInSelisih._ensure_maps
    _build_audit_notes = TkInSelisih._build_audit_notes
    _detail_for = TkInSelisih._detail_for
    COLUMNS = COLUMNS

    def __init__(self) -> None:
        self.data: pd.DataFrame | None = None
        self.in_detail: pd.DataFrame | None = None
        self.audit_df: pd.DataFrame | None = None
        self.audit_result: dict | None = None
        self._satuan_map: dict = {}
        self._kategori_map: dict = {}
        self._cached_base: pd.DataFrame | None = None
        # Identitas cache (FIX D-01/48-e Tk parity)
        self._cached_base_data = None
        self._cached_base_detail = None
        self._cached_base_audit = None
        self._scols_cache: dict = {}
        self._scols_cache_detail = None
        self._cell_tags = True


class InSelisihViewQt(QWidget):

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.engine = _InSelisihEngine()
        self._col_sel: dict[str, list | None] = {}
        self._tgl_from = "1"
        self._tgl_to = "31"
        self._only_selisih = True
        self._mode = "tabel"            # tabel | analisa
        self._mode_hitung = "bulan_ini"  # bulan_ini | lalu_ini
        self._dirty = False
        # v3.23.38 — LAZY TABS: dataset baru MENUNDA sampai tab
        # pertama dibuka (master-prompt audit §3) — termasuk
        # _apply_audit_mode/_apply_default_kategori yang tadinya
        # jalan penuh saat tersembunyi (profil: astype+strip full-
        # kolom di _apply_default_kategori @300k).
        self._pending_load = False
        self._busy = False
        self._pending = False
        self._worker = None
        self._keys: dict = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)
        self._card = Card()
        cl = self._card._lay
        cl.addWidget(icon_header(
            "Rekap Selisih IN", "export",
            tooltip="Rekonsiliasi barang masuk resto vs penerimaan "
                    "sistem (42.05+32.24+99.01) — hasil audit per "
                    "tanggal"))
        # v3.23.6 — AUDIT UI: baris filter me-wrap saat sempit.
        row = FlowLayout()
        self._cb_mode = QComboBox()
        self._cb_mode.addItem("📋 Tabel", "tabel")
        self._cb_mode.addItem("📈 Analisa", "analisa")
        self._cb_mode.currentIndexChanged.connect(self._on_mode)
        row.addWidget(self._cb_mode)
        self._cb_hitung = QComboBox()
        self._cb_hitung.addItem("📅 Bulan Ini", "bulan_ini")
        self._cb_hitung.addItem("📆 Lalu + Ini", "lalu_ini")
        self._cb_hitung.setToolTip(
            "MODE HITUNG — varian hasil audit: bulan berjalan saja, atau "
            "termasuk baris bulan lalu (tanggal 25•…31•). Otomatis naik "
            "ke 'Lalu + Ini' bila rentang tanggal menulis hari negatif.")
        self._cb_hitung.currentIndexChanged.connect(self._on_mode_hitung)
        row.addWidget(self._cb_hitung)
        row.addWidget(QLabel("TANGGAL"))
        self._ed_from = QLineEdit(self._tgl_from)
        self._ed_from.setFixedWidth(52)
        self._ed_from.returnPressed.connect(self._refresh)
        row.addWidget(self._ed_from)
        row.addWidget(QLabel("…"))
        self._ed_to = QLineEdit(self._tgl_to)
        self._ed_to.setFixedWidth(52)
        self._ed_to.returnPressed.connect(self._refresh)
        row.addWidget(self._ed_to)
        btn_apply = QPushButton("Apply")
        btn_apply.clicked.connect(self._refresh)
        row.addWidget(btn_apply)
        self._chk = QCheckBox("Hanya Selisih ≠ 0")
        self._chk.setChecked(True)
        self._chk.stateChanged.connect(self._refresh)
        row.addWidget(self._chk)
        row.addStretch(1)
        btn_reset = QPushButton("✕ Reset Filter")
        btn_reset.clicked.connect(self._reset)
        row.addWidget(btn_reset)
        self._btn_cols = make_column_menu_button(lambda: self._table)
        self._btn_fit = QPushButton("↔ Auto-Fit")
        self._btn_fit.setToolTip(
            "Hitung ulang lebar kolom agar pas viewport")
        self._btn_fit.clicked.connect(
            lambda: (setattr(self._table, '_pending_fit', True),
                     self._table._auto_columns()))
        row.addWidget(self._btn_cols)
        row.addWidget(self._btn_fit)
        # v3.23.25 — tombol urut EKSPLISIT (klik header JANGAN sort —
        # permintaan user) + tombol cari (konsistensi SEMUA tab).
        # Leaderboard SKOR RESTO sengaja TANPA tombol urut (tabel kecil
        # 190px + klik-baris = fokus — urut tak dibutuhkan).
        row.addWidget(make_sort_menu_button(lambda: self._table))
        row.addWidget(make_find_button(lambda: self._table))
        # v3.23.45 — AUDIT UX DEEP FIX P5: layar penuh Rekap Selisih
        # IN via helper reusable TableFullscreenHost (master-prompt
        # §6A — parity ⛶ Deviasi GR/PCS; state tabel utuh, tanpa
        # duplikat — hanya tabel UTAMA, bukan leaderboard skor resto).
        self._fs_host = TableFullscreenHost(
            self, lambda: self._table,
            lambda: "Rekap Selisih IN")
        row.addWidget(make_fullscreen_button(self._fs_host))
        # v3.23.20 — indikator lokal saat compute selisih berjalan
        # (user: "rekap selisih IN belum ada loading seperti tab
        # lainnya"; pola v3.23.7 task §5 pivot/deviasi).
        self._prog, self._lbl_busy = make_busy_indicator(
            "Menghitung selisih IN…")
        row.addWidget(self._prog)
        row.addWidget(self._lbl_busy)
        self._btn_export = QPushButton("💾 Export Excel")
        self._btn_export.clicked.connect(self._on_export)
        row.addWidget(self._btn_export)
        cl.addLayout(row)

        # --- leaderboard SKOR RESTO (parity Tk) ---------------------
        self._score_card = Card()
        sc = self._score_card._lay
        sc.addWidget(icon_header(
            "SKOR RESTO — selisih terbanyak (rentang + filter aktif)",
            "sort_desc",
            tooltip="Skor = n baris selisih + n tanggal. Klik baris = "
                    "fokus tabel ke resto itu."))
        self._tbl_score = DataTable()
        self._tbl_score.setMaximumHeight(190)
        self._tbl_score.setSortingEnabled(False)
        self._tbl_score.row_clicked.connect(self._on_score_click)
        sc.addWidget(self._tbl_score, 1)
        root.addWidget(self._score_card)

        self._table = DataTable()
        self._table.double_clicked.connect(self._on_double)
        self._table.setup_header_filters(
            [c[0] for c in COLUMNS], self._on_header_filter,
            lambda c: self._col_sel.get(c), self._hf_values)
        cl.addWidget(self._table, 1)
        self._footer = QLabel("Belum ada data.")
        self._footer.setObjectName("hint")
        self._footer.setWordWrap(True)
        cl.addWidget(self._footer)
        root.addWidget(self._card, 1)
        self._empty = EmptyState(
            "Belum ada data Rekap Selisih IN",
            "Jalankan pipeline di tab 🚀 Proses.",
            cta_text="🚀 Jalankan Pipeline",
            cta_cb=lambda: self._go_proses())
        self._empty.hide()
        root.addWidget(self._empty, 1)
        ctx.data_ready.connect(self._on_data_ready)

    # ------------------------------------------------------------
    def _go_proses(self) -> None:
        cb = getattr(self.ctx, "go_to_tab", None)
        if callable(cb):
            cb("proses")

    def on_shown(self) -> None:
        # v3.23.38 — LAZY TABS: tuntaskan muat tertunda DULU.
        # v3.23.38b — on_shown = klaim "tab dibuka": pending dimuat LANGSUNG (force), tanpa re-check should_load_now (re-check membuat defer tak berujung bila dipanggil programatik — parity test memanggil on_shown langsung).
        # v3.23.38b — jatuh ke cek _dirty: load_data in_selisih meng-gate _refresh pada isVisible() (parity Tk) → bila tersembunyi ia menyetel _dirty; tanpa fall-through, _dirty itu tak pernah dikonsumsi (on_shown sudah return) → _cached_base tak pernah dihitung saat on_shown dipanggil programatik (parity engine §4).
        if getattr(self, "_pending_load", False):
            self._pending_load = False
            self._on_data_ready_now(force=True)
        if self._dirty:
            self._dirty = False
            self._refresh()

    # ------------------------------------------------------------
    # v3.23.20 — indikator lokal compute (pola v3.23.7 task §5:
    # pivot/deviasi — sekarang tab Rekap Selisih IN juga).
    # ------------------------------------------------------------
    def _busy_on(self) -> None:
        self._prog.show()
        self._lbl_busy.show()

    def _busy_off(self) -> None:
        """Matikan indikator lokal (dipanggil di SEMUA jalur akhir:
        sukses / gagal / hasil-basi-dibuang) — tak ada spinner abadi."""
        self._prog.hide()
        self._lbl_busy.hide()

    # ------------------------------------------------------------
    def load_data(self, data: pd.DataFrame,
                  in_detail: pd.DataFrame | None = None,
                  audit_result: dict | None = None) -> None:
        eng = self.engine
        eng.data = data
        eng.in_detail = in_detail
        eng.audit_result = audit_result
        self._gen = getattr(self, "_gen", 0) + 1   # invalidasi in-flight
        # varian audit (parity Tk load_data)
        ml = 31
        if audit_result:
            try:
                ml = int(audit_result.get("month_len") or 31)
            except (TypeError, ValueError):
                ml = 31
        self._month_len = ml if 28 <= ml <= 31 else 31
        # mode di-RESET ke default (parity Tk: bulan ini + rentang 1..N)
        self._mode_hitung = "bulan_ini"
        self._cb_hitung.blockSignals(True)
        self._cb_hitung.setCurrentIndex(0)
        self._cb_hitung.blockSignals(False)
        self._ed_from.setText("1")
        self._ed_to.setText(str(self._month_len))
        # filter state di-reset (parity _reset_filter_states)
        self._col_sel = {}
        self._apply_audit_mode()
        self._reset_cache()
        # default KATEGORI rekap-deviasi (parity _apply_default_kategori)
        self._apply_default_kategori()
        if data is None or data.empty:
            self._show_empty()
            self._footer.setText(
                "Belum ada data — 0 baris terbaca dari pipeline "
                "(cek folder data / RootPath di tab Config).")
            return
        self._show_content()
        if self.isVisible():
            self._refresh()
        else:
            self._dirty = True

    def _apply_audit_mode(self) -> None:
        """audit_df per MODE HITUNG (parity _apply_audit_mode Tk)."""
        eng = self.engine
        ar = eng.audit_result or {}
        if self._mode_hitung == "bulan_ini" and \
                ar.get("df_bulan_ini") is not None:
            eng.audit_df = ar.get("df_bulan_ini")
        else:
            eng.audit_df = ar.get("df")
        self._reset_cache()

    def _reset_cache(self) -> None:
        eng = self.engine
        eng._cached_base = None
        eng._cached_base_data = None
        eng._cached_base_detail = None
        eng._cached_base_audit = None
        eng._satuan_map = {}
        eng._kategori_map = {}

    def _show_empty(self) -> None:
        self._card.hide()
        self._score_card.hide()
        self._empty.show()

    def _show_content(self) -> None:
        self._empty.hide()
        self._card.show()
        self._score_card.show()

    def _on_data_ready(self) -> None:
        # v3.23.6 — AUDIT RESPONSIVENESS (task §4): jangan kerjakan
        # load berat di rantai emisi SINKRON data_ready (semua slot
        # view berantai = SATU blok event-loop → GUI beku; profil
        # 120k: Σ load 7 view + config card ≈ 1,8s SATU blok).
        # Antre ke event loop (FIFO, satu view per iterasi → loop
        # bisa memproses input/paint ANTAR view) — body membaca ulang
        # ctx saat dieksekusi sehingga selalu dataset TERBARU (bukan
        # snapshot saat dijadwalkan; antrean FIFO = hasil lama tak
        # pernah menimpa dataset baru).
        self.ctx.defer_heavy(self._on_data_ready_now)

    def _on_data_ready_now(self, force: bool = False) -> None:
        # v3.23.40 — GUARD IDENTITAS DATASET (pola deviasi v3.23.38):
        # dataset yang SUDAH dimuat TIDAK dimuat ulang (menutup race
        # double-compute closure kembar antrean defer). Ketiga input
        # (append1/in_detail/audit_result) selalu berganti bersama
        # per run — cukup cek ketiganya by-identity.
        if (self.ctx.append1_df is not None or self.ctx.audit_result) and (
                self.engine.data is not self.ctx.append1_df
                or self.engine.in_detail is not self.ctx.in_detail_df
                or self.engine.audit_result is not self.ctx.audit_result):
            # v3.23.38 — LAZY TABS: view tersembunyi TIDAK compute —
            # tandai _pending_load; on_shown (tab dibuka) memuat dgn
            # dataset TERBARU.
            from .common import should_load_now
            if force or should_load_now(self):
                self.load_data(self.ctx.append1_df,
                               self.ctx.in_detail_df,
                               self.ctx.audit_result)
            else:
                self._pending_load = True
                self._dirty = False   # superseded oleh muat penuh

    def on_kategori_manual_changed(self) -> None:
        """Kategori manual berubah (tab ⚙️ Config instant-apply) —
        parity Tk in_selisih_view (v3.11.58: dulu TERLEWAT — kolom
        KATEGORI + filter ⧩ default 'Deviasi' basi sampai re-run):
        invalidasi cache kategori/base lalu render ulang."""
        if ((self.engine.data is None or self.engine.data.empty)
                and (self.engine.audit_result is None)):
            return
        self.engine._kategori_map = {}
        self.engine._cached_base = None
        self.engine._cached_base_data = None
        self.engine._cached_base_detail = None
        self.engine._cached_base_audit = None
        if self.isVisible():
            self._refresh()
        else:
            self._dirty = True

    def _on_mode(self, *_a) -> None:
        self._mode = self._cb_mode.currentData()
        self._refresh()

    def _on_mode_hitung(self, *_a) -> None:
        self._mode_hitung = self._cb_hitung.currentData()
        self._apply_audit_mode()
        # v3.23.5 — AUDIT FIX 1-f#4: ganti MODE HITUNG me-reset rentang
        # tanggal (parity Tk _on_mode_change — dulu rentang tetap 1..N
        # sehingga mode '📆 Lalu + Ini' mengubah varian compute TANPA
        # menampilkan baris 25•..31• sampai user mengetik start negatif
        # manual; arah sebaliknya sudah otomatis via _validated_range).
        if self._mode_hitung == "lalu_ini":
            self._ed_from.setText("-25")
        else:
            self._ed_from.setText("1")
        self._ed_to.setText(str(getattr(self, "_month_len", 31)))
        self._refresh()

    def _apply_default_kategori(self) -> None:
        """Seleksi default KATEGORI = nilai rekap-deviasi yang hadir
        (parity _apply_default_kategori v3.9.49)."""
        eng = self.engine
        for df in (eng.audit_df, eng.data):
            if df is None or getattr(df, "empty", True):
                continue
            if "KATEGORI" not in getattr(df, "columns", []):
                continue
            from src.pipeline.helpers import KATEGORI_GABUNGAN_VALUES
            # v3.23.38 — PERF (zero-logic) UNIQUE-FIRST: jalur lama
            # `astype(str).str.strip()` FULL-KOLOM + `(vals == v).any()`
            # per nilai gabungan (profil @300k: ±0,2-0,3s per frame,
            # dipanggil di load_data). Ekuivalensi terbukti: 
            # (vals == v).any() ⟺ v ∈ {strip(str(x)) unik}; urutan
            # kemunculan PERTAMA stripped dipertahankan (dict-seen
            # ordered) supaya _dev[0] IDENTIK dgn vals.unique() lama.
            _seen: dict[str, None] = {}
            for x in df["KATEGORI"].dropna().unique():
                _s = str(x).strip()
                if _s and _s not in _seen:
                    _seen[_s] = None
            have = [v for v in KATEGORI_GABUNGAN_VALUES
                    if v in _seen]
            if have:
                self._col_sel["KATEGORI"] = have
                return
            # fallback legacy 'Deviasi' — NILAI DATA PERSIS (parity Tk
            # _default_kategori_value; audit FIX: literal 'Deviasi' tak
            # cocok data 'DEVIASI' → 0 baris palsu)
            _dev = [v for v in _seen
                    if v.upper() == "DEVIASI"]
            if _dev:
                self._col_sel["KATEGORI"] = [str(_dev[0])]
                return

    def _on_header_filter(self, col: str, values) -> None:
        self._col_sel[col] = values
        self._refresh()

    def _hf_values(self, col: str) -> list | None:
        """v3.23.10 — provider nilai popup ⧩ (AutoFilter Excel; parity
        deviasi _hf_values v3.23.9).

        Daftar nilai = nilai TERFORMAT dari baris yang lolos filter LAIN
        (rentang tanggal + ⧩ kolom lain + filter Resto + checkbox 'Hanya
        Selisih ≠ 0'; kolom ``col`` sendiri DIKECUALIKAN) — replay PERSIS
        urutan & semantik engine._prepare_rows supaya popup = AutoFilter
        Excel. Tanpa provider, popup membaca df model = hasil filter
        AKTIF termasuk filter kolom sendiri → nilai lain lenyap dari
        popup (bug P0 v3.23.9). Return None = fallback (base belum
        terhitung / data kosong).
        """
        eng = self.engine
        base = getattr(eng, "_cached_base", None)
        if base is None or getattr(base, "empty", True):
            return None
        rng = self._validated_range()
        if rng is None:
            return None
        f = base
        try:
            f = f[_tgl_range_mask(f["Tanggal"], rng[0], rng[1])]
            # ⧩ kolom lain (Resto diterapkan SETELAH — parity engine)
            for c, sel in self._col_sel.items():
                if c == col or sel is None or c == "Resto":
                    continue
                if c in f.columns:
                    fmt = _fmt_col_vals(c, f[c])
                    f = f[_filter_disp_mask(fmt, sel)]
            resto_sel = None if col == "Resto" \
                else self._col_sel.get("Resto")
            if resto_sel is not None and "Resto" in f.columns:
                fmt_r = _fmt_col_vals("Resto", f["Resto"])
                f = f[_filter_disp_mask(fmt_r, resto_sel)]
            if (self._chk.isChecked() and "Selisih IN" in f.columns
                    and col != "Selisih IN"):
                sv = pd.to_numeric(f["Selisih IN"],
                                   errors="coerce").fillna(0)
                f = f[sv != 0]
        except (KeyError, TypeError, ValueError):
            return None
        if f is None or f.empty or col not in f.columns:
            return []   # empty-state popup (bukan 'semua terpilih')
        fmt = _fmt_col_vals(col, f[col])
        vc = fmt.value_counts(dropna=False)
        out: list[tuple[str, int]] = []
        for val, n in vc.items():
            disp = "" if val is None or (
                isinstance(val, float) and math.isnan(val)) else str(val)
            out.append((disp, int(n)))
        return out

    def _reset(self) -> None:
        # v3.23.62 — FIX B.4 (deep reset audit): reset kini MENCERMINKAN
        # penuh mekanisme reset load_data (parity Tk _reset_filter_states
        # + _apply_audit_mode + _apply_default_kategori), bukan hanya
        # rentang tanggal:
        #  - MODE HITUNG kembali ke 'bulan_ini' (dulu reset membiarkan
        #    '📆 Lalu + Ini' aktif → rentang 1..N di-render dgn varian
        #    audit bulan-lalu+ini ≠ kondisi default; combo juga tak
        #    sinkron dgn audit_df yang dipakai engine);
        #  - audit_df kembali df_bulan_ini + cache base diinvalidasi
        #    (identitas cache _cached_base_audit berganti varian);
        #  - filter header kembali BERSIH lalu KATEGORI dipasang ke
        #    default rekap-deviasi (kontrak aplikasi _apply_default_
        #    kategori — sama dgn load_data; dulu _col_sel={} MENGHAPUS
        #    default kategori → hasil reset ≠ hasil muat awal);
        #  - checkbox 'Hanya Selisih ≠ 0' kembali ON.
        # Mode tampilan Tabel/Analisa sengaja TIDAK disentuh (preferensi
        # tampilan, bukan filter data).
        self._col_sel = {}
        self._mode_hitung = "bulan_ini"
        self._cb_hitung.blockSignals(True)
        self._cb_hitung.setCurrentIndex(0)
        self._cb_hitung.blockSignals(False)
        self._apply_audit_mode()        # audit_df → df_bulan_ini + reset cache
        self._apply_default_kategori()  # default KATEGORI rekap-deviasi
        self._ed_from.setText("1")
        self._ed_to.setText(str(getattr(self, "_month_len", 31)))
        # v3.23.62 — FIX B.3 (refresh ganda): checkbox terhubung LANGSUNG
        # ke _refresh (stateChanged); setChecked(True) saat sebelumnya
        # OFF memicu refresh pertama dgn state setengah-reset, lalu
        # _refresh() di akhir jalan lagi (worker duplikat lewat antrean
        # _pending). blockSignals selama reset; SATU _refresh di akhir
        # menjalankan semuanya (pola deviasi _reset_filter v3.23.26).
        self._chk.blockSignals(True)
        self._chk.setChecked(True)
        self._chk.blockSignals(False)
        self._refresh()

    # ------------------------------------------------------------
    def _validated_range(self) -> tuple[int, int] | None:
        t1 = _parse_tgl(self._ed_from.text())
        t2 = _parse_tgl(self._ed_to.text())
        if t1 is None or t2 is None:
            warn_box(self, "Tanggal",
                     "Rentang tanggal harus angka bulat −31…31 "
                     "(bulan lalu ditulis negatif, mis. −25).")
            return None
        if _tgl_chrono_key(t1) > _tgl_chrono_key(t2):
            t1, t2 = t2, t1
            self._ed_from.setText(str(t1))
            self._ed_to.setText(str(t2))
        # auto-upgrade MODE HITUNG bila rentang menulis hari negatif
        # (parity Tk _on_tanggal_change v3.11.1)
        if t1 < 0 and self._mode_hitung != "lalu_ini":
            self._mode_hitung = "lalu_ini"
            self._cb_hitung.blockSignals(True)
            self._cb_hitung.setCurrentIndex(1)
            self._cb_hitung.blockSignals(False)
            self._apply_audit_mode()
        return t1, t2

    def _refresh(self) -> None:
        eng = self.engine
        if eng.data is None or eng.data.empty:
            self._footer.setText("Belum ada data.")
            return
        rng = self._validated_range()
        if rng is None:
            return
        if self._busy:
            self._pending = True
            return
        self._busy = True
        # v3.23.20 — indikator lokal ON (hilang di SEMUA jalur akhir:
        # done normal / done hasil-basi / on_fail).
        self._busy_on()
        self._gen = getattr(self, "_gen", 0) + 1
        gen = self._gen
        t1, t2 = rng
        st = {
            "col_sel": {c: s for c, s in self._col_sel.items()
                        if s is not None},
            "tgl_start": t1,
            "tgl_end": t2,
            "only_selisih": self._chk.isChecked(),
        }

        def work():
            # Capture identitas SEKALI di awal job (FIX D-01 Tk parity)
            data = eng.data
            in_detail = eng.in_detail
            audit_df = eng.audit_df
            if (eng._cached_base is None
                    or eng._cached_base_data is not data
                    or eng._cached_base_detail is not in_detail
                    or eng._cached_base_audit is not audit_df):
                base = eng._compute_base(data, audit_df, in_detail)
                eng._cached_base = base
                eng._cached_base_data = data
                eng._cached_base_detail = in_detail
                eng._cached_base_audit = audit_df
            return eng._prepare_rows(st)

        def done(payload):
            if gen != getattr(self, "_gen", 0):
                # v3.23.5 — AUDIT FIX 2-a#3 (P1): flush antrean pending
                # (dulu dibuang → render data baru tak pernah jalan).
                self._busy = False
                self._busy_off()
                if self._pending:
                    self._pending = False
                    self._refresh()
                return
            self._busy = False
            self._busy_off()
            self._keys = payload.get("keys", {})
            self._render(payload)
            if self._pending:
                self._pending = False
                self._refresh()

        def on_fail(msg, _tb):
            # v3.23.5 — AUDIT FIX 2-a#3: antrean request terbaru tetap
            # dijalankan pasca-error worker lama (dulu dibuang).
            self._busy = False
            self._busy_off()
            _LOG.error("compute selisih gagal: %s", msg, exc_info=True)
            self._footer.setText(f"⚠ Gagal menghitung: {msg}")
            if self._pending:
                self._pending = False
                self._refresh()

        from ..workers import FunctionWorker
        self._worker = FunctionWorker(work, parent=self)
        self._worker.done.connect(done)
        self._worker.failed.connect(on_fail)
        self._worker.finished.connect(self._worker.deleteLater)
        self._worker.start()

    # ------------------------------------------------------------
    def _render(self, payload: dict) -> None:
        if self._mode == "analisa":
            self._render_analisa(payload)
            return
        items = payload.get("items", [])
        col_ids = [c[0] for c in COLUMNS]
        model = self._table.model_()
        model.set_row_key_column("__iid")
        if not items:
            # v3.23.11 — AUDIT UI (P2): jalur tabel penuh (fit header
            # tetap jalan utk tabel kosong; parity argumen render normal)
            self._table.set_dataframe(
                pd.DataFrame(columns=col_ids),
                narrow_hide=["Kode IT/RI", "Catatan Audit", "Satuan",
                             "KATEGORI", "PO Menunggu", "Saldo", "COM"],
                priority_cols=["Resto", "Tanggal", "Nama Barang",
                               "Selisih IN", KOLOM_SATUAN_BESAR,
                               KOLOM_RASIO_SATUAN, KOLOM_KETERANGAN,
                               "Hasil Audit"])
            self._footer.setText(payload.get("status", "Tidak ada data."))
            self._render_scores(payload.get("resto_scores") or [])
            return
        df, _iids = payload_to_df(items, col_ids, check_col=None)

        # minus merah PER SEL (parity neg_cells FIX C-04)
        hl = {}
        for iid, col in payload.get("neg_cells", []) or []:
            hl[(str(iid), str(col))] = (None, NEG_FG, False)
        model.set_highlight_cells(hl)

        # warna status fg+bg mirror VBA (audit FIX)
        def _row_colors(rec: dict):
            c = _ST_COLORS.get(str(rec.get("Hasil Audit", "")))
            return (c[0], c[1]) if c else (None, None)

        model.set_row_colors(_row_colors)
        model.set_numeric_columns(
            ["Tanggal", "Hasil SO", "COM", "Barang Masuk", "IN",
             "Selisih IN", "Saldo", "PO Menunggu"])
        # Tanggal sort KRONOLOGIS ('25•' dulu — parity _parse_tgl_chrono)
        model.set_sort_parser("Tanggal", _tgl_chrono_key)
        self._table.set_dataframe(
            df,
            narrow_hide=["Kode IT/RI", "Catatan Audit", "Satuan",
                         "KATEGORI", "PO Menunggu", "Saldo", "COM"],
            # v3.23.42 — kolom presentasi Satuan Besar jadi kolom
            # PRIORITAS (terlihat wajar di semua lebar — tak perlu
            # diaktifkan manual; teks → sort/filter ⧩ tetap jalan).
            # v3.23.43 — + "Rasio Satuan" (task §5: tampil konsisten).
            # v3.23.58 — + "Keterangan" (kanan Rasio Satuan).
            priority_cols=["Resto", "Tanggal", "Nama Barang",
                           "Selisih IN", KOLOM_SATUAN_BESAR,
                           KOLOM_RASIO_SATUAN, KOLOM_KETERANGAN,
                           "Hasil Audit"])
        self._footer.setText(payload.get("status", ""))
        self._render_scores(payload.get("resto_scores") or [])

    # ------------------------------------------------------------
    _SCORE_COLS: ClassVar[list[str]] = ["Resto", "Baris Selisih", "Tanggal", "Σ|Selisih|",
                   "Skor"]

    def _render_scores(self, scores: list) -> None:
        model = self._tbl_score.model_()
        if not scores:
            # v3.23.11 — AUDIT UI (P2): jalur tabel penuh (header difit)
            self._tbl_score.set_dataframe(
                pd.DataFrame(columns=self._SCORE_COLS), sort_desc="Skor")
            return
        scores = sorted(scores, key=lambda s: -int(s.get("skor", 0)))
        rows = [{
            "Resto": s.get("resto", ""),
            "Baris Selisih": int(s.get("n_items", 0)),
            "Tanggal": int(s.get("n_dates", 0)),
            "Σ|Selisih|": float(s.get("sum_abs", 0.0)),
            "Skor": int(s.get("skor", 0)),
        } for s in scores[:12]]
        df = pd.DataFrame(rows)
        model.set_numeric_columns(self._SCORE_COLS[1:])
        self._tbl_score.set_dataframe(df, sort_desc="Skor")

    def _on_score_click(self, rec: dict) -> None:
        """Klik resto di leaderboard → fokus tabel ke resto itu
        (parity Tk — board TIDAK ikut terfilter)."""
        resto = str(rec.get("Resto", ""))
        if not resto:
            return
        cur = self._col_sel.get("Resto")
        self._col_sel["Resto"] = None if cur == [resto] else [resto]
        self._refresh()

    # ------------------------------------------------------------
    _ANALISA_COLS: ClassVar[list[str]] = ["Resto", "Tanggal", "Nama Barang", "Selisih IN",
                     "Selisih IN (Satuan Besar)", "Rasio Satuan",
                     "Keterangan", "KATEGORI"]

    def _render_analisa(self, payload: dict) -> None:
        an = payload.get("analisa") or {}
        rows = an.get("rows") or []
        rows_besar = an.get("rows_besar") or []
        rows_rasio = an.get("rows_rasio") or []
        model = self._table.model_()
        if not rows:
            model.set_dataframe(
                pd.DataFrame(columns=self._ANALISA_COLS))
            self._footer.setText(
                "Tidak ada baris selisih ≠ 0 pada rentang/filter ini.")
            self._render_scores(payload.get("resto_scores") or [])
            return
        # v3.23.42 — kolom analisa "Selisih IN (Satuan Besar)": string
        # uraian kemasan SEJAJAR rows (payload engine rows_besar —
        # kontrak 5-tuple rows lama TAK berubah); selaras panjang dgn
        # guard defensif bila payload lama tanpa rows_besar. Posisi
        # uraian = SEBELUM KATEGORI (paritas urutan _ANALISA_COLS).
        # v3.23.43 — + "Rasio Satuan" (rows_rasio) tepat setelah uraian
        # (guard defensif payload lama — paritas pola rows_besar).
        if len(rows_besar) < len(rows):
            rows_besar = list(rows_besar) + [""] * (len(rows) - len(rows_besar))
        if len(rows_rasio) < len(rows):
            rows_rasio = list(rows_rasio) + [""] * (len(rows) - len(rows_rasio))
        # v3.23.58 — baris "Keterangan" SEJAJAR (payload lama tanpa
        # rows_keterangan → guard panjang — paritas rows_besar/rows_rasio).
        rows_ket = an.get("rows_keterangan") or []
        if len(rows_ket) < len(rows):
            rows_ket = list(rows_ket) + [""] * (len(rows) - len(rows_ket))
        df = pd.DataFrame(
            [r[:4] + (sb, rs, ket) + r[4:]
             for r, sb, rs, ket in zip(rows, rows_besar, rows_rasio,
                                        rows_ket)],
            columns=self._ANALISA_COLS)
        model.set_row_key_column("__iid")
        df = df.assign(
            __iid=[f"a{i}" for i in range(len(df))],
            _abs=df["Selisih IN"].abs(),
        ).sort_values("_abs", ascending=False).drop(columns="_abs") \
            .reset_index(drop=True)

        def _row_colors(rec: dict):
            v = rec.get("Selisih IN")
            try:
                return ("#15803d", None) if float(v) > 0 \
                    else ("#dc2626", None)
            except (TypeError, ValueError):
                return (None, None)

        model.set_row_colors(_row_colors)
        model.set_numeric_columns(["Selisih IN"])
        model.set_sort_parser("Tanggal", _tgl_chrono_key)
        self._table.set_dataframe(df, sort_desc="Selisih IN",
                                  narrow_hide=["KATEGORI"])
        self._footer.setText(
            f"{an.get('n_selisih', 0)} baris selisih ≠ 0 dari "
            f"{an.get('n_total', 0)} baris · Σ|selisih| "
            f"{an.get('sum_abs', 0.0):,.0f} · {an.get('n_resto', 0)} "
            f"resto · {an.get('n_barang', 0)} barang".replace(",", "."))
        self._render_scores(payload.get("resto_scores") or [])

    # ------------------------------------------------------------
    def _on_double(self, rec: dict) -> None:
        """Popup rincian IN (parity InDetailPopup — kunci kanonik +
        tanggal MENTAH dari payload keys, bukan label display)."""
        eng = self.engine
        iid = str(rec.get("__iid", ""))
        key = self._keys.get(iid, {})
        resto = str(key.get("resto") or rec.get("Resto", ""))
        barang = str(key.get("barang") or rec.get("Nama Barang", ""))
        tgl = key.get("tgl")
        det = eng._detail_for(resto, barang, tgl)
        dlg = QDialog(self.window())
        dlg.setWindowTitle(f"Rincian IN — {barang} · {resto}")
        dlg.resize(900, 540)
        lay = QVBoxLayout(dlg)
        tgl_lab = str(rec.get("Tanggal", ""))
        t = WLabel(f"{barang} — {resto} · Tanggal {tgl_lab}")
        t.setStyleSheet("font-weight: 700;")
        lay.addWidget(t)
        # chip ringkasan (parity Tk: IN total / BM / SO kemarin /
        # Selisih IN / COM — nilai mentah dari payload keys)
        chips = []
        try:
            if key.get("selisih") is not None:
                chips.append(f"Selisih IN: {key['selisih']:,.0f}"
                             .replace(",", "."))
            if key.get("bm") is not None:
                chips.append(f"Barang Masuk: {key['bm']:,.0f}"
                             .replace(",", "."))
            if key.get("so_kemarin") is not None:
                chips.append(f"SO Kemarin: {key['so_kemarin']:,.0f}"
                             .replace(",", "."))
            if key.get("com") is not None:
                chips.append(f"COM: {key['com']:,.0f}".replace(",", "."))
        except (TypeError, ValueError):
            pass
        if chips:
            c = WLabel("   ·   ".join(chips))
            c.setStyleSheet("font-weight: 600; color: #0f766e;")
            lay.addWidget(c)
        tbl = DataTable()
        cols = ["SOURCE IN", "Nomor", "Nomor PO", "Qty",
                "#Tgl/Jam Pembuatan IT"]
        have = [c for c in cols if c in (det.columns.tolist()
                                         if det is not None else [])]
        model = tbl.model_()
        model.set_numeric_columns(["Qty"])
        tbl.set_dataframe(det[have].reset_index(drop=True)
                          if det is not None and not det.empty
                          else pd.DataFrame(columns=have))
        lay.addWidget(tbl, 1)
        if det is None or det.empty:
            e = WLabel("Tidak ada dokumen IN untuk kombinasi ini.")
            e.setObjectName("muted")
            lay.insertWidget(1, e)
        btn = QPushButton("Tutup")
        btn.clicked.connect(dlg.close)
        lay.addWidget(btn)
        dlg.show()

    # ------------------------------------------------------------
    def _on_export(self) -> None:
        """Export penuh via build_selisih_export_df (dialog kolom audit
        + mode sort — parity Tk _export_options_dialog/_do_export)."""
        # audit — cegah trigger ganda: export sebelumnya masih hidup di
        # thread → info + batal (pola config_view _worker; cek liveness —
        # attr tak pernah dikosongkan setelah selesai, RuntimeError
        # shiboken = "selesai").
        _w = getattr(self, "_export_worker", None)
        if _w is not None:
            try:
                _busy = bool(_w.isRunning())
            except RuntimeError:
                _busy = False
            if _busy:
                info_box(self, "Export",
                         "Pekerjaan export sebelumnya masih berjalan — "
                         "tunggu selesai dulu.")
                return
        from PySide6.QtWidgets import (
            QCheckBox as _QChk,
        )
        from PySide6.QtWidgets import (
            QDialogButtonBox as _QBB,
        )
        from PySide6.QtWidgets import (
            QFileDialog,
        )
        from PySide6.QtWidgets import (
            QRadioButton as _QRB,
        )

        from src.business.export_sheets import AUDIT_EXPORT_COLUMNS
        base = self.engine._cached_base
        if base is None or base.empty:
            info_box(self, "Export",
                     "Belum ada data rekap — jalankan pipeline dulu.")
            return
        rng = self._validated_range()
        if rng is None:
            return
        t1, t2 = rng

        dlg = QDialog(self)
        dlg.setWindowTitle("Export Rekap Selisih IN")
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel("Kolom audit tambahan:"))
        chk_map: dict[str, _QChk] = {}
        for col in AUDIT_EXPORT_COLUMNS:
            c = _QChk(col)
            c.setChecked(True)
            chk_map[col] = c
            lay.addWidget(c)
        lay.addWidget(QLabel("Urutan baris:"))
        rb1 = _QRB("Resto → Nama Barang → Tanggal (default)")
        rb1.setChecked(True)
        rb2 = _QRB("Resto → Tanggal → Nama Barang")
        lay.addWidget(rb1)
        lay.addWidget(rb2)
        bb = _QBB(_QBB.StandardButton.Ok | _QBB.StandardButton.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        lay.addWidget(bb)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        audit_cols = [c for c, w in chk_map.items() if w.isChecked()]
        sort_mode = ("resto_barang_tanggal" if rb1.isChecked()
                     else "resto_tanggal_barang")

        path, _f = QFileDialog.getSaveFileName(
            self, "Export Rekap Selisih IN", "selisih_in_per_resto.xlsx",
            "Excel Workbook (*.xlsx)")
        if not path:
            return
        base_snap = base

        def work():
            df = build_selisih_export_df(
                base_snap, tgl_start=t1, tgl_end=t2,
                audit_cols=audit_cols, sort_mode=sort_mode)
            import pandas as _pd
            with _pd.ExcelWriter(path, engine="openpyxl") as wr:
                from src.business.export_sheets import write_selisih_sheet
                write_selisih_sheet(wr, df)
            return {"n": len(df), "path": path}

        def done(res):
            if not res["n"]:
                warn_box(self, "Export",
                         "Tidak ada baris dalam rentang tanggal ini.")
                return
            self.ctx.log(f"📤 Export Rekap Selisih IN → {res['path']} "
                         f"({res['n']} baris)")
            self.ctx.set_status(
                f"✓ Export {res['n']} baris → {res['path']}", "done")

        def on_fail(msg, _tb):
            locked = "Permission denied" in msg or "being used" in msg
            if locked:
                warn_box(self, "Export",
                         "File sedang dibuka di Excel — tutup dulu lalu "
                         f"ulangi.\n\n{msg}")
            else:
                warn_box(self, "Export", f"Export gagal:\n{msg}")
            self.ctx.set_status(f"⚠ Export gagal: {msg}", "error")

        from ..workers import FunctionWorker
        self._export_worker = FunctionWorker(work, parent=self)
        self._export_worker.done.connect(done)
        self._export_worker.failed.connect(on_fail)
        self._export_worker.finished.connect(
            self._export_worker.deleteLater)
        self._export_worker.start()
