"""Check a Garry's Mod add-on, gamemode or Lua file against an OLD version of the game.

    python check_addon.py <folder or .lua file> --target 9|10|11|12|vNN [--strict] [--only-errors]

It reads the files only. It never runs Lua and never changes anything.
ERROR   = will not work on the target version (GMod 13-only call, wrong folder layout, ...)
WARNING = probably wrong, or nobody could confirm it
Exit code: 0 = no errors, 1 = errors found (with --strict: errors or warnings), 2 = bad command.

Put  -- check: ok  at the end of a Lua line to silence that line.
Rules live in data/api_rules.json, the old function lists in data/old_api_names.json,
the constants in data/old_constants.json.
GMod 9 is too different for these rules. It has its own checker, gmod9_checker.py.
"""

import argparse
import difflib
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # keep this folder tidy
from gmod9_checker import Gmod9Checker, is_mod_folder, load_names  # noqa: E402
from lua_reader import KEYWORDS, MOST_PROBLEMS, LuaFile, Report, calls_with_position, calls_with_string, has_file, scripts  # noqa: E402

DATA = Path(__file__).resolve().parent / "data"
LAST_BUILD = {"10": 32, "11": 82, "12": 142}  # last build of each version, from the archive.flatgrass.net timeline
FIRST_GMOD13_BUILD = 143
GMOD9 = -9  # GMod 9 has no build number here
CONSTANT = re.compile(r"[A-Z][A-Z0-9]*_[A-Z0-9_]+")
# Add-ons and gamemodes make their own names with these beginnings, so an unknown one means nothing.
FREE_PREFIXES = {"TEAM", "GAMEMODE", "CLASS", "WEAPON", "BOX", "BUTTON", "LAST", "NUM", "ALL", "DONT", "CT"}


# ---------------------------------------------------------------- the checks

class Checker(Report):
    """GMod 10, 11 and 12. GMod 9 has its own checker in gmod9_checker.py."""

    def __init__(self, target):
        super().__init__()
        self.target = target
        self.names = json.loads((DATA / "old_api_names.json").read_text(encoding="utf-8"))
        rules = json.loads((DATA / "api_rules.json").read_text(encoding="utf-8"))["rules"]
        self.rules = {}
        self.text_rules = []
        for rule in rules:
            for name in rule["names"]:
                if rule["kind"] == "text":
                    self.text_rules.append((re.compile(name, re.I), rule))
                else:
                    self.rules[rule["kind"], name] = rule
        self.constants = json.loads((DATA / "old_constants.json").read_text(encoding="utf-8"))["constants"]
        self.constant_prefixes = {name.split("_")[0] for name in self.constants if "_" in name} - FREE_PREFIXES
        self.old_globals = set(self.names["globals"])
        gmod9 = load_names()
        self.gmod9_names = (set(gmod9["functions"]) | set(gmod9["helpers"]) | set(gmod9["old_names"])) - self.old_globals
        self.gmod9_fixes = {}
        for old, new, _ in gmod9["same_job"]:
            for name in re.findall(r"_?[A-Za-z][\w.]*(?=\()", old):
                self.gmod9_fixes.setdefault(name, new)
        self.old_methods = {m for names in self.names["methods"].values() for m in names}
        self.old_hooks = {h for names in self.names["hooks"].values() for h in names}
        self.weapon_hooks = set(self.names["hooks"]["SWEP"])
        # A method name only counts as "new since vN" when every class that has it says so.
        since = self.names["since"]["methods"]
        self.method_since = {}
        for method in {m for names in since.values() for m in names}:
            classes = [c for c, names in self.names["methods"].items() if method in names]
            builds = [since.get(c, {}).get(method) for c in classes]
            if builds and None not in builds:
                self.method_since[method] = min(builds)
        self.not_in_list = self.missing_from_game_list()
        self.defined_globals, self.defined_methods, self.defined_libraries = set(), set(), set()
        self.entity_functions = set()  # function ENT:Name, without the hooks the game calls
        self.asks_for_wiremod = False
        self.similar = {}  # unknown constant: a known one with nearly the same name

    def missing_from_game_list(self):
        """Names that a dated function list from inside the game does not have: {name: build of that list}."""
        found = {}
        for build in (15, 33, 37, 54, 111):
            if self.target > build:
                continue
            missing = set(self.names["game_lists"][str(build)])
            found.update({name: build for name in missing if ":" not in name})
            # A method only counts as missing when no class has it.
            for method in {name.split(":")[1] for name in missing if ":" in name}:
                classes = [c for c, names in self.names["methods"].items() if method in names]
                if all(f"{c}:{method}" in missing for c in classes):
                    found[f":{method}"] = build
        return found

    # -- reporting

    def apply_rule(self, kind, name, file, line, shown=None):
        """Report the rule for this name, if there is one. True when a rule exists (whether it fired or not)."""
        rule = self.rules.get((kind, name))
        if rule:
            self.judge(rule, shown or name, file, line)
        return rule is not None

    def judge(self, rule, shown, file, line):
        first, last = rule.get("from", 0), rule.get("until", 10**6)
        if first <= self.target <= last:
            if first:
                self.needs.setdefault(first, set()).add(shown)
            return
        if "when" in rule:
            when = rule["when"]
        elif first >= FIRST_GMOD13_BUILD:
            when = "GMod 13 only"
        elif self.target < first:
            when = f"exists only from build v{first}"
        else:
            when = f"no longer exists after build v{last}"
        self.add(rule.get("level", "error").upper(), file, line, f"{shown}: {when}. {rule['fix']} [{rule['source']}]")

    def since(self, build, shown, file, line):
        """Something the changelogs date to a build."""
        if self.target < build:
            self.add("ERROR", file, line, f"{shown}: first listed in the v{build} changelog, so it is missing on v{self.target}. [CL v{build}]")
        else:
            self.needs.setdefault(build, set()).add(shown)

    def add_not_in_list(self, shown, file, line):
        """Something a function list of an old build does not have."""
        build = self.not_in_list.get(shown)
        if build:
            source = "the game's own files of v111 do not have it, those of v139 do. [GAME]" if build == 111 else f"a function list made inside the game on v{build} does not have it, so it probably came later. [LIST v{build}]"
            self.add("WARNING", file, line, f"{shown}: {source}")

    # -- what the add-on defines itself (never report those names)

    def collect_definitions(self, files):
        for f in files:
            for i in range(len(f.tokens)):
                if not f.is_name(i):
                    continue
                before, after, name = f.text(i - 1), f.text(i + 1), f.text(i)
                if name.startswith(("Wire_", "WireLib")) and after not in ("(", ".", ":", "="):  # if ( Wire_CreateInputs ) then
                    self.asks_for_wiremod = True
                if name.startswith("AccessorFunc") and after == "(":  # makes SetName and GetName
                    args = f.args(i + 1)
                    made = f.string(args[2][0]) if len(args) > 2 else None
                    if made:
                        self.defined_methods |= {f"Set{made}", f"Get{made}"}
                if before == "function" and after == "(":
                    self.defined_globals.add(name)
                elif before in (":", ".") and after == "(" and f.text(i - 3) == "function":
                    self.defined_methods.add(name)
                    self.defined_libraries.add(f.text(i - 2))
                    if f.text(i - 2) == "ENT" and name not in self.old_hooks:
                        self.entity_functions.add(name)
                elif before == "." and after == "=":
                    self.defined_methods.add(name)
                elif before not in (".", ":", "{") and self.is_assigned(f, i):
                    self.defined_globals.add(name)
                    self.defined_libraries.add(name)
                elif before == "local" or (before == "," and after in (",", ")", "in", "=")) or (before == "(" and after in (",", ")")):
                    if self.is_parameter_or_local(f, i):
                        self.defined_globals.add(name)
                        self.defined_libraries.add(name)

    # Both are asked for one name after the other, and a list can have thousands. So they remember the list that they looked at last.

    @staticmethod
    def is_assigned(f, i):
        """True for a and b in 'a = 1' and in 'a, b = 1, 2'."""
        if f.text(i + 1) != ",":
            return f.text(i + 1) == "=" and f.text(i + 2) != "="
        first, end = f.assigned
        if not first < i < end:
            first, end = i, i + 1
            while f.text(end) == ",":
                end += 1
                while f.is_name(end) or f.text(end) == ".":
                    end += 1
            f.assigned = first, end
        return f.text(end) == "=" and f.text(end + 1) != "="

    @staticmethod
    def is_parameter_or_local(f, i):
        """True for names in 'local a, b' and in 'function( a, b )'."""
        (last, answer), j = f.parameter, i - 1
        while j != last and (f.is_name(j) or f.text(j) == ","):
            j -= 1
        if j != last:
            answer = f.text(j) in ("local", "for")
            if f.text(j) == "(":
                j -= 1
                while f.is_name(j) or f.text(j) in (".", ":"):
                    j -= 1
                answer = f.text(j) == "function"
        f.parameter = i, answer
        return answer

    # -- Lua code

    def check_lua(self, f):
        self.add_block_error(f)
        tokens = f.tokens
        for i, tok in enumerate(tokens):
            if tok.kind == "string":
                self.check_string(f, i)
            elif tok.kind == "op" and tok.text in ("|", "&", "<<", ">>"):
                self.since(28, f"operator {tok.text}", f, tok.line)
            elif tok.kind == "name" and tok.text not in KEYWORDS:
                self.check_name(f, i)
        self.check_shapes(f)

    def check_string(self, f, i):
        text, line = f.tokens[i].text, f.tokens[i].line
        for pattern, rule in self.text_rules:
            if pattern.search(text):
                self.judge(rule, f'"{text}"', f, line)
        # hook.Add( "Name", ...  and  vgui.Create( "Name", ...
        if f.text(i - 1) == "(" and f.text(i - 3) == ".":
            call = f.text(i - 4) + "." + f.text(i - 2)
            if call == "hook.Add" and not self.apply_rule("hook", text, f, line, f'hook "{text}"'):
                build = self.names["since"]["methods"].get("GM", {}).get(text)
                if build:
                    self.since(build, f'hook "{text}"', f, line)
            elif call == "vgui.Create":
                self.apply_rule("panel", text, f, line, f'panel "{text}"')

    def check_name(self, f, i):
        name, line = f.text(i), f.tokens[i].line
        before, after = f.text(i - 1), f.text(i + 1)

        if name == "continue" and before not in (".", ":") and after not in ("(", ".", ":", "=", "["):
            self.since(102, "keyword continue", f, line)
            return
        if name == "goto" and f.is_name(i + 1):
            self.add("ERROR", f, line, "goto: not in GMod 10-12. Use a loop or a function. [unverified]")
            return

        if before == ":":  # obj:Name( ... )  or  function X:Name( ... )
            if f.text(i - 3) == "function":
                self.apply_rule("hook", name, f, line, f"{f.text(i - 2)}:{name}")
            elif after == "(" or f.string(i + 1) is not None or after == "{":
                self.check_method(f, i)
            return
        if before == ".":  # library.Name  or  ENT.Name = ...
            owner = f.text(i - 2)
            if owner in ("SWEP", "ENT", "TOOL") and after == "=":
                if name == "AdminOnly" and owner == "ENT":
                    if self.target < 111:
                        self.add("WARNING", f, line, "ENT.AdminOnly: the game's own files know it on v111 and v139, nobody knows since when. For admins only on every build: Spawnable = false and AdminSpawnable = true. [GAME]")
                elif name == "AdminOnly" and f.text(i + 2) == "false":
                    self.add("WARNING", f, line, f"{owner}.AdminOnly = false: old versions do not know this line. Leave it out. [GAME]")
                else:
                    self.apply_rule("field", name, f, line, f"{owner}.{name}")
            return

        # a plain name: a library, or a global
        if after in (".", ":") and f.is_name(i + 2):
            self.check_library(f, i)
        elif name not in self.defined_globals and not (after == "=" and f.text(i + 2) != "="):
            if self.apply_rule("global", name, f, line):
                return
            if after != "(":
                self.check_constant(name, f, line)
                return
            if name in self.gmod9_names:
                self.add_gmod9(name, f, line)
                return
            build = self.names["since"]["functions"].get(name)
            if build:
                self.since(build, name, f, line)
            elif name in self.not_in_list:
                self.add_not_in_list(name, f, line)
            elif name in self.names["seen_in_gmod12"]:
                self.add_seen_only(name, f, line)
            elif name.startswith("Wire_"):
                if not self.asks_for_wiremod:
                    self.add("WARNING", f, line, f"{name}(): belongs to the add-on Wiremod and is nil without it. Ask first: if ( {name} ) then ... end [WIRE]")
            elif name not in self.old_globals:
                self.add("WARNING", f, line, f"{name}(): not in the GMod 10-12 function list and not defined in this add-on. Check the spelling, or that it is not a GMod 13 function. [W]")

    def check_constant(self, name, f, line):
        """ACT_VM_RELOAD and friends. An unknown one is nil, and Lua does not complain about that."""
        seen = self.constants.get(name)
        if seen is None and CONSTANT.fullmatch(name) and name.split("_")[0] in self.constant_prefixes:
            if name not in self.similar:  # looking for one is slow
                self.similar[name] = difflib.get_close_matches(name, self.constants, 1, 0.8) if len(self.similar) < 200 else []
            hint = f" Did you mean {self.similar[name][0]}?" if self.similar[name] else " Look for the right name in tools/data/old_constants.json."
            self.add("WARNING", f, line, f"{name}: this constant is not in the list of GMod 12, so it is most likely nil.{hint} [GAME v139]")
        elif seen and "_" in name and seen.startswith("v"):
            self.since(int(seen[1:]), name, f, line)

    def add_seen_only(self, name, f, line):
        if self.target < 92:  # Toybox came with v92
            self.add("WARNING", f, line, f"{name}: only seen in GMod 12 Toybox scripts. Nobody knows if v{self.target} has it. [TOYBOX]")

    def add_gmod9(self, name, f, line):
        fix = f"In GMod 10-12: {self.gmod9_fixes[name]}" if name in self.gmod9_fixes else "Look for the new way in docs/gmod9.md."
        self.add("ERROR", f, line, f"{name}: this is GMod 9 code. {fix} [G9DOC]")

    def check_library(self, f, i):
        library, name, line = f.text(i), f.text(i + 2), f.tokens[i].line
        full = f"{library}.{name}"
        if full in self.gmod9_names and library not in self.defined_libraries:
            self.add_gmod9(full, f, line)
            return
        if library in self.defined_libraries and library not in self.names["libraries"]:
            return
        if self.apply_rule("library", library, f, line, full) or f.text(i + 1) == ":":
            return
        if name in self.defined_methods and library in self.defined_libraries:
            return
        if self.apply_rule("function", full, f, line):
            return
        build = self.names["since"]["functions"].get(full)
        if build:
            self.since(build, full, f, line)
        elif full in self.not_in_list:
            self.add_not_in_list(full, f, line)
        elif library in self.names["libraries"] and name not in self.names["libraries"][library] and f.text(i + 3) == "(":
            if library not in self.defined_globals:
                self.add("WARNING", f, line, f"{full}: not in the GMod 10-12 list for '{library}'. It may be a GMod 13 function. [W]")

    def check_method(self, f, i):
        name, line = f.text(i), f.tokens[i].line
        if name in self.defined_methods:
            if name in self.entity_functions and f.text(i - 2) != "self":
                if self.target < 15:
                    self.add("ERROR", f, line, f":{name}: before v15 an entity does not have its own script functions. Use ent:GetTable():{name}. [CL v15]")
                else:
                    self.needs.setdefault(15, set()).add(f":{name}")
            return
        if self.apply_rule("method", name, f, line, f":{name}"):
            return
        if name in self.method_since:
            self.since(self.method_since[name], f":{name}", f, line)
        elif f":{name}" in self.not_in_list:
            self.add_not_in_list(f":{name}", f, line)
        elif name in self.names["seen_in_gmod12"]:
            self.add_seen_only(f":{name}", f, line)
        elif name not in self.old_methods and name not in self.old_hooks and name not in self.names["libraries"]["string"]:
            self.add("WARNING", f, line, f":{name}(): not in the GMod 10-12 function list and not defined in this add-on. It may be a GMod 13 function. [W]")

    def check_shapes(self, f):
        """Functions that exist in both worlds but take different arguments."""
        error = lambda i, text: self.add("ERROR", f, f.tokens[i].line, text)
        warn = lambda i, text: self.add("WARNING", f, f.tokens[i].line, text)
        in_entity = f.name.startswith("lua/entities/") or "/entities/entities/" in f.name
        in_weapon = "SWEP" in {token.text for token in f.tokens} and "/gmod_tool/" not in f.name
        phys_vars, effect_vars, material_vars = {"phys", "physobj", "physobject"}, {"effectdata", "edata"}, set()
        panel_vars = {"self", "panel"} if "PANEL" in {token.text for token in f.tokens} else {"panel"}

        for i in range(len(f.tokens)):
            t, before = f.text(i), f.text(i - 1)
            if t == "=" and f.is_name(i - 1):
                j = i + 1
                if f.text(j) == "EffectData":
                    effect_vars.add(f.text(i - 1).lower())
                elif f.text(j) in ("Material", "CreateMaterial"):
                    material_vars.add(f.text(i - 1).lower())
                elif [f.text(j + k) for k in range(3)] == ["vgui", ".", "Create"] or f.text(j) == "Label":
                    panel_vars.add(f.text(i - 1).lower())
                while f.is_name(j) or f.text(j) in (".", ":"):
                    if f.text(j) == "GetPhysicsObject":
                        phys_vars.add(f.text(i - 1).lower())
                    j += 1

            if t == "function":
                self.check_function_header(f, i, error)
                continue
            if t == "in" and f.is_name(i + 1) and f.text(i + 2) == "do":
                warn(i, f"for ... in {f.text(i + 1)} do: this loop over a table worked in GMod 9 only. Write for k, v in pairs( {f.text(i + 1)} ) do. [L51]")
            if f.text(i + 1) != "(" or not f.is_name(i) or f.text(i - 3) == "function" or before == "function":
                continue
            args = f.args(i + 1)
            owner = f.text(i - 2) if before in (".", ":") else ""

            if before == ":":
                receiver = owner.lower()
                if t == "SetColor" and len(args) == 1 and self.target < 139:
                    entity_like = receiver in ("self", "ent", "entity", "prop", "weapon", "owner", "ply", "pl", "player", "vehicle", "ragdoll")
                    message = "SetColor with one colour table: the game's own files know it on v139, nobody knows since when. ent:SetColor( r, g, b, a ) works on every build. [GAME v139]"
                    if receiver not in effect_vars and receiver not in panel_vars:  # menu panels do take a colour table
                        (error if entity_like and self.target < 92 else warn)(i, message)  # some Toybox scripts do it, and Toybox came with v92
                elif t == "GetColor" and not args and owner:
                    if f.text(i + 3) == "." and f.text(i + 4) in ("r", "g", "b", "a"):
                        error(i, "GetColor() returns four numbers, not a table: local r, g, b, a = ent:GetColor(). [L13]")
                    elif f.text(i - 3) == "=" and f.text(i - 5) == "local" and f.text(i + 3) not in ("+", "-", "*", "/"):
                        warn(i, f"GetColor() returns four numbers, so '{f.text(i - 4)}' is only the red part: local r, g, b, a = ent:GetColor(). [L13]")
                elif t == "SetModelScale" and args and (len(args) > 1 or f.tokens[args[0][0]].kind == "number"):
                    error(i, "SetModelScale takes one Vector in GMod 10-12: ent:SetModelScale( Vector( 2, 2, 2 ) ), client only. [W, CL v26]")
                elif t in ("GetAngles", "SetAngles") and receiver in phys_vars:
                    if t == "SetAngles":
                        error(i, "On a physics object the old name is phys:SetAngle( ang ), without the s. [W]")
                elif t in ("GetAngles", "SetAngles") and receiver in effect_vars:
                    error(i, f"On effect data the old name is {t[:-1]}, without the s. [W]")
                elif receiver in material_vars and re.fullmatch(r"[SG]et(Texture|Vector|Float|Int|String|Matrix)", t):
                    error(i, f"On a material the old name is {t[:3]}Material{t[3:]}. [L13, W]")
                elif owner == "self" and in_entity and t in self.names["methods"]["Entity"] and t not in self.defined_methods:
                    if self.target < 15:
                        error(i, f"self:{t}: before v15 'self' is a plain table in entity scripts. Use self.Entity:{t}. [CL v15]")
                    else:
                        self.needs.setdefault(15, set()).add("self:<entity function>")
                elif owner == "self" and in_weapon and self.target < 15 and t not in self.defined_methods and t not in self.weapon_hooks:
                    if t in self.names["methods"]["Entity"] or t in self.names["methods"]["Weapon"] and t != "SetWeaponHoldType":
                        error(i, f"self:{t}: before v15 'self' is a plain table. Use self.Weapon:{t}. [CL v15, EX10]")
                continue

            call = f"{owner}.{t}" if before == "." else t
            if call == "surface.CreateFont" and (len(args) < 6 or f.text(args[1][0]) == "{"):
                error(i, "surface.CreateFont takes separate values in GMod 10-12: CreateFont( \"Arial\", 24, 700, true, false, \"MyFont\" ). [L13, W]")
            elif before == "." and owner == "file":
                self.check_file_call(f, i, args, error)
            elif call == "AddCSLuaFile" and not args:
                error(i, 'AddCSLuaFile() without a name is GMod 13 only. Write AddCSLuaFile( "shared.lua" ). [L13]')
            elif call in ("Material", "surface.GetTextureID") and args and (f.string(args[0][0]) or "").lower().endswith((".png", ".jpg")):
                error(i, "PNG and JPG materials are GMod 13 only. Use a .vmt/.vtf material and leave out the file ending. [W]")
            elif call == "Material" and len(args) > 1:
                error(i, "Material() takes one argument in GMod 10-12. [W]")
            elif call in ("numpad.Activate", "numpad.Deactivate") and len(args) < 3:
                error(i, f"{call} takes the key in a table as third value in GMod 10-12: {call}( ply, nil, {{ key }} ). [GAME v139, WIRE]")
            elif call == "hook.Add" and args and f.string(args[0][0]) == "EntityTakeDamage" and len(args) > 2 and f.text(args[2][0]) == "function":
                self.check_damage_params(f, args[2][0], error)
            elif call in ("timer.Simple", "timer.Create"):
                place = 1 if call == "timer.Simple" else 3
                if len(args) > place and f.text(args[place][-1]) == ")" and f.text(args[place][0]) not in ("function", "("):
                    warn(i, "The function for the timer looks like a call, which runs at once. Pass a function: function() ... end")

    def check_weapon_clips(self, files):
        """CanPrimaryAttack always says no when the clip size is -1. Settings and code can be in two files of one folder."""
        folders = {}
        for f in files.values():
            folders.setdefault(f.name.rpartition("/")[0], []).append(f)
        for group in folders.values():
            for clip in ("Primary", "Secondary"):
                call = f"Can{clip}Attack"
                if call in self.defined_methods:
                    continue
                no_clip = any([f.text(i + k) for k in range(7)] == ["SWEP", ".", clip, ".", "ClipSize", "=", "-"] for f in group for i in range(len(f.tokens)))
                for f in group if no_clip else ():
                    for i in range(len(f.tokens)):
                        if f.text(i) == call and f.text(i - 1) == ":" and f.text(i - 2) == "self":
                            self.add("WARNING", f, f.tokens[i].line, f"self:{call}() always says no when SWEP.{clip}.ClipSize is -1, so nothing happens on a click. Leave the call out. [GAME]")

    def check_function_header(self, f, i, error):
        params = f.params(i)
        name = f.text(i + 3) if f.text(i + 2) == ":" else ""
        target_field = f.text(i - 2) if before_is_assignment(f, i) else ""
        if name == "EntityTakeDamage":
            self.check_damage_params(f, i, error)
        elif name == "SpawnFunction" and len(params) > 2:
            error(i, "SpawnFunction( ply, tr ) has no class name argument in GMod 10-12, so it would be nil. Write the class name in ents.Create. [W]")
        elif name == "Paint" and params:
            error(i, "Paint() gets no size in GMod 10-12. Use self:GetWide() and self:GetTall(). [W]")
        elif target_field == "Paint" and len(params) > 1:
            error(i, "Paint gets only the panel in GMod 10-12. Use panel:GetWide() and panel:GetTall(). [W]")

    @staticmethod
    def check_damage_params(f, i, error):
        if len(f.params(i)) == 2:
            error(i, "EntityTakeDamage gets ( ent, inflictor, attacker, amount, dmginfo ) in GMod 10-12, not ( ent, dmginfo ). [W, CODE12]")

    @staticmethod
    def check_file_call(f, i, args, error):
        for arg in args[1:]:
            if len(arg) == 1 and f.string(arg[0]) in ("DATA", "GAME", "LUA", "MOD", "lsv", "lcl", "THIRDPARTY", "WORKSHOP"):
                error(i, f"file.{f.text(i)} has no search path text in GMod 10-12. Use file.{f.text(i)}( path ) for the data folder, or ( path, true ) for the garrysmod folder. [N13, W]")
                return
        if f.text(i) == "Find" and f.text(i - 3) == "=" and f.is_name(i - 4) and f.text(i - 5) == "," and f.is_name(i - 6):
            error(i, "file.Find returns one table with files and folders together in GMod 10-12, not two. [N13, W]")

    # -- folders

    def check_addon_layout(self, root, files):
        rel = lambda p: p.relative_to(root).as_posix()
        info = root / "info.txt"
        if not info.is_file():
            hint = " (addon.json and addon.txt are GMod 13 files)" if (root / "addon.json").exists() or (root / "addon.txt").exists() else ""
            hint = " (ModInfo.txt is for GMod 9)" if is_mod_folder(root) else hint
            self.add("ERROR", "info.txt", 0, f"Missing{hint}. Without it GMod 10-12 does not load the add-on. [W]")
        else:
            self.check_info(info, "info.txt", "AddonInfo", "W")
        for name, right in {"sounds": "sound", "material": "materials", "model": "models", "map": "maps", "gamemode": "gamemodes"}.items():
            if (root / name).is_dir():
                self.add("ERROR", name + "/", 0, f"Wrong folder name. It must be '{right}'. [W]")
        for wrong in ("weapons", "entities", "effects", "autorun", "stools"):
            if (root / wrong).is_dir():
                self.add("ERROR", wrong + "/", 0, f"Must be inside the lua folder: lua/{wrong}/. [W]")
        if (root / "lua" / "stools").is_dir():
            self.add("ERROR", "lua/stools/", 0, "Tools go in lua/weapons/gmod_tool/stools/. [W]")
        for path in root.rglob("*.lua"):
            name = rel(path)
            if name != name.lower() or " " in name:
                self.add("WARNING", name, 0, "Use small letters and no spaces in Lua file and folder names. Linux servers care about it. [CL v89]")

        lua = root / "lua"
        if lua.is_dir():
            if self.target < 4:
                self.add("ERROR", "lua/", 0, "Add-ons can hold Lua files only from build v4. [CL v4]")
            else:
                self.needs.setdefault(4, set()).add("Lua inside an add-on")
        self.check_script_folders(lua / "weapons", "lua/weapons", files, "SWEP")
        self.check_script_folders(lua / "entities", "lua/entities", files, "ENT")
        self.check_script_folders(lua / "effects", "lua/effects", files, "EFFECT")
        self.check_tools(files)
        self.check_includes(root, files)
        if (root / "gamemodes").is_dir():
            for gamemode in sorted(p for p in (root / "gamemodes").iterdir() if p.is_dir()):
                self.check_gamemode_layout(gamemode, f"gamemodes/{gamemode.name}/", files)

    def check_gamemode_layout(self, root, prefix, files):
        if (root / "info.txt").is_file():
            self.check_info(root / "info.txt", prefix + "info.txt", "Gamemode", "W")
        else:
            self.add("ERROR", prefix + "info.txt", 0, f"Missing. GMod 10-12 gamemodes need info.txt ({root.name}.txt is the GMod 13 name). [W]")
        for name in ("init.lua", "cl_init.lua"):
            if not (root / "gamemode" / name).is_file():
                self.add("ERROR", f"{prefix}gamemode/{name}", 0, "Missing. The game starts the gamemode from this file. [W]")
        for sub, kind in (("weapons", "SWEP"), ("entities", "ENT"), ("effects", "EFFECT")):
            self.check_script_folders(root / "entities" / sub, f"{prefix}entities/{sub}", files, kind)

    def check_script_folders(self, folder, shown, files, kind):
        """Weapon, entity and effect folders."""
        if not folder.is_dir():
            return
        for single in scripts(folder):
            if kind == "SWEP":
                self.add("WARNING", f"{shown}/{single.name}", 0, f"Safer as a folder: {shown}/{single.stem}/shared.lua. Loading single weapon files is not confirmed for GMod 10-12. [unverified]")
            else:
                wanted = "init.lua" if kind == "EFFECT" else "init.lua, cl_init.lua and shared.lua"
                self.add("ERROR", f"{shown}/{single.name}", 0, f"Must be a folder in GMod 10-12: {shown}/{single.stem}/ with {wanted}. [W]")
        for item in sorted(p for p in folder.iterdir() if p.is_dir() and p.name != "gmod_tool"):
            here = f"{shown}/{item.name}"
            has = {p.name for p in scripts(item)}
            if kind == "EFFECT":
                if "init.lua" not in has:
                    self.add("ERROR", f"{here}/init.lua", 0, "Missing. An effect folder needs init.lua. [W]")
                continue
            if not has:
                self.add("WARNING", here + "/", 0, "No Lua files in this folder.")
                continue
            if kind == "SWEP" and has.isdisjoint({"init.lua", "cl_init.lua"}):
                if "shared.lua" not in has:
                    self.add("ERROR", here + "/", 0, "A weapon needs shared.lua, or init.lua and cl_init.lua. [EX10]")
                    continue
            else:
                for name in ("init.lua", "cl_init.lua"):
                    if name not in has:
                        self.add("ERROR", f"{here}/{name}", 0, "Missing. The server loads init.lua and the client loads cl_init.lua. [EX10, W]")
            self.check_script_code(here, has, files, kind)

    def check_script_code(self, here, has, files, kind):
        mine = {name: files[f"{here}/{name}"] for name in has if f"{here}/{name}" in files}
        sent = {s for f in mine.values() for s in calls_with_string(f, "AddCSLuaFile")}
        wanted = {n for n in ("cl_init.lua", "shared.lua") if n in has} if "init.lua" in has or kind == "SWEP" else set()
        for name in sorted(wanted):
            if not any(s.replace("\\", "/").split("/")[-1].lower() == name for s in sent):
                self.add("ERROR", f"{here}/{name}", 0, f'Not sent to players. Add AddCSLuaFile( "{name}" ) on the server side. [EX10]')
        if kind != "ENT":
            return
        fields = {}
        methods = set()
        for f in mine.values():
            for i in range(len(f.tokens)):
                if f.text(i) == "ENT" and f.text(i + 1) == "." and f.text(i + 3) == "=":
                    fields[f.text(i + 2)] = f.string(i + 4) or f.text(i + 4)
                elif f.text(i) == "ENT" and f.text(i - 1) == "function":
                    methods.add(f.text(i + 2))
        if "Type" not in fields:
            self.add("ERROR", here + "/", 0, 'ENT.Type is not set, for example ENT.Type = "anim". [EX10]')
        spawnable = "true" in (fields.get("Spawnable"), fields.get("AdminSpawnable"))
        if spawnable and "SpawnFunction" not in methods and fields.get("Base", "base_gmodentity") in ("base_gmodentity", "base_entity", "base_anim"):
            self.add("ERROR", here + "/", 0, "Spawnable, but there is no ENT:SpawnFunction( ply, tr ), so the spawn menu cannot spawn it. [W]")

    def check_tools(self, files):
        for name, f in files.items():
            if "/weapons/gmod_tool/" not in name:
                continue
            if "/gmod_tool/stools/" not in name:
                level = "ERROR" if name.split("/")[-1] in ("init.lua", "cl_init.lua", "shared.lua") else "WARNING"
                self.add(level, name, 0, "This replaces part of the Tool Gun itself. Your tool belongs in lua/weapons/gmod_tool/stools/<mode>.lua. [EX10]")
                continue
            fields = {f.text(i + 2) for i in range(len(f.tokens)) if f.text(i) == "TOOL" and f.text(i + 1) == "." and f.text(i + 3) == "="}
            for field in ("Category", "Name"):
                if field not in fields:
                    self.add("ERROR", name, 0, f"TOOL.{field} is not set, so the tool gets no proper place in the menu. [EX10]")
            if "BuildCPanel" not in f.source or "ConfigName" in fields:
                continue
            self.add("WARNING", name, 0, 'Set TOOL.ConfigName = "" so that TOOL.BuildCPanel is used. [EX10]')

    def check_includes(self, root, files):
        """include() and AddCSLuaFile() must point to a file next to this one or below lua/."""
        sent = {text.replace("\\", "/").lower().split("/")[-1] for f in files.values() for text in calls_with_string(f, "AddCSLuaFile")}
        for name, f in files.items():
            here = (root / name).parent
            for call in ("include", "AddCSLuaFile"):
                for i, text in calls_with_position(f, call):
                    text = text.replace("\\", "/").lstrip("/")
                    if not any(has_file(base, text) for base in (here, root / "lua", root)):
                        level = "ERROR" if "/" not in text or text.startswith("lua/") else "WARNING"
                        self.add(level, f, f.tokens[i].line, f'{call}( "{text}" ): no such file in this add-on. The path starts at this file\'s folder or at lua/.')
            if name.startswith("lua/autorun/client/") or name.startswith("lua/autorun/cl_"):
                if name.split("/")[-1].lower() not in sent:
                    self.add("WARNING", name, 0, f'Add AddCSLuaFile( "{name[len("lua/"):]}" ) in a server or shared autorun file, so that players on a server get it. [unverified]')


def before_is_assignment(f, i):
    return f.text(i - 1) == "=" and f.is_name(i - 2)


# ---------------------------------------------------------------- choosing what to check

def is_addon(folder):
    return (folder / "info.txt").is_file() or (folder / "lua").is_dir() or (folder / "gamemodes").is_dir() or is_mod_folder(folder)


def is_gamemode(folder):
    return (folder / "gamemode").is_dir()


def find_targets(path):
    """One add-on, one gamemode, one Lua file, or every add-on inside a folder."""
    if path.is_file() or is_gamemode(path) or is_addon(path):
        return [path]
    inside = sorted(p for p in path.iterdir() if p.is_dir() and (is_addon(p) or is_gamemode(p)))
    return inside or [path]


def check(path, target):
    """Check one add-on, gamemode or Lua file. Returns the Checker with its problems."""
    path = Path(path)
    if path.is_file():
        files = {path.name: LuaFile(path, path.name)}
    else:
        files = {p.relative_to(path).as_posix(): LuaFile(p, p.relative_to(path).as_posix()) for p in scripts(path, "**/*.lua")}
    if target == GMOD9:
        checker = Gmod9Checker()
        checker.run(path, files)
        checker.problems.sort(key=lambda p: (p.file, p.line, p.level))
        checker.say_if_full()
        return checker
    checker = Checker(target)
    checker.collect_definitions(files.values())
    for f in files.values():
        checker.check_lua(f)
    checker.check_weapon_clips(files)
    if path.is_dir():
        if is_gamemode(path):
            checker.check_gamemode_layout(path, "", files)
        else:
            checker.check_addon_layout(path, files)
    # "unknown name" adds nothing on a line that already has a clear error
    errors = {(p.file, p.line) for p in checker.problems if p.level == "ERROR"}
    checker.problems = [p for p in checker.problems if not ("not in the GMod 10-12 function list" in p.message and (p.file, p.line) in errors)]
    checker.problems.sort(key=lambda p: (p.file, p.line, p.level))
    checker.say_if_full()
    return checker


def parse_target(text):
    text = text.lower().strip()
    if text in ("9", "9.0.4"):
        return GMOD9
    if text in LAST_BUILD:
        return LAST_BUILD[text]
    m = re.fullmatch(r"v(\d+)", text)
    if m and int(m.group(1)) < FIRST_GMOD13_BUILD:
        return int(m.group(1))
    raise argparse.ArgumentTypeError("use 9, 10, 11, 12 or a build from v0 to v142, for example v32")


def version_name(build):
    if build == GMOD9:
        return "GMod 9.0.4"
    return "GMod 10" if build <= 32 else "GMod 11" if build <= 82 else "GMod 12"


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Check a Garry's Mod add-on against an old version of the game (9, 10, 11 or 12).")
    parser.add_argument("path", type=Path, help="add-on folder, gamemode folder, a folder full of add-ons, or one .lua file")
    parser.add_argument("--target", required=True, type=parse_target, help="9, 10, 11, 12, or an exact build such as v32")
    parser.add_argument("--strict", action="store_true", help="warnings also give exit code 1")
    parser.add_argument("--only-errors", action="store_true", help="do not print warnings")
    options = parser.parse_args(argv)
    if not options.path.exists():
        parser.error(f"not found: {options.path}")

    failed = False
    for path in find_targets(options.path):
        checker = check(path, options.target)
        errors = sum(p.level == "ERROR" for p in checker.problems)
        warnings = len(checker.problems) - errors
        build = "" if options.target == GMOD9 else f", build v{options.target}"
        print(f"{path.name}  (target: {version_name(options.target)}{build})")
        for p in checker.problems:
            if p.level == "ERROR" or not options.only_errors:
                print(f"  {p.level:<7} {p.file}{':' + str(p.line) if p.line else ''}  {p.message}")
        if checker.needs:
            build = max(checker.needs)
            print(f"  Needs build v{build} or later, because of: {', '.join(sorted(checker.needs[build]))}")
        print(f"  {'FAILED' if errors else 'OK'}: {errors} error(s), {warnings} warning(s)\n")
        failed = failed or errors > 0 or (options.strict and warnings > 0)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
