"""Sign the macOS update archive and its Sparkle feed with the pinned SPM tools."""
import base64
import os
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

NS = "http://www.andymatuschak.org/xml-namespaces/sparkle"
SIGN = Path("native/.build/artifacts/sparkle/Sparkle/bin/sign_update")
REPO = "https://github.com/signxer/Moisten/releases/download"


def render(version, length, signature, notes):
    if not re.fullmatch(r"\d+\.\d+\.\d+", version) or length <= 0:
        raise ValueError("Invalid update metadata")
    if len(base64.b64decode(signature, validate=True)) != 64:
        raise ValueError("Invalid Ed25519 signature")
    ET.register_namespace("sparkle", NS)
    root = ET.Element("rss", version="2.0")
    channel = ET.SubElement(root, "channel")
    ET.SubElement(channel, "title").text = "润物 Moisten"
    item = ET.SubElement(channel, "item")
    ET.SubElement(item, "title").text = f"Moisten {version}"
    ET.SubElement(item, f"{{{NS}}}version").text = version
    ET.SubElement(item, f"{{{NS}}}shortVersionString").text = version
    ET.SubElement(item, f"{{{NS}}}minimumSystemVersion").text = "26.0"
    ET.SubElement(item, "description", {f"{{{NS}}}format": "plain-text"}).text = notes
    ET.SubElement(item, "enclosure", {
        "url": f"{REPO}/v{version}/Moisten-{version}-native-macOS.zip",
        "type": "application/octet-stream", "length": str(length),
        f"{{{NS}}}edSignature": signature,
    })
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def sign_feed(directory, version, notes):
    secret = os.environ.pop("SPARKLE_PRIVATE_KEY", "").strip()
    if len(base64.b64decode(secret, validate=True)) != 32:
        raise ValueError("Missing or invalid SPARKLE_PRIVATE_KEY")

    def tool(*args):
        # Never put the seed into argv, logs, a file, or a child environment.
        return subprocess.run([SIGN, "--ed-key-file", "-", *args], check=True,
                              input=secret + "\n", text=True, capture_output=True).stdout.strip()

    archive = directory / f"Moisten-{version}-native-macOS.zip"
    feed = directory / "appcast.xml"
    signature = tool("-p", archive)
    tool("--verify", archive, signature)
    feed.write_bytes(render(version, archive.stat().st_size, signature, notes))
    tool(feed)
    tool("--verify", feed)


if __name__ == "__main__":
    version = Path("VERSION").read_text().strip()
    notes = Path("CHANGELOG.md").read_text(encoding="utf-8").split(
        f"## {version}\n", 1)[1].split("\n## ", 1)[0].strip()
    sign_feed(Path(sys.argv[1]), version, notes)
