# Dusk for Plasma 6

Experimental preset. Open preview.html locally to compare the edges and display scales.
The controls simulate the layout. Plasma chooses the actual icons and tray contents.

## Before changing panels

Save your work. For a full fallback, log out of Plasma and back up both
~/.config/plasma-org.kde.plasma.desktop-appletsrc and ~/.config/plasmashellrc
from a text console before installation. Restore both files while logged out
with the sync service stopped if necessary. The installer starts syncing
immediately and can replace secondary layouts. Use one panel per display.
Keep all three screens connected. Read PANEL-SYNC.md for service requirements.

## Try it on CachyOS

From the extracted project directory in a Plasma session, run each step separately.

1. Run `./install.sh` to install the updated sync service. Check `~/.local/bin/panel-sync doctor`.
2. Run `./dusk` for a read-only layout plan. Check the listed displays.
3. Run `./dusk --apply` for the top or `./dusk --edge bottom --apply` for the bottom.
   This replaces widgets on every active panel. It copies the primary task manager's
   pinned launcher configuration where available. Other custom widgets and tray settings
   can be lost. Keep the printed snapshot path private.
4. Optionally run `python3 dusk-colors.py` and select Dusk in System Settings → Colors.
   Use Breeze Plasma Style, accent from the scheme and KWin Blur for the glass effect.
   To undo, select your previous scheme. The script refuses to overwrite an existing file.
5. Configure the System Tray in Edit Mode. Keep audio and networking visible, put
   media, clipboard and Bluetooth in the expanded tray, and let notifications appear
   as needed. Click the clock for the calendar. Use Alt+Space for KRunner.

## Undo the layout

Run `./dusk --restore /path/to/snapshot.json` and then repeat with `--apply`.
Use only your own trusted snapshots. This replays saved widget settings on matching
panel IDs. It cannot guarantee recovery of widget IDs, variable length limits,
external widget data or every default. Use the offline backup for complete recovery.

## Design and limitations

Two flexible Plasma spacers flank the clock. Test alignment as tasks grow.
Plasma controls defloating when windows touch the panel, which can also happen
without maximising. The 90% length stays fixed. The sync engine now copies opacity,
floating state and proportional fixed width for horizontal custom panels with
equal minimum and maximum lengths. Width rounds to a tenth of a percent.
No additional background service is needed beyond panel-sync.
This build has simulated tests only. Check glass, pinning, clock position,
hotplug and memory on your actual Plasma version before relying on it.
