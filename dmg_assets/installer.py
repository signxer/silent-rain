"""Build and verify the Finder layout without Apple events or an interactive desktop."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

WINDOW = ((180, 120), (680, 412))
POSITIONS = {"Moisten.app": (170, 215), "Applications": (510, 215)}
ICON_SIZE = 104


def verify(image):
    from ds_store import DSStore
    run = subprocess.check_call
    run(["hdiutil", "verify", image])
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        run(["hdiutil", "attach", "-readonly", "-nobrowse", "-mountpoint", root, image])
        try:
            with DSStore.open(str(root / ".DS_Store"), "r") as ds:
                window = ds["."]["bwsp"]
                icons = ds["."]["icvp"]
                if window["WindowBounds"] != str(WINDOW).replace("(", "{").replace(")", "}"):
                    raise ValueError(window)
                if icons["iconSize"] != ICON_SIZE or not icons.get("backgroundImageAlias"):
                    raise ValueError("Missing icon size or background")
                for name, position in POSITIONS.items():
                    if tuple(ds[name]["Iloc"]) != position:
                        raise ValueError(f"Wrong Finder position for {name}")
            if os.readlink(root / "Applications") != "/Applications":
                raise ValueError("Invalid Applications link")
            if not (root / ".background.tiff").is_file():
                raise ValueError("Missing dual-resolution background")
            run(["codesign", "--verify", "--deep", "--strict", root / "Moisten.app"])
            print("Verified drag-to-install layout", WINDOW, POSITIONS)
        finally:
            run(["hdiutil", "detach", root])


def package(app, image):
    from dmgbuild import build_dmg
    build_dmg(image, "Moisten", settings={
        "files": [app], "symlinks": {"Applications": "/Applications"},
        "icon": "icon.icns", "format": "UDZO",
        "background": "dmg_assets/dmg_background.png",
        "window_rect": WINDOW, "icon_locations": POSITIONS,
        "icon_size": ICON_SIZE, "text_size": 13,
        "show_toolbar": False, "show_status_bar": False, "show_sidebar": False,
    })
    verify(image)


if __name__ == "__main__":
    package(*sys.argv[1:])
