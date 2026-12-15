"""窗口尺寸决策（低分辨率屏幕不裁掉底部按钮）。

背景：Windows 上有些屏幕分辨率/缩放不够，默认 1440×900 直接开出来会把底部
操作按钮顶出屏幕（标题栏在屏内、窗口底边被裁），最大化才看得见。
修复：按当前屏幕可用区域决定窗口该多大、是否启动即最大化（_resolve_* 纯函数）。
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import gui  # noqa: E402
from gui import _resolve_start_window_geometry  # noqa: E402


class WindowSizingTests(unittest.TestCase):
    def test_fullhd_stays_windowed(self):
        """1920×1080：正常窗口模式，不最大化。"""
        start_max, w, h, minw, minh = _resolve_start_window_geometry(1920, 1040)
        self.assertFalse(start_max)
        self.assertEqual((w, h), (1440, 900))

    def test_high_dpi_scale_push_fullhd_into_shortus_area(self):
        """任务栏吃掉后只剩 ~728 的可用高度：应缩小到屏幕内，不裁按钮。"""
        start_max, w, h, minw, minh = _resolve_start_window_geometry(1366, 728)
        self.assertFalse(start_max)
        self.assertLessEqual(h, 728, "窗口高度不能超过可用高度")
        self.assertEqual(minh, 648)

    def test_very_short_screen_maximizes(self):
        """可用高度低于内容所需（<680）：缩了也挤不下，直接最大化。"""
        start_max, w, h, _, _ = _resolve_start_window_geometry(1024, 600)
        self.assertTrue(start_max)

    def test_zero_geometry_falls_back(self):
        start_max, w, h, minw, minh = _resolve_start_window_geometry(0, 0)
        self.assertFalse(start_max)
        self.assertEqual((w, h), (1440, 900))
        self.assertEqual((minw, minh), (1120, 720))

    def test_narrow_screen_clamps_width(self):
        start_max, w, h, minw, minh = _resolve_start_window_geometry(1280, 900)
        self.assertFalse(start_max)
        self.assertEqual(w, 1280, "宽度超屏时减到屏宽")
        # 最小宽度不会超过原定的 1120（保留紧凑屏的最小可用）
        self.assertEqual(minw, 1120)
        self.assertEqual(minw, min(1120, 1280 - 80))

    def test_window_uses_helper_at_init(self):
        """MainWindow.__init__ 必须走同一决策函数。"""
        import inspect
        src = inspect.getsource(gui.MainWindow.__init__)
        self.assertIn("_resolve_start_window_geometry", src)
        self.assertIn("_start_maximized", src)

    def test_show_event_applies_maximize(self):
        """showEvent 里才落地最大化，避免被 show() 重置。"""
        import inspect
        src = inspect.getsource(gui.MainWindow.showEvent)
        self.assertIn("_start_maximized", src)
        self.assertIn("showMaximized", src)

    def test_no_stale_large_default_after_fix(self):
        """不再硬编码 resize(1440,900) 或 setMinimumSize(1120,720)。"""
        import inspect
        src = inspect.getsource(gui.MainWindow.__init__)
        self.assertNotIn("self.resize(1440, 900)", src)
        self.assertNotIn("self.setMinimumSize(1120, 720)", src)


if __name__ == "__main__":
    unittest.main()


class RestartPollHardTimeoutTests(unittest.TestCase):
    """学习重启等待旧 worker 退出的硬超时兜底。

    浏览器卡死时 worker.isRunning() 可能永远为 True，原实现会无限轮询，
    界面永久停在"正在应用设置"，用户再也无法重新开始学习。
    """

    @classmethod
    def setUpClass(cls):
        try:
            import gui
            cls.gui = gui
        except Exception:  # pragma: no cover
            raise unittest.SkipTest("GUI 不可导入")

    def test_force_timeout_constant_is_finite(self):
        self.assertGreater(self.gui.RESTART_FORCE_TIMEOUT, 15,
                           "硬超时必须晚于 15 秒的安抚提示")
        self.assertLessEqual(self.gui.RESTART_FORCE_TIMEOUT, 300,
                             "硬超时不宜过长，否则用户等太久")

    def test_poll_stops_polling_after_force_timeout(self):
        """超时后必须停表、清状态，不能继续每 100ms 轮询。"""
        import inspect
        src = inspect.getsource(self.gui.DashboardScreen._poll_learning_restart)
        self.assertIn("RESTART_FORCE_TIMEOUT", src)
        self.assertIn("timer.stop()", src)
        self.assertIn("self._restart_pending = False", src)

    def test_force_flag_reset_on_new_restart(self):
        """每次新的重启开始时重置标志，否则第二次重启会被误判为已超时。"""
        import inspect
        src = inspect.getsource(self.gui.DashboardScreen.start_learning)
        self.assertIn("_restart_force_done = False", src)


class MacOSIconConflictTests(unittest.TestCase):
    """macOS Dock "一大一小"两个图标：运行时 PNG 覆盖了 bundle 的 icns。"""

    @classmethod
    def setUpClass(cls):
        try:
            import gui
            cls.gui = gui
        except Exception:  # pragma: no cover
            raise unittest.SkipTest("GUI 不可导入")

    def test_no_window_icon_on_darwin(self):
        """macOS 不得 setWindowIcon(png)，否则 Dock 出现第二个尺寸的图标。"""
        import inspect
        src = inspect.getsource(self.gui.MainWindow.__init__)
        # 找到图标相关段落
        idx = src.find("setWindowIcon")
        self.assertGreater(idx, -1)
        # 必须处于"非 Darwin"分支
        self.assertIn("platform.system() != \"Darwin\"", src)

    def test_no_app_icon_on_darwin(self):
        import inspect
        src = inspect.getsource(self.gui._main)
        idx = src.find("app.setWindowIcon")
        self.assertGreater(idx, -1)
        self.assertIn('platform.system() != "Darwin"', src)

    def test_splash_icon_still_has_image(self):
        """仍要用 png 构造 app_icon 供启动画面显示，不能变成空图标。"""
        import inspect
        src = inspect.getsource(self.gui.MainWindow.__init__)
        self.assertIn('app_icon = QIcon(icon_path)', src)

    def test_icon_content_is_inset_to_macos_spec(self):
        """图标内容应内缩到 ~80.5%（824/1024），否则 Dock 里比别人大一圈。

        PIL 是可选依赖（CI/打包环境未必装），缺失时跳过而非让构建失败。
        """
        import os
        try:
            from PIL import Image
        except ImportError:  # pragma: no cover
            self.skipTest("未安装 Pillow，跳过图标尺寸校验")
        path = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "icon.png")
        if not os.path.exists(path):
            self.skipTest("icon.png 不存在")
        im = Image.open(path)
        b = im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
        ratio_w = (b[2] - b[0]) / im.size[0]
        ratio_h = (b[3] - b[1]) / im.size[1]
        self.assertLessEqual(ratio_w, 0.86,
                             f"内容宽度占比 {ratio_w:.1%} 过大，Dock 里会显得偏大")
        self.assertGreaterEqual(ratio_w, 0.75,
                                f"内容宽度占比 {ratio_w:.1%} 过小，图标会显得太小")
        self.assertLessEqual(ratio_h, 0.86)
        self.assertGreaterEqual(ratio_h, 0.75)


class OnedirPackagingTests(unittest.TestCase):
    def test_taskbar_icon_has_small_and_large_images_and_png_fallback(self):
        from unittest.mock import patch
        app = gui.QApplication.instance() or gui.QApplication([])
        icon = gui._windows_taskbar_icon()
        sizes = {size.width() for size in icon.availableSizes()}
        self.assertTrue({16, 32, 48, 256}.issubset(sizes), sizes)
        for size in sizes:
            self.assertFalse(icon.pixmap(size, size).isNull())
        png = gui._get_resource_path("icon.png")
        with patch.object(gui, "_get_resource_path", side_effect=["missing.ico", png]):
            self.assertFalse(gui._windows_taskbar_icon().pixmap(32, 32).isNull())

    def test_windows_directory_has_runtime_and_both_icons(self):
        from pathlib import Path
        text = (Path(__file__).resolve().parents[1] / ".github/workflows/build.yml").read_text(encoding="utf-8")
        self.assertIn("pyinstaller -D -w --icon=icon.ico", text)
        self.assertIn('--add-data="icon.ico;."', text)
        self.assertIn('icon-dark.png;.', text)
        self.assertIn('icon.png;.', text)
        self.assertIn('Windows.zip', text)
        self.assertNotIn('pyinstaller -F', text)

    def test_only_swiftui_mac_with_directory_engine(self):
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        self.assertIn('--onedir', (root / "native/Engine/build_engine.sh").read_text(encoding="utf-8"))
        workflow = (root / ".github/workflows/build-native.yml").read_text(encoding="utf-8")
        self.assertIn('ditto native/Engine/dist/MoistenEngine', workflow)
        self.assertNotIn('gui.py', workflow)
