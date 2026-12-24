SWEP.Author				= "Example Mod"
SWEP.Contact			= ""
SWEP.Purpose			= "Pushes things away with the force of a bounce pad"
SWEP.Instructions		= "Left click: push what you look at. Right click near a wall or floor: throw yourself back."
SWEP.Category			= "Bounce Pad Kit"

SWEP.Spawnable			= true
SWEP.AdminSpawnable		= true

SWEP.ViewModel			= "models/weapons/v_pistol.mdl"
SWEP.WorldModel			= "models/weapons/w_pistol.mdl"

SWEP.Primary.ClipSize		= -1
SWEP.Primary.DefaultClip	= -1
SWEP.Primary.Automatic		= false
SWEP.Primary.Ammo			= "none"

SWEP.Secondary.ClipSize		= -1
SWEP.Secondary.DefaultClip	= -1
SWEP.Secondary.Automatic	= false
SWEP.Secondary.Ammo			= "none"

local PushSound = Sound( "weapons/physcannon/superphys_launch1.wav" )

local PushSpeed = 800
local PushRange = 1500
local JumpSpeed = 500
local JumpRange = 120

function SWEP:Initialize()

	-- Early builds have this function on the server only, so look before calling it.
	if ( self.SetWeaponHoldType ) then
		self:SetWeaponHoldType( "pistol" )
	end

end

function SWEP:Reload()
end

function SWEP:Think()
end

-- Sound, animation and sparks, the same for both buttons.
function SWEP:PushEffect( tr )

	self.Weapon:EmitSound( PushSound )
	self:ShootEffects()

	local fx = EffectData()
	fx:SetOrigin( tr.HitPos )
	fx:SetNormal( tr.HitNormal )
	fx:SetStart( Vector( 255, 220, 80 ) )
	util.Effect( "bounce_pad_burst", fx )

end

function SWEP:PrimaryAttack()

	self.Weapon:SetNextPrimaryFire( CurTime() + 0.5 )

	local tr = self.Owner:GetEyeTrace()
	self:PushEffect( tr )

	if ( !SERVER ) then return end

	local ent = tr.Entity
	if ( !ent or !ent:IsValid() ) then return end
	if ( tr.HitPos:Distance( self.Owner:GetShootPos() ) > PushRange ) then return end

	local push = self.Owner:GetAimVector() * PushSpeed

	if ( ent:IsPlayer() or ent:IsNPC() ) then
		ent:SetVelocity( push )
		return
	end

	local phys = ent:GetPhysicsObjectNum( tr.PhysicsBone )
	if ( phys and phys:IsValid() ) then
		phys:SetVelocity( push )
	end

end

function SWEP:SecondaryAttack()

	self.Weapon:SetNextSecondaryFire( CurTime() + 0.5 )

	local tr = self.Owner:GetEyeTrace()
	if ( tr.HitPos:Distance( self.Owner:GetShootPos() ) > JumpRange ) then return end

	self:PushEffect( tr )

	if ( SERVER ) then
		self.Owner:SetVelocity( self.Owner:GetAimVector() * -JumpSpeed )
	end

end
