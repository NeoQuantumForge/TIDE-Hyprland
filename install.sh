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
  brightnessctl cava fastfetch xdg-utils procps-ng dbus glib2 libseccomp
)
review=0
fetch=0
extras=0
collections=0
activate=()
shell=()
host=$(sed -n 's/^ID=//p' /etc/os-release | tr -d "\"'")
target=$host
while (( $# )); do
    flag=$1
    shift
    case "$flag" in
        --distro) target=${1:?Specify a distribution}; shift ;;
        --shell) shell=(--shell); packages+=(quickshell rust qt6-shadertools gcc) ;;
        --extras) extras=1 ;;
        --collections) collections=1 ;;
        --packages) fetch=1 ;;
        --activate) activate=(--activate) ;;
        --list) review=1 ;;
        *) echo "Usage: bash install.sh [--distro ID] [--shell] [--packages] [--extras] [--collections] [--activate] [--list]" >&2; exit 2 ;;
    esac
done
if ((extras)); then packages+=(wf-recorder tesseract tesseract-data-eng libpulse); fi
plan=("${shell[@]}")
if ((extras)); then plan+=(--extras); fi
case "$target" in
    arch|cachyos|endeavouros|garuda) manager=pacman ;;
    ubuntu|debian|fedora) manager=other ;;
    *) echo "Unsupported distribution: $target" >&2; exit 2 ;;
esac
if ((review)) && [[ $manager == other ]]; then
    exec /usr/bin/python3 -Es platforms.py "$target" --list "${plan[@]}"
fi
if ((review)); then printf '%s\n' "${packages[@]}"; exit 0; fi
if ((EUID==0)); then echo "Use a normal user. Only package installation requires sudo." >&2;exit 1;fi
if [[ $target != "$host" ]];then echo "--distro is for preview only. Host is $host." >&2;exit 1;fi
if [[ "${XDG_CONFIG_HOME:-$HOME/.config}" != "$HOME/.config" ]];then
    echo "TIDE expects the default XDG config directory." >&2;exit 1
fi
if ((extras)); then
    if ((!fetch)); then echo "Use --packages with --extras to install optional tools." >&2; exit 2; fi
fi
if ((fetch)); then
    if [[ $manager == pacman ]]; then
        sudo pacman -Syu --needed "${packages[@]}"
    else
        /usr/bin/python3 -Es platforms.py "$target" --packages "${plan[@]}"
    fi
fi
/usr/bin/python3 -Es platforms.py "$target" --check "${plan[@]}"
/usr/bin/python3 -Es tide.py install "${activate[@]}" "${shell[@]}"
if ((collections)); then /usr/bin/python3 -Es collections_sync.py; fi
