"""Optional desktop capabilities. Never load code or commands from shared packs."""

from copy import deepcopy
from datetime import datetime
import json
import re
import time

# key, display name, dispatch command. User app groups always have priority.
TOOLS = {
    "recent": ("SUPER+ALT+H", "Recent activity", "recent"),
    "cinema": ("SUPER+ALT+C", "Movie settings", "cinema"),
    "gaming": ("SUPER+ALT+G", "Gaming settings", "gaming"),
    "locksmith": ("SUPER+ALT+K", "Lock screen settings", "locksmith"),
    "music": ("SUPER+ALT+M", "Listening Room", "music"),
    "widgets": ("SUPER+ALT+U", "Desktop widgets", "widgets"),
    "shot": ("SUPER+ALT+S", "Save a region to Pictures", "shot"),
    "full": ("SUPER+CTRL+S", "Save all displays", "full"),
    "capture-tools": ("SUPER+F10", "Capture studio", "capture-tools"),
    "overview": ("SUPER+F11", "Workspace overview", "overview"),
    "search": ("SUPER+CTRL+SPACE", "Spotlight search", "search"),
    "scenes": ("SUPER+ALT+P", "Scene switcher", "scenes"),
    "canvas": ("SUPER+F12", "Widget canvas", "canvas"),
    "snap": ("SUPER+ALT+L", "Window layouts", "snap"),
    "devices": ("SUPER+ALT+Q", "Device center", "devices"),
    "history": ("SUPER+ALT+N", "Notification history", "history"),
}
import bridge, horizon

OPTIONS = {
    **bridge.OPTIONS,
    "arrows": "Super + Left / Right switches workspaces",
    "taskview": "Show visual Task View with Super + Tab",
    "mask": "Conceal password length",
    "fade": "Hide prompt until typing",
    "twelve": "12-hour lock clock",
    "preview": "Visible workspace snapshots in overview",
    "accent": "Match accent to wallpaper",
    "per_output": "Separate wallpapers by display",
    "panel_tools": "Extra controls in Quick settings",
    "dashboard": "Open canvas at login",
    "ocr": "Local text recognition",
    "record": "Screen recorder",
    "actions": "Launch linked app groups on manual scene changes",
    "automation": "Automatic scene changes",
    "library": "Community pack shelf",
    "lock_date": "Lock screen date",
    "hide_clock": "Hide lock screen time",
    "solid": "Solid lock background",
    "no_motion": "Use stills for animated wallpapers",
    "no_shadow": "Disable window shadows",
    "private": "Hide titles and pause activity history",
    "files": "Search files in home folders",
}
MODES = ("Personal", "Balanced", "Battery saver", "Performance")
TRIGGERS = (
    "AC power",
    "Battery",
    "External display",
    "Single display",
    "Morning",
    "Evening",
)
WIDGETS = (
    "Clock",
    "Date",
    "UTC",
    "Calendar",
    "Uptime",
    "Timer",
    "Stopwatch",
    "Notes",
    "CPU",
    "Memory",
    "Free RAM",
    "Swap",
    "Load",
    "Clock speed",
    "Temperature",
    "CPU cores",
    "Disk space",
    "Disk read",
    "Disk write",
    "Download",
    "Upload",
    "Interface",
    "Traffic",
    "Battery",
    "Processes",
    "Media",
    "Volume",
    "Workspace",
    "Windows",
    "Theme",
    "Shortcuts",
    "Favorites",
)


MODULES = [
    "custom/tide",
    "hyprland/workspaces",
    "wlr/taskbar",
    "clock",
    "mpris",
    "cpu",
    "memory",
    "tray",
    "network",
    "bluetooth",
    "pulseaudio",
    "backlight",
    "battery",
    "custom/controls",
    "custom/power",
]


HARBOR_MODULES = [*MODULES, "harbor"]


def defaults():
    return dict(
        enabled={k: k == "shot" for k in (*TOOLS, *OPTIONS)},
        keys={k: v[0] for k, v in TOOLS.items()},
        mode="Personal",
        strips=[MODULES[:2], MODULES[2:7], MODULES[7:]],
        harbor_strips=[
            MODULES[:2],
            MODULES[2:7],
            MODULES[7:13] + ["harbor"] + MODULES[13:],
        ],
        horizon=horizon.defaults(),
        harbor_output="",
        lock_wall="Follow desktop",
        lock_style="Classic",
        play_mode="Desktop",
        cinema=dict(quiet=True, panel=True, motion=True, simple=False, square=False),
        gaming=dict(quiet=True, panel=False, motion=True, simple=True, square=True),
        blur=3,
        time_size=54,
        outputs={},
        rules={},
        morning=7,
        evening=19,
        widgets=["Clock", "CPU", "Memory", "Notes"],
        disabled=[],
        labels={},
        rotation=0,
        folder="Originals",
    )


def migrate(s):
    p = s.setdefault("plus", {})
    for k, val in defaults().items():
        p.setdefault(k, val)
        if k in ("enabled", "keys"):
            for item, v in val.items():
                p[k].setdefault(item, v)
    return s


def name_ok(name):
    return (
        isinstance(name, str)
        and bool(re.fullmatch(r"[\w][\w .-]{0,47}", name))
        and name.strip() == name
    )


def validate(s):
    import design as d

    p = s["plus"]
    import afterhours

    afterhours.validate(p)
    horizon.validate(p["horizon"])
    if set(p) != set(defaults()) or p["mode"] not in MODES:
        raise ValueError("Unknown desktop settings")
    for key, modules in (("strips", MODULES), ("harbor_strips", HARBOR_MODULES)):
        groups = p[key]
        if (
            not isinstance(groups, list)
            or len(groups) != 3
            or not all(type(x) == list for x in groups)
            or not all(isinstance(m, str) for group in groups for m in group)
            or sorted(sum(groups, [])) != sorted(modules)
        ):
            raise ValueError("Invalid panel order")
    if not isinstance(p["harbor_output"], str) or not re.fullmatch(
        r"[a-zA-Z0-9_.:-]{0,80}", p["harbor_output"]
    ):
        raise ValueError("Invalid Harbor output")
    for k, lo, hi in [
        ("blur", 0, 8),
        ("time_size", 20, 100),
        ("morning", 0, 23),
        ("evening", 0, 23),
        ("rotation", 0, 1440),
    ]:
        if type(p[k]) != int or not lo <= p[k] <= hi:
            raise ValueError("Invalid " + k)
    if p["morning"] == p["evening"]:
        raise ValueError("Choose distinct morning and evening hours")
    if set(p["enabled"]) != set(TOOLS) | set(OPTIONS) or any(
        type(v) != bool for v in p["enabled"].values()
    ):
        raise ValueError("Unknown option")
    if not isinstance(p["folder"], str) or len(p["folder"]) > 150:
        raise ValueError("Invalid rotation folder")
    if (
        not isinstance(p["widgets"], list)
        or len(set(p["widgets"])) != len(p["widgets"])
        or set(p["widgets"]) - set(WIDGETS)
    ):
        raise ValueError("Unknown widget")
    if any(
        not isinstance(p[field], dict)
        for field in ("labels", "outputs", "rules", "keys", "enabled")
    ):
        raise ValueError("Expected object")
    if set(p["rules"]) - set(TRIGGERS) or not all(map(name_ok, p["rules"].values())):
        raise ValueError("Invalid scene rule")
    if not isinstance(p["disabled"], list) or set(p["disabled"]) - (
        (set(d.EXTRAS) | set(d.KEYS)) - {"SUPER+I", "SUPER+L"}
    ):
        raise ValueError("Invalid disabled key")
    if set(p["keys"]) != set(TOOLS):
        raise ValueError("Invalid shortcut")
    taken = d.RESERVED | set(d.EXTRAS)
    for tool, key in p["keys"].items():
        if key != d.key(key) or (p["enabled"][tool] and key in taken):
            raise ValueError("Reserved or duplicate key " + key)
        if p["enabled"][tool]:
            taken.add(key)
    for output, key in p["outputs"].items():
        if not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,80}", output) or not (
            key in d.WALLS
            or key in d.atlas.EXTERNAL
            or re.fullmatch("[a-f0-9]{64}", key)
        ):
            raise ValueError("Invalid output or wallpaper")
    for number, label in p["labels"].items():
        if number not in map(str, range(1, 11)) or not name_ok(label):
            raise ValueError("Invalid workspace name")


def bindings(s):
    p = s["plus"]
    used = {c["key"] for c in s["combos"]}
    return {
        p["keys"][k]: (title, cmd)
        for k, (_, title, cmd) in TOOLS.items()
        if p["enabled"][k] and p["keys"][k] not in used
    }


def accent(path):
    from PySide6.QtGui import QImageReader, QColor
    from PySide6.QtCore import QSize
    from collections import Counter

    reader = QImageReader(str(path))
    reader.setScaledSize(QSize(48, 32))
    im = reader.read()
    if im.isNull():
        raise ValueError("Cannot sample wallpaper")
    hues = Counter()
    for x in range(im.width()):
        for y in range(im.height()):
            h, s, v, _ = im.pixelColor(x, y).getHsv()
            if h >= 0 and s > 35 and v > 40:
                hues[h // 15] += s * v
    if not hues:
        return "e4edf2"
    return QColor.fromHsv(hues.most_common(1)[0][0] * 15 + 7, 106, 250).name()[1:]


def effective(s, source=None):
    # Derived settings must never replace the user's underlying preferences.
    out = deepcopy(s)
    p = out["plus"]
    if p["play_mode"] != "Desktop":
        opts = p[p["play_mode"].lower()]
        if opts["panel"]:
            out["flags"]["Show panel"] = False
        if opts["motion"]:
            p["enabled"]["no_motion"] = True
        if opts["simple"]:
            p["mode"] = "Performance"
        if opts["square"]:
            out["sliders"].update(
                {
                    "Inside gap": 0,
                    "Outside gap": 0,
                    "Corner radius": 0,
                    "Border width": 0,
                }
            )
    if p["mode"] != "Personal":
        out["flags"]["Blur"] = False
    if p["mode"] in ("Performance", "Battery saver"):
        out["flags"]["Animations"] = False
        p["enabled"]["no_shadow"] = True
        p["enabled"]["no_motion"] = True
    if p["enabled"]["accent"] and source:
        out["themes"][out["theme"]]["accent"] = accent(source)
    import prism

    out["themes"][out["theme"]] = prism.palette(
        out["themes"][out["theme"]], p["horizon"]["scheme"]
    )
    return out


# Scenes intentionally exclude shortcuts, external commands, automation, keyboard
# layout, persona feature switches and lock/idle policy.
def scene(s, group=""):
    return dict(
        format=1,
        theme=s["theme"],
        palette=s["themes"][s["theme"]].copy(),
        choices={k: v for k, v in s["choices"].items() if k != "Startup widget"},
        flags=s["flags"].copy(),
        sliders={k: v for k, v in s["sliders"].items() if k != "Lock after (min)"},
        widgets=s["plus"]["widgets"][:],
        mode=s["plus"]["mode"],
        group=group,
        outputs=s["plus"]["outputs"].copy(),
        labels=s["plus"]["labels"].copy(),
    )


def compose(s, pack, shared=False):
    import design as d

    out = deepcopy(s)
    example = scene(d.defaults())
    if (
        set(pack) != set(example)
        or pack["format"] != 1
        or pack["theme"] not in d.THEMES
    ):
        raise ValueError("Invalid scene format")
    for k in ("palette", "choices", "flags", "sliders"):
        if not isinstance(pack[k], dict) or set(pack[k]) != set(example[k]):
            raise ValueError("Invalid " + k)
    if shared and (
        pack["group"] or pack["outputs"] or pack["palette"]["wall"] not in d.WALLS
    ):
        raise ValueError(
            "Shared packs require bundled art and cannot launch apps or assign displays"
        )
    if not isinstance(pack["group"], str):
        raise ValueError("Invalid group")
    if pack["group"] and not re.fullmatch("[a-f0-9]{12}", pack["group"]):
        raise ValueError("Invalid app group")
    out["theme"] = pack["theme"]
    out["themes"][out["theme"]] = pack["palette"].copy()
    for k in ("choices", "flags", "sliders"):
        out[k].update(pack[k])
    for k in ("widgets", "mode", "outputs", "labels"):
        out["plus"][k] = deepcopy(pack[k])
    d.validate(out)
    return out


def saved(core):
    return sorted(
        p.stem
        for p in (core.ROOT / "scenes").glob("*.json")
        if name_ok(p.stem) and not p.is_symlink()
    )


def read(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
        raise ValueError("Expected a local JSON scene under 64 KiB")
    return json.loads(path.read_text())


def scene_path(core, name):
    if not name_ok(name):
        raise ValueError("Use 1–48 letters, numbers, spaces, dots or dashes")
    return core.ROOT / "scenes" / (name + ".json")


def activate(core, name, manual=True):
    version = core.LIVE.resolve()
    s = core.state()
    pack = read(scene_path(core, name))
    out = compose(s, pack)
    if out != s:
        core.apply(out, version)
    if manual and pack["group"] and s["plus"]["enabled"]["actions"]:
        core.launch(pack["group"])


def conditions(core, p):
    from psutil import sensors_battery

    now = datetime.now().hour
    day = (now - p["morning"]) % 24 < (p["evening"] - p["morning"]) % 24
    result = {"Morning" if day else "Evening"}
    battery = sensors_battery() if {"Battery", "AC power"} & p["rules"].keys() else None
    if battery:
        result.add("AC power" if battery.power_plugged else "Battery")
    if {"External display", "Single display"} & p["rules"].keys():
        monitors = json.loads(core.control("-j", "monitors"))
        if monitors:
            result.add("External display" if len(monitors) > 1 else "Single display")
    return result


class Scheduler:
    def __init__(self):
        self.active = set()
        self.check_at = 0
        self.rotate_at = 0
        self.policy = None

    def tick(self, core, s, now=None):
        now = time.monotonic() if now is None else now
        p = s["plus"]
        policy = (
            p["enabled"]["automation"],
            p["rules"],
            p["morning"],
            p["evening"],
            p["rotation"],
            p["folder"],
        )
        if self.policy != policy:
            self.policy = deepcopy(policy)
            self.active = set()
            self.check_at = now
            self.rotate_at = now + p["rotation"] * 60
        if policy[0] and p["rules"] and now >= self.check_at:
            self.check_at = now + 30
            current = conditions(core, p)
            entered = current - self.active
            self.active = current
            for event in TRIGGERS:
                if event in entered and event in p["rules"]:
                    activate(core, p["rules"][event], manual=False)
                    return
        if p["rotation"] and now >= self.rotate_at:
            import gallery, atlas

            self.rotate_at = now + p["rotation"] * 60
            version = core.LIVE.resolve()
            new = core.state()
            if new != s:
                return
            choices = [
                k for k in gallery.inventory(core) if atlas.group(k) == p["folder"]
            ]
            if len(choices) < 2:
                return
            profile = new["themes"][new["theme"]]
            idx = choices.index(profile["wall"]) if profile["wall"] in choices else -1
            profile["wall"] = choices[(idx + 1) % len(choices)]
            core.apply(new, version, refresh=p["enabled"]["accent"])
