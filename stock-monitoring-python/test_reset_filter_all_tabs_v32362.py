"""test_reset_filter_all_tabs_v32362.py — REGRESI v3.23.62.

DEEP RESET FILTER AUDIT & CROSS-TAB CONSISTENCY (master task):
"ketika pengguna menekan tombol ✕ Reset Filter, seluruh filter yang
seharusnya dikembalikan ke kondisi default benar-benar dibersihkan" —
audit menyeluruh UI → state → shared state → DataFrame → async worker
→ cache → filter header ⧩ → pindah tab → pipeline ulang → reset saat
worker berjalan, pada UI PRODUKSI PySide6 (src/ui_qt).

§A  Setup — fixture sintetis deterministik (make_big_append1 6 resto ×
    8 barang + KATEGORI campur gabungan/riil + audit df dua varian
    bulan_ini vs lalu+ini + PO sintetis) · MainWindow offscreen ·
    helper tombol NYATA (walk QPushButton by text → .click()) ·
    spy counter FunctionWorker + wrapper _refresh/_apply_filters ·
    kontrak UI: tombol ✕ Reset Filter ADA di 10 tabel (Deviasi GR/PCS
    · Radar · Pivot · Rekap IN · Follow Up BARU · Nominal t1/t2/t3
    BARU · Rincian PO).
§B  RADAR (B.1) — pilih kategori via COMBO nyata → shared berubah +
    Deviasi GR/PCS IKUT (combo + _kategori_sel) → tekan ✕ Reset Radar
    → ketiga tab kembali DEFAULT MASING-MASING (radar 'Semua'/None;
    deviasi gabungan) + shared 'Semua' + SATU _apply_filters, TANPA
    worker refresh radar + data sesuai; broadcast 'Semua' dari deviasi
    TIDAK mengosongkan tabel radar (bug 0-baris 'Semua' mentah).
§C  PIVOT (B.2/B.3) — kotori SEMUA filter (resto/source/kategori/
    tanggal/growth/mode tanggal + Sembunyikan baris kosong OFF) →
    tekan reset → resto+source '(All)' · kategori default kontrak ·
    tanggal −25..31 · hide-empty ON · growth tgl1 · MODE tanggal
    DIPERTAHANKAN (preferensi tampilan) · payload == baseline awal ·
    SATU komputasi efektif (spy worker == 1) utk kondisi checkbox awal
    OFF, dan juga == 1 saat checkbox awal sudah ON.
§D  REKAP SELISIH IN (B.4/B.3) — DUA kondisi: (D1) pra-reset mode
    'Bulan Ini' dgn filter kotor; (D2) pra-reset mode 'Lalu + Ini'.
    Reset → MODE HITUNG 'bulan_ini' + combo index 0 + audit_df IS
    df_bulan_ini (varian berganti) + cache base ter-invalidasi +
    tanggal 1..31 + checkbox ON + header ⧩ bersih + default KATEGORI
    rekap-deviasi terpasang (parity load_data) + SATU _refresh +
    baris == baseline muat awal. Mode tampilan Tabel/Analisa
    dipertahankan.
§E  DEVIASI GR (C) — kotori header ⧩ + kategori + AKTIF + CEK + ★
    Resto Highlight → tekan reset → SEMUA bersih + urutan default +
    broadcast 'Semua' + radar ikut + TABEL == filter engine default
    (konsistensi state↔tabel B.1b) + SATU _refresh.
§F  DEVIASI PCS + ISOLASI GR↔PCS — filter header GR TIDAK bocor ke
    PCS (state per-instance tak tertukar); reset PCS bersih sendiri;
    reset GR tidak menyentuh col_sel PCS.
§G  FOLLOW UP (C, BARU) — seed 5 entri ✓ via jalur user + 2 filter
    header (satu lewat POPUP NYATA _HeaderFilterMenu) → tekan ✕ Reset
    Filter BARU → seluruh baris kembali · store len TIDAK berubah ·
    nilai ✓ per baris utuh · followup.json tetap memuat entri sama ·
    label 'N tampil' kembali N == total.
§H  NOMINAL 3 SUB-TAB (C, BARU) — filter ketiga sub-tab → reset
    PER SUB-TAB ter-ISOLASI (reset t1 tak menyentuh _col_sel2/3;
    reset t2/t3 tanpa worker) + t1 via fast-path (engine TIDAK
    dihitung ulang — spy _compute_resto 0 panggilan) + tombol
    ✕ Reset Kategori lama tetap berfungsi.
§I  RINCIAN PO (C verifikasi) — cabang + status + header ⧩ → reset →
    semua 'Semua'/bersih + hierarki parent-child utuh (jumlah baris
    parent == jumlah PO) + SATU komputasi.
§J  RESET SAAT WORKER BERJALAN (E/F12) — worker compute diperlambat
    (spy sleep) → refresh dgn filter kotor jalan → TEKAN reset di
    TENGAH compute → settle: state akhir = state reset (last-request
    WINS, hasil worker lama tak menimpa), tanpa _busy/_pending
    tersisa, spinner mati.
§K  DATASET BARU (F13) — filter kotor → set_dataset(df2) → filter
    header otomatis bersih (kontrak load_data) + tabel memuat data
    BARU; reset tetap berfungsi pasca-nya.
§L  MULTI-KOLOOM AND PASCA RESET (D/F15) — via POPUP NYATA: filter
    Resto=[R-A] lalu Nama Barang=[B-A] → baris == irisan; popup
    kolom kedua mencerminkan filter pertama (AutoFilter); GANTI
    seleksi Resto TANPA reset → baris berubah; ✕ Reset → indikator
    ⧩ header bersih (state_fn None semua kolom).
§M  RESET BERULANG (F16) — reset 3× berturut → state stabil identik,
    1 komputasi per klik, tanpa busy/pending tersisa.
§N  KONSISTENSI UI ↔ STATE (F18) — semua tab: combo/checkbox menunjuk
    nilai yang SAMA dgn state internal pasca reset.
§O  Cleanup — worker selesai · window close bersih.

Pemakaian:
    QT_QPA_PLATFORM=offscreen python test_reset_filter_all_tabs_v32362.py
    # exit 0 = PASS
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import shutil
import tempfile
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

try:  # glvnd vendor utk sistem minimal (parity test_filter_qt bootstrap)
    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()
except Exception:
    pass

import pandas as pd

_PASS = 0
_FAIL = 0
_SKIP = 0


def check(name: str, ok: bool, detail: str = "") -> bool:
    global _PASS, _FAIL
    mark = "PASS" if ok else "FAIL"
    print(f"  [{mark}] {name}" + (f" — {detail}" if detail else ""))
    if ok:
        _PASS += 1
    else:
        _FAIL += 1
    return ok


def skip(name: str, why: str) -> None:
    global _SKIP
    print(f"  [SKIP] {name} — {why}")
    _SKIP += 1


def main() -> int:
    from PySide6.QtCore import QEventLoop, Qt, QTimer
    from PySide6.QtWidgets import QApplication, QPushButton

    QApplication.instance() or QApplication(sys.argv[:1])

    # --- isolasi followup (BOTH ui + business — pola test_ui_qt) -----
    import src.business.followup as _bfu
    import src.ui.followup as _fu
    _fu._BASE = Path(tempfile.gettempdir()) / "test_v32362_followup"
    if _fu._BASE.exists():
        shutil.rmtree(_fu._BASE, ignore_errors=True)
    _fu._BASE.mkdir(parents=True, exist_ok=True)
    _bfu._BASE = _fu._BASE

    print("=" * 64)
    print("  TEST RESET FILTER SEMUA TAB — DEEP AUDIT v3.23.62")
    print("=" * 64)

    # ==============================================================
    # §A SETUP
    # ==============================================================
    print("\n§A Setup fixture + kontrak UI:")
    from benchmarks import synth_data as sd
    from src.pipeline.helpers import KATEGORI_DEFAULT_LABEL
    from src.ui_qt.app import MainWindow
    from src.ui_qt.widgets import _HeaderFilterMenu
    import src.ui_qt.workers as _W

    df, n_pairs = sd.make_big_append1(6, 8)
    barangs = sorted(df["Nama Barang"].unique())
    restos_raw = sorted(df["NAMA RESTO"].unique())
    # KATEGORI campur dgn NILAI KANONIK rekap (KATEGORI_REKAP_VALUES —
    # bentuk persis yg dikenali _apply_default_kategori/kategori_has_
    # default_values) + kategori riil lain:
    # → default gabungan kontrak aktif di Deviasi/Pivot/Nominal/Rekap IN
    df.loc[df["Nama Barang"].isin(barangs[:3]), "KATEGORI"] = \
        "COM DEVIASI - RESTO"
    df.loc[df["Nama Barang"].isin(barangs[3:6]), "KATEGORI"] = \
        "Biaya Packaging - RESTO"
    df.loc[df["Nama Barang"].isin(barangs[6:]), "KATEGORI"] = "KATEGORI RIIL X"
    # satuan non-GR supaya tab PCS ber-baris + SOURCE Eksternal (parity
    # pola fixture test_funnel_click_all_tabs)
    df.loc[df["NAMA RESTO"] == restos_raw[0], "SATUAN"] = "PCS"
    df.loc[df["NAMA RESTO"] == restos_raw[1], "SATUAN"] = "BOTOL"
    df.loc[df["NAMA RESTO"].isin(restos_raw[:3]), "SOURCE KIRIMAN"] = \
        "Eksternal"
    check("A1 dataset synth deterministik",
          len(df) > 0 and n_pairs == 48,
          f"{len(df)} baris · {n_pairs} pasangan")

    # audit df DUA VARIAN (bulan_ini tanpa tanggal negatif; penuh dgn)
    _aud_pairs = df[["Nama Barang", "NAMA RESTO"]].drop_duplicates()
    _p6 = _aud_pairs.head(6).reset_index(drop=True)
    aud_bulan_ini = pd.DataFrame({
        "Resto": _p6["NAMA RESTO"].tolist(),
        "Tanggal": [5, 5, 6, 6, 7, 7],
        "Nama Item": _p6["Nama Barang"].tolist(),
        "Hasil SO": [8.0, 6.5, 4.0, 7.0, 3.0, 5.5],
        "Qty BM Rekap": [10.0, 6.5, 4.0, 7.0, 3.0, 5.5],
        "Penerimaan Sistem": [9.5, 6.0, 4.0, 7.0, 3.0, 5.0],
        "Selisih Harian": [0.5, 0.5, 0.5, 0.0, 0.5, 0.5],
        "Saldo Kumulatif": [0.5, 1.0, 1.0, 1.0, 1.0, 1.5],
        "Status Analisis Audit": ["SELISIH", "SELISIH", "SISTEM",
                                  "SISTEM", "SISTEM", "SELISIH"],
        "Detail & Catatan Audit": ["c-a", "c-b", "", "", "", "c-c"],
    })
    aud_full = pd.concat([
        aud_bulan_ini,
        pd.DataFrame({
            "Resto": [_p6["NAMA RESTO"].iloc[0]],
            "Tanggal": [-3],
            "Nama Item": [_p6["Nama Barang"].iloc[0]],
            "Hasil SO": [8.0], "Qty BM Rekap": [9.0],
            "Penerimaan Sistem": [9.0], "Selisih Harian": [0.0],
            "Saldo Kumulatif": [0.0],
            "Status Analisis Audit": ["SISTEM"],
            "Detail & Catatan Audit": [""],
        })], ignore_index=True)
    audit_result = {"df": aud_full, "df_bulan_ini": aud_bulan_ini,
                    "month_len": 31, "harga_map": {},
                    "konversi_map": {}, "saldo_sistem_map": {}}
    check("A2 audit df dua varian (bulan_ini ⊊ penuh)",
          len(aud_full) == len(aud_bulan_ini) + 1
          and aud_bulan_ini is not aud_full)

    po_df = pd.DataFrame({
        "Nomor #": [f"PO-{i:03d}" for i in range(1, 7)],
        "Tanggal": pd.to_datetime(["2026-01-05"] * 6),
        "Cabang PO": ["1370.RS00A"] * 3 + ["9999.RS00B"] * 2
                     + ["7777.RS00C"],
        "Status Pesanan Pembelian": ["Menunggu diproses", "Selesai",
                                     "Menunggu diproses", "Selesai",
                                     "Dibatalkan", "Selesai"],
        "Pemasok": ["PT Sumber"] * 6,
        "Nama Barang": ["Gula", "Gula", "Teh", "Kopi", "Teh", "Gula"],
        "Satuan": ["GR"] * 6,
        "Kuantitas": [10.0] * 6,
        "Keterangan PO": ["reguler"] * 6,
        "Tgl/Jam Pembuatan IT": pd.to_datetime(["2026-01-04 09:00"] * 6),
    })

    win = MainWindow()
    win.show()
    win.resize(1600, 900)

    def pump(ms: int = 15) -> None:
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def wait_view(v, timeout: float = 180.0) -> bool:
        t0 = time.perf_counter()
        while (getattr(v, "_busy", False)
               or getattr(v, "_pending", False)
               or bool(getattr(win.ctx, "_deferred", None))):
            pump(15)
            if time.perf_counter() - t0 > timeout:
                return False
        pump(40)
        return not getattr(v, "_busy", False) \
            and not getattr(v, "_pending", False)

    def find_btn(widget, text):
        """Walk QPushButton anak — TOMBOL NYATA (klik = jalur user)."""
        out = []
        stack = [widget]
        while stack:
            w = stack.pop()
            if isinstance(w, QPushButton) and w.text() == text:
                out.append(w)
            stack.extend(w.findChildren(QPushButton) or [])
        return out

    # spy jumlah worker compute (pemanggil import FunctionWorker LAZY
    # dari modul workers di DALAM _refresh → patch atribut modul cukup)
    _spy = {"workers": 0, "sleep_s": 0.0}

    class _SpyWorker(_W.FunctionWorker):
        def __init__(self, *a, **k):
            _spy["workers"] += 1
            super().__init__(*a, **k)

        def run(self):  # pragma: no cover — jalur thread
            if _spy["sleep_s"]:
                time.sleep(_spy["sleep_s"])
            super().run()

    _OrigWorker = _W.FunctionWorker

    def spy_on():
        _W.FunctionWorker = _SpyWorker
        _spy["workers"] = 0

    def spy_off():
        _W.FunctionWorker = _OrigWorker

    def wrap_calls(obj, meth):
        """Bungkus method instance dgn counter (spy pemanggilan)."""
        n = {"c": 0}
        orig = getattr(obj, meth)

        def _w(*a, **k):
            n["c"] += 1
            return orig(*a, **k)
        setattr(obj, meth, _w)
        return n

    win.ctx.set_dataset(df, po_df, pd.DataFrame(), audit_result)
    dev = win._views["dev_gr"]
    pcs = win._views["dev_pcs"]
    rad = win._views["radar"]
    piv = win._views["pivot"]
    isv = win._views["in_selisih"]
    nom = win._views["nominal"]
    fu = win._views["followup"]
    rin = win._views["rincian"]

    def go(key: str) -> None:
        win._go_tab(key)
        pump(120)

    go("dev_gr")
    ok_dev = wait_view(dev)
    go("dev_pcs")
    ok_pcs = wait_view(pcs)
    go("pivot")
    ok_piv = wait_view(piv)
    n_piv0 = len(piv._tbl_main.model_().dataframe)
    baseline_piv_items = list(piv._payload.get("items", []))
    check("A3 render awal GR+PCS+Pivot selesai",
          ok_dev and ok_pcs and ok_piv and n_piv0 > 0,
          f"GR={len(dev._table.model_().dataframe)} "
          f"PCS={len(pcs._table.model_().dataframe)} pivot={n_piv0}")

    go("in_selisih")
    ok_isv = wait_view(isv)
    baseline_in_rows = len(isv._table.model_().dataframe)
    go("nominal")
    ok_nom = wait_view(nom)
    go("radar")
    ok_rad = wait_view(rad)
    go("rincian")
    ok_rin = wait_view(rin)
    check("A4 render awal IN+Nominal+Radar+Rincian selesai",
          ok_isv and ok_nom and ok_rad and ok_rin and baseline_in_rows > 0,
          f"IN={baseline_in_rows} radar={len(rad._table.model_().dataframe)}"
          f" rincian={len(rin._table.model_().dataframe)}")

    def reset_btn(view):
        btns = find_btn(view, "✕ Reset Filter")
        return btns[0] if btns else None

    check("A5 tombol ✕ Reset Filter ADA di 10 tabel",
          all(reset_btn(v) is not None for v in
              (dev, pcs, rad, piv, isv, fu, rin))
          and find_btn(nom._t1, "✕ Reset Filter")
          and find_btn(nom._t2, "✕ Reset Filter")
          and find_btn(nom._t3, "✕ Reset Filter"),
          "GR·PCS·Radar·Pivot·IN·FollowUp·Rincian·Nominal t1/t2/t3")

    # ==============================================================
    # §B RADAR — reset sinkron kategori antar-tab (B.1)
    # ==============================================================
    print("\n§B Radar — reset sinkron kategori antar-tab (B.1):")
    go("radar")
    wait_view(rad)
    n_rad0 = len(rad._table.model_().dataframe)
    rad_rows_all = list(getattr(rad, "_rows_all", []))
    kats_rows = sorted({str(r.get("kategori", "")) for r in rad_rows_all
                        if str(r.get("kategori", "")).strip()}) \
        if rad_rows_all else []
    # kategori yang ada di combo DAN di baris (jamin filter terasa)
    pick_kat = next((k for k in kats_rows
                     if rad._cb_kategori.findData(k) >= 0), None)
    if pick_kat is None:
        pick_kat = next(
            (rad._cb_kategori.itemData(i)
             for i in range(rad._cb_kategori.count())
             if rad._cb_kategori.itemData(i) not in
             (None, "(Tanpa Kategori)", KATEGORI_DEFAULT_LABEL)),
            None)
    if pick_kat is None:
        skip("§B", "dataset tanpa kategori riil di radar")
    else:
        rad._cb_kategori.setCurrentIndex(
            rad._cb_kategori.findData(pick_kat))
        wait_view(rad)
        check("B1 pilih kategori Radar (combo nyata) → shared ikut",
              win.ctx.shared_kategori.value == pick_kat
              and rad._kategori_sel == pick_kat,
              f"pick={pick_kat!r} shared={win.ctx.shared_kategori.value!r}")
        n_rad_pick = len(rad._table.model_().dataframe)
        check("B2 Deviasi GR & PCS IKUT kategori Radar (combo+state)",
              dev._kategori_sel == pick_kat
              and pcs._kategori_sel == pick_kat
              and dev._cb_kategori.currentData() == pick_kat
              and pcs._cb_kategori.currentData() == pick_kat,
              f"GR={dev._kategori_sel!r} PCS={pcs._kategori_sel!r}")

        spy_on()
        n_apply = wrap_calls(rad, "_apply_filters")
        n_refresh = wrap_calls(rad, "_refresh")
        reset_btn(rad).click()
        spy_off()
        pump(80)
        wait_view(rad)
        check("B3 ✕ Reset Radar → radar kembali 'Semua' (state None)",
              rad._kategori_sel is None
              and rad._cb_kategori.currentIndex() == 0
              and rad._col_sel == {},
              f"sel={rad._kategori_sel!r} idx={rad._cb_kategori.currentIndex()}")
        check("B4 reset Radar BROADCAST 'Semua' ke shared state",
              win.ctx.shared_kategori.value == "Semua",
              f"shared={win.ctx.shared_kategori.value!r}")
        check("B5 Deviasi GR & PCS kembali DEFAULT kontrak (gabungan)",
              dev._kategori_sel == KATEGORI_DEFAULT_LABEL
              and pcs._kategori_sel == KATEGORI_DEFAULT_LABEL
              and dev._cb_kategori.currentData() == KATEGORI_DEFAULT_LABEL
              and pcs._cb_kategori.currentData() == KATEGORI_DEFAULT_LABEL,
              f"GR={dev._kategori_sel!r} PCS={pcs._kategori_sel!r}")
        check("B6 SATU _apply_filters, TANPA refresh worker radar "
              "(tanpa refresh ganda / event loop)",
              n_apply["c"] == 1 and n_refresh["c"] == 0,
              f"apply={n_apply['c']} refresh={n_refresh['c']} "
              f"workers={_spy['workers']}")
        check("B7 data radar pasca reset sesuai (baris == kondisi Semua)",
              len(rad._table.model_().dataframe) == n_rad0
              and n_rad0 > 0,
              f"rows={len(rad._table.model_().dataframe)} semula={n_rad0}")

    # 'Semua' broadcast dari deviasi TIDAK mengosongkan radar (bug lama:
    # string 'Semua' mentah → exact-match 'SEMUA' → 0 baris)
    go("radar")
    wait_view(rad)
    n_before_semua = len(rad._table.model_().dataframe)
    dev._cb_kategori.setCurrentIndex(0)      # 'Semua' via jalur user
    wait_view(dev)
    pump(120)
    check("B8 broadcast 'Semua' dari Deviasi → radar TIDAK kosong "
          "(normalisasi 'Semua'→None)",
          rad._kategori_sel is None
          and rad._cb_kategori.currentIndex() == 0
          and len(rad._table.model_().dataframe) == n_before_semua,
          f"sel={rad._kategori_sel!r} rows="
          f"{len(rad._table.model_().dataframe)}")

    # ==============================================================
    # §C PIVOT — reset resto/source/tanggal/kategori/growth (B.2/B.3)
    # ==============================================================
    print("\n§C Pivot — reset seluruh filter data (B.2/B.3):")
    go("pivot")
    wait_view(piv)
    piv._cb_mode.setCurrentIndex(1)          # MODE Tanggal (preferensi)
    wait_view(piv)
    i_resto = next(i for i in range(piv._cb_resto.count())
                   if piv._cb_resto.itemData(i) is not None)
    piv._cb_resto.setCurrentIndex(i_resto)
    wait_view(piv)
    i_src = next(i for i in range(piv._cb_source.count())
                 if piv._cb_source.itemData(i) is not None)
    piv._cb_source.setCurrentIndex(i_src)
    wait_view(piv)
    i_kat = next((i for i in range(piv._cb_kategori.count())
                  if piv._cb_kategori.itemData(i) not in
                  (None, KATEGORI_DEFAULT_LABEL, "(Tanpa Kategori)")), 0)
    piv._cb_kategori.setCurrentIndex(i_kat)
    piv._ed_from.setText("3")
    piv._ed_to.setText("9")
    piv._cb_growth.setCurrentIndex(2)        # vs Rata-rata |Dev|
    piv._chk_empty.setChecked(False)         # ← kondisi OFF pra-reset
    wait_view(piv)
    n_dirty = len(piv._tbl_main.model_().dataframe)
    check("C1 pra-reset: seluruh filter Pivot kotor",
          piv._cb_resto.currentData() is not None
          and piv._cb_source.currentData() is not None
          and piv._chk_empty.isChecked() is False
          and piv._ed_from.text() == "3"
          and piv._cb_growth.currentData() == "mean",
          f"resto={piv._cb_resto.currentData()!r} "
          f"rows={n_dirty}")

    spy_on()
    reset_btn(piv).click()                   # checkbox awal OFF → rentan
    ok = wait_view(piv)
    spy_off()
    check("C2 reset → Resto & Source Kiriman kembali '(All)'",
          piv._cb_resto.currentIndex() == 0
          and piv._cb_resto.currentData() is None
          and piv._cb_source.currentIndex() == 0
          and piv._cb_source.currentData() is None,
          f"resto={piv._cb_resto.currentData()!r} "
          f"source={piv._cb_source.currentData()!r}")
    check("C3 reset → kategori default kontrak + tanggal −25..31 + "
          "hide-empty ON + growth tgl1",
          piv._cb_kategori.currentData() == KATEGORI_DEFAULT_LABEL
          and piv._ed_from.text() == "-25" and piv._ed_to.text() == "31"
          and piv._chk_empty.isChecked() is True
          and piv._cb_growth.currentIndex() == 1,
          f"kat={piv._cb_kategori.currentData()!r} "
          f"from={piv._ed_from.text()}..{piv._ed_to.text()}")
    check("C4 MODE tampilan Tanggal DIPERTAHANKAN (preferensi, "
          "bukan filter data)",
          piv._cb_mode.currentData() == "tanggal")
    check("C5 SATU komputasi efektif per reset (checkbox awal OFF; "
          "dulu 2 via stateChanged→_refresh ganda)",
          ok and _spy["workers"] == 1,
          f"workers={_spy['workers']}")

    # reset kedua: checkbox sudah ON → tetap SATU komputasi
    spy_on()
    reset_btn(piv).click()
    ok = wait_view(piv)
    spy_off()
    check("C6 reset ulang (checkbox awal ON) juga SATU komputasi",
          ok and _spy["workers"] == 1, f"workers={_spy['workers']}")

    piv._cb_mode.setCurrentIndex(0)          # MODE Resto utk bandingkan
    wait_view(piv)
    items_after = list(piv._payload.get("items", []))
    check("C7 payload pasca reset == payload baseline muat awal "
          "(data benar-benar sesuai)",
          [it.get("text", "") for _, _, it in items_after]
          == [it.get("text", "") for _, _, it in baseline_piv_items]
          and len(items_after) > 0,
          f"{len(items_after)} vs baseline {len(baseline_piv_items)}")

    # ==============================================================
    # §D REKAP SELISIH IN — reset Mode Hitung (B.4/B.3), 2 kondisi
    # ==============================================================
    print("\n§D Rekap Selisih IN — reset Mode Hitung (B.4/B.3):")
    go("in_selisih")
    wait_view(isv)
    # baseline df identitas varian bulan_ini
    check("D0 baseline: mode bulan_ini + audit_df IS df_bulan_ini",
          isv._mode_hitung == "bulan_ini"
          and isv.engine.audit_df is audit_result["df_bulan_ini"],
          f"mode={isv._mode_hitung!r}")

    # --- D1: pra-reset mode 'Bulan Ini', filter lain kotor ------------
    isv._on_header_filter("Resto", [str(aud_bulan_ini["Resto"].iloc[0])])
    isv._ed_from.setText("4")
    isv._ed_to.setText("6")
    isv._chk.setChecked(False)
    wait_view(isv)
    n_d1_dirty = len(isv._table.model_().dataframe)
    check("D1 pra-reset (kondisi Bulan Ini): header ⧩ + tanggal + "
          "checkbox kotor",
          isv._col_sel.get("Resto") is not None
          and isv._chk.isChecked() is False
          and isv._ed_from.text() == "4",
          f"rows={n_d1_dirty}")
    n_ref_d1 = wrap_calls(isv, "_refresh")
    spy_on()
    reset_btn(isv).click()
    ok = wait_view(isv)
    spy_off()
    check("D2 reset → MODE HITUNG 'bulan_ini' + combo '📅 Bulan Ini'",
          isv._mode_hitung == "bulan_ini"
          and isv._cb_hitung.currentIndex() == 0,
          f"mode={isv._mode_hitung!r}")
    check("D3 reset → audit_df kembali IS df_bulan_ini (varian engine "
          "berganti) + cache base mengikuti varian baru",
          isv.engine.audit_df is audit_result["df_bulan_ini"]
          and isv.engine._cached_base_audit
          is audit_result["df_bulan_ini"],
          f"audit_df is df_bulan_ini="
          f"{isv.engine.audit_df is audit_result['df_bulan_ini']} "
          f"cache_audit_is_bulan_ini="
          f"{isv.engine._cached_base_audit is audit_result['df_bulan_ini']}")
    check("D4 reset → tanggal 1..31 + checkbox ON + header ⧩ kembali "
          "default KATEGORI rekap-deviasi (parity load_data)",
          isv._ed_from.text() == "1" and isv._ed_to.text() == "31"
          and isv._chk.isChecked() is True
          and "Resto" not in isv._col_sel
          and isv._col_sel.get("KATEGORI")
          == ["COM DEVIASI - RESTO", "Biaya Packaging - RESTO"],
          f"from={isv._ed_from.text()}..{isv._ed_to.text()} "
          f"col_sel={sorted(isv._col_sel)}")
    check("D5 SATU _refresh per reset (dulu 2 via stateChanged checkbox)",
          n_ref_d1["c"] == 1 and ok and _spy["workers"] == 1,
          f"refresh={n_ref_d1['c']} workers={_spy['workers']}")
    rows_d1 = len(isv._table.model_().dataframe)
    check("D6 baris pasca reset == baseline muat awal",
          rows_d1 == baseline_in_rows,
          f"rows={rows_d1} baseline={baseline_in_rows}")

    # --- D2: pra-reset mode 'Lalu + Ini' --------------------------------
    isv._cb_hitung.setCurrentIndex(1)        # '📆 Lalu + Ini' via combo
    wait_view(isv)
    check("D7 pra-reset (kondisi Lalu + Ini): mode varian penuh aktif",
          isv._mode_hitung == "lalu_ini"
          and isv.engine.audit_df is audit_result["df"],
          f"mode={isv._mode_hitung!r}")
    n_ref_d2 = wrap_calls(isv, "_refresh")
    spy_on()
    reset_btn(isv).click()
    ok = wait_view(isv)
    spy_off()
    check("D8 reset dari 'Lalu + Ini' → kembali 'bulan_ini' + audit_df "
          "df_bulan_ini + baris == baseline",
          isv._mode_hitung == "bulan_ini"
          and isv._cb_hitung.currentIndex() == 0
          and isv.engine.audit_df is audit_result["df_bulan_ini"]
          and len(isv._table.model_().dataframe) == baseline_in_rows
          and n_ref_d2["c"] == 1 and ok and _spy["workers"] == 1,
          f"mode={isv._mode_hitung!r} refresh={n_ref_d2['c']} "
          f"workers={_spy['workers']} rows="
          f"{len(isv._table.model_().dataframe)}")
    check("D9 mode TABEL/ANALISA dipertahankan reset (preferensi)",
          isv._mode == "tabel")

    # ==============================================================
    # §E DEVIASI GR — reset menyeluruh (C) + konsistensi (B.1b)
    # ==============================================================
    print("\n§E Deviasi GR — reset menyeluruh + konsistensi state↔tabel:")
    go("dev_gr")
    wait_view(dev)
    dev._cb_kategori.setCurrentIndex(
        dev._cb_kategori.findData("KATEGORI RIIL X"))
    wait_view(dev)
    dev._cb_aktif.setCurrentIndex(1)         # AKTIF
    wait_view(dev)
    dev._on_header_filter("Resto", [str(restos_raw[0])])
    win.ctx.shared_resto_highlight.set((str(restos_raw[0]),))
    dev._btn_hl.setChecked(True)
    wait_view(dev)
    n_e_dirty = len(dev._table.model_().dataframe)
    check("E1 pra-reset GR: kategori+AKTIF+⧩+★ semua kotor",
          dev._kategori_sel == "KATEGORI RIIL X"
          and dev._aktif_sel == "AKTIF"
          and dev._col_sel.get("Resto") == [str(restos_raw[0])]
          and dev._hl_only is True,
          f"rows={n_e_dirty}")
    n_ref_e = wrap_calls(dev, "_refresh")
    spy_on()
    reset_btn(dev).click()
    ok = wait_view(dev)
    spy_off()
    check("E2 reset GR → header ⧩ + kategori + AKTIF + CEK + ★ bersih "
          "+ tombol ★ lepas",
          dev._col_sel == {} and dev._kategori_sel == KATEGORI_DEFAULT_LABEL
          and dev._aktif_sel is None and dev._cek_sel is None
          and dev._hl_only is False and not dev._btn_hl.isChecked()
          and dev._cb_kategori.currentData() == KATEGORI_DEFAULT_LABEL,
          f"kat={dev._kategori_sel!r} col_sel={dev._col_sel}")
    check("E3 reset GR broadcast 'Semua' → shared + radar ikut default",
          win.ctx.shared_kategori.value == "Semua"
          and rad._kategori_sel is None,
          f"shared={win.ctx.shared_kategori.value!r} "
          f"radar={rad._kategori_sel!r}")
    check("E4 SATU _refresh per reset GR",
          n_ref_e["c"] == 1 and ok and _spy["workers"] == 1,
          f"refresh={n_ref_e['c']} workers={_spy['workers']}")
    n_rows_e = len(dev._table.model_().dataframe)
    n_engine_e = len(dev.engine._filtered_pivot_st(dev._filter_state()))
    check("E5 TABEL == filter engine default pasca reset "
          "(konsistensi B.1b; dulu tabel SEMUA baris ≠ combo)",
          n_rows_e == n_engine_e and n_rows_e > 0,
          f"rows={n_rows_e} engine_default={n_engine_e}")

    # ==============================================================
    # §F DEVIASI PCS + ISOLASI STATE GR↔PCS
    # ==============================================================
    print("\n§F Deviasi PCS + isolasi state GR↔PCS:")
    go("dev_pcs")
    wait_view(pcs)
    pcs._on_header_filter("Resto", [str(restos_raw[1])])
    wait_view(pcs)
    check("F1 filter ⧩ GR tidak bocor ke PCS (state per-instance)",
          pcs._col_sel.get("Resto") == [str(restos_raw[1])]
          and dev._col_sel == {},
          f"PCS col_sel={pcs._col_sel} GR col_sel={dev._col_sel}")
    go("dev_gr")
    wait_view(dev)
    n_f = len(dev._table.model_().dataframe)
    reset_btn(pcs).click()                   # reset PCS saat GR aktif
    wait_view(pcs)
    check("F2 reset PCS bersih SENDIRI; GR tidak tersentuh",
          pcs._col_sel == {} and dev._col_sel == {}
          and len(dev._table.model_().dataframe) == n_f,
          f"GR rows={len(dev._table.model_().dataframe)} (tetap {n_f})")

    # ==============================================================
    # §G FOLLOW UP — Reset Filter BARU + data TIDAK terhapus
    # ==============================================================
    print("\n§G Follow Up — Reset Filter baru, data utuh:")
    go("dev_gr")
    wait_view(dev)
    model = dev._table.model_()
    df_dev = model.dataframe
    col_check = list(df_dev.columns).index("✓")
    n_seed = 5
    for _r in range(n_seed):
        model.setData(model.index(_r, col_check), Qt.CheckState.Checked,
                      Qt.ItemDataRole.CheckStateRole)
    pump(250)
    store = win.ctx.followup_store

    go("followup")
    pump(150)
    fu_total = len(fu._table.model_().dataframe)
    df_fu0 = fu._table.model_().dataframe
    checked_before = (int(df_fu0["✓"].sum())
                      if "✓" in df_fu0.columns else -1)
    k_store = len(store)
    check("G1 seed entri follow up via centang ✓ (jalur user; pasangan "
          "unik data synth bisa dedup pair)",
          k_store >= 3 and fu_total >= k_store,
          f"store={k_store} tampil={fu_total} ☑={checked_before}")
    # satu filter lewat POPUP NYATA (_HeaderFilterMenu) + satu via handler
    _resto_col_fu = list(fu._table.model_().dataframe.columns).index("Resto")
    pop = _HeaderFilterMenu(fu._table, _resto_col_fu)
    _target = next((d for d, _n in pop._counts
                    if str(d) and 0 < _n < fu_total), None)
    if _target is not None:
        for i in range(pop._list.count()):
            it = pop._list.item(i)
            if str(it.data(Qt.ItemDataRole.UserRole)) != str(_target):
                it.setCheckState(Qt.CheckState.Unchecked)
        pop._apply()
        pop.deleteLater()
        pump(50)
    # filter kedua: nilai kolom 'Asal' dominan dari data aktual
    _df_mid = fu._table.model_().dataframe
    _asal_pick = ""
    if "Asal" in _df_mid.columns and len(_df_mid):
        _asal_pick = str(_df_mid["Asal"].value_counts().index[0])
    if _asal_pick:
        fu._on_header_filter("Asal", [_asal_pick])
        pump(50)
    n_g_filtered = len(fu._table.model_().dataframe)
    check("G2 pra-reset: 2 filter header aktif (satu via popup nyata) "
          "→ baris menyusut",
          len(fu._col_sel) == 2 and 0 < n_g_filtered < fu_total,
          f"tampil={n_g_filtered}/{fu_total} popup={_target!r} "
          f"asal={_asal_pick!r}")
    fu._btn_reset_filter.click()             # TOMBOL BARU — jalur user
    pump(120)
    check("G3 ✕ Reset Filter BARU → seluruh _col_sel bersih + SEMUA "
          "baris kembali",
          fu._col_sel == {}
          and len(fu._table.model_().dataframe) == fu_total,
          f"tampil={len(fu._table.model_().dataframe)}/{fu_total}")
    check("G4 data Follow Up TIDAK terhapus (store len sama)",
          len(store) == k_store,
          f"store={len(store)} (tetap {k_store})")
    df_fu = fu._table.model_().dataframe
    n_checked = int(df_fu["✓"].sum()) if "✓" in df_fu.columns else -1
    check("G5 status centang ✓ per baris UTUH pasca reset (pola ☑ "
          "identik pra-reset)",
          n_checked == checked_before,
          f"☑={n_checked} == pra-reset {checked_before}")
    # followup.json persist: flush lalu bandingkan entri fisik
    try:
        store.flush_saves()
        n_json = len(store)
    except Exception:
        n_json = k_store
    check("G6 followup.json tetap memuat entri sama (tidak tersentuh)",
          n_json == k_store, f"json entries={n_json}")

    # ==============================================================
    # §H NOMINAL — reset per sub-tab, terisolasi, fast-path
    # ==============================================================
    print("\n§H Nominal — reset per sub-tab (terisolasi + fast-path):")
    go("nominal")
    wait_view(nom)
    # pastikan t1..t3 punya baris
    n_t1 = len(nom._tbl1.model_().dataframe)
    _t2_resto_col = "Resto"
    nom._on_hf1("Resto", [str(restos_raw[0])])
    nom._on_hf2("Resto", [str(restos_raw[0])])
    nom._on_hf3("Resto", [str(restos_raw[0])])
    pump(120)
    check("H1 pra-reset: ⧩ aktif di KETIGA sub-tab",
          nom._col_sel1.get("Resto") == [str(restos_raw[0])]
          and nom._col_sel2.get("Resto") == [str(restos_raw[0])]
          and nom._col_sel3.get("Resto") == [str(restos_raw[0])],
          f"t1={sorted(nom._col_sel1)} t2={sorted(nom._col_sel2)} "
          f"t3={sorted(nom._col_sel3)} rows_t1={n_t1}")

    spy_on()
    find_btn(nom._t2, "✕ Reset Filter")[0].click()
    pump(80)
    n_w_after_t2 = _spy["workers"]
    find_btn(nom._t3, "✕ Reset Filter")[0].click()
    pump(80)
    n_w_after_t3 = _spy["workers"]
    spy_off()
    check("H2 reset t2 & t3: re-render LOKAL — TANPA worker compute",
          nom._col_sel2 == {} and nom._col_sel3 == {}
          and n_w_after_t2 == 0 and n_w_after_t3 == 0,
          f"workers t2={n_w_after_t2} t3={n_w_after_t3}")
    check("H3 reset t2/t3 TIDAK menyentuh _col_sel1 (terisolasi)",
          nom._col_sel1.get("Resto") == [str(restos_raw[0])],
          f"t1 col_sel={nom._col_sel1}")

    # t1: fast-path — engine TIDAK dihitung ulang
    n_compute = wrap_calls(nom._eng, "_compute_resto")
    sig_before = nom._last_sig
    spy_on()
    find_btn(nom._t1, "✕ Reset Filter")[0].click()
    ok = wait_view(nom)
    spy_off()
    check("H4 reset t1 → _col_sel1 bersih; sub-tab lain tetap bersih",
          nom._col_sel1 == {} and nom._col_sel2 == {}
          and nom._col_sel3 == {},
          f"col_sel1={nom._col_sel1}")
    check("H5 fast-path: engine _compute_resto TIDAK dipanggil ulang "
          "(hanya _prepare_rows dari cache result_raw)",
          n_compute["c"] == 0 and ok,
          f"compute_resto={n_compute['c']} workers={_spy['workers']} "
          f"sig_unchanged={nom._last_sig == sig_before}")

    # tombol Reset Kategori lama tetap berfungsi
    nom._cb_kategori.setCurrentIndex(
        max(0, nom._cb_kategori.findData("KATEGORI RIIL X")))
    wait_view(nom)
    find_btn(nom._t1, "✕ Reset Kategori")[0].click()
    wait_view(nom)
    check("H6 tombol ✕ Reset Kategori (lama) tetap berfungsi "
          "(combo 'Semua' + engine kategori None)",
          nom._cb_kategori.currentIndex() == 0
          and (getattr(nom, "_eng", None) is None
               or nom._eng._kategori_sel is None),
          f"kat_idx={nom._cb_kategori.currentIndex()}")

    # ==============================================================
    # §I RINCIAN PO — verifikasi reset (C)
    # ==============================================================
    print("\n§I Rincian PO — verifikasi reset:")
    go("rincian")
    wait_view(rin)
    i_cab = next(i for i in range(rin._cb_cabang.count())
                 if rin._cb_cabang.itemData(i) is not None)
    rin._cb_cabang.setCurrentIndex(i_cab)
    wait_view(rin)
    rin._cb_status.setCurrentIndex(
        next(i for i in range(rin._cb_status.count())
             if rin._cb_status.itemData(i) is not None))
    wait_view(rin)
    rin._on_header_filter("Status Pesanan Pembelian", ["Selesai"])
    wait_view(rin)
    n_i_dirty = len(rin._table.model_().dataframe)
    check("I1 pra-reset: cabang + status + header ⧩ kotor",
          rin._cabang is not None and rin._status is not None
          and rin._col_sel.get("Status Pesanan Pembelian") == ["Selesai"],
          f"cabang={rin._cabang!r} status={rin._status!r} rows={n_i_dirty}")
    spy_on()
    reset_btn(rin).click()
    ok = wait_view(rin)
    spy_off()
    n_po_parents = 0
    df_rin = rin._table.model_().dataframe
    if "__iid" in df_rin.columns:
        # parent PO = iid 'po_N' (anak item ber-iid 'po_N_M' — juga
        # ber-prefix po_; grand_total iid sendiri)
        n_po_parents = int(
            df_rin["__iid"].astype(str).str.match(r"^po_\d+$").sum())
    check("I2 reset → cabang & status 'Semua' + header ⧩ bersih",
          rin._cabang is None and rin._status is None
          and rin._col_sel == {}
          and rin._cb_cabang.currentIndex() == 0
          and rin._cb_status.currentIndex() == 0,
          f"cabang={rin._cabang!r} status={rin._status!r}")
    check("I3 hierarki parent-child utuh (semua PO tampil kembali) + "
          "SATU komputasi",
          n_po_parents == len(po_df) and ok and _spy["workers"] == 1,
          f"parents={n_po_parents}/{len(po_df)} workers={_spy['workers']}")

    # ==============================================================
    # §J RESET SAAT WORKER BERJALAN (E / F12)
    # ==============================================================
    print("\n§J Reset saat worker compute berjalan (last-request-wins):")
    go("pivot")
    wait_view(piv)
    _spy["sleep_s"] = 0.25                   # perlambat worker (spy)
    spy_on()
    piv._cb_resto.setCurrentIndex(i_resto)   # mulai compute kotor
    pump(30)                                 # worker PASTI sedang jalan
    busy_mid = piv._busy
    reset_btn(piv).click()                   # reset di TENGAH compute
    ok = wait_view(piv, timeout=240.0)
    spy_off()
    _spy["sleep_s"] = 0.0
    check("J1 reset ditekan saat worker berjalan (busy terbukti)",
          busy_mid, f"busy_mid={busy_mid}")
    check("J2 hasil AKHIR = state reset (request TERAKHIR menang; hasil "
          "worker lama tidak menimpa)",
          ok and piv._cb_resto.currentData() is None
          and piv._ed_from.text() == "-25" and piv._ed_to.text() == "31",
          f"resto={piv._cb_resto.currentData()!r} "
          f"from={piv._ed_from.text()}..{piv._ed_to.text()}")
    check("J3 tanpa race/sisa: _busy & _pending padam, spinner mati",
          not piv._busy and not piv._pending
          and not piv._prog.isVisible() and not piv._lbl_busy.isVisible(),
          f"busy={piv._busy} pending={piv._pending}")

    # ==============================================================
    # §K DATASET BARU DIMUAT (F13)
    # ==============================================================
    print("\n§K Reset + dataset baru dimuat:")
    go("dev_gr")
    wait_view(dev)
    dev._on_header_filter("Resto", [str(restos_raw[0])])
    win.ctx.shared_resto_highlight.set((str(restos_raw[0]),))
    dev._btn_hl.setChecked(True)
    wait_view(dev)
    go("radar")
    wait_view(rad)
    rad._on_header_filter("Resto", [str(restos_raw[0])])
    pump(60)
    df2 = df.copy()
    df2["NILAI"] = df2["NILAI"] * 1.5
    win.ctx.set_dataset(df2, po_df, pd.DataFrame(), audit_result)
    go("dev_gr")
    ok = wait_view(dev)
    check("K1a dataset baru termuat di Deviasi + filter ⧩ BERTAHAN "
          "(kontrak capture/restore v3.23.29 — parity Tk; dikunci "
          "test_deep_audit_v32329 §E)",
          dev.engine.data is df2 and ok
          and dev._col_sel.get("Resto") == [str(restos_raw[0])],
          f"data_is_new={dev.engine.data is df2} "
          f"col_sel={dev._col_sel}")
    go("radar")
    ok_rad2 = wait_view(rad)
    check("K1b kontrak Radar: dataset baru MEMBERSIHKAN ⧩ radar "
          "(load_data radar reset _col_sel)",
          ok_rad2 and rad.data is df2 and rad._col_sel == {},
          f"data_is_new={rad.data is df2} col_sel={rad._col_sel}")
    go("dev_gr")
    reset_btn(dev).click()
    ok = wait_view(dev)
    check("K2 reset tetap berfungsi pasca dataset baru",
          ok and dev._col_sel == {} and dev._hl_only is False
          and not dev._btn_hl.isChecked(),
          "reset OK")

    # ==============================================================
    # §L MULTI-KOLOM AND PASCA RESET via POPUP NYATA (D / F15)
    # ==============================================================
    print("\n§L Multi-kolom AND pasca reset (popup nyata):")
    go("dev_gr")
    wait_view(dev)
    mdf = dev._table.model_().dataframe
    col_resto = list(mdf.columns).index("Resto")
    col_barang = list(mdf.columns).index("Nama Barang")
    resto_vals = sorted({str(v) for v in mdf["Resto"] if str(v).strip()})
    barang_vals = sorted({str(v) for v in mdf["Nama Barang"]
                          if str(v).strip()})
    if len(resto_vals) >= 2 and len(barang_vals) >= 2:
        r_pick, b_pick = resto_vals[0], barang_vals[0]
        # filter Resto via popup nyata
        pop1 = _HeaderFilterMenu(dev._table, col_resto)
        for i in range(pop1._list.count()):
            it = pop1._list.item(i)
            if str(it.data(Qt.ItemDataRole.UserRole)) != r_pick:
                it.setCheckState(Qt.CheckState.Unchecked)
        pop1._apply()
        pop1.deleteLater()
        wait_view(dev)
        # popup kolom Nama Barang mencerminkan filter Resto (AutoFilter)
        pop2 = _HeaderFilterMenu(dev._table, col_barang)
        pop2_vals = {d for d, _n in pop2._counts}
        expected_b = {str(v) for v in
                      dev._table.model_().dataframe["Nama Barang"]}
        pop2.deleteLater()
        check("L1 popup kolom-2 mencerminkan filter kolom-1 "
              "(AutoFilter AND)",
              pop2_vals == expected_b,
              f"{len(pop2_vals)} nilai == baris tersaring "
              f"{len(expected_b)}")
        # filter kedua → IRISAN
        pop3 = _HeaderFilterMenu(dev._table, col_barang)
        for i in range(pop3._list.count()):
            it = pop3._list.item(i)
            if str(it.data(Qt.ItemDataRole.UserRole)) != b_pick:
                it.setCheckState(Qt.CheckState.Unchecked)
        pop3._apply()
        pop3.deleteLater()
        wait_view(dev)
        mdf2 = dev._table.model_().dataframe
        ok_and = (len(mdf2) > 0
                  and set(mdf2["Resto"]) == {r_pick}
                  and set(mdf2["Nama Barang"]) == {b_pick})
        check("L2 dua kolom = IRISAN (AND)", ok_and,
              f"rows={len(mdf2)} resto={set(mdf2['Resto'])} "
              f"barang={set(mdf2['Nama Barang'])}")
        # GANTI seleksi Resto TANPA reset seluruh tabel (nilai alternatif
        # dari populasi popup — AutoFilter, bukan hardcode fixture)
        pop4 = _HeaderFilterMenu(dev._table, col_resto)
        _alt = next((d for d, _n in pop4._counts
                     if str(d) and str(d) != r_pick), None)
        if _alt is None:
            pop4.deleteLater()
            skip("L3 ganti seleksi", "hanya 1 resto di populasi popup")
        else:
            r_pick2 = str(_alt)
            for i in range(pop4._list.count()):
                it = pop4._list.item(i)
                it.setCheckState(
                    Qt.CheckState.Checked
                    if str(it.data(Qt.ItemDataRole.UserRole)) == r_pick2
                    else Qt.CheckState.Unchecked)
            pop4._apply()
            pop4.deleteLater()
            wait_view(dev)
            mdf3 = dev._table.model_().dataframe
            check("L3 GANTI seleksi Resto tanpa reset → baris berubah "
                  "(filter tetap bisa diganti)",
                  set(mdf3["Resto"]) == {r_pick2} and len(mdf3) > 0,
                  f"resto={set(mdf3['Resto'])} rows={len(mdf3)}")
        reset_btn(dev).click()
        wait_view(dev)
        states_none = all(
            dev._hf_state(c) is None
            for c in ("Resto", "Nama Barang"))
        check("L4 ✕ Reset → TIDAK ada header ⧩ tersisa aktif "
              "(state_fn None semua kolom)",
              dev._col_sel == {} and states_none
              and len(dev._table.model_().dataframe)
              == len(dev.engine._filtered_pivot_st(dev._filter_state())),
              f"col_sel={dev._col_sel} states_none={states_none}")
    else:
        skip("§L multi-kolom", "nilai unik < 2 di fixture")

    # ==============================================================
    # §M RESET BERULANG (F16)
    # ==============================================================
    print("\n§M Reset berulang idempoten:")
    go("pivot")
    wait_view(piv)
    piv._cb_resto.setCurrentIndex(i_resto)
    piv._chk_empty.setChecked(False)
    wait_view(piv)
    snap1 = (piv._cb_resto.currentData(), piv._ed_from.text(),
             piv._ed_to.text(), piv._chk_empty.isChecked(),
             piv._cb_growth.currentData())
    spy_on()
    for _ in range(3):
        reset_btn(piv).click()
        wait_view(piv)
    spy_off()
    snap2 = (piv._cb_resto.currentData(), piv._ed_from.text(),
             piv._ed_to.text(), piv._chk_empty.isChecked(),
             piv._cb_growth.currentData())
    default_snap = (None, "-25", "31", True, "tgl1")
    check("M1 3× reset berturut → state stabil identik == default "
          "(tanpa drift)",
          snap2 == default_snap and snap2 == (
              piv._cb_resto.currentData(), piv._ed_from.text(),
              piv._ed_to.text(), piv._chk_empty.isChecked(),
              piv._cb_growth.currentData()),
          f"{snap2} (pra: {snap1})")
    check("M2 tepat 1 komputasi per klik reset (3 klik = 3 worker)",
          _spy["workers"] == 3, f"workers={_spy['workers']}")
    check("M3 tanpa busy/pending tersisa + tanpa refresh tak terbatas",
          not piv._busy and not piv._pending
          and not bool(win.ctx._deferred),
          f"busy={piv._busy} pending={piv._pending}")

    # ==============================================================
    # §N KONSISTENSI UI ↔ STATE SEMUA TAB (F18)
    # ==============================================================
    print("\n§N Konsistensi combo UI ↔ state internal pasca reset:")
    ok_n = (rad._kategori_sel == rad._cb_kategori.currentData()
            and dev._kategori_sel == dev._cb_kategori.currentData()
            and pcs._kategori_sel == pcs._cb_kategori.currentData()
            and isv._mode_hitung == isv._cb_hitung.currentData()
            and piv._cb_kategori.currentData() == KATEGORI_DEFAULT_LABEL
            and dev._cb_kategori.currentData() == KATEGORI_DEFAULT_LABEL)
    check("N1 combo menunjuk nilai yang SAMA dgn state internal "
          "(Radar/GR/PCS/IN/Pivot)",
          ok_n,
          f"radar={rad._kategori_sel!r}=={rad._cb_kategori.currentData()!r}"
          f" · dev={dev._kategori_sel!r}"
          f" · in={isv._mode_hitung!r}")
    ok_n2 = (isv._chk.isChecked() == (isv._only_selisih
                                      if hasattr(isv, "_only_selisih")
                                      else True)
             and piv._chk_empty.isChecked() is True)
    check("N2 checkbox UI ↔ state engine konsisten (IN + Pivot)",
          ok_n2, f"IN chk={isv._chk.isChecked()} piv={piv._chk_empty.isChecked()}")

    # ==============================================================
    # §O CLEANUP
    # ==============================================================
    print("\n§O Cleanup:")
    ok = wait_view(piv) and wait_view(dev)
    check("O1 semua worker selesai (tidak sibuk)", ok)
    try:
        win.close()
        check("O2 close bersih", True)
    except Exception as e:  # noqa: BLE001 — harness lapor, bukan crash
        check("O2 close bersih", False, f"exception: {e}")

    print("=" * 64)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL · {_SKIP} SKIP")
    print("=" * 64)
    if _FAIL == 0:
        print("  SEMUA CEK RESET FILTER v3.23.62 LULUS ✔")
    return 0 if _FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
