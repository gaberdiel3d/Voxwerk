#!/usr/bin/env bash
# Startet Voxwerk / starts Voxwerk. Das Setup (kopf.sh) legt diese Datei als "voxwerk" in den
# Programmordner.
#
# Ohne Wayland zeigt Qt Fenster über X11 und braucht dafür Systembibliotheken. Fehlt eine, bricht
# Qt ab, bevor Voxwerk etwas melden kann; aus dem Anwendungsmenü sähe man gar nichts. Deshalb
# wird hier vorher nachgesehen.
#
# --x11-pruefen: nur die fehlenden Bibliotheken ausgeben (für das Setup).
set -u
HIER="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"

x11_fehlt() {
    local erweiterung
    for erweiterung in "$HIER"/umgebung/lib/python3*/site-packages/PySide6/Qt/plugins/platforms/libqxcb.so; do
        [ -f "$erweiterung" ] || continue
        ldd "$erweiterung" 2>/dev/null | awk '/not found/ { print $1 }' | sort -u | paste -sd ' ' -
        return  # conda führt denselben Ordner zweimal (python3.1 -> python3.11)
    done
}

hinweis() {
    # hinweis BIBLIOTHEKEN -> Meldung in der Sprache des Systems
    case "${LANG:-}" in
        de*) echo "Voxwerk kann unter X11 kein Fenster öffnen. Diese Systembibliotheken fehlen: $1"
             echo "Unter Ubuntu/Debian helfen sie so nachzuinstallieren:" ;;
        *) echo "Voxwerk cannot open a window under X11. These system libraries are missing: $1"
           echo "On Ubuntu/Debian, install them with:" ;;
    esac
    echo "sudo apt install libxkbcommon-x11-0 libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 libxcb-shape0"
}

if [ "${1:-}" = "--x11-pruefen" ]; then
    FEHLT="$(x11_fehlt)"
    [ -z "$FEHLT" ] || hinweis "$FEHLT"
    exit 0
fi

if [ -z "${WAYLAND_DISPLAY:-}" ] && [ -z "${QT_QPA_PLATFORM:-}" ]; then
    FEHLT="$(x11_fehlt)"
    if [ -n "$FEHLT" ]; then
        TEXT="$(hinweis "$FEHLT")"
        printf '%s\n' "$TEXT" >&2
        # Aus dem Menü gestartet gibt es kein Terminal: das erste vorhandene Meldungsfenster.
        if command -v zenity >/dev/null 2>&1; then zenity --error --no-markup --title=Voxwerk --text="$TEXT"
        elif command -v kdialog >/dev/null 2>&1; then kdialog --title Voxwerk --error "$TEXT"
        elif command -v xmessage >/dev/null 2>&1; then xmessage "$TEXT"
        elif command -v notify-send >/dev/null 2>&1; then notify-send Voxwerk "$TEXT"
        fi
        exit 1
    fi
fi
exec "$HIER/umgebung/bin/python" -m voxwerk oberflaeche "$@"
