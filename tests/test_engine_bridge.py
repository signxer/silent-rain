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