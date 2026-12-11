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
| `learner.init` | 创建 AutoLearner（浏览器相关） |
| `engine.shutdown` | 退出 |

> 登录、学时查询等需要浏览器 + 异步事件循环，尚未接入。

## 构建

```bash
cd native
swift build                 # 产物：.build/out/Products/Debug/MoistenNative
swift run                   # 直接运行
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
- [x] 原生 SwiftUI 界面骨架（侧栏 / 概览 / 设置 / 日志 / 引擎状态胶囊）
- [x] 编译通过（Swift 6.4 / macOS 26 SDK）
- [ ] 引擎打包进 .app（内嵌 Python 或复用系统 python3）
- [ ] 登录 / 学时查询接入（需要 asyncio 事件循环 + 进度事件）
- [ ] 学习流程控制（开始/停止、并发线程、日志流）
- [ ] 考试模块

## 与主线的关系

本目录是**实验区**，不影响现有 Python 版发布流程。确认原生体验达标后，
再决定是否把主线迁移过来。

## 已知限制

- 依赖系统 `python3`（未内嵌解释器），所以要求用户机器装过 Python；
  正式产品化时应内嵌独立运行时。
- 引擎目前是同步阻塞式，长任务需要改成异步 + 事件推送。