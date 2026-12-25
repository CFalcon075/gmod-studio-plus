"""Every setting of a weapon, an entity and a part: its name, kind, normal value and a plain explanation.
The window builds its forms from this list, the AI tools show it, and check() refuses wrong values."""

import math
from collections import namedtuple


class StudioError(ValueError):
    """Something the person or the AI agent can put right. The text is shown to them as it is."""


Field = namedtuple("Field", "kind default label help group options", defaults=(None,))
GAMES = {"gmod10": "GMod 10", "gmod12": "GMod 12", "gmod13": "GMod 13"}
WORKSHOP_TYPES = ("weapon", "entity", "tool", "effects", "npc", "vehicle", "model", "map", "gamemode", "servercontent")  # the only words that the Workshop knows
WORKSHOP_TAGS = ("fun", "roleplay", "scenic", "movie", "realism", "cartoon", "water", "comic", "build")
HOLD_TYPES = ["pistol", "smg", "ar2", "shotgun", "rpg", "grenade", "melee", "physgun", "crossbow", "slam", "normal",
              "fist", "knife", "melee2", "passive", "duel", "camera", "magic", "revolver"]
AMMO = ["none", "Pistol", "SMG1", "SMG1_Grenade", "AR2", "AR2AltFire", "Buckshot", "357", "XBowBolt", "RPG_Round", "Grenade", "slam"]
SPAWN = {"everyone": "Everyone can spawn it", "admins": "Only admins can spawn it", "nobody": "Hidden, only scripts can create it"}

_common = {
    "print_name": Field("text", "", "Name in the game", "The name players see.", "General"),
    "category": Field("text", "GMod Studio Plus", "Spawn menu category", "Heading in the spawn menu.", "General"),
    "purpose": Field("text", "", "Purpose", "One line: what is it for?", "General"),
    "instructions": Field("text", "", "Instructions", "One line: how is it used?", "General"),
    "spawn": Field("choice", "everyone", "Who can spawn it", "Shows it in the spawn menu for everyone, for admins or not at all.", "General", list(SPAWN)),
}

WEAPON = {
    **_common,
    "view_model": Field("model", "models/weapons/v_pistol.mdl", "View model", "The model you see in your own hands (v_...mdl).", "View model"),
    "view_show": Field("bool", True, "Show the view model", "Switch off to show only the attached parts.", "View model"),
    "view_fov": Field("number", 62.0, "View FOV", "How wide the view model is drawn. Higher = smaller and further away.", "View model", (10, 140)),
    "view_flip": Field("bool", False, "Mirror left and right", "Counter-Strike view models are left-handed and need this.", "View model"),
    "view_pos": Field("vector", [0.0, 0.0, 0.0], "Move (forward, right, up)", "Moves the view model away from its normal place.", "View model", (-500, 500)),
    "view_angle": Field("angle", [0.0, 0.0, 0.0], "Turn (up/down, left/right, roll)", "Turns the view model, in degrees.", "View model"),
    "world_model": Field("model", "models/weapons/w_pistol.mdl", "World model", "The model other players see (w_...mdl).", "World model"),
    "world_show": Field("bool", True, "Show the world model", "Switch off to show only the attached parts.", "World model"),
    "world_pos": Field("vector", [0.0, 0.0, 0.0], "Move (forward, right, up)", "Moves the world model in the hand, seen from the hand.", "World model", (-500, 500)),
    "world_angle": Field("angle", [0.0, 0.0, 0.0], "Turn (up/down, left/right, roll)", "Turns the world model around the hand, in degrees.", "World model"),
    "world_size": Field("number", 1.0, "Size", "1 = normal, 2 = twice as big. Only the look, not the physics.", "World model", (0.01, 50)),
    "hold_type": Field("choice", "pistol", "How the player holds it", "The pose of the arms. camera, magic and revolver exist only in GMod 13.", "World model", HOLD_TYPES),
    "slot": Field("integer", 2, "Weapon slot", "Number key that selects it, 1 to 6.", "Handling", (1, 6)),
    "slot_pos": Field("integer", 5, "Place in the slot", "Order inside the slot.", "Handling", (0, 100)),
    "draw_ammo": Field("bool", False, "Show the ammo counter", "", "Handling"),
    "draw_crosshair": Field("bool", True, "Show the crosshair", "", "Handling"),
    "ammo": Field("choice", "none", "Ammo type", "Which ammo the weapon uses. none = endless.", "Left click", AMMO),
    "clip_size": Field("integer", -1, "Shots in the magazine", "-1 = no magazine, endless shots.", "Left click", (-1, 9999)),
    "start_ammo": Field("integer", -1, "Ammo you start with", "-1 = none needed. Includes the full magazine.", "Left click", (-1, 9999)),
    "automatic": Field("bool", False, "Keeps firing while held", "", "Left click"),
    "damage": Field("number", 12.0, "Damage of a bullet", "A normal player has 100 health.", "Left click", (0, 100000)),
    "bullets": Field("integer", 1, "Bullets in a shot", "Around 8 for a shotgun.", "Left click", (1, 100)),
    "spread": Field("number", 0.01, "Spread", "0 = perfectly straight, 0.1 = shotgun.", "Left click", (0, 2)),
    "delay": Field("number", 0.2, "Seconds between shots", "", "Left click", (0.01, 60)),
    "recoil": Field("number", 1.0, "Kick of the view", "Degrees the view jumps up at each shot.", "Left click", (0, 90)),
    "fire_sound": Field("sound", "Weapon_Pistol.Single", "Shot sound", "A sound name or a file such as weapons/pistol/pistol_fire2.wav.", "Left click"),
    "throw_model": Field("text", "models/props_junk/watermelon01.mdl", "Right click throws", "A model to throw. Empty = right click does nothing.", "Right click"),
    "throw_force": Field("number", 1200.0, "Throwing speed", "", "Right click", (0, 100000)),
    "throw_delay": Field("number", 0.8, "Seconds between throws", "", "Right click", (0.05, 60)),
    "throw_sound": Field("sound", "Weapon_Crowbar.Single", "Throwing sound", "", "Right click"),
}

ENTITY = {
    **_common,
    "model": Field("model", "models/props_junk/wood_crate001a.mdl", "Model", "What it looks like and what it collides as.", "Look"),
    "show": Field("bool", True, "Show the model", "Switch off to show only the attached parts.", "Look"),
    "size": Field("number", 1.0, "Size", "1 = normal. Only the look: it still collides at its normal size.", "Look", (0.01, 50)),
    "color": Field("color", [255, 255, 255, 255], "Colour", "Red, green, blue and strength, each 0 to 255.", "Look"),
    "material": Field("material", "", "Material instead of its own", "Empty = the model's own look.", "Look"),
    "skin": Field("integer", 0, "Skin number", "", "Look", (0, 63)),
}

_part = {
    "bone": Field("text", "", "Attached to bone", "The bone it follows. Empty = the model itself.", "Place"),
    "rel": Field("text", "", "Attached to part", "Name of another part it follows instead of a bone.", "Place"),
    "pos": Field("vector", [0.0, 0.0, 0.0], "Move (forward, right, up)", "Seen from the bone, not from the player.", "Place", (-5000, 5000)),
    "angle": Field("angle", [0.0, 0.0, 0.0], "Turn (up/down, left/right, roll)", "In degrees.", "Place"),
    "color": Field("color", [255, 255, 255, 255], "Colour", "Red, green, blue and strength, each 0 to 255.", "Look"),
    "hide": Field("bool", False, "Hidden", "Stays in the add-on, but your code must show it.", "Look"),
}
PARTS = {
    "model": {
        **_part,
        "model": Field("model", "models/props_junk/watermelon01.mdl", "Model", "", "Look"),
        "size": Field("vector", [1.0, 1.0, 1.0], "Size (forward, left, up)", "1 = normal.", "Place", (0.001, 100)),
        "material": Field("material", "", "Material instead of its own", "Empty = the model's own look.", "Look"),
        "skin": Field("integer", 0, "Skin number", "", "Look", (0, 63)),
        "bodygroups": Field("bodygroups", {}, "Body groups", "Number of the group and the choice in it, such as {\"1\": 2}.", "Look"),
        "bright": Field("bool", False, "Bright in the dark", "Ignores the light of the map.", "Look"),
    },
    "sprite": {
        **_part,
        "material": Field("material", "sprites/light_glow02_add", "Sprite", "A flat picture that always faces you, good for glows.", "Look"),
        "size": Field("pair", [8.0, 8.0], "Size (width, height)", "", "Place", (0.01, 5000)),
    },
    "text": {
        **_part,
        "text": Field("text", "Text", "Text", "On a weapon {clip} becomes the shots in the magazine, {ammo} the other shots and {health} the health of the player.", "Look"),
        "size": Field("number", 0.1, "Size", "Width of one screen point. 0.1 makes letters about 5 units high.", "Place", (0.001, 100)),
    },
}
ITEMS = {"weapon": WEAPON, "entity": ENTITY}
PLACES = {"weapon": ("view", "world"), "entity": ("entity",)}


def defaults(fields):
    return {name: (list(f.default) if isinstance(f.default, list) else dict(f.default) if isinstance(f.default, dict) else f.default)
            for name, f in fields.items()}


def _number(value, field, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise StudioError(f"{name} must be a number, not {value!r}")
    low, high = field.options or (-math.inf, math.inf)
    if not low <= value <= high:
        raise StudioError(f"{name} must be between {low} and {high}, not {value}")
    return round(float(value), 4)


def _numbers(value, count, field, name, words):
    if not isinstance(value, (list, tuple)) or len(value) != count:
        raise StudioError(f"{name} must be a list of {count} numbers ({words}), not {value!r}")
    return [_number(v, field, name) for v in value]


def whole(text, name):
    """Return the text, unless a part of a character is missing in it. Nobody could save or send such a text."""
    try:
        text.encode("utf-8")
    except UnicodeError:
        raise StudioError(f"{name} has a broken character in it, for example half an emoji") from None
    return text


def check(fields, name, value):
    """Return the value in its clean form, or raise StudioError."""
    if name not in fields:
        raise StudioError(f"unknown setting {name!r}. Known settings: {', '.join(fields)}")
    f = fields[name]
    if f.kind in ("text", "model", "material", "sound"):
        if not isinstance(value, str):
            raise StudioError(f"{name} must be text, not {value!r}")
        value = whole(" ".join(value.split()), name)
        if len(value) > 300:
            raise StudioError(f"{name} is too long")
        if f.kind in ("model", "material") or name == "throw_model":
            value = value.replace("\\", "/").lower()
            if f.kind == "material":
                value = value.removeprefix("materials/").removesuffix(".vmt")
            if (f.kind == "model" and f.default and not value) or ".." in value.split("/") or ":" in value:
                raise StudioError(f"{name} must be a path inside the game such as {f.default or 'models/debug/debugwhite'}")
            if value and (f.kind == "model" or name == "throw_model") and not (value.startswith("models/") and value.endswith(".mdl")):
                raise StudioError(f"{name} must look like models/...mdl, not {value!r}")
        return value
    if f.kind == "bool":
        if not isinstance(value, bool):
            raise StudioError(f"{name} must be true or false, not {value!r}")
        return value
    if f.kind == "choice":
        if value not in f.options:
            raise StudioError(f"{name} must be one of: {', '.join(f.options)}. Not {value!r}")
        return value
    if f.kind == "number":
        return _number(value, f, name)
    if f.kind == "integer":
        value = _number(value, f, name)
        if value != int(value):
            raise StudioError(f"{name} must be a whole number, not {value}")
        return int(value)
    if f.kind == "vector":
        return _numbers(value, 3, f, name, f.label)
    if f.kind == "angle":
        return [round((v + 180) % 360 - 180, 4) if abs(v) > 180 else v for v in _numbers(value, 3, f, name, f.label)]
    if f.kind == "pair":
        return _numbers(value, 2, f, name, f.label)
    if f.kind == "color":
        numbers = _numbers(list(value) + [255] if isinstance(value, (list, tuple)) and len(value) == 3 else value, 4, f, name, "red, green, blue, strength")
        if any(not 0 <= v <= 255 for v in numbers):
            raise StudioError(f"{name}: each number must be between 0 and 255")
        return [int(v) for v in numbers]
    if f.kind == "bodygroups":
        if not isinstance(value, dict) or any(not str(k).isdigit() or isinstance(v, bool) or not isinstance(v, int) or v < 0 for k, v in value.items()):
            raise StudioError(f'{name} must look like {{"1": 2}}: group number and choice')
        return {str(int(k)): v for k, v in value.items()}
    raise AssertionError(f.kind)


def describe(fields):
    """The list in a form that can be sent to the window or to an agent."""
    return {name: {k: v for k, v in f._asdict().items() if v not in (None, "")} for name, f in fields.items()}
