#!/usr/bin/env python3
# Builds the Gridline GNOME theme from the GNOME installed on this machine:
#
#   themes/Gridline-Dark, themes/Gridline-Light
#       gtk-3.0   Adwaita's GTK 3 stylesheet recoloured, plus the light-lines
#       gtk-4.0   GTK 4's own theme recoloured (plain GTK 4 apps, Chromium),
#                 plus libadwaita.css: libadwaita colour overrides; both
#                 with the light-lines
#       gnome-shell  GNOME Shell's stylesheet recoloured, for User Themes
#       cinnamon  Cinnamon's default theme recoloured (panel, menus, applets);
#                 read from /usr/share/cinnamon/theme, or fetched from the
#                 cinnamon-common package by tools/fetch_cinnamon.sh
#   icons/Gridline-Dark, icons/Gridline-Light
#       Papirus (tools/fetch_icons.sh) with folders in the Gridline colours
#   icons/Gridline-Neon-Mono, icons/Gridline-Neon-Hue  (dark only)
#       Papirus as neon outlines with a glow, all cyan or in each icon's hue
#       (tools/neon_icons.py)
#   icons/Gridline-Cursors-Dark, icons/Gridline-Cursors-Light
#       an Xcursor theme drawn here: dark fill, cyan light-line outline
#   wallpapers/gridline-dark.png, gridline-light.png
#   terminal/gridline-dark.dconf, gridline-light.dconf  (GNOME Terminal)
#
#   python3 tools/build.py           # everything
#   python3 tools/build.py cursors   # one part: gtk3 gtk4 shell cinnamon icons
#                                    # neon cursors wallpapers terminal
#
# Needs: gresource (libglib2.0-bin), xcursorgen (x11-apps), Pillow.
# SPDX-License-Identifier: Unlicense
"""Build the Gridline theme files."""

import colorsys
import itertools
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path
from string import Template

from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from palette import DARK, LIGHT, RAMP, TERMINAL

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
MODES = {"dark": DARK, "light": LIGHT}
GTK3_LIB = "/usr/lib/x86_64-linux-gnu/libgtk-3.so.0"
GTK4_LIB = "/usr/lib/x86_64-linux-gnu/libgtk-4.so.1"
SHELL_RES = "/usr/share/gnome-shell/gnome-shell-theme.gresource"
CINNAMON_THEME = Path("/usr/share/cinnamon/theme")


def theme_dir(mode):
    return ROOT / "themes" / f"Gridline-{mode.title()}"


# Colours ----------------------------------------------------------------


def hex_rgb(value):
    value = value.lstrip("#")
    if len(value) == 3:
        value = "".join(c * 2 for c in value)
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))


def rgb_hex(rgb):
    return "#{:02x}{:02x}{:02x}".format(*(max(0, min(255, round(c))) for c in rgb))


def ramp(mode, lightness):
    """The Gridline colour for a grey of this lightness."""
    points = RAMP[mode]
    for (l0, c0), (l1, c1) in itertools.pairwise(points):
        if l0 <= lightness <= l1:
            t = (lightness - l0) / (l1 - l0) if l1 > l0 else 0
            a, b = hex_rgb(c0), hex_rgb(c1)
            return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))
    return hex_rgb(points[-1][1])


def shade(rgb, lightness):
    """A palette colour moved to the lightness of the colour it replaces."""
    h, light, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    target = max(0.08, min(0.92, (light + lightness) / 2))
    return tuple(c * 255 for c in colorsys.hls_to_rgb(h, target, s))


def remap(mode, rgb):
    """Gridline colour for an Adwaita colour: greys along the ramp, blues
    to the accent, reds to orange, yellows to amber, greens to green."""
    p = MODES[mode]
    h, light, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    deg = h * 360
    if s < 0.18 or light > 0.97 or light < 0.03:
        return ramp(mode, light)
    if 15 <= deg < 65:
        return shade(hex_rgb(p["amber"]), light)
    if 65 <= deg < 170:
        return shade(hex_rgb(p["green"]), light)
    if deg < 15 or deg >= 330:
        return shade(hex_rgb(p["orange"]), light)
    # Blues, cyans and purples: the accent. Dark accents carry white text,
    # light ones are text and lines.
    if mode == "dark":
        return hex_rgb(p["accent_bg"] if light < 0.6 else p["cyan"])
    return hex_rgb(p["accent_bg"] if light < 0.75 else "#8FD9E6")


COLOUR = re.compile(
    r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b"
    r"|rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([0-9.]+)\s*)?\)"
)


def invert(rgb):
    """The same hue and saturation at the opposite lightness; white text
    lands on the ramp's darkest ink rather than on pure black."""
    h, light, s = colorsys.rgb_to_hls(*(c / 255 for c in rgb))
    return tuple(c * 255 for c in colorsys.hls_to_rgb(h, max(0.12, 1 - light), s))


def recolour(css, mode, flip=False):
    """Replace every colour literal of a stylesheet. flip turns a dark
    stylesheet into a light one first (Cinnamon's only theme is dark)."""

    def new_colour(rgb, alpha=None):
        # Translucent black is a shadow: it stays one in the light variant.
        shadow = alpha is not None and max(rgb) < 16
        return remap(mode, invert(rgb) if flip and not shadow else rgb)

    def sub(match):
        text = match.group(0)
        if text.startswith("#"):
            return rgb_hex(new_colour(hex_rgb(text)))
        rgb = tuple(int(match.group(i)) for i in (1, 2, 3))
        new = tuple(round(c) for c in new_colour(rgb, match.group(4)))
        if match.group(4) is not None:
            return f"rgba({new[0]}, {new[1]}, {new[2]}, {match.group(4)})"
        return rgb_hex(new)

    return COLOUR.sub(sub, css)


def tokens(mode):
    """Template values: the palette plus rgba variants, e.g. cyan_a35."""
    p = dict(MODES[mode])
    for name in ("cyan", "orange", "accent_bg", "green", "text", "deep"):
        r, g, b = hex_rgb(p[name])
        for alpha in range(5, 100, 5):
            p[f"{name}_a{alpha:02d}"] = f"rgba({r}, {g}, {b}, {alpha / 100:.2f})"
    return p


def fill(template_name, mode):
    text = (SRC / template_name).read_text()
    return Template(text).substitute(tokens(mode))


def extract(resource_file, path):
    return subprocess.run(
        ["gresource", "extract", resource_file, path],
        check=True,
        capture_output=True,
    ).stdout


# Themes -----------------------------------------------------------------


def build_index(mode):
    name = f"Gridline-{mode.title()}"
    out = theme_dir(mode)
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.theme").write_text(
        "[Desktop Entry]\n"
        "Type=X-GNOME-Metatheme\n"
        f"Name={name}\n"
        f"Comment=Gridline {mode}: light-lines on a "
        f"{'near-black' if mode == 'dark' else 'pale cyan'} ground\n"
        "Encoding=UTF-8\n\n"
        "[X-GNOME-Metatheme]\n"
        f"GtkTheme={name}\n"
        f"IconTheme={name}\n"
        f"CursorTheme=Gridline-Cursors-{mode.title()}\n"
        "ButtonLayout=:minimize,maximize,close\n"
    )


def build_gtk3(mode):
    """Adwaita's GTK 3 stylesheet of this GTK, recoloured, with its assets."""
    out = theme_dir(mode) / "gtk-3.0"
    if out.exists():
        shutil.rmtree(out)
    (out / "assets").mkdir(parents=True)
    base = "/org/gtk/libgtk/theme/Adwaita/"
    source = "gtk-contained-dark.css" if mode == "dark" else "gtk-contained.css"
    css = extract(GTK3_LIB, base + source).decode()
    listing = subprocess.run(
        ["gresource", "list", GTK3_LIB], check=True, capture_output=True, text=True
    ).stdout.split()
    for path in listing:
        if path.startswith(base + "assets/"):
            (out / "assets" / Path(path).name).write_bytes(extract(GTK3_LIB, path))
    css = recolour(css, mode) + "\n" + fill("gtk3.css", mode)
    (out / "gtk.css").write_text(css)
    if mode == "dark":
        (out / "gtk-dark.css").write_text(css)
    print(f"gtk-3.0 {mode}: {len(css.splitlines())} lines")


def build_gtk4(mode):
    """Two stylesheets. gtk.css: GTK 4's own theme of this GTK, recoloured,
    with its assets and the light-lines; GTK 4 loads it as the whole theme of
    every GTK 4 app that does not use libadwaita (Chromium in GTK mode,
    plain GTK 4 tools). libadwaita.css: only the colour overrides and the
    light-lines, which gridline-mode copies to ~/.config/gtk-4.0/gtk.css,
    the one place libadwaita apps read a theme from."""
    out = theme_dir(mode) / "gtk-4.0"
    if out.exists():
        shutil.rmtree(out)
    (out / "assets").mkdir(parents=True)
    base = "/org/gtk/libgtk/theme/Default/"
    source = "Default-dark.css" if mode == "dark" else "Default-light.css"
    css = extract(GTK4_LIB, base + source).decode()
    listing = subprocess.run(
        ["gresource", "list", GTK4_LIB], check=True, capture_output=True, text=True
    ).stdout.split()
    for path in listing:
        if path.startswith(base + "assets/"):
            (out / "assets" / Path(path).name).write_bytes(extract(GTK4_LIB, path))
    adwaita = fill("gtk4.css", mode)
    (out / "libadwaita.css").write_text(adwaita)
    css = recolour(css, mode) + "\n" + adwaita
    (out / "gtk.css").write_text(css)
    if mode == "dark":
        (out / "gtk-dark.css").write_text(css)
    print(f"gtk-4.0 {mode}: {len(css.splitlines())} lines, plus libadwaita.css")


def build_shell(mode):
    """GNOME Shell's own stylesheet of this machine, recoloured; the accent
    becomes the Gridline accent."""
    out = theme_dir(mode) / "gnome-shell"
    out.mkdir(parents=True, exist_ok=True)
    css = extract(SHELL_RES, f"/org/gnome/shell/theme/gnome-shell-{mode}.css").decode()
    p = MODES[mode]
    css = recolour(css, mode)
    css = css.replace("-st-accent-fg-color", p["on_accent"])
    css = css.replace("-st-accent-color", p["accent_bg"])
    css += "\n" + fill("shell.css", mode)
    (out / "gnome-shell.css").write_text(css)
    print(f"gnome-shell {mode}: {len(css.splitlines())} lines")


def cinnamon_source():
    """Cinnamon's default theme: the installed one, or one fetched from its
    package into build/ when Cinnamon is not installed here."""
    if (CINNAMON_THEME / "cinnamon.css").is_file():
        return CINNAMON_THEME
    fetched = ROOT / "build" / "cinnamon-theme"
    if not (fetched / "cinnamon.css").is_file():
        subprocess.run(
            [str(ROOT / "tools" / "fetch_cinnamon.sh"), str(fetched)], check=True
        )
    return fetched


NAMED = {"white": "#ffffff", "black": "#000000", "red": "#ff0000"}
DECLARATION = re.compile(r"([\w-]+\s*:\s*)([^;{}]+)(;)")


def named_to_hex(css):
    """Colour names in declarations as hex, so that recolour sees them."""

    def values(match):
        value = re.sub(
            r"\b(white|black|red)\b", lambda m: NAMED[m.group(1)], match.group(2)
        )
        return match.group(1) + value + match.group(3)

    return DECLARATION.sub(values, css)


def build_cinnamon(mode):
    """Cinnamon's own stylesheet and images recoloured, plus the light-lines.
    Cinnamon ships only a dark theme, so the light variant flips lightness
    before the Gridline ramp."""
    source = cinnamon_source()
    out = theme_dir(mode) / "cinnamon"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    flip = mode == "light"
    for item in sorted(source.iterdir()):
        if item.name == "cinnamon.css" or item.suffix not in (".svg", ".png"):
            continue
        if item.suffix == ".svg":
            svg = named_to_hex(item.read_text())
            (out / item.name).write_text(recolour(svg, mode, flip))
        else:
            shutil.copyfile(item, out / item.name)
    css = recolour(named_to_hex((source / "cinnamon.css").read_text()), mode, flip)
    css += "\n" + fill("cinnamon.css", mode)
    (out / "cinnamon.css").write_text(css)
    print(f"cinnamon {mode}: {len(css.splitlines())} lines, from {source}")


# Icons ------------------------------------------------------------------


def build_icons(mode):
    """An icon theme inheriting Papirus, whose folders take the Gridline
    colours (Papirus' cyan folders, recoloured)."""
    base = "Papirus-Dark" if mode == "dark" else "Papirus-Light"
    papirus = ROOT / "icons" / "Papirus"
    if not papirus.is_dir():
        print("icons: run tools/fetch_icons.sh first")
        return
    p = MODES[mode]
    out = ROOT / "icons" / f"Gridline-{mode.title()}"
    if out.exists():
        shutil.rmtree(out)
    # Papirus' cyan: body, top, symbol; replaced by the Gridline accents.
    swap = folder_colours(papirus, mode, p)
    directories = []
    for size_dir in sorted(papirus.iterdir()):
        places = size_dir / "places"
        if not places.is_dir() or places.is_symlink():
            continue
        target = out / size_dir.name / "places"
        count = 0
        for svg in places.glob("*-cyan*.svg"):
            if not re.match(r"^(folder|user)-cyan", svg.name):
                continue
            name = svg.name.replace("-cyan", "", 1)
            text = svg.read_text()
            for old, new in swap.items():
                text = re.sub(old, new, text, flags=re.IGNORECASE)
            target.mkdir(parents=True, exist_ok=True)
            (target / name).write_text(text)
            count += 1
        # Names that Papirus links to its blue folders (inode-directory, which
        # GTK 4 asks for first for any folder, folder-open...): point them at
        # the Gridline folder of the same kind.
        for svg in places.iterdir():
            real = svg.resolve().name
            if not svg.is_symlink() or "-blue" not in real:
                continue
            ours = real.replace("-blue", "", 1)
            alias = target / svg.name
            if (target / ours).exists() and not alias.exists() and ours != svg.name:
                alias.symlink_to(ours)
                count += 1
        if count:
            directories.append(size_dir.name)
    sections = []
    for d in directories:
        if d == "symbolic":
            continue
        size = int(d.split("x")[0].split("@")[0])
        scale = 2 if "@2x" in d else 1
        sections.append(
            f"[{d}/places]\nContext=Places\nSize={size}\nScale={scale}\nType=Fixed\n"
        )
    used = [d for d in directories if d != "symbolic"]
    (out / "index.theme").write_text(
        "[Icon Theme]\n"
        f"Name=Gridline-{mode.title()}\n"
        f"Comment=Papirus with folders in the Gridline {mode} colours\n"
        f"Inherits={base},Papirus,Adwaita,hicolor\n"
        "Example=folder\n"
        f"Directories={','.join(d + '/places' for d in used)}\n\n" + "\n".join(sections)
    )
    print(f"icons {mode}: folders in {len(used)} sizes")


def folder_colours(papirus, mode, p):
    """Map the colours of Papirus' cyan folder to the Gridline ones, darkest
    to lightest."""
    sample = next((papirus / "48x48" / "places").glob("folder-cyan.svg"))
    found = sorted(
        set(re.findall(r"#[0-9a-fA-F]{6}", sample.read_text())),
        key=lambda c: colorsys.rgb_to_hls(*(x / 255 for x in hex_rgb(c)))[1],
    )
    # Papirus draws a folder with a darker back and a lighter front.
    if mode == "dark":
        targets = [p["deep"], "#1BA9C2"]
    else:
        targets = ["#08687B", "#16A3BD"]
    swap = {}
    for i, colour in enumerate(found):
        _h, _light, s = colorsys.rgb_to_hls(*(x / 255 for x in hex_rgb(colour)))
        if s < 0.15:
            continue  # the white or grey symbol stays
        swap[re.escape(colour)] = targets[min(i, len(targets) - 1)]
    return swap


def build_neon(mode):
    """The two neon icon themes, on top of Gridline-Dark (built first by the
    icons part, whose folders they take)."""
    if mode != "dark":
        return
    if not (ROOT / "icons" / "Papirus").is_dir():
        print("neon: run tools/fetch_icons.sh first")
        return
    import neon_icons

    for variant in neon_icons.THEMES:
        neon_icons.build_theme(variant)


# Cursors ----------------------------------------------------------------

SIZES = (24, 32, 48, 64, 96)
SS = 4  # supersampling
CURSORS = {
    "arrow": ("default left_ptr arrow top_left_arrow", (4, 3)),
    "hand": (
        (
            "pointer hand2 hand1 hand pointing_hand "
            "e29285e634086352946a0e7090d73106 9d800788f1b08800ae810202380a0822"
        ),
        (13, 3),
    ),
    "text": ("text xterm ibeam", (16, 16)),
    "vertical-text": ("vertical-text", (16, 16)),
    "crosshair": ("crosshair cross tcross cross_reverse diamond_cross", (16, 16)),
    "move": (
        (
            "move fleur all-scroll size_all dnd-move 4498f0e0c1937ffe01fd06f973665830 "
            "9081237383d90e509aa00f00170e968f"
        ),
        (16, 16),
    ),
    "grab": (
        "grab openhand 5aca4d189052212118709018842178c0 9141b49c8149039304290b508d208c40",
        (16, 16),
    ),
    "grabbing": ("grabbing closedhand fcf21c00b30f7e3f83fe0dfd12e71cff", (16, 16)),
    "not-allowed": (
        (
            "not-allowed crossed_circle forbidden circle no-drop dnd-no-drop "
            "03b6e0fcb3499374a867c041f52298f0"
        ),
        (16, 16),
    ),
    "help": (
        (
            "help question_arrow whats_this left_ptr_help "
            "5c6cd98b3f3ebcb1f9c7f1c204630408 d9ce0ab605698f320427677b458ad60b"
        ),
        (4, 3),
    ),
    "wait": ("wait watch", (16, 16)),
    "progress": (
        (
            "progress left_ptr_watch half-busy 08e8e1c95fe2fc01f976f1e063a24ccd "
            "3ecb610c1bf2410f44200f48c40d3599"
        ),
        (4, 3),
    ),
    "ew": (
        (
            "ew-resize e-resize w-resize right_side left_side sb_h_double_arrow "
            "h_double_arrow size_hor 028006030e0e7ebffc7f7070c0600140 "
            "14fef782d02440884392942c11205230"
        ),
        (16, 16),
    ),
    "ns": (
        (
            "ns-resize n-resize s-resize top_side bottom_side sb_v_double_arrow "
            "v_double_arrow size_ver 00008160000006810000408080010102 "
            "2870a09082c103050810ffdffffe0204"
        ),
        (16, 16),
    ),
    "nesw": (
        (
            "nesw-resize ne-resize sw-resize top_right_corner bottom_left_corner "
            "size_bdiag fd_double_arrow fcf1c3c7cd4491d801f1e1c78f100000"
        ),
        (16, 16),
    ),
    "nwse": (
        (
            "nwse-resize nw-resize se-resize top_left_corner bottom_right_corner "
            "size_fdiag bd_double_arrow c7088f0f3e6c8088236ef8e1e3e70000"
        ),
        (16, 16),
    ),
    "col-resize": ("col-resize split_h", (16, 16)),
    "row-resize": ("row-resize split_v", (16, 16)),
    "copy": (
        "copy dnd-copy 1081e37283d90000800003c07f3ef6bf 6407b0e94181790501fd1e167b474872",
        (4, 3),
    ),
    "alias": (
        "alias link dnd-link 3085a0e285430894940527032f8b26df 640fb0e74195791501fd1ed57b41487f",
        (4, 3),
    ),
    "context-menu": ("context-menu", (4, 3)),
    "zoom-in": ("zoom-in", (13, 13)),
    "zoom-out": ("zoom-out", (13, 13)),
    "cell": ("cell plus", (16, 16)),
}
WAIT_FRAMES = 12

ARROW = [(4, 3), (4, 25), (9.5, 20), (13.5, 28.5), (17, 27), (13, 19), (21, 19)]


def arrow_head(cx, cy, angle, length=7, width=6):
    """A triangle pointing along angle (radians) with its tip at (cx, cy)."""
    ux, uy = math.cos(angle), math.sin(angle)
    bx, by = cx - ux * length, cy - uy * length
    px, py = -uy * width / 2, ux * width / 2
    return [(cx, cy), (bx + px, by + py), (bx - px, by - py)]


def double_arrow(draw, k, angle, bar=None):
    """A two-headed arrow through the centre at an angle (degrees)."""
    a = math.radians(angle)
    ux, uy = math.cos(a), math.sin(a)
    half = 12
    shaft = 7.5
    for sign in (1, -1):
        tip = (16 + sign * ux * half, 16 + sign * uy * half)
        draw.polygon(sc(arrow_head(*tip, a if sign > 0 else a + math.pi), k), fill=255)
    poly_line(
        draw,
        k,
        (16 - ux * shaft, 16 - uy * shaft),
        (16 + ux * shaft, 16 + uy * shaft),
        2.6,
    )
    if bar:
        # Two bars across the shaft: a splitter.
        px, py = -uy, ux
        for off in (-1.6, 1.6):
            cx, cy = 16 + ux * off, 16 + uy * off
            poly_line(
                draw, k, (cx - px * 8, cy - py * 8), (cx + px * 8, cy + py * 8), 1.6
            )


def sc(points, k):
    return [(x * k, y * k) for x, y in points]


def poly_line(draw, k, a, b, width):
    """A thick segment as a polygon (ImageDraw lines have square ends)."""
    (x0, y0), (x1, y1) = a, b
    length = math.hypot(x1 - x0, y1 - y0) or 1
    nx, ny = -(y1 - y0) / length * width / 2, (x1 - x0) / length * width / 2
    draw.polygon(
        sc(
            [
                (x0 + nx, y0 + ny),
                (x1 + nx, y1 + ny),
                (x1 - nx, y1 - ny),
                (x0 - nx, y0 - ny),
            ],
            k,
        ),
        fill=255,
    )


def ring(draw, k, cx, cy, r, width, start=0, end=360):
    box = [(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k]
    draw.arc(box, start, end, fill=255, width=max(1, round(width * k)))


def shape_mask(name, k, frame=0):
    """Filled shape (255) on a 32-unit grid scaled by k, and a list of
    "cut" strokes drawn afterwards in the outline colour (symbols)."""
    size = round(32 * k)
    mask = Image.new("L", (size, size), 0)
    marks = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(mask)
    m = ImageDraw.Draw(marks)
    if name in ("arrow", "help", "progress", "copy", "alias", "context-menu"):
        d.polygon(sc(ARROW, k), fill=255)
    if name == "hand":
        d.rounded_rectangle(sc([(11, 2), (15.5, 18)], k), radius=2.2 * k, fill=255)
        d.rounded_rectangle(sc([(15, 10), (19, 20)], k), radius=2 * k, fill=255)
        d.rounded_rectangle(sc([(18.5, 11.5), (22.5, 21)], k), radius=2 * k, fill=255)
        d.rounded_rectangle(sc([(22, 13.5), (26, 22)], k), radius=2 * k, fill=255)
        d.rounded_rectangle(sc([(9, 15), (26, 29.5)], k), radius=5 * k, fill=255)
        d.polygon(sc([(5, 17), (8, 15), (12, 20), (10, 23)], k), fill=255)
    elif name == "text":
        poly_line(d, k, (16, 6), (16, 26), 2.6)
        poly_line(d, k, (12, 6), (20, 6), 2.4)
        poly_line(d, k, (12, 26), (20, 26), 2.4)
    elif name == "vertical-text":
        poly_line(d, k, (6, 16), (26, 16), 2.6)
        poly_line(d, k, (6, 12), (6, 20), 2.4)
        poly_line(d, k, (26, 12), (26, 20), 2.4)
    elif name == "crosshair":
        for a, b in (
            ((16, 3), (16, 12)),
            ((16, 20), (16, 29)),
            ((3, 16), (12, 16)),
            ((20, 16), (29, 16)),
        ):
            poly_line(d, k, a, b, 2.4)
        d.ellipse(sc([(14.6, 14.6), (17.4, 17.4)], k), fill=255)
    elif name == "move":
        double_arrow(d, k, 0)
        double_arrow(d, k, 90)
    elif name == "grab":
        for x0, top in ((9.5, 7), (13.5, 5), (17.5, 5.5), (21.5, 8)):
            d.rounded_rectangle(
                sc([(x0, top), (x0 + 3.6, 20)], k), radius=1.8 * k, fill=255
            )
        d.rounded_rectangle(sc([(9, 15), (25.5, 28)], k), radius=5 * k, fill=255)
        d.polygon(sc([(4.5, 15.5), (7.5, 13.5), (12, 19), (10, 22)], k), fill=255)
    elif name == "grabbing":
        d.rounded_rectangle(sc([(8.5, 10), (25, 26)], k), radius=5 * k, fill=255)
        for x0 in (9.5, 13.5, 17.5, 21.5):
            m.line(
                sc([(x0 + 1.8, 10.5), (x0 + 1.8, 14.5)], k),
                fill=255,
                width=max(1, round(1.1 * k)),
            )
    elif name == "not-allowed":
        ring(d, k, 16, 16, 11, 3.4)
        poly_line(d, k, (8.5, 8.5), (23.5, 23.5), 3.4)
    elif name == "wait":
        # Arc segments turning, as on the deck's disc.
        turn = frame * 360 / WAIT_FRAMES
        for start, span, r, w in (
            (0, 110, 11, 3.2),
            (150, 80, 11, 3.2),
            (260, 60, 11, 3.2),
            (60, 150, 6.5, 2.4),
            (250, 70, 6.5, 2.4),
        ):
            ring(d, k, 16, 16, r, w, start + turn, start + turn + span)
    elif name == "progress":
        turn = frame * 360 / WAIT_FRAMES
        for start, span in ((0, 120), (170, 100)):
            ring(d, k, 23, 23, 6, 2.4, start + turn, start + turn + span)
    elif name == "ew":
        double_arrow(d, k, 0)
    elif name == "ns":
        double_arrow(d, k, 90)
    elif name == "nesw":
        double_arrow(d, k, -45)
    elif name == "nwse":
        double_arrow(d, k, 45)
    elif name == "col-resize":
        double_arrow(d, k, 0, bar=True)
    elif name == "row-resize":
        double_arrow(d, k, 90, bar=True)
    elif name in ("zoom-in", "zoom-out"):
        ring(d, k, 13, 13, 8.5, 3)
        poly_line(d, k, (19, 19), (28, 28), 4)
        m.line(sc([(9, 13), (17, 13)], k), fill=255, width=max(1, round(2 * k)))
        if name == "zoom-in":
            m.line(sc([(13, 9), (13, 17)], k), fill=255, width=max(1, round(2 * k)))
    elif name == "cell":
        d.rectangle(sc([(13, 5), (19, 27)], k), fill=255)
        d.rectangle(sc([(5, 13), (27, 19)], k), fill=255)
    if name == "help":
        d.ellipse(sc([(17, 17), (30, 30)], k), fill=255)
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", round(11 * k))
        m.text((23.5 * k, 24 * k), "?", font=font, fill=255, anchor="mm")
    if name in ("copy", "alias", "context-menu"):
        d.rounded_rectangle(sc([(17, 18), (30, 30)], k), radius=2 * k, fill=255)
        w = max(1, round(1.6 * k))
        if name == "copy":
            m.line(sc([(23.5, 20.5), (23.5, 27.5)], k), fill=255, width=w)
            m.line(sc([(20, 24), (27, 24)], k), fill=255, width=w)
        elif name == "alias":
            m.line(sc([(20.5, 27), (26.5, 21)], k), fill=255, width=w)
            m.line(sc([(22, 21), (26.5, 21), (26.5, 25.5)], k), fill=255, width=w)
        else:
            for y in (21.5, 24, 26.5):
                m.line(sc([(20, y), (27, y)], k), fill=255, width=w)
    return mask, marks


def render_cursor(name, size, mode, frame=0):
    """One cursor image: glow, light-line outline, fill, symbols."""
    k = size * SS / 32
    big = round(32 * k)
    mask, marks = shape_mask(name, k, frame)
    if mask.size != (big, big):
        mask, marks = mask.resize((big, big)), marks.resize((big, big))
    line_w = max(3, round(1.5 * k))
    grown = mask.filter(ImageFilter.MaxFilter(2 * (line_w // 2) + 1))
    outline = Image.composite(
        grown, Image.new("L", grown.size, 0), Image.eval(mask, lambda v: 255 - v)
    )
    glow = grown.filter(ImageFilter.MaxFilter(2 * line_w + 1)).filter(
        ImageFilter.GaussianBlur(line_w * 1.4)
    )
    if mode == "dark":
        fill_c, line_c, glow_c, glow_a = (
            (6, 18, 26),
            (111, 243, 255),
            (111, 243, 255),
            0.55,
        )
    else:
        fill_c, line_c, glow_c, glow_a = (
            (255, 255, 255),
            (10, 126, 149),
            (4, 22, 29),
            0.35,
        )
    accent = (255, 122, 26) if mode == "dark" else (217, 96, 10)
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    img.paste(
        Image.new("RGBA", (big, big), glow_c + (255,)),
        (0, 0),
        glow.point(lambda v: int(v * glow_a)),
    )
    img.paste(Image.new("RGBA", (big, big), fill_c + (255,)), (0, 0), mask)
    img.paste(Image.new("RGBA", (big, big), line_c + (255,)), (0, 0), outline)
    # Symbols in the outline colour; the wait rings get an orange segment,
    # as the deck's title rule starts in orange.
    img.paste(Image.new("RGBA", (big, big), line_c + (255,)), (0, 0), marks)
    if name == "wait":
        seg = Image.new("L", (big, big), 0)
        turn = frame * 360 / WAIT_FRAMES
        ring(ImageDraw.Draw(seg), k, 16, 16, 11, 3.2, turn, turn + 30)
        img.paste(Image.new("RGBA", (big, big), accent + (255,)), (0, 0), seg)
    return img.resize((size, size), Image.LANCZOS)


def build_cursors(mode):
    name = f"Gridline-Cursors-{mode.title()}"
    out = ROOT / "icons" / name
    if out.exists():
        shutil.rmtree(out)
    (out / "cursors").mkdir(parents=True)
    work = ROOT / "build" / "cursors" / mode
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    for shape, (names, (hx, hy)) in CURSORS.items():
        frames = WAIT_FRAMES if shape in ("wait", "progress") else 1
        lines = []
        for size in SIZES:
            for f in range(frames):
                png = work / f"{shape}-{size}-{f:02d}.png"
                render_cursor(shape, size, mode, f).save(png)
                hot = (round(hx * size / 32), round(hy * size / 32))
                delay = " 60" if frames > 1 else ""
                lines.append(f"{size} {hot[0]} {hot[1]} {png.name}{delay}")
        config = work / f"{shape}.cfg"
        config.write_text("\n".join(lines) + "\n")
        first, *aliases = names.split()
        subprocess.run(
            ["xcursorgen", "-p", str(work), str(config), str(out / "cursors" / first)],
            check=True,
        )
        for alias in aliases:
            (out / "cursors" / alias).symlink_to(first)
    shutil.rmtree(work)
    (out / "index.theme").write_text(
        "[Icon Theme]\n"
        f"Name={name}\n"
        f"Comment=Gridline {mode} cursor: light-line outline\n"
        "Inherits=Adwaita\n"
    )
    (out / "cursor.theme").write_text(f"[Icon Theme]\nInherits={name}\n")
    # A preview sheet for the README.
    sheet = Image.new(
        "RGBA", (len(CURSORS) * 56 + 16, 72), hex_rgb(MODES[mode]["ground"]) + (255,)
    )
    for i, shape in enumerate(CURSORS):
        sheet.alpha_composite(render_cursor(shape, 48, mode, 2), (8 + i * 56, 12))
    (ROOT / "previews").mkdir(exist_ok=True)
    sheet.save(ROOT / "previews" / f"cursors-{mode}.png")
    print(
        f"cursors {mode}: {len(CURSORS)} shapes, {len(list((out / 'cursors').iterdir()))} names"
    )


# Wallpapers -------------------------------------------------------------


def build_wallpaper(mode, width=3840, height=2160):
    """The deck's title ground: dark sky, glowing horizon, perspective grid."""
    p = MODES[mode]
    ground = hex_rgb(p["ground"])
    line = hex_rgb(p["cyan"]) if mode == "dark" else hex_rgb(p["deep"])
    horizon = int(height * 0.6)
    img = Image.new("RGB", (width, height), ground)
    sky = ImageDraw.Draw(img)
    top = (1, 3, 7) if mode == "dark" else (246, 251, 253)
    low = (14, 44, 54) if mode == "dark" else (214, 238, 245)
    for y in range(horizon):
        t = (y / horizon) ** 2.2
        sky.line(
            [(0, y), (width, y)],
            fill=tuple(round(top[i] + (low[i] - top[i]) * t) for i in range(3)),
        )
    floor_top = (8, 26, 34) if mode == "dark" else (226, 243, 248)
    for y in range(horizon, height):
        t = (y - horizon) / (height - horizon)
        sky.line(
            [(0, y), (width, y)],
            fill=tuple(
                round(floor_top[i] + (ground[i] - floor_top[i]) * t**0.6)
                for i in range(3)
            ),
        )
    lines = Image.new("L", (width, height), 0)
    d = ImageDraw.Draw(lines)
    vx = width / 2
    for i in range(-130, 131):
        d.line([(vx, horizon), (vx + i * width / 22, height * 1.6)], fill=150, width=2)
    y, step = horizon, 6.0
    while y < height:
        d.line([(0, y), (width, y)], fill=150, width=2)
        step *= 1.22
        y += step
    # Lines fade into the distance.
    fade = Image.new("L", (width, height), 0)
    fd = ImageDraw.Draw(fade)
    for y in range(horizon, height):
        fd.line(
            [(0, y), (width, y)],
            fill=round(40 + 215 * ((y - horizon) / (height - horizon)) ** 0.5),
        )
    lines = Image.composite(lines, Image.new("L", lines.size, 0), fade)
    glow = lines.filter(ImageFilter.GaussianBlur(6))
    colour = Image.new("RGB", (width, height), line)
    strength = 0.55 if mode == "dark" else 0.35
    img.paste(colour, (0, 0), glow.point(lambda v: int(v * strength)))
    img.paste(
        colour,
        (0, 0),
        lines.point(lambda v: int(v * (0.85 if mode == "dark" else 0.6))),
    )
    # The horizon light-line, with its orange start at the left.
    band = Image.new("L", (width, height), 0)
    ImageDraw.Draw(band).rectangle([0, horizon - 2, width, horizon + 2], fill=255)
    img.paste(
        colour,
        (0, 0),
        band.filter(ImageFilter.GaussianBlur(14)).point(lambda v: int(v * 0.8)),
    )
    img.paste(
        Image.new(
            "RGB", (width, height), hex_rgb(p["title"]) if mode == "dark" else line
        ),
        (0, 0),
        band.filter(ImageFilter.GaussianBlur(1)),
    )
    orange = Image.new("L", (width, height), 0)
    ImageDraw.Draw(orange).rectangle(
        [0, horizon - 2, int(width * 0.06), horizon + 2], fill=255
    )
    img.paste(Image.new("RGB", (width, height), hex_rgb(p["orange"])), (0, 0), orange)
    img.paste(
        Image.new("RGB", (width, height), hex_rgb(p["orange"])),
        (0, 0),
        orange.filter(ImageFilter.GaussianBlur(12)).point(lambda v: int(v * 0.7)),
    )
    out = ROOT / "wallpapers"
    out.mkdir(exist_ok=True)
    img.save(out / f"gridline-{mode}.png", optimize=True)
    img.resize((960, 540), Image.LANCZOS).save(
        ROOT / "previews" / f"wallpaper-{mode}.png"
    )
    print(f"wallpaper {mode}")


# GNOME Terminal ---------------------------------------------------------

TERMINAL_UUID = {
    "dark": "6d0a1c3e-9b1f-4c52-8f1e-677269640001",
    "light": "6d0a1c3e-9b1f-4c52-8f1e-677269640002",
}


def build_terminal(mode):
    """A GNOME Terminal profile, as `dconf load` input."""
    t = TERMINAL[mode]
    palette = ", ".join(f"'{c}'" for c in t["palette"])
    text = (
        f"[/]\n"
        f"visible-name='Gridline {mode.title()}'\n"
        "use-theme-colors=false\n"
        f"background-color='{t['background']}'\n"
        f"foreground-color='{t['foreground']}'\n"
        "bold-color-same-as-fg=false\n"
        f"bold-color='{t['bold']}'\n"
        "cursor-colors-set=true\n"
        f"cursor-background-color='{t['cursor']}'\n"
        f"cursor-foreground-color='{t['background']}'\n"
        "highlight-colors-set=true\n"
        f"highlight-background-color='{t['highlight_bg']}'\n"
        f"highlight-foreground-color='{t['highlight_fg']}'\n"
        f"palette=[{palette}]\n"
        "bold-is-bright=true\n"
        "cursor-shape='ibeam'\n"
        "cursor-blink-mode='on'\n"
        "use-transparent-background=false\n"
        "audible-bell=false\n"
    )
    out = ROOT / "terminal"
    out.mkdir(exist_ok=True)
    (out / f"gridline-{mode}.dconf").write_text(text)
    (out / f"gridline-{mode}.uuid").write_text(TERMINAL_UUID[mode] + "\n")
    print(f"terminal {mode}: {TERMINAL_UUID[mode]}")


PARTS = {
    "gtk3": build_gtk3,
    "gtk4": build_gtk4,
    "shell": build_shell,
    "cinnamon": build_cinnamon,
    "icons": build_icons,
    "neon": build_neon,
    "cursors": build_cursors,
    "wallpapers": build_wallpaper,
    "terminal": build_terminal,
}


def main():
    wanted = sys.argv[1:] or list(PARTS)
    (ROOT / "previews").mkdir(exist_ok=True)
    for mode in MODES:
        build_index(mode)
        for part in wanted:
            PARTS[part](mode)
    shutil.rmtree(ROOT / "build", ignore_errors=True)


if __name__ == "__main__":
    main()
