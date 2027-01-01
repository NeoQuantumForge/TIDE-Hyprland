# TIDE 5.0 · Desktop guide

[Horizon settings, shortcuts and per-display layouts](HORIZON.md) · [Privacy](SECURITY.md)

[Home](README.md) · [Music and desktop widgets](MUSIC.md) · [Install](#install-on-arch) · [Recovery](#verify-and-recover)

Already using TIDE? Log out of Hyprland, then run `git pull --ff-only` and `bash install.sh --packages` from your clone in a TTY. Log back in. The existing collection stays in place.

## Extensions

[Harbor](HARBOR.md) is an optional Quickshell panel. Use `bash install.sh --packages --shell` to build it, then enable it under Extensions. Existing installations keep their panel selection. For per-display panels, StatusNotifier icons and the separate Harbor layout editor, see [Harbor settings](HARBOR.md#displays).

Press **Super + I → Extensions**. All original wallpaper folders, profiles, pins, dashboard controls, workspace numbers and shortcut groups remain available. TIDE 5.0 adds no default bindings. **Super + Alt + S** remains the saved screenshot shortcut. If an existing app group uses it, that group wins.

![Extensions page in Studio, captured with offscreen Qt](tide-expanded.webp)

Pick a category at the top of Extensions. Select individual tools, use **Record keys** to change their shortcuts, then **Apply changes**. All tools and All off affect the sixteen shortcut rows. Privacy settings, automation and startup choices have their own switches. Orange key fields indicate an app group already uses that combination. The original shortcuts page in Extensions can silence individual built-ins. Lock and Studio stay available.

| Shortcut | Action | Default |
|---|---|---|
| Super + Alt + M | Listening Room | Off |
| Super + Alt + U | Desktop widgets | Off |
| Super + S | Copy a selected rectangle to the clipboard | Existing |
| Super + Alt + S | Save a selected rectangle as a private PNG under Pictures/Screenshots | On |
| Super + Shift + S | Toggle the scratchpad | Existing |
| Super + Ctrl + S | Save all displays together | Off |
| Super + F10 | Open Capture studio for markup, redaction, window capture, pinning, OCR and recording | Off |
| Super + F11 | Search windows, drag between workspaces, double-click to focus or use Alt + a number | Off |
| Super + Ctrl + Space | Search apps, open windows, themes, app groups, desktop tools and optional local files | Off |
| Super + Alt + P | Switch between saved scenes | Off |
| Super + F12 | Open the widget canvas | Off |
| Super + Alt + L | Pair two windows, set a custom split, snap or return to tiling | Off |
| Super + Alt + K | Lock screen settings | Off |
| Super + Alt + H | Recent activity and retention settings | Off |
| Super + Alt + C | Cinema settings | Off |
| Super + Alt + G | Gaming settings | Off |
| Super + Alt + Q | Manage connection profiles, paired devices, audio defaults and supported power profiles | Off |
| Super + Alt + N | Browse Mako notification history | Off |

### Switch windows and workspaces

Open **Super + I → Window layout**. Turn on either navigation option and click **Apply changes**. The first maps **Super + →** and **Super + ←** to the next and previous numbered workspace, including an empty one. Up and down keep moving focus. Switch it off to restore directional focus on all arrows.

The second maps **Super + Tab** to a searchable grid of open windows across workspaces. Use the arrows and Enter, double-click a card or use the search box. Esc closes the grid. Each card shows the app icon or initials, workspace and title. The grid refreshes while open. Switch this option off to return to the Rofi window list. For spatial previews and drag-and-drop use **Super + F11** with Overview enabled.

For a reading layout, open a browser and a music app on the same workspace. Focus the browser. Enable **Window layouts** under Extensions, apply, then press **Super + Alt + L**. Choose **Pair with another window**, then the music app. Choose the left share from 15% through 85% in one-point steps. Start with 75/25 or 67/33. The menu also offers Custom left, Custom right and fixed positions. TIDE floats the selected windows within the usable monitor area. Applications may enforce minimum sizes. Use **Super + left drag** to adjust position and **Super + right drag** to adjust size. Choose **Return to tiling** for each window when finished.

### Recent activity

Open **Window layout → History & privacy** or enable **Super + Alt + H**. Both recording switches start off, even after enabling all shortcut tools. Save each preference explicitly. The session checks roughly once per second. An app entry records the class of a newly observed window on a regular workspace, including windows already open when enabled. Short-lived processes and applications with no window can be missed. App entries omit window titles.

VLC is independent. If enabled, TIDE reads the playing title published by VLC through MPRIS, including when minimized or in the tray. It ignores paused sources, URLs and titles containing path separators. A title may still reveal a filename. VLC must expose its media controls to playerctl. TIDE does not import previous watch history, scan hidden files or record audio or video. If no entry appears, check `playerctl -l` and the VLC D-Bus control interface while playing.

Use **Refresh** to update the list. **Forget selected** deletes one entry. **Clear all** empties the list. Turning off a category and saving deletes its entries. **Hide titles and pause activity history** under Extensions pauses collection and hides the list. It keeps previous entries until deletion or expiry. Recording choices are separate from shared profiles and personal checkpoints.

TIDE keeps the latest occurrence of each app or title, up to 200 entries. The default retention is seven days, adjustable from one to thirty. Older records are filtered on read and pruned periodically while the session is running. The files `~/.config/tide/activity.json` and `~/.config/tide/activity-settings.json` are local, user-readable plain JSON with mode 0600. Keep them out of public dotfiles and shared backups.

### Lock screen

![Studio with Summit selected and independent clock and input options](tide-summit.webp)

Use **Super + I → Lock screen** or enable **Super + Alt + K**. Choose a style first. Then adjust the wallpaper, blur, clock size, 12-hour display, date, solid fill, prompt visibility and password length masking. Choose **Follow desktop** or use a separate bundled still. Summit shows the clock alone until you type. The preview illustrates a layout. Hyprlock draws the actual lock screen and authenticates the session. Studio never asks for the unlock password.

Apply and test **Super + L** from a spare session. Check password entry, failed attempts and a successful unlock on every monitor, then test idle and suspend. **Session** controls idle delay. Hiding the clock, prompt or input feedback does not disable authentication.

### Cinema and Gaming

Shortcuts **Super + Alt + C** and **Super + Alt + G** open the corresponding tab under **Play modes**. Customize each tab separately. Choose **Use Cinema** or **Use Gaming**, then **Apply changes**. The selected mode persists until you choose **Return to Desktop** and apply. Your underlying appearance stays editable.

- Cinema starts with a hidden panel, still wallpaper and noncritical notifications silenced.
- Gaming starts with still wallpaper, noncritical notifications silenced, performance effects and edge-to-edge windows. Performance reduces blur, shadows and animation and also forces a still background.
- Both retain critical notifications and existing lock and idle settings. Choose Sound mixer to change volume or routing. These controls leave CPU governors, GPU clocks and game settings alone.

### Keep a personal setup

The first 2.0 or later installation saves a local recovery point under `~/.config/tide/personal`. Subsequent installs keep it. **Scenes → Remember my setup** deliberately replaces it with your current draft, including your permanent app commands. **Restore my setup** or `~/.local/bin/tide personal` restores those settings. Never publish that file. It excludes temporary keys. Wallpaper files, favorites, notes and widget positions live separately. Keep a separate backup of your imported pictures.

1. Save a named scene from your Studio draft. Optionally link an existing permanent app group. Apply your switches before changing scenes.
2. Each scene holds one palette and wallpaper, layout, panel settings, display assignments, widget choices, performance mode and workspace labels. Keyboard layout, key definitions, lock timing and extension permissions stay yours. Switching replaces the corresponding palette slot. Undo reverses one apply.
3. **Automatic scene changes** checks enabled rules every 30 seconds. Rules fire at startup and on entering a condition. On ties, power takes priority over display count, then time of day. External display means more than one active output. Linked groups only launch when you explicitly switch a scene with that feature enabled.
4. **Pack shelf** offers five local presets and import/export of data-only JSON. Import adds a scene without applying it. Export uses bundled artwork and strips group IDs, display assignments and workspace labels. No executable extensions or online store are required.

### Tune the desktop

- **Wallpapers / Displays** offers accent extraction, still-only mode, folder rotation and one wallpaper per output. Set rotation to zero to stop. Display overrides use stills and the carousel changes the main background. Accent sampling affects generated desktop colors and leaves your saved palette intact.
- **Canvas** has 32 optional widgets. Choose the ones you want, enable Canvas and reopen it. Move a card by its header, resize at the lower corner, and use **Save layout** to persist positions and local notes. Tile resets the arrangement. Notes are plain text. Timers and polling stop when the window closes. Canvas is a dashboard window.
- **Privacy** lets you hide window titles or explicitly request visible screen snapshots when Overview opens. Snapshots may include overlapping content. Hidden workspaces use application icons and labels. The window list refreshes separately. File search is opt-in and limited to common document and media formats among the first 250 directory entries each in Desktop, Documents, Downloads and Pictures.
- **Performance** keeps the original settings under Personal. Balanced skips blur. Performance and Battery saver also skip shadows, animation and moving backgrounds. Battery saver slows Canvas sampling. These are desktop preferences. Changing the hardware power profile is a separate Device center action.
- **Lock screen** offers a solid background, blur depth, date and clock controls without changing authentication. **Workspaces** lets you assign short names to numbers 1–10.
- **Device center** uses NetworkManager, BlueZ, pactl and an existing powerprofilesctl service. New networks and pairing open nmtui and Blueman. TIDE leaves your system power service alone. Enable extra Quick settings controls to link these tools from Super + F6.

### Capture

Press Esc during selection to cancel. Region saves follow your XDG Pictures directory with a fallback to `~/Pictures`. Window capture saves the visible rectangle and can include overlapping surfaces. Drag a rectangle in Markup to highlight or redact, then copy or save. Only share the exported version after inspecting it.

Enable Capture studio and opt in separately to OCR or recording. OCR copies recognized text locally. The video recorder saves a silent MKV in Videos/Screencasts and shows a stop button. Keep the selection on one output and the stop button outside it. For optional dependencies use `bash install.sh --packages --extras` during installation. This adds wf-recorder, Tesseract, English recognition data and libpulse. Install additional language data separately if needed.

## Super + Alt + W

![Cyberpunk folder](cyberpunk.webp)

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

For an update from 1.0–1.4, log out, then run the following in your clone from a TTY. Existing profiles and shortcuts are kept.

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

Advanced entries use one command per line, e.g. `2: kitty` or `firefox --new-window`. Use absolute paths for scripts. Shell pipelines and variable expansion are disabled by default. Any command or desktop entry you explicitly add can run with your user permissions. Never save passwords or tokens as arguments. Keep shortcuts unique. Reserved shortcuts appear in Key guide. App shortcuts and extension bindings can be remapped independently.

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
| Super + arrows / 1–0 | Focus by direction (optional horizontal workspace switching) / jump to workspace 1–10 |
| Super + Shift + 1–0 | Send window to workspace |
| Super + Shift + D / Super + Shift + S | Send to scratchpad / toggle scratchpad |
| Super + left or right drag | Move or resize a window |
| Super + L / Super + Shift + E | Lock / confirmed session menu |
| Super + Shift + R | Reload Hyprland |

Three-finger horizontal swipe changes workspace. Hardware keys handle volume, mute, microphone, brightness and media where supported. The bar offers audio, network, Bluetooth, clock and power controls. Right-click the TIDE mark to cycle themes.

## Studio preferences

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

For TIDE 5.0 also run `python3 test_v3.py`, `python3 test_afterhours.py` and `python3 test_harbor.py`. See [validation](VALIDATION.md) for scope. The following records the 2.0 baseline.

Tested against Arch's Hyprland 0.57.2 Lua parser and Rofi 2.1.2 with PySide6 6.12.1 offscreen in an isolated Debian environment. All 16 presets passed both parsers.  The original 38 tests cover the full wallpaper collection, carousel navigation, undo, favorites, shortcut conflicts, resource buttons, sampling, tab switching, unavailable sensors, counter resets, pause/resume, panel visibility, default tiling, per-group switches, the isolated preview, simulated network and sound readings and upgrades from old settings. The suite covers the installation logic, backup and restore, invalid rules, shortcut capture and conflicts, session isolation, simulated reload failure, wallpaper import and borderless window resizing. Package names were checked against Arch repository indexes.

The 2.0 suite totals 56 tests. The 18 new checks cover upgrade behavior, key precedence, scene import and recovery, automation, desktop rendering, capture paths and cancellation, the overview, device choices and the widget canvas. The overview and layout dispatch expressions pass the Hyprland Lua parser. Device and screenshot tests use controlled inputs. No live compositor is needed to run the suite.

Linux readings were checked against /proc/meminfo, /proc/stat, df and /proc/net/dev with local loopback traffic. Check real adapters, thermal sensors and storage I/O on your Arch hardware.

Live screen capture, OCR selection, video recording, display hotplug, drag and drop and device switching need a Hyprland session. A full pacman transaction, GPU rendering, login, physical keyboard grabs, live Wayland placement and pinning, notification service, PAM locking, audio and power management still need validation on Arch. Arch is rolling release. Rerun the tests on your installed versions.

[Hyprland configuration](https://wiki.hypr.land/configuring/core/) · [Arch package](https://archlinux.org/packages/extra/x86_64/hyprland/) · [Waybar](https://github.com/Alexays/Waybar/wiki) · [Hyprlock](https://wiki.hypr.land/Hypr-Ecosystem/hyprlock/)
