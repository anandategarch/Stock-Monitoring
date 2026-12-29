"""views/anomali_radar_view.py — tab 🚨 Radar Anomali (PySide6).

Engine = detect_shift_anomalies (murni, v4.1.0 — basis saldo sistem
42.17 parity). Render tabel + warna baris per penyebab + heat rasio +
✓ follow-up + popup detail (mark_tgl = tanggal shift).
"""
from __future__ import annotations

import logging
import math

import pandas as pd
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.business.anomali_shift import detect_shift_anomalies
from src.business.deviasi_engine import (
    DeviasiEngineMixin as TkDeviasi,  # v3.23.0 — engine murni (DECOUPLING P1)
)
from src.business.radar_engine import (
    COLUMNS,
    _pair_kategori_map,
    _pair_series_maps,
)
from src.business.radar_engine import (
    RadarEngineMixin as TkRadar,  # v3.23.0 — engine murni (DECOUPLING P1)
)
from src.pipeline.helpers import (
    KATEGORI_BLANK_LABEL,
    KATEGORI_DEFAULT_LABEL,
    kategori_match_mask,
)

from ..shared import parse_num_id
from ..widgets import (
    Card,
    DataTable,
    EmptyState,
    FlowLayout,
    TableFullscreenHost,
    WLabel,
    icon_header,
    make_busy_indicator,
    make_column_menu_button,
    make_find_button,
    make_fullscreen_button,
    make_sort_menu_button,
)
from .common import payload_to_df

_LOG = logging.getLogger("stock_monitoring.ui_qt.radar")

# Warna baris per keadaan penyebab (parity tag Tk: cocok_in hijau /
# in_sebagian amber / tanpa_kiriman merah).
_CAUSE_FG = {"cocok_in": "#059669", "in_sebagian": "#b45309",
             "tanpa_kiriman": "#dc2626"}


class _RadarFu:
    """Helper pasangan-level follow-up Tk-shared (parity v3.12.3:
    entri IMPORT / era nilai-tergeser tetap menandai ☑ di radar)."""

    _legacy_fp_index = TkDeviasi._legacy_fp_index
    _pair_key_index = TkDeviasi._pair_key_index
    _pair_matched_keys = TkDeviasi._pair_matched_keys
    _followup_keys_for = TkDeviasi._followup_keys_for
    _fp_stable = staticmethod(TkDeviasi._fp_stable)

    def __init__(self, store) -> None:
        self.store = store


def _kategori_match(val: str, sel) -> bool:
    """Semantik kategori_match_mask utk satu nilai (gabungan virtual /
    blank / passthrough / exact).

    v3.23.5 — AUDIT FIX 1-e#8: didelegasikan ke kategori_match_mask
    KANONIK (implementasi lokal dulu menyimpang: seleksi 'Deviasi'
    case-insensitive vs kanonik exact-case + blank; label gabungan
    LEGACY 49-karakter tak dikenali → 0 baris). Radar row values sudah
    ternormalisasi sehingga kasus umum sama — kini perilaku DIJAMIN
    identik dgn tab 📦/🧩/🧮."""
    m = kategori_match_mask(pd.Series([val]), sel)
    if m is None:
        return True
    return bool(m.iloc[0])


def _kategori_filter_rows(rows: list, sel) -> list:
    """v3.23.40 — AUDIT PERF P1: filter kategori atas DAFTAR baris
    radar dgn SATU panggilan kategori_match_mask (dulu _kategori_match
    per baris = pd.Series([val]) + pipeline mask penuh × n baris ≈
    30-80 µs/baris → 100-200 ms freeze main-thread @ ribuan anomali
    per klik kategori/⧩/buka popup). kategori_match_mask ELEMENTWISE
    (mask[i] hanya fungsi kat[i] & sel) → hasil keanggotaan per baris
    IDENTIK dgn jalur skalar."""
    if not sel or not rows:
        return rows
    vals = pd.Series([r.get("kategori", "") for r in rows],
                     dtype=object)
    m = kategori_match_mask(vals, sel)
    if m is None:
        return rows
    mask = m.to_numpy(dtype=bool)
    return [r for r, keep in zip(rows, mask) if keep]


def _rasio_heat(v) -> str | None:
    """Heat sel Rasio 3 bucket (parity Tk ×2/×4/×8).

    AUDIT FIX: nilai sel = string DISPLAY '\u00d72,5' (bukan float) —
    parse dulu (dulu float('×2,5') ValueError → heat tak pernah hidup).
    """
    r = parse_num_id(str(v).lstrip("\u00d7"))
    if r is None or math.isnan(r):
        return None
    if r >= 8:
        return "#EF9A9A"
    if r >= 4:
        return "#FFCDD2"
    if r >= 2:
        return "#FFEBEE"
    return None


class AnomaliRadarViewQt(QWidget):
    # Format Tk-shared utk _row_build (duck-typed self)
    _fmt_num = staticmethod(TkRadar._fmt_num)
    _fmt_ratio = staticmethod(TkRadar._fmt_ratio)

    def __init__(self, ctx, parent=None,
                 on_count_changed=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.data: pd.DataFrame | None = None
        self.harga_map: dict = {}
        self.konversi_map: dict | None = None
        self.saldo_sistem_map: dict = {}
        self.saldo_sistem_mode = "4217"
        self.tanggal_h = 26
        self._rows_all: list[dict] = []
        self._rows_shown: list[dict] = []
        self._kategori_sel: str | None = None
        self._col_sel: dict[str, list | None] = {}
        self._dirty = False
        # v3.23.38 — LAZY TABS: dataset baru MENUNDA sampai tab radar
        # pertama dibuka (master-prompt audit §3). KONSEKUENSI jujur:
        # badge jumlah anomali di judul tab muncul saat tab radar
        # pertama dibuka (dalu: eager pasca pipeline) — hasil hitungan
        # & baris tabel IDENTIK, hanya waktunya yang menunda.
        self._pending_load = False
        self._busy = False
        # v3.23.5 — antrean refresh + generasi worker (parity pola
        # busy/pending view deviasi/pivot — audit 2-a#4)
        self._pending = False
        self._gen = 0
        self._on_count_cb = on_count_changed
        self._fu = _RadarFu(ctx.followup_store)

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)
        card = Card()
        cl = card._lay
        cl.addWidget(icon_header(
            "Radar Anomali — Shift Deviasi", "radar"))
        desc = WLabel(
            "Baris = pasangan (barang × resto) yang deviasinya bergeser "
            "ke level baru dan masih aktif di tanggal H. Rasio = level "
            "baru ÷ baseline. Deret dibaca dari baris 3.DEVIASI; titik H "
            "mengikuti saldo sistem 42.17 (parity tabel 📦/🧩).")
        desc.setObjectName("hint")
        cl.addWidget(desc)
        # v3.23.6 — AUDIT UI: baris kontrol me-wrap saat sempit.
        row = FlowLayout()
        row.addWidget(QLabel("KATEGORI"))
        self._cb_kategori = QComboBox()
        self._cb_kategori.setMinimumWidth(170)
        self._cb_kategori.currentIndexChanged.connect(self._on_kategori)
        row.addWidget(self._cb_kategori)
        row.addSpacing(10)
        btn_reset = QPushButton("✕ Reset Filter")
        btn_reset.clicked.connect(self._reset_filter)
        row.addWidget(btn_reset)
        # v3.23.25 — 🔍 Cari kini via factory bersama make_find_button
        # (satu sumber utk SEMUA tab — dulu tombol inline di sini).
        self._btn_find = make_find_button(lambda: self._table)
        row.addWidget(self._btn_find)
        # v3.23.45 — AUDIT UX DEEP FIX P5: layar penuh Radar Anomali
        # via helper reusable TableFullscreenHost (parity ⛶ Deviasi
        # GR/PCS — master-prompt §6A; state tabel utuh, tanpa duplikat).
        self._fs_host = TableFullscreenHost(
            self, lambda: self._table, lambda: "Radar Anomali")
        row.addWidget(make_fullscreen_button(self._fs_host))
        # v3.23.25 — tombol urut EKSPLISIT (klik header JANGAN sort —
        # permintaan user; sort kini lewat tombol khusus ini).
        row.addWidget(make_sort_menu_button(lambda: self._table))
        row.addWidget(make_column_menu_button(lambda: self._table))
        # v3.23.20 — indikator lokal saat deteksi anomali berjalan
        # (deep audit loading SEMUA tab compute — pola v3.23.7 §5).
        self._prog, self._lbl_busy = make_busy_indicator(
            "Mendeteksi anomali…")
        row.addWidget(self._prog)
        row.addWidget(self._lbl_busy)
        row.addStretch(1)
        cl.addLayout(row)
        self._table = DataTable()
        model = self._table.model_()
        model.set_check_column("✓")
        model.set_row_key_column("__iid")
        model.check_toggled.connect(self._on_check_toggled)
        self._table.double_clicked.connect(self._on_double)
        self._table.setup_header_filters(
            [c[0] for c in COLUMNS if c[0] != "✓"],
            self._on_header_filter, lambda c: self._col_sel.get(c),
            self._hf_values)
        # v3.23.5 — AUDIT FIX 2-a#10: context-menu deep-link 'Buka di
        # Deviasi GR' (parity Tk app.py focus_pair — dulu fokus
        # _consume_pending_focus ada tapi TAK PERNAH ada produsen di
        # jalur Qt).
        # v3.23.7 — FIX menu GANDA: DataTable.__init__ sudah memasang
        # handler konteks default (salin/colom) — tanpa disconnect,
        # klik-kanan radar membuka DUA menu beruntun (salin lalu
        # deep-link). Lepas default dulu, pasang milik radar.
        try:
            self._table.customContextMenuRequested.disconnect(
                self._table._on_context_menu)
        except (TypeError, RuntimeError):
            pass
        self._table.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu)
        self._table.customContextMenuRequested.connect(
            self._on_context_menu)
        cl.addWidget(self._table, 1)
        self._footer = QLabel("Belum ada data.")
        self._footer.setObjectName("hint")
        self._footer.setWordWrap(True)
        cl.addWidget(self._footer)
        root.addWidget(card, 1)
        self._card = card
        self._empty = EmptyState(
            "Belum ada anomali terdeteksi",
            "Jalankan pipeline, atau tidak ada pasangan yang lolos 4 "
            "gerbang validasi shift deviasi.",
            cta_text="🚀 Jalankan Pipeline",
            cta_cb=self._go_proses)
        self._empty.hide()
        root.addWidget(self._empty, 1)

        ctx.data_ready.connect(self._on_data_ready)
        ctx.shared_changed.connect(self._on_shared_changed)
        ctx.followup_changed.connect(self._on_followup_changed)

    # ------------------------------------------------------------
    def _go_proses(self) -> None:
        cb = getattr(self.ctx, "go_to_tab", None)
        if callable(cb):
            cb("proses")

    # ------------------------------------------------------------
    def on_shown(self) -> None:
        # v3.23.38 — LAZY TABS: tuntaskan muat tertunda DULU.
        # v3.23.38b — on_shown = klaim "tab dibuka": pending dimuat LANGSUNG (force), tanpa re-check should_load_now (re-check membuat defer tak berujung bila dipanggil programatik — parity test memanggil on_shown langsung).
        if getattr(self, "_pending_load", False):
            self._pending_load = False
            self._on_data_ready_now(force=True)
            return
        if self._dirty:
            self._dirty = False
            self._refresh()

    def on_kategori_manual_changed(self) -> None:
        """Kategori manual berubah (tab ⚙️ Config instant-apply) —
        v3.23.41 — FIX BUG 3 (P2): radar dulu TIDAK terdaftar di
        Config._kategori_views() → broadcast tak pernah sampai: combo
        kategori + _rows_all (snapshot kategori per baris, dibangun
        _pair_kategori_map saat _refresh — filter kategori membaca
        snapshot TERSIMPAN itu, bukan DataFrame sumber) mempertahankan
        kategori pra-manual sampai refresh penuh berikutnya. Populate
        ulang combo + recompute rows; worker in-flight dibatalkan
        (bump _gen — compute-nya berbasis data pra-mutasi)."""
        if self.data is None or self.data.empty:
            return
        self._populate_kategori()
        if self._busy:
            self._gen = getattr(self, "_gen", 0) + 1   # buang worker basi
            self._pending = True   # flush di done()/on_fail() → refresh
            return
        self._mark_or_refresh()

    # ------------------------------------------------------------
    # v3.23.20 — indikator lokal compute (pola v3.23.7 task §5:
    # pivot/deviasi — sekarang tab Radar Anomali juga).
    # ------------------------------------------------------------
    def _busy_on(self) -> None:
        self._prog.show()
        self._lbl_busy.show()

    def _busy_off(self) -> None:
        """Matikan indikator lokal (dipanggil di SEMUA jalur akhir:
        sukses / gagal / hasil-basi-dibuang) — tak ada spinner abadi."""
        self._prog.hide()
        self._lbl_busy.hide()

    def load_data(self, data: pd.DataFrame,
                  harga_map: dict | None = None,
                  konversi_map: dict | None = None,
                  saldo_sistem_map: dict | None = None) -> None:
        # v3.23.41 CI-2 — FIX (audit B): dataset berganti / kosong saat
        # worker radar MASIH BERJALAN → hasil worker LAMA (basis dataset
        # pra-ganti) tidak boleh dipasang. Dulu load_data TIDAK menyentuh
        # _gen → done() worker lama melihat generasi MASIH cocok →
        # `self._rows_all = payload["rows"]` MEMASANG baris dataset LAMA:
        #  - dataset baru KOSONG: baris lama "hidup lagi" setelah
        #    tabel dibersihkan (jalur empty TIDAK memasang _pending —
        #    tidak ada recompute penyelamat — basi PERMANEN sampai
        #    refresh berikutnya);
        #  - dataset baru terisi: baris lama dipasang SEBELUM pending
        #    flush (flicker data salah + on_count_cb salah) — parity
        #    nominal/deviasi load_data yang sudah bump _gen.
        # Pola pembatalan codebase = gen-based discard (FunctionWorker
        # tanpa hard-kill; hasil dibuang di done()/on_fail()).
        if getattr(self, "_busy", False):
            self._gen = getattr(self, "_gen", 0) + 1   # buang worker lama
            if not (data is None or data.empty):
                self._pending = True   # flush recompute dgn dataset baru
        self.data = data
        self.harga_map = harga_map or {}
        self.konversi_map = konversi_map
        self.saldo_sistem_map = saldo_sistem_map or {}
        self.saldo_sistem_mode = self.ctx.shared_saldo_mode.mode
        self.tanggal_h = self.ctx.shared_h.h
        self._col_sel = {}   # AUDIT FIX: reset filter saat data baru
        if data is None or data.empty:
            # AUDIT FIX: data kosong → bersihkan baris basi + badge 0
            # v3.23.11 — AUDIT UI (P1/P2): model_().set_dataframe BYPASS
            # DataTable.set_dataframe (penyembunyi '__*' + fit header)
            # → kini jalur tabel penuh dgn argumen sama dgn render
            # normal supaya state 0-baris ↔ berisi konsisten.
            self._rows_all = []
            self._rows_shown = []
            self._table.set_dataframe(
                pd.DataFrame(columns=[c[0] for c in COLUMNS]),
                narrow_hide=["Penyebab", "Durasi", "Deviasi"],
                priority_cols=["Resto", "Nama Barang", "Rasio",
                               "Tanggal Kejadian"])
            self._card.hide()
            self._empty.show()
            self._footer.setText("Belum ada data.")
            if self._on_count_cb is not None:
                try:
                    self._on_count_cb(0)
                except Exception:
                    pass
            return
        self._empty.hide()
        self._card.show()
        self._populate_kategori()
        self._refresh()

    def _on_data_ready(self) -> None:
        # v3.23.6 — AUDIT RESPONSIVENESS (task §4): jangan kerjakan
        # load berat di rantai emisi SINKRON data_ready (semua slot
        # view berantai = SATU blok event-loop → GUI beku; profil
        # 120k: Σ load 7 view + config card ≈ 1,8s SATU blok).
        # Antre ke event loop (FIFO, satu view per iterasi → loop
        # bisa memproses input/paint ANTAR view) — body membaca ulang
        # ctx saat dieksekusi sehingga selalu dataset TERBARU (bukan
        # snapshot saat dijadwalkan; antrean FIFO = hasil lama tak
        # pernah menimpa dataset baru).
        self.ctx.defer_heavy(self._on_data_ready_now)

    def _on_data_ready_now(self, force: bool = False) -> None:
        # v3.23.40 — GUARD IDENTITAS DATASET (pola deviasi v3.23.38):
        # dataset yang SUDAH dimuat TIDAK dimuat ulang (menutup race
        # double-compute closure kembar antrean defer).
        if self.ctx.append1_df is not None and (
                self.data is None
                or self.data is not self.ctx.append1_df):
            # v3.23.38 — LAZY TABS: view tersembunyi TIDAK compute —
            # tandai _pending_load; on_shown (tab dibuka) memuat dgn
            # dataset TERBARU (badge jumlah menyusul saat itu).
            from .common import should_load_now
            if force or should_load_now(self):
                self.load_data(
                    self.ctx.append1_df,
                    harga_map=self.ctx.harga_map,
                    konversi_map=self.ctx.konversi_map,
                    saldo_sistem_map=self.ctx.saldo_sistem_map)
            else:
                self._pending_load = True
                self._dirty = False   # superseded oleh muat penuh

    def _on_shared_changed(self, name: str, _v) -> None:
        if name == "tanggal_h":
            self.tanggal_h = self.ctx.shared_h.h
            self._mark_or_refresh()
        elif name == "saldo_mode":
            self.saldo_sistem_mode = self.ctx.shared_saldo_mode.mode
            self._mark_or_refresh()
        elif name == "kategori":
            # v3.23.4 — FIX BUG BASELINE (ditemukan UAT mekanisme,
            # aturan §8: diperbaiki TERPISAH dari optimasi): `value`
            # adalah @property SharedKategori (bukan method) — dulu
            # dipanggil `.value()` → TypeError setiap kategori berubah
            # dari tab deviasi; exception ditelan suppress listener →
            # filter kategori radar TIDAK ikut berubah (link 2-arah
            # v3.18.6 mati satu arah) sejak era v3.21 tanpa terdeteksi.
            # v3.23.62 — FIX B.1 (deep reset audit): normalisasi
            # 'Semua' → None (mirror deviasi _on_shared_kategori_changed
            # v3.23.5 2-a#1). Dulu string 'Semua' dari broadcast tab
            # lain (memilih 'Semua' / ✕ Reset Filter) disimpan MENTAH ke
            # _kategori_sel → _apply_filters/_hf_values memfilter
            # exact-match 'SEMUA' = 0 baris (tabel radar KOSONG tiap
            # tab lain reset) + combo tak pernah menunjuk 'Semua'
            # (item 'Semua' ber-data None; findData('Semua') = -1) —
            # tampilan ≠ state sebenarnya.
            val = self.ctx.shared_kategori.value
            norm = None if (not val or val == "Semua") else val
            if norm != self._kategori_sel:
                self._kategori_sel = norm
                i = self._cb_kategori.findData(norm)
                if i < 0 and norm is None:
                    i = 0          # item 'Semua' (data None) — parity deviasi
                if i >= 0:
                    self._cb_kategori.blockSignals(True)
                    self._cb_kategori.setCurrentIndex(i)
                    self._cb_kategori.blockSignals(False)
                self._mark_or_refresh()

    def _mark_or_refresh(self) -> None:
        if self.isVisible():
            self._refresh()
        else:
            self._dirty = True

    def _populate_kategori(self) -> None:
        from src.pipeline.helpers import kategori_has_default_values
        self._cb_kategori.blockSignals(True)
        self._cb_kategori.clear()
        self._cb_kategori.addItem("Semua", None)
        # entri virtual gabungan HANYA bila relevan dgn data + default
        # Deviasi-fallback (parity Tk — audit FIX: entry gabungan di
        # data tanpa kategori rekap memfilter 0 baris)
        _dfk = self.data
        has_default = False
        if _dfk is not None and "KATEGORI" in _dfk.columns:
            has_default = kategori_has_default_values(_dfk["KATEGORI"])
        if has_default:
            self._cb_kategori.addItem(KATEGORI_DEFAULT_LABEL,
                                      KATEGORI_DEFAULT_LABEL)
        if _dfk is not None and "KATEGORI" in _dfk.columns:
            # v3.23.38 — PERF (zero-logic) unique-first (pola v3.23.37
            # pivot): set-comprehension lama men-stringify SELURUH
            # baris (273k+); hasil himpunan hanya bergantung nilai
            # UNIK → .unique() dulu. Hasil set IDENTIK.
            for v in sorted({str(x) for x in
                             _dfk["KATEGORI"].dropna().unique()
                             if str(x).strip()
                             and str(x) != KATEGORI_DEFAULT_LABEL}):
                if self._cb_kategori.findData(v) < 0:
                    self._cb_kategori.addItem(v, v)
        self._cb_kategori.addItem(KATEGORI_BLANK_LABEL,
                                  KATEGORI_BLANK_LABEL)
        # seleksi combo: posisi aktif dgn fallback "Semua" (item pertama,
        # parity Tk — dulu `sel` bisa TAK TER-BINDING saat _kategori_sel
        # None (load awal / _reset_filter) → UnboundLocalError crash).
        sel = 0
        if self._kategori_sel is not None:
            i = self._cb_kategori.findData(self._kategori_sel)
            if i >= 0:
                sel = i
            else:
                # v3.23.5 — AUDIT FIX 1-e#9: seleksi tak ada lagi di
                # data BARU → reset ke None (combo 'Semua'); dulu
                # _kategori_sel basi bertahan → _apply_filters diam-
                # diam memfilter 0 baris sementara combo menampilkan
                # 'Semua' (tampilan ≠ perilaku).
                self._kategori_sel = None
        self._cb_kategori.setCurrentIndex(sel)
        self._cb_kategori.blockSignals(False)
        # parity Tk: seleksi aktif mengikuti default combo
        if self._kategori_sel is None:
            self._kategori_sel = self._cb_kategori.currentData()

    def _on_kategori(self, *_a) -> None:
        self._kategori_sel = self._cb_kategori.currentData()
        # AUDIT FIX: broadcast DUA ARAH termasuk 'Semua' (dulu 'Semua'
        # tak di-broadcast → tab lain tetap terfilter — desync)
        try:
            self.ctx.shared_kategori.set(self._kategori_sel or "Semua")
        except Exception:
            pass
        self._mark_or_refresh()

    def _on_header_filter(self, col: str, values) -> None:
        self._col_sel[col] = values
        self._apply_filters()

    def _hf_values(self, col: str) -> list | None:
        """v3.23.10 — provider nilai popup ⧩ (AutoFilter Excel; parity
        deviasi _hf_values v3.23.9).

        Daftar nilai = nilai TERFORMAT ``disp`` dari baris anomali yang
        lolos filter LAIN (kategori + ⧩ kolom lain; kolom ``col``
        sendiri DIKECUALIKAN). Tanpa provider, popup membaca df model =
        hasil filter AKTIF termasuk filter kolom sendiri → setelah
        memfilter satu kolom, nilai lain LENYAP dari popup (bug P0
        v3.23.9 di deviasi — kini menular ke semua tab non-deviasi).
        Return None = fallback df model (belum ada deteksi).
        """
        if not self._rows_all:
            return None
        rows = self._rows_all
        if self._kategori_sel:
            rows = _kategori_filter_rows(rows, self._kategori_sel)
        for c, sel in self._col_sel.items():
            if c == col or sel is None:
                continue
            want = {str(x) for x in sel}
            rows = [r for r in rows
                    if str(r.get("disp", {}).get(c, "")) in want]
        if col not in {c[0] for c in COLUMNS}:
            return None
        counts: dict[str, int] = {}
        for r in rows:
            d = str(r.get("disp", {}).get(col, "") or "")
            counts[d] = counts.get(d, 0) + 1
        return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))

    def _reset_filter(self) -> None:
        self._col_sel = {}
        self._kategori_sel = None
        self._populate_kategori()
        # v3.23.62 — FIX B.1 (deep reset audit): RESET Radar kini ikut
        # men-broadcast kategori 'Semua' ke shared state (mirror deviasi
        # _reset_filter v3.23.5 2-a#8). Dulu reset hanya membersihkan
        # state LOKAL (_col_sel/_kategori_sel) → Deviasi GR/PCS tetap
        # memakai kategori lama = desync antar-tab setelah reset Radar.
        # Normalisasi 'Semua'→None di _on_shared_changed membuat
        # broadcast ini kembali ke view ini sebagai no-op (norm None ==
        # _kategori_sel None → early-return) — TANPA refresh ganda /
        # event loop sinkronisasi dua arah; set() sendiri sudah
        # same-value-guard (tidak men-broadcast bila shared memang
        # sudah 'Semua').
        try:
            self.ctx.shared_kategori.set("Semua")
        except Exception:
            pass
        self._apply_filters()

    # ------------------------------------------------------------
    def _refresh(self) -> None:
        if self.data is None or self.data.empty:
            return
        if self._busy:
            # v3.23.5 — AUDIT FIX 2-a#4/1-e#10: permintaan refresh saat
            # worker berjalan di-ANTRE (dulu DIBUANG SENYAP — ubah
            # H/saldo-mode/kategori di tengah deteksi = tabel basi
            # sampai trigger berikutnya).
            self._pending = True
            return
        self._busy = True
        # v3.23.20 — indikator lokal ON (hilang di SEMUA jalur akhir:
        # done normal / done hasil-basi / on_fail).
        self._busy_on()
        self._gen = getattr(self, "_gen", 0) + 1
        _gen = self._gen
        data, h = self.data, self.tanggal_h
        ss_map, ss_mode = self.saldo_sistem_map, self.saldo_sistem_mode
        harga_map, konversi_map = self.harga_map, self.konversi_map
        _row_build = TkRadar._row_build
        from src.business.nominal_common import lookup_harga_pair

        def work():
            anoms = detect_shift_anomalies(
                data, h, saldo_sistem_map=ss_map,
                saldo_sistem_mode=ss_mode)
            so_map, sa_map, dv_map = _pair_series_maps(data, h)
            kat_map = _pair_kategori_map(data)
            rows = []
            for rec in anoms.to_dict("records"):
                harga = None
                if harga_map:
                    harga = lookup_harga_pair(
                        harga_map, konversi_map,
                        str(rec.get("barang")), str(rec.get("satuan")))[0]
                rows.append(_row_build(self, rec, harga, h,
                                       so_map, sa_map, dv_map, kat_map))
            return {"rows": rows}

        def done(payload):
            self._busy = False
            self._busy_off()
            # v3.23.5 — hasil basi (data/parameter berganti saat worker
            # berjalan) dibuang + antrean di-flush
            if _gen != getattr(self, "_gen", 0):
                if self._pending:
                    self._pending = False
                    self._refresh()
                return
            self._rows_all = payload["rows"]
            self._apply_filters()
            if self._on_count_cb is not None:
                try:
                    self._on_count_cb(len(self._rows_all))
                except Exception:
                    pass
            if self._pending:
                self._pending = False
                self._refresh()

        def on_fail(msg, _tb):
            self._busy = False
            self._busy_off()
            # v3.23.41 CI-2 — hasil/error worker basi (dataset berganti
            # saat worker jalan — gen dibump load_data) dibuang SENYAP:
            # error compute dataset LAMA tak relevan utk dataset baru
            # (parity done(); dulu footer "⚠ Gagal" dari run basi ikut
            # terpasang). Antrean pending tetap di-flush.
            if _gen != getattr(self, "_gen", 0):
                if self._pending:
                    self._pending = False
                    self._refresh()
                return
            self._footer.setText(f"⚠ Gagal menghitung radar: {msg}")
            if self._pending:
                self._pending = False
                self._refresh()

        from ..workers import FunctionWorker
        self._worker = FunctionWorker(work, parent=self)
        self._worker.done.connect(done)
        self._worker.failed.connect(on_fail)
        self._worker.finished.connect(self._worker.deleteLater)
        self._worker.start()

    def _apply_filters(self) -> None:
        rows = self._rows_all
        if self._kategori_sel:
            # v3.23.40 — SATU kategori_match_mask utk semua baris (dulu
            # per-baris — lihat _kategori_filter_rows)
            rows = _kategori_filter_rows(rows, self._kategori_sel)
        for col, sel in self._col_sel.items():
            if sel is not None:
                rows = [r for r in rows
                        if str(r.get("disp", {}).get(col, "")) in
                        {str(x) for x in sel}]
        col_ids = [c[0] for c in COLUMNS]
        store = self.ctx.followup_store
        if not rows:
            # v3.23.11 — AUDIT UI (P1): jalur 0-anomali-dari-filter dulu
            # model_().set_dataframe(df + '__iid') BYPASS penyembunyi
            # kolom internal → kolom sampah `__iid` TAMPIL di header
            # (bukti probe v3.23.11 + screenshot audit). Kini jalur
            # tabel penuh: '__iid' disembunyikan + header difit (P2).
            self._table.set_dataframe(
                pd.DataFrame(columns=col_ids + ["__iid"]),
                narrow_hide=["Penyebab", "Durasi", "Deviasi"],
                priority_cols=["Resto", "Nama Barang", "Rasio",
                               "Tanggal Kejadian"])
            self._footer.setText(
                "0 anomali" + (" (terfilter)" if
                               (self._kategori_sel or self._col_sel)
                               else " terdeteksi"))
            self._rows_shown = []
            return
        # AUDIT FIX: ☑ pasangan-level (parity v3.12.3) — entri fp lama /
        # IMPORT dgn pasangan sama tetap menandai baris radar.
        fu = self._fu
        try:
            legacy = fu._legacy_fp_index()
            pair_idx = fu._pair_key_index()
        except Exception:
            legacy, pair_idx = set(), {}
        items = []
        row_of_iid: dict[str, dict] = {}
        for i, r in enumerate(rows):
            disp = r.get("disp", {})
            values = [disp.get(c, "") for c in col_ids]
            fp = r.get("fp", "")
            snap = r.get("snap")
            checked = bool(
                (fp and store.has(fp))
                or (fp and fp in legacy)
                or (snap is not None and bool(
                    fu._pair_matched_keys(snap, pair_idx))))
            values[0] = "☑" if checked else "☐"
            items.append(("", f"row_{i}",
                          {"values": values, "tags": ()}))
            row_of_iid[f"row_{i}"] = r
        self._row_of_iid = row_of_iid
        df, _iids = payload_to_df(items, col_ids)
        model = self._table.model_()
        model.set_row_key_column("__iid")

        def _row_colors(rec: dict):
            r = row_of_iid.get(str(rec.get("__iid", "")))
            if r is not None:
                return (_CAUSE_FG.get(r.get("cause_tag")), None, False)
            return (None, None, False)

        model.set_row_colors(_row_colors)

        def _heat(value, colname):
            if colname == "Rasio":
                return _rasio_heat(value)
            return None

        model.set_heat_map(_heat)
        model.set_numeric_columns(["Tanggal Kejadian", "Durasi",
                                   "Rasio", "Deviasi"])
        self._table.set_dataframe(
            df, sort_desc="Rasio",
            narrow_hide=["Penyebab", "Durasi", "Deviasi"],
            priority_cols=["Resto", "Nama Barang", "Rasio",
                           "Tanggal Kejadian"])
        self._footer.setText(
            f"{len(rows)} anomali · dobel-klik baris = detail pasangan "
            "(⚑ tanggal kejadian ditandai)")
        self._rows_shown = rows
        # v3.23.63 — tooltip hover baris DIHAPUS dari Radar atas permintaan
        # user ("hapus tooltip/hover information yang muncul ketika mouse
        # diarahkan ke elemen Radar") — dulu memasang bukti lengkap per
        # baris via install_iid_tooltip (mapping tip_of + event filter
        # viewport). Mekanisme pemasangan & mapping dibongkar TOTAL;
        # key 'tip' engine tetap dihitung (tidak menyentuh engine
        # deteksi) tapi tidak lagi ditampilkan di tab ini. Tab lain
        # (⧩ Config memakai install_iid_tooltip) tidak tersentuh.

    # ------------------------------------------------------------
    def _on_context_menu(self, pos) -> None:
        """Menu klik-kanan baris radar: deep-link ke tab 📦 Deviasi GR
        (parity Tk context menu — focus_pair + pindah tab)."""
        from PySide6.QtWidgets import QMenu
        idx = self._table.indexAt(pos)
        if not idx.isValid():
            return
        df = self._table.model_().dataframe
        if df is None or df.empty or "Resto" not in df.columns \
                or "Nama Barang" not in df.columns:
            return
        r = idx.row()
        resto = str(df.iat[r, list(df.columns).index("Resto")])
        barang = str(df.iat[r, list(df.columns).index("Nama Barang")])
        menu = QMenu(self._table)
        act = menu.addAction(f"Buka di Deviasi GR — {barang} · {resto}")
        chosen = menu.exec(self._table.viewport().mapToGlobal(pos))
        # v3.23.46 — AUDIT DEEP FIX: menu dihapus usai exec (parity
        # widgets.py _on_context_menu — QMenu bocor per klik-kanan).
        menu.deleteLater()
        if chosen is not act:
            return
        win = self.window()
        views = getattr(win, "_views", None) or {}
        dev = views.get("dev_gr")
        tabs = getattr(win, "_tabs", None)
        if dev is None or tabs is None:
            return
        tabs.setCurrentWidget(dev)
        try:
            dev.focus_pair(resto, barang)
        except Exception:
            pass

    def _on_check_toggled(self, row: int, checked: bool, _k) -> None:
        """AUDIT FIX: resolve baris via __iid (dulu model-row index —
        setelah sort header, toggle ✓ mengubah PASANGAN YANG SALAH)."""
        model = self._table.model_()
        df = model.dataframe
        if df.empty or "__iid" not in df.columns:
            return
        iid = str(df.iat[row, list(df.columns).index("__iid")])
        r = getattr(self, "_row_of_iid", {}).get(iid)
        if r is None:
            return
        store = self.ctx.followup_store
        snap = r.get("snap")
        fp = r.get("fp")
        if snap is None or not fp:
            return
        if checked:
            # AUDIT FIX: entri yang sudah ada ≠ hapus (toggle destruktif)
            if store.has(fp):
                model.set_check_state(row, True)
            else:
                store.toggle(fp, snap)
            return
        # v3.23.23 — user: "Centang follow up masih memunculkan pop up
        # itu. Harusnya untuk hapus follow up" — popup konfirmasi uncek
        # DIHAPUS: lepas ✓ LANGSUNG mengeluarkan (sapuan kunci pair tetap).
        try:
            keys = self._fu._followup_keys_for(fp, snap)
        except Exception:
            keys = []
        for k in (keys or [fp]):
            store.toggle(k, snap)

    def _on_followup_changed(self) -> None:
        # ✓ lintas-tab: cukup re-apply filter (nilai ☑ dibaca store saat
        # build baris — parity _refresh_check_cells Tk)
        if self._rows_all:
            self._apply_filters()

    def _on_double(self, rec: dict) -> None:
        r = getattr(self, "_row_of_iid", {}).get(
            str(rec.get("__iid", "")))
        if r is None:
            return
        data = self.data
        if data is None:
            return
        from .deviasi_view import show_deviasi_popup_qt
        # AUDIT FIX: satuan '-' sentinel engine → None (dulu popup KOSONG
        # utk pasangan tanpa satuan — build_popup_rows memfilter '-').
        s = str(r["rec"].get("satuan", "") or "")
        show_deviasi_popup_qt(
            self.window(), data, str(r["rec"].get("barang", "")),
            str(r["rec"].get("resto", "")),
            satuan=None if s in ("", "-", "nan", "None") else s,
            h=self.tanggal_h,
            saldo_sistem_map=self.saldo_sistem_map,
            saldo_sistem_mode=self.saldo_sistem_mode,
            mark_tgl=r["rec"].get("tgl_shift"),
            # v3.23.55 — DEEP AUDIT FIX F1: paritas konsistensi popup —
            # peta PO Menunggu diteruskan (popup Detail Deviasi adalah
            # SATU dialog shared win._dev_popup — konten pasangan harus
            # identik dari semua entry point).
            po_menunggu_map=getattr(self.ctx, "po_menunggu_map", None),
            cek_text=None)
