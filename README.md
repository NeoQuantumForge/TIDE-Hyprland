# TIDE 5.0 · Horizon

**Arch Linux** · [MIT](LICENSE) · [Distro guide](DISTRIBUTION.md) · [Signed updates](https://github.com/NeoQuantumForge/TIDE-Hyprland/actions/workflows/horizon.yml) · [Download live ISO](https://github.com/NeoQuantumForge/TIDE-Hyprland/releases/tag/v5.0.0) · [Horizon guide](HORIZON.md) · [Test results](VALIDATION.md) · [Privacy](SECURITY.md)

A personal Hyprland desktop for Arch Linux. Start with the coast, five workspaces and a quiet panel. Add a record player, keep a favorite cover on screen, or open a whole studio with one shortcut.

[Install](#install-on-arch) · [Upgrade](#upgrade-and-recovery) · [Harbor](#harbor) · [Music](MUSIC.md) · [Desktop guide](GUIDE.md) · [124 wallpapers](GALLERY.md) · [Test results](VALIDATION.md)

![Aurelian desktop, Lagoon colors and the Coast wallpaper](tide-personal.webp)

**Aurelian** is the default look. Workspaces 1–5 stay on the left. Extra workspaces appear while active or occupied. Apps, time and music live in the middle. Connections and power stay on the right. Upgrades preserve your existing preferences.

> These images are offscreen captures of TIDE's Qt interface. Desktop previews include illustrative time, apps and device values. The overview uses example windows. The music captures use a local audio test signal and bundled artwork. The live desktop was tested separately in BIOS and UEFI virtual machines. Physical sound checks are still pending.

## What's new in Horizon

Open **Super + I → Horizon** or run `~/.local/bin/tide horizon`. Start with **Recovery → Create checkpoint**. The original panel and shortcuts stay in place until you change them.

![Horizon home with the Coast wallpaper, Waybar and original palette](tide-home5.webp)

| [Harbor by display](HARBOR.md) | [Display layouts](HORIZON.md#two-screens-two-panels) | [Prism colors](HORIZON.md#prism) |
|---|---|---|
| ![Harbor panel settings](tide-harbor5.webp) | ![Two example outputs on the draggable canvas](tide-displays5.webp) | ![Prism palette and export targets](tide-prism5.webp) |

- **Make the laptop and desk different.** Save monitor positions and scales. Set a panel edge, dock, tray filters and status-button actions for each screen.
- **Return to a project.** Save a Space, recall its applications by class and arrange them with Snap grid. Live previews require explicit permission. The existing Task View remains available.
- **Set up a listening session.** Open **Listening Room → Resonance** for temporary player, lyric and spectrum widgets, a searchable local library and crossfaded FLAC export.
- **Keep the extras optional.** Use a command palette, workspace wallpapers, hot corners, per-stream audio controls, scheduled quiet time, game launch options or a user-managed Ollama assistant.

![Ten new Qt player faces with no track loaded](tide-faces5.webp)

The Horizon images are offscreen Qt captures. The display example uses simulated outputs. The player gallery arranges the real widgets together. See [release boundaries](HORIZON.md#release-boundaries) for remaining work and [validation](VALIDATION.md) for the live-session checklist.

## Marketplace and updates

![Horizon Marketplace showing Pacific Glass and a Coast wallpaper preview](tide-marketplace.webp)

Open **Super + I → Horizon → Marketplace** to browse six themes and three live cards. Search offline, import a local catalog or refresh from GitHub on demand. Installing a theme leaves your current look alone until you apply it. Each live card lists the readings it uses and runs in a restricted Linux worker.

| I want to… | Start here |
|---|---|
| Try a pack or contribute one | [Marketplace guide](DISTRIBUTION.md#marketplace) |
| Check a build or restore the previous version | [Manual signed updates](DISTRIBUTION.md#manual-signed-updates) |
| Review Arch derivatives, Fedora, Ubuntu or Debian | [Distribution profiles and requirements](DISTRIBUTION.md#distribution-profiles) |
| Try TIDE in a VM | [Arch live image and verification](DISTRIBUTION.md#arch-live-image) |

These features are optional. Check the linked workflow results before downloading. Support outside Arch is experimental.

## Harbor

![Two Harbor panels with local apps, workspace 2 on Coast and workspace 7 on Rain](tide-displays41.webp)

*Two offscreen panel captures, stacked here for comparison. Each display has its own active workspace and apps. The example tray appears only on the top display.*

**Aurelian stays the default.** Harbor is a second panel built with Quickshell. Open the panel to pause music, change workspaces, check system load or adjust privacy. The original Studio, widget editor and Listening Room work with either panel.

| Today | Spaces | Settings |
|---|---|---|
| ![Player and system meters](tide-harbor.webp) | ![Workspace cards with example clients](tide-spaces4.webp) | ![Harbor toggles and Waybar restore](tide-settings4.webp) |

To try Harbor, follow the [Arch install](#install-on-arch) and add `--shell` to the installer command. In **Super + I → Extensions → Harbor / Quickshell**, enable **Use Harbor instead of Waybar** and apply. The player light is a separate opt-in GPU effect. **Return to Waybar** restores the original panel.

### Set up your panels

| [Displays and tray](tide-options41.webp) | [Independent panel order](tide-order41.webp) |
|---|---|
| ![Harbor display, tray and order switches](tide-options41.webp) | ![Drag modules or move them with Ctrl and arrows](tide-order41.webp) |

- **Displays** — Pin Harbor to one connector or turn on **Show Harbor on every display**. Each screen has its own drawer. Filter app buttons by display if you like.
- **System tray** — Enable **Show tray** under Panel & windows and **Enable Harbor system tray** under Extensions. Place StatusNotifier icons on the main panel or repeat them everywhere.
- **Order** — Enable **Use my Harbor order** in Extensions. Open **Control center → Panel order → Harbor** and drag modules or press **Ctrl + arrows**. Apply changes to save. Your Waybar order stays separate.

All three features start off. [Harbor setup, tray controls and fallback](HARBOR.md) · [Live hardware checklist](VALIDATION.md)

## Afterhours

Keep a browser and your player side by side. Press **Super + Alt + L**, choose **Pair with another window**, select the player, then choose **75% / 25%**. Use **Return to tiling** on each window to undo the split. Enable Window layouts in **Super + I → Extensions** first.

| [Task View](GUIDE.md#switch-windows-and-workspaces) | [Cinema and Gaming](GUIDE.md#cinema-and-gaming) |
|---|---|
| ![Searchable app cards with workspace numbers and example titles](tide-tasks.webp) | ![Movie night switches and return to Desktop](tide-modes.webp) |

**Window layout** lets Super + Tab open Task View and Super + ← / → change workspaces. Turn on either choice independently. [Recent activity](GUIDE.md#recent-activity) starts empty. Only the local user can opt into remembering apps or VLC titles in TIDE.

**Lock screen** keeps Classic by default. Pick Summit for an uncluttered alpine clock, Night train for a city at dusk, Observatory for a right-aligned clock or Ink for a solid background. [Customize the clock and prompt](GUIDE.md#lock-screen).

![Studio previews of the four new lock screen styles. Actual Hyprlock placement varies by display.](tide-locks.webp)

## Try it without installing

**[Download TIDE 5.0 Horizon ISO · x86_64 · 1.93 GiB](https://github.com/NeoQuantumForge/TIDE-Hyprland/releases/download/v5.0.0/tide-horizon-2027.01.02-x86_64.iso)** · [Verify the image](DISTRIBUTION.md#arch-live-image) · [Boot tests](VALIDATION.md)

Get the checksum and Sigstore bundle from [release assets](https://github.com/NeoQuantumForge/TIDE-Hyprland/releases/tag/v5.0.0). These files stay available after the temporary GitHub Actions archive expires. The source ZIP contains the project files only.

Attach the verified image as a virtual DVD. Use at least 4 GiB RAM, virtio graphics with 3D acceleration and BIOS or UEFI with Secure Boot off. The temporary user and password are both `tide`. Changes disappear at shutdown. Avoid storing secrets in a live session.

## Install on Arch

Using the **source ZIP**? Extract it, enter its folder and skip the clone and cd lines. A clone gets the version currently published on the default branch.

Use an installed Arch Linux x86_64 system with working graphics, network, systemd user session and default XDG paths. Back up your configuration. From a TTY outside Hyprland, as your normal user, review the package list first.

```bash
sudo pacman -Syu --needed git
git clone https://github.com/NeoQuantumForge/TIDE-Hyprland.git
cd TIDE-Hyprland
bash install.sh --list
```

Prefer a visual package review? With PySide6 installed, open `python3 setup_tide.py` from a graphical desktop. Review each option and copy the command for a TTY. Launching from the planner requires a supported terminal and a session outside Hyprland. Run `bash install.sh --shell --extras --list` to review the optional packages directly.

The package option runs a full system upgrade. It selects PipeWire, WirePlumber, NetworkManager and BlueZ. If you have existing Hyprland settings or use another stack, [read the activation and service instructions](GUIDE.md#install-on-arch) before proceeding.

```bash
bash install.sh --packages
```

For the optional Harbor build, use this command in place of the preceding one.

```bash
bash install.sh --packages --shell
```

Reboot if required. Select **Hyprland** at login. Press **Super + I** for Studio, **Super + F1** for help. Run `~/.local/bin/tide doctor` inside the session. Verify lock, unlock and suspend on your hardware before relying on them.

## Upgrade and recovery

Log out of Hyprland. From an existing clone on the default branch, update with `git pull --ff-only`. For a source archive, extract the new version in a separate folder. Run `bash install.sh --packages` from the updated source. Include `--shell` on each upgrade to keep Harbor available. The local player uses Qt Multimedia and its FFmpeg backend. No new shortcut or desktop widget is enabled by the upgrade.

| Goal | Action |
|---|---|
| Undo a settings change | `~/.local/bin/tide undo` |
| Restore the personal checkpoint | **Control center → Restore my setup** or `~/.local/bin/tide personal` |
| Stop restoring a widget | Right-click it and uncheck **Restore at login** |
| Switch away from TIDE | Log out, then run `~/.local/bin/tide restore` from a TTY. [Read what remains](GUIDE.md#verify-and-recover). |

## Make room for music

![Tokyo clock, record player and mirrored spectrum over Skyline Radio](tide-vinyl.webp)

Open **Super + I → Control center → Listening Room**. Add local songs or choose an MPRIS player. Pin a song cover and a different playlist cover, resize both independently and keep just one next time you log in.

Select a face during playback. **Motion** controls rotation and **Pin player** places a separate copy on your desktop. This silent capture shows the widgets playing, pausing and resuming together.

![Six player widgets running from a single audio test signal](tide-playback.webp)

[Still preview](tide-players.webp) · [Music options](MUSIC.md)

| [Listening Room](MUSIC.md) | [Desktop widget editor](MUSIC.md#place-a-widget) |
|---|---|
| ![Local player with cassette, playlists, output, rate, repeat, shuffle and sleep](tide-deck.webp) | ![Size, display, colors, corners, border and persistence](tide-designer.webp) |

**60 desktop widget choices** include the compact player, vinyl, cover art, a record player, spectrum, images, clocks, countdowns, weather and system metrics. The separate 32-widget Canvas remains available. Weather and GitHub requests require explicit configuration. No music is bundled.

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
| Super + Alt + H | Recent activity and its privacy controls | Off |
| Super + Alt + K / L | Lock settings / window layouts | Off |
| Super + Alt + C / G | Cinema settings / Gaming settings | Off |
| Super + F10 / F11 / F12 | Capture Studio / Overview / Canvas | Off |

Enable or remap optional keys under **Studio → Extensions**. Your own app shortcuts take priority.

## Art collection

![Carousel with live selection](carousel.webp)

Use **← →** for pictures and **↑ ↓** for folders. Enter keeps a picture. Esc restores your starting wallpaper. The base install includes **16 palettes and 124 wallpapers**. [Optional downloads](GUIDE.md#bring-in-all-1001-external-files) add 1,001 external files, about 3 GB before caches.

[Gallery](GALLERY.md) · [Art sources](SOURCES.md) · [Contributing](CONTRIBUTING.md) · [Validation](VALIDATION.md) · [Changes](CHANGELOG.md)

TIDE code and documentation are available under the [MIT License](LICENSE). Artwork, screenshots, trademarks, external collections and packages on live media retain their separate terms. See [source notes](SOURCES.md).
