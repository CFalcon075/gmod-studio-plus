-- A weapon for GMod 9. One file, plain functions, no SWEP table.
-- Left click shoots bullets. Right click throws a melon.
--
-- The game sets these for every weapon. You only read them:
--   MyIndex = number of this weapon, Owner = number of the player, CurrentTime = game time
--
-- This file runs in its own Lua. HookEvent, AddTimer, CONCOMMAND and AllPlayers do not exist here.

local MELON = "models/props_junk/watermelon01.mdl"

-- ---------------------------------------------------------------- what the weapon does

function onInit()
	_SWEPSetSound( MyIndex, "single_shot", "Weapon_Pistol.Single" )
end

function onThink()
end

function onPrimaryAttack()
	-- Nothing to do: getPrimaryScriptOverride() returns 0, so the game shoots by itself.
end

function onSecondaryAttack()
	if not _PlayerInfo( Owner, "alive" ) then return end

	local melon = _EntCreate( "prop_physics" )
	if melon <= 0 then return end -- 0 or less means that it failed

	local direction = _PlayerGetShootAng( Owner )

	_EntPrecacheModel( MELON )
	_EntSetModel( melon, MELON )
	_EntSetPos( melon, vecAdd( _PlayerGetShootPos( Owner ), vecMul( direction, 40 ) ) )
	_EntSetOwner( melon, Owner ) -- does not hit the player who throws it
	_EntSpawn( melon )

	_phys.ApplyForceCenter( melon, vecMul( direction, 4000 ) )
	_EntEmitSound( Owner, "Weapon_Crowbar.Single" )

	_EntFire( melon, "kill", "", 10 ) -- remove it after 10 seconds
end

function onReload()
	return true -- true = reload now
end

function onPickup( playerid )
end

function onDrop( playerid )
end

function onRemove()
end

-- ---------------------------------------------------------------- name, models and place in the weapon menu

function getClassName() return "weapon_template" end
function getPrintName() return "Template Weapon" end
function getViewModel() return "models/weapons/v_pistol.mdl" end
function getWorldModel() return "models/weapons/w_pistol.mdl" end
function getAnimPrefix() return "pistol" end -- pistol, smg, ar2, shotgun, rpg, phys, crossbow, melee, slam, grenade
function getHUDMaterial() return "gmod/SWEP/default" end
function getDeathIcon() return "swep_default" end
function getWeaponSwapHands() return false end
function getWeaponFOV() return 55 end
function getWeaponSlot() return 1 end
function getWeaponSlotPos() return 8 end -- must differ from other weapons in the same slot, 0 to 7 are often taken
function getFiresUnderwater() return true end
function getReloadsSingly() return false end

-- ---------------------------------------------------------------- left click

function getDamage() return 12 end
function getPrimaryShotDelay() return 0.2 end
function getPrimaryIsAutomatic() return false end
function getBulletSpread() return vector3( 0.02, 0.02, 0.02 ) end
function getViewKick() return vector3( -0.5, 0, 0 ) end
function getViewKickRandom() return vector3( 0.3, 0.3, 0 ) end
function getNumShotsPrimary() return 1 end
function getPrimaryAmmoType() return "pistol" end
function getMaxClipPrimary() return 18 end -- without ammo write 1, not -1, and ammo type "none"
function getDefClipPrimary() return 54 end
function getTracerFreqPrimary() return 1 end
function getPrimaryScriptOverride() return 0 end -- 0 = the game shoots, 1 = sound and flash only, 2 = animation only, 3 = nothing

-- ---------------------------------------------------------------- right click

function getSecondaryShotDelay() return 1 end
function getSecondaryIsAutomatic() return false end
function getSecondaryAmmoType() return "none" end
function getMaxClipSecondary() return -1 end -- no clip. For right click -1 is fine
function getDefClipSecondary() return -1 end
function getSecondaryScriptOverride() return 3 end
