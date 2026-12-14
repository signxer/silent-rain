"""学习中心「总体培训情况」学时解析。

从 main.py 抽出的独立模块：纯解析逻辑，不依赖浏览器/网络，
便于单独测试与复用。main.py 通过 from study_hours import * 继续暴露
同名符号，所有既有调用点与测试不受影响。

背景：
学习中心「总体培训情况」是一张两列表格：列为 集中培训 / 网络自学，
行为 应训时长 / 今年已训 / 完成进度。部分用户的「今年已训」单元格里
会多出一行说明文字（如「2023年以来已学习xxxx学时」），旧实现直接取
第 1、2 个「数字+学时」，于是把说明里的数字当成了网络自学学时。

解析分两层：
  1) DOM 结构化解析（_STUDY_HOURS_DOM_JS）：按 今年已训 行的 y 范围取
     两列的真实数值节点，再用列头 x 坐标归属到 集中培训 / 网络自学。
  2) 文本兜底解析（parse_study_hours_text）：按行打分，只有「整行就是
     数值」「数值在中文之前」才算候选，从而剔除说明句里的数字。
任一层拿到两个值即可；另一层用于补齐缺失的一列。
"""
import json
import re
from typing import Dict, List, Optional


def debug(msg, *args, **kwargs):
    """默认静默；main.py 会把真实的 debug 注册进来。"""
    _debug_hook(msg)


def _debug_hook(msg):
    pass


STUDY_HOURS_CENTRAL_LABEL = "集中培训"
STUDY_HOURS_ONLINE_LABEL = "网络自学"
STUDY_HOURS_ROW_LABELS = ("今年已训", "今年已培训", "本年已训")
# 「应训时长」行：每年应完成的学时要求（集中培训 / 网络自学各一列）
STUDY_HOURS_REQUIRED_ROW_LABELS = ("应训时长", "应训学时", "应训标准")
STUDY_HOURS_PREV_ROW_LABELS = STUDY_HOURS_REQUIRED_ROW_LABELS + ("集中培训学时",)
STUDY_HOURS_ROW_END_LABELS = ("完成进度", "其中：基本培训", "其中:基本培训")
# 文本兜底扫描时，区域再往后的结束标记（防止把指标说明里的数字算进来）
STUDY_HOURS_TEXT_END_LABELS = STUDY_HOURS_ROW_END_LABELS + (
    "学时指标", "培训项目", "我的必学")

_HOURS_STRICT_LINE_RE = re.compile(r'^\s*([0-9]+(?:\.[0-9]+)?)\s*(?:学时|小时)?\s*[>›»→]?\s*$')
_HOURS_TOKEN_RE = re.compile(r'([0-9]+(?:\.[0-9]+)?)\s*(?:学时|小时)')
_HOURS_CJK_RE = re.compile(r'[\u4e00-\u9fff]')
# Playwright 选择器：页面上出现「数字+学时/小时」即认为学时数据已绑定
_HOURS_VALUE_SELECTOR = r"text=/[0-9]+(?:\.[0-9]+)?\s*(?:学时|小时)/"

# 页面内取数：返回 {"central": float|None, "online": float|None, "debug": {...}}
# __XXX__ 占位符由下方 json.dumps 注入，保证 JS 与 Python 用同一份标签常量。
_STUDY_HOURS_DOM_JS_TEMPLATE = r"""
() => {
  const ROW_LABELS = __ROW_LABELS__;
  const REQUIRED_ROW_LABELS = __REQUIRED_ROW_LABELS__;
  const PREV_ROW_LABELS = __PREV_ROW_LABELS__;
  const ROW_END_LABELS = __ROW_END_LABELS__;
  const CENTRAL_LABEL = __CENTRAL_LABEL__;
  const ONLINE_LABEL = __ONLINE_LABEL__;
  const norm = (s) => (s || '').replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim();
  const VALUE_RE = /^([0-9]{1,7}(?:\.[0-9]{1,3})?)\s*(学时|小时)?\s*[>›»→]?$/;
  const rect = (el) => {
    const r = el.getBoundingClientRect();
    return {x: r.left + r.width / 2, y: r.top + r.height / 2, top: r.top, bottom: r.bottom,
            left: r.left, right: r.right, w: r.width, h: r.height};
  };
  const visible = (el) => {
    const r = el.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) return false;
    const st = window.getComputedStyle(el);
    return st.visibility !== 'hidden' && st.display !== 'none' && parseFloat(st.opacity || '1') > 0.05;
  };
  const nodes = Array.from(document.querySelectorAll('body *'));
  const texts = nodes.map((el) => norm(el.textContent));
  // 标签允许带极短后缀（如「今年已训 ›」），但不能是整行拼接文本
  const isLabel = (text, label) => text === label
      || (text.length > label.length && text.length <= label.length + 2
          && text.indexOf(label) === 0);
  const pickLabel = (label, aboveY) => {
    let best = null;
    for (let i = 0; i < nodes.length; i++) {
      if (!isLabel(texts[i], label)) continue;
      if (!visible(nodes[i])) continue;
      const c = rect(nodes[i]);
      if (aboveY !== undefined && aboveY !== null && c.y >= aboveY) continue;
      // 同名嵌套节点取最靠下的那个（离目标行最近）
      if (!best || c.y > best.y) best = c;
    }
    return best;
  };
  // 读取「某一行」在两个列上的数值。应训时长行与今年已训行共用同一套
  // 行/列定位逻辑，避免两处各写一份、各自漂移。
  const readRow = (labels, prevLabels, endLabels) => {
    const info = {central: null, online: null, debug: {}};
    // 1) 行标签
    let rowLabel = null, rowName = null;
    for (const name of labels) {
      rowLabel = pickLabel(name, null);
      if (rowLabel) { rowName = name; break; }
    }
    if (!rowLabel) { info.debug.error = 'no-row-label'; return info; }
    info.debug.row = rowName;
    // 2) 列头：位于行标签上方、离得最近的那组
    const centralHeader = pickLabel(CENTRAL_LABEL, rowLabel.y);
    const onlineHeader = pickLabel(ONLINE_LABEL, rowLabel.y);
    if (!centralHeader || !onlineHeader) { info.debug.error = 'no-column-header'; return info; }
    // 3) 行范围：上边界取「上一行标签」与本行的中点（避免吃进上一行的数值）；
    //    本行就是第一行数据（没有上一行标签）时，用列头底边当上边界。
    let prevLabelY = null;
    for (const name of prevLabels) {
      for (let i = 0; i < nodes.length; i++) {
        if (!isLabel(texts[i], name) || !visible(nodes[i])) continue;
        const c = rect(nodes[i]);
        if (c.y >= rowLabel.y - 4) continue;
        if (prevLabelY === null || c.y > prevLabelY) prevLabelY = c.y;
      }
    }
    const halfRow = rowLabel.h / 2;
    let rowTop;
    if (prevLabels.length === 0) {
      rowTop = Math.min(centralHeader.bottom, onlineHeader.bottom) + 2;
    } else if (prevLabelY === null) {
      rowTop = rowLabel.y - Math.max(halfRow, 8);
    } else {
      rowTop = Math.max((prevLabelY + rowLabel.y) / 2, rowLabel.y - halfRow - 4);
    }
    let rowBottom = rowLabel.bottom + 140;
    for (const name of endLabels) {
      let below = null;
      for (let i = 0; i < nodes.length; i++) {
        if (!isLabel(texts[i], name) || !visible(nodes[i])) continue;
        const c = rect(nodes[i]);
        if (c.y <= rowLabel.y + 4) continue;
        if (!below || c.y < below.y) below = c;
      }
      if (below) { rowBottom = Math.min(rowBottom, below.top); break; }
    }
    // 4) 行内数值节点（整段文本就是一个数字[+学时]）
    const values = [];
    for (let i = 0; i < nodes.length; i++) {
      const t = texts[i];
      if (!t) continue;
      const m = VALUE_RE.exec(t);
      if (!m) continue;
      if (!visible(nodes[i])) continue;
      const c = rect(nodes[i]);
      if (c.y < rowTop || c.y > rowBottom) continue;
      const num = parseFloat(m[1]);
      if (!isFinite(num)) continue;
      values.push({num: num, unit: !!m[2], x: c.x, y: c.y, text: t, area: c.w * c.h});
    }
    info.debug.rowTop = Math.round(rowTop);
    info.debug.rowBottom = Math.round(rowBottom);
    info.debug.candidates = values.map((v) => ({t: v.text, x: Math.round(v.x), y: Math.round(v.y)}));
    info.debug.headers = {central: Math.round(centralHeader.x), online: Math.round(onlineHeader.x)};
    // 5) 按列归属；同列优先「带学时单位」、其次离本行中线最近、再其次面积最小
    const pickColumn = (header, other) => {
      // 两列折叠到同一位置或数值恰好居中时交给文本解析，避免两列共用同一格。
      const pool = values.filter((v) => Math.abs(v.x - header.x) < Math.abs(v.x - other.x));
      if (!pool.length) return null;
      pool.sort((a, b) => (b.unit - a.unit)
          || (Math.abs(a.y - rowLabel.y) - Math.abs(b.y - rowLabel.y))
          || (a.area - b.area));
      return pool[0];
    };
    const c = pickColumn(centralHeader, onlineHeader);
    const o = pickColumn(onlineHeader, centralHeader);
    if (c) info.central = c.num;
    if (o) info.online = o.num;
    info.debug.picked = {central: c ? c.text : null, online: o ? o.text : null};
    return info;
  };

  // 今年已训（上一行是应训时长）/ 应训时长（位于列头下方第一行）
  const actual = readRow(ROW_LABELS, PREV_ROW_LABELS, ROW_END_LABELS);
  const required = readRow(REQUIRED_ROW_LABELS, [], ROW_LABELS);
  return {
    central: actual.central,
    online: actual.online,
    required_central: required.central,
    required_online: required.online,
    debug: {actual: actual.debug, required: required.debug},
  };
}
"""


def _render_study_hours_dom_js() -> str:
    """把 Python 侧的标签常量注入 JS 模板（json.dumps 保证转义安全）。"""
    js = _STUDY_HOURS_DOM_JS_TEMPLATE
    replacements = {
        "__ROW_LABELS__": list(STUDY_HOURS_ROW_LABELS),
        "__REQUIRED_ROW_LABELS__": list(STUDY_HOURS_REQUIRED_ROW_LABELS),
        "__PREV_ROW_LABELS__": list(STUDY_HOURS_PREV_ROW_LABELS),
        "__ROW_END_LABELS__": list(STUDY_HOURS_ROW_END_LABELS),
        "__CENTRAL_LABEL__": STUDY_HOURS_CENTRAL_LABEL,
        "__ONLINE_LABEL__": STUDY_HOURS_ONLINE_LABEL,
    }
    for placeholder, value in replacements.items():
        js = js.replace(placeholder, json.dumps(value, ensure_ascii=False))
    return js


_STUDY_HOURS_DOM_JS = _render_study_hours_dom_js()


def _hours_region_text(text: str) -> str:
    """截取「今年已训」所在行的文本区域（到下一行标签为止）。"""
    if not text:
        return ""
    start, start_len = -1, 0
    for label in STUDY_HOURS_ROW_LABELS:
        idx = text.find(label)
        if idx >= 0 and (start < 0 or idx < start):
            start, start_len = idx, len(label)
    if start < 0:
        return ""
    region = text[start + start_len:]
    end = len(region)
    for label in STUDY_HOURS_TEXT_END_LABELS:
        idx = region.find(label)
        if idx >= 0:
            end = min(end, idx)
    return region[:end]


def _hours_candidates(region: str) -> list:
    """把区域文本拆成候选学时，按出现顺序返回 [(score, value)]。

    评分（越高越可信）：
      3 = 整格只有「数字(+学时)(+箭头)」
      2 = 整格不含中文（纯数值格）
      1 = 数字出现在本格中文之前（如「848.05学时 2023年以来…」）
      0 = 数字前面已经有中文（说明文字，如「2023年以来已学习848.05学时」）→ 丢弃

    表格布局下 inner_text 会用 \\t 分隔同一行的单元格（「今年已训\\t848.05 学时」），
    所以按「单元格」而不是「整行」评分，否则标签会把同一格的数值一起拖下水。
    """
    out = []
    for raw_line in region.splitlines():
        line = raw_line.replace('\u00a0', ' ')
        for raw_cell in line.split('\t'):
            cell = raw_cell.strip()
            if not cell:
                continue
            m = _HOURS_STRICT_LINE_RE.match(cell)
            if m:
                try:
                    out.append((3, float(m.group(1))))
                except ValueError:
                    pass
                continue
            has_cjk = bool(_HOURS_CJK_RE.search(cell))
            if not has_cjk:
                for m in _HOURS_TOKEN_RE.finditer(cell):
                    try:
                        out.append((2, float(m.group(1))))
                    except ValueError:
                        pass
                continue
            for m in _HOURS_TOKEN_RE.finditer(cell):
                prefix = cell[:m.start()]
                # 数字紧跟在中文/说明文字后面 → 说明句，不算学时
                if _HOURS_CJK_RE.search(prefix):
                    continue
                try:
                    out.append((1, float(m.group(1))))
                except ValueError:
                    pass
    return out


def _required_region_text(text: str) -> str:
    """截取「应训时长」所在行的文本区域（到今年已训/下一段为止）。"""
    if not text:
        return ""
    start, start_len = -1, 0
    for label in STUDY_HOURS_REQUIRED_ROW_LABELS:
        idx = text.find(label)
        if idx >= 0 and (start < 0 or idx < start):
            start, start_len = idx, len(label)
    if start < 0:
        return ""
    region = text[start + start_len:]
    end = len(region)
    for label in STUDY_HOURS_ROW_LABELS + STUDY_HOURS_TEXT_END_LABELS:
        idx = region.find(label)
        if idx >= 0:
            end = min(end, idx)
    return region[:end]


def parse_required_hours_text(text: str) -> Dict[str, Optional[float]]:
    """解析「应训时长」行的集中培训 / 网络自学应完成学时（文本兜底层）。

    这一行是要求值，格式比「今年已训」规整：常见是
    「每年应完成 / 90学时 / 每年应完成 / 50学时」，也可能挤成一行
    「每年应完成 90 学时」或表格里的「应训时长\\t每年应完成\\n90 学时\\t…」。
    所以先取「整格就是数值」的候选，凑不齐两个再按出现顺序放宽。
    """
    result: Dict[str, Optional[float]] = {"required_central": None, "required_online": None}
    region = _required_region_text(text or "")
    if not region:
        return result
    candidates = []          # 按出现顺序的 (是否整格纯数值, 数值)
    for raw_line in region.splitlines():
        line = raw_line.replace('\u00a0', ' ')
        for raw_cell in line.split('\t'):
            cell = raw_cell.strip()
            if not cell:
                continue
            m = _HOURS_STRICT_LINE_RE.match(cell)
            if m:
                try:
                    candidates.append((True, float(m.group(1))))
                except ValueError:
                    pass
                continue
            # 「每年应完成 90 学时」这类标签+数值同格也接受
            for token in _HOURS_TOKEN_RE.finditer(cell):
                try:
                    candidates.append((False, float(token.group(1))))
                except ValueError:
                    pass
    strict = [value for is_strict, value in candidates if is_strict]
    values = strict if len(strict) >= 2 else [value for _is_strict, value in candidates]
    debug(f"应训时长候选: {candidates} -> {values}")
    if values:
        result["required_central"] = values[0]
    if len(values) >= 2:
        result["required_online"] = values[1]
    return result


def parse_study_hours_text(text: str) -> Dict[str, Optional[float]]:
    """从学习中心页面文本解析 集中培训 / 网络自学 学时（文本兜底层）。"""
    result: Dict[str, Optional[float]] = {"central": None, "online": None}
    if not text:
        return result
    region = _hours_region_text(text)
    if region:
        candidates = _hours_candidates(region)
        debug(f"[今年已训]行候选: {candidates}")
        values = [value for _score, value in candidates]
        if values:
            result["central"] = values[0]
            if len(values) >= 2:
                result["online"] = values[1]
            return result
        debug("学习中心[今年已训]行未解析出学时，退化为全文扫描")
    # 兜底：没有行标签时按「应完成X, 应完成Y, 已训A, 已训B」的字段顺序取
    full = [value for _score, value in _hours_candidates(text)]
    debug(f"学时全文字段: {full}")
    if len(full) >= 4:
        result["central"], result["online"] = full[2], full[3]
    elif len(full) >= 2:
        result["central"], result["online"] = full[0], full[1]
    elif len(full) == 1:
        result["central"] = full[0]
    return result


def parse_study_hours_dom(dom: Optional[dict]) -> Dict[str, Optional[float]]:
    """把页面 JS 的结构化解析结果规整成 {central, online, required_central, required_online}。"""
    result: Dict[str, Optional[float]] = {"central": None, "online": None,
                                          "required_central": None, "required_online": None,
                                          "debug": None}
    if not isinstance(dom, dict):
        return result
    result["debug"] = dom.get("debug")
    for key in ("central", "online", "required_central", "required_online"):
        raw = dom.get(key)
        if raw is None:
            continue
        try:
            value = float(raw)
        except (TypeError, ValueError):
            continue
        if value >= 0:
            result[key] = value
    return result


def resolve_study_hours(dom: Optional[dict], text: str) -> Dict[str, object]:
    """合并 DOM 结构化解析与文本兜底解析，返回最终学时。

    central/online 是今年已训，required_central/required_online 是应训时长
    （自动识别目标模式用它当学习目标）。source 只描述今年已训的来源。
    """
    structured = parse_study_hours_dom(dom)
    central, online = structured["central"], structured["online"]
    required_central = structured["required_central"]
    required_online = structured["required_online"]
    had_dom = central is not None or online is not None
    if central is not None and online is not None:
        source = "dom"
    else:
        fallback = parse_study_hours_text(text)
        if central is None:
            central = fallback["central"]
        if online is None:
            online = fallback["online"]
        source = "dom+text" if (had_dom and (central is not None or online is not None)) else "text"
    if required_central is None or required_online is None:
        required = parse_required_hours_text(text)
        if required_central is None:
            required_central = required["required_central"]
        if required_online is None:
            required_online = required["required_online"]
    observed = [kind for kind, value in (("central", central), ("online", online)) if value is not None]
    central = 0.0 if central is None else float(central)
    online = 0.0 if online is None else float(online)
    required_central = 0.0 if required_central is None else float(required_central)
    required_online = 0.0 if required_online is None else float(required_online)
    return {"central": central, "online": online, "total": central + online,
            "required_central": required_central, "required_online": required_online,
            "source": source, "debug": structured["debug"], "observed": observed}
