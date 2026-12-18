"""
helpers.py — Helper functions yang mirror persis fnBukaSheet, fnCombineFolder,
dan fungsi text delimiter di Power Query M code.

OPTIMIZED untuk speed: vectorized text operations via .str accessor.

v3.9.37 — CACHE BACAAN FILE SUMBER (user: "ada tombol refresh untuk file
sumber, bisa gak? dan gak harus refresh semua tapi"): fn_buka_sheet kini
menyimpan bacaan per (file, sheet, header_row, raw) divalidasi SIGNATURE
(mtime_ns + ukuran). File yang tak berubah dibaca SEKALI per sesi —
run berikutnya (termasuk Refresh Terpilih) menyajikan frame dari cache
(copy defensif — pemanggil bebas memutasi). Invalidasi selektif via
read_cache_invalidate(paths) (dipakai dialog 🔄 Refresh File Sumber);
hasil identik baca ulang — hanya lebih cepat. Batas memori: estimasi
sel object (guard _READ_CACHE_MAX_CELLS, evict FIFO).

v3.9.42 — AUDIT FIX (61-a):
- F2: to_datetime_robust — string tanggal kini dayfirst=True + format='mixed'
  (konteks Indonesia dd/mm/yyyy: '01/10/2026' dulu jadi 10 Jan, '13/10/2026'
  dulu NaT — hari salah/tanggal hilang senyap; jalur serial Excel numerik
  tetap apa adanya; 'mixed' mencegah inferensi pandas membalik kolom ISO
  jadi %Y-%d-%m).
- F4: fn_combine_folder — kontribusi baris per file kini DI-LOG
  ([INFO] rincian + [WARNING] bila >1 file menyumbang baris — folder
  berisi export lama+baru/salinan menjumlah SALDO/IN/OUT 2× SENYAP
  sebelumnya).
"""
import os
import re
import threading

import numpy as np
import pandas as pd

# =============================================================================
# TEXT DELIMITER FUNCTIONS (vectorized via .str accessor)
# v3.16.0 — FIX (audit V3 E-10): text_before/after_delimiter (skalar +
# vec) TANPA call-site di seluruh repo (hanya vec_text_between_delimiters
# dipakai fn_3224/4205/4217/4215) — dead code dihapus (mengurangi
# permukaan audit; _concat_valid_values append1 ikut dihapus).
# =============================================================================

def vec_text_between_delimiters(series: pd.Series, open_delim: str = "(", close_delim: str = ")") -> pd.Series:
    """Vectorized Text.BetweenDelimiters untuk pandas Series.
    Uses regex: extract text between first open_delim and next close_delim.
    """
    # (v3.23.17 — versi SKALAR text_between_delimiters DIHAPUS: dead
    # code, 0 call-site — pola v3.16.0 text_before/after_delimiter;
    # hanya varian vec_ dipakai fn_3224/fn_4205/fn_4217/fn_4215.)
    # Escape regex special chars in delimiters
    open_esc = re.escape(open_delim)
    close_esc = re.escape(close_delim)
    pattern = f"{open_esc}([^{close_esc}]*){close_esc}"
    result = series.astype(str).str.extract(pattern, expand=False)
    # Where no match, result is NaN → convert to None
    result = result.where(result.notna(), other=None)
    # Also preserve original NaN
    result = result.where(series.notna(), other=None)
    return result


# v3.23.37 — PERF (zero-logic): helper UNIQUE-FIRST utk mask kategori.
# Pola = _norm_pair_key_series / map_unique (v3.23.15 — terbukti paritas
# test_perf_parity.py §6): factorize C-level → predikat murni dijalankan
# HANYA utk nilai UNIK → hasil bool di-map balik per baris via
# fancy-index numpy. Baris NA (kode -1) dihitung PER-BARIS persis jalur
# .map skalar (None/NaN/pd.NA bisa berbeda hasil str() — paritas penuh).
def _kat_unique_mask(kat, pred):
    """Mask boolean dari predikat per-NILAI via factorize.

    pred(v) WAJIB murni (fungsi nilai → bool; kelas lambda strip/upper/
    isin/== di kategori_* — semuanya murni & invariant-ekualitas).
    Return None bila factorize tak bisa (nilai tak-hashable / series
    non-standar) → pemanggil fallback ke jalur vectorized asli
    (astype(str).str... — hasil identik, hanya lebih lambat).
    Hasil per-baris IDENTIK pd.Series([pred(v) for v in kat-asli])."""
    try:
        codes, uniques = kat.factorize()
    except (TypeError, ValueError):
        return None
    n = len(kat)
    if n == 0:
        return pd.Series(dtype=bool, index=kat.index, name=kat.name)
    if not len(uniques):
        # semua baris NA — predikat per-baris (jarang; murah)
        return kat.map(pred)
    u_bool = np.asarray([pred(u) for u in uniques.tolist()], dtype=bool)
    out = np.empty(n, dtype=bool)
    good = codes >= 0
    if good.all():
        out[:] = u_bool[codes]
    else:
        out[good] = u_bool[codes[good]]
        for i in np.nonzero(~good)[0]:
            out[i] = pred(kat.iloc[i])
    # name dipertahankan — paritas .str.isin()/== yang mewarisi name
    return pd.Series(out, index=kat.index, dtype=bool, name=kat.name)


def kategori_blank_mask(kat: "pd.Series | None") -> "pd.Series | None":
    """v3.9.44 — mask baris TANPA kategori master (NaN/blank/'nan'/'none').

    AKAR "BUMBU PASTA KUAH MLGPAR masih belum ada di tab Deviasi GR"
    (probe E2E data nyata v3.9.44): item 42.17-only kode 100383 lolos
    whitelist versi-toleran (v3.9.41) dan masuk pipeline sampai pivot,
    TAPI tidak terdaftar di master '21. DBS Kategori' user (bukti
    workbook: hanya varian (V.20) ada di 'Data Base Aktif' & 'Data Base
    Cek Deviasi') → KATEGORI = NaN → filter KATEGORI default 'Deviasi'
    di view menyembunyikan barisnya ('nan' ≠ 'DEVIASI') — item lenyap
    DARI VIEW padahal ADA di data (hanya terlihat bila user ganti ke
    'Semua' — tanpa tahu itu, keluhan "masih belum ada" muncul lagi).

    KEBIJAKAN v3.9.45 (revisi dari v3.9.44): baris yang master-nya
    tidak kenal TIDAK BOLEH disembunyikan oleh seleksi DEFAULT 'Deviasi'
    — kelas bug "hilang senyap karena master kurang entri". v3.9.44
    sempat memasang passthrough di seleksi APA PUN, tapi dengan master
    yang men-cover sebagian barang (90% baris '-' di data nyata) filter
    kategori jadi no-op (user: "ganti tidak terjadi apa apa") → kini
    passthrough HANYA seleksi default (lihat kategori_passthrough) +
    entry combobox KATEGORI_BLANK_LABEL utk akses eksplisit; seleksi
    lain strict. Nilai kategorinya tetap kosong (jujur — tidak
    memfabrikasi 'DEVIASI').
    Konsumen: widgets (re-export) → deviasi_view · nominal_resto_view ·
    pivot_view (2 titik) + append1 jejak saldo-only tanpa kategori.
    """
    if kat is None:
        return None
    # v3.23.37 — PERF (zero-logic): predikat blank via UNIQUE-FIRST
    # (factorize C-level → predikat hanya utk nilai UNIK → bool di-map
    # balik via fancy-index). Profil Qt 300k: astype(str).str.strip()
    # .str.lower().isin() full-kolom = ±0,35s per panggil; jalur unik
    # ≈ beberapa ms (≈40 nilai unik). Hasil per-baris IDENTIK (bukti
    # paritas: test_perf_parity.py §11 v3.23.37 + fallback jalur asli
    # bila factorize tak bisa — series non-standar/unhashable).
    _m = _kat_unique_mask(
        kat, lambda v: str(v).strip().lower() in ("", "nan", "none",
                                                 "-", "—"))
    if _m is None:
        s = kat.astype(str).str.strip()
        # '-' = konvensi DISPLAY kategori kosong (deviasi_view kategori_s
        # fillna('-') — pola in_selisih_view); 'nan'/'none' = artefak
        # astype(str)/safe_to_str dari NaN master.
        _m = s.str.lower().isin(["", "nan", "none", "-", "—"])
    blank = _m
    try:
        blank = kat.isna() | blank
    except (TypeError, ValueError):
        pass  # series non-standar — mask string sudah cukup
    return blank


# v3.9.45 — label combobox utk memilih baris TANPA kategori master
# secara EKSPLISIT (akses kelas item 100383 tanpa menonaktifkan filter
# kategori barang lain).
KATEGORI_BLANK_LABEL = "(Tanpa Kategori)"

# v3.9.49 — KATEGORI DEFAULT GABUNGAN (user: "sebenernya sudah ada
# KATEGORI dari file Rekap Mentah folder Deviasi Weekly jadi bisa ambil
# kategori dari situ jadi secara default di semua tab kategori sudah
# pilih: COM DEVIASI - RESTO dan Biaya Packaging - RESTO"): kolom
# KATEGORI file Rekap Mentah (sheet '1  DEVIASI WEEKLY') kini DIBAWA
# pipeline (fn_rekap_mentah → query_full_rekap_mentah_so → append1
# override PRIORITAS atas master '21. DBS Kategori' — barang di rekap
# memakai kategori rekapnya; barang hanya-di-master/in-only tetap
# memakai master). Dua nilai kategori rekap user dijadikan seleksi
# DEFAULT gabungan di semua tab ber-filter kategori (Deviasi GR/PCS ·
# 🧮 Nominal per Resto · Pivot · default header Rekap Selisih IN).
# v3.9.55 — LABEL DIPENDEKAN (user: "Kategori kembali ke DBS kategori
# barang aja lebih valid atau tambah kategorinya jadi 2 aja dan default
# Deviasi"): entry gabungan tetap memilih TEPAT 2 kategori rekap (COM
# DEVIASI - RESTO + Biaya Packaging - RESTO — semantics v3.9.49/53 utuh)
# TAPI labelnya kini RINGKA "Deviasi (COM + Packaging)" — dropdown
# kembali tampil sebagai daftar kategori DBS (label virtual 49-char
# panjang dianggap kurang valid oleh user). Semantik STRICT v3.9.53
# (tanpa passthrough blank) TIDAK berubah; label lama 49-char tetap
# dikenali kategori_multi_values (kompatibilitas seleksi tersimpan).
KATEGORI_REKAP_VALUES = ("COM DEVIASI - RESTO", "Biaya Packaging - RESTO")
# v3.11.45 — STEM bentuk pendek nilai rekap (tanpa suffix ' - RESTO').
# AKAR BUG user "mapping manual 'COM DEVIASI' gak masuk ke tab deviasi
# gr/pcs (padahal sudah diset + instant-apply v3.11.44 bekerja)": nilai
# mapping manual/master bentuk PENDAT/ ('COM DEVIASI', 'Biaya
# Packaging') TIDAK pernah cocok seleksi default gabungan yang hanya
# memuat 2 nilai rekap ber-suffix → barang ter-apply kategori tapi tetap
# TERSEMBUNYI oleh filter default di semua tab (Deviasi GR/PCS ·
# Nominal · Pivot · Rekap Selisih IN) — terasa 'tetap sama aja' di
# SEMUA versi. Fix: seleksi gabungan kini mencocokkan stem KEDUANYA
# (case-insensitive — via kategori_filter_mask yang upper()-kan data).
# KATEGORI_REKAP_VALUES ASLI tak berubah (konsumen lama — chips rekap
# in_selisih_view — tetap memakai nilai rekap penuh).
KATEGORI_REKAP_STEMS = ("COM DEVIASI", "Biaya Packaging")
KATEGORI_GABUNGAN_VALUES = KATEGORI_REKAP_VALUES + KATEGORI_REKAP_STEMS
KATEGORI_DEFAULT_LABEL = "Deviasi (COM + Packaging)"
# v3.9.55 — label panjang v3.9.49-54 tetap cocok (seleksi tersimpan /
# pemanggil programatik lama tak berubah perilakunya).
_KATEGORI_DEFAULT_LABEL_LEGACY = "COM DEVIASI - RESTO + Biaya Packaging - RESTO"


def kategori_multi_values(sel) -> "tuple[str, ...] | None":
    """v3.9.49 — himpunan kategori yang dicocokkan seleksi GABUNGAN
    (entry default KATEGORI_DEFAULT_LABEL), atau None bila seleksi bukan
    entri gabungan.

    Konsumen memakai ini SEBELUM cabang kategori_passthrough. v3.9.53 —
    seleksi gabungan kini STRICT: view memfilter HANYA nilai gabungan
    (passthrough baris kosong DIHAPUS — lihat kategori_passthrough (d);
    user menemukan barang tanpa kategori BASKOM dll. ikut tampil).
    v3.9.50 — [audit 3-b] case-INSENSITIVE (strip+lower — parity
    kategori_passthrough; dulu exact-case: pemanggil programatik dgn
    kapitalisasi beda jatuh ke cabang strict → 0 baris + blank-pass
    tanpa disengaja).
    """
    if sel is None:
        return None
    _s = str(sel).strip().lower()
    # v3.9.55 — label baru RINGKA + label lama 49-char (legacy) dua-duanya
    # dikenali → entri gabungan yang sama.
    if _s == KATEGORI_DEFAULT_LABEL.lower() \
            or _s == _KATEGORI_DEFAULT_LABEL_LEGACY.lower():
        # v3.11.45 — + STEM bentuk pendek (fix mapping manual 'COM
        # DEVIASI' tak muncul di filter default — lihat blok konstanta).
        return KATEGORI_GABUNGAN_VALUES
    return None


def kategori_filter_mask(kat, sel):
    """v3.9.49 — mask baris yang cocok seleksi kategori GABUNGAN
    (case-insensitive + strip — entri gabungan VIRTUAL, bukan nilai data
    tunggal). None bila seleksi bukan entri gabungan atau kat None."""
    vals = kategori_multi_values(sel)
    if vals is None or kat is None:
        return None
    # v3.23.37 — PERF (zero-logic): isin via UNIQUE-FIRST (pola
    # _kat_unique_mask) — astype(str).str.strip().str.upper().isin()
    # full-kolom dulu ±0,2s @273k baris per refresh filter; hasil
    # per-baris IDENTIK (predikat murni per nilai unik).
    _vals = frozenset(v.upper() for v in vals)
    _m = _kat_unique_mask(
        kat, lambda v: str(v).strip().upper() in _vals)
    if _m is None:
        s = kat.astype(str).str.strip().str.upper()
        return s.isin(list(_vals))
    return _m


def kategori_match_mask(kat, sel):
    """v3.9.54 — mask KANONIK seleksi kategori: SEMUA cabang entri
    VIRTUAL dalam satu fungsi (semantik PERSIS jalur tampilan view —
    pivot_view _name_values/_compute_payload · nominal_resto_view ·
    deviasi_view).

    AKAR BUG (user: "ADA BUG di pop up pivot tabel yang kosong ketika aku
    double klik"): _on_double_click pivot meneruskan seleksi KATEGORI
    combobox (DEFAULT = entri gabungan virtual KATEGORI_DEFAULT_LABEL)
    ke show_details_popup yang memfilter EXACT string — label virtual
    bukan nilai data → 0 baris → popup KOSONG pada setiap double-click
    dengan kategori default sejak v3.9.49.

    Cabang (urutan & semantik identik blok filter view):
    1. KATEGORI_BLANK_LABEL → kategori_blank_mask (baris tanpa kategori);
    2. entri gabungan → kategori_filter_mask (isin multi-nilai virtual,
       case-insensitive);
    3. legacy 'Deviasi' (kategori_passthrough) → exact | blank;
    4. seleksi eksplisit lain → exact string match.

    Return mask boolean Series; None bila `kat` None ATAU `sel` bukan
    filter aktif (None/kosong/'(All)') — pemanggil melanjutkan tanpa
    memfilter.
    """
    if kat is None or sel is None:
        return None
    sel_s = str(sel)
    if not sel_s.strip() or sel_s == "(All)":
        return None
    if sel_s == KATEGORI_BLANK_LABEL:
        return kategori_blank_mask(kat)
    m = kategori_filter_mask(kat, sel_s)
    if m is not None:
        return m
    if kategori_passthrough(sel_s):
        blank = kategori_blank_mask(kat)
        # v3.23.5 — normalisasi case/strip kedua sisi (konsisten dgn
        # kategori_passthrough yang case-insensitive — lihat catatan
        # cabang exact di bawah)
        _sel_up = sel_s.strip().upper()
        # v3.23.37 — PERF (zero-logic): == via UNIQUE-FIRST (pola
        # _kat_unique_mask).
        _m = _kat_unique_mask(
            kat, lambda v: str(v).strip().upper() == _sel_up)
        if _m is None:
            _m = (kat.astype(str).str.strip().str.upper() == _sel_up)
        return _m | blank
    # v3.23.5 — AUDIT FIX 1-a#6 (deep audit): cabang exact-match kini
    # case/whitespace-insensitive (upper+strip kedua sisi — konsisten
    # dgn kategori_passthrough/kategori_filter_mask di atas yang
    # menormalkan case; dulu pemanggil programatik dgn 'deviasi' hanya
    # memfilter baris blank). Seleksi dari combobox UI tetap nilai data
    # persis — hasil identik.
    _sel_up = sel_s.strip().upper()
    # v3.23.37 — PERF (zero-logic): == via UNIQUE-FIRST (pola
    # _kat_unique_mask) — profil Qt 300k: kategori_match_mask = 0,42s
    # per refresh (astype/strip/upper 273k baris); kini predikat hanya
    # utk ±40 nilai unik + map-back numpy. Hasil per-baris IDENTIK.
    _m = _kat_unique_mask(
        kat, lambda v: str(v).strip().upper() == _sel_up)
    if _m is None:
        return kat.astype(str).str.strip().str.upper() == _sel_up
    return _m


def kategori_has_default_values(series) -> bool:
    """v3.9.49 — apakah kolom KATEGORI memuat salah satu nilai rekap
    default (dipakai view utk memasang entry gabungan + seleksi default
    hanya bila relevan dgn data — tanpa itu, entry default di data tanpa
    kategori rekap akan memfilter 0 baris secara membingungkan).
    v3.11.45 — STEM ikut dihitung: data yang hanya memuat nilai bentuk
    pendek ('COM DEVIASI' — mis. hasil mapping manual) pun layak mendapat
    entry default (seleksinya kini cocok — KATEGORI_GABUNGAN_VALUES)."""
    if series is None:
        return False
    try:
        # v3.23.37 — PERF (zero-logic): unique-FIRST — profil Qt 300k:
        # dropna().astype(str).str.strip().str.upper() full-kolom
        # (273k baris) = 0,25s per panggil ×2 view (deviasi + pivot);
        # any(isin) hanya bergantung NILAI UNIK → cukup cek unik
        # (±40 nilai). Hasil bool IDENTIK.
        _uniq = series.dropna().unique()
        _vals = frozenset(v.upper() for v in KATEGORI_GABUNGAN_VALUES)
        return any(str(u).strip().upper() in _vals for u in _uniq)
    except (AttributeError, TypeError, ValueError):
        return False


def kategori_passthrough(sel) -> bool:
    """v3.9.45 — apakah seleksi kategori meng-include baris TANPA
    kategori master (passthrough kategori_blank_mask)?

    HANYA seleksi DEFAULT 'Deviasi' (case-insensitive). Latar v3.9.45
    (user: "filter kategori di tab deviasi gr dan pcs kok seperti
    ngebug? aku ganti tidak terjadi apa apa"): v3.9.44 memasang
    passthrough di SEMUA seleksi — dengan master '21. DBS Kategori'
    yang hanya men-cover SEBAGIAN barang (probe E2E data nyata: 90%
    baris pivot ber-KATEGORI '-'), baris '-' tampil di seleksi APA PUN
    → mengganti kategori praktis tidak mengubah apa pun (Semua ==
    DEVIASI == 1.347 baris di probe) — filter jadi no-op.

    KEBIJAKAN (v3.9.45 → direvisi v3.9.53):
    (a) default 'Deviasi' TETAP meng-include baris tanpa kategori —
        perlindungan kelas 100383 era pra-kategori-rekap (barang
        ber-deviasi yang belum masuk master tidak boleh lenyap senyap
        dari tab Deviasi — keluhan v3.9.44);
    (b) seleksi eksplisit LAIN = STRICT (filter bekerja normal —
        keluhan v3.9.45);
    (c) baris tanpa kategori punya entry combobox sendiri
        (KATEGORI_BLANK_LABEL) utk akses eksplisit;
    (d) v3.9.53 — entri GABUNGAN default KATEGORI_DEFAULT_LABEL kini
        STRICT (TIDAK ber-passthrough): user: "kok ada nama barang yang
        bukan kategori COM Deviasi + Packaging Deviasi misal BASKOM
        STAINLESS 18 CM, BASKOM STAINLESS UK 26 CM dll coba cek apa ini
        bug?" — passthrough blank membuat barang TANPA kategori (mis.
        perlengkapan BASKOM) ikut tampil di seleksi default. Proteksi
        kelas 100383 kini DIPENUHI KATEGORI REKAP v3.9.49 (barang
        ber-deviasi ber-kategori rekap tetap tampil di seleksi default,
        mis. BUMBU PASTA KUAH (V.20)); kelas tanpa kategori tetap
        terjangkau lewat entry '(Tanpa Kategori)' + jumlah tersembunyi
        dinyatakan di status view — tidak lenyap senyap.
    Konsumen: deviasi_view ×2 · nominal_resto_view · pivot_view ×2
    (via re-export widgets).
    """
    if sel is None:
        return False
    return str(sel).strip().lower() == "deviasi"


# =============================================================================
# COMBINE FOLDER (mirror fnCombineFolder + fnBukaSheet)
# =============================================================================

def _natural_sort_key(path: str) -> tuple:
    """v3.11.10 — FIX (audit 3-b, bug #10): kunci urutan file NATURAL
    (numeric-aware): path dipecah re.split(r"(\\d+)") dan segmen digit
    dibandingkan sebagai INT — 'snapshot 2.xlsx' < 'snapshot 10.xlsx'
    (lexikografis murni: '2' > '10' → snapshot LAMA yang menang di
    keep='last' saldo sistem 42.17; probe p08: 20 → 99). Nama ISO-date /
    zero-padded / tanpa digit urutannya IDENTIK dgn leksikografis, jadi
    semua konsumen urutan lama (42.17 saldo awal 'keep=last urutan nama
    file' by-design, harga 41.09 keep='last', log kontribusi per-file)
    hanya BISA membaik, tidak pernah berbalik. Posisi segmen selalu
    berselang str/int (genap=str, ganjil=int) → perbandingan tuple tak
    pernah membandingkan int vs str."""
    return tuple(int(seg) if seg.isdigit() else seg
                 for seg in re.split(r"(\d+)", path))


def _list_excel_files(folder_path: str) -> list[str]:
    """List semua file Excel di folder, exclude hidden & temp files.
    v3.3.1: sertakan *.xlsb — sumber SO user kini berupa workbook gabungan
    .xlsb ("01.1 CEK STOCK V2.xlsb") yang sebelumnya TIDAK terbaca sama
    sekali (akibatnya Saldo SO kosong semua di tab Deviasi GR/PCS).
    v3.11.10 — FIX (audit 3-b, bug #9): pencocokan ekstensi kini
    CASE-INSENSITIVE (os.listdir + lower().endswith — dulu glob
    lowercase-only: 'A2.XLSX'/'B2.XLSB'/'c1.XLS' tak terbaca SAMA SEKALI
    di filesystem case-sensitive; perilaku Windows tak berubah — probe
    p07: 3/7 → 7/7). Urutan tetap sorted (kini natural sort — lihat
    _natural_sort_key)."""
    if not os.path.isdir(folder_path):
        return []
    # v3.11.10 — ekstensi case-insensitive (mirror perilaku glob Windows)
    _exts = (".xlsx", ".xls", ".xlsm", ".xlsb")
    try:
        _names = os.listdir(folder_path)
    except OSError:
        return []
    # Filter: exclude hidden files (check basename, not full path) & temp
    # lock files (~$...)
    files = [os.path.join(folder_path, n) for n in _names
             if n.lower().endswith(_exts)
             and not n.startswith("~$")
             and not n.startswith(".")]
    return sorted(files, key=_natural_sort_key)


def _get_excel_engine() -> str:
    """Detect best available Excel engine.
    Priority: calamine (Rust, 10-20x faster) > openpyxl (default).
    """
    try:
        import python_calamine  # noqa: F401 — cek ketersediaan
        return "calamine"
    except ImportError:
        return None  # default to openpyxl


# Cache engine detection (only check once)
_EXCEL_ENGINE = _get_excel_engine()


# =============================================================================
# v3.9.37 — CACHE BACAAN FILE SUMBER (refresh selektif tanpa baca ulang
# file yang tak berubah; user: "gak harus refresh semua")
# =============================================================================
_READ_CACHE: dict = {}          # key -> {"sig", "df", "cells"}
_READ_CACHE_LOCK = threading.Lock()
_READ_CACHE_CELLS = 0           # total sel ter-cache (guard memori)
_READ_CACHE_MAX_CELLS = 20_000_000   # ~estimasi 20 juta sel object
_READ_CACHE_HIT_FILES: set = set()   # normpath file yang disajikan cache
_READ_CACHE_MISS_FILES: set = set()  # normpath file yang dibaca disk


def _read_cache_key(file_path: str, sheet_name, header_row: int,
                    raw: bool):
    """Kunci cache: path ternormalisasi (Windows case-insensitive) +
    sheet + header_row + raw — signature file divalidasi TERPISAH."""
    return (os.path.normcase(os.path.normpath(file_path)),
            str(sheet_name), int(header_row), bool(raw))


def _read_cache_sig(file_path: str):
    """Signature file: (mtime_ns, ukuran). None = file tak terbaca stat
    (hilang/terkunci) → cache MISS (baca ulang; kegagalan mengikuti jalur
    error fn_buka_sheet yang sudah ada)."""
    try:
        st = os.stat(file_path)
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def _read_cache_get(key, sig):
    """Ambil frame dari cache bila signature cocok → COPY defensif
    (pemanggil boleh memutasi hasilnya — insert kolom Name / ffill di
    fn_combine_folder — tanpa menodai entry cache)."""
    with _READ_CACHE_LOCK:
        entry = _READ_CACHE.get(key)
        if entry is None or sig is None or entry["sig"] != sig:
            return None
        _READ_CACHE_HIT_FILES.add(key[0])
        return entry["df"].copy()


def _read_cache_put(key, sig, df) -> None:
    """Simpan copy frame ke cache (evict FIFO bila guard sel terlampaui).
    Frame yang DISIMPAN adalah copy — frame asli dikembalikan ke
    pemanggil (boleh dimutasi bebas). Frame yang melebihi batas sel
    sendirian DITOLAK sebelum eviksi (cache lain tak diganggu)."""
    if sig is None or df is None:
        return
    try:
        cells = int(df.shape[0]) * int(df.shape[1])
    except (TypeError, ValueError):
        return
    if cells <= 0:
        return
    global _READ_CACHE_CELLS
    with _READ_CACHE_LOCK:
        # v3.9.70 — audit ulang v3.9.69 (P2): frame raksasa yang melebihi
        # guard SENDIRIAN ditolak SEBELUM eviksi — dulu loop eviksi
        # mengosongkan SELURUH cache demi frame yang akhirnya ditolak
        # guard juga (cache lain terbuang percuma).
        if cells > _READ_CACHE_MAX_CELLS:
            return
        # v3.9.70 — audit ulang v3.9.69 (P2, lanjutan fix v3.9.69): entry
        # lama key-sama DILEPAS dari dict (pop) → kontribusi selnya
        # dikembalikan SEKALI. Fix v3.9.69 hanya mengurangi counter TANPA
        # melepas entry → bila entry lama ikut ter-eviksi FIFO, selnya
        # dikurangi DUA KALI (contoh audit, batas 100: A=30 B=40 C=20 →
        # ganti A→50 → eviksi hapus A-lama → counter 80 padahal isi dict
        # 110; counter bisa negatif → keputusan eviksi/tolak kacau).
        # Salah akuntansi, bukan salah data. (Riwayat v3.9.69/P2.1:
        # dulu counter hanya ditambah sel baru — 100 → ditimpa 150 →
        # counter 250; pemicu nyata sig-mismatch mtime+size antar-run.)
        _old = _READ_CACHE.pop(key, None)
        if _old is not None:
            _READ_CACHE_CELLS -= _old.get("cells", 0)
        # evict FIFO sampai muat (dict = urutan insert)
        while (_READ_CACHE_CELLS + cells > _READ_CACHE_MAX_CELLS
               and _READ_CACHE):
            _old_k, _old = next(iter(_READ_CACHE.items()))
            _READ_CACHE.pop(_old_k, None)
            _READ_CACHE_CELLS -= _old.get("cells", 0)
        if _READ_CACHE_CELLS + cells > _READ_CACHE_MAX_CELLS:
            return  # defensif (hanya bila MAX menyusut saat runtime)
        _READ_CACHE[key] = {"sig": sig, "df": df.copy(), "cells": cells}
        _READ_CACHE_CELLS += cells
        _READ_CACHE_MISS_FILES.add(key[0])


def read_cache_invalidate(paths=None) -> int:
    """v3.9.37 — buang entry cache file sumber. Return jumlah entry
    yang dibuang.

    paths=None → SEMUA entry dibuang ("Refresh Semua" = baca ulang
    semua file dari disk). Bila list/set path → hanya entry yang
    file-nya termasuk (pencocokan normcase+normpath — jalur Windows
    beda kapital / separator tetap kena)."""
    global _READ_CACHE_CELLS
    with _READ_CACHE_LOCK:
        if paths is None:
            n = len(_READ_CACHE)
            _READ_CACHE.clear()
            _READ_CACHE_CELLS = 0
            return n
        targets = {os.path.normcase(os.path.normpath(str(p)))
                   for p in paths}
        drop = [k for k in _READ_CACHE if k[0] in targets]
        for k in drop:
            _READ_CACHE_CELLS -= _READ_CACHE[k].get("cells", 0)
            _READ_CACHE.pop(k, None)
        return len(drop)


def read_cache_stats() -> tuple:
    """v3.9.37 — (n_entry, n_file_unik, n_file_hit, n_file_miss) utk
    log observabilitas (file ter-cache / disajikan cache / dibaca disk)."""
    with _READ_CACHE_LOCK:
        files = {k[0] for k in _READ_CACHE}
        return (len(_READ_CACHE), len(files),
                len(_READ_CACHE_HIT_FILES), len(_READ_CACHE_MISS_FILES))


def read_cache_reset_counters() -> None:
    """v3.9.37 — reset penghitung hit/miss per-file (dipanggil app di
    AWAL tiap run pipeline supaya log akhir run mencerminkan run itu)."""
    with _READ_CACHE_LOCK:
        _READ_CACHE_HIT_FILES.clear()
        _READ_CACHE_MISS_FILES.clear()


def _xlsb_engine() -> str | None:
    """Engine untuk file .xlsb: calamine (jika ada) > pyxlsb > None.
    None = engine tidak tersedia (.xlsb harus di-skip dengan pesan jelas)."""
    if _EXCEL_ENGINE == "calamine":
        return "calamine"
    try:
        import pyxlsb  # noqa: F401 — cek ketersediaan
        return "pyxlsb"
    except ImportError:
        return None


def _list_sheet_names(file_path: str) -> list[str]:
    """Daftar nama sheet dari file Excel (semua format, termasuk .xlsb).
    Urutan coba: calamine > openpyxl (.xlsx) / pyxlsb (.xlsb)."""
    low = file_path.lower()
    # 1) calamine — cepat untuk semua format
    if _EXCEL_ENGINE == "calamine":
        try:
            from python_calamine import load_workbook
            return list(load_workbook(file_path).sheet_names)
        except Exception:
            pass
    # 2) .xlsb → pyxlsb
    if low.endswith(".xlsb"):
        try:
            from pyxlsb import open_workbook
            with open_workbook(file_path) as wb:
                return list(wb.sheets)
        except Exception:
            return []
    # 3) .xlsx/.xlsm → openpyxl
    try:
        import openpyxl
        wb = openpyxl.load_workbook(file_path, read_only=True)
        names = list(wb.sheetnames)
        wb.close()
        return names
    except Exception:
        return []


def stop_check(stop_event, fase: str) -> None:
    """v3.9.72 — checkpoint ⏹ Stop (audit 1-d: Stop dulu hanya dicek di 5
    titik; fase baca file/rincian PO/audit tak tersentuh → ⏹ menunggu
    fase PENUH selesai).

    Mekanisme IDENTIK checkpoint append1.py (lazy import): PipelineStopped
    hidup di src.main yang MEMUAT seluruh paket pipeline → import
    level-modul = sirkular; import DI DALAM fungsi aman karena saat
    pipeline berjalan src.main pasti sudah termuat penuh (dipanggil dari
    run_pipeline), dan saat modul dipakai sendirian (test) import fresh
    src.main → rantai pipeline-modules sudah ada di sys.modules → putus.
    Semua pemanggilan default None = perilaku lama (tanpa biaya cek)."""
    if stop_event is not None and stop_event.is_set():
        from src.main import PipelineStopped
        raise PipelineStopped(f"Dihentikan saat {fase}")


def fn_buka_sheet(file_path: str, sheet_name: str, header_row: int = 0,
                   raw: bool = False, stop_event=None) -> pd.DataFrame:
    """
    Mirror M: fnBukaSheet(binary, sheetName, doPromote).
    Baca sheet tertentu dari file Excel.

    OPTIMIZED: gunakan calamine engine (Rust) jika tersedia — 10-20x faster.
    Fallback ke openpyxl jika calamine tidak terinstall.
    v3.3.1: file .xlsb didukung (engine pyxlsb bila calamine absen).

    raw=True: baca tanpa header (header=None), kolom = Column1, Column2, ...
              Mirror M doPromote=null/false.
    raw=False: baca dengan header di baris header_row (0-indexed).
              Mirror M doPromote=true + Skip(N) + PromoteHeaders.
              header_row=4 = skip rows 0-3, row 4 jadi header.

    stop_event: v3.9.72 — threading.Event opsional; dicek SEBELUM baca
              (disk/cache) supaya loop pemanggil bisa berhenti ANTAR sheet.
              PEMANGGIL dgn try/except-skip harus cek di loop-nya sendiri
              (raise ini TIDAK boleh tertelan jalur skip-file — pola
              fn_combine_folder/fn_9901 memakai cek di kepala loop).
    """
    # v3.9.72 — checkpoint ⏹ sebelum baca (openpyxl bisa detik-detik per
    # file 9MB; tanpa cek, ⏹ baru terasa setelah SELURUH folder selesai)
    stop_check(stop_event, f"baca sheet {os.path.basename(file_path)!r}")
    # v3.3.1: pilih engine eksplisit untuk .xlsb (openpyxl tidak bisa .xlsb;
    # pandas default-engine pun butuh pyxlsb terinstall — beri pesan jelas)
    # v3.9.37: cache bacaan (signature mtime+ukuran) — file tak berubah
    # tak dibaca ulang dari disk (Refresh Terpilih: hanya file pilihan
    # user yang dibaca ulang; hasil identik).
    _rc_key = _read_cache_key(file_path, sheet_name, header_row, raw)
    _rc_sig = _read_cache_sig(file_path)
    _rc_hit = _read_cache_get(_rc_key, _rc_sig)
    if _rc_hit is not None:
        return _rc_hit
    if file_path.lower().endswith(".xlsb") and _EXCEL_ENGINE != "calamine":
        xlsb_eng = _xlsb_engine()
        if xlsb_eng is None:
            raise ImportError(
                "File .xlsb membutuhkan package 'pyxlsb' atau "
                "'python-calamine' — jalankan: pip install pyxlsb")
        engine_kwargs = {"engine": xlsb_eng}
    else:
        engine_kwargs = {"engine": _EXCEL_ENGINE} if _EXCEL_ENGINE else {}
    try:
        if raw:
            df = pd.read_excel(file_path, sheet_name=sheet_name, header=None,
                                dtype=object, **engine_kwargs)
        else:
            df = pd.read_excel(file_path, sheet_name=sheet_name, header=header_row,
                                dtype=object, **engine_kwargs)
        _read_cache_put(_rc_key, _rc_sig, df)
        return df
    except Exception as e:
        # Fallback to openpyxl if calamine fails (e.g., unsupported format)
        # audit: .xlsb TIDAK di-fallback openpyxl (openpyxl tak dukung
        # .xlsb — re-read tanpa engine pasti gagal lagi dgn error yang
        # lebih buruk & menimpa error calamine ASLI); error asli tetap
        # propagate ke pemanggil.
        if file_path.lower().endswith(".xlsb"):
            raise e
        if _EXCEL_ENGINE:
            # v3.16.0 — FIX (audit V3 E-7): exception PERTAMA di-log sebelum
            # retry — bila retry openpyxl sukses, penyebab kegagalan engine
            # utama dulu LENYAP SENYAP (bentuk data bisa relevan utk
            # diagnosa; pola log [INFO] pipeline).
            print(f"[INFO] fn_buka_sheet: engine utama {_EXCEL_ENGINE!r} "
                  f"gagal utk {file_path} (sheet {sheet_name!r}), fallback "
                  f"openpyxl: {e!r}")
            if raw:
                df = pd.read_excel(file_path, sheet_name=sheet_name, header=None, dtype=object)
            else:
                df = pd.read_excel(file_path, sheet_name=sheet_name, header=header_row, dtype=object)
            _read_cache_put(_rc_key, _rc_sig, df)
            return df
        raise e


def fn_combine_folder(folder_path: str, sheet_name: str, header_row: int = 0,
                       raw: bool = False, add_name_col: bool = False,
                       ffill_cols: "list[str] | None" = None,
                       stop_event=None,
                       files: "list[str] | None" = None) -> pd.DataFrame:
    """
    Mirror M: fnCombineFolder(folderPath, sheetName, doPromote).

    raw=True: baca tanpa header per file, gabungkan raw.
              Mirror M doPromote=null/false.
    raw=False: baca dengan header_row per file, gabungkan by column name.
              Mirror M doPromote=true.

    add_name_col: jika True, tambah kolom "Name" berisi nama file (basename).
                  Diperlukan untuk fnRekapMentah (NAMA RESTO dari file name).

    files: v3.23.28 — list path file Excel EKSPLISIT (full path) untuk
           DIPAKAI ALIH-ALIH listing folder — pemanggil yang sudah
           memilih file sendiri (mis. master DBS Kategori kini hanya
           file 'DBS_KATEGORI*' di folder '21. DBS Kategori' — file
           lain/salinan/backup di folder sama tidak boleh ikut
           menjumlahkan master). None (default) = listing semua Excel
           di folder (perilaku lama).

    ffill_cols: v3.9.33 — AUDIT FIX (48-a): list nama kolom yang di-ffill
                PER FILE sebelum concat. Nilai ber-pola grup header (mis.
                kolom 'Kategori Barang' 42.17 — hanya terisi di baris
                pertama grup) harus di-ffill DALAM file yang sama; ffill
                pada frame hasil CONCAT membuat file berikutnya mewarisi
                nilai EKOR file sebelumnya (kategori lintas file bleed —
                uji 48-a: file-2 grup pertama mewarisi kategori terakhir
                file-1). Bisa berisi beberapa kandidat nama kolom — semua
                yang ada di file di-ffill. Default None = perilaku lama.

    stop_event: v3.9.72 — threading.Event opsional; dicek di KEPALA loop
                per file (checkpoint ANTAR baca file — audit 1-d: dulu ⏹
                baru bereaksi setelah folder penuh terbaca). Cek sengaja
                DI LUAR try/except-skip-file supaya PipelineStopped TIDAK
                tertelan jalur WARNING-skip (baris file baik-baik saja
                dianggap rusak). fn_buka_sheet TIDAK diberi stop_event
                dari sini — cek kepala-loop sudah cukup (baca file tunggal
                memang tak bisa dipotong di tengah).
    """
    files = list(files) if files is not None else _list_excel_files(folder_path)
    if not files:
        return pd.DataFrame()

    dfs = []
    # v3.9.42 — AUDIT FIX (61-a, F4): kontribusi baris per file dikumpulkan
    # SEBELUM concat (mirror log fn_9901 v3.9.33) — concat dulu SENYAP:
    # folder berisi 2 file (export lama + baru / salinan) menjumlahkan
    # SALDO/IN/OUT 2× tanpa jejak apa pun di log.
    kontribusi = []      # (basename, n_baris) per file yang berhasil dibaca
    for f in files:
        # v3.9.72 — checkpoint ⏹ ANTAR file (di luar try: Stop ≠ skip-file)
        stop_check(stop_event, f"combine folder {os.path.basename(f)!r}")
        try:
            if raw:
                df = fn_buka_sheet(f, sheet_name, raw=True)
            else:
                df = fn_buka_sheet(f, sheet_name, header_row=header_row)
            if df is not None and len(df) > 0:
                if add_name_col:
                    # Insert Name column at position 0
                    df.insert(0, "Name", os.path.basename(f))
                if ffill_cols:
                    # v3.9.33 — AUDIT FIX (48-a): ffill PER FILE sebelum
                    # concat (mirror pola per-file fn_4109) — grup kategori
                    # file berikutnya TIDAK mewarisi ekor file sebelumnya.
                    for c in ffill_cols:
                        if c in df.columns:
                            df[c] = df[c].ffill()
                dfs.append(df)
                kontribusi.append((os.path.basename(f), len(df)))
        except Exception as e:
            print(f"  [WARNING] Skip file {os.path.basename(f)}: {e}")

    if not dfs:
        return pd.DataFrame()

    if raw:
        # Raw mode: concat by position (columns are 0, 1, 2, ...)
        # Use ignore_index + sort=False for speed
        combined = pd.concat(dfs, ignore_index=True, sort=False)
    else:
        # Header mode: concat by column name
        combined = pd.concat(dfs, ignore_index=True, sort=False)

    # v3.9.42 — AUDIT FIX (61-a, F4): log kontribusi per file — [INFO]
    # ringkas selalu tercetak (observabilitas); >1 file menyumbang baris
    # → [WARNING] mencolok (pola log duplikat fn_9901 v3.9.33): file
    # kembar/salinan export di folder data menjumlahkan baris 2×.
    if kontribusi:
        rincian = ", ".join(f"{nama}={n}" for nama, n in kontribusi)
        print(f"  [INFO] combine_folder {folder_path}: {len(combined)} baris "
              f"dari {len(kontribusi)} file ({rincian})")
        if len(kontribusi) > 1:
            print(f"  [WARNING] combine_folder {folder_path}: "
                  f"{len(kontribusi)} file menyumbang baris — pastikan "
                  f"bukan duplikat export (baris dijumlah 2× bila file "
                  f"kembar)")
    return combined


def promote_headers(df: pd.DataFrame) -> pd.DataFrame:
    """
    Mirror M: Table.PromoteHeaders(table, [PromoteAllScalars = true]).
    Row 0 jadi header, drop row 0.
    Jika ada duplicate column names after promote, keep first.
    """
    if df.empty:
        return df

    # Extract row 0 as headers
    headers = df.iloc[0].tolist()

    # Drop row 0
    result = df.iloc[1:].reset_index(drop=True)

    # Set new headers
    # Handle None/NaN in headers → replace with "ColumnN"
    new_cols = []
    seen = {}
    for i, h in enumerate(headers):
        if h is None or (isinstance(h, float) and pd.isna(h)):
            h = f"Column{i+1}"
        h = str(h)
        # Handle duplicates: append _1, _2, etc.
        if h in seen:
            seen[h] += 1
            h = f"{h}_{seen[h]}"
        else:
            seen[h] = 0
        new_cols.append(h)

    result.columns = new_cols
    return result


# =============================================================================
# v3.9.33 — PRE-FLIGHT FOLDER DATA (kontrak — dipanggil app.py agent 49-c)
# =============================================================================

def preflight_folders(cfg) -> tuple[list[tuple[str, str]], list[tuple[str, int]]]:
    """v3.9.33 — pre-flight validasi folder data SEBELUM pipeline jalan.

    Return (missing, counts):
    - missing: [(key, full_path)] utk folder Folders[key] yang path-nya
      TIDAK ada (RootPath sendiri invalid → label 'RootPath').
    - counts: [(key, jumlah file .xls*)] per key Folders (folder hilang → 0).

    Audit 48-f HIGH: folder data hilang / RootPath salah dulu membuat
    pipeline 'SELESAI' hijau + tabel kosong SENYAP. app.py memanggil ini
    sebelum run_pipeline utk menampilkan peringatan eksplisit ke user
    (folder mana yang hilang + berapa file yang akan terbaca).
    """
    root = str(getattr(cfg, "RootPath", "") or "")
    missing: list = []
    counts: list = []
    if not os.path.isdir(root):
        # RootPath sendiri invalid → semua subfolder ikut hilang; catat
        # sebagai entri khusus 'RootPath' di depan.
        missing.append(("RootPath", root))
    folders = getattr(cfg, "Folders", None) or {}
    for key in sorted(folders):
        try:
            full = cfg.folder(key)
        except Exception:
            full = os.path.join(root, str(folders[key]))
        # hitung file utk SEMUA key (folder hilang → 0, kontrak)
        counts.append((key, len(_list_excel_files(full))))
        if not os.path.isdir(full):
            missing.append((key, full))
    return missing, counts


# =============================================================================
# COLUMN OPERATIONS (mirror M Table functions)
# =============================================================================

def safe_to_numeric(series: pd.Series) -> pd.Series:
    """Convert series ke numeric, null untuk yang gagal. Mirror Table.TransformColumnTypes ke number."""
    return pd.to_numeric(series, errors="coerce")


def safe_to_str(series: pd.Series) -> pd.Series:
    """Convert series ke string, null tetap null. Mirror Table.TransformColumnTypes ke text.
    OPTIMIZED: vectorized, no .apply()."""
    # Use vectorized approach: where notna, convert to str; where na, keep None
    mask = series.notna()
    result = pd.Series(index=series.index, dtype=object)
    result[mask] = series[mask].astype(str)
    result[~mask] = None
    return result


def to_datetime_robust(series: pd.Series) -> pd.Series:
    """
    v3.9.28 — pd.to_datetime yang TAHAN SERIAL EXCEL numerik.

    Sumber masalah: file .xlsb dibaca lewat engine pyxlsb menghasilkan sel
    tanggal sebagai SERIAL MENTAH (mis. 46290 = 2026-09-25) — pyxlsb tidak
    mengonversi sel tanggal ke datetime. pd.to_datetime(46290) membacanya
    sebagai NANODETIK-EPOCH (1970-01-01 + 46µs) → SEMUA nilai jatuh ke
    hari 1 → In_H = 0 untuk H > 1 → 'Stok Seharusnya' salah & flag
    'Hitung Manual' palsu (reproduksi: sheet '4  42 05' workbook user —
    4.591 baris serial → 100% hari 1 pra-fix).

    Aturan: nilai NUMERIC dalam rentang serial Excel wajar (20000..80000
    ≈ th 1954..2119 — tak mungkin tumpang tindih dgn nomor hari 1..31)
    dikonversi via epoch Excel 1899-12-30 (pecahan waktu ikut terbawa);
    nilai lain (datetime/Timestamp/string tanggal) diparse
    pd.to_datetime seperti biasa. Kolom datetime64 apa adanya.

    v3.9.42 — AUDIT FIX (61-a, F2): string tanggal kini dayfirst=True.
    Konteks Indonesia = dd/mm/yyyy — tanpa dayfirst, '01/10/2026'
    diparse 10 Jan (padahal maksudnya 1 Okt → H/hari salah) dan
    '13/10/2026' jadi NaT (bulan '13' tak ada → tanggal HILANG senyap).
    Hanya jalur STRING yang kena; jalur serial-Excel numerik di bawah
    tetap apa adanya (numerik bukan parse string).
    format='mixed' WAJIB: inferensi satu-format pandas dgn dayfirst
    membalik kolom ISO ('2026-10-01' ditebak %Y-%d-%m → 10 Jan —
    korupsi senyap); 'mixed' mem-parse per-elemen → dd/mm dan ISO
    hidup berdampingan benar. Perf aman utk data tanggal (nilai unik
    sedikit — per bulan ±31 — cache format pandas efektif).
    """
    s = series if isinstance(series, pd.Series) else pd.Series(series)
    if pd.api.types.is_datetime64_any_dtype(s):
        return s
    num = pd.to_numeric(s, errors="coerce")
    serial = num.notna() & num.between(20000.0, 80000.0)
    if not bool(serial.any()):
        # v3.9.42 — dayfirst=True + format='mixed' (lihat docstring):
        # seluruh nilai di sini string/datetime → parse dd/mm/yyyy tanpa
        # merusak format ISO.
        return pd.to_datetime(s, errors="coerce", dayfirst=True,
                              format="mixed")
    # serial Excel (float/int; hasil pyxlsb .xlsb / export numerik) → Timestamp
    ser_ts = pd.Timestamp("1899-12-30") + pd.to_timedelta(
        num.where(serial), unit="D")
    # nilai non-serial → jalur parse biasa (string/datetime objek)
    # v3.9.42 — dayfirst=True + format='mixed' (mirror cabang no-serial
    # di atas): string dd/mm/yyyy di baris non-serial juga harus parse
    # 1 Okt, bukan 10 Jan.
    rest = pd.to_datetime(s.where(~serial), errors="coerce", dayfirst=True,
                          format="mixed")
    return ser_ts.where(serial, rest)


def resto_from_cabang_po(val) -> str:
    """v3.9.30 — Cabang PO Rincian 32.43 → kode resto: bagian setelah
    titik TERAKHIR ("1370.MLGPAR" → "MLGPAR"; tanpa titik → nilai apa
    adanya). Satu logika bersama pipeline (fn_audit PO Menunggu) + UI
    (rincian_po_view._resto_name delegasi ke sini).

    NA-safety (mirror _doc_code_str — dulu `str(val or "")` mengevaluasi
    bool(pd.NA) → TypeError) + float integral di-stringify TANPA ".0"
    (1370.0 → "1370"; dulu "1370.0" → rsplit titik terakhir → "0")."""
    if val is None:
        return ""
    try:
        if pd.isna(val):
            return ""
    except (TypeError, ValueError):
        pass
    if isinstance(val, float) and val.is_integer():
        val = int(val)
    s = str(val or "").strip()
    if not s or s.lower() in ("none", "nan"):
        return ""
    # float non-integral (mis. 1370.5): perilaku lama dipertahankan —
    # rsplit titik terakhir ("1370.5" → "5")
    return s.rsplit(".", 1)[-1].strip() if "." in s else s


def date_to_day(series: pd.Series) -> pd.Series:
    """
    Mirror M: Table.TransformColumns(t, {{"Tanggal", Date.Day, Int64.Type}}).
    Ambil day-of-month dari datetime/date column. Return Int64.
    OPTIMIZED: vectorized via .dt accessor.
    v3.9.28: dibangun di atas to_datetime_robust — kolom tanggal numerik
    (serial Excel, mis. dari file .xlsb via pyxlsb) dikonversi benar,
    bukan dibaca sbg nanodetik-epoch → hari 1 (lihat docstring helper).
    """
    dt = to_datetime_robust(series)
    return dt.dt.day.astype("Int64")


# =============================================================================
# v3.11.10 — FIX (audit 3-b, bug #6): NORMALISASI KUNCI PASANGAN
# (Nama Barang × NAMA RESTO) untuk grouping/merge pivot append1.
# Konvensi = PERSIS lookup saldo-sistem deviasi_view v3.11.1 ("upper +
# rapat spasi" untuk barang; "upper + segmen resto setelah titik" untuk
# resto — duplikat LOKAL _norm_name_lalu/_norm_resto_lalu nominal_common,
# pipeline tidak boleh import ui; segmen-titik-terakhir resto juga mirror
# resto_from_cabang_po) + float-utuh → string int (mirror _value_to_text
# BUG-21 — sel numerik 100383 vs teks '100383' menjadi kunci sama).
# =============================================================================
_NA_KEY = "\x00NA"

# v3.16.0 — FIX (audit V3 E-1): pola string-bentuk-float-utuh ('100383.0'
# / '100383.00' — hasil astype(str)/safe_to_str sel numerik Excel, BUKAN
# desimal nyata) — dikanonikkan ke int-string supaya kuncinya SAMA dgn
# float 100383.0 / teks '100383' (desimal NYATA '100383.5' tak match).
_PAIR_NUM_STR_RE = re.compile(r"^\d+\.0+$")

# v3.23.15 — PERF (zero-logic): pola rapat-spasi PRECOMPILED module-level
# (dulu re.sub(r"\s+", ...) inline per panggilan — regex kompilasi ulang
# per-baris di .map; perilaku sub IDENTIK — kompilasi cache re hanya
# mempercepat, bukan mengubah hasil).
_WS_COLLAPSE_RE = re.compile(r"\s+")


def _pair_key_base(v) -> str:
    """Nilai mentah → basis kunci: NA/None → sentinel unik (grup NA tetap
    SATU grup, persis groupby dropna=False; '' tetap '' — grup berbeda);
    float utuh → string int; lainnya str(v).

    v3.16.0 — FIX (audit V3 E-1): STRING '100383.0' (rekap reader
    meng-stringify sel numerik Excel via astype(str)/safe_to_str)
    dulu menghasilkan kunci BERBEDA dari float 100383.0 (→ '100383')
    milik fn_4217 → SATU pasangan fisik TERBELAH jadi 2 grup pivot:
    saldo awal mendarat di satu grup, SO/BM di grup lain → 2.SALDO
    AKHIR / 3.DEVIASI salah utk KEDUA pecahan. Kini string-bentuk-
    float-utuh dikanonikkan ke int-string (idempoten utk '100383')."""
    if v is None:
        return _NA_KEY
    try:
        if pd.isna(v):
            return _NA_KEY
    except (TypeError, ValueError):
        pass
    if isinstance(v, (float, np.floating)):
        try:
            if v == int(v):
                return str(int(v))
        except (OverflowError, ValueError):
            pass
        return str(v)
    s = str(v)
    if isinstance(v, str) and _PAIR_NUM_STR_RE.match(s):
        return str(int(s.split(".")[0]))
    return s


def norm_nama_barang_key(v) -> str:
    """Nama Barang → kunci pasangan: upper + rapat spasi ganda (mirror
    _norm_name_lalu deviasi_view/nominal_common). Fungsi murni — dua
    ejaan yang sama-sama dinormalisasi tak pernah berhenti cocok."""
    return _WS_COLLAPSE_RE.sub(" ", _pair_key_base(v).strip().upper())


def norm_nama_resto_key(v) -> str:
    """NAMA RESTO → kunci pasangan: upper + strip + segmen setelah titik
    TERAKHIR (mirror _norm_resto_lalu / resto_from_cabang_po: '1041.BDGUKU'
    / 'B.1001.MLGPAR' / 'BDGUKU' → 'BDGUKU')."""
    s = _pair_key_base(v).strip().upper()
    if "." in s:
        s = s.split(".")[-1].strip()
    return s


def _norm_pair_key_series(series: pd.Series, norm_fn) -> pd.Series:
    """Vektor norm kunci pasangan — paritas PER-ELEMEN identik dgn norm_fn
    skalar (factorize C-level: normalisasi hanya nilai UNIK, kode baris
    dipetakan balik via fancy-index; baris NA → sentinel). Dipakai append1
    pada frame besar (source/final) supaya biaya O(nilai unik)."""
    codes, uniques = series.factorize()  # NA → kode -1 (tak ikut uniques)
    key_list = [norm_fn(u) for u in uniques.tolist()]
    key_list.append(_NA_KEY)  # indeks -1 → sentinel
    return pd.Series(np.asarray(key_list, dtype=object)[codes],
                     index=series.index, dtype=object)


def norm_nama_barang_key_series(series: pd.Series) -> pd.Series:
    """Vektor norm_nama_barang_key (lihat _norm_pair_key_series)."""
    return _norm_pair_key_series(series, norm_nama_barang_key)


def norm_nama_resto_key_series(series: pd.Series) -> pd.Series:
    """Vektor norm_nama_resto_key (lihat _norm_pair_key_series)."""
    return _norm_pair_key_series(series, norm_nama_resto_key)


def map_unique(series: pd.Series, fmt_fn) -> pd.Series:
    """v3.23.15 — PERF (zero-logic): unique-first twin ``series.map(fmt_fn)``.

    Hasil PER-ELEMEN IDENTIK .map(fmt_fn) (bukti: test_perf_parity.py §6):
    factorize C-level → fmt_fn hanya dijalankan utk nilai UNIK → baris
    diisi balik via fancy-index. Baris NA (kode -1) diformat PER-BARIS
    apa adanya (None vs NaN vs pd.NA bisa berbeda hasil fmt — jalur
    .map asli persis). fmt_fn WAJIB murni fungsi nilai (kelas formatter
    produksi — _fmt_num/_fmt_pct/_fmt_dev_lalu/fmt_rp_cell/_fmt_tgl_ui/
    _fmt_num_keepzero/lambda CEK/_filter_disp_value — semuanya murni &
    invariant-ekualitas: x == y ⇒ fmt(x) == fmt(y), karena semua
    meng-koersi float()/str() lebih dulu).

    dtype hasil: bool murni → bool (infer .map); lainnya object — mirror
    inferensi .map utk formatter string. Index & name dipertahankan
    (`.map` juga). Nilai tak-hashable → fallback .map (jarang).
    """
    try:
        codes, uniques = series.factorize()
    except TypeError:
        return series.map(fmt_fn)
    if len(series) == 0 or not len(uniques):
        return series.map(fmt_fn)          # kosong / semua-NA — jalur asli
    fmt_uniq = [fmt_fn(v) for v in uniques.tolist()]
    # v3.23.56 — formatter/parser yang mengembalikan TUPLE (parser sort
    # chrono '_tgl_chrono_key' → (0, -iv) bulan-lalu dulu) TIDAK boleh
    # meledak jadi array 2-D: np.asarray(list-of-tuples) membuat MATRIKS
    # (n, len_tuple) → arr[codes] gagal broadcast (ValueError) → sort
    # kolom 'Tanggal' Rekap IN (toolbar ⇅ & tombol urut popup ⧩) gagal
    # SENYAP di swallow-except model.sort. Isi ELEMEN-per-ELEMEN supaya
    # tuple tetap SATU objek skalar dalam array object — identik hasil
    # .map asli (kontrak docstring "twin .map"; skalar/bool tak berubah).
    arr = np.empty(len(fmt_uniq), dtype=object)
    arr[:] = fmt_uniq
    n = len(series)
    good = codes >= 0
    out_arr = np.empty(n, dtype=object)
    if good.all():
        out_arr[:] = arr[codes]
    else:
        out_arr[good] = arr[codes[good]]
        for i in np.nonzero(~good)[0]:
            out_arr[i] = fmt_fn(series.iloc[i])
    if len(fmt_uniq) and all(isinstance(v, (bool, np.bool_))
                             for v in fmt_uniq):
        return pd.Series(out_arr.astype(bool), index=series.index,
                         dtype=bool, name=series.name)
    return pd.Series(out_arr, index=series.index, dtype=object,
                     name=series.name)
