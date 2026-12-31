# TIDE 1.4 · Asterwake

A keyboard-first desktop for Arch Linux and Hyprland. Pick a wallpaper, tune a color profile, bind a group of apps to a key, or keep a borderless reference image above your work.

![Ghibli folder in the TIDE carousel, captured in offscreen Qt](carousel.webp)

[Browse all 124 built-in scenes](GALLERY.md) · [Source folders and credits](SOURCES.md) · [Install on Arch](#install-on-arch)

**New in the gallery** · [Luffy](GALLERY.md#luffy) · [Cyberpunk](GALLERY.md#cyberpunk) · [Third Reich](GALLERY.md#third-reich) · [Star Wars](GALLERY.md#star-wars) · [Gotham](GALLERY.md#gotham)

![Neon Courier in the Cyberpunk folder, captured in offscreen Qt](cyberpunk.webp)

Already running TIDE 1.4? From your clone, run `git pull --ff-only` and `bash install.sh` outside Hyprland, then log back in. The 40 new scenes are bundled. Your downloaded collections stay in place.

## Super + Alt + W

Move **← / →** through pictures and **↑ / ↓** through folders. Each folder remembers your position while the picker is open. The full-screen preview follows your selection. Leave it on a picture for 0.7 seconds to save it to the active profile, or press **Enter** to keep it immediately. **Esc** restores your starting picture even after auto-save. Inside Studio, you can stage the selection until you click **Apply changes**.

| Control | Action |
|---|---|
| Mouse or scroll wheel | Hover to preview, scroll to browse, click to keep, right-click to undo |
| F or ☆ | Toggle favorite |
| G / A | Favorites / all scenes |
| D | Switch between a JaKooLit scene’s dark and light versions |
| R | Shuffle inside the current folder |
| Space | Hide the controls to inspect the full image |
| Home / End | First or last image in the folder |

If a custom shortcut takes priority, run `~/.local/bin/tide gallery`. The picker previews on one display. The selected background applies to all outputs.

### The collection

| Folder | Scenes | Art direction |
|---|---:|---|
| [Originals](Wallpapers/Originals) | 10 | Coast, Orbit, Rain, Shrine, Ronin, Midnight Wash, Sardinia, Koi, Blue Hour and Saturn Rise |
| [Asterwake](Wallpapers/Asterwake) | 24 | Six each in Coast, Orbit, Rain and Shrine |
| [Ghibli](Wallpapers/Ghibli) | 10 | Pastoral flights, sleepy villages and summer light |
| [Anime](Wallpapers/Anime) | 10 | Night trains, rooftop radios, urban rain and quiet interiors |
| [Japanese Art](Wallpapers/Japanese%20Art) | 10 | Woodblock landscapes, birds, carp and ink silhouettes |
| [Medieval Knight](Wallpapers/Medieval%20Knight) | 10 | Armor, mist, gothic ruins and mountain passes |
| [Space](Wallpapers/Space) | 10 | Soviet and American space race poster illustrations |
| [Luffy](Wallpapers/Luffy) | 10 | One Piece fan art from the Grand Line to Gear Five |
| [Cyberpunk](Wallpapers/Cyberpunk) | 10 | Neon cityscapes, a motorcycle courier, a cybernetics engineer and a radio operator |
| [Third Reich](Wallpapers/Third%20Reich) | 10 | Historical remembrance of censorship, persecution, resistance and the consequences of war |
| [Star Wars](Wallpapers/Star%20Wars) | 5 | Worlds of the galaxy, from twin suns to ice plains |
| [Gotham](Wallpapers/Gotham) | 5 | Rain, gothic skylines and art deco silhouettes |

![Space folder with First Light selected, captured in offscreen Qt](space.webp)

### Bring in all 1,001 external files

Use **`--collections`** during installation, or run the following after installing TIDE. The full download is approximately 3.02 GB plus local image caches. Each collection stays in its own folder. Some source folders contain the same artwork.

```bash
~/.local/bin/tide sync --list
~/.local/bin/tide sync
~/.local/bin/tide sync --verify
```

To install selected folders only, use e.g. `~/.local/bin/tide sync --folder dharmx/Nord --folder "JaKooLit/Dynamic Dark" --folder "JaKooLit/Dynamic Light"`. Reopen the carousel after sync. Downloads are pinned to source commits and verified against byte counts and Git blob IDs. Rerun sync to resume or repair files. Verification reads the installed files and decodes previews offline.

External media lives under `~/.local/share/tide/collections`. Originals are preserved. FFmpeg makes stills for videos and display copies of large images. Install [mpvpaper](https://github.com/GhostNaN/mpvpaper) for muted, looping desktop playback of GIFs and MP4s. With swaybg alone, the desktop uses a still. Previews and the lock screen always use still images. The dynamic Light and Dark folders contain paired images, with manual switching via **D**.

Favorites and imports live under `~/.config/tide`. The new picker excludes retired vector scenes. Upgrades keep your imported photos, previously installed versions and old caches. Profiles pointing at a retired scene revert to that profile’s default wallpaper.

## Studio

![TIDE appearance settings, captured in offscreen Qt](preview.png)

## Panel & windows

**Super + F7** opens all panel and window switches in Studio. Make your choices, click **Preview desktop**, press Esc to return, then **Apply changes**. Space toggles the Quick settings example in the preview. The preview uses your chosen wallpaper and illustrative app icons and readings. The real panel reads Waybar and device data. **Super + I** still opens Studio if you hide the entire panel.

| Position | Behavior |
|---|---|
| Left | Click a workspace number to switch. 1–5 stay visible. Visit 6–9 with Super + number. An extra workspace stays while active or occupied, then disappears once empty and left. Super + 0 still opens 10. Turning off Dynamic 6–10 only hides those buttons. |
| Center | Click an open app icon to focus it, hover for its title, or use Super + Tab for the window list. Date, time, media title and CPU/RAM are independent options. Click media to pause or play, right-click for next, middle-click for previous. |
| Right | Network, Bluetooth, audio, optional backlight, battery, system tray, quick settings and session menu. The sliders icon opens Quick settings. Right-click it for panel switches. |
| Windows | By default, Hyprland splits the selected area in half when tiling in dwindle mode. This can produce unequal overall sizes with three or more windows. Turn on **Float new apps** for movable overlapping windows. **Super + F8** switches this default. Existing windows retain their state. Use **Super + V** on the focused window to float or tile it immediately. Hold Super and drag with the left button to move or the right button to resize. |

**Super + F6** opens Quick settings. Wi-Fi and Bluetooth switches require working NetworkManager and BlueZ services. Join network opens NetworkManager's connection chooser in Kitty. Edit profiles opens the graphical editor for Ethernet, Wi-Fi and supported VPN profiles. Pair devices opens Blueman. Mixer opens the full audio routing and device controls. Unsupported readings appear unavailable. Closing the panel ends its device polling.

The panel switches control visibility. Hiding a network or sound indicator leaves the underlying device enabled. Existing custom F6–F9 shortcuts take precedence. On compact screens or with many apps, hide the media title, resource meters or date to make room for icons.

## Live resources

Press **Super + F6** and click a resource button. Hover over RAM or Storage to check the used, available and total amounts without leaving Quick settings. **Super + F9** opens the full monitor. The buttons are on by default. In **Super + F7**, switch **Monitor buttons** off to hide the row, or turn **CPU & RAM** on to add meters to Waybar. Apply changes. Click either Waybar meter to open its tab, or middle-click the network indicator for network details.

| Button | What you can inspect |
|---|---|
| CPU | Overall usage, each logical CPU, clock, highest available CPU sensor reading, 1/5/15-minute load and your 20 busiest processes. A process at 100% uses one logical CPU. |
| RAM | Used, available, total, cache, swap and your 20 largest processes by resident memory. Used equals total minus available. Reclaimable cache contributes to available memory and shared pages may appear in several processes. |
| Storage | Root by default. Choose a detected local mount to inspect used, available, total and reserved space, free inodes and device read/write rates where exposed. Like df, usage is used divided by used plus available. Shared mounts may refer to the same device. |
| Network | Choose an interface to see inbound and outbound speeds, cumulative bytes and packets, errors, drops, addresses, IPv4 default gateway, MTU and reported link speed. The quick button prefers an up interface with a low-metric IPv4 default route. Interfaces are measured individually, including VPN adapters. Totals are kernel counters that can reset. They do not measure monthly usage or Internet speed. |

The graph keeps the last minute in memory. Pause to inspect it or choose 1, 2 or 5 second sampling. Resume starts a fresh graph. An em dash means a reading is unavailable or a second sample is needed. Loopback traffic stays on your computer. The monitor reads local counters and process names for your user, skips command lines and writes no monitoring history. Close it with Esc.

You can also run `~/.local/bin/tide monitor ram`. Substitute `cpu`, `disk` or `net` to open a different tab.

### Update

For an update from 1.0–1.3, log out, then run the following in your clone from a TTY. Existing profiles and shortcuts are kept.

~~~bash
git pull --ff-only
bash install.sh --packages --collections
~~~

## Install on Arch

Use a working Arch Linux x86_64 installation with a normal user, sudo, working graphics drivers, network access, systemd user session and default XDG paths. This sets up a desktop on an installed system. It leaves your disk layout, bootloader, display manager and GPU drivers alone.

From a TTY outside Hyprland, run the following as your normal user.

```bash
sudo pacman -Syu --needed git
git clone https://github.com/NeoQuantumForge/TIDE-Hyprland.git
cd TIDE-Hyprland
bash install.sh --packages --collections
```

Omit `--collections` to install only the 124 bundled scenes. With a downloaded ZIP, extract the folder and run the last line inside it. Read the package transaction before accepting. This performs a full system upgrade and uses official repositories. It selects PipeWire, WirePlumber, NetworkManager and BlueZ. If you already use a different audio or network stack, review `bash install.sh --list` first and use `bash install.sh` once your dependencies are present. Only pacman uses sudo.

- Already have Hyprland config? Review it first. Run `bash install.sh --activate` after dependencies are installed to switch. It copies an existing Lua file beside the original and leaves legacy .conf files untouched. Symlinked entries require manual handling.
- Network and Bluetooth services are left as configured. On a fresh machine use `sudo systemctl enable --now NetworkManager.service` if NetworkManager is your chosen network manager, and optionally `sudo systemctl enable --now bluetooth.service` for Bluetooth. Use `nmtui` to connect.
- Reboot if your system upgrade requires it. Select **Hyprland** at login or run `start-hyprland` in a local TTY. Avoid running a second desktop shell or another notification daemon alongside TIDE.
- Press **Super + I** or click **≋ TIDE**. Super is the Windows key. Open **Session** to enable system info at login and set the startup widget to Clock or Spectrum to match the reference layout. Press **Apply changes** and log in again. Spectrum needs playing audio.

## Make a shortcut in under a minute

1. Press **Super + K**. A free combination is suggested. Keep it or click **Record keys** and press another combination. Esc cancels recording. Existing system keys can be intercepted before reaching the recorder.
2. Search for a locally installed application. Pick **Here** or a workspace from 1 to 10, then **+ Add**. Repeat to make a group. A name is filled automatically.
3. Leave both boxes clear for a permanent shortcut. Select **This session only** for a temporary one, or **Also run at login** for trusted apps you want to start automatically.
4. Click **Keep shortcut**, then **Apply changes**. The Shortcuts page lets you edit, remove, or apply and launch a group.

Try **Super + Alt + D** for the prebuilt Study group. It requests Firefox on 1, Kitty on 2 and Thunar on 3. Apps reusing an existing process or launching via D-Bus may ignore workspace placement. Direct executable commands give the compositor a better chance of tracking new windows.

Advanced entries use one command per line, e.g. `2: kitty` or `firefox --new-window`. Use absolute paths for scripts. Shell pipelines and variable expansion are disabled by default. Any command or desktop entry you explicitly add can run with your user permissions. Never save passwords or tokens as arguments. Keep shortcuts unique. Reserved shortcuts appear in Key guide. Only user shortcuts and the supplied Terminal, Browser, Files and Study bindings are editable in Studio.

## Borderless picture pins

| Shortcut | What it does |
|---|---|
| Super + O | Pick a local image to float across workspaces |
| Super + Shift + O | Pin a copied image |
| Super + Shift + X | Select a screen region and pin it directly |
| Drag or Super + left drag | Move a pin |
| Wheel or + / − | Resize with aspect ratio preserved |
| W or right-click | Enter a precise width in logical pixels, constrained to the screen |
| 0 / C / Esc | Fit / copy / close the focused image |
| Super + P | Toggle pinning for a floating window |

Open as many references as you need. Pins are temporary and visible during screen sharing. Region pins stay in memory. No clipboard history daemon runs by default. Images are static, including the first frame of GIFs.

## Everyday controls

| Shortcut | Action |
|---|---|
| Super + I / F1 / K | Studio / key guide / create shortcut |
| Super + Return / T / B / E | Terminal / floating terminal / browser / files |
| Super + Space / Tab | Launcher / window switcher |
| Super + W / Shift + Super + W | Cycle profiles / choose a profile |
| Super + F6 / F7 / F8 / F9 | Quick settings / panel switches / window mode / resource monitor |
| Super + Alt + W | Live wallpaper carousel |
| Super + F5 | Import a wallpaper, then apply |
| Super + F2 / F3 / F4 | System info / audio spectrum / clock |
| Super + S | Screenshot of a region to clipboard |
| Super + A / N | Mixer / toggle quiet notifications |
| Super + V / P / F / Q | Float / pin / fullscreen / close |
| Super + arrows / 1–0 | Focus by direction / jump to workspace 1–10 |
| Super + Shift + 1–0 | Send window to workspace |
| Super + Shift + D / Super + Shift + S | Send to scratchpad / toggle scratchpad |
| Super + left or right drag | Move or resize a window |
| Super + L / Super + Shift + E | Lock / confirmed session menu |
| Super + Shift + R | Reload Hyprland |

Three-finger horizontal swipe changes workspace. Hardware keys handle volume, mute, microphone, brightness and media where supported. The bar offers audio, network, Bluetooth, clock and power controls. Right-click the TIDE mark to cycle themes.

## Make it yours

- **Appearance** has 16 palettes, 124 built-in wallpapers and independent accent and wallpaper choices per profile. Import local PNG, JPEG or WebP files up to 64 MiB and 40 megapixels. Images are copied to `~/.config/tide/images` immediately and stay available after the source moves. Use Reset profile to restore the shipped pairing.
- **Window layout** controls gaps, borders, rounding, master or dwindle tiling, blur, animation, natural scrolling, wallpaper fit, panel placement, opacity and type size. Open a new TIDE terminal to pick up Kitty changes. Existing apps keep their own themes.
- **Session** controls widgets, time format, keyboard layouts and idle lock delay. The default is US English and ten minutes. For several layouts, enter valid XKB codes such as `us,pk` and switch with Alt + Shift.
- Theme changes regenerate Waybar, Kitty, Rofi, Mako, CAVA, Hyprlock, Hypridle and Hyprland settings. The session manager refreshes its background, panel, notifications and idle processes. Reopen existing spectrum widgets. Quiet mode resets when Mako restarts.

## Verify and recover

Run these from the cloned repository after installing dependencies. The first command uses a temporary home and offscreen Qt. The second checks the installed desktop, including live bindings and user processes when run inside Hyprland.

```bash
python3 test_tide.py
~/.local/bin/tide doctor
```

On first login, click desktops 1 and 5, open 7 with Super + 7, launch Kitty there and return to 1. Check that 7 remains. Close its last window and switch to 1 to check that 7 disappears. Try app switching and check the Quick settings device readings. Check the bar and launcher, switch profiles, try a key group, pin a picture across two workspaces and test sound. Verify **Super + L**, password unlock, idle locking and suspend/resume on your actual hardware before relying on them. Check `hyprctl configerrors` and `$XDG_RUNTIME_DIR/tide-$HYPRLAND_INSTANCE_SIGNATURE/services.log` if something fails.

- Undo the last saved settings with `~/.local/bin/tide undo`. Session shortcuts are separate. Reopen Studio after changing a theme elsewhere.
- To switch away, log out and use `~/.local/bin/tide restore` from a TTY. This removes the managed loader and Studio menu entry and restores your previous Lua file when available. Packages, backups, images and app copies remain. A modified entry is never overwritten by restore.
- To update, run `git pull --ff-only` then `bash install.sh --packages --collections` from the clone outside Hyprland. The installer copies the code into a versioned user directory. You can move the checkout after installation.

## Verification scope

Tested against Arch's Hyprland 0.57.2 Lua parser and Rofi 2.1.2 with PySide6 6.12.1 offscreen in an isolated Debian environment. All 16 presets passed both parsers. All 16 panel styles also passed a GTK 3 CSS parse. The 38 tests cover the full wallpaper collection, carousel navigation, undo, favorites, shortcut conflicts, resource buttons, sampling, tab switching, unavailable sensors, counter resets, pause/resume, panel visibility, default tiling, per-group switches, the isolated preview, simulated network and sound readings and upgrades from old settings. The suite covers the installation logic, backup and restore, invalid rules, shortcut capture and conflicts, session isolation, simulated reload failure, wallpaper import and borderless window resizing. Package names were checked against Arch repository indexes.

Linux readings were checked against /proc/meminfo, /proc/stat, df and /proc/net/dev with local loopback traffic. Check real adapters, thermal sensors and storage I/O on your Arch hardware.

A full pacman transaction, GPU rendering, login, physical keyboard grabs, live Wayland placement and pinning, notification service, PAM locking, audio and power management still need validation on Arch. Arch is rolling release. Rerun the tests on your installed versions.

[Hyprland configuration](https://wiki.hypr.land/configuring/core/) · [Arch package](https://archlinux.org/packages/extra/x86_64/hyprland/) · [Waybar](https://github.com/Alexays/Waybar/wiki) · [Hyprlock](https://wiki.hypr.land/Hypr-Ecosystem/hyprlock/)
