"""icons.py — ikon vektor QPainter (adaptasi Waste/ui/icons.py).

Prioritas ikon vektor konsisten — hindari emoji sebagai ikon utama
(tampilan beda antar-Windows/font). Semua ikon digambar via QPainter ke
QPixmap transparan: dependency-free, theme-aware, tajam di DPI tinggi.
"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QWidget


def _pen(color: QColor, rect: QRectF, w_ratio: float = 0.10) -> QPen:
    p = QPen(color, max(1.0, rect.width() * w_ratio))
    p.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return p


# ------------------------------------------------------------
# Fungsi gambar — signature (p: QPainter, r: QRectF, c: QColor)
# ------------------------------------------------------------
def _gear(p: QPainter, r: QRectF, c: QColor) -> None:
    """⚙ Config — roda gigi sederhana (lingkaran + kuncup gigi)."""
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)
    cx, cy = r.center().x(), r.center().y()
    rad = r.width() * 0.28
    for i in range(8):
        ang = i * 45.0
        import math
        x = cx + (r.width() * 0.38) * math.cos(math.radians(ang))
        y = cy + (r.width() * 0.38) * math.sin(math.radians(ang))
        p.drawEllipse(QRectF(x - rad * 0.30, y - rad * 0.30,
                             rad * 0.60, rad * 0.60))
    p.setPen(QPen(c, max(1.0, r.width() * 0.10)))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(QRectF(cx - rad, cy - rad, rad * 2, rad * 2))


def _play(p: QPainter, r: QRectF, c: QColor) -> None:
    """🚀 Proses — segitiga play."""
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)
    x0 = r.left() + r.width() * 0.30
    y0 = r.top() + r.height() * 0.22
    w, h = r.width() * 0.48, r.height() * 0.56
    pts = [QPoint(int(x0), int(y0)),
           QPoint(int(x0 + w), int(y0 + h / 2)),
           QPoint(int(x0), int(y0 + h))]
    from PySide6.QtGui import QPolygon
    p.drawPolygon(QPolygon(pts))


def _stop(p: QPainter, r: QRectF, c: QColor) -> None:
    """⏹ Stop — persegi."""
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)
    m = r.width() * 0.28
    p.drawRect(r.adjusted(m, m, -m, -m))


def _table(p: QPainter, r: QRectF, c: QColor) -> None:
    """🧮 Pivot — grid tabel."""
    p.setPen(_pen(c, r))
    p.setBrush(Qt.BrushStyle.NoBrush)
    m = r.width() * 0.14
    p.drawRect(r.adjusted(m, m, -m, -m))
    xm = r.left() + r.width() * 0.14 + r.width() * 0.30
    ym = r.top() + r.height() * 0.14 + r.height() * 0.34
    p.drawLine(QPoint(int(xm), int(r.top() + m)),
               QPoint(int(xm), int(r.bottom() - m)))
    p.drawLine(QPoint(int(r.left() + m), int(ym)),
               QPoint(int(r.right() - m), int(ym)))


def _package(p: QPainter, r: QRectF, c: QColor) -> None:
    """📦 Deviasi GR — kotak kemasan (kubus depan)."""
    p.setPen(_pen(c, r, 0.09))
    p.setBrush(Qt.BrushStyle.NoBrush)
    w, h = r.width() * 0.56, r.height() * 0.56
    x0 = r.left() + (r.width() - w) / 2
    y0 = r.top() + (r.height() - h) / 2 + r.height() * 0.06
    p.drawRect(QRectF(x0, y0, w, h))
    p.drawLine(QPoint(int(x0), int(y0 + h * 0.3)),
               QPoint(int(x0 + w), int(y0 + h * 0.3)))


def _puzzle(p: QPainter, r: QRectF, c: QColor) -> None:
    """🧩 Deviasi PCS — keping puzzle (persegi + kuncup)."""
    p.setPen(_pen(c, r, 0.09))
    p.setBrush(Qt.BrushStyle.NoBrush)
    w = r.width() * 0.52
    x0 = r.left() + r.width() * 0.16
    y0 = r.top() + r.height() * 0.24
    p.drawRect(QRectF(x0, y0, w, w))
    p.drawEllipse(QRectF(x0 + w * 0.25 - w * 0.14, y0 - w * 0.20,
                         w * 0.28, w * 0.28))
    p.drawEllipse(QRectF(x0 + w + w * 0.25 - w * 0.14, y0 + w * 0.30,
                         w * 0.28, w * 0.28))


def _radar(p: QPainter, r: QRectF, c: QColor) -> None:
    """🚨 Radar Anomali — gelombang radar + jarum."""
    p.setPen(_pen(c, r, 0.08))
    p.setBrush(Qt.BrushStyle.NoBrush)
    cx, cy = r.center().x(), r.bottom() - r.height() * 0.18
    for rr in (0.22, 0.40, 0.58):
        rad = r.width() * rr
        p.drawArc(QRectF(cx - rad, cy - rad, rad * 2, rad * 2), 0, 90 * 16)
    p.setPen(QPen(c, max(1.4, r.width() * 0.11)))
    p.drawLine(QPoint(int(cx), int(cy)),
               QPoint(int(cx + r.width() * 0.36),
                      int(cy - r.height() * 0.36)))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)
    p.drawEllipse(QRectF(cx - 2, cy - 2, 4, 4))


def _export(p: QPainter, r: QRectF, c: QColor) -> None:
    """📤 Rekap/Export — panah keluar + nampan."""
    p.setPen(QPen(c, max(1.4, r.width() * 0.12)))
    cx = r.center().x()
    p.drawLine(QPoint(int(cx), int(r.top() + r.height() * 0.22)),
               QPoint(int(cx), int(r.top() + r.height() * 0.60)))
    p.drawLine(QPoint(int(cx - r.width() * 0.16), int(r.top() + r.height() * 0.40)),
               QPoint(int(cx), int(r.top() + r.height() * 0.22)))
    p.drawLine(QPoint(int(cx + r.width() * 0.16), int(r.top() + r.height() * 0.40)),
               QPoint(int(cx), int(r.top() + r.height() * 0.22)))
    p.drawLine(QPoint(int(r.left() + r.width() * 0.18), int(r.bottom() - r.height() * 0.24)),
               QPoint(int(r.right() - r.width() * 0.18), int(r.bottom() - r.height() * 0.24)))


def _coins(p: QPainter, r: QRectF, c: QColor) -> None:
    """💰 Nominal — dua koin."""
    p.setPen(_pen(c, r, 0.09))
    p.setBrush(Qt.BrushStyle.NoBrush)
    d = r.width() * 0.40
    p.drawEllipse(QRectF(r.left() + r.width() * 0.10, r.top() + r.height() * 0.30, d, d))
    p.drawEllipse(QRectF(r.left() + r.width() * 0.38, r.top() + r.height() * 0.30, d, d))


def _check_circle(p: QPainter, r: QRectF, c: QColor) -> None:
    """☑ Follow Up — lingkaran + centang."""
    p.setPen(_pen(c, r, 0.11))
    p.setBrush(Qt.BrushStyle.NoBrush)
    m = r.width() * 0.14
    p.drawEllipse(r.adjusted(m, m, -m, -m))
    p.setPen(QPen(c, max(1.4, r.width() * 0.13)))
    x1 = r.left() + r.width() * 0.30
    y1 = r.center().y()
    x2 = r.left() + r.width() * 0.44
    y2 = r.top() + r.height() * 0.62
    x3 = r.left() + r.width() * 0.72
    y3 = r.top() + r.height() * 0.34
    p.drawLine(QPoint(int(x1), int(y1)), QPoint(int(x2), int(y2)))
    p.drawLine(QPoint(int(x2), int(y2)), QPoint(int(x3), int(y3)))


def _cart(p: QPainter, r: QRectF, c: QColor) -> None:
    """🛒 Rincian PO — kereta belanja."""
    p.setPen(QPen(c, max(1.2, r.width() * 0.10)))
    p.setBrush(Qt.BrushStyle.NoBrush)
    x1, y1 = r.left() + r.width() * 0.12, r.top() + r.height() * 0.22
    x2, y2 = r.left() + r.width() * 0.24, r.top() + r.height() * 0.22
    p.drawLine(QPoint(int(x1), int(y1)), QPoint(int(x2), int(y2)))
    p.drawLine(QPoint(int(x2), int(y2)),
               QPoint(int(r.left() + r.width() * 0.34), int(r.top() + r.height() * 0.52)))
    p.drawLine(QPoint(int(r.left() + r.width() * 0.34), int(r.top() + r.height() * 0.52)),
               QPoint(int(r.right() - r.width() * 0.16), int(r.top() + r.height() * 0.52)))
    p.drawLine(QPoint(int(r.left() + r.width() * 0.36), int(r.top() + r.height() * 0.34)),
               QPoint(int(r.left() + r.width() * 0.44), int(r.top() + r.height() * 0.52)))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)
    d = r.width() * 0.13
    p.drawEllipse(QRectF(r.left() + r.width() * 0.38, r.top() + r.height() * 0.62, d, d))
    p.drawEllipse(QRectF(r.left() + r.width() * 0.62, r.top() + r.height() * 0.62, d, d))


def _refresh(p: QPainter, r: QRectF, c: QColor) -> None:
    """↻ Refresh — panah melingkar."""
    p.setPen(_pen(c, r, 0.11))
    p.setBrush(Qt.BrushStyle.NoBrush)
    m = r.width() * 0.18
    p.drawArc(r.adjusted(m, m, -m, -m), 30 * 16, 280 * 16)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)
    ax = r.center().x() + r.width() * 0.28
    ay = r.top() + r.height() * 0.24
    d = r.width() * 0.16
    p.drawEllipse(QRectF(ax - d / 2, ay - d / 2, d, d))


def _save(p: QPainter, r: QRectF, c: QColor) -> None:
    """💾 Save/export utama — disket."""
    p.setPen(_pen(c, r, 0.09))
    p.setBrush(Qt.BrushStyle.NoBrush)
    m = r.width() * 0.16
    p.drawRect(r.adjusted(m, m, -m, -m))
    p.drawRect(QRectF(r.left() + r.width() * 0.34, r.top() + m,
                      r.width() * 0.32, r.height() * 0.26))
    p.drawRect(QRectF(r.left() + r.width() * 0.30, r.top() + r.height() * 0.52,
                      r.width() * 0.40, r.height() * 0.24))


def _folder(p: QPainter, r: QRectF, c: QColor) -> None:
    """📂 Folder."""
    p.setPen(_pen(c, r, 0.09))
    p.setBrush(Qt.BrushStyle.NoBrush)
    y0 = r.top() + r.height() * 0.28
    p.drawRect(QRectF(r.left() + r.width() * 0.12, y0,
                      r.width() * 0.76, r.height() * 0.46))
    p.drawRect(QRectF(r.left() + r.width() * 0.12, r.top() + r.height() * 0.18,
                      r.width() * 0.34, r.height() * 0.14))


def _expand(p: QPainter, r: QRectF, c: QColor) -> None:
    """⤢ Perbesar tabel — panah diagonal ganda."""
    p.setPen(QPen(c, max(1.4, r.width() * 0.11)))
    p.drawLine(QPoint(int(r.left() + r.width() * 0.22), int(r.top() + r.height() * 0.44)),
               QPoint(int(r.left() + r.width() * 0.22), int(r.top() + r.height() * 0.22)))
    p.drawLine(QPoint(int(r.left() + r.width() * 0.22), int(r.top() + r.height() * 0.22)),
               QPoint(int(r.left() + r.width() * 0.44), int(r.top() + r.height() * 0.22)))
    p.drawLine(QPoint(int(r.right() - r.width() * 0.22), int(r.bottom() - r.height() * 0.44)),
               QPoint(int(r.right() - r.width() * 0.22), int(r.bottom() - r.height() * 0.22)))
    p.drawLine(QPoint(int(r.right() - r.width() * 0.22), int(r.bottom() - r.height() * 0.22)),
               QPoint(int(r.right() - r.width() * 0.44), int(r.bottom() - r.height() * 0.22)))


def _fullscreen(p: QPainter, r: QRectF, c: QColor) -> None:
    """⛶ Layar penuh — empat sudut."""
    p.setPen(QPen(c, max(1.2, r.width() * 0.10)))
    m = r.width() * 0.20
    s = r.width() * 0.20
    for (cx, cy, dx, dy) in ((m, m, 1, 1), (r.right() - m, m, -1, 1),
                             (m, r.bottom() - m, 1, -1),
                             (r.right() - m, r.bottom() - m, -1, -1)):
        p.drawLine(QPoint(int(cx), int(cy + dy * s / 2)), QPoint(int(cx), int(cy)))
        p.drawLine(QPoint(int(cx), int(cy)), QPoint(int(cx + dx * s / 2), int(cy)))


def _columns(p: QPainter, r: QRectF, c: QColor) -> None:
    """◱ Kolom — tiga batang vertikal (show/hide kolom)."""
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)
    w = r.width() * 0.16
    gap = r.width() * 0.16
    x0 = r.left() + r.width() * 0.12
    for i, h in enumerate((0.44, 0.64, 0.36)):
        p.drawRect(QRectF(x0 + i * (w + gap),
                          r.top() + (r.height() * (1 - h)) / 2 + r.height() * 0.08,
                          w, r.height() * h * 0.84))


def _fit(p: QPainter, r: QRectF, c: QColor) -> None:
    """↔ Auto-fit — panah horizontal ganda."""
    p.setPen(QPen(c, max(1.4, r.width() * 0.11)))
    cy = r.center().y()
    p.drawLine(QPoint(int(r.left() + r.width() * 0.14), int(cy)),
               QPoint(int(r.right() - r.width() * 0.14), int(cy)))
    p.drawLine(QPoint(int(r.left() + r.width() * 0.14), int(cy)),
               QPoint(int(r.left() + r.width() * 0.28), int(cy - r.height() * 0.16)))
    p.drawLine(QPoint(int(r.left() + r.width() * 0.14), int(cy)),
               QPoint(int(r.left() + r.width() * 0.28), int(cy + r.height() * 0.16)))
    p.drawLine(QPoint(int(r.right() - r.width() * 0.14), int(cy)),
               QPoint(int(r.right() - r.width() * 0.28), int(cy - r.height() * 0.16)))
    p.drawLine(QPoint(int(r.right() - r.width() * 0.14), int(cy)),
               QPoint(int(r.right() - r.width() * 0.28), int(cy + r.height() * 0.16)))


def _funnel(p: QPainter, r: QRectF, c: QColor) -> None:
    """⧩ Filter — corong."""
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)
    w = r.width() * 0.72
    x0 = r.left() + (r.width() - w) / 2
    from PySide6.QtGui import QPolygon
    pts = [QPoint(int(x0), int(r.top() + r.height() * 0.20)),
           QPoint(int(x0 + w), int(r.top() + r.height() * 0.20)),
           QPoint(int(x0 + w * 0.58), int(r.top() + r.height() * 0.56)),
           QPoint(int(x0 + w * 0.58), int(r.bottom() - r.height() * 0.20)),
           QPoint(int(x0 + w * 0.42), int(r.bottom() - r.height() * 0.20)),
           QPoint(int(x0 + w * 0.42), int(r.top() + r.height() * 0.56))]
    p.drawPolygon(QPolygon(pts))


def _search(p: QPainter, r: QRectF, c: QColor) -> None:
    """🔍 Cari — lup."""
    p.setPen(_pen(c, r, 0.11))
    p.setBrush(Qt.BrushStyle.NoBrush)
    d = r.width() * 0.52
    p.drawEllipse(QRectF(r.left() + r.width() * 0.10, r.top() + r.height() * 0.10, d, d))
    p.setPen(QPen(c, max(1.6, r.width() * 0.14)))
    p.drawLine(QPoint(int(r.left() + r.width() * 0.58), int(r.top() + r.height() * 0.58)),
               QPoint(int(r.right() - r.width() * 0.10), int(r.bottom() - r.height() * 0.10)))


def _warning(p: QPainter, r: QRectF, c: QColor) -> None:
    """⚠ Peringatan — segitiga seru."""
    p.setPen(_pen(c, r, 0.10))
    p.setBrush(Qt.BrushStyle.NoBrush)
    from PySide6.QtGui import QPolygon
    pts = [QPoint(int(r.center().x()), int(r.top() + r.height() * 0.18)),
           QPoint(int(r.right() - r.width() * 0.10), int(r.bottom() - r.height() * 0.18)),
           QPoint(int(r.left() + r.width() * 0.10), int(r.bottom() - r.height() * 0.18))]
    p.drawPolygon(QPolygon(pts))
    p.setPen(QPen(c, max(1.4, r.width() * 0.12)))
    p.drawLine(QPoint(int(r.center().x()), int(r.top() + r.height() * 0.40)),
               QPoint(int(r.center().x()), int(r.top() + r.height() * 0.58)))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)
    d = r.width() * 0.09
    p.drawEllipse(QRectF(r.center().x() - d / 2, r.top() + r.height() * 0.68, d, d))


def _info(p: QPainter, r: QRectF, c: QColor) -> None:
    """ℹ Info."""
    p.setPen(_pen(c, r, 0.11))
    p.setBrush(Qt.BrushStyle.NoBrush)
    m = r.width() * 0.14
    p.drawEllipse(r.adjusted(m, m, -m, -m))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)
    d = r.width() * 0.10
    p.drawEllipse(QRectF(r.center().x() - d / 2, r.top() + r.height() * 0.28, d, d))
    p.drawRect(QRectF(r.center().x() - d / 2, r.top() + r.height() * 0.46,
                      d, r.height() * 0.22))


def _close(p: QPainter, r: QRectF, c: QColor) -> None:
    """✕ Tutup."""
    p.setPen(QPen(c, max(1.4, r.width() * 0.13)))
    m = r.width() * 0.26
    p.drawLine(QPoint(int(r.left() + m), int(r.top() + m)),
               QPoint(int(r.right() - m), int(r.bottom() - m)))
    p.drawLine(QPoint(int(r.right() - m), int(r.top() + m)),
               QPoint(int(r.left() + m), int(r.bottom() - m)))


def _sort_desc(p: QPainter, r: QRectF, c: QColor) -> None:
    """▼ Urut turun."""
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)
    from PySide6.QtGui import QPolygon
    w = r.width() * 0.6
    x0 = r.left() + (r.width() - w) / 2
    pts = [QPoint(int(x0), int(r.top() + r.height() * 0.30)),
           QPoint(int(x0 + w), int(r.top() + r.height() * 0.30)),
           QPoint(int(r.center().x()), int(r.top() + r.height() * 0.72))]
    p.drawPolygon(QPolygon(pts))


def _sort_asc(p: QPainter, r: QRectF, c: QColor) -> None:
    """▲ Urut naik."""
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c)
    from PySide6.QtGui import QPolygon
    w = r.width() * 0.6
    x0 = r.left() + (r.width() - w) / 2
    pts = [QPoint(int(r.center().x()), int(r.top() + r.height() * 0.28)),
           QPoint(int(x0 + w), int(r.top() + r.height() * 0.70)),
           QPoint(int(x0), int(r.top() + r.height() * 0.70))]
    p.drawPolygon(QPolygon(pts))


def _copy(p: QPainter, r: QRectF, c: QColor) -> None:
    """📋 Salin — dua lembar."""
    p.setPen(_pen(c, r, 0.09))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRect(QRectF(r.left() + r.width() * 0.10, r.top() + r.height() * 0.10,
                      r.width() * 0.52, r.height() * 0.52))
    p.drawRect(QRectF(r.left() + r.width() * 0.34, r.top() + r.height() * 0.36,
                      r.width() * 0.52, r.height() * 0.52))


def _broom(p: QPainter, r: QRectF, c: QColor) -> None:
    """🧹 Bersihkan — sapu (garis + sapuan)."""
    p.setPen(QPen(c, max(1.4, r.width() * 0.11)))
    p.drawLine(QPoint(int(r.left() + r.width() * 0.20), int(r.top() + r.height() * 0.16)),
               QPoint(int(r.right() - r.width() * 0.30), int(r.top() + r.height() * 0.62)))
    p.setPen(_pen(c, r, 0.08))
    p.drawLine(QPoint(int(r.left() + r.width() * 0.12), int(r.bottom() - r.height() * 0.16)),
               QPoint(int(r.right() - r.width() * 0.16), int(r.top() + r.height() * 0.56)))


def _chip(p: QPainter, r: QRectF, c: QColor) -> None:
    """Chip read-only (H mode dll) — tag kecil."""
    p.setPen(_pen(c, r, 0.09))
    p.setBrush(Qt.BrushStyle.NoBrush)
    m = r.width() * 0.10
    h = r.height() * 0.44
    p.drawRoundedRect(QRectF(r.left() + m, r.center().y() - h / 2,
                             r.width() - 2 * m, h), 3, 3)


def _target(p: QPainter, r: QRectF, c: QColor) -> None:
    """🎯 Identifikasi — crosshair target (lingkaran ganda + titik)."""
    p.setPen(_pen(c, r, 0.09))
    p.setBrush(Qt.BrushStyle.NoBrush)
    outer = QRectF(r).adjusted(r.width() * 0.08, r.height() * 0.08,
                               -r.width() * 0.08, -r.height() * 0.08)
    p.drawEllipse(outer)
    mid = QRectF(r).adjusted(r.width() * 0.24, r.height() * 0.24,
                             -r.width() * 0.24, -r.height() * 0.24)
    p.drawEllipse(mid)
    p.setBrush(c)
    dot = QRectF(r).adjusted(r.width() * 0.42, r.height() * 0.42,
                             -r.width() * 0.42, -r.height() * 0.42)
    p.drawEllipse(dot)


def _edit(p: QPainter, r: QRectF, c: QColor) -> None:
    """✏️ Edit — pensil diagonal."""
    p.setPen(_pen(c, r, 0.10))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawLine(QPoint(int(r.left() + r.width() * 0.16),
                      int(r.bottom() - r.height() * 0.16)),
               QPoint(int(r.left() + r.width() * 0.62),
                      int(r.bottom() - r.height() * 0.62)))
    # badan pensil (dua garis paralel diagonal)
    p.drawLine(QPoint(int(r.left() + r.width() * 0.30),
                      int(r.bottom() - r.height() * 0.04)),
               QPoint(int(r.right() - r.width() * 0.12),
                      int(r.top() + r.height() * 0.24)))
    p.drawLine(QPoint(int(r.left() + r.width() * 0.04),
                      int(r.bottom() - r.height() * 0.30)),
               QPoint(int(r.right() - r.width() * 0.24),
                      int(r.top() + r.height() * 0.12)))
    p.drawLine(QPoint(int(r.left() + r.width() * 0.16),
                      int(r.bottom() - r.height() * 0.16)),
               QPoint(int(r.left() + r.width() * 0.04),
                      int(r.bottom() - r.height() * 0.30)))


def _trash(p: QPainter, r: QRectF, c: QColor) -> None:
    """🗑 Hapus — tong sampah."""
    p.setPen(_pen(c, r, 0.09))
    p.setBrush(Qt.BrushStyle.NoBrush)
    # tutup
    p.drawLine(QPoint(int(r.left() + r.width() * 0.24), int(r.top() + r.height() * 0.20)),
               QPoint(int(r.right() - r.width() * 0.24), int(r.top() + r.height() * 0.20)))
    p.drawLine(QPoint(int(r.left() + r.width() * 0.38), int(r.top() + r.height() * 0.20)),
               QPoint(int(r.left() + r.width() * 0.38), int(r.top() + r.height() * 0.08)))
    p.drawLine(QPoint(int(r.left() + r.width() * 0.38), int(r.top() + r.height() * 0.08)),
               QPoint(int(r.right() - r.width() * 0.38), int(r.top() + r.height() * 0.08)))
    p.drawLine(QPoint(int(r.right() - r.width() * 0.38), int(r.top() + r.height() * 0.08)),
               QPoint(int(r.right() - r.width() * 0.38), int(r.top() + r.height() * 0.20)))
    # badan
    p.drawLine(QPoint(int(r.left() + r.width() * 0.28), int(r.top() + r.height() * 0.20)),
               QPoint(int(r.left() + r.width() * 0.34), int(r.bottom() - r.height() * 0.10)))
    p.drawLine(QPoint(int(r.right() - r.width() * 0.28), int(r.top() + r.height() * 0.20)),
               QPoint(int(r.right() - r.width() * 0.34), int(r.bottom() - r.height() * 0.10)))
    p.drawLine(QPoint(int(r.left() + r.width() * 0.28), int(r.top() + r.height() * 0.20)),
               QPoint(int(r.right() - r.width() * 0.28), int(r.top() + r.height() * 0.20)))
    p.drawLine(QPoint(int(r.left() + r.width() * 0.34), int(r.bottom() - r.height() * 0.10)),
               QPoint(int(r.right() - r.width() * 0.34), int(r.bottom() - r.height() * 0.10)))
    # garis isi
    p.setPen(_pen(c, r, 0.07))
    p.drawLine(QPoint(int(r.center().x()), int(r.top() + r.height() * 0.34)),
               QPoint(int(r.center().x()), int(r.bottom() - r.height() * 0.24)))
    p.drawLine(QPoint(int(r.left() + r.width() * 0.44), int(r.top() + r.height() * 0.34)),
               QPoint(int(r.left() + r.width() * 0.42), int(r.bottom() - r.height() * 0.24)))
    p.drawLine(QPoint(int(r.right() - r.width() * 0.44), int(r.top() + r.height() * 0.34)),
               QPoint(int(r.right() - r.width() * 0.42), int(r.bottom() - r.height() * 0.24)))


# Registri ikon — nama → fungsi gambar
_ICONS = {
    "gear": _gear, "play": _play, "stop": _stop, "table": _table,
    "package": _package, "puzzle": _puzzle, "radar": _radar,
    "export": _export, "coins": _coins, "check_circle": _check_circle,
    "cart": _cart, "refresh": _refresh, "save": _save, "folder": _folder,
    "expand": _expand, "fullscreen": _fullscreen, "columns": _columns,
    "fit": _fit, "funnel": _funnel, "search": _search, "warning": _warning,
    "info": _info, "close": _close, "sort_desc": _sort_desc,
    "sort_asc": _sort_asc, "copy": _copy, "broom": _broom, "chip": _chip,
    "target": _target, "edit": _edit, "trash": _trash,
}


def icon_pixmap(name: str, size: int = 16, color: str | None = None) -> QPixmap:
    """QPixmap ikon vektor (transparan, antialiased)."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    cp = QPainter(pm)
    cp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    fn = _ICONS.get(name)
    if fn is not None:
        try:
            fn(cp, QRectF(0, 0, size, size).adjusted(1, 1, -1, -1),
               QColor(color) if color else QColor("#0f172a"))
        except Exception:
            pass
    cp.end()
    return pm


def make_qicon(name: str, size: int = 16, color: str | None = None) -> QIcon:
    """QIcon utk QAction/QPushButton."""
    return QIcon(icon_pixmap(name, size, color))


class Icon(QWidget):
    """Widget ikon layout-able (pola Waste Icon).

    v3.23.7 — konsistensi visual zoom: ukuran ikon diskalakan dari
    ukuran dasar (``size`` = 100%) mengikuti font aktif (current_font_px)
    — dibuat SAAT zoom 70% pun langsung benar; ``zoom_refresh()``
    dipanggil ZoomManager tiap level berubah (ikon live mengikuti zoom,
    bukan hanya saat konstruksi)."""

    def __init__(self, name: str, size: int = 16,
                 color: str | None = None, parent=None) -> None:
        super().__init__(parent)
        self._name = name
        self._color = color
        self._base_size = int(size)
        self._size = int(size)
        self._apply_zoom_size()

    def _apply_zoom_size(self) -> None:
        from .theme import UI_FONT_PX, current_font_px
        z = max(11, round(self._base_size * current_font_px()
                          / UI_FONT_PX))
        if z != self._size:
            self._size = z
            self.setFixedSize(z, z)
            self.updateGeometry()

    def zoom_refresh(self) -> None:
        """Diskalakan ulang saat level zoom berubah (ZoomManager)."""
        self._apply_zoom_size()
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        fn = _ICONS.get(self._name)
        if fn is not None:
            col = (QColor(self._color) if self._color
                   else self.palette().color(self.palette().ColorRole.WindowText))
            try:
                fn(p, QRectF(0, 0, self._size, self._size).adjusted(1, 1, -1, -1), col)
            except Exception:
                pass
        p.end()
