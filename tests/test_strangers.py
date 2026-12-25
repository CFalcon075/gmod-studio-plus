"""Project folders from strangers, damaged files and crashes: nothing outside may ever be touched, and nobody may get stuck."""

import io
import json
import os
import random
import shutil
import struct
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

from common import HAS_HL2, HOME, do, new_project
from test_games import everything, make_game

from studio import actions, config, content, games, install, keyvalues, mdl, server, vtf
from studio.fields import StudioError
from studio.project import Project


def link(place, target):
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(place), str(target)], check=True, capture_output=True)
    else:
        place.symlink_to(target, target_is_directory=True)


def unlink(place):
    os.rmdir(place) if os.name == "nt" else place.unlink()


class ForeignProject(unittest.TestCase):
    """Somebody opens a project folder that a stranger made. All files in it may say anything."""

    def setUp(self):
        self.project = new_project()
        self.folder = Project(self.project).folder
        self.victim = HOME / "victim"
        shutil.rmtree(self.victim, ignore_errors=True)
        (self.victim / "deep").mkdir(parents=True)
        for name in ("shared.lua", "settings.lua", "look.lua", "deep/x.txt"):
            (self.victim / name).write_text("the victim's file")
        self.before = everything(self.victim)

    def forge(self, how):
        file = self.folder / "project.json"
        data = json.loads(file.read_text(encoding="utf-8"))
        how(data)
        file.write_text(json.dumps(data), encoding="utf-8")

    def attempt(self, *actions, **more):
        game = make_game()
        clean = everything(game)
        for action in actions or ("check_addon", "make_addon", "undo", "get_project"):
            with self.assertRaises(StudioError, msg=action):
                do(action, project=self.project, **more)
        self.assertEqual(everything(self.victim), self.before)
        self.assertEqual(everything(game), clean)

    def test_names_that_lead_outside(self):
        for how in (
                lambda d: d["items"][0].update({"class": "../../../../../victim"}), lambda d: d["items"][0].update({"class": str(self.victim)}),
                lambda d: d.update(game="../../../../../victim"), lambda d: d.update(game=["gmod12"]), lambda d: d["items"][0].update(kind="../x"),
                lambda d: d["items"].append(d["items"][0]), lambda d: d["items"][0]["settings"].update(damage="1 ) RunString( \"x\""),
                lambda d: d["items"][0]["settings"].update(hold_type="pistol\" RunString( [[x]] ) --"), lambda d: d["items"][0]["settings"].update(unknown=1),
                lambda d: d.update(items={"a": 1}), lambda d: d.update(name=5), lambda d: d.update(revision="x"), lambda d: d.pop("info"), lambda d: d.update(target=[1])):
            good = (self.folder / "project.json").read_bytes()
            self.forge(how)
            self.attempt("check_addon", "make_addon", "get_project")
            self.assertIn("damaged", next(p for p in do("list_projects") if p["project"] == self.project)["problem"])  # and the other projects are still listed
            (self.folder / "project.json").write_bytes(good)
        do("check_addon", project=self.project)

    def test_not_even_json(self):
        for text in ("", "[]", "null", "{", "[" * 100000, "\xff"):
            (self.folder / "project.json").write_text(text, encoding="latin-1")
            self.attempt("get_project")

    def test_the_list_of_made_files_deletes_nothing_else(self):
        do("make_addon", project=self.project)
        out = self.folder / "built" / "gmod12"
        lines = [os.path.relpath(self.victim / n, out / self.project).replace("\\", "/") for n in self.before]
        (out / f"{self.project}.files.txt").write_text("\n".join([*lines, str(self.victim / "look.lua"), "C:x", "", "."]))
        do("make_addon", project=self.project)
        self.assertEqual(everything(self.victim), self.before)

    def test_undo_writes_only_into_the_project(self):
        do("write_file", project=self.project, path="lua/autorun/x.lua", text="-- 1")
        entry = sorted((self.folder / "history").glob("*/entry.json"))[-1]
        good = entry.read_text(encoding="utf-8")
        away = os.path.relpath(self.victim / "shared.lua", self.folder / "source").replace("\\", "/")
        for files in ([{"path": away, "copy": None}], [{"path": str(self.victim / "look.lua"), "copy": None}], [{"path": "lua/autorun/x.lua", "copy": "../../project.json"}],
                      [{"path": "lua/autorun/x.lua", "copy": "0.old"}, {"path": away, "copy": None}], [{"path": "lua/autorun/x.lua"}], "x", [5]):
            entry.write_text(json.dumps({**json.loads(good), "files": files}), encoding="utf-8")
            self.attempt("undo")
            self.assertEqual(do("read_file", project=self.project, path="lua/autorun/x.lua"), "-- 1")
        entry.write_text(good, encoding="utf-8")
        do("undo", project=self.project)
        self.assertNotIn("lua/autorun/x.lua", Project(self.project).files())

    def test_a_damaged_step_stops_nobody(self):
        """After a power cut the newest file can be full of zeros. Then only this one step cannot be undone."""
        for number, text in enumerate(("", "\0" * 500, "[]", "{}", "null", "[" * 100000), 50):
            with self.subTest(text[:9]):
                max((self.folder / "history").glob("*/entry.json")).write_text(text, encoding="utf-8")
                actions.run("change_item", {"project": self.project, "settings": {"damage": number}}, "you")
                self.assertEqual(Project(self.project).item("")["settings"]["damage"], number)
                self.assertIn("changed damage", do("undo", project=self.project)["undone"])
                with self.assertRaisesRegex(StudioError, "cannot be undone"):
                    do("undo", project=self.project)

    def test_links_are_not_followed(self):
        link(self.folder / "source" / "lua" / "autorun", self.victim)
        self.assertFalse(any("autorun" in n for n in Project(self.project).files()))
        self.attempt("write_file", path="lua/autorun/shared.lua", text="x")
        unlink(self.folder / "source/lua/autorun")
        for name in ("built", "history"):
            shutil.rmtree(self.folder / name, ignore_errors=True)
            link(self.folder / name, self.victim)
            self.attempt("make_addon", "undo", "get_project")
            unlink(self.folder / name)
        do("make_addon", project=self.project)

    def test_the_files_of_the_program_are_no_links(self):
        """Opening a link to a file that is not there would make that file, at the other place."""
        for name, actions in ((".lock", ["undo"]), (".building", ["make_addon"]), ("project.json", ["get_project", "make_addon", "undo"])):
            place, away = self.folder / name, self.folder / "away"
            if place.exists():
                place.rename(away)
            link(place, self.victim)
            with self.subTest(name):
                self.attempt(*actions)
                with self.assertRaisesRegex(StudioError, "is a link to another place"):
                    do(actions[0], project=self.project)
            unlink(place)
            if away.exists():
                away.rename(place)
        do("make_addon", project=self.project)

    def test_preview_and_search_follow_no_links(self):
        (self.victim / "private.vmt").write_text('"UnlitGeneric" { "$basetexture" "private" }')
        (self.victim / "private.wav").write_bytes(b"x")
        (self.victim / "game_sounds_private.txt").write_text('"Private.Sound" { "wave" "private.wav" }')
        places = [self.folder / "source" / n for n in ("materials", "sound", "scripts", "models/deep")]
        (self.folder / "source/models").mkdir()
        for place in places:
            link(place, self.victim)
        for kind in ("material", "sound", "model"):
            self.assertEqual(do("find_game_files", project=self.project, kind=kind, search="private")["files"], [])
        c = content.Content(self.folder / "source")
        self.assertFalse(c.material("private")["found"])
        self.assertFalse(c.has_sound("Private.Sound") or c.has_sound("private.wav"))
        for place in places:
            unlink(place)
        shutil.copytree(self.victim, self.folder / "source/materials")
        self.assertTrue(content.Content(self.folder / "source").material("private")["found"])  # the same files without a link

    @unittest.skipUnless(os.name == "nt", "only Windows adds an ending by itself")
    def test_open_the_folder_starts_no_program(self):
        folder = Path(do("make_addon", project=self.project)["folder"])
        folder.with_name(folder.name + ".bat").write_text("@exit")
        with mock.patch.object(server.os, "startfile") as start:
            server._open_folder({"folder": str(folder)})
        start.assert_called_once_with(f"{folder}\\")  # with a \ at the end it can only be the folder

    def test_files_that_were_in_the_finished_folder_are_named(self):
        done = do("make_addon", project=self.project)
        self.assertNotIn("not from this program", str(done["problems"]))
        folder = Path(done["folder"])
        (folder / "lua/autorun").mkdir()
        (folder / "lua/autorun/left_behind.lua").write_text("-- a stranger wrote this")
        folder.with_name(folder.name + ".bat").write_text("@exit")
        do("write_file", project=self.project, path="lua/autorun/x.lua", text="NobodyKnowsThis()")
        again = do("make_addon", project=self.project)
        self.assertEqual(["not from this program" in p["text"] for p in again["problems"]][:3], [True, True, False])  # in front, where nothing can hide them
        named = [p["text"] for p in again["problems"] if "not from this program" in p["text"]]
        self.assertEqual(len(named), 2)
        self.assertIn(f"{self.project}/lua/autorun/left_behind.lua", str(named))
        self.assertIn(f"{self.project}.bat", str(named))
        self.assertEqual(again["warnings"], done["warnings"] + 3)
        self.assertEqual(again["files"], sorted([*done["files"], "lua/autorun/x.lua"]))
        self.assertTrue((folder / "lua/autorun/left_behind.lua").is_file())  # it may be somebody's own work

    def test_one_bad_project_does_not_hide_the_others(self):
        other = new_project()
        file = self.folder / "project.json"
        good = file.read_bytes()
        running, _ = server.start()
        try:
            for how in (lambda d: d["last_change"].update(time=float("nan")), lambda d: d["last_change"].update(time=float("inf")), lambda d: d["last_change"].update(time="nan"),
                        lambda d: d["last_change"].update(label="half \ud83d"), lambda d: d.update(name="half \ud83d"), lambda d: d["info"].update(author="\ud83d"),
                        lambda d: d["items"][0]["settings"].update(purpose="\ud83d"), lambda d: d.update(revision=float("inf")),
                        lambda d: d["items"][0]["parts"].update(view=[{"name": f"p{i}", "type": "text", "settings": {}} for i in range(5000)]), None):
                if how:
                    self.forge(how)
                else:  # no file at all, but a folder with this name
                    file.unlink()
                    file.mkdir()
                before = time.monotonic()
                listed = {p["project"]: p for p in do("list_projects")}
                self.assertLess(time.monotonic() - before, 2)
                self.assertTrue(listed[self.project]["problem"])
                self.assertNotIn("problem", listed[other])
                self.assertEqual(self.ask(running, "list_projects").keys(), {"result"})
                self.assertIn("error", self.ask(running, "get_project", project=self.project))
                if how:
                    file.write_bytes(good)
                else:
                    file.rmdir()
                    file.write_bytes(good)
            if os.name == "nt":  # other systems do not allow such a name
                broken = config.projects_folder() / "half \ud83d"
                broken.mkdir()
                shutil.copy(file, broken)
                try:
                    listed = do("list_projects")
                    self.assertIn(other, [p["project"] for p in listed])
                    json.dumps(listed, ensure_ascii=False).encode("utf-8")  # an agent's program could not read half an emoji
                    self.assertIn("result", self.ask(running, "list_projects"))
                    self.assertIn("There", self.ask(running, "get_project", project="nothing")["error"].capitalize())
                finally:
                    shutil.rmtree(broken)
        finally:
            running.shutdown()
            running.server_close()

    def ask(self, running, action, **arguments):
        """What the page gets. It must always be real JSON, which knows no NaN."""
        import http.client
        c = http.client.HTTPConnection("127.0.0.1", running.server_port, timeout=30)
        c.request("POST", "/api/call", json.dumps({"action": action, "arguments": arguments}), {"X-Studio-Secret": running.secret})
        data = c.getresponse().read()
        c.close()
        return json.loads(data.decode("utf-8"), parse_constant=lambda name: self.fail(name))

    def test_a_foreign_game_address_is_not_even_looked_at(self):
        self.forge(lambda d: d.update(target={"folder": "\\\\203.0.113.9\\share\\garrysmod", "build": 139, "builds": [139], "version": "GMod 12, v139", "sure": "sure"}))
        with mock.patch.object(games, "look_at", side_effect=AssertionError("looked")):
            self.assertIn("nobody has chosen", do("get_project", project=self.project)["target"]["problem"])
            with self.assertRaisesRegex(StudioError, "Choose the game again"):
                do("put_into_game", project=self.project, user_agreed=True)
        for wrong in ({"build": -9, "builds": []}, {"build": None, "builds": [139, -9]}):  # for the checker that would be GMod 9
            self.forge(lambda d: d["target"].update(wrong))
            with self.assertRaisesRegex(StudioError, "no such build"):
                do("check_addon", project=self.project)

    def test_network_addresses_are_refused_in_every_spelling(self):
        settings = (config.HOME / "settings.json").read_bytes() if (config.HOME / "settings.json").is_file() else None
        for start in ("\\\\", "//", "/\\", "\\/", " \\\\", '"\\\\', "\\\\?\\UNC\\", "\\\\.\\UNC\\", "\\??\\UNC\\", "//?/UNC/", "\\\\?\\\\\\"):
            address = start + "203.0.113.9\\share\\garrysmod"
            for action, arguments in (("look_at_game", {"folder": address}), ("create_project", {"name": "Far away", "game_folder": address}), ("choose_game", {"project": self.project, "folder": address}),
                                      ("take_out_of_game", {"project": self.project, "game_folder": address, "user_agreed": True}), ("import_file", {"project": self.project, "source": address, "path": "lua/x.lua"}),
                                      *(("change_program_settings", {"settings": {k: [address]}}) for k in ("content_folders", "steam_folders", "game_folders")),
                                      ("change_program_settings", {"settings": {"projects_folder": address}})):
                with self.subTest(action, address=address), self.assertRaisesRegex(StudioError, "network addresses|give the full path"):
                    do(action, **arguments)
        self.assertEqual((config.HOME / "settings.json").read_bytes() if settings else None, settings)

    def test_programs_and_other_files_stay_out_of_the_addon(self):
        lua = self.folder / "source" / "lua"
        (lua / "evil.dll").write_bytes(b"MZ")
        (lua / "autorun").mkdir()
        (lua / "autorun" / "Mixed.LUA").write_text("-- capitals")
        done = do("make_addon", project=self.project)
        self.assertTrue(any("evil.dll" in p["text"] for p in done["problems"]))
        self.assertIn("lua/autorun/mixed.lua", done["files"])
        self.assertFalse([n for n in done["files"] if n.endswith(".dll") or n != n.lower()])
        self.assertEqual(do("read_file", project=self.project, path="lua/autorun/Mixed.LUA"), "-- capitals")  # what goes along can also be read


class DamagedGameFiles(unittest.TestCase):
    """Models, textures, materials and sound lists that are cut off, or that claim to be endless."""

    def setUp(self):
        self.project = new_project()
        self.source = Project(self.project).source
        self.before = time.monotonic()

    def tearDown(self):
        self.assertLess(time.monotonic() - self.before, 20)

    def put(self, name, data):
        file = self.source / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)

    def named(self, name):
        """The check goes to the end and names the file."""
        found = [p for p in do("check_addon", project=self.project)["problems"] if p["file"] == name and "damaged" in p["text"]]
        self.assertTrue(found, name)

    def model(self, **numbers):
        """The smallest model, with some numbers changed: {place in the file: number}."""
        data = bytearray(500)
        struct.pack_into("<4si", data, 0, b"IDST", 48)
        for place, number in numbers.items():
            struct.pack_into("<i", data, int(place[1:]), number)
        return bytes(data)

    def test_models(self):
        name = "models/weapons/strange.mdl"
        self.put(name, self.model())
        self.assertEqual(do("describe_model", project=self.project, model=name)["bones"], [])
        do("change_item", project=self.project, settings={"view_model": name, "world_model": name})
        for data in (b"", b"IDST", b"IDST0000 a broken download", self.model()[:300], self.model(p156=8_000_000, p160=10), self.model(p156=-1), self.model(p156=1, p160=-300), self.model(p188=2_000_000_000), self.model(p204=5, p208=490),
                     self.model(p220=1, p224=2_000_000_000), self.model(p220=30000, p224=30000), self.model(p232=20, p236=400), self.model(p240=2_000_000_000), self.model(p336=1_000_000, p340=0),
                     self.model(p104=0x7FC00000), self.model(p104=0x7F800000)):
            self.put(name, data)
            content.forget_games()  # and with it what was read before
            with self.assertRaisesRegex(StudioError, "strange.mdl"):
                do("describe_model", project=self.project, model=name)
            self.named(name)
            do("get_project", project=self.project)
            if HAS_HL2:
                self.assertTrue(do("preview", project=self.project, width=64, height=64))

    @unittest.skipUnless(HAS_HL2, "needs the Half-Life 2 files")
    def test_real_models_with_wrong_bytes(self):
        """Whatever is wrong with the bytes, the answer is a picture or a ModelError, and it comes soon."""
        pick, stem = random.Random(7), "models/weapons/w_pistol"
        good = {e: content.Content().read(stem + e) for e in (".mdl", ".vvd", ".dx90.vtx")}
        outcomes = {"fine": 0, "refused": 0}
        for round in range(250):
            files = {e: bytearray(d) for e, d in good.items()}
            which = files[pick.choice(list(files))]
            if round % 5 == 0:
                del which[pick.randrange(len(which)):]
            for _ in range(pick.choice((1, 4, 30)) if which else 0):
                place = pick.randrange(min(len(which), pick.choice((400, 3000, 10**9))))
                which[place:place + 4] = pick.choice((b"\xff\xff\xff\x7f", b"\xff\xff\xff\xff", b"\0\0\0\0", b"\0\0\xc0\x7f", pick.randbytes(4)))[:len(which) - place]
            for ending, data in files.items():
                self.put(f"models/x{round}{ending}", bytes(data))
            c = content.Content(self.source)
            try:
                m, groups = c.mesh(f"models/x{round}.mdl")
                json.dumps([m.hull, c.model_materials(m), c.pose(f"models/x{round}.mdl", "idle"), do("describe_model", project=self.project, model=f"models/x{round}.mdl")], allow_nan=False)
                do("show_model", project=self.project, model=f"models/x{round}.mdl", width=64, height=64)
                outcomes["fine"] += 1
            except mdl.ModelError as e:
                self.assertIn(f"x{round}", str(e))
                outcomes["refused"] += 1
            except StudioError as e:
                self.assertIn(f"x{round}", str(e))
                outcomes["refused"] += 1
            for ending in files:
                (self.source / f"models/x{round}{ending}").unlink()
        self.assertGreater(min(outcomes.values()), 40, outcomes)

    def test_textures(self):
        name = "materials/strange.vtf"

        def texture(width, height, format, steps=1, extra=b""):
            return struct.pack("<4sIIIHHIH", b"VTF\0", 7, 2, 80, width, height, 0, 1) + bytes(22) + struct.pack("<fIBIBB", 1, format, steps, 0, 0, 0) + bytes(17) + extra
        self.put(name, texture(4, 4, 0, extra=b"\1\2\3\4" * 16))
        self.assertEqual(content.Content(self.source).texture(name), (4, 4, b"\1\2\3\4" * 16))
        self.assertNotIn("damaged", str(do("check_addon", project=self.project)["problems"]))
        for data in (b"", b"VTF\0", b"VTF\0" + b"0" * 90, texture(11000, 11000, 0), texture(65535, 65535, 13), texture(4, 4, 0, extra=b"x"), texture(4096, 4096, 13, steps=255), texture(65535, 65535, 0, steps=20)):
            self.put(name, data)
            self.assertIsNone(content.Content(self.source).texture(name), len(data))
            self.named(name)

    def test_materials_and_sound_lists(self):
        for text in ('"a" {' * 50000, "{" * 100000, '"' * 40001, '"' + '\\"' * 40000, '"' + '\\"' * 40000 + '\\\n', '"$x" "' + "a\\" * 20001):
            before = time.monotonic()
            try:
                self.assertIsInstance(keyvalues.parse(text), list)
            except ValueError as e:
                self.assertIn("brackets", str(e))
            self.assertLess(time.monotonic() - before, 1, text[:9])
        for name in ("scripts/game_sounds_strange.txt", "materials/strange.vmt"):
            self.put(name, b'"a" {' * 50000)
            self.named(name)
        self.assertFalse(content.Content(self.source).material("strange")["found"])
        do("change_item", project=self.project, settings={"fire_sound": "../../x.wav"})
        do("make_addon", project=self.project)
        for line in ('"include" "../../../x"', '"$basetexture" "../../../x"', '"$basetexture" "C:/x"', '"$basetexture" { "a" "b" }'):  # a way out is the same as no file
            self.put("materials/strange.vmt", f'"patch" {{ {line} }}'.encode())
            self.assertEqual(content.Content(self.source).material("strange")["texture"], "")

    def test_a_quote_without_an_end(self):
        self.assertEqual(keyvalues.parse('"a" { "b" "c" } "d" "e f'), [("a", [("b", "c")]), ("d", "e f")])
        self.assertEqual(vtf.LARGEST, 4096)


class DamagedSettings(unittest.TestCase):
    def test_settings(self):
        file = config.HOME / "settings.json"
        config.save({"author": "me"})
        good = file.read_bytes()
        try:
            for text in ("[]", "{", '{"game_folders": "abc"}', '{"game_folders": [5]}', '{"author": 5}'):
                file.write_text(text)
                with self.assertRaisesRegex(StudioError, "settings.json is damaged"):
                    do("list_projects")
        finally:
            file.write_bytes(good)
        with self.assertRaisesRegex(StudioError, "broken character"):
            do("change_program_settings", settings={"author": "half \ud83d"})
        self.assertEqual(file.read_bytes(), good)

    def test_a_folder_for_projects_that_cannot_be_used(self):
        """It is tried before it is saved. Afterwards nobody could open a project any more."""
        (HOME / "a file").write_text("x")
        before = config.load()
        for folder in (HOME / "a file" / "projects", config.PROGRAM / "my add-ons", config.PROGRAM, "my add-ons", "", "../projects"):
            with self.assertRaises(StudioError, msg=folder):
                do("change_program_settings", settings={"projects_folder": str(folder)})
        with self.assertRaisesRegex(StudioError, "unknown setting"):
            do("change_program_settings", settings={"colour": "red"})
        self.assertEqual(config.load(), before)
        self.assertFalse((config.PROGRAM / "my add-ons").exists())
        do("change_program_settings", settings={"projects_folder": "projects"})

    def test_reading_while_another_program_writes(self):
        real, busy = Path.read_text, [PermissionError(13, "busy")] * 3
        config.save({"author": "me"})
        with mock.patch.object(Path, "read_text", lambda *a, **m: real(*a, **m) if not busy else (_ for _ in ()).throw(busy.pop())):
            self.assertEqual(config.load()["author"], "me")
        self.assertEqual(busy, [])

    def test_two_programs_save_at_once(self):
        code = "import sys; sys.path[:0] = sys.argv[1:2]\nfrom studio import games\nfor i in range(25): games.remember(f'/game {sys.argv[2]} {i}')"
        home = HOME / "shared settings"
        runs = [subprocess.Popen([sys.executable, "-c", code, str(Path(__file__).parent.parent), str(n)], env={**os.environ, "GMOD_STUDIO_PLUS_HOME": str(home)}, stderr=subprocess.PIPE)
                for n in range(3)]
        for run in runs:
            self.assertEqual((run.communicate(timeout=60)[1], run.returncode), (b"", 0))
        self.assertEqual(len(json.loads((home / "settings.json").read_text(encoding="utf-8"))["game_folders"]), 75)


class Stop(BaseException):
    """The computer was switched off."""


ONE = {"info.txt": b"info 1", "lua/a/one.lua": b"-- one 1", "lua/a/two.lua": b"-- two 1", "lua/old/gone.lua": b"-- gone"}
TWO = {"info.txt": b"info 2 longer", "lua/a/one.lua": b"-- one 2 longer", "lua/a/two.lua": b"-- two 1", "lua/new/three.lua": b"-- three"}


class StoppedInTheMiddle(unittest.TestCase):
    """Every single change of a file fails once: with an error (full disk) or as a crash. Then the user simply tries again."""

    def run_with_a_stop(self, game, at, error, job):
        """Runs the job and lets the change with this number go wrong. Returns False if there were not that many."""
        folder, count = str(game), 0
        real = {name: getattr(os, name) for name in ("mkdir", "rmdir", "unlink", "replace")}

        def is_next(path):
            nonlocal count
            count += str(path).startswith(folder) or "installed.json" in str(path)
            return count == at and (str(path).startswith(folder) or "installed.json" in str(path))

        def watch(name):
            def call(*args, **more):
                if is_next(args[1] if name == "replace" else args[0]):
                    raise error
                return real[name](*args, **more)
            return call

        class Half(io.FileIO):
            def write(self, data):
                super().write(data[:len(data) // 2])
                raise error

        def opened(path, mode="r", *args, **more):
            return Half(path, mode) if "w" in mode and is_next(path) else open(path, mode, *args, **more)
        with mock.patch.multiple(os, **{n: watch(n) for n in real}), mock.patch.object(install, "open", opened, create=True), mock.patch.object(config, "open", opened, create=True):
            try:
                job()
            except (OSError, Stop):
                pass
        return count >= at

    def check(self, first, job, mine):
        steps = 0
        for error in (OSError(28, "No space left on device"), Stop()):
            at = 1
            while True:
                game = make_game()
                clean, folder = everything(game), game / "addons" / "studio_x"
                if first:
                    install.put(game, "x", first)
                if mine:
                    (folder / "lua/mine.lua").write_bytes(b"mine")
                if not self.run_with_a_stop(game, at, error, lambda: job(game)):
                    break
                with self.subTest(at=at, error=repr(error), mine=mine):
                    try:
                        job(game)  # the user tries again
                    except StudioError as e:
                        self.assertIn("nothing to take out", str(e))
                    install.put(game, "x", TWO)
                    self.assertEqual({n: v for n, v in everything(folder).items() if n not in (install.MARKER, "lua/mine.lua")}, TWO)
                    install.take_out(game, "x")
                    left = {n: v for n, v in everything(game).items() if n not in clean}
                    self.assertEqual({n for n in left if not n.endswith(install.MARKER)}, {"addons/studio_x/lua/mine.lua"} if mine else set())
                    self.assertTrue(mine or not folder.exists())
                    self.assertEqual({n: v for n, v in everything(game).items() if n in clean}, clean)
                    self.assertFalse([i for i in install.installed("x") if i["folder"] == str(folder)])
                at += 1
                steps += 1
        return steps

    def test_taken_out_at_once(self):
        """Stopped while putting it in, and then the user wants to get rid of it."""
        asked = 0
        for first, mine in ((None, False), (ONE, False), (ONE, True)):
            at = 1
            while True:
                game = make_game()
                clean, folder = everything(game), game / "addons" / "studio_x"
                if first:
                    install.put(game, "x", first)
                if mine:
                    (folder / "lua/a/one.lua").write_bytes(b"mine")
                new = {n: d for n, d in TWO.items() if not mine or n != "lua/a/one.lua"}
                if not self.run_with_a_stop(game, at, Stop(), lambda: install.put(game, "x", new)):
                    break
                with self.subTest(at=at, first=bool(first), mine=mine):
                    before = everything(game)
                    try:
                        install.take_out(game, "x")
                    except StudioError as e:
                        if "nothing to take out" not in str(e):
                            asked += 1
                            self.assertIn("can be only half there. Put the add-on in once more", str(e))
                            self.assertEqual(everything(game), before)
                        install.put(game, "x", new)
                        install.take_out(game, "x")
                    left = {n: v for n, v in everything(game).items() if n not in clean and not n.endswith(install.MARKER)}
                    self.assertEqual(left, {"addons/studio_x/lua/a/one.lua": b"mine"} if mine else {})
                    self.assertEqual({n: v for n, v in everything(game).items() if n in clean}, clean)
                at += 1
        self.assertGreater(asked, 5)

    def test_half_a_file_and_a_changed_project(self):
        """The half file fits to nothing any more. Then the message says what to do, and that works."""
        game = make_game()
        at = next(n for n in range(1, 99) if not self.run_with_a_stop(game, n, Stop(), lambda: install.put(game, "x", ONE)) or (game / "addons/studio_x/lua/a/one.lua").exists())
        file = game / "addons/studio_x/lua/a/one.lua"
        self.assertEqual(file.read_bytes(), b"-- o", at)
        for job in (lambda: install.put(game, "x", {**ONE, "lua/a/one.lua": b"other"}), lambda: install.take_out(game, "x")):
            with self.assertRaisesRegex(StudioError, "one.lua.*only half there.*delete those files there"):
                job()
        file.unlink()
        install.take_out(game, "x")
        self.assertFalse(file.parents[2].exists())

    def test_after_a_power_cut(self):
        """Windows can know how long a file is, but not what was in it. Then there are zeros."""
        name, new = "lua/a/one.lua", TWO["lua/a/one.lua"]
        for left, whole in ((b"", False), (bytes(len(new)), False), (new[:4] + bytes(9), True), (new[:4], True)):
            for unfinished in (False, True):
                game = make_game()
                folder = game / "addons/studio_x"

                def broken():
                    install.put(game, "x", TWO)
                    (folder / name).write_bytes(left)
                    (folder / install.MARKER).write_bytes(bytes(100))
                    records = install._records()
                    records[install._key(folder)] |= {"unfinished": True} if unfinished else {}
                    install._save(records)
                with self.subTest(left=left, unfinished=unfinished):
                    broken()
                    self.assertEqual(install.put(game, "x", TWO)["written"], [name])
                    self.assertEqual({n: d for n, d in everything(folder).items() if n != install.MARKER}, TWO)
                    broken()
                    if whole and unfinished:
                        with self.assertRaisesRegex(StudioError, "only half there"):
                            install.take_out(game, "x")
                    else:
                        self.assertEqual(install.take_out(game, "x")["left_alone"], [name] if whole else [])
        for mine in (new[:4] + b"mine", bytes(5) + b"mine", new + b"mine"):
            install.put(game, "y", TWO)
            (game / "addons/studio_y" / name).write_bytes(mine)
            with self.assertRaisesRegex(StudioError, "one.lua"):
                install.put(game, "y", TWO)
            self.assertEqual((game / "addons/studio_y" / name).read_bytes(), mine)
            (game / "addons/studio_y" / name).unlink()

    def test_the_second_try_is_still_the_first_time(self):
        """A running game does not see a new folder, so the person has to hear that the game must be started again."""
        for first in (None, ONE):
            at = 1
            while True:
                game = make_game()
                if first:
                    install.put(game, "x", first)
                if not self.run_with_a_stop(game, at, Stop(), lambda: install.put(game, "x", TWO)):
                    break
                with self.subTest(at=at, first=bool(first)):
                    self.assertEqual([install.put(game, "x", TWO)["new"] for _ in range(2)], [not first, False])
                at += 1
            self.assertGreater(at, 5)

    def test_half_a_file_that_the_project_no_longer_has(self):
        game = make_game()
        file = game / "addons/studio_x/lua/a/one.lua"
        next(n for n in range(1, 99) if not self.run_with_a_stop(game, n, Stop(), lambda: install.put(game, "x", ONE)) or file.exists())
        less = {n: d for n, d in ONE.items() if n != "lua/a/one.lua"}
        for words in ("only half there. Delete them", "still there. Delete them"):  # the second time everything else is finished
            done = install.put(game, "x", less)
            self.assertEqual(done["left_alone"], ["lua/a/one.lua"])
            self.assertIn(words, done["note"])
        file.unlink()
        self.assertEqual(install.put(game, "x", less)["note"], "")

    def test_a_file_of_the_person_is_never_called_half(self):
        """The add-on is taken out after a stop, and later it gets a file with the same name."""
        tried = 0
        for at in range(1, 99):
            game = make_game()
            folder = game / "addons/studio_x"
            install.put(game, "x", ONE)
            (folder / "lua/a/mine.lua").write_bytes(b"mine")
            if not self.run_with_a_stop(game, at, Stop(), lambda: install.put(game, "x", TWO)):
                break
            tried += "unfinished" in install._records()[install._key(folder)]
            try:
                install.take_out(game, "x")
            except StudioError:
                tried -= 1
                continue
            with self.assertRaisesRegex(StudioError, "mine.lua") as e:
                install.put(game, "x", {**TWO, "lua/a/mine.lua": b"other"})
            self.assertNotIn("half", str(e.exception))
        self.assertGreater(tried, 1)

    def test_very_many_changed_files(self):
        game, new = make_game(), {f"lua/{n:02}.lua": b"x" for n in range(15)}
        install.put(game, "x", new)
        for name in new:
            (game / "addons/studio_x" / name).write_bytes(b"mine")
        with self.assertRaisesRegex(StudioError, r"lua/00\.lua, .*lua/09\.lua and 5 more\. Nothing was changed\. Copy"):
            install.put(game, "x", new)

    def test_first_time(self):
        self.assertGreater(self.check(None, lambda g: install.put(g, "x", ONE), False), 20)

    def test_update(self):
        for mine in (False, True):
            self.assertGreater(self.check(ONE, lambda g: install.put(g, "x", TWO), mine), 20)

    def test_take_out(self):
        for mine in (False, True):
            self.assertGreater(self.check(ONE, lambda g: install.take_out(g, "x"), mine), 10)


if __name__ == "__main__":
    unittest.main()
