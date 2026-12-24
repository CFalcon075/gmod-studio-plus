"""The first Lua files of a new weapon or entity, made from the templates of the old GMod kit.

The settings move out of the kit's files into settings.lua, which this program writes, so that they can be changed in the window.
What is left is ordinary code that the person or the agent may change freely.
"""

import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE / "kit"
HINT = "-- settings.lua (settings) and look.lua (looks) are written by GMod Studio Plus. Put your own code in this file.\n"


def _swap(text, *pairs):
    for old, new in pairs:
        if text.count(old) != 1:
            raise RuntimeError(f"the kit's template changed: expected once {old!r}. Adjust starter.py.")
        text = text.replace(old, new)
    return text


def _without_settings(text, table):
    text = re.sub(rf"^(-- For an admin-only[^\n]*\n)?{table}\.[\w.]+[ \t]*=[^\n]*(\n|\Z)", "", text, flags=re.M)
    return re.sub(r"\n{3,}", "\n\n", text)


def files(kind, game, class_name):
    """{"init.lua": text, "cl_init.lua": text, "shared.lua": text}"""
    if game == "gmod13":  # the kit is only about old versions, so these files are our own
        return {n: (HERE / "templates" / game / kind / n).read_text(encoding="utf-8") for n in ("init.lua", "cl_init.lua", "shared.lua")}
    template = "weapons/template_weapon" if kind == "weapon" else "entities/template_entity"
    folder = KIT / "templates" / f"{game}_template" / "lua" / template
    init, client, shared = ((folder / n).read_text(encoding="utf-8").replace("\r\n", "\n") for n in ("init.lua", "cl_init.lua", "shared.lua"))
    init = _swap(init, ('AddCSLuaFile( "shared.lua" )\n', 'AddCSLuaFile( "shared.lua" )\nAddCSLuaFile( "settings.lua" )\nAddCSLuaFile( "look.lua" )\n'))
    client = _swap(client, ('include( "shared.lua" )\n', 'include( "shared.lua" )\ninclude( "look.lua" )\n'))
    first, rest = shared.split("\n", 1)
    shared = f'{first}\n{HINT}include( "settings.lua" )\n\n{rest.strip()}'
    out = {"init.lua": init, "cl_init.lua": client, "shared.lua": shared}
    return _weapon(out) if kind == "weapon" else _entity(out, class_name)


def _weapon(out):
    shared = _without_settings(out["shared.lua"], "SWEP")
    out["cl_init.lua"] = _without_settings(out["cl_init.lua"], "SWEP").rstrip() + "\n"
    out["shared.lua"] = _swap(
        shared,
        ('local ShootSound = Sound( "Weapon_Pistol.Single" )\nlocal ThrowSound = Sound( "Weapon_Crowbar.Single" )\n\n', ""),
        ('SetWeaponHoldType( "pistol" )', "SetWeaponHoldType( self.HoldType )"),
        ("function SWEP:Reload()\nend", "function SWEP:Reload()\n\tif ( self.Primary.ClipSize > 0 ) then\n\t\tself.Weapon:DefaultReload( ACT_VM_RELOAD )\n\tend\nend"),
        ("function SWEP:PrimaryAttack()\n\n\tself.Weapon:SetNextPrimaryFire( CurTime() + 0.2 )\n\tself.Weapon:EmitSound( ShootSound )\n",
         "function SWEP:PrimaryAttack()\n\n\tself.Weapon:SetNextPrimaryFire( CurTime() + self.Primary.Delay )\n\n"
         "\t-- Only weapons with a magazine use up ammo.\n\tif ( self.Primary.ClipSize > 0 ) then\n"
         "\t\tif ( self.Weapon:Clip1() <= 0 ) then\n\t\t\tself.Weapon:EmitSound( \"Weapon_Pistol.Empty\" )\n\t\t\tself:Reload()\n\t\t\treturn\n\t\tend\n"
         "\t\tself:TakePrimaryAmmo( 1 )\n\tend\n\n"
         "\tself.Weapon:EmitSound( self.Primary.Sound )\n"),
        ("self:ShootBullet( 12, 1, 0.01 )", "self:ShootBullet( self.Primary.Damage, self.Primary.NumShots, self.Primary.Cone )"),
        ("Angle( -1, 0, 0 )", "Angle( -self.Primary.Recoil, 0, 0 )"),
        ("function SWEP:SecondaryAttack()\n\n\tself.Weapon:SetNextSecondaryFire( CurTime() + 0.8 )\n\tself.Weapon:EmitSound( ThrowSound )\n",
         'function SWEP:SecondaryAttack()\n\n\t-- "Right click throws" in the settings. Empty = nothing happens.\n\tif ( self.Secondary.Model == "" ) then return end\n\n'
         "\tself.Weapon:SetNextSecondaryFire( CurTime() + self.Secondary.Delay )\n\tself.Weapon:EmitSound( self.Secondary.Sound )\n"),
        ('melon:SetModel( "models/props_junk/watermelon01.mdl" )', "melon:SetModel( self.Secondary.Model )"),
        ("aim * 1200", "aim * self.Secondary.Force"),
        ('undo.Create( "Melon" )', "undo.Create( self.PrintName )"),
    ).replace("melon", "prop")
    return out


def _entity(out, class_name):
    out["shared.lua"] = _without_settings(out["shared.lua"], "ENT")
    model = 'SetModel( "models/props_junk/wood_crate001a.mdl" )'
    out["init.lua"] = _swap(out["init.lua"], ('ents.Create( "template_entity" )', f'ents.Create( "{class_name}" )'),
                            (f"\tself.Entity:{model}\n" if f"self.Entity:{model}" in out["init.lua"] else f"\tself:{model}\n",
                             "\tself:ApplySettings()\t\t-- model, colour, material and skin from settings.lua\n"))
    draw = "\tself.Entity:DrawModel()\n" if "self.Entity:DrawModel()" in out["cl_init.lua"] else "\tself:DrawModel()\n"
    out["cl_init.lua"] = _swap(out["cl_init.lua"], (draw, "\tself:DrawLook()\t\t-- the model and the attached parts, from look.lua\n"))
    return out
