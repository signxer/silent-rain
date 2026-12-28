"""Learning workflow shared by the desktop frontends."""
import asyncio
from concurrent.futures import ThreadPoolExecutor, wait
import http.client
import json
import math
import re
from datetime import datetime
from decimal import Decimal

from main import _atomic_json_dump, manual_short_link, _resolve_short_link
from course_hours import CourseCounter

WORKSHOPS_URL = "https://u.ccb.com/workshop/#/index?collegeId=&departmentId=&orderby=praise"
ONLINE_URL = "https://u.ccb.com/course/#/list/1"
PHASES = (("central", "集中培训"), ("online", "网络自学"))


def read_config(path):
    try:
        with open(path, encoding="utf-8") as file:
            data = json.load(file)
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    return {}


def merge_config(path, patch):
    config = read_config(path)
    config.update(patch)
    _atomic_json_dump(path, config)
    return config


def amount(value):
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return 0.0
    return number if math.isfinite(number) and number > 0 else 0.0


def resolve_required_goal(required_value, last_recorded=0):
    value = amount(required_value)
    if value:
        return value, "page"
    fallback = amount(last_recorded)
    if fallback:
        return fallback, "cached"
    return 0.0, "missing"


_short_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="short-link")


def expand_manual_text(text):
    """仅在后台调用。按行替换成功的短链，保留空行、说明及未能解析的原文。"""
    lines = text.split("\n")
    keys = [manual_short_link(line) for line in lines]
    jobs = {key: _short_pool.submit(_resolve_short_link, key)
            for key in dict.fromkeys(keys) if key}
    if not jobs:
        return text
    done, pending = wait(jobs.values(), timeout=8)
    for future in pending:
        future.cancel()
    replacements = {}
    for key, job in jobs.items():
        if job not in done:
            continue
        try:
            target = job.result()
        except (OSError, ValueError, http.client.HTTPException):
            continue
        if not parse_manual_urls(target)[2]["未知"]:
            replacements[key] = target
    return "\n".join(replacements.get(key, line) for key, line in zip(keys, lines))


def parse_manual_urls(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    valid = []
    types = {"专题班": 0, "训练营": 0, "课程页": 0, "频道学习页": 0, "考试": 0, "短链接": 0, "未知": 0}
    for line in lines:
        short = manual_short_link(line)
        url = short or line
        if "ccb.com" not in url or not url.startswith(("http://", "https://")):
            continue
        valid.append(url)
        if short:
            types["短链接"] += 1
        elif re.search(r"/ote/|#/exampreview|#/userexam|#/shamexam", url):
            types["考试"] += 1
        elif re.search(r"#/channel/show/[^/?#]+", url):
            types["频道学习页"] += 1
        elif "/trainingcamp/" in url:
            types["训练营"] += 1
        elif "/workshop/" in url:
            types["专题班"] += 1
        elif "/course/" in url:
            types["课程页"] += 1
        else:
            types["未知"] += 1
    return lines, valid, types


def normalized_goals(config):
    goals = {
        phase: {
            "value": amount(config.get(f"{phase}_goal")),
            "mode": "remain" if config.get(f"{phase}_mode") == "remain" else "target",
            "source": "required" if config.get(f"{phase}_source") == "required" else "custom",
        }
        for phase, _ in PHASES
    }
    if not any(goal["value"] or goal["source"] == "required" for goal in goals.values()):
        phase = "central" if config.get("goal_type") == "central" else "online"
        goals[phase]["value"] = amount(config.get("study_goal"))
    return goals


async def sync_hours(learner, cache, save, hours, log, *, force=False):
    data = await learner._get_study_hours(force=force)
    observed = data.get("observed", data.keys())
    current = {phase: amount(data.get(phase)) for phase, _ in PHASES if phase in observed}
    required = {phase: amount(data.get(f"required_{phase}")) for phase, _ in PHASES}
    cached_hours = {
        phase: amount(cache[f"_last_{phase}_hours"]) for phase, _ in PHASES
        if not force and phase not in current and f"_last_{phase}_hours" in cache
    }
    if force and not current:
        raise RuntimeError("未读取到平台最新学时，已保留原有读数")
    cached = bool(cached_hours)
    if cached:
        log("使用上次记录的学时", "yellow")
    snapshot = {**cached_hours, **current, "cached": cached,
                "updated": datetime.now().strftime("%H:%M:%S")}
    patch = {}
    for phase, _ in PHASES:
        if phase in current:
            patch[f"_last_{phase}_hours"] = current[phase]
        if required[phase]:
            patch[f"_last_required_{phase}_hours"] = required[phase]
        snapshot[f"required_{phase}"] = required[phase] or amount(
            cache.get(f"_last_required_{phase}_hours")
        )
    hours(snapshot)
    try:
        save(patch)
    except OSError as exc:
        log(f"无法保存学时记录：{exc}", "yellow")
    return {**cached_hours, **current}, required


async def run_learning(learner, config, *, stop, ask, event, progress, hours, log, save):
    """Run a logged-in learner and return its final result."""

    def result(status):
        success, failed = learner.last_stats
        return {"status": "stopped" if stop.is_set() else status, "success": success, "failed": failed}

    learner.course_counter = None
    workers = learner.workers
    tags = list(config.get("selected_tags") or [])
    if config.get("mode") == "manual":
        urls = config.get("manual_urls") or []
        if not urls:
            return result("unconfigured")
        if stop.is_set():
            return result("stopped")
        event("stage", {"phase": "manual"})
        manual_status = ""
        blocked_items = False

        def manual_progress(payload):
            nonlocal manual_status, blocked_items
            if "manual_status" in payload:
                manual_status = payload["manual_status"]
            if "需人工" in payload.get("status", ""):
                blocked_items = True
            progress(payload)

        collected = await learner.learn_from_urls(urls, workers, manual_progress, hours, log)
        incomplete = (collected is False or blocked_items or learner.last_stats[1] > 0
                      or "未识别到" in manual_status or "没有可学习" in manual_status
                      or "未开启" in manual_status or "未配置" in manual_status)
        return result("incomplete" if incomplete else "completed")

    goals = normalized_goals(config)
    if not any(goal["value"] or goal["source"] == "required" for goal in goals.values()):
        log("未设定学习目标，退出", "yellow")
        return result("unconfigured")

    current, required = {}, {}
    event("stage", {"phase": "syncing"})
    try:
        current, required = await sync_hours(learner, config, save, hours, log)
    except Exception as exc:
        log(f"学时检查失败：{exc}", "yellow")

    phases = []
    baselines = {}
    missing_required = False
    for phase, name in PHASES:
        goal = goals[phase]
        value = goal["value"]
        if goal["source"] == "required":
            value, origin = resolve_required_goal(required.get(phase), config.get(f"_last_required_{phase}_hours"))
            if not value:
                missing_required = True
                log(f"未能识别{name}应训时长，跳过该阶段", "yellow")
            elif origin == "cached":
                log(f"{name}应训时长沿用上次记录：{value:g} 学时", "yellow")
        baseline = current.get(phase, amount(config.get(f"_last_{phase}_hours")))
        baselines[phase] = baseline
        target = value
        if value and goal["mode"] == "remain":
            target = float(Decimal(str(value)) + Decimal(str(baseline)))
        elif (value and config.get("goal_stop_mode") == "internal" and phase not in current
              and f"_last_{phase}_hours" not in config):
            missing_required = True
            log(f"无法确认{name}起始学时，已跳过。请同步平台学时后再试。", "yellow")
            continue
        event("goal", {"phase": phase, "value": value, "baseline": baseline, "target": target})
        if target > baseline:
            phases.append((phase, name, target))

    if not phases:
        if not missing_required:
            log("已达到全部学习目标，无需学习", "bold green")
        return result("unconfigured" if missing_required else "goal_reached")

    if config.get("goal_stop_mode") == "internal":
        learner.course_counter = CourseCounter(baselines, hours, log)
        learner.course_counter.publish()
        log("按内部计数停止。以本次起始学时为基准，完成整门课后累加课程学时。", "blue")

    incomplete = missing_required
    success = failed = 0
    for phase, name, target in phases:
        if stop.is_set():
            break
        learner.study_goal = target
        learner.goal_type = phase
        learner.last_stats = (0, 0)
        event("stage", {"phase": phase})
        if phase == "central":
            ok = await _learn_central(learner, stop, ask, progress, hours, log, tags, workers)
        else:
            ok = await learner.learn_course_list(ONLINE_URL, log_callback=log,
                                                progress_callback=progress, hours_callback=hours)
        completed_count, failed_count = learner.last_stats
        success += completed_count
        failed += failed_count
        if ok and not stop.is_set():
            log(f"✓ {name}阶段完成", "bold green")
        elif not stop.is_set():
            log(f"{name}阶段未完成", "yellow")
            incomplete = True
    # A short run may finish before the first periodic check. Do not replace
    # internal completion estimates with a lagging platform total.
    if not stop.is_set() and config.get("goal_stop_mode") != "internal":
        event("stage", {"phase": "final_sync"})
        try:
            await asyncio.wait_for(sync_hours(learner, config, save, hours, log, force=True), 25)
        except Exception as exc:
            log(f"未能同步任务结束时的学时：{exc}", "yellow")
    learner.last_stats = (success, failed)
    return result("incomplete" if incomplete else "completed")


async def _learn_central(learner, stop, ask, progress_cb, hours_cb, log, tags, cfg_workers):
    # The worker pool owns learner.pages, so the pager needs a separate tab.
    page = await learner.context.new_page()
    try:
        return await _learn_central_on_page(
            learner, page, stop, ask, progress_cb, hours_cb, log, tags, cfg_workers,
        )
    finally:
        try:
            await page.close()
        except Exception:
            pass


async def _learn_central_on_page(learner, page, stop, ask, progress_cb, hours_cb, log,
                                 tags, cfg_workers):
    # 加载专题班列表页（刷新直到标签树出来，最多重试 N 次防止无限卡死）
    tags_by_category = {}
    load_attempt = 0
    MAX_TAG_LOAD = 10
    while not tags_by_category and not stop.is_set():
        load_attempt += 1
        if load_attempt > MAX_TAG_LOAD:
            log(f"标签加载失败（{MAX_TAG_LOAD}次），按不筛选继续学习", "yellow")
            break
        try:
            await page.goto(WORKSHOPS_URL, wait_until="domcontentloaded", timeout=20000)
            await page.wait_for_timeout(6000)
        except Exception:
            pass

        # 检查是否还在登录页（session过期）
        body = ""
        try:
            body = await page.locator("body").inner_text(timeout=3000)
        except Exception:
            pass
        if "立即登录" in body or "密码登录" in body or "统一认证" in body:
            log("Session过期，请在浏览器中重新登录...", "red")
            await page.goto("https://u.ccb.com/portal/#/study", wait_until="domcontentloaded", timeout=15000)
            # 等待用户手动登录（停止/退出时立即跳出）
            for _ in range(120):
                if stop.is_set():
                    break
                await asyncio.sleep(2)
                try:
                    check_body = await page.locator("body").inner_text(timeout=2000)
                    if "立即登录" not in check_body and "密码登录" not in check_body:
                        break
                except Exception:
                    pass
            if not stop.is_set():
                log("登录成功，继续加载...", "green")
            continue

        try:
            tags_by_category = await learner.get_available_tags(page) or {}
        except Exception:
            pass

        if tags_by_category:
            tag_count = sum(len(v) for v in tags_by_category.values())
            log(f"发现 {tag_count} 个标签", "blue")
            break

        log(f"标签未加载，重试({load_attempt})...", "yellow")
        await page.wait_for_timeout(3000)

    if stop.is_set():
        return False
    if tags or tags_by_category:
        tags = await ask("tags", {"saved": tags, "categories": tags_by_category})
    if stop.is_set():
        return False
    if tags:
        learner.tags_to_learn = tags
        if not await learner.filter_by_tags(page):
            log("标签筛选失败，停止集中培训", "red")
            return False

    progress = learner.load_progress()
    completed_ids = set(progress.get("completed_ws_ids", []))
    last_page = progress.get("last_page", 1)
    page_num = 1
    if last_page > 1 and await ask("resume", {"page": last_page}):
        while page_num < last_page and not stop.is_set():
            if not await learner.go_to_next_page(page):
                break
            page_num += 1
            await page.wait_for_timeout(1000)
    if stop.is_set():
        return False

    detail_page = await learner.context.new_page()
    try:
        return await _run_central_courses(
            learner, page, detail_page, page_num, completed_ids, stop,
            progress_cb, hours_cb, log, cfg_workers,
        )
    finally:
        try:
            await detail_page.close()
        except Exception:
            pass


async def _run_central_courses(learner, page, detail_page, page_num, completed_ids, stop,
                               progress_cb, hours_cb, log, cfg_workers):
    no_more_pages = False
    tasks = []
    ws_locks = {}

    # 采集课程，至少凑够 worker 数量再开始学（除非已无更多页）
    while len(tasks) < cfg_workers and not no_more_pages:
        if stop.is_set():
            break
        workshops = await learner.get_workshops(page)
        if not workshops:
            no_more_pages = True
            break
        log(f"第 {page_num} 页: {len(workshops)} 个专题班", "blue")
        completed_ids.update(learner.save_workshop_page(page_num))
        new_tasks, new_locks = await learner._collect_workshops_courses(
            detail_page, workshops, completed_ids, log_callback=log
        )
        tasks.extend(new_tasks)
        ws_locks.update(new_locks)
        if len(tasks) >= cfg_workers:
            break
        log(f"已采集 {len(tasks)} 门，不足 {cfg_workers}，翻页继续...", "yellow")
        moved = await learner.go_to_next_page(page)
        if not moved:
            no_more_pages = True
        else:
            page_num += 1
            await page.wait_for_timeout(3000)

    if tasks and not stop.is_set():
        log(f"开始学习（{len(tasks)} 门课程, {cfg_workers} 个线程）", "bold blue")
        _fetch_lock = asyncio.Lock()

        async def _refresh_session():
            """刷新session：重新访问登录页触发cookie刷新"""
            log("检测到Session过期，尝试刷新...", "yellow")
            try:
                await detail_page.goto("https://u.ccb.com/portal/#/study",
                                      wait_until="domcontentloaded", timeout=15000)
                await detail_page.wait_for_timeout(5000)
                # 检查是否需要重新登录
                body = await detail_page.locator("body").inner_text(timeout=3000)
                if "立即登录" in body or "密码登录" in body:
                    log("Session已失效，需要重新登录", "red")
                    return False
                log("Session刷新成功", "green")
                return True
            except Exception:
                return False

        async def fetch_more_courses(queue):
            nonlocal no_more_pages, page_num
            if no_more_pages or stop.is_set():
                return 0
            async with _fetch_lock:
                if no_more_pages or stop.is_set():
                    return 0
                # 队列有其他worker补充的课程，不算空
                if queue.qsize() > 0:
                    return queue.qsize()
                log("课程池空了，自动翻页采集...", "blue")
                # 检查目标是否已达成（用绝对目标值比较）
                if getattr(learner, "course_counter", None) is not None:
                    if learner.course_counter.reached(learner):
                        return 0
                elif learner.study_goal > 0:
                    try:
                        _h = await learner._get_study_hours()
                        if _h.get("central", 0) >= learner.study_goal:
                            log("✓ 集中培训目标已达成", "bold green")
                            return 0
                    except Exception:
                        pass
                # 列表页翻到下一页
                try:
                    moved = await learner.go_to_next_page(page)
                except Exception as e:
                    # 可能是session过期，尝试刷新
                    if "401" in str(e) or "403" in str(e):
                        if await _refresh_session():
                            moved = await learner.go_to_next_page(page)
                        else:
                            no_more_pages = True
                            return 0
                    else:
                        log(f"翻页失败: {e}", "red")
                        no_more_pages = True
                        return 0
                if not moved:
                    log("已到最后一页", "yellow")
                    no_more_pages = True
                    return 0
                page_num += 1
                await page.wait_for_timeout(5000)
                # 从列表页获取专题班（翻页已自动保留筛选状态）
                try:
                    new_ws = await learner.get_workshops(page)
                except Exception as e:
                    log(f"获取专题班失败: {e}", "red")
                    return 0
                if not new_ws:
                    log("下一页无专题班", "yellow")
                    no_more_pages = True
                    return 0
                log(f"自动翻到第 {page_num} 页: {len(new_ws)} 个专题班", "blue")
                completed_ids.update(learner.save_workshop_page(page_num))
                # 用独立页面采集课程（401时刷新session重试）
                new_t, new_l = [], {}
                try:
                    new_t, new_l = await learner._collect_workshops_courses(
                        detail_page, new_ws, completed_ids, log_callback=log
                    )
                except Exception as e:
                    if "401" in str(e) or "403" in str(e):
                        if await _refresh_session():
                            try:
                                new_t, new_l = await learner._collect_workshops_courses(
                                    detail_page, new_ws, completed_ids, log_callback=log
                                )
                            except Exception:
                                pass
                        else:
                            return 0
                    else:
                        log(f"采集课程失败: {e}", "red")
                        return 0
                ws_locks.update(new_l)
                for t in new_t:
                    queue.put_nowait((*t, 0))
                log(f"新增 {len(new_t)} 门课程", "green")
                return len(new_t)

        await learner.parallel_learn_courses(
            tasks, ws_locks, fetch_more_courses, progress_cb, hours_cb, log
        )
        return not stop.is_set()

    log("集中培训：没有需要学习的课程", "yellow")
    return not stop.is_set()
