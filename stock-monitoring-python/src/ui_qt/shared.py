"""shared.py — konstanta + helper murni lintas UI Qt.

Versi Qt dari kontrak yang sama dgn Waste/ui/shared.py. Path config /
settings diambil dari src.config (modul murni); APP_VERSION / APP_TITLE
dikongsi dari src.ui.app (satu sumber kebenaran versi — jangan
mendefinisikan ulang di sini).
"""
from __future__ import annotations

import logging
import math
from pathlib import Path

from src.config import app_base_dir as _app_base_dir

_LOG = logging.getLogger("stock_monitoring.ui_qt")


def _import_app_meta() -> dict:
    """APP_VERSION/APP_TITLE dari src.ui.app (pemilik tunggal versi).

    Import src.ui.app aman tanpa display (module-level tidak membuat
    widget Tk — diaudit). Bila gagal, fallback statis supaya UI Qt
    tetap hidup."""
    try:
        from src.ui import app as _tk_app
        return {
            "APP_VERSION": getattr(_tk_app, "APP_VERSION", "3.20.2"),
            "APP_TITLE": getattr(_tk_app, "APP_TITLE", "Stock Monitoring"),
        }
    except Exception:  # pragma: no cover — jalur pertahanan
        _LOG.warning("meta src.ui.app gagal di-import — fallback statis",
                     exc_info=True)
        return {"APP_VERSION": "3.20.2",
                "APP_TITLE": "Stock Monitoring"}


_META = _import_app_meta()

APP_VERSION: str = _META["APP_VERSION"]
APP_TITLE: str = _META["APP_TITLE"]


def app_base_dir() -> Path:
    """Folder dasar writable (dev = folder proyek; frozen = folder EXE)."""
    return _app_base_dir()


def settings_path() -> Path:
    return app_base_dir() / "settings.json"


def config_path() -> Path:
    return app_base_dir() / "config.json"


# ============================================================
# FORMAT ANGKA (konvensi Indonesia — identik Waste fmt_id;
# parity _fmt_num deviasi_view.py Tk)
# ============================================================
def fmt_id(value, decimals: int = 0) -> str:
    """Format angka gaya Indonesia: ribuan '.', desimal ','.

    fmt_id(9333117.5, 1) → '9.333.117,5'; None/NaN → ''.
    """
    if value is None:
        return ""
    try:
        f = float(value)
    except (TypeError, ValueError):
        return str(value)
    if math.isnan(f):  # NaN
        return ""
    s = f"{f:,.{decimals}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def parse_num_id(s) -> float:
    """Parser sort format Indonesia (parity DeviasiView._parse_num_id).

    '1.234' = 1234, '(1.234)' = -1234, '-' = 0, '12,5' = 12.5,
    '26,97%' = 26.97, 'Rp 1.825' = 1825. Ekstensi radar Qt:
    '\u00d72,5' = 2.5 (rasio), '3 hari' = 3 (durasi), '\u00d7\u221e' = inf.
    """
    s = str(s).replace("%", "").replace("—", "").replace("Rp", "") \
        .replace("×", "").strip()
    if s in ("-", ""):
        return 0.0
    if "∞" in s:  # '×∞' — rasio level-0 baseline
        return float("inf")
    neg = s.startswith("(") and s.endswith(")")
    if neg:
        s = s[1:-1]
    s = s.replace(".", "").replace(",", ".")
    try:
        v = float(s)
    except ValueError:
        # '3 hari' / '5 dtk' (kolom Durasi radar) — angka pertama;
        # string tanpa angka = 0.0 (perilaku lama).
        import re
        m = re.match(r"\s*(-?\d+(?:\.\d+)?)", s)
        v = float(m.group(1)) if m else 0.0
    return -v if neg else v
