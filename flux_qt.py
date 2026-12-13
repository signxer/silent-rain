"""Point-cloud book for the Qt workspace. Geometry is shared across frames."""
from functools import lru_cache
from math import cos, sin, pi, hypot

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF, QRadialGradient
from PySide6.QtWidgets import QFrame

DAY = ("#164bd8", "#137ae1", "#299dee", "#007e9e", "#00a6b2", "#00bda8")
NIGHT = ("#286bff", "#42abff", "#9cebff", "#03afbf", "#23e5d6", "#a0fff2")


@lru_cache(maxsize=1)
def _sheets():
    columns = []
    for side in (-1, 1):
        for i in (range(34, -1, -1) if side < 0 else range(35)):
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


def _inside(shape, x, y):
    """Silhouettes in the same 2.5-point coordinate grid as SwiftUI FluxSymbol."""
    def line(ax, ay, bx, by, radius):
        dx, dy = bx - ax, by - ay
        u = min(1, max(0, ((x-ax)*dx + (y-ay)*dy) / (dx*dx + dy*dy)))
        return hypot(x-ax-u*dx, y-ay-u*dy) <= radius

    if shape == "key":
        return (29 <= hypot(x+55, y+40) <= 60 or line(-16, -10, 98, 77, 16)
                or line(58, 47, 39, 72, 12) or line(91, 72, 73, 96, 12))
    if shape == "scan":
        a, b = abs(x), abs(y)
        row = int((y+60)/42)
        return (68 <= a <= 111 and 76 <= b <= 92 or 95 <= a <= 111 and 51 <= b <= 92
                or abs(y-(row-1)*42) <= 10 and (abs(x+64) <= 10 or -38 <= x <= (34 if row == 2 else 76)))
    if shape == "sync":
        a, b = (-x if y > 0 else x), -abs(y)
        return (abs(hypot(a, b)-77) <= 12 and b <= -12 and (a < 0 or b < -38)
                or -39-(a-26)*0.46 <= b <= min(-9+(a-79)*0.57, -9-(a-79)*4.3))
    if shape == "check":
        return (line(-83, 0, -26, 56, 17) or line(-26, 56, 94, -67, 17)
                or abs(hypot(x, y)-100) < 5 and (x < 0 or y > 0) and abs(y) > 22)
    if shape == "pause":
        return line(-38, -66, -38, 66, 19) or line(38, -66, 38, 66, 19)
    if shape == "warning":
        return line(0, -76, 0, 20, 17) or hypot(x, y-72) < 19 or abs(hypot(x, y)-104) < 6
    raise ValueError(shape)


@lru_cache(maxsize=6)
def _pattern(shape):
    cells = {(i, j) for i in range(-55, 56) for j in range(-44, 45)
             if _inside(shape, i*2.5, j*2.5)}
    result = []
    for i, j in sorted(cells):
        depth = 0
        for d in range(1, 5):
            if not all(p in cells for p in ((i-d,j), (i+d,j), (i,j-d), (i,j+d))):
                break
            depth += 1
        seed = i*271 + j*79
        fringe = (1-depth/4)**2
        noise = sin(seed*34.7)
        result.append((i*2.5, j*2.5, seed, fringe*(9+8*noise), fringe, noise))
    return result


def _symbol_points(shape, t):
    if shape == "book":
        for side, u, arch, points in _sheets():
            phase = t*1.05 + side*0.75
            dx = 9*arch*side*sin(phase-4*u)
            curl = 10*arch*cos(phase-4*u)
            lift = 10*u*sin(phase-2*u)
            dy = 11*arch*sin(phase-4*u) + 2.5*sin(t*0.9) - lift
            scan = 0.52 * max(0, cos(4.5*u - t*1.7 + side*0.3))**14
            light = 0.21*sin(5*u + phase) + scan
            for x, y, v, tone, faded in points:
                shade = tone + light
                level = 3 if faded else 2 if shade > 0.89 else 1 if shade > 0.45 else 0
                yield x+dx+v*curl, y+dy+v*(curl+0.4*lift), level
        return
    angle = t*1.4 if shape == "sync" else 0.035*sin(t*1.4)
    c, s = 0.92*cos(angle), 0.92*sin(angle)
    scan = 88*sin(t*2.1) if shape == "scan" else 118*sin(t*1.5)
    for x, y, seed, halo, fringe, noise in _pattern(shape):
        dx = x*c-y*s + halo*sin(seed+t*0.7)
        dy = y*c+x*s + halo*cos(seed*2.15-t*0.52) + 3*sin(t*1.6+x*0.01)
        sweep = abs((y if shape == "scan" else x)-scan)
        level = 3 if fringe > 0.65 else 2 if sweep < 12 else 1 if noise+y/85 > 0 else 0
        yield dx, dy, level


class ParticleCard(QFrame):
    """Animate only the artwork, leaving the dashboard and text undisturbed."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.time = 0.0
        self.symbol = "book"
        self._source = None
        self._changed = 0.0

    def set_symbol(self, symbol, animate=True):
        if symbol != self.symbol:
            self._source = list(self._points()) if animate and self.isVisible() else None
            self._changed = self.time
            self.symbol = symbol
        if not animate:
            self._source = None
        self.update()

    def _points(self):
        t = self.time
        fraction = min(1.0, (t - self._changed) / 0.85)
        if not self._source or fraction >= 1:
            self._source = None
            yield from _symbol_points(self.symbol, t)
            return
        # Retarget from the visible positions, including interrupted transitions.
        target = list(_symbol_points(self.symbol, t))
        origin = self._source
        size = max(len(origin), len(target))
        blend = fraction**2 * (3 - 2*fraction)
        spread = 2*blend*(1-blend)
        for i in range(size):
            ax, ay, a = origin[i*len(origin)//size]
            bx, by, b = target[i*len(target)//size]
            seed = i*79
            yield (ax+(bx-ax)*blend + spread*29*sin(seed+t),
                   ay+(by-ay)*blend + spread*43*cos(seed*1.3+t), a if blend < 0.5 else b)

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
        cx, cy = w*0.757, (h-26)*0.50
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
        k = max(0.05, min((h-26)/260, w/850))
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
        for x, y, level in self._points():
            buckets[(0 if x < 0 else 4) + level].append(QPointF(x, y))
        for i, points in enumerate(buckets):
            shade = i % 4
            ink = QColor(palette[(i//4)*3 + min(shade, 2)])
            ink.setAlpha((181, 213, 253, 74)[shade])
            painter.setPen(QPen(ink, (1.95, 2.15, 2.5, 1.7)[shade], Qt.SolidLine, Qt.SquareCap))
            painter.drawPoints(points)


class TaskProgressRail(QFrame):
    """The phase is event-driven. The clock moves the light, never the task."""
    STEPS = {
        "browser": (0, "启动浏览器", "key"), "login": (0, "登录中", "key"),
        "manual_login": (0, "等待登录", "key"), "syncing": (1, "同步学时", "sync"),
        "central": (1, "采集中", "scan"), "online": (1, "采集中", "scan"),
        "manual": (1, "采集中", "scan"), "study": (2, "学习中", "book"),
        "final_sync": (3, "同步结果", "sync"),
    }

    def __init__(self, card):
        super().__init__(card)
        self.setFixedHeight(26)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.card = card
        self.phase = "idle"
        self.index = -1
        self.sync_only = False
        self.caption = ""
        self.active = False
        self.waiting = False

    def set_stage(self, phase):
        if phase in self.STEPS:
            self.index, self.caption, symbol = self.STEPS[phase]
            self.active = True
        elif phase in ("completed", "refreshed", "goal_reached"):
            self.index, self.caption, symbol = 3, "已结束", "check"
            self.sync_only = phase != "completed"
            self.active = False
        else:
            symbol = "pause" if phase in ("stopping", "stopped") else "warning"
            self.caption = {"stopping": "停止中", "stopped": "已停止",
                            "incomplete": "未完成"}.get(phase, "异常")
            self.active = False
        self.waiting = False
        self.phase = phase
        self.card.set_symbol(symbol, not getattr(self.window(), "cfg_reduced_motion", False))
        self.setAccessibleName("任务进度 · " + self.caption)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        dark = self.palette().window().color().lightness() < 128
        ink = QColor("#ecf6fa" if dark else "#122e43")
        dim = QColor("#a3bacc" if dark else "#526b7b")
        accent = QColor("#47ddd3" if dark else "#009c9a")
        font = self.font()
        font.setPixelSize(13)
        p.setFont(font)
        y = self.height()/2
        current = min(self.index, 2) if self.sync_only else self.index
        labels = ["登录", "同步", "结束"] if self.sync_only else ["登录", "采集", "学习", "结束"]
        error = self.phase != "idle" and not self.active and self.card.symbol != "check"
        if current >= 0:
            label = "待确认" if self.waiting else self.caption
            labels[current] = labels[current] + " · " + label if error else label
        widths = [p.fontMetrics().horizontalAdvance(label)+21 for label in labels]
        gap = (self.width()-sum(widths)-12)/(len(labels)-1)
        x = 6.0
        for i, label in enumerate(labels):
            selected = i == current
            done = i < current or (selected and self.card.symbol == "check")
            color = QColor("#eb9b34") if selected and error else accent if selected or done else dim
            if selected:
                self._halo(p, x+5, y, color, 12)
            p.setPen(QPen(color, 1.4))
            p.setBrush(color if done else Qt.NoBrush)
            p.drawEllipse(QPointF(x+5, y), 5, 5)
            if done:
                p.setPen(QPen(QColor("white"), 1.4))
                p.drawPolyline(QPolygonF([QPointF(x+2, y), QPointF(x+4, y+2), QPointF(x+8, y-2)]))
            elif selected:
                p.setBrush(color)
                p.drawEllipse(QPointF(x+5, y), 2, 2)
            font.setBold(selected)
            p.setFont(font)
            p.setPen(ink if selected else dim)
            p.drawText(QPointF(x+17, y+(p.fontMetrics().ascent()-p.fontMetrics().descent())/2), label)
            x += widths[i]
            if i < len(labels)-1:
                start, end = x+6, x+gap-9
                trail = QColor(accent if done or selected and self.active else dim)
                trail.setAlpha(205 if done else 122 if self.active and selected else 55)
                p.setPen(QPen(trail, 1.4))
                p.drawLine(QPointF(start, y), QPointF(end, y))
                if selected and self.active and not self.waiting:
                    t = self.card.time
                    px = start + (end-start) * ((t/2.4+0.38) % 1)
                    self._halo(p, px, y, accent, 11)
                    for j in range(24):
                        if px-j*2 < start:
                            break
                        color = QColor("#ffffff" if not j else "#26cabd" if j%3 else "#459bfc")
                        color.setAlpha(255-10*j)
                        p.setPen(QPen(color, 4 if not j else 2.6-j/14))
                        p.drawPoint(QPointF(px-j*2, y+sin(t*4+j*2.4)*j/3))
                x += gap
        p.end()

    @staticmethod
    def _halo(p, x, y, color, radius):
        glow = QRadialGradient(x, y, radius)
        tint = QColor(color)
        tint.setAlpha(130)
        glow.setColorAt(0, tint)
        tint.setAlpha(0)
        glow.setColorAt(1, tint)
        p.setBrush(glow)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(x, y), radius, radius)
