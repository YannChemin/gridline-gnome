# App icons outside Papirus

Original icons of installed applications that Papirus does not draw (GRASS's
`qtgrass`, CyberTodoPunk, MetaMonitor, the crypto tracker, ...). `tools/neon_icons.py`
converts them into the Gridline-Neon-Mono and Gridline-Neon-Hue themes (SVG as neon
outlines; PNG through a raster neon filter), so that every build has them, on any
machine.

- `SOURCES.tsv`: where each icon was copied from.
- `python3 tools/neon_icons.py collect` adds the icons of apps installed since; a stored
  icon is never replaced (delete it to take the installed one again).

Each icon belongs to its application and stays under that application's licence; they
are not covered by the Unlicense of this repository. Check them before publishing the
repository or the built themes.
