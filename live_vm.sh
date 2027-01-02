#!/usr/bin/env bash
# Run from the repo root. Supply one verified ISO as the second argument.
set -euo pipefail
firmware=$1
iso=$(realpath "$2")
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
xvfb-run -a -s '-screen 0 1600x1000x24 +extension GLX' \
  qemu-system-x86_64 "${accel[@]}" -machine q35 "${fw[@]}" \
  -m 5120 -smp 2 -vga none -device virtio-vga-gl,xres=1280,yres=800 -display gtk,gl=on \
  -device intel-hda -audiodev none,id=nullaudio -device hda-duplex,audiodev=nullaudio \
  -nic none -smbios type=1,product=TIDE-QA -serial file:boot.log \
  -monitor unix:monitor,server=on,wait=off -cdrom "$iso" -boot d -no-reboot &
pid=$!
console() {
    python3 - "$1" <<'PY'
import socket, sys, time
with socket.socket(socket.AF_UNIX) as s:
    s.connect("monitor")
    s.sendall((sys.argv[1]+"\n").encode())
    time.sleep(0.7)
PY
}
trap 'console quit || true; kill "$pid" 2>/dev/null || true' EXIT
touch boot.log
for i in {1..190}; do
    if [[ ! -f unlock.sent ]] && grep -aq TIDE_LOCK_ACTIVE boot.log; then
        touch unlock.sent
        # Enter the disposable live account password inside this isolated VM.
        for key in t i d e ret; do console "sendkey $key"; done
    fi
    if grep -aqE 'TIDE_PROBE_DONE|TIDE_PROBE_FAILED' boot.log; then break; fi
    kill -0 "$pid" || break
    if ((i%12 == 0)); then
        echo "$((i*5)) seconds elapsed"
        tail -c 450 boot.log | tr -cd '\12\15\40-\176'
    fi
    sleep 5
done
console "screendump $scratch/result.ppm" || true
if [[ -f result.ppm ]]; then
    /usr/bin/python3 -c 'from PIL import Image; Image.open("result.ppm").save("result.png")'
    cp result.png "$OLDPWD/$firmware.png"
fi
tail -c 7500 boot.log | tr -cd '\12\15\40-\176'
grep -aq "TIDE_BOOT_$firmware" boot.log
grep -aq TIDE_READY boot.log
grep -aq TIDE_DESKTOP_OK boot.log
grep -aq TIDE_PROBE_DONE boot.log
if grep -aq INCOMPLETE boot.log; then echo "::warning::One or more auxiliary checks were incomplete. Inspect the log."; fi
