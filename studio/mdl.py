"""Reads Source models (.mdl + .vvd + .vtx), versions 44 to 49: shape, bones, skins and the first frame of an animation."""

import array
import base64
import math
import struct

from . import maths

ENTRY_POSITION, ENTRY_ROTATION, CURVE_POSITION, CURVE_ROTATION, DIFFERENCE, ENTRY_ROTATION_64 = 1, 2, 4, 8, 16, 32
SEQUENCE_DIFFERENCE = 0x0004


MOST_VERTICES = 300_000
FAR = 1e9  # no number in a real model is larger


class ModelError(ValueError):
    pass


class Tables:
    """Finds the tables in a file. A damaged or hostile file can claim any number of entries, so each number is compared with the length of the file,
    and all of them together with a limit. Raises ValueError."""

    def __init__(self, data, limit):
        self.data, self.left = data, limit

    def rows(self, first, count, size):
        """Where each entry starts."""
        self.count(count)
        if count and not 0 <= first <= len(self.data) - count * size:
            raise ValueError(f"a table with {count} entries does not fit")
        return range(first, first + count * size, size)

    def count(self, number):
        self.left -= number
        if number < 0 or self.left < 0:
            raise ValueError(f"{number} entries are impossible")


class Bone:
    __slots__ = ("name", "parent", "pos", "quat", "rot", "pos_scale", "rot_scale", "pose_to_bone")


class Sequence:
    __slots__ = ("name", "activity", "anim", "flags", "layers")


class Mdl:
    def __init__(self, data):
        if len(data) < 408 or data[:4] != b"IDST":
            raise ModelError("not a Source model")
        self.data = data
        self._rows = Tables(data, 1_000_000).rows
        self.version = self._i(4)
        if not 44 <= self.version <= 49:
            raise ModelError(f"model version {self.version} is not supported, only 44 to 49")
        self.checksum = self._i(8)
        self.name = data[12:76].split(b"\0")[0].decode("latin-1")
        self.hull = _real(struct.unpack_from("<6f", data, 104))
        self._bones()
        self._materials()
        self.sequences = [self._sequence(o) for o in self._table(188, 212)]
        self.includes = [self._text(o + self._i(o + 4)) for o in self._table(336, 8)]
        self.attachments = [self._text(o + self._i(o)) for o in self._table(240, 92)]
        self.body = []
        for o in self._table(232, 16):
            models = []
            for m in self._rows(o + self._i(o + 12), self._i(o + 4), 148):
                meshes = [struct.unpack_from("<4i", data, mesh) for mesh in self._rows(m + self._i(m + 76), self._i(m + 72), 116)]
                models.append({"name": data[m:m + 64].split(b"\0")[0].decode("latin-1"), "first": self._i(m + 84) // 48,
                               "meshes": [(material, first) for material, _, _, first in meshes]})
            self.body.append({"name": self._text(o + self._i(o)), "models": models})

    # ---- small helpers

    def _i(self, o):
        return struct.unpack_from("<i", self.data, o)[0]

    def _text(self, o):
        return self.data[o:self.data.index(b"\0", o, o + 1000)].decode("latin-1")

    def _table(self, o, size):
        count, first = struct.unpack_from("<ii", self.data, o)
        return self._rows(first, count, size)

    # ---- parts of the file

    def _bones(self):
        self.bones = []
        for o in self._table(156, 216):
            b = Bone()
            b.name = self._text(o + self._i(o))
            b.parent = self._i(o + 4)
            if b.parent >= len(self.bones):
                raise ValueError("a bone comes before its parent")
            v = _real(struct.unpack_from("<28f", self.data, o + 32))
            b.pos, b.quat, b.rot, b.pos_scale, b.rot_scale, b.pose_to_bone = v[0:3], v[3:7], v[7:10], v[10:13], v[13:16], v[16:28]
            self.bones.append(b)
        self.bone_index = {b.name.lower(): i for i, b in enumerate(self.bones)}

    def _materials(self):
        self.textures = [self._text(o + self._i(o)) for o in self._table(204, 64)]
        self.texture_folders = [self._text(self._i(o)) for o in self._table(212, 4)]
        columns, families, first = struct.unpack_from("<3i", self.data, 220)
        self.skins = [struct.unpack_from(f"<{columns}h", self.data, o) for o in self._rows(first, families, columns * 2)] if columns > 0 else []

    def _sequence(self, o):
        s = Sequence()
        s.name, s.activity, s.flags = self._text(o + self._i(o + 4)), self._text(o + self._i(o + 8)), self._i(o + 12)
        s.anim, = struct.unpack_from("<h", self.data, o + self._i(o + 60))
        s.layers = [struct.unpack_from("<h", self.data, layer)[0] for layer in self._rows(o + self._i(o + 152), self._i(o + 148), 24)]
        return s

    def find_sequence(self, *names):
        """The first sequence whose name or activity is one of `names`, or None."""
        for name in names:
            for s in self.sequences:
                if name.lower() in (s.name.lower(), s.activity.lower()):
                    return s
        return None

    # ---- animation

    def first_frame(self, sequence, ani=None):
        """{bone number: (quaternion, position)} for frame 0. `ani` is the content of the .ani file, if the model has one."""
        o = self._i(184) + sequence.anim * 100
        difference = bool(self._i(o + 12) & SEQUENCE_DIFFERENCE)
        block, start = struct.unpack_from("<ii", self.data, o + 52)
        section_table, section_frames = struct.unpack_from("<ii", self.data, o + 80)
        if section_frames > 0:
            block, start = struct.unpack_from("<ii", self.data, o + section_table)
        if block == 0:
            data, at = self.data, o + start
        elif ani:
            first, = struct.unpack_from("<i", self.data, self._i(356) + block * 8)
            data, at = ani, first + start
        else:
            return {}
        out = {}
        for _ in range(len(self.bones)):
            number, flags, next_one = struct.unpack_from("<BBh", data, at)
            if number >= len(self.bones):
                break
            out[number] = self._bone_frame(self.bones[number], data, at + 4, flags, difference)
            if not next_one:
                break
            at += next_one
        return out

    @staticmethod
    def _bone_frame(bone, data, o, flags, difference):
        base_quat = (0.0, 0.0, 0.0, 1.0) if difference else bone.quat
        quat, pos = base_quat, (0.0, 0.0, 0.0) if difference else bone.pos
        entry = o
        if flags & ENTRY_ROTATION:
            x, y, z = struct.unpack_from("<3H", data, entry)
            quat = _unit((x - 32768) / 32768, (y - 32768) / 32768, ((z & 0x7FFF) - 16384) / 16384, z >> 15)
            entry += 6
        if flags & ENTRY_ROTATION_64:
            v, = struct.unpack_from("<Q", data, entry)
            quat = _unit(*(((v >> s & 0x1FFFFF) - 1048576) / 1048576.5 for s in (0, 21, 42)), v >> 63)
            entry += 8
        if flags & ENTRY_POSITION:
            pos = struct.unpack_from("<3e", data, entry)
        relative = bool(flags & DIFFERENCE)
        if flags & CURVE_ROTATION:
            r = [_curve_start(data, o, i) * bone.rot_scale[i] + (0 if relative else bone.rot[i]) for i in range(3)]
            quat = maths.euler_to_quaternion(*r)
        if flags & CURVE_POSITION:
            p = o + (6 if flags & CURVE_ROTATION else 0)
            pos = tuple(_curve_start(data, p, i) * bone.pos_scale[i] + (0 if relative else bone.pos[i]) for i in range(3))
        return quat, pos

    def pose(self, frame=None):
        """Where every bone is, as matrices. Bones that `frame` does not name keep their normal place."""
        out = []
        for i, b in enumerate(self.bones):
            quat, pos = (frame or {}).get(i, (b.quat, b.pos))
            m = maths.from_quaternion(quat, pos)
            out.append(_real(maths.multiply(out[b.parent], m) if b.parent >= 0 else m))
        return out

    # ---- skins and body groups

    def material_names(self, skin=0):
        row = self.skins[skin] if 0 <= skin < len(self.skins) else (self.skins[0] if self.skins else range(len(self.textures)))
        return [self.textures[n] if 0 <= n < len(self.textures) else "" for n in row]


def _real(numbers):
    """The numbers, if none of them is endless or "not a number"."""
    if not all(-FAR < n < FAR for n in numbers):
        raise ValueError("a number is impossible")
    return numbers


def _unit(x, y, z, negative):
    w = math.sqrt(max(0.0, 1.0 - x * x - y * y - z * z))
    return x, y, z, -w if negative else w


def _curve_start(data, o, axis):
    """Value of one packed animation curve at frame 0."""
    offset, = struct.unpack_from("<h", data, o + axis * 2)
    if offset <= 0:
        return 0
    valid, total = data[o + offset], data[o + offset + 1]
    return struct.unpack_from("<h", data, o + offset + 2)[0] if total and valid else 0


# ---------------------------------------------------------------- the shape

def read_vertices(vvd):
    """Return (floats, bone info) of the most detailed step. 8 floats a point: position, normal, texture place."""
    if vvd[:4] != b"IDSV":
        raise ModelError("the .vvd file is damaged")
    count, = struct.unpack_from("<i", vvd, 16)
    fixups, fixup_start, start = struct.unpack_from("<3i", vvd, 48)
    if fixups:
        parts, tables = [], Tables(vvd, MOST_VERTICES)
        for o in tables.rows(fixup_start, fixups, 12):
            _, first, number = struct.unpack_from("<3i", vvd, o)
            points = tables.rows(start + first * 48, number, 48)
            parts.append(vvd[points.start:points.stop])
        block = b"".join(parts)
    else:
        points = Tables(vvd, MOST_VERTICES).rows(start, count, 48)
        block = vvd[points.start:points.stop]
    return list(struct.iter_unpack("<3f3BB8f", block))


def read_triangles(vtx, body, choice):
    """[(body part, model, mesh, [vertex numbers inside the mesh])] of the most detailed step."""
    def i(o):
        return struct.unpack_from("<i", vtx, o)[0]
    if i(0) != 7:
        raise ModelError("the .vtx file has an unknown version")
    out, tables = [], Tables(vtx, 3_000_000)
    for bp in range(min(i(28), len(body))):
        o = i(32) + bp * 8
        o += i(o + 4) + choice(bp) * 8
        lod = o + i(o + 4)
        for mesh, m in enumerate(tables.rows(lod + i(lod + 4), i(lod), 9)):
            wanted = []
            for g in tables.rows(m + i(m + 4), i(m), 25):
                points, first_point, numbers, first_number, strips, first_strip = struct.unpack_from("<6i", vtx, g)
                original = [struct.unpack_from("<H", vtx, p + 4)[0] for p in tables.rows(g + first_point, points, 9)]
                index = struct.unpack_from(f"<{numbers}H", vtx, tables.rows(g + first_number, numbers, 2).start)
                for s in tables.rows(g + first_strip, strips, 27):
                    amount, first = struct.unpack_from("<ii", vtx, s)
                    tables.count(amount)  # many strips could use the same numbers
                    part = [original[n] for n in index[first:first + amount]]
                    if vtx[s + 18] & 2:  # a strip: every new point makes one more triangle
                        for t in range(len(part) - 2):
                            a, b, c = part[t:t + 3]
                            wanted += (a, b, c) if t % 2 == 0 else (b, a, c)
                    else:
                        wanted += part
            out.append((bp, choice(bp), mesh, wanted))
    return out


def build_mesh(mdl, vvd, vtx, pose, bodygroups=None):
    """Points and triangles of a model in the given pose, one group for each material number."""
    vertices = read_vertices(vvd)
    skinning = [maths.multiply(m, b.pose_to_bone) for m, b in zip(pose, mdl.bones)]
    bodygroups = bodygroups or {}

    def choice(bp):
        wanted = int(bodygroups.get(str(bp), 0))
        return wanted if 0 <= wanted < len(mdl.body[bp]["models"]) else 0

    groups, done = {}, {}
    for bp, model, mesh, numbers in read_triangles(vtx, mdl.body, choice):
        info = mdl.body[bp]["models"][model]
        if mesh >= len(info["meshes"]):
            continue
        material, first = info["meshes"][mesh]
        points, normals, places, index = groups.setdefault(material, (array.array("f"), array.array("f"), array.array("f"), array.array("I")))
        # Source draws the other side of a triangle than the browser does, so swap two corners.
        for t in range(0, len(numbers) - 2, 3):
            for n in (numbers[t], numbers[t + 2], numbers[t + 1]):
                key = (material, info["first"] + first + n)
                if key not in done:
                    if key[1] >= len(vertices):
                        raise ModelError("the .vvd and .vtx files do not fit together")
                    done[key] = len(points) // 3
                    _add_point(vertices[key[1]], skinning, points, normals, places)
                index.append(done[key])
    for points, normals, places, _ in groups.values():
        if not math.isfinite(sum(points) + sum(normals) + sum(places)):
            raise ValueError("a number is impossible")
    return groups


def _add_point(v, skinning, points, normals, places):
    weights, bones, count = v[0:3], v[3:6], v[6]
    x, y, z, nx, ny, nz = v[7:13]
    px = py = pz = ax = ay = az = 0.0
    for k in range(max(1, min(3, count))):
        w = weights[k] if count > 1 else 1.0
        m = skinning[bones[k]]
        px += w * (m[0] * x + m[1] * y + m[2] * z + m[3])
        py += w * (m[4] * x + m[5] * y + m[6] * z + m[7])
        pz += w * (m[8] * x + m[9] * y + m[10] * z + m[11])
        ax += w * (m[0] * nx + m[1] * ny + m[2] * nz)
        ay += w * (m[4] * nx + m[5] * ny + m[6] * nz)
        az += w * (m[8] * nx + m[9] * ny + m[10] * nz)
    points.extend((px, py, pz))
    normals.extend((ax, ay, az))
    places.extend((v[13], v[14]))


def pack(numbers):
    """An array as text, so that it can travel to the window."""
    return base64.b64encode(numbers.tobytes()).decode("ascii")
