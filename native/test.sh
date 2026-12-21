#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export HOME="$tmp/home" QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software
export XDG_CONFIG_HOME="$HOME/.config" XDG_DATA_HOME="$HOME/.local/share"
mkdir -p "$XDG_CONFIG_HOME/kde-dusk" "$tmp/project"
cp -r src tools native install-settings.sh "$tmp/project/"
cd "$tmp/project"
mkdir -p "$HOME/.local/bin" "$XDG_DATA_HOME/kde-dusk"
python3 tools/build_zipapp.py src "$XDG_DATA_HOME/kde-dusk/editor.pyz"
rustc --edition=2021 --test native/watch.rs -o "$tmp/watch-tests"
"$tmp/watch-tests"
rustc --edition=2021 -O -C strip=symbols native/watch.rs -o "$HOME/.local/bin/dusk-watch"
cat > "$HOME/.local/bin/panel-sync" <<'WORKER'
#!/bin/sh
echo "$@" >> "$HOME/calls"
WORKER
chmod +x "$HOME/.local/bin/panel-sync"
"$HOME/.local/bin/dusk-watch" &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; rm -rf -- "$tmp"' EXIT
sleep 1
touch "$XDG_CONFIG_HOME/unrelated"
sleep 1
test "$(cat "$HOME/calls")" = once
for i in 1 2 3; do touch "$XDG_CONFIG_HOME/plasma-org.kde.plasma.desktop-appletsrc"; done
sleep 1
test "$(wc -l < "$HOME/calls")" = 2
grep VmRSS /proc/$pid/status
kill "$pid"
trap 'rm -rf -- "$tmp"' EXIT
echo '{"pins":["preferred://browser"],"desktopChanges":{"AnimationDurationFactor":1.0},"zones":[["launcher","tasks"],["clock"],["tray"]]}' > "$XDG_CONFIG_HOME/kde-dusk/profile.json"
# Inject edits into a disposable test build only.
sed -i '/id: win$/a\    Component.onCompleted: Qt.callLater(function(){update("height",51);update("clock","Right");persist();if(!saved)Qt.exit(2)})' native/Main.qml
./native/build.sh "$tmp/out"
"$tmp/out/dusk-native" --smoke
PYTHONPATH=src python3 - <<'PY'
from panel_sync.options import validate
from pathlib import Path
import json
data=validate(json.loads((Path.home()/".config/kde-dusk/profile.json").read_text()))
assert data["height"]==51 and data["zones"][2]==["tray","clock"]
assert data["pins"]==["preferred://browser"]
assert data["desktopChanges"]=={"AnimationDurationFactor":1.0}
PY
