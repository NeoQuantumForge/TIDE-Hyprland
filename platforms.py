"""Package plans. Do not add third-party repositories or switch distributions."""

import argparse
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess as sp
import sys

FAMILIES = {
    "arch": "pacman",
    "cachyos": "pacman",
    "endeavouros": "pacman",
    "garuda": "pacman",
    "fedora": "dnf",
    "debian": "apt",
    "ubuntu": "apt",
}
BASE = """python3 python3-psutil hyprland hyprlock hypridle hyprpolkitagent
xdg-desktop-portal-hyprland xdg-desktop-portal-gtk waybar swaybg kitty mako
grim slurp wl-clipboard thunar playerctl brightnessctl cava papirus-icon-theme
pipewire wireplumber pavucontrol blueman xdg-utils bluez dbus""".split()
DEPS = {
    "dnf": """libseccomp python3-pyside6 qt6-qtwayland qt6-qtmultimedia qt6-qtimageformats qt6-qtsvg
ffmpeg-free xorg-x11-server-Xwayland rofi firefox NetworkManager network-manager-applet nm-connection-editor
pipewire-pulseaudio pipewire-alsa libnotify procps-ng glib2 google-noto-emoji-color-fonts fastfetch""",
    "apt": """libseccomp2 python3-pyside6.qtcore python3-pyside6.qtgui python3-pyside6.qtwidgets
python3-pyside6.qtmultimedia python3-pyside6.qtnetwork python3-pyside6.qtquick python3-pyside6.qtqml
qt6-wayland qt6-image-formats-plugins libqt6svg6 ffmpeg xwayland rofi network-manager
network-manager-gnome pipewire-pulse pipewire-audio libnotify-bin procps libglib2.0-bin fonts-noto-color-emoji fastfetch""",
}
SHELL = {
    "dnf": "quickshell rust gcc qt6-qtshadertools",
    "apt": "quickshell rustc gcc qt6-shader-baker",
}
EXTRA = {
    "dnf": "wf-recorder tesseract tesseract-langpack-eng pulseaudio-utils",
    "apt": "wf-recorder tesseract-ocr tesseract-ocr-eng pulseaudio-utils",
}


def detect():
    try:
        return platform.freedesktop_os_release()["ID"].lower()
    except (OSError, KeyError):
        return ""


def plan(target, shell=False, extras=False):
    manager = FAMILIES[target]
    if manager == "pacman":
        # The original Bash list remains authoritative, even in a minimal Arch environment.
        args = [
            "bash",
            str(Path(__file__).with_name("install.sh")),
            "--distro",
            "arch",
            "--list",
        ]
        if shell:
            args.append("--shell")
        if extras:
            args.append("--extras")
        return sp.check_output(args, text=True).splitlines()
    packages = BASE + DEPS[manager].split()
    if manager == "apt":
        packages.remove("mako")
        packages += [
            "mako-notifier",
            "firefox-esr" if target == "debian" else "firefox",
        ]
    if shell:
        packages += SHELL[manager].split()
    if extras:
        packages += EXTRA[manager].split()
    return list(dict.fromkeys(packages))


def version_ok(text):
    m = re.search(r"\bv?(\d+)\.(\d+)\.(\d+)", text)
    return bool(m and tuple(map(int, m.groups())) >= (0, 55, 0))


def preflight(shell=False):
    if sys.version_info < (3, 11):
        raise ValueError("Use system Python 3.11 or later")
    req = "Hyprland start-hyprland hyprctl kitty waybar rofi swaybg hyprlock hypridle mako grim slurp".split()
    if shell:
        req += ["qs", "rustc"]
    missing = [k for k in req if not shutil.which(k)]
    if missing:
        raise ValueError("Missing programs: " + ", ".join(missing))
    if not version_ok(
        sp.check_output(["Hyprland", "--version"], text=True, timeout=10)
    ):
        raise ValueError(
            "Hyprland 0.55+ with Lua support is required. Your desktop was not changed."
        )
    from importlib import import_module

    for module in (
        "psutil",
        "PySide6.QtWidgets",
        "PySide6.QtNetwork",
        "PySide6.QtMultimedia",
    ):
        import_module(module)


def install(target, packages):
    if os.geteuid() == 0 or detect() != target:
        raise ValueError("A normal user and a matching host are required")
    manager = FAMILIES[target]
    if manager == "apt":
        sp.run(["sudo", "apt-get", "update"], check=True)
        # Release-specific modules may be bundled or not packaged. Never add an
        # untrusted repository to satisfy missing packages.
        available = set(
            sp.check_output(["apt-cache", "pkgnames"], text=True).splitlines()
        )
        cmd = ["sudo", "apt-get", "install"]
    elif manager == "dnf":
        available = set(
            sp.check_output(
                ["dnf", "-q", "repoquery", "--queryformat", "%{name}"], text=True
            ).splitlines()
        )
        cmd = ["sudo", "dnf", "install"]
    else:
        raise ValueError("Use install.sh for pacman")
    missing = [p for p in packages if p not in available]
    if missing:
        print(
            "Unavailable from configured repositories:", ", ".join(missing), flush=True
        )
    found = [p for p in packages if p in available]
    if not found:
        raise ValueError("No matching packages")
    sp.run(cmd + found, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("target", choices=FAMILIES)
    parser.add_argument("--shell", action="store_true")
    parser.add_argument("--extras", action="store_true")
    action = parser.add_mutually_exclusive_group(required=True)
    for name in ("list", "packages", "check"):
        action.add_argument("--" + name, action="store_true")
    a = parser.parse_args()
    try:
        if a.check:
            preflight(a.shell)
        elif a.list:
            print(*plan(a.target, a.shell, a.extras), sep="\n")
        else:
            install(a.target, plan(a.target, a.shell, a.extras))
    except (ValueError, OSError, ImportError, sp.SubprocessError) as e:
        sys.exit(str(e))
