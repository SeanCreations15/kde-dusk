"""Accessible drop targets for panel positions and a native list for launcher pins."""

import functools
import operator
import subprocess
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QStandardPaths, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QCompleter,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from panel_sync.placement import NAMES, ZONES, check_pins, move
from panel_sync.plasma import PlasmaClient
from panel_sync.state import default_state_path, read_state


class Board(QWidget):
    changed = Signal(list)
    stride = 45
    top = 42

    def __init__(self):
        super().__init__()
        self.groups = [[], [], []]
        self.selected = self.drag = self.target = None
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.setAccessibleName(
            "Widget positions. Tab to focus. Arrow keys select. Ctrl and arrows move."
        )
        self.setToolTip("Drag a widget or select it and press Ctrl + arrow keys.")
        self.setMinimumWidth(460)

    def set_groups(self, groups):
        self.groups = groups
        flat = functools.reduce(operator.iadd, groups, [])
        if self.selected not in flat:
            self.selected = flat[0] if flat else None
        self.setFixedHeight(
            self.top + self.stride * max(2, max(map(len, groups)) + 1) + 4
        )
        self.update()

    def zone_rect(self, z):
        return QRectF(
            z * self.width() / 3 + 3, 2, self.width() / 3 - 6, self.height() - 5
        )

    def card(self, z, i):
        r = self.zone_rect(z)
        return QRectF(
            r.x() + 8, self.top + i * self.stride, r.width() - 16, self.stride - 7
        )

    def hit(self, point):
        for z, group in enumerate(self.groups):
            for i, k in enumerate(group):
                if self.card(z, i).contains(point):
                    return k
        return None

    def drop_at(self, point):
        for z, g in enumerate(self.groups):
            if self.zone_rect(z).contains(point):
                return z, sum(
                    point.y() > self.card(z, i).center().y() for i in range(len(g))
                )
        return None

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        for z, group in enumerate(self.groups):
            active = self.target and self.target[0] == z
            r = self.zone_rect(z)
            p.setBrush(QColor("#20394d" if active else "#19232e"))
            p.setPen(
                QPen(
                    QColor(
                        "#92cfff" if active else "#48627a" if self.drag else "#303f4e"
                    ),
                    1,
                )
            )
            p.drawRoundedRect(r, 10, 10)
            p.setPen(QColor("#b3cde4"))
            p.drawText(
                r.adjusted(13, 0, -12, 38 - r.height()), Qt.AlignVCenter, ZONES[z]
            )
            for i, key in enumerate(group):
                card = self.card(z, i)
                selected = self.selected == key
                p.setBrush(QColor("#3a536a" if selected else "#263543"))
                p.setPen(QColor("#91c7f3" if selected else "#354a60"))
                p.drawRoundedRect(card, 6, 6)
                p.setPen(QColor("#94afc6"))
                for dx in [10, 14]:
                    for dy in [-5, 0, 5]:
                        p.drawEllipse(
                            QPointF(card.left() + dx, card.center().y() + dy), 0.9, 0.9
                        )
                p.setPen(QColor("#a2b2c1" if self.drag == key else "#edf4fb"))
                p.drawText(
                    card.adjusted(25, 0, -4, 0),
                    Qt.AlignVCenter,
                    p.fontMetrics().elidedText(
                        NAMES[key], Qt.ElideRight, int(card.width() - 30)
                    ),
                )
            gap = self.card(z, len(group))
            p.setPen(
                QPen(QColor("#67849d" if self.drag else "#3b5267"), 1, Qt.DashLine)
            )
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(gap, 6, 6)
            p.setPen(QColor("#aac8df" if self.drag else "#829ab1"))
            p.drawText(gap, Qt.AlignCenter, "Drop here" if self.drag else "Move here")
            if active:
                mark = self.card(*self.target)
                p.fillRect(
                    QRectF(mark.x(), mark.top() - 5, mark.width(), 3), QColor("#9fdaff")
                )
        p.end()

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        key = self.hit(event.position())
        if key:
            self.selected = self.drag = key
            self.setCursor(Qt.ClosedHandCursor)
            self.update()
        elif (
            self.selected
            and (dest := self.drop_at(event.position()))
            and self.card(dest[0], len(self.groups[dest[0]])).contains(event.position())
        ):
            self.place(self.selected, *dest)

    def mouseMoveEvent(self, event):
        if self.drag:
            self.target = self.drop_at(event.position())
            self.update()
        else:
            self.setCursor(
                Qt.OpenHandCursor if self.hit(event.position()) else Qt.ArrowCursor
            )

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        key = self.drag
        self.drag = self.target = None
        self.unsetCursor()
        if key and (dest := self.drop_at(event.position())):
            self.place(key, *dest)
        self.update()

    def place(self, key, z, i):
        groups = move(self.groups, key, z, i)
        if groups != self.groups:
            self.changed.emit(groups)

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key_Escape:
            self.drag = self.target = None
            self.unsetCursor()
            self.update()
            return
        if (
            key not in (Qt.Key_Right, Qt.Key_Left, Qt.Key_Up, Qt.Key_Down)
            or not self.selected
        ):
            return super().keyPressEvent(event)
        direction = 1 if key in (Qt.Key_Right, Qt.Key_Down) else -1
        if event.modifiers() & Qt.ControlModifier:
            z = next(i for i, g in enumerate(self.groups) if self.selected in g)
            if key in (Qt.Key_Right, Qt.Key_Left):
                if 0 <= z + direction < 3:
                    self.place(
                        self.selected, z + direction, len(self.groups[z + direction])
                    )
            else:
                i = self.groups[z].index(self.selected)
                if 0 <= i + direction < len(self.groups[z]):
                    self.place(self.selected, z, i + (-1 if direction < 0 else 2))
        else:
            keys = functools.reduce(operator.iadd, self.groups, [])
            self.selected = keys[(keys.index(self.selected) + direction) % len(keys)]
            self.update()


def app_names():
    apps = {}
    for root in QStandardPaths.standardLocations(QStandardPaths.ApplicationsLocation):
        for path in sorted(Path(root).glob("*.desktop")):
            try:
                check_pins(["applications:" + path.name])
                text = (
                    path.read_text(errors="replace")
                    .split("[Desktop Entry]", 1)[1]
                    .split("\n[", 1)[0]
                )
                keys = dict(
                    line.split("=", 1) for line in text.splitlines() if "=" in line
                )
                if (
                    keys.get("Type") == "Application"
                    and keys.get("NoDisplay", "false").lower() != "true"
                    and keys.get("Hidden", "false").lower() != "true"
                ):
                    apps.setdefault(
                        "applications:" + path.name,
                        (keys.get("Name", path.stem), keys.get("Icon", "")),
                    )
            except (OSError, ValueError, IndexError):
                continue
    return apps


class Pins(QWidget):
    changed = Signal(object)

    def __init__(self):
        super().__init__()
        self.apps = None
        self.pins = None
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        self.info = QLabel()
        self.info.setWordWrap(True)
        col.addWidget(self.info)
        line = QHBoxLayout()
        col.addLayout(line)
        for caption, callback in [
            ("Load primary pins", self.read),
            ("Start empty", lambda: self.replace([])),
            ("Keep Plasma pins", lambda: self.replace(None)),
        ]:
            b = QPushButton(caption)
            b.clicked.connect(callback)
            line.addWidget(b)
        self.editor = QWidget()
        col.addWidget(self.editor)
        body = QVBoxLayout(self.editor)
        body.setContentsMargins(0, 0, 0, 0)
        add = QHBoxLayout()
        body.addLayout(add)
        self.combo = QComboBox()
        self.combo.setEditable(True)
        self.combo.setInsertPolicy(QComboBox.NoInsert)
        self.combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo.setAccessibleName("Find an installed application")
        add.addWidget(self.combo, 1)
        b = QPushButton("Add app")
        b.clicked.connect(self.add)
        add.addWidget(b)
        self.list = QListWidget()
        self.list.setAccessibleName("Pinned applications in display order")
        self.list.setMinimumHeight(200)
        self.list.setDragDropMode(QAbstractItemView.InternalMove)
        self.list.setDefaultDropAction(Qt.MoveAction)
        self.list.setDropIndicatorShown(True)
        self.list.model().rowsMoved.connect(self.reordered)
        body.addWidget(self.list)
        line = QHBoxLayout()
        body.addLayout(line)
        for text, step in [("Move up", -1), ("Move down", 1), ("Remove", 0)]:
            b = QPushButton(text)
            b.clicked.connect(lambda _, s=step: self.step(s))
            line.addWidget(b)

    def showEvent(self, event):
        if self.apps is None:
            self.apps = app_names()
            for key, (name, icon) in sorted(
                self.apps.items(), key=lambda entry: entry[1][0].lower()
            ):
                self.combo.addItem(QIcon.fromTheme(icon), name, key)
            self.combo.completer().setFilterMode(Qt.MatchContains)
            self.combo.completer().setCompletionMode(QCompleter.PopupCompletion)
            self.populate()

    def sync(self, pins, hidden):
        self.info.setText(
            "Enable the task manager in Widgets to display these apps."
            if hidden
            else "Keep existing pins, or load the primary list to edit it. Starting empty replaces all pins when applied."
            if pins is None
            else f"{len(pins)} pins • Drag to reorder. Apply panels will replace the pin list on all displays."
        )
        self.editor.setVisible(pins is not None)
        if pins != self.pins:
            self.pins = pins
            self.populate()

    def populate(self):
        self.list.clear()
        for key in self.pins or []:
            name, icon = (self.apps or {}).get(key, (key, ""))
            item = QListWidgetItem(QIcon.fromTheme(icon), name)
            item.setData(Qt.UserRole, key)
            item.setToolTip(key)
            item.setFlags(item.flags() & ~Qt.ItemIsDropEnabled)
            self.list.addItem(item)

    def read(self):
        try:
            client = PlasmaClient()
            screen = client.display_layout().primary_screen
            manager = next(
                (
                    m
                    for m in client.task_managers(read_state(default_state_path()))
                    if m.screen == screen
                ),
                None,
            )
            if manager is None:
                raise ValueError("No task manager on the primary screen.")
            self.replace([s for s in manager.launchers.split(",") if s])
        except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as error:
            QMessageBox.warning(self, "Load pins", str(error))

    def replace(self, pins):
        try:
            check_pins(pins)
        except ValueError as error:
            QMessageBox.warning(self, "Pinned apps", str(error))
            return
        self.changed.emit(pins)

    def reordered(self, *_):
        self.pins = [
            self.list.item(i).data(Qt.UserRole) for i in range(self.list.count())
        ]
        self.changed.emit(self.pins)

    def add(self):
        key = self.combo.currentData()
        if not key or self.combo.currentText() != self.combo.itemText(
            self.combo.currentIndex()
        ):
            QMessageBox.information(
                self, "Pinned apps", "Choose an installed app from the list."
            )
        elif key not in self.pins:
            self.replace(self.pins + [key])
            self.list.setCurrentRow(len(self.pins) - 1)
        else:
            self.list.setCurrentRow(self.pins.index(key))

    def step(self, step):
        i = self.list.currentRow()
        if i < 0 or not 0 <= i + step < len(self.pins):
            return
        pins = self.pins.copy()
        key = pins.pop(i)
        if step:
            pins.insert(i + step, key)
        self.replace(pins)
        self.list.setCurrentRow(min(i + step, len(pins) - 1))
