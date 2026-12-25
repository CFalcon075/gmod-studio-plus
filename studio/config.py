"""Where the program keeps its things, and its few settings (settings.json)."""

import json
import os
import stat
import time
from contextlib import contextmanager
from pathlib import Path

from .fields import StudioError

PROGRAM = Path(__file__).resolve().parent.parent
HOME = Path(os.environ.get("GMOD_STUDIO_PLUS_HOME", PROGRAM))  # the tests use their own folder
DEFAULTS = {
    "projects_folder": "projects",  # inside the program folder, or a full path
    "author": "",
    "steam_folders": [],            # only needed if Steam is not found by itself
    "content_folders": [],          # more folders with models/ and materials/ in them
    "game_folders": [],             # garrysmod folders that the person chose
}


def is_link(path):
    """True for a link or junction, so for a name that leads to another place. With an entry of os.scandir this is fast even for thousands of files."""
    try:
        s = path.stat(follow_symlinks=False) if isinstance(path, os.DirEntry) else os.lstat(path)
    except OSError:
        return False
    return stat.S_ISLNK(s.st_mode) or bool(getattr(s, "st_reparse_tag", 0) & 0x20000000)  # the bit that Windows sets on all kinds of links


def full_path(path):
    """The full path of a file or folder that a person or an agent named. Network addresses are refused before anybody looks there:
    only asking such an address can already send the user's login name to a stranger."""
    path = str(path).strip().strip('"').removeprefix("\\\\?\\")
    if path.replace("/", "\\").startswith(("\\\\", "\\??\\")):
        raise StudioError("network addresses do not work here. Connect the folder as a drive with its own letter first.")
    if not Path(path).is_absolute():
        raise StudioError(f"give the full path, not {path!r}")
    return Path(path)


@contextmanager
def lock(path):
    """Only one program at a time may change a project, the settings or the list of installed add-ons. The system frees the lock if a program crashes."""
    if is_link(path):  # opening it would make a file at the other place
        raise StudioError(f"{path} is a link to another place. This program does not write through links.")
    with open(path, "a+b") as f:
        deadline = time.monotonic() + 10
        while True:
            try:
                if os.name == "nt":
                    import msvcrt
                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() > deadline:
                    raise StudioError("another program is busy with this, try again") from None
                time.sleep(0.02)
        try:
            yield
        finally:
            if os.name == "nt":
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def read(path):
    """The text of a file that another program may be replacing right now. Windows does not let anybody read it in that moment."""
    for attempt in range(50):
        try:
            return path.read_text(encoding="utf-8")
        except PermissionError:
            if attempt == 49 or path.is_dir():
                raise
            time.sleep(0.02)


def pieces(data):
    """The content of a file, given as bytes or as the path of another file, in pieces. One file of an imported add-on can be larger than the memory."""
    if isinstance(data, bytes):
        yield data
        return
    with open(data, "rb") as f:
        while piece := f.read(1 << 20):
            yield piece


def write(path, data, safe=True):
    """Write a file in one step, so that nobody ever reads half of it. data: see pieces().
    safe: a power cut cannot take it away again. That takes a moment for each file, too long for thousands of them."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.unlink(missing_ok=True)  # never write into something that is there already, it could be a link
    try:
        with open(temporary, "wb") as f:
            f.writelines(pieces(data))
            if safe:
                f.flush()
                os.fsync(f.fileno())
        for attempt in range(50):
            try:
                os.replace(temporary, path)
                return
            except PermissionError:  # Windows: somebody is reading it right now
                if attempt == 49:
                    raise
                time.sleep(0.02)
    except OSError:
        temporary.unlink(missing_ok=True)
        raise


def load():
    file = HOME / "settings.json"
    try:
        saved = json.loads(read(file))
        if not isinstance(saved, dict):
            raise ValueError("it holds no settings")
        wrong = [k for k in DEFAULTS if k in saved and (not isinstance(saved[k], type(DEFAULTS[k])) or isinstance(saved[k], list) and any(not isinstance(v, str) for v in saved[k]))]
        if wrong:
            raise ValueError(f"wrong value for {', '.join(wrong)}")
    except FileNotFoundError:
        saved = {}
    except (ValueError, TypeError, RecursionError) as e:
        raise StudioError(f"{file} is damaged ({e}). Repair it, or delete it to start with the normal settings.") from None
    return {**DEFAULTS, **saved}


def save(changes):
    """changes: {name: value}, or a function that gets the present settings and returns that."""
    HOME.mkdir(parents=True, exist_ok=True)
    with lock(HOME / "settings.lock"):
        return _save(changes(load()) if callable(changes) else changes)


def _save(changes):
    unknown = set(changes) - set(DEFAULTS)
    if unknown:
        raise StudioError(f"unknown setting: {', '.join(sorted(unknown))}. Known: {', '.join(DEFAULTS)}")
    settings = {**load(), **changes}
    write(HOME / "settings.json", (json.dumps(settings, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    return settings


def projects_folder():
    folder = HOME / load()["projects_folder"]
    folder.mkdir(parents=True, exist_ok=True)
    return folder
