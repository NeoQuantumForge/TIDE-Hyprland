# TIDE 4.0 validation

## Automated checks

| Check | Observed locally |
|---|---|
| `bash -n install.sh` and `ruff check --select F *.py` | Passed |
| `python3 test_tide.py` | 56 passed, including 16 profile generations, configuration parsing, upgrades, rollback, wallpapers, Canvas and controls |
| `python3 test_v3.py` | 21 passed, including ten looks, profile validation, widget rendering, persistence, separate covers, monitor fallback, overview filtering, audio decoding, seek and spectrum |
| `python3 test_afterhours.py` | 23 passed, including v3 profile imports, all five lock configurations, mode reversal, paired-window Lua parsing, Task View, opt-in storage, retention and player animation |
| `TIDE_TEST_SHELL=1 python3 test_harbor.py` | 11 passed, including an isolated install, component rendering, tab clicks, media state, privacy and panel fallback |
| `rustc --edition 2021 --test services/pulse.rs` | 4 passed. Also sampled live Linux CPU, memory and network counters |
| Qt Shader Baker | Built aurora.frag.qsb. GPU rendering remains unverified |
| CAVA 1.0.0 with PCM test input | Received 64-band numeric frames with varying levels using FIFO input. The harness required manual termination. System audio capture was unavailable. |

Tests used an isolated Debian workspace with Arch Hyprland 0.57.2 and Rofi 2.1.2 parsers, Qt for Python 6.12.1 offscreen and the FFmpeg media backend. The workspace had no sound output, GPU or live Wayland session. No audio files are included. The Arch workflow runs independently. The 115 passing tests are local results. Task View uses sample clients in the screenshots and tests. The media privacy tests simulate VLC metadata. The player demo captures the Qt widgets with a local test signal and contains no audio. Lock checks cover generated configuration structure and Studio previews. Native Hyprlock could not connect to a Wayland session here.

An offscreen Quickshell 0.3.2 harness loaded the data processes and Qt Quick components with a fixture feed and the live Rust reader. Qt reported a 6.12.0 / 6.12.1 build mismatch. The workspace blocked local socket listeners and lacked a PanelWindow display backend. Full panel placement, compositor IPC, native drawing and session recovery remain live checks. Harbor screenshots use the actual components, bundled Coast artwork, example apps and media metadata, and a local Rust sample.

## Live session checklist

- [ ] From Waybar, enable Harbor. Check top and bottom placement, tray requirements, scaling and display changes. Check the Today, Spaces and Settings pages and verify that returning to Waybar leaves only one panel.
- [ ] Verify player controls against a local playlist and an MPRIS source independently. Test privacy mode, animation-off and GPU light. Verify graceful Waybar fallback on a stopped shell.

Use a spare Arch user and back up configurations before installation. Record versions, scaling, output names and pass/fail results. Leave untested items open.

- [ ] Review `bash install.sh --list`, run the install from a TTY, log in, run `~/.local/bin/tide doctor` and `hyprctl configerrors`. Check a second install and restore.
- [ ] Confirm the clean personal panel and no new auto-started music or widgets. Test each new shortcut after opt-in and check an existing personal key collision.
- [ ] Play local audio through speakers, headphones and Bluetooth. Seek, switch tracks, change output, test sleep and test a desktop player via MPRIS. Confirm CAVA follows actual system audio.
- [ ] Pin one borderless playlist picture for login and one temporary cover. Move and resize both across mixed-scale displays. Log out, log in and check only the first returns. Unplug a monitor and repeat.
- [ ] Test overview search, thumbnails, privacy mode, drag and drop, and panel rearrangement. Check weather and public contributions only with consent.
- [ ] Test both horizontal directions from workspace 2, Task View on two monitors, a 75/25 pair with application minimum sizes and a return to tiling.
- [ ] Test Cinema and Gaming, critical notifications, locked idle timing and restoration of a custom layout. Check that changing modes leaves active playback running.
- [ ] Verify no history is written initially. Enable VLC only, play a local file, minimize the window, pause, switch titles, activate privacy mode and clear the list. Verify deletion on disk.
- [ ] Test lock, unlock, idle, suspend/resume, screenshot controls, capture/recording, device routing and network service behavior on hardware.
