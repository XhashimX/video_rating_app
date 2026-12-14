import hashlib
import os

import mutagen
from PySide6.QtCore import QThread, Signal

AUDIO_EXTENSIONS = {
    ".mp3", ".m4a", ".m4b", ".mp4", ".aac", ".opus", ".ogg", ".oga", ".flac",
    ".wav", ".wma", ".webm", ".mka", ".aiff", ".aif", ".amr", ".ac3",
}


def is_audio(path):
    return os.path.splitext(path)[1].lower() in AUDIO_EXTENSIONS


def make_fingerprint(path, size):
    digest = hashlib.sha1()
    digest.update(str(size).encode("ascii"))
    with open(path, "rb") as handle:
        digest.update(handle.read(65536))
        if size > 131072:
            handle.seek(size - 65536)
            digest.update(handle.read(65536))
    return digest.hexdigest()


def _first(value):
    if isinstance(value, (list, tuple)):
        return str(value[0]) if value else ""
    return str(value) if value else ""


def read_metadata(path):
    title = ""
    artist = ""
    duration_ms = 0
    try:
        audio = mutagen.File(path, easy=True)
        if audio is not None:
            if audio.info is not None and getattr(audio.info, "length", None):
                duration_ms = int(audio.info.length * 1000)
            if audio.tags:
                title = _first(audio.tags.get("title"))
                artist = _first(audio.tags.get("artist"))
    except Exception:
        pass
    return title, artist, duration_ms


def inspect_file(path):
    path = os.path.normpath(path)
    stat = os.stat(path)
    title, artist, duration_ms = read_metadata(path)
    return {
        "path": path,
        "name": os.path.splitext(os.path.basename(path))[0],
        "size": stat.st_size,
        "mtime": stat.st_mtime,
        "fingerprint": make_fingerprint(path, stat.st_size),
        "title": title,
        "artist": artist,
        "duration_ms": duration_ms,
    }


class ScanWorker(QThread):
    scan_finished = Signal(object)

    def __init__(self, roots, known, parent=None):
        super().__init__(parent)
        self.roots = list(roots)
        self.known = dict(known)

    def run(self):
        changed = []
        seen = set()
        dirs = []
        for root in self.roots:
            if not os.path.isdir(root):
                continue
            for current, subdirs, files in os.walk(root):
                dirs.append(current)
                for name in files:
                    if not is_audio(name):
                        continue
                    full = os.path.normpath(os.path.join(current, name))
                    key = os.path.normcase(full)
                    if key in seen:
                        continue
                    seen.add(key)
                    try:
                        stat = os.stat(full)
                    except OSError:
                        continue
                    old = self.known.get(key)
                    if old is not None and old[1] == stat.st_size and abs((old[2] or 0) - stat.st_mtime) < 1.0:
                        continue
                    try:
                        changed.append(inspect_file(full))
                    except OSError:
                        seen.discard(key)
        gone = set()
        for key, value in self.known.items():
            if key not in seen and not os.path.exists(value[0]):
                gone.add(key)
        self.scan_finished.emit({"changed": changed, "seen": seen, "gone": gone, "dirs": dirs})
