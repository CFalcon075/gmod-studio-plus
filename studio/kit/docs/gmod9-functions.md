# GMod 9 function list

Every engine function of GMod 9 that is written down anywhere. For how to use them, read [gmod9.md](gmod9.md) first.

- **Seen** = found in real GMod 9 scripts that were read for this kit (218 of 267). The others are in the old lists only.
- `[ ]` = may be left out. `playerid` and `entid` are plain numbers. Vectors are made with `vector3( x, y, z )`.
- Source: [G9DOC], the GMod 9 Lua docs (licence WTFPL), checked against a copy of the old wiki list [G9WIKI]. Both lists have the same functions, except for a few spelling mistakes that are corrected here. See [sources.md](sources.md).

## Players

| Function | What it does | Seen |
|---|---|---|
| `_PlayerShowScoreboard( playerid )` | Show the scoreboard to this player. | yes |
| `_PlayerSetSprint( playerid, bool )` | Allow sprinting or not. | yes |
| `_PlayerFreeze( playerid, bool )` | Freeze the player, or let go. | yes |
| `_PlayerGetShootPos( playerid )` | Where the shots of the player start (eye position). | yes |
| `_PlayerGetShootAng( playerid )` | Direction the player looks, as a forward vector. | yes |
| `_PlayerGetActiveWeapon( playerid )` | Entity number of the weapon in hand. | yes |
| `_PlayerKill( playerid )` | Kill the player. | yes |
| `_PlayerGiveAmmo( playerid, amount, ammotype, playsounds )` | Give ammo. `playsounds` is true or false. | yes |
| `_PlayerRespawn( playerid )` | Spawn the player again. | yes |
| `_PlayerSetDrawTeamCircle( playerid, bool )` | Draw the team circle or not. | yes |
| `_PlayerInfo( playerid, request )` | One fact about a player, see the list below. | yes |
| `_PlayerChangeTeam( playerid, teamid )` | Change the team. | yes |
| `_PlayerSetModel( playerid, model )` | Change the model. | yes |
| `_PlayerGetRandomAllowedModel()` | A random allowed player model. | yes |
| `_PlayerSetHealth( playerid, health )` | Set the health. | yes |
| `_PlayerSetArmor( playerid, armor )` | Set the armor. | yes |
| `_PlayerSetMaxSpeed( playerid, speed )` | Set the highest speed. | yes |
| `_PlayerAddScore( playerid, score )` | Add to the score, can be negative. | yes |
| `_PlayerSetScore( playerid, score )` | Set the score. | yes |
| `_PlayerAddDeath( playerid, score )` | Add to the deaths, can be negative. | yes |
| `_PlayerGiveItem( playerid, item )` | Give an item or built-in weapon, such as `"weapon_pistol"`. | yes |
| `_PlayerGiveSWEP( playerid, script )` | Give a scripted weapon. `script` is the path below `lua/`, such as `"weapons/my_pack/weapon_x.lua"`. | yes |
| `_PlayerRemoveAllWeapons( playerid )` | Take all weapons away. | yes |
| `_PlayerRemoveWeapon( playerid, item )` | Take one weapon away. | yes |
| `_PlayerAllowDecalPaint( playerid )` | Let the player spray again at once. | yes |
| `_PlayerSetDrawViewModel( playerid, bool )` | Show the hands and weapon or not. | yes |
| `_PlayerSelectWeapon( playerid, item )` | Switch to a weapon. | yes |
| `_PlayerSetDrawWorldModel( playerid, bool )` | Show the weapon to others or not. | yes |
| `_PlayerOption( playerid, callback, timeout )` | Let the player pick a number. `callback` is the **name** of a global function as text; it gets `( playerid, number, seconds )`. | yes |
| `_PlayerSetVecView( playerid, vector )` | Eye height when standing, normally (0, 0, 64). | yes |
| `_PlayerIsKeyDown( playerid, key )` | True while the key is down. `key` is an `IN_` number. | yes |
| `_PlayerSpectatorStart( playerid, mode )` | Start spectating. `mode` is an `OBS_MODE_` number. | yes |
| `_PlayerSpectatorTarget( playerid, target )` | Whom to watch. | yes |
| `_PlayerSpectatorEnd( playerid )` | Stop spectating. | yes |
| `_PlayerSetVecDuck( playerid, vector )` | Eye height when crouching, normally (0, 0, 24). | yes |
| `_ScreenText( playerid, message, x, y, r, g, b, a, fadeid, fadeout, holdtime, effect, channel )` | Text on the screen. `effect` 0-2, `channel` 0-5. | yes |
| `_PrintMessage( playerid, type, message )` | Message for one player. Types: `HUD_PRINTNOTIFY`, `HUD_PRINTCONSOLE`, `HUD_PRINTTALK`, `HUD_PRINTCENTER`. | yes |
| `_PrintMessageAll( type, message )` | The same for everyone. | yes |
| `_PlayerPreferredModel( playerid )` | The model the player chose, or an empty text if it is not valid. | yes |
| `_PlayerSilentKill( playerid [, respawn_time, dissolve] )` | Kill without a message. | yes |
| `_PlayerDetonateTripmines( playerid )` | Set off the player's tripmines. |  |
| `_PlayerHolsterWeapon( playerid )` | Put the weapon away. | yes |
| `_PlayerSetFOV( playerid, fov, time )` | Set the field of view. | yes |
| `_PlayerSetFlashlight( playerid, state )` | Flashlight on or off. | yes |
| `_PlayerStopZooming( playerid )` | End the zoom. | yes |
| `_PlayerSetChaseCamDistance( playerid, distance )` | Distance of the chase camera. | yes |
| `_PlayerLockInPlace( playerid, bool )` | Hold the player in place, or let go. | yes |
| `_PlayerRemoveAllAmmo( playerid )` | Take all ammo away. | yes |
| `_PlayerDisableAttack( playerid, bool )` | Block the attack keys. | yes |
| `_PlayerShowCrosshair( playerid, bool )` | Show or hide the crosshair. |  |
| `_PlayerEnableSprint( playerid, bool )` | Allow sprinting. | yes |
| `_PlayerViewModelSequence( playerid, sequence )` | Play an animation of the weapon in hand, an `ACT_VM_` number. Returns its length in seconds. | yes |
| `_PlayerGetLimit( playerid, limit )` | Read a limit of this player. |  |
| `_PlayerSetAnimation( playerid, sequence )` | Play a player animation, a `PLAYER_` number. |  |
| `_PlayerSetWeaponSequence( playerid, sequence )` | Play a weapon activity, an `ACT_VM_` number. | yes |
| `_PlayerIsCrouching( playerid )` | True if the player crouches. |  |
| `_PlayerUseVehicle( playerid, vehicle )` | Put the player into a vehicle. |  |
| `_PlayerGod( playerid, bool )` | God mode on or off. | yes |
| `_PlayerHasWeapon( playerid, item )` | True if the player has this weapon. |  |
| `_PlayerWeaponTranslateSequence( playerid, sequence )` | Let the weapon choose how to act out a sequence. |  |
| `_player.ShowPanel( playerid, name, show )` | Show or hide a panel by name. | yes |
| `_player.SetContextMenu( playerid, name )` | Set the context menu. |  |
| `_player.GetFlashlight( player )` | True if the flashlight is on. | yes |
| `_player.SetFlashlight( player, on )` | Flashlight on or off. |  |
| `_player.LastHitGroup( player )` | Where the player was hit last, a `HITGROUP_` number. | yes |
| `_player.ShouldDropWeapon( player, bool )` | Should the weapon drop on death? | yes |

`_PlayerInfo( playerid, request )` knows these requests: `"name"`, `"connected"`, `"alive"`, `"health"`, `"armor"`, `"team"`, `"kills"`, `"deaths"`, `"ping"`, `"packetloss"`, `"networkid"` (the SteamID), `"weapon"` (class name), `"model"`, `"entindex"`.

## Entities

| Function | What it does | Seen |
|---|---|---|
| `_EntSetMaterial( entid, material_filename )` | Set the material. | yes |
| `_EntSetGravity( entid, gravity )` | Set the gravity of one entity. |  |
| `_EntGetType( entid )` | Class name of the entity. | yes |
| `_EntGetByName( name )` | Entity with this target name, or 0. | yes |
| `_EntGetPos( entid )` | Position as a vector3. | yes |
| `_EntEmitSound( entid, filename )` | Play a sound from the entity. | yes |
| `_EntEmitSoundEx( entid, filename, volume_multiplier, pitch_multiplier )` | Play a sound from the entity. | yes |
| `_EntSetPos( entid, pos )` | Set the position. | yes |
| `_EntGetVelocity( entid )` | Speed as a vector3. | yes |
| `_EntSetVelocity( entid, velocity )` | Set the speed. Works on players. | yes |
| `_EntGetForwardVector( entid )` | Forward direction. | yes |
| `_EntGetRightVector( entid )` | Right direction. | yes |
| `_EntGetUpVector( entid )` | Up direction. | yes |
| `_EntFire( entid, action, value, delay )` | Send an input, like the console command ent_fire. | yes |
| `_EntCreate( entname )` | Create an entity and return its number. It is not in the world until `_EntSpawn`. Below 1 means it failed. | yes |
| `_EntSpawn( entid )` | Put the entity into the world. | yes |
| `_EntActivate( entid )` | Activate it. Some entities need this after `_EntSpawn`. | yes |
| `_EntSetKeyValue( entid, key, value )` | Set a key value as text, before `_EntSpawn`. | yes |
| `_EntSetModel( ent, model_name )` | Set the model. Call `_EntPrecacheModel` first. | yes |
| `_EntSetOwner( ent, ownerid )` | Set the owner. The entity does not collide with its owner. | yes |
| `_EntGetOwner( ent )` | Read the owner. | yes |
| `_EntRemove( entid )` | Remove the entity. | yes |
| `_EntExists( entid )` | True if this entity number is in use. | yes |
| `_EntPrecacheModel( model_name )` | Load a model. Needed before `_EntSetModel`. | yes |
| `_EntSetAng( entid, forward_vector )` | Set the direction, given as a **forward vector**. | yes |
| `_EntSetAngAngle( entid, angle )` | Set the angle, given as pitch, yaw, roll in a vector3. | yes |
| `_EntGetAng( entid )` | Direction as a forward vector. | yes |
| `_EntGetAngAngle( entid )` | Angle as pitch, yaw, roll in a vector3. | yes |
| `_EntGetModel( entid )` | Model file name. | yes |
| `_EntitiesFindByClass( classname )` | Table of entity numbers, or nil if there are none. | yes |
| `_EntitiesFindInSphere( position, radius )` | Table of entity numbers inside a ball. | yes |
| `_EntitiesFindByName( targetname )` | Table of entity numbers, or nil if there are none. | yes |
| `_EntityGetPhysicsAttacker( entid )` | Who gets the kill for this object. | yes |
| `_EntitySetPhysicsAttacker( entid, attacker )` | Who gets the kill when this object hits someone. | yes |
| `_EntSetGroundEntity( entity, groundentity )` | Set what the entity stands on, -1 for nothing. | yes |
| `_EntGetGroundEntity( entity )` | What the entity stands on. | yes |
| `_EntSetMoveType( entity, type )` | Set the `MOVETYPE_`. | yes |
| `_EntGetMoveType( entity )` | Read the `MOVETYPE_`. | yes |
| `_EntSetMoveCollide( entity, type )` | Set the `MOVECOLLIDE_`. | yes |
| `_EntGetMoveCollide( entity )` | Read the `MOVECOLLIDE_`. | yes |
| `_EntSetSolid( entity, type )` | Set the `SOLID_`. | yes |
| `_EntGetSolid( entity )` | Read the `SOLID_`. | yes |
| `_EntSetCollisionGroup( entity, group )` | Set the `COLLISION_GROUP_`. | yes |
| `_EntGetCollisionGroup( entity )` | Read the `COLLISION_GROUP_`. | yes |
| `_EntGetWaterLevel( entity )` | 0 = dry, 3 = fully under water. | yes |
| `_EntSetActivity( entid, sequence )` | Play an activity. NPCs only. | yes |
| `_EntGetDisposition( npc, entity )` | What an NPC thinks of an entity, a `D_` number. | yes |
| `_EntSetParent( entid, parent [, attachment] )` | Fix it to another entity. | yes |
| `_EntGetParent( entid )` | Read the parent. | yes |
| `_EntGetName( entid )` | Read the target name. | yes |
| `_EntSetName( entid, name )` | Set the target name. | yes |
| `_EntSetMaxHealth( entid, health )` | Set the highest health. | yes |
| `_EntGetMaxHealth( entid )` | Read the highest health. | yes |

## Effects

| Function | What it does | Seen |
|---|---|---|
| `_EffectInit()` | Begin a new effect. | yes |
| `_EffectSetOrigin( vector )` | Where it is. | yes |
| `_EffectSetAngles( vector )` | Angle. |  |
| `_EffectSetNormal( vector )` | Direction. | yes |
| `_EffectSetStart( vector )` | Start point, for lines and tracers. | yes |
| `_EffectSetEnt( entid )` | Entity it belongs to. | yes |
| `_EffectSetFlags( int )` | Flags. | yes |
| `_EffectSetScale( float )` | Size. | yes |
| `_EffectSetMagnitude( float )` | Strength. | yes |
| `_EffectSetRadius( float )` | Radius. | yes |
| `_EffectSetAttachIndex( int )` | Attachment number. |  |
| `_EffectDispatch( name )` | Show it. Takes the effect name, for example `"cball_explode"`. | yes |

## Files

| Function | What it does | Seen |
|---|---|---|
| `_file.Exists( filename )` | True if the file exists. | yes |
| `_file.Read( filename )` | Whole file as text. | yes |
| `_file.Write( filename, string )` | Write a text to a file. | yes |
| `_file.CreateDir( folder )` | Create a folder, with the folders above it. |  |
| `_file.IsDir( folder )` | True if it is a folder. | yes |
| `_file.Find( wildcard )` | Table of file names, for example `_file.Find( "maps/*.bsp" )`. The list also holds `.` and `..`. | yes |
| `_file.Delete( filename )` | Delete a file. | yes |
| `_file.Rename( before, after )` | Rename a file. |  |
| `_ForceFileConsistency( filename )` | Clients must have the same file as the server. Call it after precaching. | yes |

## Game and server

| Function | What it does | Seen |
|---|---|---|
| `_StartNextLevel( [map] )` | Go to the next map. | yes |
| `_GetNextMap()` | Name of the next map. |  |
| `_GetCurrentMap()` | Name of this map. | yes |
| `_GetRule( rule_string )` | Read a game rule. | yes |
| `_ServerCommand( command )` | Run a console command. The text must end with `\n`. | yes |
| `_GameSetTargetIDRules( int_rule )` | Who sees names when looking at players, a `TRGTID_` number. | yes |
| `_PluginMsg( playerid, title, message, time, r, g, b, a, level )` | Send a plugin message. |  |
| `_PluginText( playerid, title, message, time, r, g, b, a, level )` | Send a plugin text. |  |
| `_GetConVar_Float( name )` | Read a server setting as a number. | yes |
| `_GetConVar_String( name )` | Read a server setting as text. | yes |
| `_GetConVar_Bool( name )` | Read a server setting as true or false. |  |
| `_GetClientConVar_String( playerid, name )` | Read a setting of one player as text. | yes |
| `_CurTime()` | Seconds since the map started. | yes |
| `_MaxPlayers()` | Number of player slots. | yes |
| `_RunString( code )` | Run Lua text in the main script. A weapon needs this to reach timers and events. | yes |
| `_GetModPath()` | Path of the gmod9 folder on the server, without a slash at the end. |  |
| `_IsDedicatedServer()` | True on a dedicated server. | yes |
| `_Msg( message )` | Print to the console. End the text with `\n`. | yes |
| `_OpenScript( filename )` | Run another script. The path is below `lua/`. | yes |
| `_ALERT( message )` | Used inside Lua itself for error text. | yes |
| `_IsLinux()` | True on a Linux server. Old, but real gamemodes use it. | yes |

## Traces

| Function | What it does | Seen |
|---|---|---|
| `_TraceAttack( victim, inflictor, attacker, amount )` | Do damage to what the last trace hit. | yes |
| `_TraceSetCollisionGroup( group )` | Set the collision group for the next trace. | yes |
| `_TraceSetMask( group )` | Set the `MASK_` for the next trace. | yes |
| `_TraceLine( start, direction, length [, ignore] )` | Shoot an invisible line. `direction` is a forward vector, `length` a number. | yes |
| `_TraceEndPos()` | Where the last trace ended. | yes |
| `_TraceFraction()` | How far the last trace got, 0 to 1. | yes |
| `_TraceHitWorld()` | True if it hit the map. | yes |
| `_TraceHitNonWorld()` | True if it hit an entity. | yes |
| `_TraceHit()` | True if the last trace hit something. | yes |
| `_TraceGetEnt()` | Entity number that was hit, 0 for none. | yes |
| `_TraceGetSurfaceNormal()` | Direction the hit surface faces. | yes |
| `_TraceDidHitSky()` | True if it hit the sky. | yes |
| `_TraceDidHitHitbox()` | True if it hit a body part. | yes |
| `_TraceGetTexture()` | Texture name of the hit surface. `**studio**` means a model. | yes |
| `_TraceDidHitWater()` | True if it hit water. | yes |
| `_MakeDecal( decal )` | Put a decal where the last trace hit. Takes a decal **number**, for example 46 to 51 for blood in real scripts. | yes |

## Sounds

| Function | What it does | Seen |
|---|---|---|
| `_PlaySound( sound_name )` | Play a sound for everyone. | yes |
| `_PlaySoundPlayer( playerid, sound_name )` | Play a sound for one player. | yes |

## Text on the screen

| Function | What it does | Seen |
|---|---|---|
| `_GModText_Start( font_name )` | Begin a text. Takes a font name. | yes |
| `_GModText_SetPos( x, y )` | Place on the screen as a part of it, 0 to 1. -1 = middle. | yes |
| `_GModText_AllowOffscreen( bool )` | Let the text leave the screen. | yes |
| `_GModText_SetEntity( entid )` | Entity to hover over. | yes |
| `_GModText_SetColor( r, g, b, a )` | Colour, 0 to 255 each. | yes |
| `_GModText_SetTime( duration, fadein, fadeout )` | How long it stays and fades, in seconds. | yes |
| `_GModText_SetDelay( delay )` | Wait this many seconds first. | yes |
| `_GModText_SetText( text )` | The text. | yes |
| `_GModText_SetAdditive( bool )` | Additive drawing on or off. | yes |
| `_GModText_SetEntityOffset( vector )` | Offset from that entity. | yes |
| `_GModText_Send( playerid, index )` | Send it. Player 0 = everyone. `index` is the slot that the text fills. | yes |
| `_GModText_Hide( playerid, index [, fade_time, delay] )` | Hide one text. | yes |
| `_GModText_HideAll( playerid )` | Hide all texts. | yes |
| `_GModText_SendAnimate( playerid, index, length, ease )` | Move from the last sent values to the new ones. | yes |

## Rectangles on the screen

| Function | What it does | Seen |
|---|---|---|
| `_GModRect_Start( material )` | Begin a rectangle. Takes a material name. | yes |
| `_GModRect_SetPos( x, y, width, height )` | Place and size as parts of the screen, 0 to 1. | yes |
| `_GModRect_SetEntity( entid )` | Entity to hover over. | yes |
| `_GModRect_SetColor( r, g, b, a )` | Colour, 0 to 255 each. | yes |
| `_GModRect_SetTime( duration, fadein, fadeout )` | How long it stays and fades, in seconds. | yes |
| `_GModRect_SetDelay( delay )` | Wait this many seconds first. | yes |
| `_GModRect_SetAdditive( bool )` | Additive drawing on or off. |  |
| `_GModRect_SetEntityOffset( vector )` | Offset from that entity. | yes |
| `_GModRect_Send( playerid, index )` | Send it. Player 0 = everyone. `index` is the slot. | yes |
| `_GModRect_SendAnimate( playerid, index, length, ease )` | Move from the last sent values to the new ones. | yes |
| `_GModRect_Hide( playerid, index [, fade_time, delay] )` | Hide one rectangle. | yes |
| `_GModRect_HideAll( playerid )` | Hide all rectangles. |  |

## Pictures in the world

| Function | What it does | Seen |
|---|---|---|
| `_GModQuad_Hide( playerid, index [, fade_time, delay] )` | Hide one picture. |  |
| `_GModQuad_HideAll( playerid )` | Hide all pictures. |  |
| `_GModQuad_Start( material )` | Begin a flat picture in the world. Takes a material name. |  |
| `_GModQuad_SetVector( corner, vector )` | Place of one corner, 0 to 3. |  |
| `_GModQuad_SetTimings( delay, fadein, life, fadeout )` | Times in seconds. |  |
| `_GModQuad_SetEntity( entityid )` | Entity to follow. |  |
| `_GModQuad_Send( playerid, index )` | Send it. Player 0 = everyone. |  |
| `_GModQuad_SendAnimate( playerid, index, length, ease )` | Move from the last sent values to the new ones. |  |

## Game events

| Function | What it does | Seen |
|---|---|---|
| `_gameevent.Start( name )` | Start a (fake) game event. | yes |
| `_gameevent.SetString( name, value )` | Set a text value. | yes |
| `_gameevent.SetInt( name, value )` | Set a number value. | yes |
| `_gameevent.Fire()` | Send it. | yes |

## Spawn menu

| Function | What it does | Seen |
|---|---|---|
| `_spawnmenu.AddItem( playerid, category, name, command )` | Add a line. `name` with `@` in front is a heading, with `+` a button. `command` is the console command it runs. | yes |
| `_spawnmenu.RemoveCategory( playerid, category )` | Remove a category. | yes |
| `_spawnmenu.RemoveAll( playerid )` | Remove everything that was added for this player. | yes |
| `_spawnmenu.SetCategory( playerid, category )` | Open a category. |  |

## NPCs

| Function | What it does | Seen |
|---|---|---|
| `_SetDefaultRelationship( class, other_class, disposition )` | What a whole class thinks of another class. |  |
| `_npc.ExitScriptedSequence( ent )` | End a scripted sequence. |  |
| `_npc.SetSchedule( ent, sched )` | Give an NPC a `SCHED_` number. |  |
| `_npc.SetLastPosition( ent, vector )` | Set the place an NPC should go to. |  |
| `_npc.AddRelationship( ent, other, disposition, priority )` | What one NPC thinks of another entity. |  |

## Physics

| Function | What it does | Seen |
|---|---|---|
| `_phys.EnableMotion( entid, bool )` | false freezes the object. | yes |
| `_phys.EnableDrag( entid, bool )` | Air drag on or off. | yes |
| `_phys.EnableGravity( entid, bool )` | Gravity on or off. | yes |
| `_phys.EnableCollisions( entid, bool )` | Collisions on or off. | yes |
| `_phys.GetMass( entid )` | Read the mass. | yes |
| `_phys.SetMass( entid, mass )` | Set the mass. | yes |
| `_phys.Sleep( entid )` | Let the object rest. | yes |
| `_phys.Wake( entid )` | Wake a resting object. | yes |
| `_phys.IsAsleep( entid )` | True if the object rests. | yes |
| `_phys.HasPhysics( entid )` | True if the entity has physics. | yes |
| `_phys.ConstraintSetEnts( constraint, entity_1, entity_2 )` | Set the two entities of a constraint. |  |
| `_phys.ApplyForceCenter( entid, force )` | Push the object. `force` is a vector3. | yes |
| `_phys.ApplyForceOffset( entid, force, worldpos )` | Push the object at a point in the world. | yes |
| `_phys.ApplyTorqueCenter( entid, force )` | Turn the object. | yes |

## Teams

| Function | What it does | Seen |
|---|---|---|
| `_TeamAddScore( teamid, score )` | Add to the team score. | yes |
| `_TeamSetScore( teamid, score )` | Set the team score. | yes |
| `_TeamNumPlayers( teamid )` | Number of players in the team. | yes |
| `_TeamCount()` | Number of teams. | yes |
| `_TeamScore( teamid )` | Score of the team. | yes |
| `_TeamSetName( teamid, name )` | Set the team name. | yes |

## Utilities

| Function | What it does | Seen |
|---|---|---|
| `_util.PlayerByName( name )` | Player number for a name. |  |
| `_util.PlayerByUserId( userid )` | Player number for a user id. |  |
| `_util.EntsInBox( min, max )` | Entities inside a box. |  |
| `_util.DropToFloor( ent )` | Put an entity on the floor. | yes |
| `_util.ScreenShake( pos, amp, frequency, duration, radius )` | Shake the screen of players near `pos`. | yes |
| `_util.PointAtEntity( ent1, ent2 )` | Turn one entity to face another. |  |

## Scripted weapons

| Function | What it does | Seen |
|---|---|---|
| `_WeaponScriptedAssign( weapon, script )` | Give a script to a scripted weapon. |  |
| `_SWEPSetSound( weapon, action, sound )` | Set a sound, for example `_SWEPSetSound( MyIndex, "single_shot", "Weapon_Pistol.Single" )`. | yes |
| `_SWEPUseAmmo( weapon, clip, amount )` | Take ammo out of clip 0 or 1. | yes |
| `_SWEPUpdateVariables( weapon )` | Read the `get...` settings again after they changed. | yes |
| `_SWEPRunString( weapon, code )` | Run Lua text inside one weapon. | yes |
| `_swep.GetClipAmmo( weapon, clip )` | Ammo in clip 0 or 1. | yes |
| `_swep.SetClipAmmo( weapon, clip, amount )` | Set the ammo in clip 0 or 1. |  |
| `_swep.GetDeathIcon( weapon )` | Name of the death icon. | yes |

## Built-in weapons

| Function | What it does | Seen |
|---|---|---|
| `_WeaponSetModel( weapon_name, model_type, model_name )` | Change the model. |  |
| `_WeaponSetSlot( weapon_name, slot, pos )` | Change the slot. |  |
| `_WeaponSetSound( weapon_name, action, sound )` | Change a sound. |  |
| `_WeaponSetFOV( weapon_name, fov )` | Change the size of the weapon on the screen. |  |
| `_WeaponFlipHands( weapon_name, bool )` | Left or right hand. | yes |
| `_WeaponSetDamage( weapon_name, damage )` | Damage of one bullet. |  |
| `_WeaponSetup( weapon_name, anim_prefix, clip_size_1, clip_size_2, default_ammo_1, default_ammo_2, primary_ammo, secondary_ammo )` | Set hold type, clips and ammo of a built-in weapon. |  |

## Helpers written in Lua

The game ships these in `lua/includes/`. The last column says if a **weapon script** has them too. [G9LUA]

| Function | What it does | In weapons |
|---|---|---|
| `Msg( text )` | The same as `_Msg`, but takes any value. | yes |
| `AddTimer( delay, times, function, ... )` | Run a function later. `times` 0 = forever. Extra values go to the function. Returns a number for `HaltTimer`. |  |
| `HaltTimer( id )` | Stop a timer. |  |
| `AddThinkFunction( function )` | Run a function every frame. |  |
| `HookEvent( name, function )` | Run a function after an event. Returns a number for `UnHookEvent`. What the function returns is **ignored**. |  |
| `UnHookEvent( id )` | Undo `HookEvent`. |  |
| `CONCOMMAND( name, function [, help] )` | Add a console command. The function gets `( playerid, args )`; `args` is one text. |  |
| `PlayerLookTrace( playerid, length )` | Trace where the player looks. Then read the result with `_Trace...`. | yes |
| `WeldEntities( ent1, ent2 )` | Weld two entities. Returns the number of the weld. | yes |
| `ToMinutesSeconds( seconds )` | 90 becomes `1:30`. | yes |
| `ToMinutesSecondsMilliseconds( seconds )` | The same with milliseconds. | yes |
| `tprint( table [, indent, done] )` | Print a whole table to the console. | yes |
| `AllPlayers( function )` | Call the function for every connected player. |  |
| `IsPlayer( entid )` | True if this number is a player slot. |  |
| `IsPlayerOnline( playerid )` | True if this player is connected. |  |
| `PlayerMove( playerid, vector )` | Move a player by a vector. |  |
| `PlayerFreezeAll( bool )` | Freeze everyone, or let go. |  |
| `PlayerSpawnAll()` | Spawn everyone. |  |
| `PlayerKillAll()` | Kill everyone. |  |
| `PlayerInfoLine( playerid )` | Print facts about one player. |  |
| `PlayerList()` | Print facts about all players. |  |
| `vector3( x, y, z )` | A new vector with `.x`, `.y`, `.z`. Calculate with `vecAdd` and the others below; real scripts never use `+` or `*` on it. | yes |
| `vecAdd( a, b )` | a + b | yes |
| `vecSub( a, b )` | a - b | yes |
| `vecMul( a, b )` | a times a number, or times a vector3, part by part. | yes |
| `vecLength( a )` | Length. | yes |
| `vecNormalize( a )` | Same direction, length 1. | yes |
| `vecDotProduct( a, b )` | Dot product, a number. | yes |
| `vecCrossProduct( a, b )` | Cross product, a vector3. | yes |
| `vecString( a )` | Text such as `1.00 2.00 3.00` for key values. | yes |

Old names such as `_PhysSetMass` and `_PhysApplyForce` still work in 9.0.4, but the game's own files say that they will go away. Use `_phys.SetMass` and `_phys.ApplyForceCenter`.

## Constants

The game defines 1090 constants. All names are in `tools/data/gmod9_api_names.json` under `constants`. The useful groups:

| Group | For |
|---|---|
| `HUD_PRINTNOTIFY` 1, `HUD_PRINTCONSOLE` 2, `HUD_PRINTTALK` 3, `HUD_PRINTCENTER` 4 | `_PrintMessage` |
| `IN_ATTACK`, `IN_ATTACK2`, `IN_JUMP`, `IN_DUCK`, `IN_USE`, `IN_RELOAD`, `IN_SPEED`, `IN_FORWARD`, `IN_BACK`, `IN_MOVELEFT`, `IN_MOVERIGHT` | keys |
| `ACT_VM_PRIMARYATTACK`, `ACT_VM_HITCENTER`, `ACT_VM_MISSCENTER`, `ACT_VM_RELOAD`, `ACT_VM_DRAW`, `ACT_VM_IDLE` | weapon animations |
| `TEAM_BLUE` 2, `TEAM_YELLOW` 3, `TEAM_GREEN` 4, `TEAM_RED` 5 | teams |
| `MOVETYPE_...`, `SOLID_...`, `COLLISION_GROUP_...`, `MASK_...`, `HITGROUP_...` | entities and traces |
| `D_HT` 1 hate, `D_FR` 2 fear, `D_LI` 3 like, `D_NU` 4 neutral, `SCHED_...` | NPCs |
| `OBS_MODE_...`, `TRGTID_...`, `PLAYER_...` | spectating, names on the HUD, player animations |
