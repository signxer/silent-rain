#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
version="${1:-$(cat VERSION)}"
python3 dmg_assets/installer.py dist/Moisten.app "dist/Moisten-${version}-native-macOS.dmg"
