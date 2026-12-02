"""cek_filter_base.py — module KOMPUTASI murni (v3.23.0 — DECOUPLING P1).

Ekstraksi VERBATIM dari module (src/ui/cek_filter.py) —
formula TIDAK ditulis ulang: potongan source dipindah apa adanya.
pemanggil lama (src.ui.*) memakai re-export shim — satu sumber kebenaran.
"""
from __future__ import annotations

# ==================== helper module-level (verbatim) ====================

# opsi sintetis utk baris TANPA label CEK
TANPA_CEK = "(tanpa CEK)"

# v3.20.0 — palet warna label CEK (SINGLE-SOURCE utk popup Detail Deviasi
# 'Temuan CEK' — deviasi_popup tak boleh import deviasi_view [melingkar],
# modul ini pemilik domain label CEK). MIRROR _setup_tags deviasi_view
# (baca-tulis terkoordinasi — jangan ubah satu sisi saja). Kunci = label
# utama kanonik + segmen analisa; segmen tak-ber-warna (detail shift
# 'Level ×N tgl X', analisa lalu-kini ber-angka) → warna fallback
# pemanggil.
CEK_LABEL_COLORS = {
    "Promix 04": "#0e7490",
    "RI Balancing": "#92400e",
    "Tanpa Sistem": "#4d7c0f",
    "Kosong (AKTIF)": "#b45309",
    "Non Aktif (Masih Stok)": "#d97706",
    "Beda Tanggal": "#2563eb",
    "Hitung Manual": "#c2410c",
    "Hilang dari Pencatatan": "#991b1b",
    "Turun Drastis": "#dc2626",
    "Turun Drastis (SO Tidak Diinput)": "#ef4444",
    "Naik Drastis": "#059669",
    "Shift Deviasi": "#c026d3",
    "ACR to BOM": "#7c3aed",
    "BOM 0": "#475569",
    "COM Tinggi": "#be123c",
    "COM Rendah": "#0f766e",
    "Potensi PO belum dibuat": "#a21caf",
    "Beda dari Resto Lain": "#a21caf",
    "Peningkatan Qty": "#475569",
    "Penurunan Qty": "#475569",
    "Berubah Arah": "#475569",
}

def _cek_segment_color(seg: str) -> str | None:
    """Warna segmen teks CEK (prefix-match — 'COM Tinggi (+25)' →
    warna 'COM Tinggi'; segmen detail ber-angka tak ber-warna khusus →
    None = fallback pemanggil)."""
    s = str(seg or "").strip()
    for lab, col in CEK_LABEL_COLORS.items():
        if s.startswith((lab, f"{lab} (", f"{lab} +", f"{lab} -")):
            return col
    return None

def cek_label_hit(txt: str, lab: str) -> bool:
    """True bila teks CEK memuat segmen ber-label ringkasan ``lab``.

    Segmen = potongan teks ber-pisah ' · ' (label utama maupun segmen
    analisa COM/PO/Bedaresto/lalu-kini). 'COM Tinggi (+25)' cocok
    'COM Tinggi'; 'Peningkatan Qty +25,0%' cocok 'Peningkatan Qty';
    segmen detail shift 'Level ×6,0 tgl 23 (…)' tak pernah cocok label
    (tak disyaratkan). Case-insensitive (label kanonik & segmen
    dinormalisasi lower).
    """
    for seg in str(txt).split(" \u00b7 "):
        s = seg.strip().lower()
        if (s == lab or s.startswith((f"{lab} (", f"{lab} +",
                                      f"{lab} -"))):
            return True
    return False


