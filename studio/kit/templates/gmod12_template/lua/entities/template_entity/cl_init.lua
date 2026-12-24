-- Runs on each player's own computer only.
include( "shared.lua" )

function ENT:Draw()

	self:DrawModel()

	-- Show the text only when the player stands close and looks at it.
	local tr = LocalPlayer():GetEyeTrace()
	if ( tr.Entity == self && EyePos():Distance( self:GetPos() ) < 256 ) then
		local text = "Used " .. self.dt.Uses .. " times"
		AddWorldTip( self:EntIndex(), text, 0.5, self:GetPos(), self )
	end

end
