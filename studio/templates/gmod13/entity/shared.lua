-- Runs on the server and on each player's computer.
-- settings.lua (settings) and look.lua (looks) are written by GMod Studio Plus. Put your own code in this file.
include( "settings.lua" )

-- A value the server sends to every player. This makes the functions GetUses and SetUses.
function ENT:SetupDataTables()
	self:NetworkVar( "Int", 0, "Uses" )
end
