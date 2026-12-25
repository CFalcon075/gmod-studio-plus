"""Puts a finished add-on into the addons folder of a game and takes it out again.

The rule: only ever touch what this program put there itself. Two things must agree before a folder is changed:
the program's own list (installed.json next to settings.json) and the marker file inside the folder. The marker alone proves nothing,
because anybody can write one. Of every file the list holds a fingerprint; a file that somebody changed or added is left alone and named.
"""

import contextlib
import hashlib
import json
import os
import re
import secrets
import stat
from pathlib import Path

from . import config, games
from .config import lock, pieces, write
from .fields import GAMES, StudioError
from .project import check_name, is_link

HALF = "This program was stopped while it was putting the add-on in, so a file can be only half there. "
MARKER = "gmod_studio_plus.json"
PREFIX = "studio_"


# ---------------------------------------------------------------- the list

def _records():
    file = config.HOME / "installed.json"
    try:
        records = json.loads(config.read(file))
        for r in records.values():
            if not all(isinstance(r[k], str) for k in ("id", "project", "game_folder", "folder")) or not all(isinstance(h, list) for h in r["files"].values()):
                raise ValueError("an entry is incomplete")
        return records
    except FileNotFoundError:
        return {}
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError) as e:
        raise StudioError(f"{file} is damaged ({type(e).__name__}: {e}). It says which files in the games belong to this program, so nothing is put in or taken out "
                          "until you repair it. If you delete it, take the folders named studio_... out of garrysmod/addons yourself.") from None


def _save(records):
    write(config.HOME / "installed.json", (json.dumps(records, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))


def _key(target):
    return os.path.normcase(str(target))


def _record(records, target, garrysmod, project):
    """What the list says about this folder, or None. A game that was moved or copied is recognised by the number in the marker file."""
    record = records.get(_key(target))
    if record or not (number := _number(target)):
        return record
    for key, old in list(records.items()):
        if old["id"] == number and old["project"] == project:
            if not Path(old["folder"]).is_dir():
                del records[key]
            return {**json.loads(json.dumps(old)), "game_folder": str(garrysmod), "folder": str(target)}
    return None


def _marker(record):
    return (json.dumps({"made_by": "GMod Studio Plus", "id": record["id"], "project": record["project"],
                        "note": "Made by a program. It replaces or removes only the files that it wrote itself."}, indent=1) + "\n").encode("utf-8")


def _number(target):
    try:
        if _is_real(target / MARKER, "file"):
            return json.loads((target / MARKER).read_text(encoding="utf-8-sig")).get("id")
    except (OSError, ValueError, AttributeError, RecursionError):
        pass
    return None


# ---------------------------------------------------------------- looking at the folder

def _fingerprint(data):
    """Of a file at this path, or of these bytes."""
    found = hashlib.sha256()
    for piece in pieces(data):
        found.update(piece)
    return found.hexdigest()


def _half_written(file, new=None):
    """Was this program stopped while it wrote this file? Then it begins like the content new, and nothing comes after that, or only zeros:
    after a power cut Windows can know how long a file is, but not what was in it. Without new: an empty file, or one with only zeros."""
    with open(file, "rb") as f:
        for piece in pieces(new) if new is not None else ():
            there = f.read(len(piece))
            if there != piece:
                if not piece.startswith(there.rstrip(b"\0")):
                    return False
                break
        return not any(rest.strip(b"\0") for rest in iter(lambda: f.read(1 << 20), b""))


def _is_real(path, kind):
    """True for a real folder or file. Links, junctions and other special things are not real."""
    try:
        s = os.lstat(path)
    except FileNotFoundError:
        return False
    if is_link(path):
        raise StudioError(f"{path} is a link to another place. This program does not write through links.")
    if not (stat.S_ISDIR if kind == "folder" else stat.S_ISREG)(s.st_mode):
        raise StudioError(f"{path} is not a {kind}")
    return True


def _state(target, name, known, new=None):
    """What became of a file: "missing", "same" (as this program wrote it, maybe only half) or "changed" by somebody else. known: its fingerprints, new: what comes there now."""
    folder = target
    for part in check_name(name)[:-1]:
        folder = folder / part
        if not _is_real(folder, "folder"):
            return "missing"
    file = target / name
    if not _is_real(file, "file"):
        return "missing"
    if os.lstat(file).st_nlink > 1:  # the same file has a second name somewhere else
        return "changed"
    return "same" if _fingerprint(file) in known or known and _half_written(file, new) else "changed"


def _some(names):
    return ", ".join(names[:10]) + (f" and {len(names) - 10} more" if names[10:] else "")


def _place(garrysmod, project):
    """(the real game folder, our folder in it)"""
    if not re.fullmatch(r"[a-z0-9_]{1,64}", project):
        raise StudioError("give the folder name of the project")
    garrysmod = Path(os.path.realpath(config.full_path(garrysmod)))
    if not _is_real(garrysmod, "folder"):
        raise StudioError(f"the game folder is not there (any more): {garrysmod}")
    _is_real(garrysmod / "addons", "folder")
    return garrysmod, garrysmod / "addons" / f"{PREFIX}{project}"


def _contents(target):
    """All files and links in the folder and below. Empty folders do not count, nothing of anybody can be lost there."""
    out = []
    for where, folders, found in os.walk(target):
        links = [f for f in folders if is_link(Path(where) / f)]
        folders[:] = [f for f in folders if f not in links]
        out += [(Path(where) / f).relative_to(target).as_posix() for f in found + links]
    return sorted(out)


def _ours(target, record):
    """Raises unless this program made the folder."""
    if not _contents(target):
        return
    if record:
        if _is_real(target / MARKER, "file"):
            if _number(target) == record["id"] or _half_written(target / MARKER, _marker(record)):
                return
        elif record.get("leaving"):
            return
    raise StudioError(f"{target} is there already, but this program did not put it there, so it is left alone. Move or rename that folder first.")


def _tidy(target, names):
    """Remove folders that are empty now, but only those that held files of ours."""
    for folder in sorted({parent for n in names for parent in (target / n).parents if target in parent.parents}, key=lambda f: -len(f.parts)):
        with contextlib.suppress(OSError, StudioError):  # not empty, or not ours
            if _is_real(folder, "folder"):
                folder.rmdir()


def _remove(target, names):
    """names: {file name: fingerprints}. Returns (removed, left alone because somebody changed them)."""
    gone, kept = [], []
    for name, known in sorted(names.items()):
        now = _state(target, name, known)  # looked at right before, so that nothing changed meanwhile is lost
        if now == "same":
            (target / name).unlink()
            gone.append(name)
        elif now == "changed":
            kept.append(name)
    _tidy(target, names)
    return gone, kept


# ---------------------------------------------------------------- putting in and taking out

def put(garrysmod, project, new, source=""):
    """new: the answer of export.files(). source: the project's own folder. Writes only files that differ. Returns what was done."""
    new = {n.lower(): data for n, data in new.items()}
    for name in new:
        if check_name(name)[0] == MARKER:
            raise StudioError(f"the name {MARKER} is used by the program itself")
    with lock(config.HOME / "installed.lock"):
        records = _records()
        garrysmod, target = _place(garrysmod, project)
        record = _record(records, target, garrysmod, project)
        there = _is_real(target, "folder")
        if there:
            _ours(target, record)
        if record and there and record.get("source", source) != source and not record.get("out") and Path(record["source"]).is_dir():
            raise StudioError(f"another add-on with the same name is in this game. It was made in {record['source']}. Take that one out first.")
        first = not there or not record or bool(record.get("out")) or record.get("unfinished") == "new"  # stopped the first time, so the game does not know it yet
        if not record or not there:
            record = {"id": secrets.token_hex(16), "project": project, "game_folder": str(garrysmod), "folder": str(target), "files": {}}
        known, stopped = record["files"], HALF if record.get("unfinished") else ""
        if foreign := sorted(n for n, data in new.items() if _state(target, n, known.get(n, ()), data) == "changed"):
            raise StudioError(f"in {target} these files are different from what this program wrote: {_some(foreign)}. Nothing was changed. {stopped}"
                              "Copy what you want to keep into the add-on, delete those files there, then try again.")
        # Written down before the first file, with the old and the new fingerprint, so that a crash in the middle leaves nothing unknown behind.
        prints = {n: _fingerprint(d) for n, d in new.items()}
        record = {**{k: v for k, v in record.items() if k not in ("leaving", "out")}, "unfinished": "new" if first else True, "source": source,
                  "files": {**known, **{n: [*known.get(n, ()), h] for n, h in prints.items()}}}
        records[_key(target)] = record
        _save(records)
        target.mkdir(parents=True, exist_ok=True)
        if _number(target) != record["id"]:
            _write(target / MARKER, _marker(record))
        written = []
        for name, data in sorted(new.items()):
            now, file = _state(target, name, record["files"][name], data), target / name
            if now == "changed":
                raise StudioError(f"{file} was changed by somebody else just now, so it was left alone and the update is not finished. Copy what you want to keep, then try again.")
            if now == "missing" or _fingerprint(file) != prints[name]:
                file.parent.mkdir(parents=True, exist_ok=True)
                if _write(file, data) != prints[name]:
                    file.unlink()
                    raise StudioError(f"{name} was changed in the project just now, so the update is not finished. Try again.")
                written.append(name)
        gone, kept = _remove(target, {n: h for n, h in known.items() if n not in new})
        record["files"] = {**{n: known[n] for n in kept}, **{n: [h] for n, h in prints.items()}}
        del record["unfinished"]
        _save(records)
    note = f"Some files do not belong to the add-on any more, but they are different from what this program wrote, so they are still there. {stopped}Delete them if nobody needs them." if kept else ""
    return {"folder": str(target), "new": first, "written": written, "removed": gone, "left_alone": kept, "note": note}


def _write(file, data):
    """In place, because GMod 13 does not notice files that are swapped by renaming. A half-written file is removed again. Returns the fingerprint of what is in it now."""
    found = hashlib.sha256()
    try:
        with open(file, "wb") as f:
            for piece in pieces(data):
                f.write(piece)
                found.update(piece)
    except OSError:
        with contextlib.suppress(OSError):
            file.unlink()
        raise
    return found.hexdigest()


def take_out(garrysmod, project):
    """Remove what put() wrote. Files of others stay, and then the folder stays too."""
    with lock(config.HOME / "installed.lock"):
        records = _records()
        garrysmod, target = _place(garrysmod, project)
        record = _record(records, target, garrysmod, project)
        if not record or record.get("out"):
            raise StudioError(f"this program did not put the add-on into {garrysmod / 'addons'}, so there is nothing to take out")
        note, gone, others = "", [], []
        if not _is_real(target, "folder"):
            note = "The folder was already gone."
        else:
            _ours(target, record)
            if record.get("unfinished") and (half := sorted(n for n, known in record["files"].items() if _state(target, n, known) == "changed")):
                raise StudioError(f"in {target} these files are different from what this program wrote: {_some(half)}. Nothing was removed. {HALF}"
                                  "Put the add-on in once more and then take it out. Or copy what you want to keep, delete those files there, then try again.")
            record["leaving"] = True  # from here on the marker may be missing, if this is stopped in the middle
            records[_key(target)] = record
            _save(records)
            gone, kept = _remove(target, record["files"])
            others = [n for n in _contents(target) if n != MARKER]
            if others:
                # The folder stays, with the marker, so that the add-on can be put in again later.
                records[_key(target)] = {**{k: v for k, v in record.items() if k not in ("leaving", "unfinished")}, "out": True, "files": {n: record["files"][n] for n in kept}}
                _save(records)
                return {"folder": str(target), "removed": gone, "left_alone": others,
                        "note": "Things that somebody else changed or added were left alone, so the folder is still there."}
            (target / MARKER).unlink(missing_ok=True)
            try:
                for where, _, _ in os.walk(target, topdown=False):
                    os.rmdir(where)
            except OSError:
                note = "The empty folder is still there, because another program is using it. You can delete it."
        records.pop(_key(target), None)
        _save(records)
    return {"folder": str(target), "removed": gone, "left_alone": others, "note": note}


def installed(project=""):
    """Everything this program has put into games."""
    out = []
    for record in _records().values():
        if (not project or record["project"] == project) and not record.get("out"):
            there = Path(record["folder"]).is_dir()
            out.append({"project": record["project"], "folder": record["folder"], "game_folder": record["game_folder"], "there": there,
                        "note": "" if there else "This folder is not there any more. The game may have been removed or its drive is not connected."})
    return out


def how_to_reload(game, new):
    """What to do in the game now. game: the answer of games.look_at()."""
    if game["game"] == "gmod13":
        return ("Start the game, or start it again if it is running: a new add-on is found when the game starts." if new else
                "If the game is running, it reads the changed files again by itself after a moment. If something still looks old, load the map again.")
    text = "Start the game, or start it again if it is running: a new add-on is found when the game starts."
    if new:
        return text
    if (game["build"] or 0) >= 39:
        return ("If the game is running, open its console and type lua_reloadents, then lua_reloadents_cl. That should read the changed weapons and entities again. "
                "Nobody has tried yet whether it picks up everything, so load the map again if something still looks old.")
    return "Load the map again, or start the game again, to see the change."


def check_game(folder, wanted):
    """The game in this folder, if an add-on for `wanted` fits into it."""
    game = games.look_at(folder)
    if game["game"] != wanted:
        raise StudioError(f"this add-on is for {GAMES[wanted]}, but in {game['folder']} there is {game['version']}. They cannot use each other's add-ons.")
    return game
