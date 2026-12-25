"""Looks for warning signs in an add-on that somebody else made. It only reads the files and never runs anything out of them.

The rules and the points come from antivirus/scanner.lua. That file is plain text work in Lua, so a small Lua engine runs it here. The text of the
add-on goes into it as data only. Everything that comes out of an add-on (names, lines, hidden texts) was written by a stranger.
"""

import hashlib
import json
import os
import re
import time
from functools import lru_cache
from pathlib import Path

from lupa import lua51

from . import config, project
from .fields import StudioError

RULES = Path(__file__).resolve().parent / "antivirus" / "scanner.lua"
WORTH_A_LOOK, TAKE_OUT = 4, 8
TEXTS = {"lua", "txt", "vmt", "cfg", "dat", "ini", "properties", "res", "vdf"}  # the files that the antivirus reads as text
PACKED = {"gma", "zip", "rar", "7z", "vpk", "gz", "tar"}
PARTS = {"lua", "gamemodes", "materials", "models", "sound", "maps", "info.txt", "addon.txt", "addon.json", "modinfo.txt"}  # what an add-on has in it
MOST_FILES, MOST_BYTES = 50_000, 2_000_000
FILE_SECONDS, ALL_SECONDS = 10, 90  # somebody could write a file that takes for ever
MOST_MEMORY = 1_000_000_000
WIDTH = 400  # letters of a line that are shown at once
NO_PROOF = "If nothing is found, that is no proof that an add-on is safe."
HARMLESS_IN_13 = "It writes a file that is not a text file"  # GMod 13 writes only harmless kinds and only into its folder data, see https://wiki.facepunch.com/gmod/file.Write


class _TooSlow(Exception):
    pass


# ---------------------------------------------------------------- texts of strangers

def _decode(data):
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")


def shown(text):
    """The text as a person can see it. Signs that are invisible or turn the reading direction around are named: they could hide something."""
    text = re.sub(r"[ \t]{60,}", lambda m: f" [{len(m[0])} spaces] ", text)
    return "".join(c if c.isprintable() or c == "\t" else f"[U+{ord(c):04X}]" for c in text)


# ---------------------------------------------------------------- folders and files

def _folder(path):
    folder = config.full_path(path)
    if not folder.is_dir():
        raise StudioError(f"this folder is not there: {folder}")
    return folder


def names_in(folder):
    try:
        return {name.lower() for name in os.listdir(folder)}
    except OSError:
        return set()


def is_addon(folder):
    names = names_in(folder)
    return bool(names & PARTS) or any(n.endswith(".lua") for n in names)


def addon_folder(path):
    folder = _folder(path)
    if "gameinfo.txt" in names_in(folder):
        raise StudioError("this is a whole game. Choose one add-on out of its folder addons.")
    if not is_addon(folder):
        inside = len(addons(folder))
        raise StudioError("this does not look like an add-on: there is no folder lua, materials or models in it and no info.txt. "
                          + (f"But {inside} of the folders in it do. Choose one of them." if inside else "Choose the folder that has them in it."))
    return folder


def addons(path):
    """The add-ons of a game, or those that lie in any other folder: [{name, folder}]."""
    folder = _folder(path)
    place = next((folder / n for n in ("addons", "mods") if (folder / n).is_dir()), folder)  # GMod 9 calls it mods
    found = []
    for entry in sorted(os.scandir(place), key=lambda e: e.name.lower()):
        if entry.is_dir() and not config.is_link(entry.path) and is_addon(entry.path):
            found.append({"name": shown(entry.name), "folder": entry.path})
    return found


def files_in(folder):
    """({name in the add-on: full path}, [names of links]). Links lead out of the add-on, so nobody follows them."""
    files, links, todo = {}, [], [""]
    while todo:
        inside = todo.pop()
        try:
            entries = list(os.scandir(folder / inside))
        except OSError:
            links.append(inside)
            continue
        for e in entries:
            if config.is_link(e.path):
                links.append(inside + e.name)
            elif e.is_dir(follow_symlinks=False):
                todo.append(f"{inside}{e.name}/")
            elif e.is_file(follow_symlinks=False):
                files[inside + e.name] = e.path
        if len(files) + len(todo) > MOST_FILES:
            raise StudioError(f"there are more than {MOST_FILES} files in this folder. Choose the folder of one add-on.")
    return files, links


def _ending(name):
    return name.rsplit("/", 1)[-1].lower().rpartition(".")[2] if "." in name.rsplit("/", 1)[-1] else ""


def _read(path):
    """The bytes of a file, or None if it is too large."""
    with open(path, "rb") as f:
        data = f.read(MOST_BYTES + 1)
    return data if len(data) <= MOST_BYTES else None


# ---------------------------------------------------------------- the rules

@lru_cache(maxsize=1)
def _gmod9_call():
    """Finds a call of a function that only GMod 9 has. All of those begin with a _."""
    names = json.loads((Path(__file__).resolve().parent / "kit/tools/data/gmod9_api_names.json").read_text(encoding="utf-8"))["functions"]
    return re.compile(rb"\b(?:" + b"|".join(sorted(re.escape(n.encode()) for n in names if n.startswith("_"))) + rb")\s*\(")


@lru_cache(maxsize=1)
def _known():
    return set((RULES.parent / "known.txt").read_text(encoding="ascii").split())


class _Scanner:
    """The rules in a Lua engine of their own, which has no way to files, programs or Python."""

    def __init__(self, modules, gmod13=False):
        self.lua = lua51.LuaRuntime(encoding=None, unpack_returned_tuples=True, register_eval=False, register_builtins=False, max_memory=MOST_MEMORY)
        self.lua.execute(b"for _, name in ipairs{ 'io', 'os', 'package', 'debug', 'python', 'require', 'module', 'dofile', 'loadfile', 'load', 'loadstring' } do "
                         b"_G[name] = nil end WARNING_SIGNS = {}")
        self.lua.execute(RULES.read_bytes())
        self.rules = self.lua.globals().WARNING_SIGNS
        self.rules.words[b"IsLuaModule"] = lambda name: _decode(name).lower() in modules  # or it counts as a program file
        self.gmod13 = gmod13
        self.stop = time.monotonic() + ALL_SECONDS
        self.own = 0  # files of the antivirus itself, which look bad to themselves

    def scan(self, name, text, gmod9):
        """(points, signs, hidden text) of one file. text is None if nobody read it: then only its name counts."""
        stop = min(self.stop, time.monotonic() + FILE_SECONDS)

        def pause():
            if time.monotonic() > stop:
                raise _TooSlow
        if text is not None:
            if hashlib.sha256(text.replace(b"\r\n", b"\n")).hexdigest() in _known():
                self.own += 1
                return 0, [], ""
            pause()
        out = self._scan(name, text, self.rules.words, pause)
        if text is not None and (gmod9 or _gmod9_call().search(text)):  # its scripts have words of their own, and nobody can fool the check with a wrong ModInfo.txt
            other = self._scan(name, text, self.rules.words9, pause)
            out = max(other, out, key=lambda r: r[0])
        return out

    def _scan(self, name, text, words, pause):
        points, found, hidden = self.rules.ScanFile(name.encode("utf-8", "replace"), text, words, pause)
        signs = [{"points": f[b"points"], "line": f[b"line"], "reason": shown(_decode(f[b"reason"]))} for f in found.values()]
        if self.gmod13:
            harmless = [s for s in signs if s["reason"].startswith(HARMLESS_IN_13)]
            points, signs = points - sum(s["points"] for s in harmless), [s for s in signs if s not in harmless]
        return points, signs, shown(_decode(hidden)).strip() if hidden else ""


def _for_gmod13(folder, top):
    """Is the add-on for today's game? One that also has the info.txt of the old games could go into those too."""
    if folder.name == "source" and folder.parent.parent == config.projects_folder():
        try:
            return project.Project(folder.parent.name).data["game"] == "gmod13"
        except StudioError:
            return False
    return "addon.json" in top and not top & {"info.txt", "modinfo.txt"}


def _modules(folder):
    """Names of the Lua modules that require() finds: those of the add-on, and if it lies in a game, also those of its neighbours."""
    places = [folder]
    if folder.parent.name.lower() in ("addons", "mods"):
        places += [folder.parent.parent, *(Path(a["folder"]) for a in addons(folder.parent))]
    return {n[:-4] for place in places for n in names_in(place / "lua/includes/modules") if n.endswith(".lua")}


def _advice(points, complete):
    if points >= TAKE_OUT:
        return "Take it out."
    if points >= WORTH_A_LOOK:
        return "Worth a look. If you do not know who made it, take it out."
    return "Nothing special was found." if complete else "Nothing special was found, but not every file could be read."


def check(path, modules=set):
    """Every file of an add-on with its warning signs, the worst first. The add-on has the points of its worst file.
    modules() gives the names of the Lua modules that an add-on for GMod 13 also finds, wherever it lies itself."""
    folder = addon_folder(path)
    files, links = files_in(folder)
    top, small = names_in(folder), {n.lower() for n in files}
    gmod9 = "modinfo.txt" in top or any(n.startswith("lua/init/") for n in small)
    gmod13 = _for_gmod13(folder, top)
    scanner = _Scanner(_modules(folder) | (modules() if gmod13 else set()), gmod13)
    worst, found, minor, read = 0, [], 0, []
    left = [{"file": shown(n), "why": "a link to another place, or a folder that cannot be opened"} for n in sorted(links)]
    for name in sorted(files, key=lambda n: (_ending(n) != "lua", n.lower())):  # scripts first, in case the time runs out
        text, why = None, ""
        if _ending(name) in TEXTS:
            try:
                text = _read(files[name])
                why = "" if text is not None else "larger than 2 MB"
            except OSError:
                why = "the system did not let the program read it"
        elif _ending(name) in PACKED:
            why = "packed, so nobody can see what is in it"
        try:
            points, signs, hidden = scanner.scan(name, text, gmod9)
            if text is not None:
                read.append(shown(name))
        except _TooSlow:
            points, signs, hidden, why = 0, [], "", "it took too long"
        except lua51.LuaError:  # for example too little memory
            points, signs, hidden, why = 0, [], "", "it is too much for the rules"
        if why:
            left.append({"file": shown(name), "why": why})
        worst, minor = max(worst, points), minor + (0 < points < WORTH_A_LOOK)
        if points >= WORTH_A_LOOK:
            found.append({"file": shown(name), "points": points, "signs": signs, "hidden_text": hidden})
    found.sort(key=lambda f: -f["points"])

    notes = [NO_PROOF]
    if gmod13 or not top & {"info.txt", "modinfo.txt"}:
        notes.append("The rules were made for old add-ons, for GMod 9 to 12. They know the words of GMod 13 too, but there a sign has a harmless reason more often.")
    if scanner.own:
        notes.append(f"{scanner.own} files are unchanged parts of the antivirus that the rules come from. They got no points, because they only name the signs that they look for.")
    if any("antivirus" in n for n in small) and worst >= WORTH_A_LOOK:
        notes.append("It calls itself an antivirus, but it is none that this program knows. Anybody can use that name, so take it only from its author's own place.")
    if minor:
        notes.append(f"{minor} {'file has' if minor == 1 else 'files have'} only 1 to 3 points. That is normal.")
    return {"name": shown(folder.name), "folder": str(folder), "points": worst, "advice": _advice(worst, not left), "files": found[:100], "more_files": max(0, len(found) - 100),
            "files_read": len(read), "readable": read[:200], "files_in_all": len(files), "not_read": left[:50], "not_read_in_all": len(left), "notes": notes}


def lines(path, file, line=1, around=8, letter=1):
    """Some lines of a script or text in an add-on, each with its number, counted as the rules count them."""
    folder = addon_folder(path)
    names = {shown(n): full for n, full in files_in(folder)[0].items()}
    file = file.replace("\\", "/")
    if file not in names:
        raise StudioError("the add-on has no file with this name. Take the name from find_warning_signs.")
    if _ending(file) not in TEXTS:
        raise StudioError(f"only these kinds of files can be shown: {', '.join(sorted(TEXTS))}")
    data = _read(names[file])
    if data is None:
        raise StudioError("this file is larger than 2 MB")
    rows = data.removeprefix(b"\xef\xbb\xbf").replace(b"\r\n", b"\n").replace(b"\r", b"\n").split(b"\n")
    if not 1 <= line <= len(rows):
        raise StudioError(f"line must be 1 to {len(rows)}")
    if not 0 <= around <= 100:
        raise StudioError("around must be 0 to 100")
    if letter < 1:
        raise StudioError("letter must be 1 or more")
    out = []
    for n in range(max(1, line - around), min(len(rows), line + around) + 1):
        text = shown(_decode(rows[n - 1]))
        rest = len(text) - (letter - 1) - WIDTH
        out.append(f"{n:>5} | {text[letter - 1:][:WIDTH]}" + (f" [and {rest} more letters]" if rest > 0 else ""))
    return "\n".join(out)


# ---------------------------------------------------------------- the button for the AI

def _handed_over():
    return config.HOME / "explain.json"


def hand_over(path):
    """The person pressed the button: from now on an AI agent finds this add-on without being told its folder.
    The name of the folder comes from a stranger, so it must not get into the sentence that the person gives to the agent."""
    config.write(_handed_over(), json.dumps({"folder": str(addon_folder(path))}).encode("utf-8"))


def handed_over():
    try:
        folder = json.loads(config.read(_handed_over()))["folder"]
        if isinstance(folder, str):
            return folder
        raise ValueError
    except (FileNotFoundError, ValueError, KeyError, TypeError):
        raise StudioError('give the folder of the add-on. It can only be empty after the user pressed "Let the AI explain it" in the window.') from None
