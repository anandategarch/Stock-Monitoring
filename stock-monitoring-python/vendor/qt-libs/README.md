# vendor/qt-libs — glvnd (EGL/GL loader) utk PySide6 headless Linux CI

**Kenapa ada:** `libQt6Gui.so.6` (bundle PySide6) NEEDED `libEGL.so.1`
(+ keluarga glvnd `libGLdispatch`/`libGL`/`libGLX`). Image Linux CI
minimal (GitHub runner ubuntu tanpa paket mesa/glvnd tambahan) TIDAK
memilikinya → `from PySide6.QtGui import …` gagal `ImportError:
libEGL.so.1` SEBELUM aplikasi sempat jalan (bukti: GHA run 46805646146
step Smoke — entry `run_app.py` exit 1 cepat).

**Cara pakai:** JANGAN di-install manual — `src/ui_qt/_qtbootstrap.py`
memuat library ini via `ctypes.CDLL(…, RTLD_GLOBAL)` HANYA bila soname
tidak tersedia di sistem (desktop user yang sudah punya glvnd tidak
tersentuh). Dipanggil otomatis oleh launcher `run_app.py` +
`src/ui_qt/__main__.py` + `test_ui_qt.py` sebelum import PySide6.

**Sumber:** Debian 13 (trixie) `libglvnd` 1.7.0-3+b1 — paket
`libegl1` · `libglvnd0` · `libglx0` · `libgl1` (lisensi MIT —
https://gitlab.freedesktop.org/glvnd/libglvnd). Hanya loader glvnd
TANPA driver vendor (offscreen/CI tidak butuh driver GPU).

Windows/macOS TIDAK memakai folder ini (platform native Qt tidak
melalui glvnd; PyInstaller EXE Windows membawa plugin qwindows).
