"""widgets_base.py — module KOMPUTASI murni (v3.23.0 — DECOUPLING P1).

Ekstraksi VERBATIM dari module (src/ui/widgets.py) —
formula TIDAK ditulis ulang: potongan source dipindah apa adanya.
pemanggil lama (src.ui.*) memakai re-export shim — satu sumber kebenaran.
"""
from __future__ import annotations

from ..pipeline.helpers import KATEGORI_BLANK_LABEL as KATEGORI_BLANK_LABEL

# v3.23.15 — PERF (zero-logic): unique-first twin utk label ⧩
from ..pipeline.helpers import map_unique as map_unique  # noqa: PLC0414

# v3.23.5 — + kategori_match_mask (pivot_engine kini memakai mask
# kanonik — konsistensi case-insensitive lintas tab)
from ..pipeline.helpers import kategori_blank_mask as kategori_blank_mask
from ..pipeline.helpers import kategori_filter_mask as kategori_filter_mask
from ..pipeline.helpers import (
    kategori_match_mask as kategori_match_mask,  # noqa: PLC0414
)
from ..pipeline.helpers import kategori_passthrough as kategori_passthrough

# ==================== helper module-level (verbatim) ====================

def fmt_int_id(v) -> str:
    """FIX C-03: format integer gaya Indonesia — 1.234.567 (bukan 1,234,567)."""
    try:
        n = round(float(v))
    except (TypeError, ValueError):
        return str(v)
    return f"{n:,}".replace(",", ".")

# v3.11.10 — FIX (audit 3-c #18/#21): label TAMPILAN utk daftar nilai ⧩.
# Sel kosong ('' — NaN/None ter-format formatter view; 'nan' mentah)
# → '(Kosong)' — konvensi "(Blanks)" AutoFilter Excel; dulu `if str(v)`
# membuang '' dari daftar → "centang semua nilai" membuang baris sel-
# kosong SENYAP dan kolom all-blank tak bisa dibuka sama sekali (probe
# p03 agent1b: CITRA hilang, popup all-blank menolak terbuka). Nilai dgn
# spasi tepi ditandai '␣' (U+2423 OPEN BOX; prepend utk leading, append
# utk trailing) supaya 'GR' vs 'GR ' tak tampil sbg DUA checkbox identik
# (data 'GR ' nyata di rekap user — 1-c p16, probe p02 agent1b).
# Pencocokan filter TETAP EKSAK pada nilai mentah — lihat _tree_row_passes
# (label dipakai sebagai KUNCI seleksi/checkbox; nilai mentah diuji dulu,
# label sebagai fallback).
_FILTER_BLANK_LABEL = "(Kosong)"

def _filter_disp_value(v) -> str:
    """Label tampilan satu nilai daftar ⧩ (lihat catatan di atas)."""
    s = str(v)
    if s == "" or s == "nan":
        return _FILTER_BLANK_LABEL
    if s != s.strip():
        if s[:1].isspace():
            s = "␣" + s
        if s[-1:].isspace():
            s = s + "␣"
    return s

def filter_disp_mask(fmt, sel):
    """v3.12.1 — FIX "filter tidak berfungsi": mask baris yang lolos
    seleksi ⧩ — MENTAH **ATAU** LABEL TAMPILAN (pola _tree_row_passes
    v3.11.10 audit 3-c #18/#21, kini utk filter TABEL UTAMA view).

    AKAR BUG (user: "cek penyebab filter tidak berfungsi di tab nominal
    deviasi"): popup HeaderFilter meng-emit seleksi ber-LABEL TAMPILAN
    (_filter_disp_value — ''/'nan' → '(Kosong)', spasi tepi → penanda
    '␣' — data 'GR ' nyata di rekap user), sedangkan view memfilter
    dgn ``fmt.isin(sel)`` atas nilai TERFORMAT MENTAH ('GR ' ≠ 'GR␣')
    → baris yang DICENTANG justru terbuang: centang semua = baris
    hilang; search+Enter ('MLG') = 0 baris; kolom ber-sel kosong =
    '(Kosong)' tak pernah cocok. Fix: cocokkan KEDUANYA (mentah diuji
    dulu, label fallback — konvensi clone ⛶ v3.11.10 dipakai ke semua
    tabel utama ber-⧩).

    ``fmt`` = Series nilai terformat; ``sel`` = seleksi (set/list ber-
    label tampilan ATAU nilai mentah — jalur programatik lama tetap
    didukung). Return boolean Series (all-True bila sel kosong).

    v3.23.15 — PERF (zero-logic): ``disp`` kini unique-first twin
    (map_unique — fmt dijalankan hanya utk nilai UNIK, bukti §6/§7
    harness). GUARD dtype: object CAMPURAN non-str (mis. int 1 vs float
    1.0 — str() beda utk nilai ekual) → jalur .map asli (eksak).
    Mask hasil identik — bukti §7 (label '(Kosong)'/'␣'/'nan',
    dtype numeric, sel unhashable, mixed int/float)."""
    if sel is None:
        return fmt == fmt  # tanpa filter — semua lolos
    try:
        m = fmt.isin(list(sel))
    except (TypeError, ValueError):
        m = fmt == fmt
    # label tampilan (fall-back / satu-satunya jalur popup):
    try:
        disp = _disp_map_series(fmt)
        m = m | disp.isin(list(sel))
    except (TypeError, ValueError, AttributeError):
        pass
    return m


def _disp_map_series(fmt):
    """v3.23.15 — PERF: fmt.map(_filter_disp_value) unique-first dgn
    guard invariance: object dtype ber-unik non-str → jalur .map asli
    (str(1) ≠ str(1.0) — kelas formatter non-invariant; guard wajib —
    bukti §7 mixed-int/float). dtype non-object (numeric/bool/datetime)
    → nilai ekual representasi identik → twin aman."""
    try:
        codes, uniques = fmt.factorize()
    except TypeError:
        return fmt.map(_filter_disp_value)
    uniq = uniques.tolist()
    if (fmt.dtype == object and uniq
            and not all(isinstance(v, str) for v in uniq)):
        return fmt.map(_filter_disp_value)
    return map_unique(fmt, _filter_disp_value)

def col_sel_empty_columns(col_sel: dict) -> list:
    """v3.9.68 — kolom ⧩ yang seleksinya KOSONG (set() = filter aktif
    yang menyaring 0 baris — semantik v3.9.13; lihat col_sel_from_json
    tri-state). Dipakai view utk pesan status yang jujur."""
    try:
        return [str(c) for c, s in (col_sel or {}).items()
                if s is not None and len(s) == 0]
    except (TypeError, ValueError, AttributeError):
        return []

def zero_row_filter_message(col_sel: dict) -> str | None:
    """v3.9.68 — pesan jujur saat tabel 0 baris KARENA seleksi ⧩ kosong
    (audit eksternal T1: "filter aktif → 0 baris" yang disengaja tidak
    boleh disamakan dengan "tanpa filter"; pengguna diberi tahu
    KENAPA kosong + cara keluar). Return None bila tidak ada seleksi
    kosong (penyebab 0 baris bukan ⧩ kosong — status generik view
    tetap dipakai)."""
    cols = col_sel_empty_columns(col_sel)
    if not cols:
        return None
    return ("0 baris — semua nilai tidak dipilih pada filter "
            + ", ".join(f"'{c}'" for c in cols)
            + " (klik corong di header kolom lalu centang "
              "'Pilih semua' / pilih kembali nilainya)")


