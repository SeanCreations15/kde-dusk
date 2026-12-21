#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
out=$(realpath -m "$1")
mkdir -p "$out"
PYTHONPATH=src python3 - <<'PY' > "$out/schema.json"
import json
from panel_sync.options import PAGES,DEFAULT
print(json.dumps(dict(defaults=DEFAULT,categories=list(PAGES),pages=PAGES,widgets=[x[0] for x in PAGES["Widgets"]])))
PY
sed '/^#include_placeholder/{
r native/Main.qml
d
}' native/qt.cpp > "$out/qt.cpp"
c++ -std=c++17 -fPIC -Os $(pkg-config --cflags Qt6Gui Qt6Qml) -c "$out/qt.cpp" -o "$out/qt.o"
DUSK_SCHEMA="$out/schema.json" rustc --edition=2021 -O -C strip=symbols native/editor.rs -C link-arg="$out/qt.o" -C link-args="$(pkg-config --libs Qt6Gui Qt6Qml) -lstdc++" -o "$out/dusk-native"
