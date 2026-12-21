"""Dusk settings. Qt only runs while the editor is open."""

import json
import os
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QDate, QIODevice, QProcess, QRectF, QSaveFile, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from panel_sync.options import DEFAULT, LAYOUTS, PAGES, PALETTES, validate
from panel_sync.palette import install_scheme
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
QListWidget::item {padding:12px;border-radius:7px}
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
    def __init__(self):
        super().__init__()
        self.setFixedHeight(150)
        self.values = DEFAULT
        self.logical = 2743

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
        size = min(72, 16 + o["height"] * 0.51)
        pad = 10 if o["floating"] else 0
        y = pad if o["edge"] == "top" else h - pad - size
        area = QRectF(x, y, width, size)
        bg = QColor(o["Window"])
        bg.setAlpha({"opaque": 255, "adaptive": 225, "translucent": 196}[o["opacity"]])
        p.setBrush(bg)
        radius = 10 if pad else 0
        p.drawRoundedRect(area, radius, radius)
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
        tw = p.fontMetrics().horizontalAdvance(t)
        if o["clock"] == "Left":
            pos += tw + 14
        if o["launcher"] != "Hidden":
            p.setBrush(QColor(o["Focus"]))
            for a in [0, 8]:
                for b in [0, 8]:
                    p.drawRoundedRect(QRectF(pos + a, mid - 7 + b, 6, 6), 2, 2)
            pos += 29
        if o["pager"]:
            p.setBrush(QColor(o["Hover"]))
            p.drawRoundedRect(QRectF(pos, mid - 5, 21, 10), 3, 3)
            pos += 31
        if o["tasks"] != "Hidden":
            for color in ["#9fc9eb", "#d99f84", "#b1a5df", "#7cc1b1"]:
                p.setBrush(QColor(color))
                d = min(24, size * 0.48)
                p.drawRoundedRect(QRectF(pos, mid - d / 2, d, d), 5, 5)
                pos += d + 5 + o["iconSpacing"] * 3
                if o["tasks"] == "Text and icons":
                    p.setBrush(QColor(o["Text"]))
                    p.drawRoundedRect(QRectF(pos, mid - 2, 18, 4), 2, 2)
                    pos += 27
        p.setPen(QColor(o["Text"]))
        if o["clock"] != "Hidden":
            left = {
                "Left": x + 12,
                "Right": x + width - tw - 14,
                "Centre": x + (width - tw) / 2,
            }[o["clock"]]
            p.drawText(QRectF(left, y, tw + 3, size), Qt.AlignVCenter, t)
        p.setFont(QApplication.font())
        right = tw + 15 if o["clock"] == "Right" else 0
        icons = (
            ("◀ Ⅱ ▶    " if o["media"] else "")
            + ("⌃   ◉   ◒" if o["tray"] else "")
            + ("   ▯" if o["desktop"] else "")
        )
        p.drawText(
            area.adjusted(0, 0, -13 - right, 0), Qt.AlignRight | Qt.AlignVCenter, icons
        )
        p.end()


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Dusk Settings")
        self.resize(1020, 790)
        self.setMinimumSize(810, 610)
        self.job = None
        self.values = DEFAULT.copy()
        self.saved = self.values.copy()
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
        self.nav.addItems(["Layouts", *PAGES, "Recovery"])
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
        self.screen = QComboBox()
        self.screen.addItems(["Centre   ·   140%", "Side   ·   195%"])
        head.addWidget(self.screen)
        self.preview = Preview()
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
        for page in ["Layouts", *PAGES, "Recovery"]:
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
            if page == "Recovery":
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
            for entry in PAGES.get(page, []):
                key, text, default, *spec = entry
                wrap = QWidget()
                line = QHBoxLayout(wrap)
                line.setContentsMargins(2, 2, 2, 2)
                line.addWidget(label(text), 1)
                if isinstance(default, bool):
                    control = QCheckBox()
                    signal = control.toggled
                elif isinstance(default, (int, float)):
                    control = (
                        QDoubleSpinBox() if isinstance(default, float) else QSpinBox()
                    )
                    if isinstance(default, float):
                        control.setDecimals(1)
                        control.setSingleStep(0.1)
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
        foot.addWidget(button("Check panels", lambda: self.panel(False)))
        apply = button("Apply panels…", lambda: self.panel(True))
        apply.setObjectName("primary")
        foot.addWidget(apply)
        self.nav.currentTextChanged.connect(self.navigate)
        self.search.textChanged.connect(self.filter)
        self.screen.currentIndexChanged.connect(self.refresh)
        self.nav.setCurrentRow(0)
        self.set_values(DEFAULT)
        if CONFIG.exists():
            try:
                self.set_values(json.loads(CONFIG.read_text()))
                self.saved = self.values.copy()
                self.refresh()
            except Exception as error:
                self.error(error)

    def error(self, error):
        QMessageBox.warning(self, "Dusk", str(error))

    def navigate(self, page):
        self.search.clear()
        self.filter("")

    def filter(self, query):
        query = query.strip().lower()
        active = self.nav.currentItem().text()
        count = 0
        for page, section in self.sections.items():
            visible = False
            for key, text, *_ in PAGES.get(page, []):
                match = query in (page + " " + text + " " + key).lower()
                self.rows[key].setVisible(match)
                visible |= match
                count += int(match)
            section.setVisible(visible if query else page == active)
        self.title.setText(f"{count} settings" if query else active)
        self.area.verticalScrollBar().setValue(0)

    def layout_choice(self, name):
        colors = {k: self.values[k] for k, *_ in PAGES["Colours"]}
        self.set_values(DEFAULT | LAYOUTS[name] | colors)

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
        for k, w in self.widgets.items():
            w.blockSignals(True)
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
        self.values[k] = v
        self.refresh()

    def refresh(self):
        o = self.values
        self.preview.values = o
        length = 1969 if self.screen.currentIndex() else 2743
        self.preview.logical = length
        self.preview.update()
        self.summary.setText(
            f"Illustration   ·   {int(length * o['width'] / 100 + 0.5)} × {o['height']} logical px   ·   {o['edge'].title()}   ·   {o['opacity'].title()}"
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
            except Exception as error:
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
                self.saved = self.values.copy()
            self.status.setText(
                "Profile saved" if path == CONFIG else "Profile exported"
            )
            return True
        except Exception as error:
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
        if apply and not self.confirm(
            "Replace widgets on all connected panels? Custom widgets and tray settings can be lost. A snapshot will be saved first. Colours are applied separately."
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
        except Exception as error:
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
