# WORKFLOW-QT-PENDING.md — STATUS: SELESAI / SUDAH DITERAPKAN (v3.23.0)

Dokumen ini HANYA arsip. Workflow `.github/workflows/release-windows.yml`
di main SUDAH AKTIF menjalankan seluruh gerbang (termasuk yang dulu
pending) sejak v3.23.0 — di-push lewat PAT ber-scope `workflow`:

Aktif sekarang (setiap push/PR ke main):
1. Ruff (baseline maks 201, pinned 0.17.x)
2. py_compile seluruh source (termasuk test_ui_qt.py + test_engine_parity.py)
3. Validasi config.json
4. Suite UI Tk penuh — test_ui_redesign.py (Xvfb 1920x1080, referensi regresi)
5. Pipeline mock — test_mock.py
6. **Suite UI PySide6 offscreen — test_ui_qt.py (UI PRODUKSI)**
7. **Parity engine Tk↔Qt — test_engine_parity.py (src/business)**
8. Thread hygiene (subclass QThread hanya di workers.py + deleteLater)
9. Guard entry produksi (MULAI.bat/run_app.py/spec → Qt; ui_qt dilarang
   impor class widget Tk)
10. Smoke 3 entry (run_app.py Qt · python -m src.ui_qt Qt · python -m
    src.ui Tk referensi — hidup sampai timeout, tanpa crash.log)

Build Windows (tag v* / workflow_dispatch — needs tests):
- `python build_exe.py` TIGA LAPIS: PyInstaller onedir → VERIFY paket
  (PySide6 + qwindows.dll + config.json) → **SMOKE TEST BINARY HASIL
  PACKAGING** (SM_SMOKE_TEST=1: 10 tab, deps pipeline frozen, config/
  followup rw, close bersih — exit code = gerbang)
- Artefak: zip aplikasi + build report (build_report.json · build_log ·
  smoke_test_binary.log)

Riwayat: sebelum v3.23.0, token push hanya ber-scope `repo` sehingga
GitHub menolak perubahan file workflow (butuh scope `workflow`);
selama itu CI tetap hijau berkat fallback offscreen `CI=true` di kedua
launcher Qt. Token ber-scope workflow kini tersedia dan workflow final
sudah aktif di main.
