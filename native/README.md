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

## Mac 软件更新

从 2.7.9 起，安装版使用 [Sparkle 2](https://sparkle-project.org/documentation/)。启动时静默检查，后续按 Sparkle 的周期检查。可在「外观与更新」关闭自动检查，或从应用菜单手动检查。下载和安装需要用户确认。点击安装并重启后，润物会先请求停止学习，最多等待 30 秒，再进入正常退出流程。直接用 SwiftPM 运行的开发版没有正式应用包，更新入口会提示使用安装版。

更新清单位于 [公开发布仓库的 appcast.xml](https://github.com/signxer/Moisten/releases/latest/download/appcast.xml)。GitHub 连接失败时通过镜像再检查一次。原生 ZIP 优先经 v4.gh-proxy.org 下载。镜像传输失败后，Sparkle 会重新检查更新并改用 GitHub 直连，可能需要再次点击安装。取消下载或签名不符时停止更新。Windows 和旧版 Mac 继续使用 releases.json 和原有 ZIP 文件名。

### 发布与验签

1. 更新根目录的 VERSION 和 CHANGELOG.md。正式发布用 v 开头的版本标签触发 Build & Release。单独运行 Build Native 用于验证构建，不更新公开清单。
2. SwiftPM 按 Package.resolved 获取框架和签名工具。CI 将 Sparkle.framework 连同辅助程序嵌入应用，并把 Resources/SparklePublicKey.txt 的公钥写入 SUPublicEDKey。
3. 只有签名步骤会读取 GitHub Actions 的 SPARKLE_PRIVATE_KEY。签名工具通过标准输入接收密钥，分别签署原生 ZIP 与 appcast.xml。私钥的本机备份位于登录钥匙串，账户为 com.moisten.native.release。不要将私钥写入仓库或日志。更换密钥前必须安排旧客户端能够验证的迁移版本。
4. CI 用临时应用副本验证已安装最新版、发现新版和拒绝被篡改清单三种情况。公钥与签名不匹配时停止发布。上传后校验文件摘要，再由打包后的应用读取公开清单。任何清单改动都需要重新签名。

Sparkle 签名用于验证更新来源和内容。应用本身仍使用临时签名，尚未经过 Apple Developer ID 签名与公证。

### 网络诊断

运行 `/Applications/Moisten.app/Contents/MacOS/MoistenNative --check-update` 可用安装版的 Sparkle 读取并验证清单。成功时输出当前版本、清单版本和是否需要更新，失败时返回非零退出码。此命令不启动学习引擎、不读取账号，也不安装更新。
