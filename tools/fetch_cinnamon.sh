#!/usr/bin/env bash
# Fetches Cinnamon's default theme (stylesheet and its images) from the
# cinnamon-common package of this system's apt sources, without installing
# it, so that tools/build.py can build the Cinnamon theme on a machine
# without Cinnamon. On a machine with Cinnamon, build.py reads
# /usr/share/cinnamon/theme directly and this is not needed.
#
#   tools/fetch_cinnamon.sh [DEST]   # default: build/cinnamon-theme
# SPDX-License-Identifier: Unlicense
set -euo pipefail
HERE=$(cd "$(dirname "$0")/.." && pwd)
DEST=${1:-$HERE/build/cinnamon-theme}
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

(cd "$TMP" && apt-get download cinnamon-common >/dev/null)
dpkg-deb -x "$TMP"/cinnamon-common_*.deb "$TMP/root"
rm -rf "$DEST"
mkdir -p "$(dirname "$DEST")"
cp -r "$TMP/root/usr/share/cinnamon/theme" "$DEST"
basename "$TMP"/cinnamon-common_*.deb >"$DEST/SOURCE"
echo "Cinnamon theme from $(cat "$DEST/SOURCE") in $DEST"
