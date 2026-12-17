"""views/config_view.py — tab ⚙️ Config (PySide6).

v3.22.1 — PARITY PENUH fitur Config Tk (deep-audit finalisasi):
- Lokasi Data (RootPath) + ↻ Reload Config + 💾 Simpan Config.
- Auto File Deviasi Bulan Lalu (folder + jumlah 1–12 + Muat Sekarang).
- **Identifikasi Kategori Manual** (dulu hilang di Qt — fitur v3.11.7
  s.d. v3.11.58 Tk): daftar barang bersaldo 42.17 (folder '6. 42.17')
  + Kategori 42.17 + Kategori (app) + kolom "Di Deviasi Weekly" + Saldo
  + Status BARU + pencarian + filter dropdown (default Whitelist 42.17)
  + 🎯 Identifikasi (multi-select) + ✏️ Edit + 🗑 Hapus + instant-apply
  / instant-revert (mapping LANGSUNG diterapkan ke deviasi GR/PCS ·
  pivot · nominal · rekap selisih IN — tanpa re-run pipeline) +
  persistence config.json key 'KategoriManual' + baseline
  kategori_seen.json (penanda BARU per-run).
- Info Config (read-only, tanpa key KategoriManual).

v3.23.49 — KARTU NARASI EXPORT FOLLOW UP (user: "ini tampilkan di
ui config dong biar aku bisa edit dari situ"): edit aktif/ambang/
teks template block config 'FollowUpNarasi' + 💾 Terapkan & Simpan
(atomic write + LIVE-APPLY ctx.config — export berikutnya langsung
pakai teks baru, tanpa restart) + ↺ Kembalikan Default + validasi
placeholder (validate_narasi_teks — satu sumber kebenaran modul
business) + field ikut dirty-tracking Reload Config (pola resto).

Logika murni = src/ui/kategori_manual.py (SATU sumber kebenaran —
dipakai bersama UI Tk; hasil data identik, tanpa implementasi kedua).
"""
from __future__ import annotations

import json
import logging
import os

import pandas as pd
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

# v3.23.49 — kartu NARASI EXPORT FOLLOW UP: satu sumber kebenaran
# kontrak/validasi/merge = src.business.followup_narasi (dipakai
# bersama export — tanpa implementasi kedua).
from src.business.followup_narasi import (
    DEFAULT_AMBANG,
    DEFAULT_TEKS,
    NARASI_PLACEHOLDER,
    resolve_narasi_cfg,
    validate_narasi_teks,
)
from src.ui import kategori_manual as _katman

from ..icons import make_qicon
from ..shared import config_path
from ..widgets import (
    Card,
    DataTable,
    ask_yes_no,
    error_box,
    icon_header,
    info_box,
    install_iid_tooltip,
    make_busy_indicator,
    make_find_button,
    make_sort_menu_button,
    warn_box,
)
from ..workers import FunctionWorker, parse_deviasi_file_job

_LOG = logging.getLogger("stock_monitoring.ui_qt.config")

# Kolom daftar kiri — parity Tk kat_4217_tree (barang/kat4217/katapp/
# weekly/saldo/status).
_KAT_COLS = ["Nama Barang", "Kategori 42.17", "Kategori (app)",
             "Di Deviasi Weekly", "Saldo", "Status"]

# Label ramah kondisi narasi (urut NARASI_PLACEHOLDER; kunci = key
# config 'FollowUpNarasi.teks' — JANGAN diterjemahkan kuncinya).
_NARASI_LABEL = {
    "naik_tanpa_kiriman": "Naik tanpa kiriman",
    "turun_tanpa_keluaran": "Turun tanpa mutasi keluar",
    "turun_drastis": "Turun drastis (ada mutasi keluar)",
    "deviasi_berubah_arah": "Deviasi berubah arah",
    "deviasi_lompatan": "Deviasi berubah signifikan",
    "muncul_tanpa_sistem": "Stok fisik tanpa saldo sistem",
    "so_tidak_diinput": "SO berhenti diinput",
    "deviasi_konstan": "Deviasi konstan (selisih tetap)",
    "lanjut": "Sufiks pola berlanjut",
}


class _KategoriDialog(QDialog):
    """Dialog pilih kategori (parity Tk _kategori_dialog) — combobox
    EDITABLE (nilai dari data + mapping manual; user boleh mengetik
    kategori baru mis. 'BEBAN GAS - RESTO')."""

    def __init__(self, parent, title: str, items: list,
                 values: list, current: str = "") -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(420)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(6)
        lay.addWidget(QLabel("Barang:"))
        preview = (items[0] if len(items) == 1
                   else f"{len(items)} barang dipilih")
        lbl = QLabel(preview)
        lbl.setObjectName("hint")
        lbl.setWordWrap(True)
        lay.addWidget(lbl)
        lay.addWidget(QLabel("Kategori:"))
        self.combo = QComboBox()
        self.combo.setEditable(True)
        self.combo.addItems(values)
        self.combo.setCurrentText(current)
        lay.addWidget(self.combo)
        row = QHBoxLayout()
        row.addStretch(1)
        b_ok = QPushButton("Simpan")
        b_ok.setObjectName("accent")
        b_ok.clicked.connect(self._ok)
        row.addWidget(b_ok)
        b_cancel = QPushButton("Batal")
        b_cancel.clicked.connect(self.reject)
        row.addWidget(b_cancel)
        lay.addLayout(row)
        self._value: str | None = None

    def _ok(self) -> None:
        v = self.combo.currentText().strip()
        if not v:
            warn_box(self, "Validasi", "Kategori tidak boleh kosong.")
            return
        self._value = v
        self.accept()

    def value(self) -> str | None:
        return self._value


class ConfigViewQt(QWidget):

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._worker = None
        # Kategori manual — state sesi (parity atribut App Tk)
        self._kat_rows: list = []
        self._kat_n_buang = 0
        self._kat_seen_frame = None          # identitas frame 42.17 run
        self._kat_seen_at_run = None         # seen PRA-perluasan (v3.11.58)
        self._kat_pra_manual: dict = {}      # snapshot pra-manual (revert)
        self._kat_map_rows: list = []        # baris mapping (kanan)

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        # v3.23.6 — AUDIT UI: halaman Config panjang (4 kartu) — bungkus
        # QScrollArea supaya SELURUH konten terjangkau di layar pendek
        # (dulu: 2 kartu atas berukuran tetap + deskripsi panjang menggencet
        # tabel identifikasi sampai viewport 0-29px; kini halaman discroll
        # dan tabel diberi tinggi minimum yang layak).
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        page = QWidget()
        root_v = QVBoxLayout(page)
        root_v.setContentsMargins(0, 0, 0, 0)
        root_v.setSpacing(8)
        scroll.setWidget(page)
        root.addWidget(scroll, 1)

        # --- Lokasi Data -------------------------------------------
        c1 = Card()
        l1 = c1._lay
        l1.addWidget(icon_header("Lokasi Data (RootPath)", "folder",
                                 tooltip="Folder induk semua sumber "
                                         "data Accurate"))
        row = QHBoxLayout()
        self._ed_root = QLineEdit()
        row.addWidget(self._ed_root, 1)
        b_browse = QPushButton("📂 Browse…")
        b_browse.clicked.connect(self._browse)
        row.addWidget(b_browse)
        b_reload = QPushButton("↻ Reload Config")
        b_reload.setToolTip(
            "Baca ulang config.json ke form (buangkan perubahan yang "
            "belum disimpan). v3.23.16: mapping 'KategoriManual' yang "
            "diedit manual di config.json LANGSUNG diterapkan ke tab "
            "aktif (deviasi GR/PCS · pivot · nominal · rekap selisih IN) "
            "— tanpa re-run pipeline — setelah tombol ini ditekan. "
            "v3.23.45: bila ada perubahan yang belum disimpan, muncul "
            "dialog konfirmasi sebelum form dimuat ulang.")
        b_reload.clicked.connect(self._on_reload_clicked)
        row.addWidget(b_reload)
        b_save = QPushButton("💾 Simpan Config")
        b_save.setObjectName("accent")
        b_save.clicked.connect(self._save)
        row.addWidget(b_save)
        l1.addLayout(row)
        root_v.addWidget(c1)

        # --- Sumber Pengambilan Saldo SO (v3.23.32) ------------------
        # user: saldo SO (bagian 'berjalan' query Full Rekap Mentah SO)
        # bisa diambil dari SATU file Rekap Mentah pilihan, bukan folder
        # '1. DEVIASI WEEKLY'. Default TETAP folder (perilaku lama);
        # mode File XOR — tidak pernah digabung dua sumber.
        root_v.addWidget(self._build_saldo_source_card())

        # --- Auto File Dev Bulanan -------------------------------------------
        c2 = Card()
        l2 = c2._lay
        l2.addWidget(icon_header(
            "Auto File Deviasi Bulan Lalu", "table",
            tooltip="Folder file deviasi resmi (kolom 'Dev. Bulan Lalu')"))
        row2 = QHBoxLayout()
        self._ed_dev = QLineEdit()
        row2.addWidget(self._ed_dev, 1)
        self._spin_n = QSpinBox()
        self._spin_n.setRange(1, 12)
        self._spin_n.setValue(1)
        row2.addWidget(QLabel("Jumlah File (bulan mundur)"))
        row2.addWidget(self._spin_n)
        b_load = QPushButton("📂 Muat Sekarang")
        b_load.clicked.connect(self._load_dev)
        row2.addWidget(b_load)
        l2.addLayout(row2)
        self._lbl_dev = QLabel("Belum ada file dimuat.")
        self._lbl_dev.setObjectName("hint")
        l2.addWidget(self._lbl_dev)
        root_v.addWidget(c2)

        # --- Highlight Resto (v3.23.19) -------------------------------
        # user: "tambahkan fitur highlight nama resto dong. jadi ada
        # config di awal supaya aku bisa pilih resto mana yang mau aku
        # highlight di kolom nama resto pada tab deviasi gr dan deviasi
        # pcs" — pilihan resto → sel kolom Resto tab 📦/🧩 bg amber
        # (resto_khusus_cells engine), persist config.json 'RestoHighlight'.
        root_v.addWidget(self._build_resto_highlight_card())

        # --- Narasi Export Follow Up (v3.23.49) ------------------------
        # user: "ini tampilkan di ui config dong biar aku bisa edit
        # dari situ" — kartu edit block config 'FollowUpNarasi'
        # (aktif/ambang/teks template per kondisi) + Terapkan & Simpan.
        root_v.addWidget(self._build_narasi_card())

        # --- Identifikasi Kategori Manual (v3.22.1 — parity Tk) ----
        root_v.addWidget(self._build_kategori_card(), 1)

        # --- Info ----------------------------------------------------
        c3 = Card()
        l3 = c3._lay
        l3.addWidget(icon_header("Info Config (read-only)", "info"))
        self._info = DataTable()
        self._info.setEditTriggers(self._info.EditTrigger.NoEditTriggers)
        # v3.23.6 — AUDIT UI: tinggi minimum layak.
        self._info.setMinimumHeight(200)
        l3.addWidget(self._info, 1)
        root_v.addWidget(c3, 1)

        self._load_current()
        # Data pipeline baru → refresh card kategori (parity Tk
        # _on_pipeline_done → _refresh_kategori_manual_card).
        ctx.data_ready.connect(self._refresh_kategori_manual_card)
    # ============================================================
    # Card: Sumber Pengambilan Saldo SO (v3.23.32)
    # ============================================================
    def _build_saldo_source_card(self) -> QWidget:
        """Radio Folder (default, perilaku lama) vs File Rekap Mentah
        (satu workbook pilihan). Persist config.json keys
        'SaldoSOSourceMode' + 'SaldoSORekapFile' (via 💾 Simpan Config —
        path file TIDAK dihapus saat kembali ke mode Folder, supaya
        bisa dipakai lagi saat beralih kembali)."""
        from PySide6.QtWidgets import QRadioButton

        c = Card()
        lay = c._lay
        lay.addWidget(icon_header(
            "Sumber Pengambilan Saldo SO", "file",
            tooltip="Sumber rekap BERJALAN untuk Saldo SO (bagian "
                    "'berjalan' query Full Rekap Mentah SO) — folder "
                    "'1. DEVIASI WEEKLY' (default) atau satu file "
                    "Rekap Mentah pilihan"))
        desc = QLabel(
            "Saldo SO (SO + BARANG MASUK berjalan) bisa diambil dari "
            "satu file Rekap Mentah pilihan (mis. 'REKAP MENTAH_01-07 "
            "DESEMBER 2026_TEGAR.xlsx' — sheet 'REKAP MENTAH', NAMA "
            "RESTO dibaca dari kolom). Default = Folder Deviasi Weekly "
            "(semua file diproses — perilaku lama). Kedua sumber "
            "EKSKLUSIF: mode File tidak menjumlahkan isi folder. "
            "Rekap bulan lalu ('1.12 Rekap Mentah Bulan Lalu') selalu "
            "dari folder. Tersimpan di config.json keys "
            "'SaldoSOSourceMode' + 'SaldoSORekapFile'.")
        desc.setObjectName("hint")
        desc.setWordWrap(True)
        lay.addWidget(desc)

        self._rb_saldo_folder = QRadioButton(
            "Folder Deviasi Weekly (default — seluruh folder diproses)")
        self._rb_saldo_folder.setToolTip(
            "Perilaku lama: folder RootPath + '1. DEVIASI WEEKLY' "
            "diproses fn_rekap_mentah (file per-resto + workbook "
            "gabungan fallback).")
        self._rb_saldo_file = QRadioButton(
            "File Rekap Mentah (satu workbook pilihan)")
        self._rb_saldo_file.setToolTip(
            "HANYA workbook terpilih yang dibaca (sheet 'REKAP MENTAH' "
            "prioritas; NAMA RESTO dari kolom). Folder Deviasi Weekly "
            "TIDAK ikut dibaca.")
        lay.addWidget(self._rb_saldo_folder)
        lay.addWidget(self._rb_saldo_file)

        row = QHBoxLayout()
        self._ed_saldo_file = QLineEdit()
        self._ed_saldo_file.setPlaceholderText(
            "Path file Rekap Mentah (.xlsx / .xls / .xlsm / .xlsb)…")
        self._ed_saldo_file.textChanged.connect(
            self._saldo_file_validate)
        row.addWidget(self._ed_saldo_file, 1)
        self._btn_saldo_browse = QPushButton("📂 Browse…")
        self._btn_saldo_browse.clicked.connect(self._saldo_file_browse)
        row.addWidget(self._btn_saldo_browse)
        lay.addLayout(row)

        self._lbl_saldo_file = QLabel("")
        self._lbl_saldo_file.setObjectName("hint")
        self._lbl_saldo_file.setWordWrap(True)
        lay.addWidget(self._lbl_saldo_file)
        self._lbl_saldo_folder = QLabel("")
        self._lbl_saldo_folder.setObjectName("hint")
        self._lbl_saldo_folder.setWordWrap(True)
        lay.addWidget(self._lbl_saldo_folder)

        # toggle: kontrol file hanya aktif di mode File; label folder
        # selalu tampil (info). Path TIDAK pernah dibersihkan otomatis.
        self._rb_saldo_folder.toggled.connect(
            self._saldo_source_mode_changed)
        self._saldo_source_mode_changed()
        return c

    def _saldo_source_mode(self) -> str:
        return "file" if self._rb_saldo_file.isChecked() else "folder"

    def _saldo_source_mode_changed(self) -> None:
        is_file = self._rb_saldo_file.isChecked()
        self._ed_saldo_file.setEnabled(is_file)
        self._btn_saldo_browse.setEnabled(is_file)
        # label folder aktif: alamat folder yang akan dipakai (mode
        # Folder) / alamat file terpilih (mode File)
        try:
            with open(config_path(), encoding="utf-8") as f:
                _cfg = json.load(f)
        except Exception:
            _cfg = {}
        _root = str(_cfg.get("RootPath", "") or "")
        _sub = str((_cfg.get("Folders") or {}).get(
            "RekapBerjalan", "1. DEVIASI WEEKLY"))
        _folder = os.path.join(_root, _sub) if _root else _sub
        if is_file:
            self._lbl_saldo_folder.setText(
                f"Mode aktif: FILE (folder '{_sub}' TIDAK dibaca utk "
                "Saldo SO berjalan; rekap bulan lalu tetap folder).")
        else:
            self._lbl_saldo_folder.setText(
                f"Mode aktif: FOLDER » {_folder}")
        self._saldo_file_validate()

    def _saldo_file_browse(self) -> None:
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(
            self, "Pilih File Rekap Mentah (Saldo SO)",
            self._ed_saldo_file.text().strip() or "",
            "Workbook Excel (*.xlsx *.xls *.xlsm *.xlsb);;Semua File (*)")
        if path:
            self._ed_saldo_file.setText(path)

    def _saldo_file_validate(self) -> None:
        """Validasi live file terpilih: ada/tidak + nama + lokasi +
        status (✓ / ✗ jelas). Kosong → arahan isi path."""
        path = self._ed_saldo_file.text().strip()
        if not self._rb_saldo_file.isChecked():
            if path:
                self._lbl_saldo_file.setText(
                    f"Path tersimpan (tidak aktif di mode Folder): "
                    f"{os.path.basename(path)}")
            else:
                self._lbl_saldo_file.setText("")
            return
        if not path:
            self._lbl_saldo_file.setText(
                "✗ Path file belum diisi — pilih lewat 📂 Browse… "
                "(pipeline akan BERHENTI dengan pesan jelas bila path "
                "kosong saat mode File aktif — tidak ada fallback ke "
                "folder).")
            return
        if not os.path.isfile(path):
            self._lbl_saldo_file.setText(
                f"✗ File TIDAK ditemukan: {path} — pipeline akan "
                "BERHENTI dengan pesan jelas (tidak ada fallback ke "
                "folder). Cek path/ubah nama kembali.")
            return
        _ext = os.path.splitext(path)[1].lower()
        if _ext not in (".xlsx", ".xls", ".xlsm", ".xlsb"):
            self._lbl_saldo_file.setText(
                f"✗ Bukan workbook Excel (.{_ext}) — yang didukung: "
                ".xlsx / .xls / .xlsm / .xlsb.")
            return
        try:
            size = os.path.getsize(path)
            size_s = (f"{size / 1024 / 1024:.1f} MB" if size >= 1024 * 1024
                      else f"{size / 1024:.0f} KB")
        except OSError:
            size_s = "?"
        self._lbl_saldo_file.setText(
            f"✓ File ditemukan: {os.path.basename(path)} — "
            f"{os.path.dirname(path)} ({size_s}). "
            "Struktur, identitas resto/barang, dan kecocokan periode "
            "divalidasi saat Proses dijalankan.")

    # ============================================================
    # Card: Identifikasi Kategori Manual
    # ============================================================
    def _build_kategori_card(self) -> QWidget:
        c = Card()
        lay = c._lay
        lay.addWidget(icon_header("Identifikasi Kategori Manual", "target"))
        desc = QLabel(
            "Daftar barang bersaldo dari file 42.17 — kolom ✓/✗ = nama "
            "ada/belum di folder deviasi weekly (✗ merah di urutan paling "
            "atas, disusul tanpa kategori → BARU → nama). Default filter = "
            "Whitelist 42.17 (scope pipeline — sama seperti filter "
            "kategori 42.17). Baris amber belum punya kategori app: klik "
            "🎯 Identifikasi… untuk mengisi (prioritas tertinggi, "
            "diterapkan mulai run pipeline berikutnya); mapping bisa "
            "diedit / dihapus kapan saja.")
        desc.setObjectName("hint")
        desc.setWordWrap(True)
        lay.addWidget(desc)

        grid = QHBoxLayout()
        grid.setSpacing(10)

        # KIRI — barang bersaldo 42.17
        left = QVBoxLayout()
        left.addWidget(QLabel("Barang bersaldo 42.17 (folder "
                              "'6. 42.17')"))
        srow = QHBoxLayout()
        self._kat_search = QLineEdit()
        self._kat_search.setPlaceholderText("Cari nama barang / "
                                            "kategori…")
        self._kat_search.textChanged.connect(self._kategori_filter_apply)
        self._kat_search.returnPressed.connect(self._kategori_filter_apply)
        srow.addWidget(self._kat_search, 1)
        self._kat_4217_filter = QComboBox()
        self._kat_4217_filter.setMinimumWidth(150)
        self._kat_4217_filter.currentIndexChanged.connect(
            self._kategori_filter_apply)
        srow.addWidget(self._kat_4217_filter)
        b_clear = QPushButton()
        b_clear.setIcon(make_qicon("close", 14))
        b_clear.setToolTip("Kosongkan pencarian + kembalikan filter "
                           "kategori 42.17 ke default (Whitelist 42.17)")
        b_clear.clicked.connect(self._kategori_search_clear)
        srow.addWidget(b_clear)
        # v3.23.25 — tombol urut EKSPLISIT + tombol cari utk daftar
        # kategori (konsistensi SEMUA tab — permintaan user: klik header
        # JANGAN sort, sediakan tombol khusus; 🔍 Cari di semua tab).
        # QLineEdit di atas = filter live; 🔍 Cari = popup navigasi sel
        # (dua mekanisme beda tujuan, hidup berdampingan).
        srow.addWidget(make_sort_menu_button(lambda: self._kat_tbl))
        srow.addWidget(make_find_button(lambda: self._kat_tbl))
        # v3.23.20 — indikator lokal saat refresh daftar kategori
        # berjalan (deep audit loading SEMUA compute worker — profil
        # 120k: rows_4217 ≈ 745ms di background; pola v3.23.7 §5).
        self._kat_prog, self._kat_lbl_busy = make_busy_indicator(
            "Memuat daftar kategori…")
        srow.addWidget(self._kat_prog)
        srow.addWidget(self._kat_lbl_busy)
        left.addLayout(srow)
        self._kat_tbl = DataTable()
        self._kat_tbl.setEditTriggers(
            self._kat_tbl.EditTrigger.NoEditTriggers)
        # v3.23.6 — AUDIT UI: tinggi minimum layak (dulu digencet 0-29px)
        self._kat_tbl.setMinimumHeight(240)
        self._kat_tbl.model_().set_dataframe(pd.DataFrame(
            columns=_KAT_COLS))
        self._kat_tbl.model_().set_row_colors(self._kat_row_colors)
        left.addWidget(self._kat_tbl, 1)
        lbtn = QHBoxLayout()
        self._btn_ident = QPushButton("🎯 Identifikasi…")
        self._btn_ident.setObjectName("accent")
        self._btn_ident.setIcon(make_qicon("target", 14))
        self._btn_ident.clicked.connect(self._kategori_identify)
        lbtn.addWidget(self._btn_ident)
        lbtn.addStretch(1)
        left.addLayout(lbtn)
        grid.addLayout(left, 3)

        # KANAN — mapping manual tersimpan
        right = QVBoxLayout()
        right.addWidget(QLabel("Mapping manual tersimpan (config.json)"))
        self._kat_map_tbl = DataTable()
        self._kat_map_tbl.setEditTriggers(
            self._kat_map_tbl.EditTrigger.NoEditTriggers)
        # v3.23.6 — AUDIT UI: tinggi minimum layak (dulu digencet 0-29px)
        self._kat_map_tbl.setMinimumHeight(240)
        self._kat_map_tbl.model_().set_dataframe(pd.DataFrame(
            columns=["Nama Barang", "Kategori manual"]))
        right.addWidget(self._kat_map_tbl, 1)
        rbtn = QHBoxLayout()
        self._btn_edit = QPushButton("✏️ Edit…")
        self._btn_edit.setIcon(make_qicon("edit", 14))
        self._btn_edit.clicked.connect(self._kategori_edit)
        rbtn.addWidget(self._btn_edit)
        self._btn_del = QPushButton("🗑 Hapus")
        self._btn_del.setIcon(make_qicon("trash", 14))
        self._btn_del.clicked.connect(self._kategori_delete)
        rbtn.addWidget(self._btn_del)
        rbtn.addStretch(1)
        right.addLayout(rbtn)
        grid.addLayout(right, 2)

        wrap = QWidget()
        h = QHBoxLayout(wrap)
        h.setContentsMargins(0, 0, 0, 0)
        h.addLayout(grid)
        lay.addWidget(wrap, 1)

        self._kat_status = QLabel("—")
        self._kat_status.setObjectName("hint")
        self._kat_status.setWordWrap(True)
        lay.addWidget(self._kat_status)
        return c

    # ------------------------------------------------------------
    # Data / rows
    # ------------------------------------------------------------
    # v3.23.20 — indikator lokal worker rows_4217 (pola v3.23.7 §5).
    def _kat_busy_on(self) -> None:
        self._kat_prog.show()
        self._kat_lbl_busy.show()

    def _kat_busy_off(self) -> None:
        """Matikan indikator lokal (dipanggil di SEMUA jalur akhir
        gen-matching: sukses / gagal) — tak ada spinner abadi; jalur
        hasil-basi TIDAK menyentuh (worker baru pemilik indikator)."""
        self._kat_prog.hide()
        self._kat_lbl_busy.hide()

    def _kategori_has_data(self) -> bool:
        df = self.ctx.kategori_4217_df
        return (df is not None and not getattr(df, "empty", True)
                and "Nama Barang" in getattr(df, "columns", []))

    def _refresh_kategori_manual_card(self) -> None:
        """Isi ulang daftar 42.17 + mapping + status (parity Tk
        _refresh_kategori_manual_card — termasuk baseline seen per-run
        v3.11.58: seen PRA-perluasan di-cache per frame; perluasan file
        hanya saat data 42.17 berganti).

        v3.23.6 — AUDIT RESPONSIVENESS (task §4): ``rows_4217`` adalah
        pandas murni (profil 120k: 745ms — normalisasi nama 120k baris +
        dedup kategori) dan dulu berjalan SINKRON di slot data_ready →
        kini dihitung di FunctionWorker (background); penerapan widget
        (populate tree/filter/tabel/status) tetap di GUI thread via
        slot ``done``. Guard generasi: hasil worker basi (data baru /
        aksi identifikasi men-trigger refresh lain) DIBUANG — refresh
        terbaru selalu menang (parity pola _gen view lain)."""
        try:
            cfg_path = config_path()
            seen = _katman.seen_load(cfg_path)
            frame = self.ctx.kategori_4217_df
            run_baru = (frame is not None
                        and frame is not self._kat_seen_frame)
            if run_baru:
                self._kat_seen_frame = frame
                self._kat_seen_at_run = seen
            seen_ref = self._kat_seen_at_run
            append1_df = self.ctx.append1_df
            rekap_barangs = self.ctx.rekap_barangs
            self._kat_gen = getattr(self, "_kat_gen", 0) + 1
            gen = self._kat_gen
            # v3.23.20 — indikator lokal ON (hilang di SEMUA jalur
            # akhir: done normal / done hasil-basi / on_fail).
            self._kat_busy_on()

            def work():
                manual = _katman.manual_map(cfg_path)
                rows, n_buang = _katman.rows_4217(
                    frame, append1_df, manual, seen_ref, rekap_barangs)
                km = _katman.manual_map(cfg_path)
                return {"rows": rows, "n_buang": n_buang,
                        "km": km, "run_baru": run_baru, "seen": seen}

            def done(res: dict):
                if gen != getattr(self, "_kat_gen", 0):
                    # v3.23.20 — hasil basi: indikator TIDAK disentuh
                    # (worker BARU yang memilikinya — done/on_fail-nya
                    # yang mematikan; menutup di sini mematikan spinner
                    # worker yang masih berjalan).
                    return   # refresh lebih baru menang — buang hasil basi
                try:
                    rows = res["rows"]
                    n_buang = res["n_buang"]
                    km = res["km"]
                    run_baru = res["run_baru"]
                    seen = res["seen"]
                    self._kat_rows = rows
                    self._kat_n_buang = n_buang
                    if run_baru and rows:
                        cur = {_katman.kat_norm(r["barang"])
                               for r in rows}
                        if seen is None:
                            _katman.seen_save(config_path(), cur)
                        elif not cur <= seen:
                            _katman.seen_save(config_path(),
                                              seen | cur)
                    self._kat_4217_refresh_filter_values(rows)
                    self._kat_populate_4217_tree()
                    self._kat_map_rows = [(k, km[k]) for k in sorted(km)]
                    map_df = pd.DataFrame(
                        self._kat_map_rows, columns=["Nama Barang",
                                                     "Kategori manual"])
                    self._kat_map_tbl.model_().set_dataframe(
                        map_df if not map_df.empty
                        else pd.DataFrame(columns=["Nama Barang",
                                                   "Kategori manual"]))
                    n_blank = sum(1 for r in rows if r["blank"])
                    n_baru = sum(1 for r in rows if r["baru"])
                    n_nowk = sum(1 for r in rows if not r["inweekly"])
                    buang = (f" · {n_buang} non-stok dibuang"
                             if n_buang else "")
                    self._kat_status.setText(
                        f"{len(rows)} barang bersaldo 42.17 · {n_nowk} "
                        f"belum di deviasi weekly · {n_blank} tanpa "
                        f"kategori (perlu identifikasi) · {n_baru} BARU"
                        f"{buang} · {len(km)} mapping manual tersimpan "
                        "— mapping/edit/hapus LANGSUNG diterapkan ke "
                        "tab aktif (deviasi GR/PCS · pivot · nominal · "
                        "rekap selisih IN) dan permanen di run pipeline "
                        "berikutnya.")
                except Exception:
                    _LOG.exception("refresh kategori manual card gagal")
                    self._kat_status.setText(
                        "⚠ Gagal menyegarkan daftar kategori (lihat log).")
                self._kat_busy_off()

            def on_fail(msg: str, _tb: str) -> None:
                if gen != getattr(self, "_kat_gen", 0):
                    return
                self._kat_busy_off()
                _LOG.error("rows_4217 worker gagal: %s", msg)
                self._kat_status.setText(
                    "⚠ Gagal menyegarkan daftar kategori (lihat log).")

            self._kat_worker = FunctionWorker(work, parent=self)
            self._kat_worker.done.connect(done)
            self._kat_worker.failed.connect(on_fail)
            self._kat_worker.finished.connect(self._kat_worker.deleteLater)
            self._kat_worker.start()
        except Exception:
            _LOG.exception("refresh kategori manual card gagal")
            # audit — kontrak no-eternal-spinner: exception SEBELUM
            # worker dibuat (mis. rows_4217 import) meninggalkan
            # indikator ON selamanya → matikan di jalur ini juga.
            self._kat_busy_off()
            self._kat_status.setText("⚠ Gagal menyegarkan daftar "
                                     "kategori (lihat log).")

    def _kat_row_colors(self, rec: dict):
        """Pewarnaan baris (parity tag Tk): BARU/✗-weekly merah,
        blank amber."""
        try:
            iid = str(rec.get("__iid", ""))
            idx = int(iid.replace("kat_", "")) if iid.startswith(
                "kat_") else -1
            r = self._kat_rows[idx] if 0 <= idx < len(
                self._kat_rows) else None
            if r is None:
                return (None, None, False)
            if r["baru"] or not r["inweekly"]:
                return ("#b91c1c", None, False)
            if r["blank"]:
                return ("#b45309", None, False)
        except Exception:
            pass
        return (None, None, False)

    def _kat_4217_refresh_filter_values(self, rows: list) -> None:
        """Segarkan combobox filter kategori 42.17 (parity Tk): default
        'Whitelist 42.17' + 'Semua' + kategori unik + '(Tanpa Kategori
        42.17)' bila ada baris kosong; seleksi valid dipertahankan."""
        vals = [_katman.KAT_4217_FILTER_WL, _katman.KAT_4217_FILTER_ALL]
        vals.extend(sorted({r["kat4217"] for r in rows if r["kat4217"]}))
        if any(not r["kat4217"] for r in rows):
            vals.append(_katman.KAT_4217_FILTER_BLANK)
        cb = self._kat_4217_filter
        cb.blockSignals(True)
        cur = cb.currentText()
        if [cb.itemText(i) for i in range(cb.count())] != vals:
            cb.clear()
            cb.addItems(vals)
        if cur not in vals:
            cb.setCurrentText(_katman.KAT_4217_FILTER_WL)
        else:
            cb.setCurrentText(cur)
        cb.blockSignals(False)

    def _kategori_filter_apply(self, *_a) -> None:
        """Pencarian + dropdown — repopulasi tanpa recompute rows /
        tanpa menyentuh file seen (parity Tk)."""
        if self._kat_rows or self._kategori_has_data():
            self._kat_populate_4217_tree()

    def _kategori_search_clear(self) -> None:
        self._kat_search.clear()
        self._kat_4217_filter.setCurrentText(
            _katman.KAT_4217_FILTER_WL)
        self._kategori_filter_apply()

    def _kat_populate_4217_tree(self) -> None:
        """Isi tabel daftar 42.17 dari self._kat_rows dgn FILTER aktif
        (pencarian substring case-insensitive atas nama + kategori 42.17
        + kategori app — AND dropdown kategori 42.17)."""
        rows = self._kat_rows
        q = self._kat_search.text().strip().lower()
        _f42 = (self._kat_4217_filter.currentText().strip()
                or _katman.KAT_4217_FILTER_ALL)
        wl = _katman.whitelist(config_path())
        shown: list[dict] = []
        for i, r in enumerate(rows):
            if q and q not in " ".join(
                    (r["barang"], r["kat4217"],
                     r["katapp"])).lower():
                continue
            if _f42 == _katman.KAT_4217_FILTER_BLANK:
                if r["kat4217"]:
                    continue
            elif _f42 == _katman.KAT_4217_FILTER_WL:
                if (not r["kat4217"]
                        or not _katman.whitelist_match(r["kat4217"],
                                                       wl)):
                    continue
            elif _f42 != _katman.KAT_4217_FILTER_ALL \
                    and r["kat4217"] != _f42:
                continue
            r2 = dict(r)
            r2["__i"] = i
            shown.append(r2)
        if rows and not shown:
            shown = [{"barang": f"(tidak ada barang cocok filter "
                                f"'{q or _f42}')", "__i": -1}]
        if not rows and not self._kategori_has_data():
            shown = [{"barang": "(belum ada data 42.17 — jalankan "
                                "MULAI PROSES)", "__i": -1}]
        df = pd.DataFrame([{
            "Nama Barang": r.get("barang", ""),
            "Kategori 42.17": r.get("kat4217", "") or "-",
            "Kategori (app)": r.get("katapp", "") or "-",
            "Di Deviasi Weekly": ("✓" if r.get("inweekly")
                                  else "✗"),
            "Saldo": _katman.fmt_saldo(r.get("saldo", 0)),
            "Status": "BARU" if r.get("baru") else "",
            "__iid": f"kat_{r.get('__i', -1)}",
        } for r in shown])
        self._kat_tbl.model_().set_row_key_column("__iid")
        # v3.23.7 — task §3: lewat table.set_dataframe (auto-fit kolom
        # + profil prioritas: Nama Barang/kategori dibesarkan; kolom
        # sekunder 'Saldo'/'Status' disembunyikan dulu saat sempit).
        # '__iid' otomatis disembunyikan (prefix __) — jalur manual lama
        # (setColumnHidden get_loc) tak diperlukan lagi.
        self._kat_tbl.set_dataframe(
            df if not df.empty else pd.DataFrame(columns=_KAT_COLS),
            narrow_hide=["Saldo", "Status", "Di Deviasi Weekly"],
            priority_cols=["Nama Barang", "Kategori 42.17",
                           "Kategori (app)"])

    def _kat_selected_rows(self) -> list[dict]:
        """Baris data terpilih di daftar kiri (via __iid).

        v3.23.6 — seleksi kini level-SEL (parity Tk v3.9.35): klik sel
        memilih sel, bukan baris penuh → pakai selected_data_rows()
        (distinct baris dari seleksi sel; fallback currentIndex)."""
        sm = self._kat_tbl.selectionModel()
        if sm is None:
            return []
        out = []
        df = self._kat_tbl.model_().dataframe
        if df is None or df.empty or "__iid" not in df.columns:
            return []
        col = list(df.columns).index("__iid")
        for r in self._kat_tbl.selected_data_rows():
            iid = str(df.iat[r, col])
            if iid.startswith("kat_"):
                i = int(iid[4:])
                if 0 <= i < len(self._kat_rows):
                    out.append(self._kat_rows[i])
        return out

    # ------------------------------------------------------------
    # Aksi: Identifikasi / Edit / Hapus
    # ------------------------------------------------------------
    def _kategori_identify(self) -> None:
        """🎯 Identifikasi — barang terpilih diberi kategori (multi-
        select: semua terpilih dapat kategori sama; boleh menimpa yang
        sudah ber-kategori — prioritas tertinggi LANGKAH 5d)."""
        items = [r["barang"] for r in self._kat_selected_rows()]
        if not items:
            warn_box(self, "Identifikasi Kategori",
                     "Pilih dulu barang (bisa lebih dari satu) di "
                     "daftar 'Barang bersaldo 42.17'.")
            return
        kat = self._kategori_dialog("Identifikasi Kategori", items)
        if not kat:
            return
        if self._kategori_manual_save({b: kat for b in items}):
            n = self._apply_kategori_manual_live()
            # v3.23.46 — refresh kartu SETELAH mutasi in-place (lihat
            # _kategori_manual_save): worker rows_4217 kini membaca
            # KATEGORI hasil-mutasi, bukan tengah-mutasi.
            self._refresh_kategori_manual_card()
            self.ctx.log(f"[KATEGORI MANUAL] {len(items)} barang → "
                         f"'{kat}' (config.json · {n:,} baris langsung "
                         "diterapkan ke tampilan aktif)")
            self.ctx.set_status(
                f"✓ {len(items)} barang → kategori '{kat}' "
                f"({n:,} baris langsung diterapkan)", "done")

    def _kategori_edit(self) -> None:
        """✏️ Edit — ubah kategori mapping tersimpan (dialog ter-prefill
        nilai lama; batal = mapping sebelumnya tak tersentuh)."""
        sel = self._kat_selected_map_rows()
        if not sel:
            warn_box(self, "Edit Kategori Manual",
                     "Pilih mapping yang mau diedit di daftar 'Mapping "
                     "manual tersimpan'.")
            return
        updates = {}
        for name, old in sel:
            kat = self._kategori_dialog("Edit Kategori Manual", [name],
                                        current=old)
            if not kat:
                return
            updates[name] = kat
        if updates and self._kategori_manual_save(updates):
            n = self._apply_kategori_manual_live()
            # v3.23.46 — refresh kartu SETELAH mutasi (parity
            # _kategori_identify).
            self._refresh_kategori_manual_card()
            self.ctx.log(f"[KATEGORI MANUAL] {len(updates)} mapping "
                         f"diubah (config.json · {n:,} baris langsung "
                         "diterapkan)")

    def _kategori_delete(self) -> None:
        """🗑 Hapus — buang mapping manual (barang kembali ke kategori
        otomatis; INSTANT-REVERT v3.11.58: nilai pra-manual dipulihkan
        dari snapshot sesi bila ada)."""
        sel = self._kat_selected_map_rows()
        if not sel:
            warn_box(self, "Hapus Kategori Manual",
                     "Pilih mapping yang mau dihapus di daftar 'Mapping "
                     "manual tersimpan'.")
            return
        names = [n for n, _k in sel]
        msg = (f"Hapus identifikasi manual utk:\n\n{names[0]}?"
               if len(names) == 1
               else f"Hapus {len(names)} identifikasi manual?")
        if not ask_yes_no(self, "Hapus Kategori Manual", msg):
            return
        if self._kategori_manual_save({}, removes=names):
            n = _katman.revert_live(self.ctx.append1_df, names,
                                    self._kat_pra_manual)
            self._refresh_kategori_manual_card()
            # v3.23.5 — AUDIT FIX 2-a#5 (P1): HAPUS juga men-broadcast
            # on_kategori_manual_changed ke SEMUA view ber-kategori
            # (deviasi GR/PCS · pivot · nominal · rekap IN · radar
            # [v3.23.41]) — dulu hanya
            # kartu config sendiri yang di-refresh: data append1 sudah
            # di-revert in-place TAPI tabel-tabel masih menampilkan
            # kategori manual terhapus + cache combo kategori deviasi
            # (v3.23.4) tidak ter-invalidasi sampai run pipeline
            # berikutnya (parity Tk _kategori_revert_manual_live yang
            # lahir dari keluhan user 'hapus tidak bekerja').
            for view in self._kategori_views():
                fn = getattr(view, "on_kategori_manual_changed", None)
                if callable(fn):
                    try:
                        fn()
                    except Exception:
                        _LOG.debug("on_kategori_manual_changed gagal "
                                   "(hapus)", exc_info=True)
            extra = ("" if n else
                     " — nilai otomatis tidak tersimpan di sesi ini, "
                     "sepenuhnya segar setelah run pipeline berikutnya")
            self.ctx.log(f"[KATEGORI MANUAL] {len(names)} mapping "
                         f"dihapus (config.json · {n:,} baris "
                         f"dipulihkan ke kategori otomatis "
                         f"pra-manual{extra})")

    def _kat_selected_map_rows(self) -> list:
        """(nama, kategori) mapping terpilih di daftar kanan."""
        sm = self._kat_map_tbl.selectionModel()
        if sm is None:
            return []
        out = []
        df = self._kat_map_tbl.model_().dataframe
        if df is None or df.empty:
            return []
        for r in self._kat_map_tbl.selected_data_rows():
            try:
                out.append((str(df.iat[r, 0]), str(df.iat[r, 1])))
            except Exception:
                pass
        return out

    def _kategori_dialog(self, title: str, items: list,
                         current: str = "") -> str | None:
        """Dialog pilih kategori — nilai dari data run + mapping manual
        (rekap kanonik di depan; editable)."""
        values = _katman.kategori_values(self.ctx.append1_df,
                                         _katman.manual_map(config_path()))
        dlg = _KategoriDialog(self, title, items, values, current)
        ok = dlg.exec()
        return dlg.value() if ok else None

    # ------------------------------------------------------------
    # Persistence + instant apply/revert
    # ------------------------------------------------------------
    def _kategori_manual_save(self, updates: dict, removes=()) -> bool:
        """Tulis mapping manual ke config.json (delegasi modul murni;
        error → dialog).

        v3.23.46 — AUDIT DEEP FIX: kartu TIDAK lagi di-refresh di sini.
        _refresh_kategori_manual_card memulai worker rows_4217 yang
        MEMBACA ctx.append1_df, sementara pemanggil sesudahnya menyentuh
        df itu IN-PLACE di GUI thread (apply_live/revert_live menulis
        kolom KATEGORI) → pandas dibaca+ditulis bersamaan satu objek
        (pandas hanya reader-safe: app_map bisa setengah-lama/setengah-
        baru, worker kadang gagal). Pemanggil kini refresh kartu SETELAH
        mutasi selesai (urutan: save → apply/revert → refresh kartu)."""
        ok, err = _katman.manual_save(config_path(), updates, removes)
        if not ok:
            error_box(self, "Gagal Simpan", err)
            return False
        return True

    def _apply_kategori_manual_live(self) -> int:
        """Terapkan KategoriManual ke ctx.append1_df in-place + refresh
        view ber-kategori (INSTANT-APPLY v3.11.44 — parity Tk)."""
        n = _katman.apply_live(self.ctx.append1_df,
                               _katman.manual_map(config_path()),
                               self._kat_pra_manual)
        for view in self._kategori_views():
            fn = getattr(view, "on_kategori_manual_changed", None)
            if callable(fn):
                try:
                    fn()
                except Exception:
                    _LOG.debug("on_kategori_manual_changed gagal",
                               exc_info=True)
        return n

    def _kategori_views(self) -> list:
        """View ber-kategori (deviasi GR/PCS · pivot · nominal · rekap
        selisih IN) — dari MainWindow._views bila tersedia.

        v3.23.41 — FIX BUG 3 (P2): RADAR ANOMALI kini ikut menerima
        broadcast on_kategori_manual_changed — dulu TIDAK terdaftar:
        combo kategori radar + _rows_all (snapshot kategori per baris
        dibangun _pair_kategori_map saat _refresh) mempertahankan
        kategori pra-manual sampai refresh penuh berikutnya (re-run
        pipeline / ubah H), padahal filter kategori radar membaca
        snapshot tersimpan itu (bukan membaca ulang DataFrame sumber)."""
        win = self.window()
        views = getattr(win, "_views", None)
        if isinstance(views, dict):
            return [views[k] for k in ("dev_gr", "dev_pcs", "pivot",
                                       "nominal", "in_selisih", "radar")
                    if k in views]
        return []

    # ------------------------------------------------------------
    # Highlight Resto (v3.23.19) — pilihan resto per-highlight kolom
    # Resto tab 📦 Deviasi GR / 🧩 Deviasi PCS (persist config.json
    # key 'RestoHighlight'; live-apply via SharedRestoHighlight).
    # ------------------------------------------------------------
    def _build_resto_highlight_card(self) -> QWidget:
        c = Card()
        lay = c._lay
        lay.addWidget(icon_header(
            "Highlight Resto — tab 📦 Deviasi GR / 🧩 Deviasi PCS",
            "target",
            tooltip="Resto yang dipilih diberi warna amber pada kolom "
                    "Resto tab Deviasi GR & PCS"))
        desc = QLabel(
            "Resto yang dipilih diberi warna amber pada kolom Resto tab "
            "Deviasi GR & Deviasi PCS (mis. untuk menandai resto yang "
            "sedang dipantau). Ketik code resto dipisah koma, atau pilih "
            "dari data pipeline. Diterapkan LANGSUNG (live) ke tabel — "
            "tersimpan di config.json key 'RestoHighlight'.")
        desc.setObjectName("hint")
        desc.setWordWrap(True)
        lay.addWidget(desc)
        row = QHBoxLayout()
        self._ed_resto_hl = QLineEdit()
        self._ed_resto_hl.setPlaceholderText(
            "mis. MLGPAR, BDGSEK — dipisah koma")
        row.addWidget(self._ed_resto_hl, 1)
        b_pick = QPushButton("✓ Pilih dari Data…")
        b_pick.setToolTip(
            "Centang resto dari data pipeline aktif (NAMA RESTO) — "
            "tersedia setelah pipeline dijalankan; resto lain bisa "
            "diketik manual")
        b_pick.clicked.connect(self._pick_resto_highlight)
        row.addWidget(b_pick)
        b_apply = QPushButton("💾 Terapkan & Simpan")
        b_apply.setObjectName("accent")
        b_apply.setToolTip(
            "Simpan ke config.json ('RestoHighlight') + terapkan LANGSUNG "
            "ke tabel Deviasi GR/PCS (tanpa re-run pipeline)")
        b_apply.clicked.connect(self._apply_resto_highlight)
        row.addWidget(b_apply)
        lay.addLayout(row)
        self._lbl_resto_hl = QLabel("Aktif: — (tanpa highlight)")
        self._lbl_resto_hl.setObjectName("hint")
        self._lbl_resto_hl.setWordWrap(True)
        lay.addWidget(self._lbl_resto_hl)
        return c

    def _resto_hl_values(self) -> list[str]:
        """Parse kolom teks → list code resto (dedup case-insensitive,
        urutan pertama-tampil dipertahankan; pemisah koma/semicolon)."""
        out: list[str] = []
        seen: set[str] = set()
        for raw in self._ed_resto_hl.text().replace(";", ",").split(","):
            v = raw.strip()
            if v and v.upper() not in seen:
                seen.add(v.upper())
                out.append(v)
        return out

    def _pick_resto_highlight(self) -> None:
        """Dialog centang resto dari data pipeline (NAMA RESTO unik)."""
        vals: list[str] = []
        df = getattr(self.ctx, "append1_df", None)
        if df is not None and "NAMA RESTO" in getattr(df, "columns", []):
            # v3.23.38 — PERF (zero-logic) unique-first (pola v3.23.37):
            # set-comprehension lama men-stringify SELURUH baris
            # append1 (300k+); hasil himpunan hanya bergantung nilai
            # UNIK → .unique() dulu. Hasil set IDENTIK.
            vals = sorted({str(x) for x in df["NAMA RESTO"].dropna()
                           .unique()
                           if str(x).strip()})
        cur_upper = {v.strip().upper()
                      for v in self._ed_resto_hl.text().split(",") if v.strip()}
        dlg = QDialog(self)
        dlg.setWindowTitle("Pilih Resto untuk Highlight")
        dlg.resize(360, 480)
        lay = QVBoxLayout(dlg)
        intro = QLabel(
            "Centang resto yang mau di-highlight di kolom Resto tab "
            "Deviasi GR / Deviasi PCS:")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        if vals:
            lw = QListWidget()
            for v in vals:
                it = QListWidgetItem(v)
                it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                it.setCheckState(Qt.CheckState.Checked
                                 if v.strip().upper() in cur_upper
                                 else Qt.CheckState.Unchecked)
                lw.addItem(it)
            lay.addWidget(lw, 1)
        else:
            empty = QLabel(
                "Belum ada data pipeline — jalankan 🚀 Proses dulu untuk "
                "daftar resto, atau ketik code resto manual di kolom "
                "teks lalu Terapkan.")
            empty.setObjectName("hint")
            empty.setWordWrap(True)
            lay.addWidget(empty)
            lay.addStretch(1)
        ed_extra = QLineEdit()
        ed_extra.setPlaceholderText(
            "Tambah code resto lain (dipisah koma)…")
        lay.addWidget(ed_extra)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        lay.addWidget(btns)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        picked: list[str] = []
        if vals:
            for i in range(lw.count()):
                if lw.item(i).checkState() == Qt.CheckState.Checked:
                    picked.append(lw.item(i).text())
        for raw in ed_extra.text().replace(";", ",").split(","):
            v = raw.strip()
            if v and v not in picked:
                picked.append(v)
        self._ed_resto_hl.setText(", ".join(picked))

    def _apply_resto_highlight(self) -> None:
        """Simpan 'RestoHighlight' ke config.json + live-apply ke
        tabel Deviasi GR/PCS (SharedRestoHighlight → engine → re-render)."""
        vals = self._resto_hl_values()
        try:
            with open(config_path(), encoding="utf-8") as f:
                cfg = json.load(f)
            cfg["RestoHighlight"] = vals
            tmp = config_path().with_suffix(".json.tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False, indent=2)
            tmp.replace(config_path())
        except Exception as e:
            warn_box(self, "Highlight Resto",
                     f"Gagal menyimpan config.json: {e}")
            return
        changed = self.ctx.shared_resto_highlight.set(vals)
        # v3.23.45 — Terapkan & Simpan BERHASIL → field resto kini =
        # file — bukan dirty lagi.
        # v3.23.46 — AUDIT DEEP FIX (P2): perbarui HANYA komponen
        # resto_hl dari baseline — _snapshot_form_clean() MEMOTRET
        # SELURUH form: edit yang belum disimpan di field LAIN
        # (RootPath/folder deviasi/jumlah/mode saldo/file saldo) ikut
        # ter-snapshot sebagai "bersih" → Reload Config berikutnya TIDAK
        # konfirmasi & membuang edit itu SENYAP — mengalahkan tujuan
        # dialog konfirmasi (v3.23.45 §D) utk 5 dari 6 field.
        base = getattr(self, "_cfg_clean", None)
        if base is not None:
            base["resto_hl"] = ", ".join(vals)
        # baseline belum terbentuk (pra _load_current) → JANGAN bentuk
        # snapshot penuh di sini (bisa mengunci nilai belum-disimpan
        # sbg "bersih"); _load_current/_save berikutnya yang membentuk
        # baseline utuh.
        self._refresh_resto_hl_label()
        self.ctx.log(
            f"[HIGHLIGHT RESTO] {len(vals)} resto tersimpan & "
            + ("diterapkan" if changed else "sama seperti sebelumnya")
            + (f": {', '.join(vals)}" if vals else " (tanpa highlight)"))
        self.ctx.set_status(
            f"✓ Highlight resto: {len(vals)} resto diterapkan ke tab "
            "Deviasi GR/PCS", "done")

    def _refresh_resto_hl_label(self) -> None:
        vals = sorted(self.ctx.shared_resto_highlight.value)
        self._lbl_resto_hl.setText(
            f"Aktif: {len(vals)} resto · {', '.join(vals)}"
            if vals else "Aktif: — (tanpa highlight)")

    # ------------------------------------------------------------
    # v3.23.49 — NARASI EXPORT FOLLOW UP (user: "ini tampilkan di ui
    # config dong biar aku bisa edit dari situ"): kartu edit config
    # 'FollowUpNarasi' (aktif/ambang/teks template per kondisi).
    # Persist = config.json key itu (atomic write pola resto highlight);
    # LIVE-APPLY = ctx.config.FollowUpNarasi diperbarui in-memory →
    # export follow up BERIKUTNYA langsung memakai teks baru (view Qt
    # membaca ctx.config saat export — tanpa restart app).
    # ------------------------------------------------------------
    def _build_narasi_card(self) -> QWidget:
        from PySide6.QtWidgets import (
            QCheckBox,
            QDoubleSpinBox,
            QFormLayout,
            QGridLayout,
        )

        c = Card()
        lay = c._lay
        lay.addWidget(icon_header(
            "Narasi Export Follow Up — kolom Keterangan", "edit",
            tooltip="Teks otomatis kolom Keterangan EXPORT Follow Up "
                    "(config.json key 'FollowUpNarasi')"))
        desc = QLabel(
            "Kolom Keterangan EXPORT Follow Up memuat narasi otomatis "
            "(anomali apa, terjadi kapan, pola perubahan stok, apa yang "
            "perlu dicek). Hitungan HANYA bulan ini (tgl 1 s.d. tanggal "
            "H) dan angka otomatis dikonversi ke SATUAN BESAR (mis. "
            "'10 KARTON 478 GR') bila data konversi pipeline tersedia "
            "— sama seperti kolom 'Selisih IN (Satuan Besar)'. Edit "
            "kata-kata tiap kondisi di bawah; placeholder seperti {tgl} "
            "terisi otomatis saat export. Tersimpan di config.json key "
            "'FollowUpNarasi' — berlaku pada export berikutnya "
            "(tanpa re-run pipeline).")
        desc.setObjectName("hint")
        desc.setWordWrap(True)
        lay.addWidget(desc)

        self._chk_narasi_aktif = QCheckBox(
            "Narasi AKTIF — Keterangan export = label CEK + penjelasan "
            "anomali (matikan = Keterangan kembali hanya label CEK)")
        self._chk_narasi_aktif.setToolTip(
            "aktif = false di config.json — presence-blanking kolom "
            "tanggal export TETAP jalan (kejujuran data terpisah dari "
            "narasi).")
        lay.addWidget(self._chk_narasi_aktif)

        # --- ambang (grid label-atas field-bawah, satu baris ramping) ---
        amb_box = QWidget()
        g = QGridLayout(amb_box)
        g.setContentsMargins(0, 0, 0, 0)
        g.setHorizontalSpacing(12)
        g.setVerticalSpacing(2)

        def _amb(col: int, judul: str, tip: str, dspin: bool,
                 lo: float, hi: float, dec: int, step: float,
                 val: float) -> None:
            lbl = QLabel(judul)
            lbl.setObjectName("hint")
            lbl.setToolTip(tip)
            g.addWidget(lbl, 0, col)
            if dspin:
                sp = QDoubleSpinBox()
                sp.setDecimals(dec)
                sp.setSingleStep(step)
            else:
                sp = QSpinBox()
            sp.setRange(int(lo), int(hi))
            sp.setValue(val)
            sp.setToolTip(tip)
            g.addWidget(sp, 1, col)
            self._narasi_amb_widgets.append(sp)

        self._narasi_amb_widgets: list = []
        _amb(0, "Turun drastis > (%)", "turun_pct — penurunan SO "
             "melebihi persentase ini (dari SO terekam sebelumnya) "
             "dilaporkan 'turun'.", True, 0.0, 10000.0, 1, 5.0,
             DEFAULT_AMBANG["turun_pct"])
        _amb(1, "Rasio Δ deviasi ×", "dev_delta_ratio — perubahan "
             "deviasi signifikan bila > rasio×|deviasi sebelumnya| "
             "(pola stabil besar).", True, 0.0, 100.0, 2, 0.05,
             DEFAULT_AMBANG["dev_delta_ratio"])
        _amb(2, "Min Δ deviasi", "dev_delta_abs — lantai perubahan "
             "deviasi signifikan bila rasio pola kecil (anti noise).",
             True, 0.0, 1e9, 1, 1.0, DEFAULT_AMBANG["dev_delta_abs"])
        _amb(3, "Min pola stabil (tgl)", "stabil_min — jumlah tanggal "
             "minimal deviasi identik ≠ 0 utk 'Deviasi konstan'.",
             False, 1, 365, 0, 1.0, DEFAULT_AMBANG["stabil_min"])
        _amb(4, "Maks kondisi / baris", "max_kondisi — batas kondisi "
             "yang ditulis per baris Keterangan (urut prioritas).",
             False, 1, 8, 0, 1.0, DEFAULT_AMBANG["max_kondisi"])
        lay.addWidget(amb_box)

        # --- teks template per kondisi (form label : field) -----------
        teks_box = QWidget()
        f = QFormLayout(teks_box)
        f.setContentsMargins(0, 0, 0, 0)
        f.setHorizontalSpacing(10)
        f.setVerticalSpacing(4)
        self._ed_narasi_teks: dict[str, QLineEdit] = {}
        for k in NARASI_PLACEHOLDER:
            ed = QLineEdit()
            ed.setText(DEFAULT_TEKS.get(k, ""))
            ed.setClearButtonEnabled(True)
            ph = ", ".join("{" + p + "}" for p in NARASI_PLACEHOLDER[k])
            ed.setPlaceholderText(f"Placeholder: {ph}")
            ed.setToolTip(
                f"Template kondisi '{k}'. Placeholder yang tersedia: "
                f"{ph}. Template kosong DITOLAK saat simpan — pakai "
                "tombol '↺ Kembalikan Default' utk memakai teks bawaan. "
                "Contoh angka otomatis satuan besar: '10 KARTON 478 GR'.")
            lbl = QLabel(_NARASI_LABEL.get(k, k))
            lbl.setToolTip(ed.toolTip())
            f.addRow(lbl, ed)
            self._ed_narasi_teks[k] = ed
        lay.addWidget(teks_box)

        # --- tombol + label status --------------------------------------
        row = QHBoxLayout()
        b_default = QPushButton("↺ Kembalikan Default")
        b_default.setToolTip(
            "Isi ulang form dgn teks & ambang BAWAAN (belum disimpan — "
            "tekan 'Terapkan & Simpan' utk menulis ke config.json).")
        b_default.clicked.connect(self._narasi_default)
        row.addWidget(b_default)
        row.addStretch(1)
        b_apply = QPushButton("💾 Terapkan & Simpan")
        b_apply.setObjectName("accent")
        b_apply.setToolTip(
            "Validasi template → simpan ke config.json key "
            "'FollowUpNarasi' + langsung dipakai EXPORT follow up "
            "berikutnya (tanpa restart / re-run pipeline).")
        b_apply.clicked.connect(self._narasi_apply)
        row.addWidget(b_apply)
        lay.addLayout(row)

        self._lbl_narasi = QLabel("Aktif: —")
        self._lbl_narasi.setObjectName("hint")
        self._lbl_narasi.setWordWrap(True)
        lay.addWidget(self._lbl_narasi)
        return c

    def _narasi_form_state(self) -> dict:
        """Snapshot nilai SEMUA field narasi (dirty tracking — pola
        resto_hl: pengeditan teks SEBELUM tombol Terapkan & Simpan
        adalah perubahan menunggu; reload harus mengonfirmasinya)."""
        w = self._narasi_amb_widgets
        return {
            "aktif": self._chk_narasi_aktif.isChecked(),
            "ambang": {
                "turun_pct": round(float(w[0].value()), 4),
                "dev_delta_ratio": round(float(w[1].value()), 4),
                "dev_delta_abs": round(float(w[2].value()), 4),
                "stabil_min": int(w[3].value()),
                "max_kondisi": int(w[4].value()),
            },
            "teks": {k: ed.text().strip()
                     for k, ed in self._ed_narasi_teks.items()},
        }

    def _narasi_fill(self, cfg_res: dict) -> None:
        """Isi widget dari hasil resolve_narasi_cfg (VALIDATE-THEN-APPLY
        pola _load_current: hanya nilai tervalidasi yang menyentuh
        widget)."""
        self._chk_narasi_aktif.setChecked(bool(cfg_res.get("aktif")))
        w = self._narasi_amb_widgets
        amb = cfg_res.get("ambang", {})
        w[0].setValue(float(amb.get("turun_pct",
                                    DEFAULT_AMBANG["turun_pct"])))
        w[1].setValue(float(amb.get("dev_delta_ratio",
                                    DEFAULT_AMBANG["dev_delta_ratio"])))
        w[2].setValue(float(amb.get("dev_delta_abs",
                                    DEFAULT_AMBANG["dev_delta_abs"])))
        w[3].setValue(int(amb.get("stabil_min",
                                  DEFAULT_AMBANG["stabil_min"])))
        w[4].setValue(int(amb.get("max_kondisi",
                                  DEFAULT_AMBANG["max_kondisi"])))
        teks = cfg_res.get("teks", {})
        for k, ed in self._ed_narasi_teks.items():
            v = teks.get(k, DEFAULT_TEKS.get(k, ""))
            ed.setText(v if isinstance(v, str) else "")
        self._refresh_narasi_label()

    def _refresh_narasi_label(self) -> None:
        st = self._narasi_form_state()
        n_custom = sum(1 for k, t in st["teks"].items()
                       if t and t != DEFAULT_TEKS.get(k, ""))
        self._lbl_narasi.setText(
            ("AKTIF" if st["aktif"] else "NONAKTIF — Keterangan "
             "kembali hanya label CEK")
            + f" · {n_custom} teks custom"
            + ("" if n_custom else " (semua default)")
            + " · hitungan bulan ini tgl 1..H · angka satuan besar")

    def _narasi_default(self) -> None:
        """Isi ulang form dgn nilai BAWAAN (belum menyimpan — user
        tetap menekan Terapkan & Simpan; pola non-destruktif)."""
        self._narasi_fill({"aktif": True, "ambang": dict(DEFAULT_AMBANG),
                           "teks": dict(DEFAULT_TEKS)})
        self.ctx.set_status(
            "Form narasi dikembalikan ke default BAWAAN — tekan "
            "'💾 Terapkan & Simpan' utk menyimpan", "info")

    def _narasi_apply(self) -> None:
        """Validasi → simpan config.json 'FollowUpNarasi' (atomic
        write) + LIVE-APPLY ctx.config.FollowUpNarasi (export follow
        up BERIKUTNYA memakai teks baru — tanpa restart; mirror pola
        _apply_resto_highlight + baseline dirty per-field v3.23.46)."""
        raw = self._narasi_form_state()
        probs = validate_narasi_teks(raw["teks"])
        if probs:
            warn_box(
                self, "Narasi Follow Up",
                "Template belum valid — config TIDAK disimpan:\n\n"
                + "\n".join(f"• {p}" for p in probs)
                + "\n\nPerbaiki placeholder/kata-kata lalu tekan "
                "Terapkan & Simpan lagi.")
            return
        resolved = resolve_narasi_cfg(raw)
        try:
            with open(config_path(), encoding="utf-8") as fh:
                cfg = json.load(fh)
            cfg["FollowUpNarasi"] = resolved
            tmp = config_path().with_suffix(".json.tmp")
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(cfg, fh, ensure_ascii=False, indent=2)
            tmp.replace(config_path())
        except Exception as e:
            warn_box(self, "Narasi Follow Up",
                     f"Gagal menyimpan config.json: {e}")
            return
        # LIVE-APPLY in-memory (export berikutnya tanpa restart) —
        # ctx.config None (config invalid saat startup) → file tetap
        # tersimpan; live-apply dilewati (jalur sudah bermasalah).
        if getattr(self.ctx, "config", None) is not None:
            self.ctx.config.FollowUpNarasi = resolved
        # v3.23.46 P2 — perbarui HANYA komponen narasi baseline dirty
        # (snapshot penuh akan mengunci edit field lain sebagai
        # 'bersih' senyap — mirror _apply_resto_highlight).
        base = getattr(self, "_cfg_clean", None)
        if base is not None:
            base["narasi"] = self._narasi_form_state()
        self._refresh_narasi_label()
        n_custom = sum(1 for k, t in resolved["teks"].items()
                       if t != DEFAULT_TEKS.get(k, ""))
        self.ctx.log(
            "[NARASI FOLLOW UP] config tersimpan & diterapkan — "
            + ("AKTIF" if resolved["aktif"] else "NONAKTIF")
            + f", {n_custom} teks custom, "
            f"maks {resolved['ambang']['max_kondisi']} kondisi/baris")
        self.ctx.set_status(
            "✓ Narasi Follow Up tersimpan — export follow up "
            "berikutnya memakai pengaturan baru", "done")


    # ------------------------------------------------------------
    # v3.23.45 — AUDIT UX DEEP FIX P4: perlindungan perubahan config
    # yang BELUM DISIMPAN saat Reload Config (master-prompt §5)
    # ------------------------------------------------------------
    def _config_form_state(self) -> dict:
        """Snapshot NILAI SEMUA field form yang menunggu TOMBOL
        SIMPAN (audit master-prompt §5A — pemisahan field):

        • Menunggu 💾 Simpan Config: RootPath, DeviasiBulananFolder,
          DeviasiBulananJumlah, SaldoSOSourceMode, SaldoSORekapFile.
        • Menunggu 💾 Terapkan & Simpan (kartu Highlight Resto):
          RestoHighlight — disimpan LANGSUNG saat tombol itu
          ditekan, tapi pengeditan TEKS sebelum tombol itu ditekan
          adalah perubahan menunggu; reload MENGABAIKANNYA → ikut
          dihitung dirty.
        • Menunggu 💾 Terapkan & Simpan (kartu Narasi Export Follow
          Up, v3.23.49): seluruh field FollowUpNarasi — pengeditan
          teks/ambang/aktif sebelum tombol ditekan ikut dihitung
          dirty (reload membuangnya bila tak dikonfirmasi).
        • BUKAN dirty: mutasi kategori manual (✏️/🗑/🎯 tersimpan
          KE FILE saat aksinya — autosave disengaja) dan seluruh
        key lain di config.json (tidak dikelola form ini).

        Normalisasi: teks di-strip, resto diparse-dedup (urutan &
        case dipertahankan persis seperti disimpan) supaya state
        “kotor” hanya benar-benar berbeda dari baseline.
        """
        return {
            "root": self._ed_root.text().strip(),
            "dev": self._ed_dev.text().strip(),
            "jumlah": int(self._spin_n.value()),
            "saldo_mode": self._saldo_source_mode(),
            "saldo_file": self._ed_saldo_file.text().strip(),
            "resto_hl": ", ".join(self._resto_hl_values()),
            "narasi": self._narasi_form_state(),
        }

    def _snapshot_form_clean(self) -> None:
        """Tandai form BERSIH (baseline dirty) — dipanggil SETELAH:
        muat ulang berhasil (_load_current), simpan berhasil
        (_save), Terapkan & Simpan resto berhasil
        (_apply_resto_highlight). Master-prompt §5C: setelah reload
        maupun penyimpanan berhasil, status dirty kembali bersih."""
        self._cfg_clean = self._config_form_state()

    def _config_dirty(self) -> bool:
        """True bila ada field form yang berbeda dari baseline
        tersimpan (belum disimpan). Baseline belum ada (awal hidup
        ganjil) → dianggap BERSIH (jangan konfirmasi palsu)."""
        base = getattr(self, "_cfg_clean", None)
        if base is None:
            return False
        return self._config_form_state() != base

    def _on_reload_clicked(self) -> None:
        """Slot tombol ↻ Reload Config — KONFIRMASI dulu bila ada
        perubahan belum disimpan (master-prompt §5B):

        "Ada perubahan konfigurasi yang belum disimpan. Muat ulang
        konfigurasi dari file dan buang perubahan tersebut?"

        • Muat Ulang (default: Batal) → _load_current() — buang
          perubahan form, baca ulang config.json;
        • Batal → tetap di form, data yang sedang diedit UTUH.
        Tanpa dirty → langsung muat ulang (perilaku lama — tak ada
        konfirmasi palsu, master-prompt §5B akhir).
        """
        if self._config_dirty():
            from PySide6.QtWidgets import QMessageBox

            box = QMessageBox(self)
            box.setWindowTitle("Reload Config")
            box.setIcon(QMessageBox.Icon.Warning)
            box.setText(
                "Ada perubahan konfigurasi yang belum disimpan. "
                "Muat ulang konfigurasi dari file dan buang perubahan "
                "tersebut?")
            box.setInformativeText(
                "Pilih \u201cMuat Ulang\u201d untuk membuang perubahan form "
                "dan membaca ulang config.json, atau \u201cBatal\u201d untuk "
                "tetap mengedit nilai yang sedang Anda ubah.")
            btn_reload = box.addButton(
                "Muat Ulang", QMessageBox.ButtonRole.AcceptRole)
            btn_cancel = box.addButton(
                "Batal", QMessageBox.ButtonRole.RejectRole)
            box.setDefaultButton(btn_cancel)   # aman: default = Batal
            box.exec()
            if box.clickedButton() is not btn_reload:
                return        # Batal — form tak tersentuh
        self._load_current()

    # ------------------------------------------------------------
    # Lokasi Data (RootPath) + Reload
    # ------------------------------------------------------------
    def _load_current(self) -> None:
        """Isi form dari config.json (juga jalur ↻ Reload Config —
        parity Tk _load_config_to_form).

        v3.23.45 — AUDIT UX DEEP FIX P4 (master-prompt §5C):
        VALIDATE-THEN-APPLY — SELURUH nilai dibaca & divalidasi DULU;
        kegagalan (file hilang / JSON rusak / tipe salah / konversi
        gagal) TIDAK MENYENTUH SATU PUN widget: tidak ada lagi kondisi
        setengah-diperbarui (dulu: RootPath sudah tertimpa → baru
        int(DeviasiBulananJumlah) melempar → form setengah baru —
        pelanggaran §5C "kegagalan membaca tidak membuat form
        setengah diperbarui"). Setelah apply sukses → baseline dirty
        di-snapshot BERSIH (§5C: setelah reload berhasil, status dirty
        kembali bersih)."""
        try:
            with open(config_path(), encoding="utf-8") as f:
                cfg = json.load(f)
        except Exception as e:
            warn_box(self, "Config", f"Gagal membaca config.json: {e}")
            return
        if not isinstance(cfg, dict):
            warn_box(self, "Config", "config.json tidak valid: akar JSON "
                     "bukan objek — form TIDAK diubah.")
            return
        # --- VALIDASI seluruh nilai SEBELUM menyentuh widget --------
        try:
            v_root = str(cfg.get("RootPath", ""))
            v_dev = str(cfg.get("DeviasiBulananFolder", ""))
            v_n = int(cfg.get("DeviasiBulananJumlah", 1) or 1)
            _ssm = cfg.get("SaldoSOSourceMode", "folder")
            _ssm = _ssm.strip().lower() if isinstance(_ssm, str) \
                else "folder"
            if _ssm not in ("folder", "file"):
                _ssm = "folder"
            v_srf = cfg.get("SaldoSORekapFile", "")
            if not isinstance(v_srf, str):
                v_srf = ""
            v_resto_raw = cfg.get("RestoHighlight", [])
            v_resto = ([str(x) for x in v_resto_raw
                        if isinstance(x, str)]
                       if isinstance(v_resto_raw, list) else None)
            # v3.23.49 — narasi: resolve (merge default + validasi
            # tipe ramah) SEBELUM menyentuh widget — nilai buruk di
            # config.json tampil sbg nilai EFEKTIF (default), form
            # tak pernah crash; teks kosong → default utk key itu.
            _nar_raw = cfg.get("FollowUpNarasi", {})
            if not isinstance(_nar_raw, dict):
                _nar_raw = {}
            v_narasi = resolve_narasi_cfg(_nar_raw)
        except Exception as e:
            warn_box(self, "Config", f"config.json tidak valid: {e} — "
                     "form TIDAK diubah.")
            return
        # --- APPLY (seluruh widget dgn nilai tervalidasi) -----------
        self._ed_root.setText(v_root)
        self._ed_dev.setText(v_dev)
        self._spin_n.setValue(v_n)
        # v3.23.32 — kartu Sumber Pengambilan Saldo SO: radio mode
        # + path file (defensif: key hilang → folder; tipe salah →
        # default — validasi penuh di src/config.py).
        self._rb_saldo_file.setChecked(_ssm == "file")
        self._rb_saldo_folder.setChecked(_ssm != "file")
        self._ed_saldo_file.setText(v_srf)
        self._saldo_source_mode_changed()
        # v3.23.19 — kartu Highlight Resto: isi kolom teks dari
        # config.json 'RestoHighlight' + LIVE-APPLY ke singleton
        # (parity instant-apply KategoriManual): user yang mengedit
        # config.json manual lalu menekan ↻ Reload Config mendapat
        # highlight baru LANGSUNG di tab Deviasi GR/PCS — tanpa
        # re-run pipeline. Key salah-tipe → diabaikan (validasi di
        # src/config.py; tampilkan apa adanya bila string-list).
        if v_resto is not None:
            self._ed_resto_hl.setText(", ".join(v_resto))
            self.ctx.shared_resto_highlight.set(v_resto)
        self._refresh_resto_hl_label()
        # v3.23.49 — kartu Narasi Export Follow Up: isi dari nilai
        # EFEKTIF (resolve_narasi_cfg) — user mengedit config.json
        # manual lalu ↻ Reload Config melihat nilai baru LANGSUNG.
        self._narasi_fill(v_narasi)
        # v3.23.45 — reload sukses → status dirty kembali BERSIH
        self._snapshot_form_clean()
        rows = []
        # v3.23.11 — AUDIT UI (P4): nilai JSON panah terpotong 200
        # char dgn TANPA cara melihat nilai penuh (audit visual:
        # string mentah terpotong dua sisi, tidak terbaca). Kini:
        # (a) kolom '__iid' internal ( disembunyikan otomatis) sbg
        # kunci tooltip baris; (b) hover baris = nilai JSON LENGKAP
        # pretty-print indent=2 (dipotong 1200 char + penanda biar
        # tooltip tak sepanjang layar); (c) display tetap 200 char.
        full_of: dict[str, str] = {}
        i = 0
        for k, v in cfg.items():
            if k == "KategoriManual":
                continue
            iid = f"info_{i}"
            full = json.dumps(v, ensure_ascii=False, indent=2)
            if len(full) > 1200:
                full = full[:1200] + "\n…(dipotong — nilai > 1200 karakter)"
            full_of[iid] = full
            rows.append({"item": k,
                         "Nilai": json.dumps(v, ensure_ascii=False)
                         [:200],
                         "__iid": iid})
            i += 1
        self._info.set_dataframe(pd.DataFrame(rows))
        install_iid_tooltip(
            self._info, lambda iid: full_of.get(iid, ""))
        self._refresh_kategori_manual_card()
        # v3.23.16 — FIX "manual key tidak ngelink" (user: "di "
        # "config misal aku ketik manual key ... untuk tab deviasi "
        # "gr dan deviasi pcs kenapa seperti tidak ngelink"): "
        # "KategoriManual yang diedit MANUAL di config.json kini "
        # "LIVE-DITERAPKAN saat config dimuat ulang (tombol ↻ Reload "
        # "Config — parity instant-apply tombol 🎯 Identifikasi: "
        # "mutasi KATEGORI append1_df in-place + notify SEMUA view "
        # "ber-kategori). Dulu: mapping baru tampil di daftar kanan, "
        # "TETAPI kolom Kategori (app) tab 📦/🧩 dsb. tetap nilai lama "
        # "sampai pipeline di-run ulang — persis keluhan "
        # "'tidak ngelink'. Saat startup (tanpa data) apply_live "
        # "no-op 0 baris.
        try:
            n_applied = self._apply_kategori_manual_live()
        except Exception:
            _LOG.exception("live-apply KategoriManual saat reload gagal")
            n_applied = 0
        if n_applied:
            self.ctx.log(
                f"[KATEGORI MANUAL] Config dimuat ulang — "
                f"{n_applied:,} baris KATEGORI langsung diterapkan "
                "ke tampilan aktif")
            self.ctx.set_status(
                f"✓ Config dimuat ulang · {n_applied:,} baris "
                "kategori manual diterapkan", "done")

    def _browse(self) -> None:
        from PySide6.QtWidgets import QFileDialog
        d = QFileDialog.getExistingDirectory(self, "Pilih RootPath")
        if d:
            self._ed_root.setText(d)

    def _save(self) -> None:
        try:
            with open(config_path(), encoding="utf-8") as f:
                cfg = json.load(f)
            cfg["RootPath"] = self._ed_root.text().strip()
            cfg["DeviasiBulananFolder"] = self._ed_dev.text().strip()
            cfg["DeviasiBulananJumlah"] = int(self._spin_n.value())
            # v3.23.32 — Sumber Pengambilan Saldo SO: persist mode +
            # path file. Mode File + path KOSONG → tolak simpan (state
            # rusak; pipeline pasti berhenti). Mode File + file hilang
            # → konfirmasi jujur (boleh simpan — file bisa muncul lagi
            # di mesin lain / drive tertunda; pipeline akan berhenti
            # dgn pesan jelas bila tetap hilang). Mode Folder → path
            # file TETAP disimpan (tidak dihapus — bisa dipakai lagi
            # saat beralih kembali).
            _saldo_mode = self._saldo_source_mode()
            _saldo_file = self._ed_saldo_file.text().strip()
            if _saldo_mode == "file" and not _saldo_file:
                warn_box(
                    self, "Config",
                    "Mode 'File Rekap Mentah' aktif tetapi path file "
                    "belum diisi.\n\nPilih file lewat 📂 Browse… atau "
                    "kembalikan ke mode 'Folder Deviasi Weekly' dulu — "
                    "config TIDAK disimpan.")
                return
            if _saldo_mode == "file" and not os.path.isfile(_saldo_file):
                _lanjut = ask_yes_no(
                    self, "Config",
                    "File Rekap Mentah tidak ditemukan:\n"
                    f"{_saldo_file}\n\n"
                    "Simpan config tetap dengan path ini?\n"
                    "(Pipeline akan BERHENTI dengan pesan jelas "
                    "selama file tidak ada — tidak ada fallback ke "
                    "folder.)")
                if not _lanjut:
                    return
            cfg["SaldoSOSourceMode"] = _saldo_mode
            cfg["SaldoSORekapFile"] = _saldo_file
            tmp = config_path().with_suffix(".json.tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False, indent=2)
            tmp.replace(config_path())
            # v3.23.45 — simpan BERHASIL → baseline dirty diperbarui
            # (master-prompt §5C: setelah penyimpanan berhasil, status
            # dirty kembali bersih — Reload berikutnya tak konfirmasi
            # palsu atas nilai yang barusan tersimpan).
            self._snapshot_form_clean()
            info_box(self, "Config", "config.json disimpan. Jalankan "
                     "ulang pipeline untuk data baru.")
            self.ctx.config_saved.emit()
            self._refresh_kategori_manual_card()
        except Exception as e:
            warn_box(self, "Config", f"Gagal menyimpan: {e}")

    # ------------------------------------------------------------
    # Dev Bulanan
    # ------------------------------------------------------------
    def _load_dev(self) -> None:
        """AUDIT FIX: auto_bulanan_paths menerima TUPLE
        (folder, (tahun, bulan), jumlah) — dulu dict → KeyError: 0 →
        tombol 'Muat Sekarang' SELALU gagal. Periode dari data pipeline
        (audit_result['period']) fallback bulan kalender sekarang
        (parity app Tk).
        v3.23.23 — user: "Auto File Deviasi Bulan Lalu cek kenapa tidak
        bisa dan muncul file tidak ada": folder DINORMALISASI (kutip/
        spasi/backslash ekor) + pencarian TOLERAN (bulan singkat + tahun
        2-digit) di deviasi_file.auto_bulanan_paths; pesan kosong kini
        MENYEBUT nama yang dicari + isi folder (diagnostik jelas)."""
        import os

        from src.business.deviasi_file import norm_dev_folder
        folder = norm_dev_folder(self._ed_dev.text())
        if not folder:
            warn_box(self, "Dev Bulanan", "Isi folder deviasi bulanan "
                     "dulu (atau simpan config).")
            return
        jumlah = int(self._spin_n.value())
        if not (1 <= jumlah <= 12):
            warn_box(self, "Dev Bulanan", "Jumlah File harus 1–12.")
            return
        if not os.path.isdir(folder):
            warn_box(self, "Dev Bulanan",
                     f"Folder belum ada di komputer ini:\n{folder}\n\n"
                     "Cek path (tanda kutip / spasi / huruf) lalu simpan "
                     "config.")
            return
        _adf = self.ctx.append1_df
        if _adf is None or getattr(_adf, "empty", True):
            warn_box(self, "Dev Bulanan",
                     "Jalankan pipeline (tab 🚀 Proses) dulu — kolom "
                     "Dev. Bulan Lalu butuh data saat ini.")
            return
        period = ((self.ctx.audit_result or {}).get("period"))
        if not (isinstance(period, (list, tuple)) and len(period) == 2):
            import datetime as _dt
            _now = _dt.datetime.now()
            period = (_now.year, _now.month)
        from src.business.deviasi_file import auto_bulanan_paths, bulan_mundur_list
        try:
            cfg = (folder, (int(period[0]), int(period[1])), jumlah)
            paths = auto_bulanan_paths(cfg)
        except Exception as e:
            warn_box(self, "Dev Bulanan", f"Gagal menentukan file: {e}")
            return
        if not paths:
            # v3.23.23 — diagnostik jelas: nama bulan yang dicari + isi
            # folder sebenarnya (user tahu KENAPA kosong — bukan sekadar
            # "tidak ada file").
            from src.business.deviasi_file import _BULAN_NAME as _BN
            _months = bulan_mundur_list(
                (int(period[0]), int(period[1])), jumlah)
            _exp = " · ".join(
                f"{12 + m}.{_BN[m]} {y}" for y, m in _months[:3])
            try:
                _have = sorted(
                    n for n in os.listdir(folder)
                    if os.path.splitext(n)[1].lower()
                    in (".xlsx", ".xlsm", ".xls", ".xlsb"))[:8]
            except OSError:
                _have = []
            warn_box(
                self, "Dev Bulanan",
                "Tidak ada file deviasi ditemukan di folder itu.\n\n"
                f"Folder: {folder}\n"
                f"Bulan yang dicari: {_exp}"
                + (" …" if len(_months) > 3 else "") + "\n"
                "Pencarian fleksibel: bulan lengkap/singkat (OKTOBER/OKT) "
                "+ tahun 4/2 digit di mana pun di nama file.\n\n"
                f"File Excel di folder ({len(_have)}):\n"
                + ("\n".join(_have) if _have
                   else "— tidak ada file Excel di folder —"))
            return
        frames_expected = len(paths)   # v3.23.5 — status jujur done()
        # v3.23.7 — task §5: cegah worker GANDA (klik 'Muat Sekarang'
        # lagi saat pemuatan berjalan = 2 worker menulis _worker
        # → hasil lama bisa menimpa & worker bocor). Status per-file
        # jujur: 'Memuat file i/N — <nama file>' via signal progress
        # FunctionWorker (GUI tetap responsif — worker thread).
        if getattr(self, "_worker", None) is not None:
            info_box(self, "Dev Bulanan",
                     "Pemuatan file deviasi masih berjalan — tunggu "
                     "selesai dulu.")
            return
        self._lbl_dev.setText(f"Memuat 0/{len(paths)} file…")

        def work(report=None):
            frames = []
            n_ok = 0
            n_fail = 0
            for i, p in enumerate(paths):
                if report is not None:
                    try:
                        import os as _os
                        report(f"Memuat file {i + 1}/{len(paths)} — "
                               f"{_os.path.basename(str(p))}")
                    except Exception:
                        pass
                r = parse_deviasi_file_job(p)
                if r.get("ok"):
                    frames.append(r["df"])
                    n_ok += 1
                else:
                    n_fail += 1
            df = pd.concat(frames, ignore_index=True) if frames else None
            return {"df": df, "ok": n_ok, "fail": n_fail,
                    "total": len(paths)}

        def on_progress(msg: str) -> None:
            self._lbl_dev.setText(msg)

        def done(res):
            self._worker = None
            df = (res or {}).get("df")
            n_ok = (res or {}).get("ok", 0)
            n_fail = (res or {}).get("fail", 0)
            n_total = (res or {}).get("total", frames_expected)
            self.ctx.set_lalu_file(df)
            n = len(df) if df is not None else 0
            # v3.23.5 — AUDIT FIX 2-a#15: SEMUA file gagal di-parse →
            # status jujur 'gagal' (dulu '✓ 0 baris dari N file'
            # menyiratkan sukses).
            if n == 0 and frames_expected > 0:
                self._lbl_dev.setText(
                    f"⚠ 0 baris — SEMUA {frames_expected} file deviasi "
                    "bulan lalu gagal di-parse (lihat log tab 🚀 Proses)")
            elif n_fail == 0:
                self._lbl_dev.setText(
                    f"✓ {n} baris dari {n_ok}/{n_total} file deviasi "
                    "bulan lalu.")
            else:
                self._lbl_dev.setText(
                    f"✓ {n} baris · {n_ok}/{n_total} file berhasil · "
                    f"{n_fail} gagal di-parse (lihat log 🚀 Proses).")

        def on_fail(msg, _tb):
            self._worker = None
            self._lbl_dev.setText(f"⚠ Gagal memuat: {msg}")

        self._worker = FunctionWorker(work, parent=self)
        self._worker.progress.connect(on_progress)
        self._worker.done.connect(done)
        self._worker.failed.connect(on_fail)
        self._worker.finished.connect(self._worker.deleteLater)
        self._worker.start()
