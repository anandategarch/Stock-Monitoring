"""
main.py — Pipeline runner (orchestrator).
Menjalankan pipeline: build Append1 + Rincian PO + Audit Rekonsiliasi →
return DataFrames. Tidak ada Excel output — data ditampilkan langsung di UI.

Bisa dipanggil langsung (CLI) atau dari UI Tkinter.
"""
import contextlib
import sys
import time
import warnings
from pathlib import Path

import pandas as pd

# Suppress openpyxl noise warnings (no default style, etc.)
warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")

# Tambah parent dir ke sys.path untuk import
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import Config
from src.pipeline.append1 import build_append1
from src.pipeline.fn_4109 import build_harga_map, fn_4109
from src.pipeline.fn_audit import (
    build_audit_from_app,
    detect_data_period,
    extract_po_pending,
    month_lengths,
    po_menunggu_nomor_map,
)

# v3.11.35 — _rekap_barangs · v3.11.59 — _extract_append1_maps (kunci
# peta SA/BK ternormalisasi kanonik paritas sisi lookup fn_audit)
# v3.23.15 — PERF: twin series (O nilai-uniq) utk peta besar append1
from src.pipeline.helpers import (
    norm_nama_barang_key,
    norm_nama_barang_key_series,
    norm_nama_resto_key_series,
)
from src.pipeline.queries import query_4215_gudang_terima
from src.pipeline.rincian_po import build_rincian_po


# v3.14.1 — FIX L-6 (audit): format angka gaya INDONESIA (1.234.567) utk
# log verbose pipeline — paritas fmt_int_id src/ui/widgets.py (UI tak
# boleh di-import dari pipeline — helper lokal 3 baris, logika identik).
# Dulu grouping EN "1,234" di log yang SAMA (stdout pipeline dialihkan
# ke log tab 🚀 Proses app) dengan pasangan ID "1.234" dari app
# (FIX C-03/6a-05: "Audit Rekonsiliasi: … OK 1.234") — nilai identik
# tampil dua format berbeda satu layar; koma = DESIMAL di konvensi
# Indonesia → "2,150" bisa salah dibaca 2,15.
def _fmt_int_id(v) -> str:
    """Integer gaya Indonesia — 1.234.567 (bukan 1,234,567)."""
    try:
        n = round(float(v))
    except (TypeError, ValueError):
        return str(v)
    return f"{n:,}".replace(",", ".")


def _extract_append1_maps(append1_df: "pd.DataFrame | None") -> "tuple[dict, dict]":
    """v3.10 — peta SALDO AWAL & BARANG KELUAR dari output append1
    (format long JENIS/NILAI) utk basis "SO kemarin" + kolom COM audit:

    - saldo_awal_map {(resto, barang): nilai} dari baris JENIS 'SALDO
      AWAL' (42.17) — v3.10.1: HANYA baris NILAI ≠ 0 (baris NILAI=0 di
      output long adalah ARTIFACT fillna(0) unpivot append1 yang
      memancarkan 'SALDO AWAL' 0 di tiap tanggal teramati; fn_4217
      sendiri memfilter Value ≠ 0 → 0 tidak pernah SA sah), first
      non-null per pasangan;
    - bk_map {(resto, barang, tgl): Σqty} dari baris JENIS
      '8.BARANG KELUAR' (42.15 Kirim) — v3.10.1: baris NILAI=0 artifact
      juga dibuang (peta hanya memuat pasangan-tgl yang benar-benar
      ber-BK — angka tak berubah, memori/loop jauh lebih kecil).

    v3.11.59 — FIX BUG 2 (P1): kunci peta DINORMALISASI KANONIK
    (norm_nama_resto_key / norm_nama_barang_key — UPPER + segmen
    setelah titik utk resto · UPPER + rapat-spasi utk barang) persis
    helper yang dipakai sisi LOOKUP fn_audit (_attach_so_kemarin :150
    utk SA · blok COM :872 utk BK). Dulu kunci RAW astype(str) → nama
    mixed-case / spasi-ganda (nyata: "GULA  MERAH" rekap vs "GULA
    MERAH" audit, v3.11.58) membuat .get() MISS SENYAP → Qty SO
    Kemarin / Qty BK salah (BK dianggap tak ada → COM melenceng).
    Normalisasi diterapkan SETELAH astype(str) supaya arahnya IDENTIK
    dgn sisi lookup (build_audit_input juga astype(str) dulu, baru
    fn_audit menormalkan).

    Frame kosong/tanpa kolom JENIS/NILAI → peta kosong (audit jalan
    tanpa SA/BK — fallback NaN/0 di fn_audit)."""
    sa: dict = {}
    bk: dict = {}
    if append1_df is None or getattr(append1_df, "empty", True):
        return sa, bk
    cols = set(getattr(append1_df, "columns", []))
    if "JENIS" not in cols or "NILAI" not in cols:
        return sa, bk
    jenis = append1_df["JENIS"].astype(str)
    _sa = append1_df[jenis == "SALDO AWAL"]
    if not _sa.empty and {"NAMA RESTO", "Nama Barang"} <= cols:
        # v3.10.1 — FIX P0 (bug hunt 1-a/1-c): tanpa filter ini urutan
        # frame (tanggal negatif duluan hasil sort fn_running_stock)
        # membuat "first non-null" memilih ARTIFACT 0.0 di tgl −25..−31,
        # BUKAN nilai SA asli di tanggal 1 → basis t=1 salah 0.0 — LEBIH
        # BURUK dari tanpa peta: nilai 0.0 menopengi fallback SO-lalu
        # yang benar lewat mask sa.notna() di fn_audit.
        _vals = pd.to_numeric(_sa["NILAI"], errors="coerce")
        _keep = _vals.notna() & (_vals != 0)
        _sa = _sa[_keep]
        _vals = _vals[_keep]
        # v3.11.59 — FIX BUG 2: kunci ternormalisasi kanonik (paritas
        # lookup fn_audit._attach_so_kemarin) — bukan RAW astype(str).
        # v3.23.15 — PERF: twin series (paritas per-elemen .map skalar).
        for r, b, v in zip(norm_nama_resto_key_series(
                               _sa["NAMA RESTO"].astype(str)),
                           norm_nama_barang_key_series(
                               _sa["Nama Barang"].astype(str)), _vals):
            if pd.notna(v) and (r, b) not in sa:
                sa[(r, b)] = float(v)
    _bk = append1_df[jenis == "8.BARANG KELUAR"]
    if not _bk.empty and {"NAMA RESTO", "Nama Barang", "Tanggal"} <= cols:
        _t = pd.to_numeric(_bk["Tanggal"], errors="coerce")
        _vals = pd.to_numeric(_bk["NILAI"], errors="coerce").fillna(0.0)
        # v3.10.1 — buang artifact NILAI=0 (idem SA) — angka Σ tak
        # berubah (0 tak menambah), peta memori/loop jauh lebih ramping.
        _keep = (_vals != 0) & _t.notna()
        _bk = _bk[_keep]
        _t = _t[_keep]
        _vals = _vals[_keep]
        # v3.11.59 — FIX BUG 2: idem SA — kunci ternormalisasi kanonik
        # (paritas lookup blok COM fn_audit :872).
        # v3.23.15 — PERF: twin series (paritas per-elemen .map skalar).
        for r, b, t, v in zip(norm_nama_resto_key_series(
                                  _bk["NAMA RESTO"].astype(str)),
                              norm_nama_barang_key_series(
                                  _bk["Nama Barang"].astype(str)),
                              _t, _vals):
            key = (r, b, int(t))
            bk[key] = bk.get(key, 0.0) + float(v)
    return sa, bk


class PipelineStopped(Exception):
    """Raised when user requests stop via UI Stop button."""


def _extract_gis_terima_map(gis_terima_df: "pd.DataFrame | None") -> dict:
    """v3.23.60 — peta PENERIMAAN PEMINDAHAN 42.15 sisi TERIMA
    (Gudang Tujuan → NAMA RESTO) utk bukti diagnosis keterangan
    "Kemungkinan GIS dari Resto Lain" (task §3):
    {(resto_norm, barang_norm, tgl): Σqty} dari frame
    query_4215_gudang_terima (kolom Tanggal · NAMA RESTO · Nama Barang
    · Value).

    - Kunci DINORMALISASI kanonik (paritas _extract_append1_maps
      v3.11.59 / lookup engine — drift ejaan tak bikin miss senyap);
    - baris Value == 0 dibuang (nol bukan bukti — mirror artifact
      filter bk_map v3.10.1);
    - transaksi 42.15 ganda utk pasangan+tanggal sama DIJUMLAHKAN
      (mirror bk_map — agregasi task §1);
    - frame kosong/tanpa kolom → peta kosong (folder Kirim4215 tak
      ada / sheet tak terbaca → diagnosis GIS tidak pernah salah
      tuduh — tanpa bukti).

    HANYA utk keterangan (audit_result['gis_terima_map'] → engine →
    build_keterangan_column) — TIDAK menyentuh angka append1/audit
    (skema pipeline existing utuh)."""
    gis: dict = {}
    if gis_terima_df is None or getattr(gis_terima_df, "empty", True):
        return gis
    cols = set(getattr(gis_terima_df, "columns", []))
    if not {"NAMA RESTO", "Nama Barang", "Tanggal", "Value"} <= cols:
        return gis
    _t = pd.to_numeric(gis_terima_df["Tanggal"], errors="coerce")
    _vals = pd.to_numeric(gis_terima_df["Value"], errors="coerce")
    _keep = (_vals.fillna(0.0) != 0.0) & _t.notna()
    _rows = gis_terima_df[_keep]
    _t = _t[_keep]
    _vals = _vals[_keep]
    # v3.23.15 — PERF: twin series (paritas per-elemen .map skalar)
    for r, b, t, v in zip(
            norm_nama_resto_key_series(_rows["NAMA RESTO"].astype(str)),
            norm_nama_barang_key_series(_rows["Nama Barang"].astype(str)),
            _t, _vals):
        if not r or not b:
            continue
        key = (r, b, int(t))
        gis[key] = gis.get(key, 0.0) + float(v)
    return gis


def run_pipeline(config_path: str = None, verbose: bool = True, stop_event=None):
    """
    Jalankan pipeline lengkap. Return DataFrames (no Excel output).

    Args:
        config_path: Path ke config.json (default: config.json di root project)
        verbose: Print progress
        stop_event: threading.Event — jika set, pipeline akan berhenti di checkpoint
                    berikutnya dengan raise PipelineStopped
                    v3.9.72 (audit 1-d): checkpoint kini JUGA di dalam fase
                    baca file (fn_combine_folder/fn_9901/fn_rekap_mentah/
                    fn_4109 — antar file/sheet), fase Rincian PO & Audit
                    (rincian_po.build_rincian_po, fn_audit.build_audit_
                    from_app + loop baris internal) — bukan lagi 5 titik
                    kasar yang menunggu fase penuh selesai.

    Returns:
        Tuple (append1_df, rincian_po_df, in_detail_df, audit_result)
        v3.4: in_detail_df = detail IN per dokumen (42.05 / 32.24 / 99.01
        + nomor) untuk tab "Rekap Selisih IN".
        v3.6: audit_result = dict {"df": audit_df, "kpi": kpi, "desc": ...}
        — logika macro VBA BuatLaporanDeviasiSampel diaplikasikan ke DATA
        APP (rekap SO + BARANG MASUK + IN per tanggal; sheet '29 Rekap
        Barang Masuk' TIDAK dibaca lagi) + kolom SO & hasil audit di tab
        Rekap Selisih IN.
        v3.9.27: + kunci "df_bulan_ini"/"kpi_bulan_ini"/"desc_bulan_ini" —
        varian audit BULAN BERJALAN SAJA (baris Tanggal negatif dibuang
        sebelum engine; mirror sheet LAPORAN_DEVIASI tgl 1..31) utk mode
        "Hanya Hitung Bulan Ini" tab Rekap Selisih IN (DEFAULT); kunci
        lama tetap varian PENUH (incl. bulan lalu) utk mode "Hitung
        Bulan Lalu + Bulan Ini".
        v3.9.30: Rincian PO 32.43 dibaca SEKALIGUS tanpa filter
        KATEGORI (semua_out) → pasangan ber-status 'Menunggu diproses'
        (extract_po_pending) diteruskan ke KEDUA varian audit sebagai
        penjelas deviasi murni (kolom 'Qty PO Menunggu' + catatan +
        KPI 'dev_murni_po' — lihat fn_audit._apply_po_menunggu).
    v3.9.31: peta KONVERSI SATUAN dari baris IN 42.05+32.24
        (append1 konversi_out — 'Rasio Satuan' + '#Sat. Kirim'/'Satuan')
        → qty PO Menunggu dikonversi ke satuan terkecil (apple-to-apple
        dgn Selisih/Saldo; user: "PO karton vs barang masuk botol tidak
        match waktu cari deviasi murni"; fallback qty as-is + '*').
    v3.9.32: HARGA 41.09 (folder '09.Harga' — Folders.Harga bisa diubah
        user) → audit_result['harga_map'] {barang: (harga, satuan)} +
        audit_result['konversi_map'] (peta rasio v3.9.31) — input mode
        'Nominal (H)' tab Laporan Deviasi (Harga × Qty Deviasi; harga
        dinormalkan ke satuan rekap via peta rasio).
    v3.9.33 — AUDIT FIX (48-b): harga 41.09 dibaca dalam try/except — 1
        file harga rusak kini hanya menonaktifkan peta harga (warning
        log + harga_map kosong), BUKAN menggagalkan seluruh pipeline.
    """
    start_time = time.time()

    # 1. Load config
    if verbose:
        # v3.11.46 — versi build di banner RUNNER: log yang user copy-paste
        # langsung teridentifikasi versinya. Import LAZY saat CALL (app.py
        # hanya lazy-import modul ini di dalam fungsi — import balik di
        # top-level akan membuat cycle saat module load; di sini aman
        # karena run_pipeline hanya dipanggil setelah UI siap).
        # contextlib.suppress(Exception) — banner kosmetik: kegagalan import
        # APAPUN tak boleh menghentikan pipeline (pola app.py _copy_log).
        _BUILD_V = None
        with contextlib.suppress(Exception):
            from src.ui.app import APP_VERSION as _BUILD_V
        print("=" * 60)
        print("  STOCK MONITORING - PIPELINE RUNNER")
        if _BUILD_V:
            print(f"  Build: v{_BUILD_V}")
        print("=" * 60)

    config = Config(config_path)

    if verbose:
        print(f"\n  RootPath: {config.RootPath}")
        print("  Mode: FULL (LightMode dihapus v3.5 — bulan lalu selalu terbaca)")

    # 2. Build Append1 (+ IN detail v3.4)
    if verbose:
        print("\n" + "-" * 60)
        print("  [1/3] Building Append1 (main pipeline)...")
        print("-" * 60)

    in_detail_holder: dict = {}
    rekap_so_holder: dict = {}
    konversi_holder: dict = {}
    # v3.11 — peta SALDO SISTEM 42.17 (folder '6. 42.17') → kolom
    # Sistem tab Deviasi GR/PCS (user: saldo sistem ambil dari file 42.17
    # yang ditarik saat analisa, bukan running-stock akumulasi).
    saldo_sistem_holder: dict = {}
    append1_df = build_append1(config, stop_event=stop_event,
                               in_detail_out=in_detail_holder,
                               rekap_so_out=rekap_so_holder,
                               konversi_out=konversi_holder,
                               saldo_sistem_out=saldo_sistem_holder)

    # FIX: check stop_event after Append1 build
    if stop_event is not None and stop_event.is_set():
        raise PipelineStopped("Pipeline dihentikan oleh user setelah Append1")

    if verbose:
        print(f"\n  Append1 result: {len(append1_df)} rows")
        if not append1_df.empty:
            print(f"  Columns: {list(append1_df.columns)}")

    # 3. Build Rincian PO
    if verbose:
        print("\n" + "-" * 60)
        print("  [2/3] Building Rincian PO...")
        print("-" * 60)

    # v3.9.30 — salinan TANPA filter KATEGORI utk audit PO Menunggu
    # (barang non-DEVIASI-master pun PO-nya ikut terbaca; query utama
    # tab 🛒 Rincian PO tetap terfilter DEVIASI persis mirror M)
    po_semua: dict = {}
    rincian_po_df = build_rincian_po(config, semua_out=po_semua,
                                     stop_event=stop_event)
    po_pending_df = extract_po_pending(po_semua.get("df"))

    # FIX: check stop_event after Rincian PO build
    if stop_event is not None and stop_event.is_set():
        raise PipelineStopped("Pipeline dihentikan oleh user setelah Rincian PO")

    if verbose:
        print(f"\n  Rincian PO result: {len(rincian_po_df)} rows")
        if po_pending_df is not None and not po_pending_df.empty:
            print(f"  PO Menunggu diproses (v3.9.30): {len(po_pending_df)} "
                  f"rows — penjelas deviasi murni di audit")

    in_detail_df = in_detail_holder.get("df")
    if in_detail_df is None:
        in_detail_df = pd.DataFrame()
    if verbose:
        print(f"  IN detail (v3.4): {len(in_detail_df)} rows")

    # v3.10 — basis "SO kemarin" + COM: peta SA 42.17 & BK 42.15 dari
    # append1 + periode data (panjang bulan ASLI — September 30 hari →
    # tak ada tanggal 31; bulan kemarin ikut kalender; user: "Misal bulan
    # ini hanya sampai tanggal 30 maka tidak perlu ada tanggal 31 begitu
    # juga di bulan kemarin").
    saldo_awal_map, bk_map = _extract_append1_maps(append1_df)
    period = detect_data_period(in_detail_df)
    if period is None:
        import datetime as _dt
        _now = _dt.datetime.now()
        period = (_now.year, _now.month)
        # v3.11.50 — FIX audit #3: log warning jelas bila period detection
        # gagal (timestamp None + Nomor regex None) → fallback pakai jam
        # sistem. Bisa mismatch bila user proses data lama di bulan berbeda
        # → auto_bulanan_paths cari file bulan SALAH (current month, bukan
        # data month). User bisa cek data IN / Nomor dokumen utk verifikasi.
        if verbose:
            print(f"  [WARNING] detect_data_period gagal (timestamp & Nomor "
                  f"kode tak terparse) — fallback periode jam sistem: "
                  f"{period[0]:04d}-{period[1]:02d}. Bila data lama, auto-"
                  f"load file deviasi bulan lalu mungkin miss (cari bulan "
                  f"sistem, bukan bulan data). Cek kolom '#Tgl/Jam Pembuatan "
                  f"IT' atau Nomor 'RI.YYYY.MM.' di data IN.")
    month_len, lalu_month_len = month_lengths(period)
    if verbose:
        print(f"  Basis selisih v3.10: SO kemarin (ΔSO − IN) · "
              f"SA {_fmt_int_id(len(saldo_awal_map))} pasangan · "
              f"BK {_fmt_int_id(len(bk_map))} "
              f"baris · periode {period[0]:04d}-{period[1]:02d} "
              f"({month_len} hari; lalu {lalu_month_len} hari)")

    # 4. Audit Rekonsiliasi (v3.6 — dari DATA APP: rekap SO + BM + IN per
    #    tanggal; tanpa sheet '29 Rekap Barang Masuk')
    if verbose:
        print("\n" + "-" * 60)
        print("  [3/3] Audit Rekonsiliasi (logika VBA × data app)...")
        print("-" * 60)
    audit_df, audit_kpi, audit_desc = build_audit_from_app(
        rekap_so_holder.get("df"), in_detail_df,
        po_pending_df=po_pending_df,
        konversi=konversi_holder.get("map"),
        saldo_awal_map=saldo_awal_map,
        bk_map=bk_map,
        period=period,
        stop_event=stop_event)
    # v3.11.28 — nama barang rekap mentah (deviasi weekly) ternormalisasi
    # (strip + upper — konvensi _kat_norm app / append1 LANGKAH 5d),
    # sumber kolom eksak "Di Deviasi Weekly" tab ⚙ Config: membedakan
    # "belum ada di deviasi weekly" dari "tanpa kategori app" (kategori
    # app bisa datang dari master DBS utk barang yang belum direkap).
    _rk = rekap_so_holder.get("df")
    # v3.23.37 — PERF (zero-logic): unique-FIRST sebelum normalisasi —
    # profil 300k: set-comprehension lama memanggil norm_nama_barang_key
    # 74.480× (tiap baris rekap SO); hasil akhirnya sorted(set(...))
    # hanya bergantung nilai UNIK (~puluhan). pd.unique = satu pass hash
    # C-level; hasil set IDENTIK (norm murni terhadap nilai).
    _rekap_barangs = sorted({
        norm_nama_barang_key(b)   # v3.11.35 — kanonik paritas append1
        for b in (pd.unique(_rk["Nama Barang"].astype(str)).tolist()
                  if _rk is not None and "Nama Barang" in
                  getattr(_rk, "columns", []) else [])
        if b.strip() and b.strip().lower() not in ("nan", "none")
    })
    # v3.23.60 — BUKTI GIS 42.15 SISI TERIMA (Gudang Tujuan → resto
    # penerima pemindahan antar-resto) utk diagnosis keterangan
    # "Kemungkinan GIS dari Resto Lain" (task §3). Dibaca SETELAH audit
    # — TIDAK menyentuh angka append1/audit/komponen IN (bukan sumber
    # IN; hanya bukti keterangan). Folder/sheet tak ada → frame kosong
    # → peta kosong (diagnosis GIS tanpa bukti tidak pernah aktif).
    # Degradasi aman: kegagalan baca (header export berubah?) HANYA
    # memperingatkan + peta kosong — pipeline utuh (bukti opsional).
    gis_terima_map: dict = {}
    try:
        _gis_df = query_4215_gudang_terima(config, stop_event=stop_event)
        gis_terima_map = _extract_gis_terima_map(_gis_df)
    except PipelineStopped:
        raise
    except Exception as exc:   # degradasi aman — bukti opsional
        # tag [fn_4215] WARNING — kontrak pola _PIPELINE_WARN_RE
        # (test_ui_redesign §82b-1: pesan TENTANG pembacaan fn_4215
        # sisi terima; format baru wajib tertangkap pola).
        print(f"  [fn_4215] WARNING: baca sisi TERIMA 42.15 gagal "
              f"({exc}) — diagnosis 'Kemungkinan GIS dari Resto Lain' "
              f"jalan tanpa bukti peta ini")
        gis_terima_map = {}
    if verbose:
        print(f"  GIS 42.15 Terima (bukti keterangan): "
              f"{_fmt_int_id(len(gis_terima_map))} pasangan-tanggal")
    audit_result = {"df": audit_df, "kpi": audit_kpi, "desc": audit_desc,
                    # v3.23.60 — peta {(resto, barang, tgl): Σqty}
                    # PENERIMAAN pemindahan 42.15 sisi TERIMA (Gudang
                    # Tujuan → NAMA RESTO) — BUKTI diagnosis keterangan
                    # "Kemungkinan GIS dari Resto Lain" (task §3). Peta
                    # keterangan MURNI: TIDAK masuk append1/pivot/audit
                    # (angka tak tersentuh); audit_result lama/file tanpa
                    # key → engine .get() {} → diagnosis GIS nonaktif
                    # (jangan menuduh tanpa bukti).
                    "gis_terima_map": gis_terima_map,
                    # v3.23.52 — peta {(resto, barang): [nomor PO, ...]}
                    # PO ber-Status 'Menunggu diproses' (Rincian PO 32.43,
                    # SATU mekanisme dgn tab Rekap Selisih IN —
                    # po_menunggu_nomor_map delegasi extract_po_pending +
                    # _po_menunggu_pairs) — diteruskan AppContext → popup
                    # Detail Deviasi GR/PCS baris 'Status Saat Ini'.
                    # PO menunggu = keadaan TERKINI (bukan transaksi
                    # bertanggal) — TIDAK menyentuh audit/baris 4.IN.
                    "po_menunggu_map": po_menunggu_nomor_map(po_pending_df),
                    # v3.10 — panjang bulan asli utk rentang filter view
                    "period": [int(period[0]), int(period[1])],
                    "month_len": int(month_len),
                    "lalu_month_len": int(lalu_month_len),
                    # v3.11 — peta saldo sistem 42.17 (folder '6. 42.17')
                    # utk kolom Sistem tab Deviasi GR/PCS (app meneruskan
                    # ke deviasi_gr_view/deviasi_pcs_view.load_data)
                    "saldo_sistem_map": (saldo_sistem_holder.get("map")
                                         or {}),
                    # v3.11.8 — daftar barang 42.17 bersaldo + kategori
                    # sumbernya (folder '6. 42.17') utk section
                    # Identifikasi Kategori Manual tab ⚙️ Config (user:
                    # "indentifikasi manual sumber nya dari 42.17 dari
                    # folder itu ya"). .get(default) — BUKAN `or` (truth
                    # value DataFrame ambigu; jalur PipelineStopped dini
                    # → key belum ada → default kosong).
                    "kategori_4217_df": (saldo_sistem_holder.get(
                        "kategori_df", pd.DataFrame())),
                    # v3.11.28 — set nama barang deviasi weekly (lihat
                    # blok _rekap_barangs di atas). Jalur stop dini →
                    # holder kosong → list kosong.
                    "rekap_barangs": _rekap_barangs}

    # v3.9.27 — VARIAN KEDUA utk mode "HITUNG BULAN INI SAJA" tab Rekap
    # Selisih IN (user: "pada rekap selisih in bisa mode hitung bulan lalu
    # dan hanya hitung bulan ini. Tapi default hitung bulan ini aja"):
    # baris Tanggal negatif (bulan lalu) dibuang sebelum engine → audit
    # murni bulan berjalan, mirror sheet LAPORAN_DEVIASI (tgl 1..31).
    # Dihitung SEKALI di pipeline; view memilih varian saat mode diubah
    # (tanpa recompute). Kunci "df"/"kpi"/"desc" TETAP varian penuh —
    # pemanggil lama (app.py log + export "Laporan Deviasi (Audit)")
    # tidak berubah.
    audit_df2, audit_kpi2, audit_desc2 = build_audit_from_app(
        rekap_so_holder.get("df"), in_detail_df, po_pending_df=po_pending_df,
        bulan_lalu=False, konversi=konversi_holder.get("map"),
        saldo_awal_map=saldo_awal_map,
        bk_map=bk_map,
        period=period,
        stop_event=stop_event)
    audit_result["df_bulan_ini"] = audit_df2
    audit_result["kpi_bulan_ini"] = audit_kpi2
    audit_result["desc_bulan_ini"] = audit_desc2

    # v3.9.32 — HARGA 41.09 (user: "harga dari file 4109 (41.09) folder
    # 09.Harga [alamat bisa diubah] — kolom harga = Nilai/Kuantitas
    # Saldo Akhir") + peta konversi v3.9.31 → input mode 'Nominal (H)'
    # tab Laporan Deviasi. Folder/sheet diatur config (setdefault).
    # v3.9.33 — AUDIT FIX (48-b): baca harga SETELAH append1+audit selesai
    # — 1 file harga rusak/struktur aneh dulu menggagalkan SELURUH run
    # (hasil append1+audit yang SUDAH dihitung ikut terbuang). Bungkus
    # try/except → log warning + peta harga kosong (mode Nominal (H)
    # menonaktifkan diri dgn anggun; view lain tetap jalan).
    try:
        harga_df = fn_4109(config.folder("Harga"), config.sheet("Harga"),
                           stop_event=stop_event)
        audit_result["harga_map"] = build_harga_map(harga_df)
    except PipelineStopped:
        # v3.9.72 — ⏹ saat baca harga 41.09: teruskan ke checkpoint utama
        # di bawah — JANGAN didegradasi jadi peta harga kosong (Stop =
        # permintaan user, bukan file rusak; jalur degradasi by-design
        # hanya utk kerusakan struktur file)
        raise
    except Exception as e:
        print(f"  [WARNING] Harga 41.09 dilewati: {e}")
        audit_result["harga_map"] = {}
    audit_result["konversi_map"] = konversi_holder.get("map")
    if verbose and audit_result["harga_map"]:
        _nh = len(audit_result["harga_map"])
        print(f"  Harga 41.09 (v3.9.32): {_fmt_int_id(_nh)} barang — mode "
              f"Nominal "
              f"(H) siap (Harga × Qty Deviasi)")
    if verbose:
        n_neg = (pd.to_numeric(audit_df["Tanggal"], errors="coerce") < 0
                 ).sum() if not audit_df.empty else 0
        print(f"  Audit (mode Bulan Ini): {len(audit_df2)} rows "
              f"(varian penuh {len(audit_df)} rows, "
              f"{int(n_neg)} baris bulan lalu)")

    if stop_event is not None and stop_event.is_set():
        raise PipelineStopped("Pipeline dihentikan oleh user setelah Audit")

    if verbose:
        k = audit_kpi
        print(f"  Audit: {len(audit_df)} rows | OK {_fmt_int_id(k['ok'])} | "
              f"Cut-off {_fmt_int_id(k['cutoff'])} | "
              f"Valid {_fmt_int_id(k['omit'])} | "
              f"Deviasi Murni {_fmt_int_id(k['deviasi_murni'])} | "
              f"Sisa Gantung {_fmt_int_id(k['deviasi_qty'])}")
        if k.get("dev_murni_po", 0):
            print(f"  Deviasi Murni ber-PO Menunggu (v3.9.30): "
                  f"{_fmt_int_id(k['dev_murni_po'])} baris — explainable, "
                  f"sisanya perlu audit fisik")
        _km31 = konversi_holder.get("map") or {}
        if _km31.get("n_rasio"):
            print(f"  Konversi satuan PO (v3.9.31): peta "
                  f"{_fmt_int_id(_km31['n_rasio'])} rasio / "
                  f"{_fmt_int_id(_km31['n_barang'])} barang — qty PO "
                  f"Menunggu tampil satuan terkecil")

    elapsed = time.time() - start_time
    if verbose:
        print(f"\n{'=' * 60}")
        print(f"  SELESAI dalam {elapsed:.1f} detik")
        print(f"  Append1: {len(append1_df)} rows | Rincian PO: {len(rincian_po_df)} rows"
              f" | IN detail: {len(in_detail_df)} rows"
              f" | Audit: {len(audit_df)} rows")
        print(f"{'=' * 60}")

    return append1_df, rincian_po_df, in_detail_df, audit_result


if __name__ == "__main__":
    # CLI mode — just run pipeline and print summary
    import argparse
    parser = argparse.ArgumentParser(description="Stock Monitoring Pipeline")
    parser.add_argument("--config", default=None, help="Path ke config.json")
    args = parser.parse_args()

    try:
        append1_df, rincian_po_df, in_detail_df, audit = run_pipeline(
            config_path=args.config)
        print(f"\nAppend1: {len(append1_df)} rows")
        print(f"Rincian PO: {len(rincian_po_df)} rows")
        print(f"IN detail: {len(in_detail_df)} rows")
        print(f"Audit: {len(audit['df'])} rows — {audit['kpi']}")
    except Exception as e:
        print(f"\n[ERROR] {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
