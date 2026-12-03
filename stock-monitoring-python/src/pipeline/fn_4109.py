"""
fn_4109.py — v3.9.32 HARGA per barang dari laporan 41.09 "Nilai
Persediaan [ALL]" (folder '09.Harga' — alamat bisa diubah di config.json
key Folders.Harga; file contoh user: 4109.xlsx).

STRUKTUR FILE (dibedah dari upload user, sheet '#41.09. Nilai
Persediaan [ALL]'):
- 4 baris metadata (judul/periode 'Dari 01 Okt 2026 s/d 07 Okt 2026'/
  'Cabang : [Semua Cabang]') — TANPA dimensi resto → harga GLOBAL per
  barang (agregat semua cabang);
- header 2 baris: baris-1 grup ('Kategori Barang', 'Nama Barang',
  'Kode Barang', 'Nama Satuan', 'Saldo Awal', 'Masuk', 'Keluar',
  'Saldo Akhir'), baris-2 sub ('Kuantitas'/'Nilai'); kolom Keluar Nilai
  terpisah 1 kolom spacer;
- data dari baris ke-7; kolom KATEGORI ber-pola header grup (nilai
  hanya di baris pertama tiap grup — sisanya NaN → forward-fill, mirror
  pembacaan kategori fn_4217);
- baris subtotal per grup 'Total Nama Barang' + grand total 'Total
  Kategori Barang' → DIBUANG;
- HARGA = Nilai Saldo Akhir ÷ Kuantitas Saldo Akhir (Qty 0 → NaN;
  data real: baris Qty=0 ber-Nilai±≠0 ada → guard). Contoh data user:
  AIR MINERAL BOTOL (V.20) 490.467.647,94/393.524 = 1.246,35/BOTOL
  (satuan = terkecil rekap ✓); GULA (V.20) 18,25/GR; ARANG BAKARAN
  8,79/GR.

Output: DataFrame [Kategori, Nama Barang, Satuan, Harga] — 1 baris per
barang (harga GLOBAL lintas resto; duplikat nama barang → baris
terakhir menang, konsisten grup).
"""
import os
import re

import pandas as pd

from .helpers import _list_excel_files, _list_sheet_names, fn_buka_sheet, stop_check

SHEET_4109_DEFAULT = "#41.09. Nilai Persediaan [ALL]"

OUTPUT_COLUMNS = ["Kategori", "Nama Barang", "Satuan", "Harga"]


def _norm_sheet(v) -> str:
    """Nama sheet dibanding: buang [ ] ( ) spasi + lower (file user
    '#41.09. Nilai Persediaan [ALL]' vs mock tanpa kurung)."""
    s = str(v) if v is not None else ""
    for ch in "[]() ":
        s = s.replace(ch, "")
    return s.lower()


def _buka_4109(file_path: str, sheet_name: str):
    """Buka sheet 41.09 — exact match dulu, lalu fallback nama sheet
    ternormalisasi (prefix-match; beda versi export Accurate bisa beda
    nama persis)."""
    try:
        return fn_buka_sheet(file_path, sheet_name, raw=True)
    except Exception:
        pass
    names = _list_sheet_names(file_path)
    want = _norm_sheet(sheet_name)
    for nm in names:
        n = _norm_sheet(nm)
        if n == want or n.startswith(want[:24]) or want.startswith(n[:24]):
            try:
                return fn_buka_sheet(file_path, nm, raw=True)
            except Exception:
                continue
    return None


def _hdr(v) -> str:
    """Teks header kolom dibanding (strip + lower)."""
    return str(v).strip().lower() if v is not None else ""


# FIX S-6 (audit 1-e): nama bulan (Indonesia + Inggris, penuh +
# singkatan) utk kunci PERIODE file harga — baris metadata 'Dari …
# s/d …' 41.09 / nama file 'harga oktober 2026.xlsx'.
_BULAN_4109 = {}
for _i, _nms in enumerate((
        ("januari", "jan", "january"), ("februari", "feb", "february"),
        ("maret", "mar", "march"), ("april", "apr"), ("mei", "may"),
        ("juni", "jun", "june"), ("juli", "jul", "july"),
        ("agustus", "agu", "ags", "agt", "aug", "august"),
        ("september", "sep", "sept"),
        ("oktober", "okt", "oct", "october"),
        ("november", "nov"), ("desember", "des", "dec", "december")), 1):
    for _nm in _nms:
        _BULAN_4109[_nm] = _i

_TGL_RE_4109 = re.compile(r"^(\d{1,2})[\s\-/.]*([a-z]+)[\s\-/.]*(\d{4})$")
_TGL_NUM_RE_4109 = re.compile(r"^(\d{1,2})[\s\-/.]+(\d{1,2})[\s\-/.]+(\d{4})$")
_DARI_SD_RE_4109 = re.compile(r"dari\s+(.+?)\s+s/d\s+(.+)", re.IGNORECASE)


def _parse_tgl_4109(v):
    """'01 Okt 2026' / '01/10/2026' → (tahun, bulan, hari); None bila
    tak terparse (nama bulan tak dikenal / bulan di luar 1..12)."""
    s = str(v).strip().lower() if v is not None else ""
    m = _TGL_RE_4109.match(s)
    if m and m.group(2) in _BULAN_4109:
        return (int(m.group(3)), _BULAN_4109[m.group(2)], int(m.group(1)))
    m = _TGL_NUM_RE_4109.match(s)
    if m and 1 <= int(m.group(2)) <= 12:
        return (int(m.group(3)), int(m.group(2)), int(m.group(1)))
    return None


def _period_key_4109(raw, fname: str):
    """FIX S-6 (audit 1-e) — kunci PERIODE file harga 41.09: 'harga
    terbaru' (keep='last' setelah concat) dulu ditentukan URUTAN NAMA
    FILE — nama file yang tak kronologis (nama bulan / angka bulan
    non-zero-pad) membuat file LAMA yang menang. Kini urutan file =
    periode. Prioritas sumber kunci:
    1. baris metadata sheet 'Dari … s/d …' (tanggal S/D = per 41.09,
       struktur file user — docstring modul); tanggal AKHIR dipakai,
       fallback tanggal awal;
    2. bulan/tahun dari NAMA FILE (nama bulan ID/EN, pola 2026-10 /
       10-2026, atau angka bulan tunggal 1..12 — pembandingan NUMERIK
       zero-pad-aware);
    3. tak terparse → (-1, -1, -1) = paling LAMA (file ber-periode
       eksplisit menang; antar file tak-terparse urutan lama tetap
       dipertahankan oleh sort stabil)."""
    # (1) metadata 'Dari … s/d …' (≤12 baris pertama — batas yang sama
    # dgn pencarian baris header _extract_4109)
    if raw is not None and len(raw):
        for v in raw.iloc[:12].astype(str).values.ravel():
            m = _DARI_SD_RE_4109.search(v)
            if m:
                k = _parse_tgl_4109(m.group(2)) or _parse_tgl_4109(m.group(1))
                if k is not None:
                    return k
    # (2) nama file: bulan (nama / pola numerik) + tahun 4-digit
    s = str(fname).lower()
    tahun = 0
    m = re.search(r"(?:19|20)\d{2}", s)
    if m:
        tahun = int(m.group(0))
    bulan = 0
    for _nm, _num in _BULAN_4109.items():
        if re.search(r"(?<![a-z])" + _nm + r"(?![a-z])", s):
            bulan = _num
            break
    if not bulan:
        m = re.search(r"(?<!\d)(\d{4})[\s\-/.](\d{1,2})(?!\d)", s)  # 2026-10
        if m and 1 <= int(m.group(2)) <= 12:
            tahun, bulan = int(m.group(1)), int(m.group(2))
        else:
            m = re.search(r"(?<!\d)(\d{1,2})[\s\-/.](\d{4})(?!\d)", s)  # 10-2026
            if m and 1 <= int(m.group(1)) <= 12:
                tahun, bulan = int(m.group(2)), int(m.group(1))
    if not bulan:
        m = re.search(r"(?<![\da-z])(\d{1,2})(?![\da-z])", s)  # bln 1..12
        if m and 1 <= int(m.group(1)) <= 12:
            bulan = int(m.group(1))
    if tahun or bulan:
        return (tahun, bulan, 0)
    return (-1, -1, -1)


def _extract_4109(raw: pd.DataFrame) -> pd.DataFrame | None:
    """Deteksi posisi kolom dari header 2 baris → frame bersih per file.

    Defensive terhadap pergeseran kolom antar versi export: kolom
    dicari berdasarkan NAMA header (bukan posisi tetap). Return None bila
    struktur tak dikenali (baris 'Kategori Barang' tidak ketemu)."""
    if raw is None or raw.empty:
        return None
    # baris header-1: kolom 'Kategori Barang'
    hdr_row = None
    for i in range(min(len(raw), 12)):
        for j in range(min(len(raw.columns), 6)):
            if _hdr(raw.iat[i, j]) == "kategori barang":
                hdr_row = i
                break
        if hdr_row is not None:
            break
    if hdr_row is None or hdr_row + 1 >= len(raw):
        return None
    sub_row = hdr_row + 1

    h1 = raw.iloc[hdr_row]
    h2 = raw.iloc[sub_row]

    def find_col(name: str, sub: str | None = None, after: int = -1):
        for j in range(len(raw.columns)):
            if j <= after:
                continue
            if _hdr(h1.iloc[j]) == name:
                if sub is None or _hdr(h2.iloc[j]) == sub:
                    return j
        return None

    c_kat = find_col("kategori barang")
    c_nama = find_col("nama barang")
    c_sat = find_col("nama satuan")
    if c_kat is None or c_nama is None:
        return None
    # Saldo Akhir (Qty, Nilai): label grup hanya di kolom PERTAMA pasangan
    # (file real: h1[13]='Saldo Akhir', h1[14]=NaN; h2[13]='Kuantitas',
    # h2[14]='Nilai') → cari posisi grup lalu pasangkan sub-label setelahnya
    c_sa = None
    for j in range(len(raw.columns)):
        if _hdr(h1.iloc[j]) == "saldo akhir":
            c_sa = j
            break
    c_sa_qty = c_sa_nil = None
    if c_sa is not None:
        for j in range(c_sa, len(raw.columns)):
            if c_sa_qty is None and _hdr(h2.iloc[j]) == "kuantitas":
                c_sa_qty = j
            elif c_sa_nil is None and _hdr(h2.iloc[j]) == "nilai":
                c_sa_nil = j
        # fallback pola klasik file user: grup+0 = Qty, grup+1 = Nilai
        if c_sa_qty is None:
            c_sa_qty = c_sa
        if c_sa_nil is None:
            c_sa_nil = c_sa + 1
    if c_sa_qty is None or c_sa_nil is None:
        return None

    data = raw.iloc[sub_row + 1:].copy()
    kat = data[c_kat].ffill()
    nama = data[c_nama]
    sat = data[c_sat] if c_sat is not None else None
    qty = pd.to_numeric(data[c_sa_qty], errors="coerce")
    nil = pd.to_numeric(data[c_sa_nil], errors="coerce")

    out = pd.DataFrame({
        "Kategori": kat,
        "Nama Barang": nama,
        # v3.23.5 — AUDIT FIX 1-b#8 (deep audit): satuan kosong jangan
        # bocor sbg literal 'nan' (astype(str) NaN → 'nan' — key sampah
        # di drop_duplicates & konsumen; pola pembersih fn_4217:442).
        "Satuan": (sat.astype(str).str.strip()
                   .replace({"nan": "", "None": "", "NaN": ""})
                   if sat is not None else ""),
    }, index=data.index)
    # harga = Nilai Saldo Akhir ÷ Kuantitas Saldo Akhir
    # (guard div-0: Qty 0 → NaN; data real ada baris Qty=0 ber-Nilai ±≠0)
    out["Harga"] = nil / qty.where(qty != 0)

    # filter (semua mask dihitung di index yang SAMA — bebas reindex):
    # - buang subtotal/grand total — baris total 41.09 adalah LITERAL
    #   'Total Nama Barang' (subtotal per grup) / 'Total Kategori
    #   Barang' (grand total) di kolom nama ATAU kategori (struktur file
    #   user — docstring modul + mock test);
    # - buang baris tanpa nama barang (NaN/blank).
    # FIX S-11 (audit 1-e): dulu prefix startswith("Total") ikut membuang
    # barang ASLI ber-nama awalan 'Total' (mis. 'Total Kas') — kini match
    # PERSIS signature baris total (case/space-tolerant).
    _nama_s = out["Nama Barang"].astype(str).str.strip()
    _kat_s = out["Kategori"].astype(str).str.strip()
    _total_row = {"total nama barang", "total kategori barang"}
    keep = (~_nama_s.str.lower().isin(_total_row)
            & ~_kat_s.str.lower().isin(_total_row)
            & _nama_s.ne("")
            & _nama_s.str.lower().ne("nan"))
    out = out[keep]
    return out[["Kategori", "Nama Barang", "Satuan", "Harga"]] \
        .reset_index(drop=True)


def fn_4109(folder_path: str, sheet_name: str = SHEET_4109_DEFAULT,
            stop_event=None) -> pd.DataFrame:
    """Baca folder harga 41.09 → DataFrame [Kategori, Nama Barang,
    Satuan, Harga] (harga GLOBAL per barang — file 41.09 tanpa dimensi
    resto). Folder kosong/tidak ada → DataFrame KOSONG + log (fitur
    harga menonaktifkan diri senyap; pipeline tetap jalan).

    stop_event: v3.9.72 — threading.Event opsional; checkpoint ⏹ di kepala
    loop file (audit 1-d). NB: dipanggil main.py dalam try/except-degradasi
    — Stop yang terjadi di sini tertelan sebagai 'Harga dilewati', lalu
    dicek LANGSUNG oleh checkpoint utama main.py (hasil run dibuang juga
    karena Stop). Default None = perilaku lama."""
    files = _list_excel_files(folder_path)
    if not files:
        print(f"    41.09 Harga: folder '{folder_path}' kosong/tidak "
              "ada — peta harga tidak dibangun")
        return pd.DataFrame(columns=OUTPUT_COLUMNS)

    frames = []
    for f in files:
        # v3.9.72 — checkpoint ⏹ ANTAR file harga (di luar try: Stop ≠
        # skip-file; file 41.09 bisa besar — beberapa detik per baca)
        stop_check(stop_event, f"baca harga 41.09 {os.path.basename(f)!r}")
        try:
            raw = _buka_4109(f, sheet_name)
        except Exception as e:
            print(f"  [WARNING] Skip file harga {f}: {e}")
            continue
        if raw is None or raw.empty:
            # v3.23.5 — AUDIT FIX 1-b#11 (deep audit): file dgn nama
            # sheet tak mirip 41.09 / sheet kosong dulu dilewati SENYAP
            # oleh _buka_4109 → None (hanya baris '0 baris terbaca'
            # agregat — file bermasalah tak terlacak per-file).
            print(f"  [WARNING] File harga {f}: sheet '{sheet_name}' "
                  "kosong/tak ditemukan/tak mirip 41.09 — dilewati")
            continue
        extracted = _extract_4109(raw)
        if extracted is not None and not extracted.empty:
            # FIX S-6 (audit 1-e): frame disimpan dgn kunci PERIODE +
            # urutan asli (diurutkan sebelum concat di bawah).
            frames.append((_period_key_4109(raw, os.path.basename(f)),
                           len(frames), extracted))
        else:
            print(f"  [WARNING] File harga {f}: struktur 41.09 tidak "
                  "dikenali — dilewati")

    if not frames:
        print("    41.09 Harga: 0 baris terbaca — peta harga tidak dibangun")
        return pd.DataFrame(columns=OUTPUT_COLUMNS)

    # FIX S-6 (audit 1-e): urutkan frame per PERIODE sebelum concat —
    # 'duplikat → terakhir menang' (keep='last' di bawah) kini = file
    # ber-PERIODE TERBARU yang menang, bukan file terakhir menurut nama
    # (nama file tak kronologis — nama bulan / non-zero-pad — pernah
    # membuat file LAMA menang). File tanpa periode terparse = paling
    # lama; antar file se-periode urutan lama dipertahankan (stabil).
    frames.sort(key=lambda t: (t[0], t[1]))
    combined = pd.concat([t[2] for t in frames], ignore_index=True, sort=False)
    # duplikat barang (varian plain + (V.20) adalah barang BERBEDA —
    # keduanya dipertahankan; duplikat persis → periode TERAKHIR menang)
    combined = combined.drop_duplicates(
        subset=["Nama Barang", "Satuan"], keep="last")
    print(f"    41.09 Harga: {len(combined):,} barang "
          f"(folder '{folder_path}')")
    return combined.reset_index(drop=True)


def _norm_barang_key(v) -> str:
    """v3.9.55 — kunci normalisasi nama barang utk peta harga 41.09:
    strip + rapat spasi ganda + UPPER. Latar (user: "ada deviasi yang
    tidak ada nominal nya coba cek"): kunci lama exact-string — nama
    yang sama tapi beda kapitalisasi/spasi ganda ('Gula Pasir' vs
    'GULA  PASIR') MELESET senyap → kolom Nominal '-' padahal harga
    ADA di 41.09. Normalisasi diterapkan KEDUA sisi (build + lookup)
    supaya tetap konsisten."""
    s = re.sub(r"\s+", " ", str(v).strip()).upper()
    return "" if s in ("", "NAN", "NONE") else s


def build_harga_map(harga_df: pd.DataFrame | None) -> dict:
    """{nama barang: (harga | None, satuan)} — harga GLOBAL per barang.

    Barang tanpa harga valid (Qty=0 → NaN) tetap masuk peta dgn harga
    None supaya view bisa menampilkan 'tanpa harga' secara eksplisit
    (bukan keliru dianggap tak ada di file).
    v3.9.55 — KUNCI DINORMALISASI (strip + rapat spasi + upper — lihat
    _norm_barang_key): lookup lookup_harga_pair memakai normalisasi
    SAMA → selisih kapitalisasi/spasi tak lagi membuat nominal hilang."""
    out: dict = {}
    if harga_df is None or getattr(harga_df, "empty", True):
        return out
    if "Nama Barang" not in getattr(harga_df, "columns", []):
        return out
    for _, r in harga_df.iterrows():
        b = _norm_barang_key(r["Nama Barang"])
        if not b:
            continue
        try:
            h = float(r["Harga"]) if pd.notna(r["Harga"]) else None
        except (TypeError, ValueError):
            h = None
        try:
            s = str(r["Satuan"]).strip() if pd.notna(r["Satuan"]) else ""
        except (TypeError, ValueError):
            s = ""
        if s.lower() in ("nan", "none"):
            s = ""
        out[b] = (h, s.upper())
    return out
