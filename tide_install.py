"""TIDE's live-only installer. The UI never runs as root."""

import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess as sp
import sys
import tempfile
import uuid
import zoneinfo

GiB = 1 << 30
MEDIA = Path("/run/archiso/bootmnt/arch/x86_64")
SOURCE = MEDIA / "airootfs.sfs"
DEVICE = r"(?:sd[a-z]+|vd[a-z]+|xvd[a-z]+|nvme\d+n\d+|mmcblk\d+)"
UEFI = Path("/sys/firmware/efi").is_dir()

FIELDS = "NAME,TYPE,MAJ:MIN,MODEL,SERIAL,WWN,SIZE,RO,RM,TRAN,MOUNTPOINTS"
ENV = dict(PATH="/usr/bin", HOME="/root", LANG="C.UTF-8", LC_ALL="C.UTF-8")


def need(condition, message):
    if not condition:
        raise ValueError(message)


def run(*args, data="", timeout=300):
    p = sp.run(
        args,
        input=data,
        text=True,
        stdout=sp.PIPE,
        stderr=sp.STDOUT,
        env=ENV,
        timeout=timeout,
        errors="replace",
        cwd="/",
    )
    if p.returncode:
        raise RuntimeError(f"{args[0]} failed ({p.returncode})\n{p.stdout[-1100:]}")
    return p.stdout.strip()


def flatten(node):
    yield node
    for child in node.get("children", []):
        yield from flatten(child)


def candidate(node, swaps):
    if node["type"] != "disk" or not re.fullmatch(DEVICE, node["name"]):
        return False
    if (
        node["ro"]
        or node["rm"]
        or node["tran"] in ("usb", "iscsi", "fc")
        or node["size"] < 32 * GiB
    ):
        return False
    return all(
        d["type"] in ("disk", "part")
        and not d["ro"]
        and not any(d["mountpoints"] or [])
        and "/dev/" + d["name"] not in swaps
        for d in flatten(node)
    )


def disks():
    swaps = {
        line.split()[0] for line in Path("/proc/swaps").read_text().splitlines()[1:]
    }
    devices = json.loads(run("lsblk", "-bJ", "-o", FIELDS))["blockdevices"]
    found = []
    for d in devices:
        if not candidate(d, swaps):
            continue
        try:
            block = Path("/sys/block") / d["name"]
            if any(
                any((Path("/sys/class/block") / n["name"] / "holders").iterdir())
                for n in flatten(d)
            ):
                continue
            if "/usb" in str(block.resolve()):
                continue
            seq = int((block / "diskseq").read_text())
            dev = Path("/dev") / d["name"]
            need(dev.is_block_device(), "Expected block device")
            found.append(
                dict(
                    path=str(dev),
                    seq=seq,
                    number=d["maj:min"],
                    size=d["size"],
                    model=(d["model"] or "Disk").strip(),
                    serial=d["serial"] or d["wwn"] or "",
                    partitions=[
                        (n["name"] + " · " + str(round(n["size"] / GiB, 2)) + " GiB")
                        for n in d.get("children", [])
                    ],
                )
            )
        except (FileNotFoundError, PermissionError):
            continue
    return found


def phrase(disk):
    return "erase " + Path(disk["path"]).name


def validate_account(name, host, password, zone):
    need(
        isinstance(name, str)
        and re.fullmatch(r"[a-z][a-z0-9_]{0,30}", name)
        and name
        not in {
            "root",
            "tide",
            "nobody",
            "admin",
            "daemon",
            "bin",
            "sys",
            "wheel",
            "users",
        }
        and not any(
            row.split(":")[0] == name
            for file in ("passwd", "group")
            for row in Path("/etc", file).read_text().splitlines()
        ),
        "Choose an unused lowercase username starting with a letter. The live account is reserved.",
    )
    need(
        isinstance(host, str)
        and re.fullmatch(r"[a-z][a-z0-9-]{0,61}[a-z0-9]|[a-z]", host),
        "Use a lowercase computer name with letters, digits or internal hyphens.",
    )
    need(
        isinstance(password, str)
        and 12 <= len(password) <= 128
        and password.isprintable()
        and password.isascii()
        and password.strip() == password
        and ":" not in password,
        "Use 12–128 printable US keyboard characters without colons or outer spaces.",
    )
    need(
        isinstance(zone, str)
        and zone in zoneinfo.available_timezones()
        and (Path("/usr/share/zoneinfo") / zone)
        .resolve()
        .is_relative_to("/usr/share/zoneinfo"),
        "Select a valid time zone.",
    )


def validate(req, choices):
    validate_account(req["user"], req["host"], req["password"], req["zone"])
    d = req["disk"]
    need(
        d in choices and req["ack"] is True and req["confirm"] == phrase(d),
        "Disk changed, is in use, or erasure was not confirmed. Refresh and review the disk.",
    )
    return d["path"]


def step(percent, label):
    print(json.dumps([percent, label]), flush=True)


def partition(path):
    # GPT with a separate BIOS boot area and an ESP. Leave the rest for ext4.
    layout = "label: gpt\nsize=2MiB, type=21686148-6449-6E6F-744E-656564454649\nsize=1GiB, type=U\ntype=L\n"
    run(
        "sfdisk",
        "--lock=yes",
        "--wipe",
        "always",
        "--wipe-partitions",
        "always",
        path,
        data=layout,
    )
    run("udevadm", "settle", "--timeout=30")
    parts = [path + ("p" if path[-1].isdigit() else "") + str(i) for i in [2, 3]]
    for part in parts:
        need(
            Path(part).is_block_device()
            and run("lsblk", "-ndo", "PKNAME", part) == Path(path).name,
            "Could not confirm partition ownership.",
        )
    return parts


def configure(root, path, req, root_id, esp_id):
    def ch(*args, **kw):
        return run("arch-chroot", "-r", str(root), *args, **kw)

    def write(file, body, mode=0o644):
        target = root / file
        need(
            target.resolve().is_relative_to(root) and not target.is_symlink(),
            "Unexpected link in target",
        )
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_text(body)
        target.chmod(mode)

    user = req["user"]
    etc = root / "etc"
    for file in (
        "systemd/system/getty@tty1.service.d/autologin.conf",
        "systemd/system/sshd.service",
        "systemd/system/serial-getty@ttyS0.service",
        "systemd/system/systemd-firstboot.service",
        "systemd/system/sshd.socket",
        "systemd/system/systemd-networkd.service",
        "systemd/system/systemd-networkd.socket",
        "systemd/system/iwd.service",
        "systemd/system/tide-check.service",
        "systemd/system/multi-user.target.wants/tide-check.service",
        "mkinitcpio.conf.d/archiso.conf",
        "systemd/system-generators/systemd-gpt-auto-generator",
        "systemd/logind.conf.d/do-not-suspend.conf",
        "machine-id",
        "resolv.conf",
        "localtime",
    ):
        (etc / file).unlink(missing_ok=True)
    (root / "version").unlink(missing_ok=True)
    osrel = root / "usr/lib/os-release"
    if osrel.is_file():
        write(
            "usr/lib/os-release",
            "".join(
                l
                for l in osrel.read_text().splitlines(keepends=True)
                if not l.startswith(("IMAGE_ID=", "IMAGE_VERSION="))
            ),
        )
    write("etc/skel/.bash_profile", "[ -f ~/.bashrc ] && . ~/.bashrc\n")
    write(
        "etc/fstab",
        f"UUID={root_id} / ext4 defaults 0 1\nUUID={esp_id} /efi vfat umask=0077 0 2\n",
    )
    write("etc/hostname", req["host"] + "\n")
    write(
        "etc/hosts",
        "127.0.0.1 localhost\n::1 localhost\n127.0.1.1 "
        + req["host"]
        + ".localdomain "
        + req["host"]
        + "\n",
    )
    write("etc/resolv.conf", "")
    (etc / "localtime").symlink_to("/usr/share/zoneinfo/" + req["zone"])
    write("etc/locale.conf", "LANG=en_US.UTF-8\n")
    write("etc/vconsole.conf", "KEYMAP=us\n")
    locales = etc / "locale.gen"
    write(
        "etc/locale.gen",
        locales.read_text().replace("#en_US.UTF-8 UTF-8", "en_US.UTF-8 UTF-8"),
    )
    write(
        "etc/pacman.d/mirrorlist",
        "Server = https://geo.mirror.pkgbuild.com/$repo/os/$arch\n",
    )
    write("etc/sudoers.d/10-tide-admin", "%wheel ALL=(ALL:ALL) ALL\n", 0o440)
    ch("passwd", "-l", "root")
    ch("visudo", "-c")
    ch("useradd", "-m", "-U", "-G", "wheel", "-s", "/bin/bash", user)
    ch("chpasswd", data=user + ":" + req["password"] + "\n")
    ch("locale-gen")
    ch("systemd-machine-id-setup")
    ch(
        "systemctl",
        "enable",
        "NetworkManager.service",
        "bluetooth.service",
        "systemd-timesyncd.service",
    )
    step(63, "Initializing the Arch package keyring")
    ch("pacman-key", "--init")
    ch("pacman-key", "--populate", "archlinux")
    step(72, "Preparing the Linux kernel and hardware drivers")
    kernels = list((root / "usr/lib/modules").glob("*/vmlinuz"))
    need(len(kernels) == 1, "Expected one Arch kernel.")
    shutil.copyfile(kernels[0], root / "boot/vmlinuz-linux")
    ch("mkinitcpio", "-P")
    need(
        (root / "boot/initramfs-linux.img").stat().st_size > 1000000,
        "Missing initramfs",
    )
    step(83, "Installing the bootloader on the selected disk")
    if UEFI:
        ch(
            "grub-install",
            "--target=x86_64-efi",
            "--efi-directory=/efi",
            "--removable",
            "--no-nvram",
            "--recheck",
        )
        need((root / "efi/EFI/BOOT/BOOTX64.EFI").is_file(), "Missing EFI loader")
    else:
        ch("grub-install", "--target=i386-pc", "--recheck", path)
    ch("grub-mkconfig", "-o", "/boot/grub/grub.cfg")
    cfg = (root / "boot/grub/grub.cfg").read_text()
    need(
        "vmlinuz-linux" in cfg and "initramfs-linux.img" in cfg and root_id in cfg,
        "Incomplete GRUB configuration",
    )
    step(92, "Setting up Aurelian, Coast and Waybar")
    home = Path("home") / user
    # Hyprland's parser needs a private runtime even before pam_systemd
    # creates the first real login session. Never borrow the live user's.
    with tempfile.TemporaryDirectory(dir=root / home, prefix=".tide-runtime-") as tmp:
        runtime = "/" + str(Path(tmp).relative_to(root))
        ch("chown", f"{user}:{user}", runtime)
        ch(
            "runuser",
            "-u",
            user,
            "--",
            "env",
            "-i",
            f"HOME=/home/{user}",
            f"USER={user}",
            f"LOGNAME={user}",
            f"XDG_RUNTIME_DIR={runtime}",
            "LANG=en_US.UTF-8",
            "PATH=/usr/bin",
            "/usr/bin/python3",
            "-EsB",
            "/opt/tide/tide.py",
            "install",
        )
    need((root / home / ".config/hypr/hyprland.lua").is_file(), "Desktop setup failed")
    write(
        home / ".bash_profile",
        """[ -f ~/.bashrc ] && . ~/.bashrc
export PATH="$HOME/.local/bin:$PATH"
if [[ "$(tty)" == /dev/tty1 && -z "$WAYLAND_DISPLAY" ]]; then
    start-hyprland
fi
""",
    )
    ch("chown", f"{user}:{user}", f"/home/{user}/.bash_profile")
    shutil.rmtree(root / "opt/tide")
    (root / "usr/share/applications/tide-install.desktop").unlink(missing_ok=True)
    need(
        not (root / "home/tide").exists()
        and not any(
            line.startswith("tide:")
            for line in (etc / "passwd").read_text().splitlines()
        ),
        "Live account present",
    )


def install(req):
    need(
        os.geteuid() == 0 and SOURCE.is_file() and Path("/run/tide-live").is_file(),
        "Only available on the TIDE live ISO.",
    )
    with open("/run/tide-install.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        perform(req)


def perform(req):
    path = validate(req, disks())
    step(3, "Checking the live image before touching the disk")
    with SOURCE.open("rb") as f:
        digest = hashlib.file_digest(f, "sha512").hexdigest()
    need(
        digest == (MEDIA / "airootfs.sha512").read_text().split()[0],
        "Damaged installation media. No disk changes made.",
    )
    for name in (
        "unsquashfs",
        "arch-chroot",
        "sfdisk",
        "mkfs.ext4",
        "mkfs.fat",
        "grub-install",
        "mkinitcpio",
        "pacman-key",
        "visudo",
    ):
        need(shutil.which(name, path="/usr/bin"), "Missing tool " + name)
    need(
        run("findmnt", "-n", "-o", "FSTYPE", "--mountpoint", "/run/archiso/bootmnt")
        in ("iso9660", "udf"),
        "Use a directly written TIDE USB or virtual DVD.",
    )
    run("udevadm", "settle")
    validate(req, disks())
    with open(path, "rb", buffering=0) as held:
        dev = os.fstat(held.fileno())
        need(
            stat.S_ISBLK(dev.st_mode)
            and f"{os.major(dev.st_rdev)}:{os.minor(dev.st_rdev)}"
            == req["disk"]["number"],
            "Disk changed",
        )
        step(14, "Writing a new GPT partition table")
        esp, part = partition(path)
        need(
            int((Path("/sys/block") / Path(path).name / "diskseq").read_text())
            == req["disk"]["seq"],
            "Disk changed",
        )
        step(20, "Creating EFI and Linux filesystems")
        run("mkfs.fat", "-F", "32", esp)
        root_id = str(uuid.uuid4())
        run("mkfs.ext4", "-q", "-U", root_id, part)
        run("udevadm", "settle")
        esp_id = run("blkid", "-p", "-s", "UUID", "-o", "value", esp)
        need(
            re.fullmatch(r"[A-Fa-f0-9]{4}-[A-Fa-f0-9]{4}", esp_id),
            "Unexpected EFI filesystem ID",
        )
        mount = tempfile.mkdtemp(dir="/run", prefix="tide-target-")
        if mount:
            root = Path(mount)
            run("mount", part, mount)
            try:
                step(30, "Extracting Arch Linux from the verified image")
                run(
                    "unsquashfs",
                    "-processors",
                    "2",
                    "-no-progress",
                    "-f",
                    "-d",
                    mount,
                    SOURCE,
                    timeout=1200,
                )
                (root / "efi").mkdir(exist_ok=True)
                run("mount", "-o", "umask=0077", esp, root / "efi")
                try:
                    step(55, "Creating the user and configuring the system")
                    configure(root, path, req, root_id, esp_id)
                    step(98, "Syncing the installed system")
                    run("sync", "-f", mount)
                finally:
                    run("umount", root / "efi")
            finally:
                run("umount", mount)
                root.rmdir()
    step(100, "Installation complete")


if __name__ == "__main__":
    try:
        need(
            sys.argv[1:] == ["--install"],
            "Open Install TIDE from the application launcher.",
        )
        install(json.loads(sys.stdin.buffer.readline(8192)))
    except Exception as exc:
        step(-1, str(exc)[:1300])
        sys.exit(1)
