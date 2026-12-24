AddCSLuaFile( "cl_init.lua" )
AddCSLuaFile( "shared.lua" )
include( "shared.lua" )

local BounceSound = Sound( "weapons/physcannon/energy_bounce1.wav" )

-- Spawning from the Entities tab of the spawn menu.
function ENT:SpawnFunction( ply, tr )

	if ( !tr.Hit ) then return end

	local ent = ents.Create( "bounce_pad" )
	ent:SetPos( tr.HitPos + tr.HitNormal * 4 )
	ent:Spawn()
	ent:Activate()

	return ent

end

function ENT:Initialize()

	-- A flat lid from Half-Life 2, 92 x 128 units.
	self:SetModel( "models/props_junk/trashdumpster02b.mdl" )
	self:PhysicsInit( SOLID_VPHYSICS )
	self:SetMoveType( MOVETYPE_VPHYSICS )
	self:SetSolid( SOLID_VPHYSICS )

	self.LastBounce = {}	-- entity number -> time of its last bounce
	self:SetPower( 700 )
	self:SetPadColor( 255, 220, 80 )

	local phys = self:GetPhysicsObject()
	if ( phys and phys:IsValid() ) then
		phys:Wake()
	end

end

-- The duplicator saves power, r, g and b. See MakeBouncePad in the tool file.
function ENT:SetPower( power )

	self.power = math.floor( math.Clamp( power, 100, 2000 ) )
	self:SetNetworkedInt( "Power", self.power )

end

function ENT:SetPadColor( r, g, b )

	self.r, self.g, self.b = r, g, b
	self:SetColor( r, g, b, 255 )

end

function ENT:Bounce( ent )

	if ( !ent or !ent:IsValid() or ent == self ) then return end

	-- One touch can be reported many times, so wait a moment for each entity.
	local index = ent:EntIndex()
	if ( CurTime() < ( self.LastBounce[ index ] or 0 ) + 0.3 ) then return end
	self.LastBounce[ index ] = CurTime()

	local up = self:GetUp()

	if ( ent:IsPlayer() or ent:IsNPC() ) then

		-- SetVelocity ADDS speed to a player, so take off the speed they already have in this direction.
		ent:SetVelocity( up * ( self.power - ent:GetVelocity():Dot( up ) ) )

	else

		local phys = ent:GetPhysicsObject()
		if ( !phys or !phys:IsValid() ) then return end

		local old = phys:GetVelocity()
		phys:SetVelocity( old + up * ( self.power - old:Dot( up ) ) )

	end

	self:EmitSound( BounceSound, 75, math.Clamp( 60 + self.power / 20, 60, 160 ) )

	local fx = EffectData()
	fx:SetOrigin( self:GetPos() + up * 4 )
	fx:SetNormal( up )
	fx:SetStart( Vector( self.r, self.g, self.b ) )	-- the colour travels in a spare vector
	util.Effect( "bounce_pad_burst", fx )

	if ( ent:IsPlayer() ) then
		umsg.Start( "BouncePadKit.Bounce", ent )
			umsg.Short( self.power )
		umsg.End()
	end

end

function ENT:Touch( ent )
	self:Bounce( ent )
end

function ENT:PhysicsCollide( data, physobj )

	-- Changing speeds inside this function is not safe, so do it right afterwards.
	local pad, other = self, data.HitEntity

	timer.Simple( 0, function()
		if ( pad:IsValid() ) then pad:Bounce( other ) end
	end )

end
