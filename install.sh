#!/usr/bin/env bash
# Installs the Gridline theme and switches the desktop to it: GNOME or
# Cinnamon, whichever is running (without a session: whichever is
# installed, or both).
#
#   ./install.sh               # for this user (~/.local/share), then activate
#   ./install.sh --system      # themes, icons and fonts into /usr/share (sudo)
#   ./install.sh --no-activate # copy the files only, change no setting
#   ./install.sh --uninstall   # remove it and restore the earlier settings
#   ./install.sh --icons=neon-hue  # dark-mode icons: gridline (default),
#                              # neon-mono or neon-hue (gridline-mode icons
#                              # changes it later)
#   ./install.sh --desktop=cinnamon  # auto (default), gnome, cinnamon or both
#   ./install.sh --mode=light  # start in dark (default) or light; the
#                              # desktop's own switch changes it later
#
# What goes where (user install):
#   ~/.local/share/themes   Gridline-Dark, Gridline-Light (GTK 3, GTK 4,
#                           GNOME Shell, Cinnamon)
#   ~/.local/share/icons    Gridline-Dark/-Light (on Papirus, also copied),
#                           Gridline-Neon-Mono/-Hue, Gridline-Cursors-Dark/-Light
#   ~/.local/share/fonts/gridline   Orbitron, Rajdhani
#   ~/.local/share/backgrounds/gridline   the two wallpapers
#   ~/.config/gtk-4.0/gtk.css   libadwaita colours (an earlier file is kept
#                               as gtk.css.before-gridline)
#   GNOME Terminal        a "Gridline" profile, made the default
#   Interface font        Rajdhani SemiBold 12; monospace Hack 11 (terminal),
#                           if Hack is installed (fonts-hack)
#   ~/.local/bin/gridline-mode, which follows the desktop's light/dark switch:
#                           on GNOME the user service gridline-mode.service,
#                           on Cinnamon ~/.config/autostart/gridline-mode.desktop
# The settings found before the first install are saved in
# ~/.local/share/gridline-gnome/previous.conf for --uninstall.
# SPDX-License-Identifier: Unlicense
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
DATA=${XDG_DATA_HOME:-$HOME/.local/share}
CONF=${XDG_CONFIG_HOME:-$HOME/.config}
SHARE=$DATA/gridline-gnome
PREV=$SHARE/previous.conf
UUID_DARK=6d0a1c3e-9b1f-4c52-8f1e-677269640001
SHELL_EXT=user-theme@gnome-shell-extensions.gcampax.github.com
IFACE=org.gnome.desktop.interface
BG=org.gnome.desktop.background
CIFACE=org.cinnamon.desktop.interface
CBG=org.cinnamon.desktop.background
CTHEME=org.cinnamon.theme
CSCHEME=org.x.apps.portal
AUTOSTART=$CONF/autostart/gridline-mode.desktop
TERM_LIST=org.gnome.Terminal.ProfilesList
THEMES=(Gridline-Dark Gridline-Light)
# Rajdhani runs small: 12 reads like Cantarell 11.
UI_FONT='Rajdhani SemiBold 12'
MONO_FONT='Hack 11'
ICONS=(Gridline-Dark Gridline-Light Gridline-Neon-Mono Gridline-Neon-Hue
    Gridline-Cursors-Dark Gridline-Cursors-Light)
PAPIRUS=(Papirus Papirus-Dark Papirus-Light)

system=0 activate=1 uninstall=0 icons= desktop=auto mode=dark
for arg in "$@"; do
    case $arg in
        --system) system=1 ;;
        --no-activate) activate=0 ;;
        --uninstall) uninstall=1 ;;
        --icons=*) icons=${arg#--icons=} ;;
        --desktop=*) desktop=${arg#--desktop=} ;;
        --mode=*) mode=${arg#--mode=} ;;
        -h | --help) sed -n '2,/^# SPDX/p' "$0" | sed '$d; s/^# \{0,1\}//'; exit 0 ;;
        *) echo "Unknown option: $arg (see --help)" >&2; exit 2 ;;
    esac
done

case $mode in
    dark | light) ;;
    *) echo "--mode is dark or light" >&2; exit 2 ;;
esac

say() { printf '\033[38;2;111;243;255m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[38;2;255;122;26mWARNING:\033[0m %s\n' "$*" >&2; }
has_schema() { gsettings list-schemas 2>/dev/null | grep -qx "$1"; }
on() { [[ " ${DESKTOPS[*]} " == *" $1 "* ]]; }

detect_desktops() {
    # The running desktop; without a session (ssh), the installed ones.
    case $desktop in
        gnome | cinnamon) DESKTOPS=("$desktop"); return ;;
        both) DESKTOPS=(gnome cinnamon); return ;;
        auto) ;;
        *) echo "--desktop is auto, gnome, cinnamon or both" >&2; exit 2 ;;
    esac
    local current=${XDG_CURRENT_DESKTOP:-}
    current=${current,,}
    if [[ $current == *cinnamon* ]]; then
        DESKTOPS=(cinnamon)
    elif [[ $current == *gnome* ]]; then
        DESKTOPS=(gnome)
    elif pgrep -u "$USER" -x cinnamon >/dev/null; then
        DESKTOPS=(cinnamon)
    elif pgrep -u "$USER" -x gnome-shell >/dev/null; then
        DESKTOPS=(gnome)
    else
        DESKTOPS=()
        has_schema org.gnome.shell && DESKTOPS+=(gnome)
        has_schema $CIFACE && DESKTOPS+=(cinnamon)
        ((${#DESKTOPS[@]})) || DESKTOPS=(gnome)
    fi
}

if ((system)); then
    T=/usr/share/themes I=/usr/share/icons F=/usr/share/fonts/truetype/gridline
    RUN=(sudo)
else
    T=$DATA/themes I=$DATA/icons F=$DATA/fonts/gridline
    RUN=()
fi
W=$DATA/backgrounds/gridline

remember_key() {
    # Records a key's value before Gridline's first change to it, for
    # --uninstall; a key recorded by an earlier install is kept as it is.
    local schema=$1 key=$2
    has_schema "$schema" || return 0
    grep -q "^$schema $key " "$PREV" 2>/dev/null && return
    mkdir -p "$SHARE"
    echo "$schema $key $(gsettings get "$schema" "$key")" >>"$PREV"
}

save_previous() {
    local key
    for key in gtk-theme icon-theme cursor-theme accent-color font-name monospace-font-name; do
        remember_key $IFACE $key
    done
    remember_key $BG picture-uri
    remember_key $BG picture-uri-dark
    remember_key org.gnome.shell.extensions.user-theme name
    remember_key $TERM_LIST default
    remember_key $IFACE color-scheme
    if on cinnamon; then
        for key in gtk-theme icon-theme cursor-theme font-name; do
            remember_key $CIFACE $key
        done
        remember_key $CBG picture-uri
        remember_key $CTHEME name
        remember_key $CSCHEME color-scheme
    fi
}

setup_fonts() {
    gsettings set $IFACE font-name "'$UI_FONT'"
    # Cinnamon has its own interface font; the monospace one is GNOME's key.
    if on cinnamon && has_schema $CIFACE; then
        gsettings set $CIFACE font-name "'$UI_FONT'"
    fi
    if fc-list Hack family | grep -q .; then
        # The Gridline terminal profile has no font of its own: it uses this one.
        gsettings set $IFACE monospace-font-name "'$MONO_FONT'"
        say "Fonts: interface $UI_FONT, monospace and terminal $MONO_FONT"
    else
        say "Fonts: interface $UI_FONT"
        warn "Hack is not installed, the monospace font stays as it is:"
        warn "  sudo apt install fonts-hack   (then run ./install.sh again)"
    fi
}

restore_previous() {
    [[ -e $PREV ]] || { warn "no $PREV, the settings stay as they are"; return; }
    while read -r schema key value; do
        gsettings set "$schema" "$key" "$value" || warn "could not restore $schema $key"
    done <"$PREV"
}

build_if_needed() {
    if [[ ! -d $HERE/icons/Papirus ]]; then
        say "Downloading the Papirus icons..."
        "$HERE/tools/fetch_icons.sh"
    fi
    if [[ ! -e $HERE/themes/Gridline-Dark/gtk-3.0/gtk.css || ! -d $HERE/icons/Gridline-Cursors-Dark ]]; then
        say "Building the theme..."
        python3 "$HERE/tools/build.py"
    elif [[ ! -e $HERE/themes/Gridline-Dark/cinnamon/cinnamon.css ]]; then
        say "Building the Cinnamon theme..."
        python3 "$HERE/tools/build.py" cinnamon
    elif [[ ! -d $HERE/icons/Gridline-Neon-Hue ]]; then
        say "Building the neon icons..."
        python3 "$HERE/tools/build.py" icons neon
    fi
}

copy_files() {
    say "Themes into $T"
    "${RUN[@]}" mkdir -p "$T" "$I" "$F"
    for t in "${THEMES[@]}"; do
        "${RUN[@]}" rm -rf "${T:?}/$t"
        "${RUN[@]}" cp -a "$HERE/themes/$t" "$T/$t"
    done
    say "Icons and cursors into $I"
    for t in "${ICONS[@]}"; do
        "${RUN[@]}" rm -rf "${I:?}/$t"
        "${RUN[@]}" cp -a "$HERE/icons/$t" "$I/$t"
    done
    if dpkg-query -W -f='${Status}' papirus-icon-theme 2>/dev/null | grep -q installed; then
        say "Papirus comes from the Debian package; not copied"
    else
        for t in "${PAPIRUS[@]}"; do
            if ! cmp -s "$HERE/icons/PAPIRUS_VERSION" "$I/$t/.gridline-papirus-version"; then
                "${RUN[@]}" rm -rf "${I:?}/$t"
                "${RUN[@]}" cp -a "$HERE/icons/$t" "$I/$t"
                "${RUN[@]}" cp "$HERE/icons/PAPIRUS_VERSION" "$I/$t/.gridline-papirus-version"
            fi
        done
    fi
    for t in "${ICONS[@]:0:4}" "${PAPIRUS[@]}"; do
        [[ -e $I/$t/index.theme ]] && "${RUN[@]}" gtk-update-icon-cache -q -f -t "$I/$t" || true
    done
    say "Fonts into $F"
    "${RUN[@]}" cp "$HERE"/fonts/*.ttf "$HERE"/fonts/OFL-*.txt "$F/"
    fc-cache -f "$F" >/dev/null 2>&1 || true
    mkdir -p "$W" "$SHARE/terminal" "$HOME/.local/bin"
    cp "$HERE"/wallpapers/gridline-{dark,light}.png "$W/"
    cp "$HERE"/terminal/gridline-{dark,light}.dconf "$SHARE/terminal/"
    install -m 755 "$HERE/bin/gridline-mode" "$HOME/.local/bin/gridline-mode"
}

setup_terminal() {
    has_schema $TERM_LIST || { warn "GNOME Terminal not found; no profile made"; return; }
    echo "$UUID_DARK" >"$SHARE/terminal/profile.uuid"
    local list
    list=$(gsettings get $TERM_LIST list)
    if [[ $list != *"$UUID_DARK"* ]]; then
        gsettings set $TERM_LIST list "$(python3 -c '
import ast, sys
items = ast.literal_eval(sys.argv[1]) + [sys.argv[2]]
print(str(items))' "$list" "$UUID_DARK")"
    fi
    gsettings set $TERM_LIST default "'$UUID_DARK'"
    say "GNOME Terminal: profile \"Gridline\" is the default (new windows)"
}

setup_shell() {
    if ! gnome-extensions info "$SHELL_EXT" >/dev/null 2>&1; then
        warn "The top bar and menus need the User Themes extension:"
        warn "  sudo apt install gnome-shell-extension-user-theme"
        warn "then log out and in, and run ./install.sh again."
        return
    fi
    gnome-extensions enable "$SHELL_EXT" || true
    say "GNOME Shell: User Themes enabled"
}

set_mode() {
    # The desktop's own light/dark switch, so that it and the theme agree;
    # gridline-mode follows it from then on.
    # GNOME's Settings writes 'default' for Light.
    if [[ $mode == dark ]]; then
        gsettings set $IFACE color-scheme "'prefer-dark'"
    else
        gsettings set $IFACE color-scheme "'default'"
    fi
    if on cinnamon && has_schema $CSCHEME; then
        gsettings set $CSCHEME color-scheme "'prefer-$mode'"
    fi
    say "Mode: $mode"
}

setup_cinnamon() {
    if ! has_schema $CIFACE; then
        warn "Cinnamon's settings are not installed here; Cinnamon skipped"
        return
    fi
    # Cinnamon has one wallpaper key; gridline-mode switches it with the mode.
    gsettings set $CBG picture-uri "'file://$W/gridline-dark.png'"
    has_schema $CSCHEME || warn "No Cinnamon dark mode switch (xapps-common); following GNOME's key"
    # Cinnamon does not start graphical-session.target: the follower runs
    # from the session's autostart instead of the systemd service.
    mkdir -p "$(dirname "$AUTOSTART")"
    cat >"$AUTOSTART" <<EOF
[Desktop Entry]
Type=Application
Name=Gridline light/dark
Comment=Keeps the Gridline theme in step with Cinnamon's dark mode
Exec=$HOME/.local/bin/gridline-mode follow
OnlyShowIn=X-Cinnamon;
NoDisplay=true
X-GNOME-Autostart-enabled=true
EOF
    local current=${XDG_CURRENT_DESKTOP:-}
    if [[ ${current,,} == *cinnamon* ]]; then
        pkill -u "$USER" -f "gridline-mode follow" 2>/dev/null || true
        setsid "$HOME/.local/bin/gridline-mode" follow >/dev/null 2>&1 &
        say "Cinnamon: light/dark follower running (autostart at each login)"
    else
        say "Cinnamon: light/dark follower starts at the next Cinnamon login"
    fi
}

setup_gtk4() {
    local css=$CONF/gtk-4.0/gtk.css
    if [[ -e $css ]] && ! head -c 40 "$css" | grep -q '^/\* Gridline for GTK 4'; then
        [[ -e $css.before-gridline ]] || cp -a "$css" "$css.before-gridline"
        rm -f "$css"
        say "Kept your earlier $css as gtk.css.before-gridline"
    fi
}

setup_service() {
    local unit=$CONF/systemd/user/gridline-mode.service
    mkdir -p "$(dirname "$unit")"
    cat >"$unit" <<'EOF'
[Unit]
Description=Gridline theme: follow the desktop's light/dark switch
PartOf=graphical-session.target
After=graphical-session.target

[Service]
ExecStart=%h/.local/bin/gridline-mode follow
Restart=on-failure

[Install]
WantedBy=graphical-session.target
EOF
    systemctl --user daemon-reload
    systemctl --user enable gridline-mode.service >/dev/null 2>&1
    systemctl --user restart gridline-mode.service
    say "Light/dark follower: gridline-mode.service running"
}

activate() {
    say "Desktop: ${DESKTOPS[*]}"
    printf '%s\n' "${DESKTOPS[@]}" >"$SHARE/desktop"
    save_previous
    gsettings set $BG picture-uri "'file://$W/gridline-light.png'"
    gsettings set $BG picture-uri-dark "'file://$W/gridline-dark.png'"
    # Teal is the nearest system accent, for whatever does not read our CSS.
    gsettings set $IFACE accent-color "'teal'" 2>/dev/null || true
    set_mode
    setup_terminal
    setup_fonts
    setup_gtk4
    if on gnome; then
        setup_shell
        setup_service
    fi
    if on cinnamon; then
        setup_cinnamon
    fi
    if [[ -n $icons ]]; then
        "$HOME/.local/bin/gridline-mode" icons "$icons"
    fi
    "$HOME/.local/bin/gridline-mode" apply
}

uninstall() {
    say "Stopping the light/dark follower"
    systemctl --user disable --now gridline-mode.service >/dev/null 2>&1 || true
    rm -f "$CONF/systemd/user/gridline-mode.service" "$HOME/.local/bin/gridline-mode"
    systemctl --user daemon-reload || true
    rm -f "$AUTOSTART"
    pkill -u "$USER" -f "gridline-mode follow" 2>/dev/null || true
    restore_previous
    if has_schema $TERM_LIST; then
        local list
        list=$(gsettings get $TERM_LIST list)
        gsettings set $TERM_LIST list "$(python3 -c '
import ast, sys
print(str([u for u in ast.literal_eval(sys.argv[1]) if u != sys.argv[2]]))' "$list" "$UUID_DARK")"
        dconf reset -f "/org/gnome/terminal/legacy/profiles:/:$UUID_DARK/" || true
    fi
    local css=$CONF/gtk-4.0/gtk.css
    if [[ -e $css ]] && head -c 40 "$css" | grep -q '^/\* Gridline for GTK 4'; then
        rm -f "$css"
    fi
    [[ -e $css.before-gridline ]] && mv "$css.before-gridline" "$css"
    for base in "$DATA" /usr/share; do
        local run=()
        [[ $base == /usr/share ]] && run=(sudo)
        for t in "${THEMES[@]}"; do
            [[ -d $base/themes/$t ]] && "${run[@]}" rm -rf "${base:?}/themes/$t"
        done
        for t in "${ICONS[@]}"; do
            [[ -d $base/icons/$t ]] && "${run[@]}" rm -rf "${base:?}/icons/$t"
        done
        for t in "${PAPIRUS[@]}"; do
            # Only the copies this script made, not a packaged Papirus.
            [[ -e $base/icons/$t/.gridline-papirus-version ]] && "${run[@]}" rm -rf "${base:?}/icons/$t"
        done
    done
    rm -rf "$DATA/fonts/gridline" "$W" "$SHARE"
    [[ -d /usr/share/fonts/truetype/gridline ]] && sudo rm -rf /usr/share/fonts/truetype/gridline
    fc-cache -f >/dev/null 2>&1 || true
    say "Gridline removed; earlier settings restored"
}

if ((uninstall)); then
    uninstall
    exit 0
fi
detect_desktops
build_if_needed
copy_files
if ((activate)); then
    activate
    if on gnome; then
        say "Done. Switch light/dark in Settings > Appearance; the theme follows."
    fi
    if on cinnamon; then
        say "Done. Switch light/dark in Themes > Settings > Dark mode; the theme follows."
    fi
    say "GTK 4 apps already open take the new colours when reopened."
else
    say "Files copied; nothing activated (run without --no-activate to switch)."
fi
