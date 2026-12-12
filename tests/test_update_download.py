import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import windows_update as updates


class Response(io.BytesIO):
    status = 200
    headers = {}

    def geturl(self):
        return "https://example.org/files/update.zip"


class DownloadTests(unittest.TestCase):
    data = b"PK\x03\x04data"
    url = "https://github.com/signxer/Moisten/releases/download/v1.0.0/Moisten-1.0.0-Windows.zip"

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.target = Path(directory.name) / "update.zip"
        self.curl = Mock(return_value=False)

    def download(self, cancelled=lambda: False):
        return updates.download_package(
            self.url, self.target, size=len(self.data), digest=hashlib.sha256(self.data).hexdigest(),
            progress=lambda *_: None, cancelled=cancelled, curl=self.curl,
            validate=lambda path: path.read_bytes().startswith(b"PK\x03\x04"))

    def test_mirror_success_never_contacts_direct(self):
        with patch("urllib.request.urlopen", return_value=Response(self.data)) as opener:
            self.assertEqual(self.download(), "镜像")
            self.assertEqual([c.args[0].full_url for c in opener.call_args_list], [updates.MIRROR + self.url])
        self.curl.assert_not_called()

    def test_retry_on_network_error_bad_size_html_and_bad_digest(self):
        for broken in [TimeoutError(), b"PK", b"bad html", b"PK\x03\x04oops", self.data + b"extra"]:
            with self.subTest(broken=broken):
                first = Response(broken) if isinstance(broken, bytes) else broken
                with patch("urllib.request.urlopen", side_effect=[first, Response(self.data)]) as opener:
                    self.assertEqual(self.download(), "GitHub 直连")
                    self.assertEqual([c.args[0].full_url for c in opener.call_args_list],
                                     [updates.MIRROR + self.url, self.url])
                    self.assertEqual(self.target.read_bytes(), self.data)
        self.curl.assert_not_called()

    def test_cancel_never_switches_source(self):
        with patch("urllib.request.urlopen", return_value=Response(self.data)) as opener:
            self.assertIsNone(self.download(Mock(side_effect=[False, False, True, True, True])))
            self.assertEqual(opener.call_count, 1)
        self.assertFalse(self.target.exists())
        self.curl.assert_not_called()

    def test_invalid_curl_result_is_discarded(self):
        def bad_curl(url, dest):
            self.assertEqual(url, self.url)
            Path(dest).write_bytes(b"PK\x03\x04oops")
            return True
        self.curl.side_effect = bad_curl
        with patch("urllib.request.urlopen", side_effect=TimeoutError()):
            with self.assertRaisesRegex(RuntimeError, "SHA-256"):
                self.download()
        self.assertFalse(self.target.exists())


@unittest.skipUnless(os.getenv("MOISTEN_LIVE_WINDOWS_FEED"), "Opt in to downloading a published Windows ZIP")
class LiveDownloadTests(unittest.TestCase):
    def test_real_package_and_fallback(self):
        import gui
        feed = json.loads(Path(os.environ["MOISTEN_LIVE_WINDOWS_FEED"]).read_text(encoding="utf-8"))
        with patch.object(gui, "fetch_releases_json", return_value=feed), patch.object(gui, "CURRENT_VERSION", "0.0.0"):
            version, newer, _, links = gui.check_for_update()
        self.assertTrue(newer)
        for mirror in (updates.MIRROR, "https://127.0.0.1:1/"):
            attempts = []
            with tempfile.TemporaryDirectory() as folder, patch.object(updates, "MIRROR", mirror):
                root = Path(folder)
                (root / "_internal").mkdir()
                target = root / "update.zip"
                result = updates.download_package(
                    links["Windows-zip"], target, size=links["Windows-size"], digest=links["Windows-sha256"],
                    progress=lambda name, n, _: attempts.append(name) if n == 0 else None,
                    cancelled=lambda: False, curl=gui._download_via_system_curl, validate=gui._looks_like_installer)
                staged = updates.stage_update(target, root / "Moisten.exe", version, links["Windows-sha256"])
                self.assertTrue(Path(staged).is_file())
                print(version, attempts, result, target.stat().st_size, links["Windows-sha256"], flush=True)
                if mirror.startswith("https://127."):
                    self.assertEqual(attempts[:2], ["镜像", "GitHub 直连"])
                    self.assertTrue(result.startswith("GitHub"))
                else:
                    self.assertEqual(attempts[0], "镜像")
