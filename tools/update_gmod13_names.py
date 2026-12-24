"""Renews studio/gmod13/names.json: the names of all functions, hooks and panels of today's Garry's Mod.

    .venv\\Scripts\\python.exe tools\\update_gmod13_names.py pagelist.json "C:\\...\\GarrysMod\\garrysmod"

pagelist.json is https://wiki.facepunch.com/gmod/~pagelist?format=json (about 0.4 MB), saved by hand. Only the page names are used.
The second value is the installed game. Functions that its own Lua files define and the wiki does not name are added.
"""

import json
import re
import sys
from datetime import date
from pathlib import Path

TARGET = Path(__file__).resolve().parent.parent / "studio" / "gmod13" / "names.json"
HOOKS = {"GM", "SANDBOX", "WEAPON", "ENTITY", "PANEL", "TOOL", "EFFECT", "PLAYER", "NEXTBOT", "Schedule", "Task"}


def main(pages, game):
    globals_, libraries, methods, hooks, panels = set(), {}, {}, {}, set()
    for address in (re.sub(r"\(.*\)$", "", p["address"]) for p in json.loads(Path(pages).read_text(encoding="utf-8"))):  # Global.error(lowercase)
        if m := re.fullmatch(r"(\w+):(\w+)", address):
            (hooks if m[1] in HOOKS else methods).setdefault(m[1], set()).add(m[2])
        elif m := re.fullmatch(r"([\w.]+)\.(\w+)", address):
            if m[1] == "Global":
                globals_.add(m[2])
            elif m[1][0].islower():
                libraries.setdefault(m[1], set()).add(m[2])
        elif re.fullmatch(r"D[A-Z]\w+|[A-Z][A-Za-z]+", address):
            panels.add(address)
    game = Path(game)
    for file in [*(game / "lua" / "includes").rglob("*.lua"), *(game / "lua" / "derma").rglob("*.lua"), *(game / "gamemodes" / "base").rglob("*.lua"), *(game / "gamemodes" / "sandbox").rglob("*.lua")]:
        text = file.read_text(encoding="utf-8", errors="replace")
        module = re.search(r'^module\(\s*"([\w.]+)"', text, re.M)
        for m in re.finditer(r"^function\s+([\w.]+)([.:])(\w+)\s*\(|^function\s+(\w+)\s*\(", text, re.M):
            if m[4]:
                (libraries.setdefault(module[1], set()) if module else globals_).add(m[4])
            elif m[2] == "." and m[1] in libraries:
                libraries[m[1]].add(m[3])
            elif m[2] == ":" and m[1] in ("meta", "ENT", "SWEP", "TOOL", "PANEL", "ToolObj"):
                kind = {"meta": "Entity", "ENT": "ENTITY", "SWEP": "WEAPON", "TOOL": "TOOL", "ToolObj": "TOOL", "PANEL": "PANEL"}[m[1]]
                known = set().union(*methods.values(), *hooks.values())
                if m[3] not in known:
                    (methods if kind == "Entity" else hooks).setdefault("(game files)", set()).add(m[3])
        for owner, name in re.findall(r"^(\w+)\.(\w+)\s*=\s*\1\.\w+\s*$", text, re.M):  # a second name: math.Max = math.max
            if owner in libraries:
                libraries[owner].add(name)
            elif owner == "meta":
                methods.setdefault("(game files)", set()).add(name)
    for file in (game / "lua" / "vgui").glob("*.lua"):
        panels |= set(re.findall(r'(?:derma\.DefineControl|vgui\.Register)\(\s*"(\w+)"', file.read_text(encoding="utf-8", errors="replace")))
    tidy = lambda d: {k: sorted(v) for k, v in sorted(d.items())}
    version = re.search(r"PatchVersion=(\S+)", (game / "steam.inf").read_text())[1]
    TARGET.write_text(json.dumps({
        "about": f"Names of GMod 13 functions, from the page names of wiki.facepunch.com/gmod ({date.today()}) and the Lua files of version {version}. Made by tools/update_gmod13_names.py.",
        "globals": sorted(globals_), "libraries": tidy(libraries), "methods": tidy(methods), "hooks": tidy(hooks), "panels": sorted(panels)}, indent=0) + "\n", encoding="utf-8", newline="\n")
    print({"globals": len(globals_), "libraries": len(libraries), "library functions": sum(map(len, libraries.values())), "methods": sum(map(len, methods.values())),
           "hooks": sum(map(len, hooks.values())), "panels": len(panels)})


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
