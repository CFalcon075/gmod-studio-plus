-- Bounce Pad tool. The file name is the tool mode, so the settings are named bouncepad_<setting>.
TOOL.Category		= "Bounce Pad Kit"
TOOL.Name			= "Bounce Pad"
TOOL.Command		= nil
TOOL.ConfigName		= ""

TOOL.ClientConVar[ "power" ]	= "700"
TOOL.ClientConVar[ "r" ]		= "255"
TOOL.ClientConVar[ "g" ]		= "220"
TOOL.ClientConVar[ "b" ]		= "80"

cleanup.Register( "bouncepads" )

if ( CLIENT ) then
	language.Add( "Tool_bouncepad_name", "Bounce Pad" )
	language.Add( "Tool_bouncepad_desc", "Places pads that throw players and props into the air" )
	language.Add( "Tool_bouncepad_0", "Left click: place or update a pad. Right click: copy the settings of a pad." )
	language.Add( "Undone_bouncepad", "Undone Bounce Pad" )
	language.Add( "Cleanup_bouncepads", "Bounce Pads" )
	language.Add( "Cleaned_bouncepads", "Cleaned up all Bounce Pads" )
	language.Add( "SBoxLimit_bouncepads", "You have reached the Bounce Pad limit!" )
end

if ( SERVER ) then

	-- How many pads one player may place on a server. CheckLimit looks for sbox_max<name>.
	if ( !ConVarExists( "sbox_maxbouncepads" ) ) then
		CreateConVar( "sbox_maxbouncepads", "10", FCVAR_NOTIFY )
	end

	-- Creates one pad. The duplicator calls this too, with the values it saved.
	function MakeBouncePad( ply, Pos, Ang, power, r, g, b )

		if ( ply and !ply:CheckLimit( "bouncepads" ) ) then return false end

		local ent = ents.Create( "bounce_pad" )
		if ( !ent or !ent:IsValid() ) then return false end

		ent:SetPos( Pos )
		ent:SetAngles( Ang )
		ent:Spawn()
		ent:Activate()
		ent:SetPower( power )
		ent:SetPadColor( r, g, b )

		if ( ply ) then
			ply:AddCount( "bouncepads", ent )
			ply:AddCleanup( "bouncepads", ent )
		end

		return ent

	end

	duplicator.RegisterEntityClass( "bounce_pad", MakeBouncePad, "Pos", "Ang", "power", "r", "g", "b" )

end

function TOOL:GetSettings()

	local power = math.Clamp( self:GetClientNumber( "power" ), 100, 2000 )
	local r = math.Clamp( self:GetClientNumber( "r" ), 0, 255 )
	local g = math.Clamp( self:GetClientNumber( "g" ), 0, 255 )
	local b = math.Clamp( self:GetClientNumber( "b" ), 0, 255 )

	return power, r, g, b

end

function TOOL:LeftClick( trace )

	local target = trace.Entity
	if ( target and target:IsValid() and target:IsPlayer() ) then return false end
	if ( CLIENT ) then return true end

	local ply = self:GetOwner()
	local power, r, g, b = self:GetSettings()

	-- Clicking an existing pad updates it.
	if ( target and target:IsValid() and target:GetClass() == "bounce_pad" ) then
		target:SetPower( power )
		target:SetPadColor( r, g, b )
		return true
	end

	-- Lay the flat side on the surface.
	local ang = trace.HitNormal:Angle()
	ang.pitch = ang.pitch + 90

	local ent = MakeBouncePad( ply, trace.HitPos + trace.HitNormal * 3, ang, power, r, g, b )
	if ( !ent ) then return false end

	-- Freeze it, so that it stays where it was placed.
	local phys = ent:GetPhysicsObject()
	if ( phys and phys:IsValid() ) then
		phys:EnableMotion( false )
		ply:AddFrozenPhysicsObject( ent, phys )
	end

	undo.Create( "bouncepad" )
		undo.AddEntity( ent )
		undo.SetPlayer( ply )
	undo.Finish()

	return true

end

function TOOL:RightClick( trace )

	local target = trace.Entity
	if ( !target or !target:IsValid() or target:GetClass() != "bounce_pad" ) then return false end
	if ( CLIENT ) then return true end

	-- The settings live on the player's own computer, so tell it to change them.
	local ply = self:GetOwner()
	ply:ConCommand( "bouncepad_power " .. target.power .. "\n" )
	ply:ConCommand( "bouncepad_r " .. target.r .. "\n" )
	ply:ConCommand( "bouncepad_g " .. target.g .. "\n" )
	ply:ConCommand( "bouncepad_b " .. target.b .. "\n" )

	return true

end

function TOOL.BuildCPanel( panel )

	panel:AddControl( "Header", { Text = "#Tool_bouncepad_name", Description = "#Tool_bouncepad_desc" } )

	panel:AddControl( "Slider", {
		Label = "Power",
		Type = "Float",
		Min = "100",
		Max = "2000",
		Command = "bouncepad_power"
	} )

	panel:AddControl( "Color", {
		Label = "Colour",
		Red = "bouncepad_r",
		Green = "bouncepad_g",
		Blue = "bouncepad_b",
		ShowHSV = 1,
		ShowRGB = 1,
		Multiplier = 255
	} )

end
