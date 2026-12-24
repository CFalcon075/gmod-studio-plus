# GMod 9 (9.0.4)

GMod 9 is a free mod for the Source SDK Base. Lua came with version 9.0 on 28 October 2005, the last public version is 9.0.4 (9.0.4b). This page is for that one. [G9WIKI] Its Lua has almost nothing in common with GMod 10 and later. **Do not port code by changing names.** Write it new, with this page and the [function list](gmod9-functions.md).

The tags in [ ] say where a fact comes from, see [sources.md](sources.md).

## The five big differences

1. **Lua 5.0, plain.** No `!=`, `!`, `&&`, `||`, `//`, `continue`, `#t`, `%`, `string.gmatch`, `string.match`, `math.huge`, `select`, and no text methods such as `s:lower()`. [L50] The libraries `io` and `os` were removed in 9.0.2. [G9WIKI]
2. **Server only.** There is no Lua on the client. Text and pictures on a player's screen are sent from the server with `_GModText` and `_GModRect`. Old pages about "CLua" describe a "Gold Beta" from 2006, not 9.0.4. [G9WIKI]
3. **Entities and players are plain numbers.** There is no `ent:SetPos( ... )`. Functions of the game are global and start with `_`: `_EntSetPos( ent, pos )`. [G9DOC]
4. **Vectors are plain tables.** Make them with `vector3( x, y, z )`, calculate with `vecAdd`, `vecSub`, `vecMul`, `vecLength`. [G9LUA]
5. **No scripted entities, no scripted tools, no Lua effects.** You can make: weapons, server scripts, gamemodes. No source mentions any other kind.

What people do instead: a "scripted entity" is a normal prop whose number a server script remembers in a table and moves in a think function. A "tool" is a weapon or a console command.

## Lua 5.0 in short

| Lua of GMod 10 and later | GMod 9 |
|---|---|
| `#list` | `table.getn( list )` |
| `a % b` | `math.mod( a, b )` |
| `a != b`, `!a`, `a && b`, `a \|\| b` | `a ~= b`, `not a`, `a and b`, `a or b` |
| `continue` | put the rest of the loop into an `if` |
| `string.gmatch( s, p )` | `string.gfind( s, p )` |
| `string.match( s, "(%d+)" )` | `local _, _, n = string.find( s, "(%d+)" )` |
| `s:lower()` | `string.lower( s )` |
| `function f( ... ) local a, b = ... end` | `function f( ... ) local a, b = arg[1], arg[2] end`, count in `arg.n`, pass on with `unpack( arg )` |
| `math.Rand( a, b )` | `a + math.random() * ( b - a )` |
| `math.Clamp( x, a, b )` | `math.max( a, math.min( b, x ) )` |

`for k, v in pairs( t ) do` works. Old scripts also write `for k, v in t do`. [L50, G9CODE]

## Folders

```
my_mod/
  ModInfo.txt
  lua/
    init/my_mod.lua                      runs at every map start
    weapons/my_mod/weapon_thing.lua      one file per weapon, always in a folder
    gamemodes/my_game.lua                a gamemode
  materials/  models/  sound/  maps/
```

- Every file in `lua/init/` runs on the server when a map starts. [G9DOC, GMDE]
- The weapon menu lists the **folders** in `lua/weapons/`, and hides folders called `football`, `build` and `hideandseek`. [GMDE]
- Never ship these files, they belong to the game: `lua/init/init.lua`, `lua/init/swep_menu.lua`, `lua/weapons/base.lua`, anything in `lua/includes/`. [G9LUA, GMDE]

## Install

The game folder is `Steam\steamapps\SourceMods\gmod9\` (some people named it `gmod 9`).

**Safest way:** copy the `lua` folder of the mod into `gmod9\`. The game's own scripts live in the same place, so this does not depend on the mod manager. [G9DOC]

**As a mod folder:** copy the whole folder into `gmod9\mods\`. It must hold a file `ModInfo.txt`. The mod then shows up in the mod manager of the main menu. [G9WIKI, GMDE]

- The file name `ModInfo.txt` and the keys `icon`, `requires` and `searchpath` are documented. **No source shows a complete file**, so the one in the template is a guess (`unverified`). The old tutorial says: copy the one from `mods\counter-strike\` that comes with the game and change the texts. [G9WIKI]
- `icon` is `gmod/mod_icon_<folder name>`: a 64 x 64 `.vtf` with a `.vmt` in `materials/gmod/`. [G9WIKI]
- The game copies files from `mods\` into `mods\-modcache\`. If a new version of a mod does not show up, the copy there is old: copy your files over it. [GMDE]

## A weapon

One file, for example `lua/weapons/my_mod/weapon_thing.lua`. Start from `templates/gmod9_template`.

The game sets three variables: `MyIndex` (number of the weapon), `Owner` (number of the player) and `CurrentTime`.

**The game calls these.** Write only the ones you need, the rest comes from the game's `base.lua`. [G9LUA, G9CODE]

| Function | When |
|---|---|
| `onInit()` | the weapon is created. Set sounds here |
| `onThink()` | every frame |
| `onPrimaryAttack()`, `onSecondaryAttack()` | left and right click |
| `onReload()` | reload key. `return true` = reload |
| `onPickup( playerid )`, `onDrop( playerid )` | picked up, dropped |
| `Deploy()`, `Holster()` | taken out, put away |
| `onRemove()` | the weapon is removed |

**The game asks these for settings.** They are functions, not values, so a setting can change while playing.

| Function | Value |
|---|---|
| `getClassName()`, `getPrintName()` | `"weapon_thing"`, `"My Thing"` |
| `getViewModel()`, `getWorldModel()` | model in the hands, model in the world |
| `getAnimPrefix()` | how a player holds it: `pistol`, `smg`, `ar2`, `shotgun`, `rpg`, `phys`, `crossbow`, `melee`, `slam`, `grenade` |
| `getWeaponSlot()` | 0 crowbar, 1 pistol, 2 smg, 3 shotgun, 4 grenade, 5 bugbait |
| `getWeaponSlotPos()` | place in the slot. Two weapons on the same place: one does not show up |
| `getWeaponFOV()`, `getWeaponSwapHands()` | size of the model on the screen, mirror it |
| `getHUDMaterial()`, `getDeathIcon()` | `"gmod/SWEP/default"`, `"swep_default"` |
| `getFiresUnderwater()`, `getReloadsSingly()` | true or false |
| `getDamage()`, `getNumShotsPrimary()`, `getBulletSpread()` | number, number, `vector3` |
| `getPrimaryShotDelay()`, `getPrimaryIsAutomatic()` | seconds, true or false |
| `getViewKick()`, `getViewKickRandom()` | `vector3` |
| `getPrimaryAmmoType()` | `"pistol"`, `"SMG1"`, `"Buckshot"`, `"357"`, `"RPG_Round"`, `"none"` |
| `getMaxClipPrimary()`, `getDefClipPrimary()` | clip size (-1 = no clip), ammo at the start |
| `getTracerFreqPrimary()` | every how many bullets a tracer shows |
| `getPrimaryScriptOverride()` | **0** = the game shoots bullets, **1** = no bullets, but sound and flash, **2** = only animations, **3** = nothing, your script does it all |

For right click the names are: `getDamageSecondary`, `getNumShotsSecondary`, `getBulletSpreadSecondary`, `getViewKickSecondary`, `getViewKickRandomSecondary`, `getSecondaryShotDelay`, `getSecondaryIsAutomatic`, `getSecondaryAmmoType`, `getMaxClipSecondary`, `getDefClipSecondary`, `getTracerFreqSecondary`, `getSecondaryScriptOverride`.

**Traps**

- A weapon script runs in **its own Lua**. It has all functions of the game that start with `_`, and `vector3`, the `vec...` functions, `Msg` and `PlayerLookTrace`, but not `HookEvent`, `AddTimer`, `CONCOMMAND`, `AllPlayers`, `IsPlayer` or `IsPlayerOnline`, and it does not see variables of other scripts. To call something in the main script: `_RunString( "my_function( " .. Owner .. " )" )`. [G9LUA, G9CODE]
- `onPrimaryAttack` runs with every override. Real weapons have code in it with 0, 1 and 3. [G9CODE]
- With override 0 the game takes the ammo. With 1 to 3 do it yourself: `_SWEPUseAmmo( MyIndex, 0, 1 )`. The second value is 0 for the first clip. [G9CODE]
- Check `_PlayerInfo( Owner, "alive" )` before you create things.
- Left click needs clip size 1 or more, also without ammo: all 20 real weapons that were read do it that way. For right click they use -1. [G9CODE]
- Places in the slots: the real weapons use 2 to 9. Which ones the game's own weapons take is not documented. [G9CODE]
- Props are `"prop_physics"`, in some gamemodes `"prop_physics_multiplayer"`. Ragdolls are `"prop_ragdoll"`. Ask with `_EntGetType( ent )`. [G9CODE]
- `_PrintMessage` with `HUD_PRINTTALK` needs no `\n` at the end. [G9CODE]

Try it in the console: `lua _PlayerGiveSWEP( 1, "weapons/my_mod/weapon_thing.lua" )`. [G9WIKI, G9DOC]

## A server script

`lua/init/my_mod.lua`. It has all functions of the list and all helpers.

```lua
-- after an event of the game
HookEvent( "eventPlayerSpawn", function( playerid )
	_PlayerSetArmor( playerid, 50 )
end )

-- console command. args is ONE text, "one two", not a table
CONCOMMAND( "sethp", function( playerid, args )
	_PlayerSetHealth( playerid, tonumber( args ) or 100 )
end )

-- later: seconds, how often (0 = forever), function, values for it
local id = AddTimer( 10, 1, _PrintMessageAll, HUD_PRINTTALK, "Ten seconds are over." )
HaltTimer( id )

-- every frame
AddThinkFunction( function() end )

-- all players
for playerid = 1, _MaxPlayers() do
	if IsPlayerOnline( playerid ) then _PlayerFreeze( playerid, false ) end
end
```

### Events

`HookEvent( name, function )` runs your function **after** the game's own event, and **ignores what it returns**. To decide something, such as blocking a prop, replace the event itself by writing a function with its name. That also replaces what a gamemode does there, so do it in a gamemode or keep the old one: [G9LUA]

```lua
local old_event = eventPlayerSpawnProp

function eventPlayerSpawnProp( playerid, propname )
	if _PlayerInfo( playerid, "team" ) == TEAM_RED then return false end
	return old_event( playerid, propname )
end
```

| Event | Return value |
|---|---|
| `eventPlayerSpawnProp( playerid, propname )`, `eventPlayerSpawnRagdoll`, `eventPlayerDuplicateProp`, `eventPlayerDuplicateRagdoll` | true = allow, false = block |
| `eventPlayerSay( userid, text, team )` | the text to say, `""` = say nothing. `text` also holds the name of the player |
| `canPlayerHaveItem( playerid, itemname )` | true = may pick it up |
| `eventPlayerUseEntity( playerid, entity )` | true = handled |
| `onGravGunPunt`, `onGravGunPickup`, `onGravGunLaunch`, `onGravGunDrop`, `onPhysPickup`, `onPhysFreeze` `( userid, entity )` | true = allow |
| `PickDefaultSpawnTeam( userid )` | false = the game picks |
| `GetPlayerDamageScale( hitgroup )` | number to multiply damage with |
| `eventPlayerActive( name, userid, steamid )`, `eventPlayerInitialSpawn( playerid )`, `eventPlayerSpawn( userid )`, `eventPlayerDisconnect( name, userid, address, steamid, reason )` | none |
| `eventPlayerKilled( userid, attacker, weapon )`, `eventPlayerHurt( userid, newhealth, attacker )`, `eventNPCKilled( killerid, killed, inflictor )` | none |
| `eventPlayerPropSpawned( userid, propid )`, `eventPlayerRagdollSpawned( userid, propid )`, `eventPropBreak( breakerid, propid )` | none |
| `eventKeyPressed( userid, in_key )`, `eventKeyReleased( userid, in_key )` | none |
| `onShowHelp`, `onShowTeam`, `onShowSpare1`, `onShowSpare2` `( userid )` | none. F1, F2, F3, F4 |
| `onTakeDamage( ent, inflictor, attacker, damage )`, `onPhysTakeDamage( ent, inflictor, attacker )` | none |

All 39 names and arguments: `events` in `tools/data/gmod9_api_names.json`. To see events live, type `lua ShowEvents = true;` in the console. [G9LUA]

## A gamemode

One file `lua/gamemodes/my_game.lua`. The default gamemode is loaded first, so replace only the functions you need: [G9WIKI, G9CODE]

```lua
function gamerulesStartMap()          -- once, at the start
	_TeamSetName( TEAM_BLUE, "Runners" )
end

function GiveDefaultItems( playerid ) -- at every spawn
	_PlayerGiveItem( playerid, "weapon_crowbar" )
end

function PickDefaultSpawnTeam( playerid )
	_PlayerChangeTeam( playerid, TEAM_BLUE )
	return true
end
```

Others: `gamerulesThink()` every frame, `StartIntermission()` end of the map, `PlayerSpawnChooseModel( playerid )`. If you replace `gamerulesThink`, time limit and frag limit stop working until you write them again.

Start it in the console with `lua_openscript gamemodes/my_game.lua`. A map can start it with an entity `gmod_gamemode`. [G9WIKI, G9CODE]

## Recipes

```lua
-- a frozen prop where the player looks
PlayerLookTrace( playerid, 4096 )
if _TraceHit() then
	local model = "models/props_c17/oildrum001.mdl"
	local prop = _EntCreate( "prop_physics" )
	if prop > 0 then
		_EntPrecacheModel( model )
		_EntSetModel( prop, model )
		_EntSetPos( prop, vecAdd( _TraceEndPos(), vector3( 0, 0, 20 ) ) )
		_EntSpawn( prop )
		_phys.EnableMotion( prop, false )
	end
end

-- a box with text on the screen. The last value is a slot: the same number replaces the old text
_GModRect_Start( "gmod/white" )
_GModRect_SetPos( 0.7, 0.4, 0.25, 0.1 ) -- x, y, width, height, all 0 to 1
_GModRect_SetColor( 0, 0, 0, 150 )
_GModRect_SetTime( 5, 0.5, 0.5 )        -- seconds, fade in, fade out
_GModRect_Send( playerid, 740 )

_GModText_Start( "Default" )
_GModText_SetPos( 0.71, 0.42 )
_GModText_SetColor( 255, 255, 255, 255 )
_GModText_SetTime( 5, 0.5, 0.5 )
_GModText_SetText( "Hello" )
_GModText_Send( playerid, 741 )

-- a question with number keys. The function is given by name and must be global
function my_mod_answer( playerid, number, seconds )
	_PrintMessage( playerid, HUD_PRINTTALK, "You pressed " .. number )
end
_PlayerOption( playerid, "my_mod_answer", 20 )

-- a button in the spawn menu
_spawnmenu.AddItem( playerid, "My Mod", "@Weapons", "" )
_spawnmenu.AddItem( playerid, "My Mod", "+Get the thing", "my_command" )

-- everything near a point
for _, ent in pairs( _EntitiesFindInSphere( pos, 200 ) ) do
	if not IsPlayer( ent ) then _phys.Wake( ent ) end
end

-- save and load. Paths start in the gmod9 folder
_file.Write( "lua/my_mod_save.txt", "10" )
if _file.Exists( "lua/my_mod_save.txt" ) then
	local coins = tonumber( _file.Read( "lua/my_mod_save.txt" ) )
end
```

Fonts seen in real scripts: `Default`, `DefaultShadow`, `ImpactMassive`, `ChatFont`, `CloseCaption_Bold`, `BudgetLabel`. [G9CODE]

## Known bugs of the game

Players reported these on the official wiki in 2005 and 2006. They are reports, not tests by this kit. [G9WIKI]

| What | Detail |
|---|---|
| Weapon without a clip | Clip size -1 can stop left click from working. Use ammo type `"none"`, and clip and default clip 1 |
| `Deploy()` | `Owner` is still 0 the first time. If you use it there, write `function onPickup( playerid ) Owner = playerid end`. This is the only case where a script sets `Owner` |
| `prop_ragdoll` made with Lua | crashes the game. Call `_EntActivate` right after `_EntSpawn`, and test it first |
| `_EntGetVelocity` | 0, 0, 0 for everything but players. For props remember the last position |
| `_TraceDidHitWater()` | returns 0 or 32, not true or false. Traces go through water unless you change the mask with `_TraceSetMask` |
| `_ScreenText` | shows up at every player. Use `_GModText` |
| `_PluginMsg`, `_PluginText` | blocked by the game |
| `_PlayerIsKeyDown( id, IN_ATTACK )` | false while `_PlayerDisableAttack` is on |
| Letters such as Å, Ä, Ö, é | vanish from texts in Lua files |
| `eventPlayerHurt` | `attacker` is 0 when an NPC did it |

## The same job in GMod 9 and GMod 10

To move a mod from one version to the other, rewrite it with this table. The names are checked against [G9DOC] and [W]; that both sides do exactly the same is not tested.

| GMod 9 | GMod 10 to 12 |
|---|---|
| `_Msg( text )` | `Msg( text )` |
| `_CurTime()` | `CurTime()` |
| `_MaxPlayers()` | `MaxPlayers()` |
| `_IsDedicatedServer()` | `isDedicatedServer()` |
| `_GetCurrentMap()` | `game.GetMap()` |
| `_ServerCommand( text .. "\n" )` | `game.ConsoleCommand( text .. "\n" )` |
| `_OpenScript( path )` | `include( path )` |
| `for id = 1, _MaxPlayers() do if IsPlayerOnline( id ) then ... end end` | `for _, ply in pairs( player.GetAll() ) do ... end` |
| `_PlayerInfo( id, "name" ) and "health", "armor", "alive", "team", "networkid", "model"` | `ply:Name(), ply:Health(), ply:Armor(), ply:Alive(), ply:Team(), ply:SteamID(), ply:GetModel()` |
| `_PrintMessage( id, HUD_PRINTTALK, text )` | `ply:PrintMessage( HUD_PRINTTALK, text )` |
| `_PrintMessageAll( HUD_PRINTTALK, text )` | `PrintMessage( HUD_PRINTTALK, text ) (v43+)` |
| `_PlayerSetHealth( id, n ), _PlayerSetArmor( id, n )` | `ply:SetHealth( n ), ply:SetArmor( n )` |
| `_PlayerKill( id )` | `ply:Kill()` |
| `_PlayerGiveItem( id, "weapon_pistol" )` | `ply:Give( "weapon_pistol" )` |
| `_PlayerGiveSWEP( id, "weapons/my_pack/weapon_x.lua" )` | `ply:Give( "weapon_x" )` |
| `_PlayerFreeze( id, true )` | `ply:Freeze( true )` |
| `_PlayerGetShootPos( id ), _PlayerGetShootAng( id )` | `ply:GetShootPos(), ply:GetAimVector()` |
| `_PlayerIsKeyDown( id, IN_USE )` | `ply:KeyDown( IN_USE )` |
| `PlayerLookTrace( id, 4096 ), then _TraceHit(), _TraceEndPos(), _TraceGetEnt()` | `local tr = ply:GetEyeTrace(), then tr.Hit, tr.HitPos, tr.Entity` |
| `_TraceLine( start, direction, length, ignore )` | `util.TraceLine( { start = a, endpos = b, filter = ent } )` |
| `_EntCreate( class )` | `ents.Create( class )` |
| `_EntPrecacheModel( model ), then _EntSetModel( id, model )` | `ent:SetModel( model )` |
| `_EntSetPos( id, pos ), _EntGetPos( id )` | `ent:SetPos( pos ), ent:GetPos()` |
| `_EntSetAngAngle( id, vector3( p, y, r ) )` | `ent:SetAngles( Angle( p, y, r ) )` |
| `_EntSetVelocity( id, v ), _EntGetVelocity( id )` | `ent:SetVelocity( v ), ent:GetVelocity()` |
| `_EntSetKeyValue( id, key, text )` | `ent:SetKeyValue( key, text )` |
| `_EntSpawn( id ), _EntActivate( id )` | `ent:Spawn(), ent:Activate()` |
| `_EntRemove( id )` | `ent:Remove()` |
| `_EntExists( id )` | `ent and ent:IsValid()` |
| `_EntGetType( id )` | `ent:GetClass()` |
| `_EntFire( id, input, value, delay )` | `ent:Fire( input, value, delay )` |
| `_EntFire( id, "color", "255 0 0", 0 )` | `ent:SetColor( 255, 0, 0, 255 )` |
| `_EntSetMaterial( id, material )` | `ent:SetMaterial( material )` |
| `_EntEmitSound( id, sound )` | `ent:EmitSound( sound )` |
| `_EntSetOwner( id, owner ), _EntSetParent( id, parent )` | `ent:SetOwner( owner ), ent:SetParent( parent )` |
| `_EntitiesFindByClass( class ), _EntitiesFindInSphere( pos, r )` | `ents.FindByClass( class ), ents.FindInSphere( pos, r )` |
| `_phys.EnableMotion( id, false ), _phys.SetMass( id, n ), _phys.ApplyForceCenter( id, v )` | `local phys = ent:GetPhysicsObject(), then phys:EnableMotion( false ), phys:SetMass( n ), phys:ApplyForceCenter( v )` |
| `function getAnimPrefix() return "pistol" end` | `self:SetWeaponHoldType( "pistol" )` |
| `function getPrimaryShotDelay() return 0.5 end` | `self.Weapon:SetNextPrimaryFire( CurTime() + 0.5 )` |
| `function getViewKick() return vector3( -1, 0, 0 ) end` | `ply:ViewPunch( Angle( -1, 0, 0 ) )` |
| `function getDamage() return 10 end, function getNumShotsPrimary() return 1 end, function getBulletSpread() return vector3( 0.02, 0.02, 0 ) end` | `self:FireBullets( bullet ), self:ShootBullet( ... )` |
| `_SWEPSetSound( MyIndex, "single_shot", sound )` | `self.Weapon:EmitSound( sound )` |
| `_SWEPUseAmmo( MyIndex, 0, 1 )` | `self:TakePrimaryAmmo( 1 )` |
| `_PlayerViewModelSequence( id, ACT_VM_HITCENTER )` | `self.Weapon:SendWeaponAnim( ACT_VM_HITCENTER )` |
| the number itself is the index | `ent:EntIndex()` |
| the variable Owner | `self.Owner, ent:GetOwner()` |
| `a Lua table with the entity number as key: my_data[ id ] = 5` | `ent:SetNetworkedInt( "name", 5 )` |
| draw on the screen of a player with _GModText and _GModRect from the server | umsg, usermessage and client files |
| `WeldEntities( a, b )` | `constraint.Weld( a, b, 0, 0, 0 )` |
| `_TraceAttack( victim, inflictor, attacker, n )` | `ent:TakeDamage( n, attacker, inflictor )` |
| `_EffectInit(), _EffectSetOrigin( pos ), _EffectDispatch( name )` | `local ed = EffectData(), ed:SetOrigin( pos ), util.Effect( name, ed )` |
| `_MakeDecal( number )` | `util.Decal( name, a, b )` |
| `_util.ScreenShake( pos, amp, freq, time, radius )` | `util.ScreenShake( pos, amp, freq, time, radius )` |
| `HookEvent( "eventPlayerSpawn", func )` | `hook.Add( "PlayerSpawn", "my_name", func )` |
| `AddTimer( seconds, times, func, ... )` | `timer.Create( name, seconds, times, func, ... )` |
| `HaltTimer( id )` | `timer.Remove( name )` |
| `AddThinkFunction( func )` | `hook.Add( "Think", "my_name", func )` |
| `CONCOMMAND( "name", function( id, args ) end )` | `concommand.Add( "name", function( ply, cmd, args ) end )` |
| `_GetConVar_Float( name )` | `GetConVarNumber( name )` |
| `_file.Read( path ), _file.Write( path, text )` | `file.Read( path ), file.Write( path, text )` |
| `_GModText_Start( font ) ... _GModText_Send( id, slot )` | draw.SimpleText in HUDPaint, on the client |
| `_GModRect_Start( material ) ... _GModRect_Send( id, slot )` | surface.DrawRect in HUDPaint, on the client |
| `_spawnmenu.AddItem( id, category, "+Name", command )` | weapons, entities and tools get into the menu by themselves |
| `vector3( x, y, z ), vecAdd( a, b ), vecMul( a, 5 ), vecLength( a )` | `Vector( x, y, z ), a + b, a * 5, a:Length()` |

## Where to read more

- The GMod 9 Lua docs: https://gmod9.github.io/lua-docs/
- GM9 Archive, a file archive with old gamemodes, scripts and maps to browse by hand: https://gm9.frag-net.com
- Real gamemodes: search GitHub for "zombiesurvival v4.5p 2007". They have no licence, so read them, do not copy them.
