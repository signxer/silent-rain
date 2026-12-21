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
                await context.route("**/*", lambda r: r.fulfill(content_type="text/html", body=html))
                pages = [await context.new_page() for _ in range(10)]
                self.learner.pages = pages
                for page in pages:
                    page.wait_for_timeout = AsyncMock(return_value=None)
                opened = []
                async def play(page, worker, progress):
                    opened.append((worker, page.url.split("/")[-1]))
                    progress(100)
                    return True
                self.learner.find_and_play_video = play
                events = []
                await self.learner.learn_from_urls([URL], 10, events.append, log_callback=Mock())
                self.assertEqual(self.learner.last_stats, (18, 0))
                self.assertCountEqual([n for _, n in opened], map(str, range(1, 19)))
                self.assertEqual(len(set(w for w, _ in opened)), 10)
                self.assertTrue(any(e.get("manual_total") == e.get("manual_done") == 18 for e in events))
            finally:
                await browser.close()
