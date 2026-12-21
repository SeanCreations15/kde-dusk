"""Optional headless Qt test."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    from panel_sync import settings
except ImportError:
    settings = None


@unittest.skipUnless(settings, "Install PySide6 to test the editor")
class EditorTest(unittest.TestCase):
    def test_controls(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, QT_QPA_PLATFORM="offscreen"),
            patch.object(settings, "CONFIG", Path(tmp) / "missing"),
        ):
            app = settings.QApplication.instance() or settings.QApplication([])
            w = settings.Window()
            w.show()
            for i in range(w.nav.count()):
                w.nav.setCurrentRow(i)
                app.processEvents()
                self.assertFalse(w.grab().isNull())
            for name in settings.LAYOUTS:
                w.layout_choice(name)
            for name in settings.PALETTES:
                w.palette_choice(name)
            w.search.setText("height")
            self.assertTrue(w.rows["height"].isVisible())
            self.assertFalse(w.rows["width"].isVisible())
            w.widgets["height"].setValue(53)
            dest = Path(tmp) / "test.json"
            self.assertTrue(w.save(dest))
            self.assertEqual(json.loads(dest.read_text())["height"], 53)
            w.set_values(settings.DEFAULT)
            w.close()
