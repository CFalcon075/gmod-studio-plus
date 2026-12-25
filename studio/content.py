"""Finds models, materials and sounds: in a project, in extra folders and in the user's own Steam games. Reads only."""

import os
import re
import struct
import sys
import threading
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from . import config, keyvalues, maths, mdl, png, vtf
from .config import is_link
from .fields import StudioError
from .vpk import Vpk

HL2, CSS, GMOD13 = "Half-Life 2", "Counter-Strike: Source", "Garry's Mod 13"
EP1, EP2, MIXED = "Half-Life 2: Episode One", "Half-Life 2: Episode Two", "Half-Life 2 or an episode"
# (name, folder inside steamapps/common, archives). The first game that has a file wins.
# Deathmatch comes first: its w_357, w_physics, w_crossbow and w_grenade have the hand bone that a player needs to hold them.
GAMES = [
    ("Half-Life 2: Deathmatch", "Half-Life 2/hl2mp", ["*_dir.vpk"]),
    ("Half-Life 2: Deathmatch", "Half-Life 2 Deathmatch/hl2mp", ["*_dir.vpk"]),
    (HL2, "Half-Life 2/hl2", ["*_dir.vpk"]),
    (HL2, "GarrysMod/sourceengine", ["hl2*_dir.vpk"]),
    (CSS, "Counter-Strike Source/cstrike", ["*_dir.vpk"]),
    (CSS, "GarrysMod/sourceengine", ["content_cstrike*_dir.vpk"]),
    (EP1, "Half-Life 2/episodic", ["*_dir.vpk"]),
    (EP2, "Half-Life 2/ep2", ["*_dir.vpk"]),
    (MIXED, "GarrysMod/sourceengine", ["content_hl2*_dir.vpk"]),  # today's Garry's Mod keeps Half-Life 2 and both episodes in one file
    (GMOD13, "GarrysMod/garrysmod", ["garrysmod_dir.vpk", "fallbacks_dir.vpk"]),
]
NOTES = {
    HL2: "always there in GMod 10 and 12",
    CSS: "in GMod 10 and 12 only for players who own Counter-Strike: Source and have it mounted",
    EP1: "only for players who own Half-Life 2: Episode One, so it may be missing in GMod 10 and 12",
    EP2: "only for players who own Half-Life 2: Episode Two, so it may be missing in GMod 10 and 12",
    MIXED: "from Half-Life 2 or from one of its episodes; files of the episodes may be missing in GMod 10 and 12",
    GMOD13: "from today's Garry's Mod; it may be missing in GMod 10 and 12, so check it before you use it",
}
KINDS = {"model": ("models/", (".mdl",)), "material": ("materials/", (".vmt",)), "sound": ("sound/", (".wav", ".mp3"))}

SOUND_LIST = re.compile(r"scripts/(?!.*(soundscape|manifest))[^/]*sounds?_?[^/]*\.txt")


DAMAGE = (ValueError, struct.error, LookupError, ArithmeticError, RecursionError)  # what goes wrong when a file is not what it should be
LARGEST_FILE = 100_000_000


@contextmanager
def reading(path):
    """Whatever a damaged file does to a reader, the answer names the file."""
    try:
        yield
    except (mdl.ModelError, StudioError) as e:
        raise mdl.ModelError(f"{path}: {e}") from None
    except DAMAGE:
        raise mdl.ModelError(f"{path} is damaged") from None


def clean(path):
    """One spelling for every file name: small letters, forward slashes, no way out of the folder."""
    path = path.replace("\\", "/").strip().strip("/").lower()
    parts = [p for p in path.split("/") if p not in ("", ".")]
    if ".." in parts or ":" in path:
        raise StudioError(f"not a path inside the game: {path}")
    return "/".join(parts)


def _inside(path):
    """The same for a path that stands in a file. A bad one is the same as none."""
    try:
        return clean(path)
    except StudioError:
        return ""


def steam_folders():
    found = [Path(p) for p in config.load()["steam_folders"]]
    if sys.platform == "win32":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
                found.append(Path(winreg.QueryValueEx(key, "SteamPath")[0]))
        except OSError:
            pass
        found.append(Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Steam")
    else:
        found += [Path.home() / p for p in (".steam/steam", ".local/share/Steam", ".var/app/com.valvesoftware.Steam/.local/share/Steam")]
    for steam in list(found):
        library = steam / "steamapps" / "libraryfolders.vdf"
        if library.is_file():
            try:
                entries = next((v for k, v in keyvalues.parse(library.read_text(encoding="utf-8", errors="replace")) if k == "libraryfolders"), [])
            except ValueError:
                continue
            for _, entry in entries:
                path = dict(entry).get("path") if isinstance(entry, list) else entry
                if path:
                    found.append(Path(path.replace("\\\\", "\\")))
    unique = []
    for f in found:
        if (f / "steamapps" / "common").is_dir() and not any(f.samefile(u) for u in unique):
            unique.append(f)
    return unique


class Source:
    """One place with game files: a folder with its archives. A project may come from a stranger, so links in it are not followed."""

    def __init__(self, name, folder, archives=(), is_project=False):
        self.name, self.folder, self.archives, self.is_project = name, Path(folder), archives, is_project
        self.in_gmod13 = bool(archives) and self.folder.parent.name.lower() == "garrysmod"  # comes with today's Garry's Mod
        self._sounds = None

    def read(self, path):
        for archive in self.archives:
            if path in archive.files:
                return archive.read(path)
        file = self._loose(path)
        if file and file.stat().st_size > LARGEST_FILE:
            raise StudioError("this file is larger than 100 MB")
        return file and file.read_bytes()

    def has(self, path):
        return any(path in a.files for a in self.archives) or self._loose(path) is not None

    def _loose(self, path):
        """The file outside of the archives, or None."""
        file = self.folder
        for part in path.split("/"):
            file = file / part
            if self.is_project and is_link(file):
                return None
        return file if os.path.isfile(file) else None  # Path.is_file() stops with an error for a very long name up to Python 3.13

    def names(self, start, endings):
        for archive in self.archives:
            yield from (n for n in archive.files if n.startswith(start) and n.endswith(endings))
        # Loose files are listed only for projects and extra folders. In a game folder there can be a huge number.
        if not self.archives and not (self.is_project and is_link(self.folder / start)):
            for root, folders, files in os.walk(self.folder / start):
                if self.is_project:
                    folders[:] = [f for f in folders if not is_link(Path(root) / f)]
                for f in files:
                    if f.lower().endswith(endings) and not (self.is_project and is_link(Path(root) / f)):
                        yield (Path(root) / f).relative_to(self.folder).as_posix().lower()

    def sounds(self):
        """{name in small letters: name} of the sounds with a name, such as Weapon_Pistol.Single. They stand in text files in scripts/."""
        if self._sounds is None:
            lists = [f for a in self.archives for f in a.files if SOUND_LIST.fullmatch(f)]
            lists += [f"scripts/{p.name}" for p in sorted((self.folder / "scripts").glob("*.txt")) if SOUND_LIST.fullmatch(f"scripts/{p.name.lower()}")]
            found = {}
            for name in dict.fromkeys(lists):
                try:
                    found.update((k.lower(), k) for k, v in keyvalues.parse((self.read(name) or b"").decode("utf-8", "replace"), small=False) if isinstance(v, list))
                except ValueError:
                    continue  # damaged; check_addon names it
            self._sounds = found
        return self._sounds


_lock = threading.Lock()
_games = None


def games():
    """The installed games, opened once."""
    global _games
    with _lock:
        if _games is None:
            _games, seen = [], set()
            for steam in steam_folders():
                for name, folder, patterns in GAMES:
                    folder = steam / "steamapps" / "common" / folder
                    archives = []
                    for path in sorted(p for pattern in patterns for p in folder.glob(pattern)):
                        if path in seen:
                            continue
                        seen.add(path)
                        try:
                            archives.append(Vpk(path))
                        except (ValueError, struct.error, OSError):
                            continue  # a damaged or unknown archive must not stop the program
                    if archives:
                        _games.append(Source(name, folder, archives))
            order = list(dict.fromkeys(name for name, _, _ in GAMES))
            _games.sort(key=lambda s: order.index(s.name))
        return _games


def forget_games():
    """Look for games again, after the settings changed."""
    global _games
    with _lock:
        _games = None
    _raw_model.cache_clear()
    _picture.cache_clear()


class Content:
    """All files that one project can use: its own first, then extra folders, then the games."""

    def __init__(self, project_source=None, game=""):
        self.game = game
        self.sources = [Source("this project", project_source, is_project=True)] if project_source else []
        self.sources += [Source(f"folder {Path(p).name}", p) for p in config.load()["content_folders"]]
        # GMod 13 takes its own files before those of other games.
        self.sources += sorted(games(), key=lambda s: (not s.in_gmod13, s.name != GMOD13)) if game == "gmod13" else games()

    def find(self, path):
        path = clean(path)
        return next((s for s in self.sources if s.has(path)), None)

    def read(self, path):
        path = clean(path)
        for s in self.sources:
            data = s.read(path)
            if data is not None:
                return data
        return None

    def note(self, source, path=""):
        """Will players have this file too? "" if there is nothing to say."""
        if self.game != "gmod13":
            return NOTES.get(source.name, "")
        if source.name not in NOTES or source.in_gmod13 or any(s.in_gmod13 and s.has(path) for s in self.sources):
            return ""
        return f"from {source.name}, which does not come with GMod 13, so only players who own it see it"

    def search(self, kind, words, limit=60):
        start, endings = KINDS[kind]
        words = words.lower().replace("\\", "/").split()
        out, seen, total = [], set(), 0
        for s in self.sources:
            for name in (*s.names(start, endings), *(s.sounds().values() if kind == "sound" else ())):
                small = name.lower()
                if small not in seen and all(w in small for w in words):
                    seen.add(small)
                    total += 1
                    out.append((name, s))
        out.sort(key=lambda f: (len(f[0].split("/")), f[0].lower()))
        return [{"path": n, "from": s.name, "note": self.note(s, n.lower())} for n, s in out[:limit]], total

    def has_sound(self, name):
        """name: a file such as weapons/pistol/pistol_fire2.wav, or a sound name such as Weapon_Pistol.Single."""
        name = name.strip().lstrip("*#@<>^)}$!?")  # signs that tell the engine how to play a file
        if name.lower().endswith((".wav", ".mp3")):
            path = _inside(f"sound/{name}")
            return bool(path) and self.find(path) is not None
        return any(name.lower() in s.sounds() for s in self.sources)

    # ---- models

    def model(self, path):
        """The parsed model; raises ModelError with a plain text if that is not possible."""
        path = clean(path)
        source = self.find(path)
        if not source:
            raise mdl.ModelError(f"model not found: {path}")
        with reading(path):
            return _raw_model(source.folder, path, _stamp(source, path), source)

    def mesh(self, path, pose_name="first", bodygroups=None):
        m, pose = self.model(path), self.pose(path, pose_name)
        stem = clean(path)[:-4]
        with reading(f"{stem}.vvd or .vtx"):
            vvd = self.read(stem + ".vvd")
            vtx = self.read(stem + ".dx90.vtx") or self.read(stem + ".dx80.vtx") or self.read(stem + ".sw.vtx")
            if vvd and vtx:
                return m, mdl.build_mesh(m, vvd, vtx, pose, bodygroups)
        raise mdl.ModelError(f"the .vvd or .vtx file next to {path} is missing")

    def pose(self, path, pose_name="first"):
        """Bone places. "first": what a model shows when nothing plays. "idle": a view model in the hand.
        "hold:<type>": a player who holds a weapon (needs Garry's Mod, else the normal standing pose).
        "on:<view model>": arms that lie on the bones of a view model, the way GMod 13 draws the player's hands."""
        m = self.model(path)
        if pose_name.startswith("on:"):
            return self._pose_on(m, pose_name[3:])
        try:
            if pose_name == "idle":
                s = m.find_sequence("ACT_VM_IDLE", "idle", "idle01", "ACT_VM_DRAW") or (m.sequences or [None])[0]
            elif pose_name.startswith("hold:"):
                return self._hold_pose(m, pose_name[5:])
            else:
                s = (m.sequences or [None])[0]
            return m.pose(m.first_frame(s, self._ani(m)) if s else None)
        except DAMAGE:  # only the animation cannot be read
            with reading(path):
                return m.pose()

    def _pose_on(self, m, other):
        theirs = {b.name.lower(): place for b, place in zip(self.model(other).bones, self.pose(other, "idle"))}
        out = []
        for b in m.bones:
            own = maths.from_quaternion(b.quat, b.pos)
            out.append(theirs.get(b.name.lower()) or (maths.multiply(out[b.parent], own) if b.parent >= 0 else own))
        return out

    def _ani(self, m):
        name = m._text(m._i(348)) if m._i(352) else ""
        return self.read(name) if name else None

    def _hold_pose(self, m, hold):
        wanted = [f"idle_{hold}", "idle_all_01", "idle_pistol"]
        for include in m.includes:
            try:
                library = self.model(include)
            except (mdl.ModelError, StudioError):
                continue
            s = library.find_sequence(*wanted)
            if not s:
                continue
            frame = library.first_frame(s, self._ani(library))
            own = {}
            for n, (quat, pos) in frame.items():
                i = m.bone_index.get(library.bones[n].name.lower())
                if i is not None:
                    own[i] = (quat, pos if m.bones[i].parent < 0 else m.bones[i].pos)
            return m.pose(own)
        return m.pose()

    # ---- materials

    def material(self, name):
        """What the preview needs to know about a material: texture file, see-through, glow and so on."""
        path = _inside(name if name.lower().endswith(".vmt") else name + ".vmt")
        if not path.startswith("materials/"):
            path = "materials/" + path
        values, shader = {}, ""
        for _ in range(4):  # a "patch" material points at another one
            try:
                root = keyvalues.parse((self.read(path) or b"").decode("utf-8", "replace"))
            except ValueError:  # damaged; check_addon names it
                break
            if not root:
                break
            shader, items = root[0] if root and isinstance(root[0][1], list) else ("", [])
            flat = {}
            for key, value in items:
                if isinstance(value, list) and key in ("insert", "replace"):
                    flat.update((k, v) for k, v in value if isinstance(v, str))
                elif isinstance(value, str):
                    flat[key] = value
            values = {**flat, **values}
            if shader != "patch" or "include" not in flat:
                break
            path = _inside(flat["include"])

        def on(key):
            return values.get(key, "0").strip() not in ("0", "")

        texture = values.get("$basetexture", "")
        texture = _inside(texture[:-4] if texture.lower().endswith(".vtf") else texture)
        return {"found": bool(shader), "texture": f"materials/{texture}.vtf" if texture else "", "alpha_test": on("$alphatest"),
                "translucent": on("$translucent"), "additive": on("$additive") or shader == "sprite" and values.get("$spriterendermode") == "5",
                "glow": on("$selfillum"), "two_sides": on("$nocull"), "unlit": shader in ("unlitgeneric", "sprite", "unlittwotexture")}

    def model_materials(self, m, skin=0):
        """One material for each material number of a mesh."""
        out = []
        for name in m.material_names(skin):
            paths = [_inside(f"{folder}{name}") for folder in (m.texture_folders or [""])]
            found = next((p for p in paths if p and self.find(f"materials/{p}.vmt")), None) or _inside(name)
            out.append({"name": found, **self.material(found)})
        return out

    def texture(self, path, largest=256):
        """(width, height, RGBA) or None."""
        path = clean(path)
        source = self.find(path)
        return _picture(source.folder, path, _stamp(source, path), largest, source) if source else None

    def texture_png(self, path, largest=512):
        picture = self.texture(path, largest)
        return png.encode(*picture) if picture else None


def _stamp(source, path):
    """Changes when a loose file changes, so that new versions of own models show up."""
    try:
        return (source.folder / path).stat().st_mtime_ns
    except OSError:
        return 0


@lru_cache(maxsize=64)
def _raw_model(folder, path, stamp, source):
    return mdl.Mdl(source.read(path))


@lru_cache(maxsize=256)
def _picture(folder, path, stamp, largest, source):
    try:
        return vtf.decode(source.read(path), largest)
    except DAMAGE:  # shown as if it was missing; check_addon names it
        return None


def hand_offset(content, world_model, bones):
    """Where the game puts a world model: (bone name, matrix of the model seen from that bone).
    The game lays the first bone that player and weapon both have on top of each other."""
    m = content.model(world_model)
    for bone, matrix in zip(m.bones, content.pose(world_model)):
        if bone.name.lower() in bones:
            return bone.name, maths.invert(matrix)
    return None, maths.IDENTITY
