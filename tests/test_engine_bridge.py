"""引擎 RPC 桥的协议测试。

原生 UI 依赖这套 JSON-RPC 协议，一旦格式漂移，Swift 端会静默失败，
所以这里把协议契约锁死：每行一个 JSON、响应必须带匹配的 id、
事件必须无 id、未知方法返回 -32601。
"""
import io
import json
import os
import sys
import unittest
from unittest.mock import patch

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)
sys.path.insert(0, os.path.join(_ROOT, "native", "Bridge"))

import engine_bridge  # noqa: E402


class EngineBridgeProtocolTests(unittest.TestCase):
    def _bridge(self):
        out = io.StringIO()
        return engine_bridge.EngineBridge(stdin=io.StringIO(), stdout=out), out

    def _lines(self, out):
        return [json.loads(l) for l in out.getvalue().splitlines() if l.strip()]

    def test_version_roundtrip(self):
        bridge, out = self._bridge()
        ok = bridge.handle_line('{"jsonrpc":"2.0","id":1,"method":"engine.version"}')
        self.assertTrue(ok)
        msgs = self._lines(out)
        resp = [m for m in msgs if m.get("id") == 1]
        self.assertEqual(len(resp), 1)
        self.assertIn("version", resp[0]["result"])

    def test_ping(self):
        bridge, out = self._bridge()
        bridge.handle_line('{"jsonrpc":"2.0","id":7,"method":"engine.ping"}')
        resp = [m for m in self._lines(out) if m.get("id") == 7][0]
        self.assertTrue(resp["result"]["pong"])

    def test_capabilities_lists_features(self):
        bridge, out = self._bridge()
        bridge.handle_line('{"jsonrpc":"2.0","id":2,"method":"engine.capabilities"}')
        resp = [m for m in self._lines(out) if m.get("id") == 2][0]
        self.assertIsInstance(resp["result"]["features"], list)
        self.assertTrue(resp["result"]["features"])

    def test_unknown_method_returns_32601(self):
        bridge, out = self._bridge()
        bridge.handle_line('{"jsonrpc":"2.0","id":3,"method":"nope.nothing"}')
        resp = [m for m in self._lines(out) if m.get("id") == 3][0]
        self.assertEqual(resp["error"]["code"], -32601)

    def test_malformed_json_returns_error_not_crash(self):
        bridge, out = self._bridge()
        ok = bridge.handle_line("{not json")
        self.assertTrue(ok, "坏包不应终止服务")
        resp = self._lines(out)
        self.assertEqual(resp[0]["error"]["code"], -32700)

    def test_blank_line_is_ignored(self):
        bridge, out = self._bridge()
        self.assertTrue(bridge.handle_line("   "))
        self.assertEqual(self._lines(out), [])

    def test_shutdown_stops_loop(self):
        bridge, out = self._bridge()
        ok = bridge.handle_line('{"jsonrpc":"2.0","id":9,"method":"engine.shutdown"}')
        self.assertFalse(ok)
        resp = [m for m in self._lines(out) if m.get("id") == 9][0]
        self.assertTrue(resp["result"]["ok"])

    def test_events_have_no_id(self):
        bridge, out = self._bridge()
        bridge.log("hello", "info")
        msg = self._lines(out)[0]
        self.assertNotIn("id", msg)
        self.assertEqual(msg["method"], "engine.log")
        self.assertEqual(msg["params"]["text"], "hello")

    def test_every_output_line_is_valid_json(self):
        """stdout 必须一行一个合法 JSON —— Swift 端按行解析依赖这点。"""
        bridge, out = self._bridge()
        for line in [
            '{"jsonrpc":"2.0","id":1,"method":"engine.version"}',
            '{"jsonrpc":"2.0","id":2,"method":"engine.capabilities"}',
            '{"jsonrpc":"2.0","id":3,"method":"engine.ping"}',
            '{"jsonrpc":"2.0","id":4,"method":"bogus"}',
        ]:
            bridge.handle_line(line)
        for raw in out.getvalue().splitlines():
            if raw.strip():
                json.loads(raw)  # 解析失败即测试失败

    def test_study_hours_parse_text_accepts_dom_and_text(self):
        bridge, out = self._bridge()
        params = json.dumps({
            "text": "集中培训 10 学时 网络自学 20 学时",
            "dom": None,
        }, ensure_ascii=False)
        bridge.handle_line(json.dumps({
            "jsonrpc": "2.0", "id": 5,
            "method": "study_hours.parse_text",
            "params": json.loads(params),
        }, ensure_ascii=False))
        resp = [m for m in self._lines(out) if m.get("id") == 5][0]
        self.assertIn("result", resp)
        self.assertIn("central", resp["result"])
        self.assertIn("online", resp["result"])


class NativeScaffoldTests(unittest.TestCase):
    """确认原生骨架的关键文件齐全（防止误删导致构建失败）。"""

    def test_swift_sources_exist(self):
        base = os.path.join(_ROOT, "native")
        for rel in ("Package.swift", "App/MoistenNativeApp.swift",
                    "App/EngineClient.swift", "Bridge/engine_bridge.py",
                    "README.md"):
            self.assertTrue(os.path.exists(os.path.join(base, rel)), rel)

    def test_package_requires_macos_26(self):
        path = os.path.join(_ROOT, "native", "Package.swift")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.assertIn('macOS("26.0")', text,
                      "原生 UI 目标平台应为 macOS 26+（Liquid Glass）")

    def test_engine_client_uses_subprocess(self):
        path = os.path.join(_ROOT, "native", "App", "EngineClient.swift")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("Process()", text)
        self.assertIn("readabilityHandler", text)
        self.assertIn("PYTHONUNBUFFERED", text,
                      "必须关闭 Python 输出缓冲，否则事件会延迟")


if __name__ == "__main__":
    unittest.main()

class EnginePackagingTests(unittest.TestCase):
    """打包相关的契约测试。

    原生版要能替代主线，引擎必须能独立打包分发（用户机器不装 Python），
    且浏览器缓存目录必须指到持久位置（否则每次启动重下 Chromium）。
    """

    def test_default_browsers_path_is_persistent(self):
        """浏览器目录不能落在临时解压目录（_MEIPASS 会随进程退出被清理）。"""
        path = engine_bridge.default_browsers_path()
        self.assertNotIn("_MEI", path)
        self.assertNotIn("Temporary", path)
        self.assertTrue(path.endswith("ms-playwright"))

    def test_browsers_path_matches_mainline_convention(self):
        """与主线 main.py 的目录约定保持一致，才能复用已下载的浏览器。"""
        sys.path.insert(0, _ROOT)
        from main import _default_browsers_path
        self.assertEqual(engine_bridge.default_browsers_path(),
                         _default_browsers_path())

    def test_check_playwright_sets_env(self):
        old = os.environ.pop("PLAYWRIGHT_BROWSERS_PATH", None)
        try:
            bridge, out = io.StringIO(), io.StringIO()
            b = engine_bridge.EngineBridge(stdin=bridge, stdout=out)
            b.handle_line('{"jsonrpc":"2.0","id":1,"method":"engine.check_playwright"}')
            self.assertEqual(os.environ.get("PLAYWRIGHT_BROWSERS_PATH"),
                             engine_bridge.default_browsers_path())
        finally:
            if old is not None:
                os.environ["PLAYWRIGHT_BROWSERS_PATH"] = old
            else:
                os.environ.pop("PLAYWRIGHT_BROWSERS_PATH", None)

    def test_engine_entry_exists(self):
        base = os.path.join(_ROOT, "native", "Engine")
        self.assertTrue(os.path.exists(os.path.join(base, "engine_main.py")))
        self.assertTrue(os.path.exists(os.path.join(base, "build_engine.sh")))

    def test_native_workflow_exists_and_builds_engine(self):
        path = os.path.join(_ROOT, ".github", "workflows", "build-native.yml")
        self.assertTrue(os.path.exists(path), "原生版必须有 CI")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("MoistenEngine", text)
        self.assertIn("swift build", text)
        self.assertIn("engine.smoke_test", text, "CI 必须验证浏览器可启动")
        self.assertIn("Contents/Resources/engine", text,
                      "引擎必须被打进 .app")

    def test_swift_resolves_bundled_engine(self):
        """引擎定位逻辑必须能找到 .app 内嵌的 MoistenEngine。

        注：重构后定位逻辑由 EngineLocator.resolve() 实现
        （原 resolveEngine 已合并进去）。
        """
        path = os.path.join(_ROOT, "native", "App", "MoistenNativeApp.swift")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("Contents/Resources/engine/MoistenEngine", text)
        self.assertIn("EngineLocator", text)
        self.assertIn("static func resolve()", text)


class EngineBusinessMethodTests(unittest.TestCase):
    """业务方法契约（不真启浏览器，只验证注册与错误处理）。"""

    def _bridge(self):
        out = io.StringIO()
        return engine_bridge.EngineBridge(stdin=io.StringIO(), stdout=out), out

    def _call(self, bridge, out, method, params=None, req_id=1):
        bridge.handle_line(json.dumps({
            "jsonrpc": "2.0", "id": req_id, "method": method,
            "params": params or {},
        }))
        msgs = [json.loads(l) for l in out.getvalue().splitlines() if l.strip()]
        return [m for m in msgs if m.get("id") == req_id][0]

    def test_all_business_methods_registered(self):
        bridge, _ = self._bridge()
        for name in ("learner.init", "learner.login", "learner.current_user",
                     "learner.study_hours", "learner.learn_urls",
                     "learner.learn_auto", "learner.cancel", "learner.close",
                     "engine.check_playwright", "engine.smoke_test"):
            self.assertIn(name, bridge._methods, f"{name} 未注册")

    def test_config_roundtrip(self):
        """配置读写必须可用（原生端保存设置依赖它）。"""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["MOISTEN_CONFIG_PATH"] = os.path.join(tmp, "cfg.json")
            try:
                bridge, out = self._bridge()
                resp = self._call(bridge, out, "config.set",
                                  {"config": {"workers": 7, "headless": True}})
                self.assertTrue(resp["result"]["ok"])
                got = self._call(bridge, out, "config.get", req_id=2)
                self.assertEqual(got["result"]["config"]["workers"], 7)
            finally:
                os.environ.pop("MOISTEN_CONFIG_PATH", None)

    def test_config_merges_instead_of_replacing(self):
        """必须合并写入：不能把主线写入的其它设置清掉。"""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "cfg.json")
            os.environ["MOISTEN_CONFIG_PATH"] = path
            try:
                bridge, out = self._bridge()
                self._call(bridge, out, "config.set", {"config": {"a": 1}}, req_id=1)
                self._call(bridge, out, "config.set", {"config": {"b": 2}}, req_id=2)
                got = self._call(bridge, out, "config.get", req_id=3)["result"]["config"]
                self.assertEqual(got["a"], 1)
                self.assertEqual(got["b"], 2)
            finally:
                os.environ.pop("MOISTEN_CONFIG_PATH", None)

    def test_update_check_raises_when_manifest_unreachable(self):
        """拉不到清单必须报错，不能谎报"已是最新"（主线踩过的坑）。"""
        bridge, out = self._bridge()
        with patch.object(engine_bridge.EngineBridge, "_fetch_update_manifest",
                          return_value=None):
            resp = self._call(bridge, out, "update.check")
        self.assertIn("error", resp)
        self.assertIn("更新清单", resp["error"]["message"])

    def test_update_check_reports_newer_version(self):
        bridge, out = self._bridge()
        manifest = {"tag": "v999.0.0", "notes": "x",
                    "assets": [{"name": "macOS", "file": "M.zip"}]}
        with patch.object(engine_bridge.EngineBridge, "_fetch_update_manifest",
                          return_value=manifest):
            resp = self._call(bridge, out, "update.check")
        self.assertTrue(resp["result"]["needs_update"])
        self.assertEqual(resp["result"]["latest"], "999.0.0")
        self.assertTrue(resp["result"]["assets"][0]["url"].startswith("https://"))

    def test_apply_exam_requires_init(self):
        bridge, out = self._bridge()
        resp = self._call(bridge, out, "learner.apply_exam_settings",
                          {"settings": {"exam_enabled": False}})
        self.assertIn("error", resp)

    def test_learn_auto_requires_init(self):
        bridge, out = self._bridge()
        resp = self._call(bridge, out, "learner.learn_auto", {"phase": "online"})
        self.assertIn("error", resp)
        self.assertIn("learner.init", resp["error"]["message"])

    def test_learn_auto_validates_phase_default(self):
        """未指定 phase 时默认网络自学（不因缺参数直接崩）。"""
        bridge, out = self._bridge()
        resp = self._call(bridge, out, "learner.learn_auto", {})
        # 未 init 应报错，但错误应是"请先调用 learner.init"而非 KeyError
        self.assertIn("error", resp)
        self.assertNotIn("KeyError", resp["error"]["message"])

    def test_login_requires_init(self):
        bridge, out = self._bridge()
        resp = self._call(bridge, out, "learner.login",
                          {"username": "u", "password": "p"})
        self.assertIn("error", resp)
        self.assertIn("learner.init", resp["error"]["message"])

    def test_study_hours_requires_init(self):
        bridge, out = self._bridge()
        resp = self._call(bridge, out, "learner.study_hours")
        self.assertIn("error", resp)

    def test_learn_urls_requires_init(self):
        bridge, out = self._bridge()
        resp = self._call(bridge, out, "learner.learn_urls",
                          {"urls": ["https://example.com"]})
        self.assertIn("error", resp)

    def test_cancel_is_safe_without_task(self):
        bridge, out = self._bridge()
        resp = self._call(bridge, out, "learner.cancel")
        self.assertTrue(resp["result"]["ok"])

    def test_close_is_idempotent(self):
        bridge, out = self._bridge()
        self.assertTrue(self._call(bridge, out, "learner.close", req_id=1)["result"]["ok"])
        self.assertTrue(self._call(bridge, out, "learner.close", req_id=2)["result"]["ok"])


class AsyncRunnerTests(unittest.TestCase):
    """_AsyncRunner 是引擎跑 async AutoLearner 的基础设施。"""

    def test_runs_coroutine_and_returns_result(self):
        runner = engine_bridge._AsyncRunner()

        async def coro():
            return 42

        try:
            self.assertEqual(runner.run(coro(), timeout=10), 42)
        finally:
            runner.stop()

    def test_propagates_exception(self):
        runner = engine_bridge._AsyncRunner()

        async def coro():
            raise ValueError("boom")

        try:
            with self.assertRaises(ValueError):
                runner.run(coro(), timeout=10)
        finally:
            runner.stop()

    def test_reuses_single_loop(self):
        runner = engine_bridge._AsyncRunner()

        async def get_id():
            import asyncio
            return id(asyncio.get_running_loop())

        try:
            a = runner.run(get_id(), timeout=10)
            b = runner.run(get_id(), timeout=10)
            self.assertEqual(a, b, "必须复用同一事件循环（否则浏览器状态会丢）")
        finally:
            runner.stop()


class NativeSelfUpdateTests(unittest.TestCase):
    """原生版自更新：Swift 侧实现（不依赖 pkg/installer）。

    Python 侧只做静态契约检查 —— 源码里必须体现出"下载 → 校验 →
    原子替换（含回滚）→ 重启"的安全步骤。
    """

    def _src(self):
        path = os.path.join(_ROOT, "native", "App", "EngineClient.swift")
        with open(path, encoding="utf-8") as f:
            return f.read()

    def test_uses_ditto_to_extract(self):
        """必须用 ditto 解压：保留符号链接/权限/扩展属性，codesign 依赖。"""
        self.assertIn("/usr/bin/ditto", self._src())

    def test_validates_new_bundle_before_replacing(self):
        src = self._src()
        self.assertIn("Contents/MacOS/MoistenNative", src,
                      "替换前必须校验新包可执行文件存在")

    def test_rolls_back_on_failure(self):
        """替换失败必须回滚，否则用户会失去应用。"""
        src = self._src()
        self.assertIn("backup", src)
        self.assertIn("moveItem(at: backup", src)

    def test_relaunches_after_update(self):
        self.assertIn("/usr/bin/open", self._src())

    def test_prefers_zip_asset(self):
        src = self._src()
        self.assertIn("macOS-zip", src,
                      "优先用 zip（免密），而不是需要 root 的 pkg")

    def test_settings_ui_offers_install(self):
        """设置页必须暴露更新入口。

        注：重构后 UpdateInstaller 定义在 EngineClient.swift，
        界面在 Screens.swift，两处都有引用。
        """
        client = os.path.join(_ROOT, "native", "App", "EngineClient.swift")
        with open(client, encoding="utf-8") as f:
            self.assertIn("UpdateInstaller", f.read())

        screens = os.path.join(_ROOT, "native", "App", "Screens.swift")
        with open(screens, encoding="utf-8") as f:
            src = f.read()
        self.assertIn("updater.install", src)
        self.assertIn("更新到", src)
