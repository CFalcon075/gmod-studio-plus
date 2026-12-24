-- Runs on the server only.
AddCSLuaFile( "cl_init.lua" )
AddCSLuaFile( "shared.lua" )
include( "shared.lua" )

local ClickSound = Sound( "buttons/button14.wav" )

-- The spawn menu calls this. Without it the entity cannot be spawned.
function ENT:SpawnFunction( ply, tr )

	if ( !tr.Hit ) then return end

	local ent = ents.Create( "template_entity" )
	ent:SetPos( tr.HitPos + tr.HitNormal * 24 )
	ent:Spawn()
	ent:Activate()

	return ent

end

function ENT:Initialize()

	self:SetModel( "models/props_junk/wood_crate001a.mdl" )
	self:PhysicsInit( SOLID_VPHYSICS )
	self:SetMoveType( MOVETYPE_VPHYSICS )
	self:SetSolid( SOLID_VPHYSICS )
	self:SetUseType( SIMPLE_USE )

	self.dt.Uses = 0

	local phys = self:GetPhysicsObject()
	if ( phys and phys:IsValid() ) then
		phys:Wake()
	end

end

-- Called when a player presses the Use key on it.
function ENT:Use( activator, caller )

	if ( !activator:IsPlayer() ) then return end

	self.dt.Uses = self.dt.Uses + 1
	self:EmitSound( ClickSound )

end
