"""Per-run course credits, independent of the platform's delayed account totals."""
from datetime import datetime
from decimal import Decimal, InvalidOperation
import re


def course_hours(value):
    """Accept a numeric credit field, never infer credits from playback duration."""
    text = str(value).strip()
    match = re.fullmatch(r"(?:课程学时|学时)?\s*[:：]?\s*(\d+(?:\.\d+)?|\.\d+)\s*(?:学时)?", text)
    if not match:
        return None
    try:
        return Decimal(match.group(1))
    except InvalidOperation:
        return None


# Inspect the smallest card containing this link. Never borrow the credit
# from another course, the whole list, an annual total or a player duration.
CARD_CREDITS = r"""link => {
    let node = link;
    for (let i = 0; node && i < 5; ++i, node = node.parentElement) {
        if (node.matches('body,main,html') || node.querySelectorAll('a.p-cursor[title]').length > 1) break;
        for (const key of ['data-hours', 'data-study-hours', 'data-credit-hours', 'data-class-hours']) {
            const val = node.getAttribute(key);
            if (val && /^\d+(?:\.\d+)?$/.test(val.trim())) return val.trim();
        }
        const text = (node.innerText || '').replace(/\s+/g,' ');
        const found = text.match(/(?:^|[^\d.])(\d+(?:\.\d+)?)\s*学时/) ||
                      text.match(/(?:课程学时|学时)\s*[:：]\s*(\d+(?:\.\d+)?)/);
        if (found) return found[1];
    }
    return null;
}"""

DETAIL_CREDITS = r"""() => {
    for (const node of document.querySelectorAll('[data-credit-hours], [data-course-hours], [class*="course-info"], [class*="courseInfo"], [class*="course-detail"], [class*="courseDetail"]')) {
        const val = node.dataset.creditHours || node.dataset.courseHours;
        if (val) return val;
        const text = (node.innerText || '').replace(/\s+/g, ' ');
        const found = text.match(/(?:课程学时|学时)\s*[:：]\s*(\d+(?:\.\d+)?)/) ||
                      text.match(/(?:^|[^\d.])(\d+(?:\.\d+)?)\s*学时/);
        if (found) return found[1];
    }
    return null;
}"""


class CourseCounter:
    """One counter per run. All completion mutations happen before any await."""
    def __init__(self, baselines, hours, log):
        self.base = {phase: Decimal(str(baselines.get(phase, 0))) for phase in ("central", "online")}
        self.earned = dict.fromkeys(self.base, Decimal(0))
        self.floor = dict(self.base)
        self.seen = set()
        self.hours = hours
        self.log = log

    def value(self, phase):
        return max(self.floor[phase], self.base[phase] + self.earned[phase])

    def reached(self, learner):
        return learner.study_goal > 0 and self.value(learner.goal_type) >= Decimal(str(learner.study_goal))

    def publish(self):
        self.hours({**{k: float(self.value(k)) for k in self.base},
                    "internal": True, "updated": datetime.now().strftime("%H:%M:%S")})

    async def complete(self, learner, key, credits, page, *, skipped=False, group=None):
        phase = learner.goal_type
        if learner._stop_event.is_set():
            return False
        if group is not None:
            if key not in group["pending"]:
                return self.reached(learner)
            group["pending"].remove(key)
            group["learned"] |= not skipped
            if group["pending"] or not group["learned"]:
                return self.reached(learner)
            key, credits = group["key"], group["hours"]
        elif skipped:
            return self.reached(learner)
        token = (phase, key)
        if token in self.seen or self.reached(learner):
            return self.reached(learner)
        self.seen.add(token)
        credit = course_hours(credits)
        if credit is None:
            self.log("未识别到课程学时，尝试按平台已获学时核对，不估算时长。", "yellow")
            try:
                snapshot = await learner._get_study_hours(page, force=True)
                value = course_hours(snapshot.get(phase))
                if value is not None and phase in snapshot.get("observed", snapshot):
                    self.floor[phase] = max(self.floor[phase], value)
            except Exception as exc:
                self.log(f"平台学时核对失败：{exc}", "yellow")
        else:
            self.earned[phase] += credit
            name = "集中培训" if phase == "central" else "网络自学"
            self.log(f"{name}内部计数 +{credit:f} 学时，当前 {self.value(phase):f} / {learner.study_goal:g}", "blue")
        self.publish()
        return self.reached(learner)
