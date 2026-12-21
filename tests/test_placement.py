import functools
import json
import operator
import unittest

from panel_sync.dusk import preset
from panel_sync.options import DEFAULT, LAYOUTS, validate
from panel_sync.placement import NAMES, move, positions


class PlacementTests(unittest.TestCase):
    def test_move_across_columns(self):
        zones = positions(DEFAULT)
        self.assertEqual(zones, [["launcher", "tasks"], ["clock"], ["tray"]])
        changed = move(zones, "tasks", 2, 1)
        self.assertEqual(zones, positions(DEFAULT))
        o = validate({"zones": changed})
        self.assertEqual(positions(json.loads(json.dumps(o))), changed)
        self.assertEqual(
            [
                w["type"].split(".")[-1]
                for w in preset({"widgets": []}, "top", o)["widgets"]
            ],
            [
                "kickoff",
                "panelspacer",
                "digitalclock",
                "panelspacer",
                "systemtray",
                "icontasks",
            ],
        )

    def test_all_moves(self):
        for layout in LAYOUTS.values():
            o = validate(layout)
            zones = positions(o)
            for key in functools.reduce(operator.iadd, zones, []):
                for z, g in enumerate(zones):
                    for i in range(len(g) + 1):
                        new = move(zones, key, z, i)
                        self.assertCountEqual(
                            functools.reduce(operator.iadd, zones, []),
                            functools.reduce(operator.iadd, new, []),
                        )
                        self.assertIn(key, new[z])

    def test_invalid_profile(self):
        for data in [
            {"zones": [["clock"], ["clock"], []]},
            {"zones": [[], ["clock"], []]},
            {"zones": [["launcher", "tasks"], ["clock"], ["tray", "missing"]]},
            {"pins": ["file:///tmp/bad.desktop"]},
            {"pins": ["applications:a.desktop"] * 2},
            {"pins": ["applications:../../outside.desktop"]},
            {"desktopChanges": {"arbitrary": True}},
            {"desktopChanges": {"BlurStrength": 400}},
            {"desktopChanges": {"BlurStrength": True}},
        ]:
            with self.assertRaises(ValueError):
                validate(data)

    def test_widgets_and_ordered_pins(self):
        extra = {k: True for k in NAMES if type(DEFAULT[k]) is bool}
        for pins in [
            [],
            ["preferred://browser", "applications:org.kde.dolphin.desktop"],
        ]:
            widgets = preset({"widgets": []}, "top", extra | {"pins": pins})["widgets"]
            self.assertEqual(len(widgets), len(NAMES) + 2)
            task = next(w for w in widgets if w["type"].endswith("icontasks"))
            self.assertEqual(
                task["config"]["groups"]["General"]["keys"]["launchers"], pins
            )
            self.assertEqual(task["config"]["keys"]["launchers"], pins)
