"""Run Qt in its own process so the GUI test never changes other tests' themes."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DesktopReleaseTests(unittest.TestCase):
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
            for suffix in ("Windows.exe", "native-macOS.dmg", "native-macOS.zip",
                           "macOS.pkg", "macOS.dmg", "macOS.zip"):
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
    from gui import DashboardScreen, QApplication, apply_theme
    app = QApplication([])
    for theme in ("dark", "light"):
        apply_theme(app, theme)
        panel = DashboardScreen()
        panel.cfg_reduced_motion = True
        panel.resize(900, 700)
        panel.show()
        panel._init_table(2)
        for wid, pct in ((0, 20), (1, 81)):
            panel._on_progress(dict(wid=wid, course=str(wid), progress=f"{pct}%", status="学习中"))
        panel._focus_worker(1, 1)
        assert panel.current_progress.value() == 81
        panel._on_progress(dict(wid=0, course="0", progress="30%", status="学习中"))
        assert panel.current_progress.value() == 81
        panel._on_progress(dict(wid=-1, progress="10%"))
        assert panel.current_progress.value() == 81
        assert not panel._wave_timer.isActive()
        width = panel.table.width()
        for i in range(510):
            panel._on_log(str(i), "blue")
        panel._on_log("<alert> & detail", "bold red")
        app.processEvents()
        dock = panel.log_card
        assert dock.isVisible() and len(dock.entries) == 500
        assert panel.table.width() == width and panel.table.height() > 40
        dock.filter.setCurrentIndex(4)
        assert "<alert> & detail" in dock.view.toPlainText()
        dock.search.setText("missing")
        assert dock.view.toPlainText() == ""
        assert not panel.grab().isNull()
        panel.hide()
