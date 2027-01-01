"""Run with Qt software rendering and a temporary home. No active desktop needed."""

import os

os.environ["QT_QUICK_BACKEND"] = "software"
from test_tide import APP, t, d, home, QTest, patch, unittest, Qt
from PySide6.QtQuick import QQuickView
from PySide6.QtCore import QUrl, QPoint, QObject, Slot, Property, QPointF
from PySide6.QtGui import QWheelEvent
from PySide6.QtQml import QJSEngine
from types import SimpleNamespace
import bridge, json, subprocess


class TrayItem(QObject):
    title = Property(str, lambda self: "Fixture", constant=True)
    icon = Property(str, lambda self: "", constant=True)
    status = Property(int, lambda self: 2, constant=True)
    onlyMenu = Property(bool, lambda self: self.menu_only, constant=True)
    hasMenu = Property(bool, lambda self: True, constant=True)

    def __init__(self, menu_only=False):
        super().__init__(APP)
        self.calls = []
        self.menu_only = menu_only

    @Slot()
    def activate(self):
        self.calls.append("activate")

    @Slot()
    def secondaryActivate(self):
        self.calls.append("secondary")

    @Slot(int, bool)
    def scroll(self, delta, horizontal):
        self.calls.append((delta, horizontal))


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

    def test_upgrade_preserves_waybar(self):
        p = self.s["plus"]
        p["strips"][1].insert(0, p["strips"][0].pop())
        old = d.panel_config(self.s)
        for key in ("harbor_output", "harbor_strips"):
            del p[key]
        for key in ("bar_order", "multi_bar", "local_apps", "bar_tray", "repeat_tray"):
            del self.e[key]
        t.harbor.migrate(self.s)
        d.validate(self.s)
        self.assertEqual(d.panel_config(self.s), old)
        self.assertEqual([k for k, v in self.e.items() if v], ["shot"])
        self.assertNotIn("tray", sum(bridge.panel_order(self.s), []))

    def test_separate_layout(self):
        old = d.panel_config(self.s)
        layout = self.s["plus"]["harbor_strips"]
        layout[0].insert(0, layout[2].pop(0))
        self.e.update(bar_order=True, bar_tray=True)
        d.validate(self.s)
        self.assertEqual(bridge.panel_order(self.s)[0][0], "tray")
        self.assertEqual(d.panel_config(self.s), old)
        self.s["flags"]["Show tray"] = False
        self.e.update(no_player=True, no_stats=True)
        self.s["flags"]["Show resources"] = True
        modules = sum(bridge.panel_order(self.s), [])
        self.assertFalse(set(modules).intersection({"tray", "cpu", "memory", "mpris"}))
        layout[2].append("tray")
        with self.assertRaises(ValueError):
            d.validate(self.s)

    def test_order_keys(self):
        import center
        from PySide6.QtWidgets import QWidget, QListWidget

        window = QWidget()
        self.addCleanup(window.close)
        window.s = self.s
        window.setLayout(center.order_editor(window, "harbor_strips"))
        window.show()
        left, middle, right = window.findChildren(QListWidget)
        p = self.s["plus"]
        right.setCurrentRow(0)
        QTest.keyClick(right, Qt.Key_Left, Qt.ControlModifier)
        QTest.keyClick(middle, Qt.Key_Down, Qt.ControlModifier)
        self.assertEqual(p["harbor_strips"][1][1], "tray")
        self.assertEqual(p["strips"][2][0], "tray")
        QTest.keyClick(middle, Qt.Key_Left, Qt.ControlModifier)
        self.assertEqual(left.currentItem().text(), "Tray")
        d.validate(self.s)

    def test_unknown_output(self):
        self.s["plus"]["harbor_output"] = "DP-1\n"
        with self.assertRaises(ValueError):
            d.validate(self.s)

    def js(self, expr):
        engine = QJSEngine()
        src = (t.HERE / "shell/Harbor.js").read_text().split("\n", 1)[1]
        result = engine.evaluate(src + "\n" + expr)
        self.assertFalse(result.isError(), result.toString())
        return result.toVariant()

    def test_dock(self):
        self.assertEqual(
            self.js("""
        const a = {name:"DP-1"}, b = {name:"eDP-1"}
        const select = (xs, multi) => panels(xs,mainScreen(xs,"eDP-1"),multi).map(x => x.name)
        ;[select([],false),select([a],false),select([a,b],false),
          select([a,b],true),select([b],true),select([a],false)]
        """),
            [[], ["DP-1"], ["eDP-1"], ["DP-1", "eDP-1"], ["eDP-1"], ["DP-1"]],
        )

    def test_per_display(self):
        def reply(*args):
            if args[-1] == "monitors":
                return json.dumps(
                    [
                        dict(
                            name=name, id=i, activeWorkspace=dict(id=n), focused=i == 0
                        )
                        for i, (name, n) in enumerate([("DP-1", 2), ("eDP-1", 8)])
                    ]
                )
            if args[-1] == "clients":
                return json.dumps(
                    [
                        dict(address=hex(12 + i), monitor=i, workspace=dict(id=n))
                        for i, n in enumerate([7, 8])
                    ]
                )
            return ""

        with patch.object(bridge, "run", side_effect=reply):
            r = bridge.snapshot(t, self.s, home)
        self.assertEqual(r["active"], 2)
        self.assertEqual(
            len(self.js(f'forScreen({json.dumps(r)}, "DP-1")')["windows"]), 2
        )
        r["opts"]["local_apps"] = True
        for name, active, extra, monitor in [("DP-1", 2, 7, 0), ("eDP-1", 8, 8, 1)]:
            local = self.js(f'forScreen({json.dumps(r)}, "{name}")')
            self.assertEqual(local["active"], active)
            self.assertEqual(local["spaces"], [1, 2, 3, 4, 5, extra])
            self.assertEqual([w["monitor"] for w in local["windows"]], [monitor])

    def test_tray(self):
        v = self.view("bar/Strip.qml")
        v.setResizeMode(QQuickView.SizeRootObjectToView)
        v.resize(990, 50)
        bar = v.rootObject()
        item = TrayItem()
        menu_only = TrayItem(True)
        menus = []
        bar.menu.connect(lambda _, x, y: menus.append((x, y)))
        bar.setProperty("report", dict(order=[["tray"], [], []]))
        bar.setProperty("trayItems", [item, menu_only])
        v.show()
        QTest.qWait(100)
        for button in (Qt.LeftButton, Qt.MiddleButton, Qt.RightButton):
            QTest.mouseClick(v, button, Qt.NoModifier, QPoint(34, 25))
        QTest.mouseClick(v, Qt.LeftButton, Qt.NoModifier, QPoint(65, 25))
        self.assertEqual(menus, [(34, 50), (65, 50)])
        for delta in (QPoint(0, 120), QPoint(-120, 0)):
            APP.sendEvent(
                v,
                QWheelEvent(
                    QPointF(34, 25),
                    QPointF(34, 25),
                    QPoint(),
                    delta,
                    Qt.NoButton,
                    Qt.NoModifier,
                    Qt.NoScrollPhase,
                    False,
                ),
            )
        self.assertEqual(
            item.calls, ["activate", "secondary", (120, False), (-120, True)]
        )
        bar.setProperty("report", dict(order=[["tray"], [], []], bottom=True))
        QTest.mouseClick(v, Qt.RightButton, Qt.NoModifier, QPoint(34, 25))
        self.assertEqual(menus[-1], (34, 0))
        bar.setProperty("trayItems", [])
        QTest.qWait(50)
        self.assertEqual(bar.property("total"), 0)

    def test_narrow_panel(self):
        self.e.update(bar_order=True, bar_tray=True)
        self.s["flags"]["Show resources"] = True
        v = self.view("bar/Strip.qml")
        v.setResizeMode(QQuickView.SizeRootObjectToView)
        v.resize(620, 50)
        bar = v.rootObject()
        items = [TrayItem() for _ in range(14)]
        bar.setProperty("trayItems", items)
        bar.setProperty("stats", dict(cpu=8, total=100, free=52))
        v.show()
        QTest.qWait(100)
        zones = [bar.findChild(QObject, "zone-" + str(i)) for i in range(3)]
        self.assertGreater(bar.property("total"), 620)
        for a, b in zip(zones, zones[1:]):
            self.assertLess(a.property("x") + a.property("width"), b.property("x"))
        self.assertFalse(v.grabWindow().isNull())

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
