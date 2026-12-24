"""Finds installed Garry's Mod games and recognises their exact version. Only reads; nothing is ever started or changed here.

The main sign is the build date inside garrysmod/bin/server.dll and client.dll, compared with the release dates in builds.json.
changelog.txt and steam.inf are only extra signs: copies from v129 to v142 all say 129, and real copies are known whose changelog is one version behind.
"""

import json
import os
import re
import struct
import time
from datetime import date, datetime, timezone
from functools import lru_cache
from pathlib import Path

from . import config
from . import content as content_module
from .fields import GAMES, StudioError

FIRST = {"gmod10": 0, "gmod11": 33, "gmod12": 83, "gmod13": 143}
NAMES = {**GAMES, "gmod11": "GMod 11", "gmod9": "GMod 9"}
SEARCH_SECONDS = 3.0
SKIP = {"windows", "program files", "program files (x86)", "programdata", "appdata", "node_modules", "$recycle.bin", "system volume information", "garrysmod", "addons"}


@lru_cache(maxsize=1)
def releases():
    """[(date, build)], oldest first."""
    rows = json.loads((Path(__file__).resolve().parent / "builds.json").read_text(encoding="utf-8"))["builds"]
    return sorted((date.fromisoformat(day), build) for build, day in rows)


def game_of(build):
    return [g for g, first in FIRST.items() if build >= first][-1]


def _game_on(day):
    listed = releases()
    if day > listed[-1][0]:
        return "gmod13"
    return game_of(max((b for d, b in listed if d <= day), default=0))


def built_on(file):
    """The day a Windows program file was made, from its header. None if there is no believable day."""
    try:
        with open(file, "rb") as f:
            head = f.read(4096)
        start = struct.unpack_from("<I", head, 60)[0]
        if head[:2] != b"MZ" or head[start:start + 4] != b"PE\0\0":
            return None
        day = datetime.fromtimestamp(struct.unpack_from("<I", head, start + 8)[0], timezone.utc).date()
    except (OSError, struct.error, OverflowError, ValueError):
        return None
    return day if date(2004, 1, 1) <= day <= date.today() else None


def _text(file, length=2000):
    try:
        with open(file, "rb") as f:
            return f.read(length).decode("utf-8", "replace")
    except OSError:
        return ""


def _folder(path):
    """The garrysmod folder that somebody means: itself, or the game folder around it."""
    path = config.full_path(path)
    if not path.is_dir():
        raise StudioError(f"this folder is not there (any more): {path}")
    for folder in (path, path / "garrysmod", path.parent if path.name.lower() in ("addons", "bin", "lua") else path):
        if (folder / "gameinfo.txt").is_file() and ((folder / "bin").is_dir() or (folder / "lua").is_dir()):
            if "garry" in _text(folder / "gameinfo.txt").lower() or folder.name.lower() == "garrysmod":
                return folder
    raise StudioError(f"there is no Garry's Mod in {path}. Choose its garrysmod folder, the one with gameinfo.txt in it.")


def look_at(path):
    """What is known about one installed game: {folder, game, build, builds, version, sure, why, can_make}."""
    folder = _folder(path)
    real = os.path.realpath(folder)
    if os.path.normcase(real) == os.path.normcase(folder):
        folder = Path(real)  # Steam writes its own path in small letters
    why, builds, sure, exact = [], [], "", ""

    patch = re.search(r"PatchVersion=([\w.\- ]{1,40})", _text(folder / "steam.inf"))
    patch = patch[1].strip() if patch else ""
    days = {}
    for name in ("server.dll", "client.dll"):
        for place in ("bin", "bin/win64"):
            day = built_on(folder / place / name)
            if day:
                days.setdefault(name, day)
    day = max(days.values(), default=None)
    if days:
        why.append(" and ".join(f"{n} was built on {d}" for n, d in days.items()))

    listed = releases()
    last = listed[-1][0]
    if re.fullmatch(r"20\d\d\.\d\d\.\d\d\w*", patch) and (not day or day > last):
        exact, sure = patch, "sure"  # today's Garry's Mod writes its version there
        why.append(f"steam.inf names version {patch}")
    elif day:
        builds = [b for d, b in listed if d == day]
        if builds:
            sure = "sure" if len(builds) == 1 else "nearly sure"
            why.append(f"{_names(builds)} came out on that day")
        elif day > last:
            sure = "sure"
            why.append(f"that is later than the first months of GMod 13 (v{listed[-1][1]}, {last})")
        elif day < listed[0][0]:
            why.append("that is before the first GMod 10")
        else:
            before, after = max(d for d, _ in listed if d < day), min(d for d, _ in listed if d > day)
            builds = [b for d, b in listed if d in (before, after)]
            sure = "not sure"
            why.append(f"that is between {_names([b for d, b in listed if d == before])} ({before}) and {_names([b for d, b in listed if d == after])} ({after})")

    changelog = re.match(r"\ufeff?\s*v?(\d{1,3})\s*(?:\r?\n|$)", _text(folder / "changelog.txt"))
    number = int(changelog[1]) if changelog else None
    if number is not None and number <= listed[-1][1] + 60:
        old = " (that file was not updated after v129, so it says little)" if number == 129 and builds and 129 < max(builds) <= 142 else ""
        why.append(f"changelog.txt starts with {number}{old}")
        if not builds and not exact and not day:
            builds, sure = [number], "a guess"
    toybox = (folder / "bin" / "toybox.dll").is_file()
    if toybox:
        why.append("it has toybox.dll, which came with v92")
        if builds and max(builds) < 92 or builds and min(builds) >= 143:
            sure = "not sure"
    if len(days) == 2 and len({_game_on(d) for d in days.values()}) == 2:
        sure = "not sure"
        why.append("the two files come from different versions of the game")
    if patch and not exact:
        why.append(f"steam.inf says {patch}")

    if exact or (day and day > last):
        game, build = "gmod13", None
    elif builds:
        build = min(builds)  # the older one: what it has, the newer one has too
        game = game_of(build)
    elif "gmod9" in str(folder).lower() or (day and day < listed[0][0]):
        game, build = "gmod9", None
    else:
        game, build, sure = "", None, "unknown"
    version = NAMES.get(game, "Garry's Mod, version unknown")
    if exact:
        version += f", version {exact}"
    elif builds:
        version += f", {_names(builds)}"
    return {"folder": str(folder), "game": game, "build": build, "builds": builds, "version": version, "sure": sure, "why": why, "can_make": game in GAMES}


def _names(builds):
    return " or ".join(f"v{b}" for b in builds)


# ---------------------------------------------------------------- finding

def _steam():
    for steam in content_module.steam_folders():
        apps = steam / "steamapps"
        yield apps / "common" / "GarrysMod" / "garrysmod"
        yield from apps.glob("*/garrysmod/garrysmod")  # where Steam put it before 2013: steamapps/<account name>/garrysmod


def _places():
    """Where people keep games that do not come from Steam: (folder, how deep to look)."""
    home = Path.home()
    for name in ("Desktop", "OneDrive/Desktop", "Documents", "Downloads", "Games"):
        yield home / name, 4
    if os.name == "nt":
        for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
            yield Path(f"{letter}:/Games"), 3
            yield Path(f"{letter}:/SteamLibrary/steamapps/common"), 1


def _search(root, depth, deadline):
    """Folders named garrysmod with a gameinfo.txt. Looks at folder names only and never follows links."""
    todo = [(root, depth)]
    while todo and time.monotonic() < deadline:
        folder, left = todo.pop(0)
        try:
            inside = [e for e in os.scandir(folder) if e.is_dir(follow_symlinks=False) and not (hasattr(e, "is_junction") and e.is_junction())]
        except OSError:
            continue
        for e in inside:
            if e.name.lower() == "garrysmod" and (Path(e.path) / "gameinfo.txt").is_file():
                yield Path(e.path)
            elif left > 1 and e.name.lower() not in SKIP and not e.name.startswith("."):
                todo.append((e.path, left - 1))


def find():
    """Every game that can be found, best known places first. A remembered game that has disappeared is named too."""
    out, seen = [], set()

    def add(folder, remembered):
        try:
            str(folder).encode("utf-8")  # a broken folder name cannot be shown or remembered
            game = look_at(folder)
        except UnicodeError:
            return
        except StudioError as e:
            if remembered:
                out.append({"folder": str(folder), "game": "", "build": None, "builds": [], "version": "Not found", "sure": "", "why": [str(e)], "can_make": False,
                            "missing": True, "remembered": True})
            return
        key = os.path.normcase(os.path.realpath(game["folder"]))
        if key not in seen:
            seen.add(key)
            out.append({**game, "missing": False, "remembered": remembered})

    for folder in config.load()["game_folders"]:
        add(folder, True)
    for folder in _steam():
        if folder.is_dir():
            add(folder, False)
    deadline = time.monotonic() + SEARCH_SECONDS
    for root, depth in _places():
        if root.is_dir():
            for folder in _search(root, depth, deadline):
                add(folder, False)
    return out


def is_remembered(folder):
    return os.path.normcase(folder) in {os.path.normcase(k) for k in config.load()["game_folders"]}


def remember(folder):
    if not is_remembered(folder):
        config.save(lambda now: {"game_folders": [*now["game_folders"], folder]})


def forget(folder):
    known = config.load()["game_folders"]
    left = [k for k in known if os.path.normcase(k) != os.path.normcase(folder)]
    if left == known:
        raise StudioError(f"this game is not remembered: {folder}")
    config.save({"game_folders": left})
