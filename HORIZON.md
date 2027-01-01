# Horizon · 5.0 preview

[Install](README.md#install-on-arch) · [Harbor](HARBOR.md) · [Listening Room](MUSIC.md) · [Validation](VALIDATION.md) · [Security](SECURITY.md)

**Super + I → Horizon** opens the new settings window. You can also run `~/.local/bin/tide horizon`. A fresh installation uses Aurelian, Waybar, Lagoon and Coast. The updater migrates your existing settings. No new global key, app history, AI connection, player, display rule or dock starts automatically.

## Try a reversible change

1. In **Recovery**, create a checkpoint of the applied setup.
2. Open **Prism**, choose Pastel and press **Apply changes**. Reopen Horizon to see the refreshed preview. Apply saves all edited pages together. Display trials, profile imports, local tools and playback have their own controls.
3. Return Prism to Original, run `~/.local/bin/tide undo` for the previous generation, or restore a checkpoint after quitting Listening Room. Keep **Super + I** available as your route back.

![Horizon opens on the personal configuration](tide-home5.webp)

## Keyboard

Turn on any subset under **Shortcuts**. Each line accepts a different combination. These suggestions are all off initially. Existing app groups take priority over generated shortcuts. Use the Snap grid key from the application you intend to arrange.

| Suggested keys | Action |
|---|---|
| Super + Alt + I | Horizon |
| Super + Ctrl + P | Command palette |
| Super + Z | Snap grid |
| Super + Ctrl + Tab | Mission Control, also requires live previews |
| Super + Ctrl + M | Enter or leave Listening mode |
| Super + Shift + Left / Right | Send focused window to previous or next numbered desktop, wrapping through 10 |
| Super + Ctrl + Left / Right | Focus neighboring display |
| Super + Alt + Space | Toggle the special workspace named tide |
| Super + Ctrl + R | Recall a saved Space |

For ordinary **Super + Left / Right** workspace navigation and **Super + Tab** Task View, keep using Studio → Extensions. Four-finger navigation is separate from the existing three-finger gesture. Super + S copies a region and Super + Alt + S saves it.

## Two screens, two panels

![Drag two example monitors into place](tide-displays5.webp)

- **Displays** reads Hyprland's outputs. Drag the displays, select a connector and edit mode, scaling, rotation, mirroring, variable refresh or workspace assignment. Save a named layout to recall it when those connectors are present. Detect discards edits to the display diagram.
- **Test for 15 seconds** issues temporary rules. Confirm to save the layout with all current edits. Rejection reloads the prior compositor configuration. A second process attempts a reload after 20 seconds if the editor disappears. These protections depend on working compositor IPC. Keep TTY access available. **Reset rules** clears TIDE's explicit assignments and applies the other settings.
- **Harbor** requires the optional shell build. Choose a common configuration under `*` or select a connector to override it. An override copies the shared settings at first edit. Reset the connector to inherit again. Try a top panel on the laptop and a right rail on a second screen. Side panels rotate the strip. The launcher dock sits above or below the desktop. Fullscreen hides it.
- Choose Islands, Glass, Connected or Transparent. Set thickness, spacing, margins and opacity. **Hide → Always** leaves a narrow hover target. Map left, middle and right click and both wheel directions on status buttons. Workspace buttons, app buttons and tray icons retain dedicated actions.
- In **Panel order**, drag or use Ctrl + arrows. To freeze the current arrangement on a connector, select it in Harbor and click **Copy current Harbor order**. Tray pin and hide lists use case-sensitive, comma-separated StatusNotifier IDs. Hover an icon to see its ID outside privacy mode.
- **Listen for compositor events** wakes the feed on Hyprland socket events and retains periodic refresh for the clock and media. It falls back to polling if disconnected.

## Windows, Spaces and automation

**Mission Control** needs Quickshell, a working Wayland capture backend and explicit permission under Shortcuts. A live card can focus or close a window. Drag toward a numbered workspace to request a move. This requires a unique matching application ID and title. Use the original overview for ambiguous clients. Harbor app hover previews use the same permission. Private mode disables previews. No captured pixels are written to disk by this view.

**Snap grid** places one selected window into halves, unequal splits, thirds, quarters, a stacked side column or four ultrawide columns. Draw a custom rectangle with slurp. Return to tiling reverses floating mode.

**Spaces** saves applied scene preferences, panel orders, play mode, application classes, workspaces and relative floating positions locally. Recall matches running apps by class in client order. It does not reconstruct browser tabs, documents or exact tiling trees. Link a permanent app group and enable linked actions in Studio to start it on manual recall. Slow startups can miss placement. Keep local Space files private.

**Automation** adds per-workspace artwork from the bundled collection, top-corner Task View and a warm 4000 K night light. The timer uses local hours and ends at 07:00. Use 24 for midnight. Avoid a second hyprsunset process. Workspace art follows the focused desktop globally. Explicit per-display wallpapers have priority.

## Prism

![Choose a scheme and export targets](tide-prism5.webp)

Choose Original or one of eight alternate palettes. Enable wallpaper accents separately. Select only the exports you want, apply, then open saved exports. Files live under `~/.config/tide/prism/`. Removing a target removes its generated file on refresh. Remove the corresponding import first.

| Target | How to use the generated file |
|---|---|
| GTK 3 / GTK 4 | Import the matching `gtk-3.0/tide.css` or `gtk-4.0/tide.css` from your user CSS |
| Qt / KDE | Import `kde/Tide.colors` in a compatible color scheme manager |
| Kitty | Add `include ~/.config/tide/prism/kitty/tide.conf` in your personal configuration |
| Alacritty / Foot | Import `alacritty/tide.toml` or include `foot/tide.ini` |
| VS Code | Merge the color settings from `code/tide.json` |
| Neovim | Load `nvim/tide.lua` after your colorscheme |
| Firefox | Import `firefox/tide.css` from a profile that supports userChrome styles |
| CAVA | Use the color section in `cava/tide.conf` |

Applications vary in which settings they honor. Some need a restart. TIDE leaves their main configuration files alone.

## Tools and optional dependencies

| Page | Available actions | Dependencies or limits |
|---|---|---|
| Sound & devices | Refresh Wi-Fi, IP and DNS, Bluetooth, battery health and available GPU data. Set volume and mute by stream. Open pairing, routing and VPN tools. | NetworkManager, BlueZ, WirePlumber and PulseAudio compatibility tools. GPU counters depend on the driver. Power profile listing uses powerprofilesctl. |
| Notifications | Search Mako's retained history, dismiss, restore, toggle quiet or schedule a focus interval | Mako and user systemd. History refresh respects privacy mode. The timer is session-local. |
| Play & capture | Launch games with GameMode, Gamescope and MangoHud. Open local films with mpv or VLC. Set aspect ratio, mpv subtitles and resume. | Install the selected programs. Options apply to launches from this page. |
| Capture Studio | Rectangle, redaction, tint, arrow, delayed capture, OCR, silent region recording or explicit mic or desktop audio, FFmpeg trim and GIF conversion | Enable Capture Studio, OCR and recording separately in Extensions. Use `--extras --packages`. Audio input needs pactl and a compatible wf-recorder build. |
| Utilities | Search commands, perform arithmetic, convert storage units, switch scenes, set a timer, copy emoji, choose colors and pin images | Optional hyprpicker for a screen color. Timer needs user systemd. Try `vol 40` or `32 GB to MB`. |
| Notes | Save a scratchpad explicitly in the TIDE configuration directory | Plain text, separate from checkpoints |
| Assistant | Select an Ollama model, type a prompt or review local OCR before sending | Requires a user-managed Ollama service on loopback. Model names containing cloud are hidden until enabled. Server routing remains under your control. See [privacy](SECURITY.md). |
| Listening Room → Resonance | Local synchronized lyrics, library filters, temporary widgets, play counts and FLAC mix export | FFmpeg. Optional mpv ReplayGain and EasyEffects. [Music guide](MUSIC.md) |

## Profiles and recovery

Use **Profiles** to export or import validated JSON with a bundled theme, both panel orders and extension key assignments. Version 3 imports retain the current Harbor order. Review profiles carefully. Older TIDE builds may reject version 5 files. Shared profiles exclude application commands, per-device panel overrides, extension permissions and absolute media paths. Studio's separate pack shelf accepts local scene JSON.

Checkpoints are private, local copies of applied settings, permanent groups and the Listening Room and widget JSON files. A restore first saves the current state. Back up actual images, covers, songs, notes, Spaces and monitor layout files separately. A checkpoint is not a complete system backup.

## Release boundaries

This is an Arch preview. The [hardware checklist](VALIDATION.md) remains open. A hosted community marketplace, signed release and update channel, independent extension sandbox, bootable live ISO and tested installations on other distributions are outstanding. External app integration uses generated snippets and companion tools. There is no universal one-click theming, full session replay, streaming-service catalog or bundled cloud credential. No private configurations or user media belong in the repository.
