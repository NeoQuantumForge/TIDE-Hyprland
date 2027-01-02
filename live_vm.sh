#!/usr/bin/env bash
# Only fresh ephemeral disks. Never attach or pass through a host block device.
set -euo pipefail
firmware=$1
iso=$(realpath "$2")
here=$PWD
scratch=$(mktemp -d)
cd "$scratch"
fw=()
case "$firmware" in
    UEFI)
        cp /usr/share/OVMF/OVMF_VARS_4M.fd vars.fd
        fw=(-drive if=pflash,format=raw,unit=0,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd
            -drive if=pflash,format=raw,unit=1,file=vars.fd)
        ;;
    BIOS) fw=(-bios /usr/share/seabios/bios-256k.bin) ;;
    *) exit 2 ;;
esac
accel=(-accel tcg -cpu max)
if [[ -r /dev/kvm && -w /dev/kvm ]]; then accel=(-accel kvm -cpu host); fi
echo "Firmware $firmware with ${accel[*]} in $scratch"
export LIBGL_ALWAYS_SOFTWARE=1 GDK_BACKEND=x11
qemu-img create -f qcow2 disk.qcow2 40G
# Refuse to accidentally reuse a previous target or an untrusted image path.
test -f "$iso" && test -f disk.qcow2
drive=(-drive file=disk.qcow2,if=none,format=qcow2,id=systemdisk -device virtio-blk-pci,drive=systemdisk,serial=TIDEQA)
target=vda
account=qastudent
if [[ ${3:-} == appliance ]]; then
    [[ $firmware == BIOS ]]
    drive=(-drive file=disk.qcow2,format=qcow2,if=none,id=rootdisk -device ide-hd,drive=rootdisk,bus=ide.0,serial=TIDEQA)
    target=sda
    account=aurelian
fi
launch() {
    # Some hosted runners recreate /dev/kvm after the final VM exits.
    # Restore only the same runner user's access before the next boot.
    if [[ "${accel[1]}" == kvm && ${GITHUB_ACTIONS:-} == true ]]; then
        sudo udevadm settle
        sudo setfacl -m "u:$(id -un):rw" /dev/kvm
        [[ -r /dev/kvm && -w /dev/kvm ]]
    fi
    rm -f monitor
    : > boot.log
    xvfb-run -a -s '-screen 0 1600x1000x24 +extension GLX' \
      bash -c 'printf "%s\n" "$DISPLAY" "$XAUTHORITY" >display; exec "$@"' _ \
      qemu-system-x86_64 "${accel[@]}" -machine q35 "${fw[@]}" \
      -m 5120 -smp 2 -vga none -device virtio-vga-gl,xres=1280,yres=800 -display gtk,gl=on \
      -device intel-hda -audiodev none,id=nullaudio -device hda-duplex,audiodev=nullaudio \
      -nic none -serial file:boot.log -qmp unix:monitor,server=on,wait=off \
      "${drive[@]}" -no-reboot "$@" &
    pid=$!
    sleep 2
    kill -0 "$pid"
}
console() {
    python3 - "$@" <<'PY'
import json, socket, sys, time
with socket.socket(socket.AF_UNIX) as s:
    s.settimeout(12)
    s.connect("monitor")
    inp=s.makefile('rb')
    assert "QMP" in json.loads(inp.readline())
    def qmp(cmd, **args):
        s.sendall(json.dumps({"execute":cmd,"arguments":args}).encode()+b"\n")
        while True:
            r=json.loads(inp.readline())
            if "error" in r: raise RuntimeError(r["error"])
            if "return" in r: return r["return"]
    qmp("qmp_capabilities")
    def command(line,wait=.4):
        if line.startswith("screendump "):
            qmp("screendump", filename=line.split(" ",1)[1])
        elif line=="quit":
            qmp("quit")
        else:
            msg=qmp("human-monitor-command",**{"command-line":line})
            if msg: raise RuntimeError(msg)
        time.sleep(wait)
    keys={" ":"spc","/":"slash","|":"shift-backslash","-":"minus",".":"dot","_":"shift-minus","S":"shift-s","&":"shift-7",":":"shift-semicolon",";":"semicolon","=":"equal","!":"shift-1"}
    for arg in sys.argv[1:]:
        if arg.startswith("type:"):
            for c in arg[5:]:
                command("sendkey "+keys.get(c,c)+" 45",.11)
        elif arg.startswith("key:"): command("sendkey "+arg[4:]+" 70",.5)
        else:command(arg)
PY
}
screen() {
    # A GL scanout may have no QMP surface. Capture the isolated X server.
    [[ -s display ]] || return 0
    DISPLAY=$(head -1 display) XAUTHORITY=$(tail -1 display) /usr/bin/python3 -c 'from PIL import ImageGrab; ImageGrab.grab().save("result.png")' || console "screendump $scratch/result.png" || return 0
    cp result.png "$here/$firmware.png"
    tesseract result.png stdout 2>/dev/null | tail -20 || true
}
stop() {
    console quit 2>/dev/null || true
    wait "$pid" || true
}
cleanup() {
    tail -c 5000 boot.log | tr -cd '\12\15\40-\176'
    screen || true
    stop
}
trap cleanup EXIT
expect() {
    local pattern=$1
    for ((i=0;i<${2:-60};i++)); do
        if grep -aqE "$pattern" boot.log;then echo "Found $pattern";return 0;fi
        if grep -aqE 'TIDE_PROBE_FAILED|INCOMPLETE|TIDE_SETUP (ERROR|FAILED|-1)' boot.log; then break; fi
        kill -0 "$pid" || break
        if ((i%45 == 44)); then screen; fi
        if ((i%20 == 19)); then tail -c 440 boot.log | tr -cd '\12\15\40-\176'; fi
        sleep 2
    done
    echo "Missing $pattern"; return 1
}
if [[ $firmware == UEFI ]]; then
    echo 'Testing directly written, read-only USB installation media'
    launch -smbios type=1,product=TIDE-QA -device qemu-xhci,id=xhci \
        -drive "file=$iso,if=none,id=installer,readonly=on,format=raw" \
        -device usb-storage,bus=xhci.0,drive=installer,removable=on,bootindex=1
else
    launch -smbios type=1,product=TIDE-QA -drive "file=$iso,if=none,id=installer,media=cdrom,readonly=on,format=raw" -device ide-cd,drive=installer,bus=ide.1 -boot d
fi
expect TIDE_LOCK_ACTIVE 145
console type:tide key:ret
expect 'TIDE_SETUP 0'
for item in "TIDE_BOOT_$firmware" TIDE_READY TIDE_DESKTOP_OK TIDE_PROBE_DONE; do grep -aq "$item" boot.log; done
if grep -aq INCOMPLETE boot.log; then exit 1;fi
tail -c 1700 boot.log | tr -cd '\12\15\40-\176'
sleep 3
screen
console key:ret
expect 'TIDE_SETUP 1$|TIDE_SETUP 1[[:space:]]' 12
console key:down key:ret
expect 'TIDE_SETUP 2' 12
console "type:$account" key:tab key:tab type:tidepublic1234 key:tab type:tidepublic1234 key:ret
expect 'TIDE_SETUP 3' 12
console key:spc key:tab "type:erase $target"
screen
console key:ret
expect 'TIDE_SETUP DONE' 380
tail -c 1200 boot.log | tr -cd '\12\15\40-\176'
stop
trap - EXIT
if [[ $target == sda ]]; then
    bash "$here/appliance.sh" "$here/appliance"
fi
trap cleanup EXIT
# A second process with only the installed disk, no ISO or QA DMI.
if [[ $firmware == UEFI ]]; then
    # Select the installed disk in the firmware boot order. OVMF otherwise
    # puts its internal shell ahead of the generic removable-media path.
    drive[3]+=",bootindex=1"
    launch
else
    launch -boot c
fi
if [[ $target == sda ]]; then
    for n in {1..17}; do
        sleep 4
        screen
        if tesseract result.png stdout 2>/dev/null | grep -Eqi 'password|aurelian'; then break; fi
    done
    sleep 2
    console type:freshwelcome5487 key:ret
    sleep 1
    console type:freshwelcome5487 key:ret
    sleep 6
    password=freshwelcome5487
else
    sleep 55
    password=tidepublic1234
fi
screen
console "type:$account" key:ret
sleep 2
console "type:$password" key:ret
sleep 35
screen
console key:meta_l-ret
sleep 5
console 'type:sudo -v' key:ret
sleep 2
console "type:$password" key:ret
sleep 2
console 'type:tide doctor | sudo -n tee /dev/ttyS0' key:ret
expect 'Configured desktop service processes present' 20
expect 'Theme: Lagoon' 3
console 'type:findmnt -n -o source / | sudo -n tee /dev/ttyS0' key:ret
expect "/dev/${target}3" 8
console 'type:test ! -e /opt/tide && test ! -e /home/tide && test ! -e /etc/sudoers.d/tide-live && whoami | sudo -n tee /dev/ttyS0' key:ret
expect "$account" 10
console 'type:exit' key:ret
sleep 2
echo "PASS $firmware installed root, manual login, administrator, Hyprland, Aurelian and desktop services without the ISO"
