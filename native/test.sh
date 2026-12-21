#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
if [ "${1:-}" != isolated ]; then exec dbus-run-session -- ./native/test.sh isolated; fi
export CARGO_HOME="${CARGO_HOME:-$HOME/.cargo}"
export RUSTUP_HOME="${RUSTUP_HOME:-$HOME/.rustup}"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export HOME="$tmp/home" QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software
export XDG_CONFIG_HOME="$HOME/.config" XDG_DATA_HOME="$HOME/.local/share"
export CARGO_HOME

mkdir -p "$XDG_CONFIG_HOME/kde-dusk" "$tmp/bin"
cargo test --manifest-path native/Cargo.toml --locked
echo '{"pins":["preferred://browser"],"desktopChanges":{"AnimationDurationFactor":1.0},"zones":[["launcher","tasks"],["clock"],["tray"]]}' > "$XDG_CONFIG_HOME/kde-dusk/profile.json"
./install-native.sh --no-start
export PATH="$tmp/bin:$HOME/.local/bin:$PATH"
cat >"$tmp/bin/kscreen-doctor" <<'DOCTOR'
#!/bin/sh
echo '{"outputs":[{"name":"DP-1","id":1,"priority":1,"enabled":true,"connected":true,"scale":1.4,"pos":{"x":0,"y":0},"currentModeId":"1","modes":[{"id":"1","size":{"width":3840,"height":2160}}]}]}'
DOCTOR
chmod +x "$tmp/bin/kscreen-doctor"
cargo build --locked --manifest-path native/Cargo.toml --example mock
native/target/debug/examples/mock &
mock=$!
trap 'kill "$mock" 2>/dev/null || true; rm -rf -- "$tmp"' EXIT
for i in $(seq 1 50); do [ -e "$HOME/ready" ] && break; sleep .1; done
test -e "$HOME/ready"
echo '[{"id":8,"screen":0,"properties":{},"widgets":[]}]' > "$HOME/panels"
panel-sync check | grep 2469
panel-sync once
if panel-sync apply; then echo "expected verification failure" >&2;exit 1;fi
test "$(grep -c write "$HOME/calls")" = 2
touch "$HOME/accept"
panel-sync apply
grep -q preferred://browser "$HOME/panels"
panel-sync restore "$(ls "$HOME/.local/state/panel-sync/dusk/"*.json |head -1)"
: > "$HOME/calls"
panel-sync watch &
pid=$!
trap 'kill "$pid" "$mock" 2>/dev/null || true; rm -rf -- "$tmp"' EXIT
sleep 1
touch "$XDG_CONFIG_HOME/unrelated"
sleep 1
test "$(wc -l < "$HOME/calls")" = 1
for i in 1 2 3; do touch "$XDG_CONFIG_HOME/plasma-org.kde.plasma.desktop-appletsrc"; done
sleep 1
test "$(wc -l < "$HOME/calls")" = 2
grep VmRSS /proc/$pid/status
kill "$pid"
trap 'kill "$mock" 2>/dev/null || true; rm -rf -- "$tmp"' EXIT
echo '{"op":"screens"}' | dusk-settings --action | grep DP-1
echo '{"op":"check","profile":{"pins":["preferred://browser"],"desktopChanges":{"AnimationDurationFactor":1},"zones":[["launcher","tasks"],["clock"],["tray"]]}}' | dusk-settings --action | grep 2469
