"""Checks an add-on for today's Garry's Mod (GMod 13). It reads the files only and never runs Lua.

It does the same job as the kit's checker for GMod 10 to 12 and uses the kit's Lua reader. The names come from gmod13/names.json,
the rules below from the kit's page "GMod 12 compared with GMod 13", read in the other direction, and were looked up in the wiki.
Which files the game sends to players by itself stands in the wiki for lua/autorun, for weapons it was found in the game's own server program
(December 2026). The check was tried on 180 add-ons from the Workshop, about 9,600 Lua files, to find false alarms.
"""

import json
import re
import sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "kit" / "tools"))
import check_addon as kit  # noqa: E402
from lua_reader import KEYWORDS, LuaFile, Problem, Report, calls_with_string, scripts, shorten, tokenize  # noqa: E402

GONE = {  # old name: what to write now
    "ValidEntity": "IsValid( ent )", "SinglePlayer": "game.SinglePlayer()", "MaxPlayers": "game.MaxPlayers()", "isDedicatedServer": "game.IsDedicated()",
    "GetWorldEntity": "game.GetWorld()", "WorldSound": "sound.Play( name, pos, level, pitch )", "SetMaterialOverride": "render.MaterialOverride( material )",
    "NewMesh": "Mesh()", "ParseParticleManifest": "game.AddParticles( file )", "GetAddonList": "engine.GetAddons()", "GetGamemodes": "engine.GetGamemodes()",
    "GetMountedContent": "engine.GetGames()", "IncludeClientFile": 'AddCSLuaFile( "file.lua" )',
    "file.FindInLua": 'file.Find( path, "LUA" )', "http.Get": "http.Fetch( url, onSuccess, onFailure )", "timer.IsTimer": "timer.Exists( name )",
}
GONE_LIBRARIES = {
    "datastream": "the net library: util.AddNetworkString, net.Start, net.WriteTable", "glon": "util.TableToJSON( t ) and util.JSONToTable( text )",
    "filex": "file.Append( name, text )", "server_settings": "GetConVar( name )",
}
GONE_METHODS = {
    "SetAngle": "SetAngles", "GetAngle": "GetAngles", "GetCursorAimVector": "GetAimVector", "SetModelWorldScale": "SetModelScale( number ), or EnableMatrix for each axis",
    **{f"{a}Material{b}": f"{a}{b}" for a in ("Set", "Get") for b in ("Float", "Int", "String", "Vector", "Texture", "Matrix")},
}
GONE_PANELS = {"DMultiChoice": "DComboBox", "DSysButton": "DButton"}
SEARCH_PATHS = '"DATA" for garrysmod/data, "GAME" for everything, "LUA" for Lua files'
ENTITY_LIKE = {"self", "ent", "entity", "prop", "weapon", "wep", "owner", "ply", "pl", "player", "vehicle", "ragdoll", "melon", "vm"}
ENGINE = {"GAMEMODE", "GM", "SWEP", "ENT", "TOOL", "EFFECT", "PANEL", "_G", "_R", "SERVER", "CLIENT"}
GAME_CLASSES = re.compile(r"base_(entity|anim|ai|brush|filter|point|nextbot|gmodentity|edit|ammo_ttt)|weapon_(base|cs_base|fists|flechettegun|medkit|ttt\w*|zm_\w+)|gmod_(?!wire_)\w+"
                          r"|(edit|widget|ttt)_\w+|item_\w+_ttt|manhack_welder|sent_ball|nb_example|prop_effect|env_skypaint|lua_run|ragdoll_motion|info_manipulate")
UNKNOWN = ": not in the GMod 13 function list and not defined in this add-on. Check the spelling."


@lru_cache(maxsize=1)
def names():
    return json.loads((Path(__file__).resolve().parent / "gmod13" / "names.json").read_text(encoding="utf-8"))


class Lua13(LuaFile):
    """Today's Lua knows one more sign in a text: \\z skips the spaces and line ends after it."""

    def __init__(self, path, name):
        super().__init__(path, name)
        if "\\z" in self.source:  # a \ at the end of a line does the same for the reader, and the lines keep their numbers
            self.source = re.sub(r"\\(?:z([^\S\n]*\n\s*)|.)", lambda m: "\\\n" * m[1].count("\n") if m[1] else m[0], self.source, flags=re.S)
            self.tokens, self.silenced, self.marks = tokenize(self.source)


class Checker13(Report):
    def __init__(self):
        super().__init__()
        n = names()
        self.globals, self.libraries = set(n["globals"]), {k: set(v) for k, v in n["libraries"].items()}
        self.methods = {m for v in n["methods"].values() for m in v}
        self.old_hooks = self.hooks = {h for v in n["hooks"].values() for h in v}
        self.defined_globals, self.defined_methods, self.defined_libraries, self.entity_functions = set(), set(), set(), set()

    def collect_definitions(self, files):
        files = list(files)
        kit.Checker.collect_definitions(self, files)
        for f in files:  # self:NetworkVar( "Int", 0, "Uses" ) and AccessorFunc( t, "m_Uses", "Uses" ) make GetUses and SetUses
            for i in range(len(f.tokens)):
                if f.text(i) in ("NetworkVar", "NetworkVarElement", "AccessorFunc") and f.text(i + 1) == "(":
                    for arg in f.args(i + 1)[1:]:
                        if name := f.string(arg[0]):
                            self.defined_methods |= {"Get" + name, "Set" + name}

    is_assigned = staticmethod(kit.Checker.is_assigned)
    is_parameter_or_local = staticmethod(kit.Checker.is_parameter_or_local)

    # ---- Lua code

    def check_lua(self, f):
        self.add_block_error(f)
        self.entities, self.particles = set(ENTITY_LIKE), {"particle"}
        self.in_the_menu = any(f.text(i) == "Spawnable" and f.text(i - 2) in ("SWEP", "ENT") and f.text(i + 2) == "true" for i in range(len(f.tokens)))
        for i in range(len(f.tokens)):  # local x = ents.Create( ... )
            if f.text(i) == "=" and f.is_name(i - 1) and [f.text(i + k) for k in (1, 2, 3)] == ["ents", ".", "Create"]:
                self.entities.add(f.text(i - 1).lower())
            if f.text(i) == "Add" and f.text(i - 1) == ":" and len(f.args(i + 1)) > 1 and f.text(self.start_of(f, i) - 1) == "=":  # local x = emitter:Add( "effects/spark", pos )
                self.particles.add(f.text(self.start_of(f, i) - 2).lower())
        for i, tok in enumerate(f.tokens):
            if tok.kind == "op" and tok.text in ("|", "&", "<<", ">>"):
                self.add("ERROR", f, tok.line, f"{tok.text}: this operator is gone. Use bit.bor, bit.band, bit.lshift or bit.rshift.")
            elif tok.kind == "string":
                self.check_string(f, i)
            elif tok.kind == "name" and tok.text not in KEYWORDS and tok.text not in ("continue", "goto"):
                self.check_name(f, i)
            if tok.text == "function" and tok.kind == "name":
                self.check_header(f, i)

    @staticmethod
    def start_of(f, i):
        """Where the value in front of the method at i begins: a.b.c:Method()"""
        start = i - 2
        while f.text(start - 1) in (".", ":") and f.is_name(start - 2):
            start -= 2
        return start

    def check_string(self, f, i):
        text, line = f.tokens[i].text, f.tokens[i].line
        call = f.text(i - 4) + "." + f.text(i - 2) if f.text(i - 1) == "(" and f.text(i - 3) == "." else ""
        if text in GONE_LIBRARIES and "require" in (f.text(i - 1), f.text(i - 2)):
            self.add("ERROR", f, line, f'require( "{text}" ): gone in GMod 13. Use {GONE_LIBRARIES[text]}.')
        if text == "weapon_cs_base" and f.text(i - 1) == "=" and f.text(i - 2) == "Base" and text not in self.own_classes:
            self.add("WARNING", f, line, "weapon_cs_base is not in GMod 13 any more. Use weapon_base, or bring your own copy along.")
        if call == "vgui.Create" and text in GONE_PANELS:
            self.add("ERROR", f, line, f"the panel {text} is gone in GMod 13. Use {GONE_PANELS[text]}.")
        if call == "language.Add" and (old := re.fullmatch(r"#?Tool_(\w+?)_(name|desc|0)", text)):
            self.add("WARNING", f, line, f'"{text}": in GMod 13 this text is called "tool.{old[1]}.{old[2]}".')

    def check_name(self, f, i):
        name, line, before, after = f.text(i), f.tokens[i].line, f.text(i - 1), f.text(i + 1)
        if before == ":":
            if f.text(i - 3) != "function" and (after in ("(", "{") or f.string(i + 1) is not None):
                self.check_method(f, i)
            return
        if before == ".":
            if f.text(i - 2) in ("SWEP", "ENT") and [after, f.text(i + 2)] == ["=", "true"] and name == "AdminSpawnable" and not self.in_the_menu:
                self.add("WARNING", f, line, "AdminSpawnable means nothing in GMod 13, so nobody finds this in the spawn menu. For admins only: Spawnable = true and AdminOnly = true.")
            return
        if name == "arg" and name not in self.defined_globals and (after in ("[", ".") or before in ("(", ",", "#") and after in (")", ",")):
            self.add("WARNING", f, line, "arg: a function( ... ) no longer gets this table in GMod 13. Write local arg = { ... } at its start.")
        elif after in (".", ":") and f.is_name(i + 2):
            self.check_library(f, i)
        elif after == "(" and before != "function" and name not in self.defined_globals:
            if name in GONE:
                self.add("ERROR", f, line, f"{name}: gone in GMod 13. Use {GONE[name]}.")
            elif name not in self.globals and name not in ENGINE:
                self.add("WARNING", f, line, f"{name}(){UNKNOWN}")

    def check_library(self, f, i):
        library, name, line = f.text(i), f.text(i + 2), f.tokens[i].line
        full = f"{library}.{name}"
        if library in self.defined_libraries and library not in self.libraries or f.text(i + 1) == ":":
            return
        if library in GONE_LIBRARIES:
            self.add("ERROR", f, line, f"{full}: gone in GMod 13. Use {GONE_LIBRARIES[library]}.")
        elif full in GONE:
            self.add("ERROR", f, line, f"{full}: gone in GMod 13. Use {GONE[full]}.")
        elif library in self.libraries and f.text(i + 3) == "(":
            if name not in self.libraries[library] and name not in self.defined_methods and library not in self.defined_globals:
                self.add("WARNING", f, line, f"{full}: not in the GMod 13 function list. Check the spelling.")
            else:
                self.check_call(f, i + 2, full)

    def check_call(self, f, i, full):
        args, line = f.args(i + 1), f.tokens[i].line
        first = lambda n: f.text(args[n][0]) if len(args) > n else ""
        if full == "surface.CreateFont" and len(args) > 2:
            self.add("ERROR", f, line, 'surface.CreateFont takes a name and a table: surface.CreateFont( "MyFont", { font = "Arial", size = 24, weight = 700 } ).')
        elif full in ("file.Exists", "file.Find", "file.IsDir", "file.Size", "file.Time") and (first(1) in ("true", "false") or len(args) == 1):
            self.add("ERROR", f, line, f"{full} needs to know where to look: {SEARCH_PATHS}.")
        elif full == "hook.Add" and args and f.string(args[0][0]) == "EntityTakeDamage" and first(2) == "function":
            self.check_damage(f, args[2][0])
        elif full in ("timer.Simple", "timer.Create"):
            place = 1 if full == "timer.Simple" else 3
            if len(args) > place and f.text(args[place][-1]) == ")" and first(place) not in ("function", "("):
                self.add("WARNING", f, line, "The function for the timer looks like a call, which runs at once. Pass a function: function() ... end")
            if len(args) > place + 1:
                self.add("ERROR", f, line, f"{full} no longer passes extra values on. Use them inside function() ... end.")

    def check_damage(self, f, i):
        if len(f.params(i)) > 2:
            self.add("ERROR", f, f.tokens[i].line, "EntityTakeDamage gets ( target, dmginfo ) in GMod 13. Use dmginfo:GetAttacker(), dmginfo:GetInflictor() and dmginfo:GetDamage().")

    def check_header(self, f, i):
        if "EntityTakeDamage" in (f.text(i + 3), f.text(i + 1)):
            self.check_damage(f, i)

    def check_method(self, f, i):
        name, line, args, receiver = f.text(i), f.tokens[i].line, f.args(i + 1) if f.text(i + 1) == "(" else [], f.text(i - 2).lower()
        if name in self.defined_methods:
            return
        if name in GONE_METHODS and name not in self.methods:
            self.add("ERROR", f, line, f":{name}: gone in GMod 13. Use {GONE_METHODS[name]}.")
        elif name == "SetWeaponHoldType":
            self.add("WARNING", f, line, "Use self:SetHoldType( name ) in GMod 13. SetWeaponHoldType is only for the game itself.")
        elif name == "SetColor" and receiver not in self.particles and (len(args) == 4 or len(args) == 3 and receiver in self.entities):  # numbers are right for a particle
            self.add("ERROR", f, line, "SetColor takes one colour in GMod 13: ent:SetColor( Color( r, g, b, a ) ).")
        elif name == "SetModelScale" and args and f.text(args[0][0]) == "Vector":
            self.add("ERROR", f, line, 'SetModelScale takes a number in GMod 13. For each axis: local m = Matrix() m:Scale( Vector( x, y, z ) ) ent:EnableMatrix( "RenderMultiply", m ).')
        elif name == "GetColor" and not args and receiver in self.entities and self.gives_to_several(f, self.start_of(f, i) - 1) and f.text(i + 3) not in (":", ".", ","):
            self.add("ERROR", f, line, "GetColor returns one colour in GMod 13: local c = ent:GetColor(), then c.r, c.g, c.b, c.a.")
        elif name not in self.methods and name not in self.hooks and name not in self.libraries["string"] and name not in ("IsValid",):
            self.add("WARNING", f, line, f":{name}(){UNKNOWN}")

    @staticmethod
    def gives_to_several(f, i):
        """Is the = at i that of r, g, b, a = ...? In { skin = 1, color = ... } there is a comma as well."""
        first = i - 1
        while f.text(first - 1) == "," and f.is_name(first - 2):
            first -= 2
        return f.text(i) == "=" and first < i - 1 and f.text(first - 1) not in ("{", ",", "=", ".")

    # ---- other add-ons

    def check_bases(self, files):
        """What is this add-on built on that is neither in it nor in the game? Then many functions come from there, and one entry for all of them is enough."""
        bases, own = {}, {m[1].lower() for n in files if (m := re.search(r"(?:^|/)(?:lua|entities)/(?:weapons|entities)/([^/]+?)(?:\.lua|/)", n))}
        for f in files.values():
            for i in range(len(f.tokens)):
                if f.text(i) == "Base" and f.text(i - 1) == "." and f.text(i - 2) in ("SWEP", "ENT") and f.text(i + 1) == "=" and (base := (f.string(i + 2) or "").lower()):
                    if base not in own and not GAME_CLASSES.fullmatch(base):
                        bases.setdefault(base, []).append((f, f.tokens[i].line, f.text(i - 2)))
        for base, places in bases.items():
            f, line, what = places[0]
            more = f" The same in {len(places) - 1} more place{'s' if len(places) > 2 else ''}." if len(places) > 1 else ""
            self.add("WARNING", f, line, f'{what}.Base = "{shorten(base, 200)}": neither in this add-on nor in the game. This add-on needs another one that has it.{more}')
        return sorted(bases)

    def sum_up(self, bases):
        """A function that nobody knows is one entry, not one for each line."""
        errors, places = {(p.file, p.line) for p in self.problems if p.level == "ERROR"}, {}
        self.problems = [p for p in self.problems if not ("function list" in p.message and (p.file, p.line) in errors)]
        for p in self.problems:
            if p.message.endswith(UNKNOWN):
                places.setdefault(p.message, []).append(p)
        self.problems = [p for p in self.problems if not p.message.endswith(UNKNOWN)]
        if bases and len(places) > 5:
            rare = sorted(places, key=lambda m: (len(places[m]), m.lower()))
            names_ = ", ".join(shorten(m.removesuffix(UNKNOWN), 80) + (f" {len(places[m])}x" if len(places[m]) > 1 else "") for m in rare[:80])
            self.problems.append(Problem("WARNING", "", 0, f"{len(places)} functions are neither in the GMod 13 function list nor in this add-on. They should come from the add-on that has "
                                         f"{' and '.join(shorten(b, 200) for b in bases[:5])}. A typing mistake would stand at the front of this list: {names_}"
                                         f"{f' and {len(rare) - 80} more' if len(rare) > 80 else ''}"))
            return
        for message, found in places.items():
            self.problems.append(Problem("WARNING", found[0].file, found[0].line, message + (f" It is used in {len(found)} lines." if len(found) > 1 else "")))

    # ---- folders

    def check_layout(self, root, files):
        self.sent = {s.replace("\\", "/").lower().split("/")[-1] for f in files.values() for s in calls_with_string(f, "AddCSLuaFile")}
        for wrong, right in {"sounds": "sound", "material": "materials", "model": "models", "map": "maps", "gamemode": "gamemodes"}.items():
            if (root / wrong).is_dir():
                self.add("ERROR", wrong + "/", 0, f"Wrong folder name. It must be '{right}'.")
        for wrong in ("weapons", "entities", "effects", "autorun", "stools"):
            if (root / wrong).is_dir():
                self.add("ERROR", wrong + "/", 0, f"Must be inside the lua folder: lua/{wrong}/.")
        for name in files:
            if name != name.lower() or " " in name:
                self.add("WARNING", name, 0, "Use small letters and no spaces in names. Linux servers care about it.")
        for kind in ("weapons", "entities"):
            folder = root / "lua" / kind
            for item in sorted(p for p in folder.iterdir() if p.is_dir() and p.name != "gmod_tool") if folder.is_dir() else ():
                self.check_item(f"lua/{kind}/{item.name}", {p.name for p in scripts(item)}, files)
            for name in sorted(f"lua/{kind}/{p.name}" for p in scripts(folder)) if kind == "entities" else ():  # the game sends a weapon by itself
                f = files[name]
                if any(f.text(i) == "ENT" for i in range(len(f.tokens))) and not self.only_for_the_server([f]) and not self.is_sent(f):
                    self.add("ERROR", name, 0, "Not sent to players. Write AddCSLuaFile() at the start of this file.")

    @staticmethod
    def only_for_the_server(files):
        """Triggers and other things without a body: no player's computer needs to know them."""
        return any(f.text(i) in ("Type", "Base") and f.text(i - 1) == "." and f.text(i - 2) == "ENT" and (f.string(i + 2) or "").removeprefix("base_") in ("brush", "point", "filter")
                   for f in files for i in range(len(f.tokens)))

    def is_sent(self, f):
        """Does a file send itself, or does another one next to it or in autorun send it?"""
        return f.name.split("/")[-1].lower() in self.sent or any(f.text(i) == "AddCSLuaFile" and f.text(i + 2) == ")" for i in range(len(f.tokens)))

    def check_item(self, here, has, files):
        read = next((n for n in ("init.lua", "shared.lua") if n in has), None)  # by the server, which takes only one of them
        if not has:
            self.add("WARNING", here + "/", 0, "No Lua files in this folder.")
        elif has.isdisjoint({"init.lua", "shared.lua", "cl_init.lua"}):
            self.add("WARNING", here + "/", 0, f"No init.lua or shared.lua, so the game makes no {'weapon' if '/weapons/' in here else 'entity'} from this folder. Fine for files that others include.")
        elif not read:
            self.add("ERROR", here + "/", 0, "The server needs init.lua or shared.lua.")
        if not read or self.only_for_the_server([files[f"{here}/{n}"] for n in sorted(has)]):
            return
        if has.isdisjoint({"cl_init.lua", "shared.lua"}):
            self.add("ERROR", here + "/", 0, "The players' computers need cl_init.lua or shared.lua.")
        sent = {s.replace("\\", "/").split("/")[-1].lower() for n in has for s in calls_with_string(files[f"{here}/{n}"], "AddCSLuaFile")}
        if "/weapons/" in here:  # of a weapon the game sends one file by itself
            sent.add("cl_init.lua" if read == "init.lua" else "shared.lua")
        for name in sorted({"cl_init.lua", "shared.lua"} & has):
            itself = any(f.text(i) == "AddCSLuaFile" and f.text(i + 2) == ")" for f in (files[f"{here}/{name}"],) for i in range(len(f.tokens)))
            if name not in sent and not itself:
                # A new init.lua only for this would take the place of shared.lua on the server.
                self.add("ERROR", f"{here}/{name}", 0, "Not sent to players. " + (f'Add AddCSLuaFile( "{name}" ) in {read}.' if name != read else "Write AddCSLuaFile() at the start of this file."))

    def check_includes(self, root, files):
        kit.Checker.check_includes(self, root, files)
        problems, self.problems = self.problems, []
        for p in problems:
            if p.message.startswith("Add AddCSLuaFile("):  # GMod 13 sends lua/autorun/client by itself
                continue
            if "no such file in this add-on" in p.message and (p.level == "WARNING" or re.fullmatch(r"lua/[^/]+/[^/]+", p.file)):  # in lua/effects the files of all add-ons lie side by side
                p = p._replace(level="WARNING", message=p.message + " Fine if the game or another add-on that this one needs has it.")
            self.problems.append(p)


def check(folder):
    folder = Path(folder)
    files = {p.relative_to(folder).as_posix(): Lua13(p, p.relative_to(folder).as_posix()) for p in scripts(folder, "**/*.lua")}
    c = Checker13()
    c.own_classes = {n.split("/")[2].removesuffix(".lua") for n in files if n.startswith(("lua/weapons/", "lua/entities/"))}
    c.collect_definitions(files.values())
    for f in files.values():
        c.check_lua(f)
    c.check_layout(folder, files)
    c.check_includes(folder, files)
    c.known["WARNING"].clear()  # what comes now explains other entries, so it must not be missing in a list that is full
    c.sum_up(c.check_bases(files))
    c.say_if_full()
    return c
