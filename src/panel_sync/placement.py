"""Panel placement and pinned app IDs shared by the renderer and Plasma adapter."""

import functools
import operator
import re

ZONES = ("Left", "Centre", "Right")
EXTRAS = {
    "windowlist": "Window list",
    "activitypager": "Activity pager",
    "appmenu": "Global menu",
    "clipboard": "Clipboard",
    "notifications": "Notifications",
    "keyboardlayout": "Keyboard layout",
    "devicenotifier": "Devices",
    "calendar": "Calendar",
    "minimizeall": "Minimise all",
    "trash": "Trash",
    "lock_logout": "Session controls",
}
NAMES = {
    "launcher": "Launcher",
    "pager": "Desktops",
    "tasks": "Tasks",
    "clock": "Clock",
    "media": "Media",
    "tray": "System tray",
    "desktop": "Peek",
    **EXTRAS,
}
NATIVE = {"media": "mediacontroller", "tray": "systemtray", "desktop": "showdesktop"}
APP_ID = re.compile(
    r"(?:applications:[\w.+@-]+\.desktop|preferred://(?:browser|filemanager|mailer|terminal))"
)


def check_pins(items):
    if items is not None and (
        not isinstance(items, list)
        or len(items) > 128
        or any(
            not isinstance(item, str) or len(item) > 240 or not APP_ID.fullmatch(item)
            for item in items
        )
        or len(set(items)) != len(items)
    ):
        raise ValueError(
            "Pins must be unique KDE application IDs or standard preferred apps. File URLs and activity-specific pins cannot be imported."
        )


def enabled(o, k):
    return o[k] != "Hidden" if k in ("launcher", "tasks", "clock") else o[k]


def positions(o):
    """Reconcile visibility/clock controls while keeping explicit within-zone order."""
    groups = [[], [], []]
    for i, group in enumerate(o.get("zones", [])):
        groups[i] = [
            k
            for k in group
            if enabled(o, k) and (k != "clock" or ZONES[i] == o["clock"])
        ]
    for k in NAMES:
        if not enabled(o, k) or any(k in g for g in groups):
            continue
        if k == "clock":
            z = ZONES.index(o["clock"])
            if z == 0:
                groups[z].insert(0, k)
            else:
                groups[z].append(k)
        else:
            z = (
                0
                if k
                in (
                    "launcher",
                    "pager",
                    "tasks",
                    "windowlist",
                    "activitypager",
                    "appmenu",
                )
                else 2
            )
            groups[z].append(k)
    return groups


def move(groups, key, zone, index):
    dest = [list(group) for group in groups]
    target = dest[zone]
    if key in target and target.index(key) < index:
        index -= 1
    for group in dest:
        if key in group:
            group.remove(key)
    target.insert(index, key)
    return dest


def check_zones(o):
    groups = o["zones"]
    if groups == []:
        return
    if (
        not isinstance(groups, list)
        or len(groups) != 3
        or not all(isinstance(g, list) for g in groups)
    ):
        raise ValueError("Expected three panel zones")
    flat = functools.reduce(operator.iadd, groups, [])
    if (
        any(not isinstance(k, str) or k not in NAMES for k in flat)
        or len(flat) != len(set(flat))
        or positions(o) != groups
    ):
        raise ValueError("Widget positions must match the visible widgets exactly once")
