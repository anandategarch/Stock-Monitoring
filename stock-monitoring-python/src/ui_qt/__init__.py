"""src/ui_qt — UI PySide6 Stock Monitoring (migrasi Tkinter → Qt).

Arsitektur mengadopsi repository Waste (PySide6 + QAbstractTableModel +
QThread worker + QSS global) dengan LOGIKA BISNIS Stock Monitoring yang
TIDAK diubah: view Qt memanggil objek fungsi compute yang SAMA dengan
view Tk lama (pola "engine adapter" — satu sumber kebenaran, tanpa
duplikasi formula).

Struktur:
    theme.py    — design token + QSS global (adaptasi ui/theme.py Waste)
    icons.py    — ikon vektor QPainter (bebas emoji/font-dependency)
    shared.py   — konstanta + helper murni lintas UI (fmt_id, path, meta)
    models.py   — StockDataFrameModel(QAbstractTableModel) di atas DataFrame
    widgets.py  — Card, KpiCard, DataTable, FilterHeader, SortControl, ...
    workers.py  — QThread worker (pipeline, export, file deviasi, scan)
    state.py    — AppContext(QObject) — state bersama + signal lintas tab
    zoom.py     — ZoomManager (Ctrl+scroll, 70–200%)
    app.py      — MainWindow + main()
    views/      — satu modul per tab (pola view_*.py Waste)

Entry point: ``python -m src.ui_qt`` (produksi setelah validasi penuh;
entry Tk ``python -m src.ui`` tetap hidup selama masa transisi sebagai
referensi pengujian — kontrak migrasi Wave 0–6).
"""
APP_PACKAGE = "ui_qt"
