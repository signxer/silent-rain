# -*- coding: utf-8 -*-
"""
mini_login —— 最简的、可被其他 Web 调用的登录服务。

用途：其它网页/服务通过 JSON 接口调用，传用户名+密码，登录成功后回传该用户的名字。
说明：这是独立、自包含的登录服务，使用自己的用户名单，不对接任何外部系统。

启动：  python3 mini_login/app.py           （默认 http://127.0.0.1:5050）
依赖：  pip install flask                   （Flask 2.x）
"""

import json
import os
import secrets
import hashlib
import threading

from flask import Flask, request, jsonify, send_from_directory

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
USERS_FILE = os.path.join(BASE_DIR, "users.json")
DEMO_PAGE = os.path.join(BASE_DIR, "index.html")

# --------------------------------------------------------------------------
# 会话存储（进程内存；重启即失效，适合作为最简演示。
# 若要跨重启保持登录，可换成 Redis / 数据库，这里刻意从简。）
_sessions = {}          # token -> username
_sessions_lock = threading.Lock()

_token_salt = hashlib.sha256(secrets.token_bytes(32)).hexdigest()


# --------------------------------------------------------------------------
# 用户数据
# --------------------------------------------------------------------------
DEFAULT_USERS = {
    "caoshuheng": {"name": "曹书恒", "password": "test123"},
    "zhangsan":   {"name": "张三",   "password": "test123"},
    "visitor":    {"name": "游客",   "password": "guest"},
}


def _load_users():
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
    return dict(DEFAULT_USERS)


def _save_users(users):
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, ensure_ascii=False, indent=2)


def _hash_password(pw, salt=None):
    salt = salt or secrets.token_hex(8)
    digest = hashlib.sha256((salt + pw).encode("utf-8")).hexdigest()
    return f"{salt}${digest}"


def _verify_password(raw, stored):
    if "$" not in stored:
        # 未哈希的历史用户，仅用于默认名单演示
        return secrets.compare_digest(str(raw), str(stored))
    salt, digest = stored.rsplit("$", 1)
    got = hashlib.sha256((salt + raw).encode("utf-8")).hexdigest()
    # 常量时间比较，避免时序侧信道
    return secrets.compare_digest(got, digest)


users = _load_users()


def _issue_token(username):
    token = secrets.token_urlsafe(32)
    with _sessions_lock:
        _sessions[token] = username
    return token


app = Flask(__name__)


@app.route("/")
def index():
    if os.path.exists(DEMO_PAGE):
        return send_from_directory(BASE_DIR, "index.html")
    return ("<h3>mini_login</h3>"
            "<p>POST /api/login  {&#34;username&#34;,&#34;password&#34;} → 返回名字与 token</p>"
            "<p>GET /api/me?token=… 返回当前登录用户的名字</p>")


@app.route("/api/login", methods=["POST"])
def api_login():
    """其它 Web 调用入口：登录并返回名字。"""
    body = request.get_json(silent=True) or {}
    username = (body.get("username") or "").strip()
    password = body.get("password") or ""

    if not username or not password:
        return jsonify({"ok": False, "message": "用户名和密码不能为空"}), 400

    rec = users.get(username)
    if not rec or not _verify_password(password, rec["password"]):
        return jsonify({"ok": False, "message": "用户名或密码错误"}), 401

    token = _issue_token(username)
    return jsonify({
        "ok": True,
        "name": rec["name"],
        "username": username,
        "token": token,
    })


@app.route("/api/me", methods=["GET"])
def api_me():
    """凭 token 取当前登录用户的名字。"""
    token = (request.args.get("token") or "").strip()
    username = _sessions.get(token)
    if not username:
        return jsonify({"ok": False, "message": "无效或过期的 token"}), 401
    rec = users.get(username) or {}
    return jsonify({"ok": True, "name": rec.get("name", username), "username": username})


@app.route("/api/register", methods=["POST"])
def api_register():
    """注册新用户（name 即要关联的姓名）。"""
    body = request.get_json(silent=True) or {}
    username = (body.get("username") or "").strip()
    password = body.get("password") or ""
    name = (body.get("name") or username).strip()

    if not username or not password:
        return jsonify({"ok": False, "message": "用户名和密码不能为空"}), 400
    if username in users:
        return jsonify({"ok": False, "message": "用户名已存在"}), 409

    users[username] = {"name": name, "password": _hash_password(password)}
    _save_users(users)
    return jsonify({"ok": True, "message": "注册成功"})


if __name__ == "__main__":
    print("mini_login 运行中: http://127.0.0.1:5050")
    print("预置账号: caoshuheng / test123  (曹书恒)")
    app.run(host="127.0.0.1", port=5050, debug=False)