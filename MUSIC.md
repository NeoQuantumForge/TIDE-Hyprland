# Listening Room

Open **Super + I → Control center**. Use **Listening Room** or **Desktop widgets** directly. For one-key access, enable the two tools in **Extensions**. The suggested bindings are **Super + Alt + M** and **Super + Alt + U**.

## Resonance in Horizon

![Pocket tape, Hi-fi, Boombox, MiniDisc, CRT, Glass, Record bin, Radio, OLED and Studio deck](tide-faces5.webp)

The face selector now has 17 choices. The ten above are offscreen widget renders with an empty queue. Choose one, then open **Resonance → Toggle listening mode** to place the selected face, a lyric widget and spectrum for this session. Repeat to dismiss them. Widgets marked for login restoration stay. Existing widgets keep their own placement. Enable **Super + Ctrl + M** under Horizon → Shortcuts for direct access.

- For synced lyrics, place a UTF-8 file named `Track.lrc` alongside `Track.flac` or another local track. Timestamped lines, multiple timestamps and millisecond offsets are supported. No lyric search service is contacted.
- Search across playlists and folders. Double-click a result to play it locally. Liked, Most played and Unplayed filters use local data. Play counting starts off. When enabled, it counts selections for local playback, subject to privacy mode. Clear it separately.
- **Export mix** renders the active queue of 2–32 local files into a new stereo 48 kHz FLAC. Zero seconds joins the tracks directly. For a crossfade, choose 1–12 seconds shorter than each input. This is an offline export. A cancelled job may leave a partial file.
- **Play via mpv** opens another player with gapless playback and track ReplayGain. Pause the built-in player first. Install mpv or EasyEffects separately if you want those controls.

## Player themes

![New themes rendered in Qt during test playback](tide-players.webp)

Use the selector above the artwork while listening. Switching faces keeps the same audio source, track position and queue. **Motion** switches rotation on or off. The selection and motion preference are saved locally.

| Face | During playback |
|---|---|
| Vinyl | Spinning disc with the current artwork at its center |
| Turntable | Wooden deck, rotating platter and tonearm that travels with the track |
| Cassette | Rotating hubs, changing tape levels and a printed title strip |
| Open reel | Two spools that wind as the song progresses |
| Compact disc | Reflective spinning disc, cover thumbnail and time |
| Tape counter | Digital minutes and seconds, progress and rotating hub |
| Sleeve | Still album art, title, artist and progress |

Rotating parts stop on pause. Tape levels, arm position and progress require a reported duration. External players control what metadata is available. **Pin player** opens an independently editable desktop copy. Right-click a pinned face and use **Change player theme**. A borderless album picture is available separately through **Pin song** or **Pin playlist**.

## Play your library

1. Select **Local**. Choose **New** to name a playlist, or start with Queue.
2. Add songs or a folder, or import a trusted local M3U/M3U8 playlist. Folders include subdirectories. File references remain in place. Moving the originals breaks those references. Import skips URLs and missing tracks.
3. Double-click a track. Drag songs to reorder, filter the list or mark the current track with the heart. The Liked filter changes the visible rows. Playback follows the playlist.
4. Set output, volume, repeat, shuffle, 50–200% rate and a sleep timer. Sleep pauses the selected source. M3U export writes absolute local paths. Review these before sharing.
5. Use **Hide** to leave active playback or widgets running. **Quit** stops the local player and removes session widgets. Audio never starts automatically on login.

**External players** use playerctl. Start your player first, click Refresh, then choose a specific MPRIS player or Auto. Transport, seeking, metadata, volume and local file artwork depend on the player. Remote artwork URLs are never fetched. Choose a local picture if the service only provides a web URL. Local output, queue, speed, repeat and shuffle control the TIDE player. The existing Waybar media module continues to follow MPRIS players.

## Pin your favorite art

| Desired result | Steps |
|---|---|
| Keep a particular song cover | Select a track, set **Song art**, then **Pin song**. Play the song first to pin embedded art. |
| Keep a playlist picture even when the song changes | Choose **Playlist art** then **Pin playlist**. |
| Follow the current track | Add **Cover**, **Vinyl**, **Record player** or **Now playing** in Desktop widgets. |
| Use any local picture | Choose **Picture → Add**. PNG, JPEG and WebP work. |
| Fill the bottom of a monitor with a spectrum | Choose **Spectrum**, set width to the display's logical width and height to taste. Set X and Y at the bottom edge. Choose Bars, Mirror or Wave. |

Local artwork priority is the assigned track image, embedded cover, playlist image, then a sibling cover.jpg, folder.jpg, cover.png or cover.webp. Fixed pictures reference their source files. When you save an embedded cover for login, TIDE writes a PNG under `~/.config/tide/covers`. Removing the widget leaves that PNG in place.

## Place a widget

Choose a widget and click **Add**. Right-click an existing widget to edit it. Drag to move, resize from the bottom-right corner, scroll to scale, or use exact X/Y and width/height in logical pixels. Set the display before applying. Choose duplicate for another copy. Widgets are pinned floating windows across workspaces, visible in screen shares. The compositor may constrain their size or stacking. The minimum size is 24 pixels. Placement is clamped to the selected display when applied or restored.

- For a **borderless picture**, set border, fill and corners to zero. Choose Crop, Fit or Stretch. Accent controls border color. Opacity controls the whole widget.
- Each widget has independent text, fill and accent colors, font and scale. Lock position blocks TIDE's own drag and wheel gestures. Compositor shortcuts can still move a widget.
- **Restore at each login** saves an individual widget. Leave it unchecked for this session only. Press **Apply widget** to save changes. Right-click offers a direct persistence toggle. Geometry is sampled periodically. Allow a few seconds after moving before logging out.
- Music widgets can hide while paused. Turn vinyl motion off for a still record. Compact and tall players have play, skip and seek controls. Right-click other music widgets for transport.
- Desktop Timer and Stopwatch start from the right-click menu. Countdown accepts YYYY-MM-DD. Desktop notes use the content field. Canvas has a separate multiline notes editor.

## Privacy and resources

The library and persistent widget list live in `~/.config/tide/listening.json` and `~/.config/tide/widgets.json`. They may contain filenames, note text, usernames and weather coordinates. Keep them private. These files are independent of Studio's profile and recovery snapshot.

Weather requests are sent to [Open-Meteo](https://open-meteo.com/) only when coordinates are provided. GitHub requests use the configured public username on github.com. The contribution calendar depends on GitHub's public HTML. These widgets refresh every 30 minutes while present. Remove them to stop future refreshes.

The spectrum uses decoded samples for local playback. For other applications it starts CAVA with the default PulseAudio monitor. PipeWire users need the PulseAudio compatibility service. No audio is saved by the visualizer. If controls are missing, check `playerctl -l`, the audio output and your selected source. TIDE does not download or redistribute tracks.
