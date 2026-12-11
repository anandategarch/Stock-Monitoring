"""
fn_rekap_mentah.py — Baca folder Rekap Mentah (SO + BARANG MASUK) ke format long.

Mirror fnRekapMentah di M code: kolom hari di-unpivot menjadi (Attribute, Value).

Dua jalur baca:
1. Per-resto: file ber-sheet "REKAP MENTAH"; NAMA RESTO dari NAMA FILE (sebelum titik).
2. Fallback workbook gabungan (mis. .xlsb satu sheet semua resto): scan
   folder itu + folder induk/RootPath; sheet dikenali dari schema rekap
   mentah pada ≤6 baris pertama — wajib NAMA RESTO + JENIS + NAMA BARANG
   (SATUAN opsional) + ≥3 kolom hari ber-header '1'..'31' atau 'Sum of
   N'; NAMA RESTO dari KOLOM. Workbook cocok pertama dipakai; file lain
   diabaikan + disebut di log [INFO].

Aturan saat ini:
- mode "berjalan": hari 1..31; mode "lalu": hari 25..31 dinegasikan
  (Attribute negatif).
- Pemisah bulan via nama sheet (kedua langkah scan): mode berjalan SKIP
  sheet ber-nama "LALU"; mode lalu HANYA sheet "LALU".
- Filter JENIS case-insensitive (strip + upper kedua sisi) di kedua jalur.
- Kolom KATEGORI (bila ada, whitespace-tolerant) ikut dibawa di kedua jalur.
- Dua kolom ter-parse ke hari sama: satu agregat 'Sum of N' → dipakai; selain itu di-SUM.
- Output: NAMA RESTO, SOURCE DATA, JENIS, STATUS, NAMA BARANG, SATUAN
  (+ KATEGORI bila ada), Attribute, Value.

v3.23.32 — MODE FILE (fn_rekap_mentah_file): satu workbook Rekap Mentah
pilihan user (kartu Sumber Pengambilan Saldo SO tab ⚙️ Config) — baca
HANYA file itu (tanpa scan folder/induk), prioritas sheet 'REKAP
MENTAH', NAMA RESTO dari kolom, error jelas (tanpa fallback senyap).
Dipakai query_full_rekap_mentah_so saat config SaldoSOSourceMode ==
"file" (XOR — tidak pernah digabung folder).
"""
import os
import re

import pandas as pd

from .helpers import (
    _EXCEL_ENGINE,
    _list_excel_files,
    _list_sheet_names,
    _xlsb_engine,
    fn_buka_sheet,
    fn_combine_folder,
    promote_headers,
    safe_to_numeric,
    safe_to_str,
    stop_check,
)

# Kolom base schema rekap mentah (urutan output konsisten format lama)
_BASE_COLS = ["NAMA RESTO", "SOURCE DATA", "JENIS", "STATUS",
              "NAMA BARANG", "SATUAN"]

# Kolom WAJIB utk deteksi schema combined (v3.4: SATUAN jadi opsional —
# sheet 'SO BULAN LALU' user tidak punya kolom SATUAN)
_REQUIRED_COLS = ["NAMA RESTO", "JENIS", "NAMA BARANG"]


def _parse_day_header(h: str):
    """Header kolom hari → nomor hari (1..31), atau None.
    Menerima '1' / 1 / 1.0 (gabungan v3.3.1) maupun 'Sum of 25' (pivot
    Excel — sheet 'SO BULAN LALU' user, v3.4)."""
    s = str(h).strip().upper()
    if s.startswith("SUM OF "):
        s = s[len("SUM OF "):].strip()
    elif s.startswith("SUM OF"):
        s = s[len("SUM OF"):].strip()
    # FIX S-3 (audit 1-e): buang suffix MANGLING kolom duplikat — pandas
    # 2.x pd.read_excel menghasilkan '5.1' (gaya titik) sedangkan
    # _promote_at (jalur calamine) '5_1' (gaya garis bawah); tanpa ini
    # nama ter-mangle gaya '_1' TIDAK ter-parse jadi hari → kolom
    # duplikatnya hilang SENYAP dan resolusi duplikat hari (FIX 6f-03 di
    # _combined_to_long) tak pernah terpicu di jalur calamine.
    s = re.sub(r"[._]\d+$", "", s)
    if not s or s in ("NONE", "NAN"):
        return None
    try:
        d = int(float(s))
    except (TypeError, ValueError):
        return None
    return d if 1 <= d <= 31 else None


_INDONESIAN_MONTHS = {
    "JANUARI": 1, "JAN": 1, "FEBRUARI": 2, "FEB": 2,
    "MARET": 3, "MAR": 3, "APRIL": 4, "APR": 4,
    "MEI": 5, "JUNI": 6, "JUN": 6, "JULI": 7, "JUL": 7,
    "AGUSTUS": 8, "AGU": 8, "AGT": 8, "AUG": 8,
    "SEPTEMBER": 9, "SEPT": 9, "SEP": 9,
    "OKTOBER": 10, "OKT": 10, "OCT": 10,
    "NOVEMBER": 11, "NOV": 11,
    "DESEMBER": 12, "DES": 12, "DEC": 12,
}


def _rekap_period_from_filename(file_path: str) -> tuple[int, int] | None:
    """Ambil periode dari nama file jika ditulis eksplisit.

    Mendukung nama bulan Indonesia/Inggris + tahun (mis. '01-07 DESEMBER
    2026') dan format numerik YYYY-MM / MM-YYYY. Nama tanpa periode tidak
    ditebak.
    """
    name = os.path.splitext(os.path.basename(str(file_path)))[0].upper()
    month_names = "|".join(
        re.escape(m) for m in sorted(_INDONESIAN_MONTHS, key=len, reverse=True)
    )
    found: set[tuple[int, int]] = set()
    for match in re.finditer(
        rf"(?<![A-Z])({month_names})(?![A-Z])[^A-Z0-9]*(20\d{{2}})(?!\d)",
        name,
    ):
        found.add((int(match.group(2)), _INDONESIAN_MONTHS[match.group(1)]))
    for match in re.finditer(
        rf"(?<!\d)(20\d{{2}})[^A-Z0-9]*({month_names})(?![A-Z])",
        name,
    ):
        found.add((int(match.group(1)), _INDONESIAN_MONTHS[match.group(2)]))
    for match in re.finditer(
        r"(?<!\d)(20\d{2})[._/-](0?[1-9]|1[0-2])(?!\d)",
        name,
    ):
        found.add((int(match.group(1)), int(match.group(2))))
    # audit: dukung MM-YYYY (mis. 'rekap 10-2026.xlsx') — mirror pola
    # _period_key_4109 (fn_4109: '10-2026'): bulan 1-2 digit di depan
    # separator, tahun 4 digit di belakang; bulan di-validasi 1..12.
    for match in re.finditer(
        r"(?<!\d)(\d{1,2})[\s\-/.](20\d{2})(?!\d)",
        name,
    ):
        if 1 <= int(match.group(1)) <= 12:
            found.add((int(match.group(2)), int(match.group(1))))
    if len(found) > 1:
        labels = ", ".join(f"{y:04d}-{m:02d}" for y, m in sorted(found))
        raise RuntimeError(
            f"Nama file Rekap Mentah memuat lebih dari satu periode "
            f"({labels}): {os.path.basename(file_path)}. "
            "Gunakan nama file dengan satu periode yang jelas."
        )
    return next(iter(found)) if found else None


def _validate_rekap_file_period(
    file_path: str, expected_period: tuple[int, int] | None
) -> None:
    """Cocokkan periode eksplisit nama file dengan periode transaksi IN.

    Jika nama file atau periode IN tidak dapat dikenali, lanjut dengan
    peringatan jujur; jangan menebak periode dari jam sistem.
    """
    file_period = _rekap_period_from_filename(file_path)
    if expected_period is None:
        print(
            "  [WARNING] fn_rekap_mentah_file: periode IN tidak dapat "
            "ditentukan; kecocokan bulan/tahun file tidak bisa diverifikasi."
        )
        return
    try:
        expected = (int(expected_period[0]), int(expected_period[1]))
        if not (1 <= expected[1] <= 12):
            raise ValueError
    except (TypeError, ValueError, IndexError):
        print(
            "  [WARNING] fn_rekap_mentah_file: periode IN tidak valid; "
            "kecocokan bulan/tahun file tidak bisa diverifikasi."
        )
        return
    if file_period is None:
        print(
            f"  [WARNING] fn_rekap_mentah_file: nama file "
            f"{os.path.basename(file_path)!r} tidak memuat bulan/tahun "
            f"yang dikenali; periode data IN {expected[0]:04d}-{expected[1]:02d} "
            "tidak dapat dicocokkan otomatis."
        )
        return
    if file_period != expected:
        raise RuntimeError(
            "Periode Rekap Mentah tidak cocok dengan periode transaksi IN. "
            f"Nama file menunjukkan {file_period[0]:04d}-{file_period[1]:02d}, "
            f"sedangkan data IN menunjukkan {expected[0]:04d}-{expected[1]:02d}. "
            "Pilih file Rekap Mentah untuk bulan yang sama sebelum menjalankan "
            "pipeline."
        )
    print(
        f"  [INFO] fn_rekap_mentah_file: periode file terverifikasi "
        f"{file_period[0]:04d}-{file_period[1]:02d} (sesuai periode IN)."
    )


def _detect_rekap_header(peek: pd.DataFrame):
    """Deteksi baris header ber-schema rekap-mentah dalam peek (raw,
    header=None, ≤6 baris pertama). Format combined: kolom NAMA RESTO +
    JENIS + NAMA BARANG (+ SATUAN opsional) + ≥3 kolom hari (header 1..31
    atau 'Sum of N' — v3.4).
    Return (header_row_idx, {posisi_kolom: nomor_hari}) atau None.

    Diverifikasi terhadap workbook gabungan user (16 sheet): hanya sheet
    '1  DEVIASI WEEKLY' (berjalan) dan 'SO BULAN LALU' (lalu) yang lolos —
    sheet lain (SO BULAN INI, DEVIASI GR, Barang Masuk/Keluar, 29 Rekap,
    Follow UP, dll) tertolak karena tidak punya JENIS / NAMA RESTO persis /
    kolom hari.
    """
    if peek is None or peek.empty:
        return None
    for hr in range(min(6, len(peek))):
        headers = [str(h).strip() if h is not None else "" for h in peek.iloc[hr].tolist()]
        up = [h.upper() for h in headers]
        # v3.4: SATUAN opsional — wajib NAMA RESTO + JENIS + NAMA BARANG
        if any(rc not in up for rc in _REQUIRED_COLS):
            continue
        day_pos = {}
        for i, h in enumerate(up):
            if h in ("", "NONE", "NAN"):
                continue
            d = _parse_day_header(h)
            if d is not None:
                day_pos[i] = d
        if len(day_pos) >= 3:
            return hr, day_pos
    return None


def _combined_to_long(df: pd.DataFrame, mode: str,
                      jenis_filter: list[str] | None) -> pd.DataFrame | None:
    """Ubah sheet combined (header sudah promote) → format long rekap
    mentah (schema output identik alur per-resto lama)."""
    if df is None or df.empty:
        return None
    headers = [str(c).strip() if c is not None else "" for c in df.columns]
    up = [h.upper() for h in headers]

    def _first(name: str) -> int | None:
        return up.index(name) if name in up else None

    # kolom hari: cari ulang dari header aktual (posisi = posisi peek)
    # v3.4: header 'Sum of N' juga diterima (sheet SO BULAN LALU)
    days = {}
    for i, h in enumerate(up):
        if h in ("", "NONE", "NAN"):
            continue
        d = _parse_day_header(h)
        if d is not None:
            days[i] = d
    # mode "lalu" (mirror M): hanya hari 25..31, dinegasikan
    if mode != "berjalan":
        days = {i: d for i, d in days.items() if 25 <= d <= 31}
    if not days:
        return None

    # base columns — posisi (dari kolom, bukan nama file)
    sel = pd.DataFrame(index=df.index)
    for name in _BASE_COLS:
        pos = _first(name)
        if pos is not None:
            col = df.iloc[:, pos]
        else:
            col = pd.Series(None, index=df.index, dtype=object)
        # strip spasi tepi — SATUAN 'GR ' → 'GR' (57 nilai di data user punya
        # trailing space; tanpa strip, baris GR bocor ke tab Deviasi PCS)
        stripped = col.astype(str).str.strip()
        sel[name] = stripped.where(col.notna(), other=None)

    # v3.9.49 — kolom KATEGORI rekap mentah dibawa BILA ADA di sheet
    # (nilai dipakai append1 sebagai sumber kategori PRIORITAS atas
    # master '21. DBS Kategori'; schema lama tanpa kolom ini tetap
    # didukung — output tak berkolom KATEGORI).
    _kat_pos = _first("KATEGORI")
    if _kat_pos is not None:
        _kcol = df.iloc[:, _kat_pos]
        sel["KATEGORI"] = (_kcol.astype(str).str.strip()
                           .where(_kcol.notna(), other=None))

    # kolom hari → numeric
    # FIX 6f-03 (audit 6-f): dua posisi bisa parse ke HARI SAMA (mis.
    # '5' + 'Sum of 5' pada sheet pivot, atau duplikat kolom '5'/'5.1'
    # hasil mangling pd.read_excel) — assignment lama MENIMPA senyap
    # (nilai kolom pertama hilang tanpa jejak; kolom TERAKHIR menang).
    # Resolve eksplisit + log:
    # - tepat SATU kolom agregat pivot ('Sum of N') di antara duplikat
    #   → PAKAI agregat — blok 'Sum of N' adalah kolom rekap resmi
    #   (workbook real 'SO BULAN LALU': 'Sum of 1'.. = nilai SO, kolom
    #   plain '01'/'02'/'03' di ujung = kolom bantu avg dgn nilai
    #   BERBEDA — menjumlah keduanya = kacau);
    # - sisanya (2+ plain / 2+ agregat) → SUM (min_count=1: semua-NaN
    #   tetap NaN → terbuang dropna bawah, kehadiran data terjaga).
    _pos_by_day: dict = {}
    for _pos, _d in days.items():
        _pos_by_day.setdefault(_d, []).append(_pos)
    _dup_days = {_d for _d, _ps in _pos_by_day.items() if len(_ps) > 1}
    _done_dup: set = set()
    for pos, d in days.items():
        if d not in _dup_days:
            sel[str(d)] = safe_to_numeric(df.iloc[:, pos])
            continue
        if d in _done_dup:
            continue                 # sudah di-resolve di iterasi pertama
        _done_dup.add(d)
        _ps = _pos_by_day[d]
        _aggs = [p for p in _ps if up[p].startswith("SUM OF")]
        if len(_aggs) == 1:
            _use = _aggs[0]
            sel[str(d)] = safe_to_numeric(df.iloc[:, _use])
            _skip = [up[p] for p in _ps if p != _use]
            print(f"  [WARNING] fn_rekap_mentah: hari {d} punya {len(_ps)} "
                  f"kolom ({', '.join(up[p] for p in _ps)}) — memakai "
                  f"agregat '{up[_use]}' (dilewati: {', '.join(_skip)})")
        else:
            _vals = df.iloc[:, _ps].apply(safe_to_numeric)
            sel[str(d)] = _vals.sum(axis=1, min_count=1)
            print(f"  [WARNING] fn_rekap_mentah: hari {d} punya {len(_ps)} "
                  f"kolom ({', '.join(up[p] for p in _ps)}) — dijumlahkan "
                  "(SUM semua kolom)")

    # filter JENIS (case-insensitive — mirror jenis_filter alur lama)
    if jenis_filter is not None:
        jf = {str(j).strip().upper() for j in jenis_filter}
        jj = sel["JENIS"].fillna("").astype(str).str.strip().str.upper()
        sel = sel[jj.isin(jf)]
        if sel.empty:
            return None

    # unpivot hari → (Attribute, Value)
    # v3.9.49 — KATEGORI (bila ada) ikut sebagai id_vars supaya tiap
    # baris long membawa kategori rekap barangnya.
    _idv = [c for c in _BASE_COLS if c in sel.columns]
    if "KATEGORI" in sel.columns:
        _idv.append("KATEGORI")
    day_names = [str(d) for d in sorted(set(days.values()))]
    melted = sel.melt(
        id_vars=_idv,
        value_vars=day_names,
        var_name="Attribute",
        value_name="Value"
    )
    melted["Attribute"] = safe_to_numeric(melted["Attribute"]).astype("Int64")
    if mode != "berjalan":
        melted["Attribute"] = (-melted["Attribute"]).astype("Int64")
    melted["Value"] = safe_to_numeric(melted["Value"])
    melted = melted.dropna(subset=["Value"]).reset_index(drop=True)

    out_cols = ([c for c in _BASE_COLS if c in melted.columns]
                + (["KATEGORI"] if "KATEGORI" in melted.columns else [])
                + ["Attribute", "Value"])
    return melted[out_cols]


def _promote_at(df: pd.DataFrame, hr: int) -> pd.DataFrame:
    """Baris hr jadi header (duplikat diberi suffix _1/_2, None → ColumnN).

    v3.7 ENGINE TURBO: dipakai jalur single-parse (calamine) — sheet
    dibaca SEKALI (header=None), deteksi header + promote dilakukan di
    memori. Ekuivalen pd.read_excel(header=hr) untuk kebutuhan
    _combined_to_long (pencarian kolom posisional via nama pertama)."""
    headers = df.iloc[hr].tolist()
    body = df.iloc[hr + 1:].reset_index(drop=True)
    new_cols, seen = [], {}
    for i, h in enumerate(headers):
        if h is None or (isinstance(h, float) and pd.isna(h)):
            h = f"Column{i + 1}"
        h = str(h)
        if h in seen:
            seen[h] += 1
            h = f"{h}_{seen[h]}"
        else:
            seen[h] = 0
        new_cols.append(h)
    body.columns = new_cols
    return body


def _read_combined_file(file_path: str, mode: str,
                        jenis_filter: list[str] | None,
                        sheet_filter=None, stop_event=None) -> pd.DataFrame | None:
    """Cari sheet rekap-mentah (combined) dalam satu file; baca → long.

    sheet_filter(sn) → bool: filter nama sheet (dipakai pemisah bulan
    berjalan vs bulan lalu saat scan folder induk/RootPath — v3.4).

    stop_event: v3.9.72 — checkpoint ⏹ di kepala loop sheet (di luar try
    supaya PipelineStopped tidak tertelan jalur skip-sheet — audit 1-d).

    v3.7 ENGINE TURBO: dgn engine calamine, sheet dibaca SEKALI penuh
    (peek nrows=8 di calamine mem-parse seluruh sheet juga — 0,17s vs
    full 0,25s — jadi peek+full = 2× parse sia-sia). Deteksi header
    dilakukan pada 6 baris pertama frame yang SUDAH terbaca, lalu
    header di-promote di memori (_promote_at). Jalur openpyxl tetap
    peek-dulu (peek-8 baris murah di openpyxl read-only)."""
    if file_path.lower().endswith(".xlsb") and _xlsb_engine() is None:
        print(f"  [fn_rekap_mentah] SKIP {os.path.basename(file_path)}: file .xlsb "
              "butuh package pyxlsb/python-calamine (pip install pyxlsb)")
        return None
    if file_path.lower().endswith(".xlsb"):
        engine = _xlsb_engine()          # calamine > pyxlsb
    else:
        engine = _EXCEL_ENGINE           # calamine bila ada, else default
    engine_kwargs = {"engine": engine} if engine else {}
    single_parse = engine == "calamine"
    for sn in _list_sheet_names(file_path):
        # v3.9.72 — checkpoint ⏹ ANTAR sheet (stop ≠ skip-sheet; workbook
        # gabungan bisa puluhan sheet, tiap baca bisa detik-an)
        stop_check(stop_event,
                   f"baca rekap mentah {os.path.basename(file_path)!r}:{sn}")
        if sheet_filter is not None and not sheet_filter(sn):
            continue
        raw = None
        try:
            if single_parse:
                # v3.9.37 — rutekan lewat fn_buka_sheet (cache bacaan file
                # sumber: Refresh Terpilih tak membaca ulang workbook
                # gabungan yang tak berubah; engine + kwargs identik).
                raw = fn_buka_sheet(file_path, sn, raw=True)
                peek = raw.iloc[:8]
            else:
                peek = pd.read_excel(file_path, sheet_name=sn, header=None,
                                     nrows=8, dtype=object, **engine_kwargs)
        except Exception as e:
            # v3.16.0 — FIX (audit V3 E-6): peek-gagal dulu DILEWATI SENYAP
            # (file korup/terkunci lenyap tanpa jejak di fallback scan)
            # — kini log dulu (pola sheet-read failure di bawah).
            print(f"  [INFO] fn_rekap_mentah: peek sheet '{sn}' "
                  f"{os.path.basename(file_path)} gagal: {e!r}")
            continue
        det = _detect_rekap_header(peek)
        if det is None:
            continue
        hr, _day_pos = det
        try:
            if single_parse and raw is not None:
                df = _promote_at(raw, hr)
                raw = None               # bebaskan memori
            else:
                # v3.9.37 — jalur openpyxl (tanpa calamine) ikut lewat
                # fn_buka_sheet = ter-cache (header=hr, dtype=object,
                # engine sama — pemetaan argumen identik pd.read_excel).
                df = fn_buka_sheet(file_path, sn, header_row=hr)
        except Exception as e:
            print(f"  [fn_rekap_mentah] Gagal baca sheet '{sn}' "
                  f"{os.path.basename(file_path)}: {e}")
            continue
        out = _combined_to_long(df, mode, jenis_filter)
        if out is not None and not out.empty:
            print(f"  [fn_rekap_mentah] Combined workbook: {os.path.basename(file_path)} "
                  f"» sheet '{sn}' (header baris {hr + 1}) → {len(out)} baris "
                  f"(NAMA RESTO dari kolom)")
            return out
    return None


def _log_sisa_workbook(sisa_files: list) -> None:
    """v3.9.42 — AUDIT FIX (61-a, F6): sebut file Excel LAIN di folder
    yang sama yang TIDAK pernah dibaca (scan berhenti di workbook
    gabungan pertama yang cocok — first-match-wins). Dulu diabaikan
    SENYAP: duplikat workbook / export ganda di folder tidak kelihatan
    (data tidak dijumlah — hanya workbook pertama yang dipakai — tapi
    user tidak tahu workbook mana yang menang)."""
    if sisa_files:
        nama = ", ".join(os.path.basename(x) for x in sisa_files)
        print(f"  [INFO] fn_rekap_mentah: {len(sisa_files)} file lain di "
              f"folder sama diabaikan (first-match-wins): {nama}")


def _read_combined_rekap(folder_path: str, mode: str,
                         jenis_filter: list[str] | None,
                         stop_event=None) -> pd.DataFrame | None:
    """Fallback: cari workbook gabungan ber-schema rekap mentah.

    Urutan scan (v3.4):
    1. folder itu sendiri — file gabungan diletakkan langsung di folder
       RekapBerjalan/RekapLalu.
    2. folder induk / RootPath — file gabungan user sering disimpan di
       RootPath.

    stop_event: v3.9.72 — checkpoint ⏹ di kepala loop file kedua langkah
    (audit 1-d; cek di luar try/except per-file).

    v3.9.42 — AUDIT FIX (61-a, F5): pemisah bulan via NAMA SHEET kini
    berlaku utk KEDUA langkah (dulu hanya langkah-2): workbook gabungan
    yang kebetulan berada DI DALAM folder RekapBerjalan/RekapLalu juga
    difilter — mode 'berjalan' tidak lagi bisa menelan sheet 'SO BULAN
    LALU' (data bulan tercampur senyap):
    - mode "berjalan": SKIP sheet ber-nama "LALU"
    - mode "lalu"    : HANYA sheet ber-nama "LALU"
    """
    # v3.9.42 — filter dibangun SEKALI, dipakai langkah-1 DAN langkah-2
    if mode == "berjalan":
        sheet_filter = lambda sn: "LALU" not in sn.upper()
    else:
        sheet_filter = lambda sn: "LALU" in sn.upper()

    # 1. folder itu sendiri (v3.9.42 — kini ikut filter nama sheet)
    files_here = _list_excel_files(folder_path)
    for i, f in enumerate(files_here):
        # v3.9.72 — checkpoint ⏹ ANTAR file scan (baca workbook bisa lama)
        stop_check(stop_event, f"scan rekap gabungan {os.path.basename(f)!r}")
        out = _read_combined_file(f, mode, jenis_filter,
                                  sheet_filter=sheet_filter,
                                  stop_event=stop_event)
        if out is not None:
            _log_sisa_workbook(files_here[i + 1:])
            return out
    # 2. folder induk / RootPath (dengan filter nama sheet)
    parent = os.path.dirname(os.path.abspath(folder_path))
    if parent and os.path.isdir(parent) \
            and os.path.abspath(parent) != os.path.abspath(folder_path):
        files_parent = _list_excel_files(parent)
        for i, f in enumerate(files_parent):
            # v3.9.72 — checkpoint ⏹ ANTAR file scan (RootPath bisa banyak file)
            stop_check(stop_event,
                       f"scan rekap gabungan (induk) {os.path.basename(f)!r}")
            out = _read_combined_file(f, mode, jenis_filter,
                                      sheet_filter=sheet_filter,
                                      stop_event=stop_event)
            if out is not None:
                _log_sisa_workbook(files_parent[i + 1:])
                return out
    print(f"  [fn_rekap_mentah] WARNING: tidak ada file per-resto 'REKAP MENTAH' "
          f"dan tidak ada sheet gabungan rekap-mentah di: {folder_path}")
    return None


def fn_rekap_mentah(folder_path: str, mode: str, jenis_filter: list[str] | None = None,
                    stop_event=None) -> pd.DataFrame:
    """
    Mirror M: fnRekapMentah(folderPath, mode, optional jenisFilter).

    mode: "berjalan" (tanggal 1..31) atau "lalu" (tanggal 25..31, dinegasikan).
    jenis_filter: list JENIS yang di-keep. None = no filter.

    stop_event: v3.9.72 — threading.Event opsional; diteruskan ke
    fn_combine_folder (loop file per-resto) + fallback scan workbook
    gabungan (loop file & sheet) — checkpoint ⏹ audit 1-d. Default None
    = perilaku lama.

    Output columns: NAMA RESTO, SOURCE DATA, JENIS, STATUS, NAMA BARANG, SATUAN, Attribute, Value
    """
    # === STEP 1: fnCombineFolder(folderPath, "REKAP MENTAH") dengan doPromote=null ===
    # raw=True: baca tanpa header, add_name_col=True: tambah kolom "Name" (file name)
    expand = fn_combine_folder(folder_path, "REKAP MENTAH", raw=True,
                               add_name_col=True, stop_event=stop_event)
    if expand.empty:
        # v3.3.1 FALLBACK: sumber gabungan (.xlsb / sheet apa pun ber-schema
        # rekap mentah, NAMA RESTO dari kolom) — fix "Saldo SO kosong semua"
        combined = _read_combined_rekap(folder_path, mode, jenis_filter,
                                        stop_event=stop_event)
        if combined is not None:
            return combined
        return pd.DataFrame(columns=_BASE_COLS + ["Attribute", "Value"])

    # === STEP 2: prom = Table.PromoteHeaders(expand, [PromoteAllScalars = true]) ===
    # Row 0 (file1's header row) → column names
    # Name column → renamed to file1's name (e.g., "MLGPAR.xlsx")
    prom = promote_headers(expand)

    # === STEP 3: firstColumn = Table.ColumnNames(prom){0} ===
    # firstColumn = file1's name (e.g., "MLGPAR.xlsx")
    first_column = prom.columns[0]

    # === STEP 4: ren = Table.RenameColumns(prom, {{firstColumn, "NAMA RESTO"}}) ===
    ren = prom.rename(columns={first_column: "NAMA RESTO"})

    # === STEP 4b: Handle duplicate "NAMA RESTO" columns ===
    # After rename, there may be TWO "NAMA RESTO" columns:
    #   1. Former Name column (file names) at position 0 — this is the one we want
    #   2. Sheet's original "NAMA RESTO" column (from PromoteHeaders) at position 1
    # M's Table.SelectColumns keeps the FIRST occurrence.
    # In pandas, we select by POSITION (not name) to keep only the first.
    cols = ren.columns.tolist()
    keep_positions = []
    seen_nama_resto = False
    for i, c in enumerate(cols):
        if c == "NAMA RESTO":
            if not seen_nama_resto:
                seen_nama_resto = True
                keep_positions.append(i)
            # else: skip duplicate (position 1+)
        else:
            keep_positions.append(i)
    ren = ren.iloc[:, keep_positions]

    # === STEP 5: clean = NAMA RESTO → Text.BeforeDelimiter(_, ".") ===
    # NAMA RESTO column berisi file names (e.g., "MLGPAR.xlsx", "BDGUKU.xlsx")
    # Text.BeforeDelimiter(_, ".") → "MLGPAR", "BDGUKU"
    # Vectorized: .str.split(".").str[0]
    nama_resto_series = ren["NAMA RESTO"]
    if isinstance(nama_resto_series, pd.DataFrame):
        # Still a DataFrame if duplicate wasn't resolved — take first column
        nama_resto_series = nama_resto_series.iloc[:, 0]
    ren["NAMA RESTO"] = nama_resto_series.astype(str).str.split(".").str[0]

    # === STEP 5b (v3.16.0 — FIX audit V3 E-2/E-3): KANONIKALISASI nama
    # kolom TOLERAN sebelum seleksi eksak STEP 7 ===
    # Header ber-spasi-tepi ('JENIS ', ' 5') / bentuk-float ('1.0' — sel
    # numerik Excel) / 'KATEGORI ' ganda dulu DIBUANG SENYAP oleh seleksi
    # eksak (data resto itu lenyap tanpa jejak) — atau lebih burus:
    # 'JENIS ' membuat kolom JENIS tak terpilih → KeyError 'JENIS' di
    # STEP 8 yang MEMBUNUH SELURUH pipeline. Mirror _parse_day_header
    # jalur combined + fix KATEGORI ' ' v3.9.50 — jalur per-resto kini
    # setara toleransinya dgn jalur combined.
    _canon_map: dict = {}     # actual → canonical (kolom yang di-keep)
    _canon_taken: dict = {}   # canonical → actual terpilih
    for _c in list(ren.columns):
        _cu = str(_c).strip().upper()
        if _cu in ("NAMA RESTO", "SOURCE DATA", "JENIS", "STATUS",
                   "NAMA BARANG", "SATUAN", "KATEGORI"):
            _canon = _cu
        else:
            _d = _parse_day_header(_c)
            _canon = str(_d) if _d is not None else None
        if _canon is None:
            continue
        _taken = _canon_taken.get(_canon)
        if _taken is None:
            _canon_taken[_canon] = _c
            _canon_map[_c] = _canon
        elif (_cu == _canon
              and str(_taken).strip().upper() != _canon):
            # kandidat BARU persis-kanonik menggantikan varian drift
            # ('JENIS' menang atas 'JENIS ' — semantik exact-match lama
            # utk kasus ganda dipertahankan).
            del _canon_map[_taken]
            _canon_taken[_canon] = _c
            _canon_map[_c] = _canon
        else:
            # v3.16.0 E-3: duplikat kanonik ('KATEGORI' + 'KATEGORI ')
            # dulu menghasilkan DUA kolom ber-label sama pasca-rename →
            # DataFrame-where-Series-expected di safe_to_str/melt; kini
            # varian tambahan DIBUANG + log.
            print(f"  [WARNING] fn_rekap_mentah: kolom duplikat "
                  f"{_canon!r} ({_taken!r} vs {_c!r}) — memakai {_taken!r}")
    ren = ren[list(_canon_map)].rename(columns=_canon_map)

    # === STEP 6: base columns + days ===
    base = ["NAMA RESTO", "SOURCE DATA", "JENIS", "STATUS", "NAMA BARANG", "SATUAN"]
    # v3.9.49 — kolom KATEGORI rekap mentah dibawa BILA ADA di sheet
    # per-resto (schema lama tanpa kolom ini tetap didukung; mirror
    # jalur combined _combined_to_long).
    # v3.9.50 — [audit 3-b] deteksi kini WHITESPACE-TOLERANT (strip —
    # parity jalur combined yang menormalisasi header; sheet per-resto
    # legacy 'KATEGORI ' trailing-space tak lagi dibuang senyap →
    # barangnya tetap dapat kategori rekap).
    _kat_src = next((c for c in ren.columns
                     if str(c).strip().upper() == "KATEGORI"), None)
    if _kat_src is not None:
        if _kat_src != "KATEGORI":
            ren = ren.rename(columns={_kat_src: "KATEGORI"})
        base = base + ["KATEGORI"]
    if mode == "berjalan":
        days = [str(d) for d in range(1, 32)]
    else:  # "lalu"
        days = [str(d) for d in range(25, 32)]

    # === STEP 7: sel = Table.SelectColumns(clean, base & days) ===
    all_cols = base + days
    available = [c for c in all_cols if c in ren.columns]
    sel = ren[available].copy()

    # === STEP 8: fil = filter JENIS (if jenisFilter given) ===
    if jenis_filter is not None:
        if "JENIS" not in sel.columns:
            # v3.16.0 — FIX (audit V3 E-2): dulu KeyError 'JENIS' tak
            # terkunci menggalatkan SELURUH pipeline dari folder ini;
            # kini degrade JUJUR — filter dilewati + WARNING (kolom
            # memang tak ada di sheet user).
            print("  [WARNING] fn_rekap_mentah: sheet per-resto tanpa "
                  "kolom JENIS — jenis_filter dilewati utk folder ini")
            # v3.23.5 — AUDIT FIX 1-a#5 (deep audit): tanpa filter JENIS,
            # baris HEADER file ke-2+ (promote_headers hanya memakai
            # header file pertama — header file lain tetap jadi BARIS
            # DATA) lolos sbg data phantom (NAMA BARANG='NAMA BARANG',
            # hari ter-parse sbg qty). Buang baris yang kolom NAMA
            # BARANG-nya = literal header (case/whitespace-insensitive).
            if "NAMA BARANG" in sel.columns:
                _nb_hdr = (sel["NAMA BARANG"].fillna("")
                           .astype(str).str.strip().str.upper())
                _phantom = _nb_hdr == "NAMA BARANG"
                if bool(_phantom.any()):
                    _n_ph = int(_phantom.sum())
                    sel = sel[~_phantom].copy()
                    print(f"  [WARNING] fn_rekap_mentah: {_n_ph} baris "
                          "header-file (phantom) dibuang (header file "
                          "ke-2+ tanpa kolom JENIS)")
        else:
            # v3.9.42 — AUDIT FIX (61-a, F6): normalisasi KEDUA sisi
            # (fillna→strip→upper — mirror _combined_to_long jalur
            # combined) — dulu exact-case: JENIS 'so' / 'So ' di file
            # user tertolak SENYAP, baris hilang tergantung kapitalisasi
            # file.
            jf = {str(j).strip().upper() for j in jenis_filter}
            jj = (sel["JENIS"].fillna("").astype(str).str.strip()
                  .str.upper())
            sel = sel[jj.isin(jf)].copy()

    # === STEP 9: Type cast: base → text, days → number ===
    # Vectorized text conversion
    for col in base:
        if col in sel.columns:
            sel[col] = safe_to_str(sel[col])
    for col in days:
        if col in sel.columns:
            sel[col] = safe_to_numeric(sel[col])

    # === STEP 10: up = Table.Unpivot(typed, days, "Attribute", "Value") ===
    available_days = [d for d in days if d in sel.columns]
    if not available_days:
        return pd.DataFrame(columns=base + ["Attribute", "Value"])

    up = sel.melt(
        id_vars=[c for c in base if c in sel.columns],
        value_vars=available_days,
        var_name="Attribute",
        value_name="Value"
    )

    # === STEP 11: final type conversion ===
    # berjalan → Attribute as Int64; lalu → Attribute = -Number.From(Attribute)
    up["Attribute"] = safe_to_numeric(up["Attribute"])
    if mode == "berjalan":
        up["Attribute"] = up["Attribute"].astype("Int64")
    else:
        up["Attribute"] = (-up["Attribute"]).astype("Int64")

    # Value → numeric
    up["Value"] = safe_to_numeric(up["Value"])

    # Drop rows where Value is null (M's Table.Unpivot doesn't create rows for nulls)
    up = up.dropna(subset=["Value"]).reset_index(drop=True)

    return up


# =============================================================================
# v3.23.32 — MODE FILE: satu workbook Rekap Mentah pilihan user
# =============================================================================

def fn_rekap_mentah_file(file_path: str, mode: str = "berjalan",
                         jenis_filter: list[str] | None = None,
                         stop_event=None,
                         expected_period: tuple[int, int] | None = None
                         ) -> pd.DataFrame:
    """v3.23.32 — Baca SATU workbook Rekap Mentah pilihan user (mode
    'File Rekap Mentah' kartu Sumber Pengambilan Saldo SO tab ⚙️ Config).

    Perbedaan vs fn_rekap_mentah (folder):
    - HANYA file ini yang dibaca — TIDAK scan folder, TIDAK scan folder
      induk/RootPath, TIDAK digabung dengan folder RekapBerjalan
      (XOR: satu pipeline memakai folder ATAU file, tidak pernah
      keduanya).
    - Prioritas sheet: 'REKAP MENTAH' (case-insensitive, strip) dulu,
      lalu sheet lain yang cocok schema rekap mentah (deteksi header
      yang sama dengan jalur combined — wajib NAMA RESTO + JENIS +
      NAMA BARANG + ≥3 kolom hari 1..31/'Sum of N'). Sheet fallback
      difilter nama LALU persis jalur folder (v3.23.33): mode
      "berjalan" SKIP sheet ber-nama "LALU", mode "lalu" HANYA sheet
      "LALU" — data bulan lalu tidak pernah masuk Saldo SO berjalan
      senyap.
    - NAMA RESTO dari KOLOM workbook (bukan nama file/sheet) — struktur
      workbook user: 41 kolom (KATEGORI · SOURCE DATA · JENIS · STATUS
      · NAMA BARANG · KETERANGAN · PENYEBAB TERJADINYA WASTE · SATUAN ·
      1..31 · NAMA RESTO · PIC) — posisi kolom bebas (pencarian
      berdasar NAMA).
    - Filter JENIS + unpivot hari 1..31 + konversi numerik + negasi
      hari utk mode "lalu" = SEMANTIK IDENTIK _combined_to_long (output
      kolom sama: NAMA RESTO, SOURCE DATA, JENIS, STATUS, NAMA BARANG,
      SATUAN (+ KATEGORI bila ada), Attribute, Value).
    - stop_event diteruskan (checkpoint ⏹ antar sheet — audit 1-d).
    - expected_period (opsional): (tahun, bulan) dari transaksi IN;
      nama file dengan periode eksplisit yang berbeda akan ditolak.
      Nama file tanpa periode yang dikenali tetap diterima dengan WARNING.

    ERROR JELAS (RuntimeError pesan Indonesia — TANPA fallback senyap
    ke folder; app.py on_error menampilkan dialog ramah):
    - path kosong / file tidak ada / tak terbaca
    - .xlsb tanpa engine (pyxlsb/python-calamine)
    - tidak ada sheet yang cocok schema rekap mentah
    """
    file_path = str(file_path or "").strip().strip('"').strip("'")
    if not file_path:
        raise RuntimeError(
            "Mode 'File Rekap Mentah' aktif tetapi path file belum "
            "diisi — pilih file di tab ⚙️ Config (kartu Sumber "
            "Pengambilan Saldo SO) atau kembalikan ke mode Folder. "
            "TIDAK ada fallback otomatis ke folder (sumber sengaja "
            "eksklusif).")
    if not os.path.isfile(file_path):
        raise RuntimeError(
            f"File Rekap Mentah tidak ditemukan: {file_path}\n"
            "Cek path di tab ⚙️ Config (kartu Sumber Pengambilan Saldo "
            "SO) — file mungkin dipindah/diubah nama. TIDAK ada "
            "fallback otomatis ke folder (sumber sengaja eksklusif).")
    _ext = os.path.splitext(file_path)[1].lower()
    if _ext not in (".xlsx", ".xls", ".xlsm", ".xlsb"):
        raise RuntimeError(
            f"File Rekap Mentah bukan workbook Excel: {file_path}\n"
            "Yang didukung: .xlsx / .xls / .xlsm / .xlsb.")
    if _ext == ".xlsb" and _xlsb_engine() is None:
        raise RuntimeError(
            f"File .xlsb butuh package pyxlsb atau python-calamine "
            f"terpasang: {file_path}\n"
            "Instal salah satu (pip install python-calamine) lalu "
            "jalankan ulang pipeline.")

    # Cocokkan periode eksplisit nama file dengan periode transaksi IN.
    _validate_rekap_file_period(file_path, expected_period)

    sheets = _list_sheet_names(file_path)
    if not sheets:
        raise RuntimeError(
            f"Workbook Rekap Mentah tidak punya sheet yang bisa dibaca "
            f"(rusak/terkunci?): {file_path}")

    if _ext == ".xlsb":
        engine = _xlsb_engine()
    else:
        engine = _EXCEL_ENGINE
    engine_kwargs = {"engine": engine} if engine else {}
    single_parse = engine == "calamine"

    # Prioritas: sheet 'REKAP MENTAH' persis (case-insensitive) dulu,
    # lalu sheet lain (deteksi schema — mis. workbook diberi nama sheet
    # 'REKAP MENTAH DES' atau '1  DEVIASI WEEKLY').
    # v3.23.33 — AUDIT FIX (deep audit v3.23.32, PARITY jalur folder
    # v3.9.42): sheet FALLBACK selain 'REKAP MENTAH' kini difilter NAMA
    # SHEET persis seperti _read_combined_rekap — dulu TIDAK difilter:
    # mode "berjalan" bisa membaca sheet 'SO BULAN LALU' (data bulan
    # LALU masuk Saldo SO berjalan SENYAP — di jalur folder sheet itu
    # di-skip). Sheet prioritas 'REKAP MENTAH' tetap kandidat apa pun
    # namanya (parity file per-resto jalur folder: nama sheet-nya tidak
    # pernah difilter LALU).
    if mode == "berjalan":
        def _sheet_ok(sn) -> bool:
            return "LALU" not in str(sn).upper()
    else:
        def _sheet_ok(sn) -> bool:
            return "LALU" in str(sn).upper()
    prio = [sn for sn in sheets
            if str(sn).strip().upper() == "REKAP MENTAH"]
    _skipped_lalu = [sn for sn in sheets
                     if sn not in prio and not _sheet_ok(sn)]
    if _skipped_lalu:
        print(f"  [INFO] fn_rekap_mentah_file: {len(_skipped_lalu)} sheet "
              + ("'LALU' di-skip (mode berjalan — parity jalur folder): "
                 if mode == "berjalan"
                 else "non-'LALU' di-skip (mode lalu — parity jalur "
                      "folder): ")
              + ", ".join(str(s) for s in _skipped_lalu[:8])
              + (" …" if len(_skipped_lalu) > 8 else ""))
    candidates = prio + [sn for sn in sheets
                         if sn not in prio and _sheet_ok(sn)]

    schema_hit = False
    tried: list[str] = []
    empty_schema_sheets: list[str] = []
    for sn in candidates:
        # checkpoint ⏹ antar sheet (workbook besar bisa 50k+ baris —
        # tiap baca bisa detik-an; stop harus responsif)
        stop_check(stop_event,
                   f"baca rekap mentah (file) {os.path.basename(file_path)!r}:{sn}")
        tried.append(str(sn))
        raw = None
        try:
            if single_parse:
                # rute fn_buka_sheet = cache bacaan file sumber
                # (Refresh Terpilih tak membaca ulang file yang sama).
                raw = fn_buka_sheet(file_path, sn, raw=True)
                peek = raw.iloc[:8]
            else:
                peek = pd.read_excel(file_path, sheet_name=sn,
                                     header=None, nrows=8, dtype=object,
                                     **engine_kwargs)
        except Exception as e:  # noqa: BLE001 — parity jalur combined:
            # peek gagal (sheet rusak/terkunci) TIDAK boleh menjatuhkan
            # seluruh pipeline — log + lanjut sheet berikutnya (pola
            # v3.16.0 FIX audit V3 E-6).
            print(f"  [INFO] fn_rekap_mentah_file: peek sheet '{sn}' "
                  f"{os.path.basename(file_path)} gagal: {e!r}")
            continue
        det = _detect_rekap_header(peek)
        if det is None:
            continue
        hr, _day_pos = det
        schema_hit = True
        try:
            if single_parse and raw is not None:
                df = _promote_at(raw, hr)
                # v3.23.33 — AUDIT FIX (deep audit v3.23.32): bebaskan
                # memori workbook penuh SEBELUM _combined_to_long — parity
                # _read_combined_file (workbook 50k+ baris: raw tetap hidup
                # sepanjang konversi = puluhan MB terpakai sia-sia).
                raw = None
            else:
                df = fn_buka_sheet(file_path, sn, header_row=hr)
        except Exception as e:  # noqa: BLE001 — parity jalur combined:
            # baca penuh gagal → sheet ini di-skip dgn log (bukan crash
            # pipeline — file user tak terduga tidak boleh mematikan
            # proses; bila SEMUA sheet gagal → RuntimeError jelas di
            # bawah).
            print(f"  [INFO] fn_rekap_mentah_file: gagal baca sheet "
                  f"'{sn}' {os.path.basename(file_path)}: {e!r}")
            continue
        out = _combined_to_long(df, mode, jenis_filter)
        if out is not None and not out.empty:
            # Baris berkuantitas wajib memiliki identitas barang dan resto.
            # Nilai tanpa key tidak boleh masuk ke running stock sebagai
            # pasangan NULL/phantom.
            invalid_resto = (
                out["NAMA RESTO"].isna()
                | out["NAMA RESTO"].astype(str).str.strip().str.lower().isin(
                    ("", "nan", "none")
                )
            )
            invalid_barang = (
                out["NAMA BARANG"].isna()
                | out["NAMA BARANG"].astype(str).str.strip().str.lower().isin(
                    ("", "nan", "none")
                )
            )
            if invalid_resto.any() or invalid_barang.any():
                raise RuntimeError(
                    f"Sheet '{sn}' pada file {os.path.basename(file_path)} "
                    "memiliki baris berkuantitas tanpa identitas yang valid: "
                    f"{int(invalid_resto.sum())} baris tanpa NAMA RESTO dan "
                    f"{int(invalid_barang.sum())} baris tanpa NAMA BARANG. "
                    "Perbaiki data sumber sebelum menjalankan pipeline."
                )
            print(f"  [fn_rekap_mentah_file] Workbook terpilih: "
                  f"{os.path.basename(file_path)} » sheet '{sn}' "
                  f"(header baris {hr + 1}) → {len(out)} baris "
                  f"(NAMA RESTO dari kolom)")
            return out

        # Sheet prioritas valid tetapi kosong tidak boleh digantikan otomatis
        # oleh sheet backup/periode ambigu.
        _empty_msg = (
            f"Sheet '{sn}' pada file {os.path.basename(file_path)} cocok "
            "dengan schema Rekap Mentah tetapi tidak menghasilkan baris "
            "bernilai untuk JENIS SO/BARANG MASUK pada mode "
            f"{mode!r}. Periksa periode, isi kolom hari, dan filter JENIS. "
            "Pipeline dihentikan agar data bulan lalu/backup tidak "
            "dianggap sebagai pengganti data berjalan."
        )
        if sn in prio:
            raise RuntimeError(_empty_msg)
        empty_schema_sheets.append(str(sn))
        print(f"  [WARNING] fn_rekap_mentah_file: {_empty_msg} "
              "Sheet alternatif berikutnya akan diperiksa.")

    if schema_hit:
        raise RuntimeError(
            "Workbook Rekap Mentah memiliki sheet dengan schema yang cocok, "
            "tetapi tidak ada sheet yang menghasilkan data SO/BARANG MASUK "
            f"valid. Sheet kosong: {', '.join(empty_schema_sheets)}. "
            "Periksa isi workbook dan pemisahan sheet berjalan/lalu."
        )
    raise RuntimeError(
        "Tidak ada sheet ber-schema Rekap Mentah di workbook:\n"
        f"  {file_path}\n"
        f"Sheet dicoba ({len(tried)}): {', '.join(tried[:12])}"
        + (" …" if len(tried) > 12 else "") + "\n"
        + (f"Sheet di-skip filter bulan ({len(_skipped_lalu)}): "
           + ", ".join(str(s) for s in _skipped_lalu[:8])
           + (" …" if len(_skipped_lalu) > 8 else "") + "\n"
           if _skipped_lalu else "")
        + "Schema yang dicari (baris header ≤ 6 baris pertama): kolom "
        "NAMA RESTO + JENIS + NAMA BARANG + minimal 3 kolom hari "
        "ber-header '1'..'31' atau 'Sum of N'. Pilih file Rekap "
        "Mentah yang benar di tab ⚙️ Config.")
