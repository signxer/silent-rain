#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build/icon.iconset
swift branding/Book.swift
for size in 16 32 128 256 512; do
  cp "build/icon-$size.png" "build/icon.iconset/icon_${size}x${size}.png"
  source="build/icon-$((size*2)).png"
  if [ "$size" = 512 ]; then source=icon.png; fi
  cp "$source" "build/icon.iconset/icon_${size}x${size}@2x.png"
done
iconutil -c icns build/icon.iconset -o icon.icns
cp icon.png icon-dark.png native/Design/flux/assets/
