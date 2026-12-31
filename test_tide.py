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
            if name in ("Blue Hour", "Saturn Rise"):
                self.assertEqual((pic.width(), pic.height()), (3840, 2160))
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
        self.assertTrue(new["flags"]["Resource buttons"])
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

    def test_monitor_math(self):
        import monitor as m
        from collections import namedtuple

        self.assertEqual(m.rate(220, 100, 2), 60)
        for new, old, dt in [(1, 3, 1), (10, None, 1), (10, 1, 0), (10, 1, 30)]:
            self.assertIsNone(m.rate(new, old, dt))
        times = namedtuple("CpuTime", "user system idle iowait guest")
        self.assertEqual(m.cpu_usage(times(2, 1, 6, 1, 2), times(0, 0, 0, 0, 0)), 30)
        self.assertEqual(m.size(1048576), "1.00 MiB")
        self.assertIsNone(m.ratio(5, 0))

    def test_monitor_shortcuts(self):
        self.assertIn('tide" monitor', d.lua(self.s))
        self.s["combos"][0]["key"] = "SUPER+F9"
        d.validate(self.s)
        self.assertNotIn('tide" monitor', d.lua(self.s))
        bar = d.panel_config(self.s)
        self.assertTrue(bar["cpu"]["on-click"].endswith("monitor cpu"))
        self.assertTrue(bar["memory"]["on-click"].endswith("monitor ram"))
        self.assertTrue(bar["network"]["on-click-middle"].endswith("monitor net"))
        self.assertIn("monitor.py", t.ASSETS)

    def test_monitor_quick_buttons(self):
        import panel, monitor

        with (
            patch.object(panel.Controls, "refresh"),
            patch.object(panel.Controls, "launch") as launch,
        ):
            q = panel.Controls(t, self.s)
            try:
                q.meters.callback(monitor.Sampler().sample())
                self.assertIn("available", q.resources["ram"].toolTip())
                self.assertIn("total", q.resources["disk"].toolTip())
                for k in ("cpu", "ram", "disk", "net"):
                    q.resources[k].click()
                    launch.assert_called_with(t.BIN, "monitor", k)
            finally:
                q.close()
            self.assertTrue(q.meters.closed)
            self.s["flags"]["Resource buttons"] = False
            q = panel.Controls(t, self.s)
            self.assertIsNone(q.meters)
            q.close()

    def test_monitor_live_linux(self):
        import monitor as m

        first = m.Sampler().sample(True)
        info = Path("/proc/meminfo").read_text().splitlines()
        self.assertEqual(
            first["memory"].total,
            1024 * int(next(l for l in info if l.startswith("MemTotal:")).split()[1]),
        )
        self.assertIsNone(first["cpu"])
        self.assertGreater(len(first["cores"]), 0)
        self.assertIn(os.getpid(), [p[1] for p in first["tasks"]])
        for disk in first["disks"].values():
            self.assertEqual(
                disk["used"] + disk["avail"] + disk["reserved"], disk["total"]
            )

    def test_monitor_interfaces(self):
        import monitor as m
        from types import SimpleNamespace as NS

        stats = {
            "lo": NS(isup=True),
            "eth0": NS(isup=True),
            "vpn": NS(isup=True),
            "down": NS(isup=False),
        }
        with (
            patch.object(
                m, "routes", return_value={"vpn": (10, "10.0.0.1"), "eth0": (20, None)}
            ),
            patch.object(m.ps, "net_if_stats", return_value=stats),
            patch.object(m.ps, "net_io_counters") as io,
        ):

            def packet(n):
                return NS(bytes_recv=n, bytes_sent=n * 2)

            io.return_value = {k: packet(0) for k in stats}
            sampler = m.Sampler()
            a = sampler.sample()
            io.return_value = {"eth0": packet(500), "vpn": packet(100)}
            b = sampler.sample()
            self.assertEqual(m.default_link(b["links"]), "vpn")
            self.assertAlmostEqual(b["links"]["vpn"]["rx"] * (b["at"] - a["at"]), 100)
            self.assertAlmostEqual(b["links"]["eth0"]["tx"] * (b["at"] - a["at"]), 1000)
            io.return_value = {"vpn": packet(1)}
            self.assertIsNone(sampler.sample()["links"]["vpn"]["rx"])
            io.return_value = {}
            self.assertEqual(m.summary(sampler.sample())["net"][0], "Offline")

    def test_monitor_tabs_and_missing_sensors(self):
        import monitor as m

        with (
            patch.object(m.ps, "sensors_temperatures", side_effect=PermissionError),
            patch.object(m.ps, "net_if_addrs", side_effect=OSError),
            patch.object(m.ps, "cpu_freq", return_value=None),
        ):
            s = m.Sampler().sample(True)
        self.assertIsNone(s["temp"])
        self.assertIsNone(s["freq"])
        w = m.Monitor(self.s, "ram", start=False)
        w.show()
        w.accept(s)
        for k in m.TOPICS:
            w.tabs[k].click()
            APP.processEvents()
            self.assertEqual(w.topic, k)
            self.assertFalse(w.grab().isNull())
            self.assertEqual(w.selector.isVisible(), k in ("disk", "net"))
        w.accept(dict(s, links={}, disks={}, at=s["at"] + 65))
        self.assertEqual(len(w.history), 1)
        self.assertEqual(w.table.topLevelItem(0).text(1), "No interfaces found")
        w.tabs["disk"].click()
        self.assertEqual(w.table.topLevelItemCount(), 0)
        w.close()

    def test_monitor_pause_and_resume(self):
        import monitor as m

        w = m.Monitor(self.s)
        try:
            w.interval.setCurrentIndex(2)
            self.assertEqual(w.feed.interval, 5)
            w.pause.click()
            self.assertTrue(w.feed.paused)
            before = w.feed.sampler
            w.pause.click()
            self.assertFalse(w.feed.paused)
            self.assertIsNot(w.feed.sampler, before)
        finally:
            w.close()
        self.assertFalse(w.feed.timer.isActive())

    def test_folder_navigation(self):
        import gallery

        view = gallery.Carousel(t, self.s, True)
        self.assertEqual(view.group, "Originals")
        QTest.keyClick(view, Qt.Key_Left)
        self.assertEqual(view.selected, "Saturn Rise")
        QTest.keyClick(view, Qt.Key_Down)
        self.assertEqual(view.group, "Asterwake/Coast")
        self.assertEqual(len(view.items), 6)
        QTest.keyClick(view, Qt.Key_Right)
        remembered = view.selected
        QTest.keyClick(view, Qt.Key_Up)
        self.assertEqual(view.selected, "Saturn Rise")
        QTest.keyClick(view, Qt.Key_Down)
        self.assertEqual(view.selected, remembered)
        QTest.keyClick(view, Qt.Key_A)
        QTest.keyClick(view, Qt.Key_Down)
        self.assertEqual(view.group, "Asterwake/Orbit")
        view.reject()

    def test_dark_light_pairs(self):
        import atlas

        keys = [k for k in atlas.EXTERNAL if atlas.group(k) == "JaKooLit/Dynamic Dark"]
        self.assertEqual(len(keys), 15)
        for k in keys:
            other = atlas.counterpart(k)
            self.assertEqual(atlas.group(other), "JaKooLit/Dynamic Light")
            self.assertEqual(atlas.counterpart(other), k)

    def test_source_index(self):
        import atlas, collections

        self.assertEqual(len(atlas.EXTERNAL), 1001)
        self.assertEqual(len(set(x[-1] for x in atlas.EXTERNAL.values())), 1001)
        count = collections.Counter(map(atlas.group, atlas.EXTERNAL))
        self.assertEqual(sum(x.startswith("dharmx/") for x in count), 17)
        self.assertEqual(count["dharmx/Animated"], 16)
        self.assertEqual(sum(map(atlas.movie, atlas.EXTERNAL)), 16)
        self.assertEqual(count["JaKooLit/Dynamic Dark"], 15)
        self.assertEqual(count["JaKooLit/Dynamic Light"], 15)
        self.assertEqual(count["JaKooLit/Wallpapers"], 163)
        self.assertEqual(count["Catppuccin/Landscapes"], 14)
        for repo, rev, rel, sha, size, dest in atlas.EXTERNAL.values():
            self.assertRegex(rev, r"^[0-9a-f]{40}$")
            self.assertRegex(sha, r"^[0-9a-f]{40}$")
            self.assertGreater(size, 0)
            self.assertNotIn("..", dest.parts)

    def test_verify_repair_resume(self):
        import atlas, collections_sync as sync, gallery, io

        data = t.raw_wall("Ronin").read_bytes()
        sha = sync.digest(t.raw_wall("Ronin"), len(data))
        key = "ext-" + "1" * 64
        entry = (
            "unit/repo",
            "f" * 40,
            "art/name one.webp",
            sha,
            len(data),
            Path("First/name one.webp"),
        )
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(atlas, "LIBRARY", Path(tmp)),
            patch.dict(atlas.EXTERNAL, {key: entry}, clear=True),
            patch.object(
                sync, "urlopen", side_effect=lambda *a, **kw: io.BytesIO(data)
            ) as get,
        ):
            target = sync.fetch(key)
            self.assertIn("name%20one", get.call_args.args[0])
            self.assertEqual(sync.fetch(key), target)
            self.assertEqual(get.call_count, 1)
            self.assertIn(key, gallery.inventory(t))
            self.assertFalse(gallery.preview(t, key, 320).isNull())
            target.write_bytes(bytes(len(data)))
            with self.assertRaises(ValueError):
                sync.fetch(key, True)
            sync.fetch(key)
            self.assertEqual(get.call_count, 2)
            self.assertEqual(target.read_bytes(), data)
            self.assertEqual(sync.fetch(key, True), target)
            target.unlink()
            target.symlink_to(home / "outside")
            with self.assertRaises(ValueError):
                sync.fetch(key)

    def test_animated_background(self):
        import atlas

        k = next(k for k in atlas.EXTERNAL if atlas.movie(k))
        self.s["themes"][self.s["theme"]]["wall"] = k
        with patch("shutil.which", return_value=None):
            self.assertEqual(t.services(self.s)["background"][0], "swaybg")
        with patch("shutil.which", return_value="/usr/bin/mpvpaper"):
            command = t.services(self.s)["background"]
            self.assertEqual(command[0], "mpvpaper")
            self.assertIn("no-audio", command[2])
            self.assertEqual(command[-1], str(atlas.external_path(k)))

    def test_retired(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.s["themes"]["Lagoon"]["wall"] = "Cloud Sea"
            (Path(tmp) / "settings.json").write_text(json.dumps(self.s))
            self.assertEqual(t.state(Path(tmp))["themes"]["Lagoon"]["wall"], "Coast")

    def test_collection(self):
        import gallery, atlas, hashlib

        self.assertEqual(len(d.WALLS), 124)
        self.assertEqual(len(set(d.WALLS)), 124)
        self.assertTrue(set(d.WALLS) <= set(gallery.inventory(t)))
        seen = set()
        for name in d.WALLS:
            self.s["themes"][self.s["theme"]]["wall"] = name
            d.validate(self.s)
            pic = gallery.preview(t, name, 240)
            self.assertFalse(pic.isNull(), name)
            digest = hashlib.sha256(pic.constBits()).digest()
            self.assertNotIn(digest, seen, name)
            seen.add(digest)
        for path in atlas.BUILTIN.values():
            self.assertIn(path, t.ASSETS)
        for folder in atlas.FOLDERS:
            self.assertEqual(
                sum(atlas.group(k) == folder for k in d.WALLS),
                6
                if folder.startswith("Asterwake/")
                else 5
                if folder in ("Star Wars", "Gotham")
                else 10,
            )
        with self.assertRaises(ValueError):
            t.wall("../../.config")

    def test_new_wallpaper_folders(self):
        import gallery, atlas

        view = gallery.Carousel(t, self.s, True)
        view.group_by("Space")
        for folder, count in [
            ("Luffy", 10),
            ("Cyberpunk", 10),
            ("Third Reich", 10),
            ("Star Wars", 5),
            ("Gotham", 5),
        ]:
            with self.subTest(folder=folder):
                QTest.keyClick(view, Qt.Key_Down)
                self.assertEqual(view.group, folder)
                self.assertEqual(len(view.items), count)
                self.assertTrue(all(atlas.group(k) == folder for k in view.items))
                first = view.selected
                QTest.keyClick(view, Qt.Key_Left)
                self.assertEqual(view.selected, view.items[-1])
                self.assertFalse(view.image.isNull())
                QTest.keyClick(view, Qt.Key_Right)
                self.assertEqual(view.selected, first)
                self.assertFalse(view.image.isNull())
                view.grab()
                cards = [k for _, k in view.targets if k in view.all]
                self.assertEqual(len(set(cards)), min(9, count))
        QTest.keyClick(view, Qt.Key_Up)
        self.assertEqual(view.group, "Star Wars")
        view.reject()
        self.assertEqual(self.s["themes"]["Lagoon"]["wall"], "Coast")

    def test_carousel_persist_undo(self):
        import gallery

        t.apply(self.s)
        view = gallery.Carousel(t, t.state())
        view.show()
        QTest.keyClick(view, Qt.Key_Right)
        self.assertEqual(view.selected, "Orbit")
        self.assertTrue(view.idle.isActive())
        QTest.qWait(1150)
        self.assertEqual(t.state()["themes"]["Lagoon"]["wall"], "Orbit")
        self.assertTrue(t.wall_only(self.s, t.state()))
        QTest.keyClick(view, Qt.Key_Escape)
        self.assertEqual(t.state()["themes"]["Lagoon"]["wall"], "Coast")
        view = gallery.Carousel(t, t.state())
        view.select("Saturn Rise")
        view.accept()
        self.assertEqual(t.state()["themes"]["Lagoon"]["wall"], "Saturn Rise")
        self.assertEqual((t.LIVE / "wall.png").resolve(), t.wall("Saturn Rise"))
        self.assertEqual(t.state()["themes"]["Shrine"], self.s["themes"]["Shrine"])

    def test_carousel_favorites(self):
        import gallery

        view = gallery.Carousel(t, self.s, True)
        view.group_by("Asterwake/Coast")
        self.assertEqual(len(view.items), 6)
        view.move_by(-1)
        self.assertEqual(view.selected, "Summer Ferry")
        view.favorite()
        other = gallery.Carousel(t, self.s, True)
        other.group_by("Favorites")
        self.assertEqual(other.items, ["Summer Ferry"])
        other.favorite()
        self.assertEqual(other.group, "All")
        self.assertEqual(self.s["themes"]["Lagoon"]["wall"], "Coast")
        view.reject()
        other.reject()

    def test_carousel_hover(self):
        import gallery

        c = gallery.Carousel(t, self.s, True)
        c.resize(1366, 768)
        c.show()
        APP.processEvents()
        c.grab()
        pos = next(rect.center().toPoint() for rect, k in c.targets if k == "Rain")
        QTest.mouseMove(c, pos)
        APP.processEvents()
        c.grab()
        self.assertEqual(c.selected, "Rain")
        self.assertEqual(c.hit(pos), "Rain")
        QTest.keyClick(c, Qt.Key_Space)
        self.assertTrue(c.clean)
        QTest.keyClick(c, Qt.Key_Return)
        self.assertEqual(c.result(), 1)
        self.assertEqual(self.s["themes"]["Lagoon"]["wall"], "Coast")

    def test_carousel_guard(self):
        import gallery

        self.assertIn('tide" gallery', d.lua(self.s))
        self.s["combos"][0]["key"] = "SUPER+ALT+W"
        self.assertNotIn('tide" gallery', d.lua(self.s))
        t.apply(self.s)
        c = gallery.Carousel(t, t.state())
        c.select("Orbit")
        self.s["theme"] = "Launch"
        t.apply(self.s)
        self.assertFalse(c.persist())
        self.assertEqual(t.state()["theme"], "Launch")
        c.reject()


class ExtensionsTest(unittest.TestCase):
    def setUp(self):
        self.s = d.defaults()
        self.p = self.s["plus"]
        self.flags = self.p["enabled"]

    def test_upgrade_personal(self):
        old = self.s.copy()
        old.pop("plus")
        old["theme"] = "Ember"
        old["themes"]["Ember"]["accent"] = "fecea1"
        old["combos"][0]["key"] = "SUPER+ALT+S"
        old["flags"]["Clock"] = False
        old["keyboard"] = "us,pk"
        path = home / "old-desktop"
        t.atomic(path / "settings.json", json.dumps(old))
        s = t.state(path)
        self.assertEqual({k: v for k, v in s.items() if k != "plus"}, old)
        self.assertNotIn('tide" shot', d.lua(s))
        self.assertEqual(d.lua(s).count("SUPER + ALT + S"), 1)
        self.assertEqual([k for k, v in s["plus"]["enabled"].items() if v], ["shot"])

    def test_personal_recovery(self):
        from copy import deepcopy

        original = deepcopy(self.s)
        original["theme"] = "Kitsune"
        original["combos"][0]["key"] = "SUPER+ALT+H"
        original["flags"]["Blur"] = False
        t.checkpoint(original, True)
        t.checkpoint(self.s)
        self.assertEqual(
            (t.ROOT / "personal" / "settings.json").stat().st_mode & 0o077, 0
        )
        t.apply(self.s)
        t.recover()
        self.assertEqual(t.state(), original)
        t.main(["undo"])
        self.assertEqual(t.state(), self.s)

    def test_switches(self):
        import harbor as h

        for name in h.TOOLS:
            self.flags[name] = True
            self.assertIn('tide" ' + name + "'", d.lua(self.s))
            self.flags[name] = False
            self.assertNotIn('tide" ' + name + "'", d.lua(self.s))
        self.p["disabled"] = ["SUPER+S", "SUPER+F6"]
        lua = d.lua(self.s)
        self.assertNotIn('tide" capture', lua)
        self.assertNotIn('tide" control', lua)
        self.assertIn("toggle_special", lua)
        self.p["disabled"].append("SUPER+L")
        with self.assertRaises(ValueError):
            d.validate(self.s)

    def test_key_collisions(self):
        self.flags["canvas"] = True
        for key in ("SUPER+S", "SUPER+ALT+S", "SUPER+F7", "SUPER+W');os.exit()"):
            self.p["keys"]["canvas"] = key
            with self.assertRaises(ValueError):
                d.lua(self.s)
        self.p["keys"]["canvas"] = "SUPER+CTRL+J"
        self.assertIn("SUPER + CTRL + J", d.lua(self.s))

    def test_isolated_scenes(self):
        import harbor as h

        self.s["keyboard"] = "us,pk"
        self.s["sliders"]["Lock after (min)"] = 29
        self.s["combos"][0]["lines"] = "kitty --title Private"
        packs = h.read(t.HERE / "packs.json")
        self.assertEqual(len(packs), 5)
        for pack in packs.values():
            s = h.compose(self.s, pack, True)
            self.assertEqual(s["keyboard"], "us,pk")
            self.assertEqual(s["sliders"]["Lock after (min)"], 29)
            self.assertEqual(s["combos"], self.s["combos"])
            self.assertNotIn("Private", json.dumps(h.scene(self.s)))
            t.apply(s)
        self.assertEqual(self.s["theme"], "Lagoon")

    def test_pack_rejection(self):
        import harbor as h

        for name in ("../evil", "file/name", ".", "\n", "../"):
            with self.assertRaises(ValueError):
                h.scene_path(t, name)
        for change in (
            {"group": "a" * 12},
            {"cmd": "bash"},
            {"outputs": {"DP-1": "Coast"}},
            {"widgets": ["Shell"]},
            {"labels": {"1": "bad\ncommand"}},
            {"sliders": {"Lock after (min)": 30}},
            {"mode": "arbitrary"},
        ):
            with self.assertRaises(ValueError):
                h.compose(self.s, {**h.scene(self.s), **change}, True)

    def test_scene_trigger(self):
        import harbor as h

        self.flags["automation"] = True
        self.p["rules"] = {"AC power": "Power", "Battery": "Quiet"}
        scheduler = h.Scheduler()
        with (
            patch.object(h, "activate") as run,
            patch.object(
                h, "conditions", side_effect=[{"AC power"}, {"AC power"}, {"Battery"}]
            ),
        ):
            for n in (0, 1, 31, 62):
                scheduler.tick(t, self.s, n)
            self.assertEqual(run.call_count, 2)
            run.assert_called_with(t, "Quiet", manual=False)
            self.flags["automation"] = False
            scheduler.tick(t, self.s, 99)
            self.assertEqual(run.call_count, 2)

    def test_scene_group(self):
        import harbor as h

        self.flags["actions"] = True
        t.apply(self.s)
        uid = self.s["combos"][0]["id"]
        t.atomic(h.scene_path(t, "Focus"), json.dumps(h.scene(self.s, uid)))
        with patch.object(t, "launch") as launch:
            h.activate(t, "Focus", False)
            launch.assert_not_called()
            h.activate(t, "Focus")
            launch.assert_called_once_with(uid)

    def test_rotation(self):
        import harbor as h

        self.p["rotation"] = 1
        t.apply(self.s)
        clock = h.Scheduler()
        clock.tick(t, self.s, 0)
        self.assertEqual(self.s, t.state())
        clock.tick(t, self.s, 60)
        self.assertNotEqual(t.state()["themes"]["Lagoon"]["wall"], "Coast")

    def test_per_output_and_accent(self):
        self.flags.update(per_output=True, accent=True)
        self.p["outputs"] = {"DP-1": "Orbit"}
        gen = t.apply(self.s)
        self.assertIn("DP-1", t.services(self.s)["background"])
        self.assertNotIn("#83efd0", (gen / "bar.css").read_text())
        self.assertEqual(self.s, t.state())
        self.p["outputs"] = {"--bad option": "Rain"}
        with self.assertRaises(ValueError):
            d.validate(self.s)

    def test_full_config(self):
        self.flags.update(dict.fromkeys(self.flags, True))
        self.p["labels"] = {"1": "Work"}
        self.p["mode"] = "Performance"
        self.p["widgets"] = list(d.harbor.WIDGETS)
        gen = t.apply(self.s)
        self.assertIn("Work", (gen / "bar.json").read_text())
        self.assertIn("animations={enabled=false}", (gen / "desktop.lua").read_text())
        self.assertNotIn("$TIME", (gen / "lock.conf").read_text())
        self.assertTrue(t.state()["flags"]["Animations"])
        self.assertIn("date", (gen / "lock.conf").read_text())
        self.assertIn("input-field", (gen / "lock.conf").read_text())

    def test_capture_cancel(self):
        import capture

        with (
            patch.object(capture, "region", return_value=None),
            patch.object(capture, "grab") as grab,
        ):
            capture.run(t, self.s, "shot")
            grab.assert_not_called()

    def test_capture_paths_and_args(self):
        import capture

        data = t.wall("Coast").read_bytes()
        with (
            patch.object(capture, "region", return_value="-30,0 200x100"),
            patch.object(capture.shutil, "which", return_value=None),
            patch.object(capture.sp, "check_output", return_value=data) as run,
        ):
            a = capture.run(t, self.s, "shot")
            run.assert_called_once_with(
                ["grim", "-g", "-30,0 200x100", "-"], timeout=20
            )
            b = capture.run(t, self.s, "full")
            self.assertNotEqual(a, b)
            self.assertEqual(a.parent, home / "Pictures" / "Screenshots")
            self.assertEqual(a.read_bytes(), data)
            self.assertEqual(b.stat().st_mode & 0o077, 0)
        with (
            patch.object(t, "menu", return_value="Region · copy text"),
            patch.object(capture, "grab") as grab,
        ):
            capture.run(t, self.s, "capture-tools")
            grab.assert_not_called()

    def test_overview(self):
        import desk

        self.flags["private"] = True
        self.flags["preview"] = True
        client = {
            "title": "secret",
            "class": "kitty",
            "address": "0x123",
            "workspace": {"id": 2},
        }
        with (
            patch.object(t, "control", side_effect=['{"id":2}', json.dumps([client])]),
            patch.object(desk.Overview, "snapshots") as capture,
        ):
            w = desk.Overview(t, self.s)
            capture.assert_not_called()
            self.assertEqual(w.boards[2].item(0).text(), "kitty")
            w.filter.setText("firefox")
            self.assertTrue(w.boards[2].item(0).isHidden())
            w.timer.stop()
            w.close()
        with self.assertRaises(ValueError):
            desk.move(t, '0x1" bad', 1)

    def test_dispatcher_parser(self):
        import desk

        client = dict(monitor=0, address="0xABC")
        screen = dict(
            id=0,
            x=-1536,
            y=0,
            width=1920,
            height=1080,
            scale=1.25,
            reserved=[0, 40, 0, 0],
            transform=0,
        )
        self.assertEqual(desk.geometry(screen, "Right half", 5), (-763, 45, 758, 814))
        commands = []

        def ipc(*args):
            if args[0] == "dispatch":
                commands.append(args[1])
                return "ok"
            return json.dumps(client if args[-1] == "activewindow" else [screen])

        with (
            patch.object(t, "control", side_effect=ipc),
            patch.object(t, "menu", side_effect=["Left half", "Return to tiling"]),
        ):
            desk.snap(t, self.s)
            desk.snap(t, self.s)
            desk.focus(t, "0x123")
            desk.move(t, "0x123", 9)
        f = home / "motions.lua"
        self.assertEqual(len(commands), 6)
        f.write_text(
            "\n".join(
                f'hl.bind("SUPER + F{i + 1}",{cmd})' for i, cmd in enumerate(commands)
            )
        )
        t.check(f)

    def test_device_choices(self):
        import desk, panel

        def read(*args):
            if args[0] == "nmcli":
                return "00000000-0000-4000-8000-000000000000:vpn:tun0:Office"
            if args[0] == "bluetoothctl":
                return "Device 00:00:00:00:00:01 Headset"
            if args[0] == "pactl":
                return "3   speakers  running"
            return "balanced:"

        with patch.object(panel, "read", side_effect=read):
            devices = desk.devices()
            self.assertEqual(devices["Bluetooth"][0][1], "Headset")
            self.assertEqual(devices["Output"][0][0], "3")
            self.assertTrue(all(devices.values()))

    def test_extension_editor(self):
        t.apply(self.s)
        w = studio.Studio(t, 6)
        w.show()
        for i in range(w.category.count()):
            w.category.setCurrentIndex(i)
            APP.processEvents()
        w.tools["overview"].setChecked(True)
        w.go(4)
        w.go(6)
        self.assertTrue(w.save())
        self.assertTrue(t.state()["plus"]["enabled"]["overview"])
        w.close()

    def test_canvas(self):
        import canvas, monitor

        self.p["widgets"] = list(d.harbor.WIDGETS)
        with patch.object(canvas, "desktop", return_value={}):
            w = canvas.Canvas(t, self.s)
            w.show()
            APP.processEvents()
            self.assertEqual(len(w.frames), 32)
            w.update_fields(canvas.metrics(monitor.Sampler().sample(True)))
            self.assertIn("%", w.fields["Memory"].text())
            w.edit.setPlainText("Local only")
            w.save()
            w.close()
            self.assertTrue(w.feed.closed)
            self.assertEqual((t.ROOT / "notes.txt").read_text(), "Local only")
            self.assertNotIn("Local only", json.dumps(d.harbor.scene(self.s)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
