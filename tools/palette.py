# Gridline colours for the dark and light modes, after the slide deck theme
# (INSTALL/slidedeck/beamerthemegridline.sty) and the install window: cyan is
# the system, orange the human side and the guardrails, green passed checks.
# SPDX-License-Identifier: Unlicense
"""Palette tokens and the neutral ramps used to recolour Adwaita."""

DARK = {
    "ground": "#02050A",
    "window": "#071620",
    "view": "#06121A",
    "header": "#040C12",
    "card": "#0A1E2A",
    "sidebar": "#050F16",
    "popover": "#0A1A24",
    "text": "#CFEFF7",
    "title": "#E6FCFF",
    "dim": "#6E8C99",
    "cyan": "#6FF3FF",
    "deep": "#0B6E83",
    "accent_bg": "#0B6E83",
    "on_accent": "#E6FCFF",
    "orange": "#FF7A1A",
    "amber": "#FFB347",
    "green": "#7CFFB2",
    "shade": "rgba(0, 0, 0, 0.45)",
}

LIGHT = {
    "ground": "#EEF8FB",
    "window": "#EEF8FB",
    "view": "#FFFFFF",
    "header": "#E2F1F5",
    "card": "#FFFFFF",
    "sidebar": "#E6F3F7",
    "popover": "#FFFFFF",
    "text": "#0A2530",
    "title": "#04161D",
    "dim": "#5D7A86",
    "cyan": "#087F96",
    "deep": "#0A7E95",
    "accent_bg": "#0A7E95",
    "on_accent": "#FFFFFF",
    "orange": "#D9600A",
    "amber": "#B87A00",
    "green": "#13894F",
    "shade": "rgba(10, 37, 48, 0.12)",
}

# Lightness of an Adwaita grey -> Gridline colour, interpolated between
# anchors. The dark ramp turns Adwaita's greys into blue-black panels and
# cyan-white text; the light ramp into a pale cyan ground and deep text.
RAMP = {
    "dark": [
        (0.00, "#000000"),
        (0.08, "#010308"),
        (0.12, "#02050A"),
        (0.16, "#050F16"),
        (0.18, "#06121A"),
        (0.21, "#071620"),
        (0.24, "#0A1E2A"),
        (0.28, "#0E2632"),
        (0.35, "#163A47"),
        (0.50, "#2E5866"),
        (0.62, "#6E8C99"),
        (0.80, "#A9D3DE"),
        (0.93, "#CFEFF7"),
        (1.00, "#E6FCFF"),
    ],
    "light": [
        (0.00, "#000000"),
        (0.15, "#04161D"),
        (0.22, "#0A2530"),
        (0.40, "#2C4C57"),
        (0.55, "#5D7A86"),
        (0.70, "#8FB3BF"),
        (0.80, "#B7D3DC"),
        (0.88, "#D4E8EE"),
        (0.93, "#E2F1F5"),
        (0.96, "#EEF8FB"),
        (1.00, "#FFFFFF"),
    ],
}

# GNOME Terminal: background, foreground, cursor, then the 16 ANSI colours.
TERMINAL = {
    "dark": {
        "background": "#02050A",
        "foreground": "#CFEFF7",
        "cursor": "#6FF3FF",
        "highlight_bg": "#0B6E83",
        "highlight_fg": "#E6FCFF",
        "bold": "#E6FCFF",
        "palette": [
            "#0A1A22",
            "#FF5C39",
            "#7CFFB2",
            "#FFB347",
            "#4AA8FF",
            "#C792EA",
            "#6FF3FF",
            "#CFEFF7",
            "#2E5866",
            "#FF7A1A",
            "#A8FFD0",
            "#FFD27A",
            "#7CC4FF",
            "#E0B3FF",
            "#B5FAFF",
            "#E6FCFF",
        ],
    },
    "light": {
        "background": "#EEF8FB",
        "foreground": "#0A2530",
        "cursor": "#0A7E95",
        "highlight_bg": "#0A7E95",
        "highlight_fg": "#FFFFFF",
        "bold": "#04161D",
        "palette": [
            "#0A2530",
            "#C8331A",
            "#13894F",
            "#B87A00",
            "#1E6FC2",
            "#8A3FB8",
            "#087F96",
            "#B7D3DC",
            "#5D7A86",
            "#D9600A",
            "#1BA862",
            "#D29500",
            "#3B8BE0",
            "#A65DD6",
            "#0AA3BF",
            "#FFFFFF",
        ],
    },
}
