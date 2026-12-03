#!/usr/bin/env bash
# Downloads the Papirus icon theme (GPL-3.0, PapirusDevelopmentTeam) into
# icons/: Papirus, Papirus-Dark and Papirus-Light, with its licence. The
# Gridline icon themes inherit from them (tools/build.py).
#
#   tools/fetch_icons.sh            # the latest release
#   tools/fetch_icons.sh 20260801   # a given release
# SPDX-License-Identifier: Unlicense
set -euo pipefail
cd "$(dirname "$0")/.."
repo=PapirusDevelopmentTeam/papirus-icon-theme
tag=${1:-$(curl -fsSL "https://api.github.com/repos/$repo/releases/latest" |
    python3 -c 'import json, sys; print(json.load(sys.stdin)["tag_name"])')}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
echo "Downloading Papirus $tag..."
curl -fL --progress-bar -o "$tmp/papirus.tar.gz" "https://github.com/$repo/archive/refs/tags/$tag.tar.gz"
tar -xzf "$tmp/papirus.tar.gz" -C "$tmp"
src=$(find "$tmp" -maxdepth 1 -type d -name 'papirus-icon-theme-*' | head -1)
for theme in Papirus Papirus-Dark Papirus-Light; do
    rm -rf "icons/$theme"
    cp -a "$src/$theme" "icons/$theme"
done
cp "$src/LICENSE" icons/LICENSE.Papirus
echo "$tag" >icons/PAPIRUS_VERSION
du -sh icons/Papirus*
