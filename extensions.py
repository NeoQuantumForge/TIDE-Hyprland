"""One optional page in the original Studio. Nothing is started by opening it."""

from pathlib import Path
import json
from PySide6.QtWidgets import (
    QWidget,
    QGridLayout,
    QVBoxLayout,
    QStackedWidget,
    QCheckBox,
    QComboBox,
    QLineEdit,
    QSpinBox,
    QMessageBox,
    QFileDialog,
)
import atlas
import design
import gallery
import harbor as h
from studio import button, label, row, Recorder


def editor(win, v):
    core = win.core
    s = win.s
    p = s["plus"]
    enabled = p["enabled"]
    picker = QComboBox()
    stack = QStackedWidget()
    v.addWidget(picker)
    v.addWidget(stack)
    win.category = picker

    def page(title, desc):
        picker.addItem(title)
        widget = QWidget()
        box = QVBoxLayout(widget)
        box.setContentsMargins(0, 6, 3, 3)
        box.setSpacing(12)
        note = label(desc, "note")
        note.setWordWrap(True)
        box.addWidget(note)
        stack.addWidget(widget)
        return box

    def select(items, value, fn):
        w = QComboBox()
        w.addItems(items)
        w.setCurrentText(value)
        w.currentTextChanged.connect(fn)
        return w

    def number(key, lo, hi):
        w = QSpinBox()
        w.setRange(lo, hi)
        w.setValue(p[key])
        w.valueChanged.connect(lambda n: p.update({key: n}))
        return w

    def switch(k):
        cb = QCheckBox(h.OPTIONS[k])
        cb.setChecked(enabled[k])
        cb.toggled.connect(lambda on: enabled.update({k: on}))
        return cb

    def wrap(fn):
        def run():
            try:
                fn()
            except Exception as ex:
                QMessageBox.warning(win, "TIDE", str(ex))

        return run

    def choices(box, keys, selected):
        grid = QGridLayout()
        for i, (k, name) in enumerate(keys.items()):
            w = QCheckBox(name)
            w.setChecked(k in selected)
            w.toggled.connect(
                lambda on, k=k: selected.append(k) if on else selected.remove(k)
            )
            grid.addWidget(w, i // 2, i % 2)
        box.addLayout(grid)

    def confirmed(msg):
        return QMessageBox.question(win, "TIDE", msg) == QMessageBox.Yes

    def change(fn):
        if not confirmed(
            "Apply now and reopen Studio? Unapplied edits will be discarded."
        ):
            return
        if win.version != core.LIVE.resolve():
            raise ValueError("Reopen Studio to load newer settings")
        fn()
        core.open_app([core.BIN, "extensions"])
        win.close()

    box = page(
        "Tools  /  Super shortcuts",
        "Everything here is optional. Record a new key or turn off a tool. Your own app shortcuts always win.",
    )
    grid = QGridLayout()
    win.tools = {}
    for i, (k, (_, name, cmd)) in enumerate(h.TOOLS.items()):
        cb = QCheckBox(name)
        cb.setChecked(enabled[k])
        win.tools[k] = cb
        cb.toggled.connect(lambda on, k=k: enabled.update({k: on}))
        field = QLineEdit(p["keys"][k])
        field.setMinimumWidth(172)

        def update(text, k=k, w=field):
            try:
                text = design.key(text)
            except ValueError:
                pass
            p["keys"][k] = text
            busy = text in {c["key"] for c in s["combos"]}
            w.setStyleSheet("color:#ffb680" if busy else "")
            w.setToolTip("In use by your app group" if busy else "")

        field.textChanged.connect(update)
        update(field.text())
        grid.addWidget(cb, i, 0)
        grid.addWidget(field, i, 1)
        grid.addWidget(Recorder(field), i, 2)
    box.addLayout(grid)

    def set_tools(on):
        for cb in win.tools.values():
            cb.setChecked(on)

    box.addLayout(
        row(
            switch("panel_tools"),
            None,
            button("All tools", lambda: set_tools(True)),
            button("All off", lambda: set_tools(False)),
        )
    )
    box.addStretch()

    box = page(
        "Scenes  /  Save & recover",
        "Save the current Studio draft as a named look. Switching restores its layout, widgets, panel, colors and wallpaper. Your shortcut definitions and security settings stay personal.",
    )
    name = QLineEdit()
    name.setPlaceholderText("Scene name")
    group = QComboBox()
    group.addItem("No app group", "")
    for c in s["combos"]:
        if not c["temporary"]:
            group.addItem(c["name"], c["id"])
    scenes = QComboBox()
    scenes.addItems(h.saved(core))
    scenes.setPlaceholderText("No scene selected")
    if scenes.count():
        scenes.setCurrentIndex(0)

    def save():
        design.validate(s)
        target = h.scene_path(core, name.text())
        if target.exists() and not confirmed("Replace this saved scene?"):
            return
        core.atomic(target, json.dumps(h.scene(s, group.currentData()), indent=2))
        if scenes.findText(name.text()) < 0:
            scenes.addItem(name.text())
            for rule in rules:
                rule.addItem(name.text())
        scenes.setCurrentText(name.text())
        win.status.setText("Scene saved locally")

    box.addLayout(row(name, group, button("Save scene", wrap(save), "main")))
    box.addWidget(switch("actions"))
    box.addLayout(
        row(
            scenes,
            button(
                "Switch now",
                wrap(lambda: change(lambda: h.activate(core, scenes.currentText()))),
            ),
            button(
                "Undo last apply", wrap(lambda: change(lambda: core.main(["undo"])))
            ),
        )
    )
    box.addWidget(label("MY SETUP   /   PRIVATE", "section"))

    def remember():
        if confirmed(
            "Replace your personal recovery point with this Studio draft, including permanent shortcuts?"
        ):
            core.checkpoint(s, replace=True)
            win.status.setText("Personal recovery point updated")

    box.addLayout(
        row(
            button("Remember my setup", wrap(remember)),
            button("Restore my setup", wrap(lambda: change(core.recover))),
        )
    )
    box.addWidget(label("AUTOMATION   /   LOCAL ONLY", "section"))
    box.addWidget(switch("automation"))
    rules = []
    for event in h.TRIGGERS:

        def setrule(val, k=event):
            if val == "—":
                p["rules"].pop(k, None)
            else:
                p["rules"][k] = val

        rule = select(["—", *h.saved(core)], p["rules"].get(event, "—"), setrule)
        rules.append(rule)
        box.addLayout(row(label(event), None, rule))
    box.addLayout(
        row(
            label("Morning hour"),
            number("morning", 0, 23),
            None,
            label("Evening hour"),
            number("evening", 0, 23),
        )
    )
    box.addStretch()

    box = page(
        "Wallpapers  /  Displays",
        "Rotation runs only when the interval is above zero. Per-display overrides use still images. The main wallpaper remains the lock screen default.",
    )
    box.addWidget(switch("accent"))
    box.addWidget(switch("no_motion"))
    inventory = gallery.inventory(core)
    folders = list(dict.fromkeys([p["folder"], *inventory.values()]))
    box.addLayout(
        row(
            label("Rotate every (min)"),
            number("rotation", 0, 1440),
            select(folders, p["folder"], lambda f: p.update(folder=f)),
        )
    )
    box.addWidget(switch("per_output"))
    screens = list(
        dict.fromkeys(
            [
                *(i.name() for i in win.screen().virtualSiblings() if i.name()),
                *p["outputs"],
            ]
        )
    )
    for output in screens:
        choices_box = QComboBox()
        choices_box.addItem("Follow main wallpaper", "")
        for key, title in inventory.items():
            choices_box.addItem(title + "   /   " + atlas.title(key), key)
        choices_box.setCurrentIndex(
            max(0, choices_box.findData(p["outputs"].get(output, "")))
        )

        def assign(i, output=output, w=choices_box):
            if i > 0:
                p["outputs"][output] = w.itemData(i)
            else:
                p["outputs"].pop(output, None)

        choices_box.currentIndexChanged.connect(assign)
        box.addLayout(row(label(output), choices_box))
    box.addStretch()

    import bridge

    box = page(
        "Harbor  /  Quickshell",
        "Choose the optional QML panel. Turn it off to restore your Waybar layout. Your original shortcuts, widgets and lock settings stay available.",
    )
    box.addWidget(
        label(
            "Harbor ready"
            if bridge.ready()
            else "Run bash install.sh --packages --shell from the source folder first.",
            "section",
        )
    )
    main_display = QComboBox()
    main_display.addItem("Automatic", "")
    for name in dict.fromkeys([*screens, p["harbor_output"]]):
        if name:
            main_display.addItem(name, name)
    main_display.setCurrentIndex(main_display.findData(p["harbor_output"]))
    main_display.currentIndexChanged.connect(
        lambda i: p.update(harbor_output=main_display.itemData(i))
    )
    box.addLayout(row(label("Main panel and tray"), main_display))
    box.addWidget(label("Tray also needs Show tray in Panel & windows.", "note"))
    for key in bridge.OPTIONS:
        opt = switch(key)
        opt.setEnabled(bridge.ready() or enabled[key])
        box.addWidget(opt)
    box.addStretch()

    box = page(
        "Canvas  /  Widgets",
        "Enable Widget canvas in Tools, choose your tiles and apply. On the canvas, drag and resize each window. Save the arrangement there.",
    )
    box.addWidget(switch("dashboard"))
    choices(box, {k: k for k in h.WIDGETS}, p["widgets"])
    box.addStretch()

    box = page(
        "Privacy  /  Capture & performance",
        "Snapshots stay in memory. Recognition runs locally with Tesseract. Video requires wf-recorder. These features only run on request.",
    )
    for k in ("private", "preview", "files", "ocr", "record", "no_shadow"):
        box.addWidget(switch(k))
    box.addLayout(
        row(
            label("Performance"), select(h.MODES, p["mode"], lambda m: p.update(mode=m))
        )
    )
    box.addWidget(
        label("Personal restores your original effects. Balanced skips blur.", "note")
    )
    box.addWidget(button("Lock screen settings", lambda: win.go(8)))
    box.addStretch()

    box = page(
        "Workspaces  /  Labels",
        "Leave a name blank for a numbered workspace. Labels are optional and follow you into the overview.",
    )
    for n in map(str, range(1, 11)):
        entry = QLineEdit(p["labels"].get(n, ""))
        entry.setMaxLength(24)
        entry.setPlaceholderText("Workspace " + n)

        def rename(txt, n=n):
            if txt.strip():
                p["labels"][n] = txt.strip()
            else:
                p["labels"].pop(n, None)

        entry.textChanged.connect(rename)
        box.addLayout(row(label(n), entry))
    box.addStretch()

    box = page(
        "Pack shelf  /  Community",
        "Browse local packs, import a JSON pack into Scenes or export your draft. Shared packs use bundled art and contain no commands, app groups or display IDs.",
    )
    toggle = switch("library")
    box.addWidget(toggle)
    shelf = QWidget()
    shelf.setVisible(toggle.isChecked())
    toggle.toggled.connect(shelf.setVisible)
    sub = QVBoxLayout(shelf)

    def accept(pack, title):
        h.compose(s, pack, True)
        target = h.scene_path(core, title)
        if not confirmed(
            ("Replace " if target.exists() else "Add ") + title + " in local Scenes?"
        ):
            return
        core.atomic(target, json.dumps(pack, indent=2))
        if scenes.findText(title) < 0:
            scenes.addItem(title)
            for rule in rules:
                rule.addItem(title)
        scenes.setCurrentText(title)
        picker.setCurrentIndex(1)

    def export():
        pack = h.scene(s)
        pack["outputs"] = {}
        pack["labels"] = {}
        h.compose(s, pack, True)
        path = QFileDialog.getSaveFileName(
            win, "Export pack", "My TIDE.json", "Scene (*.json)"
        )[0]
        if path:
            core.atomic(Path(path), json.dumps(pack, indent=2))

    def install():
        path = QFileDialog.getOpenFileName(win, "Import pack", "", "Scene (*.json)")[0]
        if path:
            accept(h.read(Path(path)), Path(path).stem)

    for title, pack in h.read(core.HERE / "packs.json").items():
        sub.addLayout(
            row(
                label(title),
                label(pack["theme"] + "  /  " + pack["palette"]["wall"], "note"),
                None,
                button(
                    "Add to scenes",
                    wrap(lambda pack=pack, title=title: accept(pack, title)),
                ),
            )
        )
    sub.addLayout(
        row(button("Import JSON", wrap(install)), button("Export draft", wrap(export)))
    )
    box.addWidget(shelf)
    box.addStretch()

    box = page(
        "Original shortcuts  /  Disable",
        "Check a built-in shortcut to turn it off. Studio and Lock stay available. Custom group bindings are edited on the Shortcuts page.",
    )
    choices(
        box,
        {
            k: k
            for k in [*design.KEYS, *design.EXTRAS]
            if k not in ("SUPER+I", "SUPER+L")
        },
        p["disabled"],
    )
    box.addStretch()
    picker.currentIndexChanged.connect(stack.setCurrentIndex)
    stack.setCurrentIndex(0)
    # Only the visible category should determine the scrolling height.
    from PySide6.QtWidgets import QSizePolicy

    def resize(n):
        for i in range(stack.count()):
            stack.widget(i).setSizePolicy(
                QSizePolicy.Preferred,
                QSizePolicy.Preferred if n == i else QSizePolicy.Ignored,
            )
        stack.updateGeometry()

    picker.currentIndexChanged.connect(resize)
    resize(0)
