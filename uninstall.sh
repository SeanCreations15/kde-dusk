#!/bin/sh
set -eu
systemctl --user disable --now panel-sync.service 2>/dev/null || true
data="${XDG_DATA_HOME:-$HOME/.local/share}"
for name in dusk-settings dusk-native panel-sync; do
    file="$HOME/.local/bin/$name"
    case "$(readlink "$file" || true)" in
        "$data/kde-dusk/native/current/"*) rm -f -- "$file";;
    esac
done
rm -f -- "$HOME/.local/share/systemd/user/panel-sync.service" "$data/applications/kde-dusk.desktop"
systemctl --user daemon-reload 2>/dev/null || true
echo "Launchers and service removed. Profiles, snapshots and builds are retained."
