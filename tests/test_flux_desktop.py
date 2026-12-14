"""Run Qt in its own process so the GUI test never changes other tests' themes."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DesktopReleaseTests(unittest.TestCase):
    def test_real_sidebar_clicks_and_page_stack(self):
        # A non-Chinese Windows console must not interrupt the first-run account step.
        subprocess.run([sys.executable, "-B", "gui.py", "--check-ui"], cwd=ROOT,
                       env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "PYTHONIOENCODING": "cp1252"},
                       timeout=60, check=True)

    def test_dashboard_offscreen(self):
        subprocess.run([sys.executable, str(Path(__file__).resolve())], cwd=ROOT,
                       env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
                       timeout=60, check=True)

    def test_incomplete_release_is_rejected(self):
        import runpy
        manifest = runpy.run_path(str(ROOT / "packaging/release_manifest.py"))["manifest"]
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work) / "packages"
            folder.mkdir()
            for suffix in ("Windows.zip", "native-macOS.dmg", "native-macOS.zip"):
                path = folder / ("Moisten-2.5.0-" + suffix)
                path.write_bytes(b"example")
            path.write_bytes(b"")
            with self.assertRaisesRegex(ValueError, "Empty asset"):
                manifest(Path(work), "2.5.0", "notes")
            path.unlink()
            with self.assertRaises(ValueError):
                manifest(Path(work), "2.5.0", "notes")


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    from unittest.mock import patch
    from types import SimpleNamespace
    from flux_qt import _pattern
    from gui import DashboardScreen, QApplication, apply_theme
    app = QApplication([])
    for theme in ("dark", "light"):
        apply_theme(app, theme)
        panel = DashboardScreen()
        panel.cfg_reduced_motion = True
        panel.resize(900, 700)
        panel.show()
        panel._init_table(2)
        panel.cfg_central_goal = 24
        panel.cfg_online_goal = 28
        panel._on_hours(dict(central=22.5, online=16))
        assert panel.central_ring.value == 93 and panel.online_ring.value == 57
        assert "1.5" in panel.metric_notes[0].text()
        panel._on_hours(dict(central=24, online=21))
        assert panel.central_ring.value == 100 and panel.online_ring.value == 75
        for wid, pct in ((0, 20), (1, 81)):
            panel._on_progress(dict(wid=wid, course=str(wid), progress=f"{pct}%", status="学习中"))
        panel._focus_worker(1, 1)
        assert panel.current_progress.value() == 81
        panel._on_progress(dict(wid=0, course="0", progress="30%", status="学习中"))
        assert panel.current_progress.value() == 81
        panel._on_progress(dict(wid=-1, progress="10%"))
        assert panel.current_progress.value() == 81
        assert not panel._wave_timer.isActive()
        account = SimpleNamespace(cfg_auto_login=True, cfg_password="", cfg_username="demo")
        with patch("gui.AutoLearner.load_user_credentials") as read_password:
            for action, expected in [(0, None), (2, False)]:
                with patch("gui.QDialog.exec", return_value=action):
                    assert panel._choose_login(account) is expected
            read_password.assert_not_called()
            read_password.return_value = {"username": "demo", "password": "fixture"}
            with patch("gui.QDialog.exec", return_value=1):
                assert panel._choose_login(account)
                assert panel._choose_login(account)
            read_password.assert_called_once()
        for phase, symbol in (("login", "key"), ("syncing", "sync"), ("online", "scan")):
            panel._on_stage(phase)
            assert panel.current_card.symbol == symbol
            assert panel.current_card._source is None
            assert not panel.grab().isNull()
        panel._on_progress(dict(wid=0, course="-", status="等待"))
        assert panel.current_card.symbol == "scan"
        panel._on_progress(dict(wid=0, course="test", progress="42%", status="学习中"))
        assert panel.current_card.symbol == "book"
        for state, symbol in (("stopped", "pause"), ("failed", "warning"), ("refreshed", "check")):
            panel._on_done(0, 0, state)
            assert panel.current_card.symbol == symbol
            assert panel.btn_sync.isEnabled()
        for symbol in ("scan", "key", "sync", "pause", "check", "warning"):
            assert any(0 < point[4] < 1 for point in _pattern(symbol))
        card = panel.current_card
        card.set_symbol("key")
        card.set_phase(0.42)
        halfway = list(card._points())
        card.set_symbol("scan")
        assert list(card._points()) == halfway
        card.set_phase(1.5)
        assert len(list(card._points())) == len(_pattern("scan"))
        width = panel.table.width()
        for i in range(510):
            panel._on_log(str(i), "blue")
        panel._on_log("<alert> & detail", "bold red")
        app.processEvents()
        dock = panel.log_card
        assert dock.isVisible() and len(dock.entries) == 500
        assert panel.table.width() == width and panel.table.height() > 40
        dock.expand.click()
        app.processEvents()
        assert dock.expanded and not panel.table.isVisible()
        panel._toggle_log()
        app.processEvents()
        assert not dock.expanded and panel.table.isVisible()
        panel._toggle_log()
        dock.filter.setCurrentIndex(4)
        assert "<alert> & detail" in dock.view.toPlainText()
        dock.search.setText("missing")
        assert dock.view.toPlainText() == ""
        assert not panel.grab().isNull()
        panel.hide()
