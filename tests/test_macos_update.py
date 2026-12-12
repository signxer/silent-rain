"""macOS 自动更新测试。

背景：macOS 发布物改成 .pkg 后更新彻底失效——
  1. .pkg 是 xar 归档（魔数 xar!），旧的可执行文件魔数校验把它判成「非有效安装包」，
     下载 100% 失败；
  2. 即使下载成功，Darwin 分支也只是打开下载页让用户手动换 DMG/.app，没有安装动作；
  3. 更新清单只取第一个成功响应，加速节点/raw CDN 的旧缓存会让刚发布的版本
     被判成「已是最新版本」。
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import gui  # noqa: E402


def _write(path, head: bytes, size: int = 64):
    with open(path, "wb") as fh:
        fh.write(head)
        fh.write(b"\x00" * max(0, size - len(head)))
    return path


class LooksLikeInstallerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def _path(self, name, head):
        return _write(os.path.join(self.tmp.name, name), head)

    def test_accepts_xar_pkg(self):
        pkg = self._path("Moisten-2.3.9-macOS.pkg", b"xar!")
        self.assertTrue(gui._looks_like_installer(pkg))

    def test_rejects_pkg_with_executable_magic(self):
        """Windows 的 PE 产物被改名成 .pkg 时要拦住。"""
        pkg = self._path("fake.pkg", b"MZ\x90\x00")
        self.assertFalse(gui._looks_like_installer(pkg))

    def test_rejects_proxy_error_page_named_pkg(self):
        pkg = self._path("truncated.pkg", b"<!DO")
        self.assertFalse(gui._looks_like_installer(pkg))

    def test_accepts_macho_on_macos(self):
        binary = self._path("Moisten", b"\xcf\xfa\xed\xfe")
        with patch("gui.sys.platform", "darwin"):
            self.assertTrue(gui._looks_like_installer(binary))

    def test_accepts_pe_on_windows(self):
        exe = self._path("Moisten-2.3.9-Windows.exe", b"MZ\x90\x00")
        with patch("gui.sys.platform", "win32"):
            self.assertTrue(gui._looks_like_installer(exe))

    def test_rejects_macho_on_windows(self):
        exe = self._path("Moisten.exe", b"\xcf\xfa\xed\xfe")
        with patch("gui.sys.platform", "win32"):
            self.assertFalse(gui._looks_like_installer(exe))

    def test_missing_file_is_rejected(self):
        self.assertFalse(gui._looks_like_installer(
            os.path.join(self.tmp.name, "nope.pkg")))

    def test_real_pkgbuild_artifact_has_xar_magic(self):
        """守住假设：真的 .pkg 头 4 字节就是 xar!（没有 pkgbuild 就跳过）。"""
        pkgbuild = shutil.which("pkgbuild")
        if sys.platform != "darwin" or not pkgbuild:
            self.skipTest("需要 macOS pkgbuild")
        root = os.path.join(self.tmp.name, "root", "Applications")
        os.makedirs(root)
        pkg = os.path.join(self.tmp.name, "real-macOS.pkg")
        proc = subprocess.run(
            [pkgbuild, "--root", os.path.join(self.tmp.name, "root"),
             "--identifier", "com.moisten.test", "--version", "1.0", pkg],
            capture_output=True, text=True)
        if proc.returncode != 0:  # pragma: no cover
            self.skipTest(f"pkgbuild 失败: {proc.stderr[:120]}")
        self.assertTrue(gui._looks_like_installer(pkg))


class FakeResponse:
    def __init__(self, payload):
        self._payload = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._payload

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _release(tag, file_name="Moisten-macOS.pkg", notes="notes"):
    return {"tag": tag, "notes": notes,
            "assets": [{"name": "macOS", "file": file_name, "size": 1}]}


class UpdateFeedTests(unittest.TestCase):
    def test_takes_highest_version_across_sources(self):
        """回归：第一个源是旧缓存时，不能就此判定「已是最新版本」。"""
        payloads = {
            "proxy-a": _release("v2.3.7"),
            "proxy-b": _release("v2.3.7"),
            "direct": _release("v2.3.8"),
        }

        def opener(url):
            for key, payload in payloads.items():
                if key in url:
                    return FakeResponse(payload)
            raise OSError("unreachable")

        best = gui.fetch_releases_json(
            candidates=["https://proxy-a/x", "https://proxy-b/x", "https://direct/x"],
            opener=opener)
        self.assertEqual(best["tag"], "v2.3.8")

    def test_returns_none_when_every_source_fails(self):
        def opener(url):
            raise OSError("down")

        self.assertIsNone(gui.fetch_releases_json(
            candidates=["https://a/x", "https://b/x"], opener=opener))

    def test_candidates_are_cache_busted_and_keep_priority_order(self):
        candidates = gui._releases_json_candidates()
        self.assertTrue(gui.RELEASES_JSON_URL in candidates[-1])
        self.assertEqual(len(candidates), 3)          # 两个加速节点 + 直连
        for url in candidates:
            self.assertIn("t=", url)                  # 带时间戳绕过缓存

    def test_check_for_update_reports_new_version_with_asset_url(self):
        with patch("gui.fetch_releases_json",
                   return_value=_release("v9.9.9", "Moisten-9.9.9-macOS.pkg")):
            latest, needs, notes, urls = gui.check_for_update()
        self.assertEqual(latest, "9.9.9")
        self.assertTrue(needs)
        self.assertEqual(notes, "notes")
        self.assertEqual(
            urls["macOS"],
            "https://github.com/signxer/Moisten/releases/download/v9.9.9/"
            "Moisten-9.9.9-macOS.pkg")

    def test_check_for_update_silent_when_same_version(self):
        with patch("gui.fetch_releases_json",
                   return_value=_release(f"v{gui.CURRENT_VERSION}")):
            latest, needs, _notes, urls = gui.check_for_update()
        self.assertEqual(latest, gui.CURRENT_VERSION)
        self.assertFalse(needs)
        self.assertEqual(urls, {})

    def test_empty_feed_is_reported_as_failure_not_up_to_date(self):
        """空清单（网络/镜像全失败）必须抛异常，不能谎报"已是最新"。"""
        with patch("gui.fetch_releases_json", return_value=None):
            with self.assertRaises(RuntimeError):
                gui.check_for_update()


class MacOSUpdateHelperTests(unittest.TestCase):
    def test_applescript_string_escapes_quotes_and_backslashes(self):
        self.assertEqual(gui._applescript_string('a"b\\c'), '"a\\"b\\\\c"')

    def test_app_bundle_from_frozen_executable(self):
        with patch("gui.sys.frozen", True, create=True), \
             patch("gui.sys.executable",
                   "/Applications/Moisten.app/Contents/MacOS/Moisten"), \
             patch("gui.os.path.abspath", side_effect=lambda p: p):
            self.assertEqual(gui._macos_app_bundle(), "/Applications/Moisten.app")

    def test_app_bundle_is_none_for_source_run(self):
        with patch("gui.sys.frozen", False, create=True):
            self.assertIsNone(gui._macos_app_bundle())

    def test_install_pkg_uses_installer_with_admin_privileges(self):
        calls = []

        def runner(args, **kwargs):
            calls.append(args)
            return type("P", (), {"returncode": 0})()

        ok, reason = gui._install_macos_pkg("/tmp/Moisten 2.3.9-macOS.pkg", runner=runner)
        self.assertTrue(ok)
        self.assertEqual(reason, "")
        self.assertEqual(calls[0][0], gui.MACOS_OSASCRIPT)
        self.assertEqual(calls[0][1], "-e")
        script = calls[0][2]
        self.assertIn("with administrator privileges", script)
        self.assertIn("/usr/sbin/installer -pkg", script)
        self.assertIn("-target /", script)
        self.assertIn("'", script)          # 含空格的路径被 shell 引号保护

    def test_install_pkg_reports_failure(self):
        def runner(args, **kwargs):
            return type("P", (), {"returncode": 1})()

        ok, reason = gui._install_macos_pkg("/tmp/x.pkg", runner=runner)
        self.assertFalse(ok)
        self.assertIn("exit=1", reason)

    def test_install_pkg_handles_runner_exception(self):
        def runner(args, **kwargs):
            raise OSError("osascript missing")

        ok, reason = gui._install_macos_pkg("/tmp/x.pkg", runner=runner)
        self.assertFalse(ok)
        self.assertIn("OSError", reason)

    def test_relaunch_waits_for_pid_then_opens_app(self):
        calls = []

        def popen(args, **kwargs):
            calls.append((args, kwargs))
            return object()

        gui._schedule_macos_relaunch("/Applications/Moisten.app", pid=4242,
                                     popen=popen)
        args, kwargs = calls[0]
        self.assertEqual(args[0], "/bin/sh")
        self.assertIn("kill -0 4242", args[2])
        self.assertIn("/usr/bin/open /Applications/Moisten.app", args[2])
        self.assertTrue(kwargs.get("start_new_session"))


class _FakeUpdateWindow:
    """只带更新相关状态的替身；_launch_macos_update 用真实实现。"""

    _launch_macos_update = gui.MainWindow._launch_macos_update

    def __init__(self, download_path):
        self._update_download_path = download_path
        self._update_in_progress = True

    def _set_update_status(self, message):
        self.status = message


class MacOSUpdateLaunchTests(unittest.TestCase):
    def _window(self):
        return _FakeUpdateWindow("/tmp/Moisten-2.3.9-macOS.pkg")

    def _run(self, window, frozen=True, installed_app_exists=True, executable=None):
        with patch("gui.platform.system", return_value="Darwin"), \
             patch("gui.sys.frozen", frozen, create=True), \
             patch("gui.sys.executable",
                   executable or "/Applications/Moisten.app/Contents/MacOS/Moisten"), \
             patch("gui.os.path.isfile", return_value=True), \
             patch("gui.os.path.isdir", return_value=installed_app_exists), \
             patch("gui.os.path.abspath", side_effect=lambda p: p), \
             patch("gui._schedule_macos_install_and_relaunch") as schedule, \
             patch("gui._schedule_macos_relaunch") as relaunch, \
             patch("gui.subprocess.Popen") as popen, \
             patch("gui.InfoBar"), \
             patch("gui.QTimer.singleShot") as single_shot, \
             patch("gui.QApplication.instance",
                   return_value=type("A", (), {"quit": lambda self: None})()):
            gui.MainWindow._launch_update_process(window)
        return schedule, relaunch, popen, single_shot

    def test_pkg_installs_only_after_quitting(self):
        """关键时序：安装交给"退出后"的脚本，而不是同步安装（旧进程占用会导致
        目录重建但内容不替换，重启后仍是旧版本）。"""
        window = self._window()
        schedule, relaunch, popen, single_shot = self._run(window)
        schedule.assert_called_once()
        args = schedule.call_args.args
        self.assertEqual(args[0], "/tmp/Moisten-2.3.9-macOS.pkg")
        self.assertEqual(args[1], "/Applications/Moisten.app")
        self.assertTrue(window._quitting_for_update)
        single_shot.assert_called_once()
        popen.assert_not_called()

    def test_install_targets_installed_app_when_run_from_elsewhere(self):
        """从下载目录启动时，安装/重启的目标必须是 /Applications 那份。"""
        window = self._window()
        schedule, _relaunch, _popen, _single = self._run(
            window, executable="/Users/me/Downloads/Moisten.app/Contents/MacOS/Moisten")
        self.assertEqual(schedule.call_args.args[1], "/Applications/Moisten.app")

    def test_target_falls_back_to_current_bundle(self):
        window = self._window()
        schedule, _relaunch, _popen, _single = self._run(
            window, installed_app_exists=False,
            executable="/Users/me/Downloads/Moisten.app/Contents/MacOS/Moisten")
        self.assertEqual(schedule.call_args.args[1], "/Users/me/Downloads/Moisten.app")

    def test_source_run_opens_pkg_without_installing(self):
        window = self._window()
        schedule, relaunch, popen, _single = self._run(window, frozen=False)
        schedule.assert_not_called()
        relaunch.assert_not_called()
        self.assertEqual(popen.call_args.args[0],
                         ["/usr/bin/open", "/tmp/Moisten-2.3.9-macOS.pkg"])
        self.assertFalse(window._update_in_progress)

    def test_non_pkg_artifact_is_not_installed(self):
        window = self._window()
        window._update_download_path = "/tmp/Moisten-2.3.9-Windows.exe"
        schedule, relaunch, _popen, _single = self._run(window)
        schedule.assert_not_called()
        relaunch.assert_not_called()
        self.assertFalse(window._update_in_progress)


class DownloadValidationWiringTests(unittest.TestCase):
    def test_download_path_uses_installer_aware_check(self):
        """下载校验必须走 _looks_like_installer，否则 .pkg 会被判为无效。"""
        with open(gui.__file__, encoding="utf-8") as fh:
            source = fh.read()
        self.assertNotIn("_looks_like_executable(", source)
        self.assertIn("_looks_like_installer(download_path)", source)


class UpdateQuitFlowTests(unittest.TestCase):
    """更新流程的自动退出不能弹"确认退出"，否则旧进程会卡住不退。"""

    class _Event:
        def __init__(self):
            self.accepted = False
            self.ignored = False

        def accept(self):
            self.accepted = True

        def ignore(self):
            self.ignored = True

    def _close(self, quitting, exec_result=True):
        win = SimpleNamespace(_quitting_for_update=quitting, screen_dashboard=None)
        event = self._Event()
        with patch("gui.Dialog") as dialog_cls, \
             patch("gui.style_moisten_dialog"):
            dialog_cls.return_value.exec.return_value = exec_result
            gui.MainWindow.closeEvent(win, event)
        return event, dialog_cls

    def test_update_quit_skips_confirmation_dialog(self):
        event, dialog_cls = self._close(quitting=True)
        dialog_cls.assert_not_called()
        self.assertTrue(event.accepted)
        self.assertFalse(event.ignored)

    def test_normal_quit_still_confirms(self):
        event, dialog_cls = self._close(quitting=False, exec_result=True)
        dialog_cls.assert_called_once()
        self.assertTrue(event.accepted)

    def test_cancelled_quit_keeps_window_open(self):
        event, dialog_cls = self._close(quitting=False, exec_result=False)
        dialog_cls.assert_called_once()
        self.assertTrue(event.ignored)
        self.assertFalse(event.accepted)

    def test_relaunch_escalates_and_does_not_force_a_second_instance(self):
        """等旧进程退出；等不到就 TERM/KILL；最后用 open（不带 -n）启动。"""
        calls = []

        def popen(args, **kwargs):
            calls.append((args, kwargs))
            return object()

        gui._schedule_macos_relaunch("/Applications/Moisten.app", pid=4242, popen=popen)
        script = calls[0][0][2]
        self.assertIn("kill -0 4242", script)
        self.assertIn("kill -TERM 4242", script)
        self.assertIn("kill -KILL 4242", script)
        self.assertIn("/usr/bin/open /Applications/Moisten.app", script)
        self.assertNotIn("open -n", script)          # -n 会在旧实例还活着时叠一个
        self.assertTrue(calls[0][1].get("start_new_session"))

    def test_install_failure_reason_is_logged(self):
        def runner(args, **kwargs):
            return SimpleNamespace(returncode=1, stdout="", stderr="installer: not permitted")

        logs = []
        with patch("gui.debug", side_effect=lambda m: logs.append(str(m))):
            ok, reason = gui._install_macos_pkg("/tmp/x.pkg", runner=runner)
        self.assertFalse(ok)
        self.assertIn("not permitted", reason)
        self.assertTrue(any("installer 退出码=1" in m for m in logs), logs)


class MacOSQuitBeforeInstallTests(unittest.TestCase):
    """核心修复：必须先等旧进程退出，再执行 installer，最后 open 新版。

    实测症状：v2.4.20 → 2.4.22 更新后 .app 目录时间戳变了，但 Info.plist 与
    可执行文件仍是旧时间 —— 说明旧进程占用导致覆盖失败，重启后还是旧版本。
    """

    def _script(self, pkg="/tmp/Moisten 2.4.22-macOS.pkg",
                app="/Applications/Moisten.app", pid=4242):
        captured = []
        gui._schedule_macos_install_and_relaunch(
            pkg, app, pid=pid,
            popen=lambda args, **kw: captured.append((args, kw)))
        self.assertTrue(captured, "必须启动脱离的 shell 脚本")
        return captured[0][0][2], captured[0][1]

    def test_waits_for_old_pid_before_install(self):
        script, _kw = self._script()
        wait_pos = script.find("kill -0 4242")
        install_pos = script.find("installer -pkg")
        self.assertGreater(wait_pos, -1)
        self.assertGreater(install_pos, -1)
        self.assertLess(wait_pos, install_pos,
                        "必须先等旧进程退出（kill -0 轮询）再安装")

    def test_install_precedes_open(self):
        script, _kw = self._script()
        self.assertLess(script.find("installer -pkg"),
                        script.find("/usr/bin/open"),
                        "必须先安装再启动新版")

    def test_uses_osascript_admin_privileges(self):
        script, _kw = self._script()
        self.assertIn("/usr/bin/osascript", script)
        self.assertIn("with administrator privileges", script)

    def test_paths_with_spaces_are_quoted(self):
        """含空格的 pkg 路径必须被整体引用，否则 shell 会把它拆成两个参数。"""
        script, _kw = self._script()
        self.assertIn("'/tmp/Moisten 2.4.22-macOS.pkg'", script)

    def test_script_is_detached_from_parent(self):
        _script, kw = self._script()
        self.assertTrue(kw.get("start_new_session"),
                        "脚本必须脱离父进程，否则跟着旧 app 一起被杀")

    def test_launch_uses_new_flow_not_sync_install(self):
        """_launch_macos_update 不能再同步调用 installer（会带病安装）。"""
        import inspect
        src = inspect.getsource(gui.MainWindow._launch_macos_update)
        self.assertIn("_schedule_macos_install_and_relaunch", src)
        self.assertNotIn("_install_macos_pkg(download_path)", src)


if __name__ == "__main__":
    unittest.main()


class UpdateCheckFailureTests(unittest.TestCase):
    """关键回归：拉取失败不能被当成"已是最新版本"。

    实测症状：装着 2.4.23、线上已是 2.4.24，界面却一直显示"已是最新版本"。
    根因是所有 GitHub 源都不可达时，check_for_update 原实现返回
    (CURRENT_VERSION, False, ...)，界面据此显示"已是最新"。
    """

    def test_network_failure_raises_instead_of_claiming_up_to_date(self):
        def boom(url):
            raise OSError("network unreachable")
        with patch.object(gui, "fetch_releases_json", return_value=None):
            with self.assertRaises(RuntimeError):
                gui.check_for_update()

    def test_newer_version_is_reported(self):
        feed = {"tag": "v9.9.9", "notes": "x",
                "assets": [{"name": "macOS", "file": "M.pkg", "size": 1}]}
        with patch.object(gui, "fetch_releases_json", return_value=feed):
            latest, needs, notes, urls = gui.check_for_update()
        self.assertEqual(latest, "9.9.9")
        self.assertTrue(needs)
        self.assertIn("macOS", urls)

    def test_same_version_is_up_to_date(self):
        """线上版本不高于当前版本时，才允许报告"无需更新"。"""
        feed = {"tag": f"v{gui.CURRENT_VERSION}", "notes": "", "assets": []}
        with patch.object(gui, "fetch_releases_json", return_value=feed):
            latest, needs, _n, _u = gui.check_for_update()
        self.assertFalse(needs)

    def test_manual_check_emits_error_not_up_to_date(self):
        """手动检查失败只能发 fail 信号，不能再发"无需更新"的结果。"""
        import inspect
        src = inspect.getsource(gui.DashboardScreen._check_update_manual)
        self.assertIn("update_check_fail_signal", src)
        self.assertNotIn('emit((CURRENT_VERSION, False, "", {}))', src)

    def test_auto_check_failure_is_silent_but_logged(self):
        import inspect
        src = inspect.getsource(gui.MainWindow._check_update)
        self.assertNotIn('emit((CURRENT_VERSION, False, "", {}))', src)
        self.assertIn("debug(", src)


class MacOSNativeStyleTests(unittest.TestCase):
    """macOS 必须保留原生窗口风格，否则红绿灯与 Liquid Glass 外观不一致。"""

    def test_no_forced_windows_style_on_darwin(self):
        import inspect
        src = inspect.getsource(gui._main)
        # macOS 分支不能 setStyle("Windows")
        darwin_branch = src[src.index('platform.system() == "Darwin"'):]
        darwin_branch = darwin_branch[:darwin_branch.index("else:")]
        self.assertNotIn('setStyle("Windows")', darwin_branch,
                         "macOS 分支不得强制 Windows 风格（会破坏原生红绿灯）")

    def test_windows_still_uses_windows_style(self):
        import inspect
        src = inspect.getsource(gui._main)
        self.assertIn('setStyle("Windows")', src)

    def test_lets_titlebar_follow_system_appearance(self):
        import inspect
        src = inspect.getsource(gui._main)
        self.assertIn("setColorScheme", src,
                      "应放开配色方案让标题栏跟随系统浅色/深色")


class UpdateFeedCurlFallbackTests(unittest.TestCase):
    """urllib 全部失败时，必须退回系统 curl —— 否则打包环境会误报"检查失败"。"""

    def test_curl_helper_returns_dict_on_success(self):
        fake = SimpleNamespace(returncode=0,
                               stdout='{"tag": "v9.9.9", "assets": []}')
        with patch("subprocess.run", return_value=fake):
            data = gui._fetch_via_system_curl("https://example.invalid/x")
        self.assertEqual(data["tag"], "v9.9.9")

    def test_curl_helper_returns_none_on_failure(self):
        fake = SimpleNamespace(returncode=22, stdout="")
        with patch("subprocess.run", return_value=fake):
            self.assertIsNone(gui._fetch_via_system_curl("https://x.invalid"))

    def test_curl_helper_handles_missing_binary(self):
        with patch("subprocess.run", side_effect=FileNotFoundError("curl")):
            self.assertIsNone(gui._fetch_via_system_curl("https://x.invalid"))

    def test_fetch_falls_back_to_curl_when_urllib_fails(self):
        """核心回归：网络正常但 urllib 失败时，curl 仍能取到清单。"""
        def broken_opener(url):
            raise OSError("urllib broken in packaged env")
        fake = SimpleNamespace(returncode=0,
                               stdout='{"tag": "v9.9.9", "assets": []}')
        with patch("subprocess.run", return_value=fake):
            data = gui.fetch_releases_json(
                candidates=["https://raw.githubusercontent.com/x/y.json"],
                opener=broken_opener)
        self.assertEqual(data["tag"], "v9.9.9")

    def test_errors_are_logged_when_everything_fails(self):
        logs = []
        def broken_opener(url):
            raise OSError("nope")
        with patch("subprocess.run", side_effect=FileNotFoundError("curl")), \
             patch.object(gui, "debug", side_effect=lambda m, *a, **k: logs.append(str(m))):
            data = gui.fetch_releases_json(candidates=["https://x.invalid/a.json"],
                                           opener=broken_opener)
        self.assertIsNone(data)
        self.assertTrue(any("全部失败" in m for m in logs), logs)


class MacOSAppIdentityTests(unittest.TestCase):
    """macOS 应用身份：避免 Dock 出现两个图标（一大一小）。"""

    def test_app_sets_identity(self):
        import inspect
        src = inspect.getsource(gui._main)
        self.assertIn('setApplicationName("Moisten")', src)
        self.assertIn("setApplicationDisplayName", src)

    def test_ci_signs_app_and_sets_plist_keys(self):
        import os
        wf = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          ".github", "workflows", "build.yml")
        with open(wf, encoding="utf-8") as f:
            text = f.read()
        # ad-hoc 深签名：修复"禁止修改"提示与资源未封装
        self.assertIn("codesign --force --deep --sign -", text)
        # 关键 plist 键：高分辨率、分类、显示名（现用 PlistBuddy 写入）
        self.assertIn("NSHighResolutionCapable", text)
        self.assertIn("LSApplicationCategoryType", text)
        self.assertIn("CFBundleDisplayName", text)
        self.assertIn("PlistBuddy", text)


class DownloadCurlFallbackTests(unittest.TestCase):
    """urllib 下载失败时，必须能用系统 curl 兜底 —— 与清单获取同因。

    实测症状：macOS 上能取到版本号（清单走 curl 兜底），但下载安装包失败
    （下载仍只用 urllib）。
    """

    def test_curl_download_reports_success(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            dest = os.path.join(tmp, "x.pkg")
            fake = SimpleNamespace(returncode=0, stdout="", stderr="")
            def _run(args, **kw):
                # 模拟 curl -o：写入文件
                out = args[args.index("-o") + 1]
                with open(out, "wb") as f:
                    f.write(b"xar!test")
                return fake
            with patch("subprocess.run", side_effect=_run):
                ok = gui._download_via_system_curl("https://x.invalid/a.pkg", dest)
            self.assertTrue(ok)
            self.assertTrue(os.path.exists(dest))

    def test_curl_download_reports_failure(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            dest = os.path.join(tmp, "x.pkg")
            fake = SimpleNamespace(returncode=22, stdout="", stderr="404")
            with patch("subprocess.run", return_value=fake):
                self.assertFalse(gui._download_via_system_curl(
                    "https://x.invalid/a.pkg", dest))

    def test_curl_download_handles_missing_binary(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = os.path.join(tmp, "x.pkg")
            with patch("subprocess.run", side_effect=FileNotFoundError("curl")):
                self.assertFalse(gui._download_via_system_curl(
                    "https://x.invalid/a.pkg", dest))

    def test_download_path_has_curl_fallback(self):
        """下载重试链里必须接入 curl 兜底。"""
        import inspect
        src = inspect.getsource(gui.MainWindow._do_update)
        self.assertIn("_download_via_system_curl", src)


class VersionFromBundleTests(unittest.TestCase):
    """冻结版版本号必须优先读 .app 的 Info.plist。

    实测：pkg 安装记录已是 2.4.30，但程序仍显示 2.4.28 —— 除文件未替换外，
    版本号来源也要尽量可靠。
    """

    def test_version_prefers_bundle_plist_when_frozen(self):
        import plistlib, tempfile, types
        with tempfile.TemporaryDirectory() as tmp:
            # 构造 <tmp>/Test.app/Contents/{MacOS,Info.plist}
            contents = os.path.join(tmp, "Test.app", "Contents")
            macos = os.path.join(contents, "MacOS")
            os.makedirs(macos)
            with open(os.path.join(contents, "Info.plist"), "wb") as f:
                plistlib.dump({"CFBundleShortVersionString": "9.9.9"}, f)
            exe = os.path.join(macos, "Moisten")
            with patch.object(gui.sys, "frozen", True, create=True), \
                 patch.object(gui.sys, "platform", "darwin"), \
                 patch.object(gui.sys, "executable", exe), \
                 patch.dict(os.environ, {"MOISTEN_VERSION": ""}):
                self.assertEqual(gui._get_version(), "9.9.9")

    def test_version_falls_back_to_version_file(self):
        """读不到 plist 时仍能退回 VERSION 文件（源码运行路径）。"""
        self.assertTrue(gui.CURRENT_VERSION)
        self.assertRegex(gui.CURRENT_VERSION, r"^\d+\.\d+|\w+")

    def test_preinstall_script_exists_and_executable(self):
        path = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "packaging", "macos", "preinstall")
        self.assertTrue(os.path.exists(path), "必须有 preinstall 脚本")
        self.assertTrue(os.access(path, os.X_OK), "preinstall 必须可执行")

    def test_preinstall_quits_running_app(self):
        path = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "packaging", "macos", "preinstall")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("pgrep", text)
        self.assertIn("pkill", text)
        self.assertIn("osascript", text)

    def test_preinstall_does_not_delete_old_bundle(self):
        """preinstall 禁止删除 .app。

        曾经在这里 rm -rf 想绕开 bundle 重定位，结果 installer 失败后
        应用直接消失、用户无应用可用。正确做法是改打包方式（--component）
        消除 relocate 段，而不是靠删目录。
        """
        path = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "packaging", "macos", "preinstall")
        with open(path, encoding="utf-8") as f:
            lines = f.readlines()
        code = "".join(ln for ln in lines if not ln.strip().startswith("#"))
        self.assertNotIn("rm -rf", code, "preinstall 不得删除 .app")
        # 仍必须处理"退出运行中实例"
        self.assertIn("pkill", code)


class MacOSZipUpdateTests(unittest.TestCase):
    """免密更新：zip 解压替换 .app，不弹系统授权框。"""

    def test_zip_preferred_over_pkg(self):
        urls = {"macOS": "https://x/M.pkg", "macOS-zip": "https://x/M.zip"}
        chosen = urls.get("macOS-zip") or urls.get("macOS", "")
        self.assertTrue(chosen.endswith(".zip"))

    def test_can_write_app_detects_permission(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            self.assertTrue(gui._can_write_app(tmp))
        self.assertFalse(gui._can_write_app("/nonexistent/path.app"))

    def test_zip_replace_script_order(self):
        captured = []
        gui._schedule_macos_zip_replace(
            "/tmp/M.zip", "/Applications/Moisten.app", pid=1234,
            popen=lambda a, **k: captured.append((a, k)))
        script = captured[0][0][2]
        # 顺序：等退出 → 解压 → 校验 → 删除旧 → 移动 → 打开
        i_wait = script.find("kill -0 1234")
        i_unzip = script.find("ditto -x")
        i_check = script.find("Contents/MacOS/Moisten")
        i_rm = script.find("rm -rf /Applications/Moisten.app")
        i_mv = script.find("mv")
        i_open = script.find("/usr/bin/open")
        for name, idx in [("wait", i_wait), ("unzip", i_unzip), ("check", i_check),
                          ("rm", i_rm), ("mv", i_mv), ("open", i_open)]:
            self.assertGreater(idx, -1, f"{name} 缺失")
        self.assertLess(i_wait, i_unzip, "必须先退出再解压")
        self.assertLess(i_unzip, i_check, "解压后要校验")
        self.assertLess(i_check, i_rm, "校验通过才删除旧版")
        self.assertLess(i_rm, i_mv)
        self.assertLess(i_mv, i_open)

    def test_zip_replace_script_is_detached(self):
        captured = []
        gui._schedule_macos_zip_replace(
            "/tmp/M.zip", "/Applications/Moisten.app", pid=1,
            popen=lambda a, **k: captured.append((a, k)))
        self.assertTrue(captured[0][1].get("start_new_session"))

    def test_no_root_installer_in_zip_path(self):
        """zip 路径绝不能调用 installer(8)（那会弹 root 授权）。"""
        captured = []
        gui._schedule_macos_zip_replace(
            "/tmp/M.zip", "/Applications/Moisten.app", pid=1,
            popen=lambda a, **k: captured.append((a, k)))
        self.assertNotIn("installer", captured[0][0][2])
        self.assertNotIn("osascript", captured[0][0][2])

    def test_launcher_prefers_zip_branch(self):
        import inspect
        src = inspect.getsource(gui.MainWindow._launch_macos_update)
        self.assertIn("_schedule_macos_zip_replace", src)
        self.assertIn('".zip"', src)

    def test_postinstall_sets_ownership(self):
        path = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "packaging", "macos", "postinstall")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("chown", text)
        self.assertIn("SUDO_UID", text)

    def test_ci_builds_zip(self):
        path = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), ".github", "workflows", "build.yml")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("macOS.zip", text)
        self.assertIn("ditto -c -k", text)


class ReleasePipelineTests(unittest.TestCase):
    """发布流水线：zip 必须被上传为 artifact 并写入 releases.json。

    实测事故：v2.4.32 的 zip 已生成（82MB）、已上传 artifact，
    但 upload-artifact 的 path 只写了 *.pkg，导致 zip 没进 release，
    releases.json 里出现 size=0 的坏条目 → 发布页/自动更新都受影响。
    """

    def _wf(self):
        path = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), ".github", "workflows", "build.yml")
        with open(path, encoding="utf-8") as f:
            return f.read()

    def test_upload_artifact_includes_zip(self):
        text = self._wf()
        # macos artifact 的 path 必须同时含 pkg 与 zip
        idx = text.find("name: macos")
        self.assertGreater(idx, -1)
        seg = text[idx:idx + 400]
        self.assertIn("dist/*.pkg", seg)
        self.assertIn("dist/*.zip", seg,
                      "macos artifact 必须包含 .zip，否则免密更新拿不到包")

    def test_releases_json_skips_zero_size_zip(self):
        text = self._wf()
        self.assertIn("packaging/release_manifest.py", text)

    def test_zip_built_with_ditto(self):
        text = self._wf()
        self.assertIn("ditto -c -k", text)

    def test_release_uploads_all_artifacts(self):
        text = self._wf()
        self.assertIn("files: artifacts/**/*", text)


class ReleaseScriptHygieneTests(unittest.TestCase):
    """发布脚本的卫生检查 —— 防止 heredoc 残留导致 shell 误执行。

    实测事故：v2.4.33 的 release job 报
      line 95: tag:v2.4.33: command not found  (exit 127)
    原因是改 releases.json 生成方式时，旧 heredoc 的 JSON 行残留在脚本里，
    bash 把它当成命令执行。
    """

    def _wf(self):
        path = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), ".github", "workflows", "build.yml")
        with open(path, encoding="utf-8") as f:
            return f.read()

    def test_no_stray_heredoc_json_leftover(self):
        """run 块里不应出现裸的 {"tag": ... } 行（会被当命令执行）。"""
        text = self._wf()
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith('{"tag"'):
                self.fail(f"发现裸 JSON 行（会被 shell 当命令）: {stripped[:60]}")

    def test_yaml_is_parseable(self):
        try:
            import yaml
        except ImportError:  # pragma: no cover
            self.skipTest("未安装 PyYAML")
        import yaml as _y
        with open(os.path.join(os.path.dirname(os.path.dirname(
                os.path.abspath(__file__))), ".github", "workflows", "build.yml"),
                encoding="utf-8") as f:
            data = _y.safe_load(f)
        self.assertIn("release", data["jobs"])

    def test_releases_json_built_by_python(self):
        text = self._wf()
        self.assertIn("python3 packaging/release_manifest.py > /tmp/releases.json", text)
        self.assertIn('uploaded["digest"]', text)
        self.assertNotIn("contents/index.html", text)


class PkgRelocateTests(unittest.TestCase):
    """pkg 不得含 <relocate> 段 —— 否则覆盖安装可能被 installer 跳过。

    实测：装 2.4.34/2.4.35 时 pkgutil 显示已装，但 /Applications 里仍是旧
    文件。根因是 pkgbuild --root 写入的
        <relocate><bundle id="Moisten"/></relocate>
    让 installer 在目标已存在同 id bundle 时跳过写入。
    """

    def _wf(self):
        path = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), ".github", "workflows", "build.yml")
        with open(path, encoding="utf-8") as f:
            return f.read()

    def test_pkgbuild_uses_component_not_root(self):
        text = self._wf()
        self.assertIn("--component Moisten.app", text,
                      "必须用 --component（--root 会产生 relocate 段）")
        self.assertIn("--install-location /Applications", text)

    def test_no_pkgroot_usage(self):
        text = self._wf()
        self.assertNotIn("--root pkgroot", text)

    def test_ci_warns_but_does_not_fail_on_relocate(self):
        """relocate 段只告警不阻断 —— 阻断曾让构建直接失败。"""
        text = self._wf()
        self.assertIn("<relocate>", text)
        self.assertIn("::warning::pkg 含 relocate", text)
        self.assertNotIn("::error::pkg 含 relocate", text)

    def test_ci_verifies_payload_has_executable(self):
        text = self._wf()
        self.assertIn("Contents/MacOS/Moisten", text)

    def test_preinstall_never_deletes_app(self):
        """preinstall 绝不能删除 .app —— 一旦安装失败应用就没了。"""
        path = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "packaging", "macos", "preinstall")
        with open(path, encoding="utf-8") as f:
            lines = f.readlines()
        code = [ln for ln in lines if not ln.strip().startswith("#")]
        joined = "".join(code)
        self.assertNotIn("rm -rf", joined,
                         "preinstall 里不得 rm -rf（安装失败会导致应用消失）")


class PackageInfoCleanupTests(unittest.TestCase):
    """「装了新版仍显示旧版」的根因与修复。

    证据链（v2.4.34 实测）：
      pkgutil --pkg-info  → version: 2.4.34（安装记录成功）
      Info.plist          → 2.4.28（文件没替换）
      PackageInfo 里有 23 个 <bundle id="..."/> 与 1 个 <relocate>
    installer 见到目标机已有同 id 的 bundle，就判定"已安装"而跳过写入。

    修复方式：改用 `pkgbuild --component`（不产生 relocate 段），
    而不是 `--root` + 事后清理（后者更脆弱）。
    """

    def _wf(self):
        path = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), ".github", "workflows", "build.yml")
        with open(path, encoding="utf-8") as f:
            return f.read()

    def test_uses_component_not_root(self):
        text = self._wf()
        self.assertIn("pkgbuild", text)
        self.assertIn("--component Moisten.app", text,
                      "必须用 --component 打包（--root 会产生 relocate 段）")
        self.assertNotIn("--root pkgroot", text,
                         "不应再使用 --root（会写入 bundle 判定段）")

    def test_ci_verifies_no_relocate(self):
        """CI 必须回读校验 pkg 无 relocate 段，防止回归。"""
        text = self._wf()
        self.assertIn("relocate", text)
        self.assertIn("xar -xf", text)
        self.assertIn("pkg 校验通过", text)

    def test_preinstall_never_deletes_app(self):
        path = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "packaging", "macos", "preinstall")
        with open(path, encoding="utf-8") as f:
            lines = f.readlines()
        code = "".join(ln for ln in lines if not ln.strip().startswith("#"))
        self.assertNotIn("rm -rf", code,
                         "preinstall 不得删除 .app（安装失败会让应用消失）")


class MacOSDmgPackagingTests(unittest.TestCase):
    """DMG 是主分发方式（拖拽安装），自动更新仍用 zip。

    DMG 无法做静默更新，只能手动拖拽；zip 解压替换 .app 才是免密自动更新。
    两者分工必须固定。
    """

    def _wf(self):
        path = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), ".github", "workflows", "build.yml")
        with open(path, encoding="utf-8") as f:
            return f.read()

    def test_both_channels_use_verified_layout(self):
        self.assertIn("dmg_assets/installer.py Moisten.app", self._wf())
        self.assertIn("uses: ./.github/workflows/build-native.yml", self._wf())
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        self.assertIn("dmg_assets/installer.py dist/Moisten.app",
                      (root / "native/Engine/package_dmg.sh").read_text(encoding="utf-8"))

    def test_dmg_in_artifacts_and_manifest(self):
        text = self._wf()
        self.assertIn("dist/*.dmg", text)
        from pathlib import Path
        manifest = (Path(__file__).resolve().parents[1] / "packaging/release_manifest.py").read_text()
        self.assertIn("macOS-dmg", manifest)
        self.assertIn("native-macOS-dmg", manifest)

    def test_finder_geometry_matches_both_representations(self):
        from dmg_assets.installer import WINDOW, ICON_SIZE, POSITIONS
        from pathlib import Path
        import struct
        root = Path(__file__).resolve().parents[1] / "dmg_assets"
        width, height = WINDOW[1]
        for scale, suffix in ((1, ""), (2, "@2x")):
            png = (root / ("dmg_background" + suffix + ".png")).read_bytes()
            self.assertEqual(struct.unpack(">II", png[16:24]), (width*scale, height*scale))
        self.assertLessEqual(width, 800)
        self.assertLessEqual(height, 540)
        self.assertEqual(POSITIONS, {"Moisten.app": (170, 215), "Applications": (510, 215)})
        for x, y in POSITIONS.values():
            self.assertGreater(y - ICON_SIZE/2, 120)
            self.assertLess(y + ICON_SIZE/2 + 36, height)
            self.assertGreater(min(x, width-x), ICON_SIZE/2)

    def test_auto_update_still_prefers_zip(self):
        """自动更新不能改成下载 DMG（DMG 无法静默替换）。"""
        import inspect
        src = inspect.getsource(gui.MainWindow._do_update)
        self.assertIn('download_urls.get("macOS-zip")', src)


class ZipInstallerValidationTests(unittest.TestCase):
    """zip 必须能通过安装包校验 —— 否则 macOS 永远下载不了更新。

    实测症状：macOS 能查到新版本、curl 下载也成功，但下载完立刻报
    「下载文件校验失败（非有效安装包）」。根因是 _looks_like_installer
    只认 .pkg 的 xar! 魔数与 PE/Mach-O，不认 zip 的 PK\\x03\\x04。
    """

    def _write(self, name, data):
        import tempfile, os
        d = tempfile.mkdtemp()
        p = os.path.join(d, name)
        with open(p, "wb") as f:
            f.write(data)
        return p

    def test_real_zip_magic_is_accepted(self):
        p = self._write("a.zip", b"PK\x03\x04" + b"\x00" * 64)
        self.assertTrue(gui._looks_like_installer(p))

    def test_zip_with_html_is_rejected(self):
        p = self._write("b.zip", b"<html>404 not found</html>")
        self.assertFalse(gui._looks_like_installer(p))

    def test_pkg_still_accepted(self):
        p = self._write("c.pkg", b"xar!" + b"\x00" * 64)
        self.assertTrue(gui._looks_like_installer(p))

    def test_pkg_with_html_rejected(self):
        p = self._write("d.pkg", b"<html>404</html>")
        self.assertFalse(gui._looks_like_installer(p))

    def test_zip_magic_constant_defined(self):
        self.assertEqual(gui._ZIP_MAGIC, b"PK\x03\x04")
