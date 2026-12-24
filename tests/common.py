"""Shared by the tests: every run gets its own empty program folder, so that no real project is ever touched."""

import atexit
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
HOME = Path(tempfile.mkdtemp(prefix="gmod_studio_plus_test_"))
os.environ["GMOD_STUDIO_PLUS_HOME"] = str(HOME)
atexit.register(shutil.rmtree, HOME, ignore_errors=True)

from studio import actions, config, content  # noqa: E402

if config.HOME != HOME:
    raise RuntimeError("the program was loaded before the tests, so they would write into its real folder")

HAS_HL2 = any(s.name == content.HL2 for s in content.games())
HAS_GAMES = HAS_HL2 and any(s.name == content.GMOD13 for s in content.games())
_number = 0


def do(action, /, **arguments):
    return actions.run(action, arguments, "agent")


def problems(result):
    """What a check found, without the missing models and sounds on a computer that does not have the games."""
    return [p for p in result["problems"] if HAS_GAMES or not re.search("not found|No player model found", p["text"])]


def new_project(game="gmod12", kind="weapon", name="Test Thing"):
    """A project with one item. Returns its folder name."""
    global _number
    _number += 1
    project = do("create_project", name=f"Test {_number}", game=game, author="Tester")["project"]
    if kind:
        do("add_item", project=project, kind=kind, name=name)
    return project
