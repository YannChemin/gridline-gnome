#!/usr/bin/env bash
# Takes the test screenshots in screenshots/: a GTK 3 window, a libadwaita
# window and a terminal, in both variants, on a hidden X display (Xvfb), with
# the theme from this folder and none of your own settings. Then makes
# screenshots/overview.png.
#
#   tools/screenshots.sh
# Needs xvfb-run, ImageMagick (import), python3-gi with GTK 3, GTK 4,
# libadwaita and VTE.
# SPDX-License-Identifier: Unlicense
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
OUT=$ROOT/screenshots
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$OUT" "$tmp/data" "$tmp/config/gtk-4.0"
ln -s "$ROOT/themes" "$tmp/data/themes"
ln -s "$ROOT/icons" "$tmp/data/icons"
ln -s "$ROOT/fonts" "$tmp/data/fonts"
# Keep windows off the real desktop.
unset WAYLAND_DISPLAY
export GDK_BACKEND=x11 XDG_DATA_HOME=$tmp/data XDG_CONFIG_HOME=$tmp/config

shot() {  # shot <file> <python script> <mode>
    xvfb-run -a -s "-screen 0 760x600x24" bash -c \
        "python3 '$2' '$3' 2>/dev/null & sleep 2.6; import -window root '$1'; wait"
}
for mode in dark light; do
    cp "$ROOT/themes/Gridline-${mode^}/gtk-4.0/libadwaita.css" "$tmp/config/gtk-4.0/gtk.css"
    shot "$OUT/gtk3-$mode.png" "$ROOT/tools/shots/gtk3_window.py" "$mode"
    shot "$OUT/libadwaita-$mode.png" "$ROOT/tools/shots/gtk4_window.py" "$mode"
    shot "$OUT/terminal-$mode.png" "$ROOT/tools/shots/terminal_window.py" "$mode"
    convert "$OUT/terminal-$mode.png" -crop 760x420+0+0 +repage "$OUT/terminal-$mode.png"
    echo "screenshots/*-$mode.png"
done
python3 - "$OUT" <<'PY'
import sys
from pathlib import Path
from PIL import Image
out = Path(sys.argv[1])
sheet = Image.new("RGB", (760 * 3, 600 * 2), (20, 20, 20))
for row, mode in enumerate(("dark", "light")):
    for col, name in enumerate(("gtk3", "libadwaita", "terminal")):
        sheet.paste(Image.open(out / f"{name}-{mode}.png"), (760 * col, 600 * row))
sheet.save(out / "overview.png")
PY
echo "screenshots/overview.png"
