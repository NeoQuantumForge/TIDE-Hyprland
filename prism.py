"""Tonal palette generation and reversible, individually selected application snippets."""

import json
import colorsys


def palette(original, style):
    if style == "Original":
        return original.copy()
    h, s, v = colorsys.rgb_to_hsv(
        *(int(original["accent"][i : i + 2], 16) / 255 for i in (0, 2, 4))
    )

    def hexcolor(hue, sat, val):
        return "".join(
            f"{round(x * 255):02x}" for x in colorsys.hsv_to_rgb(hue % 1, sat, val)
        )

    offset, sat, val = {
        "Mono": (0, 0, 0.84),
        "Complement": (0.5, 0.47, 1),
        "Analogous": (1 / 12, 0.49, 0.98),
        "Pastel": (0, 0.25, 1),
        "OLED": (0, 0.65, 1),
        "Contrast": (0, 0.2, 1),
        "Cinema": (-0.03, 0.35, 0.88),
        "Tonal": (0, 0.48, 0.95),
    }[style]
    return dict(
        original,
        accent=hexcolor(h + offset, sat, val),
        base="000000"
        if style in ("OLED", "Contrast")
        else hexcolor(h, min(sat, 0.44), 0.104 if style == "Cinema" else 0.155),
        text=hexcolor(h, 0 if style in ("Mono", "Contrast") else 0.036, 1),
    )


def files(p):
    a, b, f = ("#" + p[k] for k in ("accent", "base", "text"))
    css = f"@define-color accent_color {a};\n@define-color accent_bg_color {a};\n@define-color accent_fg_color {b};\n@define-color window_bg_color {b};\n@define-color window_fg_color {f};\n"
    rgb = lambda c: ",".join(str(int(c[i : i + 2], 16)) for i in (1, 3, 5))
    return {
        "GTK 3": (
            "gtk-3.0/tide.css",
            css
            + f"@define-color theme_bg_color {b};\n@define-color theme_fg_color {f};\n",
        ),
        "GTK 4": ("gtk-4.0/tide.css", css),
        "Qt": (
            "kde/Tide.colors",
            "".join(
                f"[Colors:{k}]\nBackgroundNormal={rgb(bg)}\nForegroundNormal={rgb(fg)}\nDecorationFocus={rgb(a)}\n"
                for k, bg, fg in [
                    ("Window", b, f),
                    ("View", b, f),
                    ("Selection", a, b),
                    ("Button", b, f),
                ]
            ),
        ),
        "Kitty": (
            "kitty/tide.conf",
            f"background {b}\nforeground {f}\ncursor {a}\nselection_background {a}\nselection_foreground {b}\n",
        ),
        "Foot": (
            "foot/tide.ini",
            f"[colors]\nbackground={b[1:]}\nforeground={f[1:]}\nselection-background={a[1:]}\nselection-foreground={b[1:]}\n",
        ),
        "Alacritty": (
            "alacritty/tide.toml",
            f'[colors.primary]\nbackground="{b}"\nforeground="{f}"\n[colors.cursor]\ntext="{b}"\ncursor="{a}"\n',
        ),
        "VS Code": (
            "code/tide.json",
            json.dumps(
                {
                    "workbench.colorCustomizations": {
                        "editor.background": b,
                        "editor.foreground": f,
                        "focusBorder": a,
                        "statusBar.background": b,
                        "activityBar.foreground": a,
                    }
                },
                indent=2,
            ),
        ),
        "Neovim": (
            "nvim/tide.lua",
            f'vim.api.nvim_set_hl(0,"Normal",{{fg="{f}",bg="{b}"}})\nvim.api.nvim_set_hl(0,"Function",{{fg="{a}"}})\n',
        ),
        "Firefox": (
            "firefox/tide.css",
            f":root {{ --toolbar-bgcolor:{b} !important; --toolbar-color:{f} !important; --lwt-tab-line-color:{a} !important; }}\n",
        ),
        "CAVA": (
            "cava/tide.conf",
            f"[color]\nforeground = '{a}'\nbackground = '{b}'\n",
        ),
    }


def sync(core, s):
    p = s["themes"][s["theme"]]
    targets = s["plus"]["horizon"]["binds"]
    folder = core.ROOT / "prism"
    for key, (name, data) in files(p).items():
        path = folder / name
        if key in targets:
            core.atomic(path, data)
        elif path.exists():
            path.unlink()
    # Integrations use user-owned include declarations. Never rewrite an application's main file.
    return folder
