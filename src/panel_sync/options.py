"""Shared settings schema. Only these keys can cross the profile boundary."""

import re

from panel_sync.placement import EXTRAS, check_pins, check_zones, positions
from panel_sync.workspace import validate_desktop

# key, label, default, optional range or choices
PAGES = {
    "Panel": [
        ("edge", "Screen edge", "top", ["top", "bottom"]),
        ("width", "Width per display (%)", 90.0, (25, 100)),
        ("height", "Height (logical px)", 42, (24, 120)),
        ("alignment", "Anchor", "center", ["left", "center", "right"]),
        ("offset", "Offset from anchor (px)", 0, (0, 3000)),
        ("floating", "Float above the desktop", True),
        ("opacity", "Background", "translucent", ["translucent", "adaptive", "opaque"]),
        ("hiding", "Visibility", "none", ["none", "autohide", "dodgewindows"]),
    ],
    "Widgets": [
        (
            "launcher",
            "Application launcher",
            "Kickoff",
            ["Kickoff", "Kicker", "Hidden"],
        ),
        ("pager", "Desktop pager", False),
        ("tasks", "Task manager", "Icons", ["Icons", "Text and icons", "Hidden"]),
        ("clock", "Clock position", "Centre", ["Centre", "Left", "Right", "Hidden"]),
        ("media", "Media controller", False),
        ("tray", "System tray", True),
        ("desktop", "Peek at desktop", False),
        *((key, name, False) for key, name in EXTRAS.items()),
    ],
    "Tasks": [
        ("showOnlyCurrentScreen", "Only this monitor", True),
        ("showOnlyCurrentDesktop", "Only this virtual desktop", True),
        ("showOnlyCurrentActivity", "Only this activity", True),
        ("showOnlyMinimized", "Only minimised windows", False),
        ("groupingStrategy", "Group by application", True),
        ("onlyGroupWhenFull", "Group only when full", True),
        (
            "groupedTaskVisualization",
            "Click a group",
            "Cycle",
            ["Cycle", "Window previews", "Overview", "List"],
        ),
        ("maxStripes", "Maximum rows", 1, (1, 5)),
        ("forceStripes", "Always use maximum rows", False),
        ("iconSpacing", "Icon spacing multiplier", 1, (0, 4)),
        ("separateLaunchers", "Keep launchers separate", True),
        ("hideLauncherOnStart", "Hide launcher when running", True),
    ],
    "Interaction": [
        (
            "middleClickAction",
            "Middle click",
            "New instance",
            [
                "Nothing",
                "Close",
                "New instance",
                "Toggle minimised",
                "Toggle grouping",
                "Move here",
            ],
        ),
        ("minimizeActiveTaskOnClick", "Click active task to minimise", True),
        (
            "wheelEnabled",
            "Mouse wheel",
            "Off",
            ["Off", "All tasks", "Hovered task", "Volume"],
        ),
        ("wheelSkipMinimized", "Skip minimised windows", True),
        ("showToolTips", "Show task tooltips", True),
        ("highlightWindows", "Highlight windows on hover", False),
        ("indicateAudioStreams", "Show audio indicators", True),
        ("interactiveMute", "Click audio icon to mute", True),
        ("unhideOnAttention", "Reveal on attention", True),
    ],
    "Clock": [
        ("showSeconds", "Seconds", "Never", ["Never", "Tooltip", "Always"]),
        ("showLocalTimezone", "Show local time zone", False),
        ("showDate", "Show date", False),
        (
            "dateFormat",
            "Date style",
            "shortDate",
            ["shortDate", "longDate", "isoDate", "custom"],
        ),
        ("customDateFormat", "Custom date (Qt format)", "ddd d"),
        ("showWeekNumbers", "Calendar week numbers", False),
        ("wheelChangesTimezone", "Scroll to switch time zone", False),
        ("autoFontAndSize", "Automatic typography", True),
        ("fontFamily", "Font family", "Noto Sans"),
        ("fontSize", "Font size (pt)", 10, (6, 48)),
        ("boldText", "Bold", False),
        ("italicText", "Italic", False),
    ],
    "Colours": [
        ("Window", "Window", "#1f262e"),
        ("View", "Content", "#171d24"),
        ("Alternate", "Alternate row", "#1c232b"),
        ("Button", "Button", "#2b3540"),
        ("Selection", "Selection", "#415970"),
        ("Focus", "Focus", "#8ea8bf"),
        ("Hover", "Hover", "#a4bdd1"),
        ("Link", "Link", "#9dbcd6"),
        ("Text", "Text", "#eff0f1"),
        ("SelectedText", "Selected text", "#ffffff"),
    ],
}
FIELDS = {row[0]: row for page in PAGES.values() for row in page}
DEFAULT = {k: v[2] for k, v in FIELDS.items()}
DEFAULT.update(zones=[], pins=None, desktopChanges={})
LAYOUTS = {
    "Dusk": {},
    "Dock": {
        "edge": "bottom",
        "width": 65.0,
        "height": 54,
        "clock": "Right",
        "iconSpacing": 2,
        "hiding": "dodgewindows",
    },
    "Studio": {
        "width": 100.0,
        "height": 34,
        "floating": False,
        "opacity": "opaque",
        "pager": True,
        "clock": "Right",
        "showDate": True,
    },
    "Cinema": {
        "edge": "bottom",
        "width": 76.0,
        "hiding": "autohide",
        "clock": "Left",
        "media": True,
        "launcher": "Hidden",
    },
    "Focus": {
        "width": 52.0,
        "height": 36,
        "clock": "Centre",
        "tasks": "Hidden",
        "pager": True,
    },
    "Classic": {
        "edge": "bottom",
        "height": 46,
        "width": 100.0,
        "clock": "Right",
        "tasks": "Text and icons",
        "floating": False,
        "desktop": True,
    },
}
PALETTES = {
    "Blue steel": {},
    "Pine": {
        "Window": "#192a29",
        "View": "#122120",
        "Button": "#26413b",
        "Alternate": "#1b3431",
        "Selection": "#30675c",
        "Focus": "#85cdb6",
        "Hover": "#a5dfcc",
        "Link": "#8adfc6",
    },
    "Iris": {
        "Window": "#272436",
        "View": "#1c192a",
        "Button": "#393550",
        "Alternate": "#242037",
        "Selection": "#554782",
        "Focus": "#b6a6eb",
        "Hover": "#d3c2fa",
        "Link": "#c5b8fc",
    },
    "Ember": {
        "Window": "#302625",
        "View": "#221b1b",
        "Button": "#493532",
        "Alternate": "#332523",
        "Selection": "#844939",
        "Focus": "#df997c",
        "Hover": "#ffbea4",
        "Link": "#ffb796",
    },
}


def validate(data):
    if not isinstance(data, dict) or data.keys() - DEFAULT.keys():
        raise ValueError("Unknown profile format or setting")
    result = DEFAULT | data
    check_pins(result["pins"])
    validate_desktop(result["desktopChanges"])
    for key, row in FIELDS.items():
        value = result[key]
        if type(value) is not type(row[2]):
            raise ValueError(f"Invalid type for {key}")
        if len(row) == 4:
            spec = row[3]
            if isinstance(spec, list):
                valid = value in spec
            else:
                valid = spec[0] <= value <= spec[1]
        elif isinstance(value, str):
            valid = (
                bool(re.fullmatch(r"#[0-9a-fA-F]{6}", value))
                if row[2].startswith("#")
                else bool(re.fullmatch(r"[^\x00-\x1f]{1,80}", value))
            )
        else:
            valid = True
        if not valid:
            raise ValueError(f"Invalid value for {key}")
    if result["width"] != round(result["width"], 1):
        raise ValueError("Width supports one decimal place")
    check_zones(result)
    if not any(positions(result)):
        raise ValueError("Keep at least one panel widget")
    return result


def widget_keys(options, *pages):
    keys = {row[0]: options[row[0]] for page in pages for row in PAGES[page]}
    for name in (
        "wheelEnabled",
        "showSeconds",
        "middleClickAction",
        "groupedTaskVisualization",
    ):
        if name in keys:
            keys[name] = FIELDS[name][3].index(keys[name])
    if "groupingStrategy" in keys:
        keys["groupingStrategy"] = int(keys["groupingStrategy"])
    return keys
