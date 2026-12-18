"""models.py — StockDataFrameModel(QAbstractTableModel) di atas DataFrame.

Adaptasi PandasTableModel Waste v2.21.1 + kebutuhan Stock Monitoring:
- DataFrame sumber data (TANPA cap baris buatan — virtualized).
- Nilai bisa STRING TERFORMAT (payload view Tk — WYSIWYG parity) atau
  numerik mentah (diformat fmt_id saat display).
- Sorting numeric-aware DI DALAM MODEL (pola Waste: tanpa proxy) dengan
  parser format Indonesia (parity _parse_num_id) utk kolom string numerik.
- Pewarnaan: BackgroundRole/ForegroundRole/FontRole — minus merah,
  zero abu, highlight sel (rowkey, kolom), heatmap per kolom, warna
  baris per label (fg/bg), zebra per grup.
- Checkbox per baris (kolom ✓ — parity FollowUpStore) via CheckStateRole
  + setData + signal check_toggled; pembaruan SATU SEL (dataChanged),
  bukan reset model.
- Header dinamis (alias display — parity _col_display_name) + tooltip
  header.
- Penanganan DataFrame kosong & NaN ('-' / '').
"""
from __future__ import annotations

import logging
import math
import re
from collections.abc import Callable, Iterable
from typing import Any

import numpy as np
import pandas as pd
from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, Signal
from PySide6.QtGui import QColor, QFont

# v3.23.40 — AUDIT PERF P2: unique-first twin .map utk kunci sort —
# parser hanya dijalankan utk nilai UNIK (bukti identik per-elemen:
# test_perf_parity §6; semua parser sort murni fungsi nilai).
from src.pipeline.helpers import map_unique

from .shared import fmt_id, parse_num_id
from .theme import (
    ACTIVE_ROW_BG,
    FIND_CUR_BG,
    FIND_HIT_BG,
    HIGHLIGHT_BG,
    NEG_FG,
    SEPARATOR_BG,
    ZEBRA_EVEN,
)

_LOG = logging.getLogger("stock_monitoring.ui_qt")

# Indeks tidak-valid tunggal utk default arg Qt (B008 — QModelIndex()
# dipanggil sekali di level modul; QModelIndex tipe nilai tanpa mutator,
# aman dipakai bersama). Kontrak Qt: parent tak-valid = root request.
_INVALID_INDEX = QModelIndex()

# v3.23.55 — DEEP AUDIT FIX F3 (dead code): konstanta CHECK_COL = "✓"
# dihapus — tools/dead_code_scan menandainya (occ=1, hanya definisinya
# sendiri; tidak pernah dibaca oleh modul/pemanggil mana pun sejak
# intro v3.22.0 — kolom ✓ direferensikan via string literal di view).

# v3.23.16 — minus merah UNIVERSAL (permintaan user "semua yang minus
# diberi warna merah"): teks display angka-negatif format Indonesia —
# "(1.234,5)" / "(26,97)%" (minus dalam kurung — konvensi _fmt_num /
# _fmt_pct / _fmt_dev_lalu engine) ATAU "-1.234" / "−1.234,5" — diberi
# NEG_FG merah. Hanya angka + pemisah ribuan/desimal yang lolos
# (digit pertama & terakhir wajib digit; '.' ',' saja di tengah;
# suffix '%' opsional) — "(Kosong)" / label status / tanggal "26•" /
# durasi "3 hari" TIDAK cocok (parser sort _parse_num_id terlalu
# longgar utk pewarnaan — angka-pertama-saja harus tetap hitam).
_NEG_DISPLAY_RE = re.compile(r"^\d(?:[\d.,]*\d)?(?:\s?%)?$")


def _is_neg_display(value) -> bool:
    """True bila teks sel = angka NEGATIF format display Indonesia.

    Bentuk dikenali (parity konvensi format engine Tk/Qt):
    - "(1.234,5)" / "(26,97)%" — minus dalam KURUNG + suffix opsional;
    - "-1.234" / "−1.234,5" — minus di depan (unicode − ikut).
    Nilai magnitude 0 ("(0,00)") TIDAK diwarnai (nol bukan minus).
    """
    if not isinstance(value, str):
        return False
    s = value.strip()
    if len(s) < 2:
        return False
    if s[0] == "(":
        # kurung penutup = ')' TERAKHIR; suffix sesudahnya hanya boleh
        # spasi + '%' opsional (pola "(26,97)%" _fmt_pct) — "(1.234) kg"
        # dsb. DITOLAK (unit/teks lain bukan konvensi format angka).
        end = s.rfind(")")
        if end < 2:
            return False
        suffix = s[end + 1:].strip()
        if suffix and suffix != "%":
            return False
        inner = s[1:end].strip()
        if not _NEG_DISPLAY_RE.fullmatch(inner):
            return False
        # magnitude > 0? ("(0)"/"(0,00)" bukan minus nyata)
        try:
            return float(inner.replace(".", "").replace(",", ".")) > 0.0
        except ValueError:
            return False
    if s[0] in ("-", "\u2212"):
        rest = s[1:].strip()
        if not _NEG_DISPLAY_RE.fullmatch(rest):
            return False
        try:
            # tanda minus sudah di depan — magnitude harus > 0
            # ("-0"/"-0,00" = nol, bukan minus nyata).
            return float(rest.replace(".", "").replace(",", ".")) > 0.0
        except ValueError:
            return False
    return False


def _qcolor(hex_or_none) -> QColor | None:
    if not hex_or_none:
        return None
    try:
        return QColor(str(hex_or_none))
    except Exception:
        return None


class StockDataFrameModel(QAbstractTableModel):
    """Model tabel di atas pandas.DataFrame (pola Waste PandasTableModel).

    Konfigurasi opt-in via setter (lihat docstring metode):
        set_check_column(name)          — kolom ✓ checkbox
        set_row_key_column(name)        — kunci baris stabil utk highlight
        set_highlights(cells, bg, fg, bold) — sel (rowkey, kolom) diwarnai
        set_row_colors(fn)              — (fg, bg) per baris dari record
        set_heat_map(fn)                — heatmap per sel (fn(value, kolom)→bg hex)
        set_header_map(dict)            — alias judul kolom
        set_tooltip_map(dict)           — tooltip header
        set_numeric_columns(set)        — kolom sort numeric (parser ID)
        set_value_formatter(fn)         — formatter nilai display custom
    """

    #: Dibunyikan saat checkbox ✓ berubah (baris model, checked, rowkey)
    check_toggled = Signal(int, bool, object)

    def __init__(self, df: pd.DataFrame | None = None, parent=None) -> None:
        super().__init__(parent)
        self._df = df if df is not None else pd.DataFrame()
        # Snapshot numpy utk jalur cepat text_at (pola Waste v2.12.1)
        self._arr: np.ndarray | None = None
        self._texts: dict[tuple[int, int], str] = {}
        self._rebuild_snapshot()

        self._check_col: str | None = None
        self._check_idx: int | None = None
        self._key_col: str | None = None
        self._key_idx: int | None = None

        # Highlight sel: {(rowkey, colname): (bg, fg, bold)}
        self._hl: dict[tuple[Any, str], tuple[str | None, str | None, bool]] = {}
        # (fg, bg) per baris — fn(record_dict) → (fg_hex, bg_hex)
        self._row_colors_fn: Callable[[dict], tuple[Any, Any]] | None = None
        # Heatmap: fn(value, colname) → bg hex
        self._heat_fn: Callable[[Any, str], Any] | None = None
        # v3.23.17 — WHITELIST kolom ber-WARNA FONT (user: "jangan
        # terlalu banyak warna font kecuali untuk kolom cek"): None =
        # semua kolom boleh berwarna font (perilaku lama — tabel lain
        # tak tersentuh); set kolom → ForegroundRole HANYA utk kolom
        # itu (tab deviasi GR/PCS memasok {"CEK"} — minus-merah/zero-abu/
        # warna-label-baris kini HANYA hidup di sel CEK).
        self._font_color_cols: frozenset[str] | None = None

        self._header_map: dict[str, str] = {}
        # v3.23.10 — baris AKTIF (klik/kursor): seluruh baris diberi
        # latar ACTIVE_ROW_BG (permintaan user) — seleksi SALIN tetap
        # per-SEL (SelectItems): Ctrl+C menyalin sel terpilih saja.
        self._active_row: int = -1
        self._tooltip_map: dict[str, str] = {}
        # Kolom yang dianggap numerik saat sort (string terformat ID)
        self._numeric_cols: set[str] = set()
        # Formatter display custom: (value, colname) → str
        self._fmt_fn: Callable[[Any, str], str] | None = None
        # Alignment per kolom: {colname: int(Qt alignment)}
        self._align_map: dict[str, int] = {}
        # Parser sort custom per kolom: {colname: fn(value)->key}
        self._sort_parsers: dict[str, Callable[[Any], Any]] = {}
        # v3.23.5 — kunci sort dari kolom bantu: {colname: key_colname}
        self._sort_key_cols: dict[str, str] = {}
        # v3.23.5 — override nilai daftar ⧩ per kolom: {colname: Series}
        self._filter_val_ov: dict[str, object] = {}
        # Urutan asli (pra-sort) utk apply_default_order
        self._src_df: pd.DataFrame | None = None
        # audit — permutasi baris _df (pasca-sort) → _src_df (pra-sort);
        # None = identitas, False = tak terpetakan (index non-unique) →
        # write-through ✓ ke snapshot dimatikan. Lihat
        # _write_check_src_snapshot.
        self._df_to_orig: np.ndarray | bool | None = None
        # ----------------------------------------------------------
        # v3.23.8 — SEPARATOR BARIS VIRTUAL antar grup (permintaan user:
        # "tiap grup nama barang di tab deviasi pcs dan deviasi gr diberi
        # insert 1 row blank"). Baris separator HIDUP HANYA di LAPISAN
        # TAMPILAN (rowCount/data/flags) — ``dataframe`` TETAP bersih
        # (baris bisnis saja): filter ⧩, funnel value_counts, sort keys,
        # export, snapshot follow-up, dan parity test MEMBACA dataframe
        # → struktur export TIDAK berubah (kontrak §9).
        # ``_sep_col`` = nama kolom grup; separator disisipkan SETELAH
        # setiap perubahan nilai kolom tsb (grup kontigu).
        self._sep_col: str | None = None
        self._group_zebra = False   # pita bg per-grup (parity Tk)
        self._disp_to_src: list[int] | None = None   # None = identitas
        self._src_to_disp: list[int] | None = None
        self._sep_rows: set[int] = set()             # display row separator
        self._group_idx: np.ndarray | None = None    # grup per baris sumber
        # v3.23.8 — CACHE PAINT (audit performa §3: 30 baris × 10 kolom
        # × 3 role = 28ms — record() membangun dict SEMUA kolom per sel
        # per role ≈ 10× per sel). Cache per baris SUMBER: record dict
        # (dibaca saja oleh fn warna/popup) + hasil row_colors. Invalidasi:
        # reset model (data/sort), notify_column_changed, setData/
        # set_check_state baris tsb (state ✓ bagian dari record).
        self._record_cache: dict[int, dict] = {}
        self._rowcolors_cache: dict[int, object] = {}
        self._rowcolors_miss = object()   # penanda cache-miss (None valid)
        # v3.23.31 — HIGHLIGHT PENCARIAN (popup Find): overlay TRANSIEN
        # di atas rantai BackgroundRole. _find_hits = SEMUA sel cocok
        # (display_row, col); _find_cur = sel AKTIF navigasi. Koordinat
        # DISPLAY ROW (bukan baris sumber) — konsisten dgn index() /
        # text_at / separator. Dikelola TableFindPopup via
        # set_find_highlight(); DIBERSIHKAN saat reset model
        # (set_dataframe/sort) — popup re-apply pasca rebuild hasil.
        self._find_hits: set[tuple[int, int]] = set()
        self._find_cur: tuple[int, int] | None = None

    # ============================================================
    # v3.23.8 — API separator grup + zebra per-grup
    # ============================================================
    def set_group_separators(self, col: str | None) -> None:
        """Aktifkan baris separator virtual antar grup kolom ``col``
        (None = matikan). Harus dipanggil SEBELUM/sekitar
        set_dataframe; mapping dibangun ulang otomatis tiap
        set_dataframe/sort."""
        if self._sep_col == col:
            return
        self._sep_col = col
        self._rebuild_separators()

    def set_group_zebra(self, on: bool) -> None:
        """Pita latar per-GRUP (parity Tk _apply_group_zebra v3.11.32):
        seluruh baris satu grup warna sama, grup berikutnya bergantian
        (bukan zebra per-indeks baris Qt default).

        v3.23.45 — dataChanged kini membawa ROLES=[BackgroundRole]
        (perubahan PURE-VISUAL): listener selektif (mis. TableFindPopup
        _on_data_changed) tahu isi sel TIDAK berubah → TIDAK memicu
        pencarian ulang. Kontrak tampilan tetap sama."""
        if self._group_zebra == bool(on):
            return
        self._group_zebra = bool(on)
        if self._df is not None and not self._df.empty:
            top = self.index(0, 0)
            bot = self.index(self.rowCount() - 1,
                             max(0, len(self._df.columns) - 1))
            self.dataChanged.emit(top, bot, [Qt.ItemDataRole.BackgroundRole])

    def is_separator(self, display_row: int) -> bool:
        return (display_row in self._sep_rows) if self._sep_rows else False

    def source_row(self, display_row: int) -> int:
        """Display row → baris dataframe (-1 = separator/tak-valid)."""
        m = self._disp_to_src
        if m is None:
            return display_row if 0 <= display_row < len(self._df) else -1
        if 0 <= display_row < len(m):
            return m[display_row]
        return -1

    def display_row(self, src_row: int) -> int:
        """Baris dataframe → display row (-1 = tak-valid)."""
        m = self._src_to_disp
        if m is None:
            return src_row if 0 <= src_row < len(self._df) else -1
        if 0 <= src_row < len(m):
            return m[src_row]
        return -1

    def group_index(self, src_row: int) -> int:
        """Indeks grup (parity zebra) baris sumber — 0.."""
        g = self._group_idx
        if g is None or not (0 <= src_row < len(g)):
            return 0
        return int(g[src_row])

    def _rebuild_separators(self) -> None:
        """Bangun ulang mapping display↔source dari urutan df AKTIF
        (dipanggil pasca set_dataframe / sort — grup mengikuti urutan
        sort apa pun, parity zebra dinamis Tk)."""
        self._disp_to_src = None
        self._src_to_disp = None
        self._sep_rows = set()
        self._group_idx = None
        if (self._sep_col is None or self._df is None
                or self._df.empty
                or self._sep_col not in self._df.columns):
            return
        n = len(self._df)
        col = self._df[self._sep_col]
        try:
            vals = col.astype(str).to_numpy()
        except Exception:
            return
        d2s: list[int] = []
        s2d: list[int] = [-1] * n
        sep: set[int] = set()
        for src in range(n):
            if src > 0 and vals[src] != vals[src - 1]:
                sep.add(len(d2s))
                d2s.append(-1)
            s2d[src] = len(d2s)
            d2s.append(src)
        self._disp_to_src = d2s
        self._src_to_disp = s2d
        self._sep_rows = sep
        self._group_idx = self._compute_groups()

    def _compute_groups(self) -> np.ndarray | None:
        """Indeks grup per baris sumber (utk zebra per-grup) — dari
        kolom _sep_col bila ada, else identitas (grup = baris)."""
        if self._df is None or self._df.empty or self._sep_col is None \
                or self._sep_col not in self._df.columns:
            return None
        try:
            vals = self._df[self._sep_col].astype(str).to_numpy()
            change = np.empty(len(vals), dtype=np.int64)
            change[0] = 1
            np.not_equal(vals[1:], vals[:-1], out=change[1:])
            return np.cumsum(change) - 1
        except Exception:
            return None

    # ============================================================
    # Konfigurasi opt-in
    # ============================================================
    def set_check_column(self, name: str | None) -> None:
        self._check_col = name
        self._check_idx = None

    def set_row_key_column(self, name: str | None) -> None:
        self._key_col = name
        self._key_idx = None

    def set_highlights(
            self, cells: Iterable[tuple[Any, str]],
            bg: str | None = HIGHLIGHT_BG, fg: str | None = None,
            bold: bool = False) -> None:
        """Sel (rowkey, kolom) diwarnai (mis. minus/zero/COM cells)."""
        self._hl = {(k, c): (bg, fg, bold) for k, c in cells}

    def set_highlight_cells(
            self, mapping: dict[tuple[Any, str],
                                tuple[str | None, str | None, bool]]) -> None:
        """Set highlight PER SEL dgn tuple (bg, fg, bold) berbeda-beda
        (parity tag cell Tk: minus-merah / zero-abu / amber / COM)."""
        self._hl = dict(mapping)

    def set_row_colors(self, fn: Callable[[dict], tuple[Any, Any]] | None) -> None:
        """fn(record) → (fg_hex, bg_hex) ATAU (fg_hex, bg_hex, bold) —
        warna baris (parity tag Tk; bold opsional utk header grup /
        baris TOTAL)."""
        self._row_colors_fn = fn

    def set_heat_map(self, fn: Callable[[Any, str], Any] | None) -> None:
        """fn(value, colname) → bg hex — heatmap per sel."""
        self._heat_fn = fn

    def set_font_color_columns(self, cols: Iterable[str] | None) -> None:
        """v3.23.17 — whitelist kolom yang boleh ber-warna FONT
        (ForegroundRole). None = tanpa batasan (perilaku lama semua
        tabel); iterable kolom (mis. {"CEK"}) → kolom DI LUAR set
        menampilkan teks default — minus-merah/zero-abu/warna-label
        dimatikan utk kolom itu. FontRole (bold) & BackgroundRole tak
        tersentuh — ini murni penyucian WARNA FONT per kolom."""
        self._font_color_cols = (
            frozenset(cols) if cols is not None else None)

    def set_header_map(self, mapping: dict[str, str] | None) -> None:
        self._header_map = dict(mapping or {})

    def set_tooltip_map(self, mapping: dict[str, str] | None) -> None:
        self._tooltip_map = dict(mapping or {})

    def set_numeric_columns(self, cols: Iterable[str] | None) -> None:
        self._numeric_cols = set(cols or ())

    def set_value_formatter(
            self, fn: Callable[[Any, str], str] | None) -> None:
        self._fmt_fn = fn

    def set_sort_parser(self, col: str, fn: Callable[[Any], Any]) -> None:
        """Parser sort KHUSUS per kolom (mis. '25\u2022' kronologis,
        '\u00d72,5' rasio, '3 hari' durasi) — mengganti parse_num_id
        utk kolom itu saja (parity _parse_tgl_chrono / tgl_chrono_key
        Tk)."""
        self._sort_parsers[col] = fn

    def set_sort_key_column(self, col: str, key_col: str | None) -> None:
        """v3.23.5 — AUDIT FIX 1-d#3: sort kolom `col` memakai NILAI
        kolom `key_col` (kolom bantu tersembunyi di df) sbg kunci.

        Kolom CEK menyimpan teks DISPLAY (ringkas 'Turun Drastis +1' /
        lengkap ber-segmen) sementara kontrak terdokumentasi = sort
        membaca teks MENTAH (parity Tk value_get=_cek_map) — kolom
        bantu __cek_raw dibawa di df & dipakai sbg kunci sort."""
        if key_col is None:
            self._sort_key_cols.pop(col, None)
        else:
            self._sort_key_cols[col] = key_col

    def set_filter_value_overrides(
            self, mapping: dict[str, object] | None) -> None:
        """v3.23.5 — AUDIT FIX 1-d#1 (P0): nilai daftar ⧩ per kolom.

        Kolom CEK menyimpan teks DISPLAY di df, sedangkan engine
        mencocokkan seleksi terhadap LABEL UTAMA (main label —
        `_format_col_series('CEK')`, parity Tk `_filter_values`):
        memfilter 'Turun Drastis +1' (display) dulu menghasilkan 0
        baris. Override menyuplai Series label utama (sejajar baris
        df) — funnel menawarkan & memilih nilai yang BENAR-BENAR
        difilter engine."""
        self._filter_val_ov = dict(mapping or {})

    def filter_value_override(self, col: str):
        """Series override nilai ⧩ kolom (None = pakai df mentah)."""
        ov = self._filter_val_ov.get(col)
        if ov is None:
            return None
        try:
            if len(ov) != len(self._df):
                return None        # df sudah berganti — override basi
        except TypeError:
            return None
        return ov

    # ============================================================
    # Akses data
    # ============================================================
    @property
    def dataframe(self) -> pd.DataFrame:
        return self._df

    def _rebuild_snapshot(self) -> None:
        try:
            self._arr = self._df.to_numpy(dtype=object)
        except Exception:
            self._arr = None

    def _cell_value(self, row: int, col: int):
        if self._arr is not None and self._arr.shape[:2] == self._df.shape:
            try:
                return self._arr[row, col]
            except Exception:
                pass
        try:
            return self._df.iat[row, col]
        except Exception:
            return None

    def _cell_text(self, row: int, col: int) -> str:
        key = (row, col)
        memo = self._texts.get(key)
        if memo is not None:
            return memo
        col_name = str(self._df.columns[col])
        value = self._cell_value(row, col)
        # v3.23.29 — DEEP AUDIT FIX 2-c#7: kontrak formatter BARU —
        # return None = "format DEFAULT model" (dulu str(None) = 'None'
        # dan numerik non-CEK di-str() mentah tanpa fmt_id — formatter
        # _cek_formatter deviasi terpasang MODEL-WIDE tapi kolom lain
        # mem-bypass format default: None/NaN tampil 'None'/'nan', float
        # '1.5' bukan '1,50'). Exception formatter → jalur default juga
        # (dulu fallback str(value) — sama problema). Satu-satunya
        # pemakai set_value_formatter = deviasi _cek_formatter (kolom
        # CEK saja yang meng-override).
        _custom = None
        if self._fmt_fn is not None:
            try:
                _custom = self._fmt_fn(value, col_name)
            except Exception:
                _custom = None
        if _custom is not None:
            text = str(_custom)
        elif value is None or (isinstance(value, float)
                               and math.isnan(value)) \
                or value is pd.NA or value is pd.NaT or isinstance(value, (bool, np.bool_)):
            text = ""
        elif isinstance(value, (int, np.integer)):
            text = fmt_id(int(value), 0)
        elif isinstance(value, (float, np.floating)):
            f = float(value)
            text = fmt_id(f, 2) if f != int(f) else fmt_id(f, 0)
        else:
            text = str(value)
        if len(self._texts) < 400_000:
            self._texts[key] = text
        return text

    def text_at(self, row: int, col: int) -> str:
        """Jalur bulk (pengukur lebar kolom) — parity Waste text_at.
        v3.23.8 — baris separator = teks kosong."""
        if self.is_separator(row):
            return ""
        if self._check_col is not None and \
                col == self._check_col_index():
            return ""
        return self._cell_text(self.source_row(row), col)

    def _check_col_index(self) -> int | None:
        if self._check_col is None:
            return None
        if self._check_idx is None or \
                self._check_idx >= len(self._df.columns) or \
                str(self._df.columns[self._check_idx]) != self._check_col:
            try:
                self._check_idx = list(self._df.columns).index(self._check_col)
            except ValueError:
                self._check_idx = None
        return self._check_idx

    def _key_col_index(self) -> int | None:
        if self._key_col is None:
            return None
        if self._key_idx is None or \
                self._key_idx >= len(self._df.columns) or \
                str(self._df.columns[self._key_idx]) != self._key_col:
            try:
                self._key_idx = list(self._df.columns).index(self._key_col)
            except ValueError:
                self._key_idx = None
        return self._key_idx

    def _row_key(self, row: int):
        idx = self._key_col_index()
        if idx is None:
            # v3.23.8 — kunci stabil per-display-row bila tanpa kolom
            # kunci: baris sumber (bukan display) supaya sort menghasilkan
            # kunci yang mengikuti konten
            src = self.source_row(row)
            return src if src >= 0 else row
        v = self._cell_value(self.source_row(row), idx) \
            if self.source_row(row) >= 0 else None
        return None if v is None else str(v)

    def record(self, row: int) -> dict | None:
        """Dict baris (kolom → nilai) — utk popup/follow-up.
        v3.23.8 — baris separator mengembalikan None (guard caller
        memanggil popup aksi baris); hasil DI-CACHE per baris sumber
        (audit performa: dict-comprehension semua kolom per PAINT per
        role = 10× per sel). Dict hasil JANGAN dimutasi caller."""
        if self.is_separator(row):
            return None
        src = self.source_row(row)
        if src < 0 or not (0 <= src < len(self._df)):
            return None
        hit = self._record_cache.get(src)
        if hit is not None:
            return hit
        rec = {str(c): self._cell_value(src, i)
               for i, c in enumerate(self._df.columns)}
        if len(self._record_cache) < 100_000:
            self._record_cache[src] = rec
        return rec

    def _row_colors_cached(self, src: int):
        """Hasil _row_colors_fn per baris SUMBER (cache; None = tanpa
        warna — penanda miss memakai sentinel)."""
        hit = self._rowcolors_cache.get(src, self._rowcolors_miss)
        if hit is not self._rowcolors_miss:
            return hit
        rc = None
        if self._row_colors_fn is not None:
            try:
                rec = self._record_cache.get(src)
                if rec is None:
                    rec = {str(c): self._cell_value(src, i)
                           for i, c in enumerate(self._df.columns)}
                rc = self._row_colors_fn(rec) or None
            except Exception:
                rc = None
        if len(self._rowcolors_cache) < 100_000:
            self._rowcolors_cache[src] = rc
        return rc

    def row_key(self, row: int):
        """Kunci stabil baris (display row → nilai kolom kunci) — publik
        utk DataTable (cache tinggi baris per-konten pasca sort)."""
        return self._row_key(row)

    def column_name(self, col: int) -> str:
        try:
            return str(self._df.columns[col])
        except Exception:
            return ""

    # ============================================================
    # Set DataFrame (reset) & pembaruan lokal
    # ============================================================
    def set_dataframe(self, df: pd.DataFrame | None) -> None:
        self.beginResetModel()
        self._src_df = None
        # audit — snapshot urutan asli dibuang → permutasi ikut reset
        # (sort berikutnya membuat snapshot baru dgn identitas).
        self._df_to_orig = None
        self._df = df if df is not None else pd.DataFrame()
        self._texts = {}
        self._check_idx = None
        self._key_idx = None
        self._rebuild_snapshot()
        # v3.23.29 — DEEP AUDIT FIX 2-c#1 (HIGH): mapping separator
        # dibangun ulang DI DALAM reset, SEBELUM endResetModel — dulu
        # dipanggil SETELAH endResetModel: saat endResetModel view
        # membaca rowCount() dari mapping LAMA (satu render basi), lalu
        # _rebuild_separators mengubah mapping TANPA sinyal → tinggi
        # header/scrollbar tertinggal SATU RENDER di belakang di SETIAP
        # perubahan jumlah baris (filter/tanggal-H/refresh tab Deviasi
        # GR/PCS): 110+ baris data BARU tak terlihat/tak terjangkau,
        # atau baris hantu saat menyusut. Pola BENAR sudah dipakai
        # sort() sejak v3.23.8 (build di dalam try—finally reset).
        self._rebuild_separators()
        self._record_cache = {}
        self._rowcolors_cache = {}
        # v3.23.31 — reset model = identitas baris lama tak berlaku:
        # highlight pencarian (koordinat display lama) dibersihkan DI
        # DALAM reset; TableFindPopup mendengar modelReset lalu
        # membangun ulang hasil + re-apply highlight dari data baru.
        self._find_hits = set()
        self._find_cur = None
        self.endResetModel()

    def set_find_highlight(self, hits: Iterable[tuple[int, int]] | None,
                           cur: tuple[int, int] | None = None) -> None:
        """v3.23.31 — pasang highlight pencarian (overlay TRANSIEN).

        ``hits`` = iterable (display_row, col) SEMUA sel cocok;
        ``cur`` = sel AKTIF (dilukis dgn warna lebih kuat). Sel AKTIF
        otomatis bagian hits bila ikut daftar. No-op bila state tak
        berubah (mencegah dataChanged berantai ↔ rescan popup).
        Repaint via dataChanged SATU blok (bounding box sel lama+baru)
        — hanya sel terlihat yang benar-benar dilukis ulang oleh view.

        v3.23.45 — emit kini membawa ROLES=[BackgroundRole] (murni
        visual — parity set_active_row): rescan pencarian tidak
        terpicu oleh penerapan highlight sendiri meski guard
        ``_internal`` popup terlewat (defence-in-depth).
        """
        new_hits = {(int(r), int(c)) for r, c in (hits or ())}
        new_cur = (int(cur[0]), int(cur[1])) if cur else None
        if new_hits == self._find_hits and new_cur == self._find_cur:
            return
        # bounding box sel lama + baru utk satu dataChanged
        rows: set[int] = {r for r, _ in self._find_hits | new_hits}
        for cell in (self._find_cur, new_cur):
            if cell:
                rows.add(cell[0])
        self._find_hits = new_hits
        self._find_cur = new_cur
        n_rows = self.rowCount()
        n_cols = max(1, len(self._df.columns))
        rows = {r for r in rows if 0 <= r < n_rows}
        if not rows and not new_hits and not (self._find_hits or self._find_cur):
            return
        top = min(rows) if rows else 0
        bot = max(rows) if rows else max(0, n_rows - 1)
        self.dataChanged.emit(self.index(top, 0),
                              self.index(bot, n_cols - 1),
                              [Qt.ItemDataRole.BackgroundRole])

    def find_highlight(self) -> tuple[set[tuple[int, int]],
                                      tuple[int, int] | None]:
        """v3.23.31 — baca balik state highlight pencarian (test/
        verifikasi cleanup)."""
        return set(self._find_hits), self._find_cur

    def apply_default_order(self) -> None:
        """Kembalikan urutan default (pola apply_default_order Waste)."""
        if self._src_df is None or self._src_df is self._df:
            return
        self.set_dataframe(self._src_df)
        self._src_df = None

    def can_restore_order(self) -> bool:
        """v3.23.25 — apakah urutan asli tersedia utk dipulihkan.

        Dipakai action '✕ Tanpa Urutan' menu ⇅ Urutkan (open_sort_menu):
        tombol hanya AKTIF bila tabel pernah di-sort (ada snapshot _src_df
        dari sort pertama). Mirror guard apply_default_order."""
        return self._src_df is not None and self._src_df is not self._df

    def notify_column_changed(self, name: str) -> None:
        """Pembaruan SATU KOLOM tanpa reset model (parity Waste)."""
        if name in self._df.columns and len(self._df) > 0:
            col = list(self._df.columns).index(name)
            if self._arr is not None and self._arr.shape == self._df.shape:
                try:
                    self._arr[:, col] = self._df[name].to_numpy()
                except Exception:
                    self._rebuild_snapshot()
            self._texts = {k: v for k, v in self._texts.items()
                           if k[1] != col}
            # v3.23.8 — konten kolom berubah → cache record/warna basi
            self._record_cache = {}
            self._rowcolors_cache = {}
            # v3.23.8 — range DISPLAY penuh (separator ikut di-refresh
            # — sel kosong, murah)
            self.dataChanged.emit(self.index(0, col),
                                  self.index(self.rowCount() - 1, col))

    def _write_check_src_snapshot(self, src_row: int, idx_col: int,
                                  checked: bool) -> None:
        """audit — write-through ✓: tulis JUGA ke snapshot ``_src_df``
        (urutan pra-sort). sort() melepas _df (assign→sort_values→
        reset_index = objek baru) sehingga centang pasca-sort hanya
        hidup di salinan terurut; apply_default_order memulihkan
        _src_df → centang HILANG. Pemetaan _df→_src_df = permutasi
        urutan sort (_df_to_orig; identitas saat None)."""
        snap = self._src_df
        if snap is None or snap is self._df or idx_col is None:
            return
        p = self._df_to_orig
        if p is False:   # permutasi tak terpetakan — matikan saja
            return
        try:
            r = src_row if p is None else int(p[src_row])
            if 0 <= r < len(snap):
                snap.iat[r, idx_col] = bool(checked)
        except Exception:
            pass

    def set_check_state(self, row: int, checked: bool) -> None:
        """Set ✓ dari luar (sinkronisasi antar-tab) — satu sel.
        ``row`` = DISPLAY row (baris tampak di tabel); baris sumber
        dgn ``display_row(src)`` bila iterasi dataframe."""
        idx_col = self._check_col_index()
        src = self.source_row(row)
        if idx_col is None or src < 0:
            return
        if self._arr is not None and self._arr.shape == self._df.shape:
            with np.errstate(invalid="ignore"):
                try:
                    self._arr[src, idx_col] = bool(checked)
                except Exception:
                    pass
        try:
            self._df.iat[src, idx_col] = bool(checked)
        except Exception:
            pass
        self._write_check_src_snapshot(src, idx_col, checked)
        # v3.23.8 — state ✓ = bagian record → cache baris tsb basi
        self._record_cache.pop(src, None)
        self._rowcolors_cache.pop(src, None)
        idx = self.index(row, idx_col)
        # v3.23.46 — AUDIT DEEP FIX (P2): roles eksplisit (parity
        # setData) — sinkronisasi ✓ antar-tab tak memicu rescan
        # lompat-balik popup Find (hanya state+warna baris yg berubah;
        # teks sel tak tersentuh).
        self.dataChanged.emit(
            idx, idx,
            [Qt.ItemDataRole.CheckStateRole,
             Qt.ItemDataRole.BackgroundRole])

    # ============================================================
    # Kontrak Qt
    # ============================================================

    def rowCount(self, parent=_INVALID_INDEX) -> int:
        if parent.isValid():
            return 0
        # v3.23.8 — baris tampilan = baris data + baris separator grup
        m = self._disp_to_src
        return len(m) if m is not None else len(self._df)

    def columnCount(self, parent=_INVALID_INDEX) -> int:
        return 0 if parent.isValid() else len(self._df.columns)

    def set_active_row(self, row: int) -> None:
        """v3.23.10 — tandai baris aktif (klik/kursornya) + repaint.

        Baris aktif diberi latar ACTIVE_ROW_BG pada SEMUA selnya
        (kecuali sel dgn highlight eksplisit & baris separator);
        TIDAK mengubah seleksi (salin per-sel tak tersentuh).

        v3.23.45 — AUDIT UX DEEP FIX P1 (Ctrl+F → klik baris lain →
        tabel MELONCAT KEMBALI ke hasil pencarian lama): emit kini
        membawa ROLES=[BackgroundRole] — perubahan PURE-VISUAL (hanya
        warna latar baris aktif), ISI DATA TIDAK berubah. Dulu emit
        TANPA roles = "semua role mungkin berubah" → TableFindPopup
        _on_data_changed menganggap konten berubah → rescan(preserve)
        250 ms → _show_current() → setCurrentIndex+scrollTo KEMBALI
        ke anchor hasil TERAKHIR — setiap klik baris = lompatan
        balik (reproduksi: klik 3 baris berbeda → 3× lompat ke match
        lama). Kontrak tampilan IDENTIK (peran yang berubah memang
        hanya BackgroundRole); listener pencarian kini memfilter
        roles — lihat TableFindPopup._on_data_changed.
        """
        row = row if (row is not None and 0 <= row) else -1
        if row >= self.rowCount():
            row = -1
        if row == self._active_row:
            return
        old = self._active_row
        self._active_row = row
        n_c = max(1, len(self._df.columns))
        for r in {old, row}:
            if 0 <= r < self.rowCount():
                self.dataChanged.emit(self.index(r, 0),
                                      self.index(r, n_c - 1),
                                      [Qt.ItemDataRole.BackgroundRole])

    def active_row(self) -> int:
        return self._active_row

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and \
                0 <= section < len(self._df.columns):
            name = str(self._df.columns[section])
            if role == Qt.ItemDataRole.DisplayRole:
                return self._header_map.get(name, name)
            if role == Qt.ItemDataRole.ToolTipRole:
                return self._tooltip_map.get(name)
            if role == Qt.ItemDataRole.FontRole:
                f = QFont()
                f.setWeight(QFont.Weight.DemiBold)
                return f
        return None

    def _is_check_cell(self, col: int) -> bool:
        return (self._check_col is not None
                and col == self._check_col_index())

    def data(self, index: QModelIndex, role=Qt.DisplayRole):
        if not index.isValid() or \
                not (0 <= index.column() < len(self._df.columns)):
            return None
        # v3.23.8 — baris separator grup: sel KOSONG (zebra view
        # dimatikan utk baris ini — murni jeda visual).
        # v3.23.10 — WARN BARU (permintaan user: "blank row separator
        # grup diberi warna supaya tidak sama dengan background"):
        # dulu putih polos #ffffff — IDENTIK dgn latar tabel → baris
        # pemisah tak terlihat sebagai elemen sadar (tampak cuma
        # celah kosong). Kini slate terang #e2e8f0 — jelas beda dari
        # latar putih maupun zebra #f8fafc, tapi tetap kalem (tak
        # bersaing dgn data; tinggi 15px tetap ramping).
        if self.is_separator(index.row()):
            if role == Qt.ItemDataRole.BackgroundRole:
                return QColor(SEPARATOR_BG)
            return None
        src = self.source_row(index.row())
        if src < 0:
            return None
        row, col = src, index.column()
        col_name = self.column_name(col)
        value = self._cell_value(row, col)
        key = self._row_key(index.row())
        hl = self._hl.get((key, col_name)) if key is not None else None

        # --- kolom ✓ checkbox -------------------------------------
        if self._is_check_cell(col):
            if role == Qt.ItemDataRole.CheckStateRole:
                return (Qt.CheckState.Checked if bool(value)
                        else Qt.CheckState.Unchecked)
            if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole):
                return ""
            if role == Qt.ItemDataRole.ToolTipRole:
                return ("Centang = masukkan baris ke daftar ☑ Follow Up. "
                        "Lepas centang = keluarkan dari daftar.")
            if role == Qt.ItemDataRole.TextAlignmentRole:
                return int(Qt.AlignmentFlag.AlignCenter)
            if role == Qt.ItemDataRole.DecorationRole:
                return None
            return None

        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole):
            return self._cell_text(row, col)
        if role == Qt.ItemDataRole.ToolTipRole:
            text = self._cell_text(row, col)
            return text if len(text) > 18 else None
        if role == Qt.ItemDataRole.TextAlignmentRole:
            if col_name in self._align_map:
                return self._align_map[col_name]
            if self._is_numeric_value(value):
                return int(Qt.AlignmentFlag.AlignRight
                           | Qt.AlignmentFlag.AlignVCenter)
            return int(Qt.AlignmentFlag.AlignLeft
                       | Qt.AlignmentFlag.AlignVCenter)
        if role == Qt.ItemDataRole.BackgroundRole:
            # 0) v3.23.31 — HIGHLIGHT PENCARIAN (popup Find): overlay
            #    TRANSIEN paling atas (parity tag FIND_HIT/FIND_CUR Tk —
            #    tag find menang atas tag baris). Sel AKTIF > sel cocok;
            #    keduanya DI ATAS hl/active/heat/zebra supaya hasil
            #    pencarian SELALU terlihat di tabel ber-warna (deviasi:
            #    amber hl + heat + zebra; pivot: heat growth). Warna
            #    status (ForegroundRole minus-merah/zero-abu/CEK) TIDAK
            #    tersentuh — overlay hanya BackgroundRole dan pulih
            #    penuh saat popup ditutup / query dikosongkan / model
            #    di-reset (dibersihkan DI DALAM reset).
            if self._find_cur is not None \
                    and (index.row(), col) == self._find_cur:
                return _qcolor(FIND_CUR_BG)
            if self._find_hits and (index.row(), col) in self._find_hits:
                return _qcolor(FIND_HIT_BG)
            # 1) highlight sel (rowkey, kolom)
            if hl is not None:
                return _qcolor(hl[0])
            # 1b) v3.23.10 — BARIS AKTIF (klik/kursor): latar seragam
            # seluruh baris (heatmap/warna-baris/zebra ditutup sementara
            # — "ke mana aku melihat" menang; teks minus-merah dsb.
            # ForegroundRole tak tersentuh). SEL TERPILIH tetap dgn
            # warna seleksi view (QSS selection-background-color).
            if self._active_row >= 0 and index.row() == self._active_row:
                return _qcolor(ACTIVE_ROW_BG)
            # 2) heatmap per sel
            if self._heat_fn is not None:
                try:
                    bg = self._heat_fn(value, col_name)
                    if bg:
                        return _qcolor(bg)
                except Exception:
                    pass
            # 3) warna baris (parity tag baris Tk) — v3.23.8 via cache
            rc = self._row_colors_cached(row)
            if rc is not None and len(rc) >= 2 and rc[1]:
                return _qcolor(rc[1])
            # 4) v3.23.8 — zebra PER-GRUP (parity Tk _apply_group_zebra):
            #    seluruh grup satu warna, grup berikut bergantian; keduanya
            #    eksplisit supaya zebra per-indeks view tak tampak.
            if self._group_zebra and self._group_idx is not None:
                return _qcolor(ZEBRA_EVEN) \
                    if self.group_index(row) % 2 else QColor("#ffffff")
            return None
        if role == Qt.ItemDataRole.ForegroundRole:
            # v3.23.17 — penyucian WARNA FONT per kolom (user: "jangan
            # terlalu banyak warna font kecuali untuk kolom cek"):
            # whitelist aktif & kolom di luar set → teks default,
            # TANPA menyingkirkan pewarnaan BackgroundRole/heat/bold
            # (hanya ForegroundRole yang digerbangi).
            # v3.23.18 — PECULIKAN minus-merah di whitelist (user: "di
            # tab deviasi gr dan deviasi pcs kok nilai minus tidak
            # berwarna merah?"): v3.23.17 gerbang ini ikut mematikan
            # minus-merah kolom Deviasi/Nominal — warna SEMANTIK angka
            # negatif (sinyal data, bukan dekorasi) kini TETAP diteruskan
            # di kolom non-CEK: nilai numerik < 0 ATAU string display
            # minus-kurung/minus-depan → NEG_FG. Warna dekoratif lain
            # (zero-abu/warna-label-baris/COM) TETAP digerbangi whitelist
            # — minus-merah universal v3.23.16 hidup di SEMUA tabel
            # termasuk deviasi GR/PCS.
            if (self._font_color_cols is not None
                    and col_name not in self._font_color_cols):
                if isinstance(value, (int, float, np.integer,
                                      np.floating)) \
                        and not isinstance(value, bool) and value < 0:
                    return _qcolor(NEG_FG)
                if _is_neg_display(value):
                    return _qcolor(NEG_FG)
                return None
            if hl is not None and hl[1]:
                return _qcolor(hl[1])
            rc = self._row_colors_cached(row)
            if rc is not None and rc[0]:
                return _qcolor(rc[0])
            if isinstance(value, (int, float, np.integer, np.floating)) \
                    and not isinstance(value, bool) and value < 0:
                return _qcolor(NEG_FG)
            # v3.23.16 — minus merah UNIVERSAL (user: "semua yang minus
            # diberi warna merah"): sel STRING TERFORMAT bernilai
            # negatif — "(1.234,5)" minus-kurung konvensi Indonesia /
            # "-1.234" — kini MERAH di SEMUA tabel (dulu hanya kolom
            # ber-neg_cells eksplisit view; radar/rincian-PO/SO-sistem
            # dsb. tampil hitam polos). Deteksi KETAT _is_neg_display
            # (label/durasi/tanggal tak ikut); overlay highlight/row
            # color tetap MENANG (di atas — urutan cek).
            if _is_neg_display(value):
                return _qcolor(NEG_FG)
            return None
        if role == Qt.ItemDataRole.FontRole:
            if hl is not None and hl[2]:
                f = QFont()
                f.setBold(True)
                return f
            rc = self._row_colors_cached(row)
            if rc is not None and len(rc) >= 3 and rc[2]:
                f = QFont()
                f.setBold(True)
                return f
            return None
        return None

    def _is_numeric_col(self, col: int) -> bool:
        """True bila mayoritas nilai kolom numerik (bukan string terformat)."""
        try:
            sample = self._df.iloc[: min(50, len(self._df)), col]
        except Exception:
            return False
        vals = [v for v in sample if v is not None]
        if not vals:
            return False
        n_num = sum(1 for v in vals if self._is_numeric_value(v))
        return n_num >= max(1, int(len(vals) * 0.8))

    @staticmethod
    def _is_numeric_value(value) -> bool:
        return isinstance(value, (int, float, np.integer, np.floating)) \
            and not isinstance(value, bool)

    def flags(self, index: QModelIndex):
        # v3.23.8 — baris separator = INERT penuh (tak bisa dipilih /
        # di-centang / double-click — murni pemisah visual)
        if index.isValid() and self.is_separator(index.row()):
            return Qt.ItemFlag.NoItemFlags
        base = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        if index.isValid() and self._is_check_cell(index.column()):
            base |= Qt.ItemFlag.ItemIsUserCheckable
        return base

    def setData(self, index: QModelIndex, value,
                role=Qt.EditRole) -> bool:
        if not index.isValid() or \
                role != Qt.ItemDataRole.CheckStateRole or \
                not self._is_check_cell(index.column()) or \
                self.is_separator(index.row()):
            return False
        if isinstance(value, Qt.CheckState):
            checked = value == Qt.CheckState.Checked
        elif isinstance(value, bool):
            checked = value
        elif isinstance(value, int):
            checked = bool(value)
        else:
            return False
        src = self.source_row(index.row())
        if src < 0:
            return False
        try:
            self._df.iat[src, self._check_col_index()] = bool(checked)
        except Exception:
            return False
        self._write_check_src_snapshot(src, self._check_col_index(),
                                       checked)
        if self._arr is not None and self._arr.shape == self._df.shape:
            try:
                self._arr[src, self._check_col_index()] = bool(checked)
            except Exception:
                pass
        # v3.23.46 — AUDIT DEEP FIX (P2): bawa ROLES EKSPLISIT —
        # toggle ✓ hanya mengubah CheckStateRole + pewarnaan baris
        # (BackgroundRole); teks sel (sumber pencarian text_at)
        # TIDAK berubah (DisplayRole sel ✓ selalu ""). Tanpa ini
        # popup Find men-rescan lalu _show_current
        # setCurrentIndex+scrollTo KEMBALI ke anchor hasil terakhir
        # — menimpa posisi user (kelas bug "lompat balik" P1
        # v3.23.45: klik ✓ di baris lain saat pencarian aktif).
        # Popup memfilter peran ini (lihat _FIND_VISUAL_ROLES
        # widgets.py).
        self.dataChanged.emit(
            index, index,
            [Qt.ItemDataRole.CheckStateRole,
             Qt.ItemDataRole.BackgroundRole])
        # v3.23.8 — state ✓ berubah → cache record/warna baris tsb basi
        self._record_cache.pop(src, None)
        self._rowcolors_cache.pop(src, None)
        self.check_toggled.emit(index.row(), bool(checked),
                                self._row_key(index.row()))
        return True

    # ============================================================
    # Sorting — numeric-aware, NaN/blank akhir, stable (pola Waste)
    # ============================================================
    def sort(self, column: int, order=Qt.AscendingOrder) -> None:
        if column < 0 or column >= len(self._df.columns) or self._df.empty:
            return
        name = str(self._df.columns[column])
        ascending = order == Qt.SortOrder.AscendingOrder
        if self._src_df is None:
            self._src_df = self._df.copy(deep=False)
        try:
            col = self._df[name]
            if name == self._check_col and name in self._df.columns:
                # v3.23.26 — kunci sort kolom ✓ (centang follow-up; menu
                # ⇅ Urutkan kini menawarkan kolom ini — ▼ Turun = ☑
                # lebih dulu): df menyimpan bool (payload_to_df /
                # _render_rows); toleran string "☑"/"☐" (jalur payload
                # lama) — dulu jatuh ke astype(str).lower() 'true'/
                # 'false' yang kebetulan benar tapi rapuh repr pandas.
                def _chk_key(v):
                    if isinstance(v, (bool, np.bool_)):
                        return bool(v)
                    return str(v).strip() == "☑"

                # v3.23.40 — unique-first (dulu .map Python per baris
                # tiap klik sort). _chk_key SELALU mengembalikan bool →
                # .map asli meng-infer dtype bool; map_unique mengembalikan
                # object → astype(bool) supaya sort_values perilaku
                # identik (bool dtype, tanpa na_position effect).
                key = map_unique(col, _chk_key)
                try:
                    key = key.astype(bool)
                except (TypeError, ValueError):
                    pass
            elif name in self._sort_key_cols and \
                    self._sort_key_cols[name] in self._df.columns:
                # v3.23.5 — kunci sort dari kolom bantu (CEK raw text)
                key = self._df[
                    self._sort_key_cols[name]].astype(str).str.lower()
            elif name in self._sort_parsers:
                # Parser custom (kronologi '25\u2022' / rasio '\u00d72,5')
                # v3.23.40 — unique-first (dulu astype(str).map Python per
                # baris tiap klik sort — tabel besar 200-500 ms)
                key = map_unique(col.astype(str),
                                 self._sort_parsers[name])
            elif name in self._numeric_cols:
                # Kolom string terformat numerik (payload Tk) — parser ID
                if self._is_numeric_value(next(iter(col), None)):
                    key = pd.to_numeric(col, errors="coerce")
                else:
                    # v3.23.40 — unique-first (dulu .map(parse_num_id)
                    # Python per baris tiap klik sort; parse_num_id murni
                    # — bukti parity test_perf_parity §6)
                    key = map_unique(col.astype(str), parse_num_id)
            elif self._is_numeric_col(column):
                key = pd.to_numeric(col, errors="coerce")
            else:
                # v3.23.56 — nilai kosong (None/NaN) kolom TEKS SELALU
                # di akhir DUA ARAH (kontrak tombol urut popup ⧩
                # v3.23.56: "nilai kosong selalu di akhir" — parity
                # na_position="last" jalur numerik). Dulu astype(str)
                # mengubah null → 'none'/'nan' STRING yang ikut
                # terurut sebagai teks → DESC menempatkan null paling
                # AWAL. Null dipetakan balik ke NaN di kunci supaya
                # na_position berlaku; teks tetap lower-casefold.
                _na = col.isna()
                key = col.astype(str).str.lower()
                if bool(_na.any()):
                    key = key.mask(_na)
            sorted_df = (self._df.assign(_k=key)
                         .sort_values("_k", ascending=ascending,
                                      na_position="last",
                                      kind="mergesort")
                         .drop(columns="_k"))
            # audit — permutasi pra-sort→post-sort utk write-through ✓
            # ke _src_df (label index sort_values = posisi pra-sort;
            # sort ke-N dikomposisi dgn permutasi lama).
            try:
                _perm = np.asarray(
                    self._df.index.get_indexer(sorted_df.index),
                    dtype=np.intp)
                if _perm.size and int(_perm.min()) < 0:
                    _perm = None
            except Exception:
                _perm = None
            self.beginResetModel()
            try:
                self._df = sorted_df.reset_index(drop=True)
                if _perm is None:
                    # index non-unique/tak terpetakan — matikan
                    # write-through (lebih jujur daripada salah baris)
                    self._df_to_orig = False
                elif self._df_to_orig is None:
                    # snapshot baru dibuat sort ini → _df_to_orig identitas
                    self._df_to_orig = _perm
                elif isinstance(self._df_to_orig, np.ndarray):
                    # sort ke-N: komposisi dgn permutasi lama (False
                    # tetap False — pemetaan ke snapshot tak diketahui)
                    self._df_to_orig = np.asarray(
                        self._df_to_orig, dtype=np.intp)[_perm]
                self._texts = {}
                self._rebuild_snapshot()
                # v3.23.8 — separator mengikuti urutan sort baru
                # (grup kontigu baris kolom _sep_col pada urutan hasil
                # sort — parity zebra dinamis Tk _apply_group_zebra)
                self._rebuild_separators()
                self._record_cache = {}
                self._rowcolors_cache = {}
                # v3.23.31 — sort = urutan display berubah total:
                # koordinat highlight lama tak bermakna (parity reset).
                self._find_hits = set()
                self._find_cur = None
            finally:
                self.endResetModel()
        except Exception:
            _LOG.debug("sort kolom '%s' gagal — tabel dibiarkan",
                       name, exc_info=True)
