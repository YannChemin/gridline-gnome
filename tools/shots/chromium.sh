#!/usr/bin/env bash
# Screenshots of Chromium in its GTK mode with the Gridline theme of this
# folder, on a hidden X display with a throwaway profile (none of your
# Chromium data, nothing of your running Chromium touched): one shot with
# GTK 3 and one with GTK 4, to see which one Chromium follows.
#
#   tools/shots/chromium.sh [dark|light]   # screenshots/chromium-<mode>-gtk3/4.png
#
# Needs chromium, xvfb-run, ImageMagick (import).
# SPDX-License-Identifier: Unlicense
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
mode=${1:-dark}
Mode=${mode^}
OUT=$ROOT/screenshots
mkdir -p "$OUT"

for gtk in 3 4; do
    tmp=$(mktemp -d --suffix=-gridline-chromium)
    mkdir -p "$tmp/profile/Default" "$tmp/config/gtk-3.0" "$tmp/config/gtk-4.0" "$tmp/data"
    ln -s "$ROOT/themes" "$tmp/data/themes"
    ln -s "$ROOT/icons" "$tmp/data/icons"
    ln -s "$ROOT/fonts" "$tmp/data/fonts"
    cp "$ROOT/themes/Gridline-$Mode/gtk-4.0/libadwaita.css" "$tmp/config/gtk-4.0/gtk.css"
    for v in 3.0 4.0; do
        printf '[Settings]\ngtk-theme-name=Gridline-%s\ngtk-icon-theme-name=Gridline-%s\ngtk-application-prefer-dark-theme=%s\n' \
            "$Mode" "$Mode" "$([[ $mode == dark ]] && echo true || echo false)" \
            >"$tmp/config/gtk-$v/settings.ini"
    done
    # GTK mode ("system_theme": 1) and Chromium's own frame drawn in it.
    printf '%s' '{"extensions":{"theme":{"system_theme":1}},"browser":{"custom_chrome_frame":true}}' \
        >"$tmp/profile/Default/Preferences"
    : >"$tmp/profile/First Run"
    env -i PATH="$PATH" HOME="$tmp" XDG_CONFIG_HOME="$tmp/config" \
        XDG_DATA_HOME="$tmp/data" XDG_CACHE_HOME="$tmp/cache" GTK_THEME="Gridline-$Mode" \
        LANG="${LANG:-C.UTF-8}" \
        xvfb-run -a -s "-screen 0 1000x640x24" bash -c "
            chromium --user-data-dir='$tmp/profile' --ozone-platform=x11 --gtk-version=$gtk \
                --no-first-run --no-default-browser-check --disable-sync \
                --window-position=0,0 --window-size=1000,640 about:blank >/dev/null 2>&1 &
            sleep 7
            import -window root '$OUT/chromium-$mode-gtk$gtk.png'
            kill %1 2>/dev/null; wait" >/dev/null 2>&1 || true
    rm -rf "$tmp"
    echo "screenshots/chromium-$mode-gtk$gtk.png"
done
