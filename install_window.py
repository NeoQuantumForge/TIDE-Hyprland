"""Unprivileged graphical setup for the TIDE live session."""

import json
import os
from pathlib import Path
import sys
from PySide6.QtCore import Qt, QProcess, QTimer
from PySide6.QtGui import QPixmap, QShortcut, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QComboBox,
    QCheckBox,
    QProgressBar,
    QStackedWidget,
    QScrollArea,
    QFormLayout,
    QPlainTextEdit,
)
import tide_install as ti

STYLE = """
QWidget {background:#0d1920; color:#eaf5f4; font:15px 'Noto Sans';}
QLabel#brand {color:#7ce6cc;font:bold 14px 'monospace';letter-spacing:2px;}
QLabel#title {font-size:27px;font-weight:600;}
QLabel#muted {color:#a7c0c6;}
QLabel#alert {color:#ffb897;}
QLineEdit,QComboBox,QPlainTextEdit {background:#152932;border:1px solid #37525e;border-radius:7px;padding:7px;}
QLineEdit:focus,QComboBox:focus,QPushButton:focus {border:2px solid #80e9ce;}
QPushButton {background:#213941;border:1px solid transparent;border-radius:8px;padding:10px 19px;font-weight:600;}
QPushButton#primary {background:#80e9ce;color:#09271f;}
QPushButton#erase {background:#ffa985;color:#3f1606;}
QPushButton:hover {background:#37505a;}
QPushButton:disabled {color:#728f97;background:#19292f;}
QProgressBar {background:#24414a;border:none;border-radius:3px;}
QProgressBar::chunk {background:#73e0c8;border-radius:3px;}
QCheckBox {spacing:10px;}
"""


def label(text, style="muted"):
    w = QLabel(text)
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setWordWrap(True)
    w.setObjectName(style)
    return w


def button(text, action):
    b = QPushButton(text)
    b.clicked.connect(action)
    return b


class Setup(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Install TIDE • Arch Linux")
        self.setStyleSheet(STYLE)
        self.resize(750, 565)
        self.busy = False
        self.page = -1
        self.qa = (
            Path("/sys/class/dmi/id/product_name").exists()
            and Path("/sys/class/dmi/id/product_name").read_text().strip() == "TIDE-QA"
        )
        base = QVBoxLayout(self)
        base.setContentsMargins(32, 24, 32, 24)
        base.setSpacing(12)
        header = QHBoxLayout()
        header.addWidget(label("T I D E   /   H O R I Z O N", "brand"), 1)
        self.count = label("")
        header.addWidget(self.count)
        base.addLayout(header)
        self.title = label("", "title")
        base.addWidget(self.title)
        self.pages = QStackedWidget()
        viewport = QScrollArea()
        viewport.setWidgetResizable(True)
        viewport.setFrameShape(QScrollArea.Shape.NoFrame)
        viewport.setWidget(self.pages)
        base.addWidget(viewport, 1)
        compact = (
            self.screen().availableGeometry().width() < 800
            or self.screen().availableGeometry().height() < 610
        )
        if compact:
            base.setContentsMargins(14, 10, 14, 10)
            base.setSpacing(5)
            self.resize(560, 390)
            self.setStyleSheet(
                STYLE
                + "QWidget {font-size:13px;} QLabel#title {font-size:20px;} QPushButton {padding:6px 10px;}"
            )

        def page():
            w = QWidget()
            self.pages.addWidget(w)
            row = QVBoxLayout(w)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(12)
            return row

        welcome = page()
        art = QLabel()
        pix = QPixmap(str(Path(__file__).with_name("Coast.png")))
        if not pix.isNull():
            scaled = pix.scaled(
                680,
                145,
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            art.setPixmap(
                scaled.copy(
                    (scaled.width() - 680) // 2, (scaled.height() - 145) // 2, 680, 145
                )
            )
        art.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if not compact:
            welcome.addWidget(art)
        welcome.addWidget(
            label(
                "Aurelian   /   Coast wallpaper   ·   Lagoon colors   ·   Waybar   ·   Workspaces 1–5",
                "",
            )
        )
        welcome.addWidget(
            label(
                "Install offline or close this window to explore the live desktop. Open Install TIDE from the app launcher to return."
            )
        )
        welcome.addWidget(
            label(
                "Installation erases one whole internal disk. Back up your files first. No dual boot or disk encryption.",
                "alert",
            )
        )
        disk = page()
        disk.addWidget(
            label(
                "Choose a dedicated disk of at least 32 GiB. USB, mounted and busy disks are excluded."
            )
        )
        bar = QHBoxLayout()
        self.drive = QComboBox()
        self.drive.setMinimumWidth(260 if compact else 380)
        self.drive.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.drive.currentIndexChanged.connect(self.describe)
        bar.addWidget(self.drive, 1)
        bar.addWidget(button("Refresh", self.refresh))
        disk.addLayout(bar)
        self.info = label("", "")
        disk.addWidget(self.info)
        disk.addStretch()
        disk.addWidget(
            label(
                "New layout   /   GPT  ·  BIOS boot  ·  1 GiB EFI  ·  remaining space for ext4"
            )
        )
        account = page()
        form = QFormLayout()
        form.setSpacing(9)
        self.user = QLineEdit()
        self.host = QLineEdit("tide-pc")
        self.password = QLineEdit()
        self.repeat = QLineEdit()
        self.zone = QComboBox()
        self.zone.addItems(sorted(ti.zoneinfo.available_timezones()))
        self.zone.setCurrentText("Asia/Karachi")
        for field in (self.password, self.repeat):
            field.setEchoMode(QLineEdit.EchoMode.Password)
            field.setMaxLength(128)
        for title, field in [
            ("Username", self.user),
            ("Computer name", self.host),
            ("Password", self.password),
            ("Repeat password", self.repeat),
            ("Time zone", self.zone),
        ]:
            form.addRow(title, field)
        account.addLayout(form)
        account.addWidget(
            label(
                "English (US)  ·  US keyboard  ·  Administrator with sudo\nUse 12–128 printable ASCII characters without colons or outer spaces."
            )
        )
        review = page()
        self.summary = label("", "")
        review.addWidget(self.summary)
        self.ack = QCheckBox(
            "I have a backup and accept permanent loss of this disk’s contents."
        )
        review.addWidget(self.ack)
        self.instruction = label("", "alert")
        review.addWidget(self.instruction)
        self.confirm = QLineEdit()
        self.confirm.setPlaceholderText("Type the confirmation exactly")
        review.addWidget(self.confirm)
        review.addStretch()
        work = page()
        self.status = label("", "")
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(8)
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setMaximumBlockCount(60)
        work.addWidget(self.status)
        work.addWidget(self.progress)
        work.addWidget(self.details)
        self.error = label("", "alert")
        base.addWidget(self.error)
        nav = QHBoxLayout()
        self.back = button("Back", self.previous)
        self.cancel = button("Try live desktop", self.close)
        self.go = button("Continue", self.advance)
        for w in (self.cancel, self.back, self.go):
            nav.addWidget(w)
            if w == self.cancel:
                nav.addStretch()
        base.addLayout(nav)
        self.enter = QShortcut(QKeySequence("Return"), self)
        self.enter.activated.connect(self.advance)
        self.show_page(0)

    def mark(self, text):
        if self.qa:
            print("TIDE_SETUP", text, flush=True)

    def show_page(self, n):
        self.page = n
        self.title.setText(
            [
                "Install Arch Linux with TIDE",
                "Choose the installation disk",
                "Create your account",
                "Review before erasing",
                "Installing TIDE",
            ][n]
        )
        self.count.setText(("UEFI" if ti.UEFI else "BIOS") + f"    /    {n + 1} of 5")
        self.error.clear()
        self.pages.setCurrentIndex(n)
        self.back.setVisible(0 < n < 4)
        self.cancel.setVisible(n != 4)
        self.cancel.setText("Try live desktop" if n == 0 else "Cancel")
        self.go.setText(
            [
                "Start setup",
                "Continue",
                "Review",
                "Erase disk and install",
                "Installing…",
            ][n]
        )
        self.go.setObjectName("erase" if n == 3 else "primary")
        self.go.setEnabled(n != 4)
        self.go.style().unpolish(self.go)
        self.go.style().polish(self.go)
        if n == 1:
            self.refresh()
        if n == 3:
            self.confirm.clear()
            self.ack.setChecked(False)
            self.summary.setText(
                self.description()
                + "\n\n"
                + self.user.text()
                + "  @  "
                + self.host.text()
                + "   ·   "
                + self.zone.currentText()
                + "\nArch Linux   /   Aurelian   /   English (US)   /   Unencrypted ext4"
            )
            self.instruction.setText(
                "All partitions and files will be lost. Type  “"
                + ti.phrase(self.drive.currentData())
                + "”  to continue."
            )
        focus = [self.go, self.drive, self.user, self.ack, self.details][n]
        QTimer.singleShot(150, focus, lambda: focus.setFocus())
        self.mark(str(n))

    def refresh(self):
        self.drive.clear()
        self.drive.addItem("Select a disk…", None)
        try:
            for d in ti.disks():
                self.drive.addItem(
                    f"{d['path']}    {d['model']}    {d['size'] / ti.GiB:.1f} GiB", d
                )
            self.describe()
        except Exception as exc:
            self.error.setText(str(exc)[:190])

    def description(self):
        d = self.drive.currentData()
        return (
            self.drive.currentText()
            + "\nSerial   "
            + (d["serial"] or "Unavailable")
            + "\nExisting partitions   "
            + (", ".join(d["partitions"]) or "None")
        )

    def describe(self):
        self.info.setText(
            self.description()
            if self.drive.currentData()
            else (
                "No eligible disks. Check the storage controller and disk capacity."
                if self.drive.count() <= 1
                else "No disk selected."
            )
        )

    def previous(self):
        if 0 < self.page < 4:
            self.show_page(self.page - 1)

    def advance(self):
        if self.busy or self.page == 4:
            return
        try:
            if self.page == 1:
                ti.need(self.drive.currentData(), "Select a disk first.")
            if self.page >= 2:
                ti.need(
                    self.password.text() == self.repeat.text(),
                    "Passwords do not match.",
                )
                ti.validate_account(
                    self.user.text(),
                    self.host.text(),
                    self.password.text(),
                    self.zone.currentText(),
                )
            if self.page < 3:
                self.show_page(self.page + 1)
                return
            req = dict(
                user=self.user.text(),
                host=self.host.text(),
                password=self.password.text(),
                zone=self.zone.currentText(),
                disk=self.drive.currentData(),
                ack=self.ack.isChecked(),
                confirm=self.confirm.text(),
            )
            ti.validate(req, ti.disks())
            self.busy = True
            self.show_page(4)
            self.password.clear()
            self.repeat.clear()
            self.progress.setValue(0)
            self.status.setText(
                "Keep the computer on and the installation media connected."
            )
            self.proc = QProcess(self)
            self.proc.readyReadStandardOutput.connect(self.read)
            self.proc.finished.connect(self.finish)
            self.proc.start(
                "/usr/bin/sudo",
                [
                    "-n",
                    "/usr/bin/python3",
                    "-I",
                    "-B",
                    "/opt/tide/tide_install.py",
                    "--install",
                ],
            )
            if not self.proc.waitForStarted(5000):
                self.finish(1)
                return
            self.proc.write((json.dumps(req) + "\n").encode())
            self.proc.closeWriteChannel()
        except Exception as exc:
            self.error.setText(str(exc)[:190])
            self.mark("ERROR " + str(exc)[:190])

    def read(self):
        while self.proc.canReadLine():
            value, line = json.loads(bytes(self.proc.readLine()))
            self.details.appendPlainText(line)
            if value >= 0:
                self.progress.setValue(value)
            self.mark(str(value) + " " + line)

    def finish(self, code, *_):
        self.read()
        self.busy = False
        success = code == 0 and self.progress.value() == 100
        if not success:
            message = bytes(self.proc.readAllStandardError()).decode(errors="replace")[
                -1200:
            ]
            self.details.appendPlainText(message)
            self.mark("FAILED " + message)
        self.title.setText("TIDE is installed" if success else "Installation stopped")
        self.status.setText(
            "Shut down, remove the installer, then boot from disk. Sign in on tty1 to launch Aurelian."
            if success
            else "Review the error below. If writing started, the disk may be incomplete."
        )
        self.cancel.setText("Return to desktop")
        self.cancel.setVisible(True)
        if success:
            self.go.setText("Shut down")
            self.go.clicked.disconnect()
            self.go.clicked.connect(lambda: ti.run("systemctl", "poweroff"))
            self.go.setEnabled(True)
            self.mark("DONE")
        else:
            self.go.hide()

    def closeEvent(self, e):
        if self.busy:
            e.ignore()
        else:
            e.accept()


if __name__ == "__main__":
    if os.geteuid() == 0:
        sys.exit("Start the graphical installer as the live user.")
    app = QApplication(sys.argv)
    window = Setup()
    window.show()
    sys.exit(app.exec())
