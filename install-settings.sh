#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 -c 'import PySide6.QtWidgets' || {
    echo "On CachyOS install pyside6 first." >&2
    exit 1
}
data="${XDG_DATA_HOME:-$HOME/.local/share}"
mkdir -p "$data/applications" "$data/kde-dusk" "$HOME/.local/bin"
archive=$(mktemp)
trap 'rm -f -- "$archive"' EXIT
python3 tools/build_zipapp.py src "$archive"
install -m644 "$archive" "$data/kde-dusk/editor.pyz"
rm -f -- "$data/kde-dusk/pending.pyz"
cat > "$HOME/.local/bin/dusk-settings" <<'SCRIPT'
#!/bin/sh
export PYTHONPATH="${XDG_DATA_HOME:-$HOME/.local/share}/kde-dusk/editor.pyz${PYTHONPATH:+:$PYTHONPATH}"
if [ "${1:-}" = "--rollback" ]; then exec python3 -m panel_sync.updates rollback; fi
python3 -m panel_sync.updates activate || echo "Could not activate update" >&2
exec python3 -m panel_sync.settings "$@"
SCRIPT
chmod +x "$HOME/.local/bin/dusk-settings"
cat > "$data/applications/kde-dusk.desktop" <<EOF2
[Desktop Entry]
Name=Dusk Settings
Comment=Configure Plasma panels, tasks and colours
Type=Application
Exec="$HOME/.local/bin/dusk-settings"
Icon=preferences-desktop-theme
Categories=Settings;DesktopSettings;
Terminal=false
EOF2
echo "Installed Dusk Settings for this user."
