"""Reads Lua files for the checkers: splits them into words and finds calls, arguments and strings."""

import os
import re
from collections import namedtuple

Token = namedtuple("Token", "kind text line")  # kind: name, number, string, op
Problem = namedtuple("Problem", "level file line message")
MOST_PROBLEMS = 10_000  # errors, and as many warnings

LONG_RE = re.compile(r"(?:--)?\[(=*)\[|/\*")  # the start of a comment or text that can have many lines
UNCLOSED_RE = {sign: re.compile(rf"{sign}(?:\\.|[^{sign}\\\n])*", re.S) for sign in "\"'"}
TOKEN_RE = re.compile(
    r"""(?P<comment>--[^\n]*|//[^\n]*)
      |(?P<string>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')
      |(?P<number>0[xX][0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)
      |(?P<name>[A-Za-z_]\w*)
      |(?P<op>\.\.\.|\.\.|::|==|~=|!=|<=|>=|&&|\|\||<<|>>|[^\s\w])
      |(?P<space>\s+)""",
    re.S | re.X,
)

KEYWORDS = set("and break do else elseif end false for function if in local nil not or repeat return then true until while".split())
OPENS, CLOSES = {"(", "[", "{", "function", "if", "do", "repeat"}, {")", "]", "}", "end", "until"}


def tokenize(source):
    """Return (tokens, silenced line numbers, marks). Marks are (line, text) of comments and strings that plain Lua 5.0 does not know.
    What is never closed is searched only once. A file full of [[ would take hours otherwise, and there are people who make such files."""
    tokens, silenced, marks, line, pos = [], set(), [], 1, 0
    missing, broken = set(), {'"': 0, "'": 0}  # ends that do not come any more, and up to where no text with these quotes ends
    while pos < len(source):
        sign, kind, text = source[pos], "", ""
        start = LONG_RE.match(source, pos) if sign in "-[/" else None
        if start:
            closing = "*/" if sign == "/" else f"]{start[1]}]"
            end = -1 if closing in missing else source.find(closing, start.end())
            if end < 0:
                missing.add(closing)
            else:
                kind, text = "longstr" if sign == "[" else "comment", source[pos:end + len(closing)]
                if start[1] != "":
                    marks.append((line, text))
        elif pos < broken.get(sign, 0):
            kind, text = "op", sign
        if not kind:
            m = TOKEN_RE.match(source, pos)
            if not m:  # a stray character that no rule covers
                pos += 1
                continue
            kind, text = m.lastgroup, m.group()
            if text in broken:
                broken[text] = UNCLOSED_RE[text].match(source, pos).end()
            elif kind == "comment" and sign == "/":
                marks.append((line, text))
        if kind == "comment":
            if re.search(r"check:\s*ok", text):
                silenced.add(line)
        elif kind == "string":
            tokens.append(Token("string", text[1:-1], line))
        elif kind == "longstr":
            body = text[text.index("[", 1) + 1:]
            tokens.append(Token("string", body[: body.rindex("]", 0, -1)], line))
        elif kind != "space":
            tokens.append(Token(kind, text, line))
        line += text.count("\n")
        pos += len(text)
    return tokens, silenced, marks


class LuaFile:
    """One Lua file as a list of tokens, with a few helpers for looking around in it."""

    def __init__(self, path, name):
        self.path, self.name = path, name
        self.source = path.read_text(encoding="utf-8-sig", errors="replace")
        self.tokens, self.silenced, self.marks = tokenize(self.source)
        self.brackets = None  # for args
        self.assigned, self.parameter = (0, 0), (-1, False)  # for is_assigned and is_parameter_or_local in check_addon.py

    def text(self, i):
        """Token text at i; '' outside the file. Strings give '' so that their content never looks like code."""
        if 0 <= i < len(self.tokens) and self.tokens[i].kind != "string":
            return self.tokens[i].text
        return ""

    def is_name(self, i):
        return 0 <= i < len(self.tokens) and self.tokens[i].kind == "name" and self.tokens[i].text not in KEYWORDS

    def string(self, i):
        return self.tokens[i].text if 0 <= i < len(self.tokens) and self.tokens[i].kind == "string" else None

    def find_brackets(self):
        """{index of a "(": [that index, those of its own commas, that of its end]}"""
        found, still_open = {}, []
        for i in range(len(self.tokens)):
            t = self.text(i)
            if t in OPENS:
                still_open.append([i])
            elif t == "," and still_open:
                still_open[-1].append(i)
            elif t in CLOSES and still_open:
                places = still_open.pop()
                if self.text(places[0]) == "(":
                    found[places[0]] = [*places, i]
        found.update({places[0]: [*places, len(self.tokens)] for places in still_open})
        return found

    def args(self, i):
        """Arguments of the call or function whose '(' is at i, as ranges of token indexes."""
        if self.brackets is None:  # looked for only once, because calls stand inside of calls
            self.brackets = self.find_brackets()
        places = self.brackets[i] if self.text(i) == "(" else []
        return [range(start + 1, end) for start, end in zip(places, places[1:]) if start + 1 < end]

    def params(self, i):
        """Parameter names when token i is the word 'function'."""
        i += 1
        while self.is_name(i) or self.text(i) in (".", ":"):
            i += 1
        return [self.text(p[0]) for p in self.args(i)]


def has_file(folder, path):
    """Is this file in the add-on? A script says the path, so it can be anything. Without its first slashes, because //name/x would ask the computer
    with that name. And not Path.is_file(), which stops with an error for some paths up to Python 3.13, for example for very long ones."""
    return os.path.isfile(folder / path.replace("\\", "/").lstrip("/"))


def scripts(folder, pattern="*.lua"):
    """The Lua files in a folder. A folder can have such a name too."""
    return sorted(p for p in folder.glob(pattern) if p.is_file())


def calls_with_position(f, function):
    """(token index, text) for every function( "text" ) call."""
    found = []
    for i in range(len(f.tokens)):
        if f.text(i) == function and f.text(i - 1) not in (".", ":", "function"):
            j = i + 2 if f.text(i + 1) == "(" else i + 1
            if f.string(j) is not None and f.text(j + 1) != "..":
                found.append((i, f.string(j)))
    return found


def calls_with_string(f, function):
    return {text for _, text in calls_with_position(f, function)}


def shorten(text, most=2000):
    """Somebody can give a thing a name with a million letters."""
    return text if len(text) <= most else f"{text[:most // 2]} ... {text[-most // 2:]}"


class Report:
    """The list of problems, shared by the checkers."""

    def __init__(self):
        self.problems = []
        self.known = {"ERROR": set(), "WARNING": set()}
        self.full = False
        self.needs = {}  # build -> names that need at least this build

    def add(self, level, file, line, message):
        if isinstance(file, LuaFile):
            if line in file.silenced:
                return
            file = file.name
        problem, known = Problem(level, file, line, shorten(message)), self.known[level]
        if problem in known:
            return
        self.full = self.full or len(known) >= MOST_PROBLEMS
        if len(known) < MOST_PROBLEMS:
            known.add(problem)
            self.problems.append(problem)

    def say_if_full(self):
        if self.full:
            self.problems.append(Problem("WARNING", "", 0, f"There are more than {MOST_PROBLEMS} errors or warnings. The rest is not in this list."))

    def check_info(self, path, shown, root_key, source):
        """info.txt or ModInfo.txt. Returns the names of its keys, or None if the file is not valid."""
        text = re.sub(r"(?m)^[ \t]*//.*$", "", path.read_text(encoding="utf-8-sig", errors="replace"))
        keys = re.findall(r'"([^"\n]*)"[ \t]+"([^"\n]*)"', text)
        if not re.match(r'\s*"?' + root_key + r'"?\s*\{.*\}\s*$', text, re.S | re.I) or text.count('"') % 2 or text.count("{") != text.count("}"):
            self.add("ERROR", shown, 0, f'Not valid. It must look like: "{root_key}" {{ "name" "My name" ... }} [{source}]')
            return None
        if not any(k.lower() == "name" and v.strip() for k, v in keys):
            self.add("ERROR", shown, 0, f'The "name" line is missing or empty. [{source}]')
        return [k for k, _ in keys]

    def add_block_error(self, f):
        """Find a missing 'end' or bracket. This is not a full Lua parser."""
        stack = []
        pairs = {")": "(", "]": "[", "}": "{"}
        for i, tok in enumerate(f.tokens):
            t = f.text(i)
            if t in ("(", "[", "{", "function", "if", "do", "repeat"):
                stack.append((t, tok.line))
            elif t in pairs or t in ("end", "until"):
                wanted = (pairs[t],) if t in pairs else ("function", "if", "do") if t == "end" else ("repeat",)
                if not stack or stack[-1][0] not in wanted:
                    opened = f" ('{stack[-1][0]}' from line {stack[-1][1]} is still open)" if stack else ""
                    self.add("ERROR", f, tok.line, f"Syntax: '{t}' does not match anything{opened}.")
                    return
                stack.pop()
        if stack:
            self.add("ERROR", f, stack[-1][1], f"Syntax: '{stack[-1][0]}' on this line is never closed.")
