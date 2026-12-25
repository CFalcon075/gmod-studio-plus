"""Checks add-ons for GMod 9 (9.0.4). Used by check_addon.py with --target 9.

GMod 9 is a different world from GMod 10: plain Lua 5.0, server side only, no SWEP / ENT / TOOL tables,
and entities are numbers. So it has its own checker and its own list, data/gmod9_api_names.json.
"""

import json
import re
from bisect import bisect_left
from pathlib import Path

from lua_reader import KEYWORDS, Report, calls_with_position, has_file, scripts

DATA = Path(__file__).resolve().parent / "data"

# Lua 5.0, https://www.lua.org/manual/5.0/
LUA50_GLOBALS = set("assert collectgarbage dofile error getfenv getmetatable gcinfo ipairs loadfile loadlib loadstring next pairs pcall print rawequal rawget rawset require setfenv setmetatable tonumber tostring type unpack xpcall".split())
LUA50 = {
    "string": set("byte char dump find len lower rep sub upper format gfind gsub".split()),
    "table": set("concat foreach foreachi getn sort insert remove setn".split()),
    "math": set("abs acos asin atan atan2 ceil cos deg exp floor log log10 max min mod pow rad sin sqrt tan frexp ldexp random randomseed pi".split()),
    "coroutine": set("create resume status wrap yield".split()),
    "debug": set("debug gethook getinfo getlocal getupvalue setlocal setupvalue sethook traceback".split()),
}
LUA50_INSTEAD = {
    "string.gmatch": "Use string.gfind( s, pattern ).",
    "string.match": "Use local _, _, found = string.find( s, \"(pattern)\" ).",
    "math.fmod": "Use math.mod( a, b ).",
    "math.huge": "Use a big number such as 1e30.",
    "math.modf": "Use math.floor( x ) and x - math.floor( x ).",
    "math.Rand": "Use a + math.random() * ( b - a ).",
    "math.Clamp": "Use math.max( low, math.min( high, x ) ).",
    "math.Round": "Use math.floor( x + 0.5 ).",
    "string.Explode": "Loop with string.gfind( s, \"[^ ]+\" ).",
    "table.Count": "Count in a loop, or use table.getn( t ) for a list.",
    "table.HasValue": "Compare in a loop: for _, v in pairs( t ) do ... end",
}
OPERATORS = {
    "!=": "Write ~=.",
    "!": "Write not.",
    "&&": "Write and.",
    "||": "Write or.",
    "#": "Write table.getn( t ), or string.len( s ) for text.",
    "%": "Write math.mod( a, b ).",
    "|": "Add the numbers instead.",
    "&": "There is no such operator.",
    "<<": "There is no such operator.",
    ">>": "There is no such operator.",
    "::": "There is no goto.",
}
PLAYER_INFO = set("name connected ping packetloss networkid health armor alive kills deaths team weapon model entindex".split())
MUST_HAVE = {"getClassName", "getPrintName", "getViewModel", "getWorldModel"}
GMOD10_TABLES = {"SWEP", "ENT", "TOOL", "GM", "GAMEMODE", "EFFECT", "PANEL"}
SHIPPED_INCLUDES = set("defines concommands backcompat vector3 luathink player misc events timers eventhook".split())
MOD_INFO_KEYS = set("name version author_name author_email icon description gfc searchpath".split())  # all keys seen in real files
MOD_INFO_INSTEAD = {"author": "author_name", "info": "description", "email": "author_email"}
HIDDEN_CATEGORIES = {"football", "build", "hideandseek"}  # left out by the game's own swep_menu.lua


def is_mod_folder(folder):
    return mod_info(folder) is not None


def mod_info(folder):
    return next((p for p in folder.iterdir() if p.is_file() and p.name.lower() == "modinfo.txt"), None)


def load_names():
    return json.loads((DATA / "gmod9_api_names.json").read_text(encoding="utf-8"))


def argument_range(text):
    """'a, b [, c, d]' -> (2, 4). '...' means any number."""
    if "..." in text:
        return len([a for a in text.split("...")[0].split(",") if a.strip()]), 99
    needed, _, optional = text.partition("[")
    count = lambda part: len([a for a in re.split(r"[,\]\[]", part) if a.strip()])
    return count(needed), count(needed) + count(optional)


class Gmod9Checker(Report):
    def __init__(self):
        super().__init__()
        self.names = load_names()
        self.functions = {**self.names["functions"], **self.names["helpers"]}
        self.by_small_letters = {n.lower(): n for n in self.functions}
        self.weapon_names = set(self.names["weapon_callbacks"]) | set(self.names["weapon_settings"])
        self.weapon_small = {n.lower(): n for n in self.weapon_names}
        self.events = set(self.names["events"]) | set(self.names["gamerules"])
        self.constant_groups = {c.split("_")[0] for c in self.names["constants"]} - {"D", "IN", "DEFAULT"}
        self.constants = set(self.names["constants"])
        self.instead = {new: old for old, _, news in self.names["same_job"] for new in news}
        later = json.loads((DATA / "old_api_names.json").read_text(encoding="utf-8"))
        self.later_libraries = set(later["libraries"]) - set(LUA50)
        self.later_globals = set(later["globals"])
        self.defined, self.defined_members = set(), set()

    def fix(self, name):
        """The GMod 9 way to do what a GMod 10 function does."""
        if name in self.instead:
            return f"In GMod 9: {self.instead[name]}"
        library, dot, word = name.rpartition(":" if ":" in name else ".")
        starts = ["_" + library + "."] if library in ("file", "util") else ["_Ent", "_Player", "_phys.", "_util.", "_player.", "_npc.", ""] if dot == ":" else ["_"]
        found = [start + word for start in starts if start + word in self.functions]
        if found:
            return "In GMod 9: " + " or ".join(f"{n}( {self.functions[n]} )" for n in found[:2])
        return "This kit knows no GMod 9 way to do it."

    # -- one add-on or one file

    def run(self, path, files):
        for f in files.values():
            self.collect(f)
        for f in files.values():
            self.check_lua(f)
        if path.is_dir():
            self.check_layout(path, files)

    def collect(self, f):
        """Names that the add-on makes itself. They are never reported."""
        for i in range(len(f.tokens)):
            t, before, after = f.text(i), f.text(i - 1), f.text(i + 1)
            if t == "function":
                self.defined.update(f.params(i))
            elif t in ("local", "for"):  # local a, b = ...   for a, b in ...
                j = i + 1
                while f.is_name(j):
                    self.defined.add(f.text(j))
                    j += 2 if f.text(j + 1) == "," else 1
                    if f.text(j - 1) != ",":
                        break
            if not f.is_name(i):
                continue
            if before in (".", ":"):
                if after == "=" or f.text(i - 3) == "function":
                    self.defined_members.add(t)
            elif before == "function" or after == "=":
                if t not in GMOD10_TABLES:
                    self.defined.add(t)
                if before in ("{", ",", ";"):  # { name = ... }
                    self.defined_members.add(t)

    @staticmethod
    def is_weapon(f):
        if f.name.startswith("lua/"):
            return f.name.startswith("lua/weapons/")
        return sum(f.text(i) in ("getClassName", "getViewModel", "getPrintName", "onPrimaryAttack") and f.text(i - 1) == "function" for i in range(len(f.tokens))) >= 2

    # -- Lua code

    def check_lua(self, f):
        self.add_block_error(f)
        for line, text in f.marks:
            what = "[=[ ]=]" if text[0] != "/" else text[:2]
            fix = "Write [[ ]]." if text[0] != "/" else "Comments start with --."
            self.add("ERROR", f, line, f"{what} is not plain Lua 5.0. {fix} [L50]")
        weapon = self.is_weapon(f)
        for i, tok in enumerate(f.tokens):
            t = f.text(i)
            if tok.kind == "op":
                if t in OPERATORS:
                    self.add("ERROR", f, tok.line, f"{t} is not in Lua 5.0, which GMod 9 uses. {OPERATORS[t]} [L50]")
                elif t == "..." and not self.is_parameter(f, i):
                    self.add("ERROR", f, tok.line, "... can only stand in the function header in Lua 5.0. Inside the function use the table arg and arg.n. [L50]")
            elif tok.kind == "name" and t not in KEYWORDS:
                self.check_name(f, i, weapon)
        self.check_calls(f)
        if weapon:
            self.check_weapon(f)

    @staticmethod
    def is_parameter(f, i):
        j = i - 1
        while f.is_name(j) or f.text(j) == ",":
            j -= 1
        if f.text(j) != "(":
            return False
        while j >= 0 and (f.is_name(j - 1) or f.text(j - 1) in (".", ":")):
            j -= 1
        return f.text(j - 1) == "function"

    def check_name(self, f, i, weapon):
        name, line = f.text(i), f.tokens[i].line
        before, after = f.text(i - 1), f.text(i + 1)

        if name in ("continue", "goto") and before not in (".", ":") and after not in ("(", ".", ":", "=", "["):
            self.add("ERROR", f, line, f"{name} is not in Lua 5.0. Put the rest of the loop inside an if. [L50]")
            return
        if before in (".", ":"):
            if before == ":" and f.text(i - 3) != "function" and (after in ("(", "{") or f.string(i + 1) is not None):
                self.check_method(f, i)
            return
        if name in GMOD10_TABLES and after in (".", ":"):
            self.add("ERROR", f, line, f"{name}{after}{f.text(i + 2)}: the {name} table came with GMod 10. A GMod 9 weapon is one file with plain functions, and there are no scripted entities or tools. See docs/gmod9.md. [G9LUA, G9DOC]")
        elif after == "." and f.is_name(i + 2):
            self.check_library(f, i)
        elif after == "(" or (f.string(i + 1) is not None and before != "function"):
            if before != "function":
                self.check_call(f, i, weapon)
        elif before != "function" and name.upper() == name and "_" in name and name.split("_")[0] in self.constant_groups and name not in self.constants and name not in self.defined:
            self.add("WARNING", f, line, f"{name}: this constant is not in GMod 9's list, so it is nil. [G9LUA]")

    def check_method(self, f, i):
        name, line = f.text(i), f.tokens[i].line
        if name in self.defined_members:
            return
        if name in LUA50["string"] or name in ("gmatch", "match"):
            self.add("ERROR", f, line, f":{name}(): text has no functions of its own in Lua 5.0. Write string.{'gfind' if name == 'gmatch' else 'find' if name == 'match' else name}( text, ... ). [L50]")
        else:
            self.add("ERROR", f, line, f":{name}(): entities and players are plain numbers in GMod 9, without functions of their own. {self.fix(':' + name)} [G9DOC]")

    def check_library(self, f, i):
        library, name, line = f.text(i), f.text(i + 2), f.tokens[i].line
        full = f"{library}.{name}"
        if name in self.defined_members and (library in self.defined or library in LUA50) and full not in LUA50_INSTEAD:
            return
        if library in ("os", "io") and library not in self.defined:
            self.add("ERROR", f, line, f"{full}: GMod 9.0.2 removed the {library} library. {'For files use _file.Read, _file.Write and so on.' if library == 'io' else 'For time use _CurTime().'} [G9WIKI]")
        elif library in LUA50:
            if name not in LUA50[library]:
                self.add("ERROR", f, line, f"{full} is not in Lua 5.0. {LUA50_INSTEAD.get(full, 'Write it yourself with what the Lua 5.0 manual has.')} [L50]")
        elif library.startswith("_") and library not in self.defined:
            self.check_engine_name(f, i, full)
        elif library in self.later_libraries and library not in self.defined:
            self.add("ERROR", f, line, f"{full}: the {library} library came with GMod 10 or later. {self.fix(full)} [G9DOC]")

    def check_call(self, f, i, weapon):
        name, line = f.text(i), f.tokens[i].line
        if name in self.defined:
            return
        if name in self.names["helpers"]:
            if weapon and name not in self.names["weapon_helpers"]:
                self.add("ERROR", f, line, f"{name}: weapon scripts do not have this helper. Run it in the main script with _RunString( \"...\" ). [G9LUA]")
            else:
                self.check_arguments(f, i, name)
        elif name.startswith("_") or name.lower() in self.by_small_letters:
            self.check_engine_name(f, i, name)
        elif name in LUA50_GLOBALS or name in self.events or name in self.weapon_names:
            return
        elif name in ("select", "module", "load"):
            self.add("ERROR", f, line, f"{name}() is not in Lua 5.0. [L50]")
        elif name in self.instead or name in self.later_globals:
            self.add("ERROR", f, line, f"{name}(): came with GMod 10 or later. {self.fix(name)} [G9DOC]")
        else:
            self.add("WARNING", f, line, f"{name}(): not in the GMod 9 function list and not defined in this add-on. Check the spelling. [G9DOC]")

    def check_engine_name(self, f, i, name):
        line = f.tokens[i].line
        if name in self.functions:
            self.check_arguments(f, i + (2 if "." in name else 0), name)
        elif name in self.names["old_names"]:
            self.add("WARNING", f, line, f"{name}: old name. Use {self.names['old_names'][name]}. [G9LUA]")
        elif name.lower() in self.by_small_letters:
            self.add("ERROR", f, line, f"{name}: wrong capital letters. Write {self.by_small_letters[name.lower()]}. [G9DOC]")
        else:
            self.add("WARNING", f, line, f"{name}: not in the GMod 9 function list. Check the spelling. [G9DOC]")

    def check_arguments(self, f, i, name):
        """i is the last word of the name, so '(' comes next."""
        if f.text(i + 1) != "(" or name in self.defined:
            return
        args = f.args(i + 1)
        low, high = argument_range(self.functions[name])
        last = "".join(f.text(j) for j in args[-1][-1:]) if args else ""
        if len(args) > high or (len(args) < low and last not in (")", "...")):
            self.add("WARNING", f, f.tokens[i].line, f"{name} takes ( {self.functions[name]} ), but gets {len(args)} value(s). [G9DOC]")

    def check_calls(self, f):
        """Calls that are spelled right but do something else than expected."""
        precached = any(f.text(i) == "_EntPrecacheModel" for i in range(len(f.tokens)))
        returns = [i for i in range(len(f.tokens)) if f.text(i) == "return" and f.text(i + 1) not in ("end", ";", "else", "elseif")]  # those with a value
        for i in range(len(f.tokens)):
            name, line = f.text(i), f.tokens[i].line
            if f.text(i + 1) != "(" or f.text(i - 1) == "function":
                continue
            args = f.args(i + 1)
            first = f.string(args[0][0]) if args and len(args[0]) == 1 else None
            if name == "HookEvent" and first is not None:
                self.check_hook(f, line, first, args, returns)
            elif name == "_PlayerInfo" and len(args) == 2 and len(args[1]) == 1:
                request = f.string(args[1][0])
                if request is not None and request not in PLAYER_INFO:
                    self.add("ERROR", f, line, f'_PlayerInfo does not know "{request}". It knows: {", ".join(sorted(PLAYER_INFO))}. [G9DOC, G9LUA]')
            elif name == "_ServerCommand" and first is not None and not first.endswith("\\n"):
                self.add("WARNING", f, line, "_ServerCommand: the text must end with \\n, or the command may not run. [G9DOC]")
            elif name == "_EntSetModel" and not precached:
                self.add("WARNING", f, line, "_EntSetModel: load the model first with _EntPrecacheModel( model ), here or in another file of the mod. [G9DOC]")
            elif name == "AddTimer" and len(args) > 2 and f.text(args[2][-1]) == ")" and f.text(args[2][0]) != "function":
                self.add("WARNING", f, line, "AddTimer: the third value looks like a call, which runs at once. Pass the function without (), and its values after it.")

    def check_hook(self, f, line, event, args, returns):
        if event not in self.names["events"]:
            right = {e.lower(): e for e in self.names["events"]}.get(event.lower())
            if right:
                self.add("ERROR", f, line, f'HookEvent "{event}": wrong capital letters. Write "{right}". [G9LUA]')
            else:
                self.add("WARNING", f, line, f'HookEvent "{event}": not in the GMod 9 event list. [G9LUA]')
        elif event in self.names["returns"] and len(args) > 1 and f.text(args[1][0]) == "function":
            if bisect_left(returns, args[1].start) < bisect_left(returns, args[1].stop):
                self.add("WARNING", f, line, f"HookEvent ignores what your function returns. To decide something, replace the event itself: function {event}( {self.names['events'][event]} ) ... return ... end [G9LUA]")

    def check_weapon(self, f):
        made = {f.text(i): f.tokens[i].line for i in range(len(f.tokens)) if f.is_name(i) and f.text(i - 1) == "function"}
        for name, line in made.items():
            right = self.weapon_small.get(name.lower())
            if right and right != name:
                self.add("ERROR", f, line, f"function {name}: wrong capital letters, so the game never calls it. Write {right}. [G9LUA]")
        for i in range(len(f.tokens)):
            if [f.text(i + k) for k in range(5)] == ["getMaxClipPrimary", "(", ")", "return", "-"]:
                self.add("WARNING", f, f.tokens[i].line, "Clip size -1 for left click: players reported that left click can stop working. Use 1, and ammo type \"none\". [G9WIKI, G9CODE]")
        missing = MUST_HAVE - set(made)
        if missing:
            self.add("WARNING", f, 0, f"Not set: {', '.join(sorted(missing))}. The weapon then uses the value from the game's base.lua. [G9WIKI]")

    # -- folders

    def check_layout(self, root, files):
        info = mod_info(root)
        if info is None:
            hint = " info.txt is the name for GMod 10-12." if (root / "info.txt").is_file() else " addon.json is for GMod 13." if (root / "addon.json").is_file() else ""
            self.add("WARNING", "ModInfo.txt", 0, f"Missing.{hint} Without it the folder does not work in gmod9/mods/, only by copying its lua folder into gmod9/. [G9WIKI, GMDE]")
        else:
            for key in self.check_info(info, info.name, "ModInfo", "G9LUA") or []:
                if key.lower() not in MOD_INFO_KEYS:
                    fix = f'Write "{MOD_INFO_INSTEAD[key.lower()]}".' if key.lower() in MOD_INFO_INSTEAD else "Leave it out."
                    self.add("WARNING", info.name, 0, f'"{key}": no real ModInfo.txt has this key. {fix} [G9LUA, G9CODE]')
        for name, right in {"sounds": "sound", "material": "materials", "model": "models", "map": "maps", "gamemodes": "lua/gamemodes", "weapons": "lua/weapons", "init": "lua/init"}.items():
            if (root / name).is_dir():
                self.add("ERROR", name + "/", 0, f"Wrong place or name. It must be '{right}'. [G9WIKI]")
        lua = root / "lua"
        for name, text in {
            "autorun": "GMod 9 runs lua/init/*.lua at map start",
            "entities": "GMod 9 has no scripted entities. Create a built-in one with _EntCreate and control it from lua/init/",
            "effects": "GMod 9 has no Lua effects. Use the _Effect functions with a built-in effect",
            "weapons/gmod_tool": "GMod 9 has no scripted tools. Make a weapon or a console command",
            "vgui": "GMod 9 has no Lua on the client. Use the _GModText and _GModRect functions",
        }.items():
            if (lua / name).is_dir():
                self.add("ERROR", f"lua/{name}/", 0, f"This folder is for GMod 10 and later. {text}. [G9WIKI]")
        for path in scripts(lua, "**/*.lua"):
            self.check_place(path.relative_to(root).as_posix())
        for name, f in files.items():
            for function in ("_OpenScript", "_PlayerGiveSWEP"):
                self.check_paths(root, f, function)

    def check_place(self, name):
        parts = name.split("/")
        if name != name.lower() or " " in name:
            self.add("WARNING", name, 0, "Use small letters and no spaces in Lua file and folder names. Linux servers care about it.")
        if parts[1:] in (["init", "init.lua"], ["init", "swep_menu.lua"], ["weapons", "base.lua"]) or (parts[1] == "includes" and len(parts) == 3 and parts[2][:-4] in SHIPPED_INCLUDES):
            self.add("ERROR", name, 0, "This replaces a file of the game itself and can break every other mod. Use your own file name. [G9LUA, GMDE]")
        elif parts[1] == "weapons" and parts[2:3] != ["gmod_tool"]:
            if len(parts) == 3:
                self.add("WARNING", name, 0, f"Put it into a folder: lua/weapons/my_pack/{parts[2]}. The weapon menu lists only folders. [GMDE]")
            elif len(parts) > 4:
                level = "ERROR" if parts[-1] in ("shared.lua", "init.lua", "cl_init.lua") else "WARNING"
                self.add(level, name, 0, f"A GMod 9 weapon is one file: lua/weapons/{parts[2]}/{parts[3]}.lua. [G9LUA, GMDE]")
            elif parts[-1] in ("shared.lua", "init.lua", "cl_init.lua"):
                self.add("ERROR", name, 0, f"This is the GMod 10 layout. A GMod 9 weapon is one file: lua/weapons/my_pack/{parts[2]}.lua. [G9LUA, GMDE]")
            elif parts[2] in HIDDEN_CATEGORIES:
                self.add("WARNING", name, 0, f"The weapon menu hides the folder '{parts[2]}'. Use another name. [GMDE]")

    def check_paths(self, root, f, function):
        found = calls_with_position(f, "_OpenScript") if function == "_OpenScript" else [
            (i, f.string(a[1][0])) for i in range(len(f.tokens)) if f.text(i) == function
            for a in [f.args(i + 1)] if len(a) == 2 and len(a[1]) == 1 and f.string(a[1][0]) is not None]
        for i, text in found:
            path = text.replace("\\", "/").lstrip("/")
            if path.lower().startswith("lua/"):
                self.add("ERROR", f, f.tokens[i].line, f'{function}: the path starts below lua/, so write "{path[4:]}". [G9LUA]')
            elif function == "_PlayerGiveSWEP" and any(has_file(root / "lua" / start, path + ".lua") for start in ("", "weapons")):
                continue  # the short form "my_pack/weapon_x", which real gamemodes use too
            elif not has_file(root / "lua", path) and not re.match(r"includes/|gamemodes/default/", path):
                self.add("WARNING", f, f.tokens[i].line, f'{function}: "{path}" is not in this add-on.')
