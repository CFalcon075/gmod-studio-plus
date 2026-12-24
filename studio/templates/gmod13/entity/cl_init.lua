-- Runs on each player's own computer only.
include( "shared.lua" )
include( "look.lua" )

function ENT:Draw( flags )

	self:DrawLook( flags )		-- the model and the attached parts, from look.lua

	-- Show the text only when the player stands close and looks at it.
	if ( self:BeingLookedAtByLocalPlayer() ) then
		AddWorldTip( nil, "Used " .. self:GetUses() .. " times", nil, nil, self )
	end

end
