"""shared_state.py — module KOMPUTASI murni (v3.23.0 — DECOUPLING P1).

Ekstraksi VERBATIM dari module (src/ui/deviasi_view.py) —
formula TIDAK ditulis ulang: potongan source dipindah apa adanya.
pemanggil lama (src.ui.*) memakai re-export shim — satu sumber kebenaran.
"""
from __future__ import annotations

import contextlib
import json
import os
import tempfile
import threading
from collections.abc import Callable
from pathlib import Path
from typing import ClassVar

from ..config import app_base_dir as _app_base_dir

# ==================== helper module-level (verbatim) ====================

class SharedPivotCache:
    """Cache pivot Deviasi yang DIBAGI antar view GR & PCS (v3.3).

    _compute_pivot() tidak bergantung satuan (filter GR/PCS terjadi di
    _prepare_rows) — sebelumnya tab DEVIASI GR dan DEVIASI PCS masing-
    masing menghitung pivot identik 2× (waktu + memori ganda).

    v3.9: + lock — Apply H kini me-refresh GR & PCS BERSAMAAN (shared H);
    tanpa lock kedua thread bisa sama-sama cache-miss → compute dobel +
    entry tertimpa objek berbeda (tes "objek DataFrame sama" gagal
    intermiten). Dengan lock: 1 compute, pemakai kedua dapat objek sama.

    v3.23.41 CI-2 — EPOCH ANTI RE-ENTRY (audit E): invalidasi
    (``clear``) kini BUMP epoch; ``put`` dari compute yang DIMULAI
    sebelum bump (epoch basi) DITOLAK. Akar masalah: KategoriManual
    memutasi kolom KATEGORI append1_df IN-PLACE (objek sama → id()
    tetap) sehingga kunci (data, h, lalu) TIDAK BISA membedakan pivot
    pra/pasca mutasi — worker deviasi yang masih berjalan saat
    ``on_kategori_manual_changed`` membersihkan cache akan menaruh
    pivot KATEGORI LAMA kembali SETELAH pembersihan (re-entry basi),
    lalu refresh berikutnya cache-HIT pivot lama itu. Backward-compat:
    pemanggil tanpa argumen ``epoch`` (jalur Tk sinkron — tanpa worker
    in-flight) tetap diterima apa adanya.
    """

    def __init__(self):
        self._entry: tuple | None = None   # (data_ref, h, pivot_df,
        #                                    lalu_ref, epoch)
        self.lock = threading.Lock()
        self._epoch = 0

    @property
    def epoch(self) -> int:
        """Generasi cache saat ini (dibaca worker SEBELUM compute;
        dipakai sbg tanda masuk ``put`` — invalidasi di tengah compute
        membuat epoch basi → hasil ditolak)."""
        return self._epoch

    def get(self, data, h, lalu=None):
        # v3.9.53 — identitas FILE deviasi (sumber kolom 'Dev. Bulan
        # Lalu') menjadi BAGIAN KUNCI: file berganti (load/tutup tab ⚖)
        # → otomatis miss → pivot dihitung ulang dgn file baru (entri
        # basi mustahil — tanpa ini pivot (data,h) lama terus di-hit).
        # Default lalu=None = perilaku lama (pemanggil tanpa file).
        # v3.23.41 CI-2 — + epoch: entri dari generasi lampau tak pernah
        # disajikan (put menolak epoch basi; clear membuang entri).
        ent = self._entry
        if (ent is not None and ent[0] is data and ent[1] == h
                and ent[3] is lalu and ent[4] == self._epoch):
            return ent[2]
        return None

    def put(self, data, h, pivot, lalu=None, epoch=None) -> bool:
        """Simpan entry. Return True bila DITERIMA; False bila ``epoch``
        basi (invalidasi terjadi SETELAH compute pemanggil dimulai —
        hasil dibuang, tidak boleh masuk kembali: mencegah hasil
        kategori lama dari worker in-flight merebut cache pasca
        ``clear``). Pemanggil tanpa ``epoch`` (jalur Tk sinkron)
        diterima apa adanya — backward-compat penuh."""
        if epoch is not None and epoch != self._epoch:
            return False
        self._entry = (data, h, pivot, lalu, self._epoch)
        return True

    def clear(self):
        # v3.23.41 CI-2 — bump epoch: PUT dari worker yang compute-nya
        # dimulai SEBELUM panggilan ini kini DITOLAK (dulu entry cukup
        # di-None-kan — worker lama menimpanya kembali dari belakang).
        self._entry = None
        self._epoch += 1

class SharedTanggalH:
    """State TANGGAL H yang DIBAGI antar tab Deviasi GR & PCS (v3.9).

    Permintaan user: input H cukup 1× dan berlaku di KEDUA tab — sebelumnya
    tiap tab punya entry H sendiri (harus input 2×, nilai bisa beda).

    - Tab 📦 Deviasi GR memegang input + tombol "Apply H" (satu-satunya
      jalur mengubah H).
    - Tab 🧩 Deviasi PCS berlangganan: saat H berubah, chip nilai H di UI
      diperbarui + view di-refresh (pivot cache dibagi, jadi hitung 1×).
    """

    # v3.11.11 — hari SO STANDAR (user: "H itu umum nya hanya 7, 14, dan
    # 25 aja"): default H di-snap ke nilai terdekat ke BELAKANG dari
    # himpunan ini (contoh user: sekarang tgl 28 → H 25; sekarang tgl 20
    # → H 14). Dipakai _default_h_from_data (load_data/✕ Reset Filter)
    # dan nilai awal SharedTanggalH di app (sebelum ada data).
    STANDARD_H_DAYS: ClassVar[tuple] = (7, 14, 25)

    def __init__(self, initial: int = 26):
        """v3.9.22: fallback awal 26 (user: "Tanggal harusnya tanggal 26
        bukan dari tanggal 25" — data rekap user kini sampai tanggal 26;
        setelah data dimuat nilai di-reset DINAMIS oleh DeviasiView.
        load_data). v3.11.11: reset dinamis kini di-SNAP ke hari SO standar
        {7,14,25} (permintaan user terbaru — lihat detect_standard_h);
        app meng-inject nilai awal hasil deteksi hari-ini.
        v3.11.56 — PRE-SET: bila initial berasal dari h_preset settings
        (user set SEBELUM pipeline), app juga memanggil lock_preset() →
        load_data/✕-reset TIDAK men-snap H ke data (render pertama
        langsung pakai H pilihan user — tanpa re-render kedua)."""
        self._h = int(initial)
        self._listeners: list[Callable] = []
        # v3.11.56 — True = H dikunci nilai user (pra-pipeline); auto-snap
        # data dilewati sampai clear_preset() dipanggil (tombol "Auto").
        self.preset_locked = False

    def lock_preset(self, h: int) -> None:
        """v3.11.56 — kunci H ke nilai pilihan user (pra-pipeline): set
        nilai + tandai locked (load_data/✕-reset tidak menimpa)."""
        self.preset_locked = True
        self.set(int(h))

    def clear_preset(self) -> None:
        """v3.11.56 — lepas kunci: kembali ke auto-deteksi (snap data)."""
        self.preset_locked = False

    @staticmethod
    def detect_standard_h(day=None) -> int:
        """v3.11.11 — hari SO STANDAR terdekat ke BELAKANG dari {7,14,25}
        (user: "nilai H bisa gak detect tanggal terdekat? misal sekarang
        kan tanggal 28 oh berarti H terdekat nya ke 25 berarti default 25.
        misal Sekarang tanggal 20 maka h = 14. H itu umum nya hanya 7,
        14, dan 25 aja").

        Aturan = hari standar TERAKHIR yang sudah TERLEWAT (≤ day):
        day 28 → 25 · day 20 → 14 · day 8 → 7 · day 25 → 25.
        day < 7 (awal bulan) → 25 (periode berjalan masih berangkat dari
        tanggal 25 bulan lalu). day None → hari ini (kalender komputer).
        """
        if day is None:
            import datetime as _dt
            day = _dt.datetime.now().day
        try:
            day = int(day)
        except (TypeError, ValueError):
            return 25
        for c in reversed(SharedTanggalH.STANDARD_H_DAYS):  # 25,14,7
            if day >= c:
                return c
        return 25

    @property
    def h(self) -> int:
        return self._h

    def subscribe(self, fn: Callable):
        """Daftarkan listener fn(new_h) — dipanggil tiap H berubah."""
        self._listeners.append(fn)

    def unsubscribe(self, fn: Callable) -> None:
        """v3.9.5 (audit 19-b #3): lepas listener — dipanggil saat view
        yang berlangganan di-destroy (mencegah listener zombie / callback
        ganda bila view direbuild)."""
        with contextlib.suppress(ValueError):
            self._listeners.remove(fn)

    def set(self, new_h: int) -> bool:
        """Ubah H + panggil SEMUA listener. Return True bila nilai berubah."""
        new_h = int(new_h)
        if new_h == self._h:
            return False
        self._h = new_h
        for fn in list(self._listeners):
            # listener view tidak boleh menjatuhkan pemanggil — telan error
            with contextlib.suppress(Exception):
                fn(new_h)
        return True

class SharedACRThreshold:
    """State AMBANG ACR to BOM (%) yang DIBAGI antar tab Deviasi GR & PCS
    (v3.9.21 — permintaan user: "di bagian ACR to BOM itu harusnya ada
    threshold > 80% absolute dan aku bisa atur").

    CEK "ACR to BOM" terpicu bila |Deviasi| > (ambang/100) × Total ACR —
    dulu kaku > 100% × Total ACR. Default 80; diatur 1..200 via spinbox
    di kartu Filter kedua tab (sinkron seperti TANGGAL H).

    Nilai dibaca/ditulis ke settings.json folder aplikasi (pola
    followup.json: atomic save; file hilang/korup → default 80 senyap).
    """

    def __init__(self, initial: float = 80.0):
        self._pct = float(initial)
        self._listeners: list[Callable] = []

    @property
    def pct(self) -> float:
        return self._pct

    def subscribe(self, fn: Callable):
        self._listeners.append(fn)

    def unsubscribe(self, fn: Callable) -> None:
        with contextlib.suppress(ValueError):
            self._listeners.remove(fn)

    def set(self, new_pct) -> bool:
        """Ubah ambang + panggil SEMUA listener. Return True bila berubah."""
        try:
            new_pct = float(new_pct)
        except (TypeError, ValueError):
            return False
        if not (1.0 <= new_pct <= 200.0) or new_pct == self._pct:
            return False
        self._pct = new_pct
        for fn in list(self._listeners):
            with contextlib.suppress(Exception):
                fn(new_pct)
        return True

class SharedComAmbang:
    """v3.11.12 — State AMBANG COM Tinggi/Rendah (%) yang DIBAGI antar
    tab Deviasi GR & PCS (user: "Di tab deviasi Gr dan PCS kolom Cek
    kan ada analisa COM nah itu bisa gak set 50% > atau < COM rendah
    atau COM tinggi nya?").

    Segmen CEK "COM Tinggi (+x)" / "COM Rendah (−x)" terpicu bila
    selisih d(H) dari median historis MELAMPAUI (ambang/100) ×
    |median| — dulu semua selisih bertanda memicu. Default 90
    (v3.11.30 — user: "Default 90% aja"; dulu 50); diatur 0..500 via
    spinbox di kartu Filter kedua tab (sinkron seperti TANGGAL H &
    AMBANG ACR — pola SharedACRThreshold). 0 = perilaku lama (semua
    selisih). Ganti ambang = LANGSUNG apply (listener → clear cache
    pivot → refresh kedua tab).

    Nilai dibaca/ditulis ke settings.json folder aplikasi (key
    com_ambang_pct — pola acr_threshold: atomic save; file
    hilang/korup → default 90 senyap).
    """

    def __init__(self, initial: float = 90.0):
        self._pct = float(initial)
        self._listeners: list[Callable] = []

    @property
    def pct(self) -> float:
        return self._pct

    def subscribe(self, fn: Callable):
        self._listeners.append(fn)

    def unsubscribe(self, fn: Callable) -> None:
        with contextlib.suppress(ValueError):
            self._listeners.remove(fn)

    def set(self, new_pct) -> bool:
        """Ubah ambang + panggil SEMUA listener. Return True bila berubah."""
        try:
            new_pct = float(new_pct)
        except (TypeError, ValueError):
            return False
        if not (0.0 <= new_pct <= 500.0) or new_pct == self._pct:
            return False
        self._pct = new_pct
        for fn in list(self._listeners):
            with contextlib.suppress(Exception):
                fn(new_pct)
        return True

class SharedSaldoSistemMode:
    """v3.11.40 — State MODE SALDO SISTEM yang DIBAGI antar tab Deviasi
    GR & PCS (user: "Di tab deviasi gr dan pcs aku bisa pakai 2 mode saldo
    sistem yaitu ambil dari saldo akhir pivot tabel atau dari folder
    6. 42.17 ... Secara default pakai yang dari folder 4217 dulu terus
    ada opsi pakai yang dari pivot tabel").

    Mode:
    - "4217" (DEFAULT) — kolom Sistem = peta SALDO SISTEM file 42.17
      folder '6. 42.17' (snapshot user tarik saat analisa; pipeline
      append1 → query_4217_saldo_sistem) MENIMPA running-stock. Pasangan
      tak ada di peta → fallback running-stock (perilaku lama).
    - "pivot" — kolom Sistem = SALDO AKHIR pivot (JENIS '2.SALDO AKHIR'
      tanggal H di append1 — running-stock; TANPA override file 42.17).

    Sinkron seperti TANGGAL H / AMBANG ACR / AMBANG COM (pola
    SharedComAmbang): ubah di salah satu tab → listener bersihkan
    SharedPivotCache + refresh KEDUA tab (override hidup di pivot
    ter-cache — tanpa invalidasi, tabel basi menampilkan mode lama).

    Nilai dibaca/ditulis ke settings.json (key saldo_sistem_mode —
    pola com_ambang_pct: atomic save; file hilang/korup → default
    "4217" senyap)."""

    DEFAULT = "4217"
    PIVOT = "pivot"
    _VALID = frozenset({DEFAULT, PIVOT})

    def __init__(self, initial: str = DEFAULT):
        self._mode = initial if initial in self._VALID else self.DEFAULT
        self._listeners: list[Callable] = []

    @property
    def mode(self) -> str:
        return self._mode

    def subscribe(self, fn: Callable):
        self._listeners.append(fn)

    def unsubscribe(self, fn: Callable) -> None:
        with contextlib.suppress(ValueError):
            self._listeners.remove(fn)

    def set(self, new_mode) -> bool:
        """Ubah mode + panggil SEMUA listener. Return True bila berubah."""
        if new_mode not in self._VALID or new_mode == self._mode:
            return False
        self._mode = new_mode
        for fn in list(self._listeners):
            with contextlib.suppress(Exception):
                fn(new_mode)
        return True

# v3.20.0 — state MODE TAMPILAN KOLOM CEK yang DIBAGI antar tab Deviasi
# GR & PCS (user: "isi dari kolom Cek apakah tidak terlalu panjang jika
# dimerger semua temuan nya jadi 1 baris gitu? atau ada opsi lain?
# Cari opsi terbaik ya"). OPSI TERBAIK (analisa panjang): teks gabungan
# ' · ' 4-6 segmen (label + detail shift + COM + Beda Resto + analisa
# lalu-kini) = 150-200 karakter — jauh melampaui lebar kolom 210px
# (~30 karakter), terpotong visual & sulit discan. Mode tampilan:
# - "ringkas" (DEFAULT) — sel = LABEL UTAMA (penentu warna/prioritas)
#   + badge '+n' (jumlah temuan lain), mis. 'Turun Drastis +2'. Detail
#   LENGKAP tetap hidup di: tooltip hover (teks utuh), popup double-
#   click (rincian per-temuan — v3.20.0), sort ▲▼ (parser baca teks
#   mentah), filter CEK ▾ (kecocokan prefix teks mentah), copy toggle
#   mode. Satu baris = satu informasi utama → tabel mudah discan.
# - "lengkap" — perilaku lama PERSIS (semua segmen digabung ' · ').
# HANYA lapisan DISPLAY: _cek_map (teks mentah utuh) tetap satu-sumber
# kebenaran — snapshot follow-up, footer 'CEK n', warna baris, filter,
# sort, dan pivot cache TIDAK tersentuh (ganti mode = re-render dari
# cache, tanpa recompute).
# Nilai dibaca/ditulis ke settings.json (key cek_ringkas — pola
# com_ambang_pct: atomic save; file hilang/korup → default False =
# Lengkap senyap — v3.23.8, dulu True).
class SharedCekRingkas:

    def __init__(self, initial: bool = False):
        # v3.23.8 — default False = LENGKAP (permintaan user: "default
        # mode pada deviasi gr dan deviasi pcs mode nya lengkap aja";
        # dulu True = Ringkas). Caller utk app mem-pass load_cek_ringkas()
        # (persist settings).
        self._on = bool(initial)
        self._listeners: list[Callable] = []

    @property
    def on(self) -> bool:
        return self._on

    def subscribe(self, fn: Callable):
        self._listeners.append(fn)

    def unsubscribe(self, fn: Callable) -> None:
        with contextlib.suppress(ValueError):
            self._listeners.remove(fn)

    def set(self, new_on) -> bool:
        """Ubah mode + panggil SEMUA listener. Return True bila berubah."""
        new_on = bool(new_on)
        if new_on == self._on:
            return False
        self._on = new_on
        for fn in list(self._listeners):
            with contextlib.suppress(Exception):
                fn(new_on)
        return True

# v3.11.56 — U6: state AMBANG DRASTIS (%) yang DIBAGI antar tab Deviasi
# GR & PCS (dulu HARDCODED 50 — kini paritas ACR/COM: spinbox + settings).
# Satu ambang men-drive DUA label mirror:
#   Turun Drastis: SO_H < (pct/100) × SO(H-1)          [50 → < 50%]
#   Naik Drastis : SO_H > (1 + pct/100) × SO(H-1)      [50 → > 150%]
# pct=50 = perilaku lama PERSIS (backward-compat). Label "Beda Tanggal"
# TIDAK ikut (port formula VBA sheet user — kontrak tetap 150%).
class SharedDrastisAmbang:

    def __init__(self, initial: float = 50.0):
        self._pct = float(initial)
        self._listeners: list[Callable] = []

    @property
    def pct(self) -> float:
        return self._pct

    def subscribe(self, fn: Callable):
        self._listeners.append(fn)

    def unsubscribe(self, fn: Callable) -> None:
        with contextlib.suppress(ValueError):
            self._listeners.remove(fn)

    def set(self, new_pct) -> bool:
        """Ubah ambang + panggil SEMUA listener. Return True bila berubah."""
        try:
            new_pct = float(new_pct)
        except (TypeError, ValueError):
            return False
        if not (5.0 <= new_pct <= 95.0) or new_pct == self._pct:
            return False
        self._pct = new_pct
        for fn in list(self._listeners):
            with contextlib.suppress(Exception):
                fn(new_pct)
        return True

# v3.11.56 — U6: state AMBANG HITUNG MANUAL (rasio) yang DIBAGI antar
# tab Deviasi GR & PCS (dulu HARDCODED 1.3 — ambang sel Y1 sheet user;
# kini paritas ACR/COM: spinbox + settings). 1.3 = perilaku lama PERSIS.
class SharedManualAmbang:

    def __init__(self, initial: float = 1.3):
        self._val = float(initial)
        self._listeners: list[Callable] = []

    @property
    def val(self) -> float:
        return self._val

    def subscribe(self, fn: Callable):
        self._listeners.append(fn)

    def unsubscribe(self, fn: Callable) -> None:
        with contextlib.suppress(ValueError):
            self._listeners.remove(fn)

    def set(self, new_val) -> bool:
        """Ubah ambang + panggil SEMUA listener. Return True bila berubah."""
        try:
            new_val = float(new_val)
        except (TypeError, ValueError):
            return False
        if not (1.05 <= new_val <= 5.0) or new_val == self._val:
            return False
        self._val = new_val
        for fn in list(self._listeners):
            with contextlib.suppress(Exception):
                fn(new_val)
        return True

# v3.18.6 — state seleksi KATEGORI yang DIBAGI lintas tab Deviasi GR & PCS
# & tab 🚨 Radar Anomali (user: "di tab radar anomali juga bisa filter
# kategori ya misal Deviasi atau packaging sama kaya di tab deviasi gr
# dan pcs dan kateogri nya ngelink ke deviasi gr dan pcs misal di situ
# buka apa maka di radar anomali juga bakal memfilter kateogri itu").
# Pola SharedTanggalH: pemegang combobox → set() → SEMUA subscriber
# mengikuti (combobox + seleksi + refresh); set() hanya memanggil saat
# nilai BENAR-BENAR berubah (guard anti-loop — pemegang asal tak
# dipanggil ulang dgn nilai sama). Radar = tabel LINTAS satuan (GR+PCS
# satu tabel) → pilihan kategori yang sama berlaku di ketiga tempat.
class SharedKategori:

    def __init__(self, initial: str = "Semua"):
        self._val = str(initial)
        self._listeners: list[Callable] = []

    @property
    def value(self) -> str:
        return self._val

    def subscribe(self, fn: Callable):
        self._listeners.append(fn)

    def unsubscribe(self, fn: Callable) -> None:
        with contextlib.suppress(ValueError):
            self._listeners.remove(fn)

    def set(self, new_val) -> bool:
        """Ubah kategori + panggil SEMUA listener. Return True bila berubah.

        None/kosong → "Semua" (tanpa penyaringan — konvensi combobox)."""
        new_val = str(new_val).strip() if new_val is not None else ""
        if not new_val:
            new_val = "Semua"
        if new_val == self._val:
            return False
        self._val = new_val
        for fn in list(self._listeners):
            with contextlib.suppress(Exception):
                fn(new_val)
        return True

# v3.23.19 — HIGHLIGHT RESTO KONFIGURABEL (user: "tambahkan fitur
# highlight nama resto dong. jadi ada config di awal supaya aku bisa
# pilih resto mana yang mau aku highlight di kolom nama resto pada tab
# deviasi gr dan deviasi pcs"): set code resto yang sel kolom Resto
# tab 📦 Deviasi GR / 🧩 Deviasi PCS diberi bg amber — dipilih user di
# tab ⚙️ Config (config.json key 'RestoHighlight' — list string).
# RESTORE fitur era v3.11.40 (RESTO_KHUSUS hardcode MLGPAR/BDGSEK —
# dibongkar v3.23.17 FIX-1 atas permintaan) kini DRIVEN-CONFIG:
# default kosong = tanpa highlight (identik perilaku polos v3.23.17–18).
# Pola SharedKategori: set() → SEMUA subscriber (view GR/PCS Qt)
# mengikuti (engine.resto_highlight + re-render); set() hanya memanggil
# listener saat nilai BENAR-BENAR berubah. Normalisasi: strip+upper
# (match case-insensitive — kontrak RESTO_KHUSUS lama supaya drift
# whitespace/case data tetap tertangkap).
class SharedRestoHighlight:

    def __init__(self, initial=()):
        self._vals = frozenset(
            str(v).strip().upper() for v in (initial or ())
            if str(v).strip())
        self._listeners: list[Callable] = []

    @property
    def value(self) -> frozenset:
        return self._vals

    def subscribe(self, fn: Callable):
        self._listeners.append(fn)

    def unsubscribe(self, fn: Callable) -> None:
        with contextlib.suppress(ValueError):
            self._listeners.remove(fn)

    def set(self, new_vals) -> bool:
        """Ubah set resto highlight + panggil SEMUA listener.

        Return True bila berubah. Nilai dinormalisasi strip+upper;
        elemen kosong dibuang; None/[] → frozenset() (tanpa highlight)."""
        new = frozenset(
            str(v).strip().upper() for v in (new_vals or ())
            if str(v).strip())
        if new == self._vals:
            return False
        self._vals = new
        for fn in list(self._listeners):
            with contextlib.suppress(Exception):
                fn(new)
        return True

# --- persistensi ambang ACR (settings.json — pola followup.json) ----------
# v3.9.62 — frozen-aware (app_base_dir): mode PyInstaller → folder .exe.
_SETTINGS_BASE = _app_base_dir()

# v3.23.5 — AUDIT FIX 1-h#2 (deep audit): pembacaan + penulisan
# settings.json diserialisasi & fail-safe:
#  - baca GAGAL (file ADA tapi terkunci AV/backup/korup) → simpan
#    DIBATALKAN (dulu lanjut dgn old={} → file ditimpa SATU key,
#    SEMUA key saudara hilang senyap: acr/com/saldo/cek_ringkas/
#    drastis/manual/h_preset);
#  - tmp UNIK per panggilan + cleanup saat gagal (dulu .tmp tetap
#    ter-orphan bila replace gagal);
#  - kunci module: read-modify-write PENUH di dalam kunci (AUDIT FIX
#    4c-1: dulu baca DI LUAR kunci — dua thread save key BERBEDA
#    bersamaan saling menelan key satu sama lain, senyap).
_SETTINGS_LOCK = threading.Lock()


def _settings_read_old(p) -> dict | None:
    """Baca settings.json lama. {} = file hilang (save pertama) atau
    valid; None = file ADA tapi tak terbaca → pemanggil WAJIB abort."""
    if not p.exists():
        return {}
    try:
        with open(p, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        return loaded if isinstance(loaded, dict) else {}
    except (OSError, ValueError, TypeError):
        return None


def _settings_write(p, old: dict) -> None:
    """Tulis settings atomik di bawah kunci (tmp unik + fsync + cleanup)."""
    fd, tmp_name = tempfile.mkstemp(dir=str(p.parent),
                                    prefix=p.name + ".", suffix=".tmp")
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(old, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, p)
    except OSError:
        with contextlib.suppress(OSError):
            tmp.unlink()
        raise


def acr_settings_path() -> Path:
    return _SETTINGS_BASE / "settings.json"

def load_acr_threshold(p=None) -> float:
    """Ambang tersimpan (default 80.0 bila file hilang/korup/nilai di luar
    1..200 — senyap, tidak menjatuhkan app)."""
    try:
        with open(p if p is not None else acr_settings_path(), "r", encoding="utf-8") as f:
            val = float(json.load(f).get("acr_threshold_pct", 80.0))
        return val if 1.0 <= val <= 200.0 else 80.0
    except (OSError, ValueError, TypeError, AttributeError):
        return 80.0

def save_acr_threshold(pct: float, p=None) -> None:
    """Simpan atomik (tmp → replace); kegagalan I/O senyap; key lain di
    settings.json dipertahankan (read-modify-write)."""
    if p is None:
        p = acr_settings_path()
    # v3.23.5 — AUDIT FIX 1-h#2: baca gagal → ABORT (bukan old={})
    # AUDIT FIX 4c-1 (race lost-key): baca+mutate+tulis SATU
    # kritikal-seksi — dulu baca DI LUAR kunci → dua thread save key
    # BERBEDA saling menelan key (repro audit: 146/150 lost).
    try:
        with _SETTINGS_LOCK:
            old = _settings_read_old(p)
            if old is None:
                return
            old["acr_threshold_pct"] = round(float(pct), 2)
            _settings_write(p, old)
    except (OSError, ValueError, TypeError):
        return

def load_com_ambang(p=None) -> float:
    """v3.11.12 — ambang COM Tinggi/Rendah tersimpan (default 90.0 bila
    file hilang/korup/nilai di luar 0..500 — senyap; v3.11.30 — user:
    "Default 90% aja", dulu 50.0)."""
    try:
        with open(p if p is not None else acr_settings_path(), "r", encoding="utf-8") as f:
            val = float(json.load(f).get("com_ambang_pct", 90.0))
        return val if 0.0 <= val <= 500.0 else 90.0
    except (OSError, ValueError, TypeError, AttributeError):
        return 90.0

def save_com_ambang(pct: float, p=None) -> None:
    """v3.11.12 — simpan atomik key com_ambang_pct (mirror
    save_acr_threshold: read-modify-write, key lain utuh)."""
    if p is None:
        p = acr_settings_path()
    # AUDIT FIX 1-h#2: baca gagal → ABORT; 4c-1: baca juga di kunci
    # (kritikal-seksi penuh — lihat save_acr_threshold).
    try:
        with _SETTINGS_LOCK:
            old = _settings_read_old(p)
            if old is None:
                return
            old["com_ambang_pct"] = round(float(pct), 2)
            _settings_write(p, old)
    except (OSError, ValueError, TypeError):
        return

def load_saldo_sistem_mode(p=None) -> str:
    """v3.11.40 — mode saldo sistem tersimpan (default "4217" bila file
    hilang/korup/nilai tak valid — senyap)."""
    try:
        with open(p if p is not None else acr_settings_path(), "r", encoding="utf-8") as f:
            val = str(json.load(f).get("saldo_sistem_mode", "4217"))
        return val if val in ("4217", "pivot") else "4217"
    except (OSError, ValueError, TypeError, AttributeError):
        return "4217"

def save_saldo_sistem_mode(mode: str, p=None) -> None:
    """v3.11.40 — simpan atomik key saldo_sistem_mode (mirror
    save_com_ambang: read-modify-write, key lain utuh)."""
    if p is None:
        p = acr_settings_path()
    # AUDIT FIX 1-h#2: baca gagal → ABORT; 4c-1: baca juga di kunci
    # (kritikal-seksi penuh — lihat save_acr_threshold).
    try:
        with _SETTINGS_LOCK:
            old = _settings_read_old(p)
            if old is None:
                return
            old["saldo_sistem_mode"] = str(mode)
            _settings_write(p, old)
    except (OSError, ValueError, TypeError):
        return

# v3.20.0 — persist MODE TAMPILAN KOLOM CEK 'Ringkas' (mirror
# load/save_saldo_sistem_mode — pola com_ambang_pct).
def load_cek_ringkas(p=None) -> bool:
    """Mode tampilan CEK tersimpan (v3.23.8 default False = LENGKAP —
    teks utuh per permintaan user; dulu True = Ringkas. Bila file
    hilang/korup → default senyap).
    v3.23.5 — AUDIT FIX 1-h#7: koersi ketat — nilai NON-bool (mis.
    string 'false' hasil edit manual) dulu bool('false')=True (kebalikan
    dari maksud user); kini hanya bool asli dipakai."""
    try:
        with open(p if p is not None else acr_settings_path(), "r", encoding="utf-8") as f:
            v = json.load(f).get("cek_ringkas", False)
        return v if isinstance(v, bool) else False
    except (OSError, ValueError, TypeError, AttributeError):
        return False

def save_cek_ringkas(on: bool, p=None) -> None:
    """Simpan atomik key cek_ringkas (read-modify-write, key lain di
    settings.json utuh — mirror save_com_ambang)."""
    if p is None:
        p = acr_settings_path()
    # AUDIT FIX 1-h#2: baca gagal → ABORT; 4c-1: baca juga di kunci
    # (kritikal-seksi penuh — lihat save_acr_threshold).
    try:
        with _SETTINGS_LOCK:
            old = _settings_read_old(p)
            if old is None:
                return
            old["cek_ringkas"] = bool(on)
            _settings_write(p, old)
    except (OSError, ValueError, TypeError):
        return

# v3.11.56 — U6: persist ambang Drastis/Manual (mirror com_ambang_pct).
def load_drastis_ambang(p=None) -> float:
    """Ambang Drastis % tersimpan (default 50.0 bila file hilang/korup/
    nilai di luar 5..95 — senyap; 50 = perilaku hardcoded lama)."""
    try:
        with open(p if p is not None else acr_settings_path(), "r", encoding="utf-8") as f:
            val = float(json.load(f).get("drastis_ambang_pct", 50.0))
        return val if 5.0 <= val <= 95.0 else 50.0
    except (OSError, ValueError, TypeError, AttributeError):
        return 50.0

def save_drastis_ambang(pct: float, p=None) -> None:
    """Simpan atomik key drastis_ambang_pct (mirror save_com_ambang)."""
    if p is None:
        p = acr_settings_path()
    # AUDIT FIX 1-h#2: baca gagal → ABORT; 4c-1: baca juga di kunci
    # (kritikal-seksi penuh — lihat save_acr_threshold).
    try:
        with _SETTINGS_LOCK:
            old = _settings_read_old(p)
            if old is None:
                return
            old["drastis_ambang_pct"] = round(float(pct), 2)
            _settings_write(p, old)
    except (OSError, ValueError, TypeError):
        return

def load_manual_ambang(p=None) -> float:
    """Ambang Hitung Manual (rasio) tersimpan (default 1.3 bila file
    hilang/korup/nilai di luar 1.05..5.0 — senyap; 1.3 = ambang sel Y1
    sheet user, perilaku hardcoded lama)."""
    try:
        with open(p if p is not None else acr_settings_path(), "r", encoding="utf-8") as f:
            val = float(json.load(f).get("manual_ambang_ratio", 1.3))
        return val if 1.05 <= val <= 5.0 else 1.3
    except (OSError, ValueError, TypeError, AttributeError):
        return 1.3

def save_manual_ambang(val: float, p=None) -> None:
    """Simpan atomik key manual_ambang_ratio (mirror save_com_ambang)."""
    if p is None:
        p = acr_settings_path()
    # AUDIT FIX 1-h#2: baca gagal → ABORT; 4c-1: baca juga di kunci
    # (kritikal-seksi penuh — lihat save_acr_threshold).
    try:
        with _SETTINGS_LOCK:
            old = _settings_read_old(p)
            if old is None:
                return
            old["manual_ambang_ratio"] = round(float(val), 2)
            _settings_write(p, old)
    except (OSError, ValueError, TypeError):
        return

# v3.11.56 — PRE-SET PRA-PIPELINE: Tanggal H yang di-set user SEBELUM
# pipeline (supaya render pertama langsung pakai H itu — tanpa re-render
# kedua). None = auto (deteksi hari-standar + snap data — perilaku lama).
def load_h_preset(p=None):
    """int 1..31 tersimpan, atau None (auto — default)."""
    try:
        with open(p if p is not None else acr_settings_path(), "r", encoding="utf-8") as f:
            val = json.load(f).get("h_preset")
        if val is None:
            return None
        if isinstance(val, bool) or not isinstance(val, int):
            return None
        return val if 1 <= val <= 31 else None
    except (OSError, ValueError, TypeError, AttributeError):
        return None

def save_h_preset(h, p=None):
    """Simpan key h_preset (int 1..31 atau None = auto — key DIHAPUS
    supaya file settings bersih; mirror pola atomic)."""
    if p is None:
        p = acr_settings_path()
    # AUDIT FIX 1-h#2: baca gagal → ABORT; 4c-1: baca juga di kunci
    # (kritikal-seksi penuh — lihat save_acr_threshold).
    try:
        with _SETTINGS_LOCK:
            old = _settings_read_old(p)
            if old is None:
                return
            if h is None:
                old.pop("h_preset", None)
            else:
                old["h_preset"] = int(h)
            _settings_write(p, old)
    except (OSError, ValueError, TypeError):
        return


