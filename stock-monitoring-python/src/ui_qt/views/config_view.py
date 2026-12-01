"""views/config_view.py — tab ⚙️ Config (PySide6).

Lokasi data (RootPath) + Auto File Deviasi Bulan Lalu + Info config.
Identifikasi kategori manual (tree besar + dialog) menyusul wave
berikutnya; kartu dasar dipertahankan supaya alur RootPath + dev
bulanan tetap hidup.
"""
from __future__ import annotations

import json
import logging

import pandas as pd
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..shared import config_path
from ..widgets import Card, DataTable, icon_header, info_box, warn_box
from ..workers import FunctionWorker, parse_deviasi_file_job

_LOG = logging.getLogger("stock_monitoring.ui_qt.config")


class ConfigViewQt(QWidget):

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._worker = None

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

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
        b_save = QPushButton("💾 Simpan Config")
        b_save.setObjectName("accent")
        b_save.clicked.connect(self._save)
        row.addWidget(b_save)
        l1.addLayout(row)
        root.addWidget(c1)

        # --- Dev Bulanan -------------------------------------------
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
        root.addWidget(c2)

        # --- Info ----------------------------------------------------
        c3 = Card()
        l3 = c3._lay
        l3.addWidget(icon_header("Info Config (read-only)", "info"))
        self._info = DataTable()
        self._info.setEditTriggers(self._info.EditTrigger.NoEditTriggers)
        l3.addWidget(self._info, 1)
        root.addWidget(c3, 1)

        self._load_current()

    # ------------------------------------------------------------
    def _load_current(self) -> None:
        try:
            with open(config_path(), encoding="utf-8") as f:
                cfg = json.load(f)
            self._ed_root.setText(str(cfg.get("RootPath", "")))
            self._ed_dev.setText(str(cfg.get("DeviasiBulananFolder", "")))
            self._spin_n.setValue(
                int(cfg.get("DeviasiBulananJumlah", 1) or 1))
            rows = [{"item": k, "Nilai": json.dumps(v, ensure_ascii=False)
                     [:200]}
                    for k, v in cfg.items() if k != "KategoriManual"]
            self._info.model_().set_dataframe(pd.DataFrame(rows))
        except Exception as e:
            warn_box(self, "Config", f"Gagal membaca config.json: {e}")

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
            tmp = config_path().with_suffix(".json.tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False, indent=2)
            tmp.replace(config_path())
            info_box(self, "Config", "config.json disimpan. Jalankan "
                     "ulang pipeline untuk data baru.")
            self.ctx.config_saved.emit()
        except Exception as e:
            warn_box(self, "Config", f"Gagal menyimpan: {e}")

    def _load_dev(self) -> None:
        """AUDIT FIX: auto_bulanan_paths menerima TUPLE
        (folder, (tahun, bulan), jumlah) — dulu dict → KeyError: 0 →
        tombol 'Muat Sekarang' SELALU gagal. Periode dari data pipeline
        (audit_result['period']) fallback bulan kalender sekarang
        (parity app Tk)."""
        import os
        folder = self._ed_dev.text().strip()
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
                     f"Folder belum ada di komputer ini:\n{folder}")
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
        from src.ui.deviasi_file import auto_bulanan_paths
        try:
            cfg = (folder, (int(period[0]), int(period[1])), jumlah)
            paths = auto_bulanan_paths(cfg)
        except Exception as e:
            warn_box(self, "Dev Bulanan", f"Gagal menentukan file: {e}")
            return
        if not paths:
            warn_box(self, "Dev Bulanan",
                     "Tidak ada file deviasi ditemukan di folder itu.")
            return
        self._lbl_dev.setText(f"Memuat {len(paths)} file…")

        def work():
            frames = []
            for p in paths:
                r = parse_deviasi_file_job(p)
                if r.get("ok"):
                    frames.append(r["df"])
            return pd.concat(frames, ignore_index=True) if frames else None

        def done(df):
            self._worker = None
            self.ctx.set_lalu_file(df)
            n = len(df) if df is not None else 0
            self._lbl_dev.setText(
                f"✓ {n} baris dari {len(paths)} file deviasi bulan lalu.")

        def on_fail(msg, _tb):
            self._worker = None
            self._lbl_dev.setText(f"⚠ Gagal memuat: {msg}")

        self._worker = FunctionWorker(work, parent=self)
        self._worker.done.connect(done)
        self._worker.failed.connect(on_fail)
        self._worker.finished.connect(self._worker.deleteLater)
        self._worker.start()
