"""Does the generated Lua draw everything exactly where the preview shows it? Runs the finished files in the Lua engine of an installed
Garry's Mod, with a stand-in for the game (fake_game.lua). Skipped on computers without the game."""

import json
import math
import subprocess
import sys
import unittest
from pathlib import Path

from common import HAS_HL2, HOME, do, new_project

import game_lua
from studio import content, look, maths, scene
from studio.project import Project

ENGINE = game_lua.find_engine()
HERE = Path(__file__).resolve().parent
HAND = "ValveBiped.Bip01_R_Hand"
GAMES = ("gmod10", "gmod12", "gmod13")


def lua_bones(bones):
    rows = []
    for name, m in bones.items():
        numbers = ", ".join(repr(float(v)) for v in (m[3], m[7], m[11], *maths.to_angles(m)))
        rows.append(f"[{json.dumps(name)}] = {{ {numbers} }}")
    return "{ " + ", ".join(rows) + " }"


def addon_files(project, item_folder):
    """The files of one weapon or entity as Lua functions in the table FILES."""
    folder = Path(do("make_addon", project=project)["folder"]) / item_folder
    return "FILES = {}\n" + "".join(f"FILES[ {json.dumps(p.name)} ] = function()\n{p.read_text(encoding='utf-8')}\nend\n" for p in sorted(folder.glob("*.lua")))


def run_addon(project, item_folder, commands):
    files = f'GAME = "{Project(project).data["game"]}"\n' + addon_files(project, item_folder)
    script = HOME / "run.lua"
    script.write_text(files + (HERE / "fake_game.lua").read_text(encoding="utf-8") + commands + "\nreturn Finish()", encoding="utf-8")
    done = subprocess.run([sys.executable, str(HERE / "game_lua.py"), str(ENGINE), str(script)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    if done.returncode:
        raise AssertionError(done.stderr[-2000:])
    out = []
    for line in done.stdout.strip().splitlines():
        cells = line.split("\t")
        out.append((cells[0], cells[1], [float(c) for c in cells[2:]]))
    return out


@unittest.skipUnless(ENGINE and HAS_HL2, "needs Garry's Mod and Half-Life 2")
class GeneratedCode(unittest.TestCase):
    def same_place(self, drawn, thing):
        x, y, z, p, yaw, r, size = drawn[2]
        got = maths.from_angles(p, yaw, r, (x, y, z))
        for i, (a, b) in enumerate(zip(got, thing["matrix"])):
            if thing["type"] == "sprite" and i % 4 != 3:
                continue  # a sprite always faces the player, only its position counts
            self.assertAlmostEqual(a, b, delta=0.01, msg=f"{thing['key']}: {drawn}")
        wanted = thing["size"][0] if isinstance(thing["size"], list) else thing["size"]
        self.assertAlmostEqual(size, wanted, places=3)

    def weapon(self, game, **settings):
        project = new_project(game)
        for where, bone in (("view", HAND if "_pistol" in settings.get("view_model", "v_pistol") else "v_weapon.Right_Hand"), ("world", HAND)):
            do("add_part", project=project, where=where, type="model", name="Melon", settings={
                "bone": bone, "pos": [8, 3, -6], "angle": [30, 50, -70], "size": [0.3, 0.3, 0.3], "bodygroups": {"0": 0}, "bright": True})
            do("add_part", project=project, where=where, type="sprite", name="Glow", settings={"rel": "Melon", "pos": [5, 1, 2], "size": [6, 4]})
            do("add_part", project=project, where=where, type="text", name="Ammo", settings={"rel": "Glow", "angle": [0, 90, 45], "text": "{clip}/{ammo} {health}"})
        if settings:
            do("change_item", project=project, settings=settings)
        p = Project(project)
        c = content.Content(p.source, game)
        return project, p.item(), c

    def check_weapon(self, game, **settings):
        project, item, c = self.weapon(game, **settings)
        s = item["settings"]
        # first person: hand out the bones the way the engine does, mirrored ones included
        first = scene.build(c, item, "first")
        normal = maths.place(maths.IDENTITY, s["view_pos"], s["view_angle"])
        matrix = maths.multiply(maths.MIRROR_LEFT_RIGHT, normal) if s["view_flip"] else normal
        view_bones = scene._bones(c, s["view_model"], "idle", matrix)
        third = scene.build(c, item, "third")
        player = next(t for t in third["things"] if t["key"] == "player")
        player_bones = scene._bones(c, player["model"], player["pose"], maths.IDENTITY)
        out = run_addon(project, f"lua/weapons/{item['class']}", f"""
SWEP = {{ Primary = {{}}, Secondary = {{}} }}
include( "cl_init.lua" )
PLAYER = MakeEnt( "player", {lua_bones(player_bones)} )
PLAYER.vm = MakeEnt( "view model", {lua_bones(view_bones)} )
local wep = Hold( SWEP, "{item['class']}", PLAYER )
if ( SWEP.PreDrawViewModel ) then assert( !SWEP:PreDrawViewModel( PLAYER.vm ), "the arms would disappear" ) end
SWEP:ViewModelDrawn()
SWEP:DrawWorldModel()
SWEP:DrawWorldModel()
if ( SWEP.GetViewModelPosition ) then
	local p, a = SWEP:GetViewModelPosition( Vector(), Angle() )
	local m = MakeEnt( "view place" ) m:SetPos( p ) m:SetAngles( a ) m:DrawModel()
end
PLAYER.vm:DrawModel() 
wep.valid = false
RunHooks()
""")
        view = [t for t in first["things"] if t.get("part")]
        world = [t for t in third["things"] if t["key"] != "player"]
        self.assertEqual("hands" in [t["key"] for t in first["things"]], look.uses_hands(s["view_model"]) and game == "gmod13")
        drawn = [o for o in out if o[0] != "removed" and o[1] not in ("view place", "view model")]
        if not any(t["key"] == "world model" and "part" not in t for t in world):
            self.assertEqual([o[1] for o in drawn[3:]].count(item["class"]), 0)
        expected = view + world + world
        self.assertEqual(len(drawn), len(expected), drawn)
        for d, thing in zip(drawn, expected):
            if d[1] == item["class"]:  # the game itself puts the normal world model into the hand
                continue
            self.assertEqual(d[0], thing["type"])
            self.same_place(d, thing)
        self.assertEqual([o[1] for o in drawn if o[0] == "text"], ["7/33 88"] * 3)
        moved = [o for o in out if o[1] == "view place"]
        if any(s["view_pos"]) or any(s["view_angle"]):
            got = maths.from_angles(*moved[0][2][3:6], moved[0][2][:3])
            for a, b in zip(got, normal):
                self.assertAlmostEqual(a, b, delta=0.001)
        else:
            self.assertEqual(moved, [])
        self.assertTrue([o for o in out if o[0] == "removed"], "models of a removed weapon must go away")

    def test_normal_weapon(self):
        for game in GAMES:
            with self.subTest(game):
                self.check_weapon(game)

    def test_moved_and_resized_weapon(self):
        for game in GAMES:
            with self.subTest(game):
                self.check_weapon(game, view_pos=[3, -2, 1], view_angle=[10, -20, 30], world_pos=[1, 2, 3], world_angle=[-15, 40, 5], world_size=1.7)

    def test_hidden_models(self):
        for game in GAMES:
            with self.subTest(game):
                self.check_weapon(game, view_show=False, world_show=False)

    def test_the_view_model_comes_back_with_the_next_weapon(self):
        """All weapons share one view model, so a hidden one must not stay hidden."""
        for game in GAMES:
            with self.subTest(game):
                project = new_project(game)
                do("change_item", project=project, settings={"view_show": False})
                out = run_addon(project, "lua/weapons/test_thing", """
SWEP = { Primary = {}, Secondary = {} }
PLAYER = MakeEnt( "player" )
PLAYER.vm = MakeEnt( "view model" )
include( "cl_init.lua" )
Hold( SWEP, "test_thing", PLAYER )
if ( SWEP.PreDrawViewModel ) then SWEP:PreDrawViewModel( PLAYER.vm ) end
SWEP:ViewModelDrawn()
Write( "material", PLAYER.vm.material )
RunHooks()
Write( "material", PLAYER.vm.material )
PLAYER.wep = MakeEnt( "weapon_crowbar" )
RunHooks()
Write( "material", "now " .. PLAYER.vm.material )
""")
                hidden = "engine/occlusionproxy" if game == "gmod13" else "Debug/hsv"
                self.assertEqual([o[1] for o in out], [hidden, hidden, "now"])

    def test_new_looks_after_an_automatic_refresh(self):
        """GMod 13 reads changed files while it runs and only adds the new values to what is there (table.Merge), so old ones must be thrown away."""
        merge = """
local function Copy( t ) local new = {} for k, v in pairs( t ) do new[ k ] = type( v ) == "table" and Copy( v ) or v end return new end
local function Merge( to, from )
	for k, v in pairs( from ) do
		if ( type( v ) == "table" and type( to[ k ] ) == "table" ) then Merge( to[ k ], v ) else to[ k ] = type( v ) == "table" and Copy( v ) or v end
	end
end
"""
        project = new_project("gmod13")
        for kind, name in (("model", "Melon"), ("sprite", "Glow"), ("text", "Old")):
            do("add_part", project=project, where="view", type=kind, name=name, settings={"pos": [5, 0, 0]})
        do("change_part", project=project, where="view", name="Melon", settings={"hide": True, "bodygroups": {"1": 2}})
        do("change_item", project=project, settings={"view_show": False, "view_pos": [1, 2, 3]})
        first = addon_files(project, "lua/weapons/test_thing")
        do("change_part", project=project, where="view", name="Melon", settings={"hide": False, "bodygroups": {}})
        do("change_part", project=project, where="view", name="Glow", settings={"material": "sprites/redglow1"})
        do("remove_part", project=project, where="view", name="Old")
        do("change_item", project=project, settings={"view_show": True, "view_pos": [0, 0, 0]})
        do("write_file", project=project, path="lua/weapons/test_thing/shared.lua", text='include( "settings.lua" )\nfunction SWEP:OnReloaded() Write( "own", "OnReloaded" ) end\n')
        out = run_addon(project, "lua/weapons/test_thing", merge + f"""
local New = FILES
{first}
SWEP = {{ Primary = {{}}, Secondary = {{}} }}
PLAYER = MakeEnt( "player" )
PLAYER.vm = MakeEnt( "view model" )
include( "cl_init.lua" )
local wep = Hold( Copy( SWEP ), "test_thing", PLAYER )
wep.ClassName = "test_thing"
wep:PreDrawViewModel( PLAYER.vm )
wep:ViewModelDrawn()
Write( "first", PLAYER.vm.material )

FILES, SWEP = New, {{ Primary = {{}}, Secondary = {{}} }}
include( "cl_init.lua" )
weapons = {{ Get = function( class ) assert( class == "test_thing" ) return Copy( SWEP ) end }}
Merge( wep, SWEP )
assert( wep.VElements.Melon.hide and wep.PreDrawViewModel, "the game would clean up by itself" )
wep:OnReloaded()
Write( "then", PLAYER.vm.material .. "|" .. tostring( wep.PreDrawViewModel ) .. "|" .. tostring( wep.GetViewModelPosition ) .. "|" .. tostring( wep.VElements.Old ) )
wep:ViewModelDrawn()
""")
        self.assertEqual([o[1] for o in out if o[0] in ("first", "then", "own")], ["engine/occlusionproxy", "OnReloaded", "|nil|nil|nil"])
        after = out[[o[0] for o in out].index("then") + 1:]
        self.assertEqual([(o[0], "redglow" in o[1]) for o in after], [("model", False), ("sprite", True)])

    def test_an_entity_after_an_automatic_refresh(self):
        project = new_project("gmod13", kind="entity", name="Box")
        do("change_item", project=project, settings={"size": 3})
        out = run_addon(project, "lua/entities/box", """
ENT = {}
include( "look.lua" )
local box = AsEntity( ENT, "box" )
box:DrawLook()
scripted_ents = { Get = function() return { DrawLook = function( self ) self:DrawModel() end } end }
box:OnReloaded()
box:DrawLook()
""")
        self.assertEqual([o[2][6] for o in out], [3, 1])

    def test_mirrored_view_model(self):
        path = "models/weapons/v_rif_ak47.mdl"
        if not content.Content().find(path):
            self.skipTest("needs Counter-Strike: Source")
        for game in ("gmod12", "gmod13"):
            with self.subTest(game):
                self.check_weapon(game, view_model=path, view_flip=True, view_pos=[2, 3, -1], view_angle=[5, 15, -25])

    def test_arms_of_gmod13(self):
        path = "models/weapons/c_pistol.mdl"
        if not content.Content().find(path):
            self.skipTest("needs Garry's Mod 13")
        self.check_weapon("gmod13", view_model=path, view_pos=[1, 0, 2])

    def test_world_model_without_hand_bone(self):
        path = "models/weapons/w_rif_ak47.mdl"
        if not content.Content().find(path):
            self.skipTest("needs Counter-Strike: Source")
        self.check_weapon("gmod12", world_model=path, hold_type="ar2")

    def test_everybody_sees_the_number_of_shots(self):
        """The game tells only the holder of a weapon how many shots are left, so settings.lua has to send it."""
        for game in GAMES:
            with self.subTest(game):
                self.check_shots(game)

    def check_shots(self, game):
        project, item, _ = self.weapon(game)
        out = run_addon(project, f"lua/weapons/{item['class']}", f"""
SERVER, CLIENT = true, false
SWEP = {{ Primary = {{}}, Secondary = {{}} }}
OTHER = MakeEnt( "player" )
Hold( SWEP, "{item['class']}", OTHER )
PLAYER = MakeEnt( "player" )
include( "settings.lua" )
RunHooks()
RunHooks()
SERVER, CLIENT = false, true
include( "look.lua" )
OTHER.wep.Clip1 = function() return -1 end
OTHER.GetAmmoCount = function() return 0 end
OTHER.bones = {{ [ "{HAND.lower()}" ] = {{ 0, 0, 0, 0, 0, 0 }} }}
SWEP:DrawWorldModel()
OTHER.wep.bones = OTHER.bones
Hold( SWEP, "", nil )
SWEP:DrawWorldModel()
SWEP.LookText = {{ Ammo = 5 }}
SWEP:DrawWorldModel()
""")
        self.assertEqual([(o[1], o[2]) for o in out if o[0] == "sent"], [("StudioClip", [7]), ("StudioAmmo", [33])], "only changes are sent")
        self.assertEqual([o[1] for o in out if o[0] == "text"], ["7/33 88", "7/33 0", "5"])

    def test_nothing_is_sent_without_a_number_on_the_world_model(self):
        project = new_project("gmod10")
        do("add_part", project=project, where="view", type="text", name="Ammo", settings={"text": "{clip}"})
        folder = Path(do("make_addon", project=project)["folder"])
        self.assertNotIn("SetNetworkedInt", "".join(f.read_text(encoding="utf-8") for f in folder.rglob("settings.lua")))

    def test_shooting(self):
        """The starter code itself: two shots in the magazine, three clicks, one throw."""
        for game in GAMES:
            with self.subTest(game):
                project = new_project(game)
                do("change_item", project=project, settings={"clip_size": 2, "start_ammo": 2, "ammo": "Pistol"})
                out = run_addon(project, "lua/weapons/test_thing", """
SERVER, CLIENT = true, false
SWEP = { Primary = {}, Secondary = {} }
PLAYER = MakeEnt( "player" )
include( "init.lua" )
local wep = Hold( SWEP, "test_thing", PLAYER )
local mt = getmetatable( wep )
CurTime = function() return 5 end
mt.EmitSound = function( _, s ) Write( "sound", s ) end
mt.SetNextPrimaryFire = function( _, t ) Write( "next", "left", t ) end
mt.SetNextSecondaryFire = function( _, t ) Write( "next", "right", t ) end
mt.SendWeaponAnim = function() end
mt.DefaultReload = function() Write( "reload", "yes" ) end
mt.Clip1 = function() return SWEP.shots end
SWEP.shots = 2
SWEP.TakePrimaryAmmo = function( self, n ) self.shots = self.shots - n end
SWEP.CanPrimaryAttack = function( self )		-- as in weapon_base
	if ( self.shots > 0 ) then return true end
	wep:EmitSound( "Weapon_Pistol.Empty" ) wep:SetNextPrimaryFire( CurTime() + 0.2 ) self:Reload() return false
end
SWEP.ShootBullet = function( _, damage, number, cone ) Write( "bullet", "x", damage, number, cone ) end
SWEP.ShootEffects = function() end
local function Hold2( self, kind ) Write( "hold", kind ) end
if ( GAME == "gmod13" ) then SWEP.SetHoldType = Hold2 else SWEP.SetWeaponHoldType = Hold2 end
PLAYER.ViewPunch = function( _, a ) Write( "kick", "x", a.p ) end
PLAYER.GetAimVector = function() return Vector( 1, 0, 0 ) end
PLAYER.GetShootPos = function() return Vector( 0, 0, 64 ) end
PLAYER.EyeAngles = function() return Angle() end
PLAYER.AddCleanup = function( _, kind ) Write( "cleanup", kind ) end
mt.SetModel = function( self, name ) self.name = name end
mt.Spawn = function( self ) Write( "spawn", self.name, self.pos.x, self.pos.y, self.pos.z ) end
mt.GetPhysicsObject = function() return { IsValid = function() return true end, SetVelocity = function( _, v ) Write( "speed", "x", v.x ) end } end
ents = { Create = function( class ) return MakeEnt( class ) end }
undo = { Create = function( name ) Write( "undo", name ) end, AddEntity = function() end, SetPlayer = function() end, Finish = function() end }
SWEP:Initialize()
SWEP:PrimaryAttack() SWEP:PrimaryAttack() SWEP:PrimaryAttack()
SWEP:SecondaryAttack()
""")
                got = [(o[0], o[1]) if o[1] != "x" else o[0] for o in out if o[0] != "next"]
                shot = [("sound", "Weapon_Pistol.Single"), "bullet", "kick"]
                self.assertEqual(got, [("hold", "pistol"), *shot, *shot, ("sound", "Weapon_Pistol.Empty"), ("reload", "yes"), ("sound", "Weapon_Crowbar.Single"),
                                       ("spawn", "models/props_junk/watermelon01.mdl"), "speed", ("undo", "Test Thing"), ("cleanup", "props")])
                self.assertEqual(next(o[2] for o in out if o[0] == "bullet"), [12, 1, 0.01])

    def test_entity(self):
        for game in GAMES:
            with self.subTest(game):
                project = new_project(game, "entity", "Melon Box")
                do("change_item", project=project, settings={"size": 2, "color": [255, 0, 0, 100]})
                do("add_part", project=project, where="entity", type="model", name="Top", settings={"pos": [1, 2, 20], "angle": [20, 30, 40]})
                do("add_part", project=project, where="entity", type="text", name="Label", settings={"rel": "Top", "pos": [0, 0, 5], "text": "Hi"})
                p = Project(project)
                things = scene.build(content.Content(p.source, game), p.item(), "entity")["things"]
                out = run_addon(project, "lua/entities/melon_box", """
ENT = {}
include( "shared.lua" )
include( "look.lua" )
if ( GAME == "gmod13" ) then AsEntity( ENT, "melon_box" ) ENT.Entity = ENT else ENT.Entity = MakeEnt( "melon_box" ) end
ENT.Entity.SetModel = function( self, name ) self.name = name end
ENT:ApplySettings()
ENT:DrawLook()
Write( "strength", ENT.Entity.strength )
""")
                self.assertEqual(out.pop()[:2], ("strength", "100"))
                self.assertEqual(len(out), 3)
                self.assertEqual(out[0][1], "models/props_junk/wood_crate001a.mdl")
                for d, thing in zip(out, things):
                    self.same_place(d, thing)

    def test_own_world_model_is_only_drawn_when_needed(self):
        _, item, c = self.weapon("gmod12")
        self.assertIsNone(look.world_weapon(c, item)[0])
        item["settings"]["world_size"] = 2.0
        self.assertTrue(math.isclose(look.world_weapon(c, item)[0]["settings"]["size"][0], 2.0))


if __name__ == "__main__":
    unittest.main()
