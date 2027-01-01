# Shared panel-sync command and unit ownership. Source from the repository root.
# Never execute an existing command to determine its provider.
bin="$HOME/.local/bin"
case "${XDG_DATA_HOME:-}" in
    /*) data="$XDG_DATA_HOME";;
    *) data="$HOME/.local/share";;
esac
case "${XDG_CONFIG_HOME:-}" in
    /*) config="$XDG_CONFIG_HOME";;
    *) config="$HOME/.config";;
esac
root="$data/kde-dusk/native"
units="$HOME/.local/share/systemd/user"
sync_command="$bin/panel-sync"
sync_unit="$units/panel-sync.service"

exists() { [ -e "$1" ] || [ -L "$1" ]; }

dusk_link() {
    [ -L "$1" ] && [ "$(readlink "$1")" = "$root/current/$2" ]
}

panel_sync_ownership() {
    command_owner=absent
    unit_owner=absent
    if exists "$sync_command"; then
        if dusk_link "$sync_command" panel-sync; then command_owner=dusk
        else command_owner=unknown; fi
    fi
    if exists "$sync_unit"; then
        unit_owner=unknown
        if [ ! -L "$sync_unit" ] && [ -f "$sync_unit" ]; then
            if cmp -s systemd/panel-sync.service "$sync_unit"; then unit_owner=dusk
            elif [ "$command_owner" = dusk ] &&
                tail -n +2 systemd/panel-sync.service | cmp -s - "$sync_unit"; then
                unit_owner=dusk
            fi
        fi
    fi
    # An effective custom service or drop-in cannot be safely claimed.
    for location in "$config/systemd/user" "$HOME/.config/systemd/user" "$data/systemd/user"; do
        if [ "$location" != "$units" ] && exists "$location/panel-sync.service"; then
            unit_owner=unknown
        fi
        if exists "$location/panel-sync.service.d"; then unit_owner=unknown; fi
    done
    if exists "$units/panel-sync.service.d"; then unit_owner=unknown; fi
    [ "$command_owner" != unknown ] && [ "$unit_owner" != unknown ]
}

require_panel_sync_ownership() {
    if ! panel_sync_ownership; then
        echo "Cannot claim panel-sync: another or unrecognized provider owns its command/unit. Uninstall the existing provider using its updated uninstaller first." >&2
        exit 1
    fi
}

dusk_desktop_entry() {
    cat <<ENTRY
[Desktop Entry]
Name=Dusk Settings
Comment=Configure Plasma panels and desktop settings
Type=Application
Exec="$bin/dusk-settings"
Icon=preferences-desktop-theme
Categories=Settings;DesktopSettings;
Terminal=false
ENTRY
}
