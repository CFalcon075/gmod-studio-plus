# The most used calls, explained

What add-on authors really used in GMod 12, counted in 1,210 Toybox scripts (each an entity or a weapon). Start here when you write a weapon or an entity.

- **Used** = in how many of the 1,210 scripts it appears. This shows habits, not that a script worked. [TOYBOX]
- **Since** = the oldest proof that it exists. `v15 list` means: it stands in the function list the game wrote out on v15 (January 2007), so all builds from v15 on have it, and v4 to v14 most likely too. `v35 list` means the same for January 2008; such global functions are probably older. A plain `v28` is from the changelog. [LIST, CL]
- **GMod 9** has other names for everything. The table at the end of [gmod9.md](gmod9.md) puts them side by side.
- How a call is written comes from the old wiki [W], unless a tag says something else. Tags are explained in [sources.md](sources.md).

## The five calls GMod 13 habits get wrong

### Timers take extra values

```lua
timer.Simple( 2, function() Msg( "done\n" ) end )			-- works everywhere
timer.Simple( 2, self.Remove, self )						-- same as self:Remove() after 2 seconds
timer.Create( "mymod_tick", 1, 0, MyMod.Tick, "fast" )		-- name, seconds, repeats (0 = for ever), function, values
timer.Destroy( "mymod_tick" )								-- timer.Remove is the same
```

Everything after the function is handed to the function. [W] 104 scripts do this. In GMod 13 the wiki lists no such values, so use a `function() ... end` there. [F13]

Two traps, both seen in real scripts:

- `timer.Simple( 2, self:Remove() )` runs **at once** and hands its result to the timer. Write `self.Remove, self` or a function.
- The entity may be gone when the timer fires. Check it first: `if ( ValidEntity( ent ) ) then ... end`.

### Fonts are made with a row of values

```lua
surface.CreateFont( "Arial", 24, 700, true, false, "MyMod_Big" )					-- 6 values
surface.CreateFont( "Arial", 24, 700, true, false, "MyMod_Shadow", true, false )	-- 8 values
```

Order: font, size, weight, smooth edges, additive, **new name**, shadow, outline. The new name is the sixth value. All 105 calls in the Toybox scripts use 6 or 8 values. Blur (value nine) and scanlines came with v117. Make the font once, not in every frame. GMod 13 takes the new name first and a table second. [W, TOYBOX, CL, L13]

### Is this entity still there?

| Write | Builds | GMod 13 |
|---|---|---|
| `if ( ent and ent:IsValid() ) then` | all of 10 to 12 | works too |
| `if ( ValidEntity( ent ) ) then` | v35 list and later | gone |
| `if ( IsValid( ent ) ) then` | in a list from v54, not in one from v37; sure on v111 and v139 | the normal way |

`ValidEntity` does the same as the first line: false for `nil`, otherwise `ent:IsValid()`. On v111 and v139 it is only a second name for `IsValid`. [W, LIST, GAME v111]

### Is this single player?

`SinglePlayer()` is a plain global function (used 126). In GMod 13 it is `game.SinglePlayer()`. In single player, `PrimaryAttack` and other predicted weapon functions run only on the server. That is why old scripts write `if ( SinglePlayer() ) then ... end` around client effects. [W, L13; the reason is unverified]

### Sending things from server to client

`umsg` and `usermessage.Hook` (84 and 81), networked variables (172 read, 161 write) and, for tables, `datastream` with `glon` (only 2 and 5 scripts). `net` does not exist. All of them are explained with code in [networking.md](networking.md).

`glon` turns a table into text and back:

```lua
require( "glon" )

local text = glon.encode( { health = 42, name = "Fred" } )
local ok, data = pcall( glon.decode, text )		-- pcall: broken text raises an error
if ( ok ) then Msg( data.name .. "\n" ) end
```

GMod 13 has `util.TableToJSON` for this job. [W, L13] The first build with `glon` is not known. The changelog first names it in v76, where texts with quotes in them were fixed, so do not use it before that. [CL v76] For small flat tables use `TableToKeyValues`, see [recipes.md](recipes.md).

## Files

All paths start in `garrysmod/data/`. A second value `true` makes them start in `garrysmod/` instead. [W]

| Call | Used | Notes |
|---|---|---|
| `file.Exists( path [, true] )` | 80 | see below |
| `file.Read( path [, true] )` | 11 | `nil` when the file is missing. From v78 only `.txt`, `.lua` and `.cfg`. [CL v78] |
| `file.Write( path, text )` | 10 | only `.txt`, name becomes lower case, no `:` and no `_` in the name, no sub-folders from v56 [W, CL v56] |
| `file.Find( path [, true] )` | 9 | one table with files and folders together, names only |

71 scripts write `file.Exists( "../materials/x.vmt" )`. `../` steps from `data/` up to `garrysmod/`, so it means the same as `file.Exists( "materials/x.vmt", true )`. Use the form with `true`: that one is documented. Neither form works in GMod 13, which takes `"GAME"` or `"DATA"` as second value. [TOYBOX, W, N13]

`file.Exists` sees loose files only. If it also sees files inside add-ons or `.gcf` packages is [unverified].

## Weapons

### Functions every weapon gets from the base weapon

These are written in Lua in the game's own `weapon_base`. The old wiki explains only some of them, so here is what they do, read from the game's own script of July 2010. It is still the same on v111 and v139. [GAME, GAME v111, GAME v139]

| Call | Used | What it does |
|---|---|---|
| `self:CanPrimaryAttack()` | 274 | If the clip is empty: plays a click, waits 0.2 seconds, reloads, returns false. Otherwise true |
| `self:CanSecondaryAttack()` | 58 | Same for the second clip, without the reload |
| `self:TakePrimaryAmmo( n )` | 290 | Takes `n` from the clip. If the clip is empty, takes it from the player's reserve |
| `self:ShootBullet( damage, count, cone )` | 37 | Fires from the player's eyes, then calls `ShootEffects`. Ammo type is always `"Pistol"`. 26 of the 37 scripts write their own version |
| `self:ShootEffects()` | 264 | Weapon animation, flash, and the player's arm movement |
| `self:SetWeaponHoldType( type )` | 392 | How other people see the weapon being held |
| `self:SetDeploySpeed( n )` | 80 | How fast the weapon is drawn. Same number on client and server |
| `self:Ammo1()` | 9 | Reserve ammo of the player for the first clip |

**Trap:** `CanPrimaryAttack` looks at the clip only. A weapon without a clip (`ClipSize = -1`) has -1 in it, so the answer is always false and the weapon never fires. Leave the call out for such weapons, or check `self:Ammo1() > 0`. (The old wiki says it checks the reserve then. The game's script does not.)

`CanPrimaryAttack` does not set the time to the next shot. Call `SetNextPrimaryFire` yourself.

```lua
function SWEP:Initialize()
	self:SetWeaponHoldType( "smg" )		-- in shared.lua: both sides need it from v76
end

function SWEP:PrimaryAttack()
	if ( !self:CanPrimaryAttack() ) then return end
	self.Weapon:SetNextPrimaryFire( CurTime() + 0.1 )
	self.Weapon:EmitSound( "Weapon_SMG1.Single" )
	self:ShootBullet( 12, 1, 0.03 )
	self:TakePrimaryAmmo( 1 )
	self.Owner:ViewPunch( Angle( -0.5, 0, 0 ) )
end
```

Hold types on GMod 12: `normal`, `pistol`, `smg`, `ar2`, `shotgun`, `rpg`, `crossbow`, `physgun`, `grenade`, `slam`, `melee`, `melee2`, `fist`, `knife`, `passive`. [GAME v111] `duel` is on v139, but not on v111. An unknown name gives a message in the console and counts as `normal`. [GAME v139] For GMod 10 use only `normal`, `melee`, `smg`, `pistol` and `rpg`: a wiki page from October 2007 names those five. GMod 13 uses `self:SetHoldType`. [W, W07, F13]

### Functions of the weapon and its owner

| Call | Used | Since | What it does |
|---|---|---|---|
| `self.Weapon:SetNextPrimaryFire( CurTime() + s )` | 438 | v15 list | No first attack for `s` seconds. `SetNextSecondaryFire` likewise |
| `self.Weapon:SendWeaponAnim( ACT_VM_PRIMARYATTACK )` | 366 | v15 list | Plays a movement of the weapon in your hands. Others: `ACT_VM_SECONDARYATTACK`, `ACT_VM_RELOAD`, `ACT_VM_DRAW`, `ACT_VM_HITCENTER`, `ACT_VM_MISSCENTER`. A model without that movement shows nothing |
| `self.Weapon:DefaultReload( ACT_VM_RELOAD )` | 194 | v15 list | The whole reload. True if it started. Example in [recipes.md](recipes.md) |
| `self.Weapon:Clip1()` | 173 | v15 list | Bullets in the clip. Set it with `SetClip1` |
| `self.Owner:GetShootPos()` | 494 | v15 list | Where shots start |
| `self.Owner:GetAimVector()` | 571 | v15 list | Direction the player looks, length 1 |
| `self.Owner:GetEyeTrace()` | 336 | v15 list | What the player looks at: `.Hit`, `.HitPos`, `.HitNormal`, `.Entity` |
| `self.Owner:FireBullets( bullet )` | 359 | v15 list | Needs a table: `Num, Src, Dir, Spread, Tracer, Force, Damage`; also `AmmoType`, `Attacker`, `Callback`, and `HullSize` from v28 |
| `self.Owner:SetAnimation( PLAYER_ATTACK1 )` | 250 | v15 list | The movement other people see |
| `self.Owner:MuzzleFlash()` | 143 | v15 list | Light at the barrel |
| `self.Owner:ViewPunch( Angle( -1, 0, 0 ) )` | 233 | v15 list | Shakes the view. Negative first number = up |
| `self.Owner:KeyDown( IN_ATTACK )` | 239 | v15 list | Is the key held? `KeyPressed` = this moment only |
| `self.Owner:SetFOV( 40, 0.3 )` | 138 | v15 list | Zoom, over 0.3 seconds. 0 goes back [unverified]. Server only |
| `IsFirstTimePredicted()` | 106 | v28 | False when the client repeats a shot it already showed. Put your own client effects behind it |

`self.Owner`, `self.Weapon` and `self.Entity` (703, 528 and 412 scripts) are the normal way to write it, and the only one that works on every build. In entities `self` alone works from v15. [CL v15] In weapons `self` alone works at the latest from v111, because the game's own base weapon does it. When that started is `unverified`. [GAME v111]

## Entities

| Call | Used | Since | What it does |
|---|---|---|---|
| `ents.Create( class )` | 818 | v15 list | Makes an entity, server only for scripted ones. Then `SetPos`, `SetAngles`, `Spawn`, `Activate`, in this order |
| `ent:SetModel( path )` | 640 | v15 list | Before `PhysicsInit` |
| `ent:PhysicsInit( SOLID_VPHYSICS )` | 409 | v15 list | Gives it a body. Follow with `SetMoveType( MOVETYPE_VPHYSICS )` (412) and `SetSolid( SOLID_VPHYSICS )` (380) |
| `ent:GetPhysicsObject()` | 525 | v15 list | The body. Check `phys:IsValid()`, then `phys:Wake()` |
| `phys:ApplyForceCenter( vector )` | 151 | v15 list | Push. Multiply by `phys:GetMass()` for the same speed at any weight |
| `ent:SetVelocity( vector )` | 246 | v15 list | **Adds** to the speed. Good for players. For props use `phys:SetVelocity` |
| `ent:GetPos()`, `ent:GetAngles()` | 580, 269 | v15 list | |
| `ent:EmitSound( file [, level, pitch] )` | 825 | v15 list | |
| `ent:Remove()` | 459 | v15 list | Players and the map can not be removed |
| `ent:SetColor( r, g, b, a )` | 254 | v15 list | Four numbers work on every build. v139 also takes one `Color`, and nobody knows since when. [GAME v139] |
| `ent:SetOwner( ply )` | 189 | v15 list | The two no longer collide |
| `ent:SetParent( other )` | 228 | v15 list | Moves along with `other` |
| `ent:Fire( input, value, delay )` | 236 | v15 list | Hammer input. `ent:Fire( "kill", "", 5 )` removes it after 5 seconds |
| `ent:SetKeyValue( key, value )` | 234 | v15 list | Hammer setting, before `Spawn`. Both are text |
| `ent:NextThink( CurTime() + s )` | 123 | v15 list | In `ENT:Think`, and then `return true` |
| `ent:SetNetworkedBool( name, value )` | 161 | v15 list | Shared with all clients. Short form `SetNWBool` (89) |
| `ent:SetModelScale( Vector( x, y, z ) )` | 126 | v26 | Client only, a **Vector**, looks only. GMod 13 takes a number |
| `ent:LookupBone( name )` | 100 | v26 | Number of a bone |
| `ents.FindInSphere( pos, radius )` | 121 | v15 list | A table, also with players and weapons in it |
| `ents.FindByClass( class )` | 71 | v15 list | `*` stands for anything |
| `ents.GetAll()` | 70 | v26 | |
| `player.GetAll()` | 83 | v15 list | |
| `util.BlastDamage( inflictor, attacker, pos, radius, damage )` | 83 | v15 list | Damage only. Show the blast with `util.Effect( "Explosion", data )` |
| `ent:TakeDamage( amount, attacker, inflictor )` | 76 | v15 list for players | Other entities have it in the v33 list |
| `undo.Create`, `AddEntity`, `SetPlayer`, `Finish` | 138 | v15 list | See [weapons-entities-tools.md](weapons-entities-tools.md) |
| `constraint.Weld( a, b, boneA, boneB, force )` | 67 | v15 list | Bone 0 for normal props, force 0 = does not break |

## Effects, sounds and drawing

| Call | Used | Since | What it does |
|---|---|---|---|
| `util.Effect( name, data )` | 353 | v15 list | `data = EffectData()`, then `SetOrigin`, `SetNormal`, `SetScale`, `SetMagnitude`, `SetEntity`, `SetStart`. From the server inside `PrimaryAttack` the shooter may not see it; the wiki advises `util.Effect( name, data, true, true )` then (used 78 times) |
| `Sound( file )` | 598 | v35 list | Loads the sound early, gives back the name. `util.PrecacheSound` (168) does the loading only |
| `CreateSound( ent, file )` | 166 | v35 list | A sound you can stop. See [recipes.md](recipes.md) |
| `WorldSound( file, pos, level, pitch )` | 54 | v35 list | Sound at a place. GMod 13: `sound.Play` |
| `ParticleEmitter( pos )` | 105 | v35 list | Client. `emitter:Add( material, pos )`, then `SetDieTime`, `SetStartAlpha`, `SetStartSize`, `SetVelocity`. End with `emitter:Finish()` |
| `util.SpriteTrail( ent, attachment, color, additive, startwidth, endwidth, life, res, texture )` | 60 | v28 | `res = 1 / ( startwidth + endwidth ) * 0.5` |
| `render.SetMaterial( mat )`, `render.DrawSprite( pos, w, h, color )` | 198, 137 | v15 list | In `ENT:Draw`. Make `Material( "..." )` once, outside the function |
| `cam.Start3D2D( pos, ang, scale )` | 105 | v15 list | Draw flat things in the world, close with `cam.End3D2D()` |
| `surface.SetDrawColor( r, g, b, a )` | 204 | v15 list | Before each `DrawRect` (114) or `DrawTexturedRect` (118) |
| `surface.SetTexture( surface.GetTextureID( path ) )` | 107 | v15 list | Get the ID once, outside the function. `surface.SetMaterial` needs v25 |
| `draw.SimpleText( text, font, x, y, color, xalign, yalign )` | 78 | v15 list | Client, in `HUDPaint` or `SWEP:DrawHUD`. Alignment 1, 1 = centre, see [effects-gamemodes-menus.md](effects-gamemodes-menus.md) |
| `ClientsideModel( model )` | 111 | in a list from v54, not in one from v37 | A model only this client sees. Call `:Remove()` on it yourself |
| `CreateMaterial( name, shader, values )` | 90 | v31 | |
| `DynamicLight( index )` | 64 | v28 | See [recipes.md](recipes.md) |
| `killicon.AddFont( class, "HL2MPTypeDeath", letter, color )` | 123 | v15 list | Icon in the kill list. `killicon.Add( class, texture, color )` (52) takes a picture |
| `language.Add( class, text )` | 47 | v15 list | The name shown for an entity |

## Small helpers

| Call | Used | Since | What it does |
|---|---|---|---|
| `CurTime()` | 749 | v35 list | Seconds of game time |
| `math.random( a, b )`, `math.Rand( a, b )` | 535, 215 | v15 list | Whole number, number with decimals |
| `math.Clamp( x, low, high )` | 297 | v15 list | |
| `VectorRand()` | 107 | v35 list | Random direction |
| `util.TraceLine( { start = a, endpos = b, filter = ent } )` | 179 | v15 list | Same answer as `GetEyeTrace` |
| `hook.Add( event, name, func )` | 179 | v15 list | Give it a name nobody else uses. `hook.Remove( event, name )` |
| `AddCSLuaFile( "cl_init.lua" )` | 351 | v35 list | Always with a file name. Without one it is GMod 13 |
| `ply:ChatPrint( text )` | | v15 list | One line in the chat of this player, from the server. No colours |
| `chat.AddText( color, text, ... )` | 18 | in a list from v72, not in one from v54 | Client. A chat line with colours |
| `RunConsoleCommand( name, ... )` | 62 | v37 list | Each word is its own value |
| `CreateConVar`, `CreateClientConVar` | 29, 31 | v35 list | `CreateClientConVar( name, default, save, send )` |

## Constants

Names such as `ACT_VM_RELOAD` or `SOLID_VPHYSICS` are numbers that the game sets up. A wrong name is `nil`, and Lua does not complain about it: the call just does nothing, or the wrong thing. So look it up. All 2,258 names are in `tools/data/old_constants.json`, each with the versions where it was seen: `"ACT_VM_RELOAD": "9 10 12"`. The checker warns about names that are not there.

| Group | For | Seen in |
|---|---|---|
| `ACT_VM_...` | `SendWeaponAnim`, `DefaultReload` | 9, 10, 12 |
| `ACT_...` | animations of players and NPCs | most in 10 and 12 |
| `PLAYER_ATTACK1`, `PLAYER_RELOAD` ... | `ply:SetAnimation` | 9, 12 |
| `SOLID_...`, `MOVETYPE_...`, `COLLISION_GROUP_...` | how an entity moves and collides | 9, 12 |
| `MASK_...`, `CONTENTS_...` | what a trace hits | `MASK_` 9, 12; `CONTENTS_` 12 |
| `IN_ATTACK`, `IN_USE` ... | `ply:KeyDown` | 9, 12 |
| `KEY_...`, `MOUSE_...` | `input.IsKeyDown`, menus | 12 |
| `HUD_PRINTTALK`, `HUD_PRINTCENTER` ... | `ply:PrintMessage` | 9, 12 |
| `DMG_...` | type of damage | 12 |
| `HITGROUP_...` | which body part was hit | 9, 12 |
| `MAT_...` | `trace.MatType` | 10, 12 |
| `SIMPLE_USE`, `ONOFF_USE`, `CONTINUOUS_USE`, `DIRECTIONAL_USE` | `ent:SetUseType` | 11, 12 |
| `RENDERGROUP_...`, `RENDERMODE_...` | how an entity is drawn | 12 |
| `TEXT_ALIGN_...` | `draw.SimpleText` | 12 |
| `FCVAR_...` | `CreateConVar` | 11, 12 |

"9, 12" means 10 and 11 have it too, as good as certain. "12" alone means that nobody proved it for 10 and 11. Most of these come from the engine and are probably there. The short `STENCIL_...` names, `RT_SIZE_...`, `MATERIAL_RT_DEPTH_...` and `CREATERENDERTARGETFLAGS_...` came with v112. [CL]

Real mistakes from Toybox scripts: `MAT_ANTILON` (it is `MAT_ANTLION`), `PLAYER_ATTACK2`, `DMG_FIRE` (it is `DMG_BURN`), `ACT_HL2MP_CROUCH_IDLE` (it is `ACT_HL2MP_IDLE_CROUCH`). [TOYBOX, GAME v139]

## Style of the time

- `if SERVER then` in 956 scripts, `!=` and `!` in 347 and more, `//` comments: GMod's own additions to Lua, fine on 10 to 13. GMod 9 does not have them.
- Toybox scripts are one file without `info.txt`. An add-on needs the folders from [addon-layout.md](addon-layout.md).
- Some of the Toybox scripts are harmful, so read a strange script before you use a piece of it. Seven were found: one hides a command that kicks the first player inside `string.char`, one makes players say something and kill themselves, if they are on the author's ban list, and five send chat, names or the SteamID to a web site through `http.Get` or an invisible `HTML` panel. Look for `string.char`, `RunString`, `http.Get`, `OpenURL`, `SendLua` and `ConCommand`. Never write such things yourself.
