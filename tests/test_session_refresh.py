"""Offline regressions for error routes and learning center refresh."""
import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, Mock, patch

from learning_workflow import sync_hours
from main import AutoLearner, _access_error_route


class SessionRefreshTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.learner = AutoLearner(workers=1)
        quiet = patch("main.debug")
        quiet.start()
        self.addCleanup(quiet.stop)

    async def test_denied_player_never_reloads_or_counts_a_document(self):
        for route in ("401", "403?from=course", "login"):
            page = MagicMock(url="https://u.ccb.com/hf/#/" + route)
            page.reload = AsyncMock()
            self.assertFalse(await self.learner.find_and_play_video(page, 0, course_type="图书"))
            page.reload.assert_not_awaited()
            page.query_selector.assert_not_called()
        self.assertFalse(_access_error_route(MagicMock(url="https://u.ccb.com/course/#/detail/401")))

    async def test_retry_stops_if_player_redirects_to_401(self):
        page = MagicMock(url="https://u.ccb.com/hf/#/player")
        page.query_selector = AsyncMock(return_value=None)
        page.wait_for_timeout = AsyncMock()
        page.reload = AsyncMock(side_effect=lambda **_: setattr(page, "url", "https://u.ccb.com/hf/#/401"))
        self.assertFalse(await self.learner.find_and_play_video(page, 0))
        page.reload.assert_awaited_once()

    async def test_reused_center_reloads_document_and_forced_check_bypasses_ttl(self):
        page = MagicMock(url="https://u.ccb.com/portal/#/studyCenter")
        page.is_closed.return_value = False
        page.wait_for_timeout = AsyncMock()
        page.wait_for_selector = AsyncMock()
        page.reload = AsyncMock()
        page.locator.return_value.inner_text = AsyncMock(return_value="")
        page.evaluate = AsyncMock(side_effect=[{"central": value, "online": 51.25}
                                               for value in (237.75, 245.75)])
        for force, expected in ((False, 237.75), (False, 237.75), (True, 245.75)):
            data = await self.learner._get_study_hours(page, force=force)
            self.assertEqual(data["central"], expected)
        self.assertEqual(page.reload.await_count, 2)

    async def test_sequential_forced_checks_in_same_clock_tick(self):
        self.learner._fetch_study_hours = AsyncMock(side_effect=[
            {"central": 237.75}, {"central": 245.75}])
        with patch("main.time.time", return_value=1000.0):
            await self.learner._get_study_hours(force=True)
            result = await self.learner._get_study_hours(force=True)
        self.assertEqual(result["central"], 245.75)

    async def test_concurrent_refreshes_share_one_request(self):
        async def fetch(_):
            await asyncio.sleep(0.01)
            return {"central": 245.75, "online": 51.25}
        self.learner._fetch_study_hours = AsyncMock(side_effect=fetch)
        results = await asyncio.gather(*(self.learner._get_study_hours(force=True) for _ in range(4)))
        self.learner._fetch_study_hours.assert_awaited_once()
        self.assertTrue(all(r["central"] == 245.75 for r in results))

    async def test_failed_read_does_not_publish_zeros_or_mark_old_hours_fresh(self):
        missing = {"central": 0, "online": 0, "observed": []}
        self.learner._fetch_study_hours = AsyncMock(return_value=missing)
        save, publish = Mock(), Mock()
        with self.assertRaises(RuntimeError):
            await sync_hours(self.learner, {"_last_central_hours": 237.75}, save, publish, Mock(), force=True)
        save.assert_not_called()
        publish.assert_not_called()
        self.assertIsNone(self.learner._hours_cache["value"])
        with self.assertRaises(ValueError):
            self.learner._hours_update(missing)
        partial = self.learner._hours_update({**missing, "observed": ["online"]})
        self.assertEqual(partial["online"], 0)
        self.assertNotIn("central", partial)

    async def test_platform_refresh_in_browser_with_local_responses(self):
        from playwright.async_api import async_playwright
        async with async_playwright() as playwright:
            try:
                browser = await playwright.chromium.launch()
            except Exception as exc:
                self.skipTest(str(exc))
            try:
                ctx = await browser.new_context()
                self.learner.context = ctx
                value = 237.75

                async def respond(route):
                    # Stacked columns must not both resolve to the first number.
                    rows = ["总体培训情况", "集中培训", "网络自学", "应训时长", "90学时",
                            "50学时", "今年已训", f"{value}学时", "51.25学时", "完成进度"]
                    await route.fulfill(content_type="text/html; charset=utf-8",
                                        body="".join(f"<div>{row}</div>" for row in rows))

                await ctx.route("**/*", respond)
                page = await ctx.new_page()
                first = await self.learner._get_study_hours(page, force=True)
                self.assertEqual((first["central"], first["online"]), (237.75, 51.25))
                value = 245.75
                for tab in (page, None):
                    result = await self.learner._get_study_hours(tab, force=True)
                    self.assertEqual((result["central"], result["online"]), (245.75, 51.25))
                    self.assertEqual(ctx.pages, [page])
            finally:
                await browser.close()

    async def test_workshop_reopens_401_only_once_without_credit(self):
        learner = self.learner
        page = MagicMock()
        learner.pages = [page]
        learner._get_study_hours = AsyncMock(return_value={"central": 10, "online": 0})
        page.goto = page.reload = page.wait_for_selector = page.wait_for_timeout = AsyncMock()
        rows = page.locator.return_value
        rows.count = AsyncMock(return_value=1)
        row = rows.nth.return_value
        row.inner_text = AsyncMock(return_value="课程")
        button = row.locator.return_value.first
        button.count = AsyncMock(return_value=1)
        button.click = AsyncMock()
        popup = MagicMock(url="https://u.ccb.com/hf/#/401")
        popup.wait_for_load_state = AsyncMock()
        popup.close = AsyncMock()
        denied = asyncio.Future()
        denied.set_result(popup)
        page.expect_event.return_value.__aenter__.return_value.value = denied

        def on_log(text, *_):
            if "课程访问受限" in text:
                learner._stop_event.set()

        with patch.object(learner, "mark_workshop_completed") as completed:
            await asyncio.wait_for(learner.parallel_learn_courses(
                [("ws", 0, {"title": "课程"}, "班")], {},
                progress_callback=lambda _: None, log_callback=on_log), timeout=5)
            completed.assert_not_called()
        self.assertEqual(button.click.await_count, 2)
        self.assertEqual(popup.close.await_count, 2)
        self.assertEqual(learner.last_stats, (0, 1))
