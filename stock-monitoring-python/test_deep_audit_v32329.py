"""test_deep_audit_v32329.py — REGRESI v3.23.29 (DEEP AUDIT FIX 2-c).

Gate permanen tiga perbaikan deep audit v3.23.29 (plus validasi
parity-Tk yang ditemukan saat melengkapi audit):

§A  Setup — QApplication offscreen; unit model murni tanpa MainWindow.
§B  FIX 2-c#1 (HIGH) models.py — mapping separator dibangun ulang DI
    DALAM reset SEBELUM endResetModel: rowCount() yang dibaca SAAT
    sinyal modelReset terbit (inilah momen view re-layout/paint)
    HARUS sudah mencerminkan mapping BARU. Kode lama membangun mapping
    SETELAH endResetModel → view membaca mapping basi SATU RENDER
    (rowCount tua) di setiap perubahan jumlah baris (filter/tanggal-H/
    refresh): baris baru tak terjangkau / baris hantu saat menyusut.
    §B juga: posisi separator + roundtrip source_row/display_row +
    pola set_dataframe utuh (is_separator baris kosong).
§C  FIX 2-c#7 models.py — kontrak formatter BARU: return None =
    format DEFAULT model (None/NaN → '', float → fmt_id Indonesia,
    int → fmt_id); string non-None dihormati apa adanya; EXCEPTION
    formatter → jalur default (bukan str(value) mentah). Kode lama:
    str(None)='None' dan numerik non-CEK di-str() mentah tanpa fmt_id.
§D  Setup MainWindow — dataset synth 12 resto × 20 barang (pola
    test_filter_column_deep: R-GAMMA = resto GR; KATEGORI '007' =
    None; AKTIF/NON PADDED = None) + render awal GR+PCS settle.
§E  FIX 2-c#5 deviasi_view — filter user BERTAHAN lintas re-run
    pipeline: pasang ⧩ Resto (GR) + KATEGORI (nilai riil combo) +
    CEK multi → re-run set_dataset(df sama) → state filter UTUH
    (col_sel · kategori · cek) dan jumlah baris tabel IDENTIK
    pra/pasca (kode lama: reset keras memusnahkan semua filter di
    tiap data_ready).
§F  FIX 2-c#5 lanjutan VALIDASI parity Tk (restore tak memasang
    filter 0-baris senyap): kategori yang HILANG di data baru →
    TIDAK dipasang (combo default + _kategori_sel konsisten + tabel
    TIDAK kosong) — kode tanpa validasi: exact-match engine → tabel
    kosong padahal combo tampil default; kolom hilang dari snapshot
    col_sel → DIBUANG senyap; label CEK asing → dibuang, valid
    dipertahankan; tri-state seleksi kosong [] → dipulihkan (0 baris
    disengaja — parity v3.9.68).
§G  FIX 2-c#7 deviasi_view — _cek_formatter: kolom NON-CEK return
    None (→ format default model); integrasi: sel None/NaN di kolom
    non-CEK tabel deviasi tampil '' (bukan 'None') dan float pecahan
    terformat fmt_id (koma Indonesia) — kode lama bocor 'None'/'nan'
    & float mentah.
§H  ✕ Reset Filter TETAP bersih — persistence tidak merusak jalur
    reset: _col_sel {} · ★ lepas · tabel kembali penuh.
§I  Sanity sort pasca perbaikan — sort kolom → rowCount stabil +
    can_restore True + apply_default_order pulihkan urutan.

Pemakaian:
    QT_QPA_PLATFORM=offscreen python test_deep_audit_v32329.py
    # exit 0 = PASS
"""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import sys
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
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication(sys.argv[:1])

    print("=" * 64)
    print("  TEST DEEP AUDIT FIX v3.23.29 (2-c#1 · #5 · #7)")
    print("=" * 64)

    # ==============================================================
    # §A SETUP — model murni (tanpa MainWindow)
    # ==============================================================
    print("\n§A Setup model murni:")
    from src.ui_qt.models import StockDataFrameModel
    from src.ui_qt.shared import fmt_id

    # df A: 4 baris · 2 grup kontigu (AA,AA,BB,BB) → 1 separator
    df_a = pd.DataFrame({
        "G": ["AA", "AA", "BB", "BB"],
        "V": [1, 2, 3, 4],
    })
    m = StockDataFrameModel(df_a)
    m.set_group_separators("G")
    check("§A model A: 4 baris + 1 separator = rowCount 5",
          m.rowCount() == 5, f"rowCount={m.rowCount()}")
    check("§A separator display row 2 (grup AA→BB)",
          m.is_separator(2) and not m.is_separator(0)
          and not m.is_separator(1) and not m.is_separator(3)
          and not m.is_separator(4))
    check("§A roundtrip source_row: disp 3 → src 2",
          m.source_row(3) == 2 and m.source_row(2) == -1)

    # ==============================================================
    # §B FIX 2-c#1 — mapping separator dibangun DI DALAM reset
    # ==============================================================
    print("\n§B Separator mapping di dalam reset ( rowCount @ modelReset ):")
    # df B: 10 baris · 5 grup (G0..G4 × 2) → 4 separator → 14 display
    df_b = pd.DataFrame({
        "G": [f"G{i}" for i in range(5) for _ in range(2)],
        "V": list(range(10)),
    })
    captured: list[int] = []

    def _on_reset() -> None:
        # momen view membaca model ulang (layout/paint) — HARUS mapping BARU
        captured.append(m.rowCount())

    m.modelReset.connect(_on_reset)
    m.set_dataframe(df_b)
    ok_sig = (len(captured) == 1 and captured[0] == 14)
    check("§B rowCount SAAT modelReset = 14 (mapping baru, bukan basi 5)",
          ok_sig, f"captured={captured} (kode lama: [5])")
    check("§B rowCount pasca set_dataframe = 14", m.rowCount() == 14,
          f"rowCount={m.rowCount()}")
    seps = [r for r in range(14) if m.is_separator(r)]
    check("§B posisi separator benar [2, 5, 8, 11]",
          seps == [2, 5, 8, 11], f"seps={seps}")
    ok_rt = all(m.source_row(r) == -1 for r in seps) and \
        m.source_row(0) == 0 and m.source_row(3) == 2 and \
        m.source_row(13) == 9
    check("§B roundtrip source_row utuh pasca reset", ok_rt)
    # penyusutan: 14 → 5 kembali (baris hantu tak boleh tersisa)
    captured.clear()
    m.set_dataframe(df_a)
    check("§B penyusutan 14→5: rowCount @ modelReset = 5",
          len(captured) == 1 and captured[0] == 5, f"captured={captured}")
    check("§B penyusutan: rowCount akhir = 5", m.rowCount() == 5,
          f"rowCount={m.rowCount()}")
    m.modelReset.disconnect(_on_reset)

    # ==============================================================
    # §C FIX 2-c#7 — kontrak formatter: None = format DEFAULT
    # ==============================================================
    print("\n§C Kontrak formatter (None = default, bukan str mentah):")
    df_c = pd.DataFrame({
        "CEK": [None, "ANOMALI"],
        "NUM": [1.5, 1500.0],
        "INT": [2, None],
        "TXT": ["x", "y"],
    })
    mc = StockDataFrameModel(df_c)

    def _fmt(value, colname):
        if colname == "CEK":
            return "CUSTOM"
        return None          # kontrak BARU: None = format default model

    mc.set_value_formatter(_fmt)
    c_cek = list(df_c.columns).index("CEK")
    c_num = list(df_c.columns).index("NUM")
    c_int = list(df_c.columns).index("INT")
    c_txt = list(df_c.columns).index("TXT")
    mc._texts = {}   # bersihkan memo antar cek
    check("§C kolom target: 'CUSTOM' dihormati",
          mc._cell_text(0, c_cek) == "CUSTOM" and
          mc._cell_text(1, c_cek) == "CUSTOM",
          f"'{mc._cell_text(0, c_cek)}'/'{mc._cell_text(1, c_cek)}'")
    mc._texts = {}
    check("§C float pecahan non-target → fmt_id '1,50' (lama: '1.5')",
          mc._cell_text(0, c_num) == "1,50" == fmt_id(1.5, 2),
          f"'{mc._cell_text(0, c_num)}'")
    mc._texts = {}
    check("§C float bulat non-target → fmt_id '1.500' (lama: '1500.0')",
          mc._cell_text(1, c_num) == "1.500" == fmt_id(1500.0, 0),
          f"'{mc._cell_text(1, c_num)}'")
    mc._texts = {}
    check("§C int → fmt_id '2'", mc._cell_text(0, c_int) == "2",
          f"'{mc._cell_text(0, c_int)}'")
    mc._texts = {}
    check("§C None non-target → '' (lama: 'None')",
          mc._cell_text(1, c_int) == "",
          f"repr={mc._cell_text(1, c_int)!r}")
    mc._texts = {}
    check("§C string non-target tetap utuh 'x'",
          mc._cell_text(0, c_txt) == "x")
    # exception formatter → jalur default
    def _boom(value, colname):
        raise RuntimeError("boom")

    mc.set_value_formatter(_boom)
    mc._texts = {}
    check("§C exception formatter → default: None → ''",
          mc._cell_text(1, c_int) == "",
          f"repr={mc._cell_text(1, c_int)!r}")
    mc._texts = {}
    check("§C exception formatter → default: 1.5 → '1,50'",
          mc._cell_text(0, c_num) == "1,50",
          f"'{mc._cell_text(0, c_num)}'")
    # string kosong eksplisit (bukan None) dihormati
    mc.set_value_formatter(lambda v, c: "" if c == "TXT" else None)
    mc._texts = {}
    check("§C '' eksplisit dihormati (bukan fallback default)",
          mc._cell_text(0, c_txt) == "" and mc._cell_text(1, c_txt) == "")
    mc.set_value_formatter(None)
    mc._texts = {}
    check("§C formatter None (tanpa formatter): 1.5 → '1,50'",
          mc._cell_text(0, c_num) == "1,50")

    # ==============================================================
    # §D SETUP MainWindow — dataset synth + render awal
    # ==============================================================
    print("\n§D Setup MainWindow + dataset:")
    from benchmarks import synth_data as sd
    from src.ui_qt.app import MainWindow

    df, n_pairs = sd.make_big_append1(12, 20)
    restos = sorted(df["NAMA RESTO"].unique())
    df.loc[df["NAMA RESTO"] == restos[0], "NAMA RESTO"] = "R-ALPHA"
    df.loc[df["NAMA RESTO"] == restos[1], "NAMA RESTO"] = "R-BETA"
    df.loc[df["NAMA RESTO"] == restos[2], "NAMA RESTO"] = "R-GAMMA"
    df.loc[df["NAMA RESTO"] == restos[3], "NAMA RESTO"] = "R-DELTA"
    df.loc[df["NAMA RESTO"] == restos[6], "NAMA RESTO"] = "007"
    df.loc[df["NAMA RESTO"] == "R-ALPHA", "SATUAN"] = "PCS"
    df.loc[df["NAMA RESTO"] == "R-BETA", "SATUAN"] = "BOTOL"
    df.loc[df["NAMA RESTO"] == "R-GAMMA", "SATUAN"] = "GR "   # GR tab
    df.loc[df["NAMA RESTO"] == "R-DELTA", "SATUAN"] = "pcs"
    df.loc[df["NAMA RESTO"] == "007", "KATEGORI"] = None       # sel None §G
    check("§D dataset siap", len(df) > 0 and n_pairs > 0,
          f"{len(df)} baris · {n_pairs} pasangan")

    win = MainWindow()
    win.show()
    win.resize(1366, 800)

    def pump(ms: int = 15) -> None:
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def wait_settled(dev, timeout: float = 120.0) -> bool:
        t0 = time.perf_counter()
        while (dev._busy or getattr(dev, "_pending", False)
               or bool(getattr(win.ctx, "_deferred", None))):
            pump(15)
            if time.perf_counter() - t0 > timeout:
                return False
        pump(30)
        return not dev._busy and not getattr(dev, "_pending", False)

    win.ctx.set_dataset(df, pd.DataFrame(), pd.DataFrame(), None)
    dev = win._views["dev_gr"]
    pcs = win._views["dev_pcs"]
    # v3.23.38 — LAZY TABS: buka tab SATU-SATU — data termuat SAAT
    # TAB DIBUKA (dulu eager: settle pasca set_dataset cukup; kini
    # vacuous → §D "tab GR ber-baris" 0 baris + §E/§F turunannya).
    win._go_tab("dev_gr")
    ok_gr = wait_settled(dev)
    win._go_tab("dev_pcs")
    ok_pcs = wait_settled(pcs)
    win._go_tab("dev_gr")   # §E+ beroperasi di tab GR
    ok0 = ok_gr and ok_pcs
    check("§D render awal GR+PCS selesai", ok0,
          f"GR={len(dev._table.model_().dataframe)} baris")
    if not ok0:
        _finish(win)
        return 1

    def _resettle_both() -> bool:
        # v3.23.38 — LAZY TABS: pasca set_dataset, auto-switch app kembali
        # ke pivot (parity Tk) → dev/pcs tersembunyi → tanpa go_tab views
        # tak pernah memuat dataset baru (pending) — tabel basi & combo
        # kategori tak direpopulasi (§F stale). Buka ulang kedua tab dev
        # + tunggu settle, lalu kembali ke GR.
        win._go_tab("dev_gr")
        ok_a = wait_settled(dev)
        win._go_tab("dev_pcs")
        ok_b = wait_settled(pcs)
        win._go_tab("dev_gr")
        return ok_a and ok_b

    from src.pipeline.helpers import (
        KATEGORI_BLANK_LABEL,
        KATEGORI_DEFAULT_LABEL,
    )
    from src.ui_qt.views.deviasi_view import CEK_FILTER_LABELS

    total_gr = len(dev._table.model_().dataframe)
    check("§D tab GR ber-baris", total_gr > 0, f"{total_gr} baris")

    # ==============================================================
    # §E FIX 2-c#5 — filter bertahan lintas re-run pipeline
    # ==============================================================
    print("\n§E Filter user bertahan lintas re-run pipeline:")
    # (1) ⧩ Resto = [R-GAMMA] via jalur slot header funnel nyata
    dev._on_header_filter("Resto", ["R-GAMMA"])
    wait_settled(dev)   # v3.23.38: worker filter async — pump(30) kadung (180/180)
    len_resto = len(dev._table.model_().dataframe)
    check("§E ⧩ Resto=[R-GAMMA] memfilter baris",
          0 < len_resto < total_gr,
          f"{len_resto}/{total_gr}")
    # (2) KATEGORI riil dari combo (jalur combo nyata)
    kat_vals = [dev._cb_kategori.itemData(i)
                for i in range(dev._cb_kategori.count())]
    kat_real = [k for k in kat_vals
                if k not in (None, KATEGORI_DEFAULT_LABEL,
                             KATEGORI_BLANK_LABEL)]
    if kat_real:
        k_target = kat_real[0]
        i_k = dev._cb_kategori.findData(k_target)
        dev._cb_kategori.setCurrentIndex(i_k)   # → _on_kategori nyata
        wait_settled(dev)   # v3.23.38: worker kategori async — tunggu settle sebelum cek len_filtered
        check("§E KATEGORI terpasang via combo",
              dev._kategori_sel == k_target,
              f"sel={dev._kategori_sel!r}")
    else:
        skip("§E KATEGORI terpasang via combo",
             "dataset synth tanpa kategori riil")
        k_target = None
    # (3) CEK multi-pilih — label riil dari KOLOM CEK tabel (bukan
    #     label statis yang mungkin 0 baris): 2 label display berbeda
    _mdf = dev._table.model_().dataframe
    _labs = sorted({dev.engine._cek_display_text(v)
                    for v in _mdf["CEK"]}) if "CEK" in _mdf.columns \
        else []
    if len(_labs) >= 2:
        cek_pick = set(_labs[:2])
    else:
        cek_pick = {CEK_FILTER_LABELS[0], CEK_FILTER_LABELS[1]}
    dev._on_cek_filter(set(cek_pick))
    wait_settled(dev)   # v3.23.38: worker cek async — len_filtered jadi deterministik
    check("§E CEK multi terpasang", dev._cek_sel == cek_pick,
          f"sel={sorted(dev._cek_sel) if dev._cek_sel else None}")
    len_filtered = len(dev._table.model_().dataframe)
    check("§E kombinasi filter masih menyisakan baris",
          len_filtered > 0, f"{len_filtered} baris")

    # (4) RE-RUN pipeline — data_ready → load_data (kode lama reset keras)
    win.ctx.set_dataset(df, pd.DataFrame(), pd.DataFrame(), None)
    ok_rerun = _resettle_both()
    check("§E re-run pipeline selesai", ok_rerun)
    check("§E ⧩ col_sel Resto BERTAHAN pasca re-run",
          dev._col_sel.get("Resto") == ["R-GAMMA"],
          f"col_sel={dev._col_sel}")
    if k_target is not None:
        check("§E kategori BERTAHAN pasca re-run",
              dev._kategori_sel == k_target,
              f"sel={dev._kategori_sel!r} · combo="
              f"{dev._cb_kategori.currentData()!r}")
    check("§E CEK BERTAHAN pasca re-run",
          dev._cek_sel == cek_pick,
          f"sel={sorted(dev._cek_sel) if dev._cek_sel else None}")
    len_after = len(dev._table.model_().dataframe)
    check("§E jumlah baris IDENTIK pra/pasca re-run",
          len_after == len_filtered,
          f"pra={len_filtered} · pasca={len_after}")

    # ==============================================================
    # §F FIX 2-c#5 lanjutan — VALIDASI parity Tk (bukan 0-baris senyap)
    # ==============================================================
    print("\n§F Validasi restore terhadap domain data baru:")
    # (1) unit: kategori asing TIDAK dipasang
    _sel_default = dev._kategori_sel
    dev.restore_filter_state({"kategori": "ZZZ-TIDAK-ADA"})
    check("§F kategori asing diabaikan (default tetap)",
          dev._kategori_sel == _sel_default
          and dev._kategori_sel != "ZZZ-TIDAK-ADA",
          f"sel={dev._kategori_sel!r}")
    # (2) unit: kolom hilang dibuang dari col_sel
    dev.restore_filter_state({"col_sel": {"KolomHantu": ["x"],
                                          "Resto": ["R-GAMMA"]}})
    check("§F kolom hilang dibuang, kolom valid dipertahankan",
          "KolomHantu" not in dev._col_sel
          and dev._col_sel.get("Resto") == ["R-GAMMA"],
          f"col_sel={dev._col_sel}")
    # (3) unit: label CEK asing dibuang, valid dipertahankan
    dev.restore_filter_state({"cek": ["BOGUS-CEK", CEK_FILTER_LABELS[0]]})
    check("§F CEK asing dibuang, valid dipertahankan",
          dev._cek_sel == {CEK_FILTER_LABELS[0]},
          f"sel={sorted(dev._cek_sel) if dev._cek_sel else None}")
    # (4) unit: tri-state [] dipulihkan (0 baris disengaja)
    dev.restore_filter_state({"col_sel": {"Resto": []}})
    check("§F tri-state [] dipulihkan (bukan dibuang)",
          dev._col_sel.get("Resto") == [], f"col_sel={dev._col_sel}")
    dev._reset_filter()
    pump(30)
    # (5) integrasi: kategori aktif → data baru tanpa kategori itu
    if k_target is not None:
        len_k = len(dev._table.model_().dataframe)
        df2 = df.copy()
        df2["KATEGORI"] = "KATEGORI-BARU-XYZ"     # k_target lenyap
        win.ctx.set_dataset(df2, pd.DataFrame(), pd.DataFrame(), None)
        ok_sw = _resettle_both()
        check("§F swap dataset (kategori lenyap) selesai", ok_sw)
        len_sw = len(dev._table.model_().dataframe)
        check("§F kategori stale TIDAK dipasang: default konsisten",
              dev._kategori_sel != k_target
              and dev._kategori_sel == dev._cb_kategori.currentData(),
              f"sel={dev._kategori_sel!r} · combo="
              f"{dev._cb_kategori.currentData()!r}")
        check("§F tabel TIDAK kosong senyap pasca swap",
              len_sw > 0, f"{len_sw} baris (pra={len_k})")
        # pulihkan dataset asli untuk seksi berikut
        win.ctx.set_dataset(df, pd.DataFrame(), pd.DataFrame(), None)
        ok_back = _resettle_both()
        check("§F pulih dataset asli", ok_back)
    else:
        skip("§F integrasi kategori stale", "tanpa kategori riil")

    # ==============================================================
    # §G FIX 2-c#7 deviasi — _cek_formatter + integrasi sel None
    # ==============================================================
    print("\n§G _cek_formatter None non-CEK + sel None → ''):")
    fmt_dev = dev._cek_formatter()
    check("§G fmt(None, kolom non-CEK) is None",
          fmt_dev(None, "SO_H") is None)
    check("§G fmt(value, 'CEK') = _cek_display_text",
          fmt_dev("ANOMALI", "CEK") == dev.engine._cek_display_text("ANOMALI"),
          f"{fmt_dev('ANOMALI', 'CEK')!r}")
    # integrasi KONTRAK PRODUKSI: model segar + formatter deviasi NYATA
    # (persis kombinasi yang terpasang di tab GR/PCS) — sel None di
    # kolom non-CEK tampil '' (kode lama: str(None)='None') dan float
    # pecahan terformat fmt_id (kode lama: str(1.5)='1.5')
    df_g = pd.DataFrame({"KATEGORI": [None, "DEVIASI"],
                         "SO_H": [1.5, None],
                         "CEK": ["ANOMALI", ""]})
    m_g = StockDataFrameModel(df_g)
    m_g.set_value_formatter(dev._cek_formatter())
    g_kat = list(df_g.columns).index("KATEGORI")
    g_soh = list(df_g.columns).index("SO_H")
    g_cek = list(df_g.columns).index("CEK")
    check("§G sel None kolom non-CEK tampil '' (bukan 'None')",
          m_g._cell_text(0, g_kat) == "",
          f"repr={m_g._cell_text(0, g_kat)!r}")
    check("§G float pecahan terformat fmt_id '1,50' (bukan '1.5')",
          m_g._cell_text(0, g_soh) == "1,50",
          f"'{m_g._cell_text(0, g_soh)}'")
    check("§G kolom CEK tetap lewat _cek_display_text",
          m_g._cell_text(0, g_cek)
          == dev.engine._cek_display_text("ANOMALI"),
          f"'{m_g._cell_text(0, g_cek)}'")
    # sel None/NaN pada tabel produksi (bila ada) — tambahan bukti
    found_none = None
    for view in (dev, pcs):
        model = view._table.model_()
        mdf = model.dataframe
        for col_i, col in enumerate(mdf.columns):
            if str(col) == "CEK":
                continue
            for r in range(min(len(mdf), 400)):
                v = mdf.iat[r, col_i]
                if v is None or (isinstance(v, float) and pd.isna(v)):
                    found_none = (model, r, col_i)
                    break
            if found_none:
                break
        if found_none:
            break
    if found_none is not None:
        model, r, col_i = found_none
        txt = model._cell_text(r, col_i)
        check("§G sel None tabel produksi tampil '' (bukan 'None')",
              txt == "", f"txt={txt!r}")
    else:
        skip("§G sel None tabel produksi",
             "pivot tanpa sel None di kolom non-CEK")

    # ==============================================================
    # §H ✕ Reset Filter tetap bersih
    # ==============================================================
    print("\n§H Reset Filter tetap bersih:")
    dev._on_header_filter("Resto", ["R-GAMMA"])
    dev._on_cek_filter(set(cek_pick))
    wait_settled(dev)
    dev._reset_filter()
    wait_settled(dev)
    len_reset = len(dev._table.model_().dataframe)
    check("§H reset: _col_sel kosong + ★ lepas",
          dev._col_sel == {} and dev._hl_only is False)
    check("§H reset: tabel kembali penuh",
          len_reset == total_gr, f"{len_reset}/{total_gr}")

    # ==============================================================
    # §I Sanity sort pasca perbaikan reset
    # ==============================================================
    print("\n§I Sanity sort:")
    m2 = StockDataFrameModel(df_b.copy())
    m2.set_group_separators("G")
    rc_before = m2.rowCount()
    m2.sort(list(df_b.columns).index("V"))
    check("§I sort: rowCount stabil (14)",
          m2.rowCount() == rc_before == 14,
          f"before={rc_before} · after={m2.rowCount()}")
    check("§I sort: can_restore True", m2.can_restore_order())
    m2.apply_default_order()
    check("§I apply_default_order: urutan & rowCount pulih",
          m2.rowCount() == 14 and not m2.can_restore_order())

    # v3.23.38 — drain SELURUH worker sebelum close: closeEvent membuka
    # dialog MODAL bila ada worker hidup — di platform offscreen tanpa
    # user, nested loop modal = deadlock (hang tanpa HASIL). §H baru
    # saja memicu worker reset_filter; tunggu semua QThread selesai.
    from PySide6.QtCore import QThread as _QThread

    def _run_ok(qt) -> bool:
        try:
            return qt.isRunning()
        except RuntimeError:
            return False    # wrapper C++ sudah lenyap

    _t0d = time.perf_counter()
    while (time.perf_counter() - _t0d) < 60.0:
        _alive = [qt for qt in win.findChildren(_QThread) if _run_ok(qt)]
        if not _alive and not bool(getattr(win.ctx, "_deferred", None)):
            break
        pump(30)

    _finish(win)
    return 0


def _finish(win) -> None:
    try:
        win.close()
    except Exception:
        pass
    print("\n" + "=" * 64)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL · {_SKIP} SKIP")
    print("=" * 64)
    if _FAIL:
        print("  GAGAL — regresi v3.23.29 terdeteksi!")
    else:
        print("  LULUS — semua fix v3.23.29 utuh.")


if __name__ == "__main__":
    sys.exit(main())
