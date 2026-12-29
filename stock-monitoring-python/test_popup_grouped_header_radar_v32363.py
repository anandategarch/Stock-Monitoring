"""test_popup_grouped_header_radar_v32363.py — REGRESI v3.23.63.

Dua perubahan UI (master task):
1. POPUP DETAIL DEVIASI GR & PCS — header DUA TINGKAT (grouped): Avg
   COM dikelompokkan di bawah COM, Avg ACR di bawah ACR — TANPA
   menambah kolom data (tetap 12) & TANPA menggabungkan nilai (harian
   vs rata-rata tetap sel terpisah). Rumus _com_acr_avg /
   build_popup_rows / validasi hari / baris-H tidak tersentuh.
2. RADAR ANOMALI — seluruh tooltip/hover information DIHAPUS (judul,
   baris via install_iid_tooltip, teks footer 'hover = bukti lengkap')
   — mekanisme pemasangan dibongkar, bukan cuma teksnya.

§A  Setup — MainWindow offscreen (popup jalur PRODUKSI via
    show_deviasi_popup_qt → dialog SHARED win._dev_popup) + fixture
    popup deterministik (SO/SA/IN/9.ACR tgl 1..10, h=10 → Avg
    terisi baris H saja) + radar berisi anomali.
§B  GROUPED HEADER — kontrak: header aktif = _PopupGroupedHeader ·
    12 kolom data utuh (urutan & label PERSIS _POPUP_COLS) · mapping
    grup COM→(COM, Avg COM) & ACR→(ACR, Avg ACR).
§C  GEOMETRI SPAN — induk COM membentang TEPAT atas dua kolom anak
    (x1..x2 == seksi anak; tanpa tumpang tindih dgn ACR/Non-grup) ·
    ACR sama · band atas terpisah dari band bawah.
§D  RESIZE & SCROLL — dialog besar/kecil · resize kolom manual
    (drag tepi) · horizontal scroll (span ikut viewport, lebar tetap)
    · zoom 100→120 (tinggi band diskalakan, grup tetap benar).
§E  DATA & FORMULA TAK BERUBAH — popup df == build_popup_rows MURNI
    (semua 12 kolom, parity penuh pra/sesudah UI) · COM harian &
    ACR harian spot-check fixture · Avg COM/Avg ACR HANYA baris H ·
    baris H amber (HIGHLIGHT_BG) · ⚑ mark_tgl (#FDE68A) · Nomor &
    Nomor PO tetap kolom terakhir yang benar.
§F  GR & PCS SERAGAM + REUSE — popup dibuka berkali-kali (pasangan
    beda; jalur GR & PCS) → header grup tetap benar, judul ganti,
    12 kolom tetap.
§G  RADAR NO-TOOLTIP — modul radar tak lagi mengimpor
    install_iid_tooltip · judul tabel & viewport & header bertooltip
    kosong · QHelpEvent ToolTip di baris TIDAK menampilkan apa pun ·
    footer tanpa 'hover'.
§H  FUNGSI RADAR TETAP — double-click buka popup Detail · context
    menu klik-kanan navigasi ke Deviasi GR (QMenu exec dipatch spy —
    non-blocking) · filter kategori · filter header ⧩ · Follow Up ✓
    · warna penyebab + heatmap rasio tetap terpasang.
§I  Screenshot visual (dokumentasi PR) — grab popup (grouped header
    terlihat) + radar; file PNG non-blank.
§J  Cleanup.

Pemakaian:
    QT_QPA_PLATFORM=offscreen python test_popup_grouped_header_radar_v32363.py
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
from typing import ClassVar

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


# ----------------------------------------------------------------
# Fixture popup deterministik (pola test_deviasi_popup_po_menunggu)
# ----------------------------------------------------------------
_PF_COLS = ["JENIS", "Tanggal", "NILAI", "Nama Barang", "NAMA RESTO",
            "SATUAN", "Nomor", "Nomor PO"]


def _row(brg, resto, jenis, tgl, nilai, sat="GR", nomor=None,
         nomor_po=None):
    return {"JENIS": jenis, "Tanggal": tgl, "NILAI": nilai,
            "Nama Barang": brg, "NAMA RESTO": resto, "SATUAN": sat,
            "Nomor": nomor, "Nomor PO": nomor_po}


def popup_fixture(brg="Kopi ABC", resto="1041.MLGPAR"):
    """SO/SA(2.SALDO AKHIR)/9.ACR/IN tgl 1..10 + SALDO AWAL(1) + 4.IN
    tgl 3 & 5 ber-nomor PO.

    com(1)=SALDO AWAL(1)=100 (baris SA asli JENIS 'SALDO AWAL');
    com(3)=SO(2)+IN(3)−SO(3)=30; valid-days window 1..9 → Avg COM &
    ACR TERISI baris H=10 saja."""
    rows = []
    for t in range(1, 11):
        rows.append(_row(brg, resto, "2.SALDO AKHIR", t, 100))
        rows.append(_row(brg, resto, "1.SO", t, 90))
        rows.append(_row(brg, resto, "9.ACR", t, 20))
    rows.append(_row(brg, resto, "SALDO AWAL", 1, 100))
    rows.append(_row(brg, resto, "4.IN", 3, 30))
    rows.append(_row(brg, resto, "4.IN", 5, 50,
                    nomor="RI.2026.12.0001", nomor_po="PO.2026.12.00440"))
    return pd.DataFrame(rows, columns=_PF_COLS)


def main() -> int:
    from PySide6.QtCore import QEvent, QPoint, Qt
    from PySide6.QtGui import QHelpEvent
    from PySide6.QtWidgets import (
        QApplication,
        QLabel,
        QToolTip,
    )

    QApplication.instance() or QApplication(sys.argv[:1])

    # --- isolasi followup (BOTH ui + business — pola test_ui_qt) ----
    import src.business.followup as _bfu
    import src.ui.followup as _fu
    _fu._BASE = Path(tempfile.gettempdir()) / "test_v32363_followup"
    if _fu._BASE.exists():
        shutil.rmtree(_fu._BASE, ignore_errors=True)
    _fu._BASE.mkdir(parents=True, exist_ok=True)
    _bfu._BASE = _fu._BASE

    print("=" * 64)
    print("  TEST POPUP GROUPED HEADER + RADAR NO-TOOLTIP v3.23.63")
    print("=" * 64)

    # ==============================================================
    # §A SETUP
    # ==============================================================
    print("\n§A Setup (MainWindow + popup jalur produksi + radar):")
    from benchmarks import synth_data as sd
    from src.ui_qt.app import MainWindow
    from src.ui_qt.theme import HIGHLIGHT_BG, current_font_px
    from src.ui_qt.views import anomali_radar_view as rad_mod
    from src.ui_qt.views.deviasi_view import (
        DeviasiDetailDialog,
        _PopupGroupedHeader,
        show_deviasi_popup_qt,
    )

    df, _n = sd.make_big_append1(4, 5)
    barangs = sorted(df["Nama Barang"].unique())
    restos = sorted(df["NAMA RESTO"].unique())
    df.loc[df["Nama Barang"].isin(barangs[:2]), "KATEGORI"] = \
        "COM DEVIASI - RESTO"
    df.loc[df["Nama Barang"].isin(barangs[2:]), "KATEGORI"] = \
        "Biaya Packaging - RESTO"
    df.loc[df["NAMA RESTO"] == restos[0], "SATUAN"] = "PCS"
    df.loc[df["NAMA RESTO"].isin(restos[:2]), "SOURCE KIRIMAN"] = \
        "Eksternal"

    win = MainWindow()
    win.show()
    win.resize(1366, 800)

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
    ok_dev = wait_view(dev)
    win._go_tab("radar")
    ok_rad = wait_view(rad)
    n_radar_rows = len(rad._table.model_().dataframe)
    check("A1 dev_gr + radar termuat (radar ber-baris utk §G/§H)",
          ok_dev and ok_rad and n_radar_rows > 0,
          f"dev={len(dev._table.model_().dataframe)} radar={n_radar_rows}")

    # buka popup via jalur PRODUKSI (dialog shared win._dev_popup)
    pf = popup_fixture()
    dlg = show_deviasi_popup_qt(win, pf, "Kopi ABC", "1041.MLGPAR",
                                satuan="GR", h=10)
    pump(60)
    check("A2 popup terbuka (dialog SHARED win._dev_popup)",
          isinstance(dlg, DeviasiDetailDialog) and dlg.isVisible(),
          f"title={dlg.windowTitle()!r}")

    # ==============================================================
    # §B GROUPED HEADER — kontrak struktur
    # ==============================================================
    print("\n§B Grouped header — struktur & 12 kolom utuh:")
    hdr = dlg._gheader
    model = dlg._table.model_()
    cols = [model.column_name(i)
            for i in range(model.columnCount())
            if not str(model.column_name(i)).startswith("__")]
    check("B1 header aktif popup = _PopupGroupedHeader",
          dlg._table.horizontalHeader() is hdr
          and isinstance(hdr, _PopupGroupedHeader))
    check("B2 jumlah kolom DATA tetap 12 (grup VISUAL, tanpa kolom "
          "baru; '__iid' internal tersembunyi lama)",
          len(cols) == 12 and cols == DeviasiDetailDialog._POPUP_COLS,
          f"{len(cols)} kolom: {cols}")
    check("B3 mapping grup: COM→(COM, Avg COM) · ACR→(ACR, Avg ACR)",
          _PopupGroupedHeader._GROUPS
          == (("COM", ("COM", "Avg COM")), ("ACR", ("ACR", "Avg ACR"))))

    # ==============================================================
    # §C GEOMETRI SPAN (induk membentang dua anak)
    # ==============================================================
    print("\n§C Geometri span grup (viewport coords):")

    def sec_idx(name):
        return cols.index(name)

    def span_ok(name):
        s = hdr.group_span(name)
        if s is None:
            return None
        x1, x2, band = s
        kids = dict(_PopupGroupedHeader._GROUPS)[name]
        i_first = sec_idx(kids[0])
        i_last = sec_idx(kids[-1])
        w_expect = hdr.sectionSize(i_first) + hdr.sectionSize(i_last)
        return (x1 == hdr.sectionViewportPosition(i_first)
                and x2 == hdr.sectionViewportPosition(i_last)
                + hdr.sectionSize(i_last)
                and x2 - x1 == w_expect, x1, x2, band)

    r_com = span_ok("COM")
    r_acr = span_ok("ACR")
    check("C1 induk COM membentang TEPAT kolom COM..Avg COM",
          r_com is not None and r_com[0],
          f"x1={r_com[1]} x2={r_com[2]} band={r_com[3]}" if r_com else "-")
    check("C2 induk ACR membentang TEPAT kolom ACR..Avg ACR",
          r_acr is not None and r_acr[0],
          f"x1={r_acr[1]} x2={r_acr[2]}" if r_acr else "-")
    check("C3 span COM dan ACR tidak tumpang tindih + ACR setelah COM",
          r_com and r_acr and r_acr[1] >= r_com[2],
          f"COM..{r_com[2] if r_com else '?'} ACR@{r_acr[1] if r_acr else '?'}")
    check("C4 tinggi header = 2 tingkat band (atas induk + bawah anak)",
          hdr.height() == 2 * hdr._band_px()
          and hdr._band_px() >= 22,
          f"h={hdr.height()} band={hdr._band_px()}")

    # ==============================================================
    # §D RESIZE & SCROLL & ZOOM
    # ==============================================================
    print("\n§D Resize dialog/kolom, horizontal scroll, zoom:")
    i_com, i_avgcom = sec_idx("COM"), sec_idx("Avg COM")
    w_com0 = hdr.sectionSize(i_com)

    dlg.resize(1320, 780)
    pump(60)
    r2 = span_ok("COM")
    check("D1 dialog DIBESARKAN → span tetap tepat atas dua anak",
          r2 is not None and r2[0], f"span={r2[1:3] if r2 else '-'}")

    dlg.resize(700, 400)
    pump(60)
    r3 = span_ok("COM")
    r3b = span_ok("ACR")
    check("D2 popup DIPERKECIL → span tetap benar (kolom COM/ACR/Avg "
          "tetap tampil — narrow_hide popup hanya Nomor/Nomor PO)",
          r3 is not None and r3[0] and r3b is not None and r3b[0],
          f"COM={r3[1:3] if r3 else '-'} ACR={r3b[1:3] if r3b else '-'}")

    hdr.resizeSection(i_com, w_com0 * 2)
    pump(40)
    s4 = hdr.group_span("COM")
    ok_d3 = (s4 is not None
             and (s4[1] - s4[0]) == hdr.sectionSize(i_com)
             + hdr.sectionSize(i_avgcom))
    check("D3 resize KOLOOM manual (drag tepi) → span mengikuti lebar",
          ok_d3, f"span_w={s4[1] - s4[0] if s4 else '-'}")

    # horizontal scroll ke ujung kanan lalu balik
    sb = dlg._table.horizontalScrollBar()
    sb.setValue(sb.maximum())
    pump(40)
    s5 = hdr.group_span("COM")
    ok_d4 = (s5 is not None
             and s5[0] == hdr.sectionViewportPosition(i_com)
             and (s5[1] - s5[0]) == hdr.sectionSize(i_com)
             + hdr.sectionSize(i_avgcom))
    check("D4 horizontal SCROLL → span ikut viewport (lebar tetap)",
          ok_d4, f"x1={s5[0] if s5 else '-'} w={s5[1] - s5[0] if s5 else '-'}")
    sb.setValue(0)
    pump(40)

    # zoom 100 → 120 (band diskalakan; grup tetap benar)
    _pct0 = win._zoom.pct()
    win._zoom.set_level(120)
    pump(200)
    r6 = span_ok("COM")
    band6 = hdr._band_px()
    check("D5 zoom 100→120 → tinggi band diskalakan font + span tetap",
          r6 is not None and r6[0]
          and hdr.height() == 2 * band6
          and current_font_px() > 0,
          f"h={hdr.height()} band={band6}")
    win._zoom.set_level(_pct0 if _pct0 else 100)
    pump(200)

    # ==============================================================
    # §E DATA & FORMULA TAK BERUBAH (parity vs build_popup_rows murni)
    # ==============================================================
    print("\n§E Data popup == build_popup_rows murni (formula utuh):")
    from src.business.deviasi_popup_rows import build_popup_rows as _bpr
    rows_murni = _bpr(pf, "Kopi ABC", "1041.MLGPAR", satuan="GR", h=10)
    dfg = model.dataframe
    cols12 = DeviasiDetailDialog._POPUP_COLS

    def _norm(v):
        s = "" if v is None else str(v)
        try:
            f = float(str(s).replace(",", "."))
            return round(f, 6)
        except (TypeError, ValueError):
            return s

    a = sorted(tuple(_norm(r[c]) for c in cols12)
               for _i, r in rows_murni.iterrows())
    b = sorted(tuple(_norm(r[c]) for c in cols12)
               for _i, r in dfg.iterrows())
    check("E1 SEMUA 12 kolom popup IDENTIK build_popup_rows murni "
          "(UI baru tidak menyentuh data)",
          a == b, f"{len(b)} baris")

    h_rows = dfg[dfg["Avg COM"].astype(str).str.strip().ne("")]
    nonh = dfg[dfg["Tanggal"].astype(str).str.strip() != "10"]
    check("E2 Avg COM TERISI HANYA di baris H (tgl 10) — baris lain "
          "kosong (aturan existing utuh)",
          len(h_rows) == 1 and str(h_rows.iloc[0]["Tanggal"]) == "10"
          and all(str(v).strip() == ""
                  for v in nonh["Avg COM"].tolist()),
          f"baris-avg={h_rows['Tanggal'].tolist()}")
    h_rows_a = dfg[dfg["Avg ACR"].astype(str).str.strip().ne("")]
    check("E3 Avg ACR TERISI HANYA di baris H",
          len(h_rows_a) == 1 and str(h_rows_a.iloc[0]["Tanggal"]) == "10")

    com_map = {str(r["Tanggal"]): _norm(r["COM"])
               for _i, r in rows_murni.iterrows()}
    check("E4 COM HARIAN tidak berubah (rumus so_prev+IN−BK−SO: "
          "com(1)=SA(1)−SO(1)=10 · com(3)=SO(2)+IN(3)−SO(3)=30 — sel "
          "terpisah dari Avg)",
          _norm(com_map.get("1")) == 10 and _norm(com_map.get("3")) == 30
          and _norm(dfg[dfg["Tanggal"].astype(str) == "1"]
                    .iloc[0]["COM"]) == 10,
          f"com1={com_map.get('1')} com3={com_map.get('3')}")
    acr_vals = {_norm(r["ACR"]) for _i, r in rows_murni.iterrows()
                if str(r["ACR"]).strip()}
    check("E5 ACR HARIAN tidak berubah (fixture 20 semua tanggal)",
          acr_vals == {20}, f"acr={sorted(acr_vals)}")

    fn_bg = model._row_colors_fn
    rec_h = {"Tanggal": "10"}
    rec_non = {"Tanggal": "3"}
    bg_h = fn_bg(rec_h) if fn_bg else None
    bg_non = fn_bg(rec_non) if fn_bg else None
    check("E6 highlight baris H tetap (bg amber HIGHLIGHT_BG; non-H "
          "polos)",
          fn_bg is not None and bg_h and bg_h[1] == HIGHLIGHT_BG
          and (bg_non is None or bg_non[1] is None),
          f"H={bg_h} non-H={bg_non}")

    # mark_tgl ⚑ + bg kuat (jalur Radar ke popup)
    dlg2 = show_deviasi_popup_qt(win, pf, "Kopi ABC", "1041.MLGPAR",
                                 satuan="GR", h=10, mark_tgl=5)
    pump(60)
    dfg2 = dlg2._table.model_().dataframe
    flag_rows = dfg2[dfg2["Tanggal"].astype(str).str.startswith("⚑")]
    rec_f = {"Tanggal": "⚑ 5"}
    bg_f = dlg2._table.model_()._row_colors_fn(rec_f)
    check("E7 penanda ⚑ tanggal shift (mark_tgl dari Radar) tetap: "
          "prefiks tampil + bg #FDE68A",
          len(flag_rows) == 1 and str(flag_rows.iloc[0]["Tanggal"]) \
          == "⚑ 5" and bg_f and bg_f[1] == "#FDE68A",
          f"flag={flag_rows['Tanggal'].tolist()} bg={bg_f}")

    nom_row = dfg[dfg["Tanggal"].astype(str).str.strip() == "5"]
    check("E8 Nomor & Nomor PO tetap di kolom yang benar (data 4.IN "
          "tgl 5; urutan baru: index-10 Nomor · index-11 Nomor PO)",
          cols.index("Nomor") == 10 and cols.index("Nomor PO") == 11
          and len(nom_row) == 1
          and str(nom_row.iloc[0]["Nomor"]) == "RI.2026.12.0001"
          and str(nom_row.iloc[0]["Nomor PO"]) == "PO.2026.12.00440",
          f"Nomor={nom_row.iloc[0]['Nomor'] if len(nom_row) else '-'}")

    # ==============================================================
    # §F GR & PCS SERAGAM + REUSE DIALOG
    # ==============================================================
    print("\n§F GR/PCS seragam + popup dibuka berkali-kali:")
    dlg3 = show_deviasi_popup_qt(win, pf, "Teh Melati", "1041.SBYKET",
                                 satuan="GR", h=10)
    pump(60)
    r_f1 = span_ok("COM")
    check("F1 popup dibuka utk pasangan LAIN → judul berganti + span "
          "grup tetap benar (dialog reused)",
          "Teh Melati" in dlg3.windowTitle() and dlg3 is dlg
          and r_f1 is not None and r_f1[0],
          f"title={dlg3.windowTitle()!r}")
    # jalur PCS — popup sama (dialog shared), header grup otomatis
    dlg4 = show_deviasi_popup_qt(win, pf, "Gula Pasir", "1041.MLGPAR",
                                satuan="PCS", h=10)
    pump(60)
    cols_pcs = [dlg4._table.model_().column_name(i)
                for i in range(dlg4._table.model_().columnCount())]
    check("F2 jalur PCS: popup SAMA (shared) — 12 kolom + grup "
          "terpasang otomatis (tanpa perbedaan desain GR/PCS)",
          dlg4 is dlg and cols_pcs == cols
          and dlg4._gheader is hdr,
          f"cols={len(cols_pcs)}")

    # ==============================================================
    # §G RADAR — TOOLTIP DIHAPUS TOTAL
    # ==============================================================
    print("\n§G Radar — seluruh tooltip dihapus:")
    check("G1 modul radar TIDAK lagi mengimpor install_iid_tooltip "
          "(mekanisme pemasangan dibongkar)",
          not hasattr(rad_mod, "install_iid_tooltip"))

    # judul radar (icon_header dulu ber-tooltip kriteria deteksi)
    title_lbls = [w for w in rad.findChildren(QLabel)
                  if "Radar Anomali" in w.text()]
    check("G2 tooltip JUDUL Radar kosong (dulu menjelaskan kriteria "
          "deteksi)",
          len(title_lbls) == 1 and not title_lbls[0].toolTip(),
          f"tooltip={title_lbls[0].toolTip()[:40]!r}" if title_lbls
          else "label tak ditemukan")
    vp = rad._table.viewport()
    hdr_r = rad._table.horizontalHeader()
    check("G3 viewport & header tabel radar tanpa tooltip",
          not vp.toolTip() and not hdr_r.toolTip(),
          f"vp={vp.toolTip()[:40]!r} hdr={hdr_r.toolTip()[:40]!r}")

    # QHelpEvent ToolTip pada BARIS TIDAK menampilkan apa pun
    idx0 = rad._table.model().index(0, 1)
    rect0 = rad._table.visualRect(idx0)
    gp = rad._table.viewport().mapToGlobal(rect0.center())
    QToolTip.showText(gp, "")          # reset state tooltip global
    ev = QHelpEvent(QEvent.Type.ToolTip, rect0.center(), gp)
    QApplication.sendEvent(vp, ev)
    pump(80)
    check("G4 hover BARIS (QHelpEvent ToolTip nyata) → TIDAK ada "
          "tooltip muncul (dulu bukti lengkap per baris)",
          not QToolTip.text().strip(),
          f"tip={QToolTip.text()[:50]!r}")

    foot_txt = rad._footer.text()
    check("G5 footer TANPA instruksi 'hover = bukti lengkap'",
          "hover" not in foot_txt.lower() and foot_txt.strip() != "",
          f"footer={foot_txt!r}")

    # ==============================================================
    # §H FUNGSI RADAR TETAP UTUH
    # ==============================================================
    print("\n§H Fungsi Radar tetap utuh (interaksi tak rusak):")
    # H1 double-click → popup Detail (jalur signal nyata)
    iid0 = str(rad._table.model_().dataframe["__iid"].iat[0])
    row0 = rad._row_of_iid[iid0]
    before_title = dlg.windowTitle()
    rad._table.double_clicked.emit({"__iid": iid0})
    pump(120)
    new_title = dlg.windowTitle()
    resto_pair = str(row0["rec"].get("resto", ""))
    check("H1 double-click baris radar → popup Detail terbuka utk "
          "pasangan baris",
          dlg.isVisible() and new_title != before_title
          and resto_pair.split(".")[-1] in new_title,
          f"title={new_title!r}")

    # H2 context menu → navigasi ke Deviasi GR (QMenu dipatch spy)
    class _MenuSpy:
        acts: ClassVar[list] = []   # spy test — mutasi antar-instance disengaja

        def __init__(self, parent=None):
            self._a = []

        def addAction(self, text):
            class _A:
                def __init__(s, t):
                    s.text = t
            a = _A(str(text))
            self._a.append(a)
            _MenuSpy.acts.append(a.text)
            return a

        def exec(self, *a, **k):
            return self._a[0] if self._a else None

        def deleteLater(self):
            pass

    import PySide6.QtWidgets as _QW
    _real_menu = _QW.QMenu
    _QW.QMenu = _MenuSpy
    try:
        rad._on_context_menu(rect0.center())
        pump(60)
    finally:
        _QW.QMenu = _real_menu
    ok_h2 = (any("Buka di Deviasi GR" in t for t in _MenuSpy.acts)
             and win._tabs.currentWidget() is win._views["dev_gr"])
    check("H2 klik-kanan (context menu) → menu deep-link + navigasi "
          "ke tab Deviasi GR jalan (exec non-blocking spy)",
          ok_h2, f"menu={_MenuSpy.acts[:2]}")

    # H3 filter kategori radar masih jalan
    win._go_tab("radar")
    wait_view(rad)
    kat_items = [rad._cb_kategori.itemData(i)
                 for i in range(rad._cb_kategori.count())]
    kat_pick = next((k for k in kat_items
                     if k not in (None, "(Tanpa Kategori)")), None)
    if kat_pick is None:
        skip("H3/H4 kategori & header radar", "fixture tanpa kategori")
    else:
        rad._cb_kategori.setCurrentIndex(
            rad._cb_kategori.findData(kat_pick))
        wait_view(rad)
        check("H3 filter kategori radar tetap berfungsi",
              rad._kategori_sel == kat_pick, f"sel={rad._kategori_sel!r}")
        # H4 filter header ⧩ radar tetap berfungsi (popup nyata)
        df_r = rad._table.model_().dataframe
        resto_pick = str(df_r["Resto"].iat[0])
        rad._on_header_filter("Resto", [resto_pick])
        pump(60)
        df_r2 = rad._table.model_().dataframe
        ok_h4 = (len(df_r2) > 0
                 and set(df_r2["Resto"].astype(str)) == {resto_pick})
        check("H4 filter header ⧩ radar tetap berfungsi (baris "
              "tersaring resto)", ok_h4,
              f"{len(df_r2)} baris resto={set(df_r2['Resto'] if len(df_r2) else [])}")
        rad._reset_filter()
        pump(60)

    # H5 Follow Up ✓ radar tetap jalan (centang → store nambah)
    store = win.ctx.followup_store
    n0 = len(store)
    m = rad._table.model_()
    col_ck = list(m.dataframe.columns).index("✓")
    m.setData(m.index(0, col_ck), Qt.CheckState.Checked,
              Qt.ItemDataRole.CheckStateRole)
    pump(150)
    check("H5 Follow Up ✓ radar tetap berfungsi (store bertambah)",
          len(store) == n0 + 1, f"store={len(store)} (pra={n0})")

    # H6 warna penyebab + heatmap rasio tetap terpasang
    fn_row = m._row_colors_fn
    ok_h6 = (fn_row is not None
             and getattr(rad, "_rows_shown", None))
    # heat fn via model attribute name berbeda — cek lewat set_heat_map
    # efek: panggil fn rasio utk nilai tinggi → warna non-None
    heat_probe = None
    for attr in ("_heat_map_fn", "_heat_fn", "_heat"):
        heat_probe = getattr(m, attr, None)
        if callable(heat_probe):
            break
    heat_val = heat_probe(99.0, "Rasio") if callable(heat_probe) else None
    check("H6 warna penyebab (row colors) + heatmap Rasio tetap "
          "terpasang",
          ok_h6 and heat_val is not None,
          f"row_fn={fn_row is not None} heat={heat_val}")

    # ==============================================================
    # §I SCREENSHOT VISUAL + VERIFIKASI PIXEL (dokumentasi PR — E)
    # ==============================================================
    print("\n§I Screenshot visual + verifikasi pixel grouped header:")
    import json
    try:
        out_dir = Path(PROJECT_ROOT) / ".." / "docs"
        out_dir = out_dir.resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        dlg.show()
        dlg.resize(1080, 560)
        pump(150)
        # geometri RUNTIME (deterministik di font/OS apapun — dipakai
        # verifikasi pixel bukan konstanta hardcode). KONVERSI koordinat:
        # group_span = koordinat VIEWPORT header; screenshot = koordinat
        # DIALOG → map viewport header ke dlg sekali (offset hx/hy).
        _org = hdr.viewport().mapTo(dlg, QPoint(0, 0))
        hx, hy = _org.x(), _org.y()
        span_com = hdr.group_span("COM")
        span_acr = hdr.group_span("ACR")
        geom = {"hx": hx, "hy": hy,
                "hdr_h": hdr.height(), "band": hdr._band_px(),
                "span_com": [span_com[0] + hx, span_com[1] + hx],
                "span_acr": [span_acr[0] + hx, span_acr[1] + hx],
                "dlg_size": [dlg.width(), dlg.height()]}
        (out_dir / "popup_grouped_header_geom_v32363.json").write_text(
            json.dumps(geom, indent=1), encoding="utf-8")
        pix = dlg.grab()
        p_png = out_dir / "popup_grouped_header_v32363.png"
        pix.save(str(p_png))
        img = pix.toImage()

        def _is_border(c) -> bool:
            # tolerance KETAT: garis pemisah murni #e2e8f0 — anti-alias
            # teks (#0f172a→#f8fafc) & border VERTIKAL seksi tak boleh
            # ikut terhitung (verifikasi pakai run HORIZONTAL kontinu).
            return (abs(c.red() - 226) < 12
                    and abs(c.green() - 232) < 12
                    and abs(c.blue() - 240) < 12)

        def _run_frac(y: int, x0: int, x1: int) -> float:
            """Run HORIZONTAL pixel border terpanjang / lebar window.

            Garis pemisah grup = run kontinu hampir penuh window;
            border VERTIKAL seksi hanya 1-2px lebar per tabrakan;
            anti-alias teks membentuk run pendek per glyph."""
            x0, x1 = max(0, x0), min(img.width() - 1, x1)
            best = run = 0
            for x in range(x0, x1 + 1):
                if _is_border(img.pixelColor(x, y)):
                    run += 1
                    best = max(best, run)
                else:
                    run = 0
            return (best / (x1 - x0 + 1)) if x1 >= x0 else 0.0

        # 1) pemisah band atas↔bawah HANYA di span grup (y = hy+band-1)
        y_sep = hy + geom["band"] - 1
        f_com = max(_run_frac(y, span_com[0] + 4 + hx,
                              span_com[1] - 4 + hx)
                    for y in (y_sep - 1, y_sep, y_sep + 1))
        f_acr = max(_run_frac(y, span_acr[0] + 4 + hx,
                              span_acr[1] - 4 + hx)
                    for y in (y_sep - 1, y_sep, y_sep + 1))
        # strip non-grup (Tanggal..Deviasi, kiri span COM) di koordinat dlg
        f_left = max(_run_frac(y, hx + 2, span_com[0] - 6 + hx)
                     for y in (y_sep - 1, y_sep, y_sep + 1))
        check("I1 pemisah band atas↔bawah HADIR di span COM & ACR "
              "(dan HANYA di sana — kolom non-grup polos)",
              f_com > 0.7 and f_acr > 0.7 and f_left < 0.3,
              f"COM={f_com:.2f} ACR={f_acr:.2f} non-grup={f_left:.2f} "
              f"y_sep={y_sep}")

        # 2) label INDUK 'COM'/'ACR' di band ATAS + label ANAK di band
        #    BAWAH (pixel teks gelap per band)
        def _ink_count(y0, y1, x0, x1) -> int:
            n = 0
            for y in range(y0, y1):
                for x in range(x0, x1, 2):
                    c = img.pixelColor(x, y)
                    if c.red() < 100 and c.green() < 100:
                        n += 1
            return n

        b_top = (hy + 2, y_sep - 2)
        b_bot = (y_sep + 2, hy + geom["hdr_h"] - 2)
        ink_parent_com = _ink_count(b_top[0], b_top[1],
                                   span_com[0] + hx, span_com[1] + hx)
        ink_child_com = _ink_count(b_bot[0], b_bot[1],
                                   span_com[0] + hx, span_com[1] + hx)
        ink_parent_acr = _ink_count(b_top[0], b_top[1],
                                    span_acr[0] + hx, span_acr[1] + hx)
        ink_child_acr = _ink_count(b_bot[0], b_bot[1],
                                   span_acr[0] + hx, span_acr[1] + hx)
        check("I2 teks induk COM/ACR band ATAS + teks anak COM/Avg COM/"
              "ACR/Avg ACR band BAWAH",
              ink_parent_com > 8 and ink_child_com > 8
              and ink_parent_acr > 8 and ink_child_acr > 8,
              f"atasCOM={ink_parent_com} bawahCOM={ink_child_com} "
              f"atasACR={ink_parent_acr} bawahACR={ink_child_acr}")

        non_blank = False
        for y in range(0, img.height(), max(1, img.height() // 40)):
            for x in range(0, img.width(), max(1, img.width() // 40)):
                c = img.pixelColor(x, y)
                if c and (c.red() < 245 or c.green() < 245
                          or c.blue() < 245):
                    non_blank = True
                    break
            if non_blank:
                break
        check("I3 screenshot popup TERSIMPAN + non-blank "
              f"({p_png.name})",
              p_png.exists() and p_png.stat().st_size > 5000
              and non_blank,
              f"{p_png.stat().st_size if p_png.exists() else 0} bytes")
        pix_r = rad.grab()
        r_png = out_dir / "radar_no_tooltip_v32363.png"
        pix_r.save(str(r_png))
        check("I4 screenshot radar tersimpan",
              r_png.exists() and r_png.stat().st_size > 5000)
    except Exception as e:  # best-effort dokumentasi
        skip("§I screenshot", f"grab gagal: {e}")

    # ==============================================================
    # §J CLEANUP
    # ==============================================================
    print("\n§J Cleanup:")
    try:
        dlg.close()
        win.close()
        check("J1 popup + window close bersih", True)
    except Exception as e:  # harness lapor, bukan crash
        check("J1 close bersih", False, f"{e}")

    print("=" * 64)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL · {_SKIP} SKIP")
    print("=" * 64)
    if _FAIL == 0:
        print("  SEMUA CEK GROUPED HEADER + RADAR NO-TOOLTIP LULUS ✔")
    return 0 if _FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
