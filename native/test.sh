#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export HOME="$tmp/home" QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software
export XDG_CONFIG_HOME="$HOME/.config" XDG_DATA_HOME="$HOME/.local/share"
export DBUS_SESSION_BUS_ADDRESS="unix:path=$tmp/no-session"
mkdir -p "$XDG_CONFIG_HOME/kde-dusk" "$tmp/bin"
cargo test --manifest-path native/Cargo.toml --locked
echo '{"pins":["preferred://browser"],"desktopChanges":{"AnimationDurationFactor":1.0},"zones":[["launcher","tasks"],["clock"],["tray"]]}' > "$XDG_CONFIG_HOME/kde-dusk/profile.json"
./install-native.sh --no-start
export PATH="$tmp/bin:$HOME/.local/bin:$PATH"
cat >"$tmp/bin/kscreen-doctor" <<'DOCTOR'
#!/bin/sh
echo '{"outputs":[{"name":"DP-1","id":1,"priority":1,"enabled":true,"connected":true,"scale":1.4,"pos":{"x":0,"y":0},"currentModeId":"1","modes":[{"id":"1","size":{"width":3840,"height":2160}}]}]}'
DOCTOR
cat >"$tmp/bin/qdbus6" <<'DBUS'
#!/bin/sh
case "$4" in
    *'function readTree'*) cat "$HOME/panels";echo read >>"$HOME/calls";;
    *'var geometry'*) echo '[{"screen":0,"x":0,"y":0,"width":2743,"height":1543}]';;
    'var profile='*) echo write >> "$HOME/writes";;
    *) exit 1;;
esac
DBUS
chmod +x "$tmp/bin/"*
echo '[{"id":8,"screen":0,"properties":{},"widgets":[]}]' > "$HOME/panels"
panel-sync check | grep 2469
panel-sync once
if panel-sync apply; then echo "expected verification failure" >&2;exit 1;fi
test "$(wc -l < "$HOME/writes")" = 2
: > "$HOME/calls"
panel-sync watch &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; rm -rf -- "$tmp"' EXIT
sleep 1
touch "$XDG_CONFIG_HOME/unrelated"
sleep 1
test "$(wc -l < "$HOME/calls")" = 1
for i in 1 2 3; do touch "$XDG_CONFIG_HOME/plasma-org.kde.plasma.desktop-appletsrc"; done
sleep 1
test "$(wc -l < "$HOME/calls")" = 2
grep VmRSS /proc/$pid/status
kill "$pid"
trap 'rm -rf -- "$tmp"' EXIT
echo '{"op":"screens"}' | dusk-settings --action | grep DP-1
echo '{"op":"check","profile":{"pins":["preferred://browser"],"desktopChanges":{"AnimationDurationFactor":1},"zones":[["launcher","tasks"],["clock"],["tray"]]}}' | dusk-settings --action | grep 2469
