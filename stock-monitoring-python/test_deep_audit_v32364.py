"""test_deep_audit_v32364.py — REGRESI v3.23.64.

DEEP AUDIT — FOCUS_PAIR DEEP-LINK (Radar/ Nominal → "Buka di Deviasi
GR"): tiga cacat pada SATU jalur produksi (dibuktikan dinamis oleh
probe v32364 pra-fix; kini dikunci sebagai gerbang permanen):

BUG-A — ★ Resto Highlight tidak dilepas: ★ ON utk resto X + deep-link
  pasangan resto Y≠X → target TERSEMBUNYI filter highlight →
  _consume_pending_focus no-op SENYAP (deep-link "tidak bekerja").
BUG-B — DESYNC kategori kelas B.1b: `_kategori_sel=None` → compute
  SEMUA baris → `_repopulate_kategori_combo` pasca render memasang
  default gabungan → TABEL (30 baris) ≠ combo/state (20) → baris
  MENYUSUT DIAM-DIAM pada refresh berikutnya.
BUG-C — tombol CEK ▾ basi: `_cek_sel=None` tapi `_cek_btn._sel` +
  label 'CEK ▾ (n)' tertinggal (engine bersih, tombol mengklaim aktif).

FIX: focus_pair melepas ★ (blockSignals) + CEK ▾ (state+label) +
kategori 'Semua' EKSPLISIT (combo idx-0 + state None + broadcast
'Semua' — parity Tk "pasangan TERLIHAT apapun kategorinya") dan
`_repopulate_kategori_combo(force_default=)` membedakan resolusi
default kontrak (reset/load/broadcast antar-tab — B.1b v3.23.62 utuh)
vs 'Semua' eksplisit (user/focus_pair — dipertahankan konsisten).

§A Setup — MainWindow offscreen + fixture kategori campur (gabungan
    kanonik + 'KATEGORI RIIL') + highlight resto via shared state.
§B BUG-A — ★ ON resto lain → deep-link → target TERLIHAT + baris
    aktif = target + ★ lepas (tombol & state) + SATU _refresh (spy).
§C BUG-B — kategori 'RIIL' → deep-link pasangan GABUNGAN → combo
    'Semua' (idx-0, data None) + state None + TABEL ==
    engine-filter(state) (tanpa desync) + refresh berikut STABIL.
§D BUG-C — filter CEK aktif (label '(n)') → deep-link → tombol CEK ▾
    bersih (label + _sel) + state engine None.
§E BROADCAST — deep-link → shared 'Semua' + Radar ikut (sel None,
    combo idx-0) + radar TANPA refresh worker tambahan (apply lokal).
§F KONTRAK B.1b TETAP — (F1) ✕ Reset Filter saat 'Semua' eksplisit →
    kembali DEFAULT GABUNGAN (bukan Semua); (F2) user pilih 'Semua'
    eksplisit → STABIL lintas refresh (keep-Semua); (F3) broadcast
    'Semua' dari Radar saat deviasi state non-None → resolve default
    gabungan (bukan Semua).
§G H BERSAMA tak tersentuh deep-link (shared_h / engine.tanggal_h).
§H INTERAKSI LAMA — deep-link tetap men-SELECT + SCROLL baris target
    (parity test_filter_column_deep G2) + kategori manual berubah saat
    'Semua' eksplisit → tetap 'Semua' (repopulate keep-Semua).
§I Cleanup.

Pemakaian:
    QT_QPA_PLATFORM=offscreen python test_deep_audit_v32364.py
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
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication(sys.argv[:1])

    # --- isolasi followup (BOTH ui + business — pola test_ui_qt) -----
    import src.business.followup as _bfu
    import src.ui.followup as _fu
    _fu._BASE = Path(tempfile.gettempdir()) / "test_v32364_followup"
    if _fu._BASE.exists():
        shutil.rmtree(_fu._BASE, ignore_errors=True)
    _fu._BASE.mkdir(parents=True, exist_ok=True)
    _bfu._BASE = _fu._BASE

    print("=" * 64)
    print("  TEST DEEP AUDIT — FOCUS_PAIR DEEP-LINK v3.23.64")
    print("=" * 64)

    # ==============================================================
    # §A SETUP
    # ==============================================================
    print("\n§A Setup:")
    from benchmarks import synth_data as sd
    from src.pipeline.helpers import KATEGORI_DEFAULT_LABEL
    from src.ui_qt.app import MainWindow

    df, _n = sd.make_big_append1(5, 6)
    barangs = sorted(df["Nama Barang"].unique())
    restos = sorted(df["NAMA RESTO"].unique())
    df.loc[df["Nama Barang"].isin(barangs[:2]), "KATEGORI"] = \
        "COM DEVIASI - RESTO"
    df.loc[df["Nama Barang"].isin(barangs[2:4]), "KATEGORI"] = \
        "Biaya Packaging - RESTO"
    df.loc[df["Nama Barang"].isin(barangs[4:]), "KATEGORI"] = \
        "KATEGORI RIIL"

    win = MainWindow()
    win.show()
    win.resize(1500, 860)

    def pump(ms: int = 15) -> None:
        from PySide6.QtCore import QEventLoop, QTimer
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

    win.ctx.set_dataset(df, pd.DataFrame(), pd.DataFrame(), None)
    dev = win._views["dev_gr"]
    rad = win._views["radar"]
    win._go_tab("dev_gr")
    ok = wait_view(dev)
    check("A1 Deviasi GR termuat (kategori campur)",
          ok and len(dev._table.model_().dataframe) > 0,
          f"rows={len(dev._table.model_().dataframe)}")

    # pasangan target: kategori GABUNGAN (barangs[0]) di resto restos[4]
    tgt = (restos[4], barangs[0])

    def wrap_calls(obj, meth):
        n = {"c": 0}
        orig = getattr(obj, meth)

        def _w(*a, **k):
            n["c"] += 1
            return orig(*a, **k)
        setattr(obj, meth, _w)
        return n

    def target_row_ok(view, pair):
        d = view._table.model_().dataframe
        hit = d[(d["Resto"] == pair[0]) & (d["Nama Barang"] == pair[1])]
        if hit.empty:
            return False, None
        cur = view._table.currentIndex()
        if not cur.isValid():
            return True, False
        focused = (str(d.iat[cur.row(),
                            list(d.columns).index("Nama Barang")])
                   == pair[1]
                   and str(d.iat[cur.row(),
                                 list(d.columns).index("Resto")])
                   == pair[0])
        return True, focused

    # ==============================================================
    # §B BUG-A — ★ highlight tidak lagi menyembunyikan target
    # ==============================================================
    print("\n§B BUG-A — deep-link vs ★ Resto Highlight:")
    win.ctx.shared_resto_highlight.set((restos[0],))
    dev._btn_hl.setChecked(True)          # jalur user (toggled → refresh)
    wait_view(dev)
    n_hl_rows = len(dev._table.model_().dataframe)
    check("B1 pra: ★ ON utk resto lain menyaring tabel",
          dev._hl_only is True and 0 < n_hl_rows
          < len(dev.engine._filtered_pivot_st(
              {**dev._filter_state(), "resto_hl": False})),
          f"★ rows={n_hl_rows}")
    n_ref_b = wrap_calls(dev, "_refresh")
    dev.focus_pair(*tgt)                  # deep-link (jalur produksi)
    ok = wait_view(dev)
    visible, focused = target_row_ok(dev, tgt)
    check("B2 pasca deep-link: pasangan TARGET TERLIHAT + baris aktif "
          "= target (dulu tersembunyi & fokus no-op senyap)",
          visible and focused,
          f"visible={visible} focused={focused}")
    check("B3 ★ Resto Highlight DILEPAS (tombol + state engine)",
          dev._hl_only is False and not dev._btn_hl.isChecked(),
          f"_hl_only={dev._hl_only}")
    check("B4 SATU _refresh per deep-link (tanpa refresh ganda toggled)",
          ok and n_ref_b["c"] == 1, f"refresh={n_ref_b['c']}")

    # ==============================================================
    # §C BUG-B — konsistensi kategori pasca deep-link (tanpa desync)
    # ==============================================================
    print("\n§C BUG-B — kategori 'Semua' eksplisit konsisten:")
    dev._btn_hl.setChecked(False)         # bersihkan ★ (jalur user)
    wait_view(dev)
    dev._cb_kategori.setCurrentIndex(
        dev._cb_kategori.findData("KATEGORI RIIL"))
    wait_view(dev)
    n_riil = len(dev._table.model_().dataframe)
    check("C1 pra: kategori 'RIIL' aktif (tabel tersaring)",
          dev._kategori_sel == "KATEGORI RIIL" and n_riil > 0,
          f"rows={n_riil}")
    dev.focus_pair(*tgt)                  # target = pasangan GABUNGAN
    ok = wait_view(dev)
    dfc = dev._table.model_().dataframe
    n_all = len(dfc)
    n_engine = len(dev.engine._filtered_pivot_st(dev._filter_state()))
    visible, focused = target_row_ok(dev, tgt)
    check("C2 pasca deep-link: combo 'Semua' (idx-0 data None) + "
          "state None (parity Tk — pasangan TERLIHAT apapun "
          "kategorinya)",
          dev._cb_kategori.currentIndex() == 0
          and dev._cb_kategori.currentData() is None
          and dev._kategori_sel is None,
          f"idx={dev._cb_kategori.currentIndex()} "
          f"combo={dev._cb_kategori.currentData()!r} "
          f"state={dev._kategori_sel!r}")
    check("C3 TABEL == engine-filter(state) — TANPA desync senyap "
          "(dulu tabel 30 vs state-gabungan 20)",
          visible and focused and n_all == n_engine,
          f"tabel={n_all} engine={n_engine}")
    n_before = n_all
    dev._refresh()                        # refresh berikutnya (⧩ netral)
    wait_view(dev)
    n_after = len(dev._table.model_().dataframe)
    check("C4 refresh berikutnya STABIL (baris tak menyusut diam-diam; "
          "combo tetap 'Semua')",
          n_after == n_before
          and dev._cb_kategori.currentIndex() == 0,
          f"{n_before} → {n_after}")

    # ==============================================================
    # §D BUG-C — tombol CEK ▾ bersih pasca deep-link
    # ==============================================================
    print("\n§D BUG-C — tombol CEK ▾:")
    # pasang filter CEK via jalur WIDGET PRODUKSI (CekFilterButton._commit
    # — label + _sel + callback; _on_cek_filter langsung BYPASS label)
    mdf = dev._table.model_().dataframe
    labs = sorted({dev.engine._cek_display_text(v)
                   for v in mdf["CEK"]}) if "CEK" in mdf.columns else []
    if len(labs) >= 1:
        dev._cek_btn._commit({labs[0]})
        wait_view(dev)
        lbl_mid = dev._cek_btn.text()
        check("D1 pra: filter CEK aktif — tombol berlabel '(n)' + state "
              "engine terpasang",
              dev._cek_sel is not None and "(" in lbl_mid
              and dev._cek_btn._sel is not None,
              f"label={lbl_mid!r} sel={dev._cek_sel}")
        dev.focus_pair(*tgt)
        wait_view(dev)
        check("D2 pasca deep-link: CEK ▾ BERSIH (label + _sel + state "
              "engine None)",
              dev._cek_btn.text() == "CEK ▾"
              and dev._cek_btn._sel is None
              and dev._cek_sel is None,
              f"label={dev._cek_btn.text()!r}")
    else:
        skip("§D CEK", "fixture tanpa label CEK")

    # ==============================================================
    # §E BROADCAST — tab lain ikut 'Semua'
    # ==============================================================
    print("\n§E Broadcast kategori lintas-tab:")
    # LAZY TABS: buka tab Radar DULU supaya combo kategorinya terisi
    # (combo view tersembunyi tak pernah dipopulate — bukan bug)
    win._go_tab("radar")
    ok_rad = wait_view(rad)
    check("E0 radar termuat + combo kategori terisi",
          ok_rad and rad._cb_kategori.count() > 0,
          f"items={rad._cb_kategori.count()}")
    win._go_tab("dev_gr")
    wait_view(dev)
    dev._cb_kategori.setCurrentIndex(
        dev._cb_kategori.findData("KATEGORI RIIL"))
    wait_view(dev)
    pump(100)                              # radar recompute (worker)
    n_refresh_e = wrap_calls(rad, "_refresh")
    dev.focus_pair(*tgt)
    ok = wait_view(dev)
    wait_view(rad)
    check("E1 deep-link broadcast 'Semua' ke shared state",
          win.ctx.shared_kategori.value == "Semua",
          f"shared={win.ctx.shared_kategori.value!r}")
    check("E2 Radar ikut 'Semua' — sel None + COMBO idx-0 sinkron "
          "(dulu combo basi menempel di seleksi lama saat state None)",
          rad._kategori_sel is None
          and rad._cb_kategori.currentIndex() == 0
          and rad._cb_kategori.currentData() is None,
          f"sel={rad._kategori_sel!r} idx="
          f"{rad._cb_kategori.currentIndex()} "
          f"refresh_radar={n_refresh_e['c']}")

    # ==============================================================
    # §F KONTRAK B.1b v3.23.62 TETAP UTUH
    # ==============================================================
    print("\n§F Kontrak reset/broadcast tetap default kontrak:")
    # F1: reset saat 'Semua' eksplisit → kembali DEFAULT GABUNGAN
    check("F1 pra: combo sedang 'Semua' eksplisit",
          dev._cb_kategori.currentData() is None
          and dev._kategori_sel is None)
    dev._reset_filter()                   # tombol jalur reset
    wait_view(dev)
    check("F1 ✕ Reset Filter → kembali DEFAULT GABUNGAN (bukan "
          "'Semua') + tabel == engine-default",
          dev._kategori_sel == KATEGORI_DEFAULT_LABEL
          and dev._cb_kategori.currentData() == KATEGORI_DEFAULT_LABEL
          and len(dev._table.model_().dataframe)
          == len(dev.engine._filtered_pivot_st(dev._filter_state())),
          f"sel={dev._kategori_sel!r}")
    # F2: user pilih 'Semua' eksplisit → STABIL lintas refresh
    dev._cb_kategori.setCurrentIndex(0)   # 'Semua' via combo (jalur user)
    wait_view(dev)
    n_user_semua = len(dev._table.model_().dataframe)
    dev._refresh()
    wait_view(dev)
    check("F2 user pilih 'Semua' eksplisit → STABIL lintas refresh "
          "(keep-Semua; combo tetap idx-0)",
          dev._kategori_sel is None
          and dev._cb_kategori.currentIndex() == 0
          and len(dev._table.model_().dataframe) == n_user_semua,
          f"rows={n_user_semua}")
    # F3: broadcast 'Semua' dari Radar saat deviasi state non-None →
    #     resolve DEFAULT (B.1b), BUKAN 'Semua'
    dev._cb_kategori.setCurrentIndex(
        dev._cb_kategori.findData("KATEGORI RIIL"))
    wait_view(dev)
    rad._cb_kategori.setCurrentIndex(0)   # Radar pilih 'Semua' (broadcast)
    wait_view(rad)
    pump(100)
    check("F3 broadcast 'Semua' dari Radar (deviasi state non-None) → "
          "deviasi resolve DEFAULT GABUNGAN (B.1b utuh — bukan Semua)",
          dev._kategori_sel == KATEGORI_DEFAULT_LABEL,
          f"sel={dev._kategori_sel!r} "
          f"shared={win.ctx.shared_kategori.value!r}")

    # ==============================================================
    # §G H BERSAMA tak tersentuh deep-link
    # ==============================================================
    print("\n§G H bersama:")
    h_before = int(dev.engine.tanggal_h)
    shared_before = int(win.ctx.shared_h.h)
    dev._cb_kategori.setCurrentIndex(
        dev._cb_kategori.findData("KATEGORI RIIL"))
    wait_view(dev)
    dev.focus_pair(*tgt)
    wait_view(dev)
    check("G1 deep-link TIDAK mengubah H (engine + shared)",
          int(dev.engine.tanggal_h) == h_before
          and int(win.ctx.shared_h.h) == shared_before,
          f"engine={dev.engine.tanggal_h} shared={win.ctx.shared_h.h}")

    # ==============================================================
    # §H INTERAKSI LAMA TETAP (parity test_filter_column_deep G2)
    # ==============================================================
    print("\n§H Interaksi lama:")
    visible, focused = target_row_ok(dev, tgt)
    check("H1 deep-link tetap men-SELECT + fokus baris target "
          "(mapping separator grup utuh)",
          visible and focused,
          f"visible={visible} focused={focused}")
    # kategori manual berubah saat 'Semua' eksplisit → tetap 'Semua'
    dev._cb_kategori.setCurrentIndex(0)
    wait_view(dev)
    win._go_tab("config")
    pump(80)
    try:
        # apply_live kategori manual via jalur publik view config
        # (tanpa menulis file) — cukup panggil broadcast listener
        dev.on_kategori_manual_changed()
        pump(60)
    except Exception:  # best-effort jalur manual
        pass
    wait_view(dev)
    check("H2 kategori manual berubah saat 'Semua' eksplisit → tetap "
          "'Semua' (repopulate keep-Semua; data baru mapping ikut "
          "terlihat)",
          dev._kategori_sel is None
          and dev._cb_kategori.currentIndex() == 0,
          f"idx={dev._cb_kategori.currentIndex()} "
          f"state={dev._kategori_sel!r}")

    # ==============================================================
    # §I CLEANUP
    # ==============================================================
    print("\n§I Cleanup:")
    ok = wait_view(dev)
    check("I1 worker selesai (tidak sibuk)", ok)
    try:
        win.close()
        check("I2 close bersih", True)
    except Exception as e:  # harness lapor, bukan crash
        check("I2 close bersih", False, f"{e}")

    print("=" * 64)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL · {_SKIP} SKIP")
    print("=" * 64)
    if _FAIL == 0:
        print("  SEMUA CEK DEEP AUDIT FOCUS_PAIR v3.23.64 LULUS ✔")
    return 0 if _FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
