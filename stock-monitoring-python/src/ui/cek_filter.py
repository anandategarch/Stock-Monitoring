"""
cek_filter.py — v3.19.1: HELPER FILTER MULTI-PILIH "CEK" utk tab
📦 Deviasi GR & 🧩 Deviasi PCS.

Permintaan user: "di kolom Cek tab deviasi gr dan pcs itu seperti nya
perlu helper filter. Buat filter seperti Aktif/non yaa jadi nama filter
nya CEK dan isi nya ringkasan aja misal: ACR TO BOM, COM RENDAH, COM
TINGGI, BEDA TANGGAL, SHIFT DEVIASI dan lain lain jadi gak perlu sebut
angka nya kalau di filter helper ini" + "oiya filter helper CEK bisa
multi filter ya".

Bentuk: bar kecil ber-tombol "CEK ▾" (pola tombol Aktif/Non Aktif)
→ jendela daftar LABEL RINGKAS (checkbutton, MULTI-PILIH; domain =
label kanonik view `_CEK_FILTER_LABELS` — label analisa dg angka
('COM Tinggi (+25)') tetap cocok label induknya via kecocokan PREFIX
`cek_label_hit`, jadi daftar TIDAK pernah memuat angka) → Terapkan:
baris ditampilkan bila SALAH SATU labelnya tercentang (match-ANY —
baris "COM Tinggi · BEDA TANGGAL" lolos bila salah satu dari dua itu
tercentang). Opsi "(tanpa CEK)" utk baris tanpa label. Reset / tanpa
seleksi = semua baris lolos (perilaku awal).

`cek_label_hit` (pindahan utuh dari deviasi_view v3.18.7 — kunci
kecocokan prefix segmen) dipindah ke modul ini supaya TIDAK ada
import melingkar (deviasi_view → cek_filter).
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from .theme import C_BG, C_CARD, C_HEADER, C_TEXT_MUTED, font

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


def _tanpa_cek_cell(txt: str) -> bool:
    """True bila sel CEK TANPA label ('' / '-' — pola pivot)."""
    s = str(txt or "").strip()
    return not s or s == "-"


class CekFilterBar(tk.Frame):
    """Bar filter CEK multi-pilih (tombol + status + jendela checkbutton).

    Param:
      parent     — frame toolbar tab deviasi (GR/PCS).
      labels     — domain label ringkasan kanonik (tanpa angka) milik
                   pemanggil (DeviasiView._CEK_FILTER_LABELS).
      on_apply   — callback(sel: set[str] | None) — None = tanpa filter
                   (semua lolos = perilaku awal); dipanggil saat
                   Terapkan/Reset. Main-thread only (Tk).
    API view:
      selection()      — set label terpilih (None = tanpa filter).
      set_selection(s) — pasang seleksi programatik (restore/test);
                         set() kosong / None → tanpa filter.
      passes(cell)     — predikat baris: label ∩ seleksi ≠ ∅ (match-ANY
                         prefix), atau baris tanpa label & "(tanpa CEK)"
                         tercentang. Selalu True bila tanpa filter.
      reset()          — bersihkan seleksi (semua lolos).
    """

    def __init__(self, parent, labels=(), on_apply=None, **kw):
        super().__init__(parent, bg=C_BG, **kw)
        self._on_apply = on_apply
        self._labels: tuple = tuple(labels or ())
        self._checked: set[str] = set()   # label tercentang
        self._win: tk.Toplevel | None = None
        self._vars: dict[str, tk.BooleanVar] = {}

        self._btn = ttk.Button(self, text="CEK ▾",
                               command=self._open_window)
        self._btn.pack(side="left")
        self._status = tk.Label(self, text="CEK: semua", bg=C_BG,
                                fg=C_TEXT_MUTED, font=font(8))
        self._status.pack(side="left", padx=(6, 0))

    # ------------------------------------------------------------------
    # API utk view / test
    # ------------------------------------------------------------------
    def selection(self) -> set[str] | None:
        """Set label terpilih; None bila tanpa-seleksi (= tanpa filter,
        semua lolos — kosong ≠ saring-nol-baris, jaga-jaga uncheck
        semua tanpa sengaja)."""
        if not self._checked:
            return None
        return set(self._checked)

    def set_selection(self, sel) -> None:
        """Pasang seleksi programatik (restore lintas sesi / test).
        None / set kosong / 'Semua' → tanpa filter. Label di luar
        domain diabaikan."""
        if sel is None:
            self._checked = set()
        elif isinstance(sel, str):
            self._checked = ({sel} if sel and sel != "Semua"
                            and (sel in self._labels
                                 or sel == TANPA_CEK) else set())
        else:
            self._checked = {str(x) for x in sel
                              if str(x) in self._labels
                              or str(x) == TANPA_CEK}
        self._sync_vars()
        self._update_status()

    def passes(self, cell) -> bool:
        """Predikat filter utk SATU sel CEK baris (match-ANY prefix)."""
        sel = self.selection()
        if sel is None:
            return True
        txt = str(cell or "")
        for lab in sel:
            if lab == TANPA_CEK:
                continue
            if cek_label_hit(txt, lab):
                return True
        return (TANPA_CEK in sel) and _tanpa_cek_cell(txt)

    def reset(self) -> None:
        """Bersihkan seleksi → semua baris lolos (perilaku awal)."""
        self._checked = set()
        self._sync_vars()
        self._update_status()

    # ------------------------------------------------------------------
    # UI jendela multi-pilih
    # ------------------------------------------------------------------
    def _update_status(self):
        sel = self.selection()
        txt = ("CEK: semua" if sel is None
               else f"CEK: {len(sel)} label")
        try:
            self._status.configure(text=txt)
        except tk.TclError:
            pass

    def _sync_vars(self):
        for lab, var in self._vars.items():
            var.set(lab in self._checked)

    def _open_window(self):
        if self._win is not None and self._win.winfo_exists():
            self._win.deiconify()
            self._win.lift()
            return
        win = tk.Toplevel(self.winfo_toplevel())
        self._win = win
        win.title("Filter CEK (multi-pilih)")
        win.configure(bg=C_CARD)
        win.transient(self.winfo_toplevel())
        win.geometry("+%d+%d" % (self.winfo_rootx() + 8,
                                  self.winfo_rooty() + 28))

        tk.Label(win, bg=C_CARD, fg=C_HEADER, font=font(9, "bold"),
                 justify="left", wraplength=430, text=(
                     "Pilih label CEK (ringkasan — tanpa angka).\n"
                     "Baris ditampilkan bila SALAH SATU labelnya "
                     "tercentang (multi-pilih).\nReset = semua baris "
                     "lolos kembali.")).pack(
            anchor="w", padx=12, pady=(10, 6))

        body = tk.Frame(win, bg=C_CARD)
        body.pack(fill="both", expand=True, padx=12)
        self._vars = {}
        for lab in list(self._labels) + [TANPA_CEK]:
            var = tk.BooleanVar(value=lab in self._checked)
            self._vars[lab] = var
            ttk.Checkbutton(body, text=lab, variable=var).pack(
                anchor="w")
        if not self._labels:
            tk.Label(body, bg=C_CARD, fg=C_TEXT_MUTED, font=font(9),
                     text="(belum ada label CEK)").pack(anchor="w",
                                                        pady=4)

        foot = tk.Frame(win, bg=C_CARD)
        foot.pack(fill="x", padx=12, pady=(6, 10))
        ttk.Button(foot, text="Terapkan", command=self._apply).pack(
            side="left")
        ttk.Button(foot, text="Reset (semua lolos)",
                   command=self._reset).pack(side="left", padx=(6, 0))
        ttk.Button(foot, text="Tutup", command=win.withdraw).pack(
            side="right")

    def _apply(self):
        self._checked = {lab for lab, var in self._vars.items()
                         if var.get()}
        self._update_status()
        if self._on_apply is not None:
            self._on_apply(self.selection())
        if self._win is not None and self._win.winfo_exists():
            self._win.withdraw()

    def _reset(self):
        self._checked = set()   # tanpa seleksi = semua lolos
        self._sync_vars()
        self._update_status()
        if self._on_apply is not None:
            self._on_apply(None)
        if self._win is not None and self._win.winfo_exists():
            self._win.withdraw()
