"""Optional graphical front end for the same installer used at a TTY."""

from pathlib import Path
import os, shlex, shutil, subprocess
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QPlainTextEdit,
    QCheckBox,
    QMessageBox,
)
import platforms
from studio import button, label, row, stylesheet

SOURCE = Path(__file__).resolve().parent


def command(flags):
    valid = {"--shell", "--packages", "--extras", "--collections", "--activate"}
    if set(flags) - valid:
        raise ValueError("Unknown package selection")
    opts = list(dict.fromkeys(flags))
    if "--extras" in opts and "--packages" not in opts:
        opts.insert(0, "--packages")
    return ["bash", str(SOURCE / "install.sh"), *opts]


class Setup(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("surface")
        self.setWindowTitle("TIDE  /  Setup")
        self.setStyleSheet(stylesheet("#85e9ca"))
        self.resize(810, 680)
        v = QVBoxLayout(self)
        v.setContentsMargins(30, 25, 30, 25)
        v.addWidget(label("≋   TIDE    /    HORIZON", "section"))
        v.addWidget(label("Plan your installation · " + platforms.detect(), "title"))
        self.options = {}
        for flag, title in [
            ("--packages", "Install dependencies (full system upgrade on Arch)"),
            (
                "--shell",
                "Build Harbor and the Rust resource reader. Waybar stays selected.",
            ),
            (
                "--extras",
                "Add recording, OCR and PulseAudio tools. Includes package installation.",
            ),
            (
                "--collections",
                "Download external collections after installation. Large download.",
            ),
            ("--activate", "Back up and replace an existing Hyprland entry point"),
        ]:
            b = QCheckBox(title)
            b.toggled.connect(self.update_plan)
            self.options[flag] = b
            v.addWidget(b)
        v.addWidget(label("REVIEW    /    COMMAND AND PACKAGE LIST", "section"))
        self.plan = QPlainTextEdit()
        self.plan.setReadOnly(True)
        v.addWidget(self.plan)
        self.message = label("", "note")
        self.message.setWordWrap(True)
        v.addWidget(self.message)
        v.addLayout(
            row(
                button(
                    "Copy command",
                    lambda: QApplication.clipboard().setText(shlex.join(self.cmd)),
                ),
                None,
                button("Run in terminal", self.run, "main"),
            )
        )
        self.update_plan()

    def update_plan(self):
        if platforms.detect() not in platforms.FAMILIES:
            self.plan.setPlainText("This distribution has no installer profile.")
            self.cmd = []
            return
        self.cmd = command([k for k, x in self.options.items() if x.isChecked()])
        data = subprocess.check_output([*self.cmd, "--list"], text=True, timeout=5)
        self.plan.setPlainText(
            shlex.join(self.cmd) + "\n\n" + "   ·   ".join(data.splitlines())
        )
        self.message.setText(
            "Review only on this desktop. Log out and use a TTY for activation or upgrades."
            if os.getenv("HYPRLAND_INSTANCE_SIGNATURE")
            else "Back up your settings first. Only package installation requests administrator privileges."
        )

    def run(self):
        if (
            os.geteuid() == 0
            or os.getenv("HYPRLAND_INSTANCE_SIGNATURE")
            or platforms.detect() not in platforms.FAMILIES
        ):
            return QMessageBox.warning(
                self,
                "Setup",
                "Run as a normal user on a supported system outside Hyprland.",
            )
        terminal = next(
            (t for t in ("kitty", "konsole", "gnome-terminal") if shutil.which(t)), None
        )
        if not terminal:
            return QMessageBox.warning(
                self, "Setup", "Copy the command into a TTY or another terminal."
            )
        if (
            QMessageBox.question(
                self, "TIDE", "Run the reviewed command now?\n" + shlex.join(self.cmd)
            )
            != QMessageBox.Yes
        ):
            return
        launch = {
            "kitty": ["kitty", "--hold"],
            "konsole": ["konsole", "--hold", "-e"],
            "gnome-terminal": ["gnome-terminal", "--"],
        }
        subprocess.Popen(launch[terminal] + self.cmd, cwd=SOURCE)


if __name__ == "__main__":
    app = QApplication(["tide-setup"])
    win = Setup()
    win.show()
    app.exec()
