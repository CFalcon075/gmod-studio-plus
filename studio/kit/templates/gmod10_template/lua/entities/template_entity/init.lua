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

	self.Entity:SetModel( "models/props_junk/wood_crate001a.mdl" )
	self.Entity:PhysicsInit( SOLID_VPHYSICS )
	self.Entity:SetMoveType( MOVETYPE_VPHYSICS )
	self.Entity:SetSolid( SOLID_VPHYSICS )
	self.Entity:SetUseType( SIMPLE_USE )

	self.Entity:SetNetworkedInt( "Uses", 0 )

	local phys = self.Entity:GetPhysicsObject()
	if ( phys and phys:IsValid() ) then
		phys:Wake()
	end

end

-- Called when a player presses the Use key on it.
function ENT:Use( activator, caller )

	if ( !activator:IsPlayer() ) then return end

	self.Entity:SetNetworkedInt( "Uses", self.Entity:GetNetworkedInt( "Uses" ) + 1 )
	self.Entity:EmitSound( ClickSound )

end
