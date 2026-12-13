"""nominal_resto_engine.py — NominalRestoEngineMixin: engine KOMPUTASI murni (v3.23.0 — DECOUPLING P1).

Ekstraksi VERBATIM dari ``NominalRestoView`` (src/ui/nominal_resto_view.py) —
formula TIDAK ditulis ulang: potongan source dipindah apa adanya.
class Tk lama MEWARIS Mixin ini (definisi tunggal — tidak ada duplikasi),
UI PySide6 mengimpor Mixin langsung (berhenti impor class widget Tk).
Kontrak atribut duck-typed: instance Tk & Qt sama-sama menyediakan
atribut instance yang dirujuk method (terbukti jalan duck-typed sejak
v3.21.0; daftar lengkap di laporan ekstraksi tools/).
"""
from __future__ import annotations

__all__ = ["NominalRestoEngineMixin"]
import pandas as pd

from .nominal_common import (
    HARGA_41_KOSONG_LABEL,
    _norm_name_lalu,
    _norm_resto_lalu,
    _norm_sat_lalu,
    agregasi_nominal_per_resto,
    fmt_pct_cell,
    fmt_rp_cell,
    hitung_nominal_lalu_multi,
    hitung_nominal_pairs,
    hitung_persen_kenaikan,
    lalu_fallback_keys,
    pasangan_tanpa_harga_global,
)
from .widgets_base import (
    KATEGORI_BLANK_LABEL,
    filter_disp_mask,
    fmt_int_id,
    kategori_blank_mask,
    kategori_filter_mask,
    kategori_passthrough,
    zero_row_filter_message,
)

# ==================== helper module-level (verbatim) ====================

# kolom popup barang TANPA HARGA — v3.9.63 kini ANAK TAB 'Tanpa Harga'
# GLOBAL (menggantikan popup double-click kolom 'Tanpa Harga' yang
# dihapus; user: "buat anak tab baru di nominal deviasi yang menampilkan
# secara global") + kolom KATEGORI (user: "sesuai kategori yang
# difilter misal deviasi COM +packaging berarti hanya menampilkan
# sesuai kategori aja" — kategori terlihat & bisa difilter sendiri).
NOHARGA_COLUMNS = [
    ("Resto", 110, "w"),
    ("Kategori", 150, "w"),
    ("Nama Barang", 260, "w"),
    ("Satuan", 70, "w"),
    ("Kuantiti Deviasi", 120, "e"),
    ("Keterangan", 240, "w"),
]

# v3.12.1 — FIX "filter tidak berfungsi" (anak tab Tanpa Harga): peta
# kolom TAMPILAN tree → kolom DataFrame pasangan_tanpa_harga_global
# ([Resto, KATEGORI, Nama Barang, Satuan, Qty Deviasi, Harga Tampil,
# Nominal]). Dulu 3 dari 6 corong ⧩ MATI senyap — "Kategori" ≠ "KATEGORI",
# "Kuantiti Deviasi" ≠ "Qty Deviasi", "Keterangan" ≠ "Harga Tampil" →
# _nh_col_values mengembalikan [] (popup "Tidak ada nilai yang bisa
# difilter") + loop filter _render_noharga skip kolomnya (pola bug
# saldo_minus v3.11.48 audit #6/#10 — kini mirror _col_to_df).
NOHARGA_COL_TO_DF = {
    "Resto": "Resto",
    "Kategori": "KATEGORI",
    "Nama Barang": "Nama Barang",
    "Satuan": "Satuan",
    "Kuantiti Deviasi": "Qty Deviasi",
    "Keterangan": "Harga Tampil",
}



class NominalRestoEngineMixin:
    """Engine nominal deviasi per resto + tanpa harga — ekstraksi verbatim dari NominalRestoView Tk."""

    # v3.9.63 — format kolom baru (user: "kolom N Barang dan Tanpa harga
    # hapus aja diganti dengan nominal deviasi per kategori ... Resto ·
    # Com deviasi · Biaya packaging · Nominal deviasi H · Nominal deviasi
    # bulan lalu · Persen kenaikan/penurunan (bisa sort)"):
    #   - 'COM Deviasi'/'Biaya Packaging' = Σ nominal per klas kategori
    #     (agregasi_nominal_per_resto; resto tanpa pasangan klas → 0.0
    #     tampil '-' via fmt_rp_cell);
    #   - 'Persen Kenaikan/Penurunan (Nominal)' = (H − Lalu) ÷ |Lalu| ×
    #     100 — sort numerik (parser '%'-aware) + minus merah per-cell.
    #     v3.13.0 — kolom DI-RENAME eksplisit basis NOMINAL Rp (merge
    #     analisa % vs CEK: segmen lalu-kini kolom CEK tab 📦/🧩 kini
    #     ber-label "Peningkatan/Penurunan Qty ±p%" berbasis KUANTITI
    #     absolut — dua % bisa berbeda arah utk resto yang sama; nama
    #     kolom menyebut basisnya supaya tak tertukar).
    # 'N Barang'/'Tanpa Harga' DIHAPUS (jumlah tanpa harga kini di anak
    # tab 'Tanpa Harga' + footer status).
    COLUMNS = [
        ("Resto", 130, "w"),
        ("COM Deviasi", 120, "e"),
        ("Biaya Packaging", 120, "e"),
        ("Nominal Deviasi", 130, "e"),   # heading dinamis "(H=n)"
        # v3.9.38 — user: "Nominal Deviasi total per resto juga tambahan
        # di tab nominal deviasi ini buat versus bulan lalu"
        ("Nominal Deviasi Bulan Lalu", 130, "e"),
        # v3.9.63 — user: "Persen kenaikan/penurunan (bisa sort)"
        ("Persen Kenaikan/Penurunan (Nominal)", 150, "e"),
    ]

    def _format_col_series(self, col: str, series):
        # v3.9.63 — klas nominal per kategori (COM Deviasi/Biaya
        # Packaging) ikut format Rp; kolom Persen → fmt_pct_cell.
        if col in ("COM Deviasi", "Biaya Packaging",
                   "Nominal Deviasi", "Nominal Deviasi Bulan Lalu") \
                or self._is_lalu_extra(col):
            # v3.9.59 — FIX 2f-01 (HIGH, pola deviasi_view v3.9.51 §61f):
            # daftar nilai popup ⧩ kolom nominal HARUS identik dgn SEL
            # TABEL (fmt_rp_cell sejak v3.9.51 — 'Rp 1.825'). Dulu
            # fmt_nominal_cell ('1.825' tanpa Rp) → dropdown ≠ tampilan +
            # filter clone ⛶ (apply_tree_row_filters mencocokkan nilai
            # DISPLAY tree vs seleksi) tak pernah cocok → 0 baris.
            return series.map(fmt_rp_cell)
        if col == "Persen Kenaikan/Penurunan (Nominal)":
            # v3.9.63 — nilai ⧩ identik dgn sel tabel ('+12,5%').
            return series.map(fmt_pct_cell)
        return series.astype(str)

    def _is_lalu_extra(self, col: str) -> bool:
        """v3.9.45 — kolom dinamis bulan-lalu ≥2 ('Lalu <label>')?"""
        return any(_cid == col for _cid, _l, _w in self._lalu_extra)

    def _result_cols(self) -> list:
        # v3.9.45 — + kolom dinamis 'Lalu <label>' per bulan file
        # deviasi (multi-file ⚖ Komparasi — lihat _lalu_extra).
        return ([c[0] for c in self.COLUMNS]
                + [c[0] for c in self._lalu_extra])

    @staticmethod
    def _safe_float(v):
        """v3.9.63 — float aman utk minus-merah per-cell (None/NaN/'-'/
        string non-angka → None; pola try/float lama diringkas)."""
        try:
            if v is None or pd.isna(v):
                return None
            return float(v)
        except (TypeError, ValueError):
            return None

    # =========================================================================
    # COMPUTE
    # =========================================================================
    def _compute_resto(self, data: pd.DataFrame | None = None,
                       h: int | None = None) -> pd.DataFrame:
        """Frame per resto: [Resto, COM Deviasi, Biaya Packaging, Nominal
        Deviasi, Nominal Deviasi Bulan Lalu, Persen Kenaikan/Penurunan (Nominal)]
        urut |Σ| menurun (v3.9.63 — 'N Barang'/'Tanpa Harga' tetap
        dihitung di agregasi tapi TIDAK ditampilkan). self._pairs_df
        (rincian popup), self._lalu_df (pasangan file deviasi — v3.9.36),
        self._noharga_df (anak tab Tanpa Harga global — v3.9.63) dan
        self._result_df (snapshot filter) ikut diisi."""
        df = self.data if data is None else data
        if df is None or df.empty:
            self._result_df = None
            self._pairs_df = None
            self._lalu_df = None
            self._lalu_loaded = False
            self._lalu_frames = []      # v3.9.45
            self._lalu_extra = []
            self._noharga_df = None     # v3.9.63
            return pd.DataFrame()
        if h is None:
            h = self.tanggal_h
        # v3.9.63 — ANAK TAB 'Tanpa Harga' GLOBAL: pasangan tanpa harga
        # dihitung dari data MENTAH PRA-FILTER (df — SEBELUM filter kategori
        # meng-rebind df di bawah) supaya TIDAK terikat filter KATEGORI
        # tab Per Resto (user: "menampilkan secara global").
        # v3.9.64 — FIX (audit 15-a R3): pakai `df`, BUKAN param `data` —
        # panggilan programatik _compute_resto() TANPA argumen (data=None)
        # dulu menghasilkan anak tab KOSONG senyap (df = self.data utk
        # jalur default; tabel utama tetap benar).
        # Dihitung di worker yang sama (sekali jalan, tak ada recompute
        # saat ganti anak tab / filter kategori anak tab).
        # v3.23.40 — AUDIT PERF P1: hitung_nominal_pairs dipanggil DUA
        # kali per _compute_resto (via pasangan_tanpa_harga_global lalu
        # agregasi_nominal_per_resto) dgn input IDENTIK bila filter
        # kategori TIDAK mengubah df (default 'Semua' — blok filter di
        # bawah hanya jalan bila ``self._kategori_sel`` terisi DAN kolom
        # KATEGORI ada). Hitung SEKALI di sini dan BAGIKAN ke keduanya;
        # bila filter akan jalan → None → tiap fungsi menghitung sendiri
        # (perilaku lama utuh). Hasil PERSIS: kedua konsumen memakai
        # frame input tanpa mutasi (copy di jalur hasil) & argumen
        # identik (df pra-filter, h teresolusi, peta & mode sama,
        # deviasi_only=True mirror kedua call-site lama).
        _will_filter = bool(self._kategori_sel and "KATEGORI" in df.columns)
        _shared_pairs = None if _will_filter else hitung_nominal_pairs(
            df, h, self.harga_map, self.konversi_map,
            self.saldo_sistem_map,
            saldo_sistem_mode=self.saldo_sistem_mode,
            deviasi_only=True)
        self._noharga_df = pasangan_tanpa_harga_global(
            df, h, self.harga_map, self.konversi_map,
            self.saldo_sistem_map,
            # v3.11.59 — FIX (bug 1): mode saldo sistem ikut tab 📦/🧩 —
            # mode "pivot" → TANPA override 42.17 (anak tab konsisten
            # dgn tabel utama).
            saldo_sistem_mode=self.saldo_sistem_mode,
            deviasi_only=True,   # v3.11.9 — mirror tab utama (global utk
                                 # kategori anak tab, tapi pasangan
                                 # non-deviasi tetap dikecualikan)
            pairs=_shared_pairs)
        # v3.9.59 — FIX 2e-03: hitung PRA-kategori (baris 3.DEVIASI@H
        # di data mentah) — utk pesan status jujur di jalur render kosong.
        try:
            _tnum = pd.to_numeric(df["Tanggal"], errors="coerce")
            self._n_dev_h_unfiltered = int(
                ((df["JENIS"].astype(str) == "3.DEVIASI")
                 & (_tnum == h)).sum())
        except (KeyError, TypeError, ValueError):
            self._n_dev_h_unfiltered = 0
        # v3.9.36 — filter KATEGORI combobox PRA-COMPUTE (kategori
        # melekat per-baris hasil merge '21. DBS Kategori').
        # v3.9.45 — passthrough HANYA seleksi default 'Deviasi' (kelas
        # 100383 tetap tampil by default — v3.9.44); seleksi eksplisit
        # lain STRICT (fix "ganti kategori tidak terjadi apa apa" —
        # passthrough universal + mayoritas baris tanpa master bikin
        # filter no-op); KATEGORI_BLANK_LABEL = khusus baris blank.
        if self._kategori_sel and "KATEGORI" in df.columns:
            if self._kategori_sel == KATEGORI_BLANK_LABEL:
                df = df[kategori_blank_mask(df["KATEGORI"])]
            elif kategori_filter_mask(df["KATEGORI"],
                                      self._kategori_sel) is not None:
                # v3.9.49 — entri GABUNGAN default (kategori Rekap
                # Mentah). v3.9.53 — kini STRICT (hanya nilai gabungan;
                # passthrough blank DIHAPUS — mirror deviasi_view; kelas
                # tanpa kategori = entry '(Tanpa Kategori)').
                df = df[kategori_filter_mask(
                    df["KATEGORI"], self._kategori_sel)]
            elif kategori_passthrough(self._kategori_sel):
                _blank = kategori_blank_mask(df["KATEGORI"])
                df = df[(df["KATEGORI"].astype(str)
                         == str(self._kategori_sel)) | _blank]
            else:
                df = df[df["KATEGORI"].astype(str)
                        == str(self._kategori_sel)]
            if df.empty:
                self._result_df = None
                self._pairs_df = None
                self._lalu_df = None
                self._lalu_loaded = False
                self._lalu_frames = []  # v3.9.45
                self._lalu_extra = []
                # v3.23.5 — AUDIT FIX 1-g#8 (deep audit): reset statistik
                # non-deviasi di jalur awal-kosong — dulu nilai compute
                # SEBELUMNYA bertahan → status "N pasangan non-deviasi
                # dikecualikan" basi (angka tak berubah, pesan saja).
                self._nondev_dropped = None
                return pd.DataFrame()
        # v3.9.36 — snapshot pasangan Bulan Lalu dari FILE DEVIASI
        # (provider = pembaca komparasi_view._file_df; harga_map fresh
        # → dihitung ulang tiap compute).
        # v3.9.41 — h diteruskan: minggu pembanding TER-COCOK dgn H
        # analisa (user: "jika week 1 maka ambil data week 1 juga").
        # v3.9.45 — MULTI-BULAN: SEMUA bulan file deviasi jadi frame
        # terpisah (user: "support buat multiple file deviasi buat
        # compare dengan beberapa bulan lalu"); index 0 (terbaru) =
        # kolom 'Nominal Deviasi Bulan Lalu' yang sudah ada (perilaku
        # lama utuh), bulan ≥2 = kolom dinamis 'Lalu <label>'.
        fdf = None
        if self._lalu_provider is not None:
            # v3.11.50 — FIX audit #12: ganti contextlib.suppress jadi
            # try/except dgn log — sebelumnya provider exception senyap.
            try:
                fdf = self._lalu_provider()
            except Exception as exc:
                print(f"[WARNING] nominal_resto _lalu_provider gagal: {exc}")
                fdf = None
        # v3.11.50 — FIX audit #7: _lalu_loaded False bila fdf None ATAU
        # empty (sebelumnya empty df dianggap "loaded" → popup footer
        # misleading "tanpa pasangan" padahal file kosong total).
        self._lalu_loaded = fdf is not None and not getattr(fdf, "empty", True)
        self._lalu_frames = hitung_nominal_lalu_multi(
            fdf, self.harga_map, self.konversi_map, h=h)
        # back-compat: frame kosong = DataFrame KOSONG (bukan None —
        # pola hitung_nominal_lalu_pairs; konsumen memeriksa .empty)
        self._lalu_df = (self._lalu_frames[0][1]
                         if self._lalu_frames else pd.DataFrame())
        self._lalu_week = (
            str(self._lalu_df["_minggu"].iloc[0])
            if self._lalu_df is not None and not self._lalu_df.empty
            and "_minggu" in self._lalu_df.columns else None)
        # metadata kolom dinamis bulan ≥2: (col_id, label, week)
        self._lalu_extra = []
        for _lab, _fr in self._lalu_frames[1:]:
            _wk = (str(_fr["_minggu"].iloc[0])
                   if _fr is not None and not _fr.empty
                   and "_minggu" in _fr.columns else None)
            self._lalu_extra.append((f"Lalu {_lab}", _lab, _wk))
        g, pairs = agregasi_nominal_per_resto(
            df, h, self.harga_map, self.konversi_map,
            self.saldo_sistem_map,
            # v3.11.59 — FIX (bug 1, HIGH): mode saldo sistem ikut tab
            # 📦/🧩 — mode "pivot" + peta terisi → TANPA override 42.17
            # (Qty = 3.DEVIASI; dulu selalu menimpa → deviasi tab 🧮
            # BEDA dgn tab 📦/🧩 utk pasangan yang sama).
            saldo_sistem_mode=self.saldo_sistem_mode,
            deviasi_only=True,   # v3.11.9 — user: "Nominal Deviasi hanya
                                 # kategori benar-benar deviasi"
            pairs=_shared_pairs)
        # jumlah pasangan non-deviasi dikecualikan (status jujur)
        self._nondev_dropped = (pairs.attrs.get("deviasi_only_dropped")
                                if pairs is not None else None)
        if g.empty:
            self._result_df = None
            self._pairs_df = None
            return pd.DataFrame()
        self._pairs_df = pairs
        # v3.9.38 — KOLOM BARU 'Nominal Deviasi Bulan Lalu' per resto
        # (user: "Nominal Deviasi total per resto juga tambahan di tab
        # nominal deviasi ini buat versus bulan lalu"): Σ 'Nominal Lalu'
        # self._lalu_df per resto-norm (kunci join = _norm_resto_lalu —
        # pola popup: '1030.BDGSET' ↔ 'BDGSET'); resto tanpa baris di
        # file → NaN (tampil '-'); Σ skipna = pola kolom Sekarang.
        # v3.9.45 — generalisasi: SATU kolom per bulan (helper
        # _assign_lalu_column — bulan pertama pakai nama kolom lama).
        self._assign_lalu_column(g, pairs, "Nominal Deviasi Bulan Lalu",
                                 self._lalu_df)
        for _cid, _lab, _wk in self._lalu_extra:
            _fr = next((_f for _l, _f in self._lalu_frames[1:]
                        if f"Lalu {_l}" == _cid), None)
            self._assign_lalu_column(g, pairs, _cid, _fr)
        # v3.9.63 — KOLOM 'Persen Kenaikan/Penurunan (Nominal)' (user: "Persen
        # kenaikan/penurunan (bisa sort)"): (H − Lalu) ÷ |Lalu| × 100
        # per resto vs kolom Bulan Lalu UTAMA (hitung_persen_kenaikan —
        # None bila tak terdefinisi: lalu kosong/0 dgn H ≠ 0).
        g["Persen Kenaikan/Penurunan (Nominal)"] = pd.Series(
            [hitung_persen_kenaikan(_h, _l) for _h, _l in zip(
                g["Nominal Deviasi"],
                g["Nominal Deviasi Bulan Lalu"])],
            index=g.index, dtype="float64")
        # snapshot utk filter header (SEBELUM filter diterapkan)
        self._result_df = g.copy()
        return g

    def _assign_lalu_column(self, g: pd.DataFrame, pairs: pd.DataFrame,
                            col_id: str, lalu: pd.DataFrame | None):
        """v3.9.45 — pasang kolom nominal-bulan-lalu per resto (dipakai
        utk kolom 'Nominal Deviasi Bulan Lalu' utama MAUPUN kolom
        dinamis 'Lalu <label>' bulan ≥2 — logika identik v3.9.38/3.9.42).
        """
        if lalu is not None and not lalu.empty \
                and "Nominal Lalu" in lalu.columns:
            # v3.9.42 — audit 61-b P1: KOLOM LALU dibatasi ke pasangan
            # yang HADIR di data sekarang hasil filter kategori (join
            # kiri via (_resto_norm, _bahan_norm) — PERSIS popup
            # rincian & TOTAL LALU popup). Dulu: seluruh file per resto →
            # angka tabel ≠ angka popup utk resto SAMA (tampil hampir
            # bersamaan) + kolom pembanding tak ikut scope filter
            # kategori (pasangan Supplies lalu ikut terhitung →
            # perbandingan tidak sebanding).
            # K-2/T-4 FIX — join scope kini BER-SATUAN (resto, barang,
            # satuan): baris lalu GR masuk scope bila pasangan GR hadir
            # di data sekarang (tetap PERSIS popup rincian & TOTAL LALU
            # popup yang kini juga ber-kunci satuan; dulu kunci (resto,
            # barang) menarik SEMUA satuan file lalu ke scope saat
            # salah satu satuan saja hadir → baris satuan tanpa pasangan
            # sekarang ikut terjumlah).
            _key_now = set(zip(
                pairs["Resto"].astype(str).map(_norm_resto_lalu),
                pairs["Nama Barang"].astype(str).map(_norm_name_lalu),
                pairs["Satuan"].astype(str).map(_norm_sat_lalu)))
            _rn_l = lalu["_resto_norm"].astype(str)
            _bn_l = lalu["_bahan_norm"].astype(str)
            _sn_l = lalu["Satuan"].map(_norm_sat_lalu)
            # K-2/T-4 FALLBACK — baris lalu yang MISS kunci eksak satuan
            # tetap masuk scope bila (a) pasangan (resto, barang) hadir
            # di data sekarang DAN (b) file punya PERSIS SATU satuan utk
            # pasangan itu (drift rename satuan KG↔GR antar bulan / file
            # tanpa kolom Satuan; pasangan multi-satuan = ambigu → kunci
            # eksak wajib mengenai — paritas perilaku join lama utk
            # pasangan satu-satuan).
            _key_now_rb = {(r, b) for r, b, _s in _key_now}
            _fb_ok = lalu_fallback_keys(zip(_rn_l, _bn_l, _sn_l))
            lalu_f = lalu[[
                ((_rn, _bn, _sn) in _key_now)
                or ((_rn, _bn) in _key_now_rb and (_rn, _bn) in _fb_ok)
                for _rn, _bn, _sn in zip(_rn_l, _bn_l, _sn_l)]]
            per_lalu = lalu_f.groupby("_resto_norm")["Nominal Lalu"].sum()
            g[col_id] = (
                g["Resto"].astype(str).map(_norm_resto_lalu).map(per_lalu)
                .astype("float64"))
        else:
            g[col_id] = pd.Series(
                [float("nan")] * len(g), dtype="float64")

    def _prepare_rows(self, result, st: dict, h: int) -> dict:
        """v3.9.72 — FIX 1 (task 2-b): filter ⧩ + materialisasi items +
        status/TOTAL/chip — PURE pandas di WORKER (pola
        deviasi_view._prepare_rows; helper nominal_common murni, tanpa
        sentuhan widget). Dulu seluruh blok ini hidup di _render_rows
        (main thread) → blokir 50-150ms+ per klik filter. Pesan status
        jujur jalur kosong (KATEGORI / ⧩) dipertahankan PERSIS — jumlah
        pra-filter dihitung di worker (tak basi)."""
        col_sel = st["col_sel"]
        if result is None or result.empty:
            # v3.9.59 — FIX 2e-03: status JUJUR saat KATEGORI menghabiskan
            # baris — dulu SELALU 'Tidak ada baris DEVIASI tanggal H'
            # (menyalahkan tanggal H) padahal H punya baris; user terarah
            # mengubah TANGGAL H sia-sia. Mirror pesan lolos-filter aktif
            # (pola pivot 6c-03 / deviasi v3.9.49): sebut kategori +
            # jumlah baris pra-filter.
            if self._kategori_sel and self._n_dev_h_unfiltered > 0:
                status = (
                    f"0 dari {fmt_int_id(self._n_dev_h_unfiltered)} baris "
                    f"DEVIASI tanggal {h} lolos filter aktif "
                    f"(KATEGORI: {self._kategori_sel}).")
            else:
                # v3.11.9 — semua pasangan terfilter deviasi_only →
                # jujur sebut jumlahnya (bukan menyalahkan tanggal H).
                _nd0 = getattr(self, "_nondev_dropped", None)
                if _nd0:
                    status = (f"0 resto · {fmt_int_id(int(_nd0))} pasangan "
                              "non-deviasi dikecualikan (kategori bukan "
                              "deviasi & tak ada di 22.05).")
                else:
                    status = f"Tidak ada baris DEVIASI tanggal {h}."
            return {"items": [], "neg_cells": [], "total_cells": [],
                    "status": status, "total_chip": ""}

        # filter header ⧩ (nilai TERFORMAT — identik yang tampil)
        # v3.12.1 — FIX "filter tidak berfungsi di tab nominal deviasi":
        # popup HeaderFilter meng-emit seleksi ber-LABEL TAMPILAN
        # (_filter_disp_value: ''/'nan' → '(Kosong)', spasi tepi → '␣' —
        # data 'GR '/'MLGPAR ' nyata di rekap user) sedangkan dulu filter
        # memakai fmt.isin(sel) atas nilai MENTAH → baris yang DICENTANG
        # justru terbuang (centang semua = baris hilang; search+Enter =
        # 0 baris). Kini: mentah ATAU label (konvensi clone ⛶ v3.11.10).
        filtered = result
        for col, sel in col_sel.items():
            if sel is not None and col in filtered.columns:
                fmt = self._format_col_series(col, filtered[col])
                filtered = filtered[filter_disp_mask(fmt, sel)]
        if filtered.empty:
            # v3.9.68 — TRI-STATE (audit eksternal T1): bila penyebabnya
            # seleksi ⧩ KOSONG → pesan jujur eksplisit (bukan generik).
            _hint = zero_row_filter_message(col_sel)
            if _hint:
                status = _hint
            else:
                # v3.9.59 — FIX 2e-03 (kolom ⧩): idem jalur kategori —
                # sebut kolom filter aktif + jumlah baris pra-filter.
                _act = ", ".join(c for c, s in col_sel.items()
                                 if s is not None)
                status = (
                    f"0 dari {fmt_int_id(len(result))} resto lolos "
                    f"filter aktif"
                    + (f" ({_act})" if _act else "") + ".")
            return {"items": [], "neg_cells": [], "total_cells": [],
                    "status": status, "total_chip": ""}

        col_ids = self._result_cols()
        n = len(filtered)
        total_nom = float(filtered["Nominal Deviasi"].dropna().sum()) \
            if "Nominal Deviasi" in filtered.columns else 0.0
        total_lalu = float(
            filtered["Nominal Deviasi Bulan Lalu"].dropna().sum()) \
            if "Nominal Deviasi Bulan Lalu" in filtered.columns else 0.0
        # v3.9.45 — total per bulan ≥2 (kolom dinamis)
        totals_extra = {}
        for _cid, _lab, _wk in self._lalu_extra:
            totals_extra[_cid] = (
                float(filtered[_cid].dropna().sum())
                if _cid in filtered.columns else 0.0)
        # v3.9.63 — total per klas kategori + jumlah tanpa harga GLOBAL
        # (frame anak tab) — 'N Barang'/'Tanpa Harga' tak lagi jadi
        # kolom tabel (user: "hapus aja").
        total_com = float(filtered["COM Deviasi"].dropna().sum()) \
            if "COM Deviasi" in filtered.columns else 0.0
        total_pkg = float(
            filtered["Biaya Packaging"].dropna().sum()) \
            if "Biaya Packaging" in filtered.columns else 0.0
        _nh_total = (len(self._noharga_df)
                     if self._noharga_df is not None else 0)
        n_neg = int((filtered["Nominal Deviasi"] < 0).sum())

        items = []
        neg_cells = []
        for i in range(n):
            row = filtered.iloc[i]
            nom = row.get("Nominal Deviasi", 0)
            nom_l = row.get("Nominal Deviasi Bulan Lalu")
            # v3.9.45 — nilai kolom dinamis bulan ≥2 + minus merah
            # per-cell (pola kolom Lalu utama)
            vals_extra = [row.get(_cid) for _cid, _l, _w
                          in self._lalu_extra]
            values = [
                str(row["Resto"]),
                # v3.9.63 — Σ nominal per klas kategori (user: "diganti
                # dengan nominal deviasi per kategori: kolom COM Deviasi
                # + kolom Packaging") — 0.0 → '-' (fmt_rp_cell).
                fmt_rp_cell(row.get("COM Deviasi")),
                fmt_rp_cell(row.get("Biaya Packaging")),
                # v3.9.51 — Currency Rp (user: "Semua data nominal diberi
                # format Currency Rp").
                fmt_rp_cell(nom),
                fmt_rp_cell(nom_l),
                # v3.9.63 — persen kenaikan/penurunan vs bulan lalu
                # (user: "Persen kenaikan/penurunan (bisa sort)").
                fmt_pct_cell(row.get("Persen Kenaikan/Penurunan (Nominal)")),
            ] + [fmt_rp_cell(v) for v in vals_extra]
            values = tuple(values)
            tags = ["evenrow" if i % 2 == 0 else "oddrow"]
            # v3.9.63 — minus merah per-cell SEMUA kolom nominal + persen
            # (COM Deviasi/Biaya Packaging/persen ikut — pola kolom Lalu).
            com_v = self._safe_float(row.get("COM Deviasi"))
            pkg_v = self._safe_float(row.get("Biaya Packaging"))
            pct_v = self._safe_float(
                row.get("Persen Kenaikan/Penurunan (Nominal)"))
            nom_v = self._safe_float(nom)
            noml_v = self._safe_float(nom_l)
            _neg_any = any(v is not None and v < 0
                           for v in (com_v, pkg_v, nom_v, noml_v, pct_v))
            if self._cell_tags:
                for _v, _c in ((com_v, "COM Deviasi"),
                               (pkg_v, "Biaya Packaging"),
                               (nom_v, "Nominal Deviasi"),
                               (noml_v, "Nominal Deviasi Bulan Lalu"),
                               (pct_v, "Persen Kenaikan/Penurunan (Nominal)")):
                    if _v is not None and _v < 0:
                        neg_cells.append((f"row_{i}", _c))
                for _j, _ev in enumerate(vals_extra):
                    _evf = self._safe_float(_ev)
                    if _evf is not None and _evf < 0:
                        neg_cells.append(
                            (f"row_{i}", self._lalu_extra[_j][0]))
                        _neg_any = True
            elif _neg_any:
                tags.append("negative")
            items.append(("", f"row_{i}",
                          {"values": values, "tags": tuple(tags)}))

        # baris TOTAL di ujung (jumlah semua resto tampil); v3.9.51 → Rp;
        # v3.9.63 → + Σ COM/Packaging + persen TOTAL (vs Lalu utama).
        values_total = (
            "TOTAL",
            fmt_rp_cell(total_com),
            fmt_rp_cell(total_pkg),
            fmt_rp_cell(total_nom),
            fmt_rp_cell(total_lalu),
            fmt_pct_cell(
                hitung_persen_kenaikan(total_nom, total_lalu)),
        ) + tuple(fmt_rp_cell(totals_extra[_cid])
                   for _cid, _l, _w in self._lalu_extra)
        items.append(("", "row_total",
                      {"values": values_total, "tags": ("total",)}))
        total_cells = [("row_total", col) for col in col_ids]

        status = (f"{fmt_int_id(n)} resto · TANGGAL H = "
                  f"{h}")
        if self._kategori_sel:
            status += f" · KATEGORI {self._kategori_sel}"
        if n_neg:
            status += f" · {fmt_int_id(n_neg)} resto minus"
        # v3.11.9 — transparansi deviasi_only (mirror tab 💰 mode Nominal):
        # pasangan non-deviasi dikecualikan — jumlahnya dinyatakan.
        _nd = getattr(self, "_nondev_dropped", None)
        if _nd:
            status += (f" · {fmt_int_id(int(_nd))} pasangan non-deviasi "
                       "dikecualikan (kategori bukan deviasi & tak ada "
                       "di 22.05)")
        # v3.9.63 — jumlah tanpa harga GLOBAL (anak tab — kolom 'Tanpa
        # Harga' dihapus dari tabel; user: "dan itu buat anak tab baru").
        if _nh_total:
            status += (f" · {fmt_int_id(_nh_total)} pasangan tanpa harga "
                       "(anak tab Tanpa Harga)")
        # v3.9.38 — versus bulan lalu di footer (chip TOTAL juga);
        # v3.9.41 — minggu pembanding TER-COCOK H disebut (user:
        # "sesuaikan week nya ... supaya jelas minggu mana");
        # v3.9.45 — MULTI-BULAN: total per bulan ≥2 ikut disebut
        # (label bulan singkat — pembanding beberapa bulan sekaligus).
        if self._lalu_loaded:
            _wk = (f" ({self._lalu_week})"
                   if self._lalu_week else "")
            status += f" · TOTAL LALU {fmt_rp_cell(total_lalu)}{_wk}"
            for _cid, _lab, _wk in self._lalu_extra:
                _wkx = (f" ({_wk})" if _wk else "")
                status += (f" · LALU {_lab} "
                           f"{fmt_rp_cell(totals_extra.get(_cid, 0.0))}"
                           f"{_wkx}")
        else:
            status += " · LALU: file deviasi belum dimuat (klik 📂 di tab ⚙️ Config)"
        if self._lalu_loaded:
            _wk2 = (f" · MINGGU {self._lalu_week}"
                    if self._lalu_week else "")
            total_chip = (f"TOTAL {fmt_rp_cell(total_nom)} · "
                          f"LALU {fmt_rp_cell(total_lalu)}{_wk2}")
            # v3.9.45 — chip: pembanding bulan ≥2 (ringkas — label bulan)
            for _cid, _lab, _wk in self._lalu_extra[:3]:
                total_chip += (f" · {_lab} "
                               f"{fmt_rp_cell(totals_extra.get(_cid, 0.0))}")
            if len(self._lalu_extra) > 3:
                total_chip += f" · +{len(self._lalu_extra) - 3} bulan lagi"
        else:
            total_chip = f"TOTAL {fmt_rp_cell(total_nom)}"
        return {"items": items, "neg_cells": neg_cells,
                "total_cells": total_cells, "status": status,
                "total_chip": total_chip}

    # -------------------------------------------------------------------------
    # v3.9.63 — popup barang TANPA HARGA DIHAPUS (double-click sel kolom
    # 'Tanpa Harga' — kolomnya tak ada lagi): daftar tanpa harga kini
    # ANAK TAB 'Tanpa Harga' GLOBAL (selalu terlihat + filter kategori
    # sendiri — lihat _build_noharga_tab/_render_noharga; popup per-resto
    # digantikan penuh).
    # -------------------------------------------------------------------------

    @staticmethod
    def _noharga_ket(harga_tampil) -> str:
        """Alasan pasangan tanpa harga — dari 'Harga Tampil' pairs:
        '-' = barang tak ada di 41.09; ber-'*' = satuan rekap tak
        ter-cover peta rasio (harga as-is ditampilkan).
        v3.11.59 — FIX (bug 4, LOW): kasus barang ADA di 41.09 tapi
        harga None (Qty=0 — janji fn_4109.build_harga_map "tetap masuk
        peta dgn harga None supaya view bisa menampilkan 'tanpa harga'
        secara eksplisit (bukan keliru dianggap tak ada di file)") kini
        dibedakan via penanda HARGA_41_KOSONG_LABEL — dulu kedua kasus
        identik '-' → label selalu "barang tak ada di 41.09" dan
        cabang "harga 41.09 kosong" = dead code."""
        s = str(harga_tampil or "").strip()
        if not s or s == "-":
            return "barang tak ada di 41.09 (09.Harga)"
        if "*" in s:
            return f"satuan tak terkonversi — harga 41.09: {s}"
        if s == HARGA_41_KOSONG_LABEL:
            return "harga 41.09 kosong (Qty 0 — barang ada di 09.Harga)"
        return "harga 41.09 kosong"

