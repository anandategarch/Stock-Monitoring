"""_qtbootstrap.py — pastikan library sistem PySide6 (glvnd) tersedia.

v3.22.0-a — AKAR CI MERAH (GHA run 46805646146 step Smoke): image Linux
runner MINIMAL tidak punya keluarga glvnd — ``libQt6Gui.so.6`` (bundle
PySide6) NEEDED ``libEGL.so.1`` → ``from PySide6.QtGui import …`` gagal
``ImportError: libEGL.so.1`` SEBELUM aplikasi sempat jalan (entry
``run_app.py`` exit 1 cepat = crash dini di mata gerbang smoke).

Solusi SELF-CONTAINED (tanpa apt di CI — bekerja di runner apapun):
folder ``vendor/qt-libs`` membawa loader glvnd (Debian trixie 1.7.0,
MIT). Modul ini memuatnya via ``ctypes.CDLL(path, RTLD_GLOBAL)``
HANYA untuk soname yang TIDAK tersedia di sistem:

- soname sudah ada di sistem (desktop Linux umum) → tak tersentuh.
- loader dlopen berikutnya (import PySide6) mencari soname → menemukan
  objek SUDAH-DIMUAT (dynamic linker mencocokkan SONAME objek termuat
  SEBELUM mencari path) → import berhasil.

Urutan muat mengikuti dependensi glvnd: GLdispatch (tanpa dep) →
GLX → EGL → GL. Windows/macOS: bypass total (platform native Qt tidak
melalui glvnd). Kegagalan memuat vendor → didiamkan (sistem mungkin
punya set lain; import PySide6 yang akan melaporkan error asli).
"""
from __future__ import annotations

import ctypes
import sys
from pathlib import Path

_VENDOR_DIR = (Path(__file__).resolve().parents[2]
               / "vendor" / "qt-libs")

# (soname, urutan-dep): GLdispatch dulu (bebas dep), lalu GLX/EGL/GL.
_SONAMES = ("libGLdispatch.so.0", "libGLX.so.0",
            "libEGL.so.1", "libGL.so.1")


def _soname_available(soname: str) -> bool:
    try:
        ctypes.CDLL(soname)
        return True
    except OSError:
        return False


def ensure_qt_system_libs() -> None:
    """Muat glvnd vendor utk soname yang hilang (idempoten, senyap)."""
    if sys.platform == "win32" or sys.platform == "darwin":
        return
    try:
        for soname in _SONAMES:
            if _soname_available(soname):
                continue
            cand = _VENDOR_DIR / soname
            if cand.exists():
                try:
                    ctypes.CDLL(str(cand), mode=ctypes.RTLD_GLOBAL)
                except OSError:
                    pass     # biarkan PySide6 melaporkan error asli
    except Exception:
        pass                 # bootstrap tak boleh menjatuhkan launcher
