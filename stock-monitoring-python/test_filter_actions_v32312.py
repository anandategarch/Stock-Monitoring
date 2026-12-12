"""test_filter_actions_v32312.py — REGRESI PERMANEN v3.23.12.

Keluhan user: "pada filter header coba cek kenapa tidak ada opsi pilih
hanya ini atau clear semua pilihan. kerjakan dan push ke github dan
cari bug lainnya juga".

Metode (disiplin bukti-dulu): probe programatik ``tools/
probe_hf_menu_v32312.py`` mengonfirmasi 3 bug pada popup nyata SEBELUM
fix; file ini mengunci perbaikannya secara permanen.

§A Setup — dataset edge multi-resto (parity test_filter_column_deep).
§B "◉ Hanya Ini" dari SOROTAN item (fix P0-A — dulu tombol hanya hidup
    bila search aktif; item di-highlight pun abu-abu).
§C "☐ Kosongkan" (fix P0-B — dulu TIDAK ADA kebalikan Pilih Semua;
    menyaring 1 nilai dari N = uncheck manual N-1 kali).
§D KEJUJURAN STATE None vs [] (fix P1-C — dulu "state or []"
    menyatukan tanpa-filter vs filter-0-nilai → popup dibuka ulang
    menampilkan SEMUA tercentang padahal tabel 0 baris).
§E KEYBOARD + jalur cepat — Space toggle item (dulu QListWidget tidak
    men-toggle: pengguna keyboard terkunci) + double-click = hanya-ini
    + terapkan + tutup.
§F KONTRAK LAMA DIPERTAHANKAN — Pilih Semua lepas filter / subset
    (search), Esc = batal, satu-apply-per-interaksi, empty-state tombol
    mati (v3.23.9 + v3.23.10 tidak boleh regresi).
§G FALLBACK PATH (view tanpa provider) — DataTable telanjang + df
    sintetis: tombol baru + kejujuran None/[] juga berlaku di jalur
    fallback _build_counts (dipakai saat provider None).

Pemakaian:
    QT_QPA_PLATFORM=offscreen python test_filter_actions_v32312.py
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

try:
    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()
except Exception:
    pass

import pandas as pd

_PASS = 0
_FAIL = 0
_SKIP = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global _PASS, _FAIL
    mark = "PASS" if ok else "FAIL"
    print(f"  [{mark}] {name}" + (f" — {detail}" if detail else ""))
    if ok:
        _PASS += 1
    else:
        _FAIL += 1


def skip(name: str, why: str) -> None:
    global _SKIP
    print(f"  [SKIP] {name} — {why}")
    _SKIP += 1


def main() -> int:
    from PySide6.QtCore import QEvent, QEventLoop, Qt, QTimer
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication(sys.argv[:1])

    import src.ui.followup as _fu
    _fu._BASE = Path(tempfile.gettempdir()) / "test_hf_act_v32312_fu"
    if _fu._BASE.exists():
        shutil.rmtree(_fu._BASE, ignore_errors=True)
    _fu._BASE.mkdir(parents=True, exist_ok=True)

    print("=" * 66)
    print("  TEST FILTER ACTIONS v3.23.12 — Hanya Ini · Kosongkan · "
          "state jujur")
    print("=" * 66)

    # ==============================================================
    # §A SETUP — dataset edge (parity test_filter_column_deep §A)
    # ==============================================================
    print("\n§A Setup dataset edge:")
    from benchmarks import synth_data as sd
    df, _n_pairs = sd.make_big_append1(12, 20)
    restos = sorted(df["NAMA RESTO"].unique())
    names = ["R-ALPHA", "R-BETA", "R-GAMMA", "R-DELTA",
             "CAFÉ Ünïcödé 東京", "  PADDED  ", "007", "restoLower"]
    for i, nm in enumerate(names):
        df.loc[df["NAMA RESTO"] == restos[i], "NAMA RESTO"] = nm
    df.loc[df["NAMA RESTO"] == "R-ALPHA", "SATUAN"] = "PCS"
    df.loc[df["NAMA RESTO"] == "R-BETA", "SATUAN"] = "BOTOL"
    df.loc[df["NAMA RESTO"] == "R-GAMMA", "SATUAN"] = "GR "   # → GR tab
    df.loc[df["NAMA RESTO"] == "R-DELTA", "SATUAN"] = "pcs"
    rs_restos = [r for r in restos[8:]][:2]   # resto sintetis (GR)

    from src.ui_qt.app import MainWindow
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
    # v3.23.38 — LAZY TABS: buka tab DULU, baru tangkap full_rows
    # (dulu eager: settle pasca set_dataset cukup; kini vacuous →
    # full_rows=0 padahal muat mendarat belakangan — B4 "20 < 0").
    win._go_tab("dev_gr")
    ok = wait_settled(dev)
    full_rows = len(dev._table.model_().dataframe)
    check("render awal selesai", ok, f"GR={full_rows} baris")

    from src.ui_qt.widgets import _HeaderFilterMenu

    def col_idx(name: str) -> int:
        return list(dev._table.model_().dataframe.columns).index(name)

    def menu_of(name: str, show: bool = True) -> _HeaderFilterMenu:
        m = _HeaderFilterMenu(dev._table, col_idx(name))
        if show:
            m.show()
            pump(20)
        return m

    def n_checked(m) -> int:
        n = 0
        for i in range(m._list.count()):
            if m._list.item(i).checkState() == Qt.CheckState.Checked:
                n += 1
        return n

    def n_rows() -> int:
        return len(dev._table.model_().dataframe)

    def sel() -> list | None:
        return dev._col_sel.get("Resto")

    def reset() -> None:
        dev._reset_filter()
        wait_settled(dev)

    # ==============================================================
    # §B "Hanya Ini" dari SOROTAN item (fix P0-A)
    # ==============================================================
    print("\n§B '◉ Hanya Ini' dari sorotan item (fix P0-A):")
    m = menu_of("Resto")
    check("B1 tombol mati saat popup baru (tanpa sorotan/search)",
          not m._b_only.isEnabled())
    m._list.setCurrentRow(2)              # sorot item ke-3
    pump(20)
    check("B2 tombol HIDUP setelah item di-highlight (tanpa search)",
          m._b_only.isEnabled())
    keep_val = str(m._list.currentItem().data(Qt.ItemDataRole.UserRole))
    m._only_this()                        # klik "Hanya Ini"
    pump(30)
    m.close()
    pump(20)
    wait_settled(dev)
    check("B3 apply → filter = [nilai tersorot]",
          sel() == [keep_val], f"sel={sel()} nilai={keep_val!r}")
    check("B4 tabel tersaring (baris < penuh, > 0)",
          0 < n_rows() < full_rows,
          f"{n_rows()} < {full_rows}")
    resto_col = list(dev._table.model_().dataframe["Resto"].astype(str))
    check("B5 semua baris tampil = nilai terpilih",
          resto_col and all(r == keep_val for r in resto_col))
    m = menu_of("Resto")
    check("B6 buka ulang → hanya nilai terpilih tercentang",
          n_checked(m) == 1, f"checked={n_checked(m)}/{m._list.count()}")
    m.close()
    m.deleteLater()
    pump(20)
    reset()

    # search aktif → perilaku lama dipertahankan (subset search)
    m = menu_of("Resto")
    m._search.setText(rs_restos[0])
    pump(20)
    m._only_this()
    pump(30)
    m.close()
    pump(20)
    wait_settled(dev)
    check("B7 'Hanya Ini' + search = subset hasil search (kontrak lama)",
          sel() == [rs_restos[0]], f"sel={sel()}")
    reset()

    # ==============================================================
    # §C "Kosongkan" (fix P0-B)
    # ==============================================================
    print("\n§C '☐ Kosongkan' (fix P0-B):")
    m = menu_of("Resto")
    m._clear_all()                        # klik "Kosongkan"
    pump(30)
    check("C1 semua centang lepas seketika",
          n_checked(m) == 0, f"checked={n_checked(m)}/{m._list.count()}")
    m.close()
    pump(20)
    wait_settled(dev)
    check("C2 apply → filter [] → tabel 0 baris (semantik v3.23.9)",
          sel() == [] and n_rows() == 0, f"sel={sel()} rows={n_rows()}")
    reset()

    # search-aware: item TERSEMBUNYI mempertahankan centang
    dev._on_header_filter("Resto", [rs_restos[0], rs_restos[1]])
    wait_settled(dev)
    m = menu_of("Resto")
    m._search.setText(rs_restos[0])
    pump(20)
    m._clear_all()                        # kosongkan yang TERLIHAT saja
    pump(20)
    hidden_kept = n_checked(m)
    m.close()
    pump(20)
    wait_settled(dev)
    check("C3 Kosongkan(search) = lepas yang terlihat saja, "
          "tersembunyi dipertahankan",
          hidden_kept == 1 and sel() == [rs_restos[1]],
          f"hidden_checked={hidden_kept} sel={sel()}")
    reset()

    # ==============================================================
    # §D Kejujuran state None vs [] (fix P1-C)
    # ==============================================================
    print("\n§D State jujur None vs [] (fix P1-C):")
    # D1 — state [] (filter 0 nilai)
    dev._on_header_filter("Resto", [])
    wait_settled(dev)
    m = menu_of("Resto")
    check("D1 popup state [] → 0 tercentang (dulu SEMUA tercentang)",
          n_checked(m) == 0, f"checked={n_checked(m)}/{m._list.count()}")
    m.close()
    m.deleteLater()
    pump(20)
    # D2 — state None (tanpa filter)
    reset()
    m = menu_of("Resto")
    check("D2 popup state None → semua tercentang",
          n_checked(m) == m._list.count(),
          f"checked={n_checked(m)}/{m._list.count()}")
    m.close()
    m.deleteLater()
    pump(20)
    # D3 — state [x, y]
    dev._on_header_filter("Resto", [rs_restos[0], rs_restos[1]])
    wait_settled(dev)
    m = menu_of("Resto")
    check("D3 popup state [x,y] → tepat 2 tercentang",
          n_checked(m) == 2, f"checked={n_checked(m)}/{m._list.count()}")
    m.close()
    m.deleteLater()
    pump(20)
    reset()

    # ==============================================================
    # §E Keyboard + jalur cepat
    # ==============================================================
    print("\n§E Keyboard (Space) + double-click:")
    m = menu_of("Resto")
    m._list.setCurrentRow(0)
    pump(20)
    it = m._list.currentItem()
    st0 = it.checkState()
    ev = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Space,
                   Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(m._list, ev)
    QApplication.sendEvent(m._list, QKeyEvent(
        QEvent.Type.KeyRelease, Qt.Key.Key_Space,
        Qt.KeyboardModifier.NoModifier))
    pump(20)
    check("E1 Space men-toggle centang item tersorot",
          it.checkState() != st0,
          f"{st0} → {it.checkState()}")
    # E2 — double-click = hanya-ini + terapkan + TUTUP
    target = m._list.item(1)
    keep2 = str(target.data(Qt.ItemDataRole.UserRole))
    m._list.itemDoubleClicked.emit(target)   # jalur sinyal nyata
    pump(30)
    check("E2a double-click → popup tertutup", not m.isVisible())
    wait_settled(dev)
    check("E2b double-click → filter = [nilai itu] (1 interaksi)",
          sel() == [keep2], f"sel={sel()} nilai={keep2!r}")
    m.deleteLater()
    pump(20)
    reset()

    # ==============================================================
    # §F Kontrak lama dipertahankan (anti-regresi)
    # ==============================================================
    print("\n§F Kontrak lama (v3.23.9/v3.23.10) tidak regresi:")
    # F1 — Pilih Semua tanpa search melepas filter
    dev._on_header_filter("Resto", [rs_restos[0]])
    wait_settled(dev)
    m = menu_of("Resto")
    m._select_all()
    pump(30)
    sel_now = sel()
    m.close()
    pump(20)
    wait_settled(dev)
    check("F1 Pilih Semua (tanpa search) → filter None + baris penuh",
          sel_now is None and n_rows() == full_rows,
          f"sel={sel_now} rows={n_rows()}")
    # F2 — Pilih Semua saat search = SUBSET (kontrak B20)
    dev._on_header_filter("Resto", [rs_restos[0]])
    wait_settled(dev)
    m = menu_of("Resto")
    m._search.setText(rs_restos[1])
    pump(20)
    m._select_all()
    pump(30)
    sel_now = sel()
    m.close()
    pump(20)
    check("F2 Pilih Semua (search) = subset terlihat (bukan None)",
          sel_now is not None and set(sel_now)
          == {rs_restos[0], rs_restos[1]}, f"sel={sel_now}")
    reset()
    # F3 — Esc = batal (perubahan dibuang)
    m = menu_of("Resto")
    m._list.item(0).setCheckState(Qt.CheckState.Unchecked)
    pump(20)
    ev = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape,
                   Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(m, ev)
    pump(20)
    wait_settled(dev)
    check("F3 Esc → perubahan DIBUANG (filter tetap None)",
          sel() is None and n_rows() == full_rows,
          f"sel={sel()} rows={n_rows()}")
    m.deleteLater()
    pump(20)
    # F4 — satu apply per interaksi (kosongkan → Selesai = 1 callback)
    calls = {"n": 0}
    orig_cb = dev._table._hf_apply

    def spy(name: str, values) -> None:
        calls["n"] += 1
        orig_cb(name, values)

    dev._table._hf_apply = spy
    m = menu_of("Resto")
    m._clear_all()            # apply #1 (dirty di-reset di _apply)
    pump(30)
    m._finish()               # dirty=False → TIDAK apply kedua
    pump(30)
    wait_settled(dev)
    check("F4 Kosongkan → Selesai = TEPAT 1 callback apply",
          calls["n"] == 1, f"calls={calls['n']}")
    dev._table._hf_apply = orig_cb
    m.deleteLater()
    pump(20)
    reset()
    # F5 — empty-state: tombol aksi mati (dulu no-op senyap)
    dev._on_header_filter("Resto", ["R-ALPHA"])   # PCS-only → 0 baris GR
    wait_settled(dev)
    m = menu_of("Satuan")
    check("F5a empty-state terpicu (populasi 0 nilai)",
          m._list.count() == 0 and m._empty_lbl.isVisible(),
          f"items={m._list.count()}")
    check("F5b tombol Pilih Semua/Kosongkan/Hanya Ini MATI di empty-state",
          not m._b_all.isEnabled() and not m._b_clear.isEnabled()
          and not m._b_only.isEnabled(),
          f"all={m._b_all.isEnabled()} clear={m._b_clear.isEnabled()} "
          f"only={m._b_only.isEnabled()}")
    m.close()
    m.deleteLater()
    pump(20)
    reset()

    # ==============================================================
    # §G FALLBACK PATH — DataTable telanjang (tanpa provider nilai)
    # ==============================================================
    print("\n§G Fallback path (view tanpa provider):")
    from src.ui_qt.widgets import DataTable
    tbl = DataTable()
    state_map: dict[str, list | None] = {}
    tbl.setup_header_filters(
        {"Resto", "CEK"}, lambda n, v: state_map.__setitem__(n, v),
        lambda n: state_map.get(n))       # TIDAK ada values_fn → fallback
    fdf = pd.DataFrame({
        "Resto": ["A", "A", "B", "C", "C", "C"],
        "CEK": ["Stabil", "Naik", "Turun", "Stabil", "Naik", "Turun"],
        "__iid": [f"r{i}" for i in range(6)],
    })
    tbl.set_dataframe(fdf)
    tbl.show()
    pump(30)
    gm = _HeaderFilterMenu(tbl, 0)       # kolom Resto (fallback df)
    gm.show()
    pump(20)
    check("G1 fallback: tombol Kosongkan/Hanya Ini hadir",
          gm._b_clear is not None and gm._b_only is not None)
    check("G2 fallback: populasi dari df (3 nilai Resto)",
          gm._list.count() == 3, f"items={gm._list.count()}")
    gm._list.setCurrentRow(0)
    pump(20)
    want_g3 = str(gm._list.currentItem().data(Qt.ItemDataRole.UserRole))
    gm._only_this()
    pump(20)
    check("G3 fallback: 'Hanya Ini' sorotan → state [nilai sorot]",
          state_map.get("Resto") == [want_g3],
          f"state={state_map.get('Resto')} want={want_g3!r}")
    gm.close()
    gm.deleteLater()
    pump(20)
    # G4 — kejujuran None vs [] di jalur fallback
    state_map["Resto"] = []              # filter aktif 0 nilai
    gm = _HeaderFilterMenu(tbl, 0)
    gm.show()
    pump(20)
    checked = sum(
        1 for i in range(gm._list.count())
        if gm._list.item(i).checkState() == Qt.CheckState.Checked)
    check("G4 fallback: state [] → 0 tercentang (jujur)",
          checked == 0, f"checked={checked}/{gm._list.count()}")
    gm.close()
    gm.deleteLater()
    state_map["Resto"] = None
    pump(20)

    print("\n" + "=" * 66)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL · {_SKIP} SKIP")
    print("=" * 66)
    return 0 if _FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
