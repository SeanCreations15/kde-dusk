# Dusk for KDE Plasma

A lightweight desktop setup for Plasma 6 with a floating panel, muted blue-grey colours and synchronised launchers across mixed-scale displays.

## Dusk Settings

![Dragging Tasks into the centre zone in Dusk Settings](docs/drag.png)

The optional Qt 6 editor runs on demand. On CachyOS, install PySide6 if needed
with `sudo pacman -S --needed pyside6`. Run `./dusk-settings` from this directory
or use `./install-settings.sh` for a per-user application menu entry. The editor
installer alone does not change panels or start the sync service.

1. Choose a layout, then adjust individual controls. Choosing another layout resets
   panel and widget settings while keeping colours, pins and desktop choices. Reset to Dusk resets the entire draft. Search across pages by name.
2. Select a connected monitor. Auto reads its scale from KDE with Qt as a fallback.
   Untick Auto to preview a different percentage for that screen during this session.
   Retick Auto to follow KDE. Applying panels always uses real display geometry.
3. Save profile writes the editor draft to `~/.config/kde-dusk/profile.json` by default.
   Export JSON for additional named profiles. The draft does not track external edits.
4. Read [the backup instructions](DUSK.md) before installing panel sync or applying.
   The panel tools require a live Plasma 6 session with one panel per active display.
   Check panels performs a dry run. Apply panels changes all screens and takes a
   snapshot. This can remove custom widgets. Recovery accepts trusted snapshots
   with matching panel IDs. Applying and saving are separate.
5. Colours has a separate activation button. It builds a local scheme from Breeze Dark
   and invokes plasma-apply-colorscheme. Select the previous scheme in KDE to undo.
   Plasma style and KWin still determine blur, shadows, corners and margins.
   The editor cannot set those per panel. Widget behaviour depends on Plasma version.

### Arrange the panel

Drag any enabled widget in the preview. Drop over a widget to insert before or after
it, or onto one of the three highlighted targets to append to that zone. Press Esc
to cancel. In **Positions**, use the insertion line for exact order. Select a tile
and click Move here to append it, or use arrow keys to select and Ctrl + arrows
to move. Undo move keeps up to 30 moves in the current layout. Changing visibility
or loading a profile clears the undo history.

**Widgets** offers 18 native widget types, one instance of each. The original
Dusk layout remains the default. Flexible spacers divide the groups. Plasma
determines the final pixel positions and may move the centre group if other
widgets need space. Some applets may require additional Plasma components.
A missing widget can cause verification to fail and trigger a rollback attempt.

**Pinned apps** changes the launcher list inside the task manager. Load primary pins
to edit the current order, or start empty and search installed apps. Drag rows or
use Move up and Move down. Applying an explicit list replaces pins on every active
panel with a task manager. Keep Plasma pins discards the draft list and uses the
primary panel’s pins when available. The preview illustrates up to eight pins.
File URLs and activity-specific launcher IDs cannot be edited. Running windows
are still managed by Plasma and filtered by monitor by default.

### Configure KDE

Dusk has 69 panel, widget and colour settings plus 63 opt-in desktop controls.
Use Window focus, Snap & edges, Decorations, Effects, Notifications and Search &
clipboard to stage KDE changes. The left checkbox selects a setting for the
profile. The control on the right sets its value. Read current page fills unselected
controls from explicit KDE values where available. Unselected choices stay untouched.
Review desktop changes lists old and new values from all selected pages. Applying
a desktop change does not replace panels. Clearing the selection only edits the draft.

The desktop editor uses kreadconfig6 and kwriteconfig6. It checks for competing
edits, saves the affected values under ~/.local/state/panel-sync/workspace,
checks each write and attempts rollback on failure. Recovery can restore a trusted
desktop backup. KWin receives a reconfigure request when Qt D-Bus tools are available.
Some settings need a new session. A successful write does not guarantee that your
Plasma version supports the effect, or that the effect is installed.

**KDE modules** searches locally installed modules using kcmshell6. Double-click a
result to open it in a separate native window. Changes made there use KDE's own
apply controls and are outside Dusk backups and profiles.

### Upgrade

Run ./install-settings.sh again to update an existing editor. No new background
service is installed. Existing Dusk profiles default to the previous arrangement,
inherited pins and no desktop changes. The optional panel-sync installer is
separate. Back up before starting it, as described in [DUSK.md](DUSK.md).

The editor can be removed by deleting the installed files
`~/.local/bin/dusk-settings`, `~/.local/share/applications/kde-dusk.desktop`
and `~/.local/share/kde-dusk/editor.pyz` (adjust data paths for XDG_DATA_HOME).
This leaves the profile, colours and panel service intact.

**Experimental.** The layout has been simulated and still needs live Plasma testing. The installer starts panel synchronisation immediately. Back up your configuration first.

- [Setup and recovery](DUSK.md)
- [Panel sync requirements and service commands](PANEL-SYNC.md)
- Open `preview.html` locally to compare layouts using a browser estimate of the current screen scale (browser zoom can affect it).

This independent community project includes a modified version of [Plasma Multi-Monitor Panels](https://github.com/SeanCreations15/plasma-multi-monitor-panels). See LICENSE and COPYRIGHT.md for attribution and terms.

## Editor updates

Install with ./install-settings.sh and open Updates in the installed Dusk Settings.
Automatic updates are opt-in. Enabling them checks immediately, then at most once
per day when opening the editor. Check and download update runs a manual check.
The updater trusts the public SeanCreations15/kde-dusk repository and GitHub
release metadata. It checks the asset SHA-256 against GitHub's digest, validates
the archive and embedded version, then stages it for the next launch. This is
not independent publisher signature verification. A staged release still installs
if automatic checks are subsequently disabled. Close all editors before reopening.
Run ~/.local/bin/dusk-settings --rollback to restore the previous editor and
disable automatic checks. Profiles, dependencies and the separate panel-sync
service are outside the update process. Reinstall from source for launcher changes.

### Publishing

Push main and the v0.1.0 tag to the public repository with GitHub Actions enabled.
For subsequent releases, update VERSION in src/panel_sync/updates.py, commit,
then push a matching vMAJOR.MINOR.PATCH tag. The release workflow runs tests,
builds editor.pyz and attaches it to the GitHub release. Protect release tags and
restrict who can publish. Automatic checks require a public stable release.
