"""Checks an add-on for today's Garry's Mod (GMod 13). It reads the files only and never runs Lua.

It does the same job as the kit's checker for GMod 10 to 12 and uses the kit's Lua reader. The names come from gmod13/names.json,
the rules below from the kit's page "GMod 12 compared with GMod 13", read in the other direction, and were looked up in the wiki.
"""

import json
import re
import sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "kit" / "tools"))
import check_addon as kit  # noqa: E402
from lua_reader import KEYWORDS, LuaFile, Report, calls_with_string  # noqa: E402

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


@lru_cache(maxsize=1)
def names():
    return json.loads((Path(__file__).resolve().parent / "gmod13" / "names.json").read_text(encoding="utf-8"))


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
        self.entities = set(ENTITY_LIKE)
        for i in range(len(f.tokens)):  # local x = ents.Create( ... )
            if f.text(i) == "=" and f.is_name(i - 1) and [f.text(i + k) for k in (1, 2, 3)] == ["ents", ".", "Create"]:
                self.entities.add(f.text(i - 1).lower())
        for i, tok in enumerate(f.tokens):
            if tok.kind == "op" and tok.text in ("|", "&", "<<", ">>"):
                self.add("ERROR", f, tok.line, f"{tok.text}: this operator is gone. Use bit.bor, bit.band, bit.lshift or bit.rshift.")
            elif tok.kind == "string":
                self.check_string(f, i)
            elif tok.kind == "name" and tok.text not in KEYWORDS and tok.text not in ("continue", "goto"):
                self.check_name(f, i)
            if tok.text == "function" and tok.kind == "name":
                self.check_header(f, i)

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
            if f.text(i - 2) in ("SWEP", "ENT") and after == "=" and name == "AdminSpawnable":
                self.add("WARNING", f, line, "AdminSpawnable means nothing in GMod 13. For admins only: Spawnable = true and AdminOnly = true.")
            return
        if name == "arg" and name not in self.defined_globals and (after in ("[", ".") or before in ("(", ",", "#") and after in (")", ",")):
            self.add("WARNING", f, line, "arg: a function( ... ) no longer gets this table in GMod 13. Write local arg = { ... } at its start.")
        elif after in (".", ":") and f.is_name(i + 2):
            self.check_library(f, i)
        elif after == "(" and before != "function" and name not in self.defined_globals:
            if name in GONE:
                self.add("ERROR", f, line, f"{name}: gone in GMod 13. Use {GONE[name]}.")
            elif name not in self.globals and name not in ENGINE:
                self.add("WARNING", f, line, f"{name}(): not in the GMod 13 function list and not defined in this add-on. Check the spelling.")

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
        start = i - 2  # of the whole value before the colon: trace.Entity
        while f.text(start - 1) in (".", ":") and f.is_name(start - 2):
            start -= 2
        if name in self.defined_methods:
            return
        if name in GONE_METHODS and name not in self.methods:
            self.add("ERROR", f, line, f":{name}: gone in GMod 13. Use {GONE_METHODS[name]}.")
        elif name == "SetWeaponHoldType":
            self.add("WARNING", f, line, "Use self:SetHoldType( name ) in GMod 13. SetWeaponHoldType is only for the game itself.")
        elif name == "SetColor" and (len(args) == 4 or len(args) == 3 and receiver in self.entities):  # three numbers are right for a particle
            self.add("ERROR", f, line, "SetColor takes one colour in GMod 13: ent:SetColor( Color( r, g, b, a ) ).")
        elif name == "SetModelScale" and args and f.text(args[0][0]) == "Vector":
            self.add("ERROR", f, line, 'SetModelScale takes a number in GMod 13. For each axis: local m = Matrix() m:Scale( Vector( x, y, z ) ) ent:EnableMatrix( "RenderMultiply", m ).')
        elif name == "GetColor" and not args and receiver in self.entities and f.text(start - 1) == "=" and f.text(start - 3) == "," and f.text(i + 3) not in (":", "."):
            self.add("ERROR", f, line, "GetColor returns one colour in GMod 13: local c = ent:GetColor(), then c.r, c.g, c.b, c.a.")
        elif name not in self.methods and name not in self.hooks and name not in self.libraries["string"] and name not in ("IsValid",):
            self.add("WARNING", f, line, f":{name}(): not in the GMod 13 function list and not defined in this add-on. Check the spelling.")

    # ---- folders

    def check_layout(self, root, files):
        for wrong, right in {"sounds": "sound", "material": "materials", "model": "models", "map": "maps", "gamemode": "gamemodes"}.items():
            if (root / wrong).is_dir():
                self.add("ERROR", wrong + "/", 0, f"Wrong folder name. It must be '{right}'.")
        for wrong in ("weapons", "entities", "effects", "autorun", "stools"):
            if (root / wrong).is_dir():
                self.add("ERROR", wrong + "/", 0, f"Must be inside the lua folder: lua/{wrong}/.")
        for path in root.rglob("*.lua"):
            name = path.relative_to(root).as_posix()
            if name != name.lower() or " " in name:
                self.add("WARNING", name, 0, "Use small letters and no spaces in names. Linux servers care about it.")
        for kind in ("weapons", "entities"):
            folder = root / "lua" / kind
            for item in sorted(p for p in folder.iterdir() if p.is_dir() and p.name != "gmod_tool") if folder.is_dir() else ():
                self.check_item(f"lua/{kind}/{item.name}", {p.name for p in item.glob("*.lua")}, files)
            for name in sorted(f"lua/{kind}/{p.name}" for p in folder.glob("*.lua")) if folder.is_dir() else ():
                if not self.is_sent(name, files):
                    self.add("ERROR", name, 0, "Not sent to players. Write AddCSLuaFile() at the start of this file.")

    @staticmethod
    def is_sent(name, files):
        """Does a file send itself, or does another one next to it or in autorun send it?"""
        f = files[name]
        itself = any(f.text(i) == "AddCSLuaFile" and (f.text(i + 2) == ")") for i in range(len(f.tokens)))
        return itself or any(s.replace("\\", "/").lower().split("/")[-1] == name.split("/")[-1] for g in files.values() for s in calls_with_string(g, "AddCSLuaFile"))

    def check_item(self, here, has, files):
        if not has:
            self.add("WARNING", here + "/", 0, "No Lua files in this folder.")
        elif has.isdisjoint({"init.lua", "shared.lua"}):
            self.add("ERROR", here + "/", 0, "The server needs init.lua or shared.lua.")
        elif has.isdisjoint({"cl_init.lua", "shared.lua"}):
            self.add("ERROR", here + "/", 0, "The players' computers need cl_init.lua or shared.lua.")
        sent = {s.replace("\\", "/").split("/")[-1].lower() for n in has for s in calls_with_string(files[f"{here}/{n}"], "AddCSLuaFile")}
        for name in sorted({"cl_init.lua", "shared.lua"} & has):
            itself = any(f.text(i) == "AddCSLuaFile" and f.text(i + 2) == ")" for f in (files[f"{here}/{name}"],) for i in range(len(f.tokens)))
            if name not in sent and not itself:
                self.add("ERROR", f"{here}/{name}", 0, f'Not sent to players. Add AddCSLuaFile( "{name}" ) in init.lua.')

    def check_includes(self, root, files):
        kit.Checker.check_includes(self, root, files)
        self.problems = [p for p in self.problems if not p.message.startswith("Add AddCSLuaFile(")]  # GMod 13 sends lua/autorun/client by itself


def check(folder):
    folder = Path(folder)
    files = {p.relative_to(folder).as_posix(): LuaFile(p, p.relative_to(folder).as_posix()) for p in sorted(folder.rglob("*.lua"))}
    c = Checker13()
    c.own_classes = {n.split("/")[2].removesuffix(".lua") for n in files if n.startswith(("lua/weapons/", "lua/entities/"))}
    c.collect_definitions(files.values())
    for f in files.values():
        c.check_lua(f)
    c.check_layout(folder, files)
    c.check_includes(folder, files)
    errors = {(p.file, p.line) for p in c.problems if p.level == "ERROR"}
    c.problems = [p for p in c.problems if not ("function list" in p.message and (p.file, p.line) in errors)]
    return c
