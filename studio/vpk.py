"""Reads files out of Valve's .vpk archives, where today's Steam games keep their models and materials."""

import struct
from pathlib import Path


class Vpk:
    def __init__(self, path):
        self.path = Path(path)
        self.files = {}  # "models/x.mdl" -> (start bytes, archive number, offset, length)
        with open(self.path, "rb") as f:
            signature, version, tree_size = struct.unpack("<III", f.read(12))
            if signature != 0x55AA1234 or version not in (1, 2):
                raise ValueError(f"{self.path.name} is not a VPK file this program knows")
            if version == 2:
                f.read(16)
            tree = f.read(tree_size)
            self.data_start = f.tell()
        self._read_tree(tree)

    def _read_tree(self, tree):
        pos = 0

        def word():
            nonlocal pos
            end = tree.index(b"\0", pos)
            text = tree[pos:end].decode("latin-1")
            pos = end + 1
            return text

        while ext := word():
            while folder := word():
                while name := word():
                    _, small, archive, offset, length, _ = struct.unpack_from("<IHHIIH", tree, pos)
                    pos += 18
                    folder_part = "" if folder == " " else folder + "/"
                    self.files[f"{folder_part}{name}.{ext}".lower()] = (tree[pos:pos + small], archive, offset, length)
                    pos += small

    def read(self, name):
        start, archive, offset, length = self.files[name]
        if not length:
            return start
        if archive == 0x7FFF:
            path, offset = self.path, offset + self.data_start
        else:
            path = self.path.with_name(self.path.name.replace("_dir.vpk", f"_{archive:03d}.vpk"))
        with open(path, "rb") as f:
            f.seek(offset)
            return start + f.read(length)
