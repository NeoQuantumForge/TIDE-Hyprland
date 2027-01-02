"""TIDE desktop controller. Run as the logged-in user."""

import contextlib
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile
import time
from uuid import uuid4
import design as d
import atlas
import harbor, bridge

HERE = Path(__file__).resolve().parent
ROOT = Path.home() / ".config/tide"
LIVE = ROOT / "current"
ENTRY = Path.home() / ".config/hypr/hyprland.lua"
BIN = Path.home() / ".local/bin/tide"
LOADER = '-- Managed by TIDE Desktop\ndofile(os.getenv("HOME") .. "/.config/tide/current/desktop.lua")\n'
ASSETS = (
    "tide.py",
    "horizon.py",
    "LICENSE",
    "SOURCES.md",
    "marketplace.py",
    "marketplace.json",
    "extension_worker.py",
    "updates.py",
    "platforms.py",
    "horizon_ui.py",
    "prism.py",
    "resonance.py",
    "LiveWindows.qml",
    "stations.py",
    "horizon_tools.py",
    *bridge.ASSETS,
    "afterhours.py",
    "players.py",
    "activity.py",
    "Summit.png",
    "harbor.py",
    "extensions.py",
    "capture.py",
    "desk.py",
    "canvas.py",
    "listening.py",
    "instruments.py",
    "soundstage.py",
    "center.py",
    "packs.json",
    "design.py",
    "studio.py",
    "pinboard.py",
    "panel.py",
    "monitor.py",
    "gallery.py",
    "atlas.py",
    "sources.json",
    "collections_sync.py",
    *atlas.BUILTIN.values(),
)


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="w") as tmp:
        tmp.write(data)
    os.replace(tmp.name, path)


def point(link, destination):
    temp = link.with_name("." + uuid4().hex)
    temp.symlink_to(destination)
    temp.replace(link)


@contextlib.contextmanager
def exclusive():
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (ROOT / "write.lock").open("a") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        yield


def runtime():
    base = os.getenv("XDG_RUNTIME_DIR")
    sig = os.getenv("HYPRLAND_INSTANCE_SIGNATURE", "")
    if base and re.fullmatch("[a-zA-Z0-9_-]+", sig) and Path(base).is_absolute():
        return Path(base) / ("tide-" + sig)


def state(folder=LIVE):
    s = (
        json.loads((folder / "settings.json").read_text())
        if (folder / "settings.json").exists()
        else d.defaults()
    )
    r = runtime()
    if r and (r / "session.json").is_file():
        s["combos"].extend(json.loads((r / "session.json").read_text()))
    for flag, value in d.defaults()["flags"].items():
        s["flags"].setdefault(flag, value)
    for name, preset in d.THEMES.items():
        s["themes"].setdefault(name, preset.copy())
    for name, profile in s["themes"].items():
        key = profile["wall"]
        if key in RETIRED or (
            key in atlas.EXTERNAL and not atlas.external_path(key).is_file()
        ):
            profile["wall"] = d.THEMES[name]["wall"]
    harbor.migrate(s)
    d.validate(s)
    return s


# Migrate old profile choices while preserving private imports and user colors.
RETIRED = set(
    """Abyss|After Hours|Alpenglow|Arcade|Atrium|Autumn Press|Axis|Backplane|Balance|Bauhaus|Black Spruce|Blue Door|Bubblegum|Cassette|Clay Sea|Cloud Sea|Cold Creek|Copper Veins|Courtyard|Crossbar|Datapath|Daydream|Driftwood|Dune Walker|Eclipse|Eucalyptus|Far Orbit|Fireflies|First Light|First Snow|Flying Foam|Fog Bank|Fresh Air|Gates|Ghost Town|Glass District|Harmonics|Helios|High Line|High Tide|Hypnosis|Ice Giant|Indigo Fern|Ink Peak|Ivory Wind|Laser Lake|Last Sail|Lava Bed|Lightkeeper|Lime Sky|Lunar Dust|Magnetic|Marble|Mercury|Mesa|Midnight Garden|Mirage|Moon Sand|Neon Rain|Night Ferry|Night Pines|North Star|Obscura|Obsidian|Olive Branch|Opal|Outrun|Paper Cut|Photon|Polar Night|Portico|Red Summit|Ribbon Lake|Roman Sun|Saffron|Signal Hill|Silica|Silk Road|Silver Lake|Solar Storm|Solitude|Sonar|Strata|Sunset Drive|The Steps|Twin Suns|Undertow|Violet Grid|White Valley|Wild Mint|Winter Lights|Zenith|Zero Day""".split(
        "|"
    )
)


def raw_wall(name, source=HERE):
    if name in atlas.BUILTIN:
        return source / atlas.BUILTIN[name]
    if name in atlas.EXTERNAL:
        return (
            atlas.still(name)
            if atlas.movie(name) or atlas.still(name).is_file()
            else atlas.external_path(name)
        )
    if not re.fullmatch("[a-f0-9]{64}", name):
        raise ValueError("Unknown wallpaper")
    return ROOT / "images" / (name + ".png")


def wall(name, source=HERE):
    original = raw_wall(name, source)
    if original.suffix.lower() == ".png":
        return original
    from PySide6.QtGui import QImageReader

    directory = ROOT / "wall-cache"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    slug = atlas.EXTERNAL[name][3] if name in atlas.EXTERNAL else name
    path = directory / (slug + ".png")
    if not path.is_file():
        reader = QImageReader(str(original))
        reader.setAutoTransform(True)
        image = reader.read()
        temp = directory / (uuid4().hex + ".png")
        try:
            if image.isNull() or not image.save(str(temp), "PNG", 80):
                raise OSError("Cannot decode " + atlas.title(name))
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
    return path


def check(file):
    result = sp.run(
        ["Hyprland", "--verify-config", "-c", file],
        capture_output=True,
        text=True,
        timeout=15,
    )
    log = result.stdout + result.stderr
    if result.returncode or "config ok" not in log.lower():
        raise RuntimeError("Hyprland rejected the configuration\n" + log[-1600:])


def control(*args):
    p = sp.run(["hyprctl", *args], text=True, capture_output=True, timeout=8)
    if p.returncode:
        raise RuntimeError(p.stderr or p.stdout or "Hyprland IPC unavailable")
    return p.stdout.strip()


def config_errors():
    # Hyprland 0.57 may encode a successful validation as [""].
    entries = json.loads(control("-j", "configerrors") or "[]")
    if not isinstance(entries, list) or not all(isinstance(e, str) for e in entries):
        raise RuntimeError("Unexpected Hyprland configuration response")
    return [e for e in entries if e.strip()]


def missing_shortcuts(combos, binds):
    # Lua dispatchers may expose a function rather than the command string.
    bits = {"SUPER": 64, "CTRL": 4, "SHIFT": 1, "ALT": 8}
    missing = []
    for combo in combos:
        *mods, key = d.key(combo["key"]).split("+")
        mask = sum(bits[m] for m in mods)
        matches = [
            b
            for b in binds
            if str(b.get("key", "")).upper() == key
            and b.get("modmask") == mask
            and not b.get("submap")
        ]
        if not any(
            combo["id"] in str(b.get("arg", ""))
            or "launch " not in str(b.get("arg", ""))
            for b in matches
        ):
            missing.append(combo["id"])
    return missing


def reload():
    control("reload")
    errors = config_errors()
    if errors:
        raise RuntimeError(str(errors))


def apply(s, expected=None, refresh=True, source=HERE):
    d.validate(s)
    temp = [c for c in s["combos"] if c["temporary"]]
    r = runtime()
    if temp and not r:
        raise ValueError("Session shortcuts need a running Hyprland session.")
    image = wall(s["themes"][s["theme"]]["wall"], source)
    files = d.render(s, image)
    if not image.is_file():
        raise FileNotFoundError(image)
    with exclusive():
        prev = LIVE.resolve() if LIVE.exists() else None
        if expected and prev != expected:
            raise ValueError(
                "Settings changed elsewhere. Reopen TIDE to edit the latest version."
            )
        gen = ROOT / "versions" / uuid4().hex
        gen.mkdir(parents=True, mode=0o700)
        snapshot = {}
        try:
            for name, data in files.items():
                (gen / name).write_text(data)
            (gen / "wall.png").symlink_to(image)
            import afterhours

            lock_image = afterhours.background(sys.modules[__name__], s, source)
            if not lock_image.is_file():
                raise FileNotFoundError(lock_image)
            (gen / "lock.png").symlink_to(lock_image)
            saved = {**s, "combos": [c for c in s["combos"] if not c["temporary"]]}
            (gen / "settings.json").write_text(json.dumps(saved, indent=2))
            if r:
                r.mkdir(mode=0o700, exist_ok=True)
                if r.is_symlink() or r.stat().st_uid != os.getuid():
                    raise ValueError("Unsafe runtime directory")
                for name, data in [
                    ("session.json", json.dumps(temp)),
                    ("keys.lua", d.bindings(s, True)),
                ]:
                    path = r / name
                    snapshot[path] = path.read_text() if path.exists() else None
                    atomic(path, data)
                (gen / "check.lua").write_text(d.lua(s, r / "keys.lua"))
                check(gen / "check.lua")
                (gen / "check.lua").unlink()
            check(gen / "desktop.lua")
            point(LIVE, gen)
            if refresh and r and ENTRY.is_file() and ENTRY.read_text() == LOADER:
                reload()
        except BaseException:
            for path, old in snapshot.items():
                if old is None:
                    path.unlink(missing_ok=True)
                else:
                    atomic(path, old)
            if LIVE.resolve() == gen:
                if prev:
                    point(LIVE, prev)
                else:
                    LIVE.unlink()
                if refresh and r and prev:
                    with contextlib.suppress(Exception):
                        reload()
            shutil.rmtree(gen)
            raise
        if prev:
            point(ROOT / "previous", prev)
        # Only delete older directories marked as our own, never imported artwork.
        (gen / ".tide").touch()
        for other in gen.parent.iterdir():
            if (
                other not in (prev, gen)
                and re.fullmatch("[a-f0-9]{32}", other.name)
                and not other.is_symlink()
                and (other / ".tide").is_file()
            ):
                shutil.rmtree(other, ignore_errors=True)
    return gen


def desktop_entry():
    directory = Path.home() / ".local/share/applications"
    path = directory / "tide-studio.desktop"
    if path.is_symlink() or (
        path.exists() and "X-Tide-Managed=true" not in path.read_text().splitlines()
    ):
        print("Skipped existing desktop entry", path)
        return
    safe = str(BIN).replace("%", "%%")
    if any(c in safe for c in ['"', "\\", "$", "\x60", "\n", "\r"]):
        return
    atomic(
        path,
        f"""[Desktop Entry]
Type=Application
Name=TIDE Desktop Studio
Comment=Personalize themes, windows and shortcuts
Icon=preferences-desktop
Exec="{safe}" settings
Terminal=false
Categories=Settings;DesktopSettings;
X-Tide-Managed=true
""",
    )
    path.chmod(0o644)


def checkpoint(s, replace=False):
    """Local recovery point. Keep launch definitions private, omit session keys."""
    d.validate(s)
    with exclusive():
        target = ROOT / "personal" / "settings.json"
        if not replace and target.exists():
            return
        saved = {**s, "combos": [c for c in s["combos"] if not c["temporary"]]}
        atomic(target, json.dumps(saved, indent=2))


def recover():
    version = LIVE.resolve()
    target = ROOT / "personal"
    if not (target / "settings.json").is_file():
        raise ValueError("No personal checkpoint")
    apply(state(target), version)


def install(activate=False, extended=False):
    for item in ASSETS:
        if not (HERE / item).is_file():
            raise FileNotFoundError(item)
    if BIN.is_symlink() or (
        BIN.exists() and not BIN.read_bytes().startswith(b"#!/bin/sh\n# TIDE Desktop\n")
    ):
        raise ValueError("Existing unrelated launcher at " + str(BIN))
    if ENTRY.is_symlink():
        raise ValueError("Move your symlink aside manually before installing TIDE.")
    foreign = ENTRY.exists() and ENTRY.read_text() != LOADER
    legacy = ENTRY.with_suffix(".conf").exists() and not ENTRY.exists()
    if (foreign or legacy) and not activate:
        raise ValueError(
            "Existing Hyprland configuration. Review it and use --activate to back up and switch."
        )
    if os.getenv("HYPRLAND_INSTANCE_SIGNATURE") and (foreign or legacy):
        raise ValueError("Log out of Hyprland first and install from a TTY.")
    s = state()
    checkpoint(s)
    dest = Path.home() / ".local/share/tide" / uuid4().hex
    dest.mkdir(parents=True)
    for item in ASSETS:
        (dest / item).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(HERE / item, dest / item)
    if extended:
        sp.run(["bash", dest / "scripts/build-shell.sh"], check=True)
    # Reference the installed copy of the wallpapers, independent of the checkout.
    apply(s, refresh=False, source=dest)
    atomic(
        BIN,
        '#!/bin/sh\n# TIDE Desktop\nexec /usr/bin/python3 -E -s "$HOME/.local/share/tide/'
        + dest.name
        + '/tide.py" "$@"\n',
    )
    BIN.chmod(0o700)
    if foreign:
        backup = ENTRY.with_name("hyprland.lua.before-tide-" + uuid4().hex)
        shutil.copy2(ENTRY, backup)
        atomic(ROOT / "backup", backup.name)
        print("Backup:", backup)
    if not ENTRY.exists() or foreign:
        atomic(ENTRY, LOADER)
    try:
        check(ENTRY)
    except Exception:
        if foreign or not (ROOT / "previous").exists():
            restore()
        raise
    desktop_entry()
    print("TIDE installed. Start Hyprland from a fresh login. Super+I opens settings.")


def restore():
    if ENTRY.is_symlink() or not ENTRY.is_file() or ENTRY.read_text() != LOADER:
        raise ValueError("Hyprland entry was changed. Refusing to overwrite.")
    if (ROOT / "backup").exists():
        name = (ROOT / "backup").read_text()
        if not re.fullmatch(r"hyprland\.lua\.before-tide-[0-9a-f]{32}", name):
            raise ValueError("Unexpected backup name")
        atomic(ENTRY, ENTRY.with_name(name).read_text())
        (ROOT / "backup").unlink()
    else:
        ENTRY.unlink()
    path = Path.home() / ".local/share/applications/tide-studio.desktop"
    if (
        path.is_file()
        and not path.is_symlink()
        and "X-Tide-Managed=true" in path.read_text().splitlines()
    ):
        path.unlink()
    print(
        "Removed the TIDE entry. Previous configuration and installed packages are retained."
    )


def open_app(args):
    if args[0] == "kitty" and "-c" not in args and "--config" not in args:
        args = ["kitty", "--config", LIVE / "kitty.conf", *args[1:]]
    return sp.Popen(args, start_new_session=True)


def launch(uid, index=None):
    c = next((x for x in state()["combos"] if x["id"] == uid), None)
    if not c:
        raise ValueError("Shortcut no longer exists")
    jobs = d.commands(c["lines"])
    if index is not None:
        os.execvp(*exec_args(jobs[index][1]))
    for _, args in jobs:
        if not shutil.which(args[0]):
            raise ValueError("Application missing from PATH: " + args[0])
    for i, (ws, args) in enumerate(jobs):
        if ws:
            if not runtime():
                raise ValueError("Workspace targets require Hyprland")
            cmd = d.CLI + f"run {uid} {i}"
            result = control(
                "dispatch", f"hl.dsp.exec_cmd('{cmd}', {{workspace=\"{ws} silent\"}})"
            )
            if result and result.lower() != "ok":
                raise RuntimeError(result)
        else:
            open_app(args)


def exec_args(args):
    if args[0] == "kitty" and "--config" not in args and "-c" not in args:
        args = ["kitty", "--config", str(LIVE / "kitty.conf"), *args[1:]]
    return args[0], args


def menu(title, options):
    p = sp.run(
        ["rofi", "-theme", LIVE / "theme.rasi", "-dmenu", "-no-custom", "-p", title],
        input="\n".join(options),
        text=True,
        capture_output=True,
    )
    return p.stdout.strip() if p.returncode == 0 else ""


def power():
    action = menu("TIDE", ["Lock", "Log out", "Restart", "Power off"])
    if action == "Lock":
        return main(["lock"])
    if (
        action
        and menu(action + "?  Unsaved work will be lost", ["Cancel", "Confirm"])
        == "Confirm"
    ):
        if action == "Log out":
            control("dispatch", "hl.dsp.exit()")
        else:
            sp.run(
                ["systemctl", {"Restart": "reboot", "Power off": "poweroff"}[action]],
                check=True,
            )


def services(s):
    s = harbor.effective(s)
    commands = {
        "background": [
            "swaybg",
            "-i",
            LIVE / "wall.png",
            "-m",
            s["choices"]["Wallpaper fit"],
        ],
        "panel": ["waybar", "-c", LIVE / "bar.json", "-s", LIVE / "bar.css"],
        "notifications": ["mako", "-c", LIVE / "mako.conf"],
        "idle": ["hypridle", "-c", LIVE / "idle.conf"],
    }
    key = s["themes"][s["theme"]]["wall"]
    p = s["plus"]
    if p["enabled"]["per_output"] and p["outputs"]:
        bg = ["swaybg", "-o", "*", *commands["background"][1:]]
        for output, selection in p["outputs"].items():
            try:
                path = wall(selection)
                if path.is_file():
                    bg.extend(
                        ["-o", output, "-i", path, "-m", s["choices"]["Wallpaper fit"]]
                    )
            except (OSError, ValueError):
                continue
        commands["background"] = bg
    elif (
        not p["enabled"]["no_motion"] and atlas.movie(key) and shutil.which("mpvpaper")
    ):
        commands["background"] = [
            "mpvpaper",
            "-o",
            "no-audio loop-file=inf no-config panscan=1.0",
            "*",
            str(atlas.external_path(key)),
        ]
    bar = d.panel_config(s)
    if not s["flags"]["Show panel"] or not any(
        bar["modules-" + pos] for pos in ("left", "center", "right")
    ):
        commands.pop("panel")
    elif p["enabled"]["harbor"] and bridge.ready():
        commands["panel"] = ["qs", "-p", HERE / "shell/shell.qml"]
    return commands


def wall_only(before, after):
    if (
        not before
        or after["plus"]["enabled"]["accent"]
        or before.get("theme") != after.get("theme")
    ):
        return False
    name = after["theme"]
    p = before["themes"][name]
    updated = {**p, "wall": after["themes"][name]["wall"]}
    return (
        p != updated
        and {**before, "themes": {**before["themes"], name: updated}} == after
    )


def supervisor():
    r = runtime()
    if not r:
        raise ValueError("Start from Hyprland")
    r.mkdir(mode=0o700, exist_ok=True)
    guard = (r / "manager").open("a")
    try:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return
    children = {}
    socket = (
        r.parent / "hypr" / os.environ["HYPRLAND_INSTANCE_SIGNATURE"] / ".socket.sock"
    )
    log = (r / "services.log").open("a", buffering=1)

    def spawn(name, args):
        try:
            children[name] = sp.Popen(args, stdout=log, stderr=log)
        except OSError as e:
            print(e, file=log)

    def stop(name):
        child = children.pop(name, None)
        if child and child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=2)
            except sp.TimeoutExpired:
                child.kill()
                child.wait()

    current = None
    previous_settings = None
    import activity

    import horizon

    automations = horizon.Automation()
    recents = activity.Tracker(sys.modules[__name__])
    scheduler = harbor.Scheduler()
    try:
        sp.run(
            [
                "dbus-update-activation-environment",
                "--systemd",
                "WAYLAND_DISPLAY",
                "XDG_CURRENT_DESKTOP",
                "HYPRLAND_INSTANCE_SIGNATURE",
            ],
            stderr=log,
        )
        sp.run(["systemctl", "--user", "start", "hyprpolkitagent.service"], stderr=log)
        spawn("wifi", ["nm-applet", "--indicator"])
        while socket.exists():
            if current != LIVE.resolve():
                first = current is None
                current = LIVE.resolve()
                s = state()
                automations.wall = None
                just_wall = wall_only(previous_settings, s)
                previous_settings = s
                import prism

                try:
                    prism.sync(
                        sys.modules[__name__], harbor.effective(s, LIVE / "wall.png")
                    )
                except OSError as err:
                    print("Prism:", err, file=log)
                desired = services(s)
                if "panel" not in desired:
                    stop("panel")
                for name, cmd in desired.items():
                    if just_wall and name != "background" and name in children:
                        continue
                    stop(name)
                    spawn(name, cmd)
                    if name == "panel" and cmd[0] == "qs" and name not in children:
                        spawn(
                            "panel",
                            ["waybar", "-c", LIVE / "bar.json", "-s", LIVE / "bar.css"],
                        )
                if first:
                    if (
                        s["plus"]["enabled"]["canvas"]
                        and s["plus"]["enabled"]["dashboard"]
                    ):
                        open_app([BIN, "canvas"])
                    if (ROOT / "widgets.json").is_file() and (
                        ROOT / "widgets.json"
                    ).stat().st_size > 2:
                        open_app([BIN, "restore-widgets"])
                    widget = s["choices"]["Startup widget"]
                    if widget != "None":
                        open_app([BIN, "clock" if widget == "Clock" else "wave"])
                    if s["flags"]["System info at login"]:
                        open_app([BIN, "info"])
                    for c in s["combos"]:
                        if c["login"]:
                            open_app([BIN, "launch", c["id"]])
            for name, p in list(children.items()):
                if p.poll() is not None:
                    print(name, "exited", p.returncode, file=log)
                    del children[name]
                    if name == "panel" and p.args[0] == "qs":
                        spawn(
                            "panel",
                            ["waybar", "-c", LIVE / "bar.json", "-s", LIVE / "bar.css"],
                        )
                    if name == "idle":
                        sp.run(
                            [
                                "notify-send",
                                "-u",
                                "critical",
                                "TIDE",
                                "Idle locking stopped. Check services.log.",
                            ]
                        )
            try:
                automations.tick(sys.modules[__name__], previous_settings, spawn, stop)
                scheduler.tick(sys.modules[__name__], previous_settings)
            except Exception as exc:
                print("Scene scheduler:", exc, file=log)
            recents.poll(previous_settings)
            time.sleep(1)
    finally:
        recents.stop()
        for name in list(children):
            stop(name)
        for name in ("keys.lua", "session.json"):
            (r / name).unlink(missing_ok=True)


def main(argv):
    action, *args = argv or ["settings"]
    if os.getenv("WAYLAND_DISPLAY"):
        os.environ.setdefault("QT_QPA_PLATFORM", "wayland")
    if action == "update":
        import updates

        updates.run(sys.modules[__name__], args)
    elif action == "install":
        install("--activate" in args, "--shell" in args)
    elif action in (
        "horizon",
        "palette5",
        "live5",
        "moveleft",
        "moveright",
        "screenleft",
        "screenright",
        "scratch5",
        "recall5",
        "zones",
        "alerts5",
    ):
        import horizon

        horizon.special(
            sys.modules[__name__],
            args[0]
            if action == "horizon" and args and args[0] in ("Notes", "Utilities")
            else action,
        )
    elif action == "listen5":
        import listening

        listening.run(sys.modules[__name__], action)
    elif action == "preview-guard":
        while True:
            prefs = state()["plus"]
            if prefs["enabled"]["private"] or not prefs["horizon"]["live"]:
                break
            import desk

            clients = desk.clients(sys.modules[__name__])
            print(
                json.dumps(
                    [
                        dict(
                            id=c["address"],
                            app=c.get("class", ""),
                            title=c.get("title", ""),
                        )
                        for c in clients
                    ]
                ),
                flush=True,
            )
            time.sleep(0.5)
    elif action == "move-preview":
        import desk

        prefs = state()["plus"]
        if not prefs["horizon"]["live"] or prefs["enabled"]["private"]:
            raise ValueError("Previews disabled")
        desk.move(sys.modules[__name__], args[0], int(args[1]))
    elif action == "louder" or action == "softer":
        sp.run(
            [
                "wpctl",
                "set-volume",
                "-l",
                "1",
                "@DEFAULT_AUDIO_SINK@",
                "5%+" if action == "louder" else "5%-",
            ],
            check=True,
        )
    elif action == "feed":
        bridge.feed(sys.modules[__name__])
    elif action == "harbor":
        bridge.action(sys.modules[__name__], args)
    elif action in ("music", "widgets", "restore-widgets"):
        import listening

        listening.run(sys.modules[__name__], action)
    elif action == "personal":
        recover()
    elif action == "restore":
        restore()
    elif action == "start":
        supervisor()
    elif action == "undo":
        if not (ROOT / "previous").exists():
            raise ValueError("No previous settings")
        apply(state(ROOT / "previous"))
    elif action == "next" or action == "theme":
        s = state()
        names = list(d.THEMES)
        s["theme"] = (
            args[0]
            if action == "theme"
            else names[(names.index(s["theme"]) + 1) % len(names)]
        )
        apply(s)
    elif action == "launch":
        launch(args[0])
    elif action == "run":
        launch(args[0], int(args[1]))
    elif action == "apps":
        open_app(
            ["rofi", "-show", "drun", "-show-icons", "-theme", LIVE / "theme.rasi"]
        )
    elif action == "lock":
        if sp.run(
            ["pgrep", "-x", "-u", str(os.getuid()), "hyprlock"], stdout=sp.DEVNULL
        ).returncode:
            sp.run(["hyprlock", "-c", LIVE / "lock.conf"], check=True)
    elif action in ("pin", "clipboard", "view", "snip"):
        import pinboard

        pinboard.run(action, args, sys.modules[__name__])
    elif action == "mode":
        s = state()
        s["flags"]["Float new apps"] = not s["flags"]["Float new apps"]
        apply(s)
        if shutil.which("notify-send"):
            sp.run(
                [
                    "notify-send",
                    "TIDE",
                    "New windows will "
                    + ("float" if s["flags"]["Float new apps"] else "tile"),
                ]
            )
    elif action == "sync":
        import collections_sync

        raise SystemExit(collections_sync.run(args))
    elif action == "gallery":
        import gallery

        gallery.run(sys.modules[__name__])
    elif action == "monitor":
        import monitor

        monitor.run(state(), args[0] if args else "cpu")
    elif action == "control":
        import panel

        panel.run(sys.modules[__name__])
    elif action in ("tasks", "recent"):
        import activity

        activity.run(sys.modules[__name__], action)
    elif action in ("cinema", "gaming", "locksmith"):
        import studio

        studio.run(action, sys.modules[__name__])
    elif action == "windows":
        open_app(["rofi", "-show", "window", "-theme", LIVE / "theme.rasi"])
    elif action == "terminal":
        open_app(["kitty", "--class", "tide-float"])
    elif action == "sound":
        open_app(["pavucontrol"])
    elif action == "reload":
        reload()
    elif action == "choose":
        theme = menu("Theme", list(d.THEMES))
        if theme in d.THEMES:
            main(["theme", theme])
    elif action == "quiet":
        sp.run(["makoctl", "mode", "-t", "quiet"], check=True)
    elif action in harbor.TOOLS:
        s = state()
        if not s["plus"]["enabled"][action]:
            raise ValueError("Enable this tool under Studio → Extensions first.")
        core = sys.modules[__name__]
        if action in ("shot", "full", "capture-tools"):
            import capture

            capture.run(core, s, action)
        elif action == "canvas":
            import canvas

            canvas.run(core, s)
        elif action == "scenes":
            names = harbor.saved(core)
            if not names:
                return main(["extensions"])
            selected = menu("Scene", names)
            if selected in names:
                harbor.activate(core, selected)
        else:
            import desk

            desk.run(core, s, action)
    elif action == "capture":
        region = sp.run(["slurp"], capture_output=True, text=True)
        if region.returncode == 0 and region.stdout.strip():
            data = sp.check_output(["grim", "-g", region.stdout.strip(), "-"])
            sp.run(["wl-copy", "--type", "image/png"], input=data, check=True)
    elif action == "power":
        power()
    elif action in ("info", "wave"):
        cmd = (
            [
                "--hold",
                "fastfetch",
                "--logo",
                "small",
                "--structure",
                "OS:Kernel:WM:Uptime:Memory:Colors",
            ]
            if action == "info"
            else ["cava", "-p", LIVE / "cava.conf"]
        )
        open_app(["kitty", "--class", "tide-" + action, *cmd])
    elif action in ("settings", "help", "wall", "clock", "new", "panel", "extensions"):
        import studio

        studio.run(action, sys.modules[__name__])
    elif action == "doctor":
        check(ENTRY)
        print("Hyprland parser OK. Theme:", state()["theme"])
        missing = [
            p
            for p in [
                "hyprctl",
                "swaybg",
                "waybar",
                "kitty",
                "rofi",
                "mako",
                "hypridle",
                "hyprlock",
                "wpctl",
                "grim",
                "slurp",
                "wl-copy",
            ]
            if not shutil.which(p)
        ]
        if missing:
            raise ValueError("Missing: " + ", ".join(missing))
        optional = {
            "ocr": "tesseract",
            "record": "wf-recorder",
            "devices": "pactl",
            "history": "makoctl",
        }
        for tool, program in optional.items():
            if state()["plus"]["enabled"][tool] and not shutil.which(program):
                print("Optional feature unavailable:", tool, "needs", program)
        if runtime():
            errors = config_errors()
            if errors:
                raise RuntimeError("Live configuration errors: " + str(errors))
            binds = json.loads(control("-j", "binds"))
            missing = missing_shortcuts(state()["combos"], binds)
            if missing:
                raise RuntimeError("Missing loaded shortcuts: " + str(missing))
            print("Loaded shortcuts:", len(binds))
            for cmd in services(state()).values():
                name = cmd[0]
                if sp.run(
                    ["pgrep", "-u", str(os.getuid()), "-x", name], stdout=sp.DEVNULL
                ).returncode:
                    raise RuntimeError(name + " is not running")
            print("Configured desktop service processes present.")
            print("Session log:", runtime() / "services.log")
        else:
            print("No active Hyprland session. Live checks unavailable.")
    else:
        raise ValueError(
            "Use settings, next, theme NAME, undo, restore, doctor, gallery, wall, help, clock, info, wave or apps."
        )


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main(sys.argv[1:])
    except Exception as e:
        print(str(e), file=sys.stderr)
        if runtime() and shutil.which("notify-send"):
            sp.run(["notify-send", "--", "TIDE", str(e)[:250]])
        sys.exit(1)
