"""Offline checks for delayed totals, retries, course groups and queue termination."""
import asyncio
from decimal import Decimal
from pathlib import Path
import sys
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from course_hours import CourseCounter, course_hours
from learning_workflow import run_learning
from main import AutoLearner


class CourseCounterTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.learner = AutoLearner(workers=1)
        self.learner.study_goal = 2
        self.learner._get_study_hours = AsyncMock(return_value={"central": 1, "online": 0})
        self.updates = []
        self.counter = CourseCounter({"central": 1}, self.updates.append, lambda *_: None)
        self.learner.course_counter = self.counter

    def test_parse_explicit_hours(self):
        for text in ("0.25 学时", "学时：0.25", 0.25, "课程学时 0.25"):
            self.assertEqual(course_hours(text), Decimal("0.25"))
        for wrong in ("20分钟", "2/3 学时", "", "70%", None, True, "-1", "NaN"):
            self.assertIsNone(course_hours(wrong))

    async def test_duplicate_callbacks_and_phase_boundaries(self):
        async def finish(key):
            return await self.counter.complete(self.learner, key, "0.2 学时", None)
        await asyncio.gather(*(finish("a") for _ in range(5)))
        self.assertEqual(self.counter.value("central"), Decimal("1.2"))
        self.assertEqual(len(self.updates), 1)
        for key in "bcde":
            reached = await finish(key)
        self.assertTrue(reached)
        self.learner.goal_type = "online"
        self.assertFalse(await finish("a"))
        self.assertEqual(self.updates[-1]["online"], 0.2)
        self.learner._get_study_hours.assert_not_awaited()

    async def test_video_group_credit_once_after_last_pending_video(self):
        group = {"pending": {"a", "b"}, "key": "course", "hours": "1", "learned": False}
        async def finish(key, skipped=False):
            return await self.counter.complete(self.learner, key, None, None, skipped=skipped, group=group)
        self.assertFalse(await finish("b"))
        self.assertFalse(await finish("b"))
        self.assertFalse(self.updates)
        self.assertTrue(await finish("a", True))
        self.assertEqual(self.updates[-1]["central"], 2)
        self.assertTrue(self.updates[-1]["internal"])

    async def test_skipped_stopped_and_unknown_hours(self):
        await self.counter.complete(self.learner, "old", 1, None, skipped=True)
        self.assertFalse(self.updates)
        await self.counter.complete(self.learner, "a", "0.5", None)
        await self.counter.complete(self.learner, "b", None, None)
        self.learner._get_study_hours.assert_awaited_once_with(None, force=True)
        self.assertEqual(self.updates[-1]["central"], 1.5)
        self.learner._stop_event.set()
        await self.counter.complete(self.learner, "c", 1, None)
        self.assertEqual(self.counter.value("central"), Decimal("1.5"))

    async def test_default_network_and_internal_append(self):
        async def online(*args, **kwargs):
            if self.learner.course_counter:
                self.assertEqual(self.learner.study_goal, 0.3)
                self.assertTrue(await self.learner.course_counter.complete(self.learner, "a", 0.2, None))
            return True
        self.learner.learn_course_list = online
        self.learner._get_study_hours.return_value = {"online": 0.1}
        saves = []
        config = {"online_goal": 0.2, "online_mode": "remain"}
        for mode in ("network", "internal"):
            if mode == "internal":
                config["goal_stop_mode"] = mode
            await run_learning(self.learner, config, stop=self.learner._stop_event, ask=None,
                               event=lambda *_: None, progress=None, hours=self.updates.append,
                               log=lambda *_: None, save=saves.append)
            self.assertEqual(self.learner.course_counter is None, mode == "network")
        self.assertEqual(self.updates[-1]["online"], 0.3)
        self.assertTrue(all(p["_last_online_hours"] == 0.1 for p in saves))

    async def test_workshop_goal_does_not_requeue_completed_course(self):
        page = MagicMock()
        self.learner.pages = [page]
        page.goto = page.reload = page.wait_for_selector = page.wait_for_timeout = AsyncMock()
        rows = page.locator.return_value
        rows.count = AsyncMock(return_value=1)
        row = rows.nth.return_value
        row.inner_text = AsyncMock(return_value="第一门")
        button = row.locator.return_value.first
        button.count = AsyncMock(return_value=1)
        button.click = AsyncMock()
        popup = MagicMock()
        popup.wait_for_load_state = popup.wait_for_selector = popup.close = AsyncMock()
        popup.locator.return_value.first.count = AsyncMock(return_value=0)
        pending = asyncio.Future()
        pending.set_result(popup)
        page.expect_event.return_value.__aenter__.return_value.value = pending
        self.learner.find_and_play_video = AsyncMock(return_value=True)
        tasks = [("ws", i, {"title": title, "hours": "1 学时"}, "班") for i, title in enumerate(["第一门","第二门"])]
        with patch.object(self.learner, "mark_workshop_completed"), patch("main.console.print") as output:
            await asyncio.wait_for(self.learner.parallel_learn_courses(
                tasks, {}, progress_callback=lambda _: None, log_callback=lambda *_: None), timeout=3)
        output.assert_not_called()
        self.assertEqual(self.learner.last_stats, (1, 0))
        self.learner.find_and_play_video.assert_awaited_once()
        self.learner._get_study_hours.assert_not_awaited()

    async def test_online_credit_from_card_stops_before_second_course(self):
        learner = self.learner
        learner.goal_type = "online"
        learner.study_goal = 0.5
        page = MagicMock()
        learner.context = MagicMock()
        learner.context.new_page = AsyncMock(return_value=page)
        learner._load_online_course_list = AsyncMock(return_value=True)
        learner._advance_online_course_page_state = AsyncMock(return_value={"moved": False})
        learner.load_completed_course_titles = lambda: set()
        learner.load_progress = lambda: {}
        learner.mark_course_completed = MagicMock()
        page.wait_for_selector = page.close = AsyncMock()
        cards = page.locator.return_value
        cards.inner_text = AsyncMock(return_value="")
        cards.count = AsyncMock(return_value=2)
        def card(i):
            mock = MagicMock()
            mock.get_attribute = AsyncMock(side_effect=["课程"+str(i), "#/course?id="+str(i)])
            mock.evaluate = AsyncMock(return_value="0.5")
            return mock
        cards.nth.side_effect = card
        worker = MagicMock()
        worker.is_closed.return_value = False
        worker.goto = worker.wait_for_timeout = AsyncMock()
        worker.url = "https://u.ccb.com/course/#/course?id=0"
        learner.pages = [worker]
        learner._enter_online_course_player = AsyncMock(return_value=worker)
        learner._collect_online_playlist_tasks = AsyncMock(return_value=None)
        learner.find_and_play_video = AsyncMock(return_value=True)
        ok = await asyncio.wait_for(learner.learn_course_list(log_callback=lambda *_: None), timeout=4)
        self.assertTrue(ok)
        self.assertEqual(learner.last_stats, (1, 0))
        learner.find_and_play_video.assert_awaited_once()
        learner._get_study_hours.assert_not_awaited()
