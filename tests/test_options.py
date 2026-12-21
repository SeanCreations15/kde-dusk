import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from panel_sync.dusk import preset
from panel_sync.options import DEFAULT, LAYOUTS, validate
from panel_sync.palette import install_scheme


class ProfileTests(unittest.TestCase):
    def test_default(self):
        original = preset({"widgets": []}, "top")
        edited = preset({"widgets": []}, "top", DEFAULT)
        self.assertEqual(original["properties"], edited["properties"])
        self.assertEqual(
            [w["type"] for w in original["widgets"]],
            [w["type"] for w in edited["widgets"]],
        )
        for old, new in zip(original["widgets"], edited["widgets"]):
            for group, tree in old["config"]["groups"].items():
                self.assertLessEqual(
                    tree["keys"].items(), new["config"]["groups"][group]["keys"].items()
                )

    def test_layouts(self):
        for layout in LAYOUTS.values():
            o = validate(layout)
            p = preset({"widgets": []}, o["edge"], o)
            self.assertEqual(p["properties"]["fixedWidthPercent"], o["width"])
            self.assertEqual(
                [w["index"] for w in p["widgets"]], list(range(len(p["widgets"])))
            )

    def test_reject_invalid(self):
        for bad in [
            [],
            {"edge": "middle"},
            {"unknown": 1},
            {"height": True},
            {"width": float("nan")},
            {"width": 95.56},
            {"Focus": "red"},
            {"middleClickAction": "Launch"},
        ]:
            with self.assertRaises(ValueError):
                validate(bad)

    def test_keys(self):
        p = preset(
            {"widgets": []},
            "bottom",
            {
                "showSeconds": "Always",
                "middleClickAction": "Close",
                "wheelEnabled": "Volume",
            },
        )

        def keys(i, group):
            return p["widgets"][i]["config"]["groups"][group]["keys"]

        self.assertEqual(keys(3, "Appearance")["showSeconds"], 2)
        self.assertEqual(keys(1, "General")["middleClickAction"], 1)
        self.assertEqual(keys(1, "General")["wheelEnabled"], 3)

    def test_palette(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict("os.environ", XDG_DATA_HOME=tmp),
        ):
            base = Path(tmp) / "BreezeDark.colors"
            base.write_text(
                "[General]\n[Colors:Window]\n[Colors:Selection]\n[Colors:Button]\n[Colors:View]\n"
            )
            name = install_scheme(DEFAULT, base)
            self.assertEqual(name, install_scheme(DEFAULT, base))
            self.assertIn(
                "BackgroundNormal=31,38,46",
                (Path(tmp) / "color-schemes" / (name + ".colors")).read_text(),
            )
