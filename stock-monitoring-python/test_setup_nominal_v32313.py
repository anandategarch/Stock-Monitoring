"""test_setup_nominal_v32313.py — REGRESI PERMANEN v3.23.13.

Keluhan user: "kenapa ada semacam warning gitu saat set up? perbaiki
dan push to git hub dan pada tab devaisi gr dan deviasi pcs kolom
nominal secara default muncul juga ya".

Metode (disiplin bukti-dulu): probe programatik
``tools/probe_nominal_v32313.py`` mengonfirmasi pra-fix 4 FAIL
(kolom Nominal tersembunyi otomatis di GR & PCS @1366 dan @900 —
Nominal adalah kandidat PERTAMA narrow_hide) SEBELUM fix; file ini
mengunci perbaikannya secara permanen.

§A SETUP.bat KONTRAK STATIS (P2 — warning "Retrying … pypi.org"):
    upgrade pip best-effort (gerbang :fail_pip dihapus, gagal cepat,
    dibungkam + [INFO] lanjut), --disable-pip-version-check, baris
    info Store-Python disaring (findstr /V) tapi log pip lengkap
    tetap disimpan, gerbang :fail_dep/:fail_python dipertahankan,
    file ASCII murni + CRLF (kontrak parser cmd.exe v3.9.43).
§B DEVIASI GR — kolom Nominal TAMPIL default @1366 & @900 (fix P1:
    dulu kandidat auto-hide PERTAMA → lenyap di layar laptop).
§C DEVIASI PCS — idem §B (keluhan menyebut KEDUA tab).
§D KONTRAK LAMA + OVERRIDE USER:
    'Dev. Bulan Lalu' tetap default-hidden (v3.23.10) · auto-hide
    responsif tetap hidup menyasar Sistem/Satuan · kolom prioritas
    tak pernah auto-hidden (v3.23.9) · user masih BISA menyembunyikan
    Nominal manual via jalur menu ◱ Kolom · kembali "↺ Otomatis"
    memunculkannya lagi (reversibilitas v3.23.8).

Pemakaian:
    DISPLAY=:61 python test_setup_nominal_v32313.py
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
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication(sys.argv[:1])

    import src.ui.followup as _fu
    _fu._BASE = Path(tempfile.gettempdir()) / "test_nominal_v32313_fu"
    if _fu._BASE.exists():
        shutil.rmtree(_fu._BASE, ignore_errors=True)
    _fu._BASE.mkdir(parents=True, exist_ok=True)

    print("=" * 66)
    print("  TEST SETUP + NOMINAL DEFAULT v3.23.13 — GR/PCS · offline")
    print("=" * 66)

    # ==============================================================
    # §A SETUP.bat — kontrak statis (file tak bisa dieksekusi di
    # non-Windows; kontrak dipastikan lewat isi file)
    # ==============================================================
    print("\n§A SETUP.bat kontrak statis (P2 warning setup):")
    bat = (PROJECT_ROOT / "SETUP.bat").read_bytes()
    txt = bat.decode("ascii", errors="replace")
    lines = txt.split("\n")
    # hanya BARIS KODE — komentar `rem ...` boleh menyebut riwayat
    # (mis. "gerbang :fail_pip DIHAPUS") tanpa dianggap gerbang hidup
    code = [ln.strip() for ln in lines
            if ln.strip() and not ln.strip().lower().startswith("rem")]
    upg = [ln for ln in code if "upgrade pip" in ln
           and ln.startswith("python")]
    req = [ln for ln in code if "-r requirements.txt" in ln
           and ln.startswith("python")]

    check("A1 gerbang :fail_pip DIHAPUS (upgrade = best-effort)",
          not any("fail_pip" in ln for ln in code))
    check("A2 upgrade pip gagal-cepat + dibungkam",
          bool(upg) and "--retries 1" in upg[0]
          and "--timeout 15" in upg[0] and ">nul" in upg[0],
          f"perintah: {upg[0].strip() if upg else '(tak ditemukan)'}")
    check("A3 [INFO] lanjut saat offline (bukan [ERROR] berhenti)",
          "DILEWATI" in txt and "[INFO]" in txt)
    check("A4 --disable-pip-version-check di kedua perintah pip",
          bool(req) and bool(upg)
          and "--disable-pip-version-check" in upg[0]
          and all("--disable-pip-version-check" in r for r in req))
    check("A5 baris info Store-Python disaring (findstr /V) + log "
          "pip lengkap tetap disimpan",
          "findstr /V" in txt
          and "Defaulting to user installation" in txt
          and "stock_monitoring_setup.log" in txt)
    check("A6 gerbang :fail_dep dipertahankan (kegagalan dependency "
          "SUNGGUHAN tetap terangkap)",
          ":fail_dep" in txt and "goto :fail_dep" in txt)
    check("A7 gerbang :fail_python tak berubah",
          ":fail_python" in txt and "goto :fail_python" in txt)
    check("A8 ASCII murni + CRLF (kontrak parser cmd.exe v3.9.43)",
          all(b < 0x80 for b in bat)
          and b"\r\n" in bat
          and b"\n" not in bat.replace(b"\r\n", b""))

    # ==============================================================
    # §B/§C/§D — tabel nyata (MainWindow + dataset 12-resto)
    # ==============================================================
    from benchmarks import synth_data as sd
    df, _n_pairs = sd.make_big_append1(12, 20)
    # setengah resto → PCS supaya tab Deviasi PCS juga ber-baris
    for r in sorted(df["NAMA RESTO"].unique())[:6]:
        df.loc[df["NAMA RESTO"] == r, "SATUAN"] = "PCS"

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
    tabs = win._tabs

    def activate(key: str):
        dev = win._views[key]
        for i in range(tabs.count()):
            if tabs.widget(i) is dev:
                tabs.setCurrentIndex(i)
                break
        pump(100)
        wait_settled(dev)
        return dev

    def col_hidden(dev, name: str):
        cols = list(dev._table.model_().dataframe.columns)
        if name not in cols:
            return None
        return dev._table.isColumnHidden(cols.index(name))

    def probe_view(key: str, label: str) -> None:
        dev = activate(key)
        check(f"{label} render selesai (ada baris)",
              len(dev._table.model_().dataframe) > 0)

        # --- lebar laptop umum 1366 ---------------------------------
        nom = col_hidden(dev, "Nominal")
        check(f"{label}@1366 kolom Nominal TAMPIL default", nom is False,
              f"isColumnHidden={nom} · auto_hidden="
              f"{dev._table.auto_hidden_columns()}")

        # --- stress lebar sempit 900 --------------------------------
        win.resize(900, 700)
        pump(150)
        wait_settled(dev)
        nom9 = col_hidden(dev, "Nominal")
        auto9 = dev._table.auto_hidden_columns()
        check(f"{label}@900 kolom Nominal TETAP tampil", nom9 is False,
              f"isColumnHidden={nom9} · auto_hidden={auto9}")

        # kontrak v3.23.10 — Dev. Bulan Lalu default-hidden semua lebar
        dh = dev._table.default_hidden_columns()
        check(f"{label}@900 'Dev. Bulan Lalu' tetap default-hidden "
              f"(v3.23.10)", dh == ["Dev. Bulan Lalu"],
              f"default_hidden={dh}")

        # kontrak — auto-hide responsif tetap hidup, menyasar
        # kandidat sekunder Sistem/Satuan (BUKAN mati total)
        check(f"{label}@900 auto-hide responsif tetap hidup "
              f"(kandidat ⊆ Sistem/Satuan)",
              bool(auto9) and set(auto9) <= {"Sistem", "Satuan"},
              f"auto_hidden={auto9}")

        # kontrak v3.23.9 — kolom prioritas tak pernah auto-hidden
        prio = set(dev._table._priority_cols)
        check(f"{label}@900 kolom prioritas tak pernah disembunyikan",
              not (prio & set(auto9)),
              f"tabrakan={sorted(prio & set(auto9))}")

        # footer menyebut jalur memunculkan kolom default-hidden
        # (transparansi — tak hilang diam-diam)
        check(f"{label}@900 footer catat 'Dev. Bulan Lalu' "
              f"disembunyikan default",
              "disembunyikan default" in dev._footer.text())

        win.resize(1366, 800)
        pump(120)
        wait_settled(dev)

    print("\n§B Deviasi GR — Nominal tampil default:")
    probe_view("dev_gr", "GR")

    print("\n§C Deviasi PCS — Nominal tampil default:")
    probe_view("dev_pcs", "PCS")

    # ==============================================================
    # §D override user + reversibilitas + kunci regresi narrow_hide
    # ==============================================================
    print("\n§D override user ◱ Kolom + reversibilitas:")
    dev = activate("dev_gr")
    tbl = dev._table
    cols = list(tbl.model_().dataframe.columns)
    idx = cols.index("Nominal")

    # D1 — user MASIH BISA menyembunyikan Nominal manual (jalur menu
    # ◱ Kolom: seed override → toggle False → refit)
    tbl._seed_user_cols()
    tbl._user_cols["Nominal"] = False
    tbl.setColumnHidden(idx, True)
    tbl._auto_columns()
    pump(50)
    win.resize(900, 700)          # refit — override harus TAHAN
    pump(150)
    check("D1 user bisa menyembunyikan Nominal manual (override "
          "dihormati fit)", tbl.isColumnHidden(idx))

    # D2 — kembali "↺ Otomatis" → Nominal tampil lagi (reversibel)
    tbl._user_cols = None
    tbl._auto_columns()
    pump(50)
    win.resize(1366, 800)
    pump(150)
    check("D2 ↺ Otomatis → Nominal tampil kembali (reversibilitas "
          "v3.23.8)", not tbl.isColumnHidden(idx))

    # D3 — kunci regresi: Nominal BUKAN kandidat narrow_hide lagi
    check("D3 narrow_hide == ['Sistem', 'Satuan'] (Nominal dikeluarkan "
          "— tak bisa nyleneh masuk lagi)",
          tbl._narrow_hide == ["Sistem", "Satuan"],
          f"narrow_hide={tbl._narrow_hide}")

    print("\n" + "=" * 66)
    print(f"  HASIL: {_PASS} PASS · {_FAIL} FAIL · {_SKIP} SKIP")
    print("=" * 66)
    win.close()
    return 1 if _FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
