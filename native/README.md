# MoistenNative —— 原生外壳实验

SwiftUI 原生界面 + 复用现有 Python 自动化引擎的实验性实现。

## 为什么这样做

Python/Qt 在 macOS 上有明显天花板：

| 维度 | Python + Qt（现状） | Swift + SwiftUI（本实验） |
|---|---|---|
| 可执行体积 | 78MB（onefile）/ 11MB + 依赖 | **0.58MB** |
| 红绿灯 / 标题栏 | Qt 自绘，追不上 Liquid Glass | **系统原生，天然一致** |
| 启动 | 需初始化 Qt + Python 运行时 | 原生二进制，秒开 |
| Dock / 菜单栏 / 全屏 | 需适配 | 原生行为 |

而 `main.py` 里 9000 行的自动化逻辑（频道采集、学时解析、考试答题、报名、翻页）
是踩过很多坑才稳定下来的，**不适合推倒重写**。

所以采用 **混合架构**：

```
┌─────────────────────┐         JSON-RPC 2.0         ┌──────────────────────┐
│  SwiftUI 界面        │  ←──── stdin/stdout ────→   │  Python 引擎进程      │
│  · 原生窗口/红绿灯    │                              │  · main.py 自动化     │
│  · Liquid Glass      │                              │  · study_hours 解析   │
│  · 无解释器开销       │                              │  · Playwright 驱动    │
└─────────────────────┘                              └──────────────────────┘
```

引擎跑在**子进程**里：崩溃不会带走 UI，也无需把 Python 运行时塞进 .app。

## 目录

```
native/
├── Package.swift                    SwiftPM 配置（macOS 26+）
├── App/
│   ├── MoistenNativeApp.swift       SwiftUI 界面（原生窗口 / 侧栏 / 卡片）
│   └── EngineClient.swift           JSON-RPC 客户端（子进程 + 事件流）
├── Bridge/
│   └── engine_bridge.py             引擎侧 RPC 服务端（复用仓库根逻辑）
└── Resources/
```

## 协议

每行一个 JSON 对象。

请求：
```json
{"jsonrpc":"2.0","id":1,"method":"engine.version","params":{}}
```

响应：
```json
{"jsonrpc":"2.0","id":1,"result":{"version":"2.4.34"}}
```

事件（无 id，引擎主动推送）：
```json
{"jsonrpc":"2.0","method":"engine.log","params":{"level":"info","text":"…"}}
{"jsonrpc":"2.0","method":"engine.progress","params":{"done":3,"total":10}}
```

已实现方法：

| 方法 | 说明 |
|---|---|
| `engine.version` | 读取仓库 VERSION |
| `engine.ping` | 探活 |
| `engine.capabilities` | 引擎能力列表 |
| `study_hours.parse_text` | 学时解析（纯函数，无需浏览器） |
| `learner.init` | 启动浏览器（含首次下载 Chromium） |
| `learner.login` | 登录并返回用户名 |
| `learner.current_user` | 读取当前用户名 |
| `learner.study_hours` | 查询已训/应训学时 |
| `learner.learn_urls` | 手动模式学习（长任务，进度走事件流） |
| `learner.learn_auto` | 自动模式（标签筛选；online/central 两种） |
| `learner.apply_exam_settings` | 下发考试答题设置 |
| `learner.cancel` | 协作式中止学习 |
| `config.get` / `config.set` | 读写配置（合并语义，与主线共用同一份） |
| `update.check` | 检查更新（失败必须报错，不谎报最新） |
| `learner.close` | 关闭浏览器 |
| `engine.check_playwright` | 自检 playwright / 浏览器路径 |
| `engine.smoke_test` | 端到端自检：真启动浏览器开页面 |
| `engine.shutdown` | 退出 |

## 构建

### 1. 引擎（必须先构建，Swift 端会去找它）

```bash
bash native/Engine/build_engine.sh
# 产物：native/Engine/dist/MoistenEngine（约 55MB，自包含）
```

### 2. Swift 应用

```bash
cd native
swift build -c release      # 产物在 .build/out/Products/Release/
swift run                   # 直接运行
```

### 3. 组装 .app

CI 会自动完成；本地手工组装见 `.github/workflows/build-native.yml`
的 "Assemble .app bundle" 步骤。核心结构：

```
Moisten.app/Contents/
├── MacOS/MoistenNative                       Swift 壳（584KB）
├── Resources/engine/MoistenEngine            引擎（55MB，自包含）
└── Info.plist                                LSMinimumSystemVersion=26.0
```

> 若在受限环境（如沙箱）编译失败，需要：
> `swift build --disable-sandbox`，并把 `TMPDIR` / `CLANG_MODULE_CACHE_PATH`
> 指到可写目录。

## 单独验证引擎

```bash
printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"engine.version"}' \
  '{"jsonrpc":"2.0","id":2,"method":"engine.capabilities"}' \
  '{"jsonrpc":"2.0","id":3,"method":"engine.shutdown"}' \
  | python3 native/Bridge/engine_bridge.py
```

## 当前进度

- [x] JSON-RPC 桥（引擎侧，可独立运行）
- [x] Swift RPC 客户端（子进程管理 + 逐行解析 + 事件分发）
- [x] 原生 SwiftUI 界面（侧栏 / 概览 / 学习 / 设置 / 日志）
- [x] **引擎独立打包**（PyInstaller 单文件，用户无需装 Python）
- [x] **浏览器能力**（`_AsyncRunner` 常驻事件循环；实测能启动 Chromium）
- [x] **登录 / 学时查询 / 学习流程**（进度与日志实时推送）
- [x] **CI 全绿**（`build-native.yml`：引擎构建 → 双冒烟 → Swift → .app → zip）
- [x] **自动模式**（标签筛选；网络自学 / 集中培训专题班）
- [x] **配置持久化**（与主线共用 `moisten_config.json`，合并写入）
- [x] **考试设置**（复用 main.py 的 apply_exam_settings）
- [x] **自更新**（下载 zip → ditto 解压 → 校验 → 原子替换+回滚 → 重启）
- [x] **原生 Release 发布**（`native-v*` 标签触发）
- [ ] 断点续跑交互
- [ ] 正式签名与公证（当前 ad-hoc）

## 实测数据

| 项目 | 结果 |
|---|---|
| Swift 可执行 | 584 KB |
| 引擎可执行 | 55 MB（自包含 Python + playwright） |
| 完整 .app | **56 MB**（对比 Python/Qt 版 78 MB） |
| 引擎版本读取 | 2.4.35 ✅ |
| 学时解析（打包后） | 已训 242/14.25、应训 90/50 ✅ |
| 浏览器启动（打包后） | 成功，读到页面标题 ✅ |
| CI | 13/13 步骤通过 ✅ |

## 与主线的关系

本目录是**实验区**，不影响现有 Python 版发布流程。确认原生体验达标后，
再决定是否把主线迁移过来。

## 已知限制

- 引擎为**同步阻塞式** RPC：`learner.learn_urls` 在任务完成前不返回，
  进度只能靠事件推送。如需中途取消，用 `learner.cancel`。
- Chromium 不打进安装包（否则 +150MB），首次使用时按需下载到
  `~/Library/Caches/ms-playwright`（与主线共用同一目录）。
- 当前为 ad-hoc 签名，分发给他人时仍需右键打开或 `xattr -dr`。