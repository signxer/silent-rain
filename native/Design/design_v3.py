"""生成方案 C 原型：数据看板风格。

参考用户提供的大量设计图（Vitaly / MailPulse / Tessera / Zentra / Fulcrum）：
- 左侧分组导航 + 顶部指标卡（带 sparkline 迷你图）
- 大数字 + 环形图 + 条形图，卡片化
- 设置类页面用「图标 + 标题 + 说明 + 控件」的块，而不是纯表单行

核心变化（相对之前的"设置面板"）：
1. 每页都有主视觉：指标卡排 + 图表
2. 不留大片空白：内容填满，或有意留白配合分区
3. 设置项做成卡片块，带图标与说明文字
"""
import pathlib

CSS = r"""
:root{
  --bg:#F5F5F7; --card:#FFFFFF;
  --text:#1D1D1F; --t2:#6E6E73; --t3:#98989D;
  --line:rgba(0,0,0,0.08); --line2:rgba(0,0,0,0.05);
  --blue:#0A84FF; --teal:#30B0C7; --green:#30D158;
  --orange:#FF9F0A; --purple:#BF5AF2; --pink:#FF375F;
  --r:14px; --r-sm:8px;
  --shadow:0 1px 2px rgba(0,0,0,.04), 0 4px 14px -6px rgba(0,0,0,.10);
}
*{margin:0;padding:0;box-sizing:border-box;}
html,body{height:100%;}
body{
  font:13px/1.5 -apple-system,"SF Pro Text","PingFang SC",sans-serif;
  color:var(--text);-webkit-font-smoothing:antialiased;
  background:var(--bg);overflow:hidden;font-optical-sizing:auto;
}
.app{display:flex;height:100%;}

/* ── 侧栏 ── */
.rail{
  width:210px;flex:none;display:flex;flex-direction:column;
  background:rgba(246,246,248,.75);
  -webkit-backdrop-filter:saturate(180%) blur(30px);
  backdrop-filter:saturate(180%) blur(30px);
  border-right:1px solid var(--line);
  padding:14px 10px 0;
}
.brand{display:flex;align-items:center;gap:9px;padding:0 6px 14px;}
.logo{
  width:28px;height:28px;border-radius:7px;flex:none;display:grid;place-items:center;
  background:linear-gradient(160deg,#5AC8FA,#0A84FF);color:#fff;
  font-size:13px;font-weight:700;
  box-shadow:0 1px 3px rgba(10,132,255,.35), inset 0 .5px 0 rgba(255,255,255,.5);
}
.bname{font-size:13px;font-weight:600;letter-spacing:-.1px;}
.btag{font-size:10px;color:var(--t3);margin-top:-1px;}

.grp{font-size:10px;font-weight:600;color:var(--t3);letter-spacing:.05em;
  padding:10px 10px 5px;text-transform:uppercase;}
.ni{
  display:flex;align-items:center;gap:8px;height:30px;padding:0 9px;
  border-radius:var(--r-sm);font-size:13px;cursor:default;color:var(--text);
  transition:background 100ms ease;
}
.ni .ic{width:16px;font-size:13px;color:var(--t2);text-align:center;flex:none;}
.ni:hover{background:rgba(0,0,0,.045);}
.ni.on{background:rgba(0,0,0,.075);font-weight:500;}

/* ── 主区 ── */
.main{flex:1;display:flex;flex-direction:column;min-width:0;min-height:0;background:var(--bg);}
.cnt{flex:1;min-height:0;overflow-y:auto;padding:0 26px 26px;}
.cnt[hidden]{display:none!important;}

.topbar{display:flex;align-items:center;gap:12px;padding:14px 26px 10px;flex:none;}
.crumb{font-size:12px;color:var(--t3);}
.crumb b{color:var(--text);font-weight:500;}
.topbar .right{margin-left:auto;display:flex;align-items:center;gap:8px;}
.search{display:flex;align-items:center;gap:6px;height:28px;padding:0 10px;
  background:rgba(0,0,0,.045);border-radius:var(--r-sm);font-size:12px;color:var(--t3);}
.ibtn{width:28px;height:28px;border-radius:var(--r-sm);display:grid;place-items:center;
  color:var(--t2);font-size:13px;}
.ibtn:hover{background:rgba(0,0,0,.055);}

.ph{margin-bottom:16px;}
.ph h1{font-size:24px;font-weight:700;letter-spacing:-.6px;line-height:1.2;}
.ph .ps{font-size:12.5px;color:var(--t2);margin-top:2px;}

/* ── 指标卡 ── */
.stats{display:grid;gap:10px;margin-bottom:14px;}
.stats.c3{grid-template-columns:repeat(3,1fr);}
.stats.c4{grid-template-columns:repeat(4,1fr);}
.stat{
  background:var(--card);border-radius:var(--r);padding:13px 15px;
  box-shadow:var(--shadow);position:relative;overflow:hidden;
  min-height:96px;display:flex;flex-direction:column;
}
.stat .sh{display:flex;align-items:center;gap:6px;font-size:11.5px;color:var(--t2);}
.stat .sh .d{width:7px;height:7px;border-radius:50%;flex:none;}
.stat .sv{font-size:30px;font-weight:700;letter-spacing:-1px;line-height:1.15;
  margin-top:6px;font-variant-numeric:tabular-nums;}
.stat .sv small{font-size:12px;font-weight:500;color:var(--t3);letter-spacing:0;margin-left:3px;}
.stat .sf{font-size:10.5px;color:var(--t3);margin-top:auto;padding-top:4px;}
.stat .spark{position:absolute;right:12px;top:32px;opacity:.85;}

/* ── 卡片 ── */
.card{background:var(--card);border-radius:var(--r);box-shadow:var(--shadow);padding:15px 17px;}
.card + .card{margin-top:12px;}
.ch{display:flex;align-items:center;gap:8px;margin-bottom:12px;}
.ch h2{font-size:13.5px;font-weight:600;letter-spacing:-.1px;}
.ch .m{margin-left:auto;font-size:11px;color:var(--t3);}
.ch .cic{width:24px;height:24px;border-radius:7px;display:grid;place-items:center;
  font-size:12px;flex:none;}
.grid2{display:grid;grid-template-columns:1.35fr 1fr;gap:12px;align-items:start;}

/* ── Hero ── */
.hero{
  position:relative;overflow:hidden;border-radius:var(--r);padding:18px 20px;
  background:linear-gradient(115deg,#E8F2FE 0%,#F3F8FF 45%,#EAF4FD 100%);
  box-shadow:var(--shadow);margin-bottom:12px;
  display:flex;align-items:center;gap:16px;
  border:1px solid rgba(10,132,255,.09);
}
.hero .glow{position:absolute;right:-50px;top:-70px;width:240px;height:240px;
  border-radius:50%;background:radial-gradient(circle,rgba(10,132,255,.13),transparent 70%);}
.hero .ibox{width:42px;height:42px;border-radius:11px;flex:none;display:grid;place-items:center;
  background:#fff;font-size:18px;box-shadow:0 2px 8px rgba(10,132,255,.16);}
.hero .k{font-size:10.5px;font-weight:600;color:var(--blue);letter-spacing:.02em;}
.hero .t{font-size:17px;font-weight:700;letter-spacing:-.3px;margin-top:1px;}
.hero .h{font-size:11.5px;color:var(--t2);margin-top:2px;}
.hero .go{margin-left:auto;height:34px;padding:0 20px;border:none;border-radius:9px;
  background:var(--blue);color:#fff;font:600 13px -apple-system,"PingFang SC";
  box-shadow:0 2px 10px rgba(10,132,255,.35);}

/* ── 图表 ── */
.chart{height:110px;display:flex;align-items:flex-end;gap:4px;}
.chart .bar{flex:1;border-radius:4px 4px 1px 1px;background:rgba(10,132,255,.16);
  position:relative;}
.chart .bar.hi{background:var(--blue);}
.chart-x{display:flex;gap:4px;margin-top:6px;}
.chart-x span{flex:1;text-align:center;font-size:9px;color:var(--t3);}

.ring-wrap{display:flex;align-items:center;gap:16px;}
.ring{width:88px;height:88px;border-radius:50%;flex:none;position:relative;
  display:grid;place-items:center;}
.ring::after{content:'';position:absolute;inset:9px;border-radius:50%;background:#fff;}
.ring .rv{position:relative;z-index:1;font-size:19px;font-weight:700;letter-spacing:-.5px;
  font-variant-numeric:tabular-nums;}
.ring .rv small{font-size:10px;color:var(--t3);font-weight:500;}
.legend{display:flex;flex-direction:column;gap:7px;font-size:12px;flex:1;}
.legend .li{display:flex;align-items:center;gap:7px;}
.legend .li .d{width:7px;height:7px;border-radius:2px;flex:none;}
.legend .li .v{margin-left:auto;font-weight:600;font-variant-numeric:tabular-nums;}

/* ── 进度列表 ── */
.plist{display:flex;flex-direction:column;}
.plist .pr{display:flex;align-items:center;gap:11px;padding:9px 0;
  border-bottom:1px solid var(--line2);font-size:12.5px;}
.plist .pr:last-child{border-bottom:none;}
.plist .pi{width:26px;height:26px;border-radius:7px;flex:none;display:grid;place-items:center;
  font-size:11px;font-weight:600;}
.plist .pn{flex:1;min-width:0;}
.plist .pn .pt{font-size:12.5px;}
.plist .pn .ps{font-size:10.5px;color:var(--t3);margin-top:1px;}
.plist .pb{width:88px;flex:none;}
.plist .pv{width:42px;text-align:right;font-size:11.5px;color:var(--t2);
  font-variant-numeric:tabular-nums;flex:none;}
.track{height:5px;border-radius:3px;background:rgba(0,0,0,.07);overflow:hidden;}
.track i{display:block;height:100%;border-radius:3px;}

/* ── 设置块 ── */
.setgrid{display:grid;grid-template-columns:1fr 1fr;gap:12px;}
.setblock{background:var(--card);border-radius:var(--r);box-shadow:var(--shadow);
  padding:15px 17px;display:flex;flex-direction:column;gap:11px;}
.setblock .sbi{width:30px;height:30px;border-radius:8px;display:grid;place-items:center;font-size:14px;}
.setblock h3{font-size:13px;font-weight:600;letter-spacing:-.1px;}
.setblock p{font-size:11.5px;color:var(--t2);line-height:1.5;}
.setblock .ctrl{margin-top:auto;display:flex;align-items:center;gap:10px;}

/* ── 控件 ── */
.switch{width:34px;height:20px;border-radius:10px;background:rgba(120,120,128,.26);
  position:relative;flex:none;transition:background 200ms cubic-bezier(.32,.72,0,1);}
.switch.on{background:var(--green);}
.switch::after{content:'';position:absolute;top:2px;left:2px;width:16px;height:16px;
  border-radius:50%;background:#fff;box-shadow:0 1px 2px rgba(0,0,0,.22);
  transition:left 200ms cubic-bezier(.32,.72,0,1);}
.switch.on::after{left:16px;}

.seg{display:inline-flex;padding:2px;border-radius:7px;background:rgba(0,0,0,.055);}
.seg span{padding:3px 11px;border-radius:5px;font-size:11.5px;color:var(--t2);}
.seg span.on{background:#fff;color:var(--text);font-weight:500;
  box-shadow:0 1px 2px rgba(0,0,0,.09);}

.field{height:28px;border-radius:7px;border:1px solid rgba(0,0,0,.12);background:#fff;
  padding:0 9px;font:12.5px -apple-system,"PingFang SC";color:var(--text);flex:1;min-width:0;}
.field::placeholder{color:var(--t3);}

.stepper{display:inline-flex;align-items:center;height:28px;border-radius:7px;
  border:1px solid rgba(0,0,0,.12);background:#fff;overflow:hidden;}
.stepper b{width:24px;height:100%;display:grid;place-items:center;
  color:var(--t2);font-weight:400;font-size:12px;background:rgba(0,0,0,.03);}
.stepper span{width:46px;text-align:center;font-size:12.5px;font-variant-numeric:tabular-nums;}

.btn{height:28px;padding:0 13px;border-radius:7px;border:1px solid rgba(0,0,0,.12);
  background:#fff;color:var(--text);font:12.5px -apple-system,"PingFang SC";
  box-shadow:0 .5px 1px rgba(0,0,0,.04);}
.btn.primary{background:var(--blue);color:#fff;border-color:transparent;font-weight:500;
  box-shadow:0 1px 4px rgba(10,132,255,.35);}

.chip{display:inline-flex;align-items:center;gap:4px;padding:2px 8px;border-radius:5px;
  font-size:10.5px;font-weight:500;}
.chip.ok{background:rgba(48,209,88,.13);color:#1B9E33;}
.chip.live{background:rgba(10,132,255,.11);color:var(--blue);}
.chip.wait{background:rgba(120,120,128,.11);color:var(--t2);}

.foot{padding:8px 26px;border-top:1px solid var(--line);font-size:10.5px;
  color:var(--t3);display:flex;align-items:center;background:rgba(255,255,255,.5);}
.foot .r{margin-left:auto;}
"""


def spark(vals, color="#0A84FF", w=56, h=20):
    mx = max(vals) or 1
    if len(vals) < 2:
        return ""
    pts = " ".join(f"{i*(w/(len(vals)-1)):.1f},{h-(v/mx)*(h-2):.1f}"
                   for i, v in enumerate(vals))
    return (f'<svg class="spark" width="{w}" height="{h}">'
            f'<polyline points="{pts}" fill="none" stroke="{color}" '
            f'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>')


DASHBOARD = f"""
<div class="ph">
  <h1>今年学时</h1>
  <div class="ps">曹书恒 · 2026 年度培训进度 · 上次同步 09:12</div>
</div>

<div class="stats c3">
  <div class="stat">
    <div class="sh"><span class="d" style="background:#0A84FF"></span>集中培训</div>
    <div class="sv">242.25<small>学时</small></div>
    <div class="sf">应训 90 · 已完成 269%</div>
    {spark([40,52,48,66,72,80,78,92])}
  </div>
  <div class="stat">
    <div class="sh"><span class="d" style="background:#30B0C7"></span>网络自学</div>
    <div class="sv">51<small>学时</small></div>
    <div class="sf">应训 50 · 已完成 102%</div>
    {spark([12,18,16,24,30,36,42,51], "#30B0C7")}
  </div>
  <div class="stat">
    <div class="sh"><span class="d" style="background:#FF9F0A"></span>本次已学</div>
    <div class="sv" style="color:#98989D">—<small>学时</small></div>
    <div class="sf">尚未开始</div>
  </div>
</div>

<div class="hero">
  <div class="glow"></div>
  <div class="ibox">📖</div>
  <div>
    <div class="k">当前任务</div>
    <div class="t">正在准备学习任务…</div>
    <div class="h">正在启动浏览器并读取课程列表</div>
  </div>
  <button class="go">开始学习</button>
</div>

<div class="grid2">
  <div class="card">
    <div class="ch">
      <div class="cic" style="background:rgba(10,132,255,.11);color:#0A84FF">▤</div>
      <h2>近 7 天学习</h2>
      <span class="m">累计 42.5 学时</span>
    </div>
    <div class="chart">
      <div class="bar" style="height:38%"></div>
      <div class="bar" style="height:62%"></div>
      <div class="bar hi" style="height:88%"></div>
      <div class="bar" style="height:54%"></div>
      <div class="bar" style="height:71%"></div>
      <div class="bar hi" style="height:96%"></div>
      <div class="bar" style="height:44%"></div>
    </div>
    <div class="chart-x">
      <span>周三</span><span>周四</span><span>周五</span><span>周六</span>
      <span>周日</span><span>周一</span><span>今天</span>
    </div>
  </div>

  <div class="card">
    <div class="ch">
      <div class="cic" style="background:rgba(48,176,199,.13);color:#30B0C7">◉</div>
      <h2>总完成度</h2>
    </div>
    <div class="ring-wrap">
      <div class="ring" style="background:conic-gradient(#0A84FF 0deg 302deg, #E8E8ED 302deg 360deg)">
        <div class="rv">84<small>%</small></div>
      </div>
      <div class="legend">
        <div class="li"><span class="d" style="background:#0A84FF"></span>集中培训<span class="v">269%</span></div>
        <div class="li"><span class="d" style="background:#30B0C7"></span>网络自学<span class="v">102%</span></div>
        <div class="li"><span class="d" style="background:#E8E8ED"></span>待完成<span class="v">—</span></div>
      </div>
    </div>
  </div>
</div>

<div class="card">
  <div class="ch">
    <div class="cic" style="background:rgba(191,90,242,.12);color:#BF5AF2">≡</div>
    <h2>学习进度</h2>
    <span class="m">4 门课程 · 1 门已完成</span>
  </div>
  <div class="plist">
    <div class="pr">
      <div class="pi" style="background:rgba(48,209,88,.15);color:#1B9E33">✓</div>
      <div class="pn"><div class="pt">数据安全概述</div><div class="ps">已完成 · 用时 12 分钟</div></div>
      <div class="pb"><div class="track"><i style="width:100%;background:#30D158"></i></div></div>
      <div class="pv">100%</div>
    </div>
    <div class="pr">
      <div class="pi" style="background:rgba(10,132,255,.12);color:#0A84FF">▶</div>
      <div class="pn"><div class="pt">个人信息保护实务</div><div class="ps">学习中 · 剩余 18 分钟</div></div>
      <div class="pb"><div class="track"><i style="width:46%;background:#0A84FF"></i></div></div>
      <div class="pv">46%</div>
    </div>
    <div class="pr">
      <div class="pi" style="background:rgba(0,0,0,.05);color:#98989D">○</div>
      <div class="pn"><div class="pt">客户信息合规要点</div><div class="ps">等待中</div></div>
      <div class="pb"><div class="track"><i style="width:0"></i></div></div>
      <div class="pv">—</div>
    </div>
    <div class="pr">
      <div class="pi" style="background:rgba(0,0,0,.05);color:#98989D">○</div>
      <div class="pn"><div class="pt">关键岗位风险防范</div><div class="ps">等待中</div></div>
      <div class="pb"><div class="track"><i style="width:0"></i></div></div>
      <div class="pv">—</div>
    </div>
  </div>
</div>
"""

ACCOUNT = """
<div class="ph">
  <h1>账号与登录</h1>
  <div class="ps">当前登录：曹书恒 · 会话有效</div>
</div>

<div class="card" style="display:flex;align-items:center;gap:14px">
  <div style="width:46px;height:46px;border-radius:50%;background:linear-gradient(160deg,#5AC8FA,#0A84FF);
    display:grid;place-items:center;color:#fff;font-size:18px;font-weight:600">曹</div>
  <div>
    <div style="font-size:15px;font-weight:600">曹书恒</div>
    <div style="font-size:11.5px;color:#6E6E73">caoshuheng.zj · 建行浙江省分行</div>
  </div>
  <span class="chip ok" style="margin-left:auto">● 已登录</span>
</div>

<div class="setgrid" style="margin-top:12px">
  <div class="setblock">
    <div class="sbi" style="background:rgba(10,132,255,.11);color:#0A84FF">👤</div>
    <h3>登录账号</h3>
    <p>用于自动登录建行学习平台</p>
    <div class="ctrl"><input class="field" value="caoshuheng.zj"></div>
  </div>
  <div class="setblock">
    <div class="sbi" style="background:rgba(255,55,95,.11);color:#FF375F">🔒</div>
    <h3>密码</h3>
    <p>保存在系统钥匙串中，不会明文存储</p>
    <div class="ctrl"><input class="field" type="password" value="password1234"></div>
  </div>
  <div class="setblock">
    <div class="sbi" style="background:rgba(48,209,88,.13);color:#1B9E33">⚡</div>
    <h3>自动登录</h3>
    <p>启动学习任务时自动完成登录</p>
    <div class="ctrl"><span class="switch on"></span><span style="font-size:12px;color:#6E6E73">已开启</span></div>
  </div>
  <div class="setblock">
    <div class="sbi" style="background:rgba(191,90,242,.12);color:#BF5AF2">🕘</div>
    <h3>会话状态</h3>
    <p>上次登录于今天 09:05，有效期 7 天</p>
    <div class="ctrl"><button class="btn">重新登录</button></div>
  </div>
</div>
"""

RUNTIME = """
<div class="ph">
  <h1>运行与浏览器</h1>
  <div class="ps">当前 5 线程 · 系统 Chrome · 无头模式</div>
</div>

<div class="stats c4">
  <div class="stat">
    <div class="sh"><span class="d" style="background:#0A84FF"></span>工作线程</div>
    <div class="sv">5</div>
    <div class="sf">建议 3–10</div>
  </div>
  <div class="stat">
    <div class="sh"><span class="d" style="background:#30B0C7"></span>浏览器</div>
    <div class="sv" style="font-size:17px;letter-spacing:-.3px;margin-top:10px">系统 Chrome</div>
    <div class="sf">无需下载</div>
  </div>
  <div class="stat">
    <div class="sh"><span class="d" style="background:#30D158"></span>运行模式</div>
    <div class="sv" style="font-size:17px;letter-spacing:-.3px;margin-top:10px">无头</div>
    <div class="sf">后台静默运行</div>
  </div>
  <div class="stat">
    <div class="sh"><span class="d" style="background:#FF9F0A"></span>内存占用</div>
    <div class="sv">412<small>MB</small></div>
    <div class="sf">5 个页面</div>
  </div>
</div>

<div class="setgrid">
  <div class="setblock">
    <div class="sbi" style="background:rgba(10,132,255,.11);color:#0A84FF">⚙</div>
    <h3>工作线程数</h3>
    <p>并发学习的课程数量。线程越多越快，但占用内存也越高。</p>
    <div class="ctrl">
      <div class="stepper"><b>−</b><span>5</span><b>+</b></div>
      <span style="font-size:11px;color:#98989D">建议 3–10</span>
    </div>
  </div>

  <div class="setblock">
    <div class="sbi" style="background:rgba(48,176,199,.13);color:#30B0C7">🌐</div>
    <h3>浏览器引擎</h3>
    <p>系统 Chrome 无需下载；内置 Chromium 首次使用需下载约 200MB。</p>
    <div class="ctrl"><div class="seg"><span class="on">系统 Chrome</span><span>内置 Chromium</span></div></div>
  </div>

  <div class="setblock">
    <div class="sbi" style="background:rgba(48,209,88,.13);color:#1B9E33">◐</div>
    <h3>无头模式</h3>
    <p>在后台运行浏览器，不显示窗口。关闭后可观察自动化过程。</p>
    <div class="ctrl"><span class="switch on"></span><span style="font-size:12px;color:#6E6E73">已开启</span></div>
  </div>

  <div class="setblock">
    <div class="sbi" style="background:rgba(120,120,128,.12);color:#6E6E73">📁</div>
    <h3>Chrome 路径</h3>
    <p>留空则自动检测系统中安装的 Chrome。</p>
    <div class="ctrl"><input class="field" placeholder="自动检测"><button class="btn">选择</button></div>
  </div>
</div>
"""

MODE = """
<div class="ph">
  <h1>学习方式</h1>
  <div class="ps">当前为自动模式 · 之后可随时切换</div>
</div>

<div class="setgrid" style="grid-template-columns:1fr 1fr">
  <div class="setblock" style="border:1.5px solid rgba(10,132,255,.45)">
    <div style="display:flex;align-items:center;gap:10px">
      <div class="sbi" style="background:rgba(10,132,255,.11);color:#0A84FF;width:34px;height:34px;font-size:16px">↻</div>
      <div><h3 style="font-size:14px">自动模式</h3></div>
      <span class="chip live" style="margin-left:auto">当前使用</span>
    </div>
    <p>自动寻找专题班，按学时目标学习。程序会按你设定的目标学时，自动筛选并完成课程。</p>
    <div style="display:flex;gap:6px;flex-wrap:wrap">
      <span class="chip ok">无需配置 URL</span>
      <span class="chip wait">按目标学时</span>
    </div>
    <div class="ctrl" style="margin-top:4px">
      <div class="track" style="flex:1"><i style="width:100%;background:#0A84FF"></i></div>
      <span style="font-size:11px;color:#0A84FF;font-weight:500">已启用</span>
    </div>
  </div>

  <div class="setblock">
    <div style="display:flex;align-items:center;gap:10px">
      <div class="sbi" style="background:rgba(191,90,242,.12);color:#BF5AF2;width:34px;height:34px;font-size:16px">↗</div>
      <div><h3 style="font-size:14px">手动模式</h3></div>
    </div>
    <p>指定专题班、训练营或课程链接，精确学习指定内容。适合补学或特定课程。</p>
    <div style="display:flex;gap:6px;flex-wrap:wrap">
      <span class="chip wait">需指定 URL</span>
      <span class="chip wait">精确控制</span>
    </div>
    <div class="ctrl" style="margin-top:4px">
      <button class="btn" style="width:100%">切换为手动模式</button>
    </div>
  </div>
</div>

<div class="card" style="margin-top:12px">
  <div class="ch"><h2>配置流程</h2></div>
  <div style="display:flex;align-items:center;gap:0;font-size:12px">
    <span class="chip ok">✓ 配置</span>
    <span style="flex:1;height:1px;background:rgba(48,209,88,.3);margin:0 6px"></span>
    <span class="chip ok">✓ 登录</span>
    <span style="flex:1;height:1px;background:rgba(10,132,255,.35);margin:0 6px"></span>
    <span class="chip live">3 学习方式</span>
    <span style="flex:1;height:1px;background:rgba(0,0,0,.08);margin:0 6px"></span>
    <span class="chip wait">4 目标</span>
  </div>
</div>
"""

EXAM = """
<div class="ph">
  <h1>考试答题</h1>
  <div class="ps">使用 DeepSeek 自动完成训练营随堂测试</div>
</div>

<div class="stats c4">
  <div class="stat">
    <div class="sh"><span class="d" style="background:#30D158"></span>自动答题</div>
    <div class="sv" style="font-size:17px;margin-top:10px">已开启</div>
    <div class="sf">遇考试自动作答</div>
  </div>
  <div class="stat">
    <div class="sh"><span class="d" style="background:#0A84FF"></span>作答模型</div>
    <div class="sv" style="font-size:15px;letter-spacing:0;margin-top:12px">deepseek-chat</div>
    <div class="sf">快速模式</div>
  </div>
  <div class="stat">
    <div class="sh"><span class="d" style="background:#FF9F0A"></span>交卷延时</div>
    <div class="sv">10–20<small>秒</small></div>
    <div class="sf">随机取值</div>
  </div>
  <div class="stat">
    <div class="sh"><span class="d" style="background:#BF5AF2"></span>历史通过率</div>
    <div class="sv">100<small>%</small></div>
    <div class="sf">共 12 场考试</div>
  </div>
</div>

<div class="setgrid">
  <div class="setblock">
    <div class="sbi" style="background:rgba(48,209,88,.13);color:#1B9E33">✓</div>
    <h3>自动答题开关</h3>
    <p>开启后，训练营课程页里的随堂测试会用 DeepSeek 自动作答并提交。</p>
    <div class="ctrl"><span class="switch on"></span><span style="font-size:12px;color:#6E6E73">已开启</span></div>
  </div>

  <div class="setblock">
    <div class="sbi" style="background:rgba(10,132,255,.11);color:#0A84FF">🔑</div>
    <h3>DeepSeek API Key</h3>
    <p>在 DeepSeek 开放平台申请。仅保存在本地。</p>
    <div class="ctrl"><input class="field" type="password" value="sk-abcd1234"><button class="btn">测试</button></div>
  </div>

  <div class="setblock">
    <div class="sbi" style="background:rgba(191,90,242,.12);color:#BF5AF2">◈</div>
    <h3>作答模型</h3>
    <p>chat 更快更省；reasoner 准确率更高但更慢。</p>
    <div class="ctrl"><div class="seg"><span class="on">chat</span><span>reasoner</span></div></div>
  </div>

  <div class="setblock">
    <div class="sbi" style="background:rgba(255,159,10,.14);color:#C77C00">⏱</div>
    <h3>交卷延时</h3>
    <p>每题耗时在区间内随机取，交卷前等待「题量 × 每题耗时」。</p>
    <div class="ctrl">
      <div class="stepper"><b>−</b><span>10</span><b>+</b></div>
      <span style="font-size:11px;color:#98989D">至</span>
      <div class="stepper"><b>−</b><span>20</span><b>+</b></div>
    </div>
  </div>
</div>
"""

APPEARANCE = """
<div class="ph">
  <h1>外观</h1>
  <div class="ps">主题、显示与软件更新</div>
</div>

<div class="stats c3">
  <div class="stat">
    <div class="sh"><span class="d" style="background:#0A84FF"></span>当前主题</div>
    <div class="sv" style="font-size:17px;margin-top:10px">跟随系统</div>
    <div class="sf">当前为浅色</div>
  </div>
  <div class="stat">
    <div class="sh"><span class="d" style="background:#30D158"></span>应用版本</div>
    <div class="sv" style="font-size:22px;margin-top:8px">2.4.38</div>
    <div class="sf">已是最新版本</div>
  </div>
  <div class="stat">
    <div class="sh"><span class="d" style="background:#BF5AF2"></span>引擎状态</div>
    <div class="sv" style="font-size:17px;margin-top:10px">已就绪</div>
    <div class="sf">Python 3.9 · playwright</div>
  </div>
</div>

<div class="setgrid">
  <div class="setblock">
    <div class="sbi" style="background:rgba(10,132,255,.11);color:#0A84FF">◐</div>
    <h3>主题</h3>
    <p>选择界面配色，或跟随系统设置自动切换。</p>
    <div class="ctrl"><div class="seg"><span class="on">跟随系统</span><span>浅色</span><span>深色</span></div></div>
  </div>

  <div class="setblock">
    <div class="sbi" style="background:rgba(48,176,199,.13);color:#30B0C7">🌊</div>
    <h3>侧栏装饰</h3>
    <p>在侧栏底部显示水波纹与品牌签名。</p>
    <div class="ctrl"><span class="switch on"></span><span style="font-size:12px;color:#6E6E73">已开启</span></div>
  </div>

  <div class="setblock">
    <div class="sbi" style="background:rgba(255,159,10,.14);color:#C77C00">⤢</div>
    <h3>界面缩放</h3>
    <p>调整整体界面尺寸，适合高分辨率屏幕。</p>
    <div class="ctrl"><div class="seg"><span>90%</span><span class="on">100%</span><span>110%</span></div></div>
  </div>

  <div class="setblock">
    <div class="sbi" style="background:rgba(48,209,88,.13);color:#1B9E33">↓</div>
    <h3>软件更新</h3>
    <p>当前已是 2.4.38，启动时会自动检查新版本。</p>
    <div class="ctrl"><button class="btn">检查更新</button></div>
  </div>
</div>
"""

NAV = [
    ("group", "学习", None),
    ("dashboard", "◪", "仪表盘"),
    ("mode", "▤", "学习方式"),
    ("exam", "☑", "考试答题"),
    ("group", "应用", None),
    ("account", "◔", "账号与登录"),
    ("runtime", "⚙", "运行与浏览器"),
    ("appearance", "◐", "外观"),
]

PAGES = [
    ("dashboard", DASHBOARD, "仪表盘"),
    ("account", ACCOUNT, "账号与登录"),
    ("runtime", RUNTIME, "运行与浏览器"),
    ("mode", MODE, "学习方式"),
    ("exam", EXAM, "考试答题"),
    ("appearance", APPEARANCE, "外观"),
]


def build() -> str:
    nav_html = ""
    for item in NAV:
        if item[0] == "group":
            nav_html += f'        <div class="grp">{item[1]}</div>\n'
            continue
        k, icon, label = item
        cls = " on" if k == "dashboard" else ""
        nav_html += (f'        <div class="ni{cls}" data-k="{k}">'
                     f'<span class="ic">{icon}</span>{label}</div>\n')

    pages_html = ""
    crumbs = {}
    for k, body, crumb in PAGES:
        attr = "" if k == "dashboard" else " hidden"
        pages_html += f'\n      <div class="cnt" id="page-{k}"{attr}>\n{body}\n      </div>'
        crumbs[k] = crumb

    import json
    crumb_json = json.dumps(crumbs, ensure_ascii=False)

    head = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>润物 Moisten · 设计原型 v3</title>
<style>""" + CSS + """</style>
</head>
<body>
<div class="app">
  <aside class="rail">
    <div class="brand">
      <div class="logo">润</div>
      <div><div class="bname">润物</div><div class="btag">Moisten</div></div>
    </div>
""" + nav_html + """  </aside>

  <div class="main">
    <div class="topbar">
      <div class="crumb">润物 <span style="opacity:.5">›</span> <b id="crumb">仪表盘</b></div>
      <div class="right">
        <div class="search">🔍 搜索</div>
        <div class="ibtn">◔</div>
      </div>
    </div>"""

    tail = """
    <div class="foot">
      <span>润物 Moisten v2.4.38 · 学而不止 · 润物无声</span>
      <span class="r">今天也在进步 ♡</span>
    </div>
  </div>
</div>
<script>
var crumbs = """ + crumb_json + """;
document.querySelectorAll('.ni').forEach(function (el) {
  el.addEventListener('click', function () {
    document.querySelectorAll('.ni').forEach(function (n) { n.classList.remove('on'); });
    el.classList.add('on');
    document.querySelectorAll('.cnt').forEach(function (c) { c.hidden = true; });
    document.getElementById('page-' + el.dataset.k).hidden = false;
    document.getElementById('crumb').textContent = crumbs[el.dataset.k];
  });
});
</script>
</body>
</html>
"""
    return head + pages_html + tail


if __name__ == "__main__":
    out = pathlib.Path(__file__).with_name("prototype_v3.html")
    html = build()
    out.write_text(html, encoding="utf-8")
    print("已生成", out, len(html), "字符")