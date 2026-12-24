"""Reads Source textures (.vtf) into plain RGBA pixels."""

import struct

FORMATS = {0: ("RGBA", 4), 1: ("ABGR", 4), 2: ("RGB", 3), 3: ("BGR", 3), 5: ("I", 1), 6: ("IA", 2), 8: ("A", 1), 11: ("ARGB", 4),
           12: ("BGRA", 4), 13: ("DXT1", 8), 14: ("DXT3", 16), 15: ("DXT5", 16), 16: ("BGRX", 4), 20: ("DXT1", 8)}
ENVMAP = 0x4000
LARGEST = 4096  # points on one side that this program reads


def info(data):
    """(version text, width, height) of a VTF file."""
    if data[:4] != b"VTF\0":
        raise ValueError("not a VTF texture")
    major, minor = struct.unpack_from("<II", data, 4)
    if major != 7 or minor > 20:
        raise ValueError("not a version of VTF")
    return f"{major}.{minor}", *struct.unpack_from("<HH", data, 16)


def _size(kind, unit, w, h):
    return max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * unit if kind.startswith("DXT") else w * h * unit


def decode(data, largest=256):
    """Return (width, height, RGBA bytes) of the biggest stored step that is at most `largest` points wide and high."""
    kind, w, h, start, size = _find(data, largest)
    return w, h, _pixels(kind, data[start:start + size], w, h)


def check(data):
    """Raises an error if the file is damaged. Formats that this program cannot show are fine, the game may know them."""
    info(data)
    if struct.unpack_from("<I", data, 52)[0] in FORMATS:
        _find(data, LARGEST)


def _find(data, largest):
    """(format, width, height, first byte, number of bytes) of the step for decode()."""
    version, width, height = info(data)
    minor = int(version.split(".")[1])
    header_size, = struct.unpack_from("<I", data, 12)
    flags, frames = struct.unpack_from("<IH", data, 20)
    number, steps = struct.unpack_from("<IB", data, 52)
    small_format, small_w, small_h = struct.unpack_from("<IBB", data, 57)
    if number not in FORMATS:
        raise ValueError(f"texture format {number} is not supported")
    kind, unit = FORMATS[number]

    start = None
    if minor >= 3:
        for i in range(struct.unpack_from("<I", data, 68)[0]):
            tag, offset = struct.unpack_from("<4sI", data, 80 + i * 8)
            if tag[:3] == b"\x30\0\0":
                start = offset
    if start is None:
        small = FORMATS.get(small_format)
        start = header_size + (_size(small[0], small[1], small_w, small_h) if small and small_w and small_h else 0)

    faces = 6 if flags & ENVMAP else 1
    for step in range(max(1, steps) - 1, -1, -1):  # the file stores the smallest step first
        w, h = max(1, width >> step), max(1, height >> step)
        size = _size(kind, unit, w, h)
        next_fits = step > 0 and max(width >> (step - 1), height >> (step - 1)) <= largest
        if not next_fits:
            if max(w, h) > LARGEST or start + size > len(data):
                raise ValueError(f"a picture of {w} x {h} points does not fit")
            return kind, w, h, start, size
        start += size * max(1, frames) * faces
    raise ValueError("empty texture")


def _pixels(kind, d, w, h):
    if kind.startswith("DXT"):
        return _dxt(kind, d, w, h)
    n = w * h
    out = bytearray(b"\xff" * (n * 4))
    order = {"I": "I", "IA": "IA", "A": "A"}.get(kind, kind)
    step = len(order)
    for i, letter in enumerate(order):
        plane = d[i:n * step:step]
        if letter == "I":
            out[0::4] = out[1::4] = out[2::4] = plane
        elif letter in "RGBA":
            out["RGBA".index(letter)::4] = plane
    return bytes(out)


def _dxt(kind, d, w, h):
    out = bytearray(w * h * 4)
    unit = 8 if kind == "DXT1" else 16
    columns = (w + 3) // 4
    for by in range((h + 3) // 4):
        for bx in range(columns):
            o = (by * columns + bx) * unit
            block = d[o:o + unit]
            if len(block) < unit:
                return bytes(out)
            c0, c1, bits = struct.unpack_from("<HHI", block, unit - 8)
            r0, g0, b0 = (c0 >> 11) * 255 // 31, (c0 >> 5 & 63) * 255 // 63, (c0 & 31) * 255 // 31
            r1, g1, b1 = (c1 >> 11) * 255 // 31, (c1 >> 5 & 63) * 255 // 63, (c1 & 31) * 255 // 31
            if c0 > c1 or unit == 16:
                colours = (bytes((r0, g0, b0, 255)), bytes((r1, g1, b1, 255)),
                           bytes(((2 * r0 + r1) // 3, (2 * g0 + g1) // 3, (2 * b0 + b1) // 3, 255)),
                           bytes(((r0 + 2 * r1) // 3, (g0 + 2 * g1) // 3, (b0 + 2 * b1) // 3, 255)))
            else:
                colours = (bytes((r0, g0, b0, 255)), bytes((r1, g1, b1, 255)),
                           bytes(((r0 + r1) // 2, (g0 + g1) // 2, (b0 + b1) // 2, 255)), b"\0\0\0\0")
            alphas = None
            if kind == "DXT3":
                word, = struct.unpack_from("<Q", block)
                alphas = [(word >> 4 * i & 15) * 17 for i in range(16)]
            elif kind == "DXT5":
                a0, a1 = block[0], block[1]
                word = int.from_bytes(block[2:8], "little")
                if a0 > a1:
                    table = [a0, a1] + [((7 - i) * a0 + i * a1) // 7 for i in range(1, 7)]
                else:
                    table = [a0, a1] + [((5 - i) * a0 + i * a1) // 5 for i in range(1, 5)] + [0, 255]
                alphas = [table[word >> 3 * i & 7] for i in range(16)]
            for y in range(4):
                row = by * 4 + y
                if row >= h:
                    break
                p = (row * w + bx * 4) * 4
                for x in range(min(4, w - bx * 4)):
                    i = y * 4 + x
                    out[p:p + 4] = colours[bits >> 2 * i & 3]
                    if alphas:
                        out[p + 3] = alphas[i]
                    p += 4
    return bytes(out)
