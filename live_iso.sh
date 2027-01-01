#!/usr/bin/env bash
# Assemble only the runtime manifest from a reviewed checkout.
set -euo pipefail
src=$(cd -- "$(dirname -- "$0")" && pwd)
releng=/usr/share/archiso/configs/releng

additions() {
    bash "$src/install.sh" --distro arch --list
    echo mesa
}

prepare() {
    local profile=$1 template=$2 fs units
    test -f "$template/profiledef.sh"
    test -f "$template/packages.x86_64"
    mkdir -m 755 -- "$profile"
    cp -a -- "$template/." "$profile/"
    fs="$profile/airootfs"
    units="$fs/etc/systemd/system"
    { cat "$template/packages.x86_64"; echo; additions; } | LC_ALL=C sort -u > "$profile/packages.x86_64"
    cat >> "$profile/profiledef.sh" <<'PROFILE'

iso_name="tide-horizon"
iso_application="TIDE 5.0 Horizon live desktop"
iso_publisher="TIDE <https://github.com/NeoQuantumForge/TIDE-Hyprland>"
airootfs_image_type="squashfs"
airootfs_image_tool_options=('-comp' 'zstd' '-Xcompression-level' '17' '-b' '1M')
PROFILE
    mkdir -p "$fs/opt/tide" "$fs/etc/skel" "$units/getty@tty1.service.d" "$units/multi-user.target.wants"
    (cd "$src"; /usr/bin/python3 -EsB - "$fs/opt/tide" <<'PY'
from pathlib import Path
import shutil, sys
import tide
for name in set(tide.ASSETS) | {"install.sh", "live_probe.py"}:
    origin = Path(name)
    if not origin.resolve().is_relative_to(Path.cwd()) or origin.is_symlink():
        raise ValueError(name)
    target = Path(sys.argv[1]) / origin
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(origin, target)
PY
    )
    for service in sshd sshd.socket systemd-networkd systemd-networkd.socket iwd; do
        if [[ $service != *.socket ]]; then service+=.service; fi
        ln -sfn /dev/null "$units/$service"
    done
    ln -sfn /usr/lib/systemd/system/NetworkManager.service "$units/multi-user.target.wants/NetworkManager.service"
    cat > "$fs/opt/tide/live-user" <<'USER'
set -eu
passwd -l root
if ! id tide >/dev/null 2>&1; then
    useradd -m -s /bin/bash tide
    echo 'tide:tide' | chpasswd
    install -o tide -g tide -m 600 /opt/tide/login /home/tide/.bash_profile
fi
USER
    cat > "$units/getty@tty1.service.d/autologin.conf" <<'GETTY'
[Service]
ExecStartPre=+/usr/bin/bash /opt/tide/live-user
ExecStart=
ExecStart=-/usr/bin/agetty --autologin tide --noclear %I $TERM
GETTY
    cat > "$fs/etc/skel/.bash_profile" <<'LOGIN'
if [[ $(tty) == /dev/tty1 ]]; then
    export PATH="$HOME/.local/bin:$PATH"
    echo 'TIDE Horizon live session. Temporary user and password are both tide.'
    if [[ -x "$HOME/.local/bin/tide" ]] || /usr/bin/python3 -Es /opt/tide/tide.py install; then
        start-hyprland
    fi
    echo 'Run start-hyprland to retry, or systemctl poweroff to shut down.'
fi
LOGIN
    cp "$fs/etc/skel/.bash_profile" "$fs/opt/tide/login"
    # A serial smoke test can distinguish an ISO boot from a successful TIDE install.
    cat > "$units/tide-check.service" <<'SERVICE'
[Unit]
Description=Report live desktop initialization to serial console
ConditionPathExists=/dev/ttyS0
After=getty@tty1.service
[Service]
Type=oneshot
ExecStart=/usr/bin/bash /opt/tide/live-check
StandardOutput=tty
TTYPath=/dev/ttyS0
TimeoutStartSec=640
[Install]
WantedBy=multi-user.target
SERVICE
    cat > "$fs/opt/tide/live-check" <<'CHECK'
if [[ -d /sys/firmware/efi ]]; then echo TIDE_BOOT_UEFI; else echo TIDE_BOOT_BIOS; fi
for i in {1..150}; do
    if [[ -f /home/tide/.config/hypr/hyprland.lua && -x /home/tide/.local/bin/tide ]]; then
        echo TIDE_READY
        if [[ $(cat /sys/class/dmi/id/product_name 2>/dev/null) == TIDE-QA ]]; then
            uid=$(id -u tide)
            runuser -u tide -- env HOME=/home/tide PATH=/home/tide/.local/bin:/usr/bin \
                XDG_RUNTIME_DIR="/run/user/$uid" DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$uid/bus" \
                /usr/bin/python3 -uEs /opt/tide/live_probe.py 2>&1 || echo TIDE_PROBE_FAILED
        fi
        exit 0
    fi
    sleep 2
done
exit 1
CHECK
    ln -s ../tide-check.service "$units/multi-user.target.wants/tide-check.service"
}

case "${1:-}" in
    --plan) additions ;;
    --prepare) prepare "$2" "${3:-$releng}" ;;
    --build)
        ((EUID == 0)) || { echo 'mkarchiso requires root in an isolated build machine' >&2; exit 1; }
        command -v mkarchiso >/dev/null
        out=$(realpath -m -- "$2")
        mkdir -p -- "$out"
        work=$(mktemp -d /var/tmp/tide-build-XXXXXXXX)
        prepare "$work/profile" "$releng"
        mkarchiso -v -w "$work/work" -o "$out" "$work/profile"
        (cd "$out"; sha256sum tide-horizon-*.iso > SHA256SUMS)
        echo "Build workspace $work. Discard this build machine after use."
        ;;
    *) echo 'Usage: bash live_iso.sh --plan | --prepare NEW_DIR [RELENG] | --build OUTPUT_DIR' >&2; exit 2 ;;
esac
