"""rincian_po_engine.py — RincianPoEngineMixin: engine KOMPUTASI murni (v3.23.0 — DECOUPLING P1).

Ekstraksi VERBATIM dari ``RincianPoView`` (src/ui/rincian_po_view.py) —
formula TIDAK ditulis ulang: potongan source dipindah apa adanya.
class Tk lama MEWARIS Mixin ini (definisi tunggal — tidak ada duplikasi),
UI PySide6 mengimpor Mixin langsung (berhenti impor class widget Tk).
Kontrak atribut duck-typed: instance Tk & Qt sama-sama menyediakan
atribut instance yang dirujuk method (terbukti jalan duck-typed sejak
v3.21.0; daftar lengkap di laporan ekstraksi tools/).
"""
from __future__ import annotations

__all__ = ["RincianPoEngineMixin"]
import pandas as pd

from .widgets_base import filter_disp_mask, fmt_int_id, zero_row_filter_message

# ==================== helper module-level (verbatim) ====================

# Kolom tabel v3.9.37 (6 kolom nilai — Keterangan PO & Tgl/Jam
# Pembuatan DIHAPUS sebagai kolom: keterangan merge-vertikal ke kolom
# Pemasok [↳ di baris anak, pola Status Pesanan v3.9.35], tgl/jam
# merge-vertikal ke kolom Nomor # #0 [↳ anak pertama]).
PO_COLUMNS = [
    "Tanggal", "Nama Resto", "Pemasok",
    "Nama Barang", "Satuan", "Kuantitas",
]

# Pemetaan nama kolom tampilan → kolom DataFrame sumber
# v3.9.19: "Nama Resto" bersumber kolom Cabang PO (kode resto = bagian
# setelah titik terakhir, mis. "1370.MLGPAR" → "MLGPAR").
# v3.9.35: "Status Pesanan" tidak lagi kolom tampilan (merge ke bawah
# Pemasok) — sumbernya tetap dibaca utk nilai ↳ + combo filter.
# v3.9.37: "Keterangan PO" & "Tgl/Jam Pembuatan" juga bukan kolom
# tampilan lagi (merge ↳ ke Pemasok / Nomor #) — sumber tetap dibaca
# utk nilai anotasi ↳.
COL_SRC = {
    "Nama Resto": "Cabang PO",
}

# v3.9.35 — nama bulan Indonesia utk format tanggal panjang
# ("01 Oktober 2026" — permintaan user).
_BULAN_ID = ("Januari", "Februari", "Maret", "April", "Mei", "Juni",
             "Juli", "Agustus", "September", "Oktober", "November",
             "Desember")

def _resto_name(val) -> str:
    """v3.9.19 — Cabang PO → nama resto: bagian setelah titik TERAKHIR
    ("1370.MLGPAR" → "MLGPAR"; tanpa titik → nilai apa adanya).
    v3.9.30 — logika diangkat ke pipeline helpers.resto_from_cabang_po
    (dipakai juga fn_audit PO Menunggu); wrapper ini tetap ada (app.py
    + test meng-import nama ini)."""
    from src.pipeline.helpers import resto_from_cabang_po
    return resto_from_cabang_po(val)



class RincianPoEngineMixin:
    """Engine rincian PO (prepare rows · format tanggal/angka · peta nama resto) — ekstraksi verbatim dari RincianPoView Tk."""

    def _format_col_series(self, col: str, series):
        """Format kolom → string tampilan (identik render tabel)."""
        if col == "Tanggal":
            return series.map(self._fmt_date)
        if col == "Kuantitas":
            return series.map(self._fmt_num)
        if col == "Nama Resto":   # v3.9.19 — Cabang PO → kode resto
            return series.map(_resto_name)
        if col == "#0":
            # v3.11.59 — FIX (task 3-e bug 4): Nomor # NA → label
            # "(Tanpa Nomor)" (paritas baris induk _prepare_rows + daftar
            # nilai popup filter ⧩ #0). Dulu astype(str) → "nan" — tak
            # pernah ada di seleksi filter ("nan" di-exclude _col_values)
            # → mengaktifkan filter ⧩ Nomor # membuang baris tanpa nomor
            # SENYAP meski user mencentang SEMUA nilai.
            return series.map(
                lambda v: "(Tanpa Nomor)" if pd.isna(v) else str(v))
        return series.astype(str)

    def _prepare_rows(self, st: dict) -> dict:
        """Pure pandas: filter + group → items tree (thread-safe).

        v3.9 LAYOUT RINGKAS:
        - PARENT (teal, "po_header"): Nomor # + SEMUA info PO sekali
          (Tanggal, Pemasok, Status, Keterangan PO, Tgl/Jam Pembuatan
          [kolom tersembunyi default]) + ringkasan "N item" + total qty.
        - ANAK (putih, zebra): HANYA item — Nama Barang, Satuan, Kuantitas.
        """
        df = self.data
        # v3.9.72 — FIX 5 (audit UX 2-b): total ITEM pra filter
        # CABANG/STATUS/⧩ — utk status "... · N dari M item" (parity
        # pivot "terfilter X/Y").
        _total_items = len(df)
        for col, val in [("Cabang PO", st["cabang"]),
                         ("Status Pesanan Pembelian", st["status_pesanan"])]:
            if val and val != "(All)" and col in df.columns:
                df = df[df[col].astype(str) == val]

        # v3.5: filter header ⧩ — kecocokan nilai TERFORMAT (semua kolom;
        # v3.9: mapping nama kolom tampilan → kolom df sumber)
        # v3.12.1 — FIX filter: seleksi popup ber-LABEL tampilan ('␣' /
        # '(Kosong)') — cocokkan mentah ATAU label (pola v3.11.10 clone).
        for col, sel in st["col_sel"].items():
            src_col = "Nomor #" if col == "#0" else COL_SRC.get(col, col)
            if src_col in df.columns:
                fmt = self._format_col_series(col, df[src_col])
                df = df[filter_disp_mask(fmt, sel)]

        if df.empty:
            # v3.9.68 — TRI-STATE (audit eksternal T1): pesan jujur bila
            # penyebabnya seleksi ⧩ KOSONG (filter aktif → 0 baris).
            return {"items": [], "kpi": (0, 0, 0),
                    "status": (zero_row_filter_message(st["col_sel"])
                               or "Tidak ada data setelah filter.")}

        if "Nomor #" not in df.columns:
            return {"items": [], "kpi": (0, 0, 0),
                    "status": "Kolom 'Nomor #' tidak ditemukan."}

        sort_cols = [c for c in ["Nomor #", "Tanggal"] if c in df.columns]
        df_sorted = df.sort_values(sort_cols) if sort_cols else df

        total_qty = 0
        po_count = 0
        item_count = 0
        items = []

        def _first_str(series) -> str:
            """Nilai non-kosong pertama dari series (info level-PO)."""
            s = series.dropna().astype(str).str.strip()
            s = s[s != ""]
            return s.iloc[0] if len(s) else ""

        def _first_fmt(series, fmt) -> str:
            """v3.9.33 — AUDIT FIX (48-e FIX 13): nilai TERFORMAT non-kosong
            PERTAMA dari series (pola _first_str, utk kolom datetime) —
            'Tgl/Jam Pembuatan' dulu memakai .iloc[0]: baris PERTAMA
            NaT/kosong menampilkan kolom kosong padahal baris lain di PO
            yang sama punya nilai."""
            s = series.map(fmt).astype(str).str.strip()
            s = s[s != ""]
            return s.iloc[0] if len(s) else ""

        def _fmt_qty(v) -> str:
            """Kuantitas: bulat tanpa desimal, pecahan 1 desimal (v3.9).
            FIX C-03 (audit 2-c): format INDONESIA — dulu EN "1,234.5"
            (koma = ribuan) tidak konsisten dgn 6 view lain."""
            try:
                f = float(v)
            except (TypeError, ValueError):
                return str(v)
            if f == int(f):
                return fmt_int_id(f)
            return f"{f:,.1f}".replace(",", "X").replace(".", ",") \
                .replace("X", ".")

        # nilai per kolom PO: konsisten dalam satu PO → ambil nilai pertama
        # v3.11.59 — FIX (task 3-e bug 4): dropna=False — baris PO TANPA
        # Nomor # (sel kosong file 32.43 → None via safe_to_str) dulu
        # HILANG SENYAP dari tabel & grand total (default groupby
        # dropna=True; terbukti: 4 baris → tampil "2 PO · 3 dari 4 item",
        # baris TELUR lenyap, hitungan "dari N" jadi membingungkan).
        # Kini tetap tampil sebagai grup "(Tanpa Nomor)" dan ikut
        # terhitung di po_count/item_count/total_qty.
        # v3.14.1 — FIX S-17 (audit): groupby(dropna=False) melebur SEMUA
        # baris tanpa nomor jadi SATU grup — beberapa PO berbeda tampil
        # seolah SATU PO (tanggal/pemasok/status dari baris pertama +
        # "N item · Total qty" GABUNGAN menyesatkan audit). Kini tiap
        # baris tanpa nomor = grup SENDIRI ber-label "(Tanpa Nomor) #1",
        # "#2", … (urut kemunculan); PO ber-nomor tetap satu grup utuh
        # per nomor (perilaku lama). Kunci sentinel unik per baris —
        # nilai "Nomor #" asli tak tersentuh.
        _grp = df_sorted["Nomor #"].copy()
        _label_tanpa: dict = {}
        _blank = (_grp.isna()
                  | (_grp.astype(str).str.strip() == ""))
        for _i in _grp.index[_blank]:
            _n = len(_label_tanpa) + 1
            _sent = f"__TANPA_NOMOR__{_n}"
            _grp.loc[_i] = _sent
            _label_tanpa[_sent] = f"(Tanpa Nomor) #{_n}"
        for nomor, group in df_sorted.groupby(_grp, sort=False,
                                              dropna=False):
            # v3.11.59 — label tampilan utk grup tanpa nomor (str(nan)
            # = "nan" tak informatif). Kolom baris induk LAIN aman: Tanggal
            # NaT-safe (_fmt_date), Kuantitas sum() tak pernah NaN, dan
            # _fmt_num/_fmt_qty sudah NA-safe.
            # v3.14.1 — FIX S-17: grup sentinel → label "(Tanpa Nomor) #N"
            # (peta di atas); nomor asli str() apa adanya.
            nomor_txt = (_label_tanpa.get(nomor)
                         or ("(Tanpa Nomor)" if pd.isna(nomor)
                             else str(nomor)))
            po_count += 1
            n_items = len(group)
            po_qty = (group["Kuantitas"].sum()
                      if "Kuantitas" in group.columns else 0)
            total_qty += po_qty
            parent_iid = f"po_{po_count}"
            # v3.9.35 — STATUS PESANAN utk anotasi ↳ di kolom Pemasok
            # (baris anak PERTAMA — merge vertical; kolom tersendiri
            # DIHAPUS permintaan user).
            status_po = (_first_str(group["Status Pesanan Pembelian"])
                         if "Status Pesanan Pembelian" in group.columns
                         else "")
            # v3.9.37 — KETERANGAN PO utk anotasi ↳ di kolom Pemasok
            # (pola SAMA dgn status: merge vertical; kolom tersendiri
            # DIHAPUS — "Keterangan PO merger Vertical dengan Pemasok
            # sama seperti Status Pesanan Juga").
            ket_po = (_first_str(group["Keterangan PO"])
                      if "Keterangan PO" in group.columns else "")
            # v3.9.37 — TGL/JAM PEMBUATAN utk anotasi ↳ di kolom NOMOR #
            # ("Tanggal Jam pembuatan Merger vertical dengan Nomor #";
            # nilai TERFORMAT non-kosong pertama — FIX 48-e 13).
            tgljam_po = (_first_fmt(group["Tgl/Jam Pembuatan"],
                                    self._fmt_datetime)
                         if "Tgl/Jam Pembuatan" in group.columns else "")
            # anotasi ↳ kolom Pemasok — urutan: STATUS dulu, lalu
            # KETERANGAN (status duluan pola v3.9.35, keterangan menyusul
            # di baris anak berikutnya — nilai berjalan vertikal per PO).
            pemasok_notes = [f"↳ {status_po}"] if status_po else []
            if ket_po:
                pemasok_notes.append(f"↳ {ket_po}")
            # BARIS INDUK = info PO lengkap + ringkasan (v3.9)
            # v3.9.19: NAMA RESTO (dari Cabang PO — level-PO; anak baris
            # tetap hanya item, konsisten layout ringkas v3.9)
            # v3.9.37: Keterangan PO & Tgl/Jam Pembuatan TIDAK lagi kolom
            # tampilan (lihat anotasi anak di bawah).
            items.append(("", parent_iid,
                          {"text": nomor_txt,
                           "values": [
                               self._fmt_date(group["Tanggal"].iloc[0])
                               if "Tanggal" in group.columns else "",
                               _resto_name(_first_str(group["Cabang PO"]))
                               if "Cabang PO" in group.columns else "",
                               _first_str(group["Pemasok"])
                               if "Pemasok" in group.columns else "",
                               f"▸ {n_items} item",
                               "",
                               f"Total: {_fmt_qty(po_qty)}",
                           ],
                           "tags": ("po_header",), "open": True}))

            # BARIS ANAK = hanya item barang (v3.9 — tanpa mengulang info
            # PO). v3.9.35: anak PERTAMA membawa STATUS PO (↳ …) di kolom
            # PEMASOK — merge-vertical ala kolom Nama Barang; anak
            # berikutnya kosong (nilai status sekali per grup PO).
            # v3.9.37: (a) anak PERTAMA juga membawa TGL/JAM PEMBUATAN
            # (↳ …) di kolom NOMOR # #0 — merge vertical dengan Nomor #;
            # (b) anotasi Pemasok bisa LEBIH DARI SATU (status lalu
            # keterangan) — anotasi ke-i di baris anak ke-i; PO dgn anak
            # lebih sedikit dari anotasi → sisa anotasi digabung ke sel
            # anak TERAKHIR dipisah " · " (nilai tetap sekali per PO).
            last_i = n_items - 1
            for i, (_idx, row) in enumerate(group.iterrows()):
                tag = "evenrow" if i % 2 == 0 else "oddrow"
                item_count += 1
                # anotasi Pemasok utk baris anak ini
                if i < len(pemasok_notes):
                    note = pemasok_notes[i]
                else:
                    note = ""
                if i == last_i and len(pemasok_notes) > n_items:
                    # PO dgn anak lebih sedikit dari anotasi (mis. 1 anak
                    # ber-status+keterangan): sisa anotasi digabung ke sel
                    # anak TERAKHIR — nilai tetap sekali per PO.
                    extra = " · ".join(pemasok_notes[n_items:])
                    note = f"{note} · {extra}" if note else extra
                items.append((
                    parent_iid, f"{parent_iid}_{item_count}",
                    {"text": f"↳ {tgljam_po}"
                              if (i == 0 and tgljam_po) else "",
                     "values": [
                         "", "",
                         note,
                         str(row.get("Nama Barang", "")),
                         str(row.get("Satuan", "")),
                         self._fmt_num(row.get("Kuantitas")),
                     ],
                     "tags": (tag,), "open": False}))

        # 6 kolom nilai (grand total: N PO di kolom Nama Barang, total qty
        # sejajar kolom Kuantitas)
        items.append(("", "grand_total",
                      {"text": "GRAND TOTAL",
                       "values": ["", "", "",
                                   f"{po_count} PO", "",
                                   _fmt_qty(total_qty)],
                       "tags": ("grand_total",), "open": False}))

        status = (f"{po_count} PO · {item_count} dari {_total_items} item · "
                  f"Total Kuantitas: {_fmt_qty(total_qty)}")
        return {"items": items, "kpi": (po_count, item_count, total_qty),
                "status": status}

    # =========================================================================
    # HELPERS (identik versi lama)
    # =========================================================================
    @staticmethod
    def _fmt_num(val) -> str:
        """FIX C-03 (audit 2-c): format angka INDONESIA (1.234,5 · negatif
        kurung · 0 = '-') — dulu gaya EN "1,234.5"; nilai yang sama kini
        tampil konsisten dgn tabel sumber drill-down-nya."""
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
        if v == 0:
            return "-"
        if v == int(v):
            s = fmt_int_id(v)
        else:
            s = f"{v:,.1f}".replace(",", "X").replace(".", ",") \
                .replace("X", ".")
        if v < 0:
            return f"({s[1:]})"
        return s

    @staticmethod
    def _fmt_date(val) -> str:
        # v3.9.35 — FORMAT PANJANG Indonesia "01 Oktober 2026" (user:
        # "Format tanggal pakai 01 Oktober 2026 aja format panjang") —
        # nama bulan Indonesia manual (strftime %B = locale C → English).
        # FIX 35-c1 (RISK C6): NaT-safe tetap — NaT.strftime RAISES
        # ValueError di pandas 2.2.3 (to_datetime(errors="coerce") bisa
        # menghasilkan NaT) → satu baris NaT tidak mematikan tab.
        if val is None or (isinstance(val, float) and pd.isna(val)):
            return ""
        try:
            if pd.isna(val):
                return ""
        except (TypeError, ValueError):
            pass
        d = val if hasattr(val, "strftime") else None
        if d is None:
            try:
                d = pd.to_datetime(val)
            except Exception:
                return str(val)
        try:
            return f"{d.day:02d} {_BULAN_ID[d.month - 1]} {d.year}"
        except (AttributeError, IndexError, TypeError, ValueError):
            return str(val)

    @staticmethod
    def _fmt_datetime(val) -> str:
        # v3.9.35 — format panjang + jam menit: "01 Oktober 2026 14:23"
        # (detik dibuang — kolom tersembunyi default, hemat lebar).
        # FIX 35-c1 (RISK C6): NaT-safe (lihat _fmt_date).
        if val is None or (isinstance(val, float) and pd.isna(val)):
            return ""
        try:
            if pd.isna(val):
                return ""
        except (TypeError, ValueError):
            pass
        d = val if hasattr(val, "strftime") else None
        if d is None:
            try:
                d = pd.to_datetime(val)
            except Exception:
                return str(val)
        try:
            return (f"{d.day:02d} {_BULAN_ID[d.month - 1]} {d.year} "
                    f"{d.hour:02d}:{d.minute:02d}")
        except (AttributeError, IndexError, TypeError, ValueError):
            return str(val)

