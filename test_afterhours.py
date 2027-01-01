"""TIDE 3.1 regression tests in a disposable home, with simulated clients."""

from test_tide import APP, home, t, d, patch, unittest
from PySide6.QtWidgets import QLineEdit, QCheckBox, QPushButton
from copy import deepcopy
import json
import time
import activity as a
import afterhours as ah
import center
import desk
import harbor
import listening
import players
import studio

NEW = {"recent", "cinema", "gaming", "locksmith"}
WIN = [
    dict(
        address="0xa",
        monitor=0,
        workspace=dict(id=1),
        title="A private tab",
        **{"class": "Firefox"},
    ),
    dict(
        address="0xb", monitor=0, workspace=dict(id=1), title="Film", **{"class": "VLC"}
    ),
]
MON = dict(
    id=0,
    reserved=[0, 40, 0, 0],
    width=1920,
    height=1080,
    x=-1920,
    y=0,
    scale=1,
    transform=0,
)


class Settings(unittest.TestCase):
    def setUp(self):
        self.s = d.defaults()
        self.p = self.s["plus"]

    def test_migrate(self):
        for key in NEW:
            self.p["keys"].pop(key)
            self.p["enabled"].pop(key)
        for key in ("play_mode", "lock_style", "lock_wall", "gaming", "cinema"):
            self.p.pop(key)
        self.p["blur"] = 6
        harbor.migrate(self.s)
        d.validate(self.s)
        self.assertEqual(self.p["blur"], 6)
        self.assertEqual([k for k, v in self.p["enabled"].items() if v], ["shot"])
        self.assertIn('tide" windows', d.lua(self.s))
        self.assertIn('direction="right"', d.lua(self.s))

    def test_old_profile(self):
        data = deepcopy(center.exchange(self.s))
        for key in NEW:
            data["keys"].pop(key)
        self.p["keys"]["gaming"] = "SUPER+CTRL+G"
        self.assertEqual(center.unpack(self.s, data), self.s)
        data["keys"].pop("snap")
        with self.assertRaises(ValueError):
            center.unpack(self.s, data)

    def test_navigation_and_all_keys(self):
        self.p["enabled"].update(
            dict.fromkeys(harbor.TOOLS, True), arrows=True, taskview=True
        )
        g = t.apply(self.s)
        text = (g / "desktop.lua").read_text()
        self.assertEqual(text.count("SUPER + RIGHT"), 1)
        for x in (
            'workspace="+1"',
            'workspace="-1"',
            'direction="down"',
            *[f'tide" {key}' for key in (*NEW, "tasks")],
        ):
            self.assertIn(x, text)
        self.assertNotIn("$accent", (g / "bar.css").read_text())

    def test_group_wins(self):
        self.s["combos"][0]["key"] = self.p["keys"]["recent"]
        self.p["enabled"]["recent"] = True
        self.assertNotIn('tide" recent', d.lua(self.s))

    def test_lock_looks(self):
        for look in ah.LOOKS:
            with self.subTest(look=look):
                ah.set_look(self.p, look)
                g = t.apply(self.s)
                self.assertTrue((g / "lock.png").is_file())
                if look == "Summit":
                    self.assertEqual((g / "lock.png").resolve().name, "Summit.png")
                txt = (g / "lock.conf").read_text()
                self.assertEqual(txt.count("input-field {"), 1)
                self.assertEqual(txt.count("{"), txt.count("}"))
                self.assertIn("$TIME", txt)
                self.assertNotIn("grace", txt)
                self.assertEqual("current/lock.png" in txt, look != "Ink")

    def test_lock_options(self):
        self.p["enabled"].update(twelve=True, fade=True, mask=True, lock_date=True)
        for x in ("$TIME12", "hide_input = true", "fade_on_empty = true", "date "):
            self.assertIn(x, ah.lock(self.s))
        self.p["enabled"]["hide_clock"] = True
        self.assertNotIn("$TIME", ah.lock(self.s))

    def test_reject_invalid_settings(self):
        for key, value in [
            ("lock_wall", "/etc/hosts"),
            ("lock_style", "Custom"),
            ("play_mode", "Unknown"),
            ("cinema", {}),
            ("time_size", 400),
        ]:
            s = deepcopy(self.s)
            s["plus"][key] = value
            with self.assertRaises(ValueError):
                d.validate(s)

    def test_modes_reversible(self):
        orig = d.render(self.s)
        self.p["play_mode"] = "Cinema"
        self.assertNotIn("panel", t.services(self.s))
        self.assertIn("idle", t.services(self.s))
        files = d.render(self.s)
        self.assertIn("invisible=1\n[mode=quiet]", files["mako.conf"])
        self.assertIn("[urgency=critical]\ninvisible=0", files["mako.conf"])
        self.assertEqual(orig["idle.conf"], files["idle.conf"])
        self.p["play_mode"] = "Gaming"
        e = harbor.effective(self.s)
        self.assertEqual(e["sliders"]["Inside gap"], 0)
        self.assertFalse(e["flags"]["Animations"])
        self.p["play_mode"] = "Desktop"
        self.assertEqual(d.render(self.s), orig)

    def test_studio_pages(self):
        w = studio.Studio(t, 8)
        self.addCleanup(w.close)
        w.resize(1080, 700)
        w.show()
        APP.processEvents()
        self.assertTrue(w.lock_preview.isVisible())
        self.assertLessEqual(w.height(), 720)
        w.go(9)
        w.modes.setCurrentIndex(1)
        next(b for b in w.findChildren(QPushButton) if b.text() == "Use Gaming").click()
        self.assertEqual(w.s["plus"]["play_mode"], "Gaming")
        w.go(1)
        k = next(
            x for x in w.findChildren(QCheckBox) if x.text() == harbor.OPTIONS["arrows"]
        )
        old = k.isChecked()
        k.click()
        self.assertNotEqual(w.s["plus"]["enabled"]["arrows"], old)


class Windows(unittest.TestCase):
    def test_bounds(self):
        self.assertEqual(
            desk.areas(MON, 75, 0), ((-1920, 40, 1440, 1040), (-480, 40, 480, 1040))
        )
        m = dict(MON, transform=1, scale=1.5)
        for ratio in range(15, 86):
            left, right = desk.areas(m, ratio, 4)
            self.assertEqual(left[2] + right[2], 704)
            self.assertEqual(left[0] + left[2] + 8, right[0])
        for ratio in [True, 14, 86, 50.1]:
            with self.assertRaises(ValueError):
                desk.areas(m, ratio, 3)

    def pair(self, cancel):
        commands = []

        def control(cmd, value):
            if cmd == "dispatch":
                commands.append(value)
                return "ok"
            return json.dumps(
                {"activewindow": WIN[0], "monitors": [MON], "clients": WIN}[value]
            )

        def menu(title, opts):
            if cancel and title == "Left / right split":
                return None
            return opts[0]

        with (
            patch.object(t, "control", side_effect=control),
            patch.object(t, "menu", side_effect=menu),
        ):
            desk.snap(t, d.defaults())
        return commands

    def test_cancel(self):
        self.assertEqual(self.pair(True), [])

    def test_pair_lua(self):
        cmds = self.pair(False)
        self.assertEqual(len(cmds), 6)
        self.assertIn("address:0xa", cmds[0])
        self.assertIn("address:0xb", cmds[3])
        path = home / "layout.lua"
        path.write_text(
            "".join(
                f'hl.bind("SUPER + F{i}", {cmd})\n' for i, cmd in enumerate(cmds, 1)
            )
        )
        t.check(path)

    def test_task_filter(self):
        with (
            patch.object(t, "control", return_value=json.dumps(WIN)),
            patch.object(desk, "focus") as focus,
        ):
            w = a.build(t, d.defaults(), "tasks")
            self.addCleanup(w.timer.stop)
            self.addCleanup(w.close)
            self.assertEqual(w.items.count(), 2)
            w.findChild(QLineEdit).setText("Film")
            self.assertTrue(w.items.item(0).isHidden())
            w.items.itemActivated.emit(w.items.currentItem())
            focus.assert_called_once_with(t, "0xb")

    def test_private_and_bad_window(self):
        p = d.defaults()["plus"]
        p["enabled"]["private"] = True
        with patch.object(
            t, "control", return_value=json.dumps(WIN + [dict(WIN[0], address="0x1;")])
        ):
            cards = a.window_cards(t, p)
            self.assertEqual([c[1] for c in cards], ["", ""])


class Privacy(unittest.TestCase):
    def setUp(self):
        self.s = d.defaults()
        for name, val in [
            ("ROOT", home / "history" / self._testMethodName),
            ("state", lambda: self.s),
        ]:
            p = patch.object(t, name, val)
            p.start()
            self.addCleanup(p.stop)
        self.tracker = a.Tracker(t)
        self.addCleanup(self.tracker.stop)
        self.path = t.ROOT / "activity.json"

    def test_initially_off(self):
        self.assertEqual(a.preferences(t), (False, False, 7))
        self.tracker.poll(self.s)
        self.assertIsNone(self.tracker.job)
        self.assertFalse(self.path.exists())

    def test_media_filter(self):
        for x, out in [
            ("Paused\x1fTitle", ""),
            ("Playing\x1ffile:///home/me", ""),
            ("Playing\x1fC:\\home", ""),
            ("Playing\x1fSome   film", "Some film"),
        ]:
            with patch.object(a.sp, "check_output", return_value=x):
                self.assertEqual(a.video(), out)

    def test_private(self):
        a.configure(t, True, True, 7)
        self.s["plus"]["enabled"]["private"] = True
        with patch.object(t, "control") as ctl, patch.object(a, "video") as title:
            self.tracker.sample((True, True, 7), True)
            ctl.assert_not_called()
            title.assert_not_called()
            self.assertFalse(self.path.exists())

    def test_delete_and_permissions(self):
        a.configure(t, True, True, 7)
        with (
            patch.object(a, "video", return_value="Film"),
            patch.object(a, "windows", return_value=WIN),
        ):
            self.tracker.sample(a.preferences(t), False)
            self.assertNotIn("private tab", self.path.read_text())
            self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(len(json.loads(self.path.read_text())), 3)
            a.configure(t, True, False, 7)
            self.assertNotIn("Film", self.path.read_text())
            a.save(t, [])
            self.tracker.sample(a.preferences(t), False)
            self.assertFalse(self.path.exists())

    def test_stale_job(self):
        a.configure(t, False, False, 7)
        with patch.object(a, "video", return_value="Film"):
            self.tracker.sample((False, True, 7), False)
        self.assertFalse(self.path.exists())

    def test_expiry(self):
        now = int(time.time())
        a.configure(t, True, False, 7)
        a.save(t, [[now - i * 3600, "App", str(i)] for i in range(300)])
        self.assertEqual(len(json.loads(self.path.read_text())), 200)
        self.assertEqual(len(a.read(t, 1, now)), 25)
        with self.assertRaises(ValueError):
            a.configure(t, True, True, 31)


class Music(unittest.TestCase):
    def setUp(self):
        for k in ("widgets.json", "listening.json"):
            (t.ROOT / k).unlink(missing_ok=True)
        self.h = listening.Host(t)

    def tearDown(self):
        self.h.cleanup()
        self.h.hide()
        self.h.deleteLater()
        APP.processEvents()

    def test_faces(self):
        m = self.h.music
        self.assertEqual(m.face.count(), 17)
        for face in players.FACES:
            m.face.setCurrentText(face)
            self.assertEqual(m.cover.c["kind"], face)
            self.assertFalse(m.cover.grab().isNull())
        self.assertEqual(
            json.loads((t.ROOT / "listening.json").read_text())["face"], "Sleeve"
        )

    def test_freeze(self):
        tile = self.h.sample("Cassette", 410, 270)
        self.h.deck.data["source"] = "Auto"
        self.h.deck.remote.update(playing=True, position=6000, length=20000)
        tile.c["rotate"] = True
        tile.phase(1)
        self.assertEqual(tile.phase(2), 1)
        tile.rolling = None
        before = tile.grab().toImage()
        tile.elapsed += 0.23
        self.assertNotEqual(before, tile.grab().toImage())
        self.h.deck.remote["playing"] = False
        val = tile.phase(10)
        self.assertEqual(tile.phase(19), val)
        tile.c["rotate"] = False
        self.h.deck.remote["playing"] = True
        self.assertEqual(tile.phase(40), val)

    def test_pin_motion(self):
        h = self.h
        h.music.face.setCurrentText("Open reel")
        next(
            b for b in h.music.findChildren(QPushButton) if b.text() == "Pin player"
        ).click()
        self.assertEqual(h.tiles[0].c["kind"], "Open reel")
        h.deck.data["source"] = "Auto"
        h.deck.remote["playing"] = True
        h.changed()
        self.assertTrue(h.frames.isActive())
        h.deck.remote["playing"] = False
        h.changed()
        self.assertFalse(h.frames.isActive())


if __name__ == "__main__":
    unittest.main(verbosity=2)
