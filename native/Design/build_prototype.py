"""生成 Mac 原生设计原型（方案 B：苹果化改造）。

与方案 A（忠实复刻 Python 版）的区别：

| 维度 | A 复刻版 | B 苹果化（本文件） |
|---|---|---|
| 侧栏 | 浅蓝渐变 + 水波纹 + 签名 | macOS 标准 sidebar 材质（半透明毛玻璃） |
| 内容区 | 淡蓝页底 + 白卡片浮起 | 系统背景色 + 分组表单（系统设置范式） |
| 主色 | `#2B83F6` 品牌蓝 | 系统强调色（跟随用户设置） |
| 按钮 | 青色圆角块 | 系统控件样式（.borderedProminent / .bordered） |
| 图标 | emoji | 几何符号（近似 SF Symbols） |
| 圆角 | 18-20px | 系统规范（卡片 10px / 控件 6px） |
| 字体 | 固定字号 | 系统语义字号 + 按尺寸调整字距 |

设计依据（来自 apple-design 规范）：
- 材质层级：侧栏 heavier，内容 lighter，**不叠加两层浅色半透明**
- 字距随字号变化：大标题负字距，正文接近 0
- 反馈在按下瞬间（:active）
- 尊重 prefers-reduced-motion / reduced-transparency

品牌元素保留但克制：水波纹减淡为背景纹理，签名保留。
"""

# ── 页面内容 ────────────────────────────────────────────
# 图标用几何字符，远看接近 SF Symbols
I_HOME = "◉"
I_USER = "⊙"
I_GEAR = "⚙"
I_CUBE = "▣"
I_CHECK = "☑"
I_BRUSH = "◐"

PAGES = {}

PAGES["dashboard"] = """
<div class="page-head">
  <div class="greet">专注学习 · 持续成长</div>
  <h1>润物</h1>
  <div class="sub">Moisten · v2.4.37</div>
  <div class="head-tools">
    <span class="tag">自动模式</span>
    <span class="tag ok">准备中</span>
    <span class="timer">00:00:00</span>
    <button class="icon-btn" title="暂停">❚❚</button>
    <button class="icon-btn" title="检查更新">☁</button>
    <button class="icon-btn" title="日志">☰</button>
  </div>
</div>

<!-- 当前任务：最重的视觉元素 -->
<section class="hero">
  <div class="hero-glow"></div>
  <div class="hero-icon">▤</div>
  <div class="hero-body">
    <div class="hero-kicker">当前任务</div>
    <div class="hero-title">正在准备学习任务…</div>
    <div class="hero-hint">正在启动浏览器并读取课程列表</div>
  </div>
  <div class="hero-pulse"><span></span><span></span><span></span></div>
</section>

<div class="grid2">
  <!-- 学时 -->
  <section class="panel">
    <header class="panel-head">
      <h2>训练学时</h2>
      <span class="panel-meta">更新于 09:12</span>
    </header>
    <div class="stats">
      <div class="stat">
        <div class="stat-label">集中培训</div>
        <div class="stat-value">242.25<small>学时</small></div>
        <div class="stat-foot">应训 90 · 已达标</div>
      </div>
      <div class="stat">
        <div class="stat-label">网络自学</div>
        <div class="stat-value">51<small>学时</small></div>
        <div class="stat-foot">应训 50 · 已达标</div>
      </div>
      <div class="stat">
        <div class="stat-label">本次已学</div>
        <div class="stat-value muted">—<small>学时</small></div>
        <div class="stat-foot">尚未开始</div>
      </div>
    </div>
  </section>

  <!-- 目标 -->
  <section class="panel">
    <header class="panel-head"><h2>学习目标</h2></header>
    <div class="goal">
      <div class="goal-text">
        <div class="goal-title">网络自学 50 学时</div>
        <div class="meter"><i style="width:100%"></i></div>
        <div class="goal-foot">按计划完成学习任务，持续提升专业能力</div>
      </div>
      <div class="gauge"><span>100<small>%</small></span></div>
    </div>
  </section>
</div>

<!-- 进度表 -->
<section class="panel">
  <header class="panel-head">
    <h2>学习进度</h2>
    <span class="panel-meta">4 门课程</span>
  </header>
  <table class="list">
    <thead>
      <tr><th class="c-num">#</th><th>课程</th><th class="c-prog">进度</th>
          <th class="c-time">预计</th><th class="c-state">状态</th></tr>
    </thead>
    <tbody>
      <tr><td class="c-num dim">1</td><td>数据安全概述</td>
        <td><div class="meter sm"><i style="width:100%"></i></div></td>
        <td class="c-time dim">12 分钟</td><td><span class="chip done">已完成</span></td></tr>
      <tr><td class="c-num dim">2</td><td>个人信息保护实务</td>
        <td><div class="meter sm"><i style="width:46%"></i></div></td>
        <td class="c-time dim">18 分钟</td><td><span class="chip live">学习中</span></td></tr>
      <tr><td class="c-num dim">3</td><td>客户信息合规要点</td>
        <td><div class="meter sm"><i style="width:0"></i></div></td>
        <td class="c-time dim">—</td><td><span class="chip">等待中</span></td></tr>
      <tr><td class="c-num dim">4</td><td>关键岗位风险防范</td>
        <td><div class="meter sm"><i style="width:0"></i></div></td>
        <td class="c-time dim">—</td><td><span class="chip">等待中</span></td></tr>
    </tbody>
  </table>
</section>
"""

PAGES["account"] = """
<div class="page-head">
  <h1>账号</h1>
  <div class="sub">管理登录凭据与当前会话</div>
</div>

<section class="form-card">
  <div class="row">
    <label>账号</label>
    <input class="field" value="caoshuheng.zj">
  </div>
  <div class="row">
    <label>密码</label>
    <input class="field" type="password" value="password123">
  </div>
</section>

<section class="form-card">
  <div class="row">
    <label>登录方式</label>
    <div class="radios">
      <label><span class="radio on"></span>自动登录</label>
      <label><span class="radio"></span>手动登录</label>
    </div>
  </div>
</section>

<div class="action-bar">
  <span class="action-hint">修改后需要重新登录才能生效</span>
  <button class="btn primary">保存并重新登录</button>
</div>
"""

PAGES["runtime"] = """
<div class="page-head">
  <h1>运行</h1>
  <div class="sub">线程、浏览器与启动方式</div>
</div>

<section class="form-card">
  <div class="row">
    <label>工作线程</label>
    <div class="stepper"><b>−</b><span>5</span><b>+</b></div>
    <span class="row-note">建议 3–10 个</span>
  </div>
</section>

<section class="form-card">
  <div class="row">
    <label>无头模式</label>
    <span class="row-note wide">在后台运行浏览器，不显示窗口</span>
    <span class="switch on"></span>
  </div>
  <div class="row">
    <label>浏览器</label>
    <div class="seg"><span class="on">系统 Chrome</span><span>内置 Chromium</span></div>
  </div>
  <div class="row-sub">内置 Chromium 首次使用会下载约 200MB；系统 Chrome 无需下载</div>
  <div class="row">
    <label>Chrome 路径</label>
    <input class="field" placeholder="留空则自动检测">
    <button class="btn">选择…</button>
  </div>
</section>

<div class="action-bar">
  <span class="action-hint"></span>
  <button class="btn primary">保存</button>
</div>
"""

PAGES["mode"] = """
<div class="page-head">
  <h1>学习方式</h1>
  <div class="sub">选择自动或手动，之后可随时切换</div>
</div>

<div class="steps">
  <span class="step">配置</span><span class="step-sep"></span>
  <span class="step">登录</span><span class="step-sep"></span>
  <span class="step on">学习方式</span><span class="step-sep"></span>
  <span class="step">目标</span>
</div>

<div class="callout">当前为<b>自动模式</b>。两种模式互斥，切换会清空另一种模式的设置。</div>

<div class="choices">
  <section class="choice">
    <div class="choice-head">
      <div class="choice-icon">↻</div>
      <div>
        <h3>自动模式</h3>
        <p>自动寻找专题班，按学时目标学习</p>
      </div>
      <span class="chip live">当前</span>
    </div>
    <div class="choice-foot">适合需要完成学时的日常挂机学习</div>
  </section>

  <section class="choice">
    <div class="choice-head">
      <div class="choice-icon">↗</div>
      <div>
        <h3>手动模式</h3>
        <p>指定专题班、训练营或课程链接，精确学习</p>
      </div>
    </div>
    <div class="choice-foot">适合学习特定课程、补学指定内容</div>
  </section>
</div>
"""

PAGES["exam"] = """
<div class="page-head">
  <h1>考试</h1>
  <div class="sub">训练营随堂测试的自动答题</div>
</div>

<section class="form-card">
  <div class="row">
    <label>自动答题</label>
    <span class="row-note wide">开启后用 DeepSeek 自动作答并提交</span>
    <span class="switch on"></span>
  </div>
  <div class="row">
    <label>API Key</label>
    <input class="field" type="password" value="sk-1234567890abcdef">
    <button class="btn">测试</button>
  </div>
  <div class="row">
    <label>模型</label>
    <div class="seg"><span class="on">deepseek-chat</span><span>deepseek-reasoner</span></div>
  </div>
</section>

<section class="form-card">
  <div class="row">
    <label>交卷延时</label>
    <div class="stepper"><b>−</b><span>10</span><b>+</b></div>
    <span class="row-tilde">至</span>
    <div class="stepper"><b>−</b><span>20</span><b>+</b></div>
    <span class="row-note">秒 / 题</span>
  </div>
  <div class="row-sub">每题耗时在上限内随机取值，交卷前等待「题量 × 每题耗时」，避免提交过快被判定异常</div>
</section>

<div class="action-bar">
  <span class="action-hint"></span>
  <button class="btn primary">保存</button>
</div>
"""

PAGES["appearance"] = """
<div class="page-head">
  <h1>外观</h1>
  <div class="sub">主题与界面显示</div>
</div>

<section class="form-card">
  <div class="row">
    <label>主题</label>
    <div class="seg"><span class="on">跟随系统</span><span>浅色</span><span>深色</span></div>
  </div>
</section>

<section class="form-card">
  <div class="row">
    <label>侧栏水波</label>
    <span class="row-note wide">在侧栏底部显示装饰性水波纹</span>
    <span class="switch on"></span>
  </div>
  <div class="row">
    <label>界面缩放</label>
    <div class="seg"><span>90%</span><span class="on">100%</span><span>110%</span></div>
  </div>
</section>

<section class="form-card">
  <div class="row">
    <label>当前版本</label>
    <span class="row-value">2.4.37</span>
    <button class="btn">检查更新</button>
  </div>
</section>
"""

NAV = [
    ("dashboard", I_HOME, "仪表盘"),
    ("account", I_USER, "账号"),
    ("runtime", I_GEAR, "运行"),
    ("mode", I_CUBE, "学习方式"),
    ("exam", I_CHECK, "考试"),
    ("appearance", I_BRUSH, "外观"),
]

# ── 样式 ────────────────────────────────────────────────
CSS = r"""
:root{
  /* macOS 系统语义色 */
  --bg:            #ECECEC;
  --content-bg:    #FFFFFF;
  --sidebar-mat:   rgba(246,246,246,0.82);
  --toolbar-mat:   rgba(250,250,250,0.86);
  --text:          #1D1D1F;
  --text-2:        #6E6E73;
  --text-3:        #8E8E93;
  --separator:     rgba(0,0,0,0.09);
  --separator-2:   rgba(0,0,0,0.055);
  --accent:        #007AFF;      /* 系统蓝（会随用户强调色变化） */
  --accent-soft:   rgba(0,122,255,0.11);
  --green:         #28CD41;
  --green-soft:    rgba(40,205,65,0.13);
  --orange:        #FF9500;
  --card:          #FFFFFF;
  --card-border:   rgba(0,0,0,0.06);
  --shadow-sm:     0 1px 2px rgba(0,0,0,0.05);
  --shadow-md:     0 2px 8px rgba(0,0,0,0.07), 0 8px 24px -12px rgba(0,0,0,0.14);
  --r-card:        10px;   /* macOS 卡片圆角 */
  --r-ctrl:        6px;    /* 控件圆角 */
}

*{margin:0;padding:0;box-sizing:border-box;}
html,body{height:100%;}

body{
  /* 系统字体：带 optical sizing 与跟踪表 */
  font: 13px/1.45 -apple-system, "SF Pro Text", "PingFang SC", sans-serif;
  font-optical-sizing: auto;
  color: var(--text);
  -webkit-font-smoothing: antialiased;
  background: var(--bg);
  overflow: hidden;
}

.app{display:flex;height:100%;}

/* ── 侧栏：heavier material，content 从其下方滚过 ── */
.rail{
  width:220px;flex:none;position:relative;overflow:hidden;
  background: var(--sidebar-mat);
  -webkit-backdrop-filter: saturate(180%) blur(24px);
  backdrop-filter: saturate(180%) blur(24px);
  border-right:1px solid var(--separator);
  display:flex;flex-direction:column;
  padding:52px 0 0;   /* 顶部让出标题栏 */
}
.brand{display:flex;align-items:center;gap:9px;padding:0 16px 14px;}
.logo{
  width:30px;height:30px;border-radius:7px;flex:none;display:grid;place-items:center;
  background:linear-gradient(160deg,#6FB9F7,#0A84FF);
  color:#fff;font-size:14px;font-weight:700;
  box-shadow:0 1px 2px rgba(0,0,0,.14), inset 0 0.5px 0 rgba(255,255,255,.4);
}
.bname{font-size:13px;font-weight:600;letter-spacing:-0.08px;}
.btag{font-size:10.5px;color:var(--text-3);margin-top:-1px;}

.nav{display:flex;flex-direction:column;gap:1px;padding:0 8px;}
.ni{
  display:flex;align-items:center;gap:8px;
  height:28px;padding:0 8px;border-radius:var(--r-ctrl);
  font-size:13px;color:var(--text);cursor:default;
  transition: background 90ms ease;
}
.ni .ic{
  width:16px;text-align:center;font-size:13px;color:var(--text-2);
  flex:none;
}
.ni:hover{background:rgba(0,0,0,0.045);}
.ni.on{background:var(--accent-soft);color:var(--accent);font-weight:500;}
.ni.on .ic{color:var(--accent);}
.nav-sep{height:1px;background:var(--separator);margin:7px 8px;}

/* 水波：减淡为背景纹理，不与导航争夺注意力 */
.waves{position:absolute;left:0;right:0;bottom:0;height:150px;pointer-events:none;opacity:.5;}
.sign{position:absolute;left:16px;bottom:10px;pointer-events:none;}
.sign div{font-size:10.5px;font-style:italic;color:var(--text-3);line-height:1.6;opacity:.75;}
.sign div:last-child{padding-left:22px;}

/* ── 内容区 ── */
.main{flex:1;display:flex;flex-direction:column;min-width:0;min-height:0;
  background:var(--content-bg);position:relative;}
.cnt{flex:1;min-height:0;overflow-y:auto;padding:22px 24px 28px;}
.cnt[hidden]{display:none !important;}

/* 页面头 */
.page-head{position:relative;margin-bottom:18px;}
.page-head .greet{font-size:11.5px;color:var(--text-2);margin-bottom:2px;}
.page-head h1{
  font-size:26px;font-weight:700;letter-spacing:-0.55px;line-height:1.18;
}
.page-head .sub{font-size:12px;color:var(--text-2);margin-top:2px;}
.head-tools{
  position:absolute;right:0;bottom:2px;
  display:flex;align-items:center;gap:8px;
}
.tag{
  height:24px;padding:0 10px;border-radius:12px;display:inline-flex;align-items:center;
  font-size:11.5px;font-weight:500;color:var(--text-2);
  background:rgba(120,120,128,0.10);
}
.tag.ok{color:var(--green);background:var(--green-soft);}
.timer{
  height:24px;padding:0 9px;border-radius:6px;display:inline-flex;align-items:center;
  font:500 12px ui-monospace,"SF Mono",monospace;
  font-variant-numeric: tabular-nums;
  background:rgba(120,120,128,0.10);color:var(--text);
}
.icon-btn{
  width:28px;height:24px;border:none;border-radius:6px;background:transparent;
  color:var(--text-2);font-size:11px;cursor:default;
  transition: background 90ms ease;
}
.icon-btn:hover{background:rgba(0,0,0,0.055);}
.icon-btn:active{background:rgba(0,0,0,0.10);}

/* ── Hero：最重元素，唯一使用彩色材质的地方 ── */
.hero{
  position:relative;overflow:hidden;
  display:flex;align-items:center;gap:14px;
  padding:16px 18px;border-radius:12px;
  background:linear-gradient(105deg, #EAF4FE 0%, #F5FAFF 52%, #EDF6FD 100%);
  border:1px solid rgba(0,122,255,0.10);
  box-shadow:var(--shadow-sm);
  margin-bottom:14px;
}
.hero-glow{
  position:absolute;right:-40px;top:-60px;width:220px;height:220px;border-radius:50%;
  background:radial-gradient(circle, rgba(0,122,255,0.10), transparent 70%);
  pointer-events:none;
}
.hero-icon{
  width:38px;height:38px;border-radius:9px;flex:none;display:grid;place-items:center;
  background:#fff;color:var(--accent);font-size:16px;
  box-shadow:0 1px 3px rgba(0,0,0,.08);
}
.hero-kicker{font-size:10.5px;font-weight:600;color:var(--accent);letter-spacing:0.02em;}
.hero-title{font-size:16px;font-weight:600;letter-spacing:-0.22px;margin-top:1px;}
.hero-hint{font-size:11.5px;color:var(--text-2);margin-top:2px;}
/* 呼吸指示：苹果式"进行中"，尊重 reduced-motion */
.hero-pulse{margin-left:auto;display:flex;gap:4px;align-items:center;}
.hero-pulse span{
  width:5px;height:5px;border-radius:50%;background:var(--accent);opacity:.35;
  animation: pulse 1.4s ease-in-out infinite;
}
.hero-pulse span:nth-child(2){animation-delay:.18s;}
.hero-pulse span:nth-child(3){animation-delay:.36s;}
@keyframes pulse{
  0%,100%{opacity:.25;transform:scale(.85);}
  50%{opacity:1;transform:scale(1);}
}
@media (prefers-reduced-motion: reduce){
  .hero-pulse span{animation:none;opacity:.6;}
}

/* ── 面板（卡片）── */
.grid2{display:grid;grid-template-columns:1.12fr .88fr;gap:12px;margin-bottom:12px;}
.panel{
  background:var(--card);border-radius:var(--r-card);
  border:1px solid var(--card-border);
  box-shadow:var(--shadow-sm);
  padding:14px 16px;margin-bottom:12px;
}
.grid2 .panel{margin-bottom:0;}
.panel-head{display:flex;align-items:baseline;gap:8px;margin-bottom:12px;}
.panel-head h2{font-size:13px;font-weight:600;letter-spacing:-0.08px;}
.panel-meta{margin-left:auto;font-size:11px;color:var(--text-3);}

/* 学时三栏 */
.stats{display:grid;grid-template-columns:1fr 1fr 1fr;}
.stat{padding:0 12px;border-left:1px solid var(--separator-2);}
.stat:first-child{padding-left:0;border-left:none;}
.stat-label{font-size:11px;color:var(--text-2);}
.stat-value{
  font-size:22px;font-weight:600;letter-spacing:-0.5px;line-height:1.25;
  font-variant-numeric: tabular-nums;margin-top:2px;
}
.stat-value small{font-size:10.5px;font-weight:400;color:var(--text-3);letter-spacing:0;margin-left:2px;}
.stat-value.muted{color:var(--text-3);}
.stat-foot{font-size:10.5px;color:var(--text-3);margin-top:1px;}

/* 目标 */
.goal{display:flex;align-items:center;gap:14px;}
.goal-text{flex:1;min-width:0;}
.goal-title{font-size:11.5px;color:var(--text-2);}
.meter{
  height:5px;border-radius:3px;background:rgba(120,120,128,0.14);
  overflow:hidden;margin-top:7px;
}
.meter i{
  display:block;height:100%;border-radius:3px;
  background:linear-gradient(90deg, var(--accent), #5AC8FA);
}
.meter.sm{height:4px;margin-top:0;}
.goal-foot{font-size:10.5px;color:var(--text-3);margin-top:7px;line-height:1.45;}
.gauge{
  width:62px;height:62px;border-radius:50%;flex:none;position:relative;
  display:grid;place-items:center;
  background: conic-gradient(var(--accent) 0deg 360deg);
}
.gauge::after{content:'';position:absolute;inset:6px;border-radius:50%;background:#fff;}
.gauge span{
  position:relative;z-index:1;font-size:14px;font-weight:600;letter-spacing:-0.3px;
  font-variant-numeric:tabular-nums;
}
.gauge small{font-size:9px;font-weight:400;color:var(--text-3);}

/* ── 表格 ── */
.list{width:100%;border-collapse:collapse;}
.list th{
  text-align:left;font-size:10.5px;font-weight:600;color:var(--text-3);
  padding:0 8px 7px;border-bottom:1px solid var(--separator);
  letter-spacing:0.01em;
}
.list td{
  padding:9px 8px;border-bottom:1px solid var(--separator-2);
  font-size:12.5px;vertical-align:middle;
}
.list tr:last-child td{border-bottom:none;}
.c-num{width:32px;}
.c-prog{width:120px;}
.c-time{width:64px;text-align:right;}
.c-state{width:80px;text-align:right;}
.dim{color:var(--text-3);font-variant-numeric:tabular-nums;}
.chip{
  display:inline-block;padding:2px 9px;border-radius:5px;
  font-size:11px;font-weight:500;
  background:rgba(120,120,128,0.11);color:var(--text-2);
}
.chip.done{background:var(--green-soft);color:#1B9E33;}
.chip.live{background:var(--accent-soft);color:var(--accent);}

/* ── 表单（系统设置范式：分组卡 + 行内标签）── */
.form-card{
  background:var(--card);border-radius:var(--r-card);
  border:1px solid var(--card-border);box-shadow:var(--shadow-sm);
  overflow:hidden;margin-bottom:12px;
}
.row{
  display:flex;align-items:center;gap:10px;
  min-height:38px;padding:6px 14px;font-size:13px;
}
.row + .row{border-top:1px solid var(--separator-2);}
.row > label{width:88px;flex:none;color:var(--text);}
.row-note{font-size:11.5px;color:var(--text-3);}
.row-note.wide{flex:1;min-width:0;}
.row-value{margin-left:auto;font-size:12.5px;color:var(--text-2);}
.row-tilde{color:var(--text-3);font-size:12px;}
.row-sub{
  padding:0 14px 9px 112px;font-size:11px;color:var(--text-3);
  line-height:1.5;
}

.field{
  flex:1;min-width:0;height:26px;border-radius:var(--r-ctrl);
  border:1px solid rgba(0,0,0,0.13);background:#fff;
  padding:0 8px;font:12.5px -apple-system,"PingFang SC";color:var(--text);
  box-shadow: inset 0 1px 1px rgba(0,0,0,0.03);
  transition: border-color 90ms ease, box-shadow 90ms ease;
}
.field:focus{
  outline:none;border-color:var(--accent);
  box-shadow: 0 0 0 3px rgba(0,122,255,0.18);
}
.field::placeholder{color:var(--text-3);}

/* 步进器 */
.stepper{
  display:inline-flex;align-items:center;height:26px;border-radius:var(--r-ctrl);
  border:1px solid rgba(0,0,0,0.13);background:#fff;overflow:hidden;
}
.stepper b{
  width:22px;height:100%;display:grid;place-items:center;
  color:var(--text-2);font-weight:400;font-size:12px;cursor:default;
  background:rgba(120,120,128,0.07);
}
.stepper b:active{background:rgba(120,120,128,0.16);}
.stepper span{
  width:44px;text-align:center;font-size:12.5px;
  font-variant-numeric:tabular-nums;
}

/* 分段控件 */
.seg{
  display:inline-flex;padding:1px;border-radius:var(--r-ctrl);
  background:rgba(120,120,128,0.11);
}
.seg span{
  padding:3px 11px;border-radius:5px;font-size:12px;color:var(--text-2);cursor:default;
  transition: background 110ms ease;
}
.seg span.on{
  background:#fff;color:var(--text);font-weight:500;
  box-shadow:0 1px 2px rgba(0,0,0,.09), 0 0 0 0.5px rgba(0,0,0,.04);
}

/* 开关：macOS 样式 34×20 */
.switch{
  width:34px;height:20px;border-radius:10px;flex:none;position:relative;
  background:rgba(120,120,128,0.26);
  transition: background 200ms cubic-bezier(.32,.72,0,1);
}
.switch.on{background:var(--green);}
.switch::after{
  content:'';position:absolute;top:2px;left:2px;width:16px;height:16px;border-radius:50%;
  background:#fff;box-shadow:0 1px 2px rgba(0,0,0,.22), 0 0 0 0.5px rgba(0,0,0,.05);
  transition: left 200ms cubic-bezier(.32,.72,0,1);
}
.switch.on::after{left:16px;}

/* 单选 */
.radios{display:flex;gap:20px;font-size:12.5px;}
.radios label{display:flex;align-items:center;gap:6px;}
.radio{
  width:14px;height:14px;border-radius:50%;flex:none;
  border:1.5px solid rgba(0,0,0,0.20);display:inline-block;
}
.radio.on{border:4px solid var(--accent);}

/* 按钮：系统控件高度 26 */
.btn{
  height:26px;padding:0 12px;border-radius:var(--r-ctrl);
  border:1px solid rgba(0,0,0,0.12);background:#fff;color:var(--text);
  font:12.5px -apple-system,"PingFang SC";cursor:default;
  box-shadow:0 0.5px 1px rgba(0,0,0,0.05);
  transition: background 90ms ease, transform 90ms ease;
}
.btn:active{background:rgba(0,0,0,0.06);transform:scale(0.985);}
.btn.primary{
  background:var(--accent);color:#fff;border-color:transparent;font-weight:500;
  box-shadow:0 0.5px 1px rgba(0,0,0,0.12), 0 1px 3px rgba(0,122,255,0.35);
}
.btn.primary:active{filter:brightness(0.93);}

/* 底部操作条 */
.action-bar{
  display:flex;align-items:center;gap:10px;margin-top:auto;
  padding-top:14px;border-top:1px solid var(--separator-2);
}
.action-hint{font-size:11px;color:var(--text-3);}
.action-bar .btn:last-child{margin-left:auto;}

/* ── 步骤条 ── */
.steps{display:flex;align-items:center;gap:0;margin-bottom:14px;}
.step{
  font-size:11.5px;color:var(--text-3);padding:3px 9px;border-radius:5px;
}
.step.on{background:var(--accent-soft);color:var(--accent);font-weight:500;}
.step-sep{width:14px;height:1px;background:var(--separator);margin:0 2px;}

/* 提示条 */
.callout{
  font-size:12px;color:var(--text-2);
  background:rgba(120,120,128,0.07);border-radius:8px;
  padding:9px 12px;margin-bottom:12px;line-height:1.5;
}
.callout b{color:var(--text);font-weight:600;}

/* ── 选择卡 ── */
.choices{display:grid;grid-template-columns:1fr 1fr;gap:12px;}
.choice{
  background:var(--card);border-radius:var(--r-card);
  border:1px solid var(--card-border);box-shadow:var(--shadow-sm);
  padding:14px 16px;display:flex;flex-direction:column;
  transition: box-shadow 160ms ease, transform 160ms ease;
}
.choice:hover{box-shadow:var(--shadow-md);transform:translateY(-1px);}
.choice-head{display:flex;align-items:flex-start;gap:10px;}
.choice-icon{
  width:30px;height:30px;border-radius:8px;flex:none;display:grid;place-items:center;
  background:var(--accent-soft);color:var(--accent);font-size:14px;
}
.choice h3{font-size:13px;font-weight:600;letter-spacing:-0.08px;}
.choice p{font-size:11.5px;color:var(--text-2);margin-top:2px;line-height:1.45;}
.choice-head .chip{margin-left:auto;}
.choice-foot{
  font-size:11px;color:var(--text-3);margin-top:12px;
  padding-top:10px;border-top:1px solid var(--separator-2);line-height:1.45;
}

/* ── 降低透明度偏好 ── */
@media (prefers-reduced-transparency: reduce){
  .rail{background:#F2F2F2;backdrop-filter:none;-webkit-backdrop-filter:none;}
  .hero{background:#F1F7FE;}
}
/* ── 提高对比度偏好 ── */
@media (prefers-contrast: more){
  .panel,.form-card,.choice,.hero{border-color:rgba(0,0,0,0.28);}
  .ni.on{background:var(--accent);color:#fff;}
  .ni.on .ic{color:#fff;}
}
"""


def build() -> str:
    nav_html = ""
    for i, (k, icon, label) in enumerate(NAV):
        cls = " on" if k == "dashboard" else ""
        nav_html += (f'      <div class="ni{cls}" data-k="{k}">'
                     f'<span class="ic">{icon}</span>{label}</div>\n')
        # 分组：仪表盘/账号 与 运行/学习方式/考试/外观 之间加分隔
        if k == "account":
            nav_html += '      <div class="nav-sep"></div>\n'

    pages_html = ""
    for k, _i, _t in NAV:
        attr = "" if k == "dashboard" else " hidden"
        pages_html += (f'\n    <div class="cnt" id="page-{k}"{attr}>\n'
                       f'{PAGES[k]}\n    </div>')

    head = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>润物 Moisten · 原生设计原型</title>
<style>""" + CSS + """</style>
</head>
<body>
<div class="app">

  <aside class="rail">
    <div class="brand">
      <div class="logo">润</div>
      <div>
        <div class="bname">润物</div>
        <div class="btag">Moisten</div>
      </div>
    </div>
    <nav class="nav">
""" + nav_html + """    </nav>
    <svg class="waves" viewBox="0 0 220 150" preserveAspectRatio="none">
      <path d="M0,92 Q38,66 74,94 T142,90 T220,76 L220,150 L0,150 Z"
            fill="rgba(0,122,255,0.055)"/>
      <path d="M0,116 Q46,92 90,118 T168,112 T220,102 L220,150 L0,150 Z"
            fill="rgba(0,122,255,0.035)"/>
    </svg>
    <div class="sign"><div>如水润物</div><div>向知而行</div></div>
  </aside>

  <div class="main">"""

    tail = """
  </div>
</div>

<script>
document.querySelectorAll('.ni').forEach(function (el) {
  el.addEventListener('click', function () {
    document.querySelectorAll('.ni').forEach(function (n) { n.classList.remove('on'); });
    el.classList.add('on');
    document.querySelectorAll('.cnt').forEach(function (c) { c.hidden = true; });
    document.getElementById('page-' + el.dataset.k).hidden = false;
  });
});
</script>
</body>
</html>
"""

    return head + pages_html + tail


if __name__ == "__main__":
    import pathlib
    out = pathlib.Path(__file__).with_name("prototype.html")
    html = build()
    out.write_text(html, encoding="utf-8")
    print("已生成", out, "|", len(html), "字符")