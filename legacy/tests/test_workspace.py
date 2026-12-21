import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from panel_sync import workspace as ws


class DesktopTest(unittest.TestCase):
    def test_rollback(self):
        cfg = {"Placement": "Smart", "AutoRaise": None}

        def write(key, value):
            cfg[key] = value
            if value == "true":
                raise RuntimeError("simulated failure")

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(ws, "recovery_dir", return_value=Path(tmp)),
            patch.object(ws, "read", side_effect=cfg.get),
            patch.object(ws, "write", side_effect=write),
        ):
            changes = ws.plan(ws.encode({"Placement": "Centered", "AutoRaise": True}))
            with self.assertRaisesRegex(RuntimeError, "restored"):
                ws.commit(changes)
            self.assertEqual(cfg, {"Placement": "Smart", "AutoRaise": None})
            self.assertEqual(ws.restore_values(next(Path(tmp).glob("*.json"))), cfg)
            cfg["Placement"] = "Random"
            with self.assertRaisesRegex(RuntimeError, "since review"):
                ws.commit(changes)

    def test_no_implicit_writes(self):
        self.assertEqual(ws.encode({}), {})
        self.assertEqual(
            ws.encode({"blurEnabled": False, "BlurStrength": 9}),
            {"blurEnabled": "false", "BlurStrength": "9"},
        )

    @unittest.skipUnless(
        shutil.which("kwriteconfig6") and shutil.which("kreadconfig6"),
        "Requires KDE KConfig tools",
    )
    def test_isolated_kconfig(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(
                os.environ,
                HOME=tmp,
                XDG_CONFIG_HOME=tmp + "/.config",
                XDG_CONFIG_DIRS=tmp + "/etc",
                DBUS_SESSION_BUS_ADDRESS="unix:path=" + tmp + "/no-session",
            ),
            patch.object(ws.shutil, "which", return_value=None),
        ):
            values = ws.encode({k: row[2] for k, row in ws.FIELDS.items()})
            before = ws.plan(values)
            backup = ws.commit(before)
            self.assertEqual(ws.plan(values), {})
            reverse = ws.restore_values(backup)
            ws.commit(ws.plan(reverse))
            self.assertEqual(ws.plan(reverse), {})
