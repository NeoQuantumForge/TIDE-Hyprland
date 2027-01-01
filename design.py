"""TIDE • desktop generator. Only validated keys, IDs and scalar settings reach Lua."""

import atlas
import harbor
import json
import re
import shlex

# name, accent, background, text, original illustration
PALETTES = [
    ("Lagoon", "83efd0", "0b2326", "edfff9", "Coast"),
    ("Afterrain", "ff97cc", "121632", "f7edff", "Rain"),
    ("Shrine", "ffd886", "142927", "fff2d8", "Shrine"),
    ("Launch", "ffc078", "20232e", "fff5eb", "Orbit"),
    ("Kitsune", "ffa483", "2e1f21", "ffe9da", "Shrine"),
    ("Midnight", "92b6ff", "091635", "f2f4ff", "Rain"),
    ("Sunbeam", "ffdd80", "282221", "fff2cd", "Coast"),
    ("Glacier", "8edcff", "102039", "e4f6ff", "Orbit"),
    ("Transit", "ffb353", "161b32", "fff9e9", "Rain"),
    ("Cedar", "91e0b0", "102c23", "efffdd", "Shrine"),
    ("Nebula", "cb99fb", "201437", "f9efff", "Rain"),
    ("Iris", "c1adff", "211a33", "f7f0ff", "Orbit"),
    ("Sakura", "ffabc5", "2c1926", "fff1f5", "Coast"),
    ("Moss", "c4ed92", "1a281d", "f2ffdf", "Coast"),
    ("Graphite", "eeeeee", "191a1c", "fafafa", "Orbit"),
    ("Ember", "ff9279", "2c1b19", "fff1d8", "Coast"),
]
THEMES = {n: dict(accent=a, base=b, text=t, wall=w) for n, a, b, t, w in PALETTES}
LIMITS = {
    "Inside gap": (0, 36),
    "Outside gap": (0, 60),
    "Corner radius": (0, 32),
    "Border width": (0, 6),
    "Terminal opacity %": (45, 100),
    "Panel opacity %": (45, 100),
    "Font size": (9, 22),
    "Lock after (min)": (1, 180),
}
OPTIONS = {
    "Panel": ["Top", "Bottom"],
    "Layout": ["dwindle", "master"],
    "Startup widget": ["None", "Clock", "Spectrum"],
    "Clock": ["24h", "12h"],
    "Wallpaper fit": ["fill", "fit", "stretch", "center", "tile"],
}
TOGGLES = [
    "Blur",
    "Animations",
    "Natural scrolling",
    "System info at login",
    "Show resources",
    "Show tray",
    "Media title",
]
PANEL_GROUPS = (
    ("LEFT", ("TIDE mark", "Workspaces", "Keep 1–5", "Extra desktops")),
    (
        "CENTER",
        (
            "Running apps",
            "Clock",
            "Date",
            "Media title",
            "Show resources",
            "Resource buttons",
        ),
    ),
    (
        "RIGHT",
        (
            "Network",
            "Bluetooth",
            "Sound",
            "Battery",
            "Brightness",
            "Show tray",
            "Quick settings",
            "Power menu",
        ),
    ),
    ("WINDOWS", ("Float new apps", "Mouse controls", "Swipe desktops", "Resize edges")),
)
PANEL_FLAGS = ("Show panel",) + tuple(k for _, group in PANEL_GROUPS for k in group)
EXTRAS = {
    "SUPER+ALT+W": ("Wallpaper carousel", "gallery"),
    "SUPER+F9": ("Resource monitor", "monitor"),
    "SUPER+F6": ("Quick settings", "control"),
    "SUPER+F7": ("Panel switches", "panel"),
    "SUPER+F8": ("Toggle new window mode", "mode"),
}
WALLS = tuple(atlas.BUILTIN)
KEYS = {
    "SUPER+O": "Pin an image file",
    "SUPER+SHIFT+O": "Pin clipboard image",
    "SUPER+SHIFT+X": "Pin screen selection",
    "SUPER+K": "New shortcut",
    "SUPER+TAB": "Window switcher",
    "SUPER+N": "Quiet notifications",
    "SUPER+A": "Sound mixer",
    "SUPER+SHIFT+W": "Choose a theme",
    "SUPER+T": "Floating terminal",
    "SUPER+SHIFT+R": "Reload Hyprland",
    "SUPER+I": "Settings",
    "SUPER+W": "Next theme",
    "SUPER+SPACE": "App launcher",
    "SUPER+L": "Lock",
    "SUPER+F": "Fullscreen",
    "SUPER+V": "Toggle floating",
    "SUPER+P": "Pin floating window",
    "SUPER+Q": "Close",
    "SUPER+S": "Region to clipboard",
    "SUPER+SHIFT+S": "Scratchpad",
    "SUPER+SHIFT+D": "Send to scratchpad",
    "SUPER+SHIFT+E": "Session menu",
    "SUPER+F1": "Help",
    "SUPER+F2": "System card",
    "SUPER+F3": "Spectrum",
    "SUPER+F4": "Clock",
    "SUPER+F5": "Import a wallpaper",
}
DIRECTIONS = ("LEFT", "RIGHT", "UP", "DOWN")
RESERVED = (
    set(KEYS)
    | {"SUPER+" + d for d in DIRECTIONS}
    | {prefix + str(i) for prefix in ("SUPER+", "SUPER+SHIFT+") for i in range(10)}
)
CLI = '"$HOME/.local/bin/tide" '


def defaults():
    return dict(
        theme="Lagoon",
        plus=harbor.defaults(),
        themes=json.loads(json.dumps(THEMES)),
        keyboard="us",
        sliders=dict(zip(LIMITS, (5, 12, 13, 2, 82, 83, 12, 10))),
        choices={k: v[0] for k, v in OPTIONS.items()},
        flags={
            k: k
            not in (
                "System info at login",
                "Show resources",
                "Float new apps",
                "Brightness",
            )
            for k in dict.fromkeys((*TOGGLES, *PANEL_FLAGS))
        },
        combos=[
            dict(id=str(i) * 12, name=n, key=k, lines=l, login=False, temporary=False)
            for i, (n, k, l) in enumerate(
                [
                    ("Terminal", "SUPER+RETURN", "kitty"),
                    ("Browser", "SUPER+B", "firefox"),
                    ("Files", "SUPER+E", "thunar"),
                    (
                        "Study",
                        "SUPER+ALT+D",
                        "1: firefox --new-window\n2: kitty\n3: thunar",
                    ),
                ],
                1,
            )
        ],
    )


def key(value):
    parts = [p.strip().upper() for p in value.split("+")]
    alias = {
        "WIN": "SUPER",
        "META": "SUPER",
        "CONTROL": "CTRL",
        "ENTER": "RETURN",
        "ESC": "ESCAPE",
    }
    *mods, last = [alias.get(p, p) for p in parts]
    order = ["SUPER", "CTRL", "ALT", "SHIFT"]
    if (
        not set(mods) & set(order[:3])
        or len(mods) != len(set(mods))
        or set(mods) - set(order)
        or not re.fullmatch(
            r"[A-Z0-9]|F(?:[1-9]|1[0-9]|2[0-4])|RETURN|SPACE|TAB|ESCAPE|LEFT|RIGHT|UP|DOWN|HOME|END|DELETE|BACKSPACE|INSERT",
            last,
        )
    ):
        raise ValueError("Use a modifier and a key, e.g. Super+Ctrl+K or Alt+F8.")
    return "+".join([m for m in order if m in mods] + [last])


def commands(lines):
    result = []
    for line in lines.splitlines():
        if not line.strip():
            continue
        m = re.fullmatch(r"\s*(?:(10|[0-9])\s*:\s*)?(.+)", line)
        ws = int(m[1] or 0)
        args = shlex.split(m[2])
        if not args or not args[0] or re.match(r"^\d+\s*:", args[0]) or "\0" in line:
            raise ValueError(
                "Enter an application, optionally preceded by workspace 1–10 and a colon."
            )
        result.append((ws, args))
    if not 1 <= len(result) <= 24:
        raise ValueError("Use 1–24 commands per shortcut.")
    return result


def validate(s):
    harbor.validate(s)
    if set(s["themes"]) != set(THEMES):
        raise ValueError("Unknown themes")
    for p in s["themes"].values():
        for k in ("accent", "base", "text"):
            if not re.fullmatch("[0-9a-fA-F]{6}", p[k]):
                raise ValueError("Invalid color")
        if (
            p["wall"] not in WALLS
            and p["wall"] not in atlas.EXTERNAL
            and not re.fullmatch("[a-f0-9]{64}", p["wall"])
        ):
            raise ValueError("Invalid wallpaper")
    if s["theme"] not in THEMES or not re.fullmatch(
        r"[a-z]{2,8}(,[a-z]{2,8}){0,3}", s["keyboard"]
    ):
        raise ValueError("Enter a keyboard layout such as us or us,pk.")
    for k, (lo, hi) in LIMITS.items():
        v = s["sliders"][k]
        if type(v) != int or not lo <= v <= hi:
            raise ValueError(k)
    for k, opts in OPTIONS.items():
        if s["choices"][k] not in opts:
            raise ValueError(k)
    for k in (*TOGGLES, *PANEL_FLAGS):
        if type(s["flags"][k]) != bool:
            raise ValueError(k)
    used = RESERVED.copy()
    ids = set()
    for c in s["combos"]:
        c["key"] = key(c["key"])
        if c["key"] in used:
            raise ValueError(c["key"] + " is already assigned.")
        used.add(c["key"])
        if (
            not c["name"].strip()
            or not re.fullmatch("[0-9a-f]{12}", c["id"])
            or c["id"] in ids
        ):
            raise ValueError("Missing name or invalid shortcut ID")
        ids.add(c["id"])
        if c["temporary"] and c["login"]:
            raise ValueError("Temporary shortcuts cannot run at login.")
        commands(c["lines"])


def lua(s, temporary_path=None):
    validate(s)
    f = s["flags"]
    a = s["sliders"]
    o = s["choices"]
    p = s["themes"][s["theme"]]
    b = lambda name: json.dumps(f[name])
    out = f'''hl.monitor({{output="",mode="preferred",position="auto",scale="auto"}})
hl.config({{
 general={{gaps_in={a["Inside gap"]},gaps_out={a["Outside gap"]},border_size={a["Border width"]},
  col={{active_border="rgba({p["accent"]}ee)",inactive_border="rgba({p["base"]}88)"}},resize_on_border={b("Resize edges")},layout="{o["Layout"]}"}},
 dwindle={{default_split_ratio=1.0}},
 decoration={{rounding={a["Corner radius"]},shadow={{enabled={json.dumps(not s["plus"]["enabled"]["no_shadow"])},range=14,render_power=3,color=0x44000000}},
  blur={{enabled={b("Blur")},size=5,passes=2}}}},
 animations={{enabled={b("Animations")}}},misc={{disable_hyprland_logo=true,force_default_wallpaper=-1}},
 input={{kb_layout="{s["keyboard"]}",kb_options="{"grp:alt_shift_toggle" if "," in s["keyboard"] else ""}",touchpad={{natural_scroll={b("Natural scrolling")}}}}}
}})
hl.window_rule({{name="tide-widget",match={{title="^TIDE-widget-[0-9a-f]+$",class="^tide-listening$"}},float=true,pin=true,border_size=0,rounding=0,no_shadow=true,no_blur=true}})
hl.window_rule({{name="tide-pin",match={{class="^tide-pin$"}},float=true,pin=true,border_size=0,rounding=0,no_shadow=true,no_blur=true}})
hl.window_rule({{name="tide-float",match={{class="^tide-float$"}},float=true,center=true}})
hl.on("hyprland.start",function() hl.exec_cmd('{CLI}start') end)
for i=1,10 do
 hl.bind("SUPER + "..(i%10),hl.dsp.focus({{workspace=i}}))
 hl.bind("SUPER + SHIFT + "..(i%10),hl.dsp.window.move({{workspace=i}}))
end
'''
    if f["Workspaces"] and f["Keep 1–5"]:
        out += "for i=1,5 do hl.workspace_rule({workspace=tostring(i),persistent=true}) end\n"
    if f["Swipe desktops"]:
        out += 'hl.gesture({fingers=3,direction="horizontal",action="workspace"})\n'
    if f["Mouse controls"]:
        out += 'hl.bind("SUPER + mouse:272",hl.dsp.window.drag(),{mouse=true})\n'
        out += 'hl.bind("SUPER + mouse:273",hl.dsp.window.resize(),{mouse=true})\n'
    if f["Float new apps"]:
        out += 'hl.window_rule({name="tide-free",match={class=".*"},float=true})\n'
    offset = "56" if o["Panel"] == "Top" else "(monitor_h-window_h-56)"
    out += (
        'hl.window_rule({name="tide-control",match={class="^tide-control$"},float=true,move="(monitor_w-window_w-14) '
        + offset
        + '"})\n'
    )
    taken = {c["key"] for c in s["combos"]}
    off = s["plus"]["disabled"]
    for k, (_, action) in {**EXTRAS, **harbor.bindings(s)}.items():
        if k not in taken and k not in off:
            out += exec_bind(k, CLI + action)
    if s["plus"]["enabled"]["capture-tools"] and s["plus"]["enabled"]["record"]:
        out += 'hl.window_rule({name="tide-recording",match={class="^tide-recording$"},float=true,pin=true,size="340 56",move="(monitor_w-window_w-18) 66"})\n'
    for name, size, pos in [
        ("info", "465 285", "54 92"),
        ("wave", "410 214", "(monitor_w-window_w-54) (monitor_h-window_h-68)"),
        ("clock", "330 160", "(monitor_w-window_w-54) (monitor_h-window_h-68)"),
    ]:
        out += f'hl.window_rule({{name="tide-{name}",match={{class="^tide-{name}$"}},float=true,size="{size}",move="{pos}"}})\n'
    actions = {
        "Q": "window.close()",
        "V": 'window.float({action="toggle"})',
        "P": "window.pin()",
        "F": "window.fullscreen()",
        "SHIFT+S": 'workspace.toggle_special("tide")',
        "SHIFT+D": 'window.move({workspace="special:tide"})',
    }
    actions.update({d: 'focus({direction="' + d.lower() + '"})' for d in DIRECTIONS})
    for k, v in actions.items():
        if "SUPER+" + k in off:
            continue
        out += 'hl.bind("SUPER + ' + k.replace("+", " + ") + '",hl.dsp.' + v + ")\n"
    for k, v in {
        "I": "settings",
        "W": "next",
        "L": "lock",
        "SPACE": "apps",
        "S": "capture",
        "SHIFT+E": "power",
        "F1": "help",
        "F2": "info",
        "F3": "wave",
        "F4": "clock",
        "F5": "wall",
        "O": "pin",
        "SHIFT+O": "clipboard",
        "SHIFT+X": "snip",
        "K": "new",
        "TAB": "windows",
        "N": "quiet",
        "A": "sound",
        "SHIFT+W": "choose",
        "T": "terminal",
        "SHIFT+R": "reload",
    }.items():
        if "SUPER+" + k not in off:
            out += exec_bind("SUPER+" + k, CLI + v)
    for k, v in {
        "AudioRaiseVolume": "wpctl set-volume -l 1 @DEFAULT_AUDIO_SINK@ 5%+",
        "AudioLowerVolume": "wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-",
        "AudioMute": "wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle",
        "AudioMicMute": "wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle",
        "MonBrightnessUp": "brightnessctl set 5%+",
        "MonBrightnessDown": "brightnessctl set 5%-",
        "AudioPlay": "playerctl play-pause",
        "AudioPause": "playerctl play-pause",
        "AudioNext": "playerctl next",
        "AudioPrev": "playerctl previous",
    }.items():
        out += f"hl.bind('XF86{k}',hl.dsp.exec_cmd('{v}'),{{repeating={str(k.endswith(('Up', 'Down', 'Volume'))).lower()}}})\n"
    out += bindings(s, False)
    if temporary_path:
        out += "dofile(" + json.dumps(str(temporary_path), ensure_ascii=False) + ")\n"
    else:
        out += """local r=os.getenv("XDG_RUNTIME_DIR")
local id=os.getenv("HYPRLAND_INSTANCE_SIGNATURE")
if r and id and id:match("^[%w_%-]+$") then
 local file=r.."/tide-"..id.."/keys.lua"
 local handle=io.open(file,"r")
 if handle then handle:close() dofile(file) end
end
"""
    return out


def exec_bind(k, cmd):
    return "hl.bind('" + k.replace("+", " + ") + "',hl.dsp.exec_cmd('" + cmd + "'))\n"


def bindings(s, temporary):
    return "".join(
        exec_bind(c["key"], CLI + "launch " + c["id"])
        for c in s["combos"]
        if c["temporary"] == temporary
    )


def panel_config(s):
    f, o = s["flags"], s["choices"]

    def enabled(*pairs):
        return [module for flag, module in pairs if f[flag]]

    left = enabled(("TIDE mark", "custom/tide"), ("Workspaces", "hyprland/workspaces"))
    center = enabled(("Running apps", "wlr/taskbar"))
    fields = []
    if f["Date"]:
        fields.append("%a %d %b")
    if f["Clock"]:
        fields.append("%H:%M" if o["Clock"] == "24h" else "%I:%M %p")
    if fields:
        center.append("clock")
    center += enabled(
        ("Media title", "mpris"),
        ("Show resources", "cpu"),
        ("Show resources", "memory"),
    )
    right = enabled(
        ("Show tray", "tray"),
        ("Network", "network"),
        ("Bluetooth", "bluetooth"),
        ("Sound", "pulseaudio"),
        ("Brightness", "backlight"),
        ("Battery", "battery"),
        ("Quick settings", "custom/controls"),
        ("Power menu", "custom/power"),
    )
    visible = set(left + center + right)
    left, center, right = [
        [m for m in strip if m in visible] for strip in s["plus"]["strips"]
    ]
    ws = {
        "format": "{name}",
        "sort-by": "number",
        "all-outputs": True,
        "show-special": False,
        "on-click": "activate",
        "disable-scroll": False,
    }
    if s["plus"]["labels"]:
        ws.update(
            {
                "format": "{icon}",
                "format-icons": {
                    "default": "·",
                    **{
                        str(n): s["plus"]["labels"].get(str(n), str(n))
                        for n in range(1, 11)
                    },
                },
            }
        )
    if f["Keep 1–5"]:
        ws["persistent-workspaces"] = {"*": [1, 2, 3, 4, 5]}
    if not f["Extra desktops"]:
        ws["ignore-workspaces"] = ["^([6-9]|[1-9][0-9]+)$"]
    return {
        "layer": "top",
        "position": o["Panel"].lower(),
        "margin": "8 12 8 12",
        "spacing": 6,
        "fixed-center": True,
        "modules-left": left,
        "modules-center": center,
        "modules-right": right,
        "custom/tide": {
            "format": "≋  TIDE",
            "on-click": CLI + "settings",
            "on-click-middle": CLI + "panel",
            "on-click-right": CLI + "next",
        },
        "hyprland/workspaces": ws,
        "wlr/taskbar": {
            "format": "{icon}",
            "icon-size": 19,
            "icon-theme": ["Papirus-Dark", "hicolor"],
            "all-outputs": True,
            "on-click": "activate",
            "tooltip-format": "{app_id}  ·  {title}",
            "ignore-list": [
                "tide-clock",
                "tide-pin",
                "tide-wave",
                "tide-info",
                "tide-control",
            ],
        },
        "clock": {
            "format": "{:" + "  ·  ".join(fields or ["%H:%M"]) + "}",
            "tooltip-format": "<tt>{calendar}</tt>",
        },
        "mpris": {
            "format": "  {title}",
            "format-paused": "  {title}",
            "max-length": 18,
            "on-click": "playerctl play-pause",
            "on-click-right": "playerctl next",
            "on-click-middle": "playerctl previous",
        },
        "cpu": {"format": "CPU {usage}%", "on-click": CLI + "monitor cpu"},
        "memory": {"format": "RAM {percentage}%", "on-click": CLI + "monitor ram"},
        "tray": {"spacing": 6, "icon-size": 15},
        "network": {
            "format-wifi": "  {signalStrength}%",
            "format-ethernet": "󰈀 LAN",
            "format-disconnected": "Offline",
            "tooltip-format-wifi": "{essid}  ·  {signalStrength}%\n{ifname}  ·  {ipaddr}/{cidr}\n↑ {bandwidthUpBytes}    ↓ {bandwidthDownBytes}",
            "tooltip-format-ethernet": "{ifname}  ·  {ipaddr}/{cidr}\n↑ {bandwidthUpBytes}    ↓ {bandwidthDownBytes}",
            "on-click": CLI + "control",
            "on-click-right": "nm-connection-editor",
            "on-click-middle": CLI + "monitor net",
        },
        "bluetooth": {
            "format": "",
            "format-disabled": "󰂲",
            "format-connected": " {num_connections}",
            "tooltip-format-connected": "{controller_alias}\n{device_enumerate}",
            "tooltip-format-enumerate-connected": "{device_alias}",
            "on-click": "blueman-manager",
            "on-click-right": CLI + "control",
        },
        "pulseaudio": {
            "format": "  {volume}%",
            "format-muted": "Muted",
            "on-click": "pavucontrol",
            "scroll-step": 3,
            "on-click-right": "wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle",
        },
        "backlight": {
            "format": "󰃠 {percent}%",
            "on-scroll-up": "brightnessctl set 5%+",
            "on-scroll-down": "brightnessctl -n2 set 5%-",
            "on-click": CLI + "control",
        },
        "battery": {
            "format": "  {capacity}%",
            "format-charging": " {capacity}%",
            "states": {"critical": 15},
            "tooltip-format": "{timeTo}  ·  {power} W",
            "on-click": CLI + "control",
        },
        "custom/controls": {
            "format": "",
            "on-click": CLI + "control",
            "on-click-right": CLI + "panel",
        },
        "custom/power": {"format": "⏻", "on-click": CLI + "power"},
    }


def render(s, source=None):
    validate(s)
    s = harbor.effective(s, source)
    cfg = lua(s)
    a = s["sliders"]
    p = s["themes"][s["theme"]]
    accent, bg, fg = ("#" + p[k] for k in ("accent", "base", "text"))
    rgb = ",".join(str(int(bg[i : i + 2], 16)) for i in (1, 3, 5))
    bar = panel_config(s)
    hidden = "".join(
        ".modules-" + pos + " {background:transparent;padding:0;}"
        for pos in ("left", "center", "right")
        if not bar["modules-" + pos]
    )
    files = {
        "desktop.lua": cfg,
        "bar.json": json.dumps(bar, indent=2),
        "bar.css": f"""* {{ font-family:"JetBrainsMono Nerd Font",monospace; font-size:{a["Font size"]}pt; font-weight:bold; }}
window#waybar {{background:transparent; color:{fg};}}
#taskbar button {{border:none;border-radius:12px;padding:3px 6px;min-width:17px;box-shadow:none;}}
#taskbar button.active {{background:rgba(255,255,255,0.18);box-shadow:inset 0 -2px {accent};}}
#taskbar button:hover,#workspaces button:hover {{background:rgba(255,255,255,0.22);}}
#clock,#network,#battery,#pulseaudio,#backlight,#bluetooth,#tray,#mpris {{padding:0 3px;}}
#custom-controls,#bluetooth.connected,#mpris {{color:{accent};}}
#network.disconnected,#pulseaudio.muted {{color:#ffbd9b;}}
.modules-left,.modules-center,.modules-right {{background:rgba({rgb},{a["Panel opacity %"] / 100});border-radius:28px;padding:3px 11px;}}
{hidden}
#workspaces button {{border:none;box-shadow:none;color:{fg};padding:0 9px;border-radius:18px;min-height:23px;min-width:12px;}}
#workspaces button.active {{background:{accent};color:{bg};}}
#custom-tide,#custom-power {{color:{accent};padding:0 5px;}}
#battery.critical {{color:#ff8282;}}
tooltip {{background:{bg};color:{fg};border-radius:10px;}}
""",
        "kitty.conf": f"""font_family JetBrainsMono Nerd Font
font_size {a["Font size"]}
background {bg}
foreground {fg}
cursor {accent}
selection_background {accent}
selection_foreground {bg}
color6 {accent}
background_opacity {a["Terminal opacity %"] / 100}
window_padding_width 15
confirm_os_window_close 1
""",
        "mako.conf": f"""background-color={bg}ed
text-color={fg}
border-color={accent}
border-radius=14
border-size=2
padding=16
default-timeout=5500
[mode=quiet]
invisible=1
[urgency=critical]
invisible=0
default-timeout=0
""",
        "theme.rasi": f"""* {{background-color:transparent; text-color:{fg}; font:"JetBrainsMono Nerd Font {a["Font size"]}";}}
window {{width:45%; background-color:{bg}f2; border:2px; border-color:{accent}; border-radius:18px; padding:18px;}}
mainbox {{children:[inputbar,listview];spacing:12px;}}
inputbar {{children:[prompt,entry];spacing:10px;padding:8px;}}
prompt {{text-color:{accent};}}
listview {{lines:8;spacing:4px;}}
element {{padding:10px;border-radius:8px;children:[element-icon,element-text];spacing:9px;}}
element selected {{background-color:{accent};text-color:{bg};}}
element-text {{text-color:inherit;vertical-align:0.5;}}
element-icon {{size:20px;}}
""",
        "cava.conf": f"""[general]
framerate = 30
bar_width = 2
bar_spacing = 1
[color]
foreground = '{accent}'
""",
        "lock.conf": f"""background {{
    monitor =
    path = ~/.config/tide/current/wall.png
    color = rgb({bg[1:]})
    blur_passes = 3
}}
input-field {{
    monitor =
    size = 280, 54
    rounding = 26
    inner_color = rgba({bg[1:]}ee)
    outer_color = rgb({accent[1:]})
    font_color = rgb({fg[1:]})
    placeholder_text = Unlock
    fade_on_empty = false
}}
label {{
    monitor =
    text = $TIME
    font_size = 54
    color = rgb({fg[1:]})
    position = 0, 110
}}
""",
        "idle.conf": f"""general {{
    lock_cmd = {CLI}lock
    before_sleep_cmd = loginctl lock-session
}}
listener {{
    timeout = {60 * a["Lock after (min)"]}
    on-timeout = {CLI}lock
}}
""",
    }
    files["lock.conf"] = harbor.lock(files["lock.conf"], s["plus"])
    return files
