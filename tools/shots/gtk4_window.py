# Test window for tools/screenshots.sh; argument: dark or light.
# SPDX-License-Identifier: Unlicense
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk

mode = sys.argv[1]
app = Adw.Application(application_id="org.test.Demo4")


def act(a):
    Adw.StyleManager.get_default().set_color_scheme(
        Adw.ColorScheme.FORCE_DARK if mode == "dark" else Adw.ColorScheme.FORCE_LIGHT
    )
    w = Adw.ApplicationWindow(application=a, title="Settings")
    w.set_default_size(760, 560)
    tv = Adw.ToolbarView()
    hb = Adw.HeaderBar()
    hb.set_title_widget(Adw.WindowTitle(title="Appearance", subtitle="Gridline"))
    tv.add_top_bar(hb)
    page = Adw.PreferencesPage()
    g = Adw.PreferencesGroup(
        title="Style", description="Light-lines on a near-black ground"
    )
    sr = Adw.SwitchRow(title="Dark style", active=True)
    g.add(sr)
    g.add(Adw.EntryRow(title="Theme name", text="Gridline"))
    ar = Adw.ActionRow(title="Accent", subtitle="Cyan, orange for the human side")
    ar.add_suffix(Gtk.Button(label="Change", valign=3))
    g.add(ar)
    page.add(g)
    g2 = Adw.PreferencesGroup(title="Install")
    bx = Gtk.Box(spacing=8)
    b1 = Gtk.Button(label="Run all")
    b1.add_css_class("suggested-action")
    b1.add_css_class("pill")
    b2 = Gtk.Button(label="Stop")
    b2.add_css_class("destructive-action")
    b2.add_css_class("pill")
    bx.append(b1)
    bx.append(b2)
    g2.add(bx)
    pb = Gtk.ProgressBar(fraction=0.62, margin_top=12)
    g2.add(pb)
    page.add(g2)
    tv.set_content(page)
    w.set_content(tv)
    w.present()
    GLib.timeout_add(3500, lambda: (a.quit(), False)[1])


app.connect("activate", act)
app.run([])
