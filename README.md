# Dusk for KDE Plasma

A lightweight desktop setup for Plasma 6 with a floating panel, muted blue-grey colours and synchronised launchers across mixed-scale displays.

## Dusk Settings

![Dusk Settings showing layout choices](docs/settings.png)

The optional Qt 6 editor runs on demand. On CachyOS, install PySide6 if needed
with `sudo pacman -S --needed pyside6`. Run `./dusk-settings` from this directory
or use `./install-settings.sh` for a per-user application menu entry. The editor
installer alone does not change panels or start the sync service.

1. Choose a layout, then adjust individual controls. Choosing another layout resets
   non-colour settings. Reset to Dusk resets the entire draft. Search across pages by name.
2. Switch between the 140% and 195% illustrations. These model the original 4K
   setup and exaggerate panel height for legibility. Display selection only changes
   the illustration. Width uses the actual logical size of each monitor at apply time.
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

The editor can be removed by deleting the installed files
`~/.local/bin/dusk-settings`, `~/.local/share/applications/kde-dusk.desktop`
and `~/.local/share/kde-dusk/editor.pyz` (adjust data paths for XDG_DATA_HOME).
This leaves the profile, colours and panel service intact.

**Experimental.** The layout has been simulated and still needs live Plasma testing. The installer starts panel synchronisation immediately. Back up your configuration first.

- [Setup and recovery](DUSK.md)
- [Panel sync requirements and service commands](PANEL-SYNC.md)
- Open `preview.html` locally to compare the top and bottom layouts.

This independent community project includes a modified version of [Plasma Multi-Monitor Panels](https://github.com/SeanCreations15/plasma-multi-monitor-panels). See LICENSE and COPYRIGHT.md for attribution and terms.
