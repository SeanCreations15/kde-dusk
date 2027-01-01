#!/bin/sh
# Exercise the real entrypoints with disposable homes and no actual build/service.
set -eu
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT HUP INT TERM
mkdir -p "$tmp/stubs" "$tmp/target/release"
export CARGO_TARGET_DIR="$tmp/target" CALLS="$tmp/calls"
cat >"$tmp/stubs/cargo" <<'STUB'
#!/bin/sh
echo build >>"$CALLS"
STUB
cat >"$tmp/stubs/systemctl" <<'STUB'
#!/bin/sh
echo "systemctl $*" >>"$CALLS"
STUB
cat >"$tmp/target/release/dusk-native" <<'STUB'
#!/bin/sh
test "$1" = --smoke
STUB
cp "$tmp/target/release/dusk-native" "$tmp/target/release/panel-sync"
chmod +x "$tmp/stubs/"* "$tmp/target/release/"*
export PATH="$tmp/stubs:$PATH"
legacy="$tmp/legacy.service"
tail -n +2 systemd/panel-sync.service >"$legacy"
new_home() {
    export HOME="$tmp/$1"
    export XDG_CONFIG_HOME="$HOME/.config" XDG_DATA_HOME="$HOME/.local/share"
    b="$HOME/.local/bin"; u="$HOME/.local/share/systemd/user/panel-sync.service"
    r="$XDG_DATA_HOME/kde-dusk/native"
    mkdir -p "$b" "$(dirname "$u")" "$HOME/.local/state/panel-sync"
    echo recovery >"$HOME/.local/state/panel-sync/snapshot"
    : >"$CALLS"
}
retained() { test "$(cat "$HOME/.local/state/panel-sync/snapshot")" = recovery; }
own_command() { ln -s "$r/current/panel-sync" "$b/panel-sync"; }
marked() { cp systemd/panel-sync.service "$u"; }
foreign_unit() {
    { printf '# panel-sync-provider: plasma-multi-monitor-panels\n'; cat "$legacy"; } >"$u"
}
foreign_command() {
    # Foreign command is never executed. Actual standalone installed command is regular zipapp.
    printf '#!/bin/sh\nexit 99\n' >"$b/panel-sync"; chmod +x "$b/panel-sync"
}
blocked() {
    if ./install.sh --no-start; then echo 'unexpected install success' >&2; exit 1; fi
    test ! -s "$CALLS"
    if ./uninstall.sh; then echo 'unexpected uninstall success' >&2; exit 1; fi
    test ! -s "$CALLS"; retained
}

# Fresh install and upgrade including both aliases; no-start calls no systemctl.
new_home fresh
./install.sh --no-start
test "$(readlink "$b/panel-sync")" = "$r/current/panel-sync"
cmp -s "$u" systemd/panel-sync.service
test "$(cat "$CALLS")" = build
: >"$CALLS"
./install-settings.sh --no-start
test "$(cat "$CALLS")" = build
: >"$CALLS"
./uninstall.sh
test ! -e "$b/panel-sync" && test ! -L "$b/panel-sync" && test ! -e "$u"
grep -q 'disable --now panel-sync.service' "$CALLS"; retained

new_home legacy
own_command; cp "$legacy" "$u"
./install-native.sh --no-start
cmp -s "$u" systemd/panel-sync.service
./uninstall.sh; retained

new_home foreign
foreign_command; foreign_unit
cp "$b/panel-sync" "$tmp/before-command"; cp "$u" "$tmp/before-unit"
blocked
cmp -s "$b/panel-sync" "$tmp/before-command"; cmp -s "$u" "$tmp/before-unit"

new_home mixed
own_command; foreign_unit
ln -s "$r/current/dusk-native" "$b/dusk-settings"
blocked
test -L "$b/panel-sync" && test ! -L "$b/dusk-settings"; cmp -s "$u" "$tmp/before-unit"

new_home mixed2
foreign_command; marked
blocked
cmp -s "$b/panel-sync" "$tmp/before-command"; cmp -s "$u" systemd/panel-sync.service

new_home unknown
printf custom >"$u"; own_command
blocked; test "$(cat "$u")" = custom; test -L "$b/panel-sync"

new_home foreignlink
ln -s "$HOME/unknown" "$b/panel-sync"; marked
blocked; test "$(readlink "$b/panel-sync")" = "$HOME/unknown"

new_home unitlink
own_command; ln -s "$legacy" "$u"
blocked; test -L "$u"

new_home customdropin
own_command; marked; mkdir "$u.d"; printf custom >"$u.d/override.conf"
blocked; test -f "$u.d/override.conf"

new_home customoverride
own_command; marked
mkdir -p "$XDG_CONFIG_HOME/systemd/user"; cp "$legacy" "$XDG_CONFIG_HOME/systemd/user/panel-sync.service"
blocked

new_home orphancommand
own_command; ./uninstall.sh; test ! -L "$b/panel-sync"; test ! -s "$CALLS"; retained

new_home orphanunit
marked; ./uninstall.sh; test ! -e "$u"; grep -q 'disable --now panel-sync.service' "$CALLS"; retained

new_home orphanlegacyunit
cp "$legacy" "$u"; blocked; cmp -s "$legacy" "$u"

new_home absent
./uninstall.sh; test ! -s "$CALLS"; retained

echo 'Dusk ownership entrypoint tests passed.'
