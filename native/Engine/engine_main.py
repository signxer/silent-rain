#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""引擎入口（打包版）。

原生 UI 以子进程方式启动本程序，通过 stdin/stdout 进行 JSON-RPC 通信。

与 Bridge/engine_bridge.py 的区别：
* engine_bridge.py 面向**开发调试**（依赖仓库源码与系统 python3）；
* 本文件面向**打包分发**（PyInstaller 打出独立可执行，内含 Python 运行时
  与全部第三方依赖），用户机器无需安装 Python。
"""
import os
import sys


def _setup_paths() -> None:
    """把仓库根加入 sys.path，保证能 import 到 main / study_hours。

    打包后源码位于 sys._MEIPASS；开发态则是上两级目录。
    """
    base = getattr(sys, "_MEIPASS", None)
    if not base:
        here = os.path.dirname(os.path.abspath(__file__))
        base = os.path.dirname(os.path.dirname(here))
    if base not in sys.path:
        sys.path.insert(0, base)


def _silence_console_noise() -> None:
    """原生 UI 模式下用户看不到终端。

    rich 会向真实 stdout 打印，污染 JSON-RPC 协议流 —— 这里把 stdout
    重定向到 stderr，只保留 bridge 自己写入的协议数据。
    """
    import io
    # 保存真实的 stdout 供协议使用（bridge 由我们显式传入）
    sys.__moisten_protocol_out__ = sys.stdout
    sys.stdout = sys.stderr


def main() -> None:
    _setup_paths()
    if sys.argv[1:] == ["--check-deepseek-tls"]:
        from main import check_deepseek_tls
        sys.exit(check_deepseek_tls())
    protocol_out = sys.stdout
    _silence_console_noise()

    # 打包后无法依赖仓库目录结构，故此处直接内联 bridge 实现
    from engine_bridge import EngineBridge

    bridge = EngineBridge(stdin=sys.stdin, stdout=protocol_out)
    bridge.log("引擎已启动", "info")
    bridge.serve()


if __name__ == "__main__":
    main()
