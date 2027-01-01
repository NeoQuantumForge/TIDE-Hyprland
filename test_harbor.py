"""Run with Qt software rendering and a temporary home. No active desktop needed."""

import os

os.environ["QT_QUICK_BACKEND"] = "software"
from test_tide import APP, t, d, home, QTest, patch, unittest, Qt
from PySide6.QtQuick import QQuickView
from PySide6.QtCore import QUrl, QPoint
from types import SimpleNamespace
import bridge, json, subprocess


class Harbor(unittest.TestCase):
    def setUp(self):
        self.s = d.defaults()
        self.e = self.s["plus"]["enabled"]

    def test_migrate(self):
        self.e["taskview"] = True
        for k in bridge.OPTIONS:
            del self.e[k]
        t.harbor.migrate(self.s)
        d.validate(self.s)
        self.assertTrue(self.e["taskview"])
        self.assertFalse(any(self.e[k] for k in bridge.OPTIONS))

    def test_panel(self):
        with patch.object(bridge, "ready", return_value=True):
            self.assertEqual(t.services(self.s)["panel"][0], "waybar")
            self.e["harbor"] = True
            self.assertEqual(t.services(self.s)["panel"][0], "qs")
            self.s["plus"]["play_mode"] = "Cinema"
            self.assertNotIn("panel", t.services(self.s))
        self.s["plus"]["play_mode"] = "Desktop"
        with patch.object(bridge, "ready", return_value=False):
            self.assertEqual(t.services(self.s)["panel"][0], "waybar")

    def test_assets(self):
        for name in bridge.ASSETS:
            self.assertIn(name, t.ASSETS)
            self.assertTrue((t.HERE / name).is_file())

    def test_palette(self):
        self.assertEqual(bridge.theme({"accent": "FF8866"})["accent"], "#FF8866")
        with self.assertRaises(ValueError):
            bridge.theme({"accent": "red;"})

    def test_local_music(self):
        deck = SimpleNamespace(
            local=True,
            track="abc",
            playing=True,
            position=1100,
            length=3300,
            info=lambda: ("Track", "Artist", "Album"),
        )
        with (
            patch.object(t, "runtime", return_value=home),
            patch.object(t, "state", return_value=self.s),
        ):
            self.e["harbor"] = True
            bridge.publish(t, deck)
            self.assertEqual(bridge.media(home)["title"], "Track")
            bridge.action(t, ["transport", "play-pause"])
            self.assertEqual((home / "listening.request").read_text(), "play-pause")
            self.e["private"] = True
            bridge.publish(t, deck)
            self.assertFalse((home / "playing.json").exists())

    def test_mpris(self):
        with patch.object(
            bridge,
            "run",
            return_value="\x1f".join(
                ["ABC", "XYZ", "Playing", "4500000", "13000000", "vlc"]
            ),
        ):
            self.assertEqual(bridge.media(home)["position"], 4500)

    def test_reject(self):
        for kind, bad in [
            ("focus", "0x1'"),
            ("workspace", "11"),
            ("toggle", "shot"),
            ("transport", "--help"),
        ]:
            with self.assertRaises(ValueError):
                bridge.action(t, [kind, bad])

    def test_privacy(self):
        def reply(*args):
            if args[-1] == "clients":
                return json.dumps(
                    [
                        {
                            "class": "App",
                            "title": "sensitive",
                            "workspace": {"id": 8},
                            "address": "0xaa",
                        }
                    ]
                )
            return ""

        self.e["private"] = True
        with (
            patch.object(bridge, "run", side_effect=reply),
            patch.object(bridge, "media") as media,
            patch("psutil.sensors_battery", side_effect=OSError),
        ):
            r = bridge.snapshot(t, self.s, home)
            media.assert_not_called()
            self.assertNotIn("sensitive", json.dumps(r))
            self.assertEqual(r["spaces"], [1, 2, 3, 4, 5, 8])

    def view(self, name):
        with patch.object(bridge, "run", return_value=""):
            r = bridge.snapshot(t, self.s, home)
        v = QQuickView()
        v.setInitialProperties({"report": r})
        v.setSource(QUrl.fromLocalFile(str(t.HERE / "shell" / name)))
        self.assertEqual(v.status(), QQuickView.Ready, str(v.errors()))
        self.addCleanup(v.close)
        return v

    def test_switches(self):
        v = self.view("Deck.qml")
        v.show()
        QTest.qWait(100)
        self.assertFalse(v.grabWindow().isNull())
        calls = []
        v.rootObject().launch.connect(
            lambda a: calls.append(a.toVariant() if hasattr(a, "toVariant") else a)
        )
        for n, x in [(1, 220), (2, 360)]:
            QTest.mouseClick(v, Qt.LeftButton, Qt.NoModifier, QPoint(x, 82))
            QTest.qWait(280)
            self.assertEqual(v.rootObject().property("tab"), n)
        QTest.mouseClick(v, Qt.LeftButton, Qt.NoModifier, QPoint(380, 143))
        self.assertEqual(calls[-1], ["harbor", "toggle", "arrows"])

    def test_strip(self):
        v = self.view("bar/Strip.qml")
        v.setResizeMode(QQuickView.SizeRootObjectToView)
        v.resize(1440, 50)
        v.show()
        APP.processEvents()
        calls = []
        v.rootObject().toggle.connect(calls.append)
        QTest.mouseClick(v, Qt.LeftButton, Qt.NoModifier, QPoint(53, 25))
        self.assertEqual(calls, [0])

    def test_install(self):
        if not os.environ.get("TIDE_TEST_SHELL"):
            self.skipTest("requires Quickshell, rustc, qsb")
        t.install(extended=True)
        dest = (t.LIVE / "wall.png").resolve()
        dest = next(p for p in dest.parents if (p / "bridge.py").exists())
        self.assertTrue((dest / "shaders/aurora.frag.qsb").stat().st_size)
        line = subprocess.check_output(
            [dest / "services/tide-pulse", "--once"], timeout=8
        )
        sample = json.loads(line)
        self.assertGreater(sample["total"], 0)
        self.assertTrue(0 <= sample["cpu"] <= 100)


if __name__ == "__main__":
    unittest.main(verbosity=2)
