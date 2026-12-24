"""Copies the newest committed state of the "old GMod kit" (reference pages, templates, checker) into this program.

    .venv\\Scripts\\python.exe tools\\update_kit.py "path to the kit"

The kit itself is only read. Run the tests afterwards: they notice if a template changed in a way the program must follow.
"""

import io
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

TARGET = Path(__file__).resolve().parent.parent / "studio" / "kit"
WANTED = ["docs", "tools", "examples", "templates/gmod9_template", "templates/gmod10_template", "templates/gmod12_template",
          ":(exclude)tools/build_skill.py"]  # that one makes copies of the kit itself
FROM = """A copy of the old GMod kit: help pages, templates and a checker for GMod 9 to 12.
The kit is by the same author as this program and under the same MIT licence, see LICENSE and README.md of the program.
Do not edit anything here; tools/update_kit.py replaces the whole folder.
"""


def main(kit):
    git = ["git", "-C", kit]
    data = subprocess.run([*git, "archive", "--format=tar", "HEAD", *WANTED], check=True, capture_output=True).stdout
    if TARGET.exists():
        shutil.rmtree(TARGET)
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        tar.extractall(TARGET, filter="data")
    (TARGET / "FROM.txt").write_text(FROM, encoding="utf-8", newline="\n")
    print("Copied the kit as it is in its newest commit")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
