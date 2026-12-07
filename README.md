# Stock Monitoring

Monitoring stok & deviasi resto berbasis export **Accurate Online**.
Awalnya Power Query M di Excel — kini berupa aplikasi desktop Python (pipeline data + **UI PySide6** — entry produksi sejak v3.22.0; UI Tkinter lama tetap hidup sebagai referensi pengujian regresi). Berjalan di Windows + Python 3.12 (lihat [README aplikasi](stock-monitoring-python/README.md)); EXE rilis dibangun otomatis tiap tag `v*`.

> **Versi terkini: v3.23.23** — riwayat versi: [CHANGELOG](stock-monitoring-python/CHANGELOG.md)

## Isi Repository

| Item | Keterangan |
|---|---|
| `stock-monitoring-python/` | Aplikasi Python (pipeline data + UI PySide6 produksi + engine `src/business` murni + Tk referensi regresi) — source, test, build EXE |
| `stock-monitoring-python/benchmarks/` | Benchmark performa (pipeline cold/warm + peak RAM + views Qt + **engine_bench 4 skala + fingerprint output parity — bukti v3.23.15**; hasil JSON ter-commit di `benchmarks/results/`) — dataset sintetis |

## Mulai Cepat (Windows)

```bat
cd stock-monitoring-python
SETUP.bat    :: sekali saja — install dependency
MULAI.bat    :: buka aplikasi (tanpa jendela console)
```

Atau via CLI:

```bash
python -m src.main     # pipeline
python -m src.ui_qt    # UI (PySide6 — entry produksi v3.22.0)
python -m src.ui       # UI Tk lama (hanya referensi regresi)
```

Dokumentasi lengkap (config, tab, interaksi tabel, testing, build EXE):
**[stock-monitoring-python/README.md](stock-monitoring-python/README.md)**
