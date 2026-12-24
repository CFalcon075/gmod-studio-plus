"""Builds the preview: a list of things with their places. The window (three.js) and render.py draw the same list."""

import math

from . import look, maths, mdl
from .fields import StudioError

PLAYERS = ["models/player/kleiner.mdl", "models/player/police.mdl", "models/player/ct_urban.mdl", "models/humans/group01/male_07.mdl"]
HANDS = "models/weapons/c_arms_citizen.mdl"  # what most player models of GMod 13 use
MIRRORED_FRAME = (1.0, 0.0, 0.0, 0.0, 0.0, -1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0)


def build(content, item, view):
    """view: "first" (your own hands), "third" (a player who holds it) or "entity"."""
    if view not in (("first", "third") if item["kind"] == "weapon" else ("entity",)):
        raise StudioError(f"a {item['kind']} has no {view!r} view")
    scene = {"view": view, "things": [], "notes": []}
    {"first": _first, "third": _third, "entity": _entity}[view](content, item, scene)
    return scene


# How a text must stand to be readable: from your own eyes, from the right side of a player, from the front of an entity.
READABLE = {"first": (0, 0, -1, 0, -1, 0, 0, 0, 0, 1, 0, 0), "third": (1, 0, 0, 0, 0, 0, -1, 0, 0, 1, 0, 0), "entity": (0, 0, 1, 0, 1, 0, 0, 0, 0, 1, 0, 0)}


def start_place(content, item, view, name):
    """(pos, angle) for the new part `name`: upright, easy to see and close to the weapon. A text can be read there."""
    things = {t["key"]: t for t in build(content, item, view)["things"]}
    part, m = things[name], None
    if view == "first":
        x, y, z = 24, -5, -3
    elif view == "third":
        x, y, z = part["frame"][3] + 7, part["frame"][7], part["frame"][11] + 5
    else:
        try:
            m = content.model(item["settings"]["model"])
        except mdl.ModelError:
            pass
        x, y, z = 0, 0, (m.hull[5] * item["settings"]["size"] if m else 20) + 6
    turn = READABLE[view] if part["type"] == "text" else maths.IDENTITY
    pos, angle = maths.unplace(part["frame"], (*turn[:3], x, *turn[4:7], y, *turn[8:11], z))
    return [round(n, 2) + 0.0 for n in pos], [round(n, 1) + 0.0 for n in angle] if part["type"] != "sprite" else [0.0, 0.0, 0.0]


def _model(scene, content, key, path, matrix, pose="first", **more):
    thing = {"key": key, "type": "model", "model": path, "matrix": matrix, "size": [1, 1, 1], "pose": pose, "skin": 0, "bodygroups": {},
             "color": [255, 255, 255, 255], "material": "", "mirrored": False, "bright": False, **more}
    try:
        content.model(path)
    except mdl.ModelError as e:
        thing["missing"] = True
        scene["notes"].append(f"{key}: {e}")
    scene["things"].append(thing)
    return thing


def _bones(content, path, pose, matrix):
    """{bone name in small letters: matrix in the scene}"""
    try:
        m = content.model(path)
        return {b.name.lower(): maths.multiply(matrix, p) for b, p in zip(m.bones, content.pose(path, pose))}
    except mdl.ModelError:
        return {}


def _first(content, item, scene):
    s = item["settings"]
    scene["fov"] = s["view_fov"]
    normal = maths.place(maths.IDENTITY, s["view_pos"], s["view_angle"])
    matrix = maths.multiply(maths.MIRROR_LEFT_RIGHT, normal) if s["view_flip"] else normal
    bones = _bones(content, s["view_model"], "idle", matrix)
    if s["view_flip"]:  # the game hands out mirrored bones; look.lua turns them back into normal ones
        bones = {n: maths.multiply(b, MIRRORED_FRAME) for n, b in bones.items()}
    if s["view_show"]:
        _model(scene, content, "view model", s["view_model"], matrix, "idle", mirrored=s["view_flip"], setting="view", frame=maths.IDENTITY, handle=normal)
    if content.game == "gmod13" and look.uses_hands(s["view_model"]) and content.find(HANDS) and content.find(s["view_model"]):
        _model(scene, content, "hands", HANDS, matrix, f"on:{s['view_model']}", mirrored=s["view_flip"], background=True)
    _parts(content, scene, item["parts"]["view"], bones, normal, s)


def _third(content, item, scene):
    s = item["settings"]
    player = next((p for p in PLAYERS if content.find(p)), None)
    hold = {"smg": "smg1", "normal": "all_01"}.get(s["hold_type"], s["hold_type"])
    if player:
        _model(scene, content, "player", player, maths.IDENTITY, f"hold:{hold}", background=True)
        bones = _bones(content, player, f"hold:{hold}", maths.IDENTITY)
    else:
        scene["notes"].append("No player model found, so only the weapon is shown.")
        bones = {look.RIGHT_HAND.lower(): maths.from_angles(0, 0, 180, (0, 0, 50))}
    bone, base, by_game, _ = look.world_model_base(content, item)
    own, warnings = look.world_weapon(content, item)
    scene["notes"] += warnings
    hand = bones.get(bone.lower()) or bones.get(look.RIGHT_HAND.lower(), maths.IDENTITY)
    if own:
        _parts(content, scene, [own], bones, maths.IDENTITY, s)
        # Dragging it changes world_pos and world_angle, which count from the hand, so the handle sits there.
        scene["things"][-1].update(key="world model", setting="world", part=None, frame=hand,
                                   handle=maths.place(hand, s["world_pos"], s["world_angle"]))
    elif s["world_show"]:
        _model(scene, content, "world model", s["world_model"], maths.multiply(hand, base), setting="world", frame=hand, handle=hand)
    _parts(content, scene, item["parts"]["world"], bones, maths.IDENTITY, s)


def _entity(content, item, scene):
    s = item["settings"]
    if s["show"]:
        _model(scene, content, "entity", s["model"], maths.IDENTITY, size=[s["size"]] * 3, skin=s["skin"], color=s["color"],
               material=s["material"], setting="entity")
    _parts(content, scene, item["parts"]["entity"], _bones(content, s["model"], "first", maths.IDENTITY), maths.IDENTITY, s)


def _parts(content, scene, parts, bones, own_place, settings):
    """Same rules as PartPlace() and PartText() in templates/look.lua. settings are those of the whole weapon or entity."""
    by_name = {p["name"]: p for p in parts}
    places = {}

    def frame_of(part):
        s = part["settings"]
        if s["rel"]:
            return place_of(by_name[s["rel"]]) if s["rel"] in by_name else None
        return bones.get(s["bone"].lower()) if s["bone"] else own_place

    def place_of(part):
        if part["name"] not in places:
            frame = frame_of(part)
            places[part["name"]] = frame and maths.place(frame, part["settings"]["pos"], part["settings"]["angle"])
        return places[part["name"]]

    for part in parts:
        s, name = part["settings"], part["name"]
        matrix = place_of(part)
        if not matrix:
            why = f"it is attached to {s['rel']}, which has no place" if s["rel"] else f"this model has no bone {s['bone']}"
            scene["notes"].append(f"{name} will not be drawn: {why}.")
            continue
        more = {"part": name, "frame": frame_of(part), "hidden": s["hide"]}
        if part["type"] == "model":
            _model(scene, content, name, s["model"], matrix, size=s["size"], skin=s["skin"], bodygroups=s["bodygroups"], color=s["color"],
                   material=s["material"], bright=s["bright"], **more)
        elif part["type"] == "sprite":
            scene["things"].append({"key": name, "type": "sprite", "matrix": matrix, "size": s["size"], "color": s["color"], "material": s["material"], **more})
        else:
            text = s["text"]
            if "clip_size" in settings:  # a full magazine, and the rest of the ammo you start with
                clip = max(settings["clip_size"], 0)
                text = text.replace("{clip}", str(clip)).replace("{ammo}", str(max(settings["start_ammo"] - clip, 0))).replace("{health}", "100")
            scene["things"].append({"key": name, "type": "text", "matrix": matrix, "size": s["size"], "color": s["color"], "text": text, **more})


def vertical_fov(fov):
    """The game counts the view across a 4:3 screen; cameras in 3D libraries want it from top to bottom."""
    return math.degrees(2 * math.atan(math.tan(math.radians(fov) / 2) * 0.75))
