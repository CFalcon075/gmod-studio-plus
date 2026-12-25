"""Tests of everything behind the window: numbers, projects, files, undo, the finished add-on and the window's web server."""

import http.client
import json
import math
import random
import subprocess
import sys
import threading
import types
import unittest
from pathlib import Path
from unittest import mock

from common import HAS_HL2, HOME, ROOT, do, new_project, problems

import studio_window

from studio import actions, content, export, look, maths, server
from studio.fields import StudioError
from studio.project import Project


def project_file(project):
    return json.loads((HOME / "projects" / project / "project.json").read_text(encoding="utf-8"))


class Maths(unittest.TestCase):
    def test_unplace_is_the_reverse_of_place(self):
        pick = random.Random(4)
        for _ in range(300):
            frame = maths.from_angles(*[pick.uniform(-180, 180) for _ in range(3)], [pick.uniform(-50, 50) for _ in range(3)])
            matrix = maths.place(frame, [pick.uniform(-50, 50) for _ in range(3)], [pick.uniform(-180, 180) for _ in range(3)])
            again = maths.place(frame, *maths.unplace(frame, matrix))
            for a, b in zip(matrix, again):
                self.assertAlmostEqual(a, b, places=6)

    def test_position_numbers_mean_forward_right_up(self):
        m = maths.place(maths.IDENTITY, (1, 2, 3), (0, 0, 0))
        self.assertEqual([round(m[i], 6) for i in (3, 7, 11)], [1, -2, 3])  # the engine counts to the left


class Projects(unittest.TestCase):
    def test_wrong_values_are_refused(self):
        p = new_project()
        for settings in ({"view_fov": 0}, {"view_fov": "wide"}, {"view_fov": math.nan}, {"nonsense": 1}, {"spawn": "all"}, {"view_model": "gun.mdl"},
                         {"view_model": "models/../../x.mdl"}, {"view_pos": [1, 2]}, {"clip_size": 1.5}, {"auto": "yes"}):
            with self.assertRaises(StudioError, msg=str(settings)):
                do("change_item", project=p, settings=settings)
        for name in ("", "_weapon", "a" * 60, 'x"y', "a/b"):
            with self.assertRaises(StudioError, msg=name):
                do("add_part", project=p, type="text", where="view", name=name)

    def test_wrong_files_are_refused(self):
        p = new_project()
        for path in ("../evil.lua", "lua/../../evil.lua", "C:/evil.lua", "lua/Big.lua", "lua/evil.exe", "evil.lua", "lua/weapons/test_thing/look.lua",
                     "lua/weapons/test_thing/settings.lua", "lua/con.lua:x"):
            with self.assertRaises(StudioError, msg=path):
                do("write_file", project=p, path=path, text="x")
        with self.assertRaises(StudioError):
            do("get_project", project="../" + p)
        self.assertFalse([f for f in HOME.rglob("evil*") if f.name in ("evil.lua", "evil.exe")])

    def test_undo_goes_back_step_by_step(self):
        p = new_project()
        shared = "lua/weapons/test_thing/shared.lua"
        first = do("read_file", project=p, path=shared)
        do("change_item", project=p, settings={"damage": 77})
        do("write_file", project=p, path=shared, text="-- new")
        do("write_file", project=p, path="lua/autorun/extra.lua", text="-- extra")
        do("remove_item", project=p, item="test_thing")
        self.assertEqual(do("get_project", project=p)["items"], [])
        do("undo", project=p)
        self.assertEqual(do("read_file", project=p, path=shared), "-- new")
        self.assertEqual(do("get_project", project=p)["items"][0]["settings"]["damage"], 77)
        do("undo", project=p)
        self.assertNotIn("lua/autorun/extra.lua", do("get_project", project=p)["files"])
        do("undo", project=p)
        self.assertEqual(do("read_file", project=p, path=shared), first)
        do("undo", project=p)
        self.assertNotEqual(do("get_project", project=p)["items"][0]["settings"]["damage"], 77)

    def test_dragging_a_slider_is_one_step(self):
        p = new_project()
        old = do("get_project", project=p)["items"][0]["settings"]["view_fov"]
        for fov in range(70, 90):
            actions.run("change_item", {"project": p, "settings": {"view_fov": fov}}, "you")
        do("undo", project=p)
        self.assertEqual(do("get_project", project=p)["items"][0]["settings"]["view_fov"], old)

    def test_a_change_that_changes_nothing_is_no_step(self):
        p = new_project()
        do("change_item", project=p, settings={"damage": 30})
        before = project_file(p)
        do("change_item", project=p, settings={"damage": 30})
        do("change_project", project=p, name=before["name"], author=before["info"]["author"])
        shared = "lua/weapons/test_thing/shared.lua"
        do("write_file", project=p, path=shared, text=do("read_file", project=p, path=shared))
        self.assertEqual(project_file(p), before)
        self.assertIn("changed damage", do("undo", project=p)["undone"])
        self.assertNotEqual(project_file(p)["items"][0]["settings"]["damage"], 30)

    def test_undo_always_takes_back_something(self):
        p = new_project()
        old = project_file(p)["items"][0]["settings"]
        do("change_item", project=p, settings={"damage": 30})
        for fov in (15, old["view_fov"]):  # somebody types 150, which is refused, and gets the old number back
            actions.run("change_item", {"project": p, "settings": {"view_fov": fov}}, "you")
        self.assertIn("changed damage", do("undo", project=p)["undone"])
        self.assertEqual(project_file(p)["items"][0]["settings"], old)
        do("undo", project=p)  # the weapon itself
        with self.assertRaisesRegex(StudioError, "nothing to undo"):
            do("undo", project=p)

    def test_no_text_can_lock_a_project(self):
        p = new_project()
        before = project_file(p)
        for what in ("name", "author", "version", "description"):
            for text, trouble in (("x" * 5001, f"the {what} is too long"), ("\ud83d", "broken character")):
                with self.assertRaisesRegex(StudioError, trouble):
                    do("change_project", project=p, **{what: text})
                if what != "version":
                    with self.assertRaisesRegex(StudioError, trouble):
                        do("create_project", **{"name": "A Good Name", "game": "gmod12", what: text})
        with self.assertRaisesRegex(StudioError, "nothing was changed"), Project(p).change("a mistake of the program", "you") as d:
            d["items"][0]["settings"]["damage"] = "much"
        with mock.patch("studio.project.LARGEST", 50_500), self.assertRaisesRegex(StudioError, "too many parts"):
            do("add_part", project=p, type="sprite", where="view", name="One more")
        self.assertEqual(project_file(p), before)
        self.assertFalse([x for x in do("list_projects") if "good" in str(x).lower()])
        do("change_project", project=p, description="word " * 1000)
        self.assertEqual(len(do("get_project", project=p)["info"]["description"]), 4999)
        # An older version of this program stored longer ones and could not open the project again.
        file = HOME / "projects" / p / "project.json"
        file.write_text(json.dumps({**before, "info": {**before["info"], "description": "word " * 2000}}), encoding="utf-8")
        self.assertEqual(do("get_project", project=p)["info"]["description"], ("word " * 1000).strip())
        with mock.patch("studio.project.LARGEST", 50_500):  # smaller is always possible
            do("remove_item", project=p, item="test_thing")
        with Project(p).change("x" * 9000, "agent") as d:
            d["name"] = "Another one"
        self.assertEqual((do("get_project", project=p)["last_change"]["label"], do("undo", project=p)["undone"]), ("x" * 5000,) * 2)

    def test_a_power_cut_takes_no_project_away(self):
        """Without this, Windows can leave a file behind that has the right length and only zeros in it."""
        p = new_project()
        for files, job, more in ((2, "change_item", {"settings": {"damage": 30}}),  # the step and the project
                                 (1, "undo", {}), (3, "write_file", {"path": "lua/autorun/x.lua", "text": "-- 1"}),
                                 (4, "write_file", {"path": "lua/autorun/x.lua", "text": "-- 2"}),  # and the old text
                                 (2, "undo", {}), (1, "make_addon", {})):  # only the list of what it made
            with self.subTest(job, **more), mock.patch("os.fsync") as sure:
                do(job, project=p, **more)
                self.assertEqual(sure.call_count, files)

    def test_a_failed_change_leaves_nothing_behind(self):
        p = new_project()
        before = project_file(p)
        with self.assertRaises(StudioError):
            do("add_part", project=p, type="text", where="view", name="A", settings={"rel": "missing"})
        self.assertEqual(project_file(p), before)

    def test_parts_cannot_follow_each_other_in_a_circle(self):
        p = new_project()
        do("add_part", project=p, type="text", where="world", name="A", settings={"pos": [0, 0, 0]})
        do("add_part", project=p, type="text", where="world", name="B", settings={"rel": "A"})
        with self.assertRaisesRegex(StudioError, "'A' cannot follow 'B', because 'B' already follows 'A'"):
            do("change_part", project=p, where="world", name="A", settings={"rel": "B"})
        with self.assertRaisesRegex(StudioError, "'A' cannot follow itself"):
            do("change_part", project=p, where="world", name="A", settings={"rel": "A"})
        do("change_part", project=p, where="world", name="A", new_name="Base")
        parts = do("get_project", project=p)["items"][0]["parts"]["world"]
        self.assertEqual({x["name"]: x["settings"]["rel"] for x in parts}, {"Base": "", "B": "Base"})

    def test_two_programs_at_once(self):
        """The window and the agent are different programs. No change may get lost."""
        p = new_project()
        code = ("import sys; sys.path.insert(0, sys.argv[1])\nfrom studio import actions\n"
                "for i in range(15): actions.run('add_part', {'project': sys.argv[2], 'type': 'text', 'where': 'world', 'name': f'{sys.argv[3]} {i}', 'settings': {'pos': [i, 0, 0]}}, 'agent')")
        running = [subprocess.Popen([sys.executable, "-c", code, str(ROOT), p, name], stderr=subprocess.PIPE) for name in ("one", "two", "three")]
        for r in running:
            self.assertEqual(r.communicate(timeout=120)[1], b"")
        self.assertEqual(len(do("get_project", project=p)["items"][0]["parts"]["world"]), 45)


class Addons(unittest.TestCase):
    def test_new_items_pass_the_check_for_every_build(self):
        for game in ("gmod10", "gmod12"):
            for kind in ("weapon", "entity"):
                p = new_project(game, kind)
                result = do("make_addon", project=p)
                self.assertTrue(result["ok"], (game, kind, result["problems"]))
                self.assertEqual(problems(result), [], (game, kind))
                folder = Path(result["folder"])
                self.assertEqual(folder, HOME / "projects" / p / "built" / game / p)
                info = (folder / "info.txt").read_text(encoding="utf-8")
                self.assertIn('"AddonInfo"', info)
                self.assertIn("Tester", info)

    def test_text_cannot_break_out_of_the_lua_code(self):
        p = new_project()
        nasty = 'a"b\\c\nd]]e\'); RunString("x") --'
        do("change_item", project=p, settings={"purpose": nasty.replace("\n", " ")})
        do("add_part", project=p, type="text", where="view", name="T", settings={"text": nasty, "pos": [0, 0, 0]})
        files = export.files(Project(p), content.Content(Project(p).source))
        text = next(v for k, v in files.items() if k.endswith("settings.lua") or k.endswith("look.lua") and b"RunString" in v)
        self.assertIn(b'\\"', text)
        self.assertTrue(do("check_addon", project=p)["ok"])

    def test_gmod13_code_is_found(self):
        p = new_project()
        shared = "lua/weapons/test_thing/shared.lua"
        do("write_file", project=p, path=shared, text=do("read_file", project=p, path=shared) + '\nfunction SWEP:Deploy()\n\tself:SetHoldType( "pistol" )\n\tnet.Start( "x" )\nend\n')
        result = do("make_addon", project=p)
        self.assertFalse(result["ok"])
        self.assertTrue(any("net" in x["text"] for x in result["problems"]), result["problems"])

    def test_settings_stand_only_in_settings_lua(self):
        for game in ("gmod10", "gmod12"):
            for kind in ("weapon", "entity"):
                with self.subTest(f"{game} {kind}"):
                    project = new_project(game, kind)
                    do("change_item", project=project, settings={"spawn": "nobody"})
                    result = do("make_addon", project=project)
                    self.assertEqual(problems(result), [])
                    places = [f.name for f in Path(result["folder"]).rglob("*.lua") if "Spawnable" in f.read_text(encoding="utf-8")]
                    self.assertEqual(places, ["settings.lua"])
                    self.assertNotRegex(next(Path(result["folder"]).rglob("settings.lua")).read_text(encoding="utf-8"), r"Spawnable\s*=\s*true")

    def test_code_that_works_against_the_program_is_found(self):
        project = new_project("gmod12")
        path = next(f for f in do("get_project", project=project)["files"] if f.endswith("shared.lua"))
        code = do("read_file", project=project, path=path)
        do("write_file", project=project, path=path, text=code + "\nSWEP.Primary.Damage = 5\n")
        self.assertIn("SWEP.Primary.Damage is a setting", str(do("check_addon", project=project)["problems"]))
        path = path.replace("shared", "cl_init")
        code = do("read_file", project=project, path=path)
        do("write_file", project=project, path=path, text=code + "\nfunction SWEP:DrawWorldModel()\nend\n")
        self.assertIn("DrawWorldModel is also in look.lua", str(do("check_addon", project=project)["problems"]))
        do("write_file", project=project, path=path, text=code + "\nlocal Old = SWEP.DrawWorldModel\nfunction SWEP:DrawWorldModel()\n\tOld( self )\nend\n")
        self.assertNotIn("DrawWorldModel is also", str(do("check_addon", project=project)["problems"]))

    def test_building_again_keeps_files_that_are_not_ours(self):
        p = new_project()
        do("write_file", project=p, path="lua/autorun/old.lua", text="-- old")
        folder = Path(do("make_addon", project=p)["folder"])
        (folder / "my notes.txt").write_text("mine")
        do("delete_file", project=p, path="lua/autorun/old.lua")
        do("make_addon", project=p)
        self.assertFalse((folder / "lua/autorun/old.lua").exists())
        self.assertTrue((folder / "my notes.txt").exists())

    def test_help(self):
        for page in do("list_help"):
            self.assertGreater(len(do("read_help", page=page["page"])), 200, page)
        self.assertTrue(do("find_function", name="SetWeaponHoldType", game="gmod12")["found"])
        self.assertFalse(do("find_function", name="net.Start", game="gmod12")["found"])
        self.assertTrue(do("search_help", words="umsg"))
        self.assertTrue(do("find_function", name="self:SetPos", game="gmod10")["found"])


@unittest.skipUnless(HAS_HL2, "needs the Half-Life 2 files")
class Looks(unittest.TestCase):
    def test_new_parts_can_be_seen(self):
        for model in ("v_pistol", "v_357", "v_shotgun", "v_rpg"):
            p = new_project()
            do("change_item", project=p, settings={"view_model": f"models/weapons/{model}.mdl"})
            for where, view in (("view", "first"), ("world", "third")):
                empty = do("preview", project=p, view=view, width=320, height=240)
                do("add_part", project=p, type="text", where=where, name="T", settings={"text": "XXXX"})
                self.assertNotEqual(do("preview", project=p, view=view, width=320, height=240), empty, (model, view))

    def test_arrows(self):
        p = new_project()
        do("add_part", project=p, type="model", where="view", name="M")
        self.assertNotEqual(do("preview", project=p, width=320, height=240, arrows="M"), do("preview", project=p, width=320, height=240))
        with self.assertRaisesRegex(StudioError, "There are: M"):
            do("preview", project=p, arrows="m2")

    def test_sounds_and_where_files_come_from(self):
        c = content.Content()
        self.assertTrue(c.has_sound("weapon_pistol.single"))
        self.assertTrue(c.has_sound(")weapons/pistol/pistol_fire2.wav"))
        self.assertFalse(c.has_sound("Weapon_Banana.Single"))
        self.assertIn("Weapon_Pistol.Single", [f["path"] for f in do("find_game_files", kind="sound", search="weapon_pistol")["files"]])
        for file in do("find_game_files", kind="model", search="props_outland")["files"]:
            self.assertIn("may be missing", file["note"], file)

    def test_copying_to_the_other_view_uses_the_hand_there(self):
        p = new_project()
        do("add_part", project=p, type="sprite", where="view", name="G")
        self.assertEqual(do("copy_part", project=p, where="view", name="G", to="world")["part"]["settings"]["bone"], look.RIGHT_HAND)

    def test_game_files_are_only_read(self):
        found = do("find_game_files", kind="model", search="weapons w_pistol")
        self.assertIn("models/weapons/w_pistol.mdl", [f["path"] for f in found["files"]])
        with self.assertRaises(ValueError):
            do("describe_model", model="models/../../../secret.mdl")


class WindowServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server, cls.address = server.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def ask(self, method, path, body=None, secret=True, host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=30)
        headers = {"Host": host or f"127.0.0.1:{self.server.server_port}"}
        if secret:
            headers["X-Studio-Secret"] = self.server.secret if secret is True else secret
        c.request(method, path, None if body is None else json.dumps(body), headers)
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, r.headers, data

    def test_strangers_get_nothing(self):
        call = {"action": "list_projects", "arguments": {}}
        for secret, host in ((False, None), ("wrong", None), (True, "evil.example"), (True, f"evil.example:{self.server.server_port}")):
            self.assertEqual(self.ask("POST", "/api/call", call, secret, host)[0], 403)
            self.assertEqual(self.ask("GET", "/api/revision?project=x", None, secret, host)[0], 403)
        status, headers, _ = self.ask("GET", "/")
        self.assertEqual(status, 200)
        self.assertNotIn("Access-Control-Allow-Origin", headers)
        self.assertNotIn(self.server.secret, self.ask("GET", "/", secret=False)[2].decode())

    def test_who_is_refused_can_read_why(self):
        call = {"action": "list_projects", "arguments": {}, "more": "x" * 4_000_000}
        for _ in range(5):
            self.assertEqual(self.ask("POST", "/api/call", call, "wrong")[0], 403)
        call["more"] *= 2
        status, _, data = self.ask("POST", "/api/call", call)
        self.assertEqual((status, json.loads(data)["error"]), (413, "this request is too large"))

    def test_only_the_window_files_are_served(self):
        for path in ("/../server.py", "/..%2fserver.py", "/vendor/../../config.py", "/C:/Windows/win.ini", "//server.py", "/vendor/three/LICENSE"):
            self.assertEqual(self.ask("GET", path)[0], 404, path)
        for path in ("/", "/app.js", "/style.css", "/vendor/three/three.core.js"):
            self.assertEqual(self.ask("GET", path)[0], 200, path)

    def test_work_and_mistakes(self):
        p = new_project()
        status, _, data = self.ask("POST", "/api/call", {"action": "change_item", "arguments": {"project": p, "settings": {"damage": 5}}})
        self.assertEqual(status, 200, data)
        now = json.loads(self.ask("GET", f"/api/revision?project={p}")[2])
        self.assertEqual(now["last_change"]["by"], "you")
        for body in ({"action": "change_item", "arguments": {"project": p, "settings": {"damage": "x"}}}, {"action": "no_such_thing"}, {"arguments": {}},
                     {"action": "undo", "arguments": {"project": p, "by": "agent"}}, {"action": "undo", "arguments": {"wrong": 1}}):
            status, _, data = self.ask("POST", "/api/call", body)
            self.assertEqual(status, 400, (body, data))
            self.assertTrue(json.loads(data)["error"])
        self.assertEqual(self.ask("GET", "/api/open_folder?folder=" + str(ROOT.parent).replace(" ", "%20").replace("\\", "/"))[0], 400)

    def test_the_page_can_end_the_program(self):
        self.assertEqual(self.ask("POST", "/api/stop", secret=False)[0], 403)
        self.assertFalse(self.server.stop.is_set())
        self.assertEqual(self.ask("POST", "/api/stop")[0], 200)
        self.assertTrue(self.server.stop.wait(5))  # the answer comes first
        studio_window.wait(self.server, True)  # comes back at once
        self.server.stop.clear()

    def test_the_program_ends_when_nobody_uses_the_page(self):
        waits = []

        class Stop:
            def wait(self, seconds):
                waits.append(seconds)
                running.asked = len(waits) < 100  # the page is open for so long, then somebody closes it
                return len(waits) > 9000
        running = types.SimpleNamespace(stop=Stop(), asked=False)
        studio_window.wait(running, False)
        self.assertEqual(sum(waits), 100 + studio_window.ENOUGH_QUIET)
        waits.clear()
        studio_window.wait(running, True)
        self.assertEqual(len(waits), 9001)

    @unittest.skipUnless(sys.platform == "win32", "only Windows shows the window with WebView2")
    def test_without_webview2_the_web_browser_opens(self):
        import winreg
        with mock.patch.object(winreg, "OpenKey", side_effect=FileNotFoundError):
            self.assertFalse(studio_window.has_webview2())
            with mock.patch.object(sys, "argv", ["studio_window.py"]), mock.patch.object(server, "write_agent_file"), mock.patch.object(studio_window, "wait") as wait, \
                    mock.patch.object(sys, "stderr"), mock.patch.object(sys, "stdout"), mock.patch.object(studio_window.webbrowser, "open") as browser:
                studio_window.main()
        wait.call_args[0][0].shutdown()
        wait.call_args[0][0].server_close()
        self.assertRegex(browser.call_args[0][0], r"^http://127\.0\.0\.1:\d+/\?browser#")
        self.assertNotIn("webview", sys.modules)  # just loading it would change a setting of Windows for the old engine
        self.assertIn("WebView2", (HOME / "problems.txt").read_text(encoding="utf-8"))

    def test_what_is_being_done_is_finished_before_the_program_ends(self):
        """Somebody closes the window while a large add-on is imported."""
        begun, go_on, done = threading.Event(), threading.Event(), []

        def slow(*_):
            begun.set()
            go_on.wait(20)
            done.append("import")
            return {}
        with mock.patch.object(server.actions, "run", slow):
            job = threading.Thread(target=self.ask, args=("POST", "/api/call", {"action": "import_addon"}))
            job.start()
            self.assertTrue(begun.wait(20))
            server.finish(self.server, 0.2)  # it does not wait for ever
            self.assertEqual(done, [])
            threading.Timer(0.3, go_on.set).start()
            server.finish(self.server)
            self.assertEqual(done, ["import"])
            job.join()
        server.finish(self.server)

    def test_many_requests_at_once(self):
        p, states = new_project(), []
        jobs = [threading.Thread(target=lambda i=i: states.append(self.ask("POST", "/api/call", {"action": "add_part", "arguments": {
            "project": p, "type": "text", "where": "world", "name": f"P{i}", "settings": {"pos": [i, 0, 0]}}})[0])) for i in range(12)]
        for j in jobs:
            j.start()
        for j in jobs:
            j.join()
        self.assertEqual(states, [200] * 12)
        self.assertEqual(len(do("get_project", project=p)["items"][0]["parts"]["world"]), 12)


if __name__ == "__main__":
    unittest.main()
