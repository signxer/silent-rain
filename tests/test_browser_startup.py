"""浏览器启动阶段的超时保护测试。

背景：更新重启后，第一个新版本实例卡在「使用系统 Chrome」不再往下走，
界面既没有报错也没有进展——因为没有超时，任何一步（启动浏览器 / 建上下文 /
开标签页）挂住都会无声无息地停在那里。

这里锁住三件事：
  1. 每一步都有单项超时，超时会给出明确文案并抛错（而不是永久挂起）；
  2. 正常返回时原样透传结果；
  3. 超时常量是正的、可配置。
"""
import asyncio
import os
import sys
import unittest
from unittest.mock import AsyncMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import main  # noqa: E402
from main import AutoLearner, BROWSER_STEP_TIMEOUT_SECONDS  # noqa: E402


class BrowserStepTimeoutTests(unittest.TestCase):
    def setUp(self):
        patcher = patch("main.debug")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.learner = AutoLearner.__new__(AutoLearner)

    def _logs(self):
        self.messages = []
        return lambda msg, style="": self.messages.append(str(msg))

    def test_timeout_reports_and_raises(self):
        log = self._logs()

        async def hanging():
            await asyncio.sleep(30)

        with self.assertRaises(RuntimeError) as ctx:
            asyncio.run(self.learner._browser_step(hanging(), "启动浏览器", log, seconds=0.05))
        self.assertIn("超时", str(ctx.exception))
        self.assertTrue(any("启动浏览器超时" in m for m in self.messages), self.messages)

    def test_result_is_passed_through(self):
        async def quick():
            return {"ok": True}

        self.assertEqual(
            asyncio.run(self.learner._browser_step(quick(), "创建浏览器上下文", self._logs())),
            {"ok": True})

    def test_exception_from_step_is_not_swallowed(self):
        async def boom():
            raise ValueError("chrome not found")

        with self.assertRaises(ValueError):
            asyncio.run(self.learner._browser_step(boom(), "启动浏览器", self._logs()))

    def test_default_budget_is_positive(self):
        self.assertGreater(BROWSER_STEP_TIMEOUT_SECONDS, 0)

    def test_init_uses_timeouts_for_every_step(self):
        """init() 的三步都要走 _browser_step，否则某一环又会无声挂起。"""
        import inspect
        source = inspect.getsource(AutoLearner.init)
        self.assertGreaterEqual(source.count("_browser_step("), 4,
                                "启动浏览器/内置 Chromium/建上下文/开标签页都要加超时")
        self.assertIn("new_context", source)
        self.assertIn("new_page", source)


class BrowserLaunchTests(unittest.IsolatedAsyncioTestCase):
    async def launch(self, platform, *, path="", headless=True, browser="chrome", fail=False):
        driver = AsyncMock()
        launch = driver.chromium.launch
        if fail:
            launch.side_effect = [RuntimeError("Chrome unavailable"), AsyncMock()]
        learner = AutoLearner(browser=browser, headless=headless)
        with patch("main.async_playwright") as factory, patch("main._kill_playwright_chrome"), \
                patch("main.STORAGE_STATE_PATH", ""), patch("main.sys.platform", platform):
            factory.return_value.start = AsyncMock(return_value=driver)
            await learner.init(log_callback=lambda *_: None, chrome_path=path)
        return [call.kwargs for call in launch.await_args_list]

    async def test_mac_chrome_avoids_app_bundle_link(self):
        for headless in (True, False):
            opts, = await self.launch("darwin", headless=headless)
            self.assertEqual(opts["channel"], "chrome")
            self.assertEqual(opts["headless"], headless)
            self.assertIn("--autoplay-policy=no-user-gesture-required", opts["args"])
            flag, = [a for a in opts["args"] if a.startswith("--disable-features=")]
            self.assertIn("MacAppCodeSignClone", flag.split(","))
            self.assertIn("MediaRouter", flag.split(","))
            self.assertIn("HardwareMediaKeyHandling", flag.split(","))
            self.assertEqual(opts["ignore_default_args"], [
                flag.removesuffix(",HardwareMediaKeyHandling,MacAppCodeSignClone")])

    async def test_custom_chrome_and_clean_fallback(self):
        chrome, fallback = await self.launch("darwin", path=__file__, fail=True)
        self.assertEqual(chrome["executable_path"], __file__)
        self.assertIn("MacAppCodeSignClone", " ".join(chrome["args"]))
        probe, builtin = await self.launch("darwin", browser="chromium")
        self.assertEqual(probe, {"headless": True})
        self.assertEqual(fallback, builtin)
        self.assertIn("HardwareMediaKeyHandling", " ".join(chrome["args"]))
        self.assertTrue(builtin["headless"])
        self.assertIn("--autoplay-policy=no-user-gesture-required", builtin["args"])
        flag, = [arg for arg in builtin["args"] if arg.startswith("--disable-features=")]
        self.assertIn("HardwareMediaKeyHandling", flag.split(","))
        self.assertNotIn("MacAppCodeSignClone", flag)
        self.assertEqual(builtin["ignore_default_args"], [flag.removesuffix(",HardwareMediaKeyHandling")])

    async def test_non_mac_chrome_keeps_default_features(self):
        for platform in ("win32", "linux"):
            opts, = await self.launch(platform, path=__file__)
            self.assertNotIn("ignore_default_args", opts)
            self.assertEqual(opts["args"], ["--autoplay-policy=no-user-gesture-required"])


class DebugLogLocationTests(unittest.TestCase):
    """打包版日志要写到固定用户目录：CWD 变化后相对路径会静默写不进去。"""

    def test_init_records_absolute_log_path(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "d.log")
            with patch("main.DEBUG_LOG", path):
                main.init_debug_log("2.4.4")
            with open(path, encoding="utf-8") as fh:
                content = fh.read()
        self.assertIn(os.path.abspath(path), content)
        self.assertIn("Moisten Debug Run v2.4.4", content)


if __name__ == "__main__":
    unittest.main()
