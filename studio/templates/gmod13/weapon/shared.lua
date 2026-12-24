-- Runs on the server and on each player's computer.
-- settings.lua (settings) and look.lua (looks) are written by GMod Studio Plus. Put your own code in this file.
include( "settings.lua" )

function SWEP:Initialize()
	-- Must run on the server and on the client.
	self:SetHoldType( self.HoldType )
end

function SWEP:Reload()
	if ( self.Primary.ClipSize > 0 ) then
		self:DefaultReload( ACT_VM_RELOAD )
	end
end

function SWEP:Think()
end

function SWEP:PrimaryAttack()

	self:SetNextPrimaryFire( CurTime() + self.Primary.Delay )

	-- Only weapons with a magazine use up ammo.
	if ( self.Primary.ClipSize > 0 ) then
		if ( !self:CanPrimaryAttack() ) then return end
		self:TakePrimaryAmmo( 1 )
	end

	self:EmitSound( self.Primary.Sound )

	-- Both come from weapon_base: damage, number of bullets, spread.
	self:ShootBullet( self.Primary.Damage, self.Primary.NumShots, self.Primary.Cone )

	local ply = self:GetOwner()
	if ( ply:IsPlayer() ) then ply:ViewPunch( Angle( -self.Primary.Recoil, 0, 0 ) ) end

end

function SWEP:SecondaryAttack()

	-- "Right click throws" in the settings. Empty = nothing happens.
	if ( self.Secondary.Model == "" ) then return end

	self:SetNextSecondaryFire( CurTime() + self.Secondary.Delay )
	self:EmitSound( self.Secondary.Sound )
	self:ShootEffects()

	-- Only the server may create things.
	if ( !SERVER ) then return end

	local ply = self:GetOwner()
	local aim = ply:GetAimVector()
	local prop = ents.Create( "prop_physics" )
	if ( !IsValid( prop ) ) then return end

	prop:SetModel( self.Secondary.Model )
	prop:SetPos( ply:GetShootPos() + aim * 40 )
	prop:SetAngles( ply:EyeAngles() )
	prop:Spawn()

	local phys = prop:GetPhysicsObject()
	if ( IsValid( phys ) ) then
		phys:SetVelocity( aim * self.Secondary.Force )
	end

	-- Only the Sandbox gamemode and those built on it have undo and clean-up.
	if ( ply:IsPlayer() and ply.AddCleanup ) then
		undo.Create( self.PrintName )
			undo.AddEntity( prop )
			undo.SetPlayer( ply )
		undo.Finish()
		ply:AddCleanup( "props", prop )
	end

end
