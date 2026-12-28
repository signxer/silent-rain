"""Exercise the real Qt settings pages without touching saved logins."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SetupTests(unittest.TestCase):
    def test_setup_and_shortcuts(self):
        with tempfile.TemporaryDirectory() as data:
            subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), "--check-ui"],
                           cwd=ROOT, timeout=50, check=True,
                           env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "MOISTEN_DATA_DIR": data})


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    from unittest.mock import patch
    from PySide6.QtTest import QTest
    from PySide6.QtCore import Qt
    import gui

    app = gui.QApplication([])
    gui.apply_theme(app, "light")
    gui.merge_config(gui.CONFIG_PATH, {"workers": 6, "auto_login": False, "central_source": "required",
                                      "reduced_motion": True, "unrelated": "preserve"})
    win = gui.MainWindow()
    win.showNormal()
    win.activateWindow()
    QTest.qWait(120)
    current = win._stack.currentWidget
    assert current() == win.screen_account
    assert win.pending_setup() == ["account"]
    win.screen_account.input_user.setText("demo")
    win.screen_account.primary.click()
    assert current() == win.screen_dashboard
    assert not win.task_active()

    win._on_navigation("exam")
    win.screen_exam.input_model.setText("test-model")
    win.screen_exam.primary.click()
    win._on_navigation("runtime")
    win.screen_runtime.spin_workers.setValue(8)
    win.screen_runtime.primary.click()
    assert current() == win.screen_runtime
    assert not win.screen_runtime.ribbon.timer.isActive()
    assert not getattr(win, "_page_transition", None)
    assert not win.task_active()
    win._on_navigation("learning")
    page = win.screen_learning
    page.goals[0].source.setCurrentItem("custom")
    assert not page.primary.isEnabled()
    page.goals[0].amount.setValue(12.25)
    page.stop_mode.setCurrentItem("internal")
    QTest.mouseClick(page.mode.items["manual"], Qt.LeftButton)
    short = "https://s.u.ccb.com/Ab123"
    full = "https://u.ccb.com/course/#/detail/abc"
    win.cfg_reduced_motion = False
    with patch("learning_workflow._resolve_short_link", return_value=full):
        page.urls.setPlainText("说明😀\n" + short)
        assert not page.primary.isEnabled() and not page.secondary.isEnabled()
        assert not page.link_bar.isHidden() and page.resolving_links
        with patch.object(win.screen_dashboard, "start_learning") as start:
            win._start_shortcut()
            page.save()
            start.assert_not_called()
            assert current() == page
        for _ in range(60):
            QTest.qWait(25)
            if full in page.urls.toPlainText():
                break
        assert page.urls.toPlainText() == "说明😀\n" + full
        assert "课程页 1" in page.summary.text()
        assert page.link_bar.isHidden() and not page.resolving_links
        assert page.primary.isEnabled() and page.secondary.isEnabled()
        win.cfg_reduced_motion = True
        page._apply_links(short, full)
        assert page.urls.toPlainText() == "说明😀\n" + full
    page.urls.setPlainText("example\nhttps://u.ccb.com/course/123")
    page.secondary.click()
    assert not win.task_active()
    config = gui.read_config(gui.CONFIG_PATH)
    assert config["manual_urls"] == ["https://u.ccb.com/course/123"]
    assert config["central_goal"] == 12.25 and config["goal_stop_mode"] == "internal"
    assert config["deepseek_model"] == "test-model" and config["workers"] == 8
    assert config["unrelated"] == "preserve"
    win.hide()

    win = gui.MainWindow()
    win.showNormal()
    win.activateWindow()
    QTest.qWait(180)
    current = win._stack.currentWidget
    assert current() == win.screen_dashboard and not win.task_active()
    win._on_navigation("learning")
    page = win.screen_learning
    assert not page.guide.isVisible() and page.manual.isVisible()
    assert page.goals[0].amount.value() == 12.25
    QTest.mouseClick(page.mode.items["auto"], Qt.LeftButton)
    with patch.object(win.screen_dashboard, "start_learning") as launch:
        page.primary.click()
        launch.assert_called_once_with(refresh=False)
        assert current() == win.screen_dashboard and win.cfg_mode == "auto"
        launch.reset_mock()
        QTest.keyClick(win, Qt.Key_R, Qt.ControlModifier)
        launch.assert_called_once_with(refresh=True)
        launch.reset_mock()
        QTest.keyClick(win, Qt.Key_Return, Qt.ControlModifier)
        launch.assert_called_once_with(refresh=False)
    win._on_navigation("exam")
    for shown in (True, False):
        QTest.keyClick(win, Qt.Key_L, Qt.ControlModifier | Qt.AltModifier)
        assert current() == win.screen_dashboard and win.screen_dashboard.log_card.isVisible() == shown
    win.hide()
