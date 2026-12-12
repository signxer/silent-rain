"""Create the public manifest from the exact files CI built, before publication."""
import hashlib
import json
from pathlib import Path
import re
import sys


def manifest(directory, version, notes):
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("Invalid version")
    assets = []
    checksums = []
    for channel, suffix in (
        ("Windows", "Windows.exe"),
        ("native-macOS-dmg", "native-macOS.dmg"),
        ("native-macOS-zip", "native-macOS.zip"),
        ("macOS", "macOS.pkg"),
        ("macOS-dmg", "macOS.dmg"),
        ("macOS-zip", "macOS.zip"),
    ):
        filename = f"Moisten-{version}-{suffix}"
        path, = directory.glob(f"*/{filename}")
        size = path.stat().st_size
        if not size:
            raise ValueError(f"Empty asset {filename}")
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        assets.append({"name": channel, "file": filename, "size": size,
                       "sha256": digest.hexdigest()})
        checksums.append(f"{digest.hexdigest()}  {filename}\n")
    if len(list(directory.glob("*/*"))) != len(assets):
        raise ValueError("Unexpected files in release")
    Path("SHA256SUMS.txt").write_text("".join(checksums), encoding="utf-8")
    return {"tag": "v" + version, "assets": assets, "notes": notes}


if __name__ == "__main__":
    version = Path("VERSION").read_text().strip()
    notes = Path("CHANGELOG.md").read_text(encoding="utf-8").split(
        f"## {version}\n", 1)[1].split("\n## ", 1)[0].strip()
    Path("release-notes.md").write_text(notes + "\n", encoding="utf-8")
    print(json.dumps(manifest(Path("artifacts"), version, notes), ensure_ascii=False, indent=2))
