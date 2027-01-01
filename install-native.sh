#!/bin/sh
# Install Dusk locally. Starting sync on a fresh machine requires --sync.
set -eu
cd "$(dirname "$0")"
. ./panel-sync-ownership.sh
require_panel_sync_ownership
case "${1:-}" in ""|--sync|--no-start) ;; *) echo "Usage: ./install-native.sh [--sync|--no-start]" >&2; exit 2;; esac
if [ "${1:-}" = --sync ]; then
    command -v kscreen-doctor >/dev/null
fi
cargo build --manifest-path native/Cargo.toml --release --locked
out="${CARGO_TARGET_DIR:-native/target}/release"
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software "$out/dusk-native" --smoke
require_panel_sync_ownership
mkdir -p "$bin" "$root" "$units" "$data/applications"
build=$(mktemp -d "$root/build-XXXXXXXX")
install -m755 "$out/dusk-native" "$out/panel-sync" "$build/"
if [ -L "$root/current" ]; then
    ln -sfn "$(readlink "$root/current")" "$root/previous"
fi
ln -s "$(basename "$build")" "$root/.new-$$"
mv -Tf "$root/.new-$$" "$root/current"
for item in dusk-settings dusk-native panel-sync; do
    target=dusk-native
    if [ "$item" = panel-sync ]; then target=panel-sync; fi
    if [ -f "$bin/$item" ] && [ ! -L "$bin/$item" ]; then
        cp -p "$bin/$item" "$build/$item.original"
    fi
    ln -s "$root/current/$target" "$bin/.$item-$$"
    mv -Tf "$bin/.$item-$$" "$bin/$item"
done
install -m644 systemd/panel-sync.service "$units/panel-sync.service"
rm -f -- "$data/applications/kde-dusk-native.desktop"
dusk_desktop_entry >"$data/applications/kde-dusk.desktop"
if [ "${1:-}" != --no-start ]; then
    if systemctl --user daemon-reload; then
        if [ "${1:-}" = --sync ]; then
            systemctl --user enable panel-sync.service
            systemctl --user restart panel-sync.service
        else
            systemctl --user try-restart panel-sync.service
        fi
    elif [ "${1:-}" = --sync ]; then
        echo "No systemd user session available" >&2; exit 1
    fi
fi
echo "Installed Dusk Settings and native panel-sync in $bin"
