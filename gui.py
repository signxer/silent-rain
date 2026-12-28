#!/usr/bin/env python3
"""润物 Moisten GUI"""
import asyncio
import json
import os
import re
import shlex
import subprocess
import time
import urllib.request
import platform
import sys
import threading
from datetime import datetime

# Keep the frozen GUI self-test isolated from actual accounts and settings.
if __name__ == "__main__" and sys.argv[1:] == ["--check-ui"]:
    import tempfile
    _check_data = tempfile.TemporaryDirectory()
    os.environ["MOISTEN_DATA_DIR"] = _check_data.name

from PySide6.QtCore import (
    Qt, QThread, Signal, QSize, QPoint, QTimer, QEvent,
    QPropertyAnimation, QParallelAnimationGroup,
    QEasingCurve, Property,
)
from PySide6.QtGui import (
    QColor, QIcon, QPainter, QPainterPath, QPen, QBrush, QFontMetrics, QLinearGradient,
    QPalette, QShortcut, QKeySequence,
)
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QStackedWidget, QTableWidgetItem,
    QHeaderView, QScrollArea, QFrame,
    QDialog, QLabel, QGraphicsEffect,
    QSizePolicy,
)

from qfluentwidgets import (
    FluentIcon as FIF,
    PrimaryPushButton, PushButton,
    LineEdit, PasswordLineEdit, SpinBox, DoubleSpinBox,
    CheckBox,
    TableWidget, ProgressBar, IndeterminateProgressBar,
    PlainTextEdit,
    SubtitleLabel, BodyLabel, CaptionLabel, StrongBodyLabel,
    InfoBar, InfoBarPosition,
    Dialog,
    NavigationInterface, NavigationItemPosition,
)

from settings_qt import SettingsPage, LearningModes, Section, toggle, picker, horizontal, label, reveal
from flux_qt import ParticleCard, TaskProgressRail
from log_dock import LogDock
from windows_update import download_package, stage_update, schedule_update
from ui_theme import (
    BrandNavigationWidget, SurfaceCard,
    RoundedGradientProgressBar, apply_theme, normalize_theme_mode, style_moisten_dialog,
)

from main import (
    AutoLearner, CONFIG_PATH, USER_CREDENTIALS_PATH,
    DEEPSEEK_DEFAULT_BASE_URL, DEEPSEEK_DEFAULT_MODEL, DeepSeekClient,
    EXAM_DELAY_PER_QUESTION_LIMIT,
    _exam_delay_bounds,
    obfuscate_secret, deobfuscate_secret, init_debug_log, debug,
)


from learning_workflow import (
    expand_manual_text, merge_config, normalized_goals, parse_manual_urls, read_config, resolve_required_goal, run_learning, sync_hours,
)


def _is_dark_theme():
    app = QApplication.instance()
    if app is None:
        return False
    return app.palette().color(QPalette.Window).lightness() < 128


class ElidedLabel(QLabel):
    """Single-line label that keeps its full text and elides to available width."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._full_text = ""
        self.setWordWrap(False)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)

    def setElidedText(self, text):
        self._full_text = str(text or "")
        self.setToolTip(self._full_text)
        self._update_elided_text()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_elided_text()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() in (QEvent.FontChange, QEvent.StyleChange, QEvent.ApplicationFontChange):
            self._update_elided_text()

    def _update_elided_text(self):
        width = max(0, self.contentsRect().width())
        shown = QFontMetrics(self.font()).elidedText(self._full_text, Qt.ElideRight, width)
        if QLabel.text(self) != shown:
            QLabel.setText(self, shown)


class _HeroSlideFadeEffect(QGraphicsEffect):
    """Animate hero text visually without moving the layout-managed widget."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._opacity = 1.0
        self._offset_y = 0.0

    def getOpacity(self):
        return self._opacity

    def setOpacity(self, value):
        self._opacity = max(0.0, min(1.0, float(value)))
        self.update()

    def getOffsetY(self):
        return self._offset_y

    def setOffsetY(self, value):
        self._offset_y = float(value)
        self.update()

    opacity = Property(float, getOpacity, setOpacity)
    offsetY = Property(float, getOffsetY, setOffsetY)

    def boundingRectFor(self, source_rect):
        return source_rect.adjusted(0, -12, 0, 12)

    def draw(self, painter):
        offset = QPoint()
        pixmap = self.sourcePixmap(
            Qt.LogicalCoordinates, offset, QGraphicsEffect.PadToEffectiveBoundingRect)
        if pixmap.isNull():
            return
        painter.save()
        painter.setOpacity(self._opacity)
        painter.translate(0, self._offset_y)
        painter.drawPixmap(offset, pixmap)
        painter.restore()


# ─── Async Thread ──────────────────────────────────────────────────


class AsyncThread(QThread):
    log_signal = Signal(str, str)
    progress_signal = Signal(dict)
    hours_signal = Signal(dict)
    identity_signal = Signal(str)
    stage_signal = Signal(str)
    done_signal = Signal(int, int, str)
    tag_request_signal = Signal(dict)
    tag_confirm_signal = Signal(list, dict)  # (saved_tags, tags_by_category)
    page_confirm_signal = Signal(int)  # last_page
    eta_reset_signal = Signal()  # worker 请求在 GUI 线程重置 ETA 状态
    browser_download_signal = Signal(object)  # True=开始, str=进度文本, False=下载结束
    exam_retry_signal = Signal(int, str, str)   # (prompt_id, 考试名称, 失败原因) → 是否重考
    exam_passed_signal = Signal(int, str, str)  # (prompt_id, 考试名称, 已通过说明) → 跳过还是再考
    exam_unanswered_signal = Signal(int, str, int, int)  # (prompt_id, 考试名, 未答数, 总题数) → 是否按未答提交

    def __init__(self, coro_func, parent=None):
        super().__init__(parent)
        self._coro_func = coro_func
        self._stop_event = threading.Event()
        self._loop = None
        self._main_task = None

    def request_stop(self):
        """请求协作式停止：学习协程在检查点主动退出"""
        self._stop_event.set()

    def cancel_pending(self):
        """在窗口退出等硬截止场景取消主协程。

        Playwright 的单次导航/等待可能还没走到业务层的停止检查点，
        仅设置 threading.Event 会让 GUI 长时间等不到线程退出。取消发生在
        worker 自己的 asyncio loop 中，仍会经过 _run_learning 的 finally 清理。
        """
        loop = self._loop
        if loop is not None and loop.is_running():
            try:
                loop.call_soon_threadsafe(self._cancel_main_task)
            except RuntimeError:
                pass

    def _cancel_main_task(self):
        task = self._main_task
        if task is not None and not task.done():
            task.cancel()

    def run(self):
        if sys.platform == "win32":
            loop = asyncio.ProactorEventLoop()
        else:
            loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        self._loop = loop
        self._main_task = loop.create_task(self._coro_func(self))
        if self._stop_event.is_set():
            self._main_task.cancel()
        try:
            loop.run_until_complete(self._main_task)
        except asyncio.CancelledError:
            # 关闭窗口/强制停止时的正常退出路径，不向日志报告为错误。
            pass
        except Exception as e:
            self.log_signal.emit(f"错误: {e}", "red")
        finally:
            # 协程异常退出时仍可能留下 refresh/预取等后台任务；先取消并等待，
            # 再关闭事件循环，避免下次启动出现 "Task was destroyed" 和页面泄漏。
            try:
                pending = asyncio.all_tasks(loop)
                for task in pending:
                    task.cancel()
                if pending:
                    loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
                loop.run_until_complete(loop.shutdown_asyncgens())
            except Exception:
                pass
            finally:
                self._main_task = None
                self._loop = None
                loop.close()


class _Sparkline(QWidget):
    """迷你趋势图：绘制学习学时随时间的变化曲线"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._points = []

    def set_data(self, points):
        self._points = list(points)
        self.update()

    def paintEvent(self, e):
        if len(self._points) < 1:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        dark = _is_dark_theme()
        if w < 10 or h < 10:
            return
        lo, hi = min(self._points), max(self._points)
        span = (hi - lo) or 1.0
        n = len(self._points)
        line_color = QColor("#58E6DB" if dark else "#078A91")
        p.setPen(QPen(line_color, 1.5))
        path = QPainterPath()
        for i, v in enumerate(self._points):
            x = i / max(1, n - 1) * (w - 6) + 3
            y = h - 3 - (v - lo) / span * (h - 6)
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
        area = QPainterPath(path)
        area.lineTo(w-3, h)
        area.lineTo(3, h)
        area.closeSubpath()
        gradient = QLinearGradient(0, 0, 0, h)
        tint = QColor(line_color)
        tint.setAlpha(95)
        gradient.setColorAt(0, tint)
        tint.setAlpha(0)
        gradient.setColorAt(1, tint)
        p.fillPath(area, gradient)
        p.drawPath(path)
        # 最后一个点高亮
        lx = (n - 1) / max(1, n - 1) * (w - 6) + 3
        ly = h - 3 - (self._points[-1] - lo) / span * (h - 6)
        p.setPen(Qt.NoPen)
        p.setBrush(line_color)
        p.drawEllipse(int(lx) - 2, int(ly) - 2, 5, 5)
        p.end()


class _GoalRing(QWidget):
    """仪表盘目标环：用轻量 QPainter 绘制，保证浅色/离屏渲染一致。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._value = 0
        self._track_color = QColor("#E2E7EF")
        self._bar_color = QColor("#1976F3")
        self.setFixedSize(58, 58)
        self._show_text = True

    def getValue(self):
        return self._value

    def setValue(self, value):
        self._value = max(0, min(100, int(value)))
        self.update()

    value = Property(int, getValue, setValue)

    def setCustomBarColor(self, primary, secondary=None):
        self._bar_color = QColor(primary)
        self.update()

    def setTextVisible(self, visible):
        self._show_text = visible

    def paintEvent(self, event):
        del event
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        dark = _is_dark_theme()
        margin = 6
        diameter = min(self.width(), self.height()) - margin * 2
        rect = (self.width() - diameter) / 2, (self.height() - diameter) / 2, diameter, diameter
        track_color = QColor("#3D4D65") if dark else self._track_color
        bar_color = QColor("#61C6FF") if dark and self._bar_color.name().lower() == "#1976f3" else self._bar_color
        text_color = QColor("#F4F7FF") if dark else QColor("#17213D")
        p.setPen(QPen(track_color, 4, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(*[int(v) for v in rect], 0, 360 * 16)
        p.setPen(QPen(bar_color, 4, Qt.SolidLine, Qt.RoundCap))
        if self._value:
            p.drawArc(*[int(v) for v in rect], 90 * 16, -int(self._value * 360 * 16 / 100))
        if not self._show_text:
            p.end()
            return
        p.setPen(text_color)
        font = p.font()
        font.setPixelSize(12)
        font.setBold(True)
        p.setFont(font)
        p.drawText(self.rect(), Qt.AlignCenter, f"{self._value}%")
        p.end()


class _MetricIcon(QWidget):
    """参考稿里的彩色线性图标，避免 QFluent 默认图标抢走视觉重点。"""

    def __init__(self, kind="bars", color="#2B83F6", parent=None):
        super().__init__(parent)
        self.kind = kind
        self.color = QColor(color)
        self.setFixedSize(28, 28)

    def paintEvent(self, event):
        del event
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pen = QPen(self.color, 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        w, h = self.width(), self.height()
        if self.kind == "clock":
            p.drawEllipse(4, 4, 20, 20)
            p.drawLine(14, 14, 14, 8)
            p.drawLine(14, 14, 19, 17)
        elif self.kind == "cap":
            p.setBrush(QBrush(self.color))
            cap = QPainterPath()
            cap.moveTo(3, 11)
            cap.lineTo(14, 5)
            cap.lineTo(25, 11)
            cap.lineTo(14, 17)
            cap.closeSubpath()
            p.drawPath(cap)
            p.drawLine(7, 14, 7, 20)
            p.drawArc(7, 14, 14, 10, 180 * 16, 180 * 16)
        elif self.kind == "laptop":
            p.setBrush(QBrush(self.color))
            p.drawRoundedRect(5, 5, 18, 14, 2, 2)
            p.drawLine(3, 22, 25, 22)
            p.drawLine(9, 22, 10, 19)
            p.drawLine(19, 22, 18, 19)
        elif self.kind == "ribbon":
            p.setBrush(QBrush(self.color))
            p.drawRoundedRect(7, 4, 14, 19, 3, 3)
            p.setPen(QPen(QColor("#FFFFFF"), 1.5, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(14, 8, 14, 15)
            p.drawLine(10.5, 11.5, 17.5, 11.5)
        elif self.kind == "target":
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(3, 3, 22, 22)
            p.drawEllipse(8, 8, 12, 12)
            p.setBrush(QBrush(self.color))
            p.drawEllipse(12, 12, 4, 4)
        elif self.kind == "book":
            p.setBrush(QBrush(self.color))
            p.drawRoundedRect(4, 5, 9, 18, 2, 2)
            p.drawRoundedRect(15, 5, 9, 18, 2, 2)
            p.setPen(QPen(QColor("#FFFFFF"), 1.2))
            p.drawLine(14, 6, 14, 23)
        else:  # bars
            p.setBrush(QBrush(self.color))
            p.drawRoundedRect(4, 16, 4, 8, 2, 2)
            p.drawRoundedRect(11, 10, 4, 14, 2, 2)
            p.drawRoundedRect(18, 4, 4, 20, 2, 2)
        p.end()


# ─── Version & Update Check ────────────────────────────────────────


def _get_version():
    """获取版本号。

    优先级：环境变量 > **macOS bundle 的 Info.plist** > VERSION 文件 > dev。
    Info.plist 优先的原因是：它由打包流程写入且随 .app 一起替换，
    不会像 VERSION 文件那样因为解压目录/残留而读到旧值。
    """
    # 1) 构建时通过环境变量注入
    v = os.environ.get("MOISTEN_VERSION", "")
    if v:
        return v.lstrip("v")

    # 2) 冻结版：读 .app/Contents/Info.plist（最可信）
    if getattr(sys, "frozen", False) and sys.platform == "darwin":
        try:
            import plistlib
            exe = os.path.abspath(sys.executable)
            for _ in range(3):                       # MacOS -> Contents -> .app
                exe = os.path.dirname(exe)
            plist = os.path.join(exe, "Contents", "Info.plist")
            if os.path.exists(plist):
                with open(plist, "rb") as f:
                    data = plistlib.load(f)
                pv = str(data.get("CFBundleShortVersionString") or "").strip()
                if pv and pv.lower() != "0.0.0":
                    return pv.lstrip("v")
        except Exception:
            pass

    # 3) VERSION 文件（源码运行 / 兜底）
    for base in (os.path.dirname(os.path.abspath(__file__)),
                 getattr(sys, "_MEIPASS", "")):
        if not base:
            continue
        vf = os.path.join(base, "VERSION")
        if os.path.exists(vf):
            try:
                with open(vf, encoding="utf-8") as f:
                    val = f.read().strip().lstrip("v")
                if val:
                    return val
            except Exception:
                pass
    return "dev"

CURRENT_VERSION = _get_version()
DOWNLOAD_URL = "https://signxer.github.io/Moisten/"
# 考试未通过时询问是否重考的倒计时（秒）；倒计时内不操作 = 不重考
EXAM_RETRY_TIMEOUT = 30

# 上次已通过时询问"跳过还是再考"的倒计时（秒）；倒计时内不操作 = 跳过不考
EXAM_PASSED_RETRY_TIMEOUT = 10

# 学习重启时等待旧 worker 退出的硬上限（秒）。浏览器卡死时 worker 可能
# 永远不退出，超过这个时间就强制放弃等待，避免界面永久停在"正在应用设置"。
RESTART_FORCE_TIMEOUT = 90


RELEASES_JSON_URL = "https://raw.githubusercontent.com/signxer/Moisten/main/releases.json"
REPO_NAME = "signxer/Moisten"

def _ver_tuple(v):
    """版本号转数字元组用于比较（1.10.0 > 1.7.0）"""
    parts = []
    for p in str(v).replace("-", ".").split("."):
        parts.append(int(p) if p.isdigit() else 0)
    return tuple(parts)


_PE_MAGIC = b"MZ"
_MACHO_MAGICS = (b"\xcf\xfa\xed\xfe", b"\xfe\xed\xfa\xcf",   # 64 位
                 b"\xce\xfa\xed\xfe", b"\xfe\xed\xfa\xce",   # 32 位
                 b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca")   # universal
_XAR_MAGIC = b"xar!"          # macOS .pkg 是 xar 归档
_ZIP_MAGIC = b"PK\x03\x04"    # macOS .zip 更新包（免密替换用）


def _looks_like_installer(path) -> bool:
    """校验下载文件是否为当前平台的有效安装包（拦代理错误页/截断文件）。

    macOS 发布物现在是 .pkg —— 它是 xar 归档，魔数 `xar!`，既不是 PE 也不是
    Mach-O。早期实现只认可执行文件魔数，于是 macOS 更新下载 100% 被判为
    「非有效安装包」，这就是 macOS 无法自动更新的直接原因。
    """
    lowered = str(path).lower()
    if lowered.endswith(".pkg"):
        try:
            with open(path, "rb") as f:
                return f.read(4) == _XAR_MAGIC
        except Exception:
            return False
    if lowered.endswith(".zip"):
        # macOS 免密自动更新下载的是 .zip。zip 的魔数是 PK\x03\x04，
        # 既不是 xar 也不是 Mach-O —— 早先漏判导致 zip 下载后 100% 被判
        # 「非有效安装包」，表现就是 macOS 永远下载不了更新。
        try:
            with open(path, "rb") as f:
                return f.read(4) == _ZIP_MAGIC
        except Exception:
            return False
    try:
        with open(path, "rb") as f:
            head = f.read(4)
    except Exception:
        return False
    if sys.platform == "win32":
        return head[:2] == _PE_MAGIC
    # macOS：Mach-O / universal binary；也允许 PE（历史上发布过 .exe 风格产物）
    return head[:2] == _PE_MAGIC or head in _MACHO_MAGICS


def _releases_json_candidates():
    """更新清单只从发布仓库和 Pages 获取，避免第三方同时控制文件和校验值。

    raw CDN 与 gh-proxy 都会缓存：刚发布新版本时，先到的可能还是旧副本。
    带时间戳可以把缓存键打散，尽量拿到最新清单。
    """
    stamp = int(time.time())
    ordered = [DOWNLOAD_URL + "releases.json", RELEASES_JSON_URL]
    return [f"{u}{'&' if '?' in u else '?'}t={stamp}" for u in ordered]


def _curl_hidden_kwargs() -> dict:
    """在 Windows GUI 程序里调 curl 时不弹出控制台窗口。"""
    if sys.platform != "win32":
        return {}
    try:
        import subprocess as _sp
        si = _sp.STARTUPINFO()
        si.dwFlags |= _sp.STARTF_USESHOWWINDOW
        si.wShowWindow = _sp.SW_HIDE
        return {"creationflags": _sp.CREATE_NO_WINDOW, "startupinfo": si}
    except Exception:
        return {}


def _fetch_via_system_curl(url: str, timeout: int = 10):
    """用系统 curl 抓取清单（兜底）。

    打包后的 Python 环境偶尔会因证书/网络栈差异导致 urllib 全部失败
    （表现为"网络正常但检查更新失败"）。macOS 与新版 Windows 都自带
    curl，它走系统网络栈，可以绕过这类问题。
    """
    import subprocess
    try:
        proc = subprocess.run(
            ["curl", "-fsSL", "--max-time", str(timeout),
             "-A", "Moisten", url],
            capture_output=True, text=True, timeout=timeout + 3,
            **_curl_hidden_kwargs(),
        )
    except Exception:
        return None
    if proc.returncode != 0 or not proc.stdout:
        return None
    try:
        return json.loads(proc.stdout)
    except Exception:
        return None


def _download_via_system_curl(url: str, dest: str, timeout: int = 600) -> bool:
    """用系统 curl 下载文件到 dest（urllib 失败时的兜底）。

    与 _fetch_via_system_curl 同因：打包后 Python 的 urllib 在部分机器上
    会因证书/网络栈问题全部失败，但系统 curl 仍可用（清单能取到、下载却
    失败就是这个原因）。
    """
    import subprocess
    try:
        proc = subprocess.run(
            ["curl", "-q", "-fsSL", "--proto", "=https", "--proto-redir", "=https",
             "--connect-timeout", "15", "--max-time", str(timeout),
             "-A", "Moisten", "-o", dest, url],
            capture_output=True, text=True, timeout=timeout + 10,
            **_curl_hidden_kwargs(),
        )
    except Exception:
        return False
    return proc.returncode == 0 and os.path.exists(dest) and os.path.getsize(dest) > 0


def fetch_releases_json(candidates=None, opener=None):
    """拉取更新清单：遍历所有候选源，取版本号最高的那一份。

    只取「第一个成功响应」是不够的——加速节点/raw CDN 可能返回旧缓存，
    于是刚发布的版本反而被判成「已是最新」。这里所有源都问一遍再比版本。
    """
    candidates = _releases_json_candidates() if candidates is None else candidates
    opener = opener or (lambda url: urllib.request.urlopen(
        urllib.request.Request(url, headers={"User-Agent": "Moisten"}), timeout=8))
    best, best_ver = None, ()
    errors = []
    for url in candidates:
        try:
            with opener(url) as resp:
                data = json.loads(resp.read().decode())
        except Exception as exc:
            # 收集失败原因：全部源失败时一并写进调试日志，避免"检查失败"无从排查
            errors.append(f"{type(exc).__name__}: {str(exc)[:120]}")
            continue
        if not isinstance(data, dict):
            errors.append("清单格式非对象")
            continue
        version = _ver_tuple(str(data.get("tag", "")).lstrip("v"))
        if best is None or version > best_ver:
            best, best_ver = data, version
    if best is None:
        # urllib 全失败：退回系统 curl（打包环境的证书/网络栈问题常见于此）
        for url in candidates:
            data = _fetch_via_system_curl(url)
            if isinstance(data, dict) and data.get("tag"):
                debug(f"更新清单经系统 curl 拉取成功: {url[:60]}")
                return data
        if errors:
            debug("更新清单拉取全部失败: " + " | ".join(errors))
    return best


def check_for_update():
    """检查是否有新版本，返回 (最新版本号, 是否需要更新, 更新日志, 下载URL)。

    注意：**拉取失败**（网络不通/全部镜像失败）与**确实已是最新**是两种
    完全不同的状态。原实现把失败也返回 (CURRENT_VERSION, False)，界面于是
    显示「已是最新版本」—— 用户看到的是错误信息（实测国内网络下所有
    GitHub 源都不可达时会一直说"已是最新"）。失败时改抛异常，由调用方
    区分展示。
    """
    data = fetch_releases_json()
    if not data:
        # 所有候选源都没拿到清单：这是"检查失败"，不是"已是最新"
        raise RuntimeError("无法获取更新清单（网络不可达或镜像均失败）")
    latest = str(data.get("tag", "")).lstrip("v")
    notes = data.get("notes", "")
    download_urls = {}
    for asset in data.get("assets", []):
        name = asset.get("name", "")
        fname = asset.get("file", "")
        if name == "Windows-zip":
            if (not re.fullmatch(r"\d+\.\d+\.\d+", latest)
                    or data.get("tag") != "v" + latest
                    or fname != f"Moisten-{latest}-Windows.zip"
                    or type(asset.get("size")) is not int or not 0 < asset["size"] <= 1024 ** 3
                    or not re.fullmatch("[a-f0-9]{64}", str(asset.get("sha256")))):
                continue
            download_urls["Windows-size"] = asset["size"]
            download_urls["Windows-sha256"] = asset["sha256"]
            download_urls["Windows-version"] = latest
        if fname and name in ("Windows-zip", "macOS-zip", "macOS"):
            download_urls[name] = f"https://github.com/{REPO_NAME}/releases/download/{data.get('tag', '')}/{fname}"
    # 数字比较：仅当线上版本严格更新才提示（避免 dev 版本被提示降级）
    if latest and _ver_tuple(latest) > _ver_tuple(CURRENT_VERSION):
        return latest, True, notes, download_urls
    return CURRENT_VERSION, False, "", {}


# ─── macOS .pkg 自动更新 ───────────────────────────────────────────
# macOS 发布物是 .pkg（pkgbuild 打的 xar 归档），安装到 /Applications 需要 root。
# 所以更新流程是：下载 .pkg → 用 installer(8) 通过系统授权对话框安装 →
# 等本进程退出后 open 新装的 .app。用户只点一次「立即更新」+ 输一次密码。

MACOS_APP_INSTALL_PATH = "/Applications/Moisten.app"
MACOS_INSTALLER = "/usr/sbin/installer"
MACOS_OSASCRIPT = "/usr/bin/osascript"


def _applescript_string(text: str) -> str:
    """转义成 AppleScript 字符串字面量（AppleScript 不支持 \\uXXXX）。"""
    return '"' + str(text).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _macos_app_bundle():
    """当前运行的 .app 路径；非打包运行（python gui.py）返回 None。"""
    if not getattr(sys, "frozen", False):
        return None
    exe = os.path.abspath(sys.executable)
    # <X>.app/Contents/MacOS/Moisten → <X>.app
    bundle = os.path.dirname(os.path.dirname(os.path.dirname(exe)))
    return bundle if bundle.endswith(".app") else None


def _install_macos_pkg(pkg_path, runner=None) -> tuple:
    """用 installer(8) 安装 .pkg，经 osascript 申请管理员权限。

    `with administrator privileges` 会弹出系统原生授权框；安装完成才返回。
    返回 (是否成功, 失败原因)：原因会写进调试日志与界面提示——之前只看
    返回布尔值，用户看到"退回手动安装"却完全不知道为什么。
    """
    runner = runner or subprocess.run
    command = f"{MACOS_INSTALLER} -pkg {shlex.quote(str(pkg_path))} -target /"
    script = f"do shell script {_applescript_string(command)} with administrator privileges"
    try:
        proc = runner([MACOS_OSASCRIPT, "-e", script],
                      capture_output=True, text=True, timeout=900)
    except Exception as exc:
        reason = f"{type(exc).__name__}: {str(exc)[:160]}"
        debug(f"installer 调用异常: {reason}")
        return False, reason
    code = getattr(proc, "returncode", 1)
    out = (getattr(proc, "stdout", "") or "").strip()
    err = (getattr(proc, "stderr", "") or "").strip()
    debug(f"installer 退出码={code} stdout={out[:200]!r} stderr={err[:300]!r}")
    if code == 0:
        return True, ""
    return False, (err or out or f"exit={code}")


def _resolve_macos_target_app():
    """要替换的 .app：优先 /Applications，其次当前运行的 bundle。"""
    if os.path.isdir(MACOS_APP_INSTALL_PATH):
        return MACOS_APP_INSTALL_PATH
    bundle = _macos_app_bundle()
    return bundle if bundle and os.path.isdir(bundle) else None


def _can_write_app(app_path) -> bool:
    """当前用户能否直接写 .app（决定能否走免密的 zip 替换更新）。"""
    try:
        if not os.path.isdir(app_path):
            return False
        probe = os.path.join(app_path, ".moisten_write_probe")
        with open(probe, "w") as f:
            f.write("")
        os.remove(probe)
        return True
    except Exception:
        return False


def _schedule_macos_zip_replace(zip_path, app_path, pid=None, popen=None) -> None:
    """免密更新：退出旧进程 → 解压 zip → 替换 .app → 启动新版。

    与 pkg 方案的区别：**不需要 root、不弹系统授权框**。前提是 .app 归当前
    用户所有（由安装包的 postinstall 设置）。VS Code / Chrome 等都是这个做法。

    用 ditto 解压（保留符号链接/权限/签名所需的扩展属性），先解到临时目录
    校验通过后再替换，避免半途失败把应用弄坏。
    """
    popen = popen or subprocess.Popen
    pid = os.getpid() if pid is None else pid
    target = shlex.quote(str(app_path))
    zpkg = shlex.quote(str(zip_path))
    script = (
        # 1) 等旧进程退出（最多 20 秒），必要时 TERM/KILL
        f"for _ in $(seq 1 40); do kill -0 {int(pid)} 2>/dev/null || break; sleep 0.5; done; "
        f"if kill -0 {int(pid)} 2>/dev/null; then kill -TERM {int(pid)} 2>/dev/null; sleep 2; fi; "
        f"if kill -0 {int(pid)} 2>/dev/null; then kill -KILL {int(pid)} 2>/dev/null; sleep 1; fi; "
        # 2) 解压到临时目录
        f"TMP=$(/usr/bin/mktemp -d /tmp/moisten_update.XXXXXX); "
        f"/usr/bin/ditto -x -k {zpkg} $TMP || exit 1; "
        # 3) 找到解出来的 .app
        f"NEW_APP=$(/usr/bin/find $TMP -maxdepth 2 -name '*.app' -type d | /usr/bin/head -1); "
        f"[ -d \"$NEW_APP\" ] || exit 1; "
        # 4) 校验：必须有可执行文件与 Info.plist
        f"[ -f \"$NEW_APP/Contents/MacOS/Moisten\" ] || exit 1; "
        f"[ -f \"$NEW_APP/Contents/Info.plist\" ] || exit 1; "
        # 5) 替换：先删旧（避免新旧结构混装），再移动
        f"/bin/rm -rf {target} || exit 1; "
        f"/bin/mv \"$NEW_APP\" {target} || exit 1; "
        f"/bin/rm -rf $TMP; "
        # 6) 启动新版
        f"/usr/bin/open {target}"
    )
    try:
        popen(["/bin/sh", "-c", script], start_new_session=True)
    except Exception:
        pass


def _schedule_macos_install_and_relaunch(pkg_path, app_path, pid=None,
                                         popen=None) -> None:
    """等旧进程退出后 **再安装** .pkg，最后打开新版 .app。

    为什么必须"先退出再安装"：installer(8) 覆盖 /Applications/Moisten.app 时，
    如果旧 .app 仍在运行，文件被占用会导致**目录被重建但内容没替换**——
    表现为更新"成功"了、重启后却还是旧版本（实测 .app 目录时间戳更新、
    而 Info.plist 与可执行文件仍是旧时间）。所以时序必须是：
        旧进程退出 → installer 安装 → open 新版
    安装需要 root，走 osascript 的 with administrator privileges 弹系统授权框。

    脱离父进程（start_new_session）以免跟着旧 app 一起被清理。
    """
    popen = popen or subprocess.Popen
    pid = os.getpid() if pid is None else pid
    target = shlex.quote(str(app_path))
    pkg = shlex.quote(str(pkg_path))
    # 1) 等旧进程退出（最多 20 秒），不行就 TERM→KILL，绝不能带病安装
    wait_and_kill = (
        f"for _ in $(seq 1 40); do kill -0 {int(pid)} 2>/dev/null || break; sleep 0.5; done; "
        f"if kill -0 {int(pid)} 2>/dev/null; then kill -TERM {int(pid)} 2>/dev/null; sleep 2; fi; "
        f"if kill -0 {int(pid)} 2>/dev/null; then kill -KILL {int(pid)} 2>/dev/null; sleep 1; fi; "
    )
    # 2) 安装（osascript 转义：命令里的双引号要转义）
    install_cmd = f"{MACOS_INSTALLER} -pkg {pkg} -target /"
    applescript_cmd = install_cmd.replace("\\", "\\\\").replace('"', '\\"')
    install = (
        f"/usr/bin/osascript -e "
        f"'do shell script \"{applescript_cmd}\" with administrator privileges'"
    )
    # 3) 启动新版
    script = wait_and_kill + install + f"; /usr/bin/open {target}"
    try:
        popen(["/bin/sh", "-c", script], start_new_session=True)
    except Exception:
        pass


def _schedule_macos_relaunch(app_path, pid=None, popen=None) -> None:
    """已安装完成时：等当前进程退出后再打开新版 .app。

    保留给"安装已落盘"的路径；安装流程请用 _schedule_macos_install_and_relaunch。
    """
    popen = popen or subprocess.Popen
    pid = os.getpid() if pid is None else pid
    target = shlex.quote(str(app_path))
    script = (
        f"for _ in $(seq 1 40); do kill -0 {int(pid)} 2>/dev/null || break; sleep 0.5; done; "
        f"if kill -0 {int(pid)} 2>/dev/null; then kill -TERM {int(pid)} 2>/dev/null; sleep 2; fi; "
        f"if kill -0 {int(pid)} 2>/dev/null; then kill -KILL {int(pid)} 2>/dev/null; sleep 1; fi; "
        f"/usr/bin/open {target}"
    )
    try:
        popen(["/bin/sh", "-c", script], start_new_session=True)
    except Exception:
        pass


class RuntimePage(SettingsPage):
    def __init__(self, win):
        super().__init__(win, "runtime", "运行与浏览器", "控制并发数量、浏览器和窗口显示方式。")
        runtime = Section("运行方式", FIF.SETTING)
        self.spin_workers = SpinBox()
        self.spin_workers.setRange(1, 20)
        self.spin_workers.setValue(win.cfg_workers)
        self.spin_workers.setFixedWidth(134)
        runtime.row("并发线程数", self.spin_workers, "可同时处理 1–20 个学习任务。")
        self.headless = toggle(win.cfg_headless)
        runtime.row("后台运行", self.headless, "自动登录时可隐藏浏览器窗口。")
        self.body.addWidget(runtime)
        browser = Section("浏览器", FIF.GLOBE)
        self.source = picker([("chrome", "本地 Chrome"), ("chromium", "内置 Chromium")], win.cfg_browser)
        browser.row("浏览器来源", self.source, "内置 Chromium 首次使用时会自动下载。")
        self.input_chrome_path = LineEdit()
        self.input_chrome_path.setFixedWidth(225)
        self.input_chrome_path.setText(win.cfg_chrome_path)
        self.input_chrome_path.setPlaceholderText("自动查找")
        browse = PushButton("选择…")
        browse.clicked.connect(self._browse_chrome)
        self.path_row = browser.row("Chrome 路径", horizontal(self.input_chrome_path, browse),
                                    "留空时自动查找本机安装位置。")
        self.path_row.setVisible(win.cfg_browser == "chrome")
        self.source.currentItemChanged.connect(self._browser_changed)
        self.body.addWidget(browser)

    def _browser_changed(self, value):
        self.path_row.setVisible(value == "chrome")
        reveal(self.path_row)

    def save(self):
        source = self.source.currentRouteKey()
        self.commit(dict(workers=self.spin_workers.value(), headless=self.headless.isChecked(),
                         browser=source, chrome_path=self.input_chrome_path.text().strip() if source == "chrome" else ""))

    def _browse_chrome(self):
        from PySide6.QtWidgets import QFileDialog
        import platform
        if platform.system() == "Windows":
            default_dir = r"C:\Program Files\Google\Chrome\Application"
        elif platform.system() == "Darwin":
            default_dir = "/Applications/Google Chrome.app/Contents/MacOS"
        else:
            default_dir = "/usr/bin"
        path, _ = QFileDialog.getOpenFileName(
            self, "选择 Chrome 可执行文件", default_dir,
            "Chrome (chrome*);;所有文件 (*)"
        )
        if path:
            self.input_chrome_path.setText(path)


class ExamPage(SettingsPage):
    api_test_signal = Signal(bool, str)

    def __init__(self, win):
        super().__init__(win, "exam", "考试答题", "管理 DeepSeek 连接、答题方式和交卷等待时间。")
        model = Section("自动答题", FIF.ROBOT)
        self.enabled_switch = toggle(win.cfg_exam_enabled)
        model.row("考试自动答题", self.enabled_switch, "关闭后，学习时会跳过考试。")
        self.input_api_key = PasswordLineEdit()
        self.input_api_key.setFixedWidth(240)
        self._key_hint()
        self.btn_test_api = PushButton("测试连接")
        self.btn_test_api.clicked.connect(self._on_test_api)
        model.row("DeepSeek API Key", horizontal(self.input_api_key, self.btn_test_api))
        self.input_model = LineEdit()
        self.input_model.setFixedWidth(240)
        self.input_model.setText(win.cfg_deepseek_model)
        model.row("模型", self.input_model)
        self.switch_thinking = toggle(win.cfg_deepseek_thinking)
        model.row("深度思考", self.switch_thinking, "开启后回答可能需要更长时间。")
        self.body.addWidget(model)
        time = Section("交卷等待", FIF.STOP_WATCH)
        self.spin_delay_min, self.spin_delay_max = DoubleSpinBox(), DoubleSpinBox()
        for spin, value in ((self.spin_delay_min, win.cfg_exam_delay_min), (self.spin_delay_max, win.cfg_exam_delay_max)):
            spin.setRange(0, int(EXAM_DELAY_PER_QUESTION_LIMIT))
            spin.setValue(value)
            spin.setFixedWidth(120)
        time.row("每题等待范围", horizontal(self.spin_delay_min, label("至"), self.spin_delay_max, label("秒")),
                 "按题量计算整场交卷等待时间。")
        self.body.addWidget(time)
        self.api_test_signal.connect(self._finish_test_api)

    def _key_hint(self):
        self.input_api_key.setPlaceholderText("已保存，留空保留原密钥" if self.window().cfg_deepseek_api_key else "请输入 API Key")

    def save(self):
        key = self.input_api_key.text().strip()
        if self.enabled_switch.isChecked() and not (key or self.window().cfg_deepseek_api_key):
            self.feedback.setText("请先填写 DeepSeek API Key。")
            self.input_api_key.setFocus()
            return
        if self.spin_delay_min.value() > self.spin_delay_max.value():
            self.feedback.setText("最短等待时间不能超过最长等待时间。")
            return
        low, high = _exam_delay_bounds(self.spin_delay_min.value(), self.spin_delay_max.value())
        self.spin_delay_min.setValue(low)
        self.spin_delay_max.setValue(high)
        patch = dict(exam_enabled=self.enabled_switch.isChecked(), deepseek_thinking=self.switch_thinking.isChecked(),
                     deepseek_model=self.input_model.text().strip() or DEEPSEEK_DEFAULT_MODEL,
                     deepseek_base_url=DEEPSEEK_DEFAULT_BASE_URL, exam_delay_min=low, exam_delay_max=high)
        if key:
            patch["deepseek_api_key"] = obfuscate_secret(key)
        if self.commit(patch):
            self.input_api_key.clear()
            self._key_hint()

    def _on_test_api(self):
        """后台线程测试 DeepSeek API Key 是否可用"""
        api_key = self.input_api_key.text().strip() or self.window().cfg_deepseek_api_key
        model = self.input_model.text().strip() or DEEPSEEK_DEFAULT_MODEL
        thinking = self.switch_thinking.isChecked()
        if not api_key:
            InfoBar.warning("提示", "请先填写 DeepSeek API Key", parent=self,
                            position=InfoBarPosition.TOP, duration=3000)
            return

        self.btn_test_api.setEnabled(False)
        self.btn_test_api.setText("测试中")

        def _work():
            message = ""
            ok = False
            try:
                client = DeepSeekClient(api_key=api_key, model=model,
                                        base_url=DEEPSEEK_DEFAULT_BASE_URL,
                                        thinking=thinking, timeout=60)
                loop = asyncio.new_event_loop()
                try:
                    # 预算不能太小：思考模式下思维链也计入 max_tokens，
                    # 太小会出现「只推理、没答案」而被误判为 Key 不可用
                    reply = loop.run_until_complete(client.chat(
                        [{"role": "user", "content": "只回复两个字：正常"}],
                        json_mode=False, max_tokens=512, retries=1))
                    ok = True
                    mode = "深度思考" if thinking else "快速作答"
                    message = f"模型 {client.model}（{mode}）响应正常：{reply.strip()[:20]}"
                finally:
                    loop.close()
            except Exception as e:
                message = str(e)[:180]
            self.api_test_signal.emit(ok, message)

        threading.Thread(target=_work, daemon=True).start()

    def _finish_test_api(self, ok, message):
        self.btn_test_api.setEnabled(True)
        self.btn_test_api.setText("测试连接")
        if ok:
            InfoBar.success("连接成功", message, parent=self,
                            position=InfoBarPosition.TOP, duration=4000)
        else:
            InfoBar.error("连接失败", message, parent=self,
                          position=InfoBarPosition.TOP, duration=6000)


class UpdatePrompt(QDialog):
    """Window-modal, with bounded release notes even on short displays."""
    def __init__(self, parent, latest, notes):
        super().__init__(parent)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle("软件更新")
        self.setMinimumWidth(450)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(12)
        layout.addWidget(label(f"发现新版本 v{latest}", "cardTitle"))
        layout.addWidget(label(f"当前版本 v{CURRENT_VERSION}"))
        if notes:
            text = label(str(notes), "updateNotes", True)
            text.setTextInteractionFlags(Qt.TextSelectableByMouse)
            text.setAlignment(Qt.AlignLeft | Qt.AlignTop)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.NoFrame)
            scroll.setWidget(text)
            text.setAutoFillBackground(False)
            scroll.setFixedHeight(min(240, max(36, text.heightForWidth(380) + 8)))
            layout.addWidget(scroll)
        buttons = QHBoxLayout()
        buttons.addStretch()
        self.cancelButton = PushButton("稍后")
        self.yesButton = PrimaryPushButton("立即更新")
        self.cancelButton.clicked.connect(self.reject)
        self.yesButton.clicked.connect(self.accept)
        buttons.addWidget(self.cancelButton)
        buttons.addWidget(self.yesButton)
        layout.addLayout(buttons)
        style_moisten_dialog(self)


class AppearancePage(SettingsPage):
    def __init__(self, win):
        super().__init__(win, "appearance", "外观与更新", "选择显示方式并管理软件更新。")
        appearance = Section("外观与动效", FIF.PALETTE)
        self.theme = picker([("auto", "跟随系统"), ("light", "浅色"), ("dark", "深色")], win.cfg_theme_mode)
        appearance.row("主题", self.theme)
        self.reduced = toggle(win.cfg_reduced_motion)
        appearance.row("减少动态效果", self.reduced, "静止粒子光场，关闭课程轮播和位移动效。")
        self.body.addWidget(appearance)
        updates = Section("软件更新", FIF.DOWNLOAD)
        self.check_button = PushButton("检查更新")
        self.check_button.setMinimumWidth(112)
        self.check_button.clicked.connect(lambda: win._check_update(manual=True))
        updates.row(f"当前版本 {CURRENT_VERSION}", self.check_button, "Windows 64 位 · x64")
        self.check_status = label("", "cardMeta", True)
        self.check_status.hide()
        updates.body.addWidget(self.check_status)
        self.body.addWidget(updates)
        shortcuts = Section("快捷键", FIF.IOT)
        for title, keys in (("开始学习", "Ctrl + Enter"), ("同步学时", "Ctrl + R"), ("运行日志", "Ctrl + Alt + L")):
            shortcuts.row(title, label(keys, "metricLabel"))
        self.body.addWidget(shortcuts)
        self.theme.currentItemChanged.connect(self.save)
        self.reduced.checkedChanged.connect(self.save)

    def show_check_status(self, message, *, busy=False):
        self.check_button.setText("检查中…" if busy else "检查更新")
        self.check_button.setEnabled(not busy)
        self.check_status.setText(message)
        self.check_status.show()

    def save(self, *_):
        win = self.window()
        mode, reduced = self.theme.currentRouteKey(), self.reduced.isChecked()
        try:
            merge_config(CONFIG_PATH, dict(theme_mode=mode, reduced_motion=reduced))
        except OSError as exc:
            InfoBar.error("无法保存外观", str(exc), parent=self)
            return
        win.cfg_theme_mode, win.cfg_reduced_motion = mode, reduced
        win.screen_dashboard.set_motion_enabled(not reduced)
        self.ribbon.sync_motion()
        apply_theme(QApplication.instance(), mode)


class LoginScreen(SettingsPage):
    def __init__(self, win):
        super().__init__(win, "account", "账号与登录", "设置登录方式并复用已保存的浏览器会话。")
        self._load_creds()
        section = Section("学习账号", FIF.PEOPLE)
        self.input_user = LineEdit()
        self.input_user.setFixedWidth(280)
        self.input_user.setText(self._saved_user)
        self.input_user.setPlaceholderText("请输入账号")
        section.row("统一认证账号", self.input_user)
        self.login_mode = picker([("auto", "自动登录"), ("manual", "手动登录")],
                                 "auto" if win.cfg_auto_login else "manual")
        section.row("登录方式", self.login_mode, "手动登录时，请在浏览器中完成登录。")
        self.input_pass = PasswordLineEdit()
        self.input_pass.setFixedWidth(280)
        self.pass_row = section.row("密码", self.input_pass, "保存时优先使用 Windows 凭据管理器。")
        self.pass_row.setVisible(win.cfg_auto_login)
        self.body.addWidget(section)
        self.input_pass.textChanged.connect(self.validate)
        self.input_user.textChanged.connect(self._password_hint)
        self._password_hint()
        self.login_mode.currentItemChanged.connect(self._toggle_password)
        self.input_pass.returnPressed.connect(self.primary.click)
        self.input_user.returnPressed.connect(lambda: self.input_pass.setFocus() if self.login_mode.currentRouteKey() == "auto" else self.primary.click())

    def _toggle_password(self, mode):
        self.pass_row.setVisible(mode == "auto")
        self.validate()
        reveal(self.pass_row)

    def validate(self, *_):
        name = self.input_user.text().strip()
        saved = self._has_password and name == self._saved_user
        self.primary.setEnabled(bool(name and (saved or self.input_pass.text() or self.login_mode.currentRouteKey() == "manual")))

    def _load_creds(self):
        data = read_config(USER_CREDENTIALS_PATH)
        self._saved_user = data.get("username", "")
        self._has_password = bool(data.get("password") or data.get("keychain"))

    def _password_hint(self):
        self.validate()
        stored = self._has_password and self.input_user.text().strip() == self._saved_user
        self.input_pass.setPlaceholderText("已保存，留空保留原密码" if stored else "请输入密码")

    def save(self):
        if self.window().settings_locked():
            return
        guiding = bool(self.window().pending_setup())
        username = self.input_user.text().strip()
        password = self.input_pass.text()
        auto = self.login_mode.currentRouteKey() == "auto"

        if not username:
            InfoBar.warning("提示", "请输入账号", parent=self, position=InfoBarPosition.TOP)
            return
        if not auto:
            password = ""
        keep = username == self._saved_user and self._has_password and not password
        if auto and not password and not keep:
            InfoBar.warning("提示", "自动登录需要输入密码", parent=self, position=InfoBarPosition.TOP)
            self.input_pass.setFocus()
            return

        try:
            if not keep and not AutoLearner().save_user_credentials(username, password, quiet=True):
                raise OSError("未能保存账号")
            merge_config(CONFIG_PATH, {"auto_login": auto})
        except OSError as exc:
            InfoBar.error("保存失败", str(exc), parent=self, position=InfoBarPosition.TOP)
            return

        win = self.window()
        if not (auto and keep and win.cfg_username == username):
            win.cfg_password = password
        win.cfg_username = username
        win.show_identity(username)
        self.input_pass.clear()
        self._load_creds()
        self._password_hint()
        win.cfg_auto_login = auto
        win.has_password = self._has_password

        self.sync_actions()
        self.feedback.setText("账号已保存")
        win.after_save("account", guiding)


class GoalControls(Section):
    def __init__(self, title, icon, source, mode, amount):
        super().__init__(title, icon)
        self.source = picker([("disabled", "跳过"), ("required", "应训学时"), ("custom", "自定义")], source)
        self.row("目标来源", self.source)
        self.mode = picker([("target", "总目标"), ("remain", "追加学时")], mode)
        self.mode_row = self.row("目标方式", self.mode, "总目标包含已训学时，追加学时从本次开始计算。")
        self.amount = DoubleSpinBox()
        self.amount.setDecimals(2)
        self.amount.setRange(0, 99999)
        self.amount.setValue(amount)
        self.amount.setFixedWidth(154)
        self.value_row = self.row("目标学时", self.amount, "请输入大于 0 的学时数。")
        self.required = label("登录后从学习中心读取该类别的应训学时。", "cardMeta", True)
        self.body.addWidget(self.required)
        self.source.currentItemChanged.connect(self.change)
        self.change(source)

    def change(self, source):
        self.mode_row.setVisible(source != "disabled")
        self.value_row.setVisible(source == "custom")
        self.required.setVisible(source == "required")
        reveal(self.value_row if source == "custom" else self.required)

    def values(self):
        source = self.source.currentRouteKey()
        return (source != "disabled", self.amount.value() if source == "custom" else 0,
                self.mode.currentRouteKey(), source)


class GoalScreen(SettingsPage):
    links_expanded = Signal(str, str)

    def __init__(self, win):
        super().__init__(win, "learning", "学习设置", "按培训目标安排课程，或直接学习指定链接。")
        self._load_goal()
        self.mode = LearningModes(win.cfg_mode)
        self.body.addWidget(self.mode)
        self.auto = QWidget(self.content)
        stack = QVBoxLayout(self.auto)
        stack.setContentsMargins(0, 0, 0, 0)
        stack.setSpacing(12)
        stop = Section("达到目标时的停止依据", FIF.STOP_WATCH)
        self.stop_mode = picker([("network", "平台学时（联网）"), ("internal", "程序内部计数")], self._saved_stop_mode)
        stop.body.addWidget(self.stop_mode)
        stop.body.addWidget(label("平台学时可能延迟更新，按平台停止可能多学。内部计数从本次起始学时累加，整门课程完成后计入采集到的学时。最终以平台为准。", "cardMeta", True))
        stack.addWidget(stop)
        self.goals = []
        for key, title, icon in (("central", "集中培训", FIF.PEOPLE), ("online", "网络自学", FIF.BOOK_SHELF)):
            source = getattr(self, f"_saved_{key}_source") if getattr(self, f"_saved_{key}_on") else "disabled"
            goal = GoalControls(title, icon, source, getattr(self, f"_saved_{key}_mode"), getattr(self, f"_saved_{key}"))
            stack.addWidget(goal)
            self.goals.append(goal)
            goal.source.currentItemChanged.connect(self.validate)
            goal.amount.valueChanged.connect(self.validate)
        self.body.addWidget(self.auto)
        self.manual = Section("学习链接", FIF.LINK)
        self.manual.body.addWidget(label("每行一个链接。粘贴建行学习短链接后会自动展开。", "cardMeta", True))
        self.urls = PlainTextEdit()
        self.urls.setPlaceholderText("粘贴学习链接…")
        self.urls.setPlainText("\n".join(win.cfg_manual_urls))
        self.urls.setMinimumHeight(176)
        self.manual.body.addWidget(self.urls)
        self.link_bar = IndeterminateProgressBar(start=False)
        self.link_bar.hide()
        self.link_bar.setFixedHeight(3)
        self.link_bar.setAccessibleName("正在展开短链接")
        self.manual.body.addWidget(self.link_bar)
        self.summary = label("", "heroKicker", True)
        self.manual.body.addWidget(self.summary)
        self.body.addWidget(self.manual)
        self.secondary = PushButton("保存")
        self.actions.insertWidget(1, self.secondary)
        self.secondary.clicked.connect(lambda: self.save(False))
        self.mode.currentItemChanged.connect(self.change_mode)
        self._link_timer = QTimer(self)
        self._link_timer.setSingleShot(True)
        self._link_timer.timeout.connect(self._expand_links)
        self.links_expanded.connect(self._apply_links)
        self._link_pending = False
        self.urls.textChanged.connect(self._links_changed)
        self._links_changed()
        self.change_mode(win.cfg_mode)

    def _links_changed(self):
        self._link_timer.stop()
        self._link_pending = bool(parse_manual_urls(self.urls.toPlainText())[2]["短链接"])
        if self._link_pending:
            self._link_timer.start(300)
        self.validate()

    def _expand_links(self):
        source = self.urls.toPlainText()

        def resolve():
            try:
                expanded = expand_manual_text(source)
            except Exception as exc:
                debug(f"短链接预览失败: {type(exc).__name__}")
                expanded = source
            try:
                self.links_expanded.emit(source, expanded)
            except RuntimeError:
                pass  # 设置窗口已关闭

        threading.Thread(target=resolve, daemon=True).start()

    def _apply_links(self, source, expanded):
        if self.urls.toPlainText() != source:
            return
        self._link_pending = False
        if expanded != source:
            # 只改动短链所在行，保留其他行的光标和撤销历史。
            cursor = self.urls.textCursor()
            before, after = source.split("\n"), expanded.split("\n")
            self.urls.blockSignals(True)
            try:
                cursor.beginEditBlock()
                for i in reversed(range(len(before))):
                    if before[i] != after[i]:
                        block = self.urls.document().findBlockByNumber(i)
                        cursor.setPosition(block.position())
                        cursor.setPosition(block.position() + block.length() - 1, cursor.MoveMode.KeepAnchor)
                        cursor.insertText(after[i])
                cursor.endEditBlock()
            finally:
                self.urls.blockSignals(False)
        self.validate()

    def change_mode(self, mode):
        self.auto.setVisible(mode == "auto")
        self.manual.setVisible(mode == "manual")
        self.validate()
        reveal(self.auto if mode == "auto" else self.manual)

    def validate(self, *_):
        lines, urls, counts = parse_manual_urls(self.urls.toPlainText())
        summary = [f"{name} {n}" for name, n in counts.items() if n]
        if counts.get("短链接"):
            summary.append("正在展开…" if self._link_pending else "短链接暂未展开，开始时重试")
        if len(lines) > len(urls):
            summary.append(f"忽略 {len(lines) - len(urls)} 条无效链接")
        self.summary.setText("  ·  ".join(summary) or "等待添加链接")
        manual = self.mode.currentRouteKey() == "manual"
        pending = manual and self._link_pending
        animate = pending and not self.window().cfg_reduced_motion
        if animate and self.link_bar.isHidden():
            self.link_bar.start()
        elif not animate:
            self.link_bar.stop()
        self.link_bar.setVisible(animate)
        self.window().screen_dashboard.btn_restart.setEnabled(not pending)
        fields = [goal.values() for goal in self.goals]
        valid = manual or all(source != "custom" or value > 0 for _, value, _, source in fields)
        ready = bool(urls) if manual else any(on for on, *_ in fields)
        guiding = bool(self.window().pending_setup())
        self.secondary.setEnabled(not pending and valid and (ready or not guiding))
        if not self.window().task_active():
            if not ready and guiding:
                self.feedback.setText("请添加有效链接。" if manual else "请选择至少一项目标。")
            elif not valid:
                self.feedback.setText("自定义学时需大于 0。")
            else:
                self.feedback.clear()
        self.primary.setEnabled(not pending and valid and ready and not self.window().pending_setup(refresh=True))

    @property
    def resolving_links(self):
        return self._link_pending and self.mode.currentRouteKey() == "manual"

    def save(self, start=True):
        if self.resolving_links:
            return
        win = self.window()
        if win.settings_locked():
            return
        guiding = bool(win.pending_setup())
        central, online = (goal.values() for goal in self.goals)
        try:
            self._on_done(*central[:3], *online[:3], central[3], online[3],
                          self.stop_mode.currentRouteKey(), mode=self.mode.currentRouteKey(),
                          urls=parse_manual_urls(self.urls.toPlainText())[1])
        except (OSError, ValueError) as exc:
            self.feedback.setText(f"保存失败，{exc}")
            return
        win._load_saved_config()
        win.after_save("learning", guiding, start)
        self.sync_actions()
        self.feedback.setText("已保存")

    def _load_goal(self):
        cfg = read_config(CONFIG_PATH)
        self._saved_stop_mode = cfg.get("goal_stop_mode", "network")
        for key, goal in normalized_goals(cfg).items():
            setattr(self, f"_saved_{key}", goal["value"])
            setattr(self, f"_saved_{key}_on", goal["source"] == "required" or goal["value"] > 0)
            setattr(self, f"_saved_{key}_mode", goal["mode"])
            setattr(self, f"_saved_{key}_source", goal["source"])

    def _on_done(self, central_on, central_goal, central_mode, online_on, online_goal,
                 online_mode, central_source="custom", online_source="custom", stop_mode="network", *, mode="auto", urls=None):
        patch = {"goal_stop_mode": stop_mode, "study_goal": 0, "mode": mode, "manual_urls": urls or []}
        for key, enabled, value, mode, source in (
            ("central", central_on, central_goal, central_mode, central_source),
            ("online", online_on, online_goal, online_mode, online_source),
        ):
            patch[f"{key}_enabled"] = enabled
            patch[f"{key}_goal"] = value if enabled and source == "custom" else 0
            patch[f"{key}_mode"] = mode if enabled else "target"
            patch[f"{key}_source"] = source if enabled else "custom"
        merge_config(CONFIG_PATH, patch)


# ─── Dashboard Screen ──────────────────────────────────────────────


class DashboardScreen(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._tag_event = threading.Event()
        self._exam_prompt_seq = 0                     # 每次询问的递增 id
        self._exam_prompt_events = {}                # {prompt_id: threading.Event}
        self._exam_prompt_choices = {}               # {prompt_id: [bool]}
        self._learn_start_time = None      # 学习开始时间
        self._progress_history = []         # [(timestamp, pct), ...]
        # 每个 worker 独立记录当前课程的进度，用于训练营课程回调未提供
        # eta 时在 GUI 侧计算预计剩余时间。
        self._worker_eta_state = {}
        self._eta_seconds = None            # 最新预估剩余秒数
        self._eta_calc_time = None          # 预估计算时的时间戳
        self._session_start_total = None    # 本次会话起始总学时（用于"本次已学"）
        self._manual_done = 0                # 手动模式：已处理工作项
        self._manual_total = 0               # 手动模式：工作项总数（0=还没采集出来）
        self._hours_history = []            # 学时趋势点 [(timestamp, total), ...]
        self._runtime_start = None
        self._log_collapsed = False
        self._unread_logs = 0
        self._wave_time = 0.0
        self._progress_animations = {}
        self._worker_display_states = {}
        self._worker_cycle_index = 0
        self._hero_worker_id = None
        self._hero_transitioning = False
        self._pending_hero_snapshot = None
        self._worker_cycle_timer = QTimer(self)
        self._worker_cycle_timer.setInterval(6500)
        self._worker_cycle_timer.timeout.connect(self._cycle_worker_snapshot)
        # 实时倒计时定时器
        self._eta_timer = QTimer(self)
        self._eta_timer.setInterval(1000)
        self._eta_timer.timeout.connect(self._tick_eta)
        self._runtime_timer = QTimer(self)
        self._runtime_timer.setInterval(1000)
        self._runtime_timer.timeout.connect(self._update_runtime)
        self._wave_timer = QTimer(self)
        self._wave_timer.setInterval(50)
        self._wave_timer.timeout.connect(self._advance_wave)
        self._build_ui()

    def showEvent(self, event):
        super().showEvent(event)
        self.set_motion_enabled(not getattr(self.window(), "cfg_reduced_motion", False))

    def hideEvent(self, event):
        self._wave_timer.stop()
        self._worker_cycle_timer.stop()
        super().hideEvent(event)

    def set_motion_enabled(self, enabled):
        """切换书页粒子动效；减少动效时保留静态背景和进度反馈。"""
        enabled = bool(enabled)
        if enabled and self.isVisible():
            if not self._wave_timer.isActive():
                self._wave_timer.start()
            if len(self._worker_cycle_candidates()) > 1 and not self._worker_cycle_timer.isActive():
                self._worker_cycle_timer.start()
        else:
            self._wave_timer.stop()
            self._worker_cycle_timer.stop()
            self.current_card.set_symbol(self.current_card.symbol, animate=False)
        self.update()

    def _advance_wave(self):
        if getattr(self.window(), "cfg_reduced_motion", False):
            self._wave_timer.stop()
            return
        if not self.window().isMinimized() and self.window().isActiveWindow():
            self._wave_time += self._wave_timer.interval() / 1000
            self.current_card.set_phase(self._wave_time)
            self.stage_rail.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.current_card.setFixedHeight(max(238, min(315, int(self.height() * 0.36))))
        self._layout_logs()

    def _layout_logs(self):
        self.log_card.setFixedHeight(max(148, min(240, int(self.height() * 0.245))))
        if self.log_card.expanded:
            self.log_card.setFixedHeight(max(210, self.height() - self.current_card.height() - 95))
        self._metrics.setVisible(not self.log_card.expanded)
        self._thread_panel.setVisible(not self.log_card.expanded)


    def _build_ui(self):
        layout = QVBoxLayout(self)
        # 背景仍由 DashboardScreen 铺满工作区，内容卡片保留参考稿中的呼吸边距。
        layout.setContentsMargins(22, 14, 22, 16)
        layout.setSpacing(12)

        def text_label(text, object_name):
            label = QLabel(text, self)
            label.setObjectName(object_name)
            return label

        header = QHBoxLayout()
        header.addWidget(text_label("学习概览", "dashboardTitle"))
        header.addStretch()
        self.lbl_updated = text_label("尚未同步", "cardMeta")
        header.addWidget(self.lbl_updated)
        self.btn_sync = PushButton(FIF.SYNC, "同步学时")
        self.btn_sync.clicked.connect(lambda: self.window().run_task(refresh=True))
        self.btn_sync.setToolTip("同步学时 (Ctrl + R)")
        header.addWidget(self.btn_sync)
        self.btn_log_open = PushButton(FIF.DOCUMENT, "运行日志")
        self.btn_log_open.clicked.connect(self._toggle_log)
        header.addWidget(self.btn_log_open)
        layout.addLayout(header)

        self.current_card = ParticleCard(self)
        card_layout = QVBoxLayout(self.current_card)
        card_layout.setContentsMargins(28, 12, 24, 9)
        card_layout.setSpacing(6)
        hero_layout = QHBoxLayout()
        hero_left = QVBoxLayout()
        hero_left.setAlignment(Qt.AlignVCenter)
        hero_left.setSpacing(12)
        context = QHBoxLayout()
        context.setSpacing(9)
        self.lbl_session_state = text_label("准备中", "heroKicker")
        self.lbl_mode = text_label("", "heroKicker")
        context.addWidget(text_label("●", "heroKicker"))
        context.addWidget(self.lbl_session_state)
        context.addWidget(self.lbl_mode)
        context.addStretch()
        hero_left.addLayout(context)
        hero_text_widget = QWidget(self.current_card)
        hero_text = QVBoxLayout(hero_text_widget)
        hero_text.setContentsMargins(0, 0, 0, 0)
        hero_text.setSpacing(10)
        self.lbl_current_task = ElidedLabel()
        self.lbl_current_task.setElidedText("尚未开始学习")
        self.lbl_current_task.setObjectName("heroTitle")
        hero_text.addWidget(self.lbl_current_task)
        self.lbl_current_hint = QLabel("开始学习后，在这里查看当前课程和进度")
        self.lbl_current_hint.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.lbl_current_hint.setObjectName("heroHint")
        self.lbl_current_hint.setWordWrap(False)
        hero_text.addWidget(self.lbl_current_hint)
        self._hero_transition_effect = _HeroSlideFadeEffect(hero_text_widget)
        self._hero_transition_effect.setOpacity(1.0)
        hero_text_widget.setGraphicsEffect(self._hero_transition_effect)
        self._hero_text_widget = hero_text_widget
        self.current_progress = RoundedGradientProgressBar()
        self.current_progress.setRange(0, 100)
        self.current_progress.setValue(0)
        self.current_progress.setFixedHeight(7)
        self.current_progress.setTextVisible(False)
        course_progress = QHBoxLayout()
        course_progress.setSpacing(14)
        course_progress.addWidget(self.current_progress, 1)
        self.course_percent = text_label("0%", "metricLabel")
        self.current_progress.valueChanged.connect(lambda value: self.course_percent.setText(f"{value}%"))
        course_progress.addWidget(self.course_percent)
        hero_text.insertLayout(1, course_progress)
        hero_left.addWidget(hero_text_widget)
        actions = QHBoxLayout()
        self.btn_stop = PushButton(FIF.PAUSE, "停止学习")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self._on_stop_clicked)
        self.btn_restart = PrimaryPushButton(FIF.PLAY, "继续学习")
        self.btn_restart.clicked.connect(lambda: self.window().run_task())
        self.btn_restart.setToolTip("开始学习 (Ctrl + Enter)")
        self.btn_restart.hide()
        settings = PushButton(FIF.SETTING, "学习设置")
        settings.clicked.connect(lambda: self.window()._on_navigation("learning"))
        for button in (self.btn_stop, self.btn_restart, settings):
            button.setStyleSheet("QPushButton { border-radius: 17px; padding: 6px 13px; }")
            button.setFixedHeight(35)
            actions.addWidget(button)
        actions.addStretch()
        hero_left.addLayout(actions)
        hero_layout.addLayout(hero_left, 5)
        hero_layout.addStretch(6)
        card_layout.addLayout(hero_layout, 1)
        self.stage_rail = TaskProgressRail(self.current_card)
        card_layout.addWidget(self.stage_rail)
        layout.addWidget(self.current_card)

        self._metrics = SurfaceCard(self)
        summary = QVBoxLayout(self._metrics)
        summary.setContentsMargins(22, 13, 22, 13)
        summary.setSpacing(6)
        metrics = QHBoxLayout()
        metrics.setSpacing(20)
        self.central_ring = _GoalRing()
        self.online_ring = _GoalRing()
        self.central_ring.setCustomBarColor("#1CC7B8")
        self.online_ring.setCustomBarColor("#398CF8")
        self.progress_ring = self.central_ring
        self.sparkline = _Sparkline()
        self.sparkline.setFixedSize(65, 40)
        self.lbl_central = text_label("—", "metricText")
        self.lbl_online = text_label("—", "metricText")
        self.lbl_session = text_label("—", "metricText")
        self.metric_notes = [text_label("等待同步", "cardMeta") for _ in range(3)]
        for i, (kind, title, value, graphic) in enumerate((
            ("cap", "集中培训", self.lbl_central, self.central_ring),
            ("laptop", "网络自学", self.lbl_online, self.online_ring),
            ("clock", "本次已学", self.lbl_session, self.sparkline),
        )):
            if i:
                separator = QFrame()
                separator.setObjectName("metricDivider")
                separator.setFixedSize(1, 55)
                metrics.addWidget(separator)
            pair = QHBoxLayout()
            labels = QVBoxLayout()
            labels.setSpacing(2)
            caption = QHBoxLayout()
            caption.setSpacing(6)
            caption.addWidget(_MetricIcon(kind, "#308AF9" if i == 1 else "#18B8B4"))
            caption.addWidget(text_label(title, "metricLabel"))
            caption.addStretch()
            labels.addLayout(caption)
            labels.addWidget(value)
            note = self.metric_notes[i]
            note.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            labels.addWidget(note)
            pair.addLayout(labels, 1)
            pair.addWidget(graphic)
            metrics.addLayout(pair, 1)
        summary.addLayout(metrics)
        self.goal_detail = QWidget()
        goal = QHBoxLayout(self.goal_detail)
        goal.setContentsMargins(0, 0, 0, 0)
        self.lbl_goal_info = text_label("等待目标", "cardMeta")
        self.lbl_goal_info.setWordWrap(True)
        self.lbl_goal_info.setMinimumWidth(228)
        goal.addWidget(self.lbl_goal_info)
        self.goal_progress = RoundedGradientProgressBar()
        self.goal_progress.setRange(0, 100)
        self.goal_progress.setValue(0)
        self.goal_progress.setFixedHeight(5)
        self.goal_progress.setTextVisible(False)
        goal.addWidget(self.goal_progress, 1)
        self.lbl_eta = text_label("", "cardMeta")

        summary.addWidget(self.goal_detail)
        self.goal_detail.hide()
        layout.addWidget(self._metrics)

        table_card = QWidget(self)
        self._thread_panel = table_card
        tl = QVBoxLayout(table_card)
        tl.setContentsMargins(2, 4, 2, 0)
        tl.setSpacing(5)
        table_header = QHBoxLayout()
        table_header.addWidget(text_label("学习线程", "cardTitle"))
        self.thread_count = text_label("", "cardMeta")
        table_header.addWidget(self.thread_count)
        self.lbl_progress_summary = text_label("", "cardMeta")
        table_header.addWidget(self.lbl_progress_summary)
        table_header.addStretch()
        table_header.addWidget(self.lbl_eta)
        table_header.addSpacing(6)
        self.lbl_runtime = text_label("00:00:00", "runtime")
        table_header.addWidget(text_label("已运行", "cardMeta"))
        table_header.addWidget(self.lbl_runtime)
        tl.addLayout(table_header)

        self.table = TableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["#", "课程", "进度", "预计", "状态"])
        header_view = self.table.horizontalHeader()
        header_view.setSectionResizeMode(0, QHeaderView.Fixed)
        header_view.setSectionResizeMode(1, QHeaderView.Stretch)
        header_view.setSectionResizeMode(2, QHeaderView.Fixed)
        header_view.setSectionResizeMode(3, QHeaderView.Fixed)
        header_view.setSectionResizeMode(4, QHeaderView.Fixed)
        header_view.hide()
        self.table.setColumnWidth(0, 54)
        # 进度条需要足够宽来分辨百分比；课程列继续使用剩余空间。
        self.table.setColumnWidth(2, 210)
        self.table.setColumnWidth(3, 84)
        self.table.setColumnWidth(4, 128)
        self.table.setEditTriggers(TableWidget.NoEditTriggers)
        self.table.setSelectionMode(TableWidget.NoSelection)
        self.table.setShowGrid(False)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setSectionResizeMode(QHeaderView.Fixed)
        self.table.verticalHeader().setDefaultSectionSize(46)
        self.table.setBorderRadius(16)
        tl.addWidget(self.table)
        self.table.cellClicked.connect(self._focus_worker)
        layout.addWidget(table_card, 1)
        self.log_card = LogDock(self)
        self.log_card.closeRequested.connect(self._toggle_log)
        self.log_card.expansionChanged.connect(self._layout_logs)
        layout.addWidget(self.log_card)
        self._toggle_log()

    def _focus_worker(self, row, column):
        for snapshot in self._worker_cycle_candidates():
            if snapshot["wid"] == row:
                self._display_worker_snapshot(snapshot)
                if self._worker_cycle_timer.isActive():
                    self._worker_cycle_timer.start()
                break

    def _toggle_log(self):
        self._log_collapsed = not self._log_collapsed
        if self._log_collapsed and self.log_card.expanded:
            self.log_card.expand.click()
        self.log_card.setVisible(not self._log_collapsed)
        self.btn_log_open.setText("运行日志" if self._log_collapsed else "收起日志")
        self.btn_log_open.setToolTip(("展开日志" if self._log_collapsed else "收起日志") + " (Ctrl + Alt + L)")
        self._unread_logs = 0

    def _on_stop_clicked(self):
        worker = getattr(self, "_worker", None)
        if not worker or not worker.isRunning():
            return
        dlg = Dialog("停止学习", "当前学习任务会在安全检查点停止，已完成进度会保留。", self)
        style_moisten_dialog(dlg)
        dlg.cancelButton.setText("继续学习")
        dlg.yesButton.setText("停止")
        if dlg.exec():
            self.lbl_session_state.setText("停止中")
            self.stage_rail.set_stage("stopping")
            self.btn_stop.setEnabled(False)
            self._stop_current_learning()

    def _update_runtime(self):
        if self._runtime_start is None:
            # 没有运行中的会话时别空转定时器（防御性，避免误启动后白耗 CPU）
            self._runtime_timer.stop()
            return
        elapsed = max(0, int(time.monotonic() - self._runtime_start))
        self.lbl_runtime.setText(f"{elapsed // 3600:02d}:{elapsed % 3600 // 60:02d}:{elapsed % 60:02d}")

    def _stop_current_learning(self):
        """停止正在运行的学习任务（配置变更/重新开始时调用）"""
        self._stop_worker_rotation()
        # 1) 解除可能阻塞 worker 的对话框等待
        for ev in ("_tag_event", "_page_event"):
            ev_obj = getattr(self, ev, None)
            if ev_obj:
                ev_obj.set()
        # 2) 请求协作式停止：学习引擎在课程/阶段边界主动退出
        learner = getattr(self, "_learner", None)
        if learner:
            try:
                learner._stop_event.set()
            except Exception:
                pass
        worker = getattr(self, "_worker", None)
        if worker:
            worker.request_stop()

    def prepare_saved_session(self):
        self.lbl_mode.setText("手动模式" if self.window().cfg_mode == "manual" else "自动模式")
        self.btn_restart.setText("开始学习" if not self.window().pending_setup() else "继续设置")
        self.btn_restart.show()
        self.btn_stop.hide()
        self.lbl_session_state.setText("等待开始")
        if self.window().pending_setup():
            self.lbl_current_hint.setText("完成初次设置后即可开始学习。")
        else:
            self.lbl_current_hint.setText("开始时可使用已存密码，或在浏览器中手动登录。"
                                          if self.window().cfg_auto_login else "开始后，请在浏览器中完成登录。")
        self.current_progress.hide()
        self.course_percent.hide()
        self._init_table(self.window().cfg_workers)
        self._set_goal_info(self.window())
        cached = read_config(CONFIG_PATH)
        values = {name: cached["_last_" + name + "_hours"] for name in ("central", "online")
                  if "_last_" + name + "_hours" in cached}
        if values:
            self._on_hours({**values, "cached": True})

    def _choose_login(self, win):
        if not win.cfg_auto_login or win.cfg_password:
            return win.cfg_auto_login
        dlg = QDialog(self)
        dlg.setWindowTitle("选择登录方式")
        style_moisten_dialog(dlg)
        layout = QVBoxLayout(dlg)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(16)
        layout.addWidget(SubtitleLabel("选择登录方式"))
        layout.addWidget(BodyLabel("使用已存密码时，润物会读取此账号保存的学习平台密码。"))
        layout.addWidget(BodyLabel("本次手动登录会打开浏览器，不读取密码，也不改变登录设置。"))
        buttons = QHBoxLayout()
        cancel = PushButton("取消")
        manual = PushButton("本次手动登录")
        saved = PrimaryPushButton("使用已存密码")
        cancel.clicked.connect(dlg.reject)
        manual.clicked.connect(lambda: dlg.done(2))
        saved.clicked.connect(dlg.accept)
        buttons.addWidget(cancel)
        buttons.addStretch()
        buttons.addWidget(manual)
        buttons.addWidget(saved)
        layout.addLayout(buttons)
        choice = dlg.exec()
        if choice == 2:
            return False
        if not choice:
            return None
        creds = AutoLearner().load_user_credentials() or {}
        if creds.get("username") != win.cfg_username or not creds.get("password"):
            InfoBar.warning("未读取到密码", "请在账号与登录中重新保存，或选择手动登录。",
                            parent=self, position=InfoBarPosition.TOP)
            return None
        win.cfg_password = creds["password"]
        return True

    def start_learning(self, *, refresh=False):
        # 设置页可能在学习过程中保存配置。停止旧任务必须异步等待，不能在
        # Qt 主线程里 wait()，否则整个窗口会冻结到浏览器清理完成。
        self._stop_worker_rotation()
        old_worker = getattr(self, "_worker", None)
        if old_worker and old_worker.isRunning():
            if refresh:
                return
            if getattr(self, "_restart_pending", False):
                return
            self._restart_pending = True
            self._restart_worker = old_worker
            self._restart_started_at = __import__("time").monotonic()
            self._restart_cancel_requested = False
            self._restart_slow_notice = False
            self._restart_force_done = False
            self._on_log("检测到学习中，正在停止旧任务并应用新设置…", "yellow")
            self.lbl_session_state.setText("正在应用设置")
            self.lbl_current_hint.setText("正在安全停止当前任务")
            self._stop_current_learning()
            self._restart_timer = QTimer(self)
            self._restart_timer.setInterval(100)
            self._restart_timer.timeout.connect(self._poll_learning_restart)
            self._restart_timer.start()
            return

        auto_login = self._choose_login(self.window())
        if auto_login is None:
            return
        self.stage_rail.sync_only = refresh
        self.stage_rail.set_stage("browser")
        self.btn_sync.setEnabled(False)
        for animation in self._progress_animations.values():
            try:
                animation.stop()
            except RuntimeError:
                pass  # Qt deletes completed animations.
        self._progress_animations.clear()
        self._on_eta_reset()
        self._session_start_total = None
        self._hours_history.clear()
        self.sparkline.set_data([])
        self.central_ring.setValue(0)
        self.online_ring.setValue(0)
        self.progress_ring = self.central_ring
        self.lbl_session.setText("—")
        self.lbl_online.setText("—")
        self.lbl_central.setText("—")
        self.central_ring.setCustomBarColor("#1CC7B8")
        self.online_ring.setCustomBarColor("#398CF8")
        for note in self.metric_notes:
            note.setText("等待同步")
        self.goal_detail.setVisible(getattr(self.window(), "cfg_mode", "auto") == "manual")
        self.lbl_runtime.setText("00:00:00")
        self._worker_display_states.clear()
        self._worker_cycle_index = 0
        self._hero_worker_id = None
        self._pending_hero_snapshot = None
        self._hero_transition_effect.setOffsetY(0.0)
        self._hero_transition_effect.setOpacity(1.0)
        self._runtime_start = time.monotonic()
        self._runtime_timer.start()
        self.lbl_session_state.setText("初始化")
        self.lbl_current_task.setElidedText("正在准备学习任务…")
        self.current_progress.setVisible(True)
        self.course_percent.show()
        self.lbl_current_hint.setText("正在启动浏览器")
        self.btn_restart.hide()
        self.btn_stop.show()
        self.btn_stop.setEnabled(True)
        self.current_progress.setValue(0)
        self.goal_progress.setValue(0)
        self._manual_done = 0
        self._manual_total = 0
        self._manual_status = ""
        for note in self.metric_notes:
            note.setVisible(getattr(self.window(), "cfg_mode", "auto") != "manual")
        win = self.window()
        self._init_table(win.cfg_workers)
        self._set_goal_info(win)

        # Mode indicator
        mode = getattr(win, "cfg_mode", "auto")
        if mode == "manual":
            self.lbl_mode.setText("手动模式")
        else:
            self.lbl_mode.setText("自动模式")

        self._learner = None  # 保存learner引用用于退出时清理
        self._worker = AsyncThread(self._run_learning, self)
        self._worker.sync_only = refresh
        self._worker.auto_login = auto_login
        self._worker.win = win  # GUI线程捕获窗口引用，worker不再跨线程调用 window()
        self._worker.log_signal.connect(self._on_log)
        self._worker.progress_signal.connect(self._on_progress)
        self._worker.hours_signal.connect(self._on_hours)
        self._worker.identity_signal.connect(win.show_identity)
        win.show_identity("")
        self._worker.done_signal.connect(self._on_done)
        self._worker.stage_signal.connect(self._on_stage)
        self._worker.tag_request_signal.connect(self._on_tag_request)
        self._worker.tag_confirm_signal.connect(self._on_tag_confirm)
        self._worker.page_confirm_signal.connect(self._on_page_confirm)
        self._worker.eta_reset_signal.connect(self._on_eta_reset)
        self._worker.browser_download_signal.connect(self._on_browser_download)
        self._worker.exam_retry_signal.connect(self._on_exam_retry)
        self._worker.exam_passed_signal.connect(self._on_exam_passed_retry)
        self._worker.exam_unanswered_signal.connect(self._on_exam_unanswered)
        self._worker.finished.connect(win.sync_current_page)
        self._worker.start()
        win.sync_current_page()

    def _poll_learning_restart(self):
        """在 GUI 事件循环中等待旧 worker 结束，再按最新配置启动新任务。"""
        worker = getattr(self, "_restart_worker", None)
        if not getattr(self, "_restart_pending", False):
            timer = getattr(self, "_restart_timer", None)
            if timer:
                timer.stop()
                timer.deleteLater()
                self._restart_timer = None
            return

        if not worker or not worker.isRunning():
            timer = getattr(self, "_restart_timer", None)
            if timer:
                timer.stop()
                timer.deleteLater()
                self._restart_timer = None
            self._restart_pending = False
            self._restart_worker = None
            self._on_log("旧任务已停止，使用新配置重新开始", "green")
            self.start_learning()
            return

        elapsed = __import__("time").monotonic() - self._restart_started_at
        if elapsed >= 2.5 and not self._restart_cancel_requested:
            # 浏览器导航可能长时间不检查停止标志；取消主协程仍会经过 finally
            # 在 worker 自己的事件循环中关闭浏览器。
            worker.cancel_pending()
            self._restart_cancel_requested = True
        if elapsed >= 15 and not getattr(self, "_restart_slow_notice", False):
            self._on_log("旧任务仍在清理中，窗口可以继续操作；完成后会自动应用新设置", "yellow")
            self._restart_slow_notice = True
        # 硬超时兜底：浏览器进程卡死时 isRunning() 可能永远为 True，
        # 不能让界面永久停在"正在应用设置"（用户再也无法重新开始学习）。
        if elapsed >= RESTART_FORCE_TIMEOUT and not getattr(
                self, "_restart_force_done", False):
            self._restart_force_done = True
            self._on_log("旧任务清理超时，已强制放弃等待；"
                         "可稍后手动再次开始学习", "red")
            timer = getattr(self, "_restart_timer", None)
            if timer:
                timer.stop()
                timer.deleteLater()
                self._restart_timer = None
            self._restart_pending = False
            self._restart_worker = None
            worker = getattr(self, "_worker", None)
            try:
                if worker and worker.isRunning():
                    worker.terminate()
                    worker.wait(3000)
            except Exception:
                pass
            self.stage_rail.set_stage("failed")
            self.btn_sync.setEnabled(True)
            self.lbl_session_state.setText("需要处理")
            self.lbl_current_hint.setText("旧任务清理超时，请重新开始")
            self.btn_stop.setEnabled(False)

    @staticmethod
    def _status_kind(status):
        status = str(status or "").strip()
        if status in {"", "-", "等待中", "等待下一门", "检查课程队列", "空闲"}:
            return "waiting"
        if any(k in status for k in ("完成", "目标达成")):
            return "success"
        if any(k in status for k in ("异常", "失败", "放弃", "超时")):
            return "danger"
        if any(k in status for k in ("学习", "加载", "查找", "考试", "更新学时")):
            return "active"
        return "warning"

    @classmethod
    def _status_capsule(cls, text, kind=None):
        container = QWidget()
        container.setAttribute(Qt.WA_TranslucentBackground)
        row = QHBoxLayout(container)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        label = QLabel(str(text))
        label.setObjectName("tableStatus")
        label.setProperty("kind", kind or cls._status_kind(text))
        label.setAlignment(Qt.AlignCenter)
        row.addStretch(1)
        row.addWidget(label, 0, Qt.AlignCenter)
        row.addStretch(1)
        return container

    def _set_status_cell(self, row, text, kind=None):
        """替换状态单元格时同时移除旧 widget/item，避免出现两层状态文本。"""
        old_widget = self.table.cellWidget(row, 4)
        if old_widget is not None:
            old_widget.hide()
            old_widget.setParent(None)
            old_widget.deleteLater()
        self.table.removeCellWidget(row, 4)
        self.table.takeItem(row, 4)
        self.table.setCellWidget(row, 4, self._status_capsule(text, kind))

    def _init_table(self, workers):
        self.thread_count.setText(str(workers))
        self.table.setRowCount(workers)
        self._progress_bars = []
        self._progress_labels = []
        for i in range(workers):
            self.table.setItem(i, 0, QTableWidgetItem(f"{i+1:02d}"))
            bar = RoundedGradientProgressBar()
            bar.setRange(0, 100)
            bar.setValue(0)
            bar.setTextVisible(False)
            bar.setFixedHeight(7)
            progress_cell = QWidget()
            progress_layout = QHBoxLayout(progress_cell)
            progress_layout.setContentsMargins(6, 4, 6, 4)
            progress_layout.setSpacing(6)
            progress_layout.addWidget(bar, 1)
            percent_label = QLabel("0%")
            percent_label.setObjectName("workerProgressPercent")
            percent_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            percent_label.setFixedWidth(36)
            progress_layout.addWidget(percent_label)
            self.table.setCellWidget(i, 2, progress_cell)
            self._progress_bars.append(bar)
            self._progress_labels.append(percent_label)
            self.table.setItem(i, 1, QTableWidgetItem("-"))
            self.table.setItem(i, 3, QTableWidgetItem("-"))
            self._set_status_cell(i, "等待中", "waiting")

    @staticmethod
    def _format_worker_eta(seconds):
        """把 worker 的预计剩余秒数压缩成适合窄列的中文文本。"""
        try:
            seconds = max(0.0, float(seconds))
        except (TypeError, ValueError):
            return "计算中..."
        if seconds < 60:
            return f"剩{seconds:.0f}秒"
        minutes = int(seconds // 60)
        if minutes < 60:
            return f"剩{minutes}分"
        hours = int(minutes // 60)
        remain_minutes = minutes % 60
        return f"剩{hours}时{remain_minutes}分" if remain_minutes else f"剩{hours}时"

    def _worker_eta(self, wid, course, progress_text, status, reported_eta):
        """优先使用后端 ETA；训练营未上报时按当前 worker 进度估算。"""
        import time as _time

        placeholder = {"", "-", "...", "计算中", "计算中..."}
        reported = str(reported_eta or "").strip()
        try:
            pct = float(str(progress_text).rstrip("%"))
            pct = max(0.0, min(100.0, pct))
            pct_valid = True
        except (TypeError, ValueError):
            pct = 0.0
            pct_valid = False

        state = self._worker_eta_state.get(wid)
        if state is None or state.get("course") != course:
            state = {"course": course, "started": _time.monotonic(), "history": []}
            self._worker_eta_state[wid] = state

        if pct_valid:
            history = state["history"]
            now = _time.monotonic()
            if not history or pct != history[-1][1]:
                history.append((now, pct))
                if len(history) > 20:
                    del history[:-20]

        # 后端有可靠结果时直接显示；训练营通常会传 "-"，再走本地估算。
        if reported not in placeholder:
            return reported
        if pct_valid and pct >= 100:
            return "-"
        if status == "考试答题中":
            return "考试中"
        active = status in {"学习中", "加载中", "查找按钮"}
        if not active:
            return "-"

        history = state["history"]
        if len(history) >= 2:
            t0, p0 = history[0]
            t1, p1 = history[-1]
            dt = t1 - t0
            dp = p1 - p0
            # 过短的采样间隔会把 ETA 放大成 0 秒（页面初始化时常见），
            # 至少积累一秒再展示数值。
            if dt >= 1.0 and dp > 0:
                return self._format_worker_eta((100.0 - p1) * dt / dp)
        if pct_valid and pct > 0:
            elapsed = _time.monotonic() - state["started"]
            if elapsed > 1:
                return self._format_worker_eta((100.0 - pct) * elapsed / pct)
        return "计算中..."

    def _manual_goal_text(self):
        """手动模式的目标区文案（供 _set_goal_info / _on_hours 共用）"""
        win = self.window()
        n = len(getattr(win, "cfg_manual_urls", []))
        return f"手动模式 · {n} 个URL" if n else "手动模式（未设置URL）"

    def _auto_goal_pending(self, win):
        """目标来自「应训时长」但还没识别出来（登录前/页面没读到）。"""
        c_goal = getattr(win, "cfg_central_goal", 0)
        o_goal = getattr(win, "cfg_online_goal", 0)
        return ((getattr(win, "cfg_central_source", "custom") == "required" and c_goal <= 0)
                or (getattr(win, "cfg_online_source", "custom") == "required" and o_goal <= 0))

    def _goal_pending_text(self):
        return "应训时长识别中…"

    def _set_goal_info(self, win):
        # 手动模式：无学时目标，显示手动信息而不是"不学习"
        mode = getattr(win, "cfg_mode", "auto")
        if mode == "manual":
            self.lbl_goal_info.setText(self._manual_goal_text())
            return
        c_goal = getattr(win, "cfg_central_goal", 0)
        o_goal = getattr(win, "cfg_online_goal", 0)
        c_mode = getattr(win, "cfg_central_mode", "target")
        o_mode = getattr(win, "cfg_online_mode", "target")
        c_src = getattr(win, "cfg_central_source", "custom")
        o_src = getattr(win, "cfg_online_source", "custom")

        if c_goal <= 0 and o_goal <= 0:
            self.lbl_goal_info.setText(
                self._goal_pending_text() if self._auto_goal_pending(win) else "不学习")
            return

        parts = []
        if c_goal > 0:
            if c_src == "required":
                parts.append(f"集中应训{c_goal:.0f}")
            else:
                mode_str = "总" if c_mode == "target" else "差额"
                parts.append(f"集中{mode_str}{c_goal:.0f}")
        if o_goal > 0:
            if o_src == "required":
                parts.append(f"网络应训{o_goal:.0f}")
            else:
                mode_str = "总" if o_mode == "target" else "差额"
                parts.append(f"网络{mode_str}{o_goal:.0f}")
        self.lbl_goal_info.setText(" + ".join(parts) + "学时")

    async def _run_learning(self, thread: AsyncThread):
        # 重置 ETA 追踪（在 GUI 线程执行，worker 不跨线程操作 Qt 对象）
        thread.eta_reset_signal.emit()

        learner = None
        win = thread.win  # GUI线程捕获的窗口引用，避免跨线程 window()
        # 清除上一轮的固定绝对目标（差额模式下进度环使用）
        win.cfg_central_abs_goal = 0
        win.cfg_online_abs_goal = 0
        cfg_workers = getattr(win, "cfg_workers", 1)
        cfg_headless = getattr(win, "cfg_headless", False)
        cfg_username = getattr(win, "cfg_username", "")
        cfg_password = getattr(win, "cfg_password", "") if thread.auto_login else ""
        cfg_auto_login = thread.auto_login
        cfg_tags = getattr(win, "cfg_tags", [])

        log = lambda msg, style="": thread.log_signal.emit(msg, style)
        progress_cb = lambda data: thread.progress_signal.emit(data)
        hours_cb = lambda data: thread.hours_signal.emit(data)

        try:
            cfg_browser = getattr(win, "cfg_browser", "chrome")  # 默认系统 Chrome
            cfg_chrome_path = getattr(win, "cfg_chrome_path", "")
            log("正在初始化浏览器...")
            learner = AutoLearner(headless=cfg_headless and cfg_auto_login,
                                  workers=cfg_workers, browser=cfg_browser)
            # 并发保护的考试询问：每次生成独立 prompt_id 与独立的 Event/choice，
            # 多个 worker 同时在等弹窗也不会互相串台（各自拿到自己的结果）。
            async def _ask_exam_retry(exam_name, reason):
                name, prompt_id, on_choice = self._begin_exam_prompt()
                thread.exam_retry_signal.emit(prompt_id, exam_name, reason or "")
                return await self._wait_exam_prompt(
                    name, EXAM_RETRY_TIMEOUT, log, prompt_id, on_choice,
                    on_timeout="重考确认超时（{timeout}秒未操作），不重考")

            learner.exam_retry_hook = _ask_exam_retry

            # 空题占比过高时问"按未答提交"还是放弃（走同一个 prompt 配对机制）
            async def _ask_exam_unanswered(exam_name, unanswered, total):
                name, prompt_id, on_choice = self._begin_exam_prompt()
                thread.exam_unanswered_signal.emit(
                    prompt_id, exam_name, unanswered, total)
                # 空题提交的默认是"按未答提交"（True），超时也照此处理
                return await self._wait_exam_prompt(
                    name, EXAM_PASSED_RETRY_TIMEOUT, log, prompt_id, on_choice,
                    on_timeout=f"「{exam_name}」{unanswered}/{total} 题未作答，"
                               f"超时（{EXAM_PASSED_RETRY_TIMEOUT}秒）默认按未答提交",
                    default=True)

            learner.exam_confirm_unanswered_hook = _ask_exam_unanswered

            # 上次已通过时问"跳过还是再考一次"（10 秒无响应 → 跳过）
            async def _ask_exam_passed_retry(exam_name, detail):
                name, prompt_id, on_choice = self._begin_exam_prompt()
                thread.exam_passed_signal.emit(prompt_id, exam_name, detail or "")
                return await self._wait_exam_prompt(
                    name, EXAM_PASSED_RETRY_TIMEOUT, log, prompt_id, on_choice,
                    on_timeout="再考确认超时（{timeout}秒未操作），跳过不考")

            learner.exam_passed_retry_hook = _ask_exam_passed_retry
            # 考试自动答题：只有开启且配置了 Key 时才生效
            learner.apply_exam_settings({
                "exam_enabled": getattr(win, "cfg_exam_enabled", False),
                "deepseek_api_key": getattr(win, "cfg_deepseek_api_key", ""),
                "deepseek_model": getattr(win, "cfg_deepseek_model", ""),
                "deepseek_base_url": DEEPSEEK_DEFAULT_BASE_URL,
                "deepseek_thinking": getattr(win, "cfg_deepseek_thinking", False),
                "exam_delay_min": getattr(win, "cfg_exam_delay_min", None),
                "exam_delay_max": getattr(win, "cfg_exam_delay_max", None),
            })
            if learner.exam_enabled and not learner.deepseek_api_key:
                log("已开启考试自动答题，但未配置 DeepSeek API Key，将跳过考试", "yellow")
            elif learner.exam_enabled:
                log(f"考试自动答题已开启（模型 {learner.deepseek_model}）", "blue")
                log(f"交卷延时：每题 {learner.exam_delay_min:g}~{learner.exam_delay_max:g} 秒"
                    f"（按题量随机等待后交卷）", "blue")
            self._learner = learner  # 保存引用用于退出时清理
            await learner.init(
                log_callback=log, chrome_path=cfg_chrome_path,
                download_callback=lambda s: thread.browser_download_signal.emit(s),
            )
            log("浏览器初始化完成", "green")

            log("正在登录...")
            thread.stage_signal.emit("login" if cfg_auto_login else "manual_login")
            try:
                await learner.login(
                    page=learner.pages[0],
                    username=cfg_username,
                    password=cfg_password,
                    auto_login=cfg_auto_login,
                    log_callback=log,
                )
            except Exception as e:
                log(f"登录失败: {e}", "red")
                thread.done_signal.emit(0, 1, "failed")
                return
            # 注意：learner.login() 内部（_do_login）已经打印"登录成功"与
            # "当前用户: xxx"，这里不要再重复打印一遍（曾导致日志出现两次）。

            try:
                thread.identity_signal.emit(await learner.current_user_name(learner.pages[0]) or cfg_username)
            except Exception:
                thread.identity_signal.emit(cfg_username)
            config = read_config(CONFIG_PATH)
            config.update({
                key: getattr(win, f"cfg_{key}", config.get(key))
                for key in (
                    "mode", "manual_urls", "central_goal", "online_goal",
                    "central_mode", "online_mode", "central_source", "online_source",
                )
            })
            config["selected_tags"] = cfg_tags
            save = lambda patch: merge_config(CONFIG_PATH, patch)
            if thread.sync_only or config.get("mode") == "manual":
                thread.stage_signal.emit("syncing")
                try:
                    await sync_hours(learner, config, save, hours_cb, log, force=thread.sync_only)
                except Exception as exc:
                    if thread.sync_only:
                        raise
                    log(f"无法读取本次学时起点：{exc}", "yellow")
                if thread.sync_only:
                    thread.done_signal.emit(0, 0, "refreshed")
                    return

            async def ask(kind, payload):
                loop = asyncio.get_running_loop()
                if kind == "tags":
                    saved = payload["saved"]
                    categories = payload["categories"]
                    self._tag_event.clear()
                    if saved:
                        thread.tag_confirm_signal.emit(saved, categories)
                    else:
                        thread.tag_request_signal.emit(categories)
                    replied = await loop.run_in_executor(None, self._tag_event.wait, 180)
                    return list(win.cfg_tags) if replied else saved
                self._page_event = threading.Event()
                self._page_resume = True
                thread.page_confirm_signal.emit(payload["page"])
                replied = await loop.run_in_executor(None, self._page_event.wait, 120)
                return replied and self._page_resume

            def on_event(kind, payload):
                phase = payload["phase"]
                if kind == "goal":
                    setattr(win, f"cfg_{phase}_goal", payload["value"])
                    setattr(win, f"cfg_{phase}_abs_goal", payload["target"])
                if kind == "stage":
                    thread.eta_reset_signal.emit()
                    thread.stage_signal.emit(phase)

            result = await run_learning(
                learner, config, stop=thread._stop_event, ask=ask, event=on_event,
                progress=progress_cb, hours=hours_cb, log=log,
                save=save,
            )
            if config.get("mode") == "manual" and not thread._stop_event.is_set():
                thread.stage_signal.emit("final_sync")
                try:
                    await asyncio.wait_for(sync_hours(learner, config, save, hours_cb, log, force=True), 25)
                except Exception as exc:
                    log(f"未能同步任务结束时的学时：{exc}", "yellow")
            thread.done_signal.emit(result["success"], result["failed"], result["status"])

        except Exception as e:
            # 页面/浏览器被关闭时静默处理（用户打开设置页面等场景）
            if "Target page, context or browser has been closed" in str(e):
                thread.done_signal.emit(0, 0, "failed")
                return
            log(f"错误: {e}", "red")
            import traceback
            log(traceback.format_exc(), "red")
            thread.done_signal.emit(0, 0, "failed")
        finally:
            # 关键：必须在 worker 自己的事件循环内优雅关闭浏览器并保存会话。
            # GUI 线程跨循环调用 learner.close() 会因 "Event loop is closed" 全部失败，
            # 导致会话从不保存、浏览器只能靠 pkill 强杀（见体检 A1/A2）。
            if learner:
                try:
                    await learner.close()
                except Exception:
                    pass

    # ── Slots ──

    def _on_log(self, msg, style):
        level = self.log_card.add(msg, style)
        if self._log_collapsed:
            self._unread_logs += 1
            self.btn_log_open.setToolTip(f"展开日志 · {self._unread_logs} 条新消息")
            if level >= 2:
                self._toggle_log()

    def _animate_progress_bar(self, bar, target, duration=280):
        """让实时进度变化有明确反馈，同时在减少动效时立即更新。"""
        target = max(0, min(100, int(target)))
        if getattr(self.window(), "cfg_reduced_motion", False):
            bar.setValue(target)
            return
        key = id(bar)
        previous = self._progress_animations.get(key)
        if previous is not None:
            try:
                previous.stop()
                previous.deleteLater()
            except RuntimeError:
                pass
        if bar.value() == target:
            return
        anim = QPropertyAnimation(bar, b"value", bar)
        anim.setDuration(duration)
        anim.setStartValue(bar.value())
        anim.setEndValue(target)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        self._progress_animations[key] = anim
        anim.start(QPropertyAnimation.DeleteWhenStopped)

    def _worker_cycle_candidates(self):
        inactive = {"等待下一门", "检查课程队列", "空闲", "目标达成", "已停止"}
        return [
            {"wid": wid, **state}
            for wid, state in sorted(self._worker_display_states.items())
            if state.get("course") not in (None, "", "-")
            and state.get("status") not in inactive
        ]

    def _render_worker_snapshot(self, snapshot):
        self.lbl_current_task.setElidedText(snapshot.get("course", "-"))
        wid = snapshot.get("wid")
        if wid is None:
            self.lbl_current_hint.setText(snapshot.get("status", ""))
        else:
            eta = snapshot.get("eta")
            suffix = f" · {eta}" if eta and eta != "-" else ""
            self.lbl_current_hint.setText(f"当前课程 · 线程 {wid + 1} · {snapshot.get('status', '-')}{suffix}")
        try:
            percent = int(float(str(snapshot.get("progress", "")).rstrip("%")))
        except (ValueError, OverflowError):
            percent = 0
        self._animate_progress_bar(self.current_progress, percent)
        self._hero_worker_id = wid

    def _display_worker_snapshot(self, snapshot, animate=True):
        if snapshot is None:
            return
        if self._hero_transitioning:
            self._pending_hero_snapshot = snapshot
            return
        same_worker = self._hero_worker_id == snapshot["wid"]
        if (not animate or same_worker or self._hero_worker_id is None
                or getattr(self.window(), "cfg_reduced_motion", False)):
            self._render_worker_snapshot(snapshot)
            self._hero_transition_effect.setOffsetY(0.0)
            self._hero_transition_effect.setOpacity(1.0)
            return

        self._hero_transitioning = True
        self._pending_hero_snapshot = snapshot
        exit_group = QParallelAnimationGroup(self)
        fade = QPropertyAnimation(self._hero_transition_effect, b"opacity", exit_group)
        fade.setDuration(170)
        fade.setStartValue(self._hero_transition_effect.getOpacity())
        fade.setEndValue(0.0)
        fade.setEasingCurve(QEasingCurve.OutCubic)
        slide = QPropertyAnimation(self._hero_transition_effect, b"offsetY", exit_group)
        slide.setDuration(210)
        slide.setStartValue(self._hero_transition_effect.getOffsetY())
        slide.setEndValue(-9.0)
        slide.setEasingCurve(QEasingCurve.OutCubic)
        exit_group.addAnimation(fade)
        exit_group.addAnimation(slide)
        exit_group.finished.connect(self._finish_worker_fade_out)
        self._hero_fade_animation = exit_group
        exit_group.start(QParallelAnimationGroup.DeleteWhenStopped)

    def _finish_worker_fade_out(self):
        self._hero_fade_animation = None
        snapshot = self._pending_hero_snapshot
        self._pending_hero_snapshot = None
        if snapshot is None:
            self._hero_transitioning = False
            self._hero_transition_effect.setOffsetY(0.0)
            self._hero_transition_effect.setOpacity(1.0)
            return
        self._render_worker_snapshot(snapshot)
        self._hero_transition_effect.setOffsetY(10.0)
        self._hero_transition_effect.setOpacity(0.0)
        enter_group = QParallelAnimationGroup(self)
        fade = QPropertyAnimation(self._hero_transition_effect, b"opacity", enter_group)
        fade.setDuration(240)
        fade.setStartValue(0.0)
        fade.setEndValue(1.0)
        fade.setEasingCurve(QEasingCurve.OutCubic)
        slide = QPropertyAnimation(self._hero_transition_effect, b"offsetY", enter_group)
        slide.setDuration(260)
        slide.setStartValue(10.0)
        slide.setEndValue(0.0)
        slide.setEasingCurve(QEasingCurve.OutCubic)
        enter_group.addAnimation(fade)
        enter_group.addAnimation(slide)
        enter_group.finished.connect(self._finish_worker_fade_in)
        self._hero_fade_animation = enter_group
        enter_group.start(QParallelAnimationGroup.DeleteWhenStopped)

    def _finish_worker_fade_in(self):
        self._hero_fade_animation = None
        self._hero_transitioning = False
        self._hero_transition_effect.setOffsetY(0.0)
        self._hero_transition_effect.setOpacity(1.0)
        pending = self._pending_hero_snapshot
        self._pending_hero_snapshot = None
        if pending:
            if pending["wid"] != self._hero_worker_id:
                self._display_worker_snapshot(pending, animate=True)
            else:
                self._render_worker_snapshot(pending)
        self._sync_worker_rotation()

    def _sync_worker_rotation(self):
        if self._hero_transitioning:
            return
        candidates = self._worker_cycle_candidates()
        can_rotate = not getattr(self.window(), "cfg_reduced_motion", False)
        if len(candidates) > 1 and can_rotate:
            if self.isVisible() and not self._worker_cycle_timer.isActive():
                self._worker_cycle_timer.start()
        else:
            self._worker_cycle_timer.stop()

        if candidates:
            current = next((item for item in candidates if item["wid"] == self._hero_worker_id), None)
            self._display_worker_snapshot(current or candidates[0], animate=current is None)
        elif self._hero_worker_id is not None:
            self._display_worker_snapshot(
                {"wid": None, "course": "正在等待下一项任务", "status": "课程池更新中"},
                animate=True,
            )
            self._hero_worker_id = None

    def _cycle_worker_snapshot(self):
        candidates = self._worker_cycle_candidates()
        if len(candidates) < 2:
            self._worker_cycle_timer.stop()
            if candidates:
                self._display_worker_snapshot(candidates[0], animate=False)
            return
        current_index = next(
            (index for index, item in enumerate(candidates) if item["wid"] == self._hero_worker_id), -1)
        self._worker_cycle_index = (current_index + 1) % len(candidates)
        self._display_worker_snapshot(candidates[self._worker_cycle_index], animate=True)

    def _stop_worker_rotation(self):
        self._worker_cycle_timer.stop()
        animation = getattr(self, "_hero_fade_animation", None)
        if animation is not None:
            try:
                animation.stop()
                animation.deleteLater()
            except RuntimeError:
                pass
            self._hero_fade_animation = None
        self._hero_transitioning = False
        self._pending_hero_snapshot = None
        if hasattr(self, "_hero_transition_effect"):
            self._hero_transition_effect.setOffsetY(0.0)
            self._hero_transition_effect.setOpacity(1.0)

    def _apply_manual_progress(self, data):
        """记录手动模式的工作项进度并刷新界面。"""
        total = int(data.get("manual_total") or 0)
        done = int(data.get("manual_done") or 0)
        status = str(data.get("manual_status") or "")
        if total > 0:
            self._manual_total = total
            self._manual_done = max(0, min(done, total))
        elif done == 0 and not self._manual_total:
            # 总数还没采集出来：保持"准备中"，别显示 0/0
            self._manual_done = 0
        self._manual_status = status
        self._render_manual_progress()

    def _render_manual_progress(self):
        """手动模式的进度环/进度条/目标文案。"""
        done, total = self._manual_done, self._manual_total
        if total > 0:
            pct = int(round(done * 100.0 / total))
            pct = max(0, min(100, pct))
            self._animate_ring(pct)
            self._animate_progress_bar(self.goal_progress, pct)
            # 阶段说明（如"考试 通过X 未通过Y"）在 total>0 时也展示，
            # 避免课程→考试→专题班多阶段运行时用户看不清当前在干嘛
            phase = getattr(self, "_manual_status", "") or ""
            base = f"手动模式 · 已完成 {done}/{total} 项（{pct}%）"
            self.lbl_goal_info.setText(f"{base} · {phase}" if phase else base)
        else:
            # 还没确定要学多少：先给文字反馈，进度保持 0
            self.progress_ring.setValue(0)
            self._animate_progress_bar(self.goal_progress, 0)
            extra = getattr(self, "_manual_status", "")
            self.lbl_goal_info.setText(
                f"{self._manual_goal_text()} · {extra}" if extra else self._manual_goal_text())
        self.lbl_eta.setText("")

    def _on_stage(self, phase):
        if self.stage_rail.phase == "stopping":
            return
        self.stage_rail.set_stage(phase)
        self.lbl_session_state.setText(self.stage_rail.caption)
        if phase == "study":
            return
        self._stop_worker_rotation()
        self._worker_display_states.clear()
        self._hero_worker_id = None
        title = {
            "login": "正在登录学习平台", "manual_login": "请在浏览器中完成登录",
            "syncing": "正在同步学时", "central": "正在采集集中培训课程",
            "online": "正在采集网络自学课程", "manual": "正在采集学习链接",
            "final_sync": "正在同步学习结果",
        }.get(phase, self.stage_rail.caption)
        self.lbl_current_task.setElidedText(title)
        self.lbl_current_hint.setText("登录后将自动继续" if phase == "manual_login" else "进度会在这里实时更新")
        self.current_progress.hide()
        self.course_percent.hide()

    def _on_progress(self, data):
        if self.stage_rail.phase == "stopping":
            return
        course = str(data.get("course") or "").strip()
        if self.stage_rail.phase in ("manual", "central", "online") and (
                course not in ("", "-", "—") or data.get("manual_done") or data.get("manual_status") == "正在考试"):
            self._on_stage("study")
            self.current_progress.show()
            self.course_percent.show()
        # 手动模式的总体进度载荷没有 wid，先处理掉，别当成某个 worker 的行进度
        if "manual_total" in data:
            self._apply_manual_progress(data)
            return
        wid = data.get("wid", 0)
        if not isinstance(wid, int) or not 0 <= wid < self.table.rowCount():
            return

        def _item(text, color=None):
            it = QTableWidgetItem(str(text)[:40])
            if color:
                it.setForeground(QColor(color))
            return it

        course_item = _item(data.get("course", "-"))
        course_item.setToolTip(str(data.get("course", "-")))
        self.table.setItem(wid, 1, course_item)
        progress_text = str(data.get("progress", "-"))
        if wid < len(getattr(self, "_progress_bars", [])):
            try:
                pct = max(0, min(100, int(float(progress_text.rstrip("%")))))
                self._animate_progress_bar(self._progress_bars[wid], pct)
                if wid < len(getattr(self, "_progress_labels", [])):
                    self._progress_labels[wid].setText(f"{pct}%")
            except (TypeError, ValueError, OverflowError):
                self._animate_progress_bar(self._progress_bars[wid], 0)
                self._progress_labels[wid].setText("—")
        status = str(data.get("status", "-"))
        course = str(data.get("course", "-")).strip()
        eta_text = self._worker_eta(
            wid,
            course,
            progress_text,
            status,
            data.get("eta", "-"),
        )
        self.table.setItem(wid, 3, _item(eta_text))
        self._worker_display_states[wid] = {
            "course": course,
            "status": status,
            "progress": progress_text,
            "eta": eta_text,
        }
        self._sync_worker_rotation()
        if status in {"学习中", "加载中", "查找按钮", "考试答题中"}:
            self.lbl_session_state.setText("学习中")
        elif "异常" in status or "失败" in status:
            self.lbl_session_state.setText("需要处理")
        self._set_status_cell(wid, status, self._status_kind(status))

    def _animate_ring(self, target):
        """进度环数值平滑动画（OutCubic，400ms）"""
        if getattr(self.window(), "cfg_reduced_motion", False):
            self.progress_ring.setValue(int(target))
            return
        try:
            anim = QPropertyAnimation(self.progress_ring, b"value", self)
            anim.setDuration(400)
            anim.setStartValue(self.progress_ring.value)
            anim.setEndValue(int(target))
            anim.setEasingCurve(QEasingCurve.OutCubic)
            anim.start(QPropertyAnimation.DeleteWhenStopped)
        except Exception:
            self.progress_ring.setValue(int(target))

    def _on_hours(self, data):
        import time as _time
        def hours(value):
            return f'<b>{value:g}</b> <span style="font-size:12px;font-weight:400">学时</span>'
        if "central" in data:
            self.lbl_central.setText(hours(data["central"]))
        if "online" in data:
            self.lbl_online.setText(hours(data["online"]))
        self.lbl_updated.setText("内部计数 · 估算" if data.get("internal") else
                                 "上次记录" if data.get("cached") else f"同步于 {data.get('updated', '--')}")
        if "central" not in data or "online" not in data:
            return

        # 本次已学 + 学时趋势
        total = data.get("central", 0) + data.get("online", 0)
        if self._session_start_total is None:
            self._session_start_total = total
        try:
            learned = max(0.0, total - self._session_start_total)
            self.lbl_session.setText(hours(round(learned, 2)))
            now = _time.time()
            self._hours_history.append((now, total))
            if len(self._hours_history) > 120:
                self._hours_history = self._hours_history[-120:]
            # 趋势图：最近若干点（至少2个点才画线）
            if len(self._hours_history) >= 2:
                pts = [p[1] for p in self._hours_history[-40:]]
                self.sparkline.set_data(pts)
        except Exception:
            pass

        win = self.window()

        # 手动模式：没有学时目标，进度按「已处理工作项 / 总工作项」显示。
        # 这里只能重绘最近一次状态——不能清零，否则每个学时回调都会把进度打回 0。
        mode = getattr(win, "cfg_mode", "auto")
        if mode == "manual":
            self._render_manual_progress()
            return

        c_goal = getattr(win, "cfg_central_goal", 0)
        o_goal = getattr(win, "cfg_online_goal", 0)
        c_mode = getattr(win, "cfg_central_mode", "target")
        o_mode = getattr(win, "cfg_online_mode", "target")

        c_cur = data.get("central", 0)
        o_cur = data.get("online", 0)

        # 差额模式：目标 = 阶段开始时固定的绝对目标（已有 + 差额），
        # 不再用"当前学时 + 差额"动态计算（否则进度环永远到不了100%）
        c_target = getattr(win, "cfg_central_abs_goal", 0) or (c_cur + c_goal if c_mode == "remain" else c_goal)
        o_target = getattr(win, "cfg_online_abs_goal", 0) or (o_cur + o_goal if o_mode == "remain" else o_goal)

        # Animate the active phase and update the other goal independently.
        if hasattr(self, "central_ring"):
            pending = self._auto_goal_pending(win)
            self.goal_detail.setVisible(pending or (c_target <= 0 and o_target <= 0))
            for i, (cur, target) in enumerate(((c_cur, c_target), (o_cur, o_target))):
                phase = "online" if i else "central"
                pending_target = getattr(win, f"cfg_{phase}_source", "custom") == "required"
                note = "应训时长识别中…" if pending_target else "未设置目标"
                if target > 0:
                    note = f"目标 {target:g} · 还需 {max(0, round(target-cur, 2)):g}" if cur < target else f"已达成 {target:g} 学时"
                self.metric_notes[i].setText(note)
                self.metric_notes[i].setToolTip(note)
            self.metric_notes[2].setText("本次学习趋势")
            if (c_target > 0 and c_cur < c_target) or o_target <= 0:
                self.progress_ring = self.central_ring
                self.online_ring.setValue(o_cur / o_target * 100 if o_target > 0 else 0)
            else:
                self.progress_ring = self.online_ring
                self.central_ring.setValue(c_cur / c_target * 100 if c_target > 0 else 0)
        if c_target <= 0 and o_target <= 0:
            self.progress_ring.setValue(0)
            self._animate_progress_bar(self.goal_progress, 0)
            self.lbl_goal_info.setText(
                self._goal_pending_text() if self._auto_goal_pending(win) else "不学习")
            return

        # 确定当前阶段和目标
        if c_target > 0 and c_cur < c_target:
            goal = c_target
            cur = c_cur
            label = "集中培训"
        elif o_target > 0 and o_cur < o_target:
            goal = o_target
            cur = o_cur
            label = "网络自学"
        else:
            self._animate_ring(100)
            self._animate_progress_bar(self.goal_progress, 100)
            tokens = QApplication.instance().property("moisten_tokens")
            done_color = getattr(tokens, "success", "#2e9e5b")
            self.progress_ring.setCustomBarColor(done_color, done_color)  # 完成变绿
            self.lbl_goal_info.setText(f"✓ 全部完成 集中{c_cur:.1f} 网络{o_cur:.1f}")
            self._eta_seconds = None
            self._eta_timer.stop()
            self.lbl_eta.setText("✓ 已完成")
            return

        # 计算进度（环值平滑动画）
        pct_f = min(100.0, cur / goal * 100) if goal > 0 else 0
        pct = int(pct_f)
        self._animate_ring(pct)
        self._animate_progress_bar(self.goal_progress, pct)
        remaining = max(0, goal - cur)
        self.lbl_goal_info.setText(f"{label} {cur:.1f}/{goal:.0f}学时 剩{remaining:.1f}")

        # ── ETA 计算 ──
        now = _time.time()
        if self._learn_start_time is None:
            self._learn_start_time = now
        self._progress_history.append((now, pct_f))
        if len(self._progress_history) > 20:
            self._progress_history = self._progress_history[-20:]

        if pct_f >= 100:
            self._eta_seconds = None
            self._eta_timer.stop()
            self.lbl_eta.setText(f"✓ {label}完成")
        else:
            eta_sec = self._calc_eta(pct_f, now)
            if eta_sec is not None and eta_sec > 0:
                self._eta_seconds = eta_sec
                self._eta_calc_time = now
                self._update_eta_label()
                if not self._eta_timer.isActive():
                    self._eta_timer.start()
            else:
                self.lbl_eta.setText("计算中...")

    def _calc_eta(self, pct_f, now):
        """计算ETA秒数，用首尾点+平滑过滤"""
        history = self._progress_history
        if len(history) < 2:
            return None
        # 取首尾两点算平均速率（最稳定）
        t0, p0 = history[0]
        t_last, p_last = history[-1]
        dt = t_last - t0
        dp = p_last - p0
        if dp > 0 and dt >= 1:
            rate = dp / dt  # pct/秒
            return (100 - p_last) / rate
        return None

    def _tick_eta(self):
        """每秒刷新倒计时"""
        if self._eta_seconds is None:
            # ETA 已经没必要刷新了，停掉定时器，别每秒空转
            self._eta_timer.stop()
            return
        self._update_eta_label()

    def _update_eta_label(self):
        """根据存储的eta_seconds和计算时间，显示实时倒计时"""
        import time as _time
        from datetime import datetime, timedelta
        if self._eta_seconds is None:
            return
        remaining = self._eta_seconds - (_time.time() - self._eta_calc_time)
        if remaining <= 0:
            self.lbl_eta.setText("即将完成...")
            return
        # 中文倒计时
        if remaining < 60:
            cn = f"{remaining:.0f}秒"
        elif remaining < 3600:
            m = int(remaining // 60)
            s = int(remaining % 60)
            cn = f"{m}分{s}秒" if s else f"{m}分"
        else:
            h = int(remaining // 3600)
            m = int((remaining % 3600) // 60)
            cn = f"{h}时{m}分" if m else f"{h}时"
        finish = datetime.now() + timedelta(seconds=remaining)
        self.lbl_eta.setText(f"剩余{cn}·预计{finish.strftime('%H:%M')}完成")

    def _on_eta_reset(self):
        """GUI线程内重置ETA状态（由worker通过信号触发，避免跨线程写Qt对象）"""
        self._learn_start_time = None
        self._progress_history = []
        self._worker_eta_state = {}
        self._eta_seconds = None
        self._eta_calc_time = None
        self._eta_timer.stop()
        self.lbl_eta.setText("")

    def _wait_for_choice(self, dlg):
        rail = self.stage_rail
        previous = rail.waiting
        rail.waiting = True
        rail.update()
        try:
            return dlg.exec()
        finally:
            rail.waiting = previous
            rail.update()

    def _run_exam_choice_dialog(self, *, title, headline, info_text, hint_text,
                                retry_text, skip_text, timeout, skip_icon) -> bool:
        """考试类询问弹窗（倒计时结束未操作 = 不重考/跳过）。返回 True 表示重考/再考。"""
        dlg = QDialog(self)
        style_moisten_dialog(dlg)
        dlg.setWindowTitle(title)
        dlg.setMinimumWidth(420)
        dlg.setWindowFlags(dlg.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        layout = QVBoxLayout(dlg)
        layout.setSpacing(14)
        layout.setContentsMargins(24, 22, 24, 20)

        layout.addWidget(SubtitleLabel(headline))
        info = BodyLabel(info_text)
        info.setWordWrap(True)
        layout.addWidget(info)

        hint = CaptionLabel(hint_text)
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        layout.addStretch()

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)

        btn_retry = PushButton(f"  {retry_text}")
        btn_retry.setIcon(FIF.SYNC)
        btn_retry.clicked.connect(lambda: dlg.done(1))
        btn_layout.addWidget(btn_retry)

        btn_skip = PrimaryPushButton(f"  {skip_text} ({timeout}s)")
        btn_skip.setIcon(skip_icon)
        btn_skip.clicked.connect(lambda: dlg.done(0))
        btn_layout.addWidget(btn_skip)

        layout.addLayout(btn_layout)

        countdown = [timeout]
        timer = QTimer(dlg)
        timer.setInterval(1000)

        def tick():
            countdown[0] -= 1
            if countdown[0] <= 0:
                timer.stop()
                dlg.done(0)  # 超时按"不重考/跳过"
            else:
                btn_skip.setText(f"  {skip_text} ({countdown[0]}s)")

        timer.timeout.connect(tick)
        timer.start()
        btn_retry.clicked.connect(timer.stop)
        btn_skip.clicked.connect(timer.stop)

        choice = self._wait_for_choice(dlg)
        return bool(choice == 1)

    def _begin_exam_prompt(self):
        """开始一次并发安全的考试询问：分配独立 prompt_id + Event/choice。

        返回 (询问名, prompt_id, on_choice)。调用方负责发信号，然后用
        _wait_exam_prompt 等待；GUI 线程收到选择后经 _resolve_exam_prompt
        按 prompt_id 写回 —— 多个 worker 并发询问也不会互相串台。
        """
        self._exam_prompt_seq += 1
        prompt_id = self._exam_prompt_seq
        ev = threading.Event()
        holder = [False]
        self._exam_prompt_events[prompt_id] = ev
        self._exam_prompt_choices[prompt_id] = holder

        def on_choice(choice: bool):
            if holder is not None:
                holder[0] = bool(choice)
            ev.set()

        return f"询问#{prompt_id}", prompt_id, on_choice

    async def _wait_exam_prompt(self, name, timeout, log, prompt_id, on_choice,
                                on_timeout="", default=False) -> bool:
        """等待一次考试询问的 GUI 选择；超时返回 default。"""
        ev = self._exam_prompt_events.get(prompt_id)
        if ev is None:
            return default
        holder = self._exam_prompt_choices.get(prompt_id)
        try:
            finished = await asyncio.get_event_loop().run_in_executor(
                None, lambda: ev.wait(timeout))
            if not finished:
                msg = (on_timeout.format(timeout=timeout)
                       if "{timeout}" in str(on_timeout) else on_timeout)
                if msg:
                    log(f"{name} {msg}", "yellow")
                return default
            return bool(holder[0]) if holder is not None else default
        finally:
            self._exam_prompt_events.pop(prompt_id, None)
            self._exam_prompt_choices.pop(prompt_id, None)

    def _resolve_exam_prompt(self, prompt_id, choice: bool):
        """把一次弹窗的选择写回它对应的等待方（按 prompt_id 配对，不串台）。"""
        ev = self._exam_prompt_events.get(prompt_id)
        holder = self._exam_prompt_choices.get(prompt_id)
        if holder is not None:
            holder[0] = bool(choice)
        if ev is not None:
            ev.set()

    def _on_exam_retry(self, prompt_id, exam_name, reason):
        """考试没考成/没通过：弹窗问是否重考。倒计时结束未操作 = 不重考。"""
        timeout = EXAM_RETRY_TIMEOUT
        choice = self._run_exam_choice_dialog(
            title="考试未通过",
            headline=f"「{exam_name}」未通过",
            info_text=reason or "本次考试没有完成",
            hint_text=f"不操作将在 {timeout} 秒后按「不重考」继续，不阻塞学习",
            retry_text="重考一次",
            skip_text="不重考",
            timeout=timeout,
            skip_icon=FIF.ACCEPT,
        )
        self._resolve_exam_prompt(prompt_id, choice)

    def _on_exam_passed_retry(self, prompt_id, exam_name, detail):
        """上次已通过：弹窗问跳过还是再考一次。倒计时结束未操作 = 跳过。"""
        timeout = EXAM_PASSED_RETRY_TIMEOUT
        choice = self._run_exam_choice_dialog(
            title="考试已通过",
            headline=f"「{exam_name}」上次已通过",
            info_text=f"{detail or '已通过'}。要跳过还是再考一次？",
            hint_text=f"不操作将在 {timeout} 秒后跳过（不再考），不阻塞学习",
            retry_text="再考一次",
            skip_text="跳过",
            timeout=timeout,
            skip_icon=FIF.ACCEPT,
        )
        self._resolve_exam_prompt(prompt_id, choice)

    def _on_exam_unanswered(self, prompt_id, exam_name, unanswered, total):
        """空题占比过高：按未答提交（默认）还是放弃本场。"""
        timeout = EXAM_PASSED_RETRY_TIMEOUT
        choice = self._run_exam_choice_dialog(
            title="空题较多",
            headline=f"「{exam_name}」有 {unanswered}/{total} 题未能作答",
            info_text="这样提交大概率不及格。要按未答提交，还是放弃本场？",
            hint_text=f"不操作将在 {timeout} 秒后按「按未答提交」继续，不阻塞学习",
            retry_text="按未答提交",
            skip_text="放弃本场",
            timeout=timeout,
            skip_icon=FIF.ACCEPT,
        )
        # True=按未答提交（coroutine 决定提交），False=放弃
        self._resolve_exam_prompt(prompt_id, choice)

    def _on_browser_download(self, status):
        """Chromium 下载进度提示：模态等待框，下载完成前阻止继续使用。
        status: True=开始, str=进度文本, False=下载结束"""
        if status is True:
            try:
                from PySide6.QtWidgets import QDialog, QVBoxLayout
                from qfluentwidgets import ProgressBar, SubtitleLabel, BodyLabel
                dlg = QDialog(self.window())
                style_moisten_dialog(dlg)
                dlg.setWindowTitle("正在下载内置 Chromium")
                dlg.setModal(True)
                dlg.setMinimumWidth(440)
                lay = QVBoxLayout(dlg)
                lay.setContentsMargins(24, 20, 24, 20)
                lay.setSpacing(12)
                lay.addWidget(SubtitleLabel("首次使用内置 Chromium，正在下载浏览器..."))
                bar = ProgressBar()
                bar.setRange(0, 0)  # 忙碌指示（无真实百分比，用字节反馈）
                lay.addWidget(bar)
                self._download_status_lbl = BodyLabel("准备下载...")
                lay.addWidget(self._download_status_lbl)
                self._download_dlg = dlg
                # exec() 进入嵌套事件循环：worker 线程继续下载，完成信号到达后自动关闭
                dlg.exec()
                self._download_dlg = None
            except Exception:
                self._download_dlg = None
        elif status is False:
            dlg = getattr(self, "_download_dlg", None)
            if dlg:
                dlg.accept()
                self._download_dlg = None
        else:
            # 进度文本（如 "已下载 42 MB · 12.3 MB/s"）
            lbl = getattr(self, "_download_status_lbl", None)
            if lbl:
                try:
                    lbl.setText(str(status))
                except Exception:
                    pass

    def _on_done(self, success, failed, status="completed"):
        self._stop_worker_rotation()
        self._eta_timer.stop()
        self._runtime_timer.stop()
        self.btn_stop.hide()
        self.btn_restart.setText("开始学习" if status == "refreshed" else "继续学习")
        self.btn_restart.show()
        self.btn_sync.setEnabled(True)
        if self.stage_rail.phase == "stopping":
            status = "stopped"
        elif status == "completed" and failed:
            status = "incomplete"
        self.stage_rail.set_stage(status)
        detail = f"成功 {success} 门 · 失败 {failed} 门"
        title, hint = {
            "refreshed": ("学时已同步", "已读取最新学时"),
            "goal_reached": ("目标已达成", "无需继续学习"),
            "stopped": ("学习已停止", "学习进度已保留"),
            "unconfigured": ("需要设置目标", "请检查学习目标和应训学时"),
            "incomplete": ("任务未全部完成", detail),
            "failed": ("任务未能完成", "请检查登录状态、浏览器或网络连接"),
        }.get(status, ("本次学习已结束", detail))
        self.lbl_session_state.setText("已同步" if status == "refreshed" else self.stage_rail.caption)
        self.lbl_current_task.setElidedText(title)
        self.current_progress.hide()
        self.course_percent.hide()
        self.lbl_current_hint.setText(hint)
        self.lbl_progress_summary.setText(detail if success or failed else "")
        if status in ("goal_reached", "completed"):
            InfoBar.success("完成", hint, parent=self, position=InfoBarPosition.TOP_RIGHT)

    def _on_tag_request(self, tags_by_category):

        # 加载上次选择
        saved_tags = set()
        try:
            if os.path.exists(CONFIG_PATH):
                with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                    saved_tags = set(cfg.get("selected_tags", []))
        except:
            pass

        dlg = QDialog(self)
        style_moisten_dialog(dlg)
        dlg.setWindowTitle("选择标签")
        dlg.setMinimumWidth(500)
        dlg.setMinimumHeight(500)

        outer = QVBoxLayout(dlg)
        outer.setSpacing(12)
        outer.setContentsMargins(20, 20, 20, 20)

        header = QHBoxLayout()
        title = SubtitleLabel("选择要学习的标签")
        header.addWidget(title)
        header.addStretch()
        btn_all = PushButton("全选")
        btn_none = PushButton("全不选")
        header.addWidget(btn_all)
        header.addWidget(btn_none)
        outer.addLayout(header)

        hint = CaptionLabel("不选则学习全部内容")
        hint.setObjectName("muted")
        outer.addWidget(hint)

        # Scroll area with checkboxes
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_widget = QWidget()
        scroll_layout = QVBoxLayout(scroll_widget)
        scroll_layout.setSpacing(2)
        scroll_layout.setContentsMargins(8, 8, 8, 8)

        all_tags = []
        checkboxes = []
        for category, tags in tags_by_category.items():
            # Category header
            cat_label = StrongBodyLabel(category)
            cat_label.setStyleSheet("margin-top: 8px;")
            scroll_layout.addWidget(cat_label)

            # 防御：异常数据（如单个字符串）也按可迭代处理，避免槽抛异常导致事件永不放行
            if not isinstance(tags, (list, tuple, set)):
                tags = [tags]
            for tag in tags:
                all_tags.append(tag)
                cb = CheckBox(f"  {tag}")
                cb.setChecked(tag in saved_tags)
                checkboxes.append(cb)
                scroll_layout.addWidget(cb)

        scroll_layout.addStretch()
        scroll.setWidget(scroll_widget)
        outer.addWidget(scroll, 1)

        # All/None buttons
        def select_all():
            for cb in checkboxes:
                cb.setChecked(True)
        def select_none():
            for cb in checkboxes:
                cb.setChecked(False)
        btn_all.clicked.connect(select_all)
        btn_none.clicked.connect(select_none)

        # Action buttons
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_skip = PushButton("跳过")
        btn_skip.clicked.connect(lambda: dlg.done(0))
        btn_layout.addWidget(btn_skip)
        btn_ok = PrimaryPushButton("确认选择")
        btn_ok.clicked.connect(lambda: dlg.done(1))
        btn_layout.addWidget(btn_ok)
        outer.addLayout(btn_layout)

        # 自动确认倒计时：超时按当前勾选继续，避免 worker 超时后用过期标签
        TIMEOUT = 30
        countdown = [TIMEOUT]
        timer = QTimer(dlg)
        timer.setInterval(1000)

        def tick():
            countdown[0] -= 1
            if countdown[0] <= 0:
                timer.stop()
                dlg.done(1)  # 按当前勾选自动确认
            else:
                btn_ok.setText(f"确认选择 ({countdown[0]}s)")

        timer.timeout.connect(tick)
        timer.start()
        btn_skip.clicked.connect(timer.stop)
        btn_ok.clicked.connect(timer.stop)

        result = self._wait_for_choice(dlg)

        if result:
            selected = [all_tags[i] for i, cb in enumerate(checkboxes) if cb.isChecked()]
        else:
            selected = []

        # 保存选择
        try:
            cfg = {}
            if os.path.exists(CONFIG_PATH):
                with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
            cfg["selected_tags"] = selected
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False, indent=2)
        except:
            pass

        win = self.window()
        win.cfg_tags = selected
        if selected:
            self._on_log(f"已选择 {len(selected)} 个标签", "green")
        else:
            self._on_log("未选择标签，将学习全部", "yellow")
        self._tag_event.set()

    def _on_tag_confirm(self, saved_tags, tags_by_category):
        """有已保存标签时，询问用户：使用已保存 / 重新选择 / 跳过"""

        TIMEOUT = 10  # 秒

        dlg = QDialog(self)
        style_moisten_dialog(dlg)
        dlg.setWindowTitle("标签筛选")
        dlg.setMinimumWidth(400)

        layout = QVBoxLayout(dlg)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)

        title = SubtitleLabel("标签筛选")
        layout.addWidget(title)

        tags_text = ", ".join(saved_tags[:5])
        if len(saved_tags) > 5:
            tags_text += f" 等{len(saved_tags)}个"
        info = BodyLabel(f"已保存标签: {tags_text}")
        info.setWordWrap(True)
        layout.addWidget(info)

        layout.addStretch()

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)

        btn_skip = PushButton("  跳过（学习全部）")
        btn_skip.setIcon(FIF.CLOSE)
        btn_skip.clicked.connect(lambda: dlg.done(0))
        btn_layout.addWidget(btn_skip)

        btn_resel = PushButton("  重新选择")
        btn_resel.setIcon(FIF.EDIT)
        btn_resel.clicked.connect(lambda: dlg.done(1))
        btn_layout.addWidget(btn_resel)

        btn_use = PrimaryPushButton(f"  使用已保存 ({TIMEOUT}s)")
        btn_use.setIcon(FIF.ACCEPT_MEDIUM)
        btn_use.clicked.connect(lambda: dlg.done(2))
        btn_layout.addWidget(btn_use)

        layout.addLayout(btn_layout)

        # 倒计时
        countdown = [TIMEOUT]
        timer = QTimer(dlg)
        timer.setInterval(1000)

        def tick():
            countdown[0] -= 1
            if countdown[0] <= 0:
                timer.stop()
                dlg.done(2)
            else:
                btn_use.setText(f"  使用已保存 ({countdown[0]}s)")

        timer.timeout.connect(tick)
        timer.start()

        # 用户点击任何按钮时停止倒计时
        btn_skip.clicked.connect(timer.stop)
        btn_resel.clicked.connect(timer.stop)
        btn_use.clicked.connect(timer.stop)

        result = self._wait_for_choice(dlg)

        win = self.window()
        if result == 2:
            # 使用已保存标签
            win.cfg_tags = list(saved_tags)
        elif result == 1:
            # 重新选择：弹出完整标签选择框
            self._on_tag_request(tags_by_category)
            return  # _on_tag_request 会设置 _tag_event
        else:
            # 跳过
            win.cfg_tags = []

        self._on_log(f"标签: {', '.join(win.cfg_tags)}" if win.cfg_tags else "跳过标签筛选", "green" if win.cfg_tags else "yellow")
        self._tag_event.set()

    def _on_page_confirm(self, last_page):
        """询问是否从上次保存的页码继续"""

        TIMEOUT = 10

        dlg = QDialog(self)
        style_moisten_dialog(dlg)
        dlg.setWindowTitle("继续学习")
        dlg.setMinimumWidth(380)

        layout = QVBoxLayout(dlg)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)

        title = SubtitleLabel("继续学习")
        layout.addWidget(title)

        info = BodyLabel(f"上次学习到第 {last_page} 页，是否继续？")
        info.setWordWrap(True)
        layout.addWidget(info)

        layout.addStretch()

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)

        btn_restart = PushButton("  从第1页开始")
        btn_restart.setIcon(FIF.CLOSE)
        btn_restart.clicked.connect(lambda: dlg.done(0))
        btn_layout.addWidget(btn_restart)

        btn_continue = PrimaryPushButton(f"  继续第{last_page}页 ({TIMEOUT}s)")
        btn_continue.setIcon(FIF.PLAY)
        btn_continue.clicked.connect(lambda: dlg.done(1))
        btn_layout.addWidget(btn_continue)

        layout.addLayout(btn_layout)

        countdown = [TIMEOUT]
        timer = QTimer(dlg)
        timer.setInterval(1000)

        def tick():
            countdown[0] -= 1
            if countdown[0] <= 0:
                timer.stop()
                dlg.done(1)
            else:
                btn_continue.setText(f"  继续第{last_page}页 ({countdown[0]}s)")

        timer.timeout.connect(tick)
        timer.start()

        btn_restart.clicked.connect(timer.stop)
        btn_continue.clicked.connect(timer.stop)

        result = self._wait_for_choice(dlg)

        self._page_resume = (result == 1)
        self._page_event.set()


# ─── Main Window ───────────────────────────────────────────────────

from PySide6.QtWidgets import QMainWindow


class _BaseWindow(QMainWindow):
    """原生窗口壳层 + QFluentWidgets 官方 NavigationInterface。"""

    def __init__(self):
        super().__init__()
        self._stack = QStackedWidget()
        self.navigationInterface = NavigationInterface(
            self, showMenuButton=True, showReturnButton=False, collapsible=False)
        self.navigationInterface.setObjectName("navRail")
        self.navigationInterface.setExpandWidth(204)
        self.navigationInterface.setMenuButtonVisible(True)
        self.navigationInterface.panel.menuButton.setAccessibleName("展开或收起侧边栏")
        self.navigationInterface.expand()
        # 菜单项之间留出更明确的呼吸感，避免放大文字后侧栏显得拥挤。
        self.navigationInterface.panel.topLayout.setSpacing(6)
        QApplication.instance().setProperty("moisten_navigation", self.navigationInterface)
        shell = QWidget(self)
        shell_layout = QHBoxLayout(shell)
        # 壳层必须铺满窗口：参考稿的工作区背景直接贴到右侧/底部边缘，
        # 不能让 QMainWindow 的 page 色在外圈露出来。
        shell_layout.setContentsMargins(0, 0, 0, 0)
        shell_layout.setSpacing(0)
        shell_layout.addWidget(self.navigationInterface)
        shell_layout.addWidget(self._stack, 1)
        self.setCentralWidget(shell)

    def addSubInterface(self, widget, icon, text, **kw):
        self._stack.addWidget(widget)
        route_key = widget.objectName()
        # NavigationTreeWidget.clicked(bool) 的参数表示选中状态，不能覆盖路由。
        on_click = (lambda checked=False: self._on_navigation(route_key)) \
            if hasattr(self, "_on_navigation") else (lambda: self.switchTo(widget))
        self.navigationInterface.addItem(
            route_key, icon, text,
            onClick=on_click,
            position=kw.get("position", NavigationItemPosition.TOP),
        )

    def switchTo(self, widget):
        self._stack.setCurrentWidget(widget)


# 窗口尺寸决策（纯函数，便于单测）：根据屏幕可用区域决定窗口该多大、是否最大化。
# 返回 (should_maximize, resize_w, resize_h, min_w, min_h)。
def _resolve_start_window_geometry(avail_w: int, avail_h: int,
                                   default_w: int = 1440, default_h: int = 900,
                                   min_w: int = 1120, min_h: int = 720) -> tuple:
    if avail_w <= 0 or avail_h <= 0:
        return False, default_w, default_h, min_w, min_h
    # 头部品牌栏 + 底部操作按钮的最小内容高度：低于它缩了也挤不下 → 最大化
    content_min_h = 680
    if avail_h < content_min_h:
        return True, default_w, default_h, min_w, min_h
    resize_w = int(min(default_w, avail_w))
    resize_h = int(min(default_h, max(content_min_h, avail_h - 40)))
    resize_h = int(max(content_min_h, resize_h))
    new_min_w = int(min(default_w, min_w, avail_w - 80))
    new_min_h = int(min(default_h, min_h, avail_h - 80))
    return False, resize_w, resize_h, new_min_w, new_min_h


class MainWindow(_BaseWindow):
    update_check_signal = Signal(object)  # (latest, needs_update, notes, download_urls)
    update_check_fail_signal = Signal(str)

    def showEvent(self, event):
        super().showEvent(event)
        if not event.spontaneous() and getattr(self, "_start_maximized", False):
            self.showMaximized()
            self._start_maximized = False

    def switchTo(self, widget, instant=False):
        previous = self._stack.currentWidget()
        if previous is widget:
            if instant:
                self._clear_transition()
            return
        self._clear_transition()
        if instant or self.cfg_reduced_motion or not self.isVisible() or not previous or not previous.isVisible():
            super().switchTo(widget)
            return
        # Switch the real stack immediately. Only the outgoing snapshot moves,
        # so rapid clicks and keyboard input always reach the new page.
        snapshot = previous.grab()
        super().switchTo(widget)
        cover = QLabel(self._stack)
        cover.setAttribute(Qt.WA_TransparentForMouseEvents)
        cover.setPixmap(snapshot)
        cover.setGeometry(self._stack.rect())
        effect = _HeroSlideFadeEffect(cover)
        cover.setGraphicsEffect(effect)
        cover.show()
        cover.raise_()
        group = QParallelAnimationGroup(cover)
        self._page_transition = (cover, group)
        order = list(self._main_pages)
        source, target = previous.objectName(), widget.objectName()
        if source in order and target in order:
            slide = QPropertyAnimation(effect, b"offsetY", group)
            slide.setDuration(220)
            slide.setStartValue(0.0)
            slide.setEndValue(-12.0 if order.index(target) > order.index(source) else 12.0)
            slide.setEasingCurve(QEasingCurve.OutCubic)
            group.addAnimation(slide)
        fade = QPropertyAnimation(effect, b"opacity", group)
        fade.setDuration(220)
        fade.setStartValue(1.0)
        fade.setEndValue(0.0)
        fade.setEasingCurve(QEasingCurve.OutCubic)
        group.addAnimation(fade)
        group.finished.connect(self._clear_transition)
        group.start()

    def _clear_transition(self):
        if getattr(self, "_page_transition", None):
            cover, group = self._page_transition
            self._page_transition = None
            group.stop()
            cover.hide()
            cover.deleteLater()

    def closeEvent(self, event):
        """关闭窗口时二次确认并清理资源。

        更新流程里的退出必须直接放行：那是程序自己发起的重启，再弹一次
        "确认退出"会让用户白点一下；更糟的是旧进程会一直卡在弹窗上不退，
        等不及的 relaunch 于是又叠一个新版实例起来。
        """
        if getattr(self, "_quitting_for_update", False):
            confirmed = True
        else:
            dlg = Dialog("确认退出", "确定要退出吗？学习进度会自动保存。", self)
            style_moisten_dialog(dlg)
            dlg.cancelButton.setText("取消")
            dlg.yesButton.setText("退出")
            confirmed = bool(dlg.exec())
        if confirmed:
            dash = getattr(self, "screen_dashboard", None)
            # 1) 请求协作式停止（置位停止标志、解除对话框等待，让 worker 尽快退出）
            if dash:
                dash._stop_current_learning()
            # 2) 等待 worker 线程结束（限时，避免 GUI 卡死）
            worker = getattr(dash, "_worker", None) if dash else None
            if worker and worker.isRunning():
                # 先给业务协程一个短暂的协作式退出窗口；如果正卡在
                # Playwright 导航/等待中，取消 worker 自己的 asyncio 主任务，
                # 让 _run_learning 的 finally 负责关闭浏览器。
                if not worker.wait(2500):
                    worker.cancel_pending()
                if not worker.wait(10000):
                    # 最后的兜底只处理 Playwright 进程并终止线程，避免窗口
                    # 永远停留在“仍在学习”状态。正常路径不会走到这里。
                    try:
                        from main import _kill_playwright_chrome
                        _kill_playwright_chrome()
                    except Exception:
                        pass
                    try:
                        worker.terminate()
                        worker.wait(3000)
                    except Exception:
                        pass
                if worker.isRunning():
                    InfoBar.warning(
                        "仍在学习",
                        "任务尚未安全停止，请稍后再退出，避免损坏学习进度。",
                        parent=self,
                        position=InfoBarPosition.TOP,
                        duration=5000,
                    )
                    event.ignore()
                    return
            # 3) 清理浏览器（worker 结束后再关，避免两个事件循环并发操作同一 context）
            try:
                learner = dash._learner if dash else None
                if learner:
                    import asyncio
                    loop = asyncio.new_event_loop()
                    loop.run_until_complete(learner.close())
                    loop.close()
            except:
                pass
            event.accept()
        else:
            event.ignore()

    def __init__(self):
        super().__init__()
        self.setWindowTitle("润物 Moisten")
        # 默认/最小尺寸要足够容纳各设置页内容（过小会导致文字被裁切）。
        # 但有些电脑分辨率/缩放不够，1440×900 直接开出来会把底部按钮顶出屏幕
        # （标题栏保持在屏内，窗口底边被裁），最大化才看得见。这里在启动时对照
        # 当前屏幕的可用区域做三件事：
        #   1) 太大 → 缩到屏幕范围内（含任务栏余量），让底部按钮不被裁掉；
        #   2) 最小尺寸按屏幕放宽，别比屏幕还大；
        #   3) 屏幕实在矮到放不下默认内容 → 直接最大化。
        # 正常分辨率的屏幕不受影响，仍以窗口模式打开。
        self._start_maximized = False
        # 某些电脑分辨率/缩放不够：默认 1440×900 开出来会把底部按钮顶出屏幕，
        # 最大化才看得见。这里按当前屏幕可用区域决定是"缩小到屏幕内"还是
        # "直接最大化"，交给 showEvent 落地，避免与多次 show() 打架。
        try:
            screen = QApplication.primaryScreen()
            avail = screen.availableGeometry() if screen else None
        except Exception:
            avail = None
        start_max, resize_w, resize_h, new_min_w, new_min_h = (
            _resolve_start_window_geometry(
                avail.width() if avail else 0, avail.height() if avail else 0))
        self.resize(resize_w, resize_h)
        self.setMinimumSize(new_min_w, new_min_h)
        self._start_maximized = start_max
        self._drag_pos = None
        self._update_in_progress = False
        self._quitting_for_update = False   # 更新触发的自动退出：不再二次确认
        self._update_download_path = ""
        self._update_wait_started = 0.0
        self._update_wait_timer = None

        # 设置窗口图标
        icon_path = _get_resource_path("icon.png")
        # macOS：窗口图标交给系统（bundle 的 icns）。
        # 仍用 png 构造 app_icon 供启动画面使用，但**不** setWindowIcon，
        # 否则 Qt 会用大尺寸 PNG 覆盖 Dock 图标，出现"一大一小"两个图标。
        app_icon = QIcon(icon_path) if os.path.exists(icon_path) else QIcon()
        if platform.system() != "Darwin":
            self.setWindowIcon(QApplication.windowIcon() if sys.platform == "win32" else app_icon)

        # 创建启动画面
        from qfluentwidgets import SplashScreen
        self.splashScreen = SplashScreen(app_icon, self)
        self.splashScreen.setIconSize(QSize(128, 128))
        # Keep the page stack hidden until all controls belong to their final page.
        self.centralWidget().hide()
        if QApplication.platformName() == "windows" and getattr(sys, "frozen", False):
            # Explorer reads window properties when the taskbar button first appears.
            try:
                import windows_taskbar
                clear = windows_taskbar.configure(int(self.winId()), _get_resource_path("icon.ico"), debug)
                QApplication.instance().aboutToQuit.connect(clear)
            except Exception as exc:
                debug(f"Windows 任务栏属性设置失败: {exc}")
        self.show()

        self.cfg_password = ""
        self._load_saved_config()
        self._createSubInterfaces()
        apply_theme(QApplication.instance(), self.cfg_theme_mode)
        self.screen_dashboard.prepare_saved_session()
        self.show_identity(self.cfg_username)
        self._on_navigation(next(iter(self.pending_setup()), "dashboard"), instant=True)
        self._checking_update = False
        self._manual_check = False
        self.update_check_signal.connect(self._on_update_result)
        self.update_check_fail_signal.connect(self._on_update_check_fail)
        self._startup_check = QTimer(self)
        self._startup_check.setSingleShot(True)
        self._startup_check.timeout.connect(self._check_update)
        self.centralWidget().show()
        self.splashScreen.finish()
        if sys.argv[1:] != ["--check-ui"]:
            self._startup_check.start(2000)

    def _createSubInterfaces(self):
        nav = self.navigationInterface
        nav.addWidget("brand", BrandNavigationWidget(_get_resource_path("icon.png"), nav),
                      position=NavigationItemPosition.TOP)
        self.screen_dashboard = DashboardScreen(self)
        self.screen_dashboard.setObjectName("dashboard")
        self.screen_learning = GoalScreen(self)
        self.screen_account = LoginScreen(self)
        self.screen_runtime = RuntimePage(self)
        self.screen_exam = ExamPage(self)
        self.screen_appearance = AppearancePage(self)
        self._main_pages = {}
        for widget, icon, title in (
            (self.screen_dashboard, FIF.HOME, "学习概览"),
            (self.screen_learning, FIF.BOOK_SHELF, "学习设置"),
            (self.screen_account, FIF.PEOPLE, "账号与登录"),
            (self.screen_runtime, FIF.SETTING, "运行与浏览器"),
            (self.screen_exam, FIF.CHECKBOX, "考试答题"),
            (self.screen_appearance, FIF.PALETTE, "外观与更新"),
        ):
            if widget == self.screen_account:
                nav.addSeparator()
            self._main_pages[widget.objectName()] = widget
            self.addSubInterface(widget, icon, title)
        nav.addItem("theme-shortcut", FIF.BRIGHTNESS, "切换明暗外观", selectable=False,
                    onClick=self._toggle_theme, position=NavigationItemPosition.BOTTOM)
        self.profile_item = nav.addItem("profile", FIF.PEOPLE, "当前账号",
            selectable=False, position=NavigationItemPosition.BOTTOM,
            onClick=lambda: self._on_navigation("account"))
        for key, callback in (("Ctrl+Return", self._start_shortcut), ("Ctrl+Enter", self._start_shortcut),
                              ("Ctrl+R", lambda: self._start_shortcut(True)), ("Ctrl+Alt+L", self._log_shortcut)):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setAutoRepeat(False)
            shortcut.activated.connect(callback)

    def _start_shortcut(self, refresh=False):
        if not self.task_active():
            self.run_task(refresh=refresh, instant=True)

    def _log_shortcut(self):
        dashboard = self.screen_dashboard
        show = self._stack.currentWidget() != dashboard or not dashboard.log_card.isVisible()
        self._on_navigation("dashboard", instant=True)
        if show != dashboard.log_card.isVisible():
            dashboard._toggle_log()

    def pending_setup(self, refresh=False):
        pending = []
        if not self.has_runtime:
            pending.append("runtime")
        if not self.cfg_username or (self.cfg_auto_login and not self.has_password):
            pending.append("account")
        ready = bool(self.cfg_manual_urls) if self.cfg_mode == "manual" else (
            self.cfg_central_source == "required" or self.cfg_online_source == "required"
            or self.cfg_central_goal > 0 or self.cfg_online_goal > 0)
        if not refresh and not ready:
            pending.append("learning")
        return pending

    def task_active(self):
        worker = getattr(self.screen_dashboard, "_worker", None)
        return bool(worker and worker.isRunning())

    def settings_locked(self):
        panel = self.screen_dashboard
        return (self._update_in_progress or getattr(panel, "_restart_pending", False)
                or (self.task_active() and not panel.btn_stop.isEnabled()))

    def run_task(self, refresh=False, instant=False):
        if not refresh and self.screen_learning.resolving_links:
            return
        if self.settings_locked() or (refresh and self.task_active()):
            return
        pending = self.pending_setup(refresh)
        self._on_navigation(pending[0] if pending else "dashboard", instant=instant)
        if not pending:
            self.screen_dashboard.start_learning(refresh=refresh)

    def after_save(self, key, guiding, start=False):
        if start or self.task_active():
            self.run_task()
            return
        dashboard = self.screen_dashboard
        dashboard._set_goal_info(self)
        dashboard.lbl_mode.setText("手动模式" if self.cfg_mode == "manual" else "自动模式")
        if not getattr(dashboard, "_worker", None):
            dashboard.prepare_saved_session()
        if guiding and key in ("account", "runtime", "learning"):
            pending = self.pending_setup()
            self._on_navigation(pending[0] if pending else "dashboard")

    def sync_current_page(self):
        page = self._stack.currentWidget()
        if isinstance(page, SettingsPage):
            page.sync_actions()

    def show_identity(self, name):
        text = name.strip() or getattr(self, "cfg_username", "") or "当前账号"
        self.profile_item.setText(QFontMetrics(self.profile_item.font()).elidedText(text, Qt.ElideRight, 124))
        self.profile_item.setToolTip(text + " · 账号与登录")
        self.profile_item.setAccessibleName(text + " · 账号与登录")

    def _toggle_theme(self):
        self.screen_appearance.theme.setCurrentItem("light" if _is_dark_theme() else "dark")

    def _on_navigation(self, key, instant=False):
        self.switchTo(self._main_pages[key], instant)
        self.navigationInterface.setCurrentItem(key)

    def _check_update(self, *, manual=False):
        if self._update_in_progress:
            return
        if manual:
            # A click during the startup check should share its result.
            self._startup_check.stop()
            self._manual_check = True
            self.screen_appearance.show_check_status("正在获取最新版本信息…", busy=True)
        if self._checking_update:
            return
        self._checking_update = True

        def run():
            try:
                result = check_for_update()
            except Exception as exc:
                self.update_check_fail_signal.emit(str(exc) or "无法获取更新清单")
            else:
                self.update_check_signal.emit(result)

        threading.Thread(target=run, daemon=True).start()

    def _finish_check(self, message):
        manual = self._manual_check
        self._manual_check = self._checking_update = False
        if manual:
            self.screen_appearance.show_check_status(message)
        return manual

    def _on_update_check_fail(self, message):
        if self._finish_check(f"检查失败，{message}"):
            InfoBar.error("检查失败", message, parent=self, position=InfoBarPosition.TOP_RIGHT)
        else:
            debug(f"自动检查更新失败: {message}")

    def _on_update_result(self, result):
        latest, needs_update, notes, download_urls = result
        if not needs_update:
            message = f"已是最新版本 v{CURRENT_VERSION}"
            if self._finish_check(message):
                InfoBar.success("检查更新", message, parent=self, position=InfoBarPosition.TOP_RIGHT)
            return

        self._finish_check(f"发现新版本 v{latest}")
        prompt = UpdatePrompt(self, latest, notes)
        prompt.accepted.connect(lambda: self._do_update(download_urls))
        prompt.open()

    def _do_update(self, download_urls):
        """下载新版本并替换自己"""
        import platform as _plat

        # 选择对应平台的下载链接
        if _plat.system() == "Windows":
            url = download_urls.get("Windows-zip", "")
            if not (getattr(sys, "frozen", False) and download_urls.get("Windows-sha256") and download_urls.get("Windows-size")):
                url = ""
        else:
            # macOS 优先 .zip（免密替换），没有则退回 .pkg（需授权）
            url = (download_urls.get("macOS-zip")
                   or download_urls.get("macOS", ""))

        if not url:
            InfoBar.warning("提示", "未找到对应平台的下载链接", parent=self, position=InfoBarPosition.TOP)
            import webbrowser
            webbrowser.open(DOWNLOAD_URL)
            return

        # 下载进度对话框（Fluent 风格）
        dlg = QDialog(self)
        style_moisten_dialog(dlg)
        dlg.setWindowModality(Qt.WindowModal)
        dlg.setWindowTitle("正在更新")
        dlg.setMinimumWidth(400)
        dlg.setWindowFlags(dlg.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        layout = QVBoxLayout(dlg)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        lbl_title = SubtitleLabel("正在下载新版本...")
        layout.addWidget(lbl_title)

        progress_bar = ProgressBar()
        progress_bar.setValue(0)
        layout.addWidget(progress_bar)

        lbl_status = BodyLabel("准备下载...")
        layout.addWidget(lbl_status)

        btn_cancel = PushButton("取消")
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_row.addWidget(btn_cancel)
        layout.addLayout(btn_row)

        cancel_flag = [False]
        download_done = [False]  # 下载是否已成功完成（区分"点X关闭"与"完成"）

        # 对话框被关闭（含标题栏 X）且未完成下载 → 取消下载
        dlg.finished.connect(lambda: cancel_flag.__setitem__(0, True) if not download_done[0] else None)

        # 下载线程完成后切回 GUI 线程执行安装/提示（Qt 控件只能在 GUI 线程操作）
        from PySide6.QtCore import QObject as _QObject
        class _UpdateBridge(_QObject):
            apply = Signal(str)
            fail = Signal(str)
        _bridge = _UpdateBridge()
        _bridge.apply.connect(dlg.accept)
        _bridge.apply.connect(self._apply_update)
        _bridge.fail.connect(lambda err: InfoBar.error("更新失败", err, parent=self, position=InfoBarPosition.TOP))

        def do_download():
            import shutil
            download_dir = None
            import tempfile as _tf
            from PySide6.QtCore import QMetaObject, Q_ARG
            try:
                filename = url.split("/")[-1]
                download_dir = _tf.mkdtemp(prefix="Moisten-")
                download_path = os.path.join(download_dir, filename)

                def progress(source, received, total):
                    if cancel_flag[0]:
                        return
                    pct = int(received * 100 / total) if total else 0
                    text = f"{source} · 正在连接…" if not received else f"{source} · 已下载 {received / 1048576:.1f} MB"
                    if received and total:
                        text += f" / {total / 1048576:.1f} MB ({pct}%)"
                    QMetaObject.invokeMethod(progress_bar, "setValue", Qt.QueuedConnection, Q_ARG(int, pct))
                    QMetaObject.invokeMethod(lbl_status, "setText", Qt.QueuedConnection, Q_ARG(str, text))

                windows = sys.platform == "win32"
                source = download_package(
                    url, download_path, size=download_urls["Windows-size"] if windows else 0,
                    digest=download_urls["Windows-sha256"] if windows else None,
                    progress=progress, cancelled=lambda: cancel_flag[0],
                    curl=_download_via_system_curl, validate=_looks_like_installer,
                )
                if not source or cancel_flag[0]:
                    return
                QMetaObject.invokeMethod(lbl_status, "setText", Qt.QueuedConnection, Q_ARG(str, "下载完成，正在安装..."))
                QMetaObject.invokeMethod(progress_bar, "setValue", Qt.QueuedConnection, Q_ARG(int, 100))
                if cancel_flag[0]:
                    return
                if sys.platform == "win32":
                    download_path = stage_update(download_path, sys.executable,
                                                 download_urls["Windows-version"],
                                                 download_urls["Windows-sha256"])
                    if cancel_flag[0]:
                        shutil.rmtree(os.path.dirname(os.path.dirname(download_path)), ignore_errors=True)
                        return
                download_done[0] = True  # 完成后再关闭对话框不会触发取消
                _bridge.apply.emit(download_path)

            except Exception as e:
                QMetaObject.invokeMethod(dlg, "reject", Qt.QueuedConnection)
                # 经信号切回 GUI 线程弹提示（下载线程不允许创建 Qt 控件）
                if not cancel_flag[0]:
                    _bridge.fail.emit(str(e))
            finally:
                if download_dir and (not download_done[0] or sys.platform == "win32"):
                    shutil.rmtree(download_dir, ignore_errors=True)

        btn_cancel.clicked.connect(lambda: (cancel_flag.__setitem__(0, True), dlg.reject()))
        dlg.show()
        import threading
        threading.Thread(target=do_download, daemon=True).start()

    def _apply_update(self, download_path):
        """下载完成后先结束学习和浏览器，再启动更新进程。"""
        if self._update_in_progress:
            return
        self._update_in_progress = True
        self._update_download_path = download_path
        self._update_wait_started = __import__("time").monotonic()
        self._update_cancel_requested = False
        self._set_update_status("正在关闭学习任务和浏览器…")
        dash = getattr(self, "screen_dashboard", None)
        worker = getattr(dash, "_worker", None) if dash else None
        if worker and worker.isRunning():
            dash._stop_current_learning()
            self._update_wait_timer = QTimer(self)
            self._update_wait_timer.setInterval(200)
            self._update_wait_timer.timeout.connect(self._poll_update_shutdown)
            self._update_wait_timer.start()
        else:
            self._finish_update_shutdown(False)

    def _set_update_status(self, message):
        dash = getattr(self, "screen_dashboard", None)
        if dash is not None:
            dash.lbl_session_state.setText(message)

    def _poll_update_shutdown(self):
        dash = getattr(self, "screen_dashboard", None)
        worker = getattr(dash, "_worker", None) if dash else None
        if not worker or not worker.isRunning():
            self._finish_update_shutdown(False)
            return
        elapsed = __import__("time").monotonic() - self._update_wait_started
        if elapsed >= 3 and not getattr(self, "_update_cancel_requested", False):
            # Playwright 的导航等待可能不检查协作停止标志；取消主协程后
            # 仍由 worker 的 finally 保存会话并关闭浏览器。
            self._update_cancel_requested = True
            worker.cancel_pending()
        if elapsed < 20:
            self._set_update_status(f"正在关闭学习任务… {int(elapsed)} / 20 秒")
            return
        try:
            from main import _kill_playwright_chrome
            _kill_playwright_chrome()
        except Exception:
            pass
        try:
            worker.terminate()
            worker.wait(3000)
        except Exception:
            pass
        if worker.isRunning():
            self._update_wait_timer.stop()
            self._update_wait_timer.deleteLater()
            self._update_wait_timer = None
            self._update_in_progress = False
            self._set_update_status("学习任务未能关闭；请手动退出后运行已下载的新版本")
            InfoBar.error("更新未完成", "学习任务仍在运行，未启动新版以避免文件占用",
                          parent=self, position=InfoBarPosition.TOP)
            return
        self._finish_update_shutdown(True)

    def _finish_update_shutdown(self, forced):
        if self._update_wait_timer:
            self._update_wait_timer.stop()
            self._update_wait_timer.deleteLater()
            self._update_wait_timer = None
        self._set_update_status("浏览器关闭超时，正在强制重启…" if forced else "浏览器已关闭，正在重启…")
        QTimer.singleShot(250, self._launch_update_process)

    def _launch_update_process(self):
        """用下载的文件替换自己（通过外部脚本 / 同目录直接启动新版本）"""
        import platform as _plat
        import subprocess
        import tempfile
        download_path = self._update_download_path
        if not download_path or not os.path.isfile(download_path):
            self._update_in_progress = False
            InfoBar.error("更新失败", "下载文件不存在，请重新下载更新", parent=self,
                          position=InfoBarPosition.TOP)
            return
        current = sys.executable

        if _plat.system() == "Windows":
            try:
                schedule_update(current, download_path)
            except Exception as exc:
                self._update_in_progress = False
                InfoBar.error("更新失败", str(exc)[:180], parent=self, position=InfoBarPosition.TOP)
                return
            self._quitting_for_update = True
            QTimer.singleShot(300, QApplication.instance().quit)
        elif _plat.system() == "Darwin":
            self._launch_macos_update(download_path)
        else:
            # 源码运行，打开下载目录
            try:
                os.system(f'open "{os.path.dirname(download_path)}"')
            except Exception:
                pass
            self._update_in_progress = False

    def _launch_macos_update(self, download_path):
        """macOS 自动更新：优先免密 zip 替换，其次 pkg + installer。

        两条路径：
        1) **.zip（首选，免密）**：解压后直接替换 .app。前提是 .app 归当前
           用户所有（安装包的 postinstall 已保证）。全程只需要应用自己的
           进度条，不弹系统授权框 —— 这就是"点一下、跑完进度、重启即新版"。
        2) **.pkg（兜底）**：需要 root，走 installer(8) 并弹系统授权框。
           适用于 .app 仍属 root（老版本装的）或 zip 不可用时。
        """
        lowered = str(download_path).lower()
        if lowered.endswith(".zip"):
            target_app = _resolve_macos_target_app()
            if target_app is None:
                self._update_in_progress = False
                InfoBar.warning("需要手动安装", "未找到应用包，请到下载页获取最新版本",
                                parent=self, position=InfoBarPosition.TOP)
                return
            if not _can_write_app(target_app):
                # 属主还是 root：本次退回 pkg（会弹授权），装完后 postinstall
                # 会把归属改成当前用户，之后就走免密了
                debug(f"macOS 更新: {target_app} 不可写，回退 pkg 安装")
                self._set_update_status("需要一次授权以完成首次免密配置…")
                self._update_in_progress = False
                InfoBar.warning("需要授权一次",
                                "已下载更新，但需要管理员授权完成本次安装；"
                                "完成后以后即可免密自动更新",
                                parent=self, position=InfoBarPosition.TOP, duration=8000)
                return
            self._set_update_status("正在重启并替换为新版本…")
            InfoBar.success("更新中", "即将重启完成更新", parent=self,
                            position=InfoBarPosition.TOP)
            _schedule_macos_zip_replace(download_path, target_app)
            self._quitting_for_update = True
            QTimer.singleShot(500, QApplication.instance().quit)
            return

        if not lowered.endswith(".pkg"):
            InfoBar.warning("需要手动安装", "当前产物不是 .pkg/.zip 安装包，请到下载页获取最新版本",
                            parent=self, position=InfoBarPosition.TOP)
            self._update_in_progress = False
            return
        if _macos_app_bundle() is None:
            # 源码/非打包运行：没有可替换的 .app，交给用户自己装
            try:
                subprocess.Popen(["/usr/bin/open", download_path])
            except Exception:
                pass
            InfoBar.info("更新", "已打开安装包，请按提示完成安装",
                         parent=self, position=InfoBarPosition.TOP)
            self._update_in_progress = False
            return

        # 关键：installer(8) 覆盖 /Applications/Moisten.app 时，如果旧 .app 仍在运行，
        # 文件被占用会导致"目录重建但内容没替换"——更新看似成功、重启后还是旧版本。
        # 所以把「退出旧进程 → 安装 → 启动新版」整条链交给一个脱离的 shell 执行，
        # 本进程只负责示意并立刻退出。安装需要 root，脚本里用 osascript 申请授权。
        installed = MACOS_APP_INSTALL_PATH
        target_app = installed if os.path.isdir(installed) else (
            _macos_app_bundle() or installed)
        self._set_update_status("正在退出并安装新版本（稍后会弹出授权框）…")
        InfoBar.success("更新中", "即将重启并安装新版本，请在系统弹窗中授权",
                        parent=self, position=InfoBarPosition.TOP)
        _schedule_macos_install_and_relaunch(download_path, target_app)
        self._quitting_for_update = True
        QTimer.singleShot(500, QApplication.instance().quit)

    def _load_saved_config(self):
        """Read saved settings without requesting access to credentials."""
        cfg = read_config(CONFIG_PATH)
        self.has_runtime = "workers" in cfg
        self.cfg_mode = "manual" if cfg.get("mode") == "manual" else "auto"
        self.cfg_manual_urls = cfg.get("manual_urls") or []
        try:
            self.cfg_workers = min(20, max(1, int(cfg.get("workers", 5))))
        except (TypeError, ValueError):
            self.cfg_workers = 5
        self.cfg_headless = bool(cfg.get("headless", True))
        self.cfg_browser = "chromium" if cfg.get("browser") == "chromium" else "chrome"
        self.cfg_chrome_path = cfg.get("chrome_path", "")
        self.cfg_auto_login = bool(cfg.get("auto_login", True))
        for key, goal in normalized_goals(cfg).items():
            setattr(self, f"cfg_{key}_goal", goal["value"])
            setattr(self, f"cfg_{key}_mode", goal["mode"])
            setattr(self, f"cfg_{key}_source", goal["source"])
        self.cfg_tags = cfg.get("selected_tags", [])
        self.cfg_theme_mode = normalize_theme_mode(cfg.get("theme_mode", "auto"))
        self.cfg_reduced_motion = bool(cfg.get("reduced_motion", False))
        self.cfg_exam_enabled = bool(cfg.get("exam_enabled", False))
        self.cfg_deepseek_api_key = deobfuscate_secret(cfg.get("deepseek_api_key", ""))
        self.cfg_deepseek_model = cfg.get("deepseek_model", "") or DEEPSEEK_DEFAULT_MODEL
        self.cfg_deepseek_thinking = bool(cfg.get("deepseek_thinking", False))
        self.cfg_exam_delay_min, self.cfg_exam_delay_max = _exam_delay_bounds(
            cfg.get("exam_delay_min"), cfg.get("exam_delay_max"))
        creds = read_config(USER_CREDENTIALS_PATH)
        username = creds.get("username", "")
        if username != getattr(self, "cfg_username", "") or not self.cfg_auto_login:
            self.cfg_password = ""
        self.cfg_username = username
        self.has_password = bool(creds.get("password") or creds.get("keychain"))

    def mousePressEvent(self, event):
        if sys.platform != "darwin":  # macOS原生窗口自带拖拽
            if event.button() == Qt.LeftButton:
                self._drag_pos = event.globalPos() - self.pos()
                event.accept()

    def mouseMoveEvent(self, event):
        if sys.platform != "darwin":
            if self._drag_pos and event.buttons() == Qt.LeftButton:
                self.move(event.globalPos() - self._drag_pos)
                event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_pos = None


# ─── Entry ─────────────────────────────────────────────────────────


def _get_resource_path(filename):
    """获取资源文件路径（兼容 PyInstaller 打包与手工拼装的 .app）。

    打包后 PyInstaller 把 --add-data 的内容解到 sys._MEIPASS；但 macOS 的
    .app 是我们手工拼的壳（不是 pyinstaller --windowed 产物），为了稳妥，
    再按 .app/Contents/Resources 兜底找一次 —— 否则会拿不到 icon.png，
    运行时图标就退化成系统默认。
    """
    candidates = []
    if getattr(sys, 'frozen', False):
        base = getattr(sys, "_MEIPASS", None)
        if base:
            candidates.append(os.path.join(base, filename))
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        if sys.platform == "darwin":
            bundle = os.path.dirname(os.path.dirname(exe_dir))    # <X>.app/Contents
            # onedir 打包：--add-data 的资源在 Contents/Frameworks 下
            candidates.append(os.path.join(bundle, "Frameworks", filename))
            # 手工放进 Resources 的副本（icns/png）
            candidates.append(os.path.join(bundle, "Resources", filename))
        # 可执行文件同目录兜底
        candidates.append(os.path.join(exe_dir, filename))
    else:
        candidates.append(os.path.join(
            os.path.dirname(os.path.abspath(__file__)), filename))
    for path in candidates:
        if os.path.exists(path):
            return path
    return candidates[0] if candidates else filename


def _set_windows_app_id():
    """在创建任何 Qt 窗口前声明稳定的任务栏身份，跨版本、安装目录保持一致。"""
    import ctypes
    from windows_taskbar import APP_ID
    try:
        set_id = ctypes.OleDLL("shell32").SetCurrentProcessExplicitAppUserModelID
        set_id.argtypes = [ctypes.c_wchar_p]
        set_id(APP_ID)
    except (AttributeError, OSError) as exc:
        debug(f"无法设置 Windows 任务栏标识: {exc}")


def _windows_taskbar_icon():
    # EXE 的资源图标与运行中的窗口图标分别加载。保留 ICO 的原始尺寸。
    icon = QIcon(_get_resource_path("icon.ico"))
    if not icon.pixmap(32, 32).isNull():
        return icon
    return QIcon(_get_resource_path("icon.png"))


def _check_windows_icons(window):
    import ctypes
    from ctypes import wintypes
    if getattr(sys, "frozen", False):
        import windows_taskbar
        windows_taskbar.verify(int(window.winId()), _get_resource_path("icon.ico"))
    send = ctypes.WinDLL("user32").SendMessageW
    send.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    send.restype = ctypes.c_ssize_t
    for kind in (0, 1):  # WM_GETICON: ICON_SMALL, ICON_BIG
        if not send(int(window.winId()), 0x007F, kind, 0):
            raise RuntimeError(f"Windows 主窗口缺少图标 (kind={kind})")


def main():
    # 打包为 windowed 模式（-w）时没有控制台，启动期致命错误必须弹窗可见
    try:
        _main()
    except Exception as e:
        if sys.argv[1:] == ["--check-ui"]:
            import traceback
            if sys.stderr is not None:
                traceback.print_exc()
            elif os.environ.get("RUNNER_TEMP"):
                with open(os.path.join(os.environ["RUNNER_TEMP"], "moisten-ui-error.txt"),
                          "w", encoding="utf-8") as report:
                    traceback.print_exc(file=report)
            sys.exit(1)
        import traceback
        try:
            from PySide6.QtWidgets import QApplication, QMessageBox
            app = QApplication.instance() or QApplication(sys.argv)
            QMessageBox.critical(None, "Moisten 启动失败",
                                 f"{e}\n\n{traceback.format_exc()}")
        except Exception:
            pass
        sys.exit(1)


def _main():
    import platform, multiprocessing
    multiprocessing.freeze_support()
    init_debug_log(CURRENT_VERSION)
    if sys.platform == "win32":
        _set_windows_app_id()
    # 抑制 Qt 字体警告
    os.environ.setdefault("QT_LOGGING_RULES", "qt.qpa.fonts=false")
    # macOS 高DPI支持
    if platform.system() == "Darwin":
        os.environ.pop("QT_FONT_DPI", None)

    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    # macOS：显式声明应用身份，否则 Dock 可能把 GUI 进程与启动它的进程
    # 当成两个程序，出现"两个图标（一大一小）"。
    app.setApplicationName("Moisten")
    app.setOrganizationName("Moisten")
    app.setApplicationDisplayName("Moisten")
    if platform.system() == "Darwin":
        try:
            app.setDesktopFileName("com.moisten.app")
        except Exception:
            pass

    # 平台适配字体
    from PySide6.QtGui import QFont
    if platform.system() == "Darwin":
        font_family = "PingFang SC"
    elif platform.system() == "Windows":
        font_family = "Microsoft YaHei"
    else:
        font_family = "Noto Sans CJK SC"
    font = QFont(font_family, 13)
    font.setStyleStrategy(QFont.PreferAntialias)
    app.setFont(font)

    # 全局字体和青黛主题；具体主题会在读取配置后再次应用。
    app.setStyleSheet(f"* {{ font-family: '{font_family}'; }}")

    # 样式：Windows 上沿用 "Windows" 风格保持既有观感；macOS 上必须保留
    # **原生**风格 —— 一旦 setStyle("Windows")，标题栏红绿灯会被 Qt 按
    # Windows 风格重绘，与 macOS 26/27 的 Liquid Glass 外观不一致。
    # macOS 下不调用 setStyle，红绿灯与标题栏交给系统原生绘制。
    if platform.system() == "Darwin":
        try:
            # Qt 6.5+：不锁定配色方案，让标题栏跟随系统浅色/深色/液态玻璃
            app.styleHints().setColorScheme(Qt.ColorScheme.Unknown)
        except Exception:
            pass
    else:
        app.setStyle("Windows")
    apply_theme(app, "auto")

    # 设置应用图标（全局生效）。
    # macOS 上**不要**用 PNG 覆盖：Dock 图标由 .app 的 Contents/Resources/icon.icns
    # 提供，程序再 setWindowIcon(png) 会让 Qt 用大尺寸 PNG 覆盖它，
    # 表现为 Dock 里出现"一大一小"两个图标（大的是 PNG，正常的是 icns）。
    if sys.platform == "win32":
        app.setWindowIcon(_windows_taskbar_icon())
    elif platform.system() != "Darwin":
        icon_path = _get_resource_path("icon.png")
        if os.path.exists(icon_path):
            app.setWindowIcon(QIcon(icon_path))

    if sys.argv[1:] == ["--check-ui"]:
        # Exercise the frozen Qt plugins and resources without loading saved accounts.
        from PySide6.QtTest import QTest
        from PySide6.QtCore import QObject

        class StartupWindows(QObject):
            def eventFilter(self, obj, event):
                # A widget shown before parenting can disappear before a screenshot.
                if event.type() == QEvent.Show and isinstance(obj, QWidget) and obj.isWindow():
                    if not isinstance(obj, MainWindow):
                        unexpected.append(type(obj).__name__)
                return False

        unexpected = []
        watcher = StartupWindows()
        app.installEventFilter(watcher)
        window = MainWindow()
        window.showNormal()
        window.resize(1280, 850)
        panel = window.screen_dashboard
        QTest.qWait(350)
        app.removeEventFilter(watcher)
        if app.platformName() == "windows":
            _check_windows_icons(window)
        if unexpected:
            raise RuntimeError(f"启动时意外显示独立窗口 {unexpected}")
        nav = window.navigationInterface.panel
        widths = []
        if window._stack.currentWidget() != window.screen_runtime:
            raise RuntimeError("初次设置未进入运行与浏览器")
        QTest.mouseClick(window.screen_runtime.primary, Qt.LeftButton)
        account = window.screen_account
        if window._stack.currentWidget() != account or account.primary.isEnabled():
            raise RuntimeError("账号引导未正确显示")
        account.input_user.setText("Moisten-UI-Test")
        QTest.mouseClick(account.login_mode.items["manual"], Qt.LeftButton)
        QTest.mouseClick(account.primary, Qt.LeftButton)
        learning = window.screen_learning
        if window._stack.currentWidget() != learning or window.pending_setup() != ["learning"]:
            raise RuntimeError("账号设置后未进入学习设置")
        QTest.mouseClick(learning.goals[0].source.items["required"], Qt.LeftButton)
        QTest.mouseClick(learning.secondary, Qt.LeftButton)
        if window._stack.currentWidget() != panel or window.pending_setup() or window.task_active():
            raise RuntimeError("仅保存后应进入概览并等待开始")
        for _ in range(2):
            widths.append(nav.items["dashboard"].widget.width())
            for route in ("learning", "runtime", "exam", "appearance", "account", "dashboard", "profile", "dashboard"):
                expected = "account" if route == "profile" else route
                item = nav.items[route].widget
                QTest.mouseClick(item.itemWidget, Qt.LeftButton)
                app.processEvents()
                if window._stack.currentWidget().objectName() != expected:
                    raise RuntimeError("导航切换失败 " + route)
            QTest.mouseClick(nav.menuButton, Qt.LeftButton)
            QTest.qWait(400)
        if min(widths) > 48 or max(widths) < 100:
            raise RuntimeError("侧栏未切换宽度")
        for phase in ("login", "syncing", "central", "study"):
            panel._on_stage(phase)
            panel.current_card.set_phase(panel.current_card.time + 0.35)
            if panel.grab().isNull():
                raise RuntimeError("粒子阶段渲染失败 " + phase)
        panel._on_log("Moisten", "green")
        panel._toggle_log()
        app.processEvents()
        if panel.grab().isNull() or "Moisten" not in panel.log_card.view.toPlainText():
            raise RuntimeError("工作台渲染自检失败")
        window.hide()
        return
    window = MainWindow()  # 主窗口在显示启动画面时已打开。
    sys.exit(app.exec())


if __name__ == "__main__":
    if sys.argv[1:] == ["--check-deepseek-tls"]:
        from main import check_deepseek_tls
        sys.exit(check_deepseek_tls())
    main()
