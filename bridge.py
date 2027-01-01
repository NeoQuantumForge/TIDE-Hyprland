"""Small, session-local interface between Harbor and the desktop controller."""

import json
import os
import socket
import select
import re
import shutil
import subprocess as sp
import time
import tomllib
from pathlib import Path


ROOT = Path(__file__).resolve().parent
OPTIONS = {
    "harbor": "Use Harbor instead of Waybar",
    "multi_bar": "Show Harbor on every display",
    "local_apps": "Limit apps and workspace cards to each display",
    "bar_tray": "Enable Harbor system tray",
    "repeat_tray": "Repeat the tray on all panels",
    "bar_order": "Use my Harbor order from Control center",
    "glow": "Animated light on the player (GPU)",
    "no_stats": "Hide Harbor resource meters",
    "no_player": "Hide Harbor media and transport",
    "no_apps": "Hide Harbor workspace cards",
}
ASSETS = (
    "bridge.py",
    "themes/harbor.toml",
    "scripts/build-shell.sh",
    "services/pulse.rs",
    "shaders/aurora.frag",
    "styles/waybar.css",
    *(
        f"compositor/{k}.lua"
        for k in ("navigation", "bindings", "animations", "layouts", "rules")
    ),
    *(
        f"shell/{k}"
        for k in (
            "shell.qml",
            "Harbor.js",
            "Deck.qml",
            "bar/Strip.qml",
            "bar/Tray.qml",
            "widgets/Chip.qml",
            "widgets/Meters.qml",
            "overview/Spaces.qml",
            "music/Transport.qml",
            "notifications/Alerts.qml",
            "settings/Switches.qml",
        )
    ),
)


def ready():
    return bool(
        shutil.which("qs")
        and os.access(ROOT / "services/tide-pulse", os.X_OK)
        and (ROOT / "shaders/aurora.frag.qsb").is_file()
    )


def theme(palette):
    with (ROOT / "themes/harbor.toml").open("rb") as f:
        data = tomllib.load(f)
    data["accent"] = data.get("accent") or "#" + palette["accent"]
    for key in ("accent", "surface"):
        if not re.fullmatch("#[0-9a-fA-F]{6}", data[key]):
            raise ValueError("Invalid Harbor color")
    for key, limit in (("radius", 32), ("transition_ms", 600)):
        if type(data[key]) != int or not 0 <= data[key] <= limit:
            raise ValueError("Invalid Harbor theme")
    return data


def run(*args):
    try:
        return sp.check_output(args, timeout=1, text=True, stderr=sp.DEVNULL).strip()
    except (OSError, sp.SubprocessError, UnicodeError):
        return ""


def media(root):
    f = root / "playing.json"
    try:
        if 0 <= time.time() - f.stat().st_mtime < 3:
            return json.loads(f.read_text())
    except (OSError, ValueError):
        pass
    parts = run(
        "playerctl",
        "metadata",
        "--format",
        "\x1f".join(
            "{{" + k + "}}"
            for k in (
                "title",
                "artist",
                "status",
                "position",
                "mpris:length",
                "playerName",
            )
        ),
    ).split("\x1f")
    if len(parts) != 6:
        return {}
    title, artist, status, pos, length, name = parts
    return dict(
        title=title[:96],
        artist=artist[:80],
        playing=status == "Playing",
        position=int(pos[:16]) // 1000 if pos.isdecimal() else 0,
        length=int(length[:16]) // 1000 if length.isdecimal() else 0,
        player=name[:50],
    )


def publish(core, deck):
    root = core.runtime()
    if not root:
        return
    file = root / "playing.json"
    try:
        p = core.state()["plus"]["enabled"]
        if (
            not p["harbor"]
            or p["private"]
            or p["no_player"]
            or not deck.local
            or not deck.track
        ):
            file.unlink(missing_ok=True)
            return
        title, artist, _ = deck.info()
        core.atomic(
            file,
            json.dumps(
                dict(
                    title=title[:96],
                    artist=artist[:80],
                    playing=deck.playing,
                    position=deck.position,
                    length=deck.length,
                    player="Listening Room",
                    local=True,
                )
            ),
        )
    except (OSError, ValueError):
        return


def panel_order(s):
    import design

    p = s["plus"]
    opts = p["enabled"]
    if opts["bar_order"]:
        strips = p["harbor_strips"]
    else:
        strips = [
            ["custom/tide", "hyprland/workspaces"],
            ["clock", "wlr/taskbar", "mpris"],
            ["tray", "network", "pulseaudio", "battery", "harbor", "custom/controls"],
        ]
    config = design.panel_config(s)
    visible = {"harbor"}
    for side in ("left", "center", "right"):
        visible.update(config["modules-" + side])
    if not opts["bar_tray"]:
        visible.discard("tray")
    if opts["no_stats"]:
        visible.difference_update(("cpu", "memory"))
    if opts["no_player"] or opts["private"]:
        visible.discard("mpris")
    return [[m for m in zone if m in visible] for zone in strips]


def snapshot(core, s, root):
    import psutil

    p = s["plus"]
    e = p["enabled"]
    flags = s["flags"]
    private = e["private"]
    monitors = json.loads(run("hyprctl", "-j", "monitors") or "[]")
    outputs = {
        m["name"]: dict(id=m["id"], active=m["activeWorkspace"]["id"])
        for m in monitors
        if m.get("name") and "id" in m and m.get("activeWorkspace", {}).get("id")
    }
    active = next(
        (
            outputs[m["name"]]["active"]
            for m in monitors
            if m.get("focused") and m.get("name") in outputs
        ),
        None,
    )
    if active is None:
        active = json.loads(run("hyprctl", "-j", "activeworkspace") or "{}").get(
            "id", 1
        )
    apps = []
    if not e["no_apps"] or flags["Running apps"] or flags["Workspaces"]:
        for w in json.loads(run("hyprctl", "-j", "clients") or "[]"):
            addr = w.get("address", "")
            n = w.get("workspace", {}).get("id", 0)
            if (
                not re.fullmatch("0x[0-9a-fA-F]{1,16}", addr)
                or not 1 <= n <= 10
                or w.get("hidden")
                or not w.get("mapped", True)
                or w.get("title", "").startswith("TIDE-widget-")
            ):
                continue
            apps.append(
                dict(
                    id=addr,
                    ws=n,
                    monitor=w.get("monitor"),
                    fullscreen=bool(w.get("fullscreen", 0)),
                    app=w.get("class", "")[:40],
                    title="" if private else w.get("title", "")[:80],
                )
            )
    spaces = {w["ws"] for w in apps}
    spaces.add(active)
    spaces.update(o["active"] for o in outputs.values())
    if flags["Keep 1–5"]:
        spaces.update(range(1, 6))
    spaces = sorted(
        x
        for x in spaces
        if 1 <= x <= 10 and (x <= 5 or flags["Extra desktops"] or x == active)
    )
    try:
        batt = psutil.sensors_battery() if flags["Battery"] else None
    except (OSError, psutil.Error):
        batt = None
    vol = run("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@") if flags["Sound"] else ""
    volume = re.search(r"Volume: (\d+\.?\d*)", vol)
    try:
        net = (
            any(x.isup and k != "lo" for k, x in psutil.net_if_stats().items())
            if flags["Network"]
            else False
        )
    except (OSError, psutil.Error):
        net = False
    order = panel_order(s)
    brightness = ""
    if any("backlight" in zone for zone in order):
        fields = run("brightnessctl", "-m").split(",")
        if len(fields) >= 4 and re.fullmatch(r"\d{1,3}%", fields[3]):
            brightness = fields[3]
    return dict(
        live=bool(p["horizon"]["live"] and not private),
        panels=panel_styles(s, order),
        outputs=outputs,
        preferred=p["harbor_output"],
        order=order,
        brightness=brightness,
        art=(core.LIVE / "wall.png").resolve().as_uri(),
        flags=flags,
        opts=e,
        theme=s["theme"],
        labels=p["labels"],
        active=active,
        windows=apps,
        spaces=spaces,
        mode=p["play_mode"],
        motion=flags["Animations"],
        clock=time.strftime("%H:%M" if s["choices"]["Clock"] == "24h" else "%I:%M %p"),
        date=time.strftime("%a, %d %b"),
        music={} if private or e["no_player"] else media(root),
        net=net,
        battery=round(batt.percent) if batt else -1,
        sound=("Muted" if "MUTED" in vol else str(round(float(volume[1]) * 100)) + "%")
        if volume
        else "",
        quiet="quiet" in run("makoctl", "mode").split()
        or (p["play_mode"] != "Desktop" and p[p["play_mode"].lower()]["quiet"]),
        bottom=s["choices"]["Panel"] == "Bottom",
        skin=theme(s["themes"][s["theme"]]),
    )


def panel_styles(s, order):
    h = s["plus"]["horizon"]
    prefs = {}
    for name, settings in h["panels"].items():
        b = settings.copy()
        if b["order"]:
            from copy import deepcopy

            custom = deepcopy(s)
            custom["plus"]["enabled"]["bar_order"] = True
            custom["plus"]["harbor_strips"] = b["order"]
            b["order"] = panel_order(custom)
        else:
            b["order"] = order
        prefs[name] = b
    return prefs


class Events:
    """Coalesce compositor events. Preserve the timed refresh for media and clocks."""

    def __init__(self):
        self.sock = None

    def wait(self):
        if self.sock is None:
            try:
                conn = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                conn.settimeout(0.2)
                conn.connect(
                    str(
                        Path(os.environ["XDG_RUNTIME_DIR"])
                        / "hypr"
                        / os.environ["HYPRLAND_INSTANCE_SIGNATURE"]
                        / ".socket2.sock"
                    )
                )
                self.sock = conn
            except (KeyError, OSError):
                time.sleep(1)
                return
        try:
            if select.select([self.sock], [], [], 1)[0]:
                time.sleep(0.09)
                if not self.sock.recv(65536):
                    raise OSError("Disconnected")
        except OSError:
            self.sock.close()
            self.sock = None
            time.sleep(0.5)


def feed(core):
    root = core.runtime()
    if not root:
        return
    events = Events()
    previous = s = None
    while True:
        try:
            generation = core.LIVE.resolve()
            if generation != previous:
                s = core.harbor.effective(core.state(), core.LIVE / "wall.png")
                previous = generation
            if not s["plus"]["enabled"]["harbor"]:
                return
            print(json.dumps(snapshot(core, s, root)), flush=True)
        except BrokenPipeError:
            return
        except (ValueError, OSError, KeyError):
            print("{}", flush=True)
        if s and s["plus"]["horizon"]["events"]:
            events.wait()
        else:
            time.sleep(1)


def action(core, args):
    import desk

    kind, value = args
    if kind == "workspace" and value in map(str, range(1, 11)):
        desk.dispatch(core, "focus({workspace=" + value + "})")
    elif kind == "focus":
        desk.focus(core, value)
    elif kind == "transport" and value in ("play-pause", "previous", "next"):
        root = core.runtime()
        if not root:
            raise ValueError("No desktop session")
        if media(root).get("local"):
            core.atomic(root / "listening.request", value)
        else:
            sp.run(["playerctl", value], check=True)
    elif kind == "toggle" and value in (*OPTIONS, "private", "taskview", "arrows"):
        version = core.LIVE.resolve()
        s = core.state()
        e = s["plus"]["enabled"]
        e[value] = not e[value]
        core.apply(s, version)
    else:
        raise ValueError("Unknown Harbor action")
