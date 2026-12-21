"""Access additional system-specific KDE control modules through the local registry."""

import re
import shutil

from PySide6.QtCore import QProcess, Qt
from PySide6.QtWidgets import (
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


def modules(output):
    result = {}
    for line in output.splitlines():
        match = re.fullmatch(r"\s*([\w.][\w.-]*)\s+-\s+(.+)", line)
        if match:
            name, description = match.groups()
            result[name] = description.strip()
    return sorted(result.items(), key=lambda pair: pair[1].lower())


class ModuleBrowser(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        note = QLabel(
            "Open an installed KDE module in its own window. Changes made there are managed by KDE and are outside Dusk profiles."
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        self.find = QLineEdit()
        self.find.setPlaceholderText("Find a KDE module — shortcuts, fonts, wallpaper…")
        self.find.setClearButtonEnabled(True)
        layout.addWidget(self.find)
        self.items = QListWidget()
        self.items.setMinimumHeight(220)
        layout.addWidget(self.items)
        self.find.textChanged.connect(self.filter)
        self.items.itemActivated.connect(self.open)
        b = QPushButton("Open System Settings")
        b.clicked.connect(lambda: self.launch("systemsettings", []))
        layout.addWidget(b)
        self.process = None
        self.registry = []

    def showEvent(self, event):
        if self.process is not None:
            return
        self.process = QProcess(self)
        if not shutil.which("kcmshell6"):
            self.filter("")
            return
        self.process.finished.connect(self.ready)
        self.process.start("kcmshell6", ["--list"])

    def ready(self, *args):
        self.registry = modules(
            bytes(self.process.readAllStandardOutput()).decode(errors="replace")
        )
        self.filter(self.find.text())

    def filter(self, text):
        self.items.clear()
        for module, desc in self.registry:
            if text.casefold() in f"{module} {desc}".casefold():
                item = QListWidgetItem(desc)
                item.setToolTip(module)
                item.setData(Qt.UserRole, module)
                self.items.addItem(item)
        if not self.items.count():
            self.items.addItem(
                "No matching modules"
                if self.registry
                else "KDE module list unavailable. Try System Settings."
            )

    def open(self, item):
        module = item.data(Qt.UserRole)
        if module:
            self.launch("kcmshell6", [module])

    def launch(self, command, args):
        if not shutil.which(command) or not QProcess.startDetached(command, args)[0]:
            QMessageBox.warning(self, "KDE modules", f"Unable to start {command}.")
