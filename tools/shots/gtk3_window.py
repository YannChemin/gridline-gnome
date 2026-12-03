# Test window for tools/screenshots.sh; argument: dark or light.
# SPDX-License-Identifier: Unlicense
import sys

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

mode = sys.argv[1]
s = Gtk.Settings.get_default()
s.set_property("gtk-theme-name", f"Gridline-{mode.title()}")
s.set_property("gtk-icon-theme-name", f"Gridline-{mode.title()}")
w = Gtk.Window()
w.set_default_size(760, 560)
hb = Gtk.HeaderBar(title="Files — Gridline", show_close_button=True)
w.set_titlebar(hb)
hb.pack_start(
    Gtk.Button.new_from_icon_name("go-previous-symbolic", Gtk.IconSize.BUTTON)
)
paned = Gtk.Paned()
w.add(paned)
side = Gtk.ListBox()
for n, i in (
    ("Home", "user-home"),
    ("Documents", "folder-documents"),
    ("Downloads", "folder-download"),
    ("Pictures", "folder-pictures"),
    ("Trash", "user-trash"),
):
    r = Gtk.Box(spacing=8)
    r.set_margin_start(8)
    r.set_margin_top(4)
    r.set_margin_bottom(4)
    r.pack_start(
        Gtk.Image.new_from_icon_name(i, Gtk.IconSize.LARGE_TOOLBAR), False, False, 0
    )
    r.pack_start(Gtk.Label(label=n), False, False, 0)
    side.add(r)
side.select_row(side.get_row_at_index(1))
side.set_size_request(200, -1)
paned.pack1(side, False, False)
box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
box.set_border_width(16)
paned.pack2(box, True, False)
flow = Gtk.FlowBox()
flow.set_max_children_per_line(5)
for n, i in (
    ("dev", "folder"),
    ("grassdata", "folder"),
    ("Music", "folder-music"),
    ("report.pdf", "application-pdf"),
    ("install.sh", "text-x-script"),
    ("photo.png", "image-png"),
    ("notes.txt", "text-x-generic"),
    ("video.mp4", "video-x-generic"),
):
    b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    b.pack_start(Gtk.Image.new_from_icon_name(i, Gtk.IconSize.DIALOG), False, False, 0)
    b.pack_start(Gtk.Label(label=n), False, False, 0)
    flow.add(b)
box.pack_start(flow, False, False, 0)
e = Gtk.Entry(text="Search…")
box.pack_start(e, False, False, 0)
e.grab_focus()
row = Gtk.Box(spacing=8)
b1 = Gtk.Button(label="Install")
b1.get_style_context().add_class("suggested-action")
b2 = Gtk.Button(label="Remove")
b2.get_style_context().add_class("destructive-action")
row.pack_start(b1, False, False, 0)
row.pack_start(b2, False, False, 0)
row.pack_start(Gtk.Button(label="Cancel"), False, False, 0)
sw = Gtk.Switch(active=True)
row.pack_end(sw, False, False, 0)
row.pack_end(Gtk.CheckButton(label="Follow", active=True), False, False, 0)
box.pack_start(row, False, False, 0)
pb = Gtk.ProgressBar(fraction=0.62)
box.pack_start(pb, False, False, 0)
sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
sc.set_value(40)
box.pack_start(sc, False, False, 0)
tv = Gtk.TextView()
tv.get_buffer().set_text("==> apt batch 2/9\nWARNING: 1 package skipped\n")
box.pack_start(tv, True, True, 0)
w.connect("destroy", Gtk.main_quit)
w.show_all()
w.move(0, 0)
GLib.timeout_add(3500, Gtk.main_quit)
Gtk.main()
