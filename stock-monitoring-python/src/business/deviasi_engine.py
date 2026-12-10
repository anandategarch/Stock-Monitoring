"""deviasi_engine.py — DeviasiEngineMixin: engine KOMPUTASI murni (v3.23.0 — DECOUPLING P1).

Ekstraksi VERBATIM dari ``DeviasiView`` (src/ui/deviasi_view.py) —
formula TIDAK ditulis ulang: potongan source dipindah apa adanya.
class Tk lama MEWARIS Mixin ini (definisi tunggal — tidak ada duplikasi),
UI PySide6 mengimpor Mixin langsung (berhenti impor class widget Tk).
Kontrak atribut duck-typed: instance Tk & Qt sama-sama menyediakan
atribut instance yang dirujuk method (terbukti jalan duck-typed sejak
v3.21.0; daftar lengkap di laporan ekstraksi tools/).
"""
from __future__ import annotations

__all__ = ["DeviasiEngineMixin"]
import logging
import re

import numpy as np
import pandas as pd

from ..business.shared_state import SharedTanggalH
from ..pipeline.helpers import (
    map_unique,
    norm_nama_barang_key,
    norm_nama_barang_key_series,
    norm_nama_resto_key,
    norm_nama_resto_key_series,
)
from .anomali_shift import detect_shift_anomalies, shift_segment_text
from .cek_filter_base import TANPA_CEK, _cek_segments, cek_label_hit
from .com_analisa import COM_RENDAH_LABEL, COM_TINGGI_LABEL, com_gap_map
from .doc_codes import ri_balancing_docs
from .followup import CHECK_OFF, CHECK_ON, row_fingerprint
from .nominal_common import (
    _norm_name_lalu,
    _norm_resto_lalu,
    _norm_sat_lalu,
    fmt_rp_cell,
    lalu_fallback_keys,
    lookup_harga_pair,
)
from .po_keterangan import POTENSI_PO_LABEL, potensi_po_map, potensi_po_verifiable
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

_LOG = logging.getLogger("stock_monitoring.deviasi")

# v3.23.15 — PERF: pola header kolom _H±n PRECOMPILED module-level
# (dulu import re + re.match inline per panggilan _col_display_name).
_COL_H_RE = re.compile(r"^(.*)_H([+-]\d+)?$")

# v3.23.26 — LABEL nilai filter ⧩ kolom ✓ (status centang follow-up;
# user: "bisa difilter mana yang udah aku centang dan mana yang aku
# belum centang ... atau bisa sort juga pada bagian itu"): ✓ BUKAN
# kolom pivot (status ☑ dihitung per-baris saat render dari store) —
# popup ⧩ menawarkan DUA label ini; engine mencocokkannya via
# _apply_check_state_filter (mask _followup_check_mask).
CHECK_FILTER_ON = "☑ Sudah Dicentang"
CHECK_FILTER_OFF = "☐ Belum Dicentang"

def _fmt_selisih_gap(v: float) -> str:
    """v3.11.7 — format selisih di atas median utk segmen "COM Tinggi":
    bertanda, ribuan '.', desimal ',' (gaya format analisa lalu→kini —
    3-replace konsisten formatter app). v3.11.8 — dipakai juga arah
    "COM Rendah" (nilai dilaporkan NEGATIF: selisih di bawah median)."""
    return (f"{float(v):+,.1f}"
            .replace(",", "\u00a0").replace(".", ",")
            .replace("\u00a0", "."))

# v3.18.7 — kecocokan label ringkasan CEK (filter helper — user:
# "isi nya ringkasan aja misal: ACR TO BOM / COM RENDAH / COM TINGGI /
# BEDA TANGGAL / SHIFT DEVIASI dan lain lain jadi gak perlu sebut
# angka nya"): teks CEK dipecah segmen (' · ') — kecocokan bila segmen
# SAMA label atau ber-prefiks label + ' (' (detail angka) / ' +' /
# ' -' (persen analisa Qty) — 'COM Tinggi (+25)' cocok 'COM Tinggi';
# 'Peningkatan Qty +25,0%' cocok 'Peningkatan Qty'; segmen detail
# shift 'Level ×6,0 tgl 23 (…)' tak pernah cocok label (tak disyaratkan).
# Case-insensitive (label kanonik & segmen dinormalisasi lower).
# v3.19.1 — definisi dipindah ke cek_filter.py (bar multi-pilih memakai
# kecocokan sama); alias utk pemanggil lama (test §115 import dari sini).
_cek_label_hit = cek_label_hit



class DeviasiEngineMixin:
    """Engine deviasi GR/PCS (pivot pasangan · filter · CEK label · analisa · formatting) — ekstraksi verbatim dari DeviasiView Tk; dipakai Tk & Qt."""

    # v3.23.19 — HIGHLIGHT RESTO KONFIGURABEL: set code resto (strip+upper
    # — match case-insensitive) yang sel kolom Resto tab Deviasi GR/PCS
    # diberi bg amber (payload 'resto_khusus_cells' → view Qt _merge_hl /
    # view Tk tag 'resto_khusus_cell'). RESTORE fitur era v3.11.40
    # (RESTO_KHUSUS hardcode {MLGPAR, BDGSEK} — dibongkar v3.23.17 FIX-1
    # atas permintaan user) kini DRIVEN-CONFIG: sumber = config.json key
    # 'RestoHighlight' (dipilih user di tab ⚙️ Config kartu Highlight Resto
    # → SharedRestoHighlight → engine resto_highlight). Default frozenset() = TANPA
    # highlight = identik output v3.23.17–18 (payload key [] — kontrak
    # polos lama; view Qt/Tk .get() default [] aman di kedua UI).
    resto_highlight: frozenset = frozenset()

    COLUMNS = [
        ("✓", 34, "center"),
        ("Resto", 70, "w"),
        ("Nama Barang", 180, "w"),
        ("Satuan", 50, "w"),
        # v3.9.29 — kolom KATEGORI DIHAPUS dari tabel (user: "hapus kolom
        # kategori di tab deviasi gr dan pcs karna sudah ada filter di
        # atasnya") — combobox KATEGORI di kartu Filter tetap; nilai tetap
        # hidup di pivot internal (filter post-pivot baris 1471).
        # v3.9.49 — kolom AKTIF/NON DIHAPUS dari tabel (user: "kolom Aktif
        # dan non aktif pindah ke bagian filter dekat kategori") — kini
        # combobox AKTIF/NON di kartu Filter (samping KATEGORI); nilai
        # tetap dihitung internal (CEK 'Kosong (AKTIF)'/'Non Aktif
        # (Masih Stok)' + snapshot
        # follow-up 'aktif' — baris dibangun dari cols_np, bukan COLUMNS).
        ("SO_H-2", 70, "e"),
        ("SO_H-1", 70, "e"),
        ("In_H-1", 70, "e"),
        ("SO_H", 70, "e"),
        ("In_H", 70, "e"),
        ("SO_H+1", 70, "e"),
        ("In_H+1", 70, "e"),
        # v3.20.1 — KOLOM RANK pengganti "SO_H+2" (user: "Hapus Kolom
        # SO 27 dalam arti H = 25 dan buat analisa baru yaitu Rank per
        # group Nama Barang dengan rankingkan absolute kuantiti
        # deviasi ... Tempatkan kolom Rank pada SO 27 jika H = 25 ya
        # sebagai gantinya"): heading 'SO 27' = kolom SO_H+2 saat H=25.
        # Rank = peringkat |Deviasi| per grup Nama Barang (1 = terbesar,
        # ikat method='min' — pola sheet asli user 13,13,13,16; deviasi
        # 0 = tanpa peringkat '-'). Data SO_H+2 TETAP dihitung internal
        # (snapshot so_p2 follow-up — pola Out_H/BK_H v3.9.34).
        ("Rank", 50, "center"),
        ("Sistem", 80, "e"),
        ("Deviasi", 80, "e"),
        # v3.9.34 — kolom Nominal (Harga 41.09 × Deviasi) + Out_H/BK_H
        # dihapus dari tampilan (permintaan user; nilai internal TETAP
        # dihitung utk Stok Seharusnya W=SO(H-1)+IN−BK−OUT & CEK).
        ("Nominal", 100, "e"),
        # v3.11.30 — RANK DIHAPUS TOTAL dari CEK (user: "hapus aja rank
        # dari kolom cek di tab deviasi gr dan deviasi pcs") — era
        # v3.11.27-29 (kolom Rank → segmen "Rank N" di teks CEK) ditutup.
        # v3.9.18 — kolom Max Deviasi / ACR / Total ACR DIHAPUS dari
        # tampilan (permintaan user); nilainya TETAP dihitung internal
        # (CEK "ACR to BOM" · Dev to BOM% · Stok Seharusnya ikut pakai).
        ("Dev to BOM%", 85, "e"),      # Deviasi / Total ACR (Loss Surplus to BOM)
        # v3.9.51 — "Stok Seharusnya" (W sheet, v3.9.27) DIHAPUS dari
        # TAMPILAN (user: "Stock seharusnya hide pada deviasi gr dan
        # deviasi pcs ganti dengan Deviasi bulan lalu sama seperti di
        # tab laporan deviasi secara kuantiti") — rumus W tetap dihitung
        # INTERNAL utk kondisi CEK-3 'Hitung Manual' (stok =
        # so_m1+in_h−bk_h−out_h, blok CEK di bawah).
        # v3.9.53 — sumber DIGANTI: DEV Lalu FILE deviasi (tab ⚖ Komparasi) —
        # nilai ASLI bertanda + minggu/bulan MENYESUAIKAN H (dulu Σ 3.DEVIASI
        # rekap lalu -25..-31 — cakupan terbatas, tak sebanding angka resmi).
        ("Dev. Bulan Lalu", 95, "e"),
        # v3.9.51 — CEK 120 → 210: label anomali + segmen analisa deviasi
        # lalu→kini (dipisah ' · '). v3.11.7 — SEMUA label anomali
        # terpicu kini ikut bergabung ' · ' (urutan prioritas) + segmen
        # "COM Tinggi" (COM vs ACR — lihat com_analisa).
        # v3.11.30 — TANPA prefiks Rank (dihapus total — user).
        ("CEK", 210, "w"),
    ]

    # v3.9.18 — kolom yang di-HIGHLIGHT latar lembut (permintaan user:
    # "highlight kolom deviasi dan kolom SO H") — tag cell Tk 9.
    HIGHLIGHT_COLS = ("Deviasi", "SO_H")

    HIGHLIGHT_BG = "#fef3c7"   # amber-100 — latar lembut, teks tetap terbaca

    # v3.9.51 — ANALISA DEVIASI LALU→KINI di CEK (label = kata user;
    # klasifikasi mirror mode 📈 Analisa tab 📋 Laporan Deviasi).
    # v3.13.0 — RENAME basis QTY eksplisit (merge analisa % vs tab 💰):
    # "Tertinggi" menyesatkan (Rank dihapus v3.11.30 — label hanya
    # berarti melewati toleransi) & % NOMINAL tab 💰 bisa bertentangan
    # arah dgn % qty absolut-disini → label menyebut basisnya. Parser
    # sort/_ANALISA_PCT_RE tak berubah (regex baca ±p% di mana pun);
    # followup._ANALISA_PREFIXES mengenali prefix LAMA+BARU (entri
    # persisten lama tetap berprefiks 'Analisa: ').
    ANALISA_NAIK_TXT = "Peningkatan Qty"

    ANALISA_TURUN_TXT = "Penurunan Qty"

    ANALISA_ARAH_TXT = "Berubah Arah"

    # Toleransi 'Stabil' analisa lalu→kini (mirror TOL_ABS/TOL_REL
    # komparasi — selisih ≤ ini tak diberi label analisa).
    _LALU_TOL_ABS = 1.0

    _LALU_TOL_REL = 0.0001

    # v3.9.51 — label anomali check kanonik (urutan np.select CEK):
    # pembanding hitungan 'CEK n' footer & pembeda dari segmen analisa.
    # v3.11.7 — +Hilang dari Pencatatan & Naik Drastis; v3.11.9 — +BOM 0.
    # v3.13.0 — "Kosong/Non Aktif" DIPECAH ("Kosong (AKTIF)" + "Non
    # Aktif (Masih Stok)") & +varian "Turun Drastis (SO Tidak
    # Diinput)" → 12 label; v3.18.1 +"Shift Deviasi" → 13 label; footer
    # 'CEK n' tetap menghitung BARIS ber-label utama kanonik
    # (semantik tak berubah). v3.20.0 — +"Tanpa Sistem" → 14 label
    # (Saldo SO rekap ADA di H namun pasangan TAK ada di peta saldo
    # sistem 42.17 — lihat kondisi cond_tanpa_sistem). v3.20.1 — fix
    # user: "Tanpa Sistem" kini mensyaratkan so_h ≠ 0 (SO rekap 0 =
    # saldo KOSONG — analisa palsu saat SO 0 & sistem 0 / sistem > 0).
    # v3.23.18 — gap SIMETRIS (user: "itu kondisi di mana saldo sistem
    # ada saldo nya dan saldo kolom H tidak ada atau sebaliknya?"):
    # arah (a) 42.17 ≠0 & kolom H kosong ikut ber-label (lihat blok
    # kondisi cond_tanpa_sistem).
    _CEK_CHECK_LABELS = (
        "Promix 04", "RI Balancing", "Tanpa Sistem", "Kosong (AKTIF)",
        "Non Aktif (Masih Stok)", "Beda Tanggal", "Hitung Manual",
        "Hilang dari Pencatatan", "Turun Drastis",
        "Turun Drastis (SO Tidak Diinput)", "Naik Drastis",
        "Shift Deviasi",
        "ACR to BOM", "BOM 0")

    # v3.18.7 — LABEL RINGKASAN utk FILTER HELPER CEK (user: "terus coba
    # cek di kolom Cek tab deviasi gr dan pcs itu seperti nya perlu
    # helper filter. Buat filter seperti Akfit/non yaa jadi nama filter
    # nya CEK dan isi nya ringkasan aja misal: ACR TO BOM / COM RENDAH /
    # COM TINGGI / BEDA TANGGAL / SHIFT DEVIASI dan lain lain jadi gak
    # perlu sebut angka nya kalau di filter helper ini"): 14 label utama
    # kanonik (v3.20.0 +Tanpa Sistem) + segmen analisa yang bisa muncul
    # di teks CEK — TANPA
    # angka. Kecocokan: segmen teks CEK ber-prefiks label (lihat
    # _cek_label_hit — 'COM Tinggi (+25)' cocok 'COM Tinggi'; label
    # 'Turun Drastis' juga menampung varian '(SO Tidak Diinput)').
    _CEK_FILTER_LABELS = _CEK_CHECK_LABELS + (
        "COM Tinggi", "COM Rendah", "Potensi PO belum dibuat",
        "Beda dari Resto Lain", "Peningkatan Qty", "Penurunan Qty",
        "Berubah Arah")

    # =========================================================================
    # ✓ FOLLOW-UP (v3.2) — klik sel ✓ = daftarkan / keluarkan
    # =========================================================================
    @staticmethod
    def _fp_stable(row: dict) -> str:
        """FIX 6d1-01 — fingerprint STABIL: bagian 'cek' dinetralkan.

        row_fingerprint (followup.py) menggabung label CEK ke md5 — label
        itu VOLATIL: berubah oleh ambang ACR to BOM (kartu Filter — CEK
        kondisi ke-5) / ambang COM Tinggi-Rendah (v3.11.12 — spinbox
        kartu Filter, segmen COM) / file deviasi bulan lalu (tab ⚖ —
        segmen analisa lalu→kini jadi snap['cek']) TANPA baris data
        berubah → fp berubah → centang
        ✓ hilang senyap + entri orphan menetap di followup.json. Identitas
        stabil = 8 field v3.2 (asal|resto|barang|satuan|h|so|sistem|
        deviasi); format/urutan field row_fingerprint dipertahankan,
        bagian 'cek' dikosongkan (entri lama yang kebetulan ber-cek kosong
        otomatis match persis). Entri lama ber-cek tak match string →
        dicocokkan lewat _legacy_fp_index / _followup_keys_for."""
        return row_fingerprint({**row, "cek": ""})

    def _legacy_fp_index(self) -> dict:
        """FIX 6d1-01 — {fp-stabil → kunci-aktual} entri store LAMA.

        Entri followup.json era pra-fix berkunci fp yang memuat label
        'cek' saat dicentang — kunci itu TIDAK match fp stabil string-nya,
        tapi identitas stabilnya (dihitung ulang dari snapshot entri)
        tetap sama → dicocokkan via index ini. Thread worker aman: iterasi
        di-snapshot dulu (RuntimeError bila store dimutasi bersamaan →
        index kosong, fallback has(fp) saja)."""
        store = self.store
        if store is None or not store.rows:
            return {}
        try:
            items = list(store.rows.items())
        except RuntimeError:      # dict dimutasi main thread saat iterasi
            return {}
        idx: dict = {}
        for k, s in items:
            # snapshot json selalu dict (divalidasi FollowUpStore.load);
            # row_fingerprint total utk input mapping json.
            sid = self._fp_stable(s)
            if sid != k:
                idx.setdefault(sid, k)
        return idx

    def _followup_keys_for(self, fp: str, snap: dict | None = None) -> list:
        """FIX 6d1-01 — SEMUA kunci store yang mewakili baris ber-fp stabil:
        kunci stabil itu sendiri + entri lama ber-identitas sama (era
        fp-volatil bisa meninggalkan >1 entri per baris — uncheck
        menyapu semuanya, entri orphan tidak menetap).

        v3.12.3 — ``snap`` diberikan (jalur klik ✓ / render) → entri
        ber-PASANGAN-sama ikut tersapu: kunci pasangan+satuan sama
        (entri IMPOR / entri era nilai-tergeser — ☑ di baris ini bisa
        datang dari entri yang fp-nya tak lagi cocok). Tanpa snap =
        perilaku lama murni (fp + identitas-stabil)."""
        store = self.store
        if store is None:
            return []
        try:
            items = list(store.rows.items())
        except RuntimeError:
            return [fp] if store.has(fp) else []
        keys: list = []

        def _add(k: str) -> None:
            if k and k not in keys:
                keys.append(k)

        # v3.12.3 — pencocokan PASANGAN (hanya bila snapshot baris ada)
        if snap is not None:
            for k in self._pair_matched_keys(snap, self._pair_key_index()):
                _add(k)
        for k, s in items:
            if k == fp:
                _add(k)
                continue
            if self._fp_stable(s) == fp:
                _add(k)
        return keys

    # ------------------------------------------------------------------
    # v3.12.3 — ☑ LEVEL PASANGAN (entri IMPOR / nilai-tergeser)
    # ------------------------------------------------------------------
    @staticmethod
    def _pair_key_parts(snap: dict) -> tuple[str, str, str]:
        """(resto, barang, satuan) ternormalisasi — kunci pasangan baris
        deviasi / snapshot follow-up. Normalisasi sama dgn
        followup.auto_resolve (norm_nama_resto_key / norm_nama_barang_key
        dari pipeline.helpers — ejaan/casing/spasi ganda tak memutus
        kecocokan); satuan di-upper + strip (entri IMPOR = '')."""
        return (
            norm_nama_resto_key(snap.get("resto", "") or ""),
            norm_nama_barang_key(snap.get("barang", "") or ""),
            str(snap.get("satuan", "") or "").strip().upper(),
        )

    def _pair_key_index(self) -> dict:
        """v3.12.3 — {(resto, barang, satuan) → [kunci store]} SELURUH
        entri follow-up (asal apapun — termasuk IMPOR). Dipakai
        pencocokan ☑ level PASANGAN: entri impor v3.12.2 (asal IMPORT,
        satuan '' — format export tak membawa satuan/asal) dan entri
        era nilai-tergeser tetap terdeteksi di baris pasangan sama walau
        fp-nya tak lagi cocok (user: "ada keterangan ... kalau row ini
        sudah masuk follow up gak?"). Thread worker aman: iterasi
        di-snapshot dulu (RuntimeError → index kosong, fallback fp
        saja — pola _legacy_fp_index)."""
        store = self.store
        if store is None or not store.rows:
            return {}
        try:
            items = list(store.rows.items())
        except RuntimeError:      # dict dimutasi main thread saat iterasi
            return {}
        idx: dict = {}
        for k, s in items:
            idx.setdefault(self._pair_key_parts(s), []).append(k)
        return idx

    def _pair_matched_keys(self, snap: dict, pair_idx: dict) -> list:
        """v3.12.3 — kunci store yang cocok level PASANGAN dgn baris
        ``snap``: entri ber-satuan SAMA (pasangan yang sama) + entri
        ber-satuan KOSONG (impor — format export tak membawa satuan,
        cocok di tab pasangan mana pun). Entri ber-satuan BERBEDA (GR vs
        PCS) tidak pernah cocok — pasangan tetap terisolasi per tab."""
        if not pair_idx:
            return []
        r, b, s = self._pair_key_parts(snap)
        out: list = []
        for key in ((r, b, s), (r, b, "")):
            for k in pair_idx.get(key) or ():
                if k not in out:
                    out.append(k)
        return out

    # ------------------------------------------------------------------
    # v3.23.26 — FILTER KOLOM ✓ (status centang follow-up) + RESTO
    # HIGHLIGHT (user: "bisa difilter mana yang udah aku centang dan
    # mana yang aku belum centang ... atau bisa sort juga pada bagian
    # itu" + "pada fitur highlight resto itu kan hanya mewarnai resto
    # nya nah sekarang buat jadi bisa difilter juga")
    # ------------------------------------------------------------------
    def _followup_check_mask(self, filtered, st) -> pd.Series:
        """v3.23.26 — status ☑/☐ follow-up per baris pivot: True = baris
        TAMPIL ☑ di tabel (WYSIWYG).

        Kontrak PERSIS loop render ``_prepare_rows``: fingerprint stabil
        ``_fp_stable(snap)`` + ``store.has(fp)`` + index entri lama
        ``_legacy_fp_index`` + pencocokan PASANGAN ``_pair_matched_keys``
        — baris yang lolos mask ini = baris ber-``CHECK_ON`` di payload
        render. Tanpa store / store kosong → semua False (belum ada
        yang dicentang)."""
        store = self.store
        n = len(filtered)
        if store is None or n == 0:
            return pd.Series([False] * n, index=filtered.index)
        legacy_fp = self._legacy_fp_index()
        pair_idx = self._pair_key_index()
        asal = f"DEVIASI {self.satuan_mode}"
        h = st["tanggal_h"]
        raw = {c: filtered[c].to_numpy() for c in
               ("Resto", "Nama Barang", "Satuan", "AKTIF/NON", "CEK")}
        num = {c: pd.to_numeric(filtered[c], errors="coerce")
               .fillna(0).to_numpy(dtype="float64")
               for c in ("SO_H-2", "SO_H-1", "SO_H", "Sistem",
                         "Deviasi", "SO_H+1", "SO_H+2", "Dev to BOM%")}
        out = np.zeros(n, dtype=bool)
        for i in range(n):
            snap = {
                "asal": asal,
                "resto": str(raw["Resto"][i]),
                "barang": str(raw["Nama Barang"][i]),
                "satuan": str(raw["Satuan"][i]),
                "aktif": str(raw["AKTIF/NON"][i]),
                "h": h,
                "so": float(num["SO_H"][i]),
                "sistem": float(num["Sistem"][i]),
                "deviasi": float(num["Deviasi"][i]),
                "cek": _cek_segments(str(raw["CEK"][i]))[0].strip(),
                "so_m2": float(num["SO_H-2"][i]),
                "so_m1": float(num["SO_H-1"][i]),
                "so_p1": float(num["SO_H+1"][i]),
                "so_p2": float(num["SO_H+2"][i]),
                "loss_bom": float(num["Dev to BOM%"][i]),
            }
            fp = self._fp_stable(snap)
            if (store.has(fp) or fp in legacy_fp
                    or bool(self._pair_matched_keys(snap, pair_idx))):
                out[i] = True
        return pd.Series(out, index=filtered.index)

    def _apply_check_state_filter(self, filtered, st, sel):
        """v3.23.26 — terapkan filter kolom ✓ (label CHECK_FILTER_ON /
        CHECK_FILTER_OFF dari popup ⧩). Semantik parity funnel kolom
        lain: seleksi kosong [] = 0 baris (disengaja); kedua label =
        no-op (semua baris); label tak dikenal = 0 baris (jujur —
        tidak ada nilai yang cocok)."""
        want = {str(v) for v in (sel or ())}
        want_on = CHECK_FILTER_ON in want
        want_off = CHECK_FILTER_OFF in want
        if want_on and want_off:
            return filtered
        if not (want_on or want_off):
            return filtered.iloc[0:0]
        mask = self._followup_check_mask(filtered, st)
        return filtered[mask if want_on else ~mask]

    def _filtered_pivot(self, exclude_col: str | None = None):
        """v3.9.19 — baris pivot YANG TAMPIL SAAT INI (permintaan user:
        "isi filter harus menampilkan data yang ada aja bukan termasuk
        data yang tidak ada"): mode Satuan + filter KATEGORI + filter
        header kolom LAIN (kolom `exclude_col` sendiri dikecualikan —
        perilaku AutoFilter Excel: daftar nilai = nilai yang TERLIHAT).
        VEKTOR (pivot di-cache) — murah, dipanggil saat popup dibuka."""
        pivot_df = self._cached_pivot
        if pivot_df is None or pivot_df.empty:
            return pivot_df
        filtered = pivot_df
        # mode Satuan (GR / non-GR) — baris tampil per tab
        # v3.11.10 — FIX (audit 3-a) bug #7: normalisasi strip+upper —
        # SATUAN 'GR ' (trailing space, 57 nilai di data user — README
        # v3.9.42) kini masuk tab GR, konsisten dgn scoping dropdown
        # KATEGORI (strip+upper, _update_kategori_values) & jalur
        # norm_sat (probe p16: G2 'GR ' mendarat di tab GR, bukan PCS).
        _sat_u = filtered["Satuan"].astype(str).str.strip().str.upper()
        if self.satuan_mode == "GR":
            filtered = filtered[_sat_u == "GR"]
        else:
            filtered = filtered[_sat_u != "GR"]
        # filter KATEGORI combobox
        if self._kategori_sel and "KATEGORI" in filtered.columns:
            # v3.9.45 — REKONSILIASI dua keluhan user: (v3.9.44) barang
            # tanpa kategori master (KATEGORI '-' — contoh BUMBU PASTA
            # KUAH 100383) tidak boleh lenyap senyap → passthrough di
            # seleksi DEFAULT Deviasi; (v3.9.45) "ganti kategori tidak
            # terjadi apa apa" — passthrough UNIVERSAL v3.9.44 + master
            # yang men-cover sebagian barang (90% baris '-') bikin
            # filter no-op → seleksi eksplisit lain kini STRICT + entry
            # KATEGORI_BLANK_LABEL utk khusus baris tanpa kategori.
            if self._kategori_sel == KATEGORI_BLANK_LABEL:
                filtered = filtered[
                    kategori_blank_mask(filtered["KATEGORI"])]
            elif kategori_filter_mask(filtered["KATEGORI"],
                                      self._kategori_sel) is not None:
                # v3.9.49 — entri GABUNGAN default (kategori Rekap Mentah).
                # v3.9.53 — kini STRICT: HANYA nilai kategori yang cocok
                # (user: "kok ada nama barang yang bukan kategori COM
                # Deviasi + Packaging Deviasi misal BASKOM STAINLESS 18 CM
                # ... coba cek apa ini bug?" — passthrough blank v3.9.45(a)
                # membuat barang TANPA kategori ikut tampil di seleksi
                # default; proteksi kelas 100383 kini dipenuhi kategori
                # rekap v3.9.49 — kelas tanpa kategori = entry
                # '(Tanpa Kategori)' + jumlahnya dinyatakan di status,
                # tidak lenyap senyap). Popup ⧩ konsisten dgn tabel.
                filtered = filtered[kategori_filter_mask(
                    filtered["KATEGORI"], self._kategori_sel)]
            elif kategori_passthrough(self._kategori_sel):
                _blank = kategori_blank_mask(filtered["KATEGORI"])
                filtered = filtered[
                    (filtered["KATEGORI"].astype(str)
                     == str(self._kategori_sel))
                    | _blank]
            else:
                filtered = filtered[
                    filtered["KATEGORI"].astype(str)
                    == str(self._kategori_sel)]
        # filter header kolom lain (nilai TERFORMAT — identik render)
        # v3.12.1 — FIX filter: seleksi popup ber-LABEL tampilan ('␣' /
        # '(Kosong)') — cocokkan mentah ATAU label (pola v3.11.10 clone).
        for col, sel in self._col_sel.items():
            if sel is None or col == exclude_col:
                continue
            if col in filtered.columns:
                fmt = self._format_col_series(col, filtered[col])
                filtered = filtered[filter_disp_mask(fmt, sel)]
        return filtered

    def _filtered_pivot_st(self, st: dict, exclude_col: str | None = None):
        """v3.23.9 — varian MURNI (state eksplisit) dari ``_filtered_pivot``.

        Latar (audit v3.23.9 P0): popup ⧩ PySide6 membangun daftar nilai
        dari ``model.dataframe`` = hasil filter SUDAH-AKTIF (termasuk
        filter kolom itu sendiri) → setelah memfilter satu Resto, nilai
        resto lain LENYAP dari popup (tidak bisa ganti pilihan tanpa
        reset — keluhan user). ``_filtered_pivot`` versi Tk membaca
        atribut VIEW (``self._col_sel``/``self._kategori_sel``) yang
        tidak dimiliki engine headless Qt → metode ini menerima state
        filter via dict ``st`` (kontrak sama dgn ``_prepare_rows``)
        sehingga murni, mudah diuji, dan bisa dipakai Tk & Qt.

        Kontrak daftar nilai popup (AutoFilter Excel):
        - sumber = pivot PENUH (``_cached_pivot``), bukan tabel tampil;
        - mode Satuan (GR / non-GR) tetap mengisolasi tab;
        - KATEGORI + AKTIF/NON + CEK multi-pilih + ⧩ kolom LAIN
          dihormati (urutan & semantik mask PERSIS ``_prepare_rows``);
        - filter kolom ``exclude_col`` sendiri DIKECUALIKAN — nilai
          yang pernah/dis sedang dipilih tetap ditawarkan;
        - return DataFrame (bisa kosong = popup empty-state, BUKAN
          berarti "semua nilai terpilih").
        """
        pivot_df = self._cached_pivot
        if pivot_df is None or pivot_df.empty:
            return pivot_df
        filtered = pivot_df
        # mode Satuan — normalisasi strip+upper (mirror _prepare_rows)
        _sat_u = filtered["Satuan"].astype(str).str.strip().str.upper()
        if self.satuan_mode == "GR":
            filtered = filtered[_sat_u == "GR"]
        else:
            filtered = filtered[_sat_u != "GR"]
        # filter KATEGORI (mask PERSIS _prepare_rows — st["kategori"])
        kat = st.get("kategori")
        if kat and "KATEGORI" in filtered.columns:
            if kat == KATEGORI_BLANK_LABEL:
                filtered = filtered[kategori_blank_mask(filtered["KATEGORI"])]
            elif kategori_filter_mask(filtered["KATEGORI"], kat) is not None:
                filtered = filtered[kategori_filter_mask(
                    filtered["KATEGORI"], kat)]
            elif kategori_passthrough(kat):
                _blank = kategori_blank_mask(filtered["KATEGORI"])
                filtered = filtered[
                    (filtered["KATEGORI"].astype(str) == str(kat)) | _blank]
            else:
                filtered = filtered[
                    filtered["KATEGORI"].astype(str) == str(kat)]
        # filter AKTIF/NON (mask PERSIS _prepare_rows — st["aktif"])
        akt = st.get("aktif")
        if akt and "AKTIF/NON" in filtered.columns:
            if akt == "(Kosong)":
                filtered = filtered[kategori_blank_mask(filtered["AKTIF/NON"])]
            else:
                _a = filtered["AKTIF/NON"].astype(str).str.strip().str.upper()
                filtered = filtered[_a == str(akt).strip().upper()]
        # filter CEK multi-pilih (PERSIS _prepare_rows — st["cek"])
        cek = st.get("cek")
        if cek:
            _labs = {str(x).strip() for x in cek}
            _hit_labs = {l.lower() for l in _labs if l != TANPA_CEK}
            _tanpa = TANPA_CEK in _labs
            filtered = filtered[filtered["CEK"].astype(str).map(
                lambda t: any(_cek_label_hit(t, _l) for _l in _hit_labs)
                or (_tanpa and (not str(t).strip()
                                or str(t).strip() == "-")))]
        # filter ⧩ kolom LAIN (kecuali exclude_col — PERSIS _prepare_rows)
        for col, sel in (st.get("col_sel") or {}).items():
            if sel is None or col == exclude_col:
                continue
            if col in filtered.columns:
                fmt = self._format_col_series(col, filtered[col])
                filtered = filtered[filter_disp_mask(fmt, sel)]
        # v3.23.26 — filter resto highlight + kolom ✓ (PERSIS
        # _prepare_rows — popup ⧩ kolom lain mencerminkan KEDUA filter;
        # exclude_col='✓' = popup kolom ✓ menghitung nilai TANPA filter
        # ✓ sendiri — AutoFilter Excel).
        if st.get("resto_hl"):
            _hl = self.resto_highlight
            if _hl:
                _ru = filtered["Resto"].astype(str).str.strip().str.upper()
                filtered = filtered[_ru.isin(_hl)]
            else:
                filtered = filtered.iloc[0:0]
        _chk_sel = (st.get("col_sel") or {}).get("✓")
        if _chk_sel is not None and exclude_col != "✓" \
                and not filtered.empty:
            filtered = self._apply_check_state_filter(filtered, st,
                                                      _chk_sel)
        return filtered

    def _cek_display_text(self, txt) -> str:
        """v3.20.0 — teks CEK utk SEL TABEL sesuai mode tampilan.

        Mode Ringkas (self.cek_ringkas=True): label utama
        (segmen pertama — penentu warna baris/prioritas/footer) + badge
        '+n' dengan n = jumlah segmen lain, mis. 'Turun Drastis +2'.
        Segmen tunggal / sel kosong tampil apa adanya. Mode Lengkap
        (self.cek_ringkas=False, DEFAULT v3.23.8 — permintaan user):
        teks gabungan utuh ' · ' (perilaku lama PERSIS). Teks MENTAH
        tetap utuh di _cek_map (tooltip/sort/parser/follow-up).
        """
        t = str(txt or "").strip()
        if not self.cek_ringkas or not t or t == "-":
            return str(txt) if txt else ""
        # v3.23.5 — AUDIT FIX 1-d#2 (deep audit): split PAREN-AWARE
        # (_cek_segments) — label 'Beda dari Resto Lain (Surplus · 3/3
        # resto lain Defisit)' & detail shift 'Level ×N tgl X (a → b ·
        # N hari)' mem-embed ' · ' DI DALAM kurung; split polos memotong
        # di tengah → sel 'Beda dari Resto Lain (Surplus +1' (kurung tak
        # tertutup) + badge +n MENGGELEMBUNG + snapshot follow-up
        # terpotong. Segmen utuh = label utama + badge akurat.
        parts = _cek_segments(t)
        if len(parts) <= 1:
            return t
        return f"{parts[0].strip()} +{len(parts) - 1}"

    def _format_col_series(self, col: str, series):
        """Format kolom → string tampilan (identik render tabel).
        v3.9.51: Nominal → Currency Rp; Dev. Bulan Lalu → format khusus
        (NaN vs 0 dibedakan); CEK → LABEL UTAMA (sebelum ' · ') supaya
        popup ⧩ & APPLY tetap mengelompokkan label anomali check.
        v3.23.15 — PERF (zero-logic): unique-first twin (map_unique) —
        formatter hanya utk nilai UNIK; hasil per-elemen IDENTIK .map
        (bukti §6/§8 harness — semua formatter float-coercing/string-
        based = invariant-ekualitas; baris NA per-baris apa adanya)."""
        if col == "Dev to BOM%":
            return map_unique(series, self._fmt_pct)
        if col == "Rank":
            # v3.20.1 — NaN (deviasi 0 → tanpa peringkat) → 0 → '-'
            # identik sel tabel (pola Nominal v3.9.34 — NaN mentah akan
            # tampil string kosong di popup ⧩, inkonsisten dgn sel).
            return map_unique(series.fillna(0), self._fmt_num)
        if col == "Nominal":
            # v3.9.34 — NaN (tanpa harga) → 0 → '-' identik sel tabel
            # (NaN mentah akan tampil string kosong di popup ⧩ —
            # inkonsisten dgn tabel). v3.9.51 — format Currency Rp.
            return map_unique(series.fillna(0), fmt_rp_cell)
        if col == "Dev. Bulan Lalu":
            return map_unique(series, self._fmt_dev_lalu)
        if col == "CEK":
            # v3.9.51 — nilai popup = label utama; analisa lalu→kini
            # hanyalah segmen teks (mis. 'Turun Drastis · Penurunan
            # Qty -25,3%' → entri 'Turun Drastis').
            # v3.23.5 — AUDIT FIX 1-d#2: split PAREN-AWARE (segmen
            # ber-kurung utuh — 'Beda dari Resto Lain (…)' kini label
            # utama PENUH, bukan '…(Surplus').
            return map_unique(
                series.astype(str),
                lambda s: _cek_segments(s)[0].strip())
        return map_unique(series, self._fmt_num)

    # =========================================================================
    # LOGIKA (identik versi lama)
    # =========================================================================
    def _col_display_name(self, col_name: str) -> str:
        # v3.23.15 — PERF: re-match PRECOMPILED module-level (dulu
        # import re + pola inline per panggilan header; perilaku sama).
        h = self.tanggal_h
        m = _COL_H_RE.match(col_name)
        if m:
            prefix = m.group(1)
            offset_str = m.group(2)
            offset = int(offset_str) if offset_str else 0
            date = h + offset
            # FIX 6d1-03 — tanggal 0 / −1 TIDAK pernah ada sebagai tanggal
            # (rekap bulan lalu memakai kunci −1 = saldo penutupan):
            # header lama 'SO_0'/'SO_-1' men-label tanggal yang tak pernah
            # ada. Kolom ber-date 0 menampilkan penutupan bulan lalu
            # (pemetaan 0→−1 fix 48-b) → label jujur '…_lalu'; date < 0
            # (H=1, SO dua hari sebelum tanggal 1 — nilai dinolkan di
            # _compute_pivot) → label '…_—' dengan sel '-'.
            if date == 0:
                return f"{prefix}_lalu"
            if date < 0:
                return f"{prefix}_\u2014"
            return f"{prefix}_{date}"
        return col_name

    # =========================================================================
    # DATA LOADING
    # =========================================================================
    def _default_h_from_data(self, data) -> int | None:
        """v3.9.22 — tanggal SO NONZERO terakhir (positif) dari data:
        default TANGGAL H saat data dimuat. Baris template 0 tidak dihitung
        (kalau dihitung, kolom template 27..31 akan melompatkan H ke 31).
        Return None bila tidak ada baris SO → pemanggil memakai nilai
        state/fallback.

        v3.11.11 — SNAP ke hari SO STANDAR {7,14,25} terdekat ke belakang
        (user: "nilai H bisa gak detect tanggal terdekat? ... H itu umum
        nya hanya 7, 14, dan 25 aja" — SUPERSEDES permintaan lama v3.9.22
        "tanggal 26 bukan 25"): tanggal SO terakhir 26/27/28 (koreksi
        terlambat dsb.) kini di-snap ke 25; 15..24 → 14; 8..13 → 7.
        Deteksi TETAP berbasis data (bukan kalender hari ini) supaya file
        bulan lama pun disnap relatif ke datanya sendiri."""
        if data is None or getattr(data, "empty", True):
            return None
        if "JENIS" not in getattr(data, "columns", []):
            return None
        so = data[data["JENIS"] == "1.SO"]
        if so.empty:
            return None
        t = pd.to_numeric(so["Tanggal"], errors="coerce")
        v = pd.to_numeric(so["NILAI"], errors="coerce").fillna(0)
        m = (t >= 1) & (v != 0)
        if not bool(m.any()):
            return None
        h = int(t[m].max())
        h = max(1, min(h, 31))
        # v3.11.11 — snap ke hari standar (contoh: 26→25, 20→14, 30→25)
        return SharedTanggalH.detect_standard_h(h)

    # =========================================================================
    # PIVOT COMPUTATION (v3.2 — VEKTORISASI numpy, hasil identik versi lama)
    # =========================================================================
    def _compute_pivot(self, data: pd.DataFrame | None = None,
                       h: int | None = None,
                       lalu_map: dict | None = None,
                       lalu_label: str | None = None) -> pd.DataFrame:
        """FIX D-01 (audit 2-d): data/h bisa di-pass eksplisit (identitas
        yang dicapture worker) — default membaca self.* (kompatibel
        pemanggilan lama/test).

        v3.9.53 — lalu_map/lalu_label: peta {(resto_norm, bahan_norm,
        satuan_norm): qty} + label 'WEEK n · <bulan>' dari FILE deviasi
        (dibangun work()
        via dev_lalu_qty_map sekali per job — pivot di-cache ber-identitas
        file). None/{} = tanpa file → kolom Dev. Bulan Lalu semua NaN
        (tampil '-')."""
        if data is None:
            data = self.data
        if h is None:
            h = self.tanggal_h
        if data is None or data.empty:
            return pd.DataFrame()

        df = data

        # cache to_numeric(Tanggal) per objek data (hindari recompute tiap H)
        # FIX D-01: di-key IDENTITAS objek — reset/reset-silang dari main
        # thread tidak bisa membuat cache milik data lain terpakai.
        tnum = self._tnum if self._tnum_data is df else None
        if tnum is None:
            tnum = pd.to_numeric(df["Tanggal"], errors="coerce")
            self._tnum = tnum
            self._tnum_data = df

        # v3.11.1 — kunci PENUTUPAN nyata (audit 12-a/12-b bug 4): kunci
        # negatif TERKECIL yang ber-baris SO (rekap lalu = −25..−31 →
        # penutupan = −30/−31, hari TERAKHIR bulan lalu). Premis lama fix
        # 48-b "−1 = saldo penutupan bulan lalu" SALAH — pipeline TIDAK
        # PERNAH memproduksi kunci −1 (42.17 → tgl 1; 3224/4205 lalu = 5
        # hari terakhir) → SO_H-1 di H=1 selalu 0 padahal penutupan ada
        # → W/'Stok Seharusnya'/CEK H=1 salah basis. Tanpa SO bulan-lalu
        # di frame → fallback −1 (inert — arr() 0, perilaku lama).
        _so_lalu_keys = tnum[(df["JENIS"] == "1.SO") & (tnum < 0)]
        _closing_key = (int(_so_lalu_keys.min())
                        if len(_so_lalu_keys) else -1)

        tanggal_range = [h - 2, h - 1, h, h + 1, h + 2]
        # v3.9.33 — AUDIT FIX (48-b P1, MAKSUD asli): H≤2 → kunci penutupan
        # ikut window supaya lookup _day_key SO(H−2)/SO(H−1) menemukan
        # barisnya. v3.11.1: kunci penutupan NYATA menggantikan myth −1
        # (H=1 dulu range −1..3 — kolom penutupan tak pernah ada di
        # pivot → SO_H-1 selalu 0). H≥3 tak berubah.
        if h <= 2 and _closing_key not in tanggal_range:
            tanggal_range.append(_closing_key)
        relevant_jenis = ["1.SO", "2.SALDO AKHIR", "4.IN", "9.ACR",
                          "8.BARANG KELUAR"]

        # cache to_numeric(Tanggal) per objek data — dipindah ke ATAS
        # (v3.11.1: kunci penutupan butuh tnum sebelum tanggal_range).
        mask = (df["JENIS"].isin(relevant_jenis)) & (tnum.isin(tanggal_range))

        # v3.9.32 — BARANG 42.17-ONLY (user: "kenapa barang yang hanya ada
        # di 42.17, mis. BUMBU PASTA KUAH, tidak muncul di Deviasi GR?"):
        # fn_4217 HARDCODE Tanggal=1 untuk semua baris saldo → pasangan
        # yang SATU-SATUNYA datanya saldo 42.17 (tanpa rekap SO/IN/out)
        # hanya punya baris t=1 → TIDAK PERNAH masuk window H±2 (H>3)
        # → lenyap dari tabel. FIX: baris ('2.SALDO AKHIR', t=1) pasangan
        # yang TIDAK punya baris window mana pun SELALU ikut (pair
        # muncul) + Sistem pasangan itu = saldo t=1 (lihat bawah).
        # Pasangan ber-window TIDAK tersentuh (nilai tabel tak berubah).
        # v3.23.4 — OPTIMASI MEMORI (bukti tools/profile_mem_steps 900k):
        # pair-key concat FULL-data (2-kolom ×900k = +85,6MB + 3-kolom
        # ×900k dgn fillna ≈ +90MB — keduanya PEAK sementara) padahal
        # SEMUA konsumen hanya membaca SUBSET kecil (window / saldo-t1
        # / saldo-H / SO-H). Kini concat hanya pada baris terpilih —
        # hasil IDENTIK (isin dievaluasi nilai-per-nilai pada baris
        # yang sama). astype(str) per kolom dikerjakan SEKALI lalu
        # di-slice berulang (vs astype+concat full berkali-kali).
        _nb = df["Nama Barang"].astype(str)
        _nr = df["NAMA RESTO"].astype(str)

        def _pair_sub(m):
            """Pair-key 'b\x1fr' HANYA pada baris terpilih ``m``."""
            _m = m.to_numpy() if hasattr(m, "to_numpy") else m
            return _nb[_m] + "\x1f" + _nr[_m]

        _window_pairs = pd.Index(_pair_sub(mask).unique())
        _saldo_t1 = (df["JENIS"] == "2.SALDO AKHIR") & (tnum == 1)
        _pk_s1 = _pair_sub(_saldo_t1)
        # ekivalen persis ``_saldo_t1 & ~_pair_key.isin(_window_pairs)``
        # versi full: baris non-saldo → _saldo_t1 False (fill_value tak
        # pernah berdampak — hanya baris saldo yang dibaca isin-nya).
        _mask_saldo_only = _saldo_t1 & ~_pk_s1.isin(
            _window_pairs).reindex(df.index, fill_value=False)
        mask = mask | _mask_saldo_only
        # v3.9.33 — AUDIT FIX (48-d MEDIUM): pasangan IN-only (42.05/
        # 32.24/9901 — tanpa rekap-SO & tanpa 42.17) ber-SATUAN NaN lenyap
        # SENYAP dari pivot_table (index NaN di-drop secara default) →
        # janji lookup barang dua arah v3.9.18 tak penuh. SATUAN NaN →
        # "" (string kosong); pasangan ber-SATUAN asli tak tersentuh.
        # v3.23.4 — OPTIMASI MEMORI: dua assign beruntun (Tanggal_num,
        # lalu SATUAN fillna) = dua salinan df_filtered (~250k baris di
        # 900k); digabung SATU assign — nilai identik
        # (``df.loc[mask, "SATUAN"]`` == kolom SATUAN df[mask]).
        _sat_kwargs = (
            {"SATUAN": df.loc[mask, "SATUAN"].fillna("")}
            if "SATUAN" in df.columns else {})
        df_filtered = df[mask].assign(
            Tanggal_num=tnum[mask].to_numpy(), **_sat_kwargs)

        if "AKTIF/NON" in df.columns and "Nama Barang" in df.columns:
            aktif_df = (
                df[["Nama Barang", "AKTIF/NON"]]
                .dropna(subset=["AKTIF/NON"])
                .drop_duplicates(subset=["Nama Barang"], keep="first")
            )
            self._aktif_lookup = dict(zip(
                aktif_df["Nama Barang"].astype(str),
                aktif_df["AKTIF/NON"].astype(str)
            ))
        else:
            self._aktif_lookup = {}

        # v3.9.13: lookup KATEGORI per barang (pola _aktif_lookup — kolom
        # KATEGORI hasil merge "21. DBS Kategori", 1:1 per Nama Barang).
        # Nilai di-strip supaya cocok dgn nilai combobox (juga di-strip).
        if "KATEGORI" in df.columns and "Nama Barang" in df.columns:
            kategori_df = (
                df[["Nama Barang", "KATEGORI"]]
                .dropna(subset=["KATEGORI"])
                .drop_duplicates(subset=["Nama Barang"], keep="first")
            )
            self._kategori_lookup = dict(zip(
                kategori_df["Nama Barang"].astype(str),
                kategori_df["KATEGORI"].astype(str).str.strip()
            ))
        else:
            self._kategori_lookup = {}

        # v3.9.19 — lookup SOURCE DATA per (barang, resto) dari baris
        # JENIS 1.SO. v3.9.21 — PER-TANGGAL (fix "Promix 04 muncul di
        # filter tapi data tidak ada"): sumber = baris 1.SO pada
        # TANGGAL ANALISA H saja (append1 LANGKAH 9 kini merge sumber per
        # (pasangan × tanggal) atas baris rekap ber-NILAI non-nol — 'input
        # so harian' menang atas promix pada tanggal sama; baris template
        # bernilai 0 tidak ikut menentukan). Pasangan tanpa SO ber-sumber
        # di tanggal H → tak berlabel Promix (kondisi tak berlaku).
        self._so_source_lookup = {}
        if "SOURCE DATA" in df.columns:
            # v3.23.4 — .loc[mask, cols] (vs df[mask][cols]): boolean-
            # selection + column-slice SEKALI — tidak menyalin frame
            # 16-kolom penuh dulu (profil 900k: salinan perantara besar).
            _m_so_src = (df["JENIS"] == "1.SO") & df["SOURCE DATA"].notna()
            so_src = df.loc[
                _m_so_src,
                ["Nama Barang", "NAMA RESTO", "Tanggal", "SOURCE DATA"]]
            if not so_src.empty:
                _t = pd.to_numeric(so_src["Tanggal"], errors="coerce")
                so_src = so_src[_t == int(h)]
            if not so_src.empty:
                # dedup defensif per pasangan: 'input so harian' menang
                # (sudah unik per (pasangan×tanggal) dari LANGKAH 9 —
                # jalur ini hanya utk input df buatan/test).
                so_src = so_src.assign(
                    _s=so_src["SOURCE DATA"].astype(str))
                so_src = so_src[
                    so_src["_s"].str.strip().ne("")]
                so_src = (
                    so_src.assign(
                        _harian=so_src["_s"].str.strip().str.lower()
                        == "input so harian")
                    .sort_values("_harian", kind="mergesort")
                    .drop_duplicates(subset=["Nama Barang", "NAMA RESTO"],
                                     keep="last")
                )
                self._so_source_lookup = {
                    (str(b), str(r)): str(v).strip()
                    for b, r, v in zip(so_src["Nama Barang"],
                                       so_src["NAMA RESTO"],
                                       so_src["SOURCE DATA"])
                }

        # v3.9.23 (poin 6) — CEK "RI Balancing" KOLOM UTAMA: pasangan
        # (barang, resto) yang punya ≥1 dokumen IN ber-PERIODE Nomor PO
        # BUKAN {bulan proses, bulan lalu} (v3.23.17 klarifikasi user:
        # proses Desember → PO.2026.12/PO.2026.11 NORMAL, PO.2026.09
        # balancing; dulu aturan periode bisnis 26→25 v3.9.24 — RI
        # bertgl 26-31 menyeret bulan +1 → PO bulan lalu salah-flag)
        # dgn TANGGAL DOKUMEN ≤ H (scope analisa — dokumen
        # tercatat setelah H belum termasuk; tanggal bulan-lalu negatif
        # tetap masuk, kronologis sebelum tanggal 1). Logika periode =
        # _ri_balancing (doc_codes — sama dgn popup Rincian IN & Catatan
        # Audit, hanya dokumen berprefiks "RI.").
        # Cache per (identitas in_detail, h) — scan O(n) regex hanya saat
        # data/H berubah, bukan tiap refresh.
        _rib = self._ri_bal_cache
        _det = self.in_detail
        if _rib is not None and _rib[0] is _det and _rib[1] == h:
            self._ri_bal_pairs = _rib[2]
        else:
            if _det is not None and not _det.empty \
                    and "Tanggal" in getattr(_det, "columns", []):
                _t = pd.to_numeric(_det["Tanggal"], errors="coerce")
                _det_in_scope = _det[_t <= h]
            else:
                _det_in_scope = None
            self._ri_bal_pairs = frozenset(
                ri_balancing_docs(_det_in_scope).keys())
            self._ri_bal_cache = (_det, h, self._ri_bal_pairs)

        if df_filtered.empty:
            return pd.DataFrame()

        try:
            pivot = df_filtered.pivot_table(
                index=["Nama Barang", "NAMA RESTO", "SATUAN"],
                columns=["JENIS", "Tanggal_num"],
                values="NILAI",
                aggfunc="sum",
                fill_value=0,
            )
        except Exception:
            # FIX 6d1-06 — dulu exception ditelan senyap → frame kosong →
            # status generik 'Tidak ada data.' TANPA penyebab (kelas pola
            # berulang #5). Kini: log penyebab + RE-RAISE → run_async
            # on_error menampilkan status '⚠ Gagal menghitung deviasi:'
            # + me-reset _busy/_pending (jalur error yang sudah ada).
            _LOG.warning("deviasi: pivot_table gagal dibangun",
                         exc_info=True)
            raise

        if pivot.empty:
            return pd.DataFrame()

        pivot = pivot.reset_index()

        # v3.9.18 — FOKUS RESTO FOLDER "1. DEVIASI WEEKLY" (permintaan
        # user: "resto yang dianalisa hanya berfokus pada resto yang ada
        # di folder 1. DEVIASI WEEKLY aja jangan semua"). JENIS 1.SO /
        # 5.BARANG MASUK hanya bersumber dari rekap mentah; Tanggal POSITIF
        # = rekap berjalan (sheet '1  DEVIASI WEEKLY' folder RekapBerjalan)
        # — rekap bulan lalu dinegasikan (negatif) dan berasal dari folder
        # lain (1.12 Rekap Mentah Bulan Lalu), jadi TIDAK ikut menentukan
        # scope. Resto tanpa rekap (hanya ada di 32.24/42.05/9901/22.05/
        # 42.15) dikeluarkan — dulu barisnya menampilkan Deviasi =
        # 0 − Sistem = minus palsu.
        # BARANG tetap DUA ARAH (permintaan user: "look up nama barang ini
        # pakai dua arah ... tidak hanya barang di folder deviasi weekly
        # aja tapi juga sebaliknya"): barang ber-rekap MAUPUN barang yang
        # hanya ada di data app utk resto rekap — keduanya tampil.
        rekap_mask = df["JENIS"].isin(("1.SO", "5.BARANG MASUK")) & (tnum >= 1)
        rekap_restos = pd.Index(
            df.loc[rekap_mask, "NAMA RESTO"].astype(str).unique())
        pivot = pivot[
            pivot["NAMA RESTO"].astype(str).isin(rekap_restos)]

        n = len(pivot)

        # v3.9.33 — AUDIT FIX (48-b P1): kunci tanggal SO bulan-lalu. Rekap
        # bulan lalu bernomor NEGATIF dan Tanggal 0 TIDAK PERNAH ada (baris
        # template kosong). Lookup SO(H−1)/SO(H−2) lama membaca kunci 0 saat
        # H≤2 → SELALU 0: di H=1, SO bulan lalu hanya terbaca sebagai
        # SO(H−2) sehingga W/CEK/Stok Seharusnya salah.
        # v3.11.1 — FIX (audit 12-a/12-b bug 4): premis lama “−1 = saldo
        # penutupan bulan lalu” SALAH — pipeline TIDAK PERNAH memproduksi
        # kunci −1 (rekap lalu = −25..−31; 42.17 → tgl 1; 3224/4205 lalu =
        # 5 hari terakhir). Penutupan = hari TERAKHIR bulan lalu yang
        # tercatat SO = kunci NEGATIF TERKECIL di frame. Pemetaan 0 →
        # kunci penutupan NYATA itu: H=1 → SO(H−1) = penutupan; H=2 →
        # SO(H−2) = penutupan; H≥3 tak berubah (konsisten fix fn_audit
        # v3.9.6). Tanpa SO bulan-lalu di frame → fallback −1 (inert —
        # arr() 0, perilaku lama). (Kunci dihitung di ATAS, sebelum
        # tanggal_range — window H≤2 memuatnya supaya lookup menemukan
        # barisnya.)

        def _day_key(t) -> int:
            return _closing_key if t == 0 else t

        def arr(jenis: str, tgl) -> np.ndarray:
            """Kolom (JENIS, Tanggal) sebagai array float64 (0 bila absen) —
            semantik identik get_val versi lama (NaN → 0)."""
            key = (jenis, float(tgl))
            if key in pivot.columns:
                return pd.to_numeric(
                    pivot[key], errors="coerce").fillna(0).to_numpy(
                    dtype="float64")
            return np.zeros(n, dtype="float64")

        # FIX 6d1-03 — H=1: SO(H−2) jatuh ke tanggal −1 = kunci rekap
        # PENUTUPAN bulan lalu — kunci yang SAMA dengan SO(H−1) (lewat
        # pemetaan 0→−1 fix 48-b) → dua kolom tampil DUPLIKAT saldo
        # penutupan. "Tanggal dua hari sebelum tanggal 1" tak pernah ada
        # (kunci −2 tidak ada di data) → kolom jujur kosong (0 → tampil
        # '-' di _fmt_num — pola `else 0` _prepare_rows); saldo penutupan
        # tetap tampil SEKALI di SO(H−1). H=2 tak berubah (SO(H−2) =
        # penutupan by-design fix 48-b); H≥3 tak tersentuh.
        so_m2 = (np.zeros(n, dtype="float64") if h == 1
                 else arr("1.SO", _day_key(h - 2)))
        so_m1 = arr("1.SO", _day_key(h - 1))
        in_m1 = arr("4.IN", h - 1)
        so_h = arr("1.SO", h)
        in_h = arr("4.IN", h)
        out_h = arr("9.ACR", h)
        bk_h = arr("8.BARANG KELUAR", h)
        so_p1 = arr("1.SO", h + 1)
        in_p1 = arr("4.IN", h + 1)
        so_p2 = arr("1.SO", h + 2)
        sistem = arr("2.SALDO AKHIR", h)

        # v3.9.32 — pasangan SALDO-ONLY (42.17): satu-satunya barisnya
        # ('2.SALDO AKHIR', t=1) → Sistem = saldo running-stock t=1
        # (= saldo 42.17; tidak ada mutasi sesudahnya). Deviasi = SO_H
        # (0) − saldo → pasangan tampil dgn selisih nyata, bukan 0−0.
        # v3.9.33 — AUDIT FIX (48-b P1-LOW): dulu mask hanya mencakup
        # pasangan TANPA baris window (efektif saat H>3) — untuk H≤3
        # baris t=1 42.17 MASUK window → Sistem = arr('2.SALDO AKHIR',
        # H) = 0 → fix v3.9.32 INERT (Deviasi 0−0). Kini cabang np.where
        # juga mencakup pasangan TANPA baris saldo ('2.SALDO AKHIR', H)
        # — Sistem = saldo t=1 juga (Deviasi = SO_H − saldo). Pasangan
        # BER baris saldo di H (AYAM-style) tetap jalur normal — nilai
        # tabel tak berubah (regresi diuji /tmp).
        # T-3 FIX — fallback kini = saldo t=1 + Σ mutasi (IN − OUT − BK)
        # tanggal 2..H (lihat blok _saldo_only_rows di bawah); dulu CUMA
        # saldo t=1 → SEMUA mutasi setelah t=1 diabaikan.
        _saldo_h_pairs = pd.Index(_pair_sub(
            (df["JENIS"] == "2.SALDO AKHIR") & (tnum == h)).unique())
        _pk_pivot = (pivot["Nama Barang"].astype(str) + "\x1f"
                     + pivot["NAMA RESTO"].astype(str))
        # v3.11.7 — pasangan dgn BARIS 1.SO di tanggal H (baris ADA ≠
        # nilai 0 — arr() fill 0 tak membedakan): dasar kondisi CEK
        # "Hilang dari Pencatatan" (SO tercatat NOL persis, bukan
        # sekadar tak direkam → tampil '-' di tabel).
        #
        # v3.13.1 — FIX DEEP AUDIT (repro /home/z/audit/repro1): kunci
        # kini BER-SATUAN. Pivot rows = (Nama Barang, NAMA RESTO,
        # SATUAN) — kunci lama (barang, resto) tanpa satuan membuat
        # baris PCS pasangan yang SO-nya hanya diinput di GR (satuan
        # sibling) ikut dianggap "SO terekam di H" → SALAH LABEL:
        # "Hilang dari Pencatatan" (so_h==0 & tanpa mutasi) padahal SO
        # satuan itu sekadar belum diinput — harusnya varian data-
        # quality "Turun Drastis (SO Tidak Diinput)". SATUAN di-key APA
        # ADANYA (fillna "" — mirror nilai index pivot; bukan
        # strip/upper: pivot juga raw) supaya kedua sisi konsisten.
        if "SATUAN" in df.columns:
            # v3.23.4 — concat 3-kolom FULL (≈+90MB peak di 900k) kini
            # hanya pada baris 1.SO tanggal H (subset kecil); fillna+
            # astype SATUAN juga hanya di subset. Hasil identik.
            _m_soh_sat = ((df["JENIS"] == "1.SO") & (tnum == h)).to_numpy()
            _pk_sat_src = (_nb[_m_soh_sat] + "\x1f" + _nr[_m_soh_sat]
                           + "\x1f"
                           + df["SATUAN"].fillna("").astype(str)[_m_soh_sat])
            _so_h_pairs = pd.Index(_pk_sat_src.unique())
            _pk_pivot_sat = (_pk_pivot + "\x1f"
                             + pivot["SATUAN"].astype(str))
            _so_h_rec = _pk_pivot_sat.isin(_so_h_pairs).to_numpy()
        else:
            _so_h_pairs = pd.Index(_pair_sub(
                (df["JENIS"] == "1.SO") & (tnum == h)).unique())
            _so_h_rec = _pk_pivot.isin(_so_h_pairs).to_numpy()
        _saldo_only_rows = ~(_pk_pivot.isin(_window_pairs)
                             & _pk_pivot.isin(_saldo_h_pairs)).to_numpy()
        if _saldo_only_rows.any():
            # T-3 FIX — fallback pasangan TANPA baris '2.SALDO AKHIR' di
            # H: saldo t=1 + Σ mutasi (IN − OUT − BK) tanggal 2..H per
            # (pasangan, satuan) — konsisten rumus running-stock pipeline
            # (SALDO AKHIR = saldo_awal + cumsum mutasi; dulu CUMA saldo
            # t=1 → mutasi setelah t=1 diabaikan, mis. saldo 42.17 t=1
            # + IN t=5). Dihitung dari df PENUH, bukan pivot: window pivot
            # hanya H±2 (mutasi 2..H−3 tak pernah masuk pivot) & baris
            # saldo t=1 hanya di-pull utk pasangan NON-window (pasangan
            # window H>3 ber-basis 0 di pivot). Join key-frame = pola
            # blok Total ACR di bawah; pasangan tanpa mutasi setelah t=1
            # → nilai saldo t=1 persis perilaku lama (regresi §44/§55).
            _is_sa1 = ((df["JENIS"] == "2.SALDO AKHIR") & (tnum == 1))
            _is_mov = (df["JENIS"].isin(("4.IN", "9.ACR",
                                         "8.BARANG KELUAR"))
                       & (tnum > 1) & (tnum <= h))
            _fb_mask = (_is_sa1 | _is_mov).fillna(False).to_numpy(
                dtype=bool)
            _fb_src = df[_fb_mask]
            if _fb_src.empty:
                _sistem_fb = np.zeros(n, dtype="float64")
            else:
                _fb_sign = np.where(
                    (_fb_src["JENIS"] == "4.IN").to_numpy()
                    | (_fb_src["JENIS"] == "2.SALDO AKHIR").to_numpy(),
                    1.0, -1.0)
                _fb_sum = _fb_src.assign(
                    _v=_fb_sign * pd.to_numeric(
                        _fb_src["NILAI"], errors="coerce").fillna(0.0)
                    .to_numpy(dtype="float64"),
                    SATUAN=_fb_src["SATUAN"].fillna(""),
                ).groupby(["Nama Barang", "NAMA RESTO", "SATUAN"],
                          as_index=False, dropna=False)["_v"].sum()
                _fb = pd.DataFrame({
                    "Nama Barang": pivot["Nama Barang"].to_numpy(),
                    "NAMA RESTO": pivot["NAMA RESTO"].to_numpy(),
                    "SATUAN": pivot["SATUAN"].to_numpy(),
                }).merge(_fb_sum, on=["Nama Barang", "NAMA RESTO",
                                      "SATUAN"], how="left")
                _sistem_fb = _fb["_v"].fillna(0.0).to_numpy(
                    dtype="float64")
            sistem = np.where(_saldo_only_rows, _sistem_fb, sistem)

        # v3.11 — SALDO SISTEM dari file 42.17 folder '6. 42.17' (format
        # sama dgn saldo awal; user: "harusnya khusus saldo sistem di
        # tab deviasi gr dan deviasi pcs ambil dari folder ...6. 42.17.
        # Lain nya tak perlu diubah"). Pasangan yang ADA di peta
        # (pipeline: append1 → query_4217_saldo_sistem, keep_zero —
        # saldo 0 sistem = informasi sah) → Sistem = nilai file (snapshot
        # 42.17 yang user tarik saat analisa), MENIMPA running-stock &
        # cabang saldo-only di atas. Pasangan TAK ada di peta → nilai
        # running-stock tetap dipakai (fallback perilaku lama — folder
        # kosong / barang tak bersaldo di 42.17). Kolom lain (SO_H,
        # Deviasi = SO_H − Sistem, Nominal, Rank) mengikuti otomatis.
        _ss_map = getattr(self, "saldo_sistem_map", None) or {}
        # v3.20.0 — _ss_mask di-HOIST keluar blok (init None): mask
        # "pasangan ADA di peta 42.17" kini juga dipakai kondisi CEK
        # "Tanpa Sistem" (user: "tampilkan analisa 'Tanpa Sistem' jika
        # Saldo SO ada namun Saldo sistem tidak ada") — None = override
        # 42.17 TIDAK aktif (peta kosong / mode 'pivot') → kondisi mati.
        _ss_mask: np.ndarray | None = None
        # v3.11.40 — MODE SALDO SISTEM (user: "2 mode saldo sistem — default
        # 42.17 / opsi pivot"): mode "pivot" = TANPA override file 42.17
        # (pakai running-stock saldo akhir pivot = arr('2.SALDO AKHIR', H)
        # + cabang saldo-only di atas). Mode "4217" (default) = override
        # file 42.17 diterapkan (perilaku lama — user: "sudah benar").
        if _ss_map and self.saldo_sistem_mode == "4217":
            # v3.11.1 — kunci dinormalisasi (upper + rapat spasi + segmen
            # resto setelah titik — konvensi join file lalu/komparasi):
            # drift whitespace/case file 42.17 ('AYAM ', 'ayam') tak lagi
            # me-miss override SENYAP (audit 12-a probe 2.2/2.4 — data asli
            # terukur 0 drift, murni hardening; nama persis tetap match).
            _ss_lookup = {f"{_norm_name_lalu(b)}\x1f{_norm_resto_lalu(r)}": v
                          for (b, r), v in _ss_map.items()}
            _ss_keys = (norm_nama_barang_key_series(
                pivot["Nama Barang"].astype(str)) + "\x1f"
                + norm_nama_resto_key_series(
                    pivot["NAMA RESTO"].astype(str)))
            _ss_vals = _ss_keys.map(_ss_lookup)
            _ss_mask = _ss_vals.notna().to_numpy()
            if _ss_mask.any():
                sistem = np.where(
                    _ss_mask,
                    _ss_vals.fillna(0.0).to_numpy(dtype="float64"),
                    sistem)
                _LOG.info(
                    "deviasi %s: saldo sistem 42.17 ('6. 42.17') menimpa "
                    "kolom Sistem utk %d/%d pasangan (sisanya fallback "
                    "running-stock)",
                    self.satuan_mode, int(_ss_mask.sum()), n)

        # v3.9.53 — DEVIASI BULAN LALU (kuantiti) per pasangan = DEV Lalu
        # FILE deviasi resmi (tab ⚖ Komparasi — parse_deviasi_file) — NILAI
        # ASLI bertanda (user: "Deviasi bulan lalu yang ditampilkan di tab
        # deviasi gr dan pcs pakai nilai asli jangan pakai nilai absolute
        # yang ditampilkan. Absolute untuk perhitungan saja"); minggu
        # pembanding MENYESUAIKAN H (user: "Week ... menyesuaikan kolom H
        # di tab deviasi GR dan PCS untuk Deviasi bulan lalu" — mirror
        # _pilih_minggu_lalu v3.9.41 "jika week 1 maka ambil data week 1
        # juga") + bulan TERBARU file (parity hitung_nominal_lalu_pairs
        # tab 🧮 — angka PERSIS sama dgn kolom 'DEV Lalu' tab 📋 Laporan
        # Deviasi). Dulu v3.9.51-52: Σ 3.DEVIASI tgl negatif rekap lalu —
        # cakupan rekap lalu HANYA tgl -25..-31 (fn_rekap_mentah mode
        # 'lalu') & nilai mentahnya tak sebanding kuantitas deviasi resmi
        # → DIGANTI sumber file. NaN = pasangan tanpa file/tanpa baris
        # pembanding (tampil '-'); ABSOLUTE dipakai HANYA klasifikasi
        # ANALISA CEK lalu→kini di bawah (|kini| vs |lalu|). Kunci pasangan
        # (resto_norm, bahan_norm, satuan_norm) — mirror normalisasi join
        # komparasi; T-4 FIX — satuan masuk kunci (barang dua-satuan GR+PCS
        # dulu SATU entri: tab GR & tab PCS sama-sama menampilkan qty
        # satuan pertama — salah satuan; kini per-satuan).
        if lalu_map:
            _r53 = norm_nama_resto_key_series(
                pivot["NAMA RESTO"].astype(str))
            _b53 = norm_nama_barang_key_series(
                pivot["Nama Barang"].astype(str))
            _s53 = map_unique(pivot["SATUAN"].astype(str),
                              _norm_sat_lalu)
            _lkey53 = _r53 + "\x1f" + _b53 + "\x1f" + _s53
            _lmap53 = {f"{r}\x1f{b}\x1f{s}": q
                       for (r, b, s), q in lalu_map.items()}
            dev_lalu = _lkey53.map(_lmap53).to_numpy(dtype="float64")
            # T-4 FALLBACK — baris yang MISS kunci eksak satuan dicoba
            # lagi kunci (resto, barang) HANYA bila file punya PERSIS
            # SATU satuan utk pasangan itu (drift rename satuan file↔
            # sekarang mis. KG↔GR, atau file TANPA kolom Satuan → semua
            # ''; pasangan multi-satuan = ambigu → tanpa fallback).
            _miss53 = np.isnan(dev_lalu)
            if _miss53.any():
                _fb_ok53 = lalu_fallback_keys(lalu_map.keys())
                _fb53 = {f"{r}\x1f{b}": q
                         for (r, b, s), q in lalu_map.items()
                         if (r, b) in _fb_ok53}
                if _fb53:
                    _dev_fb53 = (_r53 + "\x1f" + _b53).map(_fb53)\
                        .to_numpy(dtype="float64")
                    dev_lalu[_miss53] = _dev_fb53[_miss53]
        else:
            dev_lalu = np.full(n, np.nan, dtype="float64")

        deviasi = so_h - sistem

        # v3.20.1 — KOLOM RANK per grup NAMA BARANG (user: "Hapus Kolom
        # SO 27 dalam arti H = 25 dan buat analisa baru yaitu Rank per
        # group Nama Barang dengan rankingkan absolute kuantiti deviasi.
        # Misal TGRGEL, air mineral 2500, MLGPAR air mineral 1230. Maka
        # Kolom Rank untuk TGRGEL 1 karna tertinggi secara absolute
        # kuantii deviasi nya"): peringkat PER-BARIS (resto) dalam
        # kelompok Nama Barang, dasar |Deviasi| (kolom yang sama yang
        # tampil — ikut mode saldo sistem aktif). IKAT = method='min'
        # (konvensi sheet asli user: 13,13,13,16 — resto ber-|dev| sama
        # berbagi peringkat, berikutnya LONCAT); Deviasi 0 = TANPA
        # peringkat (NaN → tampil '-' — konvensi sheet asli: baris nol
        # tanpa rank). Grup di-key (Nama Barang, kelas satuan tab
        # GR/PCS) — pivot cache DIKONGSI GR+PCS (SharedPivotCache):
        # tanpa kelas, baris GR & PCS barang sama saling berebut
        # peringkat lintas tab; kelas = strip+upper == 'GR' (mirror
        # filter _prepare_rows/_filtered_pivot) → peringkat PERSIS
        # per-tab. Dihitung di pivot (bukan _prepare_rows) supaya
        # popup ⧩ kolom Rank + filter col_sel bekerja generik (kolom
        # ADA di frame — menutup kembali bug laten acb78a6 era
        # v3.9.65 dgn jalur generik, tanpa cabang derived) & rank
        # STABIL tak renumber mengikuti filter aktif.
        _sat_cls201 = np.where(
            pivot["SATUAN"].astype(str).str.strip().str.upper().to_numpy()
            == "GR", "GR", "PCS")
        _rk201 = pd.DataFrame({
            "key": (pivot["Nama Barang"].astype(str).to_numpy()
                    + "\x1f" + _sat_cls201),
            "absd": np.abs(deviasi)})
        _rk201["absd"] = _rk201["absd"].where(_rk201["absd"] != 0.0)
        rank = (_rk201["absd"].groupby(_rk201["key"])
                .rank(method="min", ascending=False)
                .to_numpy(dtype="float64"))

        # --- v3.9.6: KATEGORI DEVIASI (mirror sheet DEVIASI GR/PCS asli) ---
        # Total ACR = BOM per (barang, resto, satuan) = Σ penjualan 9.ACR
        # tanggal 1..H (kolom "Dev to BOM%" sheet asli = Deviasi/Total ACR —
        # terverifikasi nilai-per-nilai dari sheet DEVIASI GR file user).
        h_safe = max(1, h)
        out_mask = (df["JENIS"] == "9.ACR") & (tnum >= 1) & (tnum <= h)
        out_df = df[out_mask]
        if not out_df.empty:
            _nil = pd.to_numeric(out_df["NILAI"], errors="coerce")
            out_sum = (
                # v3.9.33 — AUDIT FIX (48-d): SATUAN NaN → "" (join Total
                # ACR konsisten dgn pivot yang kini ber-SATUAN "")
                out_df.assign(_n=_nil,
                              SATUAN=out_df["SATUAN"].fillna(""))
                .groupby(["Nama Barang", "NAMA RESTO", "SATUAN"],
                         as_index=False, dropna=False)["_n"].sum()
            )
            # join via key-frame (pivot masih berkolom MultiIndex (JENIS,
            # Tanggal) — tidak bisa di-merge langsung)
            keys_df = pd.DataFrame({
                "Nama Barang": pivot["Nama Barang"].to_numpy(),
                "NAMA RESTO": pivot["NAMA RESTO"].to_numpy(),
                "SATUAN": pivot["SATUAN"].to_numpy(),
            }).merge(out_sum, on=["Nama Barang", "NAMA RESTO", "SATUAN"],
                     how="left")
            total_acr = pd.to_numeric(keys_df["_total_acr"] if "_total_acr"
                                      in keys_df.columns else keys_df["_n"],
                                      errors="coerce").fillna(0.0) \
                .to_numpy(dtype="float64")
        else:
            total_acr = np.zeros(n, dtype="float64")
        acr = total_acr / h_safe                    # rata-rata penjualan harian
        with np.errstate(divide="ignore", invalid="ignore"):
            dev_to_bom = np.where(total_acr > 0, deviasi / total_acr, 0.0)
        # v3.9.27 — STOK SEHARUSNYA = W sheet 'Data Base Cek Deviasi'
        # (SO(H-1) + IN_H − KIRIMAN KELUAR_H − PENJUALAN_H — bukti data
        # real: MLGPAR/ADONAN GORENG sheet 72.589,5 vs rumus lama
        # 83.098,5). v3.9.51: kolom TAMPILAN 'Stok Seharusnya' diganti
        # 'Dev. Bulan Lalu' (lihat COLUMNS); nilai W tetap hidup sebagai
        # variabel `stok` di blok CEK kondisi-3 'Hitung Manual' di bawah
        # — rumus persis sama (so_m1 + in_h − bk_h − out_h).

        # --- CEK vektorisasi (np.select — urutan kondisi PERSIS versi lama) ---
        barang_s = pivot["Nama Barang"].astype(str)
        aktif_s = (barang_s.map(self._aktif_lookup).fillna("")
                   .astype(str).str.strip().str.upper())
        # v3.9.13: KATEGORI per barang (v3.9.29: kolom TABEL dihapus —
        # nilai tetap dipakai filter combobox post-pivot; konvensi '-'
        # bila kosong — identik in_selisih_view).
        kategori_s = (barang_s.map(self._kategori_lookup).fillna("-")
                      .astype(str))
        a = aktif_s.to_numpy()

        cond_kosong_aktif = (a == "AKTIF") & (so_h < 0)
        cond_nonaktif_stok = (a == "NON AKTIF") & (so_h > 0)

        # v3.9.27 (user: "Kondisi beda tanggal kok menghasilkan data kosong
        # semua? cek file 01.1 CEK STOCK V2.xlsb bagian sheet Data Base
        # Cek Deviasi KOLOM Y ... cek semua logika nya dan bandingkan
        # dengan yang ada di program") — KONDISI 2 "Beda Tanggal" kini
        # PORT PERSIS formula LET sheet (audit 42: simulasi 2.120 baris
        # workbook = label cached Y 128/129 eksak):
        #   v2 = (I>0 & H<F & J=0) | (H > F+50%F & I=0 & J=0)
        #   I = "In H" (IN di H) · F = SO(H-1) · H = SO_H ·
        #   J = "Out H" = KIRIMAN KELUAR di H.
        # DUA perbaikan vs v3.9.6-v3.9.26:
        # (1) J dulu dibaca dari 9.ACR (PENJUALAN) — SALAH sumber: sheet
        #     memakai KIRIMAN KELUAR (= 8.BARANG KELUAR app). Bukti data
        #     real: MLGPAR/ADONAN GORENG MEKAR — SO 202.000 > 110.289 +
        #     50%·110.289 dgn IN=0 & KIRIMAN KELUAR=0 → sheet "Beda
        #     Tanggal", app lama '' (out_h PENJUALAN 37.699,5 ≠ 0 mematikan
        #     kondisi). Perbaikan ini juga = akar masalah permintaan
        #     v3.9.22 ("Beda tanggal kok tidak ada ya"): pola asli nyaris
        #     tak pernah terpicu BUKAN karena datanya tak ada, melainkan
        #     salah kolom pembanding.
        # (2) ATURAN SO-STALE v3.9.22 (pasangan dgn tanggal SO nonzero
        #     terakhir < H) DIHAPUS — TIDAK ada di formula sheet; di data
        #     real ia menlabel mayoritas pasangan (H=25: 598/1.346 GR;
        #     H≥26: ~SEMUA) yang justru ber-DATA KOSONG (SO_H=0 → tampil
        #     '-' — itulah "menghasilkan data kosong semua" yang user
        #     pertanyakan), menenggelamkan label sheet yang bermakna.
        # v3.13.0 — MERGE (user: "mau coba yang gabung"): cabang-2 (SO
        # naik >150% TANPA kiriman — hardcode 50%) DIHAPUS dari Beda
        # Tanggal — kenaikan drastis dgn/tanpa kiriman cukup "Naik
        # Drastis" SATU ambang configurable (dulu dobel label "Beda
        # Tanggal · Naik Drastis" & ambang tak konsisten saat user
        # mengubah ambang Drastis). Beda Tanggal kini MURNI cabang-1
        # sheet: IN masuk tapi SO malah TURUN tanpa kiriman keluar
        # (pemakaian/penjualan TIDAK disyaratkan — port persis sheet).
        # S-10 FIX — SO TAK DIINPUT ≠ SO TERCATAT 0: 'Beda Tanggal' &
        # 'Hitung Manual' hanya bila baris 1.SO ADA di H (_so_h_rec —
        # pola cond_hilang/cond_drastis_norec). SO H hilang → pivot
        # fill-0 membuat so_h=0 PALSU (turun/rasio sampah) → serahkan ke
        # label missing-SO yg sesuai ('Turun Drastis (SO Tidak
        # Diinput)' bila pola turunnya terpenuhi) / CEK kosong, bukan
        # label pola-angka sheet.
        cond_tanggal = ((in_h > 0) & (so_h < so_m1) & (bk_h == 0)
                        & _so_h_rec)

        # v3.9.27 — kondisi 3 "Hitung Manual": STOK kini = W sheet
        # (= Stok Seharusnya): W = F + I − J − S = SO(H-1) + IN_H −
        # KIRIMAN KELUAR_H − PENJUALAN_H. Dulu stok = sistem + in_h −
        # out_h − bk_h (base SALDO AKHIR sistem) → 266 "Hitung Manual"
        # palsu di data real (base sistem + komponen ganda), mis.
        # PWKTAM/ADONAN PANGSIT: stok lama = 27.870+0−102.330−0 =
        # −74.460 → rasio 6,8 > 1,3 padahal W sheet = 553.695−102.330 =
        # 451.365 → rasio 0,039 — tidak terpicu. Ambang 1,3 tetap
        # (sel Y1 sheet), termasuk kasus W=0 & H≠0.
        stok = so_m1 + in_h - bk_h - out_h
        stok_safe = np.where(stok == 0, 1.0, stok)
        ratio = np.abs(so_h - stok) / np.abs(stok_safe)
        # v3.11.56 — U6: ambang HITUNG MANUAL kini configurable (dulu
        # hardcoded 1.3 — ambang sel Y1 sheet user): SharedManualAmbang —
        # spinbox kartu Filter + kartu pra-pipeline tab Proses + persist
        # settings.json (default 1.3 = perilaku lama PERSIS).
        # S-10 FIX — mirror guard cond_tanggal: rasio/stok-W hanya
        # bermakna bila SO H TERCATAT (_so_h_rec).
        cond_manual = _so_h_rec & np.where(
            stok == 0, so_h != 0, ratio > float(self.manual_ratio))

        with np.errstate(divide="ignore", invalid="ignore"):
            drop_ratio = np.divide(
                so_h, so_m1, out=np.full(n, np.inf), where=so_m1 > 0)
        # v3.11.56 — U6: ambang DRASTIS kini configurable (dulu hardcoded
        # 50): SharedDrastisAmbang — Turun Drastis bila drop_ratio <
        # pct/100; Naik Drastis bila SO_H > (1+pct/100)·SO(H−1) (mirror
        # di bawah). 50 = perilaku lama PERSIS.
        _drastis_cut = float(self.drastis_pct) / 100.0
        _drastis_base = (so_m1 > 0) & (drop_ratio < _drastis_cut)

        # v3.11.7 — kondisi "Naik Drastis" (user: "aku tertarik naik
        # drastis"; mirror Turun Drastis): SO(H) melonjak > (1+ambang)
        # dari SO(H−1) — v3.11.56 kini ikut ambang Drastis configurable
        # (_drastis_cut — dulu konstan 50%). v3.13.0 — MERGE dgn Beda
        # Tanggal cabang-2 (dihapus): kenaikan drastis — DENGAN maupun
        # TANPA kiriman — cukup label ini SATU ambang configurable.
        # so_m1 = 0 tak berlabel (barang baru / rekaman pertama ≠
        # anomali — mirror guard so_m1 > 0 Turun Drastis).
        cond_naik = (so_m1 > 0) & (so_h > so_m1 + _drastis_cut * so_m1)

        # v3.11.7 — kondisi "Hilang dari Pencatatan" (user: "aku
        # tertarik ... Hilang dari pencatatan"): kemarin bersaldo (>0),
        # hari ini SO tercatat NOL PERSIS — baris 1.SO ADA di H
        # (_so_h_rec; baris TAK ada = tak direkam → varian "SO Tidak
        # Diinput" di bawah, bukan label ini) — TANPA mutasi penutup apa
        # pun (IN/OUT/BK = 0) → stok lenyap tanpa jejak sistem: kasus
        # ekstrem Turun Drastis, beda kelas kecurigaan. v3.13.0 —
        # MERGE (nested): Hilang MENGECUALIKAN Turun Drastis (dulu dobel
        # 'Hilang dari Pencatatan · Turun Drastis' — informasi sama
        # ditulis 2×; prioritas label utama tetap Hilang).
        cond_hilang = ((so_m1 > 0) & (so_h == 0) & (in_h == 0)
                       & (bk_h == 0) & (out_h == 0) & _so_h_rec)

        # v3.13.0 — TURUN DRASTIS DIBEDAKAN (user: "aku mau turun
        # drastis dibedakan"): baris 1.SO TERCATAT di H (_so_h_rec) &
        # turun melampaui ambang → "Turun Drastis" (penurunan NYATA —
        # termasuk SO tercatat 0 persis DENGAN mutasi penutup). Baris
        # 1.SO TAK ADA di H (pivot fill 0 → drop_ratio 0 = drop palsu
        # 100%) → "Turun Drastis (SO Tidak Diinput)" — penurunan murni
        # karena SO hari H belum direkam (data-quality; SO(H−1) wajib
        # > 0 supaya pasangan tanpa rekam SO kemarin pun tak berlabel
        # — jangan ulangi dominasi aturan SO-stale v3.9.22 yang pernah
        # menenggelamkan label sheet).
        cond_drastis = _drastis_base & _so_h_rec & ~cond_hilang
        cond_drastis_norec = _drastis_base & ~_so_h_rec

        # v3.9.6: kondisi ke-5 "ACR to BOM" — |Deviasi| melebihi ambang%
        # × Total ACR (BOM/penjualan 1..H): selisih stok lebih besar dari
        # pemakaian teoretis sebulan → pasti salah. Melengkapi port
        # formula LET (dulu "4 dari 5 kondisi — ACR butuh BOM, TODO");
        # kategori sama persis string sheet Follow UP / DEVIASI GR file
        # asli user.
        # v3.9.21 (user: "harusnya ada threshold > 80% absolute dan aku
        # bisa atur"): dulu kaku > 100% × Total ACR — kini ambang bisa
        # diatur (default 80; spinbox kedua tab; SharedACRThreshold).
        _acr_cut = float(self.acr_threshold) / 100.0
        cond_acr = (total_acr > 0) & (np.abs(deviasi) > _acr_cut * total_acr)

        # v3.11.9 — kondisi ke-10 "BOM 0" (user: "analisa BOM 0 di kolom
        # CEK bila ACR = 0 dan ada Saldo SO"): Total ACR sebulan (Σ 9.ACR
        # 1..H) NOL PERSIS — sistem tidak mencatat pemakaian apa pun —
        # namun SO(H) tercatat POSITIF → stok mengendap tanpa perputaran
        # sistem: BOM (Bill of Material) nihil, selisih tak bisa
        # diverifikasi lewat penjualan. so_h > 0 otomatis berarti baris
        # SO tercatat (fill-0 pivot: tak direkam → 0 → tak lolos guard).
        # Prioritas PALING BAWAH (di bawah ACR to BOM): kasus khusus
        # tanpa pemakaian — label lain yang juga terpicu lebih actionable.
        cond_bom0 = (total_acr == 0) & (so_h > 0)

        # v3.9.19 — kondisi ke-0 "Promix 04" (PRIORITAS PERTAMA):
        # SO pasangan ini bersumber BUKAN "input so harian" (mis. promix
        # 04 dine in / take away — SO turunan sistem penjualan) → pola
        # CEK lain (naik/turun SO, rasio stok) tidak bermakna utk SO
        # turunan; tampilkan sumbernya. Tanpa data SOURCE DATA (pasangan
        # tanpa rekap SO) → kondisi tidak berlaku (bukan promix).
        so_src_s = pd.Series(
            [self._so_source_lookup.get((b, r), "")
             for b, r in zip(barang_s, pivot["NAMA RESTO"].astype(str))],
            index=barang_s.index,
        )
        cond_promix = so_src_s.str.strip().str.lower().ne("") \
            & so_src_s.str.strip().str.lower().ne("input so harian")

        # v3.9.23 (poin 6) — kondisi ke-1 "RI Balancing": pasangan punya
        # dokumen IN (bulan Nomor RI ≠ bulan Nomor PO, tanggal dok ≤ H).
        # PRIORITAS: tetap di bawah Promix 04 (SO turunan sistem — by
        # design v3.9.19), di ATAS kondisi pola numerik (Kosong/Tanggal/
        # Manual/Drastis/ACR): anomali STRUKTUR DOKUMEN (faktual — RI
        # benar-benar dibuat beda bulan dari PO) lebih pasti & lebih
        # actionable daripada heuristik pola angka. (v3.9.22-26 aturan
        # SO-stale pernah mendominasi 97,8% pasangan GR — dihapus
        # v3.9.27, lihat blok kondisi 2 di atas.)
        _ri_bal_pairs = getattr(self, "_ri_bal_pairs", frozenset())
        # v3.16.0 — FIX (audit V3 U-13): kunci lookup dinormalisasi —
        # ri_balancing_docs (doc_codes) kini ber-kunci kanonik; sisi
        # pivot memakai ejaan perwakilan RAW append1 (bisa '1041.BDGUKU'
        # / drift case) → tanpa normalisasi sini, label "RI Balancing"
        # me-miss senyap utk pasangan drift (kelas bug v3.11.59 yang
        # tersisa di jalur ini). Normalisasi idempoten pada nilai
        # kanonik (mirror blok override 42.17 L3287).
        _bk_s = norm_nama_barang_key_series(barang_s)
        _rk_s = norm_nama_resto_key_series(
            pivot["NAMA RESTO"].astype(str))
        cond_ri_bal = np.array(
            [(b, r) in _ri_bal_pairs
             for b, r in zip(_bk_s, _rk_s)],
            dtype=bool,
        )

        # v3.18.1 — kondisi "Shift Deviasi" (engine anomali_shift — SAMA
        # dgn tab 🚨 Radar Anomali; memo single-entry (data, H) → GR/PCS/
        # radar BERBAGI hasil, deteksi berat hanya SEKALI per run):
        # pergeseran LEVEL |deviasi| harian per pasangan × satuan —
        # median level pasca-shift ≥ ×2 median baseline & ≥2 hari di
        # level baru (spike 1 hari / pemulihan tak berlabel). Kasus user:
        # BJMHAS · CUP 14 PCS — stabil (224) tgl 2-22 → (1.293) tgl 23
        # bersama IN 1.000 → KONSTAN (1.343)/(1.390) tgl 24-25: growth
        # harian 'tenang' lagi di 24-25 padahal level baru MENEMPEL —
        # satu-satunya label CEK yang menilai SERI DEVIASI lintas
        # tanggal (label lain SO/stok per-hari). Kunci KANONIK 3-tuple
        # (kb, kr, satuan upper — mirror com_gap_map v3.13.0). Kegagalan
        # engine → segmen kosong (fitur pelengkap ≠ tabel gagal — pola
        # potensi_po_map/com_gap_map di atas).
        _sh_map: dict = {}
        try:
            # v4.1.0 — basis Deviasi H engine mengikuti peta saldo sistem
            # 42.17 + mode tabel utama (PARITAS dgn tab 🚨 Radar & kolom
            # Deviasi tabel ini sendiri — FP-4: tanpa ini radar & label
            # CEK bisa saling bertentangan saat 42.17 ≠ running-stock;
            # memo single-entry BERBAGI dgn radar karena app meneruskan
            # objek peta yang sama ke kedua view).
            _anom = detect_shift_anomalies(
                data, h,
                saldo_sistem_map=getattr(self, "saldo_sistem_map", None),
                saldo_sistem_mode=getattr(self, "saldo_sistem_mode",
                                          "4217"))
        except Exception:
            _LOG.debug("deviasi: peta shift anomali gagal dibangun",
                       exc_info=True)
            _anom = None
        if _anom is not None and not _anom.empty:
            for _rec in _anom.to_dict("records"):
                _sh_map[(_rec["kb"], _rec["kr"], _rec["satn"])] = _rec
        cond_shift = np.zeros(n, dtype=bool)
        _sh_txt = np.full(n, "", dtype=object)
        if _sh_map:
            _sat_sh = (pivot["SATUAN"].fillna("").astype(str)
                       .str.strip().str.upper().to_numpy())
            for _i, (_b, _r, _s) in enumerate(zip(
                    _bk_s.to_numpy(), _rk_s.to_numpy(), _sat_sh)):
                _rec = _sh_map.get((_b, _r, _s))
                if _rec is not None:
                    cond_shift[_i] = True
                    _sh_txt[_i] = shift_segment_text(_rec, self._fmt_num)

        # v3.20.0 — kondisi "Tanpa Sistem" (user: "tambah juga analisa
        # baru yaitu: analisa kolom cek untuk tampilkan analisa 'Tanpa
        # Sistem' jika Saldo SO (File excel dari Folder Deviasi Weekly)
        # ada namun Saldo sistem (File 42.17) tidak ada"): pasangan punya
        # baris Saldo SO rekap Deviasi Weekly pada tanggal analisa H
        # (_so_h_rec — baris ADA) dengan SALDO BERNILAI (so_h ≠ 0)
        # TAPI TIDAK ada di peta saldo sistem 42.17 (folder '6. 42.17',
        # keep_zero — saldo 0 sistem = informasi SAH yang TETAP dianggap
        # "ada"). Kolom Sistem pasangan ini jatuh ke fallback
        # running-stock → angka Deviasi TIDAK bisa dibandingkan langsung
        # ke file 42.17 → barang tak terlacak di sistem (master data
        # gudang / kategori 42.17 tak memuat pasangan ini).
        # v3.20.1 — FIX BUG USER ("ada bug di mana kondisi SO 0 dan saldo
        # Sistem 0 menghasilkan analisa palsu tanpa sistem padahal kedua
        # nya kosong. Dan ini enggak hanya kondisi SO 0 tapi sistem >0
        # ya tapi juga kebalikan yaitu Sistem tidak sama dengan 0 tapi
        # SO 0"): syarat so_h ≠ 0 DITAMBAHKAN — baris 1.SO rekap yang
        # terekam bernilai 0 = saldo SO KOSONG ("Saldo SO ada" yang
        # bermakna = saldo NYATA ≠ 0), apapun nilai kolom Sistemnya
        # (fallback 0 MAUPUN > 0 — keduanya dilaporkan user sebagai
        # analisa palsu): pasangan SO-0/tak-di-peta TIDAK lagi
        # di-Tanpa-Sistem-kan. so_h < 0 (saldo minus tercatat) tetap
        # SAH (saldo nyata — bukan kosong).
        # v3.20.2 — FIX BUG USER ("kenapa SBYDAR Mika/cup dipping So 25
        # lebih dari 0 dan sistem 0 tidak terdeteksi tanpa sistem di
        # kolom cek tab deviasi pcs dan deviasi gr"): kasus nyata —
        # pasangan ADA di peta 42.17 (keep_zero) tapi saldo sistemnya
        # TEPAT 0 (kolom Sistem tampil '-') SEDANGKA SO fisik nyata
        # (24.916) → v3.20.0 salah kelas: "saldo 0 sistem = informasi
        # sah" hanya berlaku utk KEBERADAAN BARIS (bukti sistem
        # MELACAK barang), BUKAN utk kesimpulan "deviasi
        # terverifikasi" — sistem bilang stok KOSONG padahal fisik ada
        # = sistem TIDAK memiliki saldo barang ini → Deviasi = SO murni
        # (24.916 − 0) sama tak terverifikasinya dgn pasangan tak
        # di-peta. "Tanpa Sistem" kini DUA bentuk: (a) tak ada di peta
        # 42.17, (b) ADA di peta tapi saldo sistem = 0 — keduanya
        # hanya bila SO rekap NYATA (≠ 0, v3.20.1). Kontrak lain utuh:
        # di-peta saldo > 0 → BUKAN (sistem benar-benar melacak stok);
        # SO 0 → TANPA label apapun nilai peta (v3.20.1); mode pivot /
        # peta kosong → kondisi mati.
        # PRIORITASI ke-2 — setelah Promix 04/RI Balancing (kelas
        # temuan STRUKTUR/PROVENANS DATA: fakta keberadaan baris, bukan
        # heuristik pola angka — label pola angka di bawahnya tetap
        # tampil sbg segmen); gap data sistem menentukan CARA BACA
        # seluruh baris (basis pembanding), pola angka baru bermakna
        # setelah basisnya jelas.
        # _ss_mask None = peta 42.17 kosong / mode 'pivot' → kondisi
        # MATI (tanpa file 42.17 yang dimuat, "tak ada di sistem" tak
        # bisa dibuktikan — jangan menuduh tanpa bukti; mode pivot =
        # user memilih basis running-stock by design).
        cond_tanpa_sistem = np.zeros(n, dtype=bool)
        if _ss_mask is not None:
            # v3.20.2 — _sis_nol: pasangan ADA di peta 42.17 tapi saldo
            # sistemnya 0 (sistem = nilai peta pasca-override — 0 persis
            # dari baris keep_zero file; fallback running-stock tak
            # tersentung klausa ini karena di-& dgn _ss_mask).
            _sis_nol = _ss_mask & (sistem == 0)
            # ARAH (b) — kontrak v3.20.0–v3.20.2 utuh: saldo rekap
            # (kolom H) ADA NYATA (baris 1.SO terekam di H & ≠ 0) TAPI
            # sisi sistem TIDAK punya saldo (tak di-peta / di-peta
            # bersaldo 0). Kejadian keluhan SBYDAR v3.20.2.
            cond_tanpa_sistem = (((~_ss_mask) | _sis_nol) & _so_h_rec
                                 & (so_h != 0))
            # v3.23.18 — ARAH (a) PEMBAGU (user: "analisa kolom cek yaitu
            # tanpa sistem kok gak ada ya? itu kondisi di mana saldo
            # sistem ada saldo nya dan saldo kolom H tidak ada atau
            # sebaliknya?"): SALDO SISTEM ADA (pasangan ADA di peta 42.17
            # bersaldo ≠ 0 — sistem benar-benar melacak stok) TAPI SALDO
            # KOLOM H TIDAK ADA (so_h == 0 — baris 1.SO tak direkam di
            # H MAUPUN terekam bernilai 0; keduanya tampil '-' di kolom
            # SO H — gap data sisi rekap). Gap data 42.17↔rekap kini
            # SIMETRIS: label terpicu ke ARAH MANA PUN ketika SATU sisi
            # bersaldo nyata dan sisi lainnya kosong.
            # Kontrak v3.20.1 UTUH di kedua batas: (1) pasangan TAK
            # di-peta (sistem = fallback running-stock, apapun nilainya)
            # & SO 0 → TETAP TANPA label (klasik analisa palsu §117-A2 —
            # arah (a) menuntut _ss_mask sehingga fallback tak pernah
            # memicu); (2) di-peta bersaldo 0 & kolom H 0 → TETAP TANPA
            # label ("keduanya kosong" §117-A7 — sistem == 0 gagal syarat
            # saldo nyata). Di-peta bersaldo ≠ 0 & SO rekap TERCATAT ≠ 0
            # → TETAP TANPA label (§117-A8 — deviasi terverifikasi, bukan
            # gap). SO H minus (-25) = saldo nyata tercatat → bukan arah
            # (a) (kolom H ADA saldonya) — arah (b) tetap menilai
            # kelengkapan peta untuk kasus itu.
            cond_tanpa_sistem = (cond_tanpa_sistem
                                 | (_ss_mask & (sistem != 0)
                                    & (so_h == 0)))

        # v3.11.7 — SEMUA LABEL TERPICU TAMPIL BERGABUNG ' · ' (user:
        # "Semua yang terpicu"): dulu np.select mengembalikan HANYA
        # label prioritas pertama — kondisi lain yang juga terpenuhi
        # tenggelam (mis. In>0 & SO turun ≥50% memicu Beda Tanggal DAN
        # Turun Drastis, hanya Beda Tanggal yang tampil). Urutan segmen
        # = URUTAN PRIORITAS; label PERTAMA tetap menentukan warna
        # baris + footer 'CEK n' + snapshot follow-up 'cek' (konsumen
        # split(' · ')[0] tak berubah makna; fp menetralkan 'cek').
        _CEK_COND_LABELS = (
            (cond_promix.to_numpy(dtype=bool), "Promix 04"),
            (cond_ri_bal, "RI Balancing"),
            (cond_tanpa_sistem, "Tanpa Sistem"),
            (cond_kosong_aktif, "Kosong (AKTIF)"),
            (cond_nonaktif_stok, "Non Aktif (Masih Stok)"),
            (cond_tanggal, "Beda Tanggal"),
            (cond_manual, "Hitung Manual"),
            (cond_hilang, "Hilang dari Pencatatan"),
            (cond_drastis, "Turun Drastis"),
            (cond_drastis_norec, "Turun Drastis (SO Tidak Diinput)"),
            (cond_naik, "Naik Drastis"),
            (cond_shift, "Shift Deviasi"),
            (cond_acr, "ACR to BOM"),
            (cond_bom0, "BOM 0"),
        )
        cek = np.array(
            [" \u00b7 ".join(lbl for c, lbl in _CEK_COND_LABELS
                              if bool(c[i]))
             for i in range(n)], dtype=object)

        # v3.9.51 — ANALISA DEVIASI LALU→KINI di teks CEK (user: "kolom
        # Cek tambahkan analisa Penurunan tertinggi, peningkatan tertinggi
        # atau berubah arah seperti pada tab laporan deviasi tab analisa.
        # Cuman tidak hanya penurunan tinggi atau peningkatan tinggi tapi
        # berapa persen penurunann atau peningkatan tersebut. Tapi hitung
        # penurunan dan peningkatan kuantiti deviasi di absolute dulu
        # ya."). Pembanding = |Deviasi(H)| vs |Σ Dev bulan lalu| —
        # ABSOLUT DULU (mirror v3.9.16 komparasi); klasifikasi mirror
        # ANALISA komparasi: tanda berlawanan → Berubah Arah; |selisih| ≤
        # toleransi → Stabil (TANPA label — CEK tetap fokus anomali);
        # selisih > 0 → Peningkatan Qty +p%, < 0 → Penurunan
        # Qty -p% (basis |lalu|; |lalu|=0 → label tanpa persen —
        # pembagian tak terdefinisi). Pasangan tanpa baris rekap lalu →
        # tanpa analisa. Segmen ditambahkan ke teks CEK dengan pemisah
        # ' · ' (label anomali check tetap di depan).
        _has_lalu = ~np.isnan(dev_lalu)
        _a_now = np.abs(deviasi)
        _a_lalu = np.abs(dev_lalu)
        _sel_l = _a_now - _a_lalu
        _tol_l = self._LALU_TOL_ABS + self._LALU_TOL_REL * _a_lalu
        _flip_l = _has_lalu & ((deviasi * dev_lalu) < 0.0)
        with np.errstate(divide="ignore", invalid="ignore"):
            _pct_l = np.where(_a_lalu > 0, _sel_l / _a_lalu, np.nan)
        ana = []
        for i in range(n):
            if not _has_lalu[i]:
                ana.append("")
            elif _flip_l[i]:
                ana.append(self.ANALISA_ARAH_TXT)
            elif abs(_sel_l[i]) <= _tol_l[i]:
                ana.append("")                    # Stabil — tanpa label
            else:
                _lab = (self.ANALISA_NAIK_TXT if _sel_l[i] > 0
                        else self.ANALISA_TURUN_TXT)
                _p = _pct_l[i]
                if not np.isnan(_p):
                    _sp = (f"{abs(_p) * 100:,.1f}"
                           .replace(",", "\u00a0").replace(".", ",")
                           .replace("\u00a0", "."))
                    _lab = f"{_lab} {'+' if _p > 0 else '-'}{_sp}%"
                ana.append(_lab)
        # v3.11 — KETERANGAN PO "Potensi PO belum dibuat" (user: "khusus
        # nama barang yang ada di file 32.24 atau eksternal atau campuran
        # tambah logika misal BARANG MASUK ada SO naik tapi 3224 0 dan
        # 9901 0 maka tambah keterangan = Potensi PO belum dibuat"):
        # segmen CEK pada TANGGAL ANALISA H — pasangan bersuplai
        # eksternal/campuran (32.24/9901) dgn BM rekap > 0 + SO naik,
        # namun TANPA penerimaan sistem 32.24 & 9901 → fisik naik tanpa
        # jejak sistem → besar kemungkinan PO belum dibuat di Accurate.
        # Logika/scope lengkap + cache per identitas data: po_keterangan.
        try:
            _po_map = potensi_po_map(data, self.in_detail)
        except Exception:
            _LOG.debug("deviasi: peta keterangan PO gagal dibangun",
                       exc_info=True)
            _po_map = {}
        _po_seg = np.zeros(n, dtype=bool)
        if _po_map:
            _h_int = int(h)
            # v3.16.0 — FIX (audit V3 U-12): potensi_po_map ber-kunci
            # KANONIK (norm_nama_barang_key × norm_nama_resto_key —
            # po_keterangan._build_map) tapi lookup memakai ejaan RAW
            # perwakilan append1 → pasangan drift ('1041.BDGUKU' dsb.)
            # me-miss senyap: kolom CEK tanpa "Potensi PO belum dibuat"
            # PADAHAL popup (potensi_po_label_for — normalisasi internal)
            # MENUNJUKKAN label-nya. Lookup kini ber-kunci kanonik
            # (idempoten — mirror U-13 di atas).
            _po_seg = np.array(
                [_h_int in _po_map.get((b, r), ())
                 for b, r in zip(_bk_s, _rk_s)],
                dtype=bool,
            )

        # v3.11.7 — SEGME "COM Tinggi (+x)" (user: "coba eksplore terkait
        # COM yang ditambahkan di kolom CEK ... selisih COM di tanggal 7
        # dengan acr > dari selisih median nya nah tambahkan analisa COM
        # Tinggi"): d(t) = COM(t) − ACR(t) per pasangan — COM = pemakaian
        # aktual resto, ACR = pemakaian sistem; d(H) > median d(t)
        # t=1..H−1 (≥3 hari valid, SO tercatat kedua ujung — anti label
        # palsu data sparse v3.9.27) → pemakaian fisik melampaui sistem
        # → pemicu deviasi stok. x = selisih di atas median. Modul
        # com_analisa: matriks H-independen per identitas data + hasil
        # per H — SharedPivotCache ber-key (data, h) menjamin tak basi;
        # kegagalan → segmen kosong (fitur pelengkap ≠ tabel gagal —
        # pola po_keterangan).
        # v3.11.8 — DUA ARAH (user: "enggak hanya com tinggi ya com rendah
        # juga masuk analisa"): d(H) < median → sistem mencatat pemakaian
        # LEBIH BESAR dari fisik → segmen "COM Rendah (−x)" (x = selisih
        # di bawah median; satu pasangan hanya satu arah — strict dua
        # sisi di com_gap_map).
        # v3.11.12 — AMBANG (user: "bisa gak set 50% > atau <"): min_pct
        # dari self.com_ambang (spinbox kartu Filter, dibagi GR & PCS via
        # SharedComAmbang) — gap wajib melampaui ambang% × |median|
        # sebelum pasangan diberi label (0 = semua selisih, perilaku
        # lama; default 50).
        try:
            _com_tmap = com_gap_map(data, int(h),
                                    min_pct=float(self.com_ambang))
        except Exception:
            _LOG.debug("deviasi: peta COM Tinggi/Rendah gagal dibangun",
                       exc_info=True)
            _com_tmap = {}
        _com_txt = np.full(n, "", dtype=object)
        if _com_tmap:
            # v3.13.0 — KUNCI SATUAN: peta COM kini ber-kunci
            # (barang, resto, satuan-ternormalisasi) — mirror
            # com_analisa._build_matrices ('GR'/'GR '/'gr' satu
            # kelompok; pasangan GR+PCS dianalisa TERPISAH, paritas
            # popup per-satuan & pivot tabel utama).
            _sat_com = (pivot["SATUAN"].astype(str)
                        .str.strip().str.upper().to_numpy())
            for _i, (_b, _r) in enumerate(zip(
                    barang_s.to_numpy(),
                    pivot["NAMA RESTO"].astype(str).to_numpy())):
                _ex = _com_tmap.get((_b, _r, _sat_com[_i]))
                if _ex is not None:
                    _side, _gap = _ex
                    if _side == "tinggi":
                        _com_txt[_i] = (f"{COM_TINGGI_LABEL} "
                                        f"({_fmt_selisih_gap(_gap)})")
                    else:
                        _com_txt[_i] = (f"{COM_RENDAH_LABEL} "
                                        f"({_fmt_selisih_gap(-_gap)})")

        # v3.11.9 — SEGME "Beda dari Resto Lain" (user: "deviasi yang beda
        # dari resto lain (mis. surplus sendiri dan bulanan juga surplus)"):
        # pasangan ini searah DUA-DUANYA — deviasi(H) DAN deviasi bulan lalu
        # sama-sama surplus / sama-sama defisit (dua-duanya non-zero non-NaN)
        # — sementara resto lain utk barang+SATUAN yang sama DIDOMINASI arah
        # BERLAWANAN → perilaku resto ini menyendiri (bukan pola barang
        # lintas-resto — mis. master harga/satuan salah).
        # v3.11.22 — AMBANG RASIO (user meminta ULANG: "deviasi yang beda
        # dari resto lain, misal surplus sendiri dan bulanan juga surplus
        # — tambahkan di kolom cek" — label nyaris TAK PERNAH terlihat):
        # syarat lama "TIDAK ADA satu pun resto lain searah" (_same == 0)
        # terbukti nyaris mustahil di data produksi (probe data asli user
        # probes/v31122: 698 kandidat searah-dua-periode di GR — median 13
        # resto lain searah → HANYA 3 baris kena; PCS 0/690): barang yang
        # sama cenderung seragam arahnya lintas resto (pola barang), resto
        # yang benar-benar menyendiri tetap punya beberapa "teman" arah
        # yang tak relevan → veto total membunuh segmen. SYARAT BARU:
        # resto lain BERLAWANAN ≥ 3× resto lain searah (≥75% pembanding
        # berlawanan) DAN ≥2 berlawanan — subsumsi perilaku lama utk grup
        # kecil (same=0 & opp>=2 tetap kena — grup 3 resto tak berubah).
        # Label menyertakan rasio: "Beda dari Resto Lain (Surplus ·
        # 18/20 resto lain Defisit)" — N = resto lain berlawanan, M =
        # pembanding ber-deviasi-nonzero (resto lain ber-deviasi 0/NaN
        # tetap NETRAL — tak masuk pembilang/penyebut, tak memveto).
        # v3.11.30 — DATA SAAT INI SAJA, TANPA file bulan lalu (user:
        # "deviasi yang beda sendiri misal nilai nya negatif padahal dalam
        # 1 grup nama barang dominan positif — udah bekerja kan? kok
        # seperti nya belum"): syarat dua-periode (searah H & lalu) + gate
        # `if lalu_map` membuat segmen MATI bila file ⚖ tak dimuat — padahal
        # keluhan user murni arah DATA SAAT INI. Kini: grup = NAMA BARANG
        # (v3.11.59: + SATUAN — pembanding se-satuan dgn baris analisa,
        # lihat blok fix v3.11.59 di bawah), kandidat
        # = baris ber-deviasi ≠ 0 (arah lalu TAK lagi disyaratkan), ambang
        # rasio v3.11.22 tetap. Hanya bila len(idxs) ≥ 3 (self + ≥2 resto
        # lain pembanding). Resto lain ber-deviasi 0/NaN dianggap NETRAL
        # (bukan searah, bukan berlawanan — tak memveto).
        # v3.11.59 — FIX "BEDA DARI RESTO LAIN" (P2): grup lama = NAMA
        # BARANG saja atas SEMUA baris pivot shared GR+PCS — baris PCS
        # resto lain (yang bahkan tak tampil di tab GR) ikut jadi
        # pembanding & resto yang sama terhitung 2x (baris GR + PCS)
        # -> label PADAM (bukti: barang X GR R1=+90, R2-R4=-90; PCS
        # R5-R7=+90 -> di tab GR R1 seharusnya 'Surplus - 3/3 resto lain
        # Defisit' tapi same=3 dari PCS R5-R7 mematikan label). Kini
        # (a) SATUAN masuk kunci grup — pembanding WAJIB sama satuan
        # dgn baris yang dianalisa (normalisasi strip+upper, mirror
        # filter tab _prepare_rows: 'GR '/'gr' satu kelompok dgn 'GR';
        # di tab PCS pembanding = baris non-GR bersatuan sama), dan
        # (b) resto dihitung UNIK — resto sama dgn baris analisa
        # dikecualikan (identitas resto = _norm_resto_lalu, konvensi
        # join repo); resto lain dgn >1 baris se-satuan (duplikat raw
        # 'GR' vs 'GR ') cukup 1x — baris ber-deviasi-nonzero PERTAMA
        # yang menang (urutan pivot, deterministik); resto ber-deviasi
        # 0/NaN di semua barisnya tetap NETRAL. Ambang rasio v3.11.22
        # & format label TIDAK berubah.
        _br_txt = np.full(n, "", dtype=object)
        _grp_br: dict = {}
        # v3.11.59 — kunci grup (barang, satuan-ternormalisasi) +
        # identitas resto ternormalisasi utk dedup (konvensi join repo).
        _resto_br = (norm_nama_resto_key_series(
            pivot["NAMA RESTO"].astype(str)).to_numpy())
        _satuan_br = (pivot["SATUAN"].astype(str).str.strip()
                      .str.upper().to_numpy())
        for _i, _b in enumerate(barang_s.to_numpy()):
            _grp_br.setdefault((str(_b), _satuan_br[_i]), []).append(_i)
        for _idxs in _grp_br.values():
            if len(_idxs) < 3:
                continue
            for _i in _idxs:
                _d0 = float(deviasi[_i])
                if _d0 == 0.0:
                    continue
                _r0 = _resto_br[_i]
                _same = 0
                _opp = 0
                _seen_br: set = set()
                for _j in _idxs:
                    if _j == _i:
                        continue
                    _rj = _resto_br[_j]
                    if _rj == _r0:
                        continue   # resto sama dgn baris analisa
                    _dj = float(deviasi[_j])
                    if _dj == 0.0:
                        continue   # NETRAL — tak masuk pembilang/penyebut
                    if _rj in _seen_br:
                        continue   # resto ini sudah menyumbang 1x
                    _seen_br.add(_rj)
                    if (_dj > 0.0) == (_d0 > 0.0):
                        _same += 1
                    else:
                        _opp += 1
                # v3.11.22 — ambang RASIO pengganti veto-total:
                # berlawanan ≥ 3× searah (≥75% pembanding) & ≥2
                # berlawanan (lihat blok komentar v3.11.22 di atas).
                if _opp >= 3 * _same and _opp >= 2:
                    _side = "Surplus" if _d0 > 0.0 else "Defisit"
                    _oside = "Defisit" if _d0 > 0.0 else "Surplus"
                    _br_txt[_i] = (
                        f"Beda dari Resto Lain ({_side} \u00b7 "
                        f"{_opp}/{_opp + _same} resto lain {_oside})")

        if any(ana) or _po_seg.any() or any(_com_txt) or any(_br_txt) \
                or cond_shift.any():
            cek = np.array(
                [" \u00b7 ".join(p for p in (c, sh,
                                             POTENSI_PO_LABEL if po else "",
                                             ct, br, a) if p)
                 for c, sh, po, ct, br, a in zip(cek, _sh_txt, _po_seg,
                                                 _com_txt, _br_txt, ana)],
                dtype=object)

        result = pd.DataFrame({
            "Resto": pivot["NAMA RESTO"].astype(str).to_numpy(),
            "Nama Barang": barang_s.to_numpy(),
            "Satuan": pivot["SATUAN"].astype(str).to_numpy(),
            "AKTIF/NON": aktif_s.to_numpy(),
            "KATEGORI": kategori_s.to_numpy(),   # v3.9.13
            "SO_H-2": so_m2,
            "SO_H-1": so_m1,
            "In_H-1": in_m1,
            "SO_H": so_h,
            "In_H": in_h,
            "Out_H": out_h,
            "BK_H": bk_h,
            "SO_H+1": so_p1,
            "In_H+1": in_p1,
            "SO_H+2": so_p2,
            "Sistem": sistem,
            "Deviasi": deviasi,
            # v3.20.1 — Rank per grup Nama Barang (kelas satuan tab) by
            # |Deviasi| desc method='min'; deviasi 0 → NaN ('-').
            "Rank": rank,
            "CEK": cek,
            # v3.23.5 — AUDIT FIX 1-d#8 (deep audit): kolom "Max
            # Deviasi" + kolom bantu "_ABS" DIHAPUS dari hasil pivot —
            # nol konsumen sejak v3.9.18 (kolom tampilan dihapus; hanya
            # komentar yg menyebut) TAPI groupby-transform + kolom
            # abs tetap DIHITUNG setiap refresh (biaya + satuan-blind:
            # groupby("Nama Barang") mencampur baris GR+PCS). Bila suatu
            # saat di-revive: hitung per (barang, kelas-satuan).
            "ACR": acr,
            "Total ACR": total_acr,
            "Dev to BOM%": dev_to_bom,
            "Dev. Bulan Lalu": dev_lalu,   # v3.9.53 — NaN = tanpa file/pasangan
        })
        # v3.9.53 — label sumber Dev. Bulan Lalu ("WEEK n · <bulan>") menempel
        # di frame pivot: view cache-HIT (PCS membaca frame yang SAMA via
        # SharedPivotCache) → label konsisten antar tab; dibaca _prepare_rows
        # utk status (None = tanpa file → petunjuk muat file tab 📋 ⚖).
        result.attrs["dev_lalu_label"] = lalu_label
        # v3.13.0 — POTENSI PO verifiability: detail IN kosong/tak
        # lengkap → peta potensi kosong (bukan berarti "tidak ada
        # potensi") — _prepare_rows menyatakan di status footer
        # (pembeda "bukan potensi" vs "tak bisa diverifikasi").
        result.attrs["po_verifiable"] = potensi_po_verifiable(
            self.in_detail)

        # v3.9.34 — kolom Nominal = Harga 41.09 (dinormalkan ke satuan
        # pasangan) × Deviasi (helper bersama nominal_common; None → NaN
        # bila barang tak ada di 41.09 / harga None / satuan tak
        # ter-cover rasio → tampil '-'). Cache (barang, satuan) → harga
        # = TUPLE (peta, dict) — PEMBACA memvalidasi identitas `is`
        # (v3.9.34a RACE FIX, mirror komparasi: worker in-flight dgn peta
        # lama boleh menulis — tuple ber-peta-lama otomatis dibuang saat
        # dibaca → rebuild dari peta aktif; load_data reset tetap jalan).
        # Out_H/BK_H TETAP dihitung di result (rumus internal Stok
        # Seharusnya & CEK) — hanya kolom TAMPILAN yang dihapus.
        _c34 = self._harga_pair_cache
        if _c34 is not None and _c34[0] is self.harga_map:
            _cache: dict = _c34[1]
        else:
            _cache = {}
            # v3.9.38 — pasangan Deviasi PERSIS 0 TAK PERLU CARI HARGA
            # (user: "Kuantiti Deviasi 0 takperlu cari harga. Cek juga
            # keseluruhan terkait ini"): lookup dilewati utk baris qty-0
            # (cache tetap dibangun utk pasangan ≠ 0 — pasangan lain
            # resto lain boleh memakai kunci sama).
            _devn34 = pd.to_numeric(result["Deviasi"], errors="coerce")
            for _b, _s, _d in zip(result["Nama Barang"].astype(str),
                                  result["Satuan"].astype(str), _devn34):
                if (_b, _s) in _cache:
                    continue
                if pd.notna(_d) and float(_d) == 0.0:
                    continue          # qty dev 0 → tak perlu harga
                _cache[(_b, _s)] = lookup_harga_pair(
                    self.harga_map, self.konversi_map, _b, _s)[0]
            self._harga_pair_cache = (self.harga_map, _cache)
        _hpn = [_cache.get((str(_b), str(_s)))
                for _b, _s in zip(result["Nama Barang"],
                                  result["Satuan"])]
        # v3.9.38 — Deviasi 0 → Nominal 0.0 TANPA harga (mirror
        # nominal_common; tampil '-' identik NaN — perubahan semantik:
        # bukan 'tanpa harga').
        result["Nominal"] = pd.Series(
            [0.0 if (pd.notna(_d) and float(_d) == 0.0)
             else (np.nan if _h is None else float(_h) * float(_d))
             for _h, _d in zip(_hpn, pd.to_numeric(
                 result["Deviasi"], errors="coerce"))],
            dtype="float64")

        if result.empty:
            return result

        # v3.9.51 — Rank lama (per-BARIS dalam kelompok barang — 1..k per
        # resto) DIHAPUS dari pivot: kini RANK PER BARANG (Σ|Deviasi|
        # kelompok) dihitung di _prepare_rows atas frame TERFILTER (benar
        # per tab GR/PCS + renumber mengikuti filter aktif) dan tampil
        # MERGE-VERTIKAL per kelompok (pola tab 🛒 Rincian PO).
        # (v3.23.5 — Max Deviasi groupby-max dihapus — lihat catatan di
        # init dict atas; kolom _ABS tak lagi dibuat.)
        return result

    def _prepare_rows(self, st: dict) -> dict:
        """Pure pandas: filter cached pivot + sort → items tree (thread-safe)."""
        pivot_df = self._cached_pivot
        if pivot_df is None or pivot_df.empty:
            return {"items": [], "kpi": (0, 0.0, 0),
                    "status": "Tidak ada data."}

        # Filter by Satuan mode
        # v3.11.10 — FIX (audit 3-a) bug #7: strip+upper (mirror
        # _filtered_pivot) — 'GR ' trailing-space masuk tab GR
        # (probe p16; README v3.9.42: 57 nilai 'GR ' di data user).
        _sat_u = pivot_df["Satuan"].astype(str).str.strip().str.upper()
        if self.satuan_mode == "GR":
            filtered = pivot_df[_sat_u == "GR"]
        else:
            filtered = pivot_df[_sat_u != "GR"]
        # v3.9.72 — FIX 5 (audit UX 2-b): total baris TAB (pra filter
        # KATEGORI/AKTIF/⧩) — utk status "n dari N baris" (parity dgn
        # pivot "terfilter X/Y" — user tahu filter aktif menyaring
        # sebagian data, bukan data memang cuma segitu).
        _total_tab_rows = len(filtered)

        # v3.9.13: filter KATEGORI POST-PIVOT (SharedPivotCache tetap dihitung
        # 1× utk GR+PCS — permintaan user: "tambah filter kategori di tab
        # deviasi pcs dan gr"). KATEGORI per-barang (1:1) → filter ini
        # barang-granular.
        # v3.9.45 — passthrough HANYA seleksi default 'Deviasi' (kelas
        # 100383 tetap tampil by default); seleksi eksplisit lain STRICT
        # (fix "ganti kategori tidak terjadi apa apa" — 90% baris '-'
        # membuat passthrough universal v3.9.44 = filter no-op);
        # KATEGORI_BLANK_LABEL = khusus baris tanpa kategori master.
        _nblank_hidden = 0   # v3.9.53 — transparansi barang blank tersembunyi
        if st.get("kategori") and "KATEGORI" in filtered.columns:
            if st["kategori"] == KATEGORI_BLANK_LABEL:
                filtered = filtered[
                    kategori_blank_mask(filtered["KATEGORI"])]
                if filtered.empty:
                    # v3.9.46 — pesan KOSONG yang jujur (bukan generik):
                    # entry SELALU ada sekarang — bila 0 baris, bilang
                    # KENAPA (semua baris tampil di tab ini sudah
                    # berkategori master) supaya tak dicurigai bug.
                    return {"items": [], "kpi": (0, 0.0, 0),
                            "status": (
                                "0 baris tanpa kategori master — semua "
                                "barang yang tampil di tab "
                                f"{self.satuan_mode} ini sudah punya "
                                "kategori '21. DBS Kategori'.")}
            elif kategori_filter_mask(filtered["KATEGORI"],
                                      st["kategori"]) is not None:
                # v3.9.49 — entri GABUNGAN default (kategori Rekap Mentah).
                # v3.9.53 — kini STRICT: HANYA nilai kategori yang cocok
                # (user: "kok ada nama barang yang bukan kategori COM
                # Deviasi + Packaging Deviasi misal BASKOM STAINLESS 18
                # CM, BASKOM STAINLESS UK 26 CM dll coba cek apa ini
                # bug?" — passthrough blank v3.9.45 (a) membuat barang
                # TANPA kategori (BASKOM dll.) ikut tampil di seleksi
                # default. Proteksi kelas 100383 kini dipenuhi KATEGORI
                # REKAP v3.9.49 (barang ber-deviasi ber-kategori rekap
                # tetap tampil, mis. BUMBU PASTA KUAH (V.20)); kelas
                # TANPA kategori = entry '(Tanpa Kategori)' + jumlah
                # tersembunyi dinyatakan di status — tidak lenyap senyap).
                _mmask = kategori_filter_mask(
                    filtered["KATEGORI"], st["kategori"])
                _nblank_hidden = int((~_mmask & kategori_blank_mask(
                    filtered["KATEGORI"])).sum())
                filtered = filtered[_mmask]
            elif kategori_passthrough(st["kategori"]):
                _blank = kategori_blank_mask(filtered["KATEGORI"])
                filtered = filtered[
                    (filtered["KATEGORI"].astype(str)
                     == str(st["kategori"]))
                    | _blank]
            else:
                filtered = filtered[
                    filtered["KATEGORI"].astype(str)
                    == str(st["kategori"])]
            if filtered.empty:
                return {"items": [], "kpi": (0, 0.0, 0),
                        "status": "Tidak ada baris untuk kategori ini."}

        # v3.9.49 — filter AKTIF/NON (user: "kolom Aktif dan non aktif
        # pindah ke bagian filter dekat kategori aja" — pindahan kolom
        # tabel). Nilai pivot dinormalisasi (strip+upper) saat compute —
        # kecocokan identik CEK 'Kosong (AKTIF)'/'Non Aktif (Masih
        # Stok)'; '(Kosong)' = barang
        # tanpa status master (kelas 100383 — pola blank kategori).
        if st.get("aktif") and "AKTIF/NON" in filtered.columns:
            if st["aktif"] == "(Kosong)":
                filtered = filtered[
                    kategori_blank_mask(filtered["AKTIF/NON"])]
            else:
                _a = filtered["AKTIF/NON"].astype(str).str.strip().str.upper()
                filtered = filtered[_a == str(st["aktif"]).strip().upper()]
            if filtered.empty:
                return {"items": [], "kpi": (0, 0.0, 0),
                        "status": ("Tidak ada baris untuk status "
                                    f"AKTIF/NON '{st['aktif']}'.")}

        # v3.19.1 — FILTER HELPER CEK MULTI-PILIH (user: "Buat filter
        # seperti Akfit/non yaa jadi nama filter nya CEK dan isi nya
        # ringkasan aja ... jadi gak perlu sebut angka nya" + "oiya
        # filter helper CEK bisa multi filter ya"): baris ditampilkan
        # bila SALAH SATU segmen teks CEK ber-prefiks SALAH SATU label
        # tercentang (match-ANY) — segmen = potongan teks ber-pisah ' · '
        # (label utama maupun segmen analisa COM/PO/Bedaresto/lalu-kini);
        # 'COM Tinggi (+25)' cocok 'COM Tinggi'; 'Turun Drastis (SO
        # Tidak Diinput)' ikut label lebar 'Turun Drastis'; detail
        # 'Level ×N tgl X' segmen SHIFT tidak pernah cocok label
        # (angkanya justru yang tak disyaratkan — user). '(tanpa CEK)'
        # menampung baris tanpa label.
        if st.get("cek"):
            _labs = {str(x).strip() for x in st["cek"]}
            _hit_labs = {l.lower() for l in _labs if l != TANPA_CEK}
            _tanpa = TANPA_CEK in _labs
            filtered = filtered[filtered["CEK"].astype(str).map(
                lambda t: any(_cek_label_hit(t, _l) for _l in _hit_labs)
                or (_tanpa and (not str(t).strip()
                                or str(t).strip() == "-")))]
            if filtered.empty:
                return {"items": [], "kpi": (0, 0.0, 0),
                        "status": ("Tidak ada baris ber-label CEK "
                                    f"{sorted(_labs)} di tab "
                                    f"{self.satuan_mode} ini.")}

        # v3.5: filter header ⧩ — kecocokan nilai TERFORMAT (identik dgn
        # yang tampil di tabel; menggantikan RESTO/Nama Barang combo)
        # v3.12.1 — FIX filter: seleksi popup ber-LABEL tampilan ('␣' /
        # '(Kosong)') — cocokkan mentah ATAU label (pola v3.11.10 clone).
        for col, sel in st["col_sel"].items():
            if col in filtered.columns:
                fmt = self._format_col_series(col, filtered[col])
                filtered = filtered[filter_disp_mask(fmt, sel)]

        # v3.23.26 — FILTER RESTO HIGHLIGHT (user: "pada fitur highlight
        # resto itu kan hanya mewarnai resto nya nah sekarang buat jadi
        # bisa difilter juga dong pada tab devaisi pcs dan tab deviasi
        # gr"): st["resto_hl"] (tombol ★ Resto Highlight kartu Filter) →
        # hanya baris ber-resto anggota self.resto_highlight (set kartu
        # Highlight Resto tab ⚙️ Config — normalisasi strip+upper PERSIS
        # pewarnaan sel Resto resto_khusus_cells → WYSIWYG: baris yang
        # lolos = baris yang sel Resto-nya amber).
        if st.get("resto_hl"):
            _hl = self.resto_highlight
            if not _hl:
                return {"items": [], "kpi": (0, 0.0, 0),
                        "status": ("Filter ★ Resto Highlight aktif — "
                                   "belum ada resto highlight tersimpan; "
                                   "pilih resto di tab ⚙️ Config kartu "
                                   "'Highlight Resto' dulu.")}
            _ru = filtered["Resto"].astype(str).str.strip().str.upper()
            filtered = filtered[_ru.isin(_hl)]
            if filtered.empty:
                return {"items": [], "kpi": (0, 0.0, 0),
                        "status": ("0 baris — tidak ada resto highlight ("
                                   + ", ".join(sorted(_hl))
                                   + ") pada data tab "
                                   + ("GR" if self.satuan_mode == "GR"
                                      else "PCS")
                                   + " yang sedang difilter.")}
        # v3.23.26 — FILTER KOLOM ✓ (status centang follow-up): funnel ⧩
        # kolom ✓ → st["col_sel"]["✓"] berisi label CHECK_FILTER_ON/OFF;
        # ✓ bukan kolom pivot (status dihitung saat render) → mask
        # khusus; kolom lain di col_sel tetap lewat filter_disp_mask.
        _chk_sel = (st.get("col_sel") or {}).get("✓")
        if _chk_sel is not None:
            filtered = self._apply_check_state_filter(filtered, st,
                                                      _chk_sel)

        if filtered.empty:
            # v3.9.68 — TRI-STATE (audit eksternal T1): bila penyebab 0
            # baris adalah seleksi ⧩ KOSONG (filter aktif — bisa terjadi
            # lintas sesi via restore), katakan EXPLISIT + cara keluar.
            _hint = zero_row_filter_message(st["col_sel"])
            _generic = (f"Tidak ada data "
                        f"{'GR' if self.satuan_mode == 'GR' else 'PCS'} "
                        f"setelah filter.")
            return {"items": [], "kpi": (0, 0.0, 0),
                    "status": _hint or _generic}

        filtered = (
            filtered
            .assign(_abs_dev=filtered["Deviasi"].abs())
            .sort_values(["Nama Barang", "_abs_dev"], ascending=[True, False])
            .drop(columns=["_abs_dev"])
        )

        # v3.9.51 — pivot basi tanpa kolom baru (teoretis — cache direset
        # load_data): guard supaya _prepare_rows tetap jalan.
        if "Dev. Bulan Lalu" not in filtered.columns:
            filtered = filtered.assign(**{"Dev. Bulan Lalu": np.nan})

        col_ids = [c[0] for c in self.COLUMNS]
        n = len(filtered)
        total_dev = float(filtered["Deviasi"].abs().sum())
        cek_series = filtered["CEK"].astype(str).str.strip()
        # v3.9.51 — hitung baris ber-LABEL ANOMALI CHECK saja (label
        # kanonik _CEK_CHECK_LABELS): baris yang teks CEK-nya HANYA
        # segmen analisa lalu-kini ('Berubah Arah' / 'Penurunan
        # Qty -25,0%' / dst) bukan
        # anomali check — jangan menggelembungkan angka 'CEK n' footer.
        # v3.23.5 — split paren-aware (segmen ber-kurung utuh)
        _cek_primary61 = cek_series.map(
            lambda s: _cek_segments(s)[0].strip())
        cek_count = int(_cek_primary61.isin(self._CEK_CHECK_LABELS).sum())
        # v3.9.61 — SEKAT WARNA KELOMPOK dihapus (urutan render tetap di-
        # sort by (Nama Barang, |Dev| desc) → kelompok barang KONTIGU).
        # v3.11.32 — ZEBRA PER-GRUP DIKEMBALIKAN (user: 'penanda visual oh
        # ini sudah grup barang lain'): pita latar evenrow/oddrow dipasang
        # DINAMIS per-kelompok di _apply_group_zebra (bukan dibakar di
        # payload — ikut urutan sort aktif); mesin band lama (grp0/grp1
        # baked di items) TETAP dihapus.
        items = []
        fp_map = {}
        row_snaps = {}
        neg_cells = []    # v3.9.2 — per-cell minus (kolom Deviasi)
        zero_cells = []   # v3.9.2 — per-cell deviasi == 0
        hl_cells = []     # v3.9.18 — highlight kolom Deviasi & SO_H
        # v3.11.30 — sel CEK COM Tinggi/Rendah (warna — user).
        com_tinggi_cells = []
        com_rendah_cells = []
        # v3.23.19 — sel Resto resto TERPILIH-CONFIG (user: "tambahkan
        # fitur highlight nama resto ... supaya aku bisa pilih resto mana
        # yang mau aku highlight di kolom nama resto pada tab deviasi gr
        # dan deviasi pcs") — restore kontrak v3.11.40 kini driven
        # self.resto_highlight (config.json 'RestoHighlight' via tab ⚙️
        # Config; default frozenset() → TIDAK ADA sel — identik polos
        # v3.23.17–18).
        resto_khusus_cells = []
        _resto_hl = self.resto_highlight
        store = self.store
        asal = f"DEVIASI {self.satuan_mode}"
        # FIX 6d1-01 — index entri store lama (kunci fp era volatil 'cek'):
        # {identitas-stabil → kunci aktual}. Baris tetap ☑ meski label
        # CEK-nya berubah pasca-entri (ambang ACR to BOM / file lalu);
        # uncheck menghapus entri lama tsb via _followup_keys_for.
        legacy_fp = self._legacy_fp_index()
        # v3.12.3 — index PASANGAN (sekali per render — pola legacy_fp):
        # baris ber-pasangan sama dgn entri IMPOR / era nilai-tergeser
        # tetap ☑ (fp beda asal/satuan/h — user: "ada keterangan ... sudah
        # masuk follow up gak? buat aja kecentang ya").
        pair_idx = self._pair_key_index() if store is not None else {}
        # v3.3.1 FIX "Saldo SO kosong semua": vektorisasi v3.2 lupa memasukkan
        # kolom matrix selain SO_H/Sistem/Deviasi ke cols_np → semua kolom
        # SO_H-2 … SO_H+2, In, Out, BK jatuh ke `else 0` → selalu tampil "-".
        # Kini SEMUA kolom numerik diekstrak (identik perilaku v3.1 row.get).
        # v3.9.34 — Out_H/BK_H keluar tampilan (tetap dipakai rumus
        # internal); Nominal masuk jalur numerik (NaN tanpa harga → 0
        # → tampil '-'). v3.20.1 — Rank MASUK (kolom tabel pengganti
        # SO_H+2); SO_H+2 TETAP diekstrak walau keluar tampilan —
        # snapshot so_p2 (follow-up format file sample) membacanya.
        cols_np = {c: filtered[c].to_numpy() for c in
                   ("Resto", "Nama Barang", "Satuan",
                    "AKTIF/NON", "CEK")}   # v3.9.29 — KATEGORI keluar tampilan
        for c in ("SO_H-2", "SO_H-1", "In_H-1", "SO_H", "In_H",
                  "SO_H+1", "In_H+1", "SO_H+2", "Rank",
                  "Sistem", "Deviasi", "Nominal",
                  "Dev to BOM%"):
            cols_np[c] = pd.to_numeric(
                filtered[c], errors="coerce").fillna(0).to_numpy(
                dtype="float64")
        # v3.9.51 — Dev. Bulan Lalu: NaN DIPERTAHANKAN (format khusus
        # _fmt_dev_lalu — '-' = tanpa rekap lalu vs '0' = ada, bernilai 0;
        # fillna(0) akan menyamarkan keduanya).
        cols_np["Dev. Bulan Lalu"] = pd.to_numeric(
            filtered["Dev. Bulan Lalu"], errors="coerce").to_numpy(
            dtype="float64")
        # v3.11.30 — RANK DIHAPUS TOTAL dari kolom CEK (user: "hapus aja
        # rank dari kolom cek di tab deviasi gr dan deviasi pcs"): sel
        # CEK = label PER-BARIS murni (label anomali + segmen analisa,
        # raw _cek_disp). RAW: _cek_map (teks display utuh) + snapshot
        # (label utama utk follow-up). Era prefiks "Rank N · "
        # (v3.11.27-29) ditutup.
        # v3.20.0 — MODE TAMPILAN CEK: _cek_disp kini bisa RINGKAS
        # (label utama + badge '+n' — lihat _cek_display_text) sesuai
        # self.cek_ringkas; teks MENTAH utuh tetap disimpan utuh di
        # _cek_map (tooltip/sort/parser ▲▼/test) — display saja yang
        # dipadatkan.
        _cek_raw = [self._fmt_num(cols_np["CEK"][i]) for i in range(n)]
        _cek_disp = [self._cek_display_text(t) for t in _cek_raw]
        cek_map = {}    # v3.11.15 — teks CEK MENTAH per iid
        cek_disp_map = {}   # v3.20.0 — teks CEK DISPLAY per iid
        for i in range(n):
            barang = str(cols_np["Nama Barang"][i])
            resto = str(cols_np["Resto"][i])
            values = [""] * len(col_ids)  # ✓ diisi di bawah
            for j, col_id in enumerate(col_ids):
                if col_id == "✓":
                    continue
                val = cols_np[col_id][i] if col_id in cols_np else 0
                # v3.11.27 — cabang "Rank" DIHAPUS bersama kolomnya
                # (peringkat pindah ke segmen pertama teks CEK — lihat
                # blok elif col_id == "CEK" di bawah).
                if col_id == "Nama Barang":
                    # v3.11.19 — OPSI A "PARITAS EXCEL USER": nama
                    # barang DIULANG di SETIAP baris (file kerja user =
                    # 0 merged cell — nama selalu tampak; keluhan
                    # "hanya 1 nama per grup" berulang 3× sejak v3.9.55
                    # tuntas permanen). v3.11.27 — tabel datar total;
                    # nilai mentah identik tetap di snapshot utk
                    # double-click/follow-up/sort/filter.
                    values[j] = barang
                elif col_id == "CEK":
                    # v3.11.30 — TANPA prefiks Rank (dihapus total —
                    # user): PER-BARIS datar — label anomali baris ini +
                    # segmen analisa (raw _cek_disp, termasuk "Beda dari
                    # Resto Lain (…)" v3.11.22). snap['cek'] (follow-up)
                    # TETAP label utama RAW — tak tersentuh.
                    values[j] = _cek_disp[i]
                elif col_id == "Dev. Bulan Lalu":
                    values[j] = self._fmt_dev_lalu(val)
                elif col_id == "Dev to BOM%":
                    values[j] = self._fmt_pct(val)
                elif col_id == "Nominal":
                    # v3.9.51 — Currency Rp (user: "Semua data nominal
                    # diberi format Currency Rp") — NaN/0 tetap '-'.
                    values[j] = fmt_rp_cell(val)
                else:
                    values[j] = self._fmt_num(val)

            # v3.2: fingerprint + snapshot (raw, tanpa format tampilan)
            # v3.9.6: snapshot diperluas — kolom tanggal SO (H-2..H+2) +
            # Loss Surplus to BOM (= Dev to BOM%) utk format Follow Up
            # "seperti file sample" (sheet Follow UP file asli user).
            snap = {
                "asal": asal,
                "resto": resto,
                "barang": barang,
                "satuan": str(cols_np["Satuan"][i]),
                "aktif": str(cols_np["AKTIF/NON"][i]),
                "h": st["tanggal_h"],
                "so": float(cols_np["SO_H"][i]),
                "sistem": float(cols_np["Sistem"][i]),
                "deviasi": float(cols_np["Deviasi"][i]),
                "cek": _cek_segments(str(cols_np["CEK"][i]))[0].strip(),
                "so_m2": float(cols_np["SO_H-2"][i]),
                "so_m1": float(cols_np["SO_H-1"][i]),
                "so_p1": float(cols_np["SO_H+1"][i]),
                "so_p2": float(cols_np["SO_H+2"][i]),
                "loss_bom": float(cols_np["Dev to BOM%"][i]),
            }
            # FIX 6d1-01 — fp STABIL (bagian 'cek' volatil dinetralkan —
            # lihat _fp_stable): centang bertahan saat label CEK berubah;
            # entri lama dicocokkan lewat identitas-stabil (legacy_fp).
            # v3.12.3 — ☑ level PASANGAN: entri IMPOR (asal IMPORT,
            # satuan '') / entri era nilai-tergeser tetap menandai baris
            # pasangan sama (pencocokan fp mentah saja akan menyembunyikan
            # ☑ — baris hasil impor v3.12.2 tampak belum dipantau).
            fp = self._fp_stable(snap)
            checked = store is not None and (
                store.has(fp) or fp in legacy_fp
                or bool(self._pair_matched_keys(snap, pair_idx)))
            values[0] = CHECK_ON if checked else CHECK_OFF
            fp_map[f"row_{i}"] = fp
            row_snaps[f"row_{i}"] = snap
            # v3.11.15 — teks CEK utuh per iid (sumber sort kolom CEK,
            # auto-fit, filter clone ⛶, tombol analisa ▲▼).
            # v3.20.0 — MENTAH utuh (mode Ringkas tak memengaruhi);
            # teks display ringkas hidup di cek_disp_map.
            cek_map[f"row_{i}"] = _cek_raw[i]
            cek_disp_map[f"row_{i}"] = _cek_disp[i]

            tags = []
            deviasi = cols_np["Deviasi"][i]
            if pd.notna(deviasi):
                # v3.9.2: minus merah PER CELL (kolom Deviasi saja) —
                # sebelumnya SATU nilai minus membuat SELURUH BARIS merah.
                # Fallback Tk 8: perilaku lama (tag per baris).
                if deviasi < 0:
                    if self._cell_tags:
                        neg_cells.append((f"row_{i}", "Deviasi"))
                    else:
                        tags.append("negative")
                elif deviasi == 0:
                    if self._cell_tags:
                        zero_cells.append((f"row_{i}", "Deviasi"))
                    else:
                        tags.append("zero_dev")
            # v3.9.34 — mirror pola Deviasi utk kolom Nominal: minus
            # merah PER CELL (NaN tanpa harga di-skip; fallback Tk 8 =
            # tag baris 'negative' — persis jalur Deviasi).
            nominal = cols_np["Nominal"][i] if "Nominal" in cols_np \
                else None
            if pd.notna(nominal) and nominal < 0:
                if self._cell_tags:
                    neg_cells.append((f"row_{i}", "Nominal"))
                else:
                    tags.append("negative")
            # v3.9.6: kolom kategori Deviasi — minus merah PER CELL juga di
            # "Dev to BOM%" & "Stok Seharusnya" (ACR/Total ACR/Max Deviasi
            # non-negatif by construction).
            if self._cell_tags:
                if cols_np["Dev to BOM%"][i] < 0:
                    neg_cells.append((f"row_{i}", "Dev to BOM%"))
                # v3.9.51 — Stok Seharusnya keluar tampilan; minus merah
                # kini ke kolom penggantinya (Dev. Bulan Lalu bisa negatif).
                _dl = cols_np["Dev. Bulan Lalu"][i]
                if not (isinstance(_dl, float) and np.isnan(_dl)) \
                        and _dl < 0:
                    neg_cells.append((f"row_{i}", "Dev. Bulan Lalu"))
            # v3.9.18 — highlight latar lembut kolom Deviasi & SO_H
            # (permintaan user: "highlight kolom deviasi dan kolom SO H")
            # utk SEMUA baris; dikumpulkan utk tag cell (Tk 9 — terukur
            # probe: bg cell-tag menang atas bg evenrow/oddrow; fallback
            # Tk 8 tanpa tint kolom).
            if self._cell_tags:
                for hl_col in self.HIGHLIGHT_COLS:
                    hl_cells.append((f"row_{i}", hl_col))
            # v3.9.51 — kecocokan tag warna pada LABEL UTAMA teks CEK
            # (segmen analisa lalu→kini setelah ' · ' tak memengaruhi
            # warna — label anomali check tetap pewarna).
            cek_val = _cek_segments(cek_series.iloc[i])[0].strip()
            if cek_val == "Promix 04":           # v3.9.19 — kondisi ke-0
                tags.append("cek_promix")
            elif cek_val == "RI Balancing":      # v3.9.23 (poin 6) — ke-1
                tags.append("cek_ri_bal")
            elif cek_val == "Tanpa Sistem":      # v3.20.0 — ke-2
                tags.append("cek_tanpa_sistem")
            elif cek_val == "Kosong (AKTIF)":    # v3.13.0 — pecahan lama
                tags.append("cek_kosong")
            elif cek_val == "Non Aktif (Masih Stok)":    # v3.13.0 — idem
                tags.append("cek_nonaktif")
            elif cek_val == "Beda Tanggal":
                tags.append("cek_tanggal")
            elif cek_val == "Hitung Manual":
                tags.append("cek_manual")
            elif cek_val == "Hilang dari Pencatatan":   # v3.11.7
                tags.append("cek_hilang")
            elif cek_val == "Turun Drastis":
                tags.append("cek_drastis")
            elif cek_val == "Turun Drastis (SO Tidak Diinput)":  # v3.13.0
                tags.append("cek_drastis_norec")
            elif cek_val == "Naik Drastis":               # v3.11.7
                tags.append("cek_naik")
            elif cek_val == "Shift Deviasi":               # v3.18.1
                tags.append("cek_shift")
            elif cek_val == "ACR to BOM":
                tags.append("cek_acr")
            elif cek_val == "BOM 0":                     # v3.11.9
                tags.append("cek_bom0")
            # v3.11.30 — WARNA COM TINGGI/RENDAH (user: "kasih warna com
            # tinggi atau com rendah"): sel CEK baris ber-segmen COM
            # diwarnai via tag CELL (Tk 9 — menang atas tag baris utk sel
            # itu saja; baris lain tetap warna label utamanya). Fallback
            # Tk 8 (tanpa tag cell): tag BARIS hanya bila TANPA label
            # utama (label utama tetap prioritas pewarna baris).
            _cek_full30 = str(cek_series.iloc[i])
            if COM_TINGGI_LABEL in _cek_full30:
                if self._cell_tags:
                    com_tinggi_cells.append((f"row_{i}", "CEK"))
                elif not tags:
                    tags.append("cek_com_tinggi")
            elif COM_RENDAH_LABEL in _cek_full30:
                if self._cell_tags:
                    com_rendah_cells.append((f"row_{i}", "CEK"))
                elif not tags:
                    tags.append("cek_com_rendah")
            # v3.9.61 — tanpa tag band kelompok (sekat warna dihapus —
            # user: "hilangkan warna untuk sekat visual tiap grup nama
            # barang"); tag tersisa hanya pewarnaan afektif (minus/nol/
            # label CEK).
            # v3.23.19 — RESTORE RESTO KHUSUS DRIVEN-CONFIG: sel Resto
            # resto yang terpilih (self.resto_highlight — strip+upper,
            # match case-insensitive supaya drift whitespace/case data
            # tetap tertangkap; kontrak v3.11.40) diwarnai via tag CELL
            # (Tk 9 — bg amber menang atas zebra utk sel Resto itu
            # saja; fallback Tk 8: tag baris tak dipakai — penanda via
            # cell saja, konsisten com_*/hl_* cell). Era v3.23.17 FIX-1
            # (hapus highlight resto hardcode) ditutup oleh permintaan
            # user ini: highlight KINI pilihan user per-resto via config.
            if _resto_hl and resto.strip().upper() in _resto_hl:
                resto_khusus_cells.append((f"row_{i}", "Resto"))

            items.append(("", f"row_{i}", {"values": values,
                                            "tags": tuple(tags)}))

        status = (
            f"{n} dari {_total_tab_rows} baris {self.satuan_mode} · "
            f"Total |Deviasi| "
            f"{self._fmt_num(total_dev)} · CEK {cek_count} · "
            f"H={st['tanggal_h']}")
        # v3.9.45 — transparansi passthrough: seleksi default Deviasi
        # meng-include baris tanpa kategori master → SEBUT jumlahnya di
        # status (kelas 100383 terlihat, bukan lega; entry
        # '(Tanpa Kategori)' utk melihat khusus kelas itu).
        if st.get("kategori") and kategori_passthrough(st["kategori"]) \
                and "KATEGORI" in filtered.columns:
            _nblank = int(
                kategori_blank_mask(filtered["KATEGORI"]).sum())
            if _nblank:
                status += (f" · {_nblank} tanpa kategori master "
                           f"(pilih '{KATEGORI_BLANK_LABEL}')")
        # v3.9.53 — transparansi seleksi default GABUNGAN kini STRICT:
        # barang tanpa kategori (BASKOM dll.) TERSEMBUNYI → jumlahnya
        # dinyatakan (bukan lenyap senyap — kelas 100383 tetap bisa
        # dibuka lewat entry '(Tanpa Kategori)').
        if _nblank_hidden:
            status += (f" · {_nblank_hidden} baris tanpa kategori "
                       f"tersembunyi (lihat '{KATEGORI_BLANK_LABEL}')")
        # v3.9.55 — F2 DIAGNOSTIK NOMINAL KOSONG (user: "ada deviasi yang
        # tidak ada nominal nya coba cek"): baris ber-Deviasi ≠ 0 tapi
        # Nominal '-' diklasifikasikan penyebabnya — (a) barang TANPA harga
        # di 41.09 (tak ada di sheet / harga NaN) vs (b) satuan rekap tak
        # ter-konversi ke satuan 41.09 (harga ADA — beda satuan, label
        # bintang). Jujur di status footer (bukan '-' misterius).
        _diag_nom = self._diag_nominal_kosong(filtered)
        if _diag_nom:
            _n_miss, _n_noharga, _n_nosat = _diag_nom
            status += (f" · {_n_miss} tanpa nominal "
                       f"({_n_noharga} tanpa harga 41.09 · "
                       f"{_n_nosat} satuan tak terkonversi)")
        # v3.9.53 — asal angka Dev. Bulan Lalu JELIHAT di status: minggu
        # + bulan file deviasi yang dipakai (minggu MENYESUAIKAN H), atau
        # petunjuk memuat file bila belum ada (kolom '-' jujur).
        _lalu_lab = None
        try:
            _lalu_lab = pivot_df.attrs.get("dev_lalu_label")
        except (AttributeError, TypeError, ValueError):
            _lalu_lab = None
        if _lalu_lab:
            status += f" · Dev. Bulan Lalu: file {_lalu_lab}"
        elif "Dev. Bulan Lalu" in filtered.columns \
                and int(pd.isna(filtered["Dev. Bulan Lalu"]).sum()) > 0:
            status += (" · Dev. Bulan Lalu: — (muat via tombol 📂 kartu "
                       "DEV BULANAN tab ⚙️ Config)")
        # v3.13.0 — POTENSI PO jujur: detail IN kosong/tak lengkap →
        # segmen "Potensi PO belum dibuat" tak bisa diverifikasi —
        # dinyatakan EKSPLISIT di status (dulu lenyap senyap; user tak
        # bisa membedakan "bukan potensi" vs "fitur mati krn data").
        try:
            _po_verif = pivot_df.attrs.get("po_verifiable", True)
        except (AttributeError, TypeError, ValueError):
            _po_verif = True
        if not _po_verif:
            status += (" · Potensi PO: detail IN kosong — tak bisa "
                       "diverifikasi")
        return {"items": items, "kpi": (n, total_dev, cek_count),
                "status": status, "fp_map": fp_map, "row_snaps": row_snaps,
                "cek_map": cek_map,
                "cek_disp_map": cek_disp_map,
                "neg_cells": neg_cells, "zero_cells": zero_cells,
                "hl_cells": hl_cells,
                "com_tinggi_cells": com_tinggi_cells,
                "com_rendah_cells": com_rendah_cells,
                "resto_khusus_cells": resto_khusus_cells}

    def _diag_nominal_kosong(self, filtered) -> tuple[int, int, int] | None:
        """v3.9.55 — (n_tanpa_nominal, n_tanpa_harga, n_satuan_tak_konversi)
        utk baris Deviasi ≠ 0 ber-Nominal NaN; None bila tidak ada baris
        seperti itu. Klasifikasi per pasangan (barang, satuan) via
        lookup_harga_pair — label '-' = tanpa harga 41.09; bintang '*' =
        harga ada tapi satuan tak ter-konversi (beda satuan). Hitungan =
        jumlah BARIS (lookup di-dedup per pasangan unik)."""
        try:
            _dev = pd.to_numeric(filtered["Deviasi"], errors="coerce")
            _nom = pd.to_numeric(filtered["Nominal"], errors="coerce")
            _miss = filtered[_dev.notna() & (_dev != 0) & _nom.isna()]
            if _miss.empty:
                return None
            cls: dict = {}
            for _b, _s in zip(_miss["Nama Barang"].astype(str),
                              _miss["Satuan"].astype(str)):
                key = (_b, _s)
                if key in cls:
                    continue
                _h, _lab, _bint = lookup_harga_pair(
                    self.harga_map, self.konversi_map, _b, _s)
                cls[key] = ("nosat" if _bint else "noharga") \
                    if _h is None else "ok"
            n_noharga = sum(1 for _b, _s in
                            zip(_miss["Nama Barang"].astype(str),
                                _miss["Satuan"].astype(str))
                            if cls.get((_b, _s)) == "noharga")
            n_nosat = sum(1 for _b, _s in
                          zip(_miss["Nama Barang"].astype(str),
                              _miss["Satuan"].astype(str))
                          if cls.get((_b, _s)) == "nosat")
            if n_noharga == 0 and n_nosat == 0:
                return None
            return (len(_miss), n_noharga, n_nosat)
        except (KeyError, TypeError, ValueError):
            return None

    @staticmethod
    def _parse_num_id(s):
        """v3.9.6: parser sort format Indonesia: '1.234' = 1234,
        '(1.234)' = -1234, '-' = 0, '12,5' = 12.5, '26,97%' = 26.97.
        (Parser default widgets menganggap '1.234' = 1.234 dan '(5,00)%'
        = -500 — salah utk format Indonesia; identik fix komparasi v3.9.3.)
        v3.9.51: prefiks 'Rp ' (fmt_rp_cell — kolom Nominal) dibuang dulu
        ('Rp 1.825' → 1825, '(Rp 1.825)' → -1825)."""
        s = str(s).replace("%", "").replace("—", "").replace("Rp", "") \
            .strip()
        if s in ("-", ""):
            return 0.0
        neg = s.startswith("(") and s.endswith(")")
        if neg:
            s = s[1:-1]
        s = s.replace(".", "").replace(",", ".")
        try:
            v = float(s)
        except ValueError:
            return 0.0
        return -v if neg else v

    # v3.9.55 — SORT ANALISA CEK (tombol ▲ Kenaikan / ▼ Penurunan) --------
    _ANALISA_PCT_RE = re.compile(r"([+-])([\d.,]+)%")

    def _sort_analisa(self, mode: str):
        """v3.9.55 — sortir tabel oleh segmen ANALISA lalu→kini di teks
        CEK (user: "tombol buat sort kenaikan atau penurunan tertinggi
        berdasarkan kolom CEK yang compare dengan file deviasi bulan
        lalu").

        mode 'naik'  → 'Peningkatan Qty +p%' teratas (p% terbesar
        dulu; tanpa persen (|lalu|=0) dianggap +∞ — peningkatan tanpa
        dasar pembanding), lalu 'Berubah Arah', lalu sisanya.
        mode 'turun' → 'Penurunan Qty -p%' teratas (penurunan
        terdalam dulu; tanpa persen = -∞), lalu 'Berubah Arah', lalu
        sisanya. Urutan relatif baris sebanding dipertahankan (sort
        Python stabil). Sort ASCENDING dgn kunci majemuk (2-tier, ±pct)
        — tier 2 → grup pertama, pct dibalik tanda sesuai mode supaya
        SATU arah sort menghasilkan urutan benar utk KEDUA mode (dulu
        tuple (tier, pct) + reverse per mode membuat turun terbalik:
        baris TANPA label naik ke atas)."""
        parse = self._analisa_parse(mode)
        # v3.11.16 — kunci sort analisa = label CEK PER-BARIS RAW
        # (_cek_map) — segmen analisa lalu→kini adalah properti BARIS
        # (per resto). v3.11.27 — _cek_map ber-prefiks "Rank N · " —
        # parser analisa tetap bekerja (regex/pencarian label mencari
        # di mana pun dalam teks; prefiks rank tak memengaruhi tier/pct).
        _cmap_sa = self._cek_map

        def _vg_cek_row(iid, _c=_cmap_sa):
            return str(_c.get(str(iid), ""))
        self._sort_by("CEK", reverse=False, parse=parse,
                      value_get=_vg_cek_row)

    def _analisa_parse(self, mode: str):
        """Parser sort utk teks CEK → tuple kunci ASCENDING:
        (2 - tier, ±pct) — tier 2 = baris ber-label analisa arah mode,
        1 = 'Berubah Arah', 0 = lainnya; pct dibalik tanda utk mode
        'naik' (persen terbesar → kunci terkecil = teratas) dan
        dipertahankan bertanda utk 'turun' (penurunan terdalam =
        terkecil = teratas; tanpa persen → -∞). Tuple konsisten (tanpa
        mixed-type) di dlm sort_tree_by_column."""
        naik = mode == "naik"
        naik_txt = self.ANALISA_NAIK_TXT
        turun_txt = self.ANALISA_TURUN_TXT
        arah_txt = self.ANALISA_ARAH_TXT
        rex = self._ANALISA_PCT_RE

        def parse(s):
            t = str(s)
            label_hit = (naik_txt if naik else turun_txt)
            if label_hit in t:
                m = rex.search(t)
                if m:
                    pct = float(m.group(2)
                                .replace(".", "").replace(",", "."))
                    if m.group(1) == "-":
                        pct = -pct
                else:
                    # tanpa persen (|lalu|=0): kunci akhir -∞ di KEDUA mode
                    # (naik membalik tanda → sentinel inf; turun langsung).
                    pct = float("inf") if naik else float("-inf")
                # naik: persen terbesar dulu → balik tanda; turun:
                # penurunan terdalam (paling negatif) dulu → tanda asli.
                return (0, (-pct if naik else pct))
            if arah_txt in t:
                return (1, 0.0)
            return (2, 0.0)
        return parse

    # =========================================================================
    # HELPERS (identik versi lama)
    # =========================================================================
    @staticmethod
    def _fmt_num(val) -> str:
        # v3.11.10 — FIX (audit 3-c #22): pd.NA ≡ NaN → "" (guard
        # `isinstance(val, float)` meloloskan pd.NA → float(pd.NA)
        # TypeError → str '<NA>' tampil; probe p01 agent1b).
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
        # v3.16.0 — FIX (audit V3 U-15): nilai nyaris-nol NEGATIF
        # (mis. -0.04) jangan tampil artefak '(0,0)' — kurung menyirat-
        # kan nilai minus nyata padahal magnitudonya di bawah resolusi
        # tampil 1-desimal; clamp display-only (mirror L-1 _fmt_pct).
        if v == 0 or (v < 0 and abs(v) < 0.05):
            return "-"
        # FIX C-03: format angka gaya Indonesia — 1.234.567 / 1.234,5
        # (sebelumnya koma gaya Inggris: 1,234,567 / 1,234.5).
        if v == int(v):
            s = fmt_int_id(v)
        else:
            s = f"{v:,.1f}".replace(",", "\u00a0").replace(".", ",").replace("\u00a0", ".")
        if v < 0:
            return f"({s[1:]})"
        return s

    @staticmethod
    def _fmt_int(val) -> str:
        if val is None or (isinstance(val, float) and pd.isna(val)):
            return ""
        try:
            return str(int(val))
        except (TypeError, ValueError):
            return str(val)

    @staticmethod
    def _fmt_dev_lalu(val) -> str:
        """v3.9.53 — Dev. Bulan Lalu (FILE deviasi ⚖): NaN (tanpa file /
        pasangan tak ada di file) → '-'; 0 → '0' (ADA data bernilai nol
        — dibedakan dari tanpa data); lainnya NILAI ASLI bertanda format
        Indonesia (minus dalam kurung + merah per-cell — plus = surplus
        polos; absolut TIDAK dipakai di tampilan, hanya di hitungan
        analisa CEK)."""
        if val is None or (isinstance(val, float) and pd.isna(val)):
            return "-"
        try:
            v = float(val)
        except (TypeError, ValueError):
            return str(val)
        if v == 0:
            return "0"
        # v3.23.5 — AUDIT FIX 1-d#7 (deep audit): clamp nyaris-nol
        # negatif (mirror U-15 _fmt_num): -0.04 jangan tampil artefak
        # '(0,0)' — kurung menyiratkan minus nyata padahal di bawah
        # resolusi tampil 1-desimal (kolom Deviasi sebelah menampilkan
        # '-' utk nilai yang sama).
        if v < 0 and abs(v) < 0.05:
            return "0"
        if v == int(v):
            s = fmt_int_id(v)
        else:
            s = f"{v:,.1f}".replace(",", "\u00a0").replace(
                ".", ",").replace("\u00a0", ".")
        return f"({s[1:]})" if v < 0 else s

    @staticmethod
    def _fmt_pct(val) -> str:
        """v3.9.6: ratio (0.2697) → '26,97%' (kolom Dev to BOM%) — format
        identik komparasi/laporan (Indonesia, minus kurung, -0.0 → 0,00%)."""
        if val is None or (isinstance(val, float) and pd.isna(val)):
            return "—"
        try:
            val = float(val)
        except (TypeError, ValueError):
            return str(val)
        # L-1 FIX — nilai nyaris-nol: |persen| di bawah ambang tampil
        # 2-desimal (< 0,005) → 0.0 dulu — minus mungil (mis. deviasi
        # -0,0001 vs ACR besar → persen -0,0001) jangan tampil artefak
        # negatif-nol '(0,00)%'; nilai data TIDAK disentuh (display-only).
        if abs(val * 100.0) < 0.005:
            val = 0.0
        if val == 0:
            return "0,00%"
        s = f"{val * 100:,.2f}".replace(",", "\u00a0").replace(
            ".", ",").replace("\u00a0", ".")
        if val < 0:
            return f"({s[1:]})%"
        return f"{s}%"

