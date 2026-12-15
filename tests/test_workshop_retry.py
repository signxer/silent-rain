"""离线模拟两个专题班报名后，课表分批可见。"""
import asyncio
from collections import Counter
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from learning_workflow import run_learning
from main import AutoLearner


class WorkshopRetryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        debug = patch("main.debug")
        debug.start()
        self.addCleanup(debug.stop)
        self.learner = AutoLearner.__new__(AutoLearner)
        self.learner._stop_event = threading.Event()
        self.learner.workers = 2
        self.learner.tags_to_learn = []
        self.learner.pages = [AsyncMock()]
        self.page = AsyncMock()
        self.page.locator = Mock(return_value=AsyncMock())
        self.page.locator.return_value.inner_text.return_value = "创建日期"
        self.page.locator.return_value.count.return_value = 1
        self.page.locator.return_value.first = self.page.locator.return_value
        self.learner.context = SimpleNamespace(new_page=AsyncMock(return_value=self.page))
        self.enrolled = Counter()
        self.reads = Counter()
        self.tasks = []

        async def enroll(page, url, log):
            self.enrolled[url.split("=")[-1]] += 1
            return True

        async def parallel(tasks, locks, *args, producer, **kwargs):
            self.tasks.extend(tasks)
            queue = asyncio.Queue()
            await producer(queue)
            while not queue.empty():
                self.tasks.append(queue.get_nowait()[:-1])
            self.assertNotIn("total_ref", kwargs)
            self.learner.last_stats = (len(self.tasks), 0)

        self.learner._enroll_workshop_if_needed = enroll
        self.learner.parallel_learn_courses = parallel

    async def manual(self, delays):
        async def navigate(script):
            self.current = script.split("id=")[1].split("'")[0]

        async def read(page):
            key = self.current
            self.reads[key] += 1
            if self.reads[key] <= delays[key]:
                return []
            return [{"title": key, "action": "立即学习"}]

        self.page.evaluate.side_effect = navigate
        self.learner.get_courses_from_workshop = read
        urls = [f"https://u.ccb.com/workshop/#/detail?id={key}" for key in delays]
        return await run_learning(
            self.learner, {"mode": "manual", "manual_urls": urls},
            stop=self.learner._stop_event, ask=AsyncMock(), event=Mock(),
            progress=Mock(), hours=Mock(), log=Mock(), save=Mock())

    async def test_both_empty_then_second_appears_during_learning(self):
        result = await self.manual({"aa": 1, "bb": 2})
        self.assertEqual(result["status"], "completed")
        self.assertEqual(self.enrolled, {"aa": 1, "bb": 1})
        self.assertEqual(self.reads, {"aa": 2, "bb": 3})
        self.assertEqual([t[0] for t in self.tasks], ["aa", "bb"])

    async def test_first_empty_returns_after_second_started(self):
        await self.manual({"aa": 1, "bb": 0})
        self.assertEqual([t[0] for t in self.tasks], ["bb", "aa"])
        self.assertEqual(self.enrolled, {"aa": 1, "bb": 1})

    async def test_partial_and_total_failure_are_bounded_and_incomplete(self):
        result = await self.manual({"aa": 0, "bb": 99})
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual(result["success"], 1)
        self.assertEqual(self.reads["bb"], 3)
        result = await self.manual({"cc": 99})
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual(self.reads["cc"], 3)

    async def test_shared_page_collects_retries_before_worker_navigation(self):
        self.learner.pages = [self.page]
        self.learner.context = None
        await self.manual({"aa": 0, "bb": 1})
        self.assertEqual([t[0] for t in self.tasks], ["aa", "bb"])
        self.page.close.assert_not_awaited()

    async def test_stop_during_retry(self):
        async def wait(ms):
            if self.reads["aa"]:
                self.learner._stop_event.set()
        self.page.wait_for_timeout.side_effect = wait
        result = await self.manual({"aa": 1})
        self.assertEqual(result["status"], "stopped")
        self.assertEqual(self.reads["aa"], 1)

    async def test_api_distinguishes_pending_access_from_unauthorized(self):
        self.learner._api_lock = None
        self.learner.pages[0].evaluate.return_value = ""
        self.page.evaluate.side_effect = [{"error": "HTTP 400"}, {"error": "HTTP 401"}]
        with patch("main.asyncio.sleep", new=AsyncMock()):
            fetch = self.learner._get_courses_by_api
            self.assertEqual(await fetch(self.page, "aa", Mock()), {"error": "HTTP 400"})
            self.assertIsNone(await fetch(self.page, "bb", Mock()))

    async def test_central_recovers_after_400_and_empty_list(self):
        async def api(page, key, log_callback):
            self.reads[key] += 1
            if self.reads[key] == 1:
                return {"error": "HTTP 400"}
            if key == "bb" and self.reads[key] == 2:
                return {"contentList": []}
            return {"contentList": [{"title": "专题班课程", "hours": 1}]}

        self.learner._get_courses_by_api = api
        self.learner.context.new_page.side_effect = [self.page, self.page]
        workshops = [{"title": key, "detail_link": f"detail?id={key}"} for key in ("aa", "bb")]
        completed = set()
        tasks, locks = await self.learner._collect_workshops_courses(
            self.learner.pages[0], workshops, completed, Mock())
        self.assertEqual(self.enrolled, {"aa": 1, "bb": 1})
        self.assertEqual(self.reads, {"aa": 2, "bb": 3})
        self.assertEqual([t[0] for t in tasks], ["aa", "bb"])
        self.assertFalse(completed)
