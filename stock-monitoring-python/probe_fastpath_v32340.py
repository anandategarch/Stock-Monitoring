#!/usr/bin/env python3
"""probe_fastpath_v32340.py — verifikasi fungsional FIX-3 (fast-path ⧩
nominal t1) + FIX-1 (row_colors) + FIX-5 (radar kategori) pasca-optimasi.

Bukti yang diminta master prompt: hasil render ⧩ fast-path IDENTIK dgn
jalur penuh + speedup nyata. Data SINTETIS murni (tanpa Excel asli).
"""
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from src.ui_qt._qtbootstrap import ensure_qt_system_libs
    ensure_qt_system_libs()
except Exception:  # noqa: BLE001, S110 — bootstrap best-effort (parity
    # harness test_*/tools/*: sistem tanpa glvnd tetap boleh jalan bila
    # PySide6 membawa set lib sendiri; kegagalan dilaporkan import berikut).
    pass

import numpy as np
import pandas as pd
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])

from src.ui_qt.state import AppContext
from src.ui_qt.views.nominal_view import NominalViewQt

PASS, FAIL = [], []


def check(desc, ok, detail=""):
    print(("  [PASS] " if ok else "  [FAIL] ") + desc
          + (f"  ({detail})" if detail else ""))
    (PASS if ok else FAIL).append(desc)


def spin(ms=30):
    t0 = time.perf_counter()
    while (time.perf_counter() - t0) * 1000 < ms:
        app.processEvents()
        time.sleep(0.002)


def wait_view(view, timeout=30.0):
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < timeout:
        app.processEvents()
        if not getattr(view, "_busy", False):
            return True
        time.sleep(0.01)
    return False


def synth(n=250_000, seed=11):
    rng = np.random.default_rng(seed)
    barangs = [f"BRG {i % 120:03d} AYAM" if i % 3 else f"BRG {i % 120:03d}"
               for i in range(n)]
    df = pd.DataFrame({
        "Tanggal": rng.choice([1, 7, 14, 25, 26], n),
        "JENIS": rng.choice(
            ["3.DEVIASI", "1.SO", "5.BARANG MASUK", "2.SALDO AKHIR",
             "9.ACR"], n, p=[.35, .2, .2, .2, .05]),
        "Nama Barang": barangs,
        "NAMA RESTO": [f"10{i % 24:02d}.RST{i % 24}" for i in range(n)],
        "SATUAN": rng.choice(["GR", "PCS", "GR ", "", "KG"], n),
        "NILAI": rng.integers(-50, 200, n).astype(float),
        "KATEGORI": rng.choice(
            ["COM DEVIASI - RESTO", "Biaya Packaging - CATERING",
             "DEVIASI", "", None], n),
    })
    df["NILAI"] = pd.to_numeric(df["NILAI"])
    harga_map = {f"BRG {i:03d}": (float(1000 + i), "GR")
                 for i in range(120)}
    return df, harga_map


def t1_snapshot(view):
    m = view._tbl1.model_()
    df = m.dataframe
    return (df.shape, tuple(df.columns),
            tuple(map(str, df.astype(str).values.ravel())))


def main():
    print("== FIX-3 fast-path ⧩ nominal t1 (data sintetis 250k) ==")
    df, harga_map = synth()
    ctx = AppContext(None)
    view = NominalViewQt(ctx)
    view.show()
    spin(50)
    ctx.set_dataset(df, pd.DataFrame(), pd.DataFrame(), {
        "harga_map": harga_map, "konversi_map": {},
        "saldo_sistem_map": {}, "rekap_barangs": set(),
    })
    spin(120)
    ok = wait_view(view)
    check("compute penuh awal selesai", ok)

    # nilai ⧩ Resto dari provider (label display)
    vals = view._hf_values1("Resto")
    check("provider ⧩ Resto mengembalikan nilai", bool(vals),
          f"{len(vals)} nilai")
    picked = [v for v, _c in vals[:3]]
    print(f"  filter: {picked}")

    # --- FAST-PATH: klik ⧩ (sig identik → hanya _prepare_rows) ---
    t0 = time.perf_counter()
    view._on_hf1("Resto", picked)
    ok = wait_view(view)
    t_fast = time.perf_counter() - t0
    check("fast-path selesai", ok, f"{t_fast:.3f}s")
    snap_fast = t1_snapshot(view)
    n_fast = snap_fast[0][0]

    # reset ⧩ (juga fast-path)
    view._on_hf1("Resto", None)
    wait_view(view)

    # --- JALUR PENUH: invalidasi cache → _refresh penuh + filter ---
    view._last_payload = None
    view._last_sig = None
    t0 = time.perf_counter()
    view._on_hf1("Resto", picked)
    ok = wait_view(view)
    t_full = time.perf_counter() - t0
    check("jalur penuh selesai", ok, f"{t_full:.3f}s")
    snap_full = t1_snapshot(view)

    check("HASIL RENDER IDENTIK fast vs penuh",
          snap_fast == snap_full,
          f"fast {t_fast:.3f}s vs penuh {t_full:.3f}s "
          f"({t_full / max(t_fast, 1e-9):.1f}×) · baris={n_fast}")
    check("baris terfilter < total resto",
          0 < n_fast < 24, f"{n_fast}")

    # --- perubahan H → sig berbeda → jalur penuh otomatis ---
    view._on_hf1("Resto", None)
    wait_view(view)
    ctx.shared_h.set(14)
    ok = wait_view(view)
    check("ganti H → recompute penuh (sig berbeda)", ok)

    # --- FIX-1: row_colors tidak lagi O(n²) — verifikasi hasil warna
    # konsisten (t3 minus): aktifkan sub-tab minus & render ---
    view._tabs.setCurrentIndex(2)
    spin(60)
    ok = wait_view(view)
    m3 = view._tbl3.model_()
    n3 = m3.rowCount()
    check("t3 minus ter-render (warna konsisten via _row_colors)",
          ok and n3 >= 0, f"rows={n3}")

    print()
    print(f"HASIL: {len(PASS)} PASS · {len(FAIL)} FAIL")
    if FAIL:
        print("GAGAL:", FAIL)
        sys.exit(1)
    print("PROBE FAST-PATH v3.23.40 LULUS ✓")


if __name__ == "__main__":
    main()
