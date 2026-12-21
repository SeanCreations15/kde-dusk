import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from panel_sync import updates


class UpdateTests(unittest.TestCase):
    def test_release(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            for module in ("settings", "updates", "dusk"):
                z.writestr(f"panel_sync/{module}.py", 'VERSION = "999.0.0"')
        payload = buf.getvalue()
        asset = {"name": "editor.pyz", "digest": "invalid"}
        metadata = {
            "tag_name": "v999.0.0",
            "assets": [asset],
            "draft": False,
            "prerelease": False,
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            current = root / "editor.pyz"
            current.write_bytes(b"old")
            with patch.object(
                updates, "__file__", str(current / "panel_sync/updates.py")
            ):
                with (
                    patch.object(
                        updates, "fetch", side_effect=[json.dumps(metadata), payload]
                    ),
                    self.assertRaises(ValueError),
                ):
                    updates.run(root, "check")
                self.assertFalse((root / "pending.pyz").exists())
                asset["digest"] = "sha256:" + hashlib.sha256(payload).hexdigest()
                (root / "automatic").touch()
                with patch.object(
                    updates, "fetch", side_effect=[json.dumps(metadata), payload]
                ):
                    updates.run(root, "auto")
                    updates.run(root, "auto")
                self.assertEqual(current.read_bytes(), b"old")
                updates.run(root, "activate")
                self.assertEqual(current.read_bytes(), payload)
                updates.run(root, "rollback")
                self.assertEqual(current.read_bytes(), b"old")
                self.assertFalse((root / "automatic").exists())

    def test_versions(self):
        self.assertGreater(updates.version("0.10.0"), updates.version("0.9.9"))
        with self.assertRaises(ValueError):
            updates.version("1.2.0-beta")
