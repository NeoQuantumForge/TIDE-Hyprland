# Harbor · optional desktop panel

[Home](README.md) · [Desktop guide](GUIDE.md) · [Music](MUSIC.md) · [Validation](VALIDATION.md)

## Install and switch

Back up your configuration. From a TTY outside Hyprland, follow the [install guide](GUIDE.md#install-on-arch) with `bash install.sh --packages --shell`. This adds Quickshell, Rust, GCC and Qt Shader Tools to the package transaction. Use `--shell --list` to inspect packages. If dependencies are already installed, use `bash install.sh --shell`. Compilation runs as your user in the installed version folder. Repeat the flag on upgrades.

Log in and open **Super + I → Extensions → Harbor / Quickshell**. Select **Use Harbor instead of Waybar** and apply. Hardware keys, wallpaper selection, Studio and desktop widgets remain available. Your Waybar strip arrangement stays saved. Harbor has its own fixed layout and uses the primary screen. It does not reproduce Waybar's system tray or individual module ordering. Keep Waybar if those are essential.

- **Today** controls the local Listening Room queue or the current playerctl source. A loaded local queue takes priority even on pause. Open Listening Room for independent song art, playlists, player faces and device selection. Network rates sum non-loopback interfaces, which can count VPN traffic twice.
- **Spaces** shows up to three app buttons per card. Select the number to switch or an app to focus. Open all windows for the full list.
- **Settings** applies switches immediately. Reopen the drawer after a settings change. Privacy suppresses media details and titles and pauses the optional activity tracker. The alert control uses Mako. Enable notification history separately in Studio.
- **Return to Waybar** clears the optional panel selection. If the drawer is unavailable, uncheck Harbor in Studio. If the shell is missing or exits, the supervisor attempts Waybar. If a previously saved selection points to missing components, install again with `--shell` to restore them.

## How the pieces fit

| Source | Responsibility |
|---|---|
| [shell](shell) | Quickshell windows, QML components, JS formatting and action routing |
| [bridge.py](bridge.py) | Local JSON feed, constrained actions and media state. No HTTP server |
| [services/pulse.rs](services/pulse.rs) | One-second Linux CPU, memory and network deltas. No third-party crates |
| [compositor](compositor) | Lua templates for validated layouts, rules and shortcuts. Dynamic user bindings come from design.py |
| [styles](styles) | Waybar stylesheet with theme substitutions |
| [themes/harbor.toml](themes/harbor.toml) | Surface, accent override, corners and transition speed. Edit before installing |
| [shaders](shaders) | Optional Qt Quick fragment shader. Disabled by default and skipped on software rendering |
| [scripts](scripts) | User-level build of the native sampler and shader |
| Studio and Listening Room | Existing Python and Qt editors, transport, playback, pins and long-lived user preferences |

The session uses newline-delimited JSON. Local music status and playback requests live under the current TIDE runtime directory. The status file expires from the reader after three seconds and is removed on a normal player exit. Activity history is a separate opt-in feature. No user filenames or layouts belong in commits.

## Development

Run all suites described in [validation](VALIDATION.md). For the optional build, include `TIDE_TEST_SHELL=1` when running test_harbor.py. Compile the Rust tests with `rustc --edition 2021 --test services/pulse.rs -o /tmp/tide-pulse-tests` and run the resulting executable. Inspect `$XDG_RUNTIME_DIR/tide-$HYPRLAND_INSTANCE_SIGNATURE/services.log` for panel startup failures. Rebuild after Qt or Quickshell ABI changes.
