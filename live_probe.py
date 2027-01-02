"""Read-only except for transient desktop actions in an explicitly marked QA VM."""

import json
import os
from pathlib import Path
import subprocess as sp
import sys
import time
import wave


def run(*args, timeout=25):
    return sp.check_output(args, text=True, timeout=timeout).strip()


def ipc(query):
    return json.loads(run("hyprctl", "-j", query))


def until(label, check, seconds=60):
    end = time.monotonic() + seconds
    error = "timeout"
    while time.monotonic() < end:
        try:
            if result := check():
                print("PASS", label, flush=True)
                return result
        except (OSError, sp.SubprocessError, ValueError) as exc:
            error = str(exc)
        time.sleep(2)
    raise RuntimeError(f"{label}: {error}")


def session():
    runtime = Path(os.environ["XDG_RUNTIME_DIR"])
    for sock in (runtime / "hypr").glob("*/.socket.sock"):
        if not sock.is_socket():
            continue
        os.environ["HYPRLAND_INSTANCE_SIGNATURE"] = sock.parent.name
        for display in runtime.glob("wayland-*"):
            if display.is_socket() and ipc("monitors"):
                os.environ["WAYLAND_DISPLAY"] = display.name
                return True
    return False


def desktop():
    import tide

    state = tide.state()
    assert state["theme"] == "Lagoon" and state["themes"]["Lagoon"]["wall"] == "Coast"
    assert state["flags"]["Keep 1–5"] and tide.services(state)["panel"][0] == "waybar"
    print("PASS Aurelian defaults")
    until("live Hyprland IPC", session, 130)
    until(
        "Waybar, Swaybg, Mako and Hypridle",
        lambda: all(
            sp.run(
                ["pgrep", "-u", str(os.getuid()), "-x", cmd[0]], stdout=sp.DEVNULL
            ).returncode
            == 0
            for cmd in tide.services(state).values()
        ),
    )

    def diagnostics():
        print("Loaded binding example", ipc("binds")[:1])
        run("tide", "doctor", timeout=45)
        print("PASS live doctor and shortcuts")
        assert not tide.config_errors()

    def persistent():
        assert {1, 2, 3, 4, 5}.issubset({w["id"] for w in ipc("workspaces")})
        print("PASS persistent workspaces")

    def switch():
        for n in (2, 1):
            run("hyprctl", "dispatch", f"hl.dsp.focus({{workspace={n}}})")
            until(f"workspace {n}", lambda: ipc("activeworkspace")["id"] == n)

    def pixels():
        from PySide6.QtGui import QImage

        def frame():
            raw = sp.check_output(["grim", "-s", "0.5", "-"], timeout=20)
            image = QImage.fromData(raw)
            if image.width() < 250 or image.height() < 180:
                return False
            colors = {
                image.pixel(x, y)
                for x in range(0, image.width(), 9)
                for y in range(0, image.height(), 9)
            }
            return len(colors) > 128

        until("rendered desktop pixels via grim", frame)

    def open_horizon():
        app = sp.Popen(["tide", "horizon"])
        try:
            until(
                "Horizon window mapped",
                lambda: any(
                    "Horizon" in w.get("title", "") and w.get("mapped")
                    for w in ipc("clients")
                ),
            )
        finally:
            app.terminate()
            app.wait(timeout=10)

    failed = []
    for test in (diagnostics, persistent, switch, pixels, open_horizon):
        try:
            test()
        except Exception as error:
            print("FAILED", test.__name__, repr(error))
            failed.append(test.__name__)
    if not failed:
        print("TIDE_DESKTOP_OK")

    def screens():
        count = len(ipc("monitors"))
        run("hyprctl", "output", "create", "headless", "TIDE-TEST")
        until("second virtual display", lambda: len(ipc("monitors")) == count + 1, 20)
        run("hyprctl", "output", "remove", "TIDE-TEST")
        until("virtual display disconnect", lambda: len(ipc("monitors")) == count, 20)

    def audio():
        until(
            "PipeWire default sink",
            lambda: "Volume" in run("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"),
            20,
        )
        with wave.open("silence.wav", "wb") as f:
            f.setparams((2, 2, 48000, 0, "NONE", "NONE"))
            f.writeframes(bytes(48000))
        run("pw-play", "silence.wav")
        print("PASS silent PCM playback")

    def network():
        assert run("systemctl", "is-active", "NetworkManager") == "active"
        assert sp.run(["systemctl", "is-active", "--quiet", "sshd"]).returncode != 0
        print("PASS NetworkManager active, SSH inactive")

    def lock():
        p = sp.Popen(["hyprlock", "-c", tide.LIVE / "lock.conf"])
        time.sleep(6)
        assert p.poll() is None
        print("TIDE_LOCK_ACTIVE", flush=True)
        assert p.wait(timeout=45) == 0
        assert ipc("monitors")
        print("PASS lock and unlock using live account")

    for test in [screens, audio, network, lock]:
        try:
            test()
        except Exception as error:
            print("INCOMPLETE", test.__name__, repr(error))
    if failed:
        raise RuntimeError(f"Guest checks failed: {failed}")
    print("TIDE_PROBE_DONE")


def welcome():
    os.environ["QT_QPA_PLATFORM"] = "wayland"
    os.execv("/usr/bin/python3", ["python3", "-uEsB", "/opt/tide/install_window.py"])


if __name__ == "__main__":
    if (
        sys.argv[1:] == ["--welcome"]
        and os.geteuid()
        and Path("/run/tide-live").exists()
    ):
        until("desktop", session, 150)
        time.sleep(2)
        welcome()
    if (
        os.geteuid() == 0
        or Path("/sys/class/dmi/id/product_name").read_text().strip() != "TIDE-QA"
    ):
        sys.exit("Requires a disposable TIDE-QA guest")
    os.chdir(Path.home())
    try:
        desktop()
        welcome()
    except Exception:
        for folder in [
            Path(os.environ["XDG_RUNTIME_DIR"]),
            Path.home() / ".cache/hyprland",
            Path.home() / ".local/state/hyprland",
        ]:
            for pattern in ("hypr/*/hyprland.log", "tide-*/services.log", "*.log"):
                for file in sorted(folder.glob(pattern))[-2:]:
                    print(file, file.read_text(errors="replace")[-1800:])
        raise
