"""Shared layout and Fluent controls for the desktop settings workspace."""
from math import cos, sin
from time import monotonic

from PySide6.QtCore import Qt, Signal, QTimer, QPropertyAnimation, QEasingCurve, QPointF
from PySide6.QtGui import QColor, QPainter, QPainterPath, QLinearGradient
from PySide6.QtWidgets import (
    QFrame, QWidget, QLabel, QVBoxLayout, QHBoxLayout, QScrollArea,
    QGraphicsOpacityEffect, QPushButton, QButtonGroup,
)
from qfluentwidgets import (
    FluentIcon as FIF, IconWidget, SegmentedWidget, SwitchButton, PrimaryPushButton,
)
from ui_theme import SurfaceCard
from learning_workflow import merge_config
from main import CONFIG_PATH


STEPS = (("runtime", "运行与浏览器"), ("account", "账号与登录"), ("learning", "学习设置"))


def label(text, role="cardMeta", wrap=False):
    widget = QLabel(text)
    widget.setObjectName(role)
    widget.setTextFormat(Qt.PlainText)
    widget.setWordWrap(wrap)
    return widget


def toggle(checked):
    switch = SwitchButton()
    switch.setOnText("")
    switch.setOffText("")
    switch.setChecked(checked)
    return switch


def picker(options, value):
    control = SegmentedWidget()
    for key, text in options:
        control.addItem(key, text)
    control.setCurrentItem(value if value in control.items else options[0][0])
    control.setFixedHeight(36)
    control.setMinimumWidth(sum(max(64, control.fontMetrics().horizontalAdvance(t) + 34) for _, t in options))
    return control


def horizontal(*widgets):
    box = QWidget()
    line = QHBoxLayout(box)
    line.setContentsMargins(0, 0, 0, 0)
    line.setSpacing(9)
    for widget in widgets:
        line.addWidget(widget)
    return box


def reveal(widget):
    """Short crossfade for conditional fields. The target owns input immediately."""
    if not widget.isVisible() or getattr(widget.window(), "cfg_reduced_motion", False):
        return
    effect = QGraphicsOpacityEffect(widget)
    widget.setGraphicsEffect(effect)
    animation = QPropertyAnimation(effect, b"opacity", effect)
    animation.setDuration(160)
    animation.setStartValue(0.0)
    animation.setEndValue(1.0)
    animation.setEasingCurve(QEasingCurve.OutCubic)
    animation.finished.connect(lambda: widget.setGraphicsEffect(None))
    animation.start()


class LearningModes(QWidget):
    currentItemChanged = Signal(str)

    def __init__(self, mode):
        super().__init__()
        row = QHBoxLayout(self)
        row.setSpacing(12)
        row.setContentsMargins(0, 0, 0, 0)
        self.group = QButtonGroup(self)
        self.items = {}
        for key, title, detail, icon in (
            ("auto", "自动学习", "集中培训与网络自学", FIF.FLAG),
            ("manual", "手动链接", "课程、专题班、训练营与考试", FIF.LINK),
        ):
            button = QPushButton()
            button.setObjectName("modeChoice")
            button.setAccessibleName(title)
            button.setAccessibleDescription(detail)
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setMinimumHeight(72)
            self.group.addButton(button)
            self.items[key] = button
            layout = QHBoxLayout(button)
            layout.setContentsMargins(18, 10, 18, 10)
            symbol = IconWidget(icon)
            symbol.setFixedSize(20, 20)
            layout.addWidget(symbol)
            text = QVBoxLayout()
            text.setSpacing(3)
            text.addWidget(label(title, "settingName"))
            text.addWidget(label(detail, "cardMeta", True))
            layout.addLayout(text, 1)
            mark = label("✓", "heroKicker")
            layout.addWidget(mark)
            for child in button.findChildren(QWidget):
                child.setAttribute(Qt.WA_TransparentForMouseEvents)
            mark.hide()
            button.toggled.connect(mark.setVisible)
            button.toggled.connect(lambda checked, value=key: self.currentItemChanged.emit(value) if checked else None)
            row.addWidget(button, 1)
        self.setCurrentItem(mode)

    def setCurrentItem(self, key):
        self.items[key].setChecked(True)

    def currentRouteKey(self):
        return "manual" if self.items["manual"].isChecked() else "auto"


class Ribbon(QFrame):
    """A narrow dotted wave behind each settings title, clipped to its card."""
    def __init__(self, title, subtitle):
        super().__init__()
        self.setMinimumHeight(100)
        column = QVBoxLayout(self)
        column.setContentsMargins(22, 16, 22, 16)
        column.setSpacing(4)
        column.addWidget(label(title, "pageTitle"))
        column.addWidget(label(subtitle, "pageSubtitle", True))
        self.timer = QTimer(self)
        self.timer.setInterval(50)
        self.timer.timeout.connect(self.update)

    def sync_motion(self):
        if self.isVisible() and not getattr(self.window(), "cfg_reduced_motion", False):
            self.timer.start()
        else:
            self.timer.stop()
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        self.sync_motion()

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def paintEvent(self, event):
        w, h = self.width(), self.height()
        dark = self.palette().window().color().lightness() < 128
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(0, 0, w, h, 20, 20)
        gradient = QLinearGradient(0, 0, w, h)
        gradient.setColorAt(0, QColor("#142939" if dark else "#ffffff"))
        gradient.setColorAt(1, QColor("#103455" if dark else "#d7efff"))
        painter.fillPath(path, gradient)
        painter.setClipPath(path)
        painter.setPen(Qt.NoPen)
        t = monotonic() * 0.85 if self.timer.isActive() else 0
        for i in range(88):
            u = i / 87
            x = w * (0.46 + 0.56 * u)
            wave = 6.8 * u - t
            center = h * (0.51 + 0.26 * cos(wave) + 0.08 * sin(t - 3 * u))
            depth = 10 + 18 * (1 + sin(7 * u + t * 0.62))
            color = QColor.fromHsvF(0.61 - 0.13 * u, 0.75, 0.95 if dark else 0.84)
            for j in range(-9, 10):
                v = j / 9
                y = center + v * depth + 5 * sin(wave + 1.9 * v)
                color.setAlphaF(min(1, u * 2.5) * (1 - 0.88 * abs(v)) * 0.87)
                painter.setBrush(color)
                painter.drawEllipse(QPointF(x, y), 1.15, 1.15)
        painter.end()


class Section(SurfaceCard):
    def __init__(self, title, icon):
        super().__init__()
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(20, 16, 20, 17)
        self.body.setSpacing(12)
        heading = QHBoxLayout()
        symbol = IconWidget(icon)
        symbol.setFixedSize(18, 18)
        heading.addWidget(symbol)
        heading.addWidget(label(title, "sectionTitle"), 1)
        self.body.addLayout(heading)

    def row(self, title, control, detail=""):
        block = QWidget(self)
        layout = QVBoxLayout(block)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(11)
        if self.body.count() > 1:
            line = QFrame()
            line.setObjectName("metricDivider")
            line.setFixedHeight(1)
            layout.addWidget(line)
        row = QHBoxLayout()
        row.setSpacing(16)
        texts = QVBoxLayout()
        texts.setSpacing(3)
        texts.addWidget(label(title, "settingName"))
        if detail:
            texts.addWidget(label(detail, "cardMeta", True))
        row.addLayout(texts, 1)
        control.setAccessibleName(title)
        row.addWidget(control)
        layout.addLayout(row)
        self.body.addWidget(block)
        return block


class SettingsPage(QWidget):
    def __init__(self, parent, route, title, subtitle):
        super().__init__(parent)
        self.setObjectName(route)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.viewport().setAutoFillBackground(False)
        self.content = QWidget()
        self.content.setMaximumWidth(846)
        self.scroll.setWidget(self.content)
        self.content.setAutoFillBackground(False)
        self.scroll.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        root.addWidget(self.scroll)
        self.body = QVBoxLayout(self.content)
        self.body.setAlignment(Qt.AlignTop)
        self.body.setContentsMargins(28, 22, 28, 26)
        self.body.setSpacing(16)
        self.ribbon = Ribbon(title, subtitle)
        self.body.addWidget(self.ribbon)
        self.guide = SurfaceCard(self.content)
        guide = QVBoxLayout(self.guide)
        guide.setContentsMargins(20, 13, 20, 15)
        top = QHBoxLayout()
        top.addWidget(label("初次设置", "sectionTitle"))
        top.addStretch()
        self.count = label("")
        top.addWidget(self.count)
        guide.addLayout(top)
        self.steps = {}
        line = QHBoxLayout()
        for i, (key, text) in enumerate(STEPS):
            if i:
                divider = QFrame()
                divider.setObjectName("metricDivider")
                divider.setFixedHeight(1)
                line.addWidget(divider, 1)
            badge = label(str(i + 1))
            badge.setFixedSize(21, 21)
            badge.setAlignment(Qt.AlignCenter)
            title = label(text)
            self.steps[key] = (badge, title)
            line.addWidget(badge)
            line.addWidget(title)
        guide.addLayout(line)
        self.body.addWidget(self.guide)
        self.guide.hide()
        self.footer = QFrame(self)
        self.footer.setObjectName("settingsFooter")
        root.addWidget(self.footer)
        outer = QHBoxLayout(self.footer)
        outer.setContentsMargins(0, 0, 0, 0)
        bar = QWidget()
        bar.setMaximumWidth(846)
        outer.addStretch()
        outer.addWidget(bar, 1)
        outer.addStretch()
        self.actions = QHBoxLayout(bar)
        self.actions.setContentsMargins(28, 13, 28, 13)
        self.feedback = label("", "cardMeta", True)
        self.actions.addWidget(self.feedback, 1)
        self.primary = PrimaryPushButton("保存")
        self.primary.setMinimumWidth(115)
        self.actions.addWidget(self.primary)
        self.primary.clicked.connect(lambda: self.save())
        self.footer.setVisible(route != "appearance")

    def showEvent(self, event):
        super().showEvent(event)
        self.sync_actions()

    def sync_actions(self):
        win = self.window()
        key = self.objectName()
        pending = win.pending_setup()
        guiding = key in self.steps and bool(pending)
        self.guide.setVisible(guiding)
        if guiding:
            self.count.setText(f"已完成 {len(STEPS) - len(pending)} / {len(STEPS)}")
            for i, (step, _) in enumerate(STEPS):
                badge, item = self.steps[step]
                badge.setText("✓" if step not in pending else str(i + 1))
                tint = "#008c88" if step not in pending else "#2374de" if step == key else "#647d93"
                badge.setStyleSheet(f"QLabel {{ color: white; background: {tint}; border-radius: 10px; font-weight: 600; }}")
                item.setObjectName("heroKicker" if step not in pending else "metricLabel" if step == key else "cardMeta")
                item.style().unpolish(item)
                item.style().polish(item)
        active = win.task_active()
        self.footer.setEnabled(not win.settings_locked())
        self.feedback.setText("保存后将安全停止当前任务，再按新设置启动。" if active else "")
        self.primary.setText("保存并重新开始" if active else "保存并继续" if guiding else "保存")
        if key == "account":
            self.validate()
        if key == "learning":
            self.secondary.setVisible(not active)
            self.secondary.setText("仅保存" if guiding else "保存")
            self.primary.setText("保存并重新开始" if active else "保存并开始")
            self.validate()

    def save(self):
        raise NotImplementedError

    def commit(self, patch):
        win = self.window()
        if win.settings_locked():
            return
        guiding = bool(win.pending_setup())
        try:
            merge_config(CONFIG_PATH, patch)
            win._load_saved_config()
        except (OSError, ValueError) as exc:
            self.feedback.setText(f"保存失败，{exc}")
            return
        win.after_save(self.objectName(), guiding)
        self.sync_actions()
        self.feedback.setText("已保存")
        return True
