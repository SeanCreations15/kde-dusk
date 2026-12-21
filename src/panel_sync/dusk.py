"""Opt-in Dusk layout for existing synchronized panels."""
import argparse
import json
import time
from pathlib import Path

from panel_sync.panels import _active_panels, _apply_script, query_panels
from panel_sync.plasma import PlasmaClient
from panel_sync.state import default_state_path, exclusive_lock


def preset(source, edge):
    def widget(name, **groups):
        return dict(type="org.kde.plasma." + name, trayConfig=None,
                    config=dict(keys={}, groups={
                        key: dict(keys=value, groups={}) for key, value in groups.items()
                    }))

    tasks = widget("icontasks", General=dict(showOnlyCurrentScreen=True))
    for old in source["widgets"]:
        if old["type"] in ("org.kde.plasma.icontasks", "org.kde.plasma.taskmanager"):
            config = old["config"]
            keys = config["groups"].get("General", {}).get("keys", {})
            pins = keys.get("launchers") or config["keys"].get("launchers")
            if pins:
                tasks["config"]["groups"]["General"]["keys"]["launchers"] = pins
            break
    widgets = [
        widget("kickoff"), tasks, widget("panelspacer"),
        widget("digitalclock", Appearance=dict(showDate=False, showSeconds=0)),
        widget("panelspacer"), widget("systemtray"),
    ]
    for index, item in enumerate(widgets):
        item["index"] = index
    return dict(properties=dict(location=edge, height=42, lengthMode="custom",
                alignment="center", offset=0, hiding="none", floating=True,
                opacity="translucent", fixedWidthPercent=90), widgets=widgets)


def run(args):
    client = PlasmaClient()
    layout = client.display_layout()
    active, screens = _active_panels(query_panels(client), layout)
    if not active or set(screens) != set(layout.screens):
        raise RuntimeError("Run panel-sync first. Each connected screen needs one panel.")
    ids = [p["id"] for p in active]
    if args.restore:
        saved = json.loads(args.restore.read_text())
        if sorted(ids) != sorted(p["id"] for p in saved):
            raise RuntimeError("Panel IDs changed. Check the connected displays.")
        scripts = [_apply_script(p, [p["id"]]) for p in saved]
    else:
        scripts = [_apply_script(preset(screens[layout.primary_screen], args.edge), ids)]
    for item in layout.outputs:
        print(item.output.name, "panel", screens[item.screen]["id"],
              "restore" if args.restore else f"{args.edge} · {int(item.output.geometry.width*.9+.5)} logical px")
    if not args.apply:
        print("Preview only. --apply replaces panel widgets on all listed screens.")
        return
    folder = default_state_path().parent / "dusk"
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = folder / f"{time.time_ns()}.json"
    with path.open("x") as out:
        json.dump(active, out)
    print("Previous profiles saved to", path, flush=True)
    try:
        for script in scripts:
            client.evaluate(script)
        after = {p["id"]: p for p in query_panels(client)}
        if not args.restore:
            for pid in ids:
                panel = after[pid]
                expected = preset(screens[layout.primary_screen], args.edge)
                if (panel["properties"] != expected["properties"] or
                        [w["type"] for w in panel["widgets"]] !=
                        [w["type"] for w in expected["widgets"]]):
                    raise RuntimeError("Plasma did not accept the Dusk layout")
    except Exception:
        for panel in active:
            client.evaluate(_apply_script(panel, [panel["id"]]))
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edge", choices=["top", "bottom"], default="top")
    parser.add_argument("--restore", type=Path)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    with exclusive_lock(default_state_path().with_name("sync.lock")):
        run(args)


if __name__ == "__main__":
    main()
