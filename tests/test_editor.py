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

    def test_drag_preview_and_board(self):
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, QT_QPA_PLATFORM="offscreen"),
            patch.object(settings, "CONFIG", Path(tmp) / "missing"),
        ):
            app = settings.QApplication.instance() or settings.QApplication([])
            w = settings.Window()
            w.go("Positions")
            w.show()
            app.processEvents()
            board = w.board
            pt = board.card(0, 1).center().toPoint()
            dest = board.card(1, 1).center().toPoint()
            QTest.mousePress(board, Qt.LeftButton, Qt.NoModifier, pt)
            QTest.mouseMove(board, dest)
            self.assertEqual(board.target, (1, 1))
            QTest.mouseRelease(board, Qt.LeftButton, Qt.NoModifier, dest)
            self.assertEqual(w.values["zones"][1], ["clock", "tasks"])
            w.undo_position()
            app.processEvents()
            preview = w.preview
            start = preview.slots["clock"].center().toPoint()
            finish = QPoint(70, 120)
            QTest.mousePress(preview, Qt.LeftButton, Qt.NoModifier, start)
            QTest.mouseMove(preview, finish)
            self.assertEqual(preview.target, (0, 2))
            QTest.mouseRelease(preview, Qt.LeftButton, Qt.NoModifier, finish)
            self.assertEqual(w.values["clock"], "Left")
            self.assertEqual(w.values["zones"][0], ["launcher", "tasks", "clock"])
            self.assertEqual(w.widgets["clock"].currentText(), "Left")
            w.go("Pinned apps")
            pins = w.pinbox
            pins.replace(["applications:a.desktop", "applications:b.desktop"])
            self.assertTrue(
                pins.list.model().moveRow(
                    pins.list.rootIndex(), 0, pins.list.rootIndex(), 2
                )
            )
            self.assertEqual(w.values["pins"][0], "applications:b.desktop")
            w.flags["BlurStrength"].setChecked(True)
            w.widgets["BlurStrength"].setValue(7)
            self.assertEqual(w.values["desktopChanges"], {"BlurStrength": 7})
            self.assertEqual(settings.DEFAULT["desktopChanges"], {})
            self.assertEqual(
                w.values, settings.validate(json.loads(json.dumps(w.values)))
            )
            w.set_values(settings.DEFAULT)
            w.close()
