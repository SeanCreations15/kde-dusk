"""Explicit, typed, reversible KDE changes. Files and groups never come from profiles."""

import json
import re
import shutil
import subprocess
import time
from pathlib import Path

from panel_sync.state import default_state_path, exclusive_lock

# Each entry describes the control, its starting value and its KConfig destination.
SECTIONS = {}
DEST = {}


def group(section, file, section_name, *entries):
    for entry in entries:
        key = entry[0]
        assert key not in DEST
        DEST[key] = (file, section_name)
        SECTIONS.setdefault(section, []).append(entry)


group(
    "Window focus",
    "kwinrc",
    "Windows",
    (
        "Placement",
        "Place new windows",
        "Centered",
        ["Centered", "Smart", "UnderMouse", "Maximizing", "Random", "ZeroCornered"],
    ),
    (
        "FocusPolicy",
        "Focus policy",
        "ClickToFocus",
        [
            "ClickToFocus",
            "FocusFollowsMouse",
            "FocusUnderMouse",
            "FocusStrictlyUnderMouse",
        ],
    ),
    ("SeparateScreenFocus", "Separate focus per screen", True),
    ("NextFocusPrefersMouse", "Prefer screen under pointer", False),
    ("ClickRaise", "Raise windows on click", True),
    ("AutoRaise", "Raise on hover", False),
    ("AutoRaiseInterval", "Raise delay (ms)", 750, (0, 5000)),
    ("DelayFocusInterval", "Focus delay (ms)", 300, (0, 5000)),
    ("FocusStealingPreventionLevel", "Focus stealing prevention (0–4)", 1, (0, 4)),
    (
        "ActivationDesktopPolicy",
        "Activate across desktops",
        "SwitchToOtherDesktop",
        ["SwitchToOtherDesktop", "BringToCurrentDesktop"],
    ),
    ("RollOverDesktops", "Wrap around desktops", True),
)
group(
    "Snap & edges",
    "kwinrc",
    "Windows",
    ("BorderSnapZone", "Snap to screen edge (px)", 10, (0, 100)),
    ("WindowSnapZone", "Snap to windows (px)", 10, (0, 100)),
    ("CenterSnapZone", "Snap to centre (px)", 0, (0, 100)),
    ("SnapOnlyWhenOverlapping", "Only snap overlapping windows", False),
    ("ElectricBorderMaximize", "Maximise at top edge", True),
    ("ElectricBorderTiling", "Tile at side edges", True),
    ("ElectricBorderCornerRatio", "Corner size (fraction)", 0.25, (0.0, 0.5)),
    ("ElectricBorderDelay", "Edge activation delay (ms)", 75, (0, 2000)),
    ("ElectricBorderCooldown", "Edge cooldown (ms)", 350, (0, 5000)),
    ("ElectricBorderPushbackPixels", "Edge pushback (px)", 1, (0, 100)),
)
group(
    "Snap & edges",
    "kwinrc",
    "EdgeBarrier",
    ("EdgeBarrier", "Monitor crossing barrier (px)", 100, (0, 1000)),
    ("CornerBarrier", "Block diagonal corner crossing", True),
)
group(
    "Snap & edges",
    "kwinrc",
    "ScreenEdges",
    ("RemainActiveOnFullscreen", "Active edges in fullscreen", False),
)
group(
    "Decorations",
    "kwinrc",
    "org.kde.kdecoration2",
    ("BorderSizeAuto", "Automatic window borders", True),
    (
        "BorderSize",
        "Manual border size",
        "Normal",
        [
            "None",
            "NoSides",
            "Tiny",
            "Normal",
            "Large",
            "VeryLarge",
            "Huge",
            "VeryHuge",
            "Oversized",
        ],
    ),
    ("ShowToolTips", "Titlebar button tooltips", True),
    ("CloseOnDoubleClickOnMenu", "Double-click menu to close", False),
)
group(
    "Decorations",
    "kwinrc",
    "MouseBindings",
    ("CommandAllKey", "Move and resize modifier", "Meta", ["Meta", "Alt"]),
    ("DoubleClickBorderToMaximize", "Double-click border to maximise", True),
)
group(
    "Decorations",
    "kwinrc",
    "Windows",
    ("BorderlessMaximizedWindows", "Hide borders when maximised", False),
)
group(
    "Effects",
    "kdeglobals",
    "KDE",
    ("AnimationDurationFactor", "Animation duration multiplier", 1.0, (0.0, 4.0)),
)
group(
    "Effects",
    "kwinrc",
    "Plugins",
    ("blurEnabled", "Blur translucent surfaces", True),
    ("diminactiveEnabled", "Dim inactive windows", False),
    ("overviewEnabled", "Enable overview", True),
    ("backgroundcontrastEnabled", "Background contrast", True),
    ("wobblywindowsEnabled", "Wobbly windows", False),
)
group(
    "Effects",
    "kwinrc",
    "Effect-blur",
    ("BlurStrength", "Blur strength", 15, (1, 15)),
    ("NoiseStrength", "Glass grain", 5, (0, 14)),
)
group(
    "Effects",
    "kwinrc",
    "Effect-diminactive",
    ("Strength", "Inactive dimming (%)", 25, (0, 100)),
    ("DimPanels", "Dim panels", False),
    ("DimDesktop", "Dim desktop", False),
    ("DimByGroup", "Dim by application", True),
    ("DimFullScreen", "Dim fullscreen windows", True),
)
group(
    "Effects",
    "kwinrc",
    "Effect-overview",
    ("IgnoreMinimized", "Hide minimised in overview", False),
    ("FilterWindows", "Filter windows in overview", True),
    ("OrganizedGrid", "Arrange overview as grid", True),
)
group(
    "Notifications",
    "plasmanotifyrc",
    "Notifications",
    (
        "PopupPosition",
        "Popup location",
        "CloseToWidget",
        [
            "CloseToWidget",
            "TopLeft",
            "TopCenter",
            "TopRight",
            "BottomLeft",
            "BottomCenter",
            "BottomRight",
        ],
    ),
    ("PopupTimeout", "Popup duration (ms)", 5000, (1000, 120000)),
    ("CriticalInDndMode", "Critical alerts in Do Not Disturb", True),
    ("LowPriorityPopups", "Low priority popups", True),
    ("LowPriorityHistory", "Log low priority alerts", False),
)
group(
    "Notifications",
    "plasmanotifyrc",
    "Jobs",
    ("InNotifications", "Show jobs in notifications", True),
    ("PermanentPopups", "Keep job popups visible", True),
)
group(
    "Search & clipboard",
    "krunnerrc",
    "General",
    ("FreeFloating", "Floating KRunner", False),
    ("ActivateWhenTypingOnDesktop", "Type on desktop to search", True),
    ("RetainPriorSearch", "Keep previous search", True),
    (
        "historyBehavior",
        "KRunner search history",
        "CompletionSuggestion",
        ["Disabled", "ImmediateCompletion", "CompletionSuggestion"],
    ),
)
group(
    "Search & clipboard",
    "klipperrc",
    "General",
    ("MaxClipItems", "Clipboard history size", 20, (1, 2048)),
    ("KeepClipboardContents", "Keep clipboard across sessions", True),
    ("IgnoreImages", "Exclude copied images", True),
    ("IgnoreSelection", "Ignore text selections", True),
    ("SelectionTextOnly", "Only select text", True),
)
FIELDS = {row[0]: row for rows in SECTIONS.values() for row in rows}


def validate_desktop(data):
    if not isinstance(data, dict) or data.keys() - FIELDS.keys():
        raise ValueError("Unknown KDE desktop option")
    for key, value in data.items():
        _, label, default, *spec = FIELDS[key]
        if type(value) is not type(default) or (
            spec
            and not (
                value in spec[0]
                if isinstance(spec[0], list)
                else spec[0][0] <= value <= spec[0][1]
            )
        ):
            raise ValueError(f"Invalid value for {label}")


def encode(changes):
    validate_desktop(changes)
    return {
        k: str(v).lower() if isinstance(v, bool) else str(v) for k, v in changes.items()
    }


def command(*args):
    p = subprocess.run(args, text=True, capture_output=True, timeout=5, check=False)
    if p.returncode:
        raise RuntimeError(p.stderr.strip() or f"{args[0]} failed")
    return p.stdout.rstrip("\n")


def config_args(key):
    file, group_name = DEST[key]
    return ["--file", file, "--group", group_name, "--key", key]


def read(key):
    raw = command("kreadconfig6", *config_args(key), "--default", "__DUSK_ABSENT__")
    return None if raw == "__DUSK_ABSENT__" else raw


def write(key, value):
    args = ["--delete"] if value is None else ["--", value]
    command("kwriteconfig6", *config_args(key), "--notify", *args)
    if read(key) != value:
        raise RuntimeError(f"KDE did not accept {key}")


def plan(desired):
    return {k: (old, v) for k, v in desired.items() if (old := read(k)) != v}


def recovery_dir():
    return default_state_path().parent / "workspace"


def restore_values(path):
    raw = json.loads(Path(path).read_text())
    if (
        not isinstance(raw, dict)
        or raw.keys() - FIELDS.keys()
        or any(
            v is not None
            and (
                not isinstance(v, str) or not re.fullmatch(r"[a-zA-Z0-9_. -]{0,80}", v)
            )
            for v in raw.values()
        )
    ):
        raise ValueError("Invalid Dusk desktop backup")
    return raw


def commit(changes):
    folder = recovery_dir()
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    with exclusive_lock(folder / "apply.lock"):
        if any(read(k) != old for k, (old, new) in changes.items()):
            raise RuntimeError("KDE settings changed since review. Review again.")
        path = folder / f"{time.time_ns()}.json"
        with path.open("x") as out:
            json.dump({k: old for k, (old, new) in changes.items()}, out)
        done = []
        try:
            for key, (_, value) in changes.items():
                done.append(key)
                write(key, value)
        except (OSError, RuntimeError, subprocess.SubprocessError) as error:
            failed = []
            for key in reversed(done):
                try:
                    write(key, changes[key][0])
                except (OSError, RuntimeError, subprocess.SubprocessError):
                    failed.append(key)
            status = (
                f"Check {failed} against {path}"
                if failed
                else "Original values restored."
            )
            raise RuntimeError(f"{error}\n{status}") from error
    if any(DEST[key][0] == "kwinrc" for key in changes):
        dbus = shutil.which("qdbus6") or shutil.which("qdbus-qt6")
        if dbus:
            try:
                command(dbus, "org.kde.KWin", "/KWin", "org.kde.KWin.reconfigure")
            except (OSError, RuntimeError, subprocess.SubprocessError):
                pass
    return path
