"""Writes the finished add-on folder: your own files plus info.txt (GMod 13: addon.json), settings.lua and look.lua."""

import json
import os
import re
from datetime import date
from pathlib import Path

from . import look
from .config import pieces
from .fields import StudioError
from .project import OTHER_FILES, TEXT_FILES, check_name, is_link, item_folder, on_the_list, real_path, takes_more, write

TEMPLATES = Path(__file__).resolve().parent / "templates"
NOTE = "-- Written by GMod Studio Plus. Changes in this file are lost the next time the add-on is made.\n"


def text(value):
    value = str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
    return f'"{value}"'


def number(value):
    return f"{value:.4f}".rstrip("0").rstrip(".") if isinstance(value, float) else str(value)


def call(name, values):
    return f"{name}( {', '.join(number(v if v else 0) for v in values)} )"


def flag(value):
    return "true" if value else "false"


def _words(code, game):
    """GMod 13 has other words for a few things. The code of this file is written for the old games."""
    if game == "gmod13":
        for old, new in (("self.Weapon", "self"), ("self.Entity", "self"), ("self.Owner", "self:GetOwner()"), ("GetNetworkedInt", "GetNWInt"), ("SetNetworkedInt", "SetNWInt")):
            code = code.replace(old, new)
    return code


def _library(game):
    return (TEMPLATES / ("gmod13/look.lua" if game == "gmod13" else "look.lua")).read_text(encoding="utf-8")


def _lines(pairs):
    width = max(len(name) for name, _ in pairs)
    return "".join(f"{name:<{width}} = {value}\n" for name, value in pairs)


SEND_SHOTS = """
-- The game tells only the player who holds this weapon how many shots are left.
-- This sends the numbers to everybody else, for the text on the world model.
if ( SERVER ) then
	hook.Add( "Think", %s, function()

		for _, ply in pairs( player.GetAll() ) do
			local wep = ply:GetActiveWeapon()
			if ( wep and wep:IsValid() and wep:GetClass() == %s ) then
				local clip, ammo = wep:Clip1(), ply:GetAmmoCount( wep:GetPrimaryAmmoType() )
				if ( wep:GetNetworkedInt( "StudioClip" ) != clip ) then wep:SetNetworkedInt( "StudioClip", clip ) end
				if ( wep:GetNetworkedInt( "StudioAmmo" ) != ammo ) then wep:SetNetworkedInt( "StudioAmmo", ammo ) end
			end
		end

	end )
end
"""


def settings_lua(item, author, game):
    return _words(_settings_lua(item, author, game == "gmod13"), game)


def _settings_lua(item, author, new):
    s, weapon = item["settings"], item["kind"] == "weapon"
    t = "SWEP" if weapon else "ENT"
    common = [(f"{t}.PrintName", text(s["print_name"])), (f"{t}.Author", text(author)), (f"{t}.Contact", '""'), (f"{t}.Purpose", text(s["purpose"])),
              (f"{t}.Instructions", text(s["instructions"])), (f"{t}.Category", text(s["category"])),
              *([(f"{t}.Spawnable", flag(s["spawn"] != "nobody")), (f"{t}.AdminOnly", flag(s["spawn"] == "admins"))] if new else
                [(f"{t}.Spawnable", flag(s["spawn"] == "everyone")), (f"{t}.AdminSpawnable", flag(s["spawn"] != "nobody"))])]
    out = NOTE + "-- Runs on the server and on each player's computer.\n\n"
    if not weapon:
        out += _lines([("ENT.Type", '"anim"'), ("ENT.Base", '"base_gmodentity"')]) + "\n" + _lines(common)
        out += "\n" + _lines([("ENT.Model", text(s["model"]))]) + "\nfunction ENT:ApplySettings()\n\tself.Entity:SetModel( self.Model )\n"
        if s["color"] != [255] * 4:
            colour = call("Color", s["color"])
            out += f"\tself.Entity:SetColor( {colour} )\n" if new else f"\tself.Entity:{call('SetColor', s['color'])}\n"
            if new and s["color"][3] < 255:
                out += "\tself.Entity:SetRenderMode( RENDERMODE_TRANSCOLOR )\t\t-- without this it would not be see-through\n"
        if s["material"]:
            out += f"\tself.Entity:SetMaterial( {text(s['material'])} )\n"
        if s["skin"]:
            out += f"\tself.Entity:SetSkin( {s['skin']} )\n"
        return out + "end\n"
    out += _lines(common) + "\n" + _lines([
        ("SWEP.Slot", s["slot"] - 1), ("SWEP.SlotPos", s["slot_pos"]), ("SWEP.DrawAmmo", flag(s["draw_ammo"])), ("SWEP.DrawCrosshair", flag(s["draw_crosshair"]))])
    out += "\n" + _lines([("SWEP.ViewModel", text(s["view_model"])), ("SWEP.WorldModel", text(s["world_model"])), ("SWEP.ViewModelFOV", number(s["view_fov"])),
                          ("SWEP.ViewModelFlip", flag(s["view_flip"])), ("SWEP.HoldType", text(s["hold_type"])),
                          *([("SWEP.UseHands", flag(look.uses_hands(s["view_model"])))] if new else [])])
    out += "\n" + _lines([("SWEP.Primary.ClipSize", s["clip_size"]), ("SWEP.Primary.DefaultClip", s["start_ammo"]), ("SWEP.Primary.Automatic", flag(s["automatic"])),
                          ("SWEP.Primary.Ammo", text(s["ammo"])), ("SWEP.Primary.Damage", number(s["damage"])), ("SWEP.Primary.NumShots", s["bullets"]),
                          ("SWEP.Primary.Cone", number(s["spread"])), ("SWEP.Primary.Delay", number(s["delay"])), ("SWEP.Primary.Recoil", number(s["recoil"])),
                          ("SWEP.Primary.Sound", f"Sound( {text(s['fire_sound'])} )")])
    out += "\n" + _lines([("SWEP.Secondary.ClipSize", -1), ("SWEP.Secondary.DefaultClip", -1), ("SWEP.Secondary.Automatic", "false"), ("SWEP.Secondary.Ammo", '"none"'),
                                ("SWEP.Secondary.Model", text(s["throw_model"])), ("SWEP.Secondary.Force", number(s["throw_force"])),
                                ("SWEP.Secondary.Delay", number(s["throw_delay"])), ("SWEP.Secondary.Sound", f"Sound( {text(s['throw_sound'])} )")])
    texts = [p["settings"]["text"] for p in item["parts"]["world"] if p["type"] == "text"]
    if any("{clip}" in t or "{ammo}" in t for t in texts):
        out += SEND_SHOTS % (text(f"StudioShots_{item['class']}"), text(item["class"]))
    return out


def _part_lua(part):
    s, kind = part["settings"], part["type"]
    p, y, r = s["angle"]
    values = [("type", text({"model": "Model", "sprite": "Sprite", "text": "Quad"}[kind])), ("bone", text(s["bone"])), ("rel", text(s["rel"])),
              ("pos", call("Vector", s["pos"])), ("angle", call("Angle", (p, y, r))), ("color", call("Color", s["color"]))]
    if kind == "model":
        groups = ", ".join(f"[{k}] = {v}" for k, v in sorted(s["bodygroups"].items(), key=lambda g: int(g[0])))
        values += [("model", text(s["model"])), ("size", call("Vector", s["size"])), ("material", text(s["material"])), ("skin", s["skin"]),
                   ("bodygroup", f"{{ {groups} }}" if groups else "{}"), ("surpresslightning", flag(s["bright"]))]
    elif kind == "sprite":
        w, h = s["size"]
        values += [("sprite", text(s["material"])), ("size", f"{{ x = {number(w)}, y = {number(h)} }}")]
    else:
        values += [("text", text(s["text"])), ("size", number(s["size"]))]
    if s["hide"]:
        values.append(("hide", "true"))
    return f"\t[{text(part['name'])}] = {{ {', '.join(f'{k} = {v}' for k, v in values)} }}"


def _table(name, parts, comment):
    rows = "".join(_part_lua(p) + ",\n" for p in parts)
    # Models first, so that glows and texts are drawn on top of them.
    order = [p["name"] for p in sorted(parts, key=lambda p: p["type"] != "model")]
    return f"-- {comment}\n{name} = {{\n{rows}}}\n", f"{{ {', '.join(text(n) for n in order)} }}" if order else "{}"


def _place(s, prefix):
    return f"{{ pos = {call('Vector', s[prefix + '_pos'])}, angle = {call('Angle', s[prefix + '_angle'])} }}"


# GMod 13 reads changed files while it runs and then only adds the new values to weapons and entities that are there already.
RELOADED = """
-- After the game has read a changed file again: take the new looks and forget the old ones.
local Before = %(t)s.OnReloaded
function %(t)s:OnReloaded()

	local new = %(library)s.Get( self.ClassName )
	for _, key in ipairs( { %(keys)s } ) do self[ key ] = new[ key ] end

	local entry = StudioDrawn and StudioDrawn[ self:EntIndex() ]
	if ( entry and entry.ent == self ) then
		for _, mdl in pairs( entry.models ) do
			if ( IsValid( mdl ) ) then mdl:Remove() end
		end
		StudioDrawn[ self:EntIndex() ] = nil
	end
%(more)s
	if ( Before ) then Before( self ) end

end
"""


def _reloaded(item):
    if item["kind"] == "entity":
        return RELOADED % {"t": "ENT", "library": "scripted_ents", "keys": '"LookParts", "DrawLook"', "more": '\tself:DisableMatrix( "RenderMultiply" )\n'}
    return RELOADED % {"t": "SWEP", "library": "weapons", "more": """
	local ply = LocalPlayer()
	if ( IsValid( ply ) and ply:GetActiveWeapon() == self and IsValid( ply:GetViewModel() ) ) then ply:GetViewModel():SetMaterial( "" ) end
""", "keys": '"VElements", "WElements", "PreDrawViewModel", "ViewModelDrawn", "DrawWorldModel", "GetViewModelPosition"'}


CLEANUP = """
-- Throws away models of weapons and entities that are gone.%s
hook.Add( "Think", %s, function()

	for index, entry in pairs( Drawn ) do
		if ( !entry.ent:IsValid() ) then
			for _, mdl in pairs( entry.models ) do
				if ( mdl:IsValid() ) then mdl:Remove() end
			end
			Drawn[ index ] = nil
		end
	end
%s
end )
"""


def look_lua(content, item, game):
    """The drawing code of one weapon or entity."""
    new = game == "gmod13"
    code = _look_lua(content, item, new) if look.needs_look_code(content, item) else _plain_look(item, new)
    return _words(code + (_reloaded(item) if new else ""), game)


def _look_lua(content, item, new):
    s = item["settings"]
    head = NOTE + "-- Runs on each player's own computer only. The tables and some drawing lines come from the SWEP Construction Kit by Clavus.\n"
    if any(p["type"] == "text" for parts in item["parts"].values() for p in parts):
        head += ('\nsurface.CreateFont( "StudioText", { font = "Arial", size = 48, weight = 700, extended = true } )\n' if new else
                 '\nsurface.CreateFont( "Arial", 48, 700, true, false, "StudioText" )\n')
    library = "\n" + _library("gmod13" if new else "")
    hook = text(f"StudioLook_{item['class']}")
    if item["kind"] == "entity":
        table, order = _table("ENT.LookParts", item["parts"]["entity"], "Parts on the entity")
        flags = " flags " if new else ""  # they tell apart the normal picture and the one for shadows
        body = f"\nfunction ENT:DrawLook({flags})\n\n"
        if s["size"] != 1:
            size = call("Vector", [s["size"]] * 3)
            body += (f"\tSetSize( self, {size} )" if new else f"\tself.Entity:SetModelScale( {size} )") + "\t\t-- only the look, not the physics\n"
        body += f"\tself.Entity:DrawModel({flags})\n" if s["show"] else "\tself:SetupBones()\n" if new else ""
        body += f'\tDrawParts( self, self.Entity, "e", self.LookParts, {order}, self.Entity, false )\n\nend\n'
        return head + "\n" + table + library + body + CLEANUP % ("", hook, "")

    own, _ = look.world_weapon(content, item)
    view_table, view_order = _table("SWEP.VElements", item["parts"]["view"], "Parts on the view model, seen by the player who holds the weapon")
    world_table, world_order = _table("SWEP.WElements", ([own] if own else []) + item["parts"]["world"], "Parts on the world model, seen by everybody else")
    body = "\n" + view_table + "\n" + world_table + library
    hide_code = hide_hook = restore = ""
    if not s["view_show"]:
        # Not fully invisible: the game stops calling ViewModelDrawn for a view model with strength 0.
        body += "\nlocal ViewModelHidden = false\n"
        if new:
            hide_hook = """
-- The view model gets a material that paints nothing. The hands and the parts are drawn as usual.
function SWEP:PreDrawViewModel( vm )
	vm:SetMaterial( "engine/occlusionproxy" )
	ViewModelHidden = vm		-- while watching another player this is that player's view model
end
"""
        else:
            hide_code = '\n\tvm:SetColor( 255, 255, 255, 1 )\n\tvm:SetMaterial( "Debug/hsv" )\n\tViewModelHidden = true\n'
        colour = "" if new else "\t\t\t\tvm:SetColor( 255, 255, 255, 255 )\n"
        which = "ViewModelHidden" if new else "LocalPlayer():GetViewModel()"
        restore = f"""
	-- All weapons share one view model, so show it again when another weapon is in the hand.
	if ( ViewModelHidden ) then
		local wep = LocalPlayer():GetActiveWeapon()
		if ( !wep or !wep:IsValid() or wep:GetClass() != {text(item['class'])} ) then
			local vm = {which}
			if ( vm and vm:IsValid() ) then
{colour}				vm:SetMaterial( "" )
			end
			ViewModelHidden = false
		end
	end
"""
    body += hide_hook + f"""
function SWEP:ViewModelDrawn()

	local ply = self.Owner
	if ( !ply or !ply:IsValid() ) then return end
	local vm = ply:GetViewModel()
	if ( !vm or !vm:IsValid() ) then return end
{hide_code}
	DrawParts( self, self.Weapon, "v", self.VElements, {view_order}, vm, self.ViewModelFlip )

end

function SWEP:DrawWorldModel({" flags " if new else ""})

	-- The player carries the bones. A weapon that lies on the ground uses its own.
	local ent = self.Owner
	if ( !ent or !ent:IsValid() ) then ent = self.Weapon end
"""
    if new and (own or not s["world_show"]):
        body += "\tif ( ent == self ) then self:SetupBones() end\t\t-- the game does this only when it draws the model\n"
    draw = f"self.Weapon:DrawModel({' flags ' if new else ''})"
    if own:
        body += f"""
	-- The part "{look.OWN_WEAPON}" is the moved world model. Without that bone, show the normal one.
	if ( !ent:LookupBone( {text(own['settings']['bone'])} ) ) then {draw} end
"""
    elif s["world_show"]:
        body += f"\n\t{draw}\n"
    body += f'\tDrawParts( self, self.Weapon, "w", self.WElements, {world_order}, ent, false )\n\nend\n'
    body += _view_position(s, "Place( pos, ang, ViewPlace )")
    return head + body + CLEANUP % (" Shows the view model again." if restore else "", hook, restore)


def _view_position(s, expression):
    if not any(s["view_pos"]) and not any(s["view_angle"]):
        return ""
    return f"\nlocal ViewPlace = {_place(s, 'view')}\n\nfunction SWEP:GetViewModelPosition( pos, ang )\n\treturn {expression}\nend\n"


def _plain_look(item, new):
    """No parts and nothing moved in the hand: short code that also runs in the oldest builds."""
    if item["kind"] == "entity":
        flags = " flags " if new else ""
        return NOTE + f"-- Runs on each player's own computer only.\n\nfunction ENT:DrawLook({flags})\n\tself.Entity:DrawModel({flags})\nend\n"
    out = NOTE + "-- Runs on each player's own computer only.\n"
    moved = _view_position(item["settings"], "Place( pos, ang, ViewPlace )")
    if not moved:
        return out + "-- No parts and no moved models, so there is nothing to draw here.\n"
    library = _library("gmod13" if new else "")
    place = re.search(r"-- Move forward.*?\nend\n", library, re.S).group(0)
    return out + "\n" + place + moved


def info_txt(data):
    def value(t):
        return str(t).replace('"', "'").replace("\n", " ")
    i = data["info"]
    today = date.today()
    rows = [("name", data["name"]), ("version", i["version"]), ("up_date", f"{today.day} {today:%B %Y}"), ("author_name", i["author"]),
            ("author_email", ""), ("author_url", ""), ("info", i["description"]), ("override", "0")]
    return '"AddonInfo"\n{\n' + "".join(f'\t"{k}"\t\t"{value(v)}"\n' for k, v in rows) + "}\n"


def addon_json(data):
    """GMod 13 reads this only when an add-on is uploaded to the Workshop. In the addons folder it does no harm."""
    kinds, old = {i["kind"] for i in data["items"]}, data.get("imported", {})
    return json.dumps({"title": data["name"], "type": old.get("type") or ("weapon" if "weapon" in kinds else "entity"), "tags": old.get("tags") or ["fun"],
                       "ignore": ["*.psd", "gmod_studio_plus.json"]}, indent=1, ensure_ascii=False) + "\n"


def left_out(project):
    """Files in source/ that have no place in an add-on, such as programs and drawings."""
    more = takes_more(project.data)
    return [n for n in project.files() if not (n.lower().endswith(TEXT_FILES + OTHER_FILES) or more and on_the_list(n.lower()))]


def size_of(data):
    """The size of a file in the answer of files()."""
    return len(data) if isinstance(data, bytes) else data.stat().st_size


def begins_with(data, file):
    """Does the content data, from the answer of files(), begin with all that is in this file?"""
    with open(file, "rb") as f:
        for piece in pieces(data):
            there = f.read(len(piece))
            if there != piece[:len(there)]:
                return False
            if len(there) < len(piece):
                return True
        return not f.read(1)


def files(project, content):
    """The finished add-on: {name: bytes, or the path of an own file, because an imported add-on can be larger than the memory}.
    All names are in small letters, because the servers of the old games find no others."""
    data = project.data
    if not data["items"] and "imported" not in data:
        raise StudioError("this add-on is still empty, add a weapon or an entity first")
    out, skip = {}, set(left_out(project))
    for name in project.files():
        if name not in skip:
            if name.lower() in out:
                raise StudioError(f"there are two files {name.lower()} that differ only in capital letters")
            out[name.lower()] = project.source / name
    game = data["game"]
    if game == "gmod13":
        out["addon.json"] = addon_json(data).encode("utf-8")
    else:
        out["info.txt"] = info_txt(data).encode("utf-8")
    for item in data["items"]:
        out[f"{item_folder(item)}/settings.lua"] = settings_lua(item, data["info"]["author"], game).encode("utf-8")
        out[f"{item_folder(item)}/look.lua"] = look_lua(content, item, game).encode("utf-8")
    for name in out:
        check_name(name)
    return out


def build(project, new):
    """Write the files (see files()) to built/<game>/<add-on>/ and return that folder. Files of an earlier build that are no longer needed go away."""
    target = project.folder / "built" / project.data["game"] / project.name
    made = target.parent / f"{project.name}.files.txt"  # what the last build wrote, so that nothing else is ever deleted
    for old in made.read_text(encoding="utf-8", errors="replace").splitlines() if made.is_file() else []:
        if old not in new:
            try:
                file = real_path(target, old)
            except StudioError:
                continue  # not a line that this program wrote
            file.unlink(missing_ok=True)
            folder = file.parent
            while folder != target and folder.is_dir() and not any(folder.iterdir()):
                folder.rmdir()
                folder = folder.parent
    for name, data in new.items():
        file = real_path(target, name)
        if not file.is_file() or file.stat().st_size != size_of(data) or not begins_with(data, file):
            write(file, data, safe=False)  # it can always be made again
    write(made, ("\n".join(sorted(new)) + "\n").encode("utf-8"))
    return target


def not_ours(target, names):
    """What else lies in the folder with the finished add-on or next to it. A project from somebody else can bring such files along."""
    ours = {target.parent / n for n in (f"{target.name}.files.txt", *(f"{target.name}/{n}" for n in names))}
    out = []
    for where, folders, found in os.walk(target.parent):
        links = [f for f in folders if is_link(Path(where) / f)]
        folders[:] = [f for f in folders if f not in links]
        out += [Path(where) / f for f in found + links if Path(where) / f not in ours]
    return sorted(p.relative_to(target.parent).as_posix().encode("utf-8", "replace").decode() for p in out)
