# Dusk for KDE Plasma

Dusk is a desktop customisation app for **KDE Plasma 6**. Use it to arrange standard Plasma widgets, save panel layouts and fine-tune how windows behave. An optional background service keeps panels in sync across monitors.

For example, a laptop and an external display can share the same pinned apps while each taskbar shows only the windows on its own screen. Set the panel width to 90% and Dusk calculates the size separately for each display, even when their resolutions and scaling differ.

![Dusk Settings showing a panel preview with a launcher and tasks on the left, a centred clock and the system tray on the right](docs/native.png)

[Install](#install) · [Try a layout](#try-a-layout) · [Sync monitors](#sync-panels-across-monitors) · [Restore settings](#restore-settings) · [Report an issue](https://github.com/SeanCreations15/kde-dusk/issues)

## What can Dusk change?

| Area | Options |
| --- | --- |
| Panels | Start from six layouts. Adjust the screen edge, width, height, alignment, transparency and visibility. |
| Widgets | Drag widgets between left, centre and right zones. Reorder pinned apps, customise the clock or add media controls. |
| Appearance | Choose a palette or edit individual colours. Adjust blur, animation speed and inactive window dimming. |
| Window management | Set focus behaviour, snapping distances, screen edge actions and window borders. |
| Everyday tools | Configure notifications, KRunner and clipboard history. Open other installed KDE settings modules from Dusk. |

The editor works on a single screen without the sync service. Panel layouts, colour schemes and desktop settings each have their own apply controls.

## Install

Dusk targets Linux desktops running **Plasma 6.3 or newer**. The editor uses Qt 6 and Kirigami. Panel operations require KScreen (`kscreen-doctor`), and desktop settings use KDE’s `kreadconfig6` and `kwriteconfig6` tools. Automatic panel sync requires a systemd user session. Native builds link the system libdbus library so D-Bus security updates are provided by your distribution; keep it up to date.

### Arch Linux and CachyOS

Install the build dependencies and update tools with pacman.

```sh
sudo pacman -S --needed git rust gcc pkgconf dbus qt6-base qt6-declarative kirigami curl
```

On other distributions, install Git, Rust with Cargo, a C++17 compiler, pkg-config, D-Bus development files (for example `libdbus-1-dev` on Debian/Ubuntu or `dbus-devel` on Fedora), Qt 6 Base and Declarative development packages, Kirigami and curl. Package names vary by distribution.

### Build and launch

Run these commands as your regular desktop user.

```sh
git clone https://github.com/SeanCreations15/kde-dusk.git
cd kde-dusk
./install.sh --no-start
```

Dusk and [Plasma Multi-Monitor Panels](https://github.com/SeanCreations15/plasma-multi-monitor-panels) use the same `~/.local/bin/panel-sync` command and user service. Only one provider can own them at a time, including with `--no-start`. If another installation owns them, first run that project's **updated** uninstaller, then install Dusk. Do not use older uninstaller scripts: they may remove the other provider's service or shared recovery data. An unrecognized, customized or mixed installation is left untouched; inspect it before attempting a migration.

Open **Dusk Settings** from the application menu or run `~/.local/bin/dusk-settings`. The installer builds Dusk for your account and leaves panel sync stopped on a fresh install. Opening the editor leaves your Plasma layout unchanged.

## Try a layout

1. Open **Layouts** and choose a starting point. The default Dusk layout has a floating top panel with a centred clock.
2. Open **Positions** and drag a widget to a highlighted drop zone. Use **Pinned apps** to arrange individual launchers within the task manager.
3. Select a monitor to preview its panel. **Auto** uses the detected scale. Turn it off to try another percentage without changing KDE’s display settings.
4. Select **Save profile**, then **Check panels**. This shows the planned changes without applying them. Use **Export** to keep a separate copy of a favourite layout.

> [!WARNING]
> **Apply panels** can replace widgets and pinned apps on every connected display. Enabling sync can also overwrite secondary panels immediately. Before either step, [back up your Plasma configuration](#back-up-plasma).

To use the layout once, make sure each active display has one panel, then select **Apply panels** and review the confirmation. Plasma controls the final widget spacing. If a screen has no panel, the optional sync service can create one.

To change desktop behaviour separately, select the settings to include on pages such as **Window focus** or **Effects**, then choose **Review desktop**. Dusk shows the old and new values before writing them. Some effects depend on installed KWin plugins or require signing in again.

## Sync panels across monitors

Use sync when the same layout should follow you across extended displays. Leave it off if you prefer different panels on each screen. Mirrored displays and multiple panels on a single screen are unsupported.

Start with a populated panel on the primary display. Preview which panels Dusk would update or create.

```sh
~/.local/bin/panel-sync once --dry-run
```

If the plan looks right, enable the service. It starts immediately and runs at future sign-ins.

```sh
systemctl --user daemon-reload
systemctl --user enable --now panel-sync.service
```

The primary panel supplies the initial layout. After that, editing a synced panel on any screen updates the others. If two screens receive conflicting edits at the same time, the primary panel takes priority.

To stop syncing and keep the current panels, run `systemctl --user disable --now panel-sync.service`.

## Back up Plasma

For a complete fallback, sign out of Plasma and copy both files from a text console to a safe location before applying a layout or enabling sync.

- `~/.config/plasma-org.kde.plasma.desktop-appletsrc`
- `~/.config/plasmashellrc`

Dusk also saves snapshots before making changes. Exported profiles contain Dusk preferences, so they cannot recover every setting from an existing Plasma desktop.

## Restore settings

Stop panel sync before restoring a layout. In **Recovery**, choose a trusted panel snapshot or review a desktop settings backup. Panel snapshots require matching panel IDs.

| Saved data | Default location |
| --- | --- |
| Current Dusk profile | `~/.config/kde-dusk/profile.json` |
| Panel snapshots | `~/.local/state/panel-sync/dusk/` |
| Ten most recent automatic sync snapshots | `~/.local/state/panel-sync/auto/` |
| Desktop settings backups | `~/.local/state/panel-sync/workspace/` |

If the panel IDs have changed or a snapshot cannot recover a widget, sign out of Plasma and restore both offline copies to their original locations. To undo a colour scheme, select the previous scheme in KDE System Settings.

## Update or uninstall

**Updates** checks [GitHub Releases](https://github.com/SeanCreations15/kde-dusk/releases) for native Linux x86-64 builds. Automatic checks are optional and run at most once a day when the editor opens. Dusk checks both downloads against GitHub’s SHA-256 digests before switching builds.

Reopen Dusk Settings after an update. If Dusk owns panel-sync and its service is running, restart it with `systemctl --user restart panel-sync.service`. **Previous build** switches back to the previous native installation and disables automatic checks. These in-app updates only switch Dusk's private build; they do not install or claim the shared panel-sync command or service.

<details>
<summary>Update from source</summary>

Close Dusk Settings and install the [build dependencies](#install). From the cloned repository, run the following commands.

```sh
git pull --ff-only
./install.sh
```

This preserves saved profiles and snapshots and restarts the sync service if it was running. On architectures other than x86-64, use the same steps for future updates.

</details>

To uninstall, run `./uninstall.sh` from the cloned repository. It removes owned Dusk launchers and stops/removes the panel-sync service only when its installed command and unit prove Dusk ownership. If the shared pair belongs to another provider, is customized or cannot be identified, the shared files and service are left untouched. A missing command or service can be cleaned up when the remaining installed file proves Dusk ownership. Older unmarked units are recognized only with Dusk's exact command link. Profiles, backups, saved state, downloaded builds and changes already applied to Plasma remain in place, including during migration.

## Project information

Dusk is an independent community project based on [Plasma Multi-Monitor Panels](https://github.com/SeanCreations15/plasma-multi-monitor-panels).

[Contributing](CONTRIBUTING.md) · [Architecture and tests](native/README.md) · [Licence](LICENSE) · [Copyright](COPYRIGHT.md)
