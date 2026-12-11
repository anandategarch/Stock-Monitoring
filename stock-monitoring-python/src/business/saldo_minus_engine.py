"""saldo_minus_engine.py — SaldoMinusEngineMixin: engine KOMPUTASI murni (v3.23.0 — DECOUPLING P1).

Ekstraksi VERBATIM dari ``SaldoMinusView`` (src/ui/saldo_minus_view.py) —
formula TIDAK ditulis ulang: potongan source dipindah apa adanya.
class Tk lama MEWARIS Mixin ini (definisi tunggal — tidak ada duplikasi),
UI PySide6 mengimpor Mixin langsung (berhenti impor class widget Tk).
Kontrak atribut duck-typed: instance Tk & Qt sama-sama menyediakan
atribut instance yang dirujuk method (terbukti jalan duck-typed sejak
v3.21.0; daftar lengkap di laporan ekstraksi tools/).
"""
from __future__ import annotations

__all__ = ["SaldoMinusEngineMixin"]
import pandas as pd

from ..pipeline.helpers import norm_nama_barang_key as _nbk_sm
from ..pipeline.helpers import norm_nama_resto_key as _nrk_sm
from .nominal_common import hitung_saldo_minus_pairs
from .po_keterangan import po_nomor_map_3243, po_status_map_3243
from .widgets_base import filter_disp_mask, fmt_int_id, zero_row_filter_message

# ==================== helper module-level (verbatim) ====================

# v3.11.40 — RESTO KHUSUS (mirror deviasi_view.RESTO_KHUSUS — user: "kasih
# warna khusus untuk beberapa Nama resto yang aku mapping ... MLGPAR dan
# BDGSEK"). Frozenset — mudah diperluas.
RESTO_KHUSUS = frozenset({"MLGPAR", "BDGSEK"})

# Kolom tampilan anak tab "Saldo Sistem Minus" (12 — user spec + ide A-K).
# Anchor: w=kiri (teks), e=kanan (angka), center= checkboxes.
MINUS_COLUMNS = [
    ("Resto", 130, "w"),
    ("Nama Barang", 180, "w"),
    ("Satuan", 50, "w"),
    ("Qty Mulai Minus", 100, "e"),
    ("Mulai Minus", 80, "e"),
    ("Durasi", 60, "e"),
    ("Min Qty", 80, "e"),
    ("Max Qty", 80, "e"),
    ("Tipe", 90, "w"),
    ("Nomor PO", 150, "w"),
    ("Status PO", 110, "w"),
    ("Keterangan", 240, "w"),
]

# Kolom numerik (sort numerik; minus merah per-cell).
MINUS_NUMERIC_COLS = (
    "Qty Mulai Minus", "Mulai Minus", "Durasi", "Min Qty", "Max Qty",
)

def _fmt_num(v) -> str:
    """Format angka gaya Indonesia: 1 desimal, separator ribuan '.',
    desimal ','. Negatif dalam kurung. 0 → '-'. NaN/None → '-'."""
    if v is None:
        return "-"
    try:
        if pd.isna(v):
            return "-"
    except (TypeError, ValueError):
        pass
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    if f == 0:
        return "-"
    # v3.23.5 — AUDIT FIX 1-g#6 (deep audit): clamp nyaris-nol negatif
    # (mirror U-15 deviasi_engine): -0.04 jangan tampil '(0,0)' —
    # kurung menyiratkan minus nyata padahal di bawah resolusi tampil
    # 1-desimal (konvensi fmt_pct_cell v3.9.64: nilai serupa POLOS).
    if f < 0 and abs(f) < 0.05:
        return "0,0"
    if f == int(f):
        s = fmt_int_id(int(f))
    else:
        s = (f"{f:,.1f}".replace(",", "\u00a0")
             .replace(".", ",").replace("\u00a0", "."))
    return f"({s[1:]})" if f < 0 else s

def _build_keterangan(row) -> str:
    """Narasi gabungan Keterangan: 'Mulai minus tgl 3 · durasi 3 hari ·
    Konsisten · PO: PO-001, PO-002 (Menunggu diproses, Diproses)'."""
    parts = [f"Mulai minus tgl {int(row.get('Tgl Mulai Minus', 0))}",
             f"durasi {int(row.get('Durasi', 0))} hari",
             str(row.get("Tipe", ""))]
    nomor = str(row.get("Nomor PO", "") or "").strip()
    status = str(row.get("Status PO", "") or "").strip()
    if nomor:
        po_part = f"PO: {nomor}"
        if status:
            po_part += f" ({status})"
        parts.append(po_part)
    elif status:
        parts.append(f"Status PO: {status}")
    return " · ".join(p for p in parts if p)



class SaldoMinusEngineMixin:
    """Engine saldo sistem minus (pasangan Eksternal/Campuran) — ekstraksi verbatim dari SaldoMinusView Tk."""

    def _compute(self, st: dict) -> dict:
        """Pure pandas: compute minus pairs + merge PO info + filter + sort.
        Cache per (data_id, h, mode) — recompute hanya bila berubah."""
        data = self.data
        if data is None or getattr(data, "empty", True):
            return {"items": [], "status": "Belum ada data.",
                    "kpi": "", "neg_cells": [],
                    "resto_khusus_cells": [],
                    "konsisten_cells": [], "fluktuatif_cells": []}
        h = st["tanggal_h"]
        mode_4217 = (st["saldo_sistem_mode"] == "4217")
        # cache check (identitas data + h + mode)
        # AUDIT FIX 4c-3 (id()-reuse): id(data) bisa DAUR ULANG — frame
        # lama di-free, frame BARU dialokasi di alamat sama → cache
        # minus_df BASI dianggap hit. Gerbang hit kini referensi KUAT
        # (`_minus_data_ref is data` — objek lama tak mungkin identik
        # dgn objek baru); id() tetap fast-path informatif saja.
        data_id = id(data)
        if (self._minus_df is not None
                and self._minus_data_id == data_id
                and getattr(self, "_minus_data_ref", None) is data
                and self._minus_h == h
                and self._minus_mode == st["saldo_sistem_mode"]):
            minus_df = self._minus_df
            stats = getattr(self, "_minus_stats", None) or {}
        else:
            # v3.11.45 — stats_out: transparansi KENAPA kosong (user:
            # "tab saldominus juga kosong dengan mode pivot atau mode
            # 42.17") — breakdown scan di status + log 1 baris.
            stats = {}
            minus_df = hitung_saldo_minus_pairs(
                data, h, self.saldo_sistem_map, mode_4217=mode_4217,
                stats_out=stats)
            # log 1 baris (stdout app di-redirect → tab 🚀 Proses)
            _mode_lbl = "42.17" if mode_4217 else "pivot"
            print(f"[SALDO MINUS] mode={_mode_lbl} · H={h} · "
                  f"{stats.get('saldo_rows', 0):,} baris saldo · "
                  f"{stats.get('saldo_pairs', 0):,} pasangan ber-saldo · "
                  f"{stats.get('minus_pairs', 0):,} pernah minus · "
                  f"{stats.get('excluded_src', 0):,} dibuang sumber "
                  f"(Internal) · {stats.get('shown', 0):,} tampil")
            self._minus_stats = stats
            # merge PO info (3243)
            # v3.13.1 — FIX DEEP AUDIT (repro /home/z/audit/repro3):
            # peta po_nomor_map_3243/po_status_map_3243 ber-kunci KANONIK
            # (norm_nama_barang_key × norm_nama_resto_key — resto
            # "1041.BDGUKU" → "BDGUKU"-style segmen setelah titik), tapi
            # lookup lama memakai pasangan RAW minus_df (rep ejaan
            # append1 — bisa ber-titik / mixed-case) → SELALU MISS utk
            # pasangan drifted → kolom Nomor PO / Status PO kosong senyap
            # (kelas bug v3.11.59 yang tersisa di jalur ini — sisi peta
            # sudah kanonik sejak itu, sisi konsumen belum). Lookup kini
            # menormalkan kedua sisi (norm idempoten utk nilai yang sudah
            # kanonik).
            if not minus_df.empty and self.rincian_po_df is not None:
                _nomor_m = po_nomor_map_3243(self.rincian_po_df)
                _status_m = po_status_map_3243(self.rincian_po_df)
                _br_sm = (minus_df["Nama Barang"].astype(str)
                          .map(_nbk_sm))
                _rr_sm = (minus_df["NAMA RESTO"].astype(str)
                          .map(_nrk_sm))
                minus_df = minus_df.assign(
                    **{"Nomor PO": [
                        _nomor_m.get((b, r), "")
                        for b, r in zip(_br_sm, _rr_sm)],
                       "Status PO": [
                        _status_m.get((b, r), "")
                        for b, r in zip(_br_sm, _rr_sm)]})
            elif not minus_df.empty:
                minus_df = minus_df.assign(
                    **{"Nomor PO": "", "Status PO": ""})
            self._minus_df = minus_df
            self._minus_data_id = data_id
            # AUDIT FIX 4c-3: simpan referensi KUAT — gerbang hit cache
            # (pola SharedPivotCache._entry data_ref; view yang
            # meng-invalidate cukup set _minus_df = None).
            self._minus_data_ref = data
            self._minus_h = h
            self._minus_mode = st["saldo_sistem_mode"]

        if minus_df is None or minus_df.empty:
            # v3.11.45 — pesan KOSONG yang JUJUR (pola v3.9.46): bilang
            # KENAPA kosong dari stats breakdown — bukan generik 'Tidak
            # ada pasangan minus.' (user tak bisa membedakan bug vs data).
            _sp = int(stats.get("saldo_pairs", 0) or 0)
            _mp = int(stats.get("minus_pairs", 0) or 0)
            _ex = int(stats.get("excluded_src", 0) or 0)
            _mode_lbl45 = "42.17" if mode_4217 else "pivot"
            if _sp == 0:
                _why = (f"0 pasangan ber-saldo (2.SALDO AKHIR) di 1..{h} — "
                        "data kosong atau pipeline belum dijalankan")
            elif _mp == 0:
                _why = (f"{_sp:,} pasangan ber-saldo dipindai 1..{h} — "
                        f"TIDAK ADA yang pernah minus (mode {_mode_lbl45})")
            elif _ex and _mp == _ex:
                _why = (f"{_mp:,} pasangan minus ditemukan tapi SEMUA "
                        f"ber-sumber Internal — filter tab ini hanya "
                        "Eksternal/Campuran (permintaan awal fitur)")
            else:
                _why = (f"{_mp:,} pasangan minus · {_ex:,} dibuang sumber "
                        f"· 0 lolos (mode {_mode_lbl45})")
            return {"items": [],
                    "status": f"Tidak ada pasangan minus — {_why}.",
                    "kpi": "Total pasangan minus: 0 · Total qty minus: - · "
                           "Resto minus terbanyak: -",
                    "neg_cells": [], "resto_khusus_cells": [],
                    "konsisten_cells": [], "fluktuatif_cells": []}

        # filter ⧩ (kecocokan nilai TERFORMAT — pola nominal_resto)
        # v3.11.48 — FIX audit #6+#10: filter loop pakai _col_to_df utk
        # resolve display col → df col (sebelumnya "Mulai Minus" display
        # tidak match "Tgl Mulai Minus" df → filter silent skip; "Resto"
        # display tidak match "NAMA RESTO" df → popup empty).
        filtered = minus_df
        for col, sel in st["col_sel"].items():
            df_col = self._col_to_df(col)
            if not df_col:
                # non-numeric display cols (Resto/Keterangan/Nama Barang/
                # Satuan/Tipe/Nomor PO/Status PO) — map manual khusus.
                df_col = ("NAMA RESTO" if col == "Resto"
                          else col if col in filtered.columns else None)
            if not df_col or df_col not in filtered.columns or not sel:
                continue
            fmt = self._format_col_series(col, filtered[df_col])
            # v3.12.1 — FIX filter tidak berfungsi (anak tab Saldo Minus):
            # seleksi popup ber-LABEL tampilan ('␣'/'(Kosong)') — cocokkan
            # nilai mentah ATAU label (pola nominal_resto v3.12.1).
            filtered = filtered[filter_disp_mask(fmt, sel)]
        if filtered.empty:
            _hint = zero_row_filter_message(st["col_sel"])
            return {"items": [],
                    "status": _hint or "Tidak ada baris setelah filter.",
                    "kpi": "Total pasangan minus: 0 (terfilter) · "
                           "Total qty minus: - · Resto minus terbanyak: -",
                    "neg_cells": [], "resto_khusus_cells": [],
                    "konsisten_cells": [], "fluktuatif_cells": []}

        filtered = filtered.reset_index(drop=True)
        n = len(filtered)
        col_ids = [c[0] for c in MINUS_COLUMNS]
        items = []
        neg_cells = []
        resto_khusus_cells = []
        konsisten_cells = []
        fluktuatif_cells = []
        # v3.11.47 — Fitur 1: zebra PER-GROUP Nama Barang (bukan per index).
        # Warna berganti SAAT nilai Nama Barang berubah → efek "blok" per
        # barang; semua baris dgn barang sama → warna sama → mata gampang
        # kelompokin. Sort default hitung_saldo_minus_pairs: Nama Barang
        # ASC → |qty| DESC (baris barang sama berdekatan).
        prev_barang_grp = None
        group_parity = 0   # 0 = evenrow, 1 = oddrow; grup pertama = 0
        for i in range(n):
            row = filtered.iloc[i]
            values = []
            for col_id in col_ids:
                if col_id == "Keterangan":
                    values.append(_build_keterangan(row))
                elif col_id == "Resto":
                    values.append(str(row.get("NAMA RESTO", "")))
                elif col_id == "Nama Barang":
                    values.append(str(row.get("Nama Barang", "")))
                elif col_id == "Satuan":
                    sat = str(row.get("Satuan", "") or "")
                    values.append(sat if sat and sat != "-" else "-")
                elif col_id == "Tipe":
                    values.append(str(row.get("Tipe", "")))
                elif col_id == "Nomor PO":
                    values.append(str(row.get("Nomor PO", "") or "") or "-")
                elif col_id == "Status PO":
                    values.append(str(row.get("Status PO", "") or "") or "-")
                elif col_id in MINUS_NUMERIC_COLS:
                    # v3.16.0 — FIX (audit V3 U-7): buang baris no-op
                    # (replace dengan dirinya sendiri, langsung ditimpa
                    # _col_to_df di bawah) — code smell audit.
                    # map nama kolom tampilan → nama df
                    df_col = self._col_to_df(col_id)
                    v = row.get(df_col, 0) if df_col else 0
                    values.append(_fmt_num(v))
                    try:
                        fv = float(v)
                        if fv < 0:
                            neg_cells.append((f"row_{i}", col_id))
                    except (TypeError, ValueError):
                        pass
                else:
                    values.append(str(row.get(col_id, "") or ""))
            # zebra per-group Nama Barang
            barang_i = str(row.get("Nama Barang", ""))
            if prev_barang_grp is None:
                pass  # grup pertama, biarkan parity 0 (evenrow)
            elif barang_i != prev_barang_grp:
                group_parity ^= 1   # toggle 0↔1
            prev_barang_grp = barang_i
            tags = ["evenrow" if group_parity == 0 else "oddrow"]
            resto = str(row.get("NAMA RESTO", "")).strip().upper()
            if resto in RESTO_KHUSUS:
                resto_khusus_cells.append((f"row_{i}", "Resto"))
            tipe = str(row.get("Tipe", ""))
            if tipe == "Konsisten":
                konsisten_cells.append(f"row_{i}")
                tags.append("konsisten_row")
            elif tipe == "Fluktuatif":
                fluktuatif_cells.append(f"row_{i}")
                tags.append("fluktuatif_row")
            items.append(("", f"row_{i}",
                         {"values": values, "tags": tuple(tags)}))

        # KPI
        total_qty = float(filtered["Qty Mulai Minus"].abs().sum())
        resto_counts = (filtered["NAMA RESTO"].astype(str)
                        .value_counts())
        if not resto_counts.empty:
            top_resto = str(resto_counts.index[0])
            top_n = int(resto_counts.iloc[0])
            resto_kpi = f"{top_resto} ({top_n})"
        else:
            resto_kpi = "-"
        kpi = (f"Total pasangan minus: {fmt_int_id(n)} · "
               f"Total |qty mulai minus|: {fmt_int_id(int(total_qty))} · "
               f"Resto minus terbanyak: {resto_kpi}")
        # mode + H di status (v3.11.45 — + jumlah dibuang sumber bila ada:
        # transparansi pasangan Internal minus yang tak tampil by-design)
        mode_label = "42.17 (folder)" if mode_4217 else "Pivot (running-stock)"
        _ex45 = int(stats.get("excluded_src", 0) or 0)
        _ex_txt = (f" · {_ex45:,} lain dibuang (Internal)" if _ex45 else "")
        status = (f"{n} pasangan minus · H={h} · mode: {mode_label} · "
                  f"scan 1..{h} · hanya Eksternal/Campuran{_ex_txt}")
        return {"items": items, "status": status, "kpi": kpi,
                "neg_cells": neg_cells,
                "resto_khusus_cells": resto_khusus_cells,
                "konsisten_cells": konsisten_cells,
                "fluktuatif_cells": fluktuatif_cells}

    @staticmethod
    def _col_to_df(col_id: str) -> str:
        """Map nama kolom tampilan → nama kolom DataFrame hitung_saldo_minus_pairs."""
        m = {"Qty Mulai Minus": "Qty Mulai Minus",
             "Mulai Minus": "Tgl Mulai Minus",
             "Durasi": "Durasi",
             "Min Qty": "Min Qty",
             "Max Qty": "Max Qty",
             # v3.11.48 — FIX audit #10: + Resto mapping (display "Resto" →
             # df "NAMA RESTO") supaya filter ⧩ popup tidak empty.
             "Resto": "NAMA RESTO"}
        return m.get(col_id, "")

    def _format_col_series(self, col: str, series: pd.Series) -> pd.Series:
        """Format nilai kolom utk filter ⧩ (identik dgn tampilan)."""
        if col == "Keterangan":
            # gabungan narasi — tidak ada di df asli (built per-row)
            # utk filter, pakai Tipe + Nomor PO sebagai proxy
            return series.astype(str)
        if col in MINUS_NUMERIC_COLS:
            return series.map(_fmt_num)
        return series.astype(str)

