"""Bounded, searchable session log for the Qt workspace."""
from collections import deque
from datetime import datetime
from html import escape

from PySide6.QtCore import QTimer, Signal
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QVBoxLayout
from qfluentwidgets import (ComboBox, FluentIcon as FIF, LineEdit, PlainTextEdit,
                            TransparentToolButton)


class LogDock(QFrame):
    closeRequested = Signal()
    expansionChanged = Signal()
    levels = ("信息", "成功", "警告", "错误")
    colors = (("#196BCC", "#007D75", "#A46200", "#B93745"),
              ("#7ABFFF", "#59E6D3", "#FFC070", "#FF8793"))

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("surfaceCard")
        self.entries = deque(maxlen=500)
        self.refresh = QTimer(self, interval=90, singleShot=True)
        self.refresh.timeout.connect(self._render)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 9, 16, 10)
        layout.setSpacing(6)
        header = QHBoxLayout()
        layout.addLayout(header)
        title = QLabel("运行日志")
        title.setObjectName("cardTitle")
        header.addWidget(title)
        self.count = QLabel()
        self.count.setObjectName("cardMeta")
        header.addWidget(self.count)
        header.addStretch()
        self.filter = ComboBox()
        self.filter.addItems(["全部", *self.levels])
        self.filter.currentIndexChanged.connect(self._render)
        header.addWidget(self.filter)
        self.search = LineEdit()
        self.search.setPlaceholderText("搜索日志")
        self.search.setClearButtonEnabled(True)
        self.search.setFixedWidth(166)
        self.search.textChanged.connect(self._render)
        header.addWidget(self.search)

        def button(icon, title, callback):
            control = TransparentToolButton(icon)
            control.setToolTip(title)
            control.setAccessibleName(title)
            control.clicked.connect(callback)
            header.addWidget(control)
            return control

        self.follow = button(FIF.DOWN, "跟随最新日志", self._render)
        self.follow.setCheckable(True)
        self.follow.setChecked(True)
        button(FIF.COPY, "复制筛选结果", self._copy)
        self.expand = button(FIF.FULL_SCREEN, "展开日志面板", self._resize)
        self.expand.setCheckable(True)
        button(FIF.CLOSE, "收起日志", lambda: self.closeRequested.emit())
        self.view = PlainTextEdit()
        self.view.setReadOnly(True)
        self.view.setPlaceholderText("等待运行日志")
        self.view.setStyleSheet("QPlainTextEdit { background: transparent; border: none; font-size: 13px; }")
        layout.addWidget(self.view, 1)

    @property
    def expanded(self):
        return self.expand.isChecked()

    def _resize(self):
        self.expand.setToolTip("恢复高度" if self.expanded else "展开日志面板")
        self.expansionChanged.emit()

    def add(self, msg, style):
        words = str(style).lower().split()
        level = next((i for key, i in (("red", 3), ("error", 3), ("yellow", 2), ("warning", 2), ("green", 1), ("success", 1)) if key in words), 0)
        self.entries.append((datetime.now().strftime("%H:%M:%S"), level, str(msg)))
        if self.isVisible() and self.follow.isChecked() and not self.refresh.isActive():
            self.refresh.start()
        return level

    def showEvent(self, event):
        super().showEvent(event)
        self._render()

    def _render(self):
        self.refresh.stop()
        needle = self.search.text().casefold().strip()
        selected = self.filter.currentIndex() - 1
        dark = QApplication.instance().palette().color(QPalette.Window).lightness() < 128
        colors = self.colors[dark]
        muted = "#A1BCD6" if dark else "#526B81"
        rows = []
        for stamp, level, message in self.entries:
            if (selected >= 0 and level != selected) or needle not in message.casefold():
                continue
            rows.append(f'<span style="color:{muted}">{stamp}</span>　'
                        f'<b style="color:{colors[level]}">●　{self.levels[level]}</b>　'
                        + escape(message).replace("\n", "<br>"))
        self.count.setText(f"{len(rows)} / {len(self.entries)}")
        self.view.setPlaceholderText("没有匹配的日志" if self.entries else "等待运行日志")
        self.view.clear()
        if rows:
            self.view.appendHtml("<br>".join(rows))
        if self.follow.isChecked():
            bar = self.view.verticalScrollBar()
            bar.setValue(bar.maximum())

    def _copy(self):
        if self.refresh.isActive():
            self._render()
        QApplication.clipboard().setText(self.view.toPlainText())
