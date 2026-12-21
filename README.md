# Dusk for KDE Plasma

Dusk configures standard Plasma 6 panels and desktop settings. Arrange widgets, share pinned apps across displays and keep running windows local to each screen. The default is a floating, translucent top panel with a centred clock and a muted blue-grey palette.

![Dusk Settings with the Panel page open](docs/native.png)

## Install on CachyOS

Dusk uses Rust, Qt 6 and Kirigami. You can build and run it without Python or PySide6. Use a regular user account inside Plasma 6.3 or newer.

```sh
sudo pacman -S --needed git rust gcc pkgconf qt6-base qt6-declarative kirigami curl
git clone https://github.com/SeanCreations15/kde-dusk.git
cd kde-dusk
./install.sh --no-start
```

Open **Dusk Settings** from your application menu or run `~/.local/bin/dusk-settings`. The installer builds two user-local binaries. It does not apply a theme or start panel synchronisation with this option.

### Upgrading from the Python edition

Close all Dusk editors. From your existing checkout run `git pull --ff-only` and `./install.sh`. The installer switches the launchers and restarts an already running panel service. Your saved profile, snapshots and monitor configuration stay in place. The old editor cannot install native binaries through its updater. Run this upgrade once, then use **Updates** in the native editor.

## Before changing panels

**Back up your Plasma configuration.** Applying a layout replaces widgets across connected displays. Enabling sync can replace secondary panels immediately. For a complete fallback, sign out of Plasma and copy `~/.config/plasma-org.kde.plasma.desktop-appletsrc` and `~/.config/plasmashellrc` from a text console. Keep the copies private.

Start with one panel per active display. To let Dusk create missing panels and keep them synchronised, start with a populated primary panel and run these commands after installation.

```sh
~/.local/bin/panel-sync once --dry-run
systemctl --user daemon-reload
systemctl --user enable --now panel-sync.service
```

The service uses the primary panel initially. An edit on an individual monitor becomes the source for the others. Conflicting simultaneous edits favour the primary. Dusk requires extended displays and refuses ambiguous monitor mappings. Stop the service with `systemctl --user disable --now panel-sync.service`.

## Customise your desktop

- **Layouts** offers six starting points. Layout changes keep your colours, pinned apps and desktop choices.
- **Positions** lets you drag widgets between three zones or move them with buttons. Flexible Plasma spacers separate groups. The preview illustrates placement and actual pixel widths appear above it. The window manager controls the final spacing.
- **Pinned apps** lets you load the primary list, reorder apps or keep the existing list. File URLs and activity-specific launchers cannot be imported as editable pins.
- **Auto** follows the detected scale. Clear it to simulate another percentage for the selected monitor. Overrides last for this session only. Applying always uses actual display geometry.
- **Save profile** writes `~/.config/kde-dusk/profile.json`. **Check panels** checks the configuration without writing to Plasma. **Apply panels** asks for confirmation. Keep only trusted snapshots.
- **Colours** builds a local scheme from Breeze Dark. Return to the previous scheme in KDE System Settings. For glass effects, use a translucent Plasma style and enable blur in KWin.
- **Desktop settings** are opt-in. Select individual rows, review the before and after values, then confirm. Some settings require signing in again. Your installed Plasma version and plugins determine which effects are available.
- **KDE modules** opens local system settings pages. KDE manages changes made there.

## Updates and recovery

**Updates** checks GitHub for native Linux x86-64 releases. Optional daily checks run on launch. Dusk verifies the two assets against GitHub's SHA-256 digests and checks that the downloaded editor can start before switching both launchers. This relies on GitHub and the repository maintainers. Reopen Settings and restart the user service to load updated binaries. **Previous build** selects the previous installed native pair and disables automatic checks. Rebuild from source for other architectures.

**Recovery** can restore compatible snapshots from `~/.local/state/panel-sync/dusk` and desktop backups from `~/.local/state/panel-sync/workspace`. Panel IDs must still match. Automatic sync keeps ten recent snapshots in `~/.local/state/panel-sync/auto`. If Plasma cannot restore everything, stop the service and restore your offline backups while signed out.

Run `./uninstall.sh` to remove the launchers and user service. It retains settings, backups and downloaded builds.

Dusk is an independent project based on [Plasma Multi-Monitor Panels](https://github.com/SeanCreations15/plasma-multi-monitor-panels). See [LICENSE](LICENSE) and [COPYRIGHT.md](COPYRIGHT.md). The previous Python implementation is archived under `legacy/` for compatibility checks.
