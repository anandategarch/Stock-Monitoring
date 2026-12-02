"""build_exe.py — build + VERIFIKASI PAKET + SMOKE TEST binary (UI
PySide6 sejak v3.22.0 — entry run_app.py meng-import src.ui_qt.app;
spec menentukan seluruh bundling termasuk plugin platform Qt via hook
resmi PyInstaller).

v3.23.0 — QUALITY GATE P0 "build sukses ≠ aplikasi jalan": build kini
DIKONTRONG tiga lapis (semua hasil disimpan ke build/):

1. BUILD — PyInstaller ONEDIR via stock-monitoring.spec →
   dist/StockMonitor/ (log: build/build_log.txt).
2. VERIFY — struktur paket diaudit (build/build_report.json):
   binary ada · PySide6 terkumpul · PLUGIN PLATFORM Qt ada
   (qwindows.dll di Windows / qoffscreen utk smoke headless) ·
   config.json tersalin samping binary · ukuran artefak.
3. SMOKE TEST BINARY — menjalankan HASIL PACKAGING itu sendiri
   (BUKAN python source) dgn env ``SM_SMOKE_TEST=1`` → entry produksi
   melakukan startup-validate-shutdown otomatis (10 tab init+render,
   import dependensi pipeline, config/settings/followup read+rw, close
   bersih, tanpa crash.log; log: build/smoke_test_binary.log).
   Exit code binary = exit code gate ini.

Pemakaian (dev, dari folder stock-monitoring-python):
    python build_exe.py               # build + verify + smoke
    python build_exe.py --no-smoke    # build + verify saja (debug)
    python build_exe.py --timeout 300 # smoke timeout custom (detik)

Perilaku lama yang dipertahankan:
- PyInstaller auto-pip bila belum ada (requirements.txt tak diubah —
  pyinstaller = dependensi BUILD, bukan runtime).
- config.json disalin ke SAMPING .exe (app_base_dir() frozen-aware
  membacanya di sana — user tetap bisa mengedit RootPath).
- Windows → .exe asli; Linux/macOS → binary dev (smoke build di
  sandbox menjalankan binary ini offscreen).

RILIS OTOMATIS: .github/workflows/release-windows.yml menjalankan
langkah yang sama di windows-latest setiap tag v* / dispatch →
artefak + GitHub Release (zip StockMonitor-windows-x64).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
DIST_APP = HERE / "dist" / "StockMonitor"
BUILD_DIR = HERE / "build"
BUILD_LOG = BUILD_DIR / "build_log.txt"
SMOKE_LOG = BUILD_DIR / "smoke_test_binary.log"
REPORT_JSON = BUILD_DIR / "build_report.json"


def _utf8_stdio() -> None:
    """FIX run GHA #39188486096: console Windows default cp1252/cp437 tak
    bisa meng-encode karakter '→' di pesan log → UnicodeEncodeError SETELAH
    build sukses (PyInstaller selesai, print terakhir yang crash).
    Reconfigure stdout/stderr ke UTF-8 (Python ≥3.7; best-effort — gagal
    reconfigure = diam, pesan berikut tetap ASCII aman)."""
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass


def _ensure_pyinstaller() -> None:
    try:
        import PyInstaller
        return
    except ImportError:
        pass
    print("[build] PyInstaller belum ada — memasang ...")
    subprocess.check_call([sys.executable, "-m", "pip", "install",
                           "pyinstaller"])


def _pkg_version(import_name: str) -> str:
    try:
        mod = __import__(import_name)
        return str(getattr(mod, "__version__", "?"))
    except Exception:
        return "?"


def _dir_size_mb(p: Path) -> float:
    total = sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
    return round(total / (1024 * 1024), 1)


# ============================================================
# LAPIS 2 — VERIFY: struktur paket diaudit (bukan sekadar exit 0)
# ============================================================
def _verify_bundle(dist_app: Path) -> tuple[list[str], list[str], dict]:
    """Audit isi dist/ — kembalikan (temuan_ok, masalah, report_dict)."""
    oks: list[str] = []
    problems: list[str] = []
    report: dict = {"checks": {}}

    is_win = sys.platform == "win32"
    exe_name = "StockMonitor.exe" if is_win else "StockMonitor"
    exe = dist_app / exe_name

    # 1. Binary ada
    exe_ok = exe.is_file()
    report["checks"]["binary"] = {"ok": exe_ok, "path": str(exe)}
    (oks if exe_ok else problems).append(
        f"binary: {exe_name} {'OK' if exe_ok else 'TIDAK ADA'}")

    # 2. Folder _internal (onedir)
    internal = dist_app / "_internal"
    int_ok = internal.is_dir()
    report["checks"]["internal_dir"] = {"ok": int_ok}
    (oks if int_ok else problems).append(
        f"_internal/: {'OK' if int_ok else 'TIDAK ADA'}")

    # 3. PySide6 terkumpul
    pyside_dir = internal / "PySide6"
    pyside_ok = pyside_dir.is_dir() and any(pyside_dir.iterdir())
    n_pyside = (len(list(pyside_dir.rglob("*")))
                if pyside_dir.is_dir() else 0)
    report["checks"]["pyside6"] = {"ok": pyside_ok,
                                   "files": n_pyside}
    (oks if pyside_ok else problems).append(
        f"PySide6: {'OK' if pyside_ok else 'HILANG'} ({n_pyside} file)")

    # 4. Plugin platform Qt (layout PyInstaller 6: _internal/PySide6/
    #    plugins/platforms/*; fallback: glob kedalaman bebas)
    plats_dir = pyside_dir / "plugins" / "platforms"
    plats = sorted(plats_dir.glob("*")) if plats_dir.is_dir() else []
    if not plats:  # fallback — cari di seluruh _internal
        plats = sorted(internal.rglob("platforms/*"))
        plats = [p for p in plats if p.is_file()]
    plat_names = [p.name for p in plats]
    need = "qwindows.dll" if is_win else "libqoffscreen.so"
    plat_ok = any(need in n for n in plat_names)
    report["checks"]["qt_platform_plugins"] = {
        "ok": plat_ok, "found": plat_names[:12], "need": need}
    (oks if plat_ok else problems).append(
        f"Qt platform plugins: {'OK' if plat_ok else 'KURANG'} "
        f"(perlu {need}; ditemukan: {', '.join(plat_names) or '—'})")

    # 5. config.json tersalin samping binary (app_base_dir frozen-aware)
    cfg = dist_app / "config.json"
    cfg_ok = cfg.is_file()
    report["checks"]["config_json"] = {"ok": cfg_ok, "path": str(cfg)}
    (oks if cfg_ok else problems).append(
        f"config.json: {'tersalin OK' if cfg_ok else 'TIDAK TERSALIN'}")

    # 6. Ukuran artefak
    size_mb = _dir_size_mb(dist_app)
    report["artifact_size_mb"] = size_mb
    oks.append(f"ukuran artefak: {size_mb} MB")

    return oks, problems, report


# ============================================================
# LAPIS 3 — SMOKE TEST BINARY (menjalankan hasil packaging!)
# ============================================================
def _smoke_binary(exe: Path, timeout: int) -> tuple[bool, str, dict]:
    """Jalankan binary hasil PyInstaller dgn SM_SMOKE_TEST=1 (entry
    produksi run_app.py → src.ui_qt.app.main → _smoke_test_mode).
    Return (ok, detail, report)."""
    env = os.environ.copy()
    env["SM_SMOKE_TEST"] = "1"
    env["QT_QPA_PLATFORM"] = "offscreen"   # headless CI / sandbox
    env["SMOKE_LOG_PATH"] = str(SMOKE_LOG)
    env.pop("QT_QPA_PLATFORM_PLUGIN_PATH", None)  # jangan boikot plugin bundle
    try:
        proc = subprocess.run(
            [str(exe)], cwd=str(exe.parent), env=env,
            capture_output=True, text=True, timeout=timeout)
        rc, out = proc.returncode, proc.stdout or ""
    except subprocess.TimeoutExpired:
        return False, f"TIMEOUT {timeout}s — binary hang saat smoke", {
            "ok": False, "timeout": timeout}
    # Ambil baris RESULT dari stdout (fallback: file log)
    result_line = ""
    for line in reversed(out.splitlines()):
        if line.startswith("RESULT:"):
            result_line = line
            break
    if not result_line and SMOKE_LOG.is_file():
        for line in reversed(SMOKE_LOG.read_text(
                encoding="utf-8", errors="replace").splitlines()):
            if line.startswith("RESULT:"):
                result_line = line
                break
    ok = rc == 0
    detail = result_line or f"exit={rc} (tanpa baris RESULT — cek log)"
    return ok, detail, {"ok": ok, "exit_code": rc,
                        "result": result_line, "log": str(SMOKE_LOG)}


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build + verify + smoke test StockMonitor (Qt).")
    parser.add_argument("--no-smoke", action="store_true",
                        help="lewati smoke test binary (hanya build+verify)")
    parser.add_argument("--timeout", type=int, default=180,
                        help="timeout smoke test binary, detik (default 180)")
    args = parser.parse_args()

    _utf8_stdio()
    _ensure_pyinstaller()
    BUILD_DIR.mkdir(exist_ok=True)

    t0 = time.time()
    print("[build] menjalankan PyInstaller (onedir) ...")
    with open(BUILD_LOG, "w", encoding="utf-8") as blog:
        rc = subprocess.call(
            [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
             str(HERE / "stock-monitoring.spec")],
            cwd=str(HERE), stdout=blog, stderr=subprocess.STDOUT)
    build_s = round(time.time() - t0, 1)
    if rc != 0:
        print(f"[build] GAGAL (exit {rc}) — log: {BUILD_LOG}")
        return 1
    print(f"[build] PyInstaller selesai {build_s}s — log: {BUILD_LOG}")

    cfg_src = HERE / "config.json"
    if cfg_src.exists():
        shutil.copy2(cfg_src, DIST_APP / "config.json")
        print(f"[build] config.json → {DIST_APP / 'config.json'}")

    exe = DIST_APP / ("StockMonitor.exe" if sys.platform == "win32"
                      else "StockMonitor")
    if not exe.exists():
        print(f"[build] GAGAL — binary tidak ditemukan: {exe}")
        return 1

    # -- LAPIS 2: VERIFY --------------------------------------------------
    oks, problems, verify = _verify_bundle(DIST_APP)
    for line in oks:
        print(f"[verify] OK  {line}")
    for line in problems:
        print(f"[verify] FAIL {line}")
    verify_ok = not problems

    # -- LAPIS 3: SMOKE BINARY --------------------------------------------
    smoke_ok, smoke_detail, smoke = (True, "dilewati (--no-smoke)",
                                     {"ok": None, "skipped": True})
    if not args.no_smoke:
        print(f"[smoke] menjalankan BINARY hasil packaging: {exe.name}")
        smoke_ok, smoke_detail, smoke = _smoke_binary(exe, args.timeout)
        print(f"[smoke] {'PASS' if smoke_ok else 'FAIL'} — {smoke_detail}")
        print(f"[smoke] log lengkap: {SMOKE_LOG}")

    # -- LAPORAN ----------------------------------------------------------
    report = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "python": sys.version.split()[0],
        "pyside6": _pkg_version("PySide6"),
        "pyinstaller": _pkg_version("PyInstaller"),
        "pandas": _pkg_version("pandas"),
        "build_seconds": build_s,
        "exe": str(exe),
        "artifact_size_mb": verify.get("artifact_size_mb"),
        "verify": verify,
        "smoke": smoke,
        "ok": verify_ok and smoke_ok,
    }
    REPORT_JSON.write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[build] laporan: {REPORT_JSON}")

    if not verify_ok:
        print("[build] GAGAL — verifikasi paket menemukan masalah (di atas)")
        return 1
    if not args.no_smoke and not smoke_ok:
        print("[build] GAGAL — smoke test binary tidak lulus")
        return 1
    print(f"[build] OK → {exe} (verify + smoke hijau)")
    print("[build] folder dist/StockMonitor siap di-zip / dipakai.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
