# TIDE 5.0 Horizon validation

The local suite passed **153 tests**. All 16 Horizon and 14 distribution cases run as part of the Harbor suite. The settings, displays, panel options, Prism and widget gallery pictures were captured offscreen using real Qt widgets. Example output sizes are 1920 × 1080 and 2560 × 1440. No physical monitor was reconfigured.

| New checks | Local evidence |
|---|---|
| Migration and defaults | 4.1 settings preserved, Waybar retained, no new bindings, portable v3 and v5 profiles read |
| User interface | All 18 pages opened and captured without changing settings. Installer plan included selected extras and Harbor packages. |
| Displays and windows | Real Hyprland configuration parser accepted generated rules and gestures. Mock IPC exercised confirmation, rejection, expired watchdog and failed commit. Mock clients exercised space and zone geometry. |
| Music | Temporary and saved widgets handled separately. LRC offsets tested. FFmpeg joined two silent two-second WAVs and ffprobe measured four seconds without overlap and three seconds with a one-second fade. |
| Privacy and recovery | Live view blocked in privacy mode, checkpoint restoration with safety copy, invalid path rejection, bounded calculator grammar and panel validation |
| Shell | Mission Control loaded offscreen with a fixture guard. Harbor loaded with a PanelWindow stand-in, example state and the Rust sampler. The native PanelWindow backend was unavailable. |

### Distribution checks

The 153 local checks include 56 desktop, 21 widget, 23 playback and task, 49 Harbor, Horizon and distribution tests, and four Rust tests. The distribution suite validates all seven package plans, simulates APT and DNF, runs the real restricted workers, tests malformed catalog and archive handling, and exercises failed verification, replay refusal and recovery with simulated installers. It assembles the complete ISO overlay against a minimal releng fixture. The Marketplace picture is a real offscreen capture.

Use the [desktop run](https://github.com/NeoQuantumForge/TIDE-Hyprland/actions/workflows/horizon.yml) for hosted signing and container results and the [live ISO run](https://github.com/NeoQuantumForge/TIDE-Hyprland/actions/workflows/live.yml) for the actual image and QEMU check. These are separate from local results. Bare-metal installation on each distribution, physical monitor and GPU behavior and a real upgrade of a personal machine remain unverified.

### TIDE 5.0.0 release image

[Image build](https://github.com/NeoQuantumForge/TIDE-Hyprland/actions/runs/53234277523) · [UEFI guest](https://github.com/NeoQuantumForge/TIDE-Hyprland/actions/runs/53234277523/job/164856680899) · [BIOS guest](https://github.com/NeoQuantumForge/TIDE-Hyprland/actions/runs/53234277523/job/164856680954) · [Arch checks](https://github.com/NeoQuantumForge/TIDE-Hyprland/actions/runs/53234277518)

The live ISO was built at [5f4b8b2](https://github.com/NeoQuantumForge/TIDE-Hyprland/commit/5f4b8b2e8189bae07260fcce194262ee7b9bd686). The image is 2,070,642,688 bytes. Both QEMU/KVM guests used the same image with virtual graphics and audio, no network adapter and no target disk. The guest reported the active firmware from the presence of /sys/firmware/efi. Secure Boot was off.

The [v5.0.0 release](https://github.com/NeoQuantumForge/TIDE-Hyprland/releases/tag/v5.0.0) includes the ISO, SHA256SUMS and a Sigstore bundle. The [publisher](https://github.com/NeoQuantumForge/TIDE-Hyprland/actions/runs/53236066394) verified the [build attestation](https://github.com/NeoQuantumForge/TIDE-Hyprland/attestations/89967716), downloaded the three files without authentication and compared every byte. Only the publication workflow changed between the build commit and the [release tag](https://github.com/NeoQuantumForge/TIDE-Hyprland/compare/5f4b8b2e8189bae07260fcce194262ee7b9bd686...v5.0.0).

ISO SHA-256 · `fa9729c9e4bfc94230dc1c377d2304d350a7f50236e893b870819407d2c7a1e8`

| Test | SeaBIOS | OVMF UEFI |
|---|---|---|
| Live user, Lagoon palette, Coast wallpaper, Waybar and workspaces 1–5 | Pass | Pass |
| Hyprland IPC, active services, loaded bindings and configuration diagnostics | Pass | Pass |
| Switch to workspace 2 and back to 1 | Pass | Pass |
| Capture a rendered desktop with grim and map the Horizon window | Pass | Pass |
| Add and disconnect a second headless display | Pass | Pass |
| Discover a PipeWire sink and play a silent PCM file | Pass | Pass |
| NetworkManager active and SSH inactive | Pass | Pass |
| Start Hyprlock with TIDE settings and unlock through the VM keyboard | Pass | Pass |

Testing found that Hyprland could report a successful configuration as an array containing one empty string. Both reload and doctor now ignore blank messages while rejecting nonempty errors and malformed responses. The release also checks shortcut keys and modifier masks when the compositor only exposes Lua dispatcher identifiers. The VM-specific checks run only for the TIDE-QA virtual machine product name.

### Earlier preview results for [b501911](https://github.com/NeoQuantumForge/TIDE-Hyprland/commit/b5019117ea0c9550688562b2945c04f8064901c6)

| Run | Observed result |
|---|---|
| [Arch checks](https://github.com/NeoQuantumForge/TIDE-Hyprland/actions/runs/53202172671) | All 151 tests passed on the hosted Arch runner. |
| [Signed desktop](https://github.com/NeoQuantumForge/TIDE-Hyprland/actions/runs/53202172579) | Fedora, Debian trixie and Ubuntu 26.04 containers detected their host and emitted the expected package plans. The Arch checks passed again. The client verified the [desktop attestation](https://github.com/NeoQuantumForge/TIDE-Hyprland/attestations/89899265) and inspected the archive. |
| [Arch live image](https://github.com/NeoQuantumForge/TIDE-Hyprland/actions/runs/53202172546) | Built the x86_64 ISO and detected BIOS and UEFI boot entries. QEMU booted via BIOS with no network or target disk. Serial output reached TIDE_BOOT and TIDE_READY after first-login setup. Both the checksum and [ISO attestation](https://github.com/NeoQuantumForge/TIDE-Hyprland/attestations/89900707) passed. |

The older preview image, separate from the v5.0.0 release, has SHA-256 `dededd8b40820be435e8f0936a7cd12447dd4bd85536408a449a7704d0d9e48f`. This identifies the extracted ISO, not the GitHub artifact ZIP. Future rebuilds can differ. Use **Actions → Horizon live ISO → Run workflow** on main to rebuild after artifact expiry.

Two additional local upgrade exercises restored the original launcher, wallpaper and settings for Waybar and Harbor in temporary homes. These runs used a real source archive and installer with simulated GitHub calls and prerequisite checks. The hosted signature check ran separately. The first preview checked only startup. The release workflow adds separate firmware and graphical tests.

### Still requires a physical device or interactive session

- [ ] Verify sleep, idle lock, unlock, monitor docking, mixed DPI, VRR, mirror and rollback after closing the editor.
- [ ] Exercise preview permissions, app hover, drag to workspace, compositor events, side rails, the dock and tray menus.
- [ ] Listen on real outputs. Test microphone and monitor capture, Bluetooth handoff, MPRIS, media keys, saved widgets and suspend.
- [ ] Check live Wi-Fi, pairing, power policies, hot corners, night light, notification timers and companion app settings.
- [ ] Test the installer on a fresh Arch machine, rollback after restart, real launcher wrappers, screen OCR and a configured Ollama service. No assistant requests were sent during tests.

## Automated checks

| Check | Observed locally |
|---|---|
| `bash -n install.sh` and `ruff check --select F *.py` | Passed |
| `python3 test_tide.py` | 56 passed, including 16 profile generations, configuration parsing, upgrades, rollback, wallpapers, Canvas and controls |
| `python3 test_v3.py` | 21 passed, including ten looks, profile validation, widget rendering, persistence, separate covers, monitor fallback, overview filtering, audio decoding, seek and spectrum |
| `python3 test_afterhours.py` | 23 passed, including v3 profile imports, all five lock configurations, mode reversal, paired-window Lua parsing, Task View, opt-in storage, retention and player animation |
| `TIDE_TEST_SHELL=1 python3 test_harbor.py` | 49 passed, including distribution checks, Horizon, connector selection, simulated docking, per-monitor filtering, independent layout migration, keyboard ordering, narrow widths, tray events, an isolated install, component rendering, tab clicks, media state, privacy and panel fallback |
| `rustc --edition 2021 --test services/pulse.rs` | 4 passed. Also sampled live Linux CPU, memory and network counters |
| Qt Shader Baker | Built aurora.frag.qsb. GPU rendering remains unverified |
| CAVA 1.0.0 with PCM test input | Received 64-band numeric frames with varying levels using FIFO input. The harness required manual termination. System audio capture was unavailable. |

Tests used an isolated Debian workspace with Arch Hyprland 0.57.2 and Rofi 2.1.2 parsers, Qt for Python 6.12.1 offscreen and the FFmpeg media backend. The workspace had no sound output, GPU or live Wayland session. No audio files are included. The Arch workflow runs independently. The 153 passing tests are local results. Task View uses sample clients in the screenshots and tests. The media privacy tests simulate VLC metadata. The player demo captures the Qt widgets with a local test signal and contains no audio. Lock checks cover generated configuration structure and Studio previews. Native Hyprlock could not connect to a Wayland session here.

An offscreen Quickshell 0.3.2 harness used a stand-in for PanelWindow to load Variants, the SystemTray module, the Qt Quick components, a fixture feed and the live Rust reader. The session bus was unavailable. Qt tests used mock tray objects to verify input forwarding and menu coordinates on both panel edges. Qt reported a 6.12.0 / 6.12.1 build mismatch. The workspace blocked local socket listeners and lacked a PanelWindow display backend. Physical hotplug, layer placement, real app menus, compositor IPC, tooltip positioning and session recovery remain live checks. The 4.1 preview stacks two cropped Qt panel renders with bundled Coast and Rain artwork, example desktop values and sample Breeze tray icons. Studio screenshots show the real settings UI with an illustrative DP-1 preference.

## Live session checklist

- [ ] Select a preferred connector, disconnect and restore it, then try every-display mode on mixed DPI outputs. Check local app lists after moving a window, independent drawers and panel reservations on both edges.
- [ ] Start two StatusNotifier apps. Check icon updates, hover, menus, wheel, middle click, attention state, exit, tray mirroring and privacy. Confirm disabled tray behavior on restart.
- [ ] Move the tray into the left column and the clock into the right. Save, restart and restore compact mode. Return to Waybar and compare its saved order.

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
