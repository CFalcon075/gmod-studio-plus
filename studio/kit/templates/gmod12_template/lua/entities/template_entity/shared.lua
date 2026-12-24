-- Runs on the server and on each player's computer.
ENT.Type			= "anim"
ENT.Base			= "base_gmodentity"

ENT.PrintName		= "Template Entity"
ENT.Author			= "Your name"
ENT.Contact			= ""
ENT.Purpose			= "Shows how an entity is built for GMod 12"
ENT.Instructions	= "Press Use on it to count up"
ENT.Category		= "Templates"

-- For an admin-only entity use Spawnable = false and AdminSpawnable = true.
ENT.Spawnable		= true
ENT.AdminSpawnable	= true

-- A value the server sends to every player. Read and write it as self.dt.Uses.
-- Each type (Int, Float, Bool, Vector, Angle, Entity) has the slots 0 to 3.
function ENT:SetupDataTables()
	self:DTVar( "Int", 0, "Uses" )
end
