"""Reads Lua files for the checkers: splits them into words and finds calls, arguments and strings."""

import re
from collections import namedtuple

Token = namedtuple("Token", "kind text line")  # kind: name, number, string, op
Problem = namedtuple("Problem", "level file line message")

TOKEN_RE = re.compile(
    r"""(?P<comment>--\[(?P<eq1>=*)\[.*?\](?P=eq1)\]|/\*.*?\*/|--[^\n]*|//[^\n]*)
      |(?P<longstr>\[(?P<eq2>=*)\[.*?\](?P=eq2)\])
      |(?P<string>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')
      |(?P<number>0[xX][0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)
      |(?P<name>[A-Za-z_]\w*)
      |(?P<op>\.\.\.|\.\.|::|==|~=|!=|<=|>=|&&|\|\||<<|>>|[^\s\w])
      |(?P<space>\s+)""",
    re.S | re.X,
)

KEYWORDS = set("and break do else elseif end false for function if in local nil not or repeat return then true until while".split())


def tokenize(source):
    """Return (tokens, silenced line numbers, marks). Marks are (line, text) of comments and strings that plain Lua 5.0 does not know."""
    tokens, silenced, marks, line, pos = [], set(), [], 1, 0
    while pos < len(source):
        m = TOKEN_RE.match(source, pos)
        if not m:  # a stray character that no rule covers
            pos += 1
            continue
        kind, text = m.lastgroup, m.group()
        if kind in ("eq1", "eq2"):
            kind = "comment" if m.group("comment") else "longstr"
        if kind in ("comment", "longstr") and (text[0] == "/" or m.group("eq1") or m.group("eq2")):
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
        pos = m.end()
    return tokens, silenced, marks


class LuaFile:
    """One Lua file as a list of tokens, with a few helpers for looking around in it."""

    def __init__(self, path, name):
        self.path, self.name = path, name
        self.source = path.read_text(encoding="utf-8-sig", errors="replace")
        self.tokens, self.silenced, self.marks = tokenize(self.source)

    def text(self, i):
        """Token text at i; '' outside the file. Strings give '' so that their content never looks like code."""
        if 0 <= i < len(self.tokens) and self.tokens[i].kind != "string":
            return self.tokens[i].text
        return ""

    def is_name(self, i):
        return 0 <= i < len(self.tokens) and self.tokens[i].kind == "name" and self.tokens[i].text not in KEYWORDS

    def string(self, i):
        return self.tokens[i].text if 0 <= i < len(self.tokens) and self.tokens[i].kind == "string" else None

    def args(self, i):
        """Arguments of the call or function whose '(' is at i, as lists of token indexes."""
        if self.text(i) != "(":
            return []
        parts, depth = [[]], 0
        for j in range(i, len(self.tokens)):
            t = self.text(j)
            if t in ("(", "[", "{") or t == "function":
                depth += 1
                if j == i:
                    continue
            elif t in (")", "]", "}"):
                depth -= 1
                if depth == 0:
                    break
            elif t == "end":
                depth -= 1
            elif t in ("if", "do", "repeat"):
                depth += 1
            elif t == "until":
                depth -= 1
            elif t == "," and depth == 1:
                parts.append([])
                continue
            parts[-1].append(j)
        return [] if parts == [[]] else parts

    def params(self, i):
        """Parameter names when token i is the word 'function'."""
        while i < len(self.tokens) and self.text(i) != "(":
            i += 1
        return [self.text(p[0]) for p in self.args(i) if p]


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


class Report:
    """The list of problems, shared by the checkers."""

    def __init__(self):
        self.problems = []
        self.needs = {}  # build -> names that need at least this build

    def add(self, level, file, line, message):
        if isinstance(file, LuaFile):
            if line in file.silenced:
                return
            file = file.name
        problem = Problem(level, file, line, message)
        if problem not in self.problems:
            self.problems.append(problem)

    def check_info(self, path, shown, root_key, source):
        """info.txt or ModInfo.txt. Returns the names of its keys, or None if the file is not valid."""
        text = re.sub(r"(?m)^\s*//.*$", "", path.read_text(encoding="utf-8-sig", errors="replace"))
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
