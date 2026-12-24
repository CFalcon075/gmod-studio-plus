-- Runs on the server and on each player's computer.
SWEP.Author				= "Your name"
SWEP.Contact			= ""
SWEP.Purpose			= "Shows how a weapon is built for GMod 10"
SWEP.Instructions		= "Left click: shoot. Right click: throw a melon."
SWEP.Category			= "Templates"

-- For an admin-only weapon use Spawnable = false and AdminSpawnable = true.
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

local ShootSound = Sound( "Weapon_Pistol.Single" )
local ThrowSound = Sound( "Weapon_Crowbar.Single" )

function SWEP:Initialize()
	-- In GMod 10 this function may exist on the server only, so look before calling it.
	if ( self.SetWeaponHoldType ) then
		self:SetWeaponHoldType( "pistol" )
	end
end

function SWEP:Reload()
end

function SWEP:Think()
end

function SWEP:PrimaryAttack()

	self.Weapon:SetNextPrimaryFire( CurTime() + 0.2 )
	self.Weapon:EmitSound( ShootSound )

	-- Both come from weapon_base: damage, number of bullets, spread.
	self:ShootBullet( 12, 1, 0.01 )
	self.Owner:ViewPunch( Angle( -1, 0, 0 ) )

end

function SWEP:SecondaryAttack()

	self.Weapon:SetNextSecondaryFire( CurTime() + 0.8 )
	self.Weapon:EmitSound( ThrowSound )
	self:ShootEffects()

	-- Only the server may create things.
	if ( !SERVER ) then return end

	local aim = self.Owner:GetAimVector()
	local melon = ents.Create( "prop_physics" )
	if ( !melon or !melon:IsValid() ) then return end

	melon:SetModel( "models/props_junk/watermelon01.mdl" )
	melon:SetPos( self.Owner:GetShootPos() + aim * 40 )
	melon:SetAngles( self.Owner:EyeAngles() )
	melon:Spawn()

	local phys = melon:GetPhysicsObject()
	if ( phys and phys:IsValid() ) then
		phys:SetVelocity( aim * 1200 )
	end

	-- Undo and clean-up belong to the Sandbox gamemode.
	undo.Create( "Melon" )
		undo.AddEntity( melon )
		undo.SetPlayer( self.Owner )
	undo.Finish()
	self.Owner:AddCleanup( "props", melon )

end
