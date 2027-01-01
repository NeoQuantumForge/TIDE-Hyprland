# TIDE 3.0 validation

## Automated checks

| Check | Observed locally |
|---|---|
| `bash -n install.sh` and `ruff check --select F *.py` | Passed |
| `python3 test_tide.py` | 56 passed, including 16 profile generations, configuration parsing, upgrades, rollback, wallpapers, Canvas and controls |
| `python3 test_v3.py` | 21 passed, including ten looks, profile validation, widget rendering, persistence, separate covers, monitor fallback, overview filtering, audio decoding, seek and spectrum |
| CAVA 1.0.0 with PCM test input | Received 64-band numeric frames with varying levels using FIFO input. The harness required manual termination. System audio capture was unavailable. |

Tests used an isolated Debian workspace with Arch Hyprland 0.57.2 and Rofi 2.1.2 parsers, Qt for Python 6.12.1 offscreen and the FFmpeg media backend. The workspace had no sound output, GPU or live Wayland session. No audio files are included. The Arch workflow runs independently.

## Live session checklist

Use a spare Arch user and back up configurations before installation. Record versions, scaling, output names and pass/fail results. Leave untested items open.

- [ ] Review `bash install.sh --list`, run the install from a TTY, log in, run `~/.local/bin/tide doctor` and `hyprctl configerrors`. Check a second install and restore.
- [ ] Confirm the clean personal panel and no new auto-started music or widgets. Test each new shortcut after opt-in and check an existing personal key collision.
- [ ] Play local audio through speakers, headphones and Bluetooth. Seek, switch tracks, change output, test sleep and test a desktop player via MPRIS. Confirm CAVA follows actual system audio.
- [ ] Pin one borderless playlist picture for login and one temporary cover. Move and resize both across mixed-scale displays. Log out, log in and check only the first returns. Unplug a monitor and repeat.
- [ ] Test overview search, thumbnails, privacy mode, drag and drop, and panel rearrangement. Check weather and public contributions only with consent.
- [ ] Test lock, unlock, idle, suspend/resume, screenshot controls, capture/recording, device routing and network service behavior on hardware.
