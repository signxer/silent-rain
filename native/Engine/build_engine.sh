#!/usr/bin/env bash
# 构建引擎可执行文件（供原生 UI 子进程调用）。
#
# 产出：native/Engine/dist/MoistenEngine/MoistenEngine（目录包，内含 Python 运行时 +
# playwright/rich 等依赖），用户机器无需安装 Python。
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
cd "$ROOT"

echo "== 安装打包依赖 =="
python3 -m pip install --quiet --upgrade pyinstaller || true
python3 -m pip install --quiet playwright rich click python-dotenv keyring || true

echo "== PyInstaller 打包引擎 =="
# --collect-all playwright：playwright 自带 driver(node) 与包数据，必须整体收集
python3 -m PyInstaller \
  --onedir \
  --name MoistenEngine \
  --distpath "$HERE/dist" \
  --workpath "$HERE/build" \
  --specpath "$HERE/build" \
  --paths "$ROOT" \
  --paths "$ROOT/native/Bridge" \
  --add-data "$ROOT/native/Bridge/engine_bridge.py:." \
  --add-data "$ROOT/VERSION:." \
  --collect-all playwright \
  --hidden-import engine_bridge \
  --noconfirm \
  "$HERE/engine_main.py"

echo "== 完成 =="
ls -lh "$HERE/dist/MoistenEngine"
