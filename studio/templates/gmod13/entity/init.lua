-- Runs on the server only.
AddCSLuaFile( "cl_init.lua" )
AddCSLuaFile( "shared.lua" )
AddCSLuaFile( "settings.lua" )
AddCSLuaFile( "look.lua" )
include( "shared.lua" )

local ClickSound = Sound( "buttons/button14.wav" )

-- The spawn menu calls this.
function ENT:SpawnFunction( ply, tr, ClassName )

	if ( !tr.Hit ) then return end

	local ent = ents.Create( ClassName )
	if ( !IsValid( ent ) ) then return end
	ent:SetPos( tr.HitPos + tr.HitNormal * 24 )
	ent:Spawn()
	ent:Activate()

	return ent

end

function ENT:Initialize()

	self:ApplySettings()		-- model, colour, material and skin from settings.lua
	self:PhysicsInit( SOLID_VPHYSICS )
	self:SetMoveType( MOVETYPE_VPHYSICS )
	self:SetSolid( SOLID_VPHYSICS )
	self:SetUseType( SIMPLE_USE )

	local phys = self:GetPhysicsObject()
	if ( IsValid( phys ) ) then
		phys:Wake()
	end

end

-- Called when a player presses the Use key on it.
function ENT:Use( activator, caller )

	if ( !IsValid( activator ) or !activator:IsPlayer() ) then return end

	self:SetUses( self:GetUses() + 1 )
	self:EmitSound( ClickSound )

end
