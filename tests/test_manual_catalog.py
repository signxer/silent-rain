"""手动课程详情页按视频课时调度。仅访问本地模拟页面。"""
import threading
import unittest
from unittest.mock import AsyncMock, Mock, patch

from playwright.async_api import async_playwright
from main import AutoLearner


URL = "https://u.ccb.com/course/#/detail/12345678-1234-4321-abcd-0123456789ab"


class ManualCatalogTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.learner = AutoLearner.__new__(AutoLearner)
        self.learner.study_goal = 0
        self.learner._stop_event = threading.Event()
        self.learner.pages = [AsyncMock()]
        for p in (patch("main.debug"), patch("main.WORKER_STAGGER_SECONDS", 0)):
            p.start()
            self.addCleanup(p.stop)

    async def test_excludes_completed_preserves_partial_and_single_course(self):
        rows = [{"label": f"课时{i}", "title": str(i), "progress": pct}
                for i, pct in enumerate([100, 71, 0], 1)]
        self.learner._manual_detail_lessons = AsyncMock(side_effect=[rows, [], [rows[0]] * 2])
        tasks = await self.learner._expand_manual_details([URL, URL+"b", URL+"c"], Mock())
        self.assertEqual([t["lesson"]["label"] for t in tasks[:-1]], ["课时2", "课时3"])
        self.assertEqual(tasks[-1], URL+"b")

    async def test_initial_catalog_failure_reloads_and_preserves_unknown_progress(self):
        page = self.learner.pages[0]
        page.url = URL
        page.is_closed = Mock(return_value=False)
        rows = [{"label": "课时1", "title": "已完成", "progress": 100},
                {"label": "课时2", "title": "待确认", "progress": None}]
        self.learner._manual_detail_lessons = AsyncMock(side_effect=[RuntimeError("未就绪"), rows])
        tasks = await self.learner._expand_manual_details([URL], Mock())
        self.assertEqual([task["lesson"]["label"] for task in tasks], ["课时2"])
        self.assertEqual([c.args[0] for c in page.goto.await_args_list], [URL, "about:blank", URL])

    async def test_retry_exhaustion_counts_one_failure(self):
        page = self.learner.pages[0]
        page.url = URL
        page.is_closed = Mock(return_value=False)
        lesson = {"label": "课时11", "title": "测试视频", "progress": 0}
        task = {"url": URL, "lesson": lesson, "title": lesson["title"]}
        self.learner._manual_detail_lessons = AsyncMock(return_value=[])
        events = []
        stats = await self.learner._learn_course_urls([task], 1, Mock(), events.append, Mock())
        self.assertEqual(stats, (0, 1))
        self.assertEqual(self.learner._manual_detail_lessons.await_count, 3)
        self.assertEqual([e["status"] for e in events if e.get("status", "").startswith("重试")],
                         ["重试 1/2", "重试 2/2"])
        self.assertEqual([e["manual_done"] for e in events if "manual_done" in e], [0, 1])

    async def test_stop_during_backoff_does_not_count_or_reopen(self):
        page = self.learner.pages[0]
        page.url = URL
        page.is_closed = Mock(return_value=False)
        page.wait_for_timeout.side_effect = lambda ms: self.learner._stop_event.set()
        self.learner._manual_detail_lessons = AsyncMock(return_value=[])
        task = {"url": URL, "lesson": {"label": "课时16"}, "title": "测试视频"}
        stats = await self.learner._learn_course_urls([task], 1, Mock(), Mock(), Mock())
        self.assertEqual(stats, (0, 0))
        page.goto.assert_not_awaited()

    async def test_retry_skips_lesson_completed_in_meantime(self):
        page = self.learner.pages[0]
        page.url = URL
        page.is_closed = Mock(return_value=False)
        self.learner._manual_detail_lessons = AsyncMock(side_effect=[
            RuntimeError("进度未加载"), [{"progress": 100}]])
        self.learner.find_and_play_video = AsyncMock()
        task = {"url": URL, "lesson": {"label": "课时16"}, "title": "测试视频"}
        stats = await self.learner._learn_course_urls([task], 1, Mock(), Mock(), Mock())
        self.assertEqual(stats, (1, 0))
        self.learner.find_and_play_video.assert_not_awaited()

    async def test_catalog_eighteen_videos_ten_workers(self):
        async with async_playwright() as pw:
            try:
                browser = await pw.chromium.launch()
            except Exception as exc:
                self.skipTest(str(exc))
            try:
                context = await browser.new_context()
                html = '<meta charset="utf-8"><div class="catalog">' + ''.join(
                    f"""<div class="catalog-sec-item" onclick="location.hash='/play/{i}'">
                    <div class="lesson-index">课时{i}</div>
                    <div class="sec-wrapper showProgress"><div class="cell ellipsis">
                    <span class="lesson-class">视频</span>
                    <span class="lesson-name">{i}.测试视频</span>
                    <span class="lesson-rate">(0%)</span></div></div>
                    <div class="lesson-info">20:45</div></div>"""
                    for i in range(1, 19)) + '</div><button>我要学习</button>'
                played = {}
                retries = set()
                async def detail(route):
                    page = route.request.frame.page
                    body = html
                    previous = played.get(page)
                    if previous:
                        # 播完后返回目录，上一节的百分比消失。11、16 首次还缺自身进度。
                        missing = [previous]
                        if previous in (1, 6) and previous not in retries:
                            missing.append(previous + 10)
                            retries.add(previous)
                        for i in missing:
                            body = body.replace(f'>{i}.测试视频</span>\n                    <span class="lesson-rate">(0%)',
                                                f'>{i}.测试视频</span>\n                    <span class="lesson-rate">')
                    await route.fulfill(content_type="text/html", body=body)
                await context.route("**/*", detail)
                pages = [await context.new_page() for _ in range(10)]
                self.learner.pages = pages
                for page in pages:
                    page.wait_for_timeout = AsyncMock(return_value=None)
                opened = []
                async def play(page, worker, progress):
                    played[page] = int(page.url.split("/")[-1])
                    opened.append((worker, page.url.split("/")[-1]))
                    progress(100)
                    return True
                self.learner.find_and_play_video = play
                events = []
                await self.learner.learn_from_urls([URL], 10, events.append, log_callback=Mock())
                self.assertEqual(self.learner.last_stats, (18, 0))
                self.assertCountEqual([n for _, n in opened], map(str, range(1, 19)))
                self.assertEqual(len(set(w for w, _ in opened)), 10)
                self.assertEqual(retries, {1, 6})
                self.assertCountEqual([e["wid"] for e in events if e.get("status") == "重试 1/2"], [0, 5])
                self.assertTrue(any(e.get("manual_total") == e.get("manual_done") == 18 for e in events))
            finally:
                await browser.close()
