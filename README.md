# TIDE 3.0 · Listening Room

A personal Hyprland desktop for Arch Linux. Start with the coast, five workspaces and a quiet panel. Add a record player, keep a favorite cover on screen, or open a whole studio with one shortcut.

[Install](#install-on-arch) · [Upgrade](#upgrade-and-recovery) · [Music](MUSIC.md) · [Desktop guide](GUIDE.md) · [124 wallpapers](GALLERY.md) · [Test results](VALIDATION.md)

![Aurelian desktop, Lagoon colors and the Coast wallpaper](tide-personal.webp)

**Aurelian** is the default look. Workspaces 1–5 stay on the left. Extra workspaces appear while active or occupied. Apps, time and music live in the middle. Connections and power stay on the right. Upgrades preserve your existing preferences.

> These images are offscreen captures of TIDE's Qt interface. Desktop previews include illustrative time, apps and device values. The overview uses example windows. The music captures use a local audio test signal and bundled artwork. Live Arch desktop and physical sound checks are still pending.

## Install on Arch

Use an installed Arch Linux x86_64 system with working graphics, network, systemd user session and default XDG paths. Back up your configuration. From a TTY outside Hyprland, as your normal user, review the package list first.

```bash
sudo pacman -Syu --needed git
git clone https://github.com/NeoQuantumForge/TIDE-Hyprland.git
cd TIDE-Hyprland
bash install.sh --list
```

The package option runs a full system upgrade. It selects PipeWire, WirePlumber, NetworkManager and BlueZ. If you have existing Hyprland settings or use another stack, [read the activation and service instructions](GUIDE.md#install-on-arch) before proceeding.

```bash
bash install.sh --packages
```

Reboot if required. Select **Hyprland** at login. Press **Super + I** for Studio, **Super + F1** for help. Run `~/.local/bin/tide doctor` inside the session. Verify lock, unlock and suspend on your hardware before relying on them.

## Upgrade and recovery

From the existing clone, outside Hyprland, run `git pull --ff-only` then `bash install.sh --packages`. The new local player needs Qt Multimedia and its FFmpeg backend. No new shortcut or desktop widget is enabled by the upgrade.

| Goal | Action |
|---|---|
| Undo a settings change | `~/.local/bin/tide undo` |
| Restore the personal checkpoint | **Control center → Restore my setup** or `~/.local/bin/tide personal` |
| Stop restoring a widget | Right-click it and uncheck **Restore at login** |
| Switch away from TIDE | Log out, then run `~/.local/bin/tide restore` from a TTY. [Read what remains](GUIDE.md#verify-and-recover). |

## Make room for music

![Tokyo clock, record player and mirrored spectrum over Skyline Radio](tide-vinyl.webp)

Open **Super + I → Control center → Listening Room**. Add local songs or choose an MPRIS player. Pin a song cover and a different playlist cover, resize both independently and keep just one next time you log in.

| [Listening Room](MUSIC.md) | [Desktop widget editor](MUSIC.md#place-a-widget) |
|---|---|
| ![Local player with vinyl art, playlists, output, rate, repeat, shuffle and sleep](tide-room.webp) | ![Size, display, colors, corners, border and persistence](tide-designer.webp) |

**43 desktop widget choices** include the compact player, vinyl, cover art, a record player, spectrum, images, clocks, countdowns, weather and system metrics. The separate 32-widget Canvas remains available. Weather and GitHub requests require explicit configuration. No music is bundled.

![Aurelian with analog clock, now playing, a borderless picture and the spectrum](tide-listening.webp)

## Design your desktop

| [Control center](GUIDE.md) | [Workspace overview](tide-overview.webp) |
|---|---|
| ![Panel designer, search and keyboard layout](tide-center.webp) | ![Occupied workspace miniatures with search and display filter](tide-overview.webp) |

- **Super + I → Control center** searches Studio, reorders panel modules by drag and drop and maps keys. Use **Apply changes** to save panel order. Use **Panel & windows** to hide individual modules.
- Try **Aurelian, Minimal, Developer, Studio, Gaming, Glass, Tokyo, Focus, Laptop** or **Classic**. Preview before applying. Applying a look replaces its palette slot and layout. Save custom looks as scenes first.
- Portable profiles carry a bundled palette, appearance, panel order, Canvas choices and tool key definitions. They exclude app commands, device assignments, private files, network settings and extension enablement. Keep separate local backups of your library and desktop widget settings.
- **Overview** updates window locations, filters by monitor and offers one to five columns. Turn off **Occupied only** to drag windows to empty workspaces. The wallpaper and icons visualize geometry. Optional pixel captures are taken on opening for visible windows only. Privacy mode suppresses capture and hides titles.

![Studio shortcuts and expanded Quick settings](tide-expanded.webp)

| Keys | Action | On a fresh install |
|---|---|---|
| Super + K | Create an app shortcut or workspace group | On |
| Super + Alt + W | Browse wallpapers | On |
| Super + S / Super + Alt + S | Copy / save a screenshot region | On |
| Super + F6 / F7 / F8 / F9 | Quick settings / panel / window mode / system monitor | On |
| Super + Alt + M / Super + Alt + U | Listening Room / desktop widgets | Off |
| Super + F10 / F11 / F12 | Capture Studio / Overview / Canvas | Off |

Enable or remap optional keys under **Studio → Extensions**. Your own app shortcuts take priority.

## Art collection

![Carousel with live selection](carousel.webp)

Use **← →** for pictures and **↑ ↓** for folders. Enter keeps a picture. Esc restores your starting wallpaper. The base install includes **16 palettes and 124 wallpapers**. [Optional downloads](GUIDE.md#bring-in-all-1001-external-files) add 1,001 external files, about 3 GB before caches.

[Gallery](GALLERY.md) · [Art sources](SOURCES.md) · [Contributing](CONTRIBUTING.md) · [Validation](VALIDATION.md) · [Changes](CHANGELOG.md)

No project-wide license has been selected. See the source notes for individual artwork and external collections.
