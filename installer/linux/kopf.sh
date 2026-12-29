#!/usr/bin/env bash
# Voxwerk-Setup für Linux / Voxwerk setup for Linux.
#
# Aufruf / Usage:
#   bash Voxwerk-Setup-<Fassung>-linux.sh [--sprache de|en] [--ziel ORDNER] [--still]
#
# Dieser Kopf wird von scripts/installer_bauen.ps1 vor ein tar.gz mit dem Programm gesetzt
# (Zeile __VOXWERK_ARCHIV__). Er macht dasselbe wie das Windows-Setup (installer/voxwerk.iss):
# Miniforge finden oder in den Programmordner laden, die Umgebung aus installer/umgebung.yml
# anlegen oder abgleichen (nur wenn sich die Paketliste geändert hat), Voxwerk installieren,
# einen Eintrag im Anwendungsmenü anlegen. Ohne Root-Rechte, alles unter dem Programmordner.
# --still: für Updates aus dem Programm (voxwerk/aktualisierung.py), keine Fragen, danach
# startet Voxwerk neu.
set -euo pipefail

FASSUNG="@FASSUNG@"
ZIEL="${XDG_DATA_HOME:-$HOME/.local/share}/voxwerk"
MENUE="${XDG_DATA_HOME:-$HOME/.local/share}/applications/voxwerk.desktop"
DATEITYPEN="${XDG_DATA_HOME:-$HOME/.local/share}/mime"
STILL=0
SPRACHE=""
# Smart App Control gibt es unter Linux nicht; der Tausch bleibt trotzdem derselbe wie unter
# Windows, damit beide Systeme dieselben Pakete bekommen (pyamg kommt nur so herein).
GETAUSCHT="scipy matplotlib pyamg"
MINIFORGE_URL="https://github.com/conda-forge/miniforge/releases/latest/download"

case "${LANG:-}" in de*) TEXTSPRACHE=de ;; *) TEXTSPRACHE=en ;; esac

text() {
    # text SCHLUESSEL -> Meldung in der Sprache des Systems
    local de en
    case "$1" in
        titel) de="Voxwerk $FASSUNG wird installiert nach $ZIEL"
               en="Installing Voxwerk $FASSUNG to $ZIEL" ;;
        entpacken) de="Entpacke das Programm ..."; en="Unpacking the program ..." ;;
        gefunden) de="Vorhandenes Miniforge gefunden:"; en="Found existing Miniforge:" ;;
        laden) de="Kein Miniforge gefunden. Lade Miniforge herunter (ca. 90 MB) ..."
               en="No Miniforge found. Downloading Miniforge (about 90 MB) ..." ;;
        miniforge) de="Installiere Miniforge ..."; en="Installing Miniforge ..." ;;
        aktuell) de="Die Python-Umgebung ist aktuell."; en="The Python environment is up to date." ;;
        anlegen) de="Lege die Python-Umgebung an. Beim ersten Mal dauert das 5 bis 15 Minuten ..."
                 en="Creating the Python environment. The first time this takes 5 to 15 minutes ..." ;;
        abgleichen) de="Gleiche die Python-Umgebung mit der neuen Fassung ab ..."
                    en="Updating the Python environment to the new version ..." ;;
        tausch) de="Installiere einige Pakete aus PyPI ..."; en="Installing some packages from PyPI ..." ;;
        programm) de="Installiere Voxwerk ..."; en="Installing Voxwerk ..." ;;
        pruefen) de="Prüfe die Installation ..."; en="Checking the installation ..." ;;
        menue) de="Lege den Eintrag im Anwendungsmenü an ..."; en="Adding the application menu entry ..." ;;
        frage) de="Sprache des Programms (später unter Einstellungen änderbar):"
               en="Program language (can be changed later under Settings):" ;;
        fertig) de="Fertig. Starte Voxwerk aus dem Anwendungsmenü oder mit:"
                en="Done. Start Voxwerk from the application menu or with:" ;;
        weg) de="Deinstallieren:"; en="Uninstall:" ;;
        fehler) de="Die Installation ist fehlgeschlagen. Das Protokoll liegt unter"
                en="The installation failed. The log is at" ;;
        bibliotheken) de="Qt findet Systembibliotheken nicht. Unter Ubuntu/Debian helfen meist:"
                      en="Qt cannot find system libraries. On Ubuntu/Debian this usually helps:" ;;
        nur_wayland) de="In einer Wayland-Sitzung startet Voxwerk auch ohne sie."
                     en="In a Wayland session Voxwerk starts without them." ;;
        *) de="$1"; en="$1" ;;
    esac
    if [ "$TEXTSPRACHE" = de ]; then printf '%s\n' "$de"; else printf '%s\n' "$en"; fi
}

schritt() { printf '\n==> %s\n' "$(text "$1")"; }

while [ $# -gt 0 ]; do
    case "$1" in
        --still) STILL=1 ;;
        --sprache)
            SPRACHE="${2:-}"
            case "$SPRACHE" in de|en) ;; *) echo "--sprache: de oder/or en" >&2; exit 2 ;; esac
            shift ;;
        --ziel) ZIEL="${2:?--ziel braucht einen Ordner / needs a folder}"; shift ;;
        -h|--help) sed -n '2,6p' "$0"; exit 0 ;;
        *) echo "Unbekannte Option / unknown option: $1" >&2; exit 2 ;;
    esac
    shift
done

case "$(uname -s)" in Linux) ;; *) echo "Nur für Linux / Linux only." >&2; exit 1 ;; esac
case "$(uname -m)" in
    x86_64|aarch64) ARCHITEKTUR="$(uname -m)" ;;
    *) echo "Nicht unterstützt / not supported: $(uname -m)" >&2; exit 1 ;;
esac

mkdir -p "$ZIEL"
ZIEL="$(cd "$ZIEL" && pwd)"
PROTOKOLL="$ZIEL/installation.log"
exec > >(tee -a "$PROTOKOLL") 2>&1
trap 'echo; echo "$(text fehler) $PROTOKOLL" >&2' ERR

echo "$(text titel)"
date

# --- 1. Programm entpacken (ersetzt die alte Quelle vollständig) ---
schritt entpacken
rm -rf "$ZIEL/quelle"
ZEILE="$(awk '/^__VOXWERK_ARCHIV__$/ { print NR + 1; exit }' "$0")"
tail -n +"$ZEILE" "$0" | tar -xz -C "$ZIEL"
DATEI="$ZIEL/quelle/installer/umgebung.yml"

# --- 2. conda finden oder Miniforge laden (nur Miniforge/Mambaforge, kein Anaconda) ---
CONDA=""
for KANDIDAT in "$ZIEL/miniforge3/bin/conda" "$HOME/miniforge3/bin/conda" "$HOME/mambaforge/bin/conda"; do
    if [ -x "$KANDIDAT" ]; then CONDA="$KANDIDAT"; break; fi
done
if [ -n "$CONDA" ]; then
    echo "$(text gefunden) $CONDA"
else
    schritt laden
    LADER="$(mktemp --suffix=.sh)"
    if command -v curl >/dev/null 2>&1; then
        curl -fL --progress-bar -o "$LADER" "$MINIFORGE_URL/Miniforge3-Linux-$ARCHITEKTUR.sh"
    else
        wget -q --show-progress -O "$LADER" "$MINIFORGE_URL/Miniforge3-Linux-$ARCHITEKTUR.sh"
    fi
    schritt miniforge
    bash "$LADER" -b -p "$ZIEL/miniforge3"
    rm -f "$LADER"
    CONDA="$ZIEL/miniforge3/bin/conda"
fi

# --- 3. Umgebung anlegen oder abgleichen ---
UMGEBUNG="$ZIEL/umgebung"
PYTHON="$UMGEBUNG/bin/python"
STEMPEL="$UMGEBUNG/voxwerk_umgebung.sha256"
SOLL="$(sha256sum "$DATEI" | cut -d' ' -f1)"
IST=""
[ -f "$STEMPEL" ] && IST="$(tr -d '[:space:]' < "$STEMPEL")"
if [ -x "$PYTHON" ] && [ "$IST" = "$SOLL" ]; then
    schritt aktuell
else
    if [ -x "$PYTHON" ]; then
        schritt abgleichen
        "$CONDA" env update --prefix "$UMGEBUNG" --file "$DATEI" --prune
    else
        schritt anlegen
        "$CONDA" env create --prefix "$UMGEBUNG" --file "$DATEI" --yes
    fi
    schritt tausch
    # shellcheck disable=SC2086
    "$PYTHON" -m pip install --force-reinstall --no-deps --disable-pip-version-check $GETAUSCHT
fi

# --- 4. Voxwerk selbst ---
schritt programm
"$PYTHON" -m pip install --no-deps --force-reinstall --disable-pip-version-check "$ZIEL/quelle"

schritt pruefen
if ! QT_QPA_PLATFORM=offscreen "$PYTHON" -c "import voxwerk, numpy, scipy, matplotlib, pyamg, pyvista, pyvistaqt, OCP, pytetwild, skfem, manifold3d, numba; from PySide6 import QtWidgets; QtWidgets.QApplication([]); print('ok')"; then
    echo
    echo "$(text bibliotheken)"
    echo "  sudo apt install libgl1 libegl1 libxkbcommon-x11-0 libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 libxcb-shape0 libdbus-1-3"
    exit 1
fi
printf '%s\n' "$SOLL" > "$STEMPEL"

# --- 5. Start, Menü, Deinstallieren ---
schritt menue
cp "$ZIEL/quelle/installer/linux/start.sh" "$ZIEL/voxwerk"
chmod +x "$ZIEL/voxwerk"
mkdir -p "$(dirname "$MENUE")"
cat > "$MENUE" <<EOF
[Desktop Entry]
Type=Application
Name=Voxwerk
Comment=Topology optimization for FDM 3D printing
Exec="$ZIEL/voxwerk" %f
Icon=$ZIEL/quelle/src/voxwerk/ressourcen/voxwerk_logo.png
Terminal=false
Categories=Graphics;Engineering;
MimeType=application/x-voxwerk;
EOF
# Doppelklick auf eine Projektdatei (.sopt) öffnet Voxwerk.
mkdir -p "$DATEITYPEN/packages"
cat > "$DATEITYPEN/packages/voxwerk.xml" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">
  <mime-type type="application/x-voxwerk">
    <comment>Voxwerk project</comment>
    <comment xml:lang="de">Voxwerk-Projekt</comment>
    <sub-class-of type="application/zip"/>
    <glob pattern="*.sopt"/>
  </mime-type>
</mime-info>
EOF
# Fehlt ein Werkzeug, liest der Desktop die Einträge beim nächsten Anmelden selbst.
if command -v update-mime-database >/dev/null 2>&1; then update-mime-database "$DATEITYPEN" || true; fi
if command -v update-desktop-database >/dev/null 2>&1; then update-desktop-database "$(dirname "$MENUE")" || true; fi
if command -v xdg-mime >/dev/null 2>&1; then xdg-mime default voxwerk.desktop application/x-voxwerk || true; fi
cat > "$ZIEL/deinstallieren.sh" <<EOF
#!/usr/bin/env bash
# Entfernt Voxwerk / Removes Voxwerk. Ein eigenes Miniforge ausserhalb von $ZIEL und die
# Einstellungen (~/.config/Voxwerk) bleiben erhalten.
set -eu
rm -f "$MENUE" "$DATEITYPEN/packages/voxwerk.xml"
if command -v update-mime-database >/dev/null 2>&1; then update-mime-database "$DATEITYPEN" || true; fi
rm -rf "$ZIEL"
echo "Voxwerk entfernt / removed."
EOF
chmod +x "$ZIEL/deinstallieren.sh"

# --- 6. Sprache des Programms (nur beim Installieren von Hand) ---
if [ "$STILL" -eq 0 ] && [ -z "$SPRACHE" ] && [ -t 0 ]; then
    echo
    echo "$(text frage)"
    echo "  1) Deutsch"
    echo "  2) English"
    read -r -p "> " WAHL || WAHL=""
    case "$WAHL" in 1) SPRACHE=de ;; 2) SPRACHE=en ;; esac
fi
if [ -n "$SPRACHE" ]; then
    # Dieselbe Stelle, an der das Programm liest (ui/qt/ablage.py: QSettings Voxwerk/Oberflaeche).
    QT_QPA_PLATFORM=offscreen "$PYTHON" -c "from PySide6.QtCore import QSettings; s = QSettings('Voxwerk', 'Oberflaeche'); s.setValue('sprache', '$SPRACHE'); s.sync()"
    echo "sprache: $SPRACHE"
fi

echo
echo "$(text fertig)"
echo "  $ZIEL/voxwerk"
echo "$(text weg)"
echo "  $ZIEL/deinstallieren.sh"

# Die Prüfung oben lief ohne Anzeige. Unter X11 braucht Qt mehr; mit Wayland startet Voxwerk auch so.
X11="$(bash "$ZIEL/voxwerk" --x11-pruefen)"
if [ -n "$X11" ]; then
    echo
    echo "$X11"
    echo "$(text nur_wayland)"
fi

if [ "$STILL" -eq 1 ]; then
    nohup "$ZIEL/voxwerk" >/dev/null 2>&1 &
fi
exit 0
__VOXWERK_ARCHIV__
