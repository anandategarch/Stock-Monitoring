"""
config.py — Load konfigurasi dari config.json.
Menggantikan record Config di Power Query M code.
Path bisa diubah user tanpa mengubah kode.

v3.9.20 (deep audit 34-d/fix 35-d): setdefault
Sheets["Pemindahan4205Lalu"] (default = nilai sheet berjalan — config
lama tanpa key tetap jalan tanpa KeyError).

v3.9.33 — AUDIT FIX (48-f): validasi ramah — config.json valid-JSON
tapi KURANG key wajib dulu melempar KeyError mentah (English,
membingungkan user). Sekarang: RuntimeError pesan Indonesia yang
menyebut HANYA key yang benar-benar hilang + instruksi perbaikan
(app.py on_error menampilkan pesan ini ke user).

v3.9.42 — AUDIT FIX (61-a):
- F8: JSONDecodeError (config.json rusak — koma kelebihan dsb.) dulu
  melempar pesan Inggris mentah ke user; kini RuntimeError pesan
  Indonesia + instruksi (app.py on_error menampilkan dialog ramah).
- F1: 'KategoriBarang4217' di-validasi TIPE-nya — user salah tulis
  STRING (bukan daftar) dulu lolos ke fn_4217 → iterasi PER-KARAKTER
  → prefix-match 1 karakter → hampir semua kategori lolos whitelist
  (kelas bug item 100383, v3.9.41). Sekarang: bukan daftar-string →
  PERINGATAN + pakai default bawaan.
"""
import json
import os
import sys
from pathlib import Path


def app_base_dir() -> Path:
    """v3.9.62 — base direktori aplikasi (FROZEN-AWARE, PyInstaller).

    - Mode dev : root proyek (parent dari ``src/``).
    - Mode frozen (PyInstaller onedir): folder tempat .exe berada —
      config.json / settings.json / followup.json / crash.log hidup
      BERSAMA .exe (bukan di _MEIPASS/_internal yang temporer — file
      runtime HARUS editable/tahan-update).

    Dipakai semua jalur file runtime: app.py (CONFIG_PATH/_SETTINGS_PATH),
    followup.py (followup.json), deviasi_view (settings ACR), dan
    default Config ini — satu sumber kebenaran lintas modul."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


class Config:
    """Konfigurasi yang dimuat dari config.json. Mirror persis record Config di M code."""

    def __init__(self, config_path: str = None):
        if config_path is None:
            # v3.9.62 — app_base_dir() (frozen-aware): mode dev = root
            # proyek; mode PyInstaller = folder .exe (config.json
            # dibundel build_exe.py ke samping exe).
            config_path = app_base_dir() / "config.json"

        # v3.9.42 — AUDIT FIX (61-a, F8): JSON rusak (mis. koma kelebihan)
        # dulu melempar json.JSONDecodeError mentah berbahasa Inggris —
        # user bingung tak tahu harus apa. RuntimeError pesan Indonesia
        # (sudah ditangani app.py on_error → dialog ramah).
        # v3.9.59 — FIX 2f-02/2f-03 (audit 2-f): instruksi lama mengarah ke
        # 'tab ⚙ Pengaturan' yang TIDAK ADA (tab asli '⚙️ Config') dan
        # menyuruh menghapus file demi 'regenerasi otomatis' yang TIDAK
        # terjadi (app justru MENOLAK jalan tanpa config.json — app.py
        # preflight). Pesan kini jujur: perbaiki manual dgn editor teks.
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            raise RuntimeError(
                "config.json rusak (JSON tidak valid): " + str(e)
                + " — perbaiki dengan editor teks (mis. koma kelebihan). "
                "JANGAN hapus file: app tidak meregenerasi config.json — "
                "tanpa file ini app menolak jalan (salin ulang contoh "
                "dari paket SETUP bila file hilang)."
            ) from e

        # v3.9.33 — AUDIT FIX (48-f): key wajib hilang → pesan ramah
        # (bukan KeyError mentah). Sebut HANYA key yang benar-benar
        # hilang; data bukan dict (mis. list) → semua key dianggap
        # hilang. app.py on_error menampilkan pesan ini.
        _wajib_hilang = [k for k in ("RootPath", "Folders", "Sheets")
                         if not isinstance(data, dict) or k not in data]
        if _wajib_hilang:
            # v3.9.59 — FIX 2f-02: rujukan tab dulu '⚙ Pengaturan' (tab itu
            # tidak ada — yang asli '⚙️ Config' app.py, dan tab itu HANYA
            # bisa mengubah RootPath). Kini: key hilang → edit manual di
            # config.json (RootPath saja yang bisa via tab ⚙️ Config).
            raise RuntimeError(
                "config.json tidak lengkap — key berikut hilang: "
                + ", ".join(_wajib_hilang)
                + ". Tambahkan key itu dengan editor teks di config.json "
                "(contoh isi: README / paket SETUP). Catatan: tab ⚙️ Config "
                "hanya bisa mengubah RootPath — Folders/Sheets diedit "
                "langsung di config.json.")

        self.RootPath = data["RootPath"]
        # v3.5: LightMode DIHAPUS — pipeline selalu mode FULL
        # (SO bulan lalu tanggal -25..-31 selalu terbaca). Key "LightMode"
        # lama di config.json diabaikan dengan aman.
        # FIX 6f-04 (audit 6-f): blok Folders/Sheets yang bukan objek
        # dict (salah tulis list/string saat edit manual config.json)
        # dulu melempar AttributeError/TypeError Inggris mentah dari
        # setdefault di bawah — pesan ramah pola v3.9.33.
        for _blok in ("Folders", "Sheets"):
            if not hasattr(data[_blok], "keys"):
                # v3.9.59 — FIX 2f-02/2f-03: pesan jujur (tab ⚙️ Config
                # hanya RootPath; tidak ada regenerasi otomatis).
                raise RuntimeError(
                    "config.json salah format — key '" + _blok + "' "
                    "harus objek {\"key\": \"nilai\"}, bukan "
                    + type(data[_blok]).__name__
                    + ". Perbaiki langsung di config.json dengan editor "
                    "teks (tab ⚙️ Config hanya mengubah RootPath).")
        self.Folders = data["Folders"]
        # v3.9.17: key baru di-DEFAULT (config lokal pra-v3.9.17 yang belum
        # memuat 'Pemindahan4205Lalu' — mis. hasil git pull dgn config
        # ter-modifikasi — tetap jalan tanpa KeyError; nama folder kanonis).
        self.Folders.setdefault("Pemindahan4205Lalu",
                                "4.1 4205 Bulan Lalu")
        # v3.11 — SALDO SISTEM 42.17: folder TERPISAH dari saldo awal
        # (user: "khusus saldo sistem di tab deviasi gr dan deviasi pcs
        # ambil dari folder ...6. 42.17. Format nya sama dengan 42.17
        # saldo awal"). Config lama tanpa key tetap jalan (default
        # in-memory, mirror pola Pemindahan4205Lalu/Harga di atas).
        self.Folders.setdefault("SaldoSistem4217", "6. 42.17")
        self.Sheets = data["Sheets"]
        # FIX R-3 (audit 34-d): key sheet khusus folder 42.05 bulan lalu —
        # di-default ke nilai sheet berjalan (pola 32.24: nama sheet sama utk
        # folder berjalan & lalu; config lama tanpa key tetap aman — tidak
        # KeyError; default in-memory, mirror pola Folders di atas).
        self.Sheets.setdefault(
            "Pemindahan4205Lalu",
            self.Sheets.get("Pemindahan4205",
                            "#42.05. Rincian Pemindahan Bara"))

        # v3.9.32 — HARGA 41.09 (folder '09.Harga', alamat bisa diubah di
        # config.json; sheet default = '#41.09. Nilai Persediaan [ALL]').
        # Config lama tanpa key tetap jalan (default in-memory).
        self.Folders.setdefault("Harga", "09.Harga")
        self.Sheets.setdefault("Harga", "#41.09. Nilai Persediaan [ALL]")

        # v3.9.32 — WHITELIST KATEGORI BARANG 42.17 (filter lebih awal,
        # user: "filter data 42.17 pakai kolom kategori barang [whitelist
        # 5 kategori]"). List BISA DIUBAH user di config.json key
        # "KategoriBarang4217" (prefix-match + case/whitespace-insensitive;
        # [] atau key hilang → tanpa filter; file tanpa kolom kategori →
        # tanpa filter + warning log).
        from src.pipeline.fn_4217 import DEFAULT_KATEGORI_WHITELIST
        # v3.9.42 — AUDIT FIX (61-a, F1): validasi TIPE whitelist — user
        # salah tulis STRING (bukan daftar) di config.json dulu diteruskan
        # apa adanya → fn_4217 mengiterasinya PER-KARAKTER → prefix-match
        # 1 karakter → hampir semua kategori lolos (kelas bug item 100383).
        # Bukan daftar-string → PERINGATAN + default bawaan (copy, supaya
        # mutasi pemanggil tidak menjinak konstanta modul fn_4217).
        _wl = data.get("KategoriBarang4217", DEFAULT_KATEGORI_WHITELIST)
        if not isinstance(_wl, list) or not all(isinstance(x, str) for x in _wl):
            # v3.9.59 — FIX 2f-02 (konsisten): rujukan tempat perbaikan =
            # config.json (key ini tidak bisa diedit dari tab ⚙️ Config).
            print("[PERINGATAN] config 'KategoriBarang4217' harus daftar string — "
                  "memakai default bawaan (edit key ini di config.json)")
            _wl = list(DEFAULT_KATEGORI_WHITELIST)
        self.KategoriBarang4217 = _wl

        # v3.11.7 — KATEGORI MANUAL (identifikasi barang tanpa kategori,
        # tab ⚙️ Config): {"Nama Barang": "KATEGORI"} — PRIORITAS
        # TERTINGGI di atas kategori rekap mentah (5c) & master DBS
        # (LANGKAH 5 append1). Tipe salah (bukan objek string→string) →
        # peringatan + kosong (pola KategoriBarang4217 audit 61-a F1);
        # key tak ada → kosong (fitur mati sopan — config lama tetap
        # jalan).
        _km = data.get("KategoriManual", {})
        if not isinstance(_km, dict) or not all(
                isinstance(k, str) and isinstance(v, str)
                for k, v in _km.items()):
            if _km:
                print("[PERINGATAN] config 'KategoriManual' harus objek "
                      "{\"nama barang\": \"kategori\"} (string → string) — "
                      "diabaikan (identifikasi manual via tab ⚙️ Config "
                      "menulis format ini)")
            _km = {}
        self.KategoriManual = _km

        # v3.23.19 — HIGHLIGHT RESTO (tab 📦 Deviasi GR / 🧩 Deviasi PCS,
        # dipilih via tab ⚙️ Config): 'RestoHighlight' = daftar string code
        # resto (mis. ["MLGPAR", "BDGSEK"]) yang sel kolom Resto diberi bg
        # amber. Key hilang / [] → tanpa highlight (perilaku polos
        # v3.23.17–18 tetap jalan). Tipe salah → peringatan + kosong
        # (pola KategoriManual/KategoriBarang4217 audit 61-a F1).
        _resto_hl = data.get("RestoHighlight", [])
        if not isinstance(_resto_hl, list) or not all(
                isinstance(x, str) for x in _resto_hl):
            if _resto_hl:
                print("[PERINGATAN] config 'RestoHighlight' harus daftar "
                      "string [\"MLGPAR\", ...] — diabaikan (pilih resto "
                      "via kartu Highlight Resto tab ⚙️ Config)")
            _resto_hl = []
        self.RestoHighlight = _resto_hl

        # v3.23.32 — SUMBER PENGAMBILAN SALDO SO (tab ⚙️ Config, kartu
        # "Sumber Pengambilan Saldo SO"): sumber rekap BERJALAN bagian
        # 'a' query_full_rekap_mentah_so —
        #   "SaldoSOSourceMode": "folder" (DEFAULT = perilaku lama:
        #       seluruh folder Folders['RekapBerjalan'] diproses
        #       fn_rekap_mentah — '1. DEVIASI WEEKLY')
        #   "SaldoSOSourceMode": "file"   (satu workbook Rekap Mentah
        #       pilihan user, mis. 'REKAP MENTAH_01-07 DESEMBER
        #       2026_TEGAR.xlsx' — sheet 'REKAP MENTAH', NAMA RESTO dari
        #       kolom; TIDAK digabung dengan folder — XOR).
        #   "SaldoSORekapFile": path workbook itu (string; dipertahankan
        #       walau mode kembali 'folder' — bisa dipakai lagi saat
        #       beralih kembali).
        # Key hilang → "folder" senyap (config lama pra-v3.23.32 tetap
        # jalan — perilaku default TIDAK berubah). Tipe salah →
        # PERINGATAN + default (pola KategoriBarang4217 audit 61-a F1 /
        # RestoHighlight v3.23.19).
        _ssm = data.get("SaldoSOSourceMode", "folder")
        if isinstance(_ssm, str) \
                and _ssm.strip().lower() in ("folder", "file"):
            _ssm = _ssm.strip().lower()
        else:
            if _ssm not in (None, ""):
                print("[PERINGATAN] config 'SaldoSOSourceMode' harus "
                      "\"folder\" atau \"file\" — memakai default "
                      "\"folder\" (perilaku lama)")
            _ssm = "folder"
        self.SaldoSOSourceMode = _ssm
        _srf = data.get("SaldoSORekapFile", "")
        if not isinstance(_srf, str):
            print("[PERINGATAN] config 'SaldoSORekapFile' harus string "
                  "path file Excel — diabaikan (isi lewat tab ⚙️ Config "
                  "kartu Sumber Pengambilan Saldo SO)")
            _srf = ""
        self.SaldoSORekapFile = _srf.strip()

        # v3.11.9 — AUTO FILE DEVIASI BULAN LALU (user: "auto ambil file
        # deviasi bulan lalu dari folder C:\\KERJA\\1. RESTO\\99.TOOLS\\
        # DATA BASE DEVIASI\\DEVIASI_BULANAN, format nama file seperti
        # '20.AGUSTUS 2026'" + "user bisa setting jumlah file (1..12)"):
        # setelah pipeline selesai, tab ⚖ Komparasi otomatis memuat file
        # '20.{BULAN} {TAHUN}.xlsx' utk N bulan terakhir (mundur dari
        # bulan berjalan data). Jumlah = berapa BULAN mundur (1 = cuma
        # bulan lalu; 12 = setahun ke belakang). Tipe salah → PERINGATAN
        # + default (pola KategoriManual/KategoriBarang4217 audit 61-a);
        # key tak ada → default (config lama tetap jalan).
        _dbf = data.get("DeviasiBulananFolder",
                        "C:\\KERJA\\1. RESTO\\99.TOOLS\\DATA BASE DEVIASI\\"
                        "DEVIASI_BULANAN")
        if not isinstance(_dbf, str) or not _dbf.strip():
            print("[PERINGATAN] config 'DeviasiBulananFolder' harus string "
                  "path folder — memakai default bawaan")
            _dbf = ("C:\\KERJA\\1. RESTO\\99.TOOLS\\DATA BASE DEVIASI\\"
                    "DEVIASI_BULANAN")
        self.DeviasiBulananFolder = _dbf
        _dbj = data.get("DeviasiBulananJumlah", 1)
        if isinstance(_dbj, bool) or not isinstance(_dbj, int) \
                or not (1 <= _dbj <= 12):
            print("[PERINGATAN] config 'DeviasiBulananJumlah' harus angka "
                  "bulat 1–12 (berapa bulan mundur file deviasi di-auto-"
                  "muat) — memakai default 1")
            _dbj = 1
        self.DeviasiBulananJumlah = _dbj

        # v3.23.48 — NARASI CERDAS EXPORT FOLLOW UP (key
        # "FollowUpNarasi": {"aktif": true/false, "ambang": {…},
        # "teks": {kondisi: template}} — teks kolom Keterangan EXPORT
        # per kondisi anomali bisa di-custom user; istilah default
        # "kiriman" utk barang datang). Config lama tanpa key tetap
        # jalan (narasi memakai default); tipe salah → PERINGATAN +
        # kosong (pola KategoriManual/RestoHighlight audit 61-a F1).
        # Validasi detail + merge default dilakukan
        # followup_narasi.resolve_narasi_cfg (satu sumber kebenaran —
        # key ambang/template tak dikenal diperlakukan ramah di sana).
        _fnr = data.get("FollowUpNarasi", {})
        if not isinstance(_fnr, dict):
            if _fnr not in (None, ""):
                print("[PERINGATAN] config 'FollowUpNarasi' harus objek "
                      "{\"aktif\": …, \"ambang\": {…}, \"teks\": {…}} — "
                      "diabaikan (narasi memakai default; lihat contoh "
                      "di config.json)")
            _fnr = {}
        self.FollowUpNarasi = _fnr

        # v3.23.59 — FORECAST KUANTITAS 22.05 (laporan Accurate H+1
        # telat: tanggal 26, data 22.05 baru s.d. tanggal 25 → program
        # bisa menghasilkan kuantitas ESTIMASI tanggal 26 dst. dari
        # rata-rata aktual tanggal 1..tanggal terakhir aktual, per
        # pasangan NAMA RESTO × Nama Barang; masuk pipeline sebagai OUT
        # / 9.ACR supaya SALDO AKHIR + DEVIASI ikut terhitung, dengan
        # penanda Nomor "FORECAST 22.05" — jangan tercampur dgn
        # transaksi aktual).
        #   "Penjualan2205Mode": "actual" (DEFAULT — data asli 22.05
        #       TANPA perubahan hasil; config lama pra-v3.23.59 tanpa
        #       key tetap jalan persis perilaku lama)
        #     | "forecast" (aktual + baris estimasi tanggal terakhir
        #       aktual+1 .. akhir bulan)
        #   "Penjualan2205ForecastDays": jumlah hari tambahan setelah
        #       tanggal aktual terakhir (default 1; dibatasi sampai
        #       akhir bulan; 0 = tanpa hari forecast).
        # Tipe/nilai salah → PERINGATAN jelas + default (pola
        # SaldoSOSourceMode/DeviasiBulananJumlah audit 61-a).
        _pm = data.get("Penjualan2205Mode", "actual")
        if isinstance(_pm, str) \
                and _pm.strip().lower() in ("actual", "forecast"):
            _pm = _pm.strip().lower()
        else:
            if _pm not in (None, ""):
                print("[PERINGATAN] config 'Penjualan2205Mode' harus "
                      "\"actual\" atau \"forecast\" — memakai default "
                      "\"actual\" (data 22.05 tanpa forecast)")
            _pm = "actual"
        self.Penjualan2205Mode = _pm
        _pd_ = data.get("Penjualan2205ForecastDays", 1)
        if isinstance(_pd_, bool) or not isinstance(_pd_, int) \
                or not (0 <= _pd_ <= 31):
            print("[PERINGATAN] config 'Penjualan2205ForecastDays' harus "
                  "angka bulat 0–31 (jumlah hari forecast setelah tanggal "
                  "aktual terakhir) — memakai default 1")
            _pd_ = 1
        self.Penjualan2205ForecastDays = _pd_

    # --- Helper: gabungkan RootPath + subfolder ---
    def folder(self, key: str) -> str:
        """Return full path untuk folder key (e.g., 'RekapBerjalan')."""
        # FIX 6f-04 (audit 6-f): sub-key Folders hilang (config.json
        # diedit manual — blok Folders diketik ulang) dulu melempar
        # KeyError Inggris mentah dari pipeline. Pesan ramah Indonesia
        # pola v3.9.33 _wajib_hilang: sebut key + blok + petunjuk
        # (app.py on_error menampilkan pesan ini ke user).
        try:
            sub = self.Folders[key]
        except (KeyError, TypeError):
            # v3.9.59 — FIX 2f-02/2f-03: arahkan ke config.json (bukan tab
            # 'Pengaturan' yang tak ada; hapus file tidak meregenerasi).
            raise RuntimeError(
                f"config.json tidak lengkap — key folder '{key}' tidak ada "
                "di blok 'Folders' (diedit manual?). Tambahkan key itu "
                "dengan editor teks di config.json — tab ⚙️ Config hanya "
                "mengubah RootPath."
            ) from None
        return os.path.join(self.RootPath, sub)

    def sheet(self, key: str) -> str:
        """Return sheet name untuk key (e.g., 'Penjualan2205')."""
        # FIX 6f-04 (audit 6-f): mirror folder() — sub-key Sheets hilang
        # → RuntimeError pesan Indonesia (bukan KeyError mentah).
        try:
            nama = self.Sheets[key]
        except (KeyError, TypeError):
            # v3.9.59 — FIX 2f-02/2f-03: mirror folder() — pesan jujur.
            raise RuntimeError(
                f"config.json tidak lengkap — key sheet '{key}' tidak ada "
                "di blok 'Sheets' (diedit manual?). Tambahkan key itu "
                "dengan editor teks di config.json — tab ⚙️ Config hanya "
                "mengubah RootPath."
            ) from None
        return nama
