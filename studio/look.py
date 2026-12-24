"""What an item looks like in the game: the one place that both the preview and the finished Lua files take their numbers from."""

from . import content as content_module
from . import maths, mdl

RIGHT_HAND = "ValveBiped.Bip01_R_Hand"
PLAYER_BONES = [f"ValveBiped.{n}" for n in (
    "Bip01_R_Hand Bip01_L_Hand Bip01_Head1 Bip01_Neck1 Bip01_Spine4 Bip01_Spine2 Bip01_Spine1 Bip01_Spine Bip01_Pelvis "
    "Bip01_R_Clavicle Bip01_R_UpperArm Bip01_R_Forearm Bip01_L_Clavicle Bip01_L_UpperArm Bip01_L_Forearm "
    "Bip01_R_Thigh Bip01_R_Calf Bip01_R_Foot Bip01_R_Toe0 Bip01_L_Thigh Bip01_L_Calf Bip01_L_Foot Bip01_L_Toe0").split()]
_PLAYER_BONES_LOWER = {b.lower() for b in PLAYER_BONES} | {"valvebiped.anim_attachment_rh", "valvebiped.anim_attachment_lh"}
OWN_WEAPON = "_weapon"  # name of the extra part that stands for a moved or resized world model


def uses_hands(view_model):
    """GMod 13 puts the player's own arms on view models named c_..., which have none themselves."""
    return view_model.split("/")[-1].startswith("c_")


def world_model_base(content, item):
    """(bone, matrix from the bone to the model, does the game place it by itself, warning)."""
    path = item["settings"]["world_model"]
    try:
        bone, base = content_module.hand_offset(content, path, _PLAYER_BONES_LOWER)
    except mdl.ModelError as e:
        return RIGHT_HAND, maths.IDENTITY, True, f"World model: {e}"
    if bone:
        return bone, base, True, ""
    # Pointing forward out of the hand: a guess that the person can change with "Move" and "Turn".
    return RIGHT_HAND, maths.from_angles(0, 0, 180), False, (
        f"{path} has no hand bone, so the game does not know where to hold it. The add-on draws it itself. Move and turn the world model until it sits in the hand (world_pos, world_angle).")


def world_weapon(content, item):
    """(part or None, warnings). The part draws the world model itself when it is moved, turned or resized."""
    s = item["settings"]
    bone, base, by_game, warning = world_model_base(content, item)
    warnings = [warning] if warning else []
    moved = any(s["world_pos"]) or any(s["world_angle"]) or s["world_size"] != 1
    if not s["world_show"] or (by_game and not moved):
        return None, warnings
    size = s["world_size"]
    grown = (*base[:3], base[3] * size, *base[4:7], base[7] * size, *base[8:11], base[11] * size)  # grows out of the hand
    pos, angle = maths.unplace(maths.IDENTITY, maths.multiply(maths.place(maths.IDENTITY, s["world_pos"], s["world_angle"]), grown))
    return {"name": OWN_WEAPON, "type": "model", "settings": {
        "bone": bone, "rel": "", "pos": list(pos), "angle": list(angle), "color": [255, 255, 255, 255], "hide": False, "model": s["world_model"],
        "size": [size] * 3, "material": "", "skin": 0, "bodygroups": {}, "bright": False}}, warnings


def needs_look_code(content, item):
    """True if the add-on must draw something itself. In GMod 10 that needs build v28 or later."""
    s = item["settings"]
    if any(item["parts"].values()):
        return True
    if item["kind"] == "entity":
        return s["size"] != 1 or not s["show"]
    return not s["view_show"] or not s["world_show"] or world_weapon(content, item)[0] is not None
