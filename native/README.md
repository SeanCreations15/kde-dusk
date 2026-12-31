# Native implementation

Use the [installation guide](../README.md) for normal use. The Rust crate builds the panel service and editor together. Qt is linked only into the editor. The watcher uses Linux inotify, a 500 ms debounce and a five-minute reconciliation interval. It starts a short-lived native worker for each transaction. The worker links the system libdbus rather than embedding an old D-Bus implementation (install your distribution's D-Bus development package to build) and uses the session bus to call Plasma and uses kscreen-doctor to map active displays.

The editor embeds the QML and settings schema. Rust owns validation, atomic profile storage, KDE configuration commands and updates. The C++ adapter connects the Qt event loop and property map. Plasma evaluates the JavaScript files through its desktop scripting API.

Run `cargo test --locked --manifest-path native/Cargo.toml` for unit tests and `./native/test.sh` for the isolated installation and service test. The latter needs dbus-run-session. It uses a disposable home directory and a mock Plasma service on its own D-Bus session. Live Plasma testing remains important for visual layout, scaling, hotplug and compositor performance.
