"""生成 Moisten 原生设计原型（六页完整版）。

单独重写而非打补丁：之前的 HTML 反复修补导致标签嵌套错乱，
这里由 Python 生成结构，保证 div 配平。
"""

PAGES = {}

PAGES["dashboard"] = """
<div class="hd">
  <div>
    <div class="greet">专注学习 · 持续成长</div>
    <h1>润物 Moisten<small>v2.4.37</small></h1>
  </div>
  <div class="tools">
    <div class="pill">自动模式</div>
    <div class="pill ok">准备中</div>
    <div class="timer">00:00:00</div>
    <div class="vdiv"></div>
    <div class="tbtn">⏸</div>
    <div class="vdiv"></div>
    <div class="tbtn">☁</div>
    <div class="vdiv"></div>
    <div class="tbtn">☰</div>
  </div>
</div>

<div class="hero">
  <div class="deco"></div>
  <div class="ibox">📖</div>
  <div>
    <div class="kick">当前任务</div>
    <div class="ttl">正在准备学习任务…</div>
    <div class="hint">正在启动浏览器并读取课程列表</div>
  </div>
  <div class="right">
    <div class="a">在真实的场景中</div>
    <div class="b">遇见更大的可能</div>
  </div>
</div>

<div class="row2">
  <div class="card">
    <div class="ch">
      <div class="cic">◷</div>
      <div class="ct">训练学时</div>
      <div class="cm">更新: 09:12</div>
    </div>
    <div class="metrics">
      <div class="m">
        <div class="mi">🎓</div><div class="ml">集中培训</div>
        <div class="mv has">242.25 <span class="mu">学时</span></div>
      </div>
      <div class="m">
        <div class="mi">🖥</div><div class="ml">网络自学</div>
        <div class="mv has">51 <span class="mu">学时</span></div>
      </div>
      <div class="m">
        <div class="mi">＋</div><div class="ml">本次已学</div>
        <div class="mv">— <span class="mu">学时</span></div>
      </div>
    </div>
  </div>

  <div class="card">
    <div class="ch">
      <div class="cic">◎</div>
      <div class="ct">学习目标</div>
    </div>
    <div class="goal">
      <div class="gcol">
        <div class="gt">网络总 50 学时</div>
        <div class="gtrk"><i style="width:100%"></i></div>
        <div class="gh">按计划完成学习任务，持续提升专业能力</div>
      </div>
      <div class="ring"><span>100%</span></div>
    </div>
  </div>
</div>

<div class="card tbl">
  <div class="ch">
    <div class="cic">▤</div>
    <div class="ct">学习进度</div>
    <div class="cm">⋯</div>
  </div>
  <table>
    <thead><tr><th>#</th><th>课程</th><th>进度</th><th>预计</th><th>状态</th></tr></thead>
    <tbody>
      <tr><td class="n">1</td><td>数据安全概述</td>
        <td><div class="pbar"><i style="width:100%"></i></div></td>
        <td class="n">12m</td><td><span class="st done">已完成</span></td></tr>
      <tr><td class="n">2</td><td>个人信息保护实务</td>
        <td><div class="pbar"><i style="width:46%"></i></div></td>
        <td class="n">18m</td><td><span class="st act">学习中</span></td></tr>
      <tr><td class="n">3</td><td>客户信息合规要点</td>
        <td><div class="pbar"><i style="width:0%"></i></div></td>
        <td class="n">—</td><td><span class="st wait">等待中</span></td></tr>
      <tr><td class="n">4</td><td>关键岗位风险防范</td>
        <td><div class="pbar"><i style="width:0%"></i></div></td>
        <td class="n">—</td><td><span class="st wait">等待中</span></td></tr>
    </tbody>
  </table>
</div>
"""

PAGES["account"] = """
<div class="page">
  <div class="ph">
    <div class="eye">润物 MOISTEN</div>
    <h1>账号登录</h1>
    <div class="ps">管理账号、登录方式和当前会话</div>
  </div>
  <div class="card">
    <div class="ch"><div class="ct">账号信息</div></div>
    <div class="frow"><label>账号</label><input class="finp" value="caoshuheng.zj"></div>
    <div class="frow"><label>密码</label><input class="finp" type="password" value="password123"></div>
  </div>
  <div class="card" style="margin-top:14px">
    <div class="ch"><div class="ct">登录方式</div></div>
    <div class="radios">
      <label><span class="radio on"></span>自动登录</label>
      <label><span class="radio"></span>手动登录</label>
    </div>
  </div>
  <div class="footbar">
    <button class="btn">⏻ 保存并重新登录</button>
  </div>
</div>
"""

PAGES["runtime"] = """
<div class="page">
  <div class="ph">
    <div class="eye">润物 MOISTEN</div>
    <h1>运行与浏览器</h1>
    <div class="ps">调整 worker、浏览器和启动方式</div>
  </div>
  <div class="card">
    <div class="ch"><div class="ct">工作线程数</div></div>
    <div class="stepline">
      <div class="stepper"><b>⌃</b><span>5</span><b>⌄</b></div>
      <span class="lbl">个线程</span>
      <span class="fhint">建议 3-10</span>
    </div>
  </div>
  <div class="card" style="margin-top:14px">
    <div class="ch"><div class="ct">浏览器设置</div></div>
    <div class="frow"><label>无头模式</label><span class="tg on"></span><span class="tgl">后台运行</span></div>
    <div class="frow"><label>浏览器引擎</label><span class="tg on"></span><span class="tgl">本地 Chrome</span></div>
    <div class="fnote">内置 Chromium 首次使用会自动下载（约 200MB）；本地 Chrome 无需下载</div>
    <div class="frow"><label>Chrome 路径</label>
      <input class="finp" placeholder="留空自动检测">
      <button class="btn ghost">浏览</button>
    </div>
  </div>
  <div class="footbar"><button class="btn">▤ 保存</button></div>
</div>
"""

PAGES["mode"] = """
<div class="page">
  <div class="ph">
    <div class="eye">润物 MOISTEN</div>
    <h1>选择模式</h1>
    <div class="ps">选择学习方式，后续可在设置中切换</div>
  </div>
  <div class="steps">
    <span class="sp">01 配置</span><span class="ar">›</span>
    <span class="sp">02 登录</span><span class="ar">›</span>
    <span class="sp on">03 学习方式</span><span class="ar">›</span>
    <span class="sp">04 目标</span>
  </div>
  <div class="note">当前模式：自动模式（两模式互斥，切换会清空另一种模式的设置）</div>
  <div class="card">
    <div class="ch"><div class="ct">自动模式</div></div>
    <div class="pd">自动寻找专题班，按学时目标学习</div>
    <div class="pf">适合：需要完成学时目标的日常挂机学习</div>
    <div class="pa"><button class="btn">▷ 选择自动模式</button></div>
  </div>
  <div class="card" style="margin-top:14px">
    <div class="ch"><div class="ct">手动模式</div></div>
    <div class="pd">指定专题班、训练营或课程 URL，精确学习</div>
    <div class="pf">适合：学习特定课程、补学指定内容</div>
    <div class="pa"><button class="btn">↗ 选择手动模式</button></div>
  </div>
</div>
"""

PAGES["exam"] = """
<div class="page">
  <div class="ph">
    <div class="eye">润物 MOISTEN</div>
    <h1>考试设置</h1>
    <div class="ps">配置训练营考试的自动答题能力</div>
  </div>
  <div class="card">
    <div class="ch"><div class="ct">考试自动答题（DeepSeek）</div></div>
    <div class="frow"><label>训练营考试</label><span class="tg"></span><span class="tgl">关闭</span></div>
    <div class="frow"><label>API Key</label>
      <input class="finp w320" placeholder="sk-... （DeepSeek 开放平台申请）">
      <span class="eye-s">◉</span>
    </div>
    <div class="frow"><label>模型</label>
      <input class="finp w180" value="deepseek-flash">
      <span class="tg"></span><span class="tgl">快速作答</span>
      <button class="btn ghost" style="margin-left:10px">测试连接</button>
    </div>
    <div class="fnote">开启后，训练营课程页里的「随堂测试」会用 DeepSeek 自动答题并提交</div>
    <div class="frow"><label>交卷延时</label>
      <div class="stepper"><b>⌃</b><span>10</span><b>⌄</b></div>
      <span class="tilde">~</span>
      <div class="stepper"><b>⌃</b><span>20</span><b>⌄</b></div>
      <span class="lbl">秒/题</span>
      <span class="fhint">按题量随机延时后交卷，避免提交过快</span>
    </div>
    <div class="fnote">每题耗时在该区间内随机取一个值，交卷前等待「题量 × 每题耗时」</div>
  </div>
  <div class="footbar"><button class="btn">▤ 保存</button></div>
</div>
"""

PAGES["appearance"] = """
<div class="page">
  <div class="ph">
    <div class="eye">润物 MOISTEN</div>
    <h1>外观设置</h1>
    <div class="ps">主题与界面显示</div>
  </div>
  <div class="card">
    <div class="ch"><div class="ct">主题</div></div>
    <div class="frow"><label>外观</label>
      <div class="seg"><span class="on">浅色</span><span>深色</span><span>跟随系统</span></div>
    </div>
  </div>
  <div class="card" style="margin-top:14px">
    <div class="ch"><div class="ct">显示</div></div>
    <div class="frow"><label>侧栏水波</label><span class="tg on"></span><span class="tgl">开启</span></div>
    <div class="frow"><label>界面缩放</label><input class="finp w120" value="100%"></div>
  </div>
</div>
"""

NAV = [("dashboard", "⌂", "仪表盘"), ("account", "◔", "账号登录"),
       ("runtime", "⚙", "运行与浏览器"), ("mode", "⌗", "学习方式"),
       ("exam", "☑", "考试设置"), ("appearance", "◑", "外观设置")]

CSS = r"""
:root{
  --page:#EDF7FC; --surface:#FFFFFF; --surface-alt:#F2F7FB; --border:#DCE8F2;
  --text:#0B2347; --muted:#7690AF; --accent:#2B83F6; --accent-soft:#E4F0FF;
  --accent-strong:#0D5CC4; --success:#18B8B4; --warning:#E5A04F; --danger:#FF6E6A;
  --shadow:0 8px 30px rgba(25,72,120,.10), 0 2px 8px rgba(25,72,120,.06);
}
*{margin:0;padding:0;box-sizing:border-box;}
html,body{height:100%;}
body{
  font:13px/1.5 -apple-system,"SF Pro Text","PingFang SC",sans-serif;
  color:var(--text);-webkit-font-smoothing:antialiased;
  background:var(--page);overflow:hidden;
}
.app{display:flex;height:100%;}

/* 侧栏 */
.rail{
  width:228px;flex:none;position:relative;overflow:hidden;
  background:linear-gradient(180deg,#F7FBFE 0%, #EAF4FB 100%);
  border-right:1px solid var(--border);display:flex;flex-direction:column;
  padding:18px 0 0;
}
.brand{display:flex;align-items:center;gap:11px;padding:0 20px 4px;}
.logo{
  width:38px;height:38px;border-radius:10px;flex:none;display:grid;place-items:center;
  background:linear-gradient(150deg,#7CC6F5,#2B83F6);color:#fff;font-size:17px;
  box-shadow:0 4px 12px rgba(43,131,246,.30);
}
.bname{font-size:16px;font-weight:700;letter-spacing:-.2px;line-height:1.15;}
.btag{font-size:10.5px;color:var(--muted);margin-top:1px;letter-spacing:.02em;}
.nav{display:flex;flex-direction:column;gap:6px;padding:14px 12px 0;}
.ni{
  display:flex;align-items:center;gap:11px;padding:9px 12px;border-radius:10px;
  font-size:13.5px;color:var(--text);cursor:default;position:relative;
  transition:background 130ms ease;
}
.ni .ic{width:19px;height:19px;flex:none;display:grid;place-items:center;
  font-size:15px;color:var(--accent);}
.ni:hover{background:rgba(43,131,246,.07);}
.ni.on{background:var(--accent-soft);color:var(--accent-strong);font-weight:600;}
.ni.on::before{
  content:'';position:absolute;left:0;top:50%;transform:translateY(-50%);
  width:3px;height:18px;border-radius:0 2px 2px 0;background:var(--accent);
}
.waves{position:absolute;left:0;right:0;bottom:0;height:200px;pointer-events:none;}
.sign{position:absolute;left:20px;bottom:12px;pointer-events:none;}
.sign div{font-size:12px;font-style:italic;color:#7096B5;line-height:1.7;opacity:.85;}
.sign div:last-child{padding-left:26px;}

/* 主区 */
.main{flex:1;display:flex;flex-direction:column;min-width:0;min-height:0;}
.cnt{flex:1;min-height:0;overflow-y:auto;padding:22px 26px 26px;}

/* 头部 */
.hd{display:flex;align-items:flex-end;gap:12px;margin-bottom:16px;}
.hd .greet{font-size:12.5px;color:var(--muted);margin-bottom:1px;}
.hd h1{font-size:28px;font-weight:800;letter-spacing:-.9px;line-height:1.15;}
.hd h1 small{font-size:13px;font-weight:600;color:#91A9C2;
  letter-spacing:0;vertical-align:1px;margin-left:3px;}
.hd .tools{margin-left:auto;display:flex;align-items:center;gap:10px;}
.pill{
  height:30px;padding:0 13px;border-radius:15px;display:flex;align-items:center;
  font-size:12px;font-weight:600;gap:6px;
  background:var(--surface);border:1px solid var(--border);color:var(--muted);
}
.pill.ok{background:rgba(24,184,180,.10);border-color:rgba(24,184,180,.28);color:var(--success);}
.timer{
  height:30px;min-width:78px;border-radius:15px;display:grid;place-items:center;
  background:var(--surface);border:1px solid var(--border);
  font:600 13.5px ui-monospace,"SF Mono",monospace;font-variant-numeric:tabular-nums;
}
.tbtn{width:32px;height:30px;border-radius:8px;display:grid;place-items:center;
  color:var(--muted);font-size:15px;}
.tbtn:hover{background:rgba(43,131,246,.08);color:var(--accent);}
.vdiv{width:1px;height:18px;background:var(--border);}

/* Hero */
.hero{
  position:relative;overflow:hidden;
  background:linear-gradient(100deg,#E8F4FE 0%,#F4FAFF 58%,#EAF6FD 100%);
  border-radius:20px;padding:18px 22px;display:flex;align-items:center;gap:16px;
  box-shadow:var(--shadow);
}
.hero .ibox{
  width:44px;height:44px;border-radius:12px;flex:none;display:grid;place-items:center;
  background:rgba(255,255,255,.85);font-size:19px;color:#256BD3;
  box-shadow:0 2px 8px rgba(37,107,211,.14);
}
.hero .kick{font-size:11px;font-weight:700;color:var(--accent-strong);letter-spacing:.04em;}
.hero .ttl{font-size:19px;font-weight:800;letter-spacing:-.35px;margin-top:2px;}
.hero .hint{font-size:12px;color:var(--muted);margin-top:3px;}
.hero .right{margin-left:auto;text-align:right;}
.hero .right .a{font-size:17px;font-weight:800;letter-spacing:-.3px;}
.hero .right .b{font-size:11.5px;color:var(--muted);margin-top:1px;}
.hero .deco{position:absolute;right:-30px;top:-40px;width:200px;height:200px;
  border-radius:50%;background:radial-gradient(circle,rgba(43,131,246,.10),transparent 68%);}

/* 卡片 */
.row2{display:grid;grid-template-columns:1.15fr .85fr;gap:14px;margin-top:14px;}
.card{background:var(--surface);border-radius:18px;box-shadow:var(--shadow);padding:16px 18px;}
.ch{display:flex;align-items:center;gap:8px;margin-bottom:12px;}
.ch .cic{width:26px;height:26px;border-radius:8px;display:grid;place-items:center;
  background:var(--accent-soft);color:var(--accent);font-size:13px;flex:none;}
.ch .ct{font-size:16px;font-weight:800;letter-spacing:-.25px;}
.ch .cm{margin-left:auto;font-size:11.5px;color:var(--muted);}

/* 学时三栏 */
.metrics{display:grid;grid-template-columns:1fr 1fr 1fr;align-items:center;}
.m{text-align:center;padding:2px 0;position:relative;}
.m+.m::before{content:'';position:absolute;left:0;top:8%;height:84%;width:1px;background:var(--border);}
.m .mi{font-size:19px;margin-bottom:5px;}
.m .ml{font-size:12px;font-weight:600;}
.m .mv{font-size:14px;font-weight:800;color:var(--muted);margin-top:2px;
  font-variant-numeric:tabular-nums;}
.m .mv.has{color:var(--text);}
.mu{font-size:11px;font-weight:600;color:var(--muted);}

/* 目标 */
.goal{display:flex;align-items:center;gap:16px;}
.gcol{flex:1;min-width:0;}
.gt{font-size:12.5px;color:var(--muted);margin-bottom:8px;}
.gtrk{height:7px;border-radius:4px;background:var(--surface-alt);overflow:hidden;
  box-shadow:inset 0 1px 2px rgba(25,72,120,.06);}
.gtrk i{display:block;height:100%;border-radius:4px;
  background:linear-gradient(90deg,#2B83F6,#63B3F7);}
.gh{font-size:11px;color:var(--muted);margin-top:9px;line-height:1.5;}
.ring{
  width:76px;height:76px;border-radius:50%;flex:none;position:relative;
  background:conic-gradient(#2B83F6 0deg, #63B3F7 0deg, #E9F1F8 0deg 360deg);
  display:grid;place-items:center;
}
.ring::after{content:'';position:absolute;inset:8px;border-radius:50%;background:#fff;}
.ring span{position:relative;z-index:1;font-size:15px;font-weight:800;}

/* 表格 */
.tbl{margin-top:14px;}
.tbl table{width:100%;border-collapse:collapse;}
.tbl th{text-align:left;font-size:11.5px;font-weight:600;color:var(--muted);
  padding:0 10px 9px;border-bottom:1px solid var(--border);}
.tbl th:nth-child(1){width:44px;}
.tbl th:nth-child(3){width:130px;}
.tbl th:nth-child(4){width:64px;}
.tbl th:nth-child(5){width:92px;}
.tbl td{padding:11px 10px;border-bottom:1px solid #F1F6FA;font-size:12.5px;}
.tbl tr:last-child td{border-bottom:none;}
.tbl td.n{color:var(--muted);font-variant-numeric:tabular-nums;}
.pbar{height:5px;border-radius:3px;background:var(--surface-alt);overflow:hidden;}
.pbar i{display:block;height:100%;background:var(--accent);border-radius:3px;}
.st{display:inline-block;padding:3px 11px;border-radius:12px;font-size:11.5px;font-weight:600;}
.st.wait{background:#F1F5F9;color:#8496A8;}
.st.act{background:rgba(43,131,246,.12);color:var(--accent);}
.st.done{background:rgba(24,184,180,.13);color:var(--success);}

/* 页脚 */
.foot{padding:9px 26px;border-top:1px solid var(--border);display:flex;
  align-items:center;font-size:11px;color:var(--muted);background:rgba(255,255,255,.55);}
.foot .r{margin-left:auto;}

/* 通用页头 */
.page{display:flex;flex-direction:column;min-height:100%;}
.ph{margin-bottom:18px;}
.ph .eye{font-size:11px;font-weight:700;color:var(--accent);letter-spacing:.06em;margin-bottom:3px;}
.ph h1{font-size:26px;font-weight:800;letter-spacing:-.8px;line-height:1.2;}
.ph .ps{font-size:12.5px;color:var(--muted);margin-top:3px;}

/* 步骤条 */
.steps{display:flex;align-items:center;gap:8px;margin-bottom:14px;font-size:11.5px;color:var(--muted);}
.steps .sp{padding:4px 11px;border-radius:12px;}
.steps .sp.on{background:var(--accent-soft);color:var(--accent-strong);font-weight:700;}
.steps .ar{opacity:.45;}

/* 提示条 */
.note{background:var(--accent-soft);border-radius:10px;padding:9px 14px;
  font-size:12px;color:var(--accent-strong);margin-bottom:14px;}

/* 表单 */
.frow{display:flex;align-items:center;gap:10px;padding:9px 0;min-height:38px;font-size:13px;}
.frow+.frow{border-top:1px solid #F1F6FA;}
.frow>label{width:96px;flex:none;font-size:12.5px;}
.finp{height:30px;border-radius:9px;border:1px solid var(--border);background:#fff;
  padding:0 10px;font:12.5px -apple-system,"PingFang SC";color:var(--text);flex:1;min-width:0;}
.finp::placeholder{color:#A9BBCB;}
.finp.w320{flex:0 0 320px;}
.finp.w180{flex:0 0 180px;}
.finp.w120{flex:0 0 120px;}
.fnote{font-size:11px;color:var(--muted);padding:2px 0 8px 106px;line-height:1.6;}
.fhint{font-size:11.5px;color:var(--muted);}
.lbl{font-size:12.5px;}
.tilde{color:var(--muted);}
.eye-s{color:var(--muted);}

/* 步进器 */
.stepline{display:flex;align-items:center;gap:14px;padding:4px 0 8px;}
.stepper{display:inline-flex;align-items:center;height:30px;border-radius:9px;
  border:1px solid var(--border);background:#fff;overflow:hidden;}
.stepper span{width:68px;text-align:center;font-size:12.5px;font-variant-numeric:tabular-nums;}
.stepper b{width:24px;text-align:center;color:var(--muted);font-weight:400;font-size:11px;}

/* 开关 */
.tg{width:36px;height:21px;border-radius:11px;background:rgba(120,120,128,.28);
  position:relative;flex:none;transition:background 180ms ease;}
.tg.on{background:var(--success);}
.tg::after{content:'';position:absolute;top:2px;left:2px;width:17px;height:17px;border-radius:50%;
  background:#fff;box-shadow:0 1px 2px rgba(0,0,0,.22);
  transition:left 180ms cubic-bezier(.32,.72,0,1);}
.tg.on::after{left:17px;}
.tgl{font-size:12.5px;color:var(--muted);}

/* 单选 */
.radios{display:flex;gap:26px;padding:6px 0 4px;font-size:12.5px;}
.radios label{display:flex;align-items:center;gap:8px;}
.radio{width:15px;height:15px;border-radius:50%;border:1.5px solid #B9C9D8;
  display:inline-block;position:relative;flex:none;}
.radio.on{border-color:var(--success);border-width:4px;}

/* 按钮 */
.btn{height:34px;padding:0 18px;border-radius:11px;border:none;
  background:var(--success);color:#fff;font:700 13px -apple-system,"PingFang SC";
  display:inline-flex;align-items:center;gap:7px;cursor:default;
  box-shadow:0 2px 8px rgba(24,184,180,.32);
  transition:transform 90ms ease,filter 90ms ease;}
.btn:active{transform:scale(.985);filter:brightness(.94);}
.btn.ghost{background:#fff;color:var(--text);border:1px solid var(--border);
  box-shadow:0 1px 2px rgba(25,72,120,.06);font-weight:600;}
.footbar{display:flex;align-items:center;gap:12px;margin-top:auto;padding-top:16px;}

/* 选择卡片 */
.pd{font-size:12.5px;margin-bottom:2px;}
.pf{font-size:11.5px;color:var(--muted);}
.pa{margin-top:14px;display:flex;justify-content:center;}

/* 分段控件 */
.seg{display:inline-flex;background:rgba(120,120,128,.12);border-radius:8px;padding:2px;}
.seg span{padding:5px 16px;border-radius:6px;font-size:12.5px;color:var(--muted);}
.seg span.on{background:#fff;color:var(--text);font-weight:500;
  box-shadow:0 1px 2px rgba(0,0,0,.10);}
"""


def build() -> str:
    nav_html = "\n".join(
        f'      <div class="ni{" on" if k == "dashboard" else ""}" data-k="{k}">'
        f'<span class="ic">{i}</span>{t}</div>'
        for k, i, t in NAV)

    pages_html = ""
    for k, _i, _t in NAV:
        # 用 hidden 属性控制显隐，避免内联 display 覆盖 CSS
        attr = "" if k == "dashboard" else " hidden"
        pages_html += (f'\n    <div class="cnt" id="page-{k}"{attr}>\n'
                       f'{PAGES[k]}\n    </div>')

    head = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>Moisten 原生设计原型</title>
<style>""" + CSS + """</style>
</head>
<body>
<div class="app">

  <aside class="rail">
    <div class="brand">
      <div class="logo">📖</div>
      <div>
        <div class="bname">润物</div>
        <div class="btag">Moisten</div>
      </div>
    </div>
    <div class="nav">
""" + nav_html + """
    </div>
    <svg class="waves" viewBox="0 0 228 200" preserveAspectRatio="none">
      <path d="M0,120 Q40,86 78,124 T150,118 T228,100 L228,200 L0,200 Z"
            fill="rgba(164,215,247,.30)"/>
      <path d="M0,150 Q50,120 96,152 T176,144 T228,132 L228,200 L0,200 Z"
            fill="rgba(91,181,235,.16)"/>
    </svg>
    <div class="sign"><div>如水润物</div><div>向知而行</div></div>
  </aside>

  <div class="main">"""

    tail = """
    <div class="foot">
      <span>润物 Moisten v2.4.37 &nbsp;|&nbsp; 学而不止 · 润物无声</span>
      <span class="r">今天也在进步 ♡</span>
    </div>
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
    out.write_text(build(), encoding="utf-8")
    print("已生成", out, len(build()), "字符")