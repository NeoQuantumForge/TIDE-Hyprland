# Contributing to TIDE

Keep the Lagoon desktop usable without any optional tools. New launchers must be opt-in. Never overwrite a personal checkpoint or reserve a user's shortcut silently. Test upgrades with old settings before changing the schema.

## Before opening a pull request

1. Run `bash -n install.sh`, `python3 test_tide.py`, `python3 test_v3.py` and `python3 test_afterhours.py` on Arch with the packages from `bash install.sh --list`. Run as a normal user. The suites create temporary homes.
2. For a visual change, include before and after captures, scale, resolution and whether this was offscreen Qt or a live session.
3. For hardware or session changes follow [the session checklist](VALIDATION.md). Identify skipped checks. Never share your personal snapshot, titles, private images, audio, notes, tokens or location.
4. Keep patches focused. Include reproduction steps, expected behavior, actual results, tested versions and rollback instructions.

Use only artwork you may share. Include provenance and permission details for new assets. Do not bundle music libraries or recordings.

See [Harbor development](HARBOR.md#development) for the panel, Rust and shader tests.
