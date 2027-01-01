"""Opt-in desktop configuration, geometry, recovery and session actions."""

import ast
import json
import math
import operator
import re
import subprocess as sp
import time

KEYS = {
    "Horizon": ("SUPER+ALT+I", "horizon"),
    "Palette": ("SUPER+CTRL+P", "palette5"),
    "Snap grid": ("SUPER+Z", "zones"),
    "Live windows": ("SUPER+CTRL+TAB", "live5"),
    "Listening mode": ("SUPER+CTRL+M", "listen5"),
    "Previous desktop": ("SUPER+SHIFT+LEFT", "moveleft"),
    "Next desktop": ("SUPER+SHIFT+RIGHT", "moveright"),
    "Focus left screen": ("SUPER+CTRL+LEFT", "screenleft"),
    "Focus right screen": ("SUPER+CTRL+RIGHT", "screenright"),
    "Scratchpad": ("SUPER+ALT+SPACE", "scratch5"),
    "Recall space": ("SUPER+CTRL+R", "recall5"),
}
STYLES = ["Islands", "Connected", "Glass", "Transparent"]
EDGES = ["Follow panel", "Top", "Bottom", "Left", "Right"]
PALETTES = [
    "Original",
    "Tonal",
    "Mono",
    "Complement",
    "Analogous",
    "Pastel",
    "OLED",
    "Contrast",
    "Cinema",
]
ACTIONS = [
    "Default",
    "Studio",
    "Mixer",
    "Quick settings",
    "Music",
    "Workspaces",
    "Notifications",
    "Palette",
    "Settings",
    "Clock",
    "Sound up",
    "Sound down",
]
TARGETS = [
    "GTK 3",
    "GTK 4",
    "Qt",
    "Kitty",
    "Alacritty",
    "Foot",
    "VS Code",
    "Neovim",
    "Firefox",
    "CAVA",
]


def panel():
    return dict(
        edge="Follow panel",
        style="Islands",
        height=50,
        margin=14,
        spacing=3,
        opacity=100,
        hide="Never",
        dock=False,
        actions=["Default"] * 5,
        hidden="",
        pinned="",
        order=[],
    )


def defaults():
    return dict(
        panels={},
        monitors=[],
        hotkeys={},
        scheme="Original",
        binds=[],
        gestures=False,
        live=False,
        events=False,
        workspace_art={},
        corner="Off",
        night=0,
    )


def output(name):
    return isinstance(name, str) and bool(re.fullmatch(r"[A-Za-z0-9_.:-]{1,80}", name))


def bounds(x, a, b):
    return type(x) is int and a <= x <= b


def monitor_rule(m):
    if not isinstance(m, dict) or set(m) != set(
        "name mode x y scale rotation mirror vrr workspace".split()
    ):
        raise ValueError("Invalid output settings")
    if (
        not output(m["name"])
        or not isinstance(m["mode"], str)
        or not re.fullmatch(
            r"preferred|\d{2,5}x\d{2,5}(?:@\d{1,4}(?:\.\d{1,6})?)?", str(m["mode"])
        )
    ):
        raise ValueError("Select a valid monitor and mode")
    if not (
        bounds(m["x"], -65535, 65535)
        and bounds(m["y"], -65535, 65535)
        and bounds(m["scale"], 50, 400)
        and bounds(m["rotation"], 0, 3)
        and bounds(m["vrr"], 0, 2)
        and bounds(m["workspace"], 0, 10)
    ):
        raise ValueError("Invalid display coordinates")
    if m["mirror"] != "" and (not output(m["mirror"]) or m["mirror"] == m["name"]):
        raise ValueError("Invalid mirror")
    extra = ',mirror="' + m["mirror"] + '"' if m["mirror"] else ""
    src = (
        'hl.monitor({output="%s",mode="%s",position="%dx%d",scale=%.2f,transform=%d,vrr=%d%s})\n'
        % (
            m["name"],
            m["mode"],
            m["x"],
            m["y"],
            m["scale"] / 100,
            m["rotation"],
            m["vrr"],
            extra,
        )
    )
    if m["workspace"]:
        src += 'hl.workspace_rule({workspace="%d",monitor="%s"})\n' % (
            m["workspace"],
            m["name"],
        )
    return src


def validate(h):
    import harbor, design

    if not isinstance(h, dict) or set(h) != set(defaults()):
        raise ValueError("Unknown Horizon settings")
    if h["scheme"] not in PALETTES:
        raise ValueError("Invalid style")
    if h["corner"] not in ("Off", "Top left", "Top right") or not bounds(
        h["night"], 0, 24
    ):
        raise ValueError("Invalid automation")
    if not isinstance(h["workspace_art"], dict) or any(
        n not in map(str, range(1, 11)) or a not in design.WALLS
        for n, a in h["workspace_art"].items()
    ):
        raise ValueError("Invalid artwork")
    for k in ("live", "gestures", "events"):
        if type(h[k]) is not bool:
            raise ValueError(k)
    for k in ("panels", "hotkeys"):
        if not isinstance(h[k], dict):
            raise ValueError(k)
    if not isinstance(h["binds"], list) or any(t not in TARGETS for t in h["binds"]):
        raise ValueError("Unknown theme target")
    for name, key in h["hotkeys"].items():
        if (
            name not in KEYS
            or not isinstance(key, str)
            or design.key(key) != key
            or key in design.RESERVED
            or key in design.EXTRAS
        ):
            raise ValueError("Reserved shortcut " + str(key))
    if len(set(h["hotkeys"].values())) != len(h["hotkeys"]):
        raise ValueError("Duplicate shortcuts")
    if type(h["monitors"]) != list:
        raise ValueError("Invalid display list")
    for m in h["monitors"]:
        monitor_rule(m)
    names = [m["name"] for m in h["monitors"]]
    if len(set(names)) != len(names) or any(
        m["mirror"]
        and m["mirror"] not in [a["name"] for a in h["monitors"] if not a["mirror"]]
        for m in h["monitors"]
    ):
        raise ValueError("Duplicate or disconnected display")
    for name, b in h["panels"].items():
        if (
            not (name == "*" or output(name))
            or type(b) != dict
            or set(b) != set(panel())
        ):
            raise ValueError("Invalid screen")
        if (
            b["edge"] not in EDGES
            or b["style"] not in STYLES
            or b["hide"] not in ["Never", "Always", "Fullscreen"]
            or type(b["dock"]) != bool
        ):
            raise ValueError("Panel style")
        for key, lo, hi in (
            ("height", 42, 90),
            ("margin", 0, 64),
            ("spacing", 0, 30),
            ("opacity", 10, 100),
        ):
            if not bounds(b[key], lo, hi):
                raise ValueError("Invalid panel size")
        if (
            not isinstance(b["actions"], list)
            or len(b["actions"]) != 5
            or any(a not in ACTIONS for a in b["actions"])
        ):
            raise ValueError("Invalid mouse action")
        if not all(
            type(b[k]) == str and len(b[k]) <= 1024 for k in ("hidden", "pinned")
        ):
            raise ValueError("Invalid tray filters")
        o = b["order"]
        if o != [] and not (
            type(o) == list
            and len(o) == 3
            and all(type(g) == list for g in o)
            and sorted(sum(o, [])) == sorted(harbor.HARBOR_MODULES)
        ):
            raise ValueError("Invalid Harbor order")


def lua(s):
    import design as d, harbor

    h = s["plus"]["horizon"]
    taken = set(harbor.bindings(s)) | {c["key"] for c in s["combos"]}
    result = "".join(monitor_rule(m) for m in h["monitors"])
    for name, key in h["hotkeys"].items():
        if key not in taken:
            result += d.exec_bind(key, d.CLI + KEYS[name][1])
    if h["gestures"]:
        result += 'hl.gesture({fingers=4,direction="horizontal",action="workspace"})\n'
    return result


def display(m):
    return dict(
        name=m["name"],
        mode=f"{m['width']}x{m['height']}@{m['refreshRate']:.3f}",
        x=m["x"],
        y=m["y"],
        scale=round(100 * m["scale"]),
        rotation=m.get("transform", 0) % 4,
        vrr=int(bool(m.get("vrr"))),
        mirror="",
        workspace=0,
    )


def rectangles(area, pattern, gap=6):
    x, y, w, h = area
    cols, rows = 1, 1
    if pattern == "Quarters":
        cols = rows = 2
    elif pattern == "Thirds":
        cols = 3
    elif pattern == "Ultrawide":
        cols = 4
    elif pattern == "Stack":
        return [rectangles(area, "60/40", gap)[0]] + rectangles(
            (x + round(w * 0.6), y, w - round(w * 0.6), h), "Rows", gap
        )
    elif pattern == "Rows":
        rows = 2
    elif re.fullmatch(r"\d{2}/\d{2}", pattern):
        ratios = [int(a) for a in pattern.split("/")]
        if sum(ratios) != 100 or min(ratios) < 10:
            raise ValueError("Use a split from 10 to 90 percent")
        a = round(w * ratios[0] / 100)
        return [
            (x + gap, y + gap, a - gap * 2, h - gap * 2),
            (x + a + gap, y + gap, w - a - gap * 2, h - gap * 2),
        ]
    else:
        raise ValueError("Unknown split")
    return [
        (
            x + round(i * w / cols) + gap,
            y + round(j * h / rows) + gap,
            w // cols - gap * 2,
            h // rows - gap * 2,
        )
        for j in range(rows)
        for i in range(cols)
    ]


def save_space(core, name, group=""):
    import harbor, desk

    if not harbor.name_ok(name):
        raise ValueError("Use a short space name")
    s = core.state()
    if group and group not in [g["id"] for g in s["combos"] if not g["temporary"]]:
        raise ValueError("Invalid application group")
    monitors = {m["id"]: m for m in json.loads(core.control("-j", "monitors"))}
    windows = []
    for c in desk.clients(core):
        m = monitors.get(c["monitor"])
        if (
            not m
            or not c.get("class")
            or c["class"].startswith("tide-")
            or not bounds(c["workspace"]["id"], 1, 10)
        ):
            continue
        x, y, w, h = desk.geometry(m, "Maximize work area", 0)
        windows.append(
            dict(
                app=c["class"],
                ws=c["workspace"]["id"],
                screen=m["name"],
                floating=c["floating"],
                rect=[
                    (c["at"][0] - x) / w,
                    (c["at"][1] - y) / h,
                    c["size"][0] / w,
                    c["size"][1] / h,
                ],
            )
        )
    profile = dict(
        scene=harbor.scene(s, group),
        windows=windows,
        panels=s["plus"]["horizon"]["panels"],
        strips=s["plus"]["harbor_strips"],
        waybar=s["plus"]["strips"],
        mode=s["plus"]["play_mode"],
    )
    core.atomic(core.ROOT / "spaces" / (name + ".json"), json.dumps(profile))
    return len(windows)


def restore_space(core, name):
    import harbor, desk

    if not harbor.name_ok(name):
        raise ValueError("Invalid space")
    file = core.ROOT / "spaces" / (name + ".json")
    data = json.loads(file.read_text())
    v = core.LIVE.resolve()
    s = harbor.compose(core.state(), data["scene"])
    s["plus"]["horizon"]["panels"] = data["panels"]
    s["plus"].update(
        harbor_strips=data["strips"], strips=data["waybar"], play_mode=data["mode"]
    )
    core.apply(s, v)
    group = data["scene"]["group"]
    if group and s["plus"]["enabled"]["actions"]:
        core.launch(group)
        time.sleep(1.5)
    mons = {m["name"]: m for m in json.loads(core.control("-j", "monitors"))}
    wins = desk.clients(core)
    count = 0
    for item in data["windows"]:
        win = next((c for c in wins if c["class"] == item["app"]), None)
        if not win:
            continue
        wins.remove(win)
        a = win["address"]
        desk.move(core, a, item["ws"])
        m = mons.get(item["screen"])
        if m and item["floating"]:
            x, y, w, h = desk.geometry(m, "Maximize work area", 0)
            u, v, r, b = item["rect"]
            width, height = max(1, min(w, round(w * r))), max(1, min(h, round(h * b)))
            desk.position(
                core,
                a,
                (
                    x + max(0, min(w - width, round(w * u))),
                    y + max(0, min(h - height, round(h * v))),
                    width,
                    height,
                ),
            )
        elif not item["floating"] and win["floating"]:
            desk.dispatch(
                core, 'window.float({action="unset",window=' + desk.address(a) + "})"
            )
        count += 1
    return count


def get_spaces(core):
    import harbor

    return sorted(
        f.stem for f in (core.ROOT / "spaces").glob("*.json") if harbor.name_ok(f.stem)
    )


def backup(core):
    """Local, private snapshots. Never accept an arbitrary archive as a restore source."""
    import uuid

    name = time.strftime("%Y-%m-%d_%H-%M-%S_") + uuid.uuid4().hex[:6]
    base = core.ROOT / "checkpoints" / name
    base.mkdir(mode=0o700, parents=True)
    s = core.state()
    s["combos"] = [g for g in s["combos"] if not g["temporary"]]
    core.atomic(base / "settings.json", json.dumps(s))
    for k in ("listening.json", "widgets.json"):
        f = core.ROOT / k
        if f.is_file() and not f.is_symlink():
            core.atomic(base / k, f.read_text())
    core.atomic(base / "complete", "5")
    return name


def restore(core, name):
    if not re.fullmatch(r"[\d_-]{20}[a-f0-9]{6}", name):
        raise ValueError("Invalid checkpoint")
    base = core.ROOT / "checkpoints" / name
    if base.is_symlink() or not (base / "complete").is_file():
        raise ValueError("Incomplete checkpoint")
    version = core.LIVE.resolve()
    s = core.state(base)
    keys = ["listening.json", "widgets.json"]
    incoming = {
        k: (base / k).read_text() if (base / k).is_file() else None for k in keys
    }
    for value in incoming.values():
        if value is not None:
            json.loads(value)
    old = backup(core)
    try:
        for k, data in incoming.items():
            if data is None:
                (core.ROOT / k).unlink(missing_ok=True)
            else:
                core.atomic(core.ROOT / k, data)
        core.apply(s, version)
    except Exception:
        for k in keys:
            p = core.ROOT / "checkpoints" / old / k
            if p.exists():
                core.atomic(core.ROOT / k, p.read_text())
            else:
                (core.ROOT / k).unlink(missing_ok=True)
        raise
    return old


def calc(expr):
    if len(expr) > 120:
        raise ValueError("Expression too long")
    ops = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Mod: operator.mod,
        ast.FloorDiv: operator.floordiv,
    }

    def number(node):
        if type(node) == ast.Constant and type(node.value) in (int, float):
            return float(node.value)
        if type(node) == ast.UnaryOp and type(node.op) in (ast.USub, ast.UAdd):
            return (-1 if type(node.op) == ast.USub else 1) * number(node.operand)
        if type(node) == ast.BinOp and type(node.op) in ops:
            return ops[type(node.op)](number(node.left), number(node.right))
        raise ValueError("Use numbers, +, −, *, /, % and parentheses")

    answer = number(ast.parse(expr, mode="eval").body)
    if not math.isfinite(answer):
        raise ValueError("Out of range")
    return f"{answer:.12g}"


def conversion(expr):
    units = {
        "b": 1,
        "kb": 1000,
        "mb": 10**6,
        "gb": 10**9,
        "tb": 10**12,
        "kib": 1024,
        "mib": 1024**2,
        "gib": 1024**3,
        "tib": 1024**4,
    }
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(\w+) to (\w+)", expr.lower())
    if not m or m[2] not in units or m[3] not in units:
        raise ValueError("Try 32 GB to MB")
    return f"{float(m[1]) * units[m[2]] / units[m[3]]:g} {m[3].upper()}"


def special(core, action):
    import desk

    if action == "scratch5":
        desk.dispatch(core, 'workspace.toggle_special("tide")')
    elif action.startswith("screen"):
        desk.dispatch(
            core, 'focus({monitor="' + ("l" if action == "screenleft" else "r") + '"})'
        )
    elif action.startswith("move"):
        c = json.loads(core.control("-j", "activewindow"))
        if c:
            desk.move(
                core,
                c["address"],
                (c["workspace"]["id"] + (0 if action == "moveright" else -2)) % 10 + 1,
            )
    elif action == "live5":
        p = core.state()["plus"]
        if not p["horizon"]["live"] or p["enabled"]["private"]:
            raise ValueError("Enable live previews and disable privacy mode first")
        sp.run(["qs", "-p", str(core.HERE / "LiveWindows.qml")], check=True)
    elif action == "recall5":
        names = get_spaces(core)
        if names:
            name = core.menu("Recall space", names)
            if name in names:
                restore_space(core, name)
    else:
        import horizon_ui

        horizon_ui.run(core, action)


class Automation:
    """The supervisor owns only services it launched. Disabled features issue no queries."""

    def __init__(self):
        self.wall = None
        self.light = False
        self.hover = 0

    def tick(self, core, s, spawn, stop):
        p = s["plus"]
        h = p["horizon"]
        hour = time.localtime().tm_hour
        start = h["night"] % 24
        light = bool(h["night"] and (hour - start) % 24 < (7 - start) % 24)
        if self.light != light:
            if light:
                spawn("nightlight", ["hyprsunset", "-t", "4000"])
            else:
                stop("nightlight")
            self.light = light
        if h["workspace_art"] and not (p["enabled"]["per_output"] and p["outputs"]):
            active = json.loads(core.control("-j", "activeworkspace"))["id"]
            art = h["workspace_art"].get(str(active))
            if art != self.wall:
                cmd = (
                    [
                        "swaybg",
                        "-i",
                        core.wall(art),
                        "-m",
                        s["choices"]["Wallpaper fit"],
                    ]
                    if art
                    else core.services(s)["background"]
                )
                stop("background")
                spawn("background", cmd)
                self.wall = art
        if h["corner"] == "Off":
            self.hover = 0
            return
        point = json.loads(core.control("-j", "cursorpos"))
        screens = json.loads(core.control("-j", "monitors"))
        hit = False
        for m in screens:
            width = m["height" if m.get("transform", 0) % 2 else "width"] / m["scale"]
            edge = m["x"] + (width - 1 if h["corner"] == "Top right" else 0)
            if abs(point["x"] - edge) < 4 and 0 <= point["y"] - m["y"] < 4:
                hit = True
        self.hover = self.hover + 1 if hit else 0
        if self.hover == 2:
            core.open_app([core.BIN, "tasks"])
