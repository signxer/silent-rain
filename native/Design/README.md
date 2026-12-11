# 原生界面设计原型（方案 B · 苹果化）

SwiftUI 版界面的视觉基准。**由 `build_prototype.py` 生成，不要直接改 `prototype.html`**。

```bash
python3 native/Design/build_prototype.py   # 重新生成
open native/Design/prototype.html          # 浏览器预览（点侧栏切换）
```

## 两个方案

| | A 忠实复刻 | **B 苹果化（当前）** |
|---|---|---|
| 侧栏 | 浅蓝渐变 + 明显水波纹 | macOS sidebar 材质（毛玻璃） |
| 内容区 | 淡蓝页底 + 白卡浮起 | 系统白底 + 分组表单 |
| 主色 | 品牌蓝 `#2B83F6` | 系统强调色 `#007AFF` |
| 按钮 | 青色圆角块 | 系统控件（`.borderedProminent`） |
| 圆角 | 18–20px | 系统规范（卡片 10 / 控件 6） |
| 图标 | emoji | 几何符号（近似 SF Symbols） |

用户选定 **B**。品牌元素保留但克制：水波纹降为背景纹理，签名缩小。

## 材质与层级（核心）

按 apple-design 规范，**材质重量编码层级**：

| 层 | 材质 | 透明度 |
|---|---|---|
| 侧栏（结构层） | `rgba(246,246,246,0.82)` + `blur(24px) saturate(180%)` | 重 |
| 内容区 | 纯白 `#FFFFFF` | 不透明 |
| Hero（唯一彩色材质） | 淡蓝渐变 + 细边框 | 轻 |

> 规则：**绝不把浅色半透明叠在另一层半透明上** —— 可读性会崩塌。

## 排版（size-specific tracking）

| 元素 | 字号 | 字距 | 行高 |
|---|---|---|---|
| 页面标题 | 26px | **-0.55px**（负，随字号增大收紧） | 1.18 |
| Hero 标题 | 16px | -0.22px | 1.45 |
| 正文 | 13px | ≈0 | 1.45 |
| 说明文字 | 11px | 0 | 1.5 |

数字一律 `font-variant-numeric: tabular-nums`，避免跳动。

## 系统性

- **开关**：34×20，`cubic-bezier(.32,.72,0,1)` 200ms（macOS 标准缓动）
- **按下反馈**：`:active` 立即响应（不等抬起）
- **焦点环**：`0 0 0 3px rgba(0,122,255,.18)`
- **无障碍**：支持 `prefers-reduced-motion`（脉冲点停止）、`prefers-reduced-transparency`（材质转实色）、`prefers-contrast: more`（加强边框）

## 页面

| 页面 | 关键元素 |
|---|---|
| 仪表盘 | Hero 当前任务（含呼吸指示点）、学时三栏、目标环形、加载条表格 |
| 账号 | 凭据表单 + 登录方式单选 |
| 运行 | 线程步进器、无头开关、浏览器分段控件、路径选择 |
| 学习方式 | 步骤条、提示条、两张并排选择卡（hover 浮起） |
| 考试 | DeepSeek 开关、Key、模型分段、交卷延时区间 |
| 外观 | 主题分段、显示开关、版本与更新 |

## 保留的品牌细节

- 侧栏底部**水波纹**（`rgba(0,122,255,.055)`，作为背景纹理而非视觉主体）
- **「如水润物 / 向知而行」** 斜体签名
- **不画红绿灯** —— 真实窗口由系统绘制

## 映射到 SwiftUI

| 原型 | SwiftUI |
|---|---|
| 侧栏材质 | `.background(.regularMaterial)` 或 `NSVisualEffectView` |
| 面板 | `RoundedRectangle(cornerRadius: 10).fill(.background)` + `.shadow` |
| 分组表单 | `Form { Section {} }.formStyle(.grouped)` |
| 环形 | `Circle().trim(from:to:).stroke(style: StrokeStyle(lineWidth:6))` |
| 开关 | `Toggle(...).toggleStyle(.switch)` |
| 分段 | `Picker(...).pickerStyle(.segmented)` |
| 呼吸点 | `.opacity` + `Animation.spring(duration: 1.4).repeatForever()` |
| 水波纹 | `Path` + `.fill(Color.accentColor.opacity(0.055))` |
