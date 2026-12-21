"""Dusk settings. Qt only runs while the editor is open."""

import configparser
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QDate, QIODevice, QProcess, QRectF, QSaveFile, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from panel_sync import updates, workspace
from panel_sync.board import Board, Pins
from panel_sync.modules import ModuleBrowser
from panel_sync.monitors import MonitorPicker
from panel_sync.options import DEFAULT, LAYOUTS, PAGES, PALETTES, validate
from panel_sync.palette import install_scheme
from panel_sync.placement import NAMES, ZONES, move, positions
from panel_sync.state import default_state_path

CONFIG = (
    Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config")
    / "kde-dusk"
    / "profile.json"
)
STYLE = """
QWidget {background:#141a21;color:#e1e9f2;font-size:14px}
QLabel,QCheckBox {background:transparent}
QLabel#title {font-size:25px;font-weight:600}
QLabel#muted {color:#a3b5c8;font-size:13px}
QLineEdit,QSpinBox,QDoubleSpinBox,QComboBox,QPushButton {padding:7px 10px;border-radius:7px;border:1px solid #354352;background:#222d39;min-height:19px}
QPushButton:hover,QComboBox:hover,QLineEdit:focus {border-color:#8ea8bf;background:#2a3949}
QPushButton#primary {background:#a8c7e4;color:#132434;font-weight:600}
QPushButton#primary:hover {background:#c7e2f8}
QListWidget,QScrollArea {border:none;outline:none}
QListWidget::item {padding:5px;border-radius:7px}
QListWidget::item:selected {background:#344b61;color:#f2f7ff}
QListWidget::item:hover:!selected {background:#212c38}
QCheckBox::indicator {width:22px;height:22px}
QCheckBox::indicator:unchecked {border:1px solid #74869b;border-radius:5px;background:#222d39}
QSpinBox::up-button,QDoubleSpinBox::up-button,QSpinBox::down-button,QDoubleSpinBox::down-button {background:#48596c;width:20px}
QWidget:disabled {color:#75818c}
QToolTip {color:#172534;background:#dbe7f2}
"""


def label(text, kind=""):
    w = QLabel(text)
    w.setObjectName(kind)
    return w


def button(text, action):
    b = QPushButton(text)
    b.clicked.connect(lambda: action())
    return b


def row(parent):
    box = QHBoxLayout()
    parent.addLayout(box)
    return box


class Preview(QWidget):
    changed = Signal(list)

    def item_at(self, point):
        return next((k for k, rect in self.slots.items() if rect.contains(point)), None)

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        self.drag = self.item_at(event.position())
        if self.drag:
            self.setFocus()
            self.setCursor(Qt.ClosedHandCursor)
            self.update()

    def destination(self, point):
        if not self.rect().contains(point.toPoint()):
            return None
        groups = positions(self.values)
        key = self.item_at(point)
        if key:
            z = next(i for i, g in enumerate(groups) if key in g)
            index = groups[z].index(key) + int(point.x() > self.slots[key].center().x())
        else:
            z = min(2, int(point.x() * 3 / self.width()))
            index = sum(point.x() > self.slots[item].center().x() for item in groups[z])
            if not self.bar.contains(point):
                index = len(groups[z])
        return z, index

    def mouseMoveEvent(self, event):
        if self.drag:
            self.target = self.destination(event.position())
            self.update()
        else:
            self.setCursor(
                Qt.OpenHandCursor if self.item_at(event.position()) else Qt.ArrowCursor
            )

    def cancel(self):
        self.drag = self.target = None
        self.unsetCursor()
        self.update()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.cancel()
        else:
            super().keyPressEvent(event)

    def mouseReleaseEvent(self, event):
        if not self.drag:
            return
        k = self.drag
        dest = self.destination(event.position())
        self.cancel()
        if dest:
            current = positions(self.values)
            new = move(current, k, *dest)
            if new != current:
                self.changed.emit(new)

    def __init__(self):
        super().__init__()
        self.setFixedHeight(150)
        self.slots = {}
        self.drag = self.target = None
        self.setFocusPolicy(Qt.ClickFocus)
        self.setMouseTracking(True)
        self.setToolTip(
            "Drag a panel widget to move it. Edit individual launchers in Pinned apps."
        )
        self.values = DEFAULT
        self.logical = 1

    def paintEvent(self, event):
        o = self.values
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        g = QLinearGradient(0, h, w, 0)
        g.setColorAt(0, QColor(o["View"]))
        g.setColorAt(0.56, QColor(o["Focus"]))
        g.setColorAt(1, QColor(o["Selection"]))
        p.setBrush(g)
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(QRectF(0, 0, w, h), 12, 12)
        width = w * o["width"] / 100
        gap = w - width
        off = o["offset"] * w / self.logical
        x = {"left": off, "center": gap / 2 + off, "right": gap - off}[o["alignment"]]
        zoom = max(0.7,min(1.45,2200/self.logical))
        size = min(72, (16 + o["height"] * 0.51)*zoom)
        pad = 10 if o["floating"] else 0
        y = pad if o["edge"] == "top" else h - pad - size
        area = QRectF(x, y, width, size)
        bg = QColor(o["Window"])
        bg.setAlpha({"opaque": 255, "adaptive": 225, "translucent": 196}[o["opacity"]])
        p.setBrush(bg)
        radius = 10 if pad else 0
        p.drawRoundedRect(area, radius, radius)
        self.bar = area
        self.slots = {}
        p.save()
        p.setClipRect(area)
        mid = y + size / 2
        pos = x + 13
        t = "21:48" + (":36" if o["showSeconds"] == "Always" else "")
        if o["showLocalTimezone"]:
            t += " UTC"
        if o["showDate"]:
            t += "  " + QDate.currentDate().toString(
                {
                    "shortDate": "dd/MM/yy",
                    "longDate": "ddd d MMM",
                    "isoDate": "yyyy-MM-dd",
                    "custom": o["customDateFormat"],
                }[o["dateFormat"]]
            )
        font = QFont() if o["autoFontAndSize"] else QFont(o["fontFamily"])
        font.setPixelSize(13 if o["autoFontAndSize"] else o["fontSize"] + 3)
        font.setBold(o["boldText"])
        font.setItalic(o["italicText"])
        p.setFont(font)
        glyphs = {
            "launcher": "⠿",
            "pager": "▥",
            "tray": "⌃  ◉  ◒",
            "media": "◀ Ⅱ ▶",
            "desktop": "▯",
            "calendar": "▦",
            "notifications": "♢",
            "clipboard": "▣",
            "trash": "♲",
            "devicenotifier": "◈",
            "windowlist": "☰",
            "appmenu": "Menu",
            "keyboardlayout": "EN",
            "activitypager": "◇",
            "minimizeall": "⇩",
            "lock_logout": "⏻",
            "clock": t,
        }
        groups = positions(o)
        pins = o["pins"]
        count = 4 if pins is None else max(1, min(8, len(pins)))
        d = min(24, size * 0.48 / zoom)
        step = (
            d + 5 + o["iconSpacing"] * 3 + (16 if o["tasks"] == "Text and icons" else 0)
        )
        widths = {
            k: p.fontMetrics().horizontalAdvance(text) + 15
            for k, text in glyphs.items()
        }
        widths["tasks"] = count * step + 5
        sizes = [sum(widths[k] for k in group) for group in groups]
        scale = min(zoom, max(0.1, (width - 10) / max(1, sum(sizes))))
        logical = width / scale
        middle = max(
            sizes[0] + 5,
            min((logical - sizes[1]) / 2, logical - sizes[2] - sizes[1] - 5),
        )
        p.translate(x, mid)
        p.scale(scale, scale)
        for group, pos in zip(groups, [5, middle, logical - sizes[2] - 5]):
            for key in group:
                self.slots[key] = QRectF(x + pos * scale, y, widths[key] * scale, size)
                if key == "tasks":
                    for i in range(count):
                        c = ["#9fc9eb", "#d99f84", "#b1a5df", "#7cc1b1"][i % 4]
                        p.setBrush(QColor(c))
                        p.setPen(Qt.NoPen)
                        x0 = pos + 4 + step * i
                        p.drawRoundedRect(QRectF(x0, -d / 2, d, d), 5, 5)
                        if pins:
                            p.setPen(QColor("#162536"))
                            text = (
                                pins[i]
                                .removesuffix(".desktop")
                                .split(".")[-1]
                                .split("/")[-1]
                                .split(":")[-1]
                            )
                            p.drawText(
                                QRectF(x0, -d / 2, d, d),
                                Qt.AlignCenter,
                                text[:1].upper(),
                            )
                        if o["tasks"] == "Text and icons":
                            p.fillRect(QRectF(x0 + d + 3, -1, 14, 3), QColor(o["Text"]))
                else:
                    p.setPen(QColor(o["Focus"] if key == "launcher" else o["Text"]))
                    p.setFont(font if key == "clock" else QApplication.font())
                    p.drawText(
                        QRectF(pos, -size / 2, widths[key], size),
                        Qt.AlignCenter,
                        glyphs[key],
                    )
                pos += widths[key]
        p.restore()
        if self.drag in self.slots:
            p.setPen(QColor("#a8d6ff"))
            p.setBrush(QColor(155, 205, 255, 55))
            p.drawRoundedRect(self.slots[self.drag], 6, 6)
            for z, name in enumerate(ZONES):
                active = self.target and self.target[0] == z
                p.setBrush(QColor("#375d7b" if active else "#1a2939"))
                p.setPen(QColor("#ace0ff" if active else "#698298"))
                target = QRectF(
                    z * w / 3 + 5, h - 54 if o["edge"] == "top" else 10, w / 3 - 10, 43
                )
                p.drawRoundedRect(target, 7, 7)
                p.setPen(QColor("#edf6ff"))
                p.drawText(
                    target,
                    Qt.AlignCenter,
                    (NAMES[self.drag] + " → " if active else "") + name,
                )
            if self.target:
                z, i = self.target
                group = groups[z]
                if group:
                    dx = (
                        self.slots[group[i]].left()
                        if i < len(group)
                        else self.slots[group[-1]].right()
                    )
                    p.fillRect(QRectF(dx - 1, y, 3, size), QColor("#c1e6ff"))
        p.end()


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Dusk Settings")
        self.resize(1100, 855)
        self.setMinimumSize(810, 610)
        self.job = None
        self.values = DEFAULT.copy()
        self.saved = json.loads(json.dumps(self.values))
        self.widgets = {}
        self.rows = {}
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        body = row(root)
        body.setSpacing(25)
        side = QVBoxLayout()
        body.addLayout(side)
        side.addWidget(label("Dusk", "title"))
        side.addWidget(label("Plasma settings", "muted"))
        side.addSpacing(10)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Find a setting…")
        self.search.setClearButtonEnabled(True)
        self.search.setFixedWidth(184)
        side.addWidget(self.search)
        self.nav = QListWidget()
        self.nav.setFixedWidth(184)
        self.pages = {
            "Layouts": [],
            "Positions": [],
            "Pinned apps": [],
            **PAGES,
            **workspace.SECTIONS,
            "KDE modules": [],
            "Updates": [],
            "Recovery": [],
        }
        self.nav.addItems(list(self.pages))
        self.flags = {}
        self.history = []
        side.addWidget(self.nav, 1)
        for title, action in [
            ("Import profile", self.load),
            ("Export profile", self.export),
            ("Reset to Dusk", lambda: self.set_values(DEFAULT)),
        ]:
            side.addWidget(button(title, action))
        main = QVBoxLayout()
        body.addLayout(main, 1)
        head = row(main)
        self.title = label("Layouts", "title")
        head.addWidget(self.title, 1)
        self.monitor = MonitorPicker()
        head.addWidget(self.monitor)
        self.preview = Preview()
        self.preview.changed.connect(self.place)
        main.addWidget(self.preview)
        self.summary = label("", "muted")
        main.addWidget(self.summary)
        area = QScrollArea()
        area.setWidgetResizable(True)
        main.addWidget(area, 1)
        self.area = area
        content = QWidget()
        area.setWidget(content)
        form = QVBoxLayout(content)
        form.setContentsMargins(0, 10, 10, 10)
        self.sections = {}
        self.desktopbar = QWidget()
        db = QHBoxLayout(self.desktopbar)
        db.setContentsMargins(0, 0, 0, 0)
        self.staged = label("", "muted")
        db.addWidget(self.staged, 1)
        self.readbutton = button("Read current page", self.read_page)
        db.addWidget(self.readbutton)
        db.addWidget(button("Clear selection", self.clear_desktop))
        db.addWidget(button("Review desktop changes…", self.review))
        main.addWidget(self.desktopbar)
        for page in self.pages:
            container = QWidget()
            self.sections[page] = container
            form.addWidget(container)
            col = QVBoxLayout(container)
            col.setContentsMargins(0, 0, 0, 0)
            col.setSpacing(10)
            if page == "Layouts":
                col.addWidget(
                    label(
                        "Choose a starting point. Your colours stay in place.", "muted"
                    )
                )
                for name, detail in zip(
                    LAYOUTS,
                    [
                        "Original floating bar with a centred clock",
                        "Larger icons and a shorter bottom panel",
                        "Full-width bar with a desktop pager",
                        "Auto-hide and dedicated media controls",
                        "Compact workspace without a task list",
                        "Labelled windows and a desktop shortcut",
                    ],
                ):
                    line = row(col)
                    b = button(name, lambda n=name: self.layout_choice(n))
                    b.setFixedWidth(115)
                    line.addWidget(b)
                    line.addWidget(label(detail, "muted"), 1)
            if page == "Positions":
                col.addWidget(
                    label(
                        "Drag between columns or reorder within one. The first item in each column sits furthest left.",
                        "muted",
                    )
                )
                self.board = Board()
                self.board.changed.connect(self.place)
                col.addWidget(self.board)
                line = row(col)
                self.undo = button("Undo move", self.undo_position)
                line.addWidget(self.undo)
                line.addWidget(
                    button("Add or hide widgets", lambda: self.go("Widgets"))
                )
                line.addWidget(
                    button("Arrange pinned apps", lambda: self.go("Pinned apps"))
                )
                col.addWidget(
                    label(
                        "Keyboard    Arrow keys select a widget. Ctrl + arrows move it. Esc cancels a drag.",
                        "muted",
                    )
                )
            if page == "KDE modules":
                col.addWidget(ModuleBrowser())
            if page == "Pinned apps":
                self.pinbox = Pins()
                self.pinbox.changed.connect(lambda pins: self.change("pins", pins))
                col.addWidget(self.pinbox)
            if page in workspace.SECTIONS:
                note = label(
                    "Select a row to include it. Unchecked values are suggestions. Review compares your choices with KDE.",
                    "muted",
                )
                note.setWordWrap(True)
                col.addWidget(note)
            if page == "Updates":
                col.addWidget(label(f"Dusk Settings   {updates.VERSION}", "title"))
                installed = (
                    Path(__file__).parent.parent.resolve()
                    == (updates.ROOT / updates.ASSET).resolve()
                )
                info = label(
                    "Stable GitHub releases from SeanCreations15/kde-dusk. The editor updates on the next launch. The separate panel sync service stays unchanged."
                    if installed
                    else "Run ./install-settings.sh and open the installed editor to enable updates.",
                    "muted",
                )
                info.setWordWrap(True)
                col.addWidget(info)
                auto = QCheckBox(
                    "Automatically download stable releases once a day when opened"
                )
                marker = updates.ROOT / "automatic"
                auto.setChecked(marker.exists())
                auto.setEnabled(installed)
                auto.toggled.connect(self.automatic_updates)
                col.addWidget(auto)
                manual = button(
                    "Check and download update",
                    lambda: self.start(
                        sys.executable, ["-m", "panel_sync.updates", "check"]
                    ),
                )
                manual.setEnabled(installed)
                col.addWidget(manual)
                col.addWidget(
                    label(
                        "Rollback with ~/.local/bin/dusk-settings --rollback", "muted"
                    )
                )
                if installed and marker.exists():
                    QProcess.startDetached(
                        sys.executable, ["-m", "panel_sync.updates", "auto"]
                    )
            if page == "Recovery":
                col.addWidget(button("Restore desktop settings…", self.restore_desktop))
                msg = label(
                    "Every panel change saves a snapshot. Restoring replaces widgets on connected panels with matching IDs. Only open your own snapshots. For complete recovery, keep an offline backup of both Plasma configuration files."
                )
                msg.setWordWrap(True)
                col.addWidget(msg)
                col.addWidget(button("Restore panel snapshot…", self.restore))
                col.addWidget(button("Check panel sync", self.doctor))
            if page == "Colours":
                line = row(col)
                for name in PALETTES:
                    line.addWidget(button(name, lambda n=name: self.palette_choice(n)))
                col.addWidget(
                    button("Install and activate KDE colour scheme…", self.colours)
                )
            for entry in self.pages[page]:
                key, text, default, *spec = entry
                wrap = QWidget()
                line = QHBoxLayout(wrap)
                line.setContentsMargins(2, 2, 2, 2)
                if page in workspace.SECTIONS:
                    flag = QCheckBox(text)
                    self.flags[key] = flag
                    line.addWidget(flag, 1)
                    flag.toggled.connect(lambda on, k=key: self.include(k, on))
                else:
                    line.addWidget(label(text), 1)
                if isinstance(default, bool):
                    control = QCheckBox()
                    if page in workspace.SECTIONS:
                        control.setFixedWidth(210)
                        control.toggled.connect(
                            lambda on, c=control: c.setText("On" if on else "Off")
                        )
                    signal = control.toggled
                elif isinstance(default, (int, float)):
                    control = (
                        QDoubleSpinBox() if isinstance(default, float) else QSpinBox()
                    )
                    if isinstance(default, float):
                        control.setDecimals(2 if key in workspace.FIELDS else 1)
                        control.setSingleStep(0.01 if key in workspace.FIELDS else 0.1)
                    control.setRange(*spec[0])
                    signal = control.valueChanged
                elif spec:
                    control = QComboBox()
                    control.addItems(spec[0])
                    signal = control.currentTextChanged
                elif default.startswith("#"):
                    control = button("", lambda k=key: self.pick(k))
                    signal = None
                else:
                    control = QLineEdit()
                    control.setMaxLength(80)
                    signal = control.textChanged
                if signal is not None:
                    signal.connect(lambda value, k=key: self.change(k, value))
                control.setAccessibleName(text)
                if not isinstance(control, QCheckBox):
                    control.setFixedWidth(210)
                line.addWidget(control)
                col.addWidget(wrap)
                self.widgets[key] = control
                self.rows[key] = wrap
        form.addStretch()
        foot = row(root)
        self.status = label("", "muted")
        foot.addWidget(self.status, 1)
        foot.addWidget(button("Save profile", self.save))
        self.checkbutton = button("Check panels", lambda: self.panel(False))
        foot.addWidget(self.checkbutton)
        apply = button("Apply panels…", lambda: self.panel(True))
        apply.setObjectName("primary")
        foot.addWidget(apply)
        self.applybutton = apply
        self.nav.currentTextChanged.connect(self.navigate)
        self.search.textChanged.connect(self.filter)
        self.monitor.changed.connect(self.refresh)
        self.nav.setCurrentRow(0)
        self.set_values(DEFAULT)
        if CONFIG.exists():
            try:
                self.set_values(json.loads(CONFIG.read_text()))
                self.saved = json.loads(json.dumps(self.values))
                self.refresh()
            except (
                RuntimeError,
                OSError,
                ValueError,
                OverflowError,
                KeyError,
                configparser.Error,
                subprocess.SubprocessError,
            ) as error:
                self.error(error)

    def error(self, error):
        QMessageBox.warning(self, "Dusk", str(error))

    def go(self, page):
        self.nav.setCurrentRow(list(self.pages).index(page))
        self.search.clear()

    def place(self, groups):
        self.history = (self.history + [positions(self.values)])[-30:]
        self.apply_positions(groups)

    def undo_position(self):
        if self.history:
            self.apply_positions(self.history.pop())

    def apply_positions(self, groups):
        self.values["zones"] = groups
        for z, group in enumerate(groups):
            if "clock" in group:
                self.values["clock"] = ZONES[z]
                c = self.widgets["clock"]
                c.blockSignals(True)
                c.setCurrentText(ZONES[z])
                c.blockSignals(False)
        self.refresh()

    def include(self, key, on):
        w = self.widgets[key]
        w.setEnabled(on)
        if on:
            value = (
                w.isChecked()
                if isinstance(w, QCheckBox)
                else w.currentText()
                if isinstance(w, QComboBox)
                else w.value()
            )
            self.change(key, value)
        else:
            self.values["desktopChanges"].pop(key, None)
            self.refresh()

    def read_page(self):
        # Never overwrite an explicitly staged draft while inspecting current values.
        try:
            missing = 0
            for key, text, default, *spec in workspace.SECTIONS[
                self.nav.currentItem().text()
            ]:
                if self.flags[key].isChecked():
                    continue
                raw = workspace.read(key)
                if raw is None:
                    missing += 1
                    continue
                c = self.widgets[key]
                if isinstance(c, QCheckBox):
                    c.setChecked(raw.lower() in ("true", "1", "yes", "on"))
                elif isinstance(c, QComboBox):
                    if c.findText(raw) < 0:
                        missing += 1
                    else:
                        c.setCurrentText(raw)
                else:
                    c.setValue(type(default)(raw))
            self.status.setText(
                f"Read unchecked rows • {missing} inherited or unavailable"
            )
        except (
            RuntimeError,
            OSError,
            ValueError,
            OverflowError,
            KeyError,
            configparser.Error,
            subprocess.SubprocessError,
        ) as error:
            self.error(error)

    def clear_desktop(self):
        for flag in self.flags.values():
            flag.setChecked(False)

    def restore_desktop(self):
        path = QFileDialog.getOpenFileName(
            self,
            "Restore Dusk desktop backup",
            str(workspace.recovery_dir()),
            "JSON (*.json)",
        )[0]
        if path:
            self.review(path)

    def review(self, path=None):
        try:
            desired = (
                workspace.restore_values(path)
                if path
                else workspace.encode(self.values["desktopChanges"])
            )
            changes = workspace.plan(desired)
            if not changes:
                QMessageBox.information(self, "Desktop", "No changes to apply.")
                return
            dialog = QDialog(self)
            dialog.resize(590, 390)
            dialog.setWindowTitle("Review desktop settings")
            col = QVBoxLayout(dialog)
            col.addWidget(label(f"{len(changes)} desktop changes", "title"))
            details = QPlainTextEdit()
            details.setReadOnly(True)
            details.setPlainText(
                "\n\n".join(
                    f"{workspace.FIELDS[k][1]}    {old if old is not None else 'Inherited'} → {new if new is not None else 'Inherited'}"
                    for k, (old, new) in changes.items()
                )
            )
            col.addWidget(details)
            note = label(
                "Dusk saves a backup first. Some changes require signing in again.",
                "muted",
            )
            note.setWordWrap(True)
            col.addWidget(note)
            line = row(col)
            line.addWidget(button("Cancel", dialog.reject))
            line.addWidget(button("Apply desktop changes", dialog.accept))
            if not dialog.exec():
                return
            backup = workspace.commit(changes)
            QMessageBox.information(
                self,
                "Desktop",
                f"Settings written. Sign out and back in if needed.\nBackup saved to {backup}",
            )
        except (
            RuntimeError,
            OSError,
            ValueError,
            OverflowError,
            KeyError,
            configparser.Error,
            subprocess.SubprocessError,
        ) as error:
            self.error(error)

    def navigate(self, page):
        self.search.clear()
        self.filter("")

    def filter(self, query):
        query = query.strip().lower()
        active = self.nav.currentItem().text()
        count = 0
        desktop = active in workspace.SECTIONS and not query
        for page, section in self.sections.items():
            visible = False
            if (
                query
                and page in ("Positions", "Pinned apps")
                and query
                in (
                    "positions drag move widgets"
                    if page == "Positions"
                    else "pinned apps launchers"
                )
            ):
                visible = True
                count += 1
            for key, text, *_ in self.pages[page]:
                match = query in (page + " " + text + " " + key).lower()
                self.rows[key].setVisible(match)
                visible |= match
                count += int(match)
            section.setVisible(visible if query else page == active)
            desktop |= bool(query and visible and page in workspace.SECTIONS)
        self.readbutton.setVisible(active in workspace.SECTIONS and not query)
        self.desktopbar.setVisible(desktop)
        self.preview.setVisible(
            not desktop and (active != "KDE modules" or bool(query))
        )
        self.summary.setVisible(not self.preview.isHidden())
        self.monitor.setVisible(not self.preview.isHidden())
        for b in (self.applybutton, self.checkbutton):
            b.setVisible((not desktop and active != "KDE modules") or bool(query))
        self.title.setText(f"{count} settings" if query else active)
        self.area.verticalScrollBar().setValue(0)

    def layout_choice(self, name):
        colors = {k: self.values[k] for k, *_ in PAGES["Colours"]}
        self.set_values(
            DEFAULT
            | LAYOUTS[name]
            | colors
            | {k: self.values[k] for k in ("pins", "desktopChanges")}
        )

    def palette_choice(self, name):
        self.set_values(
            self.values | {k: DEFAULT[k] for k, *_ in PAGES["Colours"]} | PALETTES[name]
        )

    def pick(self, key):
        c = QColorDialog.getColor(QColor(self.values[key]), self)
        if c.isValid():
            self.change(key, c.name())
            self.swatch(key)

    def swatch(self, k):
        c = self.values[k]
        self.widgets[k].setText(c.upper())
        self.widgets[k].setStyleSheet(f"border-left: 50px solid {c}")

    def set_values(self, data):
        self.values = validate(data)
        self.values["desktopChanges"] = self.values["desktopChanges"].copy()
        self.history.clear()
        for k, w in self.widgets.items():
            w.blockSignals(True)
            if k in self.flags:
                v = self.values["desktopChanges"].get(k, workspace.FIELDS[k][2])
                flag = self.flags[k]
                flag.blockSignals(True)
                flag.setChecked(k in self.values["desktopChanges"])
                flag.blockSignals(False)
                w.setEnabled(flag.isChecked())
                if isinstance(w, QCheckBox):
                    w.setText("On" if v else "Off")
            else:
                v = self.values[k]
            if isinstance(w, QCheckBox):
                w.setChecked(v)
            elif isinstance(w, QComboBox):
                w.setCurrentText(v)
            elif isinstance(w, QLineEdit):
                w.setText(v)
            elif isinstance(w, QPushButton):
                self.swatch(k)
            else:
                w.setValue(v)
            w.blockSignals(False)
        self.refresh()

    def change(self, k, v):
        if k in self.flags:
            if self.flags[k].isChecked():
                self.values["desktopChanges"][k] = v
        else:
            self.values[k] = v
        if k in NAMES:
            self.history.clear()
            if self.values["zones"]:
                self.values["zones"] = positions(self.values)
        self.refresh()

    def refresh(self):
        o = self.values
        self.board.set_groups(positions(o))
        self.undo.setEnabled(bool(self.history))
        self.pinbox.sync(o["pins"], o["tasks"] == "Hidden")
        self.staged.setText(f"{len(o['desktopChanges'])} selected")
        self.preview.values = o
        length = self.monitor.logical_width()
        self.preview.logical = length
        self.preview.update()
        self.summary.setText(
            f"Drag widgets to move   ·   {int(length * o['width'] / 100 + 0.5)} × {o['height']} logical px   ·   {o['edge'].title()}   ·   {o['opacity'].title()}"
        )
        for k in ["fontSize", "fontFamily", "boldText", "italicText"]:
            self.widgets[k].setEnabled(not o["autoFontAndSize"])
        self.widgets["dateFormat"].setEnabled(o["showDate"])
        self.widgets["customDateFormat"].setEnabled(
            o["showDate"] and o["dateFormat"] == "custom"
        )
        self.status.setText(
            "Unsaved profile" if self.values != self.saved else "Profile unchanged"
        )

    def load(self):
        path = QFileDialog.getOpenFileName(
            self, "Import Dusk profile", "", "JSON (*.json)"
        )[0]
        if path:
            try:
                self.set_values(json.loads(Path(path).read_text()))
            except (
                RuntimeError,
                OSError,
                ValueError,
                OverflowError,
                KeyError,
                configparser.Error,
                subprocess.SubprocessError,
            ) as error:
                self.error(error)

    def export(self):
        path = QFileDialog.getSaveFileName(
            self, "Export Dusk profile", "dusk.json", "JSON (*.json)"
        )[0]
        if path:
            self.save(Path(path))

    def save(self, path=CONFIG):
        try:
            data = json.dumps(validate(self.values), indent=2).encode()
            path.parent.mkdir(exist_ok=True, parents=True)
            f = QSaveFile(str(path))
            if (
                not f.open(QIODevice.WriteOnly)
                or f.write(data) != len(data)
                or not f.commit()
            ):
                raise OSError(f.errorString())
            if path == CONFIG:
                self.saved = json.loads(json.dumps(self.values))
            self.status.setText(
                "Profile saved" if path == CONFIG else "Profile exported"
            )
            return True
        except (
            RuntimeError,
            OSError,
            ValueError,
            OverflowError,
            KeyError,
            configparser.Error,
            subprocess.SubprocessError,
        ) as error:
            self.error(error)
        return False

    def confirm(self, text):
        return (
            QMessageBox.question(
                self,
                "Dusk",
                text,
                QMessageBox.Yes | QMessageBox.Cancel,
                QMessageBox.Cancel,
            )
            == QMessageBox.Yes
        )

    def panel(self, apply):
        if self.job:
            return
        pins = self.values["pins"]
        pin_note = (
            f" This replaces the pinned apps with {len(pins)} entries."
            if pins is not None and self.values["tasks"] != "Hidden"
            else ""
        )
        if apply and not self.confirm(
            "Replace widgets on all connected panels? Custom widgets and tray settings can be lost. A snapshot will be saved first. Colours and desktop changes are applied separately."
            + pin_note
        ):
            return
        self.temp = tempfile.TemporaryDirectory()
        path = Path(self.temp.name) / "settings.json"
        if self.save(path):
            self.start(
                sys.executable,
                ["-m", "panel_sync.dusk", "--profile", str(path)]
                + (["--apply"] if apply else []),
            )

    def restore(self):
        path = QFileDialog.getOpenFileName(
            self,
            "Restore snapshot",
            str(default_state_path().parent / "dusk"),
            "JSON (*.json)",
        )[0]
        if path and self.confirm(
            "Replace all current panel widgets with this trusted snapshot?"
        ):
            self.start(
                sys.executable, ["-m", "panel_sync.dusk", "--restore", path, "--apply"]
            )

    def colours(self):
        if self.job or not self.confirm(
            "Install this scheme and change KDE colours for the whole session? You can switch back in System Settings → Colours."
        ):
            return
        try:
            name = install_scheme(validate(self.values))
            self.start("plasma-apply-colorscheme", [name])
        except (
            RuntimeError,
            OSError,
            ValueError,
            OverflowError,
            KeyError,
            configparser.Error,
            subprocess.SubprocessError,
        ) as error:
            self.error(error)

    def automatic_updates(self, on):
        marker = updates.ROOT / "automatic"
        try:
            if on:
                marker.touch()
                QProcess.startDetached(
                    sys.executable, ["-m", "panel_sync.updates", "auto"]
                )
            else:
                marker.unlink(missing_ok=True)
        except OSError as error:
            self.error(error)

    def doctor(self):
        self.start(str(Path.home() / ".local/bin/panel-sync"), ["doctor"])

    def start(self, program, args):
        if self.job:
            return
        self.job = QProcess(self)
        self.job.setProcessChannelMode(QProcess.MergedChannels)
        self.job.finished.connect(self.finished)
        self.job.errorOccurred.connect(self.failed)
        self.setEnabled(False)
        self.status.setText("Working…")
        self.job.start(program, args)

    def failed(self, error):
        if error == QProcess.FailedToStart:
            self.finished(1)

    def finished(self, code, *args):
        job = self.job
        self.job = None
        self.setEnabled(True)
        self.refresh()
        message = bytes(job.readAll()).decode(errors="replace").strip()
        if code:
            self.error(message or job.errorString())
        else:
            QMessageBox.information(self, "Dusk", message or "Done")
        job.deleteLater()

    def closeEvent(self, event):
        if self.job or (
            self.values != self.saved
            and not self.confirm(
                "Close without saving this profile? Applied desktop changes will remain."
            )
        ):
            event.ignore()
        else:
            event.accept()


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    app.setWindowIcon(QIcon.fromTheme("preferences-desktop-theme"))
    window = Window()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
