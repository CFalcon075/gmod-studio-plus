-- Runs on each player's own computer only.
include( "shared.lua" )

function ENT:Draw()

	self.Entity:DrawModel()

	-- Show the text only when the player stands close and looks at it.
	local tr = LocalPlayer():GetEyeTrace()
	if ( tr.Entity == self.Entity && EyePos():Distance( self.Entity:GetPos() ) < 256 ) then
		local text = "Used " .. self.Entity:GetNetworkedInt( "Uses" ) .. " times"
		AddWorldTip( self.Entity:EntIndex(), text, 0.5, self.Entity:GetPos(), self.Entity )
	end

end
