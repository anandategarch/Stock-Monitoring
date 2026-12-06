"""followup_engine.py — FollowUpEngineMixin: engine KOMPUTASI murni (v3.23.0 — DECOUPLING P1).

Ekstraksi VERBATIM dari ``FollowUpView`` (src/ui/followup_view.py) —
formula TIDAK ditulis ulang: potongan source dipindah apa adanya.
class Tk lama MEWARIS Mixin ini (definisi tunggal — tidak ada duplikasi),
UI PySide6 mengimpor Mixin langsung (berhenti impor class widget Tk).
Kontrak atribut duck-typed: instance Tk & Qt sama-sama menyediakan
atribut instance yang dirujuk method (terbukti jalan duck-typed sejak
v3.21.0; daftar lengkap di laporan ekstraksi tools/).
"""
from __future__ import annotations

__all__ = ["FollowUpEngineMixin"]
import pandas as pd

from .followup import CHECK_ON, _cek_display_text, fu_nominal_value
from .nominal_common import fmt_rp_cell
from .widgets_base import fmt_int_id

# ==================== helper module-level (verbatim) ====================

# kolom tabel Follow Up — FORMAT FILE SAMPLE (v3.9.6):
# ✓ · Resto · Nama Barang · [SO tgl H-2..H+2 — id "T-2".."T+2", heading
# dinamis angka tanggal] · Sistem · Deviasi · Nominal · Loss Surplus to
# BOM · Keterangan · SO · DEVIASI · Selisih · Selisih Deviasi · Cek FU ·
# PIC · Status TL · Ditambahkan (kolom kerja FU dari resolved store;
# Asal & tracking app tetap dibawa di bagian akhir).
# v3.23.14 — kolom Nominal (user: "pada tab follow up bisa gak
# ditambahkan nominal juga") TEPAT KANAN Deviasi (parity posisi kolom
# Nominal tab 📦/🧩 Deviasi GR/PCS — nominal = Harga 41.09 × deviasi
# snapshot, format Rp fmt_rp_cell).
COLUMNS = [
    ("✓", 34, "center"),
    ("Resto", 90, "w"),
    ("Nama Barang", 220, "w"),
    ("T-2", 64, "e"),
    ("T-1", 64, "e"),
    ("T", 64, "e"),
    ("T+1", 64, "e"),
    ("T+2", 64, "e"),
    ("Sistem", 80, "e"),
    ("Deviasi", 80, "e"),
    ("Nominal", 110, "e"),
    ("Loss Surplus to BOM", 105, "e"),
    ("Keterangan", 140, "w"),
    ("SO", 80, "e"),
    ("DEVIASI", 80, "e"),
    ("Selisih", 70, "e"),
    ("Selisih Deviasi", 90, "e"),
    ("Cek FU", 70, "center"),
    ("Asal", 100, "w"),
    ("Status TL", 90, "w"),
    ("PIC", 110, "w"),
    ("Ditambahkan", 120, "w"),
]



class FollowUpEngineMixin:
    """Engine baris follow-up (snapshot → baris tabel · format angka/persen) — ekstraksi verbatim dari FollowUpView Tk."""

    @staticmethod
    def _fu_isblank(v) -> bool:
        """v3.11.10 — FIX (audit 3-c #22): cek nilai kosong/NA TANPA raise.
        `v in ("", None)` / `v not in ("", None)` melempar TypeError utk
        pd.NA (bool pd.NA ambigu) — dipakai _fu_num/_fu_pct/_so/guard
        info Selisih (probe p01 agent1b: _fu_num <RAISE TypeError>)."""
        if v is None or (isinstance(v, str) and v == ""):
            return True
        try:
            return bool(pd.isna(v))
        except (TypeError, ValueError):
            return False

    @staticmethod
    def _fu_num(v):
        """v3.9.59 — FIX 2e-04/2f-14: format angka INDONESIA (pola
        _fmt_num in_selisih_view / fmt_nominal_cell nominal_common):
        '1.234' / '1.234,5' / negatif KURUNG '(1.234)' / 0-None-NaN →
        '-'. Dulu koma ribuan EN + minus saran-tanda ('1,234.5' /
        '-1,234') — nilai snapshot sama tampil beda gaya antar tab
        (Deviasi GR '(1.234)' vs Follow Up '-1,234') → risiko salah
        baca koma desimal/ribuan.
        v3.11.10 — FIX (audit 3-c #22): pd.NA ≡ NaN → '-' (dulu RAISE
        TypeError di `v in ("", None)`)."""
        if FollowUpEngineMixin._fu_isblank(v):
            return "-"
        try:
            f = float(v)
        except (TypeError, ValueError):
            return str(v)
        if pd.isna(f) or f == 0:
            return "-"
        neg = f < 0
        af = abs(f)
        if af == int(af):
            s = fmt_int_id(af)
        else:
            s = (f"{af:,.1f}".replace(",", "\u00a0")
                 .replace(".", ",").replace("\u00a0", "."))
        return f"({s})" if neg else s

    @staticmethod
    def _fu_pct(v):
        """Loss Surplus to BOM — rasio gaya file sample (1.0053 → '1,01';
        0.0524 → '0,05'; minus kurung).
        v3.9.59 — FIX 2f-14: desimal KOMA (dulu titik EN '1.01'); minus
        tetap kurung; NaN → '-' (bukan 'nan').
        v3.11.10 — FIX (audit 3-c #22): pd.NA ≡ NaN → '-' (pola guard
        yang sama dgn _fu_num — dulu RAISE TypeError)."""
        if FollowUpEngineMixin._fu_isblank(v):
            return "-"
        try:
            f = float(v)
        except (TypeError, ValueError):
            return str(v)
        # v3.16.0 — FIX (audit V3 U-5): nilai nyaris-nol NEGATIF (mis.
        # -0.0001) jangan tampil artefak '(0,00)' — clamp display-only
        # di bawah resolusi tampil 2-desimal (mirror L-1 _fmt_pct
        # deviasi_view; nilai data tak disentuh).
        if pd.isna(f) or f == 0 or abs(f) < 0.005:
            return "-"
        s = (f"{abs(f):,.2f}".replace(",", "\u00a0")
             .replace(".", ",").replace("\u00a0", "."))
        return f"({s})" if f < 0 else s

    @staticmethod
    def _fu_nominal(snap, harga_map, konversi_map):
        """v3.23.14 — Nominal Rp satu baris follow-up = Harga 41.09
        (dinormalkan ke satuan pasangan, helper lookup_harga_pair —
        PERSIS rumus kolom Nominal tab 📦/🧩 Deviasi GR/PCS) × deviasi
        SNAPSHOT. Delegasi ke ``followup.fu_nominal_value`` (sumber
        tunggal — dipakai juga export_xlsx; kelas Tk & Qt share).
        """
        return fu_nominal_value(snap, harga_map, konversi_map)

    def _fu_row_values(self, snap, resolved, info,
                       nominal=None) -> list:
        """Nilai terformat satu baris follow-up (urutan COLUMNS — dipakai
        render + filter header supaya nilai popup == yang tampil).
        v3.9.6: urutan FORMAT FILE SAMPLE — SO per tanggal (H-2..H+2),
        Sistem, Deviasi, Loss Surplus to BOM, Keterangan, kolom kerja FU
        (SO/DEVIASI salinan + Selisih/Selisih Deviasi/Cek FU dari info).
        v3.23.14: kolom Nominal (TEPAT KANAN Deviasi) = ``nominal``
        diformat fmt_rp_cell ('Rp 1.825' / negatif '(Rp 1.825)'; None/
        NaN/0 → '-'; parity format kolom Nominal tab Deviasi). Nilai
        dihitung PEMANGGIL via ``_fu_nominal`` (peta harga aktif) —
        param opsional default None = kolom tampil '-' (kompatibel
        pemanggil lama / pra-pipeline)."""
        dev = snap.get("deviasi", 0)
        try:
            dev_f = float(dev)
        except (TypeError, ValueError):
            dev_f = 0.0
        # v3.9.59 — FIX 2e-04: _fu_num kini ID + minus kurung sendiri
        # (dulu re-wrap manual '-' → dobel kurung dengan format baru).
        dev_txt = self._fu_num(dev) if dev_f else "-"

        def _so(v):
            # v3.11.10 — FIX (audit 3-c #22): guard pd.NA-safe — dulu
            # `v not in ("", None)` melempar TypeError (bool pd.NA
            # ambigu) sebelum mencapai _fu_num.
            try:
                return (self._fu_num(float(v))
                        if v not in ("", None) else "-")
            except (TypeError, ValueError):
                return "-"

        # snapshot lama (pre-v3.9.6) tanpa field tanggal → "-"
        return [
            CHECK_ON,
            snap.get("resto", ""),
            snap.get("barang", ""),
            _so(snap.get("so_m2")), _so(snap.get("so_m1")),
            _so(snap.get("so")), _so(snap.get("so_p1")),
            _so(snap.get("so_p2")),
            _so(snap.get("sistem")),
            dev_txt,
            fmt_rp_cell(nominal),
            self._fu_pct(snap.get("loss_bom")),
            # FIX 6d1-04 — segmen ANALISA ('Berubah Arah' / 'Peningkatan
            # Tertinggi +p%') DIBEDAKAN dari 7 label CEK kanonik (mirror
            # definisi footer/popup CEK tab Deviasi — baris tsb bukan
            # anomali CEK); nilai popup filter kolom ikut nilai tampil.
            _cek_display_text(snap.get("cek", "")),
            _so(snap.get("so")),
            dev_txt,
            self._fu_num(info.get("Selisih"))
            if not self._fu_isblank(info.get("Selisih")) else "-",
            self._fu_num(info.get("Selisih Deviasi"))
            if not self._fu_isblank(info.get("Selisih Deviasi")) else "-",
            str(info.get("Cek FU", "") or "-"),
            snap.get("asal", ""),
            "Selesai" if resolved else "Menunggu",
            info.get("PIC", ""),
            (snap.get("added_at", "") or "")[:16].replace("T", " "),
        ]

