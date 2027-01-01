# TIDE 5.0 · Distribution guide

[Desktop](README.md) · [Signed builds](https://github.com/NeoQuantumForge/TIDE-Hyprland/actions/workflows/horizon.yml) · [Live images](https://github.com/NeoQuantumForge/TIDE-Hyprland/actions/workflows/live.yml) · [Checks](VALIDATION.md)

A fresh login starts Aurelian with Coast, Lagoon and Waybar. No catalog sync, background updater, extension or remote collection runs at login. A normal upgrade reads your current preferences.

## Marketplace

Open **Super + I → Horizon → Marketplace**. Browse six themes and three cards offline. **Refresh from GitHub** reads the [community catalog](marketplace.json) over HTTPS. **Local catalog** reads a JSON file you choose. **Bundled** returns to the version shipped on your machine. Refresh changes the list for this session only.

1. Search by title, creator or description. Pick **Themes**, **Cards** or **Installed**.
2. Choose **Install / update** to save an entry under `~/.config/tide/marketplace`. No theme or card starts yet.
3. Choose **Apply / run**. A theme replaces the current palette slot after confirmation and saves a checkpoint. Save outstanding edits first. Use **Recovery** to go back. Removing a pack leaves an applied palette intact.
4. A card shows its requested readings before you start it. It refreshes every five seconds while visible. Choose **Stop**, navigate away or close the window to stop refreshes. Installations persist, running cards do not.

### Publish a pack

Submit a pull request changing `marketplace.json` with a unique ID, attribution and a screenshot or description of the result. Use an increasing integer version. Keep each catalog under 256 KiB and 128 entries. A local catalog has the same array format.

```json
[
  {
    "id": "study-time",
    "title": "Study time",
    "author": "Example",
    "version": 1,
    "kind": "card",
    "summary": "Clock and memory use",
    "data": [["Local time", "clock"], ["RAM", "memory"]]
  }
]
```

Use at most eight label and metric pairs. Available metrics are `clock`, `uptime`, `memory`, `cpu` and `battery`. A theme uses `"kind": "theme"` and a data object with exactly `wall` (a bundled wallpaper key), `accent`, `base` and `text` (six lowercase hex digits each). See the [catalog](marketplace.json) for examples.

The catalog is data. It cannot supply executables, arbitrary links, shell commands, images or Python modules. Creator names are self-declared. Remote JSON is validated separately from the signed desktop. The main process collects the requested readings. A short-lived interpreter receives only those values and labels over a pipe. It clears the environment, limits memory, CPU, file size and output, and requires a Linux seccomp allowlist before reading input. It checks that a file open fails. Missing libseccomp or a failed check disables rendering. This boundary covers Marketplace cards only. Existing trusted desktop scripts, local launch groups and built-in integrations run normally.

## Manual signed updates

Start from a reviewed checkout or an independently verified build. Install a current GitHub CLI supporting `gh attestation verify --source-digest` and sign in to github.com with read access. The updater never requests a password or a signing key. A fresh clone does not verify itself.

Use **Horizon → Updates** or run these commands as your normal user.

```bash
~/.local/bin/tide update check
~/.local/bin/tide update verify
```

Compare the full commit ID with the successful **Signed Horizon desktop** run. Review its changes. Log out of the graphical session and switch to a TTY. Replace the placeholder with the exact 40-character SHA.

```bash
~/.local/bin/tide update apply FULL_COMMIT_SHA
```

The client downloads the latest successful main build again, verifies its GitHub artifact attestation against this repository, workflow, branch, hosted runner and commit, then inspects archive paths, types and sizes. It refuses a different commit or a previously applied build number. An expired artifact, old CLI or unavailable proof stops the update. Builds are retained for up to 90 days. A maintainer can rerun the workflow from main when needed.

The installer checks local prerequisites and rebuilds Harbor if present. Package manager changes remain separate. Keep old `~/.local/share/tide` directories for recovery. To restore the previous launcher and generated settings from a TTY, run `~/.local/bin/tide update rollback`. This one-step rollback retains the build counter. It does not reverse system package changes, music files or application history. Backups under `~/.config/tide/updates` may contain personal settings. Keep them private.

## Distribution profiles

| Target ID | Manager | Coverage |
|---|---|---|
| arch | pacman | Primary x86_64 target, Arch GUI and parser checks |
| cachyos, endeavouros, garuda | pacman | Arch package plan with native host detection |
| fedora | DNF | Experimental repository discovery and package installer |
| debian, ubuntu | APT | Experimental split PySide6 packages and repository discovery |

Preview any profile from the source directory. On a matching host run the installer without a distro override. Start on a test account with backups.

```bash
bash install.sh --distro fedora --list
bash install.sh --distro debian --list --extras --shell
bash install.sh --list
bash install.sh --packages
```

Use system Python 3.11 or later, PySide6, systemd, default XDG paths and a working Hyprland 0.55+ Lua stack including `start-hyprland`. Harbor additionally needs Quickshell, Rust, a linker and Qt Shader Baker. Set `QSB` to the full executable path if necessary. Package names and versions vary by release. APT and DNF report unavailable packages and request the available subset. Review the package manager transaction before accepting it. A distribution may lack a compatible compositor or optional tools. The prerequisite check can stop before desktop activation, after system packages have changed. TIDE does not add external repositories. See [activation and recovery](GUIDE.md).

## Arch live image

Use only an image from a successful **Horizon live ISO** workflow. Download and extract the `tide-horizon-live` artifact within 14 days. In that directory, check both the checksum and provenance. Replace the SHA with the commit shown on the run.

```bash
sha256sum --check SHA256SUMS
gh attestation verify tide-horizon-*.iso -R NeoQuantumForge/TIDE-Hyprland \
  --signer-workflow NeoQuantumForge/TIDE-Hyprland/.github/workflows/live.yml \
  --source-ref refs/heads/main --source-digest FULL_COMMIT_SHA --deny-self-hosted-runners
```

Try the ISO as a virtual optical disk in an isolated x86_64 VM with 4 GiB or more RAM, virtio graphics and no personal disks. The temporary user and password are both **tide**. Do not store secrets in this session. SSH is masked. The live profile launches the personal layout on tty1 and provides a shell if startup fails. Shut down with `systemctl poweroff`. Changes live in the temporary overlay. For permanent use, install TIDE separately on an installed OS.

### Build from source

Use a disposable Arch build VM with a reviewed checkout, working mirrors and at least 30 GiB free. The image inherits Arch releng boot support and adds the TIDE runtime, bundled wallpapers and desktop packages. The build needs root and mount support. No installation is performed on a target disk.

```bash
sudo pacman -Syu --needed archiso python libisoburn
bash live_iso.sh --plan
bash live_iso.sh --prepare /tmp/tide-profile
sudo bash live_iso.sh --build "$PWD/out"
```

The review directory must be new. The build prepares a fresh profile independently. Check `out/SHA256SUMS` from inside `out`. Local builds have no GitHub attestation. Discard the build VM afterward. The hosted smoke check boots without a network or target disk and waits for a serial startup marker after the launcher and configuration exist. This does not verify graphical rendering or hardware support.
