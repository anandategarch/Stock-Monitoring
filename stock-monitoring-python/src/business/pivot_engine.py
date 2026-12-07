"""pivot_engine.py — PivotEngineMixin: engine KOMPUTASI murni (v3.23.0 — DECOUPLING P1).

Ekstraksi VERBATIM dari ``PivotTableView`` (src/ui/pivot_view.py) —
formula TIDAK ditulis ulang: potongan source dipindah apa adanya.
class Tk lama MEWARIS Mixin ini (definisi tunggal — tidak ada duplikasi),
UI PySide6 mengimpor Mixin langsung (berhenti impor class widget Tk).
Kontrak atribut duck-typed: instance Tk & Qt sama-sama menyediakan
atribut instance yang dirujuk method (terbukti jalan duck-typed sejak
v3.21.0; daftar lengkap di laporan ekstraksi tools/).
"""
from __future__ import annotations

__all__ = ["PivotEngineMixin"]
from typing import ClassVar

import numpy as np
import pandas as pd

from .widgets_base import (
    filter_disp_mask,
    fmt_int_id,
    kategori_match_mask,
    zero_row_filter_message,
)

# v3.23.5 — AUDIT FIX 1-c#8 (deep audit): ambang heatmap growth KANONIK
# (dulu hanya konstanta mati di ui/pivot_view.py — nilai hardcode di
# _growth_heat_tag; mengubah konstanta tanpa efek).
GROWTH_HEAT_EDGES = (5.0, 25.0, 100.0)

# v3.23.21 — BASIS PEMBANDING 10.% Growth Deviasi (user: "saat ini
# growth deviasi hanya membandingkan hari kemarin sekarnag bisa gak
# dibandingkan dengan rata rata atau median absolute dari data deviasi
# nya? supaya aku bisa tau growth harian nya punya trend naik atau
# turun"): 'kemarin' = rumus v3.17.1 UTUH (Dev(t) vs Dev(t−1) absolut
# penuh — default & satu-satunya sebelum versi ini); 'mean' / 'median'
# = pembanding STATISTIK atas |Dev| seluruh tanggal matrix — tanda
# positif = hari itu DI ATAS baseline (deviasi membesar dari tipikal)
# dan rentang ber-tanda-positif berurutan = trend naik; negatif
# berurutan = trend turun. Validasi: nilai tak dikenal → 'kemarin'
# (state Tk lama tanpa key aman).
# v3.23.23 — 'tgl1' = pembanding |Dev| TANGGAL 1 BULAN KOLOM (user:
# "grwot deviasi hitun dari tgl 1") — tiap tanggal dibandingkan ke
# |Dev| tgl 1 bulannya sendiri: tanda + = deviasi membesar SEJAK AWAL
# BULAN (bukan cuma vs hari sebelumnya); blok bulan-lalu (tanggal
# negatif) memakai tanggal TERAWAL blok itu (≈ tgl 1 bulan lalu dalam
# data); tanggal 1 tak ada → tanggal terawal bulan itu; tgl 1 itu
# sendiri → 0,0% (kolom pertama TAK lagi kosong). Default UI Qt =
# tgl1; default engine (key absen/invalid) TETAP 'kemarin' (zero-
# regression jalur Tk lama & snapshot tanpa key).
GROWTH_BASIS_CHOICES = ("kemarin", "tgl1", "mean", "median")


class PivotEngineMixin:
    """Engine pivot (matrix per resto/tanggal + % growth + heatmap + COM) — ekstraksi verbatim dari PivotTableView Tk; dipakai Tk & Qt."""

    # v3.23.5 — alias kelas → konstanta modul GROWTH_HEAT_EDGES (dibaca
    # ui/pivot_view.py; _growth_heat_tag staticmethod membaca modul).
    GROWTH_HEAT_EDGES = GROWTH_HEAT_EDGES

    # Metric order — fixed (identik versi lama):
    # v3.17.0 — + "10.% Growth Deviasi" (user: "ada row baru yaitu 10.%
    # Growth Deviasi. Datanya diambil dari row 3.Deviasi ... untuk tau
    # berapa persen kenaikan deviasi per tanggal nya") — baris METRIK
    # hasil-derivat (sama pola dgn 6.PEMAKAIAN (COM)): nilai dihitung
    # on-the-fly di _compute_payload dari baris 3.DEVIASI, hanya mode
    # 📅 TANGGAL (growth vs kolom tanggal SEBELUMNYA tak bermakna di
    # mode resto tanpa urutan kronologis).
    METRICS = [
        "SALDO AWAL", "1.SO", "2.SALDO AKHIR", "3.DEVIASI",
        "4.IN", "5.BARANG MASUK", "6.PEMAKAIAN (COM)",
        "7.Selisih IN", "8.BARANG KELUAR", "9.ACR",
        "10.% Growth Deviasi",
    ]

    # Soft pastel background per metric (identik versi lama)
    METRIC_BG = {
        "SALDO AWAL": "#F5F5F5",
        "1.SO": "#F0F4FA",
        "2.SALDO AKHIR": "#F2F8EE",
        "3.DEVIASI": "#FDF6E3",
        "4.IN": "#FFFBE6",
        "5.BARANG MASUK": "#EEF7EC",
        "6.PEMAKAIAN (COM)": "#E8E0F0",
        "7.Selisih IN": "#FCEEE8",
        "8.BARANG KELUAR": "#FFF0E0",
        "9.ACR": "#F8F0F0",
        "10.% Growth Deviasi": "#E8F6F3",
    }

    GROWTH_HEAT_BG: ClassVar[dict[str, str]] = {
        "hm_pos_1": "#FFEBEE", "hm_pos_2": "#FFCDD2",
        "hm_pos_3": "#EF9A9A", "hm_pos_4": "#E57373",
        "hm_neg_1": "#E8F5E9", "hm_neg_2": "#C8E6C9",
        "hm_neg_3": "#A5D6A7", "hm_neg_4": "#81C784",
    }

    def _compute_payload(self, st: dict) -> dict:
        """Compute pivot + siapkan baris tree (pure pandas, thread-safe).

        v3.9.2: payload juga membawa:
        - red_cells : [(iid, col)] — cell minus (< 0) + Selisih IN ≠ 0 →
          dipasang tag PER-CELL 'neg_cell' di main thread setelah insert
          (minus merah per CELL, bukan per baris — permintaan user).
        - rows_data : [(iid, label, is_item, metric, vals-float)] — data
          mentah utk tombol 💾 Export Excel sesuai tampilan.
        - filters  : snapshot filter aktif (resto/source/kategori/tgl/mode).
        """
        # v3.23.5 — AUDIT FIX 1-c#6 (defensive): list SEGAR per return
        # — dulu semua jalur kosong berbagi objek list template yang
        # sama (aliasing laten bila konsumen memutasi). + heat_cells
        # (dulu absen dari template kosong).
        def _empty_payload(status: str = "Belum ada data.",
                           filtered: int = 0) -> dict:
            return {"columns": [], "col_kind": st["mode"], "items": [],
                    "kpi": (0, 0, 0), "status": status,
                    "filtered_rows": filtered, "red_cells": [],
                    "rows_data": [], "heat_cells": {},
                    "filters": dict(st)}
        df = self.data
        if df is None or df.empty:
            return _empty_payload()

        # v3.9.13: seleksi kosong (set()) = 0 baris (semantik Excel) —
        # dulu truthiness menelan set() sebagai "tanpa filter".
        # v3.16.0 — FIX (audit V3 P-2): mask label-ATAU-mentah (parity
        # _cascade_frame — popup ⧩ meng-emit label tampilan).
        if st["name_selected"] is not None and "Nama Barang" in df.columns:
            df = df[filter_disp_mask(df["Nama Barang"].astype(str),
                                     st["name_selected"])]
        if st["resto"] and st["resto"] != "(All)" and \
                "NAMA RESTO" in df.columns and st["mode"] == "tanggal":
            df = df[df["NAMA RESTO"].astype(str) == st["resto"]]
        if st["source"] and st["source"] != "(All)" and \
                "SOURCE KIRIMAN" in df.columns:
            df = df[df["SOURCE KIRIMAN"].astype(str) == st["source"]]
        if st["kategori"] and st["kategori"] != "(All)" and \
                "KATEGORI" in df.columns:
            # v3.9.44 — passthrough barang tanpa kategori master (mirror
            # titik _col_values di atas — kategori_blank_mask).
            # v3.9.45 — passthrough HANYA seleksi default 'Deviasi';
            # seleksi eksplisit lain STRICT; KATEGORI_BLANK_LABEL
            # khusus baris tanpa kategori master (mirror _col_values).
            # v3.23.5 — AUDIT FIX 1-a#6 (konsistensi): rantai lokal
            # diganti kategori_match_mask KANONIK (semantik cabang
            # identik — blank-label / filter-mask gabungan / passthrough
            # / exact — kini juga case/whitespace-insensitive; seleksi
            # combobox = nilai data persis → hasil identik).
            _km = kategori_match_mask(df["KATEGORI"], st["kategori"])
            if _km is not None:
                df = df[_km]

        # FIX 6c-01 — snapshot df PRA-filter-rentang (kartu name/resto/
        # source/kategori tetap berlaku): matrix COM dihitung dari tanggal
        # PENUH lalu di-slice ke rentang tampilan — mirror
        # laporan_deviasi_view._compute_com_matrix (so.shift(1) atas matrix
        # penuh). Tanpa ini SO(t−1)/SA di luar rentang hilang → base kolom
        # PERTAMA rentang = 0 → COM minus palsu (mis. rentang 4..6 → COM(4)
        # '(5)' padahal oracle '5') + total COM salah → baris COM bisa
        # lenyap senyap di ☑ hide-empty.
        # S-14 DITOLAK (false positive — bug hunt 1-d): filter name/resto/
        # source/kategori MEMANG harus mempengaruhi COM — kolom COM tampil
        # di samping baris pivot TER-SCOPE filter itu (regresi 6c-01:
        # matrix dari self.data tak-terfilter menjumlahkan SEMUA resto →
        # nilai COM 3× ≠ oracle per-resto di bawah filter resto). Yang
        # dijamin kebal-filter hanyalah RENTANG TANGGAL — sudah oleh
        # snapshot pra-filter-rentang ini.
        df_predate = df
        # rentang tanggal berlaku untuk kedua mode — T-7: mask KRONOLOGIS
        # (between numerik membuang hari 26•..31• saat start=−25: di blok
        # negatif urutan numerik = kronologis TERBALIK; mirror tgl_range_mask
        # export_sheets v3.11.1 / in_selisih). st["tgl_*"] sudah terurut
        # kronologis oleh swap _filter_state. Lazy import anti-circular
        # (export_sheets → PivotTableView).
        if "Tanggal" in df.columns and not df.empty:
            from .export_sheets import tgl_range_mask
            df = df[tgl_range_mask(df["Tanggal"], st["tgl_start"],
                                   st["tgl_end"])]

        if df.empty:
            # v3.9.68 — TRI-STATE (audit eksternal T1): seleksi #0
            # KOSONG = filter aktif 0 baris — pesan jujur + cara keluar
            # (bukan pesan generik "Tidak ada data setelah filter.").
            return _empty_payload(
                zero_row_filter_message(
                    {"Nama Barang": st.get("name_selected")})
                or "Tidak ada data setelah filter.", len(df))

        mode = st["mode"]
        hide_empty = st["hide_empty"]
        # v3.23.21 — basis pembanding baris 10.% Growth Deviasi:
        # default 'kemarin' = perilaku v3.17.1 UTUH (state tanpa key —
        # jalur Tk lama & default Qt — identik); 'mean'/'median' =
        # pembanding statistik |Dev| (lihat _compute_growth_vs_baseline).
        _gbasis = str(st.get("growth_basis") or "kemarin")
        if _gbasis not in GROWTH_BASIS_CHOICES:
            _gbasis = "kemarin"

        # v3.11.59 — FIX (audit 3-a #1/#2): pivot mode TANGGAL dibangun
        # TANPA fill_value dulu (NaN = sel tanpa baris asli) — dibutuhkan
        # _compute_com utk semantik presence-aware base SO(t−1)/SA(1)/SO
        # penutupan (mirror deviasi_popup._compute_com_series). Pivot
        # DISPLAY = pivot_raw.fillna(0) — identik sel-per-sel dgn
        # fill_value=0 lama (diverifikasi pandas 2.2.3: DataFrame.equals
        # True; kolom & dtype sama) → baris metric NON-COM tak berubah
        # + tanpa biaya pivot_table ekstra. Mode resto (tanpa baris COM)
        # tetap fill_value=0.
        pivot_raw = None
        try:
            if mode == "resto":
                pivot = df.pivot_table(
                    index=["Nama Barang", "JENIS"],
                    columns="NAMA RESTO",
                    values="NILAI",
                    aggfunc="sum",
                    fill_value=0,
                )
            else:
                pivot_raw = df.pivot_table(
                    index=["Nama Barang", "JENIS"],
                    columns="Tanggal",
                    values="NILAI",
                    aggfunc="sum",
                )
                # v3.23.5 — AUDIT FIX 1-c#7: infer_objects usai fillna
                # (pandas 2.2 FutureWarning downcasting object —
                # perilaku identik, bersih di bawah
                # future.no_silent_downcasting).
                pivot = pivot_raw.fillna(0).infer_objects(copy=False)
        except Exception as e:
            return _empty_payload(f"Error pivot: {e}")

        if pivot.empty:
            return _empty_payload("Tidak ada data setelah pivot.",
                                  len(df))

        # v3.6: urut KRONOLOGIS — hari negatif (bulan lalu) diurut -25 → -31
        # lalu 1..31 (ascending naif meletakkan -31 sebelum -25 = terbalik;
        # juga membuat 6.PEMAKAIAN (COM) salah ambil SO hari-sebelumnya)
        def _chrono(v):
            try:
                iv = int(v)
                return (0, -iv) if iv < 0 else (1, iv)
            except (TypeError, ValueError):
                return (2, str(v))

        col_keys = sorted(pivot.columns.tolist(), key=_chrono)

        def _col_id(c) -> str:
            # v3.16.0 — FIX (audit V3 P-9): id kolom tree DETERMINISTIK —
            # label float utuh (Tanggal float64 dari pivot_table) jangan
            # jadi '25.0' (id kolom, red_cells, heading sort parser);
            # dipakai BERSAMA oleh columns + red_cells supaya apply_cell_
            # tag tetap cocok.
            try:
                if isinstance(c, float) and c == int(c):
                    return str(int(c))
            except (TypeError, ValueError, OverflowError):
                pass
            return str(c)

        columns = [_col_id(c) for c in col_keys]
        # v3.23.5 — AUDIT FIX 1-c#4 (defensive): id kolom duplikat
        # (Tanggal campuran int -25 & string '-25') membuat red_cells/
        # heat_cells ambigu & heading dobel — pipeline selalu koersi
        # Tanggal Int64 (append1 LANGKAH 10), ini jalur data-kotor;
        # duplikat diberi suffix pembanding.
        _seen_cols: dict[str, int] = {}
        for _ci, _cid in enumerate(columns):
            if _cid in _seen_cols:
                _seen_cols[_cid] += 1
                columns[_ci] = f"{_cid}'{_seen_cols[_cid]}"
            else:
                _seen_cols[_cid] = 0
        # v3.16.0 — FIX (audit V3 P-9): sorted TANPA key meledak pada nama
        # barang campuran int+str (TypeError '<' not supported) → seluruh
        # tab pivot mati utk data itu; key=str stabil (identik utk data
        # semua-string).
        items = sorted(pivot.index.get_level_values("Nama Barang")
                       .unique().tolist(), key=lambda x: str(x))

        metrics = list(self.METRICS)
        if mode == "resto":
            # COM & % Growth Deviasi adalah metric harian (urutan
            # tanggal) — hanya relevan di mode Tanggal
            metrics = [m for m in metrics if m not in
                       ("6.PEMAKAIAN (COM)", "10.% Growth Deviasi")]
        # v3.11.40 — SALDO AWAL DIHIDDEN dari tampilan pivot (user: "Saldo
        # awal di pivot tabel hide aja"). Baris tetap ADA di pivot DataFrame
        # internal (dasar base COM tanggal 1 — _compute_com get_series
        # "SALDO AWAL" tetap membacanya); hanya tidak ditampilkan sebagai
        # baris metric di tree. Filter di sini (bukan di METRICS konstanta)
        # supaya COM computation tak tersentuh + reversible.
        metrics = [m for m in metrics if m != "SALDO AWAL"]

        # FIX 6c-01 — matrix COM PENUH (hanya bila rentang memotong sisi
        # KIRI data — tgl_start KRONOLOGIS > tanggal minimum; rentang
        # penuh dari batas kiri tak memotong konteks SO(t−1)/SA). Pivot
        # atas df PRA-filter-rentang (semua JENIS, superset kolom rentang)
        # → _compute_com per item atas full_keys (rantai so_prev + SA(1)
        # persis laporan) → baris display memakai slice col_keys.
        # S-14 DITOLAK (lihat catatan df_predate) — guard 6c-01 asli
        # dipulihkan, kini KRONOLOGIS (dulu numerik: utk tanggal negatif
        # arahnya TERBALIK — start=-26 vs tmin=-25 lolos padahal rentang
        # kronologis memotong hari 25•).
        com_full = None
        growth_full = None
        if mode == "tanggal" and "Tanggal" in getattr(
                df_predate, "columns", []) and not df_predate.empty:
            _tall = pd.to_numeric(df_predate["Tanggal"], errors="coerce")
            # v3.23.5 — AUDIT FIX 1-c#1 (deep audit): minimum
            # KRONOLOGIS, bukan numerik — min() numerik di blok negatif
            # (-31) adalah hari TERAKHIR bulan lalu (kronologis
            # TERBELAKANG di blok negatif), bukan hari terawal data:
            # rentang mulai 26• (start=-26) dulu tak memicu matrix
            # penuh pra-rentang → growth/COM kolom pertama KOSONG
            # padahal konteks 25• tersedia (kontrak v3.17.0). Default
            # -25 & start positif tak terpengaruh.
            _cmin = None
            for _v in _tall.dropna().unique():
                _ck = _chrono(_v)
                if _cmin is None or _ck < _cmin:
                    _cmin = _ck
            # v3.23.24 — AUDIT (deep) FIX: basis statistik (mean/
            # median/tgl1) membangun matrix PENUH juga saat rentang
            # mulai TEPAT DI TEPI KIRI data — dulu fallback menghitung
            # baseline |Dev| atas kolom TAMPILAN saja, sehingga rentang
            # yang dipotong kanan (tgl_end < data terakhir) mengubah
            # baseline mean/median diam-diam, melanggar jaminan
            # "baseline seluruh tanggal" (v3.23.21 + note export
            # 'baseline seluruh tanggal'). 'tgl1' sendiri tak peka
            # pemotongan kanan (baseline = tanggal TERAWAL) tapi ikut
            # jalur sama supaya konsisten. 'kemarin': perilaku lama
            # utuh (matrix penuh hanya bila tgl_start > data terawal —
            # tepi kiri tak punya t−1, fallback identik).
            if _cmin is not None and (
                    _chrono(st["tgl_start"]) > _cmin
                    or _gbasis != "kemarin"):
                try:
                    # v3.11.59 — FIX (audit 3-a): TANPA fill_value — NaN
                    # = sel tanpa baris asli (presence utk _compute_com;
                    # pivot_full HANYA dipakai matrix COM, bukan display).
                    pivot_full = df_predate.pivot_table(
                        index=["Nama Barang", "JENIS"],
                        columns="Tanggal",
                        values="NILAI",
                        aggfunc="sum",
                    )
                    if not pivot_full.empty:
                        full_keys = sorted(pivot_full.columns.tolist(),
                                           key=_chrono)
                        com_full = {
                            item: self._compute_com(
                                pivot_full, item, full_keys)
                            for item in pivot_full.index.get_level_values(
                                "Nama Barang").unique().tolist()
                        }
                        # v3.17.0 — 10.% Growth Deviasi dari matrix PENUH
                        # pra-rentang (mirror COM 6c-01): Dev(t−1) utk
                        # kolom PERTAMA rentang tetap tersedia bila tgl
                        # sebelum rentang ada di data.
                        # v3.23.21 — basis statistik (mean/median)
                        # memakai matrix PENUH yang sama: baseline |Dev|
                        # dihitung atas SELURUH tanggal data (stabil —
                        # tak berubah saat rentang tampilan digeser;
                        # baris display memakai slice col_keys).
                        growth_full = {
                            item: (
                                self._compute_growth(
                                    pivot_full, item, full_keys)
                                if _gbasis == "kemarin"
                                else self._compute_growth_vs_baseline(
                                    pivot_full, item, full_keys, _gbasis))
                            for item in pivot_full.index.get_level_values(
                                "Nama Barang").unique().tolist()
                        }
                except (TypeError, ValueError):
                    com_full = None   # fallback: jalur lama (pivot rentang)
                    growth_full = None

        tree_items = []
        rows_data = []          # v3.9.2 — data mentah utk export
        red_cells = []          # v3.9.2 — cell minus (per-cell merah)
        # v3.17.1 — HEATMAP growth: tag heat → [(iid, col_id)] — dipasang
        # per-tag lewat apply_cell_tag di render_done (mirror pola
        # red_cells; dikunci per payload supaya render baru tak membawa
        # bucket basi).
        heat_cells: dict[str, list] = {}
        n_rows = 0
        n_items_shown = 0
        empty_series = pd.Series({c: 0 for c in col_keys})
        for item in items:
            item_iid = f"item_{n_items_shown}"
            child_rows = []
            item_rows_data = []
            # v3.2: SATU .loc per item (DataFrame metric×kolom) — bukan
            # satu .loc per (item × metric) — 10× lebih sedikit lookup
            try:
                item_grp = pivot.loc[item]
            except KeyError:
                item_grp = None
            for metric in metrics:
                if mode == "tanggal" and metric == "6.PEMAKAIAN (COM)":
                    # FIX 6c-01 — COM dari matrix PENUH di-slice ke rentang
                    # tampilan (SO(t−1)/SA di luar rentang tetap dipakai;
                    # col_keys ⊆ full_keys karena pivot rentang = subset
                    # tanggal df_predate). Fallback jalur lama bila matrix
                    # penuh tak tersedia.
                    if com_full is not None and item in com_full:
                        # v3.11.59 — FIX (audit 3-a): TANPA fillna(0.0)
                        # — kolom tanpa SO terekam kini NaN → tampil
                        # kosong (mirror deviasi_popup), bukan '-' (0
                        # palsu dari base-0 garbage).
                        row_data = com_full[item].reindex(col_keys)
                    else:
                        # v3.11.59 — FIX (audit 3-a): fallback kini juga
                        # presence-aware — pivot_raw (tanpa fill), bukan
                        # pivot display yang 0-terisi.
                        row_data = self._compute_com(
                            pivot_raw if pivot_raw is not None else pivot,
                            item, col_keys)
                elif mode == "tanggal" and metric == "10.% Growth Deviasi":
                    # v3.17.1 — RUMUS ABSOLUT PENUH (validasi user: "Jika
                    # menggunakan rumus absolut penuh Growth =
                    # (|Dev_sekarang| − |Dev_sebelumnya|) /
                    # |Dev_sebelumnya| × 100%" — kolom 2/5/7/10/11/13/15
                    # salah tanda dgn rumus lama ber-numerator ASLI):
                    # (|Dev(t)| − |Dev(t−1)|) ÷ |Dev(t−1)| × 100 — KEDUA
                    # sisi di-ABSOLUT; arah murni dari MAGNITUDO deviasi
                    # (naik/turun-nya |Dev|), BUKAN selisih data asli
                    # ber-tanda (rumus lama membalik tanda saat baseline
                    # minus ↔ positif: dev −41.447 → +3.044,5 dulu +107,3%
                    # [sign numeratur asli], seharusnya −92,7% [magnitudo
                    # 41.447 → 3.044,5 = turun]). Matrix PENUH pra-rentang
                    # utk Dev(t−1) kolom pertama (mirror COM 6c-01);
                    # fallback jalur rentang.
                    # v3.23.21 — basis statistik (mean/median): pembanding
                    # = MEAN/MEDIAN |Dev| seluruh tanggal (lihat
                    # _compute_growth_vs_baseline) — arah tetap dari
                    # MAGNITUDO; kolom PERTAMA tetap terhitung (baseline
                    # tak butuh t−1).
                    if growth_full is not None and item in growth_full:
                        row_data = growth_full[item].reindex(col_keys)
                    elif _gbasis == "kemarin":
                        row_data = self._compute_growth(
                            pivot_raw if pivot_raw is not None else pivot,
                            item, col_keys)
                    else:
                        row_data = self._compute_growth_vs_baseline(
                            pivot_raw if pivot_raw is not None else pivot,
                            item, col_keys, _gbasis)
                elif item_grp is not None:
                    try:
                        row_data = item_grp.loc[metric]
                    except KeyError:
                        row_data = empty_series
                else:
                    row_data = empty_series

                # v3.9.69 — P1.1 (audit eksternal ke-2): semantik
                # "kosong" = SEMUA sel baris 0/kosong — BUKAN "total ≤ 0"
                # (dulu baris cancel-out (−5,−2,−3) & total +10/−10 ikut
                # tersembunyikan padahal deviasi negatif justru sinyal
                # penting; audit: "perilaku terbukti + tes bisa lulus
                # walau perilaku bisnis diragukan" — kini baris tampil
                # bila ada SATU sel bernilai ≠ 0, termasuk negatif).
                try:
                    vals = pd.to_numeric(row_data, errors="coerce")\
                        .fillna(0)
                    if hide_empty and not bool(vals.ne(0).any()):
                        continue  # baris SEMUA sel nol/kosong → sembunyikan
                except Exception:
                    if hide_empty:
                        continue  # baris tak terbaca angka → kosongkan

                tags = self._compute_row_tags(metric, item, row_data,
                                              col_keys)
                # v3.17.0 — baris 10.% Growth Deviasi diformat PERSEN
                # ('+12,5%' / '−8,3%' gaya tanda — konvensi persen
                # nominal_common.fmt_pct_cell), bukan format angka
                # ribuan/parentesis baris metric lain.
                fmt_fn = (self._format_pct
                          if metric == "10.% Growth Deviasi"
                          else self._format_num)
                values = [fmt_fn(row_data.get(c, 0)) for c in col_keys]
                iid = f"{item_iid}_{self._metric_tag(metric)}"
                child_rows.append((
                    item_iid, iid,
                    {"text": metric, "values": values, "tags": tags,
                     "open": False}))

                # v3.9.2 — nilai mentah utk export + cell minus per-cell
                raw_vals = []
                for c in col_keys:
                    v = row_data.get(c, 0)
                    try:
                        v = float(v)
                    except (TypeError, ValueError):
                        v = 0.0
                    # v3.16.0 — FIX (audit V3 P-10): NaN (baris COM tanpa
                    # SO terekam — presence-aware v3.11.59) TIDAK lagi
                    # dipaksa 0.0 → export menulis sel KOSONG (bukan 0
                    # palsu — parity tampilan _format_num ''); writer
                    # display export_sheets kini NaN-safe (audit V3 X-2).
                    # Baris pivot non-COM tak pernah NaN (fill 0) — guard
                    # notna di bawah tetap aman utk kedua jalur.
                    raw_vals.append(v)
                    # v3.17.1 — baris growth: minus TIDAK lagi dimerahkan
                    # per-cell (red text di atas heat HIJAU = tabrakan
                    # warna; semantik naik/turun kini dibawa HEATMAP bg +
                    # tanda ± tetap terbaca di teks sel) — hanya baris
                    # metric lain yang tetap merah per-cell.
                    _is_growth = metric == "10.% Growth Deviasi"
                    if self._cell_tags and not pd.isna(v) and (
                            (v < 0 and not _is_growth)
                            or (metric == "7.Selisih IN" and v != 0)):
                        red_cells.append((iid, _col_id(c)))
                    # v3.17.1 — HEATMAP growth per-sel: bucket bg dari
                    # MAGNITUDO growth (merah=naik/hijau=turun; sel 0 /
                    # NaN / kolom pertama → None → tetap bg pastel baris).
                    if _is_growth:
                        _heat = self._growth_heat_tag(v)
                        if _heat:
                            heat_cells.setdefault(_heat, []).append(
                                (iid, _col_id(c)))
                # v3.23.5 — AUDIT FIX 1-c#2 (deep audit): baris anak
                # di-BUFFER — parent item di-emit SEBELUM anaknya di
                # rows_data (dulu anak menempel SEBELUM header item →
                # export Excel menampilkan nama barang SETELAH 10 baris
                # metricnya; tree_items sudah benar urutnya).
                item_rows_data.append(
                    (iid, metric, False, metric, raw_vals))

            if not child_rows:
                continue  # item tanpa metric bernilai → sembunyikan parent

            tree_items.append(("", item_iid,
                               {"text": item,
                                "values": ["" for _ in columns],
                                "tags": ("item_header",), "open": True}))
            rows_data.append((item_iid, item, True, None, None))
            rows_data.extend(item_rows_data)
            tree_items.extend(child_rows)
            n_items_shown += 1
            n_rows += 1 + len(child_rows)

        kpi = (n_items_shown, len(columns), n_rows)
        status = (
            f"{n_items_shown} barang × {len(columns)} "
            f"{'resto' if mode == 'resto' else 'tanggal'} = {n_rows} baris · "
            f"terfilter {fmt_int_id(len(df))}/{fmt_int_id(len(self.data))} "
            f"baris")  # FIX C-10: 'rows' EN + koma ribuan EN → ID
        # v3.23.21 — transparansi basis growth di status (user tahu
        # pembanding aktif baris 10.% Growth Deviasi; default kemarin
        # TIDAK menambah segmen — string status lama identik).
        # v3.23.23 — 'tgl1' → segmen "growth vs tgl 1".
        if mode == "tanggal" and _gbasis != "kemarin":
            status += (" · growth vs tgl 1" if _gbasis == "tgl1" else
                       (" · growth vs rata-rata |Dev|" if _gbasis == "mean"
                        else " · growth vs median |Dev|"))
        return {"columns": columns, "col_kind": mode, "items": tree_items,
                "kpi": kpi, "status": status, "filtered_rows": len(df),
                "red_cells": red_cells, "rows_data": rows_data,
                "heat_cells": heat_cells, "filters": dict(st)}

    def _compute_row_tags(self, metric: str, item: str, row_data: pd.Series,
                          tanggals: list) -> tuple:
        """Conditional formatting rules.

        v3.9.2 — PER-CELL (Tk 9): minus dimerahkan PER CELL via tag
        'neg_cell' (dipasang di _render_payload), sehingga baris TIDAK
        lagi memerah satu baris penuh:
        - 'negative' per-baris      → TIDAK dipakai (fallback Tk 8 saja)
        - 'deviasi_row' selalu merah → TIDAK dipakai (bg metric tetap)
        - 'selisih_anomaly' fg+bg   → bg saja ('selisih_anomaly_bg');
          font merah dipasang per-cell pada nilai ≠ 0.
        """
        # v3.23.5 — AUDIT FIX 1-c#5 (deep audit): koersi numerik guard
        # — nilai string yang lolos pivot_table (grup satu-elemen) dulu
        # TypeError '<' str vs int DI LUAR try/except pivot → seluruh
        # tab mati; pipeline selalu koersi NILAI numeric, ini jalur
        # defensif data kotor.
        def _num(v):
            try:
                v = float(v)
            except (TypeError, ValueError):
                return None
            return v if pd.notna(v) else None

        has_negative = any(
            ((_num(row_data.get(t, 0)) or 0) or 0) < 0 for t in tanggals
        )

        if metric == "4.IN":
            return ("in_row",)
        if metric == "5.BARANG MASUK":
            return ("bm_row",)
        if metric == "7.Selisih IN":
            has_nonzero = any(row_data.get(t, 0) != 0 for t in tanggals)
            if has_nonzero:
                # v3.9.2: bg saja — font merah per-cell (lihat _render)
                if self._cell_tags:
                    return ("selisih_anomaly_bg",)
                return ("selisih_anomaly",)
            return (self._metric_tag(metric),)
        if metric == "3.DEVIASI":
            # v3.9.2: minus per-cell (baris tidak selalu merah lagi)
            if self._cell_tags:
                return (self._metric_tag(metric),)
            return ("deviasi_row",)
        if has_negative:
            if self._cell_tags:
                return (self._metric_tag(metric),)
            return ("negative", self._metric_tag(metric))
        return (self._metric_tag(metric),)

    # =========================================================================
    # HELPERS (identik versi lama)
    # =========================================================================
    @staticmethod
    def _metric_tag(metric: str) -> str:
        # v3.17.0 — '%' ikut disanitasi (label "10.% Growth Deviasi" —
        # tag/iid Tk bebas karakter aneh; sanitasi ekstra zero-risk utk
        # metric yang memuat '%').
        return (metric.lower().replace(" ", "_").replace(".", "_")
                .replace("-", "_").replace("%", "_"))

    @staticmethod
    def _format_num(val) -> str:
        """Format angka: 1 desimal, separator ribuan, negatif dalam kurung.
        v3.11.10 — FIX (audit 3-c #22): pd.NA ≡ NaN → '' (jalur yang
        sama). Guard lama `isinstance(val, float)` meloloskan pd.NA →
        float(pd.NA) TypeError → str(val) '<NA>' tampil di matrix
        (kolom fallback fn_9901 / Int64 nullable; probe p01 agent1b)."""
        if val is None:
            return ""
        try:
            if pd.isna(val):
                return ""
        except (TypeError, ValueError):
            pass
        try:
            val = float(val)
        except (TypeError, ValueError):
            return str(val)
        if val == 0:
            return "-"
        # FIX C-03: format angka gaya Indonesia — 1.234.567 / 1.234,5
        # (sebelumnya koma gaya Inggris: 1,234,567 / 1,234.5).
        if val == int(val):
            s = fmt_int_id(val)
        else:
            s = f"{val:,.1f}".replace(",", "\u00a0").replace(".", ",").replace("\u00a0", ".")
        if val < 0:
            return f"({s[1:]})"
        return s

    @staticmethod
    def _format_pct(val) -> str:
        """v3.17.0 — format sel 10.% Growth Deviasi: '+12,5%' / '-8,3%'
        / '0,0%' (gaya tanda ±, desimal koma Indonesia — konvensi persen
        nominal_common.fmt_pct_cell / hitung_persen_kenaikan).
        None/NaN/inf (kolom pertama tanpa t−1, pembagi 0) → '' KOSONG
        (parity baris COM yang NaN tampil kosong — bukan '-')."""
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
        if pd.isna(v) or np.isinf(v):
            return ""
        if round(v, 1) == 0:
            return "0,0%"
        s = f"{v:+,.1f}".replace(",", "X").replace(".", ",") \
            .replace("X", ".")
        return s + "%"

    @staticmethod
    def _growth_heat_tag(val) -> str | None:
        """v3.17.1 — bucket HEATMAP utk sel 10.% Growth Deviasi.

        Return nama tag (`hm_pos_1..4` = merah — deviasi NAIK/membesar;
        `hm_neg_1..4` = hijau — deviasi TURUN/mengecil) atau None (nilai
        0 / NaN / None / tak-angka → tanpa heat, jatuh ke bg pastel
        baris). Bucket dari MAGNITUDO |growth|% via GROWTH_HEAT_EDGES
        (5 / 25 / 100) — intensitas makin pekat makin besar perubahan.
        Hanya dipakai baris growth (dipanggil _compute_payload &
        export_sheets parity fill).
        """
        if val is None:
            return None
        try:
            if pd.isna(val):
                return None
            v = float(val)
        except (TypeError, ValueError):
            return None
        if not np.isfinite(v) or v == 0.0:
            return None
        # v3.23.5 — ambang dari konstanta modul GROWTH_HEAT_EDGES
        e1, e2, e3 = GROWTH_HEAT_EDGES
        mag = abs(v)
        if mag < e1:
            lvl = 1
        elif mag < e2:
            lvl = 2
        elif mag < e3:
            lvl = 3
        else:
            lvl = 4
        return f"hm_pos_{lvl}" if v > 0 else f"hm_neg_{lvl}"

    @staticmethod
    def _compute_growth(pivot, item, tanggals):
        """v3.17.1 — Hitung 10.% Growth Deviasi per tanggal dari baris
        3.DEVIASI item — RUMUS ABSOLUT PENUH (validasi user kolom-per-
        kolom: "Jika menggunakan rumus absolut penuh
        Growth = (|Dev_sekarang| − |Dev_sebelumnya|) /
        |Dev_sebelumnya| × 100%"):

            (|Dev(t)| − |Dev(t−1)|) ÷ |Dev(t−1)| × 100

        KEDUA operand absolut — ARAH murni dari MAGNITUDO deviasi
        (|Dev| naik → plus "deviasi membesar"; |Dev| turun → minus
        "deviasi mengecil"), bukan dari selisih data asli ber-tanda.
        (Rumus v3.17.0 hanya meng-absolut PEMBAGI — numerator asli
        membuat tanda terbalik saat deviasi berpindah sisi minus↔plus:
        −41.447 → +3.044,5 dihitung +107,3% padahal magnitudo TURUN
        92,7% — inilah salah-tanda kolom 2/5/7/10/11/13/15 yang
        dilaporkan user.)

        Nilai Dev dibaca dari pivot display-semantics: sel tanpa baris
        3.DEVIASI ≡ 0 (persis yang TAMPIL di baris 3.DEVIASI matrix).
        Kolom pertama list (i==0) → NaN (tak ada t−1). Pembagi 0:
        kedua 0 → 0.0 (tak berubah); Dev(t−1)=0 dgn Dev(t)≠0 → NaN
        (kenaikan tak terhingga — tampil kosong '-'), mirror konvensi
        hitung_persen_kenaikan."""
        dev = None
        try:
            dev = pivot.loc[item].loc["3.DEVIASI"]
        except KeyError:
            dev = None

        def _v(key):
            if dev is None:
                return None
            try:
                x = dev.get(key)
            except (AttributeError, KeyError):
                return None
            if x is None or pd.isna(x):
                return 0.0   # sel tanpa baris ≡ 0 (semantik tampilan)
            try:
                return float(x)
            except (TypeError, ValueError):
                return None

        out = {}
        for i, t in enumerate(tanggals):
            if i == 0:
                # kolom pertama global: tak ada t−1 → NaN (tampil '')
                out[t] = float("nan")
                continue
            prev = _v(tanggals[i - 1])
            curr = _v(t)
            if prev is None or curr is None:
                out[t] = float("nan")
            elif abs(prev) == 0.0:
                out[t] = 0.0 if abs(curr) == 0.0 else float("nan")
            else:
                # v3.17.1 — ABSOLUT PENUH: (|Dev(t)| − |Dev(t−1)|) ÷
                # |Dev(t−1)| × 100 — arah dari magnitudo, bukan tanda
                # data asli (fix salah-tanda kolom 2/5/7/10/11/13/15).
                out[t] = (abs(curr) - abs(prev)) / abs(prev) * 100.0
        return pd.Series(out, index=tanggals)

    @staticmethod
    def _compute_growth_vs_baseline(pivot, item, tanggals, basis):
        """v3.23.21 — 10.% Growth Deviasi vs BASELINE STATISTIK (user:
        "dibandingkan dengan rata rata atau median absolute dari data
        deviasi nya? supaya aku bisa tau growth harian nya punya trend
        naik atau turun").

        Rumus (konvensi ABSOLUT PENUH v3.17.1 — arah dari magnitudo):

            (|Dev(t)| − baseline) ÷ baseline × 100

        basis 'mean'/'median': baseline = MEAN/MEDIAN(|Dev|) atas
        SELURUH tanggal list `tanggals` — pembacaan Dev dari pivot
        display-semantics (sel tanpa baris 3.DEVIASI ≡ 0 — persis yang
        TAMPIL di baris 3.DEVIASI matrix; mirror _v() _compute_growth).
        Tanda positif = hari itu DI ATAS tipikal (deviasi membesar);
        rentang positif berurutan = trend naik, negatif berurutan =
        trend turun.

        basis 'tgl1' (v3.23.23 — user: "grwot deviasi hitun dari tgl
        1"): baseline PER KOLOM = |Dev| TANGGAL 1 bulan kolom itu —
        growth mengukur perubahan DEVIASI SEJAK AWAL BULAN. Blok bulan
        lalu (tanggal negatif = hari N bulan lalu, kronologi naik dgn
        N — _chrono (0,−iv)): -1 = tgl 1 bulan lalu; bila hanya blok
        ekor (mis. -25..-31 = hari 25•..31•) → baseline = tanggal
        TERAWAL blok itu (= nilai negatif TERBESAR, paling dekat nol).
        Tanggal 1 tak ada di bulan berjalan (data mulai > 1) → tanggal
        terawal bulan berjalan. Tanggal 1 SENDIRI → 0,0% (kolom
        pertama TAK lagi kosong — beda vs 'kemarin').

        Perbedaan vs 'kemarin': kolom PERTAMA tetap terhitung (baseline
        tak butuh t−1). Pembagi 0 (semua |Dev| = 0): |Dev(t)| = 0 → 0.0;
        ≠ 0 → NaN (kenaikan tak terhingga — tampil kosong). Baris tanpa
        3.DEVIASI sama sekali (KeyError) → semua NaN (mirror _compute_growth).
        """
        dev = None
        try:
            dev = pivot.loc[item].loc["3.DEVIASI"]
        except KeyError:
            dev = None

        def _v(key):
            if dev is None:
                return None
            try:
                x = dev.get(key)
            except (AttributeError, KeyError):
                return None
            if x is None or pd.isna(x):
                return 0.0   # sel tanpa baris ≡ 0 (semantik tampilan)
            try:
                return float(x)
            except (TypeError, ValueError):
                return None

        # ---- basis 'tgl1': baseline per bulan = |Dev(tgl 1 bulan itu) --
        if basis == "tgl1":
            def _num(t):
                try:
                    return int(t)
                except (TypeError, ValueError):
                    return 0   # kolom non-numerik → blok bulan berjalan

            pos = [t for t in tanggals if _num(t) > 0]
            neg = [t for t in tanggals if _num(t) < 0]
            base_pos = min(pos, key=_num) if pos else None   # tgl 1 (atau
            # tanggal terawal bulan berjalan bila 1 tak ada di data)
            # Tanggal negatif = HARI N bulan lalu (kronologi naik dgn N —
            # _chrono (0,-iv)): -1 = tgl 1 bulan lalu; terawal TERSEDIA =
            # nilai negatif TERBESAR (paling dekat nol — mis. -25 bila
            # data hanya blok 25•..31• bulan lalu). min() numerik justru
            # -31 = hari TERAKHIR bulan lalu — salah arah.
            base_neg = max(neg, key=_num) if neg else None
            out = {}
            for t in tanggals:
                base_key = (base_neg if _num(t) < 0 else base_pos) \
                    if (base_neg is not None or base_pos is not None) \
                    else None
                cur = _v(t)
                base = _v(base_key) if base_key is not None else None
                if cur is None or base is None:
                    out[t] = float("nan")
                elif abs(base) == 0.0:
                    # mirror konvensi pembagi-0: 0-0 → 0.0; ≠0 → NaN.
                    out[t] = 0.0 if abs(cur) == 0.0 else float("nan")
                else:
                    out[t] = (abs(cur) - abs(base)) \
                        / abs(base) * 100.0
            return pd.Series(out, index=tanggals)

        vals = [_v(t) for t in tanggals]
        abs_vals = [abs(v) for v in vals if v is not None]
        if not abs_vals:
            return pd.Series({t: float("nan") for t in tanggals},
                             index=tanggals)
        if basis == "median":
            baseline = float(np.median(abs_vals))
        else:
            baseline = float(np.mean(abs_vals))    # 'mean'
        out = {}
        for i, t in enumerate(tanggals):
            cur = vals[i]
            if cur is None:
                out[t] = float("nan")
            elif baseline == 0.0:
                # mirror konvensi pembagi-0 _compute_growth /
                # hitung_persen_kenaikan: 0-0 → 0.0; ≠0 → NaN.
                out[t] = 0.0 if abs(cur) == 0.0 else float("nan")
            else:
                out[t] = (abs(cur) - baseline) / baseline * 100.0
        return pd.Series(out, index=tanggals)

    @staticmethod
    def _compute_com(pivot, item, tanggals):
        """Hitung 6.PEMAKAIAN (COM) per tanggal (port dari M code).

        v3.9.5 FIX (audit 19-a #6 / 19-b #2 — bareng laporan_deviasi_view
        & komparasi_deviasi_view): base com di TANGGAL 1 = SALDO AWAL
        milik item (baris SA ber-Tanggal=1, fn_4217) bila ada; fallback
        SO(t-1) (tanggal negatif bulan lalu), fallback 0. SEMANTIK LAMA:
        i==0 memakai SA kolom pertama GLOBAL — saat data memuat tanggal
        negatif (pipeline FULL), kolom pertama = −25 (SA=0 di situ) → SA
        tidak pernah terpakai & pair tanpa data bulan lalu mendapat
        com(1) ≈ −SO(1) = MINUS PALSU. Formula COM kini tetap identik
        antar ketiga view.

        v3.11.59 — FIX (audit 3-a #1/#2 — parity deviasi_popup
        _compute_com_series & com_analisa _build_matrices; klaim lama
        "formula identik antar ketiga view" PALSU utk pivot_view):
        semantik PRESENCE-AWARE — caller kini mempass pivot TANPA fill
        (NaN = tanggal tanpa baris asli; lihat _compute_payload), jadi:
        • com(t) hanya dihitung bila pasangan MEREKAM baris 1.SO di
          kolom t (sel non-NaN — SO terekam 0 asli tetap "hadir");
          kolom tanpa SO → NaN (tampil kosong), bukan com base-0
          garbage (dulu: SO tak direkam tetap dihitung dari basis 0);
        • base t=1 = SA(1) bila baris SA pasangan ada di t=1 (bedakan
          "SA tercatat 0" dari "tanpa baris SA" — dulu fallback
          get_series SA semua-nol membuat has_sa_t1 selalu True →
          rantai fallback v3.9.5 di atas DEAD CODE); ELSE SO penutupan
          bulan lalu = nilai SO di kolom tanggal NEGATIF kronologis
          TERAKHIR yang merekam SO pasangan (kunci kalender terakhir
          bisa hanya ber-IN tanpa SO — mirror com_analisa._closing_so);
          ELSE NaN (S-13 — parity engine audit fn_audit: basis tgl-1
          "Qty SO Kemarin" NaN → Qty COM NaN; dulu pivot fallback 0 →
          COM base-0 garbage ≠ engine utk data yang sama);
        • base t>1 = SO kolom global SEBELUMNYA hanya bila pasangan
          merekam SO di kolom itu (cek KEHADIRAN di index series SO
          hasil dropna — bukan nilai numeriknya); kolom pertama global
          (i==0) bukan t=1 & kolom tanpa SO(t−1) → NaN (mirror
          _compute_com_series: tak ada basis = tak dihitung).
        """
        def get_series(jenis):
            # v3.11.59 — FIX (audit 3-a): KeyError → series KOSONG
            # (bukan semua-nol). Nilai tetap 0 via .get(t, 0) (perilaku
            # pembacaan 1.SO/4.IN/8.BARANG KELUAR lama tak berubah),
            # tapi KEHADIRAN kolom jadi jujur — index kosong = pasangan
            # tanpa baris jenis itu sama sekali. dropna(): pivot tanpa
            # fill → NaN = tanggal tanpa baris asli (baris ADA dengan
            # NILAI 0 — atau NILAI NaN yang di-sum groupby jadi 0 —
            # tetap hadir).
            try:
                return pivot.loc[(item, jenis)].dropna()
            except KeyError:
                return pd.Series(dtype=float)

        so = get_series("1.SO")
        bm = get_series("4.IN")
        bk = get_series("8.BARANG KELUAR")
        sa = get_series("SALDO AWAL")

        # v3.11.59 — kehadiran 1.SO pasangan per kolom (baris asli,
        # bukan nilai: SO terekam 0 asli ≠ SO tak direkam) + SO
        # penutupan bulan lalu = kolom negatif kronologis TERAKHIR
        # yang MEREKAM SO pasangan (mirror deviasi_popup
        # reversed(col_keys); kunci kalender terakhir bisa hanya ber-IN
        # tanpa baris 1.SO).
        so_pres = set(so.index.tolist())
        closing = None
        for t in reversed(tanggals):
            try:
                if int(float(t)) < 0 and t in so_pres:
                    closing = float(so.get(t) or 0)
                    break
            except (TypeError, ValueError):
                continue

        com_values = {}
        for i, t in enumerate(tanggals):
            if t not in so_pres:
                # SO(t) tak direkam pasangan → com(t) tak bermakna
                com_values[t] = float("nan")
                continue
            so_val = float(so.get(t, 0) or 0)
            bm_val = float(bm.get(t, 0) or 0)
            bk_val = float(bk.get(t, 0) or 0)

            try:
                is_t1 = int(float(t)) == 1
            except (TypeError, ValueError):
                is_t1 = False
            # SA di t=1 via kunci kolom ASLI (bukan literal 1 — kolom
            # bisa Int64/float/str): None = tanpa baris SA di t=1.
            sa_t1 = sa.get(t) if is_t1 else None
            if is_t1 and sa_t1 is not None and not pd.isna(sa_t1):
                # tanggal 1 → base SALDO AWAL pair (audit fix v3.9.5)
                base = float(sa_t1)
            elif is_t1:
                # tanpa baris SA → SO penutupan bulan lalu; tanpa
                # penutupan → NaN (S-13 — parity fn_audit: basis tgl-1
                # NaN → COM NaN; dulu base 0 → COM = IN−BK−SO minus
                # palsu ≠ engine audit).
                if closing is None:
                    com_values[t] = float("nan")
                    continue
                base = closing
            elif i == 0:
                # kolom pertama global bukan t=1: tak ada t−1 → kosong
                com_values[t] = float("nan")
                continue
            elif tanggals[i - 1] not in so_pres:
                # SO(t−1) tak direkam pasangan → basis 0 = garbage
                com_values[t] = float("nan")
                continue
            else:
                base = float(so.get(tanggals[i - 1], 0) or 0)
            com_values[t] = base + bm_val - bk_val - so_val

        return pd.Series(com_values)

