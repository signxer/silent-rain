#!/usr/bin/env bash
# Preserve the desktop installer artwork and leave the update ZIP untouched.
set -euo pipefail
cd "$(dirname "$0")/../.."
version="${1:-$(cat VERSION)}"
output="dist/Moisten-${version}-native-macOS.dmg"
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
ditto dist/Moisten.app "$stage/Moisten.app"
if command -v create-dmg >/dev/null && create-dmg \
    --volname Moisten --volicon icon.icns --background dmg_assets/dmg_background.png \
    --window-pos 200 120 --window-size 1408 928 --icon-size 128 \
    --icon Moisten.app 482 410 --hide-extension Moisten.app --app-drop-link 925 409 \
    --no-internet-enable "$output" "$stage" && hdiutil verify "$output"; then
    exit 0
fi
echo "Using standard drag-to-install layout"
ln -sfn /Applications "$stage/Applications"
hdiutil create -volname Moisten -srcfolder "$stage" -ov -format UDZO "$output"
hdiutil verify "$output"
