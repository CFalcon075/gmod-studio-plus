"""Projects on disk. One project = one add-on with any number of weapons and entities.

    projects/<folder>/project.json     all settings and parts
    projects/<folder>/source/          your own files, laid out like the add-on (lua/, models/, materials/, sound/)
    projects/<folder>/history/         older states, for undo
    projects/<folder>/built/           finished add-on folders

The window and an AI agent may work on the same project at the same time, so every change happens inside change().
"""

import json
import math
import os
import re
import shutil
import time
from contextlib import contextmanager
from pathlib import Path

from . import config, fields
from .config import is_link, lock, write
from .fields import StudioError
from .look import OWN_WEAPON

FORMAT = 1
KEEP_HISTORY = 100
LARGEST = 5_000_000  # bytes of a project.json
LONGEST = 5000  # letters of a text about the add-on
MOST_ITEMS, MOST_PARTS = 100, 500  # weapons and entities in an add-on, parts in one place
TEXT_FILES = (".lua", ".txt", ".vmt")
OTHER_FILES = (".mdl", ".vvd", ".vtx", ".phy", ".ani", ".vtf", ".wav", ".mp3", ".pcf")
TOP_FOLDERS = ("lua", "models", "materials", "sound", "particles", "data", "settings", "scripts")
# What else GMod 13 takes. This is the list of files that may go to the Workshop, from AddonWhiteList.h in https://github.com/Facepunch/gmad
_CONTENT = (r"(?:scenes/.+\.vcd|particles/.+\.pcf|resource/fonts/.+\.ttf|scripts/vehicles/.+\.txt|resource/localization/.+/.+\.properties|maps/.+\.(?:bsp|nav|ain)|maps/thumb/.+\.png|"
            r"sound/.+\.(?:wav|mp3|ogg)|materials/.+\.(?:vmt|vtf|png|jpe?g)|materials/colorcorrection/.+\.raw|models/.+\.(?:mdl|phy|ani|vvd|vtx))")
WORKSHOP_FILES = re.compile(rf"lua/.+\.lua|maps/.+\.lmp|(?:gamemodes/.+/content/)?{_CONTENT}|gamemodes/[^/]+/[^/]+\.(?:txt|fgd)|gamemodes/.+/(?:logo|icon24)\.png|"
                            r"gamemodes/.+/(?:gamemode|entities/(?:effects|weapons|entities))/.+\.lua|gamemodes/.+/backgrounds/.+\.(?:png|jpe?g)|"
                            r"data_static/.+\.(?:txt|dat|json|xml|csv)|shaders/fxc/.+\.vcs")
READABLE = (*TEXT_FILES, ".properties", ".json", ".xml", ".csv", ".fgd")
LONGEST_NAME = 250
LARGEST_TEXT = 2_000_000  # bytes of a text file that can be shown and changed
WESTERN = "".join(bytes([b]).decode("cp1252", "ignore") or chr(b) for b in range(256))  # what a letter was in most files from before UTF-8
WRITTEN_BY_PROGRAM = ("settings.lua", "look.lua")
WINDOWS_DEVICES = {"con", "prn", "aux", "nul", "conin$", "conout$", *(f"{n}{i}" for n in ("com", "lpt") for i in "123456789\u00b9\u00b2\u00b3")}  # the same as in Python's ntpath.isreserved()
RESERVED = {"weapon_base", "gmod_tool", "gmod_camera", "base_gmodentity", "base_entity", "base_anim", "weapon_pistol", "weapon_357", "weapon_smg1",
            "weapon_ar2", "weapon_fists", "weapon_medkit", "weapon_flechettegun", "weapon_shotgun", "weapon_crowbar", "weapon_rpg", "weapon_frag", "weapon_crossbow", "weapon_physcannon", "weapon_physgun"}


def folder_name(text):
    name = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:40]
    if not name:
        raise StudioError(f"{text!r} needs at least one letter or number")
    return name if name[0].isalpha() and name not in WINDOWS_DEVICES else "addon_" + name


def check_name(name):
    """The parts of a relative file name that cannot lead anywhere else, on Windows and on Linux."""
    parts = name.split("/")
    try:
        name.encode("utf-8")
    except UnicodeError:
        raise StudioError(f"{name!r} has a broken character in it") from None
    if (not name or "\\" in name or any(p in ("", ".", "..") or re.search(r'[<>:"|?*\x00-\x1f]|~\d', p) or p != p.rstrip(" .") or p.split(".")[0].rstrip(" ").lower() in WINDOWS_DEVICES
                                         for p in parts)):
        raise StudioError(f"{name!r} is not a file name that may go into an add-on")
    return parts


def same_time(old, new):
    """Give a copy the time of the file that it was made from, because Project.changed() goes by that."""
    s = old.stat()
    os.utime(new, ns=(s.st_atime_ns, s.st_mtime_ns))


def takes_more(data):
    """GMod 13 and add-ons that were made somewhere else (import_addon) have more kinds of files and all kinds of names."""
    return data["game"] == "gmod13" or "imported" in data


def on_the_list(name):
    """May a file with this name, in small letters, go to the Workshop?"""
    return len(name) <= LONGEST_NAME and WORKSHOP_FILES.fullmatch(name) is not None


def decode(data):
    """The text of a file, with a plain \n at the end of every line."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = "".join(WESTERN[b] for b in data)
    return text.replace("\r\n", "\n")


def read_text(file):
    size = file.stat().st_size
    if size > LARGEST_TEXT:
        raise StudioError(f"{file.name} has {size / 1e6:.1f} MB. This program shows and changes only texts of up to {LARGEST_TEXT // 1_000_000} MB")
    return decode(file.read_bytes())


def encode(text, old=b""):
    """The other way round. Line ends and the way of writing letters stay as they are in the old file, so that only the change itself is different.
    A file with two kinds of line ends gets one kind; to the game that is all the same."""
    text = text.replace("\r\n", "\n")
    if b"\r\n" in old:
        text = text.replace("\n", "\r\n")
    try:
        old.decode("utf-8")
    except UnicodeDecodeError:
        if set(text) <= set(WESTERN):
            return bytes(map({letter: b for b, letter in enumerate(WESTERN)}.get, text))
    return text.encode("utf-8")


def real_path(root, name):
    """root/name, if no part of it is a link."""
    path = root
    for part in ("", *check_name(name)):
        path = path / part
        if is_link(path):
            raise StudioError(f"{path} is a link to another place. This program does not write through links.")
    return path


def _clean(data, trouble):
    """The content of project.json. The file may come from a stranger, so every value is checked as if somebody had just typed it in."""
    try:
        if data["format"] != FORMAT:
            raise StudioError("it was made by a different version of this program")
        if not isinstance(data["game"], str) or data["game"] not in fields.GAMES:
            raise StudioError("it is for an unknown game")
        out = {"format": FORMAT, "revision": int(data["revision"]), "name": _text(data["name"][:LONGEST]), "game": data["game"],  # older versions of this program stored longer texts
               "info": {k: _text(data["info"][k][:LONGEST]) for k in ("author", "version", "description")}, "items": []}
        for item in data["items"]:
            table = fields.ITEMS[item["kind"]]
            new = {"kind": item["kind"], "class": check_class(out, item["class"]), "settings": _settings(table, item["settings"]),
                   "parts": {place: [] for place in fields.PLACES[item["kind"]]}}
            for place, parts in new["parts"].items():
                for part in item["parts"][place]:
                    parts.append({"name": check_part_name(new, place, part["name"]), "type": part["type"], "settings": _settings(fields.PARTS[part["type"]], part["settings"])})
                for part in parts:
                    check_rel(new, place, part)
            out["items"].append(new)
        if (target := data.get("target")) is not None:
            build = target["build"]
            if min(int(b) for b in (*target["builds"], build or 0)) < 0:  # -9 is GMod 9 for the checker, and that one does not belong here
                raise StudioError("there is no such build of the game")
            out["target"] = {"folder": _folder(target["folder"]), "build": None if build is None else int(build), "builds": [int(b) for b in target["builds"]],
                             "version": _text(target["version"]), "sure": _text(target["sure"])}
        if (old := data.get("imported")) is not None:
            if not re.fullmatch(r"\d{0,20}", old["id"]) or old["type"] not in fields.WORKSHOP_TYPES or not set(old["tags"]) <= set(fields.WORKSHOP_TAGS) or not math.isfinite(old["time"]):
                raise StudioError("what it says about the imported add-on is not possible")
            out["imported"] = {"from": _text(old["from"]), "id": old["id"], "type": old["type"], "tags": list(old["tags"])[:2], "time": float(old["time"])}
        if (last := data.get("last_change")) is not None:
            out["last_change"] = {"label": _text(last["label"][:LONGEST]), "by": "agent" if last["by"] == "agent" else "you", "time": float(last["time"])}
            if not math.isfinite(out["last_change"]["time"]):
                raise StudioError("the time of the last change is not a number")
        return out
    except (KeyError, TypeError, AttributeError, ValueError, OverflowError) as e:
        raise StudioError(f"{trouble}: {e if isinstance(e, StudioError) else type(e).__name__ + ' ' + str(e)}") from None


def _settings(table, values):
    return {**fields.defaults(table), **{k: fields.check(table, k, v) for k, v in values.items()}}


def _text(value, what="a text"):
    if not isinstance(value, str):
        raise StudioError(f"this should be a text: {str(value)[:60]!r}")
    value = fields.whole(" ".join(value.split()), what)
    if len(value) > LONGEST:
        raise StudioError(f"{what} is too long, at most {LONGEST} characters are possible")
    return value


def _folder(value):
    """Its name can have two spaces in a row, or other kinds of spaces. They stay as they are."""
    return re.sub(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]", " ", value) if _text(value) else ""


def details(values):
    """The name of an add-on and what else is written about it, checked and as it is stored."""
    return {k: _text(v, f"the {k}") for k, v in values.items()}


def names():
    """All project folders, also damaged ones. A folder whose name has a broken character in it cannot be shown or sent, so it is left out."""
    return sorted(n for p in config.projects_folder().glob("*/project.json") if (n := p.parent.name).encode("utf-8", "replace").decode() == n)


class Project:
    def __init__(self, name):
        if name not in names():
            known = ", ".join(names()) or "none yet"
            raise StudioError(f"there is no project {name!r}. Projects: {known}")
        if not re.fullmatch(r"[a-z0-9_]{1,64}", name):
            raise StudioError(f"the project folder {name!r} needs another name: only small letters, numbers and _")
        self.folder = config.projects_folder() / name
        self.name = name
        self.source = self.folder / "source"
        self.data = self._read()

    def _read(self):
        built, file = self.folder / "built", self.folder / "project.json"
        for place in (file, self.source, self.folder / "history", built, *(built / g for g in fields.GAMES), *(built / g / self.name for g in fields.GAMES)):
            if is_link(place):
                raise StudioError(f"{place} is a link to another place. This program does not write through links.")
        try:
            if file.stat().st_size > LARGEST:
                raise ValueError("it is far too large")
            data = json.loads(config.read(file))
        except (ValueError, RecursionError) as e:
            raise StudioError(f"the project {self.name} cannot be used, its project.json is damaged: {e}") from None
        return _clean(data, f"the project {self.name} cannot be used, its project.json is damaged")

    # ---- changing

    @contextmanager
    def change(self, label, by):
        """Lock, load the newest state, let the caller change self.data or files, save, and remember the old state."""
        with lock(self.folder / ".lock"):
            self.data = self._read()
            before = json.dumps(self.data, ensure_ascii=False)
            self._backups = []
            self.label = label  # may still be changed inside the block
            number = max((int(p.name) for p in (self.folder / "history").glob("*") if p.name.isdigit()), default=0) + 1
            self._entry = self.folder / "history" / f"{number:06d}"
            try:
                yield self.data
                self._check(before)
            except BaseException:
                self._put_back()
                shutil.rmtree(self._entry, ignore_errors=True)
                self.data = json.loads(before)
                raise
            self._save(by, before)

    def _check(self, before):
        """What this program could not read again is never written, because then not even Undo would help."""
        now = json.dumps(self.data, ensure_ascii=False)
        _clean(json.loads(now), "nothing was changed")
        if len(now) > len(before) and len(self._json()) > LARGEST - 50_000:  # some room for the last change
            raise StudioError("nothing was changed: this add-on has too many parts already. Put some of its weapons into an add-on of their own")

    def _json(self):
        return (json.dumps(self.data, indent=1, ensure_ascii=False) + "\n").encode()

    def _save(self, by, before):
        if not self._backups and json.dumps(self.data, ensure_ascii=False) == before:
            return  # everything is as it was, so there is nothing to undo
        self.data["revision"] = json.loads(before)["revision"] + 1
        entry = {"label": self.label, "by": by, "time": time.time(), "files": self._backups, "project": json.loads(before)}
        older = max((self.folder / "history").glob("*/entry.json"), default=None)
        if by == "you" and not self._backups and older:  # moving a slider is one step to undo, not fifty
            try:
                last = json.loads(older.read_text(encoding="utf-8"))
                if (last["label"], last["by"], last["files"]) == (self.label, by, []) and entry["time"] - last["time"] < 3:
                    entry["project"], self._entry = last["project"], older.parent
            except (ValueError, KeyError, TypeError, RecursionError, OSError):
                pass  # it is damaged, so this change is a step of its own
        self._entry.mkdir(parents=True, exist_ok=True)
        write(self._entry / "entry.json", json.dumps(entry, ensure_ascii=False).encode())
        self.data["last_change"] = {"label": self.label, "by": by, "time": entry["time"]}
        write(self.folder / "project.json", self._json())
        for old in sorted((self.folder / "history").iterdir())[:-KEEP_HISTORY]:
            shutil.rmtree(old, ignore_errors=True)

    def undo(self, by):
        """Take back the newest change. Returns its label."""
        with lock(self.folder / ".lock"):
            current = self._read()
            for file in sorted((self.folder / "history").glob("*/entry.json"), reverse=True):
                try:
                    entry = json.loads(file.read_text(encoding="utf-8"))
                    self._entry, self._backups = file.parent, entry["files"]
                    before = _clean(entry["project"], "the older state")
                    entry["label"] = _text(entry["label"][:LONGEST])
                    if self._backups or {**before, "revision": 0, "last_change": None} != {**current, "revision": 0, "last_change": None}:
                        self._put_back()
                        break
                except (KeyError, TypeError, AttributeError, ValueError, RecursionError, FileNotFoundError) as e:
                    raise StudioError(f"this step cannot be undone, {file} is damaged: {e}") from None
                shutil.rmtree(self._entry)  # changed and changed back in one step: nobody would see anything happen
            else:
                raise StudioError("there is nothing to undo")
            self.data = before
            self.data["revision"] = current["revision"] + 1
            self.data["last_change"] = {"label": f"undo: {entry['label']}", "by": by, "time": time.time()}
            write(self.folder / "project.json", self._json())
            shutil.rmtree(self._entry)
            return entry["label"]

    def _put_back(self):
        jobs = []  # everything is checked before the first file changes
        for backup in reversed(self._backups):
            _, target = self.path(backup["path"])
            copy = backup["copy"]
            if copy is not None and (not re.fullmatch(r"\d+\.old", copy) or is_link(self._entry / copy) or not (self._entry / copy).is_file()):
                raise StudioError(f"{copy!r} is not a saved file")
            jobs.append((target, copy))
        for target, copy in jobs:
            if copy is None:
                target.unlink(missing_ok=True)
            else:
                write(target, self._entry / copy)
                same_time(self._entry / copy, target)

    def _keep(self, full):
        """Keep a file for undo. Returns the name of the copy."""
        copy = f"{len(self._backups)}.old"
        write(self._entry / copy, full)
        same_time(full, self._entry / copy)
        return copy

    # ---- files in source/. Changes only inside change().

    def path(self, name):
        """Check a file name from outside and return the full path. Only add-on files with known endings are allowed."""
        text = name.replace("\\", "/").strip().strip("/")
        parts, more = text.split("/"), takes_more(self.data)
        if not (more and on_the_list(text.lower())):
            if len(parts) < 2 or parts[0].lower() not in TOP_FOLDERS:
                raise StudioError(f"{name!r} must start with one of these folders: {', '.join(TOP_FOLDERS)}")
            if not text.lower().endswith(TEXT_FILES + OTHER_FILES):
                raise StudioError(f"{name!r}: " + ("the game knows no such files in this folder" if more else f"only these kinds of files belong in an add-on: {', '.join(TEXT_FILES + OTHER_FILES)}"))
        if text != text.lower() or not re.fullmatch(r"[a-z0-9_\-./]+", text) and not (more and text.isprintable()) or any(p.strip(".") == "" for p in parts):
            raise StudioError(f"{name!r}: use small letters, numbers, _ and - only. Old servers cannot find other names.")
        if parts[-1] in WRITTEN_BY_PROGRAM and self.item_of(text):
            raise StudioError(f"{parts[-1]} is written by this program. Change the settings or parts instead, or use shared.lua, init.lua or cl_init.lua.")
        full = real_path(self.source, text)
        if self.source.resolve() not in full.resolve().parents:
            raise StudioError(f"{name!r} is outside of the project")
        return text, full

    def item_of(self, text):
        """The weapon or entity whose folder this file is in."""
        return next((i for i in self.data["items"] if text.startswith(item_folder(i) + "/")), None)

    def write_file(self, name, data):
        text, full = self.path(name)
        if isinstance(data, bytes) and full.is_file() and full.stat().st_size == len(data) and full.read_bytes() == data:
            return text  # nothing to undo
        self._backups.append({"path": text, "copy": self._keep(full) if full.is_file() else None})
        write(full, data)
        return text

    def delete_file(self, name):
        text, full = self.path(name)
        if not full.is_file():
            raise StudioError(f"there is no file {text}")
        self._backups.append({"path": text, "copy": self._keep(full)})
        full.unlink()
        return text

    def files(self):
        """The names of all files. An imported add-on can have ten thousand, so nothing here is made for each of them that is not needed."""
        out, folders = [], [""]
        while folders:
            start = folders.pop()
            try:
                found = list(os.scandir(f"{self.source}/{start}"))
            except OSError:
                continue
            for e in found:
                name = start + e.name
                if is_link(e):
                    continue
                if e.is_dir(follow_symlinks=False):
                    folders.append(f"{name}/")
                elif not name.endswith(".tmp"):
                    out.append(fields.whole(name, f"the file name {name!r}"))
        return sorted(out)

    def changed(self):
        """In an imported add-on: the files that somebody changed or added since then."""
        start = self.data["imported"]["time"] if "imported" in self.data else math.inf
        return [n for n in self.files() if os.stat(f"{self.source}/{n}").st_mtime > start]

    # ---- weapons, entities and parts

    def item(self, class_name=""):
        items = self.data["items"]
        if not class_name and len(items) == 1:
            return items[0]
        if not class_name:
            raise StudioError(f"say with item which one you mean: {', '.join(i['class'] for i in items)}" if items else f"{self.name} has no weapon or entity yet; add_item makes one")
        found = next((i for i in items if i["class"] == class_name), None)
        if not found:
            raise StudioError(f"there is no weapon or entity {class_name!r} in {self.name}. There are: {', '.join(i['class'] for i in items) or 'none'}")
        return found


def item_folder(item):
    return f"lua/{'weapons' if item['kind'] == 'weapon' else 'entities'}/{item['class']}"


def parts_of(item, place):
    places = fields.PLACES[item["kind"]]
    if place not in places:
        raise StudioError(f"where must be {' or '.join(places)} for this {item['kind']}, not {place!r}")
    return item["parts"][place]


def find_part(item, place, name):
    parts = parts_of(item, place)
    found = next((p for p in parts if p["name"] == name), None)
    if not found:
        raise StudioError(f"there is no part {name!r} in {place}. There are: {', '.join(p['name'] for p in parts) or 'none'}")
    return found


def check_part_name(item, place, name):
    name = " ".join(str(name).split())
    if not re.fullmatch(r"[A-Za-z0-9 _\-]{1,40}", name):
        raise StudioError("a part name needs 1 to 40 letters, numbers, spaces, - or _")
    if name == OWN_WEAPON:
        raise StudioError(f"the name {name} is used by the program itself")
    if len(parts_of(item, place)) >= MOST_PARTS:
        raise StudioError(f"there are {MOST_PARTS} parts in {place} already, that is too much for the game")
    if any(p["name"].lower() == name.lower() for p in parts_of(item, place)):
        raise StudioError(f"there is already a part named {name!r} in {place}")
    return name


def check_rel(item, place, part):
    """A part may follow another part, but never itself in a circle."""
    parts = {p["name"]: p for p in parts_of(item, place)}
    seen, current = {part["name"]}, part["settings"]["rel"]
    while current:
        if current not in parts:
            raise StudioError(f"rel: there is no part {current!r} in {place}")
        if current in seen:
            first = part["settings"]["rel"]
            raise StudioError(f"rel: {part['name']!r} cannot follow itself" if first == part["name"] else f"rel: {part['name']!r} cannot follow {first!r}, because {first!r} already follows {part['name']!r}")
        seen.add(current)
        current = parts[current]["settings"]["rel"]


def check_class(data, text):
    text = str(text).strip()
    if not re.fullmatch(r"[a-z][a-z0-9_]{2,39}", text):
        raise StudioError(f"class name {text!r}: use 3 to 40 small letters, numbers and _, and start with a letter")
    if text in RESERVED:
        raise StudioError(f"{text} belongs to the game, choose another class name")
    if any(i["class"] == text for i in data["items"]):
        raise StudioError(f"this add-on already has a {text}")
    if len(data["items"]) >= MOST_ITEMS:
        raise StudioError(f"this add-on has {MOST_ITEMS} weapons and entities already, that is enough for one")
    return text


def create(name, game, info, target=None, folder="", fill=None):
    """fill(source folder) may put the first own files there and returns what project.json says about them. If it fails, nothing of the project stays behind."""
    folder = folder or folder_name(name)
    if game not in fields.GAMES:
        raise StudioError(f"game must be one of: {', '.join(fields.GAMES)}. Not {game!r}")
    if folder in names() or (config.projects_folder() / folder).exists():
        raise StudioError(f"there is already a project folder {folder}. Choose another name.")
    path = config.projects_folder() / folder
    path.mkdir()
    try:
        (path / "source").mkdir()
        (path / "history").mkdir()
        data = {"format": FORMAT, "revision": 1, **details({"name": name}), "game": game, "info": details(info), "items": []}
        if target:
            data["target"] = target
        if fill:
            data["imported"] = {**fill(path / "source"), "time": time.time()}
            time.sleep(0.02)  # the clock for files is not that exact, and changed() needs to see a change right after this
        write(path / "project.json", (json.dumps(data, indent=1, ensure_ascii=False) + "\n").encode())  # last, because this file makes the folder a project
        return Project(folder)
    except BaseException:
        shutil.rmtree(path, ignore_errors=True)
        raise
