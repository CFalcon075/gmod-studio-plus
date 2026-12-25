"""Finding games, recognising their exact build, and putting add-ons into a game. Everything happens in made-up game folders."""

import calendar
import io
import json
import os
import struct
import subprocess
import sys
import time
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from common import HOME, do, new_project, problems

from studio import actions, config, games, install
from studio.fields import StudioError

number = 0


def program_file(day):
    """The smallest file with the header of a Windows program that was built on this day."""
    stamp = calendar.timegm(date.fromisoformat(day).timetuple()) + 40000
    return b"MZ" + bytes(58) + struct.pack("<I", 128) + bytes(64) + b"PE\0\0" + struct.pack("<HHI", 0x14C, 1, stamp) + bytes(200)


def make_game(built="2012-07-26", client=None, changelog=None, patch="1.0.38.0", toybox=False, name="[old] Garry's Mod", gameinfo=True):
    global number
    number += 1
    folder = HOME / "games" / str(number) / name / "garrysmod"
    for f in ("bin", "lua", "addons/hl2_ep2"):
        (folder / f).mkdir(parents=True)
    (folder / "addons/hl2_ep2/info.txt").write_text("not ours")
    if gameinfo:
        (folder / "gameinfo.txt").write_text('"GameInfo" { game "Garry\'s Mod" }')
    if built:
        (folder / "bin/server.dll").write_bytes(program_file(built))
        (folder / "bin/client.dll").write_bytes(program_file(client or built))
    if changelog:
        (folder / "changelog.txt").write_text(f"{changelog}\r\n* some change\r\n")
    if patch:
        (folder / "steam.inf").write_text(f"PatchVersion={patch}\r\nProductName=garrysmod\r\n")
    if toybox:
        (folder / "bin/toybox.dll").write_bytes(b"x")
    return folder


def everything(folder):
    """{name: contents} of all files, to see that nothing else was touched."""
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in Path(folder).rglob("*") if p.is_file()}


class Detection(unittest.TestCase):
    def look(self, **signs):
        return games.look_at(make_game(**signs))

    def test_exact_builds(self):
        for day, build, game in (("2012-07-26", 139, "gmod12"), ("2010-12-18", 111, "gmod12"), ("2010-12-15", 110, "gmod12"), ("2007-08-06", 32, "gmod10"),
                                 ("2008-01-16", 33, "gmod11"), ("2010-06-02", 82, "gmod11"), ("2010-06-21", 83, "gmod12"), ("2012-09-23", 142, "gmod12")):
            with self.subTest(build):
                found = self.look(built=day)
                self.assertEqual((found["build"], found["game"], found["sure"], found["can_make"]), (build, game, "sure", game != "gmod11"))
                self.assertIn(day, found["why"][0])

    def test_the_changelog_does_not_win(self):
        """Real copies: v139 says 129, and a v111 says 110."""
        found = self.look(built="2012-07-26", changelog="129", toybox=True)
        self.assertEqual((found["build"], found["sure"]), (139, "sure"))
        self.assertTrue(any("not updated after v129" in w for w in found["why"]))
        self.assertEqual(self.look(built="2010-12-18", changelog="110")["build"], 111)

    def test_unclear_dates(self):
        two = self.look(built="2011-01-15")
        self.assertEqual((two["builds"], two["build"], two["sure"]), ([106, 107], 106, "nearly sure"))
        between = self.look(built="2012-07-22")
        self.assertEqual((between["builds"], between["build"], between["sure"]), ([138, 139], 138, "not sure"))
        self.assertIn("v138 or v139", between["version"])
        self.assertEqual(self.look(built="2012-07-20", client="2012-07-26")["build"], 139)  # the newer of the two files counts

    def test_gmod13(self):
        today = self.look(built=None, patch="2026.04.29")
        self.assertEqual((today["game"], today["build"], today["sure"], today["version"]), ("gmod13", None, "sure", "GMod 13, version 2026.04.29"))
        first = self.look(built="2012-10-24", patch="1.0.42.0")
        self.assertEqual((first["game"], first["builds"]), ("gmod13", [143, 144]))
        self.assertEqual(self.look(built="2015-01-01", patch="15.01.01")["game"], "gmod13")

    def test_little_or_nothing_to_go_by(self):
        guess = self.look(built=None, changelog="95")
        self.assertEqual((guess["build"], guess["game"], guess["sure"]), (95, "gmod12", "a guess"))
        nothing = self.look(built=None)
        self.assertEqual((nothing["game"], nothing["sure"], nothing["can_make"]), ("", "unknown", False))
        old = self.look(built="2005-11-27")
        self.assertEqual((old["game"], old["can_make"]), ("gmod9", False))
        folder = make_game(built=None)
        (folder / "bin/server.dll").write_bytes(b"MZ" + bytes(20))  # damaged
        (folder / "bin/client.dll").write_bytes(b"")
        self.assertEqual(games.look_at(folder)["sure"], "unknown")

    def test_which_folder_may_be_given(self):
        folder = make_game()
        for path in (folder, folder.parent, folder / "addons", f'"{folder}"', f"{folder}{os.sep}"):
            self.assertEqual(games.look_at(path)["folder"], str(folder), str(path))
        for path in (folder / "addons/hl2_ep2", HOME, "garrysmod", folder.parent / "gone", ""):
            with self.assertRaises(StudioError, msg=str(path)):
                games.look_at(path)

    def test_finding(self):
        first, second, gone = make_game(), make_game(built="2007-08-06"), make_game()
        games.remember(str(first))
        games.remember(str(first).upper() if os.name == "nt" else str(first))  # the same place is remembered once
        games.remember(str(gone))
        gone.parent.rename(gone.parent.with_name("moved"))
        with mock.patch.object(games, "_steam", lambda: [first]), mock.patch.object(games, "_places", lambda: [(second.parent.parent, 3)]):
            found = do("list_games")
            self.assertEqual([(g["folder"], g["missing"], g["build"]) for g in found], [(str(first), False, 139), (str(gone), True, None), (str(second), False, 32)])
            self.assertIn("not there", found[1]["why"][0])
            self.assertEqual([g["missing"] for g in do("forget_game", folder=str(gone))], [False, False])
        do("change_program_settings", settings={"game_folders": []})
        self.assertEqual(config.load()["game_folders"], [])


class OneBuild(unittest.TestCase):
    def test_a_project_for_one_exact_build(self):
        late, early = make_game(built="2012-07-26"), make_game(built="2010-06-21")
        p = do("create_project", name="Exact", game_folder=str(late))
        self.assertEqual((p["game"], p["target"]["build"], p["target"]["problem"]), ("gmod12", 139, ""))
        p = p["project"]
        do("add_item", project=p, kind="weapon", name="Gun")
        self.assertIn("exactly build v139", do("check_addon", project=p)["checked_for"])
        do("write_file", project=p, path="lua/autorun/x.lua", text="local t = string.Split( \"a b\", \" \" )\n")
        self.assertTrue(do("check_addon", project=p)["ok"])
        self.assertTrue(do("find_function", project=p, name="string.Split")["found"][0]["exists"])
        do("choose_game", project=p, folder=str(early))
        self.assertFalse(do("find_function", project=p, name="string.Split")["found"][0]["exists"])
        problems = do("check_addon", project=p)["problems"]
        self.assertTrue(any("string.Split" in x["text"] for x in problems), problems)
        self.assertIn("functions-v83", [x["page"] for x in do("list_help", project=p)])
        self.assertNotIn("`Split`", do("read_help", page="functions-v83"))
        self.assertIn("`Split`", do("read_help", page="functions-v139"))
        do("undo", project=p)
        self.assertEqual(do("get_project", project=p)["target"]["build"], 139)
        late.parent.rename(late.parent.with_name("moved"))
        self.assertIn("not there", do("get_project", project=p)["target"]["problem"])  # a message, not an error
        self.assertTrue(do("make_addon", project=p)["ok"])
        with self.assertRaisesRegex(StudioError, "not there"):
            do("put_into_game", project=p, user_agreed=True)
        self.assertIsNone(do("change_project", project=p, game="gmod10")["target"])

    def test_spaces_in_the_name_of_the_folder(self):
        for name in ("Garry's  Mod", "Garry's\u3000Mod"):
            game, p = make_game(name=name), new_project()
            do("choose_game", project=p, folder=str(game))
            target = do("get_project", project=p)["target"]
            self.assertEqual((target["folder"], target["problem"]), (str(game), ""))

    def test_wrong_games_are_refused(self):
        with self.assertRaisesRegex(StudioError, "GMod 11"):
            do("create_project", name="Eleven", game_folder=str(make_game(built="2009-03-25")))
        with self.assertRaisesRegex(StudioError, "GMod 12"):
            do("create_project", name="Ten", game="gmod10", game_folder=str(make_game()))
        self.assertNotIn("eleven", [p["project"] for p in do("list_projects")])

    def test_attached_parts_need_build_28(self):
        p = do("create_project", name="Early", game_folder=str(make_game(built="2006-12-12")))
        self.assertLess(p["target"]["build"], 28)
        do("add_item", project=p["project"], kind="weapon", name="Gun")
        do("change_item", project=p["project"], settings={"world_size": 2})
        self.assertIn("v28 or later", str(do("check_addon", project=p["project"])["problems"]))


class ChangeTheGame(unittest.TestCase):
    def test_untouched_starter_code_goes_along(self):
        """An add-on that nobody changed must be right for every version it is switched to."""
        p = new_project("gmod12")
        do("add_item", project=p, kind="entity", name="Test Box")
        for game in ("gmod13", "gmod10", "gmod12", "gmod13", "gmod12"):
            overview = do("change_project", project=p, game=game)
            self.assertEqual(problems(do("check_addon", project=p)), [], game)
            self.assertEqual(overview["items"][0]["settings"]["view_model"], f"models/weapons/{'c' if game == 'gmod13' else 'v'}_pistol.mdl")

    def test_changed_files_and_models_stay(self):
        p = new_project("gmod12")
        do("add_item", project=p, kind="weapon", name="Other")
        mine, other = "lua/weapons/test_thing/shared.lua", "lua/weapons/other/shared.lua"
        text, before = do("read_file", project=p, path=mine) + "\n-- mine\n", do("read_file", project=p, path=other)
        do("write_file", project=p, path=mine, text=text)
        do("change_item", project=p, item="test_thing", settings={"view_model": "models/weapons/v_357.mdl"})
        do("change_project", project=p, game="gmod13")
        self.assertEqual(do("read_file", project=p, path=mine), text)
        self.assertEqual([i["settings"]["view_model"] for i in do("get_project", project=p)["items"]], ["models/weapons/v_357.mdl", "models/weapons/c_pistol.mdl"])
        self.assertNotEqual(do("read_file", project=p, path=other), before)
        do("undo", project=p)
        self.assertEqual(do("read_file", project=p, path=other), before)


class PutIntoGame(unittest.TestCase):
    def setUp(self):
        self.game = make_game()
        self.before = everything(self.game)
        self.project = new_project()
        do("choose_game", project=self.project, folder=str(self.game))
        self.folder = self.game / "addons" / f"studio_{self.project}"

    def put(self):
        return do("put_into_game", project=self.project, user_agreed=True)

    def take(self):
        return do("take_out_of_game", project=self.project, user_agreed=True)

    def test_in_update_out(self):
        done = self.put()
        self.assertTrue(done["new"])
        self.assertIn("start", done["next"].lower())
        self.assertTrue((self.folder / "info.txt").is_file())
        self.assertTrue((self.folder / "lua/weapons/test_thing/settings.lua").is_file())
        self.assertEqual([i["there"] for i in do("list_installed", project=self.project)], [True])
        self.assertEqual(self.put()["written"], [])
        do("write_file", project=self.project, path="lua/autorun/x.lua", text="-- 1")
        do("change_item", project=self.project, settings={"damage": 55})
        done = self.put()
        self.assertEqual((done["new"], done["written"]), (False, ["lua/autorun/x.lua", "lua/weapons/test_thing/settings.lua"]))
        self.assertIn("lua_reloadents", done["next"])
        do("delete_file", project=self.project, path="lua/autorun/x.lua")
        self.assertEqual(self.put()["removed"], ["lua/autorun/x.lua"])
        self.assertFalse((self.folder / "lua/autorun").exists())
        self.assertEqual(self.take()["left_alone"], [])
        self.assertEqual(everything(self.game), self.before)
        self.assertFalse(self.folder.exists())
        self.assertEqual(do("list_installed", project=self.project), [])
        with self.assertRaisesRegex(StudioError, "nothing to take out"):
            self.take()

    def test_in_two_games(self):
        """The add-on can be taken out of a game that the project is not made for any more."""
        self.put()
        other = make_game()
        do("choose_game", project=self.project, folder=str(other))
        self.put()
        do("change_project", project=self.project, game="gmod10")
        with self.assertRaisesRegex(StudioError, "which one"):
            self.take()
        do("take_out_of_game", project=self.project, game_folder=str(self.game), user_agreed=True)
        self.assertEqual(everything(self.game), self.before)
        self.assertTrue((other / "addons" / self.folder.name).is_dir())
        self.assertFalse(self.take()["left_alone"])  # only one is left, so it needs no name
        self.assertEqual([p.name for p in (other / "addons").iterdir()], ["hl2_ep2"])

    def test_an_agent_must_ask_the_user(self):
        def refused(action):
            state = everything(self.game)
            for answer in ({}, {"user_agreed": False}, {"user_agreed": "no"}, {"user_agreed": 1}):
                with self.assertRaisesRegex(StudioError, "Ask the user first"):
                    do(action, project=self.project, **answer)
            self.assertEqual(everything(self.game), state)
        refused("put_into_game")
        actions.run("put_into_game", {"project": self.project}, "you")  # the button in the window is the user's own yes
        self.assertTrue(self.folder.is_dir())
        refused("take_out_of_game")
        actions.run("take_out_of_game", {"project": self.project}, "you")
        self.assertEqual(everything(self.game), self.before)

    def test_folders_of_others_are_left_alone(self):
        marker = json.dumps({"made_by": "GMod Studio Plus", "id": "0" * 32, "project": self.project, "files": {"../hl2_ep2/info.txt": ["x"]}})
        for files in ({"info.txt": "mine"}, {install.MARKER: marker, "info.txt": "mine"}, {install.MARKER: "[]"}, {install.MARKER: "broken"}):
            self.folder.mkdir()
            for name, text in files.items():
                (self.folder / name).write_text(text)
            state = everything(self.game)
            for job in (self.put, self.take):
                with self.assertRaises(StudioError):
                    job()
            self.assertEqual(everything(self.game), state)
            for name in files:
                (self.folder / name).unlink()
            self.folder.rmdir()

    def test_somebody_replaced_our_folder(self):
        self.put()
        self.folder.rename(self.folder.with_name("moved"))
        self.folder.mkdir()
        (self.folder / "info.txt").write_text("another add-on")
        (self.folder / install.MARKER).write_text(json.dumps({"id": "1" * 32}))
        state = everything(self.game)
        for job in (self.put, self.take):
            with self.assertRaisesRegex(StudioError, "left alone"):
                job()
        self.assertEqual(everything(self.game), state)

    def test_changed_and_added_files_stay(self):
        self.put()
        shared, extra = self.folder / "lua/weapons/test_thing/shared.lua", self.folder / "lua/weapons/test_thing/notes.txt"
        shared.write_text("-- changed by hand")
        extra.write_text("mine")
        do("change_item", project=self.project, settings={"damage": 99})
        state = everything(self.game)
        with self.assertRaisesRegex(StudioError, "shared.lua"):
            self.put()
        self.assertEqual(everything(self.game), state)
        done = self.take()
        self.assertEqual(done["left_alone"], ["lua/weapons/test_thing/notes.txt", "lua/weapons/test_thing/shared.lua"])
        self.assertIn("still there", done["note"])
        left = everything(self.folder)
        left.pop(install.MARKER)
        self.assertEqual(left, {"lua/weapons/test_thing/notes.txt": b"mine", "lua/weapons/test_thing/shared.lua": b"-- changed by hand"})
        self.assertEqual(do("list_installed", project=self.project), [])
        with self.assertRaisesRegex(StudioError, "nothing to take out"):
            self.take()
        with self.assertRaisesRegex(StudioError, "shared.lua"):  # it says which file is in the way
            self.put()
        shared.unlink()
        self.assertTrue(self.put()["new"])
        self.assertEqual(extra.read_text(), "mine")

    def test_a_change_during_the_update_is_not_lost(self):
        self.put()
        do("change_item", project=self.project, settings={"damage": 99})
        settings, real = self.folder / "lua/weapons/test_thing/settings.lua", install._save

        def save_and_edit(records):
            real(records)
            settings.write_text("-- hours of work")
        with mock.patch.object(install, "_save", save_and_edit), self.assertRaisesRegex(StudioError, "changed by somebody else"):
            self.put()
        self.assertEqual(settings.read_text(), "-- hours of work")

    def test_the_game_was_moved(self):
        self.put()
        moved = self.game.parent.parent / "Moved" / "garrysmod"
        self.game.parent.rename(moved.parent)
        self.assertFalse(do("list_installed", project=self.project)[0]["there"])
        do("choose_game", project=self.project, folder=str(moved))
        self.assertFalse(self.put()["new"])
        self.assertEqual([i["game_folder"] for i in do("list_installed", project=self.project)], [str(moved)])
        self.take()
        self.assertEqual(everything(moved), self.before)

    def test_two_add_ons_with_one_name(self):
        """Two project folders on one computer, for example after a change of the projects folder."""
        self.put()
        home = HOME / "other projects"
        home.mkdir()
        old = config.load()["projects_folder"]
        try:
            do("change_program_settings", settings={"projects_folder": str(home)})
            (home / self.project).mkdir()
            data = json.loads((HOME / old / self.project / "project.json").read_text(encoding="utf-8"))
            (home / self.project / "project.json").write_text(json.dumps({**data, "items": []}), encoding="utf-8")
            do("add_item", project=self.project, kind="weapon", name="Other")
            state = everything(self.game)
            with self.assertRaisesRegex(StudioError, "same name"):
                self.put()
            self.assertEqual(everything(self.game), state)
        finally:
            do("change_program_settings", settings={"projects_folder": old})

    def test_a_damaged_list(self):
        self.put()
        file = config.HOME / "installed.json"
        good = file.read_bytes()
        try:
            for text in ("", "[]", '{"a": {}}', good[:-20].decode()):
                file.write_text(text)
                for job in (self.put, self.take):
                    with self.assertRaisesRegex(StudioError, "installed.json is damaged"):
                        job()
        finally:
            file.write_bytes(good)
        self.take()
        self.assertEqual(everything(self.game), self.before)

    def test_a_file_that_is_already_there_is_not_overwritten(self):
        self.put()
        theirs = self.folder / "lua/autorun/x.lua"
        theirs.parent.mkdir()
        theirs.write_text("theirs")
        do("write_file", project=self.project, path="lua/autorun/x.lua", text="ours")
        with self.assertRaisesRegex(StudioError, "x.lua"):
            self.put()
        self.assertEqual(theirs.read_text(), "theirs")

    def test_links_are_not_followed(self):
        self.put()
        outside = make_game()
        weapon = self.folder / "lua/weapons/test_thing"
        (outside / "lua/test_thing").mkdir()
        for f in weapon.iterdir():  # the same files somewhere else, reached through a link
            (outside / "lua/test_thing" / f.name).write_bytes(f.read_bytes())
            f.unlink()
        weapon.rmdir()
        self.link(weapon, outside / "lua/test_thing")
        state = everything(outside)
        do("change_item", project=self.project, settings={"damage": 99})
        for job in (self.put, self.take):
            with self.assertRaisesRegex(StudioError, "link"):
                job()
        self.assertEqual(everything(outside), state)

    def test_a_linked_addons_folder_is_refused(self):
        outside = make_game()
        target = make_game()
        (target / "addons/hl2_ep2/info.txt").unlink()
        (target / "addons/hl2_ep2").rmdir()
        (target / "addons").rmdir()
        self.link(target / "addons", outside / "addons")
        do("choose_game", project=self.project, folder=str(target))
        with self.assertRaisesRegex(StudioError, "link"):
            self.put()
        self.assertEqual([p.name for p in (outside / "addons").iterdir()], ["hl2_ep2"])

    def link(self, place, to):
        if os.name == "nt":  # a junction needs no special rights
            subprocess.run(["cmd", "/c", "mklink", "/J", str(place), str(to)], check=True, capture_output=True)
        else:
            os.symlink(to, place, target_is_directory=True)

    def test_a_second_name_of_a_file_elsewhere(self):
        self.put()
        shared, other = self.folder / "lua/weapons/test_thing/shared.lua", self.game / "lua/other.lua"
        os.link(shared, other)
        text = other.read_bytes()
        do("write_file", project=self.project, path="lua/weapons/test_thing/shared.lua", text="-- new")
        with self.assertRaisesRegex(StudioError, "shared.lua"):
            self.put()
        self.assertEqual(other.read_bytes(), text)

    def test_other_games_are_refused(self):
        other = new_project("gmod10")
        with self.assertRaisesRegex(StudioError, "choose an installed game"):
            do("put_into_game", project=other, user_agreed=True)
        (self.game / "bin/server.dll").write_bytes(program_file("2007-08-06"))  # another version was put into the same folder
        (self.game / "bin/client.dll").write_bytes(program_file("2007-08-06"))
        with self.assertRaisesRegex(StudioError, "GMod 10"):
            self.put()

    def test_an_add_on_with_errors_is_not_put_in(self):
        do("write_file", project=self.project, path="lua/autorun/x.lua", text="net.Start( \"x\" )")
        with self.assertRaisesRegex(StudioError, "errors"):
            self.put()
        self.assertFalse(self.folder.exists())

    def test_a_crash_in_the_middle(self):
        do("write_file", project=self.project, path="lua/autorun/x.lua", text="-- 1")
        self.put()
        do("write_file", project=self.project, path="lua/autorun/x.lua", text="-- 2")
        do("change_item", project=self.project, settings={"damage": 99})
        calls = []

        class Full(io.FileIO):
            def write(self, data):
                super().write(data[:3])
                raise OSError("the disk is full")

        def opened(path, mode):
            calls.append(path)
            return Full(path, mode) if len(calls) == 2 else open(path, mode)
        with mock.patch.object(install, "open", opened, create=True), self.assertRaisesRegex(StudioError, "disk is full"):
            self.put()
        self.assertEqual((len(calls), calls[0].exists(), calls[1].exists()), (2, True, False))  # no half of a file stays behind
        self.assertTrue(self.put()["written"])
        self.take()
        self.assertEqual(everything(self.game), self.before)

    def test_file_names_that_lead_elsewhere(self):
        for name in ("../x.lua", "/x.lua", "C:/x.lua", "lua/../../x.lua", "lua//x.lua", "lua\\x.lua", "lua/x.lua:hidden", "lua/nul.lua", "lua/x.lua.", "", "lua/longna~1.lua", install.MARKER, install.MARKER + "/x.lua"):
            with self.assertRaises(StudioError, msg=name):
                install.put(self.game, self.project, {name: b"x"})
        self.assertEqual(everything(self.game), self.before)

    def test_reload_hints(self):
        for build, game, word in ((None, "gmod13", "by itself"), (139, "gmod12", "lua_reloadents"), (20, "gmod10", "start the game again")):
            self.assertIn(word, install.how_to_reload({"game": game, "build": build}, False))


class Gmod13Check(unittest.TestCase):
    def problems(self, code):
        p = new_project("gmod13")
        do("write_file", project=p, path="lua/autorun/x.lua", text=code)
        return [x for x in do("check_addon", project=p)["problems"] if x["file"]]

    def test_old_habits_are_found(self):
        for code, word in (
                ('datastream.Hook( "x", f )', "net library"), ("if ( ValidEntity( ent ) ) then end", "IsValid"), ("local a = SinglePlayer()", "game.SinglePlayer"),
                ('WorldSound( "x.wav", pos )', "sound.Play"), ("ent:SetModelScale( Vector( 1, 1, 1 ) )", "takes a number"), ("ent:SetColor( 255, 0, 0, 255 )", "one colour"),
                ('surface.CreateFont( "Arial", 24, 700, true, false, "New" )', "a name and a table"), ('file.Exists( "x.txt" )', "where to look"),
                ("local n = a | b", "bit.bor"), ('vgui.Create( "DMultiChoice" )', "DComboBox"), ("mat:SetMaterialFloat( \"$a\", 1 )", "SetFloat"),
                ('hook.Add( "EntityTakeDamage", "x", function( ent, inflictor, attacker, amount, dmginfo ) end )', "dmginfo"), ("timer.Simple( 1, print, 5 )", "extra values"),
                ('http.Get( "x", "", f )', "http.Fetch"), ('timer.IsTimer( "x" )', "timer.Exists"), ("phys:SetAngle( Angle() )", "SetAngles"),
                ("local r, g, b, a = ent:GetColor()", "one colour"), ("local r, g, b, a = trace.Entity:GetColor()", "one colour"), ("zombie:SetColor( 1, 2, 3, 4 )", "one colour"),
                ('require( "datastream" )', "net library"), ('local t = glon.decode( s )', "JSONToTable"), ('filex.Append( "x", "y" )', "file.Append"),
                ('server_settings.Bool( "x" )', "GetConVar"), ("local n = file.Size( \"x.txt\" )", "where to look"), ("self:SetWeaponHoldType( \"ar2\" )", "SetHoldType"),
                ("function F( ... ) print( arg[ 1 ] ) end", "local arg = { ... }"), ("function F( ... ) print( unpack( arg ) ) end", "local arg = { ... }"),
                ('SWEP.Base = "weapon_cs_base"', "weapon_base"), ("ply:FlyToTheMoon()", "function list"), ("StartEngine()", "function list")):
            found = self.problems(code)
            self.assertTrue(any(word in p["text"] for p in found), (code, found))

    def test_good_code_is_left_alone(self):
        self.assertEqual(self.problems("""
util.AddNetworkString( "hello" )
net.Receive( "hello", function( len, ply ) local t = net.ReadTable() ply:ChatPrint( tostring( t[ 1 ] ) ) end )
hook.Add( "EntityTakeDamage", "x", function( target, dmginfo ) dmginfo:ScaleDamage( 0.5 ) end )
local r, g, b, a = ents.GetByIndex( 1 ):GetColor():Unpack()
if ( !r ) then error( "no colour" .. math.Max( g, b, a ) ) end
hook.Add( "PlayerSpawn", "x", function( ply )
	timer.Simple( 1, function()
		if ( !IsValid( ply ) ) then return end
		ply:SetColor( Color( 255, 0, 0 ) )
		ply:SetModelScale( 1.5 )
		local text = file.Read( "x.txt", "DATA" ) or ""
		for _, f in ipairs( ( file.Find( "x/*", "DATA" ) ) ) do print( f:upper(), text, bit.band( 1, 3 ) ) end
	end )
end )
if ( CLIENT ) then
	surface.CreateFont( "MyFont", { font = "Arial", size = 24 } )
	local box = vgui.Create( "DComboBox" )
	box:AddChoice( "one" )
	local emitter = ParticleEmitter( Vector() )
	emitter:Add( "effects/spark", Vector() ):SetColor( 255, 0, 0 )
	function box:OnSelect( index ) print( index ) end
end
"""), [])

    def test_code_that_repeats_one_thing(self):
        """Somebody who wants to keep a program busy writes such files. Twice as much code may take twice as long, but not four times."""
        for piece, times in (("[", 200_000), ("--[[\n", 100_000), ('\\"', 100_000), ("f( ", 50_000), ("function ", 50_000), ("a, ", 50_000), ("F%d() ", 50_000), ("x:F%d() ", 50_000), ("a b,", 50_000), ("a,b.c,", 30_000),
                             ("ent:GetColor( ", 20_000), ("timer.Simple( ", 20_000), ('AddCSLuaFile( "%d.lua" ) ', 20_000)):
            with self.subTest(piece):
                begun = time.perf_counter()
                self.problems("".join(piece.replace("%d", str(n)) for n in range(times)))
                self.assertLess(time.perf_counter() - begun, 15)

    def test_missing_client_file(self):
        p = new_project("gmod13")
        do("write_file", project=p, path="lua/weapons/test_thing/init.lua", text='include( "shared.lua" )\n')
        self.assertTrue(any("Not sent to players" in x["text"] for x in do("check_addon", project=p)["problems"]))

    def files(self, **texts):
        """What does the check say about these files? The names stand without lua/ and .lua, with __ for /."""
        p = self.last = new_project("gmod13")
        for name, text in texts.items():
            do("write_file", project=p, path=f"lua/{name.replace('__', '/')}.lua", text=text)
        return [(x["level"], x["file"].removeprefix("lua/"), x["line"], x["text"]) for x in do("check_addon", project=p)["problems"] if x["file"] or "functions" in x["text"]]

    def test_what_the_game_sends_by_itself(self):
        weapon, thing = 'SWEP.PrintName = "One"\n', 'ENT.Type = "anim"\n'
        self.assertEqual(self.files(autorun__client__hud="print( 1 )\n", weapons__one=weapon, weapons__two__shared=weapon, effects__puff="function EFFECT:Init() end\n",
                                    weapons__three__init='AddCSLuaFile( "shared.lua" )\ninclude( "shared.lua" )\n', weapons__three__cl_init='include( "shared.lua" )\n', weapons__three__shared=weapon), [])
        self.assertEqual([(f, t) for _, f, _, t in self.files(
            entities__one=thing, entities__two__shared=thing, weapons__three__init='include( "shared.lua" )\n', weapons__three__shared=weapon,
            weapons__four__shared=weapon, weapons__four__cl_init='include( "shared.lua" )\n')], [
                ("entities/one.lua", "Not sent to players. Write AddCSLuaFile() at the start of this file."),
                ("entities/two/shared.lua", "Not sent to players. Write AddCSLuaFile() at the start of this file."),
                ("weapons/four/cl_init.lua", 'Not sent to players. Add AddCSLuaFile( "cl_init.lua" ) in shared.lua.'),  # the server never reads a cl_init.lua
                ("weapons/three/shared.lua", 'Not sent to players. Add AddCSLuaFile( "shared.lua" ) in init.lua.')])
        self.assertEqual(self.files(entities__one="AddCSLuaFile()\n" + thing, entities__two__shared="AddCSLuaFile()\n" + thing), [])

    def test_things_that_only_the_server_knows(self):
        self.assertEqual(self.files(entities__trigger__init='ENT.Type = "brush"\n', entities__spot='ENT.Base = "base_point"\n', entities__commands='concommand.Add( "x", print )\n'), [])
        self.assertEqual([(level, f) for level, f, _, _ in self.files(entities__key__init='ENT.Type = "anim"\n', entities__half__cl_init='ENT.Type = "anim"\n', entities__modules__sh_turret="function ENT:Turn() end\n")],
                         [("error", "entities/half/"), ("error", "entities/key/"), ("warning", "entities/modules/")])

    def test_false_alarms_that_real_addons_showed(self):
        for code in ('local smoke = self.emitter:Add( "effects/spark", Vector() )\nsmoke:SetColor( 255, 255, 255, 255 )', "self.particle:SetColor( 20, 255, 80, 255 )",
                     "local t = { skin = ent:GetSkin(), color = ent:GetColor(), 5 }", "local c, m = ent:GetColor(), ent:GetMaterial()", "local t = { origin = pos, color = self:GetColor() }",
                     'print( "one \\z\n\t( two \\z  \n\n  three" )', 'print( "C:\\\\z" )', 'SWEP.Spawnable = true\nSWEP.AdminSpawnable = true'):
            self.assertEqual(self.problems(code), [], code)
        for code, word, line in (("local ent = ents.Create( self.ClassName )\nent:SetColor( 0, 0, 0, 255 )", "one colour", 2), ("r, g, b, a = ent:GetColor()", "one colour", 1),
                                 ('local box = panel:Add( "DLabel" )\nbox:SetColor( 1, 2, 3, 4 )', "one colour", 2), ('print( "one \\z\n\n\t two" )\nWorldSound( "x.wav", pos )', "sound.Play", 4),
                                 ("SWEP.Spawnable = false\nSWEP.AdminSpawnable = true", "AdminOnly = true", 2)):
            self.assertEqual([(word in p["text"], p["line"]) for p in self.problems(code)], [(True, line)], code)

    def test_files_of_other_addons(self):
        found = self.files(effects__puff='include( "their_puff.lua" )\n', weapons__one__shared='include( "sh_sounds.lua" )\ninclude( "their_base/sounds.lua" )\n')
        self.assertEqual([(level, f, line, "Fine if" in t) for level, f, line, t in found], [("error", "weapons/one/shared.lua", 1, False), ("warning", "effects/puff.lua", 1, True), ("warning", "weapons/one/shared.lua", 2, True)])

    def test_functions_that_nobody_knows(self):
        code = "function SWEP:Think()\n\tself:DoSuond()\n\tself:Reach()\n\tself:Reach()\nend\n"
        self.assertEqual([(line, t.split(": ")[0], t.split("spelling.")[1]) for _, _, line, t in self.files(weapons__one=code)], [(2, ":DoSuond()", ""), (3, ":Reach()", " It is used in 2 lines.")])
        based = 'SWEP.Base = "their_base"\n' + code + "".join(f"function SWEP:F{n}() self:Theirs{n}() self:Theirs{n}( 1 ) end\n" for n in "abcdef")
        found = self.files(weapons__one=based, weapons__two='SWEP.Base = "Their_Base"\n', weapons__three='SWEP.Base = "one"\n', weapons__four='SWEP.Base = "weapon_base"\n')
        self.assertEqual([(level, f, line) for level, f, line, _ in found], [("warning", "", 0), ("warning", "weapons/one.lua", 1)])
        self.assertIn("8 functions are neither in the GMod 13 function list nor in this add-on. They should come from the add-on that has their_base.", found[0][3])
        self.assertIn("this list: :DoSuond(), :Theirsa(), ", found[0][3])
        self.assertTrue(found[0][3].endswith(":Reach() 2x"), found[0][3])
        self.assertIn('SWEP.Base = "their_base": neither in this add-on nor in the game. This add-on needs another one that has it. The same in 1 more place.', found[1][3])

    def test_a_full_list_still_explains_itself(self):
        many = "".join(f"function SWEP:Go{n}() self:Theirs{n}() end\n" for n in range(30))
        with mock.patch.object(sys.modules["lua_reader"], "MOST_PROBLEMS", 20):
            found = self.files(weapons__one='SWEP.Base = "their_base"\n' + many, weapons__two=f'SWEP.Base = "{"x" * 5000}"\n')
            text = "\n".join(t for _, _, _, t in found)
            self.assertEqual(len(found), 3)
            self.assertIn('SWEP.Base = "their_base": neither in this add-on', text)
            self.assertIn("20 functions are neither in the GMod 13 function list nor in this add-on. They should come from the add-on that has their_base", text)
            self.assertLess(len(text), 2500)
            self.assertIn("more than 20 errors or warnings", str(do("check_addon", project=self.last)["problems"]))

    def test_folders_with_the_name_of_a_script(self):
        code = "function F()\n\tNobodyKnowsThis()\nend\n"
        for game in ("gmod13", "gmod12", "gmod10"):
            p = new_project(game)
            for name in ("autorun/x.lua", "weapons/x.lua", "entities/x.lua", "weapons/test_thing/x.lua"):
                do("write_file", project=p, path=f"lua/{name}/in_it.lua", text=code)
            self.assertEqual(sum("NobodyKnowsThis" in x["text"] for x in do("check_addon", project=p)["problems"]), 1 if game == "gmod13" else 4)

    def test_help(self):
        found = do("find_function", name="ent:SetHoldType", game="gmod13")["found"][0]
        self.assertIn("wiki.facepunch.com/gmod/Weapon:SetHoldType", found["about"])
        self.assertIn("IsValid", do("find_function", name="ValidEntity", game="gmod13")["advice"][0])
        self.assertIn("`AddNetworkString`", do("read_help", page="functions-gmod13"))
        self.assertTrue(do("search_help", words="UseHands", game="gmod13"))


if __name__ == "__main__":
    unittest.main()
