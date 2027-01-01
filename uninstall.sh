#!/bin/sh
set -eu
cd "$(dirname "$0")"
. ./panel-sync-ownership.sh
result=0
if panel_sync_ownership; then
    if [ "$unit_owner" = dusk ]; then
        systemctl --user disable --now panel-sync.service 2>/dev/null || true
        rm -f -- "$sync_unit"
        systemctl --user daemon-reload 2>/dev/null || true
    fi
    if [ "$command_owner" = dusk ]; then rm -f -- "$sync_command"; fi
else
    echo "Another or unrecognized provider owns panel-sync; command and service left untouched." >&2
    result=1
fi
for name in dusk-settings dusk-native; do
    file="$bin/$name"
    if dusk_link "$file" dusk-native; then rm -f -- "$file"; fi
done
desktop="$data/applications/kde-dusk.desktop"
if [ -f "$desktop" ] && [ ! -L "$desktop" ] &&
    dusk_desktop_entry | cmp -s - "$desktop"; then rm -f -- "$desktop"; fi
echo "Owned Dusk launchers removed. Profiles, snapshots, backups and builds are retained."
exit "$result"
