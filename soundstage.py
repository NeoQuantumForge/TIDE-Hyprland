"""Local music library, playback and read-only metadata from desktop players."""

from pathlib import Path
import json, random, re, time, shutil
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtCore import QUrl, QTimer, QObject, Signal, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtMultimedia import (
    QAudioOutput,
    QMediaPlayer,
    QMediaMetaData,
    QMediaDevices,
)
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QComboBox,
    QFileDialog,
    QListWidget,
    QListWidgetItem,
    QCheckBox,
    QSlider,
    QLineEdit,
    QInputDialog,
    QMessageBox,
    QSpinBox,
    QAbstractItemView,
)
import panel, pinboard, players
from studio import button, label, row

AUDIO = (
    ".mp3",
    ".ogg",
    ".flac",
    ".m4a",
    ".wav",
    ".opus",
    ".aac",
    ".oga",
    ".wma",
    ".aiff",
)


def songs(files):
    return list(
        dict.fromkeys(
            str(Path(f).absolute())
            for f in files
            if Path(f).suffix.lower() in AUDIO
            and Path(f).is_file()
            and not any(x in str(f) for x in "\r\n\0")
        )
    )


def m3u(path):
    path = Path(path)
    if path.stat().st_size > 4_000_000:
        raise ValueError("Playlist too large")
    return songs(
        path.parent / x
        for x in path.read_text(encoding="utf-8-sig").splitlines()
        if x and not x.startswith("#") and "://" not in x
    )


def image(path):
    if path:
        try:
            return QPixmap.fromImage(pinboard.read(path))
        except (OSError, ValueError):
            pass
    return QPixmap()


def read_remote(name):
    args = ["playerctl"] + (["--player=" + name] if name else [])
    fmt = "\x1f".join(
        "{{" + key + "}}"
        for key in [
            "status",
            "artist",
            "title",
            "album",
            "mpris:artUrl",
            "position",
            "mpris:length",
            "playerName",
            "volume",
        ]
    )
    raw = panel.read(*args, "metadata", "--format", fmt) or ""
    fields = raw.split("\x1f")
    if len(fields) != 9:
        return {}
    st, artist, title, album, url, pos, length, player, volume = fields

    def val(n):
        try:
            return max(0, int(float(n) / 1000))
        except (ValueError, OverflowError):
            return 0

    u = QUrl(url)
    return dict(
        artist=artist,
        title=title,
        album=album,
        playing=st == "Playing",
        position=val(pos),
        length=val(length),
        player=player,
        volume=val(volume and str(float(volume) * 100000))
        if re.fullmatch(r"[0-9]+(?:[.][0-9]+)?", volume)
        else None,
        art=u.toLocalFile() if u.isLocalFile() and not u.host() else "",
    )


def stamp(ms):
    m, s = divmod(max(0, int(ms)) // 1000, 60)
    return f"{m}:{s:02}"


class Deck(QObject):
    changed = Signal()

    def __init__(self, core):
        super().__init__()
        self.core = core
        self.path = core.ROOT / "listening.json"
        self.data = dict(
            face="Vinyl",
            animate=True,
            lists={"Queue": []},
            covers={},
            pictures={},
            likes=[],
            volume=65,
            repeat="Off",
            shuffle=False,
            active="Queue",
            speed=100,
            source="Local",
            device="",
            selection={},
        )
        if self.path.is_file():
            self.data.update(json.loads(self.path.read_text()))
        self.player = QMediaPlayer(self)
        self.out = QAudioOutput(self)
        self.player.setAudioOutput(self.out)
        self.out.setVolume(self.data["volume"] / 100)
        self.player.setPlaybackRate(self.data["speed"] / 100)
        self.player.mediaStatusChanged.connect(self.status)
        self.player.errorOccurred.connect(lambda e, msg: self.error(msg))
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.job = None
        self.remote = {}
        self.player.metaDataChanged.connect(self.invalidate)
        self.path_cache = None
        self.cached = QPixmap()
        self.message = ""
        self.until = 0
        self.poll = QTimer(self)
        self.poll.timeout.connect(self.tick)
        self.poll.start(480)
        self.device(self.data["device"])

    @property
    def tracks(self):
        return self.data["lists"][self.data["active"]]

    @property
    def track(self):
        path = self.data["selection"].get(self.data["active"])
        return path if path in self.tracks else next(iter(self.tracks), "")

    @property
    def local(self):
        return self.data["source"] == "Local"

    @property
    def playing(self):
        return (
            self.player.isPlaying() if self.local else self.remote.get("playing", False)
        )

    @property
    def position(self):
        return self.player.position() if self.local else self.remote.get("position", 0)

    @property
    def length(self):
        return self.player.duration() if self.local else self.remote.get("length", 0)

    def device(self, uid):
        for dev in QMediaDevices.audioOutputs():
            if bytes(dev.id()).hex() == uid:
                self.out.setDevice(dev)
                return
        self.out.setDevice(QMediaDevices.defaultAudioOutput())

    def save(self):
        self.core.atomic(self.path, json.dumps(self.data))
        self.path_cache = None
        self.changed.emit()

    def error(self, msg):
        self.message = msg
        self.changed.emit()

    def tick(self):
        if self.until and time.monotonic() >= self.until:
            self.until = 0
            if self.playing:
                self.command("pause")
        if self.job and self.job.done():
            source, j = self.job.result() if not self.job.exception() else ("", {})
            if source == self.data["source"]:
                self.remote = j
            self.job = None
        if not self.local and not self.job:
            source = self.data["source"]
            self.job = self.worker.submit(
                lambda: (
                    source,
                    read_remote("" if source == "MPRIS Auto" else source[6:]),
                )
            )
        self.changed.emit()

    def select_source(self, name):
        if name == self.data["source"]:
            return
        self.player.pause()
        self.remote = {}
        self.data["source"] = name
        self.save()

    def choose(self, name):
        if name not in self.data["lists"]:
            raise ValueError("Unknown playlist")
        self.player.stop()
        self.player.setSource(QUrl())
        self.data["active"] = name
        self.save()

    def select(self, path, play=True):
        if path not in self.tracks:
            return
        self.message = ""
        self.data["selection"][self.data["active"]] = path
        if (
            play
            and self.local
            and self.data.get("counts")
            and not self.core.state()["plus"]["enabled"]["private"]
        ):
            plays = self.data.setdefault("plays", {})
            plays[path] = plays.get(path, 0) + 1
        self.player.setSource(QUrl.fromLocalFile(path))
        self.save()
        if play and self.local:
            self.player.play()

    def info(self):
        if not self.local:
            return (
                self.remote.get("title") or "Waiting for player",
                self.remote.get("artist") or self.remote.get("player", ""),
                self.remote.get("album", ""),
            )
        meta = self.player.metaData()

        def value(k):
            return (
                meta.stringValue(getattr(QMediaMetaData.Key, k))
                if self.player.source().toLocalFile() == self.track
                else ""
            )

        return (
            value("Title") or Path(self.track).stem or "Choose a track",
            value("ContributingArtist") or value("AlbumArtist") or "Local library",
            value("AlbumTitle") or self.data["active"],
        )

    def invalidate(self):
        self.path_cache = None

    def artwork(self):
        d = self.data
        path = (
            d["pictures"].get(self.track, "")
            if self.local
            else self.remote.get("art", "")
        )
        cover = d["covers"].get(d["active"], "")
        meta = self.player.metaData()
        embedded = (
            meta.value(QMediaMetaData.Key.CoverArtImage)
            if self.local
            and self.track
            and self.track == self.player.source().toLocalFile()
            else None
        )
        key = (self.track, path, cover, embedded is not None, self.local)
        if self.path_cache != key:
            self.path_cache = key
            self.cached = image(path)
            if self.cached.isNull() and embedded is not None:
                self.cached = QPixmap.fromImage(embedded)
            if self.cached.isNull():
                self.cached = image(cover)
            if self.cached.isNull() and self.local and self.track:
                for n in ("cover.jpg", "folder.jpg", "cover.png", "cover.webp"):
                    self.cached = image(Path(self.track).with_name(n))
                    if not self.cached.isNull():
                        break
        return self.cached

    def status(self, status):
        if status == QMediaPlayer.EndOfMedia and self.local:
            QTimer.singleShot(0, lambda: self.next(1, True))

    def next(self, step, end=False):
        if not self.tracks:
            return
        i = self.tracks.index(self.track)
        if end and self.data["repeat"] == "One":
            self.player.setPosition(0)
            self.player.play()
            return
        if self.data["shuffle"] and len(self.tracks) > 1:
            i = random.choice([j for j in range(len(self.tracks)) if j != i])
        elif end and i + 1 == len(self.tracks) and self.data["repeat"] == "Off":
            return
        else:
            i = (i + step) % len(self.tracks)
        self.select(self.tracks[i])

    def command(self, cmd, n=0):
        if not self.local:
            name = self.data["source"][6:].replace("Auto", "")
            args = ["playerctl"] + (["--player=" + name] if name else []) + [cmd]
            if cmd == "position":
                args.append(str(n / 1000))
            if cmd == "volume":
                args.append(str(n / 100))
            if not shutil.which("playerctl"):
                return self.error("Install playerctl to control other players")
            self.core.open_app(args)
        elif cmd == "volume":
            self.data["volume"] = n
            self.out.setVolume(n / 100)
            self.save()
        elif cmd == "position":
            self.player.setPosition(n)
        elif cmd in ["previous", "next"]:
            self.next(1 if cmd == "next" else -1)
        elif cmd == "pause" or self.playing:
            self.player.pause()
        elif not self.track:
            self.error("Add local songs or select a desktop player.")
        elif self.player.source().toLocalFile() != self.track:
            self.select(self.track)
        else:
            self.player.play()

    def close(self):
        self.poll.stop()
        self.player.stop()
        self.worker.shutdown(wait=False, cancel_futures=True)


def slider(limit, value):
    s = QSlider(Qt.Horizontal)
    s.setRange(0, limit)
    s.setValue(value)
    return s


class Listening(QWidget):
    def __init__(self, deck, tiles):
        super().__init__()
        self.deck = deck
        self.tiles = tiles
        d = deck.data
        layout = QHBoxLayout(self)
        left = QVBoxLayout()
        right = QVBoxLayout()
        layout.addLayout(left, 4)
        layout.addLayout(right, 5)
        self.face = QComboBox()
        self.face.addItems(players.FACES)
        self.face.setCurrentText(d["face"])
        animate = QCheckBox("Motion")
        animate.setChecked(d["animate"])
        self.cover = tiles.sample(self.face.currentText(), 345, 255)
        self.cover.c["rotate"] = animate.isChecked()
        self.motion = QTimer(self)
        self.motion.timeout.connect(self.cover.update)

        def choose(*_):
            self.cover.c.update(
                kind=self.face.currentText(), rotate=animate.isChecked()
            )
            d.update(face=self.face.currentText(), animate=animate.isChecked())
            deck.save()
            self.cover.update()

        def pin_face():
            tile = tiles.add(self.face.currentText())
            tiles.change(tile, "rotate", animate.isChecked())

        self.face.currentTextChanged.connect(choose)
        animate.toggled.connect(choose)
        left.addLayout(row(self.face, animate, button("Pin player", pin_face)))
        left.addWidget(self.cover, 1)
        self.title = label("", "title")
        self.title.setWordWrap(True)
        self.artist = label("", "note")
        left.addWidget(self.title)
        left.addWidget(self.artist)
        self.seek = slider(10000, 0)
        self.seek.sliderReleased.connect(
            lambda: deck.command(
                "position", int(deck.length * self.seek.value() / 10000)
            )
        )
        self.elapsed = label("", "note")
        self.total = label("", "note")
        left.addWidget(self.seek)
        left.addLayout(row(self.elapsed, None, self.total))
        self.toggle = button("Play", lambda: deck.command("play-pause"), "main")
        self.heart = button("♡", self.like)
        left.addLayout(
            row(
                button("Previous", lambda: deck.command("previous")),
                self.toggle,
                button("Next", lambda: deck.command("next")),
                self.heart,
            )
        )
        self.vol = slider(100, d["volume"])
        self.vol.sliderReleased.connect(
            lambda: deck.command("volume", self.vol.value())
        )
        self.level = label("")
        left.addLayout(row(label("Volume"), self.vol, self.level))
        self.source = QComboBox()
        self.players()
        self.source.currentTextChanged.connect(deck.select_source)
        right.addLayout(
            row(
                label("SOURCE", "section"), self.source, button("Refresh", self.players)
            )
        )
        self.playlist = QComboBox()
        self.playlist.addItems(d["lists"])
        self.playlist.setCurrentText(d["active"])
        self.playlist.currentTextChanged.connect(self.choose)
        right.addLayout(
            row(
                label("PLAYLIST", "section"),
                self.playlist,
                button("New", self.new),
                button("Delete", self.delete),
            )
        )
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filter by name or folder")
        self.search.textChanged.connect(self.filter)
        self.likes = QCheckBox("Liked")
        self.likes.toggled.connect(self.filter)
        right.addLayout(row(self.search, self.likes))
        self.queue = QListWidget()
        self.queue.setDragDropMode(QAbstractItemView.InternalMove)
        self.queue.model().rowsMoved.connect(self.reorder)
        self.queue.itemActivated.connect(self.activate)
        right.addWidget(self.queue, 1)
        right.addLayout(
            row(
                button("+ Songs", self.add),
                button("Folder", self.folder),
                button("Remove", self.remove),
                button("Import", self.import_list),
                button("M3U", self.export),
            )
        )
        right.addLayout(
            row(
                button("Song art", lambda: self.set_art(False)),
                button("Playlist art", lambda: self.set_art(True)),
                button("Pin song", self.pin),
                button("Pin playlist", self.pin_list),
            )
        )
        shuffle = QCheckBox("Shuffle")
        shuffle.setChecked(d["shuffle"])
        shuffle.toggled.connect(lambda on: self.option("shuffle", on))
        repeat = QComboBox()
        repeat.addItems(["Off", "One", "All"])
        repeat.setCurrentText(d["repeat"])
        repeat.currentTextChanged.connect(lambda x: self.option("repeat", x))
        speed = QSpinBox()
        speed.setRange(50, 200)
        speed.setSuffix(" %")
        speed.setValue(d["speed"])
        speed.valueChanged.connect(
            lambda n: (deck.player.setPlaybackRate(n / 100), self.option("speed", n))
        )
        right.addLayout(row(shuffle, label("Repeat"), repeat, label("Rate"), speed))
        devices = QComboBox()
        devices.addItem("System default", "")
        for device in QMediaDevices.audioOutputs():
            devices.addItem(device.description(), bytes(device.id()).hex())
        devices.setCurrentIndex(max(0, devices.findData(d["device"])))
        devices.currentIndexChanged.connect(
            lambda i: (
                deck.device(devices.currentData()),
                self.option("device", devices.currentData()),
            )
        )
        right.addLayout(row(label("Local output"), devices))
        sleep = QSpinBox()
        sleep.setRange(0, 720)
        sleep.setSuffix(" min")
        sleep.setValue(30)
        self.sleep_status = label("", "note")
        right.addLayout(
            row(
                label("Sleep"),
                sleep,
                button("Set", lambda: self.sleep(sleep.value())),
                button("Clear", lambda: self.sleep(0)),
                self.sleep_status,
            )
        )
        self.status = label("", "note")
        self.status.setWordWrap(True)
        right.addWidget(self.status)
        deck.changed.connect(self.refresh)
        self.reload()

    def sleep(self, minutes):
        self.deck.until = time.monotonic() + minutes * 60 if minutes else 0

    def option(self, key, x):
        self.deck.data[key] = x
        self.deck.save()

    def players(self):
        names = ["Local", "MPRIS Auto"] + [
            "MPRIS " + n
            for n in (panel.read("playerctl", "-l") or "").splitlines()
            if n
        ]
        old = self.deck.data["source"]
        self.source.blockSignals(True)
        self.source.clear()
        self.source.addItems(list(dict.fromkeys(names + [old])))
        self.source.setCurrentText(old)
        self.source.blockSignals(False)

    def selected(self):
        item = self.queue.currentItem()
        return item.data(Qt.UserRole) if item else ""

    def activate(self, item):
        self.source.setCurrentText("Local")
        self.deck.select(item.data(Qt.UserRole))

    def choose(self, name):
        if name:
            self.deck.choose(name)
            self.reload()

    def new(self):
        name, ok = QInputDialog.getText(self, "New playlist", "Playlist name")
        name = name.strip()
        if ok and name and len(name) <= 80 and name not in self.deck.data["lists"]:
            self.deck.data["lists"][name] = []
            self.playlist.addItem(name)
            self.playlist.setCurrentText(name)

    def delete(self):
        key = self.deck.data["active"]
        if (
            key == "Queue"
            or QMessageBox.question(
                self,
                "Remove playlist",
                "Remove this playlist? Audio files stay on disk.",
            )
            != QMessageBox.Yes
        ):
            return
        self.playlist.setCurrentText("Queue")
        self.playlist.removeItem(self.playlist.findText(key))
        for field in ["lists", "covers", "selection"]:
            self.deck.data[field].pop(key, None)
        self.deck.save()

    def like(self):
        path = self.deck.track
        likes = self.deck.data["likes"]
        if path:
            if path in likes:
                likes.remove(path)
            else:
                likes.append(path)
            self.deck.save()
            self.filter()

    def reload(self):
        self.queue.clear()
        for i, path in enumerate(self.deck.tracks):
            it = QListWidgetItem(f"{i + 1:02}    {Path(path).stem}")
            it.setData(Qt.UserRole, path)
            it.setToolTip(path)
            self.queue.addItem(it)
            if path == self.deck.track:
                self.queue.setCurrentItem(it)
        self.filter()
        self.refresh()

    def reorder(self, *args):
        t = self.deck
        old = t.track
        t.tracks[:] = [
            self.queue.item(i).data(Qt.UserRole) for i in range(self.queue.count())
        ]
        t.data["selection"][t.data["active"]] = old
        t.save()
        QTimer.singleShot(0, self.reload)

    def filter(self):
        for i in range(self.queue.count()):
            item = self.queue.item(i)
            path = item.data(Qt.UserRole)
            item.setHidden(
                self.search.text().casefold() not in path.casefold()
                or self.likes.isChecked()
                and path not in self.deck.data["likes"]
            )

    def append(self, files):
        self.deck.tracks[:] = list(dict.fromkeys(self.deck.tracks + songs(files)))
        self.deck.save()
        self.reload()

    def add(self):
        self.append(
            QFileDialog.getOpenFileNames(
                self, "Songs", "", "Audio (" + " ".join("*" + x for x in AUDIO) + ")"
            )[0]
        )

    def folder(self):
        p = QFileDialog.getExistingDirectory(self, "Music folder")
        if p:
            self.append(sorted(Path(p).rglob("*")))

    def import_list(self):
        p = QFileDialog.getOpenFileName(
            self, "Import local playlist", "", "Playlists (*.m3u *.m3u8)"
        )[0]
        if (
            p
            and QMessageBox.question(
                self,
                "Local files only",
                "Add local files referenced by this playlist? Only open playlists you trust.",
            )
            == QMessageBox.Yes
        ):
            try:
                self.append(m3u(p))
            except (ValueError, OSError) as e:
                self.deck.error(str(e))

    def export(self):
        p = QFileDialog.getSaveFileName(
            self, "Export playlist", "playlist.m3u8", "Playlist (*.m3u8)"
        )[0]
        if p:
            try:
                self.deck.core.atomic(
                    Path(p), "#EXTM3U\n" + "\n".join(self.deck.tracks) + "\n"
                )
            except OSError as e:
                self.deck.error(str(e))

    def remove(self):
        path = self.selected()
        if path:
            if path == self.deck.track:
                self.deck.player.stop()
                self.deck.player.setSource(QUrl())
            self.deck.tracks.remove(path)
            self.deck.save()
            self.reload()

    def set_art(self, playlist):
        key = self.deck.data["active"] if playlist else self.selected()
        if not key:
            return self.deck.error("Select a song first")
        path = QFileDialog.getOpenFileName(
            self, "Choose local artwork", "", "Images (*.png *.jpg *.jpeg *.webp)"
        )[0]
        if path and not image(path).isNull():
            self.deck.data["covers" if playlist else "pictures"][key] = path
            self.deck.save()

    def pin_list(self):
        d = self.deck.data
        path = d["covers"].get(d["active"])
        if path:
            self.tiles.add("Picture", path)
        else:
            self.deck.error("Choose playlist art first")

    def pin(self):
        d = self.deck.data
        path = (
            d["pictures"].get(self.selected())
            if self.deck.local
            else self.deck.remote.get("art")
        )
        if path:
            self.tiles.add("Picture", path)
        elif self.deck.local and self.selected() != self.deck.track:
            self.deck.error(
                "Select a custom picture or play that song to read embedded artwork."
            )
        elif not self.deck.artwork().isNull():
            t = self.tiles.add("Picture")
            t.pic = self.deck.artwork().copy()
            t.update()
        else:
            self.deck.error("Choose song art or playlist art first")

    def refresh(self):
        t = self.deck
        if (
            t.playing
            and self.cover.isVisible()
            and self.cover.c["rotate"]
            and self.cover.c["kind"] in players.ANIMATED
        ):
            if not self.motion.isActive():
                self.motion.start(40)
        else:
            self.motion.stop()
        title, artist, album = t.info()
        self.title.setText(title[:60])
        self.artist.setText((artist + "   /   " + album)[:66])
        self.toggle.setText("Pause" if t.playing else "Play")
        self.heart.setText("♥" if t.track in t.data["likes"] else "♡")
        self.heart.setEnabled(t.local)
        if not self.seek.isSliderDown():
            self.seek.setValue(round(10000 * t.position / max(t.length, 1)))
        self.elapsed.setText(stamp(t.position))
        self.total.setText(stamp(t.length))
        vol = t.data["volume"] if t.local else t.remote.get("volume")
        if not self.vol.isSliderDown() and vol is not None:
            self.vol.setValue(vol)
        self.level.setText("—" if vol is None else str(vol) + "%")
        self.sleep_status.setText(
            stamp((t.until - time.monotonic()) * 1000) if t.until else "Off"
        )
        self.status.setText(
            t.message
            or (
                f"{len(t.tracks)} local tracks  ·  Drag to reorder. Double-click to play."
                if t.local
                else "External player controls · playlists, likes, output and rate apply to local files."
            )
        )
        self.cover.update()
