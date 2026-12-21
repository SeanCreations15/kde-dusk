#!/bin/sh
# Install the opt-in native preview. Never start a new panel service implicitly.
set -eu
cd "$(dirname "$0")"
build=$(mktemp -d)
trap 'rm -rf -- "$build"' EXIT
rustc --edition=2021 -O -C strip=symbols native/watch.rs -o "$build/dusk-watch"
./native/build.sh "$build"
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software "$build/dusk-native" --smoke
./install-settings.sh
install -m755 "$build/dusk-native" "$HOME/.local/bin/dusk-native"
install -m755 "$build/dusk-watch" "$HOME/.local/bin/dusk-watch"
data="${XDG_DATA_HOME:-$HOME/.local/share}"
sed 's/Name=Dusk Settings/Name=Dusk Native Preview/;s@/bin/dusk-settings@/bin/dusk-native@' "$data/applications/kde-dusk.desktop" > "$data/applications/kde-dusk-native.desktop"
if [ -x "$HOME/.local/bin/panel-sync" ] && [ -f "$HOME/.local/share/systemd/user/panel-sync.service" ]; then
    dir="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/panel-sync.service.d"
    mkdir -p "$dir"
    printf '%s\n' '[Service]' 'ExecStart=' 'ExecStart=%h/.local/bin/dusk-watch' > "$dir/50-dusk-native.conf"
    systemctl --user daemon-reload
    systemctl --user try-restart panel-sync.service
    echo "Selected Rust watcher for the existing panel service."
else
    echo "Panel sync was not installed. No panel service changed."
fi
