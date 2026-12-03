#!/usr/bin/env python3
# Turns Papirus icons into Tron-style neon outlines: every coloured shape
# becomes a bright line over a faint tint, and the icon gets a two-layer glow
# (an SVG filter, drawn by librsvg like the rest of the icon). Papirus'
# shading layers (black or white at low opacity) are dropped. App icons that
# applications install outside Papirus (hicolor: SVG converted the same way,
# PNG through a raster neon filter) join the themes as scalable icons; their
# originals are stored in src/app-icons (collect) so every build has them. Monochrome
# glyphs (Papirus' ColorScheme-* classes, used at 16-24 px) take the Gridline
# palette and the same glow.
#
#   python3 tools/neon_icons.py collect             # store new app icons
#   python3 tools/neon_icons.py build               # both icon themes
#   python3 tools/neon_icons.py build hue           # icons/Gridline-Neon-Hue
#   python3 tools/neon_icons.py preview             # previews/icons-neon.png
#   python3 tools/neon_icons.py preview -o x.png    # elsewhere
#   python3 tools/neon_icons.py convert in.svg 48 [mono|hue] > out.svg
#
# Two colour modes: "mono" draws everything in Gridline cyan; "hue" keeps each
# icon's own hue, pushed to a neon (greys stay cyan).
#
# Needs: python3-gi with Rsvg 2.0, python3-cairo, Pillow (preview only).
# SPDX-License-Identifier: Unlicense
"""Neon outline and glow for Papirus icons, and a comparison preview."""

import argparse
import colorsys
import io
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from palette import DARK

ROOT = Path(__file__).resolve().parent.parent
PAPIRUS = ROOT / "icons" / "Papirus"
GRIDLINE = ROOT / "icons" / "Gridline-Dark"
SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"
ET.register_namespace("", SVG_NS)
ET.register_namespace("xlink", XLINK_NS)
SHAPES = {"path", "rect", "circle", "ellipse", "polygon", "polyline"}
FILTER_ID = "gridline-glow"

# Papirus' ColorScheme classes for monochrome glyphs, in Gridline colours.
SCHEME = {
    "Text": DARK["cyan"],
    "Highlight": DARK["cyan"],
    "NeutralText": DARK["orange"],
    "PositiveText": DARK["green"],
    "NegativeText": DARK["orange"],
}


def hex_rgb(value):
    value = value.lstrip("#")
    if len(value) == 3:
        value = "".join(c * 2 for c in value)
    return tuple(int(value[i : i + 2], 16) / 255 for i in (0, 2, 4))


def rgb_hex(rgb):
    return "#" + "".join(f"{max(0, min(255, round(c * 255))):02x}" for c in rgb)


def local(tag):
    return tag.rsplit("}", 1)[-1]


def styles(el):
    """Presentation attributes, overridden by the inline style."""
    found = dict(el.attrib)
    for item in el.get("style", "").split(";"):
        if ":" in item:
            key, value = item.split(":", 1)
            found[key.strip()] = value.strip()
    return found


def gradient_colours(root):
    """A representative colour (the middle stop) for each gradient id."""
    found = {}
    grads = [g for g in root.iter() if local(g.tag) in ("linearGradient", "radialGradient")]
    for g in grads:
        stops = [styles(s).get("stop-color", "") for s in g if local(s.tag) == "stop"]
        stops = [s for s in stops if s.startswith("#")]
        if stops:
            found[g.get("id")] = stops[len(stops) // 2]
    # Gradients that only point at another one.
    for g in grads:
        ref = g.get(f"{{{XLINK_NS}}}href", g.get("href", "")).lstrip("#")
        if g.get("id") not in found and ref in found:
            found[g.get("id")] = found[ref]
    return found


def neon_colour(rgb, mode):
    if mode == "mono":
        return hex_rgb(DARK["cyan"])
    hue, _light, sat = colorsys.rgb_to_hls(*rgb)
    if sat < 0.18:
        return hex_rgb(DARK["cyan"])
    return colorsys.hls_to_rgb(hue, 0.62, 1.0)


def glow_filter(size, glow, units=1.0):
    """A tight glow that hugs the line and a wide, fainter halo. ``units``
    is the SVG's user units per pixel at ``size``."""
    near = max(0.45, size / 64) * glow * units
    far = max(1.0, size / 22) * glow * units
    return ET.fromstring(
        f'<filter xmlns="{SVG_NS}" id="{FILTER_ID}" x="-25%" y="-25%" width="150%" '
        f'height="150%" color-interpolation-filters="sRGB">'
        f'<feGaussianBlur in="SourceGraphic" stdDeviation="{near:.2f}" result="near"/>'
        f'<feGaussianBlur in="SourceGraphic" stdDeviation="{far:.2f}" result="far"/>'
        f'<feComponentTransfer in="far" result="halo">'
        f'<feFuncA type="linear" slope="0.8"/></feComponentTransfer>'
        f'<feMerge><feMergeNode in="halo"/><feMergeNode in="near"/>'
        f'<feMergeNode in="SourceGraphic"/></feMerge></filter>'
    )


def _length(value):
    match = re.match(r"\s*([0-9.]+)", value or "")
    return float(match.group(1)) if match else None


def user_units(root, size):
    """User units per pixel when the SVG is drawn at ``size`` pixels: 1 for
    Papirus, where the canvas is the icon size; more for app icons drawn on
    a 128 or 512 canvas."""
    box = (root.get("viewBox") or "").replace(",", " ").split()
    width = float(box[2]) if len(box) == 4 else _length(root.get("width"))
    return (width or size) / size


def css_fills(root):
    """Fill and stroke of simple CSS class rules (.cls-1{fill:#abc}), as
    some app icons set their colours that way."""
    found = {}
    for style in root.iter(f"{{{SVG_NS}}}style"):
        for names, body in re.findall(r"([^{}]+)\{([^}]*)\}", style.text or ""):
            props = dict(
                (k.strip(), v.strip())
                for k, v in (i.split(":", 1) for i in body.split(";") if ":" in i)
            )
            for name in re.findall(r"\.([\w-]+)", names):
                found.setdefault(name, {}).update(props)
    return found


def neonify(text, size, mode="mono", fill_scale=0.16, core_white=None, glow=1.0):
    """Return the neon version of one SVG icon drawn at ``size`` pixels.

    :param text: the SVG source
    :param size: the nominal icon size (its directory), which sets the line
        width and the glow radius
    :param mode: "mono" (all cyan) or "hue" (the icon's own hues as neons)
    :param fill_scale: how much of the original lightness shows as a tint
        inside the outlines
    :param core_white: how far the line is lightened toward white, so that
        it reads as the hot core of the glow
    :param glow: a factor on both glow radii
    """
    if core_white is None:
        core_white = 0.45 if mode == "mono" else 0.3
    root = ET.fromstring(text)
    grads = gradient_colours(root)
    classes = css_fills(root)
    units = user_units(root, size)
    width = (0.9 if size <= 24 else size / 44) * units

    # Monochrome glyphs: recolour the scheme classes, keep the shapes solid.
    for style in root.iter(f"{{{SVG_NS}}}style"):
        if style.text and "ColorScheme" in style.text:
            style.text = " ".join(
                f".ColorScheme-{name} {{ color:{colour}; }}" for name, colour in SCHEME.items()
            )

    def colour_of(value):
        match = re.match(r"url\(#([^)]+)\)", value or "")
        if match:
            return grads.get(match.group(1), "#888888")
        return value

    def walk(parent, opacity):
        for child in list(parent):
            name = local(child.tag)
            found = {}
            for cls in (child.get("class") or "").split():
                found.update(classes.get(cls, {}))
            found.update(styles(child))
            op = opacity * float(_length(found.get("opacity")) or (0 if found.get("opacity") else 1))
            if name in ("g", "a", "svg", "switch"):
                walk(child, op)
                continue
            if name not in SHAPES:
                continue
            fill = colour_of(found.get("fill", "#000000"))
            stroke = colour_of(found.get("stroke", "none"))
            if fill == "currentColor":
                continue  # a glyph; coloured by its scheme class
            if not fill.startswith("#"):
                if not stroke.startswith("#"):
                    if stroke == "none":
                        parent.remove(child)
                    continue
                # Line art: a neon stroke of the same width, no fill.
                neon = neon_colour(hex_rgb(stroke), mode)
                core = tuple(c + (1 - c) * core_white for c in neon)
                sop = float(found.get("stroke-opacity", 1)) * op
                for key in ("style", "stroke", "opacity", "stroke-opacity"):
                    child.attrib.pop(key, None)
                keep = {k: v for k, v in found.items() if k.startswith("stroke-")}
                keep.update({"fill": "none", "stroke": rgb_hex(core),
                             "stroke-opacity": f"{min(1, sop + 0.3):.2f}"})
                child.set("style", ";".join(f"{k}:{v}" for k, v in keep.items()))
                continue
            fop = float(found.get("fill-opacity", 1))
            rgb = hex_rgb(fill)
            _hue, light, sat = colorsys.rgb_to_hls(*rgb)
            if op * fop < 0.5 and sat < 0.15:
                parent.remove(child)  # a shadow or highlight layer
                continue
            neon = neon_colour(rgb, mode)
            core = tuple(c + (1 - c) * core_white for c in neon)
            tint = (0.06 + fill_scale * light) * op * fop
            for key in ("style", "fill", "opacity", "fill-opacity", "stroke",
                        "stroke-width", "class"):
                child.attrib.pop(key, None)
            child.set(
                "style",
                f"fill:{rgb_hex(neon)};fill-opacity:{tint:.3f};stroke:{rgb_hex(core)};"
                f"stroke-width:{width:.2f};stroke-linejoin:round;"
                f"stroke-opacity:{min(1, op * fop + 0.3):.2f}",
            )

    walk(root, 1.0)
    group = ET.Element(f"{{{SVG_NS}}}g", {"filter": f"url(#{FILTER_ID})"})
    for child in list(root):
        if local(child.tag) not in ("defs", "style", "metadata", "title", "desc"):
            root.remove(child)
            group.append(child)
    defs = root.find(f"{{{SVG_NS}}}defs")
    if defs is None:
        defs = ET.Element(f"{{{SVG_NS}}}defs")
        root.insert(0, defs)
    defs.append(glow_filter(size, glow, units))
    root.append(group)
    return ET.tostring(root, encoding="unicode")


def neon_png(path, mode, size=64):
    """A neon SVG around a raster-only app icon: its silhouette as a bright
    line, its inner edges as fainter lines, its body as a dim tint of the
    icon's main colour, and the same glow as the vector icons."""
    import base64

    from PIL import Image

    img = Image.open(path).convert("RGBA")
    px = img.width
    # The icon's main colour: the mean hue of its saturated, opaque pixels.
    small = img.resize((32, 32))
    hues = []
    for r, g, b, a in small.getdata():
        h, light, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
        if a > 128 and s > 0.35 and 0.15 < light < 0.85:
            hues.append(h)
    if mode == "hue" and len(hues) > 20:
        x = sum(math.cos(2 * math.pi * h) for h in hues)
        y = sum(math.sin(2 * math.pi * h) for h in hues)
        neon = colorsys.hls_to_rgb((math.atan2(y, x) / (2 * math.pi)) % 1, 0.62, 1.0)
    else:
        neon = hex_rgb(DARK["cyan"])
    core = tuple(c + (1 - c) * 0.4 for c in neon)
    data = base64.b64encode(path.read_bytes()).decode()
    k = px / size  # image pixels per screen pixel
    nr, ng, nb = neon
    cr, cg, cb = core
    return (
        f'<svg xmlns="{SVG_NS}" xmlns:xlink="{XLINK_NS}" width="{px}" height="{px}" '
        f'viewBox="0 0 {px} {px}"><defs>'
        f'<filter id="{FILTER_ID}" x="-25%" y="-25%" width="150%" height="150%" '
        f'color-interpolation-filters="sRGB">'
        # Body: luminance, as a dim tint of the neon colour.
        f'<feColorMatrix in="SourceGraphic" type="matrix" result="tint" values="'
        f"0 0 0 0 {nr:.3f}  0 0 0 0 {ng:.3f}  0 0 0 0 {nb:.3f}  "
        f'0.05 0.10 0.02 0.10 0"/>'
        # Silhouette: the alpha minus its erosion.
        f'<feMorphology in="SourceAlpha" operator="erode" radius="{1.1 * k:.2f}" result="er"/>'
        f'<feComposite in="SourceAlpha" in2="er" operator="out" result="rim"/>'
        # Inner edges: a Laplacian of the luminance, both signs.
        f'<feColorMatrix in="SourceGraphic" type="matrix" result="lum" values="'
        f'0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0.30 0.59 0.11 0 0"/>'
        f'<feConvolveMatrix in="lum" order="3" kernelMatrix="-1 -1 -1 -1 8 -1 -1 -1 -1" '
        f'preserveAlpha="false" result="e1"/>'
        f'<feConvolveMatrix in="lum" order="3" kernelMatrix="1 1 1 1 -8 1 1 1 1" '
        f'preserveAlpha="false" result="e2"/>'
        f'<feComposite in="e1" in2="e2" operator="arithmetic" k2="1.6" k3="1.6" result="edge"/>'
        f'<feComposite in="edge" in2="SourceAlpha" operator="in" result="inner"/>'
        f'<feComponentTransfer in="inner" result="innerf"><feFuncA type="linear" slope="0.7"/>'
        f'</feComponentTransfer>'
        f'<feMerge result="lines"><feMergeNode in="rim"/><feMergeNode in="innerf"/></feMerge>'
        f'<feFlood flood-color="{rgb_hex(core)}"/>'
        f'<feComposite in2="lines" operator="in" result="line"/>'
        f'<feGaussianBlur in="line" stdDeviation="{max(0.45, size / 64) * k:.2f}" result="near"/>'
        f'<feGaussianBlur in="line" stdDeviation="{max(1.0, size / 22) * k:.2f}" result="far"/>'
        f'<feFlood flood-color="{rgb_hex(neon)}"/>'
        f'<feComposite in2="far" operator="in" result="halo"/>'
        f'<feMerge><feMergeNode in="halo"/><feMergeNode in="tint"/><feMergeNode in="near"/>'
        f'<feMergeNode in="line"/></feMerge></filter></defs>'
        f'<image width="{px}" height="{px}" filter="url(#{FILTER_ID})" '
        f'xlink:href="data:image/png;base64,{data}"/></svg>'
    )


# Icon themes ------------------------------------------------------------

THEMES = {"mono": "Gridline-Neon-Mono", "hue": "Gridline-Neon-Hue"}
# The contexts that get the neon treatment. Actions and the symbolic icons
# stay as they are: GTK recolours those to the text colour, and a glow on a
# 16 px toolbar glyph only blurs it.
CATEGORIES = ("apps", "categories", "devices", "mimetypes", "panel", "places", "status")


def _size(directory):
    return int(directory.split("x")[0])


def _convert(job):
    src, dst, size, mode = job
    try:
        if src.suffix == ".png":
            dst.write_text(neon_png(src, mode, size))
        else:
            dst.write_text(neonify(src.read_text(errors="replace"), size, mode))
        return None
    except Exception as err:  # noqa: BLE001 - one odd icon must not stop the build
        dst.unlink(missing_ok=True)
        return f"{src}: {type(err).__name__}: {err}"


# App icons that applications install themselves, outside Papirus: user and
# Flatpak copies first, so they win over the system ones of the same name.
HICOLOR = [
    Path.home() / ".local/share/icons/hicolor",
    Path.home() / ".local/share/flatpak/exports/share/icons/hicolor",
    Path("/var/lib/flatpak/exports/share/icons/hicolor"),
    Path("/usr/local/share/icons/hicolor"),
    Path("/usr/share/icons/hicolor"),
]


def _hicolor_rank(path):
    """Prefer a scalable SVG, then the largest fixed-size SVG, then the PNG
    nearest to 128 px."""
    folder = path.parent.parent.name
    if not re.match(r"^(scalable|\d+x\d+)", folder):
        return (0, 0)
    px = 4096 if folder == "scalable" else int(folder.split("x")[0].split("@")[0] or 0)
    if path.suffix == ".svg":
        return (2, px)
    return (1, -abs(px - 128))


# Originals of the app icons outside Papirus, kept with the source so that the
# neon themes have them on any machine (tools/neon_icons.py collect).
APP_ICONS = ROOT / "src" / "app-icons"


def system_apps():
    """{name: path} of the app icons installed on this machine outside
    Papirus, one per name: the names Papirus draws itself are left to it."""
    papirus = {p.stem for p in PAPIRUS.glob("*/apps/*.svg")}
    found = {}
    for root in HICOLOR:
        if not root.is_dir():
            continue
        best = {}
        for path in root.glob("*/apps/*"):
            name = path.stem
            if path.suffix not in (".svg", ".png") or name.endswith("-symbolic"):
                continue
            if name in papirus or name in found or "symbolic" in path.parent.parent.name:
                continue
            if not path.is_file():
                continue
            if name not in best or _hicolor_rank(path) > _hicolor_rank(best[name]):
                best[name] = path
        found.update(best)
    # The old flat fallback folder, which GTK still searches by name.
    for path in sorted(Path("/usr/share/pixmaps").glob("*")):
        name = path.stem
        if path.suffix in (".svg", ".png") and path.is_file() and name not in papirus:
            found.setdefault(name, path)
    return found


def hicolor_apps():
    """{name: path} of the app icons to convert: the stored originals in
    src/app-icons, then any app installed here since the last collect."""
    found = {p.stem: p for p in sorted(APP_ICONS.glob("*")) if p.suffix in (".svg", ".png")}
    for name, path in system_apps().items():
        found.setdefault(name, path)
    return found


def collect():
    """Copy the originals of this machine's app icons outside Papirus into
    src/app-icons (new ones only; a stored icon is kept), and record where
    each came from in SOURCES.tsv."""
    import shutil

    APP_ICONS.mkdir(parents=True, exist_ok=True)
    sources = APP_ICONS / "SOURCES.tsv"
    known = {}
    if sources.exists():
        for line in sources.read_text().splitlines()[1:]:
            name, _sep, origin = line.partition("\t")
            known[name] = origin
    added = 0
    for name, path in sorted(system_apps().items()):
        stored = [p for p in APP_ICONS.glob(f"{name}.*") if p.suffix in (".svg", ".png")]
        if stored:
            continue
        shutil.copyfile(path, APP_ICONS / f"{name}{path.suffix}")
        known[name] = str(path).replace(str(Path.home()), "~")
        added += 1
    sources.write_text(
        "name\toriginal\n" + "".join(f"{n}\t{o}\n" for n, o in sorted(known.items()))
    )
    print(f"collect: {added} new app icons, {len(known)} stored in {APP_ICONS}")


def build_theme(mode, jobs=None):
    """Build icons/Gridline-Neon-<Mode>: every Papirus icon of CATEGORIES in
    neon, Gridline-Dark's folders included; everything else is inherited."""
    import configparser
    import os
    import shutil
    from multiprocessing import Pool

    name = THEMES[mode]
    out = ROOT / "icons" / name
    if out.exists():
        shutil.rmtree(out)
    work, links, dirs = [], [], []
    for size_dir in sorted(PAPIRUS.iterdir()):
        if not size_dir.is_dir() or size_dir.is_symlink() or "x" not in size_dir.name:
            continue
        for cat in CATEGORIES:
            src_dir = size_dir / cat
            if not src_dir.exists():
                continue
            rel = f"{size_dir.name}/{cat}"
            dst_dir = out / rel
            dirs.append(rel)
            if src_dir.is_symlink():  # e.g. 64x64/categories -> apps
                links.append((dst_dir, os.readlink(src_dir)))
                continue
            dst_dir.mkdir(parents=True)
            own = GRIDLINE / rel  # the cyan Gridline folders win
            for svg in src_dir.iterdir():
                # Papirus' default folders are blue, and many names are links
                # to them (folder, inode-directory, folder-documents...): use
                # Gridline's folder, else Papirus' cyan one, at every size.
                real = svg.resolve().name
                blue = cat == "places" and "-blue" in real
                cyan = src_dir / real.replace("-blue", "-cyan", 1)
                gridline_name = real.replace("-blue", "", 1) if blue else svg.name
                if (own / svg.name).exists():
                    source_svg = own / svg.name
                elif blue and (own / gridline_name).exists():
                    source_svg = own / gridline_name
                elif blue and cyan.exists():
                    source_svg = cyan.resolve()
                elif svg.is_symlink():
                    links.append((dst_dir / svg.name, os.readlink(svg)))
                    continue
                else:
                    source_svg = svg
                work.append((source_svg, dst_dir / svg.name, _size(size_dir.name), mode))
    # Whole size directories that are links to another size.
    for size_dir in sorted(PAPIRUS.iterdir()):
        if size_dir.is_symlink() and "x" in size_dir.name:
            links.append((out / size_dir.name, os.readlink(size_dir)))
            dirs += [f"{size_dir.name}/{cat}" for cat in CATEGORIES if (size_dir / cat).exists()]

    # Installed apps without a Papirus icon (GRASS, your own .desktop apps):
    # one scalable icon each, drawn for 48 px.
    apps = hicolor_apps()
    if apps:
        (out / "scalable" / "apps").mkdir(parents=True, exist_ok=True)
        for app, path in apps.items():
            work.append((path, out / "scalable" / "apps" / f"{app}.svg", 48, mode))

    with Pool(jobs) as pool:
        failed = [e for e in pool.imap_unordered(_convert, work, chunksize=64) if e]
    for path, target in dict(links).items():
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists() and not path.is_symlink():
            path.symlink_to(target)
    # A link whose target this theme lacks would hide the inherited icon.
    dangling = [p for p, _t in links if p.is_symlink() and not p.exists()]
    for path in dangling:
        path.unlink()

    papirus = configparser.ConfigParser(interpolation=None, strict=False)
    papirus.optionxform = str
    papirus.read(PAPIRUS / "index.theme")
    dirs = sorted({d for d in dirs if papirus.has_section(d)}, key=lambda d: (_size(d), d))
    plain = [d for d in dirs if "@2x" not in d]
    scaled = [d for d in dirs if "@2x" in d]
    head = dict(papirus["Icon Theme"])
    lines = [
        "[Icon Theme]",
        f"Name={name}",
        f"Comment=Gridline dark with Papirus icons as {mode} neon outlines",
        "Inherits=Gridline-Dark,Papirus-Dark,Papirus,Adwaita,hicolor",
        "Example=folder",
    ]
    lines += [f"{k}={v}" for k, v in head.items() if k.endswith(("Default", "Sizes"))]
    if apps:
        plain.append("scalable/apps")
    lines += [f"Directories={','.join(plain)}", f"ScaledDirectories={','.join(scaled)}", ""]
    for d in dirs:
        lines.append(f"[{d}]")
        lines += [f"{k}={v}" for k, v in papirus[d].items()]
        lines.append("")
    if apps:
        lines += ["[scalable/apps]", "Context=Applications", "Size=48", "MinSize=8",
                  "MaxSize=512", "Type=Scalable", ""]
    (out / "index.theme").write_text("\n".join(lines))
    for err in failed:
        print(f"neon {mode}: skipped {err}", file=sys.stderr)
    print(
        f"neon {mode}: {name}, {len(work) - len(failed)} icons "
        f"({len(apps)} installed apps outside Papirus), {len(dirs) + bool(apps)} directories"
    )


# Preview ----------------------------------------------------------------

APPS = (
    "firefox system-file-manager gimp libreoffice-writer utilities-terminal steam "
    "vlc inkscape vscode thunderbird blender org.gnome.Settings"
).split()
FILES = (
    "folder user-home folder-download folder-music user-trash drive-harddisk "
    "computer audio-headphones text-x-python application-pdf image-png video-x-generic"
).split()
INSTALLED = (
    "grass io.github.yannchemin.CyberTodoPunk cryptotrading kasumi i-hypro-gui "
    "earthdata-download PrusaSlicer-gcodeviewer"
).split()
VARIANTS = (("Original", None), ("Neon mono", "mono"), ("Neon hue", "hue"))


def source(name, size):
    """The icon the Gridline-Dark theme would show: its own folders first,
    then Papirus, then the apps' own (hicolor) icons."""
    candidates = [GRIDLINE / f"{size}x{size}" / "places" / f"{name}.svg"]
    for category in ("apps", "places", "devices", "mimetypes"):
        candidates.append(PAPIRUS / f"{size}x{size}" / category / f"{name}.svg")
    found = next((c.resolve() for c in candidates if c.exists()), None)
    return found or hicolor_apps().get(name)


def render(text, px):
    import cairo
    import gi

    gi.require_version("Rsvg", "2.0")
    from gi.repository import Rsvg
    from PIL import Image

    handle = Rsvg.Handle.new_from_data(text.encode())
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, px, px)
    viewport = Rsvg.Rectangle()
    viewport.x, viewport.y, viewport.width, viewport.height = 0, 0, px, px
    handle.render_document(cairo.Context(surface), viewport)
    data = io.BytesIO()
    surface.write_to_png(data)
    return Image.open(io.BytesIO(data.getvalue())).convert("RGBA")


def preview(out, scale=2):
    """Papirus against both neon modes, apps then places/devices/files, at a
    large and a small size, drawn at ``scale`` x."""
    from PIL import Image, ImageDraw, ImageFont

    fonts = ROOT / "fonts"
    title = ImageFont.truetype(str(fonts / "Orbitron-Bold.ttf"), 26)
    label = ImageFont.truetype(str(fonts / "Rajdhani-SemiBold.ttf"), 22)
    sections = (
        ("APPLICATIONS", APPS, (48, 24)),
        ("PLACES / DEVICES / FILES", FILES, (48, 16)),
        ("INSTALLED APPS OUTSIDE PAPIRUS", [n for n in INSTALLED if source(n, 48)], (48,)),
    )
    cell, left, head = 48 * scale + 24, 230, 56
    rows = sum(len(VARIANTS) * len(sizes) for _t, _n, sizes in sections)
    width = left + cell * max(len(APPS), len(FILES)) + 20
    height = 20 + len(sections) * head + rows * cell
    img = Image.new("RGBA", (width, height), DARK["ground"])
    draw = ImageDraw.Draw(img)
    y = 20
    for heading, names, sizes in sections:
        draw.text((14, y), heading, fill=DARK["title"], font=title)
        draw.line((14, y + 40, width - 14, y + 40), fill=DARK["deep"], width=2)
        y += head
        for size in sizes:
            for name_v, mode in VARIANTS:
                colour = DARK["dim"] if mode is None else DARK["cyan"]
                draw.text((14, y + cell // 2 - 12), f"{name_v}  {size} px", fill=colour, font=label)
                for col, name in enumerate(names):
                    path = source(name, size)
                    if path is None:
                        continue
                    if path.suffix == ".png":
                        if mode:
                            icon = render(neon_png(path, mode, size), size * scale)
                        else:
                            icon = Image.open(path).convert("RGBA").resize(
                                (size * scale, size * scale), Image.LANCZOS
                            )
                    else:
                        text = path.read_text(errors="replace")
                        if mode:
                            text = neonify(text, size, mode)
                        icon = render(text, size * scale)
                    x = left + col * cell + (cell - size * scale) // 2
                    img.alpha_composite(icon, (x, y + (cell - size * scale) // 2))
                y += cell
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    print(f"preview: {out} ({img.width}x{img.height})")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("preview", help="render the comparison sheet")
    p.add_argument("-o", "--output", type=Path, default=ROOT / "previews" / "icons-neon.png")
    sub.add_parser("collect", help="store this machine's app icons in src/app-icons")
    b = sub.add_parser("build", help="build icons/Gridline-Neon-Mono and -Hue")
    b.add_argument("modes", nargs="*", help="mono, hue (default: both)")
    c = sub.add_parser("convert", help="print the neon version of one SVG")
    c.add_argument("svg", type=Path)
    c.add_argument("size", type=int)
    c.add_argument("mode", nargs="?", default="mono", choices=("mono", "hue"))
    args = parser.parse_args()
    if not PAPIRUS.is_dir():
        sys.exit("neon_icons: run tools/fetch_icons.sh first")
    if args.command == "preview":
        preview(args.output)
    elif args.command == "collect":
        collect()
    elif args.command == "build":
        bad = set(args.modes) - set(THEMES)
        if bad:
            sys.exit(f"neon_icons: unknown mode {', '.join(sorted(bad))} (mono, hue)")
        for mode in args.modes or THEMES:
            build_theme(mode)
    else:
        sys.stdout.write(neonify(args.svg.read_text(), args.size, args.mode))


if __name__ == "__main__":
    main()
