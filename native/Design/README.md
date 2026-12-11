# 原生界面设计原型

SwiftUI 版界面的视觉基准。**由 `build_prototype.py` 生成，不要直接改 `prototype.html`**。

```bash
python3 native/Design/build_prototype.py   # 重新生成
open native/Design/prototype.html          # 浏览器预览（点侧栏切换页面）
```

## 设计来源

不是自创，而是**逐个截图对照 Python/Qt 版后复刻**：

1. 用 `QT_QPA_PLATFORM=offscreen` 把 Python 版每个页面渲染成 PNG
2. 提取 `ui_theme.py` 里的 `LIGHT` 主题令牌（配色直接取自代码，非目测）
3. 按同样的信息架构与视觉语言重建

## 色板（取自 `ui_theme.py` LIGHT）

| 令牌 | 值 | 用途 |
|---|---|---|
| `page` | `#EDF7FC` | 页面背景（淡蓝） |
| `surface` | `#FFFFFF` | 卡片 |
| `border` | `#DCE8F2` | 分隔线/描边 |
| `text` | `#0B2347` | 主文字（深蓝黑） |
| `text_muted` | `#7690AF` | 次要文字 |
| `accent` | `#2B83F6` | 主色 |
| `accent_soft` | `#E4F0FF` | 选中态背景 |
| `success` | `#18B8B4` | 主按钮/成功态（青绿） |

## 页面

| 页面 | 关键元素 |
|---|---|
| 仪表盘 | Hero 当前任务卡、学时三栏、目标环形进度、学习进度表 |
| 账号登录 | 账号/密码表单、登录方式单选、底部主按钮 |
| 运行与浏览器 | 线程步进器、无头/引擎开关、Chrome 路径 |
| 学习方式 | 步骤条、提示条、自动/手动选择卡 |
| 考试设置 | DeepSeek 开关、API Key、模型、交卷延时区间 |
| 外观设置 | 主题分段控件、显示开关 |

## 品牌细节（必须保留）

- 侧栏底部**水波纹**（两层 SVG path，浅蓝半透明）
- **“如水润物 / 向知而行”** 斜体签名
- 页脚 **“学而不止 · 润物无声”**
- Hero 右侧 **“在真实的场景中 / 遇见更大的可能”**
- 头部问候语 **“专注学习 · 持续成长”**

## 与系统规范的取舍

在忠实还原 Python 版的前提下，按 macOS 26 规范做了三处调整：

- **不画红绿灯**：真实窗口由系统绘制，原型里画了反而误导
- **卡片圆角 18px**（Python 版 20px）：贴近 macOS 常用半径
- **开关用系统绿** `#28CD41` 语义色，与 Python 版青色主按钮区分开

## 翻译到 SwiftUI 时的对应关系

| 原型 | SwiftUI |
|---|---|
| `.card` | `RoundedRectangle(cornerRadius: 18).fill(.white).shadow(...)` |
| `.hero` | `LinearGradient` 背景 + `.overlay` 装饰圆 |
| `.ring` | `Circle().trim(from:to:).stroke(...)` |
| 侧栏水波 | `Path` + `LinearGradient` 填充 |
| `.tg` 开关 | `Toggle().toggleStyle(.switch)` |
