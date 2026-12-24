-- A server script for GMod 9. Every file in lua/init/ runs when a map starts.
-- It greets players, adds a console command and shows how to use a timer.
--
-- Entities and players are numbers. Functions of the game start with _

local WEAPON = "weapons/gmod9_template/weapon_template.lua"
local TEXT_SLOT = 730 -- any number, but not one that another script uses

gmod9_template = {} -- one table for everything, so that names do not clash

-- Show a line in the middle of one player's screen for some seconds.
function gmod9_template.show( playerid, text, seconds )
	_GModText_Start( "Default" )
	_GModText_SetPos( -1, 0.3 ) -- -1 = centre
	_GModText_SetColor( 255, 220, 80, 255 )
	_GModText_SetTime( seconds, 0.3, 0.5 )
	_GModText_SetText( text )
	_GModText_Send( playerid, TEXT_SLOT )
end

function gmod9_template.greet( playerid )
	if not IsPlayerOnline( playerid ) then return end
	gmod9_template.show( playerid, "Hello " .. _PlayerInfo( playerid, "name" ) .. "!", 4 )
	_PrintMessage( playerid, HUD_PRINTTALK, "Type template_weapon in the console to get the weapon." )
end

-- Runs after the game's own event. What it returns is ignored.
HookEvent( "eventPlayerInitialSpawn", function( playerid )
	AddTimer( 3, 1, gmod9_template.greet, playerid ) -- after 3 seconds, once
end )

-- Console: template_weapon
CONCOMMAND( "template_weapon", function( playerid, args )
	if not IsPlayerOnline( playerid ) or not _PlayerInfo( playerid, "alive" ) then return end
	_PlayerGiveSWEP( playerid, WEAPON )
end, "Gives you the template weapon." )

-- Console: template_push 500   Pushes the thing you look at.
CONCOMMAND( "template_push", function( playerid, args )
	if not IsPlayerOnline( playerid ) then return end

	local force = tonumber( args ) or 500 -- args is one text, not a table
	force = math.max( 0, math.min( 5000, force ) )

	PlayerLookTrace( playerid, 4096 )
	if not _TraceHitNonWorld() then return end

	local prop = _TraceGetEnt()
	if IsPlayer( prop ) or not _phys.HasPhysics( prop ) then return end

	_phys.Wake( prop )
	_phys.ApplyForceCenter( prop, vecMul( _PlayerGetShootAng( playerid ), force * _phys.GetMass( prop ) ) )
end, "template_push <force>: pushes the prop you look at." )
