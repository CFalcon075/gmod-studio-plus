# Writing for GMod 13

Today's Garry's Mod. Most tutorials and most AI knowledge describe it, so this page is short. The full reference is [wiki.facepunch.com/gmod](https://wiki.facepunch.com/gmod/). `find_function` tells whether a name exists and gives the address of its wiki page.

Everything here was looked up in that wiki or in the Lua files of the installed game (version 2026.04.29), not in memory.

## What this program writes for GMod 13

| File | What is in it |
|---|---|
| `addon.json` | Title and kind of the add-on. Only the Workshop needs it. GMod 13 needs no `info.txt` |
| `lua/weapons/<class>/settings.lua` | `SWEP.UseHands`, `SWEP.AdminOnly`, `SWEP.HoldType` and all other settings |
| `lua/weapons/<class>/look.lua` | Draws the attached parts |
| `shared.lua`, `init.lua`, `cl_init.lua` | Your own code |

## Weapons

- `self:SetHoldType( "pistol" )` in `Initialize`, on server and client. Do not call `SetWeaponHoldType` yourself.
- Write `self` instead of `self.Weapon` and `self.Entity`, and `self:GetOwner()` instead of `self.Owner`.
- View models named `c_...` have no arms. With `SWEP.UseHands = true` the game puts the player's own arms on them. The settings file does that by itself for every `c_` model. Models named `v_...` bring their own arms and look the same for every player.
- If your code has its own `SWEP:PreDrawViewModel` and returns `true`, the view model is not drawn, and `PostDrawViewModel`, the arms and everything that hangs on it disappear too.
- `self:ShootBullet( damage, number, spread, ammo, force, tracer )`, `self:CanPrimaryAttack()` and `self:TakePrimaryAmmo( 1 )` come from `weapon_base`. `CanPrimaryAttack` says no when the magazine is empty, so do not ask it when `ClipSize` is -1.
- The game does not tell other players how many shots are in a magazine. For other players `Clip1()` gives the size of the magazine.
- More hold types than before: `camera`, `magic`, `revolver`.

## Entities

- `ENT.Base = "base_gmodentity"` for things in the spawn menu. Its `self:BeingLookedAtByLocalPlayer()` says whether the player stands close and looks at it. It exists only on the player's computer, not on the server.
- `function ENT:SpawnFunction( ply, tr, ClassName )` gets the class name, so use `ents.Create( ClassName )`.
- Values for all players: `self:NetworkVar( "Int", 0, "Uses" )` in `ENT:SetupDataTables` makes `self:GetUses()` and `self:SetUses( n )`. Set them on the server only. Kinds: String (at most 4), Bool, Float, Int, Vector, Angle, Entity.
- Only for admins: `Spawnable = true` and `AdminOnly = true`. `AdminSpawnable` means nothing any more.

## Looks

- `ent:SetColor( Color( r, g, b, a ) )` takes one colour. To see through it, also `ent:SetRenderMode( RENDERMODE_TRANSCOLOR )`.
- `ent:SetModelScale( 2 )` takes one number. Followed by `ent:Activate()` it also changes the physics.
- A different size for each direction, only for the look and only on the client:

```lua
local m = Matrix()
m:Scale( Vector( 1, 1, 2 ) )
ent:EnableMatrix( "RenderMultiply", m )
```

- `surface.CreateFont( "MyFont", { font = "Arial", size = 24, weight = 700 } )`, once at the top of a file and never inside a drawing hook.
- `matrix:GetAngles()` with an s.
- The game does not draw an entity whose own model is outside of the picture. Attached parts far away from it then vanish too, unless you make the box bigger: `self:SetRenderBounds( Vector( -100, -100, -100 ), Vector( 100, 100, 100 ) )` in `Initialize`, on the client.

## Sending data

```lua
if ( SERVER ) then
	util.AddNetworkString( "my_message" )

	net.Start( "my_message" )
		net.WriteString( "hello" )
	net.Send( ply )			-- or net.Broadcast()
else
	net.Receive( "my_message", function( len )
		print( net.ReadString() )
	end )
end
```

- Read in the same order as you write. One message holds at most 64 KB.
- On the server, `net.Receive( name, function( len, ply ) end )`. A cheating player can send anything: check every value, and check that `ply` may do it.
- One number or text on an entity: `ent:SetNWInt( "name", 5 )` and `ent:GetNWInt( "name", 0 )`.

- Gone: `datastream`, `glon` (use `util.TableToJSON` and `util.JSONToTable`), `filex` (use `file.Append`), `server_settings` (use `GetConVar`).

## Files, timers, web

- `file.Read( "x.txt", "DATA" )`, `file.Exists( path, "GAME" )`, `local files, folders = file.Find( "x/*", "DATA" )`. The second value says where to look: `DATA`, `GAME`, `LUA`.
- `file.Write( "x.txt", text )` writes into `garrysmod/data`.
- `timer.Simple( 1, function() ... end )`. Extra values are not passed on.
- `http.Fetch( url, function( body, size, headers, code ) end, function( problem ) end )`.
- `bit.band( a, b )` and `bit.bor( a, b )` instead of `a & b` and `a | b`.

## Hooks that changed

- `EntityTakeDamage( target, dmginfo )` with only two values. `dmginfo:GetAttacker()`, `dmginfo:GetDamage()`, `dmginfo:ScaleDamage( 0.5 )`.

## Trying it while the game runs

GMod 13 reads changed Lua files again by itself, a moment after they are saved. Known limits, from the wiki page [Auto Refresh](https://wiki.facepunch.com/gmod/Auto_Refresh):

- Files of weapons, entities, effects and `lua/autorun` are read again. The files of a weapon or entity that is built on a changed one are not.
- It does not work on a Mac, nor when the Windows version runs on Linux through Proton.
- A whole new add-on folder: start the game again to be sure.
- Weapons and entities that are already there keep old values that the new file does not have any more. `look.lua` clears its own in `OnReloaded`. If you write your own `OnReloaded`, put it into `shared.lua`, then both run.

To keep values when a file runs again, write `MyTable = MyTable or {}`.
