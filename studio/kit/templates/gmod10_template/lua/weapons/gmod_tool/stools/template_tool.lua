-- The file name is the tool mode: template_tool. Settings are named template_tool_<setting>.
-- The game sends this file to players by itself.
TOOL.Category		= "Templates"
TOOL.Name			= "Template Tool"
TOOL.Command		= nil
TOOL.ConfigName		= ""		-- empty = use TOOL.BuildCPanel below

TOOL.ClientConVar[ "force" ] = "500"

if ( CLIENT ) then
	language.Add( "Tool_template_tool_name", "Template Tool" )
	language.Add( "Tool_template_tool_desc", "Pushes and pulls props" )
	language.Add( "Tool_template_tool_0", "Left click: push. Right click: pull." )
end

function TOOL:PushProp( trace, direction )

	local ent = trace.Entity
	if ( !ent or !ent:IsValid() or ent:IsPlayer() ) then return false end

	-- Returning true on the client draws the tool beam. The server does the work.
	if ( CLIENT ) then return true end

	local phys = ent:GetPhysicsObjectNum( trace.PhysicsBone )
	if ( !phys or !phys:IsValid() ) then return false end

	local force = self:GetClientNumber( "force" ) * phys:GetMass() * direction
	phys:ApplyForceOffset( self:GetOwner():GetAimVector() * force, trace.HitPos )

	return true

end

function TOOL:LeftClick( trace )
	return self:PushProp( trace, 1 )
end

function TOOL:RightClick( trace )
	return self:PushProp( trace, -1 )
end

function TOOL.BuildCPanel( panel )

	panel:AddControl( "Header", { Text = "#Tool_template_tool_name", Description = "#Tool_template_tool_desc" } )

	panel:AddControl( "Slider", {
		Label = "Force",
		Type = "Float",
		Min = "0",
		Max = "2000",
		Command = "template_tool_force"
	} )

end
