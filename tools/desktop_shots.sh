#!/usr/bin/env bash
# Takes screenshots of the installed theme and icons into
# screenshots/desktop-*.png. The Files shot runs in a session of its own on a
# hidden X display (temporary home, settings and D-Bus), so no file, bookmark
# or window of yours can show in it, and none of your settings change. The app
# grid can only be taken from your real session: check that picture before
# publishing it.
#
#   tools/desktop_shots.sh            # files, grid, then hero
#   tools/desktop_shots.sh files      # only the Files window
#   tools/desktop_shots.sh grid hero  # the app grid (you open it), then the
#                                     # README banner cropped from it
#
# The grid shot itself stays out of git (it shows your top bar); hero.png is
# cropped to the app grid and the dock.
#
# The Shell refuses scripted access to the overview, so for the app grid the
# script waits while you press Super+A (or click "Show Apps" in the dock).
# Needs Nautilus, xvfb-run, dbus-run-session, ImageMagick (import), and
# gnome-screenshot for the app grid.
# SPDX-License-Identifier: Unlicense
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
OUT=$ROOT/screenshots
DELAY=${DELAY:-8}
DATA=${XDG_DATA_HOME:-$HOME/.local/share}
CONFIG=${XDG_CONFIG_HOME:-$HOME/.config}
mkdir -p "$OUT"
icons=$(gsettings get org.gnome.desktop.interface icon-theme | tr -d "'")
tag=$(echo "$icons" | tr '[:upper:]' '[:lower:]' | sed 's/^gridline-//')

files() {
    local tmp demo
    tmp=$(mktemp -d --suffix=-gridline-shot)
    demo=$tmp/home
    mkdir -p "$demo"/{Desktop,Documents,Downloads,Music,Pictures,Videos,Projects,Archives}
    # Files need content: an empty file gets the "empty" icon, whatever its
    # name. Only types Files does not thumbnail, or a failed thumbnail of this
    # dummy content would replace the icon.
    for f in build.py notes.md data.csv run.sh backup.tar.gz page.html \
        track.ogg config.json style.css report.tex disk.iso package.deb; do
        echo "demo" >"$demo/$f"
    done
    mkdir -p "$tmp/config/gtk-4.0" "$tmp/config/glib-2.0/settings" "$tmp/data" "$tmp/cache"
    ln -s "$DATA/icons" "$tmp/data/icons"
    ln -s "$DATA/themes" "$tmp/data/themes"
    ln -s "$DATA/fonts" "$tmp/data/fonts"
    cp "$CONFIG/gtk-4.0/gtk.css" "$tmp/config/gtk-4.0/gtk.css" 2>/dev/null || true
    printf 'XDG_%s_DIR="$HOME/%s"\n' DESKTOP Desktop DOCUMENTS Documents \
        DOWNLOAD Downloads MUSIC Music PICTURES Pictures VIDEOS Videos \
        >"$tmp/config/user-dirs.dirs"
    printf '%s\n' \
        "[org/gnome/desktop/interface]" \
        "color-scheme='prefer-dark'" \
        "icon-theme='$icons'" \
        "gtk-theme='Gridline-Dark'" \
        "" \
        "[org/gnome/nautilus/preferences]" \
        "default-folder-viewer='icon-view'" \
        "" \
        "[org/gnome/nautilus/icon-view]" \
        "default-zoom-level='medium'" \
        >"$tmp/config/glib-2.0/settings/keyfile"
    printf '[Settings]\ngtk-icon-theme-name=%s\ngtk-application-prefer-dark-theme=true\n' \
        "$icons" >"$tmp/config/gtk-4.0/settings.ini"
    env -i PATH="$PATH" HOME="$demo" XDG_CONFIG_HOME="$tmp/config" \
        XDG_DATA_HOME="$tmp/data" XDG_CACHE_HOME="$tmp/cache" \
        XDG_DATA_DIRS=/usr/local/share:/usr/share GSETTINGS_BACKEND=keyfile \
        GDK_BACKEND=x11 GVFS_DISABLE_FUSE=1 LANG="${LANG:-C.UTF-8}" \
        xvfb-run -a -s "-screen 0 1100x760x24" dbus-run-session -- bash -c \
        "nautilus --new-window '$demo' >/dev/null 2>&1 & sleep 6; import -window root '$OUT/desktop-files-$tag.png'; kill %1 2>/dev/null" \
        >/dev/null 2>&1 || true
    # Crop to the window (the hidden screen around it is black).
    python3 -c 'import sys
from PIL import Image
img = Image.open(sys.argv[1]).convert("RGB")
img.crop(img.point(lambda v: 255 if v > 4 else 0).getbbox()).save(sys.argv[1])' \
        "$OUT/desktop-files-$tag.png"
    rm -rf "$tmp" 2>/dev/null || true
    echo "screenshots/desktop-files-$tag.png"
}

grid() {
    echo "Open the app grid now (Super+A); the screenshot is taken in $DELAY s."
    gnome-screenshot -d "$DELAY" -f "$OUT/desktop-grid-$tag.png"
    echo "screenshots/desktop-grid-$tag.png"
}

hero() {
    # The README banner: the app grid and the dock of the grid shot, without
    # the top bar and the window thumbnails above the grid (your own content).
    local shot=$OUT/desktop-grid-$tag.png
    [[ -e $shot ]] || { echo "No $shot: run $0 grid first." >&2; exit 1; }
    python3 -c 'import sys
from PIL import Image
img = Image.open(sys.argv[1]).convert("RGB")
w, h = img.size
img.crop((0, round(h * 0.296), w, h)).save(sys.argv[2], optimize=True)' \
        "$shot" "$OUT/hero.png"
    echo "screenshots/hero.png"
}

steps=("$@")
((${#steps[@]})) || steps=(files grid hero)
for step in "${steps[@]}"; do
    case $step in
        files | grid | hero) $step ;;
        *) echo "Usage: $0 [files] [grid] [hero]" >&2; exit 2 ;;
    esac
done
