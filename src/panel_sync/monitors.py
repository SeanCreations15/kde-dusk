"""Monitor discovery for the editor, independent of panel mutations."""

import json
import shutil

from PySide6.QtCore import QProcess, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QWidget,
)

from panel_sync.displays import parse_kscreen_outputs


def monitors(payload):
    outputs = parse_kscreen_outputs(payload)
    records = {
        r["id"]: r
        for r in json.loads(payload)["outputs"]
        if r.get("enabled") and r.get("connected")
    }
    result = []
    for o in sorted(outputs, key=lambda v: (v.geometry.x, v.geometry.y)):
        r = records[o.output_id]
        size = next(
            m["size"] for m in r["modes"] if str(m["id"]) == str(r["currentModeId"])
        )
        pixels = size["height" if r.get("rotation") in (2, 8) else "width"]
        result.append((o.name, pixels, r.get("scale", 1) * 100, o.priority == 1))
    return result


class MonitorPicker(QWidget):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.overrides = {}
        self.names = QComboBox()
        self.names.setAccessibleName("Preview monitor")
        self.names.setMaximumWidth(190)
        self.auto = QCheckBox("Auto")
        self.scale = QDoubleSpinBox()
        self.scale.setRange(25, 800)
        self.scale.setDecimals(2)
        self.scale.setSingleStep(5)
        self.scale.setSuffix("%")
        self.scale.setAccessibleName("Preview scaling percentage")
        self.setToolTip(
            "Preview only. Untick Auto to try another scale on this monitor."
        )
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        for item in (self.names, self.auto, self.scale):
            row.addWidget(item)
        self.names.currentIndexChanged.connect(self.select)
        self.auto.toggled.connect(self.toggle)
        self.scale.valueChanged.connect(self.edit)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.detect)
        self.probe = QProcess(self)
        self.probe.finished.connect(self.finished)
        self.timeout = QTimer(self)
        self.timeout.setSingleShot(True)
        self.timeout.timeout.connect(self.probe.kill)
        app = QApplication.instance()
        app.screenAdded.connect(self.watch)
        app.screenRemoved.connect(self.schedule)
        for screen in app.screens():
            self.watch(screen)
        self.fallback()

    def watch(self, screen):
        screen.geometryChanged.connect(self.schedule)
        screen.logicalDotsPerInchChanged.connect(self.schedule)
        self.schedule()

    def schedule(self, *args):
        self.timer.start(250)

    def fallback(self):
        self.populate(
            [
                (
                    s.name() or f"Display {i + 1}",
                    round(s.geometry().width() * s.devicePixelRatio()),
                    s.devicePixelRatio() * 100,
                    s == QApplication.primaryScreen(),
                )
                for i, s in enumerate(QApplication.screens())
            ]
        )

    def detect(self):
        if self.probe.state() != QProcess.NotRunning:
            self.schedule()
        elif shutil.which("kscreen-doctor"):
            self.probe.start("kscreen-doctor", ["-j"])
            self.timeout.start(4000)
        else:
            self.fallback()

    def finished(self, *args):
        self.timeout.stop()
        try:
            self.populate(monitors(bytes(self.probe.readAllStandardOutput()).decode()))
        except (ValueError, KeyError, RuntimeError, TypeError, OverflowError):
            self.fallback()

    def populate(self, items):
        if not items:
            return
        old = self.names.currentText()
        self.names.blockSignals(True)
        self.names.clear()
        primary = 0
        for i, (name, width, pct, main) in enumerate(items):
            self.names.addItem(name, (width, pct))
            if main:
                primary = i
        self.names.setCurrentIndex(
            self.names.findText(old) if self.names.findText(old) >= 0 else primary
        )
        self.names.blockSignals(False)
        self.select()

    def select(self):
        key = self.names.currentText()
        self.auto.blockSignals(True)
        self.auto.setChecked(key not in self.overrides)
        self.auto.blockSignals(False)
        self.scale.setEnabled(not self.auto.isChecked())
        self.scale.blockSignals(True)
        self.scale.setValue(self.overrides.get(key, self.names.currentData()[1]))
        self.scale.blockSignals(False)
        self.changed.emit()

    def toggle(self, on):
        key = self.names.currentText()
        if on:
            self.overrides.pop(key, None)
        else:
            self.overrides[key] = self.scale.value()
        self.select()

    def edit(self, value):
        self.overrides[self.names.currentText()] = value
        self.changed.emit()

    def logical_width(self):
        pixels, pct = self.names.currentData()
        return max(
            1,
            round(
                pixels * 100 / (pct if self.auto.isChecked() else self.scale.value())
            ),
        )
