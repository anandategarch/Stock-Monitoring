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


def cells_to_hl(payload: dict, maps: list[tuple[str, str | None,
                                                str | None, bool]],
                merge: bool = True) -> dict[tuple[str, str], tuple]:
    """Gabung daftar sel payload [(iid, col)] → dict highlight
    {(iid,col): (bg, fg, bold)} — maps = [(key_payload, bg, fg, bold)]."""
    out: dict[tuple[str, str], tuple] = {}

    def _m(iid: str, col: str, bg, fg, bold) -> None:
        old = out.get((iid, col)) or (None, None, False)
        out[(iid, col)] = (bg or old[0], fg or old[1], bool(bold or old[2]))

    for key, bg, fg, bold in maps:
        for iid, col in payload.get(key, []) or []:
            if merge:
                _m(str(iid), str(col), bg, fg, bold)
            else:
                out[(str(iid), str(col))] = (bg, fg, bold)
    return out
