# Add-on layout for GMod 10, 11 and 12

GMod 9 has other folders, see [gmod9.md](gmod9.md). Source tags such as [W] are explained in [sources.md](sources.md).

## Where it goes

`...\garrysmod\garrysmod\addons\<your add-on>\` [W]

In the original Steam version the full path was `Steam\steamapps\<user name>\garrysmod\garrysmod\addons\`. [W]

## The folder

```
my_addon/
  info.txt                          required
  lua/
    autorun/my_addon.lua            runs by itself on server and client
    autorun/server/...              runs by itself on the server
    autorun/client/...              runs by itself on the client
    weapons/<class name>/           a weapon (SWEP)
    entities/<class name>/          an entity (SENT)
    effects/<effect name>/init.lua  an effect
    weapons/gmod_tool/stools/<mode>.lua   a tool for the Tool Gun (STool)
  models/  materials/  sound/  maps/  data/  settings/  scripts/
  gamemodes/
```

The folder is a second copy of the game's own `garrysmod\garrysmod` folder. [W]

Rules:

- No `info.txt`, no add-on. `addon.json`, `addon.txt` and `.gma` files belong to GMod 13. [W, L13]
- An entity or an effect is always a **folder**. The one-file form `lua/entities/my_entity.lua` belongs to GMod 13. [W]
- A weapon should be a folder too. If a single file `lua/weapons/x.lua` works on old versions is [unverified]. All weapons of the game itself are folders. [GAME v139]
- Do not copy the `gmod_tool` folder of the game. Put only your own file into `stools/`. [EX10]
- Use small letters and no spaces in Lua file names. [CL v89]

## info.txt

```
"AddonInfo"
{
	"name"			"My Add-on"
	"version"		"1.0"
	"up_date"		"23 December 2026"
	"author_name"	"Me"
	"author_email"	""
	"author_url"	""
	"info"			"One line about the add-on."
	"override"		"0"
}
```

Leave `override` at `0`. [W]

## Who gets which file

A player who joins a server has none of your Lua files. The server must send each one with `AddCSLuaFile( "name.lua" )`. [EX10]

| File | Loaded by | Needs AddCSLuaFile? |
|---|---|---|
| `init.lua` of a weapon or entity | server | no, never send it |
| `cl_init.lua` of a weapon or entity | client | yes, in `init.lua` |
| `shared.lua` of a weapon or entity | whoever does `include( "shared.lua" )` | yes, in `init.lua` |
| a weapon that is only `shared.lua` | both | yes, inside `if ( SERVER ) then` |
| `stools/<mode>.lua` | both | no, the Tool Gun does it [GAME v139; earlier builds unverified] |
| `effects/<name>/init.lua` | client | no [unverified for every build] |
| `lua/autorun/x.lua` | both | yes, `AddCSLuaFile( "autorun/x.lua" )` |
| `lua/autorun/client/x.lua` | client | add it to be safe [unverified] |
| `lua/vgui/x.lua` (v26+) | client | no [CL v26] |

`AddCSLuaFile()` without a name is GMod 13 only. [L13]

Models, materials and sounds are not sent by `AddCSLuaFile`. Use `resource.AddFile( "materials/x.vmt" )` on the server (v14+). [CL v14]

## Trying it out

Console commands: `lua_openscript <file>` runs a file from `lua/` on the server, `lua_openscript_cl <file>` on the client. [W] Reload scripts with `sent_reload` and `swep_reload` before v39, and with `lua_reloadents` from v39. [CL v39]
