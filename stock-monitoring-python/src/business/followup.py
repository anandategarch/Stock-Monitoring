"""
followup.py — Store daftar follow-up baris anomali (centang ✓ di tab
DEVIASI GR / PCS / LAPORAN DEVIASI): SNAPSHOT nilai saat dicentang,
tidak ikut filter/TANGGAL H aktif; persist followup.json (+backup .bad
utk file korup, flag last_recovery / last_save_error).

- row_fingerprint(row) = md5 identitas baris — 9 field di-join "|":
  Asal · Resto · Barang · Satuan · H · SO · Sistem · Deviasi · CEK
  (tiap part di-escape; stabil lintas sesi).
- SNAPSHOT_FIELDS = asal · resto · barang · satuan · aktif · h · so ·
  sistem · deviasi · cek · so_m2/so_m1/so_p1/so_p2 (SO tanggal H±2) ·
  loss_bom · barang_app/resto_app (nama versi APP baris KOMPARASI).
- FollowUpStore: dict {fp: snapshot} + status resolved (PIC · Cek FU ·
  Selisih · Selisih Deviasi · ts) — persist followup_resolved.json.
- auto_resolve_pending(append1_df) — dipanggil app pasca-pipeline:
  baris DEVIASI GR/PCS MENUNGGU yang deviasinya tidak ada lagi di
  data revisi → AUTO-DONE (PIC "AUTO" + auto_reason); deviasi masih
  ≠ 0 tetap MENUNGGU; entri resolved lain tak disentuh. v3.11.59 —
  kunci pasangan DINORMALISASI kedua sisi (Bug 2) + jalur dev==0
  kini bersyarat BASIS KONSISTEN: sistem snapshot harus = running
  saldo revisi di H (Bug 1 — snapshot mode 42.17 tidak lagi
  auto-done palsu). v3.23.27 — ROUTE "SALDO SO BERBEDA" (saldo SO
  1.SO tanggal YANG SAMA jendela H±2 berbeda dari snapshot →
  SELESAI). v3.23.51 — ROUTE "SO BARU SETELAH JENDELA" (saldo SO
  baru tanggal d ≥ h+3 — hitung mingguan berikutnya — BERBEDA dari
  snapshot so kolom T → SELESAI; menutup celah alur mingguan yang
  membuat route v3.23.27 tak pernah terpicu).
- export_xlsx(path) → sheet "FOLLOW UP": kolom BERHENTI di Keterangan
  (Resto · Nama Barang · SO tanggal H−2..H+2 · Sistem · Deviasi ·
  Nominal · Loss Surplus to BOM · Keterangan) + number-format
  "#,##0;[Red](#,##0)", persen "0.00%;[Red](0.00%)" dan Rp
  '"Rp "#,##0;[Red]("Rp "#,##0)'; tulis atomik.
- import_xlsx(path) (v3.12.2) — PEMULIHAN: baca kembali file EXPORT
  (format sama persis) → snapshot dibangun ulang & MERGE ke daftar
  (dedup soft-key + idempoten; user: "ada opsi import Follow up misal
  follow up kemarin terhapus"). notify_changed() = pintu listener utk
  pemanggil main-thread (impor bermutasi di thread worker).
- Modul murni — tanpa Tk saat import (dialog pemulihan lazy, GUI saja).
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import tempfile
import threading
from datetime import datetime
from pathlib import Path

import pandas as pd

from ..config import app_base_dir as _app_base_dir  # v3.9.62 — frozen-aware

# v3.11.59 — FIX BUG 2 (MED): normalisasi kunci pasangan dari pipeline
# helpers (barang: upper + rapat spasi ganda; resto: upper + segmen
# setelah titik TERAKHIR) — dipakai auto_resolve_pending supaya snapshot
# LAMA (pra-v3.11.10) ber-ejaan asli ('Ayam Broiler' / 'Resto A') tetap
# cocok dgn data revisi KANONIK ('AYAM BROILER' / 'RESTO A'). Versi
# _series = varian vektor (factorize) utk frame besar — paritas per-
# elemen identik dgn versi skalar.
from ..pipeline.helpers import (
    norm_nama_barang_key,
    norm_nama_barang_key_series,
    norm_nama_resto_key,
    norm_nama_resto_key_series,
)

# v3.23.48 — NARASI CERDAS EXPORT (lapisan analisis tambahan di atas
# snapshot; import di top-level aman — module murni pandas, tak ada
# dependensi UI/Qt).
from .followup_narasi import NarasiExportContext

_LOG = logging.getLogger("stock_monitoring.followup")

# Snapshot row keys (persis kolom tabel Follow Up, tanpa ✓/status TL).
# v3.9.6 (permintaan user: "format Follow UP seperti file sample" — sheet
# Follow UP workbook asli user): snapshot diperluas — SO per tanggal
# (H-2..H+2) + Loss Surplus to BOM (= Dev to BOM% tab Deviasi).
SNAPSHOT_FIELDS = [
    "asal", "resto", "barang", "satuan", "aktif", "h",
    "so", "sistem", "deviasi", "cek",
    "so_m2", "so_m1", "so_p1", "so_p2", "loss_bom",
    # v3.9.54 (audit 8-a P1-3) — nama versi APP baris asal KOMPARASI
    # ('resto' snap = bentuk pendek ternormalisasi, 'barang' = nama FILE
    # → popup detail exact-match data app = 0 baris / popup KOSONG).
    # Snap lama tanpa field ini → fallback 'barang'/'resto' (perilaku
    # lama). TIDAK mengubah fingerprint (row_fingerprint md5 9 field).
    "barang_app", "resto_app",
]
# Kolom tanggal SO di tabel/export (posisi H relatif — heading dinamis
# menampilkan angka tanggal, mis. H=25 → 23/24/25/26/27)
DATE_COL_IDS = ["T-2", "T-1", "T", "T+1", "T+2"]

# Kolom serah-terima FU (diisi petugas follow-up di TABEL UI app) —
# mengikuti sheet Follow UP file sample: SO · DEVIASI · Selisih ·
# Selisih Deviasi · Cek FU (+ PIC utk pelacakan app).
# v3.11.4 — TIDAK lagi ikut EXPORT (user: "Setelah kolom keterangan
# kapus aja" — export berhenti di Keterangan); v3.23.3 — dead code
# dihapus (kolom kerja FU tabel pun sudah tak memakainya).

# Nama kolom sheet FOLLOW UP (export) — urutan PERSIS sheet Follow UP
# file sample user: Resto · Nama Barang · [SO tgl H-2..H+2] · Sistem ·
# Deviasi · Nominal · Loss Surplus to BOM · Keterangan.
# v3.11.4 — BERHENTI di Keterangan (user: "Setelah kolom keterangan
# kapus aja"): kolom kerja FU + pelacakan app DIHAPUS dari export.
# v3.23.14 — kolom Nominal DISISIPKAN TEPAT KANAN Deviasi (user:
# "pada tab follow up bisa gak ditambahkan nominal juga") — nilai
# mentah + number-format Rp; masih SEBELUM Keterangan (kontrak
# "berhenti di Keterangan" tetap).
EXPORT_COLS = [
    "Resto", "Nama Barang",
] + DATE_COL_IDS + [
    "Sistem", "Deviasi", "Nominal", "Loss Surplus to BOM",
    "Keterangan",
]

# v3.11.4 — number-format export (user: "kolom 23 24 25 26 27 Sistem
# Deviasi pakai separator , dan tanpa desimal. kolom Loss Surplus to BOM
# pakai persen"): nilai mentah ditulis apa adanya + format tampil — pola
# export v3.11.2/3 (minus merah kurung via number-format Excel [Red],
# bukan objek Font per sel).
_INT_NUMFMT = "#,##0;[Red](#,##0)"
_PCT_NUMFMT = "0.00%;[Red](0.00%)"
# v3.23.14 — kolom Nominal (parity v3.9.51 "Semua data nominal diberi
# format Currency Rp"; tanpa desimal — konsisten preferensi export
# v3.11.4 "separator , dan tanpa desimal").
_RP_NUMFMT = '"Rp "#,##0;[Red]("Rp "#,##0)'


def fu_nominal_value(snap, harga_map, konversi_map):
    """v3.23.14 — Nominal Rp satu baris follow-up = Harga 41.09
    (dinormalkan ke satuan pasangan via ``lookup_harga_pair``
    nominal_common — PERSIS rumus kolom Nominal tab 📦/🧩 Deviasi
    GR/PCS) × deviasi snapshot.

    Float | None: None = tak terhitung (deviasi kosong / barang tanpa
    harga 41.09 / satuan tak terkonversi); 0.0 bila deviasi persis 0
    (semantik v3.9.38 — tanpa lookup harga). Dipakai render tabel
    (engine ``_fu_nominal``), export, dan popup filter — dihitung dari
    PETA HARGA AKTIF per pemanggilan (baris lama followup.json pun
    langsung kebagian nominal saat harga dimuat).
    """
    from .nominal_common import lookup_harga_pair  # lazy — hindari beban import modul saat load followup.py

    dev = snap.get("deviasi")
    if dev is None or (isinstance(dev, float) and pd.isna(dev)):
        return None
    try:
        dev_f = float(dev)
    except (TypeError, ValueError):
        return None
    if pd.isna(dev_f):
        return None
    if dev_f == 0.0:
        return 0.0
    harga = lookup_harga_pair(harga_map, konversi_map,
                              snap.get("barang", ""),
                              snap.get("satuan", ""))[0]
    if harga is None:
        return None
    return float(harga) * dev_f

# Pergeseran kolom tanggal relatif H (T-2 → h−2 … T+2 → h+2)
DATE_COL_OFFSETS = dict(zip(DATE_COL_IDS, (-2, -1, 0, 1, 2)))

# v3.23.27 — jendela tanggal saldo SO utk ROUTE "SALDO SO BERBEDA"
# auto_resolve_pending: (label kolom follow-up, offset dari H, field
# snapshot) — label parity DATE_COL_IDS; field bagian SNAPSHOT_FIELDS.
# Dipakai _so_window_changes: bandingkan SALDO SO (baris 1.SO rekap
# Deviasi Weekly) revisi vs snapshot pada H-2..H+2.
_SO_WINDOW_FIELDS = (
    ("T-2", -2, "so_m2"),
    ("T-1", -1, "so_m1"),
    ("T", 0, "so"),
    ("T+1", 1, "so_p1"),
    ("T+2", 2, "so_p2"),
)


def _closing_so_key(df) -> int | None:
    """v3.11.59 — FIX BUG 4 (LOW): kunci PENUTUPAN bulan lalu = Tanggal
    NEGATIF TERKECIL yang punya baris JENIS "1.SO" (mirror _closing_key
    deviasi_view v3.11.1: rekap lalu bernomor −25..−31 → penutupan =
    −30/−31, hari TERAKHIR bulan lalu yang tercatat SO). Dipakai label
    heading kolom tanggal follow-up (view + export). None = data
    kosong / tanpa baris bulan-lalu → pemanggil pakai fallback "lalu"."""
    try:
        if df is None or getattr(df, "empty", True):
            return None
        t = pd.to_numeric(df["Tanggal"], errors="coerce")
        neg = t[(df["JENIS"].astype(str).str.strip() == "1.SO") & (t < 0)]
        neg = neg.dropna()
        return int(neg.min()) if len(neg) else None
    except Exception:
        return None  # kolom hilang / tipe aneh → label fallback (jujur)


def _date_heading_label(h_ref: int, offset: int, closing_key) -> str:
    """v3.11.59 — FIX BUG 4 (LOW): label heading SATU kolom tanggal
    (offset −2..+2 relatif H). Dulu `h_ref + offset` mentah → di H=1
    muncul label "−1"/"0" yang MENYESATKAN: kolom "0" berisi saldo
    PENUTUPAN bulan lalu (tanggal 25-31 lalu), bukan "tanggal 0".
    Pemetaan kini mirror _day_key deviasi_view + konvensi header
    "25•" pivot_view (• = bulan lalu):
    - raw ≥ 1        → angka tanggal bulan berjalan ("23".."27");
    - raw = 0        → tanggal PENUTUPAN (kunci negatif terkecil
                       ber-baris 1.SO, mis. −31 → "31•");
    - raw ≤ −1       → satu hari SEBELUM penutupan dst (−31 → "30•");
    - tanpa data SO bulan-lalu → "lalu" (jujur generik, BUKAN "0"/
      "−1" yang menyesatkan).
    Sort/filter kolom tak tersentuh — label heading murni display
    (parser sort membaca NILAI sel, bukan heading)."""
    raw = int(h_ref) + int(offset)
    if raw >= 1:
        return str(raw)
    if closing_key is None:
        return "lalu"
    day = abs(int(closing_key)) + raw   # 0 → penutupan; −1 → sebelumnya
    return f"{day}•" if day >= 1 else "lalu"


def _date_heading_labels(h_ref, closing_key) -> dict:
    """v3.11.59 — FIX BUG 4: label heading SEMUA kolom tanggal →
    {"T-2": …, "T-1": …, "T": …, "T+1": …, "T+2": …} (dipakai view
    _refresh_date_headings + export_xlsx supaya dua tempat konsisten)."""
    return {cid: _date_heading_label(h_ref, off, closing_key)
            for cid, off in DATE_COL_OFFSETS.items()}


CHECK_ON, CHECK_OFF = "☑", "☐"

# FIX 6d1-04 (audit 6-d1 LOW) — 7 label anomali CEK KANONIK (mirror
# deviasi_view._CEK_CHECK_LABELS — READ ONLY, jangan uba dua-duanya
# sekaligus tanpa koordinasi): snapshot 'cek' baris asal DEVIASI dapat
# berisi segmen ANALISA lalu→kini ('Berubah Arah' / 'Peningkatan
# Tertinggi +p%' / 'Penurunan Tertinggi -p%') bila baris TIDAK ber-label
# anomali — footer CEK tab Deviasi tidak menghitungnya sbg anomali.
# Display Follow Up menandainya 'Analisa: …' supaya dua tab konsisten
# (bukan tertukar dgn label anomali).
# v3.13.0 — mirror _CEK_CHECK_LABELS deviasi_view (12 label kanonik;
# label LAMA "Kosong/Non Aktif" dipertahankan utk entri followup.json
# persisten era sebelum pecah — display tetap apa adanya).
# v3.20.0 — sinkron penuh dgn deviasi_view (14 label): +"Shift Deviasi"
# (kelalaian sinkron sejak v3.18.1 — label tampil apa adanya, tak
# berdampak fungsional, kini eksplisit) & +"Tanpa Sistem" (Saldo SO
# rekap ADA · saldo sistem 42.17 TIDAK).
_CEK_CANONICAL_LABELS = (
    "Promix 04", "RI Balancing", "Tanpa Sistem", "Kosong (AKTIF)",
    "Non Aktif (Masih Stok)", "Beda Tanggal", "Hitung Manual",
    "Hilang dari Pencatatan", "Turun Drastis",
    "Turun Drastis (SO Tidak Diinput)", "Naik Drastis", "Shift Deviasi",
    "ACR to BOM", "BOM 0", "Kosong/Non Aktif",
)
# v3.13.0 — label analisa di-RENAME basis Qty ("Peningkatan/Penurunan
# Qty" — deviasi_view.ANALISA_*_TXT); prefix LAMA tetap dikenali
# supaya entri persisten/export lama tetap berprefiks 'Analisa: '
# (back-compat dua arah — roundtrip impor v3.12.2 tak patah).
_ANALISA_PREFIXES = ("Berubah Arah", "Peningkatan Tertinggi",
                     "Penurunan Tertinggi", "Peningkatan Qty",
                     "Penurunan Qty")


def _cek_display_text(v) -> str:
    """FIX 6d1-04 — teks kolom Keterangan (CEK) Follow Up: label
    kanonik tampil apa adanya; segmen ANALISA diberi prefiks
    'Analisa: ' (baris tsb BUKAN anomali CEK — definisi footer/popup
    tab Deviasi); label lain (status LAPORAN-COM: MINUS / > MEDIAN /
    MINUS + > MEDIAN) tetap apa adanya — konsisten dgn tab asalnya."""
    t = str(v or "").strip()
    if not t:
        return "-"
    if t in _CEK_CANONICAL_LABELS:
        return t
    if t.startswith(_ANALISA_PREFIXES):
        return f"Analisa: {t}"
    return t


def _cek_from_export(v) -> str:
    """v3.12.2 — INVERSE ``_cek_display_text`` utk IMPOR: label kolom
    Keterangan file EXPORT → snapshot 'cek' MENTAH ('-' (tampilan kosong
    export) → ''; prefiks 'Analisa: ' dibuang (export menambahkannya);
    label kanonik/apa adanya tetap). Roundtrip bersih: cek mentah →
    export (``_cek_display_text``) → impor → cek mentah kembali.

    v3.23.48 — NARASI EXPORT dibuang saat impor: sejak v3.23.48 kolom
    Keterangan = "<label CEK> — <narasi analisis>" (narasi cerdas per
    kondisi). Parser memotong pada PEMISAH ' — ' (em-dash ber-spasi —
    label kanonik/segmen Analisa TIDAK pernah memuat urutan itu)
    supaya cek hasil impor == label ASLI: fingerprint md5 9-field
    (ikut field cek) tetap stabil & impor file sama dua kali tetap
    idempoten (soft-key cek tak ternoda narasi). File EXPORT lama tanpa
    narasi tak memuat ' — ' → perilaku identik.
    """
    t = str(v or "").strip()
    if " — " in t:
        t = t.split(" — ", 1)[0].strip()
    if t in ("", "-", "—"):
        return ""
    if t.startswith("Analisa: "):
        return t[len("Analisa: "):]
    return t


def _import_cell(v):
    """v3.12.2 — nilai sel file impor → tipe python murni: None → '';
    angka (int/float, NON-bool) apa adanya (openpyxl membaca nilai MENTAH
    — number-format hanya tampilan); teks di-strip; bool/datetime → str
    (bukan data numerik sah)."""
    if v is None:
        return ""
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, (int, float)):
        return v
    s = str(v).strip()
    return s if s else ""

# Path (dynamis — pola config.json di app.py)
# v3.9.62 — frozen-aware (app_base_dir): mode PyInstaller → folder .exe.
_BASE = _app_base_dir()


def followup_path() -> Path:
    return _BASE / "followup.json"


def resolved_path() -> Path:
    return _BASE / "followup_resolved.json"


def _norm_num(v) -> str:
    """Normalisasi angka utk fingerprint: 5 == 5.0 == '5.0' → '5'."""
    try:
        f = float(v)
        if f == int(f):
            return str(int(f))
        return repr(round(f, 6))
    except (TypeError, ValueError):
        return "" if v is None else str(v).strip()


def _pyval(v):
    """Konversi nilai snapshot → tipe Python murni (numpy int64/float64
    → int/float; pd.NA → None) supaya JSON-serializable.

    v3.23.5 — AUDIT FIX 1-h#6: NaN/inf (float non-finite) → "" — token
    telanjang 'NaN' BUKAN JSON RFC-8259 (Python membulatkan
    json.loads-nya sendiri, tool ketat menolak file)."""
    if v is None:
        return ""
    if v is pd.NA:
        return ""
    item = getattr(v, "item", None)   # numpy scalar / pd.Timestamp
    if callable(item):
        try:
            v = v.item()
        except Exception:
            pass
    if isinstance(v, float) and not math.isfinite(v):
        return ""
    if isinstance(v, (str, int, float, bool)):
        return v
    return str(v)


def row_fingerprint(row: dict) -> str:
    """md5 identitas baris (stabil lintas sesi).

    v3.9.69 — hardening (audit eksternal ke-2, risiko rendah): tiap part
    di-ESCAPE dulu (``\\`` → ``\\\\``, ``|`` → ``\\|``) sebelum di-join —
    menutup bentrok teoretis "A|B"+"C" ≡ "A"+"B|C" (nilai memuat pipe).
    BACKWARD-COMPAT: utk data bebas-pipe (semua data nyata saat ini —
    audit: "belum terbukti di data sekarang") hash TIDAK berubah sama
    sekali, jadi followup.json lama tetap cocok; hash berubah HANYA utk
    nilai yang memang ber-pipe (yang dulu ambigu sejak awal)."""
    def _esc(v: str) -> str:
        return v.replace("\\", "\\\\").replace("|", "\\|")

    parts = [
        _esc(str(row.get("asal", "") or "").strip()),
        _esc(str(row.get("resto", "") or "").strip()),
        _esc(str(row.get("barang", "") or "").strip()),
        _esc(str(row.get("satuan", "") or "").strip()),
        _esc(_norm_num(row.get("h"))),
        _esc(_norm_num(row.get("so"))),
        _esc(_norm_num(row.get("sistem"))),
        _esc(_norm_num(row.get("deviasi"))),
        _esc(str(row.get("cek", "") or "").strip()),
    ]
    key = "|".join(parts)
    return hashlib.md5(key.encode("utf-8", "surrogatepass")).hexdigest()


def _backup_corrupt(p: Path) -> None:
    """File korup di-rename .bad (tidak hilang) — pola Waste."""
    try:
        os.replace(p, p.with_suffix(p.suffix + ".bad"))
    except OSError:
        pass


def _notify_recovery(store, p: Path, reason: str) -> None:
    """v3.9.59 — FIX 2f-07 (audit 2-f MED): pulihan file korup kini
    TERLIHAT oleh user (dulu SENYAP: file di-rename .bad + daftar mulai
    kosong tanpa pesan — _LOG.warning jatuh ke stderr yang dibuang
    pythonw/MULAI.bat, user kehilangan seluruh daftar follow-up tanpa
    tahu cadangan .bad ada).

    Tiga kanal (aman utk jalur headless/test — tanpa root Tk dialog
    TIDAK pernah dicoba):
    1. ``store.last_recovery`` = pesan ringkas — view/app (listener
       v3.9.42) bisa men-surface flash status (API utk view).
    2. print [WARNING] — stdout app dialihkan ke log internal tab 🚀
       Proses (pola save-gagal followup v3.9.42).
    3. messagebox showwarning HANYA bila root Tk default hidup (mode
       GUI; dibungkus try — store bisa dibuat sebelum mainloop/di
       thread non-main)."""
    bad = str(p) + ".bad"
    msg = (f"File {p.name} rusak ({reason}). Cadangan: {bad}. "
           "Daftar dimulai kosong.")
    if store is not None:
        store.last_recovery = msg
    print(f"[WARNING] followup: {msg}")
    try:
        import tkinter as tk
    except ImportError:
        return  # Tk tak tersedia (jalur headless) — cukup flag + log
    if getattr(tk, "_default_root", None) is None:
        return  # tanpa root default (test headless) — JANGAN dialog
    try:
        from tkinter import messagebox
        messagebox.showwarning("Follow-Up Rusak", msg)
    except (tk.TclError, RuntimeError):
        _LOG.debug("dialog followup-rusak gagal (non-main thread?)",
                   exc_info=True)


# v3.23.5 — AUDIT FIX 1-h#1 (deep audit): kunci tulis SERI + nama tmp
# UNIK per panggilan. Dulu: satu nama tmp tetap (.tmp) utk SEMUA thread
# — import_xlsx (worker thread) & toggle ✓ (main thread) bersamaan:
# os.replace thread B memindahkan tmp saat handle thread A masih menulis
# → tulisan A mendarat di followup.json LIVE yang korup (repro 2-thread
# ×300 ronde: 227 korup). Lock + tmp unik (mkstemp) + fsync sebelum
# replace = write-write race aman.
_SAVE_LOCK = threading.Lock()


def _atomic_save(path: Path, data: dict) -> bool:
    tmp = None
    try:
        with _SAVE_LOCK:
            fd, tmp_name = tempfile.mkstemp(
                dir=str(path.parent), prefix=path.name + ".",
                suffix=".tmp")
            tmp = Path(tmp_name)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
            tmp = None            # sukses — jangan dihapus di finally
        return True
    except OSError as e:
        _LOG.warning("gagal simpan %s: %s", path.name, e)
        return False
    finally:
        if tmp is not None:
            try:
                tmp.unlink()
            except OSError:
                pass


class FollowUpStore:
    """Store follow-up: snapshot baris tercentang + status tindak lanjut."""

    def __init__(self):
        self.rows: dict[str, dict] = {}      # fp → snapshot
        self.resolved: dict[str, dict] = {}  # fp → {PIC, KATEGORI, TINDAKAN, ts}
        self._listeners: list = []
        # v3.9.59 — FIX 2f-07: pesan pulihan file korup TERAKHIR (None =
        # tak ada) — dibaca view/app utk flash status (lihat
        # _notify_recovery).
        self.last_recovery: str | None = None
        # v3.9.59 — FIX 2f-08: pesan gagal persist TERAKHIR (None = sehat)
        # — dibaca view/listener setelah toggle/clear (lihat toggle).
        self.last_save_error: str | None = None
        # v3.9.72 — FIX 3 (task 2-b): mode TANGGUH penulisan JSON. Toggle
        # ✓ di tab Follow Up memicu 2 tulis file SINKRON di UI thread
        # (followup.json + followup_resolved.json); rapid toggle = badai
        # I/O disk. View memasang mode ini SEKITAR toggle-nya sendiri lalu
        # menjadwalkan SATU flush debounce 200ms (after) — default tetap
        # SINKRON (toggle dari tab lain / pemanggil test tak berubah).
        self._defer_saves = False
        self._dirty_saves = False
        self.load()

    # -- sinkronisasi UI ------------------------------------------------------
    def add_listener(self, cb) -> None:
        """cb(store) dipanggil setiap perubahan (toggle/clear)."""
        if cb not in self._listeners:
            self._listeners.append(cb)

    def remove_listener(self, fn) -> None:
        """v3.9.42 — audit 61-c/61-d (F5 P3): lepas listener (defensif,
        idempoten — fn yang tak terdaftar diabaikan senyap). Store hanya
        punya add_listener: view yang di-destroy / direbuild tidak bisa
        berhenti berlangganan → callback _notify mendarat di widget mati
        (traceback noise) + listener menumpuk seumur app. API disiapkan
        utk dipakai view pemanggil add_listener saat teardown (dipanggil
        di deviasi_view / komparasi_deviasi_view — dikerjakan pusat).

        (v3.9.33 48-e FIX 11 memakai guard winfo_exists di sisi view —
        remove_listener memberi akar fix, keduanya kompatibel.)"""
        try:
            self._listeners.remove(fn)
        except ValueError:
            pass  # fn memang tak terdaftar (defensif)

    def _notify(self):
        for cb in list(self._listeners):
            try:
                cb(self)
            except Exception:
                pass

    # -- query ------------------------------------------------------------------
    def has(self, fp: str) -> bool:
        return fp in self.rows

    def __len__(self) -> int:
        return len(self.rows)

    def resolved_count(self) -> int:
        return sum(1 for fp in self.rows if fp in self.resolved)

    # -- mutasi -------------------------------------------------------------------
    def set_defer_saves(self, enabled: bool) -> None:
        """v3.9.72 — FIX 3 (task 2-b): aktif/nonaktif mode TANGGUH
        penulisan JSON (dipakai view Follow Up sekitar toggle ✓-nya
        sendiri). Saat aktif, _persist_* hanya MENANDAI dirty — penulisan
        dicatat utk SATU flush gabungan via flush_saves() (debounce
        after(200ms) milik view). Default nonaktif = perilaku lama
        (sinkron) — toggle dari tab lain / pemanggil programatik / test
        tak berubah."""
        self._defer_saves = bool(enabled)

    def flush_saves(self) -> None:
        """v3.9.72 — FIX 3: tulis followup.json + followup_resolved.json
        SEKARANG bila ada perubahan tertunda (dipanggil debounce view /
        teardown view). Gagal → flag ``last_save_error`` + [WARNING]
        (pola toggle v3.9.42/2f-08 — view men-surface flash status)."""
        if not self._dirty_saves:
            return
        self._dirty_saves = False
        ok = self.save()
        ok_r = self.save_resolved()
        self.last_save_error = None if (ok and ok_r) else (
            "gagal menyimpan status followup (file terkunci/disk?) "
            "— perubahan hanya di memori")
        if self.last_save_error:
            print(f"[WARNING] followup: {self.last_save_error}")

    def _persist_rows(self) -> bool:
        """v3.9.72 — FIX 3: satu pintu penulisan rows — sinkron default;
        mode defer = tandai dirty (flush via flush_saves, hasil optimistik
        True — kegagalan dilaporkan saat flush)."""
        if self._defer_saves:
            self._dirty_saves = True
            return True
        return self.save()

    def _persist_resolved(self) -> bool:
        """v3.9.72 — FIX 3: idem _persist_rows utk followup_resolved.json."""
        if self._defer_saves:
            self._dirty_saves = True
            return True
        return self.save_resolved()

    def toggle(self, fp: str, row: dict) -> bool:
        """Tambah/hapus baris. Return True bila kini TERDAFTAR.

        v3.9.42 — audit 61-c/61-d (F5 P3): hasil save()/save_resolved()
        dulu DIABAIKAN — persist gagal (file terkunci / disk penuh)
        senyap: user yakin baris ter-uncheck padahal restart
        mengembalikannya. Kini gagal → print [WARNING] (stdout app
        dialihkan ke log internal; JANGAN messagebox — context bisa
        bukan main thread). Perubahan tetap di memori (degrade soft).
        v3.9.59 — FIX 2f-08: gagal juga men-set flag
        ``self.last_save_error`` SEBELUM _notify() supaya view yang
        mendengarkan store bisa men-surface flash status di tempat
        user mencentang (log tab Proses saja terlalu jauh)."""
        if fp in self.rows:
            del self.rows[fp]
            # v3.9.33 — AUDIT FIX (48-e FIX 9): resolved dihapus dari
            # memori tapi TIDAK ditulis ke followup_resolved.json → fp
            # orphan tetap hidup di file dan muncul lagi setelah restart.
            # Simpan sekarang (baris yang ditambah ulang mulai bersih).
            self.resolved.pop(fp, None)
            # v3.9.72 — FIX 3: _persist_* = sinkron default / defer bila
            # view Follow Up sedang mode tangguh (debounce 200ms).
            ok_resolved = self._persist_resolved()
            ok = self._persist_rows()
            self.last_save_error = None if (ok and ok_resolved) else (
                "gagal menyimpan status followup (file terkunci/disk?) "
                "— perubahan hanya di memori")
            self._notify()
            if self.last_save_error:
                print(f"[WARNING] followup: {self.last_save_error}")
            return False
        snap = {k: _pyval(row.get(k, "")) for k in SNAPSHOT_FIELDS}
        snap["fp"] = fp
        snap["added_at"] = datetime.now().isoformat(timespec="seconds")
        self.rows[fp] = snap
        # v3.23.41 — FIX BUG 4 (P2): cabang tambah dulu TIDAK
        # membersihkan resolved — bila followup_resolved.json tidak
        # sinkron dgn followup.json (proses terhenti di antara dua
        # _atomic_save terpisah) fp orphan tetap hidup di memori →
        # baris yang ditambahkan kembali LANGSUNG berstatus SELESAI
        # (warisan status basi). Baris tambah-ulang mulai BERSIH.
        ok_resolved = True
        if fp in self.resolved:
            self.resolved.pop(fp, None)
            ok_resolved = self._persist_resolved()
        # v3.9.72 — FIX 3: idem jalur hapus (satu pintu _persist_*).
        ok = self._persist_rows()
        self.last_save_error = None if (ok and ok_resolved) else (
            "gagal menyimpan status followup (file terkunci/disk?) "
            "— perubahan hanya di memori")
        self._notify()
        if self.last_save_error:
            print(f"[WARNING] followup: {self.last_save_error}")
        return True

    def clear(self) -> None:
        # v3.23.41 — FIX BUG 4 (P2): dulu berhenti cepat bila rows
        # kosong MESKI resolved masih berisi orphan (file resolved tak
        # sinkron) → followup_resolved.json tidak pernah dibersihkan
        # dan orphan dihidupkan lagi oleh toggle() berikutnya. Guard
        # kini memeriksa KEDUA sisi.
        if not self.rows and not self.resolved:
            return
        self.rows.clear()
        self.resolved.clear()
        # v3.9.42 — audit 61-c/61-d (F5 P3): pola toggle — hasil save tidak
        # diabaikan (gagal persist → [WARNING], lihat toggle).
        # v3.9.59 — FIX 2f-08: + flag last_save_error utk view (lihat toggle).
        ok = self.save()
        ok_r = self.save_resolved()
        self.last_save_error = None if (ok and ok_r) else (
            "gagal menyimpan status followup (file terkunci/disk?) "
            "— perubahan hanya di memori")
        self._notify()
        if self.last_save_error:
            print(f"[WARNING] followup: {self.last_save_error}")

    # -- v3.11.6 — AUTO-DONE saat file source direvisi ----------------------
    def auto_resolve_pending(self, append1_df) -> list:
        """Tandai SELESAI (auto-done) baris follow-up DEVIASI GR/PCS yang
        deviasinya TIDAK ADA LAGI di data revisi (user: "bisa gak misal
        aku udah klik data hingga masuk ke follow up kemudian file source
        nya aku revisi. Otomatis di follow nya udah status done").

        Sumber kebenaran = append1_df pipeline BARU (kolom Nama Barang /
        NAMA RESTO / Tanggal / JENIS / NILAI — baris JENIS "3.DEVIASI"
        adalah Deviasi = SO−SA per pasangan per tanggal, persis kolom
        Deviasi tab 📦/🧩). Per baris follow-up BERSTATUS MENUNGGU dengan
        asal DEVIASI GR/PCS — v3.23.27: RADAR kini ikut diproses
        (snapshot so/so_m* RADAR dibangun radar_engine dari baris 1.SO
        append1 — basis SAMA; nilai "" (tanggal tak tercatat) di-skip
        _so_window_changes, bukan dihitung 0); LAPORAN-COM/KOMPARASI
        (basis COM, bukan pasangan-tanggal 1.SO) & IMPORT tetap tak
        diproses:
        1. pasangan (resto, barang) HILANG total dari data revisi
           → SELESAI "pasangan tidak ada lagi di data";
        2. pasangan ada tapi TANPA baris 3.DEVIASI → SELESAI "tanpa
           baris deviasi";
        3. H snapshot ADA di data: Deviasi(H) == 0 → SELESAI "deviasi
           H kini 0" (v3.11.59 — HANYA bila BASIS KONSISTEN, lihat
           catatan Bug 1 di bawah); ≠ 0 → TETAP MENUNGGU (anomali
           masih ada);
        4. H tak tercakup data (rentang bergeser): SELESAI hanya bila
           SEMUA deviasi pasangan itu 0; ada yang ≠ 0 → TETAP MENUNGGU
           (konservatif — tak bisa diverifikasi, jangan salah tandai).
        5. v3.23.27 — ROUTE "SALDO SO BERBEDA" (user: "selesai dalam
           arti misal nilai saldo so pada folder deviasi weekly berbeda
           itu sudah bisa dianggap selesai"): saldo SO (baris 1.SO rekap
           Deviasi Weekly — basis SAMA kedua sisi, BUKAN Sistem yang
           bisa ber-basis 42.17) pada tanggal jendela H-2..H+2 yang
           tercatat di revisi BERBEDA dari snapshot → SELESAI "saldo SO
           rekap Deviasi Weekly berbeda dari snapshot (T lama→baru; …)".
           Skip jujur: field absen / nilai "" (RADAR tak tercatat) /
           T-2 saat H==1 / d==0 tanpa kunci penutupan / tanggal absen
           di revisi. Deviasi revisi masih ≠ 0 pun tetap SELESAI (sisa
           anomali = kondisi BARU — centang ulang bila mau dipantau).
        6. v3.23.51 — ROUTE "SO BARU SETELAH JENDELA" (user: "pada tab
           follow up gak bisa detect kaalu follow up nya sudah
           selesai?"): rekap Deviasi Weekly MENUMPUK file mingguan —
           tanggal lama tak pernah direvisi, hitung baru datang di
           tanggal SETELAH jendela (d ≥ h+3) → route 5 (tanggal yang
           sama) tak pernah terpicu di alur nyata dan baris
           MENUNGGU selamanya. Kini: SO baru d ≥ h+3 yang BERBEDA
           dari anchor (snapshot 'so' = kolom T — nilai yang user
           lihat saat mencentang; BUKAN so_p1/so_p2 yang bisa
           0-artifisial pivot utk tanggal tanpa data, BUKAN Sistem
           ber-basis 42.17) → SELESAI "saldo SO rekap Deviasi Weekly
           berbeda dari snapshot (SO baru tgl D lama→baru; …)".
           Saldo baru SAMA dengan anchor → BUKAN 'berbeda' → jalur
           lama APA ADANYA (re-count konfirmasi nilai sama = kondisi
           flag masih berlaku). Skip jujur: 'so' absen/""/tak
           ter-parse · h None · tanggal penutupan bulan lalu
           (negatif — kronologis lebih tua dari flag) · epsilon
           1e-6. Urutan alasan: 5 (jendela) → 6 (setelah-jendela)
           → 3/4 — parity keluarga alasan nilai-SO; cabang route 3
           dev≠0 'continue' tak menelan deteksi (dev lama masih ≠ 0
           di H tetap SELESAI bila saldo SO terbaru berbeda).

        v3.11.59 — FIX BUG 2 (MED): kunci pasangan kini DINORMALISASI
        kedua sisi (norm_nama_barang_key / norm_nama_resto_key dari
        pipeline.helpers — dulu RAW strip saja). Snapshot LAMA
        (pra-v3.11.10) ber-ejaan asli ("Ayam Broiler") vs data revisi
        KANONIK ("AYAM BROILER") dulu MISS → auto-done PALSU "pasangan
        tidak ada lagi di data revisi".

        v3.11.59 — FIX BUG 1 (MED-HIGH): dev_map = Σ baris 3.DEVIASI
        append1 = SO − RUNNING-STOCK, sedangkan snapshot Follow Up
        diambil dari tabel Deviasi yang di mode default "4217" memakai
        deviasi = SO − SALDO SISTEM 42.17 (override deviasi_view).
        dev==0 versi running-stock TIDAK otomatis berarti anomali
        snapshot selesai (terbukti: snapshot 42.17=100 · SO=50 ·
        running=50 → tiap re-run pipeline auto-done PALSU "deviasi H
        kini 0" padahal kolom Deviasi follow-up masih −50). Jalur 3
        kini bersyarat BASIS KONSISTEN: sistem snapshot harus = running
        saldo revisi di H (Σ "2.SALDO AKHIR" Tanggal h pasangan itu,
        epsilon 1e-6) — beda → kemungkinan besar snapshot berbasis
        42.17 → TETAP MENUNGGU (resolusi manual); sama → jalur lama
        sah (dev 0 = benar-benar selesai di basis yang sama).

        Entri resolved ber-PIC "AUTO" + Cek FU "AUTO-DONE (…)" + field
        auto_reason/Selisih/Selisih Deviasi (kolom kerja FU tetap
        terisi informatif; Status TL = Selesai). Entri yang SUDAH
        resolved (manual/auto sebelumnya) TIDAK disentuh. Asal lain
        (LAPORAN-COM / KOMPARASI — deviasi bukan basis pasangan-tanggal
        append1) tidak diproses.

        Return [(fp, reason)] baris yang baru di-auto-done (dipakai app
        utk log transparan). Persist followup_resolved.json + _notify
        (view/badge ikut menyegarkan)."""
        if append1_df is None or getattr(append1_df, "empty", True):
            return []
        need = {"Nama Barang", "NAMA RESTO", "Tanggal", "JENIS", "NILAI"}
        if not need <= set(getattr(append1_df, "columns", [])):
            return []
        pending = [
            (fp, s) for fp, s in self.rows.items()
            if fp not in self.resolved
            and (str(s.get("asal", "")).upper().startswith("DEVIASI")
                 or str(s.get("asal", "")).upper() == "RADAR")
        ]
        # v3.23.27 — RADAR kini ikut diproses (snapshot so/so_m* RADAR
        # dibangun radar_engine dari baris 1.SO append1 — basis SAMA;
        # nilai "" (tanggal tak tercatat) di-skip _so_window_changes,
        # bukan dihitung 0). LAPORAN-COM/KOMPARASI (basis COM bukan
        # 1.SO) & IMPORT tetap dikecualikan.
        if not pending:
            return []

        def _pair(r, b) -> tuple:
            # v3.11.59 — FIX BUG 2 (MED): kunci pasangan DINORMALISASI
            # (bukan RAW strip) — dipakai KEDUA sisi (pembuatan map di
            # bawah + lookup snapshot) supaya konsisten: snapshot lama
            # 'Ayam Broiler'/'Resto A' tetap cocok dgn data revisi
            # kanonik 'AYAM BROILER'/'RESTO A' (dulu miss → auto-done
            # PALSU 'pasangan hilang dari data revisi').
            return (norm_nama_resto_key(r), norm_nama_barang_key(b))

        def _agg_map(jenis: str) -> dict:
            """Σ NILAI per (resto, barang, tanggal) utk satu JENIS —
            kunci pasangan ternormalisasi (FIX BUG 2). Vektor: sum
            menutup duplikat baris (defensif; append1 normalnya unik
            per kunci). v3.11.59 — dipakai utk '3.DEVIASI' (dev_map,
            perilaku lama) + '2.SALDO AKHIR' & '1.SO' (syarat BASIS
            KONSISTEN Bug 1 — running saldo revisi & SO revisi di H)."""
            sub = df[df["JENIS"].astype(str).str.strip() == jenis]
            out: dict = {}
            if sub.empty:
                return out
            tnum = pd.to_numeric(sub["Tanggal"], errors="coerce")
            agg = (pd.to_numeric(sub["NILAI"], errors="coerce")
                   .fillna(0).groupby([
                       norm_nama_resto_key_series(
                           sub["NAMA RESTO"].astype(str)),
                       norm_nama_barang_key_series(
                           sub["Nama Barang"].astype(str)),
                       tnum]).sum())
            for (r, b, t), v in agg.items():
                if pd.notna(t):
                    out.setdefault((r, b), {})[float(t)] = float(v)
            return out

        df = append1_df
        # v3.11.59 — FIX BUG 2: pairs_all juga ber-kunci ternormalisasi
        # (varian vektor — frame penuh bisa besar).
        pairs_all = set(zip(
            norm_nama_resto_key_series(df["NAMA RESTO"].astype(str)),
            norm_nama_barang_key_series(df["Nama Barang"].astype(str))))
        dev_map: dict = _agg_map("3.DEVIASI")
        # v3.11.59 — FIX BUG 1: peta pendukung syarat BASIS KONSISTEN —
        # MALAS (dihitung SEKALI saat cabang dev==0 pertama kali dicapai;
        # kasus umum 'anomali masih ada / tak ada pending' tak membayar
        # 2 agregat ekstra atas frame penuh).
        _basis_maps: dict = {}

        def _lazy_map(jenis: str) -> dict:
            if jenis not in _basis_maps:
                _basis_maps[jenis] = _agg_map(jenis)
            return _basis_maps[jenis]

        # v3.23.27 — ROUTE "SALDO SO BERBEDA": helper jendela H-2..H+2.
        _closing_cache: list = []

        def _closing_so_lazy():
            """Kunci penutupan (lazy, sekali): mirror _closing_so_key
            (tanggal negatif TERKECIL ber-baris 1.SO) = konvensi _day_key
            pivot Deviasi (t==0 → closing) — memetakan T-2/T-1 saat H≤2
            ke tanggal penutupan bulan lalu."""
            if _closing_cache:
                return _closing_cache[0]
            _closing_cache.append(_closing_so_key(df))
            return _closing_cache[0]

        def _so_window_changes(snap, key, h) -> list:
            """v3.23.27 — ROUTE 'SALDO SO BERBEDA' (user: "selesai dalam
            arti misal nilai saldo so pada folder deviasi weekly berbeda
            itu sudah bisa dianggap selesai"): tanggal jendela H-2..H+2
            yang SALDO SO revisi BERBEDA dari snapshot — [(label, tgl,
            lama, baru)].

            BASIS AMAN: saldo SO = baris 1.SO rekap Deviasi Weekly — sumber
            SAMA kedua sisi (snapshot so/so_m* disalin dari kolom SO_H±
            pivot ber-baris 1.SO; revisi = Σ 1.SO append1). Bukan Sistem
            (bisa ber-basis 42.17 override "4217" — pelajaran Bug 1
            v3.11.59: membandingkan sistem = tak aman).

            SKIP jujur (bukan 'berbeda'): field absen (snapshot pra-
            v3.9.6) · nilai ""/None (RADAR: tanggal tak tercatat —
            nilai lama TIDAK DIKETAHUI) · T-2 saat H==1 (so_m2 = 0
            artifisial engine) · d==0 tanpa kunci penutupan · tanggal
            tak tercatat di revisi (absen ≠ berbeda; jalur lama 1/2/4
            tetap hidup). Epsilon 1e-6 (parity BASIS KONSISTEN)."""
            if h is None:
                return []
            so_map = _lazy_map("1.SO")
            out: list = []
            h_i = int(h)
            for label, off, field in _SO_WINDOW_FIELDS:
                if off == -2 and h_i == 1:
                    continue   # engine: so_m2 h==1 = 0 artifisial (np.zeros)
                if field not in snap:
                    continue   # snapshot pra-v3.9.6 tanpa field tanggal
                raw = snap.get(field)
                if raw is None or (isinstance(raw, str)
                                   and not str(raw).strip()):
                    continue   # RADAR "": tanggal tak tercatat — tak diketahui
                try:
                    old = float(raw)
                except (TypeError, ValueError):
                    continue
                if pd.isna(old):
                    continue
                d = h_i + off
                if d == 0:
                    ck = _closing_so_lazy()
                    if ck is None:
                        continue
                    d = int(ck)
                new = so_map.get(key, {}).get(float(d))
                if new is None:
                    continue   # tanggal tak tercatat di revisi — bukan 'berbeda'
                new_f = float(new)
                if abs(old - new_f) > 1e-6:
                    out.append((label, d, old, new_f))
            return out

        def _so_change_reason(chg) -> str:
            parts = "; ".join(f"{lab} {old:g}→{new:g}"
                              for lab, _d, old, new in chg)
            return ("saldo SO rekap Deviasi Weekly berbeda dari snapshot "
                    f"({parts})")

        # v3.23.51 — ROUTE "SO BARU SETELAH JENDELA": menutup celah alur
        # MINGGUAN user (user: "pada tab follow up gak bisa detect kaalu
        # follow up nya sudah selesai?"): hitung mingguan baru datang di
        # tanggal SETELAH jendela snapshot H±2 — tanggal lama di rekap
        # Deviasi Weekly tidak pernah direvisi, jadi ROUTE v3.23.27
        # (bandingkan tanggal yang SAMA) tak pernah terpicu dan baris
        # MENUNGGU selamanya padahal resto sudah re-stock-opname.
        def _so_after_window_changes(snap, key, h) -> list:
            """Tanggal SO SETELAH jendela snapshot (d ≥ h+3) yang
            tercatat di revisi dengan nilai BERBEDA dari anchor —
            [(tgl, lama, baru)] ascending.

            ANCHOR = snapshot 'so' (kolom T — nilai saldo SO yang user
            LIHAT saat mencentang; BUKAN so_p1/so_p2 yang bisa 0-artifisial
            pivot untuk tanggal yang belum ada data, dan BUKAN Sistem yang
            bisa ber-basis 42.17 — pelajaran Bug 1 v3.11.59). Semantik =
            permintaan user: "nilai saldo so pada folder deviasi weekly
            berbeda itu sudah bisa dianggap selesai" — saldo SO TERBARU
            beda dari saldo saat dicentang → tindak lanjut sudah
            dijawar resto (re-count / koreksi), kondisi LAMA selesai
            (sisa anomali = kondisi BARU — centang ulang bila mau
            dipantau lagi; deviasi revisi masih ≠ 0 pun tetap SELESAI).

            SKIP jujur (bukan 'berbeda'): 'so' absen/""/None/tak
            ter-parse (RADAR tak tercatat — nilai lama tak diketahui) ·
            h None · tanggal PENUTUPAN bulan lalu (negatif — kronologis
            LEBIH TUA dari flag, d < 1) · tanggal dalam jendela H±2
            (domain ROUTE v3.23.27). Epsilon 1e-6 (parity BASIS
            KONSISTEN / route v3.23.27)."""
            if h is None:
                return []
            raw = snap.get("so")
            if raw is None or (isinstance(raw, str)
                               and not str(raw).strip()):
                return []   # RADAR ""/absen — nilai lama tak diketahui
            try:
                old = float(raw)
            except (TypeError, ValueError):
                return []
            if pd.isna(old):
                return []
            out: list = []
            for d, new in sorted(_lazy_map("1.SO").get(key, {}).items()):
                if d < 1 or d < (h + 3):
                    continue   # penutupan bulan lalu / dalam jendela H±2
                if abs(float(new) - old) > 1e-6:
                    out.append((d, old, float(new)))
            return out

        def _so_new_reason(chg) -> str:
            parts = "; ".join(f"tgl {d:g} {old:g}→{new:g}"
                              for d, old, new in chg)
            return ("saldo SO rekap Deviasi Weekly berbeda dari snapshot "
                    f"(SO baru {parts})")

        done: list = []
        now = datetime.now().isoformat(timespec="seconds")
        for fp, snap in pending:
            key = _pair(snap.get("resto"), snap.get("barang"))
            if key not in pairs_all:
                reason = "pasangan resto×barang tidak ada lagi di data revisi"
                dev_now = None
            else:
                tmap = dev_map.get(key)
                if not tmap:
                    reason = "tanpa baris deviasi di data revisi"
                    dev_now = None
                else:
                    try:
                        h = int(float(snap.get("h")))
                    except (TypeError, ValueError):
                        h = None
                    # v3.23.27 — ROUTE "SALDO SO BERBEDA" (user:
                    # "selesai dalam arti misal nilai saldo so pada
                    # folder deviasi weekly berbeda itu sudah bisa
                    # dianggap selesai"): saldo SO (1.SO rekap Deviasi
                    # Weekly) di jendela H-2..H+2 revisi BERBEDA dari
                    # snapshot → SELESAI — data source direvisi,
                    # tindak lanjut sudah berefek; deviasi revisi
                    # masih ≠ 0 pun tetap SELESAI (sisa anomali =
                    # kondisi BARU — centang ulang baris baru bila
                    # mau dipantau lagi). Dicek SEBELUM jalur lama:
                    # alasan lebih spesifik (lama→baru); saldo SO tak
                    # berubah → jalur lama 1/2/3/4 APA ADANYA
                    # (zero-regression).
                    so_chg = _so_window_changes(snap, key, h)
                    # v3.23.51 — ROUTE "SO BARU SETELAH JENDELA": SO
                    # baru SETELAH jendela H±2 (d ≥ h+3, alur mingguan
                    # rekap Deviasi Weekly) BERBEDA dari snapshot SO(H)
                    # → SELESAI (resto sudah re-stock-opname — kondisi
                    # lama terjawar; saldo SAMA → TIDAK 'berbeda' →
                    # jalur lama APA ADANYA). Diletakkan SETELAH route
                    # v3.23.27 (perubahan tanggal-YANG-SAMA lebih
                    # spesifik — jendela dulu, baru setelah-jendela)
                    # dan SEBELUM jalur 3/4 (parity keluarga alasan
                    # berbasis nilai SO: 5 → 6 → 3 → 4; jalur 3 cabang
                    # dev≠0 'continue' TIDAK boleh menelan deteksi ini).
                    so_new = _so_after_window_changes(snap, key, h)
                    if so_chg:
                        dev_now = (tmap.get(h)
                                   if h is not None and h in tmap
                                   else None)
                        reason = _so_change_reason(so_chg)
                    elif so_new:
                        dev_now = (tmap.get(h)
                                   if h is not None and h in tmap
                                   else None)
                        reason = _so_new_reason(so_new)
                    elif h is not None and h in tmap:
                        dev_now = tmap[h]
                        if dev_now != 0:
                            continue       # anomali MASIH ada di H → menunggu
                        # v3.11.59 — FIX BUG 1 (MED-HIGH): SYARAT BASIS
                        # KONSISTEN sebelum auto-done via jalur dev==0.
                        # dev_map berbasis RUNNING-STOCK (3.DEVIASI =
                        # SO − saldo running), sedangkan snapshot bisa
                        # berbasis SALDO SISTEM 42.17 (mode default
                        # deviasi_view "4217"). Cek: sistem snapshot ==
                        # running saldo revisi di H (Σ "2.SALDO AKHIR"
                        # Tanggal h pasangan ini, epsilon 1e-6)?
                        #   beda / saldo absen → kemungkinan besar
                        #   snapshot 42.17 → JANGAN auto-done di sini
                        #   (tetap MENUNGGU, resolusi manual — jujur
                        #   konservatif, dua arah: tidak salah SELESAI,
                        #   tapi juga tidak menunggu palsu selamanya
                        #   karena jalur 1/2/4 tetap hidup);
                        #   sama → dev 0 memang benar-benar selesai di
                        #   basis yang sama (jalur lama sah).
                        saldo_h = (_lazy_map("2.SALDO AKHIR").get(key)
                                   or {}).get(float(h))
                        so_now = (_lazy_map("1.SO").get(key)
                                  or {}).get(float(h))
                        try:
                            snap_sistem = float(snap.get("sistem") or 0)
                        except (TypeError, ValueError):
                            snap_sistem = None
                        if (saldo_h is None or snap_sistem is None
                                or abs(snap_sistem - saldo_h) > 1e-6):
                            continue   # basis beda/tak terverifikasi → menunggu
                        # so_now (Σ "1.SO" @h) dicantumkan di alasan utk
                        # log jujur app (SO revisi = saldo revisi = 0 dev).
                        _so_txt = (f", SO H kini {so_now:g}"
                                   if so_now is not None else "")
                        reason = (f"deviasi H={h} kini 0 di data revisi "
                                  f"(basis konsisten: sistem snapshot = "
                                  f"saldo revisi di H{_so_txt})")
                    else:
                        if any(v != 0 for v in tmap.values()):
                            continue       # tak terverifikasi → menunggu
                        reason = ("seluruh deviasi pasangan kini 0 di data "
                                  "revisi (H tidak tercakup)")
                        dev_now = 0.0
            try:
                old_dev = float(snap.get("deviasi", 0) or 0)
            except (TypeError, ValueError):
                old_dev = 0.0
            info = {
                "PIC": "AUTO",
                "Cek FU": f"AUTO-DONE ({reason})",
                "Selisih": dev_now,
                "Selisih Deviasi": (
                    round(dev_now - old_dev, 6)
                    if dev_now is not None else None),
                "ts": now,
                "auto": True,
                "auto_reason": reason,
            }
            self.resolved[fp] = info
            done.append((fp, reason))
        if done:
            # persist status TL saja (rows tidak berubah); gagal → flag
            # last_save_error (pola toggle v3.9.42/2f-08) — view men-
            # surface flash status; entri tetap di memori (degrade soft).
            ok = self.save_resolved()
            self.last_save_error = None if ok else (
                "gagal menyimpan status followup (file terkunci/disk?) "
                "— perubahan hanya di memori")
            if self.last_save_error:
                print(f"[WARNING] followup: {self.last_save_error}")
            self._notify()
        return done

    # -- persistensi ---------------------------------------------------------------
    def save(self, p=None) -> bool:
        # v3.23.0 — p opsional (jalur lama src.ui mem-inject path tmp test)
        return _atomic_save(p or followup_path(), {
            "version": 1,
            "rows": {fp: r for fp, r in self.rows.items()},
        })

    def save_resolved(self, p=None) -> bool:
        # v3.23.0 — p opsional (jalur lama src.ui mem-inject path tmp test)
        return _atomic_save(p or resolved_path(), {
            "version": 1, "rows": self.resolved,
        })

    def load(self, p=None, pr=None) -> None:
        p = p or followup_path()
        if p.exists():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                rows = data.get("rows", {}) if isinstance(data, dict) else {}
                if not isinstance(rows, dict):
                    # v3.23.5 — AUDIT FIX 1-h#5: 'rows' ber-bentuk salah
                    # (list/dst — file valid-JSON tapi bukan struktur
                    # followup) dulu DIBUANG SENYAP tanpa backup .bad —
                    # kini diperlakukan sbg korup (backup + pulihan
                    # terlihat) supaya file tak tertimpa tanpa jejak.
                    raise TypeError(
                        f"'rows' bukan dict: {type(rows).__name__}")
                self.rows = {
                    str(k): r for k, r in rows.items()
                    if isinstance(r, dict)
                }
            except (json.JSONDecodeError, ValueError, TypeError,
                    OSError) as e:
                _LOG.warning("followup.json korup (%s) — mulai kosong", e)
                _backup_corrupt(p)
                self.rows = {}
                # v3.9.59 — FIX 2f-07: pulihan kini TERLIHAT (flag +
                # [WARNING] log internal + dialog bila GUI — dulu senyap,
                # user kehilangan seluruh daftar tanpa pesan).
                _notify_recovery(self, p, str(e))
        pr = pr or resolved_path()
        if pr.exists():
            try:
                data = json.loads(pr.read_text(encoding="utf-8"))
                rows = data.get("rows", {})
                if isinstance(rows, dict):
                    self.resolved = {str(k): r for k, r in rows.items()
                                     if isinstance(r, dict)}
            except Exception as e:
                _LOG.warning("followup_resolved.json korup → backup .bad")
                _backup_corrupt(pr)
                self.resolved = {}
                # v3.9.59 — FIX 2f-07: mirror jalur followup.json — status
                # TL/PIC yang hilang juga diberitahukan (flag + log).
                _notify_recovery(self, pr, f"korup: {e}")
        # v3.23.41 — FIX BUG 4 (P2): SINKRONKAN resolved → rows. Kedua
        # file disimpan TERPISAH (save() vs save_resolved()) — proses
        # terhenti di antara keduanya meninggalkan followup_resolved.json
        # berisi fp yang TIDAK ada di followup.json (orphan). Tanpa
        # sinkronisasi, orphan dihidupkan kembali oleh toggle() → baris
        # baru LANGSUNG berstatus SELESAI (warisan status basi). Semua
        # query resolved selalu difilter `fp in self.rows` sehingga
        # membuang orphan TIDAK mengubah hasil query mana pun.
        if any(fp not in self.rows for fp in self.resolved):
            _orphans = sorted(
                fp for fp in self.resolved if fp not in self.rows)
            self.resolved = {fp: r for fp, r in self.resolved.items()
                             if fp in self.rows}
            _LOG.warning(
                "followup_resolved.json tidak sinkron — %d status orphan "
                "dibuang (fp tidak terdaftar di followup.json): %s",
                len(_orphans), ", ".join(_orphans[:5])[:200])

    # -- export ------------------------------------------------------------------
    def export_xlsx(self, path: str, closing_key: int | None = None,
                    harga_map: dict | None = None,
                    konversi_map: dict | None = None,
                    append1_df=None, narasi_cfg=None) -> str:
        """Tulis sheet 'FOLLOW UP' — FORMAT FILE SAMPLE (v3.9.6 → v3.11.4).

        Urutan kolom v3.11.4 (user: "Setelah kolom keterangan kapus aja")
        BERHENTI di Keterangan — kolom kerja FU (SO · DEVIASI · Selisih ·
        Selisih Deviasi · Cek FU · PIC) + kolom pelacakan app (Asal ·
        Status TL · Ditambahkan) DIHAPUS dari export (tabel UI tetap
        lengkap — pengerjaan FU tetap di app): Resto · Nama Barang ·
        [SO tgl H-2..H+2 — heading angka tanggal, mis. H=25 →
        23/24/25/26/27] · Sistem · Deviasi · Nominal · Loss Surplus to
        BOM · Keterangan.

        v3.23.14 — kolom Nominal (user: "pada tab follow up bisa gak
        ditambahkan nominal juga"): Harga 41.09 (dinormalkan ke satuan
        pasangan — ``harga_map``/``konversi_map`` peta aktif, default {}
        = kolom kosong) × deviasi snapshot; nilai MENTAH + number-format
        '"Rp "#,##0;[Red]("Rp "#,##0)' (minus merah kurung — pola
        kolom lain); barang tanpa harga → sel kosong (tak ter-format).
        Tetap SEBELUM Keterangan — kontrak "berhenti di Keterangan"
        (v3.11.4) tidak berubah.

        v3.11.59 — FIX BUG 4 (LOW): heading kolom tanggal memakai
        _date_heading_labels — offset yang jatuh ≤ 0 (H=1/2) ber-label
        bulan-lalu ("31•" dst; fallback "lalu"), BUKAN "0"/"−1" mentah
        yang menyesatkan (kolom "0" = saldo PENUTUPAN bulan lalu —
        mirror _day_key deviasi_view + header "25•" pivot_view).
        closing_key (kunci penutupan bulan lalu) diteruskan view dari
        append1 via _closing_so_key; None → fallback "lalu".

        Format angka v3.11.4 (user: "kolom 23 24 25 26 27 Sistem Deviasi
        pakai separator , dan tanpa desimal. kolom Loss Surplus to BOM
        pakai persen"): nilai MENTAH numerik tetap ditulis (bisa dihitung
        ulang di Excel — pola export v3.11.2 "SESUAI TAMPILAN") +
        number-format Excel per kolom: tanggal/Sistem/Deviasi
        "#,##0;[Red](#,##0)" — pemisah ribuan TANPA desimal, minus
        otomatis merah dalam kurung (menggantikan Font merah per-sel
        lama); Loss Surplus to BOM "0.00%;[Red](0.00%)" — rasio snapshot
        (1.0053) tampil "100.53%" (2 desimal — paritas presisi Dev to
        BOM% tab Deviasi). Snapshot lama tanpa field tanggal → sel
        string kosong (tak ter-format). Freeze + autofilter + ATOMIK.

        v3.23.48 — NARASI CERDAS + PRESENCE-BLANKING (user: kolom
        Keterangan export menjelaskan anomali + tindakan pengecekan;
        istilah "kiriman"; tanggal kosong ≠ nol — bukti export user
        kolom 15/16 tampil 0 padahal tanpa baris 1.SO):
        - ``append1_df`` (dataset pipeline) + ``narasi_cfg`` (block
          "FollowUpNarasi" config.json — aktif/ambang/template teks per
          kondisi) → kolom Keterangan = "<label CEK> — <narasi>"
          (label tetap DI DEPAN supaya filter mental terjaga); tanpa
          kondisi/aktif:false → label saja (perilaku lama).
        - PRESENCE-BLANKING: 5 kolom tanggal (H-2..H+2) → sel KOSONG
          bila baris 1.SO pasangan×satuan TIDAK ADA di tanggal itu
          (mirror guard presence _so_h_rec v3.23.47 — pivot fill-0 ≠
          data); baris ADA bernilai 0 tetap tampil 0; pasangan tanpa
          baris 1.SO sama sekali (IMPORT lama) tidak di-blank (tak
          bisa diverifikasi — jujur). so_m2 saat H==1 = artifisial
          engine → sel kosong.
        - ``append1_df`` None/kosong → KEDUA fitur OFF → byte-output
          IDENTIK perilaku lama (back-compat penuh jalur pra-pipeline
          / pemanggil lama). Impor (``_cek_from_export``) membuang
          segmen narasi → roundtrip cek bersih (lihat docstring
          sana).

        v3.23.49 — WINDOW BULAN INI + ANGKA SATUAN BESAR (user:
        "keterangan tidak perlu hitung pada bulan lalu hanya perlu
        hitung di bulan ini dari tgl 1 sampai tanggal H" + "angkanya
        dikonversi dulu pakai satuan dari rekap selisih in ke satuan
        besar"): narasi menganalisa HANYA tanggal 1..H bulan berjalan
        (kunci penutupan bulan lalu dikecualikan) dan seluruh angka
        placeholder ({so}/{so_lama}/{so_baru}/{delta}/{dev}/…) diformat
        "N KEMASAN sisa DASAR" via ``konversi_map`` (peta konversi
        pipeline — param lama utk Nominal, kini diteruskan ke konteks
        narasi; None/{} → angka polos v3.23.48). Kedua perilaku HIDUP
        di dalam NarasiExportContext — export_xlsx TANPA perubahan
        kontrak.
        """
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font
        from openpyxl.utils import get_column_letter

        # heading kolom tanggal = angka tanggal (dari H snapshot terbaru)
        h_ref = None
        for snap in reversed(list(self.rows.values())):
            h_val = snap.get("h")
            if isinstance(h_val, (int, float)) and h_val:
                h_ref = int(h_val)
                break
        if h_ref is None:
            header = list(EXPORT_COLS)
            _date_hdrs = set(DATE_COL_IDS)
        else:
            # v3.11.59 — FIX BUG 4 (LOW): label via _date_heading_labels
            # (pemetaan bulan-lalu "31•"/"lalu" utk offset ≤ 0 — dulu
            # h_ref + offset mentah → H=1 tampil "−1"/"0" menyesatkan).
            # Kolom/urutan export TIDAK berubah — hanya TEKS heading.
            _labels = _date_heading_labels(h_ref, closing_key)
            header = [_labels[c] if c in DATE_COL_IDS else c
                      for c in EXPORT_COLS]
            _date_hdrs = set(_labels.values())

        wb = Workbook()
        ws = wb.active
        ws.title = "FOLLOW UP"
        ws.append(header)
        for cell in ws[1]:
            cell.font = Font(bold=True)
            cell.alignment = Alignment(horizontal="center")

        # v3.11.4 — posisi kolom (indeks 0-based) utk number-format:
        # tanggal = posisi DATE_COL_IDS di EXPORT_COLS (stabil 1:1 dgn
        # header) + Sistem + Deviasi → "#,##0" tanpa desimal; Nominal →
        # Rp; Loss Surplus to BOM → persen.
        _date_pos = {i for i, c in enumerate(EXPORT_COLS)
                     if c in DATE_COL_IDS}
        _int_pos = _date_pos | {
            header.index(c) for c in ("Sistem", "Deviasi") if c in header}
        _rp_pos = {header.index(c) for c in ("Nominal",) if c in header}
        _pct_pos = {header.index(c) for c in ("Loss Surplus to BOM",)
                    if c in header}

        # v3.23.48 — konteks narasi + presence-blanking dibangun
        # SEKALI per export (agregat append1 per pasangan×satuan×tanggal
        # — 6 groupby subset satu kali, bukan per baris). Gagal
        # membangun (kolom kontrak absen / frame aneh) → KEDUA fitur
        # OFF senyap + log — export TIDAK boleh gagal karenanya.
        narasi_ctx = None
        if append1_df is not None \
                and not getattr(append1_df, "empty", True):
            try:
                narasi_ctx = NarasiExportContext(
                    append1_df, narasi_cfg=narasi_cfg,
                    closing_key=closing_key,
                    konversi_map=konversi_map)
            except Exception as e:  # export anti-crash — fitur OFF senyap
                _LOG.warning("konteks narasi gagal dibangun (%s) — "
                             "export lanjut perilaku lama", e)
                narasi_ctx = None

        def _so_cell(snap, field, off, nr, nb, sat):
            """Nilai sel satu kolom tanggal — v3.23.48 PRESENCE-
            BLANKING: tanggal TANPA baris 1.SO di rekap → sel KOSONG
            (bukan 0 palsu); baris ADA bernilai 0 tetap 0 (data sah).
            Tanpa konteks / tanpa h sah / H<1 → nilai snapshot apa
            adanya (perilaku lama). so_m2 H==1 = 0 artifisial engine
            (np.zeros deviasi_engine) → sel kosong."""
            v = snap.get(field, "")
            if narasi_ctx is None or v in ("", None):
                return v
            try:
                h_i = round(float(snap.get("h")))
            except (TypeError, ValueError):
                return v
            if h_i < 1:
                return v
            if off == -2 and h_i == 1:
                return ""
            raw = h_i + off
            if raw == 0:
                key = closing_key   # pemetaan _day_key deviasi_engine
            else:
                key = raw
            if key is None:
                return v
            if narasi_ctx.tanggal_tanpa_data(nr, nb, sat, key):
                return ""
            return v

        order = list(self.rows.values())
        for i, snap in enumerate(order):
            r = i + 2
            # kunci pasangan ternormalisasi (mirror auto_resolve
            # v3.11.59 FIX BUG 2) + satuan apa-adanya (mirror kunci
            # satuan engine v3.13.1) — utk lookup presence narasi.
            nr = norm_nama_resto_key(str(snap.get("resto", "") or ""))
            nb = norm_nama_barang_key(str(snap.get("barang", "") or ""))
            sat = str(snap.get("satuan", "") or "")
            ket_txt = _cek_display_text(snap.get("cek", ""))
            if narasi_ctx is not None:
                _nar = narasi_ctx.narasi_untuk(snap)
                if _nar:
                    ket_txt = (f"{ket_txt} — {_nar}"
                               if ket_txt != "-" else _nar)
            vals = [
                snap.get("resto", ""), snap.get("barang", ""),
                _so_cell(snap, "so_m2", -2, nr, nb, sat),
                _so_cell(snap, "so_m1", -1, nr, nb, sat),
                _so_cell(snap, "so", 0, nr, nb, sat),
                _so_cell(snap, "so_p1", 1, nr, nb, sat),
                _so_cell(snap, "so_p2", 2, nr, nb, sat),
                snap.get("sistem", ""), snap.get("deviasi", ""),
                # v3.23.14 — Nominal (peta harga aktif; None → sel
                # kosong, 0.0/angka → number-format Rp).
                fu_nominal_value(snap, harga_map, konversi_map),
                snap.get("loss_bom", ""),
                # v3.23.48 — Keterangan = label CEK (tetap DI DEPAN)
                # + segmen narasi setelah pemisah ' — ' (dibuang
                # bersih oleh _cek_from_export saat impor).
                ket_txt,
            ]
            for j, v in enumerate(vals):
                cell = ws.cell(row=r, column=j + 1, value=v)
                # number-format HANYA utk sel numerik sah — bool / NaN
                # / string snapshot-lama tak tersentuh.
                if (isinstance(v, (int, float))
                        and not isinstance(v, bool) and pd.notna(v)):
                    if j in _int_pos:
                        cell.number_format = _INT_NUMFMT
                    elif j in _rp_pos:
                        cell.number_format = _RP_NUMFMT
                    elif j in _pct_pos:
                        cell.number_format = _PCT_NUMFMT

        ws.freeze_panes = "A2"
        if order:
            ws.auto_filter.ref = (
                f"A1:{get_column_letter(len(header))}{len(order) + 1}")
        widths = {"Resto": 10, "Nama Barang": 30, "Sistem": 11,
                  "Deviasi": 11, "Nominal": 13,
                  "Loss Surplus to BOM": 12,
                  "Keterangan": 18}
        for j, c in enumerate(header, start=1):
            # v3.11.59 — FIX BUG 4: heading tanggal bisa "31•"/"lalu"
            # (bukan digit murni) — lebar kolom tanggal tetap 8 seperti
            # heading angka (c.isdigit() saja akan melebar tak perlu).
            ws.column_dimensions[get_column_letter(j)].width = \
                widths.get(c, 8 if (c.isdigit() or c in _date_hdrs) else 12)
        # v3.9.59 — FIX 2f-04 (audit 2-f): tulis ATOMIK (tmp + os.replace —
        # pola 6a-02 app._export_excel). wb.save() dulu menulis LANGSUNG
        # ke path tujuan → exception di tengah (disk penuh / styling)
        # meninggalkan .xlsx PARSIAL yang MENIMPA export LAMA yang baik
        # di path sama. Kini file tujuan hanya tersentuh os.replace()
        # atomik SETELAH sukses penuh; kegagalan apa pun (finally)
        # menghapus tmp (tmp ber-ekstensi .xlsx).
        tmp_path = str(path) + ".tmp.xlsx"
        _ok = False
        try:
            wb.save(tmp_path)
            os.replace(tmp_path, str(path))
            _ok = True
        finally:
            if not _ok:
                try:
                    if os.path.exists(tmp_path):
                        os.unlink(tmp_path)
                except OSError:
                    pass
        return path

    # -- impor (v3.12.2) --------------------------------------------------------
    def notify_changed(self) -> None:
        """v3.12.2 — picu listener store dari MAIN THREAD.

        ``import_xlsx`` bermutasi di thread worker ``run_async`` (view)
        — Tk widget TIDAK boleh disentuh dari thread non-main → impor
        sengaja TIDAK memanggil ``_notify``; view memanggil metode ini
        dari callback ``done`` (main thread) supaya render tabel + badge
        tab ☑ tetap sinkron (pola konvensi auto_resolve: mutasi+notify
        dijalankan dari ``after()`` main thread)."""
        self._notify()

    def import_xlsx(self, path: str) -> dict:
        """v3.12.2 — IMPOR (pemulihan) daftar follow-up dari file EXPORT
        Excel (user: "ada opsi import Follow up misal follow up kemarin
        terhapus, format nya sama kaya waktu export excel follow up").

        Kontrak format = OUTPUT ``export_xlsx`` persis — sheet 'FOLLOW
        UP' (atau sheet aktif bila nama beda): ``Resto · Nama Barang ·
        [5 kolom SO tgl H-2..H+2 — heading tanggal DINAMIS ('23'..'27'
        / 'T-2'..'T+2' bila H tak diketahui)] · Sistem · Deviasi · Loss
        Surplus to BOM · Keterangan``.

        Rekonstruksi snapshot (inverse export):
        - resto/barang/sistem/deviasi/loss_bom/so_m2..so_p2 ← sel apa
          adanya (angka tetap angka — nilai MENTAH, number-format cuma
          tampilan);
        - cek ← Keterangan via ``_cek_from_export`` ('-' → '', prefiks
          'Analisa: ' dibuang);
        - h ← label heading kolom T (tengah 5 kolom tanggal) bila angka
          ('25' / 25.0 → 25; 'T'/'lalu'/'31•' → '');
        - asal ← 'IMPORT' (penanda asal-baris; ``auto_resolve_pending``
          hanya memproses asal DEVIASI* → baris impor TIDAK pernah
          di-auto-done);
        - satuan/aktif ← '' (tidak terdapat di format export).

        Fingerprint dihitung ULANG dari field hasil rekonstruksi (asal
        'IMPORT' + satuan '' ≠ fp asli) → impor file sama DUA KALI =
        idempoten (fp identik → skip). Dedup vs baris ASLI yang masih
        ada (fp beda): SOFT-KEY kesamaan data (resto · barang · so ·
        sistem · deviasi · cek · so_m2..so_p2 · loss_bom — fingerprint
        minus asal/satuan/h; h level-sheet tak membedakan baris di
        format export) — pasangan sama dilewati supaya tidak
        menduplikasi baris.

        MERGE (bukan replace): baris yang sudah ada tidak tersentuh;
        status resolved ikut baris lama. Baris kosong (tanpa Resto DAN
        Nama Barang) dibuang. ``_notify`` TIDAK dipanggil (thread worker
        — lihat ``notify_changed``). Persist followup.json (+ flag
        ``last_save_error`` bila gagal — pola toggle). Return dict::

            {"error": None|str, "n_read": int, "n_added": int,
             "n_skip_dup": int, "n_skip_blank": int, "h": int|None,
             "save_error": None|str}

        v3.23.41 CI-2 — ``save_error`` terisi bila persist followup.json
        GAGAL (baris baru hanya di memori): pemanggil (view) TIDAK boleh
        menampilkan status berhasil saat kunci ini berisi (dulu res[
        "error"] tetap None meski file tidak tertulis).
        """
        res = {"error": None, "n_read": 0, "n_added": 0,
               "n_skip_dup": 0, "n_skip_blank": 0, "h": None}
        try:
            from openpyxl import load_workbook
        except ImportError as e:
            res["error"] = f"openpyxl tidak tersedia: {e}"
            return res
        try:
            wb = load_workbook(path, data_only=True, read_only=True)
        except Exception as e:
            res["error"] = f"tidak bisa membuka file: {e}"
            return res

        try:
            ws = (wb["FOLLOW UP"] if "FOLLOW UP" in (wb.sheetnames or [])
                  else wb.active)
            if ws is None:
                res["error"] = "workbook tanpa sheet."
                return res
            rows_iter = ws.iter_rows(values_only=True)
            header = next(rows_iter, None)
            if header is None:
                res["error"] = "sheet kosong (tanpa baris header)."
                return res
            hdr_raw = list(header)
            hdr = [str(c).strip() if c is not None else "" for c in hdr_raw]

            def _idx(name: str):
                return hdr.index(name) if name in hdr else None

            i_resto = _idx("Resto")
            i_barang = _idx("Nama Barang")
            i_sistem = _idx("Sistem")
            i_dev = _idx("Deviasi")
            i_ket = _idx("Keterangan")
            i_pct = _idx("Loss Surplus to BOM")
            if None in (i_resto, i_barang, i_sistem, i_dev):
                res["error"] = ("format tidak dikenali — kolom Resto / Nama "
                                "Barang / Sistem / Deviasi tidak ditemukan "
                                "(harus file export Excel Follow Up).")
                return res
            # 5 kolom tanggal: rentang posisional antara Nama Barang dan
            # Sistem (layout export — heading dinamis tak bisa nama-match);
            # fallback heading literal 'T-2'..'T+2' (export tanpa H).
            i_date: dict = {}
            if (i_barang is not None and i_sistem is not None
                    and i_sistem - i_barang - 1 == 5):
                i_date = dict(zip(DATE_COL_IDS,
                                  range(i_barang + 1, i_sistem)))
            if not i_date:
                i_date = {c: hdr.index(c) for c in DATE_COL_IDS
                          if c in hdr}
            # H dari heading kolom T (tengah): '25' / 25.0 → 25.
            h_imp = None
            iT = i_date.get("T")
            if iT is not None and iT < len(hdr_raw):
                rh = hdr_raw[iT]
                if isinstance(rh, bool):
                    h_imp = None
                elif isinstance(rh, (int, float)):
                    h_imp = int(rh)
                else:
                    s = str(rh).strip()
                    h_imp = int(s) if s.isdigit() else None
            res["h"] = h_imp

            def _g(vals, i):
                if i is None or i >= len(vals):
                    return ""
                return _import_cell(vals[i])

            # soft-key baris yang sudah ada = kesamaan DATA penuh minus
            # (asal · satuan · h): h level-SHEET di format export (satu
            # heading utk semua baris — baris dgn H beda tak bisa
            # dibedakan dari file); _norm_num menyetarakan int/float
            # (openpyxl membaca '1234567.0' sebagai int 1234567).
            # v3.23.48 — kolom tanggal pakai _soft_date: sel KOSONG ≡ 0.
            # Export presence-blanking menulis tanggal TANPA baris 1.SO
            # sebagai sel KOSONG (bukan 0 palsu — pivot fill-0 lama tetap
            # 0), sedangkan snapshot pivot lama/RADAR menyimpan 0/"" utk
            # tanggal tak tercatat — utk tujuan DEDUP soft-key itu data
            # yang sama ("" == 0 == "0"); tanpa ini, impor file export
            # sendiri menambah DUPLIKAT (kontrak idempoten v3.12.2).
            # _norm_num/fingerprint TIDAK tersentuh (identitas stabil).
            def _soft_date(v) -> str:
                t = _norm_num(v)
                return "0" if t in ("", "-", "—") else t

            def _soft(snap) -> tuple:
                return (
                    str(snap.get("resto", "") or "").strip(),
                    str(snap.get("barang", "") or "").strip(),
                    _soft_date(snap.get("so")),
                    _norm_num(snap.get("sistem")),
                    _norm_num(snap.get("deviasi")),
                    str(snap.get("cek", "") or "").strip(),
                    _soft_date(snap.get("so_m2")),
                    _soft_date(snap.get("so_m1")),
                    _soft_date(snap.get("so_p1")),
                    _soft_date(snap.get("so_p2")),
                    _norm_num(snap.get("loss_bom")),
                )

            existing_soft = {_soft(s) for s in self.rows.values()}
            now = datetime.now().isoformat(timespec="seconds")
            fname = os.path.basename(str(path))

            for vals in rows_iter:
                if vals is None:
                    continue
                if not any(v is not None and str(v).strip() != ""
                           for v in vals):
                    continue        # baris sepenuhnya kosong — buang senyap
                resto = str(_g(vals, i_resto) or "").strip()
                barang = str(_g(vals, i_barang) or "").strip()
                if not resto and not barang:
                    res["n_skip_blank"] += 1
                    continue
                res["n_read"] += 1
                snap = {
                    "asal": "IMPORT", "resto": resto, "barang": barang,
                    "satuan": "", "aktif": "",
                    "h": h_imp if h_imp is not None else "",
                    "so": _g(vals, i_date.get("T")),
                    "sistem": _g(vals, i_sistem),
                    "deviasi": _g(vals, i_dev),
                    "cek": (_cek_from_export(vals[i_ket])
                            if i_ket is not None and i_ket < len(vals)
                            else ""),
                    "so_m2": _g(vals, i_date.get("T-2")),
                    "so_m1": _g(vals, i_date.get("T-1")),
                    "so_p1": _g(vals, i_date.get("T+1")),
                    "so_p2": _g(vals, i_date.get("T+2")),
                    "loss_bom": _g(vals, i_pct),
                    "barang_app": "", "resto_app": "",
                }
                fp = row_fingerprint(snap)
                if (fp in self.rows) or (_soft(snap) in existing_soft):
                    res["n_skip_dup"] += 1
                    continue
                snap["fp"] = fp
                snap["added_at"] = now
                # penanda asal-baris (tidak dipakai view; jejak transparan
                # di followup.json supaya baris pulihan teridentifikasi)
                snap["imported_from"] = fname
                self.rows[fp] = snap
                existing_soft.add(_soft(snap))
                res["n_added"] += 1
        except Exception as e:
            res["error"] = f"gagal membaca sheet: {e}"
            return res
        finally:
            try:
                wb.close()
            except Exception:
                pass

        if res["n_added"]:
            ok = self.save()
            self.last_save_error = None if ok else (
                "gagal menyimpan status followup (file terkunci/disk?) "
                "— perubahan hanya di memori")
            if self.last_save_error:
                print(f"[WARNING] followup: {self.last_save_error}")
            # v3.23.41 CI-2 — FIX (audit D): kegagalan persist ikut hasil
            # impor — view TIDAK boleh menulis status "✓ berhasil" bila
            # baris baru hanya hidup di memori (restart menghilangkannya).
            res["save_error"] = self.last_save_error
        return res


