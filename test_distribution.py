"""Distribution regression checks run inside the existing isolated Qt suite."""

import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
import unittest

import marketplace as market
import platforms
import updates
import tide as t
import design


class Distribution(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.core = SimpleNamespace(ROOT=self.root, atomic=t.atomic)
        self.items = market.parse((t.HERE / "marketplace.json").read_bytes())
        self.row = dict(databaseId=555, number=19, headSha="4" * 40)

    def test_distribution_plans(self):
        for target in platforms.FAMILIES:
            with self.subTest(target=target):
                option = ["bash", t.HERE / "install.sh", "--distro", target, "--list"]
                base = subprocess.check_output(option, text=True).splitlines()
                self.assertIn("hyprland", base)
                self.assertNotIn("quickshell", base)
                extra = subprocess.check_output(
                    option + ["--shell", "--extras"], text=True
                ).splitlines()
                self.assertIn("quickshell", extra)
                self.assertIn("wf-recorder", extra)
                self.assertEqual(extra, platforms.plan(target, True, True))
                self.assertEqual(len(extra), len(set(extra)))
        self.assertNotEqual(
            subprocess.run(
                ["bash", t.HERE / "install.sh", "--distro", "invalid", "--list"],
                capture_output=True,
            ).returncode,
            0,
        )

    def test_preflight(self):
        self.assertTrue(platforms.version_ok("Hyprland v0.57.2"))
        self.assertFalse(platforms.version_ok("0.54.9"))
        self.assertFalse(platforms.version_ok("unknown"))
        with (
            patch("platforms.shutil.which", return_value="/bin/foo"),
            patch("platforms.sp.check_output", return_value="0.54.0"),
            self.assertRaises(ValueError),
        ):
            platforms.preflight()

    def test_managers(self):
        for target, manager in [
            ("ubuntu", "apt-get"),
            ("debian", "apt-get"),
            ("fedora", "dnf"),
        ]:
            with (
                patch("platforms.os.geteuid", return_value=1000),
                patch("platforms.detect", return_value=target),
                patch("platforms.sp.check_output", return_value="kitty\n"),
                patch("platforms.sp.run") as call,
            ):
                platforms.install(target, ["kitty", "unavailable"])
                call.assert_called_with(
                    ["sudo", manager, "install", "kitty"], check=True
                )
                with self.assertRaises(ValueError):
                    platforms.install("unknown", [])

    def test_themes(self):
        self.assertEqual(len(self.items), 9)
        for item in self.items.values():
            if item["kind"] == "theme":
                state = design.defaults()
                state["themes"][state["theme"]] = item["data"]
                design.validate(state)
                self.assertTrue(t.wall(item["data"]["wall"]).is_file())

    def test_catalog(self):
        item = self.items["focus"]
        market.install(self.core, item)
        market.install(self.core, dict(item, version=2))
        self.assertEqual(market.installed(self.core)["focus"]["version"], 2)
        with self.assertRaises(ValueError):
            market.install(self.core, item)
        market.remove(self.core, "focus")
        self.assertEqual(market.installed(self.core), {})

    def test_reject(self):
        item = self.items["focus"]
        for bad in [
            dict(item, id="../foo"),
            dict(item, title="<a>"),
            dict(item, kind="script"),
            dict(item, version=True),
            dict(item, exec="test"),
            dict(item, data=[["Private", "files"]]),
        ]:
            with self.assertRaises(ValueError):
                market.install(self.core, bad)
        for data in [b" " * 262145, json.dumps([item, item]).encode(), b"{}"]:
            with self.assertRaises(ValueError):
                market.parse(data)
        self.assertFalse((self.root / "marketplace").exists())

    def test_worker(self):
        for item in self.items.values():
            if item["kind"] == "card":
                result = market.render(item)
                self.assertEqual([i[0] for i in result], [i[0] for i in item["data"]])
        with (
            patch("marketplace.sp.run", return_value=SimpleNamespace(returncode=1)),
            self.assertRaises(ValueError),
        ):
            market.render(self.items["focus"])

    def test_provenance(self):
        with patch("updates.gh", return_value=json.dumps([self.row])) as gh:
            updates.verify("bundle", updates.latest()["headSha"])
            for arg in (
                updates.REPO,
                updates.REPO + "/" + updates.WORKFLOW,
                updates.REF,
                self.row["headSha"],
                "--deny-self-hosted-runners",
            ):
                self.assertIn(arg, gh.call_args.args)
        with (
            patch("updates.gh", side_effect=["", ValueError("bad identity")]),
            patch("updates.unpack") as unpack,
            self.assertRaises(ValueError),
        ):
            updates.stage(self.row, self.root)
        unpack.assert_not_called()

    def test_replay_and_pin(self):
        folder = self.root / "updates"
        folder.mkdir()
        (folder / "state.json").write_text('{"number":19}')
        with (
            patch("updates.os.geteuid", return_value=1000),
            patch.dict(
                os.environ, {"WAYLAND_DISPLAY": "", "HYPRLAND_INSTANCE_SIGNATURE": ""}
            ),
            patch("updates.latest", return_value=self.row),
            patch("updates.stage") as stage,
        ):
            for sha in ("3" * 40, self.row["headSha"]):
                with self.assertRaises(ValueError):
                    updates.run(self.core, ["apply", sha])
            stage.assert_not_called()

    def test_recovery(self):
        core = self.core
        core.LIVE = self.root / "current"
        core.ENTRY = self.root / "entry"
        core.BIN = self.root / "launcher"
        core.LOADER = "loader"
        core.HERE = self.root
        core.ENTRY.write_text(core.LOADER)
        core.BIN.write_text("original")
        core.point = t.point
        core.check = lambda file: self.assertEqual(file.read_text(), "desktop")
        gen = self.root / "v1"
        gen.mkdir()
        (gen / "desktop.lua").write_text("desktop")
        t.point(core.LIVE, gen)

        def fail(*args, **kw):
            core.BIN.write_text("broken")
            raise OSError("installation failed")

        with (
            patch("horizon.backup"),
            patch("updates.sp.run", side_effect=fail),
            self.assertRaises(OSError),
        ):
            updates.apply(core, self.row, self.root, self.root)
        self.assertEqual(core.BIN.read_text(), "original")
        self.assertEqual((core.LIVE / "desktop.lua").read_text(), "desktop")

    def test_archive(self):
        file = self.root / updates.ASSET
        for i, (name, kind) in enumerate(
            [
                ("../escape", tarfile.REGTYPE),
                ("/etc/foo", tarfile.REGTYPE),
                ("abc", tarfile.SYMTYPE),
                ("missing", tarfile.REGTYPE),
            ]
        ):
            with tarfile.open(file, "w:gz") as archive:
                entry = tarfile.TarInfo(name)
                entry.type = kind
                archive.addfile(entry)
            with self.assertRaises(ValueError):
                updates.unpack(file, self.root / str(i))
        self.assertFalse((self.root / "escape").exists())

    def test_live_diagnostics(self):
        for response in ("[]", '[""]', '[" ", ""]'):
            with patch.object(t, "control", return_value=response):
                t.reload()
        for response in ('["", "unknown window rule"]', "{}", "[null]"):
            with (
                patch.object(t, "control", return_value=response),
                self.assertRaises(RuntimeError),
            ):
                t.reload()

    def test_loaded_shortcuts(self):
        combo = dict(id="123456789012", key="SUPER+ALT+D")
        binding = dict(modmask=72, key="d", arg="", dispatcher="lua")
        self.assertFalse(t.missing_shortcuts([combo], [binding]))
        for invalid in (
            dict(modmask=64),
            dict(key="f"),
            dict(submap="resize"),
            dict(arg="launch 999999999999"),
        ):
            self.assertEqual(
                t.missing_shortcuts([combo], [{**binding, **invalid}]), [combo["id"]]
            )

    def test_live_profile(self):
        template = self.root / "template"
        template.mkdir()
        (template / "profiledef.sh").write_text('iso_name="archlinux"\n')
        (template / "packages.x86_64").write_text("base\nmesa\n")
        profile = self.root / "live"
        subprocess.run(
            ["bash", t.HERE / "live_iso.sh", "--prepare", profile, template], check=True
        )
        fs = profile / "airootfs"
        self.assertTrue(all((fs / "opt/tide" / item).is_file() for item in t.ASSETS))
        self.assertFalse((fs / "opt/tide/.git").exists())
        packages = (profile / "packages.x86_64").read_text().splitlines()
        self.assertIn("hyprland", packages)
        self.assertIn("copytoram=n", (profile / "profiledef.sh").read_text())
        self.assertNotIn("quickshell", packages)
        self.assertEqual(packages.count("mesa"), 1)
        self.assertIn(
            "--autologin tide",
            (fs / "etc/systemd/system/getty@tty1.service.d/autologin.conf").read_text(),
        )
        for path in [
            "opt/tide/live-user",
            "opt/tide/live-check",
            "etc/skel/.bash_profile",
        ]:
            subprocess.run(["bash", "-n", fs / path], check=True)

    def test_target_filters(self):
        import tide_install as ti

        base = dict(
            name="nvme0n1",
            type="disk",
            size=40 * ti.GiB,
            ro=False,
            rm=False,
            tran="nvme",
            mountpoints=[None],
        )
        self.assertTrue(ti.candidate(base, set()))
        for change in [
            dict(name="loop0"),
            dict(type="rom"),
            dict(ro=True),
            dict(rm=True),
            dict(tran="usb"),
            dict(size=25 * ti.GiB),
            dict(mountpoints=["/run/archiso/bootmnt"]),
        ]:
            self.assertFalse(ti.candidate(base | change, set()))
        part = base | dict(name="nvme0n1p1", type="part")
        for change in [
            dict(type="crypt"),
            dict(type="lvm"),
            dict(mountpoints=["/home"]),
        ]:
            self.assertFalse(ti.candidate(base | dict(children=[part | change]), set()))
        self.assertFalse(ti.candidate(base | dict(children=[part]), {"/dev/nvme0n1p1"}))

    def test_target_confirmation(self):
        import tide_install as ti

        disk = dict(path="/dev/vda", seq=81)
        req = dict(
            user="qastudent",
            host="tide-pc",
            zone="UTC",
            password="sample for tests",
            ack=True,
            disk=disk,
            confirm="erase vda",
        )
        self.assertEqual(ti.validate(req, [disk]), "/dev/vda")
        for change in [
            dict(ack=False),
            dict(user="root"),
            dict(host="-f"),
            dict(password="short"),
            dict(user="tide"),
            dict(zone="../etc"),
            dict(password="new\nroot:pass"),
            dict(confirm="erase sda"),
        ]:
            with self.assertRaises(ValueError):
                ti.validate(req | change, [disk])
        for current in [[], [disk | dict(seq=82)]]:
            with self.assertRaises(ValueError):
                ti.validate(req, current)

    def test_installer_review_invalidated(self):
        from PySide6.QtTest import QTest
        import install_window as ui

        disk = dict(
            path="/dev/vda",
            seq=2,
            size=40 * ui.ti.GiB,
            model="Example",
            serial="ABC",
            partitions=[],
        )
        with (
            patch.object(ui.ti, "disks", return_value=[disk]) as scan,
            patch.object(ui, "QProcess") as process,
        ):
            win = ui.Setup()
            self.addCleanup(win.close)
            self.addCleanup(QTest.qWait, 250)
            win.advance()
            win.advance()
            self.assertEqual(win.page, 1)
            win.drive.setCurrentIndex(1)
            win.advance()
            win.user.setText("qastudent")
            win.password.setText("long test password")
            win.advance()
            self.assertEqual(win.page, 2)
            win.repeat.setText(win.password.text())
            win.advance()
            self.assertEqual(win.page, 3)
            win.ack.setChecked(True)
            win.confirm.setText("erase vda")
            win.previous()
            win.advance()
            self.assertFalse(win.ack.isChecked())
            self.assertFalse(win.confirm.text())
            win.ack.setChecked(True)
            win.confirm.setText("erase vda")
            scan.return_value = [disk | dict(seq=3)]
            win.advance()
            self.assertIn("Disk changed", win.error.text())
            process.assert_not_called()

    def test_corrupt_media_stops_before_writes(self):
        import tide_install as ti

        source = self.root / "airootfs.sfs"
        source.write_bytes(b"truncated")
        (self.root / "airootfs.sha512").write_text("0" * 128)
        disk = dict(path="/dev/vda", seq=9)
        req = dict(
            disk=disk,
            user="qastudent",
            host="test",
            password="test credential",
            ack=True,
            confirm="erase vda",
            zone="UTC",
        )
        with (
            patch.object(ti, "disks", return_value=[disk]),
            patch.object(ti, "MEDIA", self.root),
            patch.object(ti, "SOURCE", source),
            patch.object(ti, "run") as run,
            patch.object(ti, "partition") as partition,
        ):
            with self.assertRaisesRegex(ValueError, "Damaged installation media"):
                ti.perform(req)
            partition.assert_not_called()
            run.assert_not_called()
