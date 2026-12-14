"""Probe signed and tampered feeds with an isolated copy of the built Mac client."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import plistlib
import subprocess
import sys
import tempfile
import uuid


def check(app, feed):
    data = feed.read_bytes()

    class FeedHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "application/rss+xml")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    with ThreadingHTTPServer(("127.0.0.1", 0), FeedHandler) as server, tempfile.TemporaryDirectory() as temp:
        Thread(target=server.serve_forever, daemon=True).start()

        def change_feed():
            nonlocal data
            altered = data.replace(b"<title>", b"<title>X", 1)
            if altered == data:
                raise RuntimeError("Could not construct tampered feed")
            data = altered

        try:
            probe(Path(temp), app, server.server_port, change_feed)
        finally:
            server.shutdown()


def probe(root, app, port, change_feed):
    contents = root / "Moisten.app/Contents"
    # Do not launch the user's app, write its preferences or run its engine.
    for name in ("MacOS", "Frameworks"):
        subprocess.run(["ditto", app / "Contents" / name, contents / name], check=True)
    info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    if info.get("CFBundleDevelopmentRegion") != "zh-Hans" or info.get("CFBundleLocalizations") != ["zh-Hans"]:
        raise RuntimeError("The host must select Simplified Chinese for Sparkle")
    strings = contents / "Frameworks/Sparkle.framework/Resources/zh_CN.lproj/Sparkle.strings"
    if not strings.is_file():
        raise RuntimeError("Missing Simplified Chinese Sparkle resources")
    version = info["CFBundleVersion"]
    info["SUFeedURL"] = f"http://127.0.0.1:{port}/appcast.xml"
    cmd = [contents / "MacOS/MoistenNative", "--check-update"]
    for current, expected in ((version, "false"), ("0.0.1", "true")):
        info["CFBundleIdentifier"] = "com.moisten.probe." + uuid.uuid4().hex
        info["CFBundleVersion"] = info["CFBundleShortVersionString"] = current
        (contents / "Info.plist").write_bytes(plistlib.dumps(info))
        subprocess.run(["codesign", "--force", "--sign", "-", contents.parent], check=True)
        result = subprocess.run(cmd, stdout=subprocess.PIPE, text=True, timeout=40, check=True)
        print(result.stdout)
        if f"current={current} latest={version} needs_update={expected}" not in result.stdout:
            raise RuntimeError("Unexpected Sparkle update decision")
    # Keep the XML and enclosure valid. Only the feed signature should fail.
    change_feed()
    rejected = subprocess.run(cmd, stderr=subprocess.PIPE, text=True, timeout=40)
    # SUAppcastParseError, not a timeout, network failure or crash.
    if rejected.returncode != 1 or "Sparkle error=1000 " not in rejected.stderr:
        raise RuntimeError("Expected Sparkle to reject modified metadata")
    print("Rejected modified appcast")


if __name__ == "__main__":
    check(Path(sys.argv[1]), Path(sys.argv[2]))
