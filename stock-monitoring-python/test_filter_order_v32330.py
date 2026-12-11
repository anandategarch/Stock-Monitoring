"""test_filter_order_v32330.py — REGRESI URUTAN DAFTAR FILTER ⧩
ALFABETIS A–Z (v3.23.30).

Temuan user (v3.23.29 → v3.23.30): *"daftar opsi filter header tidak
diurutkan alfabetis — penyebabnya logika pengurutan di kode, bukan
data Excel"*. Akar: `_HeaderFilterMenu._build_counts` mengurutkan
``(-jumlah, nama)`` = kemunculan TERBANYAK duluan → JAKARTA (200)
tampil di atas BALI (150) — deterministik tapi SALAH urutan utk
kebutuhan user (dan menyimpang dari parity Tk yang memakai sort
alfabetis `_filter_value_sort_key`). Fix v3.23.30: kedua jalur
(provider + fallback) memakai ``(casefold, mentah)`` — A–Z
case-insensitive, jumlah TIDAK memengaruhi posisi.

Kenapa suite lama tak menangkap: test_header_ux_perf (P6 nilai unik),
test_filter_qt (kelengkapan + hasil apply), test_filter_column_deep
(konsistensi isi antar-filter) — TAK ADA yang meng-assert URUTAN.

Seksi:
§A  FALLBACK MURNI — contoh persis user (BALI 150 · BANDUNG 30 ·
    JAKARTA 200 · MALANG 80 · SURABAYA 50) di DataTable telanjang:
    urutan popup = A–Z; bukti fixture MENDETEKSI bug lama (key lama
    menghasilkan urutan beda).
§B  PROVIDER MURNI — angka sama via values_fn (input sengaja
    terurut-frekuensi) + varian casefold + nilai kosong.
§C  KONTRAK EDGE — casefold tie-break mentah ('BALI' < 'Bali' <
    'bali'), nilai kosong '' paling awal (label '(kosong)'), jumlah
    tetap benar per nilai, urutan item QListWidget == _counts, string
    numerik leksikografis ('007' < '700', 'A10' < 'A2'), E2E apply
    pasca perubahan urutan (seleksi = nilai UserRole — bukan posisi).
§D  INTEGRASI PRODUKSI — dataset skew deterministik (JAKARTA 20
    pasangan > BALI 15 > MALANG 10 > SURABAYA 5 > BANDUNG 2): popup
    kolom Resto tab 📦 Deviasi GR menyajikan kelima resto URUT
    ALFABETIS (kode lama: terbanyak-duluan → JAKARTA pertama = FAIL);
    SEMUA kolom funnel tab 📦/🧩 ascending.
§E  SEMUA TAB BER-TABEL — pivot · radar · rekap selisih IN · nominal
    (3 sub-tab) · follow-up (ter-seed) · rincian PO: setiap kolom
    funnel popup ascending A–Z (skip jujur utk tab kosong/tak
    termaterialisasi).

Pemakaian:
    QT_QPA_PLATFORM=offscreen python test_filter_order_v32330.py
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


def _alpha(vals: list[str]) -> list[str]:
    """Kunci kontrak v3.23.30 — casefold utama, mentah tie-break."""
    return sorted(vals, key=lambda s: (s.casefold(), s))


def main() -> int:
    from PySide6.QtCore import QEventLoop, Qt, QTimer
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication(sys.argv[:1])

    print("=" * 64)
    print("  TEST URUTAN FILTER ⧩ ALFABETIS A–Z (v3.23.30)")
    print("=" * 64)

    from src.ui_qt.widgets import DataTable, _HeaderFilterMenu

    def pump(ms: int = 15) -> None:
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def menu_vals(m) -> list[str]:
        return [d for d, _n in m._counts]

    def col_of(tbl, name: str) -> int:
        return list(tbl.model_().dataframe.columns).index(name)

    def bare_table(values_fn=None) -> tuple:
        """DataTable telanjang + state_map; values_fn None = fallback."""
        tbl = DataTable()
        state_map: dict[str, list | None] = {}

        def _apply(n, v):
            state_map[n] = v

        def _state(n):
            return state_map.get(n)

        if values_fn is None:
            tbl.setup_header_filters(
                {"Resto"}, _apply, _state)          # fallback df
        else:
            tbl.setup_header_filters(
                {"Resto"}, _apply, _state, values_fn)
        return tbl, state_map

    # ==============================================================
    # §A FALLBACK MURNI — contoh persis user (150/30/200/80/50)
    # ==============================================================
    print("\n§A Fallback murni — contoh persis user:")
    fdf = pd.DataFrame({
        "Resto": (["BALI"] * 150 + ["BANDUNG"] * 30 + ["JAKARTA"] * 200
                  + ["MALANG"] * 80 + ["SURABAYA"] * 50),
        "__iid": [f"r{i}" for i in range(510)],
    })
    tbl_a, _sm = bare_table()
    tbl_a.set_dataframe(fdf)
    tbl_a.show()
    pump(30)
    ma = _HeaderFilterMenu(tbl_a, col_of(tbl_a, "Resto"))
    got_a = menu_vals(ma)
    exp_a = ["BALI", "BANDUNG", "JAKARTA", "MALANG", "SURABAYA"]
    check("A1 urutan popup = A–Z (kontrak v3.23.30)",
          got_a == exp_a, f"urutan={got_a}")
    # Bukti fixture MENDETEKSI bug lama: key (-jumlah, nama) atas
    # counts yang sama menghasilkan urutan BERBEDA (terbanyak duluan).
    counts_a = dict(ma._counts)
    old_order = [k for k, _ in sorted(counts_a.items(),
                                      key=lambda kv: (-kv[1], kv[0]))]
    check("A2 fixture mendeteksi bug lama (key lama ≠ A–Z)",
          old_order == ["JAKARTA", "BALI", "MALANG", "SURABAYA",
                        "BANDUNG"] and old_order != got_a,
          f"key-lama={old_order}")
    check("A3 jumlah per nilai tetap benar",
          counts_a == {"BALI": 150, "BANDUNG": 30, "JAKARTA": 200,
                       "MALANG": 80, "SURABAYA": 50},
          f"counts={counts_a}")
    # Urutan item QListWidget == urutan _counts (populasi mengikuti).
    items_a = [str(ma._list.item(i).data(Qt.ItemDataRole.UserRole))
               for i in range(ma._list.count())]
    check("A4 urutan item popup (QListWidget) == _counts",
          items_a == got_a, f"items={items_a}")
    ma.deleteLater()
    pump(20)
    tbl_a.close()
    tbl_a.deleteLater()
    pump(20)

    # ==============================================================
    # §B PROVIDER MURNI — input sengaja terurut-frekuensi
    # ==============================================================
    print("\n§B Provider murni (values_fn view):")
    prov_data: list = []

    def values_fn(name: str):
        return list(prov_data)

    tbl_b, _sm_b = bare_table(values_fn)
    tbl_b.set_dataframe(pd.DataFrame({
        "Resto": ["BALI"], "__iid": ["x0"]}))     # df minimal — provider
    tbl_b.show()
    pump(30)
    # B1 — angka user, input urut frekuensi menurun.
    prov_data = [("JAKARTA", 200), ("BALI", 150), ("MALANG", 80),
                 ("SURABAYA", 50), ("BANDUNG", 30)]
    mb = _HeaderFilterMenu(tbl_b, col_of(tbl_b, "Resto"))
    check("B1 provider: urutan A–Z meski input terurut-frekuensi",
          menu_vals(mb) == exp_a, f"urutan={menu_vals(mb)}")
    mb.deleteLater()
    pump(20)
    # B2 — varian casefold via provider (jumlah beda per varian).
    prov_data = [("JAKARTA", 9), ("bali", 1), ("BALI", 5), ("Bali", 3)]
    mb = _HeaderFilterMenu(tbl_b, col_of(tbl_b, "Resto"))
    check("B2 provider casefold: BALI < Bali < bali < JAKARTA",
          menu_vals(mb) == ["BALI", "Bali", "bali", "JAKARTA"],
          f"urutan={menu_vals(mb)}")
    check("B3 provider: jumlah per varian tetap benar",
          dict(mb._counts) == {"BALI": 5, "Bali": 3, "bali": 1,
                               "JAKARTA": 9},
          f"counts={dict(mb._counts)}")
    mb.deleteLater()
    pump(20)
    # B3b — nilai None provider → '' (kosong) paling awal.
    prov_data = [("ZETA", 3), (None, 2), ("ALPHA", 7)]
    mb = _HeaderFilterMenu(tbl_b, col_of(tbl_b, "Resto"))
    check("B3b provider: None → '' paling awal, lalu A–Z",
          menu_vals(mb) == ["", "ALPHA", "ZETA"], f"urutan={menu_vals(mb)}")
    mb.deleteLater()
    pump(20)
    tbl_b.close()
    tbl_b.deleteLater()
    pump(20)

    # ==============================================================
    # §C KONTRAK EDGE — fallback
    # ==============================================================
    print("\n§C Kontrak edge (fallback):")

    def menu_for(rows: list):
        t, _s = bare_table()
        t.set_dataframe(pd.DataFrame({
            "Resto": rows, "__iid": [f"e{i}" for i in range(len(rows))]}))
        t.show()
        pump(20)
        m = _HeaderFilterMenu(t, col_of(t, "Resto"))
        return t, m

    # C1 — casefold tie-break mentah ascending.
    t1, m1 = menu_for(["bali", "BALI", "Bali", "JAKARTA", "jakarta"])
    check("C1 casefold tie-break mentah: BALI < Bali < bali < JAKARTA "
          "< jakarta",
          menu_vals(m1) == ["BALI", "Bali", "bali", "JAKARTA", "jakarta"],
          f"urutan={menu_vals(m1)}")
    m1.deleteLater(); t1.close(); t1.deleteLater(); pump(20)

    # C2 — nilai kosong (None/NaN) paling awal + label '(kosong)'.
    t2, m2 = menu_for(["ZETA", None, "ALPHA"])
    vals2 = menu_vals(m2)
    lbl0 = m2._list.item(0).text() if m2._list.count() else ""
    check("C2 nilai kosong '' paling awal + label '(kosong)'",
          vals2 == ["", "ALPHA", "ZETA"] and lbl0.startswith("(kosong)"),
          f"urutan={vals2} label0={lbl0!r}")
    m2.deleteLater(); t2.close(); t2.deleteLater(); pump(20)

    # C3 — string numerik: leksikografis murni (kontrak casefold).
    t3, m3 = menu_for(["700", "007", "A2", "A10"])
    check("C3 string numerik leksikografis: '007' < '700' < 'A10' "
          "< 'A2'",
          menu_vals(m3) == ["007", "700", "A10", "A2"],
          f"urutan={menu_vals(m3)}")
    m3.deleteLater(); t3.close(); t3.deleteLater(); pump(20)

    # C4 — E2E apply pasca perubahan urutan: seleksi via UserRole
    # (identitas nilai), BUKAN posisi — uncheck semua kecuali 2 nilai
    # alfabetis-teratas → state = nilai terseleksi (urut naik).
    rows4 = (["SURABAYA"] * 50 + ["BALI"] * 150 + ["JAKARTA"] * 200
             + ["MALANG"] * 80 + ["BANDUNG"] * 30)
    t4, m4 = menu_for(rows4)
    for i in range(m4._list.count()):
        it = m4._list.item(i)
        if str(it.data(Qt.ItemDataRole.UserRole)) not in ("BALI",
                                                          "BANDUNG"):
            it.setCheckState(Qt.CheckState.Unchecked)
    pump(20)
    m4._apply()
    check("C4 E2E apply: seleksi = 2 nilai alfabetis-teratas "
          "(identitas nilai, bukan posisi)",
          t4._hf_state("Resto") == ["BALI", "BANDUNG"],
          f"state={t4._hf_state('Resto')}")
    check("C4b posisi item terseleksi bukan item #0/#1 semata — "
          "BANDUNG item ke-2, BALI item ke-0 (urutan baru)",
          [str(m4._list.item(i).data(Qt.ItemDataRole.UserRole))
           for i in range(2)] == ["BALI", "BANDUNG"])
    m4.deleteLater(); t4.close(); t4.deleteLater(); pump(20)

    # ==============================================================
    # §D INTEGRASI PRODUKSI — skew deterministik ala contoh user
    # ==============================================================
    print("\n§D Integrasi produksi (MainWindow + dataset skew):")
    import src.business.followup as _bfu
    import src.ui.followup as _fu
    _fu._BASE = Path(tempfile.gettempdir()) / "test_filter_order_v32330"
    if _fu._BASE.exists():
        shutil.rmtree(_fu._BASE, ignore_errors=True)
    _fu._BASE.mkdir(parents=True, exist_ok=True)
    _bfu._BASE = _fu._BASE

    from benchmarks import synth_data as sd
    from src.ui_qt.app import MainWindow

    df, _n_pairs = sd.make_big_append1(12, 20)
    restos = sorted(df["NAMA RESTO"].unique())
    # Skew pair-baris: 5580 baris/resto (20 barang × 9 JENIS × 31 tgl)
    # → keep baris prefix supaya pasangan utuh: JAKARTA 20 pasangan,
    # BALI 15, MALANG 10, SURABAYA 5, BANDUNG 2 — frekuensi pivot
    # menurun TEPAT urutan terbanyak-dulu kode lama (JAKARTA pertama).
    skew = {
        "JAKARTA": 1.00, "BALI": 0.75, "MALANG": 0.50,
        "SURABAYA": 0.25, "BANDUNG": 0.10,
    }
    for base_r, (name, frac) in zip(restos[:5], skew.items()):
        df.loc[df["NAMA RESTO"] == base_r, "NAMA RESTO"] = name
        idx = df.index[df["NAMA RESTO"] == name].tolist()
        keep = int(len(idx) * frac)
        df.drop(index=idx[keep:], inplace=True)
    # Tab PCS butuh satuan non-GR.
    df.loc[df["NAMA RESTO"] == restos[5], "NAMA RESTO"] = "R-PCS"
    df.loc[df["NAMA RESTO"] == "R-PCS", "SATUAN"] = "PCS"
    df.loc[df["NAMA RESTO"] == restos[6], "NAMA RESTO"] = "R-BETA"
    df.loc[df["NAMA RESTO"] == "R-BETA", "SATUAN"] = "BOTOL"
    df.reset_index(drop=True, inplace=True)

    # Fixture pendukung tab lain (pola test_funnel_click_all_tabs).
    po_df = pd.DataFrame({
        "Nomor #": [f"PO-{i:03d}" for i in range(1, 7)],
        "Tanggal": pd.to_datetime(["2026-01-05"] * 6),
        "Cabang PO": ["1370.JAKARTA"] * 3 + ["9999.BALI"] * 2
                     + ["7777.MALANG"],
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
    _pairs = df[["Nama Barang", "NAMA RESTO"]].drop_duplicates()
    _rs = [r for r in _pairs["NAMA RESTO"].unique()
           if r not in ("R-PCS", "R-BETA")][:3]
    _p = pd.concat([_pairs[_pairs["NAMA RESTO"] == r].head(2)
                    for r in _rs]).reset_index(drop=True)
    aud = pd.DataFrame({
        "Resto": _p["NAMA RESTO"].tolist(),
        "Tanggal": [24, 25, 25, 26, 24, 26],
        "Nama Item": _p["Nama Barang"].tolist(),
        "Hasil SO": [8.0, 6.5, 4.0, 7.0, 3.0, 5.5],
        "Qty BM Rekap": [10.0, 6.5, 4.0, 7.0, 3.0, 5.5],
        "Penerimaan Sistem": [9.5, 6.0, 4.0, 7.0, 3.0, 5.0],
        "Selisih Harian": [0.5, 0.5, 0.5, 0.0, 0.5, 0.5],
        "Saldo Kumulatif": [0.5, 1.0, 1.0, 1.0, 1.0, 1.5],
        "Status Analisis Audit": ["SELISIH", "SELISIH", "SISTEM",
                                  "SISTEM", "SISTEM", "SELISIH"],
        "Detail & Catatan Audit": ["c-a", "c-b", "", "", "", "c-c"],
    })
    audit_result = {"df": aud, "df_bulan_ini": aud, "harga_map": {},
                    "konversi_map": {}, "saldo_sistem_map": {}}

    win = MainWindow()
    win.show()
    win.resize(1366, 800)

    def wait_view(v, timeout: float = 90.0) -> bool:
        t0 = time.perf_counter()
        while (getattr(v, "_busy", False)
               or getattr(v, "_pending", False)
               or bool(getattr(win.ctx, "_deferred", None))):
            pump(15)
            if time.perf_counter() - t0 > timeout:
                return False
        pump(40)
        return True

    win.ctx.set_dataset(df, pd.DataFrame(), pd.DataFrame(), audit_result)
    dev = win._views["dev_gr"]
    pcs = win._views["dev_pcs"]
    check("D0 render awal GR+PCS selesai",
          wait_view(dev) and wait_view(pcs))

    def go(key: str) -> None:
        win._go_tab(key)
        pump(120)

    go("dev_gr")
    wait_view(dev)

    # Seed Follow Up (tab ☑ perlu data) — jalur user 6 baris GR.
    model = dev._table.model_()
    df_dev = model.dataframe
    if "✓" in df_dev.columns and len(df_dev) >= 6:
        col_check = list(df_dev.columns).index("✓")
        for _r in range(6):
            model.setData(model.index(_r, col_check),
                          Qt.CheckState.Checked,
                          Qt.ItemDataRole.CheckStateRole)
        pump(200)

    # D1 — popup Resto dev_gr: kelima resto skew URUT ALFABETIS.
    md = _HeaderFilterMenu(dev._table, col_of(dev._table, "Resto"))
    vals_d = menu_vals(md)
    cnt_d = dict(md._counts)
    five = [v for v in vals_d if v in skew]
    check("D1 dev_gr Resto: 5 resto skew urut ALFABETIS",
          five == _alpha(list(skew)), f"urutan={five}")
    check("D2 skew nyata: count JAKARTA > BALI > MALANG > SURABAYA "
          "> BANDUNG (bukti fixture menangkap bug lama)",
          all(cnt_d.get(a, 0) > cnt_d.get(b, 0) for a, b in
              [("JAKARTA", "BALI"), ("BALI", "MALANG"),
               ("MALANG", "SURABAYA"), ("SURABAYA", "BANDUNG")]),
          "counts=" + str({k: cnt_d.get(k) for k in skew}))
    md.deleteLater()
    pump(20)

    # D3 — SEMUA kolom funnel dev_gr + dev_pcs ascending.
    def sweep_ascending(label, table) -> None:
        try:
            cols_t = [table.model().column_name(i)
                      for i in range(table.model().columnCount())]
        except Exception:
            skip(f"{label}: sweep", "model belum siap")
            return
        funnels = [c for c in cols_t
                   if c in getattr(table, "_hf_cols", set())
                   and not table.isColumnHidden(cols_t.index(c))]
        if not funnels:
            skip(f"{label}: sweep", "tak ada kolom funnel tampak")
            return
        bad = []
        n_vals = 0
        for name in funnels:
            m = _HeaderFilterMenu(table, cols_t.index(name))
            v = menu_vals(m)
            n_vals += len(v)
            if v and v != _alpha(v):
                bad.append(f"{name}:{v[:4]}")
            m.deleteLater()
            pump(10)
        check(f"{label}: SEMUA {len(funnels)} kolom funnel ascending "
              f"({n_vals} nilai)",
              not bad, f"melanggar={bad}" if bad else
              f"kolom={funnels}")

    sweep_ascending("D3 dev_gr", dev._table)
    go("dev_pcs")
    wait_view(pcs)
    sweep_ascending("D4 dev_pcs", pcs._table)
    mp = _HeaderFilterMenu(pcs._table, col_of(pcs._table, "Resto"))
    vals_pcs = menu_vals(mp)
    check("D5 dev_pcs Resto: R-BETA < R-PCS (alfabetis)",
          [v for v in vals_pcs if v in ("R-BETA", "R-PCS")]
          == ["R-BETA", "R-PCS"],
          f"urutan={vals_pcs}")
    mp.deleteLater()
    pump(20)

    # ==============================================================
    # §E SEMUA TAB BER-TABEL — setiap kolom funnel ascending
    # ==============================================================
    print("\n§E Semua tab ber-tabel — funnel ascending:")
    for key in ("pivot", "radar", "in_selisih"):
        go(key)
        pump(250)
        v = win._views[key]
        wait_view(v)
        if key == "pivot":
            sweep_ascending("E:pivot/main", v._tbl_main)
            sweep_ascending("E:pivot/name", v._tbl_name)
            continue
        tbl = getattr(v, "_table", None)
        if tbl is None:
            skip(f"E:{key}: sweep", "view tanpa _table")
            continue
        sweep_ascending(f"E:{key}", tbl)
    go("nominal")
    pump(250)
    nom = win._views["nominal"]
    wait_view(nom)
    sweep_ascending("E:nominal/t1", nom._tbl1)
    nom._tabs.setCurrentIndex(1); pump(120)
    sweep_ascending("E:nominal/t2", nom._tbl2)
    nom._tabs.setCurrentIndex(2); pump(120)
    sweep_ascending("E:nominal/t3", nom._tbl3)
    go("followup")
    pump(250)
    fu = win._views["followup"]
    sweep_ascending("E:followup", fu._table)
    go("rincian")
    pump(250)
    rin = win._views["rincian"]
    try:
        rin.load_data(po_df)
    except Exception as exc:
        skip("E:rincian load", f"gagal: {exc}")
    wait_view(rin)
    sweep_ascending("E:rincian", rin._table)

    win.close()
    pump(50)

    print("\n" + "=" * 64)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL · {_SKIP} SKIP")
    print("=" * 64)
    return 1 if _FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
