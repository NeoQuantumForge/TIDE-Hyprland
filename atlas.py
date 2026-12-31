"""The offline Asterwake collection and the independently downloadable shelves."""

import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
from uuid import uuid4

HERE = Path(__file__).resolve().parent
LIBRARY = Path.home() / ".local/share/tide/collections"
ORIGINALS = "Coast|Orbit|Rain|Shrine|Ronin|Midnight Wash|Sardinia|Koi|Blue Hour|Saturn Rise".split(
    "|"
)
BUILTIN = {
    n: "Wallpapers/Originals/" + n + (".webp" if n in ORIGINALS[4:8] else ".png")
    for n in ORIGINALS
}
FOLDERS = [
    "Asterwake/Coast",
    "Asterwake/Orbit",
    "Asterwake/Rain",
    "Asterwake/Shrine",
    "Ghibli",
    "Anime",
    "Japanese Art",
    "Medieval Knight",
    "Space",
    "Luffy",
    "Cyberpunk",
    "Third Reich",
    "Star Wars",
    "Gotham",
]
for folder in FOLDERS:
    for image in sorted((HERE / "Wallpapers" / folder).glob("*.webp")):
        if image.stem in BUILTIN:
            raise ValueError("Duplicate scene name")
        BUILTIN[image.stem] = image.relative_to(HERE).as_posix()

EXTERNAL = {}
for repo, pack in json.loads((HERE / "sources.json").read_text()).items():
    for folder, path, sha, size in pack["files"]:
        p = PurePosixPath(path)
        dest = PurePosixPath(folder) / p.name
        if (
            dest.is_absolute()
            or ".." in dest.parts
            or p.is_absolute()
            or ".." in p.parts
        ):
            raise ValueError("Unsafe asset path")
        key = "ext-" + hashlib.sha256((repo + "/" + path).encode()).hexdigest()
        EXTERNAL[key] = (repo, pack["revision"], path, sha, size, dest)


def title(key):
    if key in EXTERNAL:
        return EXTERNAL[key][-1].stem.replace("_", " ").replace("-", " ")
    if key in BUILTIN:
        return key
    return "Imported " + key[:8]


def group(key):
    if key in BUILTIN:
        return Path(BUILTIN[key]).parent.relative_to("Wallpapers").as_posix()
    if key in EXTERNAL:
        return str(EXTERNAL[key][-1].parent).replace(
            "Wallpapers/Dynamic-Wallpapers/", "Dynamic "
        )
    return "Imported"


def external_path(key):
    return LIBRARY / EXTERNAL[key][-1]


def movie(key):
    return key in EXTERNAL and EXTERNAL[key][-1].suffix.lower() in (".mp4", ".gif")


def still(key):
    return LIBRARY / ".frames" / (EXTERNAL[key][3] + ".png")


def frame(key):
    path = still(key)
    if not path.resolve().is_relative_to(LIBRARY.resolve()) or path.is_symlink():
        raise ValueError("Unsafe preview path")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(uuid4().hex + ".png")
    try:
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-protocol_whitelist",
                "file",
                "-i",
                str(external_path(key)),
                "-frames:v",
                "1",
                "-vf",
                "scale=w='min(iw,3840)':h=-2",
                str(tmp),
            ],
            check=True,
            timeout=45,
        )
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def counterpart(key):
    """Match the source's inconsistent dash/underscore and case conventions."""
    modes = ("JaKooLit/Dynamic Dark", "JaKooLit/Dynamic Light")
    if group(key) not in modes:
        return None
    dest = modes[1 - modes.index(group(key))]
    base = title(key).casefold().rsplit(" ", 1)[0]
    return next(
        (
            k
            for k in EXTERNAL
            if group(k) == dest and title(k).casefold().rsplit(" ", 1)[0] == base
        ),
        None,
    )
