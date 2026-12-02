# WORKFLOW-QT-PENDING.md — Aktivasi suite `test_ui_qt.py` di GitHub Actions

**Status: PENDING AKTIVASI MANUAL** (token push saat ini hanya ber-scope
`repo` — GitHub MENOLAK push/PUT perubahan file di `.github/workflows/`
tanpa scope `workflow`; seluruh perubahan kode Stage-1 v3.22.0 SUDAH
ter-push dan CI TETAP HIJAU dengan workflow lama berkat fallback
offscreen `CI=true` di kedua launcher Qt).

## Yang ditambahkan workflow baru (vs lama)

1. **`test_ui_qt.py` DIJALANKAN di setiap push/PR** (platform offscreen —
   tanpa Xvfb; 39 cek: 10 tab · filter/sort · freeze-pane · ✓ Follow Up ·
   popup · pipeline mock end-to-end · cancellation · export 5 sheet ·
   thread hygiene · close bersih · guard entry produksi).
2. **Guard entry-produksi**: grep gate — MULAI.bat/run_app.py dilarang
   mengarah ke `src.ui` non-Qt (quality-gate finalisasi #10).
3. **Smoke 3 entry**: `run_app.py` (Qt) · `python -m src.ui_qt` (Qt) ·
   `python -m src.ui` (Tk referensi) — semua harus hidup sampai timeout
   tanpa crash.log.
4. apt + `libegl1 libgl1 libxkbcommon0 libdbus-1-3 libfontconfig1`
   (runtime headless PySide6) + verifikasi platform offscreen pra-suite.
5. `py_compile` ikut membawa `test_ui_qt.py`.

## Cara mengaktifkan (2 opsi, ~1 menit)

**Opsi A — lewat web GitHub (tanpa token baru):**
1. Buka `https://github.com/anandategarch/Stock-Monitoring/edit/main/.github/workflows/release-windows.yml`
2. Hapus seluruh isi, ganti dengan isi YAML di bawah (satu blok penuh).
3. Commit (pesan bebas, mis. `ci: aktifkan test_ui_qt offscreen + guard entry produksi + smoke 3 entry`).

**Opsi B — token baru dengan scope `workflow`:**
Buat PAT baru (Settings → Developer settings → Tokens) dengan scope
`repo` + `workflow`, lalu kirim ke agent — push akan diulang otomatis.

## YAML lengkap (salin utuh)

```yaml
# v3.9.68 — GERBANG TES SEBELUM RILIS (audit eksternal T3: "workflow
# rilis otomatis membangun dan mengemas aplikasi, tetapi tidak
# menjalankan suite pengujian UI dalam workflow tersebut").
#
# Struktur baru:
#   1. job `tests` (ubuntu-latest + Xvfb 1920x1080) — gerbang kualitas:
#      ruff (baseline maks 201, ruff dipin 0.17.x — rule-set default
#      ruff melebar antar versi) · py_compile seluruh file · validasi
#      config.json · test_ui_redesign.py (suite Tk penuh — referensi
#      regresi) · test_mock.py · test_ui_qt.py (suite PySide6
#      OFFSCREEN — UI PRODUKSI v3.22.0) · smoke 3 entry (Qt×2 + Tk
#      referensi — hidup sampai timeout tanpa crash.log) · guard
#      entry-produksi (tak ada yang mengarah ke src.ui non-Qt).
#   2. job `build-windows` — NEEDS: tests → build EXE + rilis HANYA
#      bila gerbang tes HIJAU. "Build success" tidak lagi menjadi
#      satu-satunya penanda aplikasi siap dipakai.
#
# Trigger:
#   - push ke main / PR ke main → hanya job tests (gerbang regresi tiap
#     perubahan; build EXE dilewati — hemat runner)
#   - push tag "v*" → tests + build + GitHub Release (lampiran zip)
#   - workflow_dispatch → tests + build manual (artefak bisa diunduh,
#     tanpa Release)
#
# Catatan praktis lama tetap berlaku:
#   - Antivirus Windows kadang salah menandai exe PyInstaller (false
#     positive umum): edukasi user "Allow"/smartcreen "More info → Run".
#   - Versi rilis = nama tag (mis. v3.9.68) — commit versi di APP_VERSION
#     harus sinkron dgn tag.
name: Gerbang Tes & Rilis Windows EXE

on:
  push:
    branches: [main]
    tags: ["v*"]
  pull_request:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: write

jobs:
  tests:
    name: Gerbang tes (suite UI + mock + ruff + py_compile + smoke)
    runs-on: ubuntu-latest
    timeout-minutes: 45
    defaults:
      run:
        working-directory: stock-monitoring-python
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      # Python via uv (python-build-standalone) — BUNDLES Tcl/Tk 9.0:
      # suite memakai fitur per-cell tag ("tag cell has" §21/§35/§76 —
      # minus merah per-sel) yang hanya ada di Tk 9; python sistem
      # ubuntu (tk 8.6 apt) membuat suite CRASH di §21 (terbukti run
      # pertama). Paritas penuh dengan environment dev (Tk 9.0.4).
      # Catatan: build EXE Windows tetap Tk 8.6 (setup-python) — app
      # memang degrade gracefully (CELL_TAGS_SUPPORTED, per-cell tag
      # no-op) di produksi; gerbang ini menguji environment dev-parity.
      - name: Install uv
        run: curl -LsSf https://astral.sh/uv/install.sh | sh

      - name: Python 3.12 (python-build-standalone — Tcl/Tk 9 bundled)
        run: |
          export PATH="$HOME/.local/bin:$PATH"
          uv python install 3.12
          uv venv --python 3.12 .venv

      - name: Xvfb + libQt runtime (suite Tk display + PySide6 offscreen)
        run: |
          sudo apt-get update
          sudo apt-get install -y --no-install-recommends xvfb xauth \
            libegl1 libgl1 libxkbcommon0 libdbus-1-3 libfontconfig1
      - name: Verifikasi PySide6 offscreen (UI produksi Qt)
        run: |
          QT_QPA_PLATFORM=offscreen .venv/bin/python -c \
            "from PySide6.QtWidgets import QApplication; \
             a = QApplication([]); print('PySide6 offscreen OK', \
             a.platformName())"

      - name: Dependensi runtime + alat dev (ruff & Pillow dipin)
        run: |
          export PATH="$HOME/.local/bin:$PATH"
          # ruff DIPIN: baseline gerbang (maks 201) dihitung dengan
          # 0.17.x — rule-set default ruff melebar antar versi, pin
          # membuat baseline deterministik di runner manapun.
          # Pillow: pixel-probe §76 (opsional saat lokal, tapi di CI
          # diaktifkan penuh supaya cek visual tak dilewati).
          uv pip install --python .venv/bin/python -r requirements.txt
          uv pip install --python .venv/bin/python ruff==0.17.1 pillow

      - name: Verifikasi tkinter + Tk 9 (paritas per-cell tag suite)
        run: |
          xvfb-run -a .venv/bin/python -c \
            "import tkinter as tk; r = tk.Tk(); \
             print('tkinter OK', tk.TkVersion); \
             assert tk.TkVersion >= 9, 'suite butuh Tk 9 (per-cell tag)'; \
             r.destroy()"

      - name: Ruff — gerbang baseline (maks 201 isu)
        run: |
          OUT=$(.venv/bin/ruff check . 2>&1 || true)
          echo "$OUT" | tail -2
          N=$(echo "$OUT" | grep -oE "Found [0-9]+ error" | grep -oE "[0-9]+" | head -1)
          if [ -z "$N" ]; then
            echo "::error::ruff tidak menghasilkan ringkasan 'Found N errors'"
            exit 1
          fi
          echo "Ruff: $N isu (baseline maks 201)"
          if [ "$N" -gt 201 ]; then
            echo "::error::Ruff naik di atas baseline 201 ($N isu) — bersihkan isu baru sebelum rilis"
            exit 1
          fi

      - name: py_compile seluruh file Python
        run: |
          # v3.15 — bench_views.py dihapus v3.11.54 (rapikan repo) —
          # daftar compileall disinkronkan (compileall menelan file
          # hilang tanpa error, referensi basi tak terlihat bertahun-tahun).
          .venv/bin/python -m compileall -q src run_app.py build_exe.py \
            test_ui_redesign.py test_mock.py test_ui_qt.py \
            screenshot_ui.py
          echo "py_compile OK"

      - name: Validasi config.json
        run: .venv/bin/python -c "import json; json.load(open('config.json', encoding='utf-8')); print('config.json OK')"

      - name: Suite UI penuh (Xvfb 1920x1080 — 2 tes layout sensitif resolusi)
        timeout-minutes: 25
        run: xvfb-run -a --server-args="-screen 0 1920x1080x24" .venv/bin/python test_ui_redesign.py

      - name: Pipeline mock end-to-end (Xvfb)
        timeout-minutes: 10
        run: xvfb-run -a --server-args="-screen 0 1920x1080x24" .venv/bin/python test_mock.py

      - name: Suite UI PySide6 offscreen (UI PRODUKSI v3.22.0)
        timeout-minutes: 10
        run: |
          QT_QPA_PLATFORM=offscreen .venv/bin/python test_ui_qt.py

      - name: Guard entry produksi (wajib PySide6, bukan src.ui Tk)
        run: |
          # Quality-gate finalisasi: MULAI.bat / run_app.py / spec TIDAK
          # boleh menjalankan src.ui (non-Qt). Tk tetap hidup HANYA sbg
          # referensi regresi (python -m src.ui — bukan entry produksi).
          cd stock-monitoring-python
          fail=0
          if grep -nE "(pythonw? +-m +src\.ui)([^_]|$)" MULAI.bat; then
            echo "::error::MULAI.bat masih menjalankan src.ui (harus src.ui_qt)"
            fail=1
          fi
          if grep -nE "from +src\.ui\.|import +src\.ui\." run_app.py; then
            echo "::error::run_app.py masih meng-import src.ui (harus src.ui_qt)"
            fail=1
          fi
          if [ "$fail" -ne 0 ]; then exit 1; fi
          echo "Guard entry produksi OK — semua jalur produksi = PySide6"

      - name: Smoke 3 entry (Qt×2 + Tk referensi; hidup sampai timeout)
        run: |
          rm -f crash.log
          set +e
          # Entry produksi 1: run_app.py (Qt — offscreen, tanpa X)
          QT_QPA_PLATFORM=offscreen timeout 20 .venv/bin/python run_app.py >/dev/null 2>&1
          C1=$?
          rm -f crash.log
          # Entry produksi 2: python -m src.ui_qt (Qt — offscreen)
          QT_QPA_PLATFORM=offscreen timeout 20 .venv/bin/python -m src.ui_qt >/dev/null 2>&1
          C2=$?
          rm -f crash.log
          # Entry referensi regresi: python -m src.ui (Tk — perlu Xvfb)
          timeout 20 xvfb-run -a .venv/bin/python -m src.ui >/dev/null 2>&1
          C3=$?
          set -e
          echo "exit: $C1 $C2 $C3 (124/0 = hidup sampai timeout = OK)"
          for c in "$C1" "$C2" "$C3"; do
            case "$c" in
              0|124) ;;
              *) echo "::error::entry exit $c — crash dini"; exit 1 ;;
            esac
          done
          if [ -f crash.log ]; then
            echo "::error::crash.log tertulis saat smoke"
            cat crash.log
            exit 1
          fi
          echo "Smoke OK — gerbang tes LULUS"

  build-windows:
    name: Build & rilis EXE (hanya setelah gerbang tes HIJAU)
    needs: tests
    if: startsWith(github.ref, 'refs/tags/') || github.event_name == 'workflow_dispatch'
    runs-on: windows-latest
    defaults:
      run:
        working-directory: stock-monitoring-python
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Setup Python 3.12
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Dependensi runtime + PyInstaller
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements.txt pyinstaller

      - name: Build EXE (onedir)
        run: python build_exe.py
        env:
          # FIX run #39188486096: console Windows runner (cp1252) tak bisa
          # encode karakter unicode di log build — paksa stdio Python UTF-8
          # (build_exe.py juga reconfigure sendiri; ini lapis kedua).
          PYTHONIOENCODING: utf-8

      - name: Arsipkan folder aplikasi
        shell: pwsh
        run: Compress-Archive -Path dist/StockMonitor/* -DestinationPath dist/StockMonitor-windows-x64.zip

      - name: Upload artefak build
        uses: actions/upload-artifact@v4
        with:
          name: StockMonitor-windows-x64
          path: stock-monitoring-python/dist/StockMonitor-windows-x64.zip
          if-no-files-found: error

      - name: Buat GitHub Release (khusus tag v*)
        if: startsWith(github.ref, 'refs/tags/')
        uses: softprops/action-gh-release@v2
        with:
          files: stock-monitoring-python/dist/StockMonitor-windows-x64.zip
          generate_release_notes: true
```
