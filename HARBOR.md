# Harbor · optional desktop panel

[Home](README.md) · [Desktop guide](GUIDE.md) · [Music](MUSIC.md) · [Validation](VALIDATION.md)

## Horizon panel editor

![Harbor controls in Horizon](tide-harbor5.webp)

Use **Studio → Horizon → Harbor** for connector overrides, side rails, dock, opacity, automatic hiding, mouse actions and tray filters. The panel editor can copy a shared order to a specific output. See [Horizon](HORIZON.md#two-screens-two-panels) for inheritance, display trials and opt-in previews.

## Install and switch

Back up your configuration. From a TTY outside Hyprland, follow the [install guide](GUIDE.md#install-on-arch) with `bash install.sh --packages --shell`. This adds Quickshell, Rust, GCC and Qt Shader Tools to the package transaction. Use `--shell --list` to inspect packages. If dependencies are already installed, use `bash install.sh --shell`. Compilation runs as your user in the installed version folder. Repeat the flag on upgrades.

Log in and open **Super + I → Extensions → Harbor / Quickshell**. Select **Use Harbor instead of Waybar** and apply. Hardware keys, wallpaper selection, Studio and desktop widgets remain available. Your Waybar strip arrangement stays saved.
## Displays

In the same Extensions page, choose **Main panel and tray**. Automatic uses the first screen reported by Quickshell. A saved connector such as DP-1 takes priority when present. If you disconnect it, the first available screen takes over. Connecting it again restores your choice.

**Show Harbor on every display** creates one panel and one independently controlled drawer per screen. They share a single desktop feed and a single resource sampler. Each panel highlights its monitor's active workspace. **Limit apps and workspace cards to each display** filters the app list and occupied workspace numbers by monitor. Keep 1–5 still pins the first five numbers. If monitor information is temporarily unavailable, the panel uses the global workspace list. Hyprland still owns workspace placement.

![Display and tray preferences in Studio](tide-options41.webp)

## System tray

In **Panel & windows**, turn on **Show tray**. In **Extensions → Harbor / Quickshell**, turn on **Enable Harbor system tray**. **Repeat the tray on all panels** mirrors icons on secondary screens. Apply changes. A tray with no registered items takes no space.

| Action | Result |
|---|---|
| Left click | Activate the app, or open its menu for menu-only items |
| Right click | Open the app's menu on the selected panel when available |
| Middle click | Send the secondary action |
| Wheel or horizontal scroll | Forward the delta to the app |
| Hover | Show the title and description unless Privacy is enabled |

Apps decide which actions to implement. A colored outline marks attention requests. Passive icons are dimmed. Missing icons fall back to an initial. This uses Quickshell's StatusNotifierItem service on the session bus. Legacy XEmbed-only icons require a separate bridge. Avoid starting a second tray host alongside Harbor. A missing icon can also mean that the app has its own tray setting disabled.

## Panel order

1. Enable **Use my Harbor order from Control center** in Extensions.
2. Open **Control center → Panel order → Harbor**. Select a module and press **Ctrl + Left / Right** to switch columns or **Ctrl + Up / Down** to reorder. Dragging also works. The Harbor drawer button itself can move.
3. Select **Apply changes**. Turn off custom order to use the compact strip again. Your saved order stays available. The Waybar tab edits a separate list.

![Independent Harbor layout in Studio](tide-order41.webp)

The editor keeps hidden modules in the list. **Panel & windows** controls their visibility across panels. CPU and RAM require Show resources. Some modules need hardware or a live player. Privacy suppresses the media title. In a crowded group, use the chevrons or drag sideways to reach more items. Custom order applies to every Harbor panel. The Control center's portable v3 export still carries the Waybar order only.

## Drawer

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
