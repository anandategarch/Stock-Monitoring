"""
fn_2205_forecast.py — Forecast kuantitas penjualan sumber 22.05 (v3.23.59).

MASALAH: laporan Accurate H+1 telat — tanggal 26, laporan 22.05 baru
tersedia sampai tanggal 25. Fitur ini menghasilkan kuantitas ESTIMASI
tanggal 26 dst. supaya dampak penjualan ke SALDO AKHIR / DEVIASI tetap
terhitung di hari tanpa laporan.

RUMUS (per pasangan NAMA RESTO × Nama Barang, PERSIS spesifikasi user):

    rata-rata = Total kuantitas aktual tanggal 1..tanggal terakhir aktual
                / jumlah hari kalender aktual (tanggal terakhir aktual)

    Contoh: aktual tgl 1–25 = 250 unit → 250 / 25 = 10/hari →
    forecast tgl 26 = 10 unit.

KETENTUAN (dijamin + diuji di test_forecast_2205_v32359.py):
- Hari tanpa transaksi tetap dihitung sebagai NOL (penyebut = tanggal
  terakhir aktual sebagai jumlah HARI KALENDER, bukan jumlah baris).
- HANYA data aktual yang dipakai — hasil forecast SEKALI PUN tidak
  boleh masuk kembali sebagai historis (builder menerima frame aktual
  fn_2205; baris forecast TIDAK PERNAH dikirim kembali ke builder).
- Sumber = output fn_2205 yang SUDAH melalui filter existing (termasuk
  pengecualian kode SI + buang resto kosong) — forecast tidak
  me-restore baris yang sudah difilter.
- Jumlah hari forecast dibatasi sampai AKHIR BULAN (days_in_month dari
  TANGGAL ASLI sumber — diisi fn_2205 forecast_ctx SEBELUM Tanggal
  diubah jadi day-of-month; bulan Feb 28/29 hari dst. tak bisa
  dideduksi dari day-of-month saja).
- Presisi desimal kuantitas DIPERTAHANKAN (rata-rata float tanpa
  pembulatan; 250/25=10.0, 100/3=33.333...).
- Data aktual TIDAK diubah/ditimpa — baris forecast ber-tanggal
  STRICTLY > tanggal terakhir aktual pasangan itu (tak pernah tumpang
  tindih; pivot menjumlahkan keduanya di kolom OUT per tanggal masing-
  masing).
- TANPA duplikasi saat pipeline dijalankan ulang: forecast fungsi MURNI
  dari data aktual saat itu — di-run ulang di atas data aktual yang
  sama → hasil identik (satu baris per pasangan × hari); aktual bertambah
  (laporan H+1 masuk) → hari forecast bergeser mengikuti tanggal
  terakhir BARU (hari yang kini aktual TIDAK dapat baris forecast).
- Penanda ACTUAL vs FORECAST: baris forecast membawa kolom Nomor =
  FORECAST_MARKER ("FORECAST 22.05") → terbawa lewat kelompok informasi
  append1 (Nomor per pasangan × tanggal) ke output final + popup detail
  — kuantitas estimasi TIDAK disamakan dengan transaksi aktual
  (baris aktual tetap tanpa penanda, Nomor dokumen asli).

Mode "actual" (default) tidak memanggil modul ini sama sekali —
perilaku pipeline 100% identik versi sebelumnya.
"""
import numpy as np
import pandas as pd

# Penanda baris forecast (kolom Nomor) — jelas di popup/export, tidak
# mungkin tertukar dengan nomor dokumen aktual (ACR./SI./RETUR./IT./RI.).
FORECAST_MARKER = "FORECAST 22.05"

# Schema output builder — sama dgn output fn_2205 + kolom penanda Nomor
# (kolom Nomor = InfoColumns append1; baris aktual 22.05 tidak
# memilikinya → concat menghasilkan NaN pada baris aktual, persis
# perilaku kolom info sumber lain).
FORECAST_COLUMNS = ["Tanggal", "NAMA RESTO", "Nama Barang", "Value",
                    "Nomor"]


def build_forecast_2205(actual_df: pd.DataFrame, forecast_days: int,
                        forecast_ctx: dict | None,
                        log: bool = True) -> pd.DataFrame:
    """Bangun baris kuantitas forecast 22.05 dari data AKTUAL fn_2205.

    Parameters
    ----------
    actual_df : DataFrame output fn_2205 (Tanggal day-of-month Int64,
        NAMA RESTO, Nama Barang, Value numeric) — HANYA baris aktual
        ter-filter; jangan pernah kirim hasil concat forecast ke sini.
    forecast_days : jumlah hari tambahan setelah tanggal aktual terakhir
        (0 → kosong; dibatasi sampai akhir bulan).
    forecast_ctx : dict dari fn_2205 (period/days_in_month/in_bulan —
        basis TANGGAL ASLI sumber). None/tanpa periode valid → kosong
        (forecast jujur dilewati, bukan menebak bulan).
    log : cetak ringkasan ke stdout (pola log pipeline).

    Return DataFrame schema FORECAST_COLUMNS; kosong bila tak ada yang
    bisa diforecast (input kosong / days<=0 / periode tak diketahui /
    semua pasangan sudah di akhir bulan).
    """
    empty = pd.DataFrame(columns=FORECAST_COLUMNS)
    if actual_df is None or actual_df.empty or forecast_days is None:
        return empty
    try:
        n_days_cfg = int(forecast_days)
    except (TypeError, ValueError):
        return empty
    if n_days_cfg <= 0:
        return empty
    if not forecast_ctx or forecast_ctx.get("period") is None:
        if log:
            print("  [fn_2205_forecast] INFO: periode tanggal asli tidak "
                  "diketahui — forecast 22.05 dilewati")
        return empty
    days_in_month = forecast_ctx.get("days_in_month")
    if not days_in_month or int(days_in_month) < 1:
        return empty
    days_in_month = int(days_in_month)

    # Hanya baris bulan referensi (tanggal ASLI di bulan terakhir aktual
    # — folder bercampur dua bulan tidak mencemari rata-rata) + baris
    # ber-tanggal kalender valid 1..days_in_month.
    base = actual_df
    in_bulan = forecast_ctx.get("in_bulan")
    if in_bulan is not None:
        _mask = pd.Series(in_bulan, index=actual_df.index).fillna(False)
        base = actual_df[_mask.astype(bool)]
    if base.empty:
        return empty
    t = pd.to_numeric(base["Tanggal"], errors="coerce")
    ok_tgl = t.notna() & (t >= 1) & (t <= days_in_month)
    if not bool(ok_tgl.any()):
        return empty
    base = base[ok_tgl]
    t = t[ok_tgl].astype("int64")
    # NaN Value ikut pivot = 0 (parity append1 fillna(0)) — hari itu
    # tetap dihitung sebagai hari aktual (punya baris transaksi).
    v = pd.to_numeric(base["Value"], errors="coerce").fillna(0.0)

    work = pd.DataFrame({
        "NAMA RESTO": base["NAMA RESTO"].astype(str),
        "Nama Barang": base["Nama Barang"].astype(str),
        "_t": t.to_numpy(dtype="int64"),
        "_v": v.to_numpy(dtype="float64"),
    })

    # PER PASANGAN: total aktual + tanggal terakhir aktual (hari kalender).
    # Penyebut rata-rata = tanggal terakhir (jumlah hari kalender aktual
    # 1..L) → hari tanpa transaksi otomatis dihitung nol.
    agg = work.groupby(["NAMA RESTO", "Nama Barang"], sort=False).agg(
        total=("_v", "sum"), last=("_t", "max"))
    agg["avg"] = agg["total"] / agg["last"]

    # Rentang hari forecast per pasangan: L+1 .. min(L+days, EOM) —
    # dibatasi sampai akhir bulan (tanggal asli sumber).
    start = agg["last"].to_numpy(dtype="int64") + 1
    end = np.minimum(
        agg["last"].to_numpy(dtype="int64") + n_days_cfg, days_in_month)
    n_days = end - start + 1
    keep = n_days > 0
    if not bool(keep.any()):
        if log:
            print("  [fn_2205_forecast] INFO: semua pasangan sudah di "
                  "akhir bulan — forecast 22.05 kosong")
        return empty

    sel = agg[keep]
    counts = n_days[keep]
    total_rows = int(counts.sum())

    # Ekspansi vektor: ulang tiap pasangan sebanyak jumlah harinya,
    # hari = start + posisi-dalam-blok (0,1,2,...) — deterministik.
    start_rep = np.repeat(start[keep], counts)
    _counts = counts.astype("int64")
    _offs = np.arange(total_rows, dtype="int64") - np.repeat(
        np.cumsum(_counts) - _counts, _counts)
    days = start_rep + _offs

    avg_rep = np.repeat(sel["avg"].to_numpy(dtype="float64"), counts)
    resto_rep = np.repeat(sel.index.get_level_values("NAMA RESTO"), counts)
    barang_rep = np.repeat(sel.index.get_level_values("Nama Barang"), counts)

    fc = pd.DataFrame({
        "Tanggal": pd.Series(days, dtype="Int64"),
        "NAMA RESTO": resto_rep,
        "Nama Barang": barang_rep,
        "Value": pd.Series(avg_rep, dtype="float64"),
        "Nomor": pd.Series([FORECAST_MARKER] * total_rows, dtype="object"),
    })

    if log:
        _period = forecast_ctx.get("period")
        print(f"  [fn_2205_forecast] FORECAST 22.05 aktif: "
              f"{len(sel):,} pasangan × {total_rows:,} baris "
              f"(config Penjualan2205ForecastDays={n_days_cfg}, dibatasi "
              f"s.d. akhir bulan {_period[0]:04d}-{_period[1]:02d} "
              f"({_period[1]:02d}={days_in_month} hari); penanda Nomor "
              f"\"{FORECAST_MARKER}\")")

    return fc


def resolve_forecast_mode(config) -> tuple[str, int]:
    """Baca mode + jumlah hari forecast dari config secara DEFENSIF.

    Mirror pola getattr append1 (SaldoSOSourceMode): mock/config test
    tanpa atribut baru → ("actual", 1) — pipeline jalan persis lama.
    Validasi tipe/nilai sendiri dilakukan Config (config.py); fungsi ini
    hanya menjaga jalur pemanggil dari objek config yang tidak
    melewati validasi itu (getattr default).
    """
    mode = str(getattr(config, "Penjualan2205Mode", "actual")
               or "actual").strip().lower()
    if mode not in ("actual", "forecast"):
        mode = "actual"
    try:
        days = int(getattr(config, "Penjualan2205ForecastDays", 1))
    except (TypeError, ValueError):
        days = 1
    days = max(days, 0)
    return mode, days
