"""The built-in reference: pages, function lists for each game version, and the add-on checker.
What is about GMod 9 to 12 comes from studio/kit, what is about GMod 13 from studio/gmod13 and check13.py."""

import difflib
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

from . import check13
from .fields import GAMES, StudioError

HERE = Path(__file__).resolve().parent
KIT = HERE / "kit"
sys.path.insert(0, str(KIT / "tools"))
import check_addon  # noqa: E402  (the kit's checker, used as it is)

OLD = ("gmod10", "gmod12")
LAST_BUILD = {"gmod10": 32, "gmod12": 142}
FIRST_BUILD = {"gmod10": 4, "gmod12": 83}
FIRST_BUILD_WITH_LOOKS = {"gmod10": 28, "gmod12": 83}
# file, title, versions it is about, one line for the list
PAGES = [
    ("gmod13", "Writing for GMod 13", ("gmod13",), "What is different from the old games, in short"),
    ("common-calls", "The most used calls", OLD, "The calls that weapons and entities need most, explained"),
    ("weapons-entities-tools", "Weapons, entities and tools", OLD, "How SWEPs, SENTs and tools are built"),
    ("recipes", "Recipes", OLD, "Ready code for menus, sounds, lights and saving"),
    ("networking", "Sending data", OLD, "How server and players talk to each other"),
    ("effects-gamemodes-menus", "Effects, gamemodes, menus", OLD, "Effects, game modes, menus and fonts"),
    ("addon-layout", "Add-on folder", OLD, "Folders, info.txt, and who gets which file"),
    ("versions", "Versions and builds", OLD, "Which build brought which function"),
    ("changes-12-to-13", "GMod 12 and GMod 13 compared", (*OLD, "gmod13"), "GMod 13 and the old way side by side"),
    ("sources", "Sources", ("gmod10", "gmod12", "gmod9"), "Where the facts come from"),
    ("gmod9", "GMod 9 (only to read)", ("gmod9",), "This program does not make GMod 9 add-ons yet"),
    ("gmod9-functions", "GMod 9 functions (only to read)", ("gmod9",), "List of the GMod 9 functions"),
]


CONSTANT = "A name in capitals is a constant. This list knows only functions, so it cannot say whether this constant exists."


@lru_cache(maxsize=1)
def _names():
    return json.loads((KIT / "tools" / "data" / "old_api_names.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _rules():
    return json.loads((KIT / "tools" / "data" / "api_rules.json").read_text(encoding="utf-8"))["rules"]


def _page_file(page):
    own = HERE / "gmod13" / f"{page}.md"
    return own if own.is_file() else KIT / "docs" / f"{page}.md"


def pages(game="", build=None):
    """build: the exact build of the game the add-on is for, if it is known."""
    out = [{"page": f, "title": t, "about": a, "games": list(g)} for f, t, g, a in PAGES if not game or game in g]
    if build is not None and game in OLD:
        return [*out, {"page": f"functions-v{build}", "title": f"All functions of {GAMES[game]} v{build}", "about": "Every known name that this exact build has", "games": [game]}]
    for g, title in GAMES.items():
        if game in ("", g):
            out.append({"page": f"functions-{g}", "title": f"All functions of {title}", "about": "Every known name, with the build that brought it", "games": [g]})
    return out


def read(page):
    if page in {p[0] for p in PAGES}:
        return _page_file(page).read_text(encoding="utf-8")
    if page == "functions-gmod13":
        return _function_page_13()
    if page.startswith("functions-") and page[10:] in GAMES:
        return _function_page(page[10:])
    exact = re.fullmatch(r"functions-v(\d{1,3})", page)
    if exact and int(exact[1]) <= LAST_BUILD["gmod12"]:
        return _function_page("gmod12" if int(exact[1]) > LAST_BUILD["gmod10"] else "gmod10", int(exact[1]))
    raise StudioError(f"there is no page {page!r}. Pages: {', '.join(p['page'] for p in pages())}")


@lru_cache(maxsize=1)
def functions():
    """[(kind, owner, name, first build or None, last build or None)]"""
    n = _names()
    since, removed = n["since"], n["removed"]
    out = [("function", "", f, since["functions"].get(f)) for f in n["globals"]]
    out += [("function", lib, f, since["functions"].get(f"{lib}.{f}")) for lib, names in n["libraries"].items() for f in names]
    out += [("method", cls, f, since["methods"].get(cls, {}).get(f)) for cls, names in n["methods"].items() for f in names]
    out += [("hook", table, f, since["methods"].get(table, {}).get(f)) for table, names in n["hooks"].items() for f in names]
    out += [("panel", "vgui", f, None) for f in n["panels"]]
    return [(k, o, f, s, removed[_shown(k, o, f)] - 1 if _shown(k, o, f) in removed else None) for k, o, f, s in out]


def _shown(kind, owner, name):
    if kind == "function":
        return f"{owner}.{name}" if owner else name
    return name if kind == "panel" else f"{owner}:{name}"


def _function_page(game, build=None):
    """All functions of a version, or of one exact build of it."""
    first_build, last = (FIRST_BUILD[game], LAST_BUILD[game]) if build is None else (build, build)
    titles = {"function": "Functions", "method": "Methods of things (thing:Name)", "hook": "Functions the game calls (hooks)", "panel": "Menu panels"}
    lines = [f"# All functions of {GAMES[game]}" if build is None else f"# All functions of build v{build}", "",
             (f"Builds v{0 if game == 'gmod10' else 83} to v{last}. A build in brackets, such as (v28), is the one whose changelog first names it. " if build is None else
              f"Names that came later than v{build} or were gone by then are left out. ") +
             "For many names it is not known which build brought them. They were documented for GMod 10 to 12, so in an early build a few may be missing.", ""]
    kind_now = owner_now = None
    row = []
    for kind, owner, name, first, until in functions():
        if (first or 0) > last or (until is not None and until < first_build):
            continue
        if (kind, owner) != (kind_now, owner_now):
            if row:
                lines += [", ".join(row), ""]
                row = []
            if kind != kind_now:
                lines += [f"## {titles[kind]}", ""]
            lines += [f"### {owner or 'Global'}", ""]
            kind_now, owner_now = kind, owner
        row.append(f"`{name}`" + (f" (v{first})" if first and first > first_build else "") + (f" (until v{until})" if until is not None and until < last else ""))
    return "\n".join([*lines, ", ".join(row), ""])


def functions_13():
    """[(kind, owner, name)] of GMod 13."""
    n = check13.names()
    return ([("function", "", f) for f in n["globals"]] + [("function", lib, f) for lib, names in n["libraries"].items() for f in names]
            + [("method", cls, f) for cls, names in n["methods"].items() for f in names] + [("hook", table, f) for table, names in n["hooks"].items() for f in names]
            + [("panel", "vgui", f) for f in n["panels"]])


def _function_page_13():
    titles = {"function": "Functions", "method": "Methods of things (thing:Name)", "hook": "Functions the game calls (hooks)", "panel": "Menu panels"}
    lines, last = ["# All functions of GMod 13", "", check13.names()["about"] + " What a function does stands on wiki.facepunch.com/gmod.", ""], None
    groups = {}
    for kind, owner, name in functions_13():
        groups.setdefault((kind, owner), []).append(f"`{name}`")
    for (kind, owner), names in groups.items():
        if kind != last:
            lines += [f"## {titles[kind]}", ""]
            last = kind
        lines += [f"### {owner or 'Global'}", "", ", ".join(names), ""]
    return "\n".join(lines)


def _lookup_13(name, wanted, short):
    found = [f for f in functions_13() if f[2].lower() == short.lower() and ("." not in wanted or _shown(*f).replace(":", ".").lower() == wanted.lower())]
    if not found and "." in wanted and wanted.split(".")[0] not in {*check13.names()["libraries"], *check13.GONE_LIBRARIES}:
        found = [f for f in functions_13() if f[2].lower() == short.lower() and f[0] != "function"]
    entries = []
    for kind, owner, f in found:
        address = _shown(kind, owner, f) if owner else f"Global.{f}"
        entries.append({"name": _shown(kind, owner, f), "kind": kind, "exists": True,
                        "about": "in GMod 13" + ("" if owner == "(game files)" else f", see https://wiki.facepunch.com/gmod/{f if kind == 'panel' else address}")})
    advice = []
    library = wanted.split(".")[0]
    for old, new in ((wanted, check13.GONE.get(wanted)), (short, check13.GONE_METHODS.get(short)), (short, check13.GONE_PANELS.get(short)),
                     (library, check13.GONE_LIBRARIES.get(library))):
        if new and not found:
            advice.append(f"{old} is gone in GMod 13. Use {new}.")
    if not found and re.fullmatch(r"[A-Z][A-Z0-9]*(_[A-Z0-9]+)+", short):
        advice.append(CONSTANT)
    close = [] if found else difflib.get_close_matches(short, {f[2] for f in functions_13()}, 6, 0.7)
    return {"found": entries, "advice": advice, "similar_names": close, "in_pages": search(short, "gmod13", 6)}


def lookup(name, game, build=None):
    """Everything known about one function name, for one game version or for one exact build of it."""
    if game not in GAMES:
        raise StudioError(f"game must be one of: {', '.join(GAMES)}")
    wanted = name.strip().rstrip("()").replace(":", ".")
    short = wanted.split(".")[-1]
    if game == "gmod13":
        return _lookup_13(name, wanted, short)
    found = [f for f in functions() if f[2].lower() == short.lower() and ("." not in wanted or _shown(*f[:3]).replace(":", ".").lower() == wanted.lower())]
    if not found and "." in wanted and not any(r["kind"] == "library" and wanted.split(".")[0] in r["names"] for r in _rules()):
        found = [f for f in functions() if f[2].lower() == short.lower() and f[0] != "function"]  # ent:SetPos and self:SetPos name a variable, not a class
    earliest, last = (FIRST_BUILD[game], LAST_BUILD[game]) if build is None else (build, build)
    here = GAMES[game] if build is None else f"{GAMES[game]} v{build}"
    entries = []
    for kind, owner, f, first, until in found:
        exists = (first or 0) <= last and (until is None or until >= earliest)
        text = f"in {here}" if exists else f"NOT in {here}"
        text += f", first named in build v{first}" if first else ", first build unknown"
        text += f", removed after build v{until}" if until is not None else ""
        entries.append({"name": _shown(kind, owner, f), "kind": kind, "exists": exists, "about": text})
    advice = [f"{', '.join(r['names'][:3])}: {r['fix']}" for r in _rules() if r["kind"] != "text" and (wanted in r["names"] or short in r["names"]
              or (r["kind"] == "library" and wanted.split(".")[0] in r["names"]))]
    if not found and re.fullmatch(r"[A-Z][A-Z0-9]*(_[A-Z0-9]+)+", short):
        advice.append(CONSTANT)
    close = [] if found else difflib.get_close_matches(short, {f[2] for f in functions()}, 6, 0.7)
    return {"found": entries, "advice": advice, "similar_names": close, "in_pages": search(short, game, 6)}


def search(words, game="", limit=20):
    """Lines of the pages and the template code that contain all words."""
    wanted, out = words.lower().split(), []
    if not wanted:
        return out
    texts = [(p[0], _page_file(p[0])) for p in PAGES if not game or game in p[2]]
    folders = {g: KIT / "templates" / f"{g}_template" for g in OLD} | {"gmod13": HERE / "templates" / "gmod13"}
    texts += [(f"template {g}/{p.relative_to(folder).as_posix()}", p) for g, folder in folders.items() if game in ("", g) for p in sorted(folder.rglob("*.lua"))]
    for page, path in texts:
        heading = ""
        for line in path.read_text(encoding="utf-8").splitlines():
            if re.match(r"#+ ", line):
                heading = line.lstrip("# ")
            if all(w in line.lower() for w in wanted):
                out.append({"page": page, "heading": heading, "line": line.strip()[:300]})
                if len(out) >= limit:
                    return out
    return out


def check(folder, game, uses_looks, build=None):
    """Run the checker for one exact build, or for the oldest and the newest build of the game. Returns (problems, text about the builds)."""
    if game == "gmod13":
        problems = [{"level": p.level.lower(), "file": p.file, "line": p.line, "text": p.message, "builds": "all"} for p in check13.check(folder).problems]
        return sorted(problems, key=lambda p: (p["level"] != "error", p["file"], p["line"] or 0)), "GMod 13 as it is today"
    first, last = ((FIRST_BUILD_WITH_LOOKS if uses_looks else FIRST_BUILD)[game], LAST_BUILD[game]) if build is None else (build, build)
    problems, seen = [], {}
    for build in dict.fromkeys((first, last)):
        for p in check_addon.check(folder, build).problems:
            key = (p.level, p.file, p.line, re.sub(r" on v\d+", "", p.message))
            if key in seen:
                seen[key]["builds"] = "all"
            else:
                seen[key] = {"level": p.level.lower(), "file": p.file, "line": p.line, "text": p.message, "builds": f"v{build}" if first != last else "all"}
                problems.append(seen[key])
    problems.sort(key=lambda p: (p["level"] != "error", p["file"], p["line"] or 0))
    return problems, f"{GAMES[game]}, builds v{first} to v{last}" if first != last else f"{GAMES[game]}, exactly build v{first}"
