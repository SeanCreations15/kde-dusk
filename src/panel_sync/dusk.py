"""Opt-in Dusk layout for existing synchronized panels."""

import argparse
import json
import time
from pathlib import Path

from panel_sync.options import validate, widget_keys
from panel_sync.panels import _active_panels, _apply_script, query_panels
from panel_sync.placement import NATIVE, positions
from panel_sync.plasma import PlasmaClient
from panel_sync.state import (
    default_state_path,
    empty_state,
    exclusive_lock,
    from_managers,
    write_state,
)


def preset(source, edge, settings=None):
    o = validate(settings or {})

    def widget(name, **groups):
        return {
            "type": "org.kde.plasma." + name,
            "trayConfig": None,
            "config": {
                "keys": {},
                "groups": {
                    key: {"keys": value, "groups": {}} for key, value in groups.items()
                },
            },
        }

    tasks = widget("icontasks", General={"showOnlyCurrentScreen": True})
    if settings is not None:
        tasks["config"]["groups"]["General"]["keys"].update(
            widget_keys(o, "Tasks", "Interaction")
        )
    for old in source["widgets"]:
        if old["type"] in ("org.kde.plasma.icontasks", "org.kde.plasma.taskmanager"):
            config = old["config"]
            keys = config["groups"].get("General", {}).get("keys", {})
            pins = keys.get("launchers") or config["keys"].get("launchers")
            if pins:
                tasks["config"]["groups"]["General"]["keys"]["launchers"] = pins
            break
    widgets = []
    clock = widget(
        "digitalclock",
        Appearance=widget_keys(o, "Clock")
        if settings is not None
        else {"showDate": False, "showSeconds": 0},
    )
    if o["tasks"] == "Text and icons":
        tasks["type"] = "org.kde.plasma.taskmanager"
    if o["pins"] is not None:
        for tree in (tasks["config"], tasks["config"]["groups"]["General"]):
            tree["keys"]["launchers"] = o["pins"]
    special = {
        "clock": clock,
        "launcher": widget(o["launcher"].lower()),
        "tasks": tasks,
    }
    left, centre, right = positions(o)
    order = (
        left + ["panelspacer"] + centre + (["panelspacer"] if centre else []) + right
    )
    for name in order:
        applet = special.get(name) or widget(NATIVE.get(name, name))
        # Keep an existing tray configuration when changing widget order.
        if name == "tray":
            old = next(
                (w for w in source["widgets"] if w["type"] == applet["type"]), None
            )
            if old:
                applet["trayConfig"] = old.get("trayConfig")
                applet["config"] = old["config"]
        widgets.append(applet)
    for index, item in enumerate(widgets):
        item["index"] = index
    return {
        "properties": {
            "location": edge,
            "height": o["height"],
            "lengthMode": "custom",
            "alignment": o["alignment"],
            "offset": o["offset"],
            "hiding": o["hiding"],
            "floating": o["floating"],
            "opacity": o["opacity"],
            "fixedWidthPercent": o["width"],
        },
        "widgets": widgets,
    }


def run(args):
    settings = validate(json.loads(args.profile.read_text())) if args.profile else None
    options = settings or validate({})
    if settings:
        args.edge = settings["edge"]
    client = PlasmaClient()
    layout = client.display_layout()
    active, screens = _active_panels(query_panels(client), layout)
    if not active or set(screens) != set(layout.screens):
        raise RuntimeError(
            "Run panel-sync first. Each connected screen needs one panel."
        )
    ids = [p["id"] for p in active]
    folder = default_state_path().parent / "dusk"
    task_types = {"org.kde.plasma.icontasks", "org.kde.plasma.taskmanager"}
    source = screens[layout.primary_screen]
    previous = next((w for w in source["widgets"] if w["type"] in task_types), None)
    pins_file = folder / "hidden-task-pins"
    if args.restore:
        saved = json.loads(args.restore.read_text())
        if sorted(ids) != sorted(p["id"] for p in saved):
            raise RuntimeError("Panel IDs changed. Check the connected displays.")
        scripts = [_apply_script(p, [p["id"]]) for p in saved]
    else:
        expected = preset(source, args.edge, settings)
        if options["pins"] is None and previous is None and pins_file.is_file():
            pins = json.loads(pins_file.read_text())
            for widget in expected["widgets"]:
                if widget["type"] in task_types and pins:
                    widget["config"]["groups"]["General"]["keys"]["launchers"] = pins
        scripts = [_apply_script(expected, ids)]
    for item in layout.outputs:
        length = item.output.geometry.width
        width = int(length * options["width"] / 100 + 0.5)
        margin = (length - width) // (2 if options["alignment"] == "center" else 1)
        if not args.restore and options["offset"] > margin:
            raise ValueError(f"Offset exceeds available space on {item.output.name}")
        print(
            item.output.name,
            "panel",
            screens[item.screen]["id"],
            "restore" if args.restore else f"{args.edge} · {width} logical px",
        )
    if not args.apply:
        print("Preview only. --apply replaces panel widgets on all listed screens.")
        return
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = folder / f"{time.time_ns()}.json"
    with path.open("x") as out:
        json.dump(active, out)
    print("Previous profiles saved to", path, flush=True)
    if previous and options["tasks"] == "Hidden" and not args.restore:
        tree = previous["config"]
        pins = tree["groups"].get("General", {}).get("keys", {}).get(
            "launchers"
        ) or tree["keys"].get("launchers")
        pins_file.write_text(json.dumps(pins))
    try:
        for script in scripts:
            client.evaluate(script)
        after = {p["id"]: p for p in query_panels(client)}
        if not args.restore:
            for pid in ids:
                panel = after[pid]
                if panel["properties"] != expected["properties"] or [
                    w["type"] for w in panel["widgets"]
                ] != [w["type"] for w in expected["widgets"]]:
                    raise RuntimeError("Plasma did not accept the Dusk layout")
        # A recreated widget has a new ID. Make the applied order the sync
        # baseline before releasing the service lock, including an empty pin list.
        if args.restore or (
            options["pins"] is not None and options["tasks"] != "Hidden"
        ):
            managers = client.task_managers(empty_state())
            primary = next(
                (m for m in managers if m.screen == layout.primary_screen), None
            )
            if not args.restore:
                wanted = ",".join(options["pins"])
                on_panels = [m for m in managers if m.panel in ids]
                if len(on_panels) != len(ids) or any(
                    m.launchers != wanted for m in on_panels
                ):
                    raise RuntimeError("Plasma did not accept the pinned app order")
            if primary:
                write_state(
                    default_state_path(), from_managers(managers, primary.launchers)
                )
    except Exception:
        for panel in active:
            client.evaluate(_apply_script(panel, [panel["id"]]))
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edge", choices=["top", "bottom"], default="top")
    parser.add_argument("--profile", type=Path)
    parser.add_argument("--restore", type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    with exclusive_lock(default_state_path().with_name("sync.lock")):
        run(args)


if __name__ == "__main__":
    main()
