"""Release metadata contracts shared by native builds and cross-platform CI."""
import base64
import importlib.util
import os
from pathlib import Path
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("sparkle_feed", ROOT / "packaging/sparkle_feed.py")
feed = importlib.util.module_from_spec(spec)
spec.loader.exec_module(feed)


class SparkleFeedTests(unittest.TestCase):
    def test_update_targets_only_native_zip_and_escapes_notes(self):
        signature = base64.b64encode(bytes(64)).decode()
        notes = "升级 & 重启 <test>"
        item = ET.fromstring(feed.render("2.7.9", 123, signature, notes)).find("channel/item")
        self.assertEqual(item.findtext("description"), notes)
        self.assertEqual(item.findtext(f"{{{feed.NS}}}version"), "2.7.9")
        self.assertEqual(item.findtext(f"{{{feed.NS}}}minimumSystemVersion"), "26.0")
        enclosure, = item.findall("enclosure")
        self.assertEqual(enclosure.get("url"),
                         "https://github.com/signxer/Moisten/releases/download/v2.7.9/Moisten-2.7.9-native-macOS.zip")
        self.assertEqual(enclosure.get(f"{{{feed.NS}}}edSignature"), signature)
        self.assertEqual(enclosure.get("length"), "123")

    def test_invalid_metadata_stops_publication(self):
        signature = base64.b64encode(bytes(64)).decode()
        for args in (("2.7.9", 1, ""), ("bad", 1, signature), ("2.7.9", 0, signature)):
            with self.assertRaises(ValueError):
                feed.render(*args, "notes")

    def test_no_implicit_signing_key(self):
        with patch.dict(os.environ, {"SPARKLE_PRIVATE_KEY": ""}):
            with self.assertRaisesRegex(ValueError, "SPARKLE_PRIVATE_KEY"):
                feed.sign_feed(ROOT, "2.7.9", "")

    def test_only_public_key_in_bundle(self):
        key = (ROOT / "native/Resources/SparklePublicKey.txt").read_text().strip()
        self.assertEqual(len(base64.b64decode(key, validate=True)), 32)
        workflow = (ROOT / ".github/workflows/build-native.yml").read_text(encoding="utf-8")
        self.assertIn("plutil -insert SUPublicEDKey", workflow)
        for option in ("SURequireSignedFeed", "SUVerifyUpdateBeforeExtraction"):
            self.assertIn(f"<key>{option}</key><true/>", workflow)
        self.assertIn("packaging/check_sparkle.py", workflow)
