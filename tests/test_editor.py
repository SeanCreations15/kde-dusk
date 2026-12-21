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

    def test_scale(self):
        from panel_sync.monitors import MonitorPicker, monitors

        with patch.dict(os.environ, QT_QPA_PLATFORM="offscreen"):
            app = settings.QApplication.instance() or settings.QApplication([])
            picker = MonitorPicker()
            data = [
                dict(
                    name=f"DP-{i}",
                    id=i,
                    connected=True,
                    enabled=True,
                    priority=priority,
                    scale=scale,
                    pos=dict(x=i * 2000, y=0),
                    currentModeId="1",
                    modes=[dict(id="1", size=dict(width=3840, height=2160))],
                )
                for i, (priority, scale) in enumerate([(2, 1.95), (1, 1.4), (3, 1.95)])
            ]
            picker.populate(monitors(json.dumps({"outputs": data})))
            self.assertEqual(picker.logical_width(), 2743)
            picker.names.setCurrentIndex(0)
            self.assertEqual(picker.logical_width(), 1969)
            picker.auto.setChecked(False)
            picker.scale.setValue(150)
            self.assertEqual(picker.logical_width(), 2560)
            picker.names.setCurrentIndex(2)
            self.assertTrue(picker.auto.isChecked())
            picker.names.setCurrentIndex(0)
            self.assertEqual(picker.logical_width(), 2560)
            picker.auto.setChecked(True)
            self.assertEqual(picker.logical_width(), 1969)
            picker.close()
