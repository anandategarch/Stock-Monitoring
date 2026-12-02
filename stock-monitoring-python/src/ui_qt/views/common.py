"""views/common.py — helper render payload→DataFrame lintas view Qt."""
from __future__ import annotations

import pandas as pd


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
