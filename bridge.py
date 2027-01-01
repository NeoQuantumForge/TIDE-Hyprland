"""Small, session-local interface between Harbor and the desktop controller."""

import json
import os
import re
import shutil
import subprocess as sp
import time
import tomllib
from pathlib import Path


ROOT = Path(__file__).resolve().parent
OPTIONS = {
    "harbor": "Use Harbor instead of Waybar",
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


def snapshot(core, s, root):
    import psutil

    p = s["plus"]
    e = p["enabled"]
    flags = s["flags"]
    private = e["private"]
    active = json.loads(run("hyprctl", "-j", "activeworkspace") or "{}").get("id", 1)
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
                    app=w.get("class", "")[:40],
                    title="" if private else w.get("title", "")[:80],
                )
            )
    spaces = {w["ws"] for w in apps}
    spaces.add(active)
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
    return dict(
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


def feed(core):
    root = core.runtime()
    if not root:
        return
    previous = None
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
