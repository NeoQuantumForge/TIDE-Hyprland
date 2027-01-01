"""Manual, fail-closed TIDE updates from a specific GitHub-hosted build."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp

import tarfile
import tempfile
import fcntl

REPO = "NeoQuantumForge/TIDE-Hyprland"
WORKFLOW = ".github/workflows/horizon.yml"
ASSET = "tide-desktop.tar.gz"
REF = "refs/heads/main"


def gh(*args, timeout=120):
    result = sp.run(
        ["gh", *map(str, args)],
        capture_output=True,
        text=True,
        timeout=timeout,
        env={
            **os.environ,
            "GH_HOST": "github.com",
            "GH_PROMPT_DISABLED": "1",
            "GH_NO_UPDATE_NOTIFIER": "1",
        },
    )
    if result.returncode:
        raise ValueError(result.stderr.strip()[-600:] or "GitHub request failed")
    return result.stdout


def latest():
    rows = json.loads(
        gh(
            "run",
            "list",
            "--repo",
            REPO,
            "--branch",
            "main",
            "--workflow",
            "horizon.yml",
            "--status",
            "success",
            "--limit",
            "1",
            "--json",
            "databaseId,headSha,number",
        )
    )
    if not rows:
        raise ValueError("No successful signed build is available.")
    row = rows[0]
    if not re.fullmatch(r"[0-9a-f]{40}", row["headSha"]) or not all(
        type(row[k]) is int and row[k] > 0 for k in ("databaseId", "number")
    ):
        raise ValueError("Invalid update metadata")
    return row


def verify(path, sha):
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("Invalid source commit")
    gh(
        "attestation",
        "verify",
        path,
        "--repo",
        REPO,
        "--signer-workflow",
        REPO + "/" + WORKFLOW,
        "--source-ref",
        REF,
        "--source-digest",
        sha,
        "--deny-self-hosted-runners",
    )


def unpack(asset, dest):
    if (
        asset.is_symlink()
        or not asset.is_file()
        or asset.stat().st_size > 256 * 1024**2
    ):
        raise ValueError("Unexpected archive")
    dest.mkdir(mode=0o700)
    count = size = 0
    with tarfile.open(asset, "r:gz") as tar:
        for entry in tar:
            count += 1
            size += entry.size
            name = Path(entry.name)
            if (
                name.is_absolute()
                or ".." in name.parts
                or not name.parts
                or count > 4096
                or size > 512 * 1024**2
                or entry.size < 0
                or not (entry.isdir() or entry.isfile())
            ):
                raise ValueError("Unsafe archive entry")
            if entry.isdir():
                continue
            target = dest / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(entry) as source, target.open("xb") as out:
                shutil.copyfileobj(source, out)
    if not all(
        (dest / k).is_file()
        for k in ("tide.py", "LICENSE", "design.py", "updates.py", "platforms.py")
    ):
        raise ValueError("Incomplete archive")


def stage(row, folder):
    gh(
        "run",
        "download",
        row["databaseId"],
        "--repo",
        REPO,
        "--name",
        "tide-desktop",
        "--dir",
        folder,
        timeout=900,
    )
    asset = folder / ASSET
    verify(asset, row["headSha"])
    unpack(asset, folder / "source")
    return folder / "source"


def reset(core, backup):
    generation = backup / "generation"
    if not generation.is_dir() or not (backup / "launcher").is_file():
        raise ValueError("No update rollback available")
    core.check(generation / "desktop.lua")
    core.point(core.LIVE, generation)
    core.atomic(core.BIN, (backup / "launcher").read_text())
    core.BIN.chmod(0o700)


def apply(core, row, source, root):
    import horizon
    import platforms

    if not core.ENTRY.is_file() or core.ENTRY.read_text() != core.LOADER:
        raise ValueError("Update requires a TIDE-managed desktop")
    backup = root / ("before-" + str(row["databaseId"]))
    if backup.exists():
        backup = Path(tempfile.mkdtemp(dir=root, prefix="before-"))
    backup.mkdir(mode=0o700, exist_ok=True)
    shutil.copytree(core.LIVE.resolve(), backup / "generation", symlinks=True)
    shutil.copyfile(core.BIN, backup / "launcher")
    horizon.backup(core)
    shell = ["--shell"] if (core.HERE / "services/tide-pulse").exists() else []
    try:
        sp.run(
            [
                "/usr/bin/python3",
                "-Es",
                source / "platforms.py",
                platforms.detect(),
                "--check",
                *shell,
            ],
            check=True,
        )
        sp.run(
            ["/usr/bin/python3", "-Es", source / "tide.py", "install", *shell],
            check=True,
        )
        core.atomic(
            root / "state.json",
            json.dumps(
                dict(number=row["number"], sha=row["headSha"], backup=backup.name)
            ),
        )
    except BaseException:
        reset(core, backup)
        raise


def run(core, args):
    if not args or args[0] not in ("check", "verify", "apply", "rollback"):
        raise ValueError("Use tide update check | verify | apply SHA | rollback")
    root = core.ROOT / "updates"
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (root / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        file = root / "state.json"
        state = json.loads(file.read_text()) if file.is_file() else {"number": 0}
        if args[0] in ("apply", "rollback") and (
            os.geteuid() == 0
            or os.getenv("HYPRLAND_INSTANCE_SIGNATURE")
            or os.getenv("WAYLAND_DISPLAY")
        ):
            raise ValueError("Log out of Hyprland. Run as your normal user from a TTY.")
        if args == ["rollback"]:
            if not re.fullmatch("before-[a-zA-Z0-9_-]+", state.get("backup", "")):
                raise ValueError("No rollback")
            reset(core, root / state.pop("backup"))
            core.atomic(file, json.dumps(state))
            print(
                "Previous launcher and configuration restored. The update counter was retained."
            )
            return
        row = latest()
        sha = row["headSha"]
        print(f"Build {row['number']}   ·   {sha}", flush=True)
        if args == ["check"]:
            print(
                "Already applied or superseded."
                if row["number"] <= state["number"]
                else "Candidate available. Verification required."
            )
            return
        if args != ["verify"] and args != ["apply", sha]:
            raise ValueError("Review the latest build and supply its complete SHA.")
        if args[0] == "apply" and row["number"] <= state["number"]:
            raise ValueError("Refusing to replay or downgrade a signed build")
        with tempfile.TemporaryDirectory(dir=root) as folder:
            source = stage(row, Path(folder))
            print("Verified GitHub provenance and inspected archive.", flush=True)
            if args[0] == "apply":
                apply(core, row, source, root)


def page(win, v):
    from PySide6.QtWidgets import QPlainTextEdit
    from PySide6.QtCore import QProcess
    from studio import label, row

    v.addWidget(label("SIGNED BUILDS    /    GITHUB ACTIONS", "section"))
    info = label(
        "Only check when you choose. Verification downloads the full desktop bundle. No files are installed here. Use a recent authenticated GitHub CLI with attestation support.",
        "note",
    )
    info.setWordWrap(True)
    v.addWidget(info)
    log = QPlainTextEdit()
    log.setReadOnly(True)
    log.setMinimumHeight(210)
    proc = QProcess(log)
    proc.setProcessChannelMode(QProcess.MergedChannels)
    proc.readyReadStandardOutput.connect(
        lambda: log.appendPlainText(
            bytes(proc.readAllStandardOutput()).decode(errors="replace").strip()
        )
    )
    proc.errorOccurred.connect(lambda *_: log.appendPlainText(proc.errorString()))

    def start(action):
        if proc.state() != QProcess.NotRunning:
            return
        log.clear()
        proc.start(str(win.core.BIN), ["update", action])

    v.addLayout(
        row(
            win.btn("Check", lambda: start("check")),
            win.btn("Download and verify", lambda: start("verify"), True),
            win.btn("Cancel", proc.terminate),
        )
    )
    v.addWidget(log)
    v.addWidget(label("FROM A TTY AFTER LOGOUT", "section"))
    v.addWidget(
        label(
            "~/.local/bin/tide update apply FULL_COMMIT_SHA\n~/.local/bin/tide update rollback"
        )
    )
