"""Reads Valve's text format, used by material files (.vmt) and by Steam's list of game folders."""

import re

# A " that is never closed goes on to the end of the file. Without that, a file with many of them would take minutes.
TOKEN = re.compile(r'//[^\n]*|"((?:\\[\s\S]|[^"\\])*)(?:"|\\?\Z)|([{}])|([^\s{}"]+)')
LARGEST, DEEPEST = 5_000_000, 50  # letters in a file and brackets inside each other


def parse(text, small=True):
    """Return a list of (key, value); a value is a string or another such list. Keys are made lower case, unless small is False.
    Raises ValueError if this cannot be a normal file."""
    if len(text) > LARGEST:
        raise ValueError("this text file is far too large")
    tokens = []
    for m in TOKEN.finditer(text):
        if m.group(0).startswith("//"):
            continue
        if m.group(2):
            tokens.append((m.group(2), True))
        else:
            tokens.append((m.group(1) if m.group(1) is not None else m.group(3), False))

    def block(i, depth=0):
        if depth > DEEPEST:
            raise ValueError("too many brackets inside each other")
        items = []
        while i < len(tokens):
            text, is_brace = tokens[i]
            if is_brace:
                if text == "}":
                    return items, i + 1
                i += 1  # a "{" without a name
                continue
            if i + 1 < len(tokens) and tokens[i + 1] == ("{", True):
                inner, i = block(i + 2, depth + 1)
                items.append((text.lower() if small else text, inner))
            elif i + 1 < len(tokens) and not tokens[i + 1][1]:
                items.append((text.lower() if small else text, tokens[i + 1][0]))
                i += 2
            else:
                i += 1
        return items, i

    return block(0)[0]
