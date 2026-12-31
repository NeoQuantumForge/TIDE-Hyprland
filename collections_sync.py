"""Install the pinned shelves. Only media files are read. Never run upstream code."""

import argparse
import concurrent.futures
import hashlib
import os
import sys
import tempfile
import time
from urllib.parse import quote
from urllib.request import urlopen
from pathlib import Path
import atlas


def digest(path, size):
    h = hashlib.sha1(f"blob {size}\0".encode(), usedforsecurity=False)
    with path.open("rb") as src:
        for block in iter(lambda: src.read(262144), b""):
            h.update(block)
    return h.hexdigest()


def checked(path, size, sha):
    return path.is_file() and path.stat().st_size == size and digest(path, size) == sha


def needs_frame(key, path):
    if atlas.movie(key):
        return True
    from PySide6.QtGui import QImageReader

    reader = QImageReader(str(path))
    size = reader.size()
    return not size.isValid() or size.width() * size.height() > 32_000_000


def fetch(key, verify=False):
    repo, rev, rel, sha, size, dest = atlas.EXTERNAL[key]
    path = atlas.external_path(key)
    if not path.resolve().is_relative_to(atlas.LIBRARY.resolve()) or path.is_symlink():
        raise ValueError(f"Unsafe path {dest}")
    ok = checked(path, size, sha)
    if verify and not ok:
        raise ValueError(f"Missing or damaged file {dest}")
    if not ok:
        url = f"https://raw.githubusercontent.com/{repo}/{rev}/" + quote(rel)
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        for attempt in range(3):
            tmp_path = None
            try:
                with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
                    tmp_path = Path(tmp.name)
                    with urlopen(url, timeout=60) as src:
                        while block := src.read(262144):
                            if tmp.tell() + len(block) > size:
                                raise ValueError("Oversized response")
                            tmp.write(block)
                if not checked(tmp_path, size, sha):
                    raise ValueError("Invalid Git blob or size")
                os.replace(tmp_path, path)
                break
            except (OSError, ValueError):
                if attempt == 2:
                    raise
                time.sleep(2**attempt)
            finally:
                if tmp_path is not None:
                    tmp_path.unlink(missing_ok=True)
    if needs_frame(key, path) and (not ok or not atlas.still(key).is_file()):
        if verify:
            raise ValueError(f"Missing poster {dest}")
        atlas.frame(key)
    if verify:
        from PySide6.QtGui import QImageReader
        from PySide6.QtCore import QSize, Qt

        display = atlas.still(key) if atlas.still(key).is_file() else path
        reader = QImageReader(str(display))
        size = reader.size()
        if not size.isValid() or size.width() * size.height() > 60_000_000:
            raise ValueError("Invalid display size")
        reader.setScaledSize(size.scaled(QSize(320, 320), Qt.KeepAspectRatio))
        if reader.read().isNull():
            raise ValueError(reader.errorString())
    return path


def run(args=None):
    folders = sorted(set(map(atlas.group, atlas.EXTERNAL)))
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--list", action="store_true")
    p.add_argument("--folder", choices=folders, action="append")
    p.add_argument(
        "--verify",
        action="store_true",
        help="Audit existing files without network access",
    )
    opts = p.parse_args(args)
    keys = [
        k for k in atlas.EXTERNAL if not opts.folder or atlas.group(k) in opts.folder
    ]
    if opts.list:
        for group in folders:
            files = [atlas.EXTERNAL[k] for k in keys if atlas.group(k) == group]
            if files:
                print(
                    f"{group:30} {len(files):4}  {sum(f[4] for f in files) / 1e6:8.1f} MB"
                )
        return 0
    print(
        f"{len(keys)} wallpapers · {sum(atlas.EXTERNAL[k][4] for k in keys) / 1e9:.2f} GB · {atlas.LIBRARY}",
        flush=True,
    )
    failures = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        pending = {pool.submit(fetch, k, opts.verify): k for k in keys}
        for i, task in enumerate(concurrent.futures.as_completed(pending), 1):
            try:
                task.result()
            except Exception as exc:
                failures += 1
                print(atlas.EXTERNAL[pending[task]][-1], exc, file=sys.stderr)
            if i % 25 == 0 or i == len(keys):
                print(f"{i}/{len(keys)} checked · {failures} failed", flush=True)
    if failures:
        print(
            "Run the installer again to retry missing or damaged files.",
            file=sys.stderr,
        )
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(run())
