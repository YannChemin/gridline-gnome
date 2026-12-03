# Gridline for GNOME

![The app grid and the dock with the Gridline-Neon-Hue icons](screenshots/hero.png)

A GNOME theme in the look of the Gridline slides and the install window: light-lines
on a near-black ground, cyan for the system, orange for the human side and the
guardrails, green for passed checks. It comes in two variants, **dark** and **light**,
and follows the desktop's light/dark switch. It themes **GNOME** and **Cinnamon**; the
install finds which one is running.

![GTK 3, libadwaita and the terminal, dark and light](screenshots/overview.png)

| Part | What it is |
|---|---|
| GTK 3 | Adwaita's stylesheet of this GTK, recoloured, plus light-line edges and glows |
| GTK 4 / libadwaita | colour overrides in `~/.config/gtk-4.0/gtk.css`, plus light-lines; header titles in Orbitron. Plain GTK 4 apps (Chromium in GTK mode, tools without libadwaita) get GTK 4's own theme recoloured |
| GNOME Shell | the Shell's own stylesheet, recoloured: top bar with a cyan rule, menus and notifications as cards with a light-line edge, Orbitron clock (needs the User Themes extension) |
| Cinnamon | Cinnamon's default theme, recoloured: panels with a cyan rule on the desktop side, menus, notifications and the calendar as cards with a light-line edge, window list and applets with cyan hover; the light variant is Cinnamon's dark theme turned light |
| Icons | [Papirus](https://github.com/PapirusDevelopmentTeam/papirus-icon-theme) (downloaded) with folders recoloured to the Gridline cyan; for the dark variant, two optional neon sets (below) |
| Cursors | 24 shapes drawn here, 108 cursor names, 24 to 96 px: dark fill with a cyan light-line outline (dark), white with a deep cyan outline (light); animated busy rings with an orange segment |
| Wallpapers | the deck's title ground: perspective grid, glowing horizon with an orange start, 3840x2160 |
| GNOME Terminal | a "Gridline" profile whose colours follow the mode |
| Fonts | Orbitron and Rajdhani (OFL), from the slide deck; the interface font is set to Rajdhani SemiBold 12, and the monospace (terminal) font to Hack 11 when Hack is installed (`fonts-hack`) |

![Neon icons: Papirus, Neon mono, Neon hue](previews/icons-neon.png)
![Cursors](previews/cursors-dark.png)
![Cursors, light](previews/cursors-light.png)

## Install

```sh
./install.sh               # for this user, then switch to it
./install.sh --system      # themes, icons and fonts in /usr/share (sudo)
./install.sh --no-activate # copy only
./install.sh --uninstall   # remove, and restore the earlier settings
./install.sh --icons=gridline  # dark-mode icons: neon-hue (default), neon-mono or gridline
./install.sh --desktop=cinnamon  # auto (default), gnome, cinnamon or both
./install.sh --mode=light  # start in light; dark is the default
```

The install starts in the dark variant, or the light one with `--mode=light`, and sets the
desktop's own light/dark switch to match; that switch changes it later.

The desktop is the running one (`XDG_CURRENT_DESKTOP`, else a running `gnome-shell` or
`cinnamon`). Run over ssh with nobody logged in, the install themes the desktops whose
settings are installed, both if both are; `--desktop=` chooses.

The install downloads Papirus and builds the theme if needed. It saves the earlier
settings (themes, cursor, accent, fonts, wallpaper, terminal profile, Shell or Cinnamon theme) in
`~/.local/share/gridline-gnome/previous.conf`, and keeps an earlier
`~/.config/gtk-4.0/gtk.css` as `gtk.css.before-gridline`; `--uninstall` puts both back.

On GNOME, the top bar and menus need the User Themes extension, once:

```sh
sudo apt install gnome-shell-extension-user-theme
# log out and in, then
./install.sh
```

Cinnamon needs nothing more: its theme is chosen through Cinnamon's own setting. Window
title bars keep Cinnamon's window-border theme (Themes > Window borders).

## Light and dark

`~/.local/bin/gridline-mode` watches the desktop's colour scheme and applies the matching
variant: GTK 3 theme, icons, cursor, Shell or Cinnamon theme, libadwaita colours and the
terminal profile's colours.

- **GNOME**: the switch is Settings > Appearance (or the Dark Style quick toggle); the
  follower is `gridline-mode.service`, a systemd user service. The wallpaper switches by
  itself (`picture-uri` / `picture-uri-dark`).
- **Cinnamon**: the switch is Themes > Settings > Dark mode (*Prefer dark mode* gives
  Gridline-Dark, the other two choices Gridline-Light). Cinnamon starts no
  `graphical-session.target`, so the follower runs from
  `~/.config/autostart/gridline-mode.desktop`, and its log goes to `~/.xsession-errors`.
  Cinnamon has one wallpaper key: the follower switches it between the two Gridline
  wallpapers, and leaves a wallpaper of your own alone.

```sh
gridline-mode dark      # force one variant once
gridline-mode light
journalctl --user -u gridline-mode   # what it did
```

### Neon icons (dark variant)

Two icon themes redraw Papirus as Tron-style neon outlines: each shape becomes a bright
line over a faint tint, Papirus' shadow and highlight layers are dropped, and a two-layer
glow surrounds the icon. **Gridline-Neon-Mono** draws everything in Gridline cyan;
**Gridline-Neon-Hue** keeps each icon's own hue as a neon (greys stay cyan), which keeps
apps easier to tell apart. Applications, places, devices, file types and tray icons are
converted; toolbar and symbolic icons are inherited, as GTK recolours them anyway.
Apps that Papirus does not draw (their own icons in `hicolor` or `/usr/share/pixmaps`,
such as GRASS's `qtgrass`) are converted too: SVG icons the same way, PNG-only icons
through a raster filter (glowing silhouette, inner edges, tinted body). Their originals
are stored in `src/app-icons` (with `SOURCES.tsv`), so every build has them;
`python3 tools/neon_icons.py collect` adds the apps installed since. Those icons keep
their applications' licences (`src/app-icons/README.md`).

```sh
gridline-mode icons              # show the current choice
gridline-mode icons neon-mono    # or neon-hue, or gridline (Papirus)
```

Gridline-Neon-Hue is the default. The choice is kept in
`~/.local/share/gridline-gnome/icons` and applies to the dark
variant only: a glow does not read on the light ground. Set it with `gridline-mode`, not
with GNOME Tweaks or `gsettings`, or the next light/dark switch puts it back.

Limits:

- GTK 4 apps already open keep their colours until they are reopened; libadwaita reads
  `gtk.css` only at start-up, and GTK 4.18 has no `prefers-color-scheme` in CSS.
- Open terminal windows switch at once (the profile is rewritten in place).
- Flatpak apps do not see `~/.local/share/themes`.
- Chromium follows the theme only in its GTK mode: Settings > Appearance > Theme: GTK,
  with "Use system title bar and borders" off (Chromium then draws its own frame in the
  theme's colours). `tools/shots/chromium.sh` shows it with GTK 3 and GTK 4.
- A `~/.config/gtk-3.0/gtk.css` of your own is applied on top of the theme and wins
  where they overlap.

## Build

```sh
tools/fetch_icons.sh          # Papirus, latest release (or give a tag)
python3 tools/build.py        # everything; or: gtk3 gtk4 shell cinnamon icons neon cursors wallpapers terminal
python3 tools/neon_icons.py collect   # store the icons of newly installed apps
python3 tools/neon_icons.py preview   # previews/icons-neon.png: Papirus against both neon sets
```

The neon themes (about 170 MB each, 38 000 icons, a few seconds on 8 cores) are built
from the downloaded Papirus and not kept with the source. `tools/neon_icons.py` sets the
line width, tint and glow (`neonify()`); `convert in.svg 48 hue` prints one icon.

`tools/build.py` reads Adwaita's GTK 3 stylesheet and GNOME Shell's stylesheet from the
libraries installed on this machine, so rebuild after a GNOME upgrade. Cinnamon's theme
comes from `/usr/share/cinnamon/theme`; on a machine without Cinnamon,
`tools/fetch_cinnamon.sh` takes it from the `cinnamon-common` package of the apt sources
(downloaded, not installed). The colours are in `tools/palette.py`; the light-line
additions in `src/gtk3.css`, `src/gtk4.css`, `src/shell.css` and `src/cinnamon.css`. Needs `gresource` (libglib2.0-bin), `xcursorgen` (x11-apps) and Pillow;
the neon preview also needs librsvg's GObject bindings (gir1.2-rsvg-2.0, python3-cairo).

## Licences

The theme, scripts, cursors and wallpapers are public domain (Unlicense, `LICENSE`).
The app icons in `src/app-icons` belong to their applications, under their licences.
Papirus is GPL-3.0 (`icons/LICENSE.Papirus`); Orbitron and Rajdhani are under the SIL
Open Font License (`fonts/OFL-*.txt`). The recoloured stylesheets derive from Adwaita
(GTK, LGPL-2.1-or-later), GNOME Shell and Cinnamon (both GPL-2.0-or-later).

## Screenshots

`screenshots/` holds the test captures: `gtk3-*`, `libadwaita-*` and `terminal-*` for each
variant, and `overview.png`. `tools/screenshots.sh` takes them again (hidden X display,
this folder's theme, none of your own settings); run it after a change.
`tools/desktop_shots.sh` takes `desktop-files-<icons>.png` with the installed theme and
icon set, in a session of its own on a hidden display (a demo home, no file or bookmark
of yours); `grid` waits while you open the app grid of your real session (that shot stays
out of git), and `hero` crops it to the grid and the dock for the banner, `hero.png`. The Shell theme
is not in them: it can only be seen in a running session.
