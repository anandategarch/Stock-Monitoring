"""theme.py — design token + QSS global UI PySide6 Stock Monitoring.

Diadopsi dari Waste/ui/theme.py (v2.21.1) sebagai design system bersama:
slate/white + aksen TEAL, card-based, border tipis, radius konsisten.
Dokumen ini adalah SATU sumber token untuk seluruh tab — dilarang membuat
stylesheet berbeda per tab (kontrak migrasi §6).

Token tambahan khusus Stock Monitoring: pewarnaan sel minus merah, zero
abu, highlight kolom Deviasi/SO_H (amber lembut #fef3c7), dan palet label
CEK yang mengikuti cek_filter.CEK_LABEL_COLORS (single-source — view Qt
TIDAK mendefinisikan ulang warna label).
"""
from __future__ import annotations

# ============================================================
# PALET DASAR (identik Waste — slate/white/teal)
# ============================================================
C_BG = "#f1f5f9"            # slate-100 — latar utama
C_CARD = "#ffffff"           # kartu
C_HEADER = "#0f172a"        # slate-900 — teks judul
C_BORDER = "#e2e8f0"         # border kartu
C_TEXT_MUTED = "#64748b"    # teks sekunder
C_ACCENT = "#0f766e"         # teal — tombol aksi utama
C_ACCENT_HOVER = "#115e59"

# Kontras tab non-aktif WCAG AA (pola Waste v2.13.15 C21)
C_TAB_IDLE_FG = "#475569"   # slate-600

SELECT_BG = "#ccfbf1"        # teal-100 — seleksi baris
SELECT_FG = "#134e4a"

# ============================================================
# TOKEN TABEL STOCK MONITORING (parity tema Tk lama)
# ============================================================
# Zebra baris (parity widgets.py Tk: evenrow #f8fafc / oddrow #ffffff
# — odd putih = latar default tabel, tak perlu token tersendiri)
ZEBRA_EVEN = "#f8fafc"

# Highlight latar lembut kolom Deviasi & SO_H (permintaan user v3.9.18 —
# parity tag hl_cells deviasi_view.py)
HIGHLIGHT_BG = "#fef3c7"

# Sel minus merah (per-cell — parity neg_cells)
NEG_FG = "#dc2626"
# Sel deviasi nol abu (parity zero_cells)
ZERO_FG = "#94a3b8"

# Heatmap growth deviasi (pivot — parity GROWTH_HEAT_BG pivot_view.py):
# 4 bucket × pos/neg, edge 5/25/100%.
GROWTH_HEAT: dict[str, str] = {
    "pos_s": "#E8F5E9", "pos_m": "#C8E6C9", "pos_l": "#A5D6A7",
    "pos_x": "#81C784",
    "neg_s": "#FFEBEE", "neg_m": "#FFCDD2", "neg_l": "#EF9A9A",
    "neg_x": "#EF5350",
}

# ============================================================
# FONT (pola Waste v2.12.5 + v2.17.1: satu sumber font UI)
# ============================================================
UI_FONT_FAMILY = '"Segoe UI", "Tahoma", "DejaVu Sans", sans-serif'
UI_FONT_PX = 12
UI_HEADER_WEIGHT = 600

# v2.19.4-style zoom runtime token — px dasar aktif dibaca pengukur
# lebar kolom supaya pengukuran jujur saat zoom (lihat zoom.py).
_CURRENT_PX = UI_FONT_PX


def current_font_px() -> int:
    """Px font UI aktif (default UI_FONT_PX; berubah via ZoomManager)."""
    return _CURRENT_PX


def set_current_font_px(px: int) -> None:
    """Set px font UI aktif (dipanggil ui_qt.zoom.ZoomManager; clamp 8-28)."""
    global _CURRENT_PX
    _CURRENT_PX = max(8, min(28, int(px)))


# ============================================================
# QSS GLOBAL
# ============================================================
QSS = f"""
* {{
    font-family: {UI_FONT_FAMILY};
    font-size: {UI_FONT_PX}px;
}}
QMainWindow {{ background: {C_BG}; }}
QFrame#card {{
    background: {C_CARD};
    border: 1px solid {C_BORDER};
    border-radius: 8px;
}}
QFrame#kpiframe {{
    background: {C_CARD};
    border: 1px solid {C_BORDER};
    border-radius: 8px;
}}
QLabel#cardTitle {{
    color: {C_HEADER};
    font-weight: 600;
    background: transparent;
    border: none;
}}
QLabel#hint {{ color: {C_TEXT_MUTED}; background: transparent; border: none; font-size: 11px; }}
QLabel#muted {{ color: {C_TEXT_MUTED}; background: transparent; border: none; }}
QLabel#emptyTitle {{
    color: {C_TEXT_MUTED};
    font-size: 15px;
    font-weight: 600;
    background: transparent;
    border: none;
}}
QLabel#emptySub {{
    color: {C_TEXT_MUTED};
    background: transparent;
    border: none;
}}

QPushButton {{
    background: #ffffff;
    border: 1px solid {C_BORDER};
    border-radius: 6px;
    padding: 6px 14px;
}}
QPushButton:hover {{ border-color: #94a3b8; background: #f8fafc; }}
QPushButton:focus {{ border-color: {C_ACCENT}; }}
QPushButton:disabled {{ color: #94a3b8; background: #f1f5f9; }}

QPushButton#accent {{
    background: {C_ACCENT};
    color: #ffffff;
    border: 1px solid {C_ACCENT};
    font-weight: 600;
}}
QPushButton#accent:hover {{ background: {C_ACCENT_HOVER}; }}
QPushButton#accent:focus {{ border-color: #5eead4; }}
QPushButton#accent:disabled {{ background: #94a3b8; border-color: #94a3b8; color: #e2e8f0; }}

QPushButton#danger {{ background: #ffffff; color: #dc2626; border: 1px solid #fecaca; }}
QPushButton#danger:hover {{ background: #fef2f2; }}
QPushButton#danger:focus {{ border-color: #dc2626; }}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {{
    background: #ffffff;
    border: 1px solid {C_BORDER};
    border-radius: 6px;
    padding: 3px 8px;
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{ border-color: {C_ACCENT}; }}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {{ color: #94a3b8; background: #f1f5f9; }}
QComboBox QAbstractItemView {{
    background: #ffffff;
    border: 1px solid {C_BORDER};
    selection-background-color: {SELECT_BG};
    selection-color: {SELECT_FG};
}}
QCheckBox {{ background: transparent; spacing: 6px; }}
QCheckBox:disabled {{ color: #94a3b8; }}

QTableView {{
    background: #ffffff;
    border: 1px solid {C_BORDER};
    gridline-color: #f1f5f9;
    selection-background-color: {SELECT_BG};
    selection-color: {SELECT_FG};
    alternate-background-color: {ZEBRA_EVEN};
}}
QHeaderView::section {{
    background: #f8fafc;
    color: {C_HEADER};
    border: none;
    border-right: 1px solid {C_BORDER};
    border-bottom: 1px solid {C_BORDER};
    padding: 6px 8px;
    font-weight: {UI_HEADER_WEIGHT};
}}
QTableView::item {{ padding: 3px 8px; }}

QTabWidget::pane {{ border: 1px solid {C_BORDER}; border-radius: 6px; background: {C_BG}; top: -1px; }}
QTabBar::tab {{
    background: #e2e8f0;
    color: {C_TAB_IDLE_FG};
    padding: 7px 10px;
    margin-right: 2px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
}}
QTabBar::tab:selected {{ background: {C_CARD}; color: {C_HEADER}; font-weight: 600; }}

QProgressBar {{
    border: 1px solid {C_BORDER};
    border-radius: 6px;
    background: #ffffff;
    text-align: center;
    min-height: 18px;
}}
QProgressBar::chunk {{ background: {C_ACCENT}; border-radius: 5px; }}

QPlainTextEdit#log {{
    background: #0b1220;
    color: #cbd5e1;
    font-family: "Consolas", "DejaVu Sans Mono", monospace;
    font-size: 11px;
    border: 1px solid {C_BORDER};
    border-radius: 6px;
}}
QTextBrowser {{ background: #ffffff; border: 1px solid {C_BORDER}; border-radius: 6px; }}

QToolBar {{ background: {C_HEADER}; border: none; padding: 4px 8px; spacing: 8px; }}
QToolBar QToolButton {{
    background: transparent;
    color: #f1f5f9;
    border: none;
    border-radius: 6px;
    padding: 6px 12px;
    font-size: 12px;
}}
QToolBar QToolButton:hover {{ background: #1e293b; }}
QToolBar QToolButton:pressed {{ background: #334155; }}
QToolBar QToolButton:disabled {{ color: #475569; }}
QToolBar::separator {{ background: #334155; width: 1px; margin: 6px 4px; }}

/* v3.23.7 — badge level zoom di toolbar: chip teal di latar gelap,
   monospace-ish angka stabil (min-width widget 46px — tak lompat
   70%↔100%). */
QLabel#zoomBadge {{
    color: #5eead4;
    background: #1e293b;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 3px 6px;
    font-weight: 600;
}}

QStatusBar {{ background: {C_CARD}; border-top: 1px solid {C_BORDER}; color: {C_TEXT_MUTED}; }}
QSplitter::handle {{ background: {C_BORDER}; }}
QSplitter::handle:horizontal {{ width: 2px; }}
QSplitter::handle:vertical {{ height: 2px; }}
QScrollArea {{ border: none; background: transparent; }}

QGroupBox {{
    background: {C_CARD};
    border: 1px solid {C_BORDER};
    border-radius: 8px;
    margin-top: 12px;
    font-weight: 600;
    color: {C_HEADER};
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    top: 0px;
    padding: 0 4px;
}}

QMenu {{
    background: #ffffff;
    border: 1px solid {C_BORDER};
    border-radius: 6px;
}}
QMenu::item {{ padding: 5px 24px 5px 12px; }}
QMenu::item:selected {{ background: {SELECT_BG}; color: {SELECT_FG}; }}

QToolTip {{
    background: #0f172a;
    color: #f1f5f9;
    border: 1px solid #334155;
    padding: 4px 8px;
    border-radius: 4px;
}}
"""


# QSS diskalakan utk zoom (pola Waste v2.19.4): token font-size di QSS
# diganti proporsional. Substitusi MINOR (11px) DULU baru DASAR — urutan
# penting saat px baru = 11.
#
# v3.23.7 — KONSISTENSI VISUAL ZOOM (task §6): selain font dasar +
# minor 11px, judul EmptyState (15px) & font konsol log (11px mono)
# ikut diskalakan proporsional — elemen besar halaman kosong & konsol
# tidak "nyasar" berukuran sama saat seluruh UI 70%/200%.
def build_qss(base_px: int | None = None) -> str:
    """Bangun QSS dgn font dasar diskalakan (zoom Ctrl+scroll)."""
    if base_px is None:
        base_px = current_font_px()
    px = max(8, min(28, int(base_px)))
    if px == UI_FONT_PX:
        return QSS
    minor = max(9, round(px * 11 / 12))
    empty_title = max(10, round(px * 15 / 12))
    return (QSS
            .replace("font-size: 11px;", f"font-size: {minor}px;")
            .replace("font-size: 15px;", f"font-size: {empty_title}px;")
            .replace(f"font-size: {UI_FONT_PX}px;",
                     f"font-size: {px}px;"))
