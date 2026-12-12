"""test_filter_qt.py — PARITY FILTER + RACE (master task v3.23.4 Tahap 2C).

Menguji bahwa optimasi filter v3.23.4 (hapus duplikasi combo-repopulate
+ cache nilai combo kategori) TIDAK mengubah hasil filter sama sekali,
dan bahwa jalur async filter aman terhadap race.

Referensi: engine ``_prepare_rows(st)`` + ``_render_rows`` — jalur
compute murni yang TIDAK tersentuh optimasi (satu definisi dgn Tk).
Jalur uji: jalur user sesungguhnya (``_on_header_filter`` / combo /
``_on_cek_filter`` → ``_refresh`` async worker → render).

§A Setup: dataset sintetis + edge injection (unicode · leading zero ·
    spasi · mixedCase · NON AKTIF · NaN).
§B Parity header filter ⧩ — 14 pola: teks biasa · unicode · leading
    zero · spasi exact · case beda (0 baris) · numerik negatif · nol ·
    CEK · multi-select · multi-kolom · seleksi kosong (0 baris) ·
    nilai tak ada (0 baris) · reset.
§C Parity filter kartu: KATEGORI · AKTIF/NON · CEK multi-pilih.
§D Race async: 6 filter beruntun cepat → hasil = filter TERAKHIR
    (stale result dibuang generation-ID).
§E Reset saat worker masih berjalan.
§F Ganti tab (setVisible) saat worker masih berjalan.
§G Cache combo: konsistensi nilai + INVALIDASI mutasi in-place
    (jalur kategori manual — apply_live memutasi KATEGORI tanpa objek
    baru; tanpa invalidasi cache nilai baru TIDAK muncul).
§H Radar (sampel lintas view): filter Tanggal Kejadian (sinkron).

Pemakaian:
    QT_QPA_PLATFORM=offscreen python test_filter_qt.py   # exit 0 = PASS
"""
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
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication(sys.argv[:1])

    import src.ui.followup as _fu
    _fu._BASE = Path(tempfile.gettempdir()) / "test_filter_qt_followup"
    if _fu._BASE.exists():
        shutil.rmtree(_fu._BASE, ignore_errors=True)
    _fu._BASE.mkdir(parents=True, exist_ok=True)

    print("=" * 64)
    print("  TEST FILTER Qt — parity + race + cache (v3.23.4)")
    print("=" * 64)

    # ==============================================================
    # §A SETUP — dataset edge
    # ==============================================================
    print("\n§A Setup dataset edge:")
    from benchmarks import synth_data as sd
    df, n_pairs = sd.make_big_append1(12, 20)
    restos = sorted(df["NAMA RESTO"].unique())
    df.loc[df["NAMA RESTO"] == restos[0], "NAMA RESTO"] = "CAFÉ Ünïcödé 東京"
    df.loc[df["NAMA RESTO"] == restos[1], "NAMA RESTO"] = "  PADDED  "
    # '007' numeric-like: display kolom diformat _fmt_num → '7'
    # (perilaku baseline engine — didokumentasikan case B02b; kolom
    # Nama Barang TIDAK diformat → leading zero utuh, case B14).
    df.loc[df["NAMA RESTO"] == restos[2], "NAMA RESTO"] = "007"
    df.loc[df["NAMA RESTO"] == restos[3], "NAMA RESTO"] = "restoLower"
    df.loc[df["NAMA RESTO"] == restos[4], "AKTIF/NON"] = "NON AKTIF"
    df.loc[df["NAMA RESTO"] == restos[5], "AKTIF/NON"] = None
    df.loc[df["NAMA RESTO"] == restos[6], "KATEGORI"] = None
    # leading-zero IDENTIFIER di kolom yang TIDAK diformat angka
    _nb0 = min(df["Nama Barang"].unique())
    df.loc[df["Nama Barang"] == _nb0, "Nama Barang"] = "007 MIKA ZERO"
    check("dataset edge siap", len(df) > 0 and n_pairs > 0,
          f"{len(df)} baris · {n_pairs} pasangan")

    from src.ui_qt.app import MainWindow
    win = MainWindow()
    win.show()

    def pump(ms: int = 15) -> None:
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def wait_settled(dev, timeout: float = 180.0) -> bool:
        # v3.23.6 — slot data_ready kini DIFER (antrean 1ms ctx.defer_heavy;
        # dulu sinkron): tunggu juga antrean kosong + load_data view
        # benar-benar jalan (engine.data terpasang) sebelum cek _busy.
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
    # v3.23.38 — LAZY TABS: buka tab dulu — data termuat SAAT TAB
    # DIBUKA (dulu eager: settle pasca set_dataset cukup; kini view
    # tersembunyi menunda → wait_settled vacuous/timeout 180s).
    win._go_tab("dev_gr")
    ok = wait_settled(dev)
    # v3.23.8 — hitung level DATA (bukan rowCount display: baris
    # separator grup kini menambah rowCount — snap() membandingkan
    # dataframe; data vs display tak boleh tercampur)
    n_rows0 = len(dev._table.model_().dataframe)
    n_disp0 = dev._table.model_().rowCount()
    check("first render selesai", ok and n_rows0 > 0,
          f"rows={n_rows0} (display={n_disp0}, "
          f"separator={n_disp0 - n_rows0})")

    from src.ui_qt.widgets import _HeaderFilterMenu

    def col_idx(name: str) -> int:
        return list(dev._table.model_().dataframe.columns).index(name)

    def counts_of(name: str) -> list[tuple[str, int]]:
        m = _HeaderFilterMenu(dev._table, col_idx(name))
        out = list(m._counts)
        m.deleteLater()
        return out

    def state_of(d) -> dict:
        return {
            "col_sel": {c: s for c, s in d._col_sel.items()
                        if s is not None},
            "tanggal_h": d.engine.tanggal_h,
            "kategori": d._kategori_sel,
            "aktif": d._aktif_sel,
            "cek": d._cek_sel,
        }

    def snap(d) -> pd.DataFrame:
        return d._table.model_().dataframe.copy()

    def df_equal(a: pd.DataFrame, b: pd.DataFrame) -> tuple[bool, str]:
        if a.shape != b.shape:
            return False, f"shape {a.shape} != {b.shape}"
        ca, cb = list(map(str, a.columns)), list(map(str, b.columns))
        if ca != cb:
            return False, "kolom beda"
        av = [[repr(x) for x in row] for row in a.itertuples(index=False)]
        bv = [[repr(x) for x in row] for row in b.itertuples(index=False)]
        if av != bv:
            for i, (ra, rb) in enumerate(zip(av, bv)):
                if ra != rb:
                    return False, f"baris {i} beda (nilai/urutan)"
            return False, "isi beda"
        return True, ""

    def parity_case(label: str, apply_fn, isolate: bool = True) -> None:
        """Jalur user (async) vs referensi compute murni — nilai &
        URUTAN baris harus identik.

        ``isolate``: kosongkan ``_col_sel``/``_cek_sel``/``_aktif_sel``
        dulu (tanpa refresh) supaya pola ini diuji dalam kondisi bersih
        — filter kolom ⧩ MENUMPUK antar interaksi user (perilaku
        produksi: filter multi-kolom AND); tanpa isolasi, pola terdahulu
        bocor ke pola berikutnya."""
        if isolate:
            dev._col_sel = {}
            dev._cek_sel = None
            dev._aktif_sel = None
        apply_fn()
        okw = wait_settled(dev)
        if not okw:
            check(label, False, "timeout settle")
            return
        user = snap(dev)
        st = state_of(dev)
        try:
            payload = dev.engine._prepare_rows(dict(st))
            dev._render_rows(payload)
        except Exception as e:  # pragma: no cover
            check(label, False, f"referensi error: {e}")
            return
        ref = snap(dev)
        eq, why = df_equal(user, ref)
        extra = ""
        if not eq:
            extra = f" | footer={dev._footer.text()[:60]!r}"
        check(label, eq, why or f"{len(user)} baris identik (nilai+urutan)"
              + extra)

    # ==============================================================
    # §B PARITY HEADER FILTER ⧩
    # ==============================================================
    print("\n§B Parity header filter ⧩ (jalur user vs referensi):")
    # Ambil SEMUA daftar nilai saat tabel PENUH (filter belum aktif) —
    # popup ⧩ membaca tabel aktif; setelah pola 0-baris daftar ikut
    # kosong.
    cnt_resto = counts_of("Resto")
    cnt_dev = counts_of("Deviasi")
    cnt_cek = counts_of("CEK")
    cnt_nb = counts_of("Nama Barang")
    disps = [d for d, _n in cnt_resto]
    check("daftar nilai filter Resto memuat edge",
          "CAFÉ Ünïcödé 東京" in disps and "  PADDED  " in disps
          and "restoLower" in disps and "7" in disps,
          f"{len(disps)} nilai unik ('007' tampil '7' — _fmt_num)")

    parity_case("B01 teks unicode", lambda:
                dev._on_header_filter("Resto", ["CAFÉ Ünïcödé 東京"]))
    parity_case("B02 spasi exact '  PADDED  '", lambda:
                dev._on_header_filter("Resto", ["  PADDED  "]))
    parity_case("B03 case beda → 0 baris (parity)", lambda:
                dev._on_header_filter("Resto", ["café ünïcödé 東京"]))
    parity_case("B04 multi-select 3 nilai", lambda:
                dev._on_header_filter(
                    "Resto", ["7", "  PADDED  ", "restoLower"]))
    # B02b — DOKUMENTASI PERILAKU BASELINE (bukan bug baru): nilai
    # numeric-like '007' di kolom ber-format angka tampil '7' (_fmt_num
    # parse float — identik Tk & Qt via engine bersama). Filter display
    # '7' menemukan barisnya; nilai mentah '007' tidak (bukan nilai
    # display). Kode resto produksi (MLGPAR dst) non-numeric — tak
    # terdampak.
    parity_case("B02b numeric-like '007'→display '7' (baseline)",
                lambda: dev._on_header_filter("Resto", ["7"]))
    parity_case("B02c nilai mentah '007' → 0 baris (baseline)", lambda:
                dev._on_header_filter("Resto", ["007"]))
    # v3.23.4 — minus format Indonesia = KURUNG "(1.234)" (fmt_id),
    # bukan "-1.234" — deteksi negatif harus pakai prefix "(".
    negs = [d for d, _n in cnt_dev if d.startswith("(")][:2]
    if negs:
        parity_case("B06 numerik negatif (format ID '(1.234)')", lambda:
                    dev._on_header_filter("Deviasi", negs))
    else:
        skip("B06 numerik negatif", "tidak ada nilai negatif di data")
    zeros = [d for d, _n in cnt_dev if d in ("0", "0,0", "-")][:1]
    if zeros:
        parity_case("B07 nilai nol", lambda:
                    dev._on_header_filter("Deviasi", zeros))
    else:
        skip("B07 nilai nol", "tidak ada nilai 0 di data")
    if cnt_cek:
        labs = [d for d, _n in cnt_cek][:2]
        parity_case("B08 CEK multi-select", lambda:
                    dev._on_header_filter("CEK", labs))
    else:
        skip("B08 CEK multi-select", "kolom CEK kosong")
    parity_case("B09 multi-kolom (Resto + Satuan)", lambda:
                (dev._on_header_filter("Resto", ["7"]),
                 dev._on_header_filter("Satuan", ["GR"])),
                isolate=False)
    parity_case("B10 seleksi kosong → 0 baris", lambda:
                dev._on_header_filter("Resto", []))
    parity_case("B11 nilai tak ada → 0 baris", lambda:
                dev._on_header_filter("Resto", ["ZZZ-TIDAK-ADA"]))
    parity_case("B12 reset filter (None)", lambda:
                dev._on_header_filter("Resto", None))
    if cnt_nb:
        lz = [d for d, _n in cnt_nb if d.startswith("007")]
        parity_case("B13 leading-zero identifier '007 MIKA ZERO'",
                    lambda: dev._on_header_filter(
                        "Nama Barang", ["007 MIKA ZERO"]))
        check("B13b leading zero utuh di kolom non-format", bool(lz),
              f"display={lz[:1]}")
    else:
        skip("B13 Nama Barang", "tidak ada nilai")

    # ==============================================================
    # §C PARITY FILTER KARTU (kategori/aktif/cek)
    # ==============================================================
    print("\n§C Parity filter kartu:")
    cb = dev._cb_kategori
    kat_items = [(cb.itemText(i), cb.itemData(i))
                 for i in range(cb.count())]
    check("combo kategori terisi", len(kat_items) >= 2,
          f"{len(kat_items)} entri")
    # Semua
    parity_case("C01 kategori Semua", lambda:
                dev._on_kategori(None))
    # kategori nyata pertama (bukan Semua/blank)
    real_kats = [d for _t, d in kat_items
                 if d not in (None, "(Tanpa Kategori)")][:1]
    if real_kats:
        parity_case(f"C02 kategori '{real_kats[0]}'", lambda:
                    dev._on_kategori(real_kats[0]))
    else:
        skip("C02 kategori nyata", "tidak ada kategori non-default")
    # AKTIF / NON AKTIF / (Kosong)
    cb_a = dev._cb_aktif
    idx_map = {cb_a.itemText(i): i for i in range(cb_a.count())}
    if "NON AKTIF" in idx_map:
        parity_case("C03 aktif NON AKTIF", lambda:
                    cb_a.setCurrentIndex(idx_map["NON AKTIF"]))
    if "(Kosong)" in idx_map:
        parity_case("C04 aktif (Kosong) NaN", lambda:
                    cb_a.setCurrentIndex(idx_map["(Kosong)"]))
    if "AKTIF" in idx_map:
        parity_case("C05 aktif AKTIF", lambda:
                    cb_a.setCurrentIndex(idx_map["AKTIF"]))
    # CEK multi-pilih via _on_cek_filter
    try:
        labels = list(dev.engine._CEK_CHECK_LABELS)[:2]
    except Exception:
        labels = ["Turun Drastis"]
    parity_case("C06 CEK helper multi-pilih", lambda:
                dev._on_cek_filter(set(labels)))
    parity_case("C07 gabungan kategori+header+CEK", lambda:
                (dev._on_header_filter("Satuan", ["GR"]),
                 dev._on_cek_filter(None),
                 dev._on_kategori(None)))

    # ==============================================================
    # §D RACE ASYNC — 6 filter beruntun cepat
    # ==============================================================
    print("\n§D Race async (stale result vs generation ID):")
    def set_busy_probe() -> bool:
        return dev._busy

    dev._col_sel = {}
    dev._on_header_filter("Resto", ["CAFÉ Ünïcödé 東京"])  # mulai worker
    was_busy = set_busy_probe()
    for i, val in enumerate(
            ["  PADDED  ", "CAFÉ Ünïcödé 東京", "restoLower",
             "CAFÉ Ünïcödé 東京", "7", "  PADDED  "]):
        dev._on_header_filter("Resto", [val])
    ok = wait_settled(dev)
    user = snap(dev)
    st = state_of(dev)
    payload = dev.engine._prepare_rows(dict(st))
    dev._render_rows(payload)
    ref = snap(dev)
    eq, why = df_equal(user, ref)
    check("D01 hasil akhir = filter TERAKHIR (bukan basi)", eq,
          why or f"busy-teramati={was_busy} · {len(user)} baris")

    # Filter beruntun + verifikasi nilai tersaring benar
    vals = set(dev._table.model_().dataframe["Resto"].astype(str))
    check("D02 baris tampil hanya resto terfilter",
          vals == {"  PADDED  "},
          f"vals={sorted(vals)[:3]}")

    # ==============================================================
    # §E RESET SAAT WORKER BERJALAN
    # ==============================================================
    print("\n§E Reset saat worker berjalan:")
    dev._on_header_filter("Resto", ["CAFÉ Ünïcödé 東京"])
    busy_e = dev._busy
    dev._reset_filter()
    ok = wait_settled(dev)
    user = snap(dev)
    st = state_of(dev)
    payload = dev.engine._prepare_rows(dict(st))
    dev._render_rows(payload)
    ref = snap(dev)
    eq, why = df_equal(user, ref)
    check("E01 reset saat worker jalan → hasil tanpa filter", eq,
          f"busy-saat-reset={busy_e} · {why or f'{len(user)} baris'}")
    check("E02 baris kembali penuh", len(user) == n_rows0,
          f"{len(user)} == {n_rows0}")

    # ==============================================================
    # §F GANTI TAB SAAT WORKER BERJALAN
    # ==============================================================
    print("\n§F Ganti tab saat worker berjalan:")
    dev._on_header_filter("Resto", ["007"])
    busy_f = dev._busy
    dev.setVisible(False)
    ok1 = wait_settled(dev)
    dev.setVisible(True)
    dev.on_shown()
    ok2 = wait_settled(dev)
    user = snap(dev)
    st = state_of(dev)
    payload = dev.engine._prepare_rows(dict(st))
    dev._render_rows(payload)
    ref = snap(dev)
    eq, why = df_equal(user, ref)
    check("F01 tab disembunyikan saat render → hasil tetap benar",
          ok1 and ok2 and eq,
          f"busy-saat-hide={busy_f} · {why or f'{len(user)} baris'}")

    # ==============================================================
    # §G CACHE COMBO — konsistensi + invalidasi mutasi in-place
    # ==============================================================
    print("\n§G Cache combo kategori (optimasi v3.23.4):")
    check("G01 cache aktif (identitas data)",
          dev._kat_cache_df is dev.engine.data
          and dev._kat_cache_mode == dev.satuan_mode,
          "cache key = (identitas data, satuan mode)")
    # nilai combo == perhitungan fresh (tanpa cache)
    eng = dev.engine
    _sat = eng.data["SATUAN"].astype(str).str.strip().str.upper()
    _kdf = eng.data[_sat == "GR"]
    fresh_vals = sorted(
        v for v in _kdf["KATEGORI"].dropna().astype(str)
        .str.strip().unique() if v)
    combo_vals = [dev._cb_kategori.itemData(i)
                  for i in range(dev._cb_kategori.count())]
    # nilai cache internal harus = fresh
    cached_str = sorted(str(v) for v in dev._kat_cache_vals[0])
    check("G02 nilai cache == perhitungan fresh",
          cached_str == fresh_vals,
          f"{len(cached_str)} nilai")
    # combo yang USER lihat juga memuat semua nilai fresh (bukan hanya
    # cache internal) — memastikan pemasangan combo tak terpengaruh cache
    combo_set = {str(v) for v in combo_vals if v is not None}
    check("G02b combo memuat nilai fresh",
          set(fresh_vals) <= combo_set,
          f"combo={len(combo_set)} nilai")
    # invalidasi: mutasi KATEGORI in-place (parity apply_live)
    eng.data.loc[eng.data["NAMA RESTO"] == "007",
                 "KATEGORI"] = "KATEG-UJI-BARU-123"
    dev.on_kategori_manual_changed()
    combo_after = [dev._cb_kategori.itemData(i)
                   for i in range(dev._cb_kategori.count())]
    check("G03 invalidasi in-place → nilai baru MUNCUL",
          "KATEG-UJI-BARU-123" in combo_after,
          "tanpa invalidasi cache nilai baru tertutup")
    check("G04 cache ter-rebuild (identitas tetap, isi baru)",
          dev._kat_cache_df is eng.data
          and "KATEG-UJI-BARU-123" in
          [str(v) for v in dev._kat_cache_vals[0]])
    # pulihkan KATEGORI + invalidasi lagi
    eng.data.loc[eng.data["NAMA RESTO"] == "007",
                 "KATEGORI"] = "DEVIASI"
    dev.on_kategori_manual_changed()
    parity_case("G05 pasca mutasi+kembalikan → parity tetap", lambda:
                dev._on_header_filter("Resto", ["007"]))

    # ==============================================================
    # §H RADAR — sampel lintas view (kolom Tanggal Kejadian, sinkron)
    # ==============================================================
    print("\n§H Radar filter tanggal (sinkron, lintas view):")
    radar = win._views["radar"]
    radar.on_shown()
    pump(50)
    rmodel = radar._table.model_()
    rcols = list(map(str, rmodel.dataframe.columns))
    if "Tanggal Kejadian" in rcols:
        rcnt = _HeaderFilterMenu(
            radar._table, rcols.index("Tanggal Kejadian"))
        rvals = [d for d, _n in rcnt._counts][:2]
        rcnt.deleteLater()
        if rvals:
            radar._on_header_filter("Tanggal Kejadian", rvals)
            shown = rmodel.dataframe["Tanggal Kejadian"].astype(str)
            check("H01 radar tanggal multi-select",
                  set(shown) <= set(rvals),
                  f"pilih={rvals} tampil={sorted(set(shown))[:3]}")
        else:
            skip("H01 radar tanggal", "tidak ada anomali di dataset")
        radar._reset_filter()
    else:
        skip("H01 radar tanggal", "kolom Tanggal Kejadian kosong/absen")

    # H02 — REGRESSION BUG BASELINE (ditemukan UAT v3.23.4, fix terpisah
    # §8): kategori link 2-arah deviasi→radar. SharedKategori.value
    # adalah @property — dulu dipanggil .value() (method) → TypeError
    # ditelan suppress listener → radar._kategori_sel TIDAK ikut
    # berubah. Fix: .value (property). Uji via JALUR USER (combo →
    # _on_kategori → shared.set) dengan nilai yang BENAR-BENAR beda
    # dari shared saat ini (set() no-op bila sama — tidak dispatch).
    cb_k = dev._cb_kategori
    target_i, target = -1, None
    cur_shared = win.ctx.shared_kategori.value
    for i in range(cb_k.count()):
        d = cb_k.itemData(i)
        if d is not None and d != cur_shared:
            target_i, target = i, d
            break
    if target_i < 0:
        # semua item bernilai == shared → pakai 'Semua' (None → 'Semua')
        target_i = next((i for i in range(cb_k.count())
                         if cb_k.itemText(i) == "Semua"), 0)
        target = cb_k.itemData(target_i)
    cb_k.setCurrentIndex(target_i)
    wait_settled(dev)
    pump(50)
    shared_val = win.ctx.shared_kategori.value
    check("H02 radar kategori ikut perubahan deviasi (link 2-arah)",
          radar._kategori_sel == shared_val,
          f"pilih={target!r} · radar={radar._kategori_sel!r} == "
          f"shared={shared_val!r}")
    # kembalikan ke Semua (None) via jalur user
    i_semua = next((i for i in range(cb_k.count())
                    if cb_k.itemText(i) == "Semua"), 0)
    cb_k.setCurrentIndex(i_semua)
    wait_settled(dev)

    # ==============================================================
    # §I CLEANUP
    # ==============================================================
    print("\n§I Cleanup:")
    ok = wait_settled(dev)
    check("I01 semua worker selesai (tidak sibuk)", ok)
    try:
        win.close()
        check("I02 close bersih", True)
    except Exception as e:
        check("I02 close bersih", False, str(e))

    print("\n" + "=" * 64)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL · {_SKIP} SKIP")
    if _FAIL == 0:
        print("  SEMUA TES FILTER PySide6 LULUS ✓")
    print("=" * 64)
    return 0 if _FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
