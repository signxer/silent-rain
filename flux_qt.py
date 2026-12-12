"""Point-cloud book for the Qt workspace. Geometry is shared across frames."""
from functools import lru_cache
from math import cos, sin, pi

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF, QRadialGradient
from PySide6.QtWidgets import QFrame

DAY = ("#164bd8", "#137ae1", "#299dee", "#007e9e", "#00a6b2", "#00bda8")
NIGHT = ("#286bff", "#42abff", "#9cebff", "#03afbf", "#23e5d6", "#a0fff2")


@lru_cache(maxsize=1)
def _sheets():
    columns = []
    for side in (-1, 1):
        for i in range(35):
            u = i / 34
            arch = sin(pi * u)
            bend = 1 - (1 - u)**3
            top = -53 - 53 * bend - 5 * u
            bottom = 109 - (43 if side < 0 else 37) * bend - 5 * u
            points = []
            for j in range(46):
                v = j / 45
                edge = max(0, 1 - min(u*14, (1-u)*6, v*9, (1-v)*9))
                seed = (i*271 + j*79) * side
                scatter = edge**2 * (0.55 + 0.45*sin(seed*34.7)) * (0.32 + 0.55*u)
                corner = max(0, 1-min(v, 1-v)*5)
                width = (137 if side < 0 else 125)*u - 15*corner**2*u*u
                x = 5 + 6*sin(v*pi) + side*(3 + width) + scatter*25*sin(seed)
                y = top + (bottom-top)*v + scatter*18*cos(seed*2.15)
                points.append((x, y, v, 0.62*(1-v) + 0.28*u, edge > 0.57))
            columns.append((side, u, arch, points))
    return columns


class ParticleCard(QFrame):
    """Animate only the artwork, leaving the dashboard and text undisturbed."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.time = 0.0

    def set_phase(self, t):
        self.time = t
        start = int(self.width() * 0.47)
        self.update(start, 0, self.width() - start, self.height())

    def paintEvent(self, event):
        w, h = self.width(), self.height()
        dark = self.palette().window().color().lightness() < 128
        colors = NIGHT if dark else DAY
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        card = QPainterPath()
        card.addRoundedRect(0, 0, w, h, 20, 20)
        p.setClipPath(card)
        p.fillPath(card, QColor("#081529" if dark else "#eff7ff"))
        cx, cy = w*0.757, h*0.515
        for x, y, rgb in ((cx-73, cy+49, "#1a64eb"), (cx+88, cy-36, "#10d8c8")):
            glow = QRadialGradient(x, y, h*1.18)
            color = QColor(rgb)
            color.setAlpha(85 if dark else 52)
            glow.setColorAt(0, color)
            color.setAlpha(0)
            glow.setColorAt(1, color)
            p.fillPath(card, glow)
        if event.rect().right() > w*0.47:
            self._draw_field(p, w, h, cx, cy, colors)
        p.end()

    def _draw_field(self, painter, w, h, cx, cy, palette):
        t = self.time
        k = min(h/280, w/850)
        painter.translate(cx, cy)
        painter.scale(k, k)
        for layer in range(2):
            ribbons = [QPolygonF() for _ in range(5)]
            for i in range(128):
                u = i / 127
                x = (u-0.5)*w*0.51/k
                if abs(x) < 96:
                    continue
                for j in range(10):
                    v = j/10
                    y = 42 + 48*v - 41*u + 36*sin(9*u + v*1.92 + 0.31*t + layer*2.3)
                    ribbons[min(4, i//7)].append(QPointF(x, y - 36*layer))
            ink = QColor(palette[2 + layer*2])
            for index, ribbon in enumerate(ribbons):
                ink.setAlpha(8 + 17*index)
                painter.setPen(QPen(ink, 1.5))
                painter.drawPoints(ribbon)
        buckets = [QPolygonF() for _ in range(8)]
        for side, u, arch, points in _sheets():
            phase = t*1.05 + side*0.75
            dx = 9*arch*side*sin(phase-4*u)
            curl = 10*arch*cos(phase-4*u)
            lift = 10*u*sin(phase-2*u)
            dy = 11*arch*sin(phase-4*u) + 2.5*sin(t*0.9) - lift
            scan = 0.52 * max(0, cos(4.5*u - t*1.7 + side*0.3))**14
            light = 0.21*sin(5*u + phase) + scan
            offset = 0 if side < 0 else 4
            for x, y, v, tone, faded in points:
                shade = tone + light
                index = 3 if faded else 2 if shade > 0.89 else 1 if shade > 0.45 else 0
                buckets[offset + index].append(QPointF(x+dx+v*curl, y+dy+v*(curl+0.4*lift)))
        for i, points in enumerate(buckets):
            shade = i % 4
            ink = QColor(palette[(i//4)*3 + min(shade, 2)])
            ink.setAlpha((181, 213, 253, 74)[shade])
            painter.setPen(QPen(ink, (1.95, 2.15, 2.5, 1.7)[shade], Qt.SolidLine, Qt.SquareCap))
            painter.drawPoints(points)
