# Test window for tools/screenshots.sh: a VTE terminal (the widget GNOME
# Terminal is built on) with the colours of terminal/gridline-<mode>.dconf,
# running a short shell script that prints the 16 colours and some output.
# SPDX-License-Identifier: Unlicense
import ast
import re
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Vte", "2.91")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango, Vte

mode = sys.argv[1]
root = Path(__file__).resolve().parents[2]
conf = dict(
    re.match(r"([\w-]+)=(.*)", line).groups()
    for line in (root / "terminal" / f"gridline-{mode}.dconf").read_text().splitlines()
    if "=" in line
)


def rgba(text):
    c = Gdk.RGBA()
    c.parse(ast.literal_eval(text) if text.startswith("'") else text)
    return c


palette = [rgba(c) for c in ast.literal_eval(conf["palette"])]
term = Vte.Terminal()
term.set_colors(rgba(conf["foreground-color"]), rgba(conf["background-color"]), palette)
term.set_color_cursor(rgba(conf["cursor-background-color"]))
term.set_color_highlight(rgba(conf["highlight-background-color"]))
term.set_color_bold(rgba(conf["bold-color"]))
term.set_font(Pango.FontDescription("DejaVu Sans Mono 11"))
script = r"""
PS1='\[\e[1;36m\]yann@gridline\[\e[0m\]:\[\e[1;34m\]~/dev\[\e[0m\]$ '
printf '\e[1;36m==>\e[0m apt batch \e[1m2/9\e[0m  05-opencl-gpu\n'
printf 'Setting up \e[32mgdal-bin\e[0m (3.10.3) ...\n'
printf '\e[1;33mWARNING:\e[0m 1 package not in the enabled repositories\n'
printf '\e[1;31mERROR:\e[0m step 57 failed (exit 2)\n\n'
for i in 0 1 2 3 4 5 6 7; do printf '\e[4%sm    \e[0m' $i; done; echo
for i in 0 1 2 3 4 5 6 7; do printf '\e[10%sm    \e[0m' $i; done; echo
for i in 1 2 3 4 5 6 7; do printf '\e[3%sm color%s \e[0m' $i $i; done; echo; echo
ls --color=always -p /usr/share | head -0
printf '\e[1;34mbin/\e[0m  \e[1;34mdev/\e[0m  \e[1;32minstall.sh\e[0m  README.md  \e[1;36mlink\e[0m\n'
"""
w = Gtk.Window(title=f"Terminal - Gridline {mode}")
w.set_default_size(760, 420)
w.add(term)
term.spawn_async(
    Vte.PtyFlags.DEFAULT,
    str(Path.home()),
    ["/bin/bash", "--norc", "-i", "-c", script + "\nexec bash --norc -i"],
    ["PS1=$ ", "TERM=xterm-256color"],
    GLib.SpawnFlags.DEFAULT,
    None,
    None,
    -1,
    None,
    None,
    None,
)
w.connect("destroy", Gtk.main_quit)
w.show_all()
GLib.timeout_add(3000, Gtk.main_quit)
Gtk.main()
