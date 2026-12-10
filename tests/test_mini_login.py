"""mini_login 演示服务的最小测试。

覆盖三条主要接口：
  1. POST /api/login  正确凭据返回名字+token，错误凭据 401；
  2. GET  /api/me     有效 token 取回名字，无效 token 401；
  3. POST /api/register 注册后可用新账号登录。

不触碰真实网络：用 Flask 自带的 test_client，用户数据写到临时目录，
避免污染仓库里的 mini_login/users.json。
"""
import importlib
import os
import sys
import tempfile
import unittest

# Flask 是 mini_login 的可选依赖：CI/打包环境不一定装它。
# 缺依赖时跳过这组测试，而不是让整个构建失败。
try:
    import flask  # noqa: F401
    _HAS_FLASK = True
except ImportError:  # pragma: no cover
    _HAS_FLASK = False


@unittest.skipUnless(_HAS_FLASK, "未安装 flask，跳过 mini_login 接口测试")
class MiniLoginTests(unittest.TestCase):
    def setUp(self):
        # 把模块级用户数据指向临时文件，避免写进仓库
        self.tmpdir = tempfile.TemporaryDirectory()
        users_file = os.path.join(self.tmpdir.name, "users.json")

        sys.path.insert(0, os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "mini_login"))
        try:
            import app as app_module
            self.app_module = importlib.reload(app_module)
        finally:
            sys.path.pop(0)

        self.app_module.USERS_FILE = users_file
        self.app_module.users = dict(self.app_module.DEFAULT_USERS)
        self.client = self.app_module.app.test_client()

    def tearDown(self):
        self.tmpdir.cleanup()

    def _login(self, username, password):
        return self.client.post("/api/login", json={
            "username": username, "password": password})

    def test_login_success_returns_name_and_token(self):
        resp = self._login("caoshuheng", "test123")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["name"], "曹书恒")
        self.assertTrue(data["token"])

    def test_login_wrong_password_is_401(self):
        resp = self._login("caoshuheng", "wrong")
        self.assertEqual(resp.status_code, 401)
        self.assertFalse(resp.get_json()["ok"])

    def test_login_unknown_user_is_401(self):
        resp = self._login("nobody", "test123")
        self.assertEqual(resp.status_code, 401)

    def test_login_missing_fields_is_400(self):
        resp = self.client.post("/api/login", json={"username": ""})
        self.assertEqual(resp.status_code, 400)

    def test_me_returns_name_for_valid_token(self):
        token = self._login("zhangsan", "test123").get_json()["token"]
        resp = self.client.get(f"/api/me?token={token}")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["name"], "张三")

    def test_me_rejects_invalid_token(self):
        resp = self.client.get("/api/me?token=not-a-real-token")
        self.assertEqual(resp.status_code, 401)

    def test_register_then_login(self):
        reg = self.client.post("/api/register", json={
            "username": "newbie", "password": "pw123", "name": "新同学"})
        self.assertEqual(reg.status_code, 200)

        resp = self._login("newbie", "pw123")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.get_json()["name"], "新同学")

    def test_register_duplicate_is_409(self):
        resp = self.client.post("/api/register", json={
            "username": "caoshuheng", "password": "x"})
        self.assertEqual(resp.status_code, 409)

    def test_password_is_hashed_at_rest(self):
        """注册后的密码不能明文落盘。"""
        self.client.post("/api/register", json={
            "username": "hashed", "password": "secret-pw", "name": "哈希"})
        with open(self.app_module.USERS_FILE, encoding="utf-8") as f:
            content = f.read()
        self.assertNotIn("secret-pw", content)
        self.assertIn("$", content)

    def test_verify_password_handles_plaintext_legacy(self):
        """默认名单里未哈希的密码也要能校验（演示账号兜底）。"""
        verify = self.app_module._verify_password
        self.assertTrue(verify("test123", "test123"))
        self.assertFalse(verify("wrong", "test123"))

    def test_password_uses_pbkdf2(self):
        """新注册密码必须用 PBKDF2（带迭代次数的存储格式）。"""
        h = self.app_module._hash_password("pw")
        self.assertTrue(h.startswith("pbkdf2$"), h)
        parts = h.split("$")
        self.assertEqual(len(parts), 4)
        self.assertGreaterEqual(int(parts[1]), 100_000, "迭代次数不能太低")
        self.assertTrue(self.app_module._verify_password("pw", h))
        self.assertFalse(self.app_module._verify_password("no", h))

    def test_pbkdf2_salt_is_unique_per_user(self):
        """盐必须随机：同一密码两次哈希不能相同。"""
        h1 = self.app_module._hash_password("same")
        h2 = self.app_module._hash_password("same")
        self.assertNotEqual(h1, h2)

    def test_verify_password_handles_legacy_sha256(self):
        """兼容早期 <salt>$<sha256(salt+pw)> 格式，老用户不用重置密码。"""
        import hashlib
        salt, pw = "abcd1234", "oldpw"
        legacy = f"{salt}${hashlib.sha256((salt + pw).encode()).hexdigest()}"
        verify = self.app_module._verify_password
        self.assertTrue(verify(pw, legacy))
        self.assertFalse(verify("wrong", legacy))

    def test_malformed_hash_is_rejected(self):
        """格式损坏的存储串不能抛异常，直接判为不通过。"""
        verify = self.app_module._verify_password
        self.assertFalse(verify("x", "pbkdf2$not-a-number$s$d"))
        self.assertFalse(verify("x", "pbkdf2$"))


if __name__ == "__main__":
    unittest.main()