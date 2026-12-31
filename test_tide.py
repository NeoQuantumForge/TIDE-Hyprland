"""Isolated integration suite. No changes to your real desktop."""

import json
import os
import subprocess as sp
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sandbox = tempfile.TemporaryDirectory()
home = Path(sandbox.name)
os.environ.update(
    HOME=str(home),
    XDG_RUNTIME_DIR=str(home / "runtime"),
    QT_QPA_PLATFORM="offscreen",
    XDG_CONFIG_HOME=str(home / ".config"),
)
os.environ.pop("HYPRLAND_INSTANCE_SIGNATURE", None)
(home / "runtime").mkdir(mode=0o700)
import design as d
import tide as t
import pinboard
import studio
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

APP = QApplication(["tide-tests"])


class TestTide(unittest.TestCase):
    def setUp(self):
        self.s = d.defaults()

    def test_16_real_parsers(self):
        for i, name in enumerate(d.THEMES):
            with self.subTest(theme=name):
                s = self.s
                s["theme"] = name
                s["choices"]["Layout"] = d.OPTIONS["Layout"][i % 2]
                s["choices"]["Panel"] = d.OPTIONS["Panel"][i % 2]
                s["flags"]["Blur"] = i % 2 == 0
                g = t.apply(s)
                self.assertEqual(t.state()["theme"], name)
                self.assertTrue((g / "wall.png").is_file())
                self.assertEqual(
                    json.loads((g / "bar.json").read_text())["position"],
                    s["choices"]["Panel"].lower(),
                )
                sp.run(["rofi", "-rasi-validate", g / "theme.rasi"], check=True)

    def test_bad_lua(self):
        path = home / "invalid.lua"
        path.write_text("hl.window_rule({name='bad',xyz_wrong=true})")
        with self.assertRaises(RuntimeError):
            t.check(path)

    def test_shortcuts(self):
        self.assertEqual(d.key("alt+Win+control+enter"), "SUPER+CTRL+ALT+RETURN")
        for k in (
            "super + i",
            "WIN+1",
            "Ctrl+;",
            "super+shift+x",
            "A",
            "meta+shift+shift+s",
            "SUPER+Q",
            "SUPER+B",
        ):
            with self.subTest(k=k):
                self.s["combos"][0]["key"] = k
                with self.assertRaises(ValueError):
                    d.validate(self.s)

    def test_argv(self):
        self.assertEqual(
            d.commands('10: echo "one two" "$(touch invalid)"\nkitty'),
            [(10, ["echo", "one two", "$(touch invalid)"]), (0, ["kitty"])],
        )
        for lines in ("", "11: firefox", "kitty '"):
            with self.assertRaises(ValueError):
                d.commands(lines)
        self.s["combos"][0]["lines"] = "echo 'marker; $HOME'"
        self.assertNotIn("marker", d.lua(self.s))

    def test_id_injection(self):
        self.s["combos"][0]["id"] = ";rm"
        with self.assertRaises(ValueError):
            d.lua(self.s)

    def test_isolated_session(self):
        t.apply(self.s)
        c = dict(
            name="personal",
            id="a" * 12,
            key="Super+Ctrl+X",
            lines="echo secret-marker",
            temporary=True,
            login=False,
        )
        self.s["combos"].append(c)
        with self.assertRaises(ValueError):
            t.apply(self.s)
        with patch.dict(os.environ, HYPRLAND_INSTANCE_SIGNATURE="s_1"):
            gen = t.apply(self.s, refresh=False)
            self.assertNotIn("secret-marker", (gen / "settings.json").read_text())
            self.assertNotIn("a" * 12, (gen / "desktop.lua").read_text())
            self.assertIn("a" * 12, (t.runtime() / "keys.lua").read_text())
            self.assertEqual(t.state()["combos"][-1], c)
            self.assertEqual(
                (t.runtime() / "session.json").stat().st_mode & 0o777, 0o600
            )
            c["login"] = True
            with self.assertRaises(ValueError):
                d.validate(self.s)
        with patch.dict(os.environ, HYPRLAND_INSTANCE_SIGNATURE="s_2"):
            self.assertEqual(t.state()["combos"], d.defaults()["combos"])

    def test_undo_and_stale_editor(self):
        old = t.apply(self.s)
        t.main(["theme", "Nebula"])
        with self.assertRaises(ValueError):
            t.apply(self.s, old)
        t.main(["undo"])
        self.assertEqual(t.state()["theme"], "Lagoon")

    def test_failed_reload_restores(self):
        old = t.apply(self.s)
        t.atomic(t.ENTRY, t.LOADER)
        try:
            with (
                patch.dict(os.environ, HYPRLAND_INSTANCE_SIGNATURE="rollback"),
                patch.object(
                    t, "reload", side_effect=RuntimeError("simulated IPC failure")
                ),
            ):
                with self.assertRaises(RuntimeError):
                    t.apply(self.s)
                self.assertEqual(t.LIVE.resolve(), old)
                self.assertFalse((t.runtime() / "keys.lua").exists())
        finally:
            t.ENTRY.unlink()

    def test_install_restore(self):
        t.atomic(t.ENTRY, "-- my existing setup\n")
        with self.assertRaises(ValueError):
            t.install()
        t.install(True)
        t.install()
        self.assertTrue(os.access(t.BIN, os.X_OK))
        self.assertTrue((t.LIVE / "wall.png").resolve().is_relative_to(home))
        sp.run([t.BIN, "theme", "Cedar"], check=True)
        self.assertEqual(t.state()["theme"], "Cedar")
        t.restore()
        self.assertEqual(t.ENTRY.read_text(), "-- my existing setup\n")
        t.ENTRY.unlink()
        t.install()
        t.restore()
        self.assertFalse(t.ENTRY.exists())

    def test_gui_editor(self):
        t.apply(self.s)
        w = studio.Studio(t)
        w.show()
        for i in range(5):
            w.go(i)
            APP.processEvents()
            self.assertEqual(w.stack.currentIndex(), i)
        dlg = studio.Edit(w, {})
        dlg.show()
        APP.processEvents()
        self.assertEqual(dlg.hotkey.text(), "SUPER+D")
        QTest.mouseClick(dlg.record, Qt.LeftButton)
        QTest.keyClick(dlg.record, Qt.Key_J, Qt.MetaModifier | Qt.ControlModifier)
        self.assertEqual(dlg.hotkey.text(), "SUPER+CTRL+J")
        dlg.ws.setValue(3)
        dlg.append()
        dlg.temp.setChecked(True)
        self.assertFalse(dlg.login.isEnabled())
        dlg.save()
        self.assertEqual(dlg.result_data["lines"], "3: kitty")
        dlg.close()
        w.close()

    def test_import_and_switch(self):
        t.apply(self.s)
        w = studio.Studio(t)
        w.swatches["Kitsune"].click()
        token = studio.imported(t.wall("Rain"), t.ROOT)
        w.set_wall(token)
        self.assertTrue(w.save())
        self.assertEqual(t.state()["themes"]["Kitsune"]["wall"], token)
        self.assertEqual(t.state()["themes"]["Lagoon"]["wall"], "Coast")
        with self.assertRaises(ValueError):
            studio.imported(t.HERE / "tide.py", t.ROOT)
        w.close()

    def test_image_controls(self):
        for name in d.WALLS:
            pic = pinboard.read(t.wall(name))
            pin = pinboard.Pin(pic)
            pin.show()
            APP.processEvents()
            self.assertTrue(pin.windowFlags() & Qt.FramelessWindowHint)
            pin.scale_to(320)
            APP.processEvents()
            self.assertEqual(pin.width(), 320)
            self.assertAlmostEqual(
                pin.height(), 320 * pic.height() / pic.width(), delta=1
            )
            QTest.keyClick(pin, Qt.Key_Minus)
            self.assertLess(pin.width(), 320)
            QTest.keyClick(pin, Qt.Key_Escape)
            self.assertFalse(pin.isVisible())

    def test_live_apps_safe(self):
        self.s["combos"][0]["lines"] = "2: python3 -V"
        t.apply(self.s)
        with (
            patch.dict(os.environ, HYPRLAND_INSTANCE_SIGNATURE="test_2"),
            patch.object(t, "control", return_value="ok") as ipc,
        ):
            t.launch("1" * 12)
            line = ipc.call_args.args[1]
            self.assertIn('workspace="2 silent"', line)
            self.assertNotIn("-V", line)

    def test_three_zones(self):
        bar = d.panel_config(self.s)
        self.assertEqual(bar["modules-left"], ["custom/tide", "hyprland/workspaces"])
        self.assertEqual(bar["modules-center"], ["wlr/taskbar", "clock", "mpris"])
        self.assertIn("custom/controls", bar["modules-right"])
        self.assertEqual(bar["wlr/taskbar"]["on-click"], "activate")
        ws = bar["hyprland/workspaces"]
        self.assertEqual(ws["persistent-workspaces"], {"*": [1, 2, 3, 4, 5]})
        self.assertNotIn("ignore-workspaces", ws)
        self.assertIn("for i=1,5 do hl.workspace_rule", d.lua(self.s))
        self.assertNotIn("tide-free", d.lua(self.s))

    def test_extra_desktops_and_all_off(self):
        import re

        self.s["flags"]["Extra desktops"] = False
        ws = d.panel_config(self.s)["hyprland/workspaces"]
        self.assertEqual(
            [i for i in range(1, 11) if re.match(ws["ignore-workspaces"][0], str(i))],
            [6, 7, 8, 9, 10],
        )
        for k in d.PANEL_FLAGS:
            self.s["flags"][k] = False
        self.assertNotIn("panel", t.services(self.s))
        self.assertNotIn("persistent=true", d.lua(self.s))
        self.assertNotIn("window.drag()", d.lua(self.s))
        self.assertIn("F7", d.lua(self.s))
        t.apply(self.s)

    def test_layout_and_switches(self):
        self.s["flags"]["Float new apps"] = True
        self.s["choices"]["Panel"] = "Bottom"
        t.apply(self.s)
        self.assertIn("tide-free", d.lua(self.s))
        for k in d.PANEL_FLAGS:
            with self.subTest(switch=k):
                self.s["flags"][k] = not self.s["flags"][k]
                data = d.render(self.s)
                self.assertEqual(json.loads(data["bar.json"]), d.panel_config(self.s))
                self.assertIn("SUPER + V", data["desktop.lua"])
                self.s["flags"][k] = not self.s["flags"][k]
        with (
            patch.object(t, "runtime", return_value=None),
            patch.object(t.shutil, "which", return_value=None),
        ):
            t.main(["mode"])
        self.assertFalse(t.state()["flags"]["Float new apps"])

    def test_legacy_migration(self):
        folder = home / "legacy"
        folder.mkdir(exist_ok=True)
        self.s["flags"] = {k: v for k, v in self.s["flags"].items() if k in d.TOGGLES}
        self.s["flags"]["Show tray"] = False
        self.s["combos"][0]["key"] = "SUPER+F6"
        (folder / "settings.json").write_text(json.dumps(self.s))
        new = t.state(folder)
        self.assertTrue(new["flags"]["Running apps"])
        self.assertFalse(new["flags"]["Show tray"])
        self.assertEqual(d.lua(new).count("SUPER + F6"), 1)

    def test_panel_ui(self):
        import panel

        t.apply(self.s)
        w = studio.Studio(t, 5)
        w.show()
        APP.processEvents()
        self.assertEqual(set(w.switches), set(d.PANEL_FLAGS))
        for key in ("Network", "Running apps", "Float new apps"):
            QTest.mouseClick(w.switches[key], Qt.LeftButton)
        self.assertTrue(w.save())
        config = d.panel_config(t.state())
        self.assertNotIn("network", config["modules-right"])
        self.assertNotIn("wlr/taskbar", config["modules-center"])
        self.assertIn("tide-free", d.lua(t.state()))
        with patch.object(
            panel,
            "call",
            side_effect=AssertionError("Preview must not contact devices"),
        ):
            v = panel.Desktop(t, w.s)
            v.show()
            APP.processEvents()
            self.assertTrue(v.controls.demo)
            QTest.keyClick(v, Qt.Key_Space)
            self.assertFalse(v.controls.isVisible())
            QTest.keyClick(v, Qt.Key_Escape)
            self.assertFalse(v.isVisible())
        w.close()

    def test_connections(self):
        import panel

        def fake(*args):
            return {
                "nmcli radio wifi": "enabled",
                "nmcli -t --escape no -f TYPE,NAME connection show --active": "802-11-wireless:Home:5G\nwireguard:private",
                "wpctl get-volume @DEFAULT_AUDIO_SINK@": "Volume: 0.61 [MUTED]",
                "bluetoothctl show": "Powered: yes",
                "bluetoothctl devices Connected": "Device AA:BB Headset",
                "brightnessctl -c backlight -m info": "intel,backlight,230,65%,360",
            }.get(" ".join(args), "")

        with patch.object(panel, "read", side_effect=fake):
            data = panel.inspect_devices()
        self.assertEqual(
            (data["network"], data["vpn"], data["devices"]),
            ("Home:5G", "private", "Headset"),
        )
        self.assertEqual(
            (data["volume"], data["mute"], data["brightness"]), (61, True, 65)
        )
        with patch.object(panel, "read", return_value=""):
            data = panel.inspect_devices()
            self.assertIsNone(data["volume"])
            self.assertIsNone(data["brightness"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
