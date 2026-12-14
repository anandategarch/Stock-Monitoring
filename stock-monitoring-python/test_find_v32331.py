"""test_find_v32331.py — REGRESSION SUITE v3.23.31.

Permintaan user:
  "AUDIT DAN PERBAIKI FITUR FIND / CARI — Stock Monitoring v3.23.31"
  (audit menyeluruh fitur Find UI produksi PySide6: bug kritis
  separator, navigasi, popup, Ctrl+F, stale matches, batas 5000,
  performa, highlight — tanpa merusak fitur lain).

Gate permanen supaya kontrak baru tidak terulang mundur (20 skenario
tabel audit user + performa):

§A  KEBENARAN SCAN (model + display-row) — tabel biasa: SEMUA match
    ditemukan (jumlah == perhitungan langsung atas display rows);
    tabel ber-separator: rowCount == len(df)+n_sep, jumlah match ==
    ekspektasi PENUH (kode lama range(len(df)) MEMOTONG data akhir —
    dibuktikan angka); data PALING AKHIR tetap ditemukan; indeks
    hasil menunjuk sel yang BENAR; kolom tersembunyi tak ikut.
§B  NAVIGASI & KONTROL POPUP — Enter = berikutnya; Shift+Enter =
    sebelumnya (eventFilter — returnPressed tak bawa modifier); wrap
    dua arah (terakhir→pertama, pertama→terakhir); Escape & ✕ tutup
    (highlight bersih, reopen normal); query dihapus → status +
    highlight bersih; tabel kosong → status informatif tanpa crash;
    0 hasil → "0 cocok".
§C  CTRL+F & SINGLE-INSTANCE — shortcut Ctrl+F terpasang SEKALI di
    MainWindow; Ctrl+F membuka popup tabel tab aktif; pivot dua-pane
    → KEDUA pane; nominal → sub-tab aktif; tab tanpa tabel → pesan
    status (no crash); popup dari tabel lain → popup lama TERTUTUP
    (satu popup aktif — _ACTIVE).
§D  INTEGRASI PRODUKSI (mock dataset) — Deviasi GR & PCS ber-separator:
    hasil PENUH termasuk data setelah separator terakhir (bukti:
    match di display row >= len(df) — wilayah yang tak pernah
    discan kode lama); pivot pane NAMA & MATRIKS; RESET data saat
    popup terbuka → hasil dibangun ulang (tanpa indeks lama);
    SORT saat popup terbuka → jumlah tetap benar + kursor mendarat
    di sel cocok + anchor bertahan; HIGHLIGHT semua hasil (bg
    orange hit/cur, non-match tak tersentuh, minus-merah FG utuh).
§E  BATAS HASIL — cap per-tabel transparan ("N+ cocok — dibatasi");
    Enter di akhir MEMUAT LANJUTAN; tabel-2 TETAP discan walau
    tabel-1 kena batas (cap dikecilkan utk kecepatan uji).
§F  PERFORMA & DEBOUNCE — ketik cepat → hanya hasil query FINAL;
    scan lama tak menimpa query baru (generation guard); tabel
    besar 20.000×10: waktu scan pertama & ulang DICATAT (ukuran
    data + waktu — bukti pengukuran, bukan klaim).

Isolasi: offscreen + DataTable unit + MainWindow mock pipeline (pola
test_sort_find_v32325 — satu sumber generator test_mock).
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

try:  # glvnd vendor utk sistem minimal (parity test_ui_qt bootstrap)
    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()
except Exception:
    pass

import pandas as pd
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMainWindow

from src.ui_qt.theme import FIND_CUR_BG, FIND_HIT_BG, NEG_FG
from src.ui_qt.widgets import (
    DataTable,
    TableFindPopup,
    open_table_find,
)

_PASS = 0
_FAIL = 0
_FAILS: list[str] = []
_SKIP = 0


def check(desc: str, ok: bool, detail: str = "") -> bool:
    global _PASS, _FAIL
    mark = "PASS" if ok else "FAIL"
    print(f"  [{mark}] {desc}" + (f"  ({detail})" if detail else ""))
    if ok:
        _PASS += 1
    else:
        _FAIL += 1
        _FAILS.append(desc)
    return ok


def skip(desc: str, why: str = "") -> None:
    global _SKIP
    print(f"  [SKIP] {desc}" + (f"  ({why})" if why else ""))
    _SKIP += 1


def make_pump(app):
    def pump(n: int = 14, ms: float = 20.0) -> None:
        for _ in range(n):
            app.processEvents()
            time.sleep(ms / 1000.0)
    return pump


def expected_matches(tables, q: str) -> int:
    """Ekspektasi pencarian dihitung LANGSUNG atas display rows —
    ground truth independen dr implementasi popup."""
    n = 0
    for t in (tables if isinstance(tables, (list, tuple)) else [tables]):
        m = t.model_()
        for r in range(m.rowCount()):
            if m.is_separator(r):
                continue
            for c in range(m.columnCount()):
                if t.isColumnHidden(c):
                    continue
                if q in m.text_at(r, c).lower():
                    n += 1
    return n


def old_code_matches(table, q: str) -> int:
    """Jumlah yang AKAN ditemukan KODE LAMA (range(len(df)) — baris
    sumber dipakai sebagai batas display row)."""
    m = table.model_()
    n = 0
    for r in range(len(m.dataframe)):
        if m.is_separator(r):
            continue
        for c in range(m.columnCount()):
            if table.isColumnHidden(c):
                continue
            if q in m.text_at(r, c).lower():
                n += 1
    return n


def search(popup, q: str, pump, n: int = 14) -> None:
    """Ketik query ke popup + tunggu debounce 160 ms selesai."""
    popup._edit.setText(q)
    pump(n)


def wait_scan(popup, app, timeout: float = 60.0) -> bool:
    """Pump event loop sampai scan chunked selesai (debounce + chunk
    timer keduanya tidak aktif) — pengukuran waktu jujur."""
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < timeout:
        app.processEvents()
        if not (popup._debounce.isActive() or popup._chunk.isActive()):
            return True
        time.sleep(0.005)
    return False


def ctrl_f(win, pump) -> None:
    """Tekan Ctrl+F nyata (keyboard) pada MainWindow."""
    QTest.keyClick(win, Qt.Key.Key_F,
                   Qt.KeyboardModifier.ControlModifier)
    pump(6)


def close_popup(popup, pump) -> None:
    """Tutup popup + tunggu — supaya shortcut Ctrl+F MainWindow aktif
    lagi (popup Tool window mencuri fokus window saat terbuka)."""
    try:
        popup.close()
    except RuntimeError:
        pass
    pump(3)


def close_active_popup(pump) -> None:
    """Tutup popup AKTIF (single-active global — cukup satu) + tunggu,
    supaya shortcut Ctrl+F MainWindow aktif lagi (popup Tool window
    memegang fokus window selama terbuka)."""
    p = TableFindPopup._ACTIVE
    if p is not None:
        close_popup(p, pump)


def find_popup_btn(popup, text: str):
    from PySide6.QtWidgets import QPushButton
    for b in popup.findChildren(QPushButton):
        if b.text() == text:
            return b
    return None


def _sep_df() -> pd.DataFrame:
    """12 baris sumber · 3 grup nama · separator antar grup → 14 baris
    tampilan. Grup TERAKHIR (GAMA) hidup di display row >= len(df)
    (wilayah yang TAK PERNAH discan kode lama)."""
    rows = []
    for name in ("ALFA", "BETA", "GAMA"):
        for i in range(4):
            rows.append({"Nama": name, "Val": f"{name.lower()}-{i}",
                         "Num": i})
    return pd.DataFrame(rows)


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv[:1])

    print("=" * 64)
    print("  TEST AUDIT & PERBAIKAN FIND/CARI (v3.23.31)")
    print("=" * 64)

    from src.main import run_pipeline
    from src.ui_qt.app import MainWindow
    from src.ui_qt.theme import QSS
    from test_ui_qt import _build_mock_dataset

    app.setStyleSheet(QSS)
    pump = make_pump(app)

    # ============================================================
    print("\n[§A] Kebenaran scan — display rows, separator, tail, hidden")
    # ============================================================
    host = QMainWindow()
    host.resize(1000, 600)

    # A1 — tabel biasa (tanpa separator)
    t1 = DataTable()
    host.setCentralWidget(t1)
    t1.set_dataframe(pd.DataFrame({
        "Buah": ["MANGGA", "JERUK", "APEL", "mangga muda"],
        "Harga": [100, 200, 150, 175],
    }))
    host.show(); pump(4)
    p1 = open_table_find(t1)
    search(p1, "mangga", pump)
    exp = expected_matches(t1, "mangga")
    ok = len(p1._matches) == exp and exp == 2
    check("A1: tabel biasa — SEMUA cocok ditemukan "
          "(jumlah == ekspektasi display rows)",
          ok, f"n={len(p1._matches)} expected={exp}")

    # A2 — tabel ber-separator: hasil PENUH (bukti pemotongan kode lama)
    t2 = DataTable()
    host.setCentralWidget(t2)
    t2.set_dataframe(_sep_df())
    t2.model_().set_group_separators("Nama")
    t2.model_().set_row_key_column("Val")   # parity __iid produksi
    pump(4)
    m2 = t2.model_()
    n_sep = len(m2._sep_rows)
    ok_rc = m2.rowCount() == len(m2.dataframe) + n_sep and n_sep == 2
    check("A2a: rowCount == len(df)+separator (2 grup) — mapping aktif",
          ok_rc,
          f"rowCount={m2.rowCount()} len(df)={len(m2.dataframe)} "
          f"sep={n_sep}")
    p2 = open_table_find(t2)
    search(p2, "gama", pump)
    exp = expected_matches(t2, "gama")
    old = old_code_matches(t2, "gama")
    ok = len(p2._matches) == exp and old < exp
    check("A2b: tabel ber-separator — hasil PENUH; kode lama MEMOTONG "
          f"(baru={len(p2._matches)} == expected={exp}; "
          f"lama-hanya={old})",
          ok, f"matches={len(p2._matches)} expected={exp} old={old}")
    beyond = [idx.row() for _t, idx in p2._matches
              if idx.row() >= len(m2.dataframe)]
    check("A2c: match ditemukan DI LUAR jangkauan kode lama "
          "(display row >= len(df) — data akhir tabel)",
          len(beyond) > 0, f"beyond-rows={sorted(set(beyond))}")

    # A3 — data PALING AKHIR tetap ditemukan
    last_disp = m2.rowCount() - 1
    q_tail = str(m2.text_at(last_disp, 1))       # "gama-3"
    search(p2, q_tail, pump)
    exp = expected_matches(t2, q_tail)
    rows_found = {idx.row() for _t, idx in p2._matches}
    check("A3: baris data PALING AKHIR ditemukan "
          "(query dari baris tampilan terakhir)",
          len(p2._matches) == exp and last_disp in rows_found,
          f"q={q_tail!r} n={len(p2._matches)} expected={exp} "
          f"rows={sorted(rows_found)} last={last_disp}")

    # A4 — indeks hasil menunjuk sel yang BENAR
    bad = 0
    for tbl, idx in p2._matches:
        txt = tbl.model_().text_at(idx.row(), idx.column()).lower()
        if q_tail not in txt or not idx.isValid():
            bad += 1
    check("A4: SEMUA indeks hasil valid + menunjuk sel yang memang "
          "berisi query", bad == 0, f"bad={bad}/{len(p2._matches)}")

    # A5 — kolom tersembunyi tak ikut dicari
    t2.setColumnHidden(2, True)   # kolom Num
    p2._edit.setText("")
    p2._edit.setText("3")
    pump()
    exp = expected_matches(t2, "3")
    check("A5: kolom tersembunyi TIDAK ikut pencarian",
          len(p2._matches) == exp and exp >= 1,
          f"n={len(p2._matches)} expected={exp} (kolom Num hidden)")
    t2.setColumnHidden(2, False)

    # ============================================================
    print("\n[§B] Navigasi & kontrol popup — Enter/Shift+Enter/wrap/"
          "Esc/✕/clear/kosong")
    # ============================================================
    p2._edit.setText("")
    p2._edit.setText("alfa")
    pump()
    n_alfa = len(p2._matches)          # 8: 4 baris × 2 sel (Nama+Val)
    pos0 = p2._pos
    # B1 — Enter = berikutnya
    QTest.keyClick(p2._edit, Qt.Key.Key_Return)
    check("B1: Enter → hasil BERIKUTNYA (posisi maju)",
          p2._pos == pos0 + 1,
          f"pos {pos0}→{p2._pos} n={n_alfa}")
    # B2 — Shift+Enter = sebelumnya
    QTest.keyClick(p2._edit, Qt.Key.Key_Return,
                   Qt.KeyboardModifier.ShiftModifier)
    check("B2: Shift+Enter → hasil SEBELUMNYA (mundur)",
          p2._pos == pos0,
          f"pos kembali {p2._pos} (label={p2._lbl.text()!r})")
    # B3 — wrap terakhir → pertama
    p2._pos = len(p2._matches) - 1
    p2._show_current()
    QTest.keyClick(p2._edit, Qt.Key.Key_Return)
    check("B3: Enter di hasil TERAKHIR → wrap ke hasil PERTAMA",
          p2._pos == 0, f"pos={p2._pos} label={p2._lbl.text()!r}")
    # B4 — wrap pertama → terakhir (Shift+Enter)
    QTest.keyClick(p2._edit, Qt.Key.Key_Return,
                   Qt.KeyboardModifier.ShiftModifier)
    check("B4: Shift+Enter di hasil PERTAMA → wrap ke TERAKHIR",
          p2._pos == len(p2._matches) - 1,
          f"pos={p2._pos} label={p2._lbl.text()!r}")
    # status posisi jelas
    check("B4b: status posisi ditampilkan jelas (i/N cocok)",
          p2._lbl.text() == f"{p2._pos + 1}/{len(p2._matches)} cocok",
          f"label={p2._lbl.text()!r}")

    # B5 — Escape menutup + highlight bersih + reopen normal
    hits_before = t2.model_().find_highlight()[0]
    QTest.keyClick(p2._edit, Qt.Key.Key_Escape)
    pump(3)
    hits_after, cur_after = t2.model_().find_highlight()
    check("B5a: Escape → popup TERTUTUP",
          not p2.isVisible())
    check("B5b: Escape → highlight DIBERSIHKAN "
          f"(sebelum={len(hits_before)} sesudah={len(hits_after)})",
          len(hits_before) > 0 and not hits_after and cur_after is None)
    again = open_table_find(t2)
    check("B5c: popup bisa DIBUKA ULANG normal (objek sama, reuse)",
          again is p2 and p2.isVisible() and not p2.isModal())

    # B6 — tombol ✕ menutup
    p2._edit.setText("beta"); pump()
    btn_close = find_popup_btn(p2, "✕")
    ok = btn_close is not None
    if ok:
        btn_close.click(); pump(3)
        ok = not p2.isVisible()
    check("B6: klik tombol ✕ → popup tertutup", ok,
          f"btn={'ada' if btn_close else 'TIDAK ADA'} "
          f"visible={p2.isVisible()}")

    # B7 — query dihapus → status + highlight dibersihkan
    open_table_find(t2)
    p2._edit.setText("gama"); pump()
    ok_hl = len(t2.model_().find_highlight()[0]) > 0
    p2._edit.setText(""); pump(3)
    hits, cur = t2.model_().find_highlight()
    check("B7: query dihapus → SEMUA status & penanda hasil bersih",
          ok_hl and p2._lbl.text() == "" and not hits
          and cur is None and not p2._matches,
          f"label={p2._lbl.text()!r} hits={len(hits)} "
          f"matches={len(p2._matches)}")

    # B8 — tabel kosong: informatif, no crash
    t_empty = DataTable()
    t_empty.set_dataframe(pd.DataFrame({"A": [], "B": []}))
    p_e = open_table_find(t_empty)
    p_e._edit.setText("apa"); pump()
    check("B8: tabel KOSONG — no crash + status informatif",
          len(p_e._matches) == 0
          and "kosong" in p_e._lbl.text().lower(),
          f"label={p_e._lbl.text()!r}")
    # B9 — tidak ada hasil
    p2._edit.setText("zzz-tidak-ada"); pump()
    check("B9: tanpa hasil → status '0 cocok' jujur",
          len(p2._matches) == 0 and "0 cocok" in p2._lbl.text(),
          f"label={p2._lbl.text()!r}")

    # ============================================================
    print("\n[§C] Ctrl+F global & single-instance (MainWindow)")
    # ============================================================
    from PySide6.QtGui import QShortcut
    win = MainWindow()
    win.show()
    win.resize(1600, 900)
    pump(30)

    import tempfile as _tf
    with _tf.TemporaryDirectory() as td:
        cfg = _build_mock_dataset(Path(td))
        app1, po, ind, aud = run_pipeline(config_path=str(cfg),
                                          verbose=False)
    if app1 is None or not len(app1):
        check("C0: dataset mock terisi (append1)", False, "pipeline None")
        return _summary()
    win.ctx.set_dataset(app1, po, ind, aud)
    pump(120)
    check("C0: dataset mock terisi (append1)", True, f"{len(app1)} baris")

    def go(key: str) -> None:
        win._go_tab(key)
        pump(40, 25)

    # C1 — shortcut terpasang SEKALI di MainWindow
    seqs = [s.key().toString() for s in win.findChildren(QShortcut)]
    n_ctrlf = sum(1 for s in seqs if s.lower() == "ctrl+f")
    check("C1: shortcut Ctrl+F terpasang TEPAT SEKALI di MainWindow "
          "(tanpa koneksi ganda)",
          n_ctrlf == 1, f"n={n_ctrlf} seqs={seqs}")

    # C2 — Ctrl+F membuka popup utk tabel tab aktif (keyboard nyata)
    go("dev_gr")
    dg = win._views["dev_gr"]
    tbl_gr = dg._table
    ctrl_f(win, pump)
    fp = getattr(tbl_gr, "_find_popup", None)
    check("C2: tekan Ctrl+F (keyboard nyata) → popup terbuka di tabel "
          "tab AKTIF (deviasi GR)",
          fp is not None and fp.isVisible() and fp._table is tbl_gr
          and not fp.isModal(),
          f"popup={fp is not None} visible={fp.isVisible() if fp else '-'}")
    close_active_popup(pump)   # popup Tool window memegang fokus — tutup

    # C3 — pivot dua-pane: Ctrl+F menargetkan KEDUA pane
    go("pivot")
    pv = win._views["pivot"]
    ctrl_f(win, pump)
    fpv = getattr(pv._tbl_name, "_find_popup", None)
    n_panes = len(fpv._tables) if fpv else 0
    check("C3: Ctrl+F di tab pivot → pencarian mencakup DUA pane "
          "(nama + matriks)",
          fpv is not None and fpv._tables == [pv._tbl_name, pv._tbl_main]
          and fpv.isVisible(),
          f"n_panes={n_panes}")
    close_active_popup(pump)

    # C4 — nominal: sub-tab AKTIF
    go("nominal")
    nm = win._views["nominal"]
    ctrl_f(win, pump)
    page_tbl = nm._tabs.currentWidget().findChildren(DataTable)[0]
    fnm = getattr(page_tbl, "_find_popup", None)
    check("C4: Ctrl+F di Nominal → tabel SUB-TAB aktif ditargetkan",
          fnm is not None and fnm.isVisible()
          and page_tbl in fnm._tables,
          f"target_ok={page_tbl in (fnm._tables if fnm else [])}")
    close_active_popup(pump)

    # C5 — tab tanpa tabel (Proses): no crash + pesan status
    go("proses")
    try:
        ctrl_f(win, pump)
        ok5 = True
        detail5 = win._lbl_status.text()
    except Exception as exc:
        ok5, detail5 = False, repr(exc)
    check("C5: Ctrl+F di tab TANPA tabel → no crash + pesan status",
          ok5 and "tidak memiliki tabel" in detail5, f"status={detail5!r}")

    # C6 — popup dari tabel BERBEDA → hanya SATU popup aktif
    go("dev_pcs")
    dp = win._views["dev_pcs"]
    pa = open_table_find(tbl_gr)          # popup utk dev_gr
    pump(3)
    pb = open_table_find(dp._table)       # popup utk dev_pcs
    pump(3)
    ok = (pb is not pa and pb.isVisible() and not pa.isVisible()
          and TableFindPopup._ACTIVE is pb)
    check("C6: buka popup dari tabel LAIN → popup lama TERTUTUP, satu "
          "popup aktif (_ACTIVE)",
          ok,
          f"pa_visible={pa.isVisible()} pb_visible={pb.isVisible()} "
          f"active_is_pb={TableFindPopup._ACTIVE is pb}")

    # ============================================================
    print("\n[§D] Integrasi produksi — separator GR/PCS, pivot, reset, "
          "sort, highlight")
    # ============================================================
    # D1 — Deviasi GR (separator): hasil PENUH incl. data akhir.
    # Mock dataset dev_gr hanya 1 baris (tanpa grup ganda) → INJEKSI
    # dataset 3-grup ke tabel PRODUKSI (model asli: separator 'Nama
    # Barang' + zebra + formatter tetap terpasang), lalu PULIHKAN
    # data asli — jalur yang diuji = jalur produksi persis.
    go("dev_gr")
    mg = tbl_gr.model_()
    orig_df = mg.dataframe.copy()
    injected = not (mg.rowCount() >= 4 and mg._sep_rows)
    if injected:
        inj_rows = []
        for name in ("GULA INJECT-A", "GULA INJECT-B", "GULA INJECT-C"):
            for i in range(4):
                inj_rows.append({"Nama Barang": name,
                                 "Val": f"inj-{name[-1].lower()}-{i}"})
        tbl_gr.set_dataframe(pd.DataFrame(inj_rows))
        pump(8)
    mg = tbl_gr.model_()
    if mg.rowCount() == 0 or not mg._sep_rows:
        skip("D1: dev_gr tanpa separator (dataset mock)", f"rows={mg.rowCount()}")
    else:
        grp_col = mg._sep_col
        mdf = mg.dataframe
        last_grp = str(mdf[grp_col].iloc[-1])
        fp_gr = open_table_find(tbl_gr)
        search(fp_gr, last_grp.lower(), pump)
        exp = expected_matches(tbl_gr, last_grp.lower())
        old = old_code_matches(tbl_gr, last_grp.lower())
        beyond = [idx.row() for _t, idx in fp_gr._matches
                  if idx.row() >= len(mdf)]
        check("D1: Deviasi GR ber-separator — SEMUA data ditemukan "
              f"(baru={len(fp_gr._matches)} == expected={exp}; "
              f"kode-lama-hanya={old}; match di luar jangkauan lama="
              f"{len(beyond)})",
              len(fp_gr._matches) == exp and old < exp
              and len(beyond) > 0,
              f"sep-rows={len(mg._sep_rows)} "
              f"rowCount={mg.rowCount()} len(df)={len(mdf)}")

    # D2 — Deviasi PCS (separator): data mock asli (3 grup)
    go("dev_pcs")
    mp = dp._table.model_()
    if mp.rowCount() == 0 or not mp._sep_rows:
        skip("D2: dev_pcs kosong/tanpa separator (dataset mock)",
             f"rows={mp.rowCount()}")
    else:
        grp_col = mp._sep_col
        pdf = mp.dataframe
        last_grp = str(pdf[grp_col].iloc[-1])
        fp_pcs = open_table_find(dp._table)
        search(fp_pcs, last_grp.lower(), pump)
        exp = expected_matches(dp._table, last_grp.lower())
        old = old_code_matches(dp._table, last_grp.lower())
        beyond = [idx.row() for _t, idx in fp_pcs._matches
                  if idx.row() >= len(pdf)]
        check("D2: Deviasi PCS ber-separator — SEMUA data ditemukan "
              f"(baru={len(fp_pcs._matches)} == expected={exp}; "
              f"kode-lama-hanya={old}; beyond={len(beyond)})",
              len(fp_pcs._matches) == exp and old < exp
              and len(beyond) > 0,
              f"sep-rows={len(mp._sep_rows)} "
              f"rowCount={mp.rowCount()} len(df)={len(pdf)}")
    close_active_popup(pump)

    # D3/D4 — pivot pane NAMA & MATRIKS
    go("pivot")
    p_name, p_main = pv._tbl_name, pv._tbl_main
    ndf = p_name.model_().dataframe
    first_item = ""
    for c in ndf.columns:
        for v in ndf[c].tolist():
            if str(v).strip():
                first_item = str(v).strip()
                break
        if first_item:
            break
    fpv2 = open_table_find([p_name, p_main])
    search(fpv2, first_item.lower(), pump)
    src_panes = {id(t) for t, _ in fpv2._matches}
    check("D3: pivot pane NAMA — teks dari pane nama ditemukan",
          len(fpv2._matches) >= 1 and id(p_name) in src_panes,
          f"q={first_item!r} n={len(fpv2._matches)}")
    mm = p_main.model_()
    mdf2 = mm.dataframe
    main_txt = ""
    for c in range(len(mdf2.columns)):
        if p_main.isColumnHidden(c):
            continue
        for r in range(mm.rowCount()):
            s = str(mm.text_at(r, c)).strip()
            if s and s.lower() not in ("nan", "-"):
                main_txt = s
                break
        if main_txt:
            break
    ok_d4 = True
    if main_txt:
        fpv2._edit.setText("")
        search(fpv2, main_txt.lower(), pump)
        panes2 = {id(t) for t, _ in fpv2._matches}
        ok_d4 = (len(fpv2._matches) >= 1 and id(p_main) in panes2)
    check("D4: pivot pane MATRIKS — nilai matriks ditemukan",
          ok_d4, f"q={main_txt!r} n={len(fpv2._matches)}")
    close_active_popup(pump)

    # D5 — data di-RESET saat popup terbuka → hasil diperbarui
    go("dev_gr")
    mg = tbl_gr.model_()
    mdf = mg.dataframe
    grp_col = mg._sep_col
    last_grp = str(mdf[grp_col].iloc[-1])
    fp5 = open_table_find(tbl_gr)
    search(fp5, last_grp.lower(), pump)
    n_before = len(fp5._matches)
    # reset: buang grup TERAKHIR (baris yang dicari) dari data
    keep = mdf[mdf[grp_col].astype(str) != last_grp].copy()
    tbl_gr.set_dataframe(keep)
    pump(18)          # rescan debounce 250 ms
    n_after = len(fp5._matches)
    exp_after = expected_matches(tbl_gr, last_grp.lower())
    ok_stale = (n_before > 0 and n_after == exp_after)
    if ok_stale:
        # pulihkan data penuh → hasil kembali
        tbl_gr.set_dataframe(mdf.copy())
        pump(18)
        ok_stale = (len(fp5._matches)
                    == expected_matches(tbl_gr, last_grp.lower())
                    == n_before)
    else:
        tbl_gr.set_dataframe(mdf.copy()); pump(10)
    check("D5: data di-RESET saat popup terbuka → hasil DIPERBARUI "
          "dari data terbaru (indeks lama tak dipakai)",
          ok_stale,
          f"pra={n_before} pasca-reset={n_after} "
          f"(expected {exp_after}) pulih={len(fp5._matches)}")

    # D6 — SORT saat popup terbuka → navigasi tetap benar
    fp6 = open_table_find(tbl_gr)
    search(fp6, last_grp.lower(), pump)
    n_pre = len(fp6._matches)
    pos_pre = fp6._pos
    # sort kolom grup (Nama Barang) DESC — urutan display berubah total
    try:
        col_grp = list(mdf.columns).index(grp_col)
    except ValueError:
        col_grp = 0
    mg.sort(col_grp, Qt.SortOrder.DescendingOrder)
    pump(18)
    n_post = len(fp6._matches)
    cur = tbl_gr.currentIndex()
    ok_sort = (n_post == expected_matches(tbl_gr, last_grp.lower())
               == n_pre and cur.isValid())
    if ok_sort:
        txt = mg.text_at(cur.row(), cur.column()).lower()
        ok_sort = last_grp.lower() in txt
    check("D6: SORT saat popup terbuka → jumlah hasil tetap benar + "
          "kursor mendarat di sel cocok (anchor bertahan)",
          ok_sort,
          f"pra={n_pre} pasca={n_post} pos={pos_pre}→{fp6._pos} "
          f"cur_valid={cur.isValid()}")

    # D7 — HIGHLIGHT semua hasil (produksi, ber-separator, multi-match)
    hits, cur_cell = mg.find_highlight()
    n_matches = len(fp6._matches)
    cur_bg = mg.data(mg.index(cur_cell[0], cur_cell[1]),
                     Qt.ItemDataRole.BackgroundRole) \
        if cur_cell else None
    # pilih sel HIT yang BUKAN sel aktif (warna harus berbeda)
    hit_other = next((h for h in hits if h != cur_cell), None)
    hit_bg = mg.data(mg.index(*hit_other),
                     Qt.ItemDataRole.BackgroundRole) \
        if hit_other else None
    # SEMUA sel match terdaftar sebagai hit
    all_match_in_hits = all(
        (idx.row(), idx.column()) in hits
        for _t, idx in fp6._matches)
    check("D7a: HIGHLIGHT aktif — sel aktif FIND_CUR (kuat), sel cocok "
          "lain FIND_HIT (lembut), SEMUA match tersorot",
          len(hits) >= 1 and all_match_in_hits
          and cur_bg is not None
          and cur_bg.name().lower() == FIND_CUR_BG.lower()
          and hit_bg is not None
          and hit_bg.name().lower() == FIND_HIT_BG.lower()
          and FIND_HIT_BG != FIND_CUR_BG,
          f"hits={len(hits)} matches={n_matches} "
          f"cur_bg={cur_bg.name() if cur_bg else None} "
          f"hit_bg={hit_bg.name() if hit_bg else None}")
    # sel non-match tak tersentuh (background bukan warna find)
    non_hit = None
    for r in range(mg.rowCount()):
        for c in range(mg.columnCount()):
            if (r, c) not in hits and mg.text_at(r, c):
                non_hit = (r, c)
                break
        if non_hit:
            break
    non_bg = mg.data(mg.index(*non_hit),
                     Qt.ItemDataRole.BackgroundRole) \
        if non_hit else QColor("#ffffff")
    non_is_find = non_bg is not None and getattr(
        non_bg, "name", lambda: "")() in (FIND_HIT_BG, FIND_CUR_BG)
    check("D7b: sel NON-match tidak diberi warna find",
          not non_is_find,
          f"non_hit={non_hit} bg={non_bg.name() if non_bg else None}")
    close_active_popup(pump)
    # minus-merah (ForegroundRole status) tak tersentuh pada sel find
    t_neg = DataTable()
    host.setCentralWidget(t_neg)
    t_neg.set_dataframe(pd.DataFrame(
        {"Nama": ["ALFA-1", "BETA-2"], "Neg": [-5, 10]}))
    pump(4)
    p_neg = open_table_find(t_neg)
    m_neg = t_neg.model_()
    q_neg = m_neg.text_at(0, 1)          # teks sel minus ("-5")
    search(p_neg, q_neg, pump)
    fg = m_neg.data(m_neg.index(0, 1), Qt.ItemDataRole.ForegroundRole)
    bg = m_neg.data(m_neg.index(0, 1), Qt.ItemDataRole.BackgroundRole)
    check("D7c: warna STATUS tetap utuh — sel minus-merah yang cocok "
          "pencarian tetap merah (FG) + di-highlight (BG)",
          fg is not None and fg.name().lower() == NEG_FG.lower()
          and bg is not None and bg.name().lower() in
          (FIND_HIT_BG.lower(), FIND_CUR_BG.lower()),
          # match tunggal = sel AKTIF sekaligus → warna CUR (lebih kuat)
          f"q={q_neg!r} fg={fg.name() if fg else None} "
          f"bg={bg.name() if bg else None}")
    p_neg.close(); pump(2)
    # pulihkan data dev_gr ASLI (injeksi D1 selesai dipakai D5-D7)
    if injected:
        tbl_gr.set_dataframe(orig_df)
        pump(8)
    host.setCentralWidget(tbl_gr)

    # ============================================================
    print("\n[§E] Batas hasil — transparansi + muat lanjutan + "
          "tabel ke-2 tetap discan")
    # ============================================================
    TableFindPopup._MAX_PER_TABLE = 6      # perkecil utk kecepatan uji
    try:
        te1 = DataTable()
        te2 = DataTable()
        host.setCentralWidget(te1)
        te1.set_dataframe(_sep_df())
        te2.set_dataframe(pd.DataFrame(
            {"K": ["zzz-marker"] * 3, "L": ["m"] * 3}))
        pump(4)
        exp_t1 = expected_matches(te1, "a")
        exp_t2 = expected_matches(te2, "a")
        pe = open_table_find([te1, te2])
        search(pe, "a", pump)
        want_total = min(6, exp_t1) + exp_t2   # cap per-TABEL + t2 penuh
        ok_e1 = (pe._truncated_any
                 and len(pe._matches) == want_total
                 and "dibatasi" in pe._lbl.text()
                 and exp_t1 > 6)
        check("E1: hasil MELEBIHI batas → status TRANSPARAN "
              "'N+ cocok — hasil dibatasi' (bukan dipotong diam-diam; "
              f"tabel-1 capped {min(6, exp_t1)}/{exp_t1} + tabel-2 "
              f"{exp_t2} penuh)",
              ok_e1,
              f"matches={len(pe._matches)} want={want_total} "
              f"t1_total={exp_t1} label={pe._lbl.text()!r}")
        # E2 — Enter di akhir memuat lanjutan
        before = len(pe._matches)
        pe._pos = before - 1
        pe._show_current()
        pe._next()      # di akhir + truncated → extend
        ok_e2 = (len(pe._matches) > before
                 and pe._pos == before      # mendarat di match baru pertama
                 and "dibatasi" in pe._lbl.text())
        check("E2: Enter di hasil TERAKHIR → MEMUAT LANJUTAN hasil "
              "(batch berikutnya dari checkpoint)",
              ok_e2,
              f"before={before} after={len(pe._matches)} "
              f"pos={pe._pos} label={pe._lbl.text()!r}")
        # E3 — tabel ke-2 TETAP discan walau tabel-1 kena batas
        t2_matches = [1 for t, _ in pe._matches if t is te2]
        check("E3: tabel KEDUA tetap dicari walau tabel pertama kena "
              "batas (cap PER-TABEL)",
              len(t2_matches) == exp_t2,
              f"t2={len(t2_matches)}/{exp_t2} (batas tabel-1 penuh)")
        pe.close(); pump(2)
    finally:
        TableFindPopup._MAX_PER_TABLE = 5000

    # ============================================================
    print("\n[§F] Performa & debounce — ketik cepat, gen-guard, "
          "tabel besar")
    # ============================================================
    # F1 — ketik cepat: hanya hasil query FINAL
    tf = DataTable()
    host.setCentralWidget(tf)
    tf.set_dataframe(_sep_df())
    tf.model_().set_group_separators("Nama")
    pump(4)
    pf = open_table_find(tf)
    pf._edit.setText("g")     # parsial
    pump(3)                   # ~60 ms — debounce 160 ms belum api
    pf._edit.setText("gama")  # final (sebelum scan parsial jalan)
    pump(14)
    exp_f = expected_matches(tf, "gama")
    check("F1: ketik CEPAT → hanya hasil query TERAKHIR yang "
          "ditampilkan (debounce 160 ms)",
          len(pf._matches) == exp_f and pf._scan_gen == pf._gen,
          f"matches={len(pf._matches)} expected={exp_f} "
          f"gen={pf._gen} scan_gen={pf._scan_gen}")
    pf.close(); pump(2)

    # F2 — generation guard: scan LAMA tak menimpa query baru.
    # Ekspektasi dihitung ARITMETIK dari konstruksi data (bukan
    # text_at) supaya cache model TIDAK dihangatkan sebelum pengukuran
    # cold §F3.
    big = DataTable()
    host.setCentralWidget(big)
    n_rows, n_cols = 20000, 10
    bdf = pd.DataFrame({
        f"c{i}": [f"item-{(r * 7 + i) % 13}-{r}" for r in range(n_rows)]
        if i % 3 == 0 else [float((r * 3 + i) % 997) - 400
                            for r in range(n_rows)]
        for i in range(n_cols)})
    big.set_dataframe(bdf)
    pump(30)

    def _arith(q_digit: int) -> int:
        return sum(1 for i in range(n_cols) if i % 3 == 0
                   for r in range(n_rows)
                   if (r * 7 + i) % 13 == q_digit)

    pb = open_table_find(big)
    pb._edit.setText("item-5")
    pb._start_scan()          # LANGSUNG — chunk-1 sinkron (2000 baris),
    # sisanya terjadwal via chunk timer (20k baris > budget/tick)
    partial = len(pb._matches)
    exp_item5 = _arith(5)
    pb._edit.setText("zzz-nothing")   # query berganti DI TENGAH scan
    wait_scan(pb, app)
    exp_final = expected_matches(big, "zzz-nothing")
    check("F2: query berganti DI TENGAH scan → hasil LAMA dibuang "
          "(generation guard; hasil baru tak tertimpa)",
          0 < partial < exp_item5
          and len(pb._matches) == exp_final
          and pb._scan_gen == pb._gen,
          f"partial={partial} (< expected item-5 {exp_item5}) "
          f"final={len(pb._matches)}=={exp_final}")

    # F3 — tabel besar 20.000×10: ukuran + waktu dicatat
    q_perf = "item-5"
    pb._edit.setText("")
    t0 = time.perf_counter()
    pb._edit.setText(q_perf)
    done = wait_scan(pb, app)
    t_cold = time.perf_counter() - t0
    n_cold = len(pb._matches)
    exp_perf = _arith(5)
    q2 = "item-7"
    t0 = time.perf_counter()
    pb._edit.setText(q2)
    done2 = wait_scan(pb, app)
    t_warm = time.perf_counter() - t0
    n_warm = len(pb._matches)
    exp_warm = _arith(7)
    print(f"  [PERF] data={n_rows} baris × {n_cols} kolom "
          f"(≈{n_rows * n_cols:,} sel) · chunk=2000 rows/tick · "
          f"debounce=160 ms · scan selesai={'ya' if done and done2 else 'TIMEOUT'}")
    print(f"  [PERF] scan pertama '{q_perf}': {t_cold:.2f}s "
          f"({n_cold} match == expected {exp_perf})")
    print(f"  [PERF] scan ulang '{q2}': {t_warm:.2f}s "
          f"({n_warm} match == expected {exp_warm})")
    # v3.23.46 — cap per-tabel 5000 kini AKTIF LINTAS-TICK (fix
    # v3.23.46; dulu basi sejak v3.23.31: baseline per-tick) — kontrak
    # kelas: berhenti di _MAX_PER_TABLE + transparan + muat-lanjut;
    # §F di sini mengukur PERFORMA scan, kebenaran jumlah =
    # min(ekspektasi, cap).
    check("F3a: tabel besar — KEBENARAN tetap (jumlah match == "
          "ekspektasi; ukuran & waktu dicatat di atas)",
          done and done2
          and n_cold == min(exp_perf, TableFindPopup._MAX_PER_TABLE)
          and n_warm == min(exp_warm, TableFindPopup._MAX_PER_TABLE),
          f"cold={n_cold}/{exp_perf} warm={n_warm}/{exp_warm}")
    check("F3b: tabel besar — scan ulang tetap responsif "
          f"(warm {t_warm:.2f}s < 3.0s)",
          t_warm < 3.0, f"warm={t_warm:.2f}s cold={t_cold:.2f}s")

    pb.close(); pump(2)

    # ============================================================
    # Cleanup
    # ============================================================
    try:
        win.close()
    except Exception:
        pass
    try:
        host.close()
    except Exception:
        pass
    return _summary()


def _summary() -> int:
    print("\n" + "=" * 64)
    print(f"  HASIL: PASS={_PASS}  FAIL={_FAIL}  SKIP={_SKIP}")
    if _FAILS:
        print("  GAGAL:")
        for f in _FAILS:
            print(f"    - {f}")
    print("=" * 64)
    return 1 if _FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
