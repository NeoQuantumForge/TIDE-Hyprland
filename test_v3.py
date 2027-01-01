"""Offscreen acceptance checks. Use no personal library or credentials."""

from test_tide import APP, home, t, d, patch, unittest, QTest
import math, time, wave, json
from array import array
import center, harbor, instruments as ins, listening, soundstage as music, desk, studio


class TestDesktop(unittest.TestCase):
    def test_personal_defaults(self):
        x = d.defaults()
        self.assertEqual(
            (x["theme"], x["themes"][x["theme"]]["wall"]), ("Lagoon", "Coast")
        )
        self.assertEqual([k for k, v in x["plus"]["enabled"].items() if v], ["shot"])
        self.assertFalse({"SUPER+ALT+M", "SUPER+ALT+U"} & set(harbor.bindings(x)))

    def test_migrate_v2(self):
        old = d.defaults()
        old["theme"] = "Ember"
        old["plus"].pop("strips")
        for k in ("music", "widgets"):
            old["plus"]["keys"].pop(k)
            old["plus"]["enabled"].pop(k)
        harbor.migrate(old)
        d.validate(old)
        self.assertEqual(old["theme"], "Ember")
        self.assertFalse(old["plus"]["enabled"]["music"])

    def test_ten_looks(self):
        s = d.defaults()
        self.assertEqual(len(center.PRESETS), 10)
        for name in center.PRESETS:
            v = center.preset(s, name)
            self.assertEqual(v["combos"], s["combos"])
            self.assertEqual(v["plus"]["enabled"], s["plus"]["enabled"])
            t.apply(v, refresh=False)
        self.assertEqual(s, d.defaults())

    def test_panel_sort(self):
        x = d.defaults()
        p = x["plus"]["strips"]
        p[1].append(p[0].pop())
        d.validate(x)
        self.assertEqual(d.panel_config(x)["modules-center"][-1], "hyprland/workspaces")
        p[1].append("extra")
        with self.assertRaises(ValueError):
            d.validate(x)

    def test_import_excludes_commands(self):
        s = d.defaults()
        a = center.exchange(s)
        self.assertNotIn("firefox", json.dumps(a))
        self.assertEqual(center.unpack(s, a), s)
        a["scene"]["group"] = "1" * 12
        with self.assertRaises(ValueError):
            center.unpack(s, a)

    def test_control_center(self):
        w = studio.Studio(t, 7)
        w.show()
        APP.processEvents()
        self.assertFalse(w.grab().isNull())
        w.close()

    def test_overview_filter(self):
        cl = [
            dict(
                title="Window",
                address="0x1",
                workspace={"id": 2},
                monitor=0,
                at=[0, 0],
                size=[400, 300],
                **{"class": "kitty"},
            )
        ]
        m = [dict(name="Panel", id=0, width=800, height=600, scale=1, x=0, y=0)]
        with patch.object(
            t,
            "control",
            side_effect=lambda a, b: json.dumps(
                dict(activeworkspace={"id": 1}, clients=cl, monitors=m)[b]
            ),
        ):
            w = desk.Overview(t, d.defaults())
            w.show()
            APP.processEvents()
            self.assertTrue(w.mini[2].isVisible())
            self.assertFalse(w.mini[3].isVisible())
            w.occupied.setChecked(False)
            self.assertTrue(w.mini[3].isVisible())
            w.columns.setValue(2)
            w.output.setCurrentIndex(1)
            self.assertEqual(w.boards[2].count(), 1)
            w.timer.stop()
            w.close()

    def test_online_opt_in(self):
        for k in ("GitHub", "Weather"):
            self.assertFalse(ins.defaults(k)["text"])
        for k, x in [
            ("GitHub", "test/../../a"),
            ("Weather", "NaN,4"),
            ("Weather", "-56,200"),
        ]:
            with self.assertRaises(ValueError):
                ins.endpoint(k, x)
        self.assertIn("api.open-meteo.com", ins.endpoint("Weather", "33,73"))
        days = ins.CalendarData()
        days.feed('<td data-date="2026-08-01" data-level="3"></td>')
        self.assertEqual(days.days["2026-08-01"], 3)

    def test_shape(self):
        for kind in ins.KINDS:
            ins.validate(ins.defaults(kind))
        for k, v in [
            ("opacity", 120),
            ("w", 0),
            ("path", "../bad"),
            ("keep", "yes"),
            ("base", "red;"),
        ]:
            with self.assertRaises(ValueError):
                ins.validate(dict(ins.defaults("Clock"), **{k: v}))

    def test_injected_fft_peak(self):
        vals = ins.bands(
            [int(3000 * math.sin(2 * math.pi * 37 * i / 512)) for i in range(512)]
        )
        self.assertEqual(len(vals), 64)
        self.assertEqual(vals.index(max(vals)), 9)
        self.assertFalse(any(ins.bands([0] * 512)))

    def test_external_data(self):
        with patch(
            "panel.read",
            return_value="\x1f".join(
                [
                    "Playing",
                    "A",
                    "Title",
                    "B",
                    "https://example.org/img",
                    "2500000",
                    "5400000",
                    "desktop",
                    "0.6",
                ]
            ),
        ):
            data = music.read_remote("desktop")
            self.assertEqual(
                (data["volume"], data["position"], data["art"]), (60, 2500, "")
            )

    def test_m3u(self):
        (home / "file.mp3").write_bytes(b"")
        p = home / "list.m3u"
        p.write_text("#EXTM3U\nfile.mp3\nfile.mp3\nhttp://example.org/t.mp3\nmissing\n")
        self.assertEqual(music.m3u(p), [str(home / "file.mp3")])

    def test_install_assets(self):
        for k in ("center", "soundstage", "instruments", "listening"):
            self.assertIn(k + ".py", t.ASSETS)


class TestListening(unittest.TestCase):
    def setUp(self):
        for k in ["widgets.json", "listening.json"]:
            (t.ROOT / k).unlink(missing_ok=True)
        self.h = listening.Host(t)

    def tearDown(self):
        self.h.cleanup()
        self.h.hide()
        self.h.deleteLater()
        APP.processEvents()

    def test_widgets_render(self):
        for kind in ins.KINDS:
            z = self.h.sample(kind, 110, 110)
            self.assertFalse(z.grab().isNull(), kind)
            z.deleteLater()

    def test_pin_style_lifetime(self):
        a = self.h.create(ins.defaults("Now playing"))
        b = self.h.create(ins.defaults("Picture"))
        self.h.editor.reload(b)
        e = self.h.editor
        for k, n in [("w", 376), ("h", 125), ("radius", 27), ("border", 3)]:
            e.fields[k].setValue(n)
        e.fields["keep"].setChecked(True)
        e.apply()
        restored = json.loads((t.ROOT / "widgets.json").read_text())
        self.assertEqual(restored, [b.c])
        self.assertEqual(b.c["border"], 3)
        self.assertEqual(b.c["radius"], 27)
        self.assertNotIn(a.c, restored)
        self.h.change(b, "keep", False)
        self.assertEqual(json.loads((t.ROOT / "widgets.json").read_text()), [])

    def test_restart(self):
        t.atomic(
            t.ROOT / "widgets.json",
            json.dumps([dict(ins.defaults("Cover"), keep=True, x=33, y=50)]),
        )
        self.h.read()
        self.assertEqual(self.h.tiles[0].c["x"], 33)
        self.assertEqual(self.h.tiles[0].c["border"], 0)
        self.assertFalse(self.h.deck.playing)
        self.h.remove(self.h.tiles[0])
        self.assertFalse(self.h.tiles)

    def test_monitor_fallback(self):
        c = dict(ins.defaults("Cover"), monitor="Missing", x=60000, y=-10000)
        x, y, w, h = listening.geometry(c, APP.screens())
        self.assertGreaterEqual(y, 0)
        self.assertLessEqual(x + w, APP.primaryScreen().geometry().width())

    def test_local_decode(self):
        path = home / "signal.wav"
        with wave.open(str(path), "wb") as stream:
            stream.setparams((1, 2, 44100, 0, "NONE", ""))
            stream.writeframes(
                array(
                    "h", [int(25 * math.sin(i * 0.2)) for i in range(44100 * 5)]
                ).tobytes()
            )
        z = self.h.create(ins.defaults("Spectrum"))
        deck = self.h.deck
        self.h.music.append([str(path)])
        deck.out.setMuted(True)
        deck.command("play-pause")
        for i in range(60):
            QTest.qWait(50)
            if self.h.spectrum.last_audio and deck.position > 0:
                break
        self.assertGreater(deck.position, 0)
        self.assertGreater(self.h.spectrum.last_audio, 0)
        self.assertEqual(len(self.h.spectrum.bands), 64)
        deck.command("position", 1200)
        self.assertGreaterEqual(deck.position, 1000)
        self.h.music.sleep(2)
        deck.until = time.monotonic() - 1
        deck.tick()
        self.assertFalse(deck.playing)
        self.h.remove(z)

    def test_playlist_and_song_art(self):
        p = home / "named.ogg"
        p.touch()
        self.h.music.append([str(p)])
        dck = self.h.deck
        dck.data["covers"]["Queue"] = str(t.wall("Orbit"))
        dck.data["pictures"][str(p)] = str(t.wall("Coast"))
        self.h.music.pin_list()
        self.h.music.pin()
        self.assertEqual(
            [z.c["path"] for z in self.h.tiles],
            [str(t.wall("Orbit")), str(t.wall("Coast"))],
        )
        self.h.music.like()
        dck.save()
        self.assertIn(str(p), json.loads(dck.path.read_text())["likes"])
        self.assertFalse(dck.path.stat().st_mode & 0o077)

    def test_sleep_never_autostarts(self):
        self.h.deck.until = time.monotonic() - 1
        self.h.deck.tick()
        self.assertFalse(self.h.deck.playing)

    def test_source_controls(self):
        self.h.deck.select_source("MPRIS myplayer")
        with (
            patch("shutil.which", return_value="/usr/bin/playerctl"),
            patch.object(t, "open_app") as run,
        ):
            self.h.deck.command("next")
            run.assert_called_once_with(["playerctl", "--player=myplayer", "next"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
