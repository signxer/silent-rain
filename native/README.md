# 润物 macOS 原生版

[设计手册与功能对照](Design/flux/README.md) · [原生日志预览](Design/flux/previews/native-logs-dark.png)

概览采用与原版图标同源的蓝青粒子书页，深色模式自动切换深蓝底。点击线程切换课程，使用 ⌥⌘L 打开底部日志，可筛选、查找、复制和调整高度。


SwiftUI 工作台面向 macOS 26 及以上版本。侧栏、工具栏和主要操作使用系统 Liquid Glass。仪表盘显示真实学时、目标、线程进度和运行日志，支持浅色、深色与减少动态效果。

桌面 Qt 版与原生版共用 `AutoLearner` 和 `learning_workflow.py` 中的任务编排，保留自动目标、手动链接、标签、断点和考试确认。打包后的两个版本读取同一份 macOS 配置和会话，复用系统钥匙串及浏览器缓存。源码运行时，数据位于项目目录。可通过 `MOISTEN_DATA_DIR` 指定隔离的测试目录。

## 构建

使用支持 macOS 26 SDK 的 Xcode，从仓库根目录运行。

```sh
bash native/Engine/build_engine.sh
swift build --package-path native -c release
swift run --package-path native
```

[Build Native 工作流](../.github/workflows/build-native.yml) 将 Swift 可执行文件和 Python 引擎组装进 `Moisten.app`，并生成拖拽安装 DMG 和原生更新 ZIP。引擎包含 Python 和 Playwright。Chromium 在选择内置浏览器并首次使用时下载。

## SwiftUI 与学习引擎

双方通过标准输入和标准输出传输逐行 JSON-RPC。SwiftUI 生成任务 ID，通过 `learner.start` 开始任务，通过 `learner.refresh_hours` 单独同步学时。长任务期间，桥继续接收 `learner.cancel` 与 `learner.prompt_reply`。引擎以相同的任务 ID 推送阶段、学时、线程、日志、弹窗和最终结果，并允许每个并发弹窗独立答复或超时。

配置使用 `config.get` 和 `config.set`，账号通过 `account.get` 和 `account.save` 保存。原生更新从 [Moisten 发布仓库](https://github.com/signxer/Moisten/releases) 的稳定版本中选择带有 `-native-macOS.zip` 的文件。安装前先停止当前任务、校验应用版本与签名，替换失败时尝试恢复旧应用。
