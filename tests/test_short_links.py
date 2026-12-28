import asyncio
import threading
import unittest
from unittest.mock import AsyncMock, Mock, patch

from learning_workflow import parse_manual_urls
from main import AutoLearner, _resolve_short_link

SHORT = "https://s.u.ccb.com/Ab123"
EXAM = "https://u.ccb.com/ote/#/exampreview?examArrangeID=abc&domainName=u.ccb.com"
COURSE = "https://u.ccb.com/course/#/detail/abc"


class ShortLinks(unittest.TestCase):
    def setUp(self):
        self.learner = AutoLearner.__new__(AutoLearner)
        self.learner.pages = [Mock()]
        self.learner._stop_event = threading.Event()
        self.learner._learn_exam_urls = AsyncMock(return_value={"passed": 1})
        self.learner._learn_course_urls = AsyncMock(return_value=(1, 0))

    def test_paste_offline(self):
        with patch("main._short_location") as request:
            _, urls, counts = parse_manual_urls("&#x20; https\\://s.u.ccb.com/Ab123。\xa0\n" + COURSE)
            self.assertEqual(urls, [SHORT, COURSE])
            self.assertEqual((counts["短链接"], counts["未知"]), (1, 0))
            request.assert_not_called()

    def test_redirect_chain_preserves_hash_and_deduplicates(self):
        with patch("main._short_location", side_effect=["/next", EXAM]) as request:
            asyncio.run(self.learner.learn_from_urls([SHORT, SHORT, EXAM], log_callback=Mock()))
            self.assertEqual(request.call_count, 2)
            self.assertEqual(self.learner._learn_exam_urls.await_args.args[0], [EXAM])

    def test_reject_external_downgrade_loop_and_userinfo(self):
        for target in ["https://u.ccb.com.evil.test/", "http://u.ccb.com/", SHORT,
                       "https://u.ccb.com@evil.test/", "//evil.test/"]:
            with patch("main._short_location", return_value=target) as request:
                with self.assertRaises(ValueError):
                    _resolve_short_link(SHORT)
                request.assert_called_once()

    def test_broken_link_does_not_block_course(self):
        with patch("main._short_location", side_effect=[ValueError(), COURSE]):
            asyncio.run(self.learner.learn_from_urls([SHORT, SHORT+"2", COURSE], log_callback=Mock()))
            self.assertEqual(self.learner._learn_course_urls.await_args.args[0], [COURSE])
            self.assertEqual(self.learner.last_stats, (1, 1))

    def test_unavailable_short_link(self):
        with patch("main._short_location", return_value="https://u.ccb.com/"):
            result = asyncio.run(self.learner.learn_from_urls([SHORT], log_callback=Mock()))
            self.assertIs(result, False)
            self.learner._learn_exam_urls.assert_not_awaited()
