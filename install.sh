#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
packages=(
  ffmpeg qt6-multimedia-ffmpeg python python-psutil pyside6 qt6-wayland qt6-imageformats qt6-svg hyprland waybar swaybg kitty
  rofi mako hyprlock hypridle hyprpolkitagent xdg-desktop-portal-hyprland
  xdg-desktop-portal-gtk xorg-xwayland thunar firefox grim slurp wl-clipboard
  ttf-jetbrains-mono-nerd noto-fonts-emoji papirus-icon-theme libnotify
  networkmanager network-manager-applet nm-connection-editor bluez bluez-utils blueman
  pipewire pipewire-audio pipewire-pulse wireplumber pavucontrol playerctl
  brightnessctl cava fastfetch xdg-utils procps-ng dbus glib2
)
review=0
fetch=0
extras=0
collections=0
activate=()
shell=()
for flag in "$@"; do
    case "$flag" in
        --shell) shell=(--shell); packages+=(quickshell rust qt6-shadertools gcc) ;;
        --extras) extras=1 ;;
        --collections) collections=1 ;;
        --packages) fetch=1 ;;
        --activate) activate=(--activate) ;;
        --list) review=1 ;;
        *) echo "Usage: bash install.sh [--shell] [--packages] [--extras] [--collections] [--activate] [--list]" >&2; exit 2 ;;
    esac
done
if ((extras)); then packages+=(wf-recorder tesseract tesseract-data-eng libpulse); fi
if ((review)); then printf '%s\n' "${packages[@]}"; exit 0; fi
if ((EUID==0)); then echo "Use a normal user. Only pacman requires sudo." >&2;exit 1;fi
if [[ ! -f /etc/arch-release ]];then echo "TIDE targets Arch Linux." >&2;exit 1;fi
if [[ "${XDG_CONFIG_HOME:-$HOME/.config}" != "$HOME/.config" ]];then
    echo "TIDE expects the default XDG config directory." >&2;exit 1
fi
if ((extras)); then
    if ((!fetch)); then echo "Use --packages with --extras to install optional tools." >&2; exit 2; fi
fi
if ((fetch)); then
    sudo pacman -Syu --needed "${packages[@]}"
fi
python3 -Es -c 'import psutil; from PySide6.QtWidgets import QApplication; from PySide6.QtMultimedia import QMediaPlayer'
for tool in Hyprland start-hyprland hyprctl kitty waybar rofi swaybg hyprlock hypridle mako grim slurp;do
    command -v "$tool" >/dev/null || { echo "Missing $tool. Run with --packages." >&2; exit 1; }
done
python3 -Es tide.py install "${activate[@]}" "${shell[@]}"

if ((collections)); then python3 -Es collections_sync.py; fi
