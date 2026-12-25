"""Reads finished add-ons: those that Steam downloaded from the Workshop, other packed ones (.gma) and add-on folders. It only reads and runs nothing.

A .gma is a list of files with their contents behind it, see https://github.com/Facepunch/gmad. Steam keeps older add-ons as ..._legacy.bin, which is
the same, packed once more. Everything in an add-on was written by a stranger, so nothing in it is believed, not even the sizes.
"""

import errno
import io
import json
import lzma
import os
import re
import shutil
import struct
import time
import zlib
from collections import namedtuple
from pathlib import Path

from . import config, keyvalues
from . import content as content_module
from .fields import WORKSHOP_TAGS, WORKSHOP_TYPES, StudioError
from .project import LONGEST_NAME, OTHER_FILES, TEXT_FILES, TOP_FOLDERS, check_name, decode, on_the_list
from .warning_signs import addon_folder, files_in, is_addon, names_in, shown

PLACE = "steamapps/workshop/content/4000"  # 4000 is the number of Garry's Mod
GAME = "steamapps/common/GarrysMod"
ADDRESS = re.compile(r"(?:https?://(?:www\.)?steamcommunity\.com/\S*[?&]id=|steam://url/CommunityFilePage/)?(\d{4,20})(?:[&#/]\S*)?")
PACKED = (".gma", ".bin")
NEWEST_FORMAT = 3
PIECE = 1 << 20
AHEAD = 4096  # bytes that are read ahead. Looking for the end of a text copies all of them
MOST_FILES, MOST_FOLDERS, MOST_BYTES, LARGEST_LIST, MOST_MEMORY = 50_000, 10_000, 4_000_000_000, 20_000_000, 300_000_000
SPARE = 1_000_000_000  # bytes that stay free on the disk
DAMAGED = "this packed add-on is damaged or not complete"
NO_PLACE = {errno.EEXIST, errno.ENOENT, errno.ENOTDIR, errno.EINVAL, errno.ENAMETOOLONG}  # what the system says about a name that it cannot use
DETAILS = ("addon.json", "addon.txt", "info.txt")  # name, author and so on; this program writes its own
UNUSED = re.compile(r".+\.(?:sw|360|xbox)\.vtx")
TYPE_OF = (("gamemodes/", "gamemode"), ("maps/", "map"), ("lua/weapons/gmod_tool/", "tool"), ("lua/weapons/", "weapon"), ("lua/entities/", "entity"),
           ("lua/effects/", "effects"), ("models/", "model"), ("", "servercontent"))  # for an add-on that does not say what it is
THING = re.compile(r"(?:lua|gamemodes/[^/]+/entities)/(weapons|entities)/(gmod_tool/stools/)?([^/]+?)(?:/([^/]+))?\.lua")
MODULE = re.compile(r"lua/includes/modules/([^/]+)\.lua")
ORDER = {None: 0, "shared": 1, "init": 2, "cl_init": 3}  # which file of a weapon to look at first
NAMED = re.compile(r"""^[ \t]*(?:SWEP|ENT|TOOL)\.(?:PrintName|Name)[ \t]*=[ \t]*(["'])([^#\n].{0,79}?)\1""", re.M)

File = namedtuple("File", "name size crc path", defaults=(0, None))


# ---------------------------------------------------------------- one add-on

def _line(text, longest=200):
    """A text out of the add-on as one line that can be stored and shown."""
    return shown(" ".join(str(text or "").encode("utf-8", "replace").decode().split()))[:longest]


class _Addon:
    title = author = about = type = ""
    version, game, tags, links = "1.0", "gmod13", (), ()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def _describe(self, text):
        """Takes the details out of an addon.json. The game's tool also packs them into a .gma; in the oldest ones there is a plain text instead."""
        try:
            found = json.loads(text)
        except (ValueError, RecursionError):
            found = {"description": text}
        found = found if isinstance(found, dict) else {}
        kind, tags = str(found.get("type", "")).lower(), found.get("tags") if isinstance(found.get("tags"), list) else []
        self.title = self.title or _line(found.get("title"))
        self.about = "" if found.get("description") == "Description" else _line(found.get("description"), 1000)
        self.type = kind if kind in WORKSHOP_TYPES else ""
        self.tags = [t for t in tags if t in WORKSHOP_TAGS][:2]


class _Unpacked(io.RawIOBase):
    """What is in a file that is packed once more. lzma.LZMAFile would also read a second packed part behind the first one, with as much memory as that one asks for."""

    def __init__(self, file):
        self.file, self.engine = file, lzma.LZMADecompressor(lzma.FORMAT_ALONE, MOST_MEMORY)

    def readable(self):
        return True

    def readinto(self, buffer):
        data = b""
        while not data and not self.engine.eof:
            more = self.file.read(PIECE) if self.engine.needs_input else b""
            if self.engine.needs_input and not more:
                raise EOFError
            data = self.engine.decompress(more, len(buffer))
        buffer[:len(data)] = data
        return len(data)


class Packed(_Addon):
    """A .gma. It is read from the front to the back, because one that is packed once more allows nothing else."""

    def __init__(self, path):
        self.file, self.at = open(path, "rb", AHEAD), 0
        try:
            start = self.file.read(13).ljust(13, b"\0")
            self.size, = struct.unpack_from("<q", start, 5)
            self.file.seek(0)
            if start[0] == 0x5D:
                self.stream = io.BufferedReader(_Unpacked(self.file), AHEAD)
            else:
                self.stream, self.size = self.file, os.fstat(self.file.fileno()).st_size
            self._read_head()
        except BaseException:
            self.file.close()
            raise

    def __exit__(self, *_):
        self.file.close()

    def _ask(self, function, *arguments):
        try:
            return function(*arguments)
        except (lzma.LZMAError, EOFError):
            raise StudioError(DAMAGED) from None

    def _take(self, length):
        data = self._ask(self.stream.read, length)
        if len(data) < length:
            raise StudioError(DAMAGED)
        self.at += length
        return data

    def _text(self):
        """A text up to the zero byte at its end."""
        out = b""
        while not out.endswith(b"\0"):
            seen = self._ask(self.stream.peek)
            out += self._take(seen.find(b"\0") + 1 or len(seen) or 1)
            if len(out) > PIECE or self.at > LARGEST_LIST:
                raise StudioError(DAMAGED)
        return decode(out[:-1])

    def _read_head(self):
        if self._take(4) != b"GMAD":
            raise StudioError("this is not a packed add-on for Garry's Mod")
        if (version := self._take(1)[0]) > NEWEST_FORMAT:
            raise StudioError(f"this add-on is packed in the format {version}. This program knows only those up to {NEWEST_FORMAT}")
        _, seconds = struct.unpack("<QQ", self._take(16))
        try:
            self.day = time.strftime("%Y-%m-%d", time.gmtime(seconds))
        except (OverflowError, OSError, ValueError):
            self.day = ""
        if version > 1 and all(self._text() for _ in range(1000)):  # what the add-on needs; the game's tool has never written anything there
            raise StudioError(DAMAGED)
        self.title, about, author = _line(self._text()), self._text(), _line(self._text())
        self.author = "" if author == "Author Name" else author
        self._describe(about)
        self._take(4)

    def files(self):
        """The list of files. The contents follow in the same order, so read or skip every one of them."""
        files = []
        while struct.unpack("<I", self._take(4))[0]:
            files.append(File(self._text(), *struct.unpack("<qI", self._take(12))))
            if len(files) > MOST_FILES:
                raise StudioError(f"there are more than {MOST_FILES} files in this add-on")
        if any(f.size < 0 for f in files) or 0 <= self.size < self.at + sum(f.size for f in files):
            raise StudioError(DAMAGED)
        return files

    def read(self, file):
        for start in range(0, file.size, PIECE):
            yield self._take(min(PIECE, file.size - start))

    def skip(self, file):
        if self.stream is self.file:
            self.file.seek(file.size, os.SEEK_CUR)
        else:
            for _ in self.read(file):
                pass


class Folder(_Addon):
    """An add-on that is not packed, for example one from the addons folder of an old game."""

    def __init__(self, path):
        self.folder = addon_folder(path)
        top = {n.lower(): self.folder / n for n in os.listdir(self.folder)}
        if "modinfo.txt" in top:
            raise StudioError("this is a mod for GMod 9, and this program makes add-ons only for GMod 10, 12 and 13")
        details = next((n for n in DETAILS if n in top and not config.is_link(top[n]) and top[n].is_file() and top[n].stat().st_size < PIECE), None)
        text = decode(top[details].read_bytes()).lstrip("\ufeff") if details else "{}"  # old versions of Notepad put this mark in front
        if details == "info.txt":
            self.game = "gmod12"
        if details in ("addon.txt", "info.txt"):
            try:
                found = {k: v for k, v in next((v for k, v in keyvalues.parse(text) if k == "addoninfo" and isinstance(v, list)), []) if isinstance(v, str)}
            except ValueError:
                found = {}
            self.title, self.author, self.version = (_line(found.get(k)) for k in ("name", "author_name", "version"))
            text = json.dumps({"description": found.get("info", "")})
        self._describe(text)

    def files(self):
        files, self.links = files_in(self.folder)
        return [File(name, os.path.getsize(path), 0, path) for name, path in sorted(files.items())]

    def read(self, file):
        with open(file.path, "rb") as f:
            while piece := f.read(PIECE):
                yield piece

    def skip(self, file):
        pass


def open_addon(path):
    return Folder(path) if path.is_dir() else Packed(path)


# ---------------------------------------------------------------- getting the files out

def _unwanted(name):
    """Why a file cannot come into a project, or "" if it can."""
    try:
        check_name(name)
    except StudioError:
        return "this name could lead to another place"
    if shown(name) != name:
        return "there are invisible signs in this name"
    if UNUSED.fullmatch(name):
        return "the game does not use such files"
    if not (on_the_list(name) or name.startswith(tuple(f"{f}/" for f in TOP_FOLDERS)) and name.endswith(TEXT_FILES + OTHER_FILES) and len(name) <= LONGEST_NAME):
        return "the game takes no such file from this place in an add-on"
    return ""


def unpack(addon, folder):
    """Write all files that may be in an add-on into a new, empty folder. Returns {files: [names], bytes, left_out: [{file, why}], damaged: [names]}."""
    files = addon.files()
    size = sum(f.size for f in files)
    if size > MOST_BYTES:
        raise StudioError(f"this add-on has {size / 1e9:.1f} GB. That is more than this program can handle")
    if shutil.disk_usage(folder).free < size + SPARE:
        raise StudioError(f"this add-on needs {size / 1e9:.1f} GB, and there is not enough free space on the disk")
    done, folders = {"files": [], "bytes": 0, "left_out": [{"file": shown(n), "why": "a link to another place"} for n in addon.links], "damaged": []}, set()
    for file in files:
        name, out = file.name.replace("\\", "/").lower(), None
        why = _unwanted(name)
        if not why:
            target, parent = folder.joinpath(*name.split("/")), name.rpartition("/")[0]
            while parent and parent not in folders:
                folders.add(parent)
                parent = parent.rpartition("/")[0]
            if len(folders) > MOST_FOLDERS:
                raise StudioError(f"there are more than {MOST_FOLDERS} folders in this add-on")
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                out = open(target, "xb")
            except OSError as e:
                if e.errno not in NO_PLACE:
                    raise
                why = "there is something else with this name, or the system cannot store the name"
        if not out:
            if name not in DETAILS:
                done["left_out"].append({"file": shown(name)[:300], "why": why})
            addon.skip(file)
            continue
        crc = 0
        with out:
            for piece in addon.read(file):
                out.write(piece)
                crc = zlib.crc32(piece, crc)
        done["files"].append(name)
        done["bytes"] += file.size
        if file.crc not in (0, crc):  # 0: packed without these numbers
            done["damaged"].append(name)
    if not done["files"]:
        raise StudioError("there is nothing in this add-on that this program can use")
    addon.type = addon.type or next(kind for start, kind in TYPE_OF if any(n.startswith(start) for n in done["files"]))
    return done


def _start(file):
    with open(file, "rb") as f:
        return decode(f.read(PIECE))


def things(folder, names):
    """The weapons, entities and tools among these files: [{kind, class, name, files}]. The first of the files is the one to look at first."""
    found = {}
    for name in names:
        if m := THING.fullmatch(name.lower()):
            found.setdefault(("tool" if m[2] else {"weapons": "weapon", "entities": "entity"}[m[1]], m[3]), []).append((ORDER.get(m[4], 9), name))
    out = []
    for (kind, cls), files in sorted(found.items(), key=lambda f: (WORKSHOP_TYPES.index(f[0][0]), f[0][1])):
        files = [name for _, name in sorted(files)]
        title = next((m[2] for name in files[:4] if (m := NAMED.search(_start(folder / name)))), "")
        out.append({"kind": kind, "class": cls, "name": _line(title), "files": files})
    return out


# ---------------------------------------------------------------- finding add-ons on this computer

def _entries(folder):
    try:
        return list(os.scandir(folder))
    except OSError:
        return []


def _packed_in(folder):
    return sorted((e for e in _entries(folder) if e.name.lower().endswith(PACKED) and e.is_file(follow_symlinks=False)), key=lambda e: e.stat().st_mtime)


def downloaded():
    """{number: path} of the add-ons that Steam keeps on this computer, because somebody subscribed to them."""
    found = {}
    for steam in content_module.steam_folders():
        for folder in _entries(steam / PLACE):
            if folder.name.isdecimal() and (packed := _packed_in(folder)):
                found.setdefault(folder.name, Path(packed[-1].path))
    return found


def modules():
    """The names of all Lua modules that an add-on in today's game can use on this computer: those of the game and of every add-on from the Workshop."""
    found = {n[:-4] for steam in content_module.steam_folders() for n in names_in(steam / GAME / "garrysmod/lua/includes/modules") if n.endswith(".lua")}
    for path in downloaded().values():
        try:
            with Packed(path) as addon:
                found.update(m[1] for f in addon.files() if (m := MODULE.fullmatch(f.name.lower())))
        except (StudioError, OSError):
            continue
    return found


def tools():
    """The folder of today's game with the tools that pack and upload an add-on, or None. They have these names only on Windows."""
    return next((folder for steam in content_module.steam_folders() if all((folder := steam / GAME / "bin").joinpath(n).is_file() for n in ("gmad.exe", "gmpublish.exe"))), None)


def listing(words=""):
    """The add-ons from the Workshop on this computer whose number, title and type have all these words in them."""
    out = []
    for number, path in downloaded().items():
        row = {"id": number, "title": "", "type": "", "day": "", "megabytes": 0, "problem": ""}
        try:
            row["megabytes"] = round(path.stat().st_size / 1e6, 1)
            with Packed(path) as addon:
                row |= {"title": addon.title, "type": addon.type, "day": addon.day}
        except (StudioError, OSError) as e:
            row["problem"] = str(e)
        if all(w in f"{number} {row['title']} {row['type']}".lower() for w in words.lower().split()):
            out.append(row)
    return sorted(out, key=lambda r: (r["title"].lower(), r["id"]))


def find(source):
    """(number in the Workshop or "", path) of the add-on that somebody means with a number, an address or a path."""
    source = source.strip().strip('"')
    if m := ADDRESS.fullmatch(source):
        if path := downloaded().get(m[1]):
            return m[1], path
        raise StudioError(f"the add-on {m[1]} is not on this computer. This program downloads nothing itself: press Subscribe on its page in the Steam Workshop, "
                          "start Garry's Mod once, so that Steam downloads it, and try again")
    path = config.full_path(source)
    if not path.exists():
        raise StudioError(f"this file or folder is not there: {path}")
    if path.is_dir() and not is_addon(path) and len(packed := _packed_in(path)) == 1:
        path = Path(packed[0].path)
    number = path.parent.name
    return number if path.is_file() and path.parent.parent.name == "4000" and number.isdecimal() else "", path


def home(path):
    """The garrysmod folder that the add-on is for, as far as its place shows it, or None."""
    for folder in path.parents:
        if folder.name.lower() == "addons":
            return folder.parent
        if folder.name.lower() == "steamapps":
            return folder.parent / GAME / "garrysmod"
    return None
