"""
fn_2205.py — Baca export 22.05 (Rincian Penjualan per Barang) sebagai sumber OUT.

Mirror fn2205 di M code: gabung semua file di folder (sheet 22.05, header
baris 4), lalu keluarkan qty penjualan per (Tanggal, NAMA RESTO, Nama
Barang). Output: Tanggal (day-of-month), NAMA RESTO (teks di antara "("
dan ")" pada kolom Nama Pelanggan), Nama Barang, Value (dari Kuantitas).

Aturan filter saat ini:
- Baris dengan 'Nomor #' berawalan "SI." (case-sensitive — kode
  dokumen SI…; 'SIJ…'/'SIT…' dsb. BUKAN SI) DIKECUALIKAN dari sumber
  OUT; semua kode lain (ACR./RETUR./dll.) tetap masuk. Jumlah baris
  SI yang dibuang dicatat di log sebagai INFO (bukan warning).
- 'Nomor #' kosong/NA dianggap BUKAN SI (baris tetap masuk); kolom tersebut
  bukan kolom wajib — hilang → baris diproses apa adanya + WARNING keras
  (kode SI tak bisa dikecualikan).
- Kolom identitas (Nama Pelanggan, Nama Barang) hilang → WARNING + baris
  sumber ini dibuang (degradasi per-sumber, schema output tetap).
- Kolom nilai (Kuantitas/Tanggal) hilang → NA + WARNING (bukan error).
- Baris dengan NAMA RESTO kosong dibuang.
"""
import pandas as pd

from .helpers import (
    date_to_day,
    fn_combine_folder,
    safe_to_numeric,
    safe_to_str,
    to_datetime_robust,
    vec_text_between_delimiters,
)

# Nama sheet standar 22.05 (export Accurate) — v3.9.33 default param
SHEET_2205 = "#22.05. Rincian Penjualan per B"

# v3.23.59 — kolom TEMP tanggal asli (datetime penuh, BUKAN day-of-month)
# utk forecast 22.05: penentuan bulan + akhir bulan WAJIB memakai tanggal
# ASLI sumber sebelum diubah date_to_day (lihat forecast_ctx di fn_2205).
# Kolom ini HIDUP HANYA saat forecast_ctx diberikan (mode forecast) dan
# DIBUANG sebelum return — output fn_2205 tetap 4 kolom schema standar.
_TGL_ASLI_COL = "__TGL_ASLI_2205"


def fn_2205(folder_path: str, sheet_name: str = SHEET_2205,
            stop_event=None, forecast_ctx: dict | None = None) -> pd.DataFrame:
    """
    Mirror M: fn2205(folderPath).

    sheet_name: v3.9.33 — AUDIT FIX (48-a): default SHEET_2205; query
    berjalan me-resolve config Sheets['Penjualan2205'].

    stop_event: v3.9.72 — diteruskan ke fn_combine_folder (checkpoint ⏹
    antar file — audit 1-d). Default None = perilaku lama.

    forecast_ctx: v3.23.59 — dict opsional (dipakai query_out saat config
    Penjualan2205Mode == "forecast"). Bila diberikan, diisi info periode
    dari TANGGAL ASLI sumber (sebelum diubah date_to_day — penentuan
    bulan/akhir-bulan forecast WAJIB dari tanggal asli, bukan tebakan
    dari day-of-month):
      ctx["period"]         = (tahun, bulan) tanggal asli TERAKHIR baris
                               valid (bulan referensi forecast)
      ctx["days_in_month"]  = jumlah hari kalender bulan referensi
                               (batas akhir forecast — calendar.monthrange)
      ctx["in_bulan"]       = pd.Series boolean SEJAJAR INDEX output fn_2205
                               (baris yang tanggal ASLInya di bulan
                               referensi; baris bulan lain di folder
                               dikecualikan dari perhitungan rata-rata)
      ctx["last_actual_date"] = Timestamp tanggal asli terakhir
    Kolom temp __TGL_ASLI_2205 hidup HANYA di jalur ini dan dibuang
    sebelum return — pemanggil tanpa forecast_ctx TIDAK tersentuh
    (output + perilaku identik versi sebelumnya).

    Output columns: Tanggal, NAMA RESTO, Nama Barang, Value
    """
    # expand = fnCombineFolder(folderPath, sheet, true) + Skip(3) + PromoteHeaders = header=4
    prom = fn_combine_folder(folder_path, sheet_name, header_row=4,
                             stop_event=stop_event)
    if prom.empty:
        return pd.DataFrame(columns=["Tanggal", "NAMA RESTO", "Nama Barang", "Value"])

    # sel = Table.SelectColumns(prom, {"Nomor #", "Tanggal", "Nama Pelanggan", "Nama Barang", "Kuantitas"})
    # v3.9.71 — 'Nomor #' DIBACA LAGI sebagai kunci filter SI (user:
    # "22.05 tanpa kode SI") — tetap BUKAN kolom wajib identitas
    # (ident-guard tetap cukup Nama Pelanggan + Nama Barang; kolom
    # hilang → baris diproses APA ADANYA + WARNING, lihat blok filter).
    needed = ["Nomor #", "Tanggal", "Nama Pelanggan", "Nama Barang",
              "Kuantitas"]
    available = [c for c in needed if c in prom.columns]
    sel = prom[available].copy()

    # v3.9.33 — AUDIT FIX (48-a): kolom IDENTITAS hilang (header file
    # bergeser/versi export beda) → dulu KeyError mematikan SELURUH
    # pipeline. Sekarang: WARNING keras (nama kolom + jumlah baris) +
    # baris dibuang → frame kosong ber-schema standar (degradasi
    # per-sumber: sumber lain tetap jalan; schema output IDENTIK —
    # concat query_out/append1 tak berubah). VALUE hilang → NA.
    # v3.9.70 — 'Nomor #' dicabut dari identitas (bukan lagi kunci
    # filter ACR — cukup Nama Pelanggan + Nama Barang).
    _ident_hilang = [c for c in ("Nama Pelanggan", "Nama Barang")
                     if c not in sel.columns]
    if _ident_hilang:
        print(f"  [fn_2205] WARNING: kolom identitas hilang "
              f"{_ident_hilang} — {len(sel)} baris dibuang (header file "
              f"bergeser? pipeline lanjut tanpa sumber 22.05 ini)")
        return pd.DataFrame(columns=["Tanggal", "NAMA RESTO", "Nama Barang", "Value"])

    # v3.9.71 — TANPA KODE SI (user: "22.05 tanpa kode SI ya maaf aku
    # lupa bilang kemarin"): v3.9.70 membuka SEMUA kode masuk; kini
    # hanya kode SI yang dikecualikan — semua kode lain (ACR./RETUR./
    # dll.) tetap masuk. Mirror semantik filter M lama (Text.StartsWith
    # case-sensitive): case-sensitive, bukan "si.", dan Nomor #
    # kosong/NA dianggap BUKAN SI (baris tetap masuk).
    # FIX L-4 (audit 1-e): prefix "SI" polos OVERMATCH kode dokumen lain
    # ber-awalan SI ('SIJ…'/'SIT…'/'SIM…'). Vokabular kode dokumen app
    # = PREFIKS.TAHUN.BULAN.NOMOR (doc_codes.py; queries.py
    # "berawalan 'SI.'") → SI = 'SI' + pemisah '.' (atau 'SI' persis),
    # case-sensitive.
    # 'Nomor #' tetap BUKAN kolom wajib identitas: hilang → baris
    # diproses APA ADANYA + WARNING keras (kode SI tak teridentifikasi
    # — data berpotensi tercemar SI; peringatan ini ikut menaikkan
    # status akhir run, pola §82b).
    if "Nomor #" in sel.columns:
        _kode = safe_to_str(sel["Nomor #"])
        _si = _kode.str.match(r"SI(?:\.|$)", na=False)
        if bool(_si.any()):
            print(f"  [fn_2205] INFO: {int(_si.sum())} baris kode SI "
                  f"dikecualikan dari perhitungan (22.05 tanpa kode "
                  f"SI — kode lain tetap masuk)")
        fil = sel.loc[~_si].copy()
    else:
        print(f"  [fn_2205] WARNING: kolom 'Nomor #' tidak ditemukan — "
              f"{len(sel)} baris diproses APA ADANYA, kode SI TIDAK "
              f"bisa dikecualikan (header di-rename/hilang oleh export "
              f"baru Accurate?)")
        fil = sel.copy()

    # typed: vectorized
    fil["Nama Pelanggan"] = safe_to_str(fil["Nama Pelanggan"])
    fil["Nama Barang"] = safe_to_str(fil["Nama Barang"])
    # v3.9.33 — AUDIT FIX (48-a): VALUE hilang → NA (bukan KeyError)
    if "Kuantitas" in fil.columns:
        fil["Kuantitas"] = safe_to_numeric(fil["Kuantitas"])

    # v3.23.59 — FORECAST: simpan TANGGAL ASLI (datetime penuh) SEBELUM
    # date_to_day mengubahnya jadi day-of-month — penentuan bulan +
    # akhir bulan forecast mesti dari tanggal asli sumber (28/29/30/31
    # hari per bulan tak bisa dideduksi dari day-of-month saja; file
    # campuran dua bulan di folder juga tercegah via ctx["in_bulan"]).
    # Hanya aktif saat forecast_ctx diberikan (mode forecast) — jalur
    # actual TIDAK memikul biaya/apapun perubahan.
    if forecast_ctx is not None:
        if "Tanggal" in fil.columns:
            fil[_TGL_ASLI_COL] = to_datetime_robust(fil["Tanggal"])
        else:
            fil[_TGL_ASLI_COL] = pd.Series(
                [pd.NaT] * len(fil), index=fil.index,
                dtype="datetime64[ns]")

    # ext: Tanggal → Date.Day (Int64), Nama Pelanggan → BetweenDelimiters("(", ")")
    # Vectorized: .str.extract for between delimiters
    if "Tanggal" in fil.columns:
        fil["Tanggal"] = date_to_day(fil["Tanggal"])
    else:
        # v3.9.67 — HARDENING FORMAT: Tanggal hilang dulu NA SENYAP
        # (baris tanpa hari → lenyap dari kolom hari pivot).
        print(f"  [fn_2205] WARNING: kolom 'Tanggal' tidak ditemukan — "
              f"{len(fil)} baris masuk dengan Tanggal NA (header "
              f"di-rename/hilang oleh export baru Accurate?)")
        fil["Tanggal"] = pd.array([pd.NA] * len(fil), dtype="Int64")
    fil["NAMA RESTO"] = vec_text_between_delimiters(fil["Nama Pelanggan"], "(", ")")

    # ren: Kuantitas → Value
    if "Kuantitas" in fil.columns:
        fil = fil.rename(columns={"Kuantitas": "Value"})
    if "Value" not in fil.columns:
        # v3.9.67 — HARDENING FORMAT: kolom VALUE hilang dulu NA SENYAP —
        # qty OUT 22.05 lenyap dari pivot tanpa jejak di log.
        print(f"  [fn_2205] WARNING: kolom VALUE 'Kuantitas' tidak "
              f"ditemukan — {len(fil)} baris masuk dengan Value NA "
              f"(qty OUT 22.05 lenyap — header di-rename/hilang oleh "
              f"export baru Accurate?)")
        fil["Value"] = pd.Series([float("nan")] * len(fil), index=fil.index)

    # fin = Table.SelectColumns(ren, {"Tanggal", "NAMA RESTO", "Nama Barang", "Value"})
    _fin_cols = ["Tanggal", "NAMA RESTO", "Nama Barang", "Value"]
    # v3.23.59 — kolom temp tanggal asli ikut SELEKSI ini HANYA saat
    # mode forecast (ctx aktif); dibuang sebelum return.
    if forecast_ctx is not None and _TGL_ASLI_COL in fil.columns:
        _fin_cols.append(_TGL_ASLI_COL)
    fin = fil[_fin_cols].copy()

    # Drop rows dengan NAMA RESTO null
    # v3.11.59 — FIX (task 3-e bug 1): string KOSONG "" / whitespace-only
    # juga dibuang — dropna saja meloloskan pelanggan "X ()" (tanda kurung
    # tanpa kode resto → BetweenDelimiters hasil "") sebagai pasangan hantu
    # (Nama Barang, '') di pivot sumber OUT 22.05, melanggar janji docstring
    # :19 "Baris dengan NAMA RESTO kosong dibuang". Mirror pola reader lain
    # (fn_3224 · fn_4205 'lalu' · fn_9901 · queries.query_kirim):
    # notna() + str.strip() != "" (dropna lama tetap tercakup notna()).
    _resto = fin["NAMA RESTO"]
    _valid = _resto.notna() & (_resto.astype(str).str.strip() != "")
    fin = fin[_valid].reset_index(drop=True)

    # v3.23.59 — FORECAST: isi ctx dari tanggal ASLI (sekarang, SETELAH
    # reset_index — index fin final 0..n-1, mask in_bulan sejajar output)
    # lalu BUANG kolom temp — output tetap schema 4 kolom standar.
    # Bulan referensi = bulan tanggal asli TERAKHIR (tanggal aktual
    # terbaru di sumber — hari forecast menyusul tepat setelahnya).
    if forecast_ctx is not None and _TGL_ASLI_COL in fin.columns:
        _ta = fin[_TGL_ASLI_COL]
        _ok_tgl = _ta.notna()
        if bool(_ok_tgl.any()):
            import calendar as _calendar
            _mx = _ta[_ok_tgl].max()
            _yr, _mo = int(_mx.year), int(_mx.month)
            forecast_ctx["period"] = (_yr, _mo)
            forecast_ctx["days_in_month"] = _calendar.monthrange(
                _yr, _mo)[1]
            forecast_ctx["last_actual_date"] = _mx
            # baris yang tanggal ASLInya di bulan referensi — baris
            # bulan lain (folder bercampur) dikecualikan dari
            # rata-rata + pencarian tanggal terakhir.
            forecast_ctx["in_bulan"] = (
                _ok_tgl & (_ta.dt.year == _yr) & (_ta.dt.month == _mo))
        else:
            # seluruh baris tanpa tanggal asli valid → periode tak
            # bisa ditentukan; forecast dilewati (builder cek ctx).
            forecast_ctx["period"] = None
            forecast_ctx["days_in_month"] = None
        fin = fin.drop(columns=[_TGL_ASLI_COL])

    return fin
