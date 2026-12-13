# 润物 macOS 原生版

[设计手册与功能对照](Design/flux/README.md) · [原生日志预览](Design/flux/previews/native-logs-dark.png)

概览采用与原版图标同源的蓝青粒子书页，深色模式自动切换深蓝底。点击线程切换课程，使用 ⌥⌘L 打开底部日志，可筛选、查找、复制和调整高度。


SwiftUI 工作台面向 macOS 26 及以上版本。侧栏、工具栏和主要操作使用系统 Liquid Glass。仪表盘显示真实学时、目标、线程进度和运行日志，支持浅色、深色与减少动态效果。

桌面 Qt 版与原生版共用 `AutoLearner` 和 `learning_workflow.py` 中的任务编排，保留自动目标、手动链接、标签、断点和考试确认。自 2.6.0 起 Mac 仅发布 SwiftUI 应用，沿用旧版 macOS 配置和会话，复用系统钥匙串及浏览器缓存。源码运行时，数据位于项目目录。可通过 `MOISTEN_DATA_DIR` 指定隔离的测试目录。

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

配置使用 `config.get` 和 `config.set`。`account.get` 只返回账号和登录状态。用户选择使用已存密码后才调用 `account.unlock`，凭据仅在本次引擎进程中复用。选择本次手动登录时，`learner.start` 或 `learner.refresh_hours` 传入 `manual_login: true`，不修改长期偏好。`account.save` 仅在提交新密码时写入钥匙串。

原生更新从 [Moisten 发布仓库](https://github.com/signxer/Moisten/releases) 的稳定版本中选择带有 `-native-macOS.zip` 的文件。安装前先停止当前任务、校验应用版本与签名，替换失败时尝试恢复旧应用。


## 网络诊断

运行 `/Applications/Moisten.app/Contents/MacOS/MoistenNative --check-update`，用实际应用的 URLSession 查询 GitHub Pages、Raw 与 Releases API。只输出版本、原生 ZIP 地址、大小和 SHA-256，失败时输出域名与错误信息。此命令不读取账号、不启动学习、不安装更新。

图形界面在 URLSession 无法取得有效清单时，还会用内置引擎调用系统 curl 重试。更新器拒绝只读卷、隔离运行路径、错误版本或不完整包。更新包优先经 v4.gh-proxy.org 镜像整包下载。镜像失败或文件校验不符时，清除临时文件并通过 GitHub 直连按 1 MiB 分段下载，慢速连接使用系统 curl 重试，所有分段均校验字节范围。下载后先校验大小和哈希，用 ditto 解包并验证应用标识、版本、签名与可执行文件。原子交换成功后启动独立进程等待旧应用退出。重启进程未能创建时立即交换回旧版。
