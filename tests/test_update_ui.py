"""Run Qt in a subprocess to exercise the real startup and update UI."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class UpdateUITests(unittest.TestCase):
    def test_window_ownership_and_update_feedback(self):
        subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), "--check-ui"],
                       cwd=ROOT, timeout=45, check=True,
                       env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})


if __name__ == "__main__":
    data = tempfile.TemporaryDirectory()
    os.environ["MOISTEN_DATA_DIR"] = data.name
    import threading
    from unittest.mock import patch
    from PySide6.QtCore import QEvent, QObject, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QWidget
    sys.path.insert(0, str(ROOT))
    import gui

    class StartupProbe(QObject):
        def eventFilter(self, obj, event):
            if event.type() == QEvent.Show and isinstance(obj, QWidget) and obj.isWindow():
                shown.append(type(obj).__name__)
            return False

    def wait_for_result():
        for _ in range(150):
            QTest.qWait(20)
            if not win._checking_update:
                return
        raise AssertionError("Check never finished")

    app = gui.QApplication([])
    gui.apply_theme(app, "light")
    gui.merge_config(gui.CONFIG_PATH, dict(workers=3, auto_login=False, online_goal=25, browser="chrome"))
    gui.merge_config(gui.USER_CREDENTIALS_PATH, dict(username="demo"))
    shown = []
    probe = StartupProbe()
    app.installEventFilter(probe)
    win = gui.MainWindow()
    QTest.qWait(300)
    app.removeEventFilter(probe)
    assert shown == ["MainWindow"], shown
    assert win._stack.currentWidget() == win.screen_dashboard
    item = win.navigationInterface.panel.items["appearance"].widget.itemWidget
    QTest.mouseClick(item, Qt.LeftButton)
    QTest.qWait(300)
    page = win.screen_appearance
    assert page.isVisible() and not win.screen_dashboard.isVisible()

    def click_check():
        QTest.mouseClick(page.check_button, Qt.LeftButton)
        assert page.check_status.isVisible() and not page.check_button.isEnabled()
        assert not win._startup_check.isActive()

    win._startup_check.start(2000)
    with patch.object(gui, "check_for_update", return_value=(gui.CURRENT_VERSION, False, "", {})):
        click_check()
        wait_for_result()
        assert "已是最新版本" in page.check_status.text()
        assert page.check_button.isEnabled() and page.isVisible()
        assert any(bar.isVisible() for bar in win.findChildren(gui.InfoBar))

    with patch.object(gui, "check_for_update", side_effect=OSError("network unreachable")):
        click_check()
        wait_for_result()
        assert "network unreachable" in page.check_status.text()
        assert page.check_button.isEnabled() and page.isVisible()

    # Join a pending startup request. Observe and accept the real modal, mocking only installation.
    gate = threading.Event()
    links = {"Windows-zip": "fixture"}

    def offer():
        gate.wait(4)
        return "9.9.9", True, "测试说明", links

    with patch.object(gui, "check_for_update", side_effect=offer) as request, patch.object(win, "_do_update") as install:
        win._check_update()
        click_check()
        gate.set()
        wait_for_result()
        request.assert_called_once()
        dlg = app.activeModalWidget()
        assert isinstance(dlg, gui.UpdatePrompt) and dlg.isVisible()
        assert dlg.parentWidget() == win and page.isVisible() and not win.screen_dashboard.isVisible()
        install.assert_not_called()
        QTest.mouseClick(dlg.yesButton, Qt.LeftButton)
        install.assert_called_once_with(links)
        assert "9.9.9" in page.check_status.text() and page.check_button.isEnabled()
    # If a check finishes after navigation, the prompt still belongs to the shell.
    with patch.object(gui, "check_for_update", return_value=("9.9.9", True, "", links)), patch.object(win, "_do_update") as install:
        click_check()
        win._on_navigation("exam")
        wait_for_result()
        dlg = app.activeModalWidget()
        assert isinstance(dlg, gui.UpdatePrompt) and win.screen_exam.isVisible()
        QTest.mouseClick(dlg.cancelButton, Qt.LeftButton)
        assert app.activeModalWidget() is None and win.screen_exam.isVisible()
        install.assert_not_called()
    win.hide()
