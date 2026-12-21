# Dusk Native Preview

This opt-in build adds a Rust watcher and a Rust editor with a small Qt bridge and a Kirigami interface. The full editor and the Python sync transaction engine remain installed. The preview shares your Dusk profile. Close the other editor before saving.

## Install on CachyOS

Use a current Plasma 6 session with Python, PySide6, Rust 1.75 or newer, a C++17 compiler, pkg-config, Qt 6 Base and Declarative development files, and Kirigami. From the repository root run

```sh
sudo pacman -S --needed rust gcc pkgconf qt6-base qt6-declarative kirigami pyside6
./install-native.sh
```

This rebuilds the full editor from the checkout. If panel-sync is already installed, it also selects the Rust supervisor for that user service and restarts it only if already running. A fresh install leaves panel sync off. For synchronisation follow the [panel backup and installation guide](../DUSK.md) first, then rerun the native installer. Running the service can replace panel layouts.

Open **Dusk Native Preview** from the applications menu. Edit panel and widget properties, then save the shared profile. Check panels performs a dry run. Apply panels replaces widgets on all connected panels after confirmation. Use Full editor for drag and drop, monitor previews, desktop controls, colour activation, recovery and updates. The GitHub updater covers the full editor only. Rebuild the native components with the installer after updating your checkout.

## Resource use

The Linux watcher listens to inotify, batches writes over 500 ms and runs a reconciliation every five minutes to catch missed changes. It launches the existing panel-sync once command at startup and on demand. Failures back off up to five minutes. Python still runs transiently during sync and profile validation. The native editor loads Qt only while open. No live multi-monitor performance measurements are available yet.

## Return to the standard build

Run the following to remove only the native preview and switch an existing service back. This keeps profiles, backups and the standard editor.

```sh
rm -f "${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/panel-sync.service.d/50-dusk-native.conf"
systemctl --user daemon-reload
systemctl --user try-restart panel-sync.service
rm -f "$HOME/.local/bin/dusk-watch" "$HOME/.local/bin/dusk-native"
rm -f "${XDG_DATA_HOME:-$HOME/.local/share}/applications/kde-dusk-native.desktop"
```

Run `./native/test.sh` to exercise the watcher and profile handoff in a temporary home with a simulated sync worker.
