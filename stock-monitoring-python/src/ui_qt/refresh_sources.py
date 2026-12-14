"""refresh_sources.py — Dialog ↻ Refresh File Sumber (Qt, v3.23.17).

Port dialog Tk v3.9.37 (+FIX 2f-05/06/13/15, audit 66 #4, v3.14.1 S-18)
ke UI PRODUKSI PySide6 — user: "refresh sumber juga tidak bisa per file
seperti dulu ya? atau cek barangkali ada bug karna ketika aku refresh
tidak terjadi apa apa". AKAR BUG (dua lapis):
(1) MainWindow._on_refresh_sources Qt lama TIDAK membuka dialog sama
    sekali — hanya menebak nama fungsi cache ("clear_read_cache"/
    "invalidate_read_cache") yang TIDAK ADA di helpers (API asli:
    read_cache_invalidate) → getattr None → TIDAK ADA yang
    diinvalidasi senyap → re-run menyajikan CACHE LAMA → "tidak
    terjadi apa apa" (file yang sudah diganti tetap tampil angka
    lama).
(2) Kemampuan PER-FILE (centang file mana yang dibaca ulang — fitur
    inti dialog Tk) LENYAP di Qt (karena dialog-nya tak pernah
    di-port). Kini dipulihkan penuh: daftar SEMUA file Excel sumber
    pipeline (folder Folders[key] + RootPath workbook gabungan) dgn
    checkbox per file; default tercentang = file BERUBAH sejak
    pipeline TERAKHIR MULAI (basis waktu MULAI — v3.14.1 FIX S-18:
    file yang berubah DI TENGAH run terbaca versi lamanya, mtime <
    waktu selesai — tetap tertandai "berubah").
- "↻ Refresh Terpilih" → hanya file tercentang dibaca ulang dari disk
  (invalidasi selektif helpers.read_cache_invalidate(paths); bacaan
  file lain tetap dipakai — cache: "gak harus refresh semua").
- "↻ Refresh Semua" → seluruh cache dibuang (semua file dibaca ulang).
- Kolom: ☑ · Folder · File · Diubah · Ukuran; file berubah = "● berubah
  + WAKTU" amber; folder sumber HILANG → baris 'Hilang' merah, tak
  bisa diceklis (2f-06). Dialog MODAL (parity grab_set Tk — audit 66
  #4: jendela utama tak bisa memulai pipeline saat dialog terbuka).
"""
import datetime
import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.pipeline.helpers import _list_excel_files, read_cache_stats

_ICON_ON = "☑"
_ICON_OFF = "☐"
_C_CHANGED = "#b45309"   # amber-700 — teks sel Diubah file berubah
_C_MISSING = "#dc2626"    # merah — baris folder hilang

# Warna statis dipakai langsung (QColor) — dialog sederhana tanpa
# dependensi theme (theme.py di-import klien berat; ini dialog mandiri).


def _fmt_size(n: float) -> str:
    if n >= 1024 * 1024:
        return f"{n / 1024 / 1024:.1f} MB"
    if n >= 1024:
        return f"{n / 1024:.0f} KB"
    return f"{int(n)} B"


def _fmt_mtime(ts: float) -> str:
    # kanon timestamp pendek app '%d-%m-%Y %H:%M' (parity Tk 2f-15).
    return datetime.datetime.fromtimestamp(ts).strftime("%d-%m-%Y %H:%M")


def scan_source_entries(config, last_run_at) -> list:
    """Pindai semua file Excel sumber (parity Tk _scan_sources — logika
    identik, murni, tanpa widget): tiap folder Folders[key] + RootPath
    (workbook gabungan rekap). Return list dict {label, path, mtime,
    size, changed, missing} urut (folder, nama file). missing=True =
    folder konfigurasi TIDAK ADA → baris placeholder (2f-06).

    v3.23.32 — MODE FILE Saldo SO: saat config SaldoSOSourceMode ==
    'file', workbook terpilih (SaldoSORekapFile) ditambahkan sebagai
    sumber 'Saldo SO · File Rekap Mentah' (refresh terpilih bisa
    meng-invalidasi cache-nya; read_cache_invalidate cocok berdasar
    path). File yang SUDAH terdaftar lewat folder (mis. disimpan di
    dalam RootPath) TIDAK diduplikasi (dedup normcase-normpath — baris
    folder-nya tetap bisa diceklis utk refresh file yang sama). File
    hilang / path kosong → baris placeholder merah 'missing' (parity
    2f-06). Mode folder → baris ini tidak muncul (perilaku lama)."""
    entries: list = []
    seen: set = set()
    root_path = ""
    folders: dict = {}
    if config is not None:
        root_path = str(getattr(config, "RootPath", "") or "")
        folders = dict(getattr(config, "Folders", {}) or {})

    def _add(label: str, folder: str):
        if not folder:
            return
        if not os.path.isdir(folder):
            entries.append({"label": label, "path": "",
                            "mtime": 0.0, "size": 0.0,
                            "changed": False, "missing": True})
            return
        try:
            files = _list_excel_files(folder)
        except OSError:
            return
        for f in files:
            key = os.path.normcase(os.path.normpath(f))
            if key in seen:
                continue  # 2 key Folders bisa menunjuk folder sama
            seen.add(key)
            try:
                st = os.stat(f)
                mtime, size = st.st_mtime, st.st_size
            except OSError:
                mtime, size = 0.0, 0.0
            entries.append({
                "label": label,
                "path": f,
                "mtime": mtime,
                "size": size,
                "changed": (last_run_at is not None
                            and mtime > last_run_at),
            })

    for key in sorted(folders):
        sub = folders[key]
        folder = os.path.join(root_path, str(sub)) if root_path \
            else str(sub)
        _add(f"{key} · {sub}", folder)
    if root_path:
        _add("RootPath · workbook gabungan", root_path)

    # v3.23.32 — sumber FILE Saldo SO (mode 'file' saja; dedup vs
    # semua file folder di atas — file di dalam RootPath/folder sumber
    # lain tidak diduplikasi).
    _ssm = str(getattr(config, "SaldoSOSourceMode", "folder")
               or "folder").strip().lower()
    if _ssm == "file":
        _sf = str(getattr(config, "SaldoSORekapFile", "") or "").strip()
        _lbl = "Saldo SO · File Rekap Mentah"
        if not _sf:
            entries.append({"label": _lbl, "path": "",
                            "mtime": 0.0, "size": 0.0,
                            "changed": False, "missing": True})
        else:
            _key = os.path.normcase(os.path.normpath(_sf))
            if _key in seen:
                pass   # sudah terdaftar lewat folder — jangan duplikat
            elif not os.path.isfile(_sf):
                entries.append({"label": _lbl, "path": "",
                                "mtime": 0.0, "size": 0.0,
                                "changed": False, "missing": True})
            else:
                seen.add(_key)
                try:
                    st = os.stat(_sf)
                    _mtime, _size = st.st_mtime, st.st_size
                except OSError:
                    _mtime, _size = 0.0, 0.0
                entries.append({
                    "label": _lbl,
                    "path": _sf,
                    "mtime": _mtime,
                    "size": _size,
                    "changed": (last_run_at is not None
                                and _mtime > last_run_at),
                })

    entries.sort(key=lambda e: (e["label"],
                                os.path.basename(e["path"]).lower()))
    return entries


class RefreshSourcesDialog(QDialog):
    """Dialog pilih file sumber yang mau dibaca ulang (refresh selektif).

    Parameter:
    - config: objek src.config.Config (RootPath + Folders dipakai utk
      memindai file sumber).
    - last_run_at: waktu (time.time()) pipeline TERAKHIR DIMULAI — file
      dengan mtime > last_run_at dianggap BERUBAH (tercentang default;
      None = belum pernah run → tak ada yang tercentang).
    - on_refresh: callback(paths) — None = refresh SEMUA (buang seluruh
      cache), list[str] = refresh file terpilih tersebut.
    - can_refresh: gate () -> bool — dicek SEBELUM dialog menutup diri
      (pipeline hidup → refresh DITOLAK, dialog tetap terbuka; audit 66
      #4).
    """

    def __init__(self, parent: QWidget | None, config,
                 last_run_at: float | None = None,
                 on_refresh=None, can_refresh=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Refresh File Sumber")
        self.setModal(True)
        self.setMinimumSize(880, 560)
        self._on_refresh = on_refresh
        self._can_refresh = can_refresh
        self._last_run_at = last_run_at
        self._checked: set[int] = set()
        self._entries = scan_source_entries(config, last_run_at)
        self._build_ui()
        self._populate()

    # =================================================================
    # UI
    # =================================================================
    def _build_ui(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        head = QLabel("Refresh File Sumber")
        head.setStyleSheet("font-weight: 700; font-size: 14px;")
        lay.addWidget(head)
        desc = QLabel(
            "Centang file yang mau dibaca ulang — file lain pakai bacaan "
            "terakhir (cache). Kolom Diubah = file berubah sejak proses "
            "terakhir.")
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #64748b;")
        lay.addWidget(desc)

        tools = QHBoxLayout()
        b_all = QPushButton("✓ Semua")
        b_all.clicked.connect(lambda: self._check_all(True))
        tools.addWidget(b_all)
        b_none = QPushButton("Kosongkan")
        b_none.clicked.connect(lambda: self._check_all(False))
        tools.addWidget(b_none)
        b_chg = QPushButton("✓ Berubah")
        b_chg.clicked.connect(self._check_changed)
        tools.addWidget(b_chg)
        tools.addStretch(1)
        lay.addLayout(tools)

        self._table = QTableWidget(0, 5, self)
        self._table.setHorizontalHeaderLabels(
            ["", "Folder Sumber", "File", "Diubah", "Ukuran"])
        self._table.setColumnWidth(0, 40)
        self._table.setColumnWidth(1, 260)
        self._table.setColumnWidth(2, 300)
        self._table.setColumnWidth(3, 185)
        self._table.setColumnWidth(4, 80)
        self._table.verticalHeader().setVisible(False)
        self._table.setShowGrid(False)
        self._table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers)
        # klik baris = toggle centang (parity Tk <Button-1> area sel);
        # dobel-klik diabaikan (parity Tk <Double-1> "break").
        self._table.cellClicked.connect(self._toggle_row)
        lay.addWidget(self._table, 1)

        self._info = QLabel("")
        self._info.setStyleSheet("color: #64748b; font-weight: 600;")
        lay.addWidget(self._info)

        foot = QHBoxLayout()
        foot.addStretch(1)
        self._btn_semua = QPushButton("↻ Refresh Semua")
        self._btn_semua.clicked.connect(lambda: self._do_refresh(None))
        foot.addWidget(self._btn_semua)
        self._btn_terpilih = QPushButton("↻ Refresh Terpilih (0)")
        self._btn_terpilih.setObjectName("accent")
        self._btn_terpilih.clicked.connect(self._do_selected)
        foot.addWidget(self._btn_terpilih)
        lay.addLayout(foot)

    # =================================================================
    # POPULATE + INTERAKSI
    # =================================================================
    def _populate(self) -> None:
        self._checked.clear()
        self._table.setRowCount(len(self._entries))
        for i, e in enumerate(self._entries):
            if e.get("missing"):
                # baris sumber HILANG — merah, tak bisa diceklis (2f-06)
                # v3.23.32: sumber FILE (Saldo SO) punya teks missing
                # sendiri (file/path, bukan folder).
                _is_file_row = e["label"].startswith("Saldo SO")
                _miss_txt = ("(file tidak ditemukan / path belum diisi)"
                             if _is_file_row
                             else "(folder tidak ditemukan)")
                items = ["", e["label"], _miss_txt, "Hilang", ""]
                for c, txt in enumerate(items):
                    it = QTableWidgetItem(txt)
                    if c == 0:
                        it.setFlags(Qt.ItemFlag.NoItemFlags)
                    it.setForeground(QColor(_C_MISSING))
                    self._table.setItem(i, c, it)
                continue
            # file BERUBAH menampilkan WAKTU pada sel badge (2f-05);
            # file tak berubah → mtime saja.
            if e["changed"]:
                diubah = ("● berubah " + _fmt_mtime(e["mtime"])
                          if e["mtime"] else "● berubah")
            else:
                diubah = _fmt_mtime(e["mtime"]) if e["mtime"] else ""
            self._table.setItem(i, 0, QTableWidgetItem(_ICON_OFF))
            self._table.setItem(i, 1, QTableWidgetItem(e["label"]))
            self._table.setItem(
                i, 2, QTableWidgetItem(os.path.basename(e["path"])))
            it_d = QTableWidgetItem(diubah)
            if e["changed"]:
                it_d.setForeground(QColor(_C_CHANGED))
            self._table.setItem(i, 3, it_d)
            self._table.setItem(
                i, 4, QTableWidgetItem(_fmt_size(e["size"])))
            if e["changed"]:
                self._checked.add(i)
                self._table.item(i, 0).setText(_ICON_ON)
        self._update_state()

    def _toggle_row(self, row: int, _col: int) -> None:
        if not (0 <= row < len(self._entries)):
            return
        if self._entries[row].get("missing"):
            return  # baris folder hilang tak bisa diceklis (2f-06)
        if row in self._checked:
            self._checked.discard(row)
            self._table.item(row, 0).setText(_ICON_OFF)
        else:
            self._checked.add(row)
            self._table.item(row, 0).setText(_ICON_ON)
        self._update_state()

    def _check_all(self, on: bool) -> None:
        self._checked.clear()
        for i, e in enumerate(self._entries):
            if e.get("missing"):
                continue  # 'Semua' TIDAK mencakup baris folder hilang
            if on:
                self._checked.add(i)
            self._table.item(i, 0).setText(
                _ICON_ON if on else _ICON_OFF)
        self._update_state()

    def _check_changed(self) -> None:
        self._checked.clear()
        for i, e in enumerate(self._entries):
            if e.get("missing"):
                # v3.23.46 — AUDIT DEEP FIX (parity _check_all 2f-06 /
                # _toggle_row): baris folder HILANG tak ber-checkbox —
                # dulu ikut dicoret ☐ palsu (tampak bisa diceklis,
                # klik dibekukan _toggle_row; merusak kontrak visual
                # baris merah tanpa checkbox).
                continue
            on = bool(e["changed"])
            if on:
                self._checked.add(i)
            if self._table.item(i, 0) is not None:
                self._table.item(i, 0).setText(
                    _ICON_ON if on else _ICON_OFF)
        self._update_state()

    def selected_paths(self) -> list:
        """Path file yang tercentang (urut tampil; folder hilang skip)."""
        out = []
        for i in sorted(self._checked):
            if 0 <= i < len(self._entries):
                e = self._entries[i]
                if e.get("missing") or not e["path"]:
                    continue
                out.append(e["path"])
        return out

    def _update_state(self) -> None:
        n = sum(1 for e in self._entries if not e.get("missing"))
        n_missing = sum(1 for e in self._entries if e.get("missing"))
        m = sum(1 for e in self._entries if e["changed"])
        _ent, _nf, _hit, _miss = read_cache_stats()
        info = (f"{n} file sumber · {m} berubah sejak proses terakhir · "
                f"cache: {_nf} file tersimpan")
        if n_missing:
            # v3.23.33 — AUDIT FIX (deep audit v3.23.32): teks akurat —
            # baris 'Saldo SO · File Rekap Mentah' yang hilang adalah
            # FILE (path belum diisi / file tidak ditemukan), bukan
            # folder; dulu semua baris missing dilabeli "folder hilang".
            _n_file_miss = sum(
                1 for e in self._entries
                if e.get("missing") and e["label"].startswith("Saldo SO"))
            _n_fold_miss = n_missing - _n_file_miss
            _miss_parts = []
            if _n_fold_miss:
                _miss_parts.append(f"{_n_fold_miss} folder hilang")
            if _n_file_miss:
                _miss_parts.append(
                    f"{_n_file_miss} file Saldo SO hilang"
                    + ("/path belum diisi" if _n_file_miss == 1 else ""))
            info += " · ⚠ " + " + ".join(_miss_parts)
        self._info.setText(info)
        k = len(self._checked)
        self._btn_terpilih.setText(f"↻ Refresh Terpilih ({k})")
        self._btn_terpilih.setEnabled(k > 0)
        self._btn_semua.setEnabled(n > 0)

    # =================================================================
    # AKSI
    # =================================================================
    def _do_selected(self) -> None:
        self._do_refresh(self.selected_paths())

    def _do_refresh(self, paths) -> None:
        """Konfirmasi ringan bila 0 terpilih (hanya refresh semua yang
        bisa jalan); gate can_refresh dicek SEBELUM dialog menutup
        dirinya (pipeline hidup → DITOLAK + info jelas — audit 66 #4);
        panggil callback + tutup dialog."""
        if paths is not None and not paths:
            return
        if self._can_refresh is not None and not self._can_refresh():
            self._info.setText(
                "⚠ Pipeline sedang berjalan / masih menghentikan — "
                "refresh DITUNDA (cache tidak dibuang). Tunggu status "
                "berubah, lalu tekan Refresh lagi.")
            return
        cb = self._on_refresh
        self.accept()   # tutup (modal dilepas) SEBELUM callback berjalan
        if cb is not None:
            cb(paths)
