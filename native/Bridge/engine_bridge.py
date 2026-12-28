#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MoistenEngle —— 原生 UI 用的引擎进程。

设计目标
--------
SwiftUI 负责界面，本进程负责所有"和平台打交道"的重活（浏览器自动化、
学时解析、考试答题……），两者通过 **stdin/stdout 上的 JSON-RPC 2.0** 通信。

为什么是子进程而不是内嵌 Python
------------------------------
* 崩溃隔离：引擎挂了不会带走 UI；
* 无需把 Python 运行时塞进 .app（原生包体积可控）；
* 可直接复用 silent-rain 里已验证的 main.py，不必重写 9000 行。

协议
----
请求（每行一个 JSON 对象）::

    {"jsonrpc":"2.0","id":1,"method":"engine.version","params":{}}

响应::

    {"jsonrpc":"2.0","id":1,"result":{...}}
    {"jsonrpc":"2.0","id":1,"error":{"code":-32601,"message":"..."}}

事件（无 id，由引擎主动推送，用于日志/进度）::

    {"jsonrpc":"2.0","method":"engine.log","params":{"level":"info","text":"..."}}
    {"jsonrpc":"2.0","method":"engine.progress","params":{"done":3,"total":10}}

注意：stdout 只用于协议输出，任何调试信息都必须走 stderr，
否则会污染 JSON 流导致原生端解析失败。
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import threading
import uuid
from concurrent.futures import TimeoutError as FutureTimeout

# 让本文件能 import 到仓库根的 main.py
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)


def default_browsers_path() -> str:
    """Playwright 浏览器缓存目录（与 node 端默认值一致）。

    打包后必须显式指到**持久目录**，否则默认会落到 sys._MEIPASS 临时解压
    目录，进程退出即被清理，导致每次启动都要重新下载 Chromium。
    """
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.join(
            os.path.expanduser("~"), "AppData", "Local")
        return os.path.join(base, "ms-playwright")
    if sys.platform == "darwin":
        return os.path.join(os.path.expanduser("~/Library/Caches"), "ms-playwright")
    return os.path.join(os.path.expanduser("~/.cache"), "ms-playwright")


class _AsyncRunner:
    """在后台线程跑一个常驻 asyncio 事件循环。

    AutoLearner 的方法全是 async，而 JSON-RPC 桥是同步逐行读 stdin，
    两者必须解耦：这里提供 run(coro) 把协程丢进循环并同步等结果。
    """

    def __init__(self):
        self._loop = None
        self._thread = None
        self._ready = threading.Event()

    def ensure_started(self):
        if self._thread is not None and self._thread.is_alive():
            return
        def _target():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            self._loop = loop
            self._ready.set()
            try:
                loop.run_forever()
            finally:
                loop.close()

        self._thread = threading.Thread(target=_target, daemon=True,
                                        name="engine-asyncio")
        self._thread.start()
        self._ready.wait(timeout=5)

    def run(self, coro, timeout=180):
        future = self.submit(coro)
        try:
            return future.result(timeout=timeout)
        except FutureTimeout:
            future.cancel()
            raise

    def submit(self, coro):
        self.ensure_started()
        return asyncio.run_coroutine_threadsafe(coro, self._loop)

    def stop(self):
        if self._loop is not None:
            self._loop.call_soon_threadsafe(self._loop.stop)
            self._thread.join(timeout=5)

    def schedule(self, callback):
        self._loop.call_soon_threadsafe(callback)


class LearningRun:
    """One run's cancellation signal and pending decisions."""

    def __init__(self, run_id, emit):
        self.id = run_id
        self.emit = emit
        self.stop = threading.Event()
        self.setup = None
        self.task = None
        self.finished = None
        self.prompts = {}
        self.force_stop = None

    async def ask(self, kind, payload, timeout, default):
        if self.stop.is_set():
            return False
        prompt_id = uuid.uuid4().hex
        future = asyncio.get_running_loop().create_future()
        self.prompts[prompt_id] = (kind, future)
        self.emit("prompt", {
            "prompt_id": prompt_id, "kind": kind, "payload": payload,
            "timeout": timeout, "default": default,
        })
        try:
            return await asyncio.wait_for(future, timeout=timeout)
        except asyncio.TimeoutError:
            return default
        finally:
            self.prompts.pop(prompt_id, None)
            self.emit("prompt_closed", {"prompt_id": prompt_id})

    def reply(self, prompt_id, value):
        pending = self.prompts.get(prompt_id)
        if pending is None or self.stop.is_set():
            return False
        kind, future = pending
        valid = (isinstance(value, list) if kind == "tag_select"
                 else value in ("use", "skip", "choose") if kind == "tag_confirm"
                 else isinstance(value, bool))
        if future.done() or not valid:
            return False
        future.set_result(value)
        return True

    def cancel_waits(self):
        if self.setup is not None:
            self.setup.cancel()
        for _, future in self.prompts.values():
            if not future.done():
                future.set_result(False)
        if self.task is not None and self.force_stop is None:
            self.force_stop = asyncio.get_running_loop().call_later(90, self.task.cancel)


class EngineBridge:
    """JSON-RPC 服务端：从 stdin 读请求，往 stdout 写响应/事件。"""

    def __init__(self, stdin=None, stdout=None):
        self._in = stdin or sys.stdin
        self._out = stdout or sys.stdout
        self._lock = threading.Lock()
        self._config_lock = threading.Lock()
        self._session_credentials = None
        self._learner = None
        self._runner = _AsyncRunner()
        self._cancel = threading.Event()
        self._learning = False
        self._native_run = None
        self._methods = {
            "engine.version": self._m_version,
            "engine.ping": lambda p: {"pong": True},
            "engine.capabilities": self._m_capabilities,
            "learner.init": self._m_learner_init,
            "learner.login": self._m_learner_login,
            "learner.study_hours": self._m_study_hours,
            "learner.close": self._m_learner_close,
            "learner.current_user": self._m_current_user,
            "learner.learn_urls": self._m_learn_urls,
            "learner.cancel": self._m_learner_cancel,
            "learner.learn_auto": self._m_learn_auto,
            "learner.start": self._m_start_native_run,
            "learner.prompt_reply": self._m_prompt_reply,
            "learner.refresh_hours": self._m_refresh_hours,
            "account.get": self._m_account_get,
            "account.unlock": self._m_account_unlock,
            "account.save": self._m_account_save,
            "input.parse_urls": self._m_parse_urls,
            "exam.test_connection": self._m_test_exam_connection,
            "config.get": self._m_config_get,
            "config.set": self._m_config_set,
            "update.check": self._m_update_check,
            "learner.apply_exam_settings": self._m_apply_exam,
            "study_hours.parse_text": self._m_study_hours_from_text,
            "engine.check_playwright": self._m_check_playwright,
            "engine.smoke_test": self._m_smoke_test,
        }

    # ── 输出 ────────────────────────────────────────────────
    def _write(self, obj: dict):
        line = json.dumps(obj, ensure_ascii=False)
        with self._lock:
            self._out.write(line + "\n")
            self._out.flush()

    def respond(self, req_id, result=None, error=None):
        msg = {"jsonrpc": "2.0", "id": req_id}
        if error is not None:
            msg["error"] = error
        else:
            msg["result"] = result if result is not None else {}
        self._write(msg)

    def emit(self, method: str, params: dict):
        """推送事件（没有 id）。"""
        self._write({"jsonrpc": "2.0", "method": method, "params": params})

    def log(self, text: str, level: str = "info"):
        self.emit("engine.log", {"level": level, "text": str(text)})

    # ── 分发 ────────────────────────────────────────────────
    def handle_line(self, line: str, *, background=False) -> bool:
        """处理一行请求；返回 False 表示要退出。"""
        line = (line or "").strip()
        if not line:
            return True
        try:
            req = json.loads(line)
        except Exception as exc:
            self.respond(None, error={"code": -32700, "message": f"JSON 解析失败: {exc}"})
            return True

        method = req.get("method")
        req_id = req.get("id")
        params = req.get("params") or {}

        if method == "engine.shutdown":
            self.respond(req_id, {"ok": True})
            return False

        fn = self._methods.get(method or "")
        if fn is None:
            self.respond(req_id, error={"code": -32601, "message": f"未知方法: {method}"})
            return True

        if self._native_run is not None and method in {
            "learner.init", "learner.login", "learner.close", "learner.learn_urls", "learner.learn_auto",
        }:
            self.respond(req_id, error={"code": -32603, "message": "已有任务在运行"})
            return True

        # 普通链接同步回复，避免随后到达的 shutdown 抢在解析响应之前退出。
        expand_short = (method == "input.parse_urls" and isinstance(params, dict)
                        and params.get("expand") and "s.u.ccb.com/" in str(params.get("text", "")).lower().replace(r"\/", "/"))
        if background and (method in {"update.check", "exam.test_connection"} or expand_short):
            threading.Thread(target=self._dispatch, args=(fn, params, req_id), daemon=True).start()
        else:
            self._dispatch(fn, params, req_id)
        return True

    def _dispatch(self, fn, params, req_id):
        try:
            self.respond(req_id, fn(params))
        except Exception as exc:
            self.respond(req_id, error={"code": -32603, "message": str(exc)})

    def serve(self):
        try:
            for line in self._in:
                if not self.handle_line(line, background=True):
                    break
        finally:
            run = self._native_run
            if run is not None:
                self._m_learner_cancel({"run_id": run.id})
                try:
                    run.finished.result(timeout=105)
                except FutureTimeout:
                    pass
            self._m_learner_close({})
            self._runner.stop()

    # ── 方法实现 ────────────────────────────────────────────
    def _m_version(self, _params):
        """读取版本号。

        打包后仓库结构不存在，VERSION 由 PyInstaller 解到 sys._MEIPASS，
        所以两条路径都要试。
        """
        candidates = [os.path.join(_ROOT, "VERSION")]
        base = getattr(sys, "_MEIPASS", None)
        if base:
            candidates.insert(0, os.path.join(base, "VERSION"))
        for path in candidates:
            try:
                with open(path, encoding="utf-8") as f:
                    val = f.read().strip()
                if val:
                    return {"version": val}
            except Exception:
                continue
        return {"version": "dev"}

    def _m_capabilities(self, _params):
        return {
            "platform": sys.platform,
            "python": sys.version.split()[0],
            "features": [
                "study_hours_parse",   # 纯函数，无需浏览器
                "learner_automation",  # 需要 Playwright + 登录
                "desktop_learning_run",
            ],
        }

    def _m_study_hours_from_text(self, params):
        """纯函数能力：解析学时文本（不需要浏览器，便于原生端快速验证链路）。"""
        from study_hours import resolve_study_hours
        text = params.get("text") or ""
        dom = params.get("dom")           # 可选：DOM 结构化结果
        return resolve_study_hours(dom, text)

    def _m_check_playwright(self, _params):
        """自检：确认 playwright 及其浏览器在打包环境中可用。"""
        info = {"importable": False, "driver": None, "browsers_path": None,
                "chromium_ready": False, "error": None}
        # 关键：先把浏览器目录指到持久位置，再探测
        browsers_path = default_browsers_path()
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = browsers_path
        info["browsers_path"] = browsers_path
        try:
            import playwright
            info["importable"] = True
            from playwright._impl._driver import compute_driver_executable
            node, cli = compute_driver_executable()
            info["driver"] = os.path.basename(str(node))
            # chromium 是否存在（不实际启动浏览器）
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                exe = pw.chromium.executable_path
                info["chromium_ready"] = bool(exe and os.path.exists(exe))
                info["chromium_path"] = exe
        except Exception as exc:
            info["error"] = f"{type(exc).__name__}: {exc}"
        return info

    def _m_smoke_test(self, params):
        """端到端自检：真正启动 Chromium 打开页面并取标题。

        这是判断"引擎能否干活"的决定性验证 —— 仅能 import playwright
        不代表浏览器可启动。
        """
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = default_browsers_path()
        url = params.get("url") or "data:text/html,<title>Moisten Engine OK</title><h1>hi</h1>"
        headless = bool(params.get("headless", True))
        out = {"ok": False, "title": None, "error": None}
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                browser = pw.chromium.launch(headless=headless)
                try:
                    page = browser.new_page()
                    page.goto(url, wait_until="domcontentloaded", timeout=20000)
                    out["title"] = page.title()
                    out["ok"] = True
                finally:
                    browser.close()
        except Exception as exc:
            out["error"] = f"{type(exc).__name__}: {exc}"
        return out

    def _log_callback(self):
        """把 AutoLearner 的日志回调接到 RPC 事件流上。"""
        def _cb(msg, style=""):
            level = "error" if str(style or "").lower() in ("red", "bold red") else "info"
            self.log(str(msg), level)
        return _cb

    def _m_learner_init(self, params):
        """创建并初始化 AutoLearner（启动浏览器）。

        这是耗时操作（首次可能还要下载 Chromium），原生端应显示等待态。
        """
        if self._learner is not None:
            return {"ok": True, "reused": True}

        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = default_browsers_path()
        from main import AutoLearner

        headless = bool(params.get("headless", True))
        workers = int(params.get("workers", 1))
        browser = params.get("browser", "chrome")
        chrome_path = params.get("chrome_path", "") or ""
        self.log(f"正在启动浏览器（headless={headless}, browser={browser}）", "info")

        learner = AutoLearner(headless=headless, workers=workers, browser=browser)

        async def _do_init():
            await learner.init(log_callback=self._log_callback(),
                               chrome_path=chrome_path)

        self._runner.run(_do_init(), timeout=int(params.get("timeout", 300)))
        self._learner = learner
        self.log("浏览器已就绪", "info")
        return {"ok": True, "reused": False, "headless": headless,
                "workers": workers, "browser": browser}

    def _m_learner_login(self, params):
        """登录。返回登录后的用户名。"""
        if self._learner is None:
            raise RuntimeError("请先调用 learner.init")
        username = params.get("username", "") or ""
        password = params.get("password", "") or ""
        auto_login = bool(params.get("auto_login", True))

        async def _do_login():
            await self._learner.login(username=username, password=password,
                                      auto_login=auto_login,
                                      log_callback=self._log_callback())
            try:
                return await self._learner.current_user_name()
            except Exception:
                return ""

        name = self._runner.run(_do_login(), timeout=int(params.get("timeout", 300)))
        return {"ok": True, "user": name or ""}

    def _m_current_user(self, _params):
        if self._learner is None:
            raise RuntimeError("请先调用 learner.init")

        async def _do():
            return await self._learner.current_user_name()

        try:
            return {"user": self._runner.run(_do(), timeout=60) or ""}
        except Exception as exc:
            return {"user": "", "error": str(exc)}

    def _m_study_hours(self, params):
        """查询学时（集中培训 / 网络自学 / 应训时长）。"""
        if self._learner is None:
            raise RuntimeError("请先调用 learner.init")
        force = bool(params.get("force", False))

        async def _do():
            return await self._learner._get_study_hours(force=force)

        data = self._runner.run(_do(), timeout=int(params.get("timeout", 180)))
        return data or {}

    def _m_learn_urls(self, params):
        """手动模式：按 URL 列表学习（课程 / 专题班 / 考试）。

        这是一个长任务：进度与日志通过 engine.progress / engine.log 事件
        持续推送，原生端据此更新界面。调用方需要异步等待其完成。
        """
        if self._learner is None:
            raise RuntimeError("请先调用 learner.init")
        if self._learning:
            raise RuntimeError("已有学习任务在运行")

        urls = [u for u in (params.get("urls") or []) if isinstance(u, str) and u.strip()]
        if not urls:
            raise ValueError("urls 不能为空")
        workers = int(params.get("workers", 1))

        self._cancel.clear()
        self._learning = True

        def _on_progress(payload):
            # main.py 的进度回调可能传 dict 或数字，统一转成事件
            if isinstance(payload, dict):
                self.emit("engine.progress", {
                    "done": int(payload.get("done", 0) or 0),
                    "total": int(payload.get("total", 0) or 0),
                    "phase": payload.get("phase", ""),
                })
            else:
                self.emit("engine.progress", {"done": int(payload or 0), "total": 0})

        def _on_hours(value):
            self.emit("engine.hours", {"value": value})

        async def _do():
            try:
                await self._learner.learn_from_urls(
                    urls, workers=workers,
                    progress_callback=_on_progress,
                    hours_callback=_on_hours,
                    log_callback=self._log_callback(),
                )
            finally:
                self._learning = False

        try:
            self._runner.run(_do(), timeout=int(params.get("timeout", 86400)))
        finally:
            self._learning = False
        return {"ok": True, "count": len(urls)}

    def _m_learn_auto(self, params):
        """自动模式：按标签筛选后学习（网络自学 / 专题班）。

        params:
          phase   : "online"(网络自学) | "central"(专题班)，默认 online
          tags    : 标签列表，空表示学习全部
          workers : 并发数
          target  : 目标学时（0 = 不限制）
        """
        if self._learner is None:
            raise RuntimeError("请先调用 learner.init")
        if self._learning:
            raise RuntimeError("已有学习任务在运行")

        phase = params.get("phase", "online")
        tags = [t for t in (params.get("tags") or []) if isinstance(t, str) and t.strip()]
        workers = int(params.get("workers", 1))
        target = float(params.get("target", 0) or 0)

        self._cancel.clear()
        self._learning = True

        def _on_progress(payload):
            if isinstance(payload, dict):
                self.emit("engine.progress", {
                    "done": int(payload.get("done", 0) or 0),
                    "total": int(payload.get("total", 0) or 0),
                    "phase": payload.get("phase", phase),
                })
            else:
                self.emit("engine.progress", {"done": int(payload or 0), "total": 0})

        def _on_hours(value):
            self.emit("engine.hours", {"value": value})

        async def _do():
            learner = self._learner
            learner.study_goal = target
            learner.goal_type = "online" if phase == "online" else "central"
            if tags:
                learner.tags_to_learn = tags
            page = learner.pages[0]
            try:
                if tags:
                    self.log(f"应用标签筛选: {', '.join(tags)}", "info")
                    ok = await learner.filter_by_tags(page)
                    if not ok:
                        raise RuntimeError("标签筛选失败")
                if phase == "online":
                    await learner.learn_course_list(
                        log_callback=self._log_callback(),
                        progress_callback=_on_progress,
                        hours_callback=_on_hours,
                    )
                else:
                    await learner._course_mode(page)
            finally:
                self._learning = False

        try:
            self._runner.run(_do(), timeout=int(params.get("timeout", 86400)))
        finally:
            self._learning = False
        return {"ok": True, "phase": phase, "tags": tags}

    def _new_native_run(self, params, *, refresh=False):
        from learning_workflow import normalized_goals, parse_manual_urls, read_config

        if self._native_run is not None or self._learning:
            raise RuntimeError("已有任务在运行")
        run_id = params.get("run_id")
        if not isinstance(run_id, str) or not run_id:
            raise ValueError("缺少任务 ID")
        with self._config_lock:
            config = read_config(self._config_path())
        if params.get("manual_login") is True:
            config["auto_login"] = False  # 仅本次，不改已保存的登录方式
        if not refresh:
            if config.get("mode") == "manual":
                urls = config.get("manual_urls")
                urls = urls if isinstance(urls, list) else []
                _, config["manual_urls"], _ = parse_manual_urls(
                    "\n".join(url for url in urls if isinstance(url, str))
                )
                if not config["manual_urls"]:
                    raise ValueError("请先添加有效的学习链接")
            elif not any(goal["value"] or goal["source"] == "required"
                         for goal in normalized_goals(config).values()):
                raise ValueError("请先设置学习目标")

        def emit(kind, payload):
            self.emit(f"engine.{kind}", {**payload, "run_id": run_id})

        credentials = self._account_credentials(config)
        run = LearningRun(run_id, emit)
        self._native_run = run
        run.finished = self._runner.submit(self._run_native(run, config, credentials, refresh=refresh))
        return {"accepted": True, "run_id": run_id}

    def _m_start_native_run(self, params):
        return self._new_native_run(params)

    def _m_refresh_hours(self, params):
        return self._new_native_run(params, refresh=True)

    async def _run_native(self, run, config, credentials, *, refresh):
        from learning_workflow import run_learning, sync_hours
        from main import AutoLearner, exam_settings_from_config

        learner = None
        run.task = asyncio.current_task()
        result = {"status": "failed", "success": 0, "failed": 0}
        emit = run.emit

        def log(text, style=""):
            emit("log", {"text": str(text), "level": str(style or "info")})

        def save(patch):
            self._update_config(patch)

        async def ask(kind, payload):
            if kind == "resume":
                return await run.ask("resume", payload, 10, True)
            saved = payload["saved"]
            allowed = set(saved)
            for tags in payload["categories"].values():
                allowed.update(tags)
            if saved:
                choice = await run.ask("tag_confirm", payload, 10, "use")
                if choice == "use":
                    return saved
                if choice != "choose":
                    return []
            choice = await run.ask("tag_select", payload, 30, [])
            if run.stop.is_set():
                return []
            tags = list(dict.fromkeys(tag for tag in choice if tag in allowed))
            save({"selected_tags": tags})
            return tags

        async def setup():
            username, password = credentials
            if not username or (auto_login and not password):
                raise ValueError("请在账号设置中保存登录信息")
            emit("stage", {"phase": "browser"})
            await learner.init(log_callback=log, chrome_path=str(config.get("chrome_path") or ""),
                               download_callback=lambda text: emit("download", {"text": text}))
            if run.stop.is_set():
                return
            emit("stage", {"phase": "login" if auto_login else "manual_login"})
            page = learner.pages[0]
            await learner.login(page=page, username=username, password=password,
                                auto_login=auto_login, log_callback=log)
            if run.stop.is_set():
                return
            name = await learner.current_user_name(page)
            if not name and not await learner.check_login_status(page):
                raise RuntimeError("登录未完成，请检查账号或在浏览器中重新登录")
            emit("identity", {"name": name})

        try:
            if run.stop.is_set():
                return
            os.environ["PLAYWRIGHT_BROWSERS_PATH"] = default_browsers_path()
            auto_login = bool(config.get("auto_login", True))
            try:
                workers = min(20, max(1, int(config.get("workers", 5))))
            except (TypeError, ValueError, OverflowError):
                workers = 5
            browser = "chromium" if config.get("browser") == "chromium" else "chrome"
            learner = AutoLearner(headless=bool(config.get("headless", True)) and auto_login,
                                  workers=workers, browser=browser)
            learner._stop_event = run.stop
            learner.apply_exam_settings(exam_settings_from_config(config))

            async def exam_retry(name, reason):
                return await run.ask("exam_retry", {"name": name, "detail": reason}, 30, False)

            async def exam_passed(name, detail):
                return await run.ask("exam_passed", {"name": name, "detail": detail}, 10, False)

            async def exam_unanswered(name, unanswered, total):
                return await run.ask("exam_unanswered", {"name": name, "unanswered": unanswered,
                                                         "total": total}, 10, True)

            learner.exam_retry_hook = exam_retry
            learner.exam_passed_retry_hook = exam_passed
            learner.exam_confirm_unanswered_hook = exam_unanswered
            run.setup = asyncio.create_task(setup())
            try:
                await run.setup
            finally:
                run.setup = None
            if run.stop.is_set():
                return

            def hours(data):
                if isinstance(data, dict):
                    emit("hours", data)

            if refresh:
                emit("stage", {"phase": "syncing"})
                await sync_hours(learner, config, save, hours, log, force=True)
                result["status"] = "refreshed"
            else:
                if config.get("mode") == "manual":
                    emit("stage", {"phase": "syncing"})
                    try:
                        await sync_hours(learner, config, save, hours, log)
                    except Exception as exc:
                        log(f"无法读取本次学时起点：{exc}", "warning")
                result = await run_learning(
                    learner, config, stop=run.stop, ask=ask, event=emit,
                    progress=lambda data: emit("progress", data), hours=hours, log=log, save=save,
                )
                if config.get("mode") == "manual" and not run.stop.is_set():
                    emit("stage", {"phase": "final_sync"})
                    try:
                        await asyncio.wait_for(sync_hours(learner, config, save, hours, log, force=True), 25)
                    except Exception as exc:
                        log(f"未能同步任务结束时的学时：{exc}", "warning")
        except asyncio.CancelledError:
            run.stop.set()
        except Exception as exc:
            message = str(exc)
            result["message"] = message
            log(message, "error")
        finally:
            run.task = None
            if run.force_stop is not None:
                run.force_stop.cancel()
            if learner is not None:
                try:
                    await learner.close()
                except Exception as exc:
                    log(f"关闭浏览器失败：{exc}", "warning")
            if run.stop.is_set():
                result["status"] = "stopped"
            self._native_run = None
            emit("finished", result)

    def _m_prompt_reply(self, params):
        run = self._native_run
        if run is None or params.get("run_id") != run.id:
            return {"accepted": False}
        prompt_id = params.get("prompt_id")
        value = params.get("value")
        if not isinstance(prompt_id, str) or not (
            isinstance(value, bool) or value in ("use", "skip", "choose") or
            (isinstance(value, list) and all(isinstance(tag, str) for tag in value))
        ):
            raise ValueError("无效的选择")

        async def reply():
            return run.reply(prompt_id, value)

        return {"accepted": self._runner.run(reply(), timeout=5)}

    def _m_parse_urls(self, params):
        from learning_workflow import expand_manual_text, parse_manual_urls

        text = str(params.get("text") or "")
        if params.get("expand"):
            text = expand_manual_text(text)
        lines, urls, types = parse_manual_urls(text)
        return {"text": text, "urls": urls, "invalid": len(lines) - len(urls), "types": types}

    def _account_info(self, config):
        """启动和查看设置只读取账号及保存标记，不解密旧文件、不访问钥匙串。"""
        from learning_workflow import read_config
        from main import USER_CREDENTIALS_PATH

        saved = read_config(USER_CREDENTIALS_PATH)
        username = str(config.get("username") or saved.get("username") or "")
        legacy = config.get("username") and config.get("password")
        stored = username == saved.get("username") and (saved.get("keychain") or saved.get("password"))
        return {"username": username, "has_password": bool(legacy or stored),
                "auto_login": bool(config.get("auto_login", True)),
                "unlocked": bool(self._session_credentials and self._session_credentials[0] == username)}

    def _account_credentials(self, config):
        info = self._account_info(config)
        username = info["username"]
        if not info["auto_login"]:
            return username, ""
        if info["unlocked"]:
            return self._session_credentials
        raise ValueError("请先选择使用已存密码或手动登录")

    def _m_account_get(self, _params):
        from learning_workflow import read_config

        return self._account_info(read_config(self._config_path()))

    def _m_account_unlock(self, params):
        from learning_workflow import read_config
        from main import AutoLearner

        config = read_config(self._config_path())
        info = self._account_info(config)
        username = info["username"]
        if not username or params.get("username") != username or not info["auto_login"]:
            raise ValueError("登录设置已更改，请重新选择登录方式")
        if not info["unlocked"]:
            password = str(config.get("password") or "") if config.get("username") else ""
            if not password:
                # 拒绝或取消后不能再通过旧文件中的混淆副本继续登录。
                password = AutoLearner._load_password(username)
            if not password:
                raise RuntimeError("未读取到密码。可手动登录，或在“账号与登录”中重新保存密码。")
            self._session_credentials = (username, password)
        return {**info, "unlocked": True}

    def _m_account_save(self, params):
        from main import AutoLearner, USER_CREDENTIALS_PATH, _atomic_json_dump

        username = str(params.get("username") or "").strip()
        auto_login = bool(params.get("auto_login", True))
        password = str(params.get("password") or "") if auto_login else ""
        saved = self._m_account_get({})
        same = username == saved["username"]
        if not username or (auto_login and not password and not (same and saved["has_password"])):
            raise ValueError("自动登录需要账号和密码，手动登录需要账号")
        if password and not AutoLearner._store_password(username, password):
            raise RuntimeError("未能保存到钥匙串。请重试，或选择手动登录。")
        if password or not same:
            _atomic_json_dump(USER_CREDENTIALS_PATH, {"username": username, "keychain": bool(password)})
            self._update_config({"auto_login": auto_login}, remove=("username", "password"))
            self._session_credentials = (username, password) if password else None
        else:
            self._update_config({"auto_login": auto_login})
            if not auto_login:
                self._session_credentials = None
        return self._m_account_get({})

    def _m_test_exam_connection(self, params):
        from main import DeepSeekClient, DEEPSEEK_DEFAULT_BASE_URL, exam_settings_from_config
        from learning_workflow import read_config

        settings = exam_settings_from_config({**read_config(self._config_path()), **params})
        if not settings["deepseek_api_key"]:
            raise ValueError("请先填写 API Key")

        async def test():
            client = DeepSeekClient(api_key=settings["deepseek_api_key"],
                                    model=settings["deepseek_model"],
                                    base_url=DEEPSEEK_DEFAULT_BASE_URL,
                                    thinking=settings["deepseek_thinking"], timeout=60)
            await client.chat([{"role": "user", "content": "只回复两个字：正常"}],
                              json_mode=False, max_tokens=512, retries=1)
            return {"ok": True, "model": client.model}

        return asyncio.run(test())

    def _config_path(self) -> str:
        """配置文件路径：与主线共用同一份配置，原生/ Python 版可来回切换。"""
        from main import CONFIG_PATH

        return os.environ.get("MOISTEN_CONFIG_PATH") or CONFIG_PATH

    def _m_config_get(self, _params):
        from learning_workflow import read_config

        path = self._config_path()
        data = read_config(path)
        data.pop("password", None)
        if "deepseek_api_key" in data:
            data["has_exam_key"] = bool(data.pop("deepseek_api_key"))
        return {"config": data, "path": path}

    def _m_config_set(self, params):
        from main import obfuscate_secret

        incoming = params.get("config") or {}
        if not isinstance(incoming, dict):
            raise ValueError("config 必须是对象")
        if "username" in incoming or "password" in incoming:
            raise ValueError("请使用账号设置保存登录信息")
        if "deepseek_api_key" in incoming:
            incoming = {**incoming, "deepseek_api_key": obfuscate_secret(incoming["deepseek_api_key"])}
        current = self._update_config(incoming)
        return {"ok": True, "path": self._config_path(), "keys": sorted(current)}

    def _update_config(self, patch, remove=()):
        from learning_workflow import read_config
        from main import _atomic_json_dump

        path = self._config_path()
        with self._config_lock:
            current = read_config(path)
            current.update(patch)
            for key in remove:
                current.pop(key, None)
            _atomic_json_dump(path, current)
        return current

    def _m_apply_exam(self, params):
        """把考试答题设置写入 learner（DeepSeek Key、模型、延时等）。

        考试交互（是否重考 / 已通过是否再考 / 空题是否提交）由 main.py
        内部按配置决策，原生端只需下发设置。
        """
        if self._learner is None:
            raise RuntimeError("请先调用 learner.init")
        settings = params.get("settings") or {}
        if not isinstance(settings, dict):
            raise ValueError("settings 必须是对象")
        self._learner.apply_exam_settings(settings)
        return {
            "ok": True,
            "exam_enabled": bool(getattr(self._learner, "exam_enabled", False)),
            "model": getattr(self._learner, "deepseek_model", ""),
        }

    # ── 更新检查 ──────────────────────────────────────────
    RELEASES_JSON_URL = "https://raw.githubusercontent.com/signxer/Moisten/main/releases.json"
    NATIVE_RELEASES_URL = "https://api.github.com/repos/signxer/Moisten/releases?per_page=10"
    GH_PROXY_PREFIXES = ("https://v4.gh-proxy.org/", "https://gh-proxy.org/")

    @staticmethod
    def _ver_tuple(v):
        parts = []
        for p in str(v).replace("-", ".").split("."):
            parts.append(int(p) if p.isdigit() else 0)
        return tuple(parts)

    def _fetch_update_manifest(self):
        """拉取更新清单：urllib 优先，失败退回系统 curl（与主线同策略）。"""
        candidates = [pre + self.RELEASES_JSON_URL
                      for pre in self.GH_PROXY_PREFIXES]
        candidates.append(self.RELEASES_JSON_URL)

        import urllib.request
        best, best_ver = None, ()
        for url in candidates:
            data = None
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Moisten"})
                with urllib.request.urlopen(req, timeout=8) as resp:
                    data = json.loads(resp.read().decode())
            except Exception:
                data = self._curl_json(url)
            if not isinstance(data, dict):
                continue
            ver = self._ver_tuple(str(data.get("tag", "")).lstrip("v"))
            if best is None or ver > best_ver:
                best, best_ver = data, ver
        return best

    @staticmethod
    def _curl_json(url):
        import subprocess
        try:
            proc = subprocess.run(
                ["/usr/bin/curl", "-q", "-fsSL", "--max-time", "10", "--proto", "=https",
                 "-H", "Cache-Control: no-cache", "-A", "Moisten", url],
                capture_output=True, text=True, timeout=15)
        except Exception:
            return None
        if proc.returncode != 0 or not proc.stdout:
            return None
        try:
            return json.loads(proc.stdout)
        except Exception:
            return None

    def _current_version(self) -> str:
        return self._m_version({}).get("version", "dev")

    def _m_native_update(self, current):
        """Resolve the newest complete native ZIP, even if one GitHub endpoint is stale."""
        from concurrent.futures import ThreadPoolExecutor

        candidates = []
        endpoints = (self.RELEASES_JSON_URL, "https://signxer.github.io/Moisten/releases.json",
                     self.NATIVE_RELEASES_URL)
        with ThreadPoolExecutor(max_workers=len(endpoints)) as pool:
            manifest, pages, releases = pool.map(self._curl_json, endpoints)
        for source in (manifest, pages):
            if not isinstance(source, dict) or not isinstance(source.get("assets"), list):
                continue
            for asset in source["assets"]:
                if isinstance(asset, dict) and asset.get("name") == "native-macOS-zip":
                    candidates.append((source.get("tag"), source.get("notes"), asset.get("file"),
                                       asset.get("sha256"), asset.get("size")))
        for release in releases if isinstance(releases, list) else ():
            if not isinstance(release, dict) or release.get("draft") or release.get("prerelease"):
                continue
            for asset in release.get("assets") or []:
                if isinstance(asset, dict) and asset.get("state", "uploaded") == "uploaded":
                    candidates.append((release.get("tag_name"), release.get("body"), asset.get("name"),
                                       str(asset.get("digest")).removeprefix("sha256:"), asset.get("size")))

        for tag, notes, filename, digest, size in sorted(
                candidates, key=lambda item: self._ver_tuple(str(item[0]).split("v")[-1]), reverse=True):
            match = re.fullmatch(r"(?:native-)?v(\d+(?:\.\d+){1,2})", str(tag))
            if not match or filename != f"Moisten-{match.group(1)}-native-macOS.zip":
                continue
            if not isinstance(size, int) or size <= 0 or not re.fullmatch("[a-f0-9]{64}", str(digest)):
                continue
            version = match.group(1)
            url = f"https://github.com/signxer/Moisten/releases/download/{tag}/{filename}"
            return {"current": current, "latest": version, "notes": notes or "",
                    "needs_update": self._ver_tuple(version) > self._ver_tuple(current),
                    "assets": [{"name": "macOS-zip", "url": url, "sha256": digest, "size": size}]}
        raise RuntimeError("未获取到可验证的原生更新包，请重试或前往下载页")

    def _m_update_check(self, params):
        """检查更新。

        区分"检查失败"与"已是最新" —— 拉不到清单必须报错，
        不能谎报最新（主线曾因此一直显示"已是最新版本"）。
        """
        current = self._current_version()
        if params.get("channel") == "native":
            return self._m_native_update(str(params.get("current") or current))
        manifest = self._fetch_update_manifest()
        if not manifest:
            raise RuntimeError("无法获取更新清单（网络不可达或镜像均失败）")

        tag = str(manifest.get("tag", ""))
        latest = tag.lstrip("v")
        assets = []
        for a in manifest.get("assets") or []:
            name = a.get("name", "")
            fname = a.get("file", "")
            if fname:
                assets.append({
                    "name": name,
                    "file": fname,
                    "url": f"https://github.com/signxer/Moisten/releases/download/{tag}/{fname}",
                })
        needs = bool(latest) and self._ver_tuple(latest) > self._ver_tuple(current)
        return {
            "current": current,
            "latest": latest or current,
            "needs_update": needs,
            "notes": manifest.get("notes", ""),
            "assets": assets,
        }

    def _m_learner_cancel(self, params):
        """请求中止当前学习任务（协作式：置位 stop_event）。"""
        run = self._native_run
        if run is not None:
            if params.get("run_id") not in (None, run.id):
                return {"ok": True, "cancelling": False}
            run.stop.set()
            self._runner.schedule(run.cancel_waits)
        if self._learner is not None:
            try:
                self._learner._stop_event.set()
            except Exception:
                pass
        self._cancel.set()
        return {"ok": True, "cancelling": True}

    def _m_learner_close(self, _params):
        if self._learner is not None:
            try:
                async def _do():
                    await self._learner.close()
                self._runner.run(_do(), timeout=60)
            except Exception as exc:
                self.log(f"关闭浏览器时出错: {exc}", "warning")
        self._learner = None
        return {"ok": True}


def main():
    protocol_out = sys.stdout
    sys.stdout = sys.stderr
    bridge = EngineBridge(stdout=protocol_out)
    bridge.log("引擎已启动", "info")
    bridge.serve()


if __name__ == "__main__":
    main()
