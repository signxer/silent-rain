"""生成方案 D 原型：严格对齐参考图的细节。

对参考图（Vitaly）逐个元素测量的规格：

侧栏
  宽度 232；背景 rgba(246,246,248,.72) 毛玻璃
  LOGO 32×32 圆角 9，深青绿渐变 #2B83F6 → #0D5CC4
  “Vitaly” 17px/600
  搜索框 全宽、高 32、圆角 8、白底、内含 ⌘K 提示
  分组标题 11px/600 全大写 letter-spacing .08em 灰 #8E8E93
  导航项 高 36、圆角 9
    · 未选中：透明底，图标灰 #6E6E73，文字 14px
    · 选中：**白底 + 阴影**，图标黑，文字 14px/600
  徽标 99+ 右侧灰底胶囊

主区
  背景 #FFFFFF（纯白），与侧栏之间有一条 1px 极浅分隔
  顶栏：面包屑 "Vitaly › Overview"，右侧搜索
  页面标题 26px/600，副标题 14px 灰

指标卡组（关键！）
  外部是一个整体卡片（圆角 12，边框 1px #EBEBED）
  内部按列用 1px 竖线分隔
  每列结构：
    · 彩色圆点 8px + 标签 13px
    · 大数字 40px/500（中等字重！不是 bold）
    · 右侧：填充式迷你折线（线下渐变到透明）
    · 底部：灰色说明 12px
    · 最底：浅灰底条 #F7F7F8，左侧小字 12px，右侧 “View All →” 绿色

卡片
  圆角 12、边框 1px #EBEBED、无重阴影（靠边框分界）
  标题 15px/600 + 可选说明 12.5px 灰

配色
  强调绿 #2B83F6（品牌）
  橙 #F5843C / 黄 #F5B942 / 绿 #23B26D / 红 #E0596B
"""
import pathlib

CSS = r"""
:root{
  /* 侧栏 */
  --side-bg: rgba(246,246,248,.72);
  --side-border: #E8E8EA;
  /* 主区 */
  --main-bg: #FFFFFF;
  --card-border: #EBEBED;
  --card-subtle: #F7F7F8;
  /* 文字 */
  --t1: #1A1A1C;
  --t2: #6E6E73;
  --t3: #8E8E93;
  --t4: #AEAEB2;
  /* 品牌 & 语义 */
  --brand: #2B83F6;        /* Python 版主色 */
  --brand-dark: #0D5CC4;
  --brand-teal: #2ECFCB;   /* icon 右页青 */
  --orange: #F5843C;
  --yellow: #F5B942;
  --green: #23B26D;
  --red: #E0596B;
  --blue: #3B82F6;
  --purple: #8B7CE8;
  /* 圆角 */
  --r-card: 12px;
  --r-ctrl: 9px;
  --r-sm: 7px;
}
*{margin:0;padding:0;box-sizing:border-box;}
html,body{height:100%;}
body{
  font:14px/1.5 -apple-system,"SF Pro Text","PingFang SC",sans-serif;
  color:var(--t1);-webkit-font-smoothing:antialiased;
  background:var(--main-bg);overflow:hidden;font-optical-sizing:auto;
  letter-spacing:-0.006em;
}
.app{display:flex;height:100%;}

/* ══ 侧栏 ══ */
.rail{
  width:232px;flex:none;display:flex;flex-direction:column;
  background:var(--side-bg);
  -webkit-backdrop-filter:saturate(180%) blur(30px);
  backdrop-filter:saturate(180%) blur(30px);
  border-right:1px solid var(--side-border);
  padding:16px 12px 0;
}
.brand{display:flex;align-items:center;gap:10px;padding:0 4px 16px;}
.logo{
  width:32px;height:32px;border-radius:9px;flex:none;
  background:linear-gradient(145deg,#46A5F7,#2B83F6);
  display:grid;place-items:center;
  box-shadow:0 1px 3px rgba(43,131,246,.32), inset 0 .5px 0 rgba(255,255,255,.35);
}
.logo svg{width:16px;height:16px;}
.bname{font-size:17px;font-weight:600;letter-spacing:-0.02em;}
.collapse{
  margin-left:auto;width:22px;height:22px;border-radius:6px;
  display:grid;place-items:center;color:var(--t3);
}

/* 搜索框 */
.sbox{
  height:32px;border-radius:var(--r-sm);background:#fff;
  border:1px solid var(--side-border);
  display:flex;align-items:center;gap:7px;padding:0 8px 0 9px;
  font-size:13px;color:var(--t3);margin-bottom:16px;
}
.sbox .ic{font-size:12px;opacity:.55;}
.sbox .kbd{
  margin-left:auto;display:flex;gap:2px;
}
.sbox .kbd span{
  min-width:17px;height:17px;border-radius:4px;background:var(--card-subtle);
  border:1px solid var(--side-border);
  display:grid;place-items:center;font-size:10px;color:var(--t3);
}

/* 分组标题 */
.grp{
  font-size:11px;font-weight:600;color:var(--t3);
  letter-spacing:.08em;text-transform:uppercase;
  padding:0 10px 7px;margin-top:6px;
}

/* 导航项 */
.ni{
  display:flex;align-items:center;gap:9px;
  height:36px;padding:0 10px;border-radius:var(--r-ctrl);
  font-size:14px;color:var(--t1);cursor:default;margin-bottom:2px;
  transition:background 110ms ease;
}
.ni .ic{
  width:17px;height:17px;flex:none;display:grid;place-items:center;
  color:var(--t2);
}
.ni .ic svg{width:16px;height:16px;stroke:currentColor;fill:none;stroke-width:1.6;
  stroke-linecap:round;stroke-linejoin:round;}
.sbox svg, .tsearch svg, .tbtn svg, .collapse svg, .ch svg,
.step svg, .pill-btn svg, .scol .bar svg{
  width:14px;height:14px;stroke:currentColor;fill:none;
  stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round;flex:none;
}
.tsearch svg{width:13px;height:13px;opacity:.7;}
.tbtn svg{width:15px;height:15px;}
.collapse svg{width:14px;height:14px;}
.ni:hover{background:rgba(0,0,0,.035);}
/* 选中：白底 + 阴影 + 图标变黑（参考图核心细节） */
.ni.on{
  background:#fff;font-weight:600;
  box-shadow:0 1px 3px rgba(0,0,0,.07), 0 0 0 0.5px rgba(0,0,0,.04);
}
.ni.on .ic{color:var(--t1);}
.ni .badge{
  margin-left:auto;font-size:11px;font-weight:500;color:var(--t2);
  background:var(--card-subtle);padding:1px 7px;border-radius:5px;
  border:1px solid var(--side-border);
}

/* ══ 主区 ══ */
.main{flex:1;display:flex;flex-direction:column;min-width:0;min-height:0;
  background:var(--main-bg);}
.cnt{flex:1;min-height:0;overflow-y:auto;padding:0 30px 28px;}
.cnt[hidden]{display:none!important;}

/* 顶栏 */
.topbar{display:flex;align-items:center;gap:12px;
  padding:16px 30px 12px;flex:none;}
.crumb{display:flex;align-items:center;gap:6px;font-size:13.5px;}
.crumb .p{color:var(--t2);}
.crumb .s{color:var(--t4);font-size:12px;}
.crumb .c{color:var(--t1);font-weight:500;}
.topbar .right{margin-left:auto;display:flex;align-items:center;gap:8px;}
.tsearch{
  display:flex;align-items:center;gap:7px;height:32px;padding:0 11px;
  border-radius:var(--r-sm);font-size:13px;color:var(--t3);
  width:190px;white-space:nowrap;overflow:hidden;
  background:rgba(255,255,255,.70);
  -webkit-backdrop-filter:blur(20px) saturate(180%);
  backdrop-filter:blur(20px) saturate(180%);
  border:1px solid rgba(255,255,255,.60);
  box-shadow:0 0 0 0.5px rgba(0,0,0,.05), inset 0 1px 0 rgba(255,255,255,.90),
             0 1px 3px rgba(0,0,0,.05);
}
.tbtn{width:32px;height:32px;border-radius:var(--r-sm);border:1px solid var(--card-border);
  background:#fff;display:grid;place-items:center;color:var(--t2);}

/* 页面头 */
.ph{margin-bottom:18px;}
.ph h1{font-size:26px;font-weight:600;letter-spacing:-0.025em;line-height:1.22;}
.ph .ps{font-size:14px;color:var(--t2);margin-top:3px;letter-spacing:-0.003em;}

/* ══ 指标卡组：一个整卡 + 竖线分隔 ══ */
.statgroup{position:relative;
  display:flex;border-radius:var(--r-card);
  overflow:hidden;margin-bottom:14px;
  background:rgba(255,255,255,.62);
  -webkit-backdrop-filter:blur(30px) saturate(200%);
  backdrop-filter:blur(30px) saturate(200%);
  border:1px solid rgba(255,255,255,.55);
  box-shadow:
    0 0 0 0.5px rgba(0,0,0,.055),
    inset 0 1px 0 rgba(255,255,255,.85),
    inset 0 -1px 0 rgba(0,0,0,.025),
    0 2px 10px rgba(0,0,0,.05),
    0 10px 30px -12px rgba(0,0,0,.10);
}
/* 顶部玻璃反光 */
.statgroup::before{
  content:'';position:absolute;left:0;right:0;top:0;height:46%;pointer-events:none;
  border-radius:var(--r-card) var(--r-card) 0 0;
  background:linear-gradient(180deg,rgba(255,255,255,.42) 0%,rgba(255,255,255,0) 100%);
  mix-blend-mode:overlay;
}
.scol{position:relative;
  flex:1;min-width:0;display:flex;flex-direction:column;
  border-right:1px solid var(--card-border);
}
.scol:last-child{border-right:none;}
.scol .top{padding:15px 17px 13px;flex:1;position:relative;}
.scol .lbl{
  display:flex;align-items:center;gap:7px;font-size:13px;color:var(--t1);
  letter-spacing:-0.004em;
}
.scol .lbl .d{width:8px;height:8px;border-radius:50%;flex:none;}
.scol .num{
  font-size:40px;font-weight:500;letter-spacing:-0.035em;line-height:1.05;
  margin-top:14px;font-variant-numeric:tabular-nums;
}
.scol .num small{font-size:15px;font-weight:400;color:var(--t3);
  letter-spacing:0;margin-left:4px;}
.scol .sub{font-size:12.5px;color:var(--t3);margin-top:11px;letter-spacing:-0.002em;}
.scol .spark{position:absolute;right:17px;bottom:26px;}
/* 底栏：浅灰底条 + View All */
.scol .bar{
  display:flex;align-items:center;gap:8px;
  padding:7px 17px;background:rgba(0,0,0,.028);
  border-top:1px solid var(--card-border);
  font-size:12px;color:var(--t3);
}
.scol .bar .va{
  margin-left:auto;color:var(--brand);font-weight:500;display:flex;
  align-items:center;gap:4px;
}

/* ══ 卡片 ══ */
.card{
  border-radius:var(--r-card);padding:16px 18px;
}
.card.glass, .card{
  background:rgba(255,255,255,.62);
  -webkit-backdrop-filter:blur(30px) saturate(200%);
  backdrop-filter:blur(30px) saturate(200%);
  border:1px solid rgba(255,255,255,.55);
  box-shadow:
    0 0 0 0.5px rgba(0,0,0,.055),
    inset 0 1px 0 rgba(255,255,255,.85),
    inset 0 -1px 0 rgba(0,0,0,.025),
    0 2px 10px rgba(0,0,0,.05),
    0 10px 30px -12px rgba(0,0,0,.10);
}
.card + .card{margin-top:12px;}
.ch{display:flex;align-items:flex-start;gap:8px;margin-bottom:14px;}
.ch .t{font-size:15px;font-weight:600;letter-spacing:-0.01em;}
.ch .s{font-size:12.5px;color:var(--t3);margin-top:2px;}
.ch .r{margin-left:auto;display:flex;align-items:center;gap:8px;}

/* 卡片内筛选按钮（Today ▾） */
.pill-btn{
  height:28px;padding:0 10px;border-radius:var(--r-sm);
  display:flex;align-items:center;gap:6px;font-size:12.5px;color:var(--t1);
  background:rgba(255,255,255,.72);
  -webkit-backdrop-filter:blur(20px) saturate(180%);
  backdrop-filter:blur(20px) saturate(180%);
  border:1px solid rgba(255,255,255,.60);
  box-shadow:0 0 0 0.5px rgba(0,0,0,.05), inset 0 1px 0 rgba(255,255,255,.90);
}

/* 网格 */
.grid2{display:grid;grid-template-columns:1.1fr 1fr;gap:12px;align-items:start;}
.grid2e{display:grid;grid-template-columns:1fr 1fr;gap:12px;align-items:stretch;}

/* ══ 图表 ══ */
.bars{display:flex;align-items:flex-end;gap:5px;height:130px;}
.bars .b{
  flex:1;border-radius:4px 4px 2px 2px;background:#E7F2FB;position:relative;
  min-height:3px;
}
.bars .b.hi{background:var(--blue);}
.bars-x{display:flex;gap:5px;margin-top:7px;}
.bars-x span{flex:1;text-align:center;font-size:11px;color:var(--t3);}

/* 堆叠条（Patient Summary 风格） */
.stack{display:flex;gap:2px;height:9px;border-radius:5px;overflow:hidden;margin:12px 0 10px;}
.stack i{display:block;height:100%;}
.stk-legend{display:flex;flex-wrap:wrap;gap:10px 16px;font-size:12px;color:var(--t3);}
.stk-legend .li{display:flex;align-items:center;gap:6px;}
.stk-legend .li .d{width:7px;height:7px;border-radius:2px;}

/* 环形 */
.ringwrap{display:flex;align-items:center;gap:18px;}
.ring{
  width:96px;height:96px;border-radius:50%;flex:none;position:relative;
  display:grid;place-items:center;
}
.ring::after{content:'';position:absolute;inset:10px;border-radius:50%;background:#fff;}
.ring .rv{position:relative;z-index:1;font-size:21px;font-weight:600;
  letter-spacing:-0.03em;font-variant-numeric:tabular-nums;}
.ring .rv small{font-size:11px;color:var(--t3);font-weight:400;}
.lgd{display:flex;flex-direction:column;gap:9px;font-size:13px;flex:1;}
.lgd .li{display:flex;align-items:center;gap:8px;}
.lgd .li .d{width:8px;height:8px;border-radius:2px;flex:none;}
.lgd .li .v{margin-left:auto;font-weight:600;font-variant-numeric:tabular-nums;
  letter-spacing:-0.01em;}

/* ══ 表格（参考图 Patient Summary 风格：点+名+数值+变化） ══ */
.tbl2{width:100%;border-collapse:collapse;font-size:13px;}
.tbl2 th{
  text-align:left;font-size:12px;font-weight:400;color:var(--t3);
  padding:0 0 9px;border-bottom:1px solid var(--card-border);
}
.tbl2 th.r,.tbl2 td.r{text-align:right;}
.tbl2 td{padding:9px 0;border-bottom:1px solid #F2F2F4;letter-spacing:-0.004em;}
.tbl2 tr:last-child td{border-bottom:none;}
.tbl2 .dot{width:7px;height:7px;border-radius:50%;display:inline-block;margin-right:8px;
  vertical-align:1px;}
.tbl2 .up{color:var(--green);font-variant-numeric:tabular-nums;}
.tbl2 .down{color:var(--red);font-variant-numeric:tabular-nums;}
.tbl2 .num{font-variant-numeric:tabular-nums;}

/* ══ 设置块 ══ */
.sblock{
  border-radius:var(--r-card);padding:16px 18px;
  display:flex;flex-direction:column;gap:10px;
  background:rgba(255,255,255,.62);
  -webkit-backdrop-filter:blur(30px) saturate(200%);
  backdrop-filter:blur(30px) saturate(200%);
  border:1px solid rgba(255,255,255,.55);
  box-shadow:
    0 0 0 0.5px rgba(0,0,0,.055),
    inset 0 1px 0 rgba(255,255,255,.85),
    inset 0 -1px 0 rgba(0,0,0,.025),
    0 2px 10px rgba(0,0,0,.05),
    0 10px 30px -12px rgba(0,0,0,.10);
}
.sblock.hl{border-color:rgba(43,131,246,.5);box-shadow:0 0 0 3px rgba(43,131,246,.08);}
.sblock .ico{
  width:32px;height:32px;border-radius:9px;display:grid;place-items:center;
}
.sblock .ico svg{width:16px;height:16px;stroke:currentColor;fill:none;stroke-width:1.7;
  stroke-linecap:round;stroke-linejoin:round;}
.sblock h3{font-size:14px;font-weight:600;letter-spacing:-0.01em;}
.sblock p{font-size:12.5px;color:var(--t2);line-height:1.55;letter-spacing:-0.002em;}
.sblock .ctrl{margin-top:auto;display:flex;align-items:center;gap:10px;padding-top:2px;}

/* ══ 控件 ══ */
.switch{width:38px;height:22px;border-radius:11px;background:rgba(120,120,128,.24);
  position:relative;flex:none;transition:background 200ms cubic-bezier(.32,.72,0,1);}
.switch.on{background:var(--brand);}
.switch::after{content:'';position:absolute;top:2px;left:2px;width:18px;height:18px;
  border-radius:50%;background:#fff;box-shadow:0 1px 2px rgba(0,0,0,.20);
  transition:left 200ms cubic-bezier(.32,.72,0,1);}
.switch.on::after{left:18px;}

.seg{display:inline-flex;padding:2px;border-radius:8px;
  background:rgba(255,255,255,.55);
  -webkit-backdrop-filter:blur(16px) saturate(170%);
  backdrop-filter:blur(16px) saturate(170%);
  border:1px solid rgba(255,255,255,.60);
  box-shadow:0 0 0 0.5px rgba(0,0,0,.045), inset 0 1px 0 rgba(255,255,255,.85);}
.seg span{padding:4px 12px;border-radius:6px;font-size:12.5px;color:var(--t2);}
.seg span.on{background:#fff;color:var(--t1);font-weight:500;
  box-shadow:0 1px 2px rgba(0,0,0,.07);}

.field{
  height:30px;border-radius:var(--r-sm);
  background:rgba(255,255,255,.72);
  -webkit-backdrop-filter:blur(16px) saturate(170%);
  backdrop-filter:blur(16px) saturate(170%);
  border:1px solid rgba(255,255,255,.60);
  box-shadow:0 0 0 0.5px rgba(0,0,0,.05), inset 0 1px 0 rgba(255,255,255,.90);
  padding:0 10px;font:13px -apple-system,"PingFang SC";
  color:var(--t1);flex:1;min-width:0;letter-spacing:-0.004em;
}
.field::placeholder{color:var(--t4);}

.stepper{display:inline-flex;align-items:center;height:30px;border-radius:var(--r-sm);
  border:1px solid var(--card-border);background:#fff;overflow:hidden;}
.stepper b{width:26px;height:100%;display:grid;place-items:center;
  color:var(--t2);font-weight:400;font-size:13px;background:var(--card-subtle);}
.stepper span{width:48px;text-align:center;font-size:13px;
  font-variant-numeric:tabular-nums;}

.btn{
  height:30px;padding:0 14px;border-radius:var(--r-sm);
  border:1px solid var(--card-border);background:#fff;color:var(--t1);
  font:13px -apple-system,"PingFang SC";letter-spacing:-0.004em;
}
.btn.primary{background:var(--brand);color:#fff;border-color:transparent;font-weight:500;
  box-shadow:0 1px 3px rgba(43,131,246,.35);}

.chip{display:inline-flex;align-items:center;gap:5px;padding:3px 9px;border-radius:6px;
  font-size:11.5px;font-weight:500;letter-spacing:-0.002em;}
.chip.ok{background:rgba(35,178,109,.12);color:#1B9E33;}
.chip.live{background:rgba(43,131,246,.12);color:var(--brand-dark);}
.chip.wait{background:var(--card-subtle);color:var(--t2);border:1px solid var(--card-border);}
.chip.warn{background:rgba(245,132,60,.12);color:#C96A22;}

/* Hero */
.hero{
  border:1px solid var(--card-border);border-radius:var(--r-card);
  padding:18px 20px;display:flex;align-items:center;gap:16px;
  background:linear-gradient(105deg,rgba(43,131,246,.075) 0%,rgba(46,207,203,.055) 52%,rgba(43,131,246,.045) 100%);
  -webkit-backdrop-filter:blur(30px) saturate(200%);
  backdrop-filter:blur(30px) saturate(200%);
  box-shadow:
    0 0 0 0.5px rgba(0,0,0,.055),
    inset 0 1px 0 rgba(255,255,255,.80),
    0 2px 10px rgba(0,0,0,.05),
    0 10px 30px -12px rgba(0,0,0,.10);
  margin-bottom:14px;position:relative;overflow:hidden;
}
.hero .g{position:absolute;right:-40px;top:-60px;width:220px;height:220px;border-radius:50%;
  background:radial-gradient(circle,rgba(43,131,246,.10),transparent 70%);}
.hero .ib{
  width:44px;height:44px;border-radius:11px;flex:none;display:grid;place-items:center;
  background:#fff;border:1px solid var(--card-border);
  box-shadow:0 1px 4px rgba(0,0,0,.06);
}
.hero .ib svg{width:20px;height:20px;stroke:var(--brand);fill:none;stroke-width:1.7;
  stroke-linecap:round;stroke-linejoin:round;}
.hero .k{font-size:11.5px;font-weight:600;color:var(--brand-dark);letter-spacing:.01em;}
.hero .t{font-size:18px;font-weight:600;letter-spacing:-0.02em;margin-top:2px;}
.hero .h{font-size:12.5px;color:var(--t2);margin-top:3px;}
.hero .go{
  margin-left:auto;height:36px;padding:0 22px;border-radius:var(--r-ctrl);
  border:none;background:var(--brand);color:#fff;font:600 13.5px -apple-system,"PingFang SC";
  box-shadow:0 2px 8px rgba(43,131,246,.32);
}

/* 流程步骤 */
.steps{display:flex;align-items:center;gap:0;margin-top:2px;}
.step{display:flex;align-items:center;gap:6px;font-size:12.5px;color:var(--t3);}
.step .n{
  width:20px;height:20px;border-radius:50%;display:grid;place-items:center;
  font-size:11px;font-weight:600;border:1.5px solid var(--card-border);color:var(--t3);
}
.step.done .n{background:var(--green);border-color:var(--green);color:#fff;}
.step.on .n{background:var(--brand);border-color:var(--brand);color:#fff;}
.step.on{color:var(--t1);font-weight:500;}
.step-line{flex:1;height:1.5px;background:var(--card-border);margin:0 10px;}
.step-line.done{background:rgba(35,178,109,.4);}

/* 底部 */
.foot{padding:9px 30px;border-top:1px solid var(--card-border);font-size:11.5px;
  color:var(--t3);display:flex;align-items:center;letter-spacing:-0.002em;}
.foot .r{margin-left:auto;}
"""

# ── 图标（线性，参考图风格）──────────────────────────────
# 辅助图标：使用 Apple SF Symbols（通过 emoji 无法表达，这里用 SVG 精确复刻
# SF Symbols 的几何形态；SwiftUI 端直接用 Image(systemName:)）
# 品牌美术资源（Logo、水波）来自 Python 版。
I = {
    # 侧栏导航（SF Symbols 同名）
    "chart":  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M3 20V10M9 20V4M15 20v-6M21 20H3"/></svg>',
    "layers": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3 3 8l9 5 9-5-9-5Z"/><path d="M3 13l9 5 9-5"/></svg>',
    "check":  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="3.5" width="17" height="17" rx="4"/><path d="m8 12 2.8 2.8L16 9"/></svg>',
    "user":   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8" r="3.6"/><path d="M4.5 20.5c0-3.6 3.4-6.5 7.5-6.5s7.5 2.9 7.5 6.5"/></svg>',
    "gear":   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3.2"/><path d="M12 2.5v2.8M12 18.7v2.8M2.5 12h2.8M18.7 12h2.8M5.4 5.4l2 2M16.6 16.6l2 2M18.6 5.4l-2 2M7.4 16.6l-2 2"/></svg>',
    "circle": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M12 3.5v8.5h8.5"/></svg>',
    # 功能图标（对应 SF Symbols: book.closed / magnifyingglass / bell / clock /
    # globe / moon / key / sparkles / cpu / folder / repeat / target / lock /
    # bolt / water.waves / arrow.up.left.and.arrow.down.right / arrow.down.circle /
    # arrow.right / sidebar.left）
    "book":   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 4.5h6.5A2.5 2.5 0 0 1 13 7v13a2.2 2.2 0 0 0-2.2-2.2H4V4.5Z"/><path d="M20 4.5h-6.5A2.5 2.5 0 0 0 11 7v13a2.2 2.2 0 0 1 2.2-2.2H20V4.5Z"/></svg>',
    "search": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m20 20-4.7-4.7"/></svg>',
    "bell":   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M18 8.5a6 6 0 1 0-12 0c0 6-2.5 7.5-2.5 7.5h17S18 14.5 18 8.5"/><path d="M13.7 20a2 2 0 0 1-3.4 0"/></svg>',
    "clock":  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M12 7v5.2l3.2 2"/></svg>',
    "globe":  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c2.2 2.6 2.2 14 0 17M12 3.5c-2.2 2.6-2.2 14 0 17"/></svg>',
    "moon":   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M20.5 13.2A8.5 8.5 0 1 1 10.8 3.5a6.6 6.6 0 0 0 9.7 9.7Z"/></svg>',
    "key":    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="7.8" cy="15.2" r="4.2"/><path d="m10.8 12.2 8-8M16.5 4.5l3 3M14 7l3 3"/></svg>',
    "spark":  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.5 13.6 9 19 10.5 13.6 12 12 17.5 10.4 12 5 10.5 10.4 9 12 3.5Z"/><path d="M18 16.5l.7 2.3 2.3.7-2.3.7-.7 2.3-.7-2.3-2.3-.7 2.3-.7.7-2.3Z"/></svg>',
    "chip":   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="7" y="7" width="10" height="10" rx="2.5"/><path d="M10 3.5v3.5M14 3.5v3.5M10 17v3.5M14 17v3.5M3.5 10H7M3.5 14H7M17 10h3.5M17 14h3.5"/></svg>',
    "folder": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 7.5A2 2 0 0 1 5.5 5.5h3.8l1.8 2h7.4a2 2 0 0 1 2 2v7.5a2 2 0 0 1-2 2H5.5a2 2 0 0 1-2-2V7.5Z"/></svg>',
    "repeat": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M17 3.5l3.5 3.5L17 10.5"/><path d="M3.5 11.5V9.5a2.5 2.5 0 0 1 2.5-2.5h14.5"/><path d="M7 20.5 3.5 17 7 13.5"/><path d="M20.5 12.5v2a2.5 2.5 0 0 1-2.5 2.5H3.5"/></svg>',
    "target": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.6"/><circle cx="12" cy="12" r="1.1" fill="currentColor" stroke="none"/></svg>',
    "lock":   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="4.5" y="10" width="15" height="10.5" rx="2.5"/><path d="M8 10V7.2a4 4 0 0 1 8 0V10"/></svg>',
    "bolt":   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M13.5 2.5 5 13.5h6l-1 8 8.5-11h-6l1-8Z"/></svg>',
    "wave":   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M2.5 9c2.4-2.8 4.8-2.8 7.2 0s4.8 2.8 7.2 0 4.8-2.8 4.6 0"/><path d="M2.5 15c2.4-2.8 4.8-2.8 7.2 0s4.8 2.8 7.2 0 4.8-2.8 4.6 0"/></svg>',
    "scale":  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M9 4.5H4.5V9M20 15v4.5h-4.5"/><path d="m4.5 4.5 6.5 6.5M20 20l-6.5-6.5"/></svg>',
    "down":   '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v13M7 12l5 5 5-5M4.5 20.5h15"/></svg>',
    "arrow":  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h13M12.5 6l6 6-6 6"/></svg>',
    "panel":  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="4.5" width="17" height="15" rx="3"/><path d="M9.5 4.5v15"/></svg>',
}

BRAND_LOGO = ('<svg viewBox="0 0 24 24" fill="none">'
              '<path d="M12 4c3 0 5 2 5 5 0 4-5 7-5 7S7 13 7 9c0-3 2-5 5-5Z" '
              'stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/>'
              '<path d="M12 16v4" stroke="#fff" stroke-width="1.6" stroke-linecap="round"/>'
              '</svg>')


def spark_fill(vals, color="#23B26D", w=64, h=30, gid="g"):
    mx = max(vals) or 1
    n = len(vals)
    step = w / (n - 1)
    pts = [(i * step, h - (v / mx) * (h - 3)) for i, v in enumerate(vals)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = f"0,{h} " + line + f" {w},{h}"
    return (f'<svg class="spark" width="{w}" height="{h}">'
            f'<defs><linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0%" stop-color="{color}" stop-opacity="0.22"/>'
            f'<stop offset="100%" stop-color="{color}" stop-opacity="0"/>'
            f'</linearGradient></defs>'
            f'<polygon points="{area}" fill="url(#{gid})"/>'
            f'<polyline points="{line}" fill="none" stroke="{color}" '
            f'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>')


def stat_column(label, dot, num, unit, sub, spark_html, bar_left="", show_va=True):
    va = ('<span class="va">View All '
          '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" '
          'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
          'stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg></span>'
          if show_va else "")
    return f'''<div class="scol">
        <div class="top">
          <div class="lbl"><span class="d" style="background:{dot}"></span>{label}</div>
          <div class="num">{num}{f'<small>{unit}</small>' if unit else ''}</div>
          <div class="sub">{sub}</div>
          {spark_html}
        </div>
        <div class="bar"><span>{bar_left}</span>{va}</div>
      </div>'''


DASHBOARD = f"""
<div class="ph">
  <h1>仪表盘</h1>
  <div class="ps">曹书恒 · 2026 年度培训进度 · 上次同步 09:12</div>
</div>

<div class="statgroup">
  {stat_column("集中培训", "#F5843C", "242.25", "学时", "应训 90 学时 · 已完成 269%",
               spark_fill([40,52,48,66,72,80,78,92], "#23B26D", gid="s1"),
               "已超出目标 152 学时")}
  {stat_column("网络自学", "#F5B942", "51", "学时", "应训 50 学时 · 已完成 102%",
               spark_fill([12,18,16,24,30,36,42,51], "#F5B942", gid="s2"),
               "已超出目标 1 学时")}
  {stat_column("本次已学", "#23B26D", "—", "", "尚未开始 · 点击开始学习任务",
               "", "等待中")}
</div>

<div class="hero">
  <div class="g"></div>
  <div class="ib">{I['book']}</div>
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
      <div>
        <div class="t">近 7 天学习</div>
        <div class="s">每日累计学时</div>
      </div>
      <div class="r"><div class="pill-btn">本周 ▾</div></div>
    </div>
    <div class="bars">
      <div class="b" style="height:38%"></div>
      <div class="b" style="height:62%"></div>
      <div class="b hi" style="height:88%"></div>
      <div class="b" style="height:54%"></div>
      <div class="b" style="height:71%"></div>
      <div class="b hi" style="height:96%"></div>
      <div class="b" style="height:44%"></div>
    </div>
    <div class="bars-x">
      <span>周三</span><span>周四</span><span>周五</span><span>周六</span>
      <span>周日</span><span>周一</span><span>今天</span>
    </div>
  </div>

  <div class="card">
    <div class="ch">
      <div>
        <div class="t">学时构成</div>
        <div class="s">今年已完成 293.25 学时</div>
      </div>
    </div>
    <div class="ringwrap">
      <div class="ring" style="background:conic-gradient(#F5843C 0deg 297deg,#F5B942 297deg 360deg)">
        <div class="rv">84<small>%</small></div>
      </div>
      <div class="lgd">
        <div class="li"><span class="d" style="background:#F5843C"></span>集中培训
          <span class="v">242.25</span></div>
        <div class="li"><span class="d" style="background:#F5B942"></span>网络自学
          <span class="v">51</span></div>
        <div class="li"><span class="d" style="background:#EDEDF0"></span>待完成
          <span class="v">—</span></div>
      </div>
    </div>
  </div>
</div>

<div class="card">
  <div class="ch">
    <div>
      <div class="t">课程进度</div>
      <div class="s">共 4 门课程，1 门已完成</div>
    </div>
    <div class="r"><div class="pill-btn">全部 ▾</div></div>
  </div>
  <table class="tbl2">
    <thead>
      <tr><th>课程</th><th>状态</th><th class="r">进度</th><th class="r">用时</th></tr>
    </thead>
    <tbody>
      <tr>
        <td><span class="dot" style="background:#23B26D"></span>数据安全概述</td>
        <td><span class="chip ok">已完成</span></td>
        <td class="r num">100%</td>
        <td class="r up num">12 分钟</td>
      </tr>
      <tr>
        <td><span class="dot" style="background:#2B83F6"></span>个人信息保护实务</td>
        <td><span class="chip live">学习中</span></td>
        <td class="r num">46%</td>
        <td class="r num" style="color:#8E8E93">剩 18 分钟</td>
      </tr>
      <tr>
        <td><span class="dot" style="background:#D1D1D6"></span>客户信息合规要点</td>
        <td><span class="chip wait">等待中</span></td>
        <td class="r num" style="color:#AEAEB2">—</td>
        <td class="r num" style="color:#AEAEB2">—</td>
      </tr>
      <tr>
        <td><span class="dot" style="background:#D1D1D6"></span>关键岗位风险防范</td>
        <td><span class="chip wait">等待中</span></td>
        <td class="r num" style="color:#AEAEB2">—</td>
        <td class="r num" style="color:#AEAEB2">—</td>
      </tr>
    </tbody>
  </table>
</div>
"""

ACCOUNT = f"""
<div class="ph">
  <h1>账号与登录</h1>
  <div class="ps">管理登录凭据与当前会话</div>
</div>

<div class="card" style="display:flex;align-items:center;gap:14px">
  <div style="width:48px;height:48px;border-radius:50%;
    background:linear-gradient(145deg,#2B83F6,#0D5CC4);display:grid;place-items:center;
    color:#fff;font-size:19px;font-weight:600;flex:none">曹</div>
  <div>
    <div style="font-size:16px;font-weight:600;letter-spacing:-0.015em">曹书恒</div>
    <div style="font-size:12.5px;color:#8E8E93;margin-top:1px">caoshuheng.zj · 建行浙江省分行</div>
  </div>
  <div style="margin-left:auto;display:flex;align-items:center;gap:8px">
    <span class="chip ok">● 会话有效</span>
  </div>
</div>

<div class="grid2e" style="margin-top:12px">
  <div class="sblock">
    <div class="ico" style="background:rgba(43,131,246,.11);color:#0D5CC4">{I['user']}</div>
    <h3>登录账号</h3>
    <p>用于自动登录建行学习平台</p>
    <div class="ctrl"><input class="field" value="caoshuheng.zj"></div>
  </div>

  <div class="sblock">
    <div class="ico" style="background:rgba(224,89,107,.11);color:#E0596B">{I['lock']}</div>
    <h3>密码</h3>
    <p>保存在系统钥匙串中，不会明文存储</p>
    <div class="ctrl"><input class="field" type="password" value="password1234"></div>
  </div>

  <div class="sblock">
    <div class="ico" style="background:rgba(35,178,109,.12);color:#23B26D">{I['bolt']}</div>
    <h3>自动登录</h3>
    <p>启动学习任务时自动完成登录，无需手动输入</p>
    <div class="ctrl"><span class="switch on"></span>
      <span style="font-size:13px;color:#6E6E73">已开启</span></div>
  </div>

  <div class="sblock">
    <div class="ico" style="background:rgba(139,124,232,.12);color:#8B7CE8">{I['clock']}</div>
    <h3>会话状态</h3>
    <p>上次登录今天 09:05，有效期 7 天</p>
    <div class="ctrl"><button class="btn">重新登录</button></div>
  </div>
</div>
"""

RUNTIME = f"""
<div class="ph">
  <h1>运行与浏览器</h1>
  <div class="ps">线程、浏览器与启动方式</div>
</div>

<div class="statgroup">
  {stat_column("工作线程", "#F5843C", "5", "个", "建议 3–10 个线程", "", "当前配置")}
  {stat_column("浏览器", "#F5B942", "Chrome", "", "系统 Chrome · 无需下载", "", "已检测")}
  {stat_column("运行模式", "#23B26D", "无头", "", "后台静默运行", "", "已启用")}
  {stat_column("内存占用", "#8B7CE8", "412", "MB", "5 个页面 · 平均值", "", "正常")}
</div>

<div class="grid2e">
  <div class="sblock">
    <div class="ico" style="background:rgba(245,132,60,.11);color:#F5843C">{I['chip']}</div>
    <h3>工作线程数</h3>
    <p>并发学习的课程数量。线程越多速度越快，但占用内存也越高。</p>
    <div class="ctrl">
      <div class="stepper"><b>−</b><span>5</span><b>+</b></div>
      <span style="font-size:12px;color:#AEAEB2">建议 3–10</span>
    </div>
  </div>

  <div class="sblock">
    <div class="ico" style="background:rgba(59,130,246,.11);color:#3B82F6">{I['globe']}</div>
    <h3>浏览器引擎</h3>
    <p>系统 Chrome 无需下载；内置 Chromium 首次使用需下载约 200MB。</p>
    <div class="ctrl"><div class="seg"><span class="on">系统 Chrome</span><span>内置 Chromium</span></div></div>
  </div>

  <div class="sblock">
    <div class="ico" style="background:rgba(35,178,109,.12);color:#23B26D">{I['moon']}</div>
    <h3>无头模式</h3>
    <p>在后台运行浏览器，不显示窗口。关闭后可以观察自动化过程。</p>
    <div class="ctrl"><span class="switch on"></span>
      <span style="font-size:13px;color:#6E6E73">已开启</span></div>
  </div>

  <div class="sblock">
    <div class="ico" style="background:rgba(142,142,147,.12);color:#6E6E73">{I['folder']}</div>
    <h3>Chrome 路径</h3>
    <p>留空则自动检测系统中安装的 Chrome。</p>
    <div class="ctrl"><input class="field" placeholder="自动检测"><button class="btn">选择</button></div>
  </div>
</div>
"""

MODE = f"""
<div class="ph">
  <h1>学习方式</h1>
  <div class="ps">选择自动或手动，之后可随时切换</div>
</div>

<div class="grid2e">
  <div class="sblock hl">
    <div style="display:flex;align-items:center;gap:10px">
      <div class="ico" style="background:rgba(43,131,246,.11);color:#0D5CC4">{I['repeat']}</div>
      <h3 style="font-size:15px">自动模式</h3>
      <span class="chip live" style="margin-left:auto">当前使用</span>
    </div>
    <p>自动寻找专题班，按你设定的学时目标自动筛选并完成课程。适合日常挂机。</p>
    <div style="display:flex;gap:6px;flex-wrap:wrap">
      <span class="chip ok">无需配置 URL</span>
      <span class="chip wait">按目标学时</span>
    </div>
    <div class="ctrl">
      <div style="flex:1;height:5px;border-radius:3px;background:rgba(43,131,246,.15);overflow:hidden">
        <div style="width:100%;height:100%;background:#2B83F6"></div>
      </div>
      <span style="font-size:12px;color:#0D5CC4;font-weight:500">已启用</span>
    </div>
  </div>

  <div class="sblock">
    <div style="display:flex;align-items:center;gap:10px">
      <div class="ico" style="background:rgba(139,124,232,.12);color:#8B7CE8">{I['target']}</div>
      <h3 style="font-size:15px">手动模式</h3>
    </div>
    <p>指定专题班、训练营或课程链接，精确学习指定内容。适合补学或特定课程。</p>
    <div style="display:flex;gap:6px;flex-wrap:wrap">
      <span class="chip wait">需指定 URL</span>
      <span class="chip wait">精确控制</span>
    </div>
    <div class="ctrl"><button class="btn" style="width:100%">切换为手动模式</button></div>
  </div>
</div>

<div class="card" style="margin-top:12px">
  <div class="ch"><div class="t">配置流程</div></div>
  <div class="steps">
    <div class="step done"><span class="n">✓</span>配置</div>
    <div class="step-line done"></div>
    <div class="step done"><span class="n">✓</span>登录</div>
    <div class="step-line done"></div>
    <div class="step on"><span class="n">3</span>学习方式</div>
    <div class="step-line"></div>
    <div class="step"><span class="n">4</span>目标</div>
  </div>
</div>
"""

EXAM = f"""
<div class="ph">
  <h1>考试答题</h1>
  <div class="ps">使用 DeepSeek 自动完成训练营随堂测试</div>
</div>

<div class="statgroup">
  {stat_column("自动答题", "#23B26D", "已开启", "", "遇到考试自动作答", "", "当前状态")}
  {stat_column("作答模型", "#3B82F6", "chat", "", "deepseek-chat · 快速模式", "", "已配置")}
  {stat_column("交卷延时", "#F5B942", "10–20", "秒", "每题随机取值", "", "每场考试")}
  {stat_column("历史通过", "#8B7CE8", "100", "%", "共 12 场考试 · 全部通过", "", "累计")}
</div>

<div class="grid2e">
  <div class="sblock">
    <div class="ico" style="background:rgba(35,178,109,.12);color:#23B26D">{I['check']}</div>
    <h3>自动答题</h3>
    <p>开启后，训练营课程页里的随堂测试会用 DeepSeek 自动作答并提交。</p>
    <div class="ctrl"><span class="switch on"></span>
      <span style="font-size:13px;color:#6E6E73">已开启</span></div>
  </div>

  <div class="sblock">
    <div class="ico" style="background:rgba(245,132,60,.11);color:#F5843C">{I['key']}</div>
    <h3>DeepSeek API Key</h3>
    <p>在 DeepSeek 开放平台申请，仅保存在本地钥匙串。</p>
    <div class="ctrl"><input class="field" type="password" value="sk-abcd1234">
      <button class="btn">测试</button></div>
  </div>

  <div class="sblock">
    <div class="ico" style="background:rgba(59,130,246,.11);color:#3B82F6">{I['spark']}</div>
    <h3>作答模型</h3>
    <p>chat 更快更省；reasoner 准确率更高但耗时更长。</p>
    <div class="ctrl"><div class="seg"><span class="on">chat</span><span>reasoner</span></div></div>
  </div>

  <div class="sblock">
    <div class="ico" style="background:rgba(245,185,66,.14);color:#C99A22">{I['clock']}</div>
    <h3>交卷延时</h3>
    <p>每题耗时在区间内随机取，交卷前等待「题量 × 每题耗时」。</p>
    <div class="ctrl">
      <div class="stepper"><b>−</b><span>10</span><b>+</b></div>
      <span style="font-size:12px;color:#AEAEB2">至</span>
      <div class="stepper"><b>−</b><span>20</span><b>+</b></div>
    </div>
  </div>
</div>
"""

APPEARANCE = f"""
<div class="ph">
  <h1>外观</h1>
  <div class="ps">主题、显示与软件更新</div>
</div>

<div class="statgroup">
  {stat_column("主题", "#3B82F6", "浅色", "", "跟随系统外观设置", "", "当前")}
  {stat_column("版本", "#23B26D", "2.4.38", "", "已是最新版本", "", "自动检查")}
  {stat_column("引擎", "#8B7CE8", "就绪", "", "Python 3.9 · playwright", "", "运行中")}
</div>

<div class="grid2e">
  <div class="sblock">
    <div class="ico" style="background:rgba(59,130,246,.11);color:#3B82F6">{I['circle']}</div>
    <h3>主题</h3>
    <p>选择界面配色，或跟随系统设置自动切换。</p>
    <div class="ctrl"><div class="seg"><span class="on">跟随系统</span><span>浅色</span><span>深色</span></div></div>
  </div>

  <div class="sblock">
    <div class="ico" style="background:rgba(43,131,246,.11);color:#0D5CC4">{I['wave']}</div>
    <h3>侧栏装饰</h3>
    <p>在侧栏底部显示水波纹与品牌签名。</p>
    <div class="ctrl"><span class="switch on"></span>
      <span style="font-size:13px;color:#6E6E73">已开启</span></div>
  </div>

  <div class="sblock">
    <div class="ico" style="background:rgba(245,185,66,.14);color:#C99A22">{I['scale']}</div>
    <h3>界面缩放</h3>
    <p>调整整体界面尺寸，适合高分辨率屏幕。</p>
    <div class="ctrl"><div class="seg"><span>90%</span><span class="on">100%</span><span>110%</span></div></div>
  </div>

  <div class="sblock">
    <div class="ico" style="background:rgba(35,178,109,.12);color:#23B26D">{I['down']}</div>
    <h3>软件更新</h3>
    <p>当前已是 2.4.38，启动时会自动检查新版本。</p>
    <div class="ctrl"><button class="btn">检查更新</button></div>
  </div>
</div>
"""

NAV = [
    ("group", "学习"),
    ("dashboard", I["chart"], "仪表盘", None),
    ("mode", I["layers"], "学习方式", None),
    ("exam", I["check"], "考试答题", "2"),
    ("group", "应用"),
    ("account", I["user"], "账号与登录", None),
    ("runtime", I["gear"], "运行与浏览器", None),
    ("appearance", I["circle"], "外观", None),
]

PAGES = [
    ("dashboard", DASHBOARD, "仪表盘"),
    ("mode", MODE, "学习方式"),
    ("exam", EXAM, "考试答题"),
    ("account", ACCOUNT, "账号与登录"),
    ("runtime", RUNTIME, "运行与浏览器"),
    ("appearance", APPEARANCE, "外观"),
]


def build() -> str:
    nav_html = ""
    for item in NAV:
        if item[0] == "group":
            nav_html += f'        <div class="grp">{item[1]}</div>\n'
            continue
        k, icon, label, badge = item
        cls = " on" if k == "dashboard" else ""
        badge_html = f'<span class="badge">{badge}</span>' if badge else ""
        nav_html += (f'        <div class="ni{cls}" data-k="{k}">'
                     f'<span class="ic">{icon}</span><span>{label}</span>'
                     f'{badge_html}</div>\n')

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
<title>润物 Moisten · 设计原型</title>
<style>""" + CSS + """</style>
</head>
<body>
<div class="app">
  <aside class="rail">
    <div class="brand">
      <div class="logo">""" + BRAND_LOGO + """</div>
      <div class="bname">润物</div>
      <div class="collapse">""" + I["panel"] + """</div>
    </div>
    <div class="sbox">
      <span class="ic">""" + I["search"] + """</span>
      <span>搜索</span>
      <span class="kbd"><span>⌘</span><span>K</span></span>
    </div>
""" + nav_html + """  </aside>

  <div class="main page-bg">
    <div class="topbar">
      <div class="crumb">
        <span class="p">润物</span>
        <span class="s">›</span>
        <span class="c" id="crumb">仪表盘</span>
      </div>
      <div class="right">
        <div class="tsearch">""" + I["search"] + """<span>搜索课程、设置…</span></div>
        <div class="tbtn">""" + I["bell"] + """</div>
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
    out = pathlib.Path(__file__).with_name("prototype.html")
    html = build()
    out.write_text(html, encoding="utf-8")
    print("已生成", out, len(html), "字符")