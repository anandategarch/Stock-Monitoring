"""test_filter_check_hl_v32326.py — REGRESI v3.23.26.

Gate permanen dua fitur baru (user: "bisa difilter mana yang udah aku
centang dan mana yang aku belum centang ... atau bisa sort juga pada
bagian itu" + "pada fitur highlight resto itu kan hanya mewarnai resto
nya nah sekarang buat jadi bisa difilter juga dong pada tab devaisi
pcs dan tab deviasi gr"):

§A  Setup — dataset synth make_big_append1 (12 resto × 20 barang) +
    3 resto ber-satuan NON-GR (PCS/BOTOL) supaya tab 🧩 Deviasi PCS
    juga ber-baris (§M/§P); MainWindow offscreen; render awal; kontrak
    UI: "✓" ikut funnel ⧩ · tombol ★ Resto Highlight checkable OFF.
§B  Provider popup ⧩ ✓ (store kosong) — TEPAT 2 label
    CHECK_FILTER_ON/CHECK_FILTER_OFF dgn jumlah (0, n); jalur popup
    nyata _HeaderFilterMenu._counts memuat keduanya.
§C  Funnel hit-test seksi ✓ — lebar seksi ≥ 44px (floor auto-fit
    funnel 60) + klik DALAM zona ikon mengenai seksi ✓; klik area
    teks TIDAK (gerbang _HF_MIN_SECTION + zona _hf_zone_px).
§D  3 entri follow-up via store.toggle(fp, snap) → render TEPAT 3 ☑
    (pasangan unik; pair-matching dihitung dari aktual bila beda) +
    popup ✓ = (k, n−k).
§E  Filter ✓ ON (☑ Sudah Dicentang) — semua baris ☑ · len == k ·
    footer jujur.
§F  Filter ✓ OFF (☐ Belum Dicentang) — semua ☐ · len == n−k.
§G  Kedua label sekaligus = no-op — len == n.
§H  Seleksi kosong [] = 0 baris + pesan jujur menyebut '✓'/'0 baris'.
§I  WYSIWYG parity engine — payload _prepare_rows(col_sel ✓ ON/OFF)
    = himpunan baris ☑/☐ render (identitas 6 kolom kunci: Resto ·
    Nama Barang · Satuan · SO_H · Sistem · Deviasi).
§J  ★ Resto Highlight — set 2 resto via shared → payload
    resto_khusus_cells; toggle ON: semua resto ∈ set · len == m;
    toggle OFF kembali n.
§K  ★ set KOSONG + ON → 0 baris + pesan jujur menyebut 'Highlight
    Resto'.
§L  Kombinasi ✓ ON + ★ ON — len == engine-direct == |☑ ∩ highlight|;
    popup ⧩ kolom LAIN (Resto) mencerminkan KEDUA filter (⊆ set).
§M  Menu ⇅ Urutkan kolom ✓ — action kolom PERTAMA '▼  ✓ Follow Up' →
    ☑ dulu (desc) · indikator seksi ✓; menu ulang ▲ (toggle) → ☐
    dulu (asc); ✕ Tanpa Urutan → urutan asli pulih + can_restore
    False. PCS + Radar juga menawarkan '✓ Follow Up' (kolom cek
    generik); ✓ juga di funnel PCS.
§N  ✕ Reset Filter membersihkan ✓ + ★ sekaligus (col_sel {} ·
    _hl_only False · tombol ★ lepas · len == n).
§O  Semantik engine langsung (deterministik, tanpa async): ON+OFF =
    n · [] = 0 · label asing = 0 (jujur) · None/absen = n;
    _followup_check_mask: bool Series len n · sum k.
§P  PCS fungsional ringan — toggle 1 entri PCS → popup ✓ == jumlah ☑
    aktual (entri GR bisa pair-match — dihitung dari aktual) + filter
    ON jalan.
§Q  Cleanup — worker selesai · close bersih.

Pemakaian:
    QT_QPA_PLATFORM=offscreen python test_filter_check_hl_v32326.py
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
    from PySide6.QtCore import QEventLoop, QPoint, QTimer
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication(sys.argv[:1])

    # --- isolasi followup (BOTH ui + business — AppContext memakai
    # FollowUpStore business langsung; pola test_funnel_click_all_tabs)
    import src.business.followup as _bfu
    import src.ui.followup as _fu
    _fu._BASE = Path(tempfile.gettempdir()) / "test_v32326_followup"
    if _fu._BASE.exists():
        shutil.rmtree(_fu._BASE, ignore_errors=True)
    _fu._BASE.mkdir(parents=True, exist_ok=True)
    _bfu._BASE = _fu._BASE

    print("=" * 64)
    print("  TEST FILTER ✓ CENTANG + ★ RESTO HIGHLIGHT (v3.23.26)")
    print("=" * 64)

    # ==============================================================
    # §A SETUP — dataset + MainWindow + kontrak UI
    # ==============================================================
    print("\n§A Setup dataset + kontrak UI:")
    from benchmarks import synth_data as sd
    from src.business.deviasi_engine import (
        CHECK_FILTER_OFF,
        CHECK_FILTER_ON,
    )
    from src.ui_qt.app import MainWindow
    from src.ui_qt.widgets import _HeaderFilterMenu

    df, n_pairs = sd.make_big_append1(12, 20)
    # 3 resto ber-satuan NON-GR → tab 🧩 Deviasi PCS punya baris (§M/§P)
    _restos_raw = sorted(df["NAMA RESTO"].unique())
    df.loc[df["NAMA RESTO"] == _restos_raw[0], "SATUAN"] = "PCS"
    df.loc[df["NAMA RESTO"] == _restos_raw[1], "SATUAN"] = "BOTOL"
    df.loc[df["NAMA RESTO"] == _restos_raw[2], "SATUAN"] = "PCS"
    check("A1 dataset synth siap (GR + satuan non-GR utk PCS)",
          len(df) > 0 and n_pairs > 0,
          f"{len(df)} baris · {n_pairs} pasangan")

    win = MainWindow()
    win.show()
    win.resize(1600, 900)

    def pump(ms: int = 15) -> None:
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def wait_settled(dev, timeout: float = 180.0) -> bool:
        # (pola test_filter_qt) tunggu worker + antrean defer ctx kosong
        # + engine.data benar-benar terpasang sebelum cek _busy.
        t0 = time.perf_counter()
        while (dev._busy or getattr(dev, "_pending", False)
               or dev.engine.data is not df
               or bool(getattr(win.ctx, "_deferred", None))):
            pump(15)
            if time.perf_counter() - t0 > timeout:
                return False
        pump(30)
        return not dev._busy and not getattr(dev, "_pending", False)

    win.ctx.set_dataset(df, pd.DataFrame(), pd.DataFrame(), None)
    dev = win._views["dev_gr"]
    # v3.23.38 — LAZY TABS: buka tab DULU, lalu wait_settled menunggu
    # worker muat sungguhan (dulu urutan terbalik: settle vacous saat
    # semua pending + pump 250ms tak cukup utk 66.960 baris → A2 0).
    win._go_tab("dev_gr")   # tabel TAMPIL → auto-fit lebar seksi (§C)
    ok = wait_settled(dev)
    pump(30)
    n = len(dev._table.model_().dataframe)
    check("A2 render awal Deviasi GR selesai", ok and n > 0,
          f"rows={n}")

    check("A3 '✓' ikut funnel ⧩ view", "✓" in dev._funnel_cols(),
          f"{len(dev._funnel_cols())} kolom funnel")
    check("A4 tombol ★ Resto Highlight: ada · checkable · awal OFF · "
          "_hl_only False",
          dev._btn_hl is not None and dev._btn_hl.isCheckable()
          and not dev._btn_hl.isChecked() and dev._hl_only is False)

    def col_idx(name: str) -> int:
        return list(dev._table.model_().dataframe.columns).index(name)

    def counts_of(name: str) -> list[tuple[str, int]]:
        m = _HeaderFilterMenu(dev._table, col_idx(name))
        out = list(m._counts)
        m.deleteLater()
        return out

    def mdf(dev_view):
        return dev_view._table.model_().dataframe

    # ==============================================================
    # §B PROVIDER POPUP ✓ (store kosong)
    # ==============================================================
    print("\n§B Provider popup ⧩ ✓ (belum ada entri follow-up):")
    vals = dev._hf_values("✓")
    dv = dict(vals) if isinstance(vals, list) and vals else {}
    check("B1 _hf_values('✓') = TEPAT 2 label status",
          isinstance(vals, list) and len(vals) == 2
          and set(dv) == {CHECK_FILTER_ON, CHECK_FILTER_OFF},
          f"vals={vals}")
    check("B2 jumlah (on=0, off=n)",
          dv.get(CHECK_FILTER_ON) == 0 and dv.get(CHECK_FILTER_OFF) == n,
          f"on={dv.get(CHECK_FILTER_ON)} off={dv.get(CHECK_FILTER_OFF)}"
          f" n={n}")
    cnt = dict(counts_of("✓"))
    check("B3 popup nyata _HeaderFilterMenu._counts memuat kedua label",
          CHECK_FILTER_ON in cnt and CHECK_FILTER_OFF in cnt
          and cnt.get(CHECK_FILTER_OFF) == n and cnt.get(CHECK_FILTER_ON) == 0,
          f"counts={sorted(cnt.items())}")

    # ==============================================================
    # §C FUNNEL HIT-TEST SEKSI ✓
    # ==============================================================
    print("\n§C Funnel hit-test seksi ✓ (gerbang lebar + zona ikon):")
    tbl = dev._table
    hdr = tbl.horizontalHeader()
    logical = col_idx("✓")
    size = hdr.sectionSize(logical)
    check("C1 lebar seksi ✓ ≥ 44 (floor auto-fit funnel 60)",
          size >= 44, f"sectionSize={size}")
    check("C2 '✓' juga di _funnel_cols tabel (DataTable)",
          "✓" in tbl._funnel_cols())
    hit_in = tbl._fheader._hit_funnel(QPoint(
        hdr.sectionViewportPosition(logical) + size - 5,
        hdr.height() // 2))
    check("C3 klik DALAM zona ikon funnel mengenai seksi ✓",
          hit_in == logical, f"hit={hit_in} seksi={logical}")
    hit_out = tbl._fheader._hit_funnel(QPoint(
        hdr.sectionViewportPosition(logical) + 4,
        hdr.height() // 2))
    check("C4 klik AREA TEKS (di luar zona) tidak membuka funnel ✓",
          hit_out == -1, f"hit={hit_out}")

    # ==============================================================
    # §D TAMBAH ENTRI FOLLOW-UP (3 toggle store)
    # ==============================================================
    print("\n§D Tambah 3 entri follow-up (store.toggle):")
    iids = list(mdf(dev)["__iid"])
    snaps = dev.engine._row_snaps
    fps = dev._fp_map
    pick = [iids[0], iids[n // 2], iids[n - 1]]
    ok_pick = all(iid in snaps and iid in fps for iid in pick)
    reg = [win.ctx.followup_store.toggle(fps[iid], snaps[iid])
           for iid in pick]
    dev._refresh()
    ok = wait_settled(dev)
    k = int(mdf(dev)["✓"].sum())
    detail_d = ("tepat 3 ☑ (pasangan unik)" if k == 3 else
                f"k={k} ≠ 3 — pair-matching menandai baris ekstra; "
                f"k aktual dipakai di seksi berikut")
    check("D1 3 toggle → TEPAT 3 baris ☑ (pasangan unik data synth)",
          ok_pick and ok and all(reg) and k == 3,
          f"k={k} · reg={reg} · {detail_d}")
    dv = dict(dev._hf_values("✓") or [])
    check("D2 popup ✓ = (k, n−k) setelah toggle",
          dv.get(CHECK_FILTER_ON) == k
          and dv.get(CHECK_FILTER_OFF) == n - k,
          f"on={dv.get(CHECK_FILTER_ON)} off={dv.get(CHECK_FILTER_OFF)}"
          f" (k={k}, n={n})")

    # ==============================================================
    # §E FILTER ✓ ON (☑ saja)
    # ==============================================================
    print("\n§E Filter ✓ ON — hanya baris ☑:")
    dev._on_header_filter("✓", [CHECK_FILTER_ON])
    ok = wait_settled(dev)
    df1 = mdf(dev)
    check("E1 semua baris ☑ · len == k",
          ok and all(bool(v) for v in df1["✓"]) and len(df1) == k,
          f"len={len(df1)} k={k}")
    ft = dev._footer.text()
    check("E2 footer jujur (menyebut jumlah / 'baris')",
          str(k) in ft or "baris" in ft, f"footer={ft[:90]!r}")

    # ==============================================================
    # §F FILTER ✓ OFF (☐ saja)
    # ==============================================================
    print("\n§F Filter ✓ OFF — hanya baris ☐:")
    dev._on_header_filter("✓", [CHECK_FILTER_OFF])
    ok = wait_settled(dev)
    df2 = mdf(dev)
    check("F1 semua baris ☐ · len == n−k",
          ok and not any(bool(v) for v in df2["✓"])
          and len(df2) == n - k,
          f"len={len(df2)} n−k={n - k}")

    # ==============================================================
    # §G KEDUA LABEL = NO-OP
    # ==============================================================
    print("\n§G Kedua label ✓ sekaligus = no-op:")
    dev._on_header_filter("✓", [CHECK_FILTER_ON, CHECK_FILTER_OFF])
    ok = wait_settled(dev)
    df3 = mdf(dev)
    check("G1 ON+OFF = no-op (len == n)", ok and len(df3) == n,
          f"len={len(df3)} n={n}")

    # ==============================================================
    # §H SELEKSI KOSONG → 0 BARIS
    # ==============================================================
    print("\n§H Seleksi kosong [] = 0 baris + pesan jujur:")
    dev._on_header_filter("✓", [])
    ok = wait_settled(dev)
    dfh = mdf(dev)
    check("H1 seleksi kosong → 0 baris (disengaja, parity ⧩ lain)",
          ok and len(dfh) == 0, f"len={len(dfh)}")
    ft = dev._footer.text()
    check("H2 pesan jujur menyebut '✓' / '0 baris'",
          "✓" in ft or "0 baris" in ft, f"footer={ft[:100]!r}")
    dev._col_sel = {}   # bersihkan tanpa refresh (§I me-refresh sendiri)

    # ==============================================================
    # §I WYSIWYG PARITY ENGINE (payload vs status render)
    # ==============================================================
    print("\n§I WYSIWYG parity engine — filter ✓ vs status ☑ render:")
    dev._col_sel = {}
    dev._refresh()
    ok = wait_settled(dev)
    df0 = mdf(dev)
    col_ids = [c[0] for c in dev.engine.COLUMNS]
    (i_r, i_b, i_s) = (col_ids.index("Resto"),
                       col_ids.index("Nama Barang"),
                       col_ids.index("Satuan"))
    (i_soh, i_sis, i_dev) = (col_ids.index("SO_H"),
                             col_ids.index("Sistem"),
                             col_ids.index("Deviasi"))

    def ident_df(row) -> tuple:
        return (str(row["Resto"]), str(row["Nama Barang"]),
                str(row["Satuan"]), str(row["SO_H"]),
                str(row["Sistem"]), str(row["Deviasi"]))

    checked_ids = sorted(ident_df(r) for _i, r in df0.iterrows()
                         if bool(r["✓"]))
    unchecked_ids = sorted(ident_df(r) for _i, r in df0.iterrows()
                           if not bool(r["✓"]))

    def ident_payload(payload) -> list:
        out = []
        for _parent, _iid, info in payload["items"]:
            v = info["values"]
            out.append((str(v[i_r]), str(v[i_b]), str(v[i_s]),
                        str(v[i_soh]), str(v[i_sis]), str(v[i_dev])))
        return sorted(out)

    st = dev._filter_state()   # bersih: col_sel {} · resto_hl False
    payload_on = dev.engine._prepare_rows(
        {**st, "col_sel": {"✓": [CHECK_FILTER_ON]}})
    payload_off = dev.engine._prepare_rows(
        {**st, "col_sel": {"✓": [CHECK_FILTER_OFF]}})
    ids_on = ident_payload(payload_on)
    ids_off = ident_payload(payload_off)
    check("I1 payload ✓ON == baris ☑ render (identitas 6 kolom kunci)",
          ok and ids_on == checked_ids,
          f"{len(ids_on)} vs {len(checked_ids)} identitas")
    check("I2 payload ✓OFF == baris ☐ render",
          ids_off == unchecked_ids,
          f"{len(ids_off)} vs {len(unchecked_ids)} identitas")
    check("I3 ON + OFF == n (tak ada baris hilang/ganda)",
          len(ids_on) + len(ids_off) == n,
          f"{len(ids_on)}+{len(ids_off)} vs n={n}")

    # ==============================================================
    # §J ★ RESTO HIGHLIGHT (set 2 resto)
    # ==============================================================
    print("\n§J ★ Resto Highlight — set 2 resto via shared:")
    restos = sorted(set(df0["Resto"]))[:2]
    restos_norm = {r.strip().upper() for r in restos}
    win.ctx.shared_resto_highlight.set(restos)
    ok = wait_settled(dev)
    payload = dev.engine._prepare_rows(dev._filter_state())
    m_cells = len(payload.get("resto_khusus_cells", []))
    m = int(df0["Resto"].isin(restos).sum())
    check("J1 set shared → sel Resto ter-highlight (payload "
          "resto_khusus_cells == m)",
          ok and m > 0 and m_cells == m,
          f"cells={m_cells} m={m} resto={restos}")
    dev._btn_hl.setChecked(True)
    ok = wait_settled(dev)
    dfj = mdf(dev)
    check("J2 ★ ON: semua resto ∈ set · len == m · _hl_only True",
          ok and dev._hl_only and dev._btn_hl.isChecked()
          and all(str(r).strip().upper() in restos_norm
                  for r in dfj["Resto"])
          and len(dfj) == m,
          f"len={len(dfj)} m={m}")
    dev._btn_hl.setChecked(False)
    ok = wait_settled(dev)
    check("J3 ★ OFF: kembali n baris (pewarnaan sel tetap hidup)",
          ok and not dev._hl_only and len(mdf(dev)) == n,
          f"len={len(mdf(dev))} n={n}")

    # ==============================================================
    # §K ★ SET KOSONG → PESAN JUJUR
    # ==============================================================
    print("\n§K ★ set KOSONG + ON → 0 baris + pesan jujur:")
    win.ctx.shared_resto_highlight.set([])
    ok = wait_settled(dev)
    dev._btn_hl.setChecked(True)
    ok = wait_settled(dev)
    dfk = mdf(dev)
    check("K1 set kosong + ★ ON → 0 baris", ok and len(dfk) == 0,
          f"len={len(dfk)}")
    ft = dev._footer.text()
    check("K2 footer jujur menyebut 'Highlight Resto'",
          "Highlight Resto" in ft, f"footer={ft[:110]!r}")
    dev._btn_hl.setChecked(False)
    win.ctx.shared_resto_highlight.set(restos)
    ok = wait_settled(dev)
    check("K3 pulih: set kembali terpasang + ★ OFF → n baris",
          ok and len(mdf(dev)) == n, f"len={len(mdf(dev))} n={n}")

    # ==============================================================
    # §L KOMBINASI ✓ ON + ★ ON
    # ==============================================================
    print("\n§L Kombinasi ✓ ON + ★ ON (irisan):")
    df_j0 = mdf(dev)   # n baris · bersih (hl OFF)
    k_hl = int((df_j0["Resto"].isin(restos)
                & df_j0["✓"].astype(bool)).sum())
    st_clean = dev._filter_state()
    exp = len(dev.engine._prepare_rows(
        {**st_clean, "col_sel": {"✓": [CHECK_FILTER_ON]},
         "resto_hl": True})["items"])
    dev._col_sel = {"✓": [CHECK_FILTER_ON]}
    dev._hl_only = True
    dev._refresh()
    ok = wait_settled(dev)
    dfl = mdf(dev)
    check("L1 hasil = irisan ☑ ∩ resto highlight (render == engine-"
          "direct == |☑∩hl|)",
          ok and all(bool(v) for v in dfl["✓"])
          and all(str(r).strip().upper() in restos_norm
                  for r in dfl["Resto"])
          and len(dfl) == exp == k_hl,
          f"len={len(dfl)} engine={exp} k∩hl={k_hl}")
    vals_resto = dev._hf_values("Resto")
    offered = {d for d, _c in (vals_resto or [])}
    check("L2 popup ⧩ Resto mencerminkan KEDUA filter (⊆ set highlight)",
          bool(offered) and offered <= {str(r) for r in restos},
          f"offered={sorted(offered)}")

    # ==============================================================
    # §M MENU ⇅ URUTKAN — KOLOM ✓
    # ==============================================================
    print("\n§M Menu ⇅ Urutkan kolom ✓ (▼ Turun = ☑ dulu):")
    dev._reset_filter()   # mulai bersih (urutan asli utk snapshot)
    ok = wait_settled(dev)
    model = dev._table.model_()
    dfm = model.dataframe
    pre = list(zip(dfm["Resto"], dfm["Nama Barang"]))
    k_now = int(dfm["✓"].sum())

    def col_actions(menu):
        return [a for a in menu.actions()
                if a.text().startswith(("▼", "▲"))]

    menu1 = dev._table.build_sort_menu()
    acts = col_actions(menu1)
    check("M1 action kolom PERTAMA = '▼  ✓ Follow Up'",
          bool(acts) and acts[0].text() == "▼  ✓ Follow Up",
          f"first={acts[0].text() if acts else None!r}")
    acts[0].trigger()
    pump(50)
    dfm = model.dataframe
    seq = [bool(v) for v in dfm["✓"]]
    hdr = dev._table.horizontalHeader()
    from PySide6.QtCore import Qt
    check("M2 trigger ▼ = ☑ lebih dulu (desc) + indikator seksi ✓",
          seq == [True] * k_now + [False] * (len(seq) - k_now)
          and hdr.sortIndicatorSection() == col_idx("✓")
          and hdr.sortIndicatorOrder() == Qt.SortOrder.DescendingOrder,
          f"seq={seq[:6]}… k={k_now} len={len(seq)} "
          f"sec={hdr.sortIndicatorSection()}")
    menu1.deleteLater()
    menu2 = dev._table.build_sort_menu()
    acts2 = col_actions(menu2)
    check("M3 menu dibuka ulang: kolom ✓ kini panah ▲ (toggle arah)",
          bool(acts2) and acts2[0].text().startswith("▲"),
          f"first={acts2[0].text() if acts2 else None!r}")
    acts2[0].trigger()
    pump(50)
    dfm = model.dataframe
    seq2 = [bool(v) for v in dfm["✓"]]
    check("M4 trigger ▲ = ☐ lebih dulu (asc)",
          seq2 == [False] * (len(seq2) - k_now) + [True] * k_now,
          f"seq={seq2[:6]}…")
    menu2.deleteLater()
    menu3 = dev._table.build_sort_menu()
    rst = next((a for a in menu3.actions()
                if "Tanpa Urutan" in a.text()), None)
    check("M5 '✕ Tanpa Urutan' AKTIF setelah sort",
          rst is not None and rst.isEnabled())
    rst.trigger()
    pump(50)
    dfm = model.dataframe
    post = list(zip(dfm["Resto"], dfm["Nama Barang"]))
    check("M6 ✕ Tanpa Urutan: urutan ASLI pulih + can_restore False",
          post == pre and not model.can_restore_order(),
          f"sama={post == pre} "
          f"can_restore={model.can_restore_order()}")
    menu3.deleteLater()

    pcs = win._views["dev_pcs"]
    win._go_tab("dev_pcs")
    pump(250)
    pcs.on_shown()
    ok = wait_settled(pcs)
    pdf = mdf(pcs)
    if len(pdf) > 0:
        pm = pcs._table.build_sort_menu()
        ptexts = [a.text() for a in pm.actions()]
        pm.deleteLater()
        check("M7 PCS: menu ⇅ menawarkan '✓ Follow Up' + ✓ di "
              "_funnel_cols",
              any("✓ Follow Up" in t for t in ptexts)
              and "✓" in pcs._funnel_cols(),
              f"{len(pdf)} baris PCS · menu={ptexts[:3]}")
    else:
        skip("M7 PCS sort menu", "tab PCS tanpa baris di dataset")

    radar = win._views["radar"]
    radar.on_shown()
    pump(200)
    rdf = mdf(radar)
    if len(rdf) > 0:
        rm = radar._table.build_sort_menu()
        rtexts = [a.text() for a in rm.actions()]
        rm.deleteLater()
        check("M8 Radar: menu ⇅ menawarkan '✓ Follow Up' "
              "(kolom cek generik)",
              any("✓ Follow Up" in t for t in rtexts),
              f"{len(rdf)} baris radar · menu={rtexts[:3]}")
    else:
        skip("M8 Radar sort menu", "radar tanpa anomali di dataset")

    # ==============================================================
    # §N ✕ RESET FILTER MEMBERSIHKAN ✓ + ★
    # ==============================================================
    print("\n§N ✕ Reset Filter membersihkan ✓ + ★ sekaligus:")
    win._go_tab("dev_gr")
    pump(250)
    dev._on_header_filter("✓", [CHECK_FILTER_ON])
    dev._hl_only = True
    dev._btn_hl.setChecked(True)   # idempoten bila sudah ON
    ok = wait_settled(dev)
    check("N0 pra-reset: kedua filter aktif (len < n)",
          ok and len(mdf(dev)) < n, f"len={len(mdf(dev))} n={n}")
    dev._reset_filter()
    ok = wait_settled(dev)
    dfn = mdf(dev)
    check("N1 reset: _col_sel {} · _hl_only False · tombol ★ lepas · "
          "len == n",
          ok and dev._col_sel == {} and dev._hl_only is False
          and not dev._btn_hl.isChecked() and len(dfn) == n,
          f"len={len(dfn)} n={n}")

    # ==============================================================
    # §O SEMANTIK ENGINE LANGSUNG (deterministik)
    # ==============================================================
    print("\n§O Semantik engine langsung (tanpa async):")
    eng = dev.engine
    st = dev._filter_state()   # bersih pasca §N
    k = int(mdf(dev)["✓"].sum())
    a = len(eng._prepare_rows(
        {**st, "col_sel": {"✓": [CHECK_FILTER_ON, CHECK_FILTER_OFF]}})
        ["items"])
    check("O1 ON+OFF = no-op → n item", a == n, f"{a} vs n={n}")
    b = len(eng._prepare_rows(
        {**st, "col_sel": {"✓": []}})["items"])
    check("O2 [] = 0 item (seleksi kosong disengaja)", b == 0,
          f"{b}")
    c = len(eng._prepare_rows(
        {**st, "col_sel": {"✓": ['nilai aneh']}})["items"])
    check("O3 label tak dikenal = 0 item (jujur)", c == 0, f"{c}")
    d1 = len(eng._prepare_rows(
        {**st, "col_sel": {"✓": None}})["items"])
    check("O4 nilai None = tanpa filter → n item", d1 == n,
          f"{d1} vs n={n}")
    fp_all = eng._filtered_pivot_st(st)
    mask = eng._followup_check_mask(fp_all, st)
    check("O5 _followup_check_mask: bool Series len n · sum k",
          len(mask) == n and mask.dtype == bool
          and int(mask.sum()) == k,
          f"len={len(mask)} sum={int(mask.sum())} k={k}")

    # ==============================================================
    # §P PCS FUNGSIONAL RINGAN
    # ==============================================================
    print("\n§P PCS fungsional ringan (toggle + filter ✓):")
    pcs = win._views["dev_pcs"]
    win._go_tab("dev_pcs")
    pump(250)
    pcs.on_shown()
    ok = wait_settled(pcs)
    pdf = mdf(pcs)
    if len(pdf) == 0:
        skip("P1..P2 PCS", "tab PCS tanpa baris di dataset")
    else:
        iid0 = str(pdf["__iid"].iloc[0])
        snaps_p = pcs.engine._row_snaps
        fps_p = pcs._fp_map
        ok_seed = iid0 in snaps_p and iid0 in fps_p
        win.ctx.followup_store.toggle(fps_p[iid0], snaps_p[iid0])
        pcs._refresh()
        ok = wait_settled(pcs)
        pdf2 = mdf(pcs)
        k_pcs = int(pdf2["✓"].sum())
        dv = dict(pcs._hf_values("✓") or [])
        check("P1 toggle 1 entri PCS → popup ✓ == jumlah ☑ aktual "
              "(entri GR boleh pair-match)",
              ok_seed and ok and k_pcs >= 1
              and dv.get(CHECK_FILTER_ON) == k_pcs,
              f"on={dv.get(CHECK_FILTER_ON)} ☑={k_pcs}")
        pcs._on_header_filter("✓", [CHECK_FILTER_ON])
        ok = wait_settled(pcs)
        pdf3 = mdf(pcs)
        check("P2 filter ✓ ON di PCS: semua ☑ · len == k_pcs",
              ok and all(bool(v) for v in pdf3["✓"])
              and len(pdf3) == k_pcs,
              f"len={len(pdf3)} k={k_pcs}")
        pcs._reset_filter()
        wait_settled(pcs)

    # ==============================================================
    # §Q CLEANUP
    # ==============================================================
    print("\n§Q Cleanup:")
    ok = wait_settled(dev)
    check("Q1 semua worker selesai (tidak sibuk)", ok)
    try:
        win.close()
        check("Q2 close bersih", True)
    except Exception as e:
        check("Q2 close bersih", False, str(e))

    print("\n" + "=" * 64)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL · {_SKIP} SKIP")
    if _FAIL == 0:
        print("  SEMUA TES FILTER ✓ + ★ HIGHLIGHT v3.23.26 LULUS ✓")
    print("=" * 64)
    return 0 if _FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
