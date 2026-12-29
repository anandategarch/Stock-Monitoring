"""views/followup_view.py — tab ☑ Follow Up (PySide6).

Sumber data = FollowUpStore (followup.json — persist antar sesi).
Nilai baris via method Tk-shared ``_fu_row_values`` (engine pattern —
format identik file sample user). Ekspor/impor = store.export_xlsx /
import_xlsx (murni).

v3.21.1 AUDIT FIX (deep audit migrasi):
- Render AWAL di __init__ (dulu daftar persist tak terlihat sampai
  pipeline jalan) + heading tanggal dinamis ('23'..'27' / '31•' —
  parity _refresh_date_headings) + warna baris selesai/menunggu +
  minus merah per sel.
- Impor: kunci hasil BENAR (n_added/n_read/n_skip_dup — dulu 'n' yang
  tak pernah ada → selalu '0 baris'), cek res['error'] (dulu gagal
  dilaporkan sukses), store.notify_changed() dipanggil (dulu tabel +
  badge basi) — di worker.
- Ekspor: closing_key dari data pipeline (heading '31•' utk H kecil) —
  di worker.
- Empty state: kartu disembunyikan + CTA ganda (Impor + Jalankan
  Pipeline); toggle ✓ check=True tak lagi destruktif (guard store.has).
"""
from __future__ import annotations

import logging

from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.business.followup import (
    DATE_COL_IDS,
    _closing_so_key,
    _date_heading_labels,
)
from src.business.followup_engine import COLUMNS
from src.business.followup_engine import (
    FollowUpEngineMixin as TkFollowUp,  # v3.23.0 — engine murni (DECOUPLING P1)
)

from ..theme import NEG_FG
from ..widgets import (
    Card,
    DataTable,
    EmptyState,
    TableFullscreenHost,
    ask_yes_no,
    icon_header,
    info_box,
    make_column_menu_button,
    make_find_button,
    make_fullscreen_button,
    make_sort_menu_button,
    warn_box,
)
from .common import payload_to_df

_LOG = logging.getLogger("stock_monitoring.ui_qt.followup")


class _FuEngine:
    """Method/format Tk-shared (murni pandas — tanpa widget)."""

    _fu_row_values = TkFollowUp._fu_row_values
    _fu_nominal = staticmethod(TkFollowUp._fu_nominal)
    _fu_num = staticmethod(TkFollowUp._fu_num)
    _fu_pct = staticmethod(TkFollowUp._fu_pct)
    _fu_isblank = staticmethod(TkFollowUp._fu_isblank)
    COLUMNS = COLUMNS

    def __init__(self, store) -> None:
        self.store = store


# Kolom numerik utk minus merah per sel (parity tag Tk)
# v3.23.14 — 'Nominal' ikut (parse_num_id mengurai 'Rp 1.825' /
# '(Rp 1.825)' — negatif tetap merah).
_FU_NUM_COLS = tuple(DATE_COL_IDS) + (
    "Sistem", "Deviasi", "Nominal", "Loss Surplus to BOM", "SO",
    "DEVIASI", "Selisih", "Selisih Deviasi")


class FollowUpViewQt(QWidget):

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.engine = _FuEngine(ctx.followup_store)
        self._col_sel: dict[str, list | None] = {}
        self._dirty = False
        self._worker = None

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)
        self._card = Card()
        cl = self._card._lay
        cl.addWidget(icon_header(
            "Daftar Follow Up", "check_circle",
            tooltip="Baris tercentang ✓ dari tab Deviasi/Radar — "
                    "tersimpan di followup.json antar sesi"))
        row = QHBoxLayout()
        self._lbl = QLabel("0 baris.")
        self._lbl.setObjectName("hint")
        row.addWidget(self._lbl, 1)
        self._btn_export = QPushButton("💾 Export Excel")
        self._btn_export.clicked.connect(self._on_export)
        row.addWidget(self._btn_export)
        self._btn_import = QPushButton("📥 Impor Excel")
        self._btn_import.clicked.connect(self._on_import)
        row.addWidget(self._btn_import)
        self._btn_clear = QPushButton("Kosongkan")
        self._btn_clear.setObjectName("danger")
        self._btn_clear.clicked.connect(self._on_clear)
        row.addWidget(self._btn_clear)
        # v3.23.62 — PEMERATAAN FITUR RESET (task C): tombol ✕ Reset
        # Filter utk tab Follow Up (dulu hanya filter header ⧩ + _col_sel
        # TANPA cara membersihkannya sekali klik). SEMANTIK KERAS: hanya
        # melepas filter header + render ulang — TIDAK menyentuh
        # FollowUpStore/followup.json/status centang ✓ (penghapusan data
        # adalah tombol 'Kosongkan' — dua kontrak tetap terpisah).
        self._btn_reset_filter = QPushButton("✕ Reset Filter")
        self._btn_reset_filter.setToolTip(
            "Bersihkan seluruh filter header ⧩ (semua kolom) dan "
            "tampilkan kembali SELURUH baris follow up.\n"
            "TIDAK menghapus data follow up, status centang ✓, atau "
            "isi followup.json — utk itu ada tombol 'Kosongkan'.")
        self._btn_reset_filter.clicked.connect(self._reset_filter)
        row.addWidget(self._btn_reset_filter)
        row.addWidget(make_column_menu_button(lambda: self._table))
        # v3.23.25 — tombol urut EKSPLISIT (klik header JANGAN sort)
        # + tombol cari (konsistensi SEMUA tab — dulu hanya Deviasi/Radar).
        row.addWidget(make_sort_menu_button(lambda: self._table))
        row.addWidget(make_find_button(lambda: self._table))
        # v3.23.45 — AUDIT UX DEEP FIX P5: layar penuh Follow Up via
        # helper reusable TableFullscreenHost (master-prompt §6A —
        # parity ⛶ Deviasi GR/PCS; state tabel utuh — filter/kolom/
        # centang ✓/scroll/seleksi tak tersentuh, tanpa duplikat).
        self._fs_host = TableFullscreenHost(
            self, lambda: self._table, lambda: "Follow Up")
        row.addWidget(make_fullscreen_button(self._fs_host))
        cl.addLayout(row)
        self._table = DataTable()
        model = self._table.model_()
        model.set_check_column("✓")
        model.set_row_key_column("__iid")
        model.check_toggled.connect(self._on_check_toggled)
        self._table.double_clicked.connect(self._on_double)
        self._table.setup_header_filters(
            [c[0] for c in self.engine.COLUMNS if c[0] != "✓"],
            self._on_header_filter, lambda c: self._col_sel.get(c),
            self._hf_values)
        cl.addWidget(self._table, 1)
        root.addWidget(self._card, 1)
        self._empty = EmptyState(
            "Belum ada baris Follow Up",
            "Centang kolom ✓ di tab 📦 Deviasi GR / 🧩 PCS / 🚨 Radar "
            "untuk memantau pasangan barang-resto.",
            cta_text="📥 Impor Excel Follow Up",
            cta_cb=self._on_import,
            cta2_text="🚀 Jalankan Pipeline",
            cta2_cb=self._go_proses)
        root.addWidget(self._empty, 1)
        ctx.followup_changed.connect(self._on_store_changed)
        ctx.data_ready.connect(lambda: self._mark())

        # AUDIT FIX: daftar persist tampil sejak startup
        self._refresh()

    # ------------------------------------------------------------
    def _go_proses(self) -> None:
        cb = getattr(self.ctx, "go_to_tab", None)
        if callable(cb):
            cb("proses")

    def on_shown(self) -> None:
        if self._dirty:
            self._dirty = False
            self._refresh()

    def _mark(self) -> None:
        if self.isVisible():
            self._refresh()
        else:
            self._dirty = True

    def _on_store_changed(self) -> None:
        self._mark()

    # ------------------------------------------------------------
    def _refresh(self) -> None:
        store = self.engine.store
        rows = list(store.rows.values())
        # v3.23.41 CI-2 — FIX (audit D): gagal persist TERLIHAT di tab
        # ini (parity Tk _consume_store_notes — dulu hanya [WARNING] di
        # log, jauh dari aksi ✓). Catatan TAMPIL selama flag set (tidak
        # di-reset di sini: tiap percobaan simpan toggle/clear/impor
        # meng-update flag — simpan sukses berikutnya otomatis
        # membersihkan catatan — status jujur, bukan flash sekali).
        _note = getattr(store, "last_save_error", None)
        if not rows:
            # audit FIX: kartu disembunyikan + label & tombol jujur
            self._card.hide()
            self._empty.show()
            self._lbl.setText(
                "0 baris." + (f" · ⚠ {_note}" if _note else ""))
            self._btn_export.setEnabled(False)
            self._btn_clear.setEnabled(False)
            return
        self._empty.hide()
        self._card.show()
        self._btn_export.setEnabled(True)
        self._btn_clear.setEnabled(True)
        col_ids = [c[0] for c in self.engine.COLUMNS]
        # v3.23.14 — peta harga aktif utk kolom Nominal (parity tab
        # Deviasi: harga 41.09 dari ctx — refresh otomatis saat
        # data_ready setelah pipeline).
        _hm = getattr(self.ctx, "harga_map", None) or {}
        _kv = getattr(self.ctx, "konversi_map", None) or {}
        items = []
        fp_iid = {}
        resolved_iid = {}
        for i, snap in enumerate(rows):
            info = store.resolved.get(snap.get("fp", ""), {})
            resolved = bool(info)
            nominal = self.engine._fu_nominal(snap, _hm, _kv)
            values = self.engine._fu_row_values(snap, resolved, info,
                                                nominal=nominal)
            items.append(("", f"row_{i}", {"values": values, "tags": ()}))
            fp_iid[f"row_{i}"] = snap.get("fp", "")
            resolved_iid[f"row_{i}"] = resolved
        df, _iids = payload_to_df(items, col_ids)
        df["__fp"] = [fp_iid.get(i, "") for i in df["__iid"]]
        model = self._table.model_()
        model.set_row_key_column("__iid")

        # warna baris selesai/menunggu (parity tag Tk) + minus merah
        def _row_colors(rec: dict):
            if resolved_iid.get(str(rec.get("__iid", ""))):
                return ("#059669", None, False)
            return ("#b45309", None, False)

        model.set_row_colors(_row_colors)

        hl = {}
        from ..shared import parse_num_id
        # v3.23.40 — AUDIT PERF P2: minus-merah per KOLOM vektor
        # (dulu PER SEL: 2× list.index + 2× iat + parse_num_id —
        # ±33 kolom × n baris ≈ 33k parse + 66k list.index per refresh
        # @ 500 baris followup, main thread). Semantik PERSIS: sel
        # di-highlight iff parse_num_id(v) SUKSES dan < 0 (None /
        # exception = tanpa highlight — mirror try/except lama).
        def _neg(v) -> bool:
            try:
                n = parse_num_id(v)
                return n is not None and n < 0
            except Exception:
                return False

        if len(df):
            from src.pipeline.helpers import map_unique
            _iids = df["__iid"].astype(str).to_numpy() \
                if "__iid" in df.columns else None
            for col in _FU_NUM_COLS:
                if col not in df.columns:
                    continue
                try:
                    mask = map_unique(df[col], _neg).to_numpy(dtype=bool)
                except Exception:  # noqa: S112 — best-effort kolom (parity
                    # gaya defensif ui_qt): kolom bermasalah di-skip tanpa
                    # menggugurkan highlight kolom lain.
                    continue
                if not mask.any():
                    continue
                if _iids is None:
                    continue
                for iid in _iids[mask]:
                    hl[(str(iid), col)] = (None, NEG_FG, False)
        model.set_highlight_cells(hl)

        # filter ⧩ lokal
        # v3.23.10 — simpan snapshot PRA-filter utk provider popup
        # (_hf_values) — tanpa ini popup hanya melihat hasil filter
        # AKTIF (nilai lain lenyap, bug P0 v3.23.9-parity).
        self._fu_df_all = df
        for col, sel in self._col_sel.items():
            if col in df.columns and sel is not None:
                df = df[df[col].astype(str).isin([str(x) for x in sel])]
        model.set_numeric_columns(
            [c for c in col_ids if c not in
             ("✓", "Resto", "Nama Barang", "Keterangan", "Asal",
              "Status TL", "PIC", "Ditambahkan", "Cek FU")])
        self._table.set_dataframe(
            df, narrow_hide=["SO", "DEVIASI", "Ditambahkan", "PIC"],
            priority_cols=["✓", "Resto", "Nama Barang", "Status TL",
                           "Asal"])
        # heading tanggal dinamis ('23'..'27' / '31•' — parity v3.9.6)
        self._refresh_date_headings(rows)
        n_res = sum(1 for v in resolved_iid.values() if v)
        self._lbl.setText(
            f"{len(df)} tampil · {n_res} selesai · "
            f"{len(rows) - n_res} menunggu · total {len(rows)} baris"
            + (f" · ⚠ {_note}" if _note else ""))

    def _refresh_date_headings(self, rows) -> None:
        h_ref = None
        for snap in reversed(rows):
            try:
                h_ref = int(snap.get("h"))
                break
            except (TypeError, ValueError):
                continue
        model = self._table.model_()
        if h_ref is not None:
            closing = _closing_so_key(self.ctx.append1_df)
            labels = _date_heading_labels(h_ref, closing)
            model.set_header_map(labels)
        else:
            model.set_header_map({})

    # ------------------------------------------------------------
    # v3.23.41 CI-2 — FIX (audit C): kunci IO follow-up. Attr _worker
    # DIPAKAI BERSAMA export & impor (guard trigger-ganda lama) — kunci
    # ini kini juga melindungi CHECKBOX ✓ dan tombol Kosongkan dari
    # mutasi store bersamaan saat worker IO masih berjalan.
    # ------------------------------------------------------------
    def _io_busy(self) -> bool:
        """Apakah pekerjaan export/impor masih berjalan? (cek liveness —
        RuntimeError = objek QThread sudah deleteLater = selesai; attr
        tak pernah dikosongkan setelah selesai — pola audit _on_export)."""
        _w = self._worker
        if _w is None:
            return False
        try:
            return bool(_w.isRunning())
        except RuntimeError:
            return False

    def _io_ui_lock(self) -> None:
        """Nonaktifkan tombol mutasi daftar saat IO worker jalan
        (afordansi visual; jalur kebenaran tetap guard ``_io_busy`` di
        tiap handler — CTA empty-state / keyboard tetap terlindungi)."""
        self._btn_clear.setEnabled(False)
        self._btn_import.setEnabled(False)
        self._btn_export.setEnabled(False)

    def _io_ui_unlock(self) -> None:
        """Pulihkan tombol sesuai state store (mirror _refresh:
        Kosongkan/Export hanya aktif saat ada baris)."""
        _has = bool(self.engine.store.rows)
        self._btn_clear.setEnabled(_has)
        self._btn_export.setEnabled(_has)
        self._btn_import.setEnabled(True)

    def _on_check_toggled(self, row: int, checked: bool, _k) -> None:
        """Lepas ✓ di sini = keluarkan dari daftar (parity Tk)."""
        # v3.23.41 CI-2 — FIX (audit C): impor/export berjalan = store
        # sedang dibaca/dimutasi DI THREAD WORKER (import_xlsx merge
        # rows; export_xlsx iterasi rows.values()) — toggle ✓ dari
        # thread UI di tengah itu = mutasi bersamaan: uncheck bisa
        # tertimpa merge impor, export bisa crash "dictionary changed
        # size during iteration". Centang DITOLAK + sel dikembalikan
        # ke keadaan semula (set_check_state TIDAK memancarkan
        # check_toggled — aman dari rekursi).
        if self._io_busy():
            self._table.model_().set_check_state(row, not checked)
            self.ctx.set_status(
                "⏳ Tunggu impor/export Follow Up selesai — centang "
                "ditunda.", "info")
            return
        model = self._table.model_()
        df = model.dataframe
        if df.empty or "__fp" not in df.columns:
            return
        fp = str(df.iat[row, list(df.columns).index("__fp")])
        store = self.engine.store
        if not fp:
            return
        snap = store.rows.get(fp)
        if snap is None:
            return
        if checked:
            # AUDIT FIX: centang pada entri yang SUDAH ada ≠ hapus —
            # pulihkan sel jujur (dulu toggle() justru MENGHAPUS entri).
            if store.has(fp):
                model.set_check_state(row, True)
            else:
                store.toggle(fp, snap)
            return
        # v3.23.23 — user: "Centang follow up masih memunculkan pop up
        # itu. Harusnya untuk hapus follow up" — popup konfirmasi uncek
        # DIHAPUS: lepas ✓ LANGSUNG mengeluarkan dari daftar (pulihan
        # tetap via 📥 Impor Excel).
        store.toggle(fp, snap)

    def _on_double(self, rec: dict) -> None:
        """Double-click baris → popup detail deviasi (parity Tk)."""
        fp = str(rec.get("__fp", ""))
        snap = self.engine.store.rows.get(fp)
        if snap is None:
            return
        data = self.ctx.append1_df
        if data is None:
            info_box(self, "Detail",
                     "Data pipeline belum ada — jalankan 🚀 Proses dulu "
                     "untuk membuka detail deviasi.")
            return
        from .deviasi_view import show_deviasi_popup_qt
        # parity audit 8-a P1-3: fallback nama app utk entri komparasi
        barang = snap.get("barang_app") or snap.get("barang", "")
        resto = snap.get("resto_app") or snap.get("resto", "")
        s = str(snap.get("satuan", "") or "")
        show_deviasi_popup_qt(
            self.window(), data, str(barang), str(resto),
            satuan=None if s in ("", "-", "nan", "None") else s,
            h=snap.get("h"),
            saldo_sistem_map=self.ctx.saldo_sistem_map,
            saldo_sistem_mode=self.ctx.shared_saldo_mode.mode,
            # v3.23.55 — DEEP AUDIT FIX F1: paritas konsistensi popup —
            # peta PO Menunggu diteruskan (popup Detail Deviasi adalah
            # SATU dialog shared win._dev_popup — konten pasangan harus
            # identik dari semua entry point; baris info berlabel
            # 'Status Saat Ini' = keadaan TERKINI, tetap jujur utk
            # snapshot follow up ber-anchor tanggal lama).
            po_menunggu_map=getattr(self.ctx, "po_menunggu_map", None),
            cek_text=str(snap.get("cek", "")) or None)

    def _on_header_filter(self, col: str, values) -> None:
        self._col_sel[col] = values
        self._refresh()

    def _reset_filter(self) -> None:
        """v3.23.62 — RESET FILTER header ⧩ Follow Up (pemerataan task C).

        Bersihkan SELURUH ``_col_sel`` + render ulang SATU kali → data
        Follow Up kembali ditampilkan keseluruhan (label jumlah baris
        'N tampil … total M baris' kembali N == M). Follow Up
        dirender SINKRON dari store (tanpa worker compute) — satu
        panggilan _refresh cukup, tanpa mekanisme _busy/_pending.
        Data/store/followup.json/centang ✓ TIDAK tersentuh (hanya
        lapisan filter tampilan)."""
        self._col_sel = {}
        self._refresh()

    def _hf_values(self, col: str) -> list | None:
        """v3.23.10 — provider nilai popup ⧩ (AutoFilter Excel; parity
        deviasi _hf_values v3.23.9).

        Daftar nilai dari snapshot PRA-filter (_fu_df_all — dibangun
        di _refresh sebelum loop ⧩) yang lolos filter LAIN (kolom
        ``col`` sendiri DIKECUALIKAN). Matching = astype(str).isin —
        PERSIS semantik filter ⧩ followup (nilai mentah string, bukan
        label terformat). Return None = fallback df model (store
        kosong / belum render).
        """
        df = getattr(self, "_fu_df_all", None)
        if df is None or df.empty or col not in df.columns:
            return None
        f = df
        for c, sel in self._col_sel.items():
            if c == col or sel is None or c not in f.columns:
                continue
            f = f[f[c].astype(str).isin([str(x) for x in sel])]
        if f is None or f.empty:
            return []   # empty-state popup (bukan 'semua terpilih')
        vc = f[col].astype(str).value_counts(dropna=False)
        out: list[tuple[str, int]] = []
        for val, n in vc.items():
            out.append(("" if val is None else str(val), int(n)))
        return out

    # ------------------------------------------------------------
    def _closing_key(self):
        try:
            return _closing_so_key(self.ctx.append1_df)
        except Exception:
            return None

    def _on_export(self) -> None:
        # audit — cegah trigger ganda: export/impor sebelumnya masih
        # hidup di thread (SATU attr _worker utk dua tombol) → info +
        # batal (pola config_view _worker; cek liveness — attr tak
        # pernah dikosongkan setelah selesai, RuntimeError = selesai).
        _w = self._worker
        if _w is not None:
            try:
                _busy = bool(_w.isRunning())
            except RuntimeError:
                _busy = False
            if _busy:
                info_box(self, "Export Follow Up",
                         "Pekerjaan export/impor sebelumnya masih "
                         "berjalan — tunggu selesai dulu.")
                return
        store = self.engine.store
        if not store.rows:
            return
        path, _f = QFileDialog.getSaveFileName(
            self, "Export Follow Up", "follow_up.xlsx",
            "Excel Workbook (*.xlsx)")
        if not path:
            return
        closing = self._closing_key()

        def work():
            # v3.23.48 — NARASI CERDAS + presence-blanking: dataset
            # pipeline (ctx.append1_df) + block config "FollowUpNarasi"
            # (teks Keterangan export per kondisi bisa di-custom user
            # di config.json; istilah default "kiriman") diteruskan ke
            # export. Tanpa dataset (pra-pipeline) / config tanpa key
            # → None → export perilaku lama (back-compat penuh).
            _cfg = getattr(self.ctx, "config", None)
            return {"msg": store.export_xlsx(
                        path, closing_key=closing,
                        harga_map=getattr(self.ctx, "harga_map", None) or {},
                        konversi_map=getattr(self.ctx, "konversi_map",
                                             None) or {},
                        append1_df=getattr(self.ctx, "append1_df", None),
                        narasi_cfg=(getattr(_cfg, "FollowUpNarasi", None)
                                    if _cfg is not None else None)),
                    "path": path}

        def done(res):
            self._io_ui_unlock()
            self.ctx.log(f"☑ Follow Up export: {res['msg']}")
            self.ctx.set_status(f"✓ Export Follow Up: {res['msg']}",
                                "done")

        def on_fail(msg, _tb):
            self._io_ui_unlock()
            self.ctx.log(f"⚠ Export Follow Up gagal: {msg}")
            self.ctx.set_status(f"⚠ Export gagal: {msg}", "error")

        from ..workers import FunctionWorker
        self._worker = FunctionWorker(work, parent=self)
        self._worker.done.connect(done)
        self._worker.failed.connect(on_fail)
        self._worker.finished.connect(self._worker.deleteLater)
        self._io_ui_lock()
        self._worker.start()

    def _on_import(self) -> None:
        # audit — cegah trigger ganda: guard sama dgn _on_export (attr
        # _worker dipakai BERSAMA — export yang masih jalan juga harus
        # memblok impor, dan sebaliknya).
        _w = self._worker
        if _w is not None:
            try:
                _busy = bool(_w.isRunning())
            except RuntimeError:
                _busy = False
            if _busy:
                info_box(self, "Impor",
                         "Pekerjaan export/impor sebelumnya masih "
                         "berjalan — tunggu selesai dulu.")
                return
        path, _f = QFileDialog.getOpenFileName(
            self, "Impor File Export Follow Up", "",
            "Excel Workbook (*.xlsx)")
        if not path:
            return
        store = self.engine.store

        def work():
            return store.import_xlsx(path)

        def done(result):
            self._io_ui_unlock()
            # AUDIT FIX: kunci hasil BENAR + cek error + notify_changed
            if not isinstance(result, dict):
                warn_box(self, "Impor", "Hasil impor tidak dikenali.")
                return
            err = result.get("error")
            if err:
                warn_box(self, "Impor", f"Impor gagal:\n{err}")
                self.ctx.set_status(f"⚠ Impor gagal: {err}", "error")
                return
            n_add = result.get("n_added", 0)
            n_dup = result.get("n_skip_dup", 0)
            n_blank = result.get("n_skip_blank", 0)
            n_read = result.get("n_read", 0)
            store.notify_changed()   # refresh tabel + badge (main thread)
            # v3.23.41 CI-2 — FIX (audit D): JANGAN tampilkan status
            # berhasil bila PENYIMPANAN followup.json GAGAL (baris baru
            # hanya hidup di memori — hilang saat aplikasi ditutup).
            # save_error diisi import_xlsx saat self.save() gagal (dulu
            # res["error"] tetap None → status "✓ Impor N baris"
            # padahal file tidak tertulis — status menyesatkan).
            save_err = result.get("save_error")
            if save_err:
                self.ctx.log(
                    f"⚠ Follow Up impor: +{n_add} baru MASUK MEMORI, "
                    f"tetapi gagal disimpan: {save_err}")
                warn_box(
                    self, "Impor",
                    f"{n_add} baris masuk daftar (di memori), TETAPI "
                    f"gagal disimpan ke followup.json:\n{save_err}\n\n"
                    "Perubahan hilang bila aplikasi ditutup — cek disk "
                    "/ file terkunci, lalu ulangi impor.")
                self.ctx.set_status(
                    f"⚠ Impor {n_add} baris KE MEMORI — gagal "
                    f"disimpan: {save_err}", "error")
                return
            self.ctx.log(
                f"☑ Follow Up impor: +{n_add} baru · {n_dup} duplikat "
                f"dilewati · {n_blank} kosong · {n_read} baris dibaca")
            self.ctx.set_status(
                f"✓ Impor {n_add} baris follow up "
                f"({n_dup} duplikat, {n_blank} kosong)", "done")

        def on_fail(msg, _tb):
            self._io_ui_unlock()
            self.ctx.log(f"⚠ Impor Follow Up gagal: {msg}")
            self.ctx.set_status(f"⚠ Impor gagal: {msg}", "error")

        from ..workers import FunctionWorker
        self._worker = FunctionWorker(work, parent=self)
        self._worker.done.connect(done)
        self._worker.failed.connect(on_fail)
        self._worker.finished.connect(self._worker.deleteLater)
        self._io_ui_lock()
        self._worker.start()

    def _on_clear(self) -> None:
        # v3.23.41 CI-2 — FIX (audit C): blok Kosongkan saat impor/export
        # berjalan (parity guard trigger-ganda _on_export/_on_import):
        # clear() mengosongkan store DI TENGAH pembacaan/merge worker →
        # hasil impor hilang tertimpa / export crash "dictionary changed
        # size during iteration".
        if self._io_busy():
            info_box(self, "Kosongkan",
                     "Pekerjaan export/impor masih berjalan — tunggu "
                     "selesai dulu sebelum mengosongkan daftar.")
            return
        store = self.engine.store
        if not store.rows:
            return
        if not ask_yes_no(
                self, "Kosongkan daftar?",
                f"Kosongkan SELURUH {len(store.rows)} baris follow up?\n"
                "Tindakan ini tidak bisa dibatalkan (pulihkan via "
                "impor bila ada file export)."):
            return
        store.clear()
        # v3.23.41 CI-2 — FIX (audit D): jangan klaim sukses bila persist
        # GAGAL (file terkunci/disk penuh — perubahan hanya di memori;
        # restart mengembalikan daftar lama). Catatan ⚠ juga tampil di
        # label kartu via _refresh (notify_changed dari clear()).
        _err = getattr(store, "last_save_error", None)
        if _err:
            self.ctx.set_status(
                f"⚠ Daftar dikosongkan di MEMORI, tetapi gagal "
                f"disimpan: {_err}", "error")
        else:
            self.ctx.set_status("Daftar Follow Up dikosongkan", "info")
