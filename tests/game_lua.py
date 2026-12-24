"""Runs Lua in the Lua engine of an installed Garry's Mod, without starting the game. Only for tests, only for our own code.

It understands the game's extra signs (!=, !, &&, ||), which normal Lua does not. It says nothing about functions of the real game:
those are played by tests/fake_game.lua.

    python game_lua.py <lua_shared.dll> <file.lua>     runs the file and prints what its print() writes
"""

import ctypes
import os
import sys
from pathlib import Path


def find_engine():
    """The 64-bit Lua engine of the user's own Garry's Mod, or None."""
    if sys.platform != "win32" or sys.maxsize < 2**32:
        return None
    from studio import content
    for steam in content.steam_folders():
        dll = steam / "steamapps/common/GarrysMod/bin/win64/lua_shared.dll"
        if dll.is_file():
            return dll
    return None


def run(dll, code):
    os.add_dll_directory(str(dll.parent))
    lua = ctypes.CDLL(str(dll))
    lua.luaL_newstate.restype = ctypes.c_void_p
    for name, args in (("luaL_openlibs", ["p"]), ("luaL_loadbuffer", ["p", "s", "n", "s"]), ("lua_pcall", ["p", "i", "i", "i"])):
        getattr(lua, name).argtypes = [{"p": ctypes.c_void_p, "s": ctypes.c_char_p, "n": ctypes.c_size_t, "i": ctypes.c_int}[a] for a in args]
    lua.lua_tolstring.restype = ctypes.c_char_p
    lua.lua_tolstring.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
    state = lua.luaL_newstate()
    lua.luaL_openlibs(state)
    data = code.encode("utf-8")
    if lua.luaL_loadbuffer(state, data, len(data), b"test") or lua.lua_pcall(state, 0, 1, 0):
        raise SystemExit("Lua error: " + (lua.lua_tolstring(state, -1, None) or b"?").decode("utf-8", "replace"))
    return (lua.lua_tolstring(state, -1, None) or b"").decode("utf-8", "replace")


if __name__ == "__main__":
    print(run(Path(sys.argv[1]), Path(sys.argv[2]).read_text(encoding="utf-8")))
