"""views/common.py — helper render payload→DataFrame lintas view Qt."""
from __future__ import annotations

import pandas as pd
from PySide6.QtWidgets import QTabWidget


def should_load_now(view) -> bool:
    """v3.23.38 — LAZY TABS: apakah view perlu memuat dataset baru SAAT
    INI (slot ``_on_data_ready_now``)?

    True bila (a) view TERLIHAT, ATAU (b) view = HALAMAN TAB AKTIF
    (halaman pertama QTabWidget di rantai ancestor). Kasus (b) menutup
    celah window MINIMIZED/obscured: ``isVisible()`` bisa false padahal
    tab inilah yang tampil saat window difokuskan kembali — restore
    window TIDAK memicu ``currentChanged`` sehingga tab aktif yang
    menunda muat tak akan pernah dimuat (terkatungung kosong).

    View yang False (tab tersembunyi, belum pernah dibuka) menandai
    ``_pending_load`` — ``on_shown()`` (tab change) menuntaskannya:
    HITUNG SAAT TAB PERTAMA KALI DIBUKA (master-prompt audit §3 —
    dulu SEMUA view compute sekaligus pasca pipeline meski tak dibuka).
    """
    try:
        if view.isVisible():
            return True
    except RuntimeError:   # wrapper C++ sudah lenyap — anggap tidak
        return False
    p = view.parentWidget()
    while p is not None:
        if isinstance(p, QTabWidget):
            return p.currentWidget() is view
        p = p.parentWidget()
    return False


def payload_to_df(items: list, col_ids: list[str],
                  check_col: str | None = "✓",
                  check_on: str = "☑") -> tuple[pd.DataFrame, list[str]]:
    """Konversi payload items [(_parent, iid, {values, tags})] Tk-engine
    → DataFrame + daftar iid. Kolom ✓ dikonversi ke bool."""
    data: dict[str, list] = {c: [] for c in col_ids}
    iids: list[str] = []
    for _p, iid, info in items:
        iids.append(str(iid))
        values = info.get("values", [])
        for j, c in enumerate(col_ids):
            v = values[j] if j < len(values) else ""
            if c == check_col and check_col is not None:
                data[c].append(v == check_on)
            else:
                data[c].append(v)
    df = pd.DataFrame(data) if col_ids else pd.DataFrame()
    if len(df) != len(iids):
        df = df.reindex(range(len(iids)))
    df["__iid"] = iids
    return df, iids
