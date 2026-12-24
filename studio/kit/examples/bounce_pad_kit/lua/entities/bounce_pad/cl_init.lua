include( "shared.lua" )

function ENT:Draw()

	self:DrawModel()

	-- Show the power when the player looks at the pad from close by.
	local tr = LocalPlayer():GetEyeTrace()
	if ( tr.Entity == self && EyePos():Distance( self:GetPos() ) < 256 ) then
		local text = "Bounce power: " .. self:GetNetworkedInt( "Power" )
		AddWorldTip( self:EntIndex(), text, 0.5, self:GetPos(), self )
	end

end
