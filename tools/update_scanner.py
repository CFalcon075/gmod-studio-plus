"""Copies the newest rules for warning signs into this program. They come from an antivirus add-on for GMod 9 to 12.

    .venv\\Scripts\\python.exe tools\\update_scanner.py "path to the antivirus"

The antivirus itself is only read. The copy gets the names of this program instead of those of the add-on.
Run the tests afterwards: they notice if the rules changed in a way the program must follow.
"""

import hashlib
import re
import sys
from pathlib import Path

TARGET = Path(__file__).resolve().parent.parent / "studio" / "antivirus"
FROM = """scanner.lua is a copy of the rules for warning signs from an antivirus add-on for GMod 9 to 12. Only the names in it are changed.
The add-on is by the same author as this program and under the same MIT licence, see LICENSE and README.md of the program.
Do not edit the copy; tools/update_scanner.py replaces it.
known.txt has the fingerprints (SHA-256) of the copy and of the antivirus's own scripts. They name the signs that they look for, so they would look bad to themselves.
"""


def renamed(rules, folder, title):
    """The rules with the names of this program. folder and title are the names of the add-on."""
    variable, table = re.search(rb"^local (\w+) = ([A-Z_]+)$", rules, re.M).groups()
    for old, new in ((title, b"GMod Studio Plus"), (table, b"WARNING_SIGNS"), (folder, folder.removeprefix(variable)), (b"this antivirus", b"an antivirus")):
        rules = rules.replace(old, new)
    rules = re.sub(rb"\b%s\b" % variable, b"rules", rules)
    if variable in rules.lower():
        sys.exit("Nothing was copied: the rules still have the name of the add-on in them.")
    return rules


def main(antivirus):
    [folder] = Path(antivirus).glob("*_antivirus")
    scripts = {file: file.read_bytes().replace(b"\r\n", b"\n") for file in sorted(folder.parent.glob(f"{folder.name}*/**/*.lua"))}
    title = re.search(rb'"name"\s+"([^"]+)"', (folder / "info.txt").read_bytes())[1]
    rules = renamed(scripts[folder / "lua" / folder.name / "scanner.lua"], folder.name.encode(), title)
    TARGET.mkdir(exist_ok=True)
    (TARGET / "scanner.lua").write_bytes(rules)
    known = sorted({hashlib.sha256(text).hexdigest() for text in (rules, *scripts.values())})
    (TARGET / "known.txt").write_text("\n".join(known) + "\n", encoding="ascii", newline="\n")
    (TARGET / "FROM.txt").write_text(FROM, encoding="utf-8", newline="\n")
    print(f"Copied the rules, {len(rules)} bytes, and noted {len(scripts)} scripts of the antivirus")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
